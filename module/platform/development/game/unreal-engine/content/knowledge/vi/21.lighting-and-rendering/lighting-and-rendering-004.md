# Lựa chọn ánh sáng tính trước khi phù hợp với nền tảng và nội dung

> **Trọng tâm:** Chọn ánh sáng tính trước vì một hợp đồng nội dung ổn định và một đường kết xuất đã xác nhận, không chỉ vì cảnh trông đẹp trong Editor. Sản phẩm của bài là một phòng bảo tàng ảo nhỏ, các đèn chiếu đều và liên tục, kèm hồ sơ quyết định dùng hoặc không dùng lightmap.

> **Nguyên tắc cốt lõi:** “Tính trước” chuyển một phần công việc sang lúc tạo dữ liệu; nó không làm toàn bộ khung hình, bộ nhớ, quá trình dựng nội dung hay việc phát hành trở nên miễn phí.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt dữ liệu chiếu sáng trên bề mặt, dữ liệu chiếu sáng trong không gian và những thành phần vẫn được xử lý lúc chạy.
- Đánh giá mức ổn định của đèn, hình học và vật liệu trước khi chọn Static, Stationary hoặc một phương án động.
- Đọc điều kiện hỗ trợ theo phiên bản Unreal Engine, đường kết xuất và thiết bị đích, thay vì suy từ cấu hình máy dựng cảnh.
- Dựng một phòng triển lãm bằng tài nguyên cơ bản trong Unreal Editor, chuẩn bị UV và ngân sách lightmap, rồi lập quy trình build có thể lặp lại.
- Tách cấu hình đề xuất, kết quả kỳ vọng và bằng chứng quan sát thực tế trong hồ sơ nghiệm thu.
- Phân tích lỗi UV, dữ liệu cũ, mật độ texel và phạm vi áp dụng của ánh sáng tính trước mà không che lỗi bằng tăng mọi thiết lập.
- Đưa ra một quyết định có điều kiện, nêu rõ khi nào phải mở lại quyết định đó.

## 1. Đặt vấn đề từ nội dung, không từ nút Build

Một bảo tàng ảo có phòng trưng bày gốm, tường cố định và hệ đèn trần không đổi trong suốt lượt tham quan là ứng viên hợp lý để khảo sát lightmap. Màu ánh sáng, vị trí bệ, hình dáng phòng và vật liệu nền có thể được chốt trước khi xuất bản. Nhóm làm nội dung có cơ hội xây dựng dữ liệu ánh sáng sau khi chốt cảnh, kiểm tra rồi phát hành cùng dữ liệu đó.

Một phòng khác cho người học thay đổi bố cục bệ ngay trong ứng dụng lại có hợp đồng khác. Dữ liệu ánh sáng được tạo cho bố cục ban đầu không tự trở thành dữ liệu đúng cho bố cục mới. Đây là vấn đề **tính đúng đắn của nội dung**, không chỉ là vấn đề GPU có đủ nhanh hay không.

Trong module GAME_UNREAL_ENGINE, lựa chọn này ảnh hưởng đồng thời đến tổ chức Actor/Component, cách nhóm Blueprint thay đổi cảnh, vòng lặp của nghệ sĩ môi trường, quá trình kiểm thử và đóng gói. Một Blueprint chuyển bệ từ Static sang Movable không chỉ đổi một nhãn trong Details. Nó thay đổi giả định về phần nào của cảnh có thể được coi là bất biến.

Bài dùng **Unreal Engine 5.6 làm mốc tài liệu**, trên một project học tập riêng, map thường không dùng World Partition. Đây là mốc để mô tả thao tác và giới hạn, không phải khẳng định phiên bản mới nhất hay mọi bản UE5 có hành vi giống nhau. Các trang Epic được mở kiểm tra ở nhánh 5.6 khi biên soạn. Nếu dùng bản khác, ghi lại phiên bản thực tế rồi đối chiếu đúng nhánh tài liệu trước khi áp dụng.

**Trạng thái bằng chứng của chính bài này:** đây là đặc tả thực hành và phương án kiểm tra. Không có phiên Unreal Editor, lighting build, cook, packaged runtime hay phép đo hiệu năng nào được thực hiện thay người đọc. Mọi số tọa độ, cường độ và độ phân giải bên dưới là **đầu vào thiết kế đề xuất**. Các ô kết quả để `NOT RUN` hoặc `NOT MEASURED` cho đến khi có quan sát thật.

### 1.1. Ba câu hỏi quyết định ban đầu

1. **Cái gì được phép thay đổi lúc chạy?** Phân biệt thay đổi camera, thay đổi đối tượng trưng bày, thay đổi đèn và thay đổi cấu trúc phòng. Camera di chuyển không có nghĩa tất cả ánh sáng phải động.
2. **Đường kết xuất nào thực sự được phát hành?** Ghi nền tảng, RHI, renderer, cấu hình chất lượng và phiên bản engine. Một ảnh chụp Desktop Editor không thay cho kiểm tra trên thiết bị.
3. **Nhóm có chịu được chi phí tạo lại dữ liệu không?** Một cập nhật tường nhỏ có thể buộc tạo lại ánh sáng và kiểm tra lại cảnh liên quan. Không có người chịu trách nhiệm dữ liệu build thì lựa chọn tính trước chưa hoàn chỉnh.

## 2. Mô hình tư duy: phần nào được tính trước?

### 2.1. Lightmap không phải ảnh chụp màn hình

Lightmap lưu dữ liệu ánh sáng để áp lên bề mặt hình học. Nó không lưu một ảnh cố định của camera. Người tham quan vẫn có thể nhìn bệ từ nhiều phía; renderer vẫn cần dựng hình học, lấy mẫu vật liệu, lấy mẫu dữ liệu ánh sáng và tạo ảnh theo camera hiện tại.

Theo tài liệu Static Light Mobility của Epic cho UE 5.6, đèn Static được Lightmass tính trước vào lightmap; đèn đó không được di chuyển hay cập nhật trong gameplay. Bài dùng ràng buộc này như một hợp đồng nội dung. Không diễn giải nó thành cam kết “toàn bộ cảnh tốn 0 ms”, vì còn nhiều công việc kết xuất khác. [Epic: Static Light Mobility, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-light-mobility-in-unreal-engine?application_version=5.6).

Một bệ Static đặt đúng chỗ lúc build có thể nhận dữ liệu trên bề mặt phù hợp với vị trí ấy. Nếu kéo bệ sang chỗ khác sau đó, phải coi dữ liệu liên quan là cần đánh giá lại. Chỉ thấy viewport còn sáng không chứng minh dữ liệu đã đúng.

### 2.2. Ba lớp dữ liệu cần phân biệt

| Lớp | Câu hỏi nó giải quyết | Điều không nên suy ra |
| --- | --- | --- |
| Surface lightmap | Bề mặt cố định nhận ánh sáng tính trước như thế nào? | Không cập nhật tùy ý theo bố cục mới |
| Dữ liệu chiếu sáng trong thể tích | Vật thể động nhận thành phần gián tiếp đã lưu tại vị trí hiện tại ra sao? | Không phải GI động đầy đủ của mọi thay đổi |
| Thành phần thời gian thực | Đối tượng, phản chiếu, bóng hoặc hiệu ứng nào còn phải xử lý khi chạy? | Chọn bake không tự xóa mọi chi phí khác |

Volumetric Lightmap là ví dụ của lớp thứ hai. Nó lưu mẫu ánh sáng trong không gian khi build và nội suy khi chiếu sáng vật thể động. Nó không khiến vật thể động được “bake vào UV” giống tường Static, cũng không giải quyết tự động mọi bóng động. [Epic: Volumetric Lightmaps, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/volumetric-lightmaps-in-unreal-engine?application_version=5.6).

### 2.3. Static, Stationary và Movable là hợp đồng khác nhau

- **Static:** phù hợp với các đèn của bài thực hành vì vị trí, hướng, màu và cường độ đều được giữ nguyên.
- **Stationary:** dành cho trường hợp vị trí đèn cố định nhưng một số thuộc tính được phép đổi. Nó kết hợp thành phần tính trước với thành phần động; không được xem như Static có thêm một nút miễn phí.
- **Movable:** dành cho nhu cầu thay đổi không đáp ứng hợp đồng của hai nhóm trước, với phương án ánh sáng động tương ứng cần được thiết kế riêng.

Tài liệu Stationary của Epic mô tả chiếu sáng trực tiếp động cùng phần gián tiếp tính trước. Vì vậy đổi màu hoặc cường độ Stationary lúc chạy không đồng nghĩa phần gián tiếp đã lưu được tính lại theo thay đổi đó. Đây là lý do phòng triển lãm của bài không dùng đèn đổi màu để chứng minh “bake vẫn cập nhật”. [Epic: Stationary Light Mobility, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/stationary-light-mobility-in-unreal-engine?application_version=5.6).

### 2.4. Không trộn lẫn Lightmass và Lumen

Lumen là một lựa chọn GI động khác, không phải tên mới của Lightmass. Ở cấu hình được tài liệu UE 5.6 mô tả, bật Lumen làm đóng góp static lighting tính trước bị vô hiệu hóa và lightmap bị ẩn. Nếu đang kiểm tra lightmap, phải kiểm tra cấu hình GI thực tế trước khi kết luận bản build hỏng. [Epic: Lumen Global Illumination and Reflections, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine?application_version=5.6).

Để cô lập bài thực hành, ta chọn Dynamic Global Illumination Method = None, Reflection Method = None, không dùng ánh sáng môi trường động, không dùng fog và không dùng vật liệu phát sáng. Đây là **cấu hình thí nghiệm tối giản**, không phải khuyến nghị phát hành mọi bảo tàng với phản chiếu tắt.

## 3. Chọn phương án bằng một cổng quyết định có điều kiện

### 3.1. Ma trận nội dung của bảo tàng

Bảng sau là dữ liệu thiết kế của tình huống, không phải bảng tính năng engine:

| Thành phần | Trạng thái trong bản cơ sở | Nếu yêu cầu thay đổi |
| --- | --- | --- |
| Tường, sàn, trần | Cố định trước build | Sửa Editor rồi tạo lại và nghiệm thu dữ liệu |
| Ba bệ trưng bày | Cố định trong cả lượt xem | Xem lại hợp đồng nếu cho phép kéo thả |
| Ba hiện vật hình cầu | Cố định, vật liệu đục | Tách nhánh kiểm tra Movable nếu cần xoay |
| Bốn bộ đèn trần | Chiếu liên tục, màu và cường độ không đổi | Không tiếp tục coi là đèn Static nếu cho đổi lúc chạy |
| Camera | Đổi góc nhìn | Giữ dữ liệu ánh sáng, kiểm tra nhiều góc |
| Nhãn thông tin | Đọc qua tài liệu hoặc giao diện riêng | Không dùng nhãn emissive làm nguồn sáng trong thí nghiệm |

Một yêu cầu mới phải được phân loại theo dòng trong bảng. “Chỉ thêm tương tác” là mô tả quá mơ hồ: tương tác mở một bảng thông tin khác với tương tác di chuyển bệ.

### 3.2. Đầu vào nền tảng tối thiểu

Trước khi xây cảnh, điền một bản ghi như sau:

```text
DecisionId: MUSEUM-PRECOMPUTED-01
EngineVersion: NOT RECORDED
EditorHostOS: NOT RECORDED
TargetPlatform: Windows Desktop (candidate)
TargetDevice: NOT RECORDED
RHI: NOT RECORDED
Renderer: Desktop Deferred (candidate)
ResolutionAndScalability: NOT RECORDED
ContentContract: fixed room / fixed exhibits / steady fixed lights
LightingCandidate: CPU Lightmass / Static
BuildExecuted: NOT RUN
PackagedTargetExecuted: NOT RUN
PerformanceMeasured: NOT MEASURED
DecisionState: CANDIDATE, not approved for release
```

Epic cung cấp bảng tính năng theo Desktop và Desktop XR nhưng cũng nhấn mạnh phải đọc tài liệu riêng của tính năng. Vì vậy không mang một ô hỗ trợ Desktop sang Mobile hoặc XR khác và coi là bảo đảm tương đương. [Epic: Supported Features by Rendering Path: Desktop and Desktop XR, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/supported-features-by-rendering-path-for-desktop-with-unreal-engine?application_version=5.6).

Đối với Mobile, XR hay thiết bị đặc thù, bài yêu cầu một vòng khảo sát riêng theo đúng renderer và phiên bản. Không có thiết bị tương ứng thì kết luận là **chưa xác nhận cho nền tảng đó**, không phải “chắc chạy vì đã bake”. Đặc biệt, quy trình tạo dữ liệu trên máy làm nội dung và khả năng đọc dữ liệu của bản đóng gói là hai phần cần kiểm chứng độc lập.

### 3.3. Sơ đồ ra quyết định

```mermaid
flowchart TD
    A[Chốt nội dung phòng triển lãm] --> B{Đèn và hình học có ổn định?}
    B -- Không --> C[Tách phần động và xét phương án khác]
    B -- Có --> D[Ghi engine renderer và thiết bị đích]
    D --> E{Đường phát hành hỗ trợ phương án?}
    E -- Chưa rõ --> F[Tra tài liệu và thử trên thiết bị]
    E -- Có --> G[Chuẩn bị UV và ngân sách dữ liệu]
    G --> H[Dựng map cô lập và khóa điều kiện so sánh]
    H --> I[Build kiểm tra trong Editor]
    I --> J{Dữ liệu đúng và còn hiệu lực?}
    J -- Không --> K[Sửa một nguyên nhân rồi build lại]
    K --> I
    J -- Có --> L[Kiểm tra bản đóng gói và đo riêng]
    L --> M{Đạt tiêu chí nền tảng và quy trình?}
    M -- Không --> C
    M -- Có --> N[Chấp thuận có điều kiện và lưu bằng chứng]
```

Mũi tên quay lại là phần quan trọng. Chấp thuận lightmap không phải quyết định vĩnh viễn. Bố cục mới, đèn đổi màu, phiên bản engine mới hoặc mục tiêu dung lượng mới đều có thể mở lại cổng quyết định.

### 3.4. Khi nên ưu tiên khảo sát, khi nên dừng

**Đáng khảo sát:** nội thất nhỏ, vật thể phần lớn cố định, ánh sáng ổn định, nhóm có thể tạo lại dữ liệu sau chỉnh sửa, đã có kế hoạch quản lý texture và kiểm tra gói.

**Nên dừng để đổi thiết kế hoặc chia phần:** yêu cầu chỉnh vị trí mọi đồ vật lúc chạy; hình học liên tục được tạo mới; đèn nền đổi tùy ý; dự án không có cửa sổ thời gian để build; đường phát hành chưa xác nhận đọc đúng dữ liệu.

**Chưa đủ thông tin:** chỉ biết tên thiết bị nhưng chưa biết renderer; chỉ có ảnh Editor; chỉ có thời gian build của một phòng khác; chỉ nghe rằng công nghệ bake “luôn nhẹ hơn”. Những trường hợp này chưa cho phép kết luận chấp thuận hay bác bỏ.

### 3.5. Chi phí chuyển chỗ, không biến mất

Hồ sơ quyết định nên có năm cột chi phí:

1. **Tạo nội dung:** làm UV, phân loại mobility, đặt mật độ hợp lý.
2. **Tạo dữ liệu:** thời gian build, máy dựng, lưu kết quả và khả năng lặp lại.
3. **Lưu trữ:** dữ liệu ánh sáng trong tài nguyên và bản đóng gói.
4. **Lúc chạy:** truy cập dữ liệu, bộ nhớ, streaming và các phần kết xuất khác.
5. **Bảo trì:** xác định bản build nào khớp revision nội dung nào.

Thời gian build và GPU frame time trả lời hai câu hỏi khác nhau; không cộng chúng như cùng một đại lượng.

## 4. Sản phẩm mẫu: Museum Fixed Light Lab

### 4.1. Kết quả cần bàn giao

Người học sẽ tạo một project Blueprint riêng tên `MuseumFixedLightLab` và một map `L_Museum_Baked`. Không cần C++ hay Blueprint gameplay. Bài tập trung vào quyết định ánh sáng, không biến việc điều chỉnh đèn thành tính năng tương tác.

Gói bàn giao của bài gồm:

- Map phòng triển lãm với đối tượng đặt theo bảng tọa độ.
- Các material đục, Default Lit, không có emissive.
- Danh sách Actor phân loại Static cùng cấu hình đèn chiếu liên tục.
- Bảng xác nhận UV, độ phân giải lightmap và điều kiện project/world.
- Nhật ký build do người học tự thực hiện, có kết quả đọc lại.
- Bộ góc camera kiểm tra, bảng nghiệm thu và biên bản quyết định.
- Một bản sao thử nghiệm dữ liệu hết hiệu lực, tách khỏi map nghiệm thu.

Không cần đưa dữ liệu thử lỗi vào sản phẩm chính. Không sửa project đang làm việc của người khác để hoàn thành bài.

### 4.2. Tổ chức tài nguyên đề xuất

```text
/Game/MuseumFixedLightLab/
    Maps/
        L_Museum_Baked
        L_Museum_Invalidate_Test
    Materials/
        M_Plaster_Neutral
        M_Floor_Gray
        M_Pedestal_Clay
        M_Exhibit_Blue
        M_Fixture_White
    Meshes/
        (chỉ chứa bản sao project nếu cần chỉnh UV)
    Evidence/
        (thư mục quy ước quản lý, không nhập ảnh bằng mọi giá)
```

Bằng chứng có thể lưu bên ngoài Content; không cần nhập ảnh chụp thành Texture trong project.

### 4.3. Điều kiện đầu vào và tiêu chí dừng

Chuẩn bị UE 5.6 có thể mở Editor, project trống có quyền lưu, dung lượng đĩa cho project và dữ liệu tạo thêm. Đọc thông báo lỗi của engine nếu thành phần Lightmass trên máy chưa sẵn sàng. Bài không yêu cầu sửa registry, vô hiệu hóa bảo vệ hệ điều hành, cài plugin lạ hay thay đổi máy dùng chung.

Chỉ bắt đầu lighting build sau khi:

- Đã xác nhận đúng map thường, chưa đưa bài sang World Partition.
- Đã ghi bản engine thực tế và cấu hình rendering.
- Đã nhìn thấy lightmap UV phù hợp ở mesh dùng trong bài.
- Đã lưu project và map.
- Đã chắc không có tiến trình hoặc người khác đang sửa cùng tài nguyên.

Nếu Build Lighting không khả dụng hoặc báo không hỗ trợ cấu hình hiện tại, lưu nguyên thông báo và dừng ở bước chẩn đoán cấu hình. Không chọn ngẫu nhiên một nhóm cờ để ép giao diện hết báo lỗi.

## 5. Dựng phòng triển lãm trong Unreal Editor

### 5.1. Tạo project và khóa phạm vi

1. Tạo project Games → Blank → Blueprint, tên `MuseumFixedLightLab`. Không chọn mẫu Open World. Starter Content không bắt buộc.
2. Tạo một **Empty Level** thông thường, lưu thành `/Game/MuseumFixedLightLab/Maps/L_Museum_Baked`.
3. Đọc World Settings để chắc đây là map thường như đặc tả. Không chuyển một map đang chứa hệ streaming phức tạp sang cấu hình khác để theo bài.
4. Trong Project Settings → Engine → Rendering, tìm `Allow Static Lighting` và bật cho project học tập. Tìm `Dynamic Global Illumination Method`, chọn None; `Reflection Method` chọn None.
5. Không bật GPU Lightmass cho lượt cơ sở. Nếu Editor yêu cầu restart hoặc biên dịch shader sau thay đổi project, lưu và hoàn tất trước khi đi tiếp.
6. Trong World Settings, tìm `Force No Precomputed Lighting`, đảm bảo **không bật**. Đọc lại sau restart.
7. Không thêm Sky Light, Directional Light, Sky Atmosphere, fog, particle hoặc ánh sáng từ emissive. Xóa Actor ngoài đặc tả nếu template đã thêm, nhưng chỉ trong project học tập riêng.
8. Ghi ảnh cấu hình vào bằng chứng `E01_ProjectWorld`. Ghi giá trị thật, không chỉ ghi “đã làm theo bài”.

Dùng tìm kiếm thuộc tính nếu giao diện khác. Đọc cùng lúc cờ cho phép và cờ cấm precomputed lighting; một cờ đúng không bù cho cờ kia sai.

### 5.2. Hình học, đơn vị và hệ tọa độ

Quy ước của bài: 1 Unreal Unit = 1 cm; X là chiều dài phòng, Y là chiều ngang, Z hướng lên. Phòng có khoảng trống bên trong từ X = -500 đến 500, Y = -400 đến 400, Z = 0 đến 400. Các vách dày 20 cm.

Dùng Cube cơ bản có kích thước gốc 100 × 100 × 100 cm. Nếu asset đang dùng có kích thước khác, kiểm tra bounds trong Static Mesh Editor và quy đổi lại scale, không giữ bảng scale một cách máy móc. Các Actor đều không xoay trừ camera. Tường là khối có bề dày, không dùng plane một mặt cho lượt cơ sở.

| Actor label | Mesh | Location X,Y,Z (cm) | Scale X,Y,Z | Material |
| --- | --- | --- | --- | --- |
| SM_Floor | Cube | 0,0,-10 | 10.4,8.4,0.2 | M_Floor_Gray |
| SM_Ceiling | Cube | 0,0,410 | 10.4,8.4,0.2 | M_Plaster_Neutral |
| SM_Wall_XNeg | Cube | -510,0,200 | 0.2,8.4,4 | M_Plaster_Neutral |
| SM_Wall_XPos | Cube | 510,0,200 | 0.2,8.4,4 | M_Plaster_Neutral |
| SM_Wall_YNeg | Cube | 0,-410,200 | 10,0.2,4 | M_Plaster_Neutral |
| SM_Wall_YPos | Cube | 0,410,200 | 10,0.2,4 | M_Plaster_Neutral |
| SM_Pedestal_A | Cube | -250,0,50 | 1,1,1 | M_Pedestal_Clay |
| SM_Pedestal_B | Cube | 0,100,50 | 1,1,1 | M_Pedestal_Clay |
| SM_Pedestal_C | Cube | 250,0,50 | 1,1,1 | M_Pedestal_Clay |
| SM_Exhibit_A | Sphere | -250,0,140 | 0.8,0.8,0.8 | M_Exhibit_Blue |
| SM_Exhibit_B | Sphere | 0,100,140 | 0.8,0.8,0.8 | M_Exhibit_Blue |
| SM_Exhibit_C | Sphere | 250,0,140 | 0.8,0.8,0.8 | M_Exhibit_Blue |

Sphere ở bảng cũng được giả định đường kính gốc 100 cm. Bán kính sau scale là 40 cm; đáy hiện vật ở Z = 100, đúng bằng mặt trên bệ. Kiểm tra bằng kích thước thực của mesh trước khi tin rằng tiếp xúc đã đúng.

Đặt từng Actor bằng Details → Transform, không kéo tay để ước lượng. Đổi label ngay khi đặt. Trong Outliner tạo các folder quy ước `Room`, `Exhibits`, `Fixtures`, `Lighting`, `Review`. Folder chỉ phục vụ tổ chức; không làm thay đổi mobility hoặc trách nhiệm tạo dữ liệu.

Cả 12 Static Mesh Actor trên đặt Mobility = Static, Cast Shadow bật. Không thêm script thay đổi transform. Lưu map trước khi đặt đèn. Nếu muốn nhìn từ ngoài vào khi dựng, có thể tạm ẩn trần trong Editor để thao tác, nhưng trước build phải khôi phục trạng thái đúng và kiểm tra không vô tình loại trần khỏi cảnh cần build.

### 5.3. Material trung tính và hiện vật mẫu

Tạo năm Material ở thư mục Materials. Chọn Surface, Opaque, Default Lit. Với mỗi material, nối Constant3Vector vào Base Color, Constant vào Roughness và Metallic; không nối Emissive Color, Normal hoặc World Position Offset. Nhập thành phần RGB theo giá trị tuyến tính của node, không sao chép nhầm mã màu sRGB thành cùng con số.

| Material | Base Color tuyến tính R,G,B | Roughness | Metallic |
| --- | --- | --- | --- |
| M_Plaster_Neutral | 0.50,0.50,0.50 | 0.85 | 0 |
| M_Floor_Gray | 0.28,0.28,0.28 | 0.80 | 0 |
| M_Pedestal_Clay | 0.40,0.28,0.18 | 0.80 | 0 |
| M_Exhibit_Blue | 0.10,0.24,0.40 | 0.65 | 0 |
| M_Fixture_White | 0.60,0.60,0.60 | 0.80 | 0 |

Apply và Save từng Material. Gán theo bảng Actor. Các giá trị này tạo một cảnh kiểm tra vừa đủ khác màu, không phải tài liệu mô phỏng quang học của một loại gốm thật. Không lấy chúng làm hệ số phản xạ đã được đo ngoài đời.

**Lý do thiết kế 1:** vật liệu đục, ít bóng và không có texture chi tiết giúp tập trung vào phân bố chiếu sáng và lỗi dữ liệu. Một texture tường có các mảng tối vẽ sẵn có thể khiến người xem nhầm vết texture với bóng. Ta tránh biến nhiễu vật liệu thành biến thứ hai trong lần so sánh đầu.

### 5.4. Đèn cố định và mô hình bộ đèn

Đặt bốn Point Light ở các vị trí dưới. Đây là bộ đèn trần tượng trưng, không có nhấp nháy hay hành vi tương tác.

| Label | Location X,Y,Z (cm) | Mobility | Intensity Units | Intensity | Attenuation Radius |
| --- | --- | --- | --- | --- | --- |
| PL_Fixed_A | -250,-180,320 | Static | Lumens | 3000 | 900 cm |
| PL_Fixed_B | 250,-180,320 | Static | Lumens | 3000 | 900 cm |
| PL_Fixed_C | -250,180,320 | Static | Lumens | 3000 | 900 cm |
| PL_Fixed_D | 250,180,320 | Static | Lumens | 3000 | 900 cm |

Để các đèn dùng màu trắng, Use Temperature tắt, inverse squared falloff bật nếu có thuộc tính này trong cấu hình Point Light đang dùng. Source Radius = 10 cm, Source Length = 0, Cast Shadows bật. Không thêm IES, Light Function hoặc animation. Các giá trị cường độ và bán kính là đầu vào thử đầu tiên, chưa phải kết quả tối ưu.

Cho mỗi đèn, đặt một Cube tượng trưng bộ đèn phía trên, label `SM_Fixture_A` đến D. Giữ X,Y như đèn tương ứng, Z = 360, scale = 0.8,0.4,0.1; Mobility Static, material `M_Fixture_White`. Đèn nằm ngoài khối bộ đèn; hình học tượng trưng không bao trùm nguồn sáng.

Kiểm tra trong Outliner có đúng bốn Light Actor. Một đèn mẫu bị quên lại có thể làm toàn bộ bài so sánh sai dù mọi giá trị của bốn đèn mới đều đúng.

**Lý do thiết kế 2:** dùng Point Light để giảm biến về hướng chiếu trong bài quyết định bake. Không có nghĩa Point Light là lựa chọn mỹ thuật tốt nhất cho mọi bảo tàng. Trong sản phẩm thật, có thể dùng loại đèn khác nhưng phải tạo lại và kiểm tra theo thiết kế đó.

### 5.5. Khóa exposure và trạng thái nhìn

Đặt một Post Process Volume, label `PPV_Review`, bật Infinite Extent (Unbound). Trong Exposure, bật override Metering Mode và chọn Manual; đặt Apply Physical Camera Exposure = false, Exposure Compensation = 0. Không thêm exposure compensation curve. Các cài đặt này phục vụ thí nghiệm, không khẳng định mô phỏng camera thật.

Manual exposure cung cấp giá trị cố định thay vì thích nghi theo độ sáng cảnh; thuộc tính Apply Physical Camera Exposure quyết định có dùng thông số camera vật lý hay không. Hãy đọc cả hai, không chỉ đổi một dropdown. [Epic: Auto Exposure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6).

Dùng cùng thiết lập exposure trong tất cả ảnh đối chiếu. Đối với Level Viewport, xác nhận đang dùng Game Settings thay vì một override exposure cục bộ của viewport. Nếu ảnh quá tối hoặc quá sáng để đọc cấu trúc, điều chỉnh **một lần ở giai đoạn thiết lập**, ghi rõ giá trị exposure cuối cùng rồi khóa. Không đổi exposure giữa ảnh trước và sau một lighting build.

Giữ hậu kỳ trung tính và nhất quán; không dùng local exposure, color grading hoặc bloom để che lỗi dữ liệu.

### 5.6. Bốn góc kiểm tra cố định

Đặt bốn CameraActor, không dùng CineCameraActor để tránh thêm biến ống kính vật lý. FOV = 70, không có Post Process override riêng. Bảng Rotation theo Pitch,Yaw,Roll của Unreal:

| Label | Location X,Y,Z (cm) | Rotation Pitch,Yaw,Roll | Mục tiêu |
| --- | --- | --- | --- |
| CAM_Overall | -400,-300,180 | -8,35,0 | Tổng thể ba bệ và phần tường sau |
| CAM_Base_A | -250,-220,110 | -12,90,0 | Tiếp xúc hiện vật A với bệ và bệ với sàn |
| CAM_WallJoint | -320,-250,180 | 0,-135,0 | Góc nối hai vách gần bên |
| CAM_Center | 0,-300,180 | -8,90,0 | Nhìn chính diện bệ B |

Pilot camera để xem và thoát pilot trước khi sửa Actor khác. Nếu đổi tọa độ, lưu thành revision của bộ góc kiểm tra.

Tường không có cửa vì đây là **phòng kiểm chứng** được xem bằng camera đặt sẵn, chưa phải màn chơi tham quan hoàn thiện. Không cần tạo Pawn, input hoặc xuyên vách để hoàn thành tiêu chí ánh sáng. Khi mở rộng thành trải nghiệm tham quan thật, bổ sung lối vào và thiết kế di chuyển là thay đổi nội dung phải kiểm tra lại.

**Lý do thiết kế 3:** cố định camera làm cho ảnh qua các lượt build có cùng vùng quan sát. Một ảnh tổng thể đẹp không đủ phát hiện lỗi ở chân bệ; một ảnh cận cảnh đẹp không chứng minh các góc phòng khác đã đúng. Bốn góc buộc hồ sơ bao phủ cả tổng thể và vùng tiếp xúc.

## 6. Chuẩn bị dữ liệu bề mặt và ngân sách lightmap

### 6.1. Kiểm tra UV trước, không chờ ảnh lỗi

Mở mesh Cube và Sphere trong Static Mesh Editor để **quan sát** UV. Không sửa Engine Content. Trong danh sách UV channels, tìm một kênh có các đảo riêng, không chồng lặp và nằm trong vùng chuẩn dành cho lightmap. Đọc Lightmap Coordinate Index và so khớp với kênh đó. Không mặc định mọi asset luôn dùng index 1.

Lightmap UV có yêu cầu khác UV dùng lặp texture: các mặt cần vùng riêng và khoảng đệm để tránh dữ liệu của các vùng trộn vào nhau. Tăng độ phân giải không chữa được một bản unwrap sai về cấu trúc. [Epic: Understanding Lightmapping, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/understanding-lightmapping-in-unreal-engine?application_version=5.6).

Ghi đúng tài nguyên đang tham chiếu và index đã quan sát vào bảng:

| Mesh dùng trong bài | Asset path thực tế | Số kênh thấy được | Lightmap Coordinate Index | Kiểm tra trực quan |
| --- | --- | --- | --- | --- |
| Cube cơ bản | Người học điền | NOT CHECKED | NOT CHECKED | NOT CHECKED |
| Sphere cơ bản | Người học điền | NOT CHECKED | NOT CHECKED | NOT CHECKED |

Nếu asset cơ bản trên máy không có kênh phù hợp, chưa tiếp tục build. Tạo bản sao vào `/Game/MuseumFixedLightLab/Meshes` bằng thao tác copy/paste tài nguyên trong Content Browser, xác nhận đường dẫn đích nằm trong project và Actor tham chiếu đúng bản sao. Không ghi vào `/Engine`.

Với bản sao có UV nguồn phù hợp, dùng LOD0 → Build Settings → Generate Lightmap UVs; Source Lightmap Index chọn kênh nguồn thực có, Destination chọn kênh đích; Apply Changes rồi kiểm tra lại kênh kết quả. Đặt Lightmap Coordinate Index trỏ đúng kênh đã tạo. Auto-generation **đóng gói lại các đảo sẵn có, không tự cắt cạnh thành đảo mới**; nếu topology UV nguồn không phù hợp, phải sửa unwrap trước. [Epic: Generating Lightmap UVs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/generating-lightmap-uvs-in-unreal-engine?application_version=5.6).

### 6.2. Độ phân giải khởi điểm theo nhóm

Dùng **Overridden Light Map Res** trên từng Actor để tránh sửa mặc định tài nguyên dùng chung. Trong Details tìm đúng thuộc tính; bật override trước khi nhập giá trị. Đọc lại vài Actor thuộc mỗi nhóm để chắc multi-selection không che mất giá trị khác nhau.

| Nhóm Actor | Số lượng | Light Map Resolution khởi điểm |
| --- | --- | --- |
| Sàn và trần | 2 | 256 |
| Bốn vách | 4 | 256 |
| Ba bệ | 3 | 64 |
| Ba hiện vật | 3 | 64 |
| Bốn bộ đèn tượng trưng | 4 | 32 |

Đây là phân bổ ban đầu cho **phòng có 16 mesh** của bài, không phải cấu hình Epic tối ưu sẵn. Nếu tự tạo UV cho bản sao, chọn Min Lightmap Resolution theo mức thấp nhất thực sự dự định sử dụng cho asset đó; không mặc định giá trị build UV và giá trị lightmap mỗi Actor là cùng một thứ. Nếu một asset dùng cả ở vách lớn và bộ đèn nhỏ với các mức khác nhau, phải xem lại yêu cầu padding tại mức thấp nhất hoặc tách tài nguyên theo cách có chủ đích.

Chuyển View Mode sang Lightmap Density, quan sát **tương quan mật độ** ở sàn, vách và bệ. Không cố làm mọi vật có cùng một màu bằng cách nâng tất cả lên mức cao nhất. Trần xa, phần bộ đèn rất nhỏ và vùng tiếp xúc bệ với sàn có nhu cầu chi tiết khác nhau.

Lưu ảnh `E02_Density` ở CAM_Overall và `E03_UV` của hai mesh. Ảnh UV phải thấy kênh đang chọn; một hình UV không kèm số kênh chưa chứng minh renderer dùng chính kênh đó.

### 6.3. Bài toán texel để tránh tăng mù

Xét một đại lượng kế hoạch đơn giản, không phải thống kê của engine:

```text
Q = tổng (số Actor trong nhóm × R²)
Q_cơ_sở = 6×256² + 6×64² + 4×32²
        = 393216 + 24576 + 4096
        = 421888 ô vuông tham chiếu
```

Q chỉ dùng so sánh quy mô độ phân giải đặt cho các Actor. Nó **không phải số byte VRAM**, không phải kích thước atlas thực và không phải dung lượng đóng gói. Packing, kênh dữ liệu, nén, mips, định dạng theo nền tảng và streaming làm cho ánh xạ sang byte không đơn giản.

Nếu riêng sáu mặt phòng đổi 256 → 512, phần Q của nhóm đó tăng từ 393216 lên 1572864, tức bốn lần. Tổng mới là 1601536, chưa có phép đo bộ nhớ nào đi kèm. Phép tính này giúp đặt câu hỏi “có cần bốn lần diện tích tham chiếu cho cả sáu mặt không?”, thay vì đưa một số MB tưởng tượng vào báo cáo.

Nếu chỉ nâng sàn và trần, công thức lại khác; nếu chỉ một vách có lỗi, nên khảo sát vách đó trước. Khi bàn về ngân sách, luôn nêu rõ số lượng instance và nhóm đang thay đổi, không chỉ nói “đã tăng resolution”.

## 7. Tạo dữ liệu: một lượt build có thể kiểm tra lại

### 7.1. Giới hạn vùng cần tính

Thêm Lightmass Importance Volume, label `LIV_Museum`, bao phủ toàn bộ phòng và khoảng camera bên trong. Mục tiêu bounds của bài: X từ -560 đến 560, Y từ -460 đến 460, Z từ -40 đến 460 cm. Đặt bằng kích thước/bounds thực trong Details; nếu giao diện biểu diễn bằng scale, kiểm tra kích thước gốc của volume trước khi quy đổi.

Volume xác định vùng tập trung tính toán Lightmass, không phải một đèn và không phải hộp che ánh sáng. Tài liệu Epic giải thích vùng bên ngoài được xử lý ở mức chất lượng gián tiếp thấp hơn; đặt nhiều volume xa nhau cũng không có nghĩa tổng vùng tính tự động rất nhỏ. [Epic: Lightmass Basics, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/lightmass-basics-in-unreal-engine?application_version=5.6).

Đối với phòng đơn này, không thêm phong cảnh xa hoặc mesh không liên quan. Vùng kiểm tra được giới hạn bằng thiết kế nội dung ngay từ đầu, thay vì cố chữa một scene khổng lồ bằng cách thu volume lại quá nhỏ.

### 7.2. Lượt Preview để phát hiện lỗi cấu hình

Lưu map và mọi material. Kiểm tra danh sách 16 mesh, bốn Static Light, một Post Process Volume, một Importance Volume và bốn CameraActor. Tên Actor có thể thêm hậu tố nội bộ, nhưng label và số lượng phải khớp hồ sơ.

Trong menu Build, chọn chất lượng lighting **Preview** cho lượt dò lỗi rồi thực hiện **Build Lighting Only**. Chờ tác vụ kết thúc hoặc ghi đúng lỗi nếu không hoàn tất. Nếu Editor đưa ra bước chấp nhận dữ liệu build, hoàn tất bước đó và Save All. Không coi thao tác mở hộp thoại Build là một lượt build thành công.

CPU Lightmass có hệ thống xử lý và thông tin build riêng. Khi cần xem mesh nào tốn thời gian, dùng báo cáo Lighting Build Info của engine sau một lượt build thực; không suy thời gian từ kích thước Actor bằng mắt. [Epic: CPU Lightmass Global Illumination, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/cpu-lightmass-global-illumination-in-unreal-engine?application_version=5.6).

Điền nhật ký ngay, kể cả thất bại:

```text
BuildId: MUSEUM-B001
Map: /Game/MuseumFixedLightLab/Maps/L_Museum_Baked
EngineVersion: [giá trị thật]
ContentRevision: [revision hoặc mã checkpoint thật]
Solver: CPU Lightmass
QualityPreset: Preview
ProjectWorldChecks: NOT CHECKED
StartedAt: NOT RUN
FinishedAt: NOT RUN
BuildOutcome: NOT RUN
WarningsVerbatim: NOT RECORDED
MapAndGeneratedDataSaved: NOT CHECKED
VisualReview: NOT RUN
Duration: NOT MEASURED
```

### 7.3. Đánh giá ảnh, sửa một nguyên nhân mỗi lượt

Sau build, kiểm tra CAM_Overall, CAM_Base_A, CAM_WallJoint, CAM_Center ở Lit với exposure đã khóa. Quan sát phân bố ánh sáng, tiếp xúc, đường nối và những vùng bất thường. Xem thông báo build/map, lưu nguyên văn cảnh báo liên quan UV hay dữ liệu chưa cập nhật.

Nếu có vệt lỗi, ghi Actor, camera, vị trí ảnh và giả thuyết. Chọn **một** biến để đổi: ví dụ sửa index sai, hoặc tăng riêng resolution của sàn sau khi UV đã đúng. Tạo BuildId mới, giữ lại điều kiện và kết quả cũ. Không thay material, exposure, resolution và quality cùng lúc rồi gán toàn bộ cải thiện cho lightmap.

**Kỳ vọng hợp lệ:** sau một lượt build được chấp nhận và lưu, cảnh cố định không cần build lại chỉ vì đổi camera. **Chưa được khẳng định:** mọi pixel hoàn toàn không có lỗi, mọi warning đã hết, hay thiết bị đích đã đạt ngân sách. Các điều đó chỉ ghi khi người học thực sự kiểm tra.

### 7.4. Lượt chất lượng cuối và đọc lại dữ liệu

Khi lượt dò lỗi đã giải quyết các vấn đề cấu hình, chọn một preset chất lượng cuối, ví dụ Production, chạy lại và ghi BuildId riêng. Preset cao hơn không thay cho UV đúng, hình học đúng hoặc quy trình lưu đúng.

Lưu map và dữ liệu engine tạo theo cách Editor yêu cầu. Đóng rồi mở lại **đúng map**; kiểm tra lại bốn camera và trạng thái dữ liệu. Việc này kiểm tra rằng phiên Editor hiện tại không phải nơi duy nhất còn giữ kết quả chưa lưu. Không tự xóa BuiltData hay tài nguyên tạo ra chỉ vì không nhớ mình đã tạo chúng thủ công.

Ảnh `E04_FinalLit` phải ghi BuildId cuối, camera và exposure. Ảnh Preview có thể giữ để đối chiếu nhưng không được đổi tên thành ảnh Production.

## 8. Kiểm chứng giới hạn và so sánh các lựa chọn

### 8.1. Thí nghiệm dữ liệu hết hiệu lực trong bản sao

Tạo bản sao map bằng Save Current Level As, tên `L_Museum_Invalidate_Test`. Xác nhận thanh tiêu đề hiển thị bản sao, không phải map cơ sở. Nếu engine yêu cầu sao chép hoặc tạo dữ liệu build riêng, làm theo và ghi lại. Không coi việc sao chép map luôn giữ dữ liệu ánh sáng hợp lệ mà chưa đọc trạng thái thực tế.

Trong bản sao, chọn `SM_Pedestal_A` và `SM_Exhibit_A`, cùng tăng X thêm 100 cm. Không đổi mobility, material, đèn hoặc exposure. Chưa build lại. Quan sát cảnh, trạng thái cần build và thông báo của engine; ghi những gì thật sự nhìn thấy, kể cả trường hợp không thấy thay đổi rõ ở ảnh tổng thể.

Sau đó build lại bản sao theo preset đã ghi và so sánh cùng camera. Thí nghiệm kiểm tra **sự phụ thuộc vào bố cục**, không dùng để tuyên bố một kiểu lỗi pixel chắc chắn phải xuất hiện trên mọi cấu hình. Editor có thể dùng cơ chế preview khác khi dữ liệu chưa hợp lệ; ảnh vẫn sáng không miễn trừ yêu cầu tạo lại.

Mẫu ghi:

| Trạng thái | Nội dung | BuildId gắn với nội dung | Ảnh/Thông báo quan sát |
| --- | --- | --- | --- |
| A | Bố cục ban đầu | Người học điền | NOT RUN |
| B | Bệ và hiện vật A dịch 100 cm, chưa build lại | Không được gán nhầm build cũ là hợp lệ | NOT RUN |
| C | Bố cục mới, đã build lại thành công | Người học điền | NOT RUN |

Kết thúc bằng cách mở lại map cơ sở. Giữ nguyên thông báo trong hồ sơ để phân biệt trạng thái B chưa build với C đã build lại.

### 8.2. Nếu hiện vật cần chuyển động

Một yêu cầu xoay nhẹ hiện vật tại chỗ có thể để phần phòng vẫn cố định, nhưng phải tách hiện vật khỏi giả định surface lightmap bất biến. Cần thiết kế cách vật thể động nhận ánh sáng và kiểm tra cảm giác hòa vào cảnh, tiếp xúc cùng bóng tương ứng. Không chỉ đặt Movable rồi kết luận “đã hỗ trợ”.

Ở mức quyết định, có ba phương án:

- Giữ phòng và đèn nền tính trước, thiết kế riêng cách chiếu sáng hiện vật động.
- Hạn chế nội dung tương tác: xem thông tin hoặc đổi góc camera thay vì thay đổi hình học.
- Chuyển sang phương án động thích hợp nếu thay đổi của nội dung là yêu cầu chính.

Bài cơ sở chọn phương án giới hạn tương tác để cô lập kiến thức. Không có nghĩa sản phẩm thật phải bỏ tương tác. Điều cần giữ là tính minh bạch: yêu cầu nào được đáp ứng, yêu cầu nào chưa nằm trong lần nghiệm thu.

### 8.3. CPU Lightmass và GPU Lightmass: khác nơi tạo dữ liệu

Đừng nhầm “build bằng GPU” với “GI động trên GPU khi chạy”. GPU Lightmass vẫn là cách tạo dữ liệu tính trước. Theo tài liệu Epic nhánh 5.6, tính năng này được gắn nhãn Beta; nhánh cấu hình được mô tả dùng plugin GPU Lightmass, DX12 và hỗ trợ hardware ray tracing. Virtual Texture Support cùng Virtual Texture Lightmaps phục vụ preview tương tác; không phải điều kiện bắt buộc chỉ để thực hiện mọi lượt bake không tương tác. Bài không bật chúng chỉ để thử may rủi trên máy chưa xác nhận. [Epic: GPU Lightmass Global Illumination, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gpu-lightmass-global-illumination-in-unreal-engine?application_version=5.6).

Nếu khảo sát GPU Lightmass sau bài, tạo nhánh project riêng và ghi phiên bản, phần cứng, plugin, phương pháp build cùng tiêu chí. Không giả định preset và mọi khả năng của CPU/GPU Lightmass tương đương từng mục; cũng không hứa GPU luôn nhanh hơn trên mọi cảnh.

| Câu hỏi | CPU Lightmass của bài | Nhánh GPU Lightmass khảo sát riêng |
| --- | --- | --- |
| Mục tiêu | Có quy trình cơ sở đơn giản để học | Đánh giá cách tạo dữ liệu khác |
| Cảnh và camera so sánh | Bộ Museum cố định | Giữ cùng bộ nội dung khi muốn so sánh |
| Điều kiện máy tạo dữ liệu | Xác nhận trên máy thực tế | Kiểm tra riêng yêu cầu GPU và renderer |
| Thời gian build | NOT MEASURED | NOT MEASURED |
| Chất lượng sau khi đọc lại | NOT RUN | NOT RUN |
| Khả năng phát hành | Chưa xác nhận | Chưa xác nhận, xét nhãn Beta và giới hạn |

Không sửa timeout hệ thống hoặc tắt cơ chế bảo vệ máy trong phạm vi bài. Nếu tác vụ không chạy trên máy hiện tại, kết luận về điều kiện đầu vào và dừng nhánh đó; dùng phương án cơ sở đã được chuẩn bị.

### 8.4. Không có quy tắc “bake luôn tốt hơn Lumen”

So sánh có ý nghĩa phải dùng cùng nội dung dự kiến phát hành, cùng góc nhìn, độ phân giải và tiêu chí chất lượng, đồng thời ghi những thành phần không tương đương. Một nhánh Lumen cần đèn và cấu hình phù hợp với nhánh động; không bật Lumen trong cảnh toàn Static rồi lấy ảnh thiếu sáng làm bằng chứng công nghệ động kém.

Không cần thực hiện nhánh Lumen để hoàn thành artifact của bài. Hồ sơ quyết định có thể kết luận “precomputed là ứng viên có điều kiện cho phòng cố định; nhánh động chưa kiểm tra”. Câu đó chính xác hơn một bảng kết quả đầy số nhưng không có phép đo.

### 8.5. Dung lượng và quy trình cập nhật cũng là tiêu chí

Đặt câu hỏi cho người phụ trách phát hành:

- Bản đóng gói nào chứa map và dữ liệu ánh sáng tương ứng?
- Nếu sửa một vách, ai đánh dấu cảnh cần build và ai xác nhận lượt build mới?
- Ai được phép thay mobility hoặc thêm đèn trong Blueprint?
- Khi cập nhật engine, nhóm có chạy lại bộ camera và thiết bị đại diện không?
- Nếu nhiều phòng nhân bản, ngân sách dữ liệu tăng theo kế hoạch nào?

## 9. Nghiệm thu theo cổng, không theo cảm giác “đã sáng”

### 9.1. Bảng tiêu chí bắt buộc

Tất cả kết quả ban đầu đều là NOT RUN. Người học chỉ đổi PASS khi có bằng chứng tương ứng; một tiêu chí ngoài điều kiện thực hiện ghi BLOCKED và lý do.

| Mã | Tiêu chí | Bằng chứng tối thiểu | Kết quả ban đầu |
| --- | --- | --- | --- |
| G01 | Đúng engine, map thường, cấu hình GI và static lighting đã ghi | E01 và bản ghi phiên bản | NOT RUN |
| G02 | Đủ 16 mesh, bốn đèn, đúng transform và hợp đồng Static | Outliner và bảng Actor đọc lại | NOT RUN |
| G03 | Material không emissive và không có script đổi cảnh | Danh sách material, kiểm tra graph/Actor | NOT RUN |
| G04 | Kênh UV được quan sát và index trùng kênh hợp lệ | E03 và bảng UV | NOT RUN |
| G05 | Resolution khớp phân bổ hoặc có lý do điều chỉnh | Bảng override và E02 | NOT RUN |
| G06 | Build hoàn tất, dữ liệu được lưu, lỗi liên quan được giải quyết | BuildId cuối và log nguyên văn | NOT RUN |
| G07 | Bốn camera được kiểm tra với exposure cố định | E04 có camera/BuildId | NOT RUN |
| G08 | Mở lại đúng map vẫn đọc được kết quả đã lưu | Nhật ký reopen và ảnh đối chiếu | NOT RUN |
| G09 | Bản sao đổi bố cục được phân biệt khỏi bản nghiệm thu | Bảng A/B/C và tên map | NOT RUN |
| G10 | Map và dữ liệu tương ứng được kiểm tra trong bản đóng gói | Build ứng dụng, thiết bị, kết quả thực | NOT RUN |
| G11 | Chi phí runtime/dung lượng được đo nếu dùng để quyết định phát hành | Phương pháp, cấu hình và số đo thật | NOT MEASURED |
| G12 | Quyết định có phạm vi, người chịu trách nhiệm và điều kiện mở lại | Biên bản quyết định | NOT RUN |

G01–G09 chứng minh quy trình trong Editor của bài khi được thực hiện đầy đủ. Chúng không tự kéo G10–G11 sang PASS. Nếu hiện tại chưa có khả năng chạy thiết bị đích, vẫn có thể hoàn thành phần học Editor, nhưng nhãn kết quả phải là **chưa nghiệm thu phát hành**.

### 9.2. Quy tắc kiểm tra hình ảnh

Trong mỗi góc, xét lần lượt: tính liên tục hợp lý trên bề mặt, dấu lỗi ở rìa UV, vùng tiếp xúc vật thể và sự thay đổi bất thường sau reopen. Chỉ ghi lỗi khi xác định được vị trí và điều kiện chụp. “Hơi xấu” không đủ làm căn cứ sửa một thông số kỹ thuật.

Đối với sai khác trước/sau, ghi rõ đã đổi gì và chưa đổi gì. Ví dụ hợp lệ: “B002 chỉ sửa Lightmap Coordinate Index của bản sao Cube; exposure và bốn camera giữ nguyên; xem ảnh Base_A_B001 và Base_A_B002”. Chưa hợp lệ: “Tăng chất lượng nên đẹp hơn”, khi đồng thời đã đổi màu tường và cường độ đèn.

### 9.3. Bản đóng gói và phép đo: ghi đến đâu, kết luận đến đó

Khi làm vòng phát hành, chọn đúng map đầu vào, nền tảng, cấu hình build và thiết bị. Lưu log cook/package, mở bản ứng dụng và chụp lại những góc tương ứng bằng phương pháp camera của sản phẩm. Không dùng lượt PIE thay cho bằng chứng ứng dụng đóng gói.

Nếu đo, cố định điều kiện chạy, ghi warm-up, số mẫu, cấu hình hiển thị và công cụ. Phân biệt texture memory, dung lượng gói và frame time. Bài không đưa ngưỡng ms/MB chung vì chưa có thiết bị, ngân sách và yêu cầu trải nghiệm thật. Ngưỡng do nhóm xác định **trước khi xem kết quả**, không chọn ngược từ số đo để luôn đạt.

Kết luận có thể là: “Đã xác nhận quy trình Editor, chưa có dữ kiện runtime”. Đây là một kết quả hữu ích và trung thực, không phải thất bại cần che bằng một con số ước lượng.

### 9.4. Biên bản quyết định và bàn giao đầu-cuối

Biên bản dưới đây là **đầu ra thiết kế đã điền cho tình huống của bài**, không phải kết quả chạy engine. Nó nối hợp đồng ở mục 4, quy trình ở mục 5–8 và cổng G01–G12 thành một quyết định có thể bàn giao. Người học giữ nguyên trạng thái chưa thực hiện cho đến khi có bằng chứng thật.

| Trường | Giá trị thiết kế bàn giao |
| --- | --- |
| DecisionId | MUSEUM-PRECOMPUTED-01 |
| Nội dung được xét | Một phòng cố định; 16 mesh Static; bốn Point Light Static chiếu liên tục; bốn camera kiểm tra |
| Ứng viên cơ sở | CPU Lightmass trên map thường L_Museum_Baked; cấu hình project/world theo mục 5.1 |
| Phạm vi sử dụng | Lab Editor theo tài liệu UE 5.6; Windows Desktop là đích ứng viên, chưa xác nhận thiết bị |
| Điều kiện bất biến | Không đổi transform, mobility, material đóng góp ánh sáng hay nguồn sáng mà bỏ qua đánh giá lại |
| Ngân sách kế hoạch | Q = 421888 ô vuông tham chiếu; không quy đổi thành MB hoặc frame time |
| Bằng chứng hiện có trong bài | Đặc tả Actor/material/camera, bảng UV cần điền, quy trình build và bảng cổng; chưa có log hay ảnh từ phiên chạy thật |
| Trạng thái Editor | NOT RUN cho G01–G09; chưa được gọi là Editor PASS |
| Trạng thái phát hành | Chưa chấp thuận; G10 = NOT RUN, G11 = NOT MEASURED |
| Vai trò cần phân công | Người dựng nội dung chốt revision; người tạo dữ liệu ghi BuildId; người nghiệm thu đối chiếu ảnh và đích chạy |
| Điều kiện mở lại | Đổi hợp đồng nội dung, engine, renderer, thiết bị hoặc ngân sách của sản phẩm |
| Kết luận | CANDIDATE có điều kiện; chưa có bằng chứng để cam kết hiệu năng hoặc chất lượng trên thiết bị |

**Ba quyết định thiết kế và hệ quả:** vật liệu trung tính ở mục 5.3 giảm nhiễu khi đọc lỗi; bộ Point Light cố định ở mục 5.4 giữ một hợp đồng rõ để xét tính trước; bộ bốn camera ở mục 5.6 buộc kiểm tra cả tổng thể lẫn tiếp xúc. Ba quyết định này phục vụ khả năng kiểm chứng, không phải bằng chứng rằng các giá trị đầu vào đã tối ưu.

**Nhánh ngoại lệ — yêu cầu xoay hiện vật được duyệt sau khi chốt cảnh:** người dựng nội dung đánh dấu hợp đồng cũ không còn bao phủ hiện vật đó, ghi yêu cầu đổi và tạo revision khảo sát riêng. Không chuyển tất cả Actor sang Movable hoặc coi các cổng cũ tự động còn hiệu lực. Người phụ trách ánh sáng đề xuất một trong các phương án mục 8.2; người nghiệm thu xác định lại cổng cần chạy cho cả thành phần động và phần phòng còn cố định. Khi chưa có kết quả, trạng thái là yêu cầu thay đổi đang đánh giá, không phải PASS có ngoại lệ ngầm.

**Điều kiện nhận bàn giao:** người nhận phải tìm được map, revision, cấu hình, bảng Actor/UV, BuildId nếu đã build, bộ camera và kết quả từng cổng. Nếu chỉ thiếu thiết bị đích nhưng phần Editor đã được kiểm tra thật, bàn giao rõ phạm vi Editor và giữ phát hành chưa chấp thuận. Nếu thiếu hoặc không khớp dữ liệu build với revision, trả lại bước tạo dữ liệu; không chỉ sửa câu kết luận cho hồ sơ trông đầy đủ.

## Lỗi thường gặp và cách sửa

### Lỗi 1. Nhìn cảnh Lumen rồi đánh giá lightmap

**Dấu hiệu:** build đã chạy nhưng ảnh không phản ánh phương án dự định. **Nguyên nhân:** GI thực tế vẫn là Lumen hoặc có override khác. **Hậu quả:** kết luận sai về dữ liệu bake. **Cách xử lý:** đọc lại project, world và post process, xác nhận nhánh đang kiểm tra trước khi sửa đèn.

### Lỗi 2. Thấy mesh có UV nên bỏ qua index

**Dấu hiệu:** mảng sáng tối không hợp lý dù UV xem qua trông tốt. **Nguyên nhân:** renderer dùng kênh khác kênh vừa kiểm tra. **Hậu quả:** tăng resolution nhưng lỗi vẫn còn. **Cách xử lý:** ghi đồng thời asset path, số kênh và Lightmap Coordinate Index; build lại sau khi sửa đúng dữ liệu.

### Lỗi 3. Tăng mọi Actor lên 1024

**Dấu hiệu:** dữ liệu tăng mạnh, lỗi cấu trúc chưa hết. **Nguyên nhân:** nhầm resolution với độ đúng của UV. **Hậu quả:** chi phí tăng mà chưa xác định nguyên nhân. **Cách xử lý:** kiểm tra UV trước, thử một Actor có lỗi rồi so sánh cùng điều kiện.

### Lỗi 4. Kéo bệ sau build rồi chỉ lưu map

**Dấu hiệu:** revision nội dung mới nhưng hồ sơ vẫn trỏ BuildId cũ. **Nguyên nhân:** quên phụ thuộc giữa bố cục và dữ liệu ánh sáng. **Hậu quả:** không chứng minh được tính hợp lệ. **Cách xử lý:** đánh dấu cần build, tạo dữ liệu mới, đọc lại rồi mới nghiệm thu.

### Lỗi 5. Đổi exposure để ảnh sau đẹp hơn

**Dấu hiệu:** toàn cảnh sáng khác nhưng không biết do build hay camera. **Nguyên nhân:** có hai biến thay đổi. **Hậu quả:** phép so sánh mất ý nghĩa. **Cách xử lý:** khóa exposure và camera; nếu cần đổi điều kiện, tạo một bộ so sánh mới cho cả hai phía.

### Lỗi 6. Xem Importance Volume như đèn bổ sung

**Dấu hiệu:** kéo volume để “tăng sáng” nhưng không hiểu dữ liệu thay đổi. **Nguyên nhân:** nhầm vùng tính với nguồn chiếu. **Hậu quả:** khó lặp lại và bỏ sót vùng cần kiểm tra. **Cách xử lý:** đặt volume theo bounds nội dung; điều chỉnh nguồn sáng bằng thuộc tính đèn.

### Lỗi 7. Quên lưu dữ liệu build

**Dấu hiệu:** phiên hiện tại ổn nhưng mở lại không khớp. **Nguyên nhân:** chỉ lưu tài nguyên do mình tạo thủ công. **Hậu quả:** bản bàn giao thiếu trạng thái đã quan sát. **Cách xử lý:** hoàn tất lưu dữ liệu engine tạo, reopen đúng map và ghi bằng chứng.

### Lỗi 8. Gọi ảnh Editor là kiểm thử thiết bị

**Dấu hiệu:** báo “đã đạt Mobile/XR” nhưng chỉ có ảnh Desktop. **Nguyên nhân:** gộp môi trường tạo nội dung với đích chạy. **Hậu quả:** chấp thuận ngoài bằng chứng. **Cách xử lý:** giữ kết quả thiết bị là NOT RUN cho đến khi có bản đóng gói và kiểm tra thật.

## Bài thực hành

Các bài không cộng dồn. Mỗi đề cung cấp đủ dữ kiện để trả lời mà không cần hoàn thành đề trước.

### Bài 1. Phân loại yêu cầu bảo tàng

Phòng A giữ nguyên tường, bệ, đèn; người dùng chỉ đổi camera. Phòng B cho kéo ba bệ sang chỗ tùy ý trong lượt xem. Viết quyết định sơ bộ cho từng phòng, nêu một điều kiện cần kiểm tra trước khi chấp thuận. Không dùng lập luận “camera động nên mọi đèn phải động”.

### Bài 2. Ngân sách tham chiếu

Một cảnh có bốn mesh ở R = 256 và tám mesh ở R = 64. Tính Q theo công thức tổng n×R². Nếu chỉ bốn mesh đầu lên 512, Q mới là bao nhiêu và nhóm đó tăng mấy lần? Giải thích vì sao không ghi kết quả bằng MB.

### Bài 3. Chẩn đoán UV

Mesh M có hai kênh. Kênh 0 chồng đảo để lặp texture; kênh 1 có các đảo riêng. Actor có Lightmap Coordinate Index = 0, resolution = 128. Đề xuất thay đổi đầu tiên và quy trình xác nhận. Không được coi việc kênh 1 có các đảo riêng là bằng chứng đủ rằng mọi yêu cầu UV đã đạt.

### Bài 4. Thiết kế so sánh

Người A chụp trước build ở exposure tự động, sau build ở Manual; đồng thời đổi tường từ xám sang trắng. Không có số đo. Chỉ ra những kết luận nào chưa được phép đưa ra và thiết kế lại một thử nghiệm có kiểm soát.

### Bài 5. Biên bản phát hành

Nhóm có build lighting thành công, Save All, reopen đúng map và bốn ảnh camera. Chưa có thiết bị đích và chưa package. Viết nhãn trạng thái bàn giao, hai phần đã có bằng chứng và hai phần còn thiếu. Có được nói “đã đạt 60 FPS trên thiết bị” không?

<details>
<summary>Gợi ý và giải thích cho năm bài tập</summary>

**Bài 1:** A là ứng viên precomputed vì camera thay đổi không phá hợp đồng cố định của cảnh; vẫn phải xác nhận renderer và thiết bị. B chưa phù hợp với surface lightmap của bố cục cố định cho các bệ di chuyển; cần tách phần động hoặc đổi giải pháp, rồi kiểm tra khả năng hòa sáng/bóng theo yêu cầu.

**Bài 2:** Q đầu = 4×65536 + 8×4096 = 294912. Q sau = 4×262144 + 32768 = 1081344. Riêng nhóm bốn mesh tăng bốn lần diện tích tham chiếu. Chưa có định dạng dữ liệu, atlas, mips hay nén nên đây không phải số byte.

**Bài 3:** Kiểm tra đầy đủ kênh 1 rồi đặt index đúng kênh hợp lệ, build và quan sát lại cùng camera. Nếu còn lỗi, kiểm tra overlap, phạm vi đảo và padding; không tăng 128 thành một giá trị lớn trước khi giải quyết kênh sai.

**Bài 4:** Chưa thể gán thay đổi hình ảnh cho build hay kết luận hiệu năng. Giữ material, camera, exposure, cấu hình và nội dung giống nhau; chỉ thay một biến cần khảo sát, lưu BuildId và ảnh tương ứng. Hiệu năng cần một phép đo khác.

**Bài 5:** Nhãn phù hợp là “đã kiểm tra Editor trong phạm vi hồ sơ; chưa nghiệm thu nền tảng đích”. Đã có bằng chứng tạo/lưu dữ liệu và đọc lại bằng camera. Còn thiếu ứng dụng đóng gói cùng kiểm tra thiết bị; cũng chưa có số đo. Không được khẳng định 60 FPS.

</details>

## Câu hỏi tự kiểm tra

1. Lightmap có phải ảnh camera cố định không? Nó phụ thuộc vào bố cục cảnh như thế nào?
2. Vì sao hiện vật Movable không đồng nghĩa nhận surface lightmap như tường?
3. Một cảnh có Stationary Light đổi màu có bảo đảm phần gián tiếp tính trước đổi theo không?
4. Vì sao build bằng GPU không đồng nghĩa dùng GI động ở runtime?
5. Khi nào dữ liệu cũ phải bị xem lại dù viewport vẫn có ánh sáng?
6. Trong báo cáo, NOT MEASURED khác với kết quả đo bằng 0 thế nào?

<details>
<summary>Đáp án tự kiểm tra có giải thích</summary>

1. Không. Nó là dữ liệu ánh sáng bề mặt, không phải ảnh nhìn; đổi camera không giống đổi vị trí vật thể đã tham gia build.
2. Mobility thay đổi hợp đồng xử lý. Vật thể động cần cơ chế nhận ánh sáng phù hợp, chẳng hạn dữ liệu thể tích; vẫn phải kiểm tra các thành phần còn lại.
3. Không. Khả năng đổi một thuộc tính trực tiếp không tự tính lại phần dữ liệu gián tiếp đã lưu.
4. GPU Lightmass là một lựa chọn tạo dữ liệu trước khi chạy. Nơi tính và thời điểm tính là hai trục khác nhau.
5. Sau các thay đổi có liên quan như bố cục, nguồn sáng hoặc vật liệu đóng góp vào kết quả; phải xác nhận revision và tạo lại khi cần, không dựa riêng vào ảnh sáng.
6. NOT MEASURED nghĩa chưa có phép đo. Giá trị 0 là một kết quả số cần công cụ, đơn vị và điều kiện chứng minh; không được dùng thay cho ô trống.

</details>

## Checklist nghiệm thu

- [ ] Ghi phiên bản engine, renderer, RHI và thiết bị thật hoặc đánh dấu chưa có.
- [ ] Dùng đúng project học tập và map thường đã chỉ định.
- [ ] Đọc lại Allow Static Lighting và Force No Precomputed Lighting.
- [ ] Xác nhận không kiểm tra nhầm nhánh Lumen.
- [ ] Đủ 16 mesh, bốn đèn chiếu liên tục và đúng mobility.
- [ ] Material đục, không emissive, không có script đổi bố cục.
- [ ] Lưu asset path, kênh UV và Lightmap Coordinate Index.
- [ ] Resolution có phân bổ và lý do, không tăng đồng loạt để che lỗi.
- [ ] Exposure và bốn camera cố định giữa các ảnh.
- [ ] BuildId gắn đúng revision, preset và dữ liệu đã lưu.
- [ ] Mở lại map rồi kiểm tra, không chỉ nhìn phiên Editor đang mở.
- [ ] Bản sao thử hết hiệu lực tách khỏi map nghiệm thu.
- [ ] Runtime, dung lượng và hiệu năng chỉ ghi kết quả đã thực hiện.
- [ ] Quyết định nêu phạm vi và điều kiện cần đánh giá lại.

## Tổng kết

Lựa chọn tốt không phải “bake mọi thứ”, mà là **đặt ranh giới bất biến rõ ràng, tạo đúng dữ liệu, kiểm tra đúng đích và lưu được bằng chứng**. Với Museum Fixed Light Lab, precomputed lighting là ứng viên hợp lý cho phòng cố định; việc chấp thuận phát hành vẫn phụ thuộc vào các cổng kiểm chứng chưa được thay thế bằng lời hứa trong tài liệu.

## Tài liệu tham khảo

Các liên kết trong bài đã được đối chiếu ở nhánh **UE 5.6**. Khi dùng nhánh khác, kiểm tra lại hỗ trợ và giao diện; không bỏ tham số phiên bản rồi giả định nội dung không đổi.

- [Static Light Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-light-mobility-in-unreal-engine?application_version=5.6): hợp đồng đèn Static.
- [Lightmass Basics](https://dev.epicgames.com/documentation/en-us/unreal-engine/lightmass-basics-in-unreal-engine?application_version=5.6): vùng tính và quy trình build.
- [Generating Lightmap UVs](https://dev.epicgames.com/documentation/en-us/unreal-engine/generating-lightmap-uvs-in-unreal-engine?application_version=5.6): giới hạn tự tạo UV.
- [GPU Lightmass](https://dev.epicgames.com/documentation/en-us/unreal-engine/gpu-lightmass-global-illumination-in-unreal-engine?application_version=5.6): nhánh tạo dữ liệu có điều kiện riêng.
