# Điều khiển zoom, góc nhìn và thay đổi trọng tâm

> **Trọng tâm bài học:** Điều khiển đúng đại lượng làm thay đổi kích thước ảnh và bố cục: phân biệt FOV, dolly, miền trực giao và trọng tâm, rồi kiểm chứng bằng phép chiếu của camera đang hiển thị. **Nguyên tắc cốt lõi:** Chỉ một bộ điều khiển sở hữu trạng thái camera cuối cùng; mọi lệnh zoom và chuyển trọng tâm phải có đơn vị, giới hạn, cách hủy và nhánh phục hồi rõ ràng.

## Mục tiêu học tập

- Phân biệt bốn thao tác thường được gọi là zoom và dự đoán tác động lên quan hệ tiền cảnh–hậu cảnh.
- Tính miền nhìn, đổi FOV ngang/dọc và tìm FOV cần thiết để đóng khung một vùng đồng phẳng.
- Chuẩn hóa input thành stop trên sự kiện hoặc stop/giây, đồng thời kiểm chứng giới hạn không tích lũy lệnh vượt biên.
- Thiết kế chuyển trọng tâm có một owner, bán rã theo thời gian, hủy được và phục hồi khi mất đối tượng.
- Kiểm chứng điểm neo, resize, thời gian bị clamp và sự nhất quán giữa picking với trạng thái render.
- Xây dựng kế hoạch thử khả năng đọc, quyền điều khiển và tùy chọn giảm chuyển động mà không nhầm kiểm thử số học với kiểm thử trải nghiệm.

Trong một trò chơi chăm sóc khu vườn, người chơi cần nhìn đủ lối đi khi di chuyển, nhưng cũng cần đọc nhãn của một chậu cây. Cả hai việc đều có thể khiến cây trông lớn hơn trên màn hình. Tuy vậy, đưa camera lại gần, thu hẹp góc nhìn và phóng lớn một hình đã dựng không phải cùng một thao tác. Chọn sai thao tác có thể làm nền thay đổi bất ngờ, cắt mất thông tin hoặc khiến thao tác chuột không còn khớp với hình đang thấy.

Bài học xây dựng một cách điều khiển rõ ràng: xác định đại lượng muốn đổi, chuyển ý định thành tham số có đơn vị, chỉ cho một bộ phận ghi trạng thái camera cuối cùng và kiểm tra kết quả trên chính khung hình được hiển thị. Ví dụ thực hành chỉ dùng việc di chuyển, quan sát và đọc bảng tên trong một khu vườn giả lập; không cần engine hoặc thư viện ngoài để chạy phần kiểm thử số học.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Sau khi làm bài, người học cần giải thích được vì sao hai camera cùng làm một chậu cây lớn gấp đôi vẫn có thể cho hai quan hệ tiền cảnh–hậu cảnh khác nhau. Đồng thời, người học có thể tính miền nhìn tại một độ sâu, phân biệt FOV ngang với FOV dọc, giữ đúng tỉ lệ khi viewport đổi và thiết kế chuyển trọng tâm có thể hủy.

Phần mã đặt ra những sản phẩm quan sát được:

- Một bộ điều khiển có hai chế độ đi vườn và xem cây, nhưng chỉ một nơi cập nhật camera.
- Zoom thủ công có giới hạn, không phụ thuộc số lần render cho cùng một chuỗi lệnh đã chuẩn hóa.
- Chuyển động hướng tới trọng tâm và FOV mong muốn theo thời gian, không theo số khung hình.
- Một nhánh phục hồi khi cây đang xem không còn tồn tại.
- Bộ kiểm thử tách phép chiếu, điều khiển và ràng buộc đầu vào khỏi phần dựng hình.

Cần biết vector ba chiều, góc tính bằng độ/radian, tam giác vuông, vòng lặp cập nhật và phép nội suy tuyến tính. Không cần biết quang học vật lý. Trong bài, một đơn vị thế giới có thể quy ước là một mét, nhưng thuật toán không tự áp đặt đơn vị đó cho engine của bạn.

Các con số như FOV 35–85 độ, khoảng cách 12 đơn vị và thời gian bán rã 0,1–0,2 giây là lựa chọn cho ví dụ. Chúng không phải khoảng khuyến nghị chung cho mọi trò chơi, màn hình hoặc người chơi.

## 2. Trước tiên, gọi đúng thao tác

### 2.1. Bốn nghĩa thường bị gộp vào từ zoom

| Thao tác | Đại lượng chính thay đổi | Quan hệ không gian đáng chú ý | Tình huống trong vườn |
|---|---|---|---|
| Di chuyển camera theo chiều sâu, thường gọi là dolly | Vị trí camera so với cảnh | Tỉ lệ kích thước tương đối của vật ở các độ sâu có thể đổi | Tiến gần bàn trồng cây |
| Đổi FOV của camera phối cảnh tại một vị trí cố định | Miền góc của phép chiếu | Cắt lấy miền góc hẹp/rộng hơn; không tự tạo parallax do tịnh tiến | Quan sát nhãn mà không đổi vị trí đứng |
| Đổi kích thước miền nhìn của camera trực giao | Số đơn vị thế giới trong khung | Không có sự thu nhỏ theo khoảng cách như phối cảnh | Xem bản đồ luống cây từ trên xuống |
| Phóng hình sau khi đã dựng | Phép lấy mẫu/cắt trên ảnh | Không thêm thông tin hình học đã không được dựng; có thể giảm độ rõ | Kính lúp giao diện cho một ảnh có sẵn |

Một engine có thể đặt tên `zoom` cho một tham số cụ thể, trong khi người thiết kế dùng từ đó cho trải nghiệm tổng thể. Tên nút giao diện không đủ để xác định hành vi. Hợp đồng kỹ thuật cần nói rõ: “lệnh này thu hẹp FOV dọc, không đổi vị trí camera”, hoặc “lệnh này tăng độ cao camera nhìn xuống, FOV giữ nguyên”.

Trong phối cảnh, FOV rộng ở cùng vị trí không làm thay đổi tâm chiếu. Nó cho thấy nhiều phần cảnh hơn và thay đổi vị trí/kích thước trên ảnh. Không nên giải thích rằng chỉ tăng FOV đã tự tạo ra parallax của việc bước sang một vị trí khác. Cảm giác không gian còn phụ thuộc góc quan sát thực của người chơi đối với màn hình.

### 2.2. Trọng tâm cũng có nhiều nghĩa

Trong bài, **trọng tâm bố cục** là điểm hoặc vùng thế giới mà camera cần đặt trong phần hữu ích của khung. Nó không nhất thiết trùng với:

- Vị trí gốc transform của đối tượng. Gốc một cây có thể ở mặt đất, còn bảng tên ở cao hơn.
- Điểm nhìn hình học dùng để xây hướng camera.
- Vật thể được chọn cho thao tác chơi.
- Khoảng lấy nét của hiệu ứng độ sâu trường ảnh.
- Phần tử đang có keyboard focus trong giao diện.

Ví dụ, người chơi chọn chậu cây `fern-7`, camera đặt trọng tâm vào nhãn của chậu, giao diện chuyển keyboard focus vào nút “Đọc mô tả”, còn hiệu ứng làm mờ nền vẫn tắt. Không có lý do bắt buộc bốn trạng thái đó dùng cùng một biến tên `focus`.

Trong three.js, `PerspectiveCamera.focus` không phải lệnh xoay camera về một vật; tài liệu mô tả nó liên quan khoảng cách cho lập thể và hiệu ứng độ sâu trường ảnh. Muốn đổi hướng hay bố cục phải quản lý transform/điểm nhìn phù hợp. [Tài liệu PerspectiveCamera](https://threejs.org/docs/pages/PerspectiveCamera.html)

Một cấu trúc tên rõ nghĩa hơn là `selectedPlantId`, `compositionCenter`, `lookDirection` và `depthOfFieldDistance`. Chỉ liên kết chúng bằng chính sách đã thiết kế, không bằng việc dùng chung một trường dữ liệu cho tiện.

## 3. Hợp đồng hình học đủ để tự kiểm tra

### 3.1. Hệ quy chiếu của các công thức

Trong ví dụ:

- Trục phải camera là `+X`, trục lên là `+Y`, camera nhìn theo `-Z`.
- Camera ở `(cx, cy, cz)`, không có roll hoặc phép chiếu lệch tâm.
- Điểm nằm trước camera có khoảng cách theo trục nhìn `d = cz - pz > 0`.
- `v` là **FOV dọc toàn phần**, không phải nửa góc; đổi sang radian trước khi gọi hàm lượng giác.
- `a = viewportWidth / viewportHeight > 0` là aspect của viewport thực sự dựng cảnh.
- NDC trong bài có tâm `(0,0)`, trái/phải là `-1/+1`, dưới/trên là `-1/+1`. Khi đổi sang pixel giao diện có gốc trên-trái, dấu trục Y phải được đổi tương ứng.

Với một camera xoay tùy ý, trước hết đưa điểm thế giới sang hệ tọa độ camera. Không lấy trực tiếp `worldZ` làm khoảng cách rồi áp dụng các công thức dưới đây. Với phép chiếu lệch tâm, stereo hoặc view offset, phải sử dụng ma trận/phép chiếu thật thay vì giả định khung đối xứng.

### 3.2. Miền nhìn tại một độ sâu

Đặt:

\[
q = \tan\left(\frac{v}{2}\right).
\]

Nửa chiều cao của mặt cắt miền nhìn tại khoảng cách `d` là `d q`. Toàn bộ chiều cao và chiều rộng lần lượt là:

\[
H(d)=2dq, \qquad W(d)=2adq.
\]

Một đoạn thẳng cao `h`, song song trục Y của camera, có hai đầu ở cùng độ sâu `d`, chiếm tỉ lệ chiều cao khung:

\[
r_y=\frac{h}{2dq}.
\]

`r_y = 0,25` nghĩa là đoạn đó cao bằng 25% viewport, không phải NDC Y bằng 0,25. Tọa độ NDC của một điểm lại là:

\[
x_{ndc}=\frac{p_x-c_x}{adq}, \qquad
y_{ndc}=\frac{p_y-c_y}{dq}.
\]

Hai công thức dùng nửa kích thước và toàn kích thước cho hai mục đích khác nhau. Nhầm hệ số 2 là lỗi phổ biến khi đối chiếu bounding box với tỉ lệ màn hình.

Với `v = 60°`, `d = 12`, `a = 16/9`, ta có `q ≈ 0,577350`, `H ≈ 13,8564` và `W ≈ 24,6336` đơn vị. Nhãn cao 2 đơn vị, cùng mặt phẳng và đúng hướng như giả định, chiếm khoảng `14,4338%` chiều cao viewport. Đây là phép tính lý tưởng; không thay thế phép chiếu bounding box của một vật thể có chiều sâu hay bị xoay.

### 3.3. Đổi FOV ngang và FOV dọc

Với khung đối xứng:

\[
h_{fov}=2\arctan\left(a\tan\left(\frac{v}{2}\right)\right),
\qquad
v=2\arctan\left(\frac{\tan(h_{fov}/2)}{a}\right).
\]

Giữ `v = 60°` ở aspect `16/9` cho FOV ngang khoảng `91,4928°`. Ở aspect `9/16`, FOV ngang chỉ khoảng `35,9834°`. Vì vậy, giữ FOV dọc khi xoay màn hình có thể giữ chiều cao vật thể theo tỉ lệ khung nhưng cắt mất hai bên.

Chọn một chính sách trước khi triển khai:

1. **Giữ FOV dọc:** hợp với trường hợp chiều cao nhân vật là chuẩn bố cục, nhưng phải kiểm tra thông tin hai bên trên màn hình hẹp.
2. **Giữ FOV ngang:** tính lại FOV dọc theo aspect; chiều cao nhìn thấy thay đổi.
3. **Đóng khung nội dung bắt buộc:** giải ràng buộc cả chiều ngang và dọc, chấp nhận thay đổi FOV/khoảng cách hoặc đổi bố cục khi không còn nghiệm.

Không có chính sách nào tự đúng cho mọi game. Trong ví dụ mã, `resize` giữ FOV dọc hiện tại và đổi aspect; bài tập đóng khung sẽ chỉ ra khi nào cách đó chưa đủ.

### 3.4. So sánh định lượng dolly và đổi FOV

Giả sử hai bảng giống nhau, cao 2 đơn vị, nằm trên cùng đường nhìn; bảng A cách camera 10 đơn vị, bảng B cách 20 đơn vị. Với `v = 60°`, A chiếm khoảng `17,3205%` chiều cao khung, B chiếm `8,6603%`. Tỉ số A/B bằng 2.

- Giữ vị trí và làm `q` giảm một nửa: cả hai bảng lớn gấp đôi, tỉ số vẫn bằng 2. FOV mới là `2 atan(tan 30° / 2) ≈ 32,2042°`, không phải `30°`.
- Đưa camera tiến 5 đơn vị theo cùng đường nhìn, FOV giữ nguyên: khoảng cách mới là 5 và 15. A cao khoảng `34,6410%`, B khoảng `11,5470%`; tỉ số thành 3.

Đây là lý do cần xét vật ở nhiều độ sâu khi đánh giá đổi camera. Chỉ đo nhân vật chính có thể bỏ qua thay đổi mạnh của nền. Phép tính này giả định camera không đi xuyên hình học và cả hai bảng vẫn nằm trong miền clipping.

## 4. Điều khiển tỉ lệ phóng đại có ý nghĩa

### 4.1. Độ lớn tương đối thường dễ điều khiển hơn số độ

Ở vị trí cố định, kích thước chiếu của một vật cùng độ sâu tỉ lệ nghịch với `q`. Muốn vật lớn gấp `m > 0` lần, dùng:

\[
q_{new}=q_{old}/m, \qquad
v_{new}=2\arctan(q_{new}).
\]

Nếu mỗi đơn vị lệnh là một “stop” có nghĩa phóng đại gấp đôi, với lệnh `s`:

\[
q_{new}=q_{old}2^{-s}.
\]

`s = 1` phóng đại gấp 2, `s = -1` thu nhỏ còn một nửa; `s = 0,25` phóng đại khoảng `1,1892` lần. “Stop” ở đây là đơn vị điều khiển do bài tự quy ước cho tỉ lệ ảnh, không phải khẩu độ hay lượng sáng của máy ảnh.

Cộng 5 độ vào FOV không tạo cùng tỉ lệ thay đổi ở mọi FOV. Một thanh trượt theo độ vẫn có thể là lựa chọn thiết kế hợp lệ, nhưng nếu mục tiêu là cảm giác thay đổi theo tỉ lệ, điều khiển theo `log(q)` hoặc stop thường dễ giải thích và thử hơn. Đường cong cảm giác cuối cùng vẫn cần thử với người chơi.

### 4.2. Giới hạn tại nơi có quyền quyết định

Với giới hạn `35° ≤ v ≤ 85°`, đổi sang `qMin = tan(17,5°)`, `qMax = tan(42,5°)` rồi clamp `q`. Đừng clamp một bản sao ở giao diện nhưng để hệ thống khác tiếp tục ghi FOV ngoài miền.

Khi đã chạm biên, không tích lũy vô hạn phần yêu cầu vượt biên. Nếu người chơi kéo hết mức phóng đại rồi đổi hướng, camera phải đáp ứng ngay, không bắt họ “trả nợ” hàng trăm đơn vị cuộn đã bị ẩn. Ví dụ mã lưu trực tiếp giá trị đích đã clamp của từng chế độ, không lưu một tổng lệnh không giới hạn.

Các giới hạn còn phải đi cùng kiểm tra `NaN`, vô cực, aspect bằng 0, thời gian âm và đối tượng mất hiệu lực. Clamp không sửa được `NaN`: trong JavaScript, một chuỗi tính toán với `NaN` vẫn có thể lan đến ma trận và làm cả cảnh biến mất.

### 4.3. Đơn vị đầu vào: đừng nhân `dt` hai lần

Phân loại ý nghĩa tín hiệu trước:

| Tín hiệu đã chuẩn hóa | Đơn vị | Cách dùng |
|---|---|---|
| Một lệnh bấm “phóng thêm 1/4 stop” | Stop trên sự kiện | Áp dụng đúng một lần, không nhân `dt` |
| Trục analog đang giữ | Stop/giây | Nhân thời gian bước hiện tại đúng một lần |
| Cử chỉ pinch đã đổi thành tỉ số khoảng cách hai ngón | Tỉ số không đơn vị | Đổi sang `log2(ratio)` hoặc áp dụng tỉ số, không tích phân lại như vận tốc |
| Wheel thô của trình duyệt | Phụ thuộc `deltaMode` | Chuẩn hóa ở lớp đầu vào trước khi gửi lệnh camera |

Wheel không đồng nghĩa với sự kiện scroll và `deltaY` không luôn là pixel. Lớp đầu vào cần đọc `deltaMode`, cân nhắc trackpad/chuột và không chiếm thao tác zoom của trang hoặc cuộn giao diện ngoài vùng chơi. [MDN: wheel event](https://developer.mozilla.org/en-US/docs/Web/API/Element/wheel_event)

Ví dụ mã nhận stop đã chuẩn hóa, cố ý không giả vờ có một hằng số chuyển đổi wheel đúng trên mọi thiết bị. Với gamepad, giả sử tốc độ đã chọn là `0,8 stop/giây`, trục `0,5` và bước `1/60 giây`, lệnh cho bước đó là `0,8 × 0,5 / 60`, không phải `0,8 × 0,5` mỗi render.

Đối với input có quán tính do hệ điều hành hoặc thư viện, xác định rõ phần nào đã được lọc. Lọc wheel, lọc FOV và thêm easing ở camera cùng lúc có thể gây cảm giác rất trễ dù từng bộ lọc riêng lẻ đều có vẻ nhẹ.

## 5. Zoom trực giao và điểm neo dưới con trỏ

### 5.1. Trực giao dùng kích thước miền nhìn, không dùng FOV phối cảnh

Gọi `O` là toàn bộ chiều cao miền trực giao. Khi giữ aspect `a`, chiều rộng là `aO`. Một vật cao `h`, song song trục Y, chiếm `h/O` chiều cao ảnh, không phụ thuộc khoảng cách dọc trục nhìn, miễn vẫn trong miền clipping.

Nếu API dùng kích thước nửa chiều cao, giá trị cần truyền là `O/2`. Nếu API dùng một miền gốc cao `O0` cùng hệ số `zoom = z`, chiều cao hữu hiệu là `O0/z`. Chỉ chọn một đại lượng làm nguồn sự thật; đừng đồng thời chia `O0` và nhân `z` cho cùng một lệnh.

Với `O = 20`, cây cao 2 đơn vị chiếm 10% chiều cao khung. Muốn cây lớn gấp 2, dùng `O = 10` hoặc tăng hệ số zoom gấp 2 theo hợp đồng API. Đưa camera trực giao lại gần không tự làm cây lớn hơn; vẫn phải kiểm tra clipping và vật cản. [Tài liệu OrthographicCamera](https://threejs.org/docs/pages/OrthographicCamera.html)

### 5.2. Zoom về giữa khung khác zoom về con trỏ

Nếu chỉ đổi lens hoặc kích thước trực giao, tâm khung được giữ nguyên. Một chậu cây nằm gần góc có thể chạy khỏi viewport khi phóng đại. Đó không nhất thiết là lỗi toán; có thể là chính sách sai với công việc người chơi đang làm.

Để giữ điểm đang trỏ trên một mặt phẳng tham chiếu:

1. Từ trạng thái camera đang hiển thị, tìm giao điểm `P_before` của tia qua con trỏ với mặt phẳng hợp lệ.
2. Áp dụng zoom đích hoặc một bước zoom hiển thị, giữ tạm transform.
3. Tìm giao điểm `P_after` với cùng mặt phẳng và cùng vị trí con trỏ.
4. Tịnh tiến camera và trọng tâm cùng lượng `P_before - P_after` trong mặt phẳng.

Không làm bước 1 bằng camera đích rồi bước 3 bằng camera đang hiển thị. Hai trạng thái khác nhau sẽ gây trôi. Nếu camera đang chuyển dần lens, cần quyết định bù neo theo từng trạng thái hiển thị hoặc giải cả chuyển động thành một quỹ đạo; bù một lần bằng đích rồi còn easing lens riêng thường không giữ neo suốt chuyển tiếp.

Trong trường hợp đặc biệt của bài, mặt phẳng song song màn hình ở khoảng cách cố định `d`, không xoay và không đổi aspect:

\[
\Delta c_x=x_{ndc}ad(q_{old}-q_{new}), \qquad
\Delta c_y=y_{ndc}d(q_{old}-q_{new}).
\]

Ví dụ `x_ndc = 0,5`, `a = 16/9`, `d = 12`, đổi `q` từ `tan 30°` sang một nửa: camera cần dịch phải khoảng `3,0792` đơn vị để giữ đúng điểm đó dưới con trỏ. Đây không phải công thức tổng quát cho địa hình nghiêng, mặt cong hoặc camera xoay.

Nếu tia song song mặt phẳng, không có giao điểm trước camera, điểm nằm ngoài vùng tương tác hoặc con trỏ ở trên UI, hãy giữ nguyên điểm neo trước còn hợp lệ hoặc quay về zoom giữa khung theo chính sách đã thông báo. Không chia cho một mẫu số gần 0 rồi hy vọng clamp FOV cứu được tọa độ rất lớn.

## 6. Chuyển trọng tâm mà không giành quyền của người chơi

### 6.1. Trọng tâm là một yêu cầu, không phải một lệnh ghi transform

Một nhân vật, bảng hướng dẫn và giao diện xem cây có thể cùng muốn camera chú ý đến mình. Nếu cả ba đều chạy `lookAt` hoặc ghi `fov` mỗi frame, kết quả phụ thuộc thứ tự cập nhật hơn là ý định thiết kế.

Một bộ điều phối nên nhận yêu cầu dưới dạng dữ liệu:

| Trường | Ý nghĩa |
|---|---|
| `owner` | Ai có quyền tạo và hủy yêu cầu này |
| `targetId` hoặc vị trí đã xác thực | Đối tượng cần quan sát, không giữ một con trỏ đối tượng đã bị hủy |
| `priority` | Thứ tự khi có nhiều yêu cầu hợp lệ |
| `framing` | Vị trí mong muốn và vùng bắt buộc trong khung |
| `lensPolicy` | Giữ lens người chơi, dùng profile hoặc đóng khung nhóm |
| `expiresAt`/điều kiện kết thúc | Tránh yêu cầu sót lại sau khi UI đóng |
| `cancelPolicy` | Nút hủy, thao tác camera thủ công hoặc mất mục tiêu sẽ làm gì |

Ví dụ thực hành rút gọn còn hai chế độ nên không triển khai cả hàng đợi ưu tiên. Chính sách của nó rất cụ thể: người chơi chọn chế độ; xem cây thắng bám người khi cây hợp lệ; cây mất hiệu lực thì quay về đi vườn; không tự bật lại xem cây nếu nó xuất hiện lần nữa. Zoom thủ công của hai chế độ được nhớ riêng.

### 6.2. Phân biệt chọn mục tiêu và trình bày chuyển tiếp

Sau khi xác định đích, mới chọn cách chuyển:

- **Cut:** đặt ngay camera vào bố cục mới. Hữu ích khi teleport hoặc khi một chuyển động tự động không cần thiết; cần bảo đảm người chơi vẫn hiểu vị trí mới.
- **Chuyển có thời lượng:** chụp trạng thái bắt đầu một lần, dùng tiến độ thời gian `t/T`, nội suy đến một đích có quy ước rõ. Nếu đích đổi giữa chừng, cần chính sách retarget hoặc lấy mẫu lại.
- **Bám theo với bán rã:** liên tục đi một phần khoảng cách còn lại theo thời gian. Hợp với đích đang di chuyển, nhưng không hứa “đến chính xác sau T giây”.

Với bán rã `h > 0` và thời gian bước `dt ≥ 0`:

\[
\alpha=1-2^{-dt/h}, \qquad
x_{new}=x+(x_{target}-x)\alpha.
\]

Sau một khoảng bằng `h`, sai số còn một nửa nếu đích đứng yên. Công thức bảo toàn kết quả qua cách chia thời gian đối với đích không đổi và không có clamp thời gian. Điều đó không có nghĩa một đích chuyển động, input lấy mẫu khác nhau hoặc các bước bị cắt thời gian sẽ cho kết quả bit-identical ở mọi tốc độ render.

Trong ví dụ, vị trí trọng tâm và `q` có bán rã riêng. Nội suy tuyến tính `q` tạo sự liên tục theo đại lượng hình học miền nhìn, nhưng không phải vận tốc phóng đại tương đối cố định. Nếu cần tốc độ tương đối đều, nội suy `log(q)` rồi lấy hàm mũ; nếu cần đồng thời giữ một nhãn trong vùng an toàn, phải giải thêm ràng buộc bố cục trong từng bước.

### 6.3. Không để chuyển tiếp phá điều khiển

Khi camera chưa đến đích, raycast chọn cây phải dùng ma trận của camera đang hiển thị ở chính frame đó. UI cũng phải đặt nhãn theo phép chiếu đang hiển thị. Dùng vị trí đích cho raycast nhưng vẽ theo vị trí đã lọc sẽ làm người chơi bấm vào một cây mà game chọn cây khác.

Đối với điều khiển di chuyển tương đối camera, thay đổi hướng camera có thể làm hướng “tiến” đổi trong khi người chơi giữ nút. Cần quyết định giữ hướng đầu vào đã bắt đầu hay ánh xạ lại theo hướng mới; hiển thị cách hủy chuyển tự động. Mẫu của bài cố ý giữ hướng `-Z`, chỉ tịnh tiến tâm và đổi lens, nên không minh họa bài toán quaternion hoặc trục di chuyển xoay theo camera.

Cho phép hủy xem cây và khôi phục chế độ đi vườn mà không đặt lại lựa chọn zoom của người chơi. Nếu phải hạn chế zoom vì yêu cầu thiết kế, biểu diễn trạng thái đó rõ ràng. Một thanh trượt vẫn di chuyển nhưng ảnh bị hệ thống tự động kéo ngược lại là dấu hiệu hai nguồn đang tranh quyền.

## 7. Đóng khung nội dung và nhận biết khi không thể thỏa mãn

### 7.1. Giải cho một hình chữ nhật đồng phẳng

Giả sử vùng bắt buộc có chiều rộng `B_w`, chiều cao `B_h`, tâm trùng trọng tâm, mọi điểm ở cùng khoảng cách `d` và cạnh song song với trục camera. Muốn vùng đó nằm trong `b` phần của chiều rộng lẫn chiều cao viewport, với `0 < b ≤ 1`, cần:

\[
q\ge\max\left(\frac{B_h}{2db},\frac{B_w}{2dab}\right).
\]

Ví dụ vùng bảng tên và cây rộng 10, cao 4, `d = 12`, `b = 0,8`:

- Ở aspect `16/9`, ràng buộc ngang yêu cầu `q ≥ 0,29296875`, ràng buộc dọc yêu cầu `q ≥ 0,20833333`; lấy giá trị lớn hơn, FOV dọc tối thiểu khoảng `32,658°`.
- Ở aspect `9/16`, ràng buộc ngang yêu cầu `q ≥ 0,92592593`, tương ứng FOV khoảng `85,595°`. Nếu giới hạn FOV trên là `85°`, bài toán này **không khả thi** ở khoảng cách 12 theo các ràng buộc đã đặt.

Đừng clamp về 85° rồi trả cờ “đã đóng khung”. Có thể lùi camera nếu môi trường cho phép, giảm vùng bắt buộc bằng cách đổi UI, chuyển sang bố cục khác hoặc yêu cầu người chơi chọn ít đối tượng hơn. Mỗi cách thay đổi một ràng buộc; cần ghi rõ ràng buộc nào được phép nhượng bộ.

### 7.2. Khung tổng quát cần kiểm tra trên phép chiếu thật

Một cây 3D có lá ở nhiều độ sâu không còn là hình chữ nhật đồng phẳng. Có thể bắt đầu từ các đỉnh bounding volume trong hệ camera, kiểm tra `d > near`, chiếu từng điểm rồi xét vùng NDC. Một bounding box thế giới chiếu lên ảnh có thể quá bảo thủ; một bound quá nhỏ lại cắt mất phần cần đọc.

Nếu một phần bound đi qua mặt phẳng gần, chia tọa độ một cách máy móc có thể tạo giá trị rất lớn hoặc đảo dấu. Nhánh đó cần xử lý riêng: lùi ra, đổi đích hoặc dùng phép cắt phù hợp. Công thức fit đồng phẳng trong mã cố ý không giải che khuất, va chạm, near-plane clipping hay framing tùy hướng.

HUD chiếm 25% bên phải không tương đương thu nhỏ đối xứng viewport còn 75%. Khi vùng an toàn lệch tâm, cần dịch trọng tâm hoặc dùng cấu hình phép chiếu thích hợp, rồi kiểm tra cả bốn biên. Không suy ra bù trừ UI chỉ từ aspect của toàn cửa sổ.

## 8. Ví dụ hoàn chỉnh: bộ điều khiển lens và trọng tâm cho khu vườn

### 8.1. Dữ kiện, sản phẩm và quyết định thiết kế

**Đầu vào cụ thể:** khu vườn dùng hệ trục ở mục 3, người chơi tại `(0,0,0)`, nhãn cây tại `(4,2,1)`, aspect ban đầu `16/9`, khoảng cách camera–trọng tâm 12. Chọn `inspect` rồi cập nhật hai bước 0,1 giây; lens đi từ 60° tới đích 42°, bán rã lens 0,2 giây và bán rã tâm 0,1 giây. Các ca resize, mất cây, bão hòa input và stall là phép thử độc lập, không được nối vào timeline hai bước này.

**Sản phẩm đầu ra:** một chương trình Node.js hoàn chỉnh ở dưới, xuất JSON có số lần kiểm tra và hai kết quả fit; các assertion xác nhận tâm sau hai bước là `(3,1.5,0.75)`, camera tại `(3,1.5,12.75)`, `q` nằm giữa hai giá trị đích. Không thêm bước engine hoặc asset bị giấu ngoài ví dụ.

Bốn lựa chọn thiết kế có chủ ý:

1. **Lọc `q` thay vì cộng số độ cố định:** `q` liên hệ trực tiếp với nửa miền nhìn nên dễ kiểm tra phóng đại theo tỉ lệ; không đánh đồng nó với vận tốc phóng đại đều.
2. **Nhớ zoom riêng cho `walk` và `inspect`:** xem một nhãn rồi hủy không xóa lựa chọn lens của chế độ đi vườn; đích được clamp ngay để đảo input không có “nợ”.
3. **Tách trạng thái chọn chế độ khỏi trạng thái hiển thị:** `step` xuất cùng snapshot pose/lens cho renderer, nhãn và picking; chỉ `cutTo` được đặt lại tức thời theo một thao tác cut rõ nghĩa.
4. **Tách giải fit khỏi controller:** báo không khả thi ở màn hình dọc thay vì lặng lẽ nâng trần FOV hoặc coi clamp là nghiệm. Tầng bố cục quyết định đổi khoảng cách/UI, còn tầng camera không giả vờ đã giải va chạm.

**Nhánh ngoại lệ:** nếu đang `inspect` mà cây mất hoặc có tọa độ không hữu hạn, bước kế tiếp chuyển chế độ về `walk`, xuất `fallback=true` và dùng điểm người chơi hợp lệ; cây trở lại không tự giành lại camera. Nếu chính điểm người chơi hỏng thì từ chối trước khi nội suy. Khi tab bị treo, chỉ dùng tối đa 0,1 giây và ghi lại `usedDt`; đây là chính sách bỏ thời gian thừa, không phải mô phỏng bù.

### 8.2. Phạm vi và cách chạy

Lưu toàn bộ khối JavaScript dưới đây thành `garden-camera.cjs` trong thư mục thực hành của bạn và chạy `node garden-camera.cjs`. Chương trình dùng module chuẩn `node:assert/strict`, không tải dữ liệu hoặc thư viện ngoài. Nó tính camera và kiểm thử số học, **không** mở cửa sổ, dựng GPU, đọc wheel hay khẳng định người chơi thấy dễ chịu.

Hai chế độ dùng cùng khoảng cách 12 đơn vị và cùng hướng nhìn `-Z`:

- `walk`: bám điểm đại diện người chơi, FOV ban đầu 60°.
- `inspect`: bám tâm bảng tên cây do lớp chơi cung cấp, FOV ban đầu 42°.

Hai FOV đích được nhớ riêng khi người chơi zoom. `setMode` chỉ chọn chế độ, không ghi ngay trạng thái hiển thị. `step` là nơi duy nhất tiến trạng thái hiển thị, ngoại trừ `cutTo`, một thao tác cut rõ nghĩa dành cho chuyển vị trí có chủ ý.

```javascript
"use strict";
const assert = require("node:assert/strict");

const RAD = Math.PI / 180;
const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
const qFromFov = degrees => Math.tan(degrees * RAD / 2);
const fovFromQ = q => 2 * Math.atan(q) / RAD;
const finite = x => typeof x === "number" && Number.isFinite(x);
const validPoint = p => p !== null && typeof p === "object" &&
  finite(p.x) && finite(p.y) && finite(p.z);
const copy = p => ({ x: p.x, y: p.y, z: p.z });

function positive(x, name) {
  if (!finite(x) || x <= 0) throw new RangeError(name);
  return x;
}

function viewAtDepth(fovDeg, aspect, depth) {
  if (!finite(fovDeg) || fovDeg <= 0 || fovDeg >= 180) {
    throw new RangeError("fovDeg must be inside (0, 180)");
  }
  positive(aspect, "aspect");
  positive(depth, "depth");
  const height = 2 * depth * qFromFov(fovDeg);
  return { width: aspect * height, height };
}

function horizontalFov(fovDeg, aspect) {
  viewAtDepth(fovDeg, aspect, 1); // shared input validation
  return 2 * Math.atan(aspect * qFromFov(fovDeg)) / RAD;
}

function projectNdc(point, camera, fovDeg, aspect) {
  if (!validPoint(point) || !validPoint(camera)) {
    throw new TypeError("point and camera must be finite xyz");
  }
  const depth = camera.z - point.z;
  const view = viewAtDepth(fovDeg, aspect, depth);
  return {
    x: (point.x - camera.x) / (view.width / 2),
    y: (point.y - camera.y) / (view.height / 2)
  };
}

function fitFrontPlane(width, height, depth, aspect, safeFraction, maxFov) {
  positive(width, "width");
  positive(height, "height");
  positive(depth, "depth");
  positive(aspect, "aspect");
  if (!finite(safeFraction) || safeFraction <= 0 || safeFraction > 1) {
    throw new RangeError("safeFraction must be inside (0, 1]");
  }
  viewAtDepth(maxFov, aspect, depth);
  const neededQ = Math.max(
    height / (2 * depth * safeFraction),
    width / (2 * depth * aspect * safeFraction)
  );
  return {
    requiredFovDeg: fovFromQ(neededQ),
    feasible: neededQ <= qFromFov(maxFov)
  };
}

function halfLifeAlpha(dt, halfLife) {
  if (!finite(dt) || dt < 0) throw new RangeError("dt");
  positive(halfLife, "halfLife");
  return 1 - Math.pow(2, -dt / halfLife);
}

class GardenCamera {
  constructor(aspect = 16 / 9) {
    this.aspect = positive(aspect, "aspect");
    this.minQ = qFromFov(35);
    this.maxQ = qFromFov(85);
    this.desiredQ = { walk: qFromFov(60), inspect: qFromFov(42) };
    this.mode = "walk";
    this.center = { x: 0, y: 0, z: 0 };
    this.q = this.desiredQ.walk;
    this.distance = 12;
    this.lensHalfLife = 0.2;
    this.focusHalfLife = 0.1;
    this.maxStep = 0.1;
  }

  resize(aspect) {
    // Reject before mutating state; a hidden zero-height viewport is skipped.
    this.aspect = positive(aspect, "aspect");
  }

  setMode(mode) {
    if (mode !== "walk" && mode !== "inspect") {
      throw new RangeError("unknown mode");
    }
    this.mode = mode;
  }

  zoomStops(stops) {
    if (!finite(stops)) throw new RangeError("stops");
    // Bound each event for numeric stability, then store the clamped target.
    const ratio = Math.pow(2, -clamp(stops, -8, 8));
    this.desiredQ[this.mode] = clamp(
      this.desiredQ[this.mode] * ratio, this.minQ, this.maxQ
    );
  }

  cutTo(center) {
    if (!validPoint(center)) throw new TypeError("center");
    this.center = copy(center);
    this.q = this.desiredQ[this.mode];
  }

  step(dt, playerCenter, inspectCenter = null) {
    if (!finite(dt) || dt < 0) throw new RangeError("dt");
    if (!validPoint(playerCenter)) throw new TypeError("playerCenter");
    let fallback = false;
    if (this.mode === "inspect" && !validPoint(inspectCenter)) {
      this.mode = "walk";
      fallback = true;
    }
    const target = this.mode === "inspect" ? inspectCenter : playerCenter;
    // Discard excess wall time after a stall; do not promise time equivalence.
    const usedDt = Math.min(dt, this.maxStep);
    const af = halfLifeAlpha(usedDt, this.focusHalfLife);
    const al = halfLifeAlpha(usedDt, this.lensHalfLife);
    for (const axis of ["x", "y", "z"]) {
      this.center[axis] += (target[axis] - this.center[axis]) * af;
    }
    this.q = clamp(
      this.q + (this.desiredQ[this.mode] - this.q) * al,
      this.minQ, this.maxQ
    );
    return {
      mode: this.mode,
      fallback,
      usedDt,
      fovDeg: fovFromQ(this.q),
      aspect: this.aspect,
      center: copy(this.center),
      camera: {
        x: this.center.x,
        y: this.center.y,
        z: this.center.z + this.distance
      }
    };
  }
}

// Test harness: all expected values describe this mathematical model only.
let checks = 0;
function check(condition, message) {
  checks++;
  assert.ok(condition, message);
}
function near(actual, expected, eps = 1e-9) {
  check(Math.abs(actual - expected) <= eps,
    `${actual} is not near ${expected}`);
}
function mustThrow(fn) {
  checks++;
  assert.throws(fn);
}

const view = viewAtDepth(60, 16 / 9, 12);
near(view.height, 8 * Math.sqrt(3));
near(view.width / view.height, 16 / 9);
near(horizontalFov(60, 16 / 9), 91.49284451967722);
near(horizontalFov(60, 9 / 16), 35.98339777135764);
near(fovFromQ(qFromFov(60) / 2), 32.20422750397203);

const camera = { x: 0, y: 0, z: 12 };
const edge = projectNdc({ x: view.width / 2, y: 0, z: 0 }, camera, 60, 16 / 9);
near(edge.x, 1);
near(edge.y, 0);
const center = projectNdc({ x: 0, y: 0, z: 0 }, camera, 60, 16 / 9);
near(center.x, 0);
near(center.y, 0);

const wideFit = fitFrontPlane(10, 4, 12, 16 / 9, 0.8, 85);
const tallFit = fitFrontPlane(10, 4, 12, 9 / 16, 0.8, 85);
check(wideFit.feasible, "landscape fit should be feasible");
check(!tallFit.feasible, "portrait fit must report infeasible");
near(qFromFov(wideFit.requiredFovDeg), 0.29296875);
near(qFromFov(tallFit.requiredFovDeg), 25 / 27);

// Zooming while keeping a planar world point under the same cursor.
const qOld = qFromFov(60);
const qNew = qOld / 2;
const ndcX = 0.5;
const plant = { x: ndcX * (16 / 9) * 12 * qOld, y: 0, z: 0 };
const shiftedCamera = {
  x: ndcX * (16 / 9) * 12 * (qOld - qNew), y: 0, z: 12
};
near(projectNdc(plant, shiftedCamera, fovFromQ(qNew), 16 / 9).x, ndcX);

// The half-life property is exact in real arithmetic for a fixed target.
near(halfLifeAlpha(0.1, 0.1), 0.5);
near(halfLifeAlpha(0, 0.1), 0);
const compose = 1 - Math.pow(1 - halfLifeAlpha(1 / 60, 0.2), 60);
near(compose, halfLifeAlpha(1, 0.2));

const player = { x: 0, y: 0, z: 0 };
const label = { x: 4, y: 2, z: 1 };
const rig = new GardenCamera();
rig.setMode("inspect");
let frame = rig.step(0.1, player, label);
near(frame.center.x, 2);
near(frame.center.y, 1);
near(frame.center.z, 0.5);
near(frame.camera.z - frame.center.z, 12);
check(frame.fovDeg < 60 && frame.fovDeg > 42, "lens should approach 42");

frame = rig.step(0.1, player, label);
near(frame.center.x, 3);
near(rig.q, (qFromFov(60) + qFromFov(42)) / 2);
const savedCenter = copy(frame.center);
frame = rig.step(0, player, { x: 99, y: 99, z: 99 });
near(frame.center.x, savedCenter.x);
near(frame.center.y, savedCenter.y);
near(frame.center.z, savedCenter.z);

// Saturation stores no hidden debt: opposite input works immediately.
rig.zoomStops(100);
near(rig.desiredQ.inspect, rig.minQ);
rig.zoomStops(-0.1);
check(rig.desiredQ.inspect > rig.minQ, "must leave zoom-in boundary immediately");
rig.zoomStops(-100);
near(rig.desiredQ.inspect, rig.maxQ);
rig.zoomStops(0.1);
check(rig.desiredQ.inspect < rig.maxQ, "must leave zoom-out boundary immediately");

// An absent or invalid inspection point releases inspection ownership.
frame = rig.step(1 / 60, player, null);
check(frame.fallback && frame.mode === "walk", "missing target fallback");
near(rig.desiredQ.walk, qFromFov(60));
frame = rig.step(1 / 60, player, label);
check(frame.mode === "walk" && !frame.fallback, "do not auto-reenter inspection");
rig.setMode("inspect");
frame = rig.step(1 / 60, player, { x: NaN, y: 0, z: 0 });
check(frame.fallback, "nonfinite target is treated as lost");

// Resize keeps vertical FOV but changes horizontal coverage.
const beforeResize = frame.fovDeg;
rig.resize(9 / 16);
frame = rig.step(0, player);
near(frame.fovDeg, beforeResize);
near(frame.aspect, 9 / 16);
rig.cutTo({ x: 10, y: 3, z: -2 });
frame = rig.step(0, player);
near(frame.camera.x, 10);
near(frame.camera.y, 3);
near(frame.camera.z, 10);
near(frame.fovDeg, 60);

// Compare time partitions only for a fixed target and steps under maxStep.
function simulate(hz) {
  const r = new GardenCamera();
  r.setMode("inspect");
  for (let i = 0; i < hz; i++) r.step(1 / hz, player, label);
  return r;
}
const r30 = simulate(30);
for (const hz of [60, 120, 144]) {
  const other = simulate(hz);
  near(other.q, r30.q);
  for (const axis of ["x", "y", "z"]) near(other.center[axis], r30.center[axis]);
}

const stalled = new GardenCamera();
stalled.setMode("inspect");
frame = stalled.step(3, player, label);
near(frame.usedDt, 0.1);
near(frame.center.x, 2);

// Deterministic stress: ranges and finite numbers, not a visual comfort test.
const stress = new GardenCamera();
for (let i = 0; i < 600; i++) {
  stress.setMode(i % 2 === 0 ? "walk" : "inspect");
  stress.zoomStops(Math.sin(i * 0.71) * 0.2);
  const moving = { x: Math.sin(i / 10) * 5, y: 1, z: 0 };
  const out = stress.step(1 / 60, player, moving);
  check(out.fovDeg >= 35 - 1e-10 && out.fovDeg <= 85 + 1e-10, "FOV bounds");
  check(validPoint(out.camera), "finite camera");
  near(out.camera.z - out.center.z, 12);
}

mustThrow(() => new GardenCamera(0));
mustThrow(() => rig.resize(Infinity));
mustThrow(() => rig.setMode("unknown"));
mustThrow(() => rig.zoomStops(NaN));
mustThrow(() => rig.step(-1, player));
mustThrow(() => rig.step(NaN, player));
mustThrow(() => rig.step(0.01, { x: 0, y: Infinity, z: 0 }));
mustThrow(() => rig.cutTo({ x: 0, y: 0 }));
mustThrow(() => projectNdc({ x: 0, y: 0, z: 13 }, camera, 60, 1));
mustThrow(() => viewAtDepth(180, 1, 1));
mustThrow(() => fitFrontPlane(10, 4, 12, 1, 0, 85));

console.log(JSON.stringify({
  checks,
  landscapeRequiredFov: Number(wideFit.requiredFovDeg.toFixed(3)),
  portraitRequiredFov: Number(tallFit.requiredFovDeg.toFixed(3)),
  portraitFeasible: tallFit.feasible,
  finalFinite: validPoint(frame.camera)
}, null, 2));
```

### 8.3. Điều gì cần thấy trong kết quả

Chương trình dừng với assertion nếu hợp đồng được kiểm tra bị vi phạm. Khi chạy thành công, kết quả là:

```json
{
  "checks": 1866,
  "landscapeRequiredFov": 32.658,
  "portraitRequiredFov": 85.595,
  "portraitFeasible": false,
  "finalFinite": true
}
```

Bộ đếm `checks` tính các lần gọi kiểm tra trong harness, kể cả vòng stress; nó không phải số khung hình GPU đã thử.

Sau hai bước 0,1 giây hướng đến nhãn `(4,2,1)`, tọa độ tâm là `x = 3`, `y = 1.5`, `z = 0.75`; camera có `z = 12.75`. Phần mã dùng dấu chấm thập phân theo cú pháp JavaScript; khi ghi biên bản tiếng Việt nên ghi từng trường riêng để tránh nhầm dấu phẩy phân cách tọa độ với dấu thập phân.

Hai bước đó bằng bán rã lens 0,2 giây nên `q` nằm chính giữa `q(60°)` và `q(42°)`. FOV theo độ không phải trung bình số học 51°. Trong cùng khoảng thời gian, tâm đã đi được 75% quãng đường tới nhãn vì bán rã tâm là 0,1 giây.

Các điểm giới hạn của mẫu cần được giữ nguyên khi dùng lại:

- `GardenCamera` không giải va chạm và không chứng minh đường tịnh tiến tới cây là trống.
- `projectNdc` chỉ kiểm tra điểm ở trước camera theo trục nhìn, không kiểm tra near/far hay che khuất.
- `fitFrontPlane` không tự được áp dụng vào `step`; nó là phép giải riêng để bạn không lầm tưởng controller đã đảm bảo mọi bảng tên luôn nằm trong khung.
- Thuộc tính cấu hình trong class được giữ đơn giản cho bài học. Trong sản phẩm, không cho script khác sửa trực tiếp `minQ`, `distance`, `mode` hoặc `desiredQ` mà không qua kiểm tra.
- Khi mất cây, mẫu chọn trở về đi vườn ngay ở tầng chế độ, nhưng hình vẫn chuyển dần theo bán rã. Nếu sự kiện mất cây đồng thời là teleport, lớp điều phối phải gọi cut có chủ ý.
- Thời gian bị clamp khi một bước dài hơn 0,1 giây. Sau một stall 3 giây, controller chỉ tiến 0,1 giây; nó không mô phỏng bù 3 giây và không được dùng làm đồng hồ gameplay.

## 9. Gắn mô hình vào engine mà không tạo nguồn ghi thứ hai

Một thứ tự cập nhật phù hợp cho mẫu:

```mermaid
flowchart TD
  A["Lấy input và trạng thái UI"] --> B["Cập nhật gameplay và vị trí cây"]
  B --> C["Chọn yêu cầu camera hợp lệ"]
  C --> D["Chuẩn hóa lệnh zoom theo đơn vị"]
  D --> E["GardenCamera.step với thời gian giây"]
  E --> F["Áp dụng pose, FOV và aspect đang hiển thị"]
  F --> G["Cập nhật ma trận rồi chiếu nhãn và picking"]
  G --> H["Dựng khung hình"]
  C --> I["Mục tiêu mất: bỏ inspect, dùng walk"]
  I --> D
```

Với engine có physics tick tách render, vị trí trọng tâm nên là vị trí trình bày đã được nội suy nhất quán với mesh. Bám vào transform physics cập nhật 30 lần/giây trong khi mesh được nội suy 120 lần/giây có thể làm camera rung tương đối với vật, dù công thức bán rã đúng.

Một adapter three.js tối thiểu cho kết quả `out` từ `step` là:

```javascript
// Integration sketch, not a second standalone program.
// camera is a THREE.PerspectiveCamera owned exclusively by this adapter.
camera.position.set(out.camera.x, out.camera.y, out.camera.z);
camera.up.set(0, 1, 0);
camera.lookAt(out.center.x, out.center.y, out.center.z);
camera.fov = out.fovDeg;   // vertical degrees in this API
camera.aspect = out.aspect;
camera.zoom = 1;          // avoid a second, hidden lens multiplier
camera.updateProjectionMatrix();
camera.updateMatrixWorld(true);
```

Tài liệu three.js định nghĩa `fov` theo độ dọc, có `zoom` riêng và cung cấp `getEffectiveFOV()` để xét hiệu lực của zoom. Thay đổi tham số phép chiếu cần cập nhật ma trận. Mẫu trên giữ `zoom = 1` vì giá trị xuất ra đã là FOV hữu hiệu mong muốn; không nhân đôi hiệu ứng bằng một `zoom` còn sót. [PerspectiveCamera](https://threejs.org/docs/pages/PerspectiveCamera.html)

Không đồng thời cho `OrbitControls` hoặc một camera controller khác ghi cùng camera mỗi frame. Nếu dùng thư viện điều khiển, hoặc chuyển toàn bộ quyền điều khiển cho nó, hoặc viết adapter trao quyền rõ ràng khi vào/ra chế độ xem cây. `OrbitControls` quản lý orbit, dolly và pan quanh target theo hợp đồng riêng; nó không đơn thuần là một lớp đọc chuột không có trạng thái. [OrbitControls](https://threejs.org/docs/pages/OrbitControls.html)

Với `requestAnimationFrame`, lấy chênh lệch timestamp và đổi mili giây sang giây. Callback không hứa một nhịp cố định 60 Hz và thường bị tạm dừng khi tab chạy nền. Sau khi quay lại, chính sách clamp/cut phải do game lựa chọn, không để một chênh lệch thời gian rất lớn bất ngờ phóng camera qua cả khu vườn. [MDN: requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame)

Khi canvas bị ẩn hoặc viewport cao bằng 0, bỏ qua cập nhật projection/render cho viewport đó. Sau khi có kích thước hợp lệ, lấy aspect của vùng dựng cảnh thực tế, không phải màn hình vật lý hoặc kích thước toàn cửa sổ có thanh bên. Mỗi viewport chia màn hình cần controller hoặc ít nhất trạng thái lens, aspect, trọng tâm và input owner riêng.

## 10. Thử nghiệm trải nghiệm, không chỉ thử công thức

### 10.1. Thiết kế một vòng thử có thể đối chiếu

Chuẩn bị cùng một lộ trình trong vườn, cùng chậu cây, cùng kích thước viewport và cùng mức UI che phủ. Ghi ít nhất:

- Thời điểm chọn/hủy xem cây và lúc chuyển chế độ thực sự.
- FOV đích, FOV đang hiển thị, aspect và chủ sở hữu camera mỗi frame lấy mẫu.
- Tọa độ NDC hoặc bounding rectangle của nhãn bắt buộc.
- Lý do fallback, clamp và cut, thay vì chỉ ghi “camera lỗi”.
- Chuỗi lệnh zoom đã chuẩn hóa và đơn vị của chúng.

Chạy các ca độc lập: 30/60/120 Hz, viewport ngang/dọc, resize giữa chuyển tiếp, cây mất giữa chuyển tiếp, giữ input zoom tại biên rồi đảo hướng, mở UI chặn chuột và quay lại từ tab nền. Đừng cộng các ca thành một timeline rồi quy mọi khác biệt cho tốc độ render.

Đối với kiểm tra không phụ thuộc chia bước, dùng cùng một đích đứng yên và cùng tổng thời gian dưới ngưỡng clamp như harness. Đối với input/đích chuyển động, dùng timestamp và định nghĩa quy tắc lấy mẫu trước khi so sánh; không kết luận sai rằng mọi khác biệt đều là lỗi công thức bán rã.

### 10.2. Sự thoải mái là một yêu cầu riêng

Không dùng “chuyển càng mượt càng tốt” làm tiêu chí duy nhất. Chuyển chậm có thể khiến người chơi mất quyền nhìn lâu hơn. Auto-FOV theo tốc độ di chuyển, zoom bật/tắt nhanh hoặc dịch tâm liên tục giữa nhiều vật có thể khó chịu dù không có giật số học.

Cho phép điều chỉnh hoặc tắt chuyển lens tự động không thiết yếu, giữ FOV người chơi đã chọn trong chế độ di chuyển, cung cấp nút hủy và tránh yêu cầu đọc chữ trong khi camera còn đổi mạnh. Khi cung cấp chế độ giảm chuyển động, hãy xác định rõ hiệu ứng nào bị tắt, hiệu ứng nào là thiết yếu và cách thông tin vẫn được truyền đạt. Một lần cut có thể phù hợp ở một cảnh, nhưng không tự động là phương án tốt nhất cho mọi người.

W3C giải thích nguyên tắc cho phép vô hiệu hóa chuyển động do tương tác khi nó không thiết yếu và lưu ý ảnh hưởng tới người nhạy cảm với chuyển động. Bài vận dụng nguyên tắc đó vào tùy chọn trình bày của nguyên mẫu, không tuyên bố chỉ một tùy chọn camera đã làm trò chơi tuân thủ toàn bộ WCAG. [W3C: Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions)

Không dùng làm mờ hậu kỳ để che một chuyển động camera không tốt. Bảng tên quan trọng phải vẫn có cách đọc rõ khi hiệu ứng đó tắt. Tương tự, đừng thay đổi luật tương tác chỉ vì người chơi thu FOV hẹp hơn, trừ khi luật chơi đã cố ý thiết kế và giải thích điều đó.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân cần kiểm tra | Cách sửa hoặc thử để phân biệt |
|---|---|---|
| Kéo thanh FOV nhưng ảnh thay đổi khác dự kiến | Có hệ số `zoom` hoặc controller khác còn hoạt động | Log FOV hữu hiệu và mọi nguồn ghi; đặt một owner, loại multiplier ẩn |
| Thu nhỏ xong phải cuộn ngược nhiều lần mới phản hồi | Tích lũy lệnh vượt biên ở một biến không clamp | Lưu đích đã clamp hoặc chống tích lũy vượt biên; kiểm tra đảo hướng ngay tại biên |
| Zoom nhanh/chậm theo Hz | Áp dụng cùng lệnh trên sự kiện nhiều frame, hoặc coi vận tốc là lượng trên frame | Gắn đơn vị cho input, tiêu thụ sự kiện một lần và nhân `dt` chỉ với vận tốc |
| 60° nhìn sai hẳn | Truyền độ vào `tan`, hoặc nhầm FOV toàn phần với nửa góc | Đối chiếu miền nhìn chuẩn `H(12) ≈ 13,8564` ở FOV dọc 60° |
| Chỉ màn hình dọc cắt mất bảng | Chính sách giữ FOV dọc không bảo đảm chiều ngang | Giải hai ràng buộc fit; báo không khả thi và đổi bố cục/khoảng cách |
| Chậu cây trượt khỏi con trỏ khi zoom | Chỉ đổi lens quanh tâm khung hoặc bù neo bằng trạng thái đích | So sánh giao điểm trước/sau theo cùng camera hiển thị và cùng mặt phẳng |
| Bấm nhãn này nhưng chọn vật khác | Picking dùng camera đích còn render dùng camera đã lọc | Dùng một snapshot camera cuối frame cho chiếu nhãn, picking và render |
| Camera rung quanh một đối tượng đứng yên tương đối | Mesh và trọng tâm lấy từ hai thời điểm mô phỏng khác nhau | Bám cùng pose trình bày đã nội suy; loại lớp smoothing trùng |
| Mất cây làm camera nhận `NaN` | Tham chiếu đích hỏng hoặc điểm rỗng vẫn được đưa vào nội suy | Xác thực trước phép toán; hủy yêu cầu và fallback về điểm hợp lệ |
| Thu FOV làm nhãn lớn nhưng nền “khác dolly” | Đang nhầm phép đổi lens với tịnh tiến | Đo ít nhất hai vật ở hai độ sâu theo phép tính ở mục 3.4 |
| Chuyển mượt nhưng không bao giờ “xong sau 0,2 giây” | Bán rã bị hiểu nhầm thành thời lượng hoàn thành | Dùng điều kiện sai số để kết thúc hoặc chọn chuyển có thời lượng rõ ràng |
| Resize làm ảnh méo hoặc picking lệch | Aspect lấy từ toàn cửa sổ, projection hoặc matrix world chưa cập nhật | Lấy kích thước viewport hữu hiệu, áp dụng state rồi cập nhật ma trận trước các phép chiếu |

Khi chẩn đoán, hãy tắt lần lượt nguồn tự động để xác định ai đang ghi trạng thái, nhưng giữ nguyên một ca tái hiện. Thay FOV, tốc độ lọc, khoảng cách và target cùng lúc có thể làm hình trông khá hơn mà không biết nguyên nhân cũ nằm ở đâu.

## Bài thực hành

### Bài 1 — Phóng đại đúng tỉ lệ

Camera phối cảnh có FOV dọc `70°`, không đổi vị trí và aspect. Một nhãn phẳng vuông góc trục nhìn cần lớn gấp `1,5` lần. Tính FOV dọc mới bằng công thức theo `q`, làm tròn hai chữ số. Giải thích vì sao chia trực tiếp `70/1,5` không phải phép giải chính xác.

### Bài 2 — Fit và nhánh không khả thi

Vùng cần đọc rộng 10, cao 4, nằm trên mặt phẳng song song màn hình cách camera 12. Vùng an toàn đối xứng bằng 80% mỗi chiều, FOV tối đa 85°. Tính kết quả cho aspect `16/9` và `9/16`. Với trường hợp dọc, nếu được phép chỉ tăng khoảng cách, hãy tính khoảng cách tối thiểu tại FOV 85°. Không thay FOV trần hoặc số liệu vùng để làm bài có vẻ đạt.

### Bài 3 — Duy trì điểm neo

Trong hệ tọa độ của bài, camera ở `(0,0,12)`, FOV 60°, aspect `16/9`. Con trỏ tại NDC `(0.5,-0.25)` trỏ xuống mặt phẳng `z=0`. Zoom để `q` giảm một nửa. Tính lượng dịch tâm X/Y để giữ điểm thế giới cũ dưới con trỏ; kiểm tra lại bằng `projectNdc`.

### Bài 4 — Chuyển tiếp và thời gian bị cắt

Trọng tâm ban đầu có `x=0`, đích đứng yên có `x=8`, bán rã 0,1 giây. Tính X sau hai bước 0,1 giây. Sau đó so sánh với một bước `dt=0,2` qua `GardenCamera.step`, vốn có `maxStep=0,1`. Hai kết quả có phải bằng nhau không? Viết một assertion phân biệt chính sách bỏ thời gian với công thức không clamp.

### Bài 5 — Trao quyền giữa UI và camera

Người chơi đang xem cây A, zoom vào đến biên, rồi mở một panel cuộn mô tả. Con trỏ nằm trên panel; sau đó cây A bị xóa khỏi cảnh. Viết bảng sự kiện gồm owner input, mode camera, đích trọng tâm, việc tiêu thụ wheel và hành vi hủy. Nêu rõ thao tác nào phải còn dùng được khi chuyển lens tự động bị tắt.

### Bài 6 — Phép thử có thể bác bỏ tuyên bố

Một đồng đội nói: “Harness không khác ở 30 và 144 Hz, vậy mọi đường camera đều không phụ thuộc frame rate.” Hãy nêu hai trường hợp nằm ngoài chứng cứ của harness và thiết kế một ca thử cụ thể cho mỗi trường hợp. Ít nhất một ca phải có đích chuyển động hoặc input có timestamp; ít nhất một ca phải có stall vượt `maxStep`.

### Đáp án gợi ý bài thực hành

Hãy tự làm trước khi mở đáp án; nếu kết quả khác, đối chiếu đơn vị, FOV ngang/dọc và việc dùng nửa/toàn kích thước trước khi chỉnh code.

<details>
<summary>Gợi ý và kết quả của sáu bài tập</summary>

**Bài 1.** `q0 = tan(35°)`, `q1 = q0/1.5`; FOV mới bằng `2 atan(q1)`, khoảng `50,05°` khi làm tròn hai chữ số. Chia góc trực tiếp giả định kích thước ảnh tỉ lệ nghịch với số độ, trong khi ở đây nó tỉ lệ nghịch với tangent của nửa góc. Kiểm tra bằng tỉ số `q0/q1 = 1.5`, không bằng tỉ số hai số đo độ.

**Bài 2.** Landscape cần `q = 0.29296875`, FOV dọc khoảng `32,658°`; portrait cần `q = 25/27`, FOV dọc khoảng `85,595°`. Chỉ landscape khả thi ở `d=12` với trần 85°. Khoảng cách tối thiểu cho portrait là `max(4/(2×0.8×tan42.5°), 10/(2×(9/16)×0.8×tan42.5°))`, khoảng `12,126` đơn vị khi làm tròn ba chữ số. Đây mới là giải hình học; phải kiểm tra đường lùi có trống và clipping có còn hợp lệ.

**Bài 3.** `Δcx ≈ +3.0792`, `Δcy ≈ -0.8660`. Camera mới ở `(3.0792,-0.8660,12)` và tâm nhìn dịch cùng lượng đó. Điểm thế giới trước zoom có `x ≈ 6.1584`, `y ≈ -1.7321`, `z=0`; khi chiếu bằng FOV mới nó vẫn cho NDC `(0.5,-0.25)`. Dấu Y âm giữ điểm nằm ở nửa dưới, không phải tọa độ pixel trên-trái.

**Bài 4.** Không clamp, sau 0,1 giây X là 4; sau 0,2 giây X là 6. Qua một bước 0,2 giây bị clamp còn 0,1, X chỉ là 4. Kết quả khác nhau là đúng với chính sách mẫu. Có thể kiểm tra `near(out.usedDt,0.1)` và `near(out.center.x,4)`. Muốn tiến đúng 0,2 giây phải đổi chính sách hoặc chia thành các bước được phép, không sửa công thức bán rã để che sự khác biệt.

**Bài 5.** Khi panel có quyền wheel, wheel chỉ cuộn panel, không gọi `zoomStops`. Trước khi cây mất, camera có thể giữ trạng thái xem nhưng UI vẫn có nút hủy. Khi cây mất, hủy yêu cầu A, giải phóng owner, chuyển về walk với điểm đại diện người chơi hợp lệ; nếu UI vẫn mở thì UI tiếp tục sở hữu wheel. Cây xuất hiện lại không tự tái kích hoạt inspect. Một bảng đầu ra hợp lệ là:

| Sự kiện | Owner input wheel | Mode camera | Đích trọng tâm | Hành vi hủy |
|---|---|---|---|---|
| Đang xem A, chưa mở panel | Camera | inspect | Nhãn A hợp lệ | Nút hủy trả về walk |
| Mở panel, con trỏ trên panel | UI | inspect | Nhãn A hợp lệ | Nút hủy vẫn truy cập được; wheel chỉ cuộn UI |
| A bị xóa, panel còn mở | UI | walk ở bước kế | Điểm người chơi hợp lệ | Tự hủy yêu cầu A; không gọi zoom từ wheel |
| A xuất hiện lại | UI nếu panel còn sở hữu | walk | Điểm người chơi hợp lệ | Chỉ một lựa chọn mới của người chơi mới vào inspect |

Khi tắt lens tự động, vẫn phải đọc được mô tả bằng UI hoặc lệnh zoom thủ công đã cho phép; không được khóa đường truy cập thông tin vào một hiệu ứng bắt buộc.

**Bài 6.** Ca một: đích chuyển từ X=0 sang X=4 ở timestamp 0,235 giây; replay cùng event timeline và mô tả cách lấy mẫu tại 30/144 Hz, đo sai số thay vì hứa kết quả bit-identical. Có thể thêm nội suy mẫu đích nếu đó là hợp đồng sản phẩm. Ca hai: chèn một bước 0,6 giây so với sáu bước 0,1 giây; mẫu chỉ dùng 0,1 giây trong ca đầu nên hai kết quả cố ý khác. Cần xác định muốn bỏ thời gian, mô phỏng bù hay cut khi quay lại; mỗi cách phải được kiểm thử theo tuyên bố riêng.

</details>

Trước khi ghép vào nguyên mẫu, hãy tự trả lời thêm: biến nào là FOV hữu hiệu, ai có quyền ghi nó, camera picking có đúng là camera đang thấy không, và hệ thống báo gì khi không thể giữ toàn bộ nội dung trong khung? Nếu chưa trả lời được, tăng thêm easing chỉ làm lỗi khó quan sát hơn.

## Câu hỏi tự kiểm tra

1. Vì sao đặt `PerspectiveCamera.focus` bằng khoảng cách tới cây không tự làm camera xoay hoặc đặt nhãn ở giữa khung?
2. Với camera trực giao giữ nguyên miền nhìn, đưa camera lại gần một cây có làm cây lớn hơn không? Điều gì vẫn có thể đổi?
3. Vì sao giữ FOV dọc khi resize không bảo đảm giữ đủ thông tin bên trái/phải?
4. Một lệnh wheel đã chuẩn hóa thành 0,25 stop khác gì trục gamepad 0,25 stop/giây về cách dùng `dt`?
5. Vì sao picking bằng camera đích có thể sai dù mọi phép toán trên camera đích đều chính xác?
6. Bán rã 0,2 giây có hứa lens đến đúng đích sau 0,2 giây không? Khi nào so sánh nhiều cách chia thời gian là hợp lệ?
7. Vì sao cần tách “tính được FOV để fit” khỏi “đọc được nhãn trong cảnh thực”?

<details>
<summary>Đáp án bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** `focus` có nghĩa riêng trong API, liên quan stereo/độ sâu trường ảnh chứ không phải owner của transform hay bố cục. Cần đặt pose và chính sách trọng tâm đúng; dùng chung tên “focus” cho nhiều trạng thái không tạo ra liên kết hình học.

**Câu 2.** Không, kích thước chiếu trực giao theo miền nhìn chứ không giảm theo khoảng cách. Clipping, vật che khuất và quan hệ vị trí với hình học vẫn có thể đổi; vì vậy “không đổi kích thước” không có nghĩa “không có tác dụng nào”.

**Câu 3.** FOV ngang còn phụ thuộc aspect. Viewport dọc hẹp hơn làm hai bên thu lại dù chiều cao miền nhìn ở cùng độ sâu không đổi; phải giải lại ràng buộc đóng khung hoặc đổi bố cục.

**Câu 4.** 0,25 stop trên sự kiện là một lượng, tiêu thụ đúng một lần, không nhân `dt`. 0,25 stop/giây là vận tốc nên lượng trong bước bằng `0.25 * dt`; dùng sai đơn vị gây zoom phụ thuộc nhịp hoặc mức trễ.

**Câu 5.** Người chơi trỏ vào hình chiếu của camera đã lọc đang render. Camera đích có pose/lens khác nên cùng tọa độ con trỏ có thể tạo tia khác; phải dùng cùng snapshot camera cuối frame cho cả hai việc.

**Câu 6.** Không; sau một bán rã sai số còn một nửa với đích đứng yên. So sánh hợp lệ cần cùng đích, cùng tổng thời gian được sử dụng và không có clamp khác nhau; đích động hay lấy mẫu input khác đòi một hợp đồng replay riêng.

**Câu 7.** Fit đồng phẳng chỉ giải bất đẳng thức hình học trong giả định của nó. Che khuất, near plane, vùng UI lệch tâm, cỡ chữ thực và chuyển động còn chưa được giải; phải kiểm tra phép chiếu thật và thử đọc, không coi `feasible=true` là bảo đảm trải nghiệm.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ lệnh đang đổi FOV, dolly, miền trực giao hay ảnh hậu kỳ; không để tên “zoom” che khác biệt.
- [ ] Xác nhận FOV toàn phần, trục ngang/dọc, độ/radian và aspect của đúng viewport trước phép tính.
- [ ] Đối chiếu miền nhìn tại FOV 60°, độ sâu 12 với giá trị chuẩn trong bài.
- [ ] Kiểm tra mỗi nguồn input có đơn vị và wheel chỉ được tiêu thụ một lần bởi owner hợp lệ.
- [ ] Thử chạm cả hai biên lens rồi đảo hướng; không có phần lệnh vượt biên phải “trả nợ”.
- [ ] Chỉ một nơi ghi camera; nhãn, picking và render đọc cùng pose/lens đã cập nhật ma trận.
- [ ] Kiểm tra riêng resize ngang/dọc và nhánh fit không khả thi; không đổi cờ thất bại thành thành công sau clamp.
- [ ] Kiểm tra mất cây, tọa độ không hữu hạn và việc cây trở lại không tự tái vào inspect.
- [ ] So sánh các nhịp cập nhật với đích cố định dưới ngưỡng clamp, rồi thử stall như một ca khác có kỳ vọng riêng.
- [ ] Với zoom giữ neo, chiếu lại cùng điểm thế giới bằng camera hiển thị; thử riêng nhánh không có mặt phẳng hợp lệ.
- [ ] Xác nhận người chơi vẫn hủy xem cây và đọc mô tả được khi tắt chuyển lens tự động không thiết yếu.
- [ ] Ghi rõ ca nào chỉ chạy số học, ca nào đã thử engine/hình ảnh/người dùng; không suy diễn 1.866 checks thành bằng chứng thoải mái thị giác.

## Tài liệu tham khảo

Các nguồn sau được đối chiếu khi soạn bài. Chúng mô tả API hoặc nguyên tắc nền; số liệu khu vườn, controller và bộ kiểm thử là ví dụ học tập của bài, không phải benchmark hoặc bảo đảm trải nghiệm của các thư viện.

1. [three.js — PerspectiveCamera](https://threejs.org/docs/pages/PerspectiveCamera.html): phân biệt `fov`, `aspect`, `zoom`, FOV hữu hiệu và ý nghĩa của `focus`; đối chiếu theo phiên bản thư viện dự án sử dụng.
2. [three.js — OrthographicCamera](https://threejs.org/docs/pages/OrthographicCamera.html): miền chiếu trực giao, hệ số zoom và việc cập nhật projection.
3. [three.js — OrbitControls](https://threejs.org/docs/pages/OrbitControls.html): ví dụ một controller có trạng thái riêng quanh target; hữu ích khi xác định quyền sở hữu camera.
4. [MDN — Element: wheel event](https://developer.mozilla.org/en-US/docs/Web/API/Element/wheel_event): ngữ nghĩa wheel và kiểm tra dữ liệu đầu vào trước khi quy đổi thành lệnh game.
5. [MDN — Window: requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): timestamp và vòng lặp trình bày của trình duyệt; không giả định nhịp 60 Hz cố định.
6. [W3C — Understanding SC 2.3.3: Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions): nguyên tắc tắt chuyển động không thiết yếu và hỗ trợ lựa chọn của người dùng; không thay thế đánh giá đầy đủ khả năng tiếp cận của trò chơi.
