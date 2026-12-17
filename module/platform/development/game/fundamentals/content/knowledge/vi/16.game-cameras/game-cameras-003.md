# Camera góc nhìn thứ nhất và góc nhìn thứ ba

> **Trọng tâm bài học:** Xây dựng camera góc nhìn thứ nhất và thứ ba từ cùng một hợp đồng tọa độ, đơn vị đầu vào và ý định quan sát, rồi kiểm chứng chúng bằng nguyên mẫu nhà kính. **Nguyên tắc cốt lõi:** Tách vị trí mong muốn khỏi tư thế đã qua ràng buộc không gian; chuyển chế độ hoặc làm mượt không được che giấu camera xuyên hình học hay ghi đè hướng nhìn của người chơi.

## Mục tiêu học tập

- Phân biệt vị trí mắt, điểm neo quỹ đạo, hướng nhìn và hướng di chuyển.
- Tính camera thứ nhất và thứ ba bằng cùng một cặp yaw–pitch, với quy ước dấu có thể kiểm thử.
- Tách độ dịch chuyển chuột khỏi tốc độ góc của cần analog, không nhân thời gian hai lần.
- Giải thích vì sao một tia kiểm tra tâm camera chưa đủ bảo vệ mặt phẳng cắt gần.
- Xây dựng nguyên mẫu thu ngắn tay đòn khi có vật cản và hồi phục có kiểm soát khi không gian mở lại.
- Thiết kế chuyển chế độ, kiểm thử số học và kiểm thử cảm giác mà không nhầm hai loại bằng chứng.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Một người chơi đang khám phá nhà kính để tìm sáu loại lá. Ở góc nhìn thứ nhất, họ đọc nhãn cây và quan sát các chi tiết ngay trước mắt. Ở góc nhìn thứ ba, họ thấy vị trí cơ thể so với lối đi, bậc thềm và chậu cây. Hai chế độ cùng nhìn một thế giới, nhưng không đưa cho người chơi cùng loại thông tin.

Bài học xây dựng cả hai chế độ từ một hợp đồng tọa độ thống nhất. Ví dụ là trò chơi khám phá không có chiến đấu: đi bộ, xoay đầu, quan sát và đổi góc nhìn. Mục tiêu không phải tìm một bộ thông số “đẹp cho mọi game”, mà hiểu ai sở hữu vị trí, góc nhìn, chuyển động và quyền sửa camera khi gặp vật cản.

Kiến thức cần có: vector ba chiều, cộng/trừ vector, tích vô hướng, lượng giác cơ bản, radian và một vòng cập nhật trò chơi. Không cần biết trước một engine cụ thể. JavaScript trong bài chạy bằng Node.js, không cài thư viện, nhưng chỉ kiểm chứng mô hình toán học; nó chưa dựng khung hình và chưa thay thế bộ vật lý của engine.

Quy ước trong toàn bài: khoảng cách tính bằng mét, thời gian bằng giây, góc nội bộ bằng radian. Các hằng số như chiều cao mắt `1.6 m`, tay đòn `4 m` và giới hạn pitch `80°` là dữ liệu của nguyên mẫu, không phải chuẩn nhân trắc hoặc thiết lập bắt buộc cho sản phẩm.

## 2. Hai góc nhìn là hai hợp đồng trải nghiệm

### 2.1. Góc nhìn thứ nhất: người chơi nhìn từ vị trí của nhân vật

Camera đặt gần vị trí mắt hoặc một điểm nhìn thiết kế của nhân vật. “Gần mắt” là quyết định trình bày, không có nghĩa camera phải chép từng rung động của xương đầu trong hoạt ảnh.

Ưu điểm trong nhà kính:

- Nhãn nhỏ và đồ vật gần chiếm đủ diện tích màn hình để đọc.
- Hướng quan sát phản hồi trực tiếp với thao tác quay đầu.
- Không cần giải quyết việc thân nhân vật che vật ngay trước mặt camera.

Đổi lại, người chơi ít thấy vị trí bàn chân và khoảng hở phía sau. Camera đặt sai độ cao hoặc chuyển động cùng đầu hoạt ảnh quá mạnh có thể gây khó định hướng. Chỉ tăng FOV không tự khắc phục việc người chơi không biết mình đang đứng ở đâu.

### 2.2. Góc nhìn thứ ba: nhìn nhân vật trong bối cảnh

Camera cách nhân vật một đoạn, thường xoay quanh một điểm neo. Người chơi thấy dáng đứng, hướng cơ thể và một phần không gian quanh nhân vật.

Ưu điểm trong nhà kính:

- Dễ đọc khoảng cách tương đối giữa nhân vật và mép bậc thềm.
- Nhìn được hoạt ảnh và trạng thái cơ thể.
- Có thể quay camera quan sát bên cạnh khi nhân vật đang đứng yên.

Đổi lại, camera cần không gian riêng. Nhân vật có thể vừa qua một cửa hẹp trong khi camera còn ở bên kia tường. Tay đòn dài giúp thấy rộng ở sân vườn nhưng gây khó trong phòng nhỏ. Camera thứ ba vì thế không chỉ là camera thứ nhất dịch ra sau bốn mét.

### 2.3. Những thứ không được đánh đồng

| Thành phần | Trách nhiệm | Không nên bị dùng thay cho |
|---|---|---|
| Bộ điều khiển nhân vật | Giải quyết chuyển động, va chạm thân, trọng lực | Camera trình bày |
| Hướng nhìn `yaw/pitch` | Ý định quan sát của người chơi | Góc nghiêng thân vật lý |
| Điểm neo `A` | Vị trí mà rig camera lấy làm mốc | Tâm mọi mesh hoặc xương đầu mặc định |
| Camera thực `C` | Vị trí sau giải ràng buộc không gian | Vị trí mong muốn chưa kiểm tra |
| Hướng cơ thể | Hướng mà nhân vật quay mặt trong hoạt ảnh | Luôn luôn bằng hướng camera |
| Hình chiếu | FOV, tỷ lệ khung hình, near/far | Khoảng cách tay đòn |

Trong nguyên mẫu, cả hai chế độ dùng chung hướng nhìn. Khi giữ phím tiến, nhân vật đi theo yaw của camera trên mặt phẳng ngang. Khi đứng yên và xoay camera thứ ba, thân nhân vật không bắt buộc xoay theo. Đây là một chính sách cụ thể, không phải định nghĩa phổ quát của “third person”. Game khác có thể chọn hướng cơ thể điều khiển chuyển động; khi đó cần viết lại hợp đồng và kiểm thử tương ứng.

## 3. Chốt hệ tọa độ trước khi chốt độ nhạy

### 3.1. Một quy ước có thể tính bằng tay

Dùng hệ trục vuông góc:

- `+Y`: lên trên.
- Khi yaw và pitch đều bằng không, camera nhìn theo `−Z`.
- `+X`: bên phải lúc hướng nhìn bằng không.
- Yaw dương: nhìn từ `−Z` dần sang `+X`.
- Pitch dương: nhìn lên.

Với yaw `ψ` và pitch `θ`, hướng nhìn đơn vị là:

\[
F=(\sin\psi\cos\theta,\ \sin\theta,\ -\cos\psi\cos\theta).
\]

Vector phải nằm ngang:

\[
R=(\cos\psi,\ 0,\ \sin\psi).
\]

Vector lên của camera, với roll bằng không:

\[
U_c=R\times F.
\]

`F`, `R`, `U_c` tạo một cơ sở trực chuẩn trong số học lý tưởng. Camera nghiêng lên thì `U_c` không còn bằng `(0,1,0)`, nhưng đường chân trời không bị xoay roll. Không thể chỉ truyền ba vector tùy ý vào một ma trận rồi hy vọng chúng vẫn vuông góc.

Ba kiểm tra nhanh:

| Yaw | Pitch | Hướng `F` phải thu được |
|---|---|---|
| `0°` | `0°` | `(0,0,−1)` |
| `90°` | `0°` | `(1,0,0)` |
| `0°` | `30°` | `(0,0.5,−√3/2)` |

Các dấu này là quy ước riêng của bộ điều khiển trong bài. Dấu góc xoay Euler của một engine hoặc thứ tự Euler có thể khác. Hãy chuyển đổi ở lớp nối, không sửa ngẫu nhiên công thức đầu vào đến khi “có vẻ đúng”.

### 3.2. Pitch và điểm kỳ dị

Khi nhìn thẳng đứng, hình chiếu ngang của hướng nhìn có độ dài bằng không. Nếu bạn lấy `normalize(F.x,0,F.z)` ở đó để điều khiển đi bộ, kết quả có thể không xác định. Bài giữ pitch trong khoảng `−80°..80°` và tính hướng đi ngang trực tiếp từ yaw, không phụ thuộc pitch.

Giới hạn pitch còn bảo vệ cách xây dựng camera không roll. Một hệ thống cần nhìn qua đỉnh đầu hoặc lộn ngược hoàn toàn sẽ cần chính sách định hướng khác, thường biểu diễn bằng quaternion và một quy tắc “lên” rõ ràng. Đổi kiểu dữ liệu sang quaternion không tự quyết định trải nghiệm ấy.

### 3.3. Hướng đi không mang thành phần nhìn lên

Đặt:

\[
F_h=(\sin\psi,0,-\cos\psi).
\]

Với đầu vào ngang `x` và tiến `z`, vận tốc đi bộ là:

\[
v=s\,(xR+zF_h),
\]

sau khi giới hạn độ dài vector đầu vào không vượt quá `1`. Nếu cả hai phím tiến và phải đều bật mà không giới hạn, tốc độ sẽ thành `s√2`. Độ lớn nhỏ hơn một của cần analog vẫn được giữ; không chuẩn hóa mọi đầu vào khác không thành tốc độ tối đa.

Đây là **vận tốc yêu cầu**, chưa phải vị trí mới. Bộ điều khiển nhân vật tích phân theo thời gian, giải va chạm và trọng lực. Camera không được trực tiếp sửa vị trí chân nhân vật để “giúp” camera tránh tường.

## 4. Đầu vào quan sát: cùng là con số nhưng khác đơn vị

### 4.1. Chuột là độ dịch chuyển, cần analog là tốc độ mong muốn

Với tổng dịch chuyển chuột `Δmx, Δmy` kể từ lần camera tiêu thụ đầu vào gần nhất:

\[
\Delta\psi_{mouse}=k_m\Delta m_x,
\qquad
\Delta\theta_{mouse}=-k_m\Delta m_y.
\]

Ở đây `k_m` có đơn vị radian trên một đơn vị dịch chuyển. Chiều xuống của chuột được quy ước là `Δmy>0`, nên pitch giảm. **Không nhân thêm `dt`** nếu dữ liệu đã là độ dịch chuyển tích lũy. Mỗi sự kiện chỉ được cộng một lần; mỗi lượt tiêu thụ phải xóa bộ tích lũy đúng một lần.

Cần analog cho đầu vào trục không thứ nguyên. Sau dead zone, nó điều khiển tốc độ góc:

\[
\Delta\psi_{stick}=\omega_{max}\,a_x\,dt,
\qquad
\Delta\theta_{stick}=\omega_{max}\,a_y\,dt.
\]

Quy ước của ví dụ: trục nhìn `a_y>0` là nhìn lên; lớp nối thiết bị phải đổi dấu nếu thiết bị báo ngược. Một radian/giây giữ trong một giây phải cho một radian, dù chia thành 30 hay 120 khung hình.

Không cộng hai lần cùng một nguồn, chẳng hạn vừa áp mouse delta ở callback vừa áp lại nó trong `update`. Khi mở menu, mất focus hoặc khóa con trỏ bị nhả, tạm ngừng điều khiển nhìn và xóa delta cũ. Khi trở lại, không phát lại một cú xoay đã tích lũy trong lúc người chơi dùng giao diện.

### 4.2. Dead zone tròn và giới hạn độ lớn

Ví dụ dùng dead zone tròn `0.15`. Với bán kính đầu vào `r`:

- `r≤0.15`: đầu ra bằng không.
- `r>0.15`: giữ hướng, ánh xạ độ lớn sang `(min(r,1)−0.15)/(1−0.15)`.

Điều này tránh góc chéo vượt tốc độ cực đại. Đây là một đường đáp ứng tuyến tính sau dead zone để dễ kiểm chứng; sản phẩm có thể dùng đường cong khác và cần cho phép chỉnh độ nhạy, đảo trục riêng.

### 4.3. Khóa con trỏ không phải quyền chiếm giao diện vô hạn

Trong trình duyệt, Pointer Lock phục vụ chuyển động tương đối và chế độ không hiển thị con trỏ. Phải có cách thoát, xử lý thay đổi trạng thái và lỗi; không coi yêu cầu khóa là luôn thành công. [Đặc tả Pointer Lock của W3C](https://www.w3.org/TR/pointerlock/) là nguồn chính thức cho hợp đồng API; bản được tham khảo là Working Draft, không phải lời đảm bảo mọi trình duyệt hỗ trợ mọi tùy chọn.

Không giả định một đơn vị delta vật lý tương ứng cùng một quãng xoay trên mọi máy. Hãy kiểm thử lớp nối thiết bị, cấu hình trình duyệt và chính sách gia tốc đầu vào mà ứng dụng thực sự hỗ trợ. Lõi toán học dưới đây nhận delta đã chuẩn hóa theo hợp đồng của ứng dụng, không tự xin Pointer Lock.

## 5. Camera thứ nhất: mắt ổn định, thân vẫn có trách nhiệm riêng

### 5.1. Vị trí mắt và hướng nhìn

Gọi `P` là vị trí chân đã được bộ điều khiển nhân vật giải quyết, `h` là chiều cao mắt:

\[
E=P+(0,h,0),\qquad C_{FP}=E.
\]

Hướng camera là `F`. Một điểm dùng cho API kiểu “nhìn về điểm” có thể là `E+F`; không truyền riêng `F` như thể đó là tọa độ thế giới.

Ở cách triển khai bằng cây đối tượng, có thể tách điểm neo chân, xoay yaw, nâng điểm mắt và xoay pitch. Không đặt pitch lên collider nhân vật đi bộ nếu collider được thiết kế đứng thẳng. Cũng không để parent và camera cùng áp yaw một lần nữa; lỗi này thường làm độ nhạy thành gấp đôi hoặc gây xoay vòng khi thân quay theo hướng đi.

### 5.2. Mắt hợp lệ không đồng nghĩa hình ảnh hợp lệ

Collider thân có thể đứng ngoài tường nhưng điểm mắt hoặc mặt phẳng cắt gần vẫn đâm vào tường, nhất là khi điểm mắt lệch tâm hoặc người chơi cúi người. Bộ điều khiển cần kiểm tra cấu hình thân–mắt, khoảng hở đầu và các tư thế được cho phép.

Nếu camera nằm trong đầu mesh của chính nhân vật, mặt trong mesh có thể che toàn bộ hình. Có vài lựa chọn:

- Ẩn riêng phần đầu đối với camera của người sở hữu, nhưng giữ cho camera khác khi cần.
- Dùng mesh trình bày góc nhìn thứ nhất tách khỏi mesh thế giới.
- Thiết kế một cơ thể hiện cục bộ và kiểm tra các tư thế cúi, leo bậc, nhìn xuống.

Không ẩn luôn collider hoặc toàn bộ đối tượng gameplay chỉ để giải quyết render. Trong nhiều người chơi, chính sách hiển thị cục bộ cũng không có nghĩa thay đổi mesh mà mọi người khác thấy.

### 5.3. Đừng bắt camera chép mọi chuyển động hoạt ảnh

Gắn camera trực tiếp vào xương đầu có thể mang cả nhấp nhô bước chân, chuyển động giật của animation và xoay roll không mong muốn. Với game khám phá, có thể lấy vị trí mắt thiết kế ổn định làm nền, thêm hiệu ứng nhỏ có thể tắt sau khi bộ điều khiển cơ bản đã tốt.

Đặt câu hỏi “hiệu ứng này giúp người chơi đọc trạng thái gì?” trước khi thêm head bob, camera shake hoặc thay đổi FOV theo tốc độ. Cho phép tắt các hiệu ứng trang trí, chỉnh độ nhạy và đảo trục là các quyết định hữu ích để kiểm thử trải nghiệm, không phải chứng minh rằng mọi người sẽ thấy thoải mái.

## 6. Camera thứ ba: quỹ đạo mong muốn và vị trí thực

### 6.1. Từ cùng hướng nhìn đến tay đòn

Trong nguyên mẫu, điểm neo quỹ đạo `A` trùng vị trí mắt thiết kế `E`. Khoảng cách mong muốn là `d_desired`:

\[
C_{desired}=A-d_{desired}F.
\]

Với yaw `0°`, pitch `0°`, chân `(0,0,0)`, `h=1.6`, `d=4`, ta có:

- `A=(0,1.6,0)`.
- `F=(0,0,−1)`.
- `C_desired=(0,1.6,4)`.

Camera nhìn về trước theo `F`, tức từ phía sau về phía điểm neo. Pitch dương làm hướng nhìn lên, đồng thời đưa camera quỹ đạo xuống thấp hơn điểm neo. Vì vậy cần kiểm tra va chạm sàn khi đưa vào cảnh thật; giới hạn pitch không thay thế kiểm tra hình học.

Một camera lệch vai có thể thêm `oR` vào vị trí mong muốn. Nhưng lúc ấy hướng từ camera đến điểm neo không còn chính xác là `F`; đường kiểm tra vật cản cũng phải đi theo vector từ `A` đến vị trí camera đã lệch. Không áp công thức tay đòn thẳng của bài cho camera lệch vai rồi chỉ thay tọa độ X cuối cùng.

### 6.2. Tách ba vấn đề dễ bị gọi chung là “camera xuyên”

1. **Camera va vào môi trường:** tâm hoặc vùng gần camera nằm trong vật rắn.
2. **Nhân vật bị che khuất:** camera nằm ở nơi trống nhưng đường nhìn tới nhân vật bị cột, lá cây hoặc cấu kiện che.
3. **Bố cục không đọc được:** không có va chạm, thấy được nhân vật, nhưng nhân vật quá to, quá nhỏ hoặc che chi tiết quan trọng.

Thu ngắn tay đòn là cách hữu ích cho vấn đề thứ nhất và một phần vấn đề thứ hai. Nó không đảm bảo toàn thân luôn hiển thị, không tự chọn bố cục đẹp và không giải quyết mọi loại thực vật bán trong suốt. Mỗi hệ thống cần định nghĩa vật nào chặn camera, vật nào chỉ che tầm nhìn và vật nào có thể làm mờ ở cấp trình bày.

### 6.3. Vì sao chỉ raycast tâm chưa đủ

Một tia có độ dày bằng không. Tia từ `A` đến tâm camera có thể không chạm cột nhưng góc near plane lại nằm trong cột. Dùng một thể tích quét, chẳng hạn hình cầu hoặc hình gần với vùng near plane, giúp mô hình hóa khoảng trống cần thiết.

Với near plane cách tâm `n`, FOV dọc `v`, tỷ lệ khung hình `a=width/height`:

\[
h_n=n\tan(v/2),\quad w_n=a h_n.
\]

Một hình cầu đặt tại tâm camera có bán kính:

\[
r=\sqrt{n^2+h_n^2+w_n^2}
\]

bao được tâm camera và bốn góc near plane trong mô hình pinhole đối xứng này. Nó là một proxy bảo thủ cho vùng đó, không phải một định luật rằng mọi engine phải dùng hình cầu. Với `n=0.1`, `v=60°`, `a=16/9`, bán kính khoảng `0.1545 m`; ví dụ chọn `0.2 m` để có dư địa. Thêm `skin` dọc tay đòn là một lớp đệm khác, không thay cho bán kính.

Nếu tăng FOV, near hoặc tỷ lệ màn hình mà giữ nguyên proxy quá nhỏ, bảo vệ cũ có thể mất hiệu lực. Proxy này cũng không bảo vệ toàn bộ frustum kéo đến far plane; vùng xa bị tường che là hiện tượng che khuất bình thường, không phải toàn bộ vùng nhìn cần ở trong một không gian rỗng.

Godot có ví dụ spring arm dùng phép quét hình, cùng cơ chế lấy hình near plane khi camera là con trực tiếp và không chỉ định hình thay thế. Cấu trúc cây vì vậy có ý nghĩa thực tế, không chỉ làm gọn Inspector. Xem [hướng dẫn spring arm chính thức](https://docs.godotengine.org/en/stable/tutorials/3d/spring_arm.html); kiểm tra phiên bản engine đang dùng trước khi dựa vào hành vi đó.

### 6.4. Thu ngắn ngay, nới ra có tốc độ

Gọi `t_hit` là khoảng cách tâm hình cầu có thể đi dọc tay đòn trước va chạm đầu tiên, `m` là skin:

\[
d_{limit}=\begin{cases}
\max(0,t_{hit}-m), & \text{có va chạm},\\
d_{desired}, & \text{không va chạm}.
\end{cases}
\]

Nếu khoảng cách khung trước vượt `d_limit`, phải đưa khoảng cách vào vùng hợp lệ ngay. Nếu chỉ lerp chậm vào trong, camera có thể ở phía sau tường thêm nhiều khung hình. Khi không gian mở, hồi phục dần:

\[
d_{next}=d_{limit}+(d_{prev}-d_{limit})e^{-\lambda dt},
\]

nhưng chỉ áp công thức hồi phục khi `d_prev≤d_limit`. Nếu `d_prev>d_limit`, chọn `d_next=d_limit`.

Đây là lọc khoảng cách, không phải một mô phỏng lò xo vật lý. Với đích không đổi, nó có tính chất chia bước thời gian tiện kiểm thử. Khi điểm neo, góc nhìn hoặc vật cản thay đổi giữa các bước, không nên tuyên bố toàn bộ camera độc lập tuyệt đối với lịch khung hình.

Không ép một `d_min` “đẹp” nếu không gian chỉ cho phép khoảng cách nhỏ hơn. Khi camera quá gần, chọn chính sách trình bày như làm mờ thân cục bộ, chuyển có kiểm soát sang góc nhìn thứ nhất hoặc đổi bố cục. Va chạm là ràng buộc; khoảng cách đẹp chỉ là ưu tiên.

### 6.5. Đầu đoạn quét đang nằm trong vật cản

Nếu hình cầu ở điểm neo đã chồng lên vật rắn, bài toán “đi được bao xa từ điểm neo hợp lệ” không còn đúng. Ví dụ trả lỗi có nhãn `ANCHOR_OVERLAP`, không bịa một vị trí an toàn.

Trong engine thật, cần kiểm tra overlap, phân lớp va chạm, loại collider của chính nhân vật khỏi truy vấn phù hợp và định nghĩa cách phục hồi khi cửa đóng vào camera, dịch chuyển tức thời hoặc tải cảnh. “Giữ vị trí an toàn khung trước” chỉ dùng được nếu vị trí đó vẫn còn hợp lệ trong thế giới hiện tại.

### 6.6. An toàn ở từng khung chưa bảo vệ cả đường chuyển động

Phép quét từ `A` tới camera của bài kiểm tra tay đòn ở **tư thế hiện tại**. Nếu người chơi xoay rất nhanh quanh một góc tường, hai vị trí camera hợp lệ có thể được nối bằng một đoạn đi xuyên tường. Khi cần camera chuyển động liên tục không xuyên hình học, engine còn phải kiểm tra đường từ camera thực trước đó đến ứng viên mới, hoặc dùng bộ giải camera chuyên dụng với bước con và phép quét thích hợp.

Tương tự, một vật cản chuyển động nhanh có thể đi qua camera giữa hai lần truy vấn. Bộ số học tĩnh dưới đây không giải quyết va chạm liên tục giữa hai vật cùng chuyển động. Nêu giới hạn này ngay trong hợp đồng sẽ hữu ích hơn việc gọi vài phép assert là “đã hoàn thiện camera sản phẩm”.

## 7. Đổi góc nhìn mà không đổi ý định của người chơi

### 7.1. Lưu trạng thái theo ý nghĩa

Giữ tách biệt:

- `lookYaw`, `lookPitch`: ý định quan sát, dùng chung hai chế độ.
- `bodyYaw`: hướng thân, thuộc bộ điều khiển/hoạt ảnh.
- `desiredDistance`: khoảng cách quỹ đạo người dùng hoặc thiết kế mong muốn.
- `actualDistance`: kết quả bộ giải không gian và hồi phục.
- `mode`: góc nhìn thứ nhất hoặc thứ ba.
- Các tùy chọn đầu vào và trình bày.

Đổi chế độ không nên lấy góc hiện tại của mesh thân để ghi đè hướng nhìn, trừ khi thiết kế thật sự yêu cầu quay lại phía trước. Cũng không nên lưu `actualDistance` đang bị tường ép làm khoảng cách mong muốn mới; ra khỏi phòng hẹp, camera sẽ không tự trở về cấu hình ngoài trời.

### 7.2. Bảo toàn hướng khác bảo toàn mọi pixel

Trong mô hình tâm tay đòn, chuyển tức thời giữa `E` và `E−dF` giữ nguyên hướng `F`, nhưng vị trí thay đổi nên phối cảnh và các vật bị che thay đổi. Bảo toàn yaw–pitch không bảo toàn toàn bộ hình ảnh. Các vật rất gần sẽ dịch chuyển mạnh tương đối trên màn hình.

Đừng đổi cùng lúc vị trí, FOV, độ nhạy và hướng thân nếu muốn biết nguyên nhân gây khó chịu. Bắt đầu bằng chuyển tức thời có chủ ý hoặc một chuyển tiếp ngắn dễ tắt. Khi thêm blend vị trí, mọi ứng viên trung gian vẫn phải được kiểm tra va chạm. Lerp hai điểm hợp lệ qua tường không trở thành hợp lệ chỉ vì hai đầu không chồng lấn.

Nếu blend quaternion, dùng đường quay phù hợp và xử lý dấu quaternion; nếu blend yaw, dùng hiệu góc ngắn nhất quanh ranh giới `−π/π`, không nội suy số thô từ `179°` đến `−179°` qua `0°`. Đây là logic trình bày bổ sung, không nằm trong mã quỹ đạo tối thiểu dưới đây.

### 7.3. Teleport, pause và cảnh mới

Dịch chuyển tức thời nên đặt lại bộ lọc khoảng cách và trạng thái nội suy dựa trên điểm neo mới. Không kéo camera từ phòng cũ qua cả bản đồ. Lần đầu vào cảnh, chưa có khoảng cách trước đó thì khởi tạo từ kết quả không gian hợp lệ, không đọc một giá trị chưa khởi tạo.

Sau khi mất focus lâu, không dùng một `dt` khổng lồ để phát lại mọi biến động đầu vào. Vòng game phải quyết định cách bắt kịp mô phỏng, xóa delta không còn hợp lệ và đặt lại trạng thái trình bày cần thiết. Mã nhận thời gian hữu hạn không âm; đó chỉ là kiểm tra miền, không thay cho chính sách vòng đời ứng dụng.

## 8. Ví dụ hoàn chỉnh: lõi camera của nhà kính

### 8.1. Dữ kiện và đầu ra mong đợi

Nhân vật có chân `(0,0,0)`, mắt cao `1.6 m`, yaw–pitch ban đầu bằng không. Camera thứ ba muốn cách mắt `4 m`. Một chậu cây được mô hình hóa **cho bài toán thử** bằng hình cầu tâm `(0,1.6,2.5)`, bán kính `0.5 m`. Proxy camera có bán kính `0.2 m`, skin `0.05 m`, tốc độ hồi phục `λ=8 s⁻¹`.

Đầu ra cần tính:

1. Tư thế camera thứ nhất và tư thế thứ ba khi không có vật cản.
2. Khoảng cách thực khi chậu cây nằm trên tay đòn.
3. Khoảng cách sau `0.25 s` khi bỏ chậu cây ra khỏi truy vấn.
4. Kết quả có nhãn lỗi nếu điểm neo đã nằm trong một vật cản.

Trong ca thẳng trục, bán kính mở rộng là `0.5+0.2=0.7 m`. Va chạm đầu tiên tại `2.5−0.7=1.8 m`. Trừ skin, khoảng cách thực phải là `1.75 m`, không phải `4 m`, cũng không phải `2 m` từ ray tâm không có độ dày.

Sau khi bỏ vật cản:

\[
d=4+(1.75-4)e^{-8\times0.25}\approx3.6955\,m.
\]

Không gian đã cho phép `4 m`, nhưng camera đang hồi phục tới đó. Đây là khác biệt giữa `limit` và `actual`, không phải phép quét bị sai.

### 8.2. Vì sao chọn cấu trúc này

- **Một hướng nhìn chung:** đổi chế độ không cần ánh xạ lại ý định quay đầu; dễ kiểm chứng dấu.
- **Hướng đi từ yaw:** nhìn lên không làm nhân vật bay và không làm tốc độ đi giảm theo cosine pitch.
- **Tách tính toán khỏi engine:** chạy kiểm thử số học không cần GPU; lớp nối vẫn phải được kiểm thử riêng.
- **Thể tích camera riêng:** cho thấy khác biệt giữa tia tâm và vùng gần camera mà không viết lại toàn bộ bộ vật lý.
- **Lỗi overlap được trả rõ:** không ngầm coi đầu vào không hợp lệ là một tư thế đã giải xong.

### 8.3. Mã JavaScript tự chứa

Lưu nguyên khối vào `camera-core.js` rồi chạy `node camera-core.js`. Mã không xin khóa con trỏ, không dựng mesh và không điều khiển vật thật. Các vật cản trong phần quét chỉ là hình cầu đứng yên, mô tả không gian đồ chơi. Không dùng hàm này để thay truy vấn capsule, convex hoặc mesh trong engine.

```javascript
"use strict";

const PI = Math.PI;
const TAU = 2 * PI;
const DEG = PI / 180;
const CFG = Object.freeze({
  eyeHeight: 1.6,
  desiredDistance: 4,
  proxyRadius: 0.2,
  skin: 0.05,
  recoveryRate: 8,
  crampedDistance: 0.6
});

function finite(x, name) {
  if (!Number.isFinite(x)) throw new Error(`${name}: finite number required`);
  return x;
}
function nonnegative(x, name) {
  finite(x, name);
  if (x < 0) throw new Error(`${name}: must be nonnegative`);
  return x;
}
function positive(x, name) {
  finite(x, name);
  if (x <= 0) throw new Error(`${name}: must be positive`);
  return x;
}
function vector(v, n, name) {
  if (!Array.isArray(v) || v.length !== n) throw new Error(`${name}: size ${n}`);
  v.forEach((x, i) => finite(x, `${name}[${i}]`));
  return v;
}
const add = (a, b) => a.map((v, i) => v + b[i]);
const sub = (a, b) => a.map((v, i) => v - b[i]);
const scale = (a, k) => a.map(v => v * k);
const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
const length = a => Math.hypot(...a);
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
function cross(a, b) {
  return [a[1]*b[2] - a[2]*b[1],
          a[2]*b[0] - a[0]*b[2],
          a[0]*b[1] - a[1]*b[0]];
}
function wrapAngle(a) {
  finite(a, "angle");
  return ((a + PI) % TAU + TAU) % TAU - PI;
}
function validateLook(look) {
  if (!look || typeof look !== "object") throw new Error("look required");
  finite(look.yaw, "yaw");
  finite(look.pitch, "pitch");
  if (Math.abs(look.pitch) > 80 * DEG + 1e-12) throw new Error("pitch outside contract");
}
function basis(look) {
  validateLook(look);
  const {yaw, pitch} = look;
  const f = [Math.sin(yaw) * Math.cos(pitch),
             Math.sin(pitch),
             -Math.cos(yaw) * Math.cos(pitch)];
  const r = [Math.cos(yaw), 0, Math.sin(yaw)];
  return {f, r, u: cross(r, f)};
}
function stickAfterDeadZone(raw, dead = 0.15) {
  vector(raw, 2, "stick");
  finite(dead, "dead zone");
  if (dead < 0 || dead >= 1) throw new Error("dead zone outside [0,1)");
  const r = length(raw);
  if (r <= dead || r === 0) return [0, 0];
  const amount = (Math.min(r, 1) - dead) / (1 - dead);
  return scale(raw, amount / r);
}
function changeLook(look, mouseDelta, stickRaw, dt) {
  validateLook(look);
  vector(mouseDelta, 2, "mouse delta");
  nonnegative(dt, "dt");
  const stick = stickAfterDeadZone(stickRaw);
  const mouseSensitivity = 0.002; // rad / application delta unit
  const maxStickRate = 2;        // rad / second
  return {
    yaw: wrapAngle(look.yaw + mouseDelta[0] * mouseSensitivity
                   + stick[0] * maxStickRate * dt),
    pitch: clamp(look.pitch - mouseDelta[1] * mouseSensitivity
                 + stick[1] * maxStickRate * dt,
                 -80 * DEG, 80 * DEG)
  };
}
function walkVelocity(yaw, axes, speed) {
  finite(yaw, "movement yaw");
  vector(axes, 2, "walk axes"); // right, forward
  nonnegative(speed, "walk speed");
  const n = Math.max(1, length(axes));
  const x = axes[0] / n;
  const z = axes[1] / n;
  const r = [Math.cos(yaw), 0, Math.sin(yaw)];
  const f = [Math.sin(yaw), 0, -Math.cos(yaw)];
  return scale(add(scale(r, x), scale(f, z)), speed);
}
function eyePosition(foot) {
  vector(foot, 3, "foot");
  return add(foot, [0, CFG.eyeHeight, 0]);
}
function firstPersonPose(foot, look) {
  const {f, u} = basis(look);
  return {ok: true, mode: "first", position: eyePosition(foot), forward: f, up: u};
}
function enclosingNearRadius(near, verticalFov, aspect) {
  positive(near, "near");
  positive(aspect, "aspect");
  positive(verticalFov, "vertical FOV");
  if (verticalFov >= PI) throw new Error("vertical FOV must be less than pi");
  const halfH = near * Math.tan(verticalFov / 2);
  return Math.hypot(near, halfH, aspect * halfH);
}

// Sweep a camera sphere along one straight boom against static sphere obstacles.
// Direction is unit length. This is NOT a general engine physics query.
function sweepSphereBoom(anchor, direction, maxDistance, radius, obstacles) {
  vector(anchor, 3, "anchor");
  vector(direction, 3, "direction");
  nonnegative(maxDistance, "max distance");
  nonnegative(radius, "proxy radius"); // zero is allowed for the ray comparison test
  if (Math.abs(length(direction) - 1) > 1e-8) throw new Error("unit direction required");
  if (!Array.isArray(obstacles)) throw new Error("obstacle array required");
  for (const o of obstacles) {
    if (!o || typeof o.id !== "string") throw new Error("obstacle id required");
    vector(o.center, 3, "obstacle center");
    positive(o.radius, "obstacle radius");
  }
  let closest = maxDistance;
  let hitId = null;
  for (const o of obstacles) {
    const q = sub(anchor, o.center);
    const expanded = o.radius + radius;
    const c = dot(q, q) - expanded * expanded;
    if (c <= 0) return {initialOverlap: true, hitId: o.id, distance: 0};
    const b = dot(q, direction);
    const discriminant = b*b - c;
    if (discriminant < 0) continue;
    const entry = -b - Math.sqrt(discriminant);
    if (entry >= 0 && entry <= closest) {
      closest = entry;
      hitId = o.id;
    }
  }
  return {initialOverlap: false, hitId, distance: closest};
}
function thirdPersonPose(foot, look, previousDistance, dt, obstacles) {
  nonnegative(previousDistance, "previous distance");
  nonnegative(dt, "dt");
  const anchor = eyePosition(foot);
  const {f, u} = basis(look);
  const hit = sweepSphereBoom(anchor, scale(f, -1), CFG.desiredDistance,
                              CFG.proxyRadius, obstacles);
  if (hit.initialOverlap) {
    return {ok: false, reason: "ANCHOR_OVERLAP", hitId: hit.hitId};
  }
  const limit = hit.hitId === null ? CFG.desiredDistance
    : Math.max(0, hit.distance - CFG.skin);
  const distance = previousDistance > limit ? limit
    : limit + (previousDistance - limit) * Math.exp(-CFG.recoveryRate * dt);
  return {
    ok: true, mode: "third", position: add(anchor, scale(f, -distance)),
    forward: f, up: u, distance, limit, hitId: hit.hitId,
    cramped: distance < CFG.crampedDistance
  };
}

// Deterministic tests: fail loudly, never silently log a failed assertion.
let checks = 0;
function check(condition, label) {
  checks += 1;
  if (!condition) throw new Error(`FAIL: ${label}`);
}
function near(actual, expected, label, eps = 1e-9) {
  check(Number.isFinite(actual) && Math.abs(actual - expected) <= eps, label);
}
function vectorNear(actual, expected, label) {
  actual.forEach((v, i) => near(v, expected[i], `${label}[${i}]`));
}
function mustThrow(fn, label) {
  let threw = false;
  try { fn(); } catch (_) { threw = true; }
  check(threw, label);
}
const zeroLook = {yaw: 0, pitch: 0};
vectorNear(basis(zeroLook).f, [0, 0, -1], "forward at zero");
vectorNear(basis({yaw: PI/2, pitch: 0}).f, [1, 0, 0], "right yaw");
vectorNear(basis({yaw: 0, pitch: PI/6}).f, [0, 0.5, -Math.sqrt(3)/2], "up pitch");
for (let yi = -6; yi <= 6; yi++) {
  for (let pi = -4; pi <= 4; pi++) {
    const {f, r, u} = basis({yaw: yi*PI/6, pitch: pi*PI/9});
    near(length(f), 1, "unit f"); near(length(r), 1, "unit r"); near(length(u), 1, "unit u");
    near(dot(f, r), 0, "f perpendicular r");
    near(dot(f, u), 0, "f perpendicular u");
    near(dot(r, u), 0, "r perpendicular u");
  }
}
const mouse30 = changeLook(zeroLook, [100, -50], [0,0], 1/30);
const mouse120 = changeLook(zeroLook, [100, -50], [0,0], 1/120);
near(mouse30.yaw, 0.2, "mouse yaw"); near(mouse30.pitch, 0.1, "mouse pitch");
near(mouse30.yaw, mouse120.yaw, "mouse does not multiply dt");
near(mouse30.pitch, mouse120.pitch, "mouse pitch does not multiply dt");
function integrateStick(frames) {
  let look = {yaw: 0, pitch: 0};
  for (let i = 0; i < frames; i++) look = changeLook(look, [0,0], [1,0], 1/frames);
  return look;
}
near(integrateStick(30).yaw, 2, "30 step stick one second");
near(integrateStick(120).yaw, 2, "120 step stick one second");
vectorNear(stickAfterDeadZone([0.1,0.1]), [0,0], "inside circular dead zone");
near(length(stickAfterDeadZone([1,1])), 1, "diagonal stick bounded");
near(changeLook(zeroLook, [0,-10000], [0,0], 0).pitch, 80*DEG, "pitch clamp");
near(wrapAngle(181*DEG), -179*DEG, "yaw wrap");
near(length(walkVelocity(0, [1,1], 3)), 3, "diagonal walk bounded");
vectorNear(walkVelocity(PI/2, [0,1], 3), [3,0,0], "yaw relative forward");
near(length(walkVelocity(0, [0,0.25], 4)), 1, "analog walk magnitude retained");
vectorNear(firstPersonPose([0,0,0], zeroLook).position, [0,1.6,0], "first eye");
const open = thirdPersonPose([0,0,0], zeroLook, 4, 1/60, []);
vectorNear(open.position, [0,1.6,4], "third open");
const pot = [{id:"pot", center:[0,1.6,2.5], radius:0.5}];
const blocked = thirdPersonPose([0,0,0], zeroLook, 4, 1/60, pot);
check(blocked.ok && blocked.hitId === "pot", "pot hit");
near(blocked.distance, 1.75, "immediate contraction");
const blockedAtZeroDt = thirdPersonPose([0,0,0], zeroLook, 4, 0, pot);
near(blockedAtZeroDt.distance, 1.75, "constraint even with zero dt");
const recovered = thirdPersonPose([0,0,0], zeroLook, blocked.distance, 0.25, []);
near(recovered.distance, 4 - 2.25*Math.exp(-2), "exponential recovery");
const half = thirdPersonPose([0,0,0], zeroLook, blocked.distance, 0.125, []);
const twoHalves = thirdPersonPose([0,0,0], zeroLook, half.distance, 0.125, []);
near(twoHalves.distance, recovered.distance, "fixed destination split timestep");
const side = [{id:"side", center:[0.65,1.6,2.5], radius:0.5}];
const thinRay = sweepSphereBoom([0,1.6,0], [0,0,1], 4, 0, side);
const thick = sweepSphereBoom([0,1.6,0], [0,0,1], 4, 0.2, side);
check(thinRay.hitId === null, "center ray misses side pot");
check(thick.hitId === "side", "sphere proxy catches side pot");
near(thick.distance, 2.5 - Math.sqrt(0.7**2 - 0.65**2), "side contact");
const overlap = thirdPersonPose([0,0,0], zeroLook, 4, 1/60,
  [{id:"invalid-start", center:[0,1.6,0], radius:0.1}]);
check(!overlap.ok && overlap.reason === "ANCHOR_OVERLAP", "overlap fails explicitly");
const cramped = thirdPersonPose([0,0,0], zeroLook, 4, 1/60,
  [{id:"near-pot", center:[0,1.6,1], radius:0.5}]);
near(cramped.distance, 0.25, "do not force aesthetic minimum through obstacle");
check(cramped.cramped, "presentation receives cramped flag");
const behind = sweepSphereBoom([0,1.6,0], [0,0,1], 4, 0.2,
  [{id:"front-of-avatar", center:[0,1.6,-3], radius:0.5}]);
check(behind.hitId === null, "obstacle behind sweep direction ignored");
const twoPots = [...pot, {id:"far-pot", center:[0,1.6,3.8], radius:0.2}];
check(thirdPersonPose([0,0,0], zeroLook, 4, 0.1, twoPots).hitId === "pot", "nearest hit");
const radius = enclosingNearRadius(0.1, 60*DEG, 16/9);
check(radius > 0.154 && radius < 0.155, "near radius expected range");
check(CFG.proxyRadius > radius, "configured proxy encloses selected near plane");
mustThrow(() => changeLook(zeroLook, [NaN,0], [0,0], 0.1), "reject NaN mouse");
mustThrow(() => thirdPersonPose([0,0,0], zeroLook, 4, -1, []), "reject negative dt");
mustThrow(() => basis({yaw:0,pitch:PI/2}), "reject invalid pitch");
mustThrow(() => enclosingNearRadius(0, 60*DEG, 16/9), "reject zero perspective near");
mustThrow(() => sweepSphereBoom([0,0,0], [0,0,2], 4, 0.2, []), "reject nonunit direction");
console.log(`OK: ${checks} checks`);
console.log(`Blocked distance: ${blocked.distance.toFixed(4)} m`);
console.log(`Recovered after 0.25 s: ${recovered.distance.toFixed(4)} m`);
```

Khi chạy nguyên khối, ba dòng kết quả phải lần lượt là `OK: 753 checks`, `Blocked distance: 1.7500 m` và `Recovered after 0.25 s: 3.6955 m`. Một assert sai phải dừng chương trình bằng lỗi, không chỉ in một lời cảnh báo.

Mã chủ động coi tiếp xúc ở đầu đoạn quét là overlap để hợp đồng thận trọng, và coi tiếp xúc tiếp tuyến phía trước là một hit. Các giá trị rất lớn, tọa độ thế giới xa gốc và sai số số thực trong cảnh thật cần chiến lược độ chính xác của engine; một ngưỡng `1e-9` trong kiểm thử đơn vị không phải một skin vật lý hợp lý cho mọi tỷ lệ thế giới.

### 8.4. Đọc thuật toán quét thay vì chép mù

Với hình cầu vật cản tâm `O`, bán kính `r_o`, camera bán kính `r_c`, mở rộng vật cản thành bán kính `R=r_o+r_c` rồi coi tâm camera là điểm di chuyển. Gọi `q=A−O`, hướng tay đòn đơn vị `D=−F`, tham số khoảng cách `t`:

\[
\|q+tD\|^2=R^2.
\]

Vì `D` đơn vị, phương trình thành:

\[
t^2+2bt+c=0,\quad b=q\cdot D,\quad c=q\cdot q-R^2.
\]

Nếu `c≤0`, đầu đoạn đã chồng lấn hoặc tiếp xúc. Nếu biệt thức `b²−c<0`, không cắt mặt cầu. Nếu nghiệm vào `−b−√(b²−c)` nằm trong đoạn `[0,d_desired]`, lấy hit gần nhất. Đó là toàn bộ phạm vi hình học của hàm; nó không hiểu khối hộp, tam giác hai mặt, lớp va chạm hoặc vật cản động.

Ở góc lệch ngang của bài thử, một chậu tâm X bằng `0.65 m`, bán kính `0.5 m` không chạm tia tâm X bằng không. Sau mở rộng thành `0.7 m`, nó lại chặn proxy camera. Bài kiểm thử ấy phân biệt được hai thuật toán chứ không chỉ kiểm thử hai tên hàm.

### 8.5. Những điều bộ thử này đã và chưa chứng minh

Bộ thử kiểm tra hướng và cơ sở trực chuẩn trên nhiều yaw–pitch, đơn vị đầu vào, giới hạn tốc độ chéo, công thức quỹ đạo, hit gần nhất, thu ngắn tức thời, hồi phục với đích tĩnh, overlap và vài đầu vào lỗi. Nó cũng kiểm tra một cấu hình FOV–near cụ thể có proxy đủ lớn.

Bộ thử **chưa** chứng minh camera không xuyên trong một cảnh engine bất kỳ; chưa vẽ near plane, chưa chạy shader, chưa xác minh mesh đầu bị ẩn đúng, chưa đo độ trễ chuột, chưa đo hiệu năng truy vấn, chưa kiểm tra đường di chuyển qua nhiều khung và chưa đánh giá sự thoải mái của người chơi. Những việc ấy thuộc các bước tích hợp và chơi thử bên dưới.

## 9. Đưa lõi vào engine mà không thay đổi ý nghĩa

### 9.1. Đường dữ liệu và thứ tự sở hữu

```mermaid
flowchart TD
  I["Chuột hoặc cần nhìn"] --> L["Tích lũy và tiêu thụ đầu vào một lần"]
  L --> Y["Yaw và pitch theo hợp đồng"]
  Y --> M["Hướng đi ngang từ yaw"]
  M --> B["Bộ điều khiển giải chuyển động thân"]
  B --> P["Vị trí nhân vật dùng để trình bày"]
  P --> A["Điểm mắt hoặc neo camera"]
  Y --> D["Tư thế camera mong muốn"]
  A --> D
  D --> S["Truy vấn hình học và giải ràng buộc"]
  S --> C["Tư thế camera thực và cờ quá gần"]
  C --> V["Render với chính sách mesh và FOV"]
```

Sơ đồ mô tả phụ thuộc, không bắt buộc mọi engine chạy tất cả ô trong cùng một callback. Điều quan trọng là camera không đọc nửa trạng thái nhân vật cũ, nửa trạng thái mới. Nếu nhân vật chạy ở physics tick và render ở tần số khác, hãy quyết định camera theo trạng thái mô phỏng hay trạng thái nội suy trình bày, rồi nhất quán với truy vấn không gian.

Nếu camera nhìn một điểm neo chỉ nhảy ở physics tick nhưng bản thân camera cập nhật mỗi render frame, việc tăng tần số camera không tự làm điểm neo mượt. Godot thảo luận riêng về camera và vị trí đối tượng đã nội suy trong [Advanced physics interpolation](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/advanced_physics_interpolation.html). Không sao chép cấu hình nội suy của một phiên bản sang phiên bản khác mà bỏ qua hành vi truyền transform từ parent.

### 9.2. Tư thế thế giới và tư thế local

Đầu ra của mã là tọa độ **thế giới**. Nếu camera là con của một đối tượng đã xoay, gán trực tiếp tọa độ ấy vào thuộc tính vị trí local sẽ xoay hoặc dịch nó thêm một lần. Hai cách hợp lệ:

1. Dùng API gán world transform, hiểu rõ parent của camera.
2. Chuyển world pose sang local pose bằng nghịch đảo transform parent trước khi gán.

Tránh scale không đều trong cây rig nếu chưa kiểm chứng toàn bộ API định hướng và va chạm. Trong Three.js, `Object3D.position` là vị trí local, còn `lookAt` nhận điểm thế giới và có giới hạn đối với parent scale không đều. Xem [Object3D chính thức](https://threejs.org/docs/pages/Object3D.html); đừng suy rằng một ví dụ không parent sẽ hoạt động nguyên xi trong mọi cây scene.

### 9.3. Ánh xạ truy vấn và layer

Thay `sweepSphereBoom` bằng truy vấn hình thích hợp của engine, nhưng giữ nguyên nghĩa đầu ra:

- Đầu vào bắt đầu ở đâu, hình gì, hướng nào, dài bao nhiêu?
- Khoảng cách trả về là khoảng cách tâm hình, phân số đoạn hay vị trí tiếp xúc bề mặt?
- Skin đã được API trừ chưa? Không trừ hai lần vô thức.
- Khi đầu hình đã chồng lấn, API trả gì và xử lý bằng nhánh nào?
- Mask có bao gồm tường, sàn và cửa di động không?
- Collider bản thân có được loại trừ đúng không?

Tên `SpringArm3D` không miễn trách nhiệm cấu hình. API Godot có `collision_mask`, `margin` và danh sách đối tượng loại trừ; đó là các điểm cần kiểm chứng khi nối vào nhân vật. [Tài liệu SpringArm3D](https://docs.godotengine.org/en/stable/classes/class_springarm3d.html) mô tả các thuộc tính đó. Nguyên mẫu không gọi API này và không tuyên bố đã kiểm thử Godot.

### 9.4. FOV và tỷ lệ màn hình

Hai camera cùng hướng và vị trí nhưng khác FOV vẫn cho khung hình khác. Khoảng cách `4 m` không phải một mức “zoom” độc lập với FOV. Khi so sánh góc nhìn, bắt đầu bằng cùng hình chiếu rồi thay từng biến.

Trong mô hình đối xứng, FOV ngang `h_f` và dọc `v_f` liên hệ:

\[
\tan(h_f/2)=a\tan(v_f/2).
\]

Không gán cùng một số độ cho FOV ngang và dọc rồi mong khung hình giống nhau ở `16:9`. Khi đổi kích thước viewport, cập nhật aspect, phép chiếu và hình va chạm liên quan nếu cần. Kiểm tra cả màn hình hẹp, ultrawide và vùng chơi bị UI chiếm diện tích.

Three.js định nghĩa `PerspectiveCamera.fov` là FOV dọc theo độ, trong khi phần toán học ở bài dùng radian. [Tài liệu PerspectiveCamera](https://threejs.org/docs/pages/PerspectiveCamera.html) cũng quy định miền của near/far. Với Godot, cách giữ FOV theo trục còn liên quan `keep_aspect`; xem [Camera3D](https://docs.godotengine.org/en/stable/classes/class_camera3d.html). Tên trường giống nhau không đủ để bỏ qua đơn vị và chính sách trục.

## 10. Kiểm thử tích hợp và chơi thử có đối chứng

### 10.1. Những cảnh cần dựng

Dựng các cảnh nhỏ trước khi đánh giá trên cả màn chơi:

| Cảnh | Thao tác | Điều phải quan sát |
|---|---|---|
| Sàn rộng có lưới trục | Nhìn bốn hướng, đi tiến/phải | Dấu yaw, tốc độ chéo, pitch không kéo nhân vật lên |
| Tường phẳng sau nhân vật | Đi lùi sát tường | Camera thu ngắn trước khi near plane xuyên |
| Cột lệch tâm tay đòn | Quay chậm và nhanh | Tia tâm có thể thoáng nhưng thể tích cần bị chặn |
| Góc tường chữ L | Xoay quanh góc | Kiểm tra cả đường từ camera cũ đến camera mới |
| Cửa di động | Đóng cửa khi camera gần | Overlap và phục hồi không sinh pose giả |
| Bậc thềm | Đi lên/xuống ở hai tần số render | Điểm neo và camera có dùng cùng trạng thái trình bày |
| Phòng rất hẹp | Bật thứ ba, xoay và đổi chế độ | Không ép khoảng cách tối thiểu xuyên hình; mesh thân xử lý rõ |
| Điểm dịch chuyển | Teleport giữa hai phòng | Không kéo camera từ phòng cũ qua bản đồ |

Bật hình debug của tâm camera, near plane, proxy, điểm neo, tay đòn mong muốn, tay đòn thực và hit gần nhất. Nếu không vẽ những thứ này, nhiều lỗi dấu hoặc sai layer sẽ bị hiểu nhầm là “cảm giác smoothing chưa đủ”.

### 10.2. Tách biến khi tìm cảm giác

Giữ nguyên lộ trình và thiết bị đầu vào. Thử một biến mỗi lượt: độ nhạy, chiều cao mắt, FOV, khoảng cách, tốc độ hồi phục hoặc độ trễ bám điểm neo. Không trộn tất cả vào một preset rồi hỏi preset nào “mượt hơn”.

Có thể ghi:

- Số lần camera chuyển từ thoáng sang bị ép trong cùng lộ trình.
- Thời gian và quãng đường phục hồi sau vật cản.
- Tỷ lệ khung hình nhân vật bị che ngoài chủ ý.
- Thời gian phản hồi từ đầu vào đến ảnh trên thiết bị thử, nếu có phương pháp đo phù hợp.
- Báo cáo khó đọc không gian, mất phương hướng hoặc khó chịu của người thử.

Số liệu camera không thay thế phản hồi con người; phản hồi một người cũng không chứng minh mọi cấu hình an toàn hay phù hợp. Nếu người thử thấy khó chịu, cho phép dừng và giảm hiệu ứng, không yêu cầu họ cố vượt qua để hoàn thành lượt đo.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm tra | Cách kiểm tra hoặc sửa cụ thể |
|---|---|---|
| FPS cao thì chuột quay chậm hơn | Mouse delta bị nhân thêm `dt` | Phát cùng tổng delta ở 30/120 lần tiêu thụ; tổng góc phải bằng nhau |
| Cần analog quay nhanh hơn ở FPS cao | Cộng góc cố định mỗi khung | Dùng tốc độ rad/s nhân giây; kiểm thử giữ cần một giây |
| Nhìn lên thì đi chậm hoặc bay | Dùng trực tiếp `F` ba chiều cho đi bộ | Tính `F_h` từ yaw và giữ Y bằng không trước bộ điều khiển |
| Đi chéo nhanh hơn đi thẳng | Không giới hạn vector đầu vào | Giới hạn độ lớn ở một nhưng giữ analog dưới một |
| Camera quay gấp đôi khi thân quay | Parent và camera cùng áp yaw | Kiểm tra world forward ở yaw `0°/90°`; chỉ một lớp sở hữu góc |
| Tâm camera không xuyên mà góc ảnh vẫn xuyên | Dùng ray tâm hoặc proxy nhỏ | Vẽ near plane và sweep một thể tích đủ cho hình chiếu đang dùng |
| Camera “mắc trong tường” vài khung sau va chạm | Làm mượt cả nhánh thu ngắn | Áp giới hạn vào trong ngay; chỉ làm mượt nhánh hồi phục |
| Ra khỏi phòng mà camera không nới lại | Ghi đè khoảng cách mong muốn bằng khoảng cách thực | Lưu `desiredDistance` và `actualDistance` riêng |
| Camera cứ co vào thân dù không có tường | Truy vấn trúng collider của chính nhân vật | Kiểm tra mask, excluded objects và hiển thị hit ID |
| Đổi chế độ quay mặt về hướng cũ | Lấy yaw mesh ghi đè yaw quan sát | Giữ trạng thái nhìn chung; chỉ đồng bộ thân theo chính sách riêng |
| Camera giật theo từng physics tick | Đọc điểm neo không cùng trạng thái trình bày | Quan sát điểm neo debug và thống nhất cách nội suy/callback |
| Điểm neo nằm trong tường nhưng bộ giải báo thành công | Không có hợp đồng initial overlap | Tách nhánh lỗi; phục hồi bằng chính sách engine thay vì vị trí giả |

Nếu thay một thông số khiến lỗi tạm hết, vẫn cần xác nhận nguyên nhân. Tăng bán kính proxy có thể che lỗi near plane nhưng cũng đẩy camera vào trạng thái quá gần thường xuyên hơn; tăng smoothing có thể che rung nhưng tăng trễ điều khiển.

## Bài thực hành

Làm phần đề trước khi xem phần đối chiếu. Mọi bài dưới đây dùng quy ước `+Y` lên, yaw bằng không nhìn theo `−Z`, pitch dương nhìn lên, đơn vị mét–giây–radian trừ khi ghi số độ. Các ca độc lập dùng dữ kiện riêng; không lấy các hằng số `CFG` của ví dụ thay cho số liệu đề bài.

### Bài 1 — Tính hai tư thế từ một hướng nhìn

Chân nhân vật `P=(2,0,−3)`, mắt cao `1.6`, yaw `90°`, pitch `0°`, tay đòn `3`. Không có vật cản. Tính `E`, `F`, vị trí camera thứ nhất và thứ ba. Một lập trình viên dùng `C=A+dF`; kết quả của họ nằm phía nào so với điểm neo và tại sao không đúng quy ước camera phía sau?

### Bài 2 — Phát hiện lỗi đơn vị đầu vào

Độ nhạy chuột `0.002 rad/đơn vị`, tổng delta chuột trong một lượt thử là `(150,−40)`. Cần nhìn giữ tại `(1,0)` trong `0.5 s`, tốc độ cực đại `2 rad/s`; giả sử đầu vào đã qua dead zone và yaw đầu bằng không. Tính thay đổi yaw do chuột, pitch do chuột, yaw do cần. Nếu cùng mouse delta bị nhân thêm `1/60`, yaw chuột bị tính thành bao nhiêu và sai ở đơn vị nào?

### Bài 3 — Tính ràng buộc và hồi phục

Điểm neo tại `(0,1.6,0)`, hướng tay đòn `+Z`, khoảng cách muốn `5`. Vật cản hình cầu tâm `(0,1.6,3)`, bán kính `0.6`; proxy camera `0.25`, skin `0.05`. Khoảng cách trước đó `5`. Tính khoảng cách va chạm và khoảng cách camera phải dùng ngay. Sau khi vật cản biến mất, dùng `λ=4`, `dt=0.5`; tính khoảng cách mới. Vì sao không được giữ `d_min=2.5` trong khung bị chặn?

### Bài 4 — FOV và proxy không tự cập nhật

Dùng `near=0.1`, FOV dọc `60°`. Tính bán kính bao near plane theo công thức bài cho `aspect=16/9` và `aspect=32/9`. Một proxy bán kính `0.2` có bao được cả hai cấu hình không? Giải thích vì sao “aspect chỉ là chuyện render” là một giả định thiếu sót ở thiết kế này. Làm tròn kết quả đến bốn chữ số thập phân.

### Bài 5 — Viết kiểm thử phân biệt ray và hình cầu

Tay đòn từ `(0,0,0)` theo `+Z`, dài `4`. Vật cản hình cầu tâm `(0.6,0,2)`, bán kính `0.4`. So sánh ray bán kính không với proxy camera bán kính `0.3`. Ray nào/hình nào hit? Tính khoảng cách tâm proxy tại hit đầu tiên. Viết thêm một assert cho trường hợp điểm neo nằm trong một vật cản và mô tả tại sao trả “camera hợp lệ ở điểm neo” là sai hợp đồng.

### Bài 6 — Thiết kế chuyển chế độ trong phòng nhỏ

Camera thứ ba đang bị ép từ `desiredDistance=4` xuống `actualDistance=0.35`. Người chơi xoay nhìn sang trái, chuyển sang thứ nhất, mở menu, di chuyển chuột rồi đóng menu và chuyển về thứ ba. Đề xuất trạng thái cần giữ, trạng thái phải xóa, chính sách mesh cục bộ và cách kiểm tra vị trí camera trở lại. Không được giả định phòng đủ chỗ cho tay đòn bốn mét hoặc coi blend hai vị trí là bằng chứng không xuyên tường.

### Đáp án gợi ý cho sáu bài thực hành

<details>
<summary>Mở sau khi đã tự tính và mô tả chính sách</summary>

**Bài 1.** `E=(2,1.6,−3)`, `F=(1,0,0)`. Camera thứ nhất ở `E`. Camera thứ ba ở `E−3F=(−1,1.6,−3)`. Dùng dấu cộng đặt camera về phía trước của hướng nhìn, không còn là tay đòn phía sau trong hợp đồng đã chọn. Nếu lại nhìn theo `F`, camera đó còn nhìn xa khỏi điểm neo; không thể chữa bằng việc chỉ gọi lại cùng công thức forward.

**Bài 2.** Chuột cho `Δyaw=0.3 rad`, `Δpitch=0.08 rad`. Cần cho `Δyaw=1 rad`. Nếu cùng thao tác được cộng cả hai nguồn, yaw tổng là `1.3 rad`, trước khi wrap; không có clamp pitch ở các số này. Lỗi nhân thêm `1/60` làm yaw chuột thành `0.005 rad` về mặt số học. Nhưng hệ số `0.002` đã là rad/đơn vị dịch chuyển; nhân thêm giây làm sai hợp đồng thứ nguyên. Không thể sửa bằng cách tăng độ nhạy mà vẫn giữ lỗi phụ thuộc lịch tiêu thụ.

**Bài 3.** Bán kính mở rộng `0.85`; hit tại `3−0.85=2.15`. Sau skin, khoảng cách thực `2.10`. Phải thu ngắn ngay từ `5` xuống `2.10`. Sau khi hết vật cản, `d=5+(2.1−5)e^(−2)≈4.6075`. Ép `d_min=2.5` sẽ vượt giới hạn không gian `2.10`, đặt camera hoặc proxy vào vùng bị chặn. Cờ quá gần và chính sách trình bày phải xử lý ưu tiên thẩm mỹ, không được nới ràng buộc va chạm cho đẹp.

**Bài 4.** Nửa chiều cao near plane `0.057735`. Với `16/9`, nửa rộng khoảng `0.102640`, bán kính khoảng `0.1545`. Với `32/9`, nửa rộng khoảng `0.205280`, bán kính khoảng `0.2355`. Proxy `0.2` bao cấu hình thứ nhất nhưng không bao cấu hình thứ hai theo mô hình này. Khi góc near plane mở rộng, hình kiểm tra phải phản ánh cấu hình phép chiếu hoặc được chọn đủ lớn cho toàn dải cấu hình cho phép.

**Bài 5.** Ray tâm cách tâm vật cản theo ngang `0.6`, lớn hơn bán kính `0.4`, nên miss. Proxy mở rộng bán kính thành `0.7`, nên hit. Khoảng cách vào là `2−√(0.7²−0.6²)=2−√0.13≈1.6394`. Nếu kiểm tra hình cầu tâm tại chính điểm neo với bán kính dương, hàm cần trả `initialOverlap=true`; `thirdPersonPose` phải trả `ok=false` cùng nhãn `ANCHOR_OVERLAP`. Điểm neo lúc đó chưa được chứng minh là vị trí đủ trống cho camera. Với tiếp xúc ngay từ đầu, ví dụ cũng chọn nhánh thận trọng này.

Hai assert cụ thể cho nhánh overlap của Bài 5, chạy sau lõi JavaScript ở trên:

```javascript
const inside = [{id:"inside-anchor", center:[0,0,0], radius:0.1}];
check(sweepSphereBoom([0,0,0], [0,0,1], 4, 0.3, inside).initialOverlap,
      "exercise 5 detects initial overlap");
const rejectedPose = thirdPersonPose([0,-1.6,0], zeroLook, 4, 1/60, inside);
check(!rejectedPose.ok && rejectedPose.reason === "ANCHOR_OVERLAP",
      "exercise 5 does not invent a valid pose");
```

**Bài 6.** Giữ yaw–pitch quan sát, khoảng cách mong muốn `4`, tùy chọn đầu vào và chế độ được yêu cầu. Không đồng nhất góc quan sát mới với yaw cũ của mesh. Khi mở menu, ngừng điều khiển nhìn và xóa delta chưa tiêu thụ; khi đóng, không phát lại chuột đã dùng cho UI. Ở thứ nhất, áp chính sách ẩn đầu hoặc mesh cục bộ đã kiểm thử; khi về thứ ba, hiện lại theo khoảng cách thực, có thể làm mờ nếu quá gần. Truy vấn lại từ điểm neo và hướng hiện tại, xử lý overlap và đường di chuyển của camera; không ép khoảng cách `4` hoặc `0.6` nếu phòng không cho phép. Chọn đặt lại hay tiếp tục bộ lọc có chủ ý và kiểm tra kết quả; không dùng `0.35` cũ như một đảm bảo không gian vẫn hợp lệ sau thời gian ở menu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng yaw–pitch chưa đồng nghĩa camera thứ nhất và thứ ba cho cùng hình ảnh?
2. Hệ thống nào sở hữu pitch, hệ thống nào sở hữu collider thân trong nguyên mẫu?
3. Tại sao hồi phục khoảng cách có thể được làm mượt nhưng thu ngắn vì va chạm không nên dùng cùng độ trễ?
4. Sự khác nhau giữa khoảng cách mong muốn, giới hạn không gian và khoảng cách thực là gì?
5. Bộ thử JavaScript đã chứng minh gì về đường chuyển động giữa hai render frame?
6. Khi ánh xạ một thư viện, cần kiểm tra gì ngoài tên hàm `lookAt` và tên trường `fov`?

<details>
<summary>Gợi ý đối chiếu sáu câu</summary>

1. Chúng giữ cùng hướng nhưng khác vị trí, nên parallax, tỷ lệ biểu kiến và che khuất khác nhau. Nếu FOV còn khác, hình ảnh khác thêm một lớp nữa.
2. Trạng thái nhìn của camera giữ pitch. Bộ điều khiển nhân vật giữ thân và giải va chạm. Pitch không được vô tình nghiêng collider đi bộ.
3. Khi giới hạn mới nhỏ hơn khoảng cách thực, camera hiện tại đã vi phạm ràng buộc. Chậm thu vào kéo dài vi phạm; nới ra chậm khi có chỗ chỉ làm camera chưa đạt bố cục mong muốn.
4. Mong muốn là ưu tiên thiết kế/người dùng; giới hạn là kết quả không gian hiện tại; thực là giá trị đang dùng sau ràng buộc và hồi phục. Ba giá trị có thể cùng khác nhau.
5. Chưa chứng minh gì về đường liên khung. Nó kiểm tra phép quét tay đòn tĩnh từng tư thế và vài công thức. Cần truy vấn/giải riêng cho chuyển động liên tục và cảnh động.
6. Kiểm tra world/local, trục nhìn, trục lên, đơn vị góc, thứ tự xoay, parent scale, FOV theo trục, near/far, cập nhật phép chiếu và hợp đồng truy vấn va chạm.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ trục lên, hướng nhìn ở yaw bằng không và dấu pitch; ba kiểm tra hướng mẫu cho đúng vector mong đợi.
- [ ] Kiểm tra cùng tổng mouse delta cho cùng góc và cùng một giây giữ cần cho cùng góc ở ít nhất hai lịch cập nhật; không tiêu thụ đầu vào hai lần.
- [ ] Xác nhận hướng đi chỉ lấy yaw, đầu vào chéo không vượt tốc độ tối đa và đầu vào analog nhỏ vẫn giữ độ lớn.
- [ ] Kiểm tra camera thứ nhất không nhận rung đầu hoạt ảnh ngoài chủ ý; việc ẩn đầu chỉ tác động trình bày cục bộ, không tắt collider gameplay.
- [ ] Giữ riêng khoảng cách mong muốn, giới hạn không gian và khoảng cách thực; phép thử chậu cây cho thu ngắn ngay xuống 1.75 m và hồi phục đúng công thức.
- [ ] Vẽ near plane và hình quét trong engine thật; xác nhận bán kính hoặc hình thay thế còn bao vùng cần bảo vệ ở mọi FOV, near và aspect được hỗ trợ.
- [ ] Kiểm tra đầu hình quét overlap, tiếp xúc, collider bản thân và mask; nhánh không hợp lệ không được trả tư thế giả là đã an toàn.
- [ ] Thử phòng hẹp và camera quá gần; không ép khoảng cách tối thiểu xuyên vật cản, đồng thời kiểm tra chính sách mesh theo khoảng cách thực.
- [ ] Chuyển qua lại hai chế độ mà vẫn giữ yaw–pitch theo chính sách; mọi vị trí blend và đường camera liên khung cần được truy vấn riêng trong cảnh tích hợp.
- [ ] Thử mất focus, mở/đóng menu, pause, teleport và đổi cảnh; xóa delta cũ, đặt lại bộ lọc thích hợp và không kéo camera qua bản đồ.
- [ ] Xác minh world/local, parent transform, FOV theo trục và đơn vị góc trong lớp nối; camera và điểm neo dùng trạng thái trình bày nhất quán.
- [ ] Cung cấp chỉnh độ nhạy, đảo trục và tắt hiệu ứng trang trí; chơi thử có đối chứng, cho phép dừng khi khó chịu và ghi rõ phần nào mới được kiểm thử số học.

Đây là tiêu chí của nguyên mẫu. Đưa lên nhiều nền tảng còn cần kiểm thử thiết bị, hiệu năng, các tỷ lệ khung hình và cảnh sản phẩm thực tế. Một ô chỉ được đánh dấu khi có bằng chứng tương ứng; việc bài học chứa bộ thử số học không tự hoàn thành các phép thử engine và chơi thử.

## Tài liệu tham khảo

Các liên kết sau được kiểm tra khi soạn bài. Đọc theo phiên bản engine/thư viện của dự án; đường `stable` và tài liệu trực tuyến có thể thay đổi. Thuật toán và dữ liệu nhà kính trong bài là mô hình giảng dạy riêng, không phải bản sao một controller tích hợp của engine.

1. [Godot — Third-person camera with spring arm](https://docs.godotengine.org/en/stable/tutorials/3d/spring_arm.html): cách tổ chức rig và mối quan hệ giữa camera, hình quét, near plane.
2. [Godot — SpringArm3D](https://docs.godotengine.org/en/stable/classes/class_springarm3d.html): mask, margin, chiều dài và loại đối tượng khỏi truy vấn.
3. [Godot — Camera3D](https://docs.godotengine.org/en/stable/classes/class_camera3d.html): các thuộc tính phép chiếu, near/far và chính sách giữ tỷ lệ theo trục.
4. [Godot — Advanced physics interpolation](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/advanced_physics_interpolation.html): phân biệt trạng thái mô phỏng với trạng thái trình bày khi camera bám đối tượng.
5. [Three.js — PerspectiveCamera](https://threejs.org/docs/pages/PerspectiveCamera.html): FOV dọc theo độ, aspect và miền của near/far.
6. [Three.js — Object3D](https://threejs.org/docs/pages/Object3D.html): local/world transform, vector up và giới hạn của `lookAt` với cây transform.
7. [W3C — Pointer Lock](https://www.w3.org/TR/pointerlock/): hợp đồng đầu vào tương đối và vòng đời khóa con trỏ; lưu ý trạng thái Working Draft của bản tham khảo.
