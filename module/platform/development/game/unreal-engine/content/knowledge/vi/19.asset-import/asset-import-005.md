# Cấu hình texture compression, color space và độ phân giải phù hợp

> **Trọng tâm:** Một tệp ảnh có màu đẹp trong phần mềm vẽ chưa chắc là dữ liệu đúng cho Material. Một texture nhìn sắc trong cửa sổ asset cũng chưa chứng minh nó sẽ sắc ở vị trí người chơi đứng, hay chi phí của nó phù hợp với nền tảng đích.
>
> **Nguyên tắc cốt lõi:** Chọn cách biểu diễn theo ý nghĩa của từng kênh, rồi kiểm riêng nguồn ảnh, thiết lập asset, cách lấy mẫu, ảnh trong cảnh và số đo trên thiết bị. Không sửa một lớp để che lỗi của lớp khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân loại ảnh màu và ảnh dữ liệu, không suy công dụng chỉ từ đuôi PNG hoặc tên file.
- Chọn Compression Settings và sRGB từ hợp đồng nguồn–Material, nhận ra sampler không phù hợp.
- Tách kích thước ảnh nguồn, giới hạn kích thước sau build, mip đang xem và mức chi tiết thực sự quan sát trong cảnh.
- Dựng một bộ biển bảo tàng ảo có chart màu, mask đóng gói và Material kiểm tra được từng kênh.
- So ba phương án độ phân giải trong cùng điều kiện, không dùng một ảnh đẹp hay dung lượng PNG làm kết luận về VRAM.
- Tổ chức ca âm, phục hồi baseline và kiểm reimport mà không vô tình thay nhiều yếu tố.
- Bàn giao quyết định có bằng chứng, cùng phần còn NOT RUN, NOT TESTED hoặc NOT MEASURED.

Bài thuộc chương **Nhập tài nguyên** của module Unreal Engine với Blueprint và C++. Ví dụ dùng asset, Material và thao tác Editor; không cần viết một hệ nén ảnh hay truy cập dữ liệu riêng tư. Nguồn là hai ảnh tự tạo cho biển trưng bày và mask xám, không có tải tệp thực thi hay nội dung bên ngoài không được phép.

**Giới hạn xác nhận:** Đây là đặc tả có thể dựng lại. Chưa tạo ảnh nguồn, import texture, compile Material, chạy Unreal, cook, đo GPU hay quan sát người dùng kèm bài. Toàn bộ ca thực nghiệm ban đầu là **NOT RUN**. Số tính hình học và số byte lý thuyết có nhãn riêng, không phải kết quả engine. Giao diện được đối chiếu tài liệu UE 5.6; phiên bản project thật phải được ghi trong hồ sơ.

## 1. Texture không chỉ là một bức ảnh

### 1.1. Hỏi mỗi kênh mang ý nghĩa gì

Hai ảnh RGB 8-bit có thể cần cách xử lý khác nhau. Ảnh thứ nhất mã hóa màu sắc do người vẽ muốn nhìn thấy. Ảnh thứ hai chứa ba trường số độc lập: vùng chọn, độ nhám và một giá trị kiểm chứng. Cả hai mở trong ứng dụng ảnh đều có màu, nhưng màu tổng hợp của ảnh thứ hai không phải hình ảnh sản phẩm.

Hãy viết hợp đồng trước khi import:

| Câu hỏi | Ảnh màu | Ảnh dữ liệu |
|---|---|---|
| Mỗi kênh mô tả gì? | Thành phần màu được tác giả mã hóa | Một đại lượng hoặc vùng điều khiển |
| Cần bảo vệ điều gì? | Quan hệ màu, viền, chi tiết theo mục đích nhìn | Giá trị, biên, thứ tự và ánh xạ kênh |
| Có dùng chuyển đổi sRGB không? | Có khi nguồn thực sự là màu sRGB | Không áp phép giải mã màu vào scalar tuyến tính |
| Ảnh preview đủ nghiệm thu không? | Chưa, còn Material và cảnh | Càng chưa, phải xem riêng từng kênh |
| Thay đổi nào cần ca mới? | Nguồn, encoding, preset, mip hoặc Material | Các thay đổi ấy và cả hợp đồng kênh |

Đừng dùng câu “mask luôn là đen trắng” để loại mọi giá trị trung gian. Vùng chọn nhị phân có thể dùng 0/1; roughness là một trường scalar và có thể có nhiều mức. Phải nói đang làm loại mask nào. [Using Texture Masks, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-texture-masks-in-unreal-engine?application_version=5.6) minh họa việc đặt các thông tin khác nhau trong các kênh và yêu cầu không gamma-correct dữ liệu mask đóng gói.

### 1.2. Bốn lớp thường bị gọi chung là “texture”

- **Nguồn:** pixel, kích thước, số kênh, revision và cách xuất từ phần mềm ảnh.
- **Asset:** đối tượng Texture trong Content Browser, cùng các thiết lập có hiệu lực.
- **Tài nguyên đã build:** định dạng và các mip được tạo cho một ngữ cảnh nền tảng.
- **Kết quả lấy mẫu:** giá trị Material sử dụng tại UV, mip và điều kiện lọc cụ thể.

Sau đó còn lớp trình bày: ánh sáng, exposure, tonemapping, màn hình và cách người xem nhìn. Một ảnh chụp màn hình chỉ quan sát được một phần cuối của chuỗi. Nó không tự tiết lộ byte nguồn hay định dạng GPU.

Ví dụ, nguồn 2048×1024 vẫn có thể được giữ nguyên để biên soạn, trong khi một asset dùng giới hạn nhỏ hơn. Một mip được chọn tay trong Texture Editor cũng không phải cam kết rằng lúc chơi engine đang dùng mip ấy. Bài này giữ các trường có tên riêng, không ghi tất cả thành một cột “Size”.

### 1.3. Chọn từ mục đích

Thứ tự là ý nghĩa → điều kiện dùng → cấu hình ứng viên → kiểm dữ liệu/hình → đo khi cần. Không lấy chất lượng ảnh bù hợp đồng kênh sai, hay lấy file nhỏ bù thông tin bắt buộc đã mất.

## 2. Color space: thay cách hiểu số, không chỉ đổi độ sáng

### 2.1. Cùng byte 128, hai hợp đồng

Với dữ liệu 8-bit được hiểu tuyến tính, byte 128 tương ứng 128/255, xấp xỉ 0,50196. Nếu cùng mã ấy là màu sRGB, phép chuyển sang thành phần linear-light cho ra khoảng 0,21586 theo đường truyền sRGB. Đây là **ví dụ tính toán**, chưa có texture nào được lấy mẫu trong Unreal.

```text
s = 128 / 255
data_linear = s
srgb_decoded = ((s + 0.055) / 1.055) ^ 2.4
data_linear ≈ 0.50196
srgb_decoded ≈ 0.21586
```

Công thức nhánh trên áp dụng vì s lớn hơn 0,04045; không được dùng một lũy thừa chung cho mọi giá trị. Phép chuyển tham khảo nằm trong [mã chuyển màu sRGB của W3C](https://www.w3.org/TR/css-color-4/#color-conversion-code). Bài chỉ dùng nó để giải thích sai khác ngữ nghĩa, không lấy công thức web làm bằng chứng đường render của project đã chạy đúng.

Nếu roughness dự định gần 0,5 mà bị giải mã như màu, Material nhận một số khác. Khi ấy tăng đèn hoặc sửa độ tương phản ảnh chụp không chữa nguyên nhân. Nếu màu nguồn sRGB lại được dùng như dữ liệu thẳng, đẩy một đường curve vào Material để nhìn gần giống cũng tạo một chuỗi bù khó kiểm.

### 2.2. Primaries, encoding và Working Color Space không phải một nút

Working Color Space là ngữ cảnh của renderer; source color settings mô tả đầu vào; checkbox sRGB của tài nguyên không phải giấy chứng nhận file nguồn đúng profile. [Working Color Space, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-color-space-in-unreal-engine?application_version=5.6) phân biệt Source Encoding Override với sRGB checkbox, và cách nguồn được chuyển khi khai báo color space.

Fixture chốt nguồn màu sRGB/Rec709 và Working Color Space sRGB/Rec709, không có LUT tùy biến. Giữ Source Color Settings ở trạng thái mặc định không ép một chuyển đổi bổ sung; ghi cụ thể giá trị hiện trong project. Ảnh dữ liệu được xuất như số kênh, không qua thao tác convert-to-profile làm đổi byte. Nếu pipeline thực có OCIO, ACEScg hay nguồn wide gamut, đó là một hợp đồng khác, không bật/tắt sRGB thử tới khi “nhìn ổn”.

Tên trong phần mềm ảnh có thể gây hiểu nhầm: “assign profile” và “convert profile” không có cùng hậu quả. Trước khi trách Unreal, kiểm các ô dữ liệu của ảnh đã xuất. Không chuyển một mask qua bộ xử lý màu để có thumbnail giống ảnh màu.

### 2.3. Giữ phạm vi nhỏ

Baseline không alpha, normal map, HDR, UI atlas hay virtual texture. Nếu nguồn thực có các loại ấy, lập hợp đồng riêng; không đổi preset chỉ để cưỡng ép thumbnail giống mong muốn.

## 3. Compression và độ phân giải: hai quyết định độc lập

Compression Settings chọn một cách build tài nguyên theo công dụng; nó không biến PNG thành định dạng GPU chỉ bằng việc đổi phần mở rộng. Các enum của [TextureCompressionSettings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/TextureCompressionSettings?application_version=5.6) phân biệt Default, Masks, Normalmap, BC7 và các loại khác. Tên preset là đầu vào, không thay việc ghi **Format thực được báo** trong ngữ cảnh mục tiêu.

Cần tách ba loại giảm:

1. **Giảm số texel:** bỏ bớt mẫu không gian.
2. **Đổi biểu diễn mỗi block/kênh:** giữ kích thước danh nghĩa nhưng có sai số mã hóa khác.
3. **Thay tập mip cư trú:** không đồng nhất với việc sửa ảnh nguồn.

Chọn sai color space rồi tăng độ phân giải thường giữ nguyên lỗi số. Chọn đúng sRGB nhưng ép ảnh quá nhỏ có thể mất dấu hoặc rung viền. Một cấu hình đạt phải qua cả hai, không lấy việc compile thành công bù chất lượng không đạt.

Đối với bài này, ta thử Default cho ảnh màu và Masks cho packed data. Chưa chọn codec cố định cho mọi nền tảng. Ứng viên BC7 chỉ được thử sau baseline với cùng kích thước, cùng ngữ cảnh build và hồ sơ riêng; không mặc định nó miễn phí hoặc tồn tại giống nhau trên mọi thiết bị.

Mip không phải bản sao thu nhỏ chỉ để giảm dung lượng. Nó là tập biểu diễn cho những mức lấy mẫu khác nhau. Cấm xóa mip toàn bộ nhằm giữ viền sắc trong một ảnh đứng gần rồi bỏ qua hiện tượng ở xa hoặc khi đi ngang. [Texture Streaming Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-streaming-overview-for-unreal-engine?application_version=5.6) giải thích streamer lựa chọn mức chi tiết từ góc nhìn và ngân sách; bài không suy mức cư trú từ mỗi khoảng cách riêng lẻ.

```mermaid
flowchart TD
 A["Hợp đồng nguồn"] --> B{"Màu hay data?"}
 B -->|Màu| C["Encoding màu"]
 B -->|Data| D["Scalar tuyến tính"]
 C --> E["Preset, sRGB, sampler"]
 D --> E
 E --> F["Save và đọc lại asset"]
 F --> G{"Khớp cấu hình?"}
 G -->|Không| E
 G -->|Có| H["Proof và ca âm"]
 H --> I{"Đạt đúng phạm vi?"}
 I -->|Không| M["Cô lập lớp lỗi"]
 M --> F
 I -->|Có| J["So cap cùng cảnh"]
 J --> K["Ứng viên Editor"]
 K --> L["Kiểm platform riêng"]
```

## 4. Sản phẩm mẫu: Museum Texture Contract Lab

### 4.1. Câu hỏi và đầu ra

Một biển trưng bày rộng 200 cm, cao 100 cm có vùng màu, dấu hình học nhỏ và bốn dải độ nhám. Người xem đứng ở ba mốc cố định. Đội nội dung muốn biết:

- Màu được hiểu theo đúng hợp đồng nguồn không?
- Mask đi tới đúng pin và có giữ ý nghĩa số ở các điểm kiểm không?
- Giới hạn 2048, 1024 hay 512 ở cạnh dài có đáp ứng yêu cầu nhìn đã đặt không?
- Những gì mới là quan sát Editor, những gì còn cần xác nhận trên nền tảng?

Sản phẩm gồm hai ảnh nguồn, các asset độc lập cho ba mức màu, hai master Material trình bày cùng một master kiểm mask, một level đơn giản và hồ sơ ca. Không có hệ tự sửa asset hoặc đổi thiết lập global để làm kết quả xanh.

| Nguồn / asset | Công dụng |
|---|---|
| PanelColor_R01.png, 2048×1024 RGB8 | Chart màu và chi tiết không gian |
| PanelData_R01.png, 512×256 RGB8 | R vùng nhị phân, G độ nhám, B giá trị sentinel |
| T_MTC_Color_2048 / _1024 / _512 | Cùng nguồn màu, khác Maximum Texture Size |
| T_MTC_Data | Asset dữ liệu baseline, không sRGB |
| M_MTC_ColorView | Unlit nhìn riêng màu, không roughness |
| M_MTC_Surface | Default Lit, nhìn tác dụng G lên Roughness |
| M_MTC_DataProof | Unlit, so các mẫu kênh với giá trị khai báo |
| MI_MTC_C2048 / C1024 / C512 | Ba lựa chọn màu với cùng graph |
| MI_MTC_SurfaceBase | Màu 2048 cùng data baseline |
| MI_MTC_Proof_D0..D3 | Bốn DataProof trỏ đúng T_MTC_Data, khác scalar probe |
| SM_MTC_Card / L_MTC_Lab | Mặt phẳng UV chuẩn và level |
| MTC-R01 manifest / hồ sơ ca | Nguồn, setting, môi trường, kết luận có giới hạn |

Có thể tạo bản ca âm dưới thư mục riêng; không sửa baseline tại chỗ rồi quên phục hồi. Các bản âm không được gán vào Material/level xuất bản.

### 4.2. Hình học và hệ tọa độ

Card là một mặt phẳng đứng, front normal hướng -X, một material slot, UV0 phủ [0,1]×[0,1]. Các đỉnh local:

| Đỉnh | Position cm | UV |
|---|---|---|
| V0 | (0,-100,0) | (0,1) |
| V1 | (0,-100,100) | (0,0) |
| V2 | (0,100,100) | (1,0) |
| V3 | (0,100,0) | (1,1) |

Hai tam giác V0–V1–V2 và V0–V2–V3, kiểm đúng front face trước khi gán ảnh. Không phụ thuộc hướng của một Plane có sẵn không được audit. Mesh không Nanite, không WPO, không scale âm; Actor ở (0,0,0), rotation (0,0,0), scale (1,1,1). Không bật Two Sided để che việc dựng ngược mặt. Có thể biên soạn mesh bằng công cụ nguồn được phép, nhưng bảng này là hợp đồng, không phải file đã tạo.

Camera nhìn +X, tâm cao Z=50, Y=0, roll/pitch/yaw bằng 0, horizontal FOV=90 độ, output 1920×1080, screen percentage=100. Ba mốc C1=(-300,0,50), C2=(-600,0,50), C3=(-1200,0,50). Không điều khiển tay khi thu cặp so sánh. Dùng cùng một CameraActor đặt lần lượt tại ba tọa độ qua Details, đọc lại transform mỗi lần.

Chỉ cần Card, camera và nhãn ca trong cảnh. Nhãn kỹ thuật nên là TextRender hoặc chú thích hồ sơ, không nằm trong ảnh texture đang được kiểm. Với Material Unlit không cần đèn để tạo màu bề mặt; nó vẫn đi qua pipeline trình bày. Ca Surface có ánh sáng riêng ở mục 7. Không so hai loại ảnh như thể chúng là cùng một điều kiện.

### 4.3. Điều kiện nhìn được chốt

Dùng cùng viewport/output size, AA method, quality preset, RHI, view mode và exposure. Tắt motion blur, depth of field, lens distortion và color grading tùy biến trong fixture. Chọn PostProcessVolume unbound với Exposure Metering Mode=Manual, Apply Physical Camera Exposure=false và Exposure Compensation=0. Không có PostProcessVolume/camera override thứ hai. Ghi trạng thái local exposure thay vì giả định nó không hoạt động. Nếu không khóa được môi trường, chỉ ghi ca là chưa đủ điều kiện so.

Manual exposure theo [Auto Exposure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6) giúp tránh một nguồn thay đổi độ sáng tự động; nó không biến ảnh chụp thành phép đo màu chuẩn. Cùng một bộ chỉnh màu được giữ cho cả cặp, không “cứu” riêng một ứng viên.

Thời gian chờ quy ước trước khi ghi ảnh là 5 giây tại mốc, với cảnh không tương tác. Đây là điều kiện protocol, **không phải bằng chứng streamer đã hoàn tất**. Ghi trạng thái streaming quan sát cùng ảnh; nếu chất lượng tiếp tục đổi hoặc có cảnh báo ngân sách, đánh dấu Unsettled/Inconclusive, không tăng thời gian tùy ý rồi gọi là cùng protocol.

### 4.4. Vì sao thiết kế như vậy?

| Quyết định | Lý do | Đánh đổi / cách đối chiếu |
|---|---|---|
| Hai nguồn, màu và data tách biệt | Chống dùng một chuyển đổi màu cho mọi nghĩa | Thêm asset nhưng từng hợp đồng kiểm được |
| Không alpha trong baseline | Cô lập RGB và tránh kênh xuất bị quên | Không chứng minh trường hợp opacity |
| Card UV0 đầy, camera trực diện | Có phép tính chiếu đơn giản và hạn chế biến lẫn | Không đại diện mọi mesh/UV/góc xiên |
| Ba asset màu cùng nguồn | Thay độ phân giải mà không sửa chart | Phải kiểm các setting khác thực sự giống |
| Proof lấy bốn vùng rộng | Bắt sai kênh/gamma rõ, tránh lấy ở biên | Không kiểm mọi texel hoặc sai số toàn ảnh |
| Tách ColorView và Surface | Không đổ thay đổi ánh sáng cho lỗi màu | Cần hai cổng nghiệm thu khác nhau |
| Không thay pool/global bias | Không sửa môi trường chung để cứu một ảnh | Cảnh báo ngân sách phải có nghiên cứu riêng |

Ba nhánh lỗi phải dừng rõ: source không đúng thì dừng trước import; sampler lỗi thì dừng trước quan sát hình; môi trường khác nhau thì chưa so độ phân giải. Người dựng không được chuyển sang “đẹp hơn” để bỏ qua lỗi cấu hình đã tìm thấy.

### 4.5. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–11 triển khai cùng một Museum Texture Contract Lab: tạo nguồn → import có manifest → đọc lại asset → dựng Material → kiểm nghĩa dữ liệu → so hình → chọn ứng viên và phục hồi. Đầu vào là MTC-R01, hai PNG, Card và điều kiện nhìn đã chốt; đầu ra là bộ nguồn/asset/Material cùng hồ sơ từng cổng, không chỉ một ảnh biển trông đẹp.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Miền pixel, byte/kênh, encoding, kích thước và revision của hai PNG | Dừng trước import; không dùng thumbnail hoặc tên file thay kiểm nguồn |
| Asset | Đúng Source File, preset/sRGB, cap, mip/group và encode context sau Save | Giữ mismatch theo asset; chưa gom ba ứng viên vào phép so chỉ đổi cap |
| Graph và dữ liệu | Parent/parameter/slot, compile, D0..D3 và ca âm cùng source/threshold | Giữ lỗi compile khác proof đỏ; baseline chưa đạt thì chưa diễn giải Surface |
| Hình trong cảnh | Đúng cap/ViewId, camera/output/exposure và chín row cùng protocol | Giữ Unsettled/Inconclusive hoặc sai khác thực; không đổi tiêu chí riêng cho bản nhỏ |
| Phạm vi quyết định | Tiêu chí từng vùng, platform được kiểm, số đo có đơn vị và phạm vi | Giữ EDITOR_CANDIDATE_ONLY hoặc NOT MEASURED; pool không tự thành VRAM riêng của biển |
| Phục hồi và chuyển giao | Source/settings/Material cùng revision sau reimport, proof/ảnh mới và Unknowns | Giữ bằng chứng cũ như lịch sử; chưa kiểm lại thì không ký trạng thái đã phục hồi |

Bảy lựa chọn ở mục 4.4 có dấu vết tương ứng: hai nguồn được kiểm qua manifest kênh; không alpha qua source audit; Card/camera qua transform; ba cap qua readback; proof qua bốn UV; hai Material qua graph/slot; ngân sách qua hồ sơ không có override bù. Người nhận phải lần được từ một row tới đúng lớp dữ liệu và giải thích vì sao cổng ấy không xác nhận những lớp còn lại.

**Ngoại lệ cần bàn giao rõ:** baseline có bốn proof xanh nhưng Color512 không đạt sọc rộng tại C1. Dữ kiện đó không cho phép nới Tolerance để chọn 512: proof kiểm nghĩa số tại điểm, còn yêu cầu thất bại thuộc chi tiết không gian. Giữ cả hai kết quả, kiểm ứng viên kế tiếp theo cùng protocol; nếu chưa có hồ sơ target thì quyết định vẫn có giới hạn Editor.

## 5. Tạo và kiểm nguồn: không để thumbnail quyết định ý nghĩa

### 5.1. Nguồn màu PanelColor_R01

Dùng công cụ ảnh được phép, tạo canvas 2048×1024, RGB 8-bit mỗi kênh, không alpha, không indexed palette. Quy ước x tăng sang phải, y tăng xuống dưới, gốc pixel (0,0) ở góc trên trái. Mọi miền dưới đây dùng cận đầu bao gồm, cận cuối không bao gồm. Tô không anti-alias cho chart; không có blur, noise hay sharpen trước xuất.

1. Toàn ảnh là nền mã RGB (32,48,64).
2. Bốn ô màu ở y thuộc [64,256). Các khoảng x và mã màu ở bảng.
3. Năm ô xám ở y thuộc [320,512), x theo công thức dưới.
4. Sáu vùng sọc ở y thuộc [640,896), không có chữ raster.
5. Các pixel không thuộc vùng trên giữ nền ban đầu.

| Ô | Miền x | Mã RGB8 |
|---|---|---|
| C0 | [64,448) | (192,64,48) |
| C1 | [512,896) | (48,160,96) |
| C2 | [960,1344) | (48,96,192) |
| C3 | [1408,1792) | (192,160,48) |

Với ô xám i=0..4, miền x=[64+384i,384+384i). Mỗi ô rộng 320 pixel; các mã lần lượt (0,0,0), (64,64,64), (128,128,128), (192,192,192), (255,255,255). Vùng cuối kết thúc x=1920, còn lề phải.

Với vùng sọc j=0..5, miền x=[64+320j,384+320j), bề rộng sọc b thuộc 1,2,4,8,16,32 pixel. Với từng pixel trong miền, đặt RGB bằng đen khi floor((x-(64+320j))/b) chẵn, trắng khi lẻ. Cùng công thức cho mọi hàng y của vùng. Đây là chart chẩn đoán; sọc 1 pixel không phải thông tin bắt buộc người chơi phải đọc ở xa.

Có thể dùng đường hình chữ nhật trong công cụ ảnh hoặc script nguồn tự biên soạn để tạo chart, nhưng phải kiểm byte và miền sau xuất. Bài không yêu cầu tải ảnh mẫu từ Internet. Xuất PNG với pixel sRGB như khai báo; không xuất JPEG, không tự resample, không đổi profile qua bước tối ưu ảnh không được ghi nhận.

Manifest nguồn ghi kích thước, bit depth, số kênh, color profile/encoding, ứng dụng/phiên bản, phương pháp xuất, ngày kiểm và SourceRevision=MTC-R01. Nếu có checksum do công cụ nguồn tính, lưu cạnh tên file để phát hiện thay đổi. Không bịa checksum trong tài liệu và không dùng ngày sửa file thay nội dung thực.

Kiểm ít nhất tâm các ô C0..C3, năm ô xám, một cặp sọc đen–trắng ở mỗi vùng và lề nền. Các điểm này chỉ xác nhận công thức nguồn tại điểm chọn; còn toàn bộ ảnh cần nguồn tạo có kiểm và phép kiểm miền. Việc một pixel ở giữa đúng không cho phép gọi mọi cạnh đúng.

### 5.2. Nguồn dữ liệu PanelData_R01

Tạo canvas 512×256, RGB8, không alpha. Xuất giá trị kênh như dữ liệu, không điều chỉnh gamma hoặc convert màu để làm thumbnail “dễ nhìn”. Xác định các kênh độc lập:

- R=255 khi 32≤x<128 và 32≤y<224, ngược lại R=0. Đây là vùng chọn nhị phân để kiểm.
- G=32,96,160,224 tương ứng bốn phần tư chiều ngang [0,128), [128,256), [256,384), [384,512). Đây là roughness mã hóa tuyến tính.
- B=128 ở mọi pixel. Đây là sentinel dùng để bắt phép hiểu màu sai; nó không phải AO hay dữ liệu normal.

Packed RGB nhìn tổng hợp có thể mang màu kỳ lạ. Không chỉnh cân bằng trắng hoặc saturation vì “mask trông vàng”. Người nhận phải có bảng kênh trên, không suy nghĩa B từ quy ước ORM quen thuộc. Khi dùng nguồn khác, hợp đồng kênh phải thay rõ trước khi nối Material.

Bốn UV probe nằm giữa các phần tư, tránh mép và vùng R chuyển tiếp:

| Probe | UV | R kỳ vọng tuyến tính | G kỳ vọng tuyến tính | B kỳ vọng tuyến tính |
|---|---|---|---|---|
| D0 | (0,125;0,5) | 1 | 32/255 | 128/255 |
| D1 | (0,375;0,5) | 0 | 96/255 | 128/255 |
| D2 | (0,625;0,5) | 0 | 160/255 | 128/255 |
| D3 | (0,875;0,5) | 0 | 224/255 | 128/255 |

Dấu chấm phẩy tách U và V trong bảng Việt; nhập node bằng số thập phân theo locale của Editor, ví dụ U=0.125, V=0.5. Không nhập chuỗi “0,125;0,5” vào một pin số.

Tại R của D0, vị trí lấy mẫu nằm sâu trong hình chữ nhật; D1..D3 nằm ngoài. B là hằng toàn ảnh nên không phụ thuộc biên dải. G được dùng làm dữ liệu, không phải năm mức xám của ảnh màu: hai nguồn có các mã gần nhau không làm chúng có cùng encoding.

Kiểm source bằng công cụ hiển thị kênh và đọc số trước import. Nếu file được phần mềm tự thêm alpha hoặc đổi sang 16-bit, dừng và ghi sai khác; không tự xem như tương đương vì kích thước nhìn còn đúng. Những cấu hình đó có thể hợp lệ ở dự án khác nhưng không phải fixture hiện tại.

### 5.3. Hợp đồng nguồn và asset không được nhập làm một

Trong bài này cùng file màu được import thành ba asset riêng; mỗi asset phải chỉ đúng file MTC-R01 và Imported=2048×1024. Suffix _512 là **ý định cap**, không phải xác nhận kích thước nguồn hay định dạng đầu ra. Nếu một asset thực sự được import từ ảnh 512×256 khác, không gộp nó vào cặp thử.

## 6. Import và cấu hình asset có thể đọc lại

### 6.1. Trước Import

Chốt Project/EngineVersion, Working Color Space, RHI đang dùng, nền tảng dự định và tên profile. Không dùng một tên “mobile” chung cho mọi thiết bị. Fixture ban đầu chỉ là baseline Editor; TargetValidation để NOT RUN cho tới khi thực sự có build và thiết bị được chọn.

Import từng nguồn, không kéo cả thư mục có tệp không liên quan. Mở asset vừa tạo và đối chiếu Source File/Imported Size trước đặt preset. Nếu công cụ tự nhận ảnh thành loại khác, sửa về đúng hợp đồng và ghi nhận, không để heuristics từ tên suffix thay phép kiểm.

Các giá trị sau là **cấu hình chủ ý của fixture**, không phải giá trị mặc định của Unreal:

| Trường | Color_2048 | Color_1024 | Color_512 | Data |
|---|---|---|---|---|
| Source | PanelColor_R01 | Cùng source | Cùng source | PanelData_R01 |
| Compression Settings | Default | Default | Default | Masks (no sRGB) |
| sRGB | Bật | Bật | Bật | Tắt |
| Maximum Texture Size | 2048 | 1024 | 512 | 512 |
| LOD Bias riêng asset | 0 | 0 | 0 | 0 |
| Texture Group | World | World | World | WorldSpecular |
| Mip Gen Settings | SimpleAverage | SimpleAverage | SimpleAverage | SimpleAverage |
| Num Cinematic Mip Levels | 0 | 0 | 0 | 0 |
| Never Stream | Tắt | Tắt | Tắt | Tắt |
| Virtual Texture Streaming | Tắt | Tắt | Tắt | Tắt |
| X/Y Address | Clamp / Clamp | Như cột đầu | Như cột đầu | Clamp / Clamp |

WorldSpecular ở đây là một nhóm cấu hình dữ liệu bề mặt được chọn cho lab, không có nghĩa mask là màu phản xạ. Muốn dùng nhóm khác trong production thì đọc chính sách group của dự án và tạo protocol mới. Bài không sửa Device Profile hoặc LOD group toàn cục.

Giữ Filter theo Texture Group ở cả bộ, không dùng Nearest để cứu sọc. Không bật chroma key, composite hay chỉnh brightness/curve/hue riêng. Ghi lại giá trị hiệu lực của các phần này, vì asset được copy từ nơi khác có thể mang chỉnh sửa cũ. Tắt Editor Defer Compression khi hoàn tất cấu hình, Save và chờ trạng thái xử lý asset ổn định; ghi Encode Speed/SDK đang được báo. Không coi Save là bằng chứng cook.

### 6.2. Đọc lại sau Apply/Save

[Texture Asset Editor, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-asset-editor-in-unreal-engine?application_version=5.6) phân biệt Imported, Displayed, Max In-Game, Format và thông tin mip. Dùng các nhãn ấy làm cột có ngữ cảnh, không chép một con số “size” không tên. Giữ ảnh chụp Details của cùng asset với nguồn và preset còn đọc được.

Một row audit có:

```text
AssetPath, SourceRevision, ImportedWidth, ImportedHeight
CompressionPreset, sRGB, SourceColorSettings, MaxTextureSize
TextureGroup, AssetLODBias, MipGen, NeverStream, VirtualTexture
FormatReported, MaxInGameReported, NumMipsReported, EncodeContext
ReadbackTime, SavedState, SettingsMatch, EvidenceRef, Unknowns
```

SettingsMatch chỉ so đầu vào khai báo với giá trị đọc lại. Không tự gán FormatReported=BC1 từ chữ Default. Không điền MaxInGameReported=512×256 chỉ vì suffix _512. Nếu group/platform giới hạn thêm, ghi kết quả thực và lý do còn cần tra, rồi kiểm tính so sánh của ba ứng viên.

Thông tin [UTexture trong schema UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/Texture?application_version=5.6) giúp đối chiếu tên/property và giới hạn của các setting. Bài chỉ tham khảo schema; không cần bật Python hoặc chạy script sửa hàng loạt. Không đánh đồng MaxTextureSize=0 với một kích thước cụ thể, cũng không coi tùy chọn giảm lossy bổ sung là nén block hoàn toàn không mất mát.

### 6.3. Chỉ thay đổi một yếu tố

Cặp chính Color_2048–Color_1024–Color_512 phải giống nhau trừ Maximum Texture Size. Nếu SDK/encode mode, sRGB, SourceRevision hoặc MipGen khác, cặp chưa đạt điều kiện. Chưa so chất lượng ảnh trước khi sửa sai lệch này.

Bản ca âm T_MTC_Data_WrongGamma được import riêng từ **cùng source Data**, chọn Default, sRGB bật, cùng cap và mip. Nó chủ ý vi phạm nghĩa dữ liệu; không được thay baseline. Hai thay đổi preset+encoding ở ca này nhằm tạo **pipeline âm có tên**, không dùng ca ấy để đo riêng hiệu ứng codec. Ca nghiên cứu codec thực sự phải giữ encoding đúng và đổi preset tương thích một yếu tố.

## 7. Material hoàn chỉnh: trình bày, kiểm nghĩa và giới hạn

### 7.1. M_MTC_ColorView

Tạo Material Domain=Surface, Blend Mode=Opaque, Shading Model=Unlit. Thêm TextureCoordinate CoordinateIndex=0, UTiling=1, VTiling=1. Thêm TextureSampleParameter2D có Parameter Name=ColorTex, default=T_MTC_Color_2048, Sampler Type=Color, Sampler Source=From texture asset, MipValueMode=None để lấy mip theo điều kiện thông thường.

Nối TexCoord vào UVs; RGB của sample vào Emissive Color. Không multiply bằng một số để bù sáng, không thêm gamma/power node. Không nối Alpha vào gì. Material này dùng để nhìn đường màu và chi tiết mà không trộn roughness với ánh sáng.

Tạo MI_MTC_C2048, C1024, C512 cùng parent, chỉ override ColorTex bằng đúng asset. Readback parent, parameter name và asset path từng instance. [Material Parameter Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-parameter-expressions-in-unreal-engine?application_version=5.6) mô tả parameter và sampler; cần kiểm asset lẫn node, không chỉ thấy thumbnail instance đổi.

Áp từng instance lần lượt lên **cùng Card**, không đặt ba biển cạnh nhau rồi so vị trí màn hình khác. Mỗi lần đổi kiểm đúng component/slot và chờ shader xử lý xong trước thu. Nếu compile lỗi, dừng và giữ log; một ô checker mặc định không phải chất lượng của ứng viên.

### 7.2. M_MTC_Surface

Tạo master Surface/Opaque/Default Lit, không Two Sided, không WPO. TextureCoordinate UV0 nối tới hai sample:

- ColorTex: T_MTC_Color_2048, Sampler Type=Color.
- DataTex: T_MTC_Data, Sampler Type=Masks, cùng UV; RGB không đi qua Power hay color adjustment.

Nối ColorTex.RGB tới Base Color, DataTex.G tới Roughness, Constant=0 tới Metallic, Constant=0.5 tới Specular và Constant=1 tới Ambient Occlusion. Normal để trống dùng normal bề mặt. R và B của DataTex dành cho chẩn đoán trong lab, không tự gán vào Metallic/AO theo thói quen tên ORM.

```text
UV0 ──> ColorTex [Color] ── RGB ──> Base Color
  └──> DataTex  [Masks] ── G ────> Roughness
Metallic=0; Specular=0.5; AO=1
Normal unconnected; no WPO; Opaque Default Lit
```

Ý nghĩa các đầu vào bề mặt được nêu ở [Material Inputs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine?application_version=5.6). G tăng không có nghĩa pixel phải sáng tăng đều: phản xạ còn phụ thuộc cảnh. Ca Surface kiểm vùng điều khiển và quan sát phản ứng, không thay phép kiểm số của mask.

Tạo MI_MTC_SurfaceBase, parent đúng master, không thêm override khác. Với ca này dùng một Rect Light Movable ở (-150,-150,200), hướng về tâm Card; đặt Source Width=100 cm, Source Height=50 cm, Intensity Units=Lumens, Intensity=3000 và màu trắng. Ghi rotation/hướng thực sau khi căn, giữ cố định trong mọi ca Surface. Không cần ánh sáng này cho ca ColorView. Không suy sự có mặt của Rect Light rằng mọi RHI sẽ tạo highlight giống nhau.

Nếu ảnh chưa cho phân biệt các dải nhám, ghi SurfaceObservation=Inconclusive. Có thể thiết kế revision ánh sáng mới cho mọi ứng viên, nhưng không tăng đèn riêng một dải hoặc sửa G để “thấy cho rõ”. Bài không chứng minh giá trị roughness thật từ hình dạng highlight.

### 7.3. M_MTC_DataProof và bốn probe

Tạo Material Surface/Opaque/Unlit. Đây là Material chẩn đoán điểm, **không** là vật liệu sản phẩm để xuất bản. Một TextureSampleParameter2D DataTex default=T_MTC_Data, Sampler Type=Masks, Sampler Source=From texture asset. Đặt MipValueMode=MipLevel; pin Level nhận Constant 0. Việc cố định mip chỉ nằm trong proof này, không đưa sang ColorView/Surface.

Thêm ScalarParameter ProbeU/ProbeV ghép float2; ExpectedR/G/B ghép float3 có tên mô tả ExpectedRGB trong recipe. Tolerance=0.04 là dung sai của bài, không phải cam kết codec.

Dùng các node thường để tính:

```text
sample = TextureSample(DataTex, ProbeUV.RG, explicit mip 0).RGB
error3 = Abs(sample - ExpectedRGB.RGB)
errorMax = Max(Max(error3.R, error3.G), error3.B)
If(A=errorMax, B=Tolerance):
  A > B  -> (1,0,0)
  A == B -> (0,1,0)
  A < B  -> (0,1,0)
If output -> Emissive Color
```

Không nối Max nhầm giữa sample và expected. Ghép ExpectedR/G/B đúng thứ tự, không lấy Alpha thay B. Đây là graph được đặc tả, không phải HLSL đã compile. Các loại sampler khác nhau có enum trong [MaterialSamplerType, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MaterialSamplerType?application_version=5.6); nếu compiler yêu cầu kiểu khác ở bản engine thực, giữ error và đối chiếu hợp đồng, không chuyển mọi node sang Color rồi bỏ qua cảnh báo.

Tạo MI_MTC_Proof_D0..D3, cùng DataTex và Tolerance; nhập các scalar theo bảng sau, không nhập mã 8-bit vào color picker. Các parameter thật là DataTex, ProbeU, ProbeV, ExpectedR, ExpectedG, ExpectedB và Tolerance.

Giá trị thập phân dùng trong instance:

| Probe | ProbeU | ProbeV | ExpectedR | ExpectedG | ExpectedB |
|---|---|---|---|---|---|
| D0 | 0.125 | 0.5 | 1 | 0.1254901961 | 0.5019607843 |
| D1 | 0.375 | 0.5 | 0 | 0.3764705882 | 0.5019607843 |
| D2 | 0.625 | 0.5 | 0 | 0.6274509804 | 0.5019607843 |
| D3 | 0.875 | 0.5 | 0 | 0.8784313725 | 0.5019607843 |

Mỗi ca gán một proof instance lên Card, ghi parameter cạnh ảnh. Bốn proof xanh chỉ kiểm bốn UV/mip 0/threshold ấy; không xác nhận mọi texel, mip, mức cư trú hoặc độ chính xác màu toàn pipeline.

### 7.4. Ca âm WrongGamma có đường riêng

Duplicate **Material graph proof**, đặt tên M_MTC_ProofWrongGamma, DataTex default=T_MTC_Data_WrongGamma và đổi Sampler Type=Color cho đúng loại asset âm. Giữ UV, expected, tolerance và nhánh so sánh giống baseline. Tạo instance cho D0..D3.

B constant 128 nếu bị sRGB decode sẽ khác expected tuyến tính khoảng 0.286 theo ví dụ mục 2, lớn hơn 0.04; vì thế dự kiến proof báo đỏ. Tuy nhiên, nếu baseline đỏ thì phải điều tra trước; không coi một ca âm đỏ là phép nghiệm thu rằng baseline đúng. Nếu cả hai xanh, kiểm source, shader/instance, sampler và điều kiện màu; đừng đổi tolerance tới khi ảnh phù hợp mong đợi.

Một ca âm khác là để asset baseline đúng nhưng cố dùng sampler Color không tương thích. Kết quả dự kiến có thể là lỗi compile, không phải ảnh đỏ. Ghi đúng loại thất bại. Hai loại ca âm này trả lời hai câu hỏi khác nhau: mismatch bị compiler chặn và pipeline hợp lệ về kiểu nhưng sai ngữ nghĩa dữ liệu.

## 8. Một lượt kiểm trong Editor: nguồn nào, ảnh nào, ngữ cảnh nào?

### 8.1. Chuẩn bị một CaseId

Mỗi ca có CaseId, AssetRevision, MaterialRevision, MapRevision và ViewId. Bắt đầu bằng checklist nguồn, không bằng việc mở ảnh cuối cùng đã thu. Ghi target của ca: Settings, DataMeaning, ColorAppearance, SpatialDetail, SurfaceResponse hoặc PlatformCost. Một lượt có thể thu nhiều dấu vết, nhưng kết luận từng mục tách riêng.

Dùng kết quả ba trạng thái nền:

- NOT RUN: chưa thực hiện thao tác/quan sát cần có.
- PASS hoặc FAIL: có điều kiện đầu và bằng chứng đối chiếu tiêu chí.
- INCONCLUSIVE: đã có quan sát nhưng chưa phân biệt được nguyên nhân hoặc chưa khóa điều kiện.

Thêm NOT MEASURED cho số chi phí chưa đo và NOT TESTED cho trải nghiệm/đọc hiểu chưa khảo sát; không thay chúng bằng0.

### 8.2. Texture Editor không thay level view

Trong Texture Editor, kiểm riêng RGB và từng kênh. Với Data, xem R/G/B theo hợp đồng; B phải là một mặt phẳng xám trong nguồn, R là vùng nhị phân, G là bốn bậc. Preview composite không có nghĩa sản phẩm cần mang màu composite ấy.

Chọn mip cụ thể để quan sát ảnh lọc và ghi MipIndex/DisplayedSize. Khi quay về chế độ tự chọn, ghi rõ trạng thái đã đổi. Mip 0 của source và mip 0 của tài nguyên đã giới hạn có thể được trình bày trong ngữ cảnh khác nhau; dùng tên UI và kích thước thực đang báo, không đoán từ số 0.

Trong level, cùng một Material Instance đang gán phải được xác nhận bằng component slot. Một thumbnail xanh trong instance không thay ảnh của Card trong level. Nếu viewer bị giữ ở một MI khác, ca không có bằng chứng dù tên tab có vẻ đúng.

### 8.3. Hồ sơ tối thiểu cho mỗi ảnh

```text
CaseId / RunLabel / SourceRevision / AssetPath
SettingReadbackRef / MaterialPath / ParameterReadbackRef
MapRevision / CardTransform / ViewId / CameraTransform / FOV
OutputWidthHeight / ScreenPercentage / AA / Quality / RHI
ExposureAndPostProcess / StreamingObservation / WaitProtocol
Expected / Observed / Result / EvidenceRef / Unknowns
```

Expected là tiêu chí trước chạy. Observed phải mô tả điều thấy hoặc số thực đọc được, không chép Expected. Ví dụ “D2 hiển thị xanh sau khi gán MI_Proof_D2, ảnh E17” chỉ hỗ trợ proof ấy. Không sửa nó thành “G toàn ảnh chính xác tuyệt đối”.

Trước cặp ảnh so độ phân giải, đọc lại các setting khác bằng cùng manifest. Sau ca âm, phục hồi đúng asset và parent baseline, xem lại D0..D3 rồi mới thu ca tiếp. Không để WrongGamma hoặc explicit mip 0 lẫn vào protocol production.

### 8.4. Thứ tự nghiệm thu hợp lý

1. Nguồn đúng kích thước/kênh/ý nghĩa.
2. Setting của asset đọc lại khớp.
3. Material compile, slot/parameter đúng và không có đường bù.
4. Proof dữ liệu qua positive và negative control.
5. Bộ ảnh ColorView với ba cap ở ba ViewId.
6. Ca Surface riêng, cùng data và ánh sáng đã chốt.
7. Quyết định Editor có giới hạn; platform/cost còn chưa kiểm thì để mở.

Nếu bước3 hỏng, dừng các kết luận bước4–7. Nếu bước4 hỏng, không sửa roughness trong Material sản phẩm để che. Nếu chỉ cặp ảnh chất lượng không đủ điều kiện, hồ sơ setting đúng vẫn có thể được giữ, nhưng chưa chốt cap production.

## 9. Chọn độ phân giải bằng điều kiện sử dụng

### 9.1. Cận tính hình học, không phải mip quan sát

Với Card trực diện rộng 200 cm, camera FOV ngang 90 độ, output rộng 1920 pixel, mô hình pinhole cho bề rộng chiếu:

```text
ProjectedWidth ≈ OutputWidth × CardWidth / (2 × Distance × tan(HorizontalFOV/2))
C1: 1920 × 200 / (2 × 300 × 1) = 640 pixels
C2: 320 pixels
C3: 160 pixels
```

Đó là phép tính từ fixture, không đo kích thước ảnh thật. Camera off-axis, screen percentage, crop, dynamic resolution hoặc UV khác sẽ đổi điều kiện. Phép tính không chỉ ra mip nào đã được nạp; nó chỉ giúp đặt câu hỏi về mức chi tiết cần giữ.

Vùng sọc 32 pixel trong nguồn 2048 chiếm 32/2048 bề rộng Card. Ở C1, một sọc như vậy có bề rộng chiếu xấp xỉ 10 pixel; ở C3 khoảng 2,5 pixel. Sọc1 pixel nguồn ở C3 nhỏ hơn một pixel màn hình rất nhiều, nên không được đặt tiêu chí “mọi sọc còn tách rõ ở mọi mốc”. Hình còn phụ thuộc filter và AA, không chỉ phép chia.

Trong bài, yêu cầu dùng đề xuất trước chạy:

| Vùng / View | Tiêu chí thiết kế |
|---|---|
| C1, bốn ô màu | Danh tính vùng và viền không sai bố cục |
| C1, sọc 32 và 16 | Có thể phân biệt các dải rộng, không bị gộp toàn vùng |
| C2, sọc 32 | Không mất toàn bộ nhịp phân vùng khi ảnh ổn định |
| C3, màu và dấu lớn | Bố cục lớn còn nhận ra; không yêu cầu đọc vi chi tiết |
| Mọi View | Không chấp nhận alias/flicker gây khó chịu qua protocol chuyển động riêng |
| Mask proof | Theo bốn UV/mip 0, không lấy yêu cầu màu thay số dữ liệu |

Các tiêu chí quan sát hình phải được đội thiết kế chấp thuận trước khi chốt. Bài không có người dùng thật nên chưa chứng nhận dễ đọc. Chữ chỉ dẫn bắt buộc của sản phẩm nên có giải pháp UI/typography riêng phù hợp, không chỉ nhét vào chart rồi tăng cap.

### 9.2. Bộ so 3×3 không được đổi luật giữa chừng

Thu ColorView ở C1/C2/C3 cho từng Color_2048, Color_1024 và Color_512. Cùng source và setting ngoài cap; cùng camera theo tọa độ, output và thời gian chờ. Chín row mang ID V-cap-view; ảnh lưu không rescale khi so. Nếu cần phóng để tìm block artifact, tạo ảnh crop có nhãn, không thay ảnh toàn cảnh gốc.

Chấm riêng ColorRegion, WideStripe, EdgeArtifact và StabilityEvidence. Mục StabilityEvidence giữ NOT TESTED nếu chỉ có ảnh tĩnh; không dùng một screenshot để tuyên bố không rung khi di chuyển. So cùng vùng ảnh, giữ cả trường hợp kém hơn. Không dùng tên cap làm đáp án.

Quy tắc quyết định: chọn ứng viên nhỏ nhất **đã có bằng chứng đạt toàn bộ yêu cầu đang xét**, chứ không chọn “nhỏ nhất có thumbnail còn đẹp”. Nếu cap 512 không đạt C1 nhưng 1024 đạt, 1024 là ứng viên cho điều kiện ấy; platform chưa kiểm thì chưa gọi là cấu hình cuối mọi thiết bị. Nếu tất cả không đạt, xem lại nội dung chart/UV/yêu cầu nhìn trước khi tăng vô hạn.

## 10. Chi phí: tính được gì, phải đo gì?

### 10.1. Byte lý thuyết có nhãn

Nguồn màu có 2.097.152 texel. Nếu giả định biểu diễn RGBA8 không nén chỉ mip đầu, số byte là 8.388.608, tức 8 MiB. Đó không phải kích thước PNG, .uasset hoặc VRAM đang cư trú. RGB8 nguồn cũng không bảo đảm tài nguyên GPU giữ đúng 3 byte/texel.

Với một codec block 4×4 **giả định** có b byte/block:

```text
LevelBytes(W,H,b) = ceil(W/4) × ceil(H/4) × b
NextW = max(1,floor(W/2)); NextH = max(1,floor(H/2))
ChainBytes = sum LevelBytes over levels down to 1×1
```

Nếu b=8, mip đầu 2048×1024 cần 1 MiB; nếu b=16 thì 2 MiB. Chỉ dùng khi định dạng thực phù hợp giả định ấy. Hạ mỗi cạnh một nửa làm số texel mip đầu còn một phần tư; các mip rất nhỏ vẫn có làm tròn block. Không suy full chain chính xác bằng một tỷ lệ 4/3 rồi gọi là số engine.

[Texture Format Support and Settings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-format-support-and-settings-in-unreal-engine?application_version=5.6) có ví dụ block compression và quan hệ kích thước; một số phần trang còn mang bối cảnh engine cũ. Bài chỉ dùng nguyên tắc phân biệt mô hình với số đọc thực, không sao chép giới hạn phần cứng cũ thành cam kết cho project.

### 10.2. Một bảng đo có phạm vi

Nếu quyết định sản xuất cần chi phí, phải có TargetPlatform/Device, build configuration, RHI, output và scene giống nhau. Ghi riêng size nguồn, thông tin tài nguyên hiện trong Editor, kết quả cook/package và metrics runtime. “Resource Size” của một asset không đại diện mọi allocation GPU; dung lượng package không đại diện pool.

[Texture Streaming Metrics, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-streaming-metrics-in-unreal-engine?application_version=5.6) mô tả STAT STREAMING và các nhóm memory. Dùng để bổ sung hồ sơ scene, không gán toàn bộ pool cho một biển. Một thay đổi cap có thể ảnh hưởng nguồn khác trong ngân sách; cần giữ điều kiện và những texture cùng hiện.

Hồ sơ chi phí chưa chạy giữ:

```text
TargetValidation=NOT RUN
CookedFormat=NOT OBSERVED
ResidentMemory=NOT MEASURED
FrameCost=NOT MEASURED
PackageDelta=NOT MEASURED
Decision=EDITOR_CANDIDATE_ONLY
```

Không điền số 0 vào ô trống. Không dùng ví dụ 8 MiB phía trên làm ResidentMemory. Nếu chỉ nhiệm vụ nhập asset, có thể bàn giao ứng viên cùng phần đo còn mở; cần nói rõ giới hạn ấy.

## 11. Nghiệm thu độc lập và phục hồi baseline

### 11.1. Ma trận ca

Mỗi ca dùng MTC-R01 đã audit, trừ hàng có chuỗi thay đổi rõ. Các ca âm tạo bản riêng; sau ca phải trả lại Card/material/settings baseline. Mọi Observed hiện là **NOT RUN**.

| ID | Điều kiện / thao tác | Điều cần đối chiếu |
|---|---|---|
| T01 | Kiểm hai PNG trước import | Kích thước/kênh/byte probe đúng, không alpha |
| T02 | Import ba Color từ cùng nguồn | Imported giống; chỉ cap khác sau cấu hình |
| T03 | Mở lại sau Save | Setting readback khớp manifest, không suy từ suffix |
| T04 | Compile ColorView/Surface | Parameter/slot/sampler đúng, không checker thay texture |
| T05 | Chạy bốn DataProof baseline | D0..D3 có ảnh/parameter riêng, kỳ vọng trong tolerance |
| T06 | WrongGamma proof ở bốn UV | Pipeline âm dự kiến đỏ; baseline không bị sửa |
| T07 | Sampler Color không tương thích asset data | Giữ lỗi compile đúng loại, không gọi là hình đỏ |
| T08 | Cố ý đảo G/B trên bản Material âm | Phát hiện sơ đồ pin sai dù texture settings đúng |
| T09 | Color2048 tại C1/C2/C3 | Ba ảnh cùng protocol, vùng/viền có đánh giá riêng |
| T10 | Color1024 tại C1/C2/C3 | So với T09 mà không đổi nguồn/camera |
| T11 | Color512 tại C1/C2/C3 | Giữ mọi sai khác, không đổi tiêu chí để đạt |
| T12 | Chọn mip khác trong Texture Editor | Ghi đúng ngữ cảnh preview, không gọi là mip runtime |
| T13 | Bản âm NoMipMaps | Chỉ diagnostic; không ký stability từ ảnh đứng yên |
| T14 | SurfaceBase với đèn cố định | Roughness nối G, ảnh bề mặt tách khỏi proof số |
| T15 | Bản âm có alpha không chủ ý | Source audit chặn, không giả định vô hại |
| T16 | Đổi source B từ 128 thành 64 ở R02 | Audit/proof phát hiện khác hợp đồng, không sửa expected giấu đổi |
| T17 | Reimport R01 sau T16 | Đọc lại nguồn/settings và proof; không giả định tự phục hồi |
| T18 | Một asset có SDK/encode context khác | Không gom vào cặp chất lượng chuẩn |
| T19 | Thử candidate trên target thật | Ghi build/device/format/ảnh; không mượn preview thay |
| T20 | Đóng/mở project và kiểm bàn giao | Asset/material/setting còn truy nguyên, không còn bản âm gán nhầm |

PASS của T04 không bù T05 thiếu. T06 đỏ khi T05 chưa chạy chỉ là control âm được quan sát, chưa đủ ký data pipeline. Nếu một ca không có môi trường hợp lệ, giữ Inconclusive và reason, không chuyển nó thành PASS vì kết quả nhìn hợp lý.

### 11.2. Reimport không phải nút khôi phục mọi thứ

T16 chỉ thay **B của nguồn data** trên một nhánh R02, không sửa baseline file mà không có bản phục hồi. Dùng asset thử riêng, giữ SourceRevision và checksum nếu có. Expected của R01 vẫn 128/255; proof R02 theo Expected cũ dự kiến báo sai. Điều đó kiểm khả năng bắt thay đổi, không chứng minh R02 không thể là một thiết kế hợp lệ.

Khi trở lại R01, kiểm Source File, Imported, preset, sRGB, cap, source color settings và Material parameter. Kiểm Editor có đang hiển thị một mip chọn tay hoặc cache ảnh cũ không. Save, mở lại và thu proof mới; không dùng ảnh PASS trước R02 làm bằng chứng sau reimport.

Nếu nguồn đúng nhưng setting đổi, sửa đúng lớp rồi lập row phục hồi. Nếu nguồn sai, không tăng tolerance hoặc gắn nhãn revision cũ. Trạng thái cuối của bàn giao phải chỉ rõ baseline nào được giữ và bản thử nào không được dùng.

### 11.3. Bàn giao có thể rà lại

Tối thiểu có nguồn hợp pháp, manifest kênh, cấu hình từng asset, graph Material, mesh/UV/camera, ma trận ca, ảnh còn metadata và phiếu quyết định cap. Kèm danh sách platform chưa kiểm, số chưa đo và câu hỏi về readability còn mở.

Người nhận phải lần được từ một ảnh V-1024-C1 tới asset, source, settings, MI và camera. Nếu thiếu một mắt xích, giữ ảnh như dữ kiện phụ chứ chưa dùng để chọn cấu hình cuối. Không cần một báo cáo dày nhưng không có revision; cần một bộ nhỏ mà các phần không mâu thuẫn.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả có thể có | Cách sửa và kiểm lại |
|---|---|---|
| Roughness tối hơn dự kiến | Scalar bị giải mã sRGB làm Material nhận số khác; độ nhám không còn theo hợp đồng nguồn | Kiểm byte rồi asset data/sampler, chạy D0..D3 và WrongGamma riêng; không bù bằng ánh sáng |
| Màu đúng khi tăng Power | Đường bù che nguồn/encoding sai khiến cặp so lệch và khó tái hiện ở nơi khác | Gỡ bù trên bản kiểm, audit nguồn–asset–sample rồi mới xét ánh sáng; giữ ảnh trước/sau có nhãn |
| Mask composite nhìn sai màu | Đánh giá ba trường dữ liệu như ảnh màu dẫn tới chỉnh saturation và làm hỏng giá trị kênh | Xem riêng R/G/B cùng bảng nghĩa, đối chiếu byte trước import; composite không là tiêu chí màu sản phẩm |
| Tắt sRGB rồi Material lỗi | Node cũ còn sampler không phù hợp nên chưa có shader hợp lệ để nghiệm thu hình | Giữ error, sửa đúng sampler của graph và compile lại trước quan sát; không gọi checker là proof FAIL |
| _512 vẫn báo Imported 2048 | Nhầm nguồn với cap khiến người dựng resample PNG, phá điều kiện chỉ đổi một setting | Giữ nguồn R01, đọc MaxInGame/Format có ngữ cảnh và cap sau Save; suffix không thay readback |
| Đứng gần sắc, đi xa rung | NoMipMaps/sharpen hoặc điều kiện nhìn khác có thể che thiếu lọc, làm ảnh tĩnh gây kết luận quá rộng | Phục hồi baseline mip, so cùng môi trường và dùng protocol chuyển động riêng; chưa chạy giữ NOT TESTED |
| Sọc nhỏ biến mất | Mẫu chiếu quá nhỏ hoặc cap/filter làm mất chi tiết; đổ ngay cho codec có thể sửa sai lớp | Tính cận chiếu, so cùng mip/ngữ cảnh và yêu cầu thực, giữ sai khác; không ép mọi sọc tồn tại ở C3 |
| D0 xanh nên báo cả mask đúng | Một điểm bị dùng thay toàn ảnh nên lỗi cạnh, kênh hoặc mip khác có thể bị bỏ qua | Thu đủ D0..D3 và ca âm theo phạm vi đã chốt; cần kết luận rộng hơn thì thêm phép kiểm có tên riêng |
| PNG nhỏ nên báo VRAM nhỏ | Nén file nguồn bị nhầm tài nguyên GPU khiến quyết định ngân sách thiếu số cư trú đúng phạm vi | Tách source, build format, package, pool và resident metrics target; chưa đo không điền bằng byte tính tay |
| Tăng pool thì “tối ưu xong” | Đổi ngân sách global che cạnh tranh tài nguyên và làm phép so cap không còn cùng điều kiện | Phục hồi protocol, ghi override diagnostic riêng và đo có phạm vi; không dùng hết cảnh báo làm bằng chứng asset đã rẻ |
| Reimport xong dùng ảnh cũ | Bằng chứng thuộc revision trước làm lỗi nguồn/settings mới bị bỏ qua | Readback nguồn/settings/parent/slot rồi thu proof và ảnh mới cùng revision; lưu ảnh cũ dưới nhãn lịch sử |
| Chỉ một ứng viên đổi exposure | Phép so có thêm biến nên ảnh đẹp không giải thích được tác dụng cap | Khóa môi trường cho cả bộ hoặc tạo revision mới của toàn bộ phép so; không ghép hai protocol vào một bảng xếp hạng |

Mỗi hàng là một hướng khoanh vùng, không phải kết luận nguyên nhân đã đo. Khi gặp sai khác, giữ dữ kiện đầu và thay một biến có lý do. Không đổi đồng thời source, preset, cap và ánh sáng rồi quy công cho một nút vừa bấm.

## 13. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng, không cộng dồn ca âm. Nộp bảng dữ kiện → quyết định → bằng chứng cần có trước khi mở lời giải.

1. Một RGB nguồn có B=128, được dùng làm dữ liệu tuyến tính. Người dựng bật sRGB để thumbnail đẹp hơn. Hãy nêu giá trị dự định, hướng sai khác và cách kiểm mà không sửa source.
2. A có Imported 2048×1024, cap 1024; B có Imported 1024×512, cap 0. Hai ảnh trong cảnh gần giống nhau. Có thể coi A/B là cặp thử chỉ đổi cap không? Lập tối thiểu ba mục cần kiểm.
3. D0..D3 của baseline xanh, WrongGamma đỏ; Color512 đạt C2/C3 nhưng mất tiêu chí sọc rộng ở C1. Người dựng muốn tăng tolerance của proof để chọn 512. Hãy đánh giá lập luận và đề xuất ứng viên có điều kiện.
4. Một báo cáo ghi “PNG 180 KB, texture 8 MiB theo công thức, pool tăng 6 MiB, nên biển dùng 6 MiB VRAM”. Phân loại bốn số và viết lại kết luận không vượt bằng chứng.
5. R02 được reimport rồi restore R01. Có source đúng và ảnh PASS trước R02, nhưng chưa có readback sau phục hồi. Lập bảng tối đa sáu bước gồm bằng chứng phải thu, quyết định khi đạt và nhãn giữ lại khi thiếu. Bảng phải tách setting, nghĩa dữ liệu, hình trong cảnh và phạm vi target; không dùng ảnh cũ để điền Observed mới.

<details>
<summary>Đáp án tham khảo cho bài thực hành</summary>

**Bài 1.** Dữ liệu dự định 128/255≈0,50196. Nếu bị sRGB decode theo ví dụ thì gần 0,21586, không còn cùng scalar. Giữ nguồn, tạo asset/Material âm riêng và đối chiếu proof đúng UV/mip/tolerance; kiểm source trước và sampler/parameter sau. Thumbnail không là tiêu chí số.

**Bài 2.** Không. Kích thước source đã khác và cap 0 không khai báo một giá trị cố định. Kiểm revision/pixel resample, Source Color Settings/sRGB, preset/mip/group và ngữ cảnh build. Hai ảnh gần giống chỉ là quan sát có điều kiện, chưa cô lập cap.

**Bài 3.** Tolerance của proof dữ liệu không chữa chi tiết không gian ảnh màu. Giữ threshold, xem 1024 có đạt toàn bộ yêu cầu tại C1/C2/C3 không; nếu đạt thì là ứng viên Editor nhỏ nhất đã có bằng chứng trong bộ ấy. Chưa có kiểm target thì chưa chọn cuối mọi nền tảng.

**Bài 4.** 180 KB là file nguồn; 8 MiB là mô hình giả định; 6 MiB là chênh chỉ số pool của scene, không tự gán cho asset. Chưa có số cư trú có phạm vi của biển. Kết luận hợp lệ là có ba loại dữ kiện khác nhau, VRAM riêng và frame cost còn NOT MEASURED.

**Bài 5.** Một bảng hợp lệ có thể là:

| Bước | Bằng chứng cần thu | Quyết định hoặc nhãn khi thiếu |
|---|---|---|
| 1 | Nguồn R01 đúng byte/kích thước/revision | Sai thì dừng phục hồi, không sửa Expected để khớp R02 |
| 2 | Source File và toàn bộ setting từng asset sau Save | Chưa đọc thì Settings chưa xác nhận; không suy từ suffix |
| 3 | Parent, parameter, slot và môi trường nhìn | Lệch thì sửa đúng lớp, chưa thu cặp so chất lượng |
| 4 | Compile và D0..D3/ca âm mới | Lỗi compile khác proof đỏ; thiếu thì nghĩa dữ liệu còn NOT RUN |
| 5 | Bộ ảnh cap/View cần dùng cùng revision | Thiếu row hoặc protocol khác thì chưa chọn cap theo bộ so |
| 6 | Hồ sơ kết luận, target đã kiểm và Unknowns | Chưa có target thì EDITOR_CANDIDATE_ONLY; chi phí chưa đo là NOT MEASURED |

Ảnh trước R02 giữ như lịch sử, không ký trạng thái sau phục hồi. Tách các hàng vì setting đúng không chứng minh graph đúng, proof xanh không chứng minh chi tiết ảnh đạt, và ảnh Editor không thay kiểm target. Ca chưa làm vẫn NOT RUN.
</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao hai file RGB8 cùng kích thước có thể cần sRGB khác nhau?
2. Compression Settings có xác nhận chính xác codec và số byte trên mọi nền tảng không?
3. Explicit mip 0 trong DataProof có được đưa sang Material sản phẩm để nghiệm thu độ sắc không?
4. Imported, Displayed và mức chi tiết trong cảnh khác nhau ở đâu?
5. Một proof xanh cho phép kết luận phạm vi nào?
6. Trước khi có project được chạy, bài này có thể bàn giao điều gì?

<details>
<summary>Tự đối chiếu và giải thích</summary>

1. Vì ý nghĩa nguồn khác: màu được mã hóa và scalar tuyến tính cần cách diễn giải khác. Đuôi file/số kênh chưa mô tả ngữ nghĩa.
2. Không. Đó là lựa chọn đầu vào; phải đọc format/ngữ cảnh build và đo đúng phạm vi cần quyết định.
3. Không. Nó cô lập phép kiểm dữ liệu tại điểm; đưa vào production sẽ đổi điều kiện lấy mẫu và streaming.
4. Imported nói về nguồn, Displayed gắn preview đang xem, còn cảnh phụ thuộc Material/góc nhìn/mip/ngân sách và pipeline trình bày.
5. Chỉ các UV, mip, threshold, source/asset/Material và môi trường của ca có bằng chứng. Chưa chứng minh mọi texel, mip hay thiết bị.
6. Có thể bàn giao đặc tả nguồn, graph, oracle tính tay và kế hoạch kiểm. Import/compile/runtime giữ NOT RUN, readability NOT TESTED và chi phí NOT MEASURED.
</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] Hai nguồn có revision, kích thước, số kênh và encoding rõ.
- [ ] R/G/B data được mô tả theo công dụng, không suy ORM.
- [ ] Source và asset cap không bị nhập làm một.
- [ ] Preset/sRGB/sampler được đọc lại sau Save.
- [ ] Không có gamma/brightness bù không khai báo.
- [ ] Bốn DataProof và hai loại ca âm có hồ sơ riêng.
- [ ] Chỉ Material proof dùng explicit mip 0.
- [ ] Ba cap dùng cùng Card/camera/output/protocol.
- [ ] Ảnh tĩnh không ký chất lượng chuyển động hay đọc hiểu.
- [ ] Reimport và restore có bằng chứng mới.
- [ ] Byte ước tính, package, pool và cư trú có tên riêng.
- [ ] Mọi phần chưa thực hiện còn đúng nhãn, không điền 0.
- [ ] Mỗi cổng bàn giao chỉ rõ bằng chứng nguồn–asset–Material–view cùng revision, không lấy một cổng PASS bù cổng thiếu.
- [ ] Quyết định cap phân biệt ứng viên Editor với cấu hình đã kiểm target, và giữ riêng số tính với số đo.

**Kết luận:** Cấu hình texture tốt bắt đầu từ nghĩa dữ liệu và kết thúc bằng bằng chứng đúng phạm vi. Giữ nguồn, setting, sample, ảnh và chi phí thành các lớp riêng giúp người nhận sửa đúng chỗ thay vì tích lũy những nút bù không giải thích được.

## 16. Tài liệu tham khảo

- [Texture Asset Editor, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-asset-editor-in-unreal-engine?application_version=5.6): nhãn preview, setting và ngữ cảnh đọc lại.
- [Working Color Space, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-color-space-in-unreal-engine?application_version=5.6): phân biệt input conversion với encoding tài nguyên.
- [Using Texture Masks, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-texture-masks-in-unreal-engine?application_version=5.6): kênh dữ liệu và sampler.
- [TextureCompressionSettings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/TextureCompressionSettings?application_version=5.6): tra enum, không cần chạy Python.
- [Texture Streaming Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-streaming-overview-for-unreal-engine?application_version=5.6): mức chi tiết và ngân sách.
- [Texture Streaming Metrics, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-streaming-metrics-in-unreal-engine?application_version=5.6): phạm vi các chỉ số pool/mip.
- [Material Parameter Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-parameter-expressions-in-unreal-engine?application_version=5.6): parameter và texture sample của graph.

Các link inline bổ sung Material Inputs, sampler enum, schema Texture, exposure và công thức sRGB. Đối chiếu đúng phiên bản engine, importer và target thật; không lấy giới hạn phần cứng đời cũ làm mặc định hiện tại.
