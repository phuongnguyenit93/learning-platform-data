# Vật liệu, shader và các thuộc tính hiển thị cơ bản

> **Trọng tâm bài học:** tách hình học, dữ liệu vật liệu, chương trình shader và trạng thái kết xuất để giải thích đúng vì sao một bề mặt có hình thức đang thấy. **Nguyên tắc cốt lõi:** xác định rõ không gian của vector, miền của màu và quy tắc ghi fragment trước khi tinh chỉnh tham số, rồi chỉ thay một yếu tố để kiểm chứng nguyên nhân.

## Mục tiêu học tập

- Phân biệt mesh, material, shader, texture và trạng thái kết xuất.
- Giải thích luồng dữ liệu từ đỉnh tới fragment và vì sao cần pháp tuyến.
- Chọn các thuộc tính màu, độ nhám, tính kim loại, phát sáng và alpha phù hợp.
- Đọc một công thức chiếu sáng đơn giản mà không nhầm nó với PBR đầy đủ.
- Phân biệt opaque, alpha mask, alpha blend, depth test, depth write và culling.
- Chạy một phòng thí nghiệm WebGL 2 tự chứa, thay từng tham số và đối chiếu dự đoán.
- Kiểm tra các phép tính màu và alpha bằng JavaScript độc lập với GPU.

## 1. Bối cảnh và phạm vi

Cùng một lưới hình học có thể trông như gỗ, nhựa, kim loại, hoặc một hình đánh dấu không chịu ảnh hưởng của ánh sáng. Sự khác nhau không chỉ nằm ở tấm ảnh phủ lên bề mặt. Nó còn nằm ở chương trình tính màu, dữ liệu cấp cho chương trình và cách kết quả được ghi vào ảnh cuối.

Trong một nguyên mẫu trò chơi, hiểu những lớp này giúp bạn sửa đúng lỗi: vật phẩm tối vì thiếu nguồn sáng khác với tối vì màu đầu vào sai; mặt phẳng biến mất vì bị loại mặt sau khác với trong suốt vì alpha. Bài học tập trung vào **vật liệu bề mặt của đối tượng 3D**, không triển khai toàn bộ bộ kết xuất.

**Kiến thức cần có:** vector ba chiều, tích vô hướng, hàm JavaScript và cấu trúc HTML cơ bản. Các ví dụ dùng vật thể hộp, tấm bảng và vật phẩm trong game. Không cần phần mềm dựng hình, thư viện 3D, ảnh texture hay tài khoản dịch vụ bên ngoài.

**Quy ước:** màu để tính ánh sáng là RGB tuyến tính; màu nhập từ bộ chọn màu HTML là sRGB; vector hướng dùng trong công thức đã được chuẩn hóa. Tên thuộc tính của một engine có thể khác, nên luôn đọc ý nghĩa thay vì chỉ tìm tên giống nhau.

## 2. Năm lớp thường bị gọi chung là “vật liệu”

### 2.1. Hình học trả lời câu hỏi “bề mặt nằm ở đâu?”

Một mesh chứa các đỉnh và cách ghép chúng thành tam giác. Mỗi đỉnh có thể có vị trí, pháp tuyến, UV, màu đỉnh hoặc dữ liệu khác. UV là tọa độ để tra dữ liệu trên một ảnh; bản thân UV không phải ảnh.

Một hình lập phương có tám góc hình học, nhưng để mỗi mặt có pháp tuyến và UV độc lập, dữ liệu dựng hình thường cần tách các đỉnh tại đường nối. Vì vậy số đỉnh lưu để render không nhất thiết bằng số góc bạn nhìn thấy trên mô hình.

### 2.2. Shader trả lời câu hỏi “tính đầu ra bằng cách nào?”

Shader là chương trình chạy ở một giai đoạn của pipeline đồ họa. Trong ví dụ WebGL của bài, có hai chương trình con:

- **Vertex shader:** biến đổi dữ liệu đỉnh và xuất vị trí trong clip space.
- **Fragment shader:** tính đầu ra màu của một fragment, hoặc loại fragment bằng `discard`.

Fragment là một mẫu đóng góp tiềm năng vào ảnh, không nên đồng nhất tuyệt đối với “một pixel cuối”. Nhiều tam giác có thể tạo fragment cho cùng vị trí; lấy mẫu, kiểm tra độ sâu và blending còn ảnh hưởng kết quả. Khái niệm hai loại shader này được mô tả trong [tài liệu GLSL của MDN](https://developer.mozilla.org/en-US/docs/Games/Techniques/3D_on_the_web/GLSL_Shaders).

### 2.3. Material trả lời câu hỏi “dùng công thức nào với tham số gì?”

Material là một bộ cấu hình gắn với cách render một bề mặt. Nó thường tham chiếu shader hoặc họ shader, giá trị tham số, texture và một số trạng thái kết xuất. Ví dụ:

| Thành phần | Ví dụ trong một vật liệu nhựa xanh |
|---|---|
| Kiểu chiếu sáng | Lit theo mô hình của engine |
| Màu nền | Xanh lam |
| Độ nhám | 0,65 |
| Tính kim loại | 0 |
| Texture màu | Có thể không dùng |
| Chế độ alpha | Opaque |
| Mặt được vẽ | Mặt trước |

Hai material khác nhau có thể dùng cùng shader và chỉ khác màu. Ngược lại, một hệ thống material có thể sinh nhiều biến thể shader tùy tính năng: có normal map, có skinning, có alpha mask. Vì vậy “một material luôn bằng một chương trình GPU duy nhất” là một giả định không an toàn.

### 2.4. Texture trả lời câu hỏi “tham số thay đổi theo bề mặt ra sao?”

Texture là dữ liệu lấy mẫu được. Nó có thể chứa màu nhưng cũng có thể chứa độ nhám, hướng pháp tuyến hoặc mặt nạ. Một số vật liệu chỉ cần giá trị hằng, không cần texture nào.

Ví dụ: độ nhám hằng `0.7` làm toàn bộ chiếc hộp có cùng tham số. Một roughness map cho phép cạnh cầm nắm nhẵn hơn thân hộp, vẫn dùng cùng mô hình chiếu sáng. Chưa cần học cách vẽ texture để hiểu sự khác nhau này.

### 2.5. Trạng thái kết xuất trả lời câu hỏi “ghi kết quả vào đâu và theo quy tắc nào?”

Depth test, depth write, blending, culling là các quy tắc của pipeline. Engine có thể gói chúng trong material, nhưng chúng không đồng nghĩa với công thức tính ánh sáng. Shader xuất alpha `0.3` chưa tự bảo đảm bạn nhìn xuyên vật thể: cách kết hợp với nền còn phụ thuộc chế độ kết xuất.

```mermaid
flowchart LR
    A["Mesh: vị trí, normal, UV"] --> B["Vertex shader"]
    M["Material: tham số và tài nguyên"] --> B
    M --> D["Fragment shader"]
    B --> C["Lắp tam giác và rasterization"]
    C --> D
    T["Texture hoặc dữ liệu thủ tục"] --> D
    D --> E["Kiểm tra và kết hợp đầu ra"]
    S["Depth, cull, blend và các trạng thái"] --> E
    E --> F["Ảnh trong framebuffer"]
```

Sơ đồ thể hiện quan hệ khái niệm, không khẳng định mọi kiểm tra luôn chạy sau fragment shader. GPU có thể thực hiện một số kiểm tra sớm khi các điều kiện cho phép.

**Cách nhớ:** mesh là hình dạng; shader là công thức; material là công thức được chọn cùng bộ tham số; texture là bảng dữ liệu theo vị trí; trạng thái kết xuất là quy tắc ghi kết quả.

## 3. Dữ liệu shader: đừng để tên biến che mất ý nghĩa

### 3.1. Attribute, uniform và giá trị nội suy

Giả sử một tam giác có ba vị trí, ba pháp tuyến và ba UV:

| Loại dữ liệu | Thay đổi ở mức nào? | Ví dụ |
|---|---|---|
| Vertex attribute | Theo từng đỉnh | Vị trí, normal, UV |
| Uniform | Giữ nguyên trong một lệnh vẽ tương ứng | Màu material, hướng đèn, ma trận |
| Đầu ra vertex / đầu vào fragment | Được truyền qua rasterizer, thường nội suy | UV và normal trên mặt tam giác |
| Texture sample | Theo tọa độ lấy mẫu | Màu tại UV hiện tại |

Uniform không có nghĩa là “không bao giờ thay đổi”. Bạn có thể đổi uniform trước lệnh vẽ vật thể tiếp theo hoặc trước khung hình sau. Ý nghĩa là nó không được cấp như một giá trị riêng cho từng đỉnh trong draw đó.

Trong GLSL ES 3.00, dùng `in` và `out`; mã WebGL 1 cũ thường dùng `attribute`, `varying` và `gl_FragColor`. Không ghép ngẫu nhiên cú pháp của hai phiên bản vào một chương trình. Phòng thí nghiệm bên dưới dùng **WebGL 2 và `#version 300 es`** xuyên suốt.

### 3.2. Normal là hướng, không phải vị trí

Pháp tuyến mô tả hướng vuông góc bề mặt. Với chiếu sáng cơ bản, ta so sánh nó với hướng tới đèn. Nếu xoay mô hình nhưng không xoay normal, vùng sáng sẽ bám sai vào vật thể.

Phải đưa các vector so sánh về cùng không gian. Không lấy normal trong object space chấm với hướng đèn trong world space rồi mong kết quả đúng. Với một ma trận biến đổi tuyến tính khả nghịch `A`, hướng pháp tuyến tổng quát được biến đổi bằng `transpose(inverse(A))`, sau đó chuẩn hóa. Với phép quay thuần túy, có thể dùng chính ma trận quay. Phép tịnh tiến không làm đổi hướng normal.

Ví dụ tự suy ra: tiếp tuyến `[1,1,0]` vuông góc normal `[1,-1,0]`. Nếu scale trục X lên hai lần, tiếp tuyến thành `[2,1,0]`. Dùng normal cũng scale thành `[2,-1,0]` thì tích vô hướng bằng `3`, không còn vuông góc. Dùng inverse-transpose cho normal được `[0.5,-1,0]`, tích vô hướng với tiếp tuyến mới bằng `0`.

Một phép chiếu có thể đảo quy ước độ sâu nhưng không vì thế phải đảo normal của mô hình. Vị trí để rasterize và hướng để tính sáng là hai luồng dữ liệu liên quan nhưng không giống nhau.

### 3.3. Nội suy xong vẫn cần chuẩn hóa

Ba normal độ dài một không bảo đảm normal nội suy ở giữa tam giác cũng có độ dài một. Thường phải gọi `normalize` trong fragment shader trước khi tính tích vô hướng. Nếu không, độ sáng có thể thay đổi theo độ dài vector thay vì chỉ theo góc.

Normal bằng vector không là dữ liệu lỗi đối với phép chuẩn hóa hướng. Hãy sửa dữ liệu hoặc có nhánh dự phòng rõ ràng; không coi kết quả không xác định trên GPU là một kỹ thuật tạo bóng.

## 4. Từ màu phẳng tới mô hình phản xạ đơn giản

### 4.1. Unlit: có màu nhưng không nhận ánh sáng theo normal

Vật liệu unlit dùng màu hoặc texture mà không tính phản xạ từ đèn của cảnh theo kiểu lit. Nó hữu ích cho biểu tượng trong không gian 3D, hình gỡ lỗi, một số hiệu ứng hoặc phong cách mỹ thuật đặc biệt.

Unlit không tự có nghĩa là “luôn nhìn thấy”. Một tấm bảng unlit vẫn có thể bị vật thể phía trước che, bị cull, bị clip ngoài camera hoặc bị alpha mask loại. Cũng đừng cho rằng mọi material unlit đều bỏ qua quản lý màu và hậu kỳ của engine.

### 4.2. Lambert: học góc chiếu bằng một công thức nhỏ

Đặt:

- `N`: normal đơn vị hướng ra khỏi bề mặt.
- `L`: vector đơn vị **từ bề mặt tới nguồn sáng**.
- `B`: RGB nền tuyến tính.
- `K`: RGB cường độ đèn theo quy ước của mô hình minh họa.
- `a`: mức sáng nền giả lập, không phải giải pháp global illumination.

Ta dùng công thức giảng dạy:

```text
nDotL = max(dot(N, L), 0)
C = B * (a + K * nDotL)
```

Nhân màu là nhân theo từng kênh. Công thức đã gộp hệ số vào `K`, không nhằm mô tả đơn vị quang học hoặc một BRDF Lambert chuẩn hóa đầy đủ. Mặt hướng về đèn có giá trị lớn; mặt vuông góc với hướng đèn có thành phần trực tiếp bằng không; mặt quay ngược không được tạo ánh sáng âm.

Ví dụ do bài học đặt: `B = [0.2,0.4,0.8]`, `a = 0.1`, `K = [0.8,0.8,0.8]`. Nếu `dot(N,L) = 0.5`, hệ số là `0.5`, nên `C = [0.1,0.2,0.4]`. Đây là **màu tuyến tính**, chưa phải ba số byte để chép thẳng vào màu CSS.

### 4.3. Một điểm sáng giả lập bằng Blinn–Phong

Đặt `V` là hướng đơn vị tới người xem, `H = normalize(L + V)`. Một thành phần highlight minh họa là:

```text
spec = s * pow(max(dot(N, H), 0), exponent)
C = diffuse + [spec, spec, spec] + emissive
```

Chỉ tính highlight trực tiếp khi mặt hướng về đèn. `s` là độ mạnh; số mũ lớn thường tạo vùng highlight hẹp hơn. Nếu `L + V` gần vector không thì phải tránh chuẩn hóa nó. Ví dụ bên dưới chọn các hướng cố định không tạo trường hợp suy biến đó.

Mô hình này giúp bạn thấy normal, hướng nhìn và thông số vật liệu tác động ra sao. **Nó không phải PBR metallic–roughness**, không bảo toàn năng lượng đầy đủ và không có phản xạ môi trường. Không nên đặt tên thanh trượt số mũ là “roughness PBR” vì không có ánh xạ tương đương phổ quát giữa hai mô hình.

### 4.4. PBR: hiểu tham số trước khi học toàn bộ công thức

Physically Based Rendering là họ cách biểu diễn và tính phản xạ dựa trên các nguyên tắc vật lý; tên PBR không bảo đảm mọi engine cho ảnh giống hệt nhau. Với workflow metallic–roughness thường gặp:

- **Base color:** màu nền có ý nghĩa phụ thuộc loại bề mặt.
- **Metallic:** xác định cách mô hình phân chia phản xạ cho kim loại và phi kim.
- **Roughness:** điều khiển độ phân tán phản xạ do vi bề mặt, không phải chiều cao hình học.

Khi cần trao đổi asset, một quy ước cụ thể quan trọng hơn việc chỉ nói “PBR”. [Đặc tả glTF metallic–roughness](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#metallic-roughness-material) là một ví dụ chuẩn hóa các tham số và dữ liệu texture.

Trong cảnh thực hành, hãy thử một quả cầu có ánh sáng môi trường và một nguồn sáng rõ ràng. Giữ camera, exposure và nền cố định khi so sánh vật liệu. Nếu thay đồng thời ánh sáng và roughness, bạn không còn biết thông số nào gây thay đổi.

## 5. Bản đồ các thuộc tính hiển thị cơ bản

### 5.1. Đọc từng thuộc tính theo câu hỏi nó trả lời

| Thuộc tính | Câu hỏi chính | Sai lầm cần tránh |
|---|---|---|
| Base color / albedo / tint | Bề mặt có màu gì theo mô hình đang dùng? | Bỏ bóng đổ đã chụp sẵn vào màu nền rồi lại chiếu sáng lần nữa |
| Roughness | Phản xạ gương phân tán rộng đến đâu? | Tưởng tăng nhám sẽ làm mesh gồ lên |
| Metallic / metalness | Bề mặt dùng đặc tính kim loại ở mức nào? | Tăng metallic chỉ vì muốn vật sáng hơn |
| Specular / IOR trong hệ có hỗ trợ | Phản xạ mặt phân cách được điều khiển thế nào? | Cho rằng mọi ô “specular” của mọi engine có cùng thang đo |
| Emissive | Bề mặt bổ sung màu phát sáng bao nhiêu? | Tưởng tự động chiếu sáng vật bên cạnh |
| Normal map / strength | Hướng normal dùng để shading thay đổi ra sao? | Tưởng làm đổi đường viền silhouette |
| Occlusion | Vùng nào giảm một số đóng góp ánh sáng bị che? | Nhân tối mọi nguồn sáng một cách tùy tiện |
| Alpha / opacity | Dữ liệu độ phủ hoặc độ mờ là bao nhiêu? | Quên chọn cách diễn giải alpha |
| Alpha cutoff | Ngưỡng giữ hay loại mẫu là gì? | Nhầm ngưỡng với độ trong suốt liên tục |
| Double-sided / cull mode | Vẽ phía nào của tam giác? | Bật hai mặt để che mọi lỗi normals |

Tên albedo và base color đôi khi được giao diện dùng gần nhau, nhưng hãy đọc mô hình cụ thể trước khi coi chúng hoàn toàn tương đương. Tương tự, smoothness thường được dùng theo hướng ngược roughness trong một số workflow; đừng tự suy ra cách đóng gói texture chỉ từ tên gọi.

### 5.2. Roughness không thay hình học và không chỉ là “sáng/tối”

Một quả cầu kim loại trơn phản chiếu môi trường với chi tiết sắc hơn; một quả cầu nhám làm phản xạ rộng, mờ hơn. Độ sáng đỉnh highlight cũng thay đổi theo mô hình. Trong một cảnh quá phẳng hoặc không có nguồn phản xạ hữu ích, thay roughness có thể khó quan sát.

Vết lõm lớn trên chiếc hộp cần hình học hoặc kỹ thuật biến dạng phù hợp. Normal map chỉ sửa hướng tính sáng; roughness map chỉ sửa tham số phản xạ. Ba thứ đó có thể phối hợp, nhưng không thay thế nhau tùy ý.

### 5.3. Metallic không phải nút tăng chất lượng

Một miếng gỗ sơn màu không trở thành kim loại chỉ vì nó bóng. Phần lớn phi kim có thể phản xạ gương mạnh ở một số góc mà metallic vẫn bằng không. Với vật liệu thuần nhất đơn giản, bắt đầu bằng lựa chọn kim loại hoặc phi kim rõ ràng trước khi tinh chỉnh vùng chuyển tiếp.

Bề mặt kim loại sơn phủ có thể cần biểu diễn lớp sơn và phần kim loại lộ ra. Cho toàn bộ vật thể một giá trị metallic trung gian không tự mô tả được mọi cấu trúc nhiều lớp. Trong nguyên mẫu, ưu tiên khả năng phân biệt vật thể và quy ước nhất quán, rồi ghi lại giới hạn mô hình.

### 5.4. Emissive, bloom và ánh sáng là ba việc khác nhau

Một bảng chỉ đường có emissive có thể giữ màu sáng ở vùng ít đèn. Bloom là hiệu ứng làm vùng sáng lan trong ảnh; nó không đồng nghĩa với bảng đã chiếu sáng sàn. Để vật liệu góp sáng vào cảnh còn cần cơ chế như nguồn đèn bổ sung, bake hoặc giải pháp global illumination tương ứng của engine.

Ví dụ trong game: một ô màu xanh lục nhạt biểu thị vật phẩm có thể tương tác. Đừng chỉ tăng emissive đến mức trắng lóa vì khi mất sắc độ, người chơi có thể khó phân biệt trạng thái hơn. Kết hợp hình dáng, biểu tượng hoặc chuyển động nhẹ giúp truyền đạt trạng thái không phụ thuộc riêng màu.

### 5.5. Texture màu và texture dữ liệu phải được phân loại

Một ảnh màu nền được tác giả xem trên màn hình thường dùng mã hóa sRGB. Một normal map hoặc roughness map chứa số liệu toán học, không phải màu để mắt người nhìn trực tiếp. Nếu tự động giải mã sRGB cho roughness `0.5`, bạn biến nó thành xấp xỉ `0.214`, làm đổi hẳn tham số.

Trong glTF, các vai trò texture có quy ước kênh cụ thể; đừng đoán rằng mọi phần mềm đều dùng cùng kênh. Ví dụ roughness lấy từ kênh G, metallic từ B của metallic–roughness texture. Một bộ ảnh “ORM” thường còn dùng R cho occlusion, nhưng phải kiểm tra hợp đồng asset thay vì gán tùy tiện. [Schema chính thức của glTF cho metallic–roughness](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/schema/material.pbrMetallicRoughness.schema.json) mô tả cách các hệ số kết hợp với texture.

## 6. Màu tuyến tính: một lỗi nhỏ có thể phá cả vật liệu

### 6.1. Vì sao không cộng màu màn hình như cộng năng lượng?

Giá trị sRGB không tỷ lệ trực tiếp với năng lượng ánh sáng. Số `0.5` trong kênh sRGB tương ứng khoảng `0.214` trong miền tuyến tính, không phải một nửa năng lượng của `1`. Thực hiện các phép nhân sáng và trộn màu trong miền phù hợp giúp kết quả nhất quán.

Một luồng tư duy thực dụng là:

```text
Màu sRGB đầu vào -> giải mã -> tính sáng trong miền tuyến tính
                 -> xử lý dải sáng nếu cần -> mã hóa đầu ra -> hiển thị
```

Texture dữ liệu không đi qua bước giải mã màu như texture màu. Engine có thể đã tự chuyển màu khi nhập từ hex hoặc CSS. Chuyển thêm lần nữa sẽ sai. Tham khảo nguyên tắc quản lý đầu vào, miền làm việc và đầu ra trong [hướng dẫn color management của three.js](https://threejs.org/manual/pages/color-management.html); mã của bài không phụ thuộc three.js.

### 6.2. Công thức chuyển một kênh trong miền 0–1

```text
srgbToLinear(c):
    nếu c <= 0.04045: c / 12.92
    ngược lại: ((c + 0.055) / 1.055) ^ 2.4

linearToSrgb(x):
    nếu x <= 0.0031308: 12.92 * x
    ngược lại: 1.055 * x^(1 / 2.4) - 0.055
```

Đây là chuyển mã, không phải tone mapping. Nếu tính sáng cho kết quả lớn hơn `1`, chỉ mã hóa sRGB không tự nén dải sáng HDR về màn hình. Phòng thí nghiệm dùng dải hạn chế và clamp đầu ra để giữ mã ngắn; một game thực tế cần chọn chiến lược exposure/tone mapping phù hợp, không xem clamp là lời giải chung.

Alpha trong các ví dụ là số độ phủ/độ mờ, không chạy qua hàm sRGB. Số mũ `2.2` là xấp xỉ đôi khi gặp, không phải công thức sRGB từng đoạn ở trên.

### 6.3. Một phép trộn cho thấy khác biệt

Với hai màu tuyến tính trắng và đen, trộn đều cho `0.5` tuyến tính. Khi mã hóa để hiển thị, nó thành khoảng `0.735` sRGB. Nếu trộn hai mã sRGB `1` và `0` trực tiếp để được `0.5`, màu hiển thị tối hơn phép trộn năng lượng tương ứng.

Bài toán này không nói rằng mọi thao tác mỹ thuật đều bắt buộc dùng cùng một miền màu. Nó nhấn mạnh rằng bạn phải biết miền nào phù hợp với phép toán đang thực hiện, đặc biệt khi viết shader hoặc cấu hình texture.

## 7. Alpha, độ sâu và mặt trước: tách riêng ba quyết định

### 7.1. Opaque, mask và blend

Dùng cùng một alpha nhưng ba cách diễn giải có thể cho ba hình khác nhau:

| Chế độ | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Opaque | Bề mặt được coi là kín; alpha không làm lộ nền | Thân hộp, tường |
| Mask / cutout | So alpha với ngưỡng; giữ mẫu hoặc loại mẫu | Hàng rào dạng ảnh, lá phẳng |
| Blend | Trộn đóng góp của bề mặt với ảnh đã có | Bóng mờ biểu thị vị trí đặt vật |

Theo quy ước alpha của glTF, chế độ MASK giữ mẫu khi `alpha >= alphaCutoff`, và OPAQUE bỏ qua alpha. Chế độ BLEND kết hợp với nền thay vì chỉ kiểm tra ngưỡng. [Schema material chính thức](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/schema/material.schema.json) là nơi kiểm tra chính xác các ý nghĩa này.

Mask có thể tạo biên răng cưa hoặc lấp lánh khi ở xa nếu lấy mẫu và khử răng cưa không phù hợp. Blend có biên mềm hơn nhưng kéo theo bài toán thứ tự và độ sâu. Không chọn blend chỉ vì texture có kênh alpha.

### 7.2. Phép trộn alpha đơn giản

Giả sử màu nguồn `Cs`, alpha nguồn `a`, nền đục có màu `Cd`, tất cả RGB ở miền tuyến tính. Với màu nguồn **chưa nhân alpha trước**:

```text
Cout = Cs * a + Cd * (1 - a)
```

Ví dụ do bài đặt: nguồn `[0.8,0.2,0.1]`, nền `[0.1,0.2,0.6]`, `a = 0.25`. Kết quả là `[0.275,0.2,0.475]`. Alpha là `0` thì giữ nền, alpha là `1` thì giữ nguồn.

Với framebuffer nền có alpha khác một, quy tắc source-over còn cần tính alpha đầu ra. Một cấu hình WebGL thường dùng cho RGB nguồn chưa nhân alpha là:

```js
// Đoạn cấu hình tham khảo: cần một WebGL context tên gl đã tồn tại.
gl.enable(gl.BLEND);
gl.blendFuncSeparate(
  gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA,
  gl.ONE, gl.ONE_MINUS_SRC_ALPHA
);
```

Cấu hình trên phân biệt hệ số RGB và alpha. Nếu shader đã xuất RGB nhân alpha trước, hệ số RGB nguồn thường là `ONE`, không còn là `SRC_ALPHA`. Không được nhân alpha hai lần. Tham khảo [MDN: blendFuncSeparate](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/blendFuncSeparate) để đọc đúng các hệ số.

**Giới hạn quan trọng:** gọi đúng hàm blend chưa tự bảo đảm blending diễn ra trong miền tuyến tính. Định dạng render target, chuyển mã màu và các bước hậu kỳ cũng phải được thiết kế đồng bộ. Ví dụ CPU ở phần 10 kiểm tra toán tuyến tính; demo WebGL bên dưới cố ý không triển khai vật thể blend để tránh che giấu vấn đề này.

### 7.3. Depth test và depth write không phải một nút

- **Depth test:** fragment hiện tại có bị một bề mặt gần hơn che không?
- **Depth write:** fragment được giữ có cập nhật bộ đệm độ sâu không?

Với vật thể đục thông thường, bật cả hai. Với nhiều kiểu blend, vẫn giữ depth test để vật trong suốt không đè lên tường đục phía trước, nhưng tắt depth write khi vẽ lớp trong suốt và sắp thứ tự phù hợp. Đây là chiến lược phổ biến, không phải định lý giải được mọi cảnh trong suốt.

Tắt depth test để “sửa kính” có thể khiến vật phía sau hiện xuyên qua tường. Giữ depth write cho một tấm gần như vô hình có thể làm vật vẽ sau bị chặn khó hiểu. [MDN: depthMask](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/depthMask) giải thích trạng thái ghi độ sâu; hãy khôi phục nó trước khi xóa/vẽ khung hình tiếp theo.

Một pipeline đơn giản thường vẽ opaque/mask trước, blend sau. Các mặt blend thường cần vẽ xa tới gần, nhưng sắp theo tâm vật thể không giải quyết tổng quát vật giao cắt hoặc một mesh tự chồng nhau. Các kỹ thuật trong suốt nâng cao nằm ngoài phạm vi bài.

### 7.4. Culling, winding và normals

Mặt trước được xác định bởi hướng thứ tự đỉnh khi chiếu, theo quy ước front-face đang chọn; nó không được quyết định chỉ bởi normal gán trong buffer. Culling loại một nhóm mặt trước/sau trước khi kết quả màu được ghi. [MDN: cullFace](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/cullFace) mô tả trạng thái lựa chọn mặt bị loại.

Nếu bật vẽ hai mặt cho một tấm lá, vẫn phải xử lý hướng normal phía sau theo mô hình shading mong muốn. Chỉ tắt culling không tự sửa mọi công thức ánh sáng. Với vật thể có thể nhìn vào phía trong, đôi khi mô hình cần thật sự có độ dày, không chỉ một cờ double-sided.

Scale âm có thể đảo winding. Normal map sai hướng kênh hoặc normal lưới sai không nên được chữa bằng cách bật double-sided cho toàn bộ cảnh. Làm như vậy còn có thể tăng công việc fragment và che lỗi asset.

## 8. Ví dụ hoàn chỉnh: phòng thí nghiệm vật liệu tự chứa

### 8.1. Cách chạy và hợp đồng của ví dụ

**Kịch bản đầu-cuối:** nhóm làm nguyên mẫu cần chọn cách hiển thị cho một hộp vật phẩm và một tấm bảng, nhưng chưa có engine hay bộ texture. Đầu vào ban đầu là hộp cạnh 2 đơn vị, màu sRGB `#3b82f6`, lit, số mũ `32`, highlight `0.2`, emissive `0`, alpha `1`, cutoff `0.5`, mask tắt và culling mặt sau bật. Sản phẩm đầu ra là một trang HTML tự chứa có canvas, các điều khiển và thông báo trạng thái; người học lưu trang, chạy, đổi từng thuộc tính rồi đối chiếu bảng quan sát ở phần 8.3.

Tạo một tệp HTML ở nơi học của bạn, chép **nguyên khối** sau và mở bằng trình duyệt hỗ trợ WebGL 2. Mã không tải thư viện hoặc tài nguyên mạng. Nếu WebGL 2 không khả dụng, thông báo lỗi sẽ xuất hiện thay vì im lặng hiển thị canvas rỗng.

Bạn sẽ có hộp xoay hoặc một tấm phẳng, màu nền có thể đổi, ba chế độ lit/unlit/normal, độ mạnh và số mũ highlight, emissive, alpha mask và culling. Số mũ là tham số của **mô hình Blinn–Phong minh họa**, không phải roughness PBR. Phép chiếu trực giao giúp tách thay đổi shading khỏi biến dạng phối cảnh.

Mã dùng màu thủ tục theo UV thay texture. Không có shadow map, môi trường phản xạ, tải model, tone mapper HDR hay blending. Giới hạn này được chọn có chủ đích để nhìn rõ từng trách nhiệm.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Thí nghiệm vật liệu và shader</title>
<style>
  body { margin: 16px; color: #e5e7eb; background: #111827;
         font: 16px system-ui; }
  .controls { display: flex; gap: 12px; flex-wrap: wrap; }
  label { display: grid; gap: 4px; }
  canvas { display: block; width: 100%; height: 420px;
           margin-top: 16px; border: 1px solid #667085; }
  pre { white-space: pre-wrap; }
</style>
<h1>Vật liệu: thay một yếu tố mỗi lần</h1>
<div class="controls">
  <label>Hình học <select id="shape">
    <option value="cube">Hộp</option><option value="plane">Tấm phẳng</option>
  </select></label>
  <label>Chế độ <select id="mode">
    <option value="0">Lit minh họa</option><option value="1">Unlit</option>
    <option value="2">Normal thế giới</option>
  </select></label>
  <label>Màu sRGB <input id="color" type="color" value="#3b82f6"></label>
  <label>Số mũ highlight <input id="power" type="range"
    min="8" max="128" value="32" step="1"></label>
  <label>Độ mạnh highlight <input id="specular" type="range"
    min="0" max="0.6" value="0.2" step="0.01"></label>
  <label>Emissive <input id="emission" type="range"
    min="0" max="0.4" value="0" step="0.01"></label>
  <label>Alpha <input id="alpha" type="range"
    min="0" max="1" value="1" step="0.01"></label>
  <label>Cutoff <input id="cutoff" type="range"
    min="0" max="1" value="0.5" step="0.01"></label>
  <label><span>Alpha mask</span><input id="mask" type="checkbox"></label>
  <label><span>Hai mặt</span><input id="twoSides" type="checkbox"></label>
  <label><span>Tạm dừng xoay</span><input id="pause" type="checkbox"></label>
</div>
<canvas id="view" aria-label="Vật thể 3D để thử vật liệu"></canvas>
<pre id="info" role="status"></pre>
<script>
'use strict';
const $ = id => document.getElementById(id);
const canvas = $('view');
const info = $('info');
try {
  const gl = canvas.getContext('webgl2', { alpha: false, antialias: true });
  if (!gl) throw new Error('Không tạo được WebGL 2 trên thiết bị này.');
  const vertexSource = `#version 300 es
  precision highp float;
  layout(location = 0) in vec3 aPosition;
  layout(location = 1) in vec3 aNormal;
  layout(location = 2) in vec2 aUv;
  uniform mat3 uRotation;
  uniform vec2 uClipScale;
  out vec3 vNormal;
  out vec2 vUv;
  void main() {
    vec3 world = uRotation * aPosition;
    vNormal = uRotation * aNormal;
    vUv = aUv;
    // Người xem phía +Z: z thế giới lớn hơn phải ở gần hơn.
    gl_Position = vec4(world.xy * uClipScale, -world.z * 0.25, 1.0);
  }`;
  const fragmentSource = `#version 300 es
  precision highp float;
  in vec3 vNormal;
  in vec2 vUv;
  uniform vec3 uBase;
  uniform float uPower;
  uniform float uSpecular;
  uniform float uEmission;
  uniform float uAlpha;
  uniform float uCutoff;
  uniform int uMask;
  uniform int uMode;
  out vec4 outColor;
  vec3 toSrgb(vec3 x) {
    vec3 low = 12.92 * x;
    vec3 high = 1.055 * pow(x, vec3(1.0 / 2.4)) - 0.055;
    return mix(high, low, lessThanEqual(x, vec3(0.0031308)));
  }
  void main() {
    float band = mod(floor(vUv.x * 8.0), 2.0);
    float coverage = uAlpha * mix(0.25, 1.0, band);
    if (uMask == 1 && coverage < uCutoff) discard;
    vec3 N = normalize(vNormal);
    // Hai mặt: xoay hướng normal của phía sau cho bài thí nghiệm.
    if (!gl_FrontFacing) N = -N;
    vec3 L = normalize(vec3(0.6, 0.8, 1.0));
    vec3 V = vec3(0.0, 0.0, 1.0);
    vec3 H = normalize(L + V);
    float ndl = max(dot(N, L), 0.0);
    float highlight = ndl > 0.0
      ? uSpecular * pow(max(dot(N, H), 0.0), uPower) : 0.0;
    float checker = mod(floor(vUv.x * 6.0) + floor(vUv.y * 6.0), 2.0);
    vec3 base = uBase * mix(0.65, 1.0, checker);
    vec3 linearColor;
    if (uMode == 1) linearColor = base;
    else if (uMode == 2) linearColor = N * 0.5 + 0.5;
    else linearColor = base * (0.12 + 0.7 * ndl)
                       + vec3(highlight) + uBase * uEmission;
    outColor = vec4(toSrgb(clamp(linearColor, 0.0, 1.0)), 1.0);
  }`;
  function compile(type, source) {
    const shader = gl.createShader(type);
    if (!shader) throw new Error('Không cấp phát được shader.');
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
      const message = gl.getShaderInfoLog(shader);
      gl.deleteShader(shader);
      throw new Error('Lỗi biên dịch shader: ' + message);
    }
    return shader;
  }
  const vs = compile(gl.VERTEX_SHADER, vertexSource);
  const fs = compile(gl.FRAGMENT_SHADER, fragmentSource);
  const program = gl.createProgram();
  if (!program) throw new Error('Không cấp phát được program.');
  gl.attachShader(program, vs);
  gl.attachShader(program, fs);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    throw new Error('Lỗi liên kết shader: ' + gl.getProgramInfoLog(program));
  }
  gl.deleteShader(vs);
  gl.deleteShader(fs);
  gl.useProgram(program);
  const names = ['uRotation', 'uClipScale', 'uBase', 'uPower', 'uSpecular',
    'uEmission', 'uAlpha', 'uCutoff', 'uMask', 'uMode'];
  const U = Object.fromEntries(names.map(n => [n, gl.getUniformLocation(program, n)]));
  if (Object.values(U).some(v => v === null)) {
    throw new Error('Thiếu uniform đang dùng trong shader.');
  }
  const vertices = [];
  function face(normal, corners) {
    const uv = [[0,0], [1,0], [1,1], [0,1]];
    for (const i of [0,1,2, 0,2,3]) {
      vertices.push(...corners[i], ...normal, ...uv[i]);
    }
  }
  // Các góc theo thứ tự CCW khi nhìn từ phía ngoài mỗi mặt.
  face([0,0,1],  [[-1,-1,1], [1,-1,1], [1,1,1], [-1,1,1]]);
  face([0,0,-1], [[1,-1,-1], [-1,-1,-1], [-1,1,-1], [1,1,-1]]);
  face([1,0,0],  [[1,-1,1], [1,-1,-1], [1,1,-1], [1,1,1]]);
  face([-1,0,0], [[-1,-1,-1], [-1,-1,1], [-1,1,1], [-1,1,-1]]);
  face([0,1,0],  [[-1,1,1], [1,1,1], [1,1,-1], [-1,1,-1]]);
  face([0,-1,0], [[-1,-1,-1], [1,-1,-1], [1,-1,1], [-1,-1,1]]);
  const planeStart = vertices.length / 8;
  face([0,0,1], [[-1,-1,0], [1,-1,0], [1,1,0], [-1,1,0]]);
  const vao = gl.createVertexArray();
  const buffer = gl.createBuffer();
  if (!vao || !buffer) throw new Error('Không cấp phát được buffer/VAO.');
  gl.bindVertexArray(vao);
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(vertices), gl.STATIC_DRAW);
  for (const [location, size, offset] of [[0,3,0], [1,3,12], [2,2,24]]) {
    gl.enableVertexAttribArray(location);
    gl.vertexAttribPointer(location, size, gl.FLOAT, false, 32, offset);
  }
  const srgbToLinear = c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  function inputColor() {
    const hex = $('color').value.slice(1);
    return [0,2,4].map(i => srgbToLinear(parseInt(hex.slice(i, i + 2), 16) / 255));
  }
  // Ma trận cột: R = Rx(tilt) * Ry(angle); chỉ quay, không scale/shear.
  function rotation(angle) {
    const c = Math.cos(angle), s = Math.sin(angle);
    const x = Math.cos(-0.35), y = Math.sin(-0.35);
    return new Float32Array([c, y*s, -x*s, 0, x, y, s, -y*c, x*c]);
  }
  gl.enable(gl.DEPTH_TEST);
  gl.depthFunc(gl.LESS);
  gl.frontFace(gl.CCW);
  gl.cullFace(gl.BACK);
  gl.disable(gl.BLEND);
  let angle = 0.45;
  let lastTime = null;
  let stopped = false;
  canvas.addEventListener('webglcontextlost', event => {
    event.preventDefault();
    stopped = true;
    info.textContent = 'Mất WebGL context. Tải lại trang để tạo lại tài nguyên.';
  });
  function frame(now) {
    if (stopped) return;
    const dt = lastTime === null ? 0 : Math.min(0.05, (now - lastTime) / 1000);
    lastTime = now;
    if (!$('pause').checked) angle += dt * 0.5;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(1, Math.round(canvas.clientWidth * dpr));
    const h = Math.max(1, Math.round(canvas.clientHeight * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    gl.viewport(0, 0, w, h);
    gl.depthMask(true);
    gl.clearColor(0.08, 0.10, 0.16, 1.0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    if ($('twoSides').checked) gl.disable(gl.CULL_FACE);
    else gl.enable(gl.CULL_FACE);
    const aspect = w / h;
    // Thu nhỏ theo chiều hẹp để hộp vẫn nằm trong canvas.
    gl.uniform2f(U.uClipScale, 0.48 * Math.min(1, 1/aspect),
                                  0.48 * Math.min(1, aspect));
    gl.uniformMatrix3fv(U.uRotation, false, rotation(angle));
    gl.uniform3fv(U.uBase, inputColor());
    gl.uniform1f(U.uPower, Number($('power').value));
    gl.uniform1f(U.uSpecular, Number($('specular').value));
    gl.uniform1f(U.uEmission, Number($('emission').value));
    gl.uniform1f(U.uAlpha, Number($('alpha').value));
    gl.uniform1f(U.uCutoff, Number($('cutoff').value));
    gl.uniform1i(U.uMask, $('mask').checked ? 1 : 0);
    gl.uniform1i(U.uMode, Number($('mode').value));
    gl.drawArrays(gl.TRIANGLES, $('shape').value === 'plane' ? planeStart : 0,
      $('shape').value === 'plane' ? 6 : 36);
    info.textContent = 'Số mũ: ' + $('power').value +
      ' | Alpha: ' + $('alpha').value + ' | Cutoff: ' + $('cutoff').value +
      ' | Không có blend, shadow map hoặc PBR trong demo này.';
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
} catch (error) {
  info.textContent = error.message;
  console.error(error);
}
</script>
</html>
```

### 8.2. Những chi tiết cần đọc trong mã

1. **Hai vị trí sử dụng phép quay:** `aPosition` và `aNormal` đều được quay để hướng bề mặt luôn theo hình học. Chỉ quay hình, không quay normal, sẽ tạo một thí nghiệm sai vì ánh sáng dùng một hướng không còn đại diện cho mặt thật.
2. **Không gian thống nhất:** normal sau quay và hướng đèn đều ở world space. Camera trực giao có hướng nhìn cố định nên `V = [0,0,1]`.
3. **Vertex interleaved:** mỗi đỉnh có tám số float: ba vị trí, ba normal, hai UV. Stride là `8 × 4 = 32` byte; offset lần lượt `0`, `12`, `24` byte. Một buffer nhỏ giúp theo dõi đồng thời ba attribute mà không cần quản lý nhiều nguồn dữ liệu; đây là lựa chọn dễ học, không phải kết luận interleaved luôn nhanh nhất.
4. **Màu có chuyển mã:** màu HTML được giải mã trên CPU; phép tính lit ở miền tuyến tính; đầu ra được mã hóa một lần trong fragment shader. Khi chuyển sang engine tự quản lý màu, không sao chép thêm hai bước chuyển mã một cách máy móc.
5. **Alpha mask không phải blend:** shader có thể `discard`, nhưng mọi fragment được giữ xuất alpha bằng `1`. Tắt mask thì thanh alpha không làm vật mờ đi, đúng với chế độ opaque mà demo chọn. Tách blend khỏi sản phẩm này giúp tránh trộn vấn đề sorting và miền màu của render target vào thí nghiệm ngưỡng mask.
6. **Phía sau tấm phẳng:** khi tắt culling, `gl_FrontFacing` giúp đổi hướng normal cho mặt sau trong mô hình đơn giản. Màu debug normal vì thế là normal sau xử lý hai mặt, không phải ảnh buffer normal gốc chưa sửa.
7. **Khung hình độc lập độ phân giải:** CSS quy định kích thước hiển thị, còn canvas buffer dùng kích thước pixel thật đã giới hạn DPR. Giới hạn DPR là lựa chọn hiệu năng của demo, không phải bắt buộc của WebGL.
8. **Lỗi không bị giấu:** mã kiểm tra compile và link status. Log shader hữu ích hơn phỏng đoán khi canvas trống; xem [MDN: getShaderInfoLog](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/getShaderInfoLog).

Hàm `rotation` dùng bố trí cột đúng với `uniformMatrix3fv(..., false, ...)`. Nếu thêm scale không đều, không tiếp tục dùng ma trận đó cho normal mà không sửa công thức. Trong demo, mặt hộp phẳng có normal hằng theo từng mặt nên highlight thay đổi theo cả mặt, không cho cảm giác mượt như quả cầu.

### 8.3. Chuỗi quan sát có kiểm soát

| Bước | Thao tác | Dự đoán cần kiểm tra |
|---|---|---|
| 1 | Chọn Hộp, Lit, tắt mask, emissive 0 | Các mặt có độ sáng khác nhau khi xoay |
| 2 | Chuyển Unlit, giữ mọi thứ khác | Hoa văn vẫn còn nhưng không tối/sáng theo đèn |
| 3 | Chuyển Normal thế giới | Màu mặt đổi theo hướng normal sau phép quay |
| 4 | Trở lại Lit, đặt độ mạnh highlight 0 | Chỉ còn màu khuếch tán và mức sáng nền giả lập |
| 5 | Tăng độ mạnh, đổi số mũ 8 sang 128 | Highlight trở nên chọn lọc góc hơn, không phải roughness PBR |
| 6 | Tăng emissive | Vật sáng hơn nhưng nền không nhận ánh sáng mới |
| 7 | Tắt mask, kéo alpha về 0 | Vật vẫn kín vì alpha không được dùng ở chế độ này |
| 8 | Bật mask, alpha 1, cutoff 0.5 | Các dải alpha 0.25 bị loại, các dải alpha 1 còn |
| 9 | Chọn Tấm phẳng, để xoay, tắt Hai mặt | Tấm biến mất khi quay mặt sau về camera |
| 10 | Bật Hai mặt | Tấm được vẽ từ phía sau; vùng sáng theo normal đã đảo |

Nếu không thấy thay đổi mong đợi, hãy ghi lại toàn bộ trạng thái điều khiển trước khi kết luận shader sai. Chẳng hạn ở chế độ normal, thay base color không làm đổi ảnh vì nhánh shader ấy chủ ý không dùng base color.

### 8.4. Nhánh lỗi và điều kiện nghiệm thu

Trang đạt mục tiêu khi cùng hình học đổi được giữa lit/unlit/normal, mask giữ đúng trường hợp bằng cutoff và trạng thái hai mặt thay đổi việc nhìn thấy phía sau tấm phẳng. Đây là tiêu chí quan sát cần chạy trên thiết bị thật, không phải kết quả được suy ra chỉ từ việc JavaScript không báo lỗi.

- **Không có WebGL 2:** `getContext` trả `null` thì nhánh `catch` ghi thông báo cụ thể vào `info`; không tiếp tục gọi API trên context rỗng. Đầu ra hợp lệ của nhánh này là thông báo thiếu hỗ trợ, không phải ảnh 3D.
- **Shader không biên dịch hoặc program không liên kết:** dừng thiết lập và đưa log vào thông báo; không cố vẽ bằng program lỗi. Khi sửa shader, sửa nguyên nhân trong log trước khi thử tăng độ sáng.
- **Mất context trong lúc chạy:** dừng vòng lặp và yêu cầu tải lại trang. Demo chưa xây hệ thống phục hồi buffer/program tự động, nên không được báo đã phục hồi chỉ vì bắt được sự kiện.
- **Đúng tại ngưỡng:** với alpha thấp `0.25`, cutoff `0.25` giữ dải thấp; cutoff `0.26` loại dải đó. Hai trường hợp chỉ khác ngưỡng giúp phân biệt lỗi điều kiện `<` với lỗi đèn hoặc màu.

## 9. Tổ chức vật liệu trong một nguyên mẫu game

### 9.1. Chia sẻ material và thay tham số cục bộ

Giả sử có 100 hộp cùng loại. Một material dùng chung giúp quản lý nhất quán. Nhưng nếu sửa màu trực tiếp trên material chia sẻ để làm sáng một hộp được chọn, mọi hộp có thể cùng đổi màu.

Thiết kế mong muốn thường là một trong các cách:

- Cùng shader và texture, dùng dữ liệu riêng theo instance cho trạng thái chọn.
- Dùng cơ chế override tham số theo đối tượng nếu engine hỗ trợ phù hợp.
- Tạo material riêng có chủ đích khi số lượng nhỏ và cần độc lập.

Không có kết luận chung rằng “clone luôn sai” hoặc “chia sẻ luôn tốt”. Điều cần kiểm tra là phạm vi thay đổi, số tài nguyên và tác động đến cách engine gộp lệnh vẽ.

### 9.2. Dữ liệu gameplay không nên bị suy ngược từ màu render

Một hộp có trạng thái `selected = true`; màu hiển thị được suy ra từ trạng thái đó. Đừng dùng phép so màu material với một mã hex để xác định logic tương tác. Màu có thể đổi vì theme, accessibility, damage effect hoặc nghệ thuật; trạng thái trò chơi phải có biểu diễn độc lập.

Tương tự, collider không tự co lại khi alpha mask đục lỗ trên mesh. Hình ảnh và vật lý là hai hệ thống. Nếu người chơi cần đi qua một khe thật, bạn phải thiết kế collision phù hợp chứ không chỉ làm một vùng ảnh trong suốt.

### 9.3. Một bảng quyết định nhỏ trước khi tạo material mới

| Nhu cầu | Điểm khởi đầu hợp lý | Cần kiểm tra thêm |
|---|---|---|
| Khối môi trường thông thường | Lit opaque | Normal, ánh sáng, màu tuyến tính |
| Biểu tượng không bị tối theo đèn | Unlit | Depth, kích thước đọc được, hậu kỳ |
| Tấm lá có lỗ cắt | Mask, có thể hai mặt | Cutoff, mipmap/biên, normal phía sau |
| Bóng mờ vị trí đặt đồ | Blend | Sorting, depth write, đọc được trên nền |
| Đèn chỉ dẫn sáng | Emissive hoặc unlit tùy ý đồ | Bloom riêng; đèn thật nếu cần chiếu sáng |
| Kim loại | PBR có môi trường phản xạ phù hợp | Roughness, metallic, exposure, màu đầu vào |

Đây là điểm xuất phát để thử nghiệm, không phải quy định mỹ thuật. Một game phong cách phẳng có thể dùng unlit cho phần lớn cảnh và vẫn mô tả chiều sâu bằng hình khối hoặc texture có chủ đích.

## 10. Kiểm tra toán học độc lập với trình duyệt

### 10.1. Chạy và đọc kết quả

Khối JavaScript sau tự chứa, không dùng DOM, không dùng thư viện, chạy được với Node.js hoặc console JavaScript. Nó kiểm tra chuyển mã, Lambert, ngưỡng mask, source-over trên nền đục và phép biến đổi normal minh họa. Đây là kiểm tra CPU cho công thức và quy ước, **không phải bằng chứng shader đã biên dịch hoặc ảnh đã render đúng trên GPU**.

```js
'use strict';
let checks = 0;
function assert(ok, message) {
  checks += 1;
  if (!ok) throw new Error(message);
}
function close(actual, expected, message, eps = 1e-6) {
  assert(Math.abs(actual - expected) <= eps, message);
}
function srgbToLinear(c) {
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}
function linearToSrgb(x) {
  return x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055;
}
function dot(a, b) {
  return a.reduce((sum, x, i) => sum + x * b[i], 0);
}
function normalize(v) {
  const n = Math.hypot(...v);
  if (!(n > 1e-12)) throw new Error('Không chuẩn hóa vector không.');
  return v.map(x => x / n);
}
function lambert(base, normal, toLight, ambient = 0.1, intensity = 0.8) {
  const ndl = Math.max(dot(normalize(normal), normalize(toLight)), 0);
  return base.map(x => x * (ambient + intensity * ndl));
}
function opaqueBackgroundOver(source, alpha, destination) {
  if (!Number.isFinite(alpha) || alpha < 0 || alpha > 1) {
    throw new RangeError('Alpha phải trong miền 0–1.');
  }
  return source.map((x, i) => x * alpha + destination[i] * (1 - alpha));
}
function maskKeeps(alpha, cutoff) {
  return alpha >= cutoff;
}
close(srgbToLinear(0), 0, 'Đen sRGB');
close(srgbToLinear(1), 1, 'Trắng sRGB');
close(srgbToLinear(0.5), 0.21404114048223255, 'Trung gian sRGB');
close(linearToSrgb(0.5), 0.7353569830524495, 'Nửa năng lượng');
for (let byte = 0; byte <= 255; byte += 1) {
  const c = byte / 255;
  close(linearToSrgb(srgbToLinear(c)), c, 'Round trip byte ' + byte);
}
const base = [0.2, 0.4, 0.8];
const n = [0, 0, 1];
const l = [Math.sqrt(3) / 2, 0, 0.5];
const halfLit = lambert(base, n, l);
[0.1, 0.2, 0.4].forEach((x, i) => close(halfLit[i], x, 'Lambert 60 độ'));
const backLit = lambert(base, n, [0, 0, -1]);
base.forEach((x, i) => close(backLit[i], x * 0.1, 'Không có ánh sáng âm'));
const source = [0.8, 0.2, 0.1];
const background = [0.1, 0.2, 0.6];
const blended = opaqueBackgroundOver(source, 0.25, background);
[0.275, 0.2, 0.475].forEach((x, i) => close(blended[i], x, 'Blend tuyến tính'));
for (let i = 0; i < 3; i += 1) {
  close(opaqueBackgroundOver(source, 0, background)[i], background[i], 'Alpha 0');
  close(opaqueBackgroundOver(source, 1, background)[i], source[i], 'Alpha 1');
}
assert(maskKeeps(0.5, 0.5), 'Bằng ngưỡng phải giữ');
assert(!maskKeeps(0.499, 0.5), 'Dưới ngưỡng phải loại');
assert(maskKeeps(0, 0), 'Cutoff 0 giữ cả alpha 0 theo quy ước mask');
const sourceFirst = opaqueBackgroundOver(source, 0.5, background);
const other = [0.1, 0.9, 0.2];
const orderA = opaqueBackgroundOver(other, 0.5, sourceFirst);
const orderB = opaqueBackgroundOver(source, 0.5,
  opaqueBackgroundOver(other, 0.5, background));
assert(orderA.some((x, i) => Math.abs(x - orderB[i]) > 1e-6),
  'Source-over nói chung phụ thuộc thứ tự');
const tangentScaled = [2, 1, 0];
const correctNormal = [0.5, -1, 0];
const wrongNormal = [2, -1, 0];
close(dot(tangentScaled, correctNormal), 0, 'Inverse-transpose giữ vuông góc');
assert(dot(tangentScaled, wrongNormal) !== 0, 'Scale normal như vị trí gây lỗi');
let zeroRejected = false;
try { normalize([0, 0, 0]); } catch { zeroRejected = true; }
assert(zeroRejected, 'Vector không phải bị từ chối');
let invalidAlphaRejected = false;
try { opaqueBackgroundOver(source, -0.1, background); }
catch { invalidAlphaRejected = true; }
assert(invalidAlphaRejected, 'Alpha sai miền phải bị từ chối');
console.log('PASS: ' + checks + ' kiểm tra CPU.');
console.log('Blend tuyến tính:', blended.map(x => Number(x.toFixed(3))));
```

Hàm blend chỉ nhận RGB nguồn chưa nhân alpha và nền đục; tên hàm cố ý nói rõ giới hạn. Mã không phải thư viện kiểm tra mọi kiểu texture hay mọi dữ liệu người dùng. Trong mã sản phẩm, bạn còn cần xác minh kích thước vector, giá trị hữu hạn và hợp đồng màu của nguồn dữ liệu.

### 10.2. Vì sao cần cả kiểm tra số lẫn quan sát ảnh?

Kiểm tra số bắt được sai dấu vector, ngưỡng alpha hoặc lỗi chuyển mã cơ bản. Quan sát ảnh mới giúp phát hiện winding ngược, binding attribute sai, màu ngoài dự kiến, mất context hoặc khác biệt thiết bị. Hai loại bằng chứng bổ sung nhau, không thay thế nhau.

Một ảnh “trông ổn” không chứng minh phép chuyển mã chỉ chạy một lần. Ngược lại, một phép blend CPU đúng không chứng minh render target của engine đang blend tuyến tính. Khi báo cáo lỗi, ghi rõ phần nào đã kiểm tra bằng số và phần nào đã nhìn trên thiết bị thực.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Toàn bộ vật đen; tăng mọi đèn để che lỗi | Thiếu đèn, base quá tối hoặc normal sai khiến công thức lit không nhận đóng góp mong đợi; tăng đèn có thể làm các vật đúng bị cháy sáng | Chuyển tạm unlit cùng màu. Nếu hiện màu, kiểm tra hướng normal và đèn; nếu vẫn đen, kiểm tra base và đường màu trước |
| Canvas trống nhưng bỏ qua log | Context thiếu, shader compile/link thất bại, viewport rỗng hoặc vật ngoài vùng nhìn đều có thể không tạo ảnh | Kiểm tra context, đọc shader/program log rồi kiểm tra kích thước viewport và tọa độ clip; sửa lỗi đầu tiên thay vì đổi material ngẫu nhiên |
| Vật chỉ hiện từ một phía; bật hai mặt cho toàn cảnh | Culling dùng winding, không dùng normal buffer để quyết định mặt trước; winding hoặc scale âm sai có thể loại mặt cần thấy | Dùng một tấm CCW để thử, kiểm tra front-face và scale; sửa winding/asset. Chỉ chọn hai mặt nếu thực sự cần nhìn cả hai phía |
| Xoay vật nhưng ánh sáng bám kỳ lạ | Normal và đèn khác không gian, hoặc normal chưa được biến đổi/chuẩn hóa, khiến tích vô hướng không mô tả góc thật | Hiển thị normal sau biến đổi; đưa normal và đèn về cùng không gian, dùng inverse-transpose khi cần và chuẩn hóa trước tính sáng |
| Có texture nhưng màu bệt/tối; giải mã sRGB thêm lần nữa | Sai color space hoặc chuyển mã hai lần làm số màu không còn đúng với miền tính sáng | Thử màu hằng đã biết với ánh sáng cố định; ghi rõ bước giải mã đầu vào và mã hóa đầu ra, bỏ chuyển mã trùng thay vì bù bằng đèn |
| Roughness làm vật quá bóng | Đọc sai kênh map hoặc giải mã data map như sRGB làm thay đổi tham số phản xạ | Bỏ map, thử roughness hằng để đối chiếu; kiểm tra kênh theo hợp đồng asset, giữ data map ngoài chuyển mã màu |
| Alpha giảm nhưng không nhìn xuyên | Material vẫn opaque nên alpha không quyết định độ phủ; giá trị alpha tự nó không bật blending | Chọn mask nếu cần giữ/loại theo ngưỡng, hoặc blend nếu thật sự cần pha với nền; kiểm tra trạng thái render thay vì chỉ kéo alpha |
| Vật blend che mất vật phía sau | Depth write của lớp trong suốt có thể chặn lớp vẽ sau; thứ tự blend sai cũng cho màu sai | Vẽ opaque trước; với pipeline blend đơn giản giữ depth test, tắt depth write cho lớp blend và sắp xa tới gần; phục hồi depth write trước clear/khung sau |
| Emissive sáng nhưng sàn không sáng | Emissive, bloom và cơ chế góp sáng vào cảnh là ba việc khác nhau; thêm màu phát sáng không tạo đèn lân cận | Thử nguồn đèn riêng để xác nhận khác biệt. Nếu cần chiếu sàn, cấu hình đèn/bake/GI tương ứng; chỉ thêm bloom khi muốn quầng ảnh |
| Tất cả bản sao đều đổi màu | Sửa một material dùng chung làm mọi đối tượng tham chiếu nó nhận thay đổi | Kiểm tra identity material; dùng dữ liệu instance, override theo đối tượng hoặc material riêng có chủ đích, giữ trạng thái chọn riêng khỏi RGB |

**Quy trình năm bước:**

1. Ghi lại hình học, material, đèn, camera và trạng thái hiện tại.
2. Thay bằng một material unlit đơn giản để tách lỗi hình học khỏi chiếu sáng.
3. Bật debug normal/UV nếu cần, mỗi lần chỉ thay một yếu tố.
4. Khôi phục mô hình lit, lần lượt thêm texture và các tính năng.
5. So sánh cùng cảnh, cùng camera và cùng exposure; giữ lại trường hợp lỗi tối thiểu.

Đừng tăng mọi tham số sáng cùng lúc để che một lỗi normal hoặc color space. Cách đó có thể làm một góc nhìn trông đỡ sai nhưng khiến các cảnh còn lại khó sửa hơn.

## 11. Hiệu năng: chi phí nằm ở đâu?

Một material không chỉ có giá “số lượng file”. Các yếu tố đáng quan sát gồm:

- **Số lần chuyển trạng thái và lệnh vẽ:** nhiều nhóm vật liệu hoặc biến thể có thể tăng chi phí điều phối.
- **Công việc fragment:** một bề mặt phủ phần lớn màn hình có thể đắt hơn nhiều vật nhỏ, dù ít tam giác.
- **Lấy mẫu texture và băng thông:** ảnh lớn, nhiều map và cách lọc làm thay đổi chi phí.
- **Overdraw:** nhiều lớp cùng phủ một vùng ảnh; vật blend hoặc hiệu ứng lớp mỏng thường cần chú ý.
- **Biến thể shader:** tổ hợp tính năng có thể tạo nhiều chương trình cần biên dịch/lưu trữ.
- **Tài nguyên tạo mới:** tạo material/texture liên tục trong update có thể gây giật hoặc tăng bộ nhớ.

Không suy ra mức FPS cụ thể chỉ từ số map hoặc số phép nhân trong shader. Hãy đo trên thiết bị mục tiêu và cảnh đại diện. Một thay đổi có lợi trên GPU này có thể không đáng kể trên GPU khác.

Trong nguyên mẫu, ưu tiên tính đúng và khả năng đọc của người chơi; sau đó lập cảnh đo có kiểm soát. Ví dụ giảm DPR trong demo sẽ giảm số mẫu ảnh phải xử lý, nhưng cũng giảm độ sắc nét. Đó là một đánh đổi nhìn thấy được, không phải tối ưu miễn phí.

Đừng dùng `getError`, đọc ngược pixel hay biên dịch lại shader mỗi khung hình để làm “bảng kiểm tra thường trực” mà chưa cân nhắc chi phí. Log trạng thái hữu ích ở chế độ phát triển, còn đường chạy thường xuyên nên được thiết kế gọn.

## Bài thực hành

Làm theo thứ tự từ phân loại, tính toán tới chẩn đoán và thiết kế tổng hợp. Mỗi bài có dữ kiện riêng; nộp kết quả bằng bảng, phép tính hoặc mô tả thiết kế theo yêu cầu, không cần kết quả của bài trước.

### Bài 1. Phân loại trách nhiệm

Một hộp có sáu mặt, hoa văn xanh trắng, không nhận sáng nhưng vẫn bị tường che. Hãy phân loại bốn quyết định sau vào mesh, dữ liệu bề mặt, shader hoặc trạng thái kết xuất:

1. Vị trí tám góc hình học và các tam giác.
2. Hoa văn theo UV.
3. Không tính `dot(N,L)` khi ra màu.
4. Không vẽ đè lên tường gần camera hơn.

### Bài 2. Tính sáng bằng tay

Dùng công thức ở phần 4.2 với `B = [0.6,0.3,0.1]`, `a = 0.2`, `K = [0.5,0.5,0.5]`, `dot(N,L) = 0.4`. Tính RGB tuyến tính. Nếu normal quay ngược để tích vô hướng bằng `-0.4`, màu còn lại là gì? Có được gửi thẳng các kết quả đó thành mã sRGB không?

### Bài 3. Alpha và điều kiện biên

Một dải ảnh có alpha `[0,0.25,0.5,1]`. Với mask cutoff `0.5`, những phần nào được giữ? Với cutoff `0`, điều gì xảy ra? Tại sao kéo alpha xuống `0` nhưng material opaque vẫn có thể hiện kín?

### Bài 4. Chứng minh blend không giao hoán

Lấy nền đen đục, nguồn đỏ `[1,0,0]` alpha `0.5`, nguồn xanh lam `[0,0,1]` alpha `0.5`. Tính kết quả khi đỏ trước rồi xanh, sau đó đổi thứ tự. Tất cả số liệu ở miền tuyến tính. Giải thích liên hệ với sắp xếp vật trong suốt.

### Bài 5. Tìm lỗi trong quy trình màu

Một ảnh roughness chứa giá trị `0.5`, nhưng người lập trình đánh dấu nó là sRGB rồi tự giải mã tiếp trong shader. Một ảnh màu nền đã được engine giải mã tự động cũng bị giải mã lần nữa. Hai lỗi này giống nhau ở điểm nào và khác nhau ở hợp đồng dữ liệu nào? Đề xuất cách sửa không phụ thuộc việc tăng/giảm đèn.

### Bài 6. Thí nghiệm có ghi chép

Chạy demo với tấm phẳng. Hoàn thành một bảng gồm cấu hình, dự đoán, quan sát và giải thích cho ba trường hợp:

- Lit so với unlit khi mặt phẳng xoay.
- Culling bật so với hai mặt.
- Mask cutoff `0.25`, alpha `1`, so với cutoff `0.26`, alpha `1`.

Ghi rõ điều gì chưa kiểm chứng nếu thiết bị không tạo được WebGL 2. Không thay quan sát bằng kết luận đoán trước.

### Bài 7. Đổi màu không đổi logic

Có ba vật phẩm ID `101`, `102`, `103` dùng chung material, màu mặc định `#808080`; chỉ ID `102` đang được chọn và phải hiện màu `#00ff88`. Hãy viết dữ liệu trạng thái chọn cùng bảng đầu ra `{id, selected, displayColor}` cho đủ ba vật, rồi mô tả cách truyền tham số riêng tới bộ hiển thị mà không suy trạng thái gameplay từ RGB. Nêu một rủi ro của việc sửa trực tiếp màu material dùng chung.

### Bài 8. Chọn vật liệu cho một khu vực nhỏ

Bạn có tường gạch, bảng hướng dẫn sáng, tấm lưới có lỗ và bóng mờ vị trí đặt hộp. Chọn chế độ lit/unlit và opaque/mask/blend cho từng vật. Với lựa chọn khác hợp lý, mô tả mục tiêu mỹ thuật khiến bạn chọn như vậy. Chỉ ra phần nào cần nguồn sáng riêng, phần nào cần kiểm tra thứ tự vẽ và phần nào có thể cần collision riêng.

## Đáp án bài thực hành

<details>
<summary>Mở đáp án sau khi hoàn thành tám bài thực hành</summary>

### Bài 1

1 thuộc mesh. 2 là dữ liệu bề mặt, có thể từ texture hoặc công thức thủ tục được shader đọc/tính. 3 là lựa chọn shader unlit. 4 là depth test và cấu trúc kết xuất phù hợp. Vật unlit vẫn có thể bị che bình thường.

### Bài 2

Hệ số là `0.2 + 0.5 × 0.4 = 0.4`. Màu trực diện là `[0.24,0.12,0.04]`. Khi tích vô hướng âm, thành phần trực tiếp bị chặn về không, chỉ còn `[0.12,0.06,0.02]`. Đây là RGB tuyến tính; muốn hiển thị theo sRGB phải đi qua bước chuyển mã phù hợp của pipeline, không chuyển tùy tiện hai lần.

### Bài 3

Cutoff `0.5` giữ alpha `0.5` và `1`; loại `0` và `0.25`. Cutoff `0` giữ cả bốn theo điều kiện `>=`. Mask không pha màu với nền. Opaque bỏ qua alpha đối với độ phủ, nên số alpha bằng không không bắt buộc làm bề mặt biến mất.

### Bài 4

Đỏ trước tạo `[0.5,0,0]`; xanh sau tạo `[0.25,0,0.5]`. Xanh trước rồi đỏ cho `[0.5,0,0.25]`. Hai kết quả khác nhau nên không thể đổi thứ tự vẽ tùy ý. Với vật giao cắt, sắp theo tâm vật cũng chưa đủ bảo đảm thứ tự chính xác cho từng mẫu ảnh.

### Bài 5

Cả hai lỗi đều áp dụng chuyển mã không đúng hợp đồng. Roughness là dữ liệu, không nên được giải mã sRGB ngay từ đầu. Màu nền có thể cần giải mã, nhưng chỉ đúng một lần tại bước đã quy định. Sửa nhãn texture và đường truyền màu; giữ ánh sáng cố định để so sánh. Tăng đèn không phục hồi ý nghĩa của dữ liệu đã bị biến đổi sai.

### Bài 6

Ở unlit, màu không đổi theo `dot(N,L)` nhưng hình chiếu và vùng mặt nhìn thấy vẫn thay đổi. Với culling mặt sau, tấm bị loại khi quay lưng; hai mặt giữ nó và shader đổi normal phía sau. Alpha dải thấp là `0.25`: cutoff `0.25` giữ dải này vì bằng ngưỡng; `0.26` loại nó. Ở góc gần cạnh, tấm rất mỏng trên màn hình nên cần quan sát thêm vài khung hình, không kết luận chỉ từ một ảnh.

### Bài 7

Một đầu ra hợp lệ là `selectedId = 102` cùng ba bản ghi `{id:101, selected:false, displayColor:"#808080"}`, `{id:102, selected:true, displayColor:"#00ff88"}`, `{id:103, selected:false, displayColor:"#808080"}`. Lưu trạng thái chọn bằng ID hoặc cờ độc lập. Bộ hiển thị đọc trạng thái rồi cấp màu/độ nhấn riêng theo instance, cơ chế override hoặc material riêng có chủ đích. Sửa trực tiếp material dùng chung có thể đổi cả ba vật. Không dùng màu đang xuất hiện trên màn hình làm nguồn sự thật cho trạng thái chọn.

### Bài 8

Một phương án: tường lit opaque; bảng dùng emissive lit hoặc unlit opaque theo ý đồ; lưới mask và cân nhắc hai mặt; bóng vị trí dùng blend. Bảng muốn chiếu sáng xung quanh cần cơ chế góp sáng riêng. Bóng blend cần kiểm tra depth/sorting. Lỗ trong ảnh lưới không tự tạo lỗ collider. Nếu phong cách game hoàn toàn phẳng, dùng unlit cho tường có thể hợp lý nhưng phải nói rõ mục tiêu.

</details>

## Câu hỏi tự kiểm tra

1. Hai material khác màu có bắt buộc dùng hai chương trình GPU khác nhau không? Vì sao cần phân biệt material với shader?
2. Vì sao normal có độ dài một ở ba đỉnh vẫn thường phải chuẩn hóa lại trong fragment shader?
3. Nếu tăng roughness mà đường viền quả cầu không đổi, đó có nhất thiết là lỗi không?
4. Vì sao số mũ highlight trong demo không thể được đặt tên là roughness PBR để dùng thay thế trực tiếp?
5. Vật unlit có bỏ qua depth test và culling một cách mặc định theo định nghĩa không?
6. Nếu shader đã nhân RGB với alpha mà vẫn dùng hệ số nguồn RGB là SRC_ALPHA, điều gì xảy ra với đóng góp màu nguồn?
7. Khi bộ kiểm tra CPU đều PASS nhưng trang báo lỗi compile shader, có được kết luận sản phẩm render đã đạt không? Bằng chứng nào còn thiếu?

<details>
<summary>Mở đáp án bảy câu hỏi tự kiểm tra</summary>

1. **Không bắt buộc.** Hai material có thể chỉ khác uniform màu nhưng chia sẻ cùng shader/program; material là bộ cấu hình, còn shader là chương trình tính toán. Một hệ thống material cũng có thể sinh nhiều biến thể program khi thay tính năng.
2. **Nội suy không bảo toàn độ dài vector.** Tổ hợp của các normal đơn vị có thể ngắn hơn một, nên cần chuẩn hóa để tích vô hướng chỉ phản ánh góc, không bị độ dài làm sai độ sáng; normal suy biến cần xử lý dữ liệu/nhánh dự phòng.
3. **Không nhất thiết.** Roughness thay cách phân tán phản xạ chứ không đổi vị trí đỉnh, nên silhouette giữ nguyên là điều bình thường. Muốn thay đường viền phải dùng hình học hoặc kỹ thuật biến dạng phù hợp.
4. **Hai tham số thuộc hai mô hình khác nhau.** Demo dùng lũy thừa Blinn–Phong để minh họa highlight, không triển khai metallic–roughness PBR hay ánh xạ tương đương phổ quát; đổi nhãn sẽ gán ý nghĩa vật lý và quy ước dữ liệu mà mã không thực hiện.
5. **Không.** Unlit mô tả việc không tính phản xạ từ đèn theo mô hình lit, không tắt các kiểm tra khả kiến. Một đối tượng unlit vẫn có thể bị tường che hoặc bị loại mặt sau theo trạng thái render.
6. **Đóng góp nguồn bị nhân alpha thêm lần nữa.** Với RGB đã là Cs × a, dùng tiếp SRC_ALPHA tạo Cs × a², thường làm biên tối/sai. Với source-over premultiplied phù hợp, hệ số RGB nguồn thường là ONE; còn cần thống nhất cả dữ liệu, alpha đầu ra và pipeline.
7. **Chưa đạt phần render.** PASS CPU chỉ kiểm chứng các công thức chạy trên CPU, không biên dịch GLSL. Cần xử lý log compile/link và chạy quan sát ảnh trên WebGL 2/thiết bị mục tiêu; không được biến kết quả mock hoặc tính số thành bằng chứng GPU.

</details>

## Checklist trước khi xuất bản

- [ ] Phân loại được mesh, dữ liệu vật liệu, shader và trạng thái kết xuất trong ít nhất một đối tượng của cảnh.
- [ ] Ghi nhãn từng đầu vào là màu sRGB, RGB tuyến tính hay data map; xác nhận không giải mã/mã hóa màu hai lần.
- [ ] Kiểm tra normal, hướng tới đèn và hướng tới camera đều trong cùng không gian của công thức chiếu sáng.
- [ ] Chuẩn hóa normal sau nội suy và thử nhánh dữ liệu normal bằng không hoặc biến đổi suy biến ở nơi tiếp nhận dữ liệu.
- [ ] Ghi rõ mô hình của tham số highlight; không đặt tên số mũ Blinn–Phong thành roughness PBR.
- [ ] Thử emissive khi tắt nguồn đèn lân cận để tách màu phát sáng khỏi bloom và cơ chế góp sáng vào cảnh.
- [ ] Chọn opaque/mask/blend theo yêu cầu bề mặt; thử alpha bằng cutoff, alpha 0 và alpha 1 cho chế độ đã chọn.
- [ ] Kiểm tra riêng depth test, depth write và culling; với lớp blend, xác nhận thứ tự vẽ và phục hồi trạng thái trước khung sau.
- [ ] Đổi tham số một vật dùng chung material và xác nhận phạm vi ảnh hưởng đúng với thiết kế instance/override.
- [ ] Giữ trạng thái gameplay và collision độc lập với màu/alpha render; thử trường hợp lưới nhìn xuyên nhưng collider còn kín.
- [ ] Lưu bằng chứng CPU và quan sát GPU ở hai mục riêng; ghi rõ thiết bị, lỗi context và phần chưa chạy thay vì coi CPU PASS là đủ.
- [ ] Đo chi phí với cảnh đại diện trên thiết bị mục tiêu; ghi cả thay đổi chất lượng khi giảm DPR hoặc tính năng shader.

## Ghi nhớ

**Kết luận:** vật liệu là một hợp đồng giữa dữ liệu, công thức và quy tắc kết xuất. Khi tách chúng rõ ràng, bạn có thể làm cho hình ảnh phục vụ trải nghiệm chơi, tìm lỗi nhanh hơn và tinh chỉnh chất lượng mà không làm rối logic của trò chơi.

## Tài liệu tham khảo

Các liên kết dưới đây giúp kiểm tra quy ước và API; mã, tình huống, phép tính, bài tập và trình tự thí nghiệm trong bài là ví dụ tự xây dựng, không yêu cầu sao chép một dự án của thư viện.

1. [MDN: GLSL shaders](https://developer.mozilla.org/en-US/docs/Games/Techniques/3D_on_the_web/GLSL_Shaders) — vai trò vertex/fragment shader; chú ý một số ví dụ minh họa dùng cú pháp WebGL 1.
2. [MDN: WebGLProgram](https://developer.mozilla.org/en-US/docs/Web/API/WebGLProgram) — liên kết shader thành chương trình sử dụng bởi WebGL.
3. [MDN: getShaderInfoLog](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/getShaderInfoLog) — lấy thông tin biên dịch để chẩn đoán lỗi shader.
4. [Khronos: glTF 2.0 Materials](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materials) — hợp đồng vật liệu khi trao đổi asset, không phải cam kết mọi engine có hình ảnh giống nhau.
5. [Khronos: schema metallic–roughness](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/schema/material.pbrMetallicRoughness.schema.json) — hệ số và cách dùng texture của workflow này.
6. [Khronos: schema material](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/schema/material.schema.json) — alpha mode, cutoff, hai mặt và các tham chiếu texture.
7. [three.js: Color Management](https://threejs.org/manual/pages/color-management.html) — phân biệt màu đầu vào, miền làm việc và đầu ra trong một engine cụ thể.
8. [MDN: blendFuncSeparate](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/blendFuncSeparate), [depthMask](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/depthMask), [cullFace](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/cullFace) — ba nhóm trạng thái độc lập thường bị nhầm với nhau.
