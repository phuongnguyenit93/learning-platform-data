# Quản lý độ phân giải, tỷ lệ điểm ảnh và kích thước sprite

> **Trọng tâm:** Tách độ phân giải tài nguyên, đơn vị mô phỏng, khung logic, kích thước CSS và bộ đệm để sprite giữ đúng kích thước và đầu vào không bị lệch khi đổi màn hình. **Nguyên tắc cốt lõi:** Mỗi phép đổi đơn vị chỉ có một nơi chịu trách nhiệm, còn tọa độ chuột phải đi ngược chính phép bố trí đang hiển thị; DPR không được thay luật di chuyển hay collider.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt texel, đơn vị thế giới, pixel logic, pixel CSS và pixel của bộ đệm ảnh.
- Tính kích thước sprite ở từng tầng mà không nhân tỷ lệ điểm ảnh hai lần.
- Chọn chính sách giữ tỷ lệ, cắt khung, mở rộng vùng nhìn hoặc phóng theo bội nguyên.
- Cấu hình một bề mặt vẽ mật độ cao, rồi đổi tọa độ chuột về đúng không gian trò chơi.
- Giữ ổn định kích thước, điểm neo và vùng va chạm khi thay tài nguyên ảnh.
- Kiểm tra độ rõ, tính công bằng và chi phí kết xuất ở nhiều kích thước cửa sổ.

Bạn cần biết tọa độ 2D, phép nhân/chia, vòng lặp cập nhật và cách vẽ một ảnh vào một hình chữ nhật đích. Không cần tải thư viện hay bộ ảnh để chạy ví dụ.

## Bối cảnh và phạm vi

Một nhân vật có thể vừa mờ trên màn hình mật độ cao, vừa quá lớn trên điện thoại, vừa khó bấm sau khi đổi kích thước cửa sổ. Ba lỗi ấy không nhất thiết đến từ ba bộ ảnh khác nhau. Chúng thường xuất hiện khi chương trình dùng chung một con số cho **kích thước thế giới**, **kích thước hiển thị** và **số điểm ảnh dùng để vẽ**.

Trong đồ họa 2D, quản lý độ phân giải là thiết kế một chuỗi ánh xạ có chủ đích. Luật di chuyển, khoảng cách nhảy và vùng va chạm thuộc về mô phỏng; camera quyết định phần thế giới nhìn thấy; bộ kết xuất quyết định cách phần đó trở thành ảnh. Đổi màn hình không được vô tình đổi luật chơi.

Bài này dùng Canvas 2D để minh họa vì có thể nhìn rõ từng phép đổi đơn vị. Các nguyên tắc vẫn áp dụng khi làm nguyên mẫu bằng một game engine.

## Năm đại lượng thường bị gọi chung là “pixel”

| Đại lượng | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Texel nguồn | Một mẫu màu của ảnh tài nguyên | Khung hình nhân vật rộng 32 texel |
| Đơn vị thế giới | Đơn vị vị trí, kích thước và vận tốc trong mô phỏng | Nhân vật rộng 2 đơn vị, chạy 5 đơn vị/giây |
| Pixel logic | Đơn vị của khung hình thiết kế hoặc ảnh trung gian | Khung chơi 320 × 180; nhân vật rộng 32 pixel logic |
| Pixel CSS | Đơn vị bố trí phần tử trên trang web | Canvas chiếm 960 × 540 CSS px |
| Pixel bộ đệm | Một phần tử ảnh của bitmap dùng để kết xuất | Bitmap canvas là 1920 × 1080 |

**Pixel vật lý của màn hình** là tầng cuối khác với các đại lượng trên. Trong mô hình đơn giản, tỷ lệ điểm ảnh thiết bị `devicePixelRatio`, viết tắt DPR, cho biết quan hệ giữa pixel vật lý và pixel CSS. Không nên dùng DPR làm đơn vị kích thước nhân vật. Thuộc tính này cũng có thể thay đổi khi chuyển màn hình hoặc đổi mức zoom trang. [Tài liệu `devicePixelRatio`](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio).

Một bề mặt vẽ có thể cố ý dùng bộ đệm nhỏ hơn nhu cầu mật độ của màn hình để giảm tải. Vì vậy:

```text
DPR của môi trường ≠ luôn luôn bằng tỷ lệ bộ đệm đang sử dụng
```

Ngoài ra, **tỷ lệ khung hình** là `chiều rộng / chiều cao`, ví dụ `16/9`. Nó không phải DPR. **Tỷ lệ hình dạng điểm ảnh** mô tả điểm ảnh vuông hay không vuông; bài này giả định điểm ảnh vuông và không mô phỏng màn hình cổ có điểm ảnh chữ nhật.

### Một sơ đồ đủ để tìm phần lớn lỗi kích thước

```mermaid
flowchart LR
    A["Ảnh nguồn: 32 texel"] -->|"Chia PPU = 16"| B["Thế giới: 2 đơn vị"]
    B -->|"Nhân Z = 16"| C["Khung logic: 32 pixel"]
    C -->|"Nhân S = 3"| D["Hiển thị: 96 CSS px"]
    D -->|"Nhân R = 2"| E["Bộ đệm: 192 pixel"]
```

Trong ví dụ:

- `PPU = 16 texel/đơn vị thế giới`.
- `Z = 16 pixel logic/đơn vị thế giới`.
- `S = 3 CSS px/pixel logic`.
- `R = 2 pixel bộ đệm/CSS px`.

Chiều rộng cuối cùng trong bộ đệm là:

```text
W_world   = W_source / PPU
W_logical = W_world × Z
W_css     = W_logical × S
W_buffer  = W_css × R
```

Kiểm tra đơn vị giúp phát hiện việc nhân nhầm. Nếu `W_logical` đã được chuyển thành `W_buffer`, đừng nhân DPR thêm lần nữa khi gọi lệnh vẽ.

### Không nhất thiết phải có đủ năm tầng trong mã

Một game nhỏ có thể quy ước `1 đơn vị thế giới = 1 pixel logic`. Khi đó vị trí và vận tốc vẫn được giữ bằng số thực. Một game khác dùng mét cho mô phỏng và chuyển sang pixel khi vẽ. Cả hai đều hợp lệ nếu quy ước được ghi rõ và chỉ có một nơi chịu trách nhiệm đổi đơn vị.

Không nên suy kích thước vật lý của trò chơi theo centimét chỉ từ DPR. Kích thước màn hình, khoảng cách người dùng nhìn và các tầng bố trí đều ảnh hưởng cảm nhận. Hãy kiểm tra khả năng đọc và thao tác trên thiết bị thật.

## Khung thiết kế, tỷ lệ khung hình và vùng nhìn

Giả sử game giải đố có khung logic `Lw × Lh = 320 × 180`. Bề mặt hiển thị có kích thước `Aw × Ah`. Trước khi tính, phải thống nhất `A` đang đo bằng CSS px hay pixel bộ đệm. Hai cách đều làm được; không trộn chúng trong cùng một phép tính.

### Fit: giữ toàn bộ nội dung, chấp nhận khoảng trống

Hệ số đồng đều lớn nhất để toàn bộ khung lọt vào bề mặt:

```text
s = min(Aw / Lw, Ah / Lh)
Vw = Lw × s
Vh = Lh × s
ox = (Aw - Vw) / 2
oy = (Ah - Vh) / 2
```

`V` là vùng ảnh thực sự, `o` là độ lệch từ góc trái trên bề mặt. Khoảng ngoài `V` có thể là dải màu, họa tiết nền hoặc giao diện riêng; không nhất thiết phải màu đen.

Ví dụ `A = 1000 × 700`, `L = 320 × 180`:

```text
s = min(3,125; 3,888…) = 3,125
V = 1000 × 562,5
o = (0; 68,75)
```

Nhân vật không bị kéo dãn, toàn bộ bàn chơi vẫn hiện. Nếu đây là game có biên chơi cố định hoặc cuộc thi cần mọi người thấy cùng một bàn cờ, chính sách này dễ kiểm soát.

### Fill/crop: phủ kín bề mặt, cắt bớt nội dung

Thay `min` bằng `max`. Với cùng ví dụ, chiều cao được phủ kín nhưng hai bên khung thiết kế bị cắt. Điều này có thể phù hợp cho ảnh nền trang trí, nhưng có thể làm mất cửa ra, vật cản hoặc nút quan trọng.

Không đặt đối tượng bắt buộc ở sát biên rồi hy vọng mọi tỷ lệ màn hình đều thấy được. Nếu chọn crop, hãy định nghĩa vùng nội dung an toàn và xác định tọa độ đầu vào theo đúng phần ảnh còn hiển thị.

### Expand: giữ một chiều chuẩn, cho thấy thêm thế giới

Có thể giữ chiều cao thế giới nhìn thấy, rồi tăng chiều rộng khi cửa sổ rộng hơn. Sprite không cần lớn hơn; người chơi chỉ nhìn xa hơn về hai bên.

Đây là quyết định thiết kế, không chỉ là cách tránh dải trống. Trong game nhiều người, người có màn hình siêu rộng có thể thấy đối thủ sớm hơn. Các lựa chọn là giới hạn vùng nhìn liên quan gameplay, dùng chung tỷ lệ khung chơi, hoặc thiết kế luật để phần nhìn thêm không tạo lợi thế đáng kể.

### Stretch: kéo hai chiều độc lập

```text
sx = Aw / Lw
sy = Ah / Lh
```

Khi `sx ≠ sy`, hình tròn thành elip. Vùng va chạm có thể vẫn đúng trong thế giới nhưng không còn khớp cảm giác với hình nhân vật. Chỉ dùng khi sự biến dạng đã được chấp nhận, chẳng hạn một lớp nền trừu tượng. Đừng chọn làm mặc định cho sprite nhân vật.

### Integer fit: phóng theo bội nguyên

Đối với một khung ảnh pixel art cố định:

```text
k = floor(min(Aw / Lw, Ah / Lh))
```

Nếu `k ≥ 1`, mỗi pixel logic chiếm đúng `k × k` pixel ở tầng `A`. Với `A = 1000 × 700`, `k = 3`, vùng ảnh là `960 × 540`, đặt giữa tại `(20; 80)`.

Nếu `k = 0`, bề mặt quá nhỏ để chứa khung ở tỷ lệ 1:1. Không được áp dụng `max(1, k)` rồi gọi đó là “fit”, vì ảnh sẽ bị cắt. Phải chọn rõ một cách: cho phép thu nhỏ phân số, áp kích thước cửa sổ tối thiểu, cho cuộn, hoặc đổi thiết kế bố cục. Ví dụ cuối bài chọn thu nhỏ phân số và báo cho người học biết.

Tài liệu Godot phân biệt phóng khung viewport với vẽ lại các phần tử ở độ phân giải đích, đồng thời mô tả lựa chọn scale nguyên. Đây là hai quyết định khác nhau: **vẽ ở đâu** và **phóng bao nhiêu**. [Godot: Multiple resolutions](https://docs.godotengine.org/en/stable/tutorials/rendering/multiple_resolutions.html).

## Pixel art sắc nét không chỉ có “tắt làm mượt”

### Hai lần lấy mẫu cần được phân biệt

Một pipeline thường có ít nhất hai lần thay đổi kích thước:

1. Sprite nguồn được vẽ vào khung logic hoặc bề mặt kết xuất.
2. Toàn bộ bề mặt ấy được trình bày vào vùng cửa sổ cuối cùng.

Tắt nội suy ở bước 1 không tự điều khiển mọi bước 2. Trong Canvas 2D, `imageSmoothingEnabled = false` điều khiển việc làm mượt khi ảnh được vẽ với thay đổi kích thước bằng API vẽ ảnh; nó không sửa một camera có tọa độ lệch lưới. [Tài liệu `imageSmoothingEnabled`](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/imageSmoothingEnabled).

CSS `image-rendering` lại thuộc tầng trình bày ảnh của phần tử. Nó không phải thuộc tính thay thế cho trạng thái của context Canvas 2D. Hành vi phóng ảnh của CSS cũng không biến mọi tỷ lệ phân số thành các ô vật lý bằng nhau. [Tài liệu CSS `image-rendering`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/image-rendering).

### Nearest không có nghĩa mọi ô nguồn rộng bằng nhau

Ví dụ phóng 4 cột nguồn thành 10 cột đích bằng cách chọn mẫu gần nhất: không thể chia 10 thành 4 nhóm nguyên bằng nhau. Một số cột sẽ chiếm nhiều pixel hơn cột khác. Ảnh có thể không mờ nhưng đường viền dày mỏng không đều.

Để có các ô đồng đều tại một tầng raster, cần cả:

- Kích thước đích là bội nguyên của kích thước nguồn đang được phóng.
- Góc đặt ảnh nằm trên lưới pixel của tầng đó.
- Không có phép co giãn phân số hoặc quay tùy ý khác phá lưới sau đó.
- Chính sách lấy mẫu phù hợp với phong cách ảnh.

Nếu bộ đệm đúng bội nguyên nhưng sau đó bị compositor hoặc hệ điều hành đổi tỷ lệ, kết quả vật lý có thể vẫn khác. Hãy gọi đúng điều đã bảo đảm: “bội nguyên trong bộ đệm”, không khẳng định “pixel-perfect trên mọi thiết bị”.

### Snap ở tầng vẽ, không làm tròn trạng thái mô phỏng

Một nhân vật chạy `40 pixel logic/giây` ở `60 khung/giây` đi khoảng `0,667 pixel logic` mỗi khung. Nếu mỗi lần cập nhật đều làm tròn vị trí rồi lưu lại, bạn có thể làm sai tốc độ.

Giữ trạng thái liên tục:

```javascript
player.x += player.vx * dt;
const renderX = Math.round(player.x - camera.x);
```

`renderX` chỉ dùng để vẽ. Nếu sprite và tile cùng thuộc một mặt phẳng, chúng cần dùng cùng camera và cùng quy tắc snap; làm tròn mỗi tầng một cách độc lập dễ tạo rung tương đối.

Đổi lại, snap có thể làm chuyển động rất chậm tiến từng nấc. Với đồ họa vẽ tay, ảnh lớn, chuyển động quay mượt hoặc camera nội suy, kết xuất ở độ phân giải đích và cho phép vị trí phân số có thể đẹp hơn. Không có quy tắc “mọi game 2D đều phải snap”.

### Pixel art và ảnh độ phân giải cao là hai hướng thiết kế

| Tình huống | Hướng khởi đầu hợp lý | Cần quan sát |
|---|---|---|
| Pixel art nhỏ, nét theo ô | Khung logic cố định, nearest, integer fit nếu đủ chỗ | Ô không đều, rung camera, khoảng trống |
| Nhân vật vẽ tay, nhiều đường cong | Ảnh đủ chi tiết, lọc phù hợp, vẽ ở độ phân giải đích | Nhòe khi phóng, răng cưa, chi phí tài nguyên |
| Pixel art nhưng chữ cần dễ đọc | Thế giới ở khung thấp; UI có lớp riêng ở độ phân giải cao | Hai lớp có cùng hệ tọa độ đầu vào hay không |
| Nhiều tỷ lệ cửa sổ | Một chính sách camera rõ ràng cộng bố cục UI linh hoạt | Nội dung bị cắt, lợi thế vùng nhìn, nút sát mép |

## Quy ước kích thước sprite trước khi làm nhiều tài nguyên

### Tách kích thước khung ảnh và kích thước nội dung nhìn thấy

Một frame `32 × 48` có thể chỉ chứa nhân vật rộng 20 texel, phần còn lại trong suốt. Nếu frame chạy tiếp theo được cắt sát thành `24 × 46` rồi vẫn vẽ ở cùng tọa độ góc trên trái, nhân vật có thể nhảy vị trí dù tọa độ mô phỏng không đổi.

Nên lưu hoặc thống nhất:

- Kích thước khung logic trước khi cắt phần trong suốt.
- Điểm neo/pivot, ví dụ trung điểm bàn chân.
- Độ lệch của vùng ảnh đã cắt so với khung gốc.
- Kích thước hiển thị chuẩn hoặc mật độ texel trên đơn vị thế giới.

Ví dụ pivot chân ở `(16; 48)` của frame `32 × 48`. Nếu nhân vật đứng tại thế giới `(x; y)` và không có scale khác:

```text
Góc trái trên của frame = (x - 16; y - 48)
```

Nếu vùng ảnh đã cắt bắt đầu tại `(6; 2)` trong frame gốc, vẽ vùng đó tại `(x - 16 + 6; y - 48 + 2)`. Đừng xóa thông tin offset khi đóng gói atlas.

### Đổi độ chi tiết tài nguyên không có nghĩa đổi kích thước nhân vật

Giả sử sprite nguồn rộng 32 texel, mật độ 16 texel/đơn vị, nên rộng 2 đơn vị thế giới. Khi nâng ảnh lên 64 texel mà vẫn muốn nhân vật rộng 2 đơn vị, đặt mật độ mới là 32 texel/đơn vị hoặc giữ nguyên hình chữ nhật đích 2 đơn vị.

```text
32 / 16 = 2
64 / 32 = 2
```

Nếu đổi ảnh nhưng giữ mật độ cũ, nhân vật rộng gấp đôi. Đây là lỗi quy ước import/hiển thị, không phải lỗi camera.

Với sprite sheet, phân biệt kích thước toàn bộ texture với kích thước một frame. Không lấy chiều rộng cả sheet làm chiều rộng nhân vật.

### Vùng va chạm và vùng bấm không lấy trực tiếp từ toàn bộ ảnh

Một chiếc mũ, bóng đổ hoặc hiệu ứng có thể làm ảnh rộng hơn thân nhân vật. Vùng va chạm nên được thiết kế theo luật chơi. Vùng bấm UI lại phải đủ dễ thao tác, không nhất thiết trùng từng pixel đục của icon.

Khi resize cửa sổ hoặc đổi DPR:

- Không đổi vận tốc, trọng lực hay kích thước collider theo số pixel bộ đệm.
- Đổi phép chiếu từ thế giới ra màn hình.
- Dùng phép chiếu ngược tương ứng cho chuột/chạm.

Trong nhiều người chơi, máy khách có thể hiển thị bằng mật độ khác nhau nhưng trạng thái chung vẫn nên dùng đơn vị mô phỏng nhất quán, không đồng bộ vị trí dưới dạng pixel thiết bị.

### Atlas và viền màu lạ

Khi lọc ảnh trong atlas, lấy mẫu gần biên có thể trộn màu từ ô kế bên. Padding và kéo dài màu mép ra phần đệm là các biện pháp thường dùng; mức đệm phải phù hợp với cách lọc và các mức ảnh thu nhỏ của pipeline. Không đặt một con số đệm duy nhất rồi coi là đúng cho mọi mức zoom.

Trước khi kết luận do DPR, hãy thử vẽ sprite ngoài atlas, không scale và không quay. Nếu viền biến mất, kiểm tra vùng cắt, đệm và cách lấy mẫu của atlas trước.

## Canvas có hai kích thước độc lập

Hai dòng sau không có cùng nhiệm vụ:

```javascript
canvas.style.width = "960px"; // Kích thước bố trí trên trang.
canvas.width = 1920;           // Chiều rộng bitmap kết xuất.
```

Nếu chỉ tăng CSS mà giữ bitmap nhỏ, trình duyệt phải phóng bitmap cũ. Nếu chỉ tăng bitmap nhưng mã vẽ vẫn dùng hệ tọa độ cũ mà không thiết lập phép biến đổi, hình có thể nhỏ đi so với vùng hiển thị.

### Cách vẽ trực tiếp bằng đơn vị CSS

Với game không dùng ảnh logic trung gian, có thể giữ API vẽ ở đơn vị CSS:

```javascript
const rect = canvas.getBoundingClientRect();
const wantedRatio = Math.min(window.devicePixelRatio || 1, 2);
const bw = Math.max(1, Math.round(rect.width * wantedRatio));
const bh = Math.max(1, Math.round(rect.height * wantedRatio));
if (canvas.width !== bw) canvas.width = bw;
if (canvas.height !== bh) canvas.height = bh;

// Dùng tỷ lệ thực sau làm tròn, không giả định chúng hoàn toàn bằng nhau.
ctx.setTransform(bw / rect.width, 0, 0, bh / rect.height, 0, 0);
ctx.fillRect(10, 10, 40, 40); // Vẫn là vị trí/kích thước theo CSS px.
```

Đoạn trên giả định canvas hiện hữu có chiều rộng/cao dương, không border/padding và không có CSS transform quay/nghiêng. Đây chỉ là một chiến lược; **không ghép thêm `ctx.scale(DPR, DPR)` sau nó**.

`setTransform()` thay thế phép biến đổi hiện tại. Dùng nó để thiết lập lại có chủ đích, thay vì gọi `scale()` lặp qua các khung và vô tình tích lũy độ phóng. [Tài liệu `setTransform`](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/setTransform).

Đổi thuộc tính `canvas.width` hoặc `canvas.height` đặt lại nội dung và trạng thái context; ngay cả gán lại cùng giá trị cũng có tác dụng đặt lại. Vì vậy chỉ đổi khi cần, rồi thiết lập lại transform, lọc ảnh và kiểu vẽ mà ứng dụng sử dụng. [Tài liệu kích thước canvas](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/width).

### Cách dùng ảnh logic trung gian

Với pixel art, có thể vẽ cả thế giới vào canvas nội bộ `320 × 180`, sau đó chỉ phóng ảnh đó ra bộ đệm đích. Mỗi pixel của cảnh được quyết định ở lưới thấp trước, rồi toàn cảnh được phóng cùng nhau.

Trong chiến lược này, canvas đích thường vẽ bằng **pixel bộ đệm**, transform là đơn vị. DPR chỉ giúp quyết định kích thước bộ đệm; nó không xuất hiện lần nữa trong vị trí nhân vật.

Không nên trộn hai chiến lược mà không chuyển hệ tọa độ rõ ràng. Ví dụ đã tính hình chữ nhật đích bằng pixel bộ đệm mà context vẫn scale theo DPR thì nội dung sẽ lớn hơn dự kiến.

## Đi từ tọa độ chuột về tọa độ trò chơi

Giả sử:

- `clientX`, `clientY` là vị trí con trỏ theo viewport trang.
- `rect` là hình chữ nhật canvas theo cùng viewport.
- `Bw`, `Bh` là kích thước bitmap canvas.
- `(ox, oy, s)` là bố trí khung logic **trong bộ đệm**.

Phép đổi:

```text
bx = (clientX - rect.left) × Bw / rect.width
by = (clientY - rect.top)  × Bh / rect.height
lx = (bx - ox) / s
ly = (by - oy) / s
```

Nếu `lx < 0`, `ly < 0`, `lx ≥ Lw` hoặc `ly ≥ Lh`, con trỏ đang ngoài vùng chơi, kể cả khi vẫn nằm trên phần tử canvas. Không ép tọa độ vào biên rồi kích hoạt ô ngoài cùng: bấm vào dải trống không được tính là bấm bàn chơi.

Để ra thế giới trong trường hợp camera chỉ tịnh tiến và zoom:

```text
worldX = logicalX / Z + cameraLeft
worldY = logicalY / Z + cameraTop
```

Nếu camera quay, bạn cần nghịch đảo đầy đủ phép biến đổi camera; hai phép chia ở trên không còn đủ.

`getBoundingClientRect()` bao gồm border và padding. Ví dụ thực hành chủ động bỏ chúng khỏi canvas, đặt trang trí lên phần tử bọc để công thức đơn giản. Nếu sản phẩm có border/padding hoặc transform phức tạp, phải quy về vùng nội dung đúng thay vì dùng công thức này một cách máy móc. [Tài liệu `getBoundingClientRect`](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect).

## Sản phẩm mẫu / Ví dụ hoàn chỉnh

### Bối cảnh, đầu vào và đầu ra

Một nhóm đang làm nguyên mẫu game pixel art có bàn chơi cố định. Cần một phòng thử cho biết ảnh bị đổi kích thước ở tầng nào, đồng thời không để resize đổi vận tốc hoặc làm lệch điểm bấm. Đầu ra là một trang HTML độc lập có cảnh chuyển động, bộ chọn chính sách và bảng số đo trực tiếp.

Tạo một file HTML trên máy học tập, dán toàn bộ ví dụ sau và mở bằng trình duyệt hiện đại. Ví dụ không tải tài nguyên ngoài:

- Cảnh logic cố định `320 × 180`.
- Sprite tự vẽ `16 × 24`, pivot ở chân, di chuyển theo thời gian.
- Chọn fit phân số hoặc bội nguyên **trong bộ đệm**.
- Bật/tắt làm mượt ở lần phóng cảnh.
- Bấm vào cảnh để đặt dấu tọa độ; bấm dải trống không đặt dấu.
- Resize bề mặt và quan sát số đo. DPR kết xuất được giới hạn tối đa 2 như một lựa chọn ngân sách của demo, không phải quy tắc bắt buộc.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Phòng thử độ phân giải 2D</title>
<style>
  body { margin: 20px; background: #101827; color: #e7edf7;
         font: 16px/1.5 system-ui, sans-serif; }
  .controls { display: flex; flex-wrap: wrap; gap: 16px; margin-bottom: 12px; }
  #stage { width: min(100%, 1100px); height: 55vh; min-height: 160px;
           position: relative; outline: 1px solid #72819a;
           resize: vertical; overflow: hidden; }
  canvas { position: absolute; inset: 0; width: 100%; height: 100%;
           display: block; border: 0; padding: 0; touch-action: none; }
  output { display: block; white-space: pre-wrap; margin-top: 12px; }
</style>
<h1>Phòng thử độ phân giải 2D</h1>
<div class="controls">
  <label>Phóng cảnh:
    <select id="mode">
      <option value="integer">Bội nguyên trong buffer</option>
      <option value="fit">Fit phân số</option>
    </select>
  </label>
  <label><input id="smooth" type="checkbox"> Làm mượt ảnh phóng</label>
</div>
<div id="stage"><canvas id="screen" aria-label="Cảnh thử, bấm để đo tọa độ"></canvas></div>
<output id="info"></output>
<script>
"use strict";
const LW = 320, LH = 180;
const screen = document.querySelector("#screen");
const ctx = screen.getContext("2d");
const mode = document.querySelector("#mode");
const smooth = document.querySelector("#smooth");
const info = document.querySelector("#info");
const scene = document.createElement("canvas");
scene.width = LW; scene.height = LH;
const g = scene.getContext("2d");
const sprite = document.createElement("canvas");
sprite.width = 16; sprite.height = 24;
const a = sprite.getContext("2d");
a.fillStyle = "#ffc766"; a.fillRect(4, 0, 8, 8);
a.fillStyle = "#5bd6ca"; a.fillRect(2, 8, 12, 11);
a.fillStyle = "#f7f9fd"; a.fillRect(3, 19, 4, 5); a.fillRect(9, 19, 4, 5);
a.fillStyle = "#101827"; a.fillRect(9, 2, 2, 2);

// Hàm thuần: đầu vào và kết quả đều theo pixel bộ đệm.
function layout(bw, bh, integer) {
  if (!(bw > 0 && bh > 0)) throw new Error("Bề mặt phải có kích thước dương");
  const fit = Math.min(bw / LW, bh / LH);
  const k = Math.floor(fit);
  const fallback = integer && k < 1;
  const s = integer && !fallback ? k : fit;
  return { bw, bh, s, ox: Math.floor((bw - LW * s) / 2),
           oy: Math.floor((bh - LH * s) / 2), fallback };
}
function logicalPoint(clientX, clientY, rect, v) {
  if (!(rect.width > 0 && rect.height > 0)) return null;
  const x = ((clientX - rect.left) * v.bw / rect.width - v.ox) / v.s;
  const y = ((clientY - rect.top) * v.bh / rect.height - v.oy) / v.s;
  return x >= 0 && y >= 0 && x < LW && y < LH ? { x, y } : null;
}
let dirty = true, lastRatio = 0, view = null, cssSize = { width: 0, height: 0 };
new ResizeObserver(() => { dirty = true; }).observe(screen);
mode.addEventListener("change", () => { dirty = true; });
function syncSurface() {
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  if (ratio !== lastRatio) dirty = true;
  if (!dirty) return;
  const rect = screen.getBoundingClientRect();
  if (!(rect.width > 0 && rect.height > 0)) { view = null; return; }
  const bw = Math.max(1, Math.round(rect.width * ratio));
  const bh = Math.max(1, Math.round(rect.height * ratio));
  if (screen.width !== bw) screen.width = bw;
  if (screen.height !== bh) screen.height = bh;
  view = layout(bw, bh, mode.value === "integer");
  cssSize = { width: rect.width, height: rect.height };
  lastRatio = ratio; dirty = false;
}
let mark = null, message = "Bấm trong cảnh để đặt dấu.";
screen.addEventListener("pointerdown", event => {
  syncSurface();
  if (!view) return;
  const p = logicalPoint(event.clientX, event.clientY,
                         screen.getBoundingClientRect(), view);
  if (p) {
    mark = p;
    message = `Điểm logic: (${p.x.toFixed(2)}; ${p.y.toFixed(2)})`;
  } else {
    message = "Ngoài vùng chơi: không đổi dấu.";
  }
});
let x = 24, direction = 1, previous = null;
function frame(now) {
  const dt = previous === null ? 0 : Math.min((now - previous) / 1000, 0.05);
  previous = now;
  syncSurface();
  x += direction * 40 * dt; // Đơn vị logic/giây, không dùng DPR.
  if (x >= 296) { x = 296; direction = -1; }
  if (x <= 24) { x = 24; direction = 1; }
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.fillStyle = "#233c57"; g.fillRect(0, 0, LW, LH);
  g.fillStyle = "#335573";
  for (let gx = 0; gx < LW; gx += 16) g.fillRect(gx, 0, 1, LH);
  g.fillStyle = "#395e4b"; g.fillRect(0, 152, LW, 28);
  g.imageSmoothingEnabled = false;
  g.drawImage(sprite, Math.round(x) - 8, 152 - 24);
  if (mark) {
    const mx = Math.floor(mark.x), my = Math.floor(mark.y);
    g.fillStyle = "#ff7790";
    g.fillRect(mx - 3, my, 7, 1); g.fillRect(mx, my - 3, 1, 7);
  }
  if (view) {
    const v = view;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = "#080d16"; ctx.fillRect(0, 0, v.bw, v.bh);
    ctx.imageSmoothingEnabled = smooth.checked;
    ctx.drawImage(scene, 0, 0, LW, LH, v.ox, v.oy, LW * v.s, LH * v.s);
    info.textContent =
      `Logic: ${LW} × ${LH}; CSS: ${cssSize.width.toFixed(1)} × ${cssSize.height.toFixed(1)}\n` +
      `Buffer: ${v.bw} × ${v.bh}; DPR môi trường: ${window.devicePixelRatio || 1}; dùng tối đa: 2\n` +
      `Scale buffer/logic: ${v.s.toFixed(4)}; offset buffer: (${v.ox}; ${v.oy})\n` +
      `Sprite: 16 × 24 logic → ${(16 * v.s).toFixed(1)} × ${(24 * v.s).toFixed(1)} buffer\n` +
      (v.fallback ? "Bề mặt nhỏ: đang thu nhỏ phân số, không còn bội nguyên.\n" : "") + message;
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>
</html>
```

### Đọc ví dụ theo luồng dữ liệu

1. Sprite được tạo một lần ở kích thước `16 × 24`, không phụ thuộc màn hình.
2. `x` được cập nhật bằng thời gian; chỉ tọa độ vẽ được làm tròn.
3. `scene` luôn giữ kích thước logic. Không resize nó theo cửa sổ.
4. `syncSurface()` đo vùng CSS và chọn kích thước bitmap đích. Khi tỷ lệ môi trường thay đổi, nó tính lại ngay cả khi kích thước CSS không đổi.
5. `layout()` đặt cảnh trong bitmap. Hàm không đọc DPR và không biết DOM.
6. `logicalPoint()` đi ngược từ vị trí con trỏ về đúng cảnh đang hiển thị.
7. Nhãn đo nằm trong HTML, không nằm trong ảnh logic thấp, nên dễ đọc hơn khi cảnh bị thu nhỏ.

Demo giới hạn `dt` để chuyển động minh họa không nhảy xa sau khi tab bị treo nền. Đây không phải mô hình đồng bộ thời gian cho game nhiều người hoặc mô phỏng vật lý chính xác. Ở đây mục đích là tách đơn vị hiển thị khỏi chuyển động.

### Phân tích quyết định thiết kế và trường hợp biên

1. **Giữ ảnh trung gian 320 × 180:** Lưới vẽ cảnh không đổi theo màn hình nên sprite và nền dùng cùng một quy ước pixel logic. Chỉ một lần phóng toàn cảnh giúp kiểm soát pixel art; đổi lại chữ UI đặt ngoài canvas để không chịu độ phân giải thấp.
2. **Tách hai hàm thuần khỏi DOM:** `layout()` chỉ nhận kích thước bộ đệm, còn `logicalPoint()` dùng đúng bố trí đó để nghịch đảo. Có thể thử số học độc lập và tránh việc phần hiển thị dùng offset mới nhưng con trỏ vẫn dùng offset cũ.
3. **Giới hạn tỷ lệ kết xuất ở 2:** Chọn một ngân sách minh bạch cho demo, tránh tăng số pixel vô hạn theo DPR. Đây không phải mức tối ưu đã đo cho mọi thiết bị; sản phẩm thật phải đo thời gian khung và chất lượng trước khi chốt.
4. **Giữ trạng thái x là số thực, chỉ snap khi vẽ:** Tốc độ 40 đơn vị logic/giây không phụ thuộc lưới hiển thị. Nếu làm tròn trạng thái sau từng bước cập nhật, chuyển động chậm có thể đứng yên hoặc sai vận tốc.

**Nhánh biên cần chủ động xử lý:** Với bộ đệm `240 × 300`, integer fit cho `k = 0`; demo chuyển sang `s = 0,75`, offset nguyên `(0; 82)` và báo đang thu nhỏ phân số. Nó không ép `k = 1` rồi âm thầm cắt bàn chơi. Với vùng CSS bằng 0, `syncSurface()` bỏ kết xuất và `logicalPoint()` trả `null` thay vì chia cho 0. Bấm dải trống cũng trả `null`, giữ nguyên dấu cũ.

Offset được `floor` để căn trên lưới bộ đệm; tâm ảnh lệch khỏi tâm lý tưởng dưới một pixel bộ đệm, nên hai dải đối diện có thể chênh dưới hai pixel bộ đệm. Vì vậy tâm hình học của toàn canvas không nhất thiết chính xác là tâm logic, và phép nghịch đảo phải dùng offset thực, không dùng lại một offset lý tưởng chưa làm tròn.

### Kết quả cần quan sát

- Ở chế độ bội nguyên, tăng chiều rộng một chút có thể chỉ làm dải trống rộng hơn; đến ngưỡng tiếp theo cảnh mới nhảy từ tỷ lệ 2 lên 3.
- Ở chế độ fit, cảnh tận dụng diện tích hơn nhưng các ô có thể không còn đồng đều.
- Bật làm mượt khi phóng phân số làm biên màu mềm hơn. Tắt nó có thể tạo ô không đều, chứ không tự phục hồi bội nguyên.
- Đổi kích thước canvas không làm nhân vật chạy nhanh hơn trong hệ logic. Kích thước và vận tốc cảm nhận trên màn hình có thể thay đổi do scale.
- Bấm cùng vị trí tương đối trong cảnh phải cho cùng tọa độ logic. Bấm dải trống không dời dấu.
- Khi màn hình có DPR lớn hơn 2, bộ đệm bị giới hạn theo ngân sách demo. Độ rõ cuối cùng có thể thấp hơn cấu hình dùng toàn bộ mật độ; thông tin này không được che giấu.

Đừng dùng ảnh chụp thu nhỏ trong trình nhắn tin để đánh giá pixel-perfect: bản thân ảnh chụp có thể đã bị đổi kích thước thêm một lần.

## Chi phí độ phân giải và ngân sách hiệu năng

Với một bộ đệm màu không nén giả định 4 byte/pixel:

```text
Dung lượng dữ liệu màu ≈ Bw × Bh × 4 byte
```

Đây là ước lượng dữ liệu cho **một mặt ảnh màu**, không phải phép đo tổng VRAM hoặc bộ nhớ thực của trình duyệt. Tài nguyên dự phòng, nhiều bề mặt, bộ đệm khác và cách triển khai có thể làm chi phí khác đi.

Ví dụ vùng CSS `1280 × 720`:

| Tỷ lệ bộ đệm | Kích thước bitmap | Số pixel | Dữ liệu màu xấp xỉ |
|---:|---:|---:|---:|
| 1 | 1280 × 720 | 921.600 | 3,52 MiB |
| 1,5 | 1920 × 1080 | 2.073.600 | 7,91 MiB |
| 2 | 2560 × 1440 | 3.686.400 | 14,06 MiB |

`1 MiB = 1.048.576 byte`. Tăng tỷ lệ tuyến tính từ 1 lên 2 làm số pixel tăng 4 lần, không phải 2 lần. Nó không bảo đảm thời gian khung hình tăng đúng 4 lần: chương trình còn chịu giới hạn CPU, số lệnh vẽ, lấy mẫu texture, bộ nhớ và nhiều yếu tố khác.

Để chọn ngân sách:

1. Chốt ngưỡng đọc được và khả năng nhận diện vật thể trước.
2. Đo thời gian khung hình ở thiết bị đích, không chỉ nhìn FPS trung bình.
3. So sánh cùng một cảnh ở hai kích thước bộ đệm.
4. Nếu giảm độ phân giải thế giới, cân nhắc giữ UI/chữ ở lớp rõ hơn.
5. Không đổi scale collider hay vận tốc để “bù” cho giảm độ phân giải.

Tránh cấp lại bề mặt lớn ở mọi khung hình. Chỉ xử lý khi kích thước hoặc chính sách thay đổi; đừng biến thao tác kéo cửa sổ thành một chuỗi tái tạo tài nguyên không cần thiết.

## Lỗi thường gặp và cách sửa

Chẩn đoán bằng triệu chứng trước khi thử tùy chọn ngẫu nhiên. Mỗi hàng chỉ ra phép đo để phân biệt nguyên nhân và một cách sửa kiểm chứng được.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Kiểm tra phân biệt | Cách sửa cụ thể |
|---|---|---|---|
| Cả cảnh mờ trên màn hình mật độ cao | Chỉ tăng CSS, bitmap vẫn nhỏ nên ảnh cũ bị phóng | Ghi CSS size và bitmap size, không chỉ độ phân giải màn hình | Tính bitmap từ CSS × tỷ lệ kết xuất đã chọn; thiết lập lại transform theo hợp đồng đơn vị, không nhân DPR hai lần |
| Nhân vật lớn gấp đôi sau thay ảnh | Frame nhiều texel hơn nhưng PPU giữ cũ, làm đổi chiều rộng thế giới | So frame và PPU hoặc hình chữ nhật đích trước/sau import | Ảnh 32 → 64 texel thì PPU 16 → 32 nếu cần giữ rộng 2 đơn vị; giữ nguyên collider |
| Hình tròn bị dẹt | Stretch dùng sx khác sy, hình ảnh và cảm giác va chạm lệch nhau | Vẽ hình vuông chuẩn, so hai hệ số | Dùng một scale đồng đều theo min/max và chọn rõ fit hoặc crop, không kéo hai chiều tùy ý |
| Pixel không mờ nhưng nét dày mỏng | Scale phân số hoặc offset lệch lưới chia ô nguồn không đều | Thử bội nguyên và offset nguyên tại cùng tầng raster | Dùng integer fit khi đủ chỗ, căn offset nguyên; công bố fallback thay vì hứa pixel-perfect ở mọi màn hình |
| Bấm lệch sau resize hoặc bấm dải trống trúng mép bàn | Phép chiếu ngược bỏ offset hay trộn CSS/buffer, hoặc ép tọa độ vào biên | Đặt dấu ở 4 góc bên trong và một điểm trên dải trống | Đo rect hiện tại, đổi CSS → buffer rồi trừ offset/chia scale; trả null ngoài miền nửa mở của khung logic |
| Camera di chuyển làm tile rung | Sprite và tile snap ở hệ quy chiếu khác nhau, gây dịch chuyển tương đối | Dừng camera, sau đó dừng nhân vật để cô lập | Dùng chung camera và quy tắc snap khi vẽ; giữ vị trí mô phỏng là số thực |
| Đổi animation làm chân nhảy | Frame cắt sát làm mất pivot hoặc offset ảnh cắt | Vẽ chấm pivot và khung gốc qua các frame | Bảo toàn kích thước frame gốc, pivot chân và offset vùng cắt; đặt ảnh theo pivot thay vì góc ảnh cắt |
| Viền sprite có màu ảnh hàng xóm | Lấy mẫu atlas chạm ô kế bên | So sprite riêng với cùng sprite trong atlas, không scale/không quay | Sửa vùng cắt; thêm padding và kéo màu mép đủ cho lọc/mức thu nhỏ đang dùng, không đoán một số đệm chung |
| Hình mất hoặc lọc đổi sau resize | Gán width/height đặt lại context, làm mất transform và kiểu vẽ | Ghi thời điểm đổi bitmap và trạng thái trước lần vẽ tiếp theo | Chỉ gán kích thước khi khác; sau đó đặt lại transform, imageSmoothingEnabled và các kiểu cần dùng |
| Máy mật độ cao chậm hơn | Bộ đệm lớn tăng số pixel phải xử lý; chưa chắc là lỗi logic | Giữ nguyên cảnh/logic, chỉ giảm tỷ lệ kết xuất và đo thời gian khung | Chọn trần tỷ lệ theo phép đo; giữ UI dễ đọc và không đổi collider hay vận tốc để bù |

Một bảng đo tối thiểu nên ghi `logic size`, `CSS size`, `buffer size`, DPR môi trường, tỷ lệ kết xuất thực, chế độ fit, offset, kích thước sprite logic và thời gian khung. Không thể chẩn đoán chỉ bằng câu “game đang chạy ở 1080p”.

## Bài thực hành

### Bài 1: tính đúng tầng và tránh nhân hai lần

Khung logic `320 × 180` được đặt trong canvas CSS `960 × 540`. Bộ đệm dùng tỷ lệ 1,5 so với CSS. Sprite có kích thước logic `24 × 32` và không có scale riêng.

1. Tính kích thước bộ đệm, hệ số logic → CSS và logic → buffer.
2. Sprite rộng/cao bao nhiêu ở mỗi tầng?
3. Nếu đã vẽ bằng tọa độ buffer mà còn scale context thêm 1,5, sai ở đâu?

### Bài 2: bố trí và phép chiếu ngược

Khung logic `320 × 180`, bộ đệm `1000 × 700`, dùng integer fit. Canvas hiển thị `800 × 560 CSS px` và có góc trái trên tại `(100; 50)` theo viewport. Không có border, padding, xoay hoặc nghiêng.

1. Tính scale và offset trong bộ đệm.
2. Con trỏ tại `(500; 330)` tương ứng điểm logic nào?
3. Con trỏ tại `(105; 55)` có thuộc vùng chơi không?

### Bài 3: thay bộ ảnh mà không đổi luật chơi

Một frame rộng 48 texel với mật độ 24 texel/đơn vị. Camera dùng 20 pixel logic/đơn vị. Phiên bản ảnh mới rộng 96 texel nhưng nhân vật phải giữ nguyên chiều rộng thế giới.

1. Chọn mật độ mới và tính chiều rộng logic.
2. Collider đang rộng 1,4 đơn vị có cần đổi vì ảnh mới không?
3. Nếu animation mới bị cắt phần trong suốt, cần bảo toàn những thông tin nào?

### Bài 4: thử nghiệm có ghi nhận và xử lý bề mặt quá nhỏ

Đầu vào là phòng thử HTML hoàn chỉnh của bài, khung logic `320 × 180`, sprite `16 × 24`, tỷ lệ bộ đệm bằng `min(DPR, 2)`, offset dùng `floor`. Xét ba cấu hình độc lập: A có vùng CSS `960 × 540`, DPR 1; B có vùng CSS `700 × 700`, DPR 1,5; C có vùng CSS `240 × 300`, DPR 1. Đây là dữ liệu kiểm thử giả định, không phải số đo của thiết bị thực.

1. Lập bảng 6 hàng cho hai chế độ fit và integer ở mỗi cấu hình: kích thước bộ đệm, scale, offset, có fallback hay không. Có thể gọi hàm thuần với dữ liệu giả định thay vì đổi DPR thật của máy.
2. Với mỗi hàng, nêu điều dự kiến đổi/không đổi khi bật làm mượt. Khi có trình duyệt, quan sát thêm độ đồng đều của ô, vùng trống và độ chính xác khi bấm; ghi riêng kết quả thực đo, không biến dự đoán thành xác nhận đã chạy.
3. Bổ sung hai ca biên: rect có chiều rộng 0 và con trỏ nằm đúng cạnh phải của vùng logic. Nêu kết quả cần có và vì sao không được ép vào ô cuối.
4. Đề xuất cấu hình phát hành cho một game bàn cờ nhiều người cần thấy cùng toàn bộ bàn và nhận diện pixel art rõ. Nộp bảng thử cùng một đoạn giải thích lựa chọn, điều kiện fallback và cách giữ UI dễ đọc.

Không có một bộ tùy chọn thắng mọi bài kiểm tra. Lời giải cần lý do gắn với game: toàn bộ bàn chơi phải hiện, nét vẽ tay cần mềm, UI phải đọc được hay vùng nhìn nhiều người cần công bằng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Lời giải bài 1

- Buffer: `1440 × 810`.
- Logic → CSS: `3`; logic → buffer: `4,5`.
- Sprite: `24 × 32` logic, `72 × 96` CSS, `108 × 144` buffer.
- Nếu đã dùng kích thước `108 × 144` buffer mà scale context thêm `1,5`, bạn đổi đơn vị thêm một lần nữa; kết quả dự định bị phóng tiếp. Chọn một hợp đồng: lệnh vẽ nhận logic/CSS và context đổi đơn vị, hoặc lệnh vẽ nhận buffer và context không scale.

### Lời giải bài 2

- `k = floor(min(1000/320, 700/180)) = 3`.
- Vùng ảnh `960 × 540`, offset `(20; 80)`.
- Với `(500; 330)`: vị trí trong canvas CSS là `(400; 280)`, sang buffer thành `(500; 350)`, sang logic thành `((500−20)/3; (350−80)/3) = (160; 90)`.
- Với `(105; 55)`: buffer là `(6,25; 6,25)`, nằm trước cả offset trái và trên. Điểm đó ngoài vùng chơi, không kích hoạt trò chơi.

### Lời giải bài 3

- Chiều rộng thế giới cũ: `48/24 = 2` đơn vị.
- Mật độ mới: `96/2 = 48` texel/đơn vị.
- Chiều rộng logic vẫn `2 × 20 = 40` pixel logic.
- Collider vẫn rộng `1,4` đơn vị, trừ khi thiết kế gameplay chủ động thay đổi. Không phóng collider chỉ vì ảnh có nhiều texel hơn.
- Giữ kích thước frame gốc, pivot và offset vùng cắt. Các frame phải cùng quy ước điểm đứng, nếu không chân có thể trượt dù vật thể không di chuyển.

### Lời giải bài 4

| Cấu hình | Chế độ | Bộ đệm | Scale | Offset buffer | Fallback |
|---|---|---|---:|---|---|
| A | Fit | 960 × 540 | 3 | (0; 0) | Không |
| A | Integer | 960 × 540 | 3 | (0; 0) | Không |
| B | Fit | 1050 × 1050 | 3,28125 | (0; 229) | Không |
| B | Integer | 1050 × 1050 | 3 | (45; 255) | Không |
| C | Fit | 240 × 300 | 0,75 | (0; 82) | Không |
| C | Integer | 240 × 300 | 0,75 | (0; 82) | Có |

Ở B-fit, chiều cao ảnh là 590,625 và offset lý tưởng là 229,6875; hàm lấy floor thành 229. Ở C, không tồn tại bội nguyên dương vừa khung nên integer chủ động dùng fit phân số. Tên chế độ không đủ để kết luận scale thực, phải đọc cả cờ fallback.

Bật làm mượt chỉ thay cách lấy mẫu ở lần phóng cảnh; không được đổi bộ đệm, scale, offset, tốc độ logic hay phép đổi tọa độ. Với fit phân số, dự kiến biên mềm hơn khi bật và ô có thể không đều khi tắt. Đây là dự đoán cần đối chiếu trên trình duyệt, không phải bằng chứng đã kiểm thử hiển thị. Điểm bấm được tính đúng theo ảnh thực đang đặt, kể cả offset floor.

Rect rộng 0 phải cho `null` ở hàm đổi tọa độ và không tạo phép chia vô hạn. Cạnh phải tương ứng `x = 320` phải bị loại vì miền hợp lệ là `0 ≤ x < 320`; ép về 319 sẽ biến bấm ngoài thành thao tác hợp lệ sai.

Với game bàn cờ đã nêu, chọn khung logic cố định, giữ tỷ lệ và integer fit khi đủ chỗ, tắt smoothing cho phong cách pixel art. Không mở rộng vùng nhìn gameplay theo màn hình vì có thể tạo khác biệt thông tin. Khi quá nhỏ, cho fit phân số kèm thông báo hoặc thiết kế bố cục thay thế đã thử nghiệm; giữ nhãn/nút ở lớp UI rõ, không cắt bàn hay tăng collider theo DPR. Bảng kiểm thử thực phải ghi thiết bị, trình duyệt và quan sát riêng với bảng dự đoán.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao DPR lớn hơn không tự làm nhân vật rộng hơn trong thế giới?
2. Khi nào nên dùng expand thay vì fit, và expand có rủi ro gì trong trò chơi nhiều người?
3. Tại sao tắt imageSmoothingEnabled vẫn có thể cho các cột pixel dày mỏng khác nhau?
4. Điều gì xảy ra nếu gán canvas.width bằng đúng giá trị cũ trong mỗi khung hình?
5. Vì sao cần snap tọa độ vẽ sau phép trừ camera, thay vì làm tròn trạng thái x sau từng bước cập nhật?
6. Nếu tăng tỷ lệ bộ đệm từ 1 lên 2, số pixel và thời gian khung có nhất thiết cùng tăng theo một hệ số không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. DPR liên hệ mật độ thiết bị với CSS, không định nghĩa đơn vị mô phỏng. Giữ PPU hoặc hình chữ nhật đích thế giới và camera không đổi thì nhân vật vẫn rộng như cũ; chỉ số mẫu để biểu diễn ảnh có thể tăng.
2. Expand hợp khi thiết kế cho phép thấy thêm thế giới để tận dụng tỷ lệ cửa sổ. Trong nhiều người, người có vùng nhìn rộng có thể thấy đối thủ sớm hơn, nên phải giới hạn vùng nhìn gameplay hoặc chứng minh luật không tạo lợi thế. Fit giữ cùng toàn bộ khung cho mọi người nhưng chấp nhận dải trống.
3. Nearest không thể chia một số pixel đích thành các nhóm nguyên bằng nhau khi tỷ lệ không nguyên. Nó tránh trộn màu nhưng không sửa scale phân số, offset lệch lưới hoặc phép co giãn tiếp theo.
4. Context và nội dung bị đặt lại dù giá trị không đổi. Transform, lọc và kiểu vẽ có thể mất, đồng thời phát sinh công việc không cần thiết; chỉ gán khi kích thước khác và khôi phục trạng thái trước khi vẽ.
5. Mô phỏng cần giữ phần lẻ để tích lũy chuyển động đúng theo thời gian. Snap sau phép camera chỉ lượng tử hóa đầu ra, đồng thời cho sprite/tile dùng cùng lưới; làm tròn trạng thái sẽ thay chuyển động thật và có thể khiến tốc độ thấp đứng yên.
6. Cả hai chiều bộ đệm gấp đôi thì số pixel gấp 4; dữ liệu màu cho một mặt ảnh cùng định dạng cũng xấp xỉ gấp 4. Thời gian khung không bắt buộc gấp 4 vì còn CPU, số lệnh vẽ, băng thông và nút thắt khác; phải đo cùng cảnh trên thiết bị đích.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đơn vị của vị trí, tốc độ, kích thước sprite, camera, CSS và bộ đệm; mỗi phép đổi chỉ được áp dụng một lần.
- [ ] Thay ảnh có gấp đôi texel nhưng kiểm chứng chiều rộng thế giới, pivot chân và collider không đổi ngoài ý muốn.
- [ ] Thử ít nhất tỷ lệ rộng, vuông và hẹp; toàn bộ đối tượng bắt buộc vẫn nhìn thấy theo chính sách đã chọn.
- [ ] Kiểm tra integer fit tại ngưỡng k = 1 và k = 0; fallback không âm thầm crop hoặc tạo scale bằng 0.
- [ ] Kiểm tra DPR phân số, DPR vượt trần và đổi màn hình/zoom trang; bảng đo ghi cả DPR môi trường lẫn tỷ lệ bộ đệm thực.
- [ ] Bấm thử gần bốn góc trong vùng chơi và trên dải trống sau resize; chỉ vùng hợp lệ làm thay đổi dấu hoặc trạng thái game.
- [ ] Xử lý rect rộng/cao bằng 0 mà không chia cho 0; cảnh có thể phục hồi khi bề mặt hiện lại.
- [ ] Chỉ thay kích thước bitmap khi cần; đặt lại transform, smoothing và kiểu vẽ sau lần thay đó.
- [ ] So camera đứng yên/di chuyển và nhiều frame animation để phát hiện rung do snap, pivot hoặc offset ảnh cắt.
- [ ] Đo thời gian khung cùng cảnh trên thiết bị đích trước/sau đổi độ phân giải; giữ UI đọc được và vùng nhìn nhiều người công bằng.

## Những điều cần giữ lại

- Độ phân giải ảnh nguồn, kích thước thế giới và mật độ màn hình là ba quyết định khác nhau.
- Hãy đặt tên biến theo đơn vị: `worldX`, `logicalWidth`, `cssWidth`, `bufferWidth`. Tên rõ giúp ngăn lỗi tốt hơn một hằng số scale rải khắp chương trình.
- Giữ tỷ lệ hình học và chính sách vùng nhìn trước, rồi mới tối ưu mức độ tận dụng màn hình.
- Với pixel art, kiểm soát cả lấy mẫu, scale và vị trí đặt lên lưới. Tắt làm mượt chỉ giải quyết một phần.
- Đầu vào phải dùng phép nghịch đảo của chính bố trí đang hiển thị, bao gồm dải trống.
- Thay ảnh, DPR hoặc độ phân giải kết xuất không được tự ý thay luật di chuyển, collider hoặc trạng thái nhiều người chơi.
- Đo trên các cấu hình đích và công bố chính sách dự phòng khi màn hình quá nhỏ hoặc ngân sách kết xuất bị giới hạn.

## Tài liệu tham khảo

- [MDN: Window.devicePixelRatio](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio) — Tra quan hệ pixel CSS/vật lý, ảnh hưởng của zoom trang và cách tạo canvas mật độ cao.
- [MDN: CanvasRenderingContext2D.imageSmoothingEnabled](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/imageSmoothingEnabled) — Tra trạng thái lọc khi phóng ảnh; phân biệt với yêu cầu scale và căn lưới.
- [MDN: HTMLCanvasElement.width](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/width) — Tra tác dụng đặt lại bitmap/context khi gán kích thước, kể cả gán lại cùng giá trị.
- [MDN: CanvasRenderingContext2D.setTransform](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/setTransform) — Tra cách thay thế ma trận hiện tại để tránh tích lũy scale khi resize hoặc vẽ lại.
- [MDN: Element.getBoundingClientRect](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect) — Tra hệ tọa độ viewport và việc số đo chứa border/padding trước khi đổi tọa độ con trỏ.
- [Godot Engine: Multiple resolutions](https://docs.godotengine.org/en/stable/tutorials/rendering/multiple_resolutions.html) — Tra base size, chính sách stretch, khác biệt canvas_items/viewport và scale nguyên cho pixel art.
