# Cấu hình Lumen và đánh giá chi phí theo cảnh cùng thiết bị đích

> **Trọng tâm:** Xây một phòng trưng bày ảo có ánh sáng ổn định, xác nhận đường kết xuất Lumen thực sự đang dùng, rồi thu bằng chứng chất lượng và chi phí trên đúng thiết bị. Không biến một lựa chọn trong Project Settings thành lời hứa về hiệu năng.

> **Nguyên tắc cốt lõi:** Chỉ chấp nhận một cấu hình khi biết rõ cảnh, góc nhìn, phiên bản, đường kết xuất, độ phân giải và điều kiện đo. Ảnh đẹp chứng minh được một phần chất lượng; ảnh đẹp không tự chứng minh thời gian khung hình, bộ nhớ hoặc khả năng chạy trên máy khác.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt Lumen GI, Lumen Reflections, chiếu sáng trực tiếp, phản xạ vật liệu và hậu kỳ khi quan sát một phòng trưng bày.
2. Thiết lập dự án desktop deferred, chọn đường software hoặc hardware có điều kiện, rồi kiểm tra thay vì suy từ tên GPU.
3. Dựng lại phòng, vật liệu, đèn, volume và ba camera theo một công thức Editor không phụ thuộc tài nguyên tải ngoài.
4. Dùng Lumen visualization và Mesh Distance Fields để đặt giả thuyết về biểu diễn cảnh, không coi debug view là ảnh sản phẩm.
5. Tổ chức so sánh từng biến, có trạng thái khôi phục, kiểm soát exposure và độ phân giải.
6. Tách chi phí GPU, chi phí CPU và thời gian khung hình; không cộng mù các pass hoặc suy thời gian GPU từ FPS.
7. Bàn giao hồ sơ cho từng thiết bị với giới hạn hỗ trợ, kết quả chất lượng, phép đo có nguồn và quyết định giữ, sửa hoặc không hỗ trợ.

## 1. Bài toán sản phẩm: phòng trưng bày không được chỉ đẹp trên máy tác giả

Bài thuộc chương **Ánh sáng và kết xuất** của module **GAME_UNREAL_ENGINE**. Ngữ cảnh là phát triển sản phẩm bằng Unreal Engine; bài thực hành tập trung vào Editor, cấu hình đồ họa và hồ sơ nghiệm thu trước khi đội dự án đưa cấu hình vào bản đóng gói. Không cần viết C++ hay Blueprint để dựng hiện vật học tập này. Không dùng người thật, dữ liệu giám sát, chuyển động nhấp nháy hay nội dung gây hại. Đèn, hiện vật và camera đều đứng yên khi lấy mẫu.

**Phạm vi phiên bản và mức bằng chứng:** Quy trình được thiết kế theo giao diện và tài liệu Epic có bộ chọn **Unreal Engine 5.6**. URL có `application_version=5.6` không ghim một bản vá bất biến. Khi thực hành, phải ghi phiên bản đầy đủ trong Help > About Unreal Editor, loại bản cài hoặc mã revision nếu là bản source. Với 5.5, 5.7 hoặc bản tùy biến, kiểm tra lại tên thuộc tính, điều kiện hỗ trợ và giá trị hiệu lực. Tài liệu này không khẳng định đã chạy Editor, tạo uasset, biên dịch, đóng gói hoặc đo GPU. Mọi ô kết quả ban đầu đều là **NOT RUN / NOT MEASURED**; các con số hình học, cấu hình và ngân sách bên dưới là dữ liệu thiết kế của bài, không phải benchmark.

Một bảo tàng ảo cần một phòng để trưng bày các khối điêu khắc hình học. Bức tường màu giúp quan sát ánh sáng hắt; sàn có hai mức nhám giúp đối chiếu phản xạ; một hốc phía sau vách giúp xem vùng gián tiếp. Chuyến tham quan trong phạm vi bài là xem ba góc cố định, không phải hệ thống điều khiển nhân vật.

Yêu cầu hình ảnh của bài tự đặt ra như sau:

- Tường trắng phải giữ được khối và mối tiếp xúc, không biến thành một mảng trắng cháy.
- Tường màu được phép góp sắc nhẹ lên vùng nhận sáng gần đó; không yêu cầu đạt một giá trị quang trắc cố định.
- Bệ và khối cầu nằm trong vùng nhìn còn phân biệt được với sàn ở từng góc.
- Mảng sàn bóng có phản xạ phù hợp với phương án đã chọn, không bắt buộc giống gương quang học.
- Vùng hốc không có vệt sáng xuyên tường rõ ràng sau khi cảnh ổn định.
- Chất lượng đạt yêu cầu phải đi cùng chi phí đo trên thiết bị đích, không chỉ trên máy dựng.

Sản phẩm của bài là **MuseumLumenLab**, gồm một map tác giả và bộ phiếu đối chiếu. Đây là một hiện vật Editor có thể dựng lại bằng thao tác, không phải một trình benchmark tự động. Map chịu trách nhiệm hình ảnh; người thực hành chịu trách nhiệm chọn biến thể và ghi nhật ký. Nếu sau này cần tự động hóa camera hay thu trace, phải tạo công việc bổ sung có kiểm thử riêng, không ngầm coi nó đã có trong bản thực hành.

### 1.1. Hợp đồng đầu vào và đầu ra

| Thành phần | Hợp đồng trong bài |
| --- | --- |
| Đầu vào bắt buộc | Engine đã cài, dự án thực hành riêng, thiết bị có quyền sử dụng, khả năng mở desktop deferred |
| Đầu vào do người học điền | Phiên bản engine, OS, CPU, GPU, driver, RHI, shader model, nguồn điện, màn hình và công cụ thu |
| Tài nguyên được phép dùng | Cube, Sphere có sẵn trong Engine; vật liệu tự tạo; đèn và Camera Actor |
| Đầu ra Editor | Map lưu được, đúng transform, một Post Process Volume chủ quản, ba camera cố định |
| Đầu ra phân tích | Bảng cấu hình hiệu lực, ảnh cùng góc, phiếu chạy, bảng thời gian và quyết định theo thiết bị |
| Chưa nằm trong bài | Gameplay, đóng gói đa nền tảng, mobile, VR, chứng nhận console, đo điện năng hoặc công nhận màu tuyệt đối |
| Quy tắc khi thiếu dữ liệu | Ghi UNKNOWN hoặc NOT MEASURED và chặn kết luận tương ứng, không điền số ước lượng như số đo |

### 1.2. Ngân sách không phải benchmark

Mục tiêu 60 khung hình/giây tương ứng 1000 / 60 ≈ 16,67 ms mỗi khung: đây là phép chia, không phải số đo. Điền `BudgetFrameMs` và `BudgetLumenScopeMs` sau khi thống nhất thiết bị, chất lượng và độ phân giải. Không lấy mục tiêu console của Epic làm lời hứa cho PC.

## 2. Mô hình tinh thần: cấu hình, biểu diễn và hình ảnh là ba lớp khác nhau

Lumen giải quyết chiếu sáng gián tiếp và phản xạ. Với phòng này, câu hỏi quan sát là “vùng không được đèn chiếu trực tiếp nhận sáng ra sao?” và “bề mặt phản xạ thể hiện phần còn lại của phòng như thế nào?”. Đừng dùng độ sáng của chính nguồn Rect Light để kết luận về chất lượng GI.

Phân tích thành ba lớp:

1. **Ý định cấu hình:** Project Settings, override của volume, scalability và các giá trị console được yêu cầu.
2. **Đường đang hoạt động:** Renderer, RHI, tính năng phần cứng, shader và cấu hình thực tế của phiên chạy.
3. **Kết quả:** Hình ảnh cuối, tính ổn định theo thời gian và chi phí trên thiết bị.

Lớp thứ nhất không đủ chứng minh lớp thứ hai. Lớp thứ ba cũng không cho biết duy nhất một nguyên nhân: ảnh tối có thể do đèn, exposure, vật liệu hoặc hình học, không nhất thiết Lumen hỏng.

Theo trang [Lumen Global Illumination and Reflections](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine?application_version=5.6), GI và Reflections được chọn riêng; Generate Mesh Distance Fields là phụ thuộc cho software tracing và cần khởi động lại khi bật. Trong bài, dùng đèn Movable và không dựa vào lightmap tĩnh. Điều này làm ý định bài rõ hơn, không phải chỉ dẫn chuyển toàn bộ dự án đang có lightmap sang Lumen mà không đánh giá lại.

### 2.1. Vì sao phải xem nhiều biểu diễn?

Hình học nhìn trực tiếp, dữ liệu bề mặt của Lumen, distance field và ảnh sau hậu kỳ không phải cùng một lớp. Trang [Lumen Technical Details](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine?application_version=5.6) mô tả các đường tracing và visualization. Bài dùng chúng để lập giả thuyết, không tái triển khai thuật toán hoặc đồng nhất Lumen với Path Tracer.

### 2.2. Chuỗi quyết định cần đi qua

```mermaid
flowchart TD
    A[Chốt phiên bản và thiết bị] --> B{Đủ điều kiện dự kiến?}
    B -- Không --> C[Ghi không đủ điều kiện hoặc chưa xác minh]
    B -- Có --> D[Tạo bản thực hành riêng]
    D --> E[Dựng phòng và vật liệu chuẩn]
    E --> F[Đặt đèn ổn định và khóa exposure]
    F --> G[Chọn nhánh software nền]
    G --> H[Khởi động lại và chờ dữ liệu sẵn sàng]
    H --> I[Đọc cấu hình hiệu lực]
    I --> J{Đường hoạt động đã rõ?}
    J -- Chưa --> K[Dừng đo và bổ sung bằng chứng]
    J -- Rõ --> L[Kiểm tra ba camera cùng debug view]
    L --> M{Chất lượng hợp lệ?}
    M -- Không --> N[Đặt giả thuyết sửa một biến]
    N --> H
    M -- Có --> O[Thu chuỗi đo cùng điều kiện]
    O --> P[Đối chiếu giới hạn và ngân sách]
    P --> Q{Cần nhánh hardware đủ điều kiện?}
    Q -- Có --> R[Tạo phiên chạy riêng và đo lại]
    R --> I
    Q -- Không --> S[Chọn cấu hình hoặc ghi chưa chấp nhận]
    S --> T[Khôi phục baseline và bàn giao]
    C --> T
    K --> T
```

Sơ đồ có điểm dừng. Khi chưa biết đường thực thi, thêm số vào bảng không làm phép đo đáng tin hơn.

## 3. Cổng tương thích: engine mở được không có nghĩa mọi tính năng đều hỗ trợ

### 3.1. Chọn một nhánh thực hành có giới hạn

Nhánh bắt buộc trong bài là **desktop Windows, deferred rendering, Lumen software tracing**, nhưng chỉ thực hiện khi máy thực sự đáp ứng điều kiện của phiên bản đang cài. Nhánh hardware là tùy chọn có cổng kiểm tra riêng. Bài không yêu cầu mua GPU mới, không đoán khả năng từ hậu tố tên máy và không hạ RHI chỉ để làm biến mất một cảnh báo.

Kiểm tra trước:

| Cổng | Bằng chứng cần lưu | Nếu chưa rõ |
| --- | --- | --- |
| Engine | Phiên bản đầy đủ và nguồn bản cài | Không tuyên bố tái lập được |
| Renderer | Forward Shading tắt trong dự án này | Chặn nhánh Lumen của bài |
| Nền tảng | OS, RHI và shader model thực tế từ phiên chạy | Không suy từ Project Settings |
| Software path | Generate Mesh Distance Fields, dữ liệu đã hoàn tất và view phù hợp | Chưa đo baseline |
| Hardware path | Hỗ trợ OS/RHI/GPU, setting, restart và xác nhận hiệu lực | Chỉ chạy software nếu nó đủ điều kiện |
| Thiết bị đích | Mã máy cụ thể và điều kiện dùng | Chưa kết luận sản phẩm |

Trang [Hardware and Software Specifications](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine?application_version=5.6) có yêu cầu riêng cho các tính năng kết xuất. Những bảng “máy khuyến nghị để dùng Editor” không thay thế bảng tính năng. Trang Technical Details cũng có phần platform support. Nếu danh sách ở hai trang khác mức chi tiết hoặc có khác biệt, ghi rõ cả hai và chọn phạm vi bảo thủ; không lấy một câu đơn lẻ để chứng nhận mọi GPU cùng họ. Phải đối chiếu phiên bản cài và kết quả chạy thật.

### 3.2. Không suy rộng nền tảng

Bài không chứng minh hỗ trợ mobile, VR hay mọi OS. “Chưa thử” khác “không hỗ trợ”. Muốn đổi nền tảng, làm ma trận riêng. Toàn bộ thao tác chỉ trên dự án thực hành mới hoặc bản sao có thể khôi phục.

### 3.3. Phiếu máy tối thiểu trước khi dựng

```text
DeviceID: UNKNOWN
EngineVersionFull: UNKNOWN
EngineBuildOrRevision: UNKNOWN
OSBuild: UNKNOWN
CPU: UNKNOWN
GPUAndVRAM: UNKNOWN
DriverVersion: UNKNOWN
ActualRHI: UNKNOWN
ActualShaderModel: UNKNOWN
PowerModeAndAC: UNKNOWN
DisplayModeAndRefresh: UNKNOWN
EditorOrGame: Editor
Renderer: deferred, to verify
ExpectedPath: software
EffectivePathEvidence: NOT RUN
SupportGate: UNVERIFIED
```

Đây là biểu mẫu, không phải output mẫu từ Unreal. Không thay UNKNOWN bằng “máy mạnh” hoặc “card RTX” vì hai cụm ấy không đủ tái lập phiên chạy.

## 4. Sản phẩm mẫu: MuseumLumenLab từ dựng cảnh đến quyết định

### 4.1. Cấu trúc nội dung do bài quy ước

Tạo dự án Blueprint Blank, desktop, không dùng Starter Content nếu hộp thoại có lựa chọn đó. Đặt tên `MuseumLumenLab`. Tên thư mục dưới đây là quy ước của bài, không phải thư mục bắt buộc của engine:

```text
Content/MuseumLumenLab/
    Maps/L_MuseumLumen
    Materials/M_MuseumSurface
    Materials/MI_WallNeutral
    Materials/MI_WallColor
    Materials/MI_FloorMatte
    Materials/MI_FloorGloss
    Materials/MI_Plinth
    Materials/MI_Exhibit
```

Bộ phiếu, ảnh và trace được giữ ngoài Content trong một thư mục bằng chứng do người thực hành chọn. Không đổi tên thủ công uasset ngoài Content Browser. Không bắt buộc tạo text asset trong Unreal: phiếu có thể là tài liệu văn bản riêng.

Map sở hữu bố cục; material instance sở hữu giá trị bề mặt; đèn sở hữu nguồn sáng; PP_Museum sở hữu exposure; camera sở hữu góc nhìn. Người thực hành quản lý vòng đời case: áp cấu hình, xác minh, quan sát, đo, khôi phục. Không có logic tự chạy ngầm.

### 4.2. Hệ tọa độ, kích thước và quy tắc hình học

Dùng đơn vị mặc định centimet. X là chiều dài phòng, Y là ngang phòng, Z hướng lên. Sàn hữu ích từ X = -600 đến 600, Y = -400 đến 400, cao từ Z = 0 đến 400. Các con số này là thiết kế phòng học, không phải kích thước tối ưu mà Epic bảo đảm.

Dùng Static Mesh Cube có kích thước gốc 100 × 100 × 100 cm. Kiểm tra kích thước trong Editor trước khi áp dụng Scale; nếu asset đang dùng không có kích thước ấy, không nhập Scale bảng một cách máy móc. Nhân kích thước gốc theo mỗi trục để thu kích thước mong muốn. Tất cả Cube kín; không dùng Plane một mặt làm tường.

Trong Content Browser bật hiển thị Engine Content nếu cần và tìm Cube/Sphere trong `/Engine/BasicShapes`. Kéo vào map hoặc dùng Place Actors > Shapes. Nếu một bản engine có vị trí hiển thị khác, tìm bằng tên asset rồi kiểm tra mesh nguồn; không thay bằng một mesh nhiều chi tiết ngoài bài mà vẫn gọi đó là cùng baseline.

| Actor label | Location X, Y, Z | Scale X, Y, Z | Vai trò và material |
| --- | --- | --- | --- |
| SM_FloorLeft | 0, -200, -10 | 12, 4, 0.2 | Nửa sàn, MI_FloorMatte |
| SM_FloorRight | 0, 200, -10 | 12, 4, 0.2 | Nửa sàn, MI_FloorGloss |
| SM_WallBack | 610, 0, 200 | 0.2, 8.4, 4 | Tường cuối, MI_WallNeutral |
| SM_WallFront | -610, 0, 200 | 0.2, 8.4, 4 | Tường trước, MI_WallNeutral |
| SM_WallLeft | 0, -410, 200 | 12, 0.2, 4 | Tường màu, MI_WallColor |
| SM_WallRight | 0, 410, 200 | 12, 0.2, 4 | Tường trung tính |
| SM_Ceiling | 0, 0, 410 | 12.4, 8.4, 0.2 | Trần, MI_WallNeutral |
| SM_Partition | 280, 0, 150 | 0.2, 3, 3 | Vách hốc, MI_WallNeutral |
| SM_PlinthA | -150, -160, 50 | 1.2, 1.2, 1 | Bệ trái, MI_Plinth |
| SM_PlinthB | 150, 160, 50 | 1.2, 1.2, 1 | Bệ phải, MI_Plinth |
| SM_ExhibitA | -150, -160, 150 | 1, 1, 1 | Sphere, MI_Exhibit |
| SM_ExhibitB | 150, 160, 150 | 1, 1, 1 | Sphere, MI_Exhibit |

Tất cả Rotation của mesh là 0, 0, 0; giữ Mobility Static cho mesh vì hình học đứng yên. Static Mesh mobility và Static Light là hai khái niệm khác nhau: dùng mesh không di chuyển không đồng nghĩa đèn phải bake. Sphere gốc 100 cm có đáy tại Z = 100 khi tâm ở 150, vừa chạm mặt bệ tại Z = 100. Kiểm tra asset thực tế vì một asset khác cùng tên có thể khác kích thước.

Tường và trần có bề dày 20 cm. Cấu trúc riêng từng mặt giúp dễ thấy khe hở và dễ sửa một thành phần. Kiểm tra mặt sàn Z = 0, mặt trong tường X = ±600, Y = ±400 và mặt dưới trần Z = 400. Vách ở giữa tạo vùng sau vách nhìn từ camera C; đó là vùng quan sát gián tiếp chứ không phải một phòng kín hoàn toàn.

### 4.3. Tạo vật liệu bằng một graph nhỏ

Tạo Material `M_MuseumSurface`, Material Domain = Surface, Blend Mode = Opaque, Shading Model = Default Lit, Two Sided tắt. Trong graph:

1. Thêm Vector Parameter `BaseTint`, nối vào Base Color.
2. Thêm Scalar Parameter `RoughnessValue`, nối vào Roughness.
3. Thêm Scalar Parameter `MetallicValue`, nối vào Metallic.
4. Không nối texture, World Position Offset hoặc Emissive Color.
5. Giữ các input khác ở mặc định; Apply, Save.
6. Tạo sáu Material Instance bằng Content Browser, bật override đúng ba parameter và nhập bảng.

| Instance | BaseTint RGB tuyến tính do bài đặt | RoughnessValue | MetallicValue |
| --- | --- | --- | --- |
| MI_WallNeutral | 0.60, 0.60, 0.60 | 0.80 | 0 |
| MI_WallColor | 0.45, 0.08, 0.05 | 0.80 | 0 |
| MI_FloorMatte | 0.18, 0.18, 0.18 | 0.80 | 0 |
| MI_FloorGloss | 0.18, 0.18, 0.18 | 0.20 | 0 |
| MI_Plinth | 0.35, 0.35, 0.35 | 0.65 | 0 |
| MI_Exhibit | 0.55, 0.55, 0.55 | 0.35 | 0 |

Nhập RGB theo chế độ màu tuyến tính của Color Picker hoặc trực tiếp thành phần parameter phù hợp; ghi rõ nếu công cụ nhập đang ở sRGB và quy đổi theo Editor, không coi mã màu giao diện là dữ liệu đo phản xạ. Đây là màu học tập, không phải mẫu vật liệu đã hiệu chuẩn ngoài đời.

Roughness điều khiển độ sắc hoặc nhòe của phản xạ; nó không phải công tắc bật GI. Bảng cố ý giữ BaseTint hai nửa sàn giống nhau để thay đổi chính là độ nhám. Nội dung về input dựa trên [Material Inputs](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine?application_version=5.6). Nếu đổi màu và roughness đồng thời, không còn phép so sánh tách biến của bài.

### 4.4. Ba lý do thiết kế và nhánh ngoại lệ

Các lựa chọn sau là ràng buộc của hiện vật học tập, không phải preset áp dụng cho mọi sản phẩm:

| Quyết định | Vì sao chọn | Đánh đổi và bằng chứng phải giữ |
| --- | --- | --- |
| **Thiết kế 1: tách tường, sàn, trần thành mesh kín và giữ vật liệu đơn giản** | Dễ đối chiếu hình học với Surface Cache/distance field và khoanh một thành phần gây lỗi; không lẫn texture hoặc emissive với thay đổi GI | Phòng này không đại diện toàn bộ cảnh nghệ thuật. Giữ bảng transform, ảnh biểu diễn và mã mesh để người dựng kiểm lại trước khi nâng chất lượng |
| **Thiết kế 2: một volume chủ quản, ba camera bất động, exposure khóa** | Giảm số nguồn override và tạo các cặp ảnh có cùng điều kiện; ba góc phủ toàn phòng, vùng hắt màu và hốc sau vách | Chưa đánh giá chuyển động camera hoặc thay đổi ánh sáng. Giữ ảnh Details, transform và pixel render; không suy kết quả ba góc thành mọi tuyến tham quan |
| **Thiết kế 3: software baseline riêng, hardware có cổng và phiên riêng** | Có một cấu hình nền rõ để khôi phục, đồng thời không ép tính năng lên thiết bị chưa xác nhận; khác biệt path được ghi thay vì che đi | So path có thể kéo theo nhiều phụ thuộc, nên không gọi mọi delta là tác dụng của một checkbox. Giữ snapshot hai cấu hình và bằng chứng hỗ trợ trước khi chọn |

**Ngoại lệ về tính hợp lệ:** nếu đang chạy SW-Q mà exposure hoặc camera trôi, đánh dấu cặp so sánh INVALID trong hồ sơ của bài, giữ bằng chứng cũ và khôi phục baseline. Cặp đó không được dùng để chọn cấu hình; chỉ thu lại sau khi A08–A10 và A19 đạt. Không “chữa” bảng bằng cách giữ ảnh đẹp hơn.

**Ngoại lệ về hỗ trợ:** nếu HW-A không qua cổng, ghi SKIPPED_WITH_REASON cho riêng nhánh đó; không điền 0 ms, không gọi software là hardware và không xóa kết quả software hợp lệ. Nếu cả SW-A chưa xác minh được, dừng phần đo với quyết định UNVERIFIED; chuyển hồ sơ cấu hình cho người phụ trách kỹ thuật đồ họa, không tự chứng nhận máy đích.

**Hợp đồng bàn giao đầu-cuối:** người dựng cảnh giao map đã lưu cùng bảng asset/transform và snapshot baseline; người đánh giá giao phiếu cho từng thiết bị–case–camera, tệp ảnh/trace mở được và trạng thái từng ca A01–A22; người duyệt nhận quyết định tách hình ảnh, hiệu năng, thiết bị và phần chưa chạy. Chỉ đề nghị KEEP trong phạm vi có bằng chứng và ngân sách đã thống nhất. Nếu thiếu dữ liệu, bàn giao vẫn hoàn chỉnh về hồ sơ khi nêu rõ UNVERIFIED, phần thiếu, người/vai trò nhận xử lý và điều kiện chạy lại; đó không phải nghiệm thu sản phẩm. Kiểm thử packaged là việc tiếp theo của đội phát hành, chưa được bài này thực hiện.

## 5. Dựng đèn, camera và volume: công thức thao tác hoàn chỉnh

### 5.1. Tạo level sạch

Trong File > New Level chọn Empty Level, lưu bằng Content Browser thành `L_MuseumLumen` trong Maps. Nếu level khởi đầu có sẵn sky, fog, light hoặc volume, không dùng nó làm baseline. Mục tiêu là biết toàn bộ nguồn sáng, không phải xóa actor ngẫu nhiên để ảnh vừa mắt.

Dựng 12 actor theo bảng hình học. Đổi Actor Label trong Outliner đúng tên. Tạo các folder Outliner `Geometry`, `Lights`, `Cameras`, `PostProcess` để dễ kiểm kê. Folder chỉ giúp tổ chức, không thay thế quan hệ sở hữu asset. Không dùng scale âm và không gộp tất cả hình học thành một mesh.

Khi đã nhập xong transform, nhìn phòng từ ngoài bằng Unlit để xác nhận bề dày và mối nối, rồi trả Lit. Dùng camera sau đây để xem bên trong; không xóa trần chỉ vì trần che góc nhìn từ ngoài. Xóa trần sẽ làm đổi bài toán ánh sáng.

### 5.2. Hai Rect Light ổn định

Đặt hai Rect Light bằng Place Actors. Nhập Rotation theo các trường **Pitch, Yaw, Roll** ghi riêng, không diễn giải bộ số đó thành thứ tự X/Y/Z của một công cụ khác.

| Actor label | Location | Pitch | Yaw | Roll | Cấu hình do bài đặt |
| --- | --- | --- | --- | --- | --- |
| RL_Key | -250, -100, 360 | -90 | 0 | 0 | Movable; 4000 lm; Source Width 160; Source Height 100; Attenuation Radius 1500 |
| RL_Fill | 220, 180, 350 | -60 | 180 | 0 | Movable; 2000 lm; Source Width 140; Source Height 100; Attenuation Radius 1200 |

Cả hai: Light Color trắng, Cast Shadows bật, Indirect Lighting Intensity = 1, Specular Scale = 1, không gắn IES, Source Texture, Light Function hoặc animation. Tắt Use Temperature để màu không vô tình bị đổi bởi Kelvin. Các lựa chọn trong bài chỉ là điểm xuất phát cho căn phòng, không là preset phổ quát.

Rect Light phát theo phía local +X; Source Width/Height theo local Y/Z. Do đó RL_Key hướng xuống và RL_Fill vừa hướng xuống vừa hướng về -X. Có thể xác nhận bằng gizmo Local và vùng ảnh hưởng. Xem hướng và đơn vị thuộc tính tại [Rectangular Area Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/rectangular-area-lights-in-unreal-engine?application_version=5.6). Không suy rằng kích thước nguồn sẽ cho bóng giống nhau ở mọi phương pháp bóng đổ.

Không đặt Sky Light, Directional Light, Sky Atmosphere hoặc fog trong baseline. Phòng kín được hai đèn soi là đủ cho mục đích bài. Loại bỏ những biến đó giúp truy nguyên dễ hơn; không có nghĩa sản phẩm thật không được dùng chúng.

Không thay đổi cường độ đèn trong cửa sổ đo. Nếu cần hiệu chỉnh exposure ở bước sau, thực hiện trước khi khóa baseline và ghi một lần. Không bật tắt đèn liên tục để biểu diễn GI: bài yêu cầu ánh sáng ổn định và chờ giữa các thay đổi tĩnh.

### 5.3. Một Post Process Volume làm chủ

Đặt Post Process Volume, label `PP_Museum`. Theo [Post Process Effects](https://dev.epicgames.com/documentation/en-us/unreal-engine/post-process-effects-in-unreal-engine?application_version=5.6), volume có thuộc tính phạm vi, trọng số và ưu tiên. Trong bài:

- Infinite Extent (Unbound) = bật.
- Enabled = bật; Blend Weight = 1; Priority = 10.
- Không đặt volume thứ hai.
- Mỗi override dùng trong thí nghiệm phải tích checkbox của chính thuộc tính; chỉ gõ giá trị mà không bật override có thể chưa áp dụng.
- Camera không được thêm override hậu kỳ; Camera Post Process Blend Weight = 0.
- Không thêm Post Process Material hoặc color grading sáng tạo.

Ở Exposure, bật override Metering Mode = Manual; Apply Physical Camera Exposure = tắt; Exposure Compensation = 0 làm điểm bắt đầu. Chọn Bloom Intensity = 0, Vignette Intensity = 0, Motion Blur Amount = 0 bằng các override tương ứng để ảnh đối chiếu ít biến phụ. Các mục còn lại để mặc định và chụp lại giá trị hiệu lực, đặc biệt Local Exposure, không giả định mặc định của mọi phiên bản giống nhau.

Trong bước hiệu chỉnh duy nhất, xem đủ ba camera. Nếu ảnh cháy nặng hoặc tối đến mức không quan sát được, chỉ điều chỉnh Exposure Compensation đến khi vùng trung tính xem được, ghi chính xác giá trị thành `ExposureBaseline` và giữ nguyên ở mọi case. Không đặt một giá trị “đúng vật lý” giả tạo: đây là phòng học chưa có chuẩn quang trắc. Nếu thay exposure giữa hai cấu hình, phải đo lại cả cặp.

Manual loại bỏ việc exposure tự đổi theo độ sáng cảnh trong cơ chế được mô tả tại [Auto Exposure](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6). Tuy vậy, vẫn phải kiểm tra viewport có dùng Game Settings hay đang override EV100 riêng. Một volume đúng không sửa được việc đang quan sát bằng một exposure override khác.

### 5.4. Ba Camera Actor, không dùng góc nhìn ngẫu hứng

Dùng Camera Actor thông thường, Projection Mode = Perspective, Field Of View = 75 độ, Aspect Ratio = 1.777778, Constrain Aspect Ratio bật nếu thuộc tính có trong bản cài. Đặt Camera Post Process Blend Weight = 0, không tự kích hoạt làm player camera vì hiện vật này chỉ dùng Editor.

| Label | Location | Pitch | Yaw | Roll | Vùng quan sát chủ đạo |
| --- | --- | --- | --- | --- | --- |
| CAM_A_Overview | -500, 0, 170 | -5 | 0 | 0 | Hai bệ, hai loại sàn và tường cuối |
| CAM_B_Color | -100, 300, 170 | -10 | -90 | 0 | Tường màu, cạnh bệ trái, vùng sàn gần tường |
| CAM_C_Alcove | 500, 0, 180 | -8 | 180 | 0 | Mặt sau vách, sàn hai bên và mép hốc |

Không camera nào nằm trong tường. Camera C nhìn về -X nên mặt sau vách nằm phía trước camera. Vách có thể che một phần hiện vật; đó là ý đồ của case hốc, không phải lỗi cần di chuyển camera.

Chọn camera trong Outliner, dùng Pilot Selected Actor và Exact Camera View trong Camera Options. Khi pilot, không bay bằng chuột hoặc phím điều hướng vì thao tác ấy di chuyển chính camera. Sau mỗi lần lấy ảnh, so transform với bảng. Xem [Viewport Toolbar 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-toolbar?application_version=5.6) cho bố cục toolbar đã đổi ở 5.6; không dùng vị trí icon của ảnh chụp bản cũ làm tiêu chuẩn.

Ảnh picture-in-picture khi chỉ chọn camera không phải viewport chính đã cố định. Chụp đúng vùng viewport đang pilot, không chụp một viewport tự do rồi lấy tên camera từ thumbnail. Nếu màn hình không đủ rộng để duy trì tỷ lệ đã chọn, ghi kích thước pixel thật của vùng render, không ghi kích thước toàn màn hình hệ điều hành.

### 5.5. Điểm lưu sạch

Save All; lưu ảnh Outliner, Details của PP_Museum và phiên bản cảnh `MUSEUM_A`. Có 18 actor do bài đặt: 12 mesh, 2 đèn, 3 camera, 1 volume; actor hệ thống được kiểm kê riêng.

## 6. Cấu hình Lumen software nền và xác minh hiệu lực

### 6.1. Cấu hình dự án thực hành

Mở Edit > Project Settings, dùng tìm kiếm tên thuộc tính khi đường dẫn giao diện khác. Ghi giá trị cũ trước mọi thay đổi.

| Nhóm | Giá trị yêu cầu của nhánh SW-A | Điều kiện đọc lại |
| --- | --- | --- |
| Renderer | Forward Shading tắt | Xác nhận sau restart |
| Dynamic Global Illumination Method | Lumen | Đọc cả override volume |
| Reflection Method | Lumen | Không nhầm với GI |
| Generate Mesh Distance Fields | Bật | Chờ hoàn tất dữ liệu |
| Support Hardware Ray Tracing | Để nguyên và ghi giá trị | Không dùng nó một mình suy path |
| Use Hardware Ray Tracing when available | Tắt cho nhánh software này | Xác nhận lại trước đo |
| Desktop RHI và shader model | Windows DirectX 12, SM6; kiểm tra cổng hỗ trợ bản cài | Đọc log phiên thực tế |
| Anti-Aliasing Method | Temporal Super Resolution (TSR) cho baseline | Không đổi giữa hai case |
| Dynamic resolution | Không dùng trong so sánh tách biến | Nếu đang dùng, phải ghi và cố định quy tắc |

Việc tắt lựa chọn hardware ở đây để định nghĩa SW-A rõ ràng, không phải khuyến nghị toàn dự án sản phẩm nên tắt hardware. Không thêm các CVar “tối ưu” tìm thấy trên mạng vào DefaultEngine.ini. Một giá trị không biết nguồn sẽ làm quá trình tái lập mất nền tảng.

Nếu setting yêu cầu restart, lưu asset, đóng Editor bình thường rồi mở lại. Chờ shader compile và tác vụ chuẩn bị hoàn tất. Thấy ảnh Lit xuất hiện chưa đủ để gọi cảnh đã sẵn sàng. Ghi log cảnh báo còn lại; không ẩn cảnh báo để bắt đầu đo sớm.

Ở PP_Museum, chọn override GI Method và Reflection Method là Lumen nếu giao diện bản cài cho phép. Những điều chỉnh chi tiết Lumen ban đầu để mặc định không override. Lưu ảnh Details thể hiện cả ô override lẫn giá trị. Mục đích là tránh camera hoặc volume cũ âm thầm chọn phương pháp khác.

### 6.2. Đọc cấu hình theo ba nguồn

Phiếu có ba cột: dự án yêu cầu; volume/viewport yêu cầu; bằng chứng phiên chạy. Lưu Project Settings, Details và log GPU/RHI, rồi đối chiếu visualization, scalability và screen percentage. Lệnh vừa nhập không phải xác nhận đã áp dụng. Nếu bản cài không có counter cần dùng, ghi NOT AVAILABLE; nếu path còn chưa rõ, ghi `EffectivePath = UNVERIFIED` và dừng bảng so software/hardware.

### 6.3. Xác minh biểu diễn trước khi tối ưu

Tại từng camera, lưu ảnh Lit trước. Sau đó mới chuyển View Mode > Lumen > Lumen Scene, Surface Cache và Reflection View nếu chúng hiện diện trong bản cài. Ghi tên đúng như UI, camera, thiết bị và case trên phiếu; trả Lit sau kiểm tra.

Ở Surface Cache, vùng màu hồng là dấu hiệu thiếu coverage theo Technical Details. Đừng tăng hàng loạt tham số khi chưa biết phần hình học nào có vấn đề. Bài đã chia phòng thành từng mesh để có thể khoanh riêng một tường hoặc vách.

Với nhánh software, kiểm tra Show > Visualize > Mesh Distance Fields và Global Distance Field. Trang [Mesh Distance Fields](https://dev.epicgames.com/documentation/en-us/unreal-engine/mesh-distance-fields-in-unreal-engine?application_version=5.6) giải thích biểu diễn thể tích và vị trí xem. Quan sát xem tường và vách có bề dày hợp lý hay có lỗ lớn so với hình học Lit. Bóng dáng đơn giản hơn trong debug view không tự là lỗi; vấn đề là nó có giải thích artifact đang thấy hay không.

Nếu một view trống hoặc tùy chọn không có, kiểm tra cổng hỗ trợ và cấu hình trước, không “sửa” bằng cách thêm ảnh minh họa của máy khác vào hồ sơ. Tên view và snapshot thực tế phải khớp engine đang dùng.

## 7. Thiết kế thí nghiệm: mỗi case phải có câu hỏi và đường quay về

Không đo cả chục setting tùy hứng. Ma trận dưới đây có một baseline, các nhánh thay đổi tách biệt và một nhánh hardware tùy chọn. Tên case là tên của bài, không phải preset có sẵn của Unreal.

### 7.1. Khóa những biến nền

Đặt tất cả scalability group ở High làm điểm xuất phát cho SW-A, tắt chế độ tự chọn Auto nếu đang bật, rồi ghi từng group. Nếu buộc phải dùng mức khác để máy đủ chạy, đặt tên baseline mới và không gọi nó là SW-A.

Baseline chọn Temporal Super Resolution (TSR) và giữ nguyên. Đặt Screen Percentage mục tiêu 100% trong viewport thực hành để dễ kiểm soát ban đầu, sau đó đọc lại kích thước và tỉ lệ thực tế vì Editor có chính sách viewport riêng. Theo [Scalability Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/scalability-reference-for-unreal-engine?application_version=5.6), resolution scale là một biến chất lượng riêng. Cùng số pixel đầu ra nhưng khác số pixel kết xuất nội bộ vẫn là hai điều kiện khác nhau.

Bật Realtime Viewport trong menu Performance and Scalability; kiểm tra nó không tự tắt trong phiên quan sát/đo.

Không dùng cửa sổ thu nhỏ, background throttling hoặc một camera đang được di chuyển làm điều kiện chính. Ghi VSync, frame cap và trạng thái focus. Nếu giới hạn khung hình làm kết quả chạm trần, bỏ kết luận “hai cấu hình nhanh như nhau”; cần điều kiện đo phù hợp và một lượt chẩn đoán riêng.

### 7.2. Ma trận tối thiểu

| Case | Câu hỏi | Chỉ thay đổi | Giữ nguyên | Kết quả cần thu |
| --- | --- | --- | --- | --- |
| SW-A | Cảnh nền software ra sao? | Không | Toàn bộ MUSEUM_A | Ba ảnh Lit, debug chọn lọc, cấu hình và số đo nền |
| SW-Q | Final Gather Quality có đáp ứng lỗi nhiễu cụ thể không? | Bật override Final Gather Quality, ghi giá trị cũ q và thử 2q nếu UI hợp lệ | Path, camera, đèn, resolution, scalability | Cùng vùng ảnh và chuỗi thời gian |
| SW-R | Mảng bóng có phải phần đánh đổi đáng xem không? | MI_FloorGloss Roughness 0.20 thành 0.60 | Mọi thứ còn lại | Ảnh A/C và thời gian toàn khung/pass tương ứng |
| SW-S | Screen Traces đang che khác biệt nào? | Tạm tắt Screen Traces trong nhánh quan sát hỗ trợ | Góc và cảnh | Chỉ hồ sơ chẩn đoán, không gộp benchmark sản phẩm |
| SW-RES | Chi phí có nhạy với độ phân giải nội bộ không? | Đổi screen percentage mục tiêu 100 thành 75 và xác nhận hiệu lực | Cảnh, path, các group và camera | Kích thước thật, ảnh, thời gian và giới hạn chất lượng |
| HW-A | Nhánh hardware đủ điều kiện có đáng dùng không? | Cấu hình path hardware trong phiên riêng | MUSEUM_A, góc và điều kiện đầu ra | Cổng hỗ trợ, cấu hình hiệu lực và toàn bộ bằng chứng mới |

Đây là đề xuất thí nghiệm, không là dự báo case nào nhanh hơn bao nhiêu. Với SW-Q, nếu q không hiển thị, bằng 0 hoặc UI không cho 2q, không ép nhập giá trị đoán; ghi giới hạn và chọn một giá trị được UI hỗ trợ rồi công bố. Không nâng nhiều chất lượng một lúc.

Với SW-S, chọn đúng Screen Traces GI hoặc Reflections mà bản cài hiển thị và ghi cái nào đã đổi; nếu khảo sát cả hai thì tách thành SW-S-GI và SW-S-R. Không gọi một ảnh tắt screen traces là ảnh “Lumen chính xác tuyệt đối”. Sau kiểm tra, trả về baseline và xác nhận lại ảnh Lit. Những thay đổi debug không được rò sang chuỗi đo chính.

### 7.3. Nhánh hardware không phải chỉ bật một checkbox

Chỉ làm HW-A khi qua cổng tương thích. Trong bản thực hành, bật Support Hardware Ray Tracing và Use Hardware Ray Tracing when available theo tài liệu bản cài; đáp ứng các phụ thuộc Editor yêu cầu, restart khi cần. Ghi Ray Lighting Mode hiện tại; giữ Surface Cache cho lượt so path nền nếu bản cài hỗ trợ, không đồng thời bật Hit Lighting để rồi quy mọi khác biệt cho hardware.

Lưu một snapshot cấu hình trước và sau, ghi toàn bộ khác biệt bắt buộc. Nếu bật một phụ thuộc làm thay đổi thêm thành phần engine, mô tả đó là phép so **cấu hình path**, không phải một biến thuần trong phòng thí nghiệm. Không sửa biến console để cố ép path lên phần cứng chưa hỗ trợ.

Nếu muốn khảo sát Hit Lighting for Reflections, tạo case HW-H riêng sau HW-A và nêu rõ đó là lựa chọn chiếu sáng phản xạ khác. Không bắt buộc HW-H để hoàn thành bài. Tài liệu cấu hình và setting liên quan có tại [Lumen Technical Details: Hardware Ray Tracing](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine?application_version=5.6); cần kiểm tra đúng bản cài trước khi dùng.

### 7.4. Khôi phục là một bước của thí nghiệm

So snapshot, ảnh Details và transform; baseline đầu/cuối lệch thì chưa so hiệu năng.

Sau SW-R trả roughness về 0.20; sau SW-Q bỏ override chất lượng vừa thêm hoặc trả đúng trạng thái trước thử; sau SW-S bật lại đúng screen traces ban đầu; sau SW-RES trả chính sách resolution về baseline. Sau hardware, chỉ trở về SW-A nếu đã khôi phục setting và restart cần thiết.

## 8. Thu bằng chứng: tách lượt nhìn, lượt chẩn đoán và lượt đo

### 8.1. Ba loại lượt không trộn chung

**Lượt hình ảnh** dùng Lit, không có gizmo, selection outline hoặc overlay che vùng cần đánh giá. Chụp đúng pixel output và ghi điều kiện. Có thể lưu thêm một ảnh UI để chứng minh camera/setting, nhưng ảnh UI không thay ảnh chất lượng.

**Lượt chẩn đoán** bật debug view hoặc profiler chi tiết để tìm nguyên nhân. Mỗi ảnh phải ghi mode. Thời gian thu được khi debug bật không đưa vào bảng so hiệu năng sản phẩm.

**Lượt đo chính** trở về Lit, cùng các overlay/công cụ thu đã thống nhất. Nếu bật công cụ làm tăng overhead, ghi rõ. Không vừa mở thêm Material Editor vừa chọn mesh vừa đo, rồi xem dao động đó là thuộc tính riêng của Lumen.

### 8.2. Quy trình một run có thể lặp

1. Đọc lại CaseID, SceneRevision và DeviceID; bảo đảm không có chỉnh sửa chưa ghi.
2. Áp cấu hình case, lưu snapshot và restart nếu thay đổi yêu cầu.
3. Chờ compile, build dữ liệu và tác vụ nền hoàn tất; ghi cảnh báo tồn tại.
4. Chọn camera A bằng pilot/exact view, xác minh transform, exposure và viewport size.
5. Để cảnh đứng yên tối thiểu 20 giây làm quy ước warm-up ban đầu của bài. Đây không phải thời gian hội tụ bảo đảm của Lumen. Nếu ảnh hoặc thời gian vẫn trôi, kéo dài, ghi lý do và dùng cùng quy tắc cho cặp so sánh.
6. Chụp ảnh chất lượng sau khi ổn định; không đo tại thời điểm lấy high-resolution screenshot.
7. Thu cửa sổ thời gian 30 giây theo công cụ đã chọn; nếu công cụ chỉ chụp một khung, gắn nhãn single-frame, không gọi đó là thống kê 30 giây.
8. Dừng thu, ghi tên tệp và điều kiện; lặp cho B và C.
9. Thực hiện tối thiểu ba run độc lập cho case cần quyết định; xen kẽ A/B cấu hình và kết thúc bằng baseline kiểm tra.
10. Khôi phục trạng thái, so baseline đầu/cuối và ghi hiệu lực của cả chuỗi.

Thời lượng và số lần lặp này là quy ước học tập. Nếu sản phẩm cần chứng minh độ ổn định lâu hơn, đội dự án phải tăng phạm vi. Không biến ba run ngắn thành chứng nhận cho mọi tuyến tham quan.

### 8.3. Công cụ tối thiểu và giới hạn đọc số

Dùng `stat unit` để định hướng CPU/GPU/frame, `stat gpu` để xem nhóm GPU nếu hỗ trợ, `ProfileGPU` cho ảnh phân rã một khung ở lượt chẩn đoán. Lệnh và mục đích tổng quát được ghi trong [Stat Commands](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6). Mỗi máy phải kiểm tra công cụ thực sự trả dữ liệu; không lấy ô không có dữ liệu làm 0 ms.

Lumen Performance Guide mô tả các nhóm như Lumen Scene Lighting, Lumen Screen Probe Gather và Lumen Reflections cùng lưu ý profiling. Xem [Lumen Performance Guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine?application_version=5.6). Tên cây profiler có thể khác theo bản engine. Ghi đúng node thực tế, phạm vi bao hàm và đơn vị. Không tự thêm các node con với node cha, và không cộng thời gian chạy chồng lấp thành toàn khung.

Nếu nền tảng dùng async compute, phép đọc pass có giới hạn riêng. Mọi thử nghiệm tắt async để chẩn đoán phải được gắn nhãn cấu hình chẩn đoán, không thay thế kết quả của cấu hình phát hành mặc định. Khi chưa hiểu phương pháp đo, giữ số đo ở trạng thái chưa diễn giải.

Có thể dùng Unreal Insights qua widget Trace/Insights ở thanh trạng thái để lưu phiên và xem timing; đường thao tác cụ thể phụ thuộc bản cài. Theo [Unreal Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-in-unreal-engine?application_version=5.6), dữ liệu trace có tệp riêng để phân tích. Nếu chưa thiết lập thu GPU thành công, chỉ báo dữ liệu CPU/khung mà công cụ thực có, không suy GPU từ tên trace.

### 8.4. Bộ nhớ và khởi động nguội

VRAM vật lý không phải dung lượng Lumen đang dùng. Mỗi counter phải có tên, đơn vị và phạm vi; không lấy tổng RAM hệ điều hành để suy bộ nhớ tính năng. Tách cold-start khỏi steady-state: giữ bằng chứng spike, không xóa nó. Chưa đo cold-start thì ghi NOT MEASURED, không nói “không có hitch”.

## 9. Phân tích và quyết định không vượt quá dữ liệu

### 9.1. Phiếu run và tên bằng chứng

Mỗi tổ hợp thiết bị, case, camera, run có một dòng riêng. Không gom ba camera thành “phòng này nhanh” vì vùng ảnh khác nhau có thể có chi phí khác nhau.

```text
RunID: D01_SW-A_CAM-A_R01
SceneRevision: MUSEUM_A
EngineVersionFull: UNKNOWN
DeviceID: D01, hardware fields still required
CaseID: SW-A
Camera: CAM_A_Overview
OutputPixels: NOT MEASURED
InternalRenderPixels: NOT MEASURED
ScreenPercentageEffective: UNKNOWN
ScalabilitySnapshot: NOT RUN
ExposureBaseline: UNKNOWN
WarmupSecondsActual: NOT RUN
CaptureDurationSecondsActual: NOT RUN
ToolAndVersion: UNKNOWN
FrameTimeMedianMs: NOT MEASURED
FrameTimeP95Ms: NOT MEASURED
GPUFrameMedianMs: NOT MEASURED
LumenPassScopeAndStatistic: NOT MEASURED
MemoryCounterNameAndUnit: UNKNOWN
MemoryValue: NOT MEASURED
QualityEvidence: NOT RUN
Validity: UNVERIFIED
Decision: PENDING
```

Tên ảnh có thể là `D01_SW-A_CAM-A_R01_Lit.png`; ảnh debug thêm hậu tố đúng mode. Tên chỉ là quy ước lưu bằng chứng, không phải script đã sinh tệp. Ghi đường dẫn thật sau khi thu và kiểm tra mở được.

Nếu có dữ liệu chuỗi, tính median và P95 bằng một phương pháp được công bố. Ví dụ dùng nearest-rank: sắp xếp n mẫu tăng dần, lấy mẫu vị trí ceil(0,95n), đánh số từ 1. Không tính P95 của 30 giây từ ba ảnh số trên màn hình. Nếu chỉ có ba lần snapshot, báo ba giá trị single-frame và phạm vi, không gọi là P95 hay 1% low.

### 9.2. So sánh đúng cặp

Tạo một bảng cho từng camera:

| Thiết bị, camera | Baseline | Biến thể | Điều kiện khớp? | Chất lượng | Chi phí | Quyết định |
| --- | --- | --- | --- | --- | --- | --- |
| D01, A | SW-A | SW-Q | NOT RUN | NOT RUN | NOT MEASURED | PENDING |
| D01, C | SW-A | SW-R | NOT RUN | NOT RUN | NOT MEASURED | PENDING |
| D01, A | SW-A | HW-A | Support gate pending | NOT RUN | NOT MEASURED | PENDING |

Delta thời gian được định nghĩa là `T_biến_thể - T_nền`; số âm là giảm thời gian trong phạm vi đo đó, không tự là cải thiện toàn sản phẩm. Nếu delta nhỏ hơn dao động giữa các run, kết luận “chưa tách được khác biệt”, không xếp hạng cấu hình.

Không lấy FPS trung bình để tính ngược ra frame time trung bình rồi so như hai thống kê tương đương. Không cộng CPU Game, Draw và GPU vì chúng có thể là các phần của pipeline hoạt động chồng lấp. Nếu GPU giảm mà frame không giảm, kiểm tra giới hạn CPU, đồng bộ hoặc cap trước khi nói phép tối ưu thất bại.

### 9.3. Mẫu quyết định bàn giao

Quyết định cuối phải thuộc một trong các trạng thái:

- **KEEP:** Đạt tiêu chí ảnh, đủ bằng chứng và nằm trong ngân sách trên thiết bị được nêu.
- **REVISE:** Có vấn đề rõ; ghi một giả thuyết và phép thử tiếp theo.
- **UNVERIFIED:** Thiếu path, số đo, support gate hoặc độ lặp; chưa chấp nhận sản phẩm.
- **OUT OF SCOPE:** Nền tảng hoặc yêu cầu không thuộc bài, cần một kế hoạch khác.

Một quyết định có thể là KEEP về hình ảnh nhưng UNVERIFIED về hiệu năng. Không ép cả hai thành một PASS duy nhất. Hồ sơ Editor cũng không chứng nhận bản packaged: đội phát hành phải chạy lại với build, cấu hình và thiết bị đích thực.

## 10. Bộ nghiệm thu độc lập cho hiện vật

Các dòng dưới đây là ca kiểm thử phải thực hiện, **không phải kết quả đã chạy**. Đầu tiên ghi NOT RUN ở mọi dòng. Với ca tùy chọn hardware, ghi SKIPPED_WITH_REASON nếu không đủ điều kiện; không chấm PASS.

| Mã | Thao tác/đối chiếu | Kỳ vọng và bằng chứng cần có |
| --- | --- | --- |
| A01 | Mở lại dự án và map đã lưu | Đúng phiên bản, không thiếu asset; ảnh About và log mở |
| A02 | Kiểm kê hình học theo bảng | 12 actor đúng vai trò, không có scale âm hoặc tường một mặt |
| A03 | So mặt trong và mặt tiếp xúc | Tường/sàn/trần khớp tọa độ; không có khe do nhập sai |
| A04 | Kiểm tra vật liệu gốc | Opaque, Default Lit; ba parameter nối đúng input |
| A05 | So hai nửa sàn | Cùng BaseTint, khác Roughness theo baseline |
| A06 | Chọn hai đèn | Đúng Movable, đơn vị lm, transform, không animation |
| A07 | Kiểm tra nguồn sáng ngoài ý định | Không có sky/đèn template góp sáng âm thầm |
| A08 | Kiểm tra volume và camera | Một PP chủ quản, camera blend weight 0; ảnh Details |
| A09 | Kiểm tra exposure viewport | Không có EV override khác baseline; ba góc vẫn khóa exposure |
| A10 | Pilot từng camera rồi dừng | Transform và FOV không trôi; ảnh Lit cùng khung |
| A11 | Đọc cấu hình sau restart | RHI, shader và path có bằng chứng hoặc ghi UNVERIFIED |
| A12 | Quan sát Lumen views | Ảnh đúng mode và đúng camera, không dùng ảnh máy khác |
| A13 | Quan sát distance field nhánh SW | Có hồ sơ so biểu diễn với hình học, ghi vấn đề nếu có |
| A14 | Chạy SW-Q độc lập | Chỉ đổi quality đã khai báo; nêu ảnh có cải thiện hay không |
| A15 | Chạy SW-R và hoàn tác | Roughness đổi/khôi phục đúng; không sửa đèn để bù |
| A16 | Chạy SW-S chẩn đoán | Tách GI/Reflections khi cần; trả screen traces về baseline |
| A17 | Chạy SW-RES | Ghi độ phân giải nội bộ hiệu lực, không chỉ số yêu cầu |
| A18 | Thực hiện chuỗi run lặp | Đủ cửa sổ thu hoặc báo giới hạn snapshot; tệp mở được |
| A19 | Kiểm tra baseline cuối | Cảnh, exposure, setting và ảnh không drift ngoài dự kiến |
| A20 | Xét HW-A tùy chọn | Có cổng hỗ trợ và phiên riêng; nếu bỏ qua ghi lý do |
| A21 | Duyệt chất lượng từng góc | Mối tiếp xúc, vùng hốc và sàn bóng được chấm riêng |
| A22 | Duyệt quyết định theo máy | Không suy từ Editor sang packaged hoặc máy chưa đo |

Nghiệm thu không yêu cầu mọi biến thể thắng baseline. Một thí nghiệm bác bỏ giả thuyết vẫn đạt mục tiêu học nếu dữ liệu hợp lệ và quyết định trung thực. Ngược lại, một ảnh rất đẹp nhưng không biết camera hoặc exposure không vượt được cổng tái lập.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần xét | Hậu quả nếu bỏ qua | Cách kiểm tra/sửa trong phạm vi bài |
| --- | --- | --- | --- |
| Chọn Lumen nhưng không có dữ liệu mong đợi | Path, RHI hoặc scalability chưa hiệu lực | Đo một cấu hình khác tên | Đọc lại phiên sau restart; chặn đo nếu chưa rõ |
| Góc A sáng hơn sau khi đổi quality | Exposure viewport hoặc camera đổi | Gán nhầm cải thiện cho GI | So volume, camera blend và EV override |
| Tường hở sáng | Khe hình học, bề dày hoặc biểu diễn thiếu | Tăng quality không đúng bệnh | So tọa độ trước, sau đó debug representation |
| Có mảng hồng Surface Cache | Coverage cần xem lại | Bỏ sót vùng phản xạ lỗi | Xác định actor, giữ ảnh, thử chỉnh riêng thay vì nâng toàn dự án |
| Sàn bóng thay đổi khi camera trôi | Góc nhìn khác, screen-space contribution | So ảnh không cùng điều kiện | Trả transform đúng bảng và chờ ổn định |
| Shader compile đang chạy khi đo | Bắt đầu quá sớm | Nhầm tác vụ chuẩn bị thành steady-state | Đánh dấu run không hợp lệ và chạy lại |
| FPS bằng nhau ở hai case | Frame cap, VSync hoặc bottleneck khác | Kết luận chi phí bằng nhau | Ghi frame/GPU/CPU và giới hạn đo, không chỉ FPS |
| Tổng các pass lớn hơn GPU frame | Node lồng nhau hoặc chạy chồng lấp | Báo chi phí sai | Ghi hierarchy và scope; không cộng cơ học |
| Đổi High/Epic rồi gọi là chỉ đổi Lumen | Nhiều group cùng thay | Không biết phần nào tạo delta | Chụp từng group; đặt tên phép so toàn cấu hình |
| Nhập 75% nhưng ảnh không đổi kích thước nội bộ | Chính sách viewport override | Kết luận sai về độ nhạy resolution | Đọc phần Screen Percentage summary và bằng chứng thực tế |
| Đèn không chiếu vào phòng | Rotation hoặc phía phát sai | Tăng cường độ vô ích | Xem local +X và nhập lại Pitch/Yaw/Roll |
| Chuyển hardware nhưng ảnh y hệt | Có thể fallback hoặc cảnh ít nhạy | Khẳng định sai path đang dùng | Kiểm tra cổng và bằng chứng; không dùng ảnh giống nhau làm xác nhận |
| Run cuối nhanh chậm khác đầu | Nhiệt, nguồn điện, tác vụ nền hoặc drift | Xếp hạng không lặp được | Ghi điều kiện, xen kẽ case và chạy baseline cuối |
| “Tối ưu” bằng làm ảnh mất chi tiết | Đánh đổi vượt tiêu chí hình ảnh | Đạt ms nhưng hỏng sản phẩm | Chấm lại ảnh từng camera trước khi KEEP |
| Ảnh debug bị gửi như ảnh sản phẩm | Quên trả Lit hoặc overlay | Người duyệt hiểu nhầm chất lượng | Tách lượt và đặt hậu tố mode trong tên tệp |
| Xóa trần để nhìn phòng dễ hơn | Thao tác dựng làm đổi cảnh | Mất tính tái lập ánh sáng | Dùng camera trong phòng, giữ cấu trúc kín của baseline |

Đừng sửa ba nguyên nhân một lúc. Mỗi lần sửa phải có hiện tượng, giả thuyết, biến thay đổi, phép quan sát và điều kiện quay về. Nếu không tái hiện được lỗi, lưu trạng thái “chưa tái hiện”, không ghi “đã sửa” chỉ vì lần sau nhìn bình thường.

## Bài thực hành

Làm bài tập từ bản sao baseline sạch, không cộng dồn các case. Nộp lý giải trước khi mở phần tự đối chiếu.

**Bài 1. Điều tra tương thích.** Bạn có một laptop mở được Editor nhưng chưa biết RHI và GPU. Viết năm bằng chứng tối thiểu cần có trước SW-A; quyết định có được chạy HW-A chỉ vì tên sản phẩm có chữ “gaming” hay không.

**Bài 2. Thiết kế phép so quality.** Tại camera C thấy vùng gián tiếp chưa ổn định. Đề xuất một phép so SW-A/SW-Q có trạng thái khôi phục; chỉ rõ phải khóa gì và điều kiện nào làm kết quả không hợp lệ.

**Bài 3. Đọc bảng số giả định.** Đây là **dữ liệu số học giả định, không đo từ Unreal**: GPU frame median của hai case là 12,0 và 10,8 ms; frame median cùng là 20,0 ms. Tính delta GPU; giải thích vì sao chưa thể hứa sản phẩm tăng FPS tương ứng.

**Bài 4. Phân biệt ảnh và path.** Hai ảnh software/hardware trông giống nhau. Một đồng nghiệp muốn dùng ảnh làm bằng chứng path hardware đã bật. Viết câu trả lời kèm kế hoạch thu lại bằng chứng mà không thay đổi cảnh.

**Bài 5. Bàn giao chưa đủ dữ liệu.** Đã có ảnh ba camera và một snapshot ProfileGPU nhưng chưa có chuỗi đo hay máy đích. Lập quyết định tách chất lượng, hiệu năng, phạm vi thiết bị và bước tiếp theo; không bịa số.

<details>
<summary>Tự đối chiếu bài tập và lý giải</summary>

**Bài 1:** Cần phiên bản engine đầy đủ, OS build, GPU/driver, RHI/shader thực tế, setting renderer/path cùng bằng chứng dữ liệu liên quan. Có thể tổ chức thành năm nhóm, nhưng không bỏ qua điều kiện quan trọng để đủ số dòng. “Gaming” là nhãn tiếp thị, không chứng minh feature support. HW-A ở trạng thái chưa xác minh; SW-A cũng chỉ chạy sau cổng của chính nó.

**Bài 2:** Xác định vùng nhận sáng ở camera C, lưu baseline và q hiệu lực, chỉ bật override Final Gather Quality ở giá trị thử được UI chấp nhận. Khóa đèn, exposure, camera, resolution, group và path. Chờ cùng quy tắc, thu lại ảnh và thời gian; trả override về trạng thái ban đầu. Camera trôi, compile chưa xong hoặc exposure đổi làm cặp không hợp lệ. Nếu hiện tượng là hở hình học, cần kiểm tra hình học trước thay quality.

**Bài 3:** Delta GPU = 10,8 - 12,0 = -1,2 ms, tức giảm 10% trong số GPU median giả định. Frame median chưa giảm. Có thể đang bị giới hạn bởi CPU, đồng bộ hoặc cap; cần dữ liệu để phân biệt. Không cộng trừ số GPU vào frame rồi tính FPS mới, và không gọi số này là benchmark của phòng.

**Bài 4:** Ảnh chỉ cho thấy kết quả quan sát ở một cảnh/góc. Giữ nguyên cảnh, lưu setting trước/sau restart, log RHI và các bằng chứng path mà bản cài cung cấp. Nếu chưa đủ bằng chứng thì ghi UNVERIFIED. Không cố làm hardware “trông khác” bằng đổi vật liệu hoặc ánh sáng.

**Bài 5:** Chất lượng có thể được duyệt có điều kiện nếu ảnh đúng tiêu chí và đúng metadata; hiệu năng vẫn UNVERIFIED. Một snapshot là một khung, không đại diện phân bố thời gian. Phạm vi máy đích chưa có. Bước tiếp theo là xác định thiết bị, xác nhận path và thu chuỗi lặp theo cùng điều kiện, không đóng dấu KEEP toàn sản phẩm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bật Lumen GI không tự chứng minh Reflection Method cũng là Lumen?
2. Vì sao một ảnh tối chưa đủ kết luận Lumen bị lỗi?
3. Vì sao không thay roughness và ánh sáng cùng một lúc trong SW-R?
4. Tại sao phải lưu cả output pixels lẫn internal render pixels?
5. Có được gọi ba giá trị ProfileGPU đơn lẻ là P95 của 30 giây không?
6. Một thiết bị không đủ điều kiện hardware có làm mọi kết quả software vô giá trị không?
7. Sau thí nghiệm screen traces cần khôi phục những gì?
8. Tài liệu có bộ chọn 5.6 có thay được phiên bản engine đầy đủ của phiên đo không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Hai phương pháp được cấu hình riêng; phải đọc đúng setting và override.
2. Đèn, hình học, vật liệu, exposure hoặc path có thể là nguyên nhân; cần kiểm tra từng lớp.
3. Hai biến làm mất khả năng quy nguyên nhân cho độ nhám; phải tách case.
4. Cùng đầu ra có thể kết xuất nội bộ khác nhau, làm chất lượng và chi phí khác.
5. Không. Cần chuỗi mẫu và định nghĩa thống kê; snapshot chỉ là snapshot.
6. Không. Software có cổng riêng; chỉ kết luận trong phạm vi đã kiểm chứng.
7. Trả đúng screen traces đã đổi, về Lit, camera/exposure baseline và xác nhận ảnh; không để debug rò sang đo chính.
8. Không. Cần version, build/revision thực; trang tài liệu có thể được chỉnh và không ghim patch.

</details>

## Checklist nghiệm thu

- [ ] Phiên bản engine đầy đủ, OS, GPU, driver, RHI và shader model đã ghi.
- [ ] Không nhầm hỗ trợ Editor với hỗ trợ tính năng hoặc hỗ trợ phát hành.
- [ ] Phòng, mesh kín, material instance, đèn và camera khớp công thức.
- [ ] Có một volume chủ quản; exposure ổn định và không có override ngoài ý định.
- [ ] Software/hardware có cổng riêng, path chưa rõ được ghi UNVERIFIED.
- [ ] Mỗi case có đúng biến thay đổi và trạng thái khôi phục.
- [ ] Kích thước đầu ra, nội bộ, scalability, cap và VSync được ghi.
- [ ] Lượt ảnh, lượt debug và lượt đo không bị trộn.
- [ ] Warm-up và cửa sổ thu thực tế đã ghi, không coi 20 giây là bảo đảm.
- [ ] Số liệu có tên công cụ, phạm vi, đơn vị và tệp bằng chứng mở được.
- [ ] Không cộng node lồng nhau hoặc thời gian chồng lấp.
- [ ] NOT MEASURED không bị đổi thành 0 hoặc PASS.
- [ ] Quyết định nêu riêng hình ảnh, hiệu năng và thiết bị.
- [ ] Baseline cuối đã kiểm tra, không còn thay đổi debug ngoài ý định.
- [ ] Chưa kiểm thử packaged được nêu rõ, không công nhận thay cho đội phát hành.

## Ghi nhớ khi bàn giao

**Kết luận:** Cấu hình Lumen là quyết định có điều kiện, gắn với cảnh tái lập, thiết bị được xác minh, ảnh đã duyệt và phép đo có giới hạn. Khi thiếu một phần, ghi đúng điều còn thiếu có giá trị hơn lời hứa hiệu năng không có bằng chứng.

## Tài liệu tham khảo

Các trang đã được đối chiếu nội dung khi soạn; bộ chọn 5.6 không ghim patch. Xem thêm các nguồn chuyên mục đã liên kết tại từng phần của bài:

- [Lumen: cấu hình](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine?application_version=5.6): tra cách chọn GI/Reflections độc lập, phụ thuộc distance field và các thuộc tính Project Settings/volume.
- [Lumen: kỹ thuật và giới hạn](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine?application_version=5.6): tra Surface Cache, screen traces, nhánh software/hardware và cách quan sát biểu diễn cảnh.
- [Lumen: hiệu năng](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine?application_version=5.6): tra phạm vi scalability, phụ thuộc độ phân giải và lưu ý đọc chi phí các pass; mục tiêu của Epic không thay phép đo máy đích.
- [Yêu cầu phần cứng/phần mềm](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine?application_version=5.6): đối chiếu yêu cầu tính năng kết xuất với OS/RHI/shader và phần cứng, tách khỏi cấu hình chỉ đủ mở Editor.
- [Unreal Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-in-unreal-engine?application_version=5.6): tra cách mở công cụ từ Editor, phiên trace và tệp dữ liệu phục vụ kiểm tra lại; chỉ báo kênh thực sự thu được.
