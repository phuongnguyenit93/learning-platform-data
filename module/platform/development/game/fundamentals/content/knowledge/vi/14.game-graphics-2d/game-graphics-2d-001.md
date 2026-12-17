# Hiển thị sprite, lớp vẽ và thứ tự chồng hình

> **Trọng tâm bài học:** dựng sprite từ điểm neo và điều khiển phần hình nào che phần hình nào bằng lớp vẽ cùng khóa độ sâu. **Nguyên tắc cốt lõi:** thứ tự vẽ phải xuất phát từ quan hệ không gian đã định nghĩa, không từ chiều cao ảnh hay thứ tự cập nhật đối tượng; thay đổi hình ảnh không được ngầm thay đổi luật chơi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ảnh nguồn, sprite đang hiển thị, vị trí logic và điểm neo của sprite.
- Tính vị trí vẽ từ điểm neo thay vì tùy tiện dùng góc trên trái của ảnh.
- Thiết kế các lớp nền, bóng, đối tượng, tiền cảnh và giao diện.
- Xây dựng danh sách lệnh vẽ, sắp xếp bằng khóa đầy đủ và giải thích vì sao mỗi vật xuất hiện trước hoặc sau vật khác.
- Dùng tọa độ chân để sắp xếp nhân vật trong một cảnh nhìn từ trên xuống.
- Nhận biết khi nào cần tách một hình thành nhiều phần thay vì tiếp tục thay số thứ tự.
- Kiểm tra nguyên mẫu bằng các tình huống đứng trước, đứng sau, bằng độ sâu và chồng hình trong suốt.

Một nhân vật có thể di chuyển đúng, va chạm đúng nhưng vẫn trông như đi xuyên qua cây chỉ vì được vẽ sai thứ tự. Trong trò chơi 2D, hình ảnh trên màn hình không tự biết vật nào ở gần người chơi hơn. Ta phải mô tả quan hệ đó bằng tọa độ, điểm neo và quy tắc sắp xếp nhất quán.

Bài học thuộc chương **Đồ họa 2D** của mô-đun **GAME_DEVELOPMENT_FUNDAMENTALS**. Trọng tâm là dựng một khung hình có sprite, phân lớp và che khuất có chủ đích, rồi nối phần hiển thị với vòng lặp cập nhật trò chơi. Nguyên mẫu dùng HTML Canvas để nhìn thấy trực tiếp thứ tự lệnh vẽ; các nguyên tắc vẫn có thể chuyển sang một engine 2D khác.

## Bối cảnh và phạm vi

Cần biết biến, mảng, hàm, đối tượng và vòng lặp cập nhật ở mức cơ bản. Không cần có ảnh tải ngoài, thư viện đồ họa hay máy chủ để chạy ví dụ chính. Bài không xây dựng hệ thống vật lý, hoạt ảnh sprite sheet, camera đầy đủ hoặc bộ dựng hình 3D. Những vấn đề đó chỉ được nhắc khi chúng ảnh hưởng trực tiếp đến thứ tự vẽ.

## 1. Sprite là hình thể hiện, không phải toàn bộ đối tượng trò chơi

Một cách tổ chức đơn giản là phân biệt ba phần:

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Tài nguyên ảnh | Vẽ bằng dữ liệu hình ảnh nào? | Một ảnh nhân vật hoặc một vùng trong atlas |
| Trạng thái trò chơi | Đối tượng đang làm gì, ở đâu? | Vị trí chân, vận tốc, máu, trạng thái nhảy |
| Dữ liệu hiển thị | Vẽ tài nguyên đó như thế nào? | Lớp, điểm neo, kích thước, độ trong suốt |

Trong bài này, **sprite** là một hình ảnh 2D được đặt vào cảnh với các thuộc tính hiển thị. Nhiều sprite có thể dùng chung một ảnh nguồn nhưng có vị trí, kích thước hoặc độ trong suốt khác nhau. Ngược lại, một đối tượng trò chơi có thể cần nhiều sprite: thân nhân vật, bóng dưới chân, vũ khí cầm tay và biểu tượng nhiệm vụ.

Không suy ra trạng thái trò chơi từ việc có nhìn thấy sprite hay không. Nhân vật bị tán cây che vẫn có thể di chuyển; sprite đặt `alpha = 0` không có nghĩa đối tượng mất va chạm; bóng là một phần hình ảnh, không phải một vật rắn. Việc tách biệt này giúp thay đổi cách vẽ mà không vô tình đổi luật chơi.

### 1.1. Ảnh chữ nhật không đồng nghĩa vật thể chữ nhật

Một ảnh cây thường là hình chữ nhật chứa cả thân, tán và vùng trong suốt. Kích thước ảnh cho biết vùng tài nguyên cần vẽ, không trực tiếp cho biết:

- Điểm cây chạm đất.
- Phạm vi người chơi bị cây chặn.
- Phần nào của tán được phép che nhân vật.
- Độ sâu của cây trong cảnh.

Vì thế, không lấy góc dưới của mọi ảnh làm chân nếu ảnh có khoảng đệm trong suốt không thống nhất. Cần một quy ước điểm neo rõ ràng ngay từ dữ liệu tài nguyên.

### 1.2. Ba loại thứ tự dễ bị nhầm

**Thứ tự trong danh sách đối tượng** phục vụ quản lý dữ liệu. **Thứ tự cập nhật** phục vụ mô phỏng. **Thứ tự vẽ** phục vụ tạo hình ảnh. Ba thứ tự này có thể khác nhau.

Ví dụ, danh sách được tạo theo thứ tự `nhân vật → cây → thùng`. Khi nhân vật đi qua phía trước cây, danh sách quản lý không cần đổi chỗ. Bộ dựng hình chỉ xây một danh sách lệnh vẽ khác cho khung hình đó. Không dùng việc sửa thứ tự mảng đối tượng gốc như một cách ngầm điều khiển cả mô phỏng lẫn hiển thị.

## 2. Một hợp đồng vẽ đơn giản: lệnh sau phủ lên lệnh trước

Xét bộ dựng hình Canvas 2D với phép ghép `source-over`. Vùng ảnh mới được ghép lên nội dung đã có; đây cũng là chế độ ghép mặc định. Do đó, khi các vùng vẽ giao nhau, đổi thứ tự lệnh có thể đổi kết quả nhìn thấy. [Tài liệu MDN về `globalCompositeOperation`](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/globalCompositeOperation) mô tả quy tắc ghép này.

Với sprite đục hoàn toàn, cách nhớ là **vẽ xa trước, gần sau**. Với sprite có alpha, phần ảnh trước vẫn có thể góp màu qua phần ảnh sau, nhưng thứ tự vẫn quan trọng.

Giả sử nền trắng, một miếng đỏ và một miếng xanh lam đều có alpha bằng `0.5`. Để minh họa thứ tự, ta tính trực tiếp trên các giá trị kênh màu chuẩn hóa và bỏ qua vấn đề không gian màu:

```text
C_kết_quả = alpha_nguồn × C_nguồn
          + (1 - alpha_nguồn) × C_nền_đã_có

Trắng → đỏ 50% → xanh lam 50%: (0.50, 0.25, 0.75)
Trắng → xanh lam 50% → đỏ 50%: (0.75, 0.25, 0.50)
```

Hai kết quả khác nhau dù dùng cùng ảnh, vị trí và alpha. Không thể tự do gom tất cả sprite cùng texture lại rồi vẽ nếu cách gom làm đảo quan hệ chồng hình. Tối ưu số lần đổi tài nguyên phải giữ đúng hợp đồng hiển thị hoặc dùng một giải pháp dựng hình khác phù hợp.

Quy ước xuyên suốt bài:

> **Khóa nhỏ được vẽ trước. Khóa lớn được vẽ sau.** Đây là quy ước của nguyên mẫu, không phải quy luật về dấu của mọi engine.

Trong engine thực tế, cần kiểm tra lớp vẽ, chỉ số độ sâu và cơ chế sắp xếp của renderer đang dùng. Không áp dấu số từ ví dụ này sang một công cụ khác mà chưa xác nhận.

## 3. Vị trí, điểm neo và hệ tọa độ

### 3.1. Dùng chân làm vị trí logic trong cảnh nhìn từ trên xuống

Nguyên mẫu dùng hệ tọa độ màn hình: gốc ở góc trên trái, `x` tăng sang phải, `y` tăng xuống dưới. Với một mặt đất phẳng nhìn từ trên xuống, đối tượng có chân ở `y` lớn hơn được xem là ở phía trước đối tượng có chân ở `y` nhỏ hơn.

Giả sử nhân vật có ảnh rộng `32`, cao `48` và vị trí logic là `(200, 300)`. Nếu điểm neo ở chính giữa cạnh dưới thì:

```text
anchorX = 0.5
anchorY = 1.0

left = x - anchorX × width  = 200 - 0.5 × 32 = 184
top  = y - anchorY × height = 300 - 1.0 × 48 = 252
```

Góc vẽ là `(184, 252)`, nhưng khóa độ sâu là `300`, không phải `252`. Với cây cao `144` đặt chân tại cùng `(200, 300)`, mép trên ảnh nằm ở `156`, nhưng cây vẫn có cùng mức tiếp đất với nhân vật. Sắp xếp theo mép trên sẽ khiến chiều cao ảnh làm sai cảm giác xa gần.

Công thức tổng quát khi ảnh được vẽ thành kích thước đích `drawWidth × drawHeight`:

```text
drawX = worldX - cameraX - anchorX × drawWidth
drawY = worldY - cameraY - anchorY × drawHeight
```

Công thức này chỉ xét tịnh tiến camera, chưa xét xoay hay phóng đại. Điểm neo chuẩn hóa `(0.5, 1)` nghĩa là giữa cạnh dưới; `(0.5, 0.5)` nghĩa là tâm ảnh. Với sprite có khoảng đệm không đồng đều, có thể dùng điểm neo tính bằng pixel hoặc dữ liệu điểm chân riêng, miễn quy đổi đúng theo kích thước đích.

### 3.2. Đừng để chuyển động minh họa đổi độ sâu mặt đất

Một nhân vật nhảy có thể có:

```text
groundX, groundY: điểm chiếu xuống mặt đất
jumpHeight: độ nâng lên để thể hiện cú nhảy

spriteY = groundY - jumpHeight
sortY   = groundY
shadowY = groundY
```

Nếu dùng `spriteY` để sắp xếp, khi nhảy lên nhân vật có thể bất ngờ bị xếp ra sau một cái thùng dù chân chiếu xuống đất chưa đổi vị trí. Độ cao của cú nhảy và vị trí trên mặt đất là hai đại lượng khác nhau. Nếu trò chơi có cầu, tầng lầu hoặc cơ chế thật sự cho phép vượt qua vật khác, cần thêm mô hình tầng không gian và luật va chạm; chỉ trừ `jumpHeight` không giải quyết được điều đó.

Tương tự, hiệu ứng rung hoặc nhún của hình ảnh không nên làm thay đổi `sortY`. Điểm neo dùng để vẽ có thể dịch nhẹ để tạo cảm giác chuyển động; khóa sắp xếp nên dựa trên ý nghĩa không gian mong muốn.

### 3.3. Camera không phải công cụ sửa thứ tự

Tịnh tiến cùng một camera cho mọi vật bảo toàn quan hệ lớn nhỏ của `y`. Ta có thể giữ khóa sắp xếp trong tọa độ thế giới và chỉ chuyển sang tọa độ màn hình khi vẽ. Điều này giúp tránh trộn vị trí HUD, vị trí thế giới và tọa độ sau camera.

Với cảnh đẳng phối, camera xoay hoặc mặt đất không phẳng, `worldY` đơn thuần có thể không biểu diễn độ sâu cần thiết. Cần định nghĩa hàm chiếu và khóa độ sâu phù hợp với cảnh. Bài này chỉ dùng mặt đất 2D phẳng, không camera, để quan sát rõ quy tắc cơ bản.

## 4. Lớp vẽ giải quyết quan hệ lớn; khóa độ sâu giải quyết quan hệ bên trong

Một bảng lớp mẫu:

| Giá trị lớp | Tên | Nội dung | Quy tắc trong lớp |
|---:|---|---|---|
| 0 | Nền | Màu nền, ô đất, vạch đường | Vẽ trước các vật thể |
| 10 | Bóng mặt đất | Bóng đơn giản của vật thể | Không che thân nhân vật |
| 20 | Thế giới | Nhân vật, cây, thùng đứng trên đất | Sắp xếp theo điểm tiếp đất |
| 30 | Tiền cảnh cố định | Lá cây sát mép camera, màn che có chủ đích | Luôn nằm trước lớp 20 |
| 40 | Hiệu ứng phủ cảnh | Một lớp sương hoặc hiệu ứng màn hình đã thiết kế | Tùy yêu cầu hình ảnh |
| 100 | Giao diện | Thanh trạng thái, thông báo | Vẽ sau thế giới |

Các con số có khoảng trống để dễ thêm lớp khi cần; khoảng cách số không tự mang ý nghĩa vật lý. Lớp 100 không gần người chơi hơn 80 đơn vị so với lớp 20. Nó chỉ được ưu tiên vẽ sau trong hợp đồng này.

Không đặt toàn bộ cây ở lớp 30 nếu muốn nhân vật có lúc đứng trước thân cây. Một cây thuộc thế giới nên chia sẻ lớp 20 với nhân vật và được so bằng điểm chân. Lớp tiền cảnh chỉ dùng khi thật sự muốn có quan hệ che phủ cố định.

Hiệu ứng cũng không mặc định phải ở trên mọi thứ. Bụi dưới chân, đốm sáng gắn trên nhân vật và sương phủ màn hình có ba nhu cầu khác nhau. Đặt chúng vào lớp phù hợp, hoặc gắn vào nhóm hiển thị của chủ thể, thay vì gom tất cả thành một lớp hiệu ứng trên cùng.

### 4.1. Dùng một khóa có quy tắc hòa rõ ràng

Một khóa đủ dùng cho nguyên mẫu là:

```text
(layer, sortY, order, id)
```

So sánh lần lượt từ trái sang phải:

1. `layer`: quan hệ giữa các lớp lớn.
2. `sortY`: độ sâu của điểm chân trong lớp đang dùng Y-sort.
3. `order`: ưu tiên thủ công khi hai giá trị trước bằng nhau.
4. `id`: mã số duy nhất, ổn định, làm tiêu chí cuối cùng khi vẫn hòa.

```javascript
function compareCommands(a, b) {
  return (a.layer - b.layer)
      || (a.sortY - b.sortY)
      || (a.order - b.order)
      || (a.id - b.id);
}
```

Dữ liệu đầu vào phải là các số hữu hạn; `id` phải duy nhất giữa các lệnh vẽ của cùng khung hình. Trong bài này, `id` là số nguyên. Nếu dùng ID chuỗi, cần một phép so sánh chuỗi được định nghĩa riêng, không lấy chuỗi trừ nhau.

`order` không thắng `sortY` trong hợp đồng này. Tăng `order` lên rất lớn vẫn không khiến một đối tượng có `sortY = 200` được vẽ sau đối tượng có `sortY = 201`. Nếu cần ưu tiên tuyệt đối giữa hai nhóm, chọn lớp khác hoặc định nghĩa một hợp đồng khóa khác rồi áp dụng nhất quán. Không cộng lẫn mọi đại lượng thành `layer * 1000 + y` nếu chưa chứng minh giới hạn của `y`; tọa độ đủ lớn có thể tràn sang khoảng lớp kế tiếp.

Ví dụ:

| Đối tượng | Khóa |
|---|---|
| Thùng A | `(20, 260, 0, 10)` |
| Người chơi | `(20, 280, 0, 40)` |
| Cây | `(20, 300, 0, 20)` |
| Bụi lá tiền cảnh | `(30, 180, 0, 50)` |

Thứ tự vẽ là thùng A, người chơi, cây, bụi lá. Bụi lá vẫn vẽ sau cây dù `180 < 300`, vì lớp được xét trước. Khi người chơi xuống `y = 320`, thứ tự bên trong lớp 20 đổi thành thùng A, cây, người chơi. Lớp 30 không thay đổi vai trò.

### 4.2. Phá hòa ổn định nhưng không làm sai quy tắc độ sâu

Nếu hai chân có cùng `y`, đồ họa vẫn cần một kết quả có thể lặp lại. Tiêu chí `id` tránh việc kết quả phụ thuộc vô tình vào thứ tự thêm phần tử trong khung hình. Với nhiều máy khách, cần dùng cùng ID và dữ liệu nếu muốn cùng một kết quả hiển thị; điều đó không tự làm toàn bộ mô phỏng mạng trở nên xác định.

Không dùng comparator kiểu `Math.abs(a.y - b.y) < epsilon ? 0 : a.y - b.y` một cách tùy tiện. Việc coi các cặp gần nhau là bằng nhau có thể tạo quan hệ không nhất quán giữa ba đối tượng. Nếu thiết kế thật sự cần chia độ sâu thành từng dải, hãy lượng tử hóa thành một khóa rõ ràng, chẳng hạn `Math.floor(groundY / bandSize)`, rồi dùng các tiêu chí phá hòa ổn định. Đổi lại, hình có thể chuyển thứ tự tại biên dải. Chỉ thêm quy tắc này khi nó phục vụ cách trình bày mong muốn.

## 5. Từ trạng thái trò chơi đến một khung hình

Một luồng công việc dễ kiểm soát:

```mermaid
flowchart TD
    A["Nhận phím và thời gian khung hình"] --> B["Cập nhật trạng thái trò chơi"]
    B --> C["Sinh lệnh bóng và sprite từ điểm chân"]
    C --> D["Sắp xếp theo lớp, độ sâu, ưu tiên và ID"]
    D --> E["Vẽ nền rồi danh sách lệnh"]
    E --> F{"Debug đang bật?"}
    F -->|Có| G["Vẽ điểm chân và khóa để chẩn đoán"]
    F -->|Không| H["Vẽ giao diện sau thế giới"]
    G --> H
    H --> I["Chờ khung hình kế tiếp"]
    I --> A
```

Nhánh debug chỉ thêm thông tin quan sát sau khi vẽ thế giới; cả hai nhánh cùng dùng trạng thái đã cập nhật và không quay lại sửa mô phỏng. Đây là lý do bật/tắt nhãn không được làm nhân vật di chuyển khác đi.

**Danh sách lệnh vẽ** là một mảng tạm chứa thông tin đủ để renderer vẽ khung hình hiện tại: ảnh, vị trí, kích thước, điểm neo, alpha và khóa sắp xếp. Không nhất thiết mỗi lệnh tương ứng một đối tượng trò chơi. Một nhân vật có thể sinh ra một lệnh bóng và một lệnh thân.

Trong nguyên mẫu, dữ liệu số được chép vào lệnh vẽ, còn ảnh nguồn được chia sẻ bằng tham chiếu. `sort()` chỉ tác động lên mảng lệnh mới, không đổi thứ tự mảng thực thể gốc. Hàm vẽ không cộng vận tốc, thay máu hoặc quyết định va chạm. Phân chia này giúp việc bật một chế độ debug hay bỏ qua một lần vẽ không làm thay đổi luật chơi.

### 5.1. Vẽ một ảnh với điểm neo

Canvas cho phép vẽ cả ảnh đầy đủ lẫn vùng cắt của ảnh. Ví dụ dùng vùng nguồn và kích thước đích:

```javascript
ctx.drawImage(
  image,
  sourceX, sourceY, sourceWidth, sourceHeight,
  drawX, drawY, drawWidth, drawHeight
);
```

Các tọa độ nguồn mô tả vùng tài nguyên; các tọa độ đích mô tả vùng đặt trên canvas. Điểm neo phải được tính theo kích thước **đích**, không dùng nhầm chiều rộng của cả atlas. Tài liệu [MDN về `drawImage()`](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/drawImage) phân biệt các dạng lời gọi và loại nguồn ảnh có thể dùng, bao gồm một canvas khác.

Trong một dự án dùng ảnh tải ngoài, cần hoàn tất việc tải và giải mã ảnh trước khi tạo cảnh sẵn sàng hiển thị. Khi lỗi tải xảy ra, hiển thị placeholder và thông báo rõ thay vì để một nhân vật quan trọng biến mất im lặng. Nguyên mẫu dưới đây tạo ảnh nguồn bằng canvas trong bộ nhớ, nên không có phụ thuộc mạng hoặc bước tải ảnh bất đồng bộ.

### 5.2. Cô lập trạng thái vẽ

Các thiết lập như alpha, phép biến đổi và phép ghép có thể ảnh hưởng lệnh sau. Dùng cặp `save()` và `restore()` quanh phần thay đổi trạng thái giúp một sprite bán trong suốt không vô tình khiến cả cảnh phía sau bị mờ. `save()` lưu trạng thái vẽ, không chụp lại toàn bộ pixel đã vẽ. [MDN về `save()`](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/save) liệt kê các trạng thái được lưu.

```javascript
ctx.save();
ctx.globalAlpha = command.alpha;
ctx.globalCompositeOperation = "source-over";
ctx.drawImage(command.image, drawX, drawY);
ctx.restore();
```

Phải cân bằng số lần lưu và khôi phục. Nếu dùng `translate()` hoặc `scale()` để lật sprite, cần đặc biệt tránh để phép biến đổi rò sang sprite tiếp theo. Đối với sprite pixel art được phóng lớn, có thể tắt nội suy bằng `imageSmoothingEnabled = false`; đây là lựa chọn hiển thị, không thay đổi thứ tự che khuất. [MDN về `imageSmoothingEnabled`](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/imageSmoothingEnabled) giải thích tác động của thuộc tính này khi đổi kích thước ảnh.

## 6. Ví dụ hoàn chỉnh: đi trước và đi sau vật thể

**Kịch bản:** một nhân vật vàng đi trong sân có hai thùng, một cây và một bụi lá sát máy quay. Đầu vào cố định là canvas `800 × 480`, người chơi ở `(120, 330)`, thùng ở `(245, 265)` và `(550, 335)`, cây ở `(410, 300)`, bụi lá ở `(660, 420)`. Mọi tọa độ này đều là điểm chân; thân thuộc lớp 20, riêng bụi lá thuộc lớp 30 và bóng thuộc lớp 10. Đầu vào tương tác là phím di chuyển cùng hai nút đổi chế độ quan sát.

**Sản phẩm đầu ra:** một tệp HTML tự chứa, không tải ảnh từ mạng, hiển thị cảnh có thể điều khiển và khóa vẽ để đối chiếu. Ở trạng thái ban đầu, thứ tự các thân là thùng ID 10 → cây ID 20 → người chơi ID 40 → thùng ID 30 → bụi lá ID 50. Kết quả này xuất phát từ `y` trong lớp 20, rồi mới đến lớp 30, không phải từ thứ tự khai báo thực thể.

Lưu nguyên khối mã sau thành một tệp HTML và mở bằng trình duyệt có Canvas 2D. Nhấn vào vùng chơi để nhận bàn phím, sau đó dùng phím mũi tên hoặc WASD. Nút **Đổi Y-sort** cho phép so sánh thứ tự theo chân và thứ tự cố định theo ID. Nút **Bật/tắt debug** hiện điểm chân và khóa của từng sprite.

Mọi hình ảnh được tạo trong bộ nhớ. Cảnh chỉ minh họa hiển thị, **chưa có va chạm với thùng hoặc cây**. Người chơi được phép đi xuyên qua vị trí của chúng để dễ quan sát lúc thứ tự đổi. Đây không phải lỗi cần sửa bằng thay lớp vẽ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sprite và thứ tự chồng hình</title>
  <style>
    body { margin: 24px; background: #17212c; color: #eef4fa;
           font: 16px system-ui, sans-serif; }
    main { max-width: 800px; margin: auto; }
    button { padding: 8px 12px; margin: 0 8px 10px 0; }
    canvas { display: block; width: 100%; height: auto;
             border: 2px solid #91a8bd; background: #cadc9a; }
    canvas:focus { outline: 3px solid #ffd966; }
    p { line-height: 1.5; }
  </style>
</head>
<body>
<main>
  <h1>Sprite và thứ tự chồng hình</h1>
  <button id="sortButton" type="button">Đổi Y-sort</button>
  <button id="debugButton" type="button">Bật/tắt debug</button>
  <canvas id="game" width="800" height="480" tabindex="0"
    aria-label="Cảnh thử thứ tự vẽ. Nhấn vào cảnh, dùng mũi tên hoặc WASD.">
    Trình duyệt cần hỗ trợ Canvas 2D.
  </canvas>
  <p>Nhấn vào cảnh rồi dùng mũi tên hoặc WASD. Đưa nhân vật vàng đến
    trước và sau chân cây, thùng. Bụi lá bên phải thuộc lớp tiền cảnh.</p>
</main>
<script>
"use strict";
const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");
if (!ctx) throw new Error("Không tạo được Canvas 2D.");
const keys = new Set();
const allowed = new Set([
  "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown",
  "KeyA", "KeyD", "KeyW", "KeyS"
]);
let ySort = true;
let debug = true;

function makeSprite(width, height, paint) {
  const image = document.createElement("canvas");
  image.width = width;
  image.height = height;
  const g = image.getContext("2d");
  if (!g) throw new Error("Không tạo được ảnh sprite.");
  paint(g);
  return image;
}

const heroImage = makeSprite(28, 44, g => {
  g.fillStyle = "#553f28";
  g.fillRect(5, 34, 7, 10);
  g.fillRect(16, 34, 7, 10);
  g.fillStyle = "#ffd54f";
  g.fillRect(3, 15, 22, 22);
  g.fillStyle = "#f4c49a";
  g.fillRect(7, 2, 14, 15);
  g.fillStyle = "#292b36";
  g.fillRect(9, 7, 3, 3);
  g.fillRect(17, 7, 3, 3);
});
const crateImage = makeSprite(64, 50, g => {
  g.fillStyle = "#a86c38";
  g.fillRect(0, 10, 64, 40);
  g.fillStyle = "#d49b5a";
  g.fillRect(0, 0, 64, 14);
  g.strokeStyle = "#573d2b";
  g.lineWidth = 4;
  g.strokeRect(2, 12, 60, 36);
  g.beginPath();
  g.moveTo(4, 16); g.lineTo(60, 44);
  g.moveTo(60, 16); g.lineTo(4, 44);
  g.stroke();
});
const treeImage = makeSprite(104, 142, g => {
  g.fillStyle = "#795237";
  g.fillRect(42, 76, 20, 66);
  g.fillStyle = "#296842";
  g.beginPath();
  g.ellipse(52, 53, 51, 52, 0, 0, Math.PI * 2);
  g.fill();
  g.fillStyle = "#438957";
  g.beginPath();
  g.ellipse(39, 36, 31, 28, 0, 0, Math.PI * 2);
  g.fill();
});
const bushImage = makeSprite(140, 88, g => {
  g.fillStyle = "#225a40";
  for (const [x, y, r] of [[28, 55, 27], [64, 38, 36], [108, 54, 31]]) {
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.fill();
  }
});
const shadowImage = makeSprite(52, 14, g => {
  g.fillStyle = "#12281c";
  g.beginPath();
  g.ellipse(26, 7, 25, 6, 0, 0, Math.PI * 2);
  g.fill();
});

// x, y là điểm chân. ID của thực thể nằm trong khoảng 1..999.
const hero = { id: 40, x: 120, y: 330, layer: 20,
  order: 0, image: heroImage, visible: true };
const entities = [
  { id: 10, x: 245, y: 265, layer: 20,
    order: 0, image: crateImage, visible: true },
  { id: 20, x: 410, y: 300, layer: 20,
    order: 0, image: treeImage, visible: true },
  { id: 30, x: 550, y: 335, layer: 20,
    order: 0, image: crateImage, visible: true },
  hero,
  { id: 50, x: 660, y: 420, layer: 30,
    order: 0, image: bushImage, visible: true }
];

canvas.addEventListener("pointerdown", () => canvas.focus());
canvas.addEventListener("keydown", event => {
  if (!allowed.has(event.code)) return;
  event.preventDefault();
  keys.add(event.code);
});
canvas.addEventListener("keyup", event => {
  if (!allowed.has(event.code)) return;
  event.preventDefault();
  keys.delete(event.code);
});
canvas.addEventListener("blur", () => keys.clear());
document.getElementById("sortButton").addEventListener("click", () => {
  ySort = !ySort;
  canvas.focus();
});
document.getElementById("debugButton").addEventListener("click", () => {
  debug = !debug;
  canvas.focus();
});

function update(dt) {
  let dx = Number(keys.has("ArrowRight") || keys.has("KeyD"))
         - Number(keys.has("ArrowLeft") || keys.has("KeyA"));
  let dy = Number(keys.has("ArrowDown") || keys.has("KeyS"))
         - Number(keys.has("ArrowUp") || keys.has("KeyW"));
  const length = Math.hypot(dx, dy);
  if (length > 0) { dx /= length; dy /= length; }
  const speed = 170;
  hero.x = Math.max(24, Math.min(776, hero.x + dx * speed * dt));
  hero.y = Math.max(120, Math.min(454, hero.y + dy * speed * dt));
}

function compareCommands(a, b) {
  return (a.layer - b.layer)
      || (a.sortY - b.sortY)
      || (a.order - b.order)
      || (a.id - b.id);
}

function buildCommands() {
  const commands = [];
  for (const entity of entities) {
    if (!entity.visible) continue;
    commands.push({
      kind: "shadow", id: 1000 + entity.id,
      layer: 10, sortY: entity.y, order: 0,
      x: entity.x, y: entity.y - 3,
      anchorX: 0.5, anchorY: 0.5,
      image: shadowImage, alpha: 0.28
    });
    commands.push({
      kind: "sprite", id: entity.id,
      layer: entity.layer, sortY: ySort ? entity.y : 0,
      order: entity.order, x: entity.x, y: entity.y,
      anchorX: 0.5, anchorY: 1,
      image: entity.image, alpha: 1
    });
  }
  return commands.sort(compareCommands);
}

function drawCommand(command) {
  const image = command.image;
  const left = command.x - command.anchorX * image.width;
  const top = command.y - command.anchorY * image.height;
  ctx.save();
  ctx.globalAlpha = command.alpha;
  ctx.globalCompositeOperation = "source-over";
  ctx.drawImage(image, left, top);
  ctx.restore();
}

function drawGround() {
  ctx.fillStyle = "#cadc9a";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = "#b6ca89";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let x = 0; x <= 800; x += 40) {
    ctx.moveTo(x, 64); ctx.lineTo(x, 480);
  }
  for (let y = 80; y <= 480; y += 40) {
    ctx.moveTo(0, y); ctx.lineTo(800, y);
  }
  ctx.stroke();
}

function drawDebug(commands) {
  ctx.save();
  ctx.font = "12px monospace";
  for (const command of commands) {
    if (command.kind !== "sprite") continue;
    const { x, y } = command;
    ctx.strokeStyle = "#b51250";
    ctx.beginPath();
    ctx.moveTo(x - 5, y); ctx.lineTo(x + 5, y);
    ctx.moveTo(x, y - 5); ctx.lineTo(x, y + 5);
    ctx.stroke();
    const key = `[${command.layer},${command.sortY.toFixed(0)},` +
                `${command.order},${command.id}]`;
    ctx.fillStyle = "#14222e";
    ctx.fillText(key, x - 48, y + 16);
  }
  ctx.restore();
}

function drawHUD() {
  ctx.save();
  ctx.fillStyle = "#17212c";
  ctx.fillRect(0, 0, 800, 64);
  ctx.fillStyle = "#ffffff";
  ctx.font = "17px system-ui, sans-serif";
  ctx.fillText(ySort ? "Y-sort BẬT: so theo chân" :
    "Y-sort TẮT: sprite cùng lớp so theo ID", 16, 25);
  ctx.font = "14px system-ui, sans-serif";
  ctx.fillText("Vàng: người chơi | Dấu +: chân | Bụi lá: lớp 30", 16, 49);
  ctx.restore();
}

function render() {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ctx.imageSmoothingEnabled = false;
  drawGround();
  const commands = buildCommands();
  for (const command of commands) drawCommand(command);
  if (debug) drawDebug(commands);
  drawHUD();
}

let previousTime = null;
function frame(time) {
  const dt = previousTime === null ? 0 :
    Math.min((time - previousTime) / 1000, 0.05);
  previousTime = time;
  update(dt);
  render();
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>
</body>
</html>
```

### 6.1. Phân tích thiết kế và giới hạn

Ba lựa chọn chính giúp kết quả có thể giải thích và kiểm tra:

1. **Tách thực thể khỏi lệnh vẽ:** một thực thể sinh bóng và thân ở hai lớp khác nhau; chỉ sắp xếp mảng lệnh mới nên không đổi thứ tự mô phỏng. Nếu sắp xếp thẳng `entities`, phần cập nhật phụ thuộc thứ tự có thể bị thay đổi ngoài ý muốn.
2. **Lấy chân làm độ sâu, dùng ID phá hòa:** ảnh cây cao không tự đứng trước mọi ảnh thấp; hai vật cùng hàng có kết quả lặp lại được. Dùng mép trên hoặc ID ngẫu nhiên sẽ làm thứ tự phụ thuộc tài nguyên hoặc thay đổi theo khung hình.
3. **Cô lập lượt thế giới, debug và HUD:** nhãn phục vụ chẩn đoán và giao diện cần đọc được dù bị cây che trong thế giới. `save()`/`restore()` quanh từng lệnh bảo vệ alpha và phép ghép của lệnh sau, thay vì yêu cầu mọi hàm nhớ thiết lập lại toàn bộ trạng thái.

**Trường hợp biên cần giữ rõ:** khi người chơi có `y = 300`, cùng `layer` và `order` với cây, ID cây 20 được vẽ trước ID người chơi 40; ngay phía trên mốc này, người chơi được vẽ trước cây. Nhãn debug làm tròn số không được dùng thay dữ liệu thực. Một cổng cần đồng thời che trước và sau nhân vật không nằm trong khả năng của một sprite nguyên khối; phần 7 chỉ ra cách đổi cấu trúc hình thay vì sửa comparator tùy tiện.

Đọc chi tiết từng trách nhiệm trong mã:

`makeSprite()` tạo một ảnh nguồn cho từng loại hình. Hai thùng dùng chung `crateImage`; mỗi thùng không tạo lại ảnh trong mỗi khung hình. Các phần trong suốt của canvas nguồn được giữ nguyên để phần cảnh phía sau có thể hiện qua.

`update()` chỉ đổi vị trí chân của người chơi. Vectơ đầu vào được chuẩn hóa để đi chéo không nhanh hơn đi ngang. Giới hạn `dt` tránh bước di chuyển quá lớn sau khi tab bị ngắt một lúc; đây là lựa chọn đơn giản cho minh họa, không phải mô phỏng thời gian cố định dùng trong một trò chơi vật lý hoàn chỉnh.

`buildCommands()` tạo hai lệnh cho mỗi thực thể nhìn thấy. Bóng có lớp 10, thân có lớp 20 hoặc 30. ID lệnh bóng bằng `1000 + entity.id`, không trùng với ID thân trong miền ID đã khai báo. Nếu mở rộng số lượng hoặc miền ID của thực thể, phải thay cách cấp ID để tiếp tục bảo đảm duy nhất.

Khi tắt Y-sort, `sortY` của **sprite** được đặt về 0, nên `order` và `id` quyết định thứ tự trong lớp. Bóng vẫn có `sortY` riêng, nhưng tất cả bóng đều nằm ở lớp 10 và không thay đổi quan hệ trước/sau của các thân. Nút này cố ý tạo một chế độ so sánh; không phải tính năng nên đưa nguyên xi vào trò chơi hoàn chỉnh.

`drawDebug()` là một lượt phủ riêng sau khi vẽ thế giới, nên dấu chân và nhãn không bị cây che. Chúng không mô tả một vật nằm trong thế giới. Nhãn làm tròn `sortY` khi hiển thị, nhưng comparator vẫn dùng giá trị số thực ban đầu. Khi hai nhãn trông như cùng số, cần xem giá trị đầy đủ nếu đang điều tra một trường hợp sát biên.

`drawHUD()` luôn chạy cuối, tương ứng một lượt giao diện riêng sau các lớp thế giới. Bản demo không tạo lệnh lớp 0 và 100 trong cùng mảng để giữ mã ngắn: nền và HUD có lượt vẽ cố định. Hợp đồng toàn cảnh vẫn là nền → bóng → thế giới → tiền cảnh → debug → HUD.

### 6.2. Các thao tác quan sát có kết quả dự đoán được

1. **Đi sau cây:** đưa chân người chơi đến gần `(410, 275)`. Trong lớp 20, người chơi có `sortY` nhỏ hơn `300`, nên được vẽ trước cây; thân cây có thể che phần ảnh người chơi đang giao nhau.
2. **Đi ra trước cây:** di chuyển xuống gần `(410, 320)`. Cây được vẽ trước; người chơi được vẽ sau và che phần thân cây giao nhau.
3. **Tắt Y-sort:** tại vị trí đứng sau cây, người chơi ID 40 vẫn vẽ sau cây ID 20 trong lớp 20. Cảm giác đi xuyên qua hoặc nổi trước cây xuất hiện dù vị trí không đổi.
4. **Thử bụi lá:** đưa nhân vật đến gần `(660, 400)`. Bụi lá lớp 30 vẫn ở trước sprite lớp 20; di chuyển qua mốc chân bụi lá không đảo quan hệ lớp.
5. **Chuyển trọng tâm:** giữ phím đi, rồi nhấn ra ngoài canvas. Khi canvas mất focus, tập phím được xóa để nhân vật không tiếp tục trượt vì bỏ lỡ sự kiện nhả phím.

Không cần thấy toàn bộ ảnh nhân vật biến mất mới kết luận đang bị che đúng. Chỉ các pixel giao nhau và có alpha phù hợp mới ảnh hưởng nhau. Hai đối tượng ở đúng thứ tự nhưng không giao vùng ảnh sẽ trông giống như khi đổi thứ tự.

## 7. Khi một khóa cho cả sprite không đủ

Y-sort theo chân là một mô hình hữu ích, không phải đáp án cho mọi cảnh. Hãy xem ba tình huống:

### 7.1. Một cổng có thanh ngang và trụ

Nhân vật cần đi dưới thanh ngang, nhưng có thể đứng trước trụ gần và sau trụ xa. Nếu cả cổng là một sprite duy nhất, ta chỉ chọn được vẽ cả cổng trước hoặc cả cổng sau nhân vật. Không có một con số độ sâu nào thể hiện đồng thời mọi quan hệ cần thiết.

Cách xử lý phù hợp có thể là tách cổng thành nền/trụ xa, trụ gần và thanh ngang, rồi gán điểm neo hoặc lớp theo từng phần. Tách hình theo nhu cầu che khuất, không chỉ theo cách họa sĩ xuất ảnh ban đầu. Trò chơi có kiến trúc phức tạp có thể cần mask hoặc một hệ dựng hình khác, nhưng không nên bắt đầu bằng một mạng điều kiện đặc biệt cho từng cặp vật.

### 7.2. Nhân vật cùng vũ khí và bóng

Bóng nên nằm dưới thân; vũ khí có thể nằm trước thân khi nhìn xuống và sau thân khi nhìn lên. Nếu tất cả bộ phận của mọi nhân vật đều dùng cùng `sortY` và `order` toàn cục, các bộ phận giữa hai nhân vật có thể bị xen kẽ ngoài ý muốn khi đứng cùng hàng.

Một thiết kế mở rộng là sắp xếp **nhóm nhân vật** theo độ sâu, rồi vẽ các bộ phận bên trong nhóm theo thứ tự cục bộ. Bóng vẫn có thể ở một lượt mặt đất riêng. Khi đó, hợp đồng khóa của nhóm và của phần tử con phải được ghi rõ. Nguyên mẫu chính dùng một sprite thân cho mỗi thực thể, nên chưa cần cấu trúc nhóm này.

### 7.3. Cầu và vật thể nhiều tầng

Người đứng trên cầu có thể có hình chiếu `y` giống người đi dưới cầu nhưng phải được che theo cấu trúc khác. Cần mô hình hóa tầng, vùng đi lại và phần hình ảnh của cầu. Đổi `y` giả để ép thứ tự có thể khiến vị trí hiển thị, va chạm và đường đi không còn cùng ý nghĩa.

Dấu hiệu quan trọng là **quan hệ mong muốn không thể mô tả bằng một thứ tự toàn phần trên những sprite nguyên khối hiện có**. Khi gặp dấu hiệu đó, xem lại cách tách hình hoặc mô hình không gian trước khi tăng số lớp một cách tùy tiện.

## Lỗi thường gặp và cách sửa

Khi một hình che sai hình khác, kiểm tra theo thứ tự:

1. Hai vùng ảnh có thật sự giao nhau không? Vùng trong suốt có làm ta hiểu nhầm biên ảnh không?
2. Hai sprite có nằm cùng renderer, lượt vẽ hoặc nhóm sắp xếp không?
3. Lớp của từng lệnh là gì? Có một lớp tiền cảnh cố định đang thắng mọi khóa độ sâu không?
4. `sortY` biểu diễn chân, tâm ảnh hay góc trên ảnh? Nó có bị ảnh hưởng bởi nhảy hoặc rung không?
5. Có hai khóa hoàn toàn bằng nhau hoặc ID trùng không?
6. Danh sách đã sắp xếp có chính là danh sách được dùng để vẽ không?
7. Alpha, phép biến đổi, clipping hoặc chế độ ghép có bị rò từ lệnh trước không?
8. Một sprite nguyên khối có đang bị yêu cầu vừa ở trước vừa ở sau sprite khác không?

| Hiện tượng | Nguyên nhân thường gặp | Hướng sửa có chủ đích |
|---|---|---|
| Cây cao luôn ở sau nhân vật thấp | Dùng mép trên làm khóa | Dùng điểm chân hoặc điểm tiếp đất được khai báo |
| Nhân vật nhảy thì đổi ra sau thùng | Dùng tọa độ hình đã trừ độ cao | Tách `groundY` và độ nâng hình ảnh |
| Tăng `order` vẫn không vượt cây | `layer` hoặc `sortY` được xét trước | Kiểm tra hợp đồng khóa; đổi đúng thành phần |
| Vật nhấp nháy khi đứng cùng hàng | Khóa hòa thiếu tiêu chí cuối hoặc dữ liệu dao động | Ghi lại khóa đầy đủ; bảo đảm ID ổn định; sửa nguồn dao động |
| Toàn cảnh bị mờ sau một hiệu ứng | `globalAlpha` chưa được khôi phục | Cô lập trạng thái vẽ, kiểm tra cặp save/restore |
| Thay atlas làm đổi thứ tự | Bộ gom lệnh ưu tiên texture hơn quan hệ chồng hình | Giữ thứ tự hợp lệ khi gom lệnh |
| Va chạm đúng nhưng ảnh đứng lệch đất | Điểm neo hoặc khoảng đệm ảnh sai | Hiện điểm chân, hộp ảnh và đối chiếu metadata |
| Tắt debug thì lỗi tưởng như biến mất | Nhãn debug che vùng đang cần quan sát | Kiểm tra cả hai chế độ, không dùng nhãn làm chứng cứ duy nhất |

Không sửa bằng cách thêm số ngẫu nhiên rất nhỏ vào `sortY`. Cách đó chỉ giấu một quan hệ chưa được mô tả rõ và có thể tạo kết quả khác giữa các khung hình.

### Chi phí và giới hạn tối ưu trong nguyên mẫu

Sắp xếp tổng quát `n` lệnh thường có chi phí cỡ `O(n log n)`; vẽ còn tốn công xử lý pixel và ghép ảnh. Với một cảnh nhỏ, ưu tiên quy tắc đúng và dễ kiểm tra. Khi cảnh lớn hơn, đo thời gian cập nhật, xây danh sách, sắp xếp và vẽ riêng trước khi thay đổi kiến trúc.

Có thể phân vùng không gian để loại các sprite chắc chắn ngoài khung nhìn. Khi làm vậy, kiểm tra **hộp ảnh sau điểm neo và kích thước vẽ**, không chỉ điểm chân: chân cây nằm ngoài màn hình nhưng tán cây vẫn có thể còn trong vùng nhìn. Với sprite có hiệu ứng mở rộng biên, cần tính cả vùng mở rộng đó.

Những đối tượng tĩnh có thể giữ lại dữ liệu chuẩn bị sẵn, nhưng một sprite động đi qua trước/sau chúng vẫn cần được đưa vào quan hệ độ sâu chung. Không vẽ toàn bộ nền có chứa sẵn cây rồi mong nhân vật có thể đi phía sau thân cây nếu ảnh nền đó đã gộp mất cấu trúc cần thiết.

## Bài thực hành

Thực hiện mỗi bài từ bản nguyên mẫu gốc hoặc dữ liệu riêng của đề, không bắt buộc tích lũy thay đổi của bài trước. Nộp phần tính toán hoặc đoạn mã thay đổi kèm kết quả quan sát được yêu cầu; giữ nguyên quy ước khóa nhỏ vẽ trước.

### Bài 1: Tính góc vẽ và thứ tự

Cho bốn lệnh sprite, dùng khóa `(layer, sortY, order, id)` và vẽ khóa nhỏ trước:

| Tên | `layer` | `sortY` | `order` | `id` |
|---|---:|---:|---:|---:|
| Thùng | 20 | 240 | 0 | 10 |
| Người chơi | 20 | 260 | 0 | 40 |
| Cây | 20 | 260 | 0 | 20 |
| Lá tiền cảnh | 30 | 100 | 0 | 50 |

Người chơi có ảnh đích rộng `36`, cao `52`, điểm chân `(180, 260)` và điểm neo `(0.5, 1)`.

Yêu cầu:

1. Tính góc trên trái để vẽ người chơi.
2. Liệt kê thứ tự bốn lệnh.
3. Khi người chơi chuyển sang `sortY = 259.5`, thứ tự thay đổi ra sao?
4. Nếu giữ `sortY = 259.5` nhưng tăng `order` của người chơi lên `999`, người chơi có được vẽ sau cây không? Giải thích bằng thứ tự các thành phần khóa.

### Bài 2: Thêm một sprite cao mà không phá quy tắc chân

Trong nguyên mẫu, tạo một ảnh cột cờ kích thước `32 × 190`, đặt chân tại `(335, 300)`, thuộc lớp 20 và có ID chưa dùng trong khoảng đã quy ước. Không thay comparator. Đầu ra là đoạn tạo ảnh, bản ghi thực thể và bảng hai phép thử tại `(335, 280)` và `(335, 320)` của người chơi, ghi rõ khóa và vật được vẽ sau.

Tiêu chí hoàn thành:

- Dấu chân cột cờ vẫn ở `(335, 300)` dù ảnh cao hơn các hình khác.
- Người chơi ở `y < 300` được vẽ trước cột cờ; ở `y > 300` được vẽ sau.
- Đổi chiều cao ảnh cột cờ không tự đổi điểm chân hoặc khóa độ sâu.
- Cột cờ không vô tình chuyển thành tiền cảnh cố định.

Ghi lại hai vị trí thử có vùng ảnh giao nhau. Chỉ so `y` mà đứng quá xa theo `x` sẽ không tạo ra khác biệt thị giác để quan sát.

### Bài 3: Thiết kế cú nhảy không làm đổi hàng

Mở rộng người chơi với `jumpHeight`, nhưng giữ nguyên vị trí chân thế giới. Không cần mô phỏng trọng lực hoàn chỉnh; có thể đặt thủ công các giá trị `0`, `16`, `32`, `16`, `0` để quan sát từng trạng thái.

Đặt người chơi ở `(410, 320)` gần cây. Đầu ra là mô tả hoặc đoạn sửa `buildCommands()` tách tọa độ thân khỏi `sortY`, cùng bảng năm hàng ghi `jumpHeight`, tọa độ vẽ thân, khóa độ sâu và tọa độ bóng. Chỉ nâng thân người chơi, không nâng cây hoặc bóng của chúng.

Yêu cầu thiết kế trước khi sửa mã:

- Trường nào dùng để vẽ thân?
- Trường nào dùng để sắp xếp thân?
- Bóng có di chuyển lên cùng thân không?
- Có trường hợp nào một cú nhảy thật sự phải vượt qua thùng về luật chơi? Nếu có, vì sao điều đó cần thêm quyết định ngoài renderer?

### Bài 4: Tìm giới hạn của một sprite duy nhất

Phác một cổng mà nhân vật phải đi dưới thanh ngang. Chỉ ra ít nhất hai quan hệ che khuất khác nhau giữa nhân vật và các phần cổng. Đề xuất cách tách hình cùng lớp hoặc điểm neo cho từng phần. Không giải bằng một chuỗi `if` so sánh riêng ID nhân vật với ID cổng.

Dữ kiện để thiết kế: chân trụ trái ở `(300, 300)`, trụ phải ở `(420, 300)`, thanh ngang chiếm vùng ảnh `x = 290..430`, `y = 210..240`. Người chơi được đi qua khoảng giữa hai trụ, từ `y = 275` đến `y = 330`, nhưng không được đi lên thanh ngang. Đầu ra là bản phác tách tài nguyên, bảng lớp/điểm neo và dự đoán thứ tự ở ba vị trí `(360, 275)`, `(360, 330)`, `(310, 320)`. Phân biệt quy tắc che khuất với vùng cấm đi của luật chơi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** góc vẽ người chơi là `(180 - 18, 260 - 52) = (162, 208)`. Thứ tự ban đầu là thùng → cây → người chơi → lá tiền cảnh. Cây và người chơi cùng `layer`, `sortY`, `order`, nên ID 20 được vẽ trước ID 40. Khi người chơi có `sortY = 259.5`, thứ tự là thùng → người chơi → cây → lá tiền cảnh. Tăng `order` lên 999 vẫn không vượt cây, vì `sortY` đã quyết định trước khi xét `order`.

**Bài 2:** cột cờ có điểm neo ở chân, ví dụ `(0.5, 1)`, nên tăng chiều cao ảnh chỉ đẩy mép trên lên. Tại `y = 300` của người chơi, cần xem tiêu chí `order` và ID để dự đoán kết quả hòa; không khẳng định hai hình sẽ tự động chọn một thứ tự theo chiều cao.

Một cách bổ sung vào mã gốc, sau khai báo mảng `entities` và trước khi bắt đầu vòng lặp:

```javascript
const flagImage = makeSprite(32, 190, g => {
  g.fillStyle = "#eeeeee";
  g.fillRect(14, 0, 4, 190);
  g.fillStyle = "#d83f5a";
  g.fillRect(18, 0, 14, 30);
});
entities.push({ id: 60, x: 335, y: 300, layer: 20,
  order: 0, image: flagImage, visible: true });
```

Cột có khóa `(20, 300, 0, 60)`. Người chơi tại `(335, 280)` có khóa `(20, 280, 0, 40)`, được vẽ trước nên cột che phần giao nhau; tại `(335, 320)` có khóa `(20, 320, 0, 40)`, được vẽ sau cột. Ảnh cột bắt đầu ở `(319, 110)`; đổi chiều cao ảnh không đổi giá trị `300` trong khóa.

**Bài 3:** thân vẽ ở `groundY - jumpHeight`, nhưng giữ `sortY = groundY`. Bóng gắn với mặt đất. Cần tách trường `sortY` khỏi tọa độ vẽ của thân trong dữ liệu lệnh; không chỉ giảm `entity.y`, vì mã gốc đang dùng cùng `y` cho cả hai vai trò. Nhảy vượt thùng liên quan đến độ cao vật thể, khả năng va chạm và luật di chuyển, không thể suy ra chỉ từ việc sprite được vẽ trên thùng.

Có thể dùng `entity.y` làm `groundY` và thêm `hero.jumpHeight = 0`. Chỉ thay trường `y` của lệnh `kind: "sprite"` bằng `entity.y - (entity === hero ? hero.jumpHeight : 0)`; giữ `sortY: ySort ? entity.y : 0`. Không sửa lệnh bóng. Khi Y-sort bật, dữ liệu mong đợi là:

| `jumpHeight` | Điểm neo thân | `sortY` thân | Tâm bóng trong mã gốc |
|---:|---|---:|---|
| 0 | `(410, 320)` | 320 | `(410, 317)` |
| 16 | `(410, 304)` | 320 | `(410, 317)` |
| 32 | `(410, 288)` | 320 | `(410, 317)` |
| 16 | `(410, 304)` | 320 | `(410, 317)` |
| 0 | `(410, 320)` | 320 | `(410, 317)` |

Tâm bóng lệch lên 3 pixel so với điểm chân theo quy ước trình bày của demo, không theo độ cao cú nhảy. Với ảnh thân cao 44, góc trên trái tương ứng là `(396, y_thân - 44)`. Thứ tự người chơi so với cây không đổi vì khóa vẫn là `(20, 320, 0, 40)`.

**Bài 4:** một phương án là có phần nền/trụ xa trước nhân vật và thanh ngang ở lượt phù hợp phía trước khi nhân vật đi dưới. Trụ gần cần quan hệ riêng nếu người chơi có thể đi quanh nó. Thiết kế đúng phụ thuộc đường đi thực tế; sơ đồ các vị trí người chơi được phép đứng phải nhất quán với cách tách hình. Chỉ nêu “tăng z của cổng” chưa giải quyết yêu cầu.

Với vùng đi lại đã cho, một phương án cụ thể là tách hai trụ thành hai sprite lớp 20, điểm chân lần lượt `(300, 300)` và `(420, 300)`, ID ổn định 61 và 62, `order = 0`; thanh ngang thành sprite lớp 30, điểm neo góc trên trái tại `(290, 210)`. Giả định không có đường đi lên trên thanh ngang nên quan hệ tiền cảnh cố định này hợp lệ. Tại `(360, 275)`, người chơi vẽ trước hai trụ và thanh ngang; tại `(360, 330)`, hai trụ vẽ trước người chơi, còn thanh ngang vẫn sau; tại `(310, 320)`, trụ trái vẽ trước người chơi nên người chơi che phần trụ giao nhau. Thanh ngang không nhất thiết giao vùng ảnh ở cả ba vị trí, dù thứ tự của nó vẫn cố định. Renderer không tự ngăn nhân vật đi vào trụ; vùng cấm đi phải được xử lý riêng trong cập nhật hoặc hệ va chạm. Nếu bổ sung đường đi phía trên cổng, phải xét lại lớp thanh ngang thay vì coi phương án này luôn đúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thực thể có thể sinh nhiều lệnh vẽ, nhưng việc ẩn sprite không được tự xóa va chạm?
2. Hai sprite có ảnh cùng chiều cao nhưng khoảng đệm trong suốt khác nhau. Vì sao lấy mép dưới ảnh làm chân có thể vẫn sai?
3. Với khóa `(layer, sortY, order, id)`, khi nào `order` được phép quyết định thứ tự? Vì sao không thể dùng nó để vượt một lớp khác?
4. Khi hai hình bán trong suốt chồng nhau, vì sao đổi thứ tự thường đổi màu, còn hai hình không giao nhau có thể không cho thấy khác biệt?
5. `save()` có lưu một bản sao các pixel đã vẽ không? Nếu thiếu `restore()` sau một phép `translate()`, lỗi có thể lan tới đâu?
6. Dấu hiệu nào cho biết cần tách sprite hoặc đổi mô hình không gian thay vì tiếp tục tăng chỉ số độ sâu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một thực thể có thể cần bóng, thân và vũ khí ở các lượt khác nhau. Ẩn là thuộc tính trình bày; va chạm thuộc trạng thái/luật chơi, nên việc loại lệnh vẽ không được âm thầm loại thực thể khỏi mô phỏng.
2. Mép ảnh bao gồm vùng đệm, không đảm bảo trùng điểm tiếp đất của hình. Cần metadata điểm chân hoặc điểm neo theo pixel đã hiệu chỉnh và quy đổi theo kích thước đích, nếu không các sprite có thể trông nổi hoặc lún dù cùng tọa độ logic.
3. Chỉ khi `layer` và `sortY` cùng bằng nhau mới xét `order`; chỉ khi cả ba bằng nhau mới xét `id`. Đây là so sánh từ trái sang phải, nên một thành phần phía sau không thể lật quyết định đã có từ thành phần phía trước.
4. Phép `source-over` ghép nguồn mới lên màu đã có, nên màu nền của lần ghép thứ hai phụ thuộc lần thứ nhất. Không có pixel giao nhau thì mỗi vùng chỉ chịu một trong hai lệnh; do đó quan sát giống nhau không chứng minh thứ tự hiện tại là đúng cho mọi vị trí.
5. Không; nó đẩy trạng thái vẽ như biến đổi, alpha và chế độ ghép lên ngăn xếp. Thiếu khôi phục khiến các sprite sau, debug hoặc HUD bị dịch theo; nó không làm thay đổi tọa độ thế giới thực của chúng, nhưng làm hình hiển thị sai.
6. Khi cùng một sprite cần vừa ở trước vừa ở sau nhân vật trong một bố trí hợp lệ, một khóa duy nhất không thể thỏa mãn cả hai. Cổng, cầu nhiều tầng hoặc bộ phận nhân vật cần thứ tự cục bộ là dấu hiệu phải xem lại cách nhóm/tách hình và quan hệ không gian.

</details>

## Checklist trước khi xuất bản

- [ ] Kiểm tra mọi sprite dùng điểm neo được khai báo, không suy điểm chân từ vùng đệm ảnh.
- [ ] Tính lại ít nhất một góc vẽ bằng kích thước đích và đối chiếu với dấu chân debug.
- [ ] Xác nhận mọi trường số trong khóa là hữu hạn và ID lệnh không trùng trong một khung hình.
- [ ] Thử người chơi phía trên, đúng hàng và phía dưới cây; dự đoán được thứ tự từ khóa đầy đủ.
- [ ] Thử giao vùng ảnh với bụi lá và xác nhận lớp 30 vẫn được vẽ sau lớp 20 khi đổi `y`.
- [ ] Kiểm tra việc sắp xếp chỉ đổi mảng lệnh, không đổi thứ tự thực thể hoặc trạng thái trò chơi.
- [ ] Đối chiếu cả bật và tắt debug; không dùng nhãn che lên hình làm bằng chứng duy nhất.
- [ ] Kiểm tra alpha, biến đổi và phép ghép không rò sang sprite tiếp theo, debug hoặc HUD.
- [ ] Thử mất focus khi đang giữ phím và xác nhận nhân vật không tiếp tục trượt.
- [ ] Nếu thêm cú nhảy, giữ bóng và `sortY` theo mặt đất trong mọi giá trị độ nâng đã thử.
- [ ] Với cổng hoặc cầu, ghi rõ vùng đi lại và tách hình nếu một sprite không thể biểu diễn các quan hệ che khuất.
- [ ] Nếu loại ảnh ngoài màn hình, kiểm tra hộp ảnh sau điểm neo, không chỉ kiểm tra điểm chân.

## Ghi nhớ

Sprite là phần thể hiện, còn đối tượng trò chơi có thể có nhiều phần thể hiện. Hãy chọn điểm neo có ý nghĩa, định nghĩa rõ lớp và khóa sắp xếp, rồi biến trạng thái trò chơi thành một danh sách lệnh vẽ có thể kiểm tra. Với cảnh nhìn từ trên xuống phẳng, sắp xếp theo chân thường cho kết quả dễ hiểu; với vật thể có nhiều phần che khuất hoặc nhiều tầng không gian, cần tách hình hay đổi mô hình thay vì ép mọi thứ vào một con số.

Một nguyên mẫu đạt yêu cầu không chỉ “nhìn có vẻ đúng” ở ảnh chụp đầu tiên. Người học phải dự đoán được thứ tự khi di chuyển qua vật, khi hai khóa hòa và khi đổi lớp, đồng thời giải thích được vì sao kết quả đó không làm thay đổi luật chơi.

## Tài liệu tham khảo

- [MDN — CanvasRenderingContext2D.drawImage()](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/drawImage): tra cứu vùng ảnh nguồn, hình chữ nhật đích và các loại nguồn ảnh hợp lệ, bao gồm canvas trong bộ nhớ dùng trong nguyên mẫu.
- [MDN — CanvasRenderingContext2D.globalCompositeOperation](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/globalCompositeOperation): đối chiếu chế độ `source-over` mặc định và lý do thứ tự ghép ảnh ảnh hưởng phần chồng hình.
- [MDN — CanvasRenderingContext2D.save()](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/save): xem các thành phần trạng thái được lưu lên ngăn xếp để cô lập alpha, phép biến đổi và phép ghép giữa các lệnh vẽ.
- [MDN — CanvasRenderingContext2D.imageSmoothingEnabled](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/imageSmoothingEnabled): tra cứu bật/tắt làm mượt khi đổi kích thước sprite pixel art; thuộc tính này không thay thế quy tắc thứ tự vẽ.
