# Cân bằng tính chân thực với cảm giác chơi

> **Trọng tâm bài học:** Cân bằng độ trung thành với mô hình vật lý và khả năng điều khiển bằng những tiêu chí đo được cho khối đồ chơi trong trò chơi. **Nguyên tắc cốt lõi:** Chỉ tăng tính mô phỏng ở nơi nó phục vụ luật chơi; mọi điều chỉnh cảm giác phải giữ quyền sở hữu trạng thái, giới hạn hỗ trợ và nhịp thời gian nhất quán.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt độ chính xác vật lý, tính đáng tin trong thế giới trò chơi và khả năng điều khiển.
- Chuyển những nhận xét như “trơn”, “nặng”, “nhạy” thành giả thuyết có thể đo và thử nghiệm.
- Chọn giữa vật thể động lực học, bộ điều khiển nhân vật và mô hình lai theo vai trò của đối tượng.
- Tính gần đúng thời gian tăng tốc, quãng dừng và đặc điểm một cú nhảy giả lập.
- Dùng hỗ trợ đầu vào có giới hạn mà không biến lỗi điều khiển thành luật ngầm khó hiểu.
- Đánh giá một thay đổi bằng cả số đo, quan sát người chơi và chi phí thực thi.

Một khối đồ chơi trượt trên mặt bàn có thể tuân theo mô hình quán tính khá hợp lý nhưng vẫn khiến người chơi bực mình: thả nút rồi mà khối còn trôi quá xa, đổi hướng quá chậm, hình ảnh báo đã đứng vững nhưng lệnh tiếp theo chưa được nhận. Ngược lại, một khối dừng tức thì có thể rất dễ điều khiển nhưng làm mất hẳn cảm giác nặng mà trò chơi muốn truyền tải.

Vấn đề không phải chọn một trong hai khẩu hiệu “đúng vật lý” hoặc “chơi cho vui”. Vấn đề là xác định **điều gì cần mô phỏng, điều gì cần điều khiển trực tiếp, và người chơi cần dự đoán được điều gì**. Mô phỏng tốt trong trò chơi phục vụ luật chơi và trải nghiệm đã chọn, đồng thời vận hành nhất quán trong giới hạn kỹ thuật.

Bài học thuộc chương **Mô phỏng vật lý**, trong phạm vi nền tảng phát triển trò chơi: xây dựng nguyên mẫu từ vòng lặp cập nhật và điều khiển, phối hợp vật lý với đồ họa, âm thanh, thử nghiệm chơi đơn và nhiều người, cân bằng lối chơi và tối ưu theo nền tảng. Các ví dụ chỉ dùng chuyển động đồ chơi trong thế giới giả lập, không phải mô phỏng kỹ thuật cho thiết bị thật.

## 1. Ba câu hỏi khác nhau thường bị trộn thành một

### Chính xác so với mô hình nào?

“Chân thực” luôn cần một mốc so sánh. Một mô phỏng có thể tính đúng các phương trình đã chọn nhưng những phương trình đó vẫn chỉ là xấp xỉ. Khối đồ chơi hai chiều không có toàn bộ biến dạng, nhiệt, ma sát bề mặt hay chuyển động ngoài mặt phẳng của một vật thật.

Vì thế, cần tách:

1. **Độ trung thành với mô hình:** kết quả số có gần nghiệm của mô hình đã chọn không?
2. **Độ phù hợp với đối tượng muốn diễn đạt:** mô hình có giữ những đặc trưng quan trọng của khối đồ chơi không?
3. **Độ phù hợp với nhiệm vụ chơi:** người chơi có thể hoàn thành hành động mà luật chơi đòi hỏi không?

Tăng số bước giải có thể cải thiện câu thứ nhất. Nó không tự sửa câu thứ ba. Nếu gia tốc được thiết kế quá thấp cho một màn cần đổi hướng liên tục, giải chính xác hơn chỉ làm sự chậm chạp được tái hiện chính xác hơn.

### Đáng tin không đồng nghĩa giống đời thật

Một thế giới có trọng lực tưởng tượng vẫn có thể đáng tin nếu quy luật của nó ổn định, được truyền đạt rõ và áp dụng nhất quán. Người chơi học rằng khối đồ chơi nhảy thấp khi chạm nút, nhảy cao khi giữ nút, và rơi nhanh hơn lúc đi lên. Họ không cần tin đó là vật lý ngoài đời; họ cần hình thành được dự đoán hữu ích.

Ngược lại, hình ảnh gần như thật nhưng lúc trượt lúc dính sàn không có lý do rõ ràng sẽ làm suy yếu niềm tin vào điều khiển. Đây có thể là lỗi tiếp xúc, lỗi thời gian cập nhật, hoặc một cơ chế hỗ trợ được áp dụng thiếu nhất quán.

### Cảm giác chơi là một chuỗi, không phải một biến

Trong bài này, **cảm giác chơi** là trải nghiệm chủ quan khi ý định của người chơi đi qua đầu vào, mô phỏng, trình bày và phản hồi. Nó bao gồm khả năng điều khiển, cảm nhận trọng lượng, nhịp điệu, độ rõ của kết quả và mức tự tin khi lặp lại hành động.

```mermaid
flowchart LR
    A["Ý định người chơi"] --> B["Thiết bị và lấy mẫu đầu vào"]
    B --> C["Luật điều khiển"]
    C --> D["Mô phỏng và va chạm"]
    D --> E["Hình ảnh, camera, âm thanh"]
    E --> F["Người chơi diễn giải kết quả"]
    F --> A
```

Một thay đổi ở camera có thể làm chuyển động trông nặng hơn mà không đổi vận tốc. Một âm báo ngay lúc nhận lệnh có thể làm trạng thái rõ hơn nhưng không xóa được độ trễ điều khiển thật. Cần biết đang sửa mắt xích nào thay vì gọi tất cả là “vật lý”.

## 2. Viết hợp đồng cảm giác trước khi chỉnh tham số

Trước khi mở bảng thông số, viết hai hoặc ba câu mô tả trải nghiệm mong muốn. Ví dụ cho nguyên mẫu khối đồ chơi vượt bục:

> Khối đạt tốc độ chạy hữu ích nhanh để người chơi chủ động căn vị trí. Thả hướng làm khối dừng trong khoảng ngắn, nhưng vẫn nhìn thấy một chút quán tính. Cú nhảy có điểm cao nhất dễ nhận biết, và lệnh bấm rất gần thời điểm tiếp đất không bị mất một cách khó hiểu.

Đây là **hợp đồng cảm giác** của nguyên mẫu này, không phải tiêu chuẩn chung cho mọi trò chơi. Một trò xếp khối trên băng có thể cần quãng trượt dài chính là thử thách trung tâm. Chỉnh khối dừng nhanh hơn trong trò đó sẽ làm mất kỹ năng mà trò chơi muốn dạy.

Chuyển mỗi câu thành một tiêu chí có thể quan sát:

| Ý định thiết kế | Biến hoặc sự kiện cần đo | Cách thử đơn giản |
|---|---|---|
| Đạt tốc độ nhanh | Thời gian từ đứng yên đến 95% tốc độ đích | Giữ một hướng trên mặt phẳng |
| Dừng có kiểm soát | Thời gian và quãng đường từ thả hướng đến gần đứng yên | Bắt đầu ở cùng một tốc độ |
| Đổi hướng rõ | Thời gian đến lúc vận tốc đổi dấu | Đổi từ phải sang trái |
| Nhảy dễ căn | Thời gian lên đỉnh, độ cao, thời gian về mặt sàn | Thực hiện nhiều lần từ cùng trạng thái |
| Không mất lệnh sát tiếp đất | Lệnh được đệm có được thực hiện đúng một lần không | Bấm trước khi chạm sàn một khoảng xác định |
| Kết quả dễ hiểu | Người chơi giải thích được vì sao thành công hoặc thất bại | Hỏi sau lượt thử, không gợi ý câu trả lời |

Ghi cả điều **không được phá vỡ**. Chẳng hạn, hỗ trợ tiếp đất không được kéo khối qua khoảng trống lớn; âm báo không được phát như đã nhảy khi trạng thái thật chưa chấp nhận lệnh; giới hạn vận tốc không được khác nhau theo tốc độ dựng hình.

Không đặt ngưỡng chỉ vì một trò chơi khác dùng nó. Một cửa sổ hỗ trợ dài hay ngắn có ý nghĩa khác nhau khi tốc độ, kích thước khối và khoảng cách giữa các bục khác nhau.

## 3. Chọn phần nào giao cho bộ giải vật lý

### Ba hướng triển khai

| Hướng | Quyền quyết định chuyển động | Thích hợp khi | Rủi ro phải quản lý |
|---|---|---|---|
| Vật thể động lực học | Lực, xung lực, khối lượng và ràng buộc đưa vào bộ giải | Đồ chơi bị đẩy, lăn, xếp chồng, tương tác tự phát | Điều khiển khó đoán hơn; dễ tranh quyền với bộ giải |
| Bộ điều khiển theo luật | Mã điều khiển đặt vận tốc hoặc yêu cầu di chuyển; hệ va chạm giới hạn đường đi | Nhân vật hoặc khối cần phản hồi chính xác | Phải tự quy định trọng lực, đổi hướng, sàn, dốc, tương tác |
| Mô hình lai | Một số thành phần dùng mô phỏng, một số thành phần dùng luật có chủ đích | Khối điều khiển chặt nhưng đẩy được đồ trang trí | Biên giữa các hệ có thể tạo năng lượng hoặc trạng thái bất thường |

Ví dụ trong Godot, `RigidBody2D` nhận tác động để engine tính chuyển động, còn `CharacterBody2D` hướng tới đối tượng điều khiển bằng mã. Việc chọn loại thân vì vậy là lựa chọn về quyền điều khiển, không phải thang điểm “thật” và “giả”. [Physics introduction của Godot 4.5](https://docs.godotengine.org/en/4.5/tutorials/physics/physics_introduction.html)

### Một trạng thái nên có một chủ sở hữu

Nếu bộ giải đang cập nhật vị trí của một vật thể động mà mã trò chơi đồng thời gán lại vị trí mỗi khung hình, hai hệ có thể liên tục sửa kết quả của nhau. Biểu hiện là rung, xuyên vật, vận tốc khó giải thích hoặc phản hồi tiếp xúc bất thường.

Một ranh giới rõ hơn:

- **Đối tượng mô phỏng:** mã trò chơi gửi lực hoặc xung lực theo giao diện của engine; bộ giải sở hữu trạng thái vật lý.
- **Đối tượng điều khiển:** mã tính chuyển động mong muốn; giao diện di chuyển có va chạm giải quyết tiếp xúc; không tùy tiện xuyên qua hình học.
- **Lớp trình bày:** đọc trạng thái kết quả để hoạt họa, làm biến dạng hình vẽ hoặc phát âm; không âm thầm viết ngược vào vị trí vật lý.

Mô hình lai vẫn hợp lệ, nhưng phải viết rõ điều kiện chuyển quyền. Ví dụ, khối đồ chơi hoạt động bằng bộ điều khiển trong lúc người chơi thao tác, chuyển sang mô phỏng tự do trong một hoạt cảnh riêng và vô hiệu hóa đầu vào khi chuyển. Không để cả hai cùng hoạt động rồi dựa vào thứ tự cập nhật ngẫu nhiên.

## 4. Dùng toán đơn giản để hiểu độ nhạy

Quy ước ví dụ: khoảng cách tính bằng đơn vị thế giới `u`, thời gian bằng giây `s`, vận tốc bằng `u/s`, gia tốc bằng `u/s²`. Đây là thang đo giả lập; không mặc định một đơn vị tương đương một mét.

### Tăng tốc

Với gia tốc không đổi `a > 0`, từ đứng yên đến vận tốc `v`:

\[
t_{\text{đạt}} = \frac{v}{a},\qquad
s_{\text{tăng}} = \frac{v^2}{2a}.
\]

Nếu tốc độ đích là `4 u/s`:

- Gia tốc `4 u/s²`: mất `1 s`, đi `2 u` trước khi đạt đích.
- Gia tốc `20 u/s²`: mất `0,2 s`, đi `0,4 u` trước khi đạt đích.

Cả hai có cùng tốc độ tối đa nhưng cảm giác khởi động rất khác. Do đó chỉ so sánh `maxSpeed` không đủ để kết luận bộ điều khiển nào “nhanh” hơn.

### Dừng

Nếu bắt đầu với tốc độ `v₀` và giảm tốc có độ lớn không đổi `b > 0`:

\[
t_{\text{dừng}} = \frac{|v_0|}{b},\qquad
s_{\text{dừng}} = \frac{v_0^2}{2b}.
\]

Tại `v₀ = 4 u/s`, tăng `b` từ `2` lên `20 u/s²` giảm thời gian dừng từ `2 s` còn `0,2 s`, quãng dừng liên tục từ `4 u` còn `0,4 u`.

Quãng dừng tăng theo **bình phương tốc độ** trong mô hình này. Nếu tăng tốc độ tối đa gấp đôi nhưng giữ nguyên giảm tốc, quãng dừng tăng gấp bốn. Đây là một lý do bản thử “chỉ tăng tốc chạy cho vui” có thể đột nhiên khó căn bục hơn rất nhiều.

### Đảo hướng

Đi từ `+4` đến `-4 u/s` dưới gia tốc không đổi có độ lớn `a` cần thay đổi vận tốc `8 u/s`, không phải `4`. Với `a = 20 u/s²`, thời gian lý tưởng là `0,4 s`.

Bạn có thể cố ý dùng giảm tốc lớn khi đầu vào ngược chiều, rồi dùng gia tốc thường sau khi vận tốc qua 0. Đó là một luật điều khiển riêng. Đừng gọi nó là cùng một mô hình với gia tốc không đổi rồi ngạc nhiên khi công thức không còn khớp.

### Giảm tốc không đồng nghĩa ma sát vật liệu

Đặt vận tốc tiến dần về 0 bằng một tốc độ giới hạn là luật điều khiển. Ma sát tiếp xúc phụ thuộc mô hình bề mặt và tiếp xúc; lực cản tỷ lệ vận tốc lại có dạng khác. Chúng có thể cho cảm giác tương tự trong một đoạn ngắn nhưng khác đáng kể khi thay tốc độ, độ dốc hoặc trạng thái tiếp đất.

Một quy tắc hay gặp là nhân vận tốc với hệ số cố định mỗi lần cập nhật. Nếu số lần cập nhật thay đổi thì tổng suy giảm theo thời gian cũng thay đổi. Với mô hình suy giảm mũ mong muốn, dạng liên tục tương ứng là:

\[
v(t+\Delta t) = v(t)e^{-k\Delta t},\quad k \geq 0.
\]

Dạng này không tự biến toàn bộ trò chơi thành độc lập với bước thời gian; va chạm, lấy mẫu đầu vào và các nhánh trạng thái vẫn có thể tạo khác biệt. Nó chỉ xử lý đúng quan hệ thời gian của thành phần suy giảm đang xét.

## 5. Ví dụ hoàn chỉnh: hai cấu hình cho cùng một khối đồ chơi

Chương trình sau dùng JavaScript thuần, chạy bằng Node.js hoặc dán vào bảng điều khiển JavaScript. Nó mô phỏng khối trượt trên một trục phẳng, không có đồ họa và không cần thư viện vật lý. Mục đích là cô lập tăng tốc và dừng, không đại diện cho va chạm hai chiều.

Đầu vào của phép giữ rồi thả là trạng thái `x = 0, v = 0`, giữ hướng trong `0,5 s`, sau đó thả đến hết `3 s`; phép đo dừng riêng bắt đầu ở `x = 0, v = 4`. Lưu nguyên đoạn mã thành `toy-feel.js` và chạy `node toy-feel.js`; đầu ra là bảng hai cấu hình cùng các dòng xác nhận kiểm tra đạt.

Hai cấu hình đều giới hạn ở `4 u/s`:

| Cấu hình | Gia tốc khi giữ hướng | Giảm tốc khi thả hướng | Ý đồ |
|---|---:|---:|---|
| `inertial` | 4 | 2 | Giữ quán tính rõ |
| `responsive` | 20 | 20 | Chủ động căn vị trí |

Tên `inertial` không có nghĩa nó tái hiện đầy đủ vật lý thật. Cả hai vẫn là các mô hình điều khiển đơn giản. `responsive` cũng không mặc nhiên tốt hơn: quán tính có thể chính là nội dung thử thách.

```javascript
"use strict";

const DT = 1 / 120; // giây mỗi bước mô phỏng
const EPS = 1e-9;
const PROFILES = Object.freeze({
  inertial: Object.freeze({ maxSpeed: 4, accel: 4, brake: 2 }),
  responsive: Object.freeze({ maxSpeed: 4, accel: 20, brake: 20 })
});

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function moveToward(current, target, maxChange) {
  check(Number.isFinite(maxChange) && maxChange >= 0, "Invalid maxChange");
  const difference = target - current;
  if (Math.abs(difference) <= maxChange) return target;
  return current + Math.sign(difference) * maxChange;
}

function tick(state, axis, profile, dt) {
  check(axis === -1 || axis === 0 || axis === 1, "axis must be -1, 0, 1");
  check(Number.isFinite(dt) && dt > 0, "dt must be positive");
  const targetVelocity = axis * profile.maxSpeed;
  // Trong ví dụ này, đổi hướng dùng accel; thả hướng mới dùng brake.
  const rate = axis === 0 ? profile.brake : profile.accel;
  state.v = moveToward(state.v, targetVelocity, rate * dt);
  // Cập nhật vận tốc trước, rồi dùng vận tốc mới cập nhật vị trí.
  state.x += state.v * dt;
  return state;
}

function holdThenRelease(profile, direction = 1) {
  const state = { x: 0, v: 0 };
  let peakSpeed = 0;
  const holdTicks = Math.round(0.5 / DT);
  const totalTicks = Math.round(3 / DT);
  for (let i = 0; i < totalTicks; i++) {
    tick(state, i < holdTicks ? direction : 0, profile, DT);
    peakSpeed = Math.max(peakSpeed, Math.abs(state.v));
  }
  return { x: state.x, v: state.v, peakSpeed };
}

function brakeFromSameSpeed(profile, dt = DT) {
  const state = { x: 0, v: profile.maxSpeed };
  let ticks = 0;
  let previousSpeed = Math.abs(state.v);
  while (Math.abs(state.v) > EPS && ticks < 10000) {
    tick(state, 0, profile, dt);
    const speed = Math.abs(state.v);
    check(speed <= previousSpeed + EPS, "Braking increased speed");
    check(state.v >= -EPS, "Braking reversed the block");
    previousSpeed = speed;
    ticks++;
  }
  check(ticks < 10000, "Braking did not finish");
  return { time: ticks * dt, distance: state.x };
}

function timeToSpeed(profile) {
  const state = { x: 0, v: 0 };
  let ticks = 0;
  while (state.v < profile.maxSpeed - EPS && ticks < 10000) {
    tick(state, 1, profile, DT);
    check(state.v <= profile.maxSpeed + EPS, "Speed limit exceeded");
    ticks++;
  }
  check(ticks < 10000, "Target speed not reached");
  return ticks * DT;
}

const rows = [];
for (const [name, profile] of Object.entries(PROFILES)) {
  const right = holdThenRelease(profile, 1);
  const left = holdThenRelease(profile, -1);
  const stop = brakeFromSameSpeed(profile);
  const stopFine = brakeFromSameSpeed(profile, DT / 2);
  const expectedStop = profile.maxSpeed / profile.brake;
  const continuousDistance = profile.maxSpeed ** 2 / (2 * profile.brake);

  check(Math.abs(right.x + left.x) < EPS, "Left/right asymmetry");
  check(Math.abs(right.v) < EPS, "Block did not stop after release");
  check(Math.abs(stop.time - expectedStop) < EPS, "Unexpected stop time");
  check(Math.abs(stopFine.distance - continuousDistance) <
        Math.abs(stop.distance - continuousDistance), "Refinement failed");

  rows.push({
    profile: name,
    reachSpeedSeconds: timeToSpeed(profile).toFixed(3),
    stopSeconds: stop.time.toFixed(3),
    stopDistance: stop.distance.toFixed(3),
    peakAfterHalfSecond: right.peakSpeed.toFixed(3),
    distanceAfterHoldAndRelease: right.x.toFixed(3)
  });
}
console.table(rows);
console.log("PASS: limits, braking, symmetry, and step refinement");

// Nhánh biên: dữ liệu sai bị từ chối trước khi trạng thái thay đổi.
for (const invalid of [{ axis: 2, dt: DT }, { axis: 1, dt: 0 }]) {
  const state = { x: 0, v: 0 };
  let rejected = false;
  try {
    tick(state, invalid.axis, PROFILES.responsive, invalid.dt);
  } catch (error) {
    rejected = true;
  }
  check(rejected && state.x === 0 && state.v === 0,
        "Invalid input was accepted or mutated state");
}
// Bước giảm tốc lớn hơn vận tốc còn lại phải kẹp về 0, không đảo chiều.
const nearRest = { x: 0, v: 0.01 };
tick(nearRest, 0, PROFILES.responsive, DT);
check(nearRest.v === 0 && nearRest.x === 0, "Braking overshot zero");
console.log("PASS: invalid inputs rejected, braking clamps to rest");
```

Kết quả với bước `1/120 s`, làm tròn ba chữ số:

| Cấu hình | Đạt tốc độ đích (s) | Dừng từ 4 u/s (s) | Quãng dừng rời rạc (u) | Đỉnh tốc độ khi giữ 0,5 s | Quãng đi sau giữ rồi thả (u) |
|---|---:|---:|---:|---:|---:|
| `inertial` | 1,000 | 2,000 | 3,983 | 2,000 | 1,500 |
| `responsive` | 0,200 | 0,200 | 0,383 | 4,000 | 2,000 |

### Các quyết định thiết kế và nhánh biên

1. **Cô lập chuyển động ngang:** bỏ đồ họa và va chạm giúp phân biệt ảnh hưởng của gia tốc với phản hồi thị giác; kết quả chỉ kết luận về mô hình một trục này.
2. **Giữ tốc độ tối đa, đổi tăng tốc và giảm tốc:** hai cấu hình diễn đạt hai ý đồ khác nhau mà không đánh tráo tốc độ tối đa với khả năng phản hồi. Phép dừng còn đặt cùng vận tốc đầu để so sánh công bằng.
3. **Kẹp vận tốc đích và dùng bước cố định:** kẹp ngăn giảm tốc vượt qua 0; bước cố định và phép chia đôi bước giúp kiểm tra sai số thay vì xem khác biệt số học là thay đổi cảm giác.

Mã có hai nhánh ngoại lệ rõ ràng: trục đầu vào ngoài bộ `{-1, 0, 1}` hoặc `dt <= 0` bị từ chối trước khi sửa trạng thái. Trường hợp sát đứng yên `v = 0,01 u/s` được kẹp đúng về 0 dù độ giảm trong bước lớn hơn vận tốc còn lại. Các cấu hình trong ví dụ là hằng số đáng tin cậy; nếu tải từ tệp bên ngoài, phải kiểm tra các giá trị hữu hạn và miền hợp lệ trước khi gọi `tick`.

### Đọc kết quả đúng cách

**Hai phép thử trả lời hai câu hỏi khác nhau.** Phép giữ nửa giây rồi thả mô tả kết quả của cùng một lịch đầu vào. Cấu hình thứ hai đạt vận tốc cao hơn trong thời gian giữ nên tổng quãng đi có thể lớn hơn dù dừng gấp hơn. Muốn chỉ so quãng dừng, phải dùng phép `brakeFromSameSpeed`, đặt cùng vận tốc ban đầu.

**Sai khác với công thức liên tục có nguyên nhân.** Hàm `tick` cập nhật vận tốc trước vị trí. Trong pha giảm tốc, mỗi bước dùng vận tốc cuối bước nên quãng đường nhỏ hơn nghiệm liên tục. Với các thông số chia hết theo bước này, sai khác quãng dừng bằng `v₀ × DT / 2`: khoảng `0,0167 u`. Chia đôi bước làm sai khác giảm trong chính phép thử này. Đây không phải bằng chứng mọi hệ va chạm đều hội tụ đơn giản như vậy.

**Kiểm tra tự động không đo được niềm vui.** Các kiểm tra chỉ xác nhận những đặc tính đã nêu: giới hạn tốc độ, giảm tốc không tự đảo chiều, đối xứng trái/phải và xu hướng giảm sai khác của ví dụ. Bạn vẫn phải cho người chơi điều khiển bản có hình ảnh, âm thanh, bố cục màn và thiết bị mục tiêu.

**Chưa có tính xác định giữa mọi máy.** Lặp cùng mã và lịch bước trong cùng môi trường cho phép đối chiếu nguyên mẫu. Không suy từ đó rằng một engine vật lý bất kỳ sẽ có kết quả giống từng bit trên nền tảng khác nhau, hoặc rằng đoạn mã đã giải quyết đồng bộ mạng.

## 6. Thiết kế cú nhảy theo yêu cầu trải nghiệm

Một cú nhảy của khối đồ chơi là ví dụ rõ về việc dùng vật lý làm điểm xuất phát rồi điều chỉnh có chủ đích. Quy ước trục đứng dương hướng lên, độ lớn gia tốc rơi là `g > 0`, vận tốc ban đầu hướng lên là `v₀ > 0`.

Với gia tốc không đổi, không có va chạm và trở về cùng độ cao:

\[
t_{\text{đỉnh}} = \frac{v_0}{g},\qquad
h = \frac{v_0^2}{2g},\qquad
T = 2t_{\text{đỉnh}}.
\]

Nếu thiết kế yêu cầu độ cao `h` và thời gian lên đỉnh `tₐ`, suy ra:

\[
g = \frac{2h}{t_a^2},\qquad v_0 = \frac{2h}{t_a}.
\]

Ví dụ chọn `h = 1,8 u`, `tₐ = 0,3 s` cho kết quả `g = 40 u/s²`, `v₀ = 12 u/s`. Đây là trọng lực giả lập được suy từ yêu cầu chuyển động, không phải cố giữ hằng số của thế giới thật.

### Muốn rơi nhanh hơn lên thì phải thừa nhận đã đổi mô hình

Nếu dùng `g_lên = 40 u/s²` và `g_xuống = 60 u/s²`, độ cao lý tưởng vẫn là `1,8 u` nếu chỉ đổi gia tốc sau đỉnh. Thời gian rơi từ đỉnh về độ cao ban đầu là:

\[
t_{\text{xuống}} = \sqrt{\frac{2h}{g_{\text{xuống}}}}
= \sqrt{0,06} \approx 0,245\;s.
\]

Tổng thời gian khoảng `0,545 s`, không còn bằng `2tₐ`. Bộ tích phân rời rạc và cách phát hiện đỉnh sẽ tạo sai khác nhỏ cần đo trực tiếp trong nguyên mẫu.

Luật này có thể làm tiếp đất gọn hơn, nhưng cũng rút ngắn thời gian sửa vị trí trên không. Nếu giữ bố cục màn cũ, một thay đổi “cảm giác” có thể vô tình làm tăng độ khó. Phải kiểm tra lại cả khoảng cách bục và tốc độ ngang.

### Thả nút để nhảy thấp

Một thiết kế khác là giảm vận tốc hướng lên khi người chơi thả nút sớm, hoặc tăng gia tốc rơi trong giai đoạn đó. Cả hai đều làm cú nhảy thấp hơn nhưng không tạo ra cùng một đường chuyển động.

Hãy quy định rõ:

- Chỉ xử lý sự kiện **vừa thả**, hay xử lý liên tục khi không giữ nút?
- Chỉ cắt khi khối đang đi lên, không cắt thêm khi đã rơi?
- Một lần nhấn rất ngắn tạo độ cao tối thiểu nào?
- Đầu vào từ nút cảm ứng hoặc thiết bị trợ năng có cho phép tái hiện kiểu nhấn cần thiết không?

Nếu mục tiêu là người chơi phân biệt hai độ cao, hãy thử bằng một màn yêu cầu nhảy thấp dưới một khối xốp và nhảy cao lên một bục. Không chỉ nhìn đường cong trong trình biên tập.

## 7. Hỗ trợ đầu vào: sửa độ lệch ý định, không xóa luật chơi

Hai cơ chế hay dùng trong nguyên mẫu nhảy là **thời gian ân hạn rời mép** và **đệm lệnh nhảy**. Chúng là luật thiết kế tùy chọn, không phải tính chất tự nhiên của bộ giải vật lý.

### Thời gian ân hạn sau rời mép

Khối vừa rời mép một khoảng thời gian rất ngắn vẫn được nhận một lệnh nhảy. Mục đích là giảm những tình huống người chơi cảm thấy mình bấm đúng mép nhưng trạng thái tiếp xúc đã đổi ở bước mô phỏng trước.

Điều kiện khái quát:

```text
có thể nhảy = đang được đỡ bởi sàn
               hoặc thời gian từ lần được đỡ cuối <= cửa sổ ân hạn
```

Điều kiện này chưa đủ để triển khai an toàn. Sau một cú nhảy thành công, phải tiêu thụ quyền ân hạn đó hoặc chuyển sang trạng thái không được dùng lại cho đến khi tiếp đất. Nếu không, nhiều lần bấm liên tiếp có thể tạo thêm cú nhảy ngoài ý muốn.

Không dùng việc “vận tốc đứng gần 0” để khẳng định đang có sàn. Ở đỉnh cú nhảy, vận tốc đứng cũng gần 0 nhưng khối không đứng trên mặt đỡ.

### Đệm lệnh trước khi đủ điều kiện

Một lệnh nhấn được lưu trong một cửa sổ ngắn. Nếu khối tiếp đất trước khi cửa sổ hết hạn, lệnh được thực hiện một lần. Ví dụ giả định `100 ms` chỉ là điểm khởi đầu để thử, không phải giá trị khuyên dùng chung.

Một trình tự dễ kiểm soát trong bộ điều khiển:

1. Thu sự kiện nhấn mới, lưu mã sự kiện và thời điểm.
2. Xác định trạng thái tiếp xúc hợp lệ của bước hiện tại.
3. Kiểm tra lệnh còn hạn và quyền nhảy.
4. Nếu hợp lệ, tạo cú nhảy, tiêu thụ lệnh và quyền ân hạn.
5. Cập nhật chuyển động và xử lý tiếp xúc.
6. Lưu kết quả tiếp đất cho bước kế tiếp theo quy ước đã chọn.

Nếu chỉ phát hiện tiếp đất sau khi di chuyển, một thiết kế đơn giản thực hiện lệnh đệm ở bước kế tiếp, thêm tối đa gần một bước chờ trong điều kiện bình thường. Muốn xử lý ngay trong bước tiếp đất phải quy định rõ thứ tự và tránh phát động hai lần. Không được để cùng một sự kiện nhấn bị cả vòng dựng hình lẫn vòng vật lý tiêu thụ.

### Vì sao cửa sổ thời gian phải được xem cùng tốc độ?

Nếu khối chạy `6 u/s`, khoảng ân hạn `0,1 s` tương đương khoảng `0,6 u` theo phương ngang khi vận tốc không đổi. Trong màn có bục rộng `0,8 u`, đó là thay đổi đáng kể. Khi tăng tốc chạy mà giữ thời gian hỗ trợ, bạn cũng đã tăng phạm vi không gian của hỗ trợ.

Do đó, cần xem hỗ trợ như một phần của luật chơi: có thể kiểm thử, nhất quán, có giới hạn và không tạo kết quả trái với hình ảnh. Không phải mọi trò chơi đều cần cả hai cơ chế.

## 8. Trọng lượng còn được truyền qua hình ảnh và âm thanh

Cảm nhận nặng không chỉ đến từ khối lượng vật lý. Trong nguyên mẫu đồ chơi, bạn có thể điều chỉnh riêng:

| Thành phần | Tác dụng cảm nhận dự kiến | Ràng buộc nên giữ |
|---|---|---|
| Hoạt họa khởi động | Cho thấy khối đang lấy đà | Không giấu một độ trễ điều khiển bất ngờ |
| Co giãn hình vẽ khi tiếp đất | Nhấn mạnh va chạm | Không thay đổi hình va chạm ngoài chủ ý |
| Âm tiếp đất | Làm sự kiện rõ hơn | Không phát nhiều lần do tiếp xúc rung |
| Camera đi theo có độ trễ | Tạo đà thị giác | Không làm mất vùng cần quan sát |
| Bụi hoặc vệt trượt | Giải thích vận tốc và giảm tốc | Không che rìa sàn hoặc tín hiệu quan trọng |

Đây là các giả thuyết trình bày cần thử, không bảo đảm mọi người sẽ cảm nhận giống nhau. Một âm trầm kéo dài có thể làm khối nghe nặng hơn với nhóm thử này nhưng lại gây khó chịu khi lặp quá nhiều.

Tách biến dạng **hình vẽ** khỏi biến dạng **hình va chạm** trừ khi thay đổi tiếp xúc là một phần thiết kế. Nếu khối được vẽ nén xuống còn nửa chiều cao nhưng collider giữ nguyên, cần bảo đảm chênh lệch hình và luật không gây cảm giác va chạm vô lý. Nếu quyết định đổi collider, phải kiểm tra các trường hợp sát tường, dưới trần và đang tiếp xúc.

Đừng dùng hiệu ứng để che lỗi: một tiếng “cạch” không sửa việc khối thỉnh thoảng xuyên sàn; rung camera không giải thích được vì sao cùng một thao tác lại cho hai quãng dừng khác nhau.

## 9. Nhất quán thời gian trước, tinh chỉnh cảm giác sau

Thử điều chỉnh một hệ có bước cập nhật không ổn định giống như đo chiều dài bằng thước đang co giãn. Bạn khó biết trải nghiệm khác nhau vì tham số hay vì lịch chạy.

### Bước mô phỏng và khung hình là hai nhịp khác nhau

Bước mô phỏng là đơn vị tiến thời gian của trạng thái trò chơi. Khung hình là lần trình bày lên màn hình. Một khung có thể chứa không bước, một bước hoặc nhiều bước mô phỏng, tùy kiến trúc.

Box2D khuyến nghị dùng bước thời gian cố định; tăng số bước con có thể cải thiện độ chính xác nhưng làm tăng công việc cần thực hiện. Đây là quyết định chất lượng và hiệu năng, không phải nút biến một mô hình khó điều khiển thành thú vị. [Box2D: Simulation](https://box2d.org/documentation/md_simulation.html)

Trong nguyên mẫu, hãy xác định:

- Đầu vào được lấy mẫu ở đâu và chuyển sang bước mô phỏng nào?
- Một sự kiện nhấn có được giữ lại nếu khung hình hiện tại chưa có bước mô phỏng không?
- Đồ họa đọc trạng thái hiện tại hay nội suy giữa hai trạng thái?
- Camera dùng cùng nguồn vị trí với hình vẽ hay đang đọc trực tiếp vị trí vật lý ở nhịp khác?
- Khi máy quá tải, hệ thống giới hạn số bước bù như thế nào?

Giới hạn bước bù bảo vệ thời gian khung hình nhưng có thể làm thời gian mô phỏng chậm lại hoặc phải xử lý phần thời gian dư theo một chính sách khác. Không gọi đó là “không ảnh hưởng gameplay” nếu chưa đo.

### Nội suy không sửa trạng thái sai

Nội suy hình ảnh giữa hai trạng thái vật lý có thể giảm cảm giác giật theo nhịp bước. Nó không sửa đường đi sai, không ngăn xuyên vật và thường phải được xem cùng độ trễ trình bày. Giữ việc nội suy ở lớp trình bày; không dùng vị trí hình vẽ đã nội suy làm đầu vào tùy tiện cho bước vật lý tiếp theo.

### Phân biệt độ trễ và quán tính

Nếu không thấy phản ứng trong một khoảng sau khi nhấn, hãy ghi riêng:

1. Thời điểm nhận được sự kiện đầu vào.
2. Bước đầu tiên luật điều khiển xử lý sự kiện.
3. Bước đầu tiên vận tốc hoặc trạng thái đổi.
4. Khung hình đầu tiên thể hiện thay đổi.

Gia tốc thấp khiến chuyển động tăng chậm nhưng trạng thái vẫn có thể đổi ngay bước đầu. Hàng đợi đầu vào xử lý muộn lại là vấn đề khác. Tăng gia tốc không sửa được một sự kiện đang bị bỏ quên vài khung hình.

## 10. Va chạm nên phục vụ lời hứa nào?

Một khối điều khiển thường cần tiếp đất ổn định, lên dốc có quy tắc và không vướng vào những gờ nhỏ không mang ý nghĩa chơi. Đó là yêu cầu thiết kế hợp lệ, nhưng các hỗ trợ tiếp xúc phải được đặt trong phạm vi rõ ràng.

Ví dụ, một bộ điều khiển có thể dùng vùng dung sai tiếp xúc hoặc bám mặt dốc để giảm việc khối bị tách khỏi mặt đỡ do sai số nhỏ. Trong Godot 4.5, `CharacterBody2D` có các thuộc tính như `safe_margin` phục vụ phục hồi va chạm và `floor_snap_length` phục vụ bám sàn. Ý nghĩa và điều kiện áp dụng cụ thể thuộc giao diện của engine, không phải hai tên khác nhau cho cửa sổ ân hạn nhảy. [Tài liệu CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html)

Trước khi tăng dung sai, hãy thử:

- Mặt phẳng rộng, dốc vừa và dốc sát ngưỡng cho phép.
- Mép bục, khe hẹp và góc trong.
- Khối đứng yên, chạy nhanh và rời sàn theo hướng lên.
- Bục di chuyển lên, xuống và ngang nếu trò chơi có loại này.
- Các kích thước collider được hỗ trợ thực sự.

Dung sai quá lớn có thể tạo cảm giác đứng cách mặt sàn, bám sai mép hoặc không đi lọt khoảng hở nhìn có vẻ đủ rộng. Dung sai quá nhỏ có thể làm lộ rung và thay đổi tiếp xúc. Không dùng một hằng số khổng lồ để che mọi lỗi hình học.

Đồng thời, xác định đúng điểm cần bảo toàn tính mô phỏng. Trong trò xếp đồ chơi, góc tiếp xúc và độ ổn định của chồng khối có thể là kỹ năng trung tâm, nên tự động chỉnh khối đứng thẳng sẽ phá trò chơi. Trong một trò nhảy bục, cùng kiểu tự chỉnh hướng có thể chỉ là cách giữ hình ảnh rõ. Vai trò của cơ chế quyết định đánh đổi phù hợp.

## 11. Thử nghiệm A/B mà không tự đánh lừa mình

### Chuẩn bị một đường thử ngắn

Dùng một cảnh có ít yếu tố nhưng đại diện cho hành động chính:

- Một đoạn phẳng để khởi động, thả hướng và đảo chiều.
- Hai hoặc ba bục có khoảng cách đã biết.
- Một vị trí tiếp đất yêu cầu dừng tương đối chính xác.
- Một mặt dốc nếu dốc thuộc phạm vi trò chơi.

Giữ cùng camera, âm thanh, tốc độ dựng hình mục tiêu, thiết bị đầu vào và bố cục khi so hai bộ tham số vật lý. Nếu muốn so camera, giữ vật lý cố định ở lượt thử đó.

### Thay một nhóm nguyên nhân có giải thích

Không bắt buộc chỉ đổi đúng một con số. Một giả thuyết như “tăng tốc chạy nhưng giữ quãng dừng mục tiêu” có thể cần đổi cả tốc độ tối đa và giảm tốc. Tuy nhiên phải ghi rõ đây là một cấu hình phối hợp, không được kết luận tác dụng riêng của từng biến từ phép thử đó.

Một bản ghi nhỏ có thể gồm:

| Trường | Ví dụ ghi chép |
|---|---|
| Giả thuyết | Giảm quãng trôi giúp căn vị trí tiếp đất dễ hơn |
| Thay đổi | Chỉ tăng `brake`; giữ tốc độ và bố cục |
| Chỉ số | Quãng dừng, số lần phải sửa hướng, số lần dừng đúng vùng |
| Quan sát | Người chơi có nhìn ra khối còn đang trôi không? |
| Mặt trái cần theo dõi | Có mất cảm giác nặng hoặc mất thử thách kiểm soát không? |
| Quyết định | Giữ, bỏ hoặc thử trung gian kèm lý do |

### Đo kết quả và hỏi cách người chơi hiểu kết quả

Tỷ lệ hoàn thành cao hơn có thể phản ánh điều khiển tốt hơn, nhưng cũng có thể do thử thách đã bị làm mất. Thời gian hoàn thành thấp hơn không tự đồng nghĩa trải nghiệm tốt hơn.

Hỏi những câu gắn với hành động vừa diễn ra:

- “Ở lần trượt khỏi vùng này, bạn nghĩ nguyên nhân là gì?”
- “Khi đổi hướng ở đây, phản ứng có giống bạn mong đợi không?”
- “Bạn đã thay đổi cách bấm như thế nào sau vài lượt?”

Tránh mở đầu bằng “Bản B có nhạy hơn không?” khi bạn đang muốn chứng minh bản B tốt hơn. Cho phép câu trả lời trái với kỳ vọng. Ghi nhận sự khác biệt giữa người mới, người đã quen bản cũ và người có nhu cầu hỗ trợ đầu vào.

Với số người thử ít, dùng kết quả để phát hiện vấn đề và hình thành vòng thử tiếp theo. Không trình bày một vài lượt quan sát như bằng chứng thống kê cho mọi người chơi.

## 12. Những đánh đổi vượt ra ngoài một máy chơi đơn

### Chơi nhiều người

Điều khiển nhạy ở máy cục bộ có thể vẫn không ổn khi trạng thái có thẩm quyền từ máy chủ liên tục sửa lại vị trí. Các quy tắc như coyote time, đệm lệnh, giới hạn vận tốc và tiêu thụ quyền nhảy phải được xác định trong cùng mô hình thời gian mà hệ mạng dùng.

Các câu hỏi thiết kế cần trả lời:

- Máy nào có quyền quyết định một cú nhảy hợp lệ?
- Lệnh mang dấu thời gian hay số thứ tự bước nào?
- Khi dự đoán lại, sự kiện âm thanh hoặc hiệu ứng có bị phát thêm không?
- Trợ giúp đầu vào được áp dụng giống nhau ở phía dự đoán và phía xác nhận không?
- Một thay đổi vật lý có làm các bản ghi đầu vào cũ không còn tái hiện cùng kết quả không?

Đây là yêu cầu phối hợp hệ thống, không phải lý do tự động loại bỏ mọi hỗ trợ điều khiển. Không đồng nhất cảm giác nhất quán với yêu cầu mọi máy chạy mô phỏng giống từng bit; kiến trúc mạng được chọn sẽ quyết định cơ chế đồng bộ phù hợp.

### Hiệu năng và nền tảng

Thêm collider chi tiết, tiếp xúc, bước con hay phép dò mặt sàn đều có chi phí. Chỉ trả chi phí đó khi nó cải thiện điều người chơi cần. Dùng hình va chạm đơn giản cho khối đồ chơi thường dễ kiểm soát hơn một hình bám sát từng chi tiết trang trí.

Đo thời gian mô phỏng trên thiết bị mục tiêu, nhất là cảnh đông vật thể và nhiều tiếp xúc. Đừng chỉ đo một khối trên mặt phẳng rồi kết luận cấu hình đủ cho cả màn.

Giảm chất lượng vật lý theo nền tảng có thể ảnh hưởng lối chơi. Nếu thay đổi nhịp mô phỏng hoặc số bước con, phải thử lại tiếp xúc và hành động sát ngưỡng; ưu tiên giảm chi phí trang trí không tác động luật trước khi thay đổi phần quyết định thành bại.

### Khả năng tiếp cận

Người chơi không có cùng khả năng bấm nhanh, giữ nút lâu hoặc phối hợp nhiều nút. Tùy trò chơi, có thể cung cấp tùy chọn đệm rộng hơn, nhấn thay cho giữ hoặc chế độ hỗ trợ căn vị trí. Phải nói rõ tác dụng của tùy chọn và kiểm tra nó không tạo trạng thái lỗi.

Không dùng màu hoặc âm thanh làm kênh duy nhất để truyền đạt trạng thái quan trọng. Một tín hiệu nhận lệnh có thể kết hợp thay đổi hình dạng, biểu tượng hoặc hoạt họa để người chơi vẫn nhận biết trong điều kiện tắt tiếng hoặc khó phân biệt màu.

## Lỗi thường gặp và cách sửa

Chẩn đoán theo triệu chứng giúp tránh chỉnh tham số cảm tính. Mỗi hàng dưới đây ghép biểu hiện, giả thuyết gây hệ quả và cách phân biệt để sửa đúng chỗ.

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả cần kiểm tra | Thử nghiệm phân biệt | Cách sửa cụ thể |
|---|---|---|---|
| Thả nút mà trôi quá xa | Giảm tốc thấp hoặc sự kiện nhả bị xử lý muộn làm khối vượt vùng dừng | Ghi thời điểm nhả và vận tốc theo từng bước | Nếu sự kiện đến trễ, sửa hàng đợi đầu vào; nếu vận tốc giảm ngay nhưng quá chậm, chọn lại `brake` từ quãng dừng mục tiêu rồi đo lại |
| Khối đổi hướng chậm dù dừng nhanh | Đổi hướng dùng gia tốc khác với giảm tốc; tăng `brake` không tác động nhánh này | So đi phải–thả–trái với đổi thẳng phải–trái | Chỉnh đúng gia tốc đảo hướng hoặc tách nhánh phanh khi đầu vào ngược chiều; ghi rõ luật mới và đo thời gian đổi dấu |
| Rung khi di chuyển đều | Nhịp vật lý, hình vẽ và camera không khớp làm ảnh dao động dù trạng thái ổn | Tắt camera theo sau, hiển thị vị trí vật lý và vị trí vẽ | Cập nhật trạng thái trong nhịp vật lý; nội suy hình vẽ và cho camera đọc cùng nguồn trình bày, không ghi ngược vị trí nội suy |
| Nhảy đôi ngoài thiết kế | Quyền ân hạn hoặc lệnh đệm không bị tiêu thụ nên một ý định phát động nhiều lần | Ghi mã lệnh và số lần được thực hiện | Tiêu thụ mã lệnh khi nhảy, khóa quyền ân hạn sau nhảy và chỉ cấp lại khi có tiếp đất hợp lệ |
| Bấm sát tiếp đất đôi khi không nhảy | Sự kiện mất giữa hai nhịp, thứ tự cập nhật sai hoặc đệm hết hạn | Ghi thời điểm nhấn, tiếp đất và tiêu thụ lệnh | Giữ sự kiện đến bước xử lý, định nghĩa hạn theo thời gian và kiểm tra lại lệnh còn hạn ở thời điểm tiếp đất đã chọn |
| Chạm góc nhỏ bị khựng | Hình va chạm hoặc phân loại sàn/tường khiến bộ điều khiển mất hướng di chuyển | Dùng hình học đơn giản và hiển thị pháp tuyến tiếp xúc | Đơn giản hóa collider, sửa phân loại tiếp xúc hoặc chính sách trượt; thử lại mép và khe trước khi tăng dung sai |
| Chỉ khó điều khiển trên máy yếu | Bước bù quá tải hoặc đầu vào trễ tạo nhịp phản hồi không đều | Đối chiếu số bước mô phỏng và thời gian khung | Giảm chi phí đã đo được, giới hạn bước bù bằng chính sách rõ ràng; kiểm lại thời gian trò chơi và hành động sát ngưỡng |
| Tăng khối lượng nhưng vẫn thấy quá nhẹ | Trọng lượng cảm nhận còn phụ thuộc hình ảnh, âm thanh, camera; tăng khối lượng có thể chỉ đổi tương tác lực | Giữ vật lý, thay từng lớp trình bày để so | Giữ số đo điều khiển đạt yêu cầu rồi đồng bộ hoạt họa và âm tiếp đất với sự kiện thật; không dùng rung camera để che lỗi va chạm |

Không phải lúc nào cũng cần chỉnh vật lý. Có lúc sửa tín hiệu tiếp đất là đúng; có lúc phải sửa thứ tự xử lý đầu vào; có lúc chính bố cục màn đòi hỏi mức chính xác vượt khả năng điều khiển hiện có.

## Bài thực hành

### Bài 1 — Đọc đúng quãng dừng

Một khối đồ chơi đang chạy `5 u/s`. Thiết kế muốn nó dừng trong `0,25 s` với giảm tốc có độ lớn không đổi. Bỏ qua sai số rời rạc.

1. Tính giảm tốc cần thiết và quãng dừng.
2. Nếu tăng tốc chạy lên `7,5 u/s` nhưng giữ giảm tốc đó, thời gian và quãng dừng mới là bao nhiêu?
3. Nếu vẫn muốn giữ quãng dừng ban đầu ở tốc độ mới, cần giảm tốc bao nhiêu?
4. Vì sao không thể chỉ tăng tốc tối đa rồi cho rằng mọi bục trong màn vẫn cân bằng?

### Bài 2 — Cú nhảy khác nhau ở hai nửa

Khối cần lên cao `2 u` sau `0,4 s`. Sau đỉnh, thiết kế dùng gia tốc rơi `36 u/s²`. Giả sử cú nhảy bắt đầu và kết thúc cùng độ cao, vận tốc ngang không đổi `3 u/s`, không có vật cản.

1. Tính gia tốc đi lên và vận tốc nhảy ban đầu.
2. Tính thời gian từ đỉnh về độ cao ban đầu và tổng thời gian.
3. Tính quãng ngang lý tưởng.
4. Nêu hai lý do kết quả trong nguyên mẫu có thể khác công thức.

### Bài 3 — Kiểm tra đúng biên của hỗ trợ đầu vào

Một bộ điều khiển khối đồ chơi dùng cửa sổ ân hạn `C = 80 ms`, đệm lệnh `B = 100 ms`; cả hai tính **bao gồm mốc cuối**, tức tuổi hợp lệ nằm trong `[0, C]` hoặc `[0, B]`. Chỉ cạnh nhấn tạo lệnh mới. Mỗi ca sau bắt đầu độc lập, chưa dùng quyền nhảy và chưa tiêu thụ lệnh; đồng hồ dùng mili giây nguyên để bài này không có sai số so sánh số thực.

| Ca | Dữ kiện | Thời điểm xét |
|---|---|---:|
| A | Lần được sàn đỡ cuối ở `1000`; nhấn ở `1080`; hiện không có sàn | 1080 |
| B | Lần được sàn đỡ cuối ở `1000`; nhấn ở `1081`; hiện không có sàn | 1081 |
| C | Nhấn ở `990`; tiếp đất hợp lệ ở `1090` | 1090 |
| D | Nhấn ở `989`; tiếp đất hợp lệ ở `1090` | 1090 |

1. Xuất bảng A–D gồm tuổi lệnh, lệnh còn hạn hay không, quyền nhảy hiện tại và có thực hiện cú nhảy tại thời điểm xét không.
2. Với ca C, người chơi tiếp tục giữ nút và bước kế tiếp ở `1098` vẫn chưa tiếp đất trở lại. Nêu trạng thái phải tiêu thụ/khóa để cùng lệnh không tạo cú nhảy thứ hai.
3. Giải thích vì sao C và D khác nhau dù cả hai đều đã tiếp đất; không tự nới cửa sổ để làm mọi ca thành công.

### Bài 4 — Thiết kế một phép thử có thể giải thích

Dùng mô hình JavaScript trong bài với `DT = 1/120 s`, cập nhật vận tốc trước vị trí bằng `moveToward`. Phép dừng bắt đầu ở `x = 0, v = 4 u/s`; không có va chạm hoặc lực khác.

1. Tạo một cấu hình thứ ba giữ `maxSpeed = 4`, `accel = 20`, nhưng chọn `brake = 8`.
2. Dự đoán thời gian dừng và quãng dừng liên tục từ vận tốc `4 u/s` trước khi chạy.
3. Chạy lại và so sai khác rời rạc với dự đoán.
4. Viết một giả thuyết về cảm giác của cấu hình thứ ba so với `responsive`.
5. Thiết kế một cảnh thử ngắn, hai chỉ số và một câu hỏi không dẫn dắt để đánh giá giả thuyết đó.

Không cần khẳng định cấu hình nào tốt nhất. Kết quả tốt là giải thích được cấu hình phục vụ ý đồ nào và đánh đổi điều gì.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

Với `v₀ = 5`, `t = 0,25`:

\[
b = v_0/t = 20\;u/s^2,\qquad
s = v_0^2/(2b) = 25/40 = 0,625\;u.
\]

Giữ `b = 20` và tăng tốc độ lên `7,5`:

\[
t = 7,5/20 = 0,375\;s,\qquad
s = 56,25/40 = 1,40625\;u.
\]

Muốn giữ quãng dừng `0,625 u`:

\[
b = \frac{7,5^2}{2\times0,625} = 45\;u/s^2.
\]

Thay đổi tốc độ ảnh hưởng quãng dừng, quãng di chuyển trên không và khoảng không gian tương ứng với các cửa sổ hỗ trợ. Vì thế cần kiểm tra lại bố cục và thử thách, không chỉ sửa một tham số.

### Đáp án bài 2

\[
g_{\text{lên}} = 2\times2/0,4^2 = 25\;u/s^2,
\qquad v_0 = 2\times2/0,4 = 10\;u/s.
\]

\[
t_{\text{xuống}} = \sqrt{4/36} = 1/3\;s,
\qquad T \approx 0,7333\;s.
\]

Quãng ngang lý tưởng là `3 × 0,7333 ≈ 2,2 u`. Đây là quãng đi của điểm tham chiếu trong mô hình; nó chưa trực tiếp là khoảng cách mép hai bục, vì kích thước collider và vị trí xuất phát cũng quan trọng.

Sai khác trong nguyên mẫu có thể đến từ tích phân theo bước, thời điểm đổi gia tốc quanh đỉnh, cắt nhảy khi thả nút, giới hạn vận tốc, hoặc chạm vật cản. Chỉ cần nêu hai nguyên nhân có liên quan và giải thích cơ chế, không cộng mọi nguyên nhân như thể chúng chắc chắn cùng xảy ra.

### Đáp án bài 3

| Ca | Tuổi lệnh | Lệnh còn hạn? | Quyền nhảy tại thời điểm xét | Nhảy? |
|---|---:|---|---|---|
| A | 0 ms | Có | Có: tuổi ân hạn `80 ms = C` | Có |
| B | 0 ms | Có | Không: tuổi ân hạn `81 ms > C` | Không |
| C | 100 ms | Có | Có: vừa tiếp đất hợp lệ | Có |
| D | 101 ms | Không | Có: vừa tiếp đất hợp lệ | Không |

B chỉ chưa được nhảy ở thời điểm xét, không có nghĩa lệnh lập tức bị xóa: nó có thể còn nằm trong đệm đến khi hết hạn theo chính sách đã nêu. Ở C, sau khi thực hiện phải tiêu thụ lệnh và khóa quyền ân hạn; giữ nút không tạo cạnh nhấn mới. Vì thế bước `1098` không được nhảy lại khi chưa tiếp đất thật và chưa có lệnh mới. D có sàn nhưng thiếu lệnh còn hạn; điều kiện nhảy là giao của quyền và lệnh, không phải chỉ cần một trong hai.

### Đáp án bài 4

`b = 8 u/s²` cho `t_dừng = 0,5 s`, `s_dừng = 1 u`. Với cách tích phân của chương trình và `DT = 1/120 s`, quãng dừng khoảng `0,9833 u`.

Một giả thuyết hợp lý: cấu hình thứ ba khởi động nhanh như `responsive` nhưng giữ đà sau khi nhả rõ hơn, nên có thể truyền tải cảm giác trượt mà vẫn cho phép nhập cuộc nhanh. Mặt trái dự kiến là cần chuẩn bị dừng sớm hơn.

Cảnh thử có thể yêu cầu chạy đến một vùng tô nền rồi dừng trong vùng. Hai chỉ số là độ lệch điểm dừng và số lần người chơi phải sửa hướng. Một câu hỏi không dẫn dắt: “Bạn dựa vào dấu hiệu nào để quyết định thả hướng?” Kết luận cần cân nhắc cả độ chính xác lẫn trải nghiệm mong muốn, không chỉ chọn giá trị có ít lỗi nhất.

</details>

## Câu hỏi tự kiểm tra

1. Độ trung thành với mô hình và cảm giác điều khiển tốt khác nhau thế nào? Vì sao tăng số bước giải không tự sửa gia tốc quá thấp?
2. Vì sao tăng khối lượng của một vật thể không bảo đảm người chơi thấy nó nặng hơn, nhất là khi mã điều khiển đặt vận tốc trực tiếp?
3. Nội suy hình ảnh có thể sửa khối xuyên sàn hoặc lệnh đầu vào bị mất không? Nó nên sở hữu trạng thái nào?
4. Vì sao nhân vận tốc với cùng hệ số mỗi khung hình có thể cho hai quãng trượt khác nhau ở 30 và 120 FPS?
5. `safe_margin`, bám sàn, ân hạn rời mép và đệm lệnh có phải bốn tên của cùng một cơ chế không?
6. Bộ kiểm tra giới hạn tốc độ và đối xứng đã đạt thì còn thiếu điều gì để kết luận cấu hình tốt cho người chơi và dùng được trong nhiều người?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Độ trung thành nói về việc giải đúng mô hình đã chọn; khả năng điều khiển nói về mức hỗ trợ hành động chơi. Bước giải nhỏ hơn có thể mô tả chính xác hơn một gia tốc vẫn quá thấp, nên phải sửa đúng tham số hoặc ý đồ điều khiển chứ không chỉ chi phí bộ giải.
2. Cảm nhận còn đến từ thời gian tăng/dừng, hình vẽ, camera và âm thanh. Nếu vận tốc bị mã đặt theo luật không dùng khối lượng, đổi khối lượng không trực tiếp thay đường đi đó; cần xác định hệ nào sở hữu chuyển động trước khi chỉnh.
3. Không. Nội suy chỉ tạo trạng thái vẽ mượt giữa các trạng thái mô phỏng; nó không sửa va chạm hoặc khôi phục sự kiện. Lớp trình bày sở hữu kết quả vẽ, còn trạng thái vật lý và hàng đợi đầu vào có chủ sở hữu riêng.
4. Mỗi giây có số lần nhân khác nhau: với hệ số `r`, kết quả sau một giây phụ thuộc `r^30` hay `r^120`. Dùng quan hệ thời gian như `exp(-k × dt)` cho thành phần suy giảm, hoặc đặt luật trong nhịp mô phỏng cố định rồi vẫn kiểm tra các nhánh khác.
5. Không. `safe_margin` là dung sai phục hồi va chạm; bám sàn hỗ trợ giữ tiếp xúc với mặt đỡ; ân hạn giữ quyền nhảy ngắn sau rời mép; đệm lưu ý định nhấn trước khi quyền sẵn sàng. Đổi dung sai không thay thế việc tiêu thụ lệnh và giới hạn hai cửa sổ thời gian.
6. Còn cần thử trải nghiệm có hình ảnh, âm thanh, bố cục và thiết bị mục tiêu, đo cả mặt trái của cấu hình. Với nhiều người, phải xác định thẩm quyền, lịch đầu vào, dự đoán/sửa trạng thái và chống lặp hiệu ứng; kiểm tra cục bộ không chứng minh đồng bộ hay giống từng bit giữa nền tảng.

</details>

## Checklist trước khi xuất bản

- [ ] Viết rõ hợp đồng cảm giác và ít nhất một đại lượng đo cho từng hành động cốt lõi.
- [ ] Chỉ định một chủ sở hữu cho trạng thái chuyển động; kiểm tra lớp hình vẽ không ghi ngược vị trí mô phỏng.
- [ ] Đo thời gian tăng tốc, quãng dừng từ cùng tốc độ đầu và thời gian đảo chiều bằng các phép thử riêng.
- [ ] Ghi đơn vị và bước thời gian; chạy kiểm tra chia đôi bước để quan sát sai khác của mô hình thử.
- [ ] Kiểm tra nhánh giảm tốc sát 0 không đảo chiều, cùng nhánh từ chối đầu vào không hợp lệ.
- [ ] Thử cửa sổ hỗ trợ ở trước mốc, đúng mốc và sau mốc; xác nhận mỗi cạnh nhấn chỉ được tiêu thụ một lần.
- [ ] Thử sàn, dốc, mép, khe và bục chuyển động thực sự có trong phạm vi trò chơi trước khi chốt dung sai.
- [ ] Kiểm tra âm thanh và hoạt họa phản ánh sự kiện thật, không che tín hiệu cần chơi hoặc dùng một kênh duy nhất.
- [ ] So cấu hình với cùng cảnh và thiết bị, ghi cả kết quả đo lẫn câu trả lời không dẫn dắt của người thử.
- [ ] Đo chi phí mô phỏng và đầu vào trên thiết bị mục tiêu; nếu có mạng, kiểm chứng quyền nhảy và hiệu ứng khi dự đoán lại.

## Tổng kết

Cân bằng tính chân thực với cảm giác chơi là công việc thiết kế một hệ quy luật có mục tiêu. Hãy giữ mô phỏng ở nơi tương tác vật lý tạo giá trị, dùng điều khiển có chủ đích ở nơi người chơi cần quyền chủ động, và làm rõ mọi hỗ trợ bằng giới hạn nhất quán.

Quy trình hữu ích là: mô tả trải nghiệm mong muốn, xác định đại lượng có thể đo, chọn quyền sở hữu chuyển động, xây một mô hình tối giản, kiểm tra thời gian và tiếp xúc, rồi thử với người chơi trên bối cảnh thực. Một thông số chỉ đáng giữ khi bạn giải thích được nó giúp hành động nào, đánh đổi điều gì và còn hoạt động ổn định trong phạm vi trò chơi hỗ trợ.

## Tài liệu tham khảo

1. [Godot 4.5 — Physics introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/physics_introduction.html): Tra cứu vai trò của các loại thân vật lý, quyền điều khiển chuyển động và nhịp xử lý vật lý cố định.
2. [Godot 4.5 — CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html): Tra cứu bộ điều khiển bằng mã, `move_and_slide()`, `safe_margin` và `floor_snap_length` để phân biệt hỗ trợ tiếp xúc với hỗ trợ đầu vào.
3. [Box2D — Simulation](https://box2d.org/documentation/md_simulation.html): Tra cứu bước mô phỏng cố định, bước con và mô hình thân động/động học; dùng để cân nhắc độ chính xác, quyền điều khiển và chi phí khi chọn mức mô phỏng.
