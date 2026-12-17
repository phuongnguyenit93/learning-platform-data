# Chọn blend mode, shading model và cách xử lý bề mặt hai phía

> **Trọng tâm:** Một tấm biển biến mất khi nhìn từ sau, một dải trang trí có lỗ và một tấm nhựa nhìn xuyên qua nền có thể dùng cùng hình học, nhưng cần ba quyết định vật liệu khác nhau. Đừng bật mọi lựa chọn tới khi ảnh “có vẻ đúng”; hãy xác định phần nào phải được vẽ, phần nào nhận ánh sáng và mặt nào được phép nhìn thấy.
>
> **Nguyên tắc cốt lõi:** Tách phạm vi sử dụng, quy tắc phủ hình, cách phản ứng ánh sáng và hướng mặt. Một thay đổi ở blend mode không sửa normal sai; Two Sided không tạo độ dày; một bề mặt Unlit nhìn rõ không chứng minh nó chiếu sáng được căn phòng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Material Domain, Blend Mode, Shading Model và Two Sided bằng câu hỏi mà mỗi thuộc tính trả lời.
- Chọn Opaque, Masked hoặc Translucent từ yêu cầu hiển thị thay vì chọn theo tên “kính”, “vải” hay “ảnh PNG”.
- Đọc các pin đang có hiệu lực và không gán ý nghĩa cho một dây nối bị vô hiệu hóa.
- Dựng các Material Graph nhỏ để đối chứng phủ kín, khoét nhị phân và phủ bán trong trên cùng một mesh.
- Kiểm mặt trước, mặt sau, hướng normal và giới hạn của việc vẽ hai phía.
- Chọn mô hình nhận sáng theo mục đích; nhận ra lúc phải chuyển sang một phép thử riêng cho kính mỏng, vải hoặc lá.
- Bàn giao quyết định có đủ cấu hình, ảnh đối chứng và giới hạn nền tảng; không suy chi phí hay tính đúng vật lý từ một checkbox.

Bài thuộc chương **Vật liệu** của module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Sản phẩm chính là một phòng đối chứng **Editor-only**. Không cần viết C++ hay tạo hệ gameplay để hiểu các quyết định này.

**Giới hạn xác nhận:** Chưa tạo/import mesh, compile Material, chạy Unreal Editor hoặc đo GPU của fixture. Toàn bộ kết quả thực nghiệm ban đầu là **NOT RUN**; đánh giá nhìn/đọc chưa thực hiện là **NOT TESTED**; chi phí chưa đo là **NOT MEASURED**. Các tọa độ, màu và phép tính dưới đây là dữ kiện thiết kế, không phải số quan sát đã có.

Đối chiếu hướng dẫn Epic được ghim UE 5.6. Phiên bản engine của người học chưa được xác nhận. Fixture dùng Material Surface truyền thống, không trộn Substrate, material layering, virtual texture hay path tracing. Nếu project đang dùng một đường khác, lập bản thử riêng và ghi khác biệt trước khi áp dụng.

## 1. Bốn câu hỏi không được nhập thành một

Giả sử bảo tàng ảo cần ba vật: biển chỉ đường đặc, bảng trang trí có cửa sổ rỗng và tấm màu trong để nhìn hiện vật phía sau. Người thiết kế còn muốn đứng ở cả hai phía của bảng. Đó không phải một yêu cầu “thêm alpha”.

| Câu hỏi | Quyết định chính | Điều không được suy ra |
|---|---|---|
| Material dùng cho bề mặt, giao diện hay hiệu ứng hậu kỳ? | Material Domain | Surface không tự phù hợp với UMG |
| Một vùng che nền, bị loại hay pha với nền? | Blend Mode | Không xác nhận hình học/collision |
| Phần được vẽ dùng thông tin ánh sáng thế nào? | Shading Model và thiết lập liên quan | Không sửa trật tự trong suốt |
| Tam giác được nhìn từ phía nào? | Winding/normal và Two Sided | Không sinh một khối có bề dày |

Với các vật trong phòng, Domain=Surface. Đây là ràng buộc của bài thực hành, không phải đề xuất đổi mọi material trong dự án. Một widget trên màn hình có hợp đồng khác và nằm ngoài fixture.

Có thể kiểm câu hỏi mà không đoán theo ảnh. Chọn nền trống của Material Graph hoặc Main Material Node, đọc Details, rồi ghi bốn thuộc tính vào manifest. Nếu một tài liệu bàn giao chỉ có ảnh node mà không có Details thì chưa biết đủ cấu hình. Hai graph có cùng dây nối vẫn có thể kích hoạt các pin khác nhau.

[Epic Material Inputs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine?application_version=5.6) giải thích quan hệ giữa cấu hình Material và các input khả dụng. Trong bài, trước khi đi tìm lỗi texture, luôn kiểm pin đích có thực sự đang dùng hay không.

Không sửa dữ liệu nguồn chỉ để làm thumbnail giống mong muốn. Chẳng hạn, nối số 0,35 vào Opacity của material Opaque không là hợp đồng “35% nhìn xuyên”. Tương tự, đổi Base Color thành đen không tạo một lỗ. Cần chọn đúng đường xử lý rồi mới bàn tới giá trị.

### 1.1. Hình học vẫn là một nguồn sự thật riêng

Một mặt phẳng có tam giác, thứ tự đỉnh, normal và UV. Một tệp ảnh có alpha chỉ là dữ liệu. Material quyết định sử dụng dữ liệu ấy ra sao; nó không tự biết “vùng này là kính thật”.

Trong fixture, mọi card dùng cùng một Static Mesh. Không có collision, physics, cloth simulation, WPO, displacement hoặc độ dày. Vì vậy so sánh không bị trộn với thay đổi hình học. Khi sản phẩm thật cần mép nhìn nghiêng, khúc xạ qua khối, tiếp xúc hoặc tương tác, phải đưa yêu cầu đó trở lại thiết kế mesh/collision thay vì coi bài này đã xử lý.

## 2. Chọn quy tắc phủ trước khi chọn cách nhận sáng

Ba nhánh cơ bản có thể đặt bằng hợp đồng sau:

- **Opaque:** phần bề mặt được raster hóa không được dùng như một lớp bán trong để nhìn nền.
- **Masked:** mỗi phần được xét qua mặt nạ và ngưỡng; mục tiêu là còn hoặc bị loại, không phải mức bán trong liên tục.
- **Translucent:** cần biểu diễn mức hòa với nội dung phía sau; phải kiểm thêm thứ tự lớp và đường render.

Đây là phân loại để ra quyết định. Không dùng công thức pha màu đơn giản làm dự báo pixel cuối sau lighting, tone mapping, exposure và các bước trình bày. Nguồn màu tuyến tính của graph khác giá trị RGB đọc trên một ảnh chụp màn hình.

Tài liệu [Material Blend Modes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-blend-modes-in-unreal-engine?application_version=5.6) là chỗ đối chiếu ý nghĩa của các mode. Bài không đặt yêu cầu ghi nhớ mọi lựa chọn nâng cao. Additive, Modulate, AlphaComposite và AlphaHoldout chỉ nên được chọn khi có đúng hợp đồng hiệu ứng riêng, không phải như các cách thử ngẫu nhiên để làm bảng trong hơn.

### 2.1. Masked không phải kính có độ trong bằng không

Vùng bị khoét trên một dải trang trí phải cho thấy nền mà không còn bề mặt ở đó. Điều này khác một lớp vật liệu trong vẫn cần biểu hiện bề mặt. Phân biệt ấy quan trọng khi người xem kỳ vọng viền sáng, độ nhám hoặc sắc màu trên vùng nhìn xuyên.

Giả sử mặt nạ M có giá trị 0 hoặc 1, ngưỡng là 0,5. Hai vùng cách xa ranh giới có ý nghĩa rõ: M=0 bị bỏ, M=1 còn lại. Nếu thay M thành 0,35 trên toàn mặt, không thu được “35% bề mặt còn bán trong”; đây là ca kiểm âm cho nhầm lẫn giữa Opacity và Opacity Mask.

Không đặt tiêu chí vào pixel đúng tại đường cắt hoặc silhouette. Lấy mẫu ảnh ở mép chịu anti-aliasing, độ phân giải và cách trình bày. Oracle của bài dùng điểm UV nằm sâu trong vùng, còn cạnh được đánh giá riêng.

### 2.2. Độ trong phải đọc cùng nền

Một lớp màu trên nền tối, nền sáng và nền caro không tạo cùng ảnh. Vì vậy nếu chỉ nhìn thumbnail của tấm màu rồi kết luận Opacity sai thì bằng chứng còn thiếu. Trong phòng, cả mẫu Opaque, Masked và Translucent được nhìn trên cùng một nền có các ô sáng/tối.

So alpha 0,35 và 0,65 phải giữ nguồn màu, khoảng nhìn, exposure và background. Đổi cả ánh sáng rồi nói “alpha cao hơn nên tối hơn” không phải một phép so cô lập. Một giá trị duy nhất cũng không đại diện cho mọi pixel nếu graph có mặt nạ theo UV.

### 2.3. Không đồng nhất coverage với hiệu năng

Một shader ít node chưa chắc rẻ hơn trong cảnh đích. Một card trong suốt lớn có thể gây công việc phụ thuộc số lớp và vùng màn hình. Một mặt nạ phức tạp có thể khác hình đặc. Nhưng bài này không có trace; không công bố thứ hạng GPU từ tên mode.

Khi mục tiêu chỉ là lỗ nhị phân, chọn đúng semantics trước. Sau đó đo các phương án tương đương trên thiết bị thực. Không đổi lỗ rỗng thành bán trong chỉ vì một con số instruction count trông thấp hơn, cũng không lấy một ảnh chạy mượt trong Editor thay cho ngân sách đích.

## 3. Shading model và hai phía: hai trục khác

**Default Lit** là ứng viên để đối chứng phản ứng ánh sáng của bề mặt thông thường. **Unlit** là ứng viên khi màu trình bày chủ yếu do Emissive của chính material. Các mô hình chuyên dụng giải quyết những hợp đồng khác, không phải các mức “đẹp dần”.

[Epic Shading Models, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/shading-models-in-unreal-engine?application_version=5.6) mô tả các nhóm đó. Trong fixture chỉ triển khai cặp Default Lit/Unlit để cô lập nhận sáng; không coi việc dựng xong cặp ấy là đã làm kính vật lý hoặc vải có sợi.

Với một tấm bảng hai mặt, cần hỏi riêng: có muốn thấy mặt sau không; muốn chữ ở hai phía cùng chiều hay phản chiếu; có cần hai thiết kế khác nhau không; có cần bề dày để thấy mép không? Bật Two Sided mới chỉ đụng vào một phần của hợp đồng.

### 3.1. Two Sided không sửa mọi lỗi normal

Fixture có một mặt nguồn với hướng biết trước. Ca một phía dùng mặt ấy để kiểm front/back. Ca hai phía giữ nguyên tam giác và chỉ đổi property. Nếu cả hai phía đều hiện nhưng màu chẩn đoán mặt bị đảo, nguồn winding hoặc transform có thể sai; không gọi đó là “đã sửa normal”.

Không nhân normal với dấu mặt một cách máy móc. Bài không dùng normal map hay custom normal nên để Normal không nối. Một công thức phù hợp với một graph tùy chỉnh có thể làm một graph khác bị lật lần nữa. Khi thêm normal map, phải mở một revision riêng với oracle của chính nó.

[Epic Material Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-properties?application_version=5.6) là nguồn kiểm Two Sided và các giới hạn của static lighting. Phòng này không nghiệm thu bake ánh sáng; không lấy một kết quả động để ký cho lightmap hai mặt.

### 3.2. Đừng chọn mô hình theo tên đồ vật

Một dải treo có thể là mesh dày, mặt cắt giấy, một texture card hoặc một hiệu ứng. Cloth shading không tự bật cloth simulation. Two Sided Foliage không có nghĩa “mọi vật mỏng đều đúng”, và Two Sided thông thường cũng không tự tạo truyền sáng kiểu lá.

Tương tự, đặt Translucent cho một mặt phẳng chưa hoàn thành vật liệu kính. Nếu yêu cầu là lớp kính mỏng có tint và phản xạ phù hợp, cần thử đường Thin Translucent được tài liệu hóa, cùng mode/lighting/output tương ứng. Nếu yêu cầu có bề dày hay nhiều lớp giao nhau, miền kiểm lại còn rộng hơn.

Một số bảng tổng quát về blend mode trình bày giới hạn nhận sáng rất ngắn. Không suy rằng mọi Translucent đều không thể được chiếu sáng. [Lit Translucency, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/lit-translucency-in-unreal-engine?application_version=5.6) mô tả các đường lighting riêng. Vì vậy manifest phải ghi cả Lighting Mode, renderer và phiên bản, không chỉ chữ Translucent.

### 3.3. Luồng chọn có cổng dừng

```mermaid
flowchart TD
    A[Yêu cầu bề mặt bảo tàng] --> B{Đúng Surface?}
    B -->|Không| C[Lập workflow Domain khác]
    B -->|Có| D{Cần nhìn nền?}
    D -->|Không| E[Ứng viên Opaque]
    D -->|Có| F{Vùng rỗng hay bán trong?}
    F -->|Rỗng nhị phân| G[Ứng viên Masked]
    F -->|Bán trong| H[Ứng viên Translucent]
    E --> I[Chọn cách nhận sáng]
    G --> I
    H --> I
    I --> J[Kiểm pin và Lighting Mode]
    J --> K{Cần xem mặt sau?}
    K -->|Có| L[Kiểm Two Sided và hướng nguồn]
    K -->|Không| M[Giữ một phía có chủ ý]
    L --> N[Chốt mesh UV và môi trường]
    M --> N
    N --> O[Dựng đối chứng cùng view]
    O --> P[Kiểm cấu hình và ảnh riêng]
    P --> Q{Đủ bằng chứng?}
    Q -->|Không| R[NOT RUN hoặc chưa kết luận]
    Q -->|Có| S[Quyết định có phạm vi]
```

Sơ đồ không có nhánh “bật tất cả”. Nếu kết quả sai, quay về cổng có dữ kiện không khớp. Không dùng lựa chọn sau để che sai lệch trước: một nguồn hai mặt thật bị import ngược khác với một nguồn một mặt cần nhìn từ sau.

## 4. Sản phẩm mẫu: Museum Surface Choice Lab

Artifact gồm một mesh card có hướng biết trước, một backdrop, mười Material nhỏ, một level chỉ để đối chứng và một bộ phiếu kiểm. Người khác phải dựng được cùng dữ kiện mà không cần ảnh bí mật hay asset tải từ bên ngoài.

### 4.1. Danh mục và phạm vi

| Tên nguồn | Vai trò | Không được làm |
|---|---|---|
| SM_SurfaceCard | Quad 200×200 cm, một slot | Tự sinh thickness hoặc collision |
| SM_BackdropCard | Quad 400×400 cm, một slot | Cùng hiện hai backdrop trước/sau |
| L_SurfaceChoice | Level tĩnh không gameplay | Trộn ánh sáng/skylight từ template chưa kiểm |
| M_SC_OL1 / M_SC_OL2 | Opaque, Default Lit, một/hai phía | Khác màu hoặc roughness giữa cặp |
| M_SC_OU1 / M_SC_OU2 | Opaque, Unlit, một/hai phía | Tự tăng Emissive theo view |
| M_SC_ML2 / M_SC_MU2 | Masked, Lit/Unlit, hai phía | Dùng hai mask khác nhau |
| M_SC_TL2 / M_SC_TU2 | Translucent, Lit/Unlit, hai phía | Gọi là kính vật lý đã nghiệm thu |
| M_SC_FaceProof | Chẩn đoán hướng mặt | Dùng ảnh màu proof làm ảnh sản phẩm |
| M_SC_Backdrop | Nền caro Unlit hai phía | Dùng exposure riêng cho từng mẫu |

Các chữ OL, OU, ML, MU, TL, TU là mã của fixture, không phải loại asset do engine tự hiểu. “2” nghĩa bề mặt được cấu hình Two Sided, không có hai lớp tam giác. Tất cả Material có Domain=Surface; không có texture, normal map hoặc tham số theo thời gian.

Không cần tạo Material Instance để chạy lượt nền. Nhập Constant trực tiếp trong các graph làm dữ kiện dễ audit. Các ca đổi Gain hoặc Alpha thực hiện trên bản sao có hậu tố CaseId; không âm thầm sửa baseline rồi dùng cùng Revision.

### 4.2. Mesh nguồn có thể dựng từ tọa độ

Đơn vị dưới đây là cm sau khi vào Unreal. Tạo một quad ở mặt phẳng X=0; nó không phải cube bị làm mỏng. Nếu dùng DCC, lưu nguồn, xuất/import với tỉ lệ đã kiểm. Nếu dùng Modeling Mode, vẫn phải audit cùng tọa độ, UV, winding và số tam giác. Công cụ tạo không thay hợp đồng.

| Vertex | Local XYZ | UV0 |
|---|---|---|
| P0 | (0,-100,0) | (0,1) |
| P1 | (0,100,0) | (1,1) |
| P2 | (0,100,200) | (1,0) |
| P3 | (0,-100,200) | (0,0) |

Hai tam giác có thứ tự P0–P2–P1 và P0–P3–P2. Phép tích có hướng cho normal hình học -X. Phải kiểm công cụ xuất không đảo winding hoặc tạo thêm mặt ngược. Không dùng negative scale trên instance. Pivot ở (0,0,0), giữa mép dưới; local bounds kỳ vọng Min=(0,-100,0), Max=(0,100,200), ngoài dung sai import nhỏ được khai báo trước.

Bốn UV nói rõ V tăng về phía dưới của bảng. Lỗ ở giữa nên không lệ thuộc việc người dùng đoán chữ bị lật; không đưa một texture chữ vào phép thử này. Nhìn mặt sau sẽ đảo trái–phải theo góc nhìn, đó không phải lỗi UV tự động.

SM_BackdropCard dùng cùng cấu trúc quad nhưng Y=-200..200, Z=-100..300; cùng pivot và cùng UV0. Nó phủ rộng hơn card và có vật liệu hai phía. Cả hai mesh chỉ có một slot 0; Nanite tắt, LOD0 giữ nguồn, không tự thêm collision. Ghi số đỉnh nhập thực nếu exporter tách đỉnh; số render vertex không nhất thiết bằng bốn vertex hình học nguồn.

### 4.3. Bố trí level và view

Tạo Empty Level thông thường không World Partition để bài tập không lẫn streaming. Không thêm Pawn, không cần Play. Trong Outliner có đúng một Actor Card và một Actor Backdrop đang xét. Card tại origin, rotation=(0,0,0), scale=(1,1,1); component không override bằng material ngoài ca.

| ViewId | Camera XYZ | Hướng nhìn | Backdrop X |
|---|---|---|---|
| F | (-600,0,100) | +X, tâm (0,0,100) | +80 |
| B | (600,0,100) | -X, tâm (0,0,100) | -80 |
| O | (-500,-400,140) | Tới (0,0,100) | +80 |

Dùng CameraActor thông thường, FOV=50 độ, aspect ratio=16:9. View O có yaw xấp xỉ 38,66 độ và pitch xấp xỉ -3,57 độ; giá trị cuối phải được đọc lại từ camera đang dùng. Đây là góc hình học, không phải kết quả đã render. Giữ cùng resolution preview 1280×720 khi thu bộ ảnh nền; nếu thiết bị không cho đúng, ghi actual và tạo revision mới cho toàn bộ bộ so.

Khi đổi sang B, **di chuyển chính Backdrop về X=-80** rồi đọc lại; không để backdrop cũ ở +80. Nếu để nó giữa camera B và Card, background Opaque sẽ che mẫu và tạo một kết luận culling giả. Khi trở lại F/O, trả backdrop về +80. Y và Z của backdrop luôn bằng 0; không đổi scale hoặc material.

Không có một “camera đang chọn” mặc định đáng tin. Chốt pilot đúng CameraActor trong Editor, đọc transform/FOV và lưu ViewId. Không lấy ảnh perspective viewport tự do rồi gắn nhãn F vì gần giống. Thoát pilot trước khi chỉnh layout để tránh vô tình thay camera.

### 4.4. Ánh sáng và các điều kiện chung

Phòng thử không dùng sky có hoạt ảnh, fog, thời tiết, reflection capture chưa kiểm hoặc post-process từ template. Tạo một Point Light Movable ở (-300,-250,350), màu trắng, 2.000 lumen, Attenuation Radius=2.000 cm; shadow tắt cho fixture đối chứng nhận sáng cơ bản. Các số này là đầu vào thử, không là dự báo luminance.

Tạo hai trạng thái ánh sáng:

- **K_ON:** Point Light visible, intensity đúng manifest.
- **K_OFF:** cùng light nhưng visibility tắt, không tạo một light khác.

Không xoay light theo camera. Cặp F/B kiểm hướng mặt trước bằng Unlit; cặp K_ON/K_OFF kiểm nhận sáng ở cùng view F. Nếu đồng thời đổi view và light thì không còn biết ảnh khác vì nguồn nào.

Đặt Dynamic Global Illumination Method=None và Reflection Method=None trong bản thử để giảm đường bù ánh sáng. Ghi setting hiệu lực và cảnh báo/restart nếu engine yêu cầu; không tuyên bố đó là lựa chọn production. Không có bake static lighting. Nếu renderer đang dùng không hỗ trợ cấu hình đã chốt, đánh QualificationBlocked trước, không tự đổi giữa chừng.

Trong một Post Process Volume Unbound, khóa exposure bằng một thiết lập Manual được đọc lại đầy đủ; tắt Apply Physical Camera Exposure cho bộ nền và để Exposure Compensation=0. Lưu screenshot Details của phiên bản đang dùng. Các override về exposure của camera phải trống hoặc cùng chính sách. Không có keyframe hay Local Exposure điều chỉnh riêng giữa ảnh.

Nếu K_ON làm phần lit quá tối hoặc bị cắt trắng, dừng ở bước qualification: sửa một giá trị chung của light/exposure cho **cả bộ**, ghi EnvironmentRevision mới rồi chốt lại trước các ca. Không giữ R01 cho một nửa ảnh và R02 cho nửa còn lại. Bài chỉ yêu cầu phản hồi có thể so và vùng ảnh phân biệt được; không đặt oracle pixel tuyệt đối theo 2.000 lumen.

[Epic Auto Exposure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6) giúp đối chiếu các mục exposure trong phiên bản. Khóa exposure ở đây là kiểm soát phép so, không phải hiệu chuẩn màn hình hay bảo đảm mọi người nhìn cùng màu.

### 4.5. Vì sao chọn thiết kế này?

| Lựa chọn | Lý do trong artifact | Đánh đổi và ngoại lệ |
|---|---|---|
| Một card cho mọi mẫu | Cô lập vật liệu khỏi mesh | Không đại diện cho kính dày hoặc vật cong |
| Màu hằng và mask toán học | Không lẫn import/sRGB/compression ảnh | Chưa nghiệm thu texture production |
| Backdrop duy nhất đổi vị trí có quy tắc | Có nền phía sau ở cả F/B mà không che mẫu | Phải audit transform mỗi lần đổi view |
| Lit view cho cả Default Lit lẫn Unlit | Không nhầm mode của viewport với model của material | Không dùng viewport Unlit làm ảnh kết quả |
| Cặp một/hai phía độc lập | Một checkbox là biến của cặp | Tăng số asset phải kiểm đồng nhất |
| Mặt nạ có vùng nội thất rõ | Có oracle tại UV cách xa cạnh | Không mô tả chất lượng anti-aliasing ở biên |
| Material chẩn đoán mặt riêng | Xác nhận hướng trước khi đọc shading | Ảnh proof không được thay ảnh vật liệu thật |

Đầu ra hoàn chỉnh cần bàn giao gồm nguồn mesh, mười graph, level, manifest môi trường, bộ ảnh có CaseId, bảng quan sát và quyết định cho ba đồ vật ban đầu. Nếu thiếu một phần, người nhận phải biết đang thiếu source, cấu hình hay bằng chứng, không chỉ nhận một file “material final”.

### 4.6. Phiếu quyết định đầu-cuối cho lượt bàn giao đầu tiên

Đây là **mẫu điền từ đặc tả**, chưa phải biên bản chạy Unreal. Đầu vào là ba brief ở đầu bài, quad và graph đã định nghĩa; đầu ra là quyết định ứng viên cùng điều kiện được phép dùng nó. Không điền ảnh minh họa của tài liệu Epic vào cột evidence của dự án.

| Hạng mục và yêu cầu | Quyết định ứng viên | Đối chứng cần thu | Giới hạn phải giữ trên phiếu |
|---|---|---|---|
| Biển tường kín, chỉ đọc từ phía phòng, nhận ánh sáng phòng | Surface / Opaque / Default Lit / một phía; bắt đầu từ OL1 | C03 để xác minh mặt; C05 để kiểm phủ; C16 trên baseline OL2 chỉ để đối chiếu nhánh nhận sáng | Chữ thật chưa được kiểm; mặt sau ngoài brief, không được tự kết luận đã đọc được |
| Dải trang trí phẳng, tâm là lỗ, phần giấy kín, xem từ hai phía | Surface / Masked / Default Lit / hai phía; bắt đầu từ ML2 | C09–C12 để tách mặt nạ nhị phân khỏi lớp mờ; C10 kiểm lại phía B | Chưa duyệt chữ mặt sau, viền texture hay độ dày; không thêm Cloth để thay các phép kiểm này |
| Lớp nhựa minh họa trước nhãn, cần nhìn nền qua phần màu | Surface / Translucent; TU2 chỉ dùng cô lập coverage, TL2 là ứng viên nhận sáng có qualification riêng | C13/C14 cho alpha; C17 cho nhánh lit nếu khả dụng; bổ sung phép kiểm đọc nhãn thật | Chưa phải kính sản phẩm, chưa duyệt tint/reflection, nhiều lớp hoặc nền tảng đích |

Ví dụ ghi phiếu cho dải trang trí: RequirementId=DECOR-HOLE, Candidate=ML2, SourceRevision=SC-R01 dự kiến, RequiredCases=C09/C10/C11/C12. EvidenceReference=NONE, SourceReady=NEEDS_VERIFICATION, VisualQualified=NOT RUN, ProductAccepted=NOT TESTED, PerformanceQualified=NOT MEASURED. Cột “dự kiến” chỉ dẫn người dựng thu gì; không được diễn giải thành đã có các asset hoặc ca đạt.

**Ngoại lệ làm mở lại quyết định:** nếu người duyệt đổi yêu cầu từ “lỗ trống” sang “lớp màu bán trong ở cùng vùng”, lưu brief mới và tạo ứng viên mới; không lén sửa clip của ML2 rồi giữ nguyên biên bản. Giữ SC-R01 làm nguồn đối chiếu, ghi revision thay thế, chọn lại pin/graph cho hợp đồng mới và chạy các ca tương ứng. Nếu chỉ thay câu chữ brief mà vẫn dùng ảnh cũ, phiếu không còn chứng minh đúng yêu cầu hiện tại.

Người nhận hoàn tất vòng bàn giao bằng việc đối chiếu inventory, dựng hoặc mở lại nguồn, thu evidence theo revision, rồi ký riêng từng cổng. Phiếu có thể được bàn giao khi còn NOT RUN nếu ghi rõ người phụ trách bước tiếp theo; không có nghĩa vật liệu đã sẵn sàng đưa vào triển lãm.

## 5. Dựng graph nguồn và xác minh mặt

Các công thức dưới đây là recipe Material Editor, không phải mã HLSL đã compile. Mỗi tên ngắn như U, H hoặc C là nhãn dây do người dựng đặt trong comment. Bài không yêu cầu tạo một node có tên tùy ý rồi giả định engine biết nó.

### 5.1. Màu hằng và graph Opaque

Đặt C=(0,20; 0,45; 0,70) theo thứ tự RGB tuyến tính, alpha không dùng. Nhập vào trường số của Constant3Vector, không chọn một mã sRGB hex rồi coi số tự giống nhau. Roughness=0,60; Metallic=0; Specular=0,50. Không nối Normal, WPO, PDO, AO tùy chỉnh hoặc Emissive ở các bản lit.

Tạo M_SC_OL1: Surface/Opaque/Default Lit, Two Sided=false. Nối C→Base Color, ba Constant tương ứng vào Roughness/Metallic/Specular. Apply, Save, đọc lỗi compile nếu có. Không ký “compiled” từ việc đã bấm nút; chờ trạng thái công cụ và lưu lỗi thực.

Duplicate thành M_SC_OL2, chỉ đổi Two Sided=true. Dùng diff bằng checklist hai ảnh Details và graph để bảo đảm không có thay đổi màu, roughness hoặc usage vô tình. Cặp này là một phía/hai phía trong cùng mô hình, chưa là phép so Lit/Unlit.

Tạo M_SC_OU1: Surface/Opaque/Unlit, Two Sided=false, C→Emissive Color. Các pin không còn được dùng không cần cố nối. Duplicate thành M_SC_OU2, chỉ đổi Two Sided=true. Unlit của Material không đổi view mode của Editor: vẫn thu ảnh trong Lit viewport.

### 5.2. Graph FaceProof

Tạo M_SC_FaceProof: Surface/Opaque/Unlit/Two Sided=true. Thêm TwoSidedSign, Saturate và LinearInterpolate. Đặt màu A=(0,05;0,20;0,80), B=(0,80;0,25;0,03). Nối:

```text
TwoSidedSign → Saturate → Lerp.Alpha
BlueBack    → Lerp.A
OrangeFront → Lerp.B
Lerp.Output → Emissive Color
```

Theo định nghĩa dấu mặt của [Constant Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/constant-material-expressions-in-unreal-engine?application_version=5.6), graph này chọn hai đầu màu cho hai phía. Không cần nhân Normal hoặc thay winding để làm nó hoạt động.

Gán vào Card, đặt backdrop theo F, thu ảnh proof F; đổi sang B và di chuyển backdrop đúng bảng, thu proof B. Theo nguồn normal -X, F là phía front. Nếu màu bị đảo, ghi FaceProofMismatch rồi kiểm winding, negative scale và asset đang gán. Không sửa tên F/B để ảnh khớp oracle.

Màu cuối qua pipeline hiển thị không buộc trùng C3Vector tuyệt đối. Tiêu chí là phân biệt được màu front/back đã khai báo và có đúng thứ tự, không đọc RGB ảnh rồi báo ánh sáng thay đổi dấu mặt. Nếu hai màu quá khó phân biệt trên màn hình cụ thể, ghi limit trước khi thay một bộ màu chẩn đoán mới.

### 5.3. Nền caro không phụ thuộc light

M_SC_Backdrop: Surface/Opaque/Unlit/Two Sided=true. Lấy TextureCoordinate index0, ComponentMask R ra U và G ra V. Lập dây số:

```text
I = Floor(U × 4)
J = Floor(V × 4)
Parity = Frac((I + J) × 0.5) × 2
BackdropColor = Lerp((0.04,0.04,0.04),(0.60,0.60,0.60),Parity)
BackdropColor → Emissive Color
```

Trong miền nội thất mỗi ô, Parity là 0 hoặc 1. Không dùng đường đúng mép ô để đánh giá alpha. Lấy ảnh nền **không có Card** ở F và B như control để chứng minh backdrop thực sự hiện và không bị template che.

Nền là một đối tượng có thể bị che, không là layer UI. Card opaque ở trước nó phải che phần nội thất của hình chiếu, còn vùng ngoài card vẫn thấy caro. Ghi rõ khi Card tạm bị ẩn cho control; sau đó phục hồi visibility và kiểm lại, không để một ca “thành công” chỉ vì đối tượng cần kiểm đang tắt.

### 5.4. Cổng nguồn trước các phép so

Đủ bốn điều mới đi tiếp: đúng mesh và một slot; FaceProof phân biệt đúng phía; backdrop hiện ở đúng vị trí; các graph Opaque không có lỗi chưa xử lý. Nếu chưa thực hiện, trạng thái cổng là NOT RUN. Nếu đã thử nhưng chưa giải thích được khác biệt, dùng INCONCLUSIVE cùng dữ kiện, không nhảy tới “Two Sided lỗi”.

## 6. Mặt nạ nhị phân và graph bán trong

Phần này giữ nguyên C, mesh, UV, nền và view; chỉ tạo các đường vật liệu đã định nghĩa. Không thêm một Alpha Texture để “thử xem khác không”, vì như vậy sẽ xuất hiện một nguồn dữ liệu ngoài oracle.

### 6.1. Tạo cửa sổ giữa bằng UV

Cửa sổ thiết kế có U từ 0,30 tới 0,70 và V từ 0,25 tới 0,75. Các điểm dùng nghiệm thu nằm xa biên. Diện tích UV nội thất cửa sổ là 0,40×0,50=0,20; phần ngoài là 0,80. Đây là tỉ lệ diện tích UV của quad đều, không phải dự đoán 20% pixel cả ảnh.

Thêm TextureCoordinate index0, lấy U và V như nền. Dùng bốn node If, ghi rõ ba đầu ra, không dựa vào một pin mặc định không thấy trong ảnh:

| Nhãn | A | B | A>B | A=B | A<B |
|---|---|---|---|---|---|
| ULow | U | 0,30 | 1 | 1 | 0 |
| UHigh | U | 0,70 | 0 | 1 | 1 |
| VLow | V | 0,25 | 1 | 1 | 0 |
| VHigh | V | 0,75 | 0 | 1 | 1 |

Equals Threshold=0,0001 cho cả bốn. Nhân ULow×UHigh×VLow×VHigh thành H; lấy OneMinus(H) thành W. H biểu diễn cửa sổ, W biểu diễn phần bảng còn lại. Các phép Multiply/OneMinus/If dùng theo [Math Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/math-material-expressions-in-unreal-engine?application_version=5.6).

Không gọi vùng sai số của If là một đường cắt hình học chính xác vô hạn. Ranh giới trong ảnh còn có sampling và anti-aliasing; tiêu chí số học của bảng sau không đặt tại ngưỡng. Nếu sau này dùng mask ảnh có mip, phải có bộ kiểm khác.

| Probe UV | H dự kiến | W dự kiến | Vai trò |
|---|---:|---:|---|
| (0,10;0,50) | 0 | 1 | Dải bên trái |
| (0,50;0,10) | 0 | 1 | Dải phía trên |
| (0,50;0,50) | 1 | 0 | Chính giữa cửa sổ |
| (0,90;0,50) | 0 | 1 | Dải bên phải |
| (0,50;0,90) | 0 | 1 | Dải phía dưới |

Thêm Material chẩn đoán tạm bằng một **bản sao CaseId** của OU2 nếu cần xem W bằng Emissive xám. Nó không thuộc mười asset baseline và phải ghi inventory riêng. Trắng ở ngoài, đen ở giữa mới chứng minh graph output theo UV đang nhìn; chưa chứng minh pixel bị discard. Không lấy ảnh grayscale này thay ca Masked.

### 6.2. Hai graph Masked

Tạo M_SC_ML2 từ OL2. Đổi Blend Mode=Masked, giữ Default Lit và Two Sided=true. Opacity Mask Clip Value=0,50. Nối W→Opacity Mask. Không nối Opacity. Lưu lại trước khi gán vào Card.

Tạo M_SC_MU2 từ OU2, đổi Blend Mode=Masked, cùng ngưỡng 0,50, W→Opacity Mask. C→Emissive giữ nguyên. Ngoài khác biệt mô hình nhận sáng và các pin màu tương ứng, hai graph dùng cùng mặt nạ.

Để kiểm rõ sự khác nhau giữa số mask và độ trong, tạo bản sao ML2_CaseGain035 rồi nối Multiply(W,0,35) vào Opacity Mask, không sửa ngưỡng. Điểm ở ngoài cửa sổ cho 0,35, nhỏ hơn 0,50; trung tâm cho 0. Hợp đồng dự kiến là không còn nội thất card tại cả năm probe. Viền ảnh không nằm trong oracle ấy.

Phục hồi Card về ML2 baseline sau ca. Không thay Opacity Mask Clip Value trong lúc thu một chuỗi ảnh rồi gọi đó là thay Gain. Một thuộc tính cấu hình và một số graph là hai biến; cần ghi riêng dù có thể đạt ảnh gần nhau.

### 6.3. Hai graph Translucent

Tạo M_SC_TU2 từ OU2. Đổi Blend Mode=Translucent, giữ Unlit và Two Sided=true. C→Emissive Color. Nối Multiply(W,0,35)→Opacity. Phần bảng ngoài cửa sổ có Alpha=0,35; giữa cửa sổ có Alpha=0. Không nối Opacity Mask, không dùng refraction, PDO hoặc depth fade.

Tạo M_SC_TL2 từ OL2. Đổi Blend Mode=Translucent, giữ Default Lit/Two Sided=true; chọn Translucency Lighting Mode=Surface TranslucencyVolume. C/Roughness/Metallic/Specular giữ cùng giá trị nguồn; Multiply(W,0,35)→Opacity. Không thêm Cubemap giả vào Base Color để cứu một highlight thiếu trong phép đối chứng.

Hai graph này là **bảng phủ màu để học quy tắc**, không là bộ kính production. Cổng nghiệm thu của TL2 là đúng cấu hình, graph hợp lệ và quan sát có ghi điều kiện. Không bắt TL2 phải có cùng độ sáng với OL2 hoặc phải tái tạo mọi reflection của bề mặt đặc.

Nếu mục Lighting Mode, pin hay tổ hợp Shading Model không xuất hiện như mô tả trong phiên bản/renderer hiện dùng, giữ TL2=QUALIFICATION_BLOCKED với ảnh Details và lỗi cụ thể. Các cặp Opaque/Masked vẫn có thể kiểm độc lập. Không chọn một tên gần giống rồi ghi mọi ca đã chạy đúng bài.

### 6.4. Oracle alpha chỉ giải câu hỏi giới hạn

Một phép pha tuyến tính lý tưởng có thể dùng để tự kiểm ý nghĩa Alpha, nhưng không thay renderer. Với một kênh nguồn S=0,20 và nền D=0,60:

| Alpha giả định | S×Alpha + D×(1−Alpha) |
|---|---:|
| 0 | 0,60 |
| 0,35 | 0,46 |
| 0,65 | 0,34 |
| 1 | 0,20 |

Bảng là số dựng trong miền tuyến tính. Nó cho thấy kết quả nằm giữa hai đầu trong mô hình đơn giản; không có lời hứa rằng màn hình UE sẽ xuất đúng RGB=0,46. Ở nhiều kênh, lighting, exposure, tone mapping và phản xạ khiến việc đọc pixel cần protocol riêng.

Tại tâm W=0, Alpha=0 cho cả bản Translucent. Ở bốn probe còn lại, Alpha=0,35. Bản Masked Gain035 lại bị loại theo ngưỡng. Cùng số 0,35, khác ý nghĩa đường vào và khác quy tắc. Nếu người học giải thích được sự khác biệt mà chưa chạy, chỉ ghi LogicOracleChecked; runtime vẫn NOT RUN.

### 6.5. Kính mỏng là nhánh qualification riêng

Khi yêu cầu thật sự là tấm kính tint, lập asset ứng viên mới, không đổi TL2 baseline. Theo tài liệu Lit Translucency đã dẫn, tổ hợp Thin Translucent có Blend Mode=Translucent, Shading Model=Thin Translucent và Lighting Mode=Surface ForwardShading; có output riêng cho màu truyền qua.

Bài này không ấn định một bộ tham số kính hoàn chỉnh vì chưa chốt yêu cầu phản xạ, độ dày, môi trường và renderer đích. Người dựng phải ghi source graph, input khả dụng và kết quả riêng. Ký được “cấu hình ứng viên Thin Translucent đúng tài liệu” khác “kính đã đạt”. Không tăng Refraction tùy tiện ở TL2 rồi coi là đã thay thế nhánh ấy.

Không dùng lỗi reflection của một đường ánh sáng để kết luận Blend Mode sai toàn bộ. Ngược lại, có thấy highlight không chứng minh tint, sorting và backface đều đúng. Ba câu hỏi phải giữ riêng trong report.

## 7. Một lượt kiểm hoàn chỉnh trong Editor

Artifact không có một nút tự phán “đạt”. Người dựng đóng vai bộ điều phối hữu hạn: chuẩn bị một ca, đọc lại nguồn, chụp ảnh, ghi kết quả và phục hồi. Điều này tránh tạo một Blueprint phức tạp chỉ để đổi vật liệu trong bài học về Material.

### 7.1. Manifest có trường bắt buộc

Mỗi bộ nguồn lưu một phiếu, ví dụ SC-R01. Trường text tự khai phải ghi là Declared, không gọi là getter đã xác nhận. Ảnh Details và graph dùng để đối chiếu cấu hình thực.

```text
SourceRevision, EnvironmentRevision, EngineVersion, Platform, RHI
Renderer, MaterialWorkflow, TargetQualification
CardMesh, TriangleWindingAudit, UV0Audit, CardTransform
MaterialPath, MaterialSavedState, CompileStatus
Domain, BlendMode, ShadingModel, TwoSided, LightingMode
MaskGraphRevision, ClipValue, MaskGain, AlphaScale
ViewId, CameraPath, CameraTransform, FOV, ActualResolution
BackdropTransform, BackdropMaterial, BackdropVisible
LightPreset, PointLightTransform, Intensity, ExposureEvidence
CaseId, AttemptId, Expected, Observed, Result, EvidenceReference
ConfigResult, CoverageResult, FaceResult, LightingResult
SortingResult, ReadabilityResult, CostResult, Unknowns
```

MaterialWorkflow ghi Conventional Surface; nếu Substrate đang bật và thay schema, không gán nhãn này khi chưa kiểm. TargetQualification ghi editor desktop đang quan sát; chưa cook lên thiết bị khác thì trường đích vẫn UNKNOWN hoặc NOT RUN.

Không nhập 0 vào trường chưa đo. Ví dụ CostResult=NOT MEASURED và GPUms=UNKNOWN không tương đương GPUms=0. Tương tự “ảnh chưa chụp” không bằng “card hoàn toàn trong”.

### 7.2. PrepareCase: làm rõ trước khi tạo bằng chứng

1. Đóng các Material Editor đang sửa để tránh quên asset chưa Save; mở lại đúng asset ca rồi audit trạng thái.
2. Chọn Card, kiểm mesh/slot/material ở component thực. Một Material thumbnail đúng không xác nhận level đang dùng nó.
3. Kiểm Card transform và visibility; không negative scale. Không có bản copy Card bị ẩn trong selection nhưng vẫn render.
4. Đặt ViewId, FOV và backdrop theo bảng. Mỗi lần B↔F/O đều đọc lại X của backdrop.
5. Đặt LightPreset; kiểm nguồn ánh sáng khác không tồn tại hoặc bị tắt đúng manifest.
6. Chốt actual resolution, Lit viewport, post-process/exposure chung; không có viewmode debug còn mở từ ca trước.
7. Ghi AttemptId mới. Nếu bất kỳ guard nguồn sai, ghi PrepareRejected và reason, chưa có Observed của ca render.

AttemptId là mã trong phiếu do người dựng cấp, không phải sự kiện engine. Không tính một lượt PrepareRejected là một lần renderer đã thất bại. Sau khi sửa nguồn, tạo attempt mới thay vì xóa dấu vết của lần từ chối.

Nếu compile có warning, lưu thông báo và đánh giá phạm vi. Chưa biết ảnh có dùng fallback/default material hay shader mới thì dừng. Không chụp ngay khi shader vẫn đang biên dịch rồi trình bày màu xám tạm là tính chất vật liệu.

### 7.3. CaptureCase và đọc đối chứng

Thu ít nhất hai loại ảnh khác nhau: **ảnh cấu hình** cho thấy asset/Details/graph cần thiết; **ảnh kết quả sạch** từ view đã chốt, không gizmo hay selection outline. Liên kết bằng CaseId/AttemptId và revision, không bằng trí nhớ “ảnh này chắc là bản mới”.

Giữ khoảng chờ công cụ ổn định nhất quán trước khi chụp; nếu engine chưa xong compilation hoặc view đang thay đổi thì ghi Waiting, không đặt một thời gian chờ bằng giây như bằng chứng tuyệt đối hoàn tất. Với fixture Editor-only, xác nhận của UI và mắt người là nguồn quan sát, không giả lập callback.

Đọc kết quả theo thứ tự: background có hợp lệ không → đúng phía mặt chưa → coverage có đúng năm vùng không → ánh sáng có được cô lập không → còn lỗi sorting hoặc màn hình không. Thứ tự này giúp tránh diễn giải một card bị background che thành lỗi Opacity.

Không đi lấy màu trung bình toàn ảnh để chấm mask. Vùng ngoài card, độ rộng lỗ và phối cảnh làm mẫu số khác nhau. Nếu cần đánh giá vùng, ghi các điểm UV đã ánh xạ lên ảnh đủ rõ và tránh biên. Không vẽ một marker đè lên pixel cần quan sát rồi coi marker là vật liệu.

### 7.4. FinishCase và phục hồi

Mỗi attempt có một kết luận kỹ thuật riêng: PASS theo tiêu chí của ca, FAIL khi có bằng chứng trái hợp đồng, INCONCLUSIVE khi dữ kiện chưa phân biệt được, NOT RUN khi chưa thực hiện. Không cộng điểm tổng để bù một ca mặt sau thất bại bằng ba ca mặt trước đúng.

Sau ca có bản sao thử, gán lại material baseline, trả light/view/backdrop về preset khai báo và lưu ca biến thể riêng. Không xóa asset lỗi trước khi giữ record tối thiểu cần giải thích. Không để phiên ca trước sửa file nguồn dùng chung mà không tăng revision.

Kết thúc buổi thử không đồng nghĩa mọi asset đã qualified. Đóng pilot camera, tắt các actor tạm, lưu level/graph baseline và ghi những cổng chưa thực hiện. Artifact bàn giao được ngay như một **đặc tả chưa chạy**, miễn trạng thái trung thực; không cần biến NOT RUN thành PASS để hoàn thành tài liệu.

### 7.5. Các nhóm bằng chứng không thay nhau

Một ảnh Material Details có thể xác nhận cấu hình khai báo; không chứng minh frame cuối dùng đúng shader. Một ảnh clean có thể cho thấy vùng nền; không xác nhận asset được Save. Một trace GPU nếu sau này thu được có thể giúp đọc chi phí của một scene; không tự chứng minh chữ mặt sau dễ đọc.

Vì vậy quyết định cuối cần các trường tách riêng. Ví dụ ConfigResult=PASS, CoverageResult=PASS, ReadabilityResult=NOT TESTED và CostResult=NOT MEASURED là một kết quả hợp lệ. Gọi chung “material PASS” làm mất thông tin mà người tích hợp cần.

## 8. Chương trình đối chứng và tiêu chí nghiệm thu

Mục tiêu không phải chụp mười material đẹp nhất. Mục tiêu là tách từng giả thuyết. Các ca dưới đây dùng cùng fixture, cùng revision và các điểm UV nằm xa đường biên. Trong bảng, “kỳ vọng” là tiêu chí để người học kiểm, **không phải kết quả đã quan sát**.

### 8.1. Ca nguồn, hướng mặt và phủ hình

| CaseId | Chuẩn bị cụ thể | Điều phải kiểm | Bằng chứng tối thiểu |
|---|---|---|---|
| C01 | F, backdrop +80, Card hidden | Nền caro tồn tại, không bị clipping hoặc actor lạ che | Ảnh cấu hình và ảnh nền sạch |
| C02 | B, backdrop -80, Card hidden | Đối chứng nền hợp lệ ở phía B | Hai ảnh như C01, không tái dùng ảnh F |
| C03 | FaceProof, F, Card visible | Nhìn mặt trước đúng màu nhánh front đã thiết kế | Hướng mesh, graph và ảnh sạch |
| C04 | FaceProof, B | Nhìn mặt sau đúng nhánh back; không phải một quad thứ hai | Outliner, TwoSidedSign graph và ảnh B |
| C05 | OL1, F, K_ON | Card tồn tại ở phía trước; không có lỗ giữa | Assignment, mode và ảnh F |
| C06 | OL1, B, K_ON | Mặt sau không được vẽ; nền đối chứng vẫn hợp lệ | Ảnh B ghép với C02 cùng revision |
| C07 | OL2, B, K_ON | Có mặt sau; độ sáng không dùng làm bằng chứng nhận diện mặt | Assignment, Two Sided và ảnh B |
| C08 | OU1 rồi OU2, cùng B | Khác biệt vắng/có card theo thuộc tính hai phía được cô lập khỏi ánh sáng | Hai attempt, chỉ khác material được chỉ định |
| C09 | MU2, F | Năm probe có W=1,1,0,1,1: tâm là nền, bốn probe còn lại có bề mặt | Graph, bảng probe và ảnh sạch |
| C10 | MU2, B | Quy tắc lỗ giữ đúng ở mặt sau; đổi hướng nhìn không đổi H của mesh | Cặp F/B cùng source revision |
| C11 | ML2, F, K_ON | Coverage trùng MU2 ở năm probe, dù kết quả nhận sáng có thể khác | Hai ảnh cùng view và phiếu coverage |
| C12 | Bản sao Gain035 của ML2, F | W×0,35 thấp hơn clip 0,5 tại mọi probe; không diễn giải thành nhạt 35% | Graph biến thể, clip và ảnh đối chứng nền |

Để C06 đạt, không đủ viết “không thấy gì”. C01/C02 phải chứng minh ảnh nền không phải ảnh đen hoặc backdrop đứng sai bên. Để C09 đạt, không cần pixel biên trùng tuyệt đối; cần phân biệt được năm vùng đã chốt. Nếu camera không cho phép nhận diện các vùng, kết luận INCONCLUSIVE và sửa thiết kế phép thử có revision, không suy đoán.

C07 không đặt chuẩn “mặt sau sáng y như mặt trước”. Cặp này chỉ kiểm khả năng vẽ phía sau. Phép thử phản ứng ánh sáng có điều kiện riêng; hình học không có độ dày và light vẫn đứng nguyên ở một phía. Bắt hai ảnh bằng nhau trong điều kiện đó là đặt sai yêu cầu.

### 8.2. Ca bán trong, nhận sáng và tính lặp lại

| CaseId | Chuẩn bị cụ thể | Điều phải kiểm | Khi chưa đủ dữ kiện |
|---|---|---|---|
| C13 | TU2, F, Alpha=0,35 | Tâm W=0 giữ đường nhìn nền; vùng W=1 trộn bề mặt với nền | Chưa nhìn rõ caro: INCONCLUSIVE, không tự gọi Opaque |
| C14 | Bản sao TU2 Alpha=0,65, cùng F | Mức đóng góp bề mặt khác C13 theo chiều hợp lý; không đòi pixel sRGB bằng công thức tuyến tính | Exposure hoặc source khác: PrepareRejected |
| C15 | OU2, F, K_ON rồi K_OFF | Màu nguồn Unlit không nhận trực tiếp ánh sáng qua Base Color; cô lập cùng graph, view và exposure | Không kết luận nó không bao giờ tham gia mọi đường chiếu sáng |
| C16 | OL2, F, K_ON rồi K_OFF | Có đối chứng cho phản ứng nhận sáng khi light khả dụng và không clipping | Thiếu phân biệt ảnh: kiểm nguồn rồi INCONCLUSIVE |
| C17 | TL2, F, hai light preset | Xác nhận được đường translucent lit đã khai báo; không so trực tiếp toàn ảnh với Unlit để chấm “đúng kính” | Không compile/hỗ trợ: QUALIFICATION_BLOCKED |
| C18 | OL2, MU2, TU2 lần lượt ở O | Phân biệt coverage, mép và nền ở góc xiên; ghi rõ không có độ dày | Không biến mất mép thành bằng chứng vật liệu có thickness |
| C19 | Cố ý đặt backdrop +80 khi PrepareCase B | Guard phải phát hiện backdrop nằm sai bên và từ chối chuẩn bị | Không render lỗi có chủ ý rồi tính là renderer FAIL |
| C20 | Save, mở lại level và ba graph đại diện | Asset, slot, cấu hình và revision vẫn đối chiếu được; lặp C03, C09, C13 thành attempt mới | Mất nguồn hoặc sai assignment: không dùng ảnh cũ thay |

C13/C14 chỉ kiểm một tấm; C17 chưa nghiệm thu kính sản phẩm. Nếu C15/C16 không phân biệt được ảnh, kiểm normal, light và exposure trước. C20 kiểm nguồn đã lưu, không chứng minh mọi renderer.

### 8.3. Cổng bàn giao

Giữ bốn quyết định độc lập:

- **SourceReady:** đủ mesh, graph, level và revision để dựng lại.
- **VisualQualified:** phạm vi hình ảnh có ca đạt, kèm view và renderer.
- **ProductAccepted:** nhu cầu sản phẩm được duyệt, chẳng hạn chữ đọc xuôi hai mặt.
- **PerformanceQualified:** có phép đo riêng trên nền tảng/cảnh đích.

NOT RUN không là FAIL nhưng cũng không là PASS. Không lấy trung bình các ca để che lỗi mặt sau. Tài liệu hiện chỉ là đặc tả cần người dựng xác minh; không cổng nào được tự tuyên bố đạt, chi phí vẫn NOT MEASURED.

## 9. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm | Hệ quả nếu bỏ qua | Bước sửa có bằng chứng |
|---|---|---|---|
| Alpha đổi nhưng hình kín | Blend/pin đang hiệu lực hoặc actor dùng asset khác | Bù màu sai thay vì sửa coverage | Đọc assignment, graph và chạy năm probe |
| Mask 0,35 không mờ | Giá trị vẫn thấp hơn clip 0,5 | Chỉnh Emissive vô ích | Chạy C12, chọn lại hợp đồng nhị phân hay liên tục |
| Bật Two Sided vẫn mất hình | Backdrop sai bên, visibility, override hoặc mesh bị đảo | Chẩn đoán nhầm culling | Chạy C02/C04 trước khi sửa shader |
| Mặt sau tối | Lit không nhận sáng như người xem mong | Nhầm “tối” với “không vẽ” | Tách FaceProof khỏi phép kiểm light |
| Chữ mặt sau bị đảo | Một bề mặt nhìn từ sau, không phải hai bản in | Duyệt sai khả năng đọc | Lập yêu cầu nội dung hai mặt/UV/mesh riêng |
| Mép không có thành bên | Quad không có thickness | Checkbox bị dùng thay hình học | Kiểm silhouette ở O; sửa geometry nếu brief cần |
| PNG nên dùng Translucent | Chọn theo định dạng thay vì hành vi | Coverage không đúng yêu cầu | Bỏ texture khỏi phép thử, quyết định nhị phân/liên tục trước |
| Unlit làm ảnh luôn nổi | Dùng Emissive che lỗi bố trí light | Mất phản ứng ánh sáng của sản phẩm | Duyệt riêng art tự hiển thị và art nhận sáng |
| Swatch trong nên gọi kính đạt | Chưa kiểm truyền màu, phản xạ và renderer | Bàn giao rủi ro dưới nhãn hoàn chỉnh | Mở nhánh kính mỏng với hợp đồng và ca riêng |
| Hai ảnh khác nhau khó giải thích | Đổi đồng thời view, exposure, C hoặc backdrop | Không tách được nguyên nhân | Phục hồi revision, mỗi đối chứng một biến |
| Một lớp đúng nên cho nhiều lớp đạt | Fixture không có lớp giao cắt | Bỏ sót sorting ở cảnh thật | Ghi OUT OF SCOPE, lập fixture nhiều lớp riêng |
| Khẳng định “đắt gấp đôi” | Suy từ Two Sided hoặc số node | Số liệu không có phép đo | Giữ NOT MEASURED, mô tả nguy cơ thay vì bịa mili giây |

Khi khoanh vùng, ưu tiên điều kiện nguồn trước tham số thẩm mỹ. Một graph đẹp không sửa sai assignment; bật Cloth shading không tạo mô phỏng dải vải; thêm geometry ngược không giải thích vì sao proof thất bại. Nếu chưa biết nguyên nhân, giữ INCONCLUSIVE, không thay tên asset thành “Fixed” rồi ngừng kiểm.

Đặc biệt, không “dọn lỗi” bằng cách bỏ record bất lợi. Cặp ảnh khác nguồn có thể hữu ích cho quá trình thiết kế, nhưng không còn là evidence đối chứng. Lưu lý do loại, tạo attempt mới và ghi ai đã đổi revision.

## 10. Áp dụng cho ba hạng mục bảo tàng ảo

**Biển màu cố định gắn tường.** Nếu nó là vật thể thông thường nhận ánh sáng trong phòng, bắt đầu từ Opaque + Default Lit, mặt trước đúng normal. Mặt sau không cần hiện khi không bao giờ thuộc trải nghiệm dự kiến. Đừng bật Two Sided để bù mesh bị xoay ngược. Nếu biển là màn hình minh họa không phụ thuộc light, Opaque + Unlit là một lựa chọn hành vi khác, cần duyệt riêng về độ sáng và khả năng đọc.

**Dải trang trí có lỗ.** Nếu lỗ là khoảng trống và phần giấy còn lại kín, Masked là giả thuyết khởi đầu có thể kiểm. Chọn Default Lit hay Unlit theo việc nó phải phản ứng ánh sáng hay không. Chỉ bật Two Sided khi cả hai phía thật sự được xem; ghi rõ hình ảnh in mặt sau và silhouette là yêu cầu riêng. “Dải trang trí bằng vải” không tự buộc bật Cloth shading hoặc thêm mô phỏng.

**Tấm nhựa/kính trước nhãn trưng bày.** Khi cần thấy nhãn qua lớp phủ, thử Translucent có đối chứng nền; không dùng clip để làm mức truyền liên tục. Swatch của bài đủ dạy phân biệt phủ hình, chưa đủ duyệt kính sản phẩm. Chuyển sang nhánh kính mỏng cần thêm nguồn đầu vào, output, điều kiện ánh sáng và tiêu chí riêng. Đọc nhãn qua kính là một ca người dùng cần được kiểm thực tế, không thể duyệt từ graph.

Một phiếu quyết định ngắn cho hạng mục nên trả lời: requirement nào; chọn domain/blend/shading/facing nào; phương án thay thế nào đã loại và vì sao; ca nào cung cấp evidence; phạm vi nào còn NOT TESTED/NOT MEASURED; ai nhận cổng tiếp theo. Ghi ngoại lệ cụ thể giúp người nhận không diễn giải “đã làm material” thành “đã duyệt mọi renderer”.

Các lựa chọn trên là suy luận thiết kế của bài từ yêu cầu giả định, không phải khuyến nghị áp dụng mọi dự án. Khi brief thay đổi từ biển gắn tường sang bảng cầm hai mặt, hoặc từ nhựa minh họa sang kính cần màu truyền qua, phải mở lại quyết định thay vì giữ nguyên material chỉ vì tên asset chưa đổi.

## 11. Bài thực hành

Năm bài dưới đây độc lập, tăng từ đọc cấu hình tới bàn giao tổng hợp. Mỗi bài dùng một bản sao có revision riêng, không cần đáp án hay file kết quả của bài trước. Nếu chưa có Editor, nộp thiết kế phép kiểm và để kết quả quan sát NOT RUN; không dựng bằng chứng giả.

1. **Đọc graph không đoán tên.** Đầu vào: material tên “ClearGlass”, Domain Surface, Opaque, Unlit; Alpha=0,2 nằm ở một node không nối vào pin hiệu lực. Đầu ra: bảng ba dòng gồm điều cấu hình cho phép suy luận, điều chưa có bằng chứng và một ca kiểm. Ca kiểm phải chỉ rõ assignment, nền nhìn thấy được và dữ kiện nào sẽ bác bỏ kết luận “tên asset khiến nó trong”.
2. **Lỗ hoặc lớp mờ.** Đầu vào: quad có W=1 tại bốn probe ngoài và W=0 tại tâm; brief yêu cầu tâm thấy nền hoàn toàn, bốn vùng ngoài kín. Đầu ra: blend, pin, clip và hai ca phản chứng có kỳ vọng. Sau đó brief đổi thành “thấy nền qua phần ngoài 40%”: ghi một câu hỏi cần làm rõ và quyết định nào phải mở lại, không đổi nghĩa của Opacity Mask thành alpha.
3. **Ca mặt sau mất.** Đầu vào: Card tại X=0, camera B tại X=+600 nhìn về -X, OL2 có Two Sided=true, backdrop vẫn X=+80. Đầu ra: kết luận về điều kiện chuẩn bị hiện tại, thứ tự sửa/thu lại control và bằng chứng phân biệt bị che với culling. Chỉ đổi nguồn có lý do; không đổi đồng thời shading, exposure và mesh.
4. **Biển treo hai mặt.** Đầu vào: brief yêu cầu đọc chữ xuôi từ F lẫn B trên biển bảo tàng ảo; fixture chỉ có quad chung UV và vật liệu FaceProof/OL2. Đầu ra: bảng “đã được fixture bao phủ / chưa được bao phủ”, một phương án bổ sung nội dung hai mặt và ít nhất hai tiêu chí nghiệm thu bằng chữ thật. Không được chỉ trả lời “bật Two Sided”.
5. **Bàn giao trung thực.** Đầu vào: có graph và screenshot Details của TU2 nhưng không có danh mục nguồn đã đọc lại, ảnh clean theo ca, thử chữ nhãn hoặc phép đo trên nền tảng đích. Đầu ra: phiếu bốn cổng SourceReady, VisualQualified, ProductAccepted, PerformanceQualified, lý do cho từng trạng thái và ba gói việc tiếp nhận. Không dùng graph như bằng chứng đã chạy Editor hay đã đo GPU.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**1.** Tên asset không thay đổi blend. Cấu hình khai báo là bề mặt Opaque dùng màu Emissive của Unlit; node Alpha rời không điều khiển coverage. Chưa có bằng chứng assignment trong level hoặc kết quả nhìn xuyên. Ca đề xuất: đọc lại material thực trên Card và graph đã lưu, dùng F với caro ở sau Card, rồi đối chiếu phần nội thất với control Card hidden. Nếu cấu hình đúng nhưng ảnh khác kỳ vọng, ghi dữ kiện và kiểm nguồn trước; chưa gọi nó là kính chỉ vì tên.

**2.** Chọn Masked, W→Opacity Mask, clip 0,5; bốn probe ngoài được giữ, tâm bị loại theo hợp đồng. Ca thứ nhất dùng W chuẩn để phân biệt tâm/nền và vùng ngoài; ca thứ hai dùng bản sao W×0,35, cùng clip, dự kiến cả năm probe bị loại, không “mờ 35%”. Hỏi “40%” là mức đóng góp nền trong mô hình alpha hay cảm nhận nhìn nhãn. Khi yêu cầu là lớp bán trong liên tục, mở lại blend/pin và thiết kế Translucent riêng; không suy alpha tuyệt đối từ một mô tả cảm nhận.

**3.** Ghi PrepareRejected: +80 nằm giữa camera +600 và Card 0, nên nguồn chưa phân biệt được che khuất với loại mặt sau. Di chuyển chính backdrop tới -80, giữ các nguồn chung; thu control nền khi Card hidden, proof phía B, rồi OL2 B theo attempt mới. Nếu control không hợp lệ thì chưa được chấm culling. Không cần sửa shader để bù vị trí của nền.

**4.** Fixture bao phủ hướng mặt, khả năng hiện hai phía và coverage; chưa bao phủ chữ đọc xuôi, hai bản in độc lập hay thành bên. Một phương án là hai mặt geometry/slot/UV có nội dung định hướng riêng, được audit để không có mặt trùng ngoài ý muốn; đây là ứng viên cần dựng, không phải kết quả đã kiểm. Tiêu chí tối thiểu: chữ thật đọc xuôi tại F và B trong điều kiện xem đã chốt; nội dung mỗi phía đúng brief, không nhầm ảnh proof với nhãn sản phẩm. Nếu yêu cầu mép có độ dày, thêm tiêu chí silhouette riêng vì Two Sided không tạo geometry.

**5.** SourceReady=NEEDS_VERIFICATION vì thiếu kiểm inventory và mở lại nguồn; VisualQualified=NOT RUN vì không có bộ ca hình ảnh; ProductAccepted=NOT TESTED vì chưa thử nhãn; PerformanceQualified=NOT MEASURED vì chưa đo. Ba gói việc: (a) dựng/đọc lại mesh, graph, level và manifest để xét SourceReady; (b) chạy các ca coverage/light hợp lệ rồi thử đọc nhãn để xét riêng VisualQualified và ProductAccepted; (c) lập và thực hiện phép đo cảnh/nền tảng đích để xét PerformanceQualified. Không biến UNKNOWN thành 0 hoặc PASS.

</details>

## 12. Câu hỏi tự kiểm tra

Trả lời bằng nguyên nhân hoặc giới hạn của kết luận, không chỉ chọn đúng/sai. Các câu kiểm khái niệm, không yêu cầu dùng lại sản phẩm của bài thực hành.

1. Vì sao thay Shading Model không phải cách sửa winding?
2. Với clip 0,5, mask 0,35 có nghĩa là phủ 35% không?
3. Two Sided có tạo collision hoặc thành bên không?
4. Vì sao dùng Unlit cho FaceProof thay vì chấm mặt trước bằng độ sáng Lit?
5. Hai ảnh Alpha=0,35/0,65 có hợp lệ nếu camera đổi exposure?
6. Vì sao TL2 chưa đủ chứng minh kính mỏng sản phẩm?
7. Nếu C06 chỉ có ảnh nền đen, đủ kết luận mặt sau bị loại chưa?
8. Có thể ghi mọi kiểm hình ảnh đạt nhưng chi phí NOT MEASURED không?

<details>
<summary>Đáp án gợi ý cho 8 câu tự kiểm tra</summary>

1. Shading chọn cách phản ứng ánh sáng từ dữ liệu bề mặt; winding thuộc nguồn hình học và hướng mặt. Đổi cách nhận sáng không sắp lại thứ tự đỉnh, nên phải audit mesh/transform cho lỗi hướng mặt.
2. Không. 0,35 nằm dưới clip 0,5 nên probe bị loại trong phép thử Masked này; không còn một lớp góp màu 35%. Muốn mức bán trong liên tục phải chọn hợp đồng và pin khác.
3. Không. Two Sided tác động cách vẽ các phía của bề mặt, không bổ sung thành bên hoặc cấu hình va chạm; hai nhu cầu sau cần nguồn hình học/collision riêng và ca riêng.
4. Dùng màu chẩn đoán Unlit để tách hướng mặt khỏi việc nó được light chiếu ra sao. Mặt tối có thể vẫn được vẽ, nên độ sáng Lit không phải dấu nhận diện front/back đáng tin trong fixture.
5. Không còn là đối chứng chỉ đổi alpha, vì exposure cũng đổi kết quả hiển thị. Cần phục hồi môi trường chung hoặc lập revision và thu lại cả cặp; không quy hết khác biệt cho alpha.
6. TL2 chỉ là swatch translucent lit có điều kiện qualification; chưa kiểm đủ output, ánh sáng, truyền màu, nội dung phía sau và yêu cầu kính đích. Đúng nhánh cấu hình không thay bằng chứng chất lượng sản phẩm.
7. Chưa. Ảnh đen không phân biệt mặt sau bị loại, nền mất hay điều kiện chụp sai. Cần control nền hợp lệ ở B và audit source/assignment, rồi mới dùng ảnh của C06 để xét hợp đồng.
8. Có, nếu từng ca hình ảnh thật sự có evidence và phạm vi rõ. Hình ảnh và chi phí là hai nhóm bằng chứng độc lập; ảnh đạt không cho ra thời gian GPU, nên NOT MEASURED phải được giữ tới khi có phép đo phù hợp.

</details>

## 13. Checklist nghiệm thu / rà soát

- [ ] Hợp đồng phân biệt Domain, Blend Mode, Shading Model và Two Sided.
- [ ] Mesh đúng hướng, UV, slot, transform và không âm scale.
- [ ] FaceProof phân biệt F/B, không có geometry ngược trùng.
- [ ] Chỉ một backdrop; X đúng theo view, Card hidden đã kiểm nền.
- [ ] Graph dùng đúng pin hiệu lực; baseline không bị ca biến thể sửa lén.
- [ ] Năm probe mask và dữ kiện clip/alpha được lưu rõ.
- [ ] View, light, exposure, renderer và resolution có revision chung.
- [ ] Mỗi ca có cấu hình, ảnh quan sát, AttemptId và kết luận riêng.
- [ ] Không chấm culling bằng độ sáng hoặc coverage bằng trung bình toàn ảnh.
- [ ] Ca chưa chạy/không hỗ trợ được ghi đúng, không tự chuyển PASS.
- [ ] Chưa kiểm chữ, độ dày, nhiều lớp, kính sản phẩm hoặc GPU thì ghi giới hạn.
- [ ] Đã lưu nguồn, mở lại và ghi phần việc người tiếp nhận phải làm.

Quyết định tốt nhất không phải checkbox nhiều nhất. Đó là lựa chọn trả lời đúng yêu cầu, có đối chứng phân biệt được các nguyên nhân và không giấu phạm vi chưa xác nhận.

## 14. Tài liệu tham khảo

Các liên kết ghim UE 5.6; dùng đúng phiên bản tài liệu khi chuyển engine. Đây là nguồn kiểm thuật ngữ và hợp đồng engine, không phải bằng chứng đã chạy artifact của bài.

- [Material Blend Modes](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-blend-modes-in-unreal-engine?application_version=5.6): đối chiếu cách phủ hình.
- [Shading Models](https://dev.epicgames.com/documentation/en-us/unreal-engine/shading-models-in-unreal-engine?application_version=5.6): phân biệt mô hình bề mặt.
- [Material Properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-properties?application_version=5.6): thuộc tính nguồn và Two Sided.
- [Material Inputs](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine?application_version=5.6): pin theo cấu hình.
- [Lit Translucency](https://dev.epicgames.com/documentation/en-us/unreal-engine/lit-translucency-in-unreal-engine?application_version=5.6): nhánh ánh sáng bán trong và kính mỏng.
- [Auto Exposure](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6): kiểm chính sách exposure của đối chứng.
- [Constant Material Expressions](https://dev.epicgames.com/documentation/en-us/unreal-engine/constant-material-expressions-in-unreal-engine?application_version=5.6): hằng số và TwoSidedSign.
- [Math Material Expressions](https://dev.epicgames.com/documentation/en-us/unreal-engine/math-material-expressions-in-unreal-engine?application_version=5.6): các phép dựng mask thủ tục.
