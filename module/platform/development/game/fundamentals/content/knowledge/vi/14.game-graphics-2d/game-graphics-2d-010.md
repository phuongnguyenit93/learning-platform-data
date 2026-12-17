# Tối ưu vùng nhìn thấy và số đối tượng hiển thị

> **Trọng tâm bài học:** tạo danh sách vẽ 2D bằng vùng nhìn camera và hộp bao hình ảnh, rồi giảm số ứng viên bằng lưới không gian mà không bỏ sót hình hoặc đổi thứ tự che phủ. **Nguyên tắc cốt lõi:** ưu tiên tính đúng đắn theo cùng hệ tọa độ và cùng pose render, tách culling khỏi mô phỏng, và chỉ giữ tối ưu khi phép đo tổng chi phí cho thấy có lợi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt đối tượng tồn tại trong thế giới, đối tượng cần mô phỏng, ứng viên hiển thị và đối tượng được giữ trong danh sách vẽ.
- Tính vùng nhìn trong tọa độ thế giới từ camera trực giao 2D có tịnh tiến và zoom.
- Dùng hộp bao bảo thủ để không loại nhầm sprite xoay, lật hoặc có phần hiệu ứng tràn ra ngoài ảnh gốc.
- So sánh cách quét toàn bộ với cách truy vấn lưới không gian, bao gồm chi phí cập nhật và khử trùng lặp.
- Giữ thứ tự vẽ xác định sau khi lọc, thay vì vô tình đổi quan hệ che phủ.
- Đo các chỉ số phù hợp và kiểm tra cả hiệu năng lẫn tính đúng đắn trước khi áp dụng tối ưu.

## 1. Bối cảnh và kiến thức cần có

Một màn chơi có hàng nghìn cây, viên gạch và nhân vật không có nghĩa mọi đối tượng đều cần được gửi đi vẽ ở mỗi khung hình. Camera chỉ quan sát một phần thế giới. Nếu danh sách vẽ được tạo từ phần liên quan đó, trò chơi có thể giảm công việc chuẩn bị lệnh, sắp xếp và kết xuất mà vẫn giữ nguyên trải nghiệm.

Điểm khó không nằm ở câu lệnh “bỏ qua vật ngoài màn hình”, mà ở việc xác định **ngoài** theo đúng hệ tọa độ, đúng kích thước hình ảnh và đúng thời điểm. Một ngọn cây có gốc nằm ngoài màn hình vẫn có thể vươn vào vùng nhìn. Một nhân vật ngoài camera vẫn có thể phải tiếp tục đi lại, va chạm hoặc tham gia trạng thái nhiều người chơi.

Bài này xây dựng một bộ lọc vùng nhìn 2D từ nguyên lý đến chương trình JavaScript chạy độc lập. Chương trình tạo danh sách đối tượng cần vẽ, chưa gọi Canvas, WebGL hay một engine cụ thể. Vì vậy, kết quả kiểm tra của nó chứng minh tính nhất quán của thuật toán lọc theo hộp bao, **không chứng minh FPS hoặc số draw call trên GPU**.

Bạn nên biết vòng lặp cập nhật–vẽ, tọa độ thế giới và màn hình, phép biến đổi sprite, mảng và `Map` trong JavaScript. Không cần hiểu shader để chạy ví dụ.

### Phạm vi của ví dụ chính

| Thành phần | Quy ước trong bài |
|---|---|
| Thế giới | Mặt phẳng 2D, trục X sang phải, trục Y xuống dưới |
| Đơn vị vị trí | Đơn vị thế giới, ký hiệu `wu` |
| Camera | Tâm `(x, y)`, không xoay, zoom dương |
| Viewport | Kích thước theo pixel logic, không phải kích thước bộ đệm nhân DPR |
| Sprite | Hình chữ nhật, neo ở tâm, có xoay và scale độc lập hai trục |
| Hiệu ứng | Được bao bởi một khoảng đệm không âm tính bằng `wu` |
| Giao nhau | Hai hộp chạm biên vẫn được giữ lại, một lựa chọn bảo thủ |
| Mô phỏng | Tách biệt với danh sách vẽ |

Những quy ước này là hợp đồng của mã mẫu. Camera xoay, shear, cây transform lồng nhau và nhiều viewport được bàn ở mức mở rộng, không được ngầm coi là đã triển khai.

## 2. Đếm đúng đối tượng trước khi tối ưu

Hãy xét một khu vườn 2D có 5.000 vật trang trí và nhân vật. Có thể có nhiều con số khác nhau cùng được gọi mơ hồ là “số đối tượng”:

| Tập hợp | Ý nghĩa | Có nhất thiết bằng số lệnh GPU không? |
|---|---|---|
| Đối tượng thế giới | Tất cả bản ghi còn tồn tại trong màn chơi | Không |
| Đối tượng mô phỏng | Những bản ghi cần cập nhật theo luật trò chơi | Không |
| Render item | Mô tả một phần hình ảnh có thể được vẽ | Không |
| Ứng viên vùng nhìn | Render item được bước truy vấn thô tìm thấy | Không |
| Render item được giữ | Qua kiểm tra hộp bao với vùng nhìn | Không |
| Lệnh gửi renderer | Các lệnh vẽ sau xử lý thứ tự, vật liệu, batch | Không nhất thiết một–một |
| Pixel/fragment xử lý | Công việc ở mức vùng ảnh và GPU | Không suy ra chỉ từ số item |

Một nhân vật có thể sinh nhiều render item: thân, bóng, biểu tượng và tên. Ngược lại, hàng trăm tile cùng vật liệu có thể được engine gộp thành ít lệnh hơn. Giảm từ 5.000 xuống 50 render item không tự động có nghĩa draw call giảm đúng 100 lần.

Ba việc dễ bị nhầm:

1. **View culling:** không đưa phần hình ảnh chắc chắn ngoài vùng quan sát vào đường vẽ hiện tại.
2. **Clipping:** giới hạn phần ảnh được ghi trong một vùng. Renderer vẫn có thể nhận lệnh và thực hiện một phần công việc trước khi cắt.
3. **Simulation sleeping:** giảm hoặc tạm ngừng mô phỏng theo một chính sách của gameplay. Đây là quyết định khác, có hậu quả đối với luật chơi.

Nếu camera rời xa một băng chuyền, bạn thường chỉ muốn ngừng vẽ nó, không muốn vật phẩm trên đó ngừng di chuyển. Trong trò chơi nhiều người, camera của một người chơi càng không nên quyết định trạng thái thế giới chung.

> Bất biến đầu tiên: thay đổi camera không được tự ý thay đổi kết quả mô phỏng. Danh sách vẽ là dữ liệu dẫn xuất từ trạng thái, không phải nguồn sự thật của gameplay.

## 3. Định nghĩa “nhìn thấy” theo mục tiêu thực tế

Trong bài này, một item “được giữ” khi hộp bao của nó giao với vùng nhìn mở rộng. Điều đó **không đồng nghĩa** người chơi chắc chắn thấy một pixel của item:

- Sprite có thể có vùng ảnh trong suốt.
- Hộp AABB của sprite xoay chứa những góc trống.
- Item có thể bị vật khác che hoàn toàn.
- Khoảng đệm vùng nhìn chủ động giữ cả một số item ngoài màn hình.

Đó là những **dương tính giả được chấp nhận**: giữ thừa một ít để phép kiểm tra rẻ và an toàn. Ngược lại, **âm tính giả** là lỗi hình ảnh: item đáng lẽ góp ảnh vào khung hình nhưng bị loại.

Mục tiêu thông thường của bước lọc thô là:

> Nếu một item có thể góp hình ảnh vào viewport theo hợp đồng đã đặt, nó phải còn trong danh sách ứng viên hoặc danh sách giữ lại.

Không nên cố tìm “tập pixel thật sự nhìn thấy” bằng một thuật toán CPU đắt hơn chính phần vẽ được tiết kiệm. Với nền trong suốt, vật liệu đặc biệt, đèn và bóng, khái niệm “góp hình ảnh” còn rộng hơn một hình chữ nhật màu thông thường. Hãy xác định rõ loại render item mà bộ lọc hỗ trợ.

### Nhiều camera và nhiều lớp

Một item ngoài camera chính có thể vẫn xuất hiện trên minimap. Khi đó có hai danh sách cho hai lượt vẽ. Không ghi một cờ `visible = false` toàn cục chỉ vì item trượt kiểm tra của camera đầu tiên.

UI cố định trên màn hình thuộc hệ tọa độ giao diện. Lớp núi parallax có phép biến đổi camera riêng. Chúng cần đi qua bộ lọc đúng không gian của mình hoặc một chính sách hiển thị riêng, không dùng máy móc vùng nhìn thế giới của lớp gameplay.

## 4. Đưa viewport về cùng hệ tọa độ với đối tượng

Với camera không xoay, đặt:

- Tâm camera trong thế giới là `(cx, cy)`.
- Kích thước viewport logic là `W × H`.
- Zoom `z` có đơn vị pixel logic trên một đơn vị thế giới, với `z > 0`.

Phép đổi tọa độ đơn giản là:

```text
screenX = (worldX - cx) × z + W / 2
screenY = (worldY - cy) × z + H / 2
```

Suy ra nửa kích thước vùng nhìn trong thế giới:

```text
halfWidthWorld  = W / (2 × z)
halfHeightWorld = H / (2 × z)

minX = cx - halfWidthWorld
maxX = cx + halfWidthWorld
minY = cy - halfHeightWorld
maxY = cy + halfHeightWorld
```

Đừng so sánh `worldX` trực tiếp với `W`: một đại lượng là vị trí trong thế giới, đại lượng còn lại là kích thước màn hình.

### Ví dụ có số cụ thể

Camera ở `(1000, 500)`, viewport `800 × 450`, zoom `2`:

- Nửa chiều rộng thế giới là `200 wu`.
- Nửa chiều cao thế giới là `112,5 wu`.
- Vùng nhìn là X từ `800` đến `1200`, Y từ `387,5` đến `612,5`.

Nếu muốn giữ thêm `16` pixel logic quanh màn hình, khoảng đệm thế giới là `16 / 2 = 8 wu`. Vùng truy vấn mở rộng thành X `[792, 1208]`, Y `[379,5, 620,5]`.

Khi zoom giảm, camera nhìn được nhiều thế giới hơn; nếu quên chia cho zoom, sprite sẽ mất hoặc xuất hiện sai ở mép màn hình.

### DPR và kích thước logic

Nếu một canvas có kích thước CSS `800 × 450`, còn bộ đệm có kích thước `1600 × 900` do DPR bằng 2, camera trong quy ước này vẫn dùng `800 × 450`. Nhân thêm DPR vào công thức sẽ vô tình làm vùng nhìn lớn gấp đôi mỗi chiều. Bạn có thể dùng pixel bộ đệm, nhưng khi đó zoom và mọi phép đổi liên quan phải tuân theo cùng đơn vị.

### Khi camera xoay

Không thể dùng nguyên công thức hình chữ nhật song song trục ở trên cho vùng nhìn chính xác của camera xoay. Một cách mở rộng là:

1. Lấy bốn góc viewport.
2. Áp dụng nghịch đảo phép biến đổi camera lên từng góc.
3. Lấy AABB của bốn điểm trong thế giới làm vùng truy vấn bảo thủ.
4. Nếu cần, kiểm tra tiếp giao nhau giữa hình chữ nhật xoay và hộp vật thể.

Bước 3 giữ thừa ở các góc nhưng không được làm vùng truy vấn nhỏ hơn đa giác nhìn thật. Camera trong chương trình chính không có thuộc tính xoay để tránh hứa hỗ trợ khi chưa triển khai.

## 5. Hộp bao phải bao phần ảnh, không chỉ điểm đặt

Một kiểm tra kiểu `cameraMinX <= object.x && object.x <= cameraMaxX` chỉ xét điểm neo. Nó sai với sprite lớn, sprite có neo lệch và hiệu ứng kéo dài.

Ta dùng **AABB**, hộp chữ nhật song song hai trục, gồm `minX`, `minY`, `maxX`, `maxY`. Với sprite neo tâm:

```text
u = abs(width × scaleX) / 2
v = abs(height × scaleY) / 2

extentX = abs(cos(rotation)) × u + abs(sin(rotation)) × v
extentY = abs(sin(rotation)) × u + abs(cos(rotation)) × v
```

Hộp ảnh trước khoảng đệm là:

```text
[x - extentX, x + extentX] × [y - extentY, y + extentY]
```

Công thức đến từ việc biến đổi bốn góc hình chữ nhật rồi lấy giá trị nhỏ nhất/lớn nhất. Dùng trị tuyệt đối làm scale âm, tức lật ảnh, không tạo ra chiều rộng âm. Cộng thêm `pad` ở bốn phía nếu hiệu ứng đã được bảo đảm nằm trong khoảng đó.

Ví dụ: ảnh `200 × 50 wu`, scale bằng 1, xoay 90 độ. Khi đó nửa kích thước AABB xấp xỉ `25 × 100 wu`, không phải `100 × 25 wu`. Giữ hộp chưa xoay có thể cắt mất đầu sprite.

### Những trường hợp cần hợp đồng bổ sung

- **Neo không ở tâm:** biến đổi bốn góc tính theo neo thật; không dùng nhầm công thức tâm.
- **Transform cha:** lấy phép biến đổi tổng hợp, bao gồm scale và rotation của cha. Scale không đều kết hợp rotation có thể tạo shear, vượt khỏi mô hình đơn giản trên.
- **Animation đổi kích thước:** cập nhật hộp theo frame hiện tại, hoặc dùng hộp hợp của toàn bộ các frame nếu muốn giảm tính toán.
- **Bóng, viền, glow:** hộp hình ảnh phải bao cả phần tràn. Collider vật lý thường không đủ để làm render bounds.
- **Vệt chuyển động và hạt:** hộp cần bao toàn bộ phần còn được vẽ, không chỉ vị trí nguồn phát.
- **Nội suy render:** tính hộp theo pose được dùng để vẽ, hoặc dùng hộp bao cả khoảng nội suy liên quan. Không lấy pose mô phỏng cũ nhưng vẽ pose mới ngoài hộp.

Khoảng đệm có hai vai trò khác nhau:

| Loại đệm | Gắn với | Mục đích |
|---|---|---|
| Đệm hình ảnh `pad` | Từng item | Bao phần hiệu ứng thực sự có thể được vẽ |
| Đệm camera `marginPx` | Mỗi lượt truy vấn | Giữ sớm một vùng ngoài viewport, giảm bật/tắt sát mép |

Không dùng `marginPx` tùy ý để che một lỗi bounds có thể lớn hơn khoảng đệm. Khi bounds đúng, margin có thể bằng 0 mà vẫn không làm mất hình ảnh đáng lẽ xuất hiện.

## 6. Kiểm tra giao nhau và chính sách biên

Hai AABB không giao nhau nếu một hộp nằm hoàn toàn về một phía của hộp kia. Với quy ước chạm biên được giữ:

```text
intersects(A, B) =
    A.minX <= B.maxX AND A.maxX >= B.minX AND
    A.minY <= B.maxY AND A.maxY >= B.minY
```

Ví dụ vùng nhìn X `[-100, 100]`, sprite có X `[100, 140]`: chúng chỉ chạm tại `100`, nhưng bộ lọc vẫn giữ sprite. Có thể renderer cuối cùng không ghi pixel nào ở trường hợp chính xác đó. Chi phí giữ thừa một trường hợp biên thường dễ chấp nhận hơn việc mất một viền nhỏ do khác biệt làm tròn.

Điều quan trọng là dùng quy ước nhất quán giữa bước lập chỉ mục và bước lọc. Nếu chỉ mục coi cạnh phải là loại trừ nhưng bộ lọc coi cạnh phải là bao gồm, những ca chạm biên phải được xử lý cẩn thận để không bỏ sót.

NaN, vô cực, zoom bằng 0 hoặc kích thước âm không phải là “vật ngoài màn hình”. Chúng là dữ liệu không hợp lệ. Ví dụ chính từ chối đầu vào như vậy thay vì âm thầm trả danh sách rỗng khiến lỗi khó phát hiện.

## 7. Từ quét toàn bộ đến lưới không gian

### 7.1. Quét toàn bộ là mốc đúng đắn tốt

Cách đầu tiên:

1. Tạo bounds cho toàn bộ `N` render item.
2. Kiểm tra từng bounds với vùng nhìn.
3. Giữ item giao nhau.
4. Sắp xếp những item được giữ theo quy tắc vẽ.

Bước kiểm tra có độ phức tạp `O(N)`, nhưng đơn giản và thường đủ tốt cho cảnh nhỏ. Nó cũng là **mốc đối chiếu** để kiểm tra thuật toán tối ưu. Đừng xóa nó ngay sau khi thêm chỉ mục không gian.

### 7.2. Lưới đều

Chia thế giới thành các ô cạnh `S`. Một điểm nằm trong ô:

```text
cellX = floor(worldX / S)
cellY = floor(worldY / S)
```

Phải dùng `floor`, không cắt bỏ phần thập phân về 0. Với `S = 64`, tọa độ `-1` thuộc ô `-1`, còn `+1` thuộc ô `0`.

Mỗi item được thêm vào **tất cả ô mà bounds của nó đi qua**. Khi truy vấn, chỉ đọc những ô vùng nhìn chạm tới, hợp các item ứng viên rồi kiểm tra AABB một lần cho mỗi item.

```mermaid
flowchart TD
    A["Trạng thái thế giới và pose render"] --> B["Snapshot bounds cùng thời điểm"]
    B --> C["Chỉ mục lưới theo bounds"]
    D["Camera và viewport"] --> E["Vùng nhìn thế giới có margin"]
    C --> F["Đọc các ô giao vùng nhìn"]
    E --> F
    F --> G["Khử item trùng theo ID"]
    G --> H["Kiểm tra giao AABB"]
    H --> I["Sắp thứ tự vẽ xác định"]
    I --> J["Danh sách gửi renderer"]
```

Nếu vật lớn nằm qua 10 ô, truy vấn có thể đọc nó 10 lần. Không khử trùng sẽ vẽ chồng cùng item, làm sai cả hình ảnh trong suốt lẫn số liệu đo.

### 7.3. Vì sao không được chỉ lập chỉ mục theo tâm?

Giả sử camera nhìn X `[-100, 100]`, một tán cây có tâm `1000`, rộng `2020`. Tán cây trải từ `-10` đến `2010`, rõ ràng giao camera. Nếu chỉ lưu cây trong ô chứa tâm, camera sẽ không đọc được nó. Lưu theo toàn bounds giải quyết vấn đề này.

Một thiết kế khác có thể lưu theo tâm rồi mở rộng truy vấn bằng kích thước tối đa đã biết. Nó chỉ đúng khi giới hạn kích thước được duy trì chặt chẽ. Mã trong bài chọn cách dễ chứng minh hơn: mỗi item hiện diện trong mọi ô bị bounds chiếm.

### 7.4. Lập luận không bỏ sót trong mô hình này

Nếu bounds của item giao vùng nhìn, tồn tại ít nhất một điểm chung. Điểm chung thuộc một ô của lưới theo cùng phép chia `floor`. Vì cả item và vùng nhìn đều duyệt các ô bao gồm các biên, ô đó được lưu và được truy vấn. Item xuất hiện trong ứng viên; phép giao AABB sau đó sẽ giữ nó.

Lập luận phụ thuộc vào các điều kiện: bounds đúng, không bỏ ô, chỉ mục không lỗi thời, cùng hệ tọa độ, ID duy nhất và quy ước biên thống nhất. “Dùng spatial grid” tự nó chưa bảo đảm tính đúng đắn.

### 7.5. Không có kích thước ô tối ưu cho mọi cảnh

- Ô quá nhỏ: vật đi qua nhiều ô, chi phí thêm/xóa và khử trùng tăng.
- Ô quá lớn: camera đọc nhiều vật xa viewport, số ứng viên tăng.
- Vật rất lớn: có thể chiếm quá nhiều ô; cân nhắc danh sách riêng cho vật lớn hoặc cấu trúc phân cấp.
- Cảnh rất dày trong một vùng: lưới ít giúp vì phần lớn item thật sự gần camera.
- Hầu hết vật đều di chuyển: chi phí cập nhật chỉ mục có thể triệt tiêu lợi ích truy vấn.

Với tilemap, chunk là một lựa chọn tự nhiên: kiểm tra bounds của chunk trước, rồi xử lý tile bên trong nếu cần. Một chunk toàn bản đồ làm lọc quá thô; một chunk cho mỗi tile lại có thể khiến việc quản lý đắt hơn.

## 8. Lọc không được làm sai thứ tự vẽ

Giả sử trò chơi đã định nghĩa khóa vẽ là `(layer, order, id)`:

- `layer`: nhóm trước/sau lớn.
- `order`: thứ tự trong nhóm, có thể do luật sắp xếp theo Y sinh ra.
- `id`: khóa phụ ổn định để phá hòa.

Sau khi khử trùng và lọc, cần tạo danh sách theo khóa đó. Thứ tự duyệt `Map` của các ô phụ thuộc hướng camera đi qua lưới, không phải quan hệ che phủ mong muốn.

Không tự sắp toàn bộ sprite trong suốt theo texture chỉ để tạo batch lớn hơn. Hai sprite alpha đổi thứ tự có thể tạo ảnh khác. Batching, culling và sắp thứ tự liên quan với nhau nhưng phải phục vụ cùng một hợp đồng hình ảnh.

Nếu render list gốc đã được sắp chính xác và bạn chỉ quét lọc tuyến tính, giữ thứ tự sẵn có có thể rẻ hơn sắp lại. Ví dụ lưới bên dưới phải sắp kết quả vì nguồn ứng viên không còn theo render order. Đây là lựa chọn của kiến trúc, không phải yêu cầu phải sort mọi frame trong mọi engine.

## 9. Ví dụ hoàn chỉnh — bộ lọc khu vườn 5.000 item

**Kịch bản đầu–cuối:** cảnh khu vườn có 5.000 sprite chữ nhật neo tâm, sinh xác định với seed `0x12345678`, tọa độ X trong `[-10000, 10000)`, Y trong `[-6000, 6000)`. Dữ liệu nguồn chứa vị trí, kích thước, scale, rotation, khoảng tràn và khóa vẽ; đầu ra là render list theo `(layer, order, id)` cùng các bộ đếm để đối chiếu. Cảnh tĩnh dùng ô cạnh `128 wu`; camera mẫu ở `(0, 0)`, viewport `800 × 450`, zoom `1`, margin `16` pixel logic.

Ba quyết định thiết kế quan trọng:

1. **Snapshot bất biến thay vì sửa world khi lọc:** bounds, index và baseline đọc cùng trạng thái, còn gameplay không chịu tác dụng phụ từ camera. Khi vật di chuyển, phải tạo snapshot/index mới hoặc có cơ chế cập nhật gia tăng tương đương.
2. **Lập chỉ mục toàn bounds, không chỉ điểm tâm:** cách này giữ được tán cây lớn và phần hiệu ứng ở mép màn hình. Đổi lại, một item có nhiều tham chiếu; khử trùng theo ID là bước bắt buộc trước khi tạo render list.
3. **So toàn dãy ID đã sắp với quét toàn bộ:** vừa phát hiện khác tập item vừa phát hiện khác thứ tự che phủ. Các bộ đếm tách khỏi thời gian để không biến một lần giảm ứng viên thành lời hứa tăng FPS.

Nhánh biên được xử lý có chủ ý: sprite chạm cạnh camera vẫn được giữ; sprite tâm ngoài nhưng bounds giao camera vẫn là ứng viên. Zoom bằng 0, ID trùng hoặc vùng duyệt vượt `MAX_CELLS` bị từ chối bằng lỗi rõ ràng, không bị coi như một cảnh rỗng. Các assertion bên dưới kiểm tra trực tiếp những điều kiện đó.

### 9.1. Cách chạy và điều chương trình kiểm tra

Lưu khối JavaScript dưới đây thành `culling-demo.cjs` rồi chạy bằng Node.js có hỗ trợ các API chuẩn được dùng:

```sh
node culling-demo.cjs
```

Không cần cài package hoặc tải ảnh. Chương trình:

1. Tạo snapshot render tách khỏi dữ liệu mô phỏng đầu vào.
2. Tạo lưới từ toàn bộ bounds trong snapshot.
3. Truy vấn rồi đối chiếu **danh sách ID có thứ tự** với cách quét toàn bộ.
4. Thử các ca biên: tâm ngoài màn hình, xoay, hiệu ứng, tọa độ âm, zoom, dữ liệu lỗi và snapshot cũ.
5. Tạo 5.000 sprite xác định bằng bộ sinh số giả ngẫu nhiên có seed.
6. Đối chiếu trên 160 camera, sau đó in số ứng viên của một camera mẫu.

Trong mã, một giới hạn 50.000 ô cho mỗi bounds hoặc vùng truy vấn chủ động ngăn ví dụ duyệt lưới vô hạn vì dữ liệu quá lớn. Đây là rào chắn của bản học tập, không phải cơ chế tự xử lý mọi thế giới. Một ứng dụng thật cần chia chunk, nhánh xử lý vật lớn hoặc fallback phù hợp thay vì giấu lỗi.

```javascript
"use strict";

const assert = require("node:assert/strict");

const MAX_CELLS = 50000;
let checks = 0;

function check(condition, message) {
  assert.ok(condition, message);
  checks += 1;
}

function sameIDs(actual, expected, message) {
  assert.deepEqual(actual.map(item => item.id),
                   expected.map(item => item.id), message);
  checks += 1;
}

function mustThrow(fn, message) {
  assert.throws(fn, undefined, message);
  checks += 1;
}

function finiteValues(values, label) {
  if (!values.every(Number.isFinite)) {
    throw new TypeError(`${label}: all numbers must be finite`);
  }
}

function validateBox(box) {
  finiteValues([box.minX, box.minY, box.maxX, box.maxY], "box");
  if (box.minX > box.maxX || box.minY > box.maxY) {
    throw new RangeError("box: reversed interval");
  }
}

function sprite(id, x, y, options = {}) {
  return {
    id, x, y, w: 20, h: 20, sx: 1, sy: 1,
    rotation: 0, pad: 0, layer: 1, order: 0,
    ...options
  };
}

function worldBounds(item) {
  const { x, y, w, h, sx, sy, rotation, pad } = item;
  finiteValues([x, y, w, h, sx, sy, rotation, pad], "sprite");
  if (w <= 0 || h <= 0 || sx === 0 || sy === 0 || pad < 0) {
    throw new RangeError("sprite: invalid size, scale or padding");
  }
  const u = Math.abs(w * sx) / 2;
  const v = Math.abs(h * sy) / 2;
  const c = Math.abs(Math.cos(rotation));
  const s = Math.abs(Math.sin(rotation));
  const ex = c * u + s * v + pad;
  const ey = s * u + c * v + pad;
  const box = {
    minX: x - ex, maxX: x + ex,
    minY: y - ey, maxY: y + ey
  };
  validateBox(box);
  return Object.freeze(box);
}

function makeSnapshot(world) {
  const usedIDs = new Set();
  const items = world.map(source => {
    if (!Number.isSafeInteger(source.id) || source.id < 0 ||
        usedIDs.has(source.id)) {
      throw new TypeError("id must be unique, nonnegative and safe integer");
    }
    if (!Number.isSafeInteger(source.layer) ||
        !Number.isSafeInteger(source.order)) {
      throw new TypeError("layer/order must be safe integers");
    }
    usedIDs.add(source.id);
    return Object.freeze({
      id: source.id,
      layer: source.layer,
      order: source.order,
      bounds: worldBounds(source)
    });
  });
  return Object.freeze(items);
}

function cameraView(camera, marginPx = 0) {
  const { x, y, width, height, zoom } = camera;
  finiteValues([x, y, width, height, zoom, marginPx], "camera");
  if (width <= 0 || height <= 0 || zoom <= 0 || marginPx < 0) {
    throw new RangeError("camera: invalid viewport, zoom or margin");
  }
  const hx = (width / 2 + marginPx) / zoom;
  const hy = (height / 2 + marginPx) / zoom;
  const box = {
    minX: x - hx, maxX: x + hx,
    minY: y - hy, maxY: y + hy
  };
  validateBox(box);
  return box;
}

function intersects(a, b) {
  return a.minX <= b.maxX && a.maxX >= b.minX &&
         a.minY <= b.maxY && a.maxY >= b.minY;
}

function drawOrder(a, b) {
  return a.layer - b.layer || a.order - b.order || a.id - b.id;
}

function bruteForce(items, view) {
  return items.filter(item => intersects(item.bounds, view)).sort(drawOrder);
}

function cellRange(box, cellSize) {
  validateBox(box);
  if (!Number.isFinite(cellSize) || cellSize <= 0) {
    throw new RangeError("cellSize must be finite and positive");
  }
  const x0 = Math.floor(box.minX / cellSize);
  const x1 = Math.floor(box.maxX / cellSize);
  const y0 = Math.floor(box.minY / cellSize);
  const y1 = Math.floor(box.maxY / cellSize);
  const values = [x0, x1, y0, y1];
  const count = (x1 - x0 + 1) * (y1 - y0 + 1);
  if (!values.every(Number.isSafeInteger) ||
      !Number.isSafeInteger(count) || count > MAX_CELLS) {
    throw new RangeError("cell range exceeds demo safety limit");
  }
  return { x0, x1, y0, y1, count };
}

function* cellKeys(range) {
  for (let cy = range.y0; cy <= range.y1; cy += 1) {
    for (let cx = range.x0; cx <= range.x1; cx += 1) {
      yield `${cx},${cy}`;
    }
  }
}

function buildGrid(items, cellSize) {
  // Validate the size even if the snapshot contains no items.
  cellRange({ minX: 0, maxX: 0, minY: 0, maxY: 0 }, cellSize);
  const buckets = new Map();
  let storedReferences = 0;
  for (const item of items) {
    const range = cellRange(item.bounds, cellSize);
    for (const key of cellKeys(range)) {
      if (!buckets.has(key)) buckets.set(key, []);
      buckets.get(key).push(item);
      storedReferences += 1;
    }
  }
  return { cellSize, buckets, storedReferences };
}

function queryGrid(grid, view) {
  const range = cellRange(view, grid.cellSize);
  const unique = new Map();
  let bucketReferences = 0;
  for (const key of cellKeys(range)) {
    const bucket = grid.buckets.get(key);
    if (!bucket) continue;
    for (const item of bucket) {
      bucketReferences += 1;
      unique.set(item.id, item);
    }
  }
  const candidates = [...unique.values()];
  const visible = candidates
    .filter(item => intersects(item.bounds, view))
    .sort(drawOrder);
  return {
    visible,
    cellsVisited: range.count,
    bucketReferences,
    candidates: candidates.length
  };
}

// Hand-written cases: center outside, effect pad, touching and rotation.
const smallCamera = { x: 0, y: 0, width: 200, height: 100, zoom: 1 };
const smallView = cameraView(smallCamera);
const handWorld = [
  sprite(1, 0, 0, { order: 3 }),
  sprite(2, 1000, 0, { w: 2020, h: 10, layer: 0 }),
  sprite(3, 160, 0),
  sprite(4, 111, 0, { w: 10, h: 10, pad: 7 }),
  sprite(5, 120, 0, { w: 40 }),
  sprite(6, 50, 100, { w: 100, h: 10, rotation: Math.PI / 2 }),
  sprite(7, -105, 0, { w: 10 }),
  sprite(8, 0, 1000)
];
const handSnapshot = makeSnapshot(handWorld);
const handGrid = buildGrid(handSnapshot, 64);
const handResult = queryGrid(handGrid, smallView);
sameIDs(handResult.visible, bruteForce(handSnapshot, smallView),
        "hand scene must match baseline");
assert.deepEqual(handResult.visible.map(item => item.id), [2, 4, 5, 6, 7, 1]);
checks += 1;
check(new Set(handResult.visible.map(item => item.id)).size ===
      handResult.visible.length, "no duplicate render items");
check(handResult.bucketReferences > handResult.candidates,
      "large objects should exercise deduplication");
check(Math.floor(-1 / 64) === -1, "negative coordinate uses floor");

const zoomed = cameraView({ ...smallCamera, zoom: 2 });
check(zoomed.minX === -50 && zoomed.maxX === 50,
      "zoom 2 halves world width");
const padded = cameraView({ ...smallCamera, zoom: 2 }, 16);
check(padded.minX === -58 && padded.maxX === 58,
      "camera margin is converted from logical pixels");
const flipped = worldBounds(sprite(9, 0, 0, { sx: -2, sy: 3 }));
check(flipped.minX === -20 && flipped.maxY === 30,
      "negative scale must not reverse bounds");

mustThrow(() => cameraView({ ...smallCamera, zoom: 0 }), "zero zoom");
mustThrow(() => cameraView({ ...smallCamera, width: 0 }), "zero viewport");
mustThrow(() => makeSnapshot([sprite(1, NaN, 0)]), "NaN coordinate");
mustThrow(() => makeSnapshot([sprite(1, 0, 0), sprite(1, 2, 2)]),
          "duplicate ID");
mustThrow(() => buildGrid([], 0), "zero cell size");
mustThrow(() => cellRange({ minX: 0, minY: 0, maxX: 1e9, maxY: 1e9 }, 1),
          "huge query must fail explicitly");

// A snapshot belongs to a particular state, not to all future frames.
const movingWorld = [sprite(20, 0, 0)];
const oldSnapshot = makeSnapshot(movingWorld);
const oldGrid = buildGrid(oldSnapshot, 64);
movingWorld[0].x = 500;
check(queryGrid(oldGrid, smallView).visible.length === 1,
      "old snapshot deliberately retains old position");
const freshSnapshot = makeSnapshot(movingWorld);
const freshGrid = buildGrid(freshSnapshot, 64);
check(queryGrid(freshGrid, smallView).visible.length === 0,
      "fresh index reflects the new position");
check(movingWorld[0].x === 500, "culling must not mutate simulation");

// Seeded workload: exactly reproducible without external assets.
let seed = 0x12345678;
function random01() {
  seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
  return seed / 4294967296;
}
const world = [];
for (let id = 0; id < 5000; id += 1) {
  world.push(sprite(id, random01() * 20000 - 10000,
                        random01() * 12000 - 6000, {
    w: 8 + random01() * 88,
    h: 8 + random01() * 88,
    sx: random01() < 0.5 ? -1 : 1,
    rotation: random01() * Math.PI * 2,
    pad: random01() * 12,
    layer: id % 3,
    order: Math.floor(random01() * 20)
  }));
}
const snapshot = makeSnapshot(world);
const grid = buildGrid(snapshot, 128);
for (let i = 0; i < 160; i += 1) {
  const camera = {
    x: random01() * 18000 - 9000,
    y: random01() * 10000 - 5000,
    width: 320 + random01() * 960,
    height: 180 + random01() * 540,
    zoom: 0.5 + random01() * 2
  };
  const view = cameraView(camera, 24);
  sameIDs(queryGrid(grid, view).visible, bruteForce(snapshot, view),
          `camera ${i}: grid and full scan must agree in order`);
}
const sampleView = cameraView({
  x: 0, y: 0, width: 800, height: 450, zoom: 1
}, 16);
const result = queryGrid(grid, sampleView);
sameIDs(result.visible, bruteForce(snapshot, sampleView), "sample camera");
console.log(`PASS: ${checks} checks`);
console.log(JSON.stringify({
  totalItems: snapshot.length,
  occupiedCells: grid.buckets.size,
  storedReferences: grid.storedReferences,
  cellsVisited: result.cellsVisited,
  bucketReferences: result.bucketReferences,
  uniqueCandidates: result.candidates,
  retainedItems: result.visible.length
}, null, 2));
```

### 9.2. Kết quả đầu ra và cách đọc dòng dữ liệu

Với nguyên khối mã trên, kết quả Node.js là:

```text
PASS: 178 checks
{
  "totalItems": 5000,
  "occupiedCells": 8744,
  "storedReferences": 13168,
  "cellsVisited": 32,
  "bucketReferences": 27,
  "uniqueCandidates": 14,
  "retainedItems": 11
}
```

Camera mẫu giữ 11 item sau khi đọc 27 tham chiếu và kiểm tra 14 ID độc nhất. Đây là kết quả của dữ liệu có seed và các quy ước trong bài, không phải ngưỡng hiệu năng chung cho mọi cảnh.

`makeSnapshot()` sao chép những dữ liệu cần cho việc lọc và đóng băng các bản ghi đó. Nếu dữ liệu mô phỏng thay đổi sau này, snapshot không tự cập nhật. Đây là chủ ý để việc lập lưới và kiểm tra baseline cùng đọc một trạng thái.

`worldBounds()` chỉ xử lý sprite chữ nhật neo tâm trong hợp đồng đã nêu. Nếu bạn đổi sang sprite neo ở chân, hãy thay hàm này trước khi tin kết quả lọc.

`buildGrid()` thêm tham chiếu một item vào mọi ô nó chiếm. `storedReferences` có thể lớn hơn số item rất nhiều. Không được nhầm số tham chiếu với số bản sao hình ảnh cần vẽ.

`queryGrid()` có ba con số khác nhau:

- `bucketReferences`: số lần gặp item khi đọc các bucket, gồm trùng.
- `candidates`: số ID khác nhau phải kiểm tra AABB.
- `visible.length`: số item được giữ sau kiểm tra AABB và sắp thứ tự.

Một tối ưu lưới tốt thường làm `candidates` thấp hơn `N` rõ rệt, nhưng nếu `bucketReferences` quá lớn thì việc khử trùng vẫn đắt. Hãy đo cả hai.

Các hàm kiểm tra không gắn thêm thời gian vào simulation và không dùng random không seed. Khi một camera gây sai khác, chỉ số camera trong thông báo giúp tái tạo ca lỗi với cùng đầu vào.

### 9.3. Ý nghĩa của phép đối chiếu

Phép kiểm tra không chỉ so số lượng. Hai danh sách cùng dài 12 vẫn có thể chứa ID khác nhau hoặc thứ tự sai. Chương trình so toàn bộ dãy ID sau sort, nên phát hiện được cả lỗi bỏ sót, giữ nhầm so với baseline và sai thứ tự trong mô hình AABB này.

Tuy nhiên, cả baseline và lưới cùng dùng `worldBounds()`. Nếu công thức bounds không khớp renderer thật, hai cách có thể cùng sai. Vì vậy, khi tích hợp phải có thêm kiểm tra độc lập bằng cách hiển thị bounds, chụp ảnh hoặc so hình bật/tắt culling. Kiểm tra thuật toán và kiểm tra hình ảnh bổ sung cho nhau, không thay thế nhau.

## 10. Tích hợp vào vòng lặp trò chơi

Một trình tự rõ ràng cho mỗi lượt render là:

1. Nhận đầu vào và cập nhật simulation theo quy tắc của trò chơi.
2. Tính pose dùng để vẽ, có thể qua nội suy giữa hai trạng thái simulation.
3. Cập nhật world transform và bounds của những item thay đổi.
4. Đồng bộ chỉ mục không gian theo đúng bounds đó.
5. Tính vùng nhìn cho từng camera và từng lớp có hệ tọa độ riêng.
6. Truy vấn ứng viên, khử trùng, kiểm tra cuối và giữ đúng thứ tự.
7. Tạo hoặc gửi lệnh cho renderer.
8. Ghi lại các chỉ số cần đo.

Đừng vừa query lưới vừa sửa vị trí item tùy kết quả query. Điều đó có thể làm snapshot, bounds và thứ tự không còn cùng thời điểm.

### Cảnh tĩnh và cảnh động

Trong mã mẫu, lưới của cảnh 5.000 item được xây một lần vì cảnh là tĩnh. Không được suy từ đây rằng game có thể xây lại toàn bộ chỉ mục miễn phí mỗi frame.

Một cách tổ chức thực tế:

| Nhóm | Cách quản lý có thể thử |
|---|---|
| Nền/tile trang trí tĩnh | Lập chỉ mục theo chunk lúc tải; cập nhật khi chunk đổi |
| Vật trang trí ít di chuyển | Lưới tĩnh hoặc cập nhật dirty theo sự kiện |
| Nhân vật/vật chuyển động | Lưới động hoặc quét một tập động nhỏ |
| Vật quá lớn | Danh sách riêng hoặc cấu trúc cấp cao hơn |
| UI cố định | Danh sách riêng theo viewport logic |

Kết quả cuối là hợp các nhánh theo ID, rồi áp dụng hợp đồng thứ tự vẽ. Đừng nối hai danh sách riêng và giả định chúng tự có thứ tự che phủ đúng.

Nếu cập nhật gia tăng, cần nhớ các ô cũ của item để xóa khỏi chúng trước khi thêm vào ô mới. Chỉ thêm ô mới mà quên xóa ô cũ khiến ứng viên tăng dần và giữ các tham chiếu lỗi thời. Nếu xóa item khỏi thế giới, phải dọn cả index và dữ liệu render liên quan.

### Hai camera không có nghĩa hai simulation

Bạn có thể dùng cùng snapshot và cùng lưới cho camera chính cùng minimap nếu chúng cùng không gian thế giới. Mỗi camera có vùng nhìn, kết quả query và danh sách vẽ riêng. Điều này không đòi hỏi chạy simulation hai lần.

Nếu một camera quan sát gần như toàn thế giới, truy vấn lưới của nó có thể không có lợi. Cho phép lựa chọn đường quét toàn bộ ở camera đó khi đo đạc xác nhận là tốt hơn.

## 11. Tối ưu số đối tượng đang hiển thị, không chỉ đối tượng ngoài màn hình

Culling ngoài vùng nhìn không giúp nhiều khi camera nhìn một quảng trường đặc kín đối tượng. Khi đó cần xem cấu trúc hình ảnh và thiết kế nội dung:

- **Chunk hoặc gộp hình tĩnh:** thay hàng nghìn mảnh nền không đổi bằng nhóm hợp lý. Đánh đổi là bounds thô hơn và chi phí cập nhật khi một phần nhóm thay đổi.
- **Mức chi tiết hình ảnh:** ở xa hoặc khi zoom nhỏ, có thể thay cụm trang trí bằng biểu diễn đơn giản hơn. Cần quy tắc chuyển đổi tránh bật hình đột ngột.
- **Giới hạn hiệu ứng trang trí:** đặt ngân sách hạt hoặc chi tiết không thiết yếu. Không loại những tín hiệu gameplay người chơi cần đọc.
- **Tái sử dụng kết quả tĩnh:** với Canvas, một số hình lặp có thể dựng trước; tách các lớp có tần suất thay đổi khác nhau cũng là hướng tối ưu. Đây là gợi ý từ [MDN về tối ưu Canvas](https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API/Tutorial/Optimizing_canvas), cần đo lại trên cảnh thật.
- **Giảm overdraw:** nhiều lớp lớn bán trong suốt có thể tốn công xử lý dù số item thấp. Đếm item không thay thế kiểm tra vùng pixel bị vẽ chồng.

Không áp dụng một ngân sách tùy ý theo kiểu “chỉ vẽ 100 vật đầu tiên”. Nếu phải giảm chi tiết, hãy định nghĩa thứ tự ưu tiên và điều kiện bảo toàn thông tin gameplay. Vật dẫn đường, ranh giới tương tác và tín hiệu nguy hiểm trong game cần chính sách khác bụi hoặc lá trang trí.

### Occlusion không phải view culling

Một căn nhà nằm trong viewport nhưng bị một bức tường khác che là vấn đề che khuất, không phải ngoài vùng nhìn. Trong 2D có thứ tự vẽ và alpha, suy luận vật nào che hoàn toàn vật nào dễ phức tạp hơn kiểm tra AABB với camera. Đừng đánh đồng hai loại tối ưu hoặc tự thêm thuật toán che khuất khi chưa có bằng chứng nó là nút thắt.

## 12. Đo để quyết định có giữ tối ưu hay không

Với mục tiêu 60 khung hình/giây, ngân sách tổng một frame xấp xỉ `1000 / 60 = 16,67 ms`. Không được cấp hết ngân sách đó cho render culling: gameplay, âm thanh, nhập liệu, vật lý và phần còn lại của kết xuất cũng cần thời gian.

Một bảng đo hữu ích:

| Nhóm số liệu | Cần ghi | Câu hỏi trả lời |
|---|---|---|
| Quy mô | Tổng item, số item động, số item thực sự trong view | Cảnh thuộc loại thưa hay dày? |
| Index | Số ô, số tham chiếu, thời gian xây/cập nhật | Chỉ mục có đắt hoặc phình bộ nhớ không? |
| Query | Số ô truy vấn, tham chiếu đọc, ứng viên độc nhất | Truy vấn có giảm công việc không? |
| Render list | Item giữ lại, thời gian lọc và sort | Có lợi ở bước chuẩn bị lệnh không? |
| Renderer | Batch/draw call theo công cụ của renderer, thời gian CPU/GPU khi có thể đo đúng | Nút thắt cuối cùng có thật sự giảm không? |
| Trải nghiệm | Frame time phân vị, giật khung khi tải hoặc camera dịch chuyển | Người chơi có thấy mượt hơn không? |
| Tính đúng | Sai khác ID và ảnh giữa bật/tắt tối ưu | Có mất hình hoặc đổi che phủ không? |

So sánh hai cấu hình trên cùng cảnh, cùng đường camera, cùng seed, cùng thiết bị và cùng thiết lập. Chạy đủ lâu sau giai đoạn khởi động, tránh kết luận từ một lần đo nhiễu. Đo cả trường hợp camera đứng yên, lướt nhanh, zoom xa, cảnh dày và cảnh có nhiều vật động.

Một mô hình chi phí để suy nghĩ, không phải công thức dự đoán chính xác thời gian:

```text
Quét toàn bộ:
  chi phí kiểm tra N item + sort V item + render V item

Dùng lưới:
  cập nhật index
  + đọc Q ô và R tham chiếu
  + khử trùng và kiểm tra K ứng viên
  + sort V item
  + render V item
```

Trong đó `K` có thể thấp hơn `N`, nhưng `R` có thể lớn hơn `K`, và cập nhật index không miễn phí. Khi `K` gần `N` hoặc lưới phải xây lại đắt, quét toàn bộ có thể là lựa chọn tốt hơn.

Mã mẫu chỉ in số lượng và chạy assertion. Nó cố ý không in thông báo “nhanh hơn X lần”. Muốn kết luận về thời gian hoặc pin trên thiết bị đích phải xây phép đo tích hợp riêng.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra hoặc sửa |
|---|---|---|
| Sprite biến mất khi tâm ra ngoài mép | Kiểm tra tâm thay vì toàn bounds nên bỏ cả phần ảnh còn trong view | Thay kiểm tra điểm bằng giao AABB; vẽ debug bounds và thử một sprite rộng hơn viewport để xác minh |
| Xoay sprite làm mất đầu hình | Bounds không tính rotation | Dùng AABB từ bốn góc hoặc công thức đúng hợp đồng |
| Glow bị cắt nhưng thân còn | Bounds chỉ bao texture gốc | Bao cả phần tràn của hiệu ứng, kiểm tra theo đơn vị thật |
| Vùng nhìn sai khi zoom | Trộn đơn vị màn hình và thế giới khiến camera lọc rộng hoặc hẹp sai | Chia nửa kích thước viewport và margin pixel cho zoom; ghi W, H, z và vùng world suy ra, rồi thử zoom 1 và 2 |
| Mọi thứ đều là ứng viên | Ô quá lớn hoặc vùng truy vấn sai làm giảm hiệu quả lọc | In K/N và kích thước camera trong world; sửa phép đổi camera trước, rồi thử cell size nhỏ hơn trên cùng cảnh nếu tọa độ đã đúng |
| Một item vẽ nhiều lần | Đọc nhiều bucket nhưng không khử trùng làm lặp lệnh và chồng alpha | Hợp ứng viên bằng Map/Set theo ID duy nhất; so số ID độc nhất với chiều dài render list |
| Lỗi chỉ ở tọa độ âm | Cắt số về 0 thay vì floor làm các bước ánh xạ ô không nhất quán | Dùng `Math.floor(position / cellSize)` ở cả insert và query; kiểm thử tọa độ -1 với cell size 64 phải ra ô -1 |
| Đổi camera làm thay đổi gameplay | Culling đã tắt simulation | Tách chính sách render và simulation; so trạng thái cùng input |
| Nhân vật đã đi xa vẫn được giữ | Index hoặc bounds cũ giữ vị trí không còn được render | Tính bounds từ pose hiện tại rồi cập nhật index trước query; khi cập nhật gia tăng phải xóa tham chiếu ô cũ, gắn revision snapshot khi debug |
| Sprite trong suốt đổi màu chồng | Kết quả query theo thứ tự ô | Áp lại khóa vẽ đã định, không sort texture tùy ý |
| Minimap thiếu vật | Dùng một cờ visible toàn cục | Lập danh sách theo từng viewport |
| Có lưới nhưng frame chậm hơn | Xây index/khử trùng quá đắt | Đo riêng update, query và sort; thử quét tập động nhỏ |

### Trình tự gỡ lỗi hình ảnh

1. Tạm tắt tối ưu và giữ camera cùng trạng thái đầu vào.
2. Xác định ID đầu tiên bị mất hoặc thứ tự đầu tiên sai.
3. Vẽ vùng camera, bounds item và các ô lưới liên quan bằng màu khác nhau.
4. Kiểm tra lần lượt: đúng pose, đúng hệ tọa độ, đúng bounds, đã vào ô nào, có được query không, có bị filter không, khóa sort là gì.
5. Biến ca lỗi thành một kiểm thử tái lập trước khi thay cấu trúc tối ưu.

Nếu hai cách quét có ID giống nhau mà hình vẫn khác, tập trung vào quá trình tạo lệnh hoặc trạng thái renderer. Nếu cả hai cùng mất một phần hình, kiểm tra bounds và hợp đồng với renderer trước.

## 13. Liên hệ engine và thư viện mà không đoán hành vi

Thuật toán trong bài không thay thế việc đọc API của phiên bản bạn dùng. Một số công cụ đã có cơ chế culling; tự thêm một lớp bên ngoài có thể lặp công việc.

- **PixiJS v8:** tài liệu mô tả `CullerPlugin`, việc đăng ký plugin, cờ `cullable`, kiểm tra bounds và cách gọi culling thủ công trước render. Không giả định mọi container được cull tự động chỉ vì đã dùng PixiJS. Xem [hướng dẫn Culler Plugin chính thức](https://pixijs.com/8.x/guides/components/application/culler-plugin).
- **Godot 4.4:** `VisibleOnScreenNotifier2D` theo dõi một vùng chữ nhật và phát tín hiệu vào/ra vùng nhìn. Tài liệu lưu ý node dùng mã render culling, cần `CanvasItem.visible` là `true`, và kết quả khi vừa thêm vào scene cần một frame để xác định. Vì vậy, không xây vòng tự bật lại mù quáng dựa trên một notifier đã bị làm ẩn. Xem [tài liệu lớp của Godot 4.4](https://docs.godotengine.org/en/4.4/classes/class_visibleonscreennotifier2d.html).

Các lưu ý trên là hành vi API được tài liệu nêu, không phải kết quả chạy engine trong bài này. Tên API, mặc định và mốc cập nhật transform có thể khác giữa phiên bản; kiểm tra đúng tài liệu phiên bản dự án trước khi tích hợp.

Dù dùng API có sẵn, bạn vẫn cần trả lời: bounds là local hay global, có bao hiệu ứng không, transform được cập nhật lúc nào, kết quả thuộc viewport nào, và việc cull có ảnh hưởng xử lý logic hay chỉ render.

## Bài thực hành

Các bài dưới đây độc lập; không cần dữ liệu bên ngoài. Hãy làm trước khi mở phần tự đối chiếu.

### Bài 1 — Tính vùng nhìn và quyết định giữ item

Camera có tâm `(300, -100)`, viewport `600 × 400`, zoom `2`, margin bằng `20` pixel logic. Có bốn AABB theo đơn vị thế giới:

| ID | minX | maxX | minY | maxY |
|---|---:|---:|---:|---:|
| A | 100 | 140 | -110 | -90 |
| B | 460 | 480 | -110 | -90 |
| C | 200 | 220 | -220 | -211 |
| D | 200 | 220 | 10 | 30 |

Yêu cầu: tính vùng nhìn không margin, vùng nhìn có margin, rồi ghi ID được giữ theo chính sách chạm biên được giữ. Giải thích vì sao một item chạm đúng một cạnh vẫn thuộc kết quả.

<details>
<summary>Tự đối chiếu bài 1</summary>

Không margin: nửa kích thước là `150 × 100 wu`, nên X `[150, 450]`, Y `[-200, 0]`.

Margin 20 pixel ở zoom 2 tương đương 10 wu mỗi phía. Vùng mở rộng là X `[140, 460]`, Y `[-210, 10]`.

- A được giữ vì cạnh phải 140 chạm cạnh trái vùng nhìn.
- B được giữ vì cạnh trái 460 chạm cạnh phải vùng nhìn.
- C bị loại vì maxY = -211 nhỏ hơn minY = -210.
- D được giữ vì minY = 10 chạm maxY vùng nhìn.

Kết quả là A, B, D; chưa có dữ liệu khóa vẽ nên không suy ra thứ tự render từ bảng này.

</details>

### Bài 2 — Chỉ mục theo tâm có đủ không?

Lưới có cạnh ô `100 wu`. Camera nhìn X `[0, 100]`, Y `[0, 100]`. Một biển trang trí có tâm `(250, 50)`, rộng `400`, cao `20`, không xoay và không có pad.

Yêu cầu: tính bounds, liệt kê các chỉ số ô X mà bounds chiếm theo chính sách biên trong bài, rồi chỉ ra tại sao lưu theo tâm có thể làm biển biến mất. Không được sửa bằng một hằng số margin chưa có giới hạn kích thước rõ ràng.

<details>
<summary>Tự đối chiếu bài 2</summary>

Bounds là X `[50, 450]`, Y `[40, 60]`. Các ô X là `0, 1, 2, 3, 4`; ô Y là `0`. Camera truy vấn các ô X `0, 1`, Y `0, 1` theo chính sách bao gồm cạnh phải/cạnh dưới.

Nếu chỉ lưu tâm, biển ở ô X `2`, ngoài các ô camera đọc, dù phần X `[50, 100]` của biển nằm trong vùng nhìn. Lưu toàn bounds vào các ô đã liệt kê giúp tìm thấy ứng viên. Một nhánh riêng cho vật lớn cũng có thể đúng nếu luôn được kiểm tra và hợp kết quả đầy đủ.

</details>

### Bài 3 — Thêm camera thứ hai

Dùng các hàm của chương trình nhưng tạo bộ dữ liệu độc lập dưới đây; mỗi sprite mặc định rộng/cao `20 wu`, scale 1, không xoay, pad 0. Dùng lưới cạnh `128 wu` và hai camera `800 × 450`, zoom 1: camera thứ nhất ở `(0, 0)`, camera thứ hai ở `(3000, 0)`. Mỗi camera có margin 16.

| ID | Tâm X | Tâm Y | Chiều rộng | layer | order |
|---|---:|---:|---:|---:|---:|
| 41 | 0 | 0 | 20 | 1 | 2 |
| 42 | 1500 | 0 | 3020 | 0 | 0 |
| 43 | 3000 | 0 | 20 | 1 | 1 |
| 44 | 1500 | 1000 | 20 | 1 | 0 |
| 45 | 3426 | 0 | 20 | 1 | 0 |

Yêu cầu:

1. Tạo hai render list độc lập và ghi dãy ID đúng thứ tự của từng camera.
2. Đối chiếu từng danh sách với brute force của chính camera đó.
3. Kiểm tra rằng query không sửa snapshot.
4. Giải thích tại sao không nên đặt một thuộc tính visible chung trên dữ liệu mô phỏng.

Có thể mở rộng bằng cùng `snapshot` và `grid` 5.000 item của chương trình chính; vẫn đối chiếu từng camera với baseline riêng, không giả định hai camera có cùng kết quả.

<details>
<summary>Tự đối chiếu bài 3</summary>

Gọi `cameraView` rồi `queryGrid` riêng cho từng camera; giữ kết quả trong hai biến. Camera 1 giữ `[42, 41]`, camera 2 giữ `[42, 45, 43]`. Item 42 trải từ X `-10` đến `3010`, nên góp mặt ở cả hai; item 45 có cạnh trái `3416`, chạm cạnh phải vùng nhìn mở rộng của camera 2 nên vẫn được giữ. Item 44 ở ngoài cả hai theo Y.

Đoạn sau có thể đặt cuối chương trình chính để kiểm tra độc lập dữ liệu bài 3; nó chỉ tái sử dụng các hàm đã định nghĩa, không cần thế giới 5.000 item:

```javascript
const twoWorld = [
  sprite(41, 0, 0, { order: 2 }),
  sprite(42, 1500, 0, { w: 3020, layer: 0 }),
  sprite(43, 3000, 0, { order: 1 }),
  sprite(44, 1500, 1000),
  sprite(45, 3426, 0)
];
const twoSnapshot = makeSnapshot(twoWorld);
const twoGrid = buildGrid(twoSnapshot, 128);
const beforeQueries = JSON.stringify(twoSnapshot);
const cameraInputs = [0, 3000].map(x => ({
  x, y: 0, width: 800, height: 450, zoom: 1
}));
const twoLists = cameraInputs.map(camera => {
  const view = cameraView(camera, 16);
  const list = queryGrid(twoGrid, view).visible;
  assert.deepEqual(list, bruteForce(twoSnapshot, view));
  return list.map(item => item.id);
});
assert.deepEqual(twoLists, [[42, 41], [42, 45, 43]]);
assert.equal(JSON.stringify(twoSnapshot), beforeQueries);
console.log("PASS: two independent camera lists");
```

So từng dãy ID với `bruteForce(twoSnapshot, viewTươngỨng)` phát hiện việc nhầm vùng nhìn. So snapshot trước/sau query kiểm tra không có thay đổi quan sát được, bên cạnh việc snapshot đã đóng băng các bản ghi.

Một item có thể thuộc cả hai danh sách, một danh sách hoặc không danh sách nào. Cờ visible toàn cục dễ bị lượt query sau ghi đè kết quả của lượt trước, và càng sai nếu dùng cờ đó để tắt simulation. Chỉ cần một snapshot thế giới, không cần cập nhật gameplay hai lần.

</details>

### Bài 4 — Chọn chiến lược từ số liệu

Hai cấu hình giả lập được đo trong cùng điều kiện, đơn vị mili giây. Thời gian render sau bước chuẩn bị giống nhau là `3,0 ms`.

| Cấu hình | Cập nhật index | Truy vấn/lọc | Sort |
|---|---:|---:|---:|
| Quét toàn bộ | 0,0 | 0,8 | 0,2 |
| Lưới động | 1,1 | 0,2 | 0,2 |

Yêu cầu: tính tổng thời gian các bước trong bảng cộng phần render; chọn cấu hình tốt hơn theo dữ liệu này; đề xuất một thay đổi có thể thử cho cảnh gồm nhiều vật tĩnh và ít vật động. Nêu điều chưa thể kết luận về thời gian toàn frame.

<details>
<summary>Tự đối chiếu bài 4</summary>

Quét toàn bộ: `0 + 0,8 + 0,2 + 3,0 = 4,0 ms`. Lưới động: `1,1 + 0,2 + 0,2 + 3,0 = 4,5 ms`. Theo số liệu đã cho, quét toàn bộ tốt hơn cho phần công việc này dù bước query lưới nhanh hơn.

Có thể thử lưới tĩnh cho phần lớn cảnh và quét hoặc quản lý riêng tập động nhỏ. Cần đo lại tổng chi phí, bao gồm hợp danh sách và thứ tự render. Không thể suy ra FPS toàn trò chơi vì bảng chưa có gameplay, âm thanh, vật lý, đồng bộ và các phần việc khác. Đây là dữ liệu bài tập, không phải benchmark thiết bị thật.

</details>

## Câu hỏi tự kiểm tra

Trước khi xem một bộ lọc vùng nhìn là đủ tin cậy, hãy tự trả lời:

1. Vì sao bounds vật lý thường không thay được render bounds?
2. Hai danh sách cùng số item đã đủ để chứng minh hai cách culling tương đương chưa?
3. Khi zoom giảm một nửa, diện tích thế giới mà viewport không margin quan sát thay đổi thế nào?
4. Tại sao một vật lớn có thể xuất hiện trong nhiều bucket nhưng chỉ được giữ một lần trong render list?
5. Culling có giải quyết được cảnh 1.000 sprite cùng nằm trong viewport và chồng alpha lên nhau không?
6. Điều gì xảy ra nếu dùng bounds của frame trước để query nhưng vẽ pose của frame hiện tại?

<details>
<summary>Gợi ý trả lời ngắn</summary>

1. Collider phục vụ tương tác, có thể nhỏ hơn ảnh, bóng hoặc hiệu ứng.
2. Chưa; cần so nội dung và thứ tự, và cần kiểm tra độc lập bounds với renderer.
3. Mỗi chiều thế giới tăng gấp đôi nên diện tích tăng gấp bốn, với camera không xoay và các điều kiện khác giữ nguyên.
4. Index cần bao mọi ô có thể dẫn tới giao nhau; render list cần khử trùng theo ID để không vẽ lặp.
5. Không trực tiếp; chúng vẫn trong view. Cần đo overdraw, batch và độ phức tạp hình ảnh hoặc chính sách chi tiết.
6. Vật có thể lọt ra ngoài bounds cũ, tạo popping hoặc bị mất. Cần đồng bộ đúng pose hay dùng bounds bao khoảng chuyển động thích hợp.

</details>

## Checklist nghiệm thu

Đánh dấu sau khi có bằng chứng đạt, không chỉ vì đã thêm tên hàm vào mã:

- [ ] Có quy ước đơn vị, camera, neo, rotation và scale rõ ràng.
- [ ] Hộp bao gồm toàn bộ phần hình ảnh mà item có thể đóng góp.
- [ ] Kiểm thử vật có tâm ngoài màn hình nhưng hình vẫn giao camera.
- [ ] Kiểm thử chạm biên, tọa độ âm, zoom và phần tràn hiệu ứng.
- [ ] Chỉ mục và render pose cùng một trạng thái; có chính sách cập nhật/xóa.
- [ ] Có khử trùng và khóa thứ tự vẽ xác định.
- [ ] Camera khác nhau có danh sách riêng; UI/parallax dùng đúng không gian.
- [ ] Culling không tự thay đổi kết quả mô phỏng.
- [ ] Có mốc quét toàn bộ để đối chiếu ID và thứ tự.
- [ ] Có kiểm tra hình ảnh độc lập khi nối vào renderer thật.
- [ ] Đã đo cả chi phí cập nhật chỉ mục, query, sort và kết xuất.
- [ ] Không biến số item giữ lại thành tuyên bố FPS hoặc draw call chưa đo.

## Tổng kết

**Kết luận:** bắt đầu từ một định nghĩa nhìn thấy đủ bảo thủ, dùng cùng hệ tọa độ và cùng trạng thái với renderer, rồi mới giảm số ứng viên bằng chỉ mục. Một tối ưu tốt không chỉ vẽ ít hơn: nó giữ đúng hình ảnh, không làm đổi gameplay và thực sự giảm tổng chi phí trên thiết bị đích.

## Tài liệu tham khảo

1. [PixiJS v8 — Culler Plugin](https://pixijs.com/8.x/guides/components/application/culler-plugin): cơ chế đăng ký plugin, cấu hình đối tượng được cull và gọi culling thủ công. Đọc đúng nhánh phiên bản dự án khi tích hợp.
2. [MDN — Optimizing canvas](https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API/Tutorial/Optimizing_canvas): các hướng tối ưu Canvas như dựng trước hình lặp và tách lớp. Chúng bổ sung cho lọc vùng nhìn, không phải bằng chứng thuật toán lưới luôn nhanh hơn.
3. [Godot 4.4 — VisibleOnScreenNotifier2D](https://docs.godotengine.org/en/4.4/classes/class_visibleonscreennotifier2d.html): vùng thông báo nhìn thấy, tín hiệu và các lưu ý thời điểm/visibility của API cụ thể.

