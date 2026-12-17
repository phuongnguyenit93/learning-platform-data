# Biểu diễn phòng, cửa và ô bị chặn trên lưới bằng dữ liệu độc lập với engine

> **Trọng tâm bài học:** Biểu diễn phòng, cửa và ô bị chặn bằng dữ liệu có hợp đồng tọa độ, quyền sở hữu và vòng đời độc lập với engine. **Nguyên tắc cốt lõi:** Ngữ nghĩa quyết định truy vấn đi lại, còn hình ảnh chỉ là một adapter; schema hợp lệ và biểu diễn ổn định không tự chứng minh màn hoàn thành được hoặc tạo thành chuẩn JCS.

## Mục tiêu học tập

1. Phân biệt bản thiết kế màn, chỉ mục suy ra, trạng thái cửa trong lượt chơi và tài nguyên hiển thị.
2. Chuyển tọa độ ô sang chỉ số hàng trước, kiểm tra biên và khôi phục tọa độ mà không bị lẫn hàng.
3. Mô tả phòng bằng hình chữ nhật nửa mở; quy định một ô thuộc phòng nào và một ô cửa nối hai phòng ra sao.
4. Viết kiểm tra phát hiện phòng chồng lấn, ID trùng, tham chiếu hỏng, đầu cửa bị chặn và kết nối tắt ngoài ý muốn.
5. Tạo biểu diễn ổn định theo hợp đồng riêng của schema, không nhầm nó với chuẩn canonical JSON tổng quát hay định danh mật mã.
6. Tạo trạng thái runtime bất biến, đổi cửa mà không sửa bản thiết kế, rồi kiểm tra một kết nối đi bộ đơn giản.
7. Thiết kế adapter đổi trục tọa độ và ánh xạ ngữ nghĩa sang đồ họa, đồng thời nêu đúng điều chưa được kiểm chứng trong engine.

Một màn chơi không nên chỉ tồn tại trong những node đang được nhìn thấy trong editor. Nếu thông tin “đây là sàn”, “hai phòng được nối qua cửa nào” và “ô này không thể đi vào” chỉ có trong scene, bộ sinh màn phải khởi chạy engine mới kiểm tra được kết quả của chính nó. Việc đổi tileset, dùng lại màn cho một nền tảng khác hoặc tái hiện một lỗi từ dữ liệu cũng trở nên khó hơn cần thiết.

Bài này xây dựng một mô hình nhỏ cho **nhà kính trong trò chơi**: hai phòng, một cửa một ô và một chậu cây chiếm ô. Tất cả quy tắc chuyên môn nằm trong dữ liệu và hàm thuần JavaScript. Engine chỉ nhận bản kế hoạch hiển thị và chuyển động đã được kiểm tra.

Đây là schema giảng dạy tự thiết kế, không phải định dạng chuẩn của Godot, Unity hay Tiled. Việc lựa chọn phòng hình chữ nhật và cửa chiếm một ô là một giới hạn có chủ đích, giúp kiểm chứng được hợp đồng trước khi mở rộng.

## 1. Bối cảnh và phạm vi

Cần biết object, array, vòng lặp, hàm, tập hợp và ngoại lệ. Phần tìm kiếm cuối ví dụ chỉ cần hiểu hàng đợi; đây chưa phải bài thuật toán sinh phòng hay tìm đường có chìa khóa.

**Phạm vi:** lưới chữ nhật hữu hạn, bước đi bốn hướng, nhân vật được xem như một điểm chiếm một ô, phòng hình chữ nhật, cửa hai chiều rộng một ô. Không có tọa độ âm trong bản thiết kế, cửa nhiều ô, phòng đa giác, cầu vượt, va chạm liên tục hoặc nhiều tầng chồng lên cùng tọa độ.

## 2. Bốn lớp không nên trộn lẫn

Hãy hình dung bạn muốn đổi nền đất từ màu nâu sang màu xám. Một thay đổi thuần hình ảnh không được làm mất thông tin phòng hoặc khiến cửa đang đóng bỗng trở thành sàn.

| Lớp | Ví dụ trong bài | Ai được thay đổi? | Có phụ thuộc engine không? |
| --- | --- | --- | --- |
| Bản thiết kế nguồn | Kích thước, phòng, cửa, ô chặn | Công cụ biên soạn hoặc bộ sinh, trước khi nghiệm thu | Không |
| Dữ liệu đã biên dịch | Bảng chủ sở hữu ô, cửa theo ID, chuỗi chuẩn hóa | Hàm biên dịch tạo một lần; không đưa mảng nội bộ ra ngoài | Không |
| Trạng thái lượt chơi | Tập ID cửa đang mở | Luật gameplay thông qua API đã kiểm tra | Không |
| Adapter trình bày và tích hợp | Mã tile, vị trí node, collider, navigation | Mã tích hợp theo phiên bản engine và bộ tài nguyên | Có |

“Biên dịch” ở đây chỉ là kiểm tra và tạo chỉ mục để truy vấn thuận tiện, không phải biên dịch JavaScript thành mã máy.

Bản nguồn chứa ít thông tin hơn bảng ô có thể suy ra. Ví dụ, một hình chữ nhật 3 × 3 xác định chín ô của phòng; không cần lưu thêm cả danh sách chín tọa độ và một mảng tile có quyền lực ngang nhau. Nếu lưu cả ba mà không xác định nguồn chân lý, sớm muộn một bản sẽ bị cập nhật thiếu.

Dữ liệu suy ra có thể được cache để chạy nhanh, nhưng cache phải bị bỏ khi bản nguồn đổi. Không được sửa cache rồi kỳ vọng dữ liệu lưu tự thay theo.

```mermaid
flowchart TD
    A["JSON hoặc object dữ liệu"] --> B["Kiểm tra kiểu và giới hạn"]
    B --> C["Kiểm tra hình học và tham chiếu"]
    B --> X["Từ chối, giữ màn hiện tại"]
    C --> D["Snapshot chuẩn hóa bất biến"]
    C --> X
    D --> E["Chỉ mục ô, phòng, cửa"]
    D --> F["Khởi tạo trạng thái lượt chơi"]
    F --> G["Truy vấn ngữ nghĩa và đi lại"]
    E --> G
    G --> H["Kế hoạch hiển thị độc lập engine"]
    H --> I["Adapter tài nguyên, tọa độ, vật lý"]
    I --> J["Đo và thử trong bản chạy thật"]
```

Một bản kiểm tra thất bại không nên bị “sửa tạm” bằng cách xóa cửa lỗi hoặc tự nối thêm phòng. Đó là thay đổi thiết kế. Bài này từ chối toàn bộ ứng viên và để công cụ biên soạn hoặc bộ sinh xử lý nguyên nhân.

## 3. Hợp đồng tọa độ: cột, hàng, biên và chỉ số

### 3.1. Chọn một quy ước trước khi viết bộ sinh

Ta dùng:

- `x`: cột, tăng sang phải.
- `y`: hàng, tăng xuống dưới.
- Gốc `(0,0)`: ô ở góc trên trái.
- `width = W`: số cột; `height = H`: số hàng.
- Ô hợp lệ thỏa `0 ≤ x < W` và `0 ≤ y < H`.
- Tọa độ ô là số nguyên. Không làm tròn `x = 2.8` thành một ô hợp lệ.

Với lưới 9 × 5, ô cuối là `(8,4)`, không phải `(9,5)`.

Một truy vấn gameplay có thể trả “không đi được” cho ô ngoài biên. Nhưng hàm chuyển tọa độ thành index phải từ chối ngoài biên, vì index có thể vô tình trỏ đến một ô hợp lệ khác.

### 3.2. Lưu hàng trước

Công thức:

\[
i = yW + x
\]

Chiều ngược lại:

\[
x = i \bmod W,\qquad y = \lfloor i/W \rfloor
\]

Với `W=9`, cửa `(4,2)` có index `2×9+4=22`.

Không được chỉ kiểm tra `0 ≤ i < WH` sau khi tính. Ví dụ `(9,0)` cho `i=9`, vẫn nằm trong mảng nhưng lại là ô `(0,1)`. Lỗi này thường xuất hiện khi duyệt hàng xóm ở cạnh phải.

Các phép cộng hàng xóm trong ví dụ giữ nguyên tọa độ `(x,y)`, kiểm tra chúng bằng hợp đồng lưới rồi mới đổi thành index. Không dùng `i+1` như một “hàng xóm bên phải” vô điều kiện.

### 3.3. Hình chữ nhật nửa mở

Phòng `{x:1,y:1,width:3,height:3}` chứa:

\[
1 \le x < 4,\qquad 1 \le y < 4
\]

Nghĩa là các cột 1, 2, 3 và các hàng 1, 2, 3. Biên phải và biên dưới không được tính vào phòng.

Dùng `x < room.x + room.width`, không dùng `≤`. Quy ước nửa mở thống nhất được số lượng ô, vòng lặp và phép kiểm tra biên.

Trong schema này, hình chữ nhật mô tả **diện tích nội bộ thuộc phòng**, không gồm một vòng “tường biên” ẩn. Nếu bạn muốn dữ liệu lưu cả tường bao, hãy thiết kế field và quy tắc khác rõ ràng; không vừa hiểu width là lòng phòng ở renderer, vừa hiểu là kích thước ngoài ở validator.

### 3.4. Trục engine không quyết định trục dữ liệu

Dữ liệu tăng y xuống vẫn có thể dựng trong một thế giới tăng y lên. Adapter thực hiện phép đổi một lần.

Với ô vuông cạnh `s`, gốc hiển thị `(ox,oy)`, tâm ô trong không gian tăng y xuống:

\[
X=ox+(x+0.5)s,\qquad Y=oy+(y+0.5)s
\]

Nếu gốc adapter là góc dưới trái và y thế giới tăng lên:

\[
X=ox+(x+0.5)s,\qquad Y=oy+(H-y-0.5)s
\]

Phép đảo trục dùng **chiều cao toàn lưới**; không chỉ thay y bằng số âm rồi để màn bị dịch lệch.

Đây là phép đổi lưới vuông trực giao không quay và không có scale riêng theo trục. Không đem áp dụng nguyên xi cho lưới isometric, hex hoặc node cha có biến đổi bất kỳ. Với Godot, `map_to_local` và `local_to_map` làm việc trong không gian local của TileMapLayer; tọa độ global cần qua phép đổi của node. Tâm logic của ô cũng không nhất thiết là tâm ảnh tile có texture offset. [Tài liệu TileMapLayer 4.5](https://docs.godotengine.org/en/4.5/classes/class_tilemaplayer.html#class-tilemaplayer-method-map-to-local)

## 4. Schema v1: tối thiểu nhưng không mơ hồ

Nguồn chỉ có bảy field gốc:

| Field | Ý nghĩa | Quy tắc của ví dụ |
| --- | --- | --- |
| `schemaVersion` | Phiên bản hợp đồng dữ liệu | Chính xác số 1 |
| `id` | Tên định danh của bố cục | Chuỗi ASCII theo quy tắc ID |
| `width`, `height` | Số cột và hàng | Số nguyên từ 1 đến 64 |
| `rooms` | Danh sách hình chữ nhật nội bộ | Ít nhất 1, tối đa 64; không chồng hoặc chạm cạnh giữa hai phòng |
| `doors` | Các ô nối giữa hai phòng | Tối đa 128; mỗi cửa nối đúng hai đầu xác định |
| `blocked` | Ô chặn tĩnh bên trong phòng | Không trùng, không được chặn đầu cửa |

Ngoài ra:

- Tổng số ô tối đa 4096.
- JSON đầu vào tối đa 131072 byte UTF-8 trong hàm `decode`.
- ID dài tối đa 32 ký tự, bắt đầu bằng chữ thường; phần còn lại chỉ chữ thường, chữ số và dấu gạch nối.
- ID phòng và cửa dùng chung một không gian tên trong màn. ID màn là định danh của chính bản thiết kế, không phải một entity đặt trên lưới.
- Không có field tùy ý và không âm thầm bỏ qua field lạ.
- Không có đường dẫn file, tên class, script hoặc scene resource trong bản thiết kế.

Các giới hạn số lượng là chính sách giảng dạy nhằm có thời gian và bộ nhớ hữu hạn; không phải giới hạn của mọi engine. Nhỏ hơn giới hạn không đồng nghĩa với chạy đủ nhanh trên thiết bị đích.

Ví dụ nguồn:

```json
{
  "schemaVersion": 1,
  "id": "greenhouse-a",
  "width": 9,
  "height": 5,
  "rooms": [
    { "id": "nursery", "x": 1, "y": 1, "width": 3, "height": 3 },
    { "id": "potting", "x": 5, "y": 1, "width": 3, "height": 3 }
  ],
  "doors": [
    { "id": "gate", "x": 4, "y": 2, "axis": "x", "rooms": ["nursery", "potting"] }
  ],
  "blocked": [
    { "x": 2, "y": 2 }
  ]
}
```

Dữ liệu này mô tả một bố cục, chưa phải một lượt chơi. Nó không chứa `gate.isOpen`, vị trí hiện tại của robot hoặc trạng thái “đã lấy hạt giống”. Cửa mặc định đóng khi tạo trạng thái mới trong chương trình minh họa; đó là chính sách của hàm tạo state, không phải field bị thiếu cần đoán.

JSON là định dạng trao đổi cấu trúc, không tự cung cấp ý nghĩa “đây là cửa hợp lệ”. Cần validator của ứng dụng sau bước parse. Quy tắc về cú pháp và tương tác giữa các bộ đọc được trình bày trong [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259).

## 5. Phòng và ô bị chặn: một nguồn chân lý

### 5.1. Quyền sở hữu ô

Compiler tạo mảng `owner` có `W×H` phần tử:

- `null`: ô chưa thuộc phòng nào.
- ID phòng: ô nằm trong đúng một hình chữ nhật.

Trong lúc đánh dấu một phòng, nếu gặp `owner[i]` đã khác `null`, hai phòng bị chồng lấn và ứng viên bị từ chối.

Sau khi đánh dấu mọi phòng, compiler còn kiểm tra các cạnh ngang/dọc chung. Hai phòng khác ID không được có hai ô sàn kề cạnh trực tiếp. Nếu cho phép điều đó trong mô hình này, robot có thể đi xuyên ranh giới phòng mà không qua một cửa được khai báo.

Hai phòng chạm nhau ở góc không tạo bước đi trong lưới bốn hướng. Điều này không cho phép adapter bật đi chéo: thay đổi tập bước đi là thay đổi ý nghĩa của màn và cần kiểm tra lại.

### 5.2. Ô chặn không xóa phòng

`blocked = [{x:2,y:2}]` nói rằng chậu cây chiếm một ô trong phòng ươm. Ô đó vẫn **thuộc** phòng ươm nhưng không **đi được**.

Hai câu hỏi phải riêng:

- “Đối tượng đang ở phòng nào?” dùng quyền sở hữu.
- “Robot có thể đứng vào ô này không?” dùng địa hình và state cửa.

Nếu xóa quyền sở hữu của ô bị chặn, việc thống kê diện tích, chọn ngữ cảnh âm thanh phòng hoặc giữ ID tham chiếu có thể trở nên không nhất quán. Nếu muốn một lỗ hổng không thuộc phòng, hãy chọn biểu diễn phòng có mask trong schema khác, thay vì lạm dụng blocked.

### 5.3. Void, blocked và ngoài biên khác nhau

| Loại | Nằm trong kích thước lưới? | Thuộc phòng? | Đi được trong mô hình? |
| --- | --- | --- | --- |
| `floor` | Có | Có | Có |
| `blocked` | Có | Có | Không |
| `void` | Có | Không | Không |
| `outside` | Không | Không áp dụng | Không |
| `doorOpen` | Có | Không; đây là ô nối riêng | Có |
| `doorClosed` | Có | Không; đây là ô nối riêng | Không |

`void` không đồng nghĩa “tile số 0”. Nó là một ngữ nghĩa của bản thiết kế. Trong renderer, void có thể không vẽ gì; trong vật lý, vẫn phải ngăn robot ra khỏi miền đi được.

Nếu chỉ bỏ tile void khỏi scene mà không dựng collider ranh giới hoặc không cho motor kiểm tra occupancy, nhân vật vật lý có thể đi vào vùng mà hàm dữ liệu coi là không hợp lệ.

## 6. Cửa là một hợp đồng kết nối, không phải một bức ảnh

### 6.1. Cửa chiếm một ô nối

Cửa `gate` tại `(4,2)` nằm trong khoảng trống giữa hai phòng. Nó không thuộc hình chữ nhật phòng nào.

`axis:"x"` nghĩa là chuyển qua cửa theo phương x:

- Đầu âm: `(x−1,y)`, phải thuộc `rooms[0]`.
- Đầu dương: `(x+1,y)`, phải thuộc `rooms[1]`.

Do đó `["nursery","potting"]` có thứ tự. Không được sắp xếp hai ID này theo chữ cái để “chuẩn hóa”.

Với `axis:"y"`:

- Đầu âm là ô phía trên `(x,y−1)`.
- Đầu dương là ô phía dưới `(x,y+1)`.

Hướng nói về tọa độ dữ liệu tăng y xuống, không về tên hướng trong engine.

### 6.2. Các điều kiện một cổng v1 phải đáp ứng

1. Ô cửa nằm trong lưới và không thuộc phòng.
2. Không có cửa khác trên cùng ô.
3. Hai ID phòng tồn tại và khác nhau.
4. Hai ô đầu tiếp cận nằm trong lưới, thuộc đúng hai phòng theo thứ tự.
5. Cả hai đầu không bị blocked.
6. Hai ô bên hông vuông góc trục không thuộc phòng và không có cửa khác.

Điều kiện cuối ngăn một cửa một ô vô tình trở thành ngã ba hoặc thông sang một cổng đặt sát bên. Nó là giới hạn của schema v1, không phải chân lý về thiết kế màn chơi. Muốn cửa chữ T, nhiều phòng nối chung hoặc cửa rộng hai ô, cần một cấu trúc portal khác và kiểm thử tương ứng.

### 6.3. Không được đồng nhất đồ thị phòng với khả năng đi trong phòng

Từ `nursery — gate — potting` có thể suy ra hai phòng có quan hệ portal. Nhưng một hàng chậu cây bên trong nursery vẫn có thể chia phòng thành hai vùng không thông nhau.

Kiểm tra đầu cửa chưa bị chặn chỉ xác nhận hai ô sát cửa. Nó không chứng minh mọi ô trong phòng đi tới cửa được.

Trong ví dụ, thêm blocked vào cả `(2,1)`, `(2,2)`, `(2,3)` tạo một vách tĩnh giữa điểm bắt đầu `(1,2)` và cửa ở phía phải. Schema vẫn hợp lệ nhưng kết nối từ start sang goal thất bại. Đó là sự khác nhau giữa kiểm tra cấu trúc và kiểm tra khả năng hoàn thành.

### 6.4. Biểu diễn cửa trên cạnh là một lựa chọn khác

Một schema khác có thể lưu cửa trên cạnh chung giữa hai ô phòng, thay vì dùng ô nối riêng. Cách đó không cần một cột trống làm hành lang, nhưng phải xác định:

- Cạnh chuẩn hóa thuộc ô nào và theo hướng nào.
- Hai truy vấn từ hai phía có nhìn thấy cùng một cửa không.
- Di chuyển kiểm tra cạnh thay vì chỉ `canStand(destination)` thế nào.
- Cửa một chiều và cửa nhiều ô được nhóm ra sao.

Không trộn cả hai kiểu trong cùng field mà không có phân biệt kiểu. Bài này chỉ triển khai **cửa chiếm ô**.

## 7. Kiểm tra theo tầng và lỗi phải được báo đúng

### 7.1. Tầng vận chuyển

Trước parse, giới hạn kích thước văn bản theo byte UTF-8. Sau parse, kiểm tra root và version trước khi cấp phát bảng lưới.

Hàm `decode` trong bài nhận một chuỗi đã có trong bộ nhớ. Kiểm tra byte tại đây không ngăn một tầng mạng hoặc một file loader phía trước đọc một file khổng lồ. Sản phẩm thật phải có giới hạn ngay tại quá trình đọc, rồi thêm giới hạn số lượng bản ghi sau parse.

Ví dụ dùng `JSON.parse`, vì vậy **không phát hiện được khóa JSON trùng đã bị parser ghi đè**. Với nguồn không tin cậy hoặc pipeline yêu cầu nghiêm ngặt, dùng bộ đọc có khả năng từ chối khóa trùng trước khi thành object. Đừng viết một regex đơn giản rồi coi đó là parser JSON đầy đủ.

API `compile(object)` phục vụ object dữ liệu của công cụ và kiểm thử. Nó không được quảng cáo là sandbox cho object JavaScript có getter, Proxy hoặc mã tùy ý. Đường nhập thường dùng dữ liệu JSON, không thực thi module người dùng gửi.

### 7.2. Tầng kiểu và miền

Compiler không ép `"9"` thành 9, không lấy phần nguyên của 9.2 và không hiểu `"true"` là boolean. Các giới hạn ô dùng số nguyên an toàn; `Number.isSafeInteger` không chỉ là phép kiểm “không có phần lẻ”. [Đặc tả ECMAScript về Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger)

Field lạ bị từ chối để lỗi gõ `widht` không biến thành hành vi mặc định vô tình. Nếu một editor cần ghi chú hoặc thuộc tính riêng, đưa chúng vào một extension có hợp đồng rõ ràng hoặc một tài liệu tác giả riêng, thay vì cho mọi field vào logic runtime.

### 7.3. Tầng hình học và tham chiếu

Một hình chữ nhật đúng kiểu vẫn có thể vượt biên. Một ID đúng cú pháp vẫn có thể không tồn tại. Một cửa đúng tọa độ vẫn có thể nối nhầm thứ tự phòng.

Vì vậy kiểm tra cần thứ tự:

1. Kích thước toàn lưới.
2. Danh sách phòng và quyền sở hữu.
3. Ranh giới phòng không nối tắt.
4. Blocked thuộc phòng, không lặp.
5. Cửa và ID tham chiếu.
6. Hình học hai đầu và hai bên hông.

Từ chối trước khi xuất hiện một compiled object công khai. Mảng `owner` có thể đã ghi một phần trong stack nội bộ khi xảy ra lỗi; điều đó không ảnh hưởng màn đang chạy vì không ai nhận được đối tượng ấy.

### 7.4. Tầng gameplay không nằm trong nhãn “schema hợp lệ”

Các kiểm tra sau là công việc bổ sung, không thể suy ra chỉ từ việc parse và compile PASS:

- Start và goal thực sự là ô đi được trong state khởi đầu.
- Cửa đóng có cơ chế mở hợp lệ.
- Đường đi phù hợp kích thước collider thật.
- Mọi trạng thái reachable đều còn cách hoàn thành.
- Vật phẩm hoặc checkpoint không tạo bế tắc.
- Camera và tín hiệu hình ảnh đủ dễ đọc.
- Hiệu năng trên nền tảng đích đạt ngân sách.

Hàm `connected` trong bài kiểm tra một cặp ô trong **một snapshot cửa**. Nó không tìm chuỗi thao tác mở cửa, không mang chìa khóa, không mô phỏng checkpoint và không chứng minh màn “chơi được” theo nghĩa rộng.

## 8. Chuẩn hóa, version và snapshot

### 8.1. Vì sao cần biểu diễn ổn định?

Hai công cụ có thể xuất cùng các phòng theo hai thứ tự khác nhau. Nếu thứ tự không có ý nghĩa gameplay, bản so sánh văn bản không nên xem đó là hai bố cục khác nhau.

Compiler tạo một object mới với:

- Field gốc và field bản ghi theo thứ tự cố định.
- Phòng sắp theo ID.
- Cửa sắp theo ID.
- Blocked sắp theo index hàng trước.
- Hai đầu của từng cửa giữ nguyên thứ tự có nghĩa.
- Không mang theo dữ liệu tài nguyên, trạng thái cửa hay cache.

Sau đó `JSON.stringify` tạo `canonicalText` của **schema nhỏ này**.

Đây không phải một triển khai JSON Canonicalization Scheme tổng quát. Nó không nhận mọi cấu trúc JSON, không triển khai toàn bộ quy tắc số/Unicode cho mọi tài liệu và không dùng để ký tài liệu tùy ý. Nếu dự án cần chuẩn trao đổi chữ ký giữa nhiều hệ thống, phải triển khai đúng chuẩn đã chọn, chẳng hạn JCS được mô tả trong [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785).

### 8.2. ID không đủ nhận biết nội dung

Hai phiên bản có thể đều có `id:"greenhouse-a"` nhưng khác vị trí chậu cây. So sánh ID màn không phát hiện thay đổi này.

Trong ví dụ, `canonicalText` cho phép kiểm tra equality chính xác của bố cục đã chuẩn hóa. Với dữ liệu lớn, dự án có thể tính digest từ byte canonical theo hợp đồng xác định, nhưng vẫn cần chỉ rõ thuật toán, encoding và version; một số ngẫu nhiên hoặc `hashCode` tùy runtime không thay thế được định danh nội dung ổn định.

Ở đây không dùng digest và không tuyên bố tính chống giả mạo.

### 8.3. Không ép version mới chạy theo version cũ

`schemaVersion:2` bị từ chối. Nếu sau này v2 thêm cửa một chiều, một loader v1 không nên âm thầm đọc như cửa hai chiều.

Migration là một bước có tên và kiểm thử: nhận v1, tạo nguồn v2, kiểm tra lại toàn bộ, ghi rõ chính sách thay đổi. Chỉ tăng số version không tự bảo đảm tương thích.

Nếu một lần sửa chỉ thay vị trí phòng mà không đổi hợp đồng field, nội dung canonical thay đổi nhưng schemaVersion có thể vẫn là 1. Trong sản phẩm, version định dạng, version bộ sinh và revision nội dung là ba khái niệm khác nhau.

### 8.4. Không rò rỉ mảng cache có thể sửa

Compiler copy bản ghi và freeze đệ quy snapshot công khai. Các Map/Set dùng tra cứu được giữ trong closure; không đưa `owner` hoặc `doorById` ra ngoài.

`Object.freeze(new Map())` không phải cách cấm mọi thao tác `map.set`. Vì vậy không trả Map nội bộ ra cho caller rồi coi freeze là đã đủ.

Bản nguồn của caller vẫn là bản nguồn của caller. Sửa nó sau compile không được sửa compiled snapshot. Muốn đổi thiết kế, compile nguồn mới rồi thực hiện một lần thay thế instance có kiểm soát.

## 9. Trạng thái lượt chơi và truy vấn ngữ nghĩa

Cửa đang mở là trạng thái động, không phải một loại phòng mới. Chương trình tạo state bằng `grid.makeState(["gate"])` và đổi bằng `grid.withDoor(oldState,"gate",true)`.

Cả hai API đều kiểm tra ID cửa và trả một state bất biến. State cũ không đổi. Gọi mở một cửa vốn mở vẫn tạo một snapshot tương đương về nội dung, không cộng thêm “lần mở” hoặc nhân đôi ID.

Ví dụ dùng WeakSet riêng của mỗi compiled instance để nhận biết state do chính instance ấy tạo ra. State từ một lần compile khác bị từ chối, kể cả hai bản thiết kế có cùng canonicalText. Đây là hợp đồng vòng đời trong bộ nhớ, giúp không trộn state cũ với một màn mới.

Hệ quả quan trọng:

- Không thể `JSON.parse` một state rồi đưa thẳng vào `cell`.
- Không thể dùng snapshot runtime như định dạng save đã hoàn thiện.
- Khi muốn khôi phục state, tầng nhập save phải kiểm tra version và định danh nội dung rồi gọi API tạo state của instance hiện tại với danh sách cửa đã xác minh.
- Cơ chế này không tự xử lý callback bất đồng bộ đến muộn, xác thực mạng hoặc chống sửa save.

Truy vấn đi lại có thứ tự rõ ràng:

1. Từ chối state không thuộc instance.
2. Từ chối tọa độ không nguyên.
3. Trả `outside` nếu ở ngoài lưới.
4. Nếu là cửa, đọc trạng thái mở/đóng.
5. Nếu không thuộc phòng, trả `void`.
6. Nếu thuộc phòng và có blocked, trả `blocked`; còn lại là `floor`.

Không đọc mã sprite để suy ra các bước này. Thay palette có thể đổi `soil` thành `new-soil` nhưng không đổi kết quả `canStand`.

## 10. Ví dụ hoàn chỉnh: hai khu nhà kính và cổng một ô

### 10.1. Đầu vào và đầu ra cần quan sát

Đầu vào độc lập được nêu đủ trong chương trình:

- Lưới 9 × 5.
- Phòng nursery: cột 1–3, hàng 1–3.
- Phòng potting: cột 5–7, hàng 1–3.
- Cửa gate: `(4,2)`, nối trái sang phải.
- Chậu cây tĩnh: `(2,2)`.
- Điểm kiểm tra start `(1,2)`, goal `(7,2)`; hai điểm này là dữ kiện kiểm thử, không phải field ẩn trong schema.
- Truy vấn phân biệt sáu nghĩa ô; palette chỉ ánh xạ năm loại ở trong lưới. `outside` không có lệnh vẽ.

Kết quả mong đợi:

| Đại lượng | Giá trị |
| --- | --- |
| Ô toàn lưới | 45 |
| Ô thuộc hai phòng trước khi xét blocked | 18 |
| Ô cửa riêng | 1 |
| Void trong lưới | 26 |
| Ô floor sau khi trừ chậu cây | 17 |
| Ô đi được khi cửa mở | 18 |
| Kết nối start–goal khi cửa đóng | false |
| Kết nối start–goal khi cửa mở | true |
| Index cửa | 22 |
| Tâm cửa với s=32, gốc (100,200), y tăng xuống | (244,280) |

Cửa đóng không làm một ô bị xóa khỏi dữ liệu. Nó vẫn có ngữ nghĩa doorClosed và một khóa hiển thị tương ứng.

### 10.2. Lý do thiết kế

- **Hình chữ nhật nội bộ** giảm trùng dữ liệu và làm rõ width/height; đổi lại chưa diễn đạt phòng lõm.
- **Ô cửa riêng** giúp canStand và renderer dùng cùng tọa độ; đổi lại cần khoảng nối một ô và không mô tả cổng nằm trên cạnh.
- **Chỉ lưu blocked tĩnh** giữ nguyên bản thiết kế trong khi chơi; đổi lại vật cản di động cần một lớp occupancy khác, chưa có trong mã.
- **Strict field set và ID có miền nhỏ** làm lỗi tác giả xuất hiện sớm; đổi lại extension cần version hoặc giao ước riêng.
- **Trạng thái bất biến theo instance** tránh sửa lén và trộn màn; đổi lại nhập save phải đi qua một bước dựng state.
- **Render plan thuần** cho phép kiểm tra trước khi chạm scene; đổi lại không bảo đảm adapter engine áp dụng thành công.

### 10.3. Chạy ví dụ

Lưu toàn bộ khối JavaScript sau thành một file do bạn tạo, chẳng hạn `grid-model.cjs`, rồi chạy `node grid-model.cjs` với Node.js 20 trở lên. Không cần thư viện, ảnh, engine hoặc file dữ liệu khác.

Các hàm và kiểm thử nằm cùng một khối để có thể chạy độc lập. Bộ kiểm thử cố định bao gồm 240 biến thể thứ tự phòng và phép đổi tọa độ; đây không phải phép đo hiệu năng hay thử với người chơi.

```javascript
"use strict";

// Lõi dữ liệu độc lập engine; Node.js 20+ chỉ dùng để chạy ví dụ.
const LIMIT = Object.freeze({
  side: 64, cells: 4096, rooms: 64, doors: 128, bytes: 131072
});
const ID = /^[a-z][a-z0-9-]{0,31}$/;
function need(ok, message) {
  if (!ok) throw new Error(message);
}
function exact(value, names, path) {
  need(value !== null && typeof value === "object" && !Array.isArray(value),
    path + ": cần object");
  const proto = Object.getPrototypeOf(value);
  need(proto === Object.prototype || proto === null, path + ": object dữ liệu");
  const keys = Object.keys(value).sort();
  const expected = [...names].sort();
  need(keys.length === expected.length &&
    keys.every((k, i) => k === expected[i]), path + ": sai tập field");
}
function whole(n, min, max, path) {
  need(Number.isSafeInteger(n) && n >= min && n <= max,
    path + ": số nguyên ngoài miền");
}
function identity(s, path) {
  need(typeof s === "string" && ID.test(s), path + ": ID ASCII không hợp lệ");
}
function list(a, max, path) {
  need(Array.isArray(a) && a.length <= max, path + ": mảng quá lớn/sai kiểu");
  for (let i = 0; i < a.length; ++i)
    need(Object.hasOwn(a, i), path + ": không nhận mảng thưa");
}
const cmp = (a, b) => a < b ? -1 : a > b ? 1 : 0;
const clone = x => JSON.parse(JSON.stringify(x));
function freezeTree(x) {
  if (x && typeof x === "object" && !Object.isFrozen(x)) {
    for (const value of Object.values(x)) freezeTree(value);
    Object.freeze(x);
  }
  return x;
}

function compile(raw) {
  exact(raw, ["schemaVersion", "id", "width", "height",
    "rooms", "doors", "blocked"], "map");
  need(raw.schemaVersion === 1, "map: schemaVersion chưa hỗ trợ");
  identity(raw.id, "map.id");
  whole(raw.width, 1, LIMIT.side, "width");
  whole(raw.height, 1, LIMIT.side, "height");
  const W = raw.width, H = raw.height, N = W * H;
  need(N <= LIMIT.cells, "map: quá nhiều ô");
  list(raw.rooms, LIMIT.rooms, "rooms");
  need(raw.rooms.length > 0, "rooms: cần ít nhất một phòng");
  list(raw.doors, LIMIT.doors, "doors");
  list(raw.blocked, N, "blocked");

  function inside(x, y) { return x >= 0 && x < W && y >= 0 && y < H; }
  function coords(x, y) {
    whole(x, 0, W - 1, "x"); whole(y, 0, H - 1, "y");
  }
  function index(x, y) { coords(x, y); return y * W + x; }
  function position(i) {
    whole(i, 0, N - 1, "index");
    return Object.freeze({ x: i % W, y: Math.floor(i / W) });
  }
  const owner = Array(N).fill(null);
  const roomById = new Map(), doorById = new Map();
  const taken = new Set();
  const rooms = raw.rooms.map((r, ri) => {
    exact(r, ["id", "x", "y", "width", "height"], "rooms[" + ri + "]");
    identity(r.id, "room.id");
    need(!taken.has(r.id), "ID lặp: " + r.id); taken.add(r.id);
    whole(r.x, 0, W - 1, "room.x"); whole(r.y, 0, H - 1, "room.y");
    whole(r.width, 1, W, "room.width");
    whole(r.height, 1, H, "room.height");
    need(r.x + r.width <= W && r.y + r.height <= H, "phòng vượt biên");
    const copy = { id: r.id, x: r.x, y: r.y, width: r.width, height: r.height };
    for (let y = r.y; y < r.y + r.height; ++y)
      for (let x = r.x; x < r.x + r.width; ++x) {
        const i = index(x, y);
        need(owner[i] === null, "phòng chồng lấn");
        owner[i] = r.id;
      }
    roomById.set(r.id, copy);
    return copy;
  });

  // Hai phòng không được nối tắt bằng cạnh sàn chung.
  for (let y = 0; y < H; ++y)
    for (let x = 0; x < W; ++x) {
      const a = owner[y * W + x];
      if (a === null) continue;
      for (const [dx, dy] of [[1, 0], [0, 1]]) {
        if (!inside(x + dx, y + dy)) continue;
        const b = owner[(y + dy) * W + x + dx];
        need(b === null || b === a, "hai phòng chạm cạnh thiếu ô cửa");
      }
    }

  const blocks = new Set();
  const blocked = raw.blocked.map((b, bi) => {
    exact(b, ["x", "y"], "blocked[" + bi + "]");
    const i = index(b.x, b.y);
    need(owner[i] !== null, "blocked phải thuộc phòng");
    need(!blocks.has(i), "blocked trùng ô"); blocks.add(i);
    return { x: b.x, y: b.y };
  });
  const doorAt = new Map();
  const doors = raw.doors.map((d, di) => {
    exact(d, ["id", "x", "y", "axis", "rooms"], "doors[" + di + "]");
    identity(d.id, "door.id");
    need(!taken.has(d.id), "ID lặp: " + d.id); taken.add(d.id);
    const i = index(d.x, d.y);
    need(owner[i] === null, "ô cửa không được nằm trong phòng");
    need(!doorAt.has(i), "hai cửa chung ô");
    need(d.axis === "x" || d.axis === "y", "door.axis sai");
    list(d.rooms, 2, "door.rooms");
    need(d.rooms.length === 2, "door.rooms cần hai đầu");
    d.rooms.forEach(id => { identity(id, "door.room"); need(roomById.has(id),
      "cửa trỏ đến phòng không tồn tại"); });
    need(d.rooms[0] !== d.rooms[1], "cửa cần hai phòng khác nhau");
    const copy = { id: d.id, x: d.x, y: d.y, axis: d.axis, rooms: [...d.rooms] };
    doorAt.set(i, copy); doorById.set(d.id, copy);
    return copy;
  });
  for (const d of doors) {
    const dx = d.axis === "x" ? 1 : 0;
    const dy = d.axis === "y" ? 1 : 0;
    const ax = d.x - dx, ay = d.y - dy, bx = d.x + dx, by = d.y + dy;
    need(inside(ax, ay) && inside(bx, by), "cửa thiếu một đầu trong lưới");
    const a = index(ax, ay), b = index(bx, by);
    need(owner[a] === d.rooms[0] && owner[b] === d.rooms[1],
      "hai đầu cửa không khớp hướng/phòng");
    need(!blocks.has(a) && !blocks.has(b), "đầu tiếp cận cửa bị chặn");
    // Cổng một ô của schema v1: không có nhánh bên hông.
    for (const sign of [-1, 1]) {
      const px = d.x + sign * dy, py = d.y + sign * dx;
      if (inside(px, py)) {
        const p = index(px, py);
        need(owner[p] === null && !doorAt.has(p), "cửa có nhánh bên hông");
      }
    }
  }

  rooms.sort((a, b) => cmp(a.id, b.id));
  doors.sort((a, b) => cmp(a.id, b.id));
  blocked.sort((a, b) => (a.y * W + a.x) - (b.y * W + b.x));
  const blueprint = freezeTree({
    schemaVersion: 1, id: raw.id, width: W, height: H, rooms, doors, blocked
  });
  const canonicalText = JSON.stringify(blueprint);
  const states = new WeakSet();
  function makeState(openDoorIds = []) {
    list(openDoorIds, doors.length, "openDoorIds");
    const seen = new Set();
    for (const id of openDoorIds) {
      identity(id, "openDoorId");
      need(doorById.has(id), "trạng thái có cửa lạ");
      need(!seen.has(id), "trạng thái lặp cửa"); seen.add(id);
    }
    const state = freezeTree({ openDoorIds: [...seen].sort(cmp) });
    states.add(state);
    return state;
  }
  function stateOK(state) {
    need(state !== null && typeof state === "object" && states.has(state),
      "state không thuộc instance đã compile này");
  }
  function withDoor(state, id, open) {
    stateOK(state); identity(id, "door.id");
    need(doorById.has(id) && typeof open === "boolean", "đổi cửa sai đầu vào");
    const ids = new Set(state.openDoorIds);
    if (open) ids.add(id); else ids.delete(id);
    return makeState([...ids]);
  }
  function cell(x, y, state) {
    stateOK(state);
    need(Number.isSafeInteger(x) && Number.isSafeInteger(y), "cell: tọa độ nguyên");
    if (!inside(x, y)) return "outside";
    const i = y * W + x, door = doorAt.get(i);
    if (door) return state.openDoorIds.includes(door.id) ? "doorOpen" : "doorClosed";
    if (owner[i] === null) return "void";
    return blocks.has(i) ? "blocked" : "floor";
  }
  function canStand(x, y, state) {
    const kind = cell(x, y, state);
    return kind === "floor" || kind === "doorOpen";
  }
  function neighbors(x, y, state) {
    stateOK(state); coords(x, y);
    if (!canStand(x, y, state)) return Object.freeze([]);
    return Object.freeze([[1, 0], [0, 1], [-1, 0], [0, -1]]
      .map(([dx, dy]) => ({ x: x + dx, y: y + dy }))
      .filter(p => canStand(p.x, p.y, state)).map(Object.freeze));
  }
  function plan(state, palette) {
    stateOK(state);
    const kinds = ["void", "floor", "blocked", "doorOpen", "doorClosed"];
    exact(palette, kinds, "palette");
    for (const kind of kinds)
      need(typeof palette[kind] === "string" && ID.test(palette[kind]),
        "palette thiếu/sai khóa tài nguyên");
    return freezeTree(Array.from({ length: N }, (_, i) => {
      const p = position(i), semantic = cell(p.x, p.y, state);
      return { ...p, semantic, visualKey: palette[semantic] };
    }));
  }
  return Object.freeze({
    blueprint, canonicalText, index, position, makeState, withDoor,
    cell, canStand, neighbors, plan
  });
}

function decode(text) {
  need(typeof text === "string", "decode: cần chuỗi");
  need(new TextEncoder().encode(text).length <= LIMIT.bytes, "JSON quá lớn");
  // JSON.parse không phát hiện được field trùng đã bị ghi đè khi parse.
  return compile(JSON.parse(text));
}
function transform(grid, cellSize, originX = 0, originY = 0, yUp = false) {
  need(Number.isFinite(cellSize) && cellSize >= 1e-6 && cellSize <= 1e6,
    "cellSize ngoài miền");
  need(Number.isFinite(originX) && Math.abs(originX) <= 1e9 &&
    Number.isFinite(originY) && Math.abs(originY) <= 1e9 &&
    typeof yUp === "boolean", "origin/yUp sai");
  const { width: W, height: H } = grid.blueprint;
  return Object.freeze({
    center(x, y) {
      grid.index(x, y);
      return Object.freeze({
        x: originX + (x + 0.5) * cellSize,
        y: originY + (yUp ? H - y - 0.5 : y + 0.5) * cellSize
      });
    },
    locate(wx, wy) {
      need(Number.isFinite(wx) && Number.isFinite(wy), "world point sai");
      const u = (wx - originX) / cellSize, v = (wy - originY) / cellSize;
      if (u < 0 || u >= W || v < 0 || v >= H) return null;
      return Object.freeze({ x: Math.floor(u),
        y: yUp ? H - 1 - Math.floor(v) : Math.floor(v) });
    }
  });
}
function connected(grid, state, start, goal) {
  grid.index(start.x, start.y); grid.index(goal.x, goal.y);
  if (!grid.canStand(start.x, start.y, state) ||
      !grid.canStand(goal.x, goal.y, state)) return false;
  const seen = new Set([grid.index(start.x, start.y)]), queue = [{ ...start }];
  for (let head = 0; head < queue.length; ++head) {
    const p = queue[head];
    if (p.x === goal.x && p.y === goal.y) return true;
    for (const n of grid.neighbors(p.x, p.y, state)) {
      const key = grid.index(n.x, n.y);
      if (!seen.has(key)) { seen.add(key); queue.push(n); }
    }
  }
  return false;
}
function ascii(grid, state) {
  const symbols = { void: " ", floor: ".", blocked: "#",
    doorOpen: "/", doorClosed: "+" };
  const { width: W, height: H } = grid.blueprint;
  return Array.from({ length: H }, (_, y) =>
    Array.from({ length: W }, (_, x) => symbols[grid.cell(x, y, state)]).join("")
  ).join("\n");
}

const source = {
  schemaVersion: 1, id: "greenhouse-a", width: 9, height: 5,
  rooms: [
    { id: "nursery", x: 1, y: 1, width: 3, height: 3 },
    { id: "potting", x: 5, y: 1, width: 3, height: 3 }
  ],
  doors: [{ id: "gate", x: 4, y: 2, axis: "x",
    rooms: ["nursery", "potting"] }],
  blocked: [{ x: 2, y: 2 }]
};
const palette = {
  void: "empty", floor: "soil", blocked: "planter",
  doorOpen: "gate-open", doorClosed: "gate-closed"
};
let checks = 0;
function test(ok, message) { need(ok, message); ++checks; }
function same(a, b, message) { test(JSON.stringify(a) === JSON.stringify(b), message); }
function rejects(fn, message) {
  let threw = false;
  try { fn(); } catch { threw = true; }
  test(threw, message);
}
const originalText = JSON.stringify(source);
const grid = decode(originalText), closed = grid.makeState();
const opened = grid.withDoor(closed, "gate", true);
const start = { x: 1, y: 2 }, goal = { x: 7, y: 2 };
test(!connected(grid, closed, start, goal), "cửa đóng chia hai phía");
test(connected(grid, opened, start, goal), "mở cửa nối hai phía");
test(grid.cell(2, 2, opened) === "blocked", "chậu cây vẫn bị chặn");
test(grid.cell(0, 0, opened) === "void", "void không biến thành sàn");
test(!grid.canStand(-1, 0, opened), "ngoài biên không đi được");
test(grid.cell(4, 2, closed) === "doorClosed", "state cũ bất biến");
test(grid.cell(4, 2, opened) === "doorOpen", "state mới độc lập");
same(grid.position(22), { x: 4, y: 2 }, "đổi index");
test(grid.index(4, 2) === 22, "row-major đúng");
same(source, JSON.parse(originalText), "compile không sửa source");
test(Object.isFrozen(grid.blueprint.rooms[0]), "phòng đã freeze");
rejects(() => { grid.blueprint.rooms[0].x = 7; }, "không sửa snapshot");
rejects(() => { opened.openDoorIds.push("fake"); }, "state không đổi lén");
rejects(() => grid.withDoor(opened, "gate", "true"), "boolean thật");
rejects(() => grid.makeState(["gate", "gate"]), "không lặp open ID");
rejects(() => grid.makeState(["missing"]), "không nhận cửa lạ");
rejects(() => grid.cell(1.1, 2, opened), "không ép float");
rejects(() => grid.index(9, 0), "index không wrap sang hàng");
rejects(() => grid.position(-1), "index âm");
rejects(() => grid.cell(1, 2, compile(source).makeState()), "không trộn instance");
const plan = grid.plan(opened, palette);
test(plan.length === 45, "render plan đủ ô");
test(plan[22].visualKey === "gate-open", "ánh xạ ở adapter");
test(Object.isFrozen(plan[22]), "plan bất biến");
rejects(() => grid.plan(opened, { ...palette, floor: undefined }), "palette lỗi");
same(decode(grid.canonicalText).canonicalText, grid.canonicalText, "roundtrip chuẩn");
const reverseInput = clone(source);
reverseInput.rooms.reverse();
same(compile(reverseInput).canonicalText, grid.canonicalText, "đảo thứ tự phòng");
const renamedArt = { ...palette, floor: "new-soil" };
grid.plan(opened, renamedArt);
same(grid.canonicalText, decode(originalText).canonicalText, "art không sửa layout");

function invalid(edit, message) {
  const data = clone(source); edit(data);
  rejects(() => compile(data), message);
}
invalid(d => { d.width = 0; }, "width zero");
invalid(d => { d.height = 1.2; }, "height float");
invalid(d => { d.schemaVersion = 2; }, "version mới phải migration");
invalid(d => { d.randomField = 1; }, "field lạ");
invalid(d => { d.rooms[0].width = 9; }, "rect vượt biên");
invalid(d => { d.rooms[1].x = 3; }, "phòng chồng");
invalid(d => { d.rooms[1].id = "nursery"; }, "ID phòng trùng");
invalid(d => { d.doors = []; d.rooms[1].x = 4; }, "không nối tắt phòng");
invalid(d => { d.doors[0].id = "nursery"; }, "ID entity trùng");
invalid(d => { d.doors[0].axis = "diagonal"; }, "axis lạ");
invalid(d => { d.doors[0].rooms.reverse(); }, "cặp phòng có thứ tự");
invalid(d => { d.doors[0].rooms[1] = "missing"; }, "reference hỏng");
invalid(d => { d.doors[0].x = 3; }, "cửa chồng phòng");
invalid(d => { d.blocked.push({ x: 0, y: 0 }); }, "block ngoài phòng");
invalid(d => { d.blocked.push({ x: 2, y: 2 }); }, "block lặp");
invalid(d => { d.blocked.push({ x: 3, y: 2 }); }, "chặn đầu cửa");
invalid(d => { d.rooms.push({ id: "side", x: 4, y: 1, width: 1, height: 1 }); },
  "không có phòng bên hông cổng");
invalid(d => { d.doors.push(clone(d.doors[0])); }, "cửa trùng");
invalid(d => { d.rooms[0].id = "../path"; }, "ID không là đường dẫn");
invalid(d => { d.blocked = new Array(1); }, "không nhận mảng thưa");
rejects(() => decode("{oops}"), "JSON lỗi cú pháp");
rejects(() => decode(" ".repeat(LIMIT.bytes + 1)), "giới hạn trước parse");

const partition = clone(source);
partition.blocked = [{ x: 2, y: 1 }, { x: 2, y: 2 }, { x: 2, y: 3 }];
const partitioned = compile(partition);
test(!connected(partitioned, partitioned.makeState(["gate"]), start, goal),
  "schema đúng không chứng minh chơi xong");
const multiBlock = clone(source);
multiBlock.blocked = [{ x: 1, y: 1 }, { x: 2, y: 2 }];
const swapped = clone(multiBlock); swapped.blocked.reverse();
same(compile(swapped).canonicalText, compile(multiBlock).canonicalText, "sort block");
const vertical = {
  schemaVersion: 1, id: "vertical", width: 5, height: 9,
  rooms: [
    { id: "upper", x: 1, y: 1, width: 3, height: 3 },
    { id: "lower", x: 1, y: 5, width: 3, height: 3 }
  ],
  doors: [{ id: "door-v", x: 2, y: 4, axis: "y", rooms: ["upper", "lower"] }],
  blocked: []
};
const vg = compile(vertical);
test(connected(vg, vg.makeState(["door-v"]), { x: 2, y: 1 }, { x: 2, y: 7 }),
  "cửa y và thứ tự trên/dưới");
for (let i = 0; i < 240; ++i) {
  const data = clone(source);
  if (i % 2) data.rooms.reverse();
  const g = compile(data), s = g.makeState(i % 3 ? ["gate"] : []);
  same(g.canonicalText, grid.canonicalText, "canonical permutation");
  for (let k = 0; k < 45; ++k) {
    const p = g.position(k);
    test(g.index(p.x, p.y) === k, "index roundtrip");
  }
  const t = transform(g, 8 + i % 13, -100 + i, 50 - i, i % 2 === 0);
  for (let y = 0; y < 5; ++y)
    for (let x = 0; x < 9; ++x) {
      const p = t.center(x, y);
      same(t.locate(p.x, p.y), { x, y }, "center roundtrip hai trục y");
    }
  test(g.canStand(4, 2, s) === (i % 3 !== 0), "state không lẫn");
}
const down = transform(grid, 32, 100, 200, false);
const up = transform(grid, 32, 100, 200, true);
same(down.center(4, 2), { x: 244, y: 280 }, "tâm pixel y-down");
same(up.center(1, 1), { x: 148, y: 312 }, "tâm world y-up");
same(up.locate(100, 200), { x: 0, y: 4 }, "cạnh dưới y-up");
same(down.locate(388, 200), null, "cạnh phải loại trừ");
same(down.locate(99.999, 200), null, "không clamp điểm ngoài");
same(up.locate(100, 360), null, "cạnh trên loại trừ");
rejects(() => transform(grid, 0), "scale zero");
rejects(() => transform(grid, 32, NaN, 0), "origin không hữu hạn");
console.log(JSON.stringify({
  checks, shape: [9, 5], roomCells: 18, doorCells: 1, blockedCells: 1,
  openWalkable: grid.plan(opened, palette).filter(c =>
    c.semantic === "floor" || c.semantic === "doorOpen").length,
  closedConnected: connected(grid, closed, start, goal),
  openConnected: connected(grid, opened, start, goal),
  doorIndex: grid.index(4, 2), centerDown: down.center(4, 2)
}, null, 2));
console.log(ascii(grid, opened));

```

### 10.4. Kết quả tham chiếu

Phần JSON đầu ra của nguyên khối ví dụ:

```json
{
  "checks": 22140,
  "shape": [9, 5],
  "roomCells": 18,
  "doorCells": 1,
  "blockedCells": 1,
  "openWalkable": 18,
  "closedConnected": false,
  "openConnected": true,
  "doorIndex": 22,
  "centerDown": { "x": 244, "y": 280 }
}
```

Sau JSON là năm hàng ASCII. Hai hàng đầu/cuối chỉ chứa khoảng trắng:

```text
         
 ... ... 
 .#./... 
 ... ... 
         
```

Dấu `#` là chậu cây tĩnh, dấu `/` là cửa mở. Đổi `opened` thành `closed` khi gọi `ascii` sẽ cho `+` tại ô cửa. Dấu chấm không phải room ID: hai phòng đều dùng cùng kiểu sàn mà vẫn giữ định danh khác nhau trong dữ liệu.

Con số checks bao gồm các assertion kiểm tra dữ liệu, biến thể và phép đổi tọa độ; nhiều assertion có tính chất lặp để kiểm tra một tập đầu vào cố định. Nó không phải số loại lỗi duy nhất được chứng minh vắng mặt và không cho phép suy ra độ tin cậy trong mọi trò chơi.

### 10.5. Các nhánh lỗi đã cố ý tạo

- Phòng vượt biên hoặc chồng nhau: compiler từ chối, không trả một map một phần.
- Hai phòng chạm cạnh trực tiếp: compiler từ chối vì schema yêu cầu các kết nối liên phòng đi qua ô cửa.
- Cửa có phòng bên hông: compiler từ chối để giữ mô hình cổng một ô hai đầu.
- Blocked ở đầu tiếp cận cửa: compiler từ chối.
- Một vách blocked ở giữa phòng nhưng không chạm đầu cửa: compiler chấp nhận; kiểm tra connected riêng mới báo không nối được start–goal.
- State của compiled instance khác: truy vấn từ chối, không thử đoán map tương ứng từ ID.
- Palette thiếu khóa: không có kế hoạch vẽ trả về; adapter chưa cần xóa scene.
- Điểm input ở ngoài miền hiển thị: locate trả null; không clamp nó vào cạnh gần nhất rồi vô tình chọn ô khác.

Nhánh cuối quan trọng với thao tác chuột: người dùng bấm ngoài bản đồ không được tự động thành bấm cửa hoặc ô cạnh biên.

## 11. Đọc và mở rộng mã mà không thay đổi hợp đồng ngoài ý muốn

### 11.1. Những dữ liệu nào được lưu, những dữ liệu nào chỉ để tra cứu?

Bản nguồn `rooms`, `doors`, `blocked` là đầu vào. Compiler dựng:

- `owner`: biết phòng sở hữu từng ô.
- `blocks`: tra blocked theo index.
- `roomById`, `doorById`: tra tham chiếu định danh.
- `doorAt`: tra cửa theo vị trí.
- `canonicalText`: snapshot nguồn đã chuẩn hóa.
- `states`: dấu nhận biết state runtime của instance.

Không ghi tất cả cấu trúc này ra JSON. Chúng là cache có thể dựng lại. Một file vừa chứa `doorAt` vừa chứa `doors` sẽ phải có chính sách giải quyết mâu thuẫn khi chúng không khớp; tránh tạo vấn đề đó khi chưa cần.

`owner` là mảng dense phù hợp giới hạn 4096 ô của bài. Màn rất thưa và rất lớn có thể dùng chunk hoặc sparse map. Đó là một thiết kế dữ liệu khác, không phải chỉ thay width thành một triệu.

### 11.2. Tính hữu hạn và chi phí

Nếu có N ô, R phòng, D cửa và B blocked:

- Mảng owner dùng O(N) phần tử.
- Ghi quyền sở hữu theo diện tích phòng và kiểm tra hàng xóm theo toàn lưới.
- Sort phòng/cửa/blocked có chi phí phụ thuộc R, D, B.
- Render plan tạo đúng N bản ghi, không chỉ những ô có sàn.
- Bộ BFS dùng tối đa N ô trong hàng đợi và tập visited.

Ở ví dụ nhỏ, danh sách cửa mở là array. Việc xác định một ô cửa có mở dùng `includes`, có thể phải duyệt tới D ID. Vì vậy đừng tuyên bố mọi truy vấn đều O(1), hoặc BFS của nguyên mã luôn O(N) với D thay đổi tùy ý. Một cận trên bảo thủ cho các truy vấn lưới có thể có thừa số D.

Nếu cần tối ưu, tạo Set mở riêng được giữ kín cho mỗi state hoặc dùng bitset gắn với thứ tự ID cửa đã biên dịch. Giữ nguyên API bất biến và thử tính tương đương trước/sau. Không phơi một Set có thể sửa cho renderer và không lấy số assertion làm benchmark.

### 11.3. Không để thông tin trang trí quyết định va chạm

Một tile đất có thể có nhiều ảnh hoặc animation. Mã chọn biến thể ảnh phải nằm sau truy vấn ngữ nghĩa, không thay ngữ nghĩa.

Ví dụ:

- `semantic:"blocked"`, `visualKey:"planter"`: quy tắc đi lại bị chặn dù đổi ảnh chậu.
- `semantic:"floor"`, `visualKey:"soil"`: đi được dù tile ảnh có bóng đổ trông tối.
- `semantic:"void"`, `visualKey:"empty"`: không vẽ gì không có nghĩa đi được.
- `semantic:"doorOpen"`: collider và navigation cũng phải đổi theo state xác nhận, không chỉ đổi icon.

Nếu backend chưa áp dụng xong collider cửa mở, sản phẩm phải chọn một thứ tự commit có kiểm soát: chẳng hạn chuẩn bị thay đổi, xác nhận physics rồi công bố state. Mã bài này chỉ chứng minh dữ liệu của snapshot; nó không chứa transaction hai pha cho scene và physics engine.

### 11.4. Vật cản di động không nên sửa blocked tĩnh

Một robot khác tạm đứng trên lối đi không biến thành chậu cây trong bản thiết kế. Thêm lớp occupancy động có chủ sở hữu và vòng đời riêng.

Khi mở rộng, định nghĩa thứ tự câu hỏi:

1. Có thuộc miền sàn/cửa mở về cấu trúc không?
2. Có bị vật cản động chiếm dụng ở tick này không?
3. Chuyển động liên tục của collider có được physics chấp nhận không?

Nếu sửa `blocked` để đánh dấu mọi robot, canonicalText sẽ đổi theo từng bước chân và cache thiết kế mất ý nghĩa. Nếu chỉ dựa vào pathfinding để giải quyết va chạm thân người chơi với mép tường, lại đang giao sai trách nhiệm cho dữ liệu lưới.

### 11.5. Các mở rộng cần schema mới hoặc quy tắc bổ sung

| Nhu cầu | Cần làm rõ thêm | Không nên làm |
| --- | --- | --- |
| Cửa rộng nhiều ô | Tập ô, một identity cửa, toàn bộ mặt tiếp cận | Tạo nhiều cửa độc lập rồi hy vọng mở cùng lúc |
| Cửa một chiều | Chiều chuyển động và kiểm tra cạnh | Chỉ tô mũi tên lên tile |
| Phòng có hình dạng lõm | Mask/cell-set hoặc polygon rasterization có hợp đồng | Dùng blocked để vừa xóa ownership vừa chặn chuyển động |
| Nhiều tầng | Floor/layer ID trong tọa độ và portal lên xuống | Cho hai phòng trùng x,y rồi lấy phòng cuối |
| Lưới vô hạn/chunk | Gốc chunk, giới hạn, overflow và nạp dỡ | Cấp phát một array theo toàn tọa độ thế giới |
| Tile quay/lật | Phép biến đổi tại adapter, quy tắc collider | Xem bit của GID như room ID |
| Khóa/chìa hoặc công tắc | State space và điều kiện chuyển tiếp | Dùng một snapshot cửa mở để chứng minh mọi trạng thái đều thắng |
| Save/runtime reload | Version, content identity, chính sách khôi phục | Parse state cũ rồi bỏ qua kiểm tra instance |

Tiled là ví dụ thực tế về định dạng có layer, object, tile và chunk; tile layer tham chiếu Global Tile ID chứ không tự đóng vai trò mô hình phòng–cửa của bài. Khi nhập dữ liệu từ editor, cần một bước chuyển đổi ngữ nghĩa và kiểm tra, không mặc định mọi field có cùng đơn vị hoặc ý nghĩa. [Tiled JSON Map Format](https://doc.mapeditor.org/en/stable/reference/json-map-format/)

## 12. Tích hợp engine: chuẩn bị trước, áp dụng sau

### 12.1. Một pipeline tối thiểu có thể đối chiếu

Không cần khởi chạy engine để kiểm tra các phòng có chồng lấn hay không. Nhưng phải chạy bản build để kiểm tra collider, camera và thao tác thật.

Một adapter sản phẩm nên có trình tự:

1. Đọc dữ liệu trong giới hạn dung lượng; parse và compile hoàn toàn.
2. Chọn trạng thái khởi đầu hoặc nhập state qua một chính sách khôi phục đã kiểm tra.
3. Tạo plan với palette đầy đủ.
4. Xác minh mọi visualKey và tài nguyên collider cần dùng đều có trên nền tảng.
5. Dựng ứng viên vào một root/staging container chưa nhận input.
6. Kiểm tra số lượng/identity và trạng thái hoàn tất của backend.
7. Chuyển ownership sang instance mới tại ranh giới cập nhật đã chọn.
8. Hủy scene cũ và bỏ qua mọi callback mang token của scene cũ.
9. Thử nghiệm dữ liệu đi lại so với chuyển động physics và input thực.

Chương trình trong bài triển khai các bước dữ liệu 1–3 và phép đổi tọa độ. Nó không triển khai staging node, callback token, resource loader hoặc rollback khi backend thất bại. Đây là danh sách việc tích hợp còn phải làm, không phải mô tả một tính năng đã được kiểm thử.

### 12.2. Kiểm tra chiều tọa độ bằng điểm bất đối xứng

Đừng chỉ thử ô ở giữa bản đồ. Với lưới cao 5, ô y=2 nằm giữa; đảo y có thể vẫn cho cùng tọa độ tâm.

Nên thử đồng thời:

- Ô góc gần `(0,0)`.
- Một ô lệch như `(1,1)`.
- Cửa `(4,2)`.
- Một điểm nằm ngoài biên phải.
- Một cạnh đúng giới hạn trên, theo quy ước half-open.

Ở ví dụ, tâm cửa vẫn là `(244,280)` trong cả hai hệ trục đã chọn, nhưng tâm `(1,1)` là `(148,248)` khi y xuống và `(148,312)` khi y lên. Chỉ thử cửa sẽ bỏ lọt lỗi đảo trục.

Phép locate dùng floor và miền nửa mở; sai số dấu phẩy động tồn tại gần biên. Không chắp epsilon tùy ý để kéo mọi điểm ngoài vào trong. Với hệ camera/transform thật, hãy thống nhất không gian local, tỷ lệ, quy tắc chọn ô ở đường biên và kiểm tra lại bằng dữ liệu thiết bị.

### 12.3. Tách lớp dựng hình và lớp chuyển động

Godot hỗ trợ các layer tile cùng cấu hình collision/navigation riêng; đó là cơ chế tích hợp, không tự chứng minh dữ liệu trong mô hình của bạn đúng. Tài liệu cũng lưu ý các thay đổi TileMapLayer có thể được xử lý theo lô ở cuối frame. Không coi việc đã gọi một hàm cập nhật tile là mọi thực thể liên quan chắc chắn đã sẵn sàng ngay trong cùng đoạn mã. [Using TileMaps 4.5](https://docs.godotengine.org/en/4.5/tutorials/2d/using_tilemaps.html), [TileMapLayer 4.5](https://docs.godotengine.org/en/4.5/classes/class_tilemaplayer.html)

Một phép kiểm tích hợp hữu ích:

- Vẽ một nhãn debug room ID tại tâm của vài ô.
- Hiện ngữ nghĩa `floor/blocked/void/door` không phụ thuộc màu ảnh tile.
- Cho motor yêu cầu di chuyển vào từng loại ô rồi ghi nhận physics thực tế.
- Mở/đóng cửa trong lúc nhân vật đứng gần, xác nhận chính sách không kẹp hoặc dịch chuyển bất ngờ.
- Thử đổi tileset/palette; cấu trúc canonical và kết quả truy vấn không được tự đổi.
- Lặp tải–hủy màn, kiểm tra node/collider cũ không còn giữ input hoặc sự kiện.

Những bước trên là việc người học cần thực hiện trong dự án thật. ASCII và assertion của bài không phải bằng chứng đã thực hiện chúng.

## 13. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể tái hiện | Cách sửa hoặc phép kiểm |
| --- | --- | --- |
| Đi từ cạnh phải sang hàng sau | Tính i+1 trước khi kiểm tra x | Kiểm tra x,y của hàng xóm; thêm ca x=W−1 |
| Diện tích phòng lớn hơn dự kiến | Dùng dấu ≤ ở biên cuối | Dùng miền nửa mở; kiểm tra width×height |
| Robot đi xuyên hai phòng không có cửa | Cho hai room rectangle chạm cạnh | Cấm kết nối sàn liên phòng không khai báo hoặc chuyển sang schema cửa cạnh |
| Đảo hai ID cửa mà bản canonical không đổi | Sort một array có thứ tự ngữ nghĩa | Chỉ sort các collection được định nghĩa như tập; giữ thứ tự đầu âm/đầu dương |
| Cửa mở nhưng không sang phòng được | Nội bộ phòng bị một vách blocked chia cắt | Chạy kiểm tra ô cụ thể; đừng chỉ nhìn đồ thị room ID |
| Đổi tileset làm đường đi đổi | Tính walkable từ mã ảnh | Truy vấn semantic trước; palette chỉ chọn tài nguyên |
| Sau sửa input, màn đang chạy đổi theo | Compiler giữ tham chiếu object nguồn | Copy dữ liệu và freeze snapshot; thêm test sửa source sau compile |
| Freeze map rồi vẫn có thể set | Dùng freeze bề mặt cho Map/Set | Giữ cache trong closure hoặc cung cấp API chỉ đọc thực sự |
| Dùng state lần tải trước không báo lỗi | Chỉ so ID màn | Kiểm tra instance/epoch hoặc nhập qua API có content identity |
| JSON parse thành công mà cửa trỏ sai | Chỉ kiểm tra cú pháp | Kiểm tra ID tồn tại, hướng cửa và các ô tiếp cận |
| Bấm ngoài bản đồ chọn ô biên | Clamp input trước khi kiểm tra miền | Trả null cho ngoài biên; nêu rõ chính sách đường biên |
| Ảnh cửa đúng nhưng collider sai | Hai backend áp dụng state không cùng thời điểm | Chọn ranh giới commit và xác nhận backend; kiểm thử trong build |
| Hash thay sau khi đảo mảng rooms | Hash trực tiếp văn bản nguồn không chuẩn hóa | Chuẩn hóa theo schema trước; ghi rõ version và encoding |
| Chấp nhận version mới nhưng sai luật | Loader bỏ qua field mới | Từ chối version chưa hỗ trợ; viết migration riêng |
| File quá lớn đã gây tốn bộ nhớ trước khi báo lỗi | Chỉ kiểm byte sau khi loader đã đọc toàn bộ | Giới hạn ngay lúc đọc và cả sau parse; giữ budget bản ghi |
| Test BFS PASS được báo là màn không thể softlock | Chỉ xét một snapshot cửa | Kiểm state space đầy đủ có đồ vật/khóa/checkpoint ở bài phù hợp |

Đọc lỗi theo **tầng hợp đồng**, không chữa theo ảnh chụp cuối cùng. Một hình ảnh thiếu tile có thể là lỗi palette, lỗi origin hoặc ứng viên bị validator từ chối. Thêm log phân biệt các trường hợp thay vì gom thành “map load failed”.

## 14. Bài thực hành

Mỗi bài dưới đây độc lập. Nếu có nhắc “nguồn nhà kính”, dùng đúng lưới 9×5, hai phòng nursery `(1,1,3,3)`, potting `(5,1,3,3)`, cửa gate `(4,2)` theo x với hai đầu nursery–potting và blocked `(2,2)`. Mỗi phép sửa được áp dụng trên **một bản nguồn gốc mới**, trừ khi đề nói khác.

### Bài 1 — Hợp đồng ô và hình chữ nhật

Dùng lưới 7×4 và một phòng `{x:2,y:1,width:3,height:2}`.

1. Tính index của `(5,2)`.
2. Đổi index 20 và 21 thành tọa độ.
3. Vì sao `(7,1)` phải bị từ chối dù công thức yW+x vẫn cho một index nằm trong mảng?
4. Liệt kê sáu ô của phòng; cho biết `(5,2)` và `(4,3)` có thuộc phòng không.

Đầu ra: phép tính và tập tọa độ, không chỉ một hình minh họa.

### Bài 2 — Ownership, sàn và cửa

Dùng nguồn nhà kính gốc.

1. Tính số ô room, floor, blocked, door, void.
2. Tính số ô đi được khi gate đóng và khi mở.
3. Ô blocked `(2,2)` có còn thuộc nursery không?
4. Nếu đổi floor visualKey từ soil thành new-soil, các số đếm có đổi không?
5. Cửa gate có thuộc nursery hoặc potting không?

Đầu ra: bảng phân loại và một đoạn giải thích không dùng màu tile làm bằng chứng.

### Bài 3 — Phân loại lỗi cấu trúc và lỗi gameplay

Với từng trường hợp độc lập trên nguồn nhà kính, cho biết compile phải từ chối hay chấp nhận; nếu chấp nhận, kiểm tra connected từ `(1,2)` sang `(7,2)` khi gate mở có kết quả gì?

A. Xóa toàn bộ doors; đổi x của potting từ 5 thành 4, giữ width=3.

B. Chỉ đảo `doors[0].rooms`.

C. Thêm blocked `(3,2)` bên cạnh blocked gốc.

D. Thêm field gốc `tileSize:32` nhưng không đổi schema.

E. Thay danh sách blocked thành `(2,1),(2,2),(2,3)`.

Đầu ra: năm hàng “kết quả, lý do, kiểm tra tiếp”. Không tự xóa dữ liệu lỗi để làm bài chạy.

### Bài 4 — Chuẩn hóa không phải sort mọi thứ

Dùng nguồn nhà kính gốc.

1. Đảo thứ tự hai phần tử rooms rồi compile: canonicalText có đổi không?
2. Giữ cùng dữ liệu, chỉ đổi state gate đóng thành mở: canonicalText có đổi không?
3. Thêm blocked `(1,1)` vào bản nguồn mới: canonicalText có đổi không?
4. Đảo hai đầu cửa rồi sort tất cả array để “sửa”: vì sao đó không phải cách chuẩn hóa đúng?
5. Nêu thêm thông tin cần có nếu muốn dùng digest cho tương tác giữa hai ngôn ngữ.

Đầu ra: các kết luận và ít nhất ba assertion bạn có thể thêm vào ví dụ.

### Bài 5 — Adapter hai trục y

Dùng W=9, H=5, s=32, ox=100, oy=200; với yUp=true, gốc là góc dưới trái toàn lưới.

1. Tâm ô `(4,2)` khi y tăng xuống?
2. Tâm ô `(1,1)` khi y tăng xuống và khi y tăng lên?
3. locate `(388,200)` với y tăng xuống trả gì?
4. locate `(100,200)` với y tăng lên trả ô nào?
5. locate `(100,360)` với y tăng lên trả gì?
6. Vì sao chỉ dùng ô giữa để thử đảo trục là chưa đủ?

Đầu ra: giá trị số, null nếu ngoài miền và phép tính biên.

### Bài 6 — Kế hoạch tích hợp có quyền từ chối

Màn A đang chạy với gate đóng. Bạn compile một ứng viên B từ nguồn nhà kính gốc đã thêm blocked `(1,1)`. Việc compile thành công. Tuy nhiên palette của B thiếu khóa floor; một callback tải tài nguyên của A cũng vừa trả về sau khi yêu cầu B đã bắt đầu.

Thiết kế một quy trình gồm:

1. Trạng thái nào được phép hiển thị khi plan B thất bại?
2. Có được đưa state của grid A trực tiếp vào grid B không?
3. Phải kiểm tra gì trước khi xóa root của A?
4. Một token yêu cầu/instance giúp bỏ callback cũ như thế nào?
5. Hai kiểm thử trong engine nào vẫn cần thực hiện dù mọi assertion JavaScript PASS?

Đầu ra: pseudocode ngắn và các điều kiện giữ màn cũ. Đây là bài thiết kế adapter; mã của bài chưa cung cấp backend tải scene hoặc callback token.

<details>
<summary>Đáp án và hướng tự đối chiếu bài tập</summary>

**Bài 1.** Index `(5,2)=2×7+5=19`. Index 20 là `(6,2)`, index 21 là `(0,3)`. `(7,1)` vi phạm x<7; giá trị 14 chỉ là index của ô khác, không hợp thức hóa tọa độ đầu vào. Phòng chứa `(2,1),(3,1),(4,1),(2,2),(3,2),(4,2)`. Cả `(5,2)` lẫn `(4,3)` đều không thuộc phòng.

**Bài 2.** Room ownership 18 ô, floor 17, blocked 1, door 1, void 26, tổng 45. Đi được 17 khi đóng và 18 khi mở. Ô blocked vẫn thuộc nursery. Đổi visualKey không đổi các số đếm hoặc trạng thái đi lại. Ô cửa là connector riêng, không thuộc rectangle phòng nào. Hình ảnh có thể khiến người xem cảm giác cửa “thuộc” phòng trái; đó không phải hợp đồng dữ liệu này.

**Bài 3.**

| Ca | Compile | Lý do và bước tiếp |
| --- | --- | --- |
| A | Từ chối | Nursery kết thúc ở cột 3, potting bắt đầu ở 4; hai phòng khác ID có cạnh sàn chung không qua ô cửa |
| B | Từ chối | Đầu âm x nằm ở nursery nhưng dữ liệu lại khai báo potting |
| C | Từ chối | `(3,2)` là đầu tiếp cận cửa phía nursery và đang bị chặn |
| D | Từ chối | Root có field ngoài schema v1; tileSize thuộc adapter trong bài |
| E | Chấp nhận | Ba blocked đều thuộc nursery và không phải đầu cửa; nhưng chúng chia phòng, nên connected=false |

Không đánh đồng E với lỗi parser hoặc cho rằng compile phải tự tìm mọi đường đi. Mỗi tầng có trách nhiệm riêng.

**Bài 4.** Đảo danh sách rooms không đổi canonicalText vì compiler sort các room theo ID. Mở cửa runtime không đổi canonicalText. Thêm blocked `(1,1)` đổi nội dung thiết kế nên chuỗi đổi. Array hai đầu cửa có thứ tự âm/dương; đảo nó là sửa ý nghĩa, không phải thay hình thức biểu diễn. Compiler phải báo lỗi, không tự đoán.

Ba assertion có thể dùng: equality canonical của rooms đảo; inequality khi thêm blocked; equality canonical trước và sau withDoor. Digest liên hệ thống cần cùng schema/version, quy tắc chuẩn hóa, byte encoding và thuật toán digest; còn cần nêu phạm vi dùng và cách xử lý dữ liệu không hợp lệ. Một digest không tự xác thực tác giả.

**Bài 5.** Tâm `(4,2)` là `(244,280)`. Tâm `(1,1)`: `(148,248)` khi xuống và `(148,312)` khi lên. `(388,200)` có u=9 nên ngoài biên phải, trả null. `(100,200)` trong hệ y-up ở cạnh dưới thuộc `(0,4)`. `(100,360)` có v=5 nên thuộc biên trên bị loại trừ, trả null. Hàng giữa y=2 tự đối xứng khi đảo chiều cao 5; phải thử điểm bất đối xứng.

**Bài 6.** Giữ A đang chạy và báo ứng viên B chưa áp dụng; không được xóa A trước khi xác minh palette và dựng backend. Không dùng state A trong grid B; API sẽ từ chối. Tạo state B qua chính grid B, sau đó xây plan hoàn toàn và xác minh tài nguyên.

Một pseudocode hợp lý:

```text
requestToken += 1
myToken = requestToken
candidate = compile(sourceB)
candidateState = candidate.makeState()
plan = candidate.plan(candidateState, paletteB)  // lỗi: giữ A
resources = await loadResourcesFor(plan)
if myToken != requestToken: release(resources); return
staging = await buildWithoutInput(plan, resources)
if myToken != requestToken: destroy(staging); return
if not backendReady(staging): destroy(staging); keep(A); return
commitAtBoundary(staging, candidate, candidateState)
releaseOld(A)
```

Nhánh lỗi của load/build cũng phải giải phóng ứng viên và giữ root cũ; pseudocode cần được hiện thực theo API backend thật. Token phải được kiểm tra trước **mọi tác dụng phụ muộn** mà API cho phép kiểm soát; không chỉ trước câu lệnh cuối. Callback cũ không được cập nhật root mới dù cùng room ID. Kiểm thử engine còn gồm sự khớp giữa collider và canStand, phép đổi local/global/camera, tải–hủy lặp và thay cửa gần nhân vật. Model hiện tại chưa chứng minh atomicity của backend.

</details>

## 15. Câu hỏi tự kiểm tra

Trả lời trước khi mở phần đối chiếu:

1. Tại sao số ô room không giảm khi đặt một blocked bên trong nó?
2. Lý do nào khiến hai phòng chạm cạnh bị từ chối trong schema này?
3. Vì sao `rooms` gốc có thể sort nhưng `door.rooms` không thể tùy ý sort?
4. Một cửa có hai đầu không bị chặn đã đủ chứng minh người chơi đến được cửa chưa?
5. Tại sao `Object.freeze` của một Map không phải cam kết Map chỉ đọc?
6. JSON đã parse thành công có bảo đảm không từng tồn tại khóa trùng trong văn bản không?
7. State được serialize rồi parse lại có dùng trực tiếp được trong chương trình không?
8. BFS nối start–goal khi tất cả cửa mở chứng minh được gì, và không chứng minh được gì?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Ownership và traversability là hai quan hệ riêng. Blocked thay khả năng đứng vào ô, không đổi hình chữ nhật sở hữu.
2. Các bước đi bốn hướng chỉ kiểm tra ô. Nếu hai room khác nhau có sàn kề cạnh, xuất hiện kết nối liên phòng không qua cửa. Schema v1 cấm để giữ đồ thị kết nối tường minh.
3. Danh sách rooms là tập bản ghi định danh không phụ thuộc thứ tự tác giả. Hai đầu cửa là cặp có vị trí âm/dương gắn với axis; đổi thứ tự đổi hợp đồng.
4. Chưa. Blocked sâu trong phòng có thể chia vùng đi được. Cần kiểm tra một điểm hoặc toàn bộ state space theo mục tiêu kiểm chứng.
5. Freeze chỉ ngăn một số thay đổi thuộc tính của object; Map có thao tác nội bộ. Giữ cache kín hoặc cung cấp wrapper/API chỉ đọc thực sự.
6. Không. JSON.parse đã chọn giá trị khi khóa bị lặp; object sau đó không còn lịch sử của khóa trùng. Muốn từ chối phải làm ở parser thích hợp.
7. Không. WeakSet chỉ nhận chính object state đã tạo bởi compiled instance. Tầng nhập save phải kiểm tra rồi gọi makeState của instance hiện tại.
8. Nó chứng minh tồn tại đường bốn hướng giữa hai ô cho snapshot đó, dưới các giả định ô của mô hình. Không chứng minh cửa có thể mở, collider vừa, mọi trạng thái đều thoát được, người chơi nhận ra lối đi hoặc engine áp dụng đúng.

</details>

## 16. Checklist nghiệm thu

Checklist dùng cho chính sản phẩm của bạn:

- [ ] Đã ghi rõ trục, gốc, đơn vị ô và giới hạn kích thước.
- [ ] Công thức index có kiểm tra từng tọa độ trước khi tính.
- [ ] Room rectangle nửa mở và ownership có đúng một nguồn chân lý.
- [ ] Cửa có kiểu biểu diễn, thứ tự hai đầu và quy tắc tiếp cận rõ ràng.
- [ ] Blocked tĩnh không bị dùng để chứa occupancy động.
- [ ] Validator có ca ID trùng, tham chiếu hỏng, phòng chồng/chạm cạnh và cửa sai.
- [ ] Phân biệt được compile PASS với kiểm tra đường đi hoặc hoàn thành PASS.
- [ ] Biểu diễn chuẩn hóa không sort các array có thứ tự ý nghĩa.
- [ ] State không sửa thiết kế và không bị dùng lẫn compiled instance.
- [ ] Palette thiếu được báo trước khi xóa cảnh đang dùng.
- [ ] Adapter có ca kiểm trục bất đối xứng, ngoài biên và lỗi backend.
- [ ] Chưa ghi “đã kiểm tra trong engine” nếu mới chạy chương trình và ASCII.
- [ ] Các giới hạn parse, đầu vào, bộ nhớ và version được đặt ở đúng tầng.
- [ ] Có kế hoạch kiểm collider, input, navigation và vòng đời trong bản build đích.

## 17. Tài liệu tham khảo

Các nguồn sau được tra cứu khi biên soạn. Schema, nhà kính 9×5, số đo, chương trình và bài tập là mô hình của bài, không phải ví dụ sao chép hoặc định dạng do các nguồn bảo đảm.

1. [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): cú pháp và các lưu ý tương tác JSON; không thay cho kiểm tra ngữ nghĩa phòng/cửa.
2. [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785): tham khảo khi cần chuẩn canonical tổng quát; canonicalText của bài không tuyên bố là triển khai JCS.
3. [ECMAScript — Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger): hợp đồng số nguyên an toàn dùng ở biên dữ liệu.
4. [Godot 4.5 — Using TileMaps](https://docs.godotengine.org/en/4.5/tutorials/2d/using_tilemaps.html): layer tile và các lớp hiển thị, va chạm, điều hướng để tích hợp sau.
5. [Godot 4.5 — TileMapLayer](https://docs.godotengine.org/en/4.5/classes/class_tilemaplayer.html): map/local conversion, định danh tile và thời điểm cập nhật; phải đọc theo phiên bản engine đích.
6. [Tiled — JSON Map Format](https://doc.mapeditor.org/en/stable/reference/json-map-format/): phân biệt map, layer, object, tọa độ và dữ liệu tile; đường stable có thể đổi theo phiên bản.
