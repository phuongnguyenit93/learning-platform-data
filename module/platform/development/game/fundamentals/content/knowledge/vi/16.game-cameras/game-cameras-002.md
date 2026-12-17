# Camera cho góc nhìn từ trên xuống và đi cảnh ngang

> **Trọng tâm bài học:** Camera không chỉ giữ nhân vật trong ảnh. Nó quyết định người chơi nhìn thấy đường nào, đọc được bệ đáp nào và có đủ thời gian chọn hành động tiếp theo hay không. Hai trò chơi có cùng phép chiếu trực giao vẫn cần hai chính sách camera khác nhau: nhìn từ trên xuống thường cần cân bằng hai trục; đi cảnh ngang thường cần giữ ổn định mặt đất và ưu tiên khoảng nhìn phía trước. **Nguyên tắc cốt lõi:** Tách phép chiếu, chính sách mục tiêu và ràng buộc đầu ra; chỉ dùng tâm camera thực sự hiển thị để đối chiếu hình ảnh với input.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt phép chiếu, mục tiêu theo dõi và chính sách bố cục; giải thích vì sao đổi từ camera top-down sang side-scroller không chỉ là đổi tên trục.
- Tính kích thước vùng nhìn trực giao theo tỷ lệ khung hình, chuyển một điểm từ thế giới sang màn hình và chuyển ngược lại.
- Xây dựng lõi camera có điểm neo, vùng không phản ứng, độ trễ theo thời gian và giới hạn bản đồ bằng đơn vị nhất quán.
- Thiết kế một camera khám phá từ trên xuống và một camera đi cảnh ngang không bám toàn bộ chuyển động nhảy.
- Xử lý thay đổi kích thước cửa sổ, phòng nhỏ hơn viewport, dịch chuyển tức thời và trường hợp các ràng buộc không thể đồng thời thỏa mãn.
- Kiểm thử phần số học tự động, đồng thời phân biệt những gì vẫn phải đánh giá bằng hình ảnh và chơi thử.

## 1. Bối cảnh và phạm vi

**Kiến thức đầu vào:** Tọa độ hai chiều, vector vị trí/vận tốc, đơn vị thời gian theo giây, hình chữ nhật bao và vòng lặp cập nhật–kết xuất. Ví dụ dùng JavaScript thuần, không yêu cầu engine hoặc thư viện ngoài. Một đơn vị thế giới có thể là mét, ô gạch hoặc quy ước riêng, miễn mọi phép tính camera sử dụng cùng đơn vị.

**Phạm vi:** Camera trực giao, không xoay, nhìn vuông góc vào mặt phẳng chơi hình chữ nhật. Với bản đồ 3D top-down, ta có thể ánh xạ mặt đất `XZ` sang mặt phẳng tính toán `XY` của bài. Camera nghiêng phối cảnh, phép chiếu đẳng cự và vùng giới hạn đa giác cần thêm biến đổi hoặc bộ giải khác; không được áp dụng nguyên xi công thức hộp nhìn của bài cho chúng.

## 2. Camera là hợp đồng về thông tin

### 2.1. Cùng một tâm nhân vật, hai yêu cầu khác nhau

Trong trò chơi chăm vườn nhìn từ trên xuống, người chơi có thể rẽ lên, xuống, trái hoặc phải. Nếu camera luôn kéo mạnh sang hướng vừa nhấn, góc vườn phía sau biến mất liên tục và khó nhớ vị trí các luống cây. Một khung tương đối ổn định, có một ít khoảng nhìn theo vận tốc, thường dễ đọc hơn.

Trong trò đi cảnh ngang đưa thư qua các đảo nổi, phần không gian quan trọng lại là bệ tiếp theo và mặt đất dưới chân. Nếu camera giữ nhân vật đúng giữa ảnh trong từng nhịp nhảy, toàn bộ cảnh lên xuống theo nhân vật. Người chơi khó phân biệt độ cao cú nhảy với chuyển động của camera. Giữ một mốc dọc ổn định trong cú nhảy ngắn giúp các bệ đóng vai trò thước đo.

Đây là hai lựa chọn thiết kế, không phải hai định luật cho mọi trò chơi. Một trò top-down giải đố theo từng phòng có thể dùng camera đứng yên. Một trò đi cảnh leo tháp phải theo dõi chiều dọc rõ rệt. Hãy xuất phát từ thông tin người chơi cần, rồi mới chọn thuật toán.

| Câu hỏi thiết kế | Nhìn từ trên xuống | Đi cảnh ngang |
|---|---|---|
| Đường di chuyển chủ đạo | Thường trên cả hai trục mặt đất | Thường ngang, có nhảy/rơi theo dọc |
| Mốc ổn định hữu ích | Bố cục phòng, giao lộ, vật mốc | Mặt đất, bệ đáp, hướng tiến |
| Khoảng nhìn thêm | Theo vector vận tốc, giới hạn biên độ | Thường thiên về trục ngang |
| Chuyển động dễ gây khó chịu | Đảo hướng liên tục làm khung lắc hai trục | Bám từng nhịp nhảy làm cả cảnh nhấp nhô |
| Tình huống phá giả định | Phòng nhỏ, chuyển tầng, bản đồ bất đối xứng | Thang máy, trục leo, rơi dài, bệ chuyển động |
| Cách kiểm tra | Rẽ ở giao lộ, quay lại điểm vừa đi qua | Nhảy tại chỗ, đổi hướng, rơi qua nhiều bệ |

### 2.2. Tách ba lớp quyết định

1. **Ống kính/phép chiếu:** Khung nhìn chứa bao nhiêu đơn vị thế giới? Thay đổi kích thước cửa sổ có làm lộ thêm cảnh không?
2. **Mục tiêu và bố cục:** Theo điểm nào? Muốn điểm đó ở đâu trên ảnh? Có nhìn trước hoặc giữ mốc mặt đất không?
3. **Ràng buộc và trình bày:** Không để lộ ngoài bản đồ, giữ nhân vật trong vùng đọc được, làm mượt, cắt cảnh và căn pixel như thế nào?

Một lỗi phổ biến là dùng zoom để sửa mọi vấn đề. Zoom xa hơn có thể giữ nhân vật trong khung nhưng cũng khiến các bệ nhỏ đi và làm việc ước lượng khoảng nhảy khó hơn. Một lỗi khác là kéo camera thật nhanh để sửa mục tiêu theo dõi sai. Nếu mục tiêu là đầu nhân vật đang có hoạt ảnh nhún, camera sẽ vẫn theo cái nhún ấy, chỉ nhanh hơn.

Chọn một **điểm theo dõi ổn định**, chẳng hạn tâm thân hoặc một node riêng gắn với bộ điều khiển chuyển động, không phải chi tiết hoạt ảnh rung lắc. Camera chỉ đọc trạng thái trò chơi; nó không được thay đổi vị trí vật lý của nhân vật để làm đẹp bố cục.

### 2.3. Sơ đồ trách nhiệm trong một khung hình

Sơ đồ phân tách chính sách theo thể loại khỏi lõi camera dùng chung. Nhánh cắt cảnh bỏ qua vùng chết và smoothing nhưng không bỏ qua giới hạn; hàng rào đọc được là tùy chọn, còn việc báo xung đột phải trung thực.

```mermaid
flowchart TD
  A["Đọc trạng thái trình bày, viewport và sự kiện"] --> B{"Viewport và dữ liệu hợp lệ?"}
  B -->|"Không"| X["Trả lỗi đầu vào để adapter xử lý"]
  B -->|"Có"| C{"Chọn chế độ camera"}
  C -->|"Top-down"| D["Tính lead hai trục có trần"]
  C -->|"Side-scroller"| E["Tính lead ngang và mốc dọc có độ nhường"]
  D --> F["Lưu bộ nhớ và tạo mục tiêu Q"]
  E --> F
  F --> G{"Có cut?"}
  G -->|"Có"| H["Đặt tâm theo neo và giới hạn, không smoothing"]
  G -->|"Không"| I["Sửa phần vượt dead zone, giới hạn đích, làm mượt"]
  H --> J["Giữ điểm thật đọc được nếu bật guard"]
  I --> J
  J --> K["Kẹp đầu ra và ghi cờ fit hoặc xung đột"]
  K --> L["Dùng tâm cuối cho render, overlay và ánh xạ input"]
```

Ở nhánh cut, bộ nhớ lead và mốc dọc được đặt lại khi tạo mục tiêu, trước khi lõi đặt tâm. Nếu phòng không chứa được viewport, hàm vẫn trả tâm quy ước cùng cờ fit thất bại; tầng trình bày phải chọn nền ngoài, lens hay viewport khác, không coi nhánh đó là một phép giới hạn thành công.

## 3. Hệ tọa độ và kích thước vùng nhìn

### 3.1. Quy ước duy nhất của bài

- Trong thế giới: `+x` sang phải, `+y` hướng lên.
- Tâm camera: `C = (cx, cy)`.
- Viewport thực sự dùng để vẽ: rộng `W`, cao `H`, tính bằng pixel của không gian kết xuất đang sử dụng.
- Trên viewport: gốc ở góc trên trái; `+sx` sang phải, `+sy` hướng xuống.
- Chiều cao vùng nhìn theo đơn vị thế giới: `Vh > 0`.
- Tỷ lệ khung hình: `a = W / H`.

Khi không xoay và không kéo méo hai trục:

\[
V_w = V_h a,\qquad h_x = V_w/2,\qquad h_y = V_h/2.
\]

`hx`, `hy` là **nửa kích thước vùng nhìn**, không phải kích thước nhân vật hay giới hạn vị trí camera.

Với `W = 1600`, `H = 900`, `Vh = 18`, ta có `Vw = 32`. Một pixel kết xuất ứng với `18/900 = 0,02` đơn vị thế giới. Đổi sang `1200 × 900` nhưng giữ `Vh = 18` thì `Vw = 24`: nhìn thấy ít cảnh hơn ở hai bên, không phải cảnh bị ép ngang.

Trong Unity, `Camera.orthographicSize` là nửa chiều cao vùng nhìn, vì vậy cấu hình tương ứng là `9`, không phải `18`. Chiều rộng còn phụ thuộc aspect. Không suy từ tên trường rằng mọi engine đều dùng cùng một định nghĩa. [Tài liệu Unity về orthographicSize](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/camera/orthographicsize).

### 3.2. Chuyển thế giới sang màn hình và ngược lại

Đặt `k = H / Vh`, có đơn vị pixel trên một đơn vị thế giới. Với điểm thế giới `P = (px, py)`:

\[
s_x = W/2 + (p_x-c_x)k,
\]

\[
s_y = H/2 - (p_y-c_y)k.
\]

Dấu trừ ở công thức `sy` do hai hệ có chiều dương dọc ngược nhau. Phép biến đổi ngược:

\[
p_x = c_x + (s_x-W/2)/k,
\]

\[
p_y = c_y - (s_y-H/2)/k.
\]

Ví dụ `C = (20, 12)`, viewport `1600 × 900`, `Vh = 18`, điểm `(25, 14)` xuất hiện ở `(1050, 350)`. Đưa tọa độ màn hình đó qua phép ngược phải thu lại `(25, 14)` trong sai số số thực.

Các công thức trên xử lý **tọa độ liên tục**. Mép phải hình chữ nhật có tọa độ `W`, dù chỉ số pixel nguyên cuối cùng là `W - 1`. Khi xác định một điểm có nằm trong vùng nhận sự kiện hay không, quy ước nửa mở `[0, W) × [0, H)` thường tránh nhận nhầm điểm ở vùng kề bên.

**Không di chuyển toàn bộ thế giới để giả lập camera.** Đối tượng giữ tọa độ thế giới ổn định; khi vẽ, áp dụng phép biến đổi camera. Giao diện cố định như số thư đã giao hoặc nút tạm dừng nằm trong lớp giao diện, không qua cùng phép biến đổi thế giới.

### 3.3. Viewport không luôn bằng cửa sổ

Nếu có thanh đen, màn hình chia đôi hoặc một bảng giao diện chiếm chỗ, hãy phân biệt:

- Kích thước cửa sổ.
- Hình chữ nhật nội dung trò chơi trong cửa sổ.
- Độ phân giải render target.
- Hình chữ nhật viewport bên trong render target.

Tất cả phép tính aspect và giới hạn phải dựa trên viewport đang hiển thị cảnh. Với viewport đặt tại `(ox, oy)` trong cửa sổ, hãy trừ offset trước khi gọi `screenToWorld`. Một cú nhấp vào thanh đen không nên bị diễn giải thành điểm đi đến ngoài bản đồ.

Trên web, `clientX/clientY` và kích thước backing buffer của canvas không nhất thiết cùng đơn vị. Với canvas **không có border/padding, không xoay hoặc nghiêng bằng CSS**, ánh xạ cơ bản là:

\[
s_x=(clientX-rect.left)\,canvas.width/rect.width,
\]

\[
s_y=(clientY-rect.top)\,canvas.height/rect.height.
\]

Sau đó mới trừ offset của viewport nếu có. Phải bỏ qua phép chia khi kích thước CSS bằng không. Nếu canvas có border/padding, lấy đúng hình chữ nhật nội dung hoặc loại phần đó ra; `getBoundingClientRect()` bao gồm cả chúng. Nếu có CSS transform phức tạp, phải dùng phép nghịch đảo biến đổi phù hợp thay vì công thức tỷ lệ đơn giản. [MDN: getBoundingClientRect()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect).

### 3.4. Chọn chính sách tỷ lệ khung hình bằng mục tiêu chơi

| Chính sách | Giữ gì cố định? | Hệ quả cần chấp nhận |
|---|---|---|
| Giữ chiều cao thế giới | `Vh` | Màn hình rộng thấy thêm hai bên; màn hình hẹp mất khoảng nhìn ngang |
| Giữ chiều rộng thế giới | `Vw`, suy `Vh = Vw/a` | Màn hình cao thấy thêm trên/dưới; phải kiểm tra bệ và tầng khác |
| Giữ vùng chơi chuẩn bằng thanh đen | Aspect và kích thước vùng nhìn chuẩn | Có vùng không vẽ cảnh, cần chuyển input đúng viewport |
| Fit toàn bộ một phòng | Chọn lens chứa phòng | Có thể lộ thêm ngoài phòng hoặc làm nhân vật nhỏ |

Không tự kéo giãn độc lập hai trục để lấp cửa sổ. Nó biến ô vuông thành hình chữ nhật và làm hướng/độ dài hiển thị không nhất quán. Cũng không coi việc màn hình rộng nhìn xa hơn là luôn vô hại: một câu đố khám phá có thể bị lộ thông tin, còn màn hình hẹp có thể làm người chơi không nhìn thấy bệ tiếp theo. Đây là bài toán bố cục màn chơi và thông tin, không chỉ là phép toán aspect.

## 4. Lõi camera dùng chung: neo, vùng chết, độ trễ và biên

### 4.1. Điểm neo không phải vị trí thế giới

Gọi `A = (ax, ay)` là độ lệch bố cục, đo bằng **tỷ phần kích thước toàn khung**, với gốc ở tâm và `+ay` hướng lên như thế giới:

- `(0, 0)`: mục tiêu mong muốn ở tâm ảnh.
- `(-0,15, 0)`: mục tiêu mong muốn ở bên trái tâm bằng 15% chiều rộng.
- `(0, -0,10)`: mục tiêu mong muốn thấp hơn tâm bằng 10% chiều cao.

Vị trí thế giới của điểm neo hiện tại là:

\[
N(C)=C+(a_xV_w, a_yV_h).
\]

Nếu muốn điểm theo dõi `Q` đúng tại neo, tâm lý tưởng là:

\[
C_{ideal}=Q-(a_xV_w, a_yV_h).
\]

Cần phân biệt `Q` với vị trí thật `P` của nhân vật. Chúng có thể khác nhau vì `Q` chứa khoảng nhìn trước hoặc mốc dọc được giữ lại. Vì vậy đặt `Q` đúng neo không bảo đảm `P` đúng neo, và đó có thể chính là dụng ý thiết kế.

### 4.2. Vùng chết chỉ sửa phần vượt ra ngoài

**Vùng chết** hay dead zone là vùng mà trong đó camera không phản ứng với chuyển động nhỏ của mục tiêu. Nó không phải vùng cấm nhân vật di chuyển.

Đặt `D = (dx, dy)` là **nửa kích thước vùng chết theo tỷ phần toàn khung**. Ví dụ `dx = 0,10` tạo vùng rộng tổng cộng `20%` chiều rộng, không phải `10%`. Để vùng này nằm trong khung, cần `abs(ax) + dx < 0,5` và tương tự cho trục dọc.

Với `e = Q - N(C)`, định nghĩa:

\[
outside(e,h)=
\begin{cases}
e-h,& e>h,\\
e+h,& e<-h,\\
0,& \text{còn lại}.
\end{cases}
\]

Tâm đích trước giới hạn:

\[
C_{goal}=C+\bigl(outside(e_x,d_xV_w),\ outside(e_y,d_yV_h)\bigr).
\]

Đây là lượng dịch chuyển nhỏ nhất trên từng trục để đưa `Q` về **mép** vùng chết. Nếu cứ ra khỏi vùng là đưa mục tiêu ngay vào chính giữa, camera sẽ có một cú bật lớn ở biên. Vùng chết lớn hơn giúp cảnh đứng yên lâu hơn nhưng cũng làm vị trí nhân vật trên màn hình thay đổi nhiều hơn.

Dead zone khác smoothing: dead zone quyết định **có cần thay đổi tâm hay không**; smoothing quyết định **đi đến tâm đích nhanh thế nào**. Có thể dùng một trong hai, cả hai hoặc không dùng cái nào.

### 4.3. Làm mượt theo half-life

Tránh hệ số cố định theo khung như `camera += (goal - camera) * 0.1` nếu muốn cảm giác ổn định giữa các tốc độ kết xuất. Thay vào đó, dùng half-life `T > 0`, tức thời gian để sai số còn một nửa **khi đích giữ nguyên**:

\[
\alpha(\Delta t,T)=1-2^{-\Delta t/T},
\]

\[
C_{new}=C+\alpha(C_{goal}-C).
\]

Dùng `Tx` và `Ty` riêng cho hai trục. `T` nhỏ phản ứng nhanh; `T` lớn chậm hơn. Với `T = 0,25 s`, sau `0,25 s` sai số còn một nửa, sau `0,50 s` còn một phần tư nếu không bị ràng buộc hoặc đích khác tác động.

Công thức là nghiệm chính xác cho mô hình đích đứng yên trong đoạn thời gian. Nó **không** bảo đảm hai mô phỏng khác tần số lấy mẫu sẽ trùng tuyệt đối khi nhân vật, vùng chết, trạng thái tiếp đất hoặc giới hạn đang thay đổi. Kiểm thử tính nhất quán ở đích cố định chỉ xác nhận phần làm mượt, không xác nhận toàn hệ thống độc lập mọi lịch cập nhật.

Độ trễ luôn có giá. Với mục tiêu chạy đều, camera làm mượt thường ở phía sau mục tiêu; smoothing chậm cộng với dead zone lớn có thể khiến nhân vật ra mép ảnh. Cần kiểm tra ở vận tốc lớn nhất của trò chơi, không chỉ lúc đi bộ chậm.

### 4.4. Giới hạn toàn bộ khung nhìn, không chỉ tâm

Cho bản đồ hình chữ nhật:

\[
[x_{min},x_{max}]\times[y_{min},y_{max}].
\]

Khi khung vừa được trong bản đồ, miền tâm hợp lệ là:

\[
c_x\in[x_{min}+h_x,x_{max}-h_x],
\]

\[
c_y\in[y_{min}+h_y,y_{max}-h_y].
\]

Ví dụ bản đồ `[0,100] × [0,60]`, vùng nhìn `32 × 18` cho tâm hợp lệ `[16,84] × [9,51]`. Kẹp `cx` vào `[0,100]` sẽ vẫn lộ ra ngoài bản đồ một nửa khung ở hai đầu.

Trình tự dùng trong ví dụ:

1. Tính lại vùng nhìn hiện hành sau resize/zoom.
2. Đưa tâm hiện tại về miền hợp lệ, vì tâm cũ có thể hết hợp lệ sau resize.
3. Tạo đích từ mục tiêu, neo và vùng chết.
4. Kẹp đích vào miền hợp lệ.
5. Làm mượt từ tâm hợp lệ hiện tại tới đích.
6. Kẹp kết quả lần nữa để bảo vệ hợp đồng ở đầu ra.

Với miền hợp lệ hình chữ nhật cố định, đoạn nội suy giữa hai điểm hợp lệ cũng nằm trong miền đó. Lần kẹp cuối vẫn làm ý nghĩa hàm rõ ràng và an toàn trước thay đổi ở các bước sau. Không được suy rộng tính chất này sang miền không lồi hoặc bộ giải giới hạn đa giác phức tạp.

### 4.5. Khi không tồn tại tâm hợp lệ

Nếu bản đồ chỉ rộng `10` nhưng viewport rộng `32`, khoảng `[xmin + 16, xmax - 16]` bị đảo. Không có giá trị camera nào vừa giữ đúng lens vừa không nhìn ra ngoài bản đồ.

Trong mẫu, trục không vừa được đặt ở trung điểm bản đồ và trả cờ `fitsX = false` hoặc `fitsY = false`. Cờ này không tự vẽ thanh đen; nó báo cho lớp thiết kế/trình bày rằng hợp đồng không thể thỏa mãn.

Chọn rõ một phương án:

- Cho phép nền trang trí ngoài vùng chơi.
- Dùng viewport/phòng chuẩn có thanh đen hoặc mặt nạ.
- Zoom vào để khung nằm gọn trong phòng, chấp nhận không thấy toàn phòng.
- Đổi vùng giới hạn camera hoặc chọn một bố cục cố định dành riêng cho phòng đó.

Với phòng rộng `Bw`, cao `Bh` và aspect `a`, muốn **khung nằm trong phòng** phải chọn `Vh <= min(Bh, Bw/a)`. Muốn **toàn phòng nằm trong khung** lại cần `Vh >= max(Bh, Bw/a)`. Hai bài toán ngược nhau; dùng nhầm `min` và `max` là lỗi rất khó chữa bằng cách kéo tâm camera.

## 5. Camera nhìn từ trên xuống

### 5.1. Theo hai trục, nhưng không nhất thiết đối xứng tuyệt đối

Bắt đầu với neo giữa ảnh, vùng chết vừa phải theo cả hai trục và cùng half-life. Sau đó chỉnh bằng thử nghiệm ở giao lộ, căn phòng hẹp và rìa bản đồ. Nếu game có một dải giao diện cố định che phía dưới, có thể nâng nội dung hoặc thu viewport thay vì ép nhân vật vào một vị trí khó hiểu.

Một bản đồ nhiều lối rẽ hưởng lợi từ sự ổn định: người chơi dễ đối chiếu vật mốc khi quay đầu. Không nên xoay cả camera chỉ vì nhân vật đổi hướng trong một trò cần nhớ phương hướng bản đồ, trừ khi đó là lựa chọn có chủ đích và đã có cách định hướng lại.

### 5.2. Nhìn trước bằng vận tốc có giới hạn

Một lựa chọn đơn giản:

\[
L_{raw}=\operatorname{capLength}(V\,t_{look},L_{max}),\qquad Q=P+L.
\]

`V` là vận tốc thế giới ổn định của nhân vật, `tlook` tính bằng giây, `Lmax` tính bằng đơn vị thế giới. Trong mẫu, làm mượt `Lraw` trước khi cộng vào `P` để đảo hướng không khiến khung lập tức giật sang phía đối diện.

Giới hạn theo **độ dài vector** giúp đường chéo không nhìn xa hơn chỉ vì mỗi trục đều đạt giới hạn. Nếu muốn giới hạn theo từng trục vì thiết kế, hãy nói rõ đó là hộp giới hạn chứ không phải bán kính.

Không ước lượng vận tốc camera từ chênh lệch điểm sprite đang nhún. Ưu tiên vận tốc chuyển động của bộ điều khiển. Sau teleport, xóa lịch sử lead; nếu không, camera có thể vẫn nhìn về hướng trước khi dịch chuyển.

Cinemachine Position Composer cũng tách nhìn trước, smoothing và vùng chết; tài liệu lưu ý dự đoán từ chuyển động nhiễu có thể khuếch đại rung. Đó là lý do cần ổn định đầu vào, không chỉ làm mượt đầu ra. [Tài liệu Position Composer 3.1](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachinePositionComposer.html).

### 5.3. Tương tác chuột phải dùng camera đang hiển thị

Trong trò chăm vườn, nhấp lên một ô đất nên chọn đúng ô đang thấy. Hãy chuyển chuột sang thế giới bằng tâm **đang được dùng để vẽ ảnh**, không phải `Cgoal` mà camera còn đang đuổi theo.

Nếu lấy một camera cho hình vẽ và một camera khác cho picking, lỗi sẽ lớn lên khi smoothing chậm hoặc camera bị kẹp biên. Tương tự, một icon chỉ đường ngoài màn hình cần phép chiếu hiện hành trước khi kẹp icon vào viền giao diện.

Với nhiều viewport, mỗi viewport có camera và phép đổi input riêng. Camera minimap không được âm thầm trở thành camera dùng để xử lý nhấp trên màn hình chơi chính.

### 5.4. Phòng và vật che khuất

Camera đúng tâm không có nghĩa thông tin quan trọng đã đọc được. Tán cây hoặc mái nhà có thể che nhân vật trong trò top-down. Hãy tách giải pháp che khuất, ví dụ làm mờ vật cản trình bày hoặc dùng dấu chỉ vị trí, khỏi việc thay đổi va chạm thật.

Khi băng qua cửa phòng, có thể chọn giới hạn mới và cắt hoặc chuyển cảnh. Nếu hai miền tâm hợp lệ tách rời, không có đường nội suy nào bảo đảm luôn nằm trong cả hai. Một màn chuyển mờ ngắn hoặc cắt có chủ đích có thể trung thực hơn lời hứa “blend luôn không lộ ngoài bản đồ”.

## 6. Camera đi cảnh ngang

### 6.1. Không buộc camera bám đường parabol của mọi cú nhảy

Tách trạng thái camera dọc khỏi tọa độ dọc tức thời của nhân vật. Một quy tắc nền tảng:

- Khi đứng trên bề mặt ổn định, cập nhật mốc dọc theo nhân vật.
- Trong cú nhảy ngắn, giữ mốc gần vị trí cất cánh.
- Nếu nhân vật cách mốc quá xa, cho mốc di chuyển để không bị giữ ngoài vùng nhìn.
- Khi đáp xuống, cập nhật mốc mới nhưng vẫn qua chính sách smoothing phù hợp.
- Khi teleport hoặc đổi cảnh có cắt, đặt lại mốc và lịch sử theo vị trí mới.

Ở đây `grounded` là kết quả va chạm từ hệ thống di chuyển, không phải suy ra từ `vy == 0`: tại đỉnh nhảy, vận tốc dọc cũng có thể bằng không dù nhân vật đang trên không. Bệ chuyển động, thang dây và thang máy có thể cần trạng thái riêng.

### 6.2. Mốc dọc có độ nhường

Gọi `Yhold` là mốc được giữ, `py` là điểm theo dõi nhân vật và `Sair` là độ nhường khi trên không. Nếu chưa tiếp đất:

\[
Y_{hold,new}=clamp(Y_{hold,old},p_y-S_{air},p_y+S_{air}).
\]

Nếu nhân vật còn cách mốc không quá `Sair`, mốc không đổi. Nếu nhảy cao hoặc rơi xa hơn, mốc dịch chuyển đủ để khoảng cách không vượt `Sair`. Đây là bộ lọc chính sách cho mục tiêu dọc, không phải giải pháp bảo đảm nhân vật còn trong ảnh: dead zone, smoothing và lens vẫn có thể tạo thêm khoảng cách.

Ở mẫu, đặt `Qy = Yhold`. Bố cục dọc có neo thấp hơn tâm một chút để dành chỗ phía trên. Nhưng khi thiết kế màn chơi chủ yếu rơi xuống, cần bố cục cho thấy bệ dưới, không giữ nguyên cấu hình dành cho leo lên. Có thể chọn vùng camera theo thiết kế màn hoặc chuyển trạng thái có hysteresis, thay vì đảo neo mỗi khi `vy` thay đổi dấu.

### 6.3. Nhìn ngang và đổi hướng

Hai cách phổ biến:

1. **Theo vận tốc ngang có lọc:** Tiến nhẹ khi bắt đầu chạy, giảm dần khi dừng. Phù hợp ví dụ của bài.
2. **Theo hướng tiến đã ổn định:** Giữ khoảng nhìn sang hướng cuối cùng, chỉ đổi khi người chơi đã thực sự đổi hướng. Cần ngưỡng/timer hoặc logic xác nhận để không đảo vì nhiễu gần vận tốc không.

Không dùng `sign(vx)` thô để nhảy từ `+Lmax` sang `-Lmax` trong một khung. Cũng đừng cộng vô hạn cả neo lệch trái lẫn lookahead lớn; nhân vật có thể bị đẩy quá xa sang trái trên màn hình. Giới hạn thông tin quan trọng bằng phép chiếu thật ở vận tốc lớn nhất.

### 6.4. Hàng rào đọc được là một ràng buộc riêng

Có thể dùng một vùng an toàn, nhỏ hơn khung, dành cho điểm theo dõi thật `P`. Sau bước theo mục tiêu, nếu `P` vượt vùng này, dịch camera lượng nhỏ nhất để đưa `P` về biên rồi áp dụng giới hạn bản đồ.

Cần hiểu thứ tự ưu tiên:

1. Nhân vật và chuyển động thật là đầu vào, không bị camera sửa.
2. Giới hạn bản đồ là ràng buộc đầu ra của mẫu.
3. Trong khả năng cho phép, vùng an toàn giữ điểm nhân vật đọc được.
4. Bố cục và smoothing được nhường khi hai mục trên cần can thiệp.

Nếu nhân vật nằm ngoài vùng camera được phép nhìn hoặc vùng an toàn quá nhỏ, hai ràng buộc có thể mâu thuẫn. Hàm mẫu trả `inside = false` sau phép kẹp cuối; không giả vờ luôn thành công. Nếu yêu cầu giữ **toàn bộ thân**, phải trừ bán kính/nửa kích thước hộp nhân vật khỏi vùng an toàn hoặc kiểm tra cả hình bao, không chỉ tâm.

Vùng an toàn có thể gây điều chỉnh nhanh hơn smoothing. Hãy dùng overlay để thấy lúc nào nó can thiệp, tránh hiểu nhầm đó là lỗi của công thức làm mượt.

### 6.5. Parallax là trình bày, không phải camera vật lý thứ hai

Lớp núi xa có thể dịch chậm hơn cảnh chính để tạo chiều sâu. Đó là phép biến đổi của lớp nền. Hệ va chạm và điểm tương tác vẫn nằm trong hệ thế giới của lớp chơi.

Hãy lưu camera thật một lần rồi suy các offset nền từ nó; không tích lũy sai số parallax bằng cách cộng tùy tiện mỗi khung. Khi camera cắt, các lớp nền cũng cần xử lý chuyển cảnh nhất quán. Một nền trôi khác hướng lúc hồi sinh rất dễ làm người chơi nghĩ nhân vật bị dịch chuyển sai.

## 7. Ví dụ hoàn chỉnh: một lõi, hai chính sách

### 7.1. Hợp đồng đầu vào và giới hạn mẫu

Chương trình dưới đây là một tệp CommonJS độc lập. Lưu thành `camera-two-modes.cjs`, chạy bằng `node camera-two-modes.cjs`. Không cần cài package. Chương trình kiểm tra số học và trạng thái; nó không mở cửa sổ hay vẽ một màn chơi.

- Mọi vị trí/vận tốc dùng quy ước thế giới `+y` hướng lên.
- `view` mô tả viewport không xoay, không kéo méo.
- `bounds` là hình chữ nhật thế giới, có diện tích dương.
- `dead` là **nửa vùng chết / toàn kích thước viewport**.
- `half` là half-life theo giây, phải dương.
- `cut` bỏ qua dead zone và smoothing, đặt tâm theo mục tiêu được kẹp.
- `dt = 0` không tiến smoothing, nhưng resize vẫn có thể ép tâm về biên hợp lệ.
- Không có camera shake, zoom động, giới hạn đa giác hoặc đồng bộ mạng trong ví dụ.

```javascript
// camera-two-modes.cjs
'use strict';
const assert = require('node:assert/strict');

function finite(n, label) {
  if (!Number.isFinite(n)) throw new TypeError(`${label}: finite required`);
}
function vector(p, label) {
  finite(p.x, `${label}.x`); finite(p.y, `${label}.y`);
}
function positive(n, label) {
  finite(n, label);
  if (n <= 0) throw new RangeError(`${label}: positive required`);
}
function clamp(n, lo, hi) { return Math.max(lo, Math.min(hi, n)); }
function outside(error, halfSize) {
  if (error > halfSize) return error - halfSize;
  if (error < -halfSize) return error + halfSize;
  return 0;
}
function alpha(dt, halfLife) {
  finite(dt, 'dt'); positive(halfLife, 'halfLife');
  if (dt < 0) throw new RangeError('dt: nonnegative required');
  // expm1 keeps useful precision when dt is very small.
  return -Math.expm1(-Math.LN2 * dt / halfLife);
}
function smooth(a, b, dt, halfLife) {
  return a + (b - a) * alpha(dt, halfLife);
}
function makeView(width, height, spanY) {
  positive(width, 'width'); positive(height, 'height');
  positive(spanY, 'spanY');
  const spanX = spanY * width / height;
  positive(spanX, 'spanX');
  return { width, height, spanX, spanY, pixelsPerUnit: height / spanY };
}
function worldToScreen(p, c, view) {
  vector(p, 'point'); vector(c, 'camera');
  const k = view.pixelsPerUnit;
  return {
    x: view.width / 2 + (p.x - c.x) * k,
    y: view.height / 2 - (p.y - c.y) * k
  };
}
function screenToWorld(s, c, view) {
  vector(s, 'screen'); vector(c, 'camera');
  const k = view.pixelsPerUnit;
  return {
    x: c.x + (s.x - view.width / 2) / k,
    y: c.y - (s.y - view.height / 2) / k
  };
}
function validBounds(b) {
  for (const key of ['minX', 'maxX', 'minY', 'maxY']) finite(b[key], key);
  if (b.maxX <= b.minX || b.maxY <= b.minY) {
    throw new RangeError('bounds: positive area required');
  }
}
function confine(c, view, b) {
  vector(c, 'camera'); validBounds(b);
  const hx = view.spanX / 2, hy = view.spanY / 2;
  const fitsX = b.maxX - b.minX >= view.spanX;
  const fitsY = b.maxY - b.minY >= view.spanY;
  return {
    center: {
      x: fitsX ? clamp(c.x, b.minX + hx, b.maxX - hx)
               : b.minX / 2 + b.maxX / 2,
      y: fitsY ? clamp(c.y, b.minY + hy, b.maxY - hy)
               : b.minY / 2 + b.maxY / 2
    },
    fitsX, fitsY
  };
}
function validConfig(cfg) {
  vector(cfg.anchor, 'anchor'); vector(cfg.dead, 'dead');
  vector(cfg.half, 'half');
  for (const axis of ['x', 'y']) {
    if (cfg.dead[axis] < 0 ||
        Math.abs(cfg.anchor[axis]) + cfg.dead[axis] >= 0.5) {
      throw new RangeError('dead zone must fit strictly inside view');
    }
    positive(cfg.half[axis], `half.${axis}`);
  }
}
function stepCamera(c, q, view, b, cfg, dt, cut = false) {
  vector(q, 'target'); validConfig(cfg); alpha(dt, cfg.half.x);
  const base = confine(c, view, b).center;
  const ax = cfg.anchor.x * view.spanX;
  const ay = cfg.anchor.y * view.spanY;
  const rawGoal = cut ? { x: q.x - ax, y: q.y - ay } : {
    x: base.x + outside(q.x - (base.x + ax), cfg.dead.x * view.spanX),
    y: base.y + outside(q.y - (base.y + ay), cfg.dead.y * view.spanY)
  };
  const goal = confine(rawGoal, view, b).center;
  const next = cut ? goal : {
    x: smooth(base.x, goal.x, dt, cfg.half.x),
    y: smooth(base.y, goal.y, dt, cfg.half.y)
  };
  return confine(next, view, b);
}
function capLength(v, maxLength) {
  vector(v, 'lead'); positive(maxLength, 'maxLength');
  const length = Math.hypot(v.x, v.y);
  const scale = length > maxLength ? maxLength / length : 1;
  return { x: v.x * scale, y: v.y * scale };
}
function topTarget(memory, p, velocity, dt, cut = false) {
  vector(p, 'player'); vector(velocity, 'velocity');
  const desiredLead = capLength({
    x: velocity.x * 0.25, y: velocity.y * 0.25
  }, 1.8);
  const lead = cut ? { x: 0, y: 0 } : {
    x: smooth(memory.lead.x, desiredLead.x, dt, 0.12),
    y: smooth(memory.lead.y, desiredLead.y, dt, 0.12)
  };
  return { memory: { lead }, q: { x: p.x + lead.x, y: p.y + lead.y } };
}
function sideTarget(memory, p, velocity, grounded, dt, cut = false) {
  vector(p, 'player'); vector(velocity, 'velocity');
  const airSlack = 2;
  const heldY = grounded || cut ? p.y
    : clamp(memory.heldY, p.y - airSlack, p.y + airSlack);
  const leadX = cut ? 0
    : smooth(memory.leadX, clamp(velocity.x * 0.25, -2, 2), dt, 0.15);
  return {
    memory: { heldY, leadX },
    q: { x: p.x + leadX, y: heldY }
  };
}
function keepPointVisible(c, p, view, b, fraction) {
  vector(p, 'player'); vector(fraction, 'safe fraction');
  for (const axis of ['x', 'y']) {
    if (fraction[axis] <= 0 || fraction[axis] >= 0.5) {
      throw new RangeError('safe half-size fraction must be in (0, 0.5)');
    }
  }
  const hx = view.spanX * fraction.x, hy = view.spanY * fraction.y;
  const result = confine({
    x: c.x + outside(p.x - c.x, hx),
    y: c.y + outside(p.y - c.y, hy)
  }, view, b);
  const epsilon = 1e-9;
  return {
    ...result,
    inside: Math.abs(p.x - result.center.x) <= hx + epsilon &&
            Math.abs(p.y - result.center.y) <= hy + epsilon
  };
}

// Production adapters should own one set of these states per camera.
const topConfig = {
  anchor: { x: 0, y: 0 }, dead: { x: 0.10, y: 0.10 },
  half: { x: 0.18, y: 0.18 }
};
const sideConfig = {
  anchor: { x: -0.15, y: -0.10 }, dead: { x: 0.08, y: 0.18 },
  half: { x: 0.12, y: 0.22 }
};
const view = makeView(1600, 900, 18);
const bounds = { minX: 0, maxX: 100, minY: 0, maxY: 60 };
const wideBounds = { minX: -1000, maxX: 1000, minY: -1000, maxY: 1000 };
const immediateGoalConfig = {
  anchor: { x: 0, y: 0 }, dead: { x: 0, y: 0 },
  half: { x: 0.25, y: 0.25 }
};
function near(actual, expected, epsilon = 1e-9) {
  assert.ok(Math.abs(actual - expected) <= epsilon, `${actual} != ${expected}`);
}
function nearPoint(a, b) { near(a.x, b.x); near(a.y, b.y); }

// Projection and round trips across 1000 different world positions.
near(view.spanX, 32); near(view.pixelsPerUnit, 50);
nearPoint(worldToScreen({ x: 25, y: 14 }, { x: 20, y: 12 }, view),
          { x: 1050, y: 350 });
for (let i = 0; i < 1000; ++i) {
  const p = { x: i * 0.173 - 83, y: Math.sin(i) * 40 };
  const c = { x: 20, y: 12 };
  nearPoint(screenToWorld(worldToScreen(p, c, view), c, view), p);
}
// Boundary inclusive and impossible viewport cases.
nearPoint(confine({ x: 0, y: 60 }, view, bounds).center, { x: 16, y: 51 });
const tiny = confine({ x: 90, y: -90 }, view,
                     { minX: 0, maxX: 10, minY: 0, maxY: 6 });
nearPoint(tiny.center, { x: 5, y: 3 });
assert.equal(tiny.fitsX, false); assert.equal(tiny.fitsY, false);
const exact = confine({ x: -100, y: 100 }, view,
                      { minX: 0, maxX: 32, minY: 0, maxY: 18 });
nearPoint(exact.center, { x: 16, y: 9 });
assert.equal(exact.fitsX && exact.fitsY, true);
// No reaction while target stays within the dead zone.
const still = stepCamera({ x: 20, y: 12 }, { x: 21, y: 13 },
                         view, bounds, topConfig, 0.25);
nearPoint(still.center, { x: 20, y: 12 });
// Numerical case A: half-life 0.25 and one quarter second.
const caseA = stepCamera({ x: 20, y: 12 }, { x: 25, y: 14 },
  view, bounds, { ...topConfig, half: { x: 0.25, y: 0.25 } }, 0.25);
nearPoint(caseA.center, { x: 20.9, y: 12.1 });
// Numerical case B: left/lower anchor and a held vertical target.
const caseB = stepCamera({ x: 20, y: 8 }, { x: 24, y: 9 },
  view, wideBounds, { ...sideConfig, half: { x: 0.25, y: 0.25 } }, 0.25);
nearPoint(caseB.center, { x: 23.12, y: 8 });
// Cut ignores dead zone and resets position immediately, including at dt=0.
const cut = stepCamera({ x: 20, y: 12 }, { x: 99, y: 59 },
                        view, bounds, topConfig, 0, true);
nearPoint(cut.center, { x: 84, y: 51 });
// Fixed stationary goal: one second gives the same result at 30/60/144 Hz.
for (const hz of [30, 60, 144]) {
  let c = { x: 0, y: 0 };
  for (let i = 0; i < hz; ++i) {
    c = stepCamera(c, { x: 32, y: 16 }, view, wideBounds,
                   immediateGoalConfig, 1 / hz).center;
  }
  nearPoint(c, { x: 30, y: 15 });
}
// Resize invalidates old legal center even with no time advancement.
const wider = makeView(2400, 900, 18);
const resized = stepCamera({ x: 16, y: 9 }, { x: 16, y: 9 },
                           wider, bounds, topConfig, 0);
nearPoint(resized.center, { x: 24, y: 9 });
// Target policy checks; top-down diagonal lead remains bounded.
const top = topTarget({ lead: { x: 0, y: 0 } }, { x: 20, y: 12 },
                      { x: 100, y: 100 }, 1);
assert.ok(Math.hypot(top.memory.lead.x, top.memory.lead.y) <= 1.8 + 1e-9);
let side = sideTarget({ heldY: 5, leadX: 0 }, { x: 20, y: 6.5 },
                      { x: 0, y: 0 }, false, 0.1);
near(side.q.y, 5);
side = sideTarget(side.memory, { x: 20, y: 10 },
                  { x: 0, y: 0 }, false, 0.1);
near(side.q.y, 8);
side = sideTarget(side.memory, { x: 20, y: 7 },
                  { x: 0, y: 0 }, true, 0.1);
near(side.q.y, 7);
side = sideTarget(side.memory, { x: 70, y: 25 },
                  { x: 8, y: 0 }, false, 0, true);
near(side.memory.heldY, 25); near(side.memory.leadX, 0);
// Safety correction can succeed, or explicitly report a conflict.
const safe = keepPointVisible({ x: 40, y: 20 }, { x: 60, y: 20 },
                              view, bounds, { x: 0.4, y: 0.4 });
nearPoint(safe.center, { x: 47.2, y: 20 }); assert.equal(safe.inside, true);
const conflict = keepPointVisible({ x: 16, y: 20 }, { x: 0, y: 20 },
                                  view, bounds, { x: 0.4, y: 0.4 });
assert.equal(conflict.inside, false);
// Invalid inputs fail loudly rather than emitting a silent NaN camera.
assert.throws(() => makeView(100, 0, 18), RangeError);
assert.throws(() => alpha(-0.1, 0.2), RangeError);
assert.throws(() => alpha(0.1, 0), RangeError);
assert.throws(() => makeView(NaN, 900, 18), TypeError);
assert.throws(() => validConfig({ ...topConfig, dead: { x: 0.5, y: 0 } }),
              RangeError);
assert.throws(() => confine({ x: 0, y: 0 }, view,
              { minX: 0, maxX: 0, minY: 0, maxY: 10 }), RangeError);
console.log('PASS: projection, bounds, smoothing, two modes, cuts and invalid input');
```

Đầu ra chuẩn khi tất cả assertion trong chương trình chạy thành công:

```text
PASS: projection, bounds, smoothing, two modes, cuts and invalid input
```

Dòng này là kết quả kiểm thử số học, không phải ảnh chụp game hoặc bằng chứng đã kiểm tra cảm giác chuyển động. Nếu một assertion ném lỗi, giải quyết điều kiện sai trước khi dùng kết quả tính camera cho bước tích hợp.

### 7.2. Cách kết nối hai chính sách vào một khung hình

Khởi tạo bộ nhớ chính sách từ vị trí xuất hiện của nhân vật. Ở top-down, lead khởi đầu bằng không. Ở side-scroller, `heldY` khởi đầu bằng `player.y`, `leadX = 0`. Mỗi camera giữ bộ nhớ riêng, không dùng chung một đối tượng lịch sử giữa hai người chơi.

Quy trình cho một khung hiển thị:

1. Lấy vị trí nhân vật đã nội suy dùng cho hình ảnh và vận tốc/trạng thái chuyển động tương ứng.
2. Tạo `view` từ viewport hiện tại, hoặc dùng giá trị cache khi kích thước và lens không đổi.
3. Gọi `topTarget` **hoặc** `sideTarget`, lưu bộ nhớ mới và lấy `q`.
4. Gọi `stepCamera` với cấu hình tương ứng, lưu `result.center`.
5. Nếu thiết kế bật hàng rào đọc được, gọi `keepPointVisible` với điểm nhân vật thật; lưu tâm sau sửa và theo dõi `inside`.
6. Dùng đúng tâm đầu ra này để vẽ thế giới, vẽ overlay gỡ lỗi và đổi tọa độ input theo chính sách thời điểm input của game.

Không gọi cả hai chính sách liên tiếp rồi giữ kết quả cuối. Chọn chế độ là một quyết định trạng thái; khi đổi chế độ, khởi tạo bộ nhớ của chế độ mới hoặc định nghĩa rõ cách chuyển tiếp. Một bước đổi `mode` không được để lại `heldY` của phòng cũ.

Các hàm số học không thay thế kiểm tra dữ liệu ở biên hệ thống. `view` phải được tạo qua `makeView`, bộ nhớ phải được khởi tạo đúng cấu trúc, `grounded`/`cut` phải là boolean do adapter cung cấp và trạng thái đầu vào phải hữu hạn. Nếu nhận trạng thái ngoại vi không đáng tin, kiểm tra schema trước khi gọi. Chương trình minh họa không tuyên bố là thư viện nhận mọi đối tượng JavaScript tùy ý.

### 7.3. Những điều chương trình thật sự xác nhận

Nếu chương trình kết thúc bình thường, các assertion xác nhận những tình huống số học đã viết: phép biến đổi hai chiều, giới hạn hình chữ nhật, phòng quá nhỏ, đích tĩnh ở vài tần số lấy mẫu, hai chính sách mục tiêu, cắt và một số đầu vào sai.

Nó chưa xác nhận:

- Màn chơi có đủ khoảng nhìn để người chơi quyết định.
- Nhân vật và camera được cập nhật đúng thứ tự trong engine cụ thể.
- Pixel art không rung trên màn hình thật.
- Một quá trình rơi nhanh luôn dễ chịu.
- Các phiên bản API engine bất kỳ đều có cùng tên trường hoặc cùng pipeline.

Không dùng dòng `PASS` làm bằng chứng đã chơi thử hoặc đã render camera trong GPU. Sau khi gắn engine, cần bước kiểm tra trực quan riêng.

## 8. Phân tích sản phẩm mẫu: vườn trên cao và đường đưa thư

### 8.1. Dữ kiện và yêu cầu đầu ra

Dùng viewport `1600 × 900`, `Vh = 18`, nên vùng nhìn là `32 × 18`, tỷ lệ `50 px/đơn vị`. Hai tình huống độc lập, không nối trạng thái từ A sang B.

**Ca A — Khu vườn top-down:** Tâm hiện tại `(20,12)`, mục tiêu sau tính lead `Q = (25,14)`. Neo giữa, nửa dead zone `(0,10; 0,10)` theo tỷ phần toàn khung. Bản đồ `[0,100] × [0,60]`. Half-life hai trục đều `0,25 s`, bước `0,25 s`. Không cắt.

**Ca B — Đi cảnh ngang:** Tâm hiện tại `(20,8)`, vị trí thật của nhân vật `(22,9)`, mục tiêu đã tính được `Q = (24,9)` sau khoảng nhìn trước ngang. Neo `(-0,15; -0,10)`, nửa dead zone `(0,08; 0,18)`. Bản đồ đủ lớn để không kẹp ở các vị trí xét. Half-life `0,25 s`, bước `0,25 s`. Không cắt.

Yêu cầu đầu ra: Tính tâm sau một bước, phân biệt vị trí thật với mục tiêu dự đoán và giải thích vì sao camera có hoặc không dịch dọc.

### 8.2. Ca A: sửa phần vượt vùng chết

Nửa dead zone theo thế giới là `(3,2; 1,8)`. Neo ở tâm nên sai số mục tiêu `(5,2)`. Phần vượt vùng chết là `(1,8; 0,2)`, tạo tâm đích `(21,8; 12,2)`.

Miền tâm hợp lệ là `[16,84] × [9,51]`, nên đích không bị sửa. Sau đúng một half-life, `alpha = 0,5`, kết quả:

\[
C_{new}=(20,9;12,1).
\]

Nếu đưa ngay mục tiêu về tâm, đích đã là `(25,14)`; đó là một chính sách khác, không phải cách thực hiện dead zone đang học. Nếu hệ số theo khung cố định, cùng `0,25 s` ở hai tốc độ khung hình khác nhau sẽ không có cùng số bước và khó đối chiếu hơn.

### 8.3. Ca B: bố cục ngang lệch nhưng dọc vẫn yên

Điểm neo thế giới hiện tại:

\[
N=(20-0,15\cdot32,\ 8-0,10\cdot18)=(15,2;6,2).
\]

Sai số tới `Q` là `(8,8;2,8)`. Nửa dead zone thế giới là `(2,56;3,24)`. Chỉ trục ngang vượt vùng chết; phần vượt `(6,24;0)`. Tâm đích `(26,24;8)`, kết quả sau một half-life:

\[
C_{new}=(23,12;8).
\]

Nhân vật thật ở `(22,9)` được vẽ tại:

\[
s_x=800+(22-23,12)50=744,\qquad
s_y=450-(9-8)50=400.
\]

Nó chưa ở vị trí neo lý tưởng, vì camera còn smoothing và `Q` nằm trước nhân vật hai đơn vị. Cố gắng “sửa” bằng cách cưỡng bức tâm nhân vật vào neo mỗi khung sẽ phá cả lead lẫn vùng chết.

### 8.4. Vì sao chọn bốn quyết định này?

1. **Một lõi phép chiếu/giới hạn cho cả hai:** Các phép đổi tọa độ và biên có thể kiểm tra một lần; khác biệt thể loại nằm ở chính sách mục tiêu và bố cục.
2. **Giữ chiều cao thế giới trong mẫu:** Dễ suy kích thước ô và bệ theo dọc, nhưng bắt buộc kiểm tra viewport hẹp vì mất khoảng nhìn ngang.
3. **Nhìn trước có trần:** Tốc độ bất thường không đẩy mục tiêu dự đoán đi vô hạn; vẫn cần xử lý teleport bằng cắt chứ không suy nó thành vận tốc thường.
4. **Mốc dọc có độ nhường:** Nhảy nhỏ không kéo cả cảnh, trong khi nhảy cao/rơi xa vẫn khiến mốc thay đổi. Hàng rào nhìn rõ là lớp bảo vệ riêng, không giấu trong tham số smoothing.

### 8.5. Các nhánh biên không thể bỏ qua

**Đến góc bản đồ:** Top-down cắt tới mục tiêu `(99,59)` sẽ dừng tâm ở `(84,51)`, không phải ở mục tiêu. Nhân vật gần rìa có thể không ở giữa ảnh. Nếu yêu cầu nó luôn ở giữa, phải chấp nhận nhìn ra ngoài hoặc đổi lens/vùng chơi.

**Phòng quá nhỏ:** Phòng `10 × 6` không chứa được viewport `32 × 18`. Hàm đặt tâm `(5,3)`, cờ hai trục false. Phần nhìn thêm là vấn đề bố cục phải xử lý, không phải lỗi số thực.

**Đổi sang cửa sổ rộng hơn:** `2400 × 900` giữ `Vh = 18` cho `Vw = 48`. Tâm trái hợp lệ mới là `24`; tâm cũ `16` phải dịch vào ngay cả khi `dt = 0`. Một thay đổi bố cục tức thời có thể cần chuyển mờ riêng, nhưng không được tiếp tục dùng giới hạn cũ.

**Hồi sinh hoặc đổi phòng:** Cắt tâm và đặt lại `lead`, `heldY`, lịch sử vận tốc ở cùng sự kiện. Chỉ cắt tâm mà giữ đích dọc từ phòng cũ có thể tạo một cú trôi ngược ngay ở khung kế tiếp.

## 9. Tích hợp và đánh giá trong engine

### 9.1. Cập nhật cùng dòng thời gian với hình nhân vật

Nếu nhân vật vật lý cập nhật ở nhịp cố định nhưng hình ảnh nội suy giữa hai trạng thái, camera lấy vị trí vật lý thô còn sprite lấy vị trí nội suy có thể làm chúng rung tương đối. Hãy quyết định rõ camera bám trạng thái nào và dùng nhất quán với pipeline render.

Một trình tự thường dễ kiểm soát là: mô phỏng chuyển động → tạo trạng thái trình bày nội suy → cập nhật camera trình bày → vẽ cảnh. Tuy nhiên tên callback và thứ tự cụ thể tùy engine; đừng đổi tên hàm chung của bài thành một callback bất kỳ rồi coi như đã bảo đảm thứ tự.

Không làm mượt cùng một tín hiệu nhiều lần mà không biết: nội suy nhân vật, smoothing node camera và smoothing tự viết cộng dồn thành độ trễ lớn. Bắt đầu từ một nơi chịu trách nhiệm theo dõi, tắt các nơi còn lại để đối chiếu.

Trong Godot 4.5, vị trí node `Camera2D` không nhất thiết là tâm màn hình sau smoothing/limits; tài liệu có `get_screen_center_position()` để lấy tâm thực. Vì thế cần phân biệt transform điều khiển với camera cuối cùng đang dùng để hiển thị. [Godot Camera2D 4.5](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html).

### 9.2. Chỉ một hệ thống sở hữu mỗi bậc tự do

Nếu dùng component camera của engine để theo dõi và giới hạn, không đồng thời ghi đè tâm bằng lõi tự viết mỗi khung. Chọn một cách:

- Thuật toán tự viết sở hữu tâm; adapter chỉ đưa tâm sang engine.
- Engine/package sở hữu tâm; thuật toán của bạn chỉ tạo target và cấu hình.

Tương tự với lens: bộ pixel-perfect, cinematic camera và mã zoom không nên cùng tự quyết `orthographicSize`. Hãy xác định nguồn cuối cùng hoặc dùng tích hợp chính thức tương ứng đúng phiên bản.

Với giới hạn đa giác của Cinemachine Confiner 2D, kích thước vùng nhìn và aspect tham gia tính miền tâm bên trong; thay lens có quy tắc làm mới cache riêng. Đó là lời nhắc kiểm tra hợp đồng cache khi tích hợp, không phải khẳng định hàm kẹp hộp của bài đủ cho mọi đa giác. [Tài liệu Confiner 2D 3.1](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineConfiner2D.html).

### 9.3. Pixel-perfect không đồng nghĩa camera phải dùng tọa độ nguyên thế giới

Nếu một đơn vị chứa `PPU` pixel nguồn, lưới pixel thế giới có bước `1/PPU`, không nhất thiết một đơn vị. Tuy nhiên căn tâm camera vào lưới đó chỉ là một phần: tỷ lệ phóng, pivot sprite, render target, bộ lọc texture và vị trí viewport cũng ảnh hưởng ảnh cuối.

Giữ trạng thái điều khiển camera bằng số thực. Nếu dùng một bước lượng tử hóa để kết xuất, hãy phân biệt `controlCenter` và `renderCenter`; input phải tương ứng với phép chiếu render cuối. Không ghi ngược kết quả đã làm tròn vào trạng thái smoothing mỗi khung vì có thể gây camera kẹt rồi bật khi sai số tích đủ lớn.

Cũng phải kiểm tra căn pixel có làm khung lộ ngoài biên không. Căn sau phép giới hạn có thể đẩy tâm ra ngoài một phần pixel; kẹp sau căn lại có thể phá lưới. Cách giải phải thống nhất lưới, kích thước viewport và giới hạn ngay từ thiết kế, hoặc chấp nhận một ưu tiên rõ ràng. Không tuyên bố cả hai luôn đạt chỉ bằng hai lệnh `round` và `clamp`.

Tài liệu 2D Pixel Perfect trình bày quan hệ PPU, reference resolution và các lựa chọn render/snap. Chọn cấu hình theo phong cách hình ảnh, không bật mọi công tắc như một mẹo chữa rung chung. [Unity 2D Pixel Perfect 5.0](https://docs.unity3d.com/Packages/com.unity.2d.pixel-perfect@5.0/manual/index.html).

### 9.4. Overlay và dữ liệu nên quan sát

Trong bản debug, vẽ hoặc ghi lại:

- Tâm camera thực tế, tâm đích, điểm nhân vật thật và mục tiêu có lead.
- Hộp viewport thế giới, vùng chết, điểm neo và vùng an toàn.
- Giới hạn bản đồ cùng miền tâm hợp lệ sau trừ nửa viewport.
- `dt`, mode, grounded, `heldY`, lead, cờ fit và cờ can thiệp an toàn.
- Sự kiện resize, chuyển phòng, cut và thời điểm reset bộ nhớ.

Overlay nên có chú giải màu/ký hiệu, không chỉ các hình chữ nhật chồng lên nhau. Ghi trace ngắn để xem lại một cú rung thay vì chỉ đo FPS: tốc độ khung hình tốt không chứng minh camera dễ đọc.

### 9.5. Kịch bản chơi thử tối thiểu

1. Đứng yên với hoạt ảnh idle: camera không bám chi tiết nhún.
2. Đi rất chậm qua mép dead zone theo từng hướng: không bật tâm đột ngột.
3. Đảo trái–phải nhanh rồi dừng: lead trở lại có kiểm soát.
4. Top-down đi chéo và rẽ vuông góc: khoảng nhìn không tăng ngoài dự kiến.
5. Side-scroller nhảy tại chỗ, nhảy cao, rơi dài và đáp bệ chuyển động.
6. Đi sát bốn cạnh bản đồ, đổi phòng nhỏ và hồi sinh ở gần biên.
7. Resize từ rộng sang hẹp, đổi tỷ lệ UI và thử điểm nhấp sát mép viewport.
8. Tắt chuyển động phụ của camera: người chơi vẫn nhìn thấy thông tin cốt lõi.

Đánh giá bằng người chơi thật khi có thể. Cho phép giảm chuyển động phụ, tắt rung hoặc giảm lead trong phần cài đặt nếu chúng làm việc theo dõi khó hơn. Đừng dùng camera rung để che độ trễ hoặc khiến nhiệm vụ chỉ giải được khi người chơi chịu một hiệu ứng trình bày.

## 10. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| Lộ một dải ngoài bản đồ ở mép | Kẹp tâm theo biên bản đồ thay vì trừ nửa viewport | Vẽ hộp nhìn; tính lại miền tâm `[min+h, max-h]` trên cả hai trục |
| Resize xong camera đứng sai hoặc lộ cảnh | Cache kích thước vùng nhìn/giới hạn từ viewport cũ | Ghi `W,H,Vw,Vh`; cập nhật lens và biên trước bước follow |
| Nhân vật đúng giữa nhưng cảnh nhấp nhô mỗi lần nhảy | Bám trực tiếp `player.y` trong mọi trạng thái | So trace `py` với `heldY`; giữ mốc trong cú nhảy nhỏ, cho nhường khi vượt ngưỡng |
| Ở đỉnh nhảy camera tưởng đã tiếp đất | Dùng `vy == 0` thay grounded | Lấy trạng thái tiếp xúc từ bộ điều khiển, kiểm tra nhảy đứng yên |
| Cảnh giật khi đổi hướng rất nhẹ | Lookahead dùng dấu vận tốc hoặc tín hiệu hoạt ảnh nhiễu | Vẽ lead; lọc và giới hạn, đặt ngưỡng/hysteresis nếu dùng hướng rời rạc |
| 30 Hz và 144 Hz có độ trễ rất khác | Hệ số lerp theo khung cố định hoặc dùng sai đơn vị dt | Thử đích đứng yên; dùng giây và half-life rõ ràng |
| Vừa ra khỏi dead zone thì bật vào tâm | Đưa toàn sai số vào bước sửa thay vì chỉ phần vượt | Kiểm tra hàm `outside`; điểm ở biên phải tạo correction bằng không |
| Nhấp ô đất bị lệch khi camera trôi | Picking dùng tâm đích hoặc sai tỷ lệ CSS/render | Round-trip tọa độ, đối chiếu camera render và viewport thật |
| Nhân vật rơi khỏi ảnh dù vùng chết đúng | Mốc dọc giữ vô hạn, smoothing quá chậm hoặc thiếu kiểm tra an toàn | Trace điểm thật so với vùng đọc được; cho mốc nhường và xử lý guard có ưu tiên |
| Hồi sinh xong camera kéo ngược về chỗ cũ | Chỉ đổi vị trí nhân vật, không reset lịch sử camera | Kiểm tra cut/reset lead/mốc dọc trong cùng sự kiện |
| Camera rung dù công thức mượt | Sprite và camera đọc hai thời điểm vật lý khác nhau; có nhiều hệ follow | Tắt từng lớp smoothing, cho camera theo trạng thái trình bày nhất quán |
| Camera mắc giữa phòng nhỏ | Gọi clamp với `lo > hi` hoặc bỏ qua bất khả thi | Kiểm tra cờ fit; chọn nền ngoài, viewport riêng hoặc lens khác |
| Pixel art lúc nét lúc rung | Sai lưới PPU, tỷ lệ upscale không nguyên hoặc làm tròn phản hồi vào điều khiển | Tách trạng thái float/render; kiểm tra toàn pipeline pixel và viewport |
| Kết quả guard vẫn báo ngoài | Giới hạn bản đồ mâu thuẫn vùng an toàn hoặc điểm nhân vật ở ngoài vùng hợp lệ | Không tăng tốc camera mù quáng; vẽ hai miền và sửa thiết kế/ưu tiên |

Một triệu chứng có thể có nhiều nguyên nhân. Mỗi lần hãy tắt hoặc thay **một** thành phần: lead, dead zone, smoothing, bounds rồi đến cách cập nhật. Nếu chỉnh tất cả cùng lúc, rất khó biết thay đổi nào thực sự giải quyết vấn đề.

## 11. Bài thực hành

### Bài 1 — Lens và phép đổi tọa độ

Viewport `1280 × 720`, chiều cao thế giới `12`, tâm camera `(30,10)`. Điểm thế giới `(34,13)` nằm ở đâu trên viewport? Đưa kết quả ngược lại để kiểm tra. Nếu giữ chiều cao thế giới nhưng đổi viewport thành `960 × 720`, chiều rộng thế giới là bao nhiêu?

### Bài 2 — Phần vượt dead zone

Viewport thế giới `24 × 16`. Tâm `(40,20)`, neo `(0,0)`, nửa dead zone `(0,125; 0,125)`, mục tiêu `(45,18)`. Không có giới hạn tác động. Half-life `0,2 s`, bước `0,2 s`. Tính tâm đích và tâm mới. Mục tiêu chạm đúng biên dọc có làm camera dịch dọc không?

### Bài 3 — Phòng nhỏ và hai bài toán fit

Một phòng rộng `10`, cao `6`; viewport aspect `16/9`. Tính chiều cao thế giới lớn nhất để **viewport nằm trong phòng**. Tính chiều cao nhỏ nhất để **toàn bộ phòng nằm trong viewport**. Giải thích phần nào bị cắt hoặc lộ thêm trong mỗi lựa chọn nếu giữ cùng aspect.

### Bài 4 — Bộ nhớ đi cảnh ngang

Bỏ qua lead và camera core; chỉ xét `heldY` với `airSlack = 2`. Ban đầu mốc `5`. Xử lý tuần tự các trạng thái dưới đây; mỗi bước nhận mốc do bước trước trả về:

1. `py = 6.5`, chưa tiếp đất.
2. `py = 10`, chưa tiếp đất.
3. `py = 7`, đã tiếp đất.
4. Dịch chuyển tức thời đến `py = 25`, có cờ cut.

Tính mốc sau từng bước. Vì sao kiểm tra `vy == 0` không thay được `grounded` ở bước đầu hoặc đỉnh nhảy?

### Bài 5 — Mâu thuẫn giữa biên và vùng an toàn

Bản đồ `[0,100] × [0,60]`, viewport thế giới `32 × 18`. Chỉ xét trục ngang. Điểm nhân vật `px = 0`, vùng an toàn có nửa chiều rộng `0,4 × 32`. Hãy tìm khoảng tâm giữ điểm đó trong vùng an toàn, so với miền tâm không lộ ngoài bản đồ. Có giao nhau không? Đề xuất một giải pháp không thay vị trí vật lý của nhân vật.

### Bài 6 — Thiết kế thử nghiệm tích hợp

Bạn gắn mẫu vào một màn đi cảnh ngang. Ở 144 Hz nhân vật có vẻ rung theo camera, nhưng chương trình kiểm tra đích tĩnh vẫn PASS. Hãy viết một kế hoạch chẩn đoán tối thiểu gồm: dữ liệu cần log, hai giả thuyết có thể phân biệt, một thay đổi có kiểm soát và điều gì vẫn không thể kết luận nếu chỉ nhìn FPS. Không cần viết lại toàn bộ thuật toán.

<details>
<summary>Gợi ý và đáp án để tự đối chiếu</summary>

**Bài 1:** Aspect `16/9`, chiều rộng thế giới `12 × 16/9 = 21,333…`, tỷ lệ `720/12 = 60 px/đơn vị`. Điểm có độ lệch `(4,3)` từ tâm, nên tọa độ màn hình `(640 + 240, 360 - 180) = (880,180)`. Phép ngược cho `30 + (880-640)/60 = 34`, `10 - (180-360)/60 = 13`. Ở `960 × 720`, aspect `4/3`, chiều rộng thế giới `16`; không kéo méo nhân vật.

**Bài 2:** Nửa dead zone thế giới `(3,2)`. Sai số `(5,-2)`, phần vượt `(2,0)` vì trục dọc chạm đúng biên. Tâm đích `(42,20)`. Sau một half-life, tâm mới `(41,20)`. Dùng điều kiện chặt `>` và `<` trong `outside`; chạm biên không tạo correction.

**Bài 3:** Để khung trong phòng, `Vh <= min(6, 10/(16/9)) = 5,625`; tại cực đại này, khung rộng `10`, cao `5,625`, không hiển thị hết chiều cao phòng. Nếu đặt giữa, phần phòng ngoài ảnh tổng cộng `0,375` theo dọc. Để toàn phòng trong khung, `Vh >= max(6,5,625) = 6`, khi ấy khung rộng `10,666…`; nếu đặt giữa, nhìn thêm tổng cộng `0,666…` ngoài phòng theo ngang. Muốn vừa nhìn toàn phòng vừa không lộ ngoài trong cùng aspect thì phải dùng viewport/mặt nạ khác hoặc có nền phù hợp; chỉ dịch tâm không giải được.

**Bài 4:** Mốc lần lượt `5`, `8`, `7`, `25`. Bước một: `5` nằm trong `[4.5,8.5]` nên giữ. Bước hai: kẹp `5` vào `[8,12]` được `8`. Bước ba: grounded đặt mốc bằng `7`. Bước bốn: cut đặt ngay `25`, đồng thời hệ hoàn chỉnh đặt lại lead. Vận tốc bằng không có thể xuất hiện khi đứng yên hoặc ở đỉnh nhảy; chỉ riêng nó không cho biết có bề mặt đỡ.

**Bài 5:** Nửa vùng an toàn `12,8`. Điều kiện `abs(0-cx) <= 12,8` cho tâm trong `[-12,8;12,8]`. Miền tâm không lộ bản đồ là `[16,84]`. Hai khoảng không giao nhau. Có thể cho vùng camera nhìn rộng hơn vùng chơi nhờ nền trang trí, đổi lens/viewport phù hợp, hoặc bố trí lề chơi để điểm theo dõi không cần đến rìa tuyệt đối. Không khẳng định làm mượt nhanh hơn sẽ tạo ra giao của hai miền vốn rời nhau.

**Bài 6:** Log theo thời gian: trạng thái vật lý trước/sau bước, vị trí sprite đã nội suy, vị trí mục tiêu camera, tâm điều khiển, tâm render cuối, dt và callback cập nhật. Giả thuyết một: camera theo trạng thái vật lý thô nhưng sprite theo trạng thái nội suy. Giả thuyết hai: có thêm smoothing hoặc pixel snap ở engine sau thuật toán. Thay đổi có kiểm soát: chỉ cho camera theo cùng vị trí trình bày của sprite, giữ các tham số khác; hoặc tắt riêng lớp follow tích hợp để đối chiếu trace. Kiểm thử đích tĩnh chỉ loại được một số lỗi ở công thức smoothing. FPS cao không chứng minh các transform dùng cùng thời điểm, không chứng minh không có sai số pixel và cũng không chứng minh cảm giác chơi dễ chịu.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao không thể suy rằng camera top-down và side-scroller cần cùng smoothing chỉ vì chúng đều trực giao?
2. Trong bài, `dead.x = 0.1` là toàn chiều rộng hay nửa chiều rộng vùng chết? Đơn vị cuối cùng dùng trong hàm `outside` là gì?
3. Vì sao kẹp tâm vào biên bản đồ vẫn có thể nhìn thấy ngoài bản đồ?
4. Công thức half-life bảo đảm tính chất gì khi đích cố định, và không bảo đảm điều gì khi đích thay đổi?
5. `Q`, `P`, `Cgoal` và `Crender` khác nhau như thế nào?
6. Vì sao camera dùng điểm giữa thân thường ổn định hơn camera bám một sprite đang có hoạt ảnh nhún?
7. Nếu cả hai cờ fit đều false, có thể sửa chỉ bằng cách đặt tâm camera đúng hơn không?
8. Điều gì phải reset cùng với camera cut trong side-scroller?
9. Vì sao dùng guard giữ tâm nhân vật chưa đủ để nói toàn bộ sprite luôn nằm trong ảnh?
10. Một kiểm thử số học PASS còn thiếu bằng chứng nào trước khi chấp nhận camera trong màn chơi thật?

<details>
<summary>Đáp án ngắn</summary>

1. Trực giao mô tả phép chiếu; chính sách theo dõi phụ thuộc chuyển động và thông tin cần đọc. Đi cảnh ngang thường cần mốc mặt đất ổn định, top-down thường cần định hướng hai trục.
2. Là nửa chiều rộng theo tỷ phần toàn viewport, nên vùng rộng tổng cộng 20%. Nhân với `Vw` để ra nửa kích thước theo đơn vị thế giới trước khi dùng `outside`.
3. Viewport có kích thước khác không. Tâm phải cách mỗi cạnh ít nhất nửa vùng nhìn tương ứng khi khung vừa được trong bản đồ.
4. Sau một half-life, sai số còn nửa với đích không đổi trong mô hình không bị can thiệp. Nó không làm mọi hệ thay đổi đích/trạng thái/ràng buộc trùng tuyệt đối giữa các lịch lấy mẫu.
5. `P` là điểm nhân vật thật; `Q` là mục tiêu sau lead/mốc giữ; `Cgoal` là tâm đích sau bố cục và giới hạn; `Crender` là tâm/phép chiếu cuối để vẽ, có thể đã qua guard hoặc căn pixel. Input phải tương ứng ảnh đang dùng theo chính sách của game.
6. Điểm vật lý/thân ổn định không mang nhiễu chi tiết hoạt ảnh. Bám chi tiết nhún biến chuyển động trang trí thành chuyển động toàn khung.
7. Không. Kích thước khung lớn hơn phòng trên cả hai trục; phải thay lens, viewport, vùng giới hạn hoặc cách trình bày ngoài phòng.
8. Mốc dọc, lead và lịch sử dự đoán/vận tốc liên quan; chế độ hoặc phòng mới cũng phải có dữ liệu giới hạn đúng.
9. Sprite/hộp nhân vật có kích thước. Cần xét nửa kích thước vào biên hoặc kiểm tra hình bao; hiệu ứng phụ cũng có thể mở rộng hình vẽ.
10. Thứ tự cập nhật engine, ánh xạ input, hình ảnh ở các aspect/độ phân giải, các tình huống chơi biên và đánh giá khả năng đọc/cảm giác chuyển động.

</details>

## 13. Checklist nghiệm thu

- [ ] Đã ghi rõ trục thế giới, trục màn hình, đơn vị lens và đơn vị thời gian.
- [ ] Viewport và render target không bị nhầm với kích thước cửa sổ hoặc vùng thanh đen.
- [ ] Phép đổi thế giới–màn hình round-trip đúng và picking dùng camera đang hiển thị.
- [ ] Có một nơi chịu trách nhiệm cuối cùng cho tâm camera và một nơi cho lens.
- [ ] Dead zone dùng đúng nửa/toàn kích thước và chỉ sửa phần vượt biên.
- [ ] Smoothing có ý nghĩa theo thời gian, được kiểm tra ở đích tĩnh và vận tốc chơi lớn nhất.
- [ ] Giới hạn xét toàn bộ vùng nhìn và được cập nhật sau resize/zoom.
- [ ] Phòng quá nhỏ trả tín hiệu bất khả thi và có phương án trình bày rõ ràng.
- [ ] Top-down đã thử đi chéo, rẽ gấp, nhấp gần mép và trở lại vật mốc cũ.
- [ ] Side-scroller đã thử nhảy tại chỗ, rơi dài, bệ chuyển động, đổi hướng và hồi sinh.
- [ ] Cut/reset cập nhật cả tâm lẫn bộ nhớ lead, mốc dọc và dữ liệu phòng.
- [ ] Nếu dùng guard, đã kiểm tra xung đột với biên và phạm vi tâm/hình bao nhân vật.
- [ ] Nếu dùng pixel art, đã tách float điều khiển khỏi căn pixel trình bày và kiểm tra lưới cuối.
- [ ] Có overlay/trace để phân biệt lỗi số học, lỗi thời điểm cập nhật và lựa chọn thiết kế.
- [ ] Đã xem hình và chơi thử; không dùng kết quả kiểm thử thuần số làm bằng chứng về cảm giác camera.

## 14. Tài liệu tham khảo

Các liên kết dưới đây là tài liệu chính thức cho các khái niệm tích hợp được nhắc trong bài. Mẫu JavaScript là mô hình học tập tự chứa, không sao chép hay cam kết tái hiện toàn bộ thuật toán của các engine.

1. [Unity Camera.orthographicSize, nhánh 6000.0](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/camera/orthographicsize): Kiểm tra định nghĩa nửa chiều cao và mối liên hệ với aspect; dùng khi ánh xạ `Vh` sang lens Unity.
2. [Godot Camera2D, phiên bản 4.5](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html): Đối chiếu các thuộc tính drag, smoothing, limit và cách lấy tâm màn hình thực thay vì chỉ đọc transform node.
3. [Cinemachine Position Composer, nhánh 3.1](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachinePositionComposer.html): Đọc cách package phân tách composition, lookahead và vùng phản ứng. Không chuyển nguyên giá trị half-life của mẫu sang trường damping mà chưa kiểm tra định nghĩa.
4. [Cinemachine Confiner 2D, nhánh 3.1](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineConfiner2D.html): Đối chiếu kích thước cửa sổ nhìn, miền giới hạn và làm mới cache lens khi dùng bộ giới hạn đa giác.
5. [Unity 2D Pixel Perfect, nhánh 5.0](https://docs.unity3d.com/Packages/com.unity.2d.pixel-perfect@5.0/manual/index.html): Tìm hiểu PPU, reference resolution và lựa chọn pixel snapping/upscale trước khi kết hợp với bộ điều khiển camera khác.
6. [MDN Element.getBoundingClientRect()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect): Kiểm tra hệ tọa độ viewport trình duyệt và việc kích thước trả về bao gồm border/padding khi chuyển input từ CSS sang render target.
