# Thiết kế đồ họa điểm ảnh với tỷ lệ hiển thị phù hợp

> **Trọng tâm bài học:** Thiết kế chuỗi hiển thị pixel art từ tài sản và khung logic đến viewport, đồng thời ánh xạ input ngược đúng chuỗi đó. **Nguyên tắc cốt lõi:** Giữ đơn vị và trạng thái mô phỏng tách khỏi phép phóng hình; ưu tiên lưới điểm ảnh nhất quán nhưng công bố rõ đánh đổi khi kích thước đích không cho phép phóng nguyên.

## Mục tiêu học tập

- Phân biệt điểm ảnh nguồn, điểm ảnh logic, CSS pixel và điểm ảnh của bộ đệm xuất hình.
- Chọn độ phân giải thiết kế theo lượng thông tin cần thấy và kích thước tài sản.
- Tính hệ số phóng nguyên, vùng chơi và dải trống mà không kéo méo hình.
- Giải thích vì sao nearest-neighbor chưa đủ để hình có lưới ổn định và xác định trường hợp phải chấp nhận đánh đổi thay vì gọi mọi cấu hình là “pixel-perfect”.
- Giữ số thực cho mô phỏng nhưng căn lưới ở bước vẽ khi phong cách yêu cầu.
- Viết và kiểm chứng ví dụ Canvas độc lập có chế độ so sánh, resize và bắt vị trí con trỏ đúng.

## 1. Bài toán không chỉ là làm cho ảnh hết mờ

Một nhân vật 16 × 16 điểm ảnh trông rõ trong phần mềm vẽ nhưng vào game lại có đường viền lúc dày lúc mỏng. Khi đứng yên nhân vật đẹp; khi camera di chuyển, hàng gạch phía sau nhấp nháy. Trên màn hình laptop hình cân đối, còn trên điện thoại hình bị kéo ngang hoặc mất một phần giao diện. Đây là các lỗi khác nhau, không phải một lỗi chung có thể chữa bằng cách xuất ảnh lớn hơn.

**Đồ họa điểm ảnh (pixel art)** dùng vị trí và quan hệ giữa những ô màu rời rạc làm một phần của thiết kế. Vì vậy, pipeline hiển thị phải giữ được ý đồ của các ô màu đó. Bài học này xây một pipeline 2D từ ảnh nguồn đến vùng hiển thị, chọn tỷ lệ phóng phù hợp, xử lý camera và ánh xạ chuột ngược về hệ tọa độ game.

Trong phạm vi GAME_DEVELOPMENT_FUNDAMENTALS, mục tiêu không phải tạo bộ lọc đồ họa phức tạp. Mục tiêu là có một nguyên mẫu đủ đáng tin để đánh giá luật chơi, chuyển động, khoảng cách và khả năng đọc tình huống trên nhiều kích thước cửa sổ. Hình ảnh bị biến dạng có thể khiến người chơi hiểu sai cả tốc độ lẫn phạm vi tương tác.

**Kiến thức nên có:** tọa độ 2D, khái niệm camera, vòng lặp cập nhật/vẽ, JavaScript cơ bản và cách mở một tệp HTML trong trình duyệt. Không cần engine hay ảnh tải ngoài.

## 2. Thống nhất đơn vị trước khi chọn con số

### 2.1. Bốn loại “pixel” thường bị trộn lẫn

| Khái niệm | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Texel hoặc điểm ảnh nguồn | Một ô màu trong ảnh/sprite gốc | Một mắt nhân vật chiếm 1 texel |
| Điểm ảnh logic | Một ô trong khung hình thiết kế trước khi phóng | Game dựng cảnh ở 320 × 180 |
| CSS pixel | Đơn vị bố trí phần tử trên trang web | Canvas rộng 800 CSS px |
| Điểm ảnh bộ đệm | Một ô trong bitmap mà Canvas xuất ra | `canvas.width = 1600` |

Điểm ảnh vật lý của màn hình là lớp tiếp theo sau bộ đệm và bộ tổng hợp của hệ điều hành/trình duyệt. Trong cách thiết lập thông thường, chúng ta tạo bộ đệm gần với kích thước CSS nhân `devicePixelRatio` để giảm một bước co giãn không mong muốn. Không được suy ra mọi điểm ảnh bộ đệm luôn ánh xạ tuyệt đối một-một với màn hình trong mọi chế độ zoom, trình chiếu hay compositor.

Theo MDN, `devicePixelRatio` mô tả tỷ số giữa độ phân giải theo điểm ảnh vật lý và theo CSS pixel; giá trị không bắt buộc là số nguyên, và page zoom có thể làm nó thay đổi. Vì thế, CSS scale nguyên chưa đủ để kết luận scale đến màn hình cũng nguyên. Xem [tài liệu devicePixelRatio](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio).

Ví dụ:

- Ảnh nhân vật có 16 × 16 texel.
- Quy ước 1 texel tương ứng 1 điểm ảnh logic nên nhân vật cao 16 điểm logic.
- Khung hình logic là 320 × 180; nhân vật cao khoảng 8,9% khung hình.
- Phóng khung hình 4 lần vào bộ đệm thì nhân vật cao 64 điểm ảnh bộ đệm.
- Nếu một bước CSS khác tiếp tục phóng bitmap theo tỷ lệ 1,25, kết quả cuối không còn là phép nhân 4 đơn giản.

Một biến tên `width` không cho biết nó thuộc lớp nào. Trong mã nên dùng những tên như `logicalWidth`, `backingWidth`, `rect.width`, `viewport.width` thay vì dùng chung `screenWidth` cho tất cả.

### 2.2. Thế giới không bắt buộc đo bằng điểm ảnh

Một tile có thể rộng 16 điểm ảnh logic nhưng rộng 1 đơn vị thế giới. Nếu quy ước mật độ là 16 điểm ảnh logic cho 1 đơn vị thế giới thì một nhân vật rộng 0,75 đơn vị sẽ được vẽ rộng 12 điểm logic.

Cần ghi rõ:

```text
kích thước nguồn → mật độ tài sản → kích thước trong thế giới
→ camera → khung hình logic → vùng xuất trong bộ đệm
```

Không dùng hệ số phóng màn hình để đổi kích thước collider. Cửa sổ lớn gấp đôi không làm nhân vật nhảy xa gấp đôi trong thế giới. Đây là ranh giới quan trọng giữa quy tắc game và cách trình bày.

### 2.3. Một hợp đồng hình ảnh nhỏ nhưng hữu ích

Trước khi sản xuất nhiều ảnh, ghi một bảng quy ước của dự án. Một ví dụ học tập:

| Quyết định | Giá trị ví dụ | Lý do |
|---|---|---|
| Khung hình logic | 320 × 180 | Tỷ lệ 16:9, đủ chỗ cho cảnh và HUD |
| Kích thước tile | 16 × 16 | Có thể thấy khoảng 20 cột tile |
| Chiều cao nhân vật | 24 điểm logic | Dễ nhận tư thế ở kích thước chơi |
| Nét viền chủ đạo | 1 điểm logic | Nhất quán giữa nhân vật và vật thể |
| Phóng khung hình | Số nguyên nếu đủ chỗ | Giữ độ rộng các ô đồng đều |
| Cửa sổ quá nhỏ | Fit có cảnh báo hoặc giới hạn tối thiểu | Không âm thầm cắt nội dung |
| Chữ giao diện | Lớp UI riêng hoặc bitmap font đã kiểm tra | Không hy sinh khả năng đọc chỉ để “retro” |

Các con số này không phải tiêu chuẩn chung. Một game cần thấy nhiều đơn vị trên bản đồ có thể cần khung logic cao hơn; game có nhân vật lớn và ít thông tin có thể dùng thấp hơn.

## 3. Chọn độ phân giải thiết kế từ trải nghiệm chơi

### 3.1. Bắt đầu từ cảnh khó đọc nhất

Đừng chọn 320 × 180 chỉ vì nhiều ví dụ dùng nó. Hãy vẽ trước một ảnh thử có:

1. Nhân vật ở kích thước thực khi chơi.
2. Vật thể tương tác nhỏ nhất và vật thể quan trọng xa nhất.
3. Địa hình dễ nhầm với nhân vật nhất.
4. HUD ở trạng thái có nhiều thông tin.
5. Hiệu ứng che khuất nhiều nhất trong phạm vi nguyên mẫu.

Xem ảnh ở 1× và ở kích thước cửa sổ thực tế. Nếu một chiếc chìa khóa chỉ còn một điểm sáng không phân biệt được với nền, phóng to toàn bộ màn hình không tạo thêm thông tin hình dạng cho nó. Cần đổi thiết kế silhouette, độ tương phản, kích thước hoặc mật độ hình ảnh.

Với khung rộng `Lw` và tile rộng `T`, số cột nhìn thấy xấp xỉ `Lw / T`. Khung 320 điểm với tile 16 điểm nhìn được 20 cột. Nếu luật chơi yêu cầu thấy đồng thời hai mốc cách nhau 26 tile thì cần đổi bố cục, camera hoặc độ phân giải logic; không nên chỉ thu nhỏ riêng nhân vật.

### 3.2. Một vài ứng viên để so sánh

| Khung logic | Đặc điểm để cân nhắc | Khi xuất 1920 × 1080 |
|---|---|---|
| 256 × 144 | Điểm ảnh thô hơn, ít không gian thông tin | 7× được 1792 × 1008, còn dải trống |
| 320 × 180 | Mức chi tiết vừa phải trong ví dụ 16:9 | 6× vừa khít |
| 384 × 216 | Có thêm không gian cho chi tiết | 5× vừa khít |
| 640 × 360 | Nhiều thông tin hơn nhưng sản xuất ảnh có thể tốn hơn | 3× vừa khít |

Không so sánh chỉ bằng tổng số điểm ảnh. Nếu vẫn dùng sprite cao 16 điểm trong khung 640 × 360, nhân vật sẽ nhỏ tương đối hơn so với khung 320 × 180. Nếu phóng sprite 2× trong khung mới, bạn đang chủ động dùng một lưới tài sản thô hơn lưới khung hình. Điều đó có thể đẹp, nhưng phải nhất quán và có chủ đích.

### 3.3. Tỷ lệ khung hình là quyết định về thông tin

Ba chính sách phổ biến:

- **Giữ toàn bộ khung thiết kế:** phóng đồng đều, phần thừa thành dải trống. Lượng thông tin chiến thuật không đổi.
- **Mở rộng vùng nhìn:** giữ mật độ nhưng hiển thị thêm thế giới ở cạnh. Cần xét người chơi màn hình rộng có lợi thế hay không, nhất là khi thử nhiều người.
- **Lấp đầy bằng cách cắt:** phóng cho kín rồi bỏ bớt cảnh ở cạnh. Chỉ phù hợp nếu vùng quan trọng nằm trong vùng an toàn đã xác định.

Kéo dãn độc lập theo ngang và dọc là lựa chọn thứ tư nhưng thường không phù hợp với tài sản điểm ảnh cần ô vuông: đường tròn thành ellipse và tile vuông thành chữ nhật. Bài này dùng chính sách giữ toàn bộ khung, không thay đổi luật chơi theo cửa sổ.

Tài liệu [Multiple resolutions của Godot](https://docs.godotengine.org/en/stable/tutorials/rendering/multiple_resolutions.html) cũng phân biệt kích thước thiết kế với kích thước cửa sổ thực và trình bày các chính sách co giãn. Khi dùng engine, cần hiểu hợp đồng tọa độ tương ứng thay vì sao chép một cấu hình theo tên.

## 4. Tính phóng nguyên và phần dải trống

### 4.1. Công thức cơ bản

Gọi:

- `Lw`, `Lh`: chiều rộng, cao logic, là số nguyên dương.
- `Aw`, `Ah`: chiều rộng, cao khả dụng của bộ đệm xuất, cũng là số nguyên dương.
- `sFit = min(Aw / Lw, Ah / Lh)`: tỷ lệ lớn nhất để giữ toàn bộ khung.
- `k = floor(sFit)`: hệ số phóng nguyên lớn nhất vừa vùng khả dụng.

Nếu `k ≥ 1`:

```text
Vw = Lw × k
Vh = Lh × k
Ox = floor((Aw − Vw) / 2)
Oy = floor((Ah − Vh) / 2)
```

`Vw`, `Vh` là kích thước viewport; `Ox`, `Oy` là góc trái trên của nó trong bộ đệm. Mỗi điểm logic được biểu diễn bởi một khối `k × k` điểm bộ đệm, nếu phép lấy mẫu và biến đổi trước đó giữ đúng lưới.

Khi phần thừa là số lẻ, hai bên lệch nhau một điểm bộ đệm. Không cần đặt viewport ở nửa điểm để “cân tuyệt đối”: mất cân bằng một điểm ở dải trống thường tốt hơn làm toàn bộ hình lệch lưới.

Ví dụ khung logic 320 × 180:

| Bộ đệm khả dụng | `sFit` | `k` | Viewport | Dải trái/phải | Dải trên/dưới |
|---|---:|---:|---|---|---|
| 1280 × 720 | 4 | 4 | 1280 × 720 | 0 / 0 | 0 / 0 |
| 1366 × 768 | ≈ 4,267 | 4 | 1280 × 720 | 43 / 43 | 24 / 24 |
| 853 × 480 | ≈ 2,666 | 2 | 640 × 360 | 106 / 107 | 60 / 60 |
| 2560 × 1440 | 8 | 8 | 2560 × 1440 | 0 / 0 | 0 / 0 |

Với 853 × 480, dùng fit khoảng 2,666× sẽ tận dụng được nhiều diện tích hơn, nhưng không thể cho mọi cột nguồn cùng chiếm một số nguyên điểm ảnh bộ đệm. Một số cột sẽ khác độ rộng khi lấy mẫu nearest, hoặc màu sẽ hòa khi dùng nội suy. Đây là đánh đổi hình học, không phải thiếu một thiết lập bí mật.

### 4.2. Đừng biến `k = 0` thành lỗi bị che giấu

Nếu vùng khả dụng là 240 × 135 và khung logic là 320 × 180, `sFit = 0,75`, `k = 0`. Viết `Math.max(1, k)` khiến khung 320 × 180 tràn ra khỏi vùng 240 × 135. Bạn vừa chuyển chính sách “giữ toàn bộ” thành “cắt bớt” mà không nói rõ.

Có ba cách xử lý hợp lý tùy sản phẩm:

1. Đặt kích thước cửa sổ tối thiểu nếu nền tảng cho phép và vẫn bảo đảm UI truy cập được.
2. Chuyển sang fit phân số khi quá nhỏ, chấp nhận không giữ lưới đồng đều và thông báo chế độ.
3. Thiết kế một bố cục/độ phân giải logic khác dành cho thiết bị nhỏ, có kiểm thử riêng.

Ví dụ thực hành chọn cách 2. Nó vẫn hiển thị toàn bộ cảnh và ghi rõ “fallback”; không gọi chế độ này là phóng nguyên. Khi thu nhỏ, chi tiết một điểm có thể biến mất: nearest không thể giữ đủ tất cả chi tiết nếu số ô đích ít hơn số ô nguồn.

### 4.3. Vì sao cần cả scale và offset?

Một viewport 640 × 360 nằm giữa bộ đệm 853 × 480 không bắt đầu ở `(0, 0)` mà ở `(106, 60)`. Khi xử lý chuột, nếu chỉ chia tọa độ cho 2 mà quên trừ offset, điểm nhấn lệch 53 điểm logic theo ngang và 30 điểm theo dọc.

Dải trống cũng không phải một phần bản đồ. Không clamp chuột ở dải trống vào ô ngoài cùng rồi cho phép tương tác. Hãy trả về “không có điểm trong vùng chơi”, trừ khi thiết kế cố ý đặt UI ở đó.

## 5. Lọc ảnh, lưới vẽ và tính nhất quán tài sản

### 5.1. Nearest và bilinear giải quyết hai yêu cầu khác nhau

**Nearest-neighbor** lấy màu theo điểm nguồn lân cận mà không trộn mượt qua biên như bộ lọc tuyến tính. Nó thường phù hợp khi cần giữ những ô màu tách bạch của pixel art. **Bilinear** có thể tạo màu trung gian quanh biên; điều đó hữu ích cho nhiều loại ảnh nhưng dễ làm nét một điểm trông mềm.

Với Canvas 2D, `imageSmoothingEnabled = false` tắt làm mượt khi vẽ ảnh có co giãn. Mặc định thuộc tính này là `true`; xem [tài liệu Canvas imageSmoothingEnabled](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/imageSmoothingEnabled). Thiết lập phải được áp dụng trên context thực hiện bước phóng ảnh, không chỉ trên context tạo ảnh nguồn.

`image-rendering` của CSS tác động đến bước trình bày ảnh/phần tử ở CSS, khác với thao tác `drawImage` bên trong Canvas. Giá trị `pixelated` là một gợi ý chọn thuật toán hiển thị theo CSS, không phải một cam kết rằng mọi tỷ lệ phân số sẽ có ô màu bằng nhau. Chi tiết và mức hỗ trợ từng giá trị được mô tả ở [MDN image-rendering](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/image-rendering).

### 5.2. Tắt làm mượt không sửa được mọi nguyên nhân

Một pipeline vẫn có thể không ổn định nếu:

- Ảnh nguồn đã bị làm mờ trước khi đưa vào game.
- Sprite được vẽ rộng 17,5 điểm logic hoặc đặt tại tọa độ phân số.
- Camera khiến các tile ở vị trí nửa điểm logic.
- Khung logic đã được phóng nguyên nhưng CSS lại kéo nó thêm một tỷ lệ phân số.
- Một lớp hậu kỳ, zoom trang hoặc compositor tạo thêm bước resample.
- Xoay sprite một góc không giữ được lưới vuông gốc.

Nearest ở bước cuối không khôi phục màu/chi tiết đã mất ở bước trước. Vì vậy cần kiểm tra lần lượt từng chặng, không bật tắt nhiều thiết lập cùng lúc.

### 5.3. Mật độ và nét viền phải cùng một ngôn ngữ

Nếu nhân vật có nét viền 1 điểm nguồn, một vật trang trí được vẽ ở mật độ gấp đôi rồi thu nhỏ 0,5× có thể có nét mảnh khác hẳn. Khi đứng cạnh nhau, hai ảnh không giống cùng một thế giới dù dùng chung palette.

Một quy trình tài sản thực dụng:

1. Chọn mật độ chuẩn, kích thước tile và chiều cao nhân vật tham chiếu.
2. Vẽ ở kích thước nguồn dự định sử dụng, không chỉ ở mức zoom lớn trong trình biên tập.
3. Kiểm tra silhouette bằng mảng màu phẳng trước khi thêm chi tiết.
4. Dùng độ tương phản để phân lớp nền, vật cản và vật tương tác.
5. Xuất ảnh không mất dữ liệu như PNG khi cần giữ màu và alpha chính xác.
6. Kiểm tra kích thước cắt frame, pivot và khoảng trống quanh frame khi nhập vào game.
7. Duyệt lại ảnh trong cảnh chuyển động, không nghiệm thu chỉ bằng ảnh đứng riêng.

Không có số màu “đúng” cho mọi game. Palette hạn chế có thể giúp nhất quán, nhưng không thay thế khả năng phân biệt đối tượng. Cũng không nên chỉ dùng màu để báo trạng thái; thêm hình dạng, biểu tượng hoặc chuyển động khi thông tin quan trọng.

### 5.4. Atlas và viền lạ

Nếu dùng sprite atlas, hãy để ý vùng cắt có vô tình lấy cạnh của sprite bên cạnh hay không. Padding/extrusion phù hợp có thể cần thiết khi có lọc, mipmap hoặc tọa độ lấy mẫu không lý tưởng. Không sửa lỗi bleeding bằng cách tăng kích thước collider hoặc kéo rộng sprite lên một điểm: đó là sửa sai lớp.

Một tile có khe hở cũng có thể do góc đặt tile bị làm tròn độc lập theo cách khác nhau. Với các tile liền nhau, dùng cùng một phép biến đổi và cùng kích thước nguyên; không tính cạnh trái và chiều rộng qua hai chuỗi làm tròn không tương thích.

## 6. Chuyển động mượt và lưới điểm ảnh là một đánh đổi thật

### 6.1. Không làm tròn trạng thái mô phỏng mỗi frame

Giả sử vận tốc là 18 điểm logic/giây, cập nhật 60 lần/giây. Mỗi lần vật thể đi 0,3 điểm. Nếu cập nhật bằng:

```js
// Sai cho mô phỏng này: phần dịch chuyển nhỏ có thể bị mất liên tục.
x = Math.round(x + velocity * dt);
```

thì vị trí có thể không đổi ở mỗi bước khi gia số dưới 0,5. Tốc độ trở thành hàm của tần số cập nhật và cách làm tròn, không còn đúng thiết kế.

Thay vào đó:

```js
// Trạng thái giữ số thực.
x += velocity * dt;

// Chỉ lượng tử hóa biểu diễn khi chế độ hình ảnh cần.
const drawX = Math.round(x);
```

Vật thể vẫn di chuyển đúng quãng đường trong mô phỏng. Tuy nhiên, hình vẽ sẽ có những frame đứng lại rồi nhảy một điểm logic. Đó là kết quả tự nhiên của lưới rời rạc, không nên hứa vừa giữ lưới thô tuyệt đối vừa có vô hạn vị trí trung gian.

### 6.2. Camera là một phần của bài toán

Một cách nhất quán là làm tròn camera để lấy `renderCameraX`, làm tròn tọa độ vẽ của vật thể, rồi lấy hiệu hai số nguyên:

```js
const renderCameraX = Math.round(cameraX);
const spriteScreenX = Math.round(worldX) - renderCameraX;
```

Tất cả tile nền phải dùng cùng `renderCameraX`. Không để nền dùng camera chưa làm tròn trong khi nhân vật dùng camera đã làm tròn. Khi nhấn chuột để tương tác với thế giới, ánh xạ qua camera dùng để vẽ frame đó, nếu mục tiêu là trùng hình hiển thị.

`round(worldX) - round(cameraX)` và `round(worldX - cameraX)` không luôn bằng nhau. Ví dụ `worldX = 10,4`, `cameraX = 0,6`: cách đầu cho 9, cách sau cho 10. Không có lý do để trộn hai cách tùy đối tượng mà không có chủ đích. Cần chọn một hợp đồng để tránh các phần cơ thể hoặc vật đính kèm rung tương đối.

### 6.3. Xoay và hiệu ứng có thể cố ý phá lưới

Xoay 90° quanh pivot phù hợp giữ được lưới vuông của ảnh vuông; xoay góc bất kỳ thường đòi hỏi lấy mẫu lại. Một số hướng lựa chọn:

- Vẽ sẵn các hướng cần thiết.
- Chấp nhận răng cưa và đổi độ dày nét ở những hướng trung gian.
- Dùng phong cách lai: thế giới điểm ảnh nhưng hiệu ứng/UI ở độ phân giải khác.

Phong cách lai không tự động là sai. Điều cần tránh là tuyên bố một quy tắc tuyệt đối nhưng pipeline thực tế vi phạm nó ở những chỗ người chơi dễ thấy nhất. Hiệu ứng phát sáng, chữ hệ thống hoặc camera mềm có thể có lý do riêng, cần được nghiệm thu như quyết định hình ảnh.

## 7. Ví dụ hoàn chỉnh: phòng thử tỷ lệ hiển thị

### 7.1. Mục tiêu và cách chạy

Lưu toàn bộ đoạn sau thành `pixel-scale-lab.html`, mở bằng trình duyệt có Canvas 2D. Không cần máy chủ, thư viện hay kết nối mạng. Nguyên mẫu tự vẽ sprite bằng ô màu để loại bỏ các biến số tải ảnh và thiết lập importer.

Khung logic cố định là **160 × 96**, thế giới rộng 512 điểm logic. Robot tự đi qua lại; camera bám theo trong giới hạn thế giới. Các điều khiển cho phép:

- So sánh phóng nguyên với fit phân số.
- Bật/tắt làm mượt khi phóng khung hình.
- Bật/tắt căn lưới ở bước vẽ cảnh.
- Tạm dừng để quan sát chi tiết hoặc resize cửa sổ.
- Di chuột để thấy ô trong vùng chơi; dải trống không nhận ô.

Kích thước 160 × 96 được chọn để thí nghiệm dễ thấy, không phải khuyến nghị chung cho một sản phẩm. Nhãn và điều khiển nằm ngoài Canvas để chữ vẫn đọc được bằng cơ chế hiển thị thông thường của trình duyệt.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử tỷ lệ pixel art</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0; padding: 16px; background: #10151e; color: #eaf0f5;
      font: 16px/1.5 system-ui, sans-serif;
    }
    main { max-width: 1040px; margin: auto; }
    h1 { font-size: 1.45rem; }
    fieldset {
      display: flex; flex-wrap: wrap; gap: 12px; align-items: center;
      border: 1px solid #657184; margin-bottom: 12px;
    }
    label { display: inline-flex; gap: 6px; align-items: center; }
    select, button { font: inherit; }
    #stage { width: 100%; height: 54vh; min-height: 140px; }
    #screen {
      display: block; width: 100%; height: 100%;
      image-rendering: pixelated; background: #020306;
    }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; font-size: 14px; }
    .note { color: #c7d6e6; }
  </style>
</head>
<body>
<main>
  <h1>Phòng thử tỷ lệ pixel art</h1>
  <fieldset>
    <legend>Chế độ hiển thị</legend>
    <label>Tỷ lệ
      <select id="mode">
        <option value="integer">Ưu tiên số nguyên</option>
        <option value="fit">Fit toàn vùng</option>
      </select>
    </label>
    <label><input id="smooth" type="checkbox"> Làm mượt bước phóng</label>
    <label><input id="snap" type="checkbox" checked> Căn lưới khi vẽ</label>
    <button id="pause" type="button">Tạm dừng</button>
  </fieldset>
  <div id="stage">
    <canvas id="screen" width="160" height="96"
      aria-label="Cảnh robot điểm ảnh tự đi qua lại trên mặt đất">
      Trình duyệt cần hỗ trợ Canvas 2D để xem cảnh thử.
    </canvas>
  </div>
  <pre id="info"></pre>
  <p class="note">Di chuột lên cảnh; vùng đen ngoài cảnh không có ô logic.
    Đổi kích thước cửa sổ và zoom trang để xem số liệu thay đổi.
    Phóng nguyên được tính trong bộ đệm, không phải bằng CSS scale.</p>
</main>
<script>
"use strict";
// 1. Hình học thuần, không đọc DOM.
function computeViewport(aw, ah, lw, lh, mode = "integer") {
  if (![aw, ah, lw, lh].every(n => Number.isInteger(n) && n > 0)) {
    throw new RangeError("Các kích thước phải là số nguyên dương");
  }
  if (mode !== "integer" && mode !== "fit") {
    throw new RangeError("Chế độ không hợp lệ");
  }
  const fit = Math.min(aw / lw, ah / lh);
  const k = Math.floor(fit);
  const integral = mode === "integer" && k >= 1;
  const scale = integral ? k : fit;
  const width = lw * scale;
  const height = lh * scale;
  return {
    x: integral ? Math.floor((aw - width) / 2) : (aw - width) / 2,
    y: integral ? Math.floor((ah - height) / 2) : (ah - height) / 2,
    width, height, scale, sourceW: lw, sourceH: lh,
    fallback: mode === "integer" && !integral,
    integral
  };
}
function pointToLogical(clientX, clientY, rect, bw, bh, viewport) {
  if (!(rect.width > 0 && rect.height > 0)) return null;
  const bx = (clientX - rect.left) * bw / rect.width;
  const by = (clientY - rect.top) * bh / rect.height;
  const x = (bx - viewport.x) / viewport.scale;
  const y = (by - viewport.y) / viewport.scale;
  if (x < 0 || y < 0 || x >= viewport.sourceW || y >= viewport.sourceH) {
    return null;
  }
  return { x, y };
}
// 2. Khởi tạo canvas.
const LW = 160, LH = 96, WORLD_W = 512;
const screen = document.querySelector("#screen");
const output = screen.getContext("2d");
const scene = document.createElement("canvas");
scene.width = LW; scene.height = LH;
const g = scene.getContext("2d");
if (!output || !g) throw new Error("Không lấy được Canvas 2D");
const mode = document.querySelector("#mode");
const smooth = document.querySelector("#smooth");
const snap = document.querySelector("#snap");
const pause = document.querySelector("#pause");
const info = document.querySelector("#info");
const state = { x: 24, direction: 1, speed: 18, paused: false };
let last = null, lastInfo = -Infinity, pointer = null;
const robot = [
  "..222222..", 
  ".21111112.",
  ".21311312.",
  ".21111112.",
  "..222222..",
  "...4444...",
  "..244442..",
  "..244442..",
  "...2222...",
  "..22..22..",
  "..11..11..",
  ".222..222."
];
const palette = { "1": "#cbe5ef", "2": "#22364f", "3": "#11202c",
                  "4": "#f7bc63" };
function clamp(n, a, b) { return Math.max(a, Math.min(b, n)); }
pause.addEventListener("click", () => {
  state.paused = !state.paused;
  pause.textContent = state.paused ? "Tiếp tục" : "Tạm dừng";
});
screen.addEventListener("pointermove", event => {
  pointer = { x: event.clientX, y: event.clientY };
});
screen.addEventListener("pointerleave", () => { pointer = null; });
document.addEventListener("visibilitychange", () => { last = null; });
function update(dt) {
  if (state.paused) return;
  state.x += state.direction * state.speed * dt;
  const lo = 24, hi = WORLD_W - 24;
  if (state.x > hi) {
    state.x = hi - (state.x - hi); state.direction = -1;
  } else if (state.x < lo) {
    state.x = lo + (lo - state.x); state.direction = 1;
  }
}
function drawRobot(x, y) {
  for (let row = 0; row < robot.length; row++) {
    for (let col = 0; col < robot[row].length; col++) {
      const color = palette[robot[row][col]];
      if (!color) continue;
      g.fillStyle = color;
      g.fillRect(x + col, y + row, 1, 1);
    }
  }
}
function drawScene(camera, hit) {
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.imageSmoothingEnabled = false;
  g.fillStyle = "#aac8cf"; g.fillRect(0, 0, LW, LH);
  g.save();
  g.translate(-camera, 0);
  for (let x = 0; x < WORLD_W; x += 16) {
    g.fillStyle = (x / 16) % 2 ? "#476274" : "#577586";
    g.fillRect(x, 36, 15, 44);
    g.fillStyle = "#c4d5da";
    g.fillRect(x + 3, 41, 1, 19);
    g.fillStyle = "#2b4e45"; g.fillRect(x, 80, 16, 16);
    g.fillStyle = "#80b56a"; g.fillRect(x, 80, 16, 2);
    g.fillStyle = "#41685a"; g.fillRect(x + 7, 86, 1, 1);
  }
  const drawX = snap.checked ? Math.round(state.x) : state.x;
  drawRobot(drawX - 5, 68);
  g.restore();
  if (hit) {
    const x = Math.floor(hit.x), y = Math.floor(hit.y);
    g.fillStyle = "#ffe66b";
    g.fillRect(x, y, 1, 1);
  }
}
function frame(now) {
  const dt = last === null ? 0 : Math.min((now - last) / 1000, 0.05);
  last = now;
  update(dt);
  const rect = screen.getBoundingClientRect();
  if (!(rect.width > 0 && rect.height > 0)) {
    requestAnimationFrame(frame); return;
  }
  const dpr = window.devicePixelRatio || 1;
  const bw = Math.max(1, Math.round(rect.width * dpr));
  const bh = Math.max(1, Math.round(rect.height * dpr));
  if (screen.width !== bw || screen.height !== bh) {
    screen.width = bw; screen.height = bh;
  }
  const view = computeViewport(bw, bh, LW, LH, mode.value);
  const hit = pointer
    ? pointToLogical(pointer.x, pointer.y, rect, bw, bh, view) : null;
  const desiredCamera = clamp(state.x - LW / 2, 0, WORLD_W - LW);
  const renderCamera = snap.checked ? Math.round(desiredCamera) : desiredCamera;
  drawScene(renderCamera, hit);
  output.setTransform(1, 0, 0, 1, 0, 0);
  output.imageSmoothingEnabled = smooth.checked;
  output.fillStyle = "#020306"; output.fillRect(0, 0, bw, bh);
  output.drawImage(scene, view.x, view.y, view.width, view.height);
  if (now - lastInfo > 150) {
    const location = hit
      ? `logic (${hit.x.toFixed(2)}, ${hit.y.toFixed(2)}), ` +
        `worldX hiển thị ${(hit.x + renderCamera).toFixed(2)}`
      : "ngoài vùng chơi hoặc chưa có con trỏ";
    info.textContent =
      `Logic ${LW}×${LH}; CSS ${rect.width.toFixed(1)}×${rect.height.toFixed(1)}\n` +
      `DPR ${dpr}; bộ đệm ${bw}×${bh}; scale ${view.scale.toFixed(4)}\n` +
      `Viewport (${view.x.toFixed(2)}, ${view.y.toFixed(2)}) ` +
      `${view.width.toFixed(2)}×${view.height.toFixed(2)}\n` +
      `Chế độ: ${view.fallback ? "FALLBACK fit: vùng quá nhỏ" : mode.value}\n` +
      `x mô phỏng ${state.x.toFixed(3)}; camera vẽ ${renderCamera.toFixed(3)}\n` +
      `Con trỏ: ${location}`;
    lastInfo = now;
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>
</body>
</html>
```

### 7.2. Đọc pipeline của ví dụ

```mermaid
flowchart LR
    A[Trạng thái thế giới số thực] --> B[Camera và vị trí vẽ]
    B --> C[Canvas logic 160 x 96]
    C --> D[Phóng vào viewport của bộ đệm]
    D --> E[Canvas trình bày qua CSS]
    F[Con trỏ theo CSS] --> G[Đổi sang bộ đệm]
    G --> H[Trừ offset và chia scale]
    H --> I[Điểm logic hoặc ngoài vùng chơi]
```

Hai Canvas có trách nhiệm khác nhau. `scene` giữ số ô logic không đổi; `screen` có kích thước bộ đệm theo vùng CSS hiện tại và DPR. Việc resize `screen` không đổi tốc độ robot, chiều rộng thế giới hay lượng thông tin camera thấy.

Hàm `computeViewport` không phụ thuộc DOM. Nó nhận bốn kích thước nguyên dương và từ chối chế độ không hợp lệ, nhờ đó có thể kiểm tra toán riêng. Trường `fallback` giúp UI không che giấu lúc ưu tiên phóng nguyên không thực hiện được.

Mỗi lần gán `canvas.width` hoặc `canvas.height`, trạng thái context bị đặt lại, kể cả khi gán lại cùng giá trị; xem [MDN về Canvas width](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/width). Ví dụ luôn đặt lại phép biến đổi và `imageSmoothingEnabled` trước khi xuất hình, tránh tình trạng sau resize bộ lọc quay về mặc định. Không cần gán lại kích thước nếu nó chưa đổi.

Robot được tạo trực tiếp từ bảng ký tự, mỗi ký tự có màu chiếm một ô nguồn; dấu chấm trong bảng không vẽ gì. Đây chỉ là cách làm ví dụ tự chứa. Với sprite PNG, thay phần `drawRobot` bằng `drawImage` tại kích thước logic phù hợp, giữ nguyên hợp đồng scale và camera.

Bước mô phỏng giới hạn `dt` ở 0,05 giây để tránh cú nhảy lớn sau một frame chậm trong phòng thử. Đây không phải mô hình đồng bộ mạng hay vòng lặp vật lý hoàn chỉnh. Nhánh phản xạ ở hai đầu dựa vào bước đi tối đa nhỏ hơn nhiều đoạn đường; không nên lấy nguyên xi cho một mô phỏng có tốc độ/timestep tùy ý.

### 7.3. Vì sao ánh xạ chuột phải đi ngược đúng chuỗi?

`clientX/clientY` và `getBoundingClientRect()` dùng cùng hệ tọa độ client theo CSS. Trước hết đổi sang bộ đệm:

```text
bx = (clientX − rect.left) × backingWidth / rect.width
by = (clientY − rect.top)  × backingHeight / rect.height
```

Sau đó bỏ dải trống và scale:

```text
logicX = (bx − viewport.x) / viewport.scale
logicY = (by − viewport.y) / viewport.scale
```

Kiểm tra miền nửa mở `[0, Lw) × [0, Lh)`. Cạnh phải `x = Lw` không phải một điểm logic hợp lệ. Nếu cần chỉ số ô, dùng `floor`, không dùng `round`, vì `round(159,8)` sẽ thành 160 trong khung rộng 160.

Ví dụ dùng `backingWidth / rect.width` thay vì chỉ nhân DPR vì bộ đệm được làm tròn về số nguyên, có thể chênh rất nhỏ so với phép nhân chưa làm tròn. Cũng không trừ `scrollX` lần nữa vì tọa độ client và bounding rect đã cùng gốc theo viewport trang.

Để đổi sang thế giới, cộng camera dùng để vẽ: `worldX = logicX + renderCamera`. Nếu có zoom camera, pivot, xoay hay biến đổi khác, phải đảo cả phép biến đổi đó; công thức cộng này chỉ đúng cho camera tịnh tiến trong ví dụ.

**Giới hạn bố cục của công thức:** Canvas không có border/padding riêng và không bị CSS xoay/skew. Nếu bạn thêm các yếu tố đó, bounding rect không còn đủ để suy ngược mọi biến đổi. Giữ bề mặt vẽ đơn giản hoặc triển khai ma trận biến đổi ngược đầy đủ.

### 7.4. Quan sát có mục đích

Thực hiện lần lượt, mỗi lần chỉ đổi một yếu tố:

1. Giữ phóng nguyên, tắt làm mượt, bật căn lưới. Quan sát các vạch dọc một điểm ở nền.
2. Chọn fit ở kích thước cửa sổ không chia hết cho khung logic. Tìm các cột trông không đều dù vẫn tắt làm mượt.
3. Bật làm mượt và quan sát màu quanh đường viền robot, không chỉ nhìn tổng thể.
4. Tắt căn lưới trong khi camera di chuyển. Những nét mảnh có thể mềm hoặc đổi hình do cảnh đã được rasterize ở tọa độ phân số trước bước phóng.
5. Tạm dừng, di chuột vào dải trống, xác nhận không có ô logic.
6. Đổi zoom trang hoặc chuyển màn hình nếu có điều kiện; đọc lại DPR và kích thước bộ đệm thay vì suy đoán.

Kết quả thị giác cụ thể còn phụ thuộc trình duyệt, mật độ màn hình và chuỗi compositor. Ví dụ cung cấp các công tắc để quan sát, không đảm bảo mọi thiết bị làm lộ lỗi giống nhau. Nếu ảnh chụp màn hình bị ứng dụng xem ảnh co lại, chính ảnh chụp cũng có thể cho kết luận sai.

## 8. Kiểm chứng phép tính trước khi đánh giá bằng mắt

### 8.1. Những bất biến cần giữ

Với đầu vào hợp lệ, viewport phải thỏa:

- `scale > 0`, vùng vẽ nằm trong bộ đệm trong sai số số thực hợp lý.
- Tỷ lệ ngang và dọc cùng bằng `scale`, không kéo méo.
- Khi `integral` là `true`, scale, offset, rộng và cao là số nguyên.
- Tăng scale nguyên thêm 1 phải làm ít nhất một chiều không còn vừa.
- Điểm nằm ngoài viewport không tạo ra tọa độ logic hợp lệ.
- Đổi một điểm logic sang bộ đệm, rồi qua CSS và đổi ngược phải thu được điểm cũ trong sai số nhỏ.

Đây là kiểm tra số học, không thay thế kiểm tra màu, chữ, frame pacing hoặc GPU. Tách hai loại kiểm tra giúp biết lỗi thuộc công thức hay thuộc bước lấy mẫu/trình bày.

### 8.2. Ca số có thể tự tính

Cho khung 320 × 180, bộ đệm 853 × 480, chế độ nguyên. Ta có scale 2, viewport ở `(106, 60)`, rộng 640, cao 360. Nếu CSS rect có góc `(20, 30)` và rộng 426,5, cao 240 thì tỷ lệ đổi CSS sang bộ đệm là 2 ở cả hai chiều.

Một điểm logic `(100, 50)` đi đến bộ đệm `(306, 160)`, rồi thành client `(173, 110)`. Đi ngược:

```text
bx = (173 − 20) × 853 / 426,5 = 306
by = (110 − 30) × 480 / 240 = 160
logic = ((306 − 106) / 2, (160 − 60) / 2) = (100, 50)
```

Điểm bộ đệm `(20, 100)` nằm ở dải trái; phép đổi phải trả `null`, không được trả ô số 0. Góc phải dưới đúng bằng `(746, 420)` là ngoài miền nửa mở; điểm ngay bên trái và bên trên nó vẫn ở trong.

### 8.3. Kiểm tra tối thiểu trong console

Sau khi mở ví dụ, có thể dán khối sau vào console của trang. Nó chỉ dùng hai hàm hình học đã khai báo trong ví dụ, không cần đo ảnh bằng mắt.

```js
(() => {
  function check(ok, message) {
    if (!ok) throw new Error(message);
  }
  const v = computeViewport(853, 480, 320, 180, "integer");
  check(v.scale === 2 && v.x === 106 && v.y === 60, "Viewport nguyên");
  check(v.width === 640 && v.height === 360, "Kích thước viewport");
  const small = computeViewport(240, 135, 320, 180, "integer");
  check(small.fallback && small.scale === 0.75, "Fallback có chủ đích");
  const rect = { left: 20, top: 30, width: 426.5, height: 240 };
  const p = pointToLogical(173, 110, rect, 853, 480, v);
  check(p && p.x === 100 && p.y === 50, "Ánh xạ ngược");
  check(pointToLogical(30, 80, rect, 853, 480, v) === null, "Dải trống");
  check(pointToLogical(393, 240, rect, 853, 480, v) === null, "Cạnh loại trừ");
  let rejected = false;
  try { computeViewport(0, 480, 320, 180); }
  catch (error) { rejected = error instanceof RangeError; }
  check(rejected, "Từ chối kích thước không hợp lệ");
  console.log("PASS: các ca hình học cơ bản");
})();
```

Nếu kiểm tra số học đạt nhưng hình vẫn không đạt, hãy kiểm tra lần lượt dữ liệu nguồn, tọa độ vẽ vào `scene`, phép phóng sang `screen`, CSS và môi trường hiển thị. Đừng thay collider hay hằng số tốc độ để bù một lỗi chỉ tồn tại ở bước xuất hình.

## 9. Chọn chính sách cho sản phẩm, không chỉ cho bản demo

### 9.1. Độ rõ và diện tích sử dụng

Phóng nguyên có thể để dải trống lớn ở một số kích thước cửa sổ. Fit phân số sử dụng diện tích tốt hơn nhưng có thể làm điểm ảnh không đều. Cho người chơi chọn “sắc nét” và “lấp vùng” là một cách thực dụng nếu cả hai đều giữ đầy đủ thông tin chơi.

Nếu có chế độ crop, phải đặt tên khác và thử riêng. Một nút tăng scale không nên âm thầm cắt thanh máu hoặc vùng tương tác. Với giao diện, dùng vùng an toàn và kiểm tra nút bấm trên cửa sổ nhỏ thay vì chỉ nhìn cảnh nền.

### 9.2. UI và chữ không nhất thiết cùng độ phân giải với cảnh

Chữ bitmap nhỏ có thể phù hợp phong cách nhưng khó đọc trên màn hình nhỏ hoặc khi cần hiển thị dấu tiếng Việt. Kiểm tra đầy đủ ký tự có dấu, số, biểu tượng và trạng thái dài, không chỉ chuỗi mẫu tiếng Anh ngắn.

Một thiết kế lai hợp lý là cảnh game ở độ phân giải logic thấp, menu và phụ đề ở lớp UI có độ phân giải cao hơn. Cần bảo đảm vị trí chỉ dẫn trỏ đúng vật thể sau khi viewport đổi và kích thước hit target đủ dùng. Tăng kích thước vùng bấm không bắt buộc phải tăng kích thước sprite trang trí.

### 9.3. Hiệu năng và bộ nhớ

Khung logic nhỏ giúp giảm lượng công việc rasterize cảnh nhưng bộ đệm xuất có thể vẫn lớn khi DPR cao. Với bitmap RGBA 8 bit mỗi kênh, riêng dữ liệu màu danh nghĩa của một bộ đệm `W × H` là `W × H × 4` byte; trình duyệt còn có thể giữ thêm bản sao và tài nguyên khác.

Ví dụ 3840 × 2160 cần khoảng 31,6 MiB cho một bitmap RGBA như vậy. Điều này không nói toàn bộ ứng dụng chỉ dùng từng đó bộ nhớ. Tránh tạo Canvas mới mỗi frame; tái sử dụng bộ đệm và chỉ resize khi cần. Nếu sản phẩm đặt trần kích thước bộ đệm/DPR để tiết kiệm, phải kiểm tra lại bước CSS scale vì trần đó có thể đưa resampling quay trở lại.

Không dùng phép chia sẻ viewport để thay thế đồng bộ mô phỏng giữa người chơi. Cùng độ phân giải logic giúp giới hạn lượng thông tin nhìn thấy, còn trạng thái thế giới, input và mạng là bài toán riêng.

### 9.4. Ma trận thử nghiệm ngắn nhưng có lý do

| Tình huống | Cần kiểm tra | Dấu hiệu đạt |
|---|---|---|
| Cửa sổ đúng bội nguyên | Màu, nét viền, kích thước ô | Không phát sinh cột có độ rộng khác |
| Cửa sổ lẻ theo cả hai chiều | Dải trống và offset | Không kéo méo, lệch dải tối đa như chính sách |
| Cửa sổ nhỏ hơn logic | Fallback hoặc giới hạn tối thiểu | Không giấu nội dung, chế độ rõ ràng |
| DPR/zoom khác nhau | Bộ đệm và tọa độ con trỏ | Điểm chỉ đúng ô, không chỉ ở DPR = 1 |
| Camera chạy chậm | Nét mảnh, vật gắn kèm | Không rung tương đối ngoài ý đồ |
| Thay kích thước khi tạm dừng | Reset context và nhãn số liệu | Bộ lọc, viewport và input cùng cập nhật |
| Chữ dài và tiếng Việt | Dấu, xuống dòng, kích thước đọc | Không cắt dấu hoặc che thông tin chơi |

Dùng hình kiểm tra có đường một điểm, bàn cờ và các ô màu tương phản thay vì chỉ dùng tranh đẹp nhiều chi tiết. Những hình đơn giản làm lỗi tỷ lệ dễ nhận ra hơn.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân nên kiểm tra đầu tiên | Cách sửa đúng lớp |
|---|---|---|
| Toàn ảnh mềm dù source rõ | Bước phóng đang làm mượt hoặc CSS resample | Đặt `imageSmoothingEnabled = false` trên context thực hiện `drawImage`; đối chiếu kích thước bitmap/CSS để tìm bước scale tiếp theo |
| Ô màu lúc rộng 2 lúc rộng 3 | Phóng phân số không thể chia đều số ô bộ đệm cho mọi ô logic | Chọn `floor(sFit)` khi kết quả ít nhất là 1, tính lại dải trống; nếu giữ fit thì ghi rõ đánh đổi thay vì hứa ô đồng đều |
| Nhân vật méo hình | Scale ngang/dọc khác nhau | Dùng một scale chung và vùng trống |
| Click lệch khi có dải đen | Quên offset viewport | Trừ offset trước khi chia scale |
| Click lệch chỉ ở màn hình khác | Nhầm CSS pixel với backing pixel | Đổi `(clientX - rect.left) * backingWidth / rect.width`, tương tự cho trục dọc, rồi mới bỏ offset và scale |
| Hình đẹp trước resize, mờ sau resize | Gán lại kích thước Canvas làm reset trạng thái context | Sau resize, đặt lại transform và `imageSmoothingEnabled` trước `drawImage`; chỉ gán kích thước khi thực sự đổi |
| Nền rung khi camera đi | Lưới nền và camera không cùng hợp đồng | Tạo một `renderCamera` mỗi frame rồi dùng chung cho nền, sprite và phép đổi input về thế giới |
| Vật thể không đi ở tốc độ thấp | Làm tròn trạng thái mỗi bước | Giữ số thực, chỉ snap biểu diễn |
| Nét mỏng biến mất khi thu nhỏ | Độ phân giải đích không đủ thông tin | Đổi bố cục/asset hoặc ngưỡng kích thước |
| Viền có màu từ sprite bên cạnh | Vùng cắt atlas sai hoặc lọc chạm texel bên cạnh khi thiếu padding | Kiểm tra lại `sx`, `sy`, `sw`, `sh` theo frame nguồn; bổ sung padding/extrusion theo pipeline nếu cần, không đổi collider để che lỗi |

Một cách ghi lỗi hữu ích: kèm khung logic, kích thước CSS, bộ đệm, DPR, scale, offset, trạng thái snap và ảnh chụp không bị co giãn. “Hình hơi mờ trên laptop” không đủ để tái hiện nguyên nhân.

## Bài thực hành

### Bài 1 — Chọn vùng hiển thị mà không cắt cảnh

Một game có khung logic 384 × 216, tile 16 × 16. Bộ đệm khả dụng là 1536 × 900.

1. Tính `sFit`, hệ số phóng nguyên, kích thước viewport và bốn dải trống.
2. Theo chiều ngang thấy được bao nhiêu tile ở khung logic?
3. Nếu đổi sang bộ đệm 300 × 200, vì sao `max(1, floor(sFit))` vi phạm yêu cầu giữ toàn bộ?
4. Đề xuất một chính sách cho trường hợp nhỏ và nói rõ cái giá của nó.

<details>
<summary>Tự đối chiếu bài 1</summary>

- `sFit = min(1536 / 384, 900 / 216) = min(4, 4,166...) = 4`.
- `k = 4`, viewport 1536 × 864, offset `(0, 18)`.
- Dải trái/phải là 0/0, trên/dưới là 18/18.
- Có `384 / 16 = 24` cột tile; tăng kích thước xuất không đổi con số này.
- Ở 300 × 200, `sFit = min(0,78125, 0,9259...) = 0,78125`, nên `floor(sFit) = 0`. Ép thành 1 tạo khung 384 × 216 lớn hơn vùng khả dụng ở cả hai chiều.
- Một phương án là fallback fit 0,78125: viewport 300 × 168,75, offset dọc 15,625. Giữ đủ cảnh nhưng không giữ điểm ảnh đồng đều, chi tiết nhỏ có thể mất. Hoặc đặt kích thước tối thiểu nếu nền tảng cho phép; phải kiểm tra người chơi vẫn thao tác được UI.

</details>

### Bài 2 — Tìm lỗi trong input và mô phỏng

Khung logic 320 × 180 được phóng 3× vào bộ đệm 1000 × 600, đặt giữa theo công thức phóng nguyên. Một lập trình viên dùng:

```js
const logicalX = event.offsetX / 3;
x = Math.round(x + 12 / 60);
```

Giả sử Canvas có CSS width bằng đúng nửa backing width. Hãy chỉ ra hai lỗi đơn vị/input và một lỗi mô phỏng. Tính vị trí client theo phương ngang tương ứng điểm logic `x = 100` khi cạnh trái CSS của Canvas là 40; không có border/padding.

<details>
<summary>Tự đối chiếu bài 2</summary>

Viewport rộng 960, cao 540; offset `(20, 30)` theo bộ đệm. `offsetX` theo đơn vị bố trí CSS không thể chia thẳng cho scale bộ đệm 3, và còn thiếu trừ offset viewport. Với `clientX`, công thức phù hợp ở đây là:

```text
bx = (clientX − 40) × 2
logicalX = (bx − 20) / 3
```

Điểm logic 100 có `bx = 20 + 3 × 100 = 320`. Do đó `clientX = 40 + 320 / 2 = 200`.

Mô phỏng đi 12/60 = 0,2 điểm mỗi lần nhưng làm tròn ngay khiến vị trí nguyên không tiến lên. Sửa bằng cách giữ `x += velocity * dt` theo số thực và tạo biến `drawX` riêng khi cần snap. Không đổi vận tốc từ 12 thành số lớn hơn chỉ để vượt qua bước làm tròn.

</details>

### Bài 3 — Ra quyết định hình ảnh và viết tiêu chí nghiệm thu

Bạn làm game khám phá 2D: nhân vật cao 20 điểm logic, nhiều biển chỉ dẫn có chữ tiếng Việt và cửa sổ có thể kéo nhỏ. Nhóm muốn vừa kín toàn màn hình, vừa không cắt cảnh, vừa giữ mỗi điểm logic thành một khối điểm bộ đệm đồng đều ở mọi kích thước.

1. Giải thích vì sao ba yêu cầu không thể đồng thời đúng với một khung logic cố định trên mọi kích thước.
2. Chọn một chính sách chính và một fallback.
3. Đưa ra ít nhất ba ca thử đo được, trong đó có input và chữ.
4. Nếu muốn camera mềm hơn, hãy nêu một đánh đổi phải kiểm tra thay vì chỉ tắt snap.

<details>
<summary>Tự đối chiếu bài 3</summary>

Không phải mọi kích thước đích đều là cùng một bội nguyên theo hai chiều của khung logic. Nếu giữ đầy đủ khung và dùng scale đồng đều nguyên, thường sẽ còn dải trống. Lấp kín bằng scale phân số phá yêu cầu các khối nguyên đồng đều; lấp kín bằng crop phá yêu cầu không cắt; kéo méo phá hình dạng.

Một quyết định có thể nghiệm thu: giữ phóng nguyên khi đủ chỗ, dùng dải trống; cửa sổ quá nhỏ chuyển fit có nhãn hoặc giới hạn kích thước tối thiểu. Đưa biển chỉ dẫn dài sang lớp UI đọc được khi tương tác, thay vì nhồi chữ cực nhỏ vào texture biển.

Ca thử mẫu:

- Bộ đệm 1366 × 768 với khung 320 × 180: viewport 1280 × 720 tại `(43, 24)`, các ô test không bị kéo méo.
- Điểm giữa một ô chuẩn đổi sang client rồi đổi ngược sai số nhỏ hơn `1e-6` trong kiểm tra số học; click dải trống trả không có ô.
- Cửa sổ nhỏ hơn khung logic: toàn bộ nút vẫn truy cập được và thông tin fallback xuất hiện.
- Chuỗi “Đường về thung lũng” có dấu đầy đủ, không cắt trên/dưới ở các kích thước UI đã công bố.

Nếu dùng camera phân số, tile và sprite có thể rasterize ở các vị trí trung gian, làm nét mảnh thay đổi. Cần so sánh chuyển động chậm, thời gian khung hình và độ ổn định đường viền; có thể chọn khung logic cao hơn, camera snap hoặc phong cách lai có chủ đích. Không có công tắc miễn phí vừa tăng vô hạn độ mượt vừa giữ nguyên mọi ô của lưới thấp.

</details>

### Bài 4 — Thiết kế bộ kiểm thử khi chuyển màn hình

Một bản đồ độc lập dùng khung logic **200 × 120**; người chơi đã tạm dừng ở `worldX = 123.4`. Canvas không có border/padding hay CSS transform, `rect.left = 20`, `rect.top = 30`. Bộ đệm được tính bằng `Math.round(cssSize * dpr)`; giữ toàn bộ cảnh, ưu tiên phóng nguyên và fallback fit nếu không đủ chỗ. Kiểm thử bốn cấu hình sau theo thứ tự:

| Ca | Kích thước CSS | DPR |
|---|---|---:|
| A | 501 × 301 | 1 |
| B | 501 × 301 | 1,25 |
| C | 501 × 301 | 2 |
| D | 150 × 90 | 1 |

Hãy tạo báo cáo kiểm thử gồm:

1. Bảng bộ đệm, scale, viewport, offset và cờ fallback của cả bốn ca.
2. Tọa độ client tương ứng điểm logic `(50, 30)` ở mỗi ca; phép đổi ngược phải trở lại điểm này với sai số mỗi trục nhỏ hơn `1e-6`.
3. Một ca con trỏ nằm trong dải trống nếu có và một ca ở đúng cạnh phải viewport; nêu kết quả hợp lệ mong đợi thay vì clamp về biên.
4. Tiêu chí chứng minh resize/DPR không làm thay đổi trạng thái chơi; phân biệt rõ những điều kiểm tra số học chưa thể chứng minh về chất lượng hình.

<details>
<summary>Tự đối chiếu bài 4</summary>

**1. Hình học xuất hình:**

| Ca | Bộ đệm | Scale | Viewport | Offset | Fallback |
|---|---|---:|---|---|---|
| A | 501 × 301 | 2 | 400 × 240 | `(50, 30)` | Không |
| B | 626 × 376 | 3 | 600 × 360 | `(13, 8)` | Không |
| C | 1002 × 602 | 5 | 1000 × 600 | `(1, 1)` | Không |
| D | 150 × 90 | 0,75 | 150 × 90 | `(0, 0)` | Có |

Mỗi ca dùng bộ đệm đã làm tròn rồi mới chọn scale. Ca A có dải trái/phải 50/51 và trên/dưới 30/31; lệch một điểm là chủ đích để offset nguyên. Ca D không ép scale lên 1 vì như vậy sẽ cắt bản đồ.

**2. Ánh xạ thuận và ngược:** Với điểm logic `(u, v)`, tính `bx = offsetX + u * scale`, `by = offsetY + v * scale`, rồi `clientX = 20 + bx * cssWidth / backingWidth`, `clientY = 30 + by * cssHeight / backingHeight`. Kết quả cho `(50, 30)`:

| Ca | Client X | Client Y |
|---|---:|---:|
| A | 170 | 120 |
| B | ≈ 150,452077 | ≈ 108,452128 |
| C | 145,5 | 105,5 |
| D | 57,5 | 52,5 |

Dùng giá trị chưa làm tròn trong phép kiểm thử round-trip, không lấy số in sáu chữ số thập phân làm dữ liệu chuẩn. Đặc biệt ở B, tỷ số bộ đệm/CSS không còn đúng bằng 1,25 vì đã làm tròn hai kích thước; nhân DPR một cách máy móc có thể gây sai lệch.

**3. Biên:** Ở A, client `(20, 150)` ứng với bộ đệm `(0, 120)`, nằm trong dải trái nên trả `null`. Cũng ở A, client `(470, 180)` ứng với bộ đệm `(450, 150)`, tức logic `(200, 60)`; trả `null` vì cạnh phải bị loại trừ trong miền nửa mở. Với D không có dải trống nên không dựng một ca dải trống giả; vẫn kiểm tra cạnh phải bằng điểm tương ứng `x = 200`.

**4. Trạng thái và giới hạn:** Chụp `worldX` trước/sau từng lần đổi cấu hình khi tạm dừng; tất cả phải giữ đúng `123.4`, cùng khung logic 200 × 120 và cùng tọa độ tương tác thế giới. Không gán vị trí vẽ đã snap ngược vào trạng thái. Bộ kiểm thử xác nhận phép biến đổi, fallback và miền input; nó không chứng minh nét ảnh, chữ, bộ lọc CSS hay compositor thực sự đúng. Cần mở cảnh có nét một điểm, resize khi dừng rồi chạy camera chậm trên các thiết bị dự kiến để nghiệm thu các phần đó.

</details>

## Câu hỏi tự kiểm tra

1. Tắt `imageSmoothingEnabled` có khôi phục được đường viền một điểm đã bị làm mờ trong ảnh nguồn không? Vì sao?
2. Nếu giữ nguyên sprite cao 16 điểm logic nhưng đổi khung từ 320 × 180 sang 640 × 360, nhân vật chiếm tỷ lệ chiều cao khung ra sao? Phóng cửa sổ có tự sửa quyết định thiết kế này không?
3. Vì sao cần dùng cùng `renderCamera` cho cả nền và vật thể gắn vào nhân vật, thay vì làm tròn tùy lớp?
4. Gán `canvas.width` bằng chính giá trị cũ có phải cách vô hại để “đảm bảo kích thước đúng” mỗi frame không?
5. Vì sao vùng bấm dễ dùng không nhất thiết phải có cùng kích thước với sprite trang trí? Khi nào nên đưa chữ tiếng Việt sang lớp UI riêng?
6. Một screenshot trông sắc nét và các kiểm thử số học đều đạt có đủ để kết luận camera chuyển động đạt chất lượng không? Còn phải quan sát điều gì?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. **Không.** Thiết lập này điều khiển bước vẽ ảnh co giãn tại context hiện tại, không dựng lại thông tin màu/biên đã bị trộn ở nguồn. Cần kiểm tra và xuất lại tài sản ở đúng kích thước, rồi mới kiểm tra các bước hiển thị sau đó.
2. Tỷ lệ giảm từ `16 / 180` xuống `16 / 360`, tức còn một nửa. Phóng cả khung chỉ làm mọi thành phần lớn lên cùng tỷ lệ, không thay đổi phần chiều cao tương đối đó; phải chọn lại mật độ tài sản hoặc độ phân giải thiết kế có chủ đích.
3. Nếu mỗi lớp dùng camera hoặc thứ tự làm tròn khác nhau, sai số có thể đổi theo frame và gây rung tương đối. Một camera vẽ thống nhất giữ quan hệ trên lưới; vị trí các bộ phận cũng phải tuân theo cùng hợp đồng gắn kết, không chỉ cùng tên biến camera.
4. **Không.** Việc gán kích thước reset nội dung/trạng thái context kể cả khi số không đổi, làm mất thiết lập biến đổi hoặc làm mượt. Chỉ resize khi cần, rồi khôi phục trạng thái vẽ rõ ràng trước khi xuất hình.
5. Vùng bấm phục vụ khả năng thao tác, còn sprite phục vụ hình ảnh; có thể mở rộng hit target có kiểm soát mà không phóng texture. Dùng lớp UI riêng khi chữ có dấu, thông tin dài hoặc kích thước cửa sổ khiến bitmap font trong cảnh khó đọc; vẫn phải căn vị trí chỉ dẫn theo viewport hiện tại.
6. **Chưa đủ.** Ảnh đứng không thể cho thấy nhấp nháy nét mảnh, rung tương đối hay frame pacing; kiểm thử hình học không đo màu và lấy mẫu thực tế. Cần quan sát cảnh chuyển động chậm, vật gắn kèm, resize và các cấu hình DPR/zoom dự kiến, mỗi lần thay một yếu tố để khoanh vùng nguyên nhân.

</details>

## Checklist nghiệm thu

- [ ] Ghi riêng kích thước nguồn, khung logic, kích thước CSS và bộ đệm; mọi biến trong công thức có đơn vị rõ ràng.
- [ ] Kiểm tra nhân vật, vật tương tác nhỏ nhất và HUD ở kích thước chơi, không chỉ khi phóng lớn trong trình biên tập.
- [ ] Tính một scale chung cho hai chiều; thử cả kích thước đúng bội và kích thước lẻ để xác nhận không kéo méo hoặc cắt ngoài ý muốn.
- [ ] Thử vùng nhỏ hơn khung logic; fallback hoặc giới hạn tối thiểu được hiển thị rõ và không làm mất đường truy cập UI.
- [ ] Kiểm tra bộ lọc trên context thực hiện bước phóng và áp dụng lại transform/bộ lọc sau resize Canvas.
- [ ] Dùng nét một điểm và bàn cờ để tìm thêm bước resample giữa tài sản, cảnh logic, bộ đệm và CSS.
- [ ] Giữ vị trí mô phỏng số thực; xác nhận bật/tắt snap hay resize không làm đổi tốc độ, collider hoặc trạng thái thế giới.
- [ ] Chạy camera chậm và vật gắn kèm; mọi lớp dùng cùng hợp đồng camera vẽ, không có rung tương đối ngoài ý đồ.
- [ ] Kiểm tra round-trip input qua CSS/bộ đệm/viewport ở DPR nguyên và phân số; dải trống cùng cạnh phải/dưới phải bị loại trừ đúng.
- [ ] Đọc thử chữ tiếng Việt có dấu và chuỗi dài ở cửa sổ nhỏ; hit target vẫn dùng được dù cảnh pixel art có độ phân giải thấp.
- [ ] Ghi kích thước bộ đệm ở cấu hình DPR lớn nhất dự kiến và kiểm tra mức dùng bộ nhớ/khả năng đáp ứng thay vì chỉ dựa vào khung logic nhỏ.
- [ ] Lưu kết quả số học riêng với quan sát trình duyệt/thiết bị; không gọi một bước chưa kiểm thử là “pixel-perfect” đã được chứng minh.

## 10. Tóm tắt để áp dụng vào nguyên mẫu của bạn

Một pipeline điểm ảnh đáng tin cậy bắt đầu bằng **đơn vị và chính sách**, sau đó mới đến bộ lọc. Chọn khung logic theo lượng thông tin cần thấy; thống nhất mật độ tài sản và nét viền; dùng một scale chung; tính rõ viewport và dải trống. Nếu ưu tiên phóng nguyên thì xử lý minh bạch trường hợp không đủ chỗ.

Giữ mô phỏng ở số thực. Chọn hợp đồng căn lưới cho camera và đối tượng ở bước vẽ, rồi dùng cùng hợp đồng đó cho ánh xạ input. Kiểm tra số học bằng bất biến và ca biên; kiểm tra thị giác bằng cảnh có nét mảnh, chuyển động chậm, chữ thực tế và nhiều kích thước thiết bị.

Trước khi coi nguyên mẫu đã sẵn sàng thử trải nghiệm chơi, tự hỏi:

- Tôi có gọi rõ “pixel” này thuộc lớp nào không?
- Cửa sổ đổi kích thước có vô tình làm đổi luật chơi hay vùng nhìn không?
- Cạnh của một ô nguồn có qua nhiều bước scale ngoài dự định không?
- Trạng thái mô phỏng có bị làm tròn để chữa một lỗi hiển thị không?
- Input có bỏ dải trống và đi qua đúng biến đổi ngược không?
- Người chơi có đọc được chữ và nhận ra vật tương tác nhỏ nhất không?

Đạt những điểm này giúp nhóm đánh giá chuyển động, luật chơi và hiệu năng trên một nền hình ảnh nhất quán, thay vì nhầm lỗi xuất hình với lỗi thiết kế gameplay.

## Tài liệu tham khảo

- [MDN: CanvasRenderingContext2D.imageSmoothingEnabled](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/imageSmoothingEnabled) — điều khiển làm mượt khi co giãn ảnh bằng Canvas 2D.
- [MDN: CSS image-rendering](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/image-rendering) — thuật toán hiển thị ảnh ở lớp CSS và các giá trị liên quan.
- [MDN: Window.devicePixelRatio](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio) — phân biệt đơn vị CSS với mật độ điểm ảnh, ảnh hưởng của page zoom và thay đổi màn hình.
- [MDN: HTMLCanvasElement.width](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/width) — kiểm tra tác dụng reset context khi gán lại kích thước, kể cả gán cùng giá trị.
- [Godot: Multiple resolutions](https://docs.godotengine.org/en/stable/tutorials/rendering/multiple_resolutions.html) — kích thước thiết kế, cửa sổ và lựa chọn co giãn trong một engine 2D thực tế.
