# Quản lý color space, HDR và đầu ra hình ảnh trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, bạn phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; viết hành vi bằng C# và `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Với phần hình ảnh, một scene có thể trông đúng trong Editor nhưng tối, bạc màu, cháy sáng hoặc khác đáng kể trên bản build vì **color space, HDR, exposure, tonemapping và đường xuất hình ảnh** chưa được quản lý nhất quán.

Bài thuộc chương **Render pipeline**, tập trung vào ba khái niệm dễ bị lẫn:

1. **Color space:** giá trị pixel là màu sRGB hay dữ liệu tuyến tính; phép chiếu sáng và pha trộn được tính trong không gian nào.
2. **HDR rendering:** có giữ được giá trị ánh sáng vượt dải 0–1 trong các render target trung gian không, và chuyển chúng thành hình nhìn được như thế nào.
3. **Đầu ra hình ảnh:** khung hình sau hậu xử lý được mã hóa/phân phối ra màn hình SDR, màn hình HDR, RenderTexture, ảnh chụp hoặc video ra sao.

Sau bài, bạn có thể thiết lập workflow màu, chọn tính năng HDR thích hợp với Built-in/URP/HDRP, nhận biết lỗi gamma/sRGB, tính ngân sách bộ nhớ framebuffer, viết C# chẩn đoán cấu hình và thiết kế kiểm thử trên thiết bị đích.

## 1. Đi theo một pixel từ texture đến màn hình

Trong quy trình lighting tuyến tính thông thường, đường đi khái quát là:

```text
Ảnh nguồn / Material
    │  Albedo màu sRGB; normal, roughness, mask là dữ liệu số
    ▼
Import + giải mã màu khi lấy mẫu texture
    │  RGB màu: sRGB → linear khi phù hợp
    ▼
Lighting / shader / blending trong không gian làm việc
    │  Có thể tạo giá trị sáng > 1 nếu giữ HDR
    ▼
HDR scene buffer / render target
    │  Exposure, bloom, color grading, tonemapping
    ▼
Đường output
    ├── SDR: ánh xạ về dải hiển thị, mã hóa màu đầu ra phù hợp
    ├── HDR display: ánh xạ theo dải sáng/gamut và khả năng màn hình
    └── RenderTexture / capture: phải xác định format và ý nghĩa giá trị
```

Sơ đồ thể hiện **dòng dữ liệu**, không hàm ý mọi pipeline thực hiện theo cùng một pass hoặc cùng thứ tự hậu xử lý. URP, HDRP và Built-in có thể tổ chức render passes, frame graph và post-processing khác nhau. Điều quan trọng là biết ở từng công đoạn, **giá trị đang là linear scene-referred, display-referred hay dữ liệu số**.

### Năm câu hỏi trước khi chỉnh hình

- Texture đang chứa **màu** hay **thông số vật liệu**?
- Project dùng **Gamma** hay **Linear**?
- Camera/pipeline đang dùng **LDR hay HDR intermediate**?
- Có **exposure và tonemapper** nào đang tác động?
- Khung hình được xem trên **SDR, HDR display hay file capture**?

Nếu chưa biết năm điều này, việc tăng `Light.intensity` hoặc giảm độ sáng texture có thể chỉ che giấu lỗi cấu hình.

## 2. Color space: Gamma và Linear không chỉ là độ sáng khác nhau

### Vì sao phải dùng linear khi tính lighting?

Phép cộng ánh sáng mô tả năng lượng trong miền **linear**. Một ảnh màu lưu dưới dạng sRGB dùng hàm truyền phi tuyến nhằm biểu diễn màu hiệu quả trên các hệ hiển thị tương thích. Giá trị sRGB **0,5** không tương đương năng lượng ánh sáng tuyến tính **0,5**.

Ví dụ, với thành phần RGB thông thường:

\[
C_{\mathrm{linear}}=
\begin{cases}
C_{\mathrm{sRGB}}/12.92,&C_{\mathrm{sRGB}}\le 0.04045\\
\left((C_{\mathrm{sRGB}}+0.055)/1.055\right)^{2.4},&
C_{\mathrm{sRGB}}>0.04045
\end{cases}
\]

Đặt `C_sRGB = 0.5` sẽ cho `C_linear ≈ 0.214`. Ngược lại, một giá trị linear `0.18` khi mã hóa sRGB có giá trị xấp xỉ `0.461`. Hai cách biểu diễn không mâu thuẫn; chúng mô tả **cùng mức màu/ánh sáng ở các miền khác nhau**.

### Gamma và Linear trong Unity

| Lựa chọn project | Ý nghĩa thực hành | Rủi ro cần nhận biết |
| --- | --- | --- |
| **Gamma** | Workflow cũ, nhiều phép xử lý màu dùng cách biểu diễn gamma-like tùy pipeline | Pha trộn và lighting có thể không cho kết quả vật lý nhất quán như linear |
| **Linear** | Workflow ưu tiên xử lý màu và chiếu sáng trong miền linear; sRGB color textures được giải mã khi phù hợp | Asset data texture hoặc shader tự xử lý màu sai có thể tạo khác biệt lớn |

Trong các phiên bản Unity hỗ trợ, kiểm tra **Project Settings > Player > Other Settings > Color Space** hoặc đường dẫn tương đương của phiên bản Editor. Đây là lựa chọn ở **cấp project**, không phải nút chỉnh riêng cho từng vật liệu.

**Không đổi Gamma sang Linear vào cuối dự án mà bỏ qua đánh giá hình ảnh.** Những shader tùy biến, texture sRGB, ánh sáng, màu UI, hậu xử lý và asset được cân bằng theo workflow cũ có thể thay đổi diện mạo; cần regression test theo scene và platform.

### Không dùng `pow(color, 2.2)` một cách tùy tiện

Dùng `pow(x,2.2)` có thể là phép gần đúng sRGB trong một số bối cảnh, **không phải hàm truyền sRGB chính xác** ở vùng tối. Quan trọng hơn, nếu GPU đã tự giải mã sRGB khi sample texture mà shader lại `pow` thêm lần nữa, bạn **chuyển gamma hai lần** và làm màu tối bất thường.

Chỉ chuyển đổi màu khi bạn chắc chắn dữ liệu đầu vào chưa được chuyển đổi, và xác định rõ shader đang viết vào render target có xử lý sRGB hay không.

## 3. Phân loại màu và dữ liệu trong texture trước khi render

Trong Texture Import Settings, thuộc tính **sRGB (Color Texture)** là một phần quan trọng của hợp đồng giữa asset và shader.

| Texture | Ý nghĩa kênh | Gợi ý xử lý | Khi sai thường thấy |
| --- | --- | --- | --- |
| Base Color / Albedo | Màu do artist tạo, thông thường mã hóa sRGB | **sRGB bật** khi ảnh màu sRGB và shader mong đợi workflow đó | Bạc màu hoặc quá tối |
| Sprite / UI artwork | Màu và alpha | Thường **sRGB bật** cho màu; kiểm tra blend UI | Viền, sắc độ lệch |
| Normal Map | Vector pháp tuyến mã hóa | Dùng **Normal map type**, không coi RGB là màu sRGB | Bề mặt lồi/lõm và ánh sáng sai |
| Metallic / Roughness / Smoothness | Hệ số vật liệu tuyến tính | **sRGB tắt** | Phản xạ, độ bóng bị biến dạng |
| AO / Height / Packed Mask | Dữ liệu số ở các kênh | **sRGB tắt** nếu toàn bộ kênh là data | Mask sai ngưỡng, vùng che khuất sai |
| Emission Color | Màu phát sáng, có thể nhân cường độ HDR ở material/shader | Theo quy ước dữ liệu màu của pipeline | Màu glow không đúng hoặc mất chi tiết |
| HDR environment / reflection data | Dữ liệu chiếu sáng có dải giá trị lớn | Format và encoding HDR/linear phù hợp | Clipping hoặc chất lượng phản xạ kém |

Ví dụ `roughness = 0.5` là **thông số tuyến tính**, không phải một “màu xám trông như 50%”. Nếu shader nhận sau giải mã sRGB sai, giá trị có thể thành `≈0.214` và bề mặt phản xạ khác hẳn thiết kế.

**Lưu ý kênh alpha:** với các định dạng GPU sRGB thông dụng, quá trình chuyển đổi sRGB áp cho **RGB**, không áp gamma cho alpha theo cùng cơ chế. Shader vẫn phải thống nhất alpha dùng để opacity, smoothness hay một mask khác; cũng cần thống nhất **straight alpha** và **premultiplied alpha** khi blending.

Đường đi chuẩn: tài nguyên nguồn → import type/sRGB → shader nhận đúng miền dữ liệu → tính chiếu sáng → output transform. Không sửa sRGB để chữa lỗi “material nhập nhầm texture vào slot”.

## 4. HDR rendering khác HDR display output

Chữ **HDR** xuất hiện ở hai nơi khác nhau:

| Thuật ngữ | Ý nghĩa | Có đòi màn hình HDR không? |
| --- | --- | --- |
| **HDR rendering / HDR buffer** | Render các giá trị ánh sáng có dải rộng, thường dùng định dạng floating-point và có thể giữ `RGB > 1` | **Không** |
| **HDR display output** | Đưa hình tới màn hình hỗ trợ dải sáng/gamut mở rộng theo pipeline, OS và khả năng display | **Có**, cùng với platform và đường xuất hỗ trợ |
| **Ảnh HDR nguồn** | EXR hoặc asset chứa dữ liệu ánh sáng/giá trị lớn hơn dải LDR | Không; có thể được tone map khi hiển thị trên SDR |
| **Hiệu ứng Bloom** | Trích vùng sáng và tạo quầng sáng trong hậu xử lý | Không; thường tận dụng giá trị HDR trước tone map |

Một game có thể **render HDR trong bộ đệm**, áp bloom và tone mapping, rồi **xuất hình SDR bình thường**. Bật HDR trong camera hoặc render pipeline **không tự làm màn hình xuất HDR10**, không tự khiến vùng trắng có độ sáng vật lý lớn hơn màn hình SDR.

Ngược lại, màn hình HDR và OS bật chế độ HDR **không bảo đảm** engine đang xuất đúng HDR nếu player/pipeline chưa hỗ trợ và cấu hình đường xuất đó.

### Ví dụ giá trị vượt 1

Một điểm emission trong scene linear có màu `(4, 1, 0.5)`. Sau giảm exposure 2 stops (giả sử scale đúng 0,25), giá trị trở thành:

\[
(4,\ 1,\ 0.5)\times 2^{-2}=(1,\ 0.25,\ 0.125)
\]

Đây mới là **giá trị trong một bước xử lý**, chưa phải màu pixel cuối trên màn hình. Tonemapper có thể tiếp tục biến đổi các giá trị; gamut mapping và output transform cũng ảnh hưởng kết quả. Không thể lấy `Color(4,1,0.5)` rồi kết luận vùng ảnh đạt “4 nits” hay “400 nits”: **nits là đơn vị độ sáng đầu ra thực tế**, cần quy ước hiệu chuẩn và đường xuất tương ứng.

## 5. Exposure, bloom và tonemapping làm việc cùng nhau

### Exposure: thay đổi mức phơi sáng

Exposure là một phép biến đổi quy mô mức sáng của cảnh, thường được biểu diễn theo **EV / stops**:

\[
L_{\mathrm{exposed}}=L_{\mathrm{scene}}\times 2^{EV}
\]

Theo quy ước minh họa này, `EV=+1` tăng gấp đôi và `EV=-1` giảm còn một nửa. **Tên property và dấu của exposure compensation trong từng pipeline có thể khác quy ước minh họa**, vì hệ thống còn dùng baseline, meter và exposure calculation. Khi cấu hình thực tế, kiểm tra tài liệu/preview của pipeline.

Có hai mô hình:

- **Fixed exposure:** mức phơi cố định, dễ so sánh các build/scene.
- **Automatic/adaptive exposure:** điều chỉnh theo phân bố độ sáng, có tốc độ thích nghi khi chuyển sáng–tối. Dùng khi gameplay cần nhưng dễ gây “bơm sáng” khi camera lia nhanh.

### Bloom: quầng sáng, không tự thay thế HDR

Bloom thường chọn vùng sáng theo ngưỡng rồi làm mờ, trộn lại để tạo cảm giác chói sáng. Nếu HDR buffer bị **clamp tại 1** quá sớm, nhiều nguồn sáng khác nhau có thể trở thành cùng giá trị trắng, làm mất tương phản giữa mức emission.

Khi thử bloom:

1. Dùng một vật phát sáng thật sự có emission theo shader/pipeline.
2. Xác nhận HDR intermediate nếu hiệu ứng đòi giữ mức sáng vượt 1.
3. Điều chỉnh threshold/intensity trong không gian và thứ tự hậu xử lý đúng.
4. So sánh bloom ở màn hình SDR và HDR output riêng biệt.
5. Kiểm tra highlight không che UI hoặc làm mất thông tin gameplay.

### Tonemapping: từ ánh sáng cảnh sang ảnh hiển thị

Tonemapper nén ánh sáng dải rộng vào vùng phù hợp với đầu ra và giữ tương phản có chủ đích. Các lựa chọn có thể gồm **Neutral**, **ACES-like** hoặc cách ánh xạ khác tùy render pipeline/phiên bản.

Một phép **clamp** thô:

\[
C_{\mathrm{out}}=\min(1,C_{\mathrm{HDR}})
\]

sẽ làm mọi giá trị lớn hơn 1 thành trắng, mất phân cấp highlight. Tonemapper có đường cong thích hợp giúp các vùng sáng khác nhau vẫn có tương phản và màu theo ý đồ nghệ thuật. Tuy nhiên tonemapping cũng làm thay đổi hue/saturation trong những vùng cực sáng tùy thuật toán; phải kiểm tra trên scene thực.

**Tránh tone map hai lần:** nếu renderer đã chạy tonemapper trước khi xuất SDR, shader/blit riêng không nên tiếp tục áp một tonemapper thứ hai lên hình đã display-referred.

## 6. Thiết lập khác nhau giữa Built-in, URP và HDRP

Không có một nút HDR duy nhất áp dụng giống hệt cho mọi render pipeline.

| Hạng mục | Built-in Render Pipeline | URP | HDRP |
| --- | --- | --- | --- |
| **Pipeline asset** | Cấu hình built-in; không dùng SRP asset như URP/HDRP | URP Pipeline Asset và Renderer | HDRP Pipeline Asset và cấu hình Frame Settings |
| **Bật HDR nội bộ** | Thường xét `Camera.allowHDR` và chất lượng/hardware | **HDR trong URP Asset**, Camera/Renderer/quality có thể ảnh hưởng | Render path HDR là phần nền tảng; kiểm tra asset/frame settings |
| **Hậu xử lý** | Tùy package/stack theo phiên bản | Volume, renderer/camera postprocessing | Volume và hệ hậu xử lý HDRP |
| **Exposure** | Theo hậu xử lý đang dùng | Theo các override/tính năng được hỗ trợ trong phiên bản URP | Hệ Exposure của HDRP với nhiều chế độ |
| **Tonemapping** | Theo stack/postprocess tương ứng | Volume override Tonemapping khi khả dụng | Tonemapping/Color Grading của HDRP |
| **HDR display output** | Phụ thuộc khả năng đường xuất của phiên bản và nền tảng | Phụ thuộc phiên bản URP, cấu hình và target | Phụ thuộc phiên bản HDRP, cấu hình và target |

Các tên UI/checkbox và mức hỗ trợ HDR display **thay đổi theo phiên bản Unity, SRP package, graphics API và hệ điều hành**. Không copy các thao tác từ một bản hướng dẫn URP sang HDRP mà giả định cùng đường menu.

### Quy trình kiểm tra render pipeline hiện hành

1. Kiểm tra **Project Settings > Graphics** để biết SRP asset mặc định.
2. Kiểm tra **Project Settings > Quality** vì từng quality level có thể override render pipeline asset.
3. Kiểm tra Camera đang thực sự render scene, loại **Base/Overlay** nếu dùng camera stacking, và postprocessing/camera HDR setting có liên quan.
4. Kiểm tra Volume nào đang active, volume layer mask, trọng số và ưu tiên.
5. Xác nhận asset pipeline đang được dùng **trên quality level của player build**, không chỉ trong Editor.

Trong URP, việc bật HDR ở asset/pipeline có thể chưa đủ nếu Camera không bật hậu xử lý hoặc không lấy Volume mong muốn. Trong HDRP, kiểm tra cả Exposure và Frame Settings. Trong Built-in, kiểm tra HDR camera và hệ postprocessing được cài thay vì tìm URP Renderer Feature.

### Khi nào không nên bật HDR ở mọi camera?

Mỗi camera phụ, minimap, reflection capture hoặc RenderTexture có thể có yêu cầu chất lượng khác nhau. HDR target có thể tăng áp lực bộ nhớ/băng thông; camera chỉ dùng để vẽ minimap LDR không nhất thiết cần format HDR. Nhưng cũng đừng tắt HDR của camera gameplay chỉ để giảm RAM khi hiệu ứng điện ảnh/lighting phụ thuộc vào dữ liệu sáng vượt 1.

## 7. RenderTexture và độ chính xác của intermediate buffer

Ngoài color space của project, **format render target** quyết định những giá trị nào có thể được lưu.

| Định dạng tham khảo | Dữ liệu mỗi pixel lý thuyết | Khả năng sử dụng | Cẩn trọng |
| --- | ---: | --- | --- |
| `ARGB32` / RGBA8 | 4 byte | LDR buffer, nhiều UI/preview/pass | Không giữ dải HDR floating-point lớn |
| `ARGBHalf` / RGBA16F | 8 byte | HDR intermediate thông dụng | Tốn băng thông/bộ nhớ hơn RGBA8 |
| `ARGBFloat` / RGBA32F | 16 byte | Precision cao cho một số phép tính | Chi phí lớn; không cần cho mọi camera |
| Packed HDR formats | Tùy format | Một số HDR pass tối ưu băng thông | Alpha, dải biểu diễn và hardware support khác nhau |

Unity hỗ trợ nhiều **GraphicsFormat**/`RenderTextureFormat` tùy hardware. Bảng là gợi ý khái niệm; pipeline có thể tự lựa chọn format nội bộ, sử dụng render graph, HDR packed format, MSAA resolve hoặc nhiều buffer khác nhau.

### Phép tính bộ nhớ: 1920×1080

Giả sử **một** color render target không mipmap, không xét depth, alignment hay bản sao:

\[
N=1920\times1080=2\,073\,600\text{ pixel}
\]

Với **RGBA8**:

\[
M_{\mathrm{RGBA8}}=N\times4
=8\,294\,400\text{ byte}
\approx 7.91\text{ MiB}
\]

Với **RGBA16F**:

\[
M_{\mathrm{RGBA16F}}=N\times8
=16\,588\,800\text{ byte}
\approx15.82\text{ MiB}
\]

Chênh lệch cho **một target** khoảng **7.91 MiB**, tức RGBA16F gấp đôi RGBA8. Với MSAA 4×, một color surface đa mẫu có thể có mức dữ liệu mẫu thô lớn hơn khoảng bốn lần trước những tối ưu phụ thuộc GPU; còn resolve target và depth/stencil cũng tiêu tốn bộ nhớ.

**Đừng nhân chênh lệch một target rồi gọi đó là “RAM toàn game”.** Render pipeline có thể có nhiều intermediate buffers, buffers tái sử dụng theo lifetime, postprocessing, dynamic resolution, backbuffer và texture streaming.

### Color vs data RenderTexture

Một render target LDR có thể cần **sRGB encoding/decoding** khi ghi và lấy mẫu theo pipeline. Một HDR floating-point target thường chứa giá trị **linear**; tự mã hóa gamma vào nó rồi để shader phía sau nghĩ đó là scene-linear sẽ tạo sai màu.

Khi dùng `Graphics.Blit`, custom fullscreen pass, Render Feature hay compute shader, phải xác định:

- Đầu vào là **scene-linear HDR** hay **display-referred SDR**?
- Output target có format và cơ chế chuyển màu nào?
- Tonemapper đã chạy trước hay sẽ chạy sau?
- Có cần giữ alpha và dải sáng lớn hơn 1?
- Ai giải phóng temporary RenderTexture sau pass?

Trong pipeline sử dụng Render Graph hoặc API hậu xử lý chuyên biệt, ưu tiên cơ chế được pipeline hỗ trợ thay vì tự giữ một RenderTexture vĩnh viễn cho mọi frame.

## 8. UI, alpha blending và hình ảnh sau tonemapping

UI có thể được render trong một giai đoạn khác với geometry 3D. Điều này quan trọng vì UI thường mong muốn màu **ổn định, dễ đọc**, trong khi scene 3D đang chịu exposure/bloom/tonemap.

### UI có nên bị ảnh hưởng bởi exposure?

Tùy mục đích:

- **HUD cố định:** máu, điểm số, bản đồ, chữ thường nên giữ độ đọc, không bị “tối theo phòng tối” ngoài ý đồ.
- **UI nằm trong thế giới:** màn hình máy tính trong scene, bảng hiệu phát sáng có thể cần hòa vào HDR lighting/exposure.
- **Menu cinematic:** có thể cố ý chịu color grading để thống nhất phong cách.

Cấu hình **Screen Space Overlay**, **Screen Space Camera** hay **World Space Canvas** và thứ tự camera/postprocess có thể dẫn đến kết quả khác. Không mặc định mọi Canvas được áp cùng tonemapper.

### Straight và premultiplied alpha

Với **straight alpha**, phép hòa trộn màu giản lược trên miền làm việc tương thích:

\[
C_{\mathrm{out}}=\alpha C_{\mathrm{src}}+(1-\alpha)C_{\mathrm{dst}}
\]

Với **premultiplied alpha**, RGB nguồn đã được nhân alpha trước, nên cách đặt blend factors khác. Dùng sai shader/material sẽ tạo viền sáng hoặc tối quanh icon trong suốt.

Ngoài ra, **trộn màu trong miền gamma** và **trộn màu trong miền linear** cho kết quả khác. Nếu UI trông khác khi đổi project sang Linear, kiểm tra loại texture, UI material/shader, cách alpha được xử lý và vị trí UI đi vào pipeline, không chỉ chỉnh màu bằng mắt.

### Text, gradients và các vùng tối

Các gradient mịn hoặc vùng tối dễ lộ banding nếu output precision thấp, color grading mạnh hoặc thiếu dithering. Dithering có thể giảm khả năng nhìn thấy banding ở output 8-bit SDR, nhưng không khôi phục chi tiết highlight đã bị clip trước đó. Không dùng texture compression quá mạnh cho các dải chuyển màu quan trọng mà không kiểm tra trên màn hình cuối.

## 9. SDR, HDR display, screenshot và video không cùng một đường xuất

### SDR output

Với màn hình SDR thông thường, scene HDR được ánh xạ xuống khoảng hiển thị thích hợp thông qua exposure/tonemap/output transform. Khi ra màn hình, hệ thống có thể áp mã hóa sRGB/transfer phù hợp; việc này thường được pipeline/graphics API xử lý theo cấu hình.

Không tự `Mathf.LinearToGammaSpace` mỗi giá trị rồi viết trực tiếp vào mọi output texture. Nếu đường ghi render target đã thực hiện chuyển đổi, xử lý tay có thể gây **double encoding**.

### HDR display output

Muốn hiển thị HDR thật sự cần kiểm tra ít nhất:

1. **Unity version và render pipeline** hỗ trợ đường HDR output trên nền tảng dự định.
2. **Graphics API, OS và màn hình** hỗ trợ chế độ HDR tương ứng và được bật đúng.
3. **Player/display settings** và đường render output được cấu hình theo yêu cầu của phiên bản.
4. **Tonemapping/output transform**, gamut và mức sáng tham chiếu phù hợp với hiển thị HDR; không dùng đường SDR clipping như một giải pháp HDR.
5. **Fallback SDR:** khi người dùng tắt HDR ở hệ điều hành hoặc kết nối màn hình SDR, game vẫn dễ đọc và không cháy/tối bất thường.

Các không gian màu/gamut như sRGB/Rec.709, Display P3, Rec.2020 và transfer function như PQ (ST 2084) liên quan đến quy trình phân phối màu khác nhau. Không mặc định renderer tự xuất PQ/Rec.2020 chỉ vì project dùng Linear hoặc material có emission cao. Unity có thể hỗ trợ một số HDR output path với tên setting và phạm vi nền tảng khác nhau; kiểm tra điều kiện **trên bản build cụ thể**.

### Ảnh chụp và video capture

`ScreenCapture.CaptureScreenshot` thường được dùng để lưu ảnh chụp kiểu PNG của khung hình hiển thị, nhưng **không được coi đó là bản dump scene-linear HDR**. Đầu ra có thể đã qua tonemapping/output conversion hoặc giới hạn theo đường capture.

Nếu yêu cầu **HDR reference** để đánh giá dữ liệu sáng trước tonemapping, cần một quy trình riêng: capture từ render target HDR đúng thời điểm, đọc dữ liệu phù hợp (có thể dùng `AsyncGPUReadback`), lưu định dạng giữ dải động như **EXR**, và xác định rõ color encoding của file. Không lưu `RGBA16F` HDR bằng cách ép các kênh vào PNG 8-bit rồi kỳ vọng có thể phục hồi highlight.

Mục tiêu đo phải tách rõ:

- **Screenshot SDR:** kiểm tra UX cuối trên màn hình phổ thông.
- **Capture HDR scene-linear:** kiểm tra dữ liệu lighting trước output transform.
- **Ảnh chụp màn hình HDR từ OS/capture thiết bị:** kiểm tra đường HDR output thực, có thể liên quan metadata và định dạng capture riêng.

## 10. Một scene thực hành để so sánh có kiểm soát

Tạo scene `ColorAndHDRLab` với các thành phần:

```text
ColorAndHDRLab
├── Floor                    [Mesh + Material neutral gray]
├── ColorCards               [Các mặt phẳng màu sRGB]
├── MaskTestSphere           [Material dùng roughness/metallic mask]
├── EmissiveSign             [Material có emission > 1 khi pipeline hỗ trợ]
├── DarkCorner               [Vùng tối / shadow]
├── Main Camera
├── Directional Light
├── Volume / PostProcessing  [Tùy pipeline]
└── UI Canvas
    ├── BrightIcon
    ├── TransparentIcon
    └── ContrastText
```

Các vật liệu được dựng để trả lời từng câu hỏi riêng:

- **ColorCards:** kiểm tra màu trung tính và màu bão hòa có đúng workflow sRGB/linear không.
- **MaskTestSphere:** kiểm tra roughness, metallic và normal không bị xử lý như color texture.
- **EmissiveSign:** kiểm tra HDR intermediate, exposure, bloom và highlight roll-off.
- **DarkCorner:** kiểm tra shadow, banding, auto exposure và readability.
- **UI:** kiểm tra alpha, độ sáng chữ và màu HUD so với 3D scene.

### Quy trình đánh giá theo từng biến

1. **Cố định một baseline:** cùng scene, cùng texture import settings, resolution, camera FOV, lights, quality level và render pipeline.
2. Đo **Linear Color Space** nếu target/platform hỗ trợ và đó là workflow của dự án; ghi rõ nếu project đang dùng Gamma.
3. Kiểm tra texture màu `sRGB on` và packed mask `sRGB off`; không thay nhiều biến cùng lúc.
4. Bật/tắt **HDR intermediate** theo cấu hình pipeline và thiết bị để quan sát ảnh hưởng lên vùng emissive.
5. Đặt **fixed exposure** khi so sánh trước/sau; tắt auto exposure để ảnh không bị thích nghi theo hướng camera.
6. Bật một **tonemapper** có chủ đích và điều chỉnh bloom. Chụp cùng góc camera; không kết luận chỉ từ thumbnail.
7. Thử **UI trong hai nền sáng/tối** và kiểm tra alpha.
8. Nếu thiết bị hỗ trợ HDR display output, thử cả **HDR on** và **SDR fallback**; không dùng Editor preview thay thế.
9. Ghi **CPU/GPU frame time, memory, format và screenshot** ở mỗi cấu hình.

Điều chỉnh color grading để đạt phong cách nghệ thuật là hợp lệ, nhưng cần tách **sai pipeline** khỏi **lựa chọn mỹ thuật**. Nếu roughness đọc gamma sai, điều chỉnh exposure không sửa nguồn lỗi.

## 11. C# runtime: chẩn đoán color space, pipeline và hỗ trợ HDR target

Tạo `RenderColorDiagnostics.cs` và gắn vào GameObject kiểm thử. Script chỉ **đọc thông tin** và tính vài giá trị đối chiếu, không tự thay pipeline hay bảo đảm màn hình đang chạy HDR.

```csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class RenderColorDiagnostics : MonoBehaviour
{
    [SerializeField] private Camera targetCamera;

    private void Start()
    {
        if (targetCamera == null)
            targetCamera = Camera.main;

        RenderPipelineAsset pipeline =
            GraphicsSettings.currentRenderPipeline;

        string pipelineName = pipeline == null
            ? "Built-in Render Pipeline"
            : pipeline.GetType().Name;

        bool supportsHalf =
            SystemInfo.SupportsRenderTextureFormat(
                RenderTextureFormat.ARGBHalf);

        float encoded = 0.5f;
        float linear = Mathf.GammaToLinearSpace(encoded);

        Debug.Log(
            "Render Pipeline: " + pipelineName +
            "\nActive Color Space: " +
            QualitySettings.activeColorSpace +
            "\nARGBHalf RT supported: " + supportsHalf +
            "\nApprox. linear value for sRGB 0.5: " +
            linear.ToString("F3"),
            this);

        if (targetCamera != null)
        {
            Debug.Log(
                "Camera.allowHDR flag: " +
                targetCamera.allowHDR +
                "\nCamera.targetTexture: " +
                (targetCamera.targetTexture != null
                    ? targetCamera.targetTexture.name
                    : "<screen / pipeline target>"),
                targetCamera);
        }

        Debug.Log(
            "These checks do NOT confirm an HDR display " +
            "output mode or a specific HDR backbuffer.",
            this);
    }
}
```

**Cách diễn giải:**

- `QualitySettings.activeColorSpace` cho biết color space đang active. Nó không cho biết texture riêng lẻ đã được đánh dấu sRGB đúng hay chưa.
- `GraphicsSettings.currentRenderPipeline` giúp nhận diện SRP đang dùng theo API của nhiều phiên bản Unity. Nếu dùng Unity version cũ hoặc khác, cần kiểm tra tương thích API; giá trị `null` trong ví dụ được diễn giải là Built-in.
- `SystemInfo.SupportsRenderTextureFormat(RenderTextureFormat.ARGBHalf)` kiểm tra hỗ trợ một **format intermediate**, không chứng minh hệ điều hành/màn hình hỗ trợ HDR display output.
- `Camera.allowHDR` là cờ camera; trong URP/HDRP, **HDR thực tế còn chịu pipeline asset, renderer, frame settings và platform**, nên không dùng nó làm phép kiểm chứng duy nhất.
- `Mathf.GammaToLinearSpace` ở đây chỉ để giúp người học kiểm tra con số tham khảo; shader texture sampling và output transform phải được pipeline thực hiện đúng theo dữ liệu của nó.

Nếu log cho thấy Linear và ARGBHalf supported, đó là **điều kiện thuận lợi cho workflow HDR**, chưa phải bằng chứng game thực sự dùng HDR buffer trong render path hiện tại.

### Ví dụ tạo HDR RenderTexture và giải phóng đúng vòng đời

Đoạn sau minh họa phân bổ target có thể giữ giá trị floating-point. Đây là **ví dụ về format/lifecycle**, không tự tạo tonemapper hoặc chế độ HDR output.

```csharp
using UnityEngine;

public sealed class OffscreenHDRTarget : MonoBehaviour
{
    [SerializeField] private Camera sourceCamera;
    [SerializeField, Min(64)] private int width = 1280;
    [SerializeField, Min(64)] private int height = 720;

    private RenderTexture hdrTarget;
    private RenderTexture previousTarget;

    private void OnEnable()
    {
        if (sourceCamera == null ||
            !SystemInfo.SupportsRenderTextureFormat(
                RenderTextureFormat.ARGBHalf))
        {
            Debug.LogWarning(
                "No camera or ARGBHalf support.", this);
            enabled = false;
            return;
        }

        previousTarget = sourceCamera.targetTexture;

        hdrTarget = new RenderTexture(
            width, height, 0,
            RenderTextureFormat.ARGBHalf,
            RenderTextureReadWrite.Linear);

        hdrTarget.name = "Offscreen_HDR16F";
        hdrTarget.useMipMap = false;
        hdrTarget.Create();

        sourceCamera.targetTexture = hdrTarget;

        Debug.Log(
            "HDR target allocated; add explicit viewing " +
            "or export pipeline to see its content.",
            this);
    }

    private void OnDisable()
    {
        if (sourceCamera != null &&
            sourceCamera.targetTexture == hdrTarget)
        {
            sourceCamera.targetTexture = previousTarget;
        }

        if (hdrTarget != null)
        {
            hdrTarget.Release();
            Destroy(hdrTarget);
            hdrTarget = null;
        }
    }
}
```

**Giới hạn cần hiểu:**

1. Khi đặt `sourceCamera.targetTexture`, camera đang vẽ ra **texture**, không còn mặc định vẽ trực tiếp lên màn hình như trước. Muốn hiển thị, phải có bước trình chiếu/tone map/blit phù hợp.
2. **Camera và SRP** có thể cấu hình nhiều intermediate/postprocess passes riêng; gán `targetTexture` không đảm bảo nội dung được lấy ở *trước tonemapping* trên mọi pipeline. Muốn capture HDR scene-linear phải chọn **đúng injection point** của pipeline.
3. Một UI RawImage lấy mẫu trực tiếp HDR RenderTexture không tự là một hệ HDR output đã quản lý đúng color transform.
4. Với dự án dùng render graph/URP/HDRP nâng cao, nên sử dụng API render target/renderer feature/custom pass phù hợp với **phiên bản đang dùng** thay vì tự lắp nhiều camera/RT mà không đo memory.
5. Khi chuyển scene hoặc disable, phải khôi phục target cũ và giải phóng tài nguyên. Nếu cấp phát lại mỗi frame, có thể gây GC/CPU/GPU cost hoặc rò rỉ tài nguyên.

## 12. Những lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra đúng |
| --- | --- | --- |
| Albedo quá tối trong Linear | Chuyển đổi sRGB hai lần hoặc texture đã mã hóa linear nhưng import như sRGB | Xem importer và sampling/shader |
| Mask làm bề mặt quá bóng | Roughness/smoothness qua sRGB conversion, sai channel mapping | Tắt sRGB cho data và kiểm tra shader |
| Ánh sáng mạnh thành mảng trắng phẳng | HDR buffer bị clamp sớm, thiếu tonemapper hoặc exposure quá cao | Xem format intermediate và thứ tự postprocess |
| Bật HDR nhưng không thấy bloom | Không có vật liệu emission sáng, bloom disabled, threshold/exposure sai | Test emissive sign với fixed exposure |
| Bật HDR ở camera nhưng HDR display không hoạt động | Camera flag khác HDR output; hardware/OS/pipeline chưa hỗ trợ hoặc chưa bật | Kiểm tra đường HDR display riêng trên build |
| SDR và HDR display khác màu mạnh | Output transform/gamut/reference white/tonemap chưa nhất quán | Test cùng scene trên display đã hiệu chuẩn phù hợp |
| UI bị tối theo camera | UI được vẽ trong đường chịu exposure/postprocessing | Xem Canvas mode, renderer order, camera stack |
| UI có viền đen khi trong suốt | Alpha workflow/shader blend/texture edge sai | Kiểm tra premultiplication, import alpha, atlas |
| Banding ở bầu trời hoặc vùng tối | Output precision thấp, grading mạnh, thiếu dithering | Kiểm tra RT format và postprocess |
| Screenshot PNG không lưu vùng sáng >1 | Đường capture là SDR/LDR hoặc đã tone map | Capture HDR RT và lưu EXR đúng cách nếu cần |
| Frame time tăng khi bật HDR | Buffer lớn hơn, thêm passes, tăng băng thông | Profile GPU/memory, không đo chỉ bằng FPS |
| Camera phụ làm tăng VRAM | Nhiều HDR targets/MSAA/postprocess đồng thời | Kiểm tra camera stack và render target lifetime |
| Build khác Editor | Khác quality/pipeline asset/graphics API/display | Đối chiếu Graphics, Quality và player build |
| Chỉnh Color Space nhưng texture không đổi như mong muốn | Shader custom không theo workflow, texture data sai | Test từng material/texture tại ánh sáng cố định |

**Trình tự gỡ lỗi ngắn:** xác định asset/color data → project Color Space → pipeline/quality/camera → HDR intermediate format → exposure/tonemap/bloom → UI/render target → SDR/HDR output → thiết bị thực. Không thay đồng thời 5 settings để “tìm một ảnh trông đẹp hơn”; thay một biến và ghi lại kết quả.

## 13. Ma trận kiểm thử có tiêu chí rõ ràng

Tạo `ColorAndHDRLab` và ghi hình cùng góc camera, cùng điều kiện ánh sáng. Khi một tính năng không được platform/pipeline hỗ trợ, đánh dấu **Not Applicable + lý do**, không ghi PASS giả.

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| RP-01 | Base Color sRGB trong project Linear | Màu được đưa vào lighting đúng miền, không double decode |
| RP-02 | Mask roughness 0,5 được đọc như data | Shader nhận giá trị gần 0,5, không biến thành ~0,214 |
| RP-03 | So sánh Gamma và Linear có kiểm soát | Ghi rõ khác biệt màu/lighting và không nhầm là lỗi clip |
| RP-04 | Emission >1 với HDR buffer phù hợp | Có dải sáng làm việc vượt 1 trước output transform |
| RP-05 | Tắt tonemapper hoặc dùng mapping khác | Highlight/contrast thay đổi theo dự đoán |
| RP-06 | Bật bloom với emissive sign | Có glow theo threshold, không che thông tin thiết yếu |
| RP-07 | Fixed exposure so với auto exposure | Bản auto đổi sáng theo cảnh; bản fixed ổn định |
| RP-08 | Test hai UI icons trên nền sáng/tối | Text/icon đọc được, alpha không có viền bất thường |
| RP-09 | RGBA8 vs RGBA16F ở 1920×1080 | Xác nhận ước lượng một color target ~7,91 vs ~15,82 MiB |
| RP-10 | SDR output trên màn hình chuẩn | Không cháy sáng/tối ngoài chủ đích |
| RP-11 | HDR display output trên setup có hỗ trợ | Pipeline/display/OS xác thực HDR mode; SDR fallback hoạt động |
| RP-12 | Screenshot PNG so với HDR EXR capture | Phân biệt display-referred và scene-linear data |
| RP-13 | Chuyển quality level trên player | Đúng render pipeline asset, camera, Volume settings |
| RP-14 | Bật/tắt HDR của minimap camera | Đo memory/bandwidth và giữ đúng chất lượng minimap |
| RP-15 | Di chuyển Camera giữa vùng sáng và tối | Kiểm tra thời gian thích nghi exposure, không flicker khó chịu |
| RP-16 | Build trên thiết bị đích | So GPU frame time, memory, gamut/độ sáng và ảnh UI |

Với **RP-09**, số liệu tính tay là dung lượng **pixel data lý thuyết của một target**, không nhất thiết trùng số **Total GPU Memory** ở Profiler. Với **RP-11**, màn hình HDR phải được xác nhận bằng chế độ thực của hệ thống/thiết bị; không chỉ vì game phát sáng đẹp.

## 14. Bài tập thực hành và tự đối chiếu

**Bối cảnh:** game **GAME_UNITY** có một hành lang tối, đèn neon màu cam, robot với Base Color/Normal/Mask texture, một bảng HUD và camera gameplay. Target thử nghiệm là **1920×1080**, render pipeline hỗ trợ lựa chọn một color target **RGBA8 hoặc RGBA16F**. Các kết quả dưới đây là mô hình cho **một** target, bỏ qua depth, MSAA, buffers phụ và alignment.

### Đề bài

1. Mở `ColorAndHDRLab`, xác định Color Space đang active, render pipeline asset/quality level và HDR settings liên quan.
2. Kiểm tra `T_Robot_BaseColor` được nhập như color texture sRGB, `T_Robot_Normal` theo Normal map và `T_Robot_Mask` như dữ liệu linear.
3. Đặt một material emission có giá trị scene-linear lớn hơn 1 theo cách shader/pipeline hỗ trợ. Bật HDR intermediate nếu cần.
4. Dùng **fixed exposure**, thử bloom và ít nhất hai cách tonemapping mà pipeline hiện tại cung cấp; chụp ảnh so sánh cùng góc camera.
5. Đặt UI trong suốt trên cả nền sáng và nền tối; kiểm tra alpha blending và độ đọc của chữ.
6. Tính bộ nhớ thô của **một** RGBA8 và **một** RGBA16F target 1920×1080. Nếu cảnh dùng hai target cùng lúc, giải thích vì sao ngân sách còn lớn hơn và phụ thuộc thời gian sống của chúng.
7. Gắn `RenderColorDiagnostics` và đối chiếu các thông tin log với Inspector.
8. Nếu target hardware hỗ trợ đường HDR display output, chạy thử bản HDR và SDR fallback. Nếu không hỗ trợ, ghi rõ **không áp dụng**, không coi SDR tone-mapped là HDR output.
9. Dùng Profiler đo GPU/frame memory/trình tự hậu xử lý khi HDR và bloom bật/tắt; không kết luận chỉ từ CPU FPS.
10. Nếu cần ảnh tham chiếu HDR, mô tả quy trình capture render target scene-linear và lưu EXR thay vì dùng PNG screenshot thông thường.

### Tự đối chiếu

**A. Giá trị RGB sRGB 0,5 khi giải mã tuyến tính xấp xỉ bao nhiêu?**

Theo hàm sRGB chuẩn, khoảng **0,214**. Đây là chuyển đổi **màu**, không phải giá trị đúng cho một roughness mask đang mã hóa tham số `0,5`.

**B. Bật HDR rendering có đồng nghĩa game xuất hình HDR10 không?**

**Không.** HDR rendering giữ dải giá trị scene lớn hơn 1 cho lighting/hậu xử lý. HDR display output đòi đường xuất, platform, OS và display hỗ trợ, cùng cấu hình output transform phù hợp.

**C. Vì sao cần tonemapping khi xuất SDR từ scene HDR?**

Vì SDR có vùng biểu diễn sáng hẹp hơn scene HDR. Tonemapper ánh xạ vùng sáng rộng về output có thể hiển thị, giữ tương phản hợp lý hơn việc clamp mọi giá trị trên 1 thành trắng.

**D. RGBA8 ở 1920×1080 có bao nhiêu byte pixel data?**

\[
1920\times1080\times4
=8\,294\,400\text{ byte}
\approx7.91\text{ MiB}
\]

**E. RGBA16F ở cùng độ phân giải là bao nhiêu?**

\[
1920\times1080\times8
=16\,588\,800\text{ byte}
\approx15.82\text{ MiB}
\]

Chênh lệch khoảng **7,91 MiB cho một buffer**; không suy ngay thành chênh lệch tổng VRAM.

**F. Vì sao UI có thể bị đổi màu khi chuyển project sang Linear?**

Vì texture sRGB, shader UI, blending, camera compositing và thứ tự hậu xử lý có thể thay đổi kết quả. Kiểm tra miền dữ liệu và cách Canvas được render trước khi sửa thủ công màu của icon.

**G. Screenshot PNG là bằng chứng HDR rendering không?**

Không đủ. Một screenshot phổ biến có thể là ảnh SDR sau tone mapping. Cần xem intermediate format và chụp đúng render target HDR ở đúng giai đoạn, lưu định dạng phù hợp như EXR nếu cần dữ liệu scene-linear.

## 15. Ghi nhớ

- **Color space:** màu sRGB và dữ liệu vật liệu linear có cách xử lý khác nhau; đừng giải mã gamma cho normal/roughness/mask.
- **Linear workflow:** dùng phép tính ánh sáng trong miền phù hợp, tránh chuyển đổi sRGB hai lần ở shader hoặc render target.
- **HDR rendering:** giữ dải giá trị sáng rộng trong intermediate để exposure, bloom và tonemapping có dữ liệu hữu ích.
- **HDR display output:** là một đường xuất riêng phụ thuộc Unity version, pipeline, OS, graphics API và màn hình; **khác** việc bật HDR camera.
- **Tonemapping:** ánh xạ scene HDR tới đầu ra với vùng sáng/gamut phù hợp; kiểm tra cả SDR fallback.
- **RenderTexture:** format quyết định precision và chi phí bộ nhớ. 1920×1080 RGBA16F khoảng 15,82 MiB cho **một color target**, chưa gồm các buffer khác.
- **UI/capture:** xác định giai đoạn render, alpha workflow và encoding đầu ra trước khi so sánh màu.
- **Kiểm thử:** chụp đúng miền dữ liệu, dùng fixed exposure khi so sánh, và xác nhận trên player build của thiết bị đích.

Khi hình ảnh của game lệch kỳ vọng, hãy lần theo đúng chuỗi **texture import → color space → lighting/HDR buffer → postprocessing → output transform → màn hình**. Cách làm đó giúp dự án **GAME_UNITY** giữ được màu sắc, dải sáng và khả năng đọc giao diện nhất quán khi thay render pipeline, cấu hình chất lượng hoặc nền tảng phát hành.
