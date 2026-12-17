# Tọa độ UV, texture và lấy mẫu bề mặt

> **Trọng tâm bài học:** Theo dõi đường đi từ UV gắn với đỉnh, qua nội suy phối cảnh đến texel và màu fragment để phân biệt lỗi bản trải với lỗi lấy mẫu. **Nguyên tắc cốt lõi:** Chọn wrap, bộ lọc, mipmap và không gian màu theo ý nghĩa dữ liệu cùng kích thước ảnh chiếu; tăng độ phân giải texture không tự sửa được UV sai hoặc aliasing.

## Mục tiêu học tập

- Phân biệt tọa độ không gian, UV, texel, pixel và sampler.
- Giải thích vì sao một vị trí hình học có thể cần nhiều đỉnh ở đường nối UV.
- Tính tâm texel, lấy mẫu nearest và bilinear, kể cả ở biên ảnh và với UV âm.
- Chọn wrapping, bộ lọc phóng to, bộ lọc thu nhỏ và mipmap theo tình huống.
- Nhận biết vấn đề UV kéo giãn, texture bị lật, thiếu mipmap, chảy màu atlas và sai không gian màu.
- Xây dựng thí nghiệm nhỏ có đầu vào, quan sát và tiêu chí kiểm chứng rõ ràng trước khi mang texture vào cảnh trò chơi lớn.

## 1. Bối cảnh và phạm vi học tập

Một mặt phẳng chỉ gồm hai tam giác vẫn có thể trông như sàn gạch, giấy vẽ hoặc bảng chỉ dẫn. Hình học quyết định bề mặt nằm ở đâu; **UV quyết định mỗi điểm trên bề mặt đọc dữ liệu ở đâu**; texture chứa dữ liệu; bộ lấy mẫu quyết định cách đọc dữ liệu ấy khi ảnh được phóng to, thu nhỏ và nhìn xiên. Nhầm lẫn bốn trách nhiệm này thường dẫn đến cách sửa sai: tăng độ phân giải ảnh để chữa UV kéo giãn, tăng số tam giác để chữa nhấp nháy texture, hoặc đổi ánh sáng để chữa nhập sai không gian màu.

Bài học dùng một nền gạch trong nguyên mẫu trò chơi làm tình huống xuyên suốt. Các phép tính độc lập với engine; phần thực hành dùng JavaScript và WebGL 2 để quan sát trực tiếp đường đi từ UV đến màu fragment. Không cần mô hình tải ngoài, thư viện đồ họa hay ảnh trên mạng.

Bạn nên biết tam giác và thuộc tính đỉnh, nội suy tuyến tính, phép chiếu phối cảnh, mảng JavaScript và cấu trúc vertex shader/fragment shader. Nếu chưa dùng shader, vẫn có thể chạy phần lấy mẫu CPU trước để hiểu phép toán.

**Phạm vi:** UV hai chiều và texture 2D trên lưới 3D. Bài không triển khai hệ vật liệu PBR hoàn chỉnh, unwrap tự động, virtual texturing hay trình nạp glTF. Các khái niệm đó chỉ được nhắc khi cần làm rõ quyết định nhập và lấy mẫu.

## 2. Từ tam giác đến dữ liệu bề mặt

```mermaid
flowchart LR
    A["Đỉnh: vị trí và UV"] --> B["Vertex shader và phép chiếu"]
    B --> C["Raster hóa tam giác"]
    C --> D["Nội suy UV tại fragment"]
    D --> E["Biến đổi UV của vật liệu"]
    E --> F["Sampler: wrap, filter, LOD"]
    T["Texture và các mức mip"] --> F
    F --> G["Dữ liệu bề mặt"]
    G --> H["Shader vật liệu và màu đầu ra"]
```

Sơ đồ là mô hình tư duy, không phải lời khẳng định GPU thực thi từng hộp theo một lịch tuần tự. Nhiều fragment được xử lý song song; phép lấy mẫu và chọn mức chi tiết còn phụ thuộc các fragment lân cận.

### 2.1. Năm thuật ngữ không nên dùng lẫn

| Thuật ngữ | Ý nghĩa | Ví dụ trên nền gạch |
|---|---|---|
| Vị trí 3D | Điểm trong không gian mô hình hoặc thế giới | Góc nền tại `(2, 0, -3)` mét |
| UV | Cặp số tham số hóa bề mặt, thường không có đơn vị | `(0.25, 0.75)` trên bản trải |
| Texel | Một phần tử của texture tại một mức mip | Một phần tử RGBA trong ảnh 256 × 256 |
| Pixel | Một phần tử ảnh đầu ra trên màn hình/render target | Một điểm trong canvas 1200 × 800 |
| Sampler | Quy tắc chọn và kết hợp dữ liệu texture | Repeat + trilinear + anisotropy tùy chọn |

Không có quan hệ cố định “một texel bằng một pixel”. Một pixel ở cuối hành lang có thể đại diện hàng trăm texel; một texel sát camera có thể phủ nhiều pixel. Đây là nguyên nhân phải có nhiều chiến lược lọc.

Một texture cũng không bắt buộc là ảnh màu. Nó có thể lưu độ nhám, chỉ số vật liệu, độ cao, hướng pháp tuyến hoặc mặt nạ pha trộn. Cùng bốn byte, ý nghĩa khác nhau kéo theo quy tắc giải mã và lọc khác nhau.

### 2.2. UV là thuộc tính bề mặt, không phải tọa độ màn hình

Với một mặt phẳng hình chữ nhật, có thể gán bốn góc:

| Góc | UV |
|---|---|
| A | `(0, 0)` |
| B | `(1, 0)` |
| C | `(0, 1)` |
| D | `(1, 1)` |

UV không thay đổi chỉ vì camera di chuyển. Camera làm thay đổi số pixel mà mặt phẳng chiếm và từ đó ảnh hưởng mức mip được lấy mẫu. Tương tự, dịch vật thể trong thế giới không tự làm texture trượt trên bề mặt nếu UV vẫn được gắn với đỉnh.

Miền `[0, 1]` là miền tham chiếu thuận tiện cho toàn bộ một ảnh, **không phải giới hạn bắt buộc của UV**. UV từ `0` đến `4` có thể tạo bốn lần lặp khi sampler dùng repeat. Nếu dùng clamp, cùng UV ấy sẽ kéo màu mép thay vì tạo bốn bản sao.

## 3. Bản trải UV, đường nối và nội suy

### 3.1. Vì sao tám góc hộp chưa đủ cho mọi thuộc tính?

Hộp có tám vị trí góc hình học. Tuy nhiên, nếu sáu mặt dùng sáu miền UV độc lập, một góc nằm trên ba mặt có thể cần ba UV khác nhau. Trong lưới đánh chỉ số thông thường, một chỉ số đỉnh chọn cả bộ thuộc tính: vị trí, pháp tuyến, UV và các thuộc tính khác. Không thể dùng cùng chỉ số mà lại yêu cầu UV khác nhau cho hai tam giác.

Giải pháp là tách bản ghi đỉnh ở đường nối. Các bản ghi có thể có cùng vị trí nhưng khác UV; với hộp có pháp tuyến phẳng theo từng mặt, cấu trúc 24 bản ghi, mỗi mặt bốn bản ghi, rất dễ hiểu. Không nên suy ra rằng mọi hộp luôn phải có đúng 24 đỉnh: số bản ghi phụ thuộc cách chia sẻ thuộc tính và cách dựng lưới.

**Đường nối UV không nhất thiết tạo khe hở hình học.** Khe nhìn thấy thường do màu hai phía không khớp, mipmap chảy màu, pháp tuyến/tangent không liên tục như dự kiến hoặc sai số xử lý tài sản. Hãy tách các giả thuyết đó khi chẩn đoán.

### 3.2. Nội suy trong tam giác

Với trọng số barycentric `a + b + c = 1`, nếu không xét phối cảnh, UV được nội suy:

```text
uv = a × uvA + b × uvB + c × uvC
```

Khi phép chiếu phối cảnh làm các đỉnh có `w` khác nhau, dùng trọng số tuyến tính trên màn hình trực tiếp cho UV sẽ làm texture biến dạng. Dạng nội suy có hiệu chỉnh phối cảnh là:

```text
uv = (a × uvA / wA + b × uvB / wB + c × uvC / wC)
     / (a / wA + b / wB + c / wC)
```

Ở đây `a, b, c` được tính trong tam giác sau phép chiếu, còn `wA, wB, wC` là thành phần clip-space `w`. Công thức áp dụng cho cả hai thành phần `u` và `v`. Các varying floating-point thông thường trong ví dụ GLSL ES của bài dùng nội suy phối cảnh mặc định; không cần tự chia UV cho `w` trong vertex shader rồi quên khôi phục.

Ví dụ một thành phần `uA = 0`, `uB = 1`, `uC = 0`, với `wA = 1`, `wB = 2`, `wC = 2` và `a = b = c = 1/3`:

```text
u tuyến tính màn hình = 1/3
u hiệu chỉnh          = (1/6) / (1/3 + 1/6 + 1/6) = 1/4
```

Khác biệt này hiện rõ trên nền gạch nằm xiên. Nó không phải lỗi bilinear, không chữa bằng tăng độ phân giải texture, và cũng không phải lý do để chia mặt phẳng thành hàng nghìn tam giác.

### 3.3. Nhận biết bản trải tốt bằng hình kiểm tra

Dùng ảnh lưới ô vuông, có số hoặc mũi tên chỉ hướng, trước khi dùng ảnh nghệ thuật. Quan sát ba loại lỗi riêng:

1. **Kéo giãn:** ô vuông trở thành hình chữ nhật dài ở vùng không có lý do nghệ thuật rõ ràng.
2. **Mật độ không nhất quán:** ô ở một bộ phận lớn gấp nhiều lần ô ở bộ phận khác cùng độ quan trọng.
3. **Hướng/đường nối:** chữ bị soi gương, ảnh bị lật hoặc mẫu đứt bất ngờ tại đường nối.

Với bề mặt cong, không phải mọi méo dạng đều loại bỏ được. Mục tiêu là phân bố méo hợp lý, đặt đường nối vào vùng ít chú ý và giữ chi tiết quan trọng đủ rõ ở khoảng cách chơi thực tế.

## 4. Quy ước chiều ảnh và vị trí tâm texel

### 4.1. Chốt quy ước trước khi sửa ảnh bị lật

Đừng học quy tắc “UV luôn bắt đầu ở góc dưới trái” rồi áp dụng cho mọi định dạng. Cần phân biệt:

- Chiều tăng của UV trên lưới.
- Thứ tự hàng trong mảng ảnh hoặc ảnh được giải mã.
- Biến đổi trong trình nhập tài sản.
- Tùy chọn đảo ảnh khi upload và biến đổi UV trong shader.

Ví dụ, glTF quy định gốc tọa độ texture ở góc trên trái của ảnh. Điều đó không có nghĩa phải lật mọi ảnh glTF thêm lần nữa trong shader; trình nhập có thể đã xử lý đúng quy ước của renderer. Xem [đặc tả glTF, mục Texture Data](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#texture-data).

Trong các mảng thủ công của bài, **hàng dữ liệu đầu tiên là hàng được đọc gần `v = 0`**. Ta gọi hàng ấy là hàng 0, tránh gán nhãn “trên” hay “dưới” trước khi vẽ. Hai dải màu ở phần WebGL giúp kiểm tra chiều thật trên màn hình. Với `Uint8Array`, đừng trông đợi tùy chọn dành cho nguồn ảnh DOM sẽ sắp xếp lại hàng thay bạn; muốn đổi thứ tự hàng thì tự đổi dữ liệu hoặc UV ở đúng một nơi.

### 4.2. Mép ảnh không phải tâm texel

Texture có chiều rộng `W`, chiều cao `H`. Tâm phần tử cột `i`, hàng `j`, với chỉ số bắt đầu từ 0:

```text
u_center = (i + 0.5) / W
v_center = (j + 0.5) / H
```

Với ảnh 4 × 2, tâm các cột là `0.125, 0.375, 0.625, 0.875`; tâm các hàng là `0.25, 0.75`. `u = 0` là mép miền tham chiếu, không phải tâm cột 0. Một nửa texel theo U là `0.5 / W`, không phải hằng số `0.5` trong UV.

Khi đặt toàn bộ ảnh lên một mặt phẳng, dùng UV góc `(0,0)` đến `(1,1)` vẫn là cách đúng và thông dụng. Không cộng nửa texel vô điều kiện vào mọi UV. Dịch nửa texel chỉ có ý nghĩa khi bạn chủ động muốn trỏ vào tâm texel hoặc xây miền lấy mẫu cho một vùng con có điều kiện biên cụ thể.

## 5. Wrapping: điều gì xảy ra bên ngoài miền tham chiếu?

### 5.1. Ba hành vi thường dùng

| Chế độ | Trực giác | Mục đích phù hợp |
|---|---|---|
| Repeat | Lặp chu kỳ ảnh | Gạch, vải, đất nền liền mạch |
| Clamp to edge | Dùng giá trị ở mép khi ra ngoài | Ảnh bảng chỉ dẫn, một vùng mặt nạ độc lập |
| Mirrored repeat | Lặp nhưng đảo chiều sau mỗi ô | Một số họa tiết đối xứng, giảm cảm giác đứt mẫu |

Trong WebGL, hai chiều dùng tên tham số `TEXTURE_WRAP_S` và `TEXTURE_WRAP_T`, tương ứng U và V của ví dụ. Chế độ wrap là thuộc tính cách lấy mẫu, không tự sửa ảnh nguồn thành ảnh liền mạch. Repeat trên ảnh có hai mép lệch màu vẫn tạo đường nối.

Với repeat, phần lẻ toán học là:

```text
repeat(x) = x - floor(x)
repeat( 1.2) = 0.2
repeat(-0.2) = 0.8
```

Trong JavaScript, `-0.2 % 1` là `-0.2`, không phải `0.8`. Toán tử `%` là số dư, không tự trở thành phép modulo không âm.

### 5.2. Wrap ảnh hưởng các texel tham gia lọc

Với bilinear, một vị trí gần mép có thể kết hợp texel ở cả hai phía của mép. Repeat cần nối mép cuối với mép đầu; clamp cần lặp lại texel mép. Do đó mô phỏng CPU đáng tin cậy nên áp dụng quy tắc địa chỉ cho **từng chỉ số texel cần đọc**, không chỉ ép UV về `[0,1]` rồi truy cập mảng không kiểm tra.

Ví dụ ảnh một hàng gồm đỏ rồi xanh lá. Lấy mẫu tuyến tính tại đúng `u = 0` với repeat sẽ kết hợp texel cuối và đầu theo tỷ lệ một nửa. Với clamp, vị trí ấy trả màu texel đầu. Cả hai đúng theo hai hợp đồng lấy mẫu khác nhau.

## 6. Nearest, bilinear và giới hạn của từng cách

### 6.1. Nearest

Trong mô hình chuẩn hóa đơn giản, chọn cột và hàng chứa vị trí UV:

```text
i = floor(u × W)
j = floor(v × H)
```

Sau đó áp dụng chế độ địa chỉ cho `i, j`. Ở đúng ranh giới giữa hai vùng chọn, quy tắc ràng buộc có thể cần xem đặc tả API; các phép so sánh liên thiết bị nên tránh dùng một điểm hòa làm bằng chứng duy nhất. CPU của bài có quy tắc `floor` được xác định rõ để bài kiểm thử lặp lại được.

Nearest giữ khối texel rõ khi phóng to. Nó thích hợp cho một số phong cách pixel art hoặc dữ liệu rời rạc. Tuy nhiên, muốn pixel art ổn định còn phải xét tỷ lệ hiển thị, camera, bộ lọc của các bước hậu kỳ và vị trí sprite, không chỉ một tham số texture.

### 6.2. Bilinear

Đổi tọa độ sao cho số nguyên nằm ở tâm texel:

```text
x = u × W - 0.5       y = v × H - 0.5
x0 = floor(x)         y0 = floor(y)
a = x - x0            b = y - y0
```

Lấy bốn mẫu `C00, C10, C01, C11`, rồi:

```text
C = (1-a)(1-b)C00 + a(1-b)C10 + (1-a)bC01 + abC11
```

Các trọng số không âm và tổng bằng 1. Công thức áp dụng theo từng kênh dữ liệu phù hợp. Bilinear là tuyến tính theo từng trục, không phải lấy trung bình bốn texel với trọng số luôn bằng nhau. Chỉ ở chính giữa bốn tâm thì cả bốn trọng số mới cùng bằng `1/4`.

Với texture 2 × 2 có các hàng:

```text
hàng 0: đỏ (1,0,0)      xanh lá (0,1,0)
hàng 1: xanh dương      trắng (1,1,1)
         (0,0,1)
```

- Tại `(0.25, 0.25)`: đúng tâm texel đỏ, trả `(1,0,0)`.
- Tại `(0.50, 0.50)`: trả `(0.5,0.5,0.5)` trong không gian số đang nội suy.
- Tại `(0.375, 0.25)`: `a = 0.25`, `b = 0`, trả `(0.75,0.25,0)`.

Đây là phép nội suy dữ liệu, không phải tự động là phép trộn màu đúng về ánh sáng. Nếu các số là màu sRGB chưa giải mã, cần xử lý không gian màu như mục 9.

### 6.3. Vì sao bilinear vẫn nhấp nháy khi nhìn xa?

Bilinear ở một mức ảnh chỉ dùng lân cận nhỏ quanh vị trí đọc. Khi một pixel phủ một vùng lớn của ảnh nguồn, bốn mẫu không thể đại diện đầy đủ mọi đường gạch rất nhỏ trong vùng ấy. Camera dịch nhẹ làm các mẫu rơi vào những đường khác nhau; hình ảnh nhấp nháy hoặc xuất hiện mẫu giả. Đó là **aliasing**, không đơn giản là “texture chưa mượt”.

MSAA chủ yếu giải quyết lấy mẫu phủ hình học; nó không thay thế bộ lọc thu nhỏ texture cho họa tiết bên trong tam giác. Làm mờ ảnh gốc thật mạnh có thể giảm nhấp nháy nhưng đồng thời phá chi tiết khi nhìn gần. Mipmap giúp chọn mức chi tiết theo kích thước ảnh chiếu.

## 7. Mipmap, mức chi tiết và góc nhìn xiên

### 7.1. Chuỗi mip là các biểu diễn được lọc trước

Ví dụ texture 256 × 256 có chuỗi đầy đủ:

```text
L0: 256 × 256
L1: 128 × 128
L2:  64 × 64
...
L7:   2 × 2
L8:   1 × 1
```

Mỗi mức nhỏ hơn đại diện vùng lớn hơn của ảnh gốc. Với kích thước không phải lũy thừa hai, mỗi chiều thường giảm bằng phép chia hai lấy phần nguyên và chặn tối thiểu 1. Không nên coi mọi thuật toán tạo mip của mọi công cụ là phép lấy trung bình chính xác cùng một tập mẫu; dữ liệu pháp tuyến, alpha coverage và ảnh màu có thể cần quy trình chuyên biệt.

Mipmap không tăng thông tin và không làm ảnh gần sắc nét hơn. Nó cung cấp dữ liệu phù hợp để thu nhỏ. `generateMipmap` tạo các mức cho texture hiện đang bind; thay dữ liệu mức 0 về sau không tự cập nhật chuỗi đã sinh. Cần tạo lại hoặc cập nhật các mức liên quan. Xem [tài liệu API generateMipmap](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/generateMipmap).

### 7.2. Ước lượng mức mip từ footprint

Để có trực giác, xét UV thay đổi theo tọa độ pixel màn hình `x, y`. Hai vector biến đổi sang đơn vị texel:

```text
Dx = (W × du/dx, H × dv/dx)
Dy = (W × du/dy, H × dv/dy)
rho = max(length(Dx), length(Dy))
lambda ≈ log2(max(rho, epsilon))
```

`rho` gần 1 nghĩa là một pixel đi qua khoảng một texel; `rho = 8` gợi ý mip 3. Đây là mô hình ước lượng để suy luận, không phải cam kết mọi GPU chọn mip theo đúng biểu thức này trong mọi tình huống.

Ví dụ texture rộng 1024 lặp bốn lần trên bề ngang đang chiếm 256 pixel:

```text
số texel trải theo ngang = 1024 × 4 = 4096
texel trên pixel        = 4096 / 256 = 16
mức mip trực giác       = log2(16) = 4
```

Điểm quan trọng: thay UV tiling cũng thay footprint. Cùng khoảng cách camera, tăng số lần lặp có thể làm cần mip thấp chi tiết hơn, tức chỉ số mip lớn hơn.

### 7.3. Phân biệt bộ lọc phóng to và thu nhỏ

| Tên trong WebGL | Trong một mức | Giữa các mức |
|---|---|---|
| `NEAREST` | Chọn texel gần | Không dùng mip |
| `LINEAR` | Bilinear | Không dùng mip |
| `NEAREST_MIPMAP_NEAREST` | Nearest | Chọn một mip gần |
| `LINEAR_MIPMAP_NEAREST` | Bilinear | Chọn một mip gần |
| `NEAREST_MIPMAP_LINEAR` | Nearest | Nội suy hai mip |
| `LINEAR_MIPMAP_LINEAR` | Bilinear | Nội suy hai mip, thường gọi trilinear |

`TEXTURE_MAG_FILTER` chỉ nhận `NEAREST` hoặc `LINEAR`; các biến thể mip dùng cho `TEXTURE_MIN_FILTER`. Khi bộ lọc thu nhỏ yêu cầu mip, texture phải có các mức hợp lệ theo cấu hình. Thiếu mip không có nghĩa API sẽ tự tạo mip giúp. Đặt rõ tham số thay vì dựa vào mặc định. Danh sách và ý nghĩa các tham số có trong [tài liệu texParameter](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/texParameter).

### 7.4. Anisotropic filtering

Nền đường nhìn sát mặt đất có footprint dài theo một hướng nhưng hẹp theo hướng còn lại. Mipmap đẳng hướng có thể phải chọn mức quá mờ ở hướng hẹp để hạn chế aliasing ở hướng dài. Lọc bất đẳng hướng cải thiện trường hợp đó bằng cách khai thác hình dạng footprint; chất lượng và chi phí phụ thuộc GPU, driver và mức yêu cầu.

Trong WebGL, phải kiểm tra extension rồi giới hạn mức theo khả năng thiết bị:

```javascript
const ext = gl.getExtension("EXT_texture_filter_anisotropic");
if (ext) {
  const maximum = gl.getParameter(ext.MAX_TEXTURE_MAX_ANISOTROPY_EXT);
  gl.texParameterf(gl.TEXTURE_2D,
    ext.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(4, maximum));
}
```

Đoạn này giả định texture cần cấu hình đang được bind. Anisotropy không phải lý do bỏ mipmap và không chữa được UV hỏng. [Đặc tả extension của Khronos](https://registry.khronos.org/webgl/extensions/EXT_texture_filter_anisotropic/) mô tả các tham số truy vấn/cấu hình; không nên mặc định mọi thiết bị đều hỗ trợ mức 16.

## 8. Thực hành 1: bộ lấy mẫu CPU có kiểm thử

### 8.1. Hợp đồng của ví dụ

Chép nguyên khối dưới vào một tệp JavaScript và chạy bằng Node.js, không cần cài gói. Bộ lấy mẫu chỉ làm việc với texture RGBA8, một mức ảnh, giá trị kênh được chuẩn hóa về `[0,1]`. Không mô phỏng mip, giải mã sRGB, độ chính xác phần cứng, shader derivatives hay nén texture. Ta dùng nó để kiểm tra phép toán và quy tắc biên, không để thay GPU trong trò chơi.

Hàm trả về bốn kênh; `filter` là `nearest` hoặc `linear`; `wrap` áp dụng cùng chế độ cho cả U và V để ví dụ gọn. Bộ kiểm thử bao gồm mẫu có đáp án tính tay, UV âm, đường biên và bất biến chu kỳ. Quy tắc hòa của nearest trong ví dụ là `floor` như đã nêu.

```javascript
"use strict";

function makeSampler(width, height, rgba, wrap = "repeat") {
  if (!Number.isSafeInteger(width) || width < 1 ||
      !Number.isSafeInteger(height) || height < 1 ||
      !(rgba instanceof Uint8Array) || rgba.length !== width * height * 4) {
    throw new TypeError("Can kich thuoc nguyen duong va du lieu RGBA8 khop");
  }
  if (!["repeat", "clamp", "mirror"].includes(wrap)) {
    throw new RangeError("Wrap khong hop le");
  }
  // Giữ bản sao: thay mảng nguồn sau khi tạo không làm đổi hợp đồng mẫu.
  const data = rgba.slice();
  const mod = (i, n) => ((i % n) + n) % n;
  function address(i, n) {
    if (wrap === "clamp") return Math.max(0, Math.min(n - 1, i));
    if (wrap === "repeat") return mod(i, n);
    const k = mod(i, 2 * n);
    return k < n ? k : 2 * n - 1 - k;
  }
  function fetch(i, j) {
    const offset = 4 * (address(j, height) * width + address(i, width));
    return Array.from(data.subarray(offset, offset + 4), value => value / 255);
  }
  return function sample(u, v, filter = "linear") {
    if (!Number.isFinite(u) || !Number.isFinite(v) ||
        Math.abs(u * width) > Number.MAX_SAFE_INTEGER - 2 ||
        Math.abs(v * height) > Number.MAX_SAFE_INTEGER - 2) {
      throw new RangeError("UV khong huu han hoac vuot mien so hoc an toan");
    }
    if (filter === "nearest") return fetch(Math.floor(u * width), Math.floor(v * height));
    if (filter !== "linear") throw new RangeError("Filter khong hop le");
    const x = u * width - 0.5, y = v * height - 0.5;
    const i = Math.floor(x), j = Math.floor(y);
    const a = x - i, b = y - j;
    const c00 = fetch(i, j), c10 = fetch(i + 1, j);
    const c01 = fetch(i, j + 1), c11 = fetch(i + 1, j + 1);
    return c00.map((_, k) =>
      (1 - a) * (1 - b) * c00[k] + a * (1 - b) * c10[k] +
      (1 - a) * b * c01[k] + a * b * c11[k]);
  };
}

let checks = 0;
function near(actual, expected, label) {
  if (actual.length !== expected.length || actual.some((x, i) =>
      !Number.isFinite(x) || Math.abs(x - expected[i]) > 1e-10)) {
    throw new Error(`${label}: ${actual} != ${expected}`);
  }
  checks++;
}
function rejects(action, label) {
  let failed = false;
  try { action(); } catch { failed = true; }
  if (!failed) throw new Error(`Can tu choi: ${label}`);
  checks++;
}
const pixels = new Uint8Array([
  255, 0, 0, 255,    0, 255, 0, 255,
  0, 0, 255, 255,    255, 255, 255, 255
]);
const repeat = makeSampler(2, 2, pixels, "repeat");
const clamp = makeSampler(2, 2, pixels, "clamp");
const mirror = makeSampler(2, 2, pixels, "mirror");
near(repeat(0.25, 0.25), [1, 0, 0, 1], "tam do");
near(repeat(0.75, 0.25), [0, 1, 0, 1], "tam xanh la");
near(repeat(0.5, 0.5), [0.5, 0.5, 0.5, 1], "giua bon texel");
near(repeat(0.375, 0.25), [0.75, 0.25, 0, 1], "trong so khong deu");
near(repeat(0, 0.25), [0.5, 0.5, 0, 1], "loc qua mep repeat");
near(clamp(0, 0.25), [1, 0, 0, 1], "mep clamp");
near(clamp(-10, 10), [0, 0, 1, 1], "clamp hai truc");
near(repeat(-0.25, 0.25, "nearest"), [0, 1, 0, 1], "UV am repeat");
near(mirror(-0.25, 0.25, "nearest"), [1, 0, 0, 1], "UV am mirror");
near(repeat(1, 0.25, "nearest"), [1, 0, 0, 1], "u=1 repeat");
near(clamp(1, 0.25, "nearest"), [0, 1, 0, 1], "u=1 clamp");
near(mirror(1, 0.25), [0, 1, 0, 1], "u=1 mirror");

let seed = 20261217;
function random() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed / 4294967296;
}
for (const filter of ["nearest", "linear"]) {
  for (let n = 0; n < 1000; n++) {
    const u = random() * 6 - 3, v = random() * 6 - 3;
    near(repeat(u, v, filter), repeat(u + 3, v - 2, filter), "chu ky repeat");
    near(mirror(u, v, filter), mirror(u + 2, v - 4, filter), "chu ky mirror");
    near(mirror(u, v, filter), mirror(-u, -v, filter), "doi xung mirror");
  }
}
const single = makeSampler(1, 1, new Uint8Array([20, 40, 60, 255]), "mirror");
near(single(-7.2, 9.9), [20 / 255, 40 / 255, 60 / 255, 1], "anh 1x1");
rejects(() => repeat(NaN, 0), "NaN");
rejects(() => repeat(0, Infinity), "Infinity");
rejects(() => repeat(1e30, 0), "UV qua lon");
rejects(() => repeat(0, 0, "cubic"), "filter la");
rejects(() => makeSampler(0, 2, pixels), "kich thuoc 0");
rejects(() => makeSampler(2, 2, new Uint8Array(3)), "thieu kenh");
rejects(() => makeSampler(2, 2, pixels, "unknown"), "wrap la");
console.log(`PASS: ${checks} checks`);
```

Kết quả mong đợi: `PASS: 6020 checks`. Nếu khác, đọc nhãn kiểm thử lỗi đầu tiên thay vì sửa hàng loạt. Các phép dịch chu kỳ được so với dung sai vì số thực nhị phân không biểu diễn chính xác mọi UV thập phân.

### 8.2. Kiểm tra những gì mã này chưa chứng minh

Bộ kiểm thử xác nhận hành vi của mô hình CPU theo các giả định đã công bố. Nó không chứng minh trình duyệt biên dịch được shader, GPU tạo mip đẹp, renderer nhập đúng ảnh hoặc cảnh cuối đạt tốc độ khung hình mong muốn. Những việc đó cần phép thử trong môi trường thật. Tránh ghi “texture đã đúng hoàn toàn” chỉ vì một bộ test số học vượt qua.

## 9. Texture màu và texture dữ liệu: cùng số, khác ý nghĩa

### 9.1. Không gian màu là một phần của hợp đồng tài sản

Hai giá trị sRGB `0` và `1` không có giá trị trung bình ánh sáng bằng sRGB `0.5`. Giải mã về tuyến tính, lấy trung bình ánh sáng rồi mã hóa trở lại cho kết quả xấp xỉ sRGB `0.735`. Vì vậy, nhân ánh sáng hoặc xây bộ lọc ảnh màu bằng các giá trị sRGB chưa giải mã có thể làm vùng chuyển tiếp tối không đúng.

Đường đi tư duy cho màu bề mặt:

```text
màu mã hóa trong ảnh
  → giải mã theo không gian màu đã khai báo
  → lọc/tính toán màu trong miền phù hợp
  → shading và tổng hợp trong miền tuyến tính
  → mã hóa đầu ra theo render pipeline
```

Trong pipeline thực tế, phần cứng có thể đảm nhiệm giải mã khi đọc texture định dạng sRGB; bước đầu ra có thể do render target hoặc engine thực hiện. Không giải mã hai lần hoặc mã hóa hai lần. Cũng không thể suy định dạng GPU chỉ từ đuôi `.png`: PNG có thể chứa ảnh màu, normal map hoặc mask do nhóm phát triển quy ước.

| Nội dung | Cách diễn giải thường dùng | Lỗi cần tránh |
|---|---|---|
| Base color, màu phát sáng | RGB sRGB nếu tài sản được tạo theo quy ước đó | Đọc như tuyến tính rồi nhân ánh sáng trực tiếp |
| Roughness, metallic, occlusion | Dữ liệu tuyến tính | Bật giải mã sRGB làm thay số vật liệu |
| Tangent-space normal | Các thành phần vector được đóng gói | Coi là ảnh màu và giải mã gamma |
| ID vùng/vật liệu | Nhãn rời rạc | Bilinear sinh số nhãn không tồn tại |
| Alpha/mask | Giá trị alpha/dữ liệu theo hợp đồng | Áp dụng hàm truyền sRGB cho alpha |

Đây là quy tắc chọn theo ý nghĩa, không phải lời khẳng định mọi engine dùng chung cấu hình import. Chẳng hạn glTF quy định RGB base color theo sRGB, còn các kênh metallic/roughness và normal là dữ liệu tuyến tính; người viết loader phải tuân thủ đúng định dạng. Xem [glTF, mục Materials](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materials).

### 9.2. Mipmap phải giữ được ý nghĩa dữ liệu

- Với ảnh màu, cần quy trình tạo mip phù hợp với không gian màu.
- Với normal map, vector sau nội suy thường cần chuẩn hóa trong shader; quá trình tạo mip còn ảnh hưởng phân bố chi tiết và phản xạ. Không chỉ “làm mờ màu tím”.
- Với hàng rào/lá cây dùng alpha test, lấy trung bình alpha thông thường có thể làm thay đổi phần diện tích vượt ngưỡng cắt ở mip xa. Công cụ tạo mip có thể cần bảo toàn coverage theo ngưỡng sử dụng.
- Với atlas, quá trình giảm ảnh có thể trộn các ô vốn không cùng vật liệu.

Ví dụ thực hành WebGL phía dưới cố ý dùng **giá trị tuyến tính tự sinh trong `RGBA8`**, texture luôn đục, không có ánh sáng. Fragment shader mã hóa tuyến tính sang sRGB một lần cho canvas sRGB thông thường. Đây là một thí nghiệm được kiểm soát, không phải cấu hình nhập ảnh PNG nghệ thuật cho mọi renderer. Nếu thay bằng ảnh màu thật, phải xét nguồn ảnh, định dạng upload, color conversion của trình duyệt và pipeline đầu ra; không giữ nguyên mọi bước rồi hy vọng màu vẫn đúng.

### 9.3. Alpha và viền màu

Ảnh có texel hoàn toàn trong suốt vẫn có giá trị RGB. Bilinear có thể trộn RGB ấy vào vùng gần biên, tạo viền đen hoặc trắng nếu dữ liệu và quy tắc alpha không tương thích. Hai chiến lược thường gặp là:

1. Dùng alpha thẳng, mở rộng màu mép vật thể vào vùng trong suốt và blend đúng hợp đồng.
2. Dùng alpha nhân sẵn, lọc và blend theo hợp đồng premultiplied alpha nhất quán.

Không đổi riêng chế độ blend rồi mặc định mọi lỗi viền đã được giải quyết. Cần kiểm tra cả cách tạo ảnh, upload, tạo mip và xuất màu shader. Bài thực hành dùng alpha bằng 1 để không trộn vấn đề này vào phép thử UV.

## 10. Ví dụ hoàn chỉnh: phòng thử UV và bộ lọc trên nền 3D

### 10.1. Cách chạy và điều kiện

Tạo tệp HTML chứa toàn bộ mã dưới đây, mở bằng trình duyệt có WebGL 2. Không cần tải ảnh, module, thư viện hoặc gọi mạng. Nếu ngữ cảnh WebGL 2 không tạo được, chương trình hiện lỗi trong trang; cần kiểm tra trình duyệt, tăng tốc đồ họa và chính sách thiết bị, không đổi shader ngẫu nhiên.

Mặt nền là hai tam giác với cạnh xa nhỏ lại vì phối cảnh. Bạn có thể thay đổi số lần lặp, wrap, bộ lọc và chế độ hiển thị UV. Texture chẩn đoán có dải đỏ tại hàng 0, xanh dương ở hàng cuối và xanh lá tại cột 0. Những dải này **cố ý không liền mạch** để thấy hướng và biên ô; đừng lấy đường nối màu của ảnh chẩn đoán làm bằng chứng wrap bị lỗi.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<title>UV va lay mau tren nen 3D</title>
<style>
  body { font: 16px system-ui; margin: 16px; background: #20242a; color: white; }
  label { display: inline-block; margin: 6px 12px 6px 0; }
  canvas { display: block; width: 100%; height: 420px; background: #111; }
  #status { white-space: pre-wrap; }
</style>
<h1>UV, texture va bo loc</h1>
<label>Loc <select id="filter">
  <option value="nearest">Nearest, khong mip</option>
  <option value="linear">Bilinear, khong mip</option>
  <option value="mip" selected>Trilinear, co mip</option>
</select></label>
<label>Wrap <select id="wrap">
  <option value="repeat">Repeat</option>
  <option value="clamp">Clamp to edge</option>
  <option value="mirror">Mirrored repeat</option>
</select></label>
<label>So lan lap <input id="tiles" type="range" min="1" max="24" value="8"></label>
<label><input id="debug" type="checkbox"> Hien UV thay texture</label>
<label><input id="aniso" type="checkbox"> Anisotropy toi da 4</label>
<canvas id="view"></canvas>
<p id="status"></p>
<script>
"use strict";
const canvas = document.getElementById("view");
const status = document.getElementById("status");
try {
  const gl = canvas.getContext("webgl2", { alpha: false, antialias: false });
  if (!gl) throw new Error("Khong tao duoc WebGL 2");
  const vertexSource = `#version 300 es
  layout(location=0) in vec3 aPosition;
  layout(location=1) in vec2 aUV;
  uniform float uAspect;
  uniform float uTiles;
  out vec2 vUV;
  void main() {
    float f = 1.7320508;
    float n = 0.1;
    float zfar = 30.0;
    float zclip = (zfar + n) / (n - zfar) * aPosition.z
                + (2.0 * zfar * n) / (n - zfar);
    gl_Position = vec4(f * aPosition.x / uAspect,
                       f * aPosition.y, zclip, -aPosition.z);
    vUV = aUV * uTiles;
  }`;
  const fragmentSource = `#version 300 es
  precision highp float;
  in vec2 vUV;
  uniform sampler2D uImage;
  uniform int uDebug;
  out vec4 outColor;
  vec3 encodeSRGB(vec3 c) {
    vec3 low = 12.92 * c;
    vec3 high = 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055;
    return mix(high, low, lessThanEqual(c, vec3(0.0031308)));
  }
  void main() {
    vec3 c;
    if (uDebug == 1) c = vec3(fract(vUV), 0.2);
    else c = texture(uImage, vUV).rgb;
    outColor = vec4(encodeSRGB(clamp(c, 0.0, 1.0)), 1.0);
  }`;
  function compile(type, source) {
    const shader = gl.createShader(type);
    if (!shader) throw new Error("Khong tao duoc shader");
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
      const log = gl.getShaderInfoLog(shader);
      gl.deleteShader(shader);
      throw new Error(log || "Loi bien dich shader");
    }
    return shader;
  }
  const vs = compile(gl.VERTEX_SHADER, vertexSource);
  const fs = compile(gl.FRAGMENT_SHADER, fragmentSource);
  const program = gl.createProgram();
  if (!program) throw new Error("Khong tao duoc program");
  gl.attachShader(program, vs);
  gl.attachShader(program, fs);
  gl.linkProgram(program);
  gl.deleteShader(vs);
  gl.deleteShader(fs);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    throw new Error(gl.getProgramInfoLog(program) || "Loi link");
  }
  gl.useProgram(program);
  const vertices = new Float32Array([
    -2.2, -1.2, -2.2, 0, 0,
     2.2, -1.2, -2.2, 1, 0,
    -2.2,  1.2, -10,  0, 1,
     2.2,  1.2, -10,  1, 1
  ]);
  const vao = gl.createVertexArray();
  const vbo = gl.createBuffer();
  const ibo = gl.createBuffer();
  if (!vao || !vbo || !ibo) throw new Error("Khong tao duoc buffer/VAO");
  gl.bindVertexArray(vao);
  gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
  gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 20, 0);
  gl.enableVertexAttribArray(1);
  gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 20, 12);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,
    new Uint16Array([0, 1, 2, 2, 1, 3]), gl.STATIC_DRAW);

  const size = 256;
  const pixels = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const light = ((Math.floor(x / 16) + Math.floor(y / 16)) % 2) === 0;
      let c = light ? [210, 210, 210] : [25, 25, 25];
      if (y < 8) c = [220, 20, 20];
      if (y >= size - 8) c = [20, 20, 220];
      if (x < 8) c = [20, 220, 20];
      pixels.set([...c, 255], 4 * (y * size + x));
    }
  }
  const texture = gl.createTexture();
  if (!texture) throw new Error("Khong tao duoc texture");
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, size, size, 0,
                gl.RGBA, gl.UNSIGNED_BYTE, pixels);
  gl.generateMipmap(gl.TEXTURE_2D);
  gl.uniform1i(gl.getUniformLocation(program, "uImage"), 0);
  const uAspect = gl.getUniformLocation(program, "uAspect");
  const uTiles = gl.getUniformLocation(program, "uTiles");
  const uDebug = gl.getUniformLocation(program, "uDebug");
  const filter = document.getElementById("filter");
  const wrap = document.getElementById("wrap");
  const tiles = document.getElementById("tiles");
  const debug = document.getElementById("debug");
  const aniso = document.getElementById("aniso");
  const ext = gl.getExtension("EXT_texture_filter_anisotropic");
  const maxAniso = ext ? gl.getParameter(ext.MAX_TEXTURE_MAX_ANISOTROPY_EXT) : 1;
  aniso.disabled = !ext;
  function render() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const width = Math.max(1, Math.round(canvas.clientWidth * dpr));
    const height = Math.max(1, Math.round(canvas.clientHeight * dpr));
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    gl.viewport(0, 0, width, height);
    gl.bindTexture(gl.TEXTURE_2D, texture);
    const modes = {
      nearest: [gl.NEAREST, gl.NEAREST],
      linear: [gl.LINEAR, gl.LINEAR],
      mip: [gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR]
    };
    const [min, mag] = modes[filter.value];
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, min);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, mag);
    const wrapping = {
      repeat: gl.REPEAT, clamp: gl.CLAMP_TO_EDGE, mirror: gl.MIRRORED_REPEAT
    }[wrap.value];
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, wrapping);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, wrapping);
    if (ext) gl.texParameterf(gl.TEXTURE_2D, ext.TEXTURE_MAX_ANISOTROPY_EXT,
                              aniso.checked ? Math.min(4, maxAniso) : 1);
    gl.uniform1f(uAspect, width / height);
    gl.uniform1f(uTiles, Number(tiles.value));
    gl.uniform1i(uDebug, debug.checked ? 1 : 0);
    gl.clearColor(0.025, 0.025, 0.025, 1);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.drawElements(gl.TRIANGLES, 6, gl.UNSIGNED_SHORT, 0);
    const error = gl.getError();
    status.textContent = `Lap=${tiles.value}; ${width}x${height}; ` +
      `anisotropy=${ext ? "co" : "khong"}; GL error=${error}`;
  }
  for (const control of [filter, wrap, tiles, debug, aniso]) {
    control.addEventListener("input", render);
  }
  window.addEventListener("resize", render);
  render();
  window.addEventListener("beforeunload", () => {
    gl.deleteTexture(texture);
    gl.deleteBuffer(vbo);
    gl.deleteBuffer(ibo);
    gl.deleteVertexArray(vao);
    gl.deleteProgram(program);
  });
} catch (error) {
  status.textContent = String(error);
  console.error(error);
}
</script>
</html>
```

### 10.2. Phân tích thiết kế và trách nhiệm

- Mỗi đỉnh gồm năm số float: ba số vị trí, hai số UV. Stride là `5 × 4 = 20` byte, UV bắt đầu ở byte 12. Sai offset có thể tạo UV vô nghĩa dù mesh vẫn nhìn đúng.
- `gl_Position.w = -aPosition.z` làm cạnh xa nhỏ lại. Shader chuyển tiếp `aUV * uTiles`; GPU thực hiện nội suy phối cảnh.
- `uImage = 0` nghĩa là đọc **texture unit 0**, không phải truyền đối tượng texture hoặc hằng `gl.TEXTURE0` vào sampler uniform.
- `RGBA8` nhận các byte tự sinh được quy ước là dữ liệu tuyến tính trong thí nghiệm này. Các giá trị nhỏ/lớn của checker không đại diện một bộ ảnh nghệ thuật sRGB được nhập từ tệp.
- Mip được tạo một lần sau upload. Đổi bộ lọc chỉ đổi cách sử dụng chuỗi, không thay nội dung texture và không cần tạo mip lại.
- Nhánh debug hiển thị phần lẻ UV trước khi sampler hoạt động. Vì vậy đổi wrap không làm đổi ảnh debug; đây là điều có chủ đích. `fract` ở nhánh này chỉ để tô màu chẩn đoán, không được dùng để sửa UV trước lời gọi `texture`.
- Canvas dùng kích thước bộ đệm theo mật độ điểm ảnh có chặn tối đa 2; CSS và bộ đệm không nhất thiết có cùng số pixel. Đây là lý do phải đọc kích thước thật khi so sánh footprint.

Ví dụ chỉ có một mặt, không có vật thể che khuất và không bật chiều sâu hay blending. Nó cũng không xử lý phục hồi context sau khi GPU context bị mất. Không dùng nguyên mẫu nhỏ này làm kiến trúc renderer sản phẩm.

### 10.3. Quy trình quan sát có thể lặp lại

| Thao tác | Kỳ vọng hợp lý | Không nên kết luận |
|---|---|---|
| Bật hiển thị UV, tăng số lặp | Dải màu lặp dày hơn, bám ổn định lên nền | Màu debug đã kiểm chứng upload ảnh |
| Tắt debug, chọn nearest | Khối texel sắc ở gần; mẫu nhỏ dễ không ổn định ở xa | Nearest luôn nhanh nhất trên mọi GPU |
| Chuyển bilinear không mip | Chuyển tiếp texel gần mượt hơn; vùng xa vẫn có thể alias | Bilinear thay được mipmap |
| Chuyển trilinear | Vùng xa ổn định hơn nhưng có thể mờ | Mipmap tự khôi phục chi tiết thiếu |
| Chọn clamp khi số lặp lớn | Phần lớn mặt ngoài miền `[0,1]` kéo màu mép | Ảnh nguồn đã bị sửa |
| Chọn mirror | Hướng của ô kế bên đảo lại | Chữ/biểu tượng vẫn đọc cùng chiều |
| Bật anisotropy với trilinear | Có thể rõ hơn trên vùng nhìn xiên | Mọi máy cho cùng chất lượng và tốc độ |

Mã không có hoạt ảnh; muốn thấy độ nhấp nháy theo thay đổi phép chiếu, hãy thay đổi nhẹ kích thước cửa sổ hoặc số lần lặp, rồi so sánh cùng hai trạng thái. Chất lượng khác nhau còn phụ thuộc độ phân giải màn hình và khả năng phần cứng. Tiêu chí tối thiểu khi chạy là shader không báo lỗi, `GL error=0`, mặt nền xuất hiện và các điều khiển đổi đúng nhóm hành vi. Cần chạy thật trên trình duyệt để xác nhận những tiêu chí hiển thị đó; bộ kiểm thử CPU không thay được bước này.

### 10.4. Đầu ra nghiệm thu và nhánh ngoại lệ

**Sản phẩm đầu-cuối:** một trang HTML tự chứa, dựng lưới bốn đỉnh/hai tam giác, sinh texture RGBA8 256 × 256, tạo chuỗi mip và cho phép thay wrap, filter, số lần lặp cùng chế độ UV. Đầu vào mặc định là tám lần lặp, repeat và trilinear; đầu ra phải có nền phối cảnh, điều khiển hoạt động và dòng trạng thái ghi kích thước bộ đệm cùng lỗi GL. Không cần tệp ảnh bên ngoài nên lỗi mạng, CORS và loader chưa tham gia thí nghiệm.

Ba quyết định thiết kế cần giải thích khi bàn giao:

1. **Tách dữ liệu khỏi quy tắc đọc:** upload và sinh mip một lần; điều khiển chỉ đổi sampler/uniform. Nhờ vậy so sánh bộ lọc không vô tình so hai ảnh khác nhau hoặc đo cả chi phí upload lại.
2. **Dùng ảnh bất đối xứng có nhãn màu:** dải đỏ/xanh dương xác định chiều V, dải xanh lá xác định chiều U. Đường nối của ảnh này là dữ kiện chẩn đoán có chủ đích, không phải tiêu chí đánh giá ảnh lát liền mạch.
3. **Tách đường debug và đường lấy mẫu:** debug xuất màu từ UV, còn chế độ thường đọc texture. Nếu UV đúng nhưng ảnh sai, phạm vi điều tra chuyển sang upload/sampler/màu; không sửa lưới ngay lập tức.

**Ngoại lệ được xử lý:** không có WebGL 2 hoặc biên dịch/link thất bại thì nhánh `catch` hiện lý do, không giả báo thành công; không có extension anisotropy thì checkbox bị vô hiệu hóa và phép thử cơ sở vẫn chạy. Khi clamp với UV vượt 1, kéo dài màu mép là kết quả đúng. **Giới hạn còn lại:** mất context cần kiến trúc khôi phục riêng; kiểm tra cú pháp JavaScript không xác nhận shader đã biên dịch hoặc hình đã hiển thị trên GPU.

## 11. Mật độ texel và biến đổi UV

### 11.1. Tiling, offset và xoay không giao hoán

Biến đổi phổ biến:

```text
uv' = uv × scale + offset
```

Với `scale = (4,2)` và repeat, ảnh lặp bốn lần theo U, hai lần theo V trên một miền UV đơn vị. `offset = (0.25,0)` dịch vị trí đọc; cảm giác ảnh chuyển về hướng nào trên bề mặt là hệ quả của việc điểm bề mặt đọc địa chỉ mới, không phải ảnh nguồn đang di chuyển vật lý.

Nếu xoay quanh tâm ảnh `c = (0.5,0.5)`:

```text
uv' = R(theta) × (uv - c) + c
```

Xoay rồi scale không đều thường khác scale rồi xoay. Ghi rõ thứ tự trong công cụ và shader. Với `scale.x < 0`, ảnh bị soi gương theo U; điều đó có thể còn ảnh hưởng tangent basis nếu đang dùng normal map.

### 11.2. Đo mật độ thay vì đoán bằng kích thước tệp

Với một vùng bề mặt diện tích `A_world` mét vuông, diện tích bản trải chuẩn hóa `A_uv` và texture `W × H`, một ước lượng mật độ diện tích là:

```text
D ≈ sqrt((A_uv × W × H) / A_world)   texel/mét
```

Ví dụ vùng rộng 4 m² dùng một phần tư ảnh 1024 × 1024:

```text
D = sqrt(0.25 × 1024² / 4) = 256 texel/mét
```

Muốn 512 texel/mét cho cùng vùng và cùng ảnh, cần diện tích UV tương đương 1.0 thay vì 0.25, hoặc thay đổi giải pháp lưu trữ/tái sử dụng. Công thức là số đo tổng hợp; UV kéo giãn mạnh theo một hướng vẫn có thể cho cùng kết quả diện tích. Cần kiểm tra lưới ô vuông và mật độ từng hướng.

Tăng tiling tạo thêm lần lặp, không tạo thêm nội dung độc nhất. Hai cánh cửa có thể dùng cùng vùng texture nếu thiết kế cho phép; một nhãn đánh số riêng không thể giải quyết bằng lặp ảnh giống nhau. Bề mặt quan trọng ở gần camera thường cần ngân sách khác vật trang trí ở xa.

### 11.3. Nhiều bộ UV phục vụ nhiều hợp đồng

Một mesh có thể có UV0 cho base color lặp, UV1 cho lightmap không chồng lấn. “UV chồng lên nhau” có thể đúng khi các mặt dùng chung họa tiết, nhưng sai nếu dữ liệu ánh sáng cần lưu riêng cho từng vùng. Không phán chất lượng unwrap chỉ dựa vào tiêu chí cấm chồng lấn cho mọi loại map.

Nếu một vật liệu đọc texture bằng bộ UV khác với bộ mà họa sĩ xem trong công cụ, ảnh có thể trông như lỗi wrap dù sampler hoàn toàn đúng. Hãy ghi rõ map dùng UV set nào trong hợp đồng tài sản.

## 12. Texture atlas và chảy màu giữa các ô

Giả sử atlas rộng `A`, cao `B`; ô ảnh bắt đầu ở `(x0,y0)`, kích thước `w × h`. Với UV cục bộ `(s,t)` trong `[0,1]`, ánh xạ đến **mép vùng** là:

```text
u = (x0 + s × w) / A
v = (y0 + t × h) / B
```

Nếu mục tiêu là chỉ di chuyển giữa các tâm texel biên của ô tại mip 0:

```text
u = (x0 + 0.5 + s × (w - 1)) / A
v = (y0 + 0.5 + t × (h - 1)) / B
```

Công thức thứ hai không phải “bản sửa đúng tuyệt đối” cho mọi atlas. Nó thay đổi miền lấy mẫu và chỉ có ý nghĩa theo cách bạn muốn biểu diễn ô. Đặc biệt, inset nửa texel ở mip 0 không tự bảo vệ được mọi mức mip hoặc footprint dài của anisotropy.

### 12.1. Vì sao clamp không cứu được ô atlas?

Sampler biết mép của **toàn bộ texture**, không biết ranh giới từng ô do trò chơi quy ước. Tại biên ô, bilinear có thể đọc texel của ô kế bên dù wrap toàn ảnh là clamp. Khi tạo mip toàn atlas, màu các ô còn có thể trộn sẵn vào mức nhỏ trước khi shader chạy.

Biện pháp cần thiết tùy quy trình:

- Thêm khoảng đệm và kéo dài màu mép ra vùng đệm, không chỉ để nền đen.
- Sinh mip có nhận biết ranh giới ô và nhu cầu đệm ở từng mức.
- Giới hạn miền lấy mẫu và mức mip sử dụng khi hợp đồng atlas cho phép.
- Dùng texture array cho các lớp cùng kích thước/định dạng khi phù hợp; các lớp không bị bilinear trộn qua nhau như hai ô nằm cạnh trong một ảnh.

Không có con số padding cố định luôn đúng cho mọi độ phân giải và mọi số mip. Nếu ô chỉ còn một phần rất nhỏ ở mip thấp, padding mức gốc có thể đã biến mất hoàn toàn.

### 12.2. Cạm bẫy `fract` để lặp một ô

Viết `texture(atlas, tileOrigin + fract(uv) * tileScale)` có hai vấn đề độc lập:

1. `fract` tạo bước nhảy tọa độ ở mép chu kỳ; đạo hàm suy ra từ các fragment lân cận có thể khiến chọn mip không mong muốn.
2. Vẫn có thể lọc qua biên ô và nhiễm màu atlas.

Kỹ thuật nâng cao có thể truyền gradient tính trước bước gián đoạn bằng hàm lấy mẫu gradient tường minh, nhưng điều đó không tự sửa dữ liệu mip đã nhiễm màu. Với người mới, hãy ưu tiên repeat trên texture độc lập hoặc texture array thay vì xây atlas lặp phức tạp trước khi nắm được cả hai vấn đề.

## 13. Ngân sách bộ nhớ, tải ảnh và vòng đời

### 13.1. Dung lượng tệp khác bộ nhớ GPU

Texture RGBA8 không nén 2048 × 2048 ở mip 0 dùng:

```text
2048 × 2048 × 4 = 16,777,216 byte = 16 MiB
```

Chuỗi mip vuông đầy đủ đến 1 × 1 dùng 22,369,620 byte, xấp xỉ 21.33 MiB, chưa tính bộ nhớ quản lý hoặc bản sao tài nguyên do hệ thống giữ. Với ảnh vuông lớn, tổng diện tích mip xấp xỉ `1 + 1/4 + 1/16 + ... = 4/3` lần mip gốc. Không áp dụng tỷ lệ “thêm một phần ba” một cách máy móc cho mọi ảnh rất dài và hẹp hoặc định dạng nén theo khối.

PNG nhỏ trên đĩa không bảo đảm texture nhỏ trong GPU. PNG là cách lưu/nén tệp; định dạng lưu trữ GPU sau upload là quyết định khác. Tăng cả chiều rộng và chiều cao gấp đôi làm bộ nhớ mip gốc gấp bốn, không phải gấp đôi.

### 13.2. Khác biệt phiên bản API phải được ghi rõ

Ví dụ dùng WebGL 2. Các hạn chế ảnh NPOT quen thuộc của WebGL 1 không nên bị áp vào WebGL 2 một cách tự động. Trong WebGL 1, texture có kích thước không phải lũy thừa hai có hạn chế về mipmap và wrap; trong WebGL 2, các hạn chế NPOT đó đã được gỡ. Tuy vậy, vẫn phải tuân thủ định dạng, kích thước tối đa, mức mip và quy tắc hoàn chỉnh của texture. Đối chiếu [đặc tả WebGL 2](https://registry.khronos.org/webgl/specs/latest/2.0/) thay vì suy từ một hướng dẫn WebGL 1 cũ.

Khi làm bài tập chuyển sang ảnh 300 × 180, đừng tự đổi về 256 × 256 và làm méo ảnh chỉ vì nhớ câu “texture phải là power of two”. Trước hết xác nhận API đang dùng, yêu cầu nền tảng và quy trình nén/tải tài sản.

### 13.3. Khi thay ảnh thủ công bằng ảnh thật

Một loader tối thiểu cần kiểm tra:

- Tải thành công, kích thước ảnh hợp lệ và quyền CORS khi nguồn khác origin.
- Thời điểm upload sau khi giải mã, placeholder trước khi sẵn sàng nếu cần.
- Color space, alpha, chiều hàng và bộ UV theo hợp đồng.
- `internalFormat`, `format`, `type` tương thích; dữ liệu số nguyên phải dùng loại sampler phù hợp, không mặc định mọi texture đều lọc tuyến tính được.
- Pixel unpack alignment khi dùng buffer có hàng không tự khớp độ căn chỉnh mặc định. Ví dụ RGB8 rộng ba texel có chín byte mỗi hàng; bố trí liên tiếp cần cấu hình phù hợp, còn ví dụ RGBA8 của bài có số byte hàng chia hết cho bốn.
- Cập nhật/sinh mip sau khi dữ liệu hoàn tất và giải phóng tài nguyên khi không còn dùng.

Không tạo lại texture, upload ảnh và sinh toàn bộ mip ở mỗi khung hình nếu nội dung không thay đổi. Trong game loop, điều đó có thể gây băng thông và giật khung hình lớn hơn nhiều so với phép đọc texture của một mặt phẳng.

## Lỗi thường gặp và cách sửa

Mỗi dòng dưới đây nêu một biểu hiện sai, nguyên nhân cùng hệ quả và bước sửa có thể kiểm chứng. Giữ nguyên các biến khác trong lúc thực hiện phép tách lỗi.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể và phép đối chiếu |
|---|---|---|
| Mặt hiện một màu dù ảnh có họa tiết | UV trùng, đọc sai texture unit hoặc đọc nhầm kênh làm nhiều fragment nhận cùng dữ liệu | Hiện trực tiếp UV, dùng texture 2 × 2 màu phân biệt; kiểm tra stride/offset và đặt sampler uniform bằng chỉ số unit, chẳng hạn 0, thay vì đối tượng texture |
| Ảnh bị lật dọc và tiếp tục lật cả loader lẫn shader | Trách nhiệm chiều hàng không rõ dẫn đến lật hai lần hoặc khác nhau giữa nguồn ảnh | Dùng ảnh bất đối xứng, ghi lại thứ tự hàng và từng bước chuyển; giữ đúng một bước đảo V nếu hợp đồng thực sự cần |
| Chữ bị soi gương | Scale U âm hoặc island UV mirrored đảo hướng đọc; chữ không còn đọc đúng | Hiện mũi tên trên từng island, sửa hướng unwrap/scale cho vùng chữ; chỉ giữ mirrored UV ở vùng được phép đối xứng |
| Lộ đường chéo giữa hai tam giác trên cùng mặt | UV cạnh chung không khớp hoặc nội suy không đúng phối cảnh tạo gián đoạn | So sánh bộ thuộc tính ở cạnh chung và clip-space w; dùng varying nội suy phối cảnh mặc định, bỏ phép chia UV cho w thủ công không có bước khôi phục |
| Vùng xa rung/moiré nhưng chỉ tăng polygon hoặc bật MSAA | Thiếu lọc thu nhỏ/mip làm tần số họa tiết vượt khả năng lấy mẫu; sửa phủ hình học không khắc phục nguồn lỗi | Sinh mip hợp lệ sau upload và so sánh trilinear với bilinear ở cùng camera; giảm tần số họa tiết khi cần thay vì chỉ tăng ảnh nguồn |
| Vùng nhìn xiên quá mờ dù vùng đối diện còn rõ | Footprint kéo dài khiến mip đẳng hướng mất chi tiết theo hướng hẹp | Kiểm tra extension rồi thử anisotropy có giới hạn, giữ cùng cảnh để đối chiếu và đo chi phí; không yêu cầu mức 16 khi chưa truy vấn giới hạn |
| Viền atlas lẫn màu ô bên cạnh dù đã clamp | Sampler chỉ biết biên toàn ảnh; bilinear vượt ô hoặc mip đã nhiễm màu tạo đường viền | Dùng texture độc lập của một ô để đối chiếu; thêm đệm kéo màu và sinh mip theo ô, hoặc chuyển texture array phù hợp; inset mip 0 không thay thế quy trình này |
| Màu tổng thể tối/sáng bất thường | Giải mã/mã hóa màu sai hoặc hai lần làm giá trị tính toán lệch; texture dữ liệu cũng có thể bị đổi số | Bỏ ánh sáng, dùng mảng màu chuẩn và theo dõi pipeline; khai báo đúng map màu/map dữ liệu, chỉ thực hiện chuyển đổi theo hợp đồng từng loại |
| Texture không hiển thị nhưng đổi bộ lọc ngẫu nhiên | Upload lỗi, thiếu mip hoặc format/sampler không tương thích làm texture không đủ điều kiện lấy mẫu | Đọc lỗi API, đối chiếu format/type và dữ liệu đã upload; tạm dùng MIN không mip để khoanh vùng, rồi khôi phục bộ lọc cần mip sau khi chuỗi đã hợp lệ |
| Chỉ một bộ phận bị nhòe | UV kéo giãn hoặc mật độ texel thấp làm vùng đó thiếu mẫu dù tệp ảnh tổng thể lớn | So sánh checker và diện tích UV của bộ phận; sửa unwrap hoặc phân bổ lại mật độ cho khoảng cách chơi thật, không tăng cả atlas trước khi đo |

Khi chẩn đoán, cố định camera và chỉ thay một biến. Lưu ảnh so sánh cùng độ phân giải và cùng tài sản. Nếu thử bộ lọc mới đồng thời đổi texture, ánh sáng và góc nhìn, bạn không còn biết yếu tố nào tạo khác biệt.

Để đánh giá hiệu năng, đừng dùng cảm giác “mượt hơn” trên một mặt phẳng. Cần cảnh có tải đại diện, nhiều mẫu đo sau giai đoạn làm nóng, thiết bị mục tiêu và phân biệt thời gian CPU/GPU. Không có phép đo nào trong ví dụ này chứng minh một cấu hình luôn rẻ nhất cho trò chơi hoàn chỉnh.

## Bài thực hành

Tự giải hoặc sửa mã trước khi mở phần đối chiếu. Mỗi bài có dữ kiện riêng; không cần tài sản ngoài.

### Bài 1 — Tâm texel và bilinear

Texture 4 × 2 có cột đánh số 0 đến 3, hàng 0 đến 1. Tính UV tâm của texel `(2,1)`. Sau đó xét texture 2 × 2 RGBA trong bài thực hành CPU: tính kết quả bilinear tại `(0.375,0.375)` với repeat. Viết đủ bốn trọng số.

<details>
<summary>Đối chiếu bài 1</summary>

Tâm là `((2 + 0.5)/4, (1 + 0.5)/2) = (0.625, 0.75)`.

Với texture 2 × 2: `x = y = 0.25`, nên `a = b = 0.25`. Các trọng số là `0.5625, 0.1875, 0.1875, 0.0625`. Màu RGB bằng `(0.625, 0.25, 0.25)`, alpha bằng 1. Đây là kết quả trên các giá trị tuyến tính của fixture, không phải phép trộn trực tiếp hai màu nghệ thuật sRGB bất kỳ.

</details>

### Bài 2 — UV âm và chế độ biên

Dùng fixture 2 × 2 của phần CPU. Không chạy mã trước: dự đoán nearest tại `(-0.25,0.25)` với repeat, clamp và mirror. Tại `(0,0.25)`, giải thích vì sao kết quả linear của repeat khác clamp.

<details>
<summary>Đối chiếu bài 2</summary>

Repeat chọn cột cuối của hàng 0: xanh lá. Clamp chọn cột 0: đỏ. Mirror phản xạ sang vị trí gần `u = 0.25`: đỏ. Tại `u = 0`, linear với repeat kết hợp xanh lá ở mép cuối và đỏ ở mép đầu, ra `(0.5,0.5,0,1)`; clamp lặp texel đỏ ở cả hai lần đọc và trả đỏ. Sai biệt nằm ở cách truy cập lân cận qua biên, không phải ở ảnh nguồn.

</details>

### Bài 3 — Chọn mức chi tiết và tính bộ nhớ

Texture 1024 × 1024 lặp hai lần trên đoạn nền đang chiếm 128 pixel theo một hướng; bỏ qua hướng kia để ước lượng. Tính texel/pixel và mip trực giác. Texture RGBA8 đó chiếm bao nhiêu MiB ở mip 0? Nếu tăng lên 2048 × 2048 nhưng giữ nguyên mọi thứ khác, kết quả nào thay đổi?

<details>
<summary>Đối chiếu bài 3</summary>

`rho ≈ 1024 × 2 / 128 = 16`, gợi ý mip 4. Mip 0 dùng `1024² × 4 = 4,194,304 byte = 4 MiB`. Tăng mỗi chiều gấp đôi làm mip 0 thành 16 MiB. Texel/pixel tăng thành 32, gợi ý mip 5 cho cùng ảnh chiếu; không có bảo đảm tăng ảnh gốc sẽ tăng chi tiết nhìn thấy ở khoảng cách ấy. Đây là phép ước lượng một hướng, không thay thế footprint hai chiều và anisotropy.

</details>

### Bài 4 — Một atlas bị viền xanh

Một ô gạch xám 64 × 64 nằm cạnh một ô xanh trong atlas 512 × 512. Min filter là trilinear, wrap toàn atlas là clamp. Khi vật ở xa, mép gạch có viền xanh. Một người đề xuất chỉ cộng `0.5/512` vào toàn bộ UV. Hãy nêu hai nguyên nhân và đề xuất phép thử để phân biệt.

<details>
<summary>Đối chiếu bài 4</summary>

Bilinear có thể đọc qua mép ô; đồng thời mip được tạo cho toàn atlas có thể đã trộn màu xanh vào vùng gạch. Clamp chỉ biết mép ảnh 512 × 512. Dịch UV cùng một lượng không thu nhỏ đúng miền ô ở cả hai mép và không làm sạch mip đã nhiễm màu. Thử dùng ảnh gạch độc lập, rồi so sánh atlas ở mip 0 không mip với chuỗi mip. Nếu lỗi chủ yếu xuất hiện khi bật mip, kiểm tra quy trình sinh mip/padding; nếu vẫn có ở mip 0 gần mép, kiểm tra miền UV và lọc lân cận. Giải pháp thường cần padding kéo màu và mip theo ô, hoặc cấu trúc texture khác.

</details>

### Bài 5 — Thí nghiệm WebGL có ghi nhận

Chạy ví dụ với số lặp 16 và wrap repeat. Ghi kích thước bộ đệm canvas. So sánh nearest, bilinear không mip, trilinear và trilinear có anisotropy nếu hỗ trợ. Với mỗi cấu hình, ghi một quan sát ở vùng gần và một quan sát ở vùng xa. Sau đó bật debug UV và đổi wrap sang clamp: giải thích tại sao ảnh debug không đổi dù ảnh texture thay đổi rõ.

<details>
<summary>Tiêu chí tự đánh giá bài 5</summary>

Báo cáo phải ghi môi trường, kích thước canvas thật, trạng thái hỗ trợ extension và điều kiện quan sát giống nhau. Không điền sẵn rằng anisotropy chắc chắn đẹp hơn nếu thiết bị không hỗ trợ hoặc khác biệt không thấy rõ. Nhánh debug dùng `fract(vUV)` để tô màu trực tiếp, không gọi sampler; wrap vì vậy không tham gia kết quả debug. Với texture thật, `texture(uImage, vUV)` sử dụng wrap của sampler nên clamp kéo màu mép. Kết quả đạt khi giải thích được sự tách biệt hai đường đi, không chỉ có ảnh chụp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao di chuyển camera không làm UV gắn với lưới thay đổi, nhưng vẫn có thể làm mức mip được chọn thay đổi?
2. Một góc hộp có cùng vị trí nhưng ba UV khác nhau có phải là ba điểm hình học tách rời không? Vì sao cần nhiều bản ghi đỉnh?
3. Bilinear và trilinear khác nhau ở những miền nội suy nào? Có thể gán trilinear cho MAG filter không?
4. Vì sao hai tệp PNG cùng định dạng có thể cần cấu hình không gian màu khác nhau khi một tệp là base color, tệp kia là roughness?
5. Nếu thay dữ liệu mức 0 sau khi đã gọi `generateMipmap`, điều gì cần làm trước khi lấy mẫu bằng bộ lọc yêu cầu mip, và vì sao?
6. Kết quả `PASS: 6020 checks` chứng minh được gì, và còn thiếu những bằng chứng nào trước khi đưa ví dụ vào bản chơi thử?

<details>
<summary>Đáp án tự kiểm tra 1–6 và lý do</summary>

1. UV là thuộc tính của đỉnh/bề mặt, không phụ thuộc trực tiếp vào camera. Phép chiếu thay đổi diện tích và hình dạng footprint trên màn hình, nên tốc độ biến thiên UV theo pixel và mức chi tiết cần lấy mẫu có thể đổi.
2. Không nhất thiết. Các bản ghi có thể trùng vị trí nhưng khác UV hoặc pháp tuyến; một chỉ số đỉnh thường chọn cả bộ thuộc tính, nên đường nối cần nhiều bản ghi để mỗi mặt nhận đúng địa chỉ texture mà không tạo khe hình học.
3. Bilinear kết hợp bốn texel trong một mức; trilinear còn nội suy kết quả giữa hai mức mip. MAG chỉ nhận nearest hoặc linear, vì vậy phải cấu hình trilinear ở MIN và có chuỗi mip hợp lệ thay vì truyền hằng mip vào MAG.
4. Đuôi tệp mô tả cách lưu ảnh, không mô tả ý nghĩa vật liệu. Base color theo hợp đồng sRGB cần giải mã RGB để tính màu; roughness chứa số dữ liệu tuyến tính, giải mã sRGB nhầm sẽ đổi giá trị độ nhám và phản xạ.
5. Phải tạo lại hoặc cập nhật các mức mip liên quan. Lệnh upload mức 0 không tự đồng bộ những mức đã sinh trước đó; nếu không cập nhật, ảnh gần và xa có thể đại diện hai trạng thái dữ liệu khác nhau dù texture vẫn có đủ các mức về mặt cấu trúc.
6. Bộ test xác nhận mẫu tính tay, quy tắc biên và các bất biến của mô hình CPU theo hợp đồng đã nêu. Nó chưa chứng minh WebGL tạo context, GLSL biên dịch/link, hiển thị đúng hoặc đạt ngân sách CPU/GPU; phải chạy kiểm tra hình ảnh và đo trên thiết bị mục tiêu, ghi rõ điều chưa xác minh.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu vị trí 3D, UV, texel, pixel và texture unit với biến/bộ đệm tương ứng trong mã; xác nhận stride và offset UV.
- [ ] Ghi rõ ảnh nguồn, loader hay shader chịu trách nhiệm chiều V; đối chiếu bằng ảnh bất đối xứng để loại lật hai lần.
- [ ] Kiểm tra thuộc tính hai bên đường nối: tách bản ghi UV khi cần nhưng giữ vị trí cạnh chung khớp nhau.
- [ ] Tính độc lập tâm texel và một kết quả bilinear có trọng số không đều; chạy mô hình CPU, đối chiếu `PASS: 6020 checks`.
- [ ] Đặt đúng MAG/MIN; khi MIN yêu cầu mip, kiểm tra chuỗi hợp lệ và cập nhật sau lần đổi dữ liệu mức 0.
- [ ] So sánh aliasing texture ở cùng camera trước/sau lọc thu nhỏ; không dùng kết quả MSAA hoặc tăng polygon làm bằng chứng đã sửa.
- [ ] Ghi map nào là màu, map nào là dữ liệu và bước chuyển đổi màu tương ứng; kiểm tra không giải mã/mã hóa hai lần.
- [ ] Thử ô atlas ở mip 0 lẫn mip xa, kiểm tra đệm/mip theo ô thay vì chỉ dựa vào clamp toàn ảnh.
- [ ] Xem checker ở khoảng cách chơi thật và đo mật độ texel ở vùng quan trọng; giới hạn anisotropy theo khả năng truy vấn được.
- [ ] Ghi riêng kết quả CPU, cú pháp JavaScript, biên dịch/link shader, hình hiển thị và hiệu năng; chỉ đánh dấu phần GPU đạt sau khi chạy thật với `GL error=0`.

## 14. Tóm tắt

UV là bản đồ địa chỉ, không phải ảnh. Texture lưu dữ liệu, không tự quyết định cách hiển thị. Sampler quyết định wrap và lọc, nhưng không chữa bản trải sai hoặc hợp đồng màu sai. Mipmap giải quyết nhu cầu thu nhỏ bằng biểu diễn đã lọc trước; anisotropy hỗ trợ footprint lệch hướng. Muốn sửa lỗi hiệu quả, theo đường đi dữ liệu từ đỉnh đến fragment và thay đúng một trách nhiệm tại một thời điểm.

## Tài liệu tham khảo

Các tài liệu dùng để đối chiếu quy tắc API và định dạng:

1. [Khronos — WebGL 2.0 Specification, bản biên tập hiện hành](https://registry.khronos.org/webgl/specs/latest/2.0/): tra nền tảng WebGL 2, định dạng texture, quy tắc hợp lệ và khác biệt so với WebGL 1; đường dẫn latest là bản đặc tả đang biên tập.
2. [MDN — texParameter](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/texParameter): tham số wrap, minification và magnification.
3. [MDN — generateMipmap](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/generateMipmap): thao tác sinh chuỗi mip cho texture đang bind.
4. [Khronos — EXT_texture_filter_anisotropic](https://registry.khronos.org/webgl/extensions/EXT_texture_filter_anisotropic/): kiểm tra extension, truy vấn giới hạn và cấu hình anisotropy.
5. [Khronos — glTF 2.0, Texture Data](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#texture-data): hợp đồng UV, texture, image và sampler của một định dạng trao đổi tài sản cụ thể.
6. [Khronos — glTF 2.0, Materials](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materials): cách diễn giải màu và các map dữ liệu trong vật liệu glTF. Không suy rộng các chi tiết đóng gói của glTF thành quy tắc bắt buộc cho mọi engine.
