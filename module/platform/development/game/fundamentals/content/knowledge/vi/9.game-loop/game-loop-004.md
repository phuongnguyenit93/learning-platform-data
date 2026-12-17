# Sử dụng delta time và tránh phụ thuộc tốc độ khung hình

> Trọng tâm của bài học là mô tả thay đổi theo thời gian được mô phỏng, thay vì theo số lần vòng lặp được gọi. Nguyên tắc cốt lõi: mỗi đại lượng cần có đơn vị, mỗi bước cập nhật cần có khoảng thời gian rõ ràng và mọi phần thời gian bị bỏ qua phải là một quyết định được ghi nhận, không phải một “cách sửa FPS” âm thầm.

## Mục tiêu học tập

- Chuyển quy tắc “mỗi khung cộng một lượng” thành tốc độ có đơn vị trên giây.
- Phân biệt tốc độ, gia tốc, độ dời đã tính sẵn và hành động chỉ xảy ra một lần.
- Giải thích vì sao nhân với delta time là cần thiết nhưng không đủ để mọi mô phỏng cho kết quả giống nhau.
- Xử lý có chủ đích bước dài, tạm dừng, thay đổi tốc độ thời gian và nhịp tác vụ định kỳ.
- So sánh nhiều lịch khung hình có cùng thời lượng bằng dữ liệu trạng thái và phép kiểm tra, không chỉ nhìn chuyển động.

## 1. Một lần cập nhật không phải một đơn vị thời gian

Giả sử một xe chở hạt đi sang phải. Đoạn mã sau không nói xe đi nhanh bao nhiêu theo thời gian:

```js
x += 0.05;
```

Nó nói xe đi **0,05 đơn vị trong mỗi lần gọi**. Nếu mã chạy một lần mỗi khung hiển thị:

| Nhịp gọi ổn định | Số lần trong hai giây | Quãng đường từ quy tắc trên |
| :--- | ---: | ---: |
| 30 lần/giây | 60 | 3 đơn vị |
| 60 lần/giây | 120 | 6 đơn vị |
| 144 lần/giây | 288 | 14,4 đơn vị |

Người dùng màn hình nhanh hơn không nên được xe nhanh hơn. Tối ưu đồ họa cũng không nên làm thay đổi luật di chuyển.

Nếu ý định là **3 đơn vị/giây**, viết:

```js
const speedUnitsPerSecond = 3;
x += speedUnitsPerSecond * deltaSeconds;
```

Trong một khoảng 1/30 giây, xe đi 0,1 đơn vị. Trong một khoảng 1/144 giây, xe đi khoảng 0,020833 đơn vị. Các bước khác nhau nhưng tổng quãng đường sau hai giây đều xấp xỉ 6, nếu xe chạy cùng hướng, không gặp giới hạn và được mô phỏng đủ hai giây.

### Delta là hiệu giữa hai mốc của cùng một đồng hồ

Với hai mốc liên tiếp:

- Mốc trước: 12.500 ms.
- Mốc hiện tại: 12.520 ms.
- Khoảng thời gian: 20 ms, tức **0,020 giây**.

Không lấy mốc thứ nhất từ đồng hồ hệ thống rồi lấy mốc thứ hai từ một API có gốc thời gian khác. Đồng hồ dùng để đo khoảng thời gian nên có tính đơn điệu; việc người dùng chỉnh lịch không được biến một bước gameplay thành khoảng thời gian âm.

Tên biến là một phần của hợp đồng:

```js
const rawDeltaSeconds = (currentTimestampMs - previousTimestampMs) / 1000;
```

Một sai lệch hệ số 1.000 thường đến từ việc dùng mili giây như giây. Viết tên rõ ràng dễ phát hiện lỗi hơn một biến chung tên `delta`.

Trên web, callback `requestAnimationFrame` cung cấp timestamp theo mili giây; không được giả định luôn có một callback sau mỗi 16,67 ms. Hành vi callback ở tab nền cũng cần được tính tới khi thiết kế tiếp tục phiên. [MDN — requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame)

### Không suy ra delta chỉ từ con số FPS trên HUD

“60 FPS” có thể là một giá trị làm tròn hoặc trung bình. Một giây gồm 59 khung rất ngắn và một lần khựng dài không tương đương với 60 khoảng đều nhau đối với va chạm, lấy mẫu đầu vào và cảm giác điều khiển.

Khi có timestamp thực, dùng các hiệu thời gian thực của callback. Dãy `1 / 60` trong bài chỉ là **dữ liệu kiểm thử tổng hợp**, không phải cách đo nhịp chạy của một ứng dụng thật.

## 2. Chọn công thức bằng đơn vị và ý nghĩa của dữ liệu

Câu hỏi đầu tiên không phải “dòng nào cần nhân delta?”, mà là “đại lượng này biểu diễn lượng thay đổi hay tốc độ thay đổi?”.

| Đại lượng | Đơn vị ví dụ | Cách dùng trong bước dài dt giây |
| :--- | :--- | :--- |
| Vị trí | m | Giữ giá trị đang có; cộng độ dời |
| Vận tốc | m/s | Tạo độ dời bằng vận tốc nhân dt khi phù hợp mô hình |
| Gia tốc | m/s² | Tạo thay đổi vận tốc bằng gia tốc nhân dt |
| Tốc độ hồi năng lượng | điểm/s | Cộng tốc độ nhân dt, rồi áp dụng giới hạn đã định |
| Tốc độ quay | rad/s | Giới hạn lượng góc đổi bằng tốc độ nhân dt |
| Độ dời chuột do API trả về | pixel trong lần lấy mẫu | Không tự nhân dt lần nữa |
| Số xu nhận khi một kiện được giao | xu/lần giao | Cộng một lần cho sự kiện được luật chấp nhận |
| Hệ số nội suy | Không có đơn vị | Phải biết nó được tạo từ thời gian như thế nào |

### Tốc độ hằng trong một khoảng

Nếu vận tốc không đổi trong bước:

```js
position += velocity * dt;
```

Về đơn vị: m/s nhân s cho m. Nhân thêm dt nữa sẽ cho m·s, không còn là một độ dời đúng nghĩa.

Nếu một hàm nhận **vận tốc**, đưa cho nó vận tốc. Nếu hàm nhận **độ dời**, đưa độ dời. Một API của engine có thể tự tích phân thời gian. Tên như `Move`, `MovePosition`, `velocity` hay `ApplyForce` không đủ để tự suy ra có cần nhân dt; phải đọc hợp đồng của đúng hàm, chế độ lực và callback đang dùng.

### Gia tốc không được “sửa” bằng cùng một thao tác ở mọi nơi

Hai dòng dưới đây là tích phân Euler bán ẩn khi gia tốc được giữ trong bước:

```js
velocity += acceleration * dt;
position += velocity * dt;
```

Chúng có đơn vị đúng, nhưng vị trí thường vẫn thay đổi theo cách chia bước. Với vị trí và vận tốc đầu bằng 0, gia tốc 2 m/s² trong một giây:

- Một bước dài 1 s: vận tốc cuối 2 m/s, vị trí cuối 2 m.
- Hai bước dài 0,5 s: vận tốc cuối vẫn 2 m/s, vị trí cuối 1,5 m.
- Nghiệm liên tục của bài toán gia tốc hằng: vị trí cuối 1 m.

Đây không phải bằng chứng “dt không hoạt động”. Đây là sai số của phương pháp tích phân, và sai số phụ thuộc độ dài bước.

Khi đúng là **gia tốc không đổi suốt bước**, có thể dùng nghiệm:

```js
position += velocity * dt + 0.5 * acceleration * dt * dt;
velocity += acceleration * dt;
```

Phải dùng vận tốc đầu bước ở dòng vị trí. Đây là công thức cho mô hình gia tốc hằng không có va chạm, không phải bộ thay thế tổng quát cho physics engine. Nếu lực phụ thuộc vị trí, có ma sát phức tạp hoặc có vật cản giữa hai mốc thì cần cách mô phỏng khác.

### Đại lượng rời rạc không nhân với thời gian

Khi một lệnh “đóng dấu kiện” hợp lệ, tăng số kiện đã đóng dấu lên 1:

```js
stamps += 1;
```

Không viết `stamps += dt`. Một lệnh được chấp nhận là một sự kiện, không phải một tốc độ.

Ngược lại, việc người chơi **giữ nút** để nạp 12 điểm/giây là một quá trình liên tục. Nó dùng `12 * dt`. Phải phân biệt:

- Nhấn nút: một cạnh sự kiện, cần xử lý tối đa một lần theo chính sách nhận lệnh.
- Giữ nút: một trạng thái có thể được đọc trong nhiều bước.
- Tự lặp theo nhịp: một bộ định thời với chu kỳ cụ thể, không phải mọi callback đều sinh thêm một hành động.

Nhân với dt không tự khử lệnh trùng, cũng không bù được một lần nhấn bị bỏ lỡ giữa hai lần lấy mẫu.

## 3. Chọn đồng hồ và chính sách cho phần thời gian được chấp nhận

Có ít nhất ba loại thời gian thường cần được gọi tên:

1. **Thời gian đo được:** khoảng cách giữa các mốc của đồng hồ chạy ứng dụng.
2. **Thời gian gameplay chấp nhận:** sau khi áp dụng pause, giới hạn bước hoặc đồng bộ lại.
3. **Thời gian của tác vụ có thẩm quyền bên ngoài:** chẳng hạn thời hạn sự kiện do máy chủ xác định.

Một thanh menu có thể cần tiếp tục chạy khi gameplay tạm dừng. Một bộ đếm lượt trong game có thể phải đứng yên. Một hạn nhận thưởng trên máy chủ không được kéo dài chỉ vì máy khách giảm `timeScale`.

### Dòng thời gian nên có một cửa kiểm soát rõ ràng

```mermaid
flowchart TD
    A["Nhận timestamp của callback"] --> B["Kiểm tra mốc đầu và tính delta theo giây"]
    B --> C["Đọc pause và chính sách tiếp tục"]
    C --> D["Chọn phần thời gian chấp nhận"]
    D --> E["Áp dụng hệ số thời gian gameplay"]
    E --> F["Cập nhật luật và trạng thái một lần"]
    F --> G["Tạo snapshot cho hiển thị"]
    D --> H["Ghi phần thời gian bị bỏ hoặc tạm dừng"]
    G --> I["Dựng hình không sửa lại luật"]
    H --> J["Đối soát khi chạy thử"]
    I --> A
```

Mốc đầu tiên thường chỉ thiết lập gốc. Chưa có “mốc trước” thì không tự coi timestamp tuyệt đối là delta.

### Pause cần một chính sách tiếp tục

Ví dụ một game cục bộ chọn:

- Khi chuyển sang nền: gameplay đứng yên.
- Khi trở lại: đặt lại mốc timestamp.
- Khung đầu khi trở lại: chỉ dựng trạng thái hiện tại, chưa tích lũy toàn bộ thời gian ở nền.
- Các trạng thái giữ phím cũ được xóa để tránh xe tiếp tục chạy vì sự kiện thả phím không tới.

Đây là một lựa chọn sản phẩm. Game cần mô phỏng cây trồng trong thời gian vắng mặt có thể dùng một cơ chế cập nhật ngoại tuyến riêng, với giới hạn và dữ liệu phù hợp; không nhất thiết đưa khoảng vắng mặt vào một bước vật lý khổng lồ.

Nếu đã cập nhật mốc timestamp ở mọi callback đang pause, delta khi bỏ pause không chứa cả khoảng pause. Nếu callback ngừng hoàn toàn, chẳng hạn tab nền, cần đồng bộ lại mốc ở đường tiếp tục.

### Clamp không bảo toàn thời gian

Cho `rawDt = 0,5` s và giới hạn `maxDt = 0,1` s:

```js
const accepted = Math.min(rawDt, maxDt);
const dropped = rawDt - accepted;
```

Luật chỉ tiến 0,1 s. **0,4 s còn lại không tự xuất hiện ở khung sau.** Nếu không có bộ tích lũy riêng, nó đã bị bỏ.

Clamp có thể giảm bước nhảy hình ảnh hoặc hạn chế công việc một lần, nhưng không chứng minh:

- Bộ đếm gameplay vẫn theo đúng đồng hồ thực.
- Đã kiểm tra được vật cản nằm giữa hai vị trí.
- Tất cả sự kiện trong khoảng bị bỏ đều được xử lý.
- Hai máy có lịch khung khác nhau vẫn nhận cùng kết quả.

Trong Unity 6.0, các khái niệm thời gian gameplay, hệ số tốc độ và giới hạn delta có quan hệ với nhau; cần đọc đúng nhánh tài liệu thay vì giả định giá trị engine trả về luôn là toàn bộ thời gian thực. [Unity 6.0 — Handling variation in time](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate/time-handling-variations)

Nếu cần bảo toàn thời gian mô phỏng, các lựa chọn gồm chia nhỏ một khoảng, dùng accumulator với bước cố định hoặc đồng bộ trạng thái từ nguồn có thẩm quyền. Mỗi lựa chọn còn có ngân sách xử lý và chính sách khi không bắt kịp. Bài này tập trung vào hợp đồng delta; không xây một bộ lập lịch vật lý tổng quát.

## 4. Một số công thức tưởng đã độc lập FPS nhưng chưa đúng

### “Mỗi khung giảm 10%” phụ thuộc số khung

```js
displayX += (targetX - displayX) * 0.1;
```

Sau n lần, khoảng cách còn lại bằng khoảng cách đầu nhân 0,9 mũ n. Một giây có 30 lần gọi giữ lại khoảng 4,24% khoảng cách, trong khi 60 lần chỉ giữ lại khoảng 0,18%.

Đổi thành `weight = k * dt` là một xấp xỉ tốt hơn ở bước nhỏ, nhưng nhìn chung vẫn phụ thuộc cách chia bước. Bước dài còn có thể đưa weight vượt 1 và gây vượt đích nếu hàm không tự giới hạn.

Với **đích cố định trong bước** và luật bám theo hàm mũ:

```js
const weight = 1 - Math.exp(-followRatePerSecond * dt);
displayX += (targetX - displayX) * weight;
```

Khoảng cách tới đích sau tổng thời gian T bằng khoảng cách đầu nhân `exp(-k * T)`. Với cùng đích, chia T thành các đoạn khác nhau giữ được cùng nghiệm trong sai số số thực. Nếu đích đang di chuyển và được lấy mẫu ở những thời điểm khác nhau, kết quả vẫn có thể khác. Không được lấy bảo đảm của bài toán đích cố định để kết luận cho mọi camera bám.

Tài liệu Godot cũng chỉ rõ sự khác nhau giữa nội suy bám dùng `delta * speed` và trọng số suy giảm mũ. [Godot — Interpolation](https://docs.godotengine.org/en/stable/tutorials/math/interpolation.html)

### “Mỗi khung có 1% cơ hội” không phải cùng một tần suất theo giây

Nếu thử ngẫu nhiên độc lập một lần mỗi callback, tăng FPS làm tăng số lần thử. Đối với một sự kiện ngẫu nhiên theo thời gian, cần mô hình xác suất hoặc bộ định thời đúng mục đích.

Không sửa một cách máy móc bằng `p * dt` cho mọi khoảng thời gian. Ví dụ xác suất có ít nhất một sự kiện của một quá trình Poisson tốc độ lambda là `1 - exp(-lambda * dt)`; nhưng lấy một biến Boolean như vậy vẫn không đếm được nhiều sự kiện trong cùng khoảng. Muốn sinh hoặc đếm nhiều lần phải chọn mô hình tương ứng.

Đối với hành vi có nhịp rõ như “mỗi 0,4 s báo một nhịp”, dùng lịch thời gian. Không cần biến nó thành ngẫu nhiên.

### Timer lặp cần giữ phần vượt mốc

Nếu một timer đang còn 0,05 s mà bước tiếp theo dài 0,12 s:

- Sau khi qua mốc thứ nhất, còn 0,07 s cần được xét cho chu kỳ sau.
- Gán timer trở lại đúng chu kỳ làm mất phần này.
- Nếu bước đủ dài để qua nhiều chu kỳ, chỉ một câu `if` có thể đếm thiếu.

Có thể giữ phần dư bằng cách cộng chu kỳ sau mỗi lần phát hoặc tính số mốc đã đi qua. Tuy nhiên, không dùng vòng `while` không giới hạn để cố bù hàng giờ trong một callback.

Trong ví dụ tiếp theo, tín hiệu nhịp **chỉ là một bộ đếm độc lập**. Vì nó không thay đổi chuyển động hay cấu hình giữa bước nên có thể tính tổng số mốc. Nếu một nhịp sinh vật thể mới rồi vật thể đó phải chuyển động trong phần còn lại của khoảng, phải giải quyết thứ tự sự kiện và phần thời gian sau mốc, không chỉ tăng một bộ đếm.

## 5. Ví dụ hoàn chỉnh: phòng thử thời gian “Băng chuyền hạt giống”

Đây là mô hình chạy dòng lệnh để kiểm tra hợp đồng, không phải game đã có renderer hoặc một phép đo FPS thật. Dữ liệu khung hình được tạo có chủ đích để tái lập.

### Hợp đồng của mô hình

Trong một phiên:

- Xe chạy đều sang phải 3 đơn vị/giây.
- Một dấu kiểm chuyển động khác có gia tốc hằng 2 đơn vị/giây², vận tốc đầu bằng 0.
- Năng lượng đầu 10 điểm, nạp 12 điểm/giây, tối đa 60.
- Giá trị hiển thị bắt đầu ở 0, bám đích cố định 6 với hệ số suy giảm 4 trên giây.
- Cứ qua một mốc 0,4 s gameplay thì bộ đếm nhịp tăng 1.
- Lệnh đóng dấu được gửi đúng một lần trước khi chạy, tăng `stamps` lên 1, không nhân dt.
- Không có va chạm, thay đổi đích, lực phụ thuộc vị trí hoặc lệnh mới ở giữa bước.

Sau **hai giây gameplay** không bị cắt:

| Trường | Giá trị phải đạt |
| :--- | :--- |
| Thời gian mô phỏng | 2 s |
| Vị trí xe đều | 6 đơn vị |
| Vị trí dấu kiểm có gia tốc | 4 đơn vị |
| Vận tốc dấu kiểm | 4 đơn vị/s |
| Năng lượng | 34 điểm |
| Giá trị hiển thị | 6 × (1 − exp(−8)), khoảng 5,997987 |
| Số nhịp | 5 |
| Số lần đóng dấu | 1 |

Phải so sánh **thời gian gameplay được chấp nhận**, không gán mọi phép chạy có cùng thời gian thực là cùng điều kiện.

### Chương trình tự chứa

Để miền kiểm thử hữu hạn và dễ đối soát, phòng thử chỉ nhận raw delta từ 0 tới 60 giây mỗi lời gọi, scale từ 0 tới 4 và tổng thời gian mô phỏng không quá 1.000.000 giây. Đầu vào ngoài miền bị từ chối, không tự sửa. Giá trị mặc định không clamp chỉ dùng để so nghiệm của mô hình không va chạm; nó không phải khuyến nghị đưa một bước 60 giây vào physics engine.

Lưu nội dung dưới đây thành `delta-lab.mjs` trong thư mục thực hành riêng, rồi chạy `node delta-lab.mjs`. Không cần package ngoài. Chương trình dùng module chuẩn `node:assert/strict`.

```js
import assert from "node:assert/strict";

const RULES = Object.freeze({
  speed: 3,
  acceleration: 2,
  chargeRate: 12,
  chargeCap: 60,
  target: 6,
  followRate: 4,
  period: 0.4
});

// Dung sai cho đồng hồ demo ngắn, không phải epsilon gameplay phổ quát.
const TIME_EPS = 1e-10;

function finiteRange(name, value, min, max) {
  if (!Number.isFinite(value) || value < min || value > max) {
    throw new RangeError(name + " outside allowed range");
  }
}

function initialState() {
  return Object.freeze({
    simSeconds: 0,
    routeX: 0,
    acceleratedX: 0,
    velocity: 0,
    charge: 10,
    displayX: 0,
    pulses: 0,
    stamps: 0
  });
}

function stamp(state) {
  return Object.freeze({ ...state, stamps: state.stamps + 1 });
}

function simulate(state, dt) {
  // frame() chỉ tạo dt trong [0, 240] theo hợp đồng của phòng thử.
  finiteRange("simulation delta seconds", dt, 0, 240);
  if (dt === 0) return state;

  const nextTime = state.simSeconds + dt;
  if (nextTime > 1000000) throw new RangeError("demo time horizon");

  const next = {
    simSeconds: nextTime,
    routeX: state.routeX + RULES.speed * dt,
    acceleratedX: state.acceleratedX
      + state.velocity * dt
      + 0.5 * RULES.acceleration * dt * dt,
    velocity: state.velocity + RULES.acceleration * dt,
    charge: Math.min(
      RULES.chargeCap,
      state.charge + RULES.chargeRate * dt
    ),
    displayX: RULES.target
      + (state.displayX - RULES.target) * Math.exp(-RULES.followRate * dt),
    // Chỉ đếm mốc; mốc không tạo thêm đối tượng hay đổi lực giữa bước.
    pulses: Math.floor((nextTime + TIME_EPS) / RULES.period),
    stamps: state.stamps
  };
  return Object.freeze(next);
}

function frame(state, rawSeconds, options = {}) {
  const {
    paused = false,
    scale = 1,
    maxRealSeconds = Infinity
  } = options;

  finiteRange("raw delta seconds", rawSeconds, 0, 60);
  finiteRange("time scale", scale, 0, 4);
  if (typeof paused !== "boolean") throw new TypeError("paused must be boolean");
  if (maxRealSeconds !== Infinity) {
    finiteRange("maximum real delta", maxRealSeconds, Number.MIN_VALUE, 60);
  }

  const acceptedRealSeconds = paused
    ? 0
    : Math.min(rawSeconds, maxRealSeconds);
  const pausedRealSeconds = paused ? rawSeconds : 0;
  const droppedRealSeconds = paused ? 0 : rawSeconds - acceptedRealSeconds;

  return Object.freeze({
    state: simulate(state, acceptedRealSeconds * scale),
    rawSeconds,
    acceptedRealSeconds,
    pausedRealSeconds,
    droppedRealSeconds
  });
}

function regularFrames(hz, durationSeconds) {
  finiteRange("hz", hz, 1, 1000);
  finiteRange("duration", durationSeconds, 0, 60);
  if (!Number.isInteger(hz)) throw new RangeError("hz must be integer");
  const count = Math.floor(durationSeconds * hz);
  const result = Array(count).fill(1 / hz);
  const tail = durationSeconds - count / hz;
  if (tail > 0) result.push(tail);
  return result;
}

function run(rawDeltas, options = {}) {
  let state = stamp(initialState());
  const ledger = {
    raw: 0,
    acceptedReal: 0,
    pausedReal: 0,
    droppedReal: 0
  };
  for (const raw of rawDeltas) {
    const result = frame(state, raw, options);
    state = result.state;
    ledger.raw += result.rawSeconds;
    ledger.acceptedReal += result.acceptedRealSeconds;
    ledger.pausedReal += result.pausedRealSeconds;
    ledger.droppedReal += result.droppedRealSeconds;
  }
  return { state, ledger };
}

function close(actual, expected, tolerance = 1e-9) {
  assert.ok(
    Math.abs(actual - expected) <= tolerance,
    String(actual) + " not close to " + String(expected)
  );
}

function expectAtTime(state, seconds) {
  close(state.simSeconds, seconds);
  close(state.routeX, RULES.speed * seconds);
  close(state.acceleratedX, 0.5 * RULES.acceleration * seconds * seconds);
  close(state.velocity, RULES.acceleration * seconds);
  close(state.charge, Math.min(60, 10 + 12 * seconds));
  close(state.displayX, 6 * (1 - Math.exp(-4 * seconds)));
  assert.equal(state.pulses, Math.floor((seconds + TIME_EPS) / 0.4));
  assert.equal(state.stamps, 1);
}

const schedules = [
  ["30 Hz", regularFrames(30, 2)],
  ["60 Hz", regularFrames(60, 2)],
  ["144 Hz", regularFrames(144, 2)],
  ["hitch 0.5 s", [
    ...Array(10).fill(0.1),
    0.5,
    ...Array(5).fill(0.1)
  ]]
];

const rows = [];
for (const [name, deltas] of schedules) {
  const result = run(deltas);
  expectAtTime(result.state, 2);
  close(result.ledger.raw, 2);
  close(result.ledger.droppedReal, 0);
  rows.push({
    schedule: name,
    calls: deltas.length,
    sim: result.state.simSeconds.toFixed(3),
    x: result.state.routeX.toFixed(3),
    acceleratedX: result.state.acceleratedX.toFixed(3),
    charge: result.state.charge.toFixed(3),
    pulses: result.state.pulses,
    stamps: result.state.stamps
  });
}
console.table(rows);

const hitch = schedules[3][1];
const capped = run(hitch, { maxRealSeconds: 0.1 });
expectAtTime(capped.state, 1.6);
close(capped.ledger.raw, 2);
close(capped.ledger.droppedReal, 0.4);
close(
  capped.ledger.raw,
  capped.ledger.acceptedReal
    + capped.ledger.pausedReal
    + capped.ledger.droppedReal
);

const slow = run(regularFrames(60, 2), { scale: 0.5 });
expectAtTime(slow.state, 1);
const fast = run(regularFrames(60, 2), { scale: 2 });
expectAtTime(fast.state, 4);

const beforePause = stamp(initialState());
const paused = frame(beforePause, 15, { paused: true, maxRealSeconds: 0.1 });
assert.equal(paused.state, beforePause);
close(paused.pausedRealSeconds, 15);
close(paused.droppedRealSeconds, 0);
const resumed = frame(paused.state, 0.1);
expectAtTime(resumed.state, 0.1);

assert.equal(simulate(beforePause, 0), beforePause);
assert.throws(() => frame(beforePause, -0.1), RangeError);
assert.throws(() => frame(beforePause, NaN), RangeError);
assert.throws(() => frame(beforePause, Infinity), RangeError);
assert.throws(() => frame(beforePause, 0.1, { scale: -1 }), RangeError);
assert.throws(() => frame(beforePause, 0.1, { maxRealSeconds: 0 }), RangeError);
assert.throws(() => frame(beforePause, 0.1, { paused: "yes" }), TypeError);

console.log("PASS: schedules, accounting, pause, scale and invalid input.");
console.log(
  "Clamp raw=" + capped.ledger.raw.toFixed(3)
  + " accepted=" + capped.ledger.acceptedReal.toFixed(3)
  + " dropped=" + capped.ledger.droppedReal.toFixed(3)
);
```

Bảng đầu phải cho cùng các trường trạng thái ở bốn lịch: `sim=2.000`, `x=6.000`, `acceleratedX=4.000`, `charge=34.000`, `pulses=5`, `stamps=1`. Số lần gọi lần lượt là 60, 120, 288 và 16. Phép chạy clamp riêng báo `raw=2.000 accepted=1.600 dropped=0.400`.

### Đọc kết quả và các quyết định thiết kế

**Thứ nhất, cửa thời gian được đặt trước mô phỏng.** `frame` chọn khoảng thực nào được chấp nhận rồi mới nhân hệ số gameplay. Lõi luật không tự đọc đồng hồ hệ thống; do đó cùng một lịch delta có thể chạy lại.

**Thứ hai, mô hình được chọn để có nghiệm kiểm chứng.** Xe tốc độ hằng và dấu kiểm gia tốc hằng có công thức tham chiếu theo tổng thời gian. Nếu đổi sang Euler bán ẩn rồi vẫn đòi vị trí trùng ở mọi lịch, bộ kiểm tra sẽ phản đối vì ta đã đổi phương pháp nhưng chưa đổi tiêu chuẩn sai số.

**Thứ ba, dấu kiểm hiển thị không ghi ngược vào luật.** `displayX` chỉ minh họa cách bám một đích cố định. Không dùng nó thay cho `routeX` khi tính vị trí gameplay. Nội suy hoặc làm mượt là lựa chọn trình bày, trừ khi chính luật đã quy định khác.

**Thứ tư, hành động một lần đứng ngoài tích phân.** `stamp` được gọi một lần trước các khung. Một bản tích hợp có input thật phải tự bảo đảm chỉ tiêu thụ lệnh một lần. Nếu đặt `stamp(state)` vào trong vòng lặp, nhịp 144 Hz sẽ đóng nhiều dấu hơn; nhân dt vào số dấu không phải cách sửa.

**Thứ năm, phần bị clamp có sổ đối soát.** Hai giây đo được trong lịch hitch chỉ tạo 1,6 giây gameplay khi giới hạn là 0,1 s. Xe đi 4,8 đơn vị, không phải 6. Bảng này làm sự đánh đổi hiện ra thay vì che nó dưới một giá trị FPS trung bình.

**Thứ sáu, phép đếm timer có miền áp dụng rõ.** `TIME_EPS` chỉ giúp tránh việc sai số cộng nhỏ làm bỏ mốc thập phân trong bài thử ngắn. Nó có thể coi một giá trị rất sát phía trước mốc là đã chạm mốc. Đây không phải cách định nghĩa thời hạn cạnh tranh hoặc hạn nhận thưởng. Với các luật đó, cần đơn vị/tick, phép so sánh và nguồn thẩm quyền phù hợp.

### Những nhánh biên được chọn có chủ đích

- **dt bằng 0:** không mô phỏng thêm, không phát nhịp, không đóng dấu lần nữa.
- **Delta âm hoặc không hữu hạn:** bị từ chối trước khi cập nhật. Không dùng `Math.abs` để che việc đồng hồ bị trộn.
- **Pause 15 giây:** trạng thái giữ nguyên; 15 giây được ghi vào cột pause, không âm thầm tính là thời gian gameplay hoặc thời gian clamp.
- **Scale bằng 0:** khoảng thực vẫn có thể được chấp nhận nhưng delta gameplay bằng 0. Đây là điểm khác giữa đo thời gian và cho luật tiến.
- **Đúng mốc nhịp:** hai giây chứa các mốc 0,4; 0,8; 1,2; 1,6; 2,0 nên đếm năm, không phải bốn.
- **Năng lượng chạm trần:** luật lấy tối đa 60; không để nhiều khung nhỏ tạo vượt trần.
- **Bước dài không bị clamp:** công thức của mô hình vẫn tính được, nhưng không chứng minh sẽ không xuyên vật cản vì mô hình hoàn toàn không có vật cản.

Trong engine, callback cập nhật theo khung và callback bước vật lý là hai đường khác nhau. Chọn đúng nơi sở hữu chuyển động trước khi chuyển các công thức của phòng thử vào một nhân vật có va chạm. [Godot — Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html)

## 6. Đo mức phụ thuộc FPS bằng một phép thử công bằng

Một phép kiểm tra nên giữ cùng các dữ kiện sau:

- Trạng thái đầu, seed nếu có ngẫu nhiên và cấu hình luật.
- Tổng thời gian gameplay được chấp nhận.
- Dòng lệnh với thời điểm có ý nghĩa tương đương.
- Quy tắc xử lý mốc kết thúc, giới hạn và thứ tự sự kiện.
- Dung sai số học theo đại lượng, thay vì làm tròn toàn bộ trạng thái rồi coi bằng nhau.

Thay đổi có chủ đích **cách chia khoảng thời gian**. Có thể dùng các lịch đều 30/60/144 Hz, lịch xen kẽ bước ngắn–dài, một hitch đơn và lịch chứa delta bằng 0.

### Đầu vào ở giữa bước là một điều kiện riêng

Một người đổi hướng ở giây 0,75. Lịch A có callback đúng lúc đó; lịch B chỉ đọc trạng thái phím ở 0,70 và 0,80. Hai lần lấy mẫu không tự biết cùng một lịch sử đầu vào.

Tùy loại game, có thể:

- Ghi thời điểm sự kiện rồi chia bước ở biên lệnh.
- Gán lệnh cho tick mô phỏng theo quy ước.
- Chấp nhận độ trễ lấy mẫu có giới hạn và đo nó.
- Dùng cơ chế của hệ thống input/physics thay vì tự dựng một đồng hồ cạnh tranh.

Không kết luận thuật toán chuyển động sai chỉ vì so hai bản nhận lệnh ở thời điểm khác nhau. Ngược lại, không dùng công thức dt đúng để phủ nhận một lỗi nhận lệnh thật.

### Đo đúng lớp

| Quan sát | Có thể kiểm tra gì? | Chưa đủ kết luận gì? |
| :--- | :--- | :--- |
| Xe đi 6 đơn vị sau 2 s mô phỏng ở ba lịch | Công thức tốc độ hằng và lịch thời gian đang được dùng nhất quán | Cảm giác điều khiển trên thiết bị thật |
| State trùng nhưng hình ảnh giật ở 30 FPS | Luật và trình bày cần được tách khi chẩn đoán | dt đã “làm game mượt” |
| Chạy hitch bị hụt 0,4 s | Có clamp hoặc bỏ thời gian theo chính sách | Timer bị sai số số thực |
| Euler cho vị trí khác nhưng vận tốc cuối trùng | Phương pháp tích phân cần được xem xét | Tăng thêm một phép nhân dt sẽ sửa được |
| Nhịp định kỳ đúng số nhưng hiệu ứng dồn một khung | Chính sách phát lại/trình bày tín hiệu cần được chọn | Lõi đếm nhịp nhất thiết sai |

Khi tăng FPS, thời gian phản hồi và hình thức chuyển động có thể tốt hơn dù tốc độ theo giây giữ nguyên. “Độc lập FPS” ở đây là một hợp đồng về ý nghĩa và kết quả, không phải tuyên bố mọi màn hình tạo cảm giác như nhau.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa theo hợp đồng |
| :--- | :--- | :--- |
| Cộng một quãng đường cố định trong callback theo khung | Máy gọi nhiều lần hơn cho nhân vật nhanh hơn | Định nghĩa tốc độ trên giây và tích phân đúng một lần |
| Nhân dt vào cả vận tốc đưa cho API lẫn độ dời API đã tính | Chuyển động quá chậm, còn thay đổi theo bước | Đọc đơn vị đầu vào/đầu ra; ghi rõ lớp nào tích phân |
| Dùng mili giây như giây | Thay đổi lớn hơn dự kiến khoảng 1.000 lần | Chuyển ở ranh giới timestamp và dùng tên biến có đơn vị |
| Gán dt = 1/FPS lấy từ HUD | Bỏ lịch khựng thực, dùng trung bình thay khoảng từng bước | Dùng timestamp hoặc delta đúng callback của engine |
| Nhân dt vào phần thưởng một lần | Số lượng phần thưởng phụ thuộc thời điểm và thời lượng khung | Xác nhận sự kiện một lần, cộng lượng cố định |
| Cho rằng có dt thì Euler hay va chạm nào cũng độc lập lịch bước | Khác vị trí, xuyên vật cản hoặc khác thứ tự kết thúc | Chọn phương pháp, bước mô phỏng và kiểm tra biên thích hợp |
| Clamp rồi vẫn so với quãng đường theo toàn bộ đồng hồ thực | Bị hụt thời gian nhưng chẩn đoán nhầm tốc độ | Ghi accepted/dropped; so trên cùng thời gian được chấp nhận |
| Tiếp tục phiên bằng delta chứa cả khoảng ở nền | Nhân vật nhảy xa, timer và hiệu ứng dồn | Chọn chính sách nền/tiếp tục; đồng bộ mốc nếu gameplay phải đứng yên |
| Reset timer lặp về nguyên chu kỳ ở mỗi lần quá hạn | Mất phần dư và giảm tần suất khi bước dài | Giữ phần dư hoặc tính mốc; có ngân sách xử lý bù |
| Làm mượt vị trí hiển thị rồi dùng lại làm nguồn luật | Tham số camera/hiệu ứng làm thay đổi mô phỏng | Snapshot một chiều; không ghi ngược trạng thái nội suy |

## Bài thực hành

### Bài 1. Sửa một quy tắc theo khung và kiểm tra đơn vị

Một thanh nạp đang dùng `charge += 0.2` trong mỗi callback. Tại 60 callback/giây, người thiết kế thấy tốc độ vừa ý. Thanh bắt đầu ở 5 điểm, tối đa 50.

Yêu cầu:

1. Suy ra tốc độ theo điểm/giây và viết dòng cập nhật đúng với dt theo giây.
2. Tính số điểm sau hai giây ở lịch đều 30, 60 và 120 callback/giây cho cả bản cũ và bản sửa.
3. Cho biết ở giây thứ tư bản sửa còn tăng được bao nhiêu trước khi chạm trần.
4. Giải thích vì sao một sự kiện “nhận thêm 3 điểm do hoàn thành nhiệm vụ” không được dùng cùng công thức tốc độ.

### Bài 2. Đối soát hitch và pause

Một xe tốc độ 4 đơn vị/giây bắt đầu tại x = 0. Bốn delta thực liên tiếp là 0,02; 0,03; 0,25; 0,10 giây. Mỗi callback chỉ chấp nhận tối đa 0,10 giây, không có accumulator, scale = 1.

Sau đó ứng dụng ở nền 8 giây. Hợp đồng là không mô phỏng ở nền, đặt lại mốc khi trở lại; callback đầu sau khi thiết lập lại mốc đo được delta 0,04 giây.

Nộp bảng cho từng delta, gồm raw, accepted, dropped và x cuối. Ghi riêng khoảng ở nền. Tính x sau bước tiếp tục; nêu vì sao không được cộng bù 8 giây bằng một bước.

### Bài 3. Phân biệt lỗi công thức với sai số tích phân

Vị trí/vận tốc đầu đều bằng 0, gia tốc không đổi 4 đơn vị/giây² trong một giây. Không có va chạm hoặc giới hạn.

1. Tính vị trí/vận tốc bằng Euler bán ẩn cho một bước 1 s và bốn bước 0,25 s.
2. Tính cùng đại lượng bằng công thức gia tốc hằng dùng vận tốc đầu bước.
3. Viết một kiểm tra cho lịch 30/60/144 Hz để bảo vệ công thức thứ hai.
4. Nêu điều kiện nào sẽ làm tiêu chuẩn “phải trùng nghiệm gia tốc hằng” không còn phù hợp.

### Bài 4. Tổng hợp đầu vào có mốc thời gian và lệnh một lần

Một xe có x = 0 và năng lượng = 10. Callback nhận các timestamp thực 0, 100, 250 và 500 ms của cùng đồng hồ. Mốc 0 chỉ khởi tạo. Không clamp, không pause; scale gameplay cố định 0,5. Vận tốc theo thời gian gameplay là +4 đơn vị/giây trước t thực = 150 ms và −2 đơn vị/giây từ mốc đó trở đi. Năng lượng tự nạp 8 điểm/giây gameplay, không có trần trong bài này.

Dòng sự kiện có một yêu cầu nhận thưởng R1 tại 150 ms, cộng đúng 3 điểm nếu chưa nhận; cùng ID R1 được gửi lại tại 500 ms. Mỗi ID chỉ được chấp nhận một lần. Đầu vào có timestamp nên bộ cập nhật phải chia khoảng ở mốc đổi hướng; sự kiện tại đầu khoảng mới được xử lý trước khi mô phỏng khoảng ấy. Thứ tự cộng thưởng và nạp trong bài không đổi kết quả, vì không có trần.

Nộp:

1. Bảng sau mỗi callback: raw delta, delta gameplay, x, năng lượng và số lần chấp nhận R1. Ghi các khoảng con của callback 250 ms.
2. Kết quả x nếu bản sai lấy hướng mới nhất tại callback và áp dụng hướng đó cho toàn khoảng vừa qua. Giải thích vì sao nhân dt đúng vẫn chưa sửa được lỗi này.
3. Giả mã cho ranh giới timestamp → chia khoảng → mô phỏng → tiêu thụ ID thưởng; ba điều kiện kiểm thử bảo vệ vị trí cuối, năng lượng và chống nhận trùng. Không dùng vị trí hiển thị làm đầu vào luật.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Tốc độ cũ được chọn ngầm là 0,2 × 60 = 12 điểm/giây. Dòng sửa là `charge = Math.min(50, charge + 12 * dt)`.

| Lịch trong hai giây | Số callback | Bản cũ từ 5 điểm | Bản sửa từ 5 điểm |
| :--- | ---: | ---: | ---: |
| 30/giây | 60 | 17 | 29 |
| 60/giây | 120 | 29 | 29 |
| 120/giây | 240 | 50 do trần | 29 |

Bản sửa từ 5 tới 50 cần 45/12 = 3,75 s. Sau ba giây nó có 41, nên **trong giây thứ tư** chỉ tăng thêm 9 điểm rồi giữ ở 50; không tăng trọn 12. Nếu câu hỏi là tại đúng t = 4 s thì nó đã ở trần, còn có thể tăng 0. Sự kiện nhiệm vụ cộng 3 một lần vì đó là lượng thưởng theo một kết quả, không phải tốc độ thưởng 3 điểm/giây.

**Bài 2.** Không có phần thời gian chờ bù:

| Bước | raw (s) | accepted (s) | dropped (s) | x cuối |
| :--- | ---: | ---: | ---: | ---: |
| 1 | 0,02 | 0,02 | 0 | 0,08 |
| 2 | 0,03 | 0,03 | 0 | 0,20 |
| 3 | 0,25 | 0,10 | 0,15 | 0,60 |
| 4 | 0,10 | 0,10 | 0 | 1,00 |
| Ở nền | 8,00 | 0 | Không xếp vào clamp; ghi pause 8,00 | 1,00 |
| Tiếp tục | 0,04 | 0,04 | 0 | 1,16 |

Trước khi ở nền, raw = 0,40 s, accepted = 0,25 s, dropped = 0,15 s. Bước tiếp tục chỉ tiến 0,04 s. Cộng thêm 8 s sẽ vi phạm hợp đồng “đứng yên ở nền”; nếu muốn cập nhật ngoại tuyến, đó phải là một chính sách khác chứ không là ngẫu nhiên do mốc timestamp cũ.

**Bài 3.** Euler bán ẩn một bước: v = 4, x = 4. Với bốn bước 0,25 s, các vận tốc sau cập nhật lần lượt 1; 2; 3; 4, các độ dời 0,25; 0,50; 0,75; 1,00, tổng x = 2,5. Công thức gia tốc hằng cho cả hai lịch v = 4, x = 2.

Một kiểm tra ngắn, dùng các hàm của phòng thử hoặc một lõi độc lập, là:

```js
for (const hz of [30, 60, 144]) {
  let x = 0;
  let v = 0;
  const dt = 1 / hz;
  for (let i = 0; i < hz; i += 1) {
    x += v * dt + 0.5 * 4 * dt * dt;
    v += 4 * dt;
  }
  assert.ok(Math.abs(x - 2) < 1e-9);
  assert.ok(Math.abs(v - 4) < 1e-9);
}
```

Tiêu chuẩn cần đổi khi gia tốc không hằng, có va chạm, có lực phụ thuộc vị trí/vận tốc, có đổi input ở thời điểm chưa được mô hình hóa hoặc có chính sách clamp làm tổng thời gian mô phỏng khác nhau. Không thay dung sai thật lớn chỉ để làm phép thử xanh.

**Bài 4.** Đổi mili giây sang giây đúng một lần ở ranh giới timestamp, sau đó nhân thời gian của từng khoảng con với scale. Không nhân vận tốc với scale thêm lần nữa nếu đã dùng delta gameplay.

| Callback thực | raw delta (s) | delta gameplay (s) | x cuối | Năng lượng cuối | R1 được chấp nhận tích lũy |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 0 ms | Chưa có | 0 | 0 | 10 | 0 |
| 100 ms | 0,10 | 0,05 | 0,20 | 10,40 | 0 |
| 250 ms | 0,15 | 0,075 | 0,20 | 14,00 | 1 |
| 500 ms | 0,25 | 0,125 | −0,05 | 15,00 | 1 |

Trong callback 250 ms, khoảng thực 100→150 ms cho dt gameplay = 0,025 s: xe đi +0,10 tới x = 0,30, năng lượng tới 10,60. Tại 150 ms, đổi vận tốc thành −2 và nhận R1: năng lượng thành 13,60. Khoảng 150→250 ms cho dt gameplay = 0,05 s: xe đi −0,10 tới x = 0,20, năng lượng thành 14,00. Callback cuối nạp thêm 8 × 0,125 = 1 điểm; R1 gửi lại không tạo thêm 3 điểm.

Bản lấy hướng cuối callback dùng −2 cho toàn khoảng 100→250 ms: x sau 250 ms = 0,20 − 2 × 0,075 = 0,05. Sau 500 ms nó ở −0,20. Các phép nhân có đơn vị đúng nhưng lịch sử đầu vào bị gán sai; dt không tự phục hồi phần 100→150 ms cần dùng hướng cũ.

Giả mã sau giả định sự kiện được sắp theo timestamp, chỉ lấy những sự kiện trong khoảng vừa mở; một sự kiện trên biên chỉ được tiêu thụ một lần:

```text
Với callback đầu: lưu mốc thực; không mô phỏng.
Với callback tiếp theo:
  Kiểm tra mốc không lùi và các sự kiện thuộc đúng phiên.
  Đặt cursor = mốc callback trước.
  Với từng mốc sự kiện t trong khoảng tới callback hiện tại:
    Mô phỏng từ cursor tới t bằng dtGameplay = (t - cursor) * 0,5.
    Áp dụng đổi hướng tại t.
    Nếu có thưởng ID chưa nhận: ghi ID và cộng 3 đúng một lần.
    Đặt cursor = t.
  Mô phỏng phần từ cursor tới callback hiện tại.
  Lưu mốc callback và tạo snapshot cho hiển thị.
```

Ba điều kiện hồi quy tối thiểu: x cuối gần −0,05 trong dung sai 1e−9; năng lượng cuối gần 15 và số ID thưởng bằng 1; phát lại R1 sau callback cuối không đổi năng lượng hoặc vị trí. Có thể chia thêm callback tại 150 ms: với cùng dòng sự kiện, kết quả cuối phải giữ nguyên trong dung sai. Không khẳng định điều đó cho đầu vào chỉ được lấy mẫu trạng thái phím, vì bản đó không có timestamp của đổi hướng để chia lại.

</details>

## Câu hỏi tự kiểm tra

1. Một hàm đã nhận độ dời do hệ thống input tích lũy. Tại sao nhân thêm dt có thể làm nó sai?
2. Vì sao `lerp(current, target, 0.1)` mỗi khung khác `1 - exp(-k * dt)`, ngay cả khi cả hai nhìn đều mềm?
3. Nếu tăng FPS không đổi quãng đường sau hai giây, đã đủ chứng minh nhân vật không xuyên tường chưa?
4. Một lịch có tổng raw = 2 s nhưng accepted = 1,6 s có được dùng để kết luận “nhân vật chậm 20% vì lỗi delta” không?
5. Scale bằng 0 và pause cùng cho delta gameplay bằng 0 trong phòng thử. Vì sao vẫn cần phân biệt chúng trong sổ thời gian và các hệ thống giao diện?
6. Một nhịp định kỳ làm đổi vận tốc xe. Vì sao công thức đếm tổng số nhịp ở cuối bước không còn đủ để xác định vị trí?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Độ dời đã là lượng trong lần lấy mẫu; nhân thêm thời gian tạo thêm một phép tích phân không có trong hợp đồng. Phải phân biệt nó với vận tốc hoặc trục input không có đơn vị.
2. Hệ số 0,1 phụ thuộc số lần gọi. Trọng số mũ dựa trên thời gian và có tính chất ghép bước với đích cố định; khi đích thay đổi trong bước vẫn cần xét cách lấy mẫu.
3. Chưa. Đó chỉ là kiểm tra chuyển động tự do. Một bước dài có thể đi từ trước tới sau tường mà không có vị trí cuối nằm trong tường; cần chính sách va chạm và phép thử tương ứng.
4. Không. Trước hết phải giải thích 0,4 s đã được bỏ do chính sách nào. Với tốc độ hằng, quãng đường theo 1,6 s là đúng nếu hợp đồng chỉ chấp nhận 1,6 s; vấn đề cần quyết định có thể là chính sách mất thời gian, không phải công thức vận tốc.
5. Trong phòng thử, scale = 0 vẫn ghi raw vào accepted real rồi cho thời gian gameplay bằng 0; pause ghi raw vào paused real và accepted real bằng 0. Hai phép chọn có kết quả gameplay tức thời giống nhau nhưng nguyên nhân, số liệu và quyền chạy UI có thể khác. UI dùng đồng hồ thực là quyết định riêng; không suy ra nó phải dừng chỉ từ delta gameplay.
6. Các mốc nhịp không còn độc lập với chuyển động. Phải mô phỏng tới từng mốc, áp dụng thay đổi vận tốc theo thứ tự đã công bố rồi mô phỏng phần còn lại, hoặc dùng một nghiệm tương đương. Chỉ cộng số nhịp sau khi tích phân toàn khoảng bằng vận tốc cũ sẽ tạo sai vị trí, dù số nhịp cuối đúng.

</details>

## Checklist nghiệm thu delta time

- [ ] Mỗi biến thời gian nêu rõ đơn vị giây hoặc mili giây và được chuyển đúng một lần.
- [ ] Hai timestamp dùng để tính delta thuộc cùng đồng hồ, có chính sách khi mốc lùi hoặc không hữu hạn.
- [ ] Mốc đầu và khung tiếp tục sau ở nền không biến timestamp tuyệt đối/khoảng pause thành một bước gameplay.
- [ ] Mỗi API nhận vận tốc hay độ dời đã được xác định; không tích phân thời gian hai lần.
- [ ] Lệnh một lần có điều kiện nhận riêng, không bị nhân dt hoặc lặp theo số callback.
- [ ] Pause, scale và clamp có thứ tự xử lý rõ cùng sổ raw/accepted/paused/dropped đối soát được.
- [ ] Các lịch 30/60/144 Hz và hitch được so trên cùng trạng thái đầu, dòng lệnh và thời gian gameplay chấp nhận.
- [ ] Sai số vị trí của phương pháp tích phân được kiểm tra bằng tiêu chuẩn phù hợp, không tăng epsilon để che khác biệt mô hình.
- [ ] Timer giữ phần dư hoặc mốc; nếu nhịp thay đổi luật giữa bước thì phần thời gian sau mốc được xử lý đúng thứ tự.
- [ ] Dữ liệu làm mượt/nội suy chỉ chảy tới renderer; thay nhịp vẽ không sửa snapshot nguồn luật.
- [ ] Báo cáo phân biệt phép thử Node tổng hợp với kiểm tra va chạm, renderer và thiết bị thật chưa thực hiện.

## Ghi nhớ

Ghi nhớ theo thứ tự: **chốt đơn vị → chọn đồng hồ → chọn phần thời gian được mô phỏng → cập nhật đúng đại lượng → kiểm tra nhiều cách chia bước → phân biệt luật với hình ảnh**. Delta time là dữ liệu đầu vào có hợp đồng, không phải một hệ số thần kỳ làm mọi hệ thống tự độc lập FPS.

## Tài liệu tham khảo

- [MDN — Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra đơn vị timestamp, lịch callback và hành vi ở tab nền trước khi viết ranh giới đo thời gian cho trình duyệt.
- [Godot Engine — Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html): đối chiếu callback theo khung và bước vật lý; xác định callback và trách nhiệm mô phỏng trong engine.
- [Godot Engine — Interpolation](https://docs.godotengine.org/en/stable/tutorials/math/interpolation.html): xem khác biệt giữa tỷ lệ bám theo lần gọi, xấp xỉ weight theo delta và trọng số suy giảm mũ.
- [Unity 6.0 — Handling variation in time](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate/time-handling-variations): đối chiếu thời gian gameplay/thời gian thực, time scale và cách giới hạn delta. Mẫu Node của bài là thiết kế riêng, không mô phỏng toàn bộ bộ lập lịch của Unity.

Các liên kết chính thức được đối chiếu khi soạn bài; nhánh stable hoặc tài liệu nhà cung cấp có thể thay đổi. Khi áp dụng cho dự án, lưu phiên bản engine, callback và chính sách thời gian đã kiểm chứng cùng với kết quả thử.
