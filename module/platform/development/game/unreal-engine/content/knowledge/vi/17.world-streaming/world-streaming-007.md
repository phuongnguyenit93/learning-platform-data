# Tạo HLOD và đánh giá sự thay đổi chất lượng ở khoảng cách xa

> **Trọng tâm:** Một nhà trưng bày vẫn hiện ở xa chưa chứng minh HLOD đang được dùng; một mesh ít tam giác hơn cũng chưa chứng minh ảnh cuối đủ tốt. Bài này dựng một cụm nhà bảo tàng ảo, sinh đại diện HLOD, rồi so sánh hình học, vật liệu và chuyển tiếp ở các góc nhìn đã chốt.
>
> **Nguyên tắc cốt lõi:** Giữ riêng nguồn biên soạn, sản phẩm build, trạng thái streaming và hình ảnh quan sát. Mỗi kết luận phải gắn với đúng revision, vị trí nhìn và loại bằng chứng. Không lấy việc gọi build thành công thay kiểm ảnh, hoặc lấy ảnh đẹp thay số đo chi phí.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt LOD của một Static Mesh với HLOD đại diện cho một cụm nội dung trong World Partition.
- Chọn đối tượng nên tham gia HLOD từ vai trò hiển thị, không gom cả tương tác, giao diện hay vật thay đổi theo phiên.
- Dựng cụm hình học có chi tiết kiểm tra rõ, gán HLOD Layer, build và kiểm kê sản phẩm sinh ra.
- Tạo ảnh đối chứng cùng góc nhìn nhưng ghi đúng sự khác nhau giữa nguồn được giữ nạp và điều kiện streaming thông thường.
- Kiểm tra silhouette, khoảng trống, mảng màu, tiếp đất và thay đổi theo thời gian mà không nhầm ảnh tĩnh với chuyển tiếp.
- Tổ chức một công cụ Blueprint chỉ giữ dữ liệu quan sát và hạ tầng thường trú, không vô tình giữ Actor nguồn sống.
- Bàn giao kết luận chất lượng có điều kiện, kèm PASS, FAIL, INCONCLUSIVE hoặc NOT RUN và các câu hỏi chưa được trả lời.

Bài thuộc chương Thế giới và streaming của module Unreal Engine với Blueprint và C++. Dùng Editor sinh HLOD, Blueprint quản lý góc nhìn; cần biết component, Pawn–PC, World Partition, struct và timer.

**Giới hạn xác nhận:** chưa tạo project, build HLOD, biên dịch Blueprint, chạy PIE/Standalone, đóng gói hoặc đo hiệu năng của fixture này. Các bảng dưới đây là thiết kế và Expected; mọi runtime bắt đầu là **NOT RUN**, mọi đánh giá ảnh là **NOT OBSERVED**, mọi kết luận chi phí là **NOT MEASURED**. Không có lượt người dùng, ảnh hay log thực nghiệm được ngụ ý.

Tài liệu đối chiếu UE 5.6/API 5.5. Ghi engine thực và runtime hash/HLOD setup hiệu lực; không suy cấu hình từ ảnh phiên bản khác.

## 1. HLOD giải quyết câu hỏi nào?

Ba nhà trưng bày ở cuối vườn vẫn góp vào nhận diện không gian dù nội dung gần không cần hiện diện đầy đủ. Nhưng phải tách hai câu hỏi: đại diện xa có giữ ý nghĩa hình ảnh không, và nó có lợi trên nền tảng đích không?

Theo [World Partition HLOD của Epic, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/world-partition-hierarchical-level-of-detail-in-unreal-engine?application_version=5.6), HLOD được sinh trước rồi hệ streaming thay thế nguồn bằng đại diện ở runtime. Nó không trở thành bản sao mọi hành vi của Actor gốc.

[Creating and Using LODs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-lods-in-unreal-engine?application_version=5.6) giúp phân biệt LOD của một Static Mesh với đại diện của một cụm nội dung. Fixture dùng mesh một LOD và tắt Nanite để giảm biến số, không phải khuyến nghị hai hệ không thể cùng dùng.

“Xa” phải kèm camera/FOV, viewport và cấu hình ảnh. Cùng cách nhà 400 mét nhưng khác FOV chưa phải cặp đối chứng. Cũng không cam kết một khoảng cách tới tâm nhà là ranh đổi biểu diễn: bounds, cell và source khác vẫn tham gia. Station FAR là vị trí yêu cầu, không phải chứng nhận source đã unload.

Bài kiểm chất lượng nhìn có điều kiện. Không có số giảm draw call, memory hay tăng FPS vì chưa đo. Ảnh đẹp không thay benchmark; mesh ít tam giác không thay kiểm cửa, mái và màu.
## 2. Chọn nguồn và bảo vệ ý nghĩa

Chỉ kiến trúc và trang trí tĩnh tham gia HLOD. HUD, Pawn/PC, công cụ ghi lượt, mặt đất thường trú, vùng tương tác và thông tin bắt buộc đọc không thuộc nguồn. Nhà không có cửa động hoặc material đổi theo gameplay. Proxy tĩnh không tự cập nhật ý nghĩa một bảng thông báo.

Công cụ giữ manifest dạng String/Name, không giữ hard reference tới nhà, component nguồn hoặc HLOD Actor sinh. Không quét mọi nhà rồi giữ chúng trong mảng để “kiểm unload”. Chất lượng collision không được suy từ ảnh; Pawn camera không collision nên không cần bề mặt proxy để vận hành.

Baseline chọn **Merged Mesh**: tập khối cứng và cửa thật cho phép kiểm bài toán gộp trước khi thêm xấp xỉ mạnh. Một biến thể Simplified chỉ được xét trong vòng riêng. Layer, membership và output là ba bằng chứng; chọn đúng tên trong UI chưa chứng minh mọi nguồn đã đóng góp.
## 3. Quy trình và loại bằng chứng

```mermaid
flowchart TD
    A[Khóa mục tiêu ảnh và revision] --> B[Audit nguồn tĩnh]
    B --> C{Nguồn và membership đúng?}
    C -->|Không| D[Sửa nguồn trước build]
    D --> B
    C -->|Có| E[Sinh và lưu HLOD]
    E --> F{Build có hồ sơ hợp lệ?}
    F -->|Không| G[Giữ BUILD NOT VERIFIED]
    G --> E
    F -->|Có| H[Khóa camera và render profile]
    H --> I[Đặt một station]
    I --> J[Đọc lại pose và source]
    J --> K{Đủ cổng phiên quan sát?}
    K -->|Không| L[Invalid hoặc Inconclusive]
    K -->|Có| M[Thu ảnh sạch và ảnh chẩn đoán riêng]
    M --> N[So silhouette khoảng trống màu nền]
    N --> O[Quan sát chuyển tiếp riêng]
    O --> P[Quyết định chấp nhận sửa hoặc hoãn]
    P --> Q[Chuyển giao bằng chứng và giới hạn]
```

Màu chẩn đoán giúp xác định biểu diễn, còn ảnh Lit giúp đánh giá ảnh cuối. Một ảnh có màu chẩn đoán không thể thay ảnh mảng màu thật. Ngược lại, ảnh Lit đơn lẻ thường không đủ để nhận diện chắc nguồn hay proxy.

Có bốn cổng không bù được cho nhau:

| Cổng | Bằng chứng tối thiểu | Không được dùng thay thế |
|---|---|---|
| Nguồn | Layout, mesh/material, membership, revision | Ảnh nhà nhìn đúng |
| Build | Cách gọi, log kết thúc, asset/actor sinh, thời điểm | Dấu “đã nhấn Build” |
| Phiên nhìn | Camera/readback, render profile, source setup, trạng thái quan sát | Chỉ tên file FAR |
| Chất lượng | Cặp ảnh/clip cùng điều kiện và rubric | Số tam giác ít hơn |

Tới cổng nào chưa có bằng chứng thì dừng kết luận ở cổng đó. Ví dụ build có lỗi vật liệu nhưng Editor còn proxy cũ: cổng nguồn mới đã khác cổng build; không dùng ảnh cũ xác nhận revision mới.

## 4. Sản phẩm mẫu: Museum Distant Pavilion Lab

### 4.1. Đầu ra cụ thể

Người dựng bàn giao một map World Partition, ba nhà khối, một layer Merged, bộ HLOD đã sinh, Pawn quan sát có nguồn streaming riêng, PC/HUD, manifest và hồ sơ từng station.

Sản phẩm không tự phân tích pixel, tự chấm chất lượng hay tự báo HLOD đang render. Blueprint chỉ bảo vệ điều kiện lấy mẫu và ghi những gì nó thực sự đọc được. Phần xác minh biểu diễn dùng công cụ engine và đối chứng do người thực hiện ghi lại.

| Nguồn | Tên đề nghị | Vai trò |
|---|---|---|
| Map | L_MuseumDistantPavilion | Chứa đúng fixture |
| Mesh | SM_LabCube100 | Khối 100 cm, scale theo bảng |
| Material | M_LabIvory, M_LabBlue, M_LabOchre | Opaque, màu hằng |
| HLOD Layer | HL_PavilionMerged | Gộp nguồn tĩnh |
| Pawn | BP_HLODObserver | Camera, source, state machine |
| Controller | BP_HLODReviewPC | Route input và sở hữu HUD |
| Widget | WBP_HLODReview | Snapshot chữ, không giữ source ref |
| Actor trợ giúp | BP_ReferenceSource | Chỉ giữ nguồn tham chiếu tại cụm nhà |
| GameMode | GM_HLODReview | Dùng đúng PC và Pawn |

Đặt asset trong namespace riêng, không dùng chung layer với map sản xuất.

### 4.2. Hình học nguồn có thể dựng lại

Đơn vị cm. Ba tâm nhà là H0=(-4000,12000,0), H1=(0,12000,0), H2=(4000,12000,0). Mỗi hàng dưới đây là offset từ tâm nhà, kích thước là **đầy đủ**, không phải extent. Y âm là mặt trước.

| Phần | Offset tâm | Kích thước đầy đủ | Vật liệu |
|---|---|---|---|
| Slab | (0,0,-40) | (3600,2400,80) | Ivory |
| Back | (0,1200,800) | (3600,120,1600) | Ivory |
| SideL | (-1800,0,800) | (120,2400,1600) | Ivory |
| SideR | (1800,0,800) | (120,2400,1600) | Ivory |
| FrontL | (-1150,-1200,800) | (1300,120,1600) | Ivory |
| FrontR | (1150,-1200,800) | (1300,120,1600) | Ivory |
| Lintel | (0,-1200,1450) | (1000,120,300) | Ivory |
| Roof | (0,0,1640) | (3720,2520,80) | Blue |

Từ bảng, mép trong FrontL là X=-500, FrontR là X=500; mặt dưới Lintel là Z=1300. Khoảng mở danh nghĩa rộng 1000 cm và cao 1300 cm. Đây là phép tính từ nguồn, không phải kết quả kiểm proxy.

Thêm hai panel màu mỗi nhà: offset (-1150,-1265,800) và (1150,-1265,800), kích thước (600,10,500), vật liệu Ochre. Mặt trước panel ở Y=-1270; mặt trước tường ở Y=-1260, nên panel nằm ra phía trước 10 cm, không nằm cùng mặt gây z-fighting.

Thêm bốn bệ nhỏ mỗi nhà tại offset (-1000,-1800,100), (1000,-1800,100), (-1000,1800,100), (1000,1800,100); kích thước (120,120,200), vật liệu Blue. Chúng là chi tiết nhỏ có thể mất ý nghĩa ở xa nhưng không được dùng làm chỉ dẫn bắt buộc.

Mỗi nhà có 8 khối kiến trúc + 2 panel + 4 bệ = 14 StaticMeshActor; ba nhà có **42 Actor nguồn**. Không suy từ 42 rằng build phải tạo đúng một HLOD Actor hoặc đúng 42 component trong đầu ra. Cell và builder quyết định sản phẩm cụ thể; phải kiểm kê thực.

Tất cả nguồn: Mobility Static, không simulate, không animation, không đổi material runtime, Nanite tắt trong asset dùng cho bài. Dùng mesh cube có một LOD. Đặt tên theo H0_Roof, H1_FrontL… để audit, nhưng đừng dùng tên chứa HLOD làm bằng chứng nó đã được build.

Mặt đất thường trú là một cube lớn: tâm (0,-10000,-150), kích thước (140000,160000,100), màu xám trung tính. Không đưa nó vào HLOD. Nó chỉ làm nền/đường chân nhà trong ảnh, không phải Landscape; vì vậy bài không trộn thêm builder dành riêng cho địa hình.

### 4.3. Camera và bảng station

Camera của Pawn có relative location=(0,0,0), relative rotation=(0,0,0), FOV=70 độ. Pawn không movement component, không collision, không gravity. PC không nối AddControllerYawInput/Look; vị trí và rotation chỉ do RequestStation đặt.

Điểm nhìn về chung T=(0,12000,800). Rotation được tính bằng Find Look at Rotation từ station tới T. Đây là node tính toán góc cho camera ảo, không phải điều khiển thiết bị ngoài đời.

| StationId | Camera world location | Mục đích |
|---|---|---|
| N | (0,6500,700) | Kiểm nguồn gần, cửa và panel |
| M | (0,-8000,800) | Mặt chính ở khoảng trung |
| F | (0,-40000,900) | Silhouette tổng thể từ xa |
| O | (18000,-22000,1400) | Góc chéo, mái và mặt bên |
| B | (0,-14000,800) | Điểm khởi đầu quan sát quanh vùng chuyển tiếp |

N/M/F/O là bốn điểm chụp cố định. B chỉ dành protocol chuyển tiếp riêng, không tự nhập vào cặp ảnh tĩnh. Khoảng cách không được dùng làm oracle cho cell resident.

Cặp ảnh cùng viewport 1920×1080, FOV, pose đọc lại, render profile và build revision. Nếu thiết bị không đáp ứng, tạo profile mới cho cả hai; không kéo giãn ảnh sau.

### 4.4. Cấu hình streaming và hai loại đối chứng

Bật World Partition streaming. Bản nền có một partition/grid nguồn với cell size thiết kế 3200 cm và loading range 6000 cm. HLOD đầu tiên có cell size thiết kế 12800 cm và loading range 100000 cm, không parent layer trong bài nền.

Đây là tham số fixture, không mặc định. Với Runtime Spatial Hash, đối chiếu các ô của grid/layer. Với Runtime Hash Set, đối chiếu partition/HLOD setup trong World Settings. Tên và chỗ đặt có thể khác theo engine: ghi class hash, tên partition, các giá trị hiệu lực và ảnh UI vào GridEvidenceId trước khi build. Nếu phiên bản không thể biểu diễn chính xác cấu hình ấy, tạo fixture revision mới và giải thích, không tự coi giá trị ở layer cũ là đã điều khiển hash mới.

Nguồn bình thường là component trên Observer, Target State Activated, enabled khi hoạt động, shape mặc định của grid, không lọc target grid riêng. PC tắt Enable Streaming Source. Không đặt nguồn phụ nào khác trong map runtime.

ReferenceSource nằm cố định tại (0,12000,800), không spatially loaded, mặc định component disabled. Cho nó custom sphere radius 15000 cm, không dùng grid loading range cho shape này; Target State Activated. Nó không có mesh, Tick hay reference tới 42 nguồn.

Hai profile có chủ ý khác nhau:

- **ACTUAL:** ReferenceSource disabled; chỉ Observer source. Dùng để xét HLOD xuất hiện theo streaming thật của fixture.
- **SOURCE_REFERENCE:** ReferenceSource enabled để giữ vùng nhà nguồn phục vụ ảnh đối chứng cùng camera. Đây không phải điều kiện đo hiệu năng ACTUAL.

Nguồn tham chiếu không được bật “cho chắc” rồi quên trong cặp ACTUAL On/Off. Camera F đứng xa vẫn có thể nhìn nguồn được giữ nạp bởi một nguồn khác; đó chính là lỗi bài muốn làm rõ.

Theo [World Partition, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.6), source và cấu hình partition là một phần quyết định nội dung được nạp. Bài dùng điều đó để thiết kế đối chứng, không coi khoảng cách tới camera là dữ kiện duy nhất.

### 4.5. Vì sao thiết kế như vậy?

| Quyết định | Lý do trong bài | Đánh đổi cần giữ |
|---|---|---|
| 42 khối đơn giản | Có inventory và lỗ cửa tính tay được | Không đại diện mọi kiến trúc sản xuất |
| Một LOD, Nanite tắt | Giảm biến làm ảnh đổi ngoài HLOD | Chưa kết luận cho pipeline Nanite |
| Chỉ vật liệu opaque hằng | Dễ tách sai khác màu và hình | Chưa kiểm masked, translucent hay WPO |
| Không có logic trên nhà | Không biến proxy thành phụ thuộc gameplay | Không thử tương tác khi nguồn unload |
| Nguồn tham chiếu riêng | Có ảnh nguồn từ cùng camera xa | Hai profile khác residency, không so chi phí trực tiếp |
| Observer giữ giá trị thuần | Không giữ source Actor qua hard ref | Không có tự động chứng nhận từng nhà đã unload |
| Chẩn đoán và ảnh sạch riêng | Xác định biểu diễn khác đánh giá mỹ thuật | Phải giữ cặp hồ sơ, không chỉ một ảnh |

Đường bàn giao phải nối nguồn→build→station→ảnh→quyết định; sửa Roof mà vẫn dùng BuildId cũ làm đứt chuỗi.

Ngoại lệ rõ ràng: nếu một phiên không chứng minh được ACTUAL F đang xem proxy, hãy ghi Representation=UNVERIFIED và QualityStatus=INCONCLUSIVE. Không dời camera tới một điểm khác mà vẫn giữ StationId F để tạo kết quả mong muốn.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–10 triển khai cùng một Museum Distant Pavilion Lab: audit nguồn → build có hồ sơ → bind công cụ → đặt station → qua cổng streaming → thu ảnh và chẩn đoán → quyết định. Đầu vào bàn giao là PAV-R01, HL-R01, GridEvidence, BuildId và CP01; đầu ra là asset/graph đầy đủ cùng hồ sơ từng vế R/A/Z, không chỉ một ảnh nhà còn hiện ở xa.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Inventory 42 Actor, cửa/panel, membership và revision đúng bảng | Sửa nguồn trước build; ảnh nguồn đẹp không thay kiểm kê |
| Build | Source/Layer/Grid revision, log kết thúc và output inventory cùng BuildAttemptId | Giữ Failed/Unknown/OldOutputOnly; không dùng proxy cũ xác nhận nguồn vừa sửa |
| Khởi tạo và nhận ý định | Một PC–Observer đúng owner, hai source đọc lại và request được ACCEPT với serial mới | Giữ SetupError/REJECT; không đếm một click bị từ chối là lượt quan sát |
| Điều kiện quan sát | Pose, profile, completion được hỏi đúng nguồn và gap/deadline cùng request | Giữ Invalid/Inconclusive và dữ kiện cuối; không tăng cửa sổ giữa lượt để lấy ảnh |
| Ảnh và biểu diễn | Ảnh sạch, chẩn đoán, EvidenceId và nhãn representation cùng station/build/profile | Chưa xác minh thì UNVERIFIED; Recorded không tự tạo ảnh hoặc chứng nhận proxy |
| Kết luận và chuyển giao | Rubric từng miền, quyết định sửa một biến, unknowns và cleanup có dấu vết | Giữ NOT RUN/NOT OBSERVED/NOT MEASURED đúng loại; không lấy chất lượng bù chi phí |

Bảy lựa chọn ở mục 4.5 cần dấu vết tương ứng, không chỉ được nhắc trong thuyết minh. Chẳng hạn, inventory bảo vệ lý do dùng khối đơn giản; R/A cùng pose nhưng khác source profile bảo vệ vai trò nguồn tham chiếu; ảnh chẩn đoán gắn đúng ảnh Lit bảo vệ việc tách nhận diện biểu diễn khỏi chấm mỹ thuật. Người nhận phải giải thích được đường từ một mã H17 tới các hồ sơ ấy.

**Ngoại lệ cần bàn giao rõ:** request F/ACTUAL đã Recorded nhưng hồ sơ chỉ có ảnh Lit, thiếu bằng chứng cell/biểu diễn. Giữ report thao tác và ảnh hiện có, đánh Representation=UNVERIFIED rồi hoãn quyết định chất lượng HLOD. Không đổi StationId hoặc bật nguồn tham chiếu âm thầm để lấp khoảng thiếu. Nếu cần sửa, thu một request mới theo đúng profile và giữ dấu vết của lượt cũ.

## 5. Tạo layer, gán nguồn và audit output

### 5.1. Dựng đúng nguồn

Tạo map thử riêng, không dùng map sản xuất. Loại hoặc ghi rõ nội dung template ngoài fixture trước audit. Bản nền chỉ có mặt đất, ba nhà và hạ tầng ở mục 4.

SM_LabCube100 phải có bounds 100 cm và pivot giữa trước scale. Nhập transform số, kiểm mặt ngoài sau scale. Dùng orthographic Front/Top để kiểm cửa và panel, rồi Lit ở N/O. Cửa là khoảng trống giữa khối, không phải material tối hoặc opacity.

Kiểm đủ 42 Actor theo inventory: mesh/material/mobility/transform, không animation hay Nanite. Spot-check giúp tìm lỗi nhưng không thay audit toàn bộ. Ghi SourceRevision=PAV-R01, giữ SourceAudit=NOT RUN nếu chưa thực hiện.

### 5.2. HL_PavilionMerged

Tạo HLOD Layer trong nhóm World của Content Browser. Chọn Merged Mesh, Parent=None. Chọn source LOD cụ thể 0 và Merge Materials=false nếu tùy chọn tương ứng hiện đúng trong phiên bản. Ba material opaque dùng màu hằng, không WPO hoặc phụ thuộc vị trí Actor.

LayerManifest ghi LayerPath, Type, source LOD policy, MergeMaterials, Parent, LayerRevision=HL-R01, EngineVersion và GridEvidenceId. Chụp đầy đủ các settings còn lại, giữ nguyên giữa lượt. Ô không nêu không có nghĩa không quan trọng.

Nếu engine không chấp nhận cấu hình, dừng và ghi thông báo thực; không đổi builder rồi vẫn gọi HL-R01. Không cần custom modifier hay chuỗi parent trong bài nền.

### 5.3. Membership và output

Gán HL_PavilionMerged tường minh cho 42 nguồn. Kiểm Include Actor/Component in HLOD, visible, mobility và Is Spatially Loaded theo UI thực. Hạ tầng/mặt đất không spatially loaded, không tham gia HLOD. Không để cube nền khổng lồ lọt cluster.

Ca âm bỏ H1_Roof khỏi HLOD có revision PAV-NEG01 riêng. Sau ca phải khôi phục R01 và build lại; không bù bằng cho mái thường trú.

Không buộc số output bằng ba nhà hay 42 nguồn. Ghi inventory HLOD Actor/asset sinh, layer/bounds và dữ kiện builder cung cấp; trường chưa đọc được là NOT AVAILABLE. Không sửa proxy tay rồi quên build sau có thể tạo lại. Cửa nguồn đúng chưa nghiệm thu cửa proxy.
## 6. Build, lưu và quản lý revision

### 6.1. Thực hiện có hồ sơ

Lưu source/layer/map, kết thúc Play, dùng Build > Build HLODs trên đúng map fixture. Đọc lựa chọn/log của engine đang cài. Không chạy xóa HLOD trên map khác.

[Builder Commandlet Reference, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/world-partition-builder-commandlet-reference?application_version=5.6) là nguồn đối chiếu khi team dùng commandlet; bài chọn Editor, không yêu cầu terminal.

BuildAttempt đi từ Prepared tới Started, rồi FinishedWithEvidence, FailedWithEvidence hoặc UnknownInterrupted. Đây là nhãn hồ sơ, không enum engine. Thanh tiến trình biến mất không đủ chứng minh thành công. Ghi map, SourceRevision/LayerRevision, engine, thời điểm, log kết thúc/cảnh báo và output inventory thực.

Build thất bại còn output cũ thì ghi OldOutputOnly=true. Đừng chụp proxy cũ xác nhận nguồn mới. Mọi thao tác dọn output phải giới hạn fixture và được người dựng hiểu, không xóa toàn project.

### 6.2. Manifest mẫu chưa chạy

```text
FixtureRevision=PAV-R01
LayerRevision=HL-R01
BuildAttemptId=B001
BuildStatus=NOT RUN
SourceInventoryCount=42 expected
GeneratedInventory=NOT AVAILABLE
OutputSaved=NOT VERIFIED
GridEvidenceId=NOT PROVIDED
BuilderLogEvidenceId=NOT PROVIDED
CaptureProfileId=CP01
```

BuildId là nhãn hồ sơ, không hash tự kiểm. Khi có revision asset/source control thực, ghi thêm; bài không giả đã có commit. Expected và Observed luôn khác cột.

### 6.3. Khi thay đổi

Sửa mesh/transform/material phải xem lại SourceRevision và build. Đổi layer phải xem LayerRevision/output. Đổi grid/range phải xem GridEvidence và setup/build tương ứng. Đổi FOV/resolution/exposure làm hết hiệu lực các cặp ảnh cũ. Không suy “up to date” từ ngày file; chưa kiểm freshness thì UNVERIFIED.

Xem proxy trong Editor là OutputAudit, không chứng minh runtime đổi đúng lúc. Đừng bật cả nguồn và proxy rồi dùng viền đậm làm ảnh đẹp hơn. Ghi view mode/điều kiện hiện; tách OutputAudit khỏi RuntimeReview.

Nếu sửa màu sau build, nguồn mới và proxy cũ có thể khác mà chưa phải builder lỗi. Khôi phục chuỗi source→build→capture trước chẩn đoán.
## 7. Blueprint quan sát: sở hữu nhỏ và dữ liệu thuần

### 7.1. Component và owner

BP_HLODObserver từ Pawn:

- SceneRoot tại camera world position.
- CameraComponent là con root, relative transform identity, FOV 70.
- World Partition Streaming Source Component, enabled=false lúc khởi tạo, Target State Activated.
- Không mesh, collision, physics, movement, audio listener tùy chỉnh hoặc Tick di chuyển.
- Is Spatially Loaded=false và không tham gia HLOD.

BP_ReferenceSource từ Actor, có SceneRoot và Source Component theo mục 4.4. Nó có SetReferenceEnabled, ReadReferenceEnabled và ReadReferenceCompleted; hàm cuối trả Is Streaming Completed của component chính nó, không đọc nguồn nhà. Không có biến SourceActors.

BP_HLODReviewPC có Enable Streaming Source=false trong defaults. GameMode chọn PC và Observer làm Default Pawn Class, không dùng camera tự do của template. Bài chỉ một local player và một world Standalone/PIE; không thiết kế mạng.

PC giữ reference tới **Pawn hiện đang sở hữu** và Widget do nó tạo. Observer chỉ giữ OwnerPC và ReferenceSource, đều là hạ tầng không spatially loaded. Không có tham chiếu tới H0…H2, generated HLOD Actor hay mesh component của nguồn.

Theo [APlayerController API, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController?application_version=5.5), cờ bEnableStreamingSource điều khiển việc PC tham gia làm source. Tắt cờ này là một cấu hình phải đọc lại, không phải suy từ việc đã thêm source component khác.

### 7.2. Enum và struct

Tạo E_ReviewStage: Boot, Ready, Placing, WaitingStream, Settling, AwaitingNote, Closed, Fault. Tạo E_ReviewProfile: ACTUAL, SOURCE_REFERENCE. Tạo E_StationId: N, M, F, O, B.

F_ReviewRow có:

| Nhóm | Trường |
|---|---|
| Danh tính | SessionSerial, RequestSerial, StationId, Profile |
| Nguồn hồ sơ | FixtureRevision, LayerRevision, BuildId, CaptureProfileId |
| Pose | RequestedLocation/Rotation, MeasuredLocation/Rotation, PoseWithinTolerance |
| Thời gian | RequestGameTime, SampleGameTime, ActualGap, SampleIndex |
| Source | ObserverEnabled, ReferenceEnabled, CompletionAsked, CompletionResult |
| Trình bày | DeclaredHLODMode, RepresentationEvidenceId, CleanImageEvidenceId |
| Kết quả | Stage, TerminalReason, EvidenceStatus |

DeclaredHLODMode là String do người thực hiện nhập khi lập hồ sơ, mặc định UNKNOWN. Blueprint không tự đọc console state và không sửa nó thành ON chỉ vì nút UI ghi On. Hai EvidenceId ảnh mặc định NOT PROVIDED, không có đường dẫn ảnh giả.

F_ReviewSummary chứa snapshot cuối, số sample, mã kết thúc, OperatorNote và bOperatorAcknowledged. **bOperatorAcknowledged chỉ nghĩa đã xác nhận ghi chú**, không nghĩa screenshot đã tồn tại hay chất lượng PASS.

Widget gồm năm nút station, lựa chọn profile, Acknowledge, Cancel, Close và TextBlock snapshot. PC bind một lần sau tạo Widget; mỗi event gửi self làm CallerPC, cùng serial của snapshot. Widget không gọi source hoặc placement trực tiếp. Nút disabled chỉ hỗ trợ UX, mọi guard vẫn ở Observer. PublishSnapshot gửi đủ Stage/Reason/serial/pose/profile/flags; đóng thì clear chữ và unbind trước Remove from Parent.

Các ngưỡng fixture:

| Biến | Giá trị |
|---|---|
| PulseInterval | 0.1 game-second |
| MaxGap | 0.5 game-second |
| PlacementDeadline | 2 game-second |
| StreamDeadline | 20 game-second |
| SettleDuration | 2 game-second sau cổng stream |
| AwaitNoteDeadline | 20 game-second |
| MaxRowsPerRequest | 600 |
| MaxRequestsPerSession | 24 |
| SessionDuration | 240 game-second |
| PoseLocationTolerance | 0.5 cm |
| PoseAngleTolerance | 0.05 độ |
| StableSamplesRequired | 3 sample có thời gian tăng |

Chúng là quy tắc công cụ học, không tiêu chuẩn engine hay cam kết streaming sẽ xong trong 20 giây. Timeout là chưa thỏa cổng trong ngân sách đã chọn, không tự chứng minh HLOD hỏng.

### 7.3. Mảng và reset

Observer giữ Rows cho **một request đang hoạt động**; LastSummary là giá trị thuần của request đã kết thúc. Khi Ready nhận request mới, nó tạo snapshot mới rồi clear Rows, không ghi chồng vào LastSummary trước khi request được chấp nhận.

SessionSerial tăng khi boot thành công một world mới. RequestSerial tăng ở duy nhất đường ACCEPT. Nút BUSY hoặc station không hợp lệ không tăng số và không xóa dữ kiện trước.

Bài không dùng callback build hay callback ảnh bất đồng bộ. Các sample xuất từ một timer do Observer sở hữu. Clear and Invalidate Timer by Handle chỉ dọn timer đó, không hủy engine streaming và không ảnh hưởng công cụ khác.

## 8. Boot: kiểm ràng buộc trước khi mở quyền quan sát

### 8.1. PC chờ sở hữu có giới hạn

PC BeginPlay đặt Boot, khóa các action review. Mỗi 0.1 game-second trong tối đa 3 giây, lấy Get Pawn, cast BP_HLODObserver rồi kiểm Pawn.GetController==self và self.GetPawn==Pawn.

Khi hai chiều khớp, gọi Observer.InitializeReview(self, ReferenceSource). ReferenceSource có thể được gán trên một hạ tầng thường trú hoặc tìm một lần bằng class của chính công cụ rồi yêu cầu đúng một instance. Không dùng quét để tìm nhà nguồn.

Nếu không đúng một ReferenceSource, SetupError. Nếu timeout không có Pawn hợp lệ, SetupError. Dọn timer boot ở cả thành công và lỗi; không tiếp tục retry vô hạn vì “có thể streaming chưa xong”. Default Pawn không thuộc nguồn xa của bài.

PC bật Auto Manage Active Camera Target cho Pawn sở hữu, gọi Set View Target with Blend với Pawn/BlendTime=0 rồi kiểm Get View Target==Pawn. Camera active, Use Pawn Control Rotation=false. Nếu view target không khớp thì SetupError. PC tạo Widget sau khi InitializeReview trả success, Add to Viewport, đặt OwnerPC chính xác. Input mapping review chỉ mở sau khi Widget có snapshot Ready. Nếu tạo Widget thất bại, đóng review; không để Observer vẫn ghi một lượt mà người dùng không biết trạng thái.

### 8.2. InitializeReview

Hàm nhận caller và ReferenceSource, trả bAccepted/Reason. Các guard chạy theo thứ tự:

1. Chưa Initialize trước đó, Stage=Boot.
2. Caller valid, local player và hai chiều sở hữu đúng.
3. Camera/ObserverSource valid, relative camera identity, FOV đúng.
4. ReferenceSource valid và không trùng self.
5. PC source flag false, Observer source disabled, ReferenceSource disabled theo readback.
6. Metadata String không rỗng; BuildId có thể là NOT RUN khi kiểm logic nhưng không cho cấp quyền thu ảnh nghiệm thu.
7. Biến thời gian/capacity trong miền hợp lệ.

Metadata được người dựng điền vào defaults của fixture sau khi build, không tự lấy từ module tài liệu. Cờ bBuildEvidenceReviewed là khai báo của người dựng, **không phải kiểm asset hash**; Widget phải ghi rõ tính chất này.

Khởi tạo Rows rỗng, bRequestActive=false, RequestSerial=0, LastSummary chưa có. Lưu owner, SessionStartGameTime và LastPulseGameTime bằng cùng Get Game Time in Seconds. Tạo một timer ReviewPulse looping 0.1, giữ handle. Stage=Ready, xuất READY. Timer cũng quan sát thời hạn phiên khi Ready nên không có một phiên chạy mãi.

Bật Observer source ở cuối boot rồi đọc Is Streaming Source Enabled. Nếu không đúng, EnterFault(OBSERVER_SOURCE_NOT_ENABLED). ReferenceSource vẫn disabled. Không tự bật nguồn tham chiếu để “chữa” cổng này.

### 8.3. Không giả BeginPlay theo thứ tự

ReferenceSource tự giữ Source disabled trong defaults và ReadReferenceEnabled đọc component thật. Nó không cần một BeginPlay của Actor khác chạy trước để điền biến.

Các arrays station/metadata được DecodeStation tạo từ Enum, không đợi một Actor station xa khởi tạo. Không có source Actor gọi Ready vào Observer. Điều này giúp bài đo HLOD không phụ thuộc vòng đời của chính nội dung đang thay thế.

[Streaming Source Component API, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UWorldPartitionStreamingSourceCo-?application_version=5.5) là chỗ đối chiếu Enable, Disable, IsStreamingSourceEnabled và IsStreamingCompleted. Completion của component không tự xác nhận texture đã đạt độ nét hay proxy cụ thể đang xuất hiện.

## 9. RequestStation và placement có đọc lại

### 9.1. DecodeStation không sửa state

Tạo pure function DecodeStation nhận Enum, trả bValid, Location và LookTarget. N/M/F/O/B dùng bảng mục 4.3, LookTarget luôn T. Không nhận tọa độ tự do từ UI trong baseline.

Function DesiredRotation=Find Look at Rotation(Location,T). Nếu Location==T hoặc có thành phần không hữu hạn, invalid. Tuy fixture không có trường hợp đó, guard bảo vệ khi người học sửa dữ liệu.

RequestStation nhận CallerPC, StationId, Profile, DeclaredMode. Guard ownership trước, rồi Stage Ready, session chưa hết hạn, RequestCount<24, BuildEvidenceReviewed=true, ID/profile hợp lệ. DeclaredMode chỉ nhận UNKNOWN/ON_DECLARED/OFF_DECLARED; không chuyển nó thành sự thật engine.

Recheck Camera FOV/relative pose và PC source flag mỗi request. Nếu configuration drift, EnterFault(CONFIG_CHANGED), không nhận request rồi sửa âm thầm thông số.

### 9.2. Commit ACCEPT trước chuyển vị trí

Khi mọi guard qua:

- Tạo PendingSummary từ giá trị mới, gắn metadata, RequestSerial mới.
- Clear Rows, SampleIndex=0, bRequestActive=true, bTerminalWritten=false, StableCount=0. Chỉ đường ACCEPT mở cờ active; REJECT không được mở hoặc đóng cờ của request hiện tại.
- Stage=Placing, RequestGameTime=Now, PlacementDeadlineAt=Now+2.
- Gọi ReferenceSource.SetReferenceEnabled(Profile==SOURCE_REFERENCE); đọc lại.
- Đọc Observer source phải vẫn enabled.
- Gọi Set Actor Location and Rotation trên **self Observer**, Sweep=false, Teleport=true theo node của phiên bản.
- Lưu kết quả node nếu có nhưng không dùng bool đó làm bằng chứng vị trí đã đúng.
- Lưu ACCEPT tới Output Log với serial/profile/station và requested pose.

Không gọi Set Actor Location trên nguồn nhà, không sửa camera relative transform sau đó. Pawn không physics, nên teleport ở đây là đặt một viewpoint phần mềm, không tác động body mô phỏng.

Nếu ReferenceSource không đọc lại đúng yêu cầu, FinishRequest(Invalid,SOURCE_PROFILE_MISMATCH). Không cố dùng ảnh từ profile trước.

### 9.3. Readback vị trí

Trong Placing, mỗi Pulse đọc Actor Location/Rotation và Camera world transform, FOV. So khoảng cách <=0.5 cm và góc nhỏ nhất từng trục <=0.05 độ với yêu cầu. Với camera identity, camera world phải khớp root theo cùng tolerance.

Yêu cầu hai sample đạt ở thời gian tăng. Nếu có sai lệch thì StableCount=0. Quá 2 giây mà chưa đủ: FinishRequest(Invalid,PLACEMENT_NOT_CONFIRMED). Không tự tăng tolerance cho request ấy.

Khi đủ, Stage=WaitingStream, StreamStartedAt=Now, StableCount=0. Không chụp ảnh ngay sau gọi teleport, vì source mới và ảnh cũ có thể chưa phản ánh cùng điều kiện.

Mẫu kiểm logic, không phải log đã chạy:

```text
Request=7, Station=F, Profile=ACTUAL
Requested=(0,-40000,900)
Row1: Measured=(0,-40000,900), t=10.1, Pose=true
Row2: Measured=(0,-39998,900), t=10.2, Pose=false
Row3: Measured=(0,-40000,900), t=10.3, Pose=true
Kết luận: chưa đủ hai sample liên tiếp; Row2 reset chuỗi.
```

Không bỏ Row2 để ghép Row1/Row3; cần chuỗi đạt liên tiếp.

## 10. ReviewPulse: ngân sách hữu hạn và kết quả vừa đủ

### 10.1. Hàng rào chung

ReviewPulse không phải phép đo frame time. Timer 0.1 chỉ là lịch yêu cầu chạy trên game thread; ActualGap phải tính từ Now-LastPulseGameTime. Không ghi “10 Hz chính xác” từ giá trị cấu hình timer.

Ở đầu Pulse:

1. Nếu Closed hoặc Fault, return sau khi bảo đảm timer đã được dọn.
2. Kiểm owner còn valid và hai chiều possession còn đúng; sai thì EnterFault(OWNER_LOST).
3. Lấy một Now bằng Get Game Time in Seconds, dùng nó cho mọi thời hạn của pulse này.
4. Kiểm Now không lùi; nếu lùi thì EnterFault(CLOCK_REVERSED).
5. Nếu thời hạn phiên 240 giây đã hết, CloseReview(SESSION_LIMIT).
6. Khi có request, kiểm ActualGap<=0.5 và Rows.Num<600 trước khi thêm row.
7. Đọc camera pose, PC.GetViewTarget==self, source flags và metadata bất biến; cấu hình đổi thì kết thúc Invalid.

Gap quá lớn làm request Invalid, không suy máy “không đủ chạy HLOD”. Người dùng có thể đã mở menu, debugger hoặc mất focus. Lưu lý do và điều kiện thực nếu biết. Một phiên logic không hề chứng minh nguồn gốc của hitch.

Cuối mỗi pulse hợp lệ, cập nhật LastPulseGameTime=Now kể cả Ready; request mới không lấy gap từ lượt cũ. Khi Ready, không thêm Rows cho request cũ. Timer chỉ làm kiểm owner/thời hạn. Điều này giữ bộ nhớ hữu hạn kể cả người thực hiện dừng ở màn hình READY.

### 10.2. WaitingStream và Settling

Trong WaitingStream, gọi Is Streaming Completed của ObserverSource. Nếu profile là SOURCE_REFERENCE, gọi thêm cùng hàm trên ReferenceSource, lấy AND của hai kết quả. Với ACTUAL, **không** dùng completion của source disabled; ghi RefCompletionAsked=false.

Mỗi row giữ CompletionAsked=true cho nguồn được hỏi, kết quả thực và thời gian. Chỉ tăng StableCount khi toàn bộ điều kiện cổng qua và Now tăng so sample trước; false hoặc pose drift reset chuỗi.

Đủ ba sample liên tiếp thì Stage=Settling, SettleStartedAt=Now. Quá StreamDeadline thì FinishRequest(Inconclusive,STREAM_GATE_TIMEOUT). Timeout không phải chứng nhận nguồn không bao giờ tới; nó nói công cụ chưa thấy đủ cổng trong thời hạn đã chọn.

Trong Settling vẫn đọc flags/completion/pose. Nếu completion false, trở WaitingStream và reset StableCount nhưng **giữ deadline gốc** để không chờ vô hạn. Nếu camera drift, Invalid. Khi đủ hai giây hợp lệ, Stage=AwaitingNote.

Hai giây settle là cửa sổ quan sát của fixture, không chứng minh shader, texture, temporal history và HLOD đều đã ổn ở mọi nền tảng. Nếu ảnh còn thay, ghi nhận và điều tra; đừng tự đổi tên giai đoạn này thành RenderStable.

### 10.3. AwaitingNote không tự phát screenshot

HUD hiện “đủ cổng công cụ, chờ bằng chứng biểu diễn/ảnh”, cùng serial/station/profile, measured camera, source flags và DeclaredMode. Nó không hiện “HLOD ON VERIFIED”.

Người thực hiện:

- Chụp ảnh sạch theo CaptureProfile bằng công cụ họ chọn.
- Thu ảnh chẩn đoán hoặc ghi evidence biểu diễn riêng.
- Ghi nhận mã ảnh và ghi chú vào hồ sơ bên ngoài.
- Sau khi đóng console/chế độ chẩn đoán và trở lại giao diện đúng, nhấn nút Acknowledge.

Nút Acknowledge gửi CallerPC và ExpectedRequestSerial. Observer kiểm AwaitingNote, serial trùng, pose/source/completion vẫn hợp lệ và chưa quá AwaitNoteDeadline. Nếu qua, FinishRequest(Recorded,OPERATOR_ACKNOWLEDGED). Recorded chỉ là trạng thái **ghi nhận thao tác**, chưa phải đánh chất lượng.

Hồ sơ phải kiểm EvidenceId/ảnh độc lập; bool UI hoặc tên file tự tạo không chứng minh ảnh đã được lưu.

Nếu hết 20 giây chờ, FinishRequest(Inconclusive,NOTE_WINDOW_EXPIRED). Nếu cần lâu hơn để thao tác, lập CaptureProfile mới và điều chỉnh deadline trước lượt mới. Đừng kéo dài thời hạn giữa một request rồi giữ nhãn profile cũ.

### 10.4. Một terminal và cleanup đúng phạm vi

FinishRequest chỉ chạy khi bRequestActive=true và bTerminalWritten=false. Đầu tiên đóng quyền ghi request: bRequestActive=false, bTerminalWritten=true. Sau đó tạo LastSummary từ snapshot cuối, status và reason; xuất đúng một SUMMARY.

Disable ReferenceSource rồi đọc lại, để request mới không kế thừa nguồn đối chứng đang bật. Nếu disable readback không thành công, Stage=Fault với reason REFERENCE_CLEANUP_FAILED; không Ready. Observer source giữ enabled khi Ready theo cấu hình phiên.

Rows được giữ để người thực hiện xem đến request ACCEPT kế tiếp hoặc Close. Không clear trước khi tạo summary. Không gọi ghi ảnh, build HLOD hay sửa layer trong đường Finish.

Cancel nhận đúng owner/serial chỉ kết thúc công việc của công cụ bằng Cancelled. Nó không hủy công việc streaming đang được engine giải quyết. CloseReview thu hồi mọi action, dọn timer do Observer sở hữu, disable cả hai source, neutral HUD và clear reference tới Widget/PC theo owner. Close không hứa cell đã unload hoặc bộ nhớ GPU đã được giải phóng.

PC EndPlay dọn Widget nó tạo, gọi CloseReview nếu Observer còn valid và không mở lại input. Observer EndPlay cũng dọn handle và thử disable hạ tầng còn valid; hai đường phải idempotent. Không gọi global flush hay xóa HLOD Actor.

## 11. Thu bộ ảnh và đọc sai khác đúng loại

### 11.1. Khóa CaptureProfile

CP01 ghi viewport 1920×1080, FOV70, camera không rung, cùng AA/upscaler/render percentage, scalability, ánh sáng cố định và post process. Ghi engine/RHI/platform/build cùng các override, không chỉ nhãn Epic. Nếu thiết bị không đáp ứng, tạo profile khác trước cả hai vế.

[Auto Exposure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6) và [Scalability Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/scalability-reference-for-unreal-engine?application_version=5.6) giúp đối chiếu điều kiện ảnh. Chốt exposure có chủ ý và lưu cấu hình hiệu lực; không tăng sáng riêng proxy hoặc so render scale 100% với 70% rồi nói chỉ đổi HLOD.

### 11.2. Ba vế cho mỗi station N/M/F/O

| Vế | Profile và HLOD do người vận hành thiết lập | Mục đích |
|---|---|---|
| R | SOURCE_REFERENCE, HLOD tắt, xác minh riêng | Nguồn được giữ nạp từ cùng camera |
| A | ACTUAL, HLOD bật, xác minh riêng | Ảnh pipeline nền |
| Z | ACTUAL, HLOD tắt, xác minh riêng | Đối chứng phần đóng góp của HLOD |

Trong phiên phát triển có console phù hợp, tài liệu HLOD nêu hai lệnh `wp.Runtime.HLOD 0` và `wp.Runtime.HLOD 1`. Ghi lệnh/bằng chứng phản ứng; không giả mọi packaged build đều có console. Sau đổi lệnh phải tạo request mới, qua cổng lại, không chụp frame ngay lúc gửi.

R/A dùng xét hình nếu pose/profile/build đồng nhất nhưng residency khác do nguồn tham chiếu, không dùng suy FPS/memory. A/Z giúp xác định đóng góp HLOD, chưa phải benchmark toàn cảnh. A/Z giống nhau có thể đang xem nguồn hoặc chưa có proxy; phải kiểm chứ không tự chọn kết luận thuận ý.

### 11.3. Hai loại ảnh và bốn nhãn biểu diễn

Thu ảnh sạch Lit để chấm hình và ảnh chẩn đoán HLOD/cell theo runtime hash của engine để kiểm biểu diễn; ghi view mode, lệnh và thời điểm. Màu chẩn đoán không thay màu material thật. OutputAudit trong Editor không thay runtime evidence.

Representation là SOURCE_CONFIRMED, HLOD_CONFIRMED, MIXED hoặc UNVERIFIED. MIXED phải chỉ vùng nguồn/proxy. Không yêu cầu mọi ảnh A đều là proxy; chỉ yêu cầu nhãn có căn cứ. Chọn Actor trong Outliner Editor hoặc thấy output asset tồn tại không chứng minh nó đang góp pixel runtime.

### 11.4. Rubric

| Miền | Câu hỏi và tiêu chí nền |
|---|---|
| Silhouette | Ba mái, khoảng giữa nhà, tiếp đất còn đúng; không mất/nối mảng lớn |
| Cửa | Không có miếng bịt trái nguồn ở điểm đủ phân giải để xét |
| Màu | Blue/Ochre/Ivory còn phân biệt, không đổi mã nhận diện |
| Góc O | Không lộ mặt mất hoặc mảng đen lớn làm sai hình cụm |
| Chi tiết nhỏ | Đánh bệ theo vai trò trang trí và kích thước trình bày, không đòi mọi cạnh |
| Chuyển tiếp | Cần protocol thời gian riêng, không suy từ ảnh tĩnh |

So kích thước trình bày mục tiêu; phóng to tìm nguyên nhân phải ghi là ảnh phân tích. Nếu cả R ở F cũng không phân biệt cửa, DoorAtF=NOT_ASSESSABLE, dùng M/O và output audit; không tự PASS hoặc phán lỗ bị lấp. Ngưỡng pixel phải được dự án chốt trước nếu muốn định lượng, bài không bịa phép đo.

### 11.5. Giới hạn thời gian

Baseline chỉ đặt station. TransitionStatus=NOT RUN tới khi có protocol camera đi hai chiều với cùng đường/FOV/tốc độ khai báo, readback time/pose thực, clip và evidence cell. Không thêm free look vào request ảnh tĩnh. Bài tập 5 thiết kế phần mở rộng ấy; chưa chạy không được gọi ảnh tĩnh là chứng nhận không pop.

## 12. Bộ ca nghiệm thu và quyết định sửa

Các ca kỹ thuật độc lập, world mới trừ khi ghi rõ chuỗi. Khôi phục fixture nguồn và build đúng revision sau mọi ca âm. Mọi Observed hiện là **NOT RUN**.

| Ca | Điều kiện/thao tác | Đầu ra kỳ vọng cần đối chiếu |
|---|---|---|
| H01 | Audit nguồn R01 | Đủ 42 Actor, cửa/panel/nhà đúng bảng |
| H02 | Build R01/HL-R01 | Hồ sơ kết thúc và inventory output được đọc, không suy số lượng |
| H03 | Đổi panel nhưng chưa rebuild | Freshness không được gọi verified cho nguồn mới |
| H04 | Boot baseline | Một PC/Pawn, PC source off, Ref off, Observer on |
| H05 | Thêm Ref thứ hai | SetupError trước Ready |
| H06 | Request F/ACTUAL | Ref disabled readback, camera đạt trước chờ stream |
| H07 | Request F/SOURCE_REFERENCE | Ref enabled readback; report ghi profile khác ACTUAL |
| H08 | Request khi WaitingStream | BUSY, serial/rows của lượt hiện tại giữ nguyên |
| H09 | Camera lệch trong Settling | Invalid, không tới AwaitingNote |
| H10 | Pulse gap quá MaxGap | Invalid có reason, không giả completion |
| H11 | Completion không đủ trước deadline | Inconclusive, không tự tăng thời hạn |
| H12 | Ref tắt đọc lại không đúng | Fault, không Ready cho lượt mới |
| H13 | Acknowledge sai serial | REJECT, không đổi summary |
| H14 | Acknowledge nhưng không có ảnh ngoài hồ sơ | Recorded không thay ImageEvidence=missing |
| H15 | Cancel rồi callback input cũ | Chỉ một SUMMARY, action cũ bị từ chối |
| H16 | Close hoặc EndPlay | Timer/input/UI của fixture dọn, không hứa engine unload |
| H17 | N/M/F/O chụp R/A/Z | Pose/profile/BuildId và evidence đầy đủ từng vế |
| H18 | A/Z ở F không khác | Giữ UNVERIFIED hoặc phân tích nguồn, không tự PASS HLOD |
| H19 | Ảnh R ở F cũng không thấy cửa | DoorAtF NOT_ASSESSABLE, không phán proxy bịt cửa |
| H20 | Đủ 24 request hoặc 240 giây | Từ chối thêm/đóng có tên, không mảng vô hạn |

Một bộ ảnh có thể đạt H17 về hồ sơ nhưng vẫn FAIL silhouette. Ngược lại, ảnh đẹp không cứu H03 vì build cũ không xác nhận thay đổi nguồn.

Quyết định sau bộ ca dùng bốn nhãn:

| Nhãn | Khi dùng | Hành động tiếp |
|---|---|---|
| ACCEPT_FOR_SCOPE | Evidence đủ và rubric đạt trong phạm vi đã định | Giữ cấu hình, chuyển sang đo nền tảng riêng |
| REVISE_SOURCE | Lỗi tồn tại ngay ở nguồn/bố cục | Sửa nguồn một biến rồi build lại |
| REVISE_HLOD | Nguồn và build đúng nhưng đại diện mất ý nghĩa | Thay một chính sách layer, giữ hồ sơ cũ |
| DEFER_UNTIL_EVIDENCE | Thiếu representation/ảnh hoặc so khác điều kiện | Thu đúng bằng chứng trước chọn thông số |

Ví dụ giả định để học cách quyết định, **không phải kết quả của fixture**: M/R cho cửa rõ, M/A đã xác nhận proxy lại có miếng màu kín; output audit cũng thấy mặt kín. Có thể đề xuất biến thể đơn giản hóa khác hoặc đổi chính sách nguồn, nhưng vẫn phải ghi chính xác lớp nào đã tạo mặt đó. Nếu output audit chưa có, giữ giả thuyết thay vì kết luận chắc builder.

Chỉ thay một biến trong vòng B002, chẳng hạn policy layer. Không đồng thời đổi camera, tăng exposure và sửa cửa rồi gán cải thiện cho HLOD. Mỗi ảnh mới phải nối lại đủ SourceRevision/LayerRevision/BuildId/CaptureProfile.

## 13. Lỗi thường gặp và cách sửa

Mỗi hàng là hướng điều tra, không phải kết luận nguyên nhân từ một ảnh.

| Biểu hiện | Nguyên nhân và hệ quả có thể có | Cách sửa cụ thể |
|---|---|---|
| Đứng F mà A/Z giống nhau | Nguồn phụ hoặc source reference còn bật khiến đang xem nguồn, nên phép đối chứng không cô lập đóng góp HLOD | Đọc flags, xem source/cell; lập request mới với đúng ACTUAL trước kết luận |
| Proxy có nhà nhưng mất mái | Membership hoặc build revision sai làm silhouette không đại diện nguồn | Audit Roof, log/output và rebuild đúng phạm vi, không làm mái thường trú để che lỗi |
| Cửa thành mảng kín | Nguồn, policy xấp xỉ hoặc output không như giả định làm khoảng mở mất ý nghĩa | So nguồn R, output và A; xác định lớp tạo mặt trước khi đổi một biến |
| Màu tối hơn ở A | Exposure, lighting, material/output hoặc revision khác làm sai khác bị quy hết cho HLOD | Khóa CaptureProfile, so cùng BuildId rồi kiểm material; không tăng sáng riêng A |
| Ảnh N nét, F mờ nên báo HLOD hỏng | Thiếu pixel, AA hoặc texture cũng có thể ảnh hưởng, nên nhận định lỗi proxy chưa tách khỏi giới hạn ảnh | So R tại F cùng viewport; nếu cả hai không xét được, ghi NOT_ASSESSABLE |
| HLOD hiện trên vùng đã load trong Editor | Tùy chọn hiển thị audit bị nhầm runtime khiến một ảnh Editor bị dùng chứng minh thay thế nguồn | Ghi view mode, tách OutputAudit và RuntimeReview, không dùng ảnh ấy chứng minh streaming |
| Một request xuất nhiều SUMMARY | Action/timer sau terminal vẫn được nhận khiến một lượt có các kết quả cuối mâu thuẫn | Mở active tại ACCEPT, đóng trước report; guard owner/serial và bTerminalWritten, thử H15 |
| Chọn station mới làm mất report lỗi | Clear state trước guard ACCEPT khiến request bị từ chối vẫn xóa bằng chứng của lượt trước | REJECT không sửa LastSummary; chỉ tạo mảng mới sau nhận request hợp lệ, thử H08 |
| Có completion=true nên tự PASS ảnh | Cổng streaming bị nhầm chứng nhận hình ảnh khiến material hoặc cửa sai vẫn được nghiệm thu | Giữ Representation/ImageEvidence riêng, chấm từng miền rubric từ ảnh và evidence phù hợp |
| Bộ ảnh tốt nhưng không chứng minh không pop | Chỉ có ảnh tĩnh hoặc ghép clip khác revision nên thiếu dữ liệu diễn biến theo thời gian | Giữ TransitionStatus=NOT RUN tới protocol riêng với đường đi, pose/thời gian và clip đúng revision |
| Close xong vẫn còn nhà ở xa | Công cụ không sở hữu mọi quyết định streaming, nên sự hiện diện còn lại không tự chứng minh cleanup thất bại | Kiểm disable readback và handle/ref của công cụ; không hứa unload hoặc global flush để làm hồ sơ đẹp |
| FPS tăng nên kết luận memory giảm | Hai đại lượng khác nhau và điều kiện chưa được đo đúng khiến quyết định ngân sách thiếu căn cứ | Ghi Memory=NOT MEASURED, lập câu hỏi profiling riêng trên nền tảng đích |

Nếu sửa sau một ca lỗi, giữ ca lỗi và revision cũ trong hồ sơ. Không đổi nhãn FAIL thành PASS bằng cách chép ảnh lần sau vào cùng EvidenceId.

## 14. Bài thực hành

Làm từng đề từ dữ kiện riêng, không cộng dồn thay đổi. Nộp bảng dữ kiện → quyết định → lý do/giới hạn trước khi mở lời giải. Bài 1 kiểm nguồn; bài 2–3 phân loại bằng chứng; bài 4 xử lý biên vòng đời; bài 5 tổng hợp một protocol mới mà không sửa baseline. Không cần tạo kết quả engine để trả lời các đề.

### Bài 1 — Đếm nguồn và kiểm cửa

Theo bảng fixture, tính tổng Actor nguồn, bề rộng cửa và cao mép dưới lintel. Giải thích vì sao các số ấy không quyết định số HLOD Actor sinh.

### Bài 2 — Một ảnh xa chưa rõ biểu diễn

Ở F, request ACTUAL Recorded, ảnh A và Z giống nhau, report ghi ReferenceEnabled=false nhưng không có source/cell evidence. Viết kết luận tối đa có thể bảo vệ, hai giả thuyết khác nhau và bước kiểm tiếp theo. Không mặc định trường hợp nào đã xảy ra.

### Bài 3 — Quyết định cặp ảnh có thể so

Bạn có bốn vế độc lập: R1 tại F/CP01/B001, A1 tại F/CP01/B001 đã xác minh proxy; A2 tại F/CP02/B001 có render scale khác; A3 tại O/CP01/B002. Chọn cặp để xét hình ảnh, nêu vì sao cặp ấy không tự dùng so memory và cách xử lý các vế còn lại.

### Bài 4 — Time và quyền công bố

Một request đang Settling. Completion false ở một sample; sau đó true ba sample, nhưng tổng thời gian đã vượt deadline gốc. Một nút Acknowledge mang serial trước tới cùng lúc. Lập thứ tự guard và kết quả; có được dời deadline hoặc nhận ảnh không?

### Bài 5 — Mở rộng kiểm chuyển tiếp

Thiết kế thêm protocol camera đi thẳng B→N và N→B cho fixture. Không cần viết chương trình chạy. Nêu dữ liệu đầu vào, sample, cổng dừng/timeout, quyền input, bằng chứng clip và điều không thể kết luận khi chưa chạy. Giữ baseline ảnh tĩnh nguyên vẹn. Nộp hai hàng ca độc lập cùng một bảng bốn cột: điều kiện chốt trước lượt, bằng chứng thực phải thu, kết luận được phép và kết luận phải hoãn. Giải thích vì sao không ghép clip tiến của B001 với clip lùi của B002 làm cùng đối chứng.

<details>
<summary>Đáp án gợi ý và giải thích bài thực hành</summary>

**Bài 1.** Mỗi nhà có 14 nguồn, ba nhà là 42. Cửa rộng 1000 cm, mép dưới lintel ở 1300 cm. Đó là số từ hình học nguồn; partition/layer/builder và bounds mới xác định cách gom output. Chưa build thì output count là NOT AVAILABLE, không là 3 hoặc 42.

**Bài 2.** Chỉ xác nhận có một thao tác Recorded theo cổng công cụ, chưa đủ xác nhận HLOD góp ảnh tại F. Có thể nguồn khác giữ nhà, hoặc HLOD chưa được sinh/đang không hiện theo điều kiện. Kiểm source/cell/output và hiệu lực lệnh trước, giữ Representation=UNVERIFIED. Reference=false giúp loại một sai cấu hình cụ thể nhưng không loại mọi nguồn khác.

**Bài 3.** R1/A1 cùng pose/profile/build dùng xét hình nhà, với điều kiện đầy đủ evidence và source revision. R1 giữ nguồn tham chiếu nên residency khác A1; không dùng cặp ấy suy memory/FPS. A2 cần một R tương ứng CP02 hoặc chụp lại; A3 thuộc góc/build khác, giữ như hồ sơ riêng chứ không bù vào cặp.

**Bài 4.** Kiểm owner/stage/serial trước mọi công bố; sample completion false reset chuỗi và trở WaitingStream nhưng không dời deadline. Hết deadline thì Inconclusive theo rule. Acknowledge cũ bị REJECT; không có quyền biến trạng thái hết hạn thành Recorded bằng cách nhận ảnh sau. Nếu muốn ngân sách khác, tạo profile/lượt mới.

**Bài 5.** Một thiết kế hợp lệ chốt BuildId/CP01/ACTUAL, hai endpoint, hướng nhìn T và tốc độ yêu cầu trước lượt. Nó có serial mới, root điều khiển độc quyền, sample time/pose thực, giới hạn gap/buffer và timeout; input tay không sửa cùng camera. Kết thúc đúng một report, giữ clip cùng mốc trước/sau và evidence source/cell. Tiến/lùi là hai ca. Không có clip/runtime thì TransitionStatus=NOT RUN; tốc độ khai báo không thay readback hay đo mốc chuyển. Trong bảng bàn giao, mỗi hướng có điều kiện đầu và terminal riêng; bằng chứng gồm clip đồng bộ với serial/pose/time cùng dữ kiện biểu diễn. Chỉ khi chúng đủ mới xét sai khác chuyển tiếp trong phạm vi ấy. Hai BuildId khác nhau không cô lập riêng chiều đi, nên không ghép làm một đối chứng; cần cùng nguồn/profile/build hoặc giữ hai hồ sơ riêng với giới hạn rõ.

</details>

## 15. Câu hỏi tự kiểm tra

1. Build kết thúc không lỗi đã đủ nói ảnh xa đạt chưa?
2. Vì sao không đưa biển nhiệm vụ đổi theo gameplay vào đại diện tĩnh của bài?
3. Is Streaming Completed true có chứng minh texture/HLOD đẹp chưa?
4. Tại sao ảnh nguồn đối chứng từ camera xa cần ghi source profile?
5. Tắt HLOD không đổi ảnh có thể kết luận gì?
6. Chưa chạy Unreal có thể bàn giao gì và điều gì phải giữ chưa xác nhận?

<details>
<summary>Tự đối chiếu</summary>

1. Chưa. Cần đọc output đúng revision, xác minh biểu diễn và kiểm ảnh theo rubric; log build không chứa đánh giá mỹ thuật ấy.
2. Đại diện bake không tự cập nhật nội dung động; việc nó hiện xa không cấp quyền dùng trạng thái Actor gốc đã unload.
3. Không. Nó là dữ kiện cổng component; readiness ảnh, material, texture và ý nghĩa vẫn cần bằng chứng riêng.
4. Nguồn tham chiếu làm thay điều kiện residency. Nó hữu ích đối chiếu hình nhưng không tương đương ACTUAL cho câu hỏi chi phí.
5. Chỉ nói chưa thấy khác trong điều kiện đã ghi. Cần kiểm nguồn, output, lệnh và cell trước giải thích; không tự chọn “HLOD vô dụng”.
6. Có thể bàn giao đặc tả, bảng nguồn, graph recipe, oracle tính tay và kế hoạch. Build/runtime/ảnh/transition chưa thực hiện giữ NOT RUN hoặc NOT OBSERVED, chi phí chưa đo giữ NOT MEASURED.

</details>

## 16. Checklist nghiệm thu / rà soát

- [ ] H1, phạm vi tĩnh và mục tiêu ảnh xa đúng đề.
- [ ] Inventory 42 nguồn cùng transform/material/revision được audit.
- [ ] Hạ tầng và mặt đất không lọt vào nguồn HLOD.
- [ ] LayerManifest và GridEvidence phản ánh đúng runtime hash của engine.
- [ ] Build có log kết thúc/output readback, không dùng output cũ xác nhận nguồn mới.
- [ ] Observer/PC/ViewTarget/Camera và hai source có ownership/readback rõ.
- [ ] ACTUAL khác SOURCE_REFERENCE và không bị trộn trong kết luận chi phí.
- [ ] Request chỉ ACCEPT sau guard, serial/rows không đổi trên REJECT.
- [ ] Gap, deadline, buffer và session hữu hạn; một terminal cho một request.
- [ ] Ảnh sạch tách ảnh chẩn đoán, cùng pose/viewport/FOV/render profile.
- [ ] Representation được xác minh hoặc giữ UNVERIFIED, không suy từ tên FAR.
- [ ] Cửa không xét được giữ NOT_ASSESSABLE, không tự PASS.
- [ ] Transition chưa làm giữ NOT RUN; không bù bằng ảnh tĩnh.
- [ ] Close dọn đúng công cụ, không hứa engine unload hay giảm memory.
- [ ] Mỗi quyết định sửa gắn evidence và chỉ đổi biến đã chốt.
- [ ] Cờ active chỉ mở tại ACCEPT và đóng trước SUMMARY; REJECT không sửa lượt đang chạy.
- [ ] Handoff nối đủ source/build/station/profile/representation/ảnh, không dùng Recorded thay bằng chứng ảnh.
- [ ] Runtime/ảnh/hiệu năng chưa có giữ đúng nhãn chưa xác nhận.

## 17. Tài liệu tham khảo

- [World Partition HLOD — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/world-partition-hierarchical-level-of-detail-in-unreal-engine?application_version=5.6): đối chiếu layer, build, đại diện và visualization; không trộn với HLOD Outliner của workflow khác.
- [World Partition — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.6): nguồn, partition và cấu hình thế giới.
- [Builder Commandlet Reference — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/world-partition-builder-commandlet-reference?application_version=5.6): tham chiếu builder khi tổ chức build tự động.
- [Auto Exposure — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6) và [Scalability — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/scalability-reference-for-unreal-engine?application_version=5.6): kiểm các điều kiện ảnh của CaptureProfile.
- [Streaming Source Component — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UWorldPartitionStreamingSourceCo-?application_version=5.5): readback nguồn và completion, không phải phép đo chất lượng ảnh.
- [Set Actor Location And Rotation — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/K2_SetActorLocationAndRotation?application_version=5.5): đối chiếu node placement; bài vẫn kiểm pose sau lời gọi.

Giữ phiên bản tài liệu cùng hồ sơ và đối chiếu tooltip/header của engine thực khi UI khác. Không biến một protocol chưa chạy thành bằng chứng sản phẩm đã được tối ưu.
