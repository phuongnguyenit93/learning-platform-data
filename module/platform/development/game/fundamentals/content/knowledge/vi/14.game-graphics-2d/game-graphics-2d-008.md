# Parallax, cuộn cảnh và nền nhiều lớp

> **Trọng tâm bài học:** Tính vị trí các lớp nền từ camera hiển thị, offset riêng và chu kỳ lặp để tạo chiều sâu mà không làm thay đổi luật chơi. **Nguyên tắc cốt lõi:** Tách tọa độ mô phỏng khỏi phép biến đổi trình bày; mỗi lớp chỉ nhận camera một lần và dùng đúng chiều rộng sau scale để phủ kín vùng nhìn.

## Mục tiêu học tập

- Phân biệt cuộn thế giới, chuyển động camera, parallax và chuyển động riêng của nền.
- Từ vị trí camera tính ra vị trí lớp vẽ, thay vì cộng dồn độ dịch chuyển theo số khung hình.
- Lặp nền liền mạch theo cả hai hướng, kể cả khi camera có tọa độ âm.
- Sắp xếp lớp xa, lớp chơi, tiền cảnh và giao diện đúng mục đích.
- Phát hiện nền thiếu chiều rộng, sai chu kỳ, trừ camera hai lần và lỗi lấy mẫu ở mép ảnh.
- Tạo một bản minh họa Canvas tự chứa, rồi kiểm chứng phần toán bằng dữ liệu cụ thể.

## 1. Bài toán: cảnh có chiều sâu nhưng luật chơi vẫn rõ

Trong một trò chơi đi cảnh 2D, nhân vật có thể di chuyển trên một mặt đất phẳng, trong khi người chơi nhìn thấy núi xa, đồi gần, mây và cỏ ở tiền cảnh. Nếu mọi thứ dịch chuyển đúng bằng nhau, cảnh trông giống một tấm bìa. Nếu mỗi lớp chạy theo một tốc độ tùy ý không gắn với camera, cảnh có thể đẹp khi đi sang phải nhưng sai ngay khi nhân vật dừng, quay lại hoặc chạm biên màn chơi.

**Parallax** là sự khác biệt chuyển động biểu kiến giữa các lớp khi điểm nhìn thay đổi. Trong bài này, ta mô phỏng chiều sâu bằng cách cho mỗi lớp nhận một phần độ dịch chuyển của camera. Đây là thủ pháp đồ họa 2D, không phải mô phỏng phối cảnh 3D đầy đủ.

Bài thuộc chương **Đồ họa 2D** của **GAME_DEVELOPMENT_FUNDAMENTALS**. Mục đích là xây dựng nguyên mẫu có vòng lặp cập nhật, điều khiển và hiển thị tách biệt: nền tạo cảm giác không gian, còn tọa độ nhân vật và luật va chạm không bị nền điều khiển. Cách tách này giúp thử nghiệm trải nghiệm chơi, giữ độ dễ đọc và tối ưu trên các nền tảng khác nhau.

**Kiến thức cần có:** biến và hàm JavaScript, tọa độ 2D, vận tốc nhân với thời gian, vòng lặp cập nhật/vẽ và khái niệm camera. Không cần thư viện, ảnh tải ngoài hay engine để chạy ví dụ chính.

## 2. Bốn chuyển động thường bị nhầm

### 2.1. Nhân vật di chuyển trong thế giới

Một nhân vật có tọa độ thế giới `player.x = 1200`. Giá trị này dùng để xác định nhân vật đang ở đâu trong màn chơi. Khi nhân vật đi sang phải với vận tốc `260 đơn vị/giây`, sau `0,5 giây` vị trí tăng `130 đơn vị`, bất kể camera có đi theo hay không.

Nếu một nền núi dịch sang trái, không vì thế mà ta trừ vị trí thế giới của nhân vật. **Chuyển động hình ảnh không tự tạo ra chuyển động vật lý.**

### 2.2. Camera thay đổi phần thế giới đang nhìn

Quy ước trong bài:

- Trục `x` dương sang phải, trục `y` dương xuống dưới.
- `camera.x` là tọa độ thế giới của **mép trái** vùng nhìn, không phải tâm camera.
- `screen.x = 0` là mép trái vùng vẽ logic.
- Chưa xoay, chưa zoom; một đơn vị thế giới tương ứng một đơn vị vẽ logic.

Với vật thể thuộc lớp chơi:

```text
screenX = worldX - cameraX
```

Khi camera đi từ `400` đến `500`, một cột mốc đứng yên tại `worldX = 700` đi từ `screenX = 300` đến `200`. Cột mốc chỉ đổi chỗ trên màn hình, không chạy ngược trong thế giới.

### 2.3. Parallax phản ứng với camera

Núi xa có thể chỉ dịch sang trái `20 đơn vị` khi camera đi sang phải `100 đơn vị`. Cây gần có thể dịch `70 đơn vị`; tiền cảnh có thể dịch `120 đơn vị`. Các con số là lựa chọn thiết kế theo một hệ số, không phải vận tốc độc lập của từng vật.

Nếu camera dừng ở biên, những lớp chỉ có parallax cũng dừng. Nếu nhân vật đi nhưng camera chưa dịch, chúng chưa cần dịch. Điều đó khác với lấy vận tốc nhân vật để đẩy tất cả nền.

### 2.4. Nền tự chuyển động

Mây có thể trôi dù camera đứng yên. Ta mô tả chuyển động ấy bằng một offset riêng theo thời gian, ví dụ `drift += 12 * dt`. Nó có thể cộng với parallax, nhưng cần có tên và đơn vị riêng.

| Thành phần | Đại lượng làm nó đổi | Ví dụ | Có thuộc luật va chạm không? |
|---|---|---|---|
| Vị trí nhân vật | Điều khiển, mô phỏng | Đi `260 đơn vị/giây` | Có thể có |
| Camera | Chính sách theo dõi, giới hạn màn | Theo nhân vật với độ trễ nhẹ | Thường không |
| Offset parallax | Vị trí camera hiển thị | Núi nhận `0,25` lần độ dịch camera | Không, nếu chỉ trang trí |
| Offset tự chạy | Thời gian hiệu ứng | Mây trôi `12 đơn vị/giây` | Không, nếu chỉ trang trí |
| Giao diện | Bố cục màn hình | Thanh điểm cố định | Không dùng camera thế giới |

**Quy tắc kiến trúc:** lớp trang trí được phép đọc camera và thời gian trình bày; không được âm thầm sửa tọa độ mô phỏng để tạo hiệu ứng.

## 3. Công thức cho một lớp

### 3.1. Định nghĩa rõ hệ số trước khi dùng

Với một điểm thuộc lớp, dùng công thức:

```text
screenX = anchorX - pX * (cameraX - referenceCameraX) + driftX
screenY = anchorY - pY * (cameraY - referenceCameraY) + driftY
```

Trong đó:

- `anchorX`, `anchorY`: vị trí lớp khi camera ở mốc tham chiếu và drift bằng không.
- `pX`, `pY`: hệ số parallax không có đơn vị.
- `referenceCameraX`, `referenceCameraY`: camera mốc; có thể dùng `0` cho nguyên mẫu.
- `driftX`, `driftY`: độ dời riêng của lớp, cùng đơn vị với vị trí vẽ.

Trong công thức này, hệ số cho biết **lượng dịch trên màn hình do camera**:

| Hệ số `pX` | Camera sang phải `100` | Cách đọc theo quy ước bài |
|---:|---:|---|
| `0` | Lớp dịch `0` | Không phản ứng với camera theo trục x |
| `0,15` | Lớp dịch trái `15` | Rất xa |
| `0,45` | Lớp dịch trái `45` | Nền trung gian |
| `1` | Lớp dịch trái `100` | Cùng mức cuộn với thế giới |
| `1,25` | Lớp dịch trái `125` | Tiền cảnh gần |
| `-0,2` | Lớp dịch phải `20` | Hiệu ứng ngược, thường mang tính cách điệu |

Không có bảng hệ số bắt buộc cho mọi trò chơi. Cảm giác chiều sâu còn phụ thuộc kích thước hình, độ tương phản, màu sắc và cách che khuất. Trong một số engine hay đoạn mã khác, người viết có thể định nghĩa “hệ số parallax” là phần **bù lại** chuyển động camera; khi ấy ý nghĩa `0` và `1` sẽ khác. Hãy kiểm tra bằng thí nghiệm camera dịch `100`, đừng chỉ đối chiếu tên biến.

### 3.2. Ví dụ số có cả parallax và gió

Cho:

```text
anchorX = 300
referenceCameraX = 0
cameraX = 800
pX = 0,25
driftX = 40
```

Ta có:

```text
screenX = 300 - 0,25 * 800 + 40 = 140
```

Nếu camera sang phải thêm `120`, trong cùng khoảng thời gian gió đẩy lớp phải thêm `6`:

```text
độ dời màn hình = -0,25 * 120 + 6 = -24
screenX mới = 140 - 24 = 116
```

Khi camera đứng yên, parallax đóng góp `0`; mây vẫn có thể dịch phải do `driftX`. Một phép tính đúng cần nêu được dấu của cả hai phần.

### 3.3. Vì sao tính từ trạng thái tuyệt đối?

Cách dễ sai:

```js
// Minh họa lỗi, không dùng cho bản chính.
layer.x -= player.velocityX * layer.factor / 60;
```

Đoạn này giả định `60 FPS`, gắn nền với nhân vật thay vì camera, và cộng dồn sai số. Khi camera ngừng tại biên nhưng nhân vật còn chạy, nền vẫn tiếp tục trôi.

Cách phù hợp hơn:

```js
// cameraX và driftX là trạng thái hiện tại, không phải độ dời mỗi frame.
const screenX = anchorX - factor * cameraX + driftX;
```

Chỉ phần chuyển động riêng như gió mới tích phân theo `dt`. Ngay cả phần đó cũng có thể được rút gọn theo chu kỳ lặp để không tăng mãi. Parallax không cần lưu một biến vị trí mới rồi tự “đuổi” camera bằng biến ấy.

### 3.4. Trường hợp dùng biến đổi camera chung

Giả sử engine đã áp dụng `-cameraX` cho mọi con của một nút thế giới. Nếu đặt một lớp tại `anchorX` rồi tiếp tục trừ `p * cameraX` ở tọa độ cục bộ, kết quả sẽ là:

```text
screenX = anchorX - (1 + p) * cameraX
```

Đó là **trừ camera hai lần**, không phải công thức mong muốn. Có hai phương án, chỉ chọn một:

1. Vẽ lớp parallax trong không gian màn hình và dùng `anchorX - p * cameraX`.
2. Đặt lớp dưới biến đổi thế giới đã trừ camera, rồi bù tọa độ cục bộ bằng `+(1 - p) * cameraX`.

Ở phương án 2:

```text
screenX = [anchorX + (1 - p) * cameraX] - cameraX
        = anchorX - p * cameraX
```

Ví dụ chính dùng phương án 1 cho nền và chỉ áp dụng camera thế giới trong phần vẽ lớp chơi. Như vậy trách nhiệm từng đoạn dễ đọc hơn.

## 4. Xếp lớp: thứ tự vẽ không phải hệ số parallax

Hệ số mô tả tốc độ biểu kiến. Thứ tự vẽ quyết định lớp nào che lớp nào. Hai điều thường tương quan nhưng không tự suy ra từ nhau.

Một thứ tự hợp lý cho cảnh đi ngang:

```mermaid
flowchart TD
    A[Sky: nền màu kín] --> B[Mây xa: trong suốt]
    B --> C[Núi: p bằng 0.25]
    C --> D[Đồi gần: p bằng 0.55]
    D --> E[Thế giới chơi: p bằng 1]
    E --> F[Nhân vật]
    F --> G[Cỏ tiền cảnh: p lớn hơn 1]
    G --> H[Thông tin và giao diện]
```

Sơ đồ thể hiện thứ tự vẽ từ trước đến sau trong quy trình, không phải thứ tự cập nhật vật lý. Những lớp vẽ sau có thể che lớp đã vẽ trước nếu màu có alpha lớn hơn không.

### 4.1. Các quyết định ảnh hưởng trải nghiệm chơi

- **Nền xa:** ít tương phản, đường bao mềm hoặc ít chi tiết nhỏ để không tranh sự chú ý với mục tiêu.
- **Lớp chơi:** cạnh, màu và hình khối đủ rõ để đọc được nền tảng nào đứng lên được.
- **Tiền cảnh:** tạo chiều sâu nhưng tránh che điểm đáp, lối đi hẹp hay vật tương tác quan trọng.
- **Giao diện:** vẽ sau khi bỏ biến đổi camera; không bị rung hoặc dịch theo núi.
- **Đồ trang trí giống vật va chạm:** phải phân biệt bằng ngôn ngữ hình ảnh. Một thân cây không có collider nhưng giống hệt cột chắn sẽ gây hiểu nhầm.

Có thể dùng nhiều lớp có cùng `p` nhưng khác thứ tự vẽ, hoặc lớp sương phủ trên nhân vật với `p = 0`. Không nên sắp xếp mù quáng mọi đối tượng theo hệ số rồi kỳ vọng hình ảnh luôn đúng.

### 4.2. Giữ tách bạch dữ liệu

Một bản ghi lớp chỉ cần dữ liệu trình bày:

```js
const layerDefinition = {
  id: "mountains",
  factorX: 0.25,
  anchorX: 0,
  speedX: 0,
  repeatWidth: 800,
  drawOrder: 20,
  decorative: true
};
```

Tránh thêm `collider` vào mọi bản ghi chỉ vì chúng đều có hình ảnh. Nếu một tảng đá thực sự cản nhân vật, tảng đá ấy cần tọa độ và va chạm của thế giới chơi; hình vẽ của nó thông thường nhận đúng camera lớp chơi (`p = 1`). Không thể lấy một tảng đá chạy với `p = 0,3` rồi kiểm tra va chạm như nó đang đứng yên ở nền tảng phía trước.

## 5. Lặp nền vô hạn mà không để hở

### 5.1. Ý nghĩa chiều rộng chu kỳ

Một ảnh rộng `W = 800` đơn vị có thể lặp tại các vị trí:

```text
..., baseX - 800, baseX, baseX + 800, baseX + 1600, ...
```

Ở đây `W` là chiều rộng **sau khi chọn tỷ lệ vẽ**, không nhất thiết là số pixel gốc trong tệp ảnh. Nếu ảnh nguồn rộng `512 pixel`, vẽ gấp đôi theo trục x thì chu kỳ vẽ là `1024 đơn vị`. Dùng nhầm `512` khiến các bản ảnh chồng lên nhau hoặc phần họa tiết bị cắt.

Với một lớp có mốc tham chiếu bằng không:

```text
baseX = anchorX - p * cameraX + driftX
```

Ta không cần vẽ vô hạn bản sao. Chỉ cần tìm một bản sao chạm hoặc nằm bên trái mép nhìn rồi vẽ đủ bản liên tiếp để phủ hết vùng nhìn.

### 5.2. Modulo dương, không chỉ toán tử `%`

Trong JavaScript, `%` là phép lấy số dư; đầu vào âm có thể cho số dư âm. Ví dụ `-10 % 100` cho `-10`. Muốn đưa mọi pha về khoảng `[0, W)`, dùng:

```js
function positiveMod(value, period) {
  if (!Number.isFinite(value) || !Number.isFinite(period) || period <= 0) {
    throw new RangeError("Cần giá trị hữu hạn và chu kỳ dương");
  }
  return ((value % period) + period) % period;
}
```

Đặt:

```text
phase = p * cameraX - driftX - anchorX
startX = -positiveMod(phase, W)
```

Ta có `-W < startX <= 0`. Bản sao đầu phủ qua mép trái hoặc bắt đầu đúng ở đó. Các bản sau nằm tại `startX + i * W`.

Ví dụ với `W = 300`, `anchorX = 0`, `driftX = 0`, `p = 0,5`:

| `cameraX` | `phase` | `positiveMod(phase, 300)` | `startX` |
|---:|---:|---:|---:|
| `0` | `0` | `0` | `0` |
| `100` | `50` | `50` | `-50` |
| `600` | `300` | `0` | `0` |
| `-100` | `-50` | `250` | `-250` |

Ở bước cuối, có thể thắc mắc vì sao điểm đầu nhảy từ gần `0` sang gần `-300`. **Chỉ số bản sao đổi, hình ảnh tuần hoàn không đổi.** Cảnh vẫn liên tục nếu cạnh phải và trái của ảnh ghép được. Không nên dùng `startX` đã modulo để tính vận tốc vật lý, vì đại lượng ấy chủ động nhảy tại biên chu kỳ.

### 5.3. Bao nhiêu bản sao là đủ?

Nếu vùng nhìn rộng `V`, một cận trên đơn giản là:

```text
count = ceil(V / W) + 1
```

Vì bản đầu có thể chỉ còn một phần nhìn thấy, số cộng thêm bảo đảm phủ đến mép phải. Với `V = 960`, `W = 400`, cần tối đa `4` bản. Chỉ vẽ hai bản sẽ thiếu nếu cửa sổ rộng hơn chu kỳ đáng kể.

Một hàm thuần trả về vị trí vẽ:

```js
function repeatPositions(cameraX, factor, driftX, anchorX, width, viewWidth) {
  if (!Number.isFinite(viewWidth) || viewWidth <= 0) {
    throw new RangeError("Vùng nhìn phải có chiều rộng dương");
  }
  const phase = factor * cameraX - driftX - anchorX;
  const start = -positiveMod(phase, width);
  const count = Math.ceil(viewWidth / width) + 1;
  return Array.from({ length: count }, (_, i) => start + i * width);
}
```

Công thức chịu được camera dịch qua nhiều chu kỳ trong một lần. Nó không phụ thuộc vào một câu `if` chỉ cộng lại đúng một chiều rộng. Trong bản chạy thực tế, có thể dùng vòng `for` thay vì tạo mảng mỗi khung hình; hàm trả mảng ở đây giúp dễ khảo sát và kiểm thử.

### 5.4. Điều kiện toán đúng chưa đủ để ảnh liền mạch

Để mép nối không lộ, cần kiểm tra cả tài nguyên:

1. **Nội dung hai cạnh:** đường chân núi, màu, alpha và bóng đổ khớp nhau khi đặt hai bản cạnh nhau.
2. **Chiều rộng thực tế:** dùng đúng kích thước vẽ sau scale, không lấy chiều rộng phần cắt nhầm từ atlas.
3. **Lấy mẫu ảnh:** ảnh nhỏ bị phóng lớn hoặc texel sát vùng ảnh khác trong atlas có thể sinh đường màu mảnh.
4. **Cách làm tròn:** làm tròn riêng từng vị trí và từng chiều rộng có thể khiến khoảng cách không còn bằng chiều rộng vẽ.
5. **Lớp nền kín:** ít nhất lớp trời cần phủ kín vùng nhìn; lớp mây trong suốt không có nhiệm vụ lấp mọi pixel.

Thêm `1 pixel` chồng mép là biện pháp chữa cháy không an toàn cho mọi ảnh. Mép bán trong suốt khi chồng có thể đậm lên. Trước hết xác định vết hở đến từ hình học, nội dung ảnh hay lấy mẫu, rồi sửa đúng nguyên nhân.

## 6. Nền hữu hạn, giới hạn camera và đổi kích thước

### 6.1. Nền không lặp cần rộng bao nhiêu?

Không phải nền nào cũng nên lặp. Một tòa tháp duy nhất hay đường chân trời có bố cục riêng thường là một dải hữu hạn.

Giả sử:

- Vùng nhìn logic rộng `V`.
- Camera đi từ `0` đến `Cmax`.
- Lớp có `p >= 0`, không drift và `anchorX = 0`.
- Hình vẽ lớp rộng `L`.

Để luôn phủ đủ, tại camera cuối ta cần:

```text
-p * Cmax + L >= V
L >= V + p * Cmax
```

Ví dụ màn chơi rộng `5000`, vùng nhìn `960`, vậy `Cmax = 4040`. Lớp núi với `p = 0,25` cần rộng ít nhất:

```text
L = 960 + 0,25 * 4040 = 1970
```

Một ảnh núi chỉ rộng `960` sẽ thiếu ở cuối màn, dù nó phủ đẹp lúc bắt đầu. Có thể làm ảnh rộng hơn, chọn lặp, giảm phạm vi cuộn hoặc đặt lại bố cục; không nên che lỗi bằng cách cho camera chơi dừng sớm ngoài ý đồ thiết kế.

Với hệ số âm, có thể dùng dạng tổng quát `L >= V + abs(p) * Cmax` và chọn `anchorX = min(0, p * Cmax)`. Công thức này vẫn giả định camera chỉ dịch trong khoảng đã nêu và lớp không tự trôi. Nếu có drift hữu hạn, cần tính thêm toàn khoảng độ dời; nếu drift mãi thì một ảnh hữu hạn không thể bảo đảm phủ mãi.

### 6.2. Camera không được nhìn ra ngoài thế giới một cách vô tình

Với thế giới rộng `worldWidth` và vùng nhìn rộng `viewWidth`:

```text
cameraMax = max(0, worldWidth - viewWidth)
cameraX = clamp(desiredCameraX, 0, cameraMax)
```

Nếu thế giới nhỏ hơn vùng nhìn, `cameraMax = 0`; không được truyền một cận trên âm vào hàm clamp thông thường. Có thể căn giữa thế giới nhỏ bằng một chính sách riêng, nhưng phải mô tả rõ vùng trống và hệ tọa độ, không coi đó là parallax.

Camera mượt tạo một chi tiết quan trọng: nền phải đọc **camera thực sự dùng để vẽ**, không đọc đích camera chưa theo kịp. Nếu nhân vật vẽ theo camera đã làm mượt còn núi tính theo camera đích, chúng sẽ chuyển động lệch nhịp.

### 6.3. Cửa sổ và mật độ pixel là hai bài toán khác nhau

Ví dụ chính giữ vùng nhìn logic `960 × 540`. Thu nhỏ cửa sổ chỉ thu nhỏ bức tranh đó, không tự mở rộng phạm vi thế giới đang nhìn. Bộ đệm Canvas được điều chỉnh theo kích thước hiển thị và mật độ pixel để ảnh đỡ mờ. `devicePixelRatio` mô tả tỷ lệ pixel thiết bị so với CSS pixel, không phải hệ số parallax. Xem [MDN: devicePixelRatio](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio).

Nếu thiết kế chọn mở rộng vùng nhìn logic khi cửa sổ rộng hơn, cần tính lại `cameraMax`, số bản nền và độ phủ của ảnh hữu hạn. Không chỉ tăng thuộc tính CSS rồi giữ mọi giả định cũ.

### 6.4. Nếu thêm zoom

Bài này không triển khai zoom. Khi mở rộng, hãy định nghĩa zoom áp dụng cho lớp nào. Với lớp dùng cùng phép zoom `z > 0` và gốc màn hình `originX`, một mô hình nhất quán là:

```text
screenX = originX + z * [anchorX - p * (cameraX - referenceCameraX) + driftX]
repeatWidthOnScreen = z * repeatWidth
```

Khi `z` đổi, cả offset và chu kỳ phải dùng cùng quy ước. Lớp giao diện thường không dùng zoom thế giới. Công thức dịch ngang không thay thế được một camera xoay hoặc phối cảnh thật; đừng ghép thêm biến tùy ý rồi suy rằng nó bao quát mọi camera.

## 7. Ví dụ hoàn chỉnh: đi ngang qua nền nhiều lớp

### 7.1. Phạm vi và cách chạy

**Đầu vào thiết kế:** thế giới ngang rộng `5000`, vùng nhìn logic `960 × 540`, nhân vật bắt đầu tại `x = 120` với tốc độ `260 đơn vị/giây`. Bốn lớp trang trí có chu kỳ `640/800/720/400` và hệ số lần lượt `0,12/0,25/0,55/1,2`; chỉ mây có gió `12 đơn vị/giây`. **Đầu ra:** một tệp HTML tự chứa cho phép đi hai hướng, so sánh parallax, tạm dừng và giảm chuyển động, với camera bị giới hạn trong `[0, 4040]`.

Lưu toàn bộ khối dưới đây thành `parallax.html`, mở bằng trình duyệt có Canvas 2D và JavaScript. Bản minh họa không tải mạng hay tài nguyên ngoài, nên không cần máy chủ cho chức năng đang dùng.

- Bấm vào vùng hình rồi giữ `A/D` hoặc mũi tên trái/phải để di chuyển.
- `R` đưa nhân vật và camera về đầu màn.
- Bỏ chọn **Dùng parallax** để mọi lớp trang trí cuộn với hệ số `1`, dễ so sánh chiều sâu.
- Chọn **Giảm chuyển động nền** để nền không nhận parallax, dừng gió và bỏ tiền cảnh; chuyển động thiết yếu của thế giới chơi vẫn còn.
- Nút **Tạm dừng** dừng cập nhật nhưng tiếp tục hiển thị cảnh.

Việc đổi chế độ có thể đổi bố cục ngay tại thời điểm bấm vì hệ số khác nhau. Đây là công cụ so sánh, chưa có chuyển cảnh hòa trộn. Chế độ giảm chuyển động là một ví dụ thiết kế, không bảo đảm đáp ứng mọi nhu cầu tiếp cận.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Parallax 2D: camera và nền nhiều lớp</title>
<style>
  body { margin: 0; padding: 18px; color: #e8eef4; background: #172533;
    font: 16px/1.5 system-ui, sans-serif; }
  main { max-width: 960px; margin: auto; }
  canvas { display: block; width: 100%; aspect-ratio: 16 / 9;
    background: #9fd4ef; outline: 2px solid #718ca2; }
  canvas:focus { outline-color: #ffdf76; }
  .controls { display: flex; flex-wrap: wrap; gap: 14px;
    align-items: center; margin: 12px 0; }
  button { font: inherit; padding: 4px 12px; cursor: pointer; }
  output { display: block; min-height: 3em; }
</style>
</head>
<body>
<main>
  <h1>Cuộn cảnh và parallax</h1>
  <p id="help">Bấm vào hình. Giữ A/D hoặc ←/→ để đi, R để về đầu.</p>
  <canvas id="view" tabindex="0" aria-describedby="help"
    aria-label="Cảnh minh họa nhân vật và các lớp nền chuyển động">
    Trình duyệt cần hỗ trợ Canvas 2D để xem ví dụ.
  </canvas>
  <div class="controls">
    <label><input id="parallax" type="checkbox" checked> Dùng parallax</label>
    <label><input id="reduced" type="checkbox"> Giảm chuyển động nền</label>
    <button id="pause" type="button">Tạm dừng</button>
  </div>
  <output id="stats" aria-label="Thông tin trạng thái"></output>
</main>
<script>
"use strict";
const canvas = document.getElementById("view");
const ctx = canvas.getContext("2d");
if (!ctx) throw new Error("Không tạo được Canvas 2D");
const parallaxInput = document.getElementById("parallax");
const reducedInput = document.getElementById("reduced");
const pauseButton = document.getElementById("pause");
const stats = document.getElementById("stats");
const VIEW_W = 960;
const VIEW_H = 540;
const WORLD_W = 5000;
const GROUND_Y = 440;
const player = { x: 120, speed: 260, halfWidth: 16, height: 40 };
const camera = { x: 0 };
const keys = new Set();
let paused = false;
let lastTime = null;
let lastDpr = 0;
let statsClock = 0;

function clamp(x, lo, hi) {
  return Math.max(lo, Math.min(hi, x));
}
function positiveMod(value, period) {
  if (!Number.isFinite(value) || !Number.isFinite(period) || period <= 0) {
    throw new RangeError("Cần giá trị hữu hạn và chu kỳ dương");
  }
  return ((value % period) + period) % period;
}
function firstTileX(cameraX, factor, driftX, anchorX, width) {
  return -positiveMod(factor * cameraX - driftX - anchorX, width);
}
function makeTile(width, paint) {
  const tile = document.createElement("canvas");
  tile.width = width;
  tile.height = VIEW_H;
  const g = tile.getContext("2d");
  if (!g) throw new Error("Không tạo được ảnh nền đệm");
  paint(g, width);
  return tile;
}
function filledPolygon(g, points, color) {
  g.fillStyle = color;
  g.beginPath();
  g.moveTo(points[0][0], points[0][1]);
  for (let i = 1; i < points.length; i++) {
    g.lineTo(points[i][0], points[i][1]);
  }
  g.closePath();
  g.fill();
}
const clouds = makeTile(640, (g) => {
  g.fillStyle = "#ffffffbb";
  for (const [x, y, scale] of [[100, 92, 1], [400, 145, 0.8]]) {
    g.beginPath();
    g.ellipse(x, y, 65 * scale, 20 * scale, 0, 0, Math.PI * 2);
    g.ellipse(x + 28 * scale, y - 12 * scale,
      42 * scale, 24 * scale, 0, 0, Math.PI * 2);
    g.fill();
  }
});
const mountains = makeTile(800, (g, w) => {
  filledPolygon(g, [[0, 330], [180, 190], [380, 320],
    [580, 140], [w, 330], [w, VIEW_H], [0, VIEW_H]], "#7896ad");
});
const hills = makeTile(720, (g, w) => {
  filledPolygon(g, [[0, 410], [130, 340], [280, 400],
    [450, 300], [590, 370], [w, 410], [w, VIEW_H], [0, VIEW_H]],
    "#527d79");
});
const grass = makeTile(400, (g, w) => {
  g.fillStyle = "#173f3c";
  g.fillRect(0, 510, w, VIEW_H - 510);
  for (let x = 18; x < w; x += 40) {
    filledPolygon(g, [[x - 10, 515], [x, 477], [x + 10, 515]],
      "#173f3c");
  }
});
const backgroundLayers = [
  { image: clouds, factor: 0.12, speed: 12, drift: 0, anchor: 0 },
  { image: mountains, factor: 0.25, speed: 0, drift: 0, anchor: 0 },
  { image: hills, factor: 0.55, speed: 0, drift: 0, anchor: 0 }
];
const foregroundLayer = {
  image: grass, factor: 1.2, speed: 0, drift: 0, anchor: 0
};
const allLayers = [...backgroundLayers, foregroundLayer];

function resizeCanvas() {
  const rect = canvas.getBoundingClientRect();
  // Giới hạn 2 để khống chế bộ nhớ, không thay đơn vị thế giới.
  const dpr = clamp(window.devicePixelRatio || 1, 1, 2);
  const width = Math.max(1, Math.round(rect.width * dpr));
  const height = Math.max(1, Math.round(rect.height * dpr));
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
  lastDpr = window.devicePixelRatio || 1;
}
function resetScene() {
  player.x = 120;
  camera.x = 0;
  for (const layer of allLayers) layer.drift = 0;
  keys.clear();
}
function update(dt) {
  const right = keys.has("ArrowRight") || keys.has("KeyD");
  const left = keys.has("ArrowLeft") || keys.has("KeyA");
  const axis = Number(right) - Number(left);
  player.x = clamp(player.x + axis * player.speed * dt,
    player.halfWidth, WORLD_W - player.halfWidth);
  const maxCamera = Math.max(0, WORLD_W - VIEW_W);
  const target = clamp(player.x - VIEW_W * 0.4, 0, maxCamera);
  const alpha = 1 - Math.exp(-8 * dt);
  camera.x = clamp(camera.x + (target - camera.x) * alpha, 0, maxCamera);
  if (!reducedInput.checked) {
    for (const layer of allLayers) {
      layer.drift = positiveMod(layer.drift + layer.speed * dt,
        layer.image.width);
    }
  }
}
function drawRepeatingLayer(layer) {
  const factor = reducedInput.checked ? 0 :
    (parallaxInput.checked ? layer.factor : 1);
  const width = layer.image.width;
  const start = firstTileX(camera.x, factor, layer.drift,
    layer.anchor, width);
  const count = Math.ceil(VIEW_W / width) + 1;
  for (let i = 0; i < count; i++) {
    ctx.drawImage(layer.image, start + i * width, 0, width, VIEW_H);
  }
}
function drawWorld() {
  ctx.save();
  // Chỉ lớp chơi đi qua phép dịch camera thế giới này.
  ctx.translate(-camera.x, 0);
  ctx.fillStyle = "#b58d60";
  ctx.fillRect(0, GROUND_Y, WORLD_W, VIEW_H - GROUND_Y);
  ctx.fillStyle = "#e2c393";
  ctx.fillRect(0, GROUND_Y, WORLD_W, 8);
  for (let x = 0; x <= WORLD_W; x += 200) {
    if (x < camera.x - 40 || x > camera.x + VIEW_W + 40) continue;
    ctx.fillStyle = "#715c48";
    ctx.fillRect(x, GROUND_Y + 12, 2, 24);
    ctx.font = "14px system-ui";
    ctx.fillText(String(x), x + 5, GROUND_Y + 31);
  }
  ctx.fillStyle = "#5b392d";
  for (const x of [800, 1600, 2600, 3800, 4600]) {
    // Cột mốc chỉ trang trí; bản minh họa không có va chạm với cột.
    if (x + 20 < camera.x || x > camera.x + VIEW_W) continue;
    ctx.fillRect(x, GROUND_Y - 65, 14, 65);
    ctx.fillStyle = "#f4dd97";
    ctx.fillRect(x - 12, GROUND_Y - 72, 40, 24);
    ctx.fillStyle = "#5b392d";
  }
  ctx.fillStyle = "#ffd15b";
  ctx.fillRect(player.x - player.halfWidth, GROUND_Y - player.height,
    player.halfWidth * 2, player.height);
  ctx.fillStyle = "#2b3440";
  ctx.fillRect(player.x + 5, GROUND_Y - 31, 5, 5);
  ctx.restore();
}
function render() {
  // Gán lại từ đầu, không scale cộng dồn qua các frame.
  ctx.setTransform(canvas.width / VIEW_W, 0, 0,
    canvas.height / VIEW_H, 0, 0);
  const sky = ctx.createLinearGradient(0, 0, 0, VIEW_H);
  sky.addColorStop(0, "#8abedd");
  sky.addColorStop(1, "#d1e5db");
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, VIEW_W, VIEW_H);
  for (const layer of backgroundLayers) drawRepeatingLayer(layer);
  drawWorld();
  if (!reducedInput.checked) drawRepeatingLayer(foregroundLayer);
  ctx.fillStyle = "#102c3cd9";
  ctx.fillRect(12, 12, 342, 34);
  ctx.fillStyle = "white";
  ctx.font = "16px system-ui";
  ctx.fillText(paused ? "Đang tạm dừng" : "Thế giới: 5000 | Vùng nhìn: 960", 23, 35);
}
function frame(now) {
  const rawDt = lastTime === null ? 0 : (now - lastTime) / 1000;
  lastTime = now;
  const dt = paused || document.hidden ? 0 : clamp(rawDt, 0, 0.05);
  if ((window.devicePixelRatio || 1) !== lastDpr) resizeCanvas();
  update(dt);
  render();
  statsClock += Math.max(0, rawDt);
  if (statsClock >= 0.15 || rawDt === 0) {
    stats.textContent = `Nhân vật x=${player.x.toFixed(1)}; ` +
      `camera x=${camera.x.toFixed(1)}; ` +
      `mây p=0.12, núi p=0.25, đồi p=0.55, cỏ p=1.2. ` +
      (reducedInput.checked ? "Đang giảm chuyển động nền." :
        (parallaxInput.checked ? "Parallax bật." : "Các lớp dùng p=1."));
    statsClock = 0;
  }
  requestAnimationFrame(frame);
}
const moveCodes = new Set(["ArrowLeft", "ArrowRight", "KeyA", "KeyD"]);
canvas.addEventListener("keydown", (event) => {
  if (moveCodes.has(event.code)) {
    event.preventDefault();
    keys.add(event.code);
  }
  if (event.code === "KeyR" && !event.repeat) resetScene();
});
canvas.addEventListener("keyup", (event) => {
  if (moveCodes.has(event.code)) {
    event.preventDefault();
    keys.delete(event.code);
  }
});
canvas.addEventListener("pointerdown", () => canvas.focus());
canvas.addEventListener("blur", () => keys.clear());
pauseButton.addEventListener("click", () => {
  paused = !paused;
  keys.clear();
  pauseButton.textContent = paused ? "Tiếp tục" : "Tạm dừng";
});
document.addEventListener("visibilitychange", () => {
  keys.clear();
  lastTime = null;
});
window.addEventListener("resize", resizeCanvas);
resizeCanvas();
requestAnimationFrame(frame);
</script>
</body>
</html>
```

### 7.2. Đọc bản minh họa theo luồng dữ liệu

**Khởi tạo:** tạo từng ảnh lớp trên một Canvas đệm bằng hình học đơn giản. Đỉnh trái và phải của dải núi có cùng độ cao, lớp đồi cũng vậy. Lớp trời luôn kín; mây và cỏ được phép có phần trong suốt. Hình họa là công cụ quan sát, không đại diện cho chất lượng tài nguyên thành phẩm.

**Cập nhật:** tính trục trái/phải, đổi tọa độ thế giới của nhân vật, chặn ở biên, tính đích camera và cập nhật camera thật. Sau đó chỉ phần gió được tích phân vào `drift`. Độ rộng chu kỳ lấy trực tiếp từ ảnh đệm vì ví dụ vẽ ảnh ở đúng tỷ lệ `1:1` trong đơn vị logic.

**Vẽ:** đặt lại biến đổi tỷ lệ bộ đệm, tô trời, vẽ các nền theo công thức parallax, vẽ thế giới qua phép `translate(-camera.x, 0)`, trả biến đổi bằng `restore`, rồi vẽ tiền cảnh và thông tin màn hình. `setTransform()` thay thế ma trận hiện tại thay vì nối thêm như `transform()`; cách dùng ở đây giúp tránh scale tích lũy. Xem [MDN: setTransform()](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/setTransform).

**Tái sử dụng hình ảnh:** `drawImage()` nhận được Canvas nguồn; ở đây mỗi lớp được vẽ lại từ ảnh đệm đã tạo, không dựng toàn bộ đa giác mỗi khung hình. Xem [MDN: drawImage()](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/drawImage). Ảnh đệm không tự giải quyết mọi chi phí; số lần vẽ, diện tích phủ và alpha vẫn cần đo khi có nhiều lớp lớn.

### 7.3. Vì sao `dt` có giới hạn?

`requestAnimationFrame()` sắp lịch callback trước lần vẽ tiếp theo của trình duyệt, không phải lời hứa luôn có `60` callback mỗi giây. Dùng timestamp để tính thời gian thay vì dịch cố định mỗi frame. Xem [MDN: requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame).

Ví dụ chặn `dt` ở `0,05 giây` và đặt lại mốc khi thay đổi trạng thái hiển thị. Đây là lựa chọn nguyên mẫu: sau một khoảng khựng dài, bỏ bớt thời gian thay vì để nhân vật nhảy xa. Nó **không phải** bộ mô phỏng fixed-step, không bảo đảm tái lập kết quả vật lý giữa các thiết bị và không dùng để suy ra đồng bộ mạng.

Công thức camera `alpha = 1 - exp(-8 * dt)` làm camera tiến dần về đích. Với **đích đứng yên**, cách viết này có tính chất suy giảm theo thời gian rõ ràng hơn một hằng số `lerp = 0,1` mỗi frame. Khi đích chuyển động và được lấy mẫu theo frame, đường camera vẫn có thể khác nhẹ ở các tần số cập nhật khác nhau. Parallax cần bám camera hiển thị nào thì dùng đúng camera đó; không cần tuyên bố toàn bộ trò chơi đã độc lập tuyệt đối với tốc độ khung hình.

### 7.4. Giới hạn có chủ ý

Bản minh họa chỉ có chuyển động ngang và mặt đất cố định; chưa có nhảy, hệ thống va chạm, âm thanh, bộ điều khiển cảm ứng hay gamepad. Các cột mốc không cản người chơi. Nội dung Canvas không tương đương một giao diện đầy đủ cho trình đọc màn hình; phần chữ và điều khiển HTML chỉ cung cấp thông tin và thao tác cơ bản.

Việc kiểm thử phần toán hoặc thực thi JavaScript với Canvas giả lập không thay thế việc xem hình trên trình duyệt thật. Khi dùng cho dự án, cần trực tiếp quan sát mép nối, độ rõ, focus bàn phím và hiệu năng trên thiết bị đích.

## 8. Kiểm chứng bằng số trước khi chỉnh mỹ thuật

### 8.1. Bộ kiểm thử thuần JavaScript

Khối này chạy độc lập bằng Node.js hoặc trong bảng điều khiển trình duyệt. Nó không cần DOM, không tải tài nguyên và không kiểm tra hình ảnh. Các kiểm tra bao gồm modulo âm, pha, độ phủ, chu kỳ và một trường hợp vận tốc cố định; không phải bộ kiểm tra toàn bộ engine.

```js
"use strict";
function positiveMod(value, period) {
  if (!Number.isFinite(value) || !Number.isFinite(period) || period <= 0) {
    throw new RangeError("Cần giá trị hữu hạn và chu kỳ dương");
  }
  return ((value % period) + period) % period;
}
function firstTileX(cameraX, factor, driftX, anchorX, width) {
  return -positiveMod(factor * cameraX - driftX - anchorX, width);
}
function positions(cameraX, factor, driftX, anchorX, width, viewWidth) {
  const start = firstTileX(cameraX, factor, driftX, anchorX, width);
  return Array.from({ length: Math.ceil(viewWidth / width) + 1 },
    (_, i) => start + i * width);
}
let checks = 0;
function assert(condition, message) {
  checks++;
  if (!condition) throw new Error(message);
}
function near(a, b, message) {
  assert(Math.abs(a - b) < 1e-7, message);
}
near(positiveMod(-10, 100), 90, "Số âm phải về pha dương");
near(positiveMod(-300, 300), 0, "Bội âm của chu kỳ");
near(firstTileX(100, 0.5, 0, 0, 300), -50, "Dấu camera");
near(firstTileX(-100, 0.5, 0, 0, 300), -250, "Camera âm");
near(firstTileX(800, 0.25, 40, 300, 500), -360,
  "Anchor và gió phải cùng quy ước");
// Điểm thật ở x=140; một bản sao tương đương của ảnh bắt đầu x=-360.
for (const width of [1, 32, 400, 800, 2000]) {
  for (const view of [320, 960, 1920]) {
    for (const factor of [-0.2, 0, 0.25, 1, 1.2]) {
      for (const camera of [-10000, -801, -1, 0, 1, 799, 9000]) {
        const xs = positions(camera, factor, 37, 13, width, view);
        const eps = 1e-7;
        assert(xs[0] <= eps && xs[0] > -width - eps,
          "Bản đầu phải phủ mép trái");
        assert(xs[xs.length - 1] + width >= view - eps,
          "Các bản phải phủ đến mép phải");
        for (let i = 1; i < xs.length; i++) {
          near(xs[i] - xs[i - 1], width, "Khoảng cách đúng chu kỳ");
        }
        near(firstTileX(camera, factor, 37 + width, 13, width),
          xs[0], "Dịch gió một chu kỳ phải cho cùng bố cục");
      }
    }
  }
}
for (const fps of [30, 60, 120]) {
  let x = 100;
  const dt = 1 / fps;
  for (let i = 0; i < fps * 2; i++) x += 260 * dt;
  near(x, 620, "Sau hai giây: 100 + 260 * 2");
}
let rejected = false;
try { positiveMod(3, 0); } catch (e) { rejected = e instanceof RangeError; }
assert(rejected, "Chu kỳ bằng không phải bị từ chối");
console.log(`PASS: ${checks} kiểm tra toán và độ phủ`);
```

Bộ kiểm thử cố tình có chu kỳ nhỏ hơn nhiều vùng nhìn để bắt lỗi “chỉ vẽ hai bản”. Nó cũng có hệ số âm để kiểm chứng công thức, dù thiết kế mặc định không dùng hiệu ứng ngược. Chứng minh không hở theo hình học không chứng minh ảnh nguồn ghép cạnh đẹp hoặc GPU lấy mẫu đúng như mong muốn.

### 8.2. Quy trình quan sát thủ công

| Tình huống | Thao tác | Kết quả cần thấy |
|---|---|---|
| Camera chưa theo nhân vật | Từ đầu màn đi một đoạn ngắn | Mốc thế giới đổi theo camera khi camera bắt đầu dịch; nền không lấy trực tiếp vận tốc nhân vật |
| Đi sang phải | Giữ phải qua nhiều mốc `200` | Núi trượt chậm hơn đồi, đồi chậm hơn mặt đất |
| Đảo hướng | Đi trái sau một đoạn phải | Lớp nền đảo chiều theo camera, không tiếp tục trôi sai hướng |
| Đứng yên | Nhả phím và đợi camera ổn định | Núi và đồi đứng yên; mây vẫn có gió |
| Camera ở biên phải | Đi đến cuối thế giới | Camera không vượt `4040`; nhân vật có thể tiến về mép vùng nhìn |
| Tạm dừng | Bấm nút rồi đợi | Không tăng vị trí nhân vật, camera hoặc drift |
| Mất focus | Giữ phải rồi bấm ra ngoài | Không bị kẹt phím chạy mãi |
| Giảm chuyển động | Bật tùy chọn | Nền không phản ứng với camera, gió dừng, tiền cảnh ẩn |
| Đổi kích thước | Thu nhỏ rồi mở rộng cửa sổ | Vùng nhìn logic vẫn `960 × 540`, không lộ vùng trắng |
| Tắt parallax | Bỏ chọn rồi di chuyển | Các lớp trang trí dùng `p = 1`, còn mây vẫn có drift riêng |

Để phân biệt lỗi của công thức với lỗi của tài nguyên, có thể tạm vẽ một đường viền đỏ quanh mỗi bản sao. Nếu các khung chữ nhật nối kín nhưng đường núi gãy, lỗi thuộc nội dung ảnh. Nếu các khung tách nhau, kiểm tra chu kỳ, scale và transform trước khi sửa ảnh.

## Lỗi thường gặp và cách sửa

### Lỗi 1. Núi đi nhanh hơn mặt đất dù hệ số nhỏ

**Dấu hiệu:** `p = 0,2` nhưng camera đi `100` thì núi đi gần `120`.

**Nguyên nhân thường gặp:** lớp đã nằm dưới camera thế giới và còn trừ thêm `0,2 * cameraX`. Lượng trừ thành `1,2 * cameraX`.

**Cách sửa và kiểm tra:** bỏ phép trừ camera cục bộ nếu đã dùng biến đổi cha, rồi bù bằng `+(1 - p) * cameraX`; hoặc chuyển lớp ra không gian màn hình và chỉ dùng `anchorX - p * cameraX`. Dừng gió, ghi vị trí một chi tiết ở hai camera cách nhau `100`: với `p = 0,2`, chênh lệch đúng là `-20`, không phải `-120`.

### Lỗi 2. Nền trôi khi camera đã chạm biên

**Dấu hiệu:** nhân vật chạy gần mép phải, mặt đất dừng nhưng núi vẫn lùi.

**Nguyên nhân:** dùng vị trí/vận tốc nhân vật hoặc camera đích chưa giới hạn, thay vì camera thực đang vẽ.

**Cách sửa:** tính `camera.x` một lần sau giới hạn, dùng nó thống nhất cho lớp chơi và nền. Nếu mây còn trôi vì gió, đó có thể là hành vi đúng, cần tắt `speed` để chẩn đoán.

### Lỗi 3. Một vệt hở xuất hiện đúng khi quay trái

**Dấu hiệu:** đi phải ổn nhưng đi trái hoặc camera âm thì lộ nền sau.

**Nguyên nhân:** dùng `%` trực tiếp rồi giả định pha luôn dương; hoặc chỉ bọc lại khi `x < -W` mà không có trường hợp đi ngược.

**Cách sửa:** dùng modulo dương tính từ camera hiện tại; kiểm thử cả `-W - 1`, `-1`, `0`, `W - 1`, `W`, `W + 1`. So sánh độ phủ trước khi đổi số lượng bản sao.

### Lỗi 4. Đi lâu bị nhảy hoặc nền có tốc độ khác giữa các máy

**Dấu hiệu:** một máy nhanh làm mây trôi nhanh; sau khi mở lại tab, nhân vật nhảy xa.

**Nguyên nhân:** tăng offset một lượng cố định mỗi frame, dùng mili giây như giây hoặc cộng toàn bộ khoảng nghỉ vào một bước lớn.

**Cách sửa:** ghi rõ vận tốc theo đơn vị/giây, dùng `dt` giây và có chính sách cho tạm dừng/khựng. Với phần mô phỏng thực sự cần ổn định, lựa chọn fixed-step riêng; không biến một hiệu ứng nền thành lý do thay đổi luật thời gian toàn game.

### Lỗi 5. Đổi kích thước xong hình mờ hoặc toàn cảnh bị phóng dần

**Dấu hiệu:** canvas rõ lúc đầu nhưng mỗi lần resize lại to thêm; hoặc chữ mờ dù bố cục đúng.

**Nguyên nhân:** chỉ thay CSS mà không xem xét bộ đệm, hay gọi `scale(dpr, dpr)` chồng lên ma trận cũ qua nhiều lần vẽ.

**Cách sửa:** tách kích thước logic và bộ đệm; gán biến đổi từ đầu; cân bằng `save/restore`. Khi đổi `canvas.width` hoặc `canvas.height`, trạng thái context được đặt lại, nên thiết lập lại những trạng thái cần cho lần vẽ sau. Không dùng DPR làm hệ số camera.

### Lỗi 6. Nhân vật có vẻ trượt hoặc môi trường gây hiểu sai va chạm

**Dấu hiệu:** mép nền tảng nhìn thấy không trùng vị trí đứng; một bụi cây dường như va chạm từ xa.

**Nguyên nhân:** đã áp dụng parallax cho vật gameplay, hoặc dùng cùng hình thức cho trang trí và collider.

**Cách sửa:** vẽ debug collider bằng đúng camera thế giới. Bề mặt có tác dụng gameplay phải khớp hình ảnh tương tác. Nền xa chỉ mô tả không gian; không tạo luật chơi dựa vào vị trí màn hình đã bị parallax.

### Lỗi 7. Tiền cảnh đẹp trong ảnh chụp nhưng khó chơi

**Dấu hiệu:** người chơi bỏ lỡ vật cần nhặt hoặc điểm đáp vì lá cây chạy qua che tầm nhìn.

**Nguyên nhân:** tối ưu bố cục tĩnh mà chưa thử chuyển động, hoặc dùng tương phản tiền cảnh cao hơn mục tiêu chính.

**Cách sửa:** cho tiền cảnh ở vùng ít thông tin quan trọng, giảm alpha có chọn lọc, giảm mật độ hoặc ẩn khi che khu vực thiết yếu. Đánh giá ở tốc độ chơi thật; không chỉ dựa vào một ảnh đẹp.

## 9. Hiệu năng và độ ổn định của hệ thống lớp

### 9.1. Đừng vẽ theo chiều dài cả thế giới

Thế giới dài `100000 đơn vị` không có nghĩa phải dựng hàng nghìn bản mây rồi giữ chúng trong danh sách. Một lớp tuần hoàn chỉ cần offset pha và số bản đủ phủ vùng nhìn. Số lượng bản vẽ phụ thuộc `viewWidth / repeatWidth`, không phụ thuộc tổng quãng đường đã đi.

Đối với các vật trang trí hữu hạn của thế giới, chỉ đưa vào lượt vẽ những vật giao vùng nhìn hoặc vùng đệm cần thiết. Trong ví dụ, các cột mốc ngoài khung được bỏ qua. Đây là loại bỏ đối tượng không cần vẽ, không phải xóa chúng khỏi mô phỏng.

### 9.2. Chi phí không chỉ nằm ở số đối tượng

Nhiều lớp trong suốt phủ toàn màn hình có thể tạo chi phí hòa trộn lớn dù mỗi lớp chỉ vài bản ảnh. Ảnh rất lớn tốn bộ nhớ; ảnh quá nhỏ lặp nhiều lần có thể tăng số lệnh vẽ và làm lộ mẫu lặp.

Một ước lượng thô cho bộ đệm RGBA không nén là:

```text
memoryBytes ≈ widthPixels * heightPixels * 4
```

Canvas `1920 × 1080` cần khoảng `8.29 MB` cho một vùng màu RGBA theo công thức này, chưa tính bộ đệm phụ, bản sao hay chi tiết triển khai. Tăng cả hai chiều gấp đôi làm diện tích tăng bốn lần. Vì vậy giới hạn DPR là một lựa chọn đánh đổi chất lượng lấy chi phí; không nên giả định “càng nhiều pixel càng tốt” trên mọi máy.

### 9.3. Một thứ tự tối ưu hóa có căn cứ

1. Xác định thiết bị, độ phân giải và mức chuyển động muốn hỗ trợ.
2. Đo thời gian khung hình ở cảnh nhiều lớp nhất, không chỉ đầu màn.
3. Kiểm tra có dựng lại tài nguyên tĩnh hay cấp phát mảng lớn liên tục không.
4. Kiểm tra ảnh có diện tích quá lớn, nhiều vùng alpha rỗng hoặc số lớp phủ kín quá nhiều không.
5. Thử giảm lớp gần giống nhau, giảm độ phân giải lớp xa hoặc hạ DPR, rồi so sánh hình ảnh.
6. Chỉ sau khi đo mới chọn atlas, gộp lớp tĩnh hay đổi cách kết xuất.

Không gộp hai lớp có hệ số parallax khác nhau thành một ảnh rồi mong giữ nguyên chuyển động tương đối. Có thể gộp các thành phần cùng chuyển động, cùng thứ tự và không cần thay đổi độc lập.

### 9.4. Thế giới rất dài và độ chính xác số

Modulo giữ `drift` trong một chu kỳ giúp offset tự chạy không tăng vô hạn. Tuy vậy camera hay vị trí thế giới quá lớn vẫn có thể làm mất độ chính xác phần lẻ. Công thức không cứu được thông tin đã mất khi trừ hai số lớn gần nhau.

Với dự án dài bất thường, có thể dùng gốc tọa độ cục bộ theo khu vực, kết hợp chỉ số khu vực với tọa độ nhỏ bên trong. Việc đổi gốc phải thực hiện nhất quán cho camera và các đối tượng liên quan, đồng thời giữ pha nền liên tục. Đây là bước mở rộng kiến trúc; nguyên mẫu `5000 đơn vị` chưa cần cơ chế đó.

## 10. Liên hệ engine và chế độ nhiều người

### 10.1. Chuyển ý tưởng sang engine

Tìm ba khả năng, không chỉ một tên thành phần:

- Mỗi lớp có tỷ lệ nhận chuyển động camera.
- Có kích thước lặp theo trục và offset riêng.
- Có cách bỏ qua camera hoặc dùng một lớp vẽ màn hình riêng.

Ví dụ, **Godot 4.5** có `Parallax2D` với `scroll_scale`, `scroll_offset`, `repeat_size` và `autoscroll`. Tài liệu mô tả `autoscroll` theo pixel/giây và `scroll_scale` điều khiển mức phản ứng với camera. Đây là đối chiếu khái niệm, không phải hướng dẫn cấu hình cho mọi phiên bản. Xem [Godot 4.5: Parallax2D](https://docs.godotengine.org/en/4.5/classes/class_parallax2d.html).

Khi dùng ảnh có scale, xác minh kích thước chu kỳ thực tế thay vì mặc định engine tự suy ra đúng mọi tỷ lệ. Tài liệu [Godot 4.5: 2D Parallax](https://docs.godotengine.org/en/4.5/tutorials/2d/2d_parallax.html) có phần giải thích việc ảnh phủ vùng nhìn và kích thước lặp. Nếu dự án dùng phiên bản khác, tra đúng tài liệu của phiên bản đó, đừng thay tên node trong một hướng dẫn cũ rồi coi như đã chuyển đổi hoàn chỉnh.

### 10.2. Nhiều người không có nghĩa mọi camera giống nhau

Hai người chơi có thể cùng nhìn một màn chơi nhưng camera ở hai nơi khác nhau. Nền parallax theo camera là kết quả trình bày cục bộ của từng người. Thông thường không cần gửi tọa độ từng bản mây qua mạng mỗi frame.

Cần phân biệt:

- **Trang trí cục bộ:** camera, pha lặp và chất lượng hình ảnh có thể khác mà luật chơi không đổi.
- **Tài nguyên/tùy chọn chung:** nếu muốn các máy có cùng bầu trời, có thể chia sẻ cấu hình hoặc hạt giống tạo cảnh.
- **Sự kiện ảnh hưởng gameplay:** nếu một vật thực sự chặn đường hoặc gây tác dụng trong luật chơi, phải xử lý như trạng thái thế giới, không giấu nó trong lớp nền cục bộ.
- **Gió mang ý nghĩa luật chơi:** nếu gió tác động nhân vật, giá trị mô phỏng của gió cần được định nghĩa riêng. Tốc độ mây trang trí chỉ là cách biểu đạt, không phải nguồn sự thật tự phát sinh lực.

Khi phát lại hoặc chụp kiểm thử, muốn hình nền khớp nhau thì cần kiểm soát thêm camera, thời gian trình bày và tùy chọn giảm chuyển động. Chỉ đồng bộ vị trí nhân vật không tự đảm bảo mọi pixel giống nhau.

## Bài thực hành

### Bài 1. Tính độ dời, không đoán bằng cảm giác

Một lớp có `anchorX = 240`, `p = 0,3`, camera mốc bằng `0`. Ở thời điểm đầu, `cameraX = 600`, `driftX = 15`. Sau đó camera đến `750`, drift đến `21`.

1. Tính vị trí màn hình đầu và cuối của điểm neo.
2. Tính riêng đóng góp camera và đóng góp drift vào độ dời.
3. Nếu camera đứng yên ở `750` nhưng drift tăng thêm `9`, điểm neo đi theo hướng nào?

### Bài 2. Số bản sao và camera âm

Vùng nhìn rộng `1280`, chu kỳ `W = 512`, `p = 0,5`, `cameraX = -90`, `anchorX = 0`, `driftX = 0`.

1. Tính pha dương và vị trí bản đầu.
2. Tính số bản sao theo công thức cận trên.
3. Liệt kê các vị trí vẽ và chứng minh phủ đủ mép phải.
4. Nêu vì sao chỉ vẽ hai bản sẽ thất bại trong ca này.

### Bài 3. Ảnh núi hữu hạn

Thế giới rộng `8000`, vùng nhìn rộng `1000`, camera từ `0` đến `7000`. Một lớp có `p = 0,2`, không drift, neo ở `0`.

1. Chiều rộng ảnh sau scale tối thiểu là bao nhiêu?
2. Nếu ảnh nguồn rộng `1200 pixel`, vẽ tỷ lệ `2` thì có đủ không?
3. Nếu giữ ảnh rộng `1800 đơn vị`, hệ số lớn nhất còn phủ đủ là bao nhiêu?

### Bài 4. Chẩn đoán trừ camera hai lần

Một đối tượng con của nút thế giới chịu biến đổi `-cameraX`. Lập trình viên đặt tọa độ cục bộ của nền là `baseX - 0,4 * cameraX` và thấy nền chạy quá nhanh.

1. Viết công thức màn hình thực tế.
2. Camera tăng `200` thì lớp dịch bao nhiêu?
3. Sửa biểu thức cục bộ để nền thực sự dùng `p = 0,4` mà vẫn giữ dưới nút thế giới.

### Bài 5. Thay đổi nguyên mẫu có kiểm soát

Cho một cảnh Canvas với vùng nhìn logic `960 × 540`, thế giới rộng `5000`, camera mép trái trong `[0, 4040]`; lớp núi có `p = 0,25`, đồi có `p = 0,55`. Tạo một thành phần thành phố dùng hình chữ nhật trên Canvas đệm, không tải ảnh ngoài, và hàm vẽ lặp nhận camera làm đầu vào. Có thể tích hợp vào nguyên mẫu, nhưng thành phần phải kiểm thử được độc lập từ các dữ kiện này.

Yêu cầu:

- Chu kỳ `600`, hệ số `0,4`, không tự trôi.
- Hai mép ghép được, không có tòa nhà bị cắt nửa một cách vô ý.
- Thứ tự vẽ sau núi và trước đồi.
- Không thêm collider, không thay tốc độ nhân vật.
- Còn phủ kín khi đi cả hai hướng và khi cửa sổ thay đổi.
- Ghi lại một trường hợp giúp phân biệt lỗi tài nguyên với lỗi vị trí lặp.

Không chỉ báo “trông ổn”. Hãy ghi camera thử, số bản vẽ, chu kỳ thực tế và ảnh chụp hoặc mô tả vết nối ở tình huống cụ thể.

### Bài 6. Đánh giá trải nghiệm, không chỉ tính đúng

Cho màn đi cảnh rộng `5000`, vùng nhìn `960 × 540`, tốc độ nhân vật `260 đơn vị/giây`, mặt đất tại `y = 440` và mục tiêu `12 × 12` ở `x = 1800`, ngay trên mặt đất. Thiết kế hai cấu hình cho cùng màn: cấu hình có chiều sâu rõ và cấu hình giảm chuyển động nền. Với mỗi cấu hình, nêu hệ số của mây, núi, đồi, tiền cảnh; cách xử lý drift và độ tương phản của lớp chơi.

Dùng đoạn đường đi qua mục tiêu đã cho. Mô tả phép thử để biết cấu hình có làm mục tiêu khó phát hiện hơn không, và ít nhất một điều chỉnh không thay đổi luật va chạm. Không suy ra chất lượng trải nghiệm chỉ từ việc các phép tính đều PASS.

## Đáp án gợi ý bài thực hành

<details>
<summary>Bài 1: vị trí và hai nguồn độ dời</summary>

- Đầu: `240 - 0,3 * 600 + 15 = 75`.
- Cuối: `240 - 0,3 * 750 + 21 = 36`.
- Phần camera: `-0,3 * (750 - 600) = -45`.
- Phần drift: `21 - 15 = +6`.
- Tổng: `-45 + 6 = -39`, đúng bằng `36 - 75`.
- Nếu camera đứng yên và drift tăng `9`, điểm neo từ `36` sang `45`, tức dịch phải `9`.

</details>

<details>
<summary>Bài 2: pha âm và độ phủ</summary>

`phase = 0,5 * (-90) = -45`. Pha dương là `467`, nên `startX = -467`.

Số bản là `ceil(1280 / 512) + 1 = 4`. Các vị trí:

```text
-467, 45, 557, 1069
```

Mép phải cuối là `1069 + 512 = 1581`, lớn hơn `1280`. Các bản kề nhau đúng `512`, nên không có khe hình học. Hai bản chỉ phủ đến `45 + 512 = 557`, thiếu nhiều vùng bên phải. Phần thiếu không thể được sửa bằng đổi dấu camera.

</details>

<details>
<summary>Bài 3: phủ một dải hữu hạn</summary>

`Lmin = 1000 + 0,2 * 7000 = 2400` đơn vị. Ảnh `1200` vẽ tỷ lệ `2` có chiều rộng `2400`, vừa đủ theo mô hình không có đệm và không drift.

Nếu ảnh chỉ rộng `1800`, cần `1000 + p * 7000 <= 1800`, tức `p <= 800 / 7000 ≈ 0,114286`. Điều này giả định `p >= 0`, camera không vượt khoảng đã cho và neo là `0`. Cần kiểm tra thêm việc phóng ảnh có làm giảm chất lượng không; phủ đủ không đồng nghĩa hình đẹp.

</details>

<details>
<summary>Bài 4: bù đúng biến đổi cha</summary>

Công thức thực tế là `screenX = baseX - 0,4 * cameraX - cameraX = baseX - 1,4 * cameraX`. Camera tăng `200` thì nền dịch trái `280`.

Tọa độ cục bộ cần dùng `baseX + (1 - 0,4) * cameraX`, tức `baseX + 0,6 * cameraX`. Sau biến đổi cha, còn `baseX - 0,4 * cameraX`. Một cách khác là đưa nền ra không gian màn hình và trừ trực tiếp `0,4 * cameraX`; không dùng cả hai cách đồng thời.

</details>

<details>
<summary>Bài 5: tiêu chí đối chiếu phần mở rộng</summary>

Có thể tạo ảnh đệm `600 × 540`, vẽ các tòa nhà nằm trọn trong chu kỳ, để mép trái/phải cùng trạng thái nền trong suốt hoặc cùng đường chân trời. Thêm bản ghi vào giữa núi và đồi với `factor: 0.4`, `speed: 0`, `drift: 0`, `anchor: 0`.

Với vùng nhìn `960`, số bản cần theo cận trên là `ceil(960 / 600) + 1 = 3`. Ở camera `1000`, không drift, `startX = -(400 mod 600) = -400`, nên vẽ tại `-400`, `200`, `800`; mép phải cuối là `1400`.

Đường viền các ảnh đệm nối kín mà hình nhà vẫn bị đứt là dấu hiệu cần sửa tài nguyên. Nếu giữa các khung có khoảng trống, xem lại chu kỳ vẽ hoặc scale. Không thay chu kỳ ngẫu nhiên để che lỗi đường bao.

</details>

<details>
<summary>Bài 6: một hướng trả lời có cơ sở</summary>

Cấu hình chiều sâu có thể dùng mây `0,1`, núi `0,25`, đồi `0,55`, tiền cảnh `1,15`; cho mây drift `12 đơn vị/giây`, các lớp khác drift bằng `0`, và giữ tương phản nền thấp hơn vật mục tiêu. Cấu hình giảm chuyển động có thể dùng `p = 0` cho mây, núi và đồi, dừng mọi drift và tắt tiền cảnh. Trong cả hai cấu hình, lớp chơi vẫn dùng `p = 1`, nhân vật vẫn đi `260 đơn vị/giây`, mục tiêu giữ kích thước `12 × 12` và vị trí `x = 1800`; chỉ phần trình bày thay đổi, không thay luật va chạm.

Một phép thử nhỏ: cùng đoạn đường, cùng mục tiêu, cùng tốc độ nhân vật, cho người chơi lần lượt dùng hai cấu hình theo thứ tự thay đổi giữa các lượt. Ghi số lần bỏ sót và thời gian phát hiện, đồng thời hỏi cảm giác khó chịu. Kết quả ít lượt chỉ gợi ý, chưa đủ kết luận cho mọi người dùng. Nếu tiền cảnh che mục tiêu, giảm mật độ hoặc đưa nó xuống thấp, không thay collider để làm người chơi “dễ nhặt” mà che nguyên nhân hình ảnh.

</details>

## Câu hỏi tự kiểm tra

1. Khi camera không dịch nhưng nhân vật vẫn đi trong vùng nhìn, tại sao không nên lấy vận tốc nhân vật để cuộn núi?
2. Một lớp có `p = 0` có nhất thiết đứng yên tuyệt đối trên màn hình không? Nêu điều kiện để kết luận.
3. Tại sao thứ tự vẽ và hệ số parallax cần là hai thuộc tính riêng, ngay cả khi lớp xa thường vẽ trước?
4. Vì sao điểm bắt đầu bản lặp có thể nhảy một chu kỳ mà người chơi không thấy cảnh giật?
5. Bộ kiểm thử độ phủ đều PASS nhưng vẫn có vệt tối ở mép nối bán trong suốt. Nên kiểm tra gì trước khi tăng số bản sao?
6. Hai máy có cùng trạng thái gameplay nhưng camera và tùy chọn giảm chuyển động khác nhau. Có cần gửi vị trí mỗi bản mây qua mạng để luật chơi nhất quán không?

<details>
<summary>Đáp án tự kiểm tra 1–6</summary>

1. **Không dùng nhân vật thay camera:** parallax mô tả thay đổi điểm nhìn, không mô tả quãng đường nhân vật. Nếu camera còn đứng yên, phần dịch do camera bằng không; dùng vận tốc nhân vật sẽ làm núi trôi sai, đặc biệt khi camera chạm biên.
2. **Không nhất thiết:** `p = 0` chỉ triệt phần phụ thuộc camera theo trục đã xét. Drift, thay đổi anchor hoặc một biến đổi cha khác vẫn có thể làm lớp chuyển động; chỉ đứng yên khi các thành phần đó cũng cố định và không có camera áp dụng thêm.
3. **Hai trách nhiệm khác nhau:** hệ số quyết định độ dời biểu kiến, thứ tự quyết định che khuất. Sương có thể dùng `p = 0` nhưng vẫn vẽ trên nhân vật; suy thứ tự từ hệ số sẽ phá thiết kế đó hoặc che mất thông tin gameplay.
4. **Đổi đại diện, không đổi hình tuần hoàn:** modulo chọn một bản sao tương đương. Khi điểm bắt đầu nhảy đúng `W`, chỉ số bản sao đổi; nếu họa tiết hai cạnh khớp và luôn phủ đủ, tập hình nhìn thấy không đổi. Lấy điểm bắt đầu này làm tọa độ vật lý thì lại tạo bước nhảy sai.
5. **Kiểm tra tài nguyên và lấy mẫu:** quan sát alpha/màu hai cạnh, scale, atlas và cách làm tròn. Các bản chồng nhau có thể làm alpha đậm hơn; tăng số bản không sửa đường biên ảnh và có thể tăng chi phí. Dùng đường viền khung để tách lỗi hình học khỏi lỗi texel.
6. **Thông thường không:** nền trang trí là kết quả trình bày cục bộ, không quyết định collider hay lực. Nếu cần phát lại hoặc hình nền giống nhau thì chia sẻ cấu hình, seed và thời gian trình bày thích hợp; nếu gió ảnh hưởng gameplay thì đồng bộ giá trị mô phỏng của gió riêng, không lấy vị trí mây làm nguồn luật chơi.

</details>

## Checklist trước khi xuất bản

- [ ] Tôi nói rõ camera biểu diễn tâm hay mép trái và mọi hàm dùng cùng quy ước.
- [ ] Tôi phân biệt `cameraX`, `targetCameraX`, tọa độ thế giới và tọa độ màn hình.
- [ ] Tôi giải thích được `p = 0`, `p = 1` và `p > 1` trong chính công thức đang dùng.
- [ ] Tôi kiểm thử dấu bằng một lần dịch camera có số đo, thay vì đoán từ tên thuộc tính.
- [ ] Tôi không trừ camera hai lần qua cả biến đổi cha và công thức lớp.
- [ ] Tôi dùng modulo dương và số bản sao đủ cho vùng nhìn, kể cả camera âm.
- [ ] Tôi dùng chiều rộng chu kỳ sau scale và kiểm tra cả alpha ở hai cạnh ảnh.
- [ ] Tôi không lấy offset đã modulo làm tọa độ va chạm hay vận tốc thế giới.
- [ ] Tôi dùng camera thực sự hiển thị để tính mọi lớp phụ thuộc camera.
- [ ] Tôi giữ vật tương tác trong hệ tọa độ gameplay, không gắn luật chơi vào nền trang trí.
- [ ] Tôi có chính sách khi mất focus, tạm dừng, khựng và đổi kích thước.
- [ ] Tôi đo hiệu năng và kiểm tra khả năng đọc cảnh ở tốc độ chơi thật.
- [ ] Tôi ghi rõ những gì mới kiểm thử bằng toán và những gì còn phải xem trên trình duyệt hoặc thiết bị thật.

## Ghi nhớ

**Điểm chốt:** hãy coi parallax là một phép biến đổi trình bày có dữ liệu rõ ràng: camera nào, hệ số nào, offset riêng nào, chu kỳ nào và thứ tự vẽ nào. Khi các phần đó tách bạch, cảnh có chiều sâu mà luật chơi vẫn đơn giản, kiểm chứng được và không bị hình nền chi phối.

## Tài liệu tham khảo

Các liên kết sau là tài liệu chính thức của API hoặc engine, dùng để đối chiếu hành vi cụ thể, không phải yêu cầu cài thêm công cụ:

1. [MDN: requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame) — callback hoạt họa và timestamp; đọc khi thay đổi vòng lặp thời gian.
2. [MDN: CanvasRenderingContext2D.setTransform()](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/setTransform) — đặt ma trận; đọc khi kết hợp camera với tỷ lệ bộ đệm.
3. [MDN: CanvasRenderingContext2D.drawImage()](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/drawImage) — nguồn ảnh và kích thước vẽ; đọc khi thay ảnh đệm bằng ảnh tài nguyên.
4. [MDN: devicePixelRatio](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio) — phân biệt CSS pixel và pixel thiết bị.
5. [Godot 4.5: Parallax2D](https://docs.godotengine.org/en/4.5/classes/class_parallax2d.html) — đối chiếu một triển khai engine có sẵn.
6. [Godot 4.5: 2D Parallax](https://docs.godotengine.org/en/4.5/tutorials/2d/2d_parallax.html) — tham khảo vấn đề độ phủ, scale và lặp nền khi chuyển sang engine này.
