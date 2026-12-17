# Làm mượt chuyển động, vùng chết và giới hạn khung hình

> **Trọng tâm bài học:** Tách ba quyết định của camera 2D: ngưỡng phản ứng của vùng chết, tốc độ theo thời gian của bộ lọc và miền đặt toàn bộ khung nhìn. **Nguyên tắc cốt lõi:** giới hạn hình học cứng được ưu tiên theo hợp đồng công khai; làm mượt không được dùng để che một yêu cầu vô nghiệm hoặc bị nhầm thành lời hứa nhân vật luôn nằm trong vùng chết.

## Mục tiêu học tập

1. Chuyển kích thước viewport từ pixel sang đơn vị thế giới và tính miền hợp lệ của tâm camera.
2. Giải thích vì sao `lerp` với hệ số cố định mỗi khung không tạo cùng đáp ứng ở các tần số cập nhật khác nhau.
3. Dùng thời gian giảm nửa sai số để thiết lập bộ lọc mũ và kiểm tra bằng một mục tiêu đứng yên.
4. Tính vị trí camera mong muốn từ vùng chết, không vô tình kéo nhân vật về tâm sau mọi cử động nhỏ.
5. Kết hợp vùng chết, làm mượt và giới hạn bản đồ theo một thứ tự có chính sách xử lý xung đột rõ ràng.
6. Xử lý đổi kích thước cửa sổ, phòng nhỏ hơn khung nhìn, dịch chuyển tức thời và sai khác giữa cập nhật vật lý với dựng hình.

Một nhân vật có thể điều khiển rất chính xác nhưng vẫn khiến người chơi khó chịu nếu cảnh nền giật theo từng bước chân. Ngược lại, camera chuyển động rất êm cũng chưa chắc tốt: nếu nó phản ứng chậm đến mức bậc thềm tiếp theo chỉ xuất hiện sau khi người chơi đã nhảy, độ mượt đang che mất thông tin cần thiết.

Bài này xây dựng camera cho một trò chơi khám phá 2D: nhân vật đi quanh khu vườn, bước lên bệ thấp và chuyển giữa những phòng nhỏ. Không cần engine cụ thể để chạy phần tính toán. Mục đích là hiểu ba quyết định tách biệt: **khi nào camera cần di chuyển**, **di chuyển theo thời gian như thế nào**, và **được phép đặt khung nhìn ở đâu**. Cuối bài có chương trình JavaScript tự chứa cùng các kiểm thử có thể chạy bằng Node.js.

## 1. Bối cảnh, phạm vi và kiến thức cần có

Bạn cần biết vector 2D, phép nội suy tuyến tính, `deltaTime` tính bằng giây và một vòng lặp cập nhật đơn giản. Trong phần lập trình, mọi vị trí đều là số thực. Không cần biết ma trận camera 3D, shader hay điều khiển va chạm.

Giới hạn có chủ đích: camera của ví dụ là trực giao, không xoay, viewport hình chữ nhật, giới hạn phòng cũng là hình chữ nhật. Không suy trực tiếp phép kẹp hai trục này sang camera phối cảnh, phòng lõm hay hành lang cong.

## 2. Chốt hợp đồng tọa độ trước khi chỉnh độ mượt

### 2.1. Tâm camera không phải góc trên trái

Ký hiệu:

| Ký hiệu | Ý nghĩa | Đơn vị |
|---|---|---|
| `c = (cx, cy)` | Tâm khung nhìn thực tế | Đơn vị thế giới |
| `p = (px, py)` | Điểm mà camera theo dõi | Đơn vị thế giới |
| `W, H` | Chiều rộng, chiều cao viewport đang dựng hình | Pixel |
| `s` | Mật độ hiển thị đã gồm zoom | Pixel/đơn vị thế giới |
| `Vw = W / s`, `Vh = H / s` | Kích thước phần thế giới nhìn thấy | Đơn vị thế giới |
| `hx = Vw / 2`, `hy = Vh / 2` | Nửa kích thước khung nhìn | Đơn vị thế giới |
| `dt` | Thời gian cập nhật camera | Giây |

Trong bài, trục thế giới `x` tăng sang phải, `y` tăng lên trên. Tọa độ chuẩn hóa của điểm `p` trong khung là:

\[
u = \frac12 + \frac{p_x-c_x}{V_w},\qquad
v = \frac12 + \frac{p_y-c_y}{V_h}.
\]

`u = 0` là mép trái, `u = 1` là mép phải; `v = 0` là mép dưới, `v = 1` là mép trên. Một điểm nằm trong khung khi cả hai giá trị thuộc `[0, 1]`. Nếu giao diện hoặc Canvas của bạn dùng `y` tăng xuống, tọa độ pixel theo chiều dọc là `screenY = H * (1 - v)`, không phải `H * v`.

Điểm theo dõi nên ổn định: chẳng hạn tâm một proxy gắn với gốc nhân vật, có offset cố định lên thân. Theo trực tiếp vị trí đầu bị animation làm nhấp nhô thường đưa nhiễu không cần thiết vào camera. Tách proxy camera khỏi hoạt họa không có nghĩa là bỏ qua chuyển động chơi thật; proxy vẫn phải phản ánh vị trí nhân vật mà người chơi đang nhìn thấy.

### 2.2. Ví dụ đổi đơn vị

Với viewport `1280 × 720 px`, mật độ `80 px/đơn vị`:

- Phạm vi nhìn thấy là `16 × 9` đơn vị.
- Nửa khung nhìn là `8 × 4,5` đơn vị.
- Một vùng chết rộng `30%` và cao `20%` toàn khung tương ứng `4,8 × 1,8` đơn vị.
- Nửa kích thước vùng chết là `2,4 × 0,9` đơn vị.

Đừng nhầm “30% chiều rộng” với “mỗi phía tính từ tâm bằng 30% chiều rộng”. Cách hiểu sau tạo vùng chết rộng 60%, khác hẳn thiết kế ban đầu.

Trong engine có hệ số zoom riêng, phải tìm đúng chiều tác dụng. Ví dụ, tăng hệ số phóng đại thường làm phạm vi thế giới nhìn thấy nhỏ lại, nhưng tên thuộc tính và đơn vị phụ thuộc engine. `s` trong bài luôn là số pixel trên một đơn vị sau mọi phép phóng đại, không phải tên một thuộc tính chung của engine.

## 3. Ba bài toán có thể xung đột

| Cơ chế | Câu hỏi cần trả lời | Không tự giải quyết |
|---|---|---|
| Vùng chết | Cử động hiện tại có đủ lớn để camera cần đổi bố cục không? | Cách camera tăng tốc, giảm tốc |
| Làm mượt | Từ vị trí hiện tại tiến về vị trí mong muốn bao nhanh? | Giới hạn hợp lệ của cả khung nhìn |
| Giới hạn khung | Tâm camera nào không để khung nhìn lộ ngoài phòng? | Nhân vật có luôn ở chính giữa không? |

Ba yêu cầu này không phải lúc nào cũng có nghiệm chung. Nhân vật đứng sát mép trái bản đồ thì camera không thể vừa giữ nhân vật giữa khung vừa không nhìn ra ngoài mép. Phòng rộng 10 đơn vị không thể chứa một khung nhìn rộng 16 đơn vị, bất kể công thức làm mượt tốt đến đâu.

Trong ví dụ, thứ tự ưu tiên là:

1. Dữ liệu phải hợp lệ, không đưa `NaN` vào transform.
2. Nếu khung nhìn chứa vừa trong phòng, giới hạn bản đồ là ràng buộc cứng.
3. Khi phòng quá nhỏ, đặt camera tại trung điểm trục không chứa vừa và báo trạng thái không thể thỏa mãn.
4. Vùng chết tạo vị trí mong muốn; làm mượt tiến về vị trí đó.
5. Chấp nhận điểm theo dõi có thể tạm thời nằm ngoài vùng chết. Không hứa nhân vật luôn trong khung ở mọi vận tốc hay mọi lần dịch chuyển.

Đây là một chính sách minh họa, không phải đáp án duy nhất. Một trò đi cảnh tốc độ cao có thể thêm vùng an toàn cứng cho nhân vật và cho phép camera dịch chuyển nhanh khi sắp mất dấu. Khi đó phải nói rõ điều gì bị hy sinh: độ mượt, bố cục hay giới hạn phòng.

## 4. Làm mượt theo thời gian, không theo số lần gọi

### 4.1. Ba cách di chuyển khác nhau

**Đặt ngay:** `c = desired`. Phù hợp khi khởi tạo, cắt cảnh hoặc sau dịch chuyển tức thời. Không có độ trễ do bộ lọc, nhưng mọi nhiễu đầu vào truyền thẳng sang khung hình.

**Tiến với tốc độ tối đa:** dịch không quá `speed * dt` đơn vị mỗi lần. Thời gian đến đích phụ thuộc khoảng cách ban đầu; có thể dừng khá đột ngột nếu không có luật giảm tốc. Đây không phải cùng mô hình với nội suy theo tỷ lệ sai số.

**Lọc mũ:** mỗi khoảng thời gian loại bỏ một tỷ lệ xác định của sai số còn lại. Chuyển động mềm khi tiến đến mục tiêu đứng yên, nhưng có độ trễ khi mục tiêu tiếp tục di chuyển. Đó là mô hình chính của bài.

### 4.2. Vì sao `lerp(c, desired, 0.1)` mỗi khung không đủ?

Giữ mục tiêu `d` đứng yên, sai số ban đầu `e0 = d - c0`. Sau `n` lần gọi với hệ số `a`:

\[
e_n=(1-a)^n e_0.
\]

Trong một giây, máy gọi 30 lần và máy gọi 120 lần sẽ loại bỏ lượng sai số rất khác nhau. Thay hệ số cố định bằng `speed * dt` là một xấp xỉ thường gặp, nhưng chưa phải nghiệm mũ chính xác; nếu không kẹp, hệ số còn có thể vượt 1 khi khựng khung. Kẹp hệ số lại giúp tránh một số lỗi số học, không biến nó thành cùng đáp ứng liên tục cho mọi bước thời gian.

### 4.3. Dùng thời gian giảm nửa sai số

Gọi `h` là thời gian để sai số với **mục tiêu cố định** giảm còn một nửa. Sau thời gian `dt`, tỷ lệ sai số còn lại là:

\[
r=2^{-dt/h}=e^{-\ln(2)dt/h}.
\]

Hệ số nội suy đúng cho khoảng đó:

\[
\alpha=1-r,\qquad c'=c+(d-c)\alpha.
\]

Ví dụ `h = 0,2 s`: sau `0,2 s` còn 50% sai số, sau `0,4 s` còn 25%, sau `1 s` còn `1/32`. Nếu bắt đầu tại 0 và đích là 10, sau một giây ta được `9,6875`, chưa phải 10.

Lợi ích của tham số này là có thể trao đổi bằng một phép đo: “đưa sai lệch 4 đơn vị xuống 2 đơn vị trong 0,2 giây”, thay vì “đặt smoothing bằng 7”. Nó không phải thời gian đến đích. Trong số thực lý tưởng, bộ lọc tiến gần đích tiệm cận.

Mã sẽ tính `alpha` bằng `-Math.expm1(-Math.LN2 * dt / h)`. Hàm `expm1(x)` biểu diễn `exp(x) - 1`; dạng này tránh phép trừ hai số quá gần nhau khi số mũ nhỏ. Đây là phép tính ngôn ngữ, không phải một API camera. Xem đặc tả [ECMAScript, Math.expm1](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.expm1).

Quy ước của chương trình:

- `dt < 0`, `NaN` hay vô cực: từ chối đầu vào.
- `dt = 0`: không theo mục tiêu; vẫn sửa vị trí nếu cấu hình mới khiến vị trí cũ nằm ngoài giới hạn.
- `h = 0` và `dt > 0`: theo ngay vị trí mong muốn ở trục đó.
- `snap = true`: bỏ qua độ trễ có chủ đích, kể cả khi `dt = 0`, nhưng vẫn tôn trọng chính sách giới hạn.

### 4.4. Điều công thức mũ không bảo đảm

Nếu đích đứng yên, cùng điểm xuất phát và cùng ràng buộc, chia một khoảng thời gian thành nhiều đoạn vẫn cho cùng kết quả lý tưởng, sai khác nhỏ chỉ do số thực. Đó là lý do kiểm thử ở 30, 60 và 144 lần cập nhật/giây có ích.

Nếu đích đang chuyển động, mỗi lần gọi giữ một mẫu đích trong khoảng tương ứng. Các lịch lấy mẫu khác nhau tạo các chuỗi mẫu khác nhau, nên kết quả không nhất thiết giống hệt. Hơn nữa, thuật toán vùng chết, đổi phòng, zoom và phép kẹp còn làm toàn hệ phi tuyến. Không gọi cả hệ camera là “hoàn toàn độc lập FPS” chỉ vì một dòng sử dụng hàm mũ.

Nếu mục tiêu chạy đều với vận tốc `v`, mô hình liên tục `dc/dt = k(d-c)`, với `k = ln(2)/h`, có độ trễ vị trí ở trạng thái ổn định khoảng `v/k` khi chưa chạm ràng buộc. Ví dụ `v = 6 đơn vị/s`, `h = 0,2 s` cho độ trễ khoảng `1,73 đơn vị`, chưa cộng khoảng vùng chết. Đây là ước lượng của mô hình liên tục, không phải giới hạn cứng cho chương trình lấy mẫu.

Muốn đáp ứng nhanh hơn, giảm `h`. Muốn loại cử động nhỏ, chỉnh vùng chết. Đừng tăng đồng thời cả hai rồi ngạc nhiên khi camera đứng rất lâu và tụt quá xa.

## 5. Vùng chết: chỉ di chuyển đủ để sửa bố cục

### 5.1. Công thức đối xứng một trục

Giả sử camera hiện tại ở `c`, điểm theo dõi ở `p`, nửa vùng chết là `r`. Camera không cần đổi vị trí khi `p` nằm trong `[c-r, c+r]`.

Đổi cách nhìn: các vị trí camera đặt `p` trong vùng chết là `[p-r, p+r]`. Vị trí mong muốn gần camera hiện tại nhất chính là:

\[
d=\operatorname{clamp}(c,\ p-r,\ p+r).
\]

Đây là phép **chiếu vào khoảng**, không phải `clamp(p, c-r, c+r)`. Biểu thức sau trả về một điểm gần vùng chết, nhưng không phải vị trí tâm camera cần đến.

Ví dụ `c = 20`, `p = 23`, `r = 2,4`. Camera cần đến `20,6`, không cần đến `23`. Điểm theo dõi sau khi camera đến đích nằm đúng mép phải vùng chết. Nếu người chơi bước ngược lại một chút, camera có thể đứng yên thay vì lập tức đổi hướng.

Trong 2D, áp dụng độc lập theo hai trục tạo vùng chết hình chữ nhật. Chọn vùng theo trục là quyết định trải nghiệm: trục ngang có thể phản ứng sớm để lộ đường đi, trong khi trục dọc để nhân vật nhảy thấp mà không cuộn toàn cảnh lên xuống.

### 5.2. Tỷ lệ màn hình hay đơn vị thế giới?

Ví dụ dùng tỷ lệ toàn viewport `fx`, `fy`, với `0 <= f < 1`:

\[
r_x=f_xh_x,\qquad r_y=f_yh_y.
\]

Khi đổi zoom, vùng chết thay đổi theo đơn vị thế giới nhưng giữ cùng tỷ lệ bố cục. Nếu bạn muốn một vùng cố định theo khoảng cách di chuyển trong thế giới, hãy lưu `rx`, `ry` trực tiếp thay vì chuyển từ tỷ lệ. Hai lựa chọn đều hợp lý nhưng không thể vừa giữ tỷ lệ màn hình vừa giữ số đơn vị thế giới khi zoom thay đổi.

Vùng chết của bài theo một điểm, không theo toàn thân. Nếu cần giữ cả hộp nhân vật trong vùng hình chữ nhật, phải trừ nửa kích thước hộp khỏi phần khoảng trống cho tâm theo dõi, hoặc dùng phép thử bao chứa hộp. Hộp lớn hơn vùng có nghĩa là yêu cầu không khả thi; không sửa bằng cách âm thầm đổi dấu nửa kích thước.

### 5.3. Vùng chết kết hợp làm mượt là một mục tiêu mềm

Giả sử `c = 20`, `p = 24`, `r = 2,4`. Đích camera là `21,6`. Với `dt = h`, camera chỉ tới `20,8`; điểm theo dõi cách tâm `3,2`, vẫn ở ngoài vùng chết.

Điều này không mâu thuẫn: vùng chết quyết định **không cần phản ứng khi đang ở trong** và **đích cần theo khi ở ngoài**. Làm mượt quyết định camera chưa đến đích ngay. Nếu yêu cầu nhân vật tuyệt đối không ra ngoài một vùng cứng, bạn cần thêm một ràng buộc cứng riêng, rồi chấp nhận camera có thể bị điều chỉnh ngay khi sắp vi phạm vùng đó.

Không nên làm mượt, sau đó lại ép điểm theo dõi vào chính vùng chết bằng một phép sửa đầy đủ trong mọi khung. Phép sửa sau sẽ xóa gần hết tác dụng làm mượt tại mép. Một vùng chết mềm và một vùng an toàn cứng lớn hơn có thể phối hợp, nhưng phải tách tên, kích thước và độ ưu tiên của chúng.

### 5.4. Mở rộng sang vùng bất đối xứng

Nếu muốn chừa nhiều không gian phía trước, dùng khoảng offset tương đối `[L, R]` tính từ camera, với `L <= R`. Điều kiện là `p-c` thuộc `[L, R]`; vì vậy miền vị trí camera là `[p-R, p-L]`, và đích gần nhất là `clamp(c, p-R, p-L)`.

Không đổi tức thời cả vùng sang phía đối diện chỉ vì vận tốc đổi dấu trong một khung. Có thể giữ trạng thái hướng nhìn, yêu cầu hướng mới duy trì một khoảng thời gian, hoặc chuyển điểm bố cục bằng một bộ lọc riêng. Đây là một bộ điều khiển bổ sung; chương trình tối thiểu bên dưới vẫn dùng vùng đối xứng để dễ kiểm tra.

## 6. Giới hạn tâm camera phải trừ kích thước khung

### 6.1. Phòng đủ lớn

Phòng có biên `xmin`, `xmax`, `ymin`, `ymax`. Để **cả** khung nhìn nằm trong phòng:

\[
c_x\in[x_{min}+h_x,\ x_{max}-h_x],\qquad
c_y\in[y_{min}+h_y,\ y_{max}-h_y].
\]

Nếu chỉ kẹp `cx` vào `[xmin, xmax]`, một nửa khung nhìn vẫn có thể tràn ra ngoài khi tâm chạm mép phòng. Đây là nhầm lẫn giữa giới hạn một điểm và giới hạn một cửa sổ có diện tích.

Với phòng `[0,80] × [0,30]`, khung `16 × 9`, miền tâm là `[8,72] × [4,5;25,5]`. Nhân vật đứng tại `x = 1` không được camera đặt giữa màn hình; tâm nhỏ nhất là 8. Khi camera ở đó, điểm `x = 1` vẫn trong khung, nhưng không thể nằm trong vùng chết nhỏ ở giữa.

### 6.2. Phòng nhỏ hơn khung nhìn

Nếu `xmax - xmin < 2hx`, khoảng tâm tính phía trên bị đảo. Không được đưa khoảng đảo đó vào `clamp` rồi coi kết quả là hợp lệ.

Chính sách ví dụ là đặt tâm trục đó tại `xmin + (xmax-xmin)/2`. Hai phía sẽ lộ khoảng ngoài phòng đối xứng. Chương trình trả `fitsX = false` hoặc `fitsY = false` để lớp trải nghiệm quyết định tiếp:

- Vẽ nền an toàn hoặc viền bên ngoài phòng.
- Đổi zoom để giảm phạm vi thế giới nhìn thấy.
- Letterbox/pillarbox bằng một viewport con, nếu đó là lựa chọn bố cục mong muốn.
- Dùng camera phòng riêng với thiết lập đã thiết kế trước.

Phòng `10 × 6`, khung `16 × 9` sẽ lộ tổng cộng 6 đơn vị theo ngang và 3 theo dọc. Việc đặt đúng trung điểm không làm biến mất phần thiếu. Cũng không nên chỉ ghi một cảnh báo log rồi vẫn tuyên bố “camera luôn không nhìn ra ngoài bản đồ”.

### 6.3. Hình không phải chữ nhật

Trong phòng lõm, một tâm nằm trong polygon không đủ bảo đảm cả khung nằm trong polygon. Về hình học, cần miền các tâm mà khi đặt cửa sổ tại đó, cửa sổ được chứa hoàn toàn trong phòng. Miền đó có thể tách rời hoặc biến mất tại lối hẹp.

Ngay cả phòng chữ nhật cũng cần sửa công thức khi camera xoay: với nửa khung `hx`, `hy` và góc `theta`, nửa kích thước bao theo trục thế giới là `abs(cos(theta))*hx + abs(sin(theta))*hy` theo ngang và `abs(sin(theta))*hx + abs(cos(theta))*hy` theo dọc. Dùng các giá trị này có thể giới hạn một khung trực giao xoay trong phòng chữ nhật, nhưng không biến phép kẹp thành bộ giải cho polygon tùy ý hoặc camera phối cảnh.

## 7. Thứ tự xử lý và những lần phải bỏ làm mượt

Sơ đồ dưới đây mô tả đúng thứ tự của ví dụ, không phải nội bộ của một engine:

```mermaid
flowchart TD
    A["Mẫu vị trí dùng để dựng nhân vật"] --> B["Kiểm tra dt và cấu hình"]
    B --> C["Tính nửa khung và miền tâm"]
    C --> D["Chiếu camera cũ vào miền mới"]
    D --> E{"Có yêu cầu snap?"}
    E -->|"Không"| F["Tính đích từ vùng chết"]
    E -->|"Có"| G["Chọn điểm theo dõi làm đích"]
    F --> H["Chiếu đích vào miền tâm"]
    G --> H
    H --> I["Lọc mũ hoặc đặt ngay khi snap"]
    I --> J["Chiếu kết quả để bảo vệ ràng buộc"]
    J --> K["Trả vị trí và chẩn đoán bố cục"]
```

**Sửa trạng thái cũ trước** vì viewport vừa đổi có thể làm trạng thái cũ không còn hợp lệ. Nếu cứ lọc từ một vị trí ngoài giới hạn, camera sẽ cần nhiều khung để quay lại và vẫn lộ vùng cấm trong thời gian đó.

**Chiếu đích trước khi lọc** giúp camera không liên tục đuổi theo một vị trí không thể đến. Với miền hình chữ nhật cố định và cả vị trí đầu lẫn đích đều trong miền, một tổ hợp lồi với hệ số `[0,1]` cũng ở trong miền. Phép chiếu cuối là lớp bảo vệ rõ ràng trước sai số số học và thay đổi triển khai, không phải lý do để bỏ bước tính miền.

**Snap là một sự kiện**, không phải một giá trị smoothing cực nhỏ. Dùng khi xuất hiện lần đầu, dịch chuyển nhân vật sang phòng xa hoặc cắt sang một camera khác. Bộ lọc có lưu vận tốc còn phải được xóa vận tốc cũ; bộ lọc mũ một trạng thái trong bài chỉ lưu vị trí nên không có vận tốc tồn đọng để xóa.

**Đổi phòng có thể là xung đột tức thời.** Nếu miền tâm cũ và mới không giao nhau, không có đường camera liên tục nào vừa thuộc hai miền ở đúng thời điểm đổi. Chọn điểm chuyển, fade/cut, vùng chuyển tiếp hợp lệ hoặc cho phép nhìn ra phần nền đã chuẩn bị. Không tăng smoothing để che một yêu cầu hình học vô nghiệm.

## 8. Ví dụ hoàn chỉnh: camera cho khu vườn 2D

### 8.1. Đầu vào, đầu ra và lựa chọn thiết kế

Đầu vào gồm camera hiện tại, điểm theo dõi, `dt`, cấu hình viewport/phòng/vùng chết/thời gian giảm nửa và cờ `snap` tùy chọn. Đầu ra gồm camera mới cùng chẩn đoán. Hàm không sửa đối tượng đầu vào và không tự thay đổi vị trí nhân vật.

Các lựa chọn đáng chú ý:

1. **Tham số thời gian riêng mỗi trục.** Camera có thể đáp ứng nhanh theo ngang, chậm theo dọc. Ví dụ kiểm thử dùng cùng `0,2 s` để phép tính tay dễ theo dõi.
2. **Vùng chết theo tỷ lệ toàn viewport.** Đổi tỷ lệ cửa sổ sẽ thay số đơn vị thế giới ở vùng chết; đây là ý đồ bố cục, không phải đơn vị bị trộn.
3. **Giới hạn là ràng buộc của khung nhìn, không chỉ của tâm.** Mỗi lần gọi đều tính lại từ viewport hiện tại, tránh cache cũ khi resize.
4. **Không âm thầm cắt `dt`.** Một lần gọi `dt = 0,5` được hiểu là 0,5 giây đã trôi qua. Chính sách tạm dừng/hồi phục sau hitch nằm ở lớp điều phối, phải được quyết định rõ.
5. **Báo điều không thể thỏa mãn thay vì giả vờ thành công.** `fitsX`, `fitsY` nói về khả năng chứa khung; `focusVisible` chỉ nói về điểm theo dõi sau cập nhật.

Lưu nguyên khối mã thành `camera-window.js` trên máy thực hành và chạy `node camera-window.js`. Chương trình không mở cửa sổ, không cần tài nguyên mạng, không cài package và không thực hiện render. Các kiểm thử là bằng chứng cho mô hình số học, chưa phải đánh giá cảm giác camera trong trò chơi.

```javascript
"use strict";

function finite(value, name) {
  if (!Number.isFinite(value)) {
    throw new RangeError(`${name} must be finite`);
  }
  return value;
}

function nonNegative(value, name) {
  finite(value, name);
  if (value < 0) throw new RangeError(`${name} must be >= 0`);
  return value;
}

function positive(value, name) {
  finite(value, name);
  if (value <= 0) throw new RangeError(`${name} must be > 0`);
  return value;
}

function fraction(value, name) {
  nonNegative(value, name);
  if (value >= 1) throw new RangeError(`${name} must be < 1`);
  return value;
}

function clamp(value, lo, hi) {
  if (lo > hi) throw new RangeError("reversed interval");
  return Math.max(lo, Math.min(value, hi));
}

function centerInterval(min, max, halfSize) {
  finite(min, "world min");
  finite(max, "world max");
  positive(halfSize, "half view");
  if (min > max) throw new RangeError("world min > max");
  const span = finite(max - min, "world span");
  const viewSize = finite(2 * halfSize, "view size");
  if (span >= viewSize) {
    return { lo: min + halfSize, hi: max - halfSize, fits: true };
  }
  const center = finite(min + span / 2, "small-room center");
  return { lo: center, hi: center, fits: false };
}

function geometry(config) {
  const w = positive(config.viewport.widthPx, "viewport widthPx");
  const h = positive(config.viewport.heightPx, "viewport heightPx");
  const scale = positive(config.viewport.pixelsPerUnit, "pixelsPerUnit");
  const halfX = positive(w / (2 * scale), "view halfX");
  const halfY = positive(h / (2 * scale), "view halfY");
  const fx = fraction(config.deadZone.widthFraction, "dead width");
  const fy = fraction(config.deadZone.heightFraction, "dead height");
  return {
    halfX, halfY,
    deadX: halfX * fx,
    deadY: halfY * fy,
    x: centerInterval(config.world.minX, config.world.maxX, halfX),
    y: centerInterval(config.world.minY, config.world.maxY, halfY)
  };
}

function alphaFromHalfLife(dt, halfLife) {
  nonNegative(dt, "dt");
  nonNegative(halfLife, "halfLife");
  if (dt === 0) return 0;
  if (halfLife === 0) return 1;
  return -Math.expm1(-Math.LN2 * dt / halfLife);
}

function cameraStep(state, focus, dt, config, options = {}) {
  finite(state.x, "camera x");
  finite(state.y, "camera y");
  finite(focus.x, "focus x");
  finite(focus.y, "focus y");
  nonNegative(dt, "dt");
  nonNegative(config.halfLife.x, "halfLife x");
  nonNegative(config.halfLife.y, "halfLife y");
  const snap = options.snap ?? false;
  if (typeof snap !== "boolean") throw new TypeError("snap must be boolean");
  const g = geometry(config);

  // Reproject old state: resize/zoom may have changed its legal interval.
  const startX = clamp(state.x, g.x.lo, g.x.hi);
  const startY = clamp(state.y, g.y.lo, g.y.hi);
  const rawX = snap ? focus.x
    : clamp(startX, focus.x - g.deadX, focus.x + g.deadX);
  const rawY = snap ? focus.y
    : clamp(startY, focus.y - g.deadY, focus.y + g.deadY);
  const goalX = clamp(rawX, g.x.lo, g.x.hi);
  const goalY = clamp(rawY, g.y.lo, g.y.hi);
  const ax = snap ? 1 : alphaFromHalfLife(dt, config.halfLife.x);
  const ay = snap ? 1 : alphaFromHalfLife(dt, config.halfLife.y);
  const x = clamp(startX + (goalX - startX) * ax, g.x.lo, g.x.hi);
  const y = clamp(startY + (goalY - startY) * ay, g.y.lo, g.y.hi);
  finite(x, "result x");
  finite(y, "result y");
  const dx = finite(focus.x - x, "relative focus x");
  const dy = finite(focus.y - y, "relative focus y");
  const u = finite(0.5 + dx / (2 * g.halfX), "focus u");
  const v = finite(0.5 + dy / (2 * g.halfY), "focus v");

  return {
    x, y,
    debug: {
      goal: { x: goalX, y: goalY },
      allowed: { minX: g.x.lo, maxX: g.x.hi,
                 minY: g.y.lo, maxY: g.y.hi },
      view: { halfX: g.halfX, halfY: g.halfY },
      dead: { halfX: g.deadX, halfY: g.deadY },
      fitsX: g.x.fits,
      fitsY: g.y.fits,
      stateCorrected: startX !== state.x || startY !== state.y,
      goalLimited: goalX !== rawX || goalY !== rawY,
      focusScreen: { u, v },
      focusVisible: Math.abs(dx) <= g.halfX && Math.abs(dy) <= g.halfY,
      focusOutsideDeadZone: Math.abs(dx) > g.deadX || Math.abs(dy) > g.deadY
    }
  };
}

const base = {
  viewport: { widthPx: 1280, heightPx: 720, pixelsPerUnit: 80 },
  world: { minX: 0, maxX: 80, minY: 0, maxY: 30 },
  deadZone: { widthFraction: 0.30, heightFraction: 0.20 },
  halfLife: { x: 0.20, y: 0.20 }
};

// Plain data only; avoid shared nested objects in modified test configurations.
function copyConfig() {
  return JSON.parse(JSON.stringify(base));
}

let checks = 0;
function ok(condition, message) {
  checks += 1;
  if (!condition) throw new Error(message);
}
function near(actual, expected, message, epsilon = 1e-9) {
  ok(Math.abs(actual - expected) <= epsilon,
     `${message}: actual=${actual}, expected=${expected}`);
}
function rejects(fn, message) {
  let thrown = false;
  try { fn(); } catch (error) {
    if (!(error instanceof RangeError || error instanceof TypeError)) throw error;
    thrown = true;
  }
  ok(thrown, message);
}

const g = geometry(base);
near(g.halfX, 8, "half width");
near(g.halfY, 4.5, "half height");
near(g.deadX, 2.4, "dead half width");
near(g.deadY, 0.9, "dead half height");
near(g.x.lo, 8, "min center x");
near(g.x.hi, 72, "max center x");

let result = cameraStep({ x: 20, y: 12 }, { x: 21, y: 12.5 }, 1 / 60, base);
near(result.x, 20, "stay inside dead zone x");
near(result.y, 12, "stay inside dead zone y");

result = cameraStep({ x: 20, y: 12 }, { x: 24, y: 14 }, 0.2, base);
near(result.debug.goal.x, 21.6, "minimal goal x");
near(result.debug.goal.y, 13.1, "minimal goal y");
near(result.x, 20.8, "one half-life x");
near(result.y, 12.55, "one half-life y");
ok(result.debug.focusOutsideDeadZone, "smoothing can leave focus outside dead zone");
ok(result.debug.focusVisible, "case focus still visible");

const noDead = copyConfig();
noDead.deadZone = { widthFraction: 0, heightFraction: 0 };
for (const fps of [30, 60, 144]) {
  let state = { x: 20, y: 12 };
  for (let i = 0; i < fps; i += 1) {
    state = cameraStep(state, { x: 40, y: 20 }, 1 / fps, noDead);
  }
  near(state.x, 39.375, `one second static goal x at ${fps}`);
  near(state.y, 19.75, `one second static goal y at ${fps}`);
}

result = cameraStep({ x: 70, y: 12 }, { x: 100, y: 12 }, 1, base);
near(result.x, 71.9375, "approach feasible goal, not impossible focus");
near(result.debug.goal.x, 72, "goal limited by room");
ok(result.debug.goalLimited, "report limited goal");
ok(!result.debug.focusVisible, "do not promise to contain remote focus");

result = cameraStep({ x: 20, y: 12 }, { x: 79, y: 29 }, 0, base, { snap: true });
near(result.x, 72, "snap still obeys room x");
near(result.y, 25.5, "snap still obeys room y");
ok(result.debug.focusVisible, "near-corner focus visible after snap");

const resized = copyConfig();
resized.viewport.widthPx = 1600;
result = cameraStep({ x: 72, y: 12 }, { x: 72, y: 12 }, 0, resized);
near(result.x, 70, "resize correction allowed even with dt zero");
ok(result.debug.stateCorrected, "report resize correction");

const smallRoom = copyConfig();
smallRoom.world = { minX: 0, maxX: 10, minY: 0, maxY: 6 };
result = cameraStep({ x: 2, y: 2 }, { x: 8, y: 4 }, 0.1, smallRoom);
near(result.x, 5, "small room midpoint x");
near(result.y, 3, "small room midpoint y");
ok(!result.debug.fitsX && !result.debug.fitsY, "report impossible full containment");

result = cameraStep({ x: 20, y: 12 }, { x: 30, y: 20 }, 0, base);
near(result.x, 20, "dt zero leaves valid state x");
near(result.y, 12, "dt zero leaves valid state y");
const instant = copyConfig();
instant.halfLife = { x: 0, y: 0 };
result = cameraStep({ x: 20, y: 12 }, { x: 24, y: 14 }, 0.01, instant);
near(result.x, 21.6, "zero half-life follows dead-zone goal, not focus");
near(result.y, 13.1, "zero half-life y");

const negativeRoom = copyConfig();
negativeRoom.world = { minX: -80, maxX: 0, minY: -30, maxY: 0 };
result = cameraStep({ x: -20, y: -12 }, { x: -24, y: -14 }, 0.2, negativeRoom);
near(result.x, -20.8, "negative coordinates x");
near(result.y, -12.55, "negative coordinates y");

rejects(() => cameraStep({ x: 20, y: 12 }, { x: 24, y: 14 }, -1, base), "negative dt");
rejects(() => cameraStep({ x: 20, y: 12 }, { x: NaN, y: 14 }, 0.1, base), "NaN focus");
const zeroScale = copyConfig(); zeroScale.viewport.pixelsPerUnit = 0;
rejects(() => cameraStep({ x: 20, y: 12 }, { x: 24, y: 14 }, 0.1, zeroScale), "zero scale");
const badZone = copyConfig(); badZone.deadZone.widthFraction = 1;
rejects(() => cameraStep({ x: 20, y: 12 }, { x: 24, y: 14 }, 0.1, badZone), "full-width dead zone not allowed here");
const reversed = copyConfig(); reversed.world.minX = 90;
rejects(() => cameraStep({ x: 20, y: 12 }, { x: 24, y: 14 }, 0.1, reversed), "reversed room");
const badTime = copyConfig(); badTime.halfLife.y = -0.2;
rejects(() => cameraStep({ x: 20, y: 12 }, { x: 24, y: 14 }, 0.1, badTime), "negative half-life");

const before = JSON.stringify(base);
const start = { x: 20, y: 12 };
const focus = { x: 24, y: 14 };
cameraStep(start, focus, 0.1, base);
ok(JSON.stringify(base) === before, "config not mutated");
ok(start.x === 20 && start.y === 12, "state not mutated");
ok(focus.x === 24 && focus.y === 14, "focus not mutated");

let state = { x: 20, y: 12 };
for (let i = 0; i < 400; i += 1) {
  const target = { x: 40 + 70 * Math.sin(i * 0.13),
                   y: 15 + 25 * Math.cos(i * 0.19) };
  const dt = [1 / 30, 1 / 60, 1 / 144, 0.25][i % 4];
  state = cameraStep(state, target, dt, base);
  ok(Number.isFinite(state.x) && Number.isFinite(state.y), "finite evolving state");
  ok(state.x >= 8 && state.x <= 72, "view stays inside world x");
  ok(state.y >= 4.5 && state.y <= 25.5, "view stays inside world y");
}

console.log(`PASS: ${checks} checks`);
console.log("Static-goal check after 1 second: x=39.375, y=19.75");
console.log("Case after 0.2 seconds: x=20.8, y=12.55");
```

Khi chạy đúng khối mã trên, đầu ra hoàn chỉnh là:

```text
PASS: 1247 checks
Static-goal check after 1 second: x=39.375, y=19.75
Case after 0.2 seconds: x=20.8, y=12.55
```

Kết quả nghiệm thu của ca chính không chỉ là một tọa độ: camera mới phải bằng `(20,8;12,55)`, đích đã giới hạn bằng `(21,6;13,1)`, hai cờ chứa khung trong phòng đều đúng, `focusVisible = true` và `focusOutsideDeadZone = true`. Cặp cờ cuối cố ý cùng đúng: điểm theo dõi còn được nhìn thấy nhưng camera chưa theo kịp đích vùng chết. Nếu một bản sửa khiến cờ ngoài vùng chết luôn sai bằng cách ép camera tức thời, bản sửa đã thay đổi chính sách làm mượt.

Năm lựa chọn thiết kế ở đầu ca có lý do riêng: hai thời gian theo trục giữ được ưu tiên bố cục ngang/dọc; tỷ lệ viewport giữ ý đồ vùng chết khi đổi kích thước; tính lại miền ngăn cache hình học cũ; giữ đúng `dt` giúp lớp điều phối chịu trách nhiệm thời gian; cờ không khả thi giúp trò chơi chọn nền đệm hoặc zoom thay vì tin nhầm phép kẹp đã giải được mọi phòng. Các nhánh phòng nhỏ, resize khi dừng và dữ liệu số sai bên dưới là một phần hợp đồng của sản phẩm, không phải tình huống bỏ qua khi kiểm thử.

### 8.2. Tính tay một lần cập nhật

Đầu vào ca chính là `c = (20,12)`, `p = (24,14)`, `dt = 0,2 s`, hai thời gian giảm nửa đều `0,2 s`. Khung và phòng dùng cấu hình đã nêu.

1. Camera cũ đã nằm trong miền `[8,72] × [4,5;25,5]`, không cần sửa.
2. Miền tâm để điểm theo dõi nằm trong vùng chết là `[21,6;26,4] × [13,1;14,9]`.
3. Chiếu camera cũ vào miền này cho đích `(21,6;13,1)`.
4. Đích đã hợp lệ theo phòng, không cần kẹp thêm.
5. `alpha = 0,5`, vì vậy camera mới là `(20,8;12,55)`.
6. Điểm theo dõi lệch `(3,2;1,45)`, nằm trong khung nhưng ngoài vùng chết.

Ở trục ngang, `u = 0,5 + 3,2/16 = 0,7`. Mép phải vùng chết là `u = 0,65`. Chính khoảng chênh này cho thấy bộ lọc chưa đưa camera đến đích; không phải công thức chuyển tọa độ bị sai.

### 8.3. Đọc các nhánh bất thường

| Tình huống | Chương trình làm gì? | Điều lớp trò chơi còn phải quyết định |
|---|---|---|
| Điểm theo dõi trong vùng chết | Giữ nguyên camera hợp lệ | Có muốn thêm trôi bố cục hay không; ví dụ không thêm |
| Điểm theo dõi quá xa ngoài phòng | Theo đích đã kẹp, có thể báo không nhìn thấy điểm | Dữ liệu sai, dịch chuyển cần snap hay một đối tượng không cần theo? |
| Viewport rộng lên làm camera cũ ra ngoài miền | Chiếu trạng thái ngay, cả khi `dt = 0` | Chấp nhận dịch khung hay chuyển viewport/zoom bằng hiệu ứng khác |
| Phòng quá nhỏ | Đặt trung điểm trục thiếu, báo `fits = false` | Nền đệm, thay zoom hoặc thiết kế camera phòng |
| `snap = true` | Đặt đến điểm theo dõi sau giới hạn | Có cần fade/cut; khởi tạo cảnh ở thời điểm nào |
| Dữ liệu số sai | Ném lỗi trước khi trả camera dùng để render | Giữ trạng thái tốt gần nhất, ghi chẩn đoán, sửa nguồn dữ liệu |

Chương trình không dùng vị trí ngoài khung của `focus` để tự dịch chuyển nhân vật. Camera là hệ quan sát; tự sửa luật di chuyển để che lỗi theo dõi sẽ tạo một lỗi gameplay khác.

### 8.4. Phạm vi của kiểm thử

Bộ kiểm thử xác nhận công thức vùng chết, giảm nửa sai số, giữ miền hình chữ nhật khi phòng đủ lớn, xử lý phòng nhỏ, `dt = 0`, snap, tọa độ âm và một số đầu vào không hợp lệ. Chuỗi 400 mẫu cố ý đưa điểm theo dõi ra ngoài phòng để kiểm tra camera không rời miền hợp lệ; nó không xác nhận điểm theo dõi luôn hiện trên màn hình.

Thử nghiệm nhiều FPS trong mã giữ đích đứng yên và bỏ vùng chết. Không dùng kết quả này để tuyên bố mọi chuyển động có cùng kết quả ở mọi lịch lấy mẫu. Bộ kiểm thử cũng chưa đo jitter bằng hình ảnh, chưa render sơ đồ Mermaid, chưa kiểm tra API engine, chưa đánh giá khả năng quan sát hay sự dễ chịu của người chơi.

## 9. Tích hợp với vòng lặp trò chơi mà không lọc hai lần

### 9.1. Camera nên theo vị trí nào?

Giả sử vật lý cập nhật 50 lần/giây nhưng màn hình dựng 120 khung/giây. Nếu camera chỉ đọc vị trí vật lý mới nhất trong khi nhân vật được dựng ở vị trí nội suy, hai đối tượng đang dùng hai dòng thời gian khác nhau. Kết quả có thể là nền và nhân vật rung tương đối với nhau dù mọi công thức camera đều liên tục theo mẫu nhận được.

Một hợp đồng hữu ích là:

1. Mô phỏng tạo trạng thái vật lý ở các bước cố định.
2. Lớp dựng hình tạo vị trí nhân vật dùng cho khung hiện tại, có hoặc không nội suy theo chính sách của engine.
3. Proxy camera lấy mẫu vị trí tương thích với vị trí đang được dựng đó.
4. Camera cập nhật một lần cho khung ở thời điểm đã thống nhất, rồi transform cuối được gửi cho render.

Đừng lấy `deltaTime` của bước render nhưng áp thêm một lần di chuyển camera ở bước vật lý trong cùng khung. Cũng đừng vừa chạy bộ lọc tự viết vừa bật một bộ smoothing tương đương trong component camera mà không đo độ trễ tổng hợp.

Tài liệu [Unity Rigidbody2D.interpolation](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/rigidbody2d/interpolation) mô tả nội suy như một lựa chọn giúp làm mượt chuyển động hiển thị giữa các cập nhật vật lý. Đây là một lớp khác với bộ điều khiển bố cục của bài; nội suy hiển thị không thay cho vùng chết hay giới hạn khung.

### 9.2. Đừng kẹp `dt` mà quên phần thời gian bị bỏ

Công thức mũ với đích cố định chấp nhận một `dt` lớn. Nhưng một bước lớn chỉ biết mẫu đích được truyền vào, không biết nhân vật đã đi qua đâu trong lúc ứng dụng bị khựng.

Sau một khoảng mất focus cửa sổ, có ít nhất ba chính sách:

- Coi camera được tạm dừng cùng gameplay, không nhận toàn bộ thời gian thực ngoài cửa sổ.
- Coi thời gian đã trôi qua và cập nhật với mẫu hiện tại, có thể dịch khung mạnh.
- Xử lý như tái kích hoạt camera: đặt ngay đến bố cục hợp lệ rồi tiếp tục theo bình thường.

Nếu chỉ dùng `min(dt, 0.05)` mỗi lần mà không có định nghĩa thời gian rõ ràng, camera có thể luôn tụt lại sau một hitch. Nếu chia thành bước con, phải nói bạn giữ nguyên mẫu đích hay có dữ liệu quỹ đạo để nội suy. Chia một mẫu cuối thành nhiều lần không tái tạo lịch sử đã mất.

### 9.3. Làm tròn pixel ở đâu?

Trong đồ họa pixel, bạn có thể cần lượng tử hóa vị trí render. Giữ trạng thái camera liên tục bằng số thực, tính một bản sao đã làm tròn cho render; không ghi ngược vị trí đã làm tròn vào bộ lọc mỗi khung. Nếu ghi ngược, một bước dịch nhỏ hơn nửa pixel có thể bị mất mãi và camera dính ở một vị trí.

Một phép làm tròn đơn giản theo `round(c * s) / s` chưa chắc tương thích với tâm pixel, độ phân giải nội bộ, parallax, zoom không nguyên hay biên phòng. Nó cũng có thể đẩy vị trí ra ngoài miền một chút nếu mép miền không nằm trên lưới lượng tử. Khi cần cả giới hạn cứng và pixel-perfect, phải định nghĩa lưới hợp lệ, căn viewport và kiểm tra các vị trí ở sát mép, không chỉ bật làm tròn chung chung.

## 10. Chuyển mô hình sang component engine

Phần này là bản đồ khái niệm, không phải lời khẳng định các engine dùng đúng cùng phương trình JavaScript.

### 10.1. Unity và Cinemachine

[Cinemachine 3.1 Position Composer](https://docs.unity.cn/Packages/com.unity.cinemachine@3.1/manual/CinemachinePositionComposer.html) có điều khiển bố cục, vùng chết và damping theo trục. Tài liệu cũng cảnh báo lookahead có thể khuếch đại nhiễu chuyển động. Khi đối chiếu, phân biệt vùng giới hạn vị trí mục tiêu **trong màn hình** với giới hạn **khung nhìn trong thế giới**; chúng không cùng một loại ràng buộc. Không sao chép trực tiếp thời gian giảm nửa của bài thành tham số damping chỉ vì cùng mang ý nghĩa “mượt”.

[Cinemachine 3.1 Confiner 2D](https://docs.unity.cn/Packages/com.unity.cinemachine@3.1/manual/CinemachineConfiner2D.html) xét kích thước cửa sổ nhìn và tỷ lệ khung khi giới hạn trong polygon. Tài liệu bản 3.1 nêu việc vô hiệu hóa cache khi thay đổi một số dữ liệu hình dạng hoặc lens, và có cách xử lý cửa sổ quá lớn. Nếu dùng component đó, đọc hợp đồng cache và cấu hình oversize của đúng bản package, thay vì cho rằng đổi zoom tự động giữ mọi kết quả cũ hợp lệ.

[Unity Mathf.SmoothDamp](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/mathf/smoothdamp) sử dụng trạng thái vận tốc và một thuật toán kiểu lò xo–giảm chấn. `smoothTime` là tham số của API này, không phải `h` trong bài. Nếu chọn nó thay bộ lọc mũ, hãy quản lý vận tốc khi snap/đổi mục tiêu và kiểm tra hành vi `deltaTime = 0` theo tài liệu phiên bản sử dụng.

### 10.2. Godot Camera2D

Trong [Godot 4.5 Camera2D](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html), drag margins, smoothing và giới hạn là các tính năng riêng. Vị trí node không nhất thiết là tâm màn hình thực tế sau smoothing/limits; API có `get_screen_center_position()` để quan sát tâm hiển thị. Tài liệu còn ghi offset có thể đẩy khung vượt giới hạn, và `reset_smoothing()` đặt ngay đến đích của smoothing khi tính năng đó đang bật. Vì vậy, khi chẩn đoán hãy đo transform cuối, không chỉ nhìn giá trị node rồi kết luận camera nằm đúng biên.

Với bất kỳ engine nào, một thành phần duy nhất nên là chủ sở hữu vị trí camera cuối. Nếu nhiều script, hệ camera tự động và animation cùng ghi transform, hãy xác định thứ tự ghi trước khi chỉnh thêm thông số lọc.

## 11. Chỉnh tham số bằng tình huống quan sát được

Đầu tiên giữ nguyên độ phân giải nội bộ, zoom và đường đi. Chọn một bộ tham số xuất phát để so sánh, không gọi nó là “chuẩn cho mọi trò chơi”. Chẳng hạn vùng chết rộng 30%, cao 20%, giảm nửa sai số ngang 0,12 giây, dọc 0,20 giây có thể là một điểm thử; kiểm tra thực tế mới quyết định nó có hợp hay không.

### 11.1. Chạy một bộ tình huống có chủ đích

| Tình huống | Quan sát cần ghi | Điều cần phân biệt |
|---|---|---|
| Đứng yên với hoạt họa thở | Camera có dịch theo chu kỳ không? | Nhiễu proxy hay vùng chết quá nhỏ |
| Đi chậm rồi dừng | Thời điểm camera bắt đầu theo và thời gian dư dịch | Vùng chết gây ngưỡng, damping gây trễ |
| Đổi hướng liên tục trong đoạn ngắn | Nền có lắc qua lại không? | Theo quá sát hay lookahead đổi dấu liên tục |
| Nhảy thấp tại chỗ | Mặt đất có trượt lên xuống không? | Thiết kế vùng chết dọc, không chỉ smoothing |
| Đi đều qua đoạn dài | Nhân vật còn bao nhiêu không gian phía trước? | Độ trễ trạng thái chạy đều |
| Đi tới từng góc phòng | Có lộ nền ngoài và có rung khi kẹp không? | Miền tâm và thứ tự xử lý |
| Đổi tỷ lệ cửa sổ, phóng to/thu nhỏ | Miền tâm và vùng chết có cập nhật đúng không? | Lỗi cache hay ý đồ bố cục thay đổi |
| Chuyển phòng/dịch chuyển | Camera có quét qua vùng không liên quan không? | Thiếu snap hoặc thiếu chính sách chuyển cảnh |

Ghi lại tọa độ camera thực, điểm theo dõi, đích trước/sau giới hạn, `dt`, kích thước khung, các cờ chẩn đoán. Vẽ overlay vùng chết và miền giới hạn khi thực hành trực quan. Thay **một nhóm tham số** mỗi lượt để còn biết nguyên nhân cải thiện hay xấu đi.

### 11.2. Đo độ trễ bằng thông tin người chơi nhận được

Đo camera dịch bao nhiêu đơn vị chưa đủ. Với trò khám phá khu vườn, cần biết lối rẽ và bệ tiếp theo được nhìn thấy trước bao lâu khi nhân vật đi đều. Cùng một độ trễ 1,5 đơn vị có thể chấp nhận ở tốc độ đi chậm nhưng làm giảm thời gian nhìn trước đáng kể ở tốc độ cao.

Kiểm tra ít nhất một lần ở cửa sổ hẹp. Khung rộng đẹp không chứng minh chế độ tỷ lệ hẹp vẫn cho đủ không gian phía trước. Nếu dùng cùng tỷ lệ vùng chết nhưng giữ chiều cao thế giới cố định, chiều rộng thế giới thay đổi theo aspect ratio và làm ngân sách nhìn trước thay đổi.

Người chơi phải có thể tắt rung camera nếu trò chơi có thêm rung; bài này không thêm rung. Không lấy việc làm mượt hơn làm bằng chứng rằng camera an toàn hoặc dễ chịu cho tất cả mọi người. Đánh giá bằng quan sát thực tế, cho phép giảm chuyển động không cần thiết và giữ lựa chọn hỗ trợ phù hợp với trò chơi.

## 12. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có thể kiểm tra | Cách sửa hoặc thí nghiệm phân biệt |
|---|---|---|
| Máy FPS cao bám rất sát, máy thấp tụt xa | `lerp` dùng hệ số cố định mỗi lần gọi | Dùng ca đích đứng yên, cùng một giây; đổi sang hệ số theo thời gian phù hợp |
| Nhân vật đi trong vùng chết mà camera vẫn kéo về giữa | Mỗi khung vẫn đặt đích bằng vị trí nhân vật | Giữ camera làm đích khi điểm theo dõi còn trong vùng; dùng phép chiếu khoảng |
| Lộ ngoài bản đồ dù tâm nằm trong phòng | Kẹp tâm vào biên phòng gốc | Thu miền tâm lại bằng nửa kích thước khung thực tế |
| Camera giật sau resize rồi từ từ quay lại | Không chiếu trạng thái cũ vào miền mới | Tính lại miền, sửa vi phạm cứng trước khi lọc |
| Camera bỗng bám sai mép trong phòng nhỏ | Đưa khoảng giới hạn đảo vào `clamp` | Phát hiện phòng không chứa vừa, áp chính sách trung điểm/zoom/nền đệm |
| Có smoothing nhưng nhân vật vẫn rung so với nền | Camera và nhân vật dùng mẫu ở hai thời điểm khác nhau | Tắt lọc để xem mẫu đầu vào; đồng bộ nguồn vị trí dựng hình và lịch cập nhật |
| Camera phản ứng chậm bất thường | Lọc tự viết chồng với smoothing của engine hoặc proxy cũng bị lọc | Tắt từng lớp, đo đáp ứng với bước vị trí biết trước |
| Sau teleport camera bay qua toàn bản đồ | Dùng bộ theo bình thường thay sự kiện snap/cut | Đặt camera hợp lệ ngay và xóa trạng thái vận tốc nếu bộ lọc có vận tốc |
| Camera “dính” rồi nhảy một pixel | Làm tròn và ghi ngược vào trạng thái liên tục | Tách trạng thái bộ lọc khỏi transform lượng tử hóa cho render |
| Điểm theo dõi biến mất dù `fitsX` và `fitsY` đều đúng | Hiểu cờ chứa khung trong phòng thành cờ nhìn thấy nhân vật | Đọc `focusVisible`, kiểm tra tốc độ/độ trễ hoặc thêm vùng an toàn với ưu tiên rõ |

Một triệu chứng có thể có nhiều nguyên nhân. Chọn một ca tái hiện ngắn và thay một yếu tố; không sửa đồng thời proxy, damping, vùng chết và update callback rồi gọi kết quả là chẩn đoán.

## 13. Bài thực hành

Các bài độc lập. Không cộng các thay đổi cấu hình của bài trước sang bài sau. Viết giả định trước khi tính và giữ đơn vị trong từng bước.

### Bài 1 — Tính miền tâm khi đổi zoom

Viewport `1920 × 1080 px`, mật độ `120 px/đơn vị`, phòng `[-10,90] × [0,40]`, camera không xoay. Tính kích thước khung và miền tâm. Sau đó giữ viewport, đổi mật độ thành `80 px/đơn vị`; tính lại và giải thích vì sao miền tâm nhỏ đi dù khung nhìn thấy nhiều thế giới hơn.

### Bài 2 — Vùng chết không phải đích ở chính giữa

Chỉ xét trục ngang, phòng đủ lớn để không phải kẹp. Camera `c = 10`, điểm theo dõi `p = 14`, nửa vùng chết `r = 2`, thời gian giảm nửa `h = 0,25 s`, bước `dt = 0,25 s`. Tính đích vùng chết và camera mới. Điểm theo dõi có ở trong vùng chết ngay sau bước này không?

### Bài 3 — Tách số lần gọi khỏi thời gian

Đích đứng yên ở `10`, camera xuất phát `0`, không vùng chết, không giới hạn. Một cách triển khai dùng `lerp` với hệ số `0,1` mỗi khung. Tính vị trí sau đúng một giây ở 30 và 120 lần cập nhật/giây. So với bộ lọc mũ có `h = 0,2 s` sau cùng một giây. Ghi rõ vì sao so sánh này chưa chứng minh quỹ đạo mục tiêu di động giống hệt giữa các FPS.

### Bài 4 — Nhận diện yêu cầu hình học vô nghiệm

Phòng `[0,10] × [0,6]`, viewport `1280 × 720 px`, mật độ `80 px/đơn vị`. Nếu giữ chính sách trung điểm, camera ở đâu và mỗi mép lộ bao nhiêu đơn vị ngoài phòng? Nếu chỉ được tăng mật độ đồng nhất, mật độ nhỏ nhất để cả khung chứa vừa là bao nhiêu? Ở mức đó, miền tâm dọc là gì?

### Bài 5 — Resize trong lúc tạm dừng

Phòng `[0,80] × [0,30]`, viewport cũ `1280 × 720 px`, mật độ `80 px/đơn vị`, camera ở `(72,12)`. Cửa sổ đổi thành `1600 × 720 px`, cùng mật độ, `dt = 0`, không snap. Theo hợp đồng chương trình, camera mới là gì? Vì sao kết quả có thể đổi dù thời gian không chạy?

### Bài 6 — Giữ cả thân thay vì một điểm

Khung rộng `16`, cao `9` đơn vị; nhân vật có hộp không xoay với nửa rộng `0,6`, nửa cao `1`. Bỏ giới hạn phòng. Muốn toàn bộ hộp nằm trong **khung nhìn**, tâm nhân vật được lệch tối đa khỏi tâm camera bao nhiêu theo mỗi trục? Viết điều kiện kiểm tra để thay `focusVisible` bằng một cờ bao chứa hộp, rồi nêu ít nhất một lý do cờ đó vẫn không bảo đảm nhân vật không bị UI che.

<details>
<summary>Gợi ý đối chiếu sau khi tự làm</summary>

1. Với mật độ 120, khung `16 × 9`, nửa khung `(8;4,5)`, miền tâm `[-2,82] × [4,5;35,5]`. Với mật độ 80, khung `24 × 13,5`, nửa khung `(12;6,75)`, miền tâm `[2,78] × [6,75;33,25]`. Cửa sổ lớn hơn theo đơn vị thế giới cần cách mép phòng xa hơn, nên miền đặt **tâm** nhỏ lại.
2. Miền tâm của vùng chết là `[12,16]`, đích gần nhất là 12. Một thời gian giảm nửa cho camera mới 11. Điểm theo dõi còn lệch 3, lớn hơn `r = 2`; điều đó phù hợp chính sách theo mềm.
3. Hệ số cố định: `c = 10 * (1 - 0,9^n)`, xấp xỉ `9,57609` ở 30 lần và `9,9999677` ở 120 lần. Lọc mũ: `10 * (1 - 2^-5) = 9,6875`. Điều kiện so sánh là đích cố định, không phải cùng một mục tiêu di động được lấy mẫu khác nhau.
4. Khung `16 × 9` không chứa vừa. Trung điểm `(5,3)`, lộ 3 đơn vị ở mỗi mép ngang và 1,5 ở mỗi mép dọc. Cần `s >= max(1280/10, 720/6) = 128 px/đơn vị`. Khi `s = 128`, chiều cao khung `5,625`, miền tâm dọc `[2,8125;3,1875]`; trục ngang chỉ còn tâm 5.
5. Khung mới rộng 20, nửa rộng 10, miền tâm ngang `[10,70]`. Camera thành `(70,12)` do sửa ràng buộc cứng. `dt = 0` chỉ ngăn theo mục tiêu theo thời gian, không ngăn sửa trạng thái không còn hợp lệ vì cấu hình đã đổi.
6. Nửa khung `(8;4,5)` trừ nửa hộp cho độ lệch tâm tối đa `(7,4;3,5)`. Điều kiện là `abs(px-cx) + 0,6 <= 8` và `abs(py-cy) + 1 <= 4,5`. UI có thể chiếm vùng trong viewport; hình nằm trong khung hình học chưa chắc nằm trong vùng không bị UI che. Nếu hộp xoay hoặc animation thay kích thước thì cần cập nhật mô hình hộp tương ứng.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vùng chết và làm mượt trả lời hai câu hỏi khác nhau nào? Vì sao chỉ tăng vùng chết không khử được mọi nguồn rung?
2. Vì sao miền tâm phải trừ nửa kích thước khung, và khi nào miền tính được không còn khả thi?
3. Trong hợp đồng của ví dụ, `dt = 0` có buộc camera giữ nguyên tuyệt đối không? Phân biệt sửa ràng buộc với `snap`.
4. Thử đích đứng yên ở nhiều FPS chứng minh được điều gì và chưa chứng minh được điều gì khi mục tiêu chuyển động?
5. Vì sao cần tách vị trí bộ lọc liên tục khỏi bản sao làm tròn cho render trong đồ họa pixel?
6. Vì sao phải đo tâm khung nhìn thực và thống nhất dòng thời gian giữa nhân vật với camera, thay vì chỉ kiểm tra vị trí node?
7. Hai cờ `fitsX`, `fitsY` đều đúng có suy ra nhân vật đang nhìn thấy, không bị UI che và có đủ khoảng nhìn trước không?

<details>
<summary>Đáp án gợi ý cho 7 câu tự kiểm tra</summary>

1. **Vùng chết quyết định khi nào đổi đích bố cục; làm mượt quyết định tiến đến đích bao nhanh.** Vùng chết chỉ bỏ các cử động nhỏ quanh camera hiện tại, không sửa việc camera và nhân vật dùng hai thời điểm khác nhau, nhiều script cùng ghi transform hay vị trí proxy bị lấy mẫu sai. Cần chẩn đoán nguồn rung trước khi tăng ngưỡng.
2. **Tâm là một điểm còn viewport có diện tích.** Muốn cả cửa sổ nằm trong phòng, tâm phải cách mỗi mép ít nhất nửa chiều khung tương ứng. Nếu chiều phòng nhỏ hơn chiều khung thì khoảng tâm bị đảo; phải báo không chứa vừa và chọn trung điểm/nền đệm/zoom, không coi kết quả `clamp` với khoảng đảo là đáp án đúng.
3. **Không.** `dt = 0` ngăn bước theo đích của bộ lọc, nhưng resize có thể khiến vị trí cũ vi phạm miền mới nên camera vẫn bị chiếu về miền hợp lệ. `snap` là sự kiện riêng chọn điểm theo dõi làm đích rồi đặt ngay sau giới hạn, kể cả khi thời gian không chạy; nó không cho phép bỏ giới hạn phòng.
4. **Nó kiểm tra phép giảm sai số mũ với cùng đích cố định, cùng thời gian và ràng buộc tương thích.** Mục tiêu di động được lấy mẫu khác nhau sẽ cho chuỗi đích khác nhau; vùng chết, zoom và đổi phòng còn làm hệ phi tuyến. Vì thế không suy ra mọi quỹ đạo hoặc cảm giác đều giống hệt ở mọi FPS.
5. **Làm tròn là mất thông tin dưới pixel.** Nếu ghi ngược vào trạng thái, nhiều bước nhỏ bị xóa khiến camera dính rồi nhảy. Giữ bộ lọc bằng số thực, chỉ lượng tử hóa bản sao cuối; vẫn kiểm tra lưới lượng tử và biên phòng vì làm tròn có thể đẩy khung ra khỏi miền một chút.
6. **Node có thể chưa bao gồm smoothing, giới hạn, offset và các lớp camera khác.** Camera theo mẫu vật lý cũ trong khi nhân vật được render bằng nội suy mới sẽ tạo rung tương đối. Hãy đo transform cuối, thống nhất nguồn vị trí hiển thị và chỉ một chủ sở hữu ghi vị trí cuối mỗi khung.
7. **Không.** Hai cờ chỉ xác nhận phòng đủ kích thước chứa viewport. `focusVisible` là phép kiểm tra riêng của một điểm sau cập nhật, chưa tính toàn thân; UI và khoảng nhìn trước lại là điều kiện trải nghiệm khác. Cần đo từng điều kiện, không tái sử dụng một cờ cho nhiều ý nghĩa.

</details>

## 15. Checklist nghiệm thu

- [ ] Đã xác định tâm khung nhìn thực sau mọi thành phần camera, không chỉ node trung gian.
- [ ] Pixel, đơn vị thế giới, tỷ lệ toàn viewport và giây được ghi rõ trong cấu hình và log.
- [ ] Ca đích đứng yên giảm một nửa sai số sau đúng một thời gian giảm nửa khi không chạm ràng buộc.
- [ ] Điểm theo dõi còn trong vùng chết thì camera hợp lệ giữ yên, không âm thầm kéo về tâm.
- [ ] Đã kiểm tra và ghi nhận việc mục tiêu có thể ngoài vùng chết sau một bước làm mượt; không gọi vùng theo mềm là ràng buộc cứng.
- [ ] Miền tâm và kích thước vùng chết được tính lại sau resize/zoom; trạng thái ngoài miền mới được sửa ngay cả khi `dt = 0`.
- [ ] Phòng nhỏ hơn khung trả cờ không chứa vừa và kích hoạt chính sách trung điểm/nền đệm/zoom đã chọn.
- [ ] Kiểm tra nhìn thấy phân biệt điểm, cả thân, vùng UI và khoảng nhìn trước trên cả cửa sổ rộng lẫn hẹp.
- [ ] Nhân vật và camera lấy mẫu tương thích về thời điểm hiển thị; đã loại việc cập nhật camera hai lần hoặc lọc chồng ngoài ý muốn.
- [ ] Dịch chuyển tức thời, tái kích hoạt ứng dụng và đổi phòng có chính sách snap/cut/thời gian rõ ràng.
- [ ] `NaN`, vô cực, viewport bằng 0 và cấu hình khoảng đảo bị từ chối trước khi transform được gửi cho render.
- [ ] Đã ghi kết quả kiểm thử số học riêng với quan sát hình ảnh/cảm giác; không tuyên bố chạy engine hoặc đánh giá người chơi chỉ từ Node.js.

Một camera tốt không phải camera không bao giờ di chuyển đột ngột. Nó là camera có những lần đứng yên, theo chậm, theo nhanh và cắt cảnh phục vụ thông tin mà người chơi cần, với các giới hạn được thực thi đúng như hợp đồng.

## 16. Tài liệu tham khảo

Các liên kết dưới đây dùng cho các API/khái niệm được đối chiếu trong bài. Khóa phiên bản engine/package của dự án trước khi sao chép cấu hình; mã JavaScript ở mục 8 là mô hình độc lập, không phải bản sao triển khai của các component này.

- [ECMAScript — Math.expm1](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.expm1): định nghĩa phép tính được dùng trong hệ số lọc.
- [Unity Cinemachine 3.1 — Position Composer](https://docs.unity.cn/Packages/com.unity.cinemachine@3.1/manual/CinemachinePositionComposer.html): đối chiếu damping, vùng chết và bố cục mục tiêu trên màn hình.
- [Unity Cinemachine 3.1 — Confiner 2D](https://docs.unity.cn/Packages/com.unity.cinemachine@3.1/manual/CinemachineConfiner2D.html): giới hạn cửa sổ nhìn trong hình, trường hợp cửa sổ quá lớn và hợp đồng cache.
- [Unity 6000.0 — Mathf.SmoothDamp](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/mathf/smoothdamp): bộ lọc có trạng thái vận tốc, khác mô hình giảm nửa sai số một trạng thái của bài.
- [Unity 6000.0 — Rigidbody2D.interpolation](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/rigidbody2d/interpolation): phân biệt nội suy hiển thị vật lý với điều khiển camera.
- [Godot 4.5 — Camera2D](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html): drag margins, limits, smoothing và cách truy vấn tâm màn hình thực tế.
