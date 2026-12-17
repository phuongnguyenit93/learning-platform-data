# Dùng chế độ hiển thị chẩn đoán để tìm lỗi ánh sáng, bóng và phản xạ

> **Trọng tâm:** Chọn chế độ hiển thị để trả lời một câu hỏi có thể kiểm chứng, không chọn màu hiển thị rồi đoán nguyên nhân. Sản phẩm của bài là một phòng bảo tàng ảo nhỏ cùng hồ sơ chẩn đoán nối được ảnh Lit, dữ liệu vật liệu, biểu diễn cảnh và một thay đổi có thể hoàn tác.

> **Nguyên tắc cốt lõi:** Một hình ảnh chẩn đoán là bằng chứng về lớp dữ liệu mà chế độ đó biểu diễn. Nó không tự trở thành bằng chứng cho mọi lớp khác, cho tốc độ khung hình hoặc cho chất lượng trên thiết bị chưa kiểm tra.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Viết một mô tả lỗi hình ảnh có vị trí, điều kiện xuất hiện và giới hạn quan sát rõ ràng.
- Phân biệt ảnh cuối, đầu vào bề mặt, biểu diễn dùng cho chiếu sáng và dữ liệu bóng.
- Chọn một cặp chế độ hiển thị để loại trừ hoặc củng cố một giả thuyết.
- Dựng phòng kiểm tra bằng các tài nguyên cơ bản, khóa camera và điều kiện quan sát.
- Thực hiện một lượt đối chiếu A–B–A, ghi cả kết quả không tái hiện được và hoàn tác sạch.
- Bàn giao hồ sơ để người khác kiểm tra lại mà không cần tin lời người chụp ảnh.

## 1. Bài toán: cùng một mảng tối, nhiều nguyên nhân khác nhau

Một nhóm đang dựng phòng trưng bày số. Trên ảnh Lit, chân một bệ trông tối, quả cầu kim loại có một vùng phản xạ khó đọc, và một cạnh tường có vẻ sáng hơn dự định. Ba hiện tượng này có thể khiến người mới tăng cường độ đèn, tăng chất lượng toàn cảnh hoặc đổi vật liệu cho đến khi ảnh nhìn dễ chịu.

Cách làm đó có thể tạo một ảnh đẹp hơn nhưng làm mất dấu nguyên nhân. Nếu mảng tối vốn đã nằm trong màu nền của vật liệu, thêm đèn chỉ bù một dữ kiện sai. Nếu một đối tượng không hiện đầy đủ trong biểu diễn mà phương pháp chiếu sáng dùng, chỉnh hậu kỳ không làm biểu diễn đó đúng hơn. Nếu camera trước và sau khác nhau, ngay cả sự cải thiện có thật cũng chưa được so sánh công bằng.

Bài này đặt một mục tiêu hẹp hơn: **tạo được lời giải thích có phạm vi**, có ảnh và cấu hình hỗ trợ, có một phương án sửa hoặc một bước kiểm tra tiếp theo. 

Ngữ cảnh là module GAME_UNREAL_ENGINE, phát triển trò chơi bằng Blueprint và C++. Tuy nhiên, hiện vật của bài được dựng trong Editor, không yêu cầu viết mã gameplay. 

### 1.1. Mốc phiên bản và trạng thái bằng chứng

Tài liệu Epic được đối chiếu với bộ chọn **Unreal Engine 5.6**. Đây là mốc mô tả giao diện và tính năng, không phải khẳng định đó là phiên bản mới nhất. URL có bộ chọn phiên bản cũng không ghim một bản vá bất biến. Khi làm, ghi đầy đủ phiên bản, renderer, RHI và cấu hình thiết bị thực tế của mình.

Bài là một **đặc tả thực hành**, không phải báo cáo đã chạy. Không có phiên Unreal Editor, asset uasset, ảnh kết quả, lượt đóng gói hay số đo GPU nào được tạo thay người đọc. Mọi tọa độ, số lượng, giá trị vật liệu và cổng nghiệm thu bên dưới là đầu vào thiết kế của bài. Ô kết quả khởi đầu là NOT RUN, NOT OBSERVED hoặc NOT MEASURED.

Nếu một mục không có trong giao diện đang dùng, không tự tìm một lệnh gần giống để ép chạy. Xác nhận phiên bản và điều kiện hỗ trợ; ghi UNSUPPORTED hoặc BLOCKED kèm lý do. Thiếu một công cụ không làm các quan sát khác vô giá trị, nhưng làm phạm vi kết luận hẹp đi.

### 1.2. Viết triệu chứng trước khi chọn công cụ

Mô tả “ánh sáng bị lỗi” không cho người nhận biết phải mở đâu. Mô tả “ở camera C_Overview, sau khi trạng thái quan sát ổn định, vùng sàn sát bệ A tối hơn vùng đối xứng; chưa biết do vật liệu hay che sáng” đã có một vị trí và hai giả thuyết.

Một phiếu tốt tách ba dòng:

| Loại thông tin | Ví dụ hợp lệ trong hồ sơ học tập |
| --- | --- |
| Quan sát | Vùng R1 trên ảnh Lit có độ sáng khác vùng R2 trong cùng ảnh |
| Giả thuyết | Màu nền của vật liệu bệ hoặc một thành phần chiếu sáng có thể góp phần |
| Kiểm tra dự kiến | Đối chiếu Base Color rồi Lighting Only tại cùng camera |

## 2. Bốn lớp cần tách khi đọc một cảnh

### 2.1. Ảnh cuối không phải đầu vào bề mặt

Ảnh cuối là thứ người dùng nhìn, nên nó là điểm xuất phát và điểm quay về. Nhưng từ ảnh cuối thường không thể suy duy nhất ra nguyên nhân. Một vùng sáng có thể liên quan đến đèn, vật liệu, góc nhìn hoặc xử lý ảnh. Một mảng tối cũng không tự chứng minh rằng đang thiếu nguồn sáng.

### 2.2. Mỗi chế độ có một hợp đồng quan sát

Không dùng một ảnh sai hợp đồng để trả lời một câu hỏi đúng. Ví dụ, ảnh mô tả roughness hữu ích khi kiểm tra vật liệu nào nhận giá trị nhám khác dự kiến. Nó không phải ảnh thể hiện toàn bộ phản xạ cuối cùng. Ngược lại, một ảnh phản xạ đẹp không chứng minh rằng mọi instance vật liệu đang có đúng giá trị.

Một biểu diễn đơn giản hơn hình học hiển thị có thể là thiết kế của thuật toán. Từ “khác” đến “sai” còn cần câu hỏi: khác biệt đó có giải thích triệu chứng và có vi phạm yêu cầu sản phẩm không? Hồ sơ phải lưu cả hai phần.

Không mặc định rằng một màu cảnh báo có cùng ý nghĩa ở mọi chế độ. Màu hồng trong một overlay không thể được đem so trực tiếp với màu hồng trong overlay khác. Ghi tên chế độ, chú giải và phạm vi chọn đối tượng ngay cạnh ảnh.

### 2.3. Quan sát, thử nghiệm, sửa và đo là bốn việc riêng

Trong lượt quan sát, không đổi nội dung; chỉ đổi cách xem rồi quay lại. Trong lượt thử nghiệm, đổi đúng một đầu vào đã định trước trên nhánh thử. Trong lượt sửa, giữ thay đổi đã có bằng chứng phù hợp và kiểm tra hồi quy. Trong lượt đo hiệu năng, tắt các chế độ chẩn đoán rồi dùng quy trình đo riêng.

Sự phân chia này giúp tránh một lỗi thường thấy: vừa bật overlay vừa đổi ba thuộc tính, sau đó lấy số FPS ở góc viewport làm “bằng chứng tối ưu”. Dù số đó có thay đổi, hồ sơ không còn trả lời được thay đổi nào gây ra nó.

## 3. Bản đồ công cụ tối thiểu, không phải danh mục mọi chế độ

Các tên dưới đây giữ tiếng Anh để người học tìm đúng nhãn. Tài liệu [Epic: Viewport Modes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-modes-in-unreal-engine?application_version=5.6) mô tả Lit, Detail Lighting, Lighting Only và các buffer. Trong phạm vi bài: Lit để quay về ảnh cuối; Detail Lighting giữ ảnh hưởng normal map trên vật liệu trung tính; Lighting Only bỏ normal map; Buffer Visualization cho xem riêng dữ liệu như Base Color, Roughness, Metallic hoặc World Normal. Reflections dùng bề mặt phản xạ thay thế, không phải bản sao vật liệu thật.

| Nhóm câu hỏi trong lab | Điểm nhìn chọn trước | Điều không được kết luận chỉ từ đó |
| --- | --- | --- |
| Màu vật liệu có đúng vùng không? | Buffer Visualization → Base Color | Toàn bộ chiếu sáng đã đúng |
| Hai quả cầu có đúng độ nhám? | Buffer Visualization → Roughness | Nhánh phản xạ trên máy đích đã đạt |
| Hướng bề mặt có khác dự định? | Buffer Visualization → World Normal | Mọi lỗi bóng đều do normal |
| Chi tiết vật liệu có làm khó đọc ánh sáng? | Detail Lighting đối chiếu Lighting Only | Một trong hai là ảnh phát hành |
| Phản xạ của cảnh khó hiểu ở đâu? | Reflections rồi trở lại Lit | Roughness của vật liệu gốc bằng không |
| Biểu diễn Lumen có phù hợp vùng lỗi? | Lumen → Lumen Scene hoặc Surface Cache | Bất cứ vùng khác màu nào cũng là bug |
| Dữ liệu bóng đang ra sao? | Virtual Shadow Map → Shadow Mask khi khả dụng | Màu overlay là thời gian GPU |

### 3.1. Hai nhóm biểu diễn có điều kiện riêng

Lumen cung cấp Lumen Scene, Surface Cache và Reflection View. Vùng hồng ở Surface Cache đánh dấu phần chưa được phủ; các card có thể xem bằng lệnh được Epic nêu. Đối chiếu screen traces có thể giúp phân biệt dữ liệu màn hình với biểu diễn phía sau. Những công cụ này không làm mọi nhánh Lumen có cùng điều kiện hỗ trợ. [Epic: Lumen Technical Details, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine?application_version=5.6).

Mesh Distance Fields và Global Distance Field được mở qua Show → Visualize; chúng là hai mức biểu diễn khác nhau. Độ phân giải, hình dạng và scale ảnh hưởng khả năng mô tả chi tiết; tăng độ phân giải cũng có chi phí dữ liệu. Bài không đặt một giá trị tăng toàn dự án làm cách sửa mặc định. [Epic: Mesh Distance Fields, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/mesh-distance-fields-in-unreal-engine?application_version=5.6).

### 3.2. Bóng và hậu kỳ không được bỏ khỏi bối cảnh

Với VSM đang hoạt động, Shadow Mask và Cached Page là các lựa chọn chẩn đoán. Overlay cache có ý nghĩa riêng về trang lưu đệm, không phải thang chất lượng ảnh. Epic lưu ý visualization có thể ảnh hưởng phép đo; hãy tắt nó trước khi đo. [Epic: Virtual Shadow Maps, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine?application_version=5.6).

Manual exposure cho một giá trị phơi sáng cố định; Apply Physical Camera Exposure và override của viewport vẫn cần được kiểm tra cùng nhau. Bài khóa cấu hình để ảnh so sánh không bị một thay đổi quan sát khác làm nhiễu. [Epic: Auto Exposure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6).

## 4. Quy trình chẩn đoán: mỗi mũi tên phải có điều kiện ra

```mermaid
flowchart TD
    A["Ghi triệu chứng và vùng ảnh"] --> B["Khóa revision và điều kiện xem"]
    B --> C["Chụp Lit nền"]
    C --> D{"Dữ liệu đầu vào có đáng nghi?"}
    D -->|Có| E["Đối chiếu buffer bề mặt"]
    D -->|Chưa rõ| F["Chọn biểu diễn theo giả thuyết"]
    E --> G["Ghi điều được và chưa được giải thích"]
    F --> G
    G --> H{"Có phép thử một biến hợp lệ?"}
    H -->|Có| I["Tạo nhánh thử B"]
    H -->|Không| J["Bàn giao INCONCLUSIVE"]
    I --> K["Quan sát cùng điều kiện"]
    K --> L["Khôi phục A và xác minh"]
    L --> M{"Bằng chứng nhất quán?"}
    M -->|Có| N["Đề xuất sửa có phạm vi"]
    M -->|Không| J
    N --> O["Kiểm tra lại Lit và hồi quy"]
    O --> P["Đóng hồ sơ hoặc mở bước tiếp"]
```

### 4.1. Câu hỏi tốt trước ảnh chụp đầu tiên

“Bóng này có sai không?” còn quá rộng. “Tắt Cast Shadow trên đúng bệ A có làm thay đổi vùng sàn R1 trong cùng cấu hình không?” là một phép thử có thể ghi lại. Nó không chứng minh toàn bộ bóng là đúng, nhưng giúp xác định sự tham gia của một đối tượng.

Nếu không có hai giả thuyết có thể phân biệt, việc mở overlay vẫn có thể giúp khám phá nhưng chưa phải một thí nghiệm. Ghi rõ loại công việc. Đừng biến một ảnh khám phá thành một kết luận khẳng định.

### 4.2. Đặt điều kiện dừng từ đầu

Dừng lượt nếu camera trôi, shader còn biên dịch, thiết lập hiển thị không xác nhận được, một Actor ngoài danh sách tham gia, hoặc biến cần đổi đồng thời ép đổi renderer. Không phải mọi lượt dừng đều là thất bại; một lượt không hợp lệ được phát hiện sớm tốt hơn một bộ ảnh đẹp không so được.

Một nhánh kiểm tra không hỗ trợ trên máy hiện tại được đánh dấu SKIPPED_WITH_REASON. Một yêu cầu chưa thống nhất ngưỡng hình ảnh được đánh dấu NEEDS_CRITERIA. Không dùng PASS để có cảm giác tiến độ khi thực chất thiếu điều kiện ra.

## 5. Sản phẩm mẫu: MuseumRenderDiagnosis

### 5.1. Hợp đồng hiện vật

Tạo một project học tập riêng và một map thường, không dùng World Partition cho lab này. Chọn Desktop Deferred trên cấu hình đã xác nhận hỗ trợ các nhánh muốn quan sát. Lumen software là ứng viên của lab, không phải cam kết hoạt động trên mọi máy. Không bật hardware ray tracing chỉ để làm một menu xuất hiện. Nếu nền tảng không phù hợp, dừng nhánh biểu diễn tương ứng và vẫn có thể làm phần vật liệu trong cấu hình được hỗ trợ.

Đầu ra không chỉ là map. Gói bàn giao có năm thành phần:

1. Map và các material do bài tạo, nằm trong một thư mục lab riêng.
2. Phiếu môi trường ghi engine, renderer, RHI, thiết bị và cấu hình quan sát.
3. Danh mục đối tượng với transform, vật liệu và vai trò.
4. Phiếu ít nhất ba lượt chẩn đoán độc lập, có nhánh A–B–A và ảnh có nhãn.
5. Kết luận tách phần đã quan sát, phần chưa chứng minh và việc cần làm tiếp.

### 5.2. Tổ chức thư mục và tên

Trong Content Browser, tạo cấu trúc học tập sau. Đây là lựa chọn đặt tên của bài, không phải yêu cầu bắt buộc của Unreal Engine:

```text
Content/MuseumRenderDiagnosis/
    Maps/
        L_Diagnosis_Base
        L_Diagnosis_Test
    Materials/
        M_DiagSurface
        MI_DiagNeutral
        MI_DiagRed
        MI_DiagMetal
        MI_TestSurface
```

Map Base là mốc nội dung. Map Test là bản sao dùng cho thử nghiệm. **Sao chép map không sao chép mọi asset mà map tham chiếu.** Vì vậy một sửa đổi trên material gốc có thể tác động cả hai map. Các bài thử vật liệu phải dùng MI_TestSurface riêng, không sửa parent hoặc instance nền dùng chung.

### 5.3. Bảng hình học hoàn chỉnh

Trong Place Actors, dùng Cube và Sphere cơ bản của engine. Quy ước kiểm tra: Cube nguyên gốc rộng 100 cm mỗi chiều, Sphere có đường kính 100 cm. Xem kích thước trong phiên đang dùng; nếu primitive khác, quy đổi để đạt kích thước thực nêu ở bảng thay vì giữ scale một cách mù quáng.

Mọi vị trí và kích thước sau đều tính bằng centimet; trục Z hướng lên. Rotation cho các khối là Pitch=0, Yaw=0, Roll=0. Không dùng scale âm. Các mesh đặt Mobility Static; điều này không biến ánh sáng thành baked. Các tên XP/XN/YP/YN chỉ phía theo tọa độ, tránh nhầm bắc/nam.

| Actor Label | Shape | Location X,Y,Z | Scale X,Y,Z | Material | Vai trò |
| --- | --- | --- | --- | --- | --- |
| SM_Floor | Cube | 0,0,-10 | 10,8,0.2 | MI_DiagNeutral | Mặt trên ở Z=0 |
| SM_Ceiling | Cube | 0,0,410 | 10,8,0.2 | MI_DiagNeutral | Mặt dưới ở Z=400 |
| SM_Wall_XP | Cube | 510,0,200 | 0.2,8.4,4 | MI_DiagNeutral | Tường phía X dương |
| SM_Wall_XN | Cube | -510,0,200 | 0.2,8.4,4 | MI_DiagNeutral | Tường phía X âm |
| SM_Wall_YP | Cube | 0,410,200 | 10,0.2,4 | MI_DiagNeutral | Tường phía Y dương |
| SM_Wall_YN | Cube | 0,-410,200 | 10,0.2,4 | MI_DiagNeutral | Tường phía Y âm |
| SM_Pedestal_A | Cube | -160,0,50 | 1.2,1.2,1 | MI_DiagNeutral | Bệ A cao 100 |
| SM_Pedestal_B | Cube | 160,0,50 | 1.2,1.2,1 | MI_DiagNeutral | Bệ B cao 100 |
| SM_Exhibit_A | Sphere | -160,0,150 | 1,1,1 | MI_DiagNeutral | Đồ trưng bày mờ |
| SM_Exhibit_B | Sphere | 160,0,150 | 1,1,1 | MI_DiagMetal | Đồ trưng bày kim loại |
| SM_Divider | Cube | 0,160,120 | 0.2,2.4,2.4 | MI_DiagNeutral | Vách chia vùng quan sát |
| SM_RedCard | Cube | 480,160,150 | 0.1,1.5,1.5 | MI_DiagRed | Mảng màu có chủ đích |

Phòng lọt lòng có X từ -500 đến 500, Y từ -400 đến 400, nền Z=0 và trần Z=400. Bề dày tường chính là 20 cm. Hai bệ tiếp xúc sàn, hai quả cầu tiếp xúc mặt bệ theo kích thước quy ước. Không dùng hình ảnh để thay thế phép kiểm kích thước này.

Bảng scale chỉ để dựng nhanh; scale không đều chưa chứng nhận distance field chính xác. Nếu nghi ngờ, khảo sát asset đúng kích thước ở revision riêng, không đổi lén giữa hai ảnh.

**Lý do thiết kế 1:** phòng, bệ và hiện vật được tách thành từng Actor để có thể nêu đúng đối tượng và hoàn tác cục bộ. Một mesh nhập gộp mọi thứ làm bài thực hành khó phân biệt việc đổi nội dung với việc đổi biểu diễn.

### 5.4. Material nhỏ nhưng đọc lại được

Tạo M_DiagSurface, chọn Surface, Opaque, Default Lit; không bật Two Sided. Những thuộc tính này xác định cách material tham gia dựng ảnh; không thay một material vật lý va chạm để mong đổi ngoại hình. [Epic: Material Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-properties?application_version=5.6).

Graph của lab chỉ dùng các tham số sau:

```text
VectorParameter "DiagBaseColor" (0.50, 0.50, 0.50) --> Base Color
ScalarParameter "DiagMetallic" 0.0 ----------------> Metallic
ScalarParameter "DiagRoughness" 0.70 --------------> Roughness
Constant 0.5 ------------------------------------> Specular
VectorParameter "DiagNormalTS" (0.0, 0.0, 1.0)
    --> Normalize --------------------------------> Normal
Constant 1.0 ------------------------------------> Ambient Occlusion
Constant3Vector (0.0, 0.0, 0.0) -------------------> Emissive Color
```

Giữ Tangent Space Normal ở cấu hình phù hợp với đầu vào normal tangent-space trên. Apply và Save. Không thêm texture, animation, World Position Offset, Pixel Depth Offset hoặc logic phụ thuộc góc nhìn. Bài đang kiểm tra khả năng đọc dữ liệu, không đánh giá một material nghệ thuật hoàn chỉnh.

Tạo ba Material Instance từ parent:

| Instance | DiagBaseColor tuyến tính | DiagMetallic | DiagRoughness | DiagNormalTS |
| --- | --- | --- | --- | --- |
| MI_DiagNeutral | 0.50,0.50,0.50 | 0 | 0.70 | 0,0,1 |
| MI_DiagRed | 0.50,0.04,0.04 | 0 | 0.70 | 0,0,1 |
| MI_DiagMetal | 0.70,0.70,0.70 | 1 | 0.18 | 0,0,1 |

Bật override tham số cần kiểm soát trong từng instance. Để tránh nhầm ô màu hiển thị với số đầu vào, ghi giá trị số vào phiếu, không chỉ lưu một swatch. Các giá trị là mẫu thử do bài lựa chọn, không phải đo đạc tính chất một vật liệu thật.

Gán đúng bảng hình học. Tạo MI_TestSurface bằng cách nhân bản MI_DiagNeutral; để nó chưa được gán ở Base. Khi dùng nó cho một nhánh thử, ghi rõ Actor và slot material. Sau khi nhánh kết thúc, trả assignment về instance nền, không chỉ trả vài con số rồi quên một override.

**Lý do thiết kế 2:** một graph ngắn, một slot và các giá trị ghi số giúp người nhận kiểm tra dữ liệu đầu vào độc lập với ảnh. Không có texture nhập ngoài nên tránh được nhiều biến không cần thiết trong lượt học đầu tiên.

### 5.5. Hai nguồn sáng đứng yên

Đặt đúng hai Point Light, Mobility Movable, nhưng không gắn animation hoặc Blueprint cập nhật transform. Movable ở đây là loại đèn của cấu hình, không phải yêu cầu cho đèn chuyển động.

| Label | Location X,Y,Z | Intensity Units | Intensity đề xuất | Attenuation Radius |
| --- | --- | --- | --- | --- |
| PL_Key | -220,-160,300 | Lumens | 5000 | 1300 cm |
| PL_Fill | 220,170,310 | Lumens | 2500 | 1300 cm |

Light Color trắng; Use Temperature tắt; Cast Shadows bật; Indirect Lighting Intensity=1; Specular Scale=1; Source Radius=5 cm; Source Length=0. Giữ các thuộc tính ngoài danh sách ở giá trị nền đã ghi. Không thêm Sky Light, Directional Light, fog, emissive lamp, IES hoặc light function.

Đây là đầu vào để bắt đầu quan sát, không cam kết cho ảnh vừa sáng trên mọi cấu hình. Nếu phòng chưa đủ đọc được ở bước bootstrap, có thể điều chỉnh cường độ một lần có ghi revision. Sau khi chốt baseline, không sửa chúng giữa các ảnh để bù một vấn đề khác.

### 5.6. Volume và ba camera

Thêm một Post Process Volume tên PPV_Diagnosis. Bật Infinite Extent (Unbound), Blend Weight=1; không tạo volume thứ hai. Chọn Manual metering, tắt Apply Physical Camera Exposure, đặt Exposure Compensation=0 làm điểm bắt đầu. Không dùng curve bù phơi sáng hoặc color grading tùy biến cho baseline.

Ghi các override Lumen đang dùng và xác nhận chúng có hiệu lực. Không áp cứng mọi cài đặt trên một ảnh chụp của máy khác. Nếu project hỗ trợ cấu hình khảo sát của bài, chọn GI=Lumen, Reflections=Lumen, Generate Mesh Distance Fields bật; hoàn tất restart/biên dịch cần thiết trước khi chốt. Phần bóng ghi Shadow Map Method thực tế; chỉ mở nhánh VSM khi đã xác nhận VSM hoạt động.

Thêm ba Camera Actor thường; chúng không phải camera vật lý ngoài đời. Không gắn chúng vào Pawn hay timeline:

| Label | Location X,Y,Z | Pitch | Yaw | Roll | Mục đích |
| --- | --- | --- | --- | --- | --- |
| C_Overview | -360,-300,240 | -15 | 40 | 0 | Tổng quan bệ và phòng |
| C_Surface | -360,0,160 | -3 | 0 | 0 | Đọc bề mặt hiện vật A |
| C_Reflection | -300,-260,180 | -3.5 | 29 | 0 | Đọc hiện vật B và vùng phản xạ |

Đặt FOV=70 độ và aspect ratio=16:9 cho cả ba. Nếu camera có Post Process Blend Weight, đặt về 0 để tránh một nguồn override thứ hai. Vào Pilot camera từ Outliner để kiểm tra, rồi thoát điều khiển mà không kéo camera vô tình.

Các góc là mẫu đầu vào. Trong bootstrap, nếu vùng mục tiêu bị chắn trên primitive cụ thể của phiên đang dùng, được chỉnh **một lần**, ghi transform cuối cùng và lý do. Sau khi baseline được chốt, mọi ảnh của cùng case phải dùng transform đã chốt, không dùng số đề xuất cũ trong phiếu.

**Lý do thiết kế 3:** ba camera có nhiệm vụ riêng giúp một sửa đổi không được tuyên bố thành công chỉ vì góc thuận lợi. Giữ exposure và nguồn override rõ ràng giảm biến quan sát, còn một góc tổng quan làm cổng phát hiện hồi quy.

### 5.7. Kiểm kê trước khi chụp

Danh sách gồm **12 Static Mesh Actor + 2 Point Light + 1 Post Process Volume + 3 Camera Actor = 18 Actor của lab**. Actor hệ thống tự sinh được ghi riêng, không xóa ngẫu nhiên. Không có Pawn cần thiết cho các lượt Editor này.

Dùng Outliner tìm từng label; ghi số lượng và asset path. Kiểm tra đặc biệt:

- Không còn đèn mẫu từ template tham gia.
- SM_Exhibit_A và B thật sự dùng hai instance khác nhau như bảng.
- MI_TestSurface chưa được dùng trong Base.
- Camera không có override hậu kỳ cạnh tranh với volume.
- Primitive có kích thước thực đúng quy ước.
- Map và material đều được lưu, không còn dấu hiệu thay đổi chưa lưu ở baseline.

### 5.8. Quyết định mẫu từ đầu vào đến hồ sơ nhận bàn giao

Bảng này điền **quyết định thiết kế cho lượt MAT-A**, không điền hộ kết quả thực nghiệm. Nó là phần đầu ra có thể chuẩn bị ngay từ đặc tả; ảnh, quan sát và xác nhận khôi phục vẫn phải do người thực hành tạo. Các lý do thiết kế 1–3 ở trên giải thích việc tách Actor, giữ graph nhỏ và khóa ba camera; không dùng bảng quyết định để thay những cổng kiểm đó.

| Trường hồ sơ | Giá trị mẫu đã xác định |
| --- | --- |
| DecisionId | MUSEUM-DIAG-MAT-A-01 |
| Câu hỏi | Đổi riêng DiagBaseColor của SM_Exhibit_A có được truy nguyên tới đúng vùng trong Base Color và Lit tại C_Surface không? |
| Mốc đầu vào | L_Diagnosis_Base; instance MI_DiagNeutral; màu 0.50,0.50,0.50; các điều kiện còn lại theo snapshot đã chốt |
| Can thiệp duy nhất | Ở Test, MI_TestSurface đã đối chiếu tương đương nền nhận màu 0.02,0.02,0.02; gán đúng slot của riêng SM_Exhibit_A |
| Đầu ra phải thu | Phiếu MAT-A; ảnh A/B cùng mode và điều kiện; ảnh A2; readback giá trị cùng assignment; kết luận nêu giới hạn |
| Bằng chứng hiện có của bài | Bảng Actor, graph, quy trình và các cổng; chưa có ảnh hoặc phiên chạy thật |
| Quan sát và rollback | NOT OBSERVED; NOT RUN |
| Quyết định hiện tại | UNVERIFIED; chưa giữ thay đổi cho sản phẩm |
| Điều kiện xét lại | Có bộ bằng chứng mở được, đối chiếu D08, D10–D11 và D15–D18 trong phạm vi case |
| Phần chưa bao phủ | Hiệu năng, bản đóng gói và thiết bị khác; không được suy từ ảnh Editor |

**Nhánh ngoại lệ cụ thể:** nếu sau can thiệp, Base hoặc một Actor không được giao cũng đổi màu, dừng MAT-A vì mất cô lập asset. Người dựng nhận lại nhiệm vụ kiểm parent/instance/slot, khôi phục đúng mốc rồi tạo lượt mới có mã riêng. Hồ sơ cũ giữ nhãn không hợp lệ; không sửa ảnh cũ hoặc chỉ đổi câu kết để biến nó thành một cặp hợp lệ.

**Điều kiện nhận hồ sơ:** người nhận phải tìm được revision và map, mở đúng material/slot, nối từng ảnh với mode–camera–state và kiểm được phần khôi phục. Nếu các tệp đã có nhưng chưa chạy đủ cổng, có thể nhận để tiếp tục công việc với trạng thái chưa xác minh; không ký nhận như một lỗi đã sửa. Khi chưa có người thực hành, chỉ ghi vai trò cần phân công, không tự điền tên hoặc kết quả.

## 6. Chuẩn hóa một phiên quan sát

### 6.1. Phiếu môi trường đủ để nhận diện

Tạo phiếu như mẫu. Các nhãn REQUIRED và NOT RUN không phải kết quả của engine; chúng nhắc người thực hành điền quan sát:

```text
LabId: MUSEUM-RENDER-DIAG
Revision: REQUIRED
EngineFullVersion: REQUIRED
ProjectBuildOrSourceRevision: REQUIRED
Map: L_Diagnosis_Base
RendererAndRHI: REQUIRED
DeviceAndDriver: REQUIRED
GI_Actual: REQUIRED
Reflections_Actual: REQUIRED
ShadowMethod_Actual: REQUIRED
ScalabilitySnapshot: REQUIRED
ViewportPixelSize: REQUIRED
ScreenPercentageAndAA: REQUIRED
ExposureAndLocalExposureSnapshot: REQUIRED
ViewportExposureOverride: REQUIRED
Camera: REQUIRED
ShaderCompilationPending: MUST_BE_NO_FOR_CAPTURE
ActualEditorRun: NOT RUN
PackagedValidation: NOT RUN
PerformanceMeasurement: NOT MEASURED
```

Ảnh Details của một thuộc tính là đầu vào có ích, nhưng đôi khi chưa đủ chứng minh cấu hình hiệu lực. Nếu có nhiều nguồn override, ghi thứ tự kiểm tra và nguồn chủ quản. Không kết luận “máy chạy Lumen” chỉ vì tên Lumen xuất hiện trong một dropdown.

### 6.2. Chốt điều kiện ổn định

Chờ các công việc biên dịch cần thiết hoàn tất và cho cảnh ổn định theo tiêu chí do người thực hành ghi. Không đặt một số giây chung làm bảo đảm mọi cache đã hội tụ. Khi hai ảnh cùng điều kiện còn thay đổi đáng kể, ghi hiện tượng đó trước; đừng chọn ảnh thuận lợi nhất rồi gọi baseline ổn định.

Không dùng chuyển động nhanh, nhấp nháy hoặc đổi ánh sáng liên tục để ép lộ nhiễu. Tất cả phép thử của bài là thay đổi rời rạc, có điểm dừng và có thời gian quan sát ổn định. Nếu muốn nghiên cứu artifact theo thời gian, đó là một kế hoạch riêng, không lẫn với bộ ảnh tĩnh này.

Mỗi lần đổi chế độ, kiểm tra nhãn hiển thị và trạng thái show flags. Sau ảnh chẩn đoán, quay về Lit. Nếu Lit sau đó không giống điều kiện nền mà chưa có thay đổi nội dung được phép, đánh dấu phiên quan sát không hợp lệ.

### 6.3. Cách đặt tên ảnh không làm mất ngữ cảnh

Dùng cấu trúc tự đặt, nhất quán:

```text
<revision>_<case>_<camera>_<state>_<mode>_<sequence>.png

Ví dụ tên dự kiến, chưa phải tệp đã chụp:
r01_MAT-A_CSurface_A_BaseColor_01.png
r01_MAT-A_CSurface_B_BaseColor_01.png
r01_MAT-A_CSurface_A2_Lit_01.png
```

State A là nền trước thử, B là ứng viên, A2 là khôi phục. A2 không phải một baseline mới. Nếu A2 khác A vì một điều kiện chưa giải thích, lượt A–B–A chưa chứng minh được nguyên nhân như dự định.

## 7. Các lượt chẩn đoán có thể thực hiện độc lập

Mỗi lượt bắt đầu từ Base đã chốt, dùng bản Test riêng hoặc khôi phục đầy đủ trước lượt sau. Không cộng dồn thay đổi của MAT-A sang SHADOW-A. Nếu chưa có bằng chứng khôi phục, dừng chuỗi và sửa hồ sơ; không tiếp tục chỉ vì còn nhiều ảnh phải chụp.

### 7.1. MAT-A: vùng tối có phải bắt đầu từ đầu vào màu?

**Câu hỏi:** nếu chỉ làm vật liệu của SM_Exhibit_A tối đi, các lớp quan sát có cho người nhận nhận ra thay đổi đó không?

1. Ở Base, dùng C_Surface; ghi Lit và Base Color làm A.
2. Sang Test, gán MI_TestSurface cho đúng slot của SM_Exhibit_A.
3. Đặt instance thử giống nền về mọi tham số, xác nhận bằng số trước khi tiếp tục.
4. Chỉ đổi DiagBaseColor từ 0.50,0.50,0.50 thành 0.02,0.02,0.02.
5. Không đổi đèn, camera, roughness hay exposure. Ghi Lit và Base Color của B.
6. Đối chiếu thêm Lighting Only nếu có để kiểm tra câu hỏi về thành phần vật liệu so với điều kiện chiếu sáng.
7. Trả assignment về MI_DiagNeutral, lưu Test và ghi A2 ở cùng camera.

**Điều cần tìm:** hồ sơ có thể nối một thay đổi giá trị đầu vào với đúng vùng của đúng đối tượng. Không đòi ảnh Lit phải tối theo một tỉ lệ số học cố định; đó không phải phép đo tuyến tính của toàn pipeline.

**Điều không được suy:** nếu Lighting Only dễ nhìn hơn, không có nghĩa ánh sáng của sản phẩm đã được nghiệm thu. Vật liệu thay thế là công cụ khảo sát. Phải trở lại Lit với vật liệu thật để xem yêu cầu hình ảnh.

Nếu Base Color của đối tượng khác không chủ đích cũng đổi, nghi ngờ asset dùng chung, slot sai hoặc thay đổi parent. Không tiếp tục bằng cách sửa tay những đối tượng còn lại; kiểm tra liên kết asset, khôi phục rồi chạy lại lượt có phạm vi đúng.

### 7.2. MAT-B: phản xạ thay đổi hay vật liệu nhận roughness khác?

**Câu hỏi:** người nhận có phân biệt được một thay đổi roughness có chủ ý với một kết luận chưa chứng minh về nhánh phản xạ không?

Tạo instance thử bằng cách sao chép MI_DiagMetal, đặt tên MI_TestMetal nếu cần. Tên này là tài nguyên bổ sung cho nhánh thử, không thay đổi danh mục baseline. Gán cho SM_Exhibit_B, xác nhận BaseColor và Metallic giống nền; chỉ đổi roughness từ 0.18 thành 0.70.

Thu A và B ở C_Reflection bằng Lit và Roughness. Có thể mở Reflections như một ảnh khám phá, nhưng ghi rõ đó là vật liệu thay thế của view mode. Không dùng nó để khẳng định roughness của instance gốc đang có hiệu lực; câu hỏi đó được kiểm bằng dữ liệu instance và buffer tương ứng.

Khôi phục assignment của hiện vật B về MI_DiagMetal. A2 cần được kiểm ở cả Lit và Roughness. Nếu chỉ ảnh Lit “trông gần giống” nhưng assignment vẫn là MI_TestMetal, chưa hoàn thành khôi phục nội dung.

**Kết quả hợp lệ có thể xảy ra:** khác biệt bề mặt thấy rõ; khác biệt quá nhỏ để đọc ở camera này; hoặc ảnh không hợp lệ do điều kiện khác trôi. Chỉ trường hợp thứ nhất mới hỗ trợ nhận định hình ảnh rõ ràng trong phạm vi camera đã thử. Trường hợp thứ hai không cho phép nói material không có tác dụng.

### 7.3. NORMAL-A: có đang quy nhầm chi tiết bề mặt cho ánh sáng?

Ở một bản Test sạch, dùng MI_TestSurface như nền rồi chỉ đặt DiagNormalTS thành 0.60,0,0.80. Vector này có độ dài bằng 1; Normalize trong graph vẫn giữ việc đọc đầu vào nhất quán. Chỉ gán nó cho SM_Exhibit_A.

Thu Lit, World Normal, Detail Lighting và Lighting Only tại C_Surface. Đừng chọn một màu World Normal mong đợi bằng cảm tính, vì hướng world còn phụ thuộc bề mặt quả cầu. Câu hỏi là vùng nào thay đổi so với A dưới cùng điều kiện và thay đổi đó có phù hợp việc đổi normal đầu vào hay không.

Trả normal về nền bằng khôi phục assignment, không dùng tăng đèn để “sửa” một hướng normal cố ý thay. Nếu hiện tượng không đọc được, ghi INCONCLUSIVE cho phép thử này và nêu nhu cầu chọn vùng quan sát rõ hơn trong revision mới; không thay camera giữa A và B hiện có.

### 7.4. SHADOW-A: đối tượng nào tham gia vùng bóng cần kiểm?

**Giả thuyết có phạm vi:** Cast Shadow của SM_Pedestal_A góp phần vào vùng sàn được đánh dấu R1. Đây là giả thuyết về sự tham gia, không phải khẳng định chỉ có một nguồn tạo tối.

Ở Base, ghi Lit từ C_Overview và một vùng R1 có vị trí nhận diện được. Sang Test, chọn đúng SM_Pedestal_A và chỉ tắt Cast Shadow. Đèn vẫn giữ Cast Shadows bật; không tắt đèn. Thu B. Nếu VSM xác nhận đang dùng và Shadow Mask khả dụng, thu bổ sung cùng phạm vi đèn đã chọn; ghi tên đèn hoặc trạng thái không chọn đèn.

Khôi phục Cast Shadow của bệ về đúng giá trị nền và ghi A2. Đừng dùng biến thể “ẩn Actor” thay thế, vì ẩn đối tượng có thể đồng thời làm mất hình học hiển thị và nhiều thành phần khác. Phép thử một thuộc tính chỉ có ý nghĩa khi đúng thuộc tính đó được đổi.

Nếu vùng R1 vẫn tối, kết luận hẹp là việc tắt bóng của bệ chưa loại bỏ toàn bộ hiện tượng trong điều kiện đã thử. Nó không chứng minh bóng không liên quan; có thể còn che sáng từ hiện vật, tường hoặc thành phần khác. Bước tiếp phải xuất phát từ dữ liệu mới, không liệt kê tùy tiện mọi checkbox.

### 7.5. REP-A: khác biệt giữa ảnh hiển thị và biểu diễn Lumen

Lượt này chủ yếu **quan sát**, chưa cần sửa thuộc tính. Ở trạng thái nền, chọn C_Overview và ghi Lit. Lần lượt quan sát Lumen Scene, Surface Cache và biểu diễn distance field khả dụng. Ghi vùng đang kiểm tra trước khi nhìn overlay; tránh chọn vùng có màu lạ nhất rồi mới đặt câu hỏi.

Với một vùng đáng nghi, lập bảng:

| Mục | Cách điền |
| --- | --- |
| Vùng ảnh và Actor liên quan | Tên label, cạnh hoặc mặt, ảnh có đánh dấu |
| Dữ liệu tam giác nhìn thấy | Điều quan sát được trong ảnh nền |
| Biểu diễn đang xem | Tên mode và điều kiện nhánh |
| Khác biệt được thấy | Mô tả hình dạng hoặc vùng phủ, không ghi nguyên nhân vội |
| Triệu chứng có trùng vùng không? | Có, không hoặc chưa xác định |
| Bước phân biệt tiếp | Một kiểm tra cụ thể và lý do |

Nếu không có khác biệt đáng nghi trong phòng này, ghi NO_ISSUE_OBSERVED cho phạm vi đã xem. Đó là kết quả tốt của một lượt kiểm kê; không cần cố gộp tất cả mesh để tạo lỗi rồi quên rằng đã đổi dữ liệu đầu vào.

### 7.6. TRACE-A: kiểm tra sự phụ thuộc vào dữ liệu màn hình

Chỉ làm khi nhánh Lumen và tùy chọn screen traces tương ứng đã được xác nhận. Lưu snapshot trạng thái trước. Chọn một camera, một vùng phản xạ hoặc vùng chiếu sáng cần giải thích; không trộn hai câu hỏi vào cùng lượt.

Trong Test, chỉ đổi tùy chọn Screen Traces của **GI hoặc Reflections đã chọn**, không đổi cả hai đồng thời. Chụp trạng thái B khi ổn định; ghi tên chính xác của tùy chọn và nguồn override. Khôi phục giá trị ban đầu, thu A2. Không giả định giá trị nền luôn là bật; phải đọc từ snapshot.

Một khác biệt cho thấy lượt xem chịu ảnh hưởng của thay đổi nhánh trong cấu hình đó. Nó không tự chứng minh screen traces “sai”, cũng không bảo đảm tắt chúng là cách sửa phù hợp sản phẩm. Để đề xuất sửa cần kiểm tra biểu diễn liên quan, yêu cầu hình ảnh và chi phí trong quy trình riêng.

Nếu không có thay đổi nhìn thấy, không ghi rằng screen traces không hoạt động. Có thể vùng chọn không phân biệt được hai trạng thái. Nêu giới hạn quan sát và giữ phiếu; không tiếp tục thay camera cho đến khi nhìn ra khác biệt rồi bỏ ảnh cũ.

### 7.7. OBS-A: chủ động phát hiện một cặp ảnh không hợp lệ

Lượt này huấn luyện chất lượng hồ sơ, không chẩn đoán thuật toán. Ở Test, sau ảnh A có nhãn, chỉ đổi Exposure Compensation từ baseline sang một giá trị khác đã ghi, ví dụ +1. Thu B rồi đọc lại phiếu như người nhận chưa biết thay đổi.

Người nhận phải chỉ ra rằng ảnh không dùng để kết luận một sửa đổi vật liệu hay bóng, vì điều kiện quan sát đã đổi. Sau đó khôi phục exposure, kiểm tra viewport không còn override cục bộ, thu A2. Ghi case này là kiểm tra tính hợp lệ của quy trình, không dùng nó để đề xuất exposure cho sản phẩm.

## 8. Hồ sơ bằng chứng và cách đi đến kết luận

### 8.1. Một phiếu case hoàn chỉnh

Mẫu dưới đây là nội dung do bài thiết kế. Có thể sao chép sang một tài liệu, không phải mã để chạy trong engine:

```text
CaseId: MAT-A
Question: REPLACE_WITH_EXACT_QUESTION
Revision_A: REQUIRED
Revision_B_or_TestMap: REQUIRED
CameraAndFinalTransform: REQUIRED
RegionOfInterest: REQUIRED
BaselineMaterialAssignment: REQUIRED
ChangedPropertyAndOldNewValue: REQUIRED
ObservationMode_A_B_A2: REQUIRED
OtherConditionsHeld: REQUIRED
Evidence_A: NOT CAPTURED
Evidence_B: NOT CAPTURED
Evidence_A2: NOT CAPTURED
ObservedDifference: NOT OBSERVED
AlternativeExplanationStillOpen: REQUIRED
RollbackVerified: NOT RUN
ConclusionScope: UNVERIFIED
NextActionAndOwnerRole: REQUIRED
```

Không để “giữ nguyên các điều kiện khác” là một lời hứa không kiểm. Ghi ít nhất camera, exposure, đèn, kích thước viewport, cấu hình render và trạng thái asset liên quan. Người nhận không cần một kho ảnh vô hạn; họ cần biết các biến quan trọng đã được kiểm ở đâu.

Nếu dùng đánh dấu R1/R2 trên ảnh, giữ cả ảnh gốc và bản chú thích. Bản cắt giúp đọc chi tiết nhưng không thay ảnh tổng thể có vị trí. Không thay màu hoặc tăng tương phản riêng một ảnh để “lộ lỗi” rồi so nó với ảnh chưa xử lý mà không ghi.

### 8.2. Bốn mức kết luận của lab

| Mức | Khi dùng | Câu kết luận mẫu |
| --- | --- | --- |
| OBSERVED | Có hiện tượng, chưa đủ nguyên nhân | Vùng R1 khác vùng R2 tại cấu hình đã ghi |
| SUPPORTED_IN_SCOPE | Phép thử hợp lệ củng cố giả thuyết | Đổi thuộc tính X làm vùng đã nêu thay đổi; khôi phục trả về điều kiện nền trong lượt này |
| INCONCLUSIVE | Thiếu phân biệt hoặc điều kiện trôi | Chưa tách được hai khả năng; cần kiểm tra Y |
| NOT_REPRODUCED | Không thấy hiện tượng trong phạm vi thử | Chưa tái hiện ở revision và camera đã ghi |

Các mức này là quy ước hồ sơ của bài, không phải trạng thái tự động do engine xuất. Không dùng SUPPORTED_IN_SCOPE để tuyên bố một thuật toán luôn sai. Nó cũng chưa phải chứng nhận phát hành.

### 8.3. Phản xạ phải gắn với phương pháp đang dùng

Không thêm Reflection Capture vào phòng Lumen chỉ vì một ảnh Reflections khó hiểu rồi coi đó là cách sửa đã chứng minh. Reflection Capture lưu ảnh môi trường và tái chiếu theo vùng ảnh hưởng; đó là một phương pháp có giả định khác. Nếu sản phẩm dùng nhánh ấy, lập lab và snapshot riêng. [Epic: Reflections Captures, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/reflections-captures-in-unreal-engine?application_version=5.6).

### 8.4. Bàn giao và đường quay về

Người dựng lab giao danh mục asset, map và baseline; người thực hành giao phiếu A–B–A cùng ảnh; người duyệt kiểm phạm vi câu hỏi và mức kết luận. Một người có thể giữ nhiều vai trò trong bài học, nhưng phải thực hiện các bước kiểm khác nhau, không tự bỏ cổng vì đã nhớ mình làm gì.

Nếu ứng viên được giữ, tạo revision mới từ nền có thay đổi được duyệt; không đổi tên Test thành Base mà không ghi những gì còn trong đó. Nếu ứng viên bị bỏ, khôi phục map và assignment; giữ hồ sơ thất bại để người khác không thử lại cùng một cách mà không biết.

Khi thiếu máy đích, bàn giao có thể hoàn chỉnh về **hồ sơ Editor**, với packaged validation và hiệu năng vẫn NOT RUN/NOT MEASURED. Không lấp phần thiếu bằng ảnh viewport. Người nhận phải biết chính xác họ đang nhận một giả thuyết có bằng chứng hay một bản phát hành đã nghiệm thu.

## 9. Bộ nghiệm thu độc lập cho hiện vật và hồ sơ

Tất cả kết quả trong cột cuối khởi đầu NOT RUN. Người kiểm chỉ đổi sau khi thực hiện thật và gắn bằng chứng. Một mục “đã viết quy trình” không được biến thành “đã chạy PASS”.

| ID | Tiêu chí | Bằng chứng tối thiểu | Kết quả ban đầu |
| --- | --- | --- | --- |
| D01 | Có engine version, renderer, RHI, thiết bị | Phiếu môi trường đọc được | NOT RUN |
| D02 | Map nền có đúng 18 Actor của lab | Danh mục/Outliner và giải thích Actor hệ thống | NOT RUN |
| D03 | Primitive có kích thước thực đúng | Bảng kiểm kích thước, không chỉ scale | NOT RUN |
| D04 | Material graph và instance khớp thiết kế | Asset path, giá trị số, assignment | NOT RUN |
| D05 | Chỉ hai đèn tham gia, không có nguồn mẫu sót | Outliner và Details | NOT RUN |
| D06 | Camera cuối đã khóa, override hậu kỳ rõ | Transform và snapshot | NOT RUN |
| D07 | Không có công việc biên dịch làm ảnh nền chưa ổn định | Ghi điều kiện chụp thực tế | NOT RUN |
| D08 | Mọi ảnh có revision, camera, state và mode | Danh mục ảnh mở được | NOT RUN |
| D09 | Có ít nhất ba case độc lập | Ba phiếu không cộng dồn thay đổi | NOT RUN |
| D10 | Mỗi case thử có A, B, A2 hoặc lý do dừng | Ảnh và giá trị cũ/mới | NOT RUN |
| D11 | Một case vật liệu kiểm được assignment/đầu vào | Phiếu MAT-A hoặc MAT-B | NOT RUN |
| D12 | Một case bóng kiểm đúng thuộc tính và Actor | Phiếu SHADOW-A | NOT RUN |
| D13 | Có kiểm kê biểu diễn khả dụng, không ép nhánh thiếu hỗ trợ | Phiếu REP-A và trạng thái hỗ trợ | NOT RUN |
| D14 | Có ít nhất một kết luận nêu phần chưa chứng minh | Phần giới hạn của phiếu | NOT RUN |
| D15 | Khôi phục sạch cả giá trị và liên kết asset | Đối chiếu Base/Test/A2 | NOT RUN |
| D16 | Trở lại Lit, tắt overlay trước mọi việc đo khác | Ảnh cuối và xác nhận trạng thái | NOT RUN |
| D17 | Không có kết quả Editor được gọi là packaged PASS | Phiếu phạm vi bàn giao | NOT RUN |
| D18 | Người nhận có thể mở lại case mà không cần hỏi tác giả | Kiểm tra chéo bằng bộ hồ sơ | NOT RUN |

D09 không bắt buộc mọi case phải tìm ra bug. Ví dụ MAT-A có thể chứng minh đường đọc dữ liệu, SHADOW-A hỗ trợ một giả thuyết có phạm vi, REP-A không thấy vấn đề trong vùng đã khảo sát. Một bộ kết quả trung thực như vậy tốt hơn ba kết luận “đã sửa” không có khôi phục.

Nếu thiếu VSM hoặc Lumen trên cấu hình được phép dùng, không điền PASS cho công cụ không chạy. Ghi phần bị giới hạn, hoàn thành những case được hỗ trợ và bàn giao rõ bài thực hành chưa phủ đầy đủ nhánh theo thiết kế. Việc thay nền tảng hoặc chọn phương pháp thay thế cần một revision và tiêu chí riêng.

### 9.1. Cổng phản biện trước khi đóng hồ sơ

Người nhận chọn ngẫu nhiên một case và trả lời ba câu: thay đổi chính xác là gì; ảnh nào chứng minh đang nhìn đúng lớp; điều gì vẫn có thể giải thích kết quả? Nếu phải suy từ trí nhớ của tác giả để trả lời, hồ sơ chưa đủ.

Sau đó chọn một ảnh không có chú thích kết luận và tìm lại mode từ tên/phiếu. Nếu không làm được, ảnh ấy không có ngữ cảnh dùng lại. Không sửa bằng cách nhớ rồi điền hàng loạt; kiểm tra nguồn hoặc đánh dấu ảnh không xác định.

Cuối cùng, mở baseline theo danh mục và kiểm tra một assignment quan trọng. Một map đẹp nhưng phụ thuộc vào instance thử đã bị xóa không phải hiện vật có thể tái lập.

## Lỗi thường gặp và cách sửa

### Lỗi 1. Chụp hai mode rồi coi là trước–sau

**Triệu chứng:** ảnh A ở Lit, ảnh B ở Lighting Only, kết luận bóng đã giảm. **Nguyên nhân:** hai mode đổi hợp đồng hiển thị. **Hậu quả:** khác biệt ảnh bị quy cho một thay đổi nội dung chưa được kiểm.

**Cách sửa:** tạo cặp A/B trong cùng mode trước. Dùng các mode khác làm bằng chứng bổ trợ với nhãn riêng, rồi quay về Lit kiểm lại. Nếu chỉ còn cặp sai, giữ nó như ảnh khám phá và thu lại lượt hợp lệ.

### Lỗi 2. Dùng màu overlay như thang điểm phổ quát

**Triệu chứng:** thấy vùng đỏ hoặc hồng là tăng chất lượng toàn dự án. **Nguyên nhân:** không đọc chú giải của mode cụ thể. **Hậu quả:** đổi nhiều biến nhưng chưa trả lời vùng đó biểu diễn gì.

**Cách sửa:** ghi tên mode, chú giải, đối tượng/đèn đang chọn và câu hỏi. Chỉ tạo nhánh thay đổi khi đã có giả thuyết phân biệt được. Không có ý nghĩa màu đã xác nhận thì chưa kết luận.

### Lỗi 3. Sửa instance dùng chung trong một map “bản sao”

**Triệu chứng:** sau khi thử B, mở Base thấy vật liệu cũng đổi. **Nguyên nhân:** map nhân bản vẫn tham chiếu cùng asset. **Hậu quả:** mất mốc A, A2 không còn được định nghĩa độc lập.

**Cách sửa:** khôi phục asset từ mốc được ghi, tạo instance thử riêng và xác nhận assignment. Thu lại case; không chỉ nhân bản thêm map vì cách đó không tách tham chiếu material.

### Lỗi 4. Khôi phục số nhưng quên khôi phục assignment

**Triệu chứng:** ảnh gần giống nền nhưng hiện vật vẫn dùng MI_TestSurface. **Nguyên nhân:** chỉ đối chiếu màu nhìn thấy. **Hậu quả:** một sửa đổi tiếp theo trên asset thử âm thầm làm baseline trôi.

**Cách sửa:** cổng rollback phải kiểm label, asset path, slot và giá trị cần thiết. Assignment là một phần của trạng thái, không phải chi tiết phụ có thể bỏ qua.

### Lỗi 5. Để camera hoặc exposure trôi giữa ảnh

**Triệu chứng:** phản xạ “đã đúng” sau khi người thực hành kéo góc nhìn; vùng tối thay đổi sau chỉnh bù sáng. **Nguyên nhân:** điều kiện quan sát bị dùng như cách chữa lỗi. **Hậu quả:** không phân biệt được cải thiện nội dung với cải thiện góc chụp.

**Cách sửa:** hủy tính hợp lệ của cặp, khôi phục transform và snapshot exposure, thu lại. Muốn chọn camera mới thì tăng revision và có baseline mới cho camera đó.

### Lỗi 6. Ép xuất hiện một lỗi mà lab không tái hiện

**Triệu chứng:** thêm nhiều thay đổi cho đến khi có ảnh “đúng đáp án”. **Nguyên nhân:** hiểu bài như nhiệm vụ tạo artifact lỗi bắt buộc. **Hậu quả:** kết luận không còn liên hệ với case ban đầu.

**Cách sửa:** dùng NOT_REPRODUCED hoặc NO_ISSUE_OBSERVED đúng phạm vi. Nêu điều kiện đã thử và bước mới nếu cần. Không có lỗi trong một phòng nhỏ không chứng minh hệ thống không bao giờ có vấn đề.

### Lỗi 7. Coi biểu diễn khác tam giác là bằng chứng sai tuyệt đối

**Triệu chứng:** mọi khác biệt trong distance field đều bị gán là bug rendering. **Nguyên nhân:** bỏ qua mục đích và mức xấp xỉ của biểu diễn. **Hậu quả:** tốn công sửa vùng không liên quan triệu chứng hoặc tăng dữ liệu không có tiêu chí.

**Cách sửa:** nối khác biệt với vùng ảnh, yêu cầu sản phẩm và phép thử có phạm vi. Nếu chưa nối được, bàn giao như giả thuyết, không như nguyên nhân đã chứng minh.

### Lỗi 8. Đo chi phí trong lúc visualization còn bật

**Triệu chứng:** dùng số FPS của ảnh overlay để khẳng định một nhánh nhanh hơn. **Nguyên nhân:** trộn công việc chẩn đoán với đo hiệu năng. **Hậu quả:** số đo chứa tác động của công cụ và điều kiện chưa chuẩn hóa.

**Cách sửa:** giữ ảnh chẩn đoán cho câu hỏi của nó, tắt overlay, xác nhận trạng thái Lit rồi lập lượt đo riêng. Bài này không có benchmark nên để hiệu năng NOT MEASURED.

### Lỗi 9. Chọn sai đèn trong ảnh dữ liệu bóng

**Triệu chứng:** phiếu nói PL_Key nhưng overlay đang theo đèn khác hoặc không rõ lựa chọn. **Nguyên nhân:** không ghi trạng thái selection và nguồn override. **Hậu quả:** suy nguyên nhân từ dữ liệu không biết thuộc về ai.

**Cách sửa:** xác định phạm vi ảnh theo giao diện/tài liệu đúng phiên; lưu tên đèn và điều kiện chọn. Nếu không thể xác nhận, ảnh không đủ dùng cho kết luận về một đèn cụ thể.

### Lỗi 10. Đóng hồ sơ bằng một câu “fixed”

**Triệu chứng:** không có A2, giới hạn hay nhánh chưa kiểm. **Nguyên nhân:** ưu tiên một nhãn hoàn thành hơn khả năng kiểm tra lại. **Hậu quả:** người nhận không biết có thể giữ thay đổi ở đâu hoặc phải làm gì khi lỗi quay lại.

**Cách sửa:** kết luận phải nêu revision, vùng/camera, thay đổi giữ hay bỏ, bằng chứng, rủi ro còn mở và điều kiện kiểm lại. Một INCONCLUSIVE có bước tiếp cụ thể tốt hơn một “fixed” không thể xác minh.

## Bài thực hành

Không xem phần tự đối chiếu trước khi hoàn thành phiếu của mình. Các bài dùng dữ kiện riêng; không cộng dồn thay đổi giữa bài này với bài khác.

### Bài 1. Chọn lớp trước khi chọn cách sửa

Một phiếu ghi: “quả cầu A có vùng tối ở C_Surface; chưa có ảnh buffer; người dựng đề nghị tăng PL_Key gấp đôi.” Viết hai giả thuyết khác nhau và hai quan sát đầu tiên giúp phân biệt. Chỉ ra ít nhất một kết luận chưa được phép nói.

### Bài 2. Kiểm tra tính hợp lệ của cặp ảnh

Ảnh A chụp Lit tại 1600×900, camera theo baseline. Ảnh B chụp Reflections tại 1920×1080, camera xoay thêm 5 độ. Người chụp nói đã sửa roughness. Nêu các sai khác làm cặp này không đủ chứng minh, rồi thiết kế một lượt thay thế với A–B–A.

### Bài 3. Mốc nền bị đổi bởi material dùng chung

Bạn nhân bản map, sửa DiagBaseColor trong MI_DiagNeutral rồi thấy Base cũng đổi. Hãy viết kế hoạch khôi phục và thiết kế lại nhánh Test. Vì sao tạo thêm một map thứ ba chưa chắc giải quyết vấn đề?

### Bài 4. Không tìm thấy khác biệt screen traces

Trong một lượt hợp lệ, bật/tắt tùy chọn screen traces của Reflections không tạo khác biệt nhìn thấy ở camera đã chọn. Hãy viết kết luận 3–5 câu, gồm điều đã thử, điều chưa chứng minh và một bước tiếp theo không làm mất hồ sơ cũ.

### Bài 5. Bàn giao với nhánh thiếu hỗ trợ

Máy học tập làm được MAT-A và SHADOW-A bằng công cụ khả dụng nhưng không hỗ trợ nhánh Lumen dự kiến. Hãy ghi trạng thái cho ba case, nêu phần hiện vật có thể bàn giao và phần không được gọi là hoàn thành đầy đủ. Không đề xuất ép tính năng không được hỗ trợ.

<details>
<summary>Gợi ý đối chiếu và lý do cho năm bài thực hành</summary>

**Bài 1:** Có thể xét dữ liệu màu/normal của material và thành phần chiếu sáng/che sáng. Đầu tiên kiểm assignment cùng Base Color ở vùng đã ghi; sau đó chọn Lighting Only hoặc dữ liệu bóng theo câu hỏi cụ thể. Chưa được nói PL_Key quá yếu hoặc Lumen hỏng. Tăng đèn ngay sẽ thêm một biến khi đầu vào chưa được xác nhận.

**Bài 2:** Cặp khác mode, kích thước pixel và góc camera; do đó không tách được tác dụng của roughness. Chốt camera/exposure/resolution, ghi A trong Lit và Roughness; ở Test chỉ đổi roughness trên instance riêng, ghi B cùng hai mode; khôi phục assignment/giá trị và ghi A2. Ảnh Reflections cũ có thể giữ như khám phá, không giả làm ảnh trước–sau.

**Bài 3:** Tìm mốc giá trị/asset của baseline đã lưu và khôi phục có kiểm tra, không đoán bằng mắt. Tạo instance thử riêng, gán đúng slot trong Test và không sửa parent dùng chung. Xác minh Base vẫn trỏ nền. Map thứ ba vẫn có thể trỏ cùng asset, nên nhân bản map không tự cô lập dữ liệu vật liệu.

**Bài 4:** Kết luận phù hợp là chưa quan sát khác biệt ở revision, camera, vùng và cấu hình đã ghi. Không khẳng định tùy chọn không hoạt động hoặc không bao giờ ảnh hưởng. Có thể thiết kế một revision với vùng quan sát phân biệt tốt hơn sau khi kiểm dữ liệu liên quan; giữ lượt cũ cùng kết quả âm thay vì thay ảnh để trông như đã có tác dụng từ đầu.

**Bài 5:** Hai case thực hiện thật được ghi theo kết quả và bằng chứng thực, không mặc định PASS từ đề bài. Nhánh Lumen là SKIPPED_WITH_REASON/UNSUPPORTED có cấu hình kèm theo. Bàn giao map, material và hồ sơ Editor trong phạm vi làm được; nêu phần biểu diễn Lumen còn thiếu, vai trò nhận xử lý và điều kiện thử lại. Không gọi toàn bộ nhánh thiết kế hay bản đóng gói đã nghiệm thu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ảnh chẩn đoán phải có tên mode ngay cả khi màu ảnh “rất đặc trưng”?
2. A2 có vai trò gì ngoài việc làm hồ sơ trông đầy đủ?
3. Vì sao đổi Cast Shadow và ẩn Actor không phải cùng một phép thử?
4. Một vùng màu nổi bật trong overlay có tự đủ chứng minh lỗi sản phẩm không?
5. Tại sao giữ ảnh NOT_REPRODUCED có ích cho nhóm?
6. Khi một chế độ không có trên máy, vì sao không nên coi chế độ gần giống là thay thế tương đương?
7. Một kết quả Editor hợp lệ còn thiếu gì để thành kết luận về thiết bị đích?
8. Vì sao assignment material cần nằm trong cổng khôi phục?

<details>
<summary>Đáp án giải thích cho tám câu tự kiểm tra</summary>

1. Màu có ý nghĩa theo mode và chú giải; cùng màu có thể biểu diễn dữ liệu khác. Tên mode giữ được hợp đồng quan sát khi ảnh tách khỏi phiên làm việc.
2. A2 kiểm rằng trạng thái đã trở về nền và hỗ trợ nhận định về tính lặp lại của khác biệt. Nếu A2 không khớp điều kiện A, có thể đang có biến trôi hoặc khôi phục thiếu.
3. Cast Shadow thay đổi một thuộc tính được chọn; ẩn Actor có thể loại cả hình học nhìn thấy và nhiều đóng góp khác. Hai can thiệp trả lời hai câu hỏi khác nhau.
4. Chưa. Cần hiểu nó biểu diễn gì, có liên quan triệu chứng không và có vi phạm tiêu chí hình ảnh hay không.
5. Nó lưu điều kiện đã kiểm và giới hạn chưa tái hiện, tránh lặp công việc không có ngữ cảnh. Nó không phủ nhận báo cáo trên cấu hình khác.
6. Hợp đồng và điều kiện hỗ trợ có thể khác. Cần ghi giới hạn, chọn kế hoạch thay thế rõ ràng hoặc thử lại trên cấu hình phù hợp.
7. Còn cấu hình phát hành, bằng chứng trên thiết bị, tiêu chí và quy trình kiểm tương ứng. Ảnh viewport không thay các phần đó.
8. Hai instance có thể cho ảnh giống hiện tại nhưng mang liên kết thay đổi khác về sau. Khôi phục đúng giá trị mà sai asset chưa khôi phục đúng trạng thái.

</details>

## Checklist nghiệm thu

- [ ] Triệu chứng có vùng ảnh, camera, revision và giới hạn quan sát.
- [ ] Engine, renderer, RHI và cấu hình thực tế được ghi, không suy từ tên menu.
- [ ] Kiểm kê Actor và asset khớp baseline.
- [ ] Transform camera cuối và các nguồn exposure override được xác nhận.
- [ ] Mỗi ảnh có state và mode, ảnh chú thích có bản gốc.
- [ ] Mỗi lượt thử chỉ đổi biến đã định trước.
- [ ] Các case không cộng dồn thay đổi ngoài kế hoạch.
- [ ] Assignment material và thuộc tính đã được kiểm khi rollback.
- [ ] Kết luận phân biệt quan sát với giả thuyết và nguyên nhân được hỗ trợ.
- [ ] Nhánh thiếu hỗ trợ được ghi rõ, không đánh PASS thay.
- [ ] Lit được kiểm lại sau khi tắt công cụ chẩn đoán.
- [ ] Phần hiệu năng và packaged chưa chạy giữ đúng trạng thái chưa đo/chưa kiểm.
- [ ] Có vai trò nhận xử lý, điều kiện kiểm lại và vị trí hồ sơ.

## 10. Tổng kết

Chẩn đoán tốt không bắt đầu bằng “tăng thông số nào”, mà bằng **một câu hỏi có thể phân biệt, một lớp dữ liệu phù hợp và một phép thử có đường quay về**. Phòng MuseumRenderDiagnosis nhỏ có chủ đích: người học kiểm kê được toàn bộ dữ liệu và biết tại sao mỗi thay đổi xuất hiện trong ảnh.

## Tài liệu tham khảo

Các trang Epic dưới đây đã được mở đối chiếu theo nhánh 5.6 khi soạn; khi dùng phiên bản khác hãy kiểm lại nội dung và tên giao diện:

- [Viewport Modes](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-modes-in-unreal-engine?application_version=5.6): hợp đồng các cách xem và dữ liệu bề mặt.
- [Lumen Technical Details](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine?application_version=5.6): các biểu diễn và công cụ xem của Lumen.
- [Mesh Distance Fields](https://dev.epicgames.com/documentation/en-us/unreal-engine/mesh-distance-fields-in-unreal-engine?application_version=5.6): biểu diễn khoảng cách và các giới hạn cần đọc.
- [Virtual Shadow Maps](https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine?application_version=5.6): dữ liệu bóng, visualization và lưu ý khi đo.
- [Auto Exposure](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6): chế độ phơi sáng và các nguồn điều khiển liên quan.
- [Material Properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-properties?application_version=5.6): thuộc tính xác định cách material tham gia dựng ảnh.
- [Reflections Captures](https://dev.epicgames.com/documentation/en-us/unreal-engine/reflections-captures-in-unreal-engine?application_version=5.6): phương pháp capture riêng, không nhầm với mọi nhánh phản xạ.
