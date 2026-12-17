# Thiết kế UV, lightmap UV và mật độ texel theo mục đích sử dụng

> **Trọng tâm:** Một bảng thông tin có chữ mờ, một bục bị kéo vân và một vệt sáng ở đường nối có thể xuất hiện trên cùng một tài nguyên, nhưng không nhất thiết có chung nguyên nhân. Bài này dựng một bộ bục và bảng trong bảo tàng ảo, thiết kế riêng tọa độ cho vật liệu, tọa độ cho ánh sáng tính trước và kế hoạch phân bổ chi tiết theo khoảng nhìn.
>
> **Nguyên tắc cốt lõi:** Chọn cách đo từ mục đích của dữ liệu. UV quyết định vùng ảnh được gán lên bề mặt; độ phân giải và phép lấy mẫu quyết định dữ liệu khả dụng; ánh sáng, camera và cách sử dụng quyết định hình cuối. Không dùng một chỉ báo “màu xanh” để thay cả ba hợp đồng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt UV channel, UV island, seam, padding, mật độ texel và lightmap resolution bằng đúng đối tượng đang kiểm.
- Tính mật độ theo hai hướng của một mặt phẳng, kể cả texture chữ nhật, tiling vật liệu và scale instance.
- Chọn nơi cho phép chồng hoặc lặp UV, nơi cần duy nhất, đồng thời bảo vệ chiều của chữ và họa tiết có hướng.
- Dựng hai Static Mesh có texture UV và lightmap UV riêng, không nhầm số thứ tự channel với tên trong phần mềm nguồn.
- Kiểm source, import, material, instance, mip và đường ánh sáng bằng các cổng độc lập.
- So sánh một layout thủ công với layout tự sinh mà không giả định công cụ tự tìm mọi đường cắt cần thiết.
- Bàn giao bộ dữ kiện, layout, phiếu tính và kế hoạch nghiệm thu; giữ kết quả chưa thực hiện đúng trạng thái chưa xác nhận.

Bài thuộc chương **Nhập tài nguyên** của module Unreal Engine với Blueprint và C++. Artifact chính là **Editor-only**, không cần viết chương trình C++ hoặc dựng Blueprint gameplay để học đúng vấn đề. Không có project được tạo, DCC được chạy, mesh được nhập, lighting build hay phiên quan sát người đọc đi kèm tài liệu. Các bảng runtime/render mặc định **NOT RUN**, phần dễ đọc với người dùng **NOT TESTED**, chi phí **NOT MEASURED**. Các phép tính từ tọa độ là oracle thiết kế, không phải dữ liệu đo từ Unreal.

Tài liệu tham chiếu Editor UE 5.6. Phiên bản project của bạn chưa được biết; ghi engine, importer và công cụ UV đang dùng trước khi thao tác. Khi nhãn giao diện khác, xác nhận cùng ý nghĩa trường thay vì bật một tùy chọn có tên gần giống.

## 1. Tách câu hỏi trước khi mở UV Editor

Bảo tàng muốn dùng chung bục đá nhưng bảng tên phải giữ dấu tiếng Việt, chiều mũi tên và tỷ lệ chữ. Một chuẩn “mọi vật đều 1K” không diễn đạt được hai nhu cầu đó.

| Câu hỏi | Dữ kiện cần có | Không thể thay bằng |
|---|---|---|
| Vân có kéo, xoay hoặc lặp sai không? | Geometry, UV vật liệu, channel và tiling | Tên texture |
| Chi tiết có đủ ở cách dùng dự kiến không? | Mật độ danh nghĩa, mip, camera và display | Ảnh chụp sát asset |
| Bóng tính trước có seam hoặc rò không? | UV lightmap, index, resolution và build | Checker texture vuông |

Đây là cách chọn phép kiểm, không phải chẩn đoán sẵn. Bảng mờ có thể do ảnh nguồn, giới hạn import, UV, mip hoặc cách hiển thị. Thay một biến mỗi ca.

Trước khi unwrap, ghi mục đích, mặt quan trọng, khoảng nhìn, chữ/họa tiết có hướng, render path và scale được phép. Cho phép ngoại lệ mật độ theo mục đích, nhưng phải chỉ đúng mặt và điều kiện xem, không hợp thức hóa layout thiếu chỗ sau khi pack.

## 2. UV, chart và channel: gọi đúng lớp dữ liệu

### 2.1. Dữ liệu khác nhau trên cùng bề mặt

Ở seam, các góc tam giác tại cùng vị trí hình học có thể mang UV khác nhau. Do đó count UV corner/render vertex khác count điểm hình học chưa chứng minh geometry bị nhân bản.

Fixture có channel 0 cho material và channel 1 cho lightmap. Tên UV map trong DCC không bảo đảm thứ tự sau import. Nhận diện bằng hình layout thật trên asset.

[Using UV Channels With Static Meshes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-uv-channels-with-static-meshes-in-unreal-engine?application_version=5.6) mô tả việc xem channel trong Editor và chọn tọa độ cho material. Việc chọn channel để xem không tự đổi node material.

### 2.2. Island và quyền chia sẻ ảnh

Island/chart là vùng UV nối liên tục. Hai triangle của mặt chữ nhật trong lab phải liền qua đường chéo; đường chéo không được đổi tỷ lệ nội suy. Fixture cắt sáu mặt hộp thành sáu island để kiểm được từng cạnh, không phải chuẩn cho mọi mesh.

Hai mặt đá có thể stack nếu chủ đích dùng cùng hoa văn. Mọi dấu hoặc chữ trong vùng ảnh cũng lặp. Một mặt cần nhãn riêng không được stack chỉ vì checker vẫn vuông.

Lightmap của fixture cần vùng riêng cho từng mặt để chứa ánh sáng khác nhau. Không nhầm hai triangle chạm cạnh chung với overlap có diện tích; phép kiểm quan tâm phần trong bị dùng nhiều lần.

### 2.3. Padding phải có đơn vị

Gap 0,0625 UV tương ứng 8 texel ở 128, 4 ở 64 và 16 ở 256. “Chừa 8 pixel” thiếu nghĩa nếu không ghi ảnh/resolution nào.

Margin mỗi bên khác gap tổng giữa chart. Nếu tool nhận margin mỗi island, không suy ngay slider bằng khoảng cuối. Bài dùng khoảng **giữa biên hình học UV**, chưa gọi đó là gutter atlas runtime hoặc cam kết không seam. Với mesh phức tạp cần thêm công cụ distortion và overlap; bounding box island chỉ là phép kiểm bảo thủ.

## 3. Tính mật độ texel theo đường đo cụ thể

### 3.1. Hai hướng và điều kiện của phép tính

Mặt phẳng có chiều Ls,Lt mét; vùng UV dài ds,dt; ảnh Rs×Rt texel. Nếu hai hướng tương ứng thẳng hàng trục texture, không shear:

```text
Ds = Rs × abs(ds × Ts) / Ls
Dt = Rt × abs(dt × Tt) / Lt
Ts,Tt: tiling của material; mặc định 1
Đơn vị kết quả: texel/m
```

Không áp bounding box UV cho mọi island xiên hoặc cong. Khi ấy phải đo cạnh/tangent tương ứng hoặc dùng phân tích distortion. Ghi đầy đủ loại dữ liệu: NominalSourceDensity, EffectiveMipDensity hay ScreenObservation.

### 3.2. Ví dụ và giới hạn

Mặt đá 1×1 m, vùng UV 0,25×0,25 trên ảnh 1024² cho 256 texel/m theo hai hướng. Ô ảnh 64² phủ 25×25 cm. Bảng 1×0,5 m dùng toàn ảnh 1024×512 cho 1024 texel/m theo cả hai hướng; ảnh chữ nhật không tự làm méo.

Thay ảnh bảng thành 1024² mà vẫn phủ toàn UV cho mật độ 1024/2048 theo hai hướng. Cần kiểm nội dung ảnh, không chữa bằng Actor scale khi kích thước vật lý đã được chốt.

Scale đồng đều k làm mật độ giảm còn D/k. Scale không đều xét riêng từng hướng mặt. Tiling 2×2 tăng tần suất lặp nhưng không tạo chi tiết nguồn mới; trên bảng chữ nó lặp nội dung, không biến thành một nhãn nét hơn.

Nếu mip đang dùng là 512² thay nguồn 1024², mật độ theo ảnh được sample giảm nửa. Chưa biết mip thì ghi UNKNOWN, không sửa UV từ cảm giác mờ.

Với diện tích A và mật độ đẳng hướng D, nhu cầu texel diện tích xấp xỉ A×D² trước padding/packing. Tăng D hai lần làm số texel yêu cầu tăng bốn lần; không suy bộ nhớ runtime đúng bốn lần vì compression, mip và residency còn tham gia. Các phép tính không chứng nhận độ dễ đọc trên màn hình.

## 4. Sản phẩm mẫu: Museum UV Purpose Lab

### 4.1. Danh mục và phạm vi

Artifact gồm hai mesh nguồn, hai ảnh kiểm tự tạo, hai material kiểm, ba bản thử lightmap của cùng hình học và một level nhỏ. Không có asset tải từ người khác. Bạn giữ một bản nguồn sạch để các ca âm không trở thành baseline.

| Thành phần | Tên gợi ý | Vai trò |
|---|---|---|
| Bục | SM_UV_Pedestal_Manual | Hộp 100×50×100 cm, UV0 chồng có chủ ý, UV1 riêng |
| Bảng | SM_UV_Placard_Manual | Một mặt phẳng 100×50 cm, chữ duy nhất, hai channel |
| Bục Auto | SM_UV_Pedestal_Auto | Bản sao kiểm repack 0→1; không ghi đè Manual |
| Bục lỗi | SM_UV_Pedestal_Bad | Bản sao có một thay đổi UV1 để kiểm negative control |
| Ảnh vuông | T_UV_Square_1024 | Grid 16×16, mỗi ô 64² texel, có hướng |
| Ảnh bảng | T_UV_Placard_1024x512 | Grid 16×8 và chữ riêng của bài |
| Material | M_UV0_Check / M_UV1_Check | Chọn channel 0 hoặc 1 tường minh |
| Material sáng | M_UV_Neutral | Màu trung tính, không sample texture |
| Level | L_MuseumUVPurpose | Bàn thử texture và nhánh ánh sáng tính trước riêng |
| Hồ sơ | Phiếu MUP-R01 | Geometry, UV, image, import, map và evidence revision |

### 4.2. Hình học và danh tính mặt

Bục là hộp kín không bevel, không subdivision, không mặt ẩn trùng. Tọa độ local X=-50..50, Y=-25..25, Z=0..100 cm; origin tại (0,0,0), scale nguồn đã áp về 1. Sáu mặt có pháp tuyến -Y/+Y/-X/+X/+Z/-Z. Dùng các ID F/B/L/R/T/D để ghi layout; đây là ID thiết kế, không phải thứ tự triangle engine cam kết.

Triangulate mỗi mặt thành hai tam giác trong nguồn, giữ đường chéo và UV thống nhất giữa các export. Mỗi mặt là một island trong hai channel của fixture. Không thêm bevel trong R01 vì bevel sinh diện tích và island mới, làm sai mọi oracle count bên dưới.

Bảng là một mặt phẳng ở Y=0, X=-50..50, Z=0..50 cm, front normal -Y, gồm hai tam giác. Origin ở đáy giữa, không có mặt sau. Muốn nhìn mặt sau phải đổi hướng camera hoặc tạo geometry mới; bật Two Sided không tạo thêm bề mặt UV có ánh sáng độc lập.

R01 dùng LOD0 duy nhất, Nanite tắt cho phạm vi bài, scale component/Actor=(1,1,1). Collision không phải phần nghiệm thu UV; không cho Actor mô phỏng vật lý. Việc tắt các nhánh không liên quan chỉ để giảm biến, không có nghĩa chúng không dùng được cùng UV trong sản phẩm khác.

### 4.3. Mục đích và miền nhìn

Các mật độ dưới đây là yêu cầu tự chọn của fixture, không phải chuẩn chung của Epic.

Bục dùng hoa văn đá lặp, D0=256 texel/m trên ảnh 1024². Người dùng không cần đọc thông tin trên đá. Bảng dùng ảnh chữ duy nhất, D0=1024 texel/m theo cả hai hướng với ảnh 1024×512; vùng nội dung được thiết kế cho khoảng xem thử 150 cm.

Bản Manual có thể chuẩn bị UV1 để hỗ trợ baked lighting, nhưng quyết định có thực sự dùng nó thuộc đường render. Nếu project chỉ dùng dynamic lighting, ghi LightmapUse=NOT_REQUIRED_FOR_THIS_PATH thay vì tìm cách làm ảnh Lumen phụ thuộc vào UV1.

### 4.4. Các lựa chọn thiết kế cần bảo vệ

| Lựa chọn | Vì sao dùng trong lab | Đánh đổi / bằng chứng |
|---|---|---|
| Hai hình phẳng đơn giản | Tính được diện tích và hướng UV không cần xấp xỉ bề mặt cong | Không đại diện mọi mesh; thêm bevel cần revision mới |
| Chồng chỉ F/B và L/R ở UV0 bục | Minh họa chia sẻ hoa văn được phép | Mọi dấu ảnh cũng lặp; dùng ảnh có hướng để thấy điều đó |
| UV1 thủ công có sáu island | Có oracle tọa độ, diện tích và gap độc lập với packer | Chưa tối ưu tỷ lệ dùng ô; không dùng nó làm mẫu pack mọi asset |
| Bảng có ảnh chữ riêng | Cho thấy mật độ phải theo mục đích, không theo kích thước file chung | Tốn một tài nguyên riêng; chi phí chưa đo |
| Auto và Bad là asset tách | So được pipeline mà không mất baseline | Phải quản lý đường dẫn rõ, không trỏ cả ba Actor về một mesh |
| Editor-only và hồ sơ thủ công | Kiểm đúng dữ liệu mà không giả có API đọc UV Blueprint sẵn | Có giới hạn sai số và phạm vi duyệt, phải ghi rõ |
| Hai tầng ảnh/ánh sáng | Checker và bake không trả lời thay nhau | Cần hai lượt quan sát và khôi phục vật liệu đúng lúc |

### 4.5. Luồng đầu-cuối

```mermaid
flowchart TD
 A[Mục đích và khoảng nhìn] --> B[Chốt geometry revision]
 B --> C[Tính mật độ hai hướng]
 C --> D[Biên soạn UV0 theo vật liệu]
 D --> E[Biên soạn UV1 riêng]
 E --> F[Audit tọa độ và padding]
 F --> G{Nguồn hợp lệ?}
 G -->|Không| H[Sửa nguồn và giữ hồ sơ lỗi]
 H --> B
 G -->|Có| I[Export và import có manifest]
 I --> J[Nhận diện channel trong asset]
 J --> K[Kiểm material và instance]
 K --> L[Quan sát texture với camera chốt]
 L --> M{Có baked lighting?}
 M -->|Không| N[Ghi nhánh không áp dụng]
 M -->|Có| O[Kiểm setting rồi build riêng]
 O --> P[So layout và ảnh cùng revision]
 N --> Q[Bàn giao từng cổng bằng chứng]
 P --> Q
 Q --> R[Unknowns và quyết định sửa một biến]
```

Đầu vào đầy đủ là geometry, từng UV rectangle, ảnh nguồn và profile import. Đầu ra đầy đủ là asset có channel đúng, level có material/instance đúng, phiếu tính và tập ca có bằng chứng riêng. Hình render cuối chỉ là một phần của sản phẩm, không thay việc kiểm source.

Ngoại lệ quan trọng: nếu Lightmass không khả dụng hoặc static lighting bị tắt, cổng layout vẫn có thể làm, cổng bake vẫn NOT RUN. Không đổi renderer trên project chính chỉ để tạo ảnh cho bài; dùng project thử tách biệt khi người dựng quyết định thử nhánh đó.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–11 triển khai cùng một Museum UV Purpose Lab: nguồn có tọa độ → ảnh và material đúng channel → import có manifest → đối chứng Manual/Auto → quan sát mapping hoặc bake → ký từng cổng. Người nhận phải dựng được cả đường này từ nguồn sạch, không chỉ một ảnh checker. Đầu vào là MUP-R01 cùng các rectangle và profile đã chốt; đầu ra là bộ asset, level, phiếu mật độ, layout và hồ sơ U01–U20 còn truy nguyên tới đúng nguồn.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Geometry/face ID, hai layout, ảnh và hướng nội dung cùng revision | Sửa nguồn rồi audit lại; không lấy tên channel hoặc kích thước ảnh thay tọa độ |
| Nhập và nhận diện | Asset path, importer, layout LOD0 và setting sau Save/mở lại | Giữ mismatch theo lớp; không bù bằng Actor scale, material tiling hay đổi nhãn Manual |
| Mapping | Material/channel/ảnh/instance cùng phiếu Ds/Dt, camera và mip evidence | Giữ UNKNOWN hoặc sai khác thật; checker đúng không ký bake hay đọc hiểu |
| Đối chứng | Manual/Auto/Bad độc lập, source/destination/Min và output thực cùng ca | Dừng phép so thiếu dữ kiện; không đòi tọa độ Auto trùng oracle Manual |
| Ánh sáng có điều kiện | Render path, index/resolution hiệu lực, BuildId và ảnh đúng map/camera | Chưa build giữ NOT RUN; đường không dùng bake cần lý do NOT_APPLICABLE, không lấy ảnh Lumen bù |
| Kết luận và chuyển giao | LayoutResult/MappingResult/BakeResult/ReadabilityResult/CostResult riêng, Unknowns rõ | Bảo lưu FAIL hoặc phần chưa xác nhận; một cổng đạt không bù cổng còn thiếu |

Bảy lựa chọn ở mục 4.4 có dấu vết cụ thể: hình phẳng qua tọa độ/corner; stack qua allowlist; UV1 qua gap/diện tích; bảng chữ qua ảnh có hướng; bản thử riêng qua asset path; kiểm tay qua phạm vi duyệt; hai tầng quan sát qua material/render path. Nêu lý do chưa đủ: người nhận phải chỉ được dữ kiện nào sẽ bác bỏ từng giả định, chẳng hạn một chart UV1 dùng chung diện tích dù checker UV0 vẫn đẹp.

**Ngoại lệ cần bàn giao rõ:** Manual có UV1 đúng mọi rectangle, nhưng Actor vẫn giữ override 64 và ảnh nhận được không có BuildId. Giữ kết quả audit layout theo nguồn đã kiểm; ghi resolution hiệu lực thực nhận; chưa kết luận chất lượng bake của ca 128. Không tăng asset default để hợp thức hóa nhãn, không gắn BuildId nhớ lại từ ca khác. Khôi phục đúng điều kiện rồi tạo AttemptId mới nếu cần quan sát lại; hồ sơ cũ vẫn giữ sai khác.

## 5. Biên soạn UV0: đúng mật độ và đúng quyền chia sẻ

### 5.1. Quy ước ánh xạ cho sáu mặt bục

Trong bảng dưới, s/t là hai trục đo trên mặt, không phải local U/V của DCC. Hướng s quyết định chiều tăng U, hướng t quyết định chiều tăng V. Nếu công cụ có quy ước hiển thị ảnh V khác, giữ logic marker nguồn và kiểm ảnh cuối; không lật cả channel chỉ vì ảnh preview có gốc ở trên trái.

| Mặt | Hướng s | Hướng t | Kích thước s×t (m) | Khoảng U | Khoảng V |
|---|---|---|---|---|---|
| F, Y=-25 | +X | +Z | 1×1 | 0,0625..0,3125 | 0,0625..0,3125 |
| B, Y=25 | -X | +Z | 1×1 | 0,0625..0,3125 | 0,0625..0,3125 |
| L, X=-50 | -Y | +Z | 0,5×1 | 0,375..0,5 | 0,0625..0,3125 |
| R, X=50 | +Y | +Z | 0,5×1 | 0,375..0,5 | 0,0625..0,3125 |
| T, Z=100 | +X | +Y | 1×0,5 | 0,5625..0,8125 | 0,0625..0,1875 |
| D, Z=0 | +X | -Y | 1×0,5 | 0,5625..0,8125 | 0,25..0,375 |

Với mỗi mặt, chọn góc mà s,t cùng nhỏ nhất làm góc UV min/min. Gán góc kế theo s tới Umax/Vmin, góc kế theo t tới Umin/Vmax; góc còn lại là max/max. Hai tam giác chia sẻ cùng nội suy của hình chữ nhật. Không tự xoay island khi pack lại vì bảng đã quy định hướng.

Tất cả khoảng được nhập theo số thập phân hoặc phân số tương đương, không kéo ước lượng rồi dùng ảnh để đoán. Trong DCC, chọn đúng mặt và đúng channel trước mỗi lần sửa. Sau sáu mặt, bật hiển thị tất cả island để chắc không vô tình chỉnh chung tọa độ của mặt đang stack qua chế độ chọn đồng bộ.

Các cặp F/B và L/R có miền trùng chính xác ở UV0; T/D khác miền. Khi một công cụ báo overlap, đối chiếu với allowlist này. Một mặt khác đè vào F không nằm trong chính sách cho phép. Không bỏ qua mọi cảnh báo chỉ vì “bục dùng đá nên overlap được”.

### 5.2. Phiếu mật độ và diện tích

| Mặt | Số texel theo s×t từ ảnh 1024² | Ds/Dt | Số ô checker 64 px theo s×t |
|---|---|---|---|
| F hoặc B | 256×256 | 256/256 | 4×4 |
| L hoặc R | 128×256 | 256/256 | 2×4 |
| T hoặc D | 256×128 | 256/256 | 4×2 |

Mỗi ô hiện trên mọi mặt có cạnh vật lý 25 cm theo thiết kế. Cạnh khối được phép có seam; bên trong từng mặt, đường chéo không được làm ô chuyển tỷ lệ. Nếu một nửa mặt khác nửa còn lại, xem UV corner của hai triangle trước khi đổ lỗi mip.

Diện tích bề mặt hình hộp là 4 m². Nếu mọi mặt dùng vùng riêng ở cùng mật độ, tổng diện tích UV cần là 4×(256/1024)²=0,25. Layout có stack chỉ dùng vùng hợp là 0,15625 ô UV: F/B góp 0,0625, L/R góp 0,03125, T và D mỗi mặt 0,03125.

Hai số 0,25 và 0,15625 không mâu thuẫn. Số đầu đếm nhu cầu theo từng bề mặt; số sau đếm hợp của vùng ảnh được sử dụng. Nhầm hai loại diện tích sẽ khiến bạn nói “layout dư mật độ” hoặc “packer mất chart” sai căn cứ.

### 5.3. UV0 của bảng tên

Bảng chỉ có một mặt. Gán góc X=-50,Z=0 tới U=0,V=0; X=50,Z=0 tới 1,0; X=-50,Z=50 tới 0,1; góc còn lại 1,1. Hai tam giác liên tục, không mirrored. Vùng ảnh 1024×512 phủ toàn mặt 100×50 cm.

Ở ảnh nguồn, đặt một chữ **GỐM A** ở giữa cùng mũi tên hướng lên. Dấu chữ không phải họa tiết được phép phản chiếu. Nếu nhìn từ mặt trước -Y mà chữ ngược, lần theo orientation của face, ảnh và UV trước khi bật Two Sided hoặc xoay Actor.

Với grid 64 px, ảnh bảng có 16 ô ngang, 8 ô dọc. Trên bảng, mỗi ô rộng/cao 6,25 cm. Đây là oracle riêng của ảnh bảng; không đòi nó khớp kích thước ô 25 cm trên bục. Hai vật có cùng ô vật lý chỉ khi chính sách mật độ và kích thước ô nguồn cùng phù hợp.

Để trống một khung an toàn 32 texel quanh chữ trong nguồn; khung này bảo vệ bố cục nhãn, không phải lightmap padding. Ghi FontSource và cỡ chữ do người dựng chọn. Chưa có thử đọc thật thì chỉ xác nhận hình chữ không bị đảo hoặc kéo theo dữ liệu đã kiểm.

### 5.4. Kiểm distortion trước khi thêm chi tiết

Duyệt sáu mặt theo ID, đo cạnh tương ứng và so tỷ số; đừng chỉ xoay model thật nhanh. Với mặt phẳng của bài, tỷ lệ UV phải bằng tỷ lệ vật lý khi đã xét Rs/Rt. Một checker 4×4 trên mặt vuông nhưng bị xiên góc có thể vẫn sai nếu các góc bị kéo thành hình thang.

Cách kiểm cụ thể: chọn bốn corner của mặt, ghi U,V; tính hai cạnh, kiểm các corner đối tạo hình chữ nhật và đường chéo nội suy nhất quán. Với R01 không chấp nhận shear hoặc scale khác nhau giữa hai triangle. Nếu tool báo distortion theo một thang màu, lưu cả tên mode và thông số hiển thị.

Đối với mesh cong ngoài phạm vi bài, không áp “mọi checker phải vuông trên ảnh phối cảnh”. Phối cảnh đã làm biến đổi hình nhìn. Cần quan sát mặt thẳng góc hoặc xem công cụ distortion trên bề mặt; vẫn phải chấp nhận đánh đổi có kiểm soát giữa seam, diện tích và góc.

## 6. Biên soạn UV1 thủ công: oracle có thể kiểm bằng số

### 6.1. Dùng lưới thiết kế 128, không nhầm thành ảnh đã build

Ta quy đổi tọa độ UV thành q=128×UV để ghi số nguyên dễ kiểm. q là **đơn vị lưới thiết kế**, chưa phải tọa độ atlas runtime Unreal đã tạo. Đặt toàn bộ chart trong ô 0–1, không stack, không wrap.

| Mặt | qU min..max | qV min..max | UV U min..max | UV V min..max |
|---|---|---|---|---|
| F | 4..52 | 4..52 | 0,03125..0,40625 | 0,03125..0,40625 |
| B | 60..108 | 4..52 | 0,46875..0,84375 | 0,03125..0,40625 |
| L | 4..28 | 60..108 | 0,03125..0,21875 | 0,46875..0,84375 |
| R | 36..60 | 60..108 | 0,28125..0,46875 | 0,46875..0,84375 |
| T | 68..116 | 60..84 | 0,53125..0,90625 | 0,46875..0,65625 |
| D | 68..116 | 92..116 | 0,53125..0,90625 | 0,71875..0,90625 |

Hướng s,t giữ như UV0. Mặt vuông nhận vùng 48×48; mặt 0,5×1 nhận 24×48; mặt 1×0,5 nhận 48×24. Mật độ hình học tương đương 48 lưới/m trên tất cả mặt ở resolution 128, chưa phải một xác nhận chất lượng bóng.

Tổng diện tích chart là 9216/16384=56,25% ô UV, đếm sáu mặt riêng. Không có lý do nhân đôi diện tích chỉ vì mỗi mặt gồm hai triangle; hai triangle chia cùng một hình chữ nhật. Phần trống gồm cả gutter, bố cục và vùng chưa sử dụng.

Khoảng gần nhất giữa các chart là 8 đơn vị q theo một trục ở những cặp thẳng hàng; border nhỏ nhất tới ô là 4. Duyệt mọi cặp có phần chiếu giao nhau trước khi kết luận gap toàn bộ. Trong fixture hình chữ nhật, có thể kiểm bằng các khoảng min/max; với island bất quy tắc thì bounding box chỉ là phép kiểm bảo thủ.

### 6.2. Dịch gap qua resolution

| Resolution giả định R | Mật độ mặt vuông | Gap 8/128 UV | Border 4/128 UV |
|---|---|---|---|
| 64 | 24 texel/m | 4 texel | 2 texel |
| 128 | 48 texel/m | 8 texel | 4 texel |
| 256 | 96 texel/m | 16 texel | 8 texel |

Các số này là phép nhân R, không nói light build sẽ có đúng từng ấy texel sáng tối hữu ích. Chart edge, raster hóa, lọc, compression và nội dung ánh sáng ảnh hưởng kết quả. R01 chọn 128 làm nhánh bake baseline và 64/256 là hai ca riêng; không hạ resolution trong cùng ca rồi giữ nhãn 128.

### 6.3. UV1 của bảng tên

Bảng có một chart với qU=4..124 và qV=4..64, cùng hướng với UV0. Trong UV, nó rộng 120/128, cao 60/128; tỷ lệ 2:1 giữ nguyên. Ở 128, mật độ lý tưởng theo hai hướng đều 120 texel/m: 120 texel trên 1 m, 60 texel trên 0,5 m.

Bảng một mặt mỏng không phải mẫu tốt để kiểm mọi dạng rò sáng. Nhánh lightmap chính dùng bục kín; bảng phục vụ kiểm channel và sự khác biệt texture chữ với ánh sáng. Muốn kiểm thin-wall hoặc mặt sau là một bài thử mới có geometry và điều kiện riêng.

### 6.4. Phiếu audit nguồn bắt buộc

Duyệt từng face và lưu: FaceId, diện tích vật lý, channel, bốn corner UV, hướng s/t, có stack với ai, phạm vi 0–1, diện tích UV, gap gần nhất và ghi chú. Tối thiểu R01 có sáu hàng bục ở mỗi channel và một hàng bảng ở mỗi channel.

Nếu một corner sai hoặc mặt mất UV, dừng export của baseline. Lưu lỗi trước sửa; chỉnh đúng channel nguồn; kiểm lại cả mặt vừa sửa và mọi mặt bị công cụ pack chọn chung. Không pack tự động sau bước audit rồi quên rằng tọa độ đã thay.

## 7. Ảnh kiểm và material: đừng dùng công cụ sai câu hỏi

### 7.1. Tạo ảnh nguồn có thể giải thích

Trong trình chỉnh ảnh bất kỳ, tạo T_UV_Square_1024 nguồn 1024×1024, không resample sau khi vẽ. Chia 16×16 ô 64 px bằng hai màu xám tương phản vừa; thêm số cột 0–15, số hàng 0–15 và ký hiệu hướng U+/V+ ở các vùng mẫu. Đây là ảnh kiểm của bài, không cần tải checker của bên khác.

Tạo ảnh bảng 1024×512 với 16×8 ô, chữ GỐM A và mũi tên hướng lên nằm trong khung an toàn. Lưu nguồn có layer và ảnh export. Ghi rõ cặp tọa độ ảnh nào tương ứng gốc UV bằng lần import kiểm; khác biệt gốc trên/dưới giữa công cụ không được giải quyết bằng trí nhớ.

### 7.2. Material kiểm texture channel

Tạo M_UV0_Check, Surface/Opaque, Shading Model Unlit để quan sát mapping mà không trộn ánh sáng. Dùng TextureCoordinate đặt Coordinate Index=0, UTiling=VTiling=1; nối tới UVs của TextureSampleParameter2D tên AuditImage. Nối RGB ảnh tới Emissive Color; không thêm Pan, Rotate, WorldAligned hoặc scale UV khác.

Tạo hai Material Instance, một gán ảnh vuông cho bục, một gán ảnh chữ nhật cho bảng. Ghi đúng asset path của AuditImage trong manifest. Trên mỗi Static Mesh Actor, chỉ một material slot; không dùng override ẩn khác với ảnh chụp asset. Nếu phải override để kiểm, đánh dấu rõ InstanceMaterialOverride.

M_UV1_Check là bản sao riêng, chỉ đổi Coordinate Index=1 và dùng ảnh vuông. Nó hiển thị cách UV1 sample một ảnh màu, **không phải lightmap đã tính**. Tên material và caption ảnh phải chứa UV1_MAPPING_ONLY để người nhận không hiểu hình checker thành kết quả Lightmass.

Epic mô tả Coordinate Index và tiling của TextureCoordinate trong [Coordinates Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinates-material-expressions-in-unreal-engine?application_version=5.6). Ta chọn channel bằng trường cụ thể, không dùng một giả định rằng channel đang xem trong Static Mesh Editor sẽ tự đổi Material.

### 7.3. Material chỉ hiện UV bằng số

Để có negative control không phụ thuộc ảnh, tạo M_UV0_Gradient. TextureCoordinate Index 0 → ComponentMask R và G; nối lần lượt vào R/G của AppendVector rồi thêm B=0 thành vector 3; đưa Emissive. Không Frac hoặc Saturate trong graph kiểm này nếu bạn cần thấy dấu ngoài miền; màu hiển thị vẫn có giới hạn nên tọa độ số phải xem ở UV tool.

Tạo bản Index 1 để thấy hai layout khác nhau. Bản gradient xác nhận material đang đọc dữ liệu nào; nó không đếm overlap hoặc chứng minh mọi chart hợp lệ. F/B stack cho màu giống nhau là đúng theo chính sách UV0, nhưng UV1 cần khác miền.

Với material neutral của nhánh bake, Surface/Opaque/Default Lit, Base Color=(0,5;0,5;0,5), Metallic=0, Roughness=0,8, không texture, không Normal map, Emissive=0. Không để material Unlit ở ca ánh sáng rồi thắc mắc vì sao lightmap đổi không làm ảnh khác.

### 7.4. Mip không phải lỗi bố trí UV

Giữ ảnh nguồn, imported dimensions, allowed/maximum size, LOD/group và trạng thái đang quan sát trong một phiếu. Chọn cùng camera, viewport và mức chất lượng trước khi so. Nếu dữ liệu resident không xác nhận được, ghi MipEvidence=UNKNOWN; không suy từ cảm giác mờ.

[Texture Streaming Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-streaming-overview-for-unreal-engine?application_version=5.6) giải thích vai trò mip và việc chọn độ phân giải khả dụng. Trong lab, nó là ranh giới kết luận: số texel từ ảnh nguồn chưa chứng nhận mức dữ liệu thực tế đang sample.

## 8. Nhập tài nguyên và đối chiếu đúng channel

Lưu source R01, export từng mesh theo profile đã kiểm trong công cụ của bạn. Manifest ghi DCC/exporter, đơn vị, trục, transform và selection. Không nhận một preset là đúng phổ quát khi chưa thử cặp phiên bản.

Nhánh Manual tắt Generate Lightmap UVs để giữ UV1 nguồn. Nhập geometry/UV, gán material lab sau. Kiểm bounds bục 100×50×100 cm; bảng lý tưởng 100×0×50 cm. Nếu importer tạo độ dày số học rất nhỏ, ghi thực tế/dung sai, không gọi nó là solid. Giữ scale instance 1; sai nguồn sửa ở DCC/profile.

[FBX Static Mesh Pipeline, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine?application_version=5.6) hỗ trợ nhiều UV set. Nếu project dùng Interchange hoặc pipeline khác, ghi đường nhập thực, không giả tên tùy chọn hoàn toàn giống nhau.

Trong Static Mesh Editor, xem từng channel LOD0. Channel 0 bục có hai cặp stack; channel 1 có sáu vùng riêng của lưới 128. Chụp toàn layout kèm asset path. Đặt Lightmap Coordinate Index=1 và Lightmap Resolution=128 cho Manual; điều này không đổi TexCoord trong material.

Save, đóng/mở asset và kiểm lại. Với bản sửa bằng [UV Editor, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/uv-editor-in-unreal-engine?application_version=5.6), phân biệt preview/Apply/Save và nguồn authoritative; công cụ được tài liệu ghi Beta. Reimport từ DCC có thể thay sửa trong Unreal.

Kiểm chéo cần bảng thiết kế, dữ kiện source và layout asset sau import, không chỉ hai ảnh cùng file bị gán nhãn sai. Material UV1_MAPPING_ONLY hỗ trợ nhận diện channel, không đo chính xác gap. Mỗi reimport thay UV phải có revision; kết quả bake cũ không ký layout mới.

## 9. So layout Manual và Auto mà không ghi đè nguồn

Duplicate Manual thành Auto, kiểm Actor so trỏ đúng asset mới. Ở Auto LOD0 Build Settings: Generate Lightmap UVs=true, Source=0, Destination=1, Min Lightmap Resolution=64; Apply rồi Save. Setting chung dùng Lightmap Coordinate Index=1, resolution 128. Xem lại channel 0 được giữ và output channel 1 thực nhận.

[Generating Lightmap UVs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/generating-lightmap-uvs-in-unreal-engine?application_version=5.6) mô tả Source/Destination/Min và giới hạn repack không tự cắt cạnh chart. Thiếu seam nguồn không được chữa bằng tăng con số resolution.

Bảng rectangle Manual không còn là oracle tọa độ Auto. So uniqueness, miền, gap và ảnh build ở cùng geometry/material/resolution/cảnh. Không đòi Auto phủ đúng 56,25% hoặc nhận nó đã sửa overlap chỉ vì checkbox bật.

Nếu cần sửa seam, tạo source mới và ca mới. Một ảnh tốt hơn không chứng minh workflow phù hợp toàn dự án. Giữ cả effort biên soạn, tính ổn định reimport và giới hạn đã khảo sát.

Min Lightmap Resolution là tham số tạo/repack, khác resolution dùng cho bake. Ghi GenerationApplied, AssetSaved, LightingBuilt riêng. Đổi Min không tự build; instance override có thể vẫn giữ mức cũ. Thử resolution thấp hơn thiết kế là ca âm có nhãn, không tự khẳng định mọi cạnh chắc chắn rò sáng.

## 10. Dựng hai nhánh quan sát, không trộn hai loại kết quả

### 10.1. Nhánh texture: kiểm mapping trước ánh sáng

Tạo level thử không World Partition, chỉ chứa các asset của lab. Đặt bục tại (0,0,0), bảng tại (180,0,100), cả hai rotation 0 và scale 1; bảng nhìn được từ phía Y âm. Không cần hệ gameplay. Dùng camera Editor có vị trí ghi lại, không quay tự do trong lúc so cùng một ca.

Với bục, chụp từng mặt gần vuông góc ở cùng khoảng nhìn hợp lý, gán ảnh vuông qua M_UV0_Check. Mặt F có 4×4 ô, L có 2×4, T có 4×2 theo oracle. Vì phối cảnh và clipping có thể che một phần, không đếm ô từ góc xiên nếu mặt không hiện đầy đủ.

Với bảng, đặt camera trước mặt tại vị trí (180,-150,125), hướng tới tâm bảng(180,0,125), FOV60, viewport 1280×720 cho lượt chụp chuẩn. Đây là điều kiện thử, không phải chứng nhận đọc được từ 150 cm trên mọi màn hình. Ghi kích thước cửa sổ thực và scaling hệ điều hành nếu dùng ảnh quan sát trải nghiệm.

Kiểm chữ đúng chiều, grid không kéo theo hai hướng, toàn bộ khung an toàn còn đủ. Sau đó đổi camera xa 300 cm như ca riêng, không đổi ảnh hoặc UV. Nếu mờ hơn, ghi quan sát và mip/display evidence thay vì tự nói mật độ sai.

Ảnh chụp phải ghi CaseId, map, Actor và mesh path, channel material, texture path, source/image revision, camera/viewport. Screenshot không có danh tính tài nguyên chỉ hữu ích để gợi vấn đề, không đủ ký kết quả.

### 10.2. Nhánh bake: môi trường tách biệt có điều kiện đầu

Chỉ làm nhánh này trong project thử mà người dựng được phép thay rendering settings. Chọn đường ánh sáng tính trước, không dùng Lumen GI trong ca. Kiểm Allow Static Lighting đã bật theo phiên bản và restart nếu được yêu cầu; World Settings không bật Force No Precomputed Lighting. Ghi backend/build mode và mọi warning.

Theo [Lumen Global Illumination and Reflections, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine?application_version=5.6), khi bật Lumen, đóng góp static precomputed bị vô hiệu và lightmaps bị ẩn. Vì vậy ảnh Lumen không phải phép kiểm xem UV1 mới có sửa bake hay không.

Dùng một level cố định, thử **lần lượt** Manual/Auto/Bad bằng cùng một Static Mesh Actor tại origin. Floor là hộp 400×400×20 cm, tâm(0,0,-10), mặt trên Z 0, material neutral. Bục là geometry R01. Thêm một khối cản 20×20×160 cm, tâm(-40,-70,80), không animate. Nó tạo chi tiết bóng để quan sát, không cam kết một hình bóng số học chính xác.

Đặt một Point Light Static tại(-180,-180,220), màu trắng, units Lumens, intensity 4000, attenuation radius 500 làm cấu hình ban đầu. Không SkyLight, fog, emissive chiếu sáng hoặc đèn khác trong fixture. Chốt exposure ở một giá trị manual phù hợp và giữ nguyên tất cả ca; ghi giá trị thay vì để auto exposure tự thay ảnh lúc so.

Mọi mesh của ca là Static; dùng M_UV_Neutral. Floor/blocker có lightmap hợp lệ riêng và giữ nguyên revision/resolution giữa các ca. Nếu floor có lỗi ánh sáng thì dừng so bục: một đầu vào nền hỏng không được gọi là lỗi UV1 của bục.

Chốt camera tại(0,-300,140), nhìn về(0,0,60), FOV60, viewport 1280×720. Lưu camera preset hoặc bookmark cùng map; ghi rotation thực từ Editor. Không đặt thêm camera actor làm tham chiếu nếu sau đó chụp từ viewport khác.

### 10.3. Trình tự cho mỗi ca bake

1. Đóng ca trước và lưu hồ sơ; khôi phục đúng map/lighting revision.
2. Gán mesh của ca cho Actor đã định; kiểm không có Actor sao ẩn phía sau.
3. Đọc Lightmap Coordinate Index, default resolution và instance override. Ghi giá trị hiệu lực, không chỉ giá trị asset.
4. Chụp UV layout và setting trước build; nếu nguồn sai, ghi SOURCE_REJECTED.
5. Thực hiện lighting build bằng backend đã chốt. Nếu build lỗi hoặc chưa hoàn tất, ghi BUILD_FAILED/NOT RUN; không dùng ảnh preview làm baked output.
6. Lưu map và dữ liệu build theo workflow của project; mở lại nếu cần xác nhận trạng thái đã lưu.
7. Chụp cùng camera ở Lit và Lighting Only; giữ material neutral và exposure.
8. Ghi warning, seam, vùng bóng và điều chưa phân biệt được; không tăng resolution ngay trong cùng ca.

[Static Light Mobility, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-light-mobility-in-unreal-engine?application_version=5.6) mô tả resolution mặc định và override theo instance. Lab dùng thông tin đó để đọc đúng lớp hiệu lực; không lấy một thay đổi ở asset làm bằng chứng các Actor đã bỏ override.

Nếu Manual 128 và Manual 256 khác ảnh, chưa kết luận UV tốt hơn: layout giống nhau, số mẫu ánh sáng yêu cầu đã đổi. Nếu Auto 128 khác Manual 128, phải đọc cả layout output, không chỉ phần trăm coverage. Nếu Bad cũng “trông ổn” ở một góc, phép kiểm số học overlap vẫn thất bại.

### 10.4. Đọc công cụ đúng tên

Lightmap Density thể hiện phân bổ lightmap với mốc ideal/max của mode, không phải texel density của T_UV_Placard. Hai Actor cùng màu có thể khác texture material hoàn toàn. Lưu setting của mode khi chụp vì người khác có thể đã đổi mốc màu trong Editor.

Lighting Only giúp bỏ nội dung màu của material để quan sát ánh sáng; ảnh Unlit của texture dùng câu hỏi khác. [Viewport Modes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-modes-in-unreal-engine?application_version=5.6) giải thích vai trò các mode. Không gọi một mode “đúng nhất”; chọn nó từ giả thuyết đang kiểm.

Ảnh zoom lớn chỉ giúp phát hiện artifact; ảnh theo camera đích giúp đánh giá ảnh hưởng sử dụng. Giữ cả hai nếu vấn đề quan trọng. Nếu chỉ có một ảnh crop không biết mức phóng, không suy kích thước seam trên màn hình người chơi.

## 11. Hồ sơ có giới hạn, readback và quyết định thay đổi

Artifact dùng phiếu kiểm tay, không giả có Blueprint tự đọc mọi UV. Giới hạn 20 ca mục 12; một ca có thể nhiều ảnh nhưng mỗi cổng có kết luận riêng. Trường chưa biết không tự điền từ ca trước.

```text
CaseId / AttemptId / SourceRevision / MeshAssetPath / LOD
GeometryBoundsCm / ActorTransform / MaterialPath / ImagePath
UV0Identity / UV1Identity / LightmapCoordinateIndex
ImageSourceDimensions / MipEvidence / MaterialTiling
AssetResolution / InstanceOverride / EffectiveResolution
GeneratorSource / GeneratorDestination / MinResolution / ApplySaved
MapRevision / RenderPath / LightingBuildId / BuildStatus
CameraPose / FOV / Viewport / Exposure / ViewMode
Expected / Observed / EvidenceReferences / Unknowns
LayoutResult / MappingResult / BakeResult / ReadabilityResult / CostResult
```

N/A cần lý do; 0 không thay UNKNOWN. PASS là đã kiểm có bằng chứng, FAIL là trái hợp đồng, INCONCLUSIVE là dữ liệu chưa đủ phân biệt, NOT RUN là chưa làm. Chỉ dùng BakeResult=NOT_APPLICABLE khi render path đã xác nhận không dùng bake.

Trước ca, chốt candidate manifest và biến đổi duy nhất; sau thao tác đọc lại rồi mới ký kết quả. Apply/import lỗi giữ Rejected và reason. Sau reimport kiểm lại UV0 identity, index ánh sáng và material/Actor binding; “không báo lỗi” chưa chứng nhận dữ liệu được giữ.

Sửa đúng lớp: ảnh nhập thiếu độ phân giải thì sửa image/profile; checker kéo nhưng ảnh đúng thì kiểm scale/mapping; artifact sau bake thì kiểm UV1/index/resolution/build. Nếu phải đổi nhiều lớp, chia revision và hồi quy, không nói chỉ UV giải quyết mọi thứ. Phạm vi ký R01 là LOD0 và các ca có hồ sơ, không phải mọi platform/mip.

## 12. Ma trận nghiệm thu độc lập

Các ca bắt đầu từ MUP-R01 mới trừ hàng ghi chuỗi. Sau ca âm, phục hồi source/material/map đúng baseline. Mọi Observed hiện **NOT RUN**; các kết quả ở cột kỳ vọng là điều cần kiểm, không phải dự đoán chắc warning hoặc hình artifact sẽ xuất hiện.

| Mã | Setup / thao tác riêng | Cổng cần quan sát và giới hạn |
|---|---|---|
| U01 | Import Manual nguồn sạch, auto-generation tắt | Bounds và hai channel đúng identity; chưa ký ảnh texture |
| U02 | Xem UV0 sáu mặt bục | Stack đúng allowlist F/B,L/R; tỷ lệ/corner đúng bảng |
| U03 | Xem UV1 Manual | Sáu chart duy nhất, miền 0–1, gap/border theo oracle |
| U04 | Gán UV0 checker cho bục scale 1 | F4×4,L2×4,T4×2; hướng theo source, không chụp góc xiên để đo |
| U05 | Bảng1024×512, camera chuẩn | Grid16×8, chữ không mirrored/kéo; readability vẫn cần người đọc |
| U06 | Chỉ đổi bảng sang ảnh vuông 1024² với cùng nội dung bị rescale | Ghi mapping/thiết kế ảnh khác; không tự sửa Actor scale |
| U07 | Bục Actor scale đồng đều 2 | Mật độ danh nghĩa 128; asset UV không đổi |
| U08 | Bục Actor scale X=2, Z=1 | Hai hướng F thành 128/256; checker vật lý khác tỷ lệ |
| U09 | Chỉ đổi tiling bảng 2×2 | Nội dung bị lặp; không được gọi là một nhãn chất lượng cao hơn |
| U10 | M_UV1_Check trên Manual | Thấy cách sample channel 1; caption UV1_MAPPING_ONLY, không phải bake |
| U11 | Auto 0→1, Min 64, resolution 128 | Đọc lại output/source giữ nguyên; không đòi tọa độ Manual |
| U12 | Trên bản Bad, chuyển B UV1 trùng F | Layout overlap FAIL dù một ảnh render chưa lộ vấn đề |
| U13 | Manual đúng nhưng index ánh sáng 0 | Setting trái baseline; không dùng UV1 đẹp để bỏ qua sai index |
| U14 | Manual 128 trong đường bake đã xác nhận | Build/evidence/camera đầy đủ; xét seam riêng, không ký chi phí |
| U15 | Manual 64, giữ layout và điều kiện | Gap danh nghĩa 4tex; so ảnh thực, không ghép build 128 |
| U16 | Manual 256, giữ layout và điều kiện | Gap16tex; tăng raw area yêu cầu không chứng minh runtime budget |
| U17 | Auto 128 so Manual 128, cùng cảnh | Đối chiếu layout và ảnh; coverage không thay chất lượng |
| U18 | Chỉ đổi đường render sang Lumen ở bản thử riêng | Không dùng kết quả để ký lightmap bake; metadata path phải đổi |
| U19 | Reimport source R02 chỉ dịch UV0 của F | Nhận đúng revision, kiểm các trường giữ/đổi và hồi quy U01–U05 |
| U20 | Đưa material/camera/binding sai có chủ ý | Hồ sơ từ chối/giữ INCONCLUSIVE thay vì nhận nhầm ảnh ca khác |

U06 là ca kiểm ảnh chữ nhật, không cần deliberately xuất file chất lượng thấp. Chỉ tạo bản sao có tên rõ và không ghi đè ảnh nguồn. U12/U13 không được mang sang ca ánh sáng baseline. U18 không được làm trên project chính nếu người dựng không có quyền đổi cấu hình.

Với U19, source R02 đổi duy nhất UV0 F từ Umin0,0625 sang 0,125 và Umax0,3125 sang 0,375, giữ chiều rộng 0,25; V và các mặt khác giữ nguyên. F không còn stack đúng B theo R01 nhưng mật độ vẫn 256. Đây là ví dụ chứng minh identity layout đổi không đồng nghĩa density đổi.

Khi ký U19, dùng oracle R02 của ca, không gọi nó PASS theo bảng stack R01. Sau đó phục hồi R01 bằng source sạch và kiểm lại. Nếu importer chỉ giữ tên asset nhưng không nhận UV mới, report là reimport mismatch; không đổi Expectation thành ảnh đang thấy.

Một hồ sơ hoàn chỉnh cần cả ca dương lẫn ca âm. Nếu U12 không bị phát hiện ở bước layout, quy trình chưa chứng minh phát hiện overlap; tăng resolution của U14 không sửa được thiếu sót trong kiểm nguồn. Nếu U20 vẫn được nhận, lỗi danh tính evidence phải sửa trước khi tin các ca trước.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa / kiểm lại |
|---|---|---|
| Texture1K nên mọi vật cùng độ nét | Bỏ qua UV span/kích thước mặt khiến tiêu chuẩn chỉ nằm ở tên file, có thể phân bổ detail sai cho bảng chữ | Tính Ds/Dt từ cạnh tương ứng, ghi material tiling và scale thực; đối chiếu U04–U08 theo từng hướng |
| Checker vuông nên lightmap đạt | Dùng cổng vật liệu thay ánh sáng, có thể bỏ lọt stack UV1 | Xem riêng UV1/index/bake; giữ từng loại Result |
| Tăng tiling để làm chữ rõ | Ảnh nhãn bị coi như đá tile nên thông tin lặp/đảo nghĩa | Dùng một vùng chữ duy nhất, tăng source có kiểm nếu mục đích cần |
| Bục scale 2 vẫn ghi 256 tex/m | Phiếu chỉ đọc asset, bỏ instance nên quyết định detail sai | Đọc transform sau import và chia theo chiều vật lý mới |
| UV1 đẹp nhưng bóng sai | Index, override hoặc build cũ có thể không dùng layout đang xem, nên ảnh bị gán sai nguyên nhân | Đọc setting hiệu lực và map/build revision; khi đủ điều kiện mới build ca mới, không sửa UV từ ảnh chưa truy nguyên |
| Auto pack không cắt chỗ méo | Trông chờ packer tạo seam mới, nên chart nguồn vẫn không phù hợp | Sửa source seam trên bản mới rồi repack, không chỉ tăng resolution |
| Min 128 nghĩa là dùng lightmap 128 | Nhầm generation setting với resolution dùng, làm gap bị diễn giải sai | Ghi cả Min,default,override và effective resolution |
| Màu Density xanh nên texture chữ tốt | Đọc nhầm mode, có thể ký chữ mờ dù lightmap đủ | Dùng material UV0/ảnh/mip/camera riêng và thử đọc nếu cần |
| Seam ở mặt đá nhưng UV có vẻ đúng | Màu biên ảnh, mip/filter, normal hoặc hướng source có thể khác, khiến sửa seam UV không giải quyết sai khác | Khoanh vùng từng lớp bằng material kiểm và cùng camera/revision; giữ kết quả âm thay vì đổi UV, texture và ánh sáng cùng lúc |
| Xem mặt sau bảng và sửa UV vì chữ ngược | Nhầm mặt nhìn với orientation, gây hỏng mặt trước chuẩn | Xác nhận normal/camera, giữ mặt một phía của fixture |
| Reimport làm mất bản sửa trong Unreal | Hai nguồn authoritative tranh nhau, khiến revision không tái hiện | Chọn nguồn chính, ghi mọi chỉnh sửa và kiểm sau reimport |
| Một ảnh đẹp đại diện mọi nền tảng | Không có điều kiện display/mip/build nên kết luận vượt dữ liệu | Giới hạn phạm vi, giữ NOT TESTED/NOT MEASURED và kế hoạch đích |

Mỗi hàng là một giả thuyết khoanh vùng, không phải chẩn đoán đã đo. Bắt đầu bằng ca nhỏ nhất giữ nguồn và thay một biến; nếu thay đổi không giải thích sai khác thì lưu kết quả âm. Không xóa hàng FAIL chỉ vì ca sau đã có ảnh đẹp hơn.

## 14. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng, không cộng dồn thay đổi. Nộp phiếu tính hoặc bảng quyết định trước khi mở đáp án. Bài1–2 kiểm mật độ, bài 3 kiểm layout/index, bài 4 kiểm giới hạn phép so và bài 5 tổng hợp bàn giao.

### Bài 1 — Ảnh chữ nhật và hai hướng

Một bảng rộng 1,2 m, cao 0,6 m, dùng vùngUV U=0,1..0,9 và V=0,2..0,8 trên ảnh 1200×600, tiling 1. Tính Ds,Dt. Nếu mục đích yêu cầu hai hướng đều 800 tex/m, vùng hiện tại có phù hợp không? Đề xuất thay đổi một lớp để đạt mà không scale Actor.

### Bài 2 — Scale và mip

Một mặt đá 1×1 m dùng UV0,25×0,25 trên ảnh 1024². Actor scale đồng đều 1,5; tại lượt quan sát, có bằng chứng texture đang dùng mip 512². Tính mật độ danh nghĩa từ source và từ mip cho mặt đã scale. Vì sao không được chỉ báo “256”?

### Bài 3 — Padding không chữa sai channel

Một asset có UV1 sáu chart hợp lệ của mục 6, resolution 128; Actor override 64. Lightmap Coordinate Index đang 0, trong khi UV0 stack F/B. Người dựng tăng default asset lên 256 và báo đã sửa cả overlap lẫn gap. Phân loại những điều thay đổi thật, điều chưa biết và hai bước cần làm trước khi nhìn ảnh bake.

### Bài 4 — So sánh có dữ kiện thiếu

Bạn nhận: ảnhA ghi Manual 128 nhưng không có BuildId; ảnhB Auto 128 có BuildId nhưng khác exposure; ảnhC UV1 checker đẹp và đủ sáu chart. Hãy lập bảng ba kết luận được phép và ba kết luận phải hoãn. Chỉ rõ cần bổ sung gì để so Manual/Auto cùng câu hỏi.

### Bài 5 — Ngoại lệ của bảng tên

Đội mỹ thuật muốn đặt cùng bảng R01 ở scale 2 và nhìn gần gấp đôi để tiết kiệm biên soạn. Hãy viết kế hoạch bàn giao ngắn gồm: mục đích/điều kiện mới, phép tính mật độ, kiểm mapping/ảnh/mip, cách quan sát đọc chữ, nhánh ánh sáng và điều kiện chấp nhận hoặc hoãn. Nộp bảng ít nhất bốn hàng gồm câu hỏi, dữ kiện cần chốt, bằng chứng và điều kiện hoãn; giữ phần tính được riêng với phần cần quan sát. Không tự khẳng định người dùng sẽ đọc tốt hay kém.

<details>
<summary>Đáp án và gợi ý lập luận cho bài thực hành</summary>

**Bài1.** Ds=1200×0,8/1,2=800 tex/m; Dt=600×0,6/0,6=600 tex/m. Hướng ngang đạt yêu cầu, hướng dọc chưa đạt. Một thay đổi UV có thể giữ U và mở V span thành 0,8, chẳng hạn V=0,1..0,9: Dt=800. Phải kiểm bố cục ảnh của miền mới, không chỉ công thức. Thay ảnh cao 800 với cùng span 0,6 cũng cho 800 theo dọc nhưng là revision ảnh/import, cần giữ chiều nghĩa của nội dung. Không có cơ sở đổi scale world khi kích thước bảng đã là yêu cầu.

**Bài2.** Chiều thực thành 1,5 m. Source density=1024×0,25/1,5≈170,67 tex/m theo mỗi hướng; mip density=512×0,25/1,5≈85,33. “256” chỉ đúng với mặt 1 m, ảnh 1024 và scale 1. Kết quả mới chưa nói số pixel màn hình hoặc độ dễ đọc; cần camera/display và phép quan sát phù hợp. Không thayUV chỉ để báo số nguồn đẹp trong khi điều kiện sử dụng vẫn khác.

**Bài3.** Default asset 256 không bảo đảm Actor bỏ override 64; effective resolution cần đọc lại. Index 0 vẫn trỏ layout stack, nên tăng số mẫu không tạo quyền chứa ánh sáng riêng cho F/B. Trước bake: sửa/kiểm index 1, kiểm default+override để chốt resolution hiệu lực và map revision. Sau đó build đúng cấu hình, lưu BuildId và ảnh. Gap của UV1 ở 64 là 4 texel danh nghĩa, ở 256 là 16, nhưng chỉ có ý nghĩa nếu UV1 thực sự được dùng. Không được tuyên bố overlap đã sửa trong dữ liệu UV0.

**Bài4.** Được nói C hỗ trợ kiểm mapping channel 1 ở góc đã chụp; B có một BuildId tự khai cần đối chiếu; A chưa đủ truy nguyên bake. Hoãn kết luận Manual đẹp hơnAuto, hoãn kết luận chỉ UV gây sai khác và hoãn ký seam toàn bộ từ ảnhC. Cần cùng map/geometry/material/light/exposure/camera/display, xác nhận resolution/index hiệu lực, source/output layout và build tương ứng. Nếu không thể khôi phục metadata, chạy ca mới thay vì tự ghép thông tin nhớ lại vào ảnh cũ.

**Bài5.** Ghi kích thước bảng thành 2×1 m và khoảng nhìn mới 75 cm nếu “gần gấp đôi” hiểu là nửa khoảng 150 cm; xác nhận cách hiểu đó trong phiếu thay vì giữ từ mơ hồ. Với ảnh 1024×512 phủ cả bảng, hai hướng còn 512 tex/m. Giữ kiểm chữ đúng chiều và vùng ảnh, đọc mip/import/display, thử quan sát với người tự nguyện khi được phép; ảnh nguồn nét không thay bằng chứng đọc. Nhánh bake xét UV1/resolution và nhu cầu render riêng, không tăng texture chữ để sửa bóng. Chấp nhận phần kỹ thuật theo bằng chứng từng cổng; readability và chi phí chưa thử phải hoãn, dù phép tính mật độ đã hoàn thành. Một bảng quyết định phù hợp có bốn hàng: (1) kích thước/khoảng nhìn — xác nhận scale và cách hiểu “gần gấp đôi”, hoãn nếu còn mơ hồ; (2) mapping — phiếu 512 tex/m cùng ảnh/channel/mip và chiều chữ, hoãn kết luận ảnh thực khi chưa quan sát; (3) đọc chữ — protocol tự nguyện có display/camera và nhu cầu cụ thể, chưa thử ghi NOT TESTED; (4) ánh sáng — render path/index/resolution/build riêng, không dùng kết quả đọc hoặc mật độ thay bake. Chấp nhận oracle tính tay chỉ xác nhận phép tính với đầu vào đã nêu, không mở rộng thành quyết định phát hành asset.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao một UV channel dùng cho material có thể stack hợp lệ trong khi channel cho lightmap của cùng mesh không được stack theo fixture?
2. Mặt 100×50 cm dùng toàn ảnh 1024×512 có bị lệch mật độ hai hướng chỉ vì ảnh không vuông không?
3. Tăng default Lightmap Resolution của asset có tự bỏ instance override hoặc đổi Coordinate Index không?
4. Vì sao gap 8 trên lưới 128 chỉ còn 4 texel khi dùng resolution 64, và con số đó chưa bảo đảm không có seam?
5. Một packer repack không tạo seam mới có thể sửa mọi chart nguồn méo hoặc thiếu đường cắt không?
6. Lightmap Density có thay phép kiểm độ rõ của chữ trong texture không?
7. Khi nào một ảnh Lumen không có seam không đủ kiểm layout cho baked lighting?
8. Nếu chưa chạy Unreal, phần nào của bài có thể bàn giao và phần nào phải giữ chưa xác nhận?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. Material có thể chủ ý dùng cùng vùng ảnh cho hai mặt cùng họa tiết; lightmap cần chỗ riêng để biểu diễn ánh sáng khác nhau trên hai mặt. Quyền stack xuất phát từ ý nghĩa dữ liệu. Chồng ngoài allowlist vẫn sai ngay cả ở UV0.
2. Không.1024 texel/1 m và 512 texel/0,5 m đều 1024 tex/m. Phải xét tỷ lệ vùngUV với kích thước vật lý, không gắn nhãn ảnh chữ nhật là méo.
3. Không. Đây là các trường khác nhau. Kiểm asset và Actor thật rồi ghi effective resolution/index; không suy từ hộp thoại vừa sửa.
4. GapUV=8/128, nhân 64 thành 4. Lọc/raster hóa/compression, ánh sáng và layout thực vẫn có thể gây vấn đề; phải giữ nó là số học đầu vào, không là kết quả render.
5. Không. Nó sắp lại các chart được cấp; nguồn cần seam hoặc cấu trúc khác phải được chuẩn bị ở đúng lớp. Tăng Min Resolution không tự viết lại hợp đồng topology.
6. Không. Mode này dành cho phân bổ lightmap. Chữ còn phụ thuộc ảnh,UV vật liệu,mip,display,camera và người đọc; từng cổng cần dữ kiện riêng.
7. Khi project dùng dynamic Lumen nên lightmaps không đóng góp theo đường đang xem. Ảnh đó không kích hoạt phép thử bake; cần project/ca có precomputed lighting đã xác nhận.
8. Bàn giao đặc tả geometry,UV, phép tính, graph material dự kiến, ma trận và nguồn tham khảo. Import/build/render/runtime còn NOT RUN; readability NOT TESTED; chi phí NOT MEASURED. Không chép oracle thành Observed.

</details>

## 16. Checklist nghiệm thu / rà soát

- [ ] Đề bài và mục đích sử dụng phân biệt bục đá với bảng chữ.
- [ ] GeometryR01, kích thước, trục, pivot và số mặt/triangle đã được kiểm theo phạm vi LOD0.
- [ ] Phiếu ghi hai hướng mật độ với đơn vị, UV span, ảnh và tiling cụ thể.
- [ ] UV0 stack chỉ đúng allowlist; orientation của chữ và marker không bị phản chiếu ngoài ý định.
- [ ] UV1 Manual có đầy đủ vùng duy nhất trong 0–1, gap/border và diện tích theo oracle.
- [ ] Tọa độ thiết kế, source và asset sau import được phân biệt trong evidence.
- [ ] Generate Lightmap UVs tắt ở nhánh Manual; nhánhAuto có source/destination/Min và ApplySaved riêng.
- [ ] Lightmap Coordinate Index, default và instance override được đọc lại, không suy từ material.
- [ ] Material UV0/UV1_MAPPING_ONLY/Neutral đúng mục đích, không có binding ẩn.
- [ ] Ảnh nguồn/texture settings/mip evidence và camera/display cùng ca được lưu.
- [ ] Nhánh bake xác nhận renderer/static lighting/world setting/build revision trước so ảnh.
- [ ] Ca âm overlap/index/binding được phát hiện bằng đúng cổng, không chỉ chờ ảnh trông xấu.
- [ ] Reimport có revision và kiểm hồi quy; không dùng kết quả build cũ ký UV mới.
- [ ] Mọi ca thiếu dữ liệu giữ NOT RUN/INCONCLUSIVE, readability và cost không được tự ký.
- [ ] Bài tập độc lập và đáp án giải thích cùng dữ kiện, không cộng dồn ca.
- [ ] Unknowns, giới hạn audit và điều kiện sửa tiếp đã được bàn giao rõ.
- [ ] Mỗi cổng ở mục 4.6 có EvidenceReference cùng ca/revision hoặc trạng thái chưa xác nhận có lý do.
- [ ] Phiếu giữ default, override và effective resolution riêng; Manual/Auto không dùng chung BuildId khi dữ liệu đầu vào khác.

**Kết luận:** UV tốt là dữ liệu phục vụ đúng mục đích và có thể giải thích bằng hợp đồng sử dụng. Một layout đầy ô, một ảnh 1K hay một màu density đẹp đều chưa đủ. Giữ nguồn, cấu hình, kết quả và giới hạn xác nhận nối được với nhau sẽ giúp bạn sửa đúng lớp mà không phải tăng mọi con số.

## 17. Tài liệu tham khảo

- [Using UV Channels With Static Meshes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-uv-channels-with-static-meshes-in-unreal-engine?application_version=5.6): xem và nhận diện channel trên asset.
- [Understanding Lightmapping — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/understanding-lightmapping-in-unreal-engine?application_version=5.6): phân biệt layout vật liệu và ánh sáng tính trước.
- [Generating Lightmap UVs — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/generating-lightmap-uvs-in-unreal-engine?application_version=5.6): tra repack và Source/Destination/Min.
- [Coordinates Material Expressions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinates-material-expressions-in-unreal-engine?application_version=5.6): chọn channel và tiling của material kiểm.
- [UV Editor — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/uv-editor-in-unreal-engine?application_version=5.6): kiểm thao tác Apply/Save trên bản sao.
- [Static Light Mobility — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-light-mobility-in-unreal-engine?application_version=5.6): tra resolution mặc định và override.
- [Lumen Global Illumination and Reflections — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine?application_version=5.6): xác định ranh giới của nhánh bake.
- [Viewport Modes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-modes-in-unreal-engine?application_version=5.6): chọn mode theo câu hỏi đang kiểm.
- [Texture Streaming Overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-streaming-overview-for-unreal-engine?application_version=5.6): phân biệt ảnh nguồn và mip khả dụng.
- [FBX Static Mesh Pipeline — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine?application_version=5.6): đối chiếu đường nhập nhiều UV set.

Đã đối chiếu các trang ở UE 5.6 khi soạn. Ghi phiên bản và pipeline thực của project; nguồn tài liệu không thay kết quả chạy của asset.
