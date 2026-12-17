# Đóng gói sprite atlas và giảm số lần thay đổi tài nguyên

> **Trọng tâm bài học:** Đóng gói pixel và metadata thành sprite atlas, rồi kiểm chứng atlas giảm rào cản chuyển texture trong chuỗi vẽ thực tế. **Nguyên tắc cốt lõi:** Giữ đúng hình ảnh, điểm neo và thứ tự che phủ trước khi tối ưu; cùng một atlas không tự bảo đảm cùng một batch hay thời gian frame thấp hơn.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt texture, vùng sprite, atlas page, lần bind texture và batch.
- Đổi một sprite ID thành texture page và hình chữ nhật nguồn mà không làm đổi vị trí hiển thị.
- Đóng gói ảnh với khoảng bảo vệ, xuất metadata và phát hiện ảnh vượt kích thước trang.
- Giải thích vì sao sprite cùng atlas vẫn có thể thuộc những batch khác nhau.
- Chọn nhóm atlas theo tài nguyên thường xuất hiện và được nạp cùng nhau.
- Đo trước/sau trên thiết bị đích thay vì suy ra tốc độ chỉ từ số file ảnh.

## 1. Bối cảnh và kiến thức đầu vào

Một cảnh 2D có thể chỉ vẽ các hình chữ nhật nhưng vẫn tốn nhiều thời gian chuẩn bị lệnh vẽ. Nếu mỗi nhân vật, đồng xu và mảnh địa hình dùng một texture riêng, bộ kết xuất phải chuyển qua lại giữa các tài nguyên ấy. **Sprite atlas** đưa nhiều ảnh nhỏ vào một hoặc một số texture lớn, giúp các sprite khác nhau dùng chung tài nguyên ảnh.

Tuy nhiên, atlas không phải phép biến “một nghìn sprite thành một draw call”. Atlas thay đổi cách lưu và tham chiếu ảnh; **batching** mới là cách gom các lệnh vẽ tương thích. Muốn tối ưu đúng, cần hiểu cả bố trí ảnh, metadata, lấy mẫu texture, thứ tự hiển thị và giới hạn bộ nhớ.

Trong phạm vi nền tảng phát triển trò chơi, mục tiêu là giữ nguyên hình ảnh và hành vi của nguyên mẫu, đồng thời giảm công việc kết xuất có thể tránh được. Không được hy sinh thứ tự che phủ, điểm neo nhân vật hay độ rõ của biểu tượng để có một con số draw call đẹp hơn.

Người học nên biết sprite là một ảnh được đặt trong không gian trò chơi, vòng lặp render đọc trạng thái hiện tại để tạo khung hình, và một sprite thường được biểu diễn bằng một tứ giác gồm hai tam giác. Phần mã minh họa dùng JavaScript, mảng byte và tọa độ hình chữ nhật; không yêu cầu tự viết shader.

## 2. Các khái niệm không được đánh đồng

| Khái niệm | Vai trò | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| Sprite nguồn | Ảnh dùng để tạo hình cho một đối tượng hoặc một frame hoạt ảnh | Không quyết định số draw call |
| Texture GPU | Tài nguyên ảnh đã được tạo trên GPU | Không đồng nghĩa một file PNG |
| Sprite region | Hình chữ nhật hoặc vùng hình học lấy ảnh trong texture | Không phải một texture mới |
| Atlas page | Một texture chứa nhiều vùng sprite | Không nhất thiết chứa toàn bộ atlas logic |
| Atlas metadata | Ánh xạ ID sang page, vùng ảnh, điểm neo và thông tin cắt/xoay | Không chứa toàn bộ pixel nếu ảnh được lưu riêng |
| Texture bind | Thao tác chọn tài nguyên texture cho một vị trí sử dụng của pipeline | Không phải upload ảnh mới và không phải một draw call |
| Batch | Nhóm lệnh tương thích mà renderer có thể xử lý chung | Không nhất thiết gồm mọi sprite dùng cùng ảnh |
| Draw call | Lệnh yêu cầu API đồ họa thực hiện một lần vẽ | Không có chi phí cố định trên mọi thiết bị |

Một **sprite sheet hoạt ảnh** thường sắp các frame theo lưới hoặc trình tự. Một atlas có thể chứa các frame ấy cùng nhiều ảnh không liên quan về trình tự, với kích thước khác nhau và metadata riêng. Sprite sheet có thể đóng vai trò atlas; điều cốt yếu là renderer truy cập đúng vùng ảnh, không phải tên gọi của file.

Một atlas logic cũng có thể sinh nhiều page. Ví dụ, `forest-atlas` gồm `forest-0.png`, `forest-1.png` và một bảng metadata. Chuyển giữa hai page vẫn là chuyển texture, dù cả hai cùng thuộc một nhóm tài nguyên.

### 2.1. Atlas tác động vào đâu trong đường đi của một frame?

```mermaid
flowchart TD
    A["Trạng thái trò chơi"] --> B["Chọn sprite ID và transform"]
    B --> C["Tra metadata: page, rect và pivot"]
    C --> D["Tạo lệnh theo đúng thứ tự hiển thị"]
    D --> E["Gom các đoạn liên tiếp tương thích"]
    E --> F["Bind trạng thái cần thiết và gửi batch"]
    F --> G["GPU vẽ khung hình"]
```

Việc đóng gói tĩnh diễn ra trước vòng lặp này, thường ở bước build tài nguyên. Không chạy bộ đóng gói lại mỗi khi nhân vật đổi frame hoạt ảnh. Đổi frame chỉ cần tra một ID khác và cập nhật vùng UV hoặc hình chữ nhật nguồn.

## 3. Vì sao dùng chung texture giúp giảm chuyển trạng thái?

Xét một renderer đơn giản chỉ dùng một texture màu cho mỗi batch. Tám sprite cần vẽ theo đúng thứ tự sau:

```text
hero, coin, hero, grass, hero, coin, grass, hero
```

Nếu mỗi loại có texture riêng, chuỗi tài nguyên là:

```text
H, C, H, G, H, C, G, H
```

Trong mô hình bắt đầu chưa bind texture nào, renderer cần 8 lần chọn texture. Có 7 lần chuyển giữa các lệnh, cộng 1 lần chọn ban đầu. Nếu cả ba loại nằm trên page `P0`, chuỗi trở thành:

```text
P0, P0, P0, P0, P0, P0, P0, P0
```

Chỉ còn một lần chọn texture ban đầu. Nếu mọi trạng thái khác cũng tương thích và dung lượng buffer đủ, tám tứ giác có thể được gửi trong một batch.

Đây là **mô hình minh họa**, không phải dự đoán chính xác về mọi engine. Renderer dùng nhiều texture trong cùng batch, texture array hoặc cơ chế quản lý descriptor khác có thể đã xử lý chuỗi ban đầu tốt hơn. Khuyến nghị thực hành của WebGL là gom công việc vẽ tương thích và cân nhắc atlas để giảm rào cản do chuyển texture. [MDN: WebGL best practices](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices)

### 3.1. Đếm tài nguyên duy nhất chưa đủ

Chuỗi `H H H C C C` chỉ có hai đoạn texture. Chuỗi `H C H C H C` có sáu đoạn, mặc dù cả hai đều dùng hai texture và sáu sprite. Vì thế, “cảnh này dùng 20 texture” chưa cho biết renderer phải chuyển bao nhiêu lần trong thứ tự vẽ thực tế.

Với mô hình một texture đang hoạt động, số lần bind cần thiết là:

```text
B = 0                                      nếu không có lệnh
B = 1 + tổng(texture[i] khác texture[i-1])   nếu có ít nhất một lệnh
```

Không dùng công thức này để đếm tổng draw call GPU trong một engine có nhiều pass hoặc nhiều camera. Nó chỉ mô tả tài nguyên màu của chuỗi lệnh đang xét.

### 3.2. Những yếu tố vẫn có thể tách batch

Hai sprite cùng page có thể không gom được nếu khác:

- Shader hoặc pipeline, material và tập uniform không hỗ trợ thay đổi theo từng sprite.
- Chế độ hòa trộn, chẳng hạn alpha thường và cộng sáng.
- Texture phụ như normal map hoặc mask map.
- Trạng thái lấy mẫu, vùng scissor, stencil, mặt nạ hoặc render target.
- Pass kết xuất, camera hoặc ranh giới sắp xếp do renderer quy định.
- Dung lượng vertex/index buffer còn lại.

Ngược lại, màu tint, vị trí, góc xoay và UV khác nhau **có thể** nằm chung batch nếu được lưu thành dữ liệu riêng của từng sprite trong thiết kế renderer. Không cần tạo material mới chỉ để đổi màu một đồng xu nếu pipeline hỗ trợ vertex color.

Atlas làm tăng cơ hội dùng chung trạng thái texture. Renderer vẫn phải xác định đầy đủ khóa tương thích của batch.

## 4. Không được đổi thứ tự trong suốt chỉ để gom texture

Với hòa trộn alpha thông thường, sprite vẽ sau chồng lên kết quả đã có. Hai hình bán trong suốt đổi chỗ có thể cho màu cuối khác nhau.

Ví dụ trên nền đen đục, vẽ đỏ có alpha `0,5`, rồi xanh lam có alpha `0,5`, cho thành phần màu:

```text
0,25 đỏ + 0,50 xanh lam
```

Đổi thứ tự cho:

```text
0,50 đỏ + 0,25 xanh lam
```

Đó không còn là cùng một hình ảnh. Không sắp toàn bộ danh sách theo texture rồi cho rằng việc tối ưu đã thành công. Batching đối tượng trong suốt thường bị giới hạn bởi yêu cầu sắp xếp; tài liệu Unity cũng nêu rõ ràng buộc này đối với cơ chế batching được mô tả ở đó. [Unity 6.0: Introduction to batching meshes](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/reduce-draw-calls/draw-call-batching/draw-call-batching)

Cách an toàn trong bài là **giữ nguyên thứ tự lệnh và chỉ gộp các lệnh liên tiếp tương thích**. Các tối ưu đổi thứ tự chỉ nên áp dụng khi đã chứng minh không thay đổi kết quả, chẳng hạn trong một miền có quy tắc chiều sâu phù hợp. Không suy ra điều đó chỉ vì sprite có cùng layer.

## 5. Hợp đồng metadata: sprite không còn sở hữu cả texture

Sau khi đóng gói, mã gameplay nên tiếp tục gọi tên ổn định như `hero-idle-0`, không ghi cứng “sprite nằm tại x = 37 của page 2”. Bộ đóng gói có quyền thay đổi vị trí khi thêm tài nguyên mới.

Ví dụ hợp đồng dữ liệu dùng tọa độ pixel, gốc trên trái:

```json
{
  "id": "hero-idle-0",
  "page": 0,
  "rect": { "x": 2, "y": 2, "w": 32, "h": 32 },
  "sourceSize": { "w": 32, "h": 32 },
  "trim": { "x": 0, "y": 0, "w": 32, "h": 32 },
  "pivot": { "x": 0.5, "y": 0.5 },
  "rotated": false
}
```

Trong hợp đồng này:

- `page` chọn texture, không phải chỉ số frame hoạt ảnh.
- `rect` chỉ vùng nội dung sprite trong page, **không gồm vùng bảo vệ**.
- `sourceSize` là kích thước khung nguồn trước khi bỏ phần trong suốt.
- `trim` cho biết phần còn lại nằm ở đâu trong khung nguồn.
- `pivot` được chuẩn hóa theo khung nguồn, không theo phần đã trim.
- `rotated` báo việc xoay khi đóng gói, không phải góc quay nhân vật trong thế giới.

Tên và đơn vị field có thể khác giữa các công cụ. Loader phải chuyển dữ liệu xuất ra về một hợp đồng nội bộ nhất quán, không đoán quy ước từ tên field.

### 5.1. Quy đổi sang UV

Với page rộng `W`, cao `H`, vùng sprite có `x, y, w, h`, biên UV chuẩn hóa theo quy ước gốc trên trái là:

```text
u0 = x / W            v0 = y / H
u1 = (x + w) / W      v1 = (y + h) / H
```

Ví dụ `rect = (2, 2, 32, 32)` trong page `128 × 64`:

```text
u0 = 0,015625         v0 = 0,03125
u1 = 0,265625         v1 = 0,53125
```

Đây là biên vùng ảnh, không phải lời hứa rằng mọi lần lấy mẫu đều chỉ đọc bên trong vùng. Bộ lọc còn có footprint quanh điểm lấy mẫu. Quy ước trục của shader, quá trình upload ảnh và API phải được thống nhất; nếu shader dùng quy ước khác, thực hiện phép chuyển ở đúng một nơi và kiểm tra bằng ảnh có bốn góc màu khác nhau.

### 5.2. Trimming và điểm neo phải đi cùng nhau

Giả sử khung gốc `64 × 64`, chỉ còn phần nội dung `20 × 30` bắt đầu tại `(22, 18)`. Điểm neo ở giữa khung gốc là `(32, 32)`. Nếu vị trí thế giới của điểm neo là `(X, Y)`, và chưa có xoay hoặc scale, góc trên trái của phần nội dung phải là:

```text
drawX = X - 32 + 22 = X - 10
drawY = Y - 32 + 18 = Y - 14
```

Nếu lấy giữa phần đã trim làm pivot mới, các frame có vùng alpha khác nhau sẽ làm nhân vật rung hoặc trượt. Tổng quát, dựng các đỉnh cục bộ từ `trimOffset - pivot * sourceSize`, sau đó mới áp dụng transform của đối tượng.

Bộ minh họa bên dưới **không trim và không xoay**. Những field liên quan vẫn được ghi tường minh để tránh một loader vô tình hiểu sai. Khi chưa hỗ trợ `rotated = true`, hãy tắt xoay trong packer hoặc báo lỗi rõ, không âm thầm vẽ ảnh xoay sai.

## 6. Padding, extrusion và rò màu ở biên

Hai vùng ảnh có thể không chồng hình chữ nhật nhưng vẫn bị lẫn màu khi lấy mẫu. Bilinear filtering kết hợp các texel lân cận; mipmap thu nhỏ ảnh lại; nén texture có thể tác động theo khối. Đặt ảnh đỏ sát ảnh xanh rồi chỉ tính UV đúng chưa giải quyết hết vấn đề.

Cần phân biệt ba việc:

1. **Khoảng cách bố trí:** chừa chỗ giữa hai vùng nội dung.
2. **Extrusion:** sao chép texel ở mép sprite ra một vành bao ngoài.
3. **Dilation màu vùng trong suốt:** xử lý RGB ở vùng có alpha thấp hoặc bằng không để tránh viền không mong muốn khi lọc, theo quy ước alpha của pipeline.

Tài liệu công cụ có thể gọi các thiết lập này bằng tên khác nhau. Unity 6.3 tách các mục Padding, Alpha Dilation, tùy chọn xoay và cấu hình mipmap trong Sprite Atlas Inspector. Cần đọc mô tả của đúng phiên bản công cụ, không sao chép giá trị từ một dự án có cách lấy mẫu khác. [Unity 6.3: Sprite Atlas Inspector window reference](https://docs.unity.com/en-us/engine/6000.3/manual/unity2d/sprite/atlas/sprite-atlas-reference)

### 6.1. Quy ước của bộ đóng gói trong bài

Với sprite `w × h`, chọn `g` texel bảo vệ **trên mỗi phía**:

```text
Kích thước vùng cấp phát = (w + 2g) × (h + 2g)
Vùng nội dung           = (allocation.x + g, allocation.y + g, w, h)
```

Toàn bộ vành `g` được điền bằng texel biên gần nhất. Hai vùng nội dung kề nhau có thể cách nhau `2g` texel vì mỗi sprite có vành riêng. Một công cụ khác có thể định nghĩa “padding = g” là tổng khoảng cách giữa hai sprite; cần đổi đúng quy ước.

```text
+------------------------------------+
| vùng cấp phát                      |
|   +----------------------------+   |
|   | nội dung sprite            |   |
|   | UV chỉ mô tả vùng này      |   |
|   +----------------------------+   |
| vành ngoài: lặp texel mép           |
+------------------------------------+
```

### 6.2. Vì sao không có con số padding đúng cho mọi dự án?

`g = 2` trong thí nghiệm chỉ là tham số dễ kiểm tra ở mức ảnh gốc. Nó không bảo đảm hết bleeding khi sinh toàn bộ chuỗi mipmap bằng cách thu nhỏ cả atlas. Ở mức mip cao, một footprint có thể phủ qua nhiều sprite. Các lựa chọn thực tế gồm tăng bảo vệ theo độ thu nhỏ cần dùng, tạo mip có xử lý riêng từng vùng, giới hạn mức mip phù hợp, hoặc tách nhóm tài nguyên.

Pixel art ở kích thước hiển thị gần 1:1 có thể cần nearest sampling và căn tọa độ cẩn thận. Sprite thu nhỏ mạnh trong thế giới có thể cần mipmap để giảm nhấp nháy. Không tắt mipmap cho mọi thứ chỉ vì đó là game 2D.

`CLAMP_TO_EDGE` chỉ kẹp ở biên **toàn texture**, không tự kẹp tại biên từng ô trong atlas. Vì thế nó không thay cho khoảng bảo vệ giữa các sprite. Tham số wrap và lọc là trạng thái texture/sampler cần thiết lập đúng theo API. [MDN: texParameter](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/texParameter)

Cũng không thêm tùy tiện “nửa texel” vào mọi công thức UV. Việc co vùng lấy mẫu có thể làm co ảnh, sai mép hoặc thay đổi tỉ lệ. Trước tiên xác minh quy ước tọa độ, filter, extrusion và mipmap của pipeline đang dùng.

## 7. Chọn page và nhóm atlas theo cách sử dụng

Mục tiêu không phải nhét cả trò chơi vào một ảnh lớn nhất có thể. Một cách phân nhóm ban đầu dễ quản lý:

| Nhóm | Lý do gom | Điều cần tránh |
| --- | --- | --- |
| Nhân vật và vật phẩm thường xuất hiện trong cùng màn | Có cơ hội dùng chung texture trong chuỗi vẽ | Kéo theo toàn bộ tài nguyên của các màn khác |
| UI dùng chung | Tồn tại xuyên nhiều trạng thái giao diện | Trộn ảnh chỉ xuất hiện ở một màn hiếm gặp vào nhóm luôn cư trú |
| UI riêng của cửa hàng | Có thể nạp và bỏ theo màn | Làm page luôn cư trú chỉ vì dùng chung một biểu tượng nhỏ |
| Hiệu ứng cộng sáng | Có đặc tính render và vòng đời tương tự | Kỳ vọng gom cùng batch alpha thường chỉ vì chung page |
| Ảnh nền lớn | Có thể dùng tài nguyên riêng phù hợp với cách hiển thị | Dùng một ảnh lớn chiếm gần hết page và làm phí phần còn lại |

Ưu tiên tài nguyên **cùng xuất hiện, cùng tồn tại trong bộ nhớ và có yêu cầu import tương thích**. Các nhóm có color space, nén, filter hoặc mipmap khác nhau cần cân nhắc tách. Chẳng hạn dữ liệu normal map không nên bị coi như ảnh màu sRGB chỉ để đóng chung một texture.

Đừng gom dựa duy nhất vào thư mục mỹ thuật. “Tất cả ảnh màu xanh” không có ý nghĩa với renderer; “các đối tượng xuất hiện xen kẽ trong cùng cảnh rừng” có thể có ý nghĩa.

### 7.1. Kích thước tối đa không phải ngân sách hợp lý

Giới hạn texture phụ thuộc thiết bị và API. Với WebGL, có thể đọc `gl.getParameter(gl.MAX_TEXTURE_SIZE)` lúc khởi tạo năng lực đồ họa; không coi giá trị của máy phát triển là bảo đảm cho mọi thiết bị và cũng không truy vấn giới hạn lặp lại trong vòng render. Giới hạn kích thước chỉ cho biết một ràng buộc hỗ trợ, không cho biết bộ nhớ còn đủ để cấp phát. [MDN: WebGL constants](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/Constants)

Bộ build nên có profile nền tảng và giới hạn page rõ ràng. Nếu một sprite lớn hơn vùng page sau khi cộng vành bảo vệ, báo lỗi hoặc chuyển sang chiến lược đã quy định. Không tự ý scale ảnh xuống vì như vậy có thể làm thay đổi chất lượng và metadata.

### 7.2. Chi phí bộ nhớ

Với RGBA8 không nén và chưa có mipmap:

```text
bytes = width × height × 4
```

Một page `2048 × 2048` cần `16 MiB`, với `1 MiB = 1.048.576 byte`. Chuỗi mipmap đầy đủ của ảnh vuông có tổng số texel xấp xỉ `4/3` mức gốc, nên cùng page vào khoảng `21,33 MiB`, chưa tính overhead, bản sao CPU, metadata và buffer tạm.

Đó không phải kích thước PNG trên đĩa. Ảnh PNG vài trăm KB vẫn có thể thành nhiều MiB dữ liệu texture sau giải mã. Texture nén trên GPU có công thức theo định dạng và khối nén, không lấy số byte PNG để suy ra.

Đo hai tỷ lệ riêng:

```text
Tỷ lệ nội dung = tổng diện tích sprite thực / tổng diện tích page
Tỷ lệ cấp phát = tổng diện tích sprite có vành / tổng diện tích page
```

Tỷ lệ nội dung thấp có thể cho biết page quá rộng, nhóm bị chia không hợp lý hoặc thuật toán đóng gói còn lãng phí. Tỷ lệ cấp phát cao nhưng tỷ lệ nội dung thấp cho biết vùng bảo vệ chiếm nhiều chỗ, đặc biệt với rất nhiều sprite cực nhỏ. Không bỏ bảo vệ chỉ để làm đẹp tỷ lệ; phải tìm phương án vẫn giữ chất lượng lấy mẫu.

## 8. Thuật toán đóng gói dễ hiểu: shelf packing

Có nhiều thuật toán đóng hình chữ nhật. Với nguyên mẫu học tập, có thể xếp theo các hàng, gọi là **shelf packing**:

1. Kiểm tra kích thước và ID của mọi sprite.
2. Tính kích thước cấp phát có vành.
3. Sắp ảnh theo chiều cao giảm dần, rồi chiều rộng, rồi ID để tái lập kết quả.
4. Đặt ảnh vào hàng hiện tại nếu còn đủ chiều ngang.
5. Nếu thiếu ngang, xuống hàng mới bằng chiều cao lớn nhất của hàng trước.
6. Nếu thiếu chiều dọc, mở page mới.
7. Sao chép nội dung và vành extrusion, xuất metadata.

Thuật toán này dễ kiểm tra nhưng không tìm cách lấp lại mọi lỗ trống. Một bộ packer tối ưu hơn có thể giảm số page; không vì vậy mà bản shelf trở nên sai. Tiêu chí đúng trước hết là không chồng vùng, không vượt biên, không mất sprite và metadata trỏ đúng pixel.

Sắp xếp sprite khi **build atlas** không phải sắp xếp lại lệnh **render cảnh**. Hai bước có mục đích khác nhau. Việc sprite `hero` được đặt cuối ảnh atlas không bắt buộc nó phải được vẽ cuối cảnh.

## 9. Ví dụ hoàn chỉnh: đóng gói pixel và mô phỏng batch

Chương trình dưới đây chạy với Node.js có ES modules và thư viện chuẩn. Lưu thành `atlas-lab.mjs`, chạy:

```sh
node atlas-lab.mjs
```

Không cần ảnh tải ngoài. Chương trình tự tạo bốn sprite RGBA, đóng gói **dữ liệu pixel thực trong RAM**, điền vành biên, tạo metadata rồi kiểm tra kết quả. Nó không mã hóa PNG và không gửi lệnh tới GPU. Các chỉ số bind/batch là từ mô hình renderer một texture màu, được đặt tên rõ để không nhầm với số đo profiler.

Các giới hạn chủ động của thí nghiệm:

- Ảnh hình chữ nhật, không trim, không xoay, không nén và không mipmap.
- Tọa độ pixel có gốc trên trái, ID phân biệt chữ hoa/thường.
- Một texture màu mỗi batch; các trạng thái khác nằm trong khóa batch.
- Giữ nguyên painter order; không tự sắp sprite trong cảnh theo texture.
- Ngân sách `maxPageBytes` chỉ tính tổng bộ đệm pixel page đầu ra, không phải toàn bộ RAM tiến trình.

```js
import assert from "node:assert/strict";

function integer(value, name, minimum = 1) {
  if (!Number.isSafeInteger(value) || value < minimum) {
    throw new Error(`invalid ${name}`);
  }
}

function makeSprite(id, width, height, rgba) {
  const pixels = new Uint8Array(width * height * 4);
  for (let i = 0; i < pixels.length; i += 4) {
    pixels.set(rgba, i);
  }
  return { id, width, height, pixels };
}

function packAtlas(assets, options = {}) {
  const {
    width = 128, height = 64, gutter = 2,
    maxPageBytes = 32 * 1024 * 1024,
  } = options;
  integer(width, "page width");
  integer(height, "page height");
  integer(gutter, "gutter", 0);
  integer(maxPageBytes, "page budget");
  // Giới hạn của lab, KHÔNG phải khả năng tối thiểu của GPU.
  if (width > 8192 || height > 8192 || gutter > 8192) {
    throw new Error("lab size limit");
  }
  if (!Array.isArray(assets) || assets.length === 0) {
    throw new Error("assets must be non-empty");
  }

  const seen = new Set();
  const sorted = assets.map((a) => {
    if (typeof a.id !== "string" || a.id.trim() === "") {
      throw new Error("invalid id");
    }
    if (seen.has(a.id)) throw new Error(`duplicate id: ${a.id}`);
    seen.add(a.id);
    integer(a.width, "sprite width");
    integer(a.height, "sprite height");
    const aw = a.width + 2 * gutter;
    const ah = a.height + 2 * gutter;
    if (aw > width || ah > height) {
      throw new Error(`oversize sprite: ${a.id}`);
    }
    if (!(a.pixels instanceof Uint8Array) ||
        a.pixels.length !== a.width * a.height * 4) {
      throw new Error(`invalid pixels: ${a.id}`);
    }
    return { ...a, aw, ah };
  });
  sorted.sort((a, b) =>
    b.ah - a.ah || b.aw - a.aw ||
    (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));

  const pages = [];
  const frames = new Map();
  let page = null;
  let cursorX = 0;
  let cursorY = 0;
  let rowHeight = 0;
  const pageBytes = width * height * 4;

  function openPage() {
    if ((pages.length + 1) * pageBytes > maxPageBytes) {
      throw new Error("page budget exceeded");
    }
    page = {
      index: pages.length, width, height,
      pixels: new Uint8Array(pageBytes), allocations: [],
    };
    pages.push(page);
    cursorX = 0;
    cursorY = 0;
    rowHeight = 0;
  }

  for (const a of sorted) {
    if (page === null) openPage();
    if (cursorX + a.aw > width) {
      cursorX = 0;
      cursorY += rowHeight;
      rowHeight = 0;
    }
    if (cursorY + a.ah > height) openPage();

    const allocation = {
      x: cursorX, y: cursorY, w: a.aw, h: a.ah,
    };
    const rect = {
      x: cursorX + gutter, y: cursorY + gutter,
      w: a.width, h: a.height,
    };
    // Điền cả nội dung và vành bằng tọa độ nguồn đã kẹp.
    // Cách này cũng sao chép đúng các texel ở bốn góc.
    for (let dy = -gutter; dy < a.height + gutter; dy++) {
      const sy = Math.max(0, Math.min(a.height - 1, dy));
      for (let dx = -gutter; dx < a.width + gutter; dx++) {
        const sx = Math.max(0, Math.min(a.width - 1, dx));
        const si = (sy * a.width + sx) * 4;
        const di = ((rect.y + dy) * width + rect.x + dx) * 4;
        page.pixels.set(a.pixels.subarray(si, si + 4), di);
      }
    }

    page.allocations.push({ id: a.id, ...allocation });
    frames.set(a.id, {
      id: a.id, page: page.index, rect, allocation,
      sourceSize: { w: a.width, h: a.height },
      trim: { x: 0, y: 0, w: a.width, h: a.height },
      pivot: { x: 0.5, y: 0.5 }, rotated: false,
      uv: {
        u0: rect.x / width, v0: rect.y / height,
        u1: (rect.x + rect.w) / width,
        v1: (rect.y + rect.h) / height,
      },
    });
    cursorX += a.aw;
    rowHeight = Math.max(rowHeight, a.ah);
  }
  // Chỉ công bố kết quả sau khi tất cả sprite đã thành công.
  return { pages, frames, gutter };
}

function overlaps(a, b) {
  return a.x < b.x + b.w && a.x + a.w > b.x &&
         a.y < b.y + b.h && a.y + a.h > b.y;
}

function validateAtlas(atlas, sources) {
  assert.equal(atlas.frames.size, sources.length);
  const g = atlas.gutter;
  for (const p of atlas.pages) {
    for (const a of p.allocations) {
      assert.ok(a.x >= 0 && a.y >= 0);
      assert.ok(a.x + a.w <= p.width && a.y + a.h <= p.height);
    }
    for (let i = 0; i < p.allocations.length; i++) {
      for (let j = i + 1; j < p.allocations.length; j++) {
        assert.ok(!overlaps(p.allocations[i], p.allocations[j]));
      }
    }
  }
  // Kiểm tra mọi texel của cả vùng nội dung lẫn vành.
  for (const s of sources) {
    const f = atlas.frames.get(s.id);
    const p = atlas.pages[f.page];
    assert.equal(f.rotated, false);
    assert.ok(f.uv.u0 >= 0 && f.uv.v0 >= 0);
    assert.ok(f.uv.u1 <= 1 && f.uv.v1 <= 1);
    for (let dy = -g; dy < s.height + g; dy++) {
      for (let dx = -g; dx < s.width + g; dx++) {
        const sx = Math.max(0, Math.min(s.width - 1, dx));
        const sy = Math.max(0, Math.min(s.height - 1, dy));
        const si = (sy * s.width + sx) * 4;
        const di = ((f.rect.y + dy) * p.width + f.rect.x + dx) * 4;
        assert.deepEqual(p.pixels.subarray(di, di + 4),
                         s.pixels.subarray(si, si + 4));
      }
    }
  }
}

function command(id, texture) {
  return {
    id, texture, shader: "sprite", blend: "alpha",
    sampler: "nearest", clip: "none", target: "screen",
  };
}

function batchKey(c) {
  return JSON.stringify([
    c.texture, c.shader, c.blend, c.sampler, c.clip, c.target,
  ]);
}

function makeBatches(commands, maxQuads = 4096) {
  integer(maxQuads, "maxQuads");
  const batches = [];
  for (const c of commands) {
    const key = batchKey(c);
    let last = batches[batches.length - 1];
    if (!last || last.key !== key || last.items.length >= maxQuads) {
      last = { key, items: [] };
      batches.push(last);
    }
    last.items.push(c);
  }
  return batches;
}

function modeledTextureBinds(commands) {
  let active = null;
  let count = 0;
  for (const c of commands) {
    if (c.texture !== active) {
      active = c.texture;
      count++;
    }
  }
  return count;
}

const assets = [
  makeSprite("hero", 32, 32, [220, 60, 60, 255]),
  makeSprite("coin", 16, 16, [255, 210, 40, 255]),
  makeSprite("grass", 32, 16, [50, 180, 90, 255]),
  makeSprite("spark", 16, 16, [100, 180, 255, 128]),
];
// Thay đổi một texel mép để kiểm tra vành không chỉ là màu đặc.
assets[0].pixels.set([10, 20, 30, 255], 0);
const atlas = packAtlas(assets);
validateAtlas(atlas, assets);

const scene = ["hero", "coin", "hero", "grass",
               "hero", "coin", "grass", "hero"];
const before = scene.map((id) => command(id, `source:${id}`));
const after = scene.map((id) => {
  const f = atlas.frames.get(id);
  if (!f) throw new Error(`missing sprite: ${id}`);
  return command(id, `atlas:v1:page${f.page}`);
});
const withBlendBreak = after.map((c, i) =>
  i === 3 ? { ...c, blend: "add" } : c);

assert.equal(atlas.pages.length, 1);
assert.equal(modeledTextureBinds(before), 8);
assert.equal(makeBatches(before).length, 8);
assert.equal(modeledTextureBinds(after), 1);
assert.equal(makeBatches(after).length, 1);
assert.equal(modeledTextureBinds(withBlendBreak), 1);
assert.equal(makeBatches(withBlendBreak).length, 3);
assert.equal(makeBatches(after, 3).length, 3);
assert.deepEqual(makeBatches(withBlendBreak).flatMap((b) =>
  b.items.map((c) => c.id)), scene);
assert.equal(makeBatches([]).length, 0);
assert.equal(modeledTextureBinds([]), 0);
assert.throws(() => packAtlas([...assets, assets[0]]), /duplicate/);
assert.throws(() => packAtlas(assets, { width: 16 }), /oversize/);
assert.throws(() => packAtlas(assets, { maxPageBytes: 1 }), /budget/);
const small = packAtlas(assets, { width: 64, height: 64 });
validateAtlas(small, assets);
assert.equal(small.pages.length, 2);

const contentArea = assets.reduce((n, a) => n + a.width * a.height, 0);
const allocatedArea = [...atlas.frames.values()].reduce((n, f) =>
  n + f.allocation.w * f.allocation.h, 0);
const pageArea = atlas.pages.reduce((n, p) => n + p.width * p.height, 0);
const bytes = atlas.pages.reduce((n, p) => n + p.pixels.byteLength, 0);
console.log(`sources=${assets.length} pages=${atlas.pages.length}`);
for (const [name, list, capacity] of [
  ["before", before, 4096],
  ["after", after, 4096],
  ["after+blend", withBlendBreak, 4096],
  ["after+capacity3", after, 3],
]) {
  console.log(`${name}: modeled binds=${modeledTextureBinds(list)} ` +
              `batches=${makeBatches(list, capacity).length}`);
}
console.log(`content=${(100 * contentArea / pageArea).toFixed(2)}% ` +
            `allocated=${(100 * allocatedArea / pageArea).toFixed(2)}%`);
console.log(`RGBA8 page bytes=${bytes}`);
console.log("PASS atlas lab");
```

Kết quả mong đợi:

```text
sources=4 pages=1
before: modeled binds=8 batches=8
after: modeled binds=1 batches=1
after+blend: modeled binds=1 batches=3
after+capacity3: modeled binds=1 batches=3
content=25.00% allocated=34.38%
RGBA8 page bytes=32768
PASS atlas lab
```

### 9.1. Đọc đúng kết quả

Trường hợp `after+blend` có ba batch: ba sprite alpha đầu, một sprite cộng sáng, rồi bốn sprite alpha sau. Renderer không gom hai nhóm alpha qua sprite cộng sáng ở giữa vì phải bảo toàn thứ tự. Texture vẫn chỉ cần chọn một lần trong mô hình, nhưng trạng thái blend phải thay đổi.

Trường hợp `after+capacity3` có các batch chứa `3, 3, 2` tứ giác. Tách vì hết chỗ không có nghĩa cần chọn texture khác. Hai số bind và batch không phải lúc nào cũng tăng giảm cùng nhau.

Lab cố tình dùng page còn thưa để thấy đánh đổi: tổng nội dung bốn sprite chỉ là `2.048` texel, tương đương `8 KiB` RGBA8 lý tưởng. Page `128 × 64` cần `32 KiB`, chưa có mipmap. Atlas của ví dụ **tăng** dữ liệu pixel so với tổng ảnh nguồn không nén, đổi lại giảm chuyển texture trong chuỗi đang xét. Không được kết luận atlas luôn tiết kiệm bộ nhớ.

Với page `64 × 64`, thuật toán shelf sinh hai page và vẫn vượt qua kiểm tra. Số page tăng có thể làm tài nguyên lại bị chuyển xen kẽ khi vẽ. Khi đổi cấu hình, phải tạo lại lệnh từ metadata mới; không giữ page index cũ trong mã gameplay.

### 9.2. Những gì phép kiểm tra này chứng minh và chưa chứng minh

Các assertion xác minh đủ sprite, vùng cấp phát trong biên, không chồng vùng, pixel nội dung và extrusion đúng, xử lý nhiều page, lỗi ID trùng, ảnh quá lớn, vượt ngân sách và thứ tự sprite sau batching. Màu texel góc đã được thay đổi để kiểm tra thật đường sao chép biên.

Chúng **không** chứng minh lấy mẫu GPU không bleeding với mipmap, không chứng minh ảnh alpha ở mọi nền đều đúng, không chứng minh renderer của engine tạo cùng số draw call, và không phải benchmark FPS. Những điều đó cần kiểm tra tích hợp và đo thực tế.

### 9.3. Vì sao chọn thiết kế này và xử lý biên ra sao?

1. **ID ổn định, metadata tách khỏi gameplay:** `scene` giữ nguyên các tên `hero`, `coin`, `grass`; chỉ bước tạo lệnh tra page từ `frames`. Vì vậy đổi kích thước page hoặc bố trí lại không buộc sửa thứ tự cảnh hay mã hoạt ảnh. Kiểm thử nhiều page buộc loader dùng metadata mới thay vì đoán page từ ID.
2. **Kết quả build tái lập:** Thứ tự chiều cao, chiều rộng rồi ID làm quy tắc shelf xác định được khi dữ liệu không đổi. Vùng `allocation` dùng để kiểm tra an toàn, còn `rect` dùng để lấy ảnh; tách hai vùng tránh vẽ cả vành extrusion thành nội dung sprite.
3. **Sao chép pixel có kiểm chứng:** Lab điền vành bằng cách kẹp chỉ số nguồn cho từng texel, kể cả bốn góc. `validateAtlas` đối chiếu pixel thực thay vì chỉ kiểm tra metadata; texel góc khác màu giúp phát hiện lỗi mà bốn ảnh màu đặc có thể che giấu.
4. **Batch theo đoạn liên tiếp và khóa đầy đủ của mô hình:** Dữ liệu cảnh không bị sort lại để lấy kết quả đẹp. Khác blend hoặc hết dung lượng vẫn tách batch, nhờ đó kết quả phân biệt được giảm bind với giảm batch và không phá painter order.

**Nhánh biên/ngoại lệ:** Một ảnh vượt page sau khi cộng `2g` phải gây lỗi `oversize sprite`, không tự thu nhỏ. Page kế tiếp vượt `maxPageBytes` phải gây lỗi `page budget exceeded`; kết quả chỉ được `return` sau khi toàn bộ pack thành công, nên bên gọi không nhận một atlas dở dang. ID trùng cũng bị từ chối trước khi metadata ghi đè một sprite khác. Cảnh rỗng hợp lệ ở bước batching và cho `0` bind, `0` batch; bộ packer của lab lại chủ động từ chối danh sách tài nguyên rỗng. Đây là hai hợp đồng khác nhau, không phải mâu thuẫn.

## 10. Dùng metadata để vẽ

### 10.1. Renderer Canvas 2D

Nếu loader đã cấp một ảnh atlas page và một frame metadata không xoay, không trim, thao tác vẽ vùng nguồn có dạng:

```js
function drawAtlasSprite(ctx, pageImage, frame, x, y, scale = 1) {
  const r = frame.rect;
  const left = x - frame.pivot.x * frame.sourceSize.w * scale;
  const top = y - frame.pivot.y * frame.sourceSize.h * scale;
  ctx.drawImage(pageImage, r.x, r.y, r.w, r.h,
                left, top, r.w * scale, r.h * scale);
}
```

Đây là hàm tích hợp theo hợp đồng lab, không phải toàn bộ ứng dụng. `x, y` là vị trí điểm neo. Nó giả định `trim.x = trim.y = 0`, `rotated = false`, không xoay đối tượng và `scale > 0`. Nếu hỗ trợ trimming, phải cộng offset cắt trong không gian cục bộ như phần trước, thay vì dùng trực tiếp công thức này.

Dạng chín đối số của `drawImage` tách hình chữ nhật nguồn và đích. Hình ảnh phải được giải mã/sẵn sàng trước khi vẽ; các phép cắt dùng kích thước nội tại của nguồn, không phải kích thước CSS hiển thị của thẻ ảnh. [MDN: drawImage](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/drawImage)

Nếu muốn xem trực tiếp page RGBA của lab trong ứng dụng trình duyệt, tạo canvas phụ bằng kích thước page, tạo `ImageData` từ bản sao `Uint8ClampedArray` của `page.pixels`, rồi `putImageData`. Canvas phụ ấy có thể dùng làm `pageImage`. Đó là bước upload/copy dữ liệu lúc chuẩn bị tài nguyên, không nên thực hiện lại cho từng sprite mỗi frame.

Canvas 2D vẫn được gọi `drawImage` cho từng sprite trong cách viết này. Trình duyệt có thể tối ưu nội bộ, nhưng mã ứng dụng không nhìn thấy một cách trực tiếp số bind hoặc draw call GPU. Không dùng số lần gọi JavaScript để giả làm số đo GPU.

### 10.2. Renderer GPU tự viết

Phác thảo cơ chế, không phải mã API hoàn chỉnh:

```text
bắt đầu với batch rỗng
cho từng lệnh theo painter order:
    lấy page, UV và trạng thái render
    nếu khác khóa batch hoặc buffer không còn chỗ:
        gửi batch cũ nếu có
        bắt đầu batch mới
    thêm vị trí đỉnh, UV, tint và chỉ số tam giác
kết thúc danh sách:
    gửi batch cuối nếu có
```

Khi gửi một batch, renderer chọn texture page, shader và các trạng thái cần thiết rồi gửi hình học đã gom. Upload texture atlas thường là việc chuẩn bị hoặc thay đổi tài nguyên; cập nhật vertex buffer là việc khác. Không gọi upload toàn bộ texture trong vòng lặp từng sprite.

Nếu shader dùng texture phụ, khóa batch phải phản ánh **cả tập tài nguyên**. “Cùng color atlas” chưa đủ nếu mỗi sprite dùng normal texture khác nhau. Nếu dùng tint per-instance, đừng đưa riêng từng màu vào khóa batch làm mất cơ hội gom mà thiết kế buffer vốn đã hỗ trợ.

## 11. Quy trình đưa atlas vào một nguyên mẫu

### Bước 1: Ghi lại hiện trạng có thể so sánh

Chọn một cảnh có vấn đề cụ thể, chẳng hạn nhiều đồng xu và nhân vật xuất hiện xen kẽ. Ghi bản build, thiết bị, độ phân giải, camera và đường đi kiểm thử. Chụp hình ở các điểm cố định. Có thể giữ chế độ ảnh rời và atlas bằng một cờ cấu hình để so sánh cùng dữ liệu cảnh.

### Bước 2: Giữ sprite ID ổn định

Tách tên sprite khỏi đường dẫn texture vật lý. Hệ thống hoạt ảnh chọn `hero-run-3`; resource manager trả metadata và page. Không sửa logic va chạm hoặc tốc độ cập nhật chỉ để đổi cách lưu ảnh.

### Bước 3: Đóng gói bằng cấu hình rõ ràng

Quy định page size, nền tảng đích, filter, mipmap, color space, nén, trimming và rotation. Ban đầu tắt tính năng mà loader chưa hỗ trợ. Build lỗi ngay nếu ảnh quá lớn, ID trùng hoặc metadata thiếu.

### Bước 4: Nạp ảnh và metadata như một phiên bản thống nhất

Không để metadata mới trỏ vào ảnh atlas cũ còn trong cache. Đặt version hoặc content hash cho gói tài nguyên; cập nhật tham chiếu theo cùng manifest. Nạp và xác nhận thành công trước khi công bố cho scene sử dụng. Nếu thất bại, giữ phiên bản đang hoạt động hoặc hiển thị lỗi tải rõ ràng theo thiết kế sản phẩm.

### Bước 5: Kiểm tra hiển thị trước khi bàn về nhanh hơn

Dùng nền sáng và tối, phóng to/thu nhỏ, camera di chuyển, sprite lật và các frame hoạt ảnh có biên alpha khác nhau. Kiểm tra giao diện, điểm neo, vùng 9-slice nếu có và các đối tượng chồng lên nhau. Atlas là thay đổi tài nguyên đồ họa; collider không nên tự thay đổi theo vùng đã trim.

### Bước 6: Đọc lý do tách batch

Dùng công cụ frame capture hoặc frame debugger của engine để xem các lần vẽ liền kề. Nếu hai sprite cùng page vẫn tách vì material, mask hoặc render target, sửa đúng nguyên nhân trong phạm vi thiết kế. Đừng tiếp tục tăng page size khi texture đã không còn là rào cản.

### Bước 7: Đo lại và chọn phương án

Đối chiếu thời gian CPU chuẩn bị render, thời gian GPU, bộ nhớ texture, thời gian nạp và chất lượng ảnh. Nếu lợi ích không đáng kể nhưng tải màn hình chậm hoặc bộ nhớ tăng mạnh, chia lại nhóm atlas hoặc giữ ảnh rời cho nhóm đó là quyết định hợp lý.

## 12. Đo hiệu quả mà không tự đánh lừa mình

FPS có thể bị giới hạn bởi đồng bộ màn hình hoặc bởi phần việc không liên quan. Từ `60 FPS` lên `60 FPS` không có nghĩa tối ưu vô ích; từ `45 FPS` lên `60 FPS` cũng chưa chứng minh atlas là nguyên nhân nếu đã đổi đồng thời độ phân giải hay số đối tượng.

Nên đo thời gian frame theo mili giây và các thành phần liên quan:

| Chỉ số | Câu hỏi nó giúp trả lời |
| --- | --- |
| CPU render/submission time | Công việc chuẩn bị/gửi lệnh có giảm không? |
| GPU frame time | GPU thực sự hoàn thành nhanh hơn không? |
| Draw calls/batches thực tế | Renderer đã gom theo kỳ vọng chưa? |
| Texture/material state changes | Rào cản nào còn tồn tại giữa các lệnh? |
| Texture memory cư trú | Có phải đang nạp cả page chỉ để dùng một ảnh nhỏ? |
| Thời gian nạp và đỉnh bộ nhớ | Build atlas mới có gây giật khi chuyển màn không? |
| Ảnh so sánh tại cùng trạng thái | Có lỗi điểm neo, màu, viền hoặc thứ tự không? |

Giữ cùng số lượng đối tượng, dữ liệu đầu vào, seed nếu có ngẫu nhiên, camera, độ phân giải, thiết bị và cấu hình build. Chạy sau giai đoạn làm nóng và lặp lại đủ để nhận ra biến thiên. Dùng median và một phân vị cao như p95 của thời gian frame; không báo một frame nhanh nhất làm đại diện.

Không dựng bảng số liệu “trước/sau” như số đo thật nếu chưa chạy profiler. Kết quả `8 -> 1` trong lab là sự thay đổi của **mô hình tài nguyên và batch**, không có đơn vị mili giây và không chuyển được thành phần trăm tăng tốc của game.

Atlas cũng không trực tiếp giảm:

- Số pixel bị vẽ nhiều lần do các lớp trong suốt chồng nhau.
- Độ phức tạp của shader, ánh sáng hoặc hậu kỳ.
- Công việc vật lý, cập nhật gameplay, âm thanh hay mạng.
- Số sprite nhìn thấy nếu chưa có culling.

Nếu cảnh bị giới hạn bởi fill rate vì nhiều hiệu ứng phủ kín màn hình, giảm texture switch có thể không giải quyết nút thắt chính.

## 13. Atlas động và vòng đời tài nguyên

Atlas tĩnh phù hợp với phần lớn tài nguyên biết trước. Atlas động hữu ích khi nội dung chỉ có lúc chạy, ví dụ ảnh đại diện hoặc glyph được sinh theo nhu cầu. Nó có thêm các vấn đề mà packer tĩnh không phải xử lý trong mỗi frame:

- Chỗ trống bị phân mảnh khi thêm/bỏ ảnh.
- Upload một phần texture có thể gây giật hoặc đồng bộ không mong muốn.
- Đóng gói lại làm UV và page của nhiều sprite thay đổi.
- Tài nguyên có thể còn đang được frame trước sử dụng khi hệ thống muốn thu hồi.
- Một handle cũ có thể trỏ nhầm vùng đã cấp lại cho nội dung khác.

Một thiết kế cơ bản dùng handle `{id, generation}` và một bảng tra hiện hành. Khi page hoặc vùng được tái sử dụng, generation thay đổi; handle lỗi thời phải bị từ chối hoặc được tra lại. Không lưu UV vật lý vĩnh viễn trong entity nếu atlas có thể tái bố trí.

Có thể chuẩn bị một phiên bản atlas mới ngoài đường render chính rồi công bố ở ranh giới frame phù hợp, giữ tài nguyên cũ đến khi backend xác nhận không còn dùng. Điều kiện giải phóng chính xác phụ thuộc engine/API và cơ chế đồng bộ; không tự giải phóng chỉ vì CPU đã chuyển sang frame tiếp theo.

Trong nguyên mẫu mới, không thêm atlas động chỉ để đóng vài chục sprite cố định. Build tĩnh dễ tái lập, dễ xác minh và ít công việc runtime hơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Mép sprite lẫn màu hàng xóm khi thu nhỏ | Vành bảo vệ thiếu hoặc không phù hợp filter/mipmap/nén; footprint đọc sang vùng bên cạnh | So sánh từng mức thu nhỏ, kiểm tra pixel vành; tăng bảo vệ hoặc xử lý mip theo từng vùng rồi kiểm tra lại |
| Sprite bị lật dọc | Quy ước trục giữa upload, UV và shader không thống nhất; ảnh bị đảo khi vẽ | Dùng ảnh bốn góc khác màu, xác định đúng chỗ đổi trục và chỉ sửa một điểm chuyển đổi |
| Hoạt ảnh bị rung dù vị trí entity đứng yên | Trim offset hoặc pivot không theo khung nguồn; mỗi frame dùng một gốc cục bộ khác | Khôi phục tọa độ cục bộ bằng `trimOffset - pivot * sourceSize`, so sánh các frame tại cùng điểm neo |
| Một số sprite quay 90 độ | Packer cho xoay nhưng loader bỏ qua cờ xoay; ánh xạ đỉnh/UV không còn đúng | Tắt xoay khi build nếu loader chưa hỗ trợ, hoặc triển khai và kiểm thử nhánh `rotated` trước khi bật |
| Cùng page vẫn nhiều batch | Khác shader, blend, mask, texture phụ hoặc hết buffer; atlas chỉ loại được một rào cản | Xem lý do split của từng cặp lệnh liền kề; sửa đúng khóa trạng thái hoặc dung lượng, không tăng page vô ích |
| Draw call giảm nhưng GPU không nhanh hơn | Nút thắt ở pixel/shader hoặc phần khác; giảm submission không giảm công việc pixel | Đọc riêng CPU/GPU timing và overdraw, giữ nguyên cấu hình khi đo rồi xử lý nút thắt đã xác định |
| Bộ nhớ tăng sau khi dùng atlas | Page thưa, giữ cả nguồn và page, bản sao CPU hoặc nhóm cư trú quá lớn làm tăng dữ liệu thường trú | Kiểm kê tài nguyên resident; tách nhóm theo vòng đời, thu hồi bản sao không cần thiết và đo lại đỉnh bộ nhớ |
| Đúng ở editor, sai trong build | Khác nén, giảm kích thước, variant hoặc thiếu tài nguyên đóng gói khiến dữ liệu đích khác dữ liệu đang xem | Kiểm tra ảnh và metadata đầu ra đúng profile nền tảng, chạy lại trên bản build thay vì chỉ sửa preview |
| Sau cập nhật xuất hiện ảnh của sprite khác | Metadata và ảnh không cùng phiên bản hoặc handle cũ trỏ vùng đã tái sử dụng | Gắn version gói đồng nhất, chỉ công bố khi tải đủ; kiểm tra generation và vô hiệu cache handle cũ |
| Đối tượng che phủ sai sau tối ưu | Sort theo texture phá painter order; hòa trộn alpha cho kết quả khác | Khôi phục thứ tự đúng, batch các đoạn liên tiếp và đối chiếu ảnh ở vị trí các sprite chồng nhau |

Không chữa một triệu chứng bằng cách thay đồng thời mọi thiết lập. Chẳng hạn lỗi viền không tự động có nghĩa UV sai; cần phân biệt ảnh sai ngay ở mức 1:1, sai khi bilinear, hay chỉ sai ở mức mip nhỏ. Mỗi trường hợp hướng tới một nhóm nguyên nhân khác nhau.

## Bài thực hành

### Bài 1: Texture switch và thứ tự

Có chuỗi sprite dùng page `A, A, B, B, A, C`, mọi trạng thái khác giống nhau. Theo mô hình một texture đang hoạt động và chưa bind gì ở đầu chuỗi:

1. Có bao nhiêu lần bind tính cả lần chọn đầu?
2. Có bao nhiêu batch nếu buffer không giới hạn với dữ liệu này?
3. Có được đổi thành `A, A, A, B, B, C` nếu các sprite trong suốt chồng nhau không?

### Bài 2: Tính vùng cấp phát

Sprite nội dung `30 × 18`, vành `g = 2` mỗi phía, đặt vùng cấp phát tại `(40, 8)` trong page `128 × 64`.

1. Vùng cấp phát rộng và cao bao nhiêu?
2. `rect` nội dung là gì?
3. Tính `u0, v0, u1, v1` theo quy ước của bài.

### Bài 3: Batch bị tách dù cùng atlas

Bảy sprite cùng page, thứ tự blend là:

```text
alpha, alpha, add, add, alpha, alpha, alpha
```

Bộ đệm chứa tối đa hai tứ giác mỗi batch. Giữ nguyên thứ tự. Tính số batch và số lần bind texture trong mô hình bài học.

### Bài 4: Biên kích thước và thất bại nguyên tử

Dùng đúng hợp đồng `packAtlas` trong lab: page `64 × 64`, RGBA8, `gutter = 2`, không trim, không xoay. Các ID đều khác nhau và pixel nguồn hợp lệ. Xét ba ca **độc lập**, không cộng dồn tài nguyên giữa các ca:

1. Một sprite `p` kích thước `60 × 60`, ngân sách page `16.384 byte`.
2. Một sprite `q` kích thước `61 × 16`, ngân sách page `32.768 byte`.
3. Hai sprite `r`, `s` đều `60 × 60`, ngân sách page `16.384 byte`, sau đó thử lại với `32.768 byte`.

Với mỗi ca, trả về thành công hay tên lỗi, số page nếu thành công và lý do. Với ca 3 thất bại, giải thích bên gọi có được thay atlas đang dùng bằng một kết quả đóng gói nửa chừng không. Không sửa thuật toán bằng cách tự thu nhỏ sprite hoặc bỏ vành.

### Bài 5: Kiểm tra đánh đổi

Một UI chỉ dùng ba biểu tượng `32 × 32` trong lúc chơi, nhưng chúng bị đóng chung vào page `2048 × 2048` với toàn bộ cửa hàng. Giả sử RGBA8, không mipmap, page phải nạp nguyên vẹn. Hãy tính dữ liệu pixel của page và tổng nội dung ba biểu tượng. Nêu một phương án phân nhóm tốt hơn, cùng một chỉ số cần đo trước khi quyết định.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** Có bốn đoạn `AA | BB | A | C`, nên bốn lần bind và bốn batch trong mô hình. Không được đổi thứ tự tùy ý nếu ảnh trong suốt chồng nhau; cùng số tài nguyên không bảo đảm cùng hình ảnh.

**Bài 2:** Vùng cấp phát `34 × 22`; nội dung tại `(42, 10, 30, 18)`. UV là `u0 = 42/128 = 0,328125`, `v0 = 10/64 = 0,15625`, `u1 = 72/128 = 0,5625`, `v1 = 28/64 = 0,4375`.

**Bài 3:** Các batch là `alpha×2 | add×2 | alpha×2 | alpha×1`, tổng bốn batch. Chỉ một lần chọn texture đầu trong mô hình vì page không đổi. Có thay đổi blend và tách do dung lượng, không có nghĩa có bốn texture khác nhau.

**Bài 4:** Ca 1 thành công với một page: vùng cấp phát là `64 × 64`, bằng đúng giới hạn; điều kiện vượt biên dùng `>` chứ không phải `>=`. Page cần `64 × 64 × 4 = 16.384 byte`, vừa ngân sách. Ca 2 lỗi `oversize sprite: q` vì chiều rộng cấp phát `61 + 4 = 65 > 64`, dù tổng ngân sách đủ hai page; thêm page không giúp một sprite quá rộng. Ca 3 với ngân sách thấp lỗi `page budget exceeded` khi cần page thứ hai; với `32.768 byte` thì thành công hai page, mỗi sprite chiếm trọn một page. Khi lỗi, hàm ném exception và không `return` atlas; bên gọi phải giữ atlas cũ, không công bố dữ liệu nội bộ dở dang. Điều này bảo đảm một bộ metadata không bị công bố trong khi thiếu một phần pixel.

**Bài 5:** Page cần `16 MiB`; ba biểu tượng cần `3 × 32 × 32 × 4 = 12.288 byte = 12 KiB` nội dung RGBA8. Có thể tách UI luôn dùng khỏi UI cửa hàng chỉ nạp khi mở. Đo bộ nhớ texture cư trú và thời gian mở cửa hàng, đồng thời xem số batch để đánh giá đầy đủ. Không kết luận chỉ từ tỷ lệ diện tích vì nhóm UI luôn dùng có thể còn nhiều tài nguyên khác trong sản phẩm thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sắp ảnh nguồn theo kích thước trong packer không bắt buộc sắp lại các sprite trong danh sách render?
2. `CLAMP_TO_EDGE` có biết biên từng `rect` trong atlas không? Vì sao bật nó vẫn có thể thấy bleeding giữa hai sprite?
3. Nhân vật đổi từ `hero-idle-0` sang `hero-idle-1` trên một atlas đã nạp: thông thường cần đổi metadata/UV hay upload lại toàn bộ texture? Vì sao?
4. Vì sao vành extrusion hai texel ở ảnh gốc không phải bảo đảm đúng cho mọi mức mipmap?
5. Khi trim hai frame có biên alpha khác nhau, vì sao pivot phải tham chiếu cùng khung nguồn thay vì tâm của từng phần đã trim?
6. Lab báo bind từ `8` xuống `1`. Có thể suy ra game nhanh gấp tám lần không, và vì sao số lần gọi `drawImage` không thay thế số đo draw call GPU?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Packer quyết định vị trí vật lý trong texture; danh sách render quyết định thứ tự che phủ. Metadata nối ID với vị trí mới nên hai thứ tự độc lập; giữ painter order cho phép atlas thay đổi mà hình ảnh cảnh không đổi.
2. Không. Wrap mode thuộc toàn texture, còn `rect` là quy ước metadata của ứng dụng. Lọc có thể đọc texel cạnh `rect` nhưng vẫn bên trong texture; cần vành, cấu hình lọc/mipmap và kiểm thử phù hợp.
3. Thông thường chỉ tra frame mới và cập nhật `rect`/UV cùng page tương ứng; pixel các frame đã được nạp. Upload lại toàn page mỗi lần đổi frame làm tăng công việc không cần thiết và không phải ý nghĩa của hoạt ảnh bằng atlas tĩnh.
4. Khi thu nhỏ, footprint lấy mẫu ở mức ảnh gốc có thể phủ qua nhiều texel hoặc nhiều vùng, còn chuỗi mip sinh từ cả atlas có thể trộn màu hàng xóm. Cần thiết kế bảo vệ theo mức thu nhỏ cần hỗ trợ, không lấy tham số lab làm bảo đảm GPU.
5. Tâm phần đã trim có thể dịch giữa các frame dù entity không di chuyển. Dùng pivot theo `sourceSize` và cộng đúng trim offset giữ các bộ phận ở cùng tọa độ cục bộ, tránh rung hình.
6. Không. Đó chỉ là số đếm trong mô hình một texture màu, không đo thời gian CPU/GPU hoặc nút thắt khác. Canvas 2D có thể gom hay xử lý nội bộ khác nhau; mỗi lời gọi JavaScript không tương ứng chắc chắn một lệnh GPU. Cần profiler/frame capture trên cấu hình đích để kết luận hiệu năng thực.

</details>

## Checklist trước khi xuất bản

- [ ] Kiểm tra mọi sprite ID duy nhất, kích thước hợp lệ và pixel đủ `w × h × 4` trong dữ liệu RGBA8 của lab.
- [ ] Xác nhận vùng cấp phát đã gồm vành, nằm trong page và không chồng vùng cấp phát khác.
- [ ] Đối chiếu pixel nội dung và toàn bộ vành extrusion, kể cả bốn góc bằng ảnh thử không đồng màu.
- [ ] Xác nhận `rect` chỉ chứa nội dung; UV được tính theo đúng kích thước page và quy ước trục thống nhất.
- [ ] Thử hoạt ảnh nhiều frame để kiểm tra `sourceSize`, trim offset và pivot; tắt hoặc từ chối rotation nếu loader chưa hỗ trợ.
- [ ] Tải metadata và ảnh cùng version trước khi công bố; thử lỗi tải hoặc build để bảo đảm vẫn giữ bộ đang hoạt động.
- [ ] So sánh ảnh trước/sau ở cảnh alpha chồng nhau, xác nhận thứ tự sprite sau batching không đổi.
- [ ] Kiểm tra khóa batch phản ánh các trạng thái thực sự cần thiết và thử giới hạn dung lượng buffer.
- [ ] Thử nền sáng/tối và các mức phóng to/thu nhỏ cần hỗ trợ để phát hiện bleeding, lỗi filter, mipmap hoặc nén.
- [ ] Tính bộ nhớ theo định dạng page, mip và bản sao thực tế; kiểm tra cả giới hạn kích thước lẫn ngân sách, không dùng dung lượng PNG thay thế.
- [ ] Chạy kiểm thử nhiều page, sprite vừa khít/vượt page, ID trùng, vượt ngân sách và cảnh rỗng theo hợp đồng từng hàm.
- [ ] Đo CPU/GPU time, bộ nhớ cư trú và thời gian nạp trên cùng bản build/cấu hình đích; ghi rõ số mô hình khác số profiler.

## 14. Kết luận

Sprite atlas hiệu quả khi giảm được rào cản tài nguyên trong chuỗi vẽ thực, trong khi vẫn phù hợp với vòng đời nạp và ngân sách bộ nhớ. Một triển khai vững cần ba lớp nhất quán:

1. **Dữ liệu:** pixel, vùng bảo vệ và metadata cùng mô tả đúng một sprite.
2. **Kết xuất:** giữ thứ tự hiển thị, dùng UV đúng và chỉ gom trạng thái tương thích.
3. **Đánh giá:** đo thời gian, bộ nhớ và chất lượng trên cấu hình đích.

Hãy bắt đầu bằng atlas tĩnh, ID ổn định và loader hỗ trợ rõ những tính năng đang dùng. Sau đó đọc lý do batch bị tách và tối ưu đúng nút thắt. Ít file ảnh hơn là thay đổi về cách tổ chức; ít công việc render hơn mà hình ảnh vẫn đúng mới là kết quả cần đạt.

## Tài liệu tham khảo

1. [MDN Web Docs — WebGL best practices](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices)
   - Tra phần batching draw calls và texture atlasing để đối chiếu lý do giảm thay đổi tài nguyên; không coi khuyến nghị là bảo đảm tăng tốc cho mọi renderer.
2. [Unity 6.3 Manual — Sprite Atlas Inspector window reference](https://docs.unity.com/en-us/engine/6000.3/manual/unity2d/sprite/atlas/sprite-atlas-reference)
   - Tra ý nghĩa Padding, Alpha Dilation, Allow Rotation, mipmap, filter và cấu hình nền tảng; phân biệt quy ước công cụ với vành `g` trên mỗi phía của lab.
3. [MDN Web Docs — WebGLRenderingContext.texParameter](https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/texParameter)
   - Tra các tham số lấy mẫu, wrap và mức mip; dùng khi kiểm tra thiết lập texture thay vì kỳ vọng sampler biết các vùng sprite.
4. [MDN Web Docs — CanvasRenderingContext2D.drawImage](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/drawImage)
   - Tra dạng chín đối số, hình chữ nhật nguồn/đích và kích thước nội tại của ảnh để triển khai loader Canvas 2D đúng hợp đồng.
5. [Unity 6.0 Manual — Introduction to batching meshes](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/reduce-draw-calls/draw-call-batching/draw-call-batching)
   - Tra ràng buộc sắp xếp đối tượng trong suốt và giới hạn batching của hệ thống mesh được mô tả; không đánh đồng nó với mọi đường render sprite hoặc mô hình lab.
6. [MDN Web Docs — WebGL constants](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/Constants)
   - Tra `MAX_TEXTURE_SIZE` và các hằng API khi kiểm tra năng lực nền tảng; giới hạn kích thước hỗ trợ vẫn khác ngân sách bộ nhớ có thể cấp phát.
