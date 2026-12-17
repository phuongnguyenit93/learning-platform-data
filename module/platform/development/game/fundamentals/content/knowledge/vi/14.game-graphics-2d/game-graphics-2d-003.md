# Xây dựng bản đồ ô và hệ thống ghép cảnh

> **Trọng tâm bài học:** xây dựng bản đồ ô và ghép các thể hiện phòng thành một thế giới có tọa độ, đường đi và trạng thái kiểm chứng được. **Nguyên tắc cốt lõi:** tách dữ liệu hiển thị khỏi luật va chạm, đồng thời xác thực toàn bộ thể hiện trước khi cam kết để một lần ghép lỗi không làm hỏng thế giới đang chạy.

## Mục tiêu học tập

- Phân biệt ảnh ô, tập ô, bản đồ ô, lớp bản đồ và mẫu cảnh.
- Chuyển đổi đúng giữa tọa độ ô, tọa độ cục bộ, tọa độ thế giới và tọa độ hiển thị.
- Tách dữ liệu nhìn thấy khỏi dữ liệu va chạm và dữ liệu hành vi.
- Ghép nhiều mẫu phòng bằng một hợp đồng dữ liệu rõ ràng, phát hiện chồng ô trước khi chạy.
- Vẽ đúng thứ tự, chỉ duyệt phần lưới cần thiết và kiểm tra đường nối giữa hai phòng.
- Tạo một nguyên mẫu HTML không cần thư viện hoặc tài nguyên tải ngoài.

## 1. Bối cảnh và mô hình tư duy

Một màn chơi 2D không chỉ là một ảnh nền lớn. Nó còn phải trả lời được: nhân vật đang đứng ở ô nào, ô nào có thể đi qua, vật thể nào nằm trước nhân vật, cửa nào dẫn sang khu vực kế tiếp và dữ liệu nào cần giữ lại khi rời phòng. Bản đồ ô giúp mô tả những phần lặp lại; hệ thống ghép cảnh giúp kết hợp chúng với những đối tượng có hành vi riêng.

Trong phạm vi **Game Development Fundamentals**, bài này xây dựng nền tảng để tạo nguyên mẫu màn chơi có thể chạy, kiểm tra đường đi và thay đổi bố cục mà không phải viết lại luật chơi. Ví dụ xuyên suốt là hai phòng nhìn từ trên xuống, có tường, nước, cây và vật phẩm. Ta dùng lưới chữ nhật trực giao, không xoay hoặc co giãn từng phòng. Những công thức dưới đây không tự áp dụng nguyên trạng cho bản đồ đẳng cự, lục giác hay cảnh có biến đổi hình học tùy ý.

### 1.1. Bốn câu hỏi khác nhau

| Câu hỏi | Thành phần chịu trách nhiệm | Ví dụ |
|---|---|---|
| Hình nào được vẽ ở đây? | Lớp hình ảnh và danh mục ô | Nền đá, cỏ, mặt nước |
| Vật thể có thể đi qua không? | Dữ liệu va chạm | Nước cản đường; hoa vẽ trên nền không cản |
| Có điều gì xảy ra tại đây? | Đối tượng hoặc vùng kích hoạt | Nhặt chìa khóa, mở cửa |
| Phần này thuộc cảnh nào? | Thông tin sở hữu và vòng đời | Cây của phòng phía đông được gỡ khi phòng đó bị dỡ |

Một ô nước có thể vừa có hình, vừa có luật cản. Hai phần dữ liệu liên hệ với nhau nhưng không đồng nhất. Nếu đổi nước xanh thành nước tím, khả năng đi qua không nên thay đổi chỉ vì màu ảnh đã đổi.

### 1.2. Từ vựng cốt lõi

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| Tile, ô | Một phần tử được đặt vào một vị trí lưới; hình của nó có thể lấy từ atlas |
| Tileset, tập ô | Danh mục các loại ô, gồm hình và các thuộc tính liên quan |
| Atlas | Ảnh chứa nhiều hình con; một ô sử dụng một hình chữ nhật con trong ảnh |
| Tilemap, bản đồ ô | Ánh xạ từ tọa độ lưới sang mã ô, thường được chia thành nhiều lớp |
| Object layer, lớp đối tượng | Danh sách vị trí và thuộc tính của các đối tượng, không nhất thiết nằm đúng lưới |
| Scene template, mẫu cảnh | Tài nguyên mô tả một tổ hợp có thể tái sử dụng: ô, đối tượng, điểm nối, cấu hình |
| Scene instance, thể hiện cảnh | Một lần đặt mẫu cảnh vào thế giới, có ID và trạng thái riêng |
| Chunk, mảnh bản đồ | Một vùng dữ liệu được quản lý thành đơn vị; không mặc định là một phòng |

Tiled phân biệt lớp ô với lớp đối tượng; đối tượng có thể được đặt tự do thay vì bị giới hạn ở lưới. Đây là lý do hữu ích để không ép cửa, điểm xuất hiện và vùng kích hoạt thành những ô chỉ dùng để đánh dấu. [Tiled: giới thiệu các loại dữ liệu bản đồ](https://doc.mapeditor.org/en/stable/manual/introduction/).

**Quy tắc lựa chọn:** phần lặp lại, bám lưới và ít trạng thái riêng thường thích hợp làm ô. Phần có định danh, trạng thái, tương tác hoặc vòng đời riêng thường thích hợp làm đối tượng. Một cánh cửa có thể dùng hình ô để vẽ nhưng vẫn có một đối tượng điều khiển việc khóa, mở và lưu trạng thái.

## 2. Quy ước tọa độ: thống nhất trước khi vẽ

### 2.1. Bốn không gian cần tách biệt

Trong bài, trục `x` tăng sang phải, trục `y` tăng xuống dưới. Mỗi ô có kích thước `T = 32` pixel thế giới.

1. **Không gian ô:** cặp số nguyên `(cx, cy)`, chẳng hạn ô `(2, 3)`.
2. **Không gian cục bộ của phòng:** tọa độ pixel đo từ gốc phòng đó.
3. **Không gian thế giới:** tọa độ pixel sau khi đặt phòng vào màn chơi.
4. **Không gian màn hình:** tọa độ sau khi trừ vị trí camera và áp dụng mức phóng đại.

Với phòng chỉ tịnh tiến, đặt tại gốc thế giới `(ox, oy)`:

```text
worldX = ox + localX
worldY = oy + localY

screenX = (worldX - cameraX) × zoom
screenY = (worldY - cameraY) × zoom
```

Đừng trừ camera khi truy vấn va chạm. Camera thay đổi cách nhìn, không thay đổi vị trí thật của tường.

### 2.2. Ô là một vùng nửa kín

Với gốc lưới `(ox, oy)`, ô `(cx, cy)` bao phủ:

```text
[ox + cx × T, ox + (cx + 1) × T)
[oy + cy × T, oy + (cy + 1) × T)
```

Cạnh trái và trên thuộc ô; cạnh phải và dưới thuộc ô kế tiếp. Quy ước này tránh việc một điểm đúng trên biên bị tính vào hai ô.

```text
cx = floor((worldX - ox) / T)
cy = floor((worldY - oy) / T)

centerX = ox + (cx + 0.5) × T
centerY = oy + (cy + 0.5) × T
```

Ví dụ với gốc `(0, 0)` và `T = 32`:

| Điểm thế giới | Ô chứa điểm | Lý do |
|---|---|---|
| `(0, 0)` | `(0, 0)` | Góc trên trái ô đầu |
| `(31.99, 31.99)` | `(0, 0)` | Chưa vượt cạnh phải hoặc dưới |
| `(32, 0)` | `(1, 0)` | Điểm trên biên chuyển sang ô kế |
| `(-1, -33)` | `(-1, -2)` | Phải làm tròn xuống, không cắt phần thập phân |

`Math.trunc(-1 / 32)` cho `-0`, không phải ô `-1`. Lỗi này thường chỉ xuất hiện khi người chơi đi sang phía âm của thế giới.

### 2.3. Gốc ảnh không nhất thiết là gốc vật lý

Một cây cao 64 pixel có thể đứng trên một ô 32 pixel. Điểm đặt hợp lý của cây là chân thân cây, không phải góc trên trái tán lá. Nên lưu rõ:

- Vị trí đối tượng: điểm chân hoặc điểm neo được quy ước.
- Độ lệch vẽ: từ điểm neo đến góc ảnh.
- Hộp va chạm: vùng thân cây gần mặt đất.
- Khóa sắp xếp chiều sâu: thường là tọa độ chân cây.

Đổi hình cây cao hơn không nên làm thân cây dịch xuống hoặc làm vùng va chạm phình theo tán lá. Với công cụ biên tập, kiểm tra cả điểm neo của đối tượng lẫn độ lệch vẽ của tập ô; Tiled mô tả chúng như những thuộc tính riêng. [Tiled: chỉnh sửa tileset và độ lệch](https://doc.mapeditor.org/en/stable/manual/editing-tilesets/).

## 3. Thiết kế dữ liệu bản đồ và các lớp

### 3.1. Mã ô là danh tính, không phải màu sắc

Một thiết kế nhỏ có thể dùng:

```json
{
  "tileSize": 32,
  "catalog": {
    "1": { "name": "stone", "atlasIndex": 0, "solid": false },
    "2": { "name": "wall",  "atlasIndex": 1, "solid": true },
    "3": { "name": "water", "atlasIndex": 2, "solid": true },
    "4": { "name": "grass", "atlasIndex": 3, "solid": false }
  }
}
```

Nếu atlas đổi thứ tự hình, chỉ sửa `atlasIndex`, không đổi các ô trong mọi bản đồ. Trong dự án lớn hơn, khóa ngữ nghĩa như `terrain.stone` có thể được chuyển thành số nguyên lúc đóng gói để vừa ổn định khi biên tập vừa gọn khi chạy.

Cần quy ước riêng cho **ô trống**. Trống nghĩa là lớp đó không đóng góp gì ở vị trí này, không mặc định là tường hay nền đi được. Một bản đồ có thể có lớp nền đặc, lớp trang trí thưa và một lớp va chạm độc lập. Chính sách cho tọa độ ngoài bản đồ cũng phải viết rõ: nguyên mẫu trong bài coi ngoài vùng đã ghép là bị chặn.

### 3.2. Lớp hiển thị và lớp chức năng

Một cách chia phù hợp với game nhìn từ trên xuống:

| Lớp | Chứa gì? | Có nhất thiết được vẽ? | Có tự quyết định va chạm? |
|---|---|---:|---:|
| Ground | Đất, đá, cỏ | Có | Không bắt buộc |
| Ground detail | Hoa nhỏ, vệt đường | Có | Thường không |
| Collision | Vùng cản, vùng nước sâu | Có thể chỉ hiện ở chế độ gỡ lỗi | Có |
| Objects | Cây, cửa, rương, điểm xuất hiện | Tùy đối tượng | Tùy thành phần |
| Foreground | Mái nhà, cành lá, lớp phủ | Có | Không mặc định |
| Triggers | Cổng chuyển phòng, vùng nhiệm vụ | Không trong bản phát hành | Không nhất thiết |

Không cần tạo tất cả lớp ngay từ đầu. Nguyên mẫu có thể suy tính cản từ thuộc tính ô vì luật còn đơn giản, nhưng nên để phần truy vấn `isSolid()` tách khỏi phần vẽ. Khi thêm ô nước nông đi được hoặc trạng thái cầu bật/tắt, chỉ thay cách truy vấn dữ liệu gameplay.

Godot cũng khuyến nghị dùng nhiều `TileMapLayer` khi cần các lớp có vai trò khác nhau. Tên lớp và API cụ thể tùy phiên bản engine; ý tưởng tách lớp dữ liệu mới là phần cần giữ khi chuyển công cụ. [Godot: sử dụng TileMaps](https://docs.godotengine.org/en/stable/tutorials/2d/using_tilemaps.html).

### 3.3. Bản đồ đặc và bản đồ thưa

Với bản đồ chữ nhật hữu hạn `W × H`, có thể lưu mảng một chiều:

```text
index = cy × W + cx
cx = index mod W
cy = floor(index / W)
```

Trước khi truy cập phải kiểm tra cả hai trục. Chỉ kiểm tra `0 ≤ index < W × H` là chưa đủ: với `W = 10`, tọa độ sai `(-1, 1)` cho `index = 9`, vô tình trỏ đến ô hợp lệ ở hàng trước.

Với bản đồ thưa, có thể dùng khóa `(cx, cy)` trong bảng băm. Ví dụ dùng chuỗi `"-3,7"` dễ đọc, phù hợp nguyên mẫu. Nó không phải khuyến nghị tối ưu bộ nhớ cho mọi trò chơi. Khi cần tải theo vùng, chia lưới thành chunk và đo chi phí thực tế trước khi thay cấu trúc lưu trữ.

### 3.4. Kiểm tra dữ liệu ở biên nhập

Trước khi đưa cảnh vào thế giới, nên phát hiện:

- Hàng có số cột không đều hoặc mã ô không tồn tại.
- Đơn vị bị lẫn giữa pixel và ô.
- ID đối tượng trùng trong cùng mẫu cảnh.
- Điểm xuất hiện nằm trong tường hoặc ngoài vùng có dữ liệu.
- Cửa nối không khớp vị trí, chiều rộng hoặc quy ước đặt điểm neo.
- Quyền ghi hai cảnh chồng lên cùng một ô của cùng lớp.

Lỗi định dạng cần bị chặn khi nhập hoặc ghép cảnh, không nên im lặng biến thành ô nền. Nếu thiếu dữ liệu mà tự thay bằng nền đi được, người chơi có thể đi ra ngoài màn chơi mà nhóm thiết kế không nhận ra.

## 4. Ghép cảnh bằng hợp đồng rõ ràng

### 4.1. Phân biệt mẫu và thể hiện

Một mẫu `SmallRoom` có thể được đặt ba lần. Hình tường giống nhau nhưng cây, rương hoặc công tắc trong ba phòng phải có trạng thái độc lập.

```text
Mẫu: SmallRoom
  Đối tượng cục bộ: chest

Thể hiện: west-room  → đối tượng thế giới: west-room/chest
Thể hiện: east-room  → đối tượng thế giới: east-room/chest
```

Không dùng ID cục bộ `chest` làm khóa lưu toàn thế giới. Nếu không có tiền tố thể hiện, mở rương phía tây có thể khiến rương phía đông cũng bị xem là đã mở.

Các dữ liệu bất biến như hình ảnh hoặc mô tả mẫu có thể được chia sẻ. Trạng thái thay đổi như `opened`, `health`, `collected` phải nằm ở thể hiện hoặc kho trạng thái được khóa bằng ID ổn định.

### 4.2. Một hợp đồng ghép tối thiểu

| Thành phần | Quy ước đề xuất |
|---|---|
| Gốc thể hiện | Tọa độ nguyên theo ô trong lưới thế giới |
| Đơn vị trong bản đồ ô | Chỉ số cột, hàng |
| Đơn vị đối tượng lúc chạy | Pixel thế giới |
| ID thể hiện | Duy nhất trong thế giới hiện tại |
| ID đối tượng | `instanceId/localObjectId` |
| Chồng ô cùng lớp | Báo lỗi, trừ khi có quy tắc phủ được khai báo rõ |
| Vùng chưa có dữ liệu | Bị chặn trong nguyên mẫu này |
| Quyền sở hữu | Mỗi ô và đối tượng ghi lại ID thể hiện đã tạo nó |
| Nạp thất bại | Không để lại nửa phòng trong thế giới |

Bước cuối đòi hỏi ghép theo hai giai đoạn: **chuẩn bị và xác thực**, rồi mới **cam kết**. Nếu ô cuối cùng bị trùng, không được để 79 ô đầu đã ghi vào thế giới. Đây là tính nguyên tử ở mức thao tác nhập cảnh của nguyên mẫu, không phải một hệ quản trị giao dịch tổng quát.

```mermaid
flowchart TD
    A["Mẫu phòng: ô và đối tượng cục bộ"] --> B["Thể hiện: ID và gốc theo ô"]
    B --> C["Đổi sang tọa độ thế giới"]
    C --> D["Kiểm tra ID, mã ô, vùng chồng"]
    D -->|Hợp lệ| E["Cam kết vào thế giới"]
    D -->|Có lỗi| F["Từ chối, giữ nguyên thế giới"]
    E --> G["Truy vấn va chạm"]
    E --> H["Sắp lớp và vẽ"]
    E --> I["Quản lý trạng thái và vòng đời"]
```

### 4.3. Nối hai phòng không đồng nghĩa nối hai ảnh

Giả sử phòng A rộng 10 ô và đặt tại `(0, 0)`, phòng B rộng 10 ô và đặt tại `(10, 0)`. Hai phòng kề nhau vì A chiếm cột `0..9`, B chiếm cột `10..19`.

Nếu cửa mở ở hàng `3` và `4`:

- Ô `(9, 3)` và `(9, 4)` của A phải đi được.
- Ô `(10, 3)` và `(10, 4)` của B phải đi được.
- Không có đối tượng cản đặt lên lối nối.
- Cả hai dùng cùng kích thước ô và cùng cách hiểu trục.

Ảnh hai cánh cửa trông khớp không chứng minh được đường đi thông. Cần kiểm tra dữ liệu cản và kích thước thân nhân vật. Một cửa rộng một ô 32 pixel có thể không cho nhân vật rộng 40 pixel đi qua.

Với cổng dịch chuyển, không nhất thiết đặt hai phòng cạnh nhau. Cổng nên tham chiếu `targetSceneId` và `targetSpawnId`, rồi chỉ chuyển trạng thái sau khi cảnh đích và điểm xuất hiện đã sẵn sàng. Đó là chuyển cảnh, khác với ghép hai vùng liên tục trong cùng hệ tọa độ.

### 4.4. Dỡ cảnh và trạng thái bền vững

Ngay cả khi chưa làm streaming, hãy quyết định:

1. Ai sở hữu ô, vật thể và bộ lắng nghe sự kiện của phòng?
2. Khi dỡ phòng, chúng có được gỡ cùng nhau không?
3. Rương đã mở có trở về đóng khi nạp lại không?
4. Camera và người chơi thuộc phòng hay thuộc tầng thế giới tồn tại lâu hơn?

Một trình tự dỡ có thể là: ngừng cập nhật thể hiện, lưu trạng thái cần giữ, ngắt đăng ký sự kiện, gỡ đối tượng, gỡ các ô thuộc thể hiện, rồi bỏ thể hiện khỏi danh sách đang hoạt động. Không xóa dữ liệu chỉ theo một hình chữ nhật nếu vùng đó có thể chứa nội dung do cảnh khác sở hữu.

Để lưu lâu dài, giữ ID và các thay đổi gameplay, không lưu nguyên mọi pixel được vẽ. Ví dụ `east-room/chest: opened` đủ để khôi phục một thay đổi; ảnh nền vẫn lấy từ tài nguyên gốc.

## 5. Từ dữ liệu đến hình ảnh

### 5.1. Lấy một ô từ atlas

Giả sử atlas đều nhau, mỗi hình rộng `tw`, cao `th`, có `C` cột. Với chỉ số hình `i` bắt đầu từ `0`, không có lề và khoảng cách:

```text
sourceX = (i mod C) × tw
sourceY = floor(i / C) × th
```

Nếu có lề ngoài `m` và khoảng cách giữa ô `s`:

```text
sourceX = m + (i mod C) × (tw + s)
sourceY = m + floor(i / C) × (th + s)
```

Đây là công thức cho atlas lưới đều. Không dùng nó cho atlas đóng gói các hình có kích thước khác nhau; trường hợp đó cần bảng hình chữ nhật con do công cụ đóng gói xuất ra.

Canvas cung cấp dạng `drawImage(image, sx, sy, sw, sh, dx, dy, dw, dh)` để cắt vùng nguồn rồi vẽ vào vùng đích. `canvas` khác cũng có thể làm ảnh nguồn, nên ví dụ dưới tự sinh atlas mà không cần tải ảnh. [MDN: drawImage()](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/drawImage).

### 5.2. Thứ tự lớp và sắp theo chân

Một trình tự vẽ đơn giản:

```text
Nền → chi tiết nền → đối tượng + nhân vật theo chân → lớp phủ cố định → giao diện
```

Với game nhìn từ trên xuống, cây có chân thấp hơn nhân vật thường được vẽ sau nhân vật để che phần người đứng phía sau cây. Dùng tọa độ chân để sắp, không dùng góc trên ảnh. Với hai phần tử có chân bằng nhau, dùng khóa phụ ổn định như ID để tránh thứ tự đổi qua lại.

Sắp theo chân không giải mọi trường hợp. Cầu có tầng trên và tầng dưới cần lớp chiều cao hoặc luật che khuất riêng. Một cây quá lớn đôi khi nên tách thân và tán thành hai phần vẽ. Cảnh nhiều tầng không thể suy ra đầy đủ chỉ từ `y`.

### 5.3. Chỉ duyệt các ô trong khung nhìn

Với camera `(cameraX, cameraY)`, khung nhìn thế giới rộng `viewW`, cao `viewH` và gốc lưới `(0, 0)`:

```text
minCX = floor(cameraX / T)
maxCX = ceil((cameraX + viewW) / T) - 1
minCY = floor(cameraY / T)
maxCY = ceil((cameraY + viewH) / T) - 1
```

Trừ `1` vì biên phải và dưới là cạnh loại trừ. Nếu camera nhìn đúng vùng `[0, 480)`, `T = 32`, ta cần cột `0..14`, không phải thêm cột `15`.

Công thức giả định hình ô nằm gọn trong ô của nó. Nếu hình nhô ra ngoài hoặc có độ lệch lớn, mở rộng vùng duyệt theo độ nhô, hoặc quản lý chúng như đối tượng có hộp bao riêng. Cắt theo ô nhưng quên tán cây nhô ra là nguyên nhân đồ họa bật/tắt ở cạnh màn hình.

Culling giảm số ô cần duyệt và vẽ; nó không tự giảm kích thước tài nguyên đã nạp. Atlas cũng không bảo đảm mọi engine chỉ dùng một lệnh vẽ, vì vật liệu, lớp, trạng thái phối màu và cách engine gom lệnh còn ảnh hưởng kết quả.

### 5.4. Hạn chế đường kẻ giữa các ô

Với đồ họa pixel, nên thử mức phóng đại nguyên, camera đã làm tròn trong không gian hiển thị và chế độ không làm mượt ảnh. Canvas có `imageSmoothingEnabled = false` để tắt làm mượt khi ảnh được co giãn. Thuộc tính này không tự xử lý mọi lỗi rò màu atlas hoặc sai tọa độ nguồn. [MDN: imageSmoothingEnabled](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/imageSmoothingEnabled).

Trong engine dùng texture filtering và mipmap, có thể cần padding hoặc extrude mép ảnh ở bước đóng gói. Đừng chữa tất cả đường nối bằng cách vẽ ô chồng lên nhau một pixel; cách đó có thể tạo độ đậm không đều ở vùng bán trong suốt và che lỗi dữ liệu tọa độ.

## 6. Ví dụ hoàn chỉnh: ghép hai phòng bằng Canvas

### 6.1. Cách sử dụng và điều cần quan sát

Lưu toàn bộ khối dưới thành `tilemap-demo.html`, mở trong trình duyệt có Canvas 2D. Không cần máy chủ, gói phụ thuộc hoặc kết nối mạng.

- Dùng **WASD** hoặc **phím mũi tên** để đi.
- Nhấn **C** để bật/tắt hình va chạm.
- Đi qua cửa ở giữa mép nối hai phòng; camera sẽ dịch ngang.
- Đi gần đồng xu để nhặt. Chúng có ID theo từng thể hiện phòng.
- Nhấn **Đặt lại** để tạo thế giới mới.
- Dòng trạng thái phải báo `10/10` kiểm tra dữ liệu khi khởi tạo thành công.

Kích thước thế giới là `20 × 8` ô, tương đương `640 × 256` pixel thế giới. Canvas nhìn một vùng `480 × 256`; phần bên phải xuất hiện khi camera theo nhân vật. Các cây có hình tán lớn hơn vùng thân cản để minh họa sự khác nhau giữa hình và vật lý.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bản đồ ô và ghép cảnh</title>
<style>
  body { margin: 24px; background: #18212b; color: #ecf2fa;
         font: 16px/1.5 system-ui, sans-serif; }
  main { max-width: 760px; margin: auto; }
  canvas { display: block; width: min(100%, 720px); height: auto;
           border: 2px solid #738699; image-rendering: pixelated; }
  button { padding: 8px 16px; font: inherit; cursor: pointer; }
  #status { min-height: 3em; }
</style>
<main>
  <h1>Hai phòng, một thế giới</h1>
  <p>WASD / mũi tên: đi. C: xem va chạm. Vàng: vật phẩm.</p>
  <canvas id="view" width="480" height="256"
          aria-label="Màn chơi hai phòng nối nhau"></canvas>
  <p id="status" role="status"></p>
  <button id="reset" type="button">Đặt lại</button>
</main>
<script>
"use strict";
const T = 32;
const VIEW_W = 480, VIEW_H = 256;
const WORLD_W = 20 * T;
const CATALOG = {
  1: { name: "stone", atlasIndex: 0, solid: false, color: "#acaa9e" },
  2: { name: "wall",  atlasIndex: 1, solid: true,  color: "#566e84" },
  3: { name: "water", atlasIndex: 2, solid: true,  color: "#277eae" },
  4: { name: "grass", atlasIndex: 3, solid: false, color: "#76a45b" }
};
const SYMBOL = { ".": 1, "#": 2, "~": 3, ",": 4 };
const ROOM_A = {
  rows: [
    "##########", "#........#", "#..##....#", "#.........",
    "#.........", "#....~...#", "#........#", "##########"
  ],
  objects: [
    { id: "tree", kind: "tree", cx: 4, cy: 5 },
    { id: "coin", kind: "coin", cx: 7, cy: 2 }
  ],
  spawn: { cx: 2, cy: 3 }
};
const ROOM_B = {
  rows: [
    "##########", "#,,,,,,,,#", "#,,~~,,,,#", ".,,,,,,,,#",
    ".,,,,,,,,#", "#,,,,,,,,#", "#,,,,,,,,#", "##########"
  ],
  objects: [
    { id: "tree", kind: "tree", cx: 5, cy: 4 },
    { id: "coin", kind: "coin", cx: 7, cy: 5 }
  ]
};
const key = (cx, cy) => `${cx},${cy}`;
const cellOf = (x, y) => ({ cx: Math.floor(x / T), cy: Math.floor(y / T) });
const centerOf = (cx, cy) => ({ x: (cx + 0.5) * T, y: (cy + 0.5) * T });
const sourceRect = id => {
  const i = CATALOG[id].atlasIndex;
  return { x: (i % 4) * T, y: Math.floor(i / 4) * T, w: T, h: T };
};
function demand(ok, message) { if (!ok) throw new Error(message); }
function emptyWorld() {
  return { cells: new Map(), objects: [], instances: new Set(), spawns: [] };
}
function compose(world, template, instance) {
  const { id, cx: ox, cy: oy } = instance;
  demand(typeof id === "string" && id.length > 0 && !id.includes("/"), "ID cảnh sai");
  demand(!world.instances.has(id), "Trùng ID cảnh");
  demand(Number.isInteger(ox) && Number.isInteger(oy), "Gốc phải theo ô nguyên");
  const rows = template.rows, width = rows[0]?.length;
  demand(width > 0 && rows.every(r => r.length === width), "Hàng không đều");
  const stagedCells = [], stagedObjects = [], localIds = new Set();
  const inside = p => Number.isInteger(p.cx) && Number.isInteger(p.cy) &&
    p.cx >= 0 && p.cx < width && p.cy >= 0 && p.cy < rows.length;
  for (let y = 0; y < rows.length; y++) {
    for (let x = 0; x < width; x++) {
      const tileId = SYMBOL[rows[y][x]], k = key(ox + x, oy + y);
      demand(CATALOG[tileId], "Ký hiệu ô không hợp lệ");
      demand(!world.cells.has(k), `Chồng ô tại ${k}`);
      stagedCells.push([k, { tileId, owner: id }]);
    }
  }
  for (const spec of template.objects) {
    demand(typeof spec.id === "string" && spec.id.length > 0 &&
      !spec.id.includes("/") && !localIds.has(spec.id), "ID đối tượng sai hoặc trùng");
    demand(["tree", "coin"].includes(spec.kind) && inside(spec), "Đối tượng sai");
    demand(!CATALOG[SYMBOL[rows[spec.cy][spec.cx]]].solid, "Đối tượng nằm trên ô cản");
    localIds.add(spec.id);
    stagedObjects.push({ id: `${id}/${spec.id}`, owner: id, kind: spec.kind,
      ...centerOf(ox + spec.cx, oy + spec.cy), collected: false });
  }
  let spawn = null;
  if (template.spawn) {
    const p = template.spawn;
    demand(inside(p) && !CATALOG[SYMBOL[rows[p.cy][p.cx]]].solid, "Điểm xuất hiện sai");
    demand(!template.objects.some(o => o.kind === "tree" &&
      o.cx === p.cx && o.cy === p.cy), "Điểm xuất hiện trùng thân cây");
    spawn = { owner: id, ...centerOf(ox + p.cx, oy + p.cy) };
  }
  // Chỉ ghi sau khi tất cả dữ liệu của thể hiện đã qua kiểm tra.
  for (const [k, cell] of stagedCells) world.cells.set(k, cell);
  world.objects.push(...stagedObjects);
  if (spawn) world.spawns.push(spawn);
  world.instances.add(id);
}
function buildWorld() {
  const world = emptyWorld();
  compose(world, ROOM_A, { id: "west", cx: 0, cy: 0 });
  compose(world, ROOM_B, { id: "east", cx: 10, cy: 0 });
  return world;
}
function tileSolid(world, cx, cy) {
  const cell = world.cells.get(key(cx, cy));
  return !cell || CATALOG[cell.tileId].solid;
}
function trunk(o) { return { x: o.x - 5, y: o.y - 8, w: 10, h: 12 }; }
function overlap(a, b) {
  return a.x < b.x + b.w && a.x + a.w > b.x &&
         a.y < b.y + b.h && a.y + a.h > b.y;
}
function bodyAt(x, y) { return { x: x - 9, y: y - 9, w: 18, h: 18 }; }
function blocked(world, body) {
  const min = cellOf(body.x, body.y);
  const maxCX = Math.ceil((body.x + body.w) / T) - 1;
  const maxCY = Math.ceil((body.y + body.h) / T) - 1;
  for (let cy = min.cy; cy <= maxCY; cy++) {
    for (let cx = min.cx; cx <= maxCX; cx++) {
      if (tileSolid(world, cx, cy)) return true;
    }
  }
  return world.objects.some(o => o.kind === "tree" && overlap(body, trunk(o)));
}
function runTests() {
  const tests = [
    ["tọa độ dương", () => cellOf(31.99, 31.99).cx === 0 && cellOf(32, 0).cx === 1],
    ["tọa độ âm", () => cellOf(-1, -33).cx === -1 && cellOf(-1, -33).cy === -2],
    ["tâm ô", () => centerOf(2, 3).x === 80 && centerOf(2, 3).y === 112],
    ["atlas", () => sourceRect(3).x === 64 && sourceRect(3).w === 32],
    ["kích thước ghép", () => {
      const w = buildWorld(); return w.cells.size === 160 && w.objects.length === 4;
    }],
    ["lối nối", () => {
      const w = buildWorld(); return !tileSolid(w, 9, 3) && !tileSolid(w, 10, 3) &&
        !blocked(w, bodyAt(10 * T, 3.5 * T));
    }],
    ["ngoài thế giới", () => tileSolid(buildWorld(), -1, 0)],
    ["tọa độ thể hiện", () => {
      const tree = buildWorld().objects.find(o => o.id === "east/tree");
      return tree.x === 496 && tree.y === 144;
    }],
    ["chồng ô không ghi dở", () => {
      const w = buildWorld(); let rejected = false;
      // 5 cột đầu nằm ngoài vùng cũ; cột thứ 6 đụng thế giới.
      try { compose(w, ROOM_A, { id: "overlap", cx: -5, cy: 0 }); }
      catch { rejected = true; }
      return rejected && w.cells.size === 160 && w.objects.length === 4 &&
        w.instances.size === 2 && !w.cells.has(key(-5, 0));
    }],
    ["trùng ID thể hiện", () => {
      const w = buildWorld(); let rejected = false;
      try { compose(w, ROOM_A, { id: "west", cx: 30, cy: 0 }); }
      catch { rejected = true; }
      return rejected && w.cells.size === 160 && w.instances.size === 2;
    }]
  ];
  for (const [name, test] of tests) demand(test(), `Kiểm tra thất bại: ${name}`);
  return tests.length;
}
const testCount = runTests();
const canvas = document.getElementById("view");
const ctx = canvas.getContext("2d");
const status = document.getElementById("status");
const atlas = document.createElement("canvas");
atlas.width = 4 * T; atlas.height = T;
const art = atlas.getContext("2d");
for (const id of [1, 2, 3, 4]) {
  const r = sourceRect(id);
  art.fillStyle = CATALOG[id].color;
  art.fillRect(r.x, r.y, r.w, r.h);
  art.strokeStyle = "#00000022";
  art.strokeRect(r.x + 0.5, 0.5, T - 1, T - 1);
  if (id === 2) {
    art.fillStyle = "#8194a5";
    art.fillRect(r.x + 3, 4, 26, 3);
  }
  if (id === 3) {
    art.fillStyle = "#69b7cf";
    art.fillRect(r.x + 4, 10, 13, 2); art.fillRect(r.x + 13, 22, 14, 2);
  }
  if (id === 4) {
    art.fillStyle = "#4c7b43";
    art.fillRect(r.x + 8, 8, 2, 5); art.fillRect(r.x + 23, 23, 2, 4);
  }
}
ctx.imageSmoothingEnabled = false;
let world, player, debug = false;
const keys = new Set();
const controls = new Set(["w", "a", "s", "d", "arrowup", "arrowleft",
  "arrowdown", "arrowright", "c"]);
function reset() {
  world = buildWorld();
  player = { id: "player", kind: "player", x: world.spawns[0].x, y: world.spawns[0].y };
  demand(!blocked(world, bodyAt(player.x, player.y)), "Thân người chơi bị kẹt khi tạo");
  keys.clear();
}
document.getElementById("reset").addEventListener("click", reset);
window.addEventListener("keydown", event => {
  const k = event.key.toLowerCase();
  if (controls.has(k)) { event.preventDefault(); keys.add(k); }
  if (k === "c" && !event.repeat) debug = !debug;
});
window.addEventListener("keyup", event => keys.delete(event.key.toLowerCase()));
window.addEventListener("blur", () => keys.clear());
function update(dt) {
  let dx = Number(keys.has("d") || keys.has("arrowright")) -
           Number(keys.has("a") || keys.has("arrowleft"));
  let dy = Number(keys.has("s") || keys.has("arrowdown")) -
           Number(keys.has("w") || keys.has("arrowup"));
  const len = Math.hypot(dx, dy);
  if (len) {
    dx = dx / len * 120 * dt; dy = dy / len * 120 * dt;
    const steps = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy)) / 4));
    for (let i = 0; i < steps; i++) {
      if (!blocked(world, bodyAt(player.x + dx / steps, player.y))) player.x += dx / steps;
      if (!blocked(world, bodyAt(player.x, player.y + dy / steps))) player.y += dy / steps;
    }
  }
  for (const o of world.objects) {
    if (o.kind === "coin" && !o.collected && Math.hypot(o.x - player.x, o.y - player.y) < 18) {
      o.collected = true;
    }
  }
}
function drawEntity(o) {
  if (o.kind === "tree") {
    ctx.fillStyle = "#68452c"; ctx.fillRect(o.x - 5, o.y - 12, 10, 16);
    ctx.fillStyle = "#24563b"; ctx.fillRect(o.x - 18, o.y - 43, 36, 31);
    ctx.fillStyle = "#388254"; ctx.fillRect(o.x - 13, o.y - 39, 26, 20);
  } else if (o.kind === "coin") {
    ctx.fillStyle = "#ffd756";
    ctx.beginPath(); ctx.arc(o.x, o.y - 5, 6, 0, Math.PI * 2); ctx.fill();
  } else {
    ctx.fillStyle = "#f2f6ff"; ctx.fillRect(o.x - 8, o.y - 19, 16, 28);
    ctx.fillStyle = "#b45a79"; ctx.fillRect(o.x - 6, o.y - 17, 12, 9);
  }
}
function draw() {
  const cameraX = Math.round(Math.max(0, Math.min(WORLD_W - VIEW_W, player.x - VIEW_W / 2)));
  ctx.fillStyle = "#101820"; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
  ctx.save(); ctx.translate(-cameraX, 0);
  const minCX = Math.floor(cameraX / T);
  const maxCX = Math.ceil((cameraX + VIEW_W) / T) - 1;
  for (let cy = 0; cy < VIEW_H / T; cy++) {
    for (let cx = minCX; cx <= maxCX; cx++) {
      const cell = world.cells.get(key(cx, cy));
      if (!cell) continue;
      const r = sourceRect(cell.tileId);
      ctx.drawImage(atlas, r.x, r.y, r.w, r.h, cx * T, cy * T, T, T);
      if (debug && CATALOG[cell.tileId].solid) {
        ctx.strokeStyle = "#ff6677"; ctx.strokeRect(cx * T + 1, cy * T + 1, T - 2, T - 2);
      }
    }
  }
  const foot = o => o.y + (o.kind === "player" ? 9 : 0);
  const entities = [...world.objects.filter(o => !o.collected), player];
  entities.sort((a, b) => foot(a) - foot(b) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  for (const o of entities) drawEntity(o);
  if (debug) {
    ctx.strokeStyle = "#ff3060";
    for (const o of world.objects.filter(o => o.kind === "tree")) {
      const r = trunk(o); ctx.strokeRect(r.x, r.y, r.w, r.h);
    }
    const r = bodyAt(player.x, player.y); ctx.strokeRect(r.x, r.y, r.w, r.h);
    ctx.strokeStyle = "#ffe9a8";
    ctx.beginPath(); ctx.moveTo(10 * T, 0); ctx.lineTo(10 * T, VIEW_H); ctx.stroke();
  }
  ctx.restore();
  const p = cellOf(player.x, player.y);
  const coins = world.objects.filter(o => o.kind === "coin");
  status.textContent = `Kiểm tra: ${testCount}/10. Ô: (${p.cx}, ${p.cy}). ` +
    `Vật phẩm: ${coins.filter(o => o.collected).length}/${coins.length}. ` +
    `Va chạm: ${debug ? "bật" : "tắt"}.`;
}
reset();
let previous = null;
function frame(now) {
  const dt = previous === null ? 0 : Math.min((now - previous) / 1000, 0.05);
  previous = now;
  update(dt); draw(); requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>
</html>
```

### 6.2. Đọc nguyên mẫu theo dòng dữ liệu

**Bước 1: biên tập cục bộ.** `ROOM_A` và `ROOM_B` chưa biết vị trí thế giới. Mỗi chuỗi là một hàng, mỗi ký tự ánh xạ sang một mã ô. Cây và đồng xu có ID cục bộ độc lập với vị trí.

**Bước 2: tạo thể hiện.** `compose()` nhận gốc theo ô. Cây tại `(5, 4)` trong phòng phía đông trở thành điểm neo `(496, 144)` pixel thế giới vì `(10 + 5 + 0.5) × 32 = 496` và `(0 + 4 + 0.5) × 32 = 144`.

**Bước 3: xác thực trước khi ghi.** `stagedCells` và `stagedObjects` chưa nằm trong thế giới. Chỉ sau khi toàn bộ thể hiện hợp lệ mới thêm chúng vào `Map`, mảng đối tượng và tập ID. Kiểm tra chồng ô cố ý đặt phòng tại cột `-5`: vài ô đầu hợp lệ nhưng các ô sau đụng bản đồ cũ. Nếu cơ chế ghi dở bị lỗi, kiểm tra sẽ thấy các ô âm bị sót lại.

**Bước 4: truy vấn gameplay.** `tileSolid()` quyết định luật của ô; `blocked()` xét thân nhân vật với các ô liên quan và thân cây. Hàm vẽ không tham gia quyết định cản đường. Đồng xu thay trạng thái `collected`, không xóa hay đổi ô nền.

**Bước 5: vẽ.** Nền lấy từ atlas theo mã ô. Vật thể và người chơi sắp theo điểm chân. Camera chỉ thay phép biến đổi vẽ và phạm vi cột cần duyệt, không sửa tọa độ thế giới của bất kỳ đối tượng nào.

### 6.3. Những lựa chọn được đơn giản hóa có chủ đích

- Bản đồ chỉ có một lớp ô có hình; thuộc tính `solid` trong danh mục đóng vai trò lớp cản ngầm. Bài đã mô tả cách tách lớp khi luật phát triển.
- Mỗi ô trong hai phòng đều có dữ liệu, không hỗ trợ ký hiệu ô trống hoặc lớp phủ trong bộ phân tích này.
- Điểm đối tượng được biên tập theo ô rồi đổi sang pixel; hệ thống lớp đối tượng nói chung không bị buộc phải theo lưới.
- `WORLD_W` và chiều cao được biết trước cho ví dụ hai phòng. Bản đồ nhiều phòng nên tính hộp bao từ dữ liệu thay vì giữ hằng số này.
- Tất cả đối tượng được xét khi vẽ vì chỉ có bốn đối tượng. Chỉ lưới nền được culling. Bản đồ lớn cần truy vấn hộp bao hoặc chỉ mục không gian cho đối tượng.
- Bước di chuyển nhỏ tối đa 4 pixel, tách trục và giới hạn `dt` phù hợp các hộp tĩnh trong ví dụ. Đây không phải bộ giải vật lý tổng quát, không xử lý dốc, vật thể động đẩy nhau hoặc mọi trường hợp xuyên vật ở tốc độ cao.
- Atlas được sinh trong bộ nhớ; không có bước tải ảnh bất đồng bộ. Khi dùng ảnh thật, phải đợi ảnh sẵn sàng trước khi vẽ hoặc báo lỗi tải tài nguyên.
- Nút đặt lại tạo thế giới mới và làm mất trạng thái nhặt vật phẩm. Ví dụ không có lưu game, streaming hoặc mạng nhiều người.
- Phần điều khiển dùng bàn phím, chưa có nút cảm ứng hay thiết kế trợ năng cho một trò chơi hoàn chỉnh.

Điểm quan trọng không phải là biến đoạn mã này thành engine riêng, mà là thấy ranh giới giữa **dữ liệu cảnh**, **phép ghép**, **truy vấn luật** và **hiển thị**.

### 6.4. Vì sao chọn thiết kế này và nghiệm thu thế nào?

Ba quyết định có thể kiểm chứng trực tiếp trong sản phẩm:

1. **Dùng dữ liệu phòng cục bộ, chỉ tịnh tiến khi ghép:** cùng một mẫu có thể đặt ở gốc khác mà không sửa từng hàng hoặc vị trí đối tượng. Cây phía đông tại `(496, 144)` là bằng chứng phép đổi tọa độ đã cộng gốc phòng theo đúng đơn vị.
2. **Chuẩn bị trước, cam kết sau:** phát hiện mã ô sai, ID trùng hoặc vùng chồng trước khi sửa thế giới, nên lỗi nhập cảnh không để lại ô hay đối tượng mồ côi. Trường hợp biên đặt phòng tại `(-5, 0)` đặc biệt quan trọng: lỗi chỉ xuất hiện sau một số ô hợp lệ, không phải ngay ô đầu.
3. **Tách hình, thân cản và điểm sắp chiều sâu:** tán cây có thể che nhân vật nhưng chỉ thân cây chặn đường; việc đổi hình atlas không đổi luật. Camera chỉ dịch lúc vẽ nên phép kiểm tra đường đi vẫn dùng cùng dữ liệu dù khung nhìn đã cuộn.

Đầu ra đạt yêu cầu khi thế giới có **160 ô, hai thể hiện, bốn đối tượng**, nhân vật xuất hiện tại `(80, 112)`, đi được qua mép `x = 320` ở vùng cửa nhưng không đi xuyên nước hoặc thân cây. Nhặt vật phẩm ở phòng tây không tự nhặt vật phẩm phía đông; nút đặt lại đưa số vật phẩm đã nhặt về `0/2`. Khi cố tình ghép chồng, thao tác phải báo lỗi và giữ nguyên số ô, số đối tượng, điểm xuất hiện cùng tập ID; không bắt lỗi rồi tiếp tục chạy với một nửa dữ liệu.

`10/10` kiểm tra nhúng xác minh các bất biến dữ liệu đã liệt kê, không thay cho việc quan sát chất lượng hình ảnh. Cần mở bản HTML trên trình duyệt đích để kiểm tra tán cây che đúng, camera không để lộ nền rỗng và thao tác bàn phím thực sự hoạt động; kiểm tra JavaScript không khẳng định đã kiểm thử trực quan hay tích hợp engine.

## 7. Quy trình thực hành với công cụ biên tập hoặc engine

### 7.1. Làm một phòng nhỏ trước khi mở rộng

Một quy trình hiệu quả:

1. Chọn kích thước ô và quy ước đơn vị.
2. Tạo bảng ô gồm ít loại rõ ràng: nền đi được, tường, một loại chướng ngại.
3. Dựng một phòng đủ nhỏ để kiểm tra toàn bộ bằng mắt.
4. Thêm lớp hoặc thuộc tính cản, rồi bật hiển thị va chạm.
5. Đặt điểm xuất hiện, một đối tượng có tương tác và một lối ra.
6. Tạo thể hiện thứ hai của cùng mẫu; kiểm tra trạng thái giữa chúng độc lập.
7. Nối hai phòng, cho nhân vật đi thử qua đường nối bằng nhiều hướng tiếp cận.
8. Chỉ sau đó mới thêm trang trí, biến thể ô và bản đồ lớn.

Nếu bắt đầu bằng một thế giới rộng nhưng chưa thống nhất đơn vị và điểm neo, mỗi đối tượng mới sẽ làm chi phí sửa lỗi tăng lên. Một phòng nhỏ nhưng đúng hợp đồng dữ liệu là nền tảng tốt hơn một bản đồ lớn chỉ trông đẹp trong trình biên tập.

### 7.2. Dùng công cụ tự nối ô đúng vai trò

Autotile hoặc terrain rules chọn biến thể hình dựa trên quan hệ ô lân cận. Chúng giúp tạo góc tường, mép nước, đường nối. Chúng không tự chứng minh:

- Điểm xuất hiện nối được đến mục tiêu.
- Cửa đủ rộng cho thân nhân vật.
- Tường trong ảnh khớp với vùng cản.
- Cảnh được ghép không trùng ID hoặc không làm sai nhiệm vụ.

Nên dùng các quy tắc này để giảm việc vẽ lặp, nhưng giữ phép kiểm tra gameplay độc lập. Khi một mẫu góc dùng cùng loại địa hình nhưng hình va chạm khác, phải xác định rõ va chạm đến từ ô logic hay từng biến thể hình.

### 7.3. Từ bản đồ tĩnh đến thay đổi lúc chạy

Một cánh cửa mở có thể cần cập nhật đồng thời:

1. Trạng thái cửa: `opened = true`.
2. Hình cửa hoặc hoạt ảnh.
3. Vùng cản.
4. Dữ liệu điều hướng nếu hệ thống tìm đường phụ thuộc nó.
5. Trạng thái cần lưu hoặc đồng bộ.

Không nên chỉ đổi hình rồi quên va chạm. Cũng không nên để mỗi hệ thống tự đoán trạng thái cửa từ hình hiện tại. Một trạng thái gameplay làm nguồn sự thật, các hệ thống khác cập nhật theo nó.

Trong nguyên mẫu nhiều người, các máy cần thống nhất phiên bản bản đồ và định danh thể hiện. Không gửi lại toàn bộ lớp nền mỗi khung hình chỉ để báo một rương đã mở. Dữ liệu tĩnh có thể dùng chung phiên bản; thay đổi trạng thái gửi bằng định danh ổn định và được xử lý theo mô hình thẩm quyền của trò chơi. Bài này chưa triển khai giao thức mạng.

### 7.4. Kiểm tra hiệu năng theo nguyên nhân

| Hiện tượng | Nên đo hoặc kiểm tra trước | Không nên kết luận vội |
|---|---|---|
| Camera dịch bị giật | Số ô duyệt, thời gian vẽ, cấp phát mỗi khung hình | “Do dùng bản đồ ô” |
| Bản đồ nạp chậm | Giải mã dữ liệu, tải ảnh, tạo va chạm, khởi tạo đối tượng | “Cần đa luồng ngay” |
| Bộ nhớ tăng sau khi đổi phòng | Tham chiếu còn giữ, sự kiện chưa gỡ, tài nguyên chưa được giải phóng | “Cần giảm độ phân giải ảnh trước” |
| Mép ô có đường màu lạ | Tọa độ atlas, padding, lọc ảnh, camera lẻ | “Phải tăng kích thước mọi ô” |
| CPU cao khi đổi một ô | Phạm vi cập nhật collider hoặc cache bị vô hiệu hóa | “Mỗi ô phải là một đối tượng độc lập” |

Cache một lớp nền vào ảnh có thể giảm công việc vẽ lặp, nhưng đổi lại bộ nhớ và chi phí vẽ lại khi lớp thay đổi. Chia chunk có thể giảm phạm vi cập nhật, nhưng chunk quá nhỏ tăng quản lý, quá lớn tăng công việc nạp và tái tạo. Chọn dựa trên kích thước bản đồ, tần suất sửa ô và kết quả đo trên nền tảng đích.

## 8. Mở rộng nguyên mẫu và ghi nhớ

### 8.1. Ba thay đổi có thể thử ngay

**Thay đổi A: thêm một loại ô đi được.** Thêm ký hiệu, danh mục và hình atlas cho nền cát. Xác nhận cát không chặn nhân vật và việc thay hình không làm đổi kích thước ô. Chú ý atlas đang có 4 cột; khi thêm hình thứ năm, phải tăng chiều cao atlas hoặc thay bố cục và công thức tương ứng. Chỉ thêm màu vào danh mục mà quên vùng chứa ảnh sẽ cho hình bị cắt.

**Thay đổi B: tạo thể hiện thứ ba.** Dựng phòng phù hợp và nối vào mép phải của phòng đông. Cập nhật hộp bao thế giới, camera, lối mở ở cả hai phía và kiểm tra số ô. Không dùng lại ID `east`; hãy đặt một ID mới. Cây ở các thể hiện không được chia sẻ trạng thái thay đổi chỉ vì có chung tên cục bộ.

**Thay đổi C: biến đồng xu thành rương.** Lưu trạng thái bằng ID đầy đủ, chẳng hạn `west/chest`. Dỡ rồi tạo lại phòng, áp trạng thái đã lưu vào đúng thể hiện. Thử hai rương cùng ID cục bộ ở hai phòng để chứng minh trạng thái không lan nhầm. Không cần lưu trạng thái camera hoặc toàn bộ atlas cho yêu cầu này.

### 8.2. Tóm tắt nguyên tắc

- Lưới là cách tổ chức dữ liệu, không phải chỉ là hình caro để vẽ nền.
- Thống nhất đơn vị, gốc tọa độ, điểm neo và quy ước biên trước khi ghép cảnh.
- Danh tính ô, vị trí hình trong atlas và luật va chạm là những thông tin khác nhau.
- Mẫu cảnh có thể dùng chung; ID, trạng thái và quyền sở hữu thuộc từng thể hiện.
- Ghép cảnh cần kiểm tra toàn bộ trước khi cam kết, đặc biệt ở mép nối và khi chồng vùng.
- Camera chỉ đổi cách nhìn. Thứ tự vẽ và va chạm đều phải sử dụng đúng không gian dữ liệu.
- Chỉ tối ưu sau khi có phép đo; giữ nguyên mẫu nhỏ, rõ và kiểm tra được trước khi mở rộng.

Khi cấu trúc này rõ ràng, bạn có thể thay hình ảnh, sắp xếp lại phòng, thêm tương tác và thử nghiệm nhịp chơi mà không phải sửa mọi hệ thống cùng lúc. Đó là giá trị chính của một hệ thống bản đồ ô và ghép cảnh có nền tảng tốt.

## Lỗi thường gặp và cách sửa

Chẩn đoán bằng dữ liệu thay vì chỉ nhìn ảnh. Mỗi phép sửa dưới đây cần được kiểm tra lại tại chính vị trí từng gây lỗi.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể và phép kiểm chứng |
|---|---|---|
| Nhân vật bị chặn bởi nền trống | Mã trống bị hiểu là tường hoặc lớp cản còn sót; hình và khả năng đi lại không khớp | In tọa độ, mã ô, lớp và chủ sở hữu; tách quy ước ô trống khỏi chính sách ngoài bản đồ, sửa đúng lớp cản rồi kiểm tra lại `blocked()` tại ô đó |
| Đi xuyên tường sau khi camera dịch | Dùng tọa độ màn hình để xét va chạm, khiến ô được truy vấn thay đổi dù nhân vật không đổi vị trí thế giới | Chuyển truy vấn sang pixel thế giới trước khi đổi sang ô; giữ nhân vật đứng yên, đổi camera và xác nhận kết quả `blocked()` không đổi |
| Cây phòng thứ hai nằm chồng phòng đầu | Bỏ quên gốc thể hiện hoặc cộng số ô như pixel, làm sai vị trí cả hình lẫn tương tác | Dùng `worldX = (originCX + localCX + 0.5) * T` cho điểm giữa ô; kiểm tra cây phía đông phải ở `(496, 144)` |
| Cửa trông mở nhưng không đi qua được | Một phía còn ô cản, thân cây chắn cửa hoặc thân nhân vật rộng hơn khe; hình mở chưa bảo đảm hành lang vật lý | Bật debug, bỏ vật cản không chủ đích và mở đủ cả hai phía; thử thân `18 × 18` qua `x = 320` tại `y = 112`, không chỉ thử tâm điểm |
| Nhân vật lúc trước lúc sau cây không ổn định | Sắp theo góc ảnh hoặc thiếu khóa phụ làm thay đổi thứ tự che khuất | Chuẩn hóa điểm chân, sắp theo chân rồi ID; vẽ điểm neo gỡ lỗi và đi từ trên xuống dưới cây để kiểm tra |
| Ô ở tọa độ âm bị tính sai | Cắt phần thập phân về 0 thay vì làm tròn xuống, dẫn tới truy vấn nhầm phía gốc | Thay `Math.trunc` bằng `Math.floor`; với ô 32 pixel, `(-1, -33)` phải thuộc `(-1, -2)` |
| Ghép thất bại nhưng vẫn còn nửa phòng | Ghi dữ liệu vào thế giới ngay trong vòng xác thực, để lại các ô trước điểm lỗi | Gom ô và đối tượng vào vùng chuẩn bị, chỉ cam kết sau mọi kiểm tra; thử phòng tại `(-5, 0)` và so cả dữ liệu, không chỉ số lượng |
| Nhặt vật phòng tây làm mất vật phòng đông | Lưu theo ID cục bộ `coin`, khiến hai thể hiện dùng chung trạng thái | Dùng khóa `west/coin`, `east/coin`; nhặt một vật rồi dỡ/nạp lại phòng, xác nhận vật còn lại vẫn chưa nhặt |
| Đổi phòng xong còn vật cản vô hình | Chỉ gỡ hình nhưng giữ collider, sự kiện hoặc đối tượng của cảnh cũ | Gỡ mọi thành phần theo `owner`, ngắt đăng ký sự kiện nếu có; liệt kê thành phần còn thuộc ID vừa dỡ và yêu cầu danh sách rỗng |

Một kiểm tra hữu ích là đổi hoàn toàn bảng màu của atlas nhưng giữ nguyên bản đồ và trạng thái. Nếu khả năng đi lại thay đổi, dữ liệu hình ảnh và luật chơi đang bị buộc vào nhau theo cách không mong muốn.

## Bài thực hành

Bốn bài dưới độc lập về dữ liệu và tăng dần độ khó; không cộng dồn trạng thái giữa các bài. Các bài dùng mã có thể tái sử dụng hàm thuần và `compose()` của ví dụ hoàn chỉnh, nhưng phải tạo thế giới mới thay vì sửa biến `world` đang phục vụ giao diện.

### Bài 1 — Tính ô khi gốc lưới không ở không điểm

**Đầu vào:** lưới trực giao vô hạn có `T = 32`, gốc thế giới `(-64, 96)`. Hai điểm thế giới là `P = (-65, 128)` và `Q = (0, 159.9)`; quy ước vùng ô nửa kín như mục 2.

**Đầu ra:** với mỗi điểm, ghi chỉ số ô tương đối với gốc lưới và tâm ô bằng pixel thế giới. Giải thích vì sao điểm P ở phía trái gốc không được làm tròn về ô 0. Bài này không yêu cầu kiểm tra một phòng hữu hạn có chứa các ô đó hay không.

### Bài 2 — Ghép lỗi không làm rò dữ liệu

**Đầu vào:** mẫu nhỏ `rows = ["###", "#.#", "###"]`, không có đối tượng, điểm xuất hiện cục bộ `(1, 1)`. Thế giới ban đầu chỉ có thể hiện `west` của mẫu này tại `(0, 0)`.

**Đầu ra:** viết kiểm tra cho lần ghép thể hiện `bad` tại `(-2, 0)` phải bị từ chối, giữ nguyên mọi ô, đối tượng, điểm xuất hiện và ID; không để sót các ô cột âm đã được chuẩn bị trước khi gặp chồng. Sau đó, trên thế giới không bị hỏng ấy, ghép `east` tại `(3, 0)` phải thành công. Ghi số ô, số đối tượng, số điểm xuất hiện, số thể hiện sau lần thành công và tọa độ điểm xuất hiện phía đông.

### Bài 3 — Culling không làm mất tán cây

**Đầu vào:** `T = 32`, gốc lưới `(0, 0)`, camera `(-10, 33)`, khung nhìn thế giới `96 × 64`. Các hình nền nằm gọn trong ô. Một cây có điểm neo `(96, 80)` và hộp hình tán `{ x: 78, y: 37, w: 36, h: 31 }`; không dùng hộp thân cản để quyết định cây có xuất hiện trên ảnh hay không.

**Đầu ra:** tính khoảng cột/hàng nền và số ô tối đa cần duyệt trước khi lọc ô không tồn tại. Kết luận có cần vẽ cây không, chỉ rõ vùng giao giữa tán cây và khung nhìn. Đề xuất phép culling đối tượng không phụ thuộc việc ô chứa điểm neo có nằm trong khoảng cột nền hay không.

### Bài 4 — Dỡ và nạp lại cảnh mà không lẫn trạng thái

**Đầu vào:** mẫu có ba hàng `"..."`, đối tượng `{ id: "coin", kind: "coin", cx: 1, cy: 1 }`, không có điểm xuất hiện. Ghép `west` tại `(0, 0)` và `east` tại `(3, 0)` vào thế giới mới. Đánh dấu chỉ `west/coin` đã nhặt.

**Đầu ra:** thiết kế kho trạng thái ngoài vòng đời phòng và viết thao tác dỡ theo `owner`, rồi nạp lại `west` với cùng ID và gốc. Sau chu trình, phải có 18 ô, hai đối tượng, hai thể hiện; `west/coin.collected` là `true`, `east/coin.collected` là `false`. Thực hiện chu trình lần thứ hai để chứng minh không nhân đôi dữ liệu. Nêu cách xử lý khi kho chưa có khóa của một đồng xu. Giới hạn bài ở dữ liệu hiện có; không cần viết lưu đĩa, tải tài nguyên hay bộ quản lý sự kiện chưa xuất hiện trong nguyên mẫu.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Tính `cx = floor((x + 64) / 32)`, `cy = floor((y - 96) / 32)`. P thuộc ô `(-1, 1)` với tâm `(-80, 144)`; Q thuộc ô `(2, 1)` với tâm `(16, 144)`. P có hoành độ cục bộ `-1`, nằm trong khoảng `[-32, 0)` nên ô phải là `-1`; làm tròn về 0 sẽ chuyển sai nó sang khoảng `[0, 32)`. Tâm thế giới được tính lại từ gốc, không lấy chỉ số ô nhân kích thước rồi quên cộng gốc.

**Bài 2.** Đoạn kiểm tra sau dùng các hàm đã định nghĩa trong khối HTML; có thể đặt sau phần định nghĩa hàm trong cùng script. So ảnh chụp toàn bộ dữ liệu giúp phát hiện cả giá trị bị sửa mà số lượng vẫn giữ nguyên.

```js
const tinyRoom = {
  rows: ["###", "#.#", "###"],
  objects: [],
  spawn: { cx: 1, cy: 1 }
};
const trialWorld = emptyWorld();
compose(trialWorld, tinyRoom, { id: "west", cx: 0, cy: 0 });
const snapshot = w => JSON.stringify({
  cells: [...w.cells], objects: w.objects,
  spawns: w.spawns, instances: [...w.instances]
});
const before = snapshot(trialWorld);
let rejected = false;
try {
  compose(trialWorld, tinyRoom, { id: "bad", cx: -2, cy: 0 });
} catch (error) {
  rejected = error.message.startsWith("Chồng ô tại ");
}
demand(rejected && snapshot(trialWorld) === before, "Ghép lỗi làm đổi thế giới");
demand(!trialWorld.cells.has(key(-2, 0)), "Rò ô đã chuẩn bị");
compose(trialWorld, tinyRoom, { id: "east", cx: 3, cy: 0 });
demand(trialWorld.cells.size === 18 && trialWorld.objects.length === 0 &&
  trialWorld.spawns.length === 2 && trialWorld.instances.size === 2, "Sai số lượng");
const eastSpawn = trialWorld.spawns.find(p => p.owner === "east");
demand(eastSpawn.x === 144 && eastSpawn.y === 48, "Sai tọa độ điểm xuất hiện");
```

Kết quả là **18 ô, 0 đối tượng, 2 điểm xuất hiện, 2 thể hiện**; điểm xuất hiện đông ở `(144, 48)`. Lần ghép lỗi kiểm tra cột `-2`, `-1` trước khi chạm cột `0`; việc chưa cam kết khiến các ô hợp lệ tạm thời không rò vào thế giới.

**Bài 3.** Khung nhìn là `[-10, 86) × [33, 97)`. Cột từ `floor(-10/32) = -1` đến `ceil(86/32)-1 = 2`; hàng từ `1` đến `3`, nên tối đa `4 × 3 = 12` ô. Tán cây giao khung nhìn tại `[78, 86) × [37, 68)`, vì vậy vẫn phải vẽ dù điểm neo có `x = 96`, thuộc cột 3 nằm ngoài khoảng duyệt nền. Dùng kiểm tra AABB `overlap(treeBounds, viewBounds)` cho đối tượng; hình chỉ chạm đúng cạnh phải/dưới mà không có diện tích giao có thể bị loại theo cùng quy ước nửa kín. Không mở rộng collider để chữa lỗi culling hình.

**Bài 4.** Kho `savedCoins` tồn tại ngoài phòng. Dỡ phòng lưu thay đổi theo ID đầy đủ, xóa đúng quyền sở hữu; nạp lại dùng dữ liệu mẫu rồi áp trạng thái đã lưu. Không ghi `collected` lên mẫu dùng chung.

```js
const coinRoom = {
  rows: ["...", "...", "..."],
  objects: [{ id: "coin", kind: "coin", cx: 1, cy: 1 }]
};
const savedCoins = new Map();
const persistentWorld = emptyWorld();
function loadRoom(w, id, cx, cy) {
  compose(w, coinRoom, { id, cx, cy });
  for (const o of w.objects) {
    if (o.owner === id && o.kind === "coin") {
      o.collected = savedCoins.get(o.id) ?? false;
    }
  }
}
function unloadRoom(w, id) {
  for (const o of w.objects) {
    if (o.owner === id && o.kind === "coin") savedCoins.set(o.id, o.collected);
  }
  for (const [k, cell] of w.cells) {
    if (cell.owner === id) w.cells.delete(k);
  }
  w.objects = w.objects.filter(o => o.owner !== id);
  w.spawns = w.spawns.filter(p => p.owner !== id);
  w.instances.delete(id);
}
loadRoom(persistentWorld, "west", 0, 0);
loadRoom(persistentWorld, "east", 3, 0);
persistentWorld.objects.find(o => o.id === "west/coin").collected = true;
for (let cycle = 0; cycle < 2; cycle++) {
  unloadRoom(persistentWorld, "west");
  demand(persistentWorld.cells.size === 9 && persistentWorld.objects.length === 1 &&
    persistentWorld.instances.size === 1, "Chưa dỡ sạch phòng tây");
  loadRoom(persistentWorld, "west", 0, 0);
  const westCoin = persistentWorld.objects.find(o => o.id === "west/coin");
  const eastCoin = persistentWorld.objects.find(o => o.id === "east/coin");
  demand(persistentWorld.cells.size === 18 && persistentWorld.objects.length === 2 &&
    persistentWorld.instances.size === 2, "Dữ liệu bị nhân đôi");
  demand(westCoin.collected && !eastCoin.collected, "Trạng thái bị mất hoặc lan nhầm");
}
```

Khóa chưa lưu dùng `false`, phù hợp trạng thái ban đầu của mẫu này. ID ổn định là điều kiện để khôi phục: đổi `west` thành một ID khác biểu thị thể hiện khác, không tự nhận lịch sử của phòng cũ. Nếu thêm sự kiện hoặc collider riêng trong engine, phải gỡ chúng trong cùng vòng đời; chỉ xóa mảng đối tượng sẽ chưa đủ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên dùng vị trí hình trong atlas làm danh tính cố định của ô bản đồ?
2. Khi nào nên biểu diễn một thành phần bằng đối tượng thay vì ép nó thành một ô đánh dấu?
3. Một cánh cửa đã đổi sang hình mở nhưng người chơi vẫn bị chặn. Ngoài hình ảnh, những dữ liệu nào có thể chưa được cập nhật?
4. Vì sao xác thực xong mới cam kết đơn giản và an toàn hơn ghi từng ô rồi cố hoàn tác khi gặp lỗi?
5. Vì sao sắp theo tọa độ chân không đủ mô tả cả người đi trên cầu và người đi dưới cầu?
6. Culling lưới có tự giảm bộ nhớ ảnh đã nạp không? Dùng một atlas có bảo đảm chỉ còn một lệnh vẽ không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Vị trí ảnh là chi tiết đóng gói có thể thay đổi.** Nếu mã bản đồ chính là vị trí ảnh, sắp lại atlas có thể biến tường thành nước mà không đổi bố cục. Giữ `tileId` ổn định và đổi ánh xạ `atlasIndex` trong danh mục cô lập thay đổi tài nguyên.
2. **Dùng đối tượng khi cần vị trí tự do, định danh, tương tác, trạng thái hoặc vòng đời riêng.** Cửa, rương và điểm xuất hiện thường thuộc nhóm này; hình của chúng vẫn có thể lấy từ tileset. Quyết định dựa trên trách nhiệm dữ liệu, không chỉ hình dạng có vừa một ô hay không.
3. **Kiểm tra trạng thái gameplay nguồn, vùng cản và dữ liệu điều hướng nếu có.** Một lớp collision hoặc collider đối tượng vẫn đóng sẽ chặn người dù hình đã mở; hệ tìm đường cũng có thể tiếp tục tránh cửa nếu chưa nhận cập nhật. Thay đổi nên xuất phát từ một trạng thái cửa chung, không từ mỗi hệ tự đoán màu ảnh.
4. **Chuẩn bị riêng giữ thế giới cũ nguyên vẹn khi bất kỳ điều kiện nào thất bại.** Hoàn tác đòi hỏi nhớ chính xác mọi ô, đối tượng, ID và tác động phụ đã ghi; bỏ sót một phần tạo cảnh nhập dở. Nguyên mẫu chỉ cam kết sau khi đã xác thực toàn bộ dữ liệu của một thể hiện.
5. **Tọa độ chân chỉ cho thứ tự trên một mặt phẳng.** Hai nhân vật có cùng `y` vẫn có thể ở hai tầng khác nhau; cầu cần thông tin tầng, lớp chiều cao hoặc luật che khuất riêng. Đổi thứ tự `y` không tạo ra quan hệ trên/dưới về gameplay.
6. **Không cho cả hai khẳng định.** Culling bỏ công duyệt/vẽ ngoài khung nhìn nhưng tài nguyên đã nạp vẫn còn trong bộ nhớ nếu chưa được giải phóng. Atlas hỗ trợ gom tài nguyên, còn số lệnh vẽ phụ thuộc API, vật liệu, lớp và cơ chế batching; mã Canvas trong bài vẫn gọi `drawImage()` cho từng ô nhìn thấy.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ kích thước ô, gốc lưới, hướng trục và đơn vị; thử điểm âm cùng điểm đúng biên phải/dưới.
- [ ] Kiểm tra từng hàng có cùng số cột và mọi ký hiệu đều ánh xạ đến mã ô hợp lệ trước khi nhập.
- [ ] Phân biệt ô trống với ngoài vùng đã nạp; xác nhận chính sách chặn ngoài bản đồ của nguyên mẫu.
- [ ] Tạo hai thể hiện cùng mẫu với ID khác nhau; xác nhận ID đối tượng thế giới không trùng và trạng thái không chia sẻ nhầm.
- [ ] Cố tình ghép chồng sau một số ô hợp lệ; so toàn bộ ô, đối tượng, điểm xuất hiện và tập ID trước/sau lỗi.
- [ ] Thử thân nhân vật đi qua cả hai chiều của cửa nối; kiểm tra ô hai phía và vật cản đối tượng bằng chế độ debug.
- [ ] Đổi camera mà không di chuyển nhân vật; kết quả truy vấn va chạm tại vị trí thế giới phải giữ nguyên.
- [ ] Kiểm tra điểm chân và khóa phụ ID khi nhân vật đi trước/sau cây; không dùng góc tán lá làm thân cản.
- [ ] Kiểm tra culling ở camera âm và biên ô; đối tượng có hình nhô ra vẫn được vẽ khi hộp hình giao khung nhìn.
- [ ] Nhặt một vật, dỡ/nạp lại đúng thể hiện và kiểm tra không rò ô hoặc nhân đôi đối tượng; không áp lịch sử sang ID khác.
- [ ] Chạy đủ 10 kiểm tra nhúng; mở HTML trên trình duyệt đích để nghiệm thu bàn phím, camera, hình atlas và nút đặt lại riêng với kiểm tra dữ liệu.
- [ ] Khi mở rộng atlas, kiểm tra cả số cột, kích thước vùng chứa, tọa độ cắt và làm mượt; đo thời gian trước khi thêm cache hoặc chia chunk.

## Tài liệu tham khảo

- [Tiled Manual — Introduction](https://doc.mapeditor.org/en/stable/manual/introduction/): tra cứu vai trò tile layer, object layer và cách biểu diễn bản đồ trong công cụ biên tập.
- [Tiled Manual — Editing Tilesets](https://doc.mapeditor.org/en/stable/manual/editing-tilesets/): đối chiếu atlas lưới, margin/spacing, điểm căn đối tượng và drawing offset.
- [Godot Engine — Using TileMaps](https://docs.godotengine.org/en/stable/tutorials/2d/using_tilemaps.html): tra cứu cách dùng nhiều `TileMapLayer`, phân lớp hình và thuộc tính collision khi chuyển nguyên mẫu sang engine.
- [MDN — CanvasRenderingContext2D.drawImage()](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/drawImage): tra cú pháp chín tham số để lấy hình chữ nhật từ atlas và vẽ vào vùng đích.
- [MDN — CanvasRenderingContext2D.imageSmoothingEnabled](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/imageSmoothingEnabled): tra điều khiển làm mượt ảnh co giãn, phân biệt nó với việc sửa tọa độ cắt hoặc padding atlas.
