# Cấu hình bóng đổ và đánh giá Virtual Shadow Maps

> **Trọng tâm:** Một bóng đổ đẹp chưa chứng minh một cấu hình bóng đổ hiệu quả. Hãy khóa cảnh, nguồn sáng, góc nhìn và cách chụp trước; đánh giá hình ảnh và chi phí bằng hai bộ bằng chứng riêng; chỉ kết luận trong đúng điều kiện đã kiểm tra.
>
> **Nguyên tắc cốt lõi:** Tách điều đã yêu cầu, điều đã xác minh và kết quả đã quan sát. Một thay đổi thuộc tính chỉ có thể được đánh giá trong cặp thử giữ nguyên các điều kiện còn lại; bằng chứng chẩn đoán không thay cho ảnh chất lượng hoặc phép đo hiệu năng.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt quyết định bật phương pháp bóng, quyết định hình dáng bóng và quyết định chất lượng hình ảnh cuối.
2. Dựng lại gian trưng bày từ primitive có kích thước, vật liệu, đèn và camera được ghi rõ.
3. Kiểm tra điều kiện nền tảng trước khi sử dụng VSM, không xem tên tùy chọn trong giao diện là bằng chứng hỗ trợ thực tế.
4. Tạo các biến thể chỉ đổi một yếu tố và giữ được đường quay về cấu hình gốc.
5. Đánh giá vùng tiếp xúc, đường biên, khoảng hở hình học và sự ổn định qua một bộ góc nhìn cố định.
6. Thu thập riêng bằng chứng chẩn đoán và bằng chứng hiệu năng, giải thích được giới hạn của từng loại.
7. Bàn giao quyết định có điều kiện, bao gồm trường hợp chưa đủ dữ liệu để chọn.

Bài học thuộc phần **Ánh sáng và kết xuất** của mô-đun phát triển trò chơi bằng Unreal Engine. Sản phẩm thực hành là một gian trưng bày bảo tàng ảo: bệ đặt khối điêu khắc, bảng tên bằng các thanh hình học và sàn nhận bóng. Người học cấu hình Virtual Shadow Maps, gọi tắt là **VSM**, rồi lập hồ sơ lựa chọn cấu hình cho cảnh đó. Không cần tài nguyên mua ngoài, không cần C++, plugin hoặc hệ thống nhân vật.

Đây là **đặc tả thực hành chưa được chạy trong Unreal Editor**. Tọa độ, giá trị đèn, thời lượng quan sát và ngưỡng nghiệm thu dưới đây là lựa chọn thiết kế của bài tập, không phải kết quả đo hoặc khuyến nghị chung của Epic. Không có ảnh render, bản build, số mili giây hay kết quả GPU nào được tuyên bố đã tạo. Trong mọi biểu mẫu, giữ `NOT RUN`, `NOT OBSERVED` hoặc `NOT MEASURED` cho đến khi tự thực hiện tương ứng.

Phạm vi chỉ là thẩm mỹ bóng của đồ vật và bảng trưng bày trong môi trường ảo. Không có tình huống theo dõi người, quan sát thế giới thực, né tránh, tác chiến hoặc vũ khí. Không biến việc phân tích vùng sáng tối thành đánh giá khả năng phát hiện con người.

## 1. Hiểu đúng câu hỏi trước khi chỉnh thông số

### 1.1. Bốn lớp thường bị gọi chung là “chất lượng bóng”

Trong bài tập này, tách bốn lớp sau:

| Lớp | Câu hỏi cần trả lời | Ví dụ trong gian trưng bày |
|---|---|---|
| Hình học | Vật nào thực sự chắn ánh sáng? | Thanh dọc của bảng có thể tích hay chỉ là nét vẽ? |
| Chiếu sáng | Nguồn sáng nào tạo bóng cần xem? | Đèn định hướng hay đèn điểm đang bật? |
| Phương pháp và chất lượng bóng | Cấu hình bóng đang hoạt động là gì? | VSM được chọn, thông số có được áp dụng không? |
| Trình bày | Ảnh cuối bị xử lý thế nào? | Exposure, khử răng cưa, độ phân giải, crop |

Nếu hai ảnh khác camera lẫn exposure, đường biên trông khác chưa đủ để quy cho VSM. Nếu bảng chỉ là texture, mong đợi từng nét chữ có bóng thể tích là sai đầu vào. Nếu chỉ có một ảnh đẹp ở cự ly gần, chưa thể kết luận các góc còn lại cũng đạt.

Trong ngôn ngữ thiết kế của bài, **caster** là vật tạo bóng, **receiver** là mặt nhận bóng, **contact** là vùng sát chỗ hai vật tiếp xúc, còn **penumbra** là vùng chuyển tiếp ở biên bóng. Những từ này giúp mô tả ảnh chính xác hơn “bóng bị xấu”. Không dùng chúng làm lý do bỏ qua bằng chứng.

### 1.2. Tóm tắt VSM có giới hạn

Theo tài liệu VSM của Epic, đây là phương pháp shadow map ảo hóa; dữ liệu được chia thành các trang cần thiết và có thể tái sử dụng giữa các khung hình. Thay đổi đèn hoặc hình học có thể khiến dữ liệu liên quan cần cập nhật. Cơ chế SMRT sử dụng dữ liệu shadow map để tạo bóng mềm; không đồng nghĩa với truy tia hình học bằng phần cứng. Các chế độ trực quan hóa hỗ trợ xem dữ liệu bên trong, không thay thế ảnh cuối. Bài tập dùng các ý này để đặt giả thuyết, không suy ra tốc độ cụ thể. [Epic: Virtual Shadow Maps](https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine?application_version=5.6).

Điều quan trọng khi học không phải thuộc kích thước nội bộ, mà là trả lời: đang so sánh điều gì, đã giữ cố định điều gì, và quan sát nào có thể bác bỏ nhận định ban đầu?

## 2. Chuẩn bị môi trường và chặn các phép thử không hợp lệ

### 2.1. Nhánh tham chiếu và điều kiện dừng

Hướng dẫn dùng tài liệu công khai **Unreal Engine 5.6** làm mốc tên tính năng. Phiên bản đang cài của bạn có thể khác. Ghi chính xác phiên bản engine, hệ điều hành, GPU, driver, RHI và renderer trước khi dựng. Không ghi đơn giản “UE5” trong biên bản.

Tài liệu phần cứng của Epic liệt kê điều kiện riêng cho Nanite/VSM, bao gồm SM6 và khả năng đồ họa tương ứng; điều kiện chạy Editor thông thường không tự chứng minh điều kiện chạy tính năng. Trên nhánh Windows của bài, đối chiếu DX12, SM6 và khả năng Shader Model 6.6 atomics của hệ thống với đúng bản tài liệu. Nếu không đáp ứng hoặc chưa xác minh, dừng phần VSM và ghi `BLOCKED_PLATFORM`; không coi việc chuyển sang phương pháp khác là đã kiểm thử VSM. [Epic: Hardware and Software Specifications](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine?application_version=5.6).

Bài chọn **desktop deferred**, không dùng mobile hoặc VR. Rendering Settings của Epic ghi VSM không được hỗ trợ với Forward Shading và phương pháp sẽ quay về Shadow Maps trong cấu hình đó. Vì vậy, Forward Shading phải tắt trong hồ sơ này. Không hướng dẫn bật một tổ hợp không được hỗ trợ rồi đo kết quả như VSM. [Epic: Rendering Settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/rendering-settings-in-the-unreal-engine-project-settings?application_version=5.6).

### 2.2. Tạo dự án riêng, không sửa dự án đang phát hành

1. Tạo dự án **Games → Blank → Blueprint**, desktop, tên `MuseumShadowLab`. Không cần Starter Content.
2. Lưu dự án vào thư mục thử nghiệm có quyền ghi; không thực hiện trên bản dự án dùng để phát hành.
3. Tạo level trống thực sự qua **File → New Level → Empty Level**, đặt tên `L_MuseumShadowLab`.
4. Tạo thư mục Content: `MuseumShadowLab/Maps`, `Materials`, `Cameras` nếu muốn phân loại asset. Camera trong bài là Actor trong level, không bắt buộc asset riêng.
5. Lưu level vào `/Game/MuseumShadowLab/Maps/L_MuseumShadowLab`.
6. Ghi trạng thái Project Settings trước khi đổi. Chấp nhận các yêu cầu khởi động lại của Editor, chờ xử lý tài nguyên xong, rồi mở lại đúng level.
7. Không import bản đồ mẫu có nhiều đèn hoặc post process ẩn. Nếu tái dùng dự án khác, kiểm kê và vô hiệu hóa ảnh hưởng bổ sung trước khi dùng quy trình này.

Không cần chạy lệnh shell hoặc sửa mã nguồn engine. Không cần dựng bản đóng gói để hoàn thành hồ sơ Editor ban đầu. Hồ sơ này không đại diện cho hiệu năng bản đóng gói trên nền tảng đích.

### 2.3. Manifest môi trường bắt buộc

Tạo một tài liệu bằng tay cạnh gói bài nộp, dùng mẫu sau. Đây là biểu mẫu do người học điền, không phải file mà bài này đã tạo.

```text
ExperimentID: MuseumShadowLab_01
EngineVersion: NOT RECORDED
Project: MuseumShadowLab
Map: /Game/MuseumShadowLab/Maps/L_MuseumShadowLab
OS_GPU_Driver: NOT RECORDED
RHI_ShaderModel: NOT VERIFIED
Renderer: desktop deferred, NOT VERIFIED
ShadowMapMethod: Virtual Shadow Maps, REQUESTED ONLY
ViewportPixels: 1280 x 720, REQUESTED
ScreenPercentage: 100, REQUESTED
ScalabilityPreset: Epic, REQUESTED
AntiAliasing: TAA, REQUESTED
DynamicResolution: disabled, REQUESTED
ExposurePolicy: fixed; details NOT RECORDED
BaselineRevision: NOT SAVED
EditorRenderingStatus: NOT RUN
QualityEvidence: NOT OBSERVED
PerformanceEvidence: NOT MEASURED
```

Các giá trị `REQUESTED` không tự biến thành `VERIFIED`. Ví dụ, bạn phải chụp cài đặt, mở lại đúng level và xác nhận điều kiện được áp dụng. Nếu không tìm thấy tên tùy chọn ở phiên bản khác, ghi khác biệt; không âm thầm thay thế bằng một tính năng có tên gần giống.

### 2.4. Lý do khóa những yếu tố không thuộc bóng

Bài chọn vật liệu mờ, không texture chi tiết, không fog, không sky atmosphere, không reflection capture, không nguồn emissive. Dynamic GI và Reflection Method đặt None cho lab cô lập nếu nhánh của bạn cho phép; giữ nguyên cho mọi case. Đây không phải preset mỹ thuật cho bảo tàng hoàn chỉnh. Mục đích là giảm số nguyên nhân khi đường biên thay đổi.

Không thêm Sky Light để “cứu” vùng tối giữa thí nghiệm. Nếu cần thay độ sáng tổng thể để đọc hình, thực hiện ở giai đoạn hiệu chỉnh gốc, sau đó ghi giá trị và chụp lại toàn bộ bộ gốc. Exposure cố định là điều kiện thiết kế; tài liệu Auto Exposure giải thích Manual metering và các ảnh hưởng của thiết lập camera. Chọn Manual, tắt Apply Physical Camera Exposure trong lab này, Exposure Compensation bằng 0, giữ camera không có override exposure. Không trộn thêm EV override của viewport. [Epic: Auto Exposure](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6).

## 3. Sản phẩm mẫu: gian trưng bày MuseumShadowLab

### 3.1. Quy ước tọa độ và kích thước

Dùng đơn vị mặc định **centimet**. Trục X đi dọc từ phía người xem vào gian; Y trải ngang; Z hướng lên. Các giá trị Location là tâm Actor; Rotation của mesh bằng `(0,0,0)` trừ khi ghi khác.

Mọi mesh hình hộp dùng **Cube có kích thước gốc 100 × 100 × 100 cm** từ nhóm Shapes của Editor. Kiểm tra kích thước asset nếu bạn thay Cube khác. Công thức scale là kích thước mong muốn chia 100, không chia cho kích thước nhìn thấy trong ảnh. Nếu đối tượng đang được parent vào Actor có scale khác 1, dùng transform thế giới hoặc tháo parent trước khi nhập.

| Actor label | Kích thước X,Y,Z (cm) | Location X,Y,Z (cm) | Scale X,Y,Z |
|---|---:|---:|---:|
| SM_Floor | 1600,1600,20 | 0,0,-10 | 16,16,0.2 |
| SM_Backdrop | 20,1000,500 | 500,0,250 | 0.2,10,5 |
| SM_Pedestal | 140,140,100 | 0,-180,50 | 1.4,1.4,1 |
| SM_Sculpture | 80,80,160 | 0,-180,180 | 0.8,0.8,1.6 |
| SM_SignPost | 12,12,160 | 0,180,80 | 0.12,0.12,1.6 |
| SM_SignBeam | 12,160,12 | 0,180,160 | 0.12,1.6,0.12 |
| SM_SignBar_A | 12,8,68 | 0,128,200 | 0.12,0.08,0.68 |
| SM_SignBar_B | 12,8,68 | 0,148,200 | 0.12,0.08,0.68 |
| SM_SignBar_C | 12,8,68 | 0,176,200 | 0.12,0.08,0.68 |
| SM_SignBar_D | 12,8,68 | 0,212,200 | 0.12,0.08,0.68 |

Bảng này là tác phẩm trừu tượng gồm bốn nét, không phải mô hình chữ có font. Mép dưới bốn thanh là Z = 166 cm, chạm mép trên dầm ngang Z = 166 cm; không có khoảng treo không chủ ý. Đỉnh khối điêu khắc ở Z = 260 cm, chân ở Z = 100 cm, khớp mặt bệ. Mặt sàn ở Z = 0 cm.

Khoảng hở giữa các thanh theo Y là **12, 20, 28 cm**: lấy khoảng cách tâm 20, 28, 36 cm trừ bề rộng 8 cm. Đây là kiểm tra hình học bằng tay, không phải số pixel bóng sẽ thu được. Kích thước bóng còn phụ thuộc đèn, receiver và camera. Không đặt mục tiêu bóng phải có đúng khoảng hở bằng kích thước thế giới trên ảnh.

### 3.2. Vật liệu tối giản

Tạo Material `M_LabMatte`, Surface, Opaque, Default Lit. Nối Vector Parameter `Tint` vào Base Color, Scalar 0 vào Metallic, Scalar 0.85 vào Roughness. Không nối World Position Offset, Opacity, Emissive hoặc Normal. Apply và Save.

Tạo ba Material Instance từ cùng parent:

| Instance | Tint R,G,B được đề xuất | Gán cho |
|---|---|---|
| MI_Receiver | 0.55,0.55,0.55 | Floor và Backdrop |
| MI_Pedestal | 0.32,0.36,0.40 | Pedestal |
| MI_Exhibit | 0.65,0.30,0.12 | Sculpture, Post, Beam, bốn Bar |

Các con số là đầu vào màu của lab, không phải phép đo phản xạ của vật liệu bảo tàng thật. Đừng thêm texture đá sần để che lỗi tiếp xúc. Chụp Material Editor đủ để thấy không có nhánh dịch chuyển đỉnh. Đây là bằng chứng cấu hình, chưa phải chứng minh mọi artifact vật liệu đã bị loại bỏ.

### 3.3. Tổ chức Outliner và trạng thái ban đầu

Tạo các folder `00_Receivers`, `10_Exhibits`, `20_Lights`, `30_Cameras`, `40_PostProcess`. Gán label đúng bảng, không chỉ dựa vào tên asset Cube. Để mỗi mesh là một Actor độc lập cho việc chọn vùng kiểm tra. Không dùng tick, Blueprint Construction Script hoặc Level Blueprint.

Đặt Mobility của các mesh là **Movable** ngay từ đầu, dù phần lớn không chuyển động trong case tĩnh. Lý do là giữ cùng mobility cho case dịch chuyển một thanh về sau, không lẫn thay mobility vào phép so sánh. Đây là lựa chọn cho lab, không phải khuyến nghị biến mọi đồ nội thất thành Movable trong sản phẩm. Tắt Simulate Physics. Giữ Cast Shadow bật cho mọi mesh.


## 4. Lắp hệ đèn, camera và cấu hình bóng gốc

### 4.1. Hai đèn, nhưng mỗi lượt chỉ một đèn được dùng

Thêm một Directional Light label `DL_Museum` và một Point Light label `PL_Museum`. Không thêm Rect Light trong bài này. Mỗi nhóm phép thử chỉ bật **một** trong hai đèn; đèn kia tắt Visibility trong Details và được ghi là inactive. Dùng Visibility của component/Actor theo giao diện phiên bản của bạn, không chỉ dựa vào biểu tượng mắt tạm thời của Outliner.

| Thuộc tính | DL_Museum | PL_Museum |
|---|---|---|
| Mobility | Movable | Movable |
| Location cm | -300,0,500; vị trí chỉ để dễ chọn | -220,0,380 |
| Rotation Pitch,Yaw,Roll | -40,0,0 | 0,0,0 |
| Intensity | 3 lux | 3000 lumen, đặt đơn vị trước |
| Light Color | trắng | trắng |
| Use Temperature | tắt | tắt |
| Source Angle | 0.5 độ ở cấu hình D0 | không áp dụng |
| Source Radius | không áp dụng | 0 cm ở cấu hình L0 |
| Source Length | không áp dụng | 0 cm |
| Attenuation Radius | không áp dụng | 1100 cm |
| Cast Shadows | bật | bật |
| Contact Shadow Length | 0 | 0 |
| Cast Ray Traced Shadows | Disabled nếu có override | Disabled nếu có override |
| Distance Field Shadows | tắt nếu có tùy chọn | tắt nếu có tùy chọn |
| Light Function / IES | không có | không có |

Mục tiêu là loại các nhánh bóng khác khỏi lab để không gắn nhầm tác động cho VSM. Trong Project Settings, tắt mặc định **Ray Traced Shadows** nếu dự án có hỗ trợ phần cứng tương ứng; không bật hỗ trợ ray tracing chỉ để làm bài. Nếu không thể xác định nguồn bóng đang xem, dừng việc đánh giá thay vì gắn nhãn VSM theo ý định.

Tài liệu Directional Lights xác định Source Angle theo độ và các công tắc Cast Shadows, ray-traced shadows; tài liệu Point Lights phân biệt Source Radius với Attenuation Radius. Vì vậy, thay bán kính ảnh hưởng không được tính là thay kích thước nguồn sáng. [Epic: Directional Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/directional-lights-in-unreal-engine?application_version=5.6), [Epic: Point Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/point-lights-in-unreal-engine?application_version=5.6).

Ba lux và 3000 lumen không nhằm làm hai nhóm đèn tương đương về độ rọi. **Không so D0 với L0 để kết luận phương pháp nào tốt hơn**; chúng là hai điều kiện chiếu sáng khác nhau. Bạn chỉ so D0 với D1, và L0 với L1. Nếu cần hiệu chỉnh độ sáng vì ảnh bị clipping hoặc quá tối, làm trước khi khóa baseline, lưu các giá trị thay thế và dùng chúng xuyên suốt nhóm tương ứng.

### 4.2. Camera cố định thay cho xoay viewport bằng cảm giác

Thêm ba **Camera Actor thường**, không cần Cine Camera. Dùng Field of View 60 độ, aspect 16:9; bật Constrain Aspect Ratio nếu có. Rotation ghi theo Pitch,Yaw,Roll. Không đặt camera thành con của mesh hoặc đèn.

| Camera label | Location cm | Rotation độ | Mục đích thiết kế |
|---|---|---|---|
| CAM_Main | -700,0,300 | -15,0,0 | Bố cục tổng thể bệ và bảng |
| CAM_Detail | -420,300,330 | -30,-16,0 | Kiểm tra vùng bảng và bóng trên sàn |
| CAM_Far | -1200,0,450 | -15,0,0 | Đánh giá bố cục ở cự ly xa hơn |

Chọn camera rồi **Pilot** bằng lệnh trong menu chuột phải hoặc menu viewport của phiên bản đang dùng. Không kéo chuột di chuyển camera khi pilot. Khi cần quay lại chính xác, nhập lại transform từ bảng. Không có yêu cầu người chơi phải spawn tại camera vì bài chưa dùng PIE.

Mở rộng viewport đến vùng ảnh đúng tỷ lệ. Mục tiêu đầu vào là **1280 × 720 pixel hữu dụng**, không phải kích thước cửa sổ tính cả thanh công cụ. Nếu thiết bị chỉ cho phép kích thước khác, ghi kích thước thực và dùng nó cho toàn bộ bộ so sánh. Không phóng to ảnh bằng phần mềm để giả thành ảnh ở độ phân giải cao hơn. Lưu ảnh gốc và crop riêng với tên khác.

### 4.3. Post process và trạng thái hiển thị

Thêm Post Process Volume label `PP_Lab`, bật **Infinite Extent (Unbound)**. Chỉ override những mục cần thiết:

- Exposure Metering Mode: Manual, với chính sách ở phần chuẩn bị.
- Motion Blur Amount: 0 để tránh chuyển động camera làm biến dạng kiểm tra hình.
- Không sử dụng depth of field để che vùng biên; giữ camera thường và không bật override làm mờ theo khoảng cách.
- Bloom bằng 0 cho lab nếu tùy chọn được override; đây là lựa chọn trình bày của bài.
- Không dùng LUT hoặc color grading sáng tạo. Giữ các mục không liên quan theo cùng một bộ giá trị.

Trong viewport, dùng **Lit** và **Realtime** cho các lượt chất lượng. Để Screen Percentage 100, TAA và scalability Epic theo manifest; tắt dynamic resolution trong cấu hình lab nếu nhánh đang dùng có bật. Không thay anti-aliasing trong một cặp so sánh bóng. Các lựa chọn này là điều kiện kiểm soát, không có nghĩa TAA tốt nhất cho mọi trò chơi.

Khi chụp ảnh chất lượng, thoát các chế độ chẩn đoán, bỏ chọn mesh để không có viền selection và ẩn gizmo/helper bằng Game View. Khi chụp ảnh cấu hình hoặc chẩn đoán, được hiện giao diện cần thiết nhưng phải gắn nhãn khác. Một ảnh có viền chọn màu vàng không phải bằng chứng sạch để chấm biên bóng.

### 4.4. Bật VSM và xác minh cấu hình được yêu cầu

Trong **Project Settings → Engine → Rendering**, tìm **Shadow Map Method** và chọn **Virtual Shadow Maps**. Hoàn tất yêu cầu restart nếu Editor hiển thị, chờ xử lý shader/tài nguyên, rồi mở lại level. Không chỉ gõ một console variable rồi bỏ qua cấu hình dự án. Đây là thao tác dựa trên mục Shadow Map Method trong [Rendering Settings của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/rendering-settings-in-the-unreal-engine-project-settings?application_version=5.6).

Chụp một ảnh Settings đủ thấy tên dự án, phương pháp bóng và trạng thái Forward Shading. Ghi RHI/SM từ thông tin thực của phiên Editor hoặc log đang dùng; ảnh dropdown không chứng minh phần cứng đáp ứng. Đối chiếu đèn đang active và các override bóng trước khi chuyển sang quan sát.

Để bổ sung readback, truy vấn `r.Shadow.Virtual.Enable` và lưu phản hồi thật. Giá trị này không tự chứng minh toàn frame chỉ dùng VSM. [Epic: Console Variables Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-console-variables-reference?application_version=5.6).

### 4.5. Bản gốc B0 và đường quay về

Lưu level khi D0 active, L0 inactive, bốn thanh ở vị trí gốc, camera không bị kéo. Ghi baseline B0 bằng bản sao dự án hoặc revision của hệ thống quản lý phiên bản bạn đã dùng. Không cần xóa thư mục cache của engine để tạo baseline.

Bảng khôi phục tối thiểu:

| Hạng mục | Giá trị phải trả lại |
|---|---|
| DL_Museum | visible, Source Angle 0.5, Rotation -40,0,0 |
| PL_Museum | invisible, Source Radius 0, Location -220,0,380 |
| SM_SignBar_D | Location 0,212,200; Rotation 0,0,0 |
| Các mesh còn lại | transform theo đặc tả |
| Console chẩn đoán | tắt sau lượt debug, trả giá trị đã ghi |
| Camera | đúng transform baseline |
| Post process | cùng exposure và các override |
| Level | L_MuseumShadowLab, đúng revision |

## 5. Thiết kế thí nghiệm để một thay đổi có một cách giải thích

### 5.1. Ma trận bắt buộc

Bốn case hình ảnh chính được chọn để câu hỏi đủ nhỏ:

| CaseID | Đèn active | Biến thay đổi | Giá trị | So với |
|---|---|---|---:|---|
| D0 | DL_Museum | Source Angle | 0.5 độ | Gốc nhóm D |
| D1 | DL_Museum | Source Angle | 2 độ | D0 |
| L0 | PL_Museum | Source Radius | 0 cm | Gốc nhóm L |
| L1 | PL_Museum | Source Radius | 12 cm | L0 |

D1 và L1 là mức thử do bài đặt ra, không phải ngưỡng tối ưu hoặc cực đại. Giữ nguyên intensity, transform đèn, receiver, caster và mọi biến còn lại trong từng cặp. Không xoay đèn để bóng “vừa ảnh” sau khi đã tạo D0.

Mỗi case cần ba ảnh chất lượng, một ảnh mỗi camera: **4 × 3 = 12 ảnh**. Đây là số sản phẩm yêu cầu, không phải số ảnh đã có. Hai lượt D và L dùng cùng hình học để bớt công dựng, nhưng không có phép so sánh nhân quả xuyên nhóm.

Đặt giả thuyết trước khi xem kết quả: “Ở điều kiện này, D1 có thể tạo vùng biên chuyển tiếp khác D0; cần xem khoảng hở và tiếp xúc có còn phù hợp bố cục hay không”. Không viết “D1 chắc chắn tốt hơn”. Chấp nhận không nhìn thấy khác biệt rõ tại CAM_Far nếu ảnh thực cho thấy vậy.

### 5.2. Hai case chẩn đoán không tham gia xếp hạng mỹ thuật

- **D_OFF:** khôi phục D0 rồi tắt Cast Shadows của riêng DL_Museum, giữ intensity. Chụp một ảnh CAM_Main. Mục đích là kiểm tra xem phần đang gọi là bóng có thực sự phụ thuộc công tắc này không. Khôi phục ngay sau đó.
- **D_SHIFT:** khôi phục D0, đổi Location Z của riêng SM_SignBar_D từ 200 lên 220 cm. Các thanh khác giữ nguyên. Dùng để quan sát phản ứng khi hình học thay đổi, rồi đưa thanh về vị trí ban đầu.

D_OFF không phải phương án phát hành “tối ưu nhất” chỉ vì có thể ít công việc bóng hơn. D_SHIFT cố ý làm thanh cuối rời dầm, không phải lỗi dựng mà người học cần tự động sửa trong case ấy. Hai case được ghi riêng với lý do sử dụng và không cộng vào bộ 12 ảnh chất lượng chính.

### 5.3. Quy trình điều khiển bằng trạng thái

```mermaid
flowchart TD
    A[Đọc manifest và phiên bản] --> B{Nền tảng phù hợp?}
    B -- Không hoặc chưa rõ --> C[Ghi blocker nền tảng]
    B -- Có --> D[Dựng primitive và vật liệu]
    D --> E[Khóa camera và exposure]
    E --> F[Xác minh phương pháp bóng]
    F --> G{Baseline đúng?}
    G -- Chưa --> H[Sửa và tăng revision]
    H --> E
    G -- Đúng --> I[Lưu B0]
    I --> J[Áp dụng một CaseID]
    J --> K[Đọc lại thuộc tính vừa đổi]
    K --> L[Chụp ba góc chất lượng]
    L --> M[Ghi quan sát từng ROI]
    M --> N{Còn case chính?}
    N -- Có --> O[Khôi phục giá trị nền]
    O --> J
    N -- Không --> P[Chạy lượt chẩn đoán riêng]
    P --> Q[Tắt overlay và khôi phục]
    Q --> R[Thu dữ liệu hiệu năng riêng]
    R --> S[Đối chiếu điều kiện và tiêu chí]
    S --> T[Quyết định có điều kiện]
```

Nút “đọc lại thuộc tính” rất quan trọng: tên file D1 không chứng minh Source Angle thực là 2. Tương tự, “khôi phục” là một bước có kiểm tra, không phải chỉ nhấn Undo rồi tin rằng mọi đối tượng đã về đúng chỗ. Có thể dùng bảng paper checklist thay cho tự động hóa; bài chủ ý không dùng Blueprint để tránh thêm một hệ thống có thể sai.

### 5.4. Thứ tự thử và sai lệch thời gian

Chạy hình ảnh theo D0 → D1 → D0 xác nhận phục hồi, rồi L0 → L1 → L0 xác nhận phục hồi. Hai ảnh xác nhận có thể cùng CAM_Main và đặt đuôi `restore`; chúng không thay bộ 12 ảnh chính. Nếu ảnh D0 lần cuối khác lớn dù thuộc tính đã trả đúng, đừng chọn ảnh đẹp hơn. Kiểm tra camera, exposure, trạng thái biên dịch và cài đặt bị bỏ sót.

Lượt đo hiệu năng, nếu làm, dùng thứ tự đổi qua lại như D0 → D1 → D1 → D0 thay vì chỉ đo tất cả D0 rồi lâu sau mới đo D1. Đó là lựa chọn phương pháp nhằm phát hiện trôi điều kiện máy, không bảo đảm loại hết nhiễu. Ghi thứ tự thực; không sửa nhật ký để trông cân đối sau khi đã đo.

## 6. Thu bằng chứng hình ảnh: xem đúng vùng, không chỉ chấm cả ảnh

### 6.1. Đặt vùng quan tâm trước khi chụp

**ROI** là vùng quan tâm trên ảnh. Chọn vùng theo đối tượng cần đánh giá, không chọn sau khi biết cấu hình nào đẹp hơn.

| ROI | Vùng trong cảnh | Camera chính | Câu hỏi chấm |
|---|---|---|---|
| Q1_ContactPedestal | Mép dưới bệ với sàn | CAM_Main | Bệ có trông tiếp xúc sàn không? |
| Q2_SculptureFoot | Chân khối với mặt bệ | CAM_Main | Có dải sáng bất thường tách hai vật không? |
| Q3_SignGaps | Bóng của bốn thanh và ba khoảng hở | CAM_Detail | Những nhịp âm dương của bảng còn rõ không? |
| Q4_LongEdge | Một đoạn thẳng liên tục trên bóng khối | CAM_Detail | Biên có vỡ hoặc nhảy rõ khi đứng yên không? |
| Q5_Composition | Toàn gian gồm bệ và bảng | CAM_Far | Bóng có hỗ trợ bố cục, không thành vệt gây rối không? |

Ở baseline, đánh dấu hình chữ nhật pixel cho mỗi ROI trên một **bản sao** ảnh, ghi `x,y,width,height`. Dùng cùng hình chữ nhật cho các biến thể tại cùng camera. Không dùng crop của CAM_Main để so với crop của CAM_Detail. Nếu framing làm ROI bị khuất, sửa framing trước baseline hoặc ghi `NOT EVALUABLE`; không tự chấm đạt.

Để tiêu chí Q3 có ý nghĩa, ảnh chi tiết phải cho phép thấy ba khoảng hở. Trước khi chụp các biến thể, kiểm tra vùng bảng trong ảnh gốc có đủ kích thước để người đọc phân biệt bốn thanh. Nếu không, tăng kích thước vùng ảnh hữu dụng hoặc điều chỉnh CAM_Detail rồi lập baseline mới. Không phóng đại một chi tiết vài pixel rồi giả rằng có thêm dữ liệu.

### 6.2. Một lượt chụp chất lượng, từ trạng thái đến file

Thực hiện cùng thủ tục cho từng CaseID:

1. Đọc tên level và revision. Đối chiếu bảng khôi phục.
2. Chọn đèn active đúng nhóm. Xác nhận đèn còn lại inactive.
3. Nhập giá trị duy nhất của case vào Details, bấm Enter, bỏ focus rồi đọc lại.
4. Chờ Editor hoàn thành các thông báo xử lý tài nguyên có liên quan. Không chọn khoảng chờ bằng cảm giác rồi gọi đó là bằng chứng cache đã ổn định.
5. Pilot CAM_Main, kiểm tra transform, tỷ lệ và độ phân giải ảnh hữu dụng.
6. Trả Lit, tắt mọi overlay chẩn đoán, bỏ selection và helper.
7. Để camera đứng yên tối thiểu **5 giây theo giao thức bài tập**, sau đó lưu ảnh gốc không nén mất dữ liệu nếu công cụ chụp cho phép.
8. Lặp bước camera với CAM_Detail rồi CAM_Far; không đổi exposure giữa các camera.
9. Ghi dòng quality record cho từng ảnh, không chỉ ghi một dòng chung cho cả case.
10. Nếu chụp lại, tăng hậu tố lần chụp. Giữ bản cũ cùng lý do loại, không đè làm mất lịch sử.

Năm giây chỉ là quy tắc thao tác nhất quán của lab, **không phải chứng minh engine đã hội tụ**. Nếu trong khoảng đó ảnh còn thay đổi, ghi hiện tượng, kéo dài quan sát đồng đều cho cặp và ghi lại chính sách thực. Đừng lấy một frame thuận lợi ở D1 và một frame vừa đổi camera ở D0.

### 6.3. Mẫu quality record

```text
ImageID: D0_CAM_Detail_q01
BaselineRevision: B0
CameraTransform: NOT RECORDED
EffectiveImagePixels: NOT VERIFIED
LightAndParameterReadback: NOT VERIFIED
LitMode_NoDebugOverlay: NOT VERIFIED
ExposureMatchesBaseline: NOT VERIFIED
OriginalFile: NOT CREATED
ROI_Q3_PixelRect: NOT RECORDED
Observation: NOT OBSERVED
QualityVerdict: PENDING
RejectedCaptureReason: none recorded
```

Thay `none recorded` bằng lý do cụ thể nếu ảnh bị loại: sai camera, còn viền selection, khác độ phân giải hoặc đang xử lý shader. Không dùng “ảnh xấu” làm lý do loại; một artifact thực cũng có thể là kết quả quan trọng.

### 6.4. Thang chấm có neo rõ ràng

Dùng thang ba mức cho các ROI, nhưng không cộng thành một “điểm VSM” duy nhất:

| Mức | Ý nghĩa trong bài |
|---|---|
| ACCEPT | Đủ bằng chứng ảnh, đáp ứng tiêu chí ROI tại camera đã chỉ định |
| REVIEW | Có ảnh nhưng còn nghi vấn hoặc ảnh không đủ phân giải để kết luận |
| REJECT | Có lỗi rõ theo tiêu chí, kèm vị trí và ảnh đối chiếu |
| NOT OBSERVED | Chưa có ảnh thực; không được quy đổi thành ACCEPT |

Các tiêu chí dưới đây là hợp đồng thẩm mỹ **riêng của gian trưng bày**:

- Q1 và Q2: ở ảnh gốc và crop, không có dải sáng liên tục tách vùng tiếp xúc mà hình học đã xác nhận chạm nhau. Nếu thấy, ghi đoạn nào và độ dài trên ảnh; không tự quy ngay nguyên nhân cho bias.
- Q3: tại CAM_Detail, người chấm xác định được ba khoảng hở thuộc thiết kế. Không yêu cầu chúng bằng nhau hay đúng kích thước centimet trên ảnh.
- Q4: quan sát tại camera đứng yên trong cửa sổ **10 giây theo giao thức**, nếu có nhảy biên rõ thì kèm clip hoặc chuỗi ảnh cùng timestamps. Một ảnh tĩnh không đủ chấm ổn định thời gian.
- Q5: hai người đọc ảnh hoặc một người ở hai lượt độc lập đều xác định được nhịp bệ–bảng và nêu vùng bóng làm phân tâm nếu có. Đây là nhận xét mỹ thuật có giải thích, không phải phép đo GPU.

Nếu chỉ một người chấm, ghi điều đó. Không giả thành đánh giá đồng thuận. Nếu Q1 đạt nhưng Q3 không đạt, giữ hai kết quả riêng; không để hình tổng thể đẹp che mất vùng chức năng của bảng.

## 7. Dùng chẩn đoán VSM mà không nhầm dữ liệu nội bộ với kết quả cuối

### 7.1. Một lượt debug riêng

Sau bộ ảnh chất lượng, lưu trạng thái, khôi phục D0 rồi mở nhóm **Virtual Shadow Map** trong menu View Mode nếu phiên bản hỗ trợ. Thử lần lượt chế độ xem mask, trang và cache theo menu thực có sẵn. Ghi tên chế độ hiển thị, đèn đang được xem và chụp cả chú giải nếu có. Nếu menu không xuất hiện, ghi `DEBUG_UNAVAILABLE`, kiểm tra môi trường; không tự tô màu ảnh để thay bằng chứng.

Đối chiếu `r.Shadow.Virtual.Visualize` và các mode `mask`, `vpage`, `cache` trong tài liệu console. Bài ưu tiên UI để dễ ghi trạng thái. [Epic: Console Variables Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-console-variables-reference?application_version=5.6).

Không cần ghi nhớ ý nghĩa màu từ một ảnh trên mạng. Ghi chú giải của đúng bản engine và liên kết tài liệu cùng phiên bản. Chú giải khác hoặc mode thiếu là thông tin cần báo cáo, không phải lý do tự suy rằng VSM bị hỏng.

### 7.2. D_SHIFT: thay đổi một đồ vật trang trí

Khôi phục D0, giữ CAM_Detail cố định, Realtime bật. Chuẩn bị ghi màn hình nếu muốn quan sát quá trình thay đổi, không chỉ trạng thái cuối. Thay Z của SM_SignBar_D lên 220 cm trong Details; không kéo cả nhóm. Ghi thời điểm thao tác và phân biệt ba pha:

1. Trước thay đổi: bốn thanh ở vị trí B0.
2. Ngay sau thay đổi: chỉ một thanh có transform mới.
3. Sau khi dừng thao tác: camera, đèn và hình học đều không còn được chỉnh.

Quan sát các chế độ debug nếu có, ghi nhận sự khác biệt thực tế. Không viết sẵn “toàn bộ trang phải đỏ” hoặc “chỉ một ô thay đổi”; đó không phải tiêu chí đúng cho mọi framing. Mục tiêu là liên kết một thao tác đã biết với thay đổi chẩn đoán quan sát được, không ép kết quả khớp tranh minh họa.

Có thể bật `r.Shadow.Virtual.Cache.DrawInvalidatingBounds 1` trong lượt debug để xem bounds, rồi trả giá trị cũ. Không sửa Bounds Scale của mesh. [Epic: Console Variables Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-console-variables-reference?application_version=5.6).

### 7.3. Kết thúc debug là một bước có bằng chứng

Trả thanh D về Z = 200, xác nhận đèn D0, trả Lit, tắt bounds và các overlay đã bật. Truy vấn lại các giá trị đã thay nếu dùng console. Chụp CAM_Main dạng sạch để xác nhận phục hồi. Nếu không nhớ giá trị cũ, mở lại baseline đã lưu thay vì đo trong trạng thái không rõ.

Không thu số hiệu năng cuối cùng trong ảnh debug. Epic lưu ý trực quan hóa có ảnh hưởng đến hiệu năng, nên cần tắt trước khi profiling. Vì vậy, mọi lượt đo trong bài có một gate `DebugOverlaysOff = VERIFIED`; thiếu gate thì dữ liệu đo bị đánh dấu không hợp lệ. [Epic: Virtual Shadow Maps, Visualization](https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine?application_version=5.6).

## 8. Thu bằng chứng hiệu năng tách khỏi nhận xét mỹ thuật

### 8.1. Khi nào được ghi con số?

Chỉ ghi số sau khi thực sự chạy trên máy được mô tả trong manifest và giữ được dữ liệu gốc. Bài viết không cung cấp số đo mẫu để điền sẵn. Không lấy FPS từ video quảng bá, không đổi một số mặc định của console thành chi phí GPU, không nội suy từ ảnh cache.

Dùng `stat unit` để xem các thời gian tổng thể như Frame, Game, Draw và GPU; dùng `stat gpu` khi nhánh và phần cứng hỗ trợ để đọc thống kê GPU. Tên nhóm hoặc mục con có thể khác; lưu đúng nhãn thấy được, không tự đổi tên một mục tổng thành “chi phí riêng VSM”. [Epic: Stat Commands](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6).

Bài chỉ yêu cầu **đánh giá sơ bộ trong Editor**. Kết quả này có thể giúp đặt câu hỏi cho giai đoạn profiling bản game, nhưng không được dùng như cam kết cho Shipping build. Nếu GPU timing không khả dụng, ghi `UNAVAILABLE`; không dùng thời gian CPU để giả làm thời gian GPU.

### 8.2. Giao thức lấy mẫu do bài tập quy định

Chọn CAM_Main làm góc đo bắt buộc. Nếu đo thêm CAM_Detail, coi đó là bộ riêng và không trộn mẫu. Giữ cùng viewport hữu dụng, độ phân giải render, exposure, scalability, anti-aliasing, đèn, trạng thái camera và chế độ Editor giữa các case.

Với mỗi case chính, làm **3 lượt** độc lập theo quy tắc:

1. Áp dụng case, đọc lại thuộc tính và chụp bằng chứng cấu hình.
2. Xác nhận không còn thao tác dịch chuyển, tác vụ biên dịch hoặc tải tài nguyên đã biết.
3. Kiểm tra các overlay debug đã tắt. Chỉ bật công cụ thống kê cần cho giao thức.
4. Chờ 5 giây theo chính sách của lab; nếu có thông báo nền, hủy lượt và ghi lý do.
5. Trong cửa sổ 10 giây tiếp theo, ghi **10 quan sát**, khoảng một quan sát mỗi giây, từ cùng công cụ.
6. Lưu ảnh/clip hoặc dữ liệu thô kèm timestamps đủ để truy nguyên các giá trị đã chép.
7. Ghi run kết thúc, các gián đoạn và thay đổi điều kiện nếu có. Khôi phục trước lượt kế.

Đây là lấy mẫu thủ công để học kỷ luật thí nghiệm, không phải profiler tự động có độ chính xác một giây. Các giá trị hiển thị có thể đã được làm mượt và các mẫu có thể liên quan nhau. Không dùng 10 giá trị đó để tuyên bố khoảng tin cậy thống kê hoặc độ trễ cực trị của toàn trò chơi. Nếu cần quyết định phát hành, dùng giao thức capture phù hợp hơn và thử trên bản build đích.

Nếu VSync hoặc giới hạn frame đang làm kết quả khó giải thích, ghi rõ trạng thái. Không gỡ giới hạn chỉ ở một case. Mọi thay đổi chính sách giới hạn frame tạo một bộ thí nghiệm mới. Không trộn dữ liệu máy đang cắm điện với máy chuyển sang tiết kiệm pin.

### 8.3. Schema dữ liệu, không chứa kết quả giả

```csv
ExperimentID,Revision,CaseID,Camera,RunID,SampleIndex,RelativeSeconds,Frame_ms,Game_ms,Draw_ms,GPU_ms,ToolLabel,RawEvidence,Validity
MuseumShadowLab_01,B0,D0,CAM_Main,R1,,,,,,,stat_unit,NOT_CREATED,NOT_MEASURED
```

Ô số trống là **thiếu dữ liệu**, không phải 0. Không nạp chúng vào bảng tính rồi để công thức thay thành số 0 mà không ghi chú. Nếu cần một file dễ đọc, dùng chuỗi `NA` nhất quán và loại khỏi tính toán theo quy tắc đã ghi.

Ở từng run, tính median của các mẫu hợp lệ cho từng trường riêng. Khi có đủ ba run, trình bày cả ba median, khoảng nhỏ nhất–lớn nhất giữa các run và ghi số mẫu bị loại. Đừng chỉ đưa median chung để giấu một run không ổn định. Nếu thiếu mẫu hoặc có sự kiện nền, ghi run không hợp lệ thay vì chọn mười số đẹp nhất.

```text
delta_GPU = median_GPU(case_B) - median_GPU(case_A)
relative_delta = delta_GPU / median_GPU(case_A)
```

Hai biểu thức là định nghĩa toán học, không phải kết quả thực nghiệm. Chỉ tính relative_delta khi mẫu gốc hợp lệ và mẫu số dương. Dấu âm chỉ mô tả trường đang so có giá trị thấp hơn trong điều kiện đo; không chứng minh nguyên nhân nếu các điều kiện khác đã thay đổi.

### 8.4. Không gắn tổng frame cho riêng bóng

Nếu GPU tổng thay đổi nhưng không có mục profiling đủ rõ để tách bóng, viết “GPU tổng của cảnh thay đổi”, không viết “VSM tốn đúng phần chênh lệch”. Nếu Frame gần Game hơn GPU, một thay đổi GPU nhỏ có thể không hiện thành thay đổi FPS tương ứng. Đây là lý do giữ các trường riêng.

### 8.5. Ranh giới của quyết định

Trong bài này, **ngân sách hiệu năng sản phẩm chưa được giao**. Ghi `Budget = NOT ASSIGNED`. Vì vậy, bạn có thể xác định cấu hình cần đo thêm, hoặc mô tả chênh lệch đã đo hợp lệ; chưa được đóng dấu “đủ nhanh cho sản phẩm”.

Tương tự, chất lượng đạt ở desktop lab không tự thành đạt trên console, laptop khác hoặc mobile. Một kết luận có giới hạn rõ hữu ích hơn một con số có vẻ chính xác nhưng không biết thu ở đâu.

## Lỗi thường gặp và cách sửa

Các mục sau là hướng xử lý giả thuyết, không phải khẳng định lỗi đã xuất hiện trong lab.

| Triệu chứng | Nguyên nhân cần kiểm tra | Hệ quả nếu bỏ qua | Cách xử lý có kiểm soát |
|---|---|---|---|
| Không thấy bóng nào | Cast Shadows, đèn active, vị trí receiver, phương pháp thực | Có thể chấm nhầm một cảnh không dùng bóng mong muốn | Dùng D_OFF đối chiếu, đọc lại cấu hình trước khi tăng chất lượng |
| Dropdown có VSM nhưng môi trường không đúng | Forward Shading, RHI, SM, cảnh báo tính năng | Gán kết quả fallback cho VSM | Dừng, hoàn tất gate môi trường; không chữa bằng exposure |
| Bệ trông lơ lửng | Transform, khe hở thật, hướng đèn, bias | Chỉnh bóng để che lỗi dựng | Kiểm tra chân bệ Z = 0 bằng kích thước trước; sau đó mới lập case bias riêng |
| Mặt khối có vệt tự bóng | Hình học, normal, tham số bóng | Coi vật liệu mờ là nguyên nhân duy nhất | Giữ vật liệu gốc, ghi ảnh gần; thử từng thay đổi trong nhánh mới |
| Ba khoảng hở nhập thành mảng | Framing quá nhỏ, biên mềm, độ phân giải | Tăng chi phí mà không cải thiện nội dung đọc được | Kiểm tra kích thước ROI trước rồi so D0/D1 đúng camera |
| Bóng khác nhưng toàn ảnh cũng sáng hơn | Exposure, intensity, đèn phụ | So độ sáng thay vì so bóng | Trả exposure và đèn; chụp lại cả cặp, không sửa ảnh ngoài |
| Đèn điểm ảnh hưởng vùng không mong muốn | Attenuation Radius và transform | Lẫn vùng tác động với độ mềm | Giữ radius ảnh hưởng 1100 trong nhóm L; chỉ đổi Source Radius |
| Ảnh đứng yên đẹp nhưng clip có nhảy | Temporal state, camera chưa đứng yên, tác vụ nền | Một ảnh bị dùng để kết luận ổn định | Ghi cửa sổ quan sát cùng camera, giữ clip gốc và timestamp |
| Debug dường như xem sai đèn | Đèn được chọn hoặc thiết lập visualize còn sót | Suy luận cache cho nguồn sáng khác | Ghi đèn/mode thực, khôi phục rồi mở lại lượt debug |
| Timing khác mạnh giữa hai lượt | Overlay, shader, cửa sổ, giới hạn frame, tải máy | Quy nhiễu cho cấu hình bóng | Kiểm tra run validity, loại theo lý do đã định, lấy lại cặp đồng điều kiện |
| Ảnh sau Undo không về gốc | Một thuộc tính khác đã đổi hoặc Undo không bao phủ mọi thao tác | Dữ liệu mang nhãn B0 nhưng cảnh khác | Đọc bảng khôi phục, nạp baseline nếu cần, không dựa vào trí nhớ |
| Bóng thanh cuối biến mất ở D_SHIFT | Thanh sai transform, ra vùng nhận bóng/khung, trạng thái chưa rõ | Gọi ngay là lỗi cache | Xác nhận vị trí 0,212,220 và framing, chụp Lit lẫn debug riêng |

Về bias, tài liệu Movable Light Mobility mô tả đánh đổi giữa lỗi tự đổ bóng và bóng bị tách khỏi bề mặt. Vì thế, tăng bias không phải lệnh “sửa bóng” vô điều kiện. Bài không áp một giá trị bias chung cho VSM và mọi kỹ thuật; trước khi thử, kiểm tra thông số đó có liên quan đến đường bóng đang hoạt động trong phiên bản của bạn hay không. [Epic: Movable Light Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/movable-light-mobility-in-unreal-engine?application_version=5.6).

Một lỗi tốt để bàn giao gồm: revision, CaseID, camera, ảnh gốc, ROI, bước tái hiện, mô tả trực tiếp và điều chưa biết. Câu “bóng lỗi, tăng hết lên giúp tôi” không đủ để người khác tái hiện.

## 9. Nghiệm thu sản phẩm và viết quyết định

### 9.1. Hai cổng nghiệm thu độc lập

**Cổng kỹ thuật của lab** xác minh có thể tái tạo phép thử; **cổng hình ảnh/hiệu năng** xác minh kết quả thực. Một tài liệu hướng dẫn đầy đủ chưa thể thay kết quả thực thi.

| Mã | Tiêu chí | Bằng chứng cần có | Trạng thái trong bài viết |
|---|---|---|---|
| T01 | Môi trường đáp ứng nhánh chọn | Manifest, cài đặt và thông tin phiên thực | NOT VERIFIED |
| T02 | Đủ 10 mesh, đúng kích thước/transform | Outliner và bảng readback | NOT VERIFIED |
| T03 | Vật liệu mờ, không dịch chuyển chủ ý | Material graph và instance | NOT VERIFIED |
| T04 | Hai đèn có trạng thái rõ, mỗi case một đèn | Details của cả hai đèn | NOT VERIFIED |
| T05 | Ba camera và exposure cố định | Transform, kích thước ảnh, PP | NOT VERIFIED |
| T06 | Bốn case chỉ đổi biến đã chỉ định | Readback trước ảnh từng case | NOT RUN |
| Q01 | Đủ 12 ảnh gốc và các ROI định trước | File ảnh cùng quality record | NOT OBSERVED |
| Q02 | Có quan sát tĩnh theo cửa sổ quy định | Clip/chuỗi ảnh và timestamp | NOT OBSERVED |
| D01 | Debug tách biệt và đã khôi phục | Record trước/sau, Lit sạch | NOT RUN |
| P01 | Có đủ mẫu hợp lệ nếu đánh giá cost | Dữ liệu thô, 3 run/case, validity | NOT MEASURED |
| P02 | Có ngân sách trước khi gọi đạt sản phẩm | Ngân sách được người phụ trách giao | NOT ASSIGNED |
| R01 | Quyết định không vượt bằng chứng | Memo có phạm vi và việc còn thiếu | PENDING |

### 9.2. Bốn lý do thiết kế cần giải thích khi bàn giao

1. **Primitive có thể tích:** tạo được quan hệ hình học rõ và không phụ thuộc font, texture hay tài nguyên ngoài. Khi chuyển sang asset sản phẩm, phải kiểm tra lại hình học thật.
2. **Hai nhóm đèn tách nhau:** học hai kiểu điều khiển mà không gộp thay đổi ánh sáng vào một phép so sánh. Không dùng cross-group để tìm “đèn thắng”.
3. **Ảnh và timing riêng:** giữ bằng chứng mỹ thuật dễ đọc, tránh dùng overlay chẩn đoán làm nền đo cuối.
4. **Khôi phục có readback:** giảm nguy cơ case sau thừa hưởng thay đổi không ghi. Đổi revision minh bạch tốt hơn ghi đè dữ liệu.

Ngoại lệ được phép là thay giá trị hiệu chỉnh gốc cho vừa khả năng hiển thị của máy, hoặc thay camera trước baseline. Ngoại lệ không được phép là đổi biến giữa cặp mà không tạo case mới; cắt mất phần ảnh bị lỗi; hoặc tự gọi một run có gián đoạn là đạt.

### 9.3. Mẫu memo quyết định

```text
Scope:
  MuseumShadowLab, revision ..., desktop Editor ..., camera ...
Question:
  Chọn trong nhóm D hoặc nhóm L, không so chéo hai nhóm.
Configuration evidence:
  ...
Quality evidence:
  Q1 ..., Q2 ..., Q3 ..., Q4 ..., Q5 ...
Performance evidence:
  NOT MEASURED hoặc đường dẫn dữ liệu thật, công cụ và điều kiện.
Budget:
  NOT ASSIGNED hoặc ngân sách đã được giao.
Decision:
  PENDING / chọn có điều kiện / chưa chọn.
Reason:
  Một hoặc hai đánh đổi cụ thể, không dùng “đẹp hơn mọi mặt”.
Limits:
  Chưa đại diện bản đóng gói, nền tảng khác hoặc asset sản phẩm.
Next verification:
  Một phép kiểm tiếp theo cụ thể và điều kiện hoàn tất.
```

Tại thời điểm chỉ đọc bài, lựa chọn trung thực là **PENDING**. Bạn có thể nghiêng về một ý đồ biên mềm hơn, nhưng sở thích không tự thành kết quả thử nghiệm.

### 9.4. Quyết định đầu-cuối và cách nhận bàn giao

Với dữ kiện thực sự có trong bài, hồ sơ mẫu hoàn chỉnh về **quyết định thiết kế** là bảng dưới. Đây không phải hồ sơ nghiệm thu đã chạy. Dấu chấm giữ chỗ trong mẫu memo trên phải được người thực hành thay bằng dữ kiện thật hoặc trạng thái chưa ghi nhận; không được coi chúng là kết quả ngầm.

| Trường quyết định | Giá trị bàn giao ở thời điểm chỉ có đặc tả |
|---|---|
| DecisionID | MUSEUM-SHADOW-01 |
| Đầu vào | Gian trưng bày 10 mesh, hai nhóm đèn D/L độc lập, ba camera cố định, VSM là phương pháp yêu cầu |
| Phương án khảo sát | D0/D1 so Source Angle; L0/L1 so Source Radius; không xếp hạng chéo nhóm |
| Đầu ra cần thu | 12 ảnh gốc, hai ảnh xác nhận khôi phục, hồ sơ ROI, lượt debug riêng và dữ liệu thô nếu đo hiệu năng |
| Trạng thái môi trường | NOT VERIFIED; chưa đủ để tuyên bố phương pháp thực tế là VSM |
| Trạng thái chất lượng | NOT OBSERVED; các góc và ROI mới là hợp đồng cần kiểm tra |
| Trạng thái hiệu năng | NOT MEASURED; Budget = NOT ASSIGNED |
| Quyết định hiện tại | PENDING; chưa chọn cấu hình cho phát hành |
| Điều kiện mở lại | Có bằng chứng môi trường, ảnh đúng điều kiện, readback khôi phục và phạm vi quyết định rõ |
| Phạm vi giới hạn | Editor lab; chưa đại diện asset sản phẩm, bản đóng gói hoặc thiết bị khác |

**Luồng bàn giao:** người dựng nhận bảng hình học và manifest, dựng cảnh, lưu B0 rồi giao revision cùng readback cấu hình. Người đánh giá nhận đúng B0, thực hiện các case độc lập, gắn bằng chứng với CaseID/camera và giao lại trạng thái T/Q/D/P. Người ra quyết định nhận memo, giữ các phần chưa đo tách riêng và chỉ chấp thuận trong phạm vi bằng chứng có thật. Chưa phân công người thực hiện thì ghi vai trò còn trống, không ký hộ hoặc tự biến PENDING thành đã duyệt.

**Nhánh ngoại lệ cụ thể:** nếu T01 bị chặn vì Forward Shading đang bật, người dựng bàn giao manifest cùng ảnh Settings và nhãn BLOCKED_PLATFORM; không tiếp tục gọi ảnh fallback là kết quả VSM. Sau khi một revision lab riêng đáp ứng cổng được xác minh, phải tạo lại B0 và các cặp bị ảnh hưởng. Không giữ ảnh cũ rồi chỉ sửa tên phương pháp trong hồ sơ.

**Điều kiện trả lại hồ sơ:** thiếu revision, không tìm được ảnh gốc, không đọc được trạng thái đèn inactive hoặc chưa xác nhận phục hồi đều ngăn người nhận tái hiện. Ghi rõ thành phần thiếu và vai trò cần bổ sung. Một gói đủ file nhưng bằng chứng chưa có vẫn có thể được nhận để tiếp tục thực hành, không phải được nhận như sản phẩm đã nghiệm thu.

## Bài thực hành

Làm phần này mà không mở lời giải ngay. Mỗi bài dùng lại lab nhưng có đầu vào và sản phẩm riêng; không cộng các case của bài tập vào ma trận bắt buộc nếu chưa gắn nhãn.

### Bài 1 — Kiểm toán hình học trước khi sửa bóng

Đầu vào: Cube gốc 100 cm, bệ scale Z = 1 và tâm Z = 50; khối scale Z = 1.6 và tâm Z = 182. Có nhận xét “khối trông hơi treo”. Tính cao độ mặt bệ, chân khối và khoảng hở thật. Đề xuất sửa một giá trị hình học, không thay đèn. Nộp phép tính và một dòng baseline mới cần cập nhật.

### Bài 2 — Cứu một phép so sánh không hợp lệ

Một người chụp D0 ở CAM_Main, 1280 × 720, Source Angle 0.5; sau đó chụp “D1” ở viewport rộng hơn, Source Angle 2 và Exposure Compensation +1. Họ kết luận bóng của D1 đẹp và nhanh hơn. Liệt kê dữ kiện không đủ hoặc bị nhiễu, rồi thiết kế lại cặp ảnh. Nộp hai quality record khung và danh sách trường phải giống nhau.

### Bài 3 — Nhịp bảng thay đổi

Đổi riêng tâm Y của Bar_C từ 176 thành 180, giữ bề rộng thanh 8 cm. Các tâm còn lại là 128,148,212. Tính ba khoảng hở hình học mới. Thiết kế case `SIGN_C180` để kiểm tra nhịp bóng, không đổi Source Angle cùng lúc. Nộp kết quả tính, biến độc lập, camera/ROI và điều kiện khôi phục.

### Bài 4 — Quyết định khi thiếu dữ liệu

Giả sử đã có đủ ảnh cho thấy L1 đạt các tiêu chí ảnh của lab, còn L0 có Q3 ở mức REVIEW. Chưa có GPU timing và chưa được giao ngân sách. Viết memo không quá 180 từ tiếng Việt: điều có thể chọn, điều chưa thể khẳng định và phép kiểm tiếp theo. Không tự sinh số mili giây để hoàn thành bảng.

<details>
<summary>Lời giải và cách tự đối chiếu bài tập</summary>

**Bài 1.** Mặt bệ = 50 + 100/2 = 100 cm. Chiều cao khối = 100 × 1.6 = 160 cm; chân khối = 182 − 160/2 = 102 cm. Có khe 2 cm thật. Trả tâm khối về Z = 180 để chân về 100; không dùng bias hoặc tăng độ mềm để giấu khe. Cần cập nhật revision và chụp lại những ảnh baseline đã dùng hình học sai.

**Bài 2.** Camera/frame hữu dụng và exposure thay đổi nên ảnh không cô lập Source Angle. “Nhanh hơn” còn không có dữ liệu timing. Khôi phục B0, dùng đúng CAM_Main với transform đã ghi, cùng 1280 × 720 thực, cùng exposure, intensity, renderer, AA, scalability và trạng thái đèn. Hai record chỉ khác CaseID, Source Angle, tên ảnh và thời điểm. Chụp lại cả cặp, không kéo ảnh D1 cũ về cùng kích thước rồi coi như thí nghiệm được sửa.

**Bài 3.** Khoảng hở là (148 − 128) − 8 = 12 cm; (180 − 148) − 8 = 24 cm; (212 − 180) − 8 = 24 cm. Đây chỉ là khoảng hở thế giới, không phải dự đoán pixel bóng. Biến độc lập là Y của C. Giữ nhóm đèn D0, camera CAM_Detail và ROI Q3; các yếu tố khác giữ nguyên. Khôi phục Y về 176, đọc lại và xác nhận baseline. Không sửa khoảng hở để “bù” biên bóng trong cùng case.

**Bài 4.** Một memo hợp lệ có thể đề xuất L1 làm ứng viên mỹ thuật cho đúng cảnh và camera đã chụp, vì ảnh đã đáp ứng hợp đồng đã đặt. Nó phải giữ phần hiệu năng là NOT MEASURED, ngân sách NOT ASSIGNED và chưa chốt phát hành. Bước tiếp theo là đo ba run/case theo điều kiện khóa, xin ngân sách sản phẩm, rồi đối chiếu chất lượng lẫn cost. Không cần loại L0 vĩnh viễn: REVIEW nghĩa là còn cần xác minh, không tự đồng nghĩa REJECT.

</details>

## Câu hỏi tự kiểm tra

1. Một ảnh Settings có đủ chứng minh frame đang đánh giá dùng đúng VSM không?
2. Vì sao không thay Attenuation Radius khi mục tiêu là thử Source Radius?
3. Ảnh Lit tĩnh có chứng minh được Q4 ổn định trong 10 giây không?
4. Vì sao không tính các ô GPU trống thành 0?
5. Nếu ảnh debug trông ít thay đổi hơn, có thể kết luận frame nhanh hơn không?
6. Một cấu hình đạt ở lab Editor có tự đạt điều kiện phát hành không?

<details>
<summary>Đáp án tự kiểm tra có giải thích</summary>

1. **Không.** Cần kết hợp nền tảng, renderer, RHI/SM, trạng thái thực của đèn và các override; ảnh dropdown mới xác nhận ý định cấu hình.
2. Hai bán kính là hai biến khác nhau. Thay phạm vi tác động làm đổi điều kiện chiếu sáng, khiến cặp thử không còn cô lập kích thước nguồn.
3. **Không.** Ảnh tĩnh chỉ ghi một trạng thái; tiêu chí thời gian cần clip hoặc chuỗi quan sát có dấu thời gian và camera cố định.
4. Trống nghĩa là chưa thu được dữ liệu. Số 0 là một giá trị số và sẽ làm sai median, chênh lệch, nhận xét hiệu năng.
5. **Không.** Debug là bằng chứng hỗ trợ chẩn đoán; phải đo trong điều kiện phù hợp, tắt overlay và ghi phạm vi metric.
6. **Không.** Còn phụ thuộc ngân sách, bản build, thiết bị đích, asset thực và toàn bộ điều kiện chưa thử. Chỉ kết luận trong phạm vi đã có bằng chứng.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng phiên bản engine, GPU, driver, RHI/SM và renderer.
- [ ] Đã kiểm tra hỗ trợ VSM, không dùng fallback làm kết quả VSM.
- [ ] Đủ 10 mesh với kích thước và transform đọc lại.
- [ ] Material graph không có nhánh dịch chuyển hoặc hiệu ứng ngoài đặc tả.
- [ ] Bệ, khối và bảng có tiếp xúc hình học đúng ở B0.
- [ ] Đèn inactive thật sự không đóng góp cho case đang chụp.
- [ ] Camera, ảnh hữu dụng và exposure đã khóa trước baseline.
- [ ] Bốn case chỉ đổi biến đã ghi trong từng nhóm.
- [ ] Đủ 12 ảnh gốc, tên case rõ, crop không thay ảnh gốc.
- [ ] ROI được định trước và các nhận xét có vị trí kiểm tra.
- [ ] Tiêu chí theo thời gian có bằng chứng theo thời gian.
- [ ] D_OFF và D_SHIFT được ghi riêng, đã khôi phục.
- [ ] Debug overlay đã tắt trước lượt đo hiệu năng.
- [ ] Số liệu thật có dữ liệu gốc; thiếu dữ liệu không bị biến thành 0.
- [ ] Quyết định tách cấu hình, hình ảnh, cost và phạm vi áp dụng.
- [ ] Không tuyên bố đã chạy, đã đo hoặc đã đạt phát hành khi chưa có bằng chứng.

## Tài liệu tham khảo

Các trang Epic dưới đây đã được kiểm tra truy cập khi soạn; liên kết khóa mốc tài liệu 5.6 để người học đối chiếu. Việc trang có thể mở không chứng minh dự án của bạn đã chạy tính năng. Nếu dùng nhánh khác, chọn đúng phiên bản trên trang và ghi khác biệt trong manifest.

- [Virtual Shadow Maps](https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine?application_version=5.6): nền tảng VSM, trực quan hóa và giới hạn cần đọc.
- [Rendering Settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/rendering-settings-in-the-unreal-engine-project-settings?application_version=5.6): Shadow Map Method và tương thích renderer.
- [Hardware and Software Specifications](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine?application_version=5.6): gate tính năng, không chỉ cấu hình mở Editor.
- [Directional Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/directional-lights-in-unreal-engine?application_version=5.6): thuộc tính đèn định hướng.
- [Point Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/point-lights-in-unreal-engine?application_version=5.6): thuộc tính đèn điểm và hai loại bán kính.
- [Auto Exposure](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6): chính sách khóa exposure.
- [Console Variables Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-console-variables-reference?application_version=5.6): đối chiếu tên biến, không sao chép mặc định sang mọi dự án.
- [Stat Commands](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6): công cụ thống kê và phạm vi dữ liệu.
- [Movable Light Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/movable-light-mobility-in-unreal-engine?application_version=5.6): đọc thêm đánh đổi bias; cần đối chiếu kỹ thuật bóng thực tế.

