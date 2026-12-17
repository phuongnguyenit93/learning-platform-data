# Đọc Material Graph và phân biệt tham số bề mặt trong mô hình PBR

> **Trọng tâm:** Dựng bàn mẫu bảo tàng ảo, lần dữ liệu từ node đến đầu vào Material, kiểm riêng graph, instance và ảnh.
>
> **Nguyên tắc cốt lõi:** Đọc kiểu tín hiệu, phép đổi, pin cuối và điều kiện chiếu sáng trước khi đánh giá hình. Thumbnail đẹp không chứng minh mọi lớp đều đúng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Material, Material Instance, Material Graph và Physical Material theo vai trò, không theo tên asset.
- Đọc từ đầu vào bề mặt ngược về nguồn, xác định scalar, vector, UV và chỗ dữ liệu bị đổi miền.
- Giải thích vai trò khác nhau của Base Color, Metallic, Roughness và Specular trong phạm vi vật liệu Surface / Opaque / Default Lit.
- Phân biệt thay đổi phản ứng ánh sáng với thay đổi hình học, độ trong suốt hoặc quy tắc collision.
- Dựng một parent Material cùng bộ instance kim loại, gốm và nghiên cứu gỗ cách điệu từ bảng dữ liệu rõ ràng.
- Kiểm ảnh theo cặp chỉ đổi một yếu tố, giữ ánh sáng, camera, renderer và exposure làm điều kiện so sánh.
- Bàn giao graph, dữ liệu, ca kiểm và Unknowns mà không tuyên bố đã đo hay chạy khi chưa thực hiện.

Bài thuộc chương **Vật liệu** của module Unreal Engine với Blueprint và C++. Artifact chính dùng Material Editor và level tĩnh; không cần viết C++ hoặc Blueprint runtime để học cách đọc graph. Các tên M_, MI_ và mã ca bên dưới là quy ước của bài, không phải asset có sẵn trong project.

**Giới hạn xác nhận:** đây là đặc tả chưa được dựng, compile, render hoặc đo hiệu năng trong engine. Observed khởi tạo **NOT RUN**; chi phí **NOT MEASURED**. Số màu/roughness là thiết kế, không phải phép đo vật liệu thật. Tài liệu đối chiếu UE 5.6; ghi engine/renderer thực trước khi dùng.

## 1. Bắt đầu từ câu hỏi, không bắt đầu từ màu thumbnail

Một người phụ trách bảo tàng ảo muốn ba mẫu: một tấm kim loại có màu ấm, một viên gốm bóng vừa và một bảng gỗ cách điệu. Người dựng tạo ba Material trông hợp ý trong preview, nhưng khi đặt dưới đèn triển lãm thì kim loại đen, gốm giống nhựa và bảng gỗ bị nhìn thành lớp sơn. Lỗi không nhất thiết nằm ở một con số duy nhất. Có thể graph nối nhầm pin, instance không override đúng parameter, preview khác ánh sáng, hoặc tiêu chí “giống gỗ” vốn chưa được định nghĩa.

Ta dùng một parent ngắn, nhóm đối chứng dễ tính và nhóm ứng dụng có nhãn. Người rà phải chỉ được nguồn Base Color, biến thiên roughness, metallic, normal/hình học và ảnh đúng ca.

Có ba câu hỏi riêng:

| Câu hỏi | Bằng chứng phù hợp | Điều chưa được suy ra |
|---|---|---|
| Graph yêu cầu giá trị nào tại một UV? | Đường dây, tham số và phép tính theo dữ kiện | Pixel cuối có đúng RGB ấy không |
| Instance đang dùng bộ giá trị nào? | Parent, override, giá trị hiệu lực và slot gán | Renderer đã vẽ đúng tại góc đang nhìn không |
| Người xem quan sát được gì? | Ảnh đúng view, ánh sáng và ca; ghi nhận có giới hạn | Đây là số đo vật liệu thật hoặc bằng chứng hiệu năng |

Ảnh không xác định duy nhất parameter; graph đúng chưa chứng minh render đúng. Mọi kết luận chỉ áp dụng cho fixture và môi trường đã ghi.

PBR không bảo đảm chân thực: dữ liệu hoặc ánh sáng vẫn có thể sai. Bề mặt cách điệu trong bài chỉ cần quan hệ tham số rõ và nhất quán.

## 2. Từ node đến bề mặt: đọc đúng kiểu và đúng ranh giới

### 2.1. Material Graph không phải đồ thị lệnh Blueprint

Graph của bài tính giá trị cho bề mặt. Một dây nối không mang nghĩa “làm việc A trước rồi mới làm B” giống dây thực thi trong Blueprint. Tổ chức trái–phải và comment là cách trình bày cho người đọc; phụ thuộc dữ liệu được quyết định bởi pin thực nối.

Đọc từ Main Material Node ngược về phép toán rồi nguồn; ghi số kênh và ý nghĩa. Màu node không quyết định thuộc tính, pin tiêu thụ mới quyết định.

Theo [Material Expressions Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-expressions-reference?application_version=5.6), expression có đầu vào/đầu ra, còn parameter được nhận diện bằng tên. Hai parameter cùng loại và cùng tên trong một Material được xem là cùng parameter. Vì vậy bảng tên trong artifact là schema, không chỉ là lời chú thích.

Mỗi đường đọc cần nguồn, kiểu, phép đổi, consumer: “R_A → Clamp 0.04..0.96 → Lerp → Roughness”. Reroute không đổi công thức nhưng phải kiểm mọi nhánh.

### 2.2. Scalar, vector và UV

Scalar là một số. Vector màu trong artifact có ba kênh RGB được dùng, còn alpha của Vector Parameter không tham gia. UV là hai tọa độ trên mesh, không phải màu hay vị trí world. Hình cầu và mặt phẳng có thể cùng nhận một Material nhưng đi qua những vùng UV khác nhau, nên pattern không có hình dạng giống hệt trên ảnh.

[Constant Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/constant-material-expressions-in-unreal-engine?application_version=5.6) phân biệt Constant, Constant2Vector, Constant3Vector và Constant4Vector. Trong bài, dùng scalar cho hệ số, RGB cho màu và một Constant3Vector riêng cho normal phẳng. Không dùng cùng một vector để vừa mang màu vừa mang hướng chỉ vì chúng đều có ba số.

Bảng đọc của artifact:

| Tín hiệu | Kiểu cần đọc | Miền trong fixture | Ý nghĩa |
|---|---|---|---|
| UV0 | Float2 | Chủ yếu 0..1 trên tile kiểm | Tọa độ bề mặt |
| U01 | Scalar | 0..1 | Thành phần U sau giới hạn |
| PatternAmount01 | Scalar | 0..1 | Mức đưa gradient vào hai nhánh |
| BlendAlpha | Scalar | 0..1 | Trọng số nội suy, không phải opacity |
| ColorA / ColorB | RGB | Mỗi kênh 0..1 | Hai đầu màu được quy định trong không gian tuyến tính |
| RoughA / RoughB | Scalar | 0.04..0.96 | Hai đầu roughness của fixture |
| Metal01 / Spec01 | Scalar | 0..1 | Giá trị tới hai pin riêng |
| FlatNormalTS | Float3 | (0,0,1) | Hướng normal tangent-space phẳng |

Miền 0.04..0.96 của roughness là **ràng buộc dạy học do bài chọn**, tránh dùng các cực trị khi học quan sát. Nó không phải miền duy nhất engine cho phép. Slider trên instance giúp nhập thuận tiện; graph vẫn có Clamp để công thức có miền xác định khi dữ liệu vượt ý định.

### 2.3. Material hiển thị khác Physical Material

Material trong bài tạo diện mạo. Physical Material phục vụ thuộc tính vật lý và các hệ liên quan; đổi roughness của shader không làm khối đồ chơi trượt ít đi. Tên hai khái niệm gần nhau không tạo liên kết tự động giữa ánh sáng và ma sát.

[Material Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-properties?application_version=5.6) mô tả Material Domain, Blend Mode, Shading Model cùng Physical Material. Bộ mẫu dùng Surface / Opaque / Default Lit, không mô phỏng va chạm và không gán Physical Material đặc biệt. Nếu cần dạy ma sát, đó là artifact và bằng chứng khác.

Giới hạn này làm ca kiểm đơn giản: mọi hình học đứng yên; collision không phải đầu ra; người rà không phải diễn giải hành vi solver. “Bảng gỗ” trong bài chỉ là tên mẫu thị giác cách điệu, không có khối lượng, độ cứng hoặc thuộc tính của gỗ ngoài đời.

## 3. Các tham số PBR không phải năm cách gọi “độ bóng”

Phần này chỉ dùng mô hình thông thường của fixture, không trộn với Clear Coat, Subsurface, truyền sáng, anisotropy hoặc Substrate. Khi gặp Material có cấu trúc khác, phải đọc tài liệu và xác lập contract mới; không ép mọi graph vào bảng này.

### 3.1. Base Color, Metallic, Roughness và Specular

Theo [Physically Based Materials, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine?application_version=5.6), Base Color, Metallic, Roughness và Specular là các đầu vào chính của workflow PBR. Base Color mang màu; Roughness thay độ tập trung của phản xạ; Metallic phân biệt đáp ứng kim loại/phi kim. Với bề mặt thuần, Metallic thường chọn 0 hoặc 1. Specular mặc định 0.5 tương ứng khoảng 4% phản xạ ở góc vuông của nhiều phi kim; không phải nút thay roughness.

Phân biệt này đủ để đặt câu hỏi đúng cho ca sau: RL và RH chỉ khác roughness so với B; MN minh họa kim loại nhưng đổi cả màu; MW là ứng dụng kim loại màu ấm. Ta **không** hứa một mức sáng pixel hoặc hình highlight chính xác từ vài số ấy, vì còn hình học, góc và môi trường.

Gốm bóng vẫn là phi kim trong mẫu này. Vật thể kim loại có lớp sơn cũng phải mô tả lớp đang nhìn, không đặt Metallic theo tên vật thể. Bài không dựng lớp phủ ấy.

Mẫu gỗ không được cấp roughness bằng 1 chỉ vì từ “gỗ” gợi cảm giác mờ. Bảng thiết kế quy định hai đầu roughness và một gradient để người học kiểm công thức; muốn gọi nó là loại gỗ cụ thể cần dữ liệu và thiết kế khác. Không sao chép thông số của mẫu trang trí thành bảng vật lý thực nghiệm.

### 3.2. Normal, Emissive và AO: những thứ bài cố ý giữ cố định

[Material Inputs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine?application_version=5.6) giải thích các pin và điều kiện chúng được bật. Normal làm đổi hướng dùng trong shading, không tự thêm hình học; Emissive là tín hiệu phát sáng trong phép tô; AO phục vụ biểu diễn che khuất nhỏ theo các giới hạn của đường render. Vì ảnh hưởng của AO phụ thuộc cách render, bài khóa AO=1 và không dùng nó làm nút làm tối.

Khóa Normal=(0,0,1) ở tangent space, Emissive=(0,0,0), không WPO. Alpha màu không nối Opacity. Nhờ vậy ca chuẩn không lẫn thay normal/hình học.

Không nối màu xanh RGB của một normal map như màu thông thường rồi gọi là kiểm normal. Một texture normal có encoding và sampler riêng. Chủ đề này có thể học sau; fixture hiện tại không có Texture Sample và không tải texture ngoài, giúp tập trung vào kiểu dữ liệu và pin.

### 3.3. Input bị mờ là tín hiệu để đọc properties

Main Material Node không bật mọi pin cho mọi cấu hình. Nếu một người dựng đổi Shading Model sang Unlit rồi thắc mắc Roughness không tạo hiệu ứng, trước hết đọc cấu hình, không tăng roughness. Nếu đổi Opaque sang Masked, contract đã khác ngay cả khi vẫn nối các node màu tương tự.

Nếu project không cung cấp pin Surface/Opaque/Default Lit theo đặc tả, ghi ENGINE_OR_MATERIAL_WORKFLOW_MISMATCH và dừng dựng. Không sửa project-wide setting của dự án khác để ép khớp bài.

## 4. Sản phẩm mẫu: Museum PBR Reading Desk

### 4.1. Mục tiêu đầu-cuối và danh mục

Sản phẩm là một map tĩnh có bàn đối chứng, bảy nhóm mẫu và một graph có thể lần dây. Người nhận phải dựng được nguồn → parent → instances → gán component → audit → quan sát cặp → hồ sơ. Chỉ có bảy thumbnail trong Content Browser chưa đạt sản phẩm.

| Asset hoặc hồ sơ | Vai trò |
|---|---|
| M_PBRRead_Master | Parent chứa graph tham số ở mục 5 |
| MI_Baseline | Phi kim xám, giá trị nền |
| MI_RLow / MI_RHigh | Cặp chỉ đổi roughness so với baseline |
| MI_MNeutral / MI_MWarm | Hai ví dụ kim loại, phân biệt dữ liệu và nhãn |
| MI_CeramicStudy | Mẫu gốm cách điệu |
| MI_WoodStudy | Gradient gỗ cách điệu, không texture |
| M_ReadBackdrop | Nền xám cố định, không dùng chung parent để tránh sửa lan |
| SM_ReadTile | Mặt phẳng tự tạo có UV kiểm được |
| Engine BasicShape Sphere | Hình cầu đối chiếu, một material slot được audit |
| L_MuseumPBRRead | Map so mẫu, hạ tầng ánh sáng và hai view |
| PMR-R01 manifest | Bảng nguồn/graph/instance/ánh sáng/camera |
| Case sheets P01–P20 | Expected/Observed và bằng chứng từng ca |

Trong map, dùng bảy nhóm logic: B, RL, RH, MN, MW, C và W. Mỗi nhóm có một tile và một sphere nhận **cùng một MI**. Danh sách là 14 component trưng bày; không tính floor, wall hay chữ nhãn. Người dựng phải kiểm đủ 14 chỗ gán, không suy từ việc kéo MI vào một Actor.

Tạo M_ReadBackdrop riêng với cùng Surface/Opaque/Default Lit: Base Color=(0.18,0.18,0.18), Metallic=0, Roughness=0.8, Specular=0.5, tangent Normal=(0,0,1), Emissive=(0,0,0), AO=1; không WPO. Gán nó cho floor/backdrop, không cho mẫu. Nhãn dùng material chữ độc lập.

Không có Dynamic Material Instance, Construction Script hoặc Tick đổi shader. Mọi ca đổi cấu hình trong Editor trên bản fixture riêng, Apply/Save rồi mới thu bằng chứng mới. Phần “thay đổi” của bài là thao tác học có kiểm soát, không phải code tự sửa project.

### 4.2. Giới hạn hình học và UV

Tạo SM_ReadTile là một quad hai tam giác, kích thước 100×100 cm trong mặt phẳng local XY, tâm (0,0,0), normal +Z. Bốn góc local là (-50,-50,0), (50,-50,0), (50,50,0), (-50,50,0). UV0 tương ứng (0,0), (1,0), (1,1), (0,1). Không unwrap tự động thay oracle này; nếu dùng DCC, ghi phiên bản và kiểm UV sau import.

Tile dùng material slot 0 duy nhất. Không dùng negative scale; Actor/component scale=(1,1,1). Khi đặt đứng, xoay quanh X=90 độ theo quy ước của Unreal; phải kiểm mặt trước quay về camera ở phía -Y. Normal local +Z sau phép xoay này hướng -Y. U chạy theo +X của tile, vì thế gradient có hướng trái–phải rõ trên view chính.

Chọn Sphere Basic Shapes, ghi asset path/bounds/slot/UV thực, scale đều 0.5. Sphere phục vụ mặt cong, không làm oracle U vì UV/seam khác tile.

Hai tam giác tile giúp dễ thấy nếu UV bị mirror hoặc xoay. Không thêm thickness hoặc bevel để “cứu” một vệt shading trước khi kiểm normal và mặt đang nhìn. Nếu backface biến mất, đó là ca kiểm hướng, không tự bật Two Sided để che sai nguồn.

### 4.3. Bố cục map và view cố định

Dùng world cm, mặt sàn Z=0. Bảy nhóm xếp theo X=-540,-360,-180,0,180,360,540; cùng Y=0. Tile tâm ở Z=120; sphere tâm dự kiến ở (X,0,230). Kiểm bounds sphere để không cắt tile hoặc label; nếu kích thước asset thực khác, ghi GeometryRevision rồi điều chỉnh đồng loạt, không riêng một mẫu.

| Thành phần | Transform / cấu hình thiết kế |
|---|---|
| Floor | Tâm (0,0,-10), kích thước 1600×900×20, nền xám |
| Backdrop | Tâm (0,180,200), kích thước 1600×20×500, nền xám |
| Tile B..W | (X,0,120), Rotation X=90/Y=0/Z=0, scale 1 |
| Sphere B..W | (X,0,230), rotation 0, scale 0.5 |
| View V_FRONT | Camera (0,-1050,220), hướng +Y, FOV 70 |
| View V_OBLIQUE | Camera (750,-850,320), nhìn điểm (0,0,160), FOV 70 |
| Key Rect Light | (0,-450,500), nhìn điểm (0,0,150), Movable |
| Fill Rect Light | (-650,-200,300), nhìn điểm (0,0,150), Movable |

Đặt Camera Actor hướng Look At tới đích, ghi rotation thực. V_FRONT dùng yaw 90, pitch 0 nhìn +Y; kiểm khung 16:9 thấy cả tile/sphere. Crop phải có mã riêng.

Key dùng Intensity Units=Lumens nếu phiên bản/loại đèn cung cấp, Intensity=3000, Source Width=250, Source Height=150; Fill=1200 cùng đơn vị, width=150/height=100. Hai đèn trắng, temperature off, không animation. Đây là **điểm khởi đầu của fixture**, không phải thiết lập đảm bảo mọi renderer có ảnh đạt. Nếu quá tối hoặc clip, sửa chung ở LightingRevision mới trước khi thu bộ ảnh baseline.

Loại đèn/sky/time-of-day template ngoài manifest. Key/fill đơn giản có thể thiếu cấu trúc phản xạ cho kim loại; ghi hạn chế, không tăng Base Color ngoài miền để bù.

### 4.4. Vì sao chọn thiết kế này?

- **Một parent, bảy MI:** tách cấu trúc và dữ liệu; sửa parent phải rà mọi mẫu.
- **Tile và sphere:** tile có UV kiểm được, sphere có mặt cong; không đòi pattern giống nhau.
- **Không texture, normal phẳng, không WPO:** loại biến ngoài câu hỏi; vẫn audit mesh nguồn.
- **Nhóm đối chứng riêng:** ứng dụng nhiều tham số không phải thí nghiệm một biến.
- **Hai view cố định:** tránh kết luận từ một góc; mỗi view có mã.
- **Expected khác Observed:** tính đúng công thức chưa thành render PASS.

Nếu không compile được Material hoặc renderer không đáp ứng mô hình đang dùng, bàn giao là đặc tả có blocker/version, không đổi sang shader khác rồi vẫn gắn tên PMR-R01. Nếu texture hoặc tính năng khác được thêm vào, tạo revision và ca mới; không âm thầm thay premise của cặp đối chứng.

```mermaid
flowchart TD
    A[Chốt phiên bản và phạm vi] --> B[Audit tile và UV0]
    B --> C[Chọn Surface Opaque Default Lit]
    C --> D[Khai báo schema parameter]
    D --> E[Nối màu và roughness theo alpha]
    E --> F[Khóa các pin ngoài phạm vi]
    F --> G[Rà graph và Apply]
    G --> H{Có lỗi compile}
    H -->|Có| I[Giữ lỗi và dừng render]
    H -->|Không| J[Tạo bảy instance]
    J --> K[Đọc override và giá trị hiệu lực]
    K --> L[Gán đủ mười bốn component]
    L --> M[Chốt ánh sáng exposure và view]
    M --> N[Thu ca độc lập]
    N --> O[Tách toán học cấu hình ảnh]
    O --> P{Đủ bằng chứng}
    P -->|Có| Q[Kết luận trong fixture]
    P -->|Chưa| R[Giữ NOT RUN hoặc chưa kết luận]
```

### 4.5. Cổng bàn giao từ nguồn tới hồ sơ

Bảng này là thứ tự dựng và rà của **cùng một sản phẩm**, không phải sáu bài test độc lập đã chạy. Sau mỗi cổng, ghi revision và đường dẫn bằng chứng thực tế; không có bằng chứng thì giữ trạng thái chưa chạy của phần đó. Công thức và thông số đầy đủ ở các mục được dẫn, nên người nhận không phải tự đoán một graph khác từ thumbnail.

| Cổng | Đầu vào và thao tác | Đầu ra phải bàn giao / điều kiện đi tiếp |
|---|---|---|
| G1 — Cấu trúc | Audit tile/UV ở mục 4.2; dựng đúng bảng pin mục 5, đọc ngược từ Main Material Node | Graph worksheet kèm properties và nguồn mesh; P01–P06/P09 có trạng thái riêng. Compile lỗi thì giữ log, chưa chuyển sang kết luận ảnh |
| G2 — Dữ liệu | Tạo bảy MI theo mục 6.1, mở lại đọc parent/override/raw; không dùng ảnh làm dữ liệu thay thế | Bảy hàng MI có full path và giá trị hiệu lực; P07/P14 phân biệt giá trị lưu với giá trị đang dùng |
| G3 — Gán và môi trường | Đặt 14 component theo bố cục; đọc từng slot; khóa view/đèn/exposure theo mục 8 | Matrix 14 dòng và manifest cùng revision; P08/P17/P19 xác nhận điều kiện hoặc ghi INVALID_SETUP |
| G4 — Dự đoán | Áp recipe cho W tại Q1–Q3 và các ca ngoài miền mục 7, giữ raw riêng | Worksheet phép tính cho P10–P13, tách AlgebraChecked khỏi GPUValueObserved; thiếu probe không điền số pin từ PNG |
| G5 — Quan sát | Dùng cùng component lần lượt cho B/RL/RH và B/TestMetalOnly; lưu metadata trước mỗi lượt | Case sheets P15–P16 có ảnh thực hoặc NOT RUN; giữ ca âm P18–P19 và dấu vết phục hồi, không lấy một ảnh cả bàn thay các cặp |
| G6 — Chuyển giao | Phục hồi graph/MI/mapping chuẩn, đóng/mở lại fixture rồi kiểm P20 khi có engine | Hồ sơ nối được CaseId → component/slot → MI → graph revision → view/exposure. Người nhận thấy phần đạt, phần chưa chạy và Unknowns, không chỉ một nhãn “xong” |

**Nhánh ngoại lệ có đầu ra rõ:** giả sử G2 hợp lệ nhưng một sphere ở G3 trỏ nhầm MI. Giữ dòng mapping sai và trạng thái FAIL của P18 trên fixture test; chưa thu cặp so chuẩn cho component ấy. Sửa đúng slot về MI trong bảng, đọc lại component rồi thu evidence mới cùng mã revision; không xóa ảnh lỗi hay đánh lại toàn bộ G1 là đã kiểm chỉ vì thumbnail nay đúng. Nếu mất kết nối hoặc chưa có engine ở bước này, bàn giao worksheet cùng blocker và việc cần đọc tiếp, không khai rằng đã sửa asset.

**Điểm kết thúc hữu hạn:** hoàn tất đặc tả có thể được bàn giao để người khác dựng, nhưng không đồng nghĩa đã nghiệm thu ảnh. Chỉ ký phần triển khai khi từng cổng tương ứng có evidence thực và P20 xác nhận lưu/mở lại; thiếu một cổng phải ghi chính xác phạm vi còn thiếu. Cách tách này giữ ba loại kết luận ban đầu — graph, instance, ảnh — không bị trộn thành một PASS duy nhất.

## 5. Dựng parent: một đường dữ liệu có thể viết thành công thức

### 5.1. Properties và schema parameter

Tạo Material M_PBRRead_Master trong thư mục thực hành của fixture. Chọn Main Material Node để đọc Details. Đặt Material Domain=Surface, Blend Mode=Opaque, Shading Model=Default Lit; Two Sided=false, Use Material Attributes=false, Tangent Space Normal=true. Không bật tính năng không cần cho mẫu. Ghi material workflow thực tế vào manifest; không suy các cờ từ việc node trông giống ảnh hướng dẫn.

Tạo đúng bảy parameter sau. Tên phân biệt vai trò; mỗi tên chỉ xuất hiện dưới một ý nghĩa. Group chỉ tổ chức UI, không thay đường dữ liệu.

| Parameter Name | Loại | Giá trị parent | Group | Consumer |
|---|---|---|---|---|
| P_ColorA | Vector Parameter | RGBA=(0.18,0.18,0.18,1) | 01_Color | Nhánh A của màu |
| P_ColorB | Vector Parameter | RGBA=(0.18,0.18,0.18,1) | 01_Color | Nhánh B của màu |
| P_RoughA | Scalar Parameter | 0.5 | 02_Surface | Nhánh A của roughness |
| P_RoughB | Scalar Parameter | 0.5 | 02_Surface | Nhánh B của roughness |
| P_Metallic | Scalar Parameter | 0 | 02_Surface | Metallic |
| P_Specular | Scalar Parameter | 0.5 | 02_Surface | Specular |
| P_PatternAmount | Scalar Parameter | 0 | 03_Pattern | Alpha chung của hai Lerp |

Màu bảng là **kênh tuyến tính**, không phải hex sRGB. Nhập ô Linear Color, đọc lại số lưu; không coi linear 0.18 bằng pixel 46/255 trong ảnh.

P_RoughA/B có Slider Min=0.04, Max=0.96; P_Metallic/P_Specular/P_PatternAmount có slider 0..1. Đây là hỗ trợ nhập. Clamp/Saturate trong graph mới là phần công thức được kiểm. Không gán “giá trị đã bị giới hạn” cho ô raw parameter: dữ liệu raw=1.4 và dữ liệu tới pin=0.96 là hai trường khác nhau.

Chỉ nối RGB của ColorA/B; dùng Mask RGB khi cần. Ghi alpha không dùng. Độ opaque do Blend Mode/graph, không do alpha bỏ trống.

### 5.2. Nhánh tọa độ và alpha

Đặt một TextureCoordinate với Coordinate Index=0, UTiling=1, VTiling=1, không sửa mirror flags so với mặc định đã ghi. Nối output vào ComponentMask chỉ R. Nối R vào Saturate, đặt comment U01. Tạo Saturate khác cho P_PatternAmount. Multiply hai output để có BlendAlpha.

[Coordinates Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinates-material-expressions-in-unreal-engine?application_version=5.6) xác định TextureCoordinate chọn UV channel và tiling. Việc lấy R trong recipe này là chọn U của UV0. Không dùng WorldPosition thay vì tiện tìm thấy node có màu dây giống; khi dời mesh, hai graph có thể phản ứng khác nhau.

Bảng pin để dựng lại:

| Node | Pin đầu vào | Nguồn | Đầu ra / tên đọc |
|---|---|---|---|
| TexCoord0 | Properties | Index0, U/V tiling 1 | Float2 UV0 |
| MaskU | Input | TexCoord0 | R duy nhất |
| SatU | Input | MaskU | U01 |
| SatPattern | Input | P_PatternAmount | Pattern01 |
| MulAlpha | A | SatU | BlendAlpha |
| MulAlpha | B | SatPattern | Cùng output |

Công thức của fixture là U01=clamp(U,0,1), Pattern01=clamp(P_PatternAmount,0,1), Alpha=U01×Pattern01. Với tile đúng UV0, Pattern=0 tạo Alpha=0 ở mọi vị trí. Pattern=1 tạo ramp tuyến tính theo U; Pattern=0.5 đưa Alpha từ 0 tới 0.5, **không** đổi số dải lặp hay opacity.

Không thêm Frac, Time, Sine hoặc texture noise vào parent đầu tiên. Một gradient chậm có thể không giống vân gỗ thật; đó là lựa chọn để phép tính có thể kiểm. Nếu cần lặp, phải xác định period, seam và aliasing trong revision khác. Không làm graph khó đọc chỉ để thumbnail “giống vật liệu” hơn.

### 5.3. Nhánh Base Color

Đặt Saturate sau pin RGB của từng Color parameter để có ColorA01 và ColorB01. Đặt LinearInterpolate, nối A=ColorA01, B=ColorB01, Alpha=BlendAlpha. Nối RGB output của Lerp qua Saturate cuối rồi vào Base Color. Saturate cuối giúp hợp đồng hiển thị miền rõ; với nguồn đã giới hạn và alpha 0..1, nó không cần sửa một giá trị hợp lệ.

Theo [Math Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/math-material-expressions-in-unreal-engine?application_version=5.6), phép nội suy dùng A, B và Alpha; Clamp giới hạn miền, còn Saturate là giới hạn 0..1. Trong artifact, hãy đọc chúng như công thức dữ liệu, không gán thứ tự thời gian cho các dây.

Recipe tương đương dưới đây chỉ là **pseudocode để rà graph**, không phải C++ hay Custom HLSL cần dán:

```text
U01       = clamp(UV0.U, 0, 1)
Pattern01 = clamp(P_PatternAmount, 0, 1)
Alpha     = U01 * Pattern01

ColorA01  = clamp_each_RGB(P_ColorA.RGB, 0, 1)
ColorB01  = clamp_each_RGB(P_ColorB.RGB, 0, 1)
BaseRGB   = clamp_each_RGB(ColorA01 * (1-Alpha)
                        + ColorB01 * Alpha, 0, 1)
```

Ví dụ A=(0.2,0.1,0.05), B=(0.6,0.3,0.15), Alpha=0.25 cho BaseRGB=(0.3,0.15,0.075). Đây là toán học của recipe. Nó không khẳng định ảnh chụp màn hình có RGB tương ứng, vì sau đầu vào còn shading, exposure và biến đổi hiển thị.

Một lỗi đọc thường gặp là nhìn Lerp như “chọn một trong hai” ở mọi Alpha. Với Alpha=0.25, cả A và B đóng góp. Muốn một mask nhị phân, cần định nghĩa mask đó; graph hiện tại không tạo hai vùng rời. Mẫu W phải được mô tả là gradient nghiên cứu, không mô tả là vân ngẫu nhiên nhiều lớp.

### 5.4. Nhánh Roughness

Đặt Clamp cho P_RoughA và P_RoughB với Min=0.04, Max=0.96, Clamp Mode giới hạn hai đầu. Nối hai output vào A/B của một Lerp thứ hai. Alpha lấy từ **đúng output MulAlpha**, không tạo một phép nhân mới mang tên tương tự. Nối output Lerp thẳng tới Roughness.

Nhánh này cố ý dùng alpha chung với màu ở W, để người học thấy một tín hiệu có nhiều consumer. Sự liên hệ trong mẫu không phải quy luật gỗ ngoài đời. Nếu đổi alpha để kiểm roughness nhưng quên màu cũng thay, ca đã không còn một biến độc lập về tín hiệu bề mặt; phải giải thích đúng phạm vi.

Công thức là Rough=RoughA_clamped×(1−Alpha)+RoughB_clamped×Alpha. Với A=0.6/B=0.8/Pattern=1, U=0.25 cho Rough=0.65, U=0.75 cho Rough=0.75. Nếu Pattern=0, đổi B không ảnh hưởng output của cả nhánh màu và roughness; điều đó không có nghĩa override B chưa được lưu.

Không Lerp Metallic theo cùng alpha trong artifact đầu tiên. Giữ Metallic uniform giúp ca MN/MW đơn giản. Đó là một quyết định thiết kế, không phải nói engine cấm metallic map. Muốn thêm vùng kim loại–phi kim, cần mask có ý nghĩa và một cặp ca mới, thay vì tự cắm dây alpha vào mọi pin.

### 5.5. Các pin còn lại và đường không được bỏ sót

Nối P_Metallic qua Saturate tới Metallic. Nối P_Specular qua Saturate riêng tới Specular. Tạo Constant3Vector (0,0,1) nối Normal; Constant3Vector (0,0,0) nối Emissive Color; Constant có Value=1 nối Ambient Occlusion. Không nối World Position Offset; không nối dữ liệu vào pin đang inactive để rồi tưởng đã được dùng.

Đặt comment COORD_ALPHA, BASE_COLOR, SURFACE_SCALARS, FIXED_SCOPE; ghi miền và ý nghĩa. Rà consumer qua reroute, không để parameter đứng lẻ mà báo đang có hiệu lực.

Bảng contract cuối:

| Pin Main Material | Nguồn duy nhất | Miền / giới hạn |
|---|---|---|
| Base Color | BaseRGB | RGB 0..1 |
| Roughness | Lerp RoughA/B với BlendAlpha | 0.04..0.96 trong fixture |
| Metallic | SatMetal | 0..1, các MI chuẩn dùng 0 hoặc 1 |
| Specular | SatSpec | 0..1, MI chuẩn giữ 0.5 |
| Normal | FlatNormalTS | (0,0,1), Tangent Space Normal=true |
| Emissive Color | ZeroRGB | Không tự phát sáng trong graph |
| Ambient Occlusion | Constant có Value=1 | Không thêm darkening map |
| World Position Offset | Không nối | Không có nhánh thay vị trí vertex của bài |

Apply rồi đợi compile thực sự xong, giữ lỗi/warning và vị trí node. CompileStatus chỉ là NOT RUN, FAILED hoặc SUCCEEDED có chứng cứ; bấm Apply chưa phải thành công.

### 5.6. Đọc graph như một người nhận mới

Mở lại parent, đọc ba đường không dựa comment: Roughness có nguồn/clamp nào; Base Color dùng alpha nào; Normal có đọc texture hoặc dịch mesh không?

Ghi đường U01 tới hai Lerp, Metallic độc lập UV và Emissive hằng. Ảnh graph phải đủ pin/phiên bản để người nhận dựng lại.

Để kiểm cấu trúc không phụ thuộc ảnh, dùng worksheet với mỗi dòng là NodeLabel / Type / InputPin / SourceLabel.Output / Settings. Một node có hai đầu vào cần hai dòng. Không coi count node khớp là graph khớp; cùng count có thể nối đảo A/B hoặc nối sai Alpha.

## 6. Tạo bảy Material Instance và xác minh giá trị hiệu lực

[Creating and Using Material Instances, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6) mô tả parent có parameter và instance kế thừa, chỉ override khi người dựng chọn. Bộ mẫu dùng Material Instance Constant để giữ dữ liệu biên soạn; không cần runtime mutation. Một ô override tắt có nghĩa lấy giá trị từ parent, không có nghĩa giá trị đó bằng zero.

### 6.1. Bảng instance chuẩn

Mọi MI trực tiếp có Parent=M_PBRRead_Master. Fixture **bật đủ bảy override**, tránh dữ kiện trôi khi sửa default parent; không suy thành quy tắc cho mọi dự án.

| Mã | Instance | ColorA RGB | ColorB RGB | RoughA / RoughB | Metallic | Specular | Pattern |
|---|---|---|---|---|---|---|---|
| B | MI_Baseline | (0.18,0.18,0.18) | (0.18,0.18,0.18) | 0.5 / 0.5 | 0 | 0.5 | 0 |
| RL | MI_RLow | Như B | Như B | 0.12 / 0.12 | 0 | 0.5 | 0 |
| RH | MI_RHigh | Như B | Như B | 0.82 / 0.82 | 0 | 0.5 | 0 |
| MN | MI_MNeutral | (0.6,0.6,0.6) | (0.6,0.6,0.6) | 0.5 / 0.5 | 1 | 0.5 | 0 |
| MW | MI_MWarm | (0.8,0.32,0.09) | (0.8,0.32,0.09) | 0.3 / 0.3 | 1 | 0.5 | 0 |
| C | MI_CeramicStudy | (0.3,0.13,0.07) | (0.3,0.13,0.07) | 0.2 / 0.2 | 0 | 0.5 | 0 |
| W | MI_WoodStudy | (0.22,0.075,0.025) | (0.08,0.025,0.008) | 0.6 / 0.8 | 0 | 0.5 | 1 |

Tên MW chỉ có nghĩa kim loại màu ấm của bài. Không đổi nhãn thành vàng đo được. C là ví dụ gốm cách điệu một lớp, không phải mô phỏng men đầy đủ. W là ramp nghiên cứu kết hợp màu/roughness, chưa có vân, thớ, normal hoặc thông tin loài gỗ.

B→RL/RH chỉ đổi roughness; B→MN đổi cả màu và metallic nên không cô lập biến. Dùng MI_TestMetalOnly sao từ B chỉ đổi Metallic=0→1 cho ca độc lập.

### 6.2. Tạo, đọc lại và gán

Từ parent, tạo từng Material Instance, đặt tên rồi mở Editor của instance. Kiểm Parent đúng full path. Bật bảy override, nhập giá trị, Apply/Save theo UI; đóng và mở lại để đọc. Ghi tên parameter, giá trị raw, override flag và hiệu lực sau clamp; không chỉ ghi thumbnail.

Gán đúng slot 0 của 14 component tile/sphere; đọc lại asset ref trong Details. Phân biệt Asset Default Material với Component Override, không tin thao tác kéo-thả.

Nhãn dùng mã chữ và tên MI, material riêng, không che mẫu/đổ bóng lên mẫu. Font thiếu dấu thì dùng mã ASCII, giữ diễn giải trong hồ sơ.

Bảng gán lưu bốn trường: GroupId, Actor/Component path, slot index, MI path. Thêm cột Checked sau khi thật sự đọc lại. Không tạo một script đi quét và sửa mọi material trong world; bài hiện tại đủ nhỏ để kiểm tay có scope.

### 6.3. Kế thừa và “đổi parameter nhưng không thấy gì”

Tạo ca phụ trên một bản sao MI_TestInheritance, không sửa bảy MI chuẩn. Tắt override P_RoughA, giữ P_RoughB=0.82, Pattern=0. Đọc hiệu lực A lấy parent 0.5, output roughness=0.5 dù B=0.82 vẫn được lưu. Sau đó bật override A=0.12, output=0.12. Không cần ảnh để suy công thức; ảnh chỉ kiểm triển khai.

Thử đổi P_ColorB trong khi Pattern=0. Đầu vào tới Lerp B đổi nhưng Alpha vẫn zero, nên BaseRGB không đổi. Đây là ca kiểm phụ thuộc, không phải lỗi instance. Nếu người dựng “khắc phục” bằng cách đổi P_ColorA cùng lúc, họ đã phá câu hỏi cần học.

Parameter có tên không chứng minh đã nối tới Main Material. Lần ngược từ pin, kiểm schema. Chưa tái hiện thì ghi PARAM_CHANGE_NOT_EXPLAINED, không kết luận cache hỏng.

## 7. Oracle số học: kiểm dữ liệu trước khi giải thích hình

Oracle ở đây được tính từ công thức fixture và UV giả định. Nó là dữ liệu để thử graph, không phải kết quả đã lấy từ GPU. Chỉ tile UV0 đã audit mới cho phép ánh xạ vị trí local vào U theo bảng; sphere không dùng cho phép kiểm tọa độ này.

### 7.1. Probe dọc tile

Đặt các điểm tham chiếu ở local X=-25,0,25; local Y=0. Với tile rộng 100, UV tương ứng U=0.25/0.5/0.75, V=0.5. Sau xoay X 90, cùng điểm vẫn phải được hiểu theo local trước, không lấy worldX của một Actor bất kỳ làm U. Tile có centerX khác nhau nên worldX muốn quy về local phải trừ centerX đúng nhóm.

Với mẫu W, đầu A/B trong bảng cho:

| Probe | U | Alpha | Base R | Base G | Base B | Roughness |
|---|---:|---:|---:|---:|---:|---:|
| Q1 | 0.25 | 0.25 | 0.185 | 0.0625 | 0.02075 | 0.65 |
| Q2 | 0.5 | 0.5 | 0.15 | 0.05 | 0.0165 | 0.7 |
| Q3 | 0.75 | 0.75 | 0.115 | 0.0375 | 0.01225 | 0.75 |

Ví dụ Q1.R=0.22×0.75+0.08×0.25=0.185. Q3.B=0.025×0.25+0.008×0.75=0.01225. Metallic=0, Specular=0.5 và NormalTS phẳng không đổi giữa ba probe.

Debug phải ghi expression/GBuffer/scene color và miền đo. PNG sau tonemapper không đo trực tiếp Base Color pin. Không có probe thì ghi AlgebraChecked, GraphWiringChecked riêng; GPUValueObserved=NOT CAPTURED.

### 7.2. Các ca biên để hiểu Clamp và alpha

| Dữ kiện độc lập | Kết quả từ recipe | Điều phải nói rõ |
|---|---|---|
| U=-0.2, Pattern=1 | U01=0, Alpha=0 | UV ngoài tile bị giới hạn trong công thức |
| U=1.2, Pattern=1 | U01=1, Alpha=1 | Không lặp pattern vì không có Frac |
| U=0.75, Pattern=0.5 | Alpha=0.375 | Pattern không phải tần số |
| RoughA=1.4, RoughB=-0.1, Alpha=0.25 | A=0.96, B=0.04, Rough=0.73 | Dữ liệu raw khác giá trị tới pin |
| ColorA.R=-0.2, ColorB.R=1.2, Alpha=0.5 | R=0.5 sau clamp hai đầu | Không nội suy raw trước rồi mới giả định cùng công thức |
| Pattern=-2 | Pattern01=0, Alpha=0 | Không “đảo” gradient |
| Pattern=2, U=0.75 | Pattern01=1, Alpha=0.75 | Không extrapolate alpha lên 1.5 |

Saturate từng nguồn rồi Lerp không tương đương chỉ Saturate sau Lerp với mọi đầu vào. Vì thế có cả ca ngoài miền dù MI chuẩn đều hợp lệ.

Một lỗi được phát hiện ở ca âm không có nghĩa cần làm parent phức tạp hơn. Trước hết xác định contract: raw được phép ngoài miền không, clamp nằm đâu và người nhận phải báo gì. Artifact này giữ raw trong hồ sơ và giới hạn trong graph; không tự sửa giá trị ở MI để che sự khác nhau.

### 7.3. Dấu vết cần giữ khi kết quả không khớp

Ghi CaseId, GraphRevision, InstanceRevision, UV assumption, expected arithmetic, observed type và evidence reference. Nếu mới tính trên giấy, ObservedEngine=NOT RUN. Nếu graph thực nối sai, giữ ảnh dây sai và kết quả kiểm trước sửa, rồi tạo revision mới; không thay oracle theo graph lỗi.

Một sai khác có thể được phân lớp: dữ kiện nguồn sai; dây sai; parameter không hiệu lực; slot sai; view/render khác; công cụ đo đọc khác miền. Không cần đoán tất cả cùng lúc. Bắt đầu ở lớp gần dữ liệu nhất, kiểm một giả thuyết bằng thay đổi có phạm vi rồi phục hồi baseline.

Bàn giao cả hàng không kết luận được. “Không có ảnh vì compile chưa xong” là dữ kiện hữu ích để người sau tiếp tục, không phải hàng cần xóa để bảng trông hoàn chỉnh. Một graph có comment đúng nhưng dây sai phải ghi fail cấu trúc; một graph đúng chưa chạy ảnh phải giữ not run render.

## 8. Quan sát ảnh mà không đổi câu hỏi giữa lượt

### 8.1. Khóa môi trường và ghi rõ loại bằng chứng

Tạo một Post Process Volume bao trùm bàn mẫu, dùng Manual metering, Apply Physical Camera Exposure=false, Exposure Compensation=0 cho bản đầu. Kiểm camera không override exposure bằng giá trị khác và Level Viewport đang dùng Game Settings, không một EV override riêng chưa ghi. Chọn viewport 16:9, Lit, cùng resolution và quality preset cho bộ ảnh; tắt motion blur và depth of field của fixture nếu chúng làm mờ vùng kiểm.

[Auto Exposure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6) phân biệt exposure của cảnh với viewport override. Manual giúp giữ điều kiện sáng không tự đổi theo bố cục; nó không làm pixel bằng giá trị graph. Ghi cả local-exposure settings và mọi post-process ngoài fixture. Nếu chưa xác định được nguồn override, ảnh chỉ dùng khám phá, chưa ký cặp so chuẩn.

Ảnh so thị giác trong renderer/preset đã ghi, không đo quang học. Ghi local exposure/tone mapping còn dùng; không suy reflectance chính xác từ histogram.

Đèn key/fill, backdrop và camera không đổi trong một cặp. Nếu LightingRevision phải sửa vì quá tối hoặc clip nặng, thu lại baseline trước so. Không chỉnh Exposure Compensation riêng cho MN để kim loại sáng bằng gốm; làm thế vừa đổi vật liệu vừa đổi điều kiện quan sát.

### 8.2. Các lượt so độc lập

Chụp toàn bàn và crop có nhãn ở V_FRONT/L01/R01, rồi V_OBLIQUE cùng cấu hình. Chờ Editor/compile ổn định, ghi điều kiện thực; không coi đợi vài giây là phép đo.

Hỏi dạng highlight RL/B/RH, phản ứng MN/MW và hướng gradient W. Nếu mặt phẳng thiếu phản xạ rõ, ghi INCONCLUSIVE và xem sphere/view khác, không sửa roughness theo cảm giác.

Lượt MetalOnly tách riêng: sao MI_Baseline thành MI_TestMetalOnly, chỉ Metallic=1, giữ các giá trị khác bằng B. Gán lên đúng cặp component của một bản map test hoặc lần lượt cùng component, thu trước/sau với source mapping đầy đủ. Nếu dùng cùng chỗ để giảm sai khác góc, đặt lại MI_Baseline sau ca và đọc lại. Không gộp ảnh của nhóm B ở X=-540 với MN ở X=0 thành phép đo duy nhất về metallic.

So roughness chặt bằng cùng component lần lượt B/RL/RH, giữ view/đèn. Side-by-side chỉ định hướng vì vị trí ánh sáng khác nhau.

### 8.3. Protocol hồ sơ và điểm dừng

Mỗi ca giữ revision fixture/graph/MI/đèn, component/slot, view, engine, RHI/preset, resolution, exposure, CaseId, loại chứng cứ, Expected/Observed/Result/Unknowns. Chỉ điền đường dẫn evidence thực có.

NOT RUN: chưa chạy; FAIL: trái contract; INCONCLUSIVE: thiếu phân biệt. PASS chỉ phần đã kiểm. Setup lệch manifest thì INVALID_SETUP, không dùng hình cuối làm ca chuẩn.

Một vòng test hữu hạn gồm source audit → chọn ca → đọc lại cấu hình → thu evidence → ghi kết luận → phục hồi baseline. Không cần một công cụ tự động sửa Material. Khi phát hiện lỗi, giữ ca lỗi và ghi revision sửa; đừng ghi đè ảnh cũ để người sau không còn biết vì sao kết luận đổi.

## 9. Bộ ca nghiệm thu độc lập

Mọi Observed của bảng hiện **NOT RUN**. Mỗi ca bắt đầu từ PMR-R01 đã audit, trừ chuỗi ghi rõ; biến thể âm dùng bản test riêng và phải phục hồi trước ca sau. Các hàng graph có thể rà tĩnh, nhưng kết quả thao tác Editor chỉ được ghi khi thật sự làm.

| Ca | Điều kiện / thao tác | Điều phải đối chiếu |
|---|---|---|
| P01 | Kiểm properties parent | Surface/Opaque/Default Lit, normal tangent, không WPO hay nhánh ngoài phạm vi |
| P02 | Lần dây Base Color từ pin ngược về nguồn | Hai màu RGB clamp, alpha đúng MulAlpha, không dùng vector alpha |
| P03 | Lần dây Roughness | Hai Clamp 0.04..0.96, cùng BlendAlpha, output vào Roughness |
| P04 | Kiểm ba scalar còn lại | Metallic/Specular qua Saturate riêng; Pattern chỉ điều khiển alpha |
| P05 | Đọc FIXED_SCOPE | Normal phẳng, Emissive=0, AO=1; không Texture Sample hoặc Time |
| P06 | Apply trên graph đã dựng | Lưu trạng thái compile và lỗi thực; không dùng bấm nút làm xác nhận |
| P07 | Đọc đủ bảy MI sau mở lại | Đúng parent, bảy override và giá trị raw theo bảng |
| P08 | Kiểm đủ 14 component | Đúng MI/slot, không chỉ Asset Default hoặc thumbnail |
| P09 | Tile UV/pivot/normal | Bốn góc/UV đúng; mặt quay camera, không Two Sided để che lỗi |
| P10 | Tính W tại Q1/Q2/Q3 | RGB/roughness theo oracle; engine value nếu chưa đọc giữ NOT CAPTURED |
| P11 | Pattern=0, đổi ColorB/RoughB trên MI test | Raw B đổi nhưng công thức output không đổi |
| P12 | Pattern=0.5 tại U=0.75 | Alpha=0.375, không phải 0.5 hoặc tần số lặp |
| P13 | Raw roughness1.4/-0.1, Alpha=0.25 | Output0.73, raw và clamped giữ riêng |
| P14 | Tắt/bật override RoughA trên MI test | Lấy parent khi tắt; không suy từ giá trị từng nhập nhưng bị vô hiệu |
| P15 | Cùng vị trí lần lượt B/RL/RH | Cặp một yếu tố có mapping, ánh sáng/view giống và ảnh thực |
| P16 | Cùng vị trí B/TestMetalOnly | Chỉ Metallic đổi; không dùng B/MN thay ca này |
| P17 | V_FRONT/V_OBLIQUE | ViewId và điều kiện đúng; không ghép hai view thành một cặp cấu hình |
| P18 | Ca âm: gán nhầm MI lên một sphere | Audit slot phát hiện đúng component; không chấp nhận 13/14 thay 14/14 |
| P19 | Ca âm: viewport exposure override khác | Đánh không đủ điều kiện ảnh chuẩn; phục hồi rồi thu lại có mã mới |
| P20 | Đóng/mở lại project thực hành | Graph, MI, mapping và manifest khớp; chưa làm không ký persistence |

P18 kiểm chính quy trình rà, không yêu cầu tạo lỗi trong project làm việc thật. Dùng fixture copy; sau ca ghi rõ đã phục hồi mapping nào. P19 không phải bài kiểm renderer “sai”: nó chứng minh điều kiện ảnh bị thay mà người đọc phải nhận ra.

Bàn giao graph worksheet, MI/component matrix và observation sheets. Phải truy từ CaseId/ảnh về MI/graph/view; screenshot thiếu mapping chỉ là minh họa.

Phục hồi baseline nghĩa graph/settings/MI/mapping đã được kiểm lại, không chỉ Undo một lần. Ca đổi parent hoặc mesh có thể ảnh hưởng nhiều asset; kiểm nguồn chung trước. Không gọi việc xóa asset test là “đã hoàn nguyên” nếu component còn trỏ tới dữ liệu bị thiếu.

## Lỗi thường gặp và cách sửa

Mỗi hàng là một hướng khoanh vùng có điều kiện, không phải chẩn đoán tự động từ ảnh. Giữ dữ kiện trước sửa, thay một lớp mỗi lần và chọn ca đối chiếu.

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Kéo Roughness không thấy khác | MI không override, sai slot hoặc nhánh không tới pin; thao tác bị hiểu nhầm thành engine không cập nhật | Đọc parent/flag/component rồi lần dây; dùng cùng vị trí và vùng highlight, không tăng mọi tham số |
| Đổi ColorB mà ảnh đứng yên | Pattern=0 làm Alpha=0; người dựng tưởng parameter hỏng | Tính alpha trước; dùng P11 và chỉ bật Pattern trong ca mới |
| Nhập 0.18 nhưng đối chứng khác | Trộn kênh tuyến tính với sRGB/hex khiến nguồn không cùng dữ kiện | Đọc lại raw linear channels, ghi quy trình color picker; không bù bằng đèn |
| Gốm bóng bị gọi là kim loại | Dùng độ sáng hoặc highlight làm nhãn metallic, mất ý nghĩa input | Đọc contract lớp bề mặt; C giữ Metallic=0, so roughness riêng |
| Kim loại tối nên tăng Emissive | Thiếu cấu trúc phản xạ hoặc ánh sáng không rõ bị che bằng tự phát sáng | Rà môi trường/view trước; giữ Emissive=0 cho ca chuẩn và báo giới hạn render |
| Roughness làm mesh “gồ ghề” | Tên “rough” bị nhầm thành hình học, dẫn tới nhận sai mục tiêu | Kiểm normal/WPO và silhouette; dùng đúng mô tả phản ứng bề mặt, không thêm displacement |
| Tile biến mất ở một phía | Normal mặt hoặc rotation sai; bật Two Sided che lỗi nguồn | Đọc local normal/transform theo P09 rồi sửa nguồn hoặc placement đúng revision |
| W đổi hướng giữa hai mesh | UV sphere/tile khác nhau; bị coi là graph không nhất quán | Kiểm UV0 từng mesh, chỉ dùng tile làm oracle tọa độ và ghi seam |
| Mọi parameter cùng tên dễ sửa | Trùng schema làm hai vai trò chia giá trị, thay một thứ kéo thứ khác ngoài ý định | Dùng bảy tên theo bảng; kiểm consumer và ca một yếu tố sau đổi tên |
| Ảnh trước–sau sáng khác hẳn | Exposure/view/đèn đổi khiến cặp mất đối chứng | Khôi phục manifest, thu lại baseline; không sửa material để ép pixel bằng nhau |
| 13 component đúng nên ký xong | Bỏ sót một slot tạo lỗi instance không được nhìn thấy ở ảnh tổng | Kiểm 14 dòng có ref/slot riêng, ghi sai dòng nào thay vì chỉ tổng |
| Giá trị pin được lấy từ PNG | Tonemapping và shading bị bỏ qua, kết luận số học sai miền | Ghi loại dữ liệu; oracle graph riêng, ảnh qualitative riêng, thiếu phép đọc giữ NOT CAPTURED |
| Material compile nên coi đã đẹp | Kiểm hợp lệ shader bị dùng thay visual/UX review | Tách P06 khỏi P15–P17; ghi NOT RUN phần chưa có evidence |
| Chỉnh parent cho một mẫu | Nguồn chung làm nhiều MI chịu graph mới dù override đủ | Tạo revision graph, rà mọi consumer; chỉ đổi instance khi đó mới là ý định thật |

Không cần quy mọi lỗi thành shader bug. Nếu parent/MI/mapping đúng nhưng ảnh chưa giải thích được, ghi renderer/preset và view đang dùng, giữ ảnh, so một điều kiện kiểm soát. Không đưa ra nguyên nhân sâu hơn dữ liệu đã thu.

## Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng. Nộp bảng hoặc phép tính trước khi mở đáp án; không cộng dồn thay đổi của bài 1 vào bài 2. Không yêu cầu chạy Unreal để giải các câu suy luận.

### Bài 1 — Lần theo một điểm

Một instance test có ColorA=(0.2,0.1,0.05), ColorB=(0.6,0.3,0.15), RoughA=0.2, RoughB=0.8, Metallic=0, Specular=0.5, Pattern=0.5. Tại U=0.6, hãy tính Alpha, BaseRGB và Roughness. Ghi vì sao kết quả chưa là RGB của screenshot.

### Bài 2 — Hai cách nối không tương đương

Graph G1 clamp từng RoughA/B về 0.04..0.96 rồi Lerp. G2 Lerp raw A/B rồi mới clamp output cùng miền. Với A=1.4, B=-0.1, Alpha=0.25, tính hai kết quả. Nêu ca baseline nào có thể không phát hiện khác biệt và đề xuất một ca phân biệt.

### Bài 3 — Chọn cặp kiểm một yếu tố

Bạn có ảnh B ở vị trí trái và MN ở giữa, chụp khác ngày; metadata MN còn có Exposure Compensation=1 thay vì 0. Đồng đội kết luận “chỉ tăng Metallic làm vật sáng hơn”. Lập bảng ba yếu tố gây lẫn và một protocol thay thế tối thiểu.

### Bài 4 — Giá trị có lưu nhưng không hiệu lực

MI_Test tắt override RoughA, parent A=0.5; RoughB override 0.82, Pattern=0. Một người nhập 0.12 trong ô RoughA rồi vẫn tắt override. Hãy nêu roughness hiệu lực theo contract, thứ tự ba kiểm tra trước khi sửa graph, và bằng chứng cần có nếu muốn khẳng định MI đã lưu.

### Bài 5 — Quyết định bàn giao từ chứng cứ không đồng đều

Hồ sơ có graph pin worksheet khớp, bảy MI đúng, 13/14 component đã đọc, một ảnh V_FRONT nhưng không ghi exposure, chưa chạy P20. Có nên ký toàn bộ PMR-R01? Nộp bảng phần đã biết, phần chưa biết, việc tiếp theo và câu bàn giao trung thực. Không được tự điền PASS cho dữ liệu thiếu.

<details>
<summary>Đáp án bài thực hành và giải thích</summary>

**Bài 1.** U01=0.6, Pattern01=0.5 nên Alpha=0.3. BaseRGB=0.7×A+0.3×B=(0.32,0.16,0.08). Roughness=0.7×0.2+0.3×0.8=0.38. Các raw đều trong miền nên clamp không đổi. Đây là đầu vào tới các pin theo recipe; ánh sáng, view, shading và hiển thị còn ở sau, nên chưa dự báo được pixel ảnh.

**Bài 2.** G1: clamp A=0.96/B=0.04, output 0.96×0.75+0.04×0.25=0.73. G2: raw nội suy 1.4×0.75−0.1×0.25=1.025, sau clamp 0.96. Ca toàn nguồn 0.5 cho cả hai 0.5 nên không phân biệt. Dùng chính ca ngoài miền trên, lưu raw/alpha/vị trí clamp; không cần sửa oracle để hợp thức hóa graph khác.

**Bài 3.** Tối thiểu có Base Color khác, vị trí/ánh sáng khác và exposure khác; còn ngày/renderer có thể chưa khớp. Dùng cùng component/view, cùng đèn/profile, B rồi TestMetalOnly chỉ đổi Metallic=0→1. Đọc mapping và raw trước mỗi lượt, lưu ảnh cùng metadata. Kết luận là quan sát trong fixture, không quy một số sáng chung cho metallic ở mọi môi trường.

**Bài 4.** Hiệu lực RoughA lấy parent 0.5; Alpha=0 nên roughness 0.5, B không góp vào output. Kiểm parent/override, đường dây tới Roughness, rồi slot đúng component trước khi thay graph. Muốn nói “đã lưu”, đóng/mở lại MI và đọc raw+flag, không chỉ dựa thao tác gõ; giá trị từng nhập ở ô bị vô hiệu không phải giá trị đang được sử dụng.

**Bài 5.** Không ký toàn bộ. Có thể ghi graph worksheet và MI matrix đã được rà nếu chứng cứ thực có; component 14 chưa xác nhận, ảnh chưa đủ điều kiện so và persistence chưa chạy. Việc tiếp theo là đọc slot còn lại, khóa/ghi exposure rồi thu ảnh mới, thực hiện P20 riêng. Câu phù hợp: “Đã rà cấu trúc và dữ liệu instance; gán component, ảnh chuẩn và mở lại còn thiếu bằng chứng.” Không gọi ảnh thiếu metadata là vô dụng, nhưng chỉ dùng minh họa. Bảng nộp cần tách ít nhất bốn dòng: cấu trúc/MI, mapping component, điều kiện ảnh, lưu/mở lại; mỗi dòng phải có căn cứ hiện có và một hành động kế tiếp nếu còn thiếu. Một nhãn PASS chung không đạt vì che mất hai loại thiếu khác nhau: chưa kiểm slot và có ảnh nhưng chưa đủ điều kiện đối chứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dây Material Graph không được đọc như dây thực thi Blueprint?
2. Hai node cùng loại và cùng Parameter Name có thể gây điều gì?
3. Trong fixture, alpha của Vector Parameter có làm mẫu trong suốt không?
4. Vì sao gọi gỗ là phi kim không đủ để chọn một roughness duy nhất?
5. Pattern=0 làm những parameter nào có thể đổi raw mà chưa đổi output?
6. Vì sao normal phẳng trong shader không sửa được normal mesh nhập sai?
7. Một ảnh highlight nhỏ có đủ suy ngược duy nhất Roughness hay Specular không?
8. Nếu chưa thực hiện trong Unreal, bài có thể bàn giao gì và phải giữ gì là NOT RUN?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Dây thể hiện phụ thuộc dữ liệu và phép tính tín hiệu; bố cục trái–phải không tạo một chuỗi lệnh theo thời gian như Exec.
2. Chúng có thể được nhận diện là cùng parameter, nên thay một giá trị ảnh hưởng nhiều vị trí ngoài dự định. Rà tên cùng mọi consumer.
3. Không. Bài dùng RGB, alpha không nối; Blend Mode=Opaque và contract không có opacity thử nghiệm.
4. Tên nhóm vật liệu không chỉ định hoàn thiện bề mặt, điều kiện quan sát hay dữ liệu đo. Bài dùng các giá trị thiết kế và nhãn cách điệu, không đại diện mọi gỗ.
5. ColorB và RoughB không góp khi Alpha=0; chúng vẫn được lưu và có thể có hiệu lực khi Pattern tăng. Không suy từ ảnh đứng yên rằng lưu lỗi.
6. Hướng tangent-space còn được diễn giải trên cơ sở của mesh; nguồn normal/tangent sai vẫn cần audit. Shader không đổi topology hoặc tự sửa import.
7. Không. Còn hình học, view, nguồn sáng, môi trường và post-processing; cùng ảnh có thể tương thích nhiều cấu hình. Cần ca đối chứng và dữ liệu graph.
8. Có thể bàn giao đặc tả, schema, recipe, oracle toán học, ca kiểm và nguồn tham khảo. Compile, render, save/reopen và quan sát thực chưa làm giữ NOT RUN; cost chưa đo giữ NOT MEASURED.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Ghi EngineVersion, material workflow, renderer/RHI và preset thực tế.
- [ ] H1/phạm vi đúng Material Graph PBR, không nhầm Physical Material.
- [ ] Đọc đúng Surface/Opaque/Default Lit và các pin đang hoạt động.
- [ ] Bảy parameter có tên/loại/group/default rõ, không trùng vai trò.
- [ ] UV0→U01→Pattern01→BlendAlpha có đủ dây và đúng miền.
- [ ] ColorA/B dùng RGB tuyến tính, clamp trước Lerp theo recipe.
- [ ] Roughness có hai clamp và cùng BlendAlpha, không nối nhầm Specular.
- [ ] NormalTS phẳng, Emissive=0, AO=1; không texture/Time/WPO ngoài phạm vi.
- [ ] Có graph worksheet từng pin, không chỉ count node hoặc screenshot crop.
- [ ] Bảy MI đúng parent/override, 14 component có mapping slot riêng.
- [ ] Oracle W và các ca clamp được tách khỏi giá trị pixel quan sát.
- [ ] Cặp một yếu tố dùng cùng vị trí/view/đèn, không lấy nhóm ứng dụng làm đối chứng sai.
- [ ] Exposure source, viewport override và profile ảnh được ghi.
- [ ] P01–P20 có Expected/Observed riêng, không lấy hàng đạt bù hàng thiếu.
- [ ] Ca âm thực hiện trong fixture riêng và có readback phục hồi baseline.
- [ ] Chưa compile/render/playtest giữ NOT RUN; chưa đo cost giữ NOT MEASURED.
- [ ] Hồ sơ có Unknowns, revision và người nhận lần được từ ảnh về graph.

**Kết luận:** Đọc được Material Graph là giải thích được đường dữ liệu và giới hạn của điều nó chứng minh. Một bộ mẫu nhỏ có schema, oracle và đối chứng rõ giúp người học tiến xa hơn việc chỉnh một graph phức tạp đến khi “trông có vẻ đúng”.

## Tài liệu tham khảo

Các liên kết dưới đây đã đối chiếu ở nhánh UE 5.6; chúng là tài liệu nền, không phải chứng cứ đã chạy artifact PMR-R01. Nếu engine khác, kiểm trang phiên bản tương ứng trước khi đổi recipe.

- [Physically Based Materials — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine?application_version=5.6): vai trò các thuộc tính PBR và giới hạn cách dùng giá trị.
- [Material Inputs — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine?application_version=5.6): tra pin và quan hệ với cấu hình Material.
- [Material Properties — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-properties?application_version=5.6): Domain, Blend Mode, Shading Model và phân biệt Physical Material.
- [Material Expressions Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-expressions-reference?application_version=5.6): node, kiểu kết nối và nhận diện parameter.
- [Math Material Expressions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/math-material-expressions-in-unreal-engine?application_version=5.6): tra Clamp, Saturate và LinearInterpolate của graph.
- [Coordinates Material Expressions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinates-material-expressions-in-unreal-engine?application_version=5.6): TextureCoordinate và UV channel.
- [Constant Material Expressions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/constant-material-expressions-in-unreal-engine?application_version=5.6): scalar và vector hằng được dùng trong fixture.
- [Creating and Using Material Instances — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-instances-in-unreal-engine?application_version=5.6): parent, parameter và override trong Material Instance.
- [Auto Exposure — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6): phân biệt điều kiện exposure của cảnh và Editor viewport.
