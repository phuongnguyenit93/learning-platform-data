# Nội suy tuyến tính, đường cong và làm mượt giá trị

> **Trọng tâm bài học:** phân biệt phép trộn giữa các mốc, đường hình học và cách trạng thái đang có bám theo một đích. **Nguyên tắc cốt lõi:** chọn công thức từ hợp đồng về thời gian, quãng đường và quyền sở hữu dữ liệu; một hiệu ứng nhìn mềm không được tự thay đổi thời điểm luật chơi công nhận kết quả.

## Mục tiêu học tập

- Tính nội suy và nội suy ngược, phân biệt hệ số không đơn vị với thời gian tính bằng giây.
- Dùng mốc bắt đầu và thời lượng để tạo chuyển tiếp kết thúc theo lịch đã chọn.
- Phân biệt đường hình học với đường thay đổi tiến độ theo thời gian.
- Thiết kế bộ bám đích bằng thời gian bán rã thay vì một tỷ lệ cố định mỗi frame.
- Kiểm chứng đầu mút, đổi đích và kết quả khi chia thời gian thành các bước khác nhau.

Trong nguyên mẫu game, nội suy xuất hiện ở vị trí camera, thanh máu, độ sáng đèn, độ mở cửa, hướng nhìn và giao diện. Những trường hợp đó có thể trông giống nhau nhưng có hợp đồng khác nhau. Cửa cần mở trong 0,8 giây là một chuyển tiếp có thời hạn. Camera cần đuổi theo nhân vật là một bộ lọc liên tục. Vật thể đi 3 mét mỗi giây trên đường cong lại đặt yêu cầu về tốc độ theo quãng đường. Không có một cách gọi `lerp` duy nhất giải quyết đúng cả ba.

Bài dùng số thực và vector hai chiều; giây là đơn vị thời gian, mét là đơn vị vị trí minh họa. Mã JavaScript chạy độc lập bằng Node.js để kiểm tra toán và lịch cập nhật, không phải bộ vật lý hay bộ dựng hình của engine.

## 1. Nội suy tuyến tính là phép trộn theo một hệ số

Với hai giá trị `a`, `b` cùng loại và cùng đơn vị:

\[
L(a,b,u)=(1-u)a+ub=a+(b-a)u.
\]

`u` không có đơn vị. Khi `u=0`, kết quả là `a`; khi `u=1`, kết quả là `b`. Nếu `0≤u≤1`, kết quả số vô hướng nằm trong đoạn nối hai đầu mút. Công thức không đòi `a<b`: đi từ 90 xuống 30 vẫn dùng cùng phép tính.

| Đầu mút | Hệ số | Phép tính | Kết quả |
| --- | ---: | --- | ---: |
| 2 m → 10 m | 0 | `2 + 8 × 0` | 2 m |
| 2 m → 10 m | 0,25 | `2 + 8 × 0,25` | 4 m |
| 2 m → 10 m | 0,75 | `2 + 8 × 0,75` | 8 m |
| 90% → 30% | 0,5 | `90 + (30 − 90) × 0,5` | 60% |
| 2 m → 10 m | 1,25 | `2 + 8 × 1,25` | 12 m |

Dòng cuối là **ngoại suy**. Công thức vẫn cho kết quả, nhưng cho phép điều đó hay không là quyết định của API hoặc thiết kế. Một engine có thể chặn hệ số vào `[0,1]`, engine khác cung cấp cả phiên bản có chặn và không chặn. Không suy hành vi chỉ từ tên hàm.

Trong bài, `lerpRaw` không chặn; `sampleTween` chặn tiến độ. Phân biệt bằng tên giúp kiểm tra ý định. Không âm thầm chặn mọi dữ kiện sai: `NaN`, vô cực hoặc thời lượng âm cần được từ chối thay vì biến thành hiệu ứng trông hợp lệ.

### Vector và nội suy ngược

Với `A=(1,2)`, `B=(9,6)`, nội suy từng thành phần ở `u=0,25` cho `(3,3)`. Khi các đầu mút cố định, thay đổi `u` đều theo thời gian cho chuyển động đều trên **đoạn thẳng** ấy. Nếu đầu mút di động hoặc `u` không tuyến tính theo thời gian, không còn đủ cơ sở kết luận tốc độ không đổi.

Nội suy ngược tìm hệ số của một giá trị `x`:

\[
u=\frac{x-a}{b-a}.
\]

Trong khoảng nhiệt độ minh họa từ 20 đến 80, giá trị 35 cho `u=0,25`. Có thể dùng `u` để trộn màu hoặc độ sáng; nhưng nội suy thành phần RGB không tự bảo đảm độ sáng cảm nhận thay đổi đều, vì còn phụ thuộc không gian màu.

Nếu `a=b`, mẫu số bằng 0. Phải chọn hợp đồng: báo lỗi vì khoảng không có độ dài, hoặc trả một giá trị quy ước có giải thích. Không chia rồi để `Infinity`/`NaN` lan vào transform. Khi ánh xạ miền, viết rõ hai bước: tìm `u`, rồi dùng `u` nội suy giá trị đầu ra. Chặn `u` chỉ khi muốn giới hạn miền đầu ra.

## 2. Một chuyển tiếp có thời lượng phải giữ nguyên hai mốc

Bảng nhiệm vụ dịch từ `x=−4` m sang `x=6` m trong `D=0,8` s. Ghi vị trí bắt đầu khi nhận lệnh, rồi tính:

\[
u=\operatorname{clamp}\left(\frac{t-t_0}{D},0,1\right),\qquad x=L(x_0,x_1,u).
\]

Ở `t−t0=0,2` s, `u=0,25`, nên `x=−1,5` m. Tại hoặc sau 0,8 s, tiến độ chặn về 1 và vị trí trả đúng đích của hợp đồng này.

`x0` không đổi trong suốt chuyển tiếp. Nếu mỗi frame dùng vị trí hiện tại làm đầu mút rồi đưa tiến độ toàn cục vào, ta hợp thành nhiều phép trộn khác nhau, không còn đánh giá cùng một đường thời gian.

```text
Chuyển tiếp theo lịch:
  start = vị trí tại lúc bắt đầu
  mỗi lần lấy mẫu: value = lerp(start, end, elapsed / duration)

Một bộ bám đích khác bản chất:
  mỗi lần cập nhật: value = lerp(value, end, weight)
```

Hai cách đều có thể hữu ích. Sai lầm là viết cách thứ hai nhưng hứa với người thiết kế hành vi của cách thứ nhất.

### Đồng hồ, hoàn thành và đổi lệnh

Một hợp đồng còn phải xác định:

- `elapsed` dùng giờ gameplay hay giờ thực? Khi pause, bảng có tiếp tục mở không?
- Lệnh mới đến giữa chuyển tiếp thì nối hàng, hủy, đảo chiều hay bắt đầu từ giá trị đang hiển thị?
- Hoàn thành cần phát sự kiện một lần hay chỉ trả trạng thái `done` mỗi lần lấy mẫu?
- Thời lượng bằng 0 có nghĩa chuyển tức thì hay cấu hình sai?

Mẫu trong bài yêu cầu thời lượng dương; thời gian đã trôi âm được xem là trước khi bắt đầu; `done` là dữ liệu suy ra, không tự phát callback. Nếu hệ thống muốn chuyển tức thì, xử lý nhánh đó trước khi chia thời lượng.

Khi đổi lệnh, lấy giá trị hiển thị tại thời điểm đổi làm mốc mới giúp **liên tục vị trí**, nhưng vận tốc có thể nhảy. Muốn bảo toàn cả vận tốc, cần mô hình có điều kiện đạo hàm, chẳng hạn đoạn Hermite hoặc bộ động lực có trạng thái vận tốc. Chỉ nói “đổi đích mượt” chưa xác định yêu cầu này.

## 3. Đường tiến độ điều khiển nhịp, không nhất thiết đổi quỹ đạo

Đặt hàm `e(u)` giữa đồng hồ và phép trộn:

\[
x=L(a,b,e(u)).
\]

Nếu `e(0)=0`, `e(1)=1`, chuyển tiếp vẫn đi từ `a` đến `b`. Với vector vị trí và `e(u)` trong `[0,1]`, đường đi vẫn trên đoạn thẳng. Đổi easing không tự tạo đường vòng quanh vật cản; nó đổi nhịp đi trên đoạn ấy.

Đường bậc ba thường dùng là:

\[
e(u)=3u^2-2u^3.
\]

Hàm tăng từ 0 đến 1, có đạo hàm `e′(u)=6u(1−u)` bằng 0 ở hai đầu. Ghép nó với trạng thái đứng yên trước và sau chuyển tiếp làm vị trí và vận tốc liên tục. Gia tốc ở biên vẫn có thể nhảy; “smooth” không có nghĩa mọi cấp đạo hàm đều liên tục.

| `u` | Tuyến tính `u` | Smoothstep `3u²−2u³` |
| ---: | ---: | ---: |
| 0 | 0 | 0 |
| 0,25 | 0,25 | 0,15625 |
| 0,5 | 0,5 | 0,5 |
| 0,75 | 0,75 | 0,84375 |
| 1 | 1 | 1 |

Đường bậc năm `6u⁵−15u⁴+10u³` còn có đạo hàm bậc hai bằng 0 ở hai đầu. Nó hữu ích khi điều kiện gia tốc ở điểm nối có ý nghĩa, không mặc định tốt hơn cho mọi nút bấm hay camera.

Vận tốc thực theo thời gian là:

\[
\frac{dx}{dt}=\frac{b-a}{D}\,e'(u).
\]

Tăng thời lượng gấp đôi với cùng curve làm vận tốc tại cùng tiến độ giảm một nửa. Hệ số của đường cong không phải số mét mỗi giây.

### Vượt đích và miền dữ liệu

Easing có thể cố ý nhỏ hơn 0 hoặc lớn hơn 1 để tạo nảy. Với vị trí trang trí có thể chấp nhận; với alpha hoặc tỷ lệ tiến độ có thể vi phạm miền dữ liệu. Chặn hệ số trước phép trộn làm mất cú nảy; chặn kết quả sau phép trộn làm biến đổi hình dạng curve. Chọn nơi chặn có chủ đích.

Đừng lấy curve cho scale rồi dùng nguyên nó cho số máu thật. Luật có thể trừ máu ngay lập tức trong khi thanh hiển thị đuổi theo. Giá trị hiển thị không được dùng lại để kiểm tra nhân vật còn sống.

## 4. Đường hình học và tốc độ dọc đường là hai bài toán

Bézier bậc ba có hai đầu `P0`, `P3` và hai điểm điều khiển `P1`, `P2`:

\[
B(u)=(1-u)^3P_0+3(1-u)^2uP_1+3(1-u)u^2P_2+u^3P_3.
\]

Đường đi qua `P0`, `P3`; **không nói chung đi qua `P1`, `P2`**. Điểm điều khiển định hình đường. Tiếp tuyến đầu là `3(P1−P0)`, cuối là `3(P3−P2)`. Nếu vector tiếp tuyến bằng 0, không lấy hướng bằng cách chuẩn hóa nó.

Có thể tính Bézier bằng nhiều bước lerp, gọi là cách dựng de Casteljau. Tài liệu chính thức của Godot minh họa cách dựng và công cụ đường cong. [Godot: Beziers, curves and paths](https://docs.godotengine.org/en/stable/tutorials/math/beziers_and_curves.html).

Với `P0=(0,0)`, `P1=(0,2)`, `P2=(4,2)`, `P3=(4,0)`, tại `u=0,5` có điểm `(2; 1,5)`. Mã viết `{x: 2, y: 1.5}`; dấu chấm phẩy trong diễn giải giúp không nhầm dấu phẩy thập phân với dấu phân cách tọa độ.

Nếu `u` tăng đều trong 2 giây, vật đi hết đường trong 2 giây, nhưng quãng đường trong từng khoảng 0,1 giây thường không bằng nhau:

\[
v(t)=|B'(u)|\frac{du}{dt}.
\]

Muốn tốc độ theo chiều dài gần hằng số, có thể lập bảng chiều dài tích lũy từ các mẫu đủ dày, tìm tham số theo quãng đường rồi đánh giá curve. Độ chính xác phụ thuộc cách lấy mẫu, nhất là đoạn uốn nhiều. Một bảng ít điểm không bảo đảm tốc độ chính xác tuyệt đối.

Hai lớp cần tách:

1. `B(u)` quyết định **hình dạng đường đi**.
2. `u=e(t/D)` quyết định **nhịp chạy tham số**.

Nếu đã ánh xạ gần đều theo chiều dài rồi áp easing lên quãng đường, vật sẽ chủ động tăng/giảm tốc. Điều đó có thể đúng thiết kế; ghi rõ muốn đều theo quãng đường hay giảm tốc ở đích.

## 5. Làm mượt đuổi theo đích không phải chuyến đi có ngày đến

Xét cập nhật lặp:

\[
x_{n+1}=L(x_n,b,q).
\]

Với đích `b` cố định và `0<q<1`, sai số sau `n` lần là:

\[
b-x_n=(b-x_0)(1-q)^n.
\]

Sai số giảm theo số lần cập nhật, không theo giây. Với `q=0,1`, sau một giây ở 30 cập nhật còn khoảng `0,9³⁰ ≈ 4,24%` sai số ban đầu; ở 120 cập nhật còn khoảng `0,9¹²⁰ ≈ 0,000323%`. Hai máy thấy camera bám khác nhau.

`q=k×dt` có đưa thời gian vào nhưng chỉ là xấp xỉ rời rạc. Chia một giây thành một bước và mười bước vẫn có thể cho kết quả khác. Nếu `k×dt>1` mà phép trộn không chặn, giá trị còn có thể vượt qua đích.

### Công thức suy giảm mũ

Với đích giữ cố định trong bước cập nhật:

\[
q=1-e^{-\lambda\Delta t},\qquad x_{next}=x+(b-x)q.
\]

`λ` có đơn vị `1/s`; `dt` có đơn vị giây; `λdt` không đơn vị. Với `λ≥0`, `dt≥0`, trọng số trong `[0,1]`, xét theo số thực lý tưởng. Hệ số sai số còn lại qua hai bước nhân nhau:

\[
e^{-\lambda dt_1}e^{-\lambda dt_2}=e^{-\lambda(dt_1+dt_2)}.
\]

Với cùng đích cố định, cùng tổng thời gian và không snap ở giữa, kết quả không phụ thuộc cách chia bước ngoài sai số dấu phẩy động. Godot cũng phân biệt trọng số tuyến tính theo `delta` với suy giảm mũ khi bám đích. [Godot: Interpolation](https://docs.godotengine.org/en/stable/tutorials/math/interpolation.html).

Điều kiện **đích cố định trong bước** rất quan trọng. Nếu mỗi máy lấy mẫu nhân vật di động ở thời điểm khác nhau, chúng lọc những chuỗi đích khác nhau. Không mở rộng kết luận thành “camera có mục tiêu di động giống tuyệt đối ở mọi FPS”. Cần thống nhất đường đích và thời điểm lấy mẫu nếu muốn so sánh chặt.

### Chọn bằng thời gian bán rã

Thay vì nói “tốc độ bám 7”, đặt thời gian bán rã `H`:

\[
\lambda=\frac{\ln 2}{H},\qquad q=1-2^{-dt/H}.
\]

`H=0,25` s nghĩa là mỗi 0,25 giây với đích cố định, khoảng cách còn lại giảm nửa. Camera ở `−4` m, đích `6` m:

| Thời gian | Sai số còn lại | Vị trí camera |
| ---: | ---: | ---: |
| 0 s | 10 m | −4 m |
| 0,25 s | 5 m | 1 m |
| 0,5 s | 2,5 m | 3,5 m |
| 0,75 s | 1,25 m | 4,75 m |
| 1 s | 0,625 m | 5,375 m |

Không có dòng “đến chính xác lúc 1 giây”. Với số thực lý tưởng, sai số chỉ tiến về 0. Trong máy tính có thể làm tròn tới đích hoặc ngừng đổi ở mức nhỏ; không dùng hiện tượng đó làm hợp đồng hoàn thành. Muốn chốt, đặt ngưỡng có đơn vị như `0,001 m`, rồi ghi rõ snap là chính sách thêm. Kiểm tra ngưỡng chỉ ở những lần cập nhật cũng làm thời điểm snap phụ thuộc lịch lấy mẫu.

JavaScript có thể tính `q` bằng `-Math.expm1(-λdt)` để giữ độ chính xác tốt hơn khi tích rất nhỏ so với `1-Math.exp(-λdt)`. Đây là cùng công thức, không phải mô hình chuyển động mới. [MDN: Math.expm1()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/expm1).

## 6. Chọn mô hình theo hợp đồng của đại lượng

| Yêu cầu | Mô hình để bắt đầu | Điều không được tự suy ra |
| --- | --- | --- |
| Alpha 0 → 1 trong 0,8 s | Mốc đầu/cuối và tiến độ thời gian | Tỷ lệ bám mỗi frame kết thúc đúng 0,8 s |
| Camera bám mục tiêu | Suy giảm mũ với bán rã | Camera có tốc độ tối đa cố định |
| Đi tối đa 3 m/s | Giới hạn độ dài bước ở `3×dt` | Hệ số lerp bất kỳ có đơn vị m/s |
| Chuyển động nảy có vận tốc riêng | Spring/damper hoặc curve thiết kế | Bộ lọc bậc một trong bài là lò xo đầy đủ |
| Vẽ giữa hai tick | Nội suy snapshot đã xác nhận | Vị trí được vẽ được dùng lại làm collider |
| Đi đều dọc đường cong | Ánh xạ chiều dài cung gần đúng | Tăng tham số Bézier đều làm tốc độ không đổi |

Bộ suy giảm mũ không giữ vận tốc riêng. Khi đích đổi đột ngột, vị trí vẫn liên tục nếu không snap nhưng vận tốc có thể nhảy. Hàm engine mang tên “smooth”, “damp”, “spring” có thể dùng mô hình khác nhau. Đọc hợp đồng về vận tốc, overshoot, đơn vị tham số và `dt` trước khi thay thế.

### Góc quay và kiểu dữ liệu có ràng buộc

Trộn thẳng từ `350°` tới `10°` cho `180°` ở giữa. Muốn cung ngắn nhất, đưa hiệu góc về miền như `[-180°,180°)`. Hiệu khi đó là `+20°`, điểm giữa tương đương `0°`. Nếu hai hướng cách đúng `180°`, chọn chiều quy ước vì hai cung ngắn bằng nhau.

Không coi quaternion là bốn thanh trượt độc lập rồi mong kết quả luôn là phép quay hợp lệ. Trong 3D dùng phép nội suy quay phù hợp của engine, giữ điều kiện chuẩn hóa. [Godot: Quaternion](https://docs.godotengine.org/en/stable/classes/class_quaternion.html).

### Nội suy hiển thị giữa hai trạng thái vật lý

Mô phỏng bước cố định `h` có thể lưu `previous`, `current` và thời gian chưa đủ một bước `r`. Với `0≤r<h`:

\[
\alpha=r/h,\qquad p_{render}=L(p_{previous},p_{current},\alpha).
\]

Đây là hiển thị trên đoạn lịch sử đã biết, thường trễ xấp xỉ một bước so với thời điểm hiện tại; không dự báo tương lai. Khi dịch chuyển tức thời, đặt cả hai snapshot về điểm mới hoặc reset bộ nội suy theo API engine, thay vì vẽ đường bay xuyên màn hình. Tách `p_render` khỏi trạng thái va chạm. [Godot: Physics interpolation introduction](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html).

## 7. Ví dụ hoàn chỉnh: trạm quan sát với ba hợp đồng

### Đề bài và đầu ra

Sau khi người chơi chọn một trạm đã được luật xác nhận:

1. Thẻ thông tin hiện alpha 0 → 1 trong 0,8 giây theo smoothstep.
2. Biểu tượng trang trí bay trên Bézier từ `(0,0)` đến `(4,0)` trong 2 giây. Bản này **không hứa tốc độ đều theo quãng đường**.
3. Camera bắt đầu `x=−4` m, bám trạm `x=6` m, bán rã 0,25 giây.
4. Đến 2 giây thẻ và biểu tượng hoàn tất theo lịch; camera không quyết định việc chọn trạm thành công.
5. Đầu vào phải hữu hạn; `dt` âm, thời lượng hoặc bán rã không dương bị từ chối. `dt=0` không đổi camera.

Mã xuất bảng để nối renderer sau, kiểm tra phân chia thời gian và đổi đích. Mọi tọa độ thuộc cùng không gian minh họa. Chưa có chuột, âm thanh, collision hay engine.

Lưu khối sau thành `tram-quan-sat.mjs`, chạy `node tram-quan-sat.mjs`. Không cần cài package. Kiểm tra nằm trong tệp để người học có thể sửa một công thức rồi xem lỗi bị bắt.

```mermaid
flowchart TD
    A["Lệnh chọn trạm đã được luật xác nhận"] --> B["Chụp mốc đầu và thời điểm bắt đầu"]
    B --> C["Đồng hồ hiển thị đã chọn"]
    C --> D["Tiến độ theo thời lượng"]
    D --> E["Smoothstep cho thẻ thông tin"]
    D --> F["Tham số Bézier cho biểu tượng"]
    C --> G["dt và bán rã cho camera"]
    G --> H["Trạng thái camera hiển thị mới"]
    E --> I["Renderer nhận dữ liệu trình bày"]
    F --> I
    H --> I
```

```javascript
import assert from "node:assert/strict";

function finite(name, value) {
  if (!Number.isFinite(value)) {
    throw new TypeError(`${name} phải là số hữu hạn`);
  }
  return value;
}

function positive(name, value) {
  finite(name, value);
  if (value <= 0) throw new RangeError(`${name} phải dương`);
  return value;
}

function nonNegative(name, value) {
  finite(name, value);
  if (value < 0) throw new RangeError(`${name} không được âm`);
  return value;
}

function clamp01(u) {
  finite("u", u);
  return Math.min(1, Math.max(0, u));
}

// Không chặn u: người gọi có quyền yêu cầu ngoại suy.
function lerpRaw(a, b, u) {
  finite("a", a);
  finite("b", b);
  finite("u", u);
  return a + (b - a) * u;
}

function inverseLerpRaw(a, b, value) {
  finite("a", a);
  finite("b", b);
  finite("value", value);
  if (a === b) throw new RangeError("khoảng có độ dài bằng 0");
  return (value - a) / (b - a);
}

function smoothstep01(u) {
  const v = clamp01(u);
  return v * v * (3 - 2 * v);
}

function sampleTween(a, b, elapsed, duration) {
  finite("elapsed", elapsed);
  positive("duration", duration);
  const u = clamp01(elapsed / duration);
  return {
    value: lerpRaw(a, b, smoothstep01(u)),
    progress: u,
    done: elapsed >= duration
  };
}

function point(name, value) {
  if (value === null || typeof value !== "object") {
    throw new TypeError(`${name} phải có x và y`);
  }
  finite(`${name}.x`, value.x);
  finite(`${name}.y`, value.y);
  return value;
}

function lerpPoint(a, b, u) {
  point("a", a);
  point("b", b);
  return { x: lerpRaw(a.x, b.x, u), y: lerpRaw(a.y, b.y, u) };
}

function cubicBezier(p0, p1, p2, p3, u) {
  point("p0", p0);
  point("p1", p1);
  point("p2", p2);
  point("p3", p3);
  const v = clamp01(u);
  const a = lerpPoint(p0, p1, v);
  const b = lerpPoint(p1, p2, v);
  const c = lerpPoint(p2, p3, v);
  return lerpPoint(lerpPoint(a, b, v), lerpPoint(b, c, v), v);
}

function dampHalfLife(current, target, dt, halfLife) {
  finite("current", current);
  finite("target", target);
  nonNegative("dt", dt);
  positive("halfLife", halfLife);
  const weight = -Math.expm1(-Math.LN2 * dt / halfLife);
  return lerpRaw(current, target, weight);
}

function moveTowards(current, target, speed, dt) {
  finite("current", current);
  finite("target", target);
  nonNegative("speed", speed);
  nonNegative("dt", dt);
  const distance = target - current;
  const step = speed * dt;
  return Math.abs(distance) <= step
    ? target
    : current + Math.sign(distance) * step;
}

const path = Object.freeze([
  Object.freeze({ x: 0, y: 0 }),
  Object.freeze({ x: 0, y: 2 }),
  Object.freeze({ x: 4, y: 2 }),
  Object.freeze({ x: 4, y: 0 })
]);

function sampleScene(elapsed, cameraX) {
  nonNegative("elapsed", elapsed);
  finite("cameraX", cameraX);
  const card = sampleTween(0, 1, elapsed, 0.8);
  const pathProgress = clamp01(elapsed / 2);
  return {
    time: elapsed,
    alpha: card.value,
    cardDone: card.done,
    icon: cubicBezier(...path, pathProgress),
    iconDone: elapsed >= 2,
    cameraX
  };
}

// Tính mốc từ chỉ số; đặt mốc cuối đúng bằng total.
// Đích camera giữ cố định ở 6 m trong lần chạy này.
function runAtRate(fps, total) {
  if (!Number.isInteger(fps) || fps <= 0) {
    throw new RangeError("fps phải là số nguyên dương");
  }
  positive("total", total);
  const count = Math.round(fps * total);
  if (count < 1) throw new RangeError("cần ít nhất một bước");
  let previousTime = 0;
  let cameraX = -4;
  for (let i = 1; i <= count; i += 1) {
    const time = i === count ? total : i * total / count;
    cameraX = dampHalfLife(cameraX, 6, time - previousTime, 0.25);
    previousTime = time;
  }
  return sampleScene(total, cameraX);
}

function near(actual, expected, tolerance = 1e-10) {
  assert.ok(Math.abs(actual - expected) <= tolerance,
    `${actual} khác ${expected}`);
}

near(lerpRaw(2, 10, 0.25), 4);
near(lerpRaw(2, 10, 1.25), 12);
near(inverseLerpRaw(90, 30, 60), 0.5);
near(smoothstep01(0.25), 0.15625);
near(sampleTween(-4, 6, 0.2, 0.8).value, -2.4375);
assert.deepEqual(sampleTween(0, 1, 2, 0.8),
  { value: 1, progress: 1, done: true });
assert.deepEqual(sampleTween(0, 1, -1, 0.8),
  { value: 0, progress: 0, done: false });
assert.deepEqual(cubicBezier(...path, 0), path[0]);
assert.deepEqual(cubicBezier(...path, 1), path[3]);
assert.deepEqual(cubicBezier(...path, 0.5), { x: 2, y: 1.5 });
near(dampHalfLife(-4, 6, 0, 0.25), -4);
near(dampHalfLife(-4, 6, 0.25, 0.25), 1);
near(moveTowards(0, 1, 3, 1), 1);
near(moveTowards(0, 10, 3, 1), 3);

const whole = dampHalfLife(-4, 6, 1, 0.25);
const split = dampHalfLife(
  dampHalfLife(-4, 6, 0.3, 0.25), 6, 0.7, 0.25);
near(whole, 5.375);
near(split, whole);

const result30 = runAtRate(30, 2);
const result144 = runAtRate(144, 2);
near(result30.cameraX, result144.cameraX);
near(result30.cameraX, 6 - 10 / 256);
assert.equal(result30.cardDone, true);
assert.equal(result30.iconDone, true);
assert.deepEqual(result30.icon, { x: 4, y: 0 });

// Đổi đích tại mốc rõ ràng: một lịch phát hiện lệnh muộn
// hơn không còn dùng cùng chuỗi đích theo thời gian.
let retargeted = dampHalfLife(-4, 6, 0.5, 0.25);
near(retargeted, 3.5);
retargeted = dampHalfLife(retargeted, -2, 0.25, 0.25);
near(retargeted, 0.75);

assert.throws(() => sampleTween(0, 1, 0, 0), RangeError);
assert.throws(() => inverseLerpRaw(2, 2, 2), RangeError);
assert.throws(() => dampHalfLife(0, 1, -0.1, 0.25), RangeError);
assert.throws(() => dampHalfLife(0, 1, 0.1, 0), RangeError);
assert.throws(() => dampHalfLife(0, NaN, 0.1, 0.25), TypeError);

console.table([0, 0.2, 0.4, 0.8, 1, 2].map(time => {
  const cameraX = dampHalfLife(-4, 6, time, 0.25);
  const s = sampleScene(time, cameraX);
  return {
    seconds: time,
    alpha: s.alpha.toFixed(5),
    iconX: s.icon.x.toFixed(5),
    iconY: s.icon.y.toFixed(5),
    cameraX: s.cameraX.toFixed(5),
    cardDone: s.cardDone,
    iconDone: s.iconDone
  };
}));
console.log("PASS: toán, đầu mút, lịch lấy mẫu và đổi đích");
```

### Đọc kết quả và giải thích thiết kế

Ở 0,2 giây, alpha là `0,15625`, không phải `0,25`. Đó là easing, không phải lệch đồng hồ. Ở 1 giây, biểu tượng tại `(2; 1,5)`, camera tại `5,375` m. Ở 2 giây alpha bằng 1, biểu tượng tại `(4; 0)`, camera tại `5,9609375` m. Camera chưa bằng đích, đúng với hợp đồng suy giảm mũ.

Năm lựa chọn đáng chú ý:

1. **Lấy mẫu từ thời gian đã trôi:** thẻ không tích lũy alpha qua nhiều lần lerp. Cùng thời điểm cho cùng alpha, tiện kiểm tra và điều khiển pause.
2. **Tách curve không gian với tiến độ:** Bézier dùng tham số tuyến tính, thẻ dùng smoothstep. Chỉnh nhịp thẻ không làm đổi đường bay.
3. **Camera có trạng thái riêng:** bán rã có nghĩa trực tiếp; `dt=0` không tạo bước nhảy. Không dùng biến elapsed của tween làm trọng số camera.
4. **Không gắn việc chọn trạm với camera:** luật xác nhận trước hiệu ứng. Tắt hiệu ứng hoặc chuyển màn không làm mất quyết định đó.
5. **Kiểm tra hợp đồng thay vì chuỗi in:** dùng dung sai cho dấu phẩy động; chỉ so sánh chính xác ở đầu mút đã được mã chốt rõ hoặc cấu trúc dữ liệu tương ứng.

Các biên được minh họa: trước bắt đầu, sau kết thúc, khoảng nội suy ngược suy biến, bán rã sai, `dt` âm, số không hữu hạn và đổi đích. Với số cực lớn, phép trừ/nhân trung gian vẫn có thể tràn dù đầu vào hữu hạn. Mẫu dùng miền game nhỏ đã nêu; nếu mở dữ liệu ngoài miền đó, bổ sung giới hạn hoặc kiểm tra kết quả ở ranh giới nạp. Kiểm tra đầu vào hữu hạn không cam kết xử lý mọi độ lớn có thể biểu diễn.

`runAtRate` tạo lịch đều để thử ở đúng cùng tổng thời gian. Nếu `fps×total` không nguyên, việc làm tròn số bước làm tần suất thực tế của lịch thử hơi khác `fps`; điều quan trọng ở đây là mọi bước cộng đúng tổng `total`. Không dùng helper này như bộ lập lịch frame thật.

Khi gắn vào engine, chọn một nơi duy nhất cập nhật camera. Nếu script vật lý và script vẽ cùng ghi một transform đã làm mượt, thứ tự chạy có thể trở thành nguồn giật. Với teleport hoặc đổi màn, reset trạng thái bám theo chính sách đã chọn; không cố lọc xuyên qua một gián đoạn mà thiết kế muốn xảy ra tức thì.

## Lỗi thường gặp và cách sửa

| Cách làm | Vấn đề | Cách điều chỉnh |
| --- | --- | --- |
| `lerp(current,target,0.1)` mỗi frame nhưng ghi “đến trong 1 s” | Nhiều frame đuổi nhanh hơn; không có thời điểm kết thúc đã định | Dùng mốc đầu cố định cho thời hạn; dùng suy giảm theo `dt` cho bám đích |
| Dùng số giây `elapsed` trực tiếp làm hệ số | Sau 1 giây có thể ngoại suy; tốc độ phụ thuộc đơn vị ngầm | Tính `elapsed/duration`, ghi rõ chặn hay không |
| Cập nhật mốc đầu tween mỗi lần vẽ | Đường thời gian không còn là chuyển tiếp đã thiết kế | Chụp mốc khi bắt đầu/đổi lệnh; renderer chỉ lấy mẫu |
| Tăng `u` đều trên Bézier rồi công bố tốc độ đều | Các đoạn có độ dài khác nhau trên mỗi bước tham số | Khi cần, dùng ánh xạ theo chiều dài gần đúng và đo sai số |
| Dùng `value===target` để chốt bộ bám | Không chốt hoặc chốt do làm tròn ngoài dự kiến | Quy định ngưỡng có đơn vị/quyền snap, hoặc không cần sự kiện hoàn tất |
| Ghi vị trí đã làm mượt ngược vào vật lý | Collider trễ hoặc mỗi FPS tạo trạng thái khác | Giữ nguồn mô phỏng; nội suy ở lớp trình bày |
| Chặn `dt` khi treo app nhưng vẫn hứa giữ thời gian thực | Bỏ mất thời gian hoặc chậm hơn lịch | Chọn đồng hồ, ghi rõ pause/reset/catch-up |

Không phải mọi chỗ giật đều thiếu lerp. Đích sai, đổi hệ tọa độ, callback cũ hoặc lịch cập nhật không thống nhất cần sửa ở nguồn. Thêm bộ lọc có thể che lỗi bằng độ trễ mà không bảo vệ bất biến nào.

## Bài thực hành

### Bài 1. Từ đồng hồ tới giá trị

Đèn báo tăng từ 20 đến 100 đơn vị sáng trong 2 giây; giữ nguyên mốc đầu. Tại 0,5 giây:

- Tính tiến độ và kết quả tuyến tính.
- Tính kết quả dùng smoothstep bậc ba.
- Cho kết quả ở 3 giây nếu chặn tiến độ.
- Giải thích vì sao `u` không có đơn vị sáng mỗi giây.

### Bài 2. Đặt tốc độ bám bằng bán rã

Camera ở `−8` m, đích cố định `8` m, bán rã `H=0,5` s. Không snap.

- Tính vị trí sau 0,5; 1; 1,5 giây.
- So sánh một bước 1 giây với bốn bước 0,25 giây.
- Trong nhánh thử riêng, sau đúng 1 giây đổi đích thành `0` m. Tính sau thêm 0,5 giây.
- Nêu điều khác nếu lịch chỉ nhận lệnh đổi đích ở 1,1 giây.

### Bài 3. Đường cong có hợp đồng riêng

Đường trang trí dùng `P0=(0,0)`, `P1=(0,4)`, `P2=(8,4)`, `P3=(8,0)`, chạy trong 4 giây với `u=elapsed/4` và chặn hai đầu.

- Tính điểm tại giây 0, 2, 4.
- Kiểm tra `P1` có phải waypoint bắt buộc đi qua không.
- Mô tả cách kiểm tra thực nghiệm phát biểu “mỗi 0,25 giây đi cùng quãng đường”. Không cần triển khai bộ tái tham số hóa hoàn chỉnh.
- Đường chỉ dành cho hình ảnh; luật trạm đã xác nhận ở giây 0. Chỉ rõ dữ liệu không được đọc ngược từ biểu tượng.

### Bài 4. Thay lệnh trong một chuyển tiếp có pause

Một bảng giao diện có tọa độ hiển thị `x`, tính bằng đơn vị UI, không phải vị trí collider. Lúc giờ thực `w=0`, bảng ở `x=0`; lệnh `A` yêu cầu đến `x=12` trong 2 giây **giờ UI**, dùng smoothstep bậc ba. Giờ UI bắt đầu từ 0. Pause từ đúng `w=0,5` đến `w=1,5`, không cộng khoảng pause vào giờ UI.

Ngay khi tiếp tục tại `w=1,5`, lệnh `B` thay `A`: lấy đúng vị trí đang hiển thị làm mốc đầu, đích `x=−4`, thời lượng 1 giây UI, cùng easing. Kể từ đó không có pause. Đến `w=2,2`, một completion đã xếp hàng của `A` cố ghi `x=12`. Mỗi lệnh có token riêng; token của `B` đang sở hữu giá trị này. Xử lý đúng chính sách là bỏ completion cũ, không khôi phục lệnh `A`.

- Lập bảng `w`, giờ UI, lệnh đang sở hữu, tiến độ của lệnh và `x` tại `w=0`; `0,5`; `1,5` ngay sau nhận `B`; `2`; `2,5`.
- Nêu ba dữ kiện phải chụp khi nhận `B` và vì sao không chụp lại ở mỗi frame.
- Giải thích vì sao completion `A` tại `w=2,2` không được sửa giá trị hoặc phát sự kiện hoàn thành của `B`. Chỉ rõ cách bảo đảm mỗi lệnh chỉ phát hoàn thành một lần nếu renderer lấy mẫu tiếp sau thời hạn.
- Đề xuất ít nhất ba ca kiểm tra riêng: pause, thay lệnh và completion cũ. Không yêu cầu giữ vận tốc liên tục khi thay lệnh.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** `u=0,5/2=0,25`. Tuyến tính cho `20+80×0,25=40`. Smoothstep cho `e=0,15625`, nên giá trị `32,5`. Ở 3 giây tiến độ chặn về 1 và giá trị bằng 100. `u` là tỷ lệ thời gian không đơn vị; tốc độ đổi sáng còn phụ thuộc khoảng giá trị, thời lượng và đạo hàm easing.

**Bài 2.** Khoảng cách đầu 16 m. Sau 0,5 s còn 8 m, vị trí 0; sau 1 s còn 4 m, vị trí 4; sau 1,5 s nếu giữ đích cũ còn 2 m, vị trí 6. Một bước 1 s giữ tỷ lệ sai số `2⁻²=1/4`; mỗi bước 0,25 s giữ `2⁻⁰·⁵`, bốn bước nhân lại cũng `1/4`. Trong nhánh đổi đích đúng giây 1, vị trí đang 4 m; nửa giây sau giảm nửa khoảng cách tới 0, nên vị trí 2 m. Không cộng nhánh này với dòng giữ đích cũ. Nếu lệnh tới 1,1 s, camera đã bám 8 thêm 0,1 s, có trạng thái khác và lọc chuỗi đích khác. Không kỳ vọng cùng kết quả nếu không xử lý thời điểm hiệu lực của lệnh thống nhất.

**Bài 3.** Ba điểm là `(0,0)`, `(4,3)`, `(8,0)`. Tại `u=0,5`, x bằng 4, y bằng 3, không phải `(0,4)`. Đường này có `y=12u(1−u)≤3`, nên không tới `P1`. Để thử tốc độ, lấy điểm ở các mốc 0; 0,25; 0,5 giây cho đến 4 giây, tính khoảng cách hai điểm liên tiếp rồi so sánh. Đây là độ dài dây cung gần đúng trong mỗi khoảng; dùng mẫu dày hơn tăng độ tin cậy, không biến nó thành chiều dài cung chính xác. Trạng thái đã chọn trạm, quyền nhận nhiệm vụ và kết quả gameplay đọc từ luật, không từ biểu tượng còn giữa đường hay đã chạm đích.

**Bài 4.** Từ `w=0,5` đến `1,5`, giờ UI đứng ở `0,5`. Trước khi thay lệnh, `u_A=0,5/2=0,25`, `e(u_A)=0,15625`, nên `x=12×0,15625=1,875`. Đây là mốc đầu của `B`, không phải 0 hay 12.

| Giờ thực `w` | Giờ UI | Lệnh sở hữu | Tiến độ đã chặn của lệnh đó | `x` |
| ---: | ---: | :--- | ---: | ---: |
| 0 | 0 | A | 0 | 0 |
| 0,5 | 0,5 | A, bắt đầu pause | 0,25 | 1,875 |
| 1,5 | 0,5 | B, vừa thay A | 0 | 1,875 |
| 2 | 1 | B | 0,5 | −1,0625 |
| 2,5 | 1,5 | B | 1 | −4 |

Ở `w=2`, `B` đã chạy 0,5 giây UI, nên `x=1,875+(−4−1,875)×0,5=−1,0625`. Khi nhận `B`, chụp vị trí đầu `1,875`, đích `−4` và mốc giờ UI `0,5`; thời lượng `1` cùng token của `B` cũng nằm trong bản ghi lệnh. Giữ mốc đầu trong suốt lần chạy để lấy mẫu cùng một đường thời gian. Việc lấy giá trị đang vẽ làm mốc chỉ diễn ra khi đổi lệnh, bảo toàn vị trí ở điểm nối nhưng chưa bảo toàn vận tốc.

Completion của `A` mang token khác token sở hữu nên bị loại **trước khi ghi hoặc phát sự kiện**. Bảng vẫn theo `B` tại `w=2,2`; mẫu kiểm tra tại `w=2,5` phải là `−4`, không phải 12. Renderer có thể trả `done=true` ở nhiều frame; nếu cần sự kiện, bộ sở hữu lệnh giữ cờ đã phát theo token và chỉ phát lần đầu lệnh hiện hành chuyển từ chưa xong sang xong. Đánh dấu trước khi gọi mã người nhận để việc callback gọi lồng không phát lặp. Lệnh `A` đã bị hủy không được tính là hoàn thành thành công.

Các ca kiểm tra độc lập có thể dùng:

1. Chưa đổi lệnh, lấy nhiều mẫu trong đoạn pause: giờ UI và `x` vẫn là `0,5` và `1,875`, không tiến theo giờ thực.
2. Gửi `B` ở đúng `w=1,5`: giá trị ngay trước/sau thay lệnh bằng nhau; ở `w=2` đạt `−1,0625` và ở `2,5` đạt `−4`.
3. Chèn completion token `A` tại `w=2,2`: trạng thái lệnh, giá trị và số sự kiện của `B` không đổi bởi callback đó.
4. Lấy mẫu lặp ở `w=2,5` và `3`: `done=true` và `x=−4` ở cả hai, nhưng sự kiện hoàn thành token `B` chỉ có một lần. Các ca này kiểm tra hợp đồng của từng lệnh, không cần so sánh ảnh chụp màn hình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `lerp(a,b,u)` tự nó chưa xác định được chuyển tiếp kéo dài bao nhiêu giây?
2. Đổi smoothstep thành một easing khác có tự làm vật thể tránh vật cản trên đoạn thẳng không? Phải thay phần nào nếu cần đường vòng?
3. Khi nào hai lịch cập nhật khác nhau cho cùng kết quả suy giảm mũ, và vì sao không thể kết luận như vậy chỉ từ cùng FPS trung bình?
4. Bán rã của camera là 0,2 giây. Có thể gọi camera đã đến đích sau năm lần bán rã không, nếu chưa đặt chính sách snap?
5. Tại sao bộ nội suy snapshot cần reset sau teleport, và vị trí renderer có được trở thành nguồn va chạm không?
6. `Math.expm1` giúp điều gì khi `λdt` rất nhỏ? Nó có làm phép tính không còn sai số hoặc tự xử lý mọi giá trị hữu hạn cực lớn không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. `u` là hệ số không đơn vị. Phải định nghĩa nó từ đồng hồ và thời lượng, hoặc từ một quy tắc cập nhật khác, mới có hành vi theo giây. Cùng phép lerp có thể tạo tween có hạn, ngoại suy hay một bộ bám.
2. Không. Với scalar easing trong `[0,1]` áp lên hai vị trí cố định, các điểm vẫn thuộc đoạn nối chúng; chỉ nhịp tiến thay đổi. Muốn đường vòng phải thay đường hình học, chẳng hạn curve với điểm điều khiển, và kiểm tra riêng ràng buộc va chạm.
3. Phải dùng cùng trạng thái đầu, đích cố định trên từng khoảng tương ứng, cùng tổng thời gian và không chèn snap hay thay đổi luật khác. Với đích đổi, còn phải chia khoảng theo cùng thời điểm đổi. FPS trung bình không mô tả các mốc lấy mẫu đích, khoảng pause hoặc callback nên chưa đủ chứng minh hai lịch lọc cùng dữ liệu.
4. Không. Sai số còn `2⁻⁵=1/32`, tức 3,125% sai số ban đầu. Không có thời điểm đến đúng trong mô hình số thực lý tưởng; muốn chốt phải định nghĩa ngưỡng có đơn vị hoặc một cơ chế hoàn thành khác, không trông vào làm tròn ngẫu nhiên của máy.
5. Hai snapshot trước/sau teleport có thể cách xa nhau; trộn chúng sẽ vẽ chuyển động qua khoảng mà thiết kế muốn nhảy tức thì. Reset cả mốc hiển thị theo điểm mới hoặc dùng API reset của engine. Collider đọc trạng thái mô phỏng có thẩm quyền, không đọc vị trí hiển thị bị trễ.
6. Nó tính `exp(x)−1` tốt hơn phép trừ trực tiếp khi `x` gần 0; dùng dấu âm cho `x=−λdt` để tạo trọng số. Nó không thay đổi mô hình, không loại bỏ mọi sai số và không kiểm soát tràn ở phép trừ đầu mút hoặc nhân khác. Miền dữ liệu và kiểm tra đầu vào/kết quả vẫn là phần hợp đồng.

</details>

## Checklist nghiệm thu nội suy và làm mượt

- [ ] Ghi rõ đơn vị của đầu mút, đồng hồ và thời lượng; hệ số trộn không bị gán đơn vị vận tốc.
- [ ] Chọn đúng hợp đồng: thời lượng cố định, bám theo bán rã, tốc độ giới hạn hoặc nội suy snapshot.
- [ ] Phép trộn có/không chặn được đặt tên hoặc mô tả rõ; ca ngoại suy có kết quả mong đợi.
- [ ] Tween chụp đầu/cuối và mốc giờ khi nhận lệnh, không thay đầu mút ở mỗi frame.
- [ ] Pause và đổi lệnh có bảng thời gian cùng quy tắc nhận completion cũ; sự kiện hoàn thành không bị phát lặp.
- [ ] Curve hình học và curve tiến độ được kiểm tra riêng; không công bố tốc độ đều chỉ vì tham số tăng đều.
- [ ] Bộ bám đích đạt phép thử chia bước khi đích giữ cố định; các ca đích đổi được so cùng thời điểm hiệu lực.
- [ ] Kiểm tra trước/sau thời hạn, `dt=0`, thời lượng/bán rã không hợp lệ và giá trị không hữu hạn.
- [ ] Nếu dùng snap, ngưỡng có đơn vị và tác động tới thời điểm chốt đã được viết riêng.
- [ ] Teleport/reset không để lại snapshot cũ; camera và collider không cùng đọc/ghi trạng thái đã lọc.
- [ ] Chạy lại kiểm tra số học và đầu mút sau khi chỉnh easing/thời lượng; giữ dung sai phù hợp thay vì so chuỗi in.

## Ghi nhớ trước khi gắn vào nguyên mẫu

Trước hết viết câu hứa đo được: “đến trong 0,8 giây”, “sai số giảm nửa mỗi 0,25 giây”, hay “đi tối đa 3 mét mỗi giây”. Sau đó mới chọn công thức. Lerp là phép trộn; cách tạo và cập nhật hệ số mới quyết định hành vi theo thời gian.

Curve có thể đổi hình dạng đường hoặc nhịp tiến triển, hai vai trò cần tách riêng. Bộ bám không mặc nhiên có thời điểm đến. Nội suy hiển thị không được thành nguồn sự thật của luật. Những ranh giới đó giúp giữ cảm giác mượt mà mà không mất nhất quán khi đổi FPS, đổi đích, pause hoặc chuyển cảnh.

## Tài liệu tham khảo

- [Godot Engine — Interpolation](https://docs.godotengine.org/en/stable/tutorials/math/interpolation.html): đối chiếu phép trộn scalar/vector và phân biệt trọng số bám tuyến tính theo `delta` với suy giảm mũ.
- [Godot Engine — Beziers, curves and paths](https://docs.godotengine.org/en/stable/tutorials/math/beziers_and_curves.html): xem cách dựng de Casteljau, điểm điều khiển và lấy mẫu theo chiều dài gần đúng.
- [MDN — Math.expm1()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/expm1): tra `exp(x)−1` và lý do dùng khi đối số gần 0.
- [Godot Engine — Physics interpolation introduction](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html): phân biệt tick, frame và vai trò của hai snapshot.
- [Godot Engine — Quaternion](https://docs.godotengine.org/en/stable/classes/class_quaternion.html): tra điều kiện chuẩn hóa và phép nội suy quay thay cho trộn tùy ý bốn thành phần.
