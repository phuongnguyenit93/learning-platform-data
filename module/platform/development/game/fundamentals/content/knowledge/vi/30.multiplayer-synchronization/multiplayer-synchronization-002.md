# Nội suy trạng thái đối tượng từ dữ liệu mạng

> **Trọng tâm bài học:** dựng tư thế của một đối tượng ảo tại thời điểm nguồn xác định bằng hai snapshot hợp lệ bao quanh thời điểm đó, không chạy theo thứ tự nhận. **Nguyên tắc cốt lõi:** tách đồng hồ, dữ liệu có thẩm quyền và tư thế trình bày; khi thiếu đầu mút hoặc mất tính liên tục, trả chế độ giữ/chờ tường minh thay vì bịa chuyển động.

## Mục tiêu học tập

- Phân biệt thời điểm mô phỏng, thời điểm nhận và thời điểm cần hiển thị.
- Tính hệ số nội suy từ dấu thời gian thay vì từ thứ tự đến.
- Giải thích độ trễ đệm đổi lấy cơ hội có đủ hai đầu mút như thế nào.
- Xử lý mẫu đảo thứ tự, mẫu trùng, khoảng trống lớn, đổi vòng đời và dịch chuyển tức thời.
- Nội suy góc quay qua mốc 0° mà không đi một vòng sai hướng.
- Viết và kiểm tra bộ lấy mẫu độc lập với tốc độ gọi hàm dựng hình.
- Nói rõ kết quả kiểm thử số chứng minh điều gì và chưa chứng minh điều gì.

## 1. Bối cảnh và phạm vi

Một xe chở khay cây ảo đi trong nhà kính của trò chơi hợp tác. Máy mô phỏng tạo trạng thái đều đặn, nhưng bản hiển thị ở máy khác nhận được chúng thành từng đợt. Nếu đặt xe ngay vào từng vị trí vừa đến, xe có thể đứng lại rồi nhảy, dù chuyển động ở nguồn rất đều.

Bài này xây dựng **bộ đệm nội suy theo thời điểm nguồn**: lưu các ảnh chụp trạng thái, chọn hai ảnh bao quanh một thời điểm hiển thị và dựng tư thế nằm giữa chúng. Mục tiêu không phải làm đường đi “mượt bằng mọi giá”, mà là hiển thị một quá khứ ngắn, có quy tắc và có thể kiểm tra bằng số.

**Kiến thức nền:** đối tượng và mảng JavaScript, vòng lặp cập nhật, tọa độ phẳng, phép nội suy tuyến tính. Ví dụ dùng Node.js với mô-đun có sẵn `node:assert/strict`, không cần cài gói bên ngoài.

**Phạm vi:** mọi dữ liệu trong bài là mảng số tạo sẵn trong bộ nhớ cho xe, khay cây và bàn xoay ảo. Không mở kết nối, không gửi gói, không điều khiển phần cứng và không theo dõi người thật. Các tên “nguồn”, “nhận”, “trễ” là vai trò trong một mô hình học tập.

## 2. Vấn đề không nằm ở công thức lerp

### 2.1. Đều ở nguồn không có nghĩa đều ở nơi nhận

Giả sử xe ảo đi theo trục x với vận tốc 10 đơn vị/giây. Nguồn lấy một ảnh chụp sau mỗi 100 ms:

| Thứ tự nguồn | Thời điểm nguồn t, ms | x | Thời điểm nhận giả lập, ms |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 40 |
| 1 | 100 | 1 | 155 |
| 2 | 200 | 2 | 230 |
| 3 | 300 | 3 | 390 |
| 4 | 400 | 4 | 445 |
| 5 | 500 | 5 | 570 |
| 6 | 600 | 6 | 630 |
| 7 | 700 | 7 | 745 |

Hai cột thời gian tạm dùng chung gốc chỉ để tính ví dụ. Ở ứng dụng thật, không được mặc định đồng hồ hai máy có cùng gốc.

Nếu hiển thị ngay mẫu mới nhất, tại thời điểm nhận 230 ms xe nhảy đến x = 2, rồi giữ ở đó đến 390 ms mới nhảy đến x = 3. Khoảng nhận 160 ms này không có nghĩa xe nguồn đã giảm tốc. Sự không đều của quá trình nhận đã bị biến thành chuyển động nhìn thấy.

Ý tưởng giữ lại các snapshot rồi dựng trạng thái nằm giữa hai snapshot là trọng tâm của bài gốc [Snapshot Interpolation của Glenn Fiedler](https://gafferongames.com/post/snapshot_interpolation/). Tác giả giải thích vai trò của đệm trong việc hấp thụ nhịp đến không đều và cái giá là thêm trễ hiển thị. Đây là nguyên lý, không phải bằng chứng rằng một tốc độ gửi hay một độ trễ cụ thể phù hợp mọi trò chơi.

### 2.2. Phát lại quá khứ có chủ đích

Ký hiệu:

- `S`: ước lượng “bây giờ” trên trục thời gian nguồn, đơn vị ms.
- `D`: độ trễ hiển thị chủ đích, cũng bằng ms.
- `r = S - D`: thời điểm nguồn muốn dựng trên màn hình.
- `a`, `b`: hai snapshot liên tiếp theo thời điểm nguồn, sao cho `a.t <= r <= b.t`.

Ở `S = 250`, nếu `D = 200` thì `r = 50`. Mẫu t = 0 và t = 100 đều đã đến; xe có thể hiển thị ở x = 0,5. Ta không dự báo xe ở t = 250. Ta tái dựng tư thế của xe ở t = 50.

Ở `S = 350`, nếu `D = 80` thì `r = 270`. Mẫu t = 300 chưa đến vì thời điểm nhận của nó là 390. Không có đầu mút bên phải. Dùng đúng công thức lerp cũng không thể tạo ra dữ liệu chưa biết.

**Mấu chốt:** nội suy cần hai đầu mút hợp lệ trên cùng trục thời gian. “Luôn có snapshot gần nhất” chưa đủ.

## 3. Ba chiếc đồng hồ không được trộn lẫn

### 3.1. Thời điểm nguồn

Trường `t` biểu diễn thời điểm mô phỏng mà snapshot mô tả, không phải lúc callback xử lý nó chạy. Một snapshot bị chậm trên đường đi vẫn giữ nguyên `t`.

Trong giao thức đồ chơi của bài, `t` là số nguyên ms tính từ đầu vòng đời đồng hồ, tối đa 10^9 ms. Đây là giới hạn cố ý để giữ miền số nhỏ, không phải định dạng thời gian phổ quát. Nếu engine dùng tick, trước hết đổi tick sang một đơn vị thống nhất hoặc tính toàn bộ bằng tick; không lấy hiệu một giá trị tick với một giá trị giây.

Thứ tự `seq` trong ví dụ tăng cùng `t` nhưng không cần liên tiếp. Mất snapshot có thể tạo khoảng nhảy 7 → 10. Hợp đồng này do bài tự đặt; không được suy ra rằng mọi giao thức có số thứ tự đều dùng cùng quy tắc.

### 3.2. Thời điểm nhận cục bộ

Thời điểm nhận hữu ích để đo nhịp đến, thống kê độ khô bộ đệm và chẩn đoán nghẽn xử lý. Nó không thay thế thời điểm mà trạng thái được tạo ra.

Hai trạng thái nguồn cách nhau 100 ms có thể được nhận cách nhau 2 ms. Nội suy toàn bộ quãng đường trong 2 ms sẽ biến sự dồn đợt dữ liệu thành một cú vọt tốc. Ngược lại, hai trạng thái cách nhau 100 ms nhận cách nhau 300 ms không chứng minh xe đi chậm trong 300 ms ở nguồn.

Với phép đo khoảng thời gian cục bộ trên Web, [MDN mô tả performance.now()](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now) là đồng hồ đơn điệu tương đối với mốc thời gian của môi trường. Tính đơn điệu **không** làm hai máy tự đồng bộ. Ngoài ra, hành vi khi hệ điều hành ngủ có khác biệt triển khai; sau một khoảng treo dài cần chính sách khởi động lại hiển thị thay vì mặc định phát lại mọi khung hình bị lỡ.

### 3.3. Con trỏ hiển thị

Bộ lấy mẫu trong bài chỉ nhận `r`. Nó không ước lượng lệch đồng hồ, không tính RTT và không tự suy ra “bây giờ của nguồn” từ snapshot mới nhất.

Tầng phía trên phải cung cấp `S` có ý nghĩa. Trong trò chơi thật, tầng này cần xử lý gốc thời gian, tốc độ trôi và sự bất định của ước lượng. Chỉ biết một thời điểm nhận và một timestamp nguồn không đủ tách hoàn toàn lệch đồng hồ khỏi trễ một chiều.

Trong minh họa, ta **chủ động giả định** `S = localNow` để cô lập phép nội suy. Không sao chép giả định đó thành giải pháp đồng bộ đồng hồ.

Con trỏ hiển thị cũng không nên lùi mỗi khi ước lượng đồng hồ được hiệu chỉnh giảm. Lớp `RenderCursor` sẽ đóng băng ở giá trị cũ đến khi ước lượng bắt kịp. Đây là một chính sách đơn giản: nó tránh quay ngược đường thời gian, nhưng có thể gây đứng hình. Khi đổi cảnh hoặc khởi động lại đồng hồ nguồn, tạo con trỏ mới là một quyết định vòng đời tường minh.

### 3.4. Sơ đồ trách nhiệm

```mermaid
flowchart TD
    A[Snapshot nha kinh tao san trong bo nho] --> B[Kiem tra mien so va generation]
    B --> C[Chen theo thoi diem nguon]
    C --> D[Bo dem co gioi han so mau]
    E[Uoc luong bay gio cua nguon] --> F[Tru D va giu con tro khong lui]
    F --> G[Tim hai mau bao quanh r]
    D --> G
    G --> H{Du cap lien tuc?}
    H -->|Co| I[Noi suy vi tri va goc]
    H -->|Khong| J[Warmup hoac giu mau theo chinh sach]
    I --> K[Tu the hien thi ao]
    J --> K
```

Sơ đồ mô tả luồng dữ liệu, không phải sơ đồ kết nối mạng. Tư thế hiển thị cuối luồng không được đẩy ngược thành trạng thái có thẩm quyền.

## 4. Công thức và các điều kiện đi kèm

Với hai vị trí phẳng `A = (xa, ya)`, `B = (xb, yb)` và `ta < tb`:

```text
alpha = (r - ta) / (tb - ta)
x(r)  = xa + (xb - xa) * alpha
y(r)  = ya + (yb - ya) * alpha
```

Điều kiện nội suy đúng nghĩa là `0 <= alpha <= 1`. Ở hai đầu mút, kết quả phải khớp snapshot tương ứng. Nội suy trong một đoạn không cần biết frame trước đã hiển thị ở đâu.

Ví dụ `ta = 100`, `tb = 200`, `xa = 1`, `xb = 2`, `r = 150`:

```text
alpha = (150 - 100) / (200 - 100) = 0.5
x     = 1 + (2 - 1) * 0.5 = 1.5
```

Nếu `r = 175`, x = 1,75. Gọi hàm một lần ở 175 hay gọi trước đó ở 110, 130 và 160 không thay đổi kết quả tại 175, miễn tập snapshot không đổi. Đây là tính chất rất hữu ích khi tốc độ khung hình khác nhau.

### 4.1. Tại sao không dùng hai mẫu “mới nhất vừa nhận”?

Giả sử nhận theo thứ tự t = 200, 0, 100. Hai mẫu cuối vừa nhận là 0 và 100; chúng không bao quanh r = 150. Sau khi sắp đúng trục nguồn, cặp cần dùng là 100 và 200.

Sắp theo thời điểm nguồn trước, rồi tìm đoạn chứa `r`. Không lấy thứ tự callback làm thứ tự chuyển động.

### 4.2. Chặn alpha không chữa được thiếu dữ liệu

`clamp(alpha, 0, 1)` là hàng rào số học sau khi đã tìm đúng đoạn. Nếu không có mẫu bên phải mà vẫn tính `alpha > 1`, chặn về 1 chỉ là giữ đầu cuối. Đó không phải “nội suy thành công”.

Ví dụ trả kèm `mode` để người tích hợp phân biệt `interpolated` với `underflow`. Một tọa độ hợp lệ chưa đủ chứng minh chất lượng bộ đệm đang tốt.

### 4.3. Đường thẳng không bảo tồn mọi chuyển động

Hai snapshot chỉ xác định hai tư thế, không xác định duy nhất đường đi giữa chúng. Xe đi quanh luống cây có thể bị nội suy cắt ngang góc luống. Xe đổi hướng ở giữa hai mẫu có thể không chạm được điểm đổi hướng trên bản hiển thị.

Để giảm sai khác, có thể tăng mật độ mẫu ở chuyển động quan trọng, gửi thêm dữ kiện đường cong hoặc biểu diễn chuyển động theo quỹ đạo dùng chung. Nội suy Hermite cần vận tốc đáng tin và vẫn có nguy cơ vượt ra ngoài đoạn; không phải thay lerp bằng đường cong là tự đúng. Bài này giữ mô hình tuyến tính để mỗi kết quả đều tính tay và kiểm tra được.

## 5. Phân biệt bốn kỹ thuật dễ bị gọi chung là “làm mượt”

| Kỹ thuật | Dữ liệu chính | Thời điểm kết quả mô tả | Hệ quả cần nhớ |
|---|---|---|---|
| Nội suy timestamp | Hai mẫu bao quanh r | Một thời điểm đã có dữ liệu hai phía | Thường chủ động hiển thị trễ |
| Làm mượt đuổi mục tiêu | Tư thế hiển thị hiện tại và đích | Không nhất thiết tương ứng timestamp xác định | Có thể thêm độ trễ, bo góc hoặc không chạm đích kịp |
| Ngoại suy | Mẫu cuối và giả định vận tốc/gia tốc | Ngoài khoảng dữ liệu đã biết | Có thể sai khi xe dừng hoặc đổi hướng |
| Dự đoán phía người chơi | Đầu vào cục bộ và mô phỏng | Phản hồi gần hiện tại cho đối tượng cục bộ | Cần đối soát khi kết quả có thẩm quyền khác dự đoán |

### 5.1. Lerp mỗi frame không tự thành nội suy mạng

Công thức `shown = lerp(shown, target, 0.1)` giữ lại 90% sai số sau mỗi lần gọi. Sau 10 lần, sai số còn `0.9^10 ≈ 0.3487` lần ban đầu; sau 20 lần còn `0.9^20 ≈ 0.1216`. Nếu số lần gọi trên mỗi giây khác nhau, tốc độ đuổi mục tiêu cũng khác.

Dùng hệ số `1 - exp(-lambda * dt)` có thể làm sự suy giảm sai số phù hợp hơn với thời gian khi đích không đổi. Nhưng kết quả vẫn là bộ lọc đuổi đích, không tự trở thành trạng thái tại `r`. Khi đích thay đổi, lịch thay đổi đích và cách xử lý từng bước vẫn cần được xét.

Ngược lại, lấy mẫu timestamp ở cùng `r = 150` trên cùng hai đầu mút 100 và 200 luôn cho x = 1,5. Kết quả không dựa vào `shown` của frame trước.

### 5.2. Tách hiển thị khỏi luật chơi

Xe ảo từ xa trong bài là bản trình bày. Không dùng x đã nội suy để tự kết luận người chơi hoàn thành nhiệm vụ, khay va vào vật gì hoặc ai được điểm. Những quyết định đó thuộc mô phỏng có thẩm quyền theo thiết kế trò chơi.

Một đối tượng cục bộ cần phản hồi đầu vào ngay có thể dùng đường dự đoán khác. Không mặc định áp cùng độ trễ hiển thị của xe từ xa lên mọi thành phần, nhất là giao diện điều khiển. Tuy vậy, tách đường hiển thị không có nghĩa hai đường được phép ghi đè lẫn nhau.

## 6. Hợp đồng dữ liệu của ví dụ

Mỗi `SnapshotBuffer` phục vụ **một đối tượng ảo**. Tầng gọi chọn đúng bộ đệm cho đối tượng; lớp không định tuyến theo tên người, địa chỉ hay định danh thật.

```text
generation: số nguyên tăng khi tái tạo vòng đời hoặc đặt lại đồng hồ
seq:        số nguyên thứ tự snapshot trong generation
t:          thời điểm nguồn, số nguyên ms
segment:    số nguyên không giảm, tăng khi chuyển động bị ngắt
x, y:       tọa độ phẳng, đơn vị trò chơi
yaw:        góc phẳng, độ
```

Ví dụ một mẫu hợp lệ:

```json
{
  "generation": 1,
  "seq": 12,
  "t": 1200,
  "segment": 0,
  "x": 4.25,
  "y": 2,
  "yaw": 350
}
```

Các giới hạn của **mô hình học tập**, không phải khuyến nghị cho mọi engine:

- `generation`, `seq`, `t`, `segment`: số nguyên từ 0 đến 10^9.
- x và y hữu hạn, trị tuyệt đối không quá 10.000 đơn vị.
- yaw hữu hạn, trị tuyệt đối đầu vào không quá 10^6 độ; lưu dạng chuẩn hóa [0°, 360°).
- Trong một generation, `seq` và `t` tăng nghiêm ngặt theo cùng thứ tự. Không hỗ trợ bộ đếm quay vòng.
- `segment` không giảm theo thời điểm nguồn. Khi dịch chuyển tức thời, tăng segment và mang giá trị mới trong **mọi** mẫu sau đó.
- Không nội suy qua hai segment khác nhau, dù hai vị trí rất gần.
- Dung lượng mặc định 8 mẫu, khoảng nội suy tối đa mặc định 250 ms.

Một mẫu có seq tăng nhưng t giảm vi phạm hợp đồng. Không “sửa hộ” bằng cách thay timestamp thành giờ nhận; làm vậy che lỗi mô hình.

### 6.1. Generation không phải segment

**Generation** xác định vòng đời của bộ dữ liệu: xe cũ bị xóa và xe mới được tạo, đồng hồ nguồn khởi động lại hoặc cảnh được thay. Tầng vòng đời gọi `beginGeneration(2)`, xóa bộ đệm cũ và bắt đầu lại.

**Segment** là ranh giới chuyển động bên trong cùng vòng đời: xe được chuyển sang đầu luống khác, không nên nhìn thấy nó lướt qua cả nhà kính. Bộ đệm vẫn giữ lịch sử hai phía, nhưng không nối đường thẳng qua ranh giới đó.

Nhận một mẫu mang generation khác **không** tự kích hoạt reset. Nếu một mẫu cũ đến trễ mà được quyền tự reset thì nó có thể kéo bộ đệm quay lại đời cũ. Ở đây, chỉ thao tác vòng đời tường minh được phép đổi generation và giá trị mới phải lớn hơn giá trị đang dùng.

### 6.2. Mẫu trùng và dữ liệu mâu thuẫn

Trong phần lịch sử còn giữ:

- Cùng seq và cùng bảy trường sau chuẩn hóa: trả `duplicate`, không chèn.
- Cùng seq nhưng nội dung khác: báo lỗi.
- Khác seq nhưng cùng t: báo lỗi để không có đoạn thời gian bằng 0.
- Seq, t hoặc segment trái thứ tự với hàng xóm: báo lỗi.

Các trường bổ sung ngoài hợp đồng không được lưu. Ví dụ yaw = 370° và yaw = 10° là cùng góc chuẩn hóa. Đây là so sánh theo dạng chuẩn của mô hình, không phải so sánh nguyên byte một thông điệp.

Sau khi mẫu bị loại khỏi lịch sử, lớp không giữ một kho ghi nhớ vô hạn để phát hiện mọi xung đột cũ. Mẫu quá cũ được trả `stale`; đó là giới hạn công khai.

## 7. Chính sách cho các mép không liên tục

### 7.1. Chưa có mẫu và chưa đủ thời gian khởi động

Bộ đệm rỗng trả `empty`, pose rỗng. Nếu r sớm hơn mẫu đầu tiên, trả `warming`, pose rỗng. Lớp không kéo ngược mẫu đầu tiên về một thời điểm mà nó chưa mô tả.

Tầng hiển thị có thể ẩn xe, dùng biểu tượng đang đồng bộ hoặc giữ hình đã biết từ một vòng hiển thị được kiểm soát. Không biến pose rỗng thành tọa độ (0,0) ngầm, vì xe sẽ lóe về góc nhà kính.

### 7.2. Hết dữ liệu phía trước

Nếu r vượt mẫu cuối, trả `underflow` và giữ tư thế mẫu cuối. Không dùng vận tốc ước lượng để đi tiếp. Chính sách “giữ” rất dễ kiểm tra và không bịa thêm đường đi, nhưng có thể nhìn thấy đứng hình.

Mất dữ liệu kéo dài không được che mãi bằng một pose cũ. Tầng hiển thị cần ngưỡng tươi mới riêng, chẳng hạn giảm độ nổi hoặc báo đang chờ. Bộ lấy mẫu này chưa quyết định thời điểm ẩn đối tượng hay kết thúc phiên.

### 7.3. Khoảng trống quá lớn

Nếu hai mẫu cùng segment bao quanh r nhưng `b.t - a.t > maxGapMs`, trả `gap-hold` và giữ a. Với giới hạn 250 ms, đoạn 0 → 300 ms không được nội suy, còn 0 → 250 ms vẫn được.

Đây là chính sách thận trọng: có hai đầu mút không có nghĩa chuyển động ở giữa đủ rõ. Không nên chia nhỏ giả tạo khoảng trống bằng những điểm nội suy rồi coi chúng là dữ liệu đo mới.

Tại đúng b.t, mẫu b là quan sát có sẵn nên trả `exact` và chuyển đến b. Kết quả có thể nhảy. Đó là thông tin thật về giới hạn dữ liệu, không phải lỗi mẫu số.

### 7.4. Teleport và mẫu đánh dấu bị mất

Giả sử:

```text
t =   0: x =  0, segment = 0
t = 100: x = 20, segment = 1  (mẫu này không có trong bộ đệm)
t = 200: x = 20, segment = 1
```

Nhờ segment được lặp trong mọi mẫu, cặp 0 và 200 vẫn cho biết không được nối đường. Ở r = 150, ta giữ x = 0 với `cut-hold`; đến r = 200 mới hiển thị x = 20.

Không thể suy ra chính xác teleport đã xảy ra ở 100 chỉ từ hai mẫu còn lại. Chính sách giữ tránh một đường đi bịa, nhưng hiển thị sự kiện trễ hơn. Muốn đặt đúng ranh giới 100, dữ liệu vòng đời/sự kiện cần mô tả ranh giới đó một cách đáng tin cậy. Không suy ra thời điểm teleport bằng cách nhìn độ dài bước nhảy.

### 7.5. Khi mẫu đến muộn làm thay đổi cặp bao quanh

Đảo thứ tự không luôn đồng nghĩa vô ích. Nếu bộ đệm còn giữ t = 0 và 200, một mẫu t = 100 đến muộn có thể bổ sung đoạn cần dùng cho r = 150.

Tuy vậy, thêm mẫu mới có thể làm đổi kết quả tại cùng r nếu đường đi không thẳng. Con trỏ không lùi chỉ ngăn việc quay ngược **thời gian**, không bảo đảm hình ảnh không bao giờ hiệu chỉnh. Chọn D đủ lớn giúp dữ liệu thường ổn định trước khi hiển thị; không tạo bảo đảm tuyệt đối cho mọi độ trễ.

Lớp giữ mẫu hữu ích theo giới hạn dung lượng. Nó không tự loại mọi mẫu có t nhỏ hơn r đã phát. Muốn chính sách “khóa lịch sử đã trình bày”, tầng phát lại phải bổ sung quy tắc riêng và kiểm thử ảnh hưởng đến các cặp đang dùng.

## 8. Góc quay không phải một số thực không tuần hoàn

### 8.1. Ca 350° → 10°

Lerp số thẳng cho trung điểm `(350 + 10)/2 = 180°`, tức xe quay qua phía đối diện. Trong chuyển động nhỏ qua mốc 0°, delta mong muốn là +20°, nên trung điểm là 0°.

Ví dụ chuẩn hóa:

```text
normalize(a) = ((a % 360) + 360) % 360
delta        = normalize(b - a + 180) - 180
yaw(r)       = normalize(a + delta * alpha)
```

Delta nằm trong [-180°, 180°). Trường hợp đúng nửa vòng có hai hướng ngắn bằng nhau; bài chọn -180° để kết quả xác định. Đây là quy ước của mã bài, không phải lời khẳng định mọi thư viện chọn cùng hướng.

[Unity Mathf.LerpAngle](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/mathf/lerpangle) cũng phân biệt nội suy góc với lerp vô hướng và mô tả xử lý qua mốc quay vòng, theo đường ngắn. Khi đổi sang API engine, kiểm tra miền góc trả về thay vì so bằng số thô giữa 0° và 360°.

### 8.2. Đường ngắn có thể sai ý đồ quay

Bàn xoay gieo hạt quay 270° giữa hai lần lấy mẫu có thể để lại hai góc chỉ chênh nhau -90° theo đường ngắn. Hai đầu mút không nói được bàn đã quay ba phần tư vòng hay một phần tư vòng ngược lại.

Nếu số vòng quay có ý nghĩa, gửi một đại lượng liên tục như góc chưa quấn, số vòng cộng góc hoặc vận tốc/giai đoạn hoạt ảnh theo một hợp đồng phù hợp. Không yêu cầu công thức đường ngắn khôi phục thông tin đã mất.

### 8.3. Từ yaw phẳng sang tư thế 3D

Ví dụ chỉ có yaw. Với tư thế 3D đầy đủ, không mặc định nội suy từng góc Euler độc lập là đúng. Cần chọn biểu diễn quay phù hợp và xử lý tính tương đương dấu của quaternion theo thư viện.

[Unity Quaternion.Slerp](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/quaternion/slerp) định nghĩa phép nội suy giữa các quaternion đơn vị, với hệ số được chặn trong [0,1]. API đó không tự giải quyết thiếu snapshot, sai hệ tọa độ hay teleport; các chính sách thời gian vẫn cần có.

## 9. Mã bộ đệm có thể chạy độc lập

Mã dưới đây dùng trường riêng của lớp để hạn chế sửa thẳng lịch sử từ ngoài. `push` sao chép và đóng băng snapshot chuẩn hóa. `sample` và `inspect` trả bản sao, không đưa tham chiếu lịch sử nội bộ ra ngoài.

Danh sách nhỏ dùng chèn/tìm tuyến tính. Với dung lượng tối đa 1.024 và mặc định 8, cách viết này ưu tiên khả năng đọc, không tuyên bố tối ưu cho hàng chục nghìn đối tượng.

**Cách chạy:** đặt khối mã này, khối Ví dụ hoàn chỉnh và khối kiểm thử ở mục 10 vào cùng một tệp, theo thứ tự đó; chạy bằng `node ten-tep.js`. Các khối JavaScript là mã gốc của bài, không mở I/O ngoài việc in bảng/kết quả kiểm thử.

```javascript
"use strict";

const isFiniteNumber = v => typeof v === "number" && Number.isFinite(v);
const integer = (v, name, min = 0, max = 1e9) => {
  if (!Number.isSafeInteger(v) || v < min || v > max) {
    throw new RangeError(name);
  }
};
const normalizeDegrees = a => ((a % 360) + 360) % 360;
const shortestDegrees = (a, b) =>
  normalizeDegrees(b - a + 180) - 180; // Tie 180 => -180.

class SnapshotBuffer {
  #capacity; #maxGapMs; #generation; #rows; #floorT;
  constructor({ capacity = 8, maxGapMs = 250 } = {}) {
    integer(capacity, "capacity", 2, 1024);
    if (!isFiniteNumber(maxGapMs) || maxGapMs <= 0 || maxGapMs > 1e9) {
      throw new RangeError("maxGapMs");
    }
    this.#capacity = capacity;
    this.#maxGapMs = maxGapMs;
    this.#generation = -1;
    this.#rows = [];
    this.#floorT = -1;
  }

  beginGeneration(generation) {
    integer(generation, "generation");
    if (generation <= this.#generation) throw new RangeError("generation must advance");
    this.#generation = generation;
    this.#rows = [];
    this.#floorT = -1;
  }

  get size() { return this.#rows.length; }
  inspect() { return this.#rows.map(s => ({ ...s })); }

  validate(raw) {
    if (raw === null || typeof raw !== "object") throw new TypeError("snapshot");
    for (const k of ["generation", "seq", "t", "segment"]) integer(raw[k], k);
    for (const k of ["x", "y"]) {
      if (!isFiniteNumber(raw[k]) || Math.abs(raw[k]) > 10000) {
        throw new RangeError(k);
      }
    }
    if (!isFiniteNumber(raw.yaw) || Math.abs(raw.yaw) > 1e6) {
      throw new RangeError("yaw");
    }
    return Object.freeze({
      generation: raw.generation, seq: raw.seq, t: raw.t,
      segment: raw.segment, x: raw.x, y: raw.y,
      yaw: normalizeDegrees(raw.yaw)
    });
  }

  push(raw) {
    const s = this.validate(raw);
    if (this.#generation < 0) throw new Error("beginGeneration first");
    if (s.generation !== this.#generation) return "generation-mismatch";
    if (s.t <= this.#floorT ||
        (this.size === this.#capacity && s.t < this.#rows[0].t)) return "stale";

    const sameSeq = this.#rows.find(r => r.seq === s.seq);
    if (sameSeq) {
      if (Object.keys(s).every(k => s[k] === sameSeq[k])) return "duplicate";
      throw new Error("conflicting sequence");
    }

    const at = this.#rows.findIndex(r => r.t >= s.t);
    const i = at < 0 ? this.size : at;
    if (this.#rows[i]?.t === s.t) throw new Error("conflicting timestamp");
    const a = this.#rows[i - 1], b = this.#rows[i];
    if ((a && (a.seq >= s.seq || a.segment > s.segment)) ||
        (b && (b.seq <= s.seq || b.segment < s.segment))) {
      throw new Error("order contract");
    }

    this.#rows.splice(i, 0, s);
    while (this.size > this.#capacity) this.#floorT = this.#rows.shift().t;
    return "accepted";
  }

  sample(t) {
    if (!isFiniteNumber(t) || t < 0 || t > 1e9) throw new RangeError("sample time");
    const pose = s => ({ x: s.x, y: s.y, yaw: s.yaw });
    const result = (mode, p, a = null, b = null, alpha = null) =>
      ({ mode, pose: p, a, b, alpha });

    if (this.size === 0) return result("empty", null);
    const first = this.#rows[0], last = this.#rows[this.size - 1];
    if (t < first.t) return result("warming", null, null, first.t);
    const exact = this.#rows.find(s => s.t === t);
    if (exact) return result("exact", pose(exact), t, t, 0);
    if (t > last.t) return result("underflow", pose(last), last.t);

    const j = this.#rows.findIndex(s => s.t > t);
    const a = this.#rows[j - 1], b = this.#rows[j];
    if (a.segment !== b.segment) {
      return result("cut-hold", pose(a), a.t, b.t);
    }
    const span = b.t - a.t;
    if (span > this.#maxGapMs) return result("gap-hold", pose(a), a.t, b.t);
    const alpha = Math.max(0, Math.min(1, (t - a.t) / span));
    return result("interpolated", {
      x: a.x + (b.x - a.x) * alpha,
      y: a.y + (b.y - a.y) * alpha,
      yaw: normalizeDegrees(a.yaw + shortestDegrees(a.yaw, b.yaw) * alpha)
    }, a.t, b.t, alpha);
  }
}

class RenderCursor {
  constructor(delayMs) {
    if (!isFiniteNumber(delayMs) || delayMs < 0 || delayMs > 1e9) {
      throw new RangeError("delayMs");
    }
    this.delayMs = delayMs;
    this.last = 0;
  }
  advance(estimatedSourceNow) {
    if (!isFiniteNumber(estimatedSourceNow) ||
        estimatedSourceNow < 0 || estimatedSourceNow > 1e9) {
      throw new RangeError("source clock");
    }
    this.last = Math.max(this.last, estimatedSourceNow - this.delayMs, 0);
    return this.last;
  }
}

const makeSnapshot = (seq, t, x, yaw = 0, segment = 0, generation = 1) =>
  ({ generation, seq, t, segment, x, y: 2, yaw });
```

### 9.1. Đọc đường đi của push

`validate` chạy trước khi đổi lịch sử. Mẫu được chuẩn hóa thành một đối tượng mới, chỉ chứa các trường đã nêu. Sau đó:

1. Kiểm tra đã kích hoạt generation chưa.
2. Bỏ mẫu thuộc generation khác, không tự reset.
3. Bỏ mẫu đã ở sau “cửa lịch sử” bị loại hoặc không thể lọt vào dung lượng hiện tại.
4. Nhận biết bản trùng trong phần còn giữ.
5. Tìm vị trí chèn theo t; kiểm tra t, seq và segment với hai hàng xóm.
6. Chèn mẫu và loại từ đầu danh sách nếu quá dung lượng.

Các lỗi dữ liệu được ném trước bước 6, nên không để lại nửa lần chèn. Tầng gọi cần bắt lỗi, ghi bộ đếm chẩn đoán hoặc dừng một ca dữ liệu học tập; không nuốt lỗi rồi tự thay bằng số 0.

Việc chỉ so với hai hàng xóm đủ để bảo toàn thứ tự của **danh sách đã hợp lệ**: phần bên trái đã tăng và phần bên phải đã tăng, nên mẫu mới chỉ cần nằm đúng giữa hai biên tiếp giáp. Điều này không chứng minh mọi dữ kiện nguồn đều đúng; nó kiểm tra hợp đồng cục bộ.

### 9.2. Đọc kết quả sample

| mode | Điều kiện | pose | Ý nghĩa khi tích hợp |
|---|---|---|---|
| empty | Chưa có snapshot | null | Chưa có tư thế để dựng |
| warming | r sớm hơn mẫu đầu | null | Đang chờ con trỏ vào miền dữ liệu |
| exact | Có mẫu ở đúng r | Bản sao mẫu | Khớp quan sát tại timestamp đó |
| interpolated | Có đoạn liên tục, không quá rộng | Tư thế tính giữa hai đầu | Nội suy thật sự |
| underflow | r muộn hơn mẫu cuối | Giữ mẫu cuối | Thiếu dữ liệu phía trước |
| gap-hold | Đoạn rộng hơn giới hạn | Giữ đầu trái | Không giả định đường đi trong khoảng trống |
| cut-hold | Hai đầu khác segment | Giữ đầu trái | Không nối qua gián đoạn |

`a` và `b` là timestamp chẩn đoán, không phải tham chiếu đến snapshot. Với `interpolated`, `alpha` nằm giữa 0 và 1. Với `exact`, hai timestamp đều bằng r và alpha quy ước bằng 0. Những chế độ giữ không có alpha nội suy nên trả null.

Thứ tự ưu tiên có ý nghĩa: đúng timestamp thì dùng quan sát; giữa hai mẫu khác segment thì ưu tiên `cut-hold`; chỉ với cùng segment mới xét `maxGapMs`. Không có phép chia cho khoảng thời gian bằng 0.

### 9.3. Giới hạn của dung lượng

Giữ 8 mẫu không có nghĩa luôn giữ đúng 800 ms. Khi nhịp mẫu thay đổi, khoảng thời gian lịch sử thay đổi. Một dãy 8 mẫu sát nhau có thể loại mất đầu trái cần cho r.

Để thiết kế dung lượng, cần xét cả độ trễ D, nhịp lấy mẫu, độ dồn đợt và khoảng an toàn. Trong trường hợp đều lý tưởng, số mẫu cần cỡ `ceil(D / chu_ky_mau) + 2` có thể là điểm xuất phát để tính, nhưng không phải bảo đảm khi nhịp biến động. Lớp còn có giới hạn thời gian đoạn, nên tăng capacity không tự làm một khoảng trống 2 giây trở thành nội suy hợp lệ.

Lịch sử bị giới hạn để chi phí bộ nhớ không tăng theo suốt phiên. Kích thước mảng không đo bằng byte của payload; overhead đối tượng JavaScript phải đo riêng nếu dự trù bộ nhớ thật.

## Ví dụ hoàn chỉnh: phát lại xe ảo theo nhịp đến không đều

**Đầu vào:** tám snapshot của một xe ảo, generation = 1, segment = 0, t = 0 đến 700 ms cách nhau 100 ms, x = t/100, y = 2, yaw = 350 + seq × 20 độ trước chuẩn hóa. Các thời điểm nhận lần lượt là [40, 155, 230, 390, 445, 570, 630, 745] ms; bộ đệm dùng capacity = 8 và maxGapMs = 250. So sánh riêng D = 200 và D = 80 tại năm thời điểm now = [250, 350, 450, 550, 650], với giả định S = now chỉ trong ca này.

**Sản phẩm đầu ra:** một chương trình Node.js hoàn chỉnh gồm ba khối JavaScript của bài ghép theo thứ tự: bộ đệm ở mục 9, khối chạy vết ngay dưới đây và bộ kiểm thử ở mục 10. Chương trình in đủ mười hàng bảng kết quả rồi dòng `PASS checks=38612`; không cần tài nguyên, thư viện ngoài hay dịch vụ mạng. Bảng dưới là oracle bằng số, không phải ảnh chụp hiển thị trong engine.

Khối sau tạo đúng bảng dữ kiện ở mục 2. Với mỗi thời điểm quan sát, vòng lặp nạp **tất cả** mẫu đã tới trước hoặc đúng thời điểm đó, rồi mới lấy tư thế. Điều này mô phỏng mẫu được xử lý trước bước dựng hình của lần quan sát, không mô phỏng chi tiết hàng đợi hệ điều hành.

```javascript

const arrivals = [40, 155, 230, 390, 445, 570, 630, 745];
function runTrace(delayMs) {
  const buffer = new SnapshotBuffer();
  buffer.beginGeneration(1);
  const cursor = new RenderCursor(delayMs);
  let next = 0;
  const rows = [];
  for (const localNow of [250, 350, 450, 550, 650]) {
    while (next < arrivals.length && arrivals[next] <= localNow) {
      buffer.push(makeSnapshot(next, next * 100, next, 350 + next * 20));
      next++;
    }
    const r = cursor.advance(localNow); // Here only: source clock = local clock.
    const view = buffer.sample(r);
    rows.push({
      D: delayMs, now: localNow, r, mode: view.mode,
      x: view.pose?.x ?? null, a: view.a, b: view.b
    });
  }
  return rows;
}
console.table([...runTrace(200), ...runTrace(80)]);
```

Kết quả số cần thu được:

| D, ms | now, ms | r, ms | mode | x | Cặp t |
|---:|---:|---:|---|---:|---|
| 200 | 250 | 50 | interpolated | 0,5 | 0 / 100 |
| 200 | 350 | 150 | interpolated | 1,5 | 100 / 200 |
| 200 | 450 | 250 | interpolated | 2,5 | 200 / 300 |
| 200 | 550 | 350 | interpolated | 3,5 | 300 / 400 |
| 200 | 650 | 450 | interpolated | 4,5 | 400 / 500 |
| 80 | 250 | 170 | interpolated | 1,7 | 100 / 200 |
| 80 | 350 | 270 | underflow | 2 | 200 / không có |
| 80 | 450 | 370 | interpolated | 3,7 | 300 / 400 |
| 80 | 550 | 470 | underflow | 4 | 400 / không có |
| 80 | 650 | 570 | interpolated | 5,7 | 500 / 600 |

Trong năm điểm quan sát này, D = 200 có 0/5 lần underflow, D = 80 có 2/5 lần. Đây là **tỉ lệ trên năm lần lấy mẫu đã chọn**, không phải tỉ lệ frame của một trò chơi đang chạy và không phải thống kê mạng thực.

X ở D = 80 thường gần trạng thái hiện tại hơn, nhưng có hai lần đứng ở mẫu cuối. X ở D = 200 chậm hơn có chủ đích. Không có lựa chọn nào miễn phí.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Lưu timestamp nguồn, không sắp theo giờ nhận:** nhịp đến chỉ quyết định mẫu nào đã có; cặp dùng để tính pose vẫn phải bao quanh r trên trục nguồn. Vì thế thay đổi cách chia callback không tự đổi đường đi đã có đủ dữ kiện.
2. **Nạp toàn bộ dữ liệu đã tới trước khi sample:** một bước quan sát có thể nhận nhiều snapshot. Bỏ sót mẫu đã tới làm underflow do lịch xử lý bị hiểu nhầm là do dữ kiện mô phỏng.
3. **Đổi D nhưng giữ nguyên đầu vào và năm điểm đo:** phép so sánh cô lập đánh đổi giữa độ trễ hiển thị và khả năng có đầu phải; không lấy hai tập thời điểm khác nhau rồi so tỉ lệ.
4. **Đầu ra luôn mang mode và cặp timestamp:** cùng một x có thể là nội suy hoặc giữ mẫu cũ. Chẩn đoán này ngăn việc coi tọa độ hữu hạn là bằng chứng bộ đệm đang khỏe.

**Nhánh ngoại lệ cụ thể:** với D = 80, now = 350 cho r = 270 nhưng mẫu t = 300 chỉ đến ở 390. Bộ lấy mẫu trả `underflow`, giữ x = 2, a = 200 và b = null, không chia từ một cặp tưởng tượng và không ngoại suy. Với bộ đệm rỗng hoặc r trước mẫu đầu, pose là null; tầng trình bày cần chờ/ẩn theo chính sách thay vì tự đặt xe về (0,0).

### D cần bao phủ hơn một độ trễ nhận

Gọi khoảng cách tới snapshot kế tiếp bên phải là `tb - r`, và trễ nhận của snapshot đó là `db`. Trong mô hình đồng hồ chung lý tưởng, để mẫu b đã có ở thời điểm hiện tại S:

```text
thoi_diem_nhan_b = tb + db <= S = r + D

suy ra: D >= (tb - r) + db
```

Vì vậy D không chỉ cần lớn hơn trễ nhận. Nó còn phải bao phủ phần khoảng lấy mẫu từ r tới b. Nếu giả định cứng khoảng lấy mẫu không quá h và trễ nhận không quá d, thì `D >= h + d` là một cận đủ trong mô hình đó, sau khi có lịch sử khởi động.

Với bảng không mất mẫu: h = 100 ms, d lớn nhất = 90 ms, nên 190 ms là cận đủ theo các giả định này; D = 200 có chút dư. Nhưng nếu mất một mẫu, khoảng đến mẫu còn lại có thể tăng lên 200 ms. Nếu đồng hồ ước lượng sai, điều kiện cũng đổi. Không dùng cận này như lời hứa cho môi trường không có các cận tương ứng.

### Tại sao không tăng D đột ngột khi bị khô?

Tăng D làm thời điểm mong muốn S - D lùi lại. Nếu áp thẳng, xe có thể chạy ngược đoạn vừa đi. `RenderCursor` không lùi nên nó sẽ giữ nguyên một thời gian; đó cũng là một dạng đánh đổi.

Bài dùng D cố định để kiểm chứng rõ ràng. Bộ đệm thích nghi cần chính sách tốc độ phát lại và mức điều chỉnh có giới hạn, đo bằng dữ liệu thực nghiệm phù hợp. Không thể thêm một dòng “D = độ trễ lớn nhất vừa thấy” rồi coi vấn đề đồng hồ, độ trễ và nhịp phát lại đã được giải.

## 10. Kiểm thử số: kiểm tra hợp đồng, không nhìn bằng cảm giác

Chạy khối sau sau hai khối mã trước. Nó dùng dữ liệu xác định, không lấy ngẫu nhiên từ hệ thống, không cần engine và không cần trình duyệt.

Các nhóm kiểm tra:

1. **Giá trị tay:** x = 0,5 ở r = 50; yaw = 0° khi đi từ 350° đến 10°.
2. **Thứ tự nhận:** duyệt đủ 5! = 120 hoán vị của năm snapshot. Khi giữ đủ lịch sử, mọi hoán vị phải cho cùng đường tuyến tính.
3. **Biên:** empty, warming, exact, underflow, khoảng đúng bằng giới hạn và vượt giới hạn.
4. **Gián đoạn:** không kéo đường qua segment mới; generation cũ không được làm sống lại xe cũ.
5. **Dữ liệu sai:** NaN, Infinity, sai kiểu, số thứ tự mâu thuẫn và timestamp trùng không làm thay đổi lịch sử.
6. **Quyền sở hữu dữ liệu:** sửa đối tượng đầu vào hoặc kết quả trả về không sửa lịch sử.
7. **Giới hạn dung lượng:** với mọi hoán vị của năm mẫu, capacity = 3 chỉ còn ba timestamp lớn nhất.
8. **Nhịp hiển thị:** cùng r cuối cho cùng kết quả dù trước đó đã gọi nhiều hay ít lần.
9. **Vết nhịp đến:** khớp chính xác hai bảng D = 200 và D = 80.

```javascript

const assert = require("node:assert/strict");
let checks = 0;
const ok = (x, msg) => { checks++; assert.ok(x, msg); };
const eq = (a, b) => { checks++; assert.deepEqual(a, b); };
const near = (a, b, eps = 1e-9) => ok(Math.abs(a - b) <= eps, a + " ~= " + b);
const throws = fn => { checks++; assert.throws(fn); };
const create = opts => {
  const b = new SnapshotBuffer(opts); b.beginGeneration(1); return b;
};

const b = create();
eq(b.sample(0).mode, "empty");
eq(b.push(makeSnapshot(2, 200, 2, 30)), "accepted");
eq(b.push(makeSnapshot(0, 0, 0, 350)), "accepted");
eq(b.push(makeSnapshot(1, 100, 1, 10)), "accepted");
eq(b.inspect().map(s => s.t), [0, 100, 200]);
eq(b.push(makeSnapshot(1, 100, 1, 370)), "duplicate");
eq(b.sample(50).mode, "interpolated");
near(b.sample(50).pose.x, 0.5);
near(b.sample(50).pose.yaw, 0);
near(b.sample(150).pose.x, 1.5);
near(b.sample(150).pose.yaw, 20);
eq(b.sample(200).mode, "exact");
eq(b.sample(201).mode, "underflow");
eq(b.sample(201).pose.x, 2);
const leaked = b.sample(100); leaked.pose.x = 999;
eq(b.sample(100).pose.x, 1);
const input = makeSnapshot(3, 300, 3);
b.push(input); input.x = 999;
eq(b.sample(300).pose.x, 3);
const exposed = b.inspect(); exposed[0].x = 999;
eq(b.sample(0).pose.x, 0);

const beforeBad = JSON.stringify(b.inspect());
for (const bad of [
  { ...makeSnapshot(4, 400, 4), x: NaN },
  { ...makeSnapshot(4, 400, 4), y: Infinity },
  { ...makeSnapshot(4, 400, 4), t: "400" },
  { ...makeSnapshot(4, 400, 4), t: -1 },
  { ...makeSnapshot(4, 400, 4), seq: 0.5 },
  { ...makeSnapshot(4, 400, 4), segment: -1 },
  { ...makeSnapshot(4, 400, 4), yaw: Infinity },
  { ...makeSnapshot(4, 400, 4), x: 10001 },
  { ...makeSnapshot(4, 400, 4), t: 1e9 + 1 },
  makeSnapshot(1, 100, 99), // duplicate seq, different content
  makeSnapshot(4, 100, 4), // duplicate time
  makeSnapshot(0, 50, 4),  // contradictory seq/time
  null
]) {
  throws(() => b.push(bad));
  eq(JSON.stringify(b.inspect()), beforeBad);
}

const warm = create(); warm.push(makeSnapshot(1, 100, 1));
eq(warm.sample(99).mode, "warming");
eq(warm.sample(99).pose, null);
const gap = create({ maxGapMs: 250 });
gap.push(makeSnapshot(0, 0, 0)); gap.push(makeSnapshot(1, 300, 3));
eq(gap.sample(150).mode, "gap-hold");
eq(gap.sample(150).pose.x, 0);
eq(gap.sample(300).pose.x, 3);
const boundary = create({ maxGapMs: 250 });
boundary.push(makeSnapshot(0, 0, 0)); boundary.push(makeSnapshot(1, 250, 2.5));
eq(boundary.sample(125).mode, "interpolated");
near(boundary.sample(125).pose.x, 1.25);
const cut = create();
cut.push(makeSnapshot(0, 0, 0, 350, 0));
cut.push(makeSnapshot(2, 200, 20, 10, 1)); // first sample after cut was lost
eq(cut.sample(150).mode, "cut-hold");
eq(cut.sample(150).pose.x, 0);
eq(cut.sample(200).mode, "exact");
eq(cut.sample(200).pose.x, 20);
cut.push(makeSnapshot(3, 300, 21, 30, 1));
near(cut.sample(250).pose.x, 20.5);
throws(() => cut.push(makeSnapshot(1, 100, 1, 0, 2)));
const capped = create({ capacity: 3 });
for (let i = 0; i < 10; i++) capped.push(makeSnapshot(i, i * 100, i));
eq(capped.size, 3);
eq(capped.inspect().map(s => s.t), [700, 800, 900]);
eq(capped.push(makeSnapshot(0, 0, 0)), "stale");
capped.beginGeneration(2);
eq(capped.size, 0);
eq(capped.push(makeSnapshot(99, 9900, 99, 0, 0, 1)), "generation-mismatch");
eq(capped.size, 0);
eq(capped.push(makeSnapshot(0, 0, 8, 0, 0, 2)), "accepted");
throws(() => capped.beginGeneration(2));
eq(capped.sample(0).pose.x, 8);
near(shortestDegrees(350, 10), 20);
near(shortestDegrees(10, 350), -20);
near(shortestDegrees(0, 180), -180);

function* permutations(a, prefix = []) {
  if (a.length === 0) { yield prefix; return; }
  for (let i = 0; i < a.length; i++) {
    yield* permutations(a.filter((_, j) => i !== j), [...prefix, a[i]]);
  }
}
for (const order of permutations([0, 1, 2, 3, 4])) {
  const q = create();
  for (const i of order) q.push(makeSnapshot(i, i * 100, i, 350 + i * 20));
  for (let t = 0; t <= 400; t += 5) {
    const r = q.sample(t);
    near(r.pose.x, t / 100);
    near(r.pose.yaw, normalizeDegrees(350 + t / 5));
    if (r.mode === "interpolated") ok(r.alpha > 0 && r.alpha < 1);
    ok(q.size <= 8);
  }
}
const clock = new RenderCursor(100);
eq([250, 240, 275, 270, 300].map(t => clock.advance(t)),
   [150, 150, 175, 175, 200]);
throws(() => clock.advance(NaN));
eq(clock.last, 200);
const q = create();
for (let i = 0; i <= 4; i++) q.push(makeSnapshot(i, i * 100, i));
const sampleAt = steps => steps.map(t => q.sample(t)).at(-1);
eq(sampleAt([25, 50, 75, 100, 125, 150]), sampleAt([150]));


eq(runTrace(200).map(s => s.mode), Array(5).fill("interpolated"));
eq(runTrace(200).map(s => s.x), [0.5, 1.5, 2.5, 3.5, 4.5]);
eq(runTrace(80).map(s => s.mode),
   ["interpolated", "underflow", "interpolated", "underflow", "interpolated"]);
eq(runTrace(80).map(s => s.x), [1.7, 2, 3.7, 4, 5.7]);
for (const bad of [NaN, Infinity, -1, "10"]) throws(() => b.sample(bad));


for (const order of permutations([0, 1, 2, 3, 4])) {
  const small = create({ capacity: 3 });
  for (const i of order) small.push(makeSnapshot(i, i * 100, i));
  eq(small.inspect().map(s => s.t), [200, 300, 400]);
  eq(small.size, 3);
}
for (const badCapacity of [0, 1, 2.5, 1025, NaN]) {
  throws(() => new SnapshotBuffer({ capacity: badCapacity }));
}
for (const badGap of [0, -1, Infinity, NaN]) {
  throws(() => new SnapshotBuffer({ maxGapMs: badGap }));
}
for (const badDelay of [-1, Infinity, NaN]) throws(() => new RenderCursor(badDelay));
console.log("PASS checks=" + checks);
```

Kết quả cuối cần là:

```text
PASS checks=38612
```

Bảng `console.table` xuất hiện trước dòng PASS. Hình thức kẻ bảng có thể khác giữa môi trường chạy; số liệu và các phép khẳng định mới là điều được kiểm tra.

Con số 38.612 là số lần gọi hàm kiểm tra trong bộ mã đã in, gồm nhiều phép lặp trên các hoán vị và thời điểm. Nó không tương đương 38.612 tình huống mạng độc lập, không đo hiệu năng và không chứng minh không còn lỗi.

### 10.1. Oracle nào đang được dùng?

Đường đi kiểm tra có x = t / 100 và yaw = normalize(350 + t / 5). Đó là công thức độc lập với cách chèn bộ đệm, nên có thể dùng làm đáp án số ở nhiều thời điểm.

Với đường thẳng và góc tăng đều không vượt nửa vòng trong một đoạn, nội suy phải tái tạo đúng đường này trong sai số số thực nhỏ. Kiểm tra alpha ở các điểm bên trong đoạn giúp phát hiện vô tình chọn sai cặp dù một vài tọa độ vẫn trùng.

Bộ kiểm tra **không** lấy kết quả của `sample` làm đáp án cho chính `sample`. Một số kiểm tra so sánh hai lịch gọi cùng hàm nhằm xét tính độc lập lịch gọi; nhóm đó bổ sung, không thay thế đáp án tính tay.

### 10.2. Điều gì chưa được kiểm chứng?

Các kiểm thử trên không xác nhận:

- Một mô hình 3D thật được dựng mượt trên màn hình.
- Chuyển động đi qua luống cây không xuyên hình học.
- Độ trễ giữa hai máy thật hay độ chính xác ước lượng đồng hồ.
- Hành vi khi stream có định dạng, nén, chunk hoặc delta update khác hợp đồng.
- Hiệu năng bộ nhớ/CPU của một engine với số lượng đối tượng lớn.
- Hoạt động của mạng, bộ điều khiển, âm thanh hoặc vật lý thực.
- Việc sơ đồ Mermaid đã được một renderer cụ thể hiển thị đúng.

Khi viết báo cáo, dùng câu “các giá trị và bất biến của mô hình bộ nhớ đã qua kiểm tra” thay vì “đã test multiplayer hoàn chỉnh”.

## 11. Tích hợp vào vòng lặp của trò chơi

### 11.1. Ranh giới dữ liệu và ranh giới hiển thị

Một luồng tích hợp dễ kiểm soát:

1. Khi vòng đời xe ảo bắt đầu, chọn generation mới và tạo/reset con trỏ hiển thị theo quyết định cảnh.
2. Trong bước tiếp nhận dữ liệu đã giải mã, đưa snapshot hợp lệ vào bộ đệm của đúng xe.
3. Mỗi frame, lấy S từ tầng đồng hồ của trò chơi; tính r một lần cho nhóm đối tượng dùng chung trục thời gian.
4. Gọi `sample(r)` cho từng bản hiển thị.
5. Áp pose lên **đối tượng trình bày** hoặc bỏ qua nếu pose là null.
6. Đếm mode và độ tươi mới, không để một pose cũ trông như dữ liệu mới mãi mãi.
7. Khi xe bị xóa, bỏ bộ đệm và bản hiển thị đúng vòng đời.

Nhiều xe cùng tương tác trong một cảnh nên có quy ước thời điểm hiển thị nhất quán. Nếu xe chở khay được dựng ở t = 500 còn khay con ở t = 650, chúng có thể lệch nhau dù từng đường riêng đều mượt.

### 11.2. Hệ tọa độ cũng là một phần hợp đồng

Không lerp trực tiếp một điểm ở tọa độ thế giới với một điểm ở tọa độ cục bộ của bàn xoay. Nếu cha của đối tượng thay đổi, cần chuyển các mẫu về cùng không gian hoặc coi đó là ranh giới không liên tục theo thiết kế.

Tài liệu chính thức [Unity NetworkTransform, phiên bản 2.3.2](https://mp-docs.dl.it.unity3d.com/netcode/2.3.2/components/networktransform/) mô tả bộ đệm ở phía không có thẩm quyền và nêu vấn đề trạng thái đang đệm khi đổi không gian cha/con. Tham khảo để nhận diện vấn đề tích hợp, không để suy ra lớp JavaScript trong bài có hành vi giống hệt thành phần của Unity.

Ví dụ của bài mặc định x, y luôn ở cùng một hệ tọa độ nhà kính và không có parent động. Nếu muốn thêm parent, phải mở rộng hợp đồng và bộ kiểm tra chứ không chỉ đổi tên trường.

### 11.3. Tránh hai bộ nội suy cùng kéo một transform

Engine có thể đã nội suy giữa hai tick vật lý. Nội suy mạng và nội suy vật lý giải quyết hai ranh giới thời gian khác nhau. Nếu đặt một pose đã nội suy mạng vào một transform đang được engine tiếp tục nội suy, có thể thêm độ trễ hoặc xung đột ghi.

[Godot 4.5: Using physics interpolation](https://docs.godotengine.org/en/4.5/tutorials/physics/interpolation/using_physics_interpolation.html) giải thích yêu cầu cập nhật transform trong bước vật lý và thao tác reset khi teleport trong cơ chế nội suy vật lý của Godot. Đây **không** phải tài liệu cho bộ đệm timestamp mạng của bài. Giá trị tham khảo là phải biết ai sở hữu transform và khi nào lịch sử nội suy cần đặt lại.

Không áp dụng máy móc “luôn cập nhật trong physics tick” cho mọi bản hiển thị mạng của mọi engine. Hãy đọc hợp đồng của thành phần thật đang dùng, phân tách mô phỏng và hình ảnh rồi xác định duy nhất tầng nào ghi transform vào từng giai đoạn.

### 11.4. Theo dõi bằng chỉ số nhỏ, đúng nghĩa

Các chỉ số hữu ích cho một ca thử được kiểm soát:

| Chỉ số | Cách đọc | Tránh suy diễn |
|---|---|---|
| Số lần sample theo mode | Bao nhiêu lần nội suy, giữ, khởi động | Không phải tỉ lệ mất gói |
| r so với t mẫu cuối | Còn bao nhiêu dữ liệu phía trước | Không tự bằng ping |
| Độ rộng b.t - a.t | Độ thưa dữ liệu tại đoạn đang dựng | Không chứng minh xe đi đều |
| Số mẫu stale/duplicate | Mức lịch sử bị bỏ hoặc lặp | Không tự xác định nguyên nhân truyền |
| Số lỗi hợp đồng | Dữ liệu trái giả định đã công khai | Không tự sửa bằng clamp mọi trường |
| Số mẫu trong đệm | Áp lực dung lượng | Không phải số byte bộ nhớ thực |

Đo ở cùng tập thời điểm khi so sánh D. So 60 lần sample của một cấu hình với 144 lần của cấu hình khác mà không chuẩn hóa cách đo có thể khiến tỉ lệ khó hiểu.

## Lỗi thường gặp và cách sửa

| Lỗi / cách làm sai | Dấu hiệu quan sát hoặc số học | Nguyên nhân / hệ quả | Cách sửa có căn cứ |
|---|---|---|---|
| Dùng giờ nhận thay t nguồn | Xe vọt khi dữ liệu dồn đợt | Khoảng nhận mô tả vận chuyển/xử lý, không mô tả thời lượng chuyển động nguồn | Giữ timestamp mô phỏng, tách thống kê nhận |
| Dùng hai mẫu cuối vừa tới | Cặp không bao quanh r khi đảo thứ tự | Thứ tự đến không bảo đảm thứ tự nguồn; chọn sai đoạn dù mọi mẫu đều hợp lệ | Sắp theo t và tìm đúng đoạn |
| Lerp từ pose hiện tại mỗi frame | Cùng r nhưng khác kết quả theo lịch gọi | Kết quả tích lũy từ frame trước nên phụ thuộc số lần lọc thay vì chỉ phụ thuộc r | Lấy hai snapshot cố định của đoạn |
| Ngoại suy ngoài ý muốn | Alpha vượt 1 và xe đi tiếp khi hết mẫu | Không kiểm tra đủ hai đầu mút nên tự giả định đường đi ngoài lịch sử | Phân nhánh underflow trước nội suy |
| Clamp mọi dữ liệu lỗi | NaN hoặc sai đơn vị bị che thành pose “có vẻ được” | Dữ liệu trái hợp đồng lọt qua biên và làm mất bằng chứng về nguyên nhân | Từ chối ở biên dữ liệu, không sửa ngầm |
| Chia cho 0 | Hai mẫu có cùng t | Không ràng buộc một timestamp một trạng thái làm mẫu số bằng 0 | Quy định một trạng thái cho một timestamp |
| Nội suy yaw như số thường | Trung điểm 350° → 10° thành 180° | Bỏ tính tuần hoàn của góc khiến đường quay đi phía dài hoặc sai hướng | Dùng delta góc ngắn hoặc biểu diễn số vòng |
| Chỉ đánh dấu teleport một lần | Mất mẫu đánh dấu làm xe lướt qua cảnh | Tính liên tục không còn được nhận biết sau khi mất đúng mẫu đánh dấu | Mang segment trong mọi mẫu sau ranh giới |
| Tự reset theo mẫu đến | Mẫu đời cũ kéo xe quay lại | Cho dữ liệu đến trễ quyền đổi vòng đời khiến lịch sử mới bị xóa sai | Reset bằng quyết định vòng đời tường minh |
| Tăng D rồi cho r lùi | Xe phát lại đoạn vừa đi | S - D giảm nhưng áp trực tiếp vào lịch phát lại làm thời gian hình ảnh đảo chiều | Chính sách con trỏ đơn điệu/khởi động lại có chủ đích |
| Giữ mẫu cuối vô thời hạn mà không báo | Xe đứng yên trông như vẫn cập nhật | Không tách độ tươi mới khỏi tính hữu hạn của pose nên trạng thái hết hạn bị che | Theo dõi độ tươi mới và trạng thái hiển thị |
| Trộn tọa độ parent và world | Nhảy vị trí khi đổi cha | Hai đầu mút không cùng hệ quy chiếu nên lerp không còn mô tả một đoạn hợp lệ | Chuẩn hóa không gian hoặc đánh dấu gián đoạn |
| Dùng pose hình ảnh cho tính điểm | Kết quả luật chơi phụ thuộc D | Độ trễ của lớp trình bày lọt vào quyết định có thẩm quyền, gây khác kết quả | Tách dữ liệu có thẩm quyền và trình bày |
| Dung lượng quá nhỏ | Đầu trái mất dù đã nhận đủ dữ liệu | Lịch sử được giữ ngắn hơn nhu cầu của r nên thiếu dữ liệu dù đã từng nhận | Tính lại lịch sử cần giữ và đo vết cụ thể |

### Quy trình gỡ lỗi trên một vết số

Khi x không như mong đợi, ghi đủ `r, mode, a, b, alpha, x` cùng danh sách t còn giữ. Hỏi theo thứ tự:

1. r có ở cùng trục và cùng đơn vị với t không?
2. Mẫu bên phải đã thực sự được nạp trước lần sample chưa?
3. Hai mẫu có cùng generation, segment và không gian tọa độ không?
4. Khoảng thời gian có vượt giới hạn không?
5. Mẫu đầu trái có bị loại vì dung lượng không?
6. Nếu mode là interpolated, phép tính alpha và x có khớp tay không?

Không bắt đầu bằng cách tăng hệ số làm mượt. Nếu sai cặp hoặc sai đồng hồ, thêm một bộ lọc chỉ làm lỗi khó nhìn ra hơn.

## Bài thực hành

Mỗi bài có đủ dữ kiện riêng. Các ca không cộng dồn lịch sử trừ khi đề nói rõ. Hãy làm phần yêu cầu trước khi mở đáp án.

### Bài 1. Tính đúng thời điểm hiển thị

Một xe chở khay ảo có hai snapshot cùng generation và segment:

- t = 1.000 ms: x = 2, y = 4.
- t = 1.200 ms: x = 6, y = 8.

Ước lượng bây giờ của nguồn S = 1.250 ms. Độ trễ D = 150 ms. Cả hai mẫu đã có trong bộ đệm; maxGapMs = 250.

1. Tính r và alpha.
2. Tính x, y cần hiển thị.
3. Nếu bỏ D và yêu cầu r = 1.250, bộ mã của bài trả chế độ gì?

<details>
<summary>Đáp án Bài 1 và lập luận</summary>

r = 1.250 - 150 = 1.100 ms. Khoảng mẫu là 200 ms, không vượt 250 ms.

Alpha = (1.100 - 1.000)/(1.200 - 1.000) = 0,5. Do đó x = 2 + 4 × 0,5 = 4 và y = 4 + 4 × 0,5 = 6.

Nếu r = 1.250 thì r vượt mẫu cuối 1.200. Kết quả là underflow, giữ (6,8), không kéo xe đến (7,9). Giá trị (7,9) là kết quả kéo dài đường thẳng ra ngoài đoạn, tức một giả định ngoại suy mà lớp không thực hiện.

</details>

### Bài 2. Đảo thứ tự không được đổi đường đi

Nhận ba mẫu theo thứ tự sau, capacity = 8, maxGapMs = 250:

- Đầu tiên: seq = 12, t = 1.200, x = 12.
- Tiếp theo: seq = 10, t = 1.000, x = 10.
- Cuối cùng: seq = 11, t = 1.100, x = 11.

Tất cả cùng generation = 1, segment = 0, y = 2, yaw = 0.

1. Danh sách t sau khi chèn là gì?
2. Ở r = 1.150, cặp nào được chọn và x bằng bao nhiêu?
3. Nếu lại nhận seq = 11, t = 1.100, x = 30, có được âm thầm thay mẫu cũ không?

<details>
<summary>Đáp án Bài 2 và lập luận</summary>

Danh sách được sắp thành [1.000, 1.100, 1.200]. R nằm giữa 1.100 và 1.200, nên alpha = 0,5 và x = 11,5.

Mẫu cùng seq = 11 nhưng x khác là dữ liệu mâu thuẫn trong phần lịch sử còn giữ. Lớp báo lỗi, không thay mẫu. Nếu cho phép thay âm thầm, cùng một danh sách thứ tự nguồn có thể cho kết quả phụ thuộc lần nhận cuối, che lỗi ở nguồn hoặc hợp đồng dữ liệu.

Đảo thứ tự đến là tình huống hợp lệ; hai nội dung khác nhau cho cùng định danh mẫu không phải cùng loại vấn đề.

</details>

### Bài 3. Góc quay và thông tin không thể phục hồi

Một bàn xoay chậu cây có yaw = 350° ở t = 0 và yaw = 10° ở t = 100. Hai mẫu cùng segment, r = 25.

1. Tính yaw theo quy ước đường ngắn của bài.
2. Nếu thật ra bàn xoay đã quay +380° giữa hai mẫu, có suy ra được điều đó chỉ từ hai góc đã chuẩn hóa không?
3. Với hai góc 0° và 180°, bài chọn delta nào?

<details>
<summary>Đáp án Bài 3 và lập luận</summary>

Delta ngắn = +20°. Alpha = 25/100 = 0,25. Yaw = normalize(350 + 20 × 0,25) = 355°.

Không suy ra được +380° chỉ từ hai góc chuẩn hóa. Chuyển động +20°, +380° và các số vòng cộng thêm có thể cho cùng hai hướng đầu/cuối. Cần thêm thông tin như góc chưa quấn hoặc số vòng theo một hợp đồng khác.

Với nửa vòng chính xác, công thức của bài trả delta = -180°. Chọn +180° cũng có thể là quy ước hợp lệ khác, nhưng phải nhất quán và có bài kiểm tra. Không để hướng này phụ thuộc sai số ngẫu nhiên hoặc thứ tự xử lý.

</details>

### Bài 4. Khoảng trống và teleport là hai câu hỏi khác nhau

Xét ba ca **độc lập**, maxGapMs = 250:

- Ca A: t = 0, x = 0, segment = 0; t = 300, x = 3, segment = 0; r = 150.
- Ca B: t = 0, x = 0, segment = 0; t = 200, x = 20, segment = 1; r = 150.
- Ca C: dữ liệu như B, nhưng r = 200.

Cho biết mode và x ở từng ca. Vì sao không nên trả x = 15 trong ca B?

<details>
<summary>Đáp án Bài 4 và lập luận</summary>

Ca A: gap-hold, x = 0, vì đoạn 300 ms vượt giới hạn 250 ms.

Ca B: cut-hold, x = 0, vì hai segment khác nhau. X = 15 sẽ bịa ra việc xe đi qua đoạn không gian giữa 0 và 20 dù dữ liệu đã nói chuyển động bị ngắt.

Ca C: exact, x = 20, vì có quan sát ở đúng r = 200. Không cần và không được nối qua đoạn gián đoạn để sử dụng quan sát đó.

Một ca thiếu độ dày thời gian; ca kia thiếu tính liên tục chuyển động. Có thể cùng dẫn đến giữ đầu trái, nhưng ghi mode khác nhau giúp chẩn đoán và chọn chính sách tích hợp đúng.

</details>

### Bài 5. Generation và cửa sổ lịch sử

Tạo bộ đệm capacity = 3, beginGeneration(1). Chèn theo thứ tự nguồn các mẫu t = 0, 100, 200, 300, seq tương ứng 0, 1, 2, 3; x tùy ý hợp lệ.

1. Còn các timestamp nào?
2. Mẫu t = 0 của generation 1 đến lại có được dùng để kéo dài lịch sử không?
3. Gọi beginGeneration(2), rồi nhận mẫu generation 1 có t = 9.000. Kết quả chèn là gì?
4. Vì sao timestamp lớn hơn không đủ để cho mẫu đó kích hoạt đời mới?

<details>
<summary>Đáp án Bài 5 và lập luận</summary>

Sau bốn lần chèn còn [100,200,300]; t = 0 đã bị loại và floorT = 0. Mẫu t = 0 đến lại trả stale, không được khôi phục lịch sử đã bỏ.

BeginGeneration(2) xóa lịch sử, floorT đặt lại và generation chủ động chuyển sang 2. Mẫu thuộc generation 1 trả generation-mismatch, dù timestamp của nó là 9.000. Dữ liệu đời cũ không cùng không gian thời gian với đời mới.

Timestamp chỉ có nghĩa trong vòng đời đã chọn. Số lớn hơn không chứng minh đối tượng đó đang tồn tại, không chứng minh đồng hồ cùng gốc và không cấp quyền reset bộ đệm.

</details>

### Bài 6. Chọn D bằng một vết hữu hạn

Một xe ảo có các snapshot cùng generation = 1, segment = 0, y = 2, yaw = 0, capacity = 8, maxGapMs = 250. Dữ kiện độc lập của bài này:

| t nguồn, ms | 0 | 100 | 200 | 300 | 400 | 500 | 600 | 700 |
|---|---|---|---|---|---|---|---|---|
| x | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| Thời điểm nhận, ms | 40 | 155 | 230 | 390 | 445 | 570 | 630 | 745 |

Chỉ quan sát tại now = 250, 350, 450, 550, 650 ms. Giả định S = now; mọi mẫu đã tới được nạp trước sample, mỗi phép so sánh D bắt đầu bằng một bộ đệm mới.

1. D = 80 có bao nhiêu lần underflow trong năm điểm? Tỉ lệ bao nhiêu?
2. D = 200 có bao nhiêu lần?
3. Có thể kết luận D = 200 không bao giờ underflow không?
4. Với khoảng mẫu tối đa 100 ms và trễ nhận tối đa 90 ms, không mất mẫu, hãy tính cận đủ D trong mô hình đồng hồ chung.

<details>
<summary>Đáp án Bài 6 và lập luận</summary>

D = 80 có 2/5 lần underflow, tương đương 40% trên các điểm được chọn. D = 200 có 0/5 lần.

Không thể kết luận “không bao giờ”. Vết thử hữu hạn chưa phủ mất mẫu, đợt trễ dài hơn, sai ước lượng đồng hồ hoặc lịch quan sát khác. Đặc biệt, 40% ở đây không phải một ước lượng tỉ lệ mất gói.

Cận đủ là D >= 100 + 90 = 190 ms theo điều kiện đã cho và sau khởi động. Nếu có thể mất liên tiếp snapshot hoặc không có cận trễ hữu hạn thì phép tính này không cung cấp bảo đảm tương tự. Chính sách underflow vẫn cần tồn tại.

</details>

### Bài 7. Chọn đúng lớp kỹ thuật

Một lập trình viên thay bộ đệm bằng `shown += (target - shown) * 0.1` mỗi frame và nói: “Mọi máy đều hướng về cùng target nên đã đồng bộ đúng timestamp”.

1. Phát biểu đó sai ở đâu?
2. Với target đứng yên và sai số ban đầu E, sai số sau 10 và 20 lần gọi là bao nhiêu?
3. Đổi thành hệ số theo dt có tự bổ sung cặp snapshot còn thiếu không?

<details>
<summary>Đáp án Bài 7 và lập luận</summary>

Cùng target không xác định cùng tư thế ở cùng timestamp nguồn. Công thức phụ thuộc shown trước đó và số lần gọi. Nó là bộ lọc đuổi mục tiêu.

Sai số sau n lần là E × 0,9^n. Sau 10 lần còn khoảng 0,3487E; sau 20 lần còn khoảng 0,1216E. Nếu số frame mỗi giây khác nhau, cùng thời gian thực có thể có số lần lọc khác nhau.

Hệ số dựa trên dt có thể làm tốc độ suy giảm theo thời gian phù hợp hơn trong điều kiện thích hợp. Nó không tạo ra timestamp, không xác định đoạn bao quanh r và không biết teleport. Vấn đề thời gian và dữ liệu phải giải ở đúng lớp.

</details>

## Câu hỏi tự kiểm tra

Trả lời bằng một hoặc hai câu, không cần chạy mã.

1. Vì sao hai mẫu nhận cách nhau 2 ms không nên được coi là chuyển động nguồn dài 2 ms?
2. Ở r bằng đúng timestamp của mẫu sau teleport, vì sao có thể dùng mẫu đó?
3. Tại sao con trỏ không lùi vẫn có thể nhìn thấy hiệu chỉnh khi snapshot đến muộn?
4. `underflow` khác `gap-hold` ở dữ liệu hiện có như thế nào?
5. Vì sao cùng seq nhưng khác x không được coi là một bản trùng vô hại?
6. D tăng có thể cải thiện điều gì và làm xấu điều gì?
7. Dùng Quaternion.Slerp có tự giải quyết teleport và sai đồng hồ không?
8. Một bộ test 38.612 assertions trên mảng số có cho phép nói “đã kiểm tra hiển thị trong engine” không?

<details>
<summary>Gợi ý đối chiếu</summary>

1. Khoảng nhận đo quá trình vận chuyển/xử lý; khoảng nguồn mới mô tả thời gian giữa trạng thái.
2. Đó là quan sát có sẵn ở đúng thời điểm, không cần dựng quỹ đạo qua gián đoạn.
3. Tập đầu mút có thể đổi khi bổ sung mẫu; không lùi thời gian không đồng nghĩa không đổi ước lượng tư thế.
4. Underflow thiếu đầu phải; gap-hold có hai đầu nhưng khoảng quá thưa theo chính sách.
5. Hai nội dung khác nhau cho cùng định danh mẫu vi phạm hợp đồng, không phải chỉ lặp lại dữ liệu.
6. D lớn tăng cơ hội có đủ dữ liệu phía trước nhưng thêm độ trễ cảm nhận và yêu cầu giữ lịch sử dài hơn.
7. Không. Nó giải quyết biểu diễn/quy luật nội suy quay, không chọn lịch phát lại và không tạo dữ liệu còn thiếu.
8. Không. Chỉ được báo kiểm thử số của mô hình bộ nhớ; cần kiểm tra engine riêng cho kết luận hình ảnh.

</details>

## Checklist nghiệm thu

- [ ] Mọi timestamp đang dùng cùng đơn vị và cùng vòng đời đã chọn.
- [ ] S là một đầu vào có hợp đồng, không phải phép đoán từ giờ nhận cuối.
- [ ] Con trỏ hiển thị có chính sách khi hiệu chỉnh đồng hồ hoặc treo dài.
- [ ] Chỉ nội suy giữa hai mẫu thực sự bao quanh r.
- [ ] Không trộn lerp theo timestamp với bộ lọc đuổi đích mỗi frame.
- [ ] Mẫu trùng, xung đột, đảo thứ tự và stale có kết quả tường minh.
- [ ] Generation chỉ thay đổi qua quyết định vòng đời được kiểm soát.
- [ ] Segment được mang lặp lại, không chỉ gửi một cờ teleport một lần.
- [ ] Góc, không gian tọa độ và quan hệ cha/con có quy ước rõ.
- [ ] Empty, warming, underflow, gap và cut không bị che chung thành “đang mượt”.
- [ ] Pose trình bày không tự quyết định luật chơi có thẩm quyền.
- [ ] Báo cáo kiểm thử tách bằng chứng số khỏi bằng chứng dựng hình.

**Tóm lại:** nội suy mạng không phải thao tác “lerp tới cái mới nhất”. Nó là một hợp đồng phát lại: đúng trục thời gian, đúng hai đầu mút, đúng tính liên tục và đúng quyền sở hữu trạng thái. Khi một điều kiện không còn đúng, trả một chế độ rõ ràng tốt hơn tạo ra một chuyển động đẹp nhưng không có căn cứ.

## Tài liệu tham khảo

Các liên kết sau hỗ trợ từng khía cạnh khác nhau; mã JavaScript của bài không phải bản triển khai chính thức của các engine.

- [Glenn Fiedler: Snapshot Interpolation](https://gafferongames.com/post/snapshot_interpolation/) — nguồn tác giả về phát lại snapshot và đánh đổi đệm/trễ.
- [MDN: performance.now()](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now) — ngữ nghĩa đồng hồ cục bộ đơn điệu và các lưu ý nền tảng.
- [Unity NetworkTransform 2.3.2](https://mp-docs.dl.it.unity3d.com/netcode/2.3.2/components/networktransform/) — tài liệu lưu trữ theo phiên bản về đệm transform và chuyển không gian; khi tích hợp phải đối chiếu tài liệu package đang dùng, không coi 2.3.2 là bản mới nhất.
- [Unity Mathf.LerpAngle, 6000.0](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/mathf/lerpangle) — nội suy góc qua mốc quay vòng.
- [Unity Quaternion.Slerp, 6000.0](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/quaternion/slerp) — nội suy quaternion đơn vị cho trường hợp quay 3D.
- [Godot 4.5: Using physics interpolation](https://docs.godotengine.org/en/4.5/tutorials/physics/interpolation/using_physics_interpolation.html) — phân biệt cơ chế nội suy tick vật lý với bộ đệm mạng và nhận diện lúc cần reset lịch sử.
