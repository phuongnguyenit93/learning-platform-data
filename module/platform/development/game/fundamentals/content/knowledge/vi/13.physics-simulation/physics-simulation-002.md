# Vận tốc góc, mô men và chuyển động quay

> **Trọng tâm:** nối lực lệch tâm với mô men, gia tốc góc, vận tốc góc và góc quay trong một bàn xoay đồ chơi ảo. **Nguyên tắc cốt lõi:** giữ đúng trục, hệ tọa độ và đơn vị; tích phân mô men theo bước vật lý cố định, còn xung mô men chỉ được tiêu thụ một lần.

## Mục tiêu học tập

- Phân biệt góc, vận tốc góc, gia tốc góc, mô men lực, mô men quán tính và mô men động lượng bằng đơn vị và vai trò trong cập nhật trạng thái.
- Tính đúng dấu mô men từ lực và điểm đặt lực trong mặt phẳng.
- Chọn áp mô men liên tục, áp xung mô men một lần hay điều khiển chuyển động theo kịch bản cho một tương tác cụ thể.
- Viết bước cập nhật quay có đơn vị và thứ tự tích phân rõ ràng.
- Tách mô phỏng theo bước thời gian cố định khỏi số lần dựng hình và đối chiếu cùng lịch sự kiện.
- Dùng ca kiểm tra có đáp án để phát hiện nhầm độ/radian, nhầm trục quay và nhân thời gian hai lần.

## 1. Bối cảnh và giới hạn mô hình

Một bàn xoay đồ chơi trong trò chơi có thể trông đúng khi chạy ở 60 FPS nhưng tăng tốc gấp đôi ở 120 FPS. Một chiếc đĩa và một chiếc vòng có cùng khối lượng cũng không nhất thiết quay nhanh lên như nhau khi nhận cùng mô men. Cả hai tình huống đều cho thấy: xoay một hình ảnh không đồng nghĩa với mô phỏng chuyển động quay.

Bài học thuộc phần **Mô phỏng vật lý** của nền tảng phát triển trò chơi cơ bản. Ta xây dựng mô hình quay một trục cho bàn xoay đồ chơi ảo, nối các đại lượng vật lý với vòng lặp cập nhật, rồi kiểm tra bằng số. Mục tiêu là làm ra nguyên mẫu có hành vi giải thích được, dễ điều khiển và không phụ thuộc trực tiếp vào tốc độ vẽ hình. Đây là mô phỏng phần mềm đơn giản, không phải hướng dẫn chế tạo hay điều khiển thiết bị ngoài đời.

Cần biết trước: vector hai chiều, tích có hướng ở mức cơ bản, lực và vận tốc tịnh tiến, hàm số và vòng lặp. Không cần engine cụ thể để chạy ví dụ.

**Giới hạn chính:** vật rắn quay quanh trục cố định đi qua tâm khối lượng; trục vuông góc mặt phẳng mô phỏng. Tâm được giữ tại chỗ bởi một ràng buộc lý tưởng, không có va chạm, không có ma sát tiếp xúc và mô men quán tính không đổi. Lực lệch tâm trong bài được dùng để tính thành phần gây quay. Với vật tự do, lực đó còn gây gia tốc tịnh tiến; chương trình mẫu không mô phỏng phần ấy.

## 2. Thiết lập quy ước trước khi viết công thức

### 2.1. Hệ tọa độ và chiều dương

Dùng hệ tọa độ tay phải:

- Trục `x` hướng sang phải, `y` hướng lên trên.
- Trục `+z` hướng ra phía người đọc.
- Góc `theta = 0` là hướng `+x`.
- Nhìn từ phía `+z` về mặt phẳng `xy`, quay ngược chiều kim đồng hồ mang dấu dương.

```text
             +y
              ^       F = (0, 2 N)
              |       ^
              |       |
              O-------P ------> +x
              <------->
              r = (0.5 m, 0)

 +z hướng ra ngoài mặt phẳng.
 Tại P, lực hướng lên tạo mô men dương quanh O.
```

Trong trò chơi có tọa độ màn hình `y` hướng xuống, phép vẽ có thể làm chiều quay nhìn thấy đảo lại. Đừng sửa dấu vật lý ở nhiều nơi để bù trừ. Giữ một quy ước mô phỏng nhất quán và chuyển đổi tại lớp hiển thị. Ví dụ, `screenY = originY - worldY * pixelsPerMeter` là một phép đổi trục minh bạch.

### 2.2. Bảng ký hiệu và đơn vị

| Ký hiệu | Trong mã | Ý nghĩa | Đơn vị trong bài |
|---|---|---|---|
| `theta` | `angle` | Góc quay tích lũy | rad |
| `omega` | `omega` | Vận tốc góc có dấu | rad/s |
| `alpha` | `alpha` | Gia tốc góc có dấu | rad/s² |
| `r` | `rWorld` | Vector từ tâm/trục tham chiếu đến điểm đặt | m |
| `F` | `forceWorld` | Lực | N |
| `tau` | `torque` | Mô men lực quanh trục | N·m |
| `I` | `inertia` | Mô men quán tính đối với đúng trục đó | kg·m² |
| `L` | `angularMomentum` | Mô men động lượng quanh trục | kg·m²/s |
| `J` | `linearImpulse` | Xung lượng lực | N·s |
| `J_theta` | `angularImpulse` | Xung mô men | N·m·s |
| `dt` | `dt` | Thời gian mô phỏng của một bước | s |

Một vòng là `2π rad = 360°`. Đổi đơn vị ở biên hệ thống:

```text
radian = degree * π / 180
radianPerSecond = rpm * 2π / 60
```

Ví dụ, `30 rpm = π rad/s`, không phải `30 rad/s`. Radian là tỷ số độ dài nên không có thứ nguyên vật lý độc lập, nhưng vẫn nên ghi `rad` trong tên và log để tránh nhầm với độ. Các định nghĩa góc, vận tốc góc và quan hệ với tốc độ tiếp tuyến được trình bày trong [OpenStax: Rotational Variables](https://openstax.org/books/university-physics-volume-1/pages/10-1-rotational-variables).

## 3. Từ góc đến vận tốc của một điểm trên vật

### 3.1. Góc là trạng thái, không phải tốc độ

Với chuyển động một trục:

```text
omega = d(theta) / dt
alpha = d(omega) / dt
```

`theta = 1 rad` cho biết vật đang có hướng nào theo mốc đã chọn. `omega = 1 rad/s` cho biết góc tăng nhanh đến đâu. `alpha = 1 rad/s²` cho biết vận tốc góc tăng nhanh đến đâu. Không thể dùng ba giá trị thay thế cho nhau chỉ vì chúng đều làm vật trông như đang xoay.

Nếu `omega` không đổi trong khoảng thời gian `T`:

```text
theta(T) = theta(0) + omega * T
```

Nếu `alpha` không đổi:

```text
omega(T) = omega(0) + alpha * T
theta(T) = theta(0) + omega(0) * T + 0.5 * alpha * T²
```

Công thức thứ hai là nghiệm liên tục dùng để đối chiếu, không phải kết quả chính xác tự động của mọi bộ tích phân rời rạc.

### 3.2. Hướng biểu diễn không phải số vòng đã quay

`0 rad`, `2π rad` và `4π rad` có cùng hướng hiển thị nhưng khác góc tích lũy. Nếu nhiệm vụ yêu cầu người chơi xoay bàn đủ ba vòng, chỉ lưu góc đã chuẩn hóa vào khoảng `[0, 2π)` sẽ làm mất thông tin.

Một thiết kế dễ kiểm tra là:

- Giữ `angle` tích lũy cho chuyển động ngắn và đếm vòng.
- Chỉ chuẩn hóa giá trị dùng để vẽ hoặc so sánh hướng.
- Với phiên chạy rất dài, cân nhắc lưu riêng số vòng nguyên và góc dư để tránh độ lớn số tích lũy quá lớn làm giảm độ phân giải số thực.

Công thức chuẩn hóa thuận tiện trong JavaScript:

```js
const twoPi = 2 * Math.PI;
const displayAngle = ((angle % twoPi) + twoPi) % twoPi;
```

Dấu `%` của JavaScript là phép lấy phần dư nên cần cộng `twoPi` như trên để xử lý góc âm. Không tính vận tốc bằng cách lấy hiệu hai góc hiển thị ngay khi chúng vừa qua mốc `0/2π`: chênh lệch nhỏ có thể bị hiểu thành gần một vòng quay ngược. Ưu tiên vận tốc góc của mô phỏng; nếu chỉ có các hướng mẫu, phải dùng phép hiệu góc ngắn nhất và nhận thức rằng lấy mẫu quá thưa sẽ không khôi phục được số vòng bị bỏ qua.

### 3.3. Các điểm trên cùng vật rắn có cùng omega nhưng khác tốc độ dài

Với một điểm gắn chặt vào vật, cách trục một khoảng `R`:

```text
v_tangential = |omega| * R
```

Ở `omega = 4 rad/s`, điểm cách trục `0.5 m` có tốc độ dài `2 m/s`; điểm cách trục `0.1 m` chỉ có `0.4 m/s`. Cả hai vẫn hoàn thành một vòng trong cùng thời gian.

Dạng vector mở rộng cho vật có tâm khối lượng đang chuyển động:

```text
v_point = v_COM + omega_vector × r_world
```

Trong 2D của bài, `omega_vector = (0, 0, omega)`, do đó:

```text
v_point.x = v_COM.x - omega * r_world.y
v_point.y = v_COM.y + omega * r_world.x
```

Điều này quan trọng khi vẽ vệt chuyển động, tính vận tốc tại điểm tiếp xúc hoặc chuyển một món đồ ảo từ trạng thái gắn vào bàn xoay sang trạng thái tự do. Nếu chỉ lấy vận tốc của tâm, một vật tách khỏi vành sẽ mất thành phần vận tốc do quay.

Ngay cả khi `omega` không đổi, hướng vận tốc của một điểm ngoài trục vẫn đổi, nên điểm ấy có gia tốc hướng tâm. Với trục cố định:

```text
acceleration_tangential_magnitude = |alpha| * R
acceleration_centripetal_magnitude = omega² * R
```

Đừng kết luận “gia tốc bằng 0” chỉ vì đồng hồ vận tốc góc không thay đổi. Ràng buộc giữ điểm chuyển động tròn phải cung cấp tác dụng hướng tâm; chương trình quay một trục có thể áp đặt hình học này mà không tự giải từng lực bên trong vật.

## 4. Mô men lực: lực tác dụng ở đâu và theo hướng nào?

### 4.1. Công thức và dấu trong mặt phẳng

Mô men lực quanh một điểm tham chiếu `O`:

```text
r = position_of_application - position_of_O
tau_vector = r × F
```

Với bài toán 2D, lấy thành phần theo `z`:

```text
tau = r.x * F.y - r.y * F.x
```

Độ lớn tổng quát là `r * F * sin(phi)`, trong đó `phi` là góc giữa `r` và `F`. Đơn vị là `N·m`. Đây là phép tính mô men của lực, không phải phép nhân độ lớn tùy ý `r * F` trong mọi tình huống. Xem định nghĩa và quy tắc dấu tại [OpenStax: Torque](https://openstax.org/books/university-physics-volume-1/pages/10-6-torque).

Các số sau đều lấy mô men quanh tâm `O`:

| `r` (m) | `F` (N) | `tau` (N·m) | Kết luận |
|---|---|---:|---|
| `(0.5, 0)` | `(0, 2)` | `+1` | Gia tốc góc dương |
| `(0.5, 0)` | `(0, -2)` | `-1` | Gia tốc góc âm |
| `(0.5, 0)` | `(2, 0)` | `0` | Đường tác dụng đi qua tâm |
| `(0, 0)` | `(0, 2)` | `0` | Đặt lực tại tâm |
| `(0.25, 0)` | `(0, 2)` | `+0.5` | Cánh tay đòn ngắn hơn |

Lực có mô men bằng không quanh tâm vẫn có thể làm **tâm** của vật tự do tăng tốc. Ngược lại, một ngẫu lực gồm hai lực bằng nhau, ngược chiều và khác đường tác dụng có thể tạo tổng lực bằng không nhưng tổng mô men khác không. Vì thế, “tổng lực bằng 0” không đủ để suy ra “không thay đổi chuyển động quay”.

### 4.2. Không trộn local space và world space

Giả sử một điểm được gắn vào mép phải của đĩa bằng tọa độ local `(R, 0)`. Sau khi đĩa quay góc `theta`, vector từ tâm đến điểm đó trong world space là:

```text
r_world.x = cos(theta) * r_local.x - sin(theta) * r_local.y
r_world.y = sin(theta) * r_local.x + cos(theta) * r_local.y
```

Chỉ sau khi đưa `r` và lực về cùng hệ tọa độ mới tính tích có hướng. Nếu lực cũng là lực local gắn với vật, phải quay lực sang world space tương ứng. Không cộng vị trí tâm khi chuyển một **vector độ dời**; chỉ cộng khi cần vị trí world của **điểm**.

Ở `theta = π/2`, điểm local `(0.5, 0)` trở thành vector world `(0, 0.5)`. Lực world `(0, 2)` lúc này cùng phương với `r`, nên mô men xấp xỉ bằng không. Nếu vẫn lấy `r_local`, chương trình sẽ báo sai `+1 N·m`.

Các API engine có thể nhận tọa độ local hoặc world khác nhau. Tên “apply force at point” chưa đủ để đoán. Phải đọc hợp đồng API, tâm dùng để tính mô men và trạng thái body có được phép quay hay không.

## 5. Mô men quán tính: vì sao cùng lực mà quay khác nhau?

### 5.1. Khối lượng chưa mô tả đủ sự “khó đổi tốc độ quay”

Đối với các chất điểm cách một trục cố định những khoảng `r_i`:

```text
I = sum(m_i * r_i²)
```

`I` lớn khi có nhiều khối lượng ở xa trục. Nó phụ thuộc cả phân bố khối lượng **và trục được chọn**, không chỉ tổng khối lượng. Đơn vị là `kg·m²`. Trong mô hình quay một trục, động năng quay là `K_rot = 0.5 * I * omega²`. Nền tảng của hai đại lượng này được giải thích trong [OpenStax: Moment of Inertia and Rotational Kinetic Energy](https://openstax.org/books/university-physics-volume-1/pages/10-4-moment-of-inertia-and-rotational-kinetic-energy).

Một vài công thức cho vật đồng chất, với trục được nêu rõ:

| Dạng lý tưởng | Trục quay | Mô men quán tính |
|---|---|---|
| Đĩa mỏng bán kính `R` | Qua tâm, vuông góc mặt đĩa | `I = 0.5 * m * R²` |
| Vòng mỏng bán kính `R` | Qua tâm, vuông góc mặt vòng | `I = m * R²` |
| Thanh mảnh dài `L` | Qua trung điểm, vuông góc thanh | `I = m * L² / 12` |
| Thanh mảnh dài `L` | Qua một đầu, vuông góc thanh | `I = m * L² / 3` |

Không áp công thức đĩa cho mọi collider tròn trong mọi trục 3D. Công thức chuẩn và phương pháp chuyển sang trục song song có tại [OpenStax: Calculating Moments of Inertia](https://openstax.org/books/university-physics-volume-1/pages/10-5-calculating-moments-of-inertia).

### 5.2. Từ mô men sang gia tốc góc

Với trục cố định và `I` không đổi:

```text
tau_net = I * alpha
alpha = tau_net / I
```

Cộng mô men **có dấu** của tất cả tác dụng quanh cùng trục. Phương trình cho trục cố định được trình bày tại [OpenStax: Newton’s Second Law for Rotation](https://openstax.org/books/university-physics-volume-1/pages/10-7-newtons-second-law-for-rotation).

Xét hai đồ chơi ảo đều có `m = 2 kg`, `R = 0.5 m`:

- Đĩa: `I_disk = 0.5 * 2 * 0.5² = 0.25 kg·m²`.
- Vòng mỏng: `I_ring = 2 * 0.5² = 0.5 kg·m²`.
- Cùng nhận `tau = 1 N·m`: đĩa có `alpha = 4 rad/s²`, vòng có `alpha = 2 rad/s²`.

Đĩa tăng vận tốc góc nhanh gấp đôi, dù khối lượng và bán kính ngoài giống nhau. Nếu ta tự đặt cùng `omega` cho cả hai mỗi bước, sự khác biệt vật lý này bị bỏ qua có chủ đích.

Nếu `omega = +3 rad/s` nhưng `tau_net < 0`, vật ban đầu chậm dần theo chiều dương. Mô men âm không có nghĩa nó lập tức quay theo chiều âm. Chỉ khi vận tốc góc đi qua 0, chiều quay mới đổi.

### 5.3. Tâm khối lượng, bản lề và tensor quán tính

Với đồ chơi tự do, phân tách tịnh tiến của tâm khối lượng và quay quanh tâm thường là cách thuận tiện. Với cửa ảo gắn bản lề, trục tham chiếu nằm ở bản lề; mô men và `I` phải tính quanh bản lề, không lấy `I` quanh tâm rồi dùng lẫn.

Trong 3D tổng quát, quán tính là một tensor, thường biểu diễn bằng ma trận 3×3; mô men động lượng không nhất thiết cùng hướng với vận tốc góc. Không thay công thức vô hướng bằng ba phép chia độc lập rồi cho rằng đã có bộ giải quay 3D đầy đủ. Bài này chủ ý chỉ triển khai một trục cố định; khi cần quay tự do 3D, nên dùng bộ giải vật rắn của engine và hiểu hệ tọa độ của dữ liệu quán tính.

## 6. Mô men liên tục, xung mô men và điều khiển theo kịch bản

### 6.1. Ba câu hỏi khác nhau cần ba thao tác khác nhau

| Ý định thiết kế | Cách biểu diễn phù hợp | Ý nghĩa |
|---|---|---|
| Người chơi giữ nút để bàn xoay tăng tốc | Mô men trong các bước giữ nút | Tích lũy thay đổi vận tốc theo thời gian |
| Một lần chạm tạo cú xoay ngắn | Xung mô men một lần | Đổi vận tốc ngay tại sự kiện |
| Bệ trưng bày phải quay đúng `π/2 rad/s` | Điều khiển kinematic hoặc tốc độ mục tiêu rõ ràng | Ưu tiên quỹ đạo thiết kế |
| Đưa đồ chơi về tư thế bắt đầu | Reset/đặt transform có chủ đích | Không giả vờ đây là lực vật lý |

Trong mô hình đơn giản, mô men giữ đều trong thời gian `T` tạo:

```text
delta_omega = tau * T / I
```

Xung mô men là tích phân của mô men theo thời gian:

```text
J_theta = integral(tau dt)
delta_L = J_theta
delta_omega = J_theta / I     (I không đổi, một trục)
```

Nếu xuất phát từ một xung lượng lực `J` tại vị trí lệch tâm:

```text
J_theta_vector = r × J
J_theta_2D = r.x * J.y - r.y * J.x
```

Quan hệ mô men và tốc độ biến thiên mô men động lượng được xây dựng trong [OpenStax: Angular Momentum](https://openstax.org/books/university-physics-volume-1/pages/11-2-angular-momentum). Ở đây ta dùng nó cho `L = I * omega` quanh trục cố định.

Với đĩa `I = 0.25 kg·m²`, xung lực `J = (0, 0.5 N·s)` đặt tại `r = (0.5 m, 0)` tạo `J_theta = 0.25 N·m·s` và `delta_omega = 1 rad/s`. **Không nhân xung mô men này thêm với `dt`.** Giá trị đã là tổng tác dụng theo thời gian của sự kiện.

### 6.2. Hợp đồng với engine

Ví dụ, tài liệu API Box2D tách thao tác áp mô men, áp xung mô men, đặt vận tốc góc và lấy vận tốc tại một điểm. Vận tốc góc dùng rad/s; lực tại điểm dùng điểm world. Đây là lý do cần đọc đúng hợp đồng thay vì đổi tên một biến `force` thành `impulse`. Xem [Box2D: Body API](https://box2d.org/documentation/group__body.html).

Khi engine nhận **mô men**, thông thường engine tự tích phân qua bước vật lý. Không tự nhân `tau * dt` rồi truyền kết quả vào một hàm vẫn đang chờ mô men. Ngược lại, nếu hợp đồng yêu cầu **xung mô men**, có thể cần tích phân mô men chủ động thành xung cho đúng một khoảng thời gian. Không suy đoán từ tên hàm giữa các engine.

Sự kiện chạm cần được đưa vào hàng đợi và tiêu thụ một lần trong bước vật lý xác định. Nếu gọi cùng một xung ở mọi khung hình trong lúc nút còn giữ, người chơi có FPS cao có thể nhận nhiều xung hơn. Nếu làm nhiều substep, cũng không phát lại một xung duy nhất ở mỗi substep.

### 6.3. Tắt mô men không đồng nghĩa với dừng quay

Không có mô men tổng và không có hao hụt thì `alpha = 0`, nên `omega` giữ nguyên. Khi thả nút, bàn xoay sẽ tiếp tục quay trong mô hình lý tưởng. Muốn dừng, thiết kế phải bổ sung phanh, lực cản hoặc quy tắc tốc độ.

Một mô hình cản đơn giản là:

```text
d(omega)/dt = -lambda * omega
omega_after = omega_before * exp(-lambda * dt)
```

`lambda >= 0` có đơn vị `1/s`. Nếu `lambda = ln(2) / 1 s`, vận tốc góc giảm một nửa sau một giây khi không còn mô men khác. Cách này tránh quy tắc mơ hồ “mỗi frame nhân 0.99”. Hệ số damping trong engine có thể dùng công thức rời rạc khác; không mặc định nó có đúng nghĩa `lambda` của bài.

Phanh có độ lớn mô men cố định cần xử lý thời điểm dừng nếu thiết kế không cho phép đảo chiều. Cứ áp một mô men trái dấu với vận tốc mà không chặn bước vượt qua 0 có thể tạo rung qua lại. Chặn tốc độ tại `omega_max` là một quy tắc gameplay hợp lệ, nhưng làm thay đổi động lượng và năng lượng; đừng gọi đó là bảo toàn vật lý.

## 7. Tích phân trong vòng lặp trò chơi

### 7.1. Bước cập nhật cơ bản

Bỏ qua damping, dùng Euler bán ẩn:

```text
alpha = tau_net / I
omega_next = omega_current + alpha * dt
theta_next = theta_current + omega_next * dt
```

Điểm cần nhớ là cập nhật `omega` trước rồi dùng `omega_next` để cập nhật `theta`. Euler tường minh dùng `omega_current` ở dòng cuối; hai phương pháp không cho cùng kết quả ở bước hữu hạn.

Ví dụ `I = 0.25`, `tau = 1`, `dt = 0.1`, bắt đầu đứng yên:

| Bước | Thời gian (s) | `omega` (rad/s) | `theta` bán ẩn (rad) |
|---:|---:|---:|---:|
| 0 | 0.0 | 0.0 | 0.00 |
| 1 | 0.1 | 0.4 | 0.04 |
| 2 | 0.2 | 0.8 | 0.12 |
| 3 | 0.3 | 1.2 | 0.24 |

Nghiệm liên tục tại `0.3 s` là `theta = 0.5 * 4 * 0.3² = 0.18 rad`. Bảng không sai vì lớn hơn nghiệm đó: đây là sai số của phương pháp rời rạc đã chọn. Với gia tốc không đổi, sau `N` bước có tổng thời gian `T = N * dt`, sai lệch góc của phương pháp này là `0.5 * alpha * T * dt`. Khi giảm một nửa `dt` và giữ `T` nguyên, sai lệch giảm một nửa.

Dòng `angle += omega` thiếu `dt` sẽ biến đơn vị thành “radian trên mỗi lần cập nhật”. Dòng `omega += alpha * dt * dt` lại nhân thời gian thừa một lần. Kiểm tra đơn vị từng phép cộng là công cụ sửa lỗi nhanh hơn chỉnh hệ số cho đến khi nhìn có vẻ đúng.

### 7.2. Mô phỏng cố định, hiển thị độc lập

Dùng một bộ tích lũy thời gian:

```text
nhận thời gian thực của khung hình
cộng vào accumulator
trong khi accumulator đủ cho một physicsDt:
    lấy input/sự kiện của tick hiện tại
    tích phân đúng một physicsDt
    accumulator -= physicsDt
vẽ trạng thái hiện tại hoặc nội suy để hiển thị
```

Tài liệu Box2D khuyến nghị bước thời gian cố định và phân biệt bước mô phỏng với substep của bộ giải. Xem [Box2D: Simulation](https://box2d.org/documentation/md_simulation.html). Ví dụ bên dưới tự dùng `1/120 s` để có số liệu dễ so sánh; đó không phải cấu hình tối ưu bắt buộc cho mọi trò chơi.

Trong sản phẩm thật cần giới hạn lượng công việc bù ở mỗi khung hình, xử lý pause, mất tiêu điểm và khoảng gián đoạn dài. Nếu bỏ bớt thời gian mô phỏng, phải quyết định và ghi rõ việc đó. Không nên đưa nguyên `dt = 4 s` sau khi chuyển tab vào bộ tích phân rồi mong chuyển động vẫn ổn định.

Nội suy hình ảnh không được áp thêm lực hoặc sửa trạng thái vật lý. Với góc đi qua `2π`, nội suy các giá trị đã chuẩn hóa có thể đi đường vòng; nên nội suy góc liên tục hoặc dùng hiệu góc đúng với ý định. Bước cố định giúp kiểm soát sai số và input, nhưng không tự bảo đảm tính xác định bit-for-bit giữa mọi engine, nền tảng và máy tính.

Sơ đồ sau mô tả thứ tự cập nhật; một frame có thể không chứa tick vật lý nào hoặc chứa nhiều tick. Nhánh xung chỉ chạy khi hàng đợi có sự kiện thuộc tick hiện tại, không lặp lại sự kiện đã tiêu thụ:

```mermaid
flowchart TD
    A["Nhận frameDt hợp lệ"] --> B["Cộng thời gian vào accumulator"]
    B --> C{"Đủ một physicsDt?"}
    C -->|Không| I["Vẽ trạng thái, không thay đổi vật lý"]
    C -->|Có| D["Lấy input và sự kiện của tick"]
    D --> E{"Có xung chưa tiêu thụ ở tick này?"}
    E -->|Có| F["Đổi omega bằng xung chia I; đánh dấu đã tiêu thụ"]
    E -->|Không| G["Cộng mô men và cập nhật omega"]
    F --> G
    G --> H["Áp damping, cập nhật góc, trừ physicsDt và tăng tick"]
    H --> C
```

## 8. Ví dụ hoàn chỉnh: bàn xoay đồ chơi một trục

### 8.1. Hợp đồng của chương trình

**Kịch bản nghiệm thu:** người chơi giữ mô men dương `1 N·m` trong một giây đầu trên đĩa `m = 2 kg`, `R = 0.5 m`, ban đầu đứng yên; tại đầu tick 120 nhận một xung mô men `0.25 N·m·s`, sau đó quay tự do thêm một giây. Bước vật lý là `1/120 s`, damping bằng 0. Đầu ra cần có 240 tick, `omega ≈ 5 rad/s`, `angle ≈ 7.0166666667 rad`, giống nhau trong dung sai với ba lịch hiển thị 30, 60 và 144 FPS.

Đây là chương trình JavaScript độc lập, chạy bằng Node.js, không dùng thư viện ngoài và không cần engine. Nó chỉ tính trạng thái, in số liệu và kiểm tra bằng `assert`. Lưu khối mã đầy đủ dưới tên `rotor.mjs`, rồi chạy `node rotor.mjs` trong môi trường đã có Node.js hỗ trợ ES modules.

- Mọi chiều dài dùng mét, thời gian dùng giây, góc dùng radian.
- Đĩa đồng chất quay quanh trục qua tâm; `I = 0.5 * m * R²`.
- `torque2D` nhận hai vector **cùng world space**. Vector thứ hai có thể là lực để ra mô men hoặc xung lượng lực để ra xung mô men; đơn vị phải do nơi gọi kiểm soát.
- `step` nhận mô men không đổi trong bước và `dt > 0`.
- Damping được thực hiện theo hai phép liên tiếp: tăng vận tốc do mô men, sau đó giảm theo hàm mũ; góc được cập nhật bằng vận tốc sau hai phép đó. Khi đồng thời có mô men và damping, đây là phép tách bước gần đúng, không phải nghiệm chính xác của phương trình kết hợp.
- Không có va chạm, gắn thêm vật, giới hạn tốc độ hoặc bộ điều khiển động cơ.

### 8.2. Mã nguồn đầy đủ

```js
import assert from 'node:assert/strict';

const FIXED_DT = 1 / 120;

function finite(name, value) {
  if (!Number.isFinite(value)) {
    throw new TypeError(`${name} must be finite`);
  }
}

function positive(name, value) {
  finite(name, value);
  if (value <= 0) throw new RangeError(`${name} must be positive`);
}

function createDisk({
  mass = 2,
  radius = 0.5,
  angle = 0,
  omega = 0,
  damping = 0
} = {}) {
  positive('mass', mass);
  positive('radius', radius);
  finite('angle', angle);
  finite('omega', omega);
  finite('damping', damping);
  if (damping < 0) throw new RangeError('damping must be nonnegative');
  const inertia = 0.5 * mass * radius * radius;
  positive('inertia', inertia);
  return Object.freeze({ inertia, angle, omega, damping });
}

function checkState(state) {
  positive('inertia', state.inertia);
  finite('angle', state.angle);
  finite('omega', state.omega);
  finite('damping', state.damping);
  if (state.damping < 0) throw new RangeError('invalid damping');
}

function torque2D(rWorld, loadWorld) {
  for (const key of ['x', 'y']) {
    finite(`r.${key}`, rWorld[key]);
    finite(`load.${key}`, loadWorld[key]);
  }
  const result = rWorld.x * loadWorld.y - rWorld.y * loadWorld.x;
  finite('cross product', result);
  return result;
}

function applyAngularImpulse(state, angularImpulse) {
  checkState(state);
  finite('angularImpulse', angularImpulse);
  const omega = state.omega + angularImpulse / state.inertia;
  finite('omega after impulse', omega);
  return Object.freeze({ ...state, omega });
}

function step(state, torque, dt) {
  checkState(state);
  finite('torque', torque);
  positive('dt', dt);
  const omegaFree = state.omega + (torque / state.inertia) * dt;
  const omega = omegaFree * Math.exp(-state.damping * dt);
  const angle = state.angle + omega * dt;
  finite('next omega', omega);
  finite('next angle', angle);
  return Object.freeze({ ...state, omega, angle });
}

function near(actual, expected, label, tolerance = 1e-10) {
  assert.ok(
    Math.abs(actual - expected) <= tolerance,
    `${label}: got ${actual}, expected ${expected}`
  );
}

// 1. Hình học và dấu của mô men.
const r = { x: 0.5, y: 0 };
const torque = torque2D(r, { x: 0, y: 2 });
near(torque, 1, 'tangential torque');
near(torque2D(r, { x: 2, y: 0 }), 0, 'radial force');
near(torque2D(r, { x: 0, y: -2 }), -1, 'negative torque');
near(createDisk().inertia, 0.25, 'disk inertia');

// 2. Ba bước bán ẩn ở dt = 0.1 s.
let threeSteps = createDisk();
for (let tick = 0; tick < 3; tick++) {
  threeSteps = step(threeSteps, torque, 0.1);
}
near(threeSteps.omega, 1.2, 'three-step omega');
near(threeSteps.angle, 0.24, 'three-step angle');

// 3. Một xung duy nhất: không nhân thêm dt.
const angularImpulse = torque2D(r, { x: 0, y: 0.5 });
const afterImpulse = applyAngularImpulse(createDisk(), angularImpulse);
near(afterImpulse.omega, 1, 'impulse delta omega');
near(step(afterImpulse, 0, 0.1).angle, 0.1, 'coast after impulse');

// 4. Không có mô men và damping: giữ vận tốc góc.
let coast = createDisk({ omega: 2 });
for (let tick = 0; tick < 120; tick++) coast = step(coast, 0, FIXED_DT);
near(coast.omega, 2, 'constant omega');
near(coast.angle, 2, 'one-second coast angle');

// 5. Damping thuần: sau một giây vận tốc giảm một nửa.
let damped = createDisk({ omega: 2, damping: Math.log(2) });
for (let tick = 0; tick < 120; tick++) damped = step(damped, 0, FIXED_DT);
near(damped.omega, 1, 'damping half-life');

// 6. Đối chiếu hội tụ của góc với nghiệm liên tục theta(1) = 2 rad.
function oneSecondWithTorque(dt, count) {
  let state = createDisk();
  for (let i = 0; i < count; i++) state = step(state, 1, dt);
  return state;
}
const coarse = oneSecondWithTorque(0.1, 10);
const fine = oneSecondWithTorque(0.05, 20);
near(coarse.angle, 2.2, 'coarse angle');
near(fine.angle, 2.1, 'fine angle');
near(coarse.angle - 2, 2 * (fine.angle - 2), 'first-order angle error');

// 7. Cùng lịch physics tick, ba cách chia khung hình hiển thị.
function simulateFrames(frameDts) {
  let state = createDisk();
  let accumulator = 0;
  let tick = 0;
  for (const frameDt of frameDts) {
    positive('frameDt', frameDt);
    accumulator += frameDt;
    // Epsilon chỉ xử lý sai số cộng số thực của bộ dữ liệu kiểm tra.
    while (accumulator + 1e-12 >= FIXED_DT) {
      if (tick === 120) {
        state = applyAngularImpulse(state, angularImpulse);
      }
      const heldTorque = tick < 120 ? 1 : 0;
      state = step(state, heldTorque, FIXED_DT);
      accumulator = Math.max(0, accumulator - FIXED_DT);
      tick++;
    }
  }
  return { state, tick };
}
const at30 = simulateFrames(Array(60).fill(1 / 30));
const at60 = simulateFrames(Array(120).fill(1 / 60));
const at144 = simulateFrames(Array(288).fill(1 / 144));
for (const run of [at30, at60, at144]) {
  assert.equal(run.tick, 240);
  near(run.state.omega, 5, 'two-second omega');
  near(run.state.angle, at30.state.angle, 'frame partition angle');
}

// 8. Đầu vào không hợp lệ phải bị từ chối.
assert.throws(() => createDisk({ mass: 0 }), RangeError);
assert.throws(() => createDisk({ damping: -1 }), RangeError);
assert.throws(() => step(createDisk(), 1, 0), RangeError);
assert.throws(() => applyAngularImpulse(createDisk(), NaN), TypeError);

console.table([
  { test: 'three steps', omega: threeSteps.omega, angle: threeSteps.angle },
  { test: 'one impulse', omega: afterImpulse.omega, angle: afterImpulse.angle },
  { test: 'damping 1 s', omega: damped.omega, angle: damped.angle },
  { test: 'fixed ticks 2 s', omega: at30.state.omega, angle: at30.state.angle }
]);
console.log('PASS: all angular-motion checks');
```

### 8.3. Đọc kết quả thay vì chỉ nhìn dòng PASS

Các giá trị có thể có đuôi sai số số thực, ví dụ `1.2000000000000002` thay vì `1.2`. Dùng dung sai có nghĩa thay vì so sánh bằng tuyệt đối cho số thực tính toán.

Những mốc cần thấy:

- Ba bước đầu: `omega ≈ 1.2 rad/s`, `angle ≈ 0.24 rad`.
- Sau xung: `omega = 1 rad/s`, góc vẫn `0` ngay tại thời điểm nhận xung. Xung đổi vận tốc, không làm góc nhảy tức thì trong mô hình này.
- Damping một giây: `omega ≈ 1 rad/s` từ giá trị ban đầu `2 rad/s`.
- Lịch hai giây: 120 tick đầu tăng vận tốc từ 0 lên `4 rad/s`; trước tick 120 nhận thêm `1 rad/s`; 120 tick tiếp giữ `5 rad/s`. Tổng là 240 tick, góc cuối `≈ 7.0166666667 rad` theo phương pháp đã chọn.

Ba lịch khung hình 30, 60 và 144 FPS ở đây đều chia đúng hai giây và đưa sự kiện vào **cùng physics tick**. Chúng kiểm tra việc tách lịch hiển thị, không chứng minh input lấy trực tiếp theo frame hoặc mạng nhiều người luôn cho cùng kết quả. Trong nguyên mẫu nhiều người, cần thống nhất tick áp input/sự kiện trước khi mong các máy có kết quả so sánh được.

### 8.4. Vì sao thiết kế như vậy và xử lý biên ra sao?

1. **Tách trạng thái khỏi nơi hiển thị:** `step` nhận trạng thái và trả đối tượng mới đã đóng băng. Các phép thử giữ được trạng thái cũ để đối chiếu; script vẽ không vô tình sửa góc dùng cho mô phỏng. Đổi lại, cách cấp phát này phục vụ học tập và kiểm thử, chưa phải tối ưu cho hàng nghìn body.
2. **Xung có địa chỉ tick, mô men có khoảng hiệu lực:** tick 120 nhận đúng một xung trước khi tích phân; điều kiện `tick < 120` chỉ giữ mô men ở 120 bước đầu. Tăng số frame hiển thị không tăng số lần tác dụng vật lý.
3. **Chọn bộ tích phân có thể kiểm chứng:** cập nhật vận tốc trước góc giúp ta xác định chính xác các mốc rời rạc `2.2` và `2.1 rad`. Damping tách bước có hợp đồng riêng, nên không đánh tráo nó với nghiệm liên tục khi vừa có cản vừa có mô men.
4. **Từ chối dữ liệu trước khi phát sinh trạng thái hỏng:** `mass = 0`, `dt = 0`, damping âm và xung `NaN` đi vào nhánh ném lỗi; các `assert.throws` buộc chương trình phải từ chối chúng. Trạng thái đầu vào không bị sửa. Lớp giao diện cần bắt lỗi cấu hình và yêu cầu nhập lại, không thay quán tính bằng một số rất nhỏ để che phép chia không hợp lệ.

Một trường hợp biên khác là lực xuyên tâm: chương trình kiểm tra mô men bằng 0 nhưng không coi đó là lỗi. Đĩa đang quay vẫn tiếp tục quay nếu không có cản. Chương trình kiểm thử không chứa chính sách bù thời gian sau một lần chuyển tab dài; khi ghép vào trò chơi, phải bổ sung và kiểm thử chính sách giới hạn catch-up ở lớp vòng lặp, không sửa công thức mô men.

## 9. Biến mô hình thành một tương tác chơi được

Một nguyên mẫu tốt có thể dùng bàn xoay đồ chơi làm thử thách đưa vạch màu đến vùng đích:

1. Nút trái/phải sinh mô men âm/dương trong các physics tick đang giữ.
2. Nút chạm nhanh sinh một xung nhỏ, chỉ một lần ở cạnh nhấn.
3. Nút phanh áp quy tắc giảm tốc đã công bố.
4. Giao diện hiển thị `omega`, đơn vị, hướng quay và vạch chỉ hướng.
5. Điều kiện hoàn thành cần cả góc gần đích lẫn `|omega|` đủ nhỏ; chỉ đi ngang qua góc đích ở tốc độ lớn chưa phải đã dừng đúng chỗ.

Đối với góc đích, tính sai lệch theo ý nghĩa của nhiệm vụ. Nếu chỉ quan tâm hướng cuối, dùng hiệu góc ngắn nhất trong `[-π, π]`. Nếu yêu cầu quay đủ ba vòng theo một chiều, phải kiểm tra góc tích lũy hoặc bộ đếm vòng, không dùng mỗi hiệu góc ngắn nhất.

Có thể dùng mô men phản hồi đơn giản để hỗ trợ tốc độ mục tiêu:

```text
tau_command = clamp(k * (omega_target - omega), -tau_max, +tau_max)
```

Đây là một quy tắc điều khiển tỷ lệ, không phải cách đặt tốc độ chính xác ngay lập tức. Hệ số `k` phải mang đơn vị để đầu ra là `N·m`; giới hạn mô men quy định khả năng tăng tốc. Với mô hình không cản và chưa chạm giới hạn, cập nhật Euler cho sai số tốc độ có hệ số `1 - k * dt / I`. Khi hệ số đổi dấu, sai số có thể luân phiên hai phía; khi độ lớn không nhỏ hơn 1, nó không hội tụ trong mô hình đơn giản ấy. Vì vậy tăng `k` vô hạn không phải cách chữa cảm giác điều khiển chậm. Bắt đầu từ mục tiêu thiết kế, chọn bước mô phỏng và kiểm tra phản ứng.

Nếu bàn xoay chỉ để trang trí và không phải phản ứng lực, điều khiển kinematic là lựa chọn gọn hơn. Nếu vật phải bị đẩy, cản hoặc trao đổi động lượng khi chạm, body động lực học và ràng buộc phù hợp mới phản ánh ý định đó. Không để script sửa góc mỗi frame trong khi engine đồng thời cố giải quay động lực học cho cùng body.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa và phép đối chiếu cụ thể |
|---|---|---|
| Đổi FPS thì tốc độ đổi | Thiếu `dt` hoặc áp xung mỗi frame làm tổng tác dụng phụ thuộc số frame | Dùng physics tick cố định, `omega += tau / I * dt`; đếm tick, số xung và tổng thời gian ở 30/120 FPS với cùng lịch sự kiện. |
| Quay nhanh hơn khoảng 57.3 lần | Đưa độ vào nơi nhận radian làm tốc độ sai tỷ lệ | Đổi đúng một lần tại biên `rad = deg * π / 180`; log trước/sau chuyển đổi và thử `180° = π rad`. |
| Đẩy xuyên tâm vẫn gây quay | Sai `r`, trộn hệ tọa độ hoặc dùng `r * F` thay tích có hướng | Chuyển cả hai vector về world, tính `r.x * F.y - r.y * F.x`; ca `r = (0.5, 0)`, `F = (2, 0)` phải cho 0. |
| Chạm mép trái lại quay như mép phải | Dùng khoảng cách không dấu thay vector làm mất chiều mô men | Giữ dấu hai thành phần của `r`; với cùng lực hướng lên, so sánh `r.x = +0.5` và `-0.5`, mô men phải trái dấu. |
| Thả nút vẫn quay nên tự đặt `omega = 0` | Không có mô men hãm hoặc damping; dừng tức thì sẽ xóa động lượng ngoài ý định | Nếu yêu cầu quay tự do, giữ `omega`; nếu yêu cầu giảm tốc, bổ sung cản/phanh có tham số công khai và đo tốc độ sau một giây. |
| Lúc dừng bị rung đổi chiều | Phanh bước hữu hạn vượt qua 0 rồi đổi dấu ở bước sau | So sánh độ giảm tốc với `abs(omega)`; chặn tại 0 hoặc chia bước ở thời điểm dừng, kiểm tra cả vận tốc đầu dương và âm. |
| Ép hai vật cùng khối lượng có phản ứng quay giống nhau | Bỏ qua `I`, trục hoặc phân bố collider; xóa mất khác biệt vật lý hợp lệ | Log quán tính thực tế và trục dùng; cùng mô men trên đĩa `I = 0.25` và vòng `I = 0.5` phải cho gia tốc tỷ lệ 2:1. |
| Áp mô men nhưng không thấy tác dụng | Trục bị khóa, body không động, body ngủ hoặc lực bị bỏ qua | Kiểm tra loại body, khóa quay và điều kiện wake theo API; thử riêng một body động được phép quay trước khi ghép cảnh. |
| Mỗi lần thêm chi tiết là vận tốc nhảy ngoài ý muốn | Engine tính lại khối lượng/quán tính mà script chưa có chính sách cho `I` và `L` | Đọc `I` trước/sau; nếu chọn bảo toàn `L` của hệ phù hợp, đặt `omega_new = I_old * omega_old / I_new` và kiểm tra tích `I * omega`. |
| Dùng góc chuẩn hóa để suy vận tốc, log nhảy gần `2π` về 0 | Mất số vòng và tạo chênh lệch giả lớn ở đường biên | Giữ góc tích lũy cho mô phỏng, góc chuẩn hóa cho vẽ; nếu chỉ đo hướng thì dùng hiệu góc ngắn nhất trong điều kiện lấy mẫu đủ dày. |

Khi hình dạng hoặc phân bố khối lượng thay đổi, đừng mặc định cả `omega` và `L` đều phải giữ nguyên. Với hệ cô lập quanh trục cố định và mô men ngoài bằng không, bảo toàn `L` cho `I_old * omega_old = I_new * omega_new`. Một thao tác gameplay thay đổi vật tức thì có thể chủ động dùng chính sách khác, nhưng phải xác định và kiểm tra nó. Năng lượng cũng không tự động giữ nguyên khi có tác nhân thay đổi cấu hình.

Không dùng hệ số nhân bù để che lỗi đơn vị. Ví dụ chia mô men cho 60 có thể trông ổn ở một cấu hình nhưng che giấu việc áp xung sai nhịp. Hãy tái hiện bằng tình huống nhỏ không va chạm: một đĩa, một trục, một mô men và vài bước biết trước đáp án.

## Bài thực hành

### Bài 1: Tính dấu, gia tốc và vận tốc

Một đĩa ảo đồng chất có `m = 4 kg`, `R = 0.5 m`, quay quanh tâm theo quy ước bài. Lực world `F = (0, 3 N)` đặt tại `r = (-0.4 m, 0)`. Không có damping; vector world `r` và lực world được duy trì như trên trong khoảng xét. Ban đầu `omega = 2 rad/s`.

1. Tính `I`, `tau` và `alpha`.
2. Sau `0.25 s` giữ lực không đổi, vật đã đảo chiều chưa?
3. Nếu đổi thành lực `(3 N, 0)` tại cùng điểm, mô men là bao nhiêu?

### Bài 2: Cùng tổng tác dụng nhưng khác lịch sự kiện

Đĩa có `I = 0.25 kg·m²`, ban đầu đứng yên. So sánh:

- A: áp mô men `0.5 N·m` đều trong `0.4 s`.
- B: ngay tại thời điểm đầu, áp một xung mô men `0.2 N·m·s` rồi để quay tự do `0.4 s`.

Bỏ qua damping và dùng nghiệm liên tục. Hai trường hợp có cùng vận tốc cuối không? Góc cuối có bằng nhau không? Tại sao chỉ kiểm tra vận tốc cuối chưa đủ để đánh giá tương tác?

### Bài 3: Dò lỗi nhịp cập nhật

Một lập trình viên chạy dòng sau một lần trên mỗi render frame:

```text
onHeldButton:
    applyAngularImpulse(0.02)
```

Mỗi lần gọi làm tăng `omega` thêm `0.08 rad/s`. Trong một giây giữ nút, bản 30 FPS và 120 FPS thay đổi vận tốc bao nhiêu nếu không bỏ frame? Hãy đề xuất cách sửa cho ý định “giữ nút tạo mô men liên tục”, và cách sửa khác cho ý định “một lần bấm tạo một cú chạm”.

### Bài 4: Kiểm tra sai số thay vì giấu nó

Dùng đĩa mẫu `I = 0.25`, mô men `1 N·m`, ban đầu đứng yên, thời gian tổng một giây. Tính góc cuối bằng nghiệm liên tục, Euler bán ẩn với `dt = 0.1 s` và với `dt = 0.05 s`. Nêu phép kiểm tra tự động để nhận ra việc ai đó đã đổi dòng cập nhật góc sang dùng vận tốc cũ.

### Bài 5: Thiết kế phanh không đảo chiều tại biên dừng

Một bàn xoay ảo có `I = 0.25 kg·m²`, góc đầu 0; phanh có mô men độ lớn `0.5 N·m`, luôn ngược chiều vận tốc cho đến lúc dừng rồi tắt. Không có tác dụng khác. Thiết kế một hàm nhận trạng thái, độ lớn mô men phanh và `dt > 0`; trả góc và vận tốc cuối bước bằng cách **tích phân chính xác đoạn gia tốc không đổi đến thời điểm dừng**, không dùng `step` bán ẩn của ví dụ. Từ chối số không hữu hạn, quán tính/mô men phanh/thời gian không dương.

Đầu ra cần có thuật toán hoặc hàm JavaScript, thời điểm dừng trong bước và bảng kết quả với `dt = 0.1 s` cho ba vận tốc đầu `+0.15`, `-0.15` và `0 rad/s`. Thêm ca `omega = +1 rad/s` để kiểm tra nhánh chưa dừng, cùng ca `dt = 0` để xác nhận từ chối đầu vào. Hàm không được tự đảo chiều vì phanh.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** `I = 0.5 * 4 * 0.5² = 0.5 kg·m²`; `tau = -0.4 * 3 = -1.2 N·m`; `alpha = -2.4 rad/s²`. Sau `0.25 s`, `omega = 2 - 2.4 * 0.25 = 1.4 rad/s`, vẫn quay chiều dương. Lực `(3, 0)` cùng phương với `r`, mô men bằng 0 dù có lực khác không.

**Bài 2:** Cả hai có `delta_omega = 0.2 / 0.25 = 0.8 rad/s`. A tăng vận tốc đều từ 0 lên 0.8, nên góc `0.5 * 2 * 0.4² = 0.16 rad`. B có vận tốc 0.8 ngay sau xung, nên góc `0.8 * 0.4 = 0.32 rad`. Cùng thay đổi mô men động lượng không có nghĩa cùng quỹ đạo theo thời gian; người chơi cảm nhận độ trễ và quãng quay, không chỉ tốc độ ở cuối.

**Bài 3:** 30 FPS tạo 30 xung, tăng `2.4 rad/s`; 120 FPS tạo 120 xung, tăng `9.6 rad/s`. Muốn giữ nút tạo mô men, đọc trạng thái nút ở các physics tick và áp mô men theo đúng hợp đồng API của bước vật lý. Muốn một cú chạm, phát một sự kiện ở cạnh nhấn và tiêu thụ đúng một lần, không lặp theo trạng thái giữ nút. Không sửa bằng cách chia xung cho một FPS giả định.

**Bài 4:** `alpha = 4 rad/s²`; nghiệm liên tục là `2 rad`; bán ẩn cho `2.2 rad` và `2.1 rad`. Kiểm tra các mốc này bằng dung sai nhỏ; thêm phép kiểm tra sai số giảm một nửa khi giảm `dt` một nửa. Nếu chuyển sang Euler tường minh, góc tương ứng là `1.8 rad` và `1.9 rad`; vận tốc cuối vẫn là `4 rad/s`, nên chỉ kiểm tra vận tốc sẽ bỏ sót thay đổi phương pháp.

**Bài 5:** Độ lớn gia tốc hãm là `a = brakeTorque / inertia = 2 rad/s²`. Thời gian đến khi dừng là `abs(omega) / a`; chỉ tích phân trong `activeTime = min(dt, stopTime)`. Đoạn còn lại đứng yên nên không có góc tăng thêm. Đây là hợp đồng tích phân khác có chủ đích, không thay ngầm cách tính góc của `step`.

```js
function brakeTick(state, brakeTorque, dt) {
  const { inertia, angle, omega } = state;
  for (const value of [inertia, angle, omega, brakeTorque, dt]) {
    if (!Number.isFinite(value)) throw new TypeError('finite values required');
  }
  if (inertia <= 0 || brakeTorque <= 0 || dt <= 0) {
    throw new RangeError('inertia, brakeTorque and dt must be positive');
  }
  const deceleration = brakeTorque / inertia;
  if (!Number.isFinite(deceleration) || deceleration <= 0) {
    throw new RangeError('deceleration outside numeric range');
  }
  const stopTime = Math.abs(omega) / deceleration;
  const activeTime = Math.min(dt, stopTime);
  const direction = Math.sign(omega);
  const nextAngle = angle + omega * activeTime
    - 0.5 * direction * deceleration * activeTime * activeTime;
  const nextOmega = direction * Math.max(0, Math.abs(omega) - deceleration * activeTime);
  if (![stopTime, nextAngle, nextOmega].every(Number.isFinite)) {
    throw new RangeError('result outside numeric range');
  }
  return {
    inertia,
    angle: nextAngle,
    omega: nextOmega,
    stopped: stopTime <= dt,
    stopTime
  };
}
```

| `omega` đầu (rad/s) | Thời gian đến lúc dừng (s) | `omega` cuối (rad/s) | Góc cuối (rad) | Kết luận trong bước `0.1 s` |
|---:|---:|---:|---:|---|
| `+0.15` | `0.075` | `0` | `+0.005625` | Dừng sau `0.075 s`, đứng yên phần còn lại |
| `-0.15` | `0.075` | `0` | `-0.005625` | Tương tự, không đổi sang chiều dương |
| `0` | `0` | `0` | `0` | Đã đứng yên, phanh không tự tạo chuyển động |
| `+1` | `0.5` | `+0.8` | `+0.09` | Chưa dừng trong bước này |

Với `dt = 0`, hàm phải ném `RangeError` trước khi tính trạng thái mới. Dùng dung sai khi so số thực; `-0` từ phép nhân dấu có cùng giá trị vật lý với 0 và có thể chuẩn hóa khi hiển thị. Hàm cũng từ chối thương không biểu diễn được dưới dạng số dương hữu hạn hoặc kết quả vượt miền số; không để một cấu hình cực đoan âm thầm tạo trạng thái `NaN`/vô hạn.

</details>

## Câu hỏi tự kiểm tra

1. Một đĩa có `omega` không đổi nhưng điểm ngoài trục vẫn có gia tốc nào? Vì sao điều đó không mâu thuẫn với `alpha = 0`?
2. Vì sao không thể suy `tau = 0` chỉ từ tổng lực tác dụng bằng 0?
3. Khi `omega > 0` và mô men tổng âm, vật có lập tức quay theo chiều âm không? Điều kiện nào đánh dấu đổi chiều?
4. Vì sao cùng một phép quay một trục không thể thay thế đầy đủ động lực học quay tự do 3D?
5. Trộn `r_local` với `F_world` gây lỗi thế nào? Chỉ cộng vị trí tâm vào `r` có sửa được không?
6. Fixed timestep và cùng tổng thời gian có đủ để khẳng định mọi bản nhiều người cho cùng kết quả không? Còn phải kiểm tra điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Còn gia tốc hướng tâm `omega² * R` khi `omega` khác 0 và `R > 0`.** `alpha = 0` chỉ nói độ lớn vận tốc góc không đổi; hướng vận tốc tiếp tuyến của điểm vẫn thay đổi. Điểm ở đúng trục không có thành phần này.
2. **Hai lực ngược chiều có thể tạo một ngẫu lực.** Tổng lực bằng 0 nhưng nếu hai đường tác dụng khác nhau, các mô men quanh cùng trục có thể cộng lại thay vì triệt tiêu. Phải cộng riêng cả lực lẫn mô men.
3. **Không.** Mô men âm làm vận tốc giảm trước; vật còn quay dương khi `omega > 0`, dừng tức thời ở 0 và chỉ đổi chiều khi `omega` trở thành âm. Dấu gia tốc không phải dấu vận tốc.
4. **`I` vô hướng chỉ đủ cho trục cố định đang xét.** Trong 3D, cần tensor quán tính và quan hệ động lực học có xét hướng; mô men động lượng không luôn song song với vận tốc góc. Chia ba thành phần mô men cho một số không tạo ra bộ giải 3D đúng.
5. **Tích có hướng yêu cầu hai vector trong cùng hệ tọa độ.** Cần quay độ dời local sang world; khi cần điểm world mới cộng tâm. Chỉ cộng tâm vừa không đổi đúng hướng vector vừa đưa sai ý nghĩa vị trí vào phép tính mô men.
6. **Chưa đủ.** Cần cùng tick nhận input/xung, cùng trạng thái đầu và tham số; đồng thời kiểm tra sai số số thực, thứ tự giải và bảo đảm xác định của engine/nền tảng. Ví dụ chỉ chứng minh ba cách chia frame với cùng chuỗi tick cho cùng kết quả trong dung sai, không chứng minh đồng bộ mạng tổng quát.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ trục qua tâm, chiều dương và giới hạn quay một trục; không trình bày mẫu này như bộ giải 3D.
- [ ] Đổi độ/rpm sang radian tại biên và kiểm tra `30 rpm = π rad/s`.
- [ ] Đưa vector vị trí tương đối và lực về cùng hệ tọa độ; ca lực xuyên tâm cho mô men 0.
- [ ] Tính `I` theo đúng hình dạng và đúng trục; từ chối `I <= 0` và số không hữu hạn.
- [ ] Kiểm tra một lần xung chỉ đổi `omega` đúng `J_theta / I`, không nhân thêm `dt` hoặc phát lại theo substep.
- [ ] Chạy mẫu Node.js và đối chiếu cả `omega` lẫn `angle`, không chỉ dòng PASS.
- [ ] Chạy lịch 30/60/144 FPS với cùng tick sự kiện và xác nhận đủ 240 physics tick trong hai giây.
- [ ] Kiểm tra sai số góc bán ẩn giảm một nửa khi giảm `dt` từ `0.1` xuống `0.05 s` với cùng tổng thời gian.
- [ ] Thử quay tự do và damping riêng; không dùng kỳ vọng dừng ngay cho mô hình không có cản.
- [ ] Kiểm tra phanh với vận tốc đầu dương, âm và 0; không để bước vượt 0 gây đảo chiều ngoài thiết kế.
- [ ] Giữ góc tích lũy riêng góc hiển thị; thử đi qua mốc `2π` mà bộ đếm vòng không mất thông tin.
- [ ] Công bố và thử chính sách pause/catch-up trước khi ghép mẫu vào vòng lặp thật; lớp vẽ không sửa trạng thái vật lý.

## 10. Tóm tắt để áp dụng

Chuỗi nguyên nhân của mô hình quay một trục là:

```text
lực + vị trí đặt -> mô men
mô men / mô men quán tính -> gia tốc góc
gia tốc góc + thời gian -> thay đổi vận tốc góc
vận tốc góc + thời gian -> thay đổi góc
```

Bốn phân biệt cần giữ rõ trong mã:

1. **Radian khác độ; góc khác vận tốc góc.**
2. **Mô men lực khác mô men quán tính và mô men động lượng.**
3. **Mô men áp liên tục khác xung mô men chỉ áp một lần.**
4. **Một bước mô phỏng khác một khung hình hiển thị.**

Khi hành vi chưa đúng, bắt đầu bằng trục, đơn vị, hệ tọa độ, thời điểm áp sự kiện và các mốc số nhỏ. Khi hành vi đã đúng, mới điều chỉnh mô men, damping và hỗ trợ điều khiển để đạt cảm giác chơi mong muốn. Một nguyên mẫu tốt không nhất thiết mô phỏng mọi chi tiết của đời thực, nhưng những quy tắc mà nó chọn phải nhất quán, có thể giải thích và có thể kiểm tra.

## Tài liệu tham khảo

- [OpenStax, University Physics Volume 1: Rotational Variables](https://openstax.org/books/university-physics-volume-1/pages/10-1-rotational-variables) — Tra định nghĩa góc, vận tốc góc, gia tốc góc và quan hệ với tốc độ tiếp tuyến trong quay quanh trục cố định.
- [OpenStax: Torque](https://openstax.org/books/university-physics-volume-1/pages/10-6-torque) — Đối chiếu tích có hướng, cánh tay đòn và quy tắc dấu mô men quanh điểm tham chiếu.
- [OpenStax: Calculating Moments of Inertia](https://openstax.org/books/university-physics-volume-1/pages/10-5-calculating-moments-of-inertia) — Tra cách phân bố khối lượng, chọn trục và tính quán tính cho hình dạng lý tưởng.
- [OpenStax: Angular Momentum](https://openstax.org/books/university-physics-volume-1/pages/11-2-angular-momentum) — Tra quan hệ giữa mô men, mô men động lượng và điều kiện dùng bảo toàn mô men động lượng.
- [Box2D: Body API](https://box2d.org/documentation/group__body.html) — Đối chiếu đơn vị vận tốc góc, tọa độ world/local và khác biệt giữa thao tác mô men, xung mô men, đặt vận tốc.
- [Box2D: Simulation](https://box2d.org/documentation/md_simulation.html) — Tra vòng đời mô phỏng, bước thời gian, substep và damping trước khi chuyển nguyên mẫu một trục sang engine.

Các trang Box2D phản ánh tài liệu API đang được công bố; dự án dùng phiên bản khác cần đối chiếu tài liệu tương ứng. Mẫu JavaScript trong bài độc lập với Box2D và không phải mã tích hợp engine.
