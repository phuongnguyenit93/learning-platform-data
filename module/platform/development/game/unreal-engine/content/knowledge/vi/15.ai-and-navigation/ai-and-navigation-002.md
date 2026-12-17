# Tạo NavMesh và kiểm tra vùng nhân vật có thể di chuyển

> **Trọng tâm:** Một vùng sàn nhìn thấy được chưa chắc thuộc dữ liệu điều hướng; một điểm nằm trên NavMesh chưa chắc nối được với điểm xuất phát. Bài này dựng một phòng bảo tàng ảo với các điểm trưng bày cố định, rồi tạo công cụ Blueprint phân biệt việc chiếu điểm, tìm đường đầy đủ và kiểm chứng chuyển động thật.
>
> **Nguyên tắc cốt lõi:** Mỗi kết luận phải gắn với đúng NavData, dấu chân tác nhân, điểm đầu, điểm đích và revision của cảnh. Không biến màu xanh, một đối tượng path khác null hoặc một điểm chiếu thành lời cam kết rằng nhân vật đã đi đến nơi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích NavMesh là mô hình phục vụ điều hướng, khác collision, render mesh và hệ điều khiển chuyển động.
- Tạo NavMeshBoundsVolume và kiểm tra dữ liệu được sinh trong một level nhỏ, tĩnh.
- Đối chiếu bán kính, chiều cao tác nhân với vùng dữ liệu đang được truy vấn mà không suy từ hình dáng nhân vật.
- Phân biệt điểm gốc với điểm chiếu lên NavMesh, giữ giới hạn hiệu chỉnh có ý nghĩa cho ứng dụng.
- Kiểm tra path object, tính hợp lệ, trạng thái partial và điểm cuối trước khi công bố một tuyến đầy đủ.
- Dựng một sản phẩm chẩn đoán có bộ ca hữu hạn, báo cáo từng ca và các nhánh lỗi không sử dụng lại dữ liệu cũ.

## 1. Bối cảnh và giới hạn

Bảo tàng ảo có một hướng dẫn viên thân thiện đứng ở khu phía tây. Người thiết kế muốn biết các điểm dừng nào có tuyến đi bộ trong dữ liệu điều hướng hiện tại. Hai gian phòng nối bằng một cửa rộng; một ô trưng bày kín có sàn bên trong; một điểm nằm ngoài sàn; một điểm đặt nhầm cao hơn mặt sàn. Những tình huống này trông khá giống nhau nếu chỉ hỏi “tọa độ đích có hợp lệ không”.

Sản phẩm của bài là **MuseumNavAudit**: level hình học đơn giản, một NavData đã chọn rõ, sáu marker cố định và một Actor Blueprint nhận lệnh chạy bộ ca. Nó xuất báo cáo, các trạng thái có tên và đường minh họa theo từng ca. Nó **không phát lệnh Move To**, không tự đi tuần, không chọn điểm ngẫu nhiên và không thiết kế hành vi đuổi theo đối tượng.

Đây là bài thuộc chương AI và điều hướng trong module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Chọn Blueprint để người học nhìn thấy đường truyền dữ liệu từ geometry đến quyết định. C++ không bắt buộc; tên API được giữ để đối chiếu tài liệu khi tìm node.

**Giới hạn xác nhận:** nội dung cung cấp đặc tả triển khai và tiêu chí kiểm tra, không kèm project đã biên dịch hoặc bằng chứng chạy Unreal. Tất cả hàng thực nghiệm ban đầu là **NOT RUN**. Các con số của fixture là dữ kiện do bài lựa chọn, không phải thông số mặc định hay cam kết hiệu năng của Epic.

Phạm vi: một level tĩnh, một agent/NavData, một nguồn và năm đích cố định cùng query hữu hạn. Không streaming, nhiều tầng, random target, tìm đường trên Tick, Smart Link, nhảy/leo hoặc movement nghiệm thu.

Cần biết Actor Blueprint, Struct, Enum, Array, ForEachLoop, Branch, biến instance-editable và cách đọc Output Log. Hệ tọa độ của fixture dùng world units; với tỷ lệ mặc định của Unreal, một đơn vị tương ứng một centimet. Không scale Actor chứa công cụ hay marker.

Ba tầng được kiểm là nguồn geometry/bounds, projection đúng ý định và path đầy đủ trên cùng dữ liệu. Chuyển động thật cần nghiệm thu riêng. Hồ sơ phải ghép map, engine, revision, agent/NavData và row cùng request; ảnh của cửa mở không giải thích được log cửa đóng.

## 2. Mô hình tư duy: sàn, collision, NavMesh và path

### 2.1. Từ geometry đến dữ liệu

Render mesh cho biết hình nhìn thấy; collision cung cấp hình học cho hệ thống; NavMesh là mô hình đơn giản hóa phục vụ điều hướng. Bounds chỉ khoanh phạm vi sinh dữ liệu, không tạo sàn hoặc lấp lỗ. [Basic Navigation, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/basic-navigation-in-unreal-engine?application_version=5.6) giới thiệu chuỗi đầu vào này. Fixture dùng geometry đơn giản để người học kiểm kê từng phần.

### 2.2. Dấu chân tác nhân

Mesh nhân vật không thay được cấu hình agent. Fixture dùng radius 34, height 176 và capsule tương ứng, scale bằng một. Nếu dữ liệu sinh cho agent nhỏ hơn, path không chứng minh capsule lớn đi qua được. Đường biên navigation còn chịu footprint/độ phân giải; không kỳ vọng nó khớp từng centimet với render.

### 2.3. Navigable khác reachable

Điểm C trong ô kín có thể chiếu được lên polygon sàn; điểm A ngoài ô cũng vậy, nhưng không có tuyến đầy đủ A–C nếu không có lối/link nối. Projection là kiểm cục bộ; reachable là quan hệ hai đầu trên cùng dữ liệu/filter.

Một query không-full cũng chưa chứng minh khu vực luôn bất khả tiếp cận: nguồn sai, filter khác, bounds thiếu hoặc dữ liệu chưa sẵn sàng đều có thể làm câu hỏi sai.

### 2.4. Raw và Projected

Marker thể hiện ý định; projection tìm vị trí navigation gần nó trong vùng được phép. Thành công không chứng minh đó là đích ứng dụng muốn chấp nhận. Marker ở cao có thể bị chiếu xuống tầng dưới nếu extent quá rộng.

Giữ cả Raw/Projected. Query Extent giới hạn nơi engine tìm; MaxXYCorrection/MaxZCorrection giới hạn mức ứng dụng cho phép sửa ý định. Hai vai trò không thay thế nhau.

### 2.5. Object path không phải kết luận

Kiểm reference object rồi kiểm nội dung NavigationPath, trạng thái partial, số điểm và hai đầu mút. Partial chỉ là một phần tuyến, không được nối thêm đoạn tự vẽ tới đích.

Blueprint có node Is Valid của object chung và hàm Is Valid của NavigationPath; kéo từ biến kiểu NavigationPath để chọn đúng hàm, đặt chú thích phân biệt. Chi tiết cổng nằm ở RunCase.

## 3. Quy trình và cổng dữ liệu

```mermaid
flowchart TD
    A[Người dùng yêu cầu chạy bộ ca] --> B[Kiểm trạng thái và revision]
    B -->|Không đạt| C[REJECT không tạo suite]
    B -->|Đạt| D[Tạo SuiteId và xóa kết quả công bố cũ]
    D --> E[Lấy raw start và raw goal]
    E --> F[Chiếu start trên NavData đã gán]
    F -->|Thất bại| G[START_NOT_PROJECTED]
    F -->|Thành công| H[Kiểm mức hiệu chỉnh start]
    H -->|Quá mức| I[START_CORRECTION_REJECTED]
    H -->|Đạt| J[Chiếu goal cùng NavData và filter]
    J -->|Thất bại| K[GOAL_NOT_PROJECTED]
    J -->|Thành công| L[Kiểm mức hiệu chỉnh goal]
    L -->|Quá mức| M[GOAL_CORRECTION_REJECTED]
    L -->|Đạt| N[Find Path To Location Synchronously]
    N --> O[Kiểm object và nội dung path]
    O -->|Không đầy đủ| P[Giữ lý do không có tuyến đầy đủ]
    O -->|Đầy đủ và đầu mút khớp| Q[FULL_PATH]
    G --> R[Lưu row và tiêu chí đối chiếu]
    I --> R
    K --> R
    M --> R
    P --> R
    Q --> R
    R --> S[Chuyển ca tiếp theo hữu hạn]
    S --> T[Công bố summary không suy ra movement]
```

Sơ đồ là luồng nghiệp vụ của công cụ. Những node như START_NOT_PROJECTED là giá trị Enum/lý do do bài định nghĩa, không phải tên enum lỗi có sẵn của Unreal.

Tầng input không đổi đích để phù hợp với kết quả. Tầng query không quyết định PASS của toàn bộ bài. Tầng so sánh oracle mới nói row có phù hợp kỳ vọng của revision hay không. Ví dụ ca ô kín được kỳ vọng không có tuyến đầy đủ; việc công cụ không công bố FULL_PATH ở ca đó là một bằng chứng tốt cho phép kiểm tra, không phải tính năng hỏng.

## 4. Sản phẩm mẫu: MuseumNavAudit

### 4.1. Thành phần bàn giao

```text
L_MuseumNavAudit
  Floor_Main
  Divider_South, Divider_North
  Enclosure_West, Enclosure_East, Enclosure_South, Enclosure_North
  NavMeshBoundsVolume
  Recast NavData đã chọn cho MuseumGuide
  BP_GuideFootprint
  BP_NavAudit
  BP_NavMarker x 6: Start, West, East, Enclosed, Outside, High
  PlayerStart / camera để quan sát

Content/MuseumNavAudit
  E_NavAuditStatus
  E_NavAuditState
  E_NavExpectation
  ST_NavAuditSpec
  ST_NavAuditRow
  BP_GuideFootprint
  BP_NavMarker
  BP_NavAudit
```

Không cần Widget, Behavior Tree, Blackboard, animation hay random point để hoàn thành sản phẩm này. Input đi vào BP_NavAudit; output là log và hình debug có thời hạn. Một trường hợp triển khai production có thể thêm UI sau khi hợp đồng dữ liệu đã rõ.

BP_GuideFootprint là Character dùng làm tham chiếu kích thước tại nguồn. Không nhận input và không được giao Move To. Nó giúp người thiết kế đối chiếu capsule với dữ liệu NavMesh; actor truy vấn dùng chính NavData đã gán làm Pathfinding Context để không âm thầm thay dữ liệu theo pawn khác.

### 4.2. Geometry nguồn, đơn vị và collision

Dùng cube 100 đơn vị từ Basic Shapes, có simple box collision. Bảng dưới cho **kích thước đầy đủ**, không phải half extent. Tất cả góc quay bằng không. Nếu dùng asset khác, xác minh kích thước/collision thực trước khi dùng các tọa độ.

| Actor | World location | Kích thước đầy đủ X,Y,Z |
|---|---|---|
| Floor_Main | (0,0,-10) | (3600,2400,20) |
| Divider_South | (0,-660,120) | (40,1080,240) |
| Divider_North | (0,660,120) | (40,1080,240) |
| Enclosure_West | (750,600,120) | (40,500,240) |
| Enclosure_East | (1250,600,120) | (40,500,240) |
| Enclosure_South | (1000,350,120) | (540,40,240) |
| Enclosure_North | (1000,850,120) | (540,40,240) |

Mặt trên sàn là Z=0. Hai đoạn Divider chừa khoảng cửa từ Y=-120 đến Y=120, rộng 240; hai đầu còn lại chạm rìa sàn Y=-1200 và Y=1200. Bốn tường Enclosure khép kín một ô có sàn bên trong, không có cửa và không có Nav Link.

Đặt mobility Static cho sàn/tường. Bật collision thực dùng được cho Pawn và cho geometry navigation; không dùng chỉ mesh nhìn thấy mà collision rỗng. Can Ever Affect Navigation của những component geometry này phải bật. Tắt ảnh hưởng navigation ở component chỉ để vẽ marker, chữ và hình trang trí.

Độ cao tường khiến đỉnh tường có thể nằm trong navigation bounds. Có hay không polygon trên đỉnh là dữ kiện cần kiểm, không phải đường nối tự động lên sàn. Fixture không có cầu thang hay link để lên đó; các marker sàn dùng giới hạn Z nhỏ để tránh lấy nhầm một polygon phía trên.

Không lấy việc tắt collision của cả tường như một cách sửa đường đi. Làm vậy thay ý nghĩa gian kín và biến kiểm tra âm thành một cảnh khác. Nếu cần biến thể cửa mở, tạo revision geometry mới rõ ràng và build lại trước phiên mới.

### 4.3. Navigation bounds

Tạo một NavMeshBoundsVolume bao phủ ít nhất hộp world:

```text
Min = (-1850,-1250,-100)
Max = (1850,1250,350)
```

Đó là world bounds mong muốn, không phải số Scale cố định của mọi volume. Dùng gizmo/Details và đo bounds thực; kích thước brush gốc khác nhau thì scale tương ứng khác nhau. Volume cần chứa sàn và không gian xét agent, không chỉ một mặt phẳng mỏng ở Z=0.

Chỉ một tập navigation cho bài. Đặt Runtime Generation của Recast là Static. Bài không dịch tường hoặc thêm vật cản khi chơi. Mọi thay đổi geometry, agent hoặc cấu hình sinh dữ liệu phải làm ở Editor rồi build lại trước phiên độc lập.

Kiểm tra trong Outliner có Recast NavData được tạo và lựa chọn đúng actor đó. Nếu project không tự sinh dữ liệu, xem thiết lập navigation của project và việc bounds có hợp lệ trước; không kéo thêm một volume chồng lên cho tới khi tình cờ thấy xanh.

### 4.4. Dấu chân hướng dẫn viên và thông số ghi nhận

Tạo BP_GuideFootprint từ Character:

- Capsule Radius = 34, Capsule Half Height = 88.
- Actor scale và Capsule scale = (1,1,1).
- Actor location = (-1000,-600,88), nên chân danh nghĩa nằm ở (-1000,-600,0).
- Auto Possess Player = Disabled, không bind input; không có graph di chuyển.
- Auto Possess AI = Disabled cho fixture kiểm dữ liệu; không cần AIController để hỏi path qua NavData.
- Character Movement đặt Movement Mode None khi bắt đầu phiên để actor không dịch do trọng lực trước phép kiểm.
- Các component của hướng dẫn viên không được tạo vật cản navigation cho chính vùng nguồn. Tắt Can Ever Affect Navigation nơi có thể xuất geometry; không tạo dynamic obstacle.

Trong Supported Agents/NavMesh của project, chuẩn bị đúng một cấu hình MuseumGuide có radius 34 và height 176, rồi xác minh actor Recast hiệu lực thực sự dùng cấu hình này. Nhãn cấu hình do bài chọn; không dựa vào hậu tố “Default” của tên actor làm bằng chứng.

Đặt Min Region Area = 0 cho fixture để không chủ động loại đảo nhỏ trong ô kín; đây là lựa chọn dạy học, không phải khuyến nghị production. Ghi radius/height, step height, slope, cell size/height và runtime generation thực; không giảm radius để ép có đường.

Query dùng NavData trực tiếp; audit capsule không tự chứng minh mọi thuộc tính Character Movement. Đối chiếu giá trị agent hiệu lực nếu engine cập nhật nó từ capsule.

### 4.5. Marker cố định

BP_NavMarker là Actor có DefaultSceneRoot và Arrow. Thêm biến MarkerId kiểu Name, Instance Editable. Không có collision, không Tick, không xuất geometry navigation. Arrow chỉ để người dựng định vị; query lấy Actor Location của root, không lấy đầu mũi tên.

| MarkerId | Vị trí world | Vai trò |
|---|---|---|
| Start | (-1000,-600,0) | Nguồn cố định của mọi ca |
| West | (-1000,600,0) | Điểm trong cùng gian phía tây |
| East | (1000,-600,0) | Điểm cần đi qua cửa giữa hai gian |
| Enclosed | (1000,600,0) | Điểm trong ô tường khép kín |
| Outside | (2500,0,0) | Ngoài sàn và ngoài bounds |
| High | (1000,-600,600) | Cùng XY với East nhưng đặt cao sai |

Dùng Start marker cố định để tách nguồn query khỏi movement. Preflight đối chiếu nó với chân danh nghĩa của BP_GuideFootprint.

MarkerId duy nhất; giữ references tường minh, kiểm id/tọa độ, không dựa thứ tự Get All Actors Of Class.

### 4.6. Năm ca cơ bản

| CaseId | Goal | Expectation | Điều kiện cần ghi rõ |
|---|---|---|---|
| N01 | West | Full | Nguồn và đích ở gian phía tây |
| N02 | East | Full | Cửa rộng 240 còn thông, build đúng revision |
| N03 | Enclosed | NoFullWithProjectedEnds | Bên trong ô kín vẫn có polygon sàn |
| N04 | Outside | GoalProjectionFails | Query Extent nhỏ không với tới dữ liệu |
| N05 | High | GoalProjectionFails | Không có bề mặt navigation trong hộp tìm gần marker |

Oracle N03 yêu cầu **cả hai đầu đã chiếu được**, rồi mới coi thiếu full path là đúng ca ô kín. Nếu bên trong ô không sinh polygon, N03 không được đánh PASS chỉ vì “không tới được”. Khi ấy bài chưa kiểm đúng giả thuyết navigable-but-disconnected.

Các oracle trên là tiêu chí dự kiến từ geometry và cấu hình đã khai báo. Việc rasterization sinh đúng các vùng ấy phải được quan sát và truy vấn thực. Nếu kết quả khác, lưu sai khác; không điều chỉnh câu trả lời của công cụ cho khớp bảng.

### 4.7. Hợp đồng đầu-cuối và các cổng bàn giao

**Đầu vào cố định:** geometry/collision và sáu marker của revision R01_OPEN_DOOR, một cấu hình MuseumGuide, đúng NavDataRef và năm Spec N01–N05. **Sản phẩm đầu ra:** level đã lưu cùng dữ liệu build, các Enum/Struct và BP_NavAudit hoàn chỉnh ở mục 6–9, năm row có mã suite, hình theo ca và hồ sơ nghiệm thu. Một ảnh xanh hay riêng node Find Path không phải sản phẩm thay thế.

Đường dựng là audit nguồn → build dữ liệu → gán references → ValidateSetup → RequestSuite → RunCase → EvaluateOracle → công bố log/hình. Mục 10 giải thích bốn lựa chọn thiết kế của cùng đường này; các mục ấy không phải những ví dụ rời dành cho bốn scene khác nhau.

| Cổng | Bằng chứng để chuyển tiếp | Khi thiếu hoặc sai |
|---|---|---|
| Nguồn và dữ liệu | Geometry, capsule, bounds, settings và build thuộc cùng revision; kiểm riêng polygon trong ô kín | Dừng diễn giải kết quả, audit rồi build cho phiên mới; không đổi oracle để che thiếu polygon |
| Sẵn sàng | Reference đúng, marker đúng id/tọa độ, năm Spec đầy đủ, không đang build/locked | Giữ SETUP_REJECTED và lý do; chưa có suite hợp lệ |
| Từng query | Raw/Projected, correction, trạng thái path và SuiteId/CaseId được giữ theo cùng row | Return trạng thái ở đúng tầng; giá trị chưa thu không được trình bày thành zero đo được |
| Đối chiếu và trình bày | Năm row đủ mã, oracle đọc đúng điều kiện, hình dùng bản sao của chính row | Giữ sai khác và mã ca; không nối đoạn tự vẽ hoặc thay status để tạo PASS |
| Bàn giao | Artifact, bảng Expected/Observed, giới hạn static/chưa movement và bằng chứng từng hàng | Giữ NOT RUN cho hàng chưa thử; không dùng một tổng điểm bù cho cổng còn thiếu |

**Ngoại lệ phân biệt được:** nếu N03 không chiếu được goal vì đảo nhỏ chưa sinh dữ liệu, đó chưa phải phép kiểm “navigable nhưng tách rời”; sửa nguyên nhân dữ liệu có bằng chứng trước khi thử lại. Nếu cả hai đầu chiếu được nhưng path không dùng được, ghi đúng tầng thất bại và kết hợp audit ô kín; không suy nguyên nhân topology chỉ từ một reference null. Nếu N02 FullPath nhưng hướng dẫn viên đứng yên, công cụ vẫn chưa cung cấp bằng chứng movement vì nó không hề phát lệnh đó.

## 5. Tạo và quan sát NavMesh trong Editor

### 5.1. Làm theo thứ tự đầu vào trước, dữ liệu sau

1. Dựng geometry theo bảng, kiểm chiều cao mặt sàn và khoảng cửa bằng dữ liệu transform thực.
2. Hiển thị simple collision của sàn/tường để xác nhận hình học xuất vào navigation đúng ý định.
3. Đặt navigation bounds bao trùm fixture; lưu level.
4. Xác minh cấu hình tác nhân và Recast NavData mục tiêu, Runtime Generation Static.
5. Build navigation trong Editor bằng chức năng Build Paths/navigation tương ứng bản engine; chờ tác vụ kết thúc và xử lý cảnh báo.
6. Bật hiển thị Navigation trong viewport. Phím P là lối tắt thông dụng khi viewport có focus; nếu bị keymap khác hoặc không thấy, dùng menu Show/Navigation.
7. Kiểm các vùng West, East và Enclosed, rồi lưu level/dữ liệu build theo quy trình project.
8. Chỉ sau đó mới chạy BP_NavAudit trong phiên PIE/Standalone một người dùng.

Đổi Draw Offset chỉ đẩy lớp hình minh họa lên/xuống cho dễ nhìn. Nó không nâng sàn thật, không sửa tọa độ marker và không đổi kết quả path. Nếu ảnh cho thấy xanh “nổi” phía trên mặt sàn, kiểm Draw Offset trước khi kết luận NavMesh bị sinh sai cao độ.

### 5.2. Quan sát có mục đích

Chụp toàn cảnh, cửa và ô kín với revision/NavData rõ ràng. Kiểm có lối vòng ngoài ý muốn, vùng qua cửa và polygon bên trong ô. Cùng màu không chứng minh connectivity; dùng query kiểm lại.

Nếu không có xanh, lần lượt kiểm Show flag, world bounds, simple collision/Can Ever Affect Navigation, agent settings, build và đúng world/NavData. Sửa một nguyên nhân có bằng chứng rồi build/ghi revision mới, không đổi nhiều biến để tình cờ có kết quả.

### 5.3. Kích thước và độ phân giải

Cửa render rộng hơn đường kính agent chưa bảo đảm có tuyến: collision, clearance, độ phân giải hoặc dữ liệu cũ có thể khác dự định. Cell Size/Height nhỏ hơn đổi chi tiết và chi phí sinh; không có giá trị tốt nhất chung. Với fixture, giữ cấu hình đã ghi và cửa rộng có dư, chỉ thay một biến trong thí nghiệm riêng.

[Tối ưu sinh NavMesh của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/optimizing-navigation-mesh-generation-speed-in-unreal-engine) giải thích đánh đổi này. Bài chưa đo build time nên không gán phần trăm tăng tốc.

## 6. Dữ liệu Blueprint và bất biến

### 6.1. Enum do ứng dụng định nghĩa

Tạo E_NavAuditState:

```text
Unconfigured
Ready
Running
Ended
```

Tạo E_NavExpectation:

```text
Full
NoFullWithProjectedEnds
GoalProjectionFails
```

Tạo E_NavAuditStatus:

```text
Unset
InvalidInput
StartNotProjected
StartCorrectionRejected
GoalNotProjected
GoalCorrectionRejected
PathObjectMissing
PathInvalid
PartialRejected
PathShapeRejected
EndpointMismatch
FullPath
```

Tên in log có thể viết dạng chữ hoa với dấu gạch dưới, nhưng chỉ ánh xạ một-một với enum trên. Không dùng một bool Success chung cho tất cả tầng. FullPath là kết luận dữ liệu của một ca; OraclePass là kết quả đối chiếu ca; MovementVerified luôn false trong sản phẩm này.

### 6.2. ST_NavAuditSpec

| Field | Kiểu | Hợp đồng |
|---|---|---|
| CaseId | Name | N01 đến N05, không trùng |
| GoalMarker | BP_NavMarker Object Reference | Đúng instance trong level |
| ExpectedMarkerId | Name | West, East, Enclosed, Outside hoặc High |
| ExpectedRawGoal | Vector | Tọa độ trong bảng fixture |
| Expectation | E_NavExpectation | Giá trị từ bảng năm ca |

Tạo Specs là array trong BP_NavAudit, nhập đúng năm phần tử theo thứ tự N01–N05. Thứ tự được khai báo bằng dữ liệu, không dùng thứ tự actor do engine trả về. Không cho phép người chơi thêm phần tử runtime trong bài.

### 6.3. ST_NavAuditRow

```text
SuiteId: Integer
CaseId: Name
Revision: String
NavDataName: String
Status: E_NavAuditStatus
Reason: String

RawStart: Vector
RawGoal: Vector
ProjectedStart: Vector
ProjectedGoal: Vector
StartProjected: Boolean
GoalProjected: Boolean
StartXYCorrection: Float
StartZCorrection: Float
GoalXYCorrection: Float
GoalZCorrection: Float

PathObjectPresent: Boolean
PathValid: Boolean
PathPartial: Boolean
PathPointCount: Integer
PathPoints: Array<Vector>
StartEndpointError: Float
GoalEndpointError: Float
PolylineLength: Float

OracleEvaluated: Boolean
OraclePass: Boolean
MovementVerified: Boolean
```

Các vector hoặc số chưa đo có thể mang giá trị khởi tạo zero trong struct, nhưng **không được hiển thị như số đo** nếu cờ tương ứng chưa true. Ví dụ GoalProjected=false thì ProjectedGoal không có nghĩa, dù vùng nhớ đang chứa (0,0,0). FormatRow phải in NOT_CAPTURED cho trường chưa có.

Giá trị PathPartial chưa được đọc khi PathObjectMissing không có nghĩa là “path không partial”. Cần dựa vào tầng đã hoàn tất. Đừng cho người đọc đoán trạng thái từ việc một bool mặc định false.

PathPoints là bản sao dữ liệu tại request, không giữ object path để lần sau dereference như thể đó là kết quả của ca mới. Đường vẽ dùng bản sao này. Bài không bật cập nhật path theo actor goal hoặc tự động theo dõi thay đổi cảnh.

### 6.4. Biến BP_NavAudit

| Biến | Giá trị/hợp đồng |
|---|---|
| NavDataRef | RecastNavMesh Object Reference, gán đúng instance |
| GuideRef | BP_GuideFootprint trong level |
| StartRef | BP_NavMarker có MarkerId Start |
| Specs | Đúng năm ST_NavAuditSpec |
| SceneRevision | “R01_OPEN_DOOR” cho fixture nền |
| SourceAuditConfirmed | false mặc định; người dựng xác nhận sau audit có hồ sơ |
| QueryExtent | (60,60,100), ba thành phần dương |
| MaxXYCorrection | 40 |
| MaxZCorrection | 60 |
| EndpointTolerance | 10 |
| InputCooldown | 0.5 giây game time |
| State | Unconfigured |
| SuiteId | 0 |
| LastAcceptedTime | -1000 |
| Reports | Array ST_NavAuditRow |
| SelectedCaseIndex | -1 |
| DebugLifetime | 4 giây |

NavDataRef chính là đầu vào Nav Data của hai projection và cũng là Pathfinding Context của Find Path To Location Synchronously. Filter Class để None ở cả hai tầng, nghĩa là dùng filter mặc định của cấu hình dữ liệu trong phạm vi bài. Không cho một node dùng filter khác rồi so kết quả như cùng câu hỏi.

SourceAuditConfirmed không phải một “hàm xác minh tất cả settings”. Đó là dấu đã đối chiếu nguồn kèm hồ sơ revision. Công cụ kiểm được reference, tọa độ và một số kích thước runtime; nó không thể tự chứng minh collision asset hay mọi tùy chọn Editor từ một checkbox.

### 6.5. Bất biến để tránh lỗi khó nhìn

- Mọi row có SuiteId/CaseId mới và khởi tạo từ đầu.
- Mỗi ca dùng đúng một RawStart và RawGoal đã chụp trước query.
- Nếu projection start thất bại, không gọi tìm đường với vector zero.
- Nếu correction bị từ chối, không tự mở rộng extent rồi thử đến khi có kết quả.
- Mọi truy vấn trong ca dùng cùng NavDataRef và filter.
- Chỉ FullPath được vẽ theo kiểu “tuyến đầy đủ”; path partial luôn có nhãn riêng.
- Không append điểm raw goal vào mảng path để tạo kết quả đẹp hơn.
- Không công bố dữ liệu của suite trước khi suite mới bị từ chối hoặc đang chạy.
- Không thay geometry, marker hoặc agent trong phiên; đổi nguồn phải tạo revision và phiên mới.
- Không có movement request trong blueprint này, nên MovementVerified không bao giờ thành true.

## 7. Dựng BP_NavAudit: preflight và vòng đời

### 7.1. Hàm kiểm VectorFiniteBounded

Blueprint không được gọi projection với NaN, infinity hay tọa độ xa ngoài phạm vi thiết kế. Tạo hàm pure VectorFiniteBounded(InputVector) trả bool:

1. Break Vector thành X,Y,Z.
2. Với mỗi thành phần C, kiểm C == C và Abs(C) <= 100000.
3. AND ba kết quả.

C == C giúp loại NaN, còn giới hạn tuyệt đối loại infinity và dữ liệu vượt phạm vi công cụ. Đây là giới hạn ứng dụng cho level nhỏ, không phải giới hạn tọa độ của Unreal. Khi so tọa độ với ExpectedRawGoal, chỉ tính khoảng cách sau bước kiểm này.

Vì các phép kiểm chỉ là toán scalar, việc pure boolean được đánh giá không theo kiểu short-circuit không dẫn tới dereference object. Với reference object ở các hàm sau, dùng nhánh exec Is Valid trước khi gọi getter; không nhét getter của object có thể null vào một biểu thức AND rồi kỳ vọng nó được bỏ qua.

### 7.2. Hàm ValidateSetup

Tạo hàm có exec, trả Valid và ErrorText. Mặc định Valid=false; ErrorText=SETUP_NOT_CHECKED. Đi tuần tự:

```text
ValidateSetup:
  nếu State == Ended: lỗi WORLD_ENDED
  nếu NavDataRef không hợp lệ: lỗi NAV_DATA_REFERENCE_MISSING
  nếu GuideRef không hợp lệ: lỗi GUIDE_REFERENCE_MISSING
  nếu StartRef không hợp lệ: lỗi START_REFERENCE_MISSING
  nếu SourceAuditConfirmed == false: lỗi SOURCE_AUDIT_REQUIRED
  nếu SceneRevision rỗng: lỗi REVISION_REQUIRED
  nếu Specs.Length != 5: lỗi SPEC_COUNT_MISMATCH
  nếu QueryExtent không hữu hạn/dương: lỗi QUERY_EXTENT_INVALID
  nếu các tolerance không hữu hạn/dương: lỗi TOLERANCE_INVALID
  nếu Is Navigation Being Built Or Locked == true: lỗi NAV_BUILD_BUSY
  kiểm scale, capsule và vị trí của GuideRef
  kiểm StartRef.MarkerId và tọa độ nguồn
  kiểm từng Spec cùng reference, id, tọa độ và expectation
  kiểm không có reference/CaseId trùng
  nếu mọi bước đạt:
    Valid=true
    ErrorText=""
```

Node Is Navigation Being Built Or Locked chỉ là một cổng phát hiện đang bận/khóa. False **không chứng minh** NavData đã có polygon ở mọi điểm cần hỏi; projection/path mới kiểm phần dữ liệu mà request sử dụng. Nó cũng không thay bằng chứng build sau chỉnh source.

Kiểm hướng dẫn viên:

- GetActorScale3D gần (1,1,1), mỗi thành phần sai không quá 0.001.
- Get Scaled Capsule Radius gần 34, Get Scaled Capsule Half Height gần 88, sai không quá 0.1.
- GetActorLocation gần (-1000,-600,88), sai không quá 1.
- Capsule là component đúng của GuideRef; không suy kích thước từ bounding box của mesh trang trí.

Kiểm marker:

- StartRef.MarkerId phải là Start; ActorLocation gần (-1000,-600,0) trong 1 đơn vị.
- Mỗi GoalMarker hợp lệ trước getter; id và RawGoal đúng Spec.
- Mỗi Spec phải khớp chính xác bộ năm ca ở mục 4.6; không chấp nhận N04 trỏ East dù reference hợp lệ.
- Không goal nào dùng chính StartRef; không hai goal dùng cùng instance.
- Tọa độ hữu hạn trước tính khoảng cách; khoảng cách từ start tới goal phải lớn hơn 100 trong fixture này.

Không cần tự động sửa marker lệch về ExpectedRawGoal trong ValidateSetup. Sửa như vậy che việc nguồn đã thay đổi mà không có revision. Trả lỗi rõ, dừng, sửa ở Editor và build/kiểm lại nếu thay đổi ảnh hưởng navigation.

### 7.3. BeginPlay

BP_NavAudit là Actor đặt một instance trong level; DefaultSceneRoot, không Tick, không collision. Trong BeginPlay:

```text
State = Unconfigured
Reports.Clear
SelectedCaseIndex = -1
ValidateSetup -> Valid, ErrorText

nếu không Valid:
  Print String "MuseumNavAudit SETUP_REJECTED " + ErrorText
  không bật input; kết thúc nhánh

State = Ready
Get Player Controller 0 -> kiểm object hợp lệ
nếu controller không hợp lệ:
  State = Unconfigured
  Print String INPUT_CONTROLLER_MISSING
  kết thúc nhánh

Enable Input trên self, Player Controller đã kiểm
Print String "MuseumNavAudit READY revision=" + SceneRevision
```

Chỉ dùng Standalone/PIE một người dùng, một local PlayerController. Bài không dựa vào quyền sở hữu mạng. Nếu muốn dùng Editor Utility thay input game, đó là một giao diện khác, không trộn world Editor với world PIE trong cùng bằng chứng.

Phải kéo/gán NavDataRef vào instance trong level trước phiên. Nếu sau build actor NavData đã được tạo lại khiến reference mất, preflight phải báo lỗi; không tự dùng NavData đầu tiên tìm thấy bằng một truy vấn toàn world.

### 7.4. RequestSuite và xử lý lệnh

Bind phím Space, sự kiện Pressed, gọi RequestSuite. Không nối Repeat/Tick. Hàm/event này không có Delay, latent node hay Move To:

```text
RequestSuite:
  nếu State != Ready:
    Print String REQUEST_REJECTED_STATE
    return

  nếu Get Game Time In Seconds - LastAcceptedTime < InputCooldown:
    Print String REQUEST_REJECTED_COOLDOWN
    return

  ValidateSetup -> Valid, ErrorText
  nếu không Valid:
    Reports.Clear
    SelectedCaseIndex = -1
    State = Unconfigured
    Print String REQUEST_REJECTED_SETUP + ErrorText
    return

  State = Running
  LastAcceptedTime = Get Game Time In Seconds
  SuiteId = SuiteId + 1
  Reports.Clear
  SelectedCaseIndex = -1
  chụp RevisionForSuite và NavDataNameForSuite

  ForEachLoop Specs theo thứ tự đã khai báo:
    RunCase(Spec, SuiteId, RevisionForSuite) -> Row
    EvaluateOracle(Spec.Expectation, Row) -> Row
    Reports.Add(Row)
    FormatRow(Row) -> Print String có Print To Log

  sau Completed:
    PrintSuiteSummary
    State = Ready
```

Suite chỉ có năm ca đồng bộ; không dùng mỗi Tick hoặc quảng bá cho hệ query lớn. Query đồng bộ có thể chặn game thread.

Cooldown từ chối không tạo SuiteId mới; setup lỗi xóa dữ liệu công bố và yêu cầu cấu hình lại. Log cũ vẫn có mã suite cũ.

Suite không phải snapshot nguyên tử toàn world. Nó chỉ so sánh được vì nguồn/navigation tĩnh và không có latent điểm chờ. Nếu thay geometry, marker hay agent trong phiên, bỏ diễn giải bộ ấy, tạo revision/build và phiên mới.

### 7.5. EndPlay

Trong Event EndPlay, đặt State=Ended trước, Disable Input nếu đã bật, xóa Reports và SelectedCaseIndex. Không có timer hay delegate do công cụ tạo nên không có callback muộn cần hồi sinh state. Không gọi Flush Persistent Debug Lines toàn world vì có thể xóa hình của công cụ khác.

Đường debug của bài không persistent và có lifetime hữu hạn. Sau EndPlay, không bảo đảm mọi hình debug biến mất ngay cùng frame; chúng có thể còn tới hết lifetime hoặc kết thúc world. Điều đó không được coi là một query mới.

## 8. RunCase: projection, path và hợp đồng đầu mút

### 8.1. Khởi tạo và chụp đầu vào

Tạo RunCase nhận Spec, InSuiteId, InRevision và trả Row. Hàm không latent. Make ST_NavAuditRow mới, không dùng lại LastRow:

```text
Row.SuiteId = InSuiteId
Row.CaseId = Spec.CaseId
Row.Revision = InRevision
Row.NavDataName = Get Display Name(NavDataRef)
Row.Status = Unset
Row.Reason = ""
mọi cờ captured/evaluated/valid/partial = false
Row.PathPointCount = 0
Row.PathPoints = array rỗng
Row.MovementVerified = false
```

Ngay trong hàm, kiểm lại StartRef, GoalMarker, NavDataRef trước getter. ValidateSetup ở đầu suite giảm lỗi đầu vào nhưng không phải lý do bỏ kiểm reference tại nơi dùng. Nếu không hợp lệ, đặt InvalidInput với tên reference thiếu và return Row.

Chụp RawStart/RawGoal một lần từ hai marker. VectorFiniteBounded phải true và khoảng cách hai điểm lớn hơn 100. Nếu không, InvalidInput. Không bù khoảng cách quá nhỏ bằng cách dịch đích ra xa.

### 8.2. Projection nguồn

Gọi **Project Point to Navigation**:

| Pin | Giá trị |
|---|---|
| Point | Row.RawStart |
| Nav Data | NavDataRef |
| Filter Class | None, thống nhất toàn bài |
| Query Extent | (60,60,100) |
| Projected Location | Biến local StartCandidate |
| Return Value | Biến local StartProjectionOK |

Return Value=false: Row.Status=StartNotProjected, Reason=START_NOT_PROJECTED, return. Không đọc StartCandidate như một vị trí hợp lệ khi bool false.

Return Value=true: kiểm StartCandidate hữu hạn. Nếu không, InvalidInput với PROJECTED_START_INVALID. Nếu hợp lệ, chép vào Row.ProjectedStart, đặt StartProjected=true rồi tính:

```text
DeltaStart = ProjectedStart - RawStart
StartXYCorrection = sqrt(DeltaStart.X^2 + DeltaStart.Y^2)
StartZCorrection = abs(DeltaStart.Z)
```

Nếu XY>40 hoặc Z>60, StartCorrectionRejected. Cờ StartProjected vẫn true vì projection thật sự đã thành công, nhưng ứng dụng không chấp nhận hiệu chỉnh ấy. Đây là lý do phải giữ trạng thái nhiều tầng.

Trình tự pin/đầu ra của node được mô tả trong [ProjectPointToNavigation, Blueprint API 5.4](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/AI/Navigation/ProjectPointToNavigation?application_version=5.4). Khi dùng bản engine khác, đối chiếu node hiện có; không coi tài liệu phiên bản khác là bằng chứng graph đã chạy.

### 8.3. Projection đích

Gọi cùng node, cùng NavDataRef/filter/extent, chỉ đổi Point thành RawGoal. Thất bại trả GoalNotProjected. Thành công thì kiểm hữu hạn, chép ProjectedGoal, GoalProjected=true, tính XY/Z correction và áp cùng ngưỡng.

Nếu correction vượt ngưỡng, GoalCorrectionRejected; không tiếp tục tìm đường. Một đích có dữ liệu projection nhưng ứng dụng từ chối vẫn là ca khác với engine không chiếu được điểm.

Với N05, hộp tìm quanh Z=600, extent Z=100 không bao được mặt sàn ở Z gần 0 hoặc đỉnh tường ở Z=240. Dự kiến projection thất bại trong fixture đã khai báo. Đó là suy luận về phạm vi input; kết quả thực vẫn phải ghi từ node. Không đổi extent thành 1000 riêng ca N05 để “tự sửa marker”.

### 8.4. Find Path To Location Synchronously

Sau khi hai đầu chiếu được và đều qua cổng hiệu chỉnh, gọi node:

```text
Find Path To Location Synchronously
  Path Start = Row.ProjectedStart
  Path End = Row.ProjectedGoal
  Pathfinding Context = NavDataRef
  Filter Class = None
  Return Value -> LocalPath, kiểu NavigationPath
```

Bài chọn NavData làm context để phép tìm đường dùng cùng dữ liệu với projection. Theo [NavigationSystemV1, tài liệu API 5.5 của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/NavigationSystemV1?application_version=5.5), context của truy vấn có thể là NavigationData, Pawn hoặc Controller. Trang API này được dùng để đối chiếu hợp đồng hàm; bài **không yêu cầu chạy Python**.

Không bỏ context rồi tin rằng NavData mặc định chắc chắn là actor vừa vẽ trong viewport. Trong project một agent có thể tình cờ trùng, nhưng khi thêm dữ liệu khác, giả định đó trở thành lỗi khó phát hiện.

Giữ local reference của path trong lúc xử lý hàm. Dùng node kiểm object chung trước. Nếu không có object, PathObjectMissing. Nếu object tồn tại, đặt PathObjectPresent=true, rồi gọi hàm Is Valid của chính NavigationPath và lưu kết quả vào Row.PathValid. Khi nội dung không hợp lệ, PathInvalid.

Tiếp theo đọc Is Partial của NavigationPath và lưu PathPartial. Nếu true, sao chép Path Points vào Row.PathPoints và đặt PathPointCount bằng độ dài mảng, rồi trả PartialRejected, không công bố FullPath. Path partial không phải một tuyến đầy đủ có màu xấu; đó là một kết quả khác về khả năng nối đích.

### 8.5. Sao chép điểm và đo hình học path

Với path hợp lệ, không partial, lấy Path Points thành array local, sao chép sang Row.PathPoints. Mỗi điểm phải hữu hạn theo cùng giới hạn công cụ. Với fixture start/goal tách nhau hơn 100, yêu cầu ít nhất hai điểm.

```text
N = PathPoints.Length
Row.PathPointCount = N
nếu N < 2:
  Status = PathShapeRejected
  Reason = PATH_POINT_COUNT_TOO_SMALL
  return

StartEndpointError = Distance(PathPoints[0], ProjectedStart)
GoalEndpointError = Distance(PathPoints[N-1], ProjectedGoal)

nếu StartEndpointError > EndpointTolerance
hoặc GoalEndpointError > EndpointTolerance:
  Status = EndpointMismatch
  Reason = PATH_ENDPOINT_MISMATCH
  return

PolylineLength = 0
ForLoop i = 1 tới N-1:
  PolylineLength += Distance(PathPoints[i-1], PathPoints[i])

Status = FullPath
Reason = FULL_PATH_ON_SELECTED_NAVDATA
```

Chỉ tính tổng khi mọi điểm hữu hạn. Dùng nhánh exec sau kiểm N, không truy cập [0] hoặc [N-1] trong một biểu thức boolean trước khi kiểm array.

PolylineLength là tổng đoạn của path, không phải quãng đường đã đi, chi phí tìm đường hoặc chứng minh capsule không kẹt.

Đọc lớp NavigationPath để đối chiếu IsValid/IsPartial/PathPoints ở bản engine đang dùng; [API NavigationPath của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/NavigationSystem/UNavigationPath) mô tả đối tượng này. Trang không ghim phiên bản có thể mở nhánh mới hơn project. Nếu node/property khác tên, ghi phiên bản và điều chỉnh binding tương ứng, không bỏ cổng kiểm.

### 8.6. Lỗi công cụ không phải kết luận topology

EndpointMismatch/PathShapeRejected cần điều tra graph/mảng/đầu vào, không đổi thành “không tới được”. PathObjectMissing/PathInvalid chỉ nói query không cho nội dung dùng được; chỉ xét oracle sau khi biết hai đầu đã chiếu đúng.

## 9. Đối chiếu oracle, công bố và đọc báo cáo

### 9.1. EvaluateOracle

Tạo hàm nhận Expectation và Row, trả Row với OracleEvaluated/OraclePass. Không đổi Status hoặc điểm path để làm oracle đạt.

```text
OracleEvaluated = true

Full:
  OraclePass = (Status == FullPath)

GoalProjectionFails:
  OraclePass =
    StartProjected
    và StartXYCorrection <= 40
    và StartZCorrection <= 60
    và Status == GoalNotProjected

NoFullWithProjectedEnds:
  Hai đầu phải Projected và correction đều trong ngưỡng
  OraclePass = điều kiện hai đầu
    và Status thuộc {PathObjectMissing, PathInvalid, PartialRejected}
```

InvalidInput, PathShapeRejected và EndpointMismatch không bao giờ được oracle coi là kết quả topology đúng. GoalCorrectionRejected cũng không thay cho GoalProjectionFails. Bảng kiểm này làm ca âm có tính phân biệt: không phải bất kỳ thất bại nào cũng được tính là kiểm tra thành công.

OraclePass chỉ có nghĩa “row phù hợp giả thuyết đã khai báo cho ca ở revision này”. Không đổi nhãn thành “NPC đã đi được”. Với N03, hãy đọc: “hai đầu có điểm chiếu chấp nhận được, query không cho tuyến đầy đủ”; kết hợp audit ô kín để giải thích giả thuyết chia vùng.

### 9.2. FormatRow và summary

FormatRow in một dòng có các nhãn rõ, không cần log mọi điểm để đọc trạng thái:

```text
MuseumNavAudit Suite=<id> Case=<id> Revision=<rev>
NavData=<name> Status=<enum> Reason=<text>
StartProjected=<bool> GoalProjected=<bool>
StartCorrectionXY=<value hoặc NOT_CAPTURED>
GoalCorrectionXY=<value hoặc NOT_CAPTURED>
PathValid=<value hoặc NOT_CAPTURED>
PathPartial=<value hoặc NOT_CAPTURED>
Points=<count> Length=<value hoặc NOT_CAPTURED>
OraclePass=<bool> MovementVerified=false
```

Length chỉ có nghĩa đã tính ở FullPath. Ở PartialRejected, không in 0 như chiều dài tuyến tới đích; nếu bổ sung chiều dài partial cho chẩn đoán thì phải có tên PartialPolylineLength riêng. Báo cáo hiện tại không cần trường đó.

Summary in SuiteId, revision, số row nhận được, số OraclePass và số ca theo Status. Không dùng dòng “5/5 đi được”: N03–N05 được thiết kế không công bố tuyến đầy đủ. Nhãn phù hợp là “5/5 ca phù hợp oracle”, nếu thực sự có đủ bằng chứng.

Không lấy một ví dụ log được viết trong tài liệu làm kết quả chạy. Khi chưa triển khai, bảng quan sát giữ NOT RUN:

| Case | Dự kiến của fixture | Quan sát |
|---|---|---|
| N01 | FullPath | NOT RUN |
| N02 | FullPath qua cửa | NOT RUN |
| N03 | Hai đầu chiếu được, không FullPath | NOT RUN |
| N04 | GoalNotProjected sau khi nguồn hợp lệ | NOT RUN |
| N05 | GoalNotProjected sau khi nguồn hợp lệ | NOT RUN |

### 9.3. Vẽ theo ca, không trộn bộ dữ liệu

Bind phím 1–5 gọi ShowCase(Index). Chỉ cho phép khi State=Ready, Reports có đúng năm row và index hợp lệ. Đặt SelectedCaseIndex=Index. Không gọi lại RunCase từ ShowCase; hình phải đọc cùng row đã log.

Với FullPath, vẽ từng đoạn PathPoints nối liên tiếp, thêm độ dời hiển thị (0,0,15) cho dễ nhìn, màu xanh lam và dòng chữ SuiteId/CaseId/FULL PATH. Độ dời chỉ dùng trong hàm vẽ, không ghi lại vào PathPoints.

Với PartialRejected, kiểm lại mảng có ít nhất hai điểm và mọi vector hữu hạn trước khi vẽ màu cam, nhãn PARTIAL — NOT A FULL ROUTE; nếu không đạt chỉ in lý do, không vẽ. Với ca projection lỗi, chỉ vẽ RawGoal cùng nhãn Reason, không nối nguồn tới đích bằng một đoạn thẳng khiến người xem tưởng có tuyến. Trạng thái shape/input lỗi hiển thị đỏ cùng Reason.

Mọi primitive dùng persistent=false, duration=DebugLifetime. Không gọi vẽ mỗi Tick. Trước khi chọn ca khác, có thể chờ hình cũ hết thời hạn; nếu ảnh còn hai bộ, mã Suite/Case giúp nhận ra chúng không phải một tuyến. Không dùng màu làm tín hiệu duy nhất; nhãn chữ phục vụ cả người khó phân biệt màu.

Điểm cuối path màu xanh được vẽ gần marker không phải bằng chứng hướng dẫn viên đã tới đó. Hướng dẫn viên của fixture vẫn đứng yên; tác vụ của công cụ là trả lời câu hỏi về dữ liệu.

## 10. Nghiệm thu đầu-cuối và thay đổi có kiểm soát

### 10.1. Ba quyết định thiết kế cần bảo vệ

**Một NavData tường minh:** cùng một reference cho projection và path giảm nguy cơ đọc màu của dữ liệu này nhưng truy vấn dữ liệu khác. Đổi lại, người dựng phải gán lại reference nếu actor được tạo lại và phải audit agent settings thực.

**Điểm cố định, không random:** năm điểm tạo cùng câu hỏi mỗi lần, giúp phân biệt navigable/reachable và lỗi cao độ. Đổi lại, đây không phải thuật toán tìm điểm dừng tốt nhất cho mọi hiện vật trong museum.

**Tách query khỏi movement:** graph nhỏ, hữu hạn và báo đúng điều đã kiểm. Đổi lại, sản phẩm chưa nghiệm thu việc đi bộ. Muốn công bố NPC di chuyển cần thêm controller/path following, movement component và kết quả hoàn thành ở một vòng kiểm riêng.

**Correction gate sau projection:** không lặng lẽ đổi ý định thành một nơi khác có dữ liệu. Đổi lại, có thể từ chối marker gần mép; người dựng phải sửa nguồn hoặc chủ động đổi chính sách kèm kiểm thử, thay vì tăng extent tùy tiện.

### 10.2. Ma trận kiểm kỹ thuật

| Mã | Thao tác trong phiên phù hợp | Điều cần đối chiếu |
|---|---|---|
| A01 | Dựng nguồn R01, build và chạy bộ năm ca | Đủ năm row cùng SuiteId/revision; từng oracle độc lập |
| A02 | Xem N01 rồi N04 | N04 không kế thừa PathPoints/Length hợp lệ của N01 |
| A03 | Xem N03 | Hai projection thành công trước khi xét không-full |
| A04 | Bỏ NavDataRef trước phiên | SETUP_REJECTED, không tạo suite |
| A05 | Gán nhầm N04 vào marker East trước phiên | Spec mismatch, không tự chạy ca khác |
| A06 | Đặt SourceAuditConfirmed=false | Dừng ở preflight, không xem một ảnh xanh là đủ |
| A07 | Nhấn Space liên tiếp trong cooldown | Không tăng SuiteId cho request bị từ chối |
| A08 | Chọn ShowCase khi chưa có report | Không dereference array hoặc vẽ dữ liệu rỗng như thành công |
| A09 | Kết thúc phiên sau vẽ | Không callback/timer phát query mới |
| A10 | Tạo revision cửa bịt kín rồi build lại | N02 không còn được giữ oracle Full cũ; hồ sơ biến thể riêng |
| A11 | Mở một lối thật vào ô kín rồi build lại | N03 phải đổi dữ kiện/oracle ở phiên mới, không ghép log R01 |
| A12 | Đổi Draw Offset | Hình đổi độ cao vẽ, không coi đó là thay đổi sàn/path |

A10/A11 là biến thể thủ công để học quan hệ nguồn–dữ liệu, không phải tính năng động của BP_NavAudit. Nếu thay bộ oracle, lưu bản cấu hình biến thể có revision tương ứng. Bản nền vẫn giữ năm ca đã định, không sửa file nguồn trong lúc đang chạy để “cập nhật kết quả”.

Không yêu cầu chính xác số điểm hoặc độ dài N02 trên mọi bản engine. Tuyến có thể có số corner khác theo độ phân giải và thuật toán. Oracle dựa trên tính đầy đủ/đầu mút và cấu hình, không dựa một hình gấp khúc được đoán trước.

### 10.3. Hồ sơ bàn giao

Giao geometry/collision cùng revision, agent/NavData/settings hiệu lực, graph hoàn chỉnh, năm row và bằng chứng từng ca. Giữ danh sách sai khác và giới hạn: static, chưa movement, chưa đo performance. Nếu chỉ dựng graph thì mô tả đúng mức đó; runtime vẫn NOT RUN.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có và hệ quả | Cách sửa có mục tiêu |
|---|---|---|
| Không thấy xanh dù có sàn | Show flag tắt hoặc bounds không bao geometry, dẫn tới đoán sai về dữ liệu | Kiểm viewport, volume world bounds rồi collision; không đổi agent ngay |
| Bounds rất lớn nhưng vẫn trống | Sàn không xuất navigation hoặc thiếu collision phù hợp, nên nới bounds không giải quyết đầu vào đang thiếu | Xem collision và Can Ever Affect Navigation, build lại cùng cấu hình rồi kiểm vùng sàn cần hỏi |
| Xanh bên trong ô kín nên báo “tới được” | Nhầm projection với connectivity, dẫn tới công bố tuyến không có bằng chứng nối nguồn–đích | Giữ hai đầu chiếu và hỏi path đầy đủ từ Start cụ thể; giữ N03 để kiểm phân biệt |
| N04 lại có tuyến N01 | Dùng lại struct/mảng cũ sau nhánh lỗi làm ca mới nhận đường và length của ca trước | Make row mới, return sớm và format theo cờ captured; thử chuỗi N01→N04 |
| Marker cao vẫn được nhận | Extent quá rộng và không có correction gate làm đích tầng khác bị nhận như cùng ý định | Ghi Raw/Projected, xét riêng sai lệch XY/Z; sửa marker nguồn hoặc chính sách có revision |
| Xanh nổi cao hơn sàn | Draw Offset chỉ dịch minh họa; lấy nó làm cao độ query sẽ đổi dữ kiện thật để sửa một vấn đề hiển thị | Đọc setting vẽ, không cộng offset ấy vào query; đối chiếu Raw/Projected trước khi sửa geometry |
| Qua cửa trên ảnh nhưng query không full | Dữ liệu cũ, clearance hoặc cấu hình agent khác có thể làm ảnh và query trả lời hai nguồn khác nhau | Đối chiếu build/revision, collision cửa, NavData và resolution từng biến; chưa đủ bằng chứng thì chưa kết luận engine sai |
| Query full nhưng NPC không nhúc nhích | Công cụ không phát movement request, nên FullPath không bao hàm một cuộc đi bộ đã diễn ra | Không coi đó là lỗi NavMesh; nghiệm thu movement ở luồng riêng và giữ MovementVerified=false tại đây |
| Path khác null được tính đạt | Bỏ IsValid/IsPartial và đầu mút khiến object tồn tại bị đánh đồng với tuyến đầy đủ | Kiểm đủ tầng, không tự nối partial tới raw goal; giữ status có tên cho nhánh chưa đạt |
| Đích bị chiếu sang vị trí khác | Projection tìm điểm gần không bảo toàn ý nghĩa marker, có thể nhận một nơi ứng dụng không cho phép | Áp correction gate và ghi Raw/Projected cùng lý do từ chối; không tăng extent đến khi “thành công” |
| Đổi capsule nhưng kết quả vẫn như cũ | Query đang dùng dữ liệu agent cũ, nên hình nhân vật mới không thay được footprint của dữ liệu | Audit và rebuild NavData cho hợp đồng mới, ghi revision mới; không suy từ mesh nhân vật |
| Bấm kiểm nhiều lần làm khựng | Query đồng bộ mỗi frame hoặc thiếu giới hạn có thể dồn công việc lên game thread | Giữ request hữu hạn/cooldown; đo theo môi trường cụ thể trước khi thiết kế lịch query lớn |

Đây là giả thuyết khoanh vùng, chưa phải chẩn đoán project. Giữ revision và thay một biến mỗi lần.

## 12. Bài thực hành

Mỗi bài dùng dữ kiện riêng, không cộng dồn sửa đổi của bài trước vào fixture nền. Bài 1–2 đọc các cổng dữ liệu, bài 3–4 xử lý bằng chứng và lỗi trạng thái, bài 5 tổng hợp báo cáo bàn giao. Viết kết luận và lý do trước khi mở đáp án; câu trả lời cần nêu dữ liệu nào đã có và điều gì vẫn chưa được chứng minh.

### Bài 1 — Hai điểm xanh, một tuyến thiếu

N03 có StartProjected=true, GoalProjected=true, correction mỗi trục trong ngưỡng; path object hợp lệ nhưng IsPartial=true. Người thiết kế đề nghị nối thêm đoạn thẳng từ điểm cuối path tới Enclosed và đổi màu xanh. Hãy nêu status, oracle và cách giải thích cho người dựng level.

### Bài 2 — Projection không bảo toàn ý định

Ở một biến thể có ghi rõ extent lớn hơn, RawGoal=(1000,-600,600), ProjectedGoal=(1000,-600,8). MaxZCorrection vẫn 60. Projection trả true. Tính correction, quyết định có gọi tìm đường không và nêu dữ liệu nào cần giữ trong báo cáo.

### Bài 3 — Hai vòng kiểm khác revision

Một ảnh R01 cho thấy cửa giữa hai gian mở. Log N02 thuộc R02 sau khi cửa đã bịt kín và build lại. Log không FullPath. Có thể dùng ảnh R01 để báo bộ kiểm sai không? Hãy đề xuất bộ bằng chứng tối thiểu cho kết luận ở R02.

### Bài 4 — Kết quả bị dùng lại

N01 trả FullPath với mảng ba điểm. Ở ca N04, projection goal=false nhưng UI vẫn hiện length của N01 và status Success. Xác định hai lỗi thiết kế, nêu đường dữ liệu cần sửa và một test hồi quy cụ thể.

### Bài 5 — Có path nhưng chưa có cuộc đi bộ

Một row N02 qua đủ cổng, hai endpoint errors dưới 10, và oracle đạt. Hướng dẫn viên đứng yên vì không nhận Move To. Hãy viết hai câu báo cáo: một câu được phép kết luận từ công cụ, một câu phải để chưa xác nhận. Sau đó lập một phiếu bàn giao ba hàng: nhận diện dữ liệu, điều đã kiểm và giới hạn xác nhận. Nêu những trường cần đính kèm để người khác không ghép row này với geometry hoặc ca của phiên khác; không tự bổ sung số đo chưa được cung cấp.

<details>
<summary>Đáp án và lý do đối chiếu bài thực hành</summary>

1. Status=PartialRejected. Oracle của N03 có thể đạt vì hai đầu đã chiếu đúng và query không cung cấp tuyến đầy đủ; cần giữ bằng chứng ô kín cùng revision. Không nối thêm đoạn để giả làm đường qua tường. Giải thích rằng điểm bên trong có dữ liệu cục bộ nhưng query từ Start chưa nối tới đích.
2. Z correction bằng 592, vượt 60. GoalProjected vẫn true, nhưng status GoalCorrectionRejected; không tìm đường. Giữ cả raw/projected, extent, correction và reason để phân biệt engine tìm được dữ liệu với ứng dụng chấp nhận ý định.
3. Không. Hai bằng chứng trả lời hai nguồn khác nhau. Cần geometry/collision R02, settings/NavData R02, build đã hoàn tất, marker và row N02 của R02. Chỉ sau đó mới phân tích trạng thái; không lấy ảnh cũ làm oracle mới.
4. Lỗi dùng lại dữ liệu row/mảng và lỗi format coi số mặc định/cũ là số đo hiện tại. Make row mới mỗi ca; false projection return GoalNotProjected; format length NOT_CAPTURED. Test chạy N01→N04, xác nhận row N04 không có tuyến đầy đủ/length hợp lệ và không vẽ đường N01 dưới CaseId N04.
5. Có thể viết: “Trong revision và NavData đã ghi, query trả tuyến đầy đủ giữa hai điểm chiếu đã chấp nhận.” Chưa thể viết: “NPC đã đi đến East”; movement không được phát và không có bằng chứng hoàn thành. Phiếu ba hàng phù hợp là: nhận diện gồm engine/build/map, revision, NavData/agent và SuiteId/CaseId; điều đã kiểm gồm Raw/Projected, correction, status, endpoint errors và oracle của chính row; giới hạn gồm level tĩnh, query không phát movement và chưa đo performance. Trường nào đề chưa cho chỉ ghi cần đính kèm, không bịa giá trị. Phiếu này giữ lời kết luận cùng phạm vi dữ liệu tạo ra nó.

</details>

## 13. Câu hỏi tự kiểm tra

1. NavMeshBoundsVolume có tự tạo bề mặt đi bộ cho một khoảng không có sàn không?
2. Vì sao một vị trí nằm trên NavMesh chưa đủ nói nó reachable từ Start?
3. Query Extent khác MaxXYCorrection/MaxZCorrection ở vai trò nào?
4. Vì sao cần cùng NavData và filter cho projection với path?
5. Is Valid object khác Is Valid của NavigationPath thế nào?
6. Tại sao row mang PathObjectMissing không được hiểu PathPartial=false là “tuyến không partial”?
7. Có thể lấy PolylineLength làm quãng đường nhân vật đã đi không?
8. SourceAuditConfirmed=true có thay được bằng chứng build/navigation revision không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Bounds chỉ khoanh phạm vi sinh dữ liệu; phải có geometry và cấu hình phù hợp. Nới volume qua khoảng không không cung cấp collision sàn mà thuật toán cần dùng.
2. Nó có thể thuộc một đảo polygon tách rời; reachable còn phụ thuộc điểm nguồn, kết nối, dữ liệu và filter. Bởi vậy N03 cần xác nhận hai projection trước, rồi hỏi một tuyến đầy đủ giữa chính hai điểm ấy.
3. Extent giới hạn vùng tìm ứng viên projection; correction gate quyết định ứng dụng có chấp nhận sự dịch ý định tới ứng viên đó hay không. Projection true nhưng correction quá lớn phải giữ hai sự thật riêng, không sửa bool thành false.
4. Nếu khác, hai tầng có thể trả lời cho footprint hoặc chính sách đi khác nhau. Kết quả ghép lại không còn chứng minh đúng câu hỏi ban đầu; nên ghi NavData/filter hiệu lực, không chỉ chụp màu viewport.
5. Bước đầu kiểm reference còn dùng được; bước sau kiểm nội dung đường điều hướng. Một object tồn tại không bảo đảm path đầy đủ, và vẫn cần kiểm partial/đầu mút.
6. Bool ấy chưa được đọc từ path; false là giá trị khởi tạo. Phải xét cờ/tầng đã hoàn tất trước khi diễn giải.
7. Không. Nó chỉ là tổng các đoạn trong dữ liệu path của request, chưa có movement hay vị trí nhân vật theo thời gian.
8. Không. Checkbox là dấu xác nhận nguồn đã audit, không phải phép đo tự động. Hồ sơ phải cho thấy geometry, settings và build cùng revision.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] Đúng một level tĩnh, một cấu hình tác nhân và một NavData được gán.
- [ ] Geometry/collision, bounds và revision có hồ sơ kiểm tra.
- [ ] Các marker đủ sáu instance, đúng id/tọa độ và không ảnh hưởng navigation.
- [ ] Radius/height tham chiếu khớp hợp đồng, không suy từ mesh render.
- [ ] Build navigation hoàn tất sau thay đổi nguồn cuối cùng.
- [ ] Raw và Projected được giữ riêng, projection false không dùng vector đầu ra.
- [ ] Correction gate không bị thay bằng cách tăng extent tùy tiện.
- [ ] Path object, nội dung, partial, array và endpoints được kiểm theo thứ tự.
- [ ] Row mới không giữ mảng/length của ca trước khi gặp lỗi.
- [ ] Oracle ca âm không coi mọi loại thất bại là PASS; N03 thiếu polygon đích không được tính là kiểm được đảo tách rời.
- [ ] Log/hình cùng SuiteId, CaseId, revision; hình debug không thay dữ liệu.
- [ ] Không có query trên Tick hoặc movement request ngoài phạm vi.
- [ ] Các bài tập/tự kiểm tra có lời giải thích và được tự làm trước khi mở.
- [ ] Runtime chưa thực hiện được ghi NOT RUN, không điền số dự kiến thành quan sát.

## 15. Tài liệu tham khảo

- [Basic Navigation, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/basic-navigation-in-unreal-engine?application_version=5.6): tạo bounds, quan sát navigation và phân biệt các lớp dữ liệu.
- [ProjectPointToNavigation, Blueprint API 5.4](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/AI/Navigation/ProjectPointToNavigation?application_version=5.4): tên pin Point, Nav Data, Filter Class, Query Extent cùng bool/điểm đầu ra.
- [NavigationSystemV1, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/NavigationSystemV1?application_version=5.5): đối chiếu context tìm đường, projection và trạng thái build; chỉ là tài liệu API, không yêu cầu Python.
- [NavigationPath API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/NavigationSystem/UNavigationPath): kiểm đối tượng đường, partial và dữ liệu điểm.
- [Navigation Mesh Settings](https://dev.epicgames.com/documentation/unreal-engine/navigation-mesh-settings-in-the-unreal-engine-project-settings): đối chiếu cấu hình sinh/hiển thị của dữ liệu navigation.
- [Optimizing Navigation Mesh Generation Speed](https://dev.epicgames.com/documentation/en-us/unreal-engine/optimizing-navigation-mesh-generation-speed-in-unreal-engine): đánh đổi độ phân giải và chi phí tạo dữ liệu.

Các trang không ghim phiên bản có thể mở ở nhánh hiện hành 5.8/5.9, còn fixture chưa xác nhận bản engine của project. Ghi bản thực dùng và đối chiếu node/header tương ứng khi triển khai; không suy bản engine từ nhánh mặc định website. Tài liệu này không xác nhận đã build hoặc chạy level.
