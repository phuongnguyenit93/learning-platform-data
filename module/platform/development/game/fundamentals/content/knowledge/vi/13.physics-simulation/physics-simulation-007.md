# Xử lý vật thể tốc độ cao và va chạm liên tục

> **Trọng tâm bài học:** phát hiện tiếp xúc trên cả khoảng chuyển động của quân đồ chơi ảo, thay vì chỉ kiểm tra hai vị trí đầu–cuối. **Nguyên tắc cốt lõi:** tìm tiếp xúc sớm nhất theo mô hình đã chọn, áp dụng phản hồi rồi xử lý phần thời gian còn lại trong ngân sách hữu hạn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện rủi ro bỏ sót tiếp xúc bằng quãng đường tương đối trong một bước, thay vì chỉ nhìn một con số tốc độ.
- Phân biệt kiểm tra rời rạc, chia bước, quét hình và giải thời điểm tiếp xúc đầu tiên.
- Diễn giải `fraction` của một phép quét và dùng đúng phần thời gian còn lại.
- Triển khai phép quét hộp chữ nhật không xoay với vách hộp tĩnh trong 2D.
- Chọn chính sách rõ ràng cho chạm góc, bắt đầu chồng lấn, giới hạn số lần xử lý và sự kiện trò chơi.
- Kiểm tra đúng loại cặp vật thể mà chế độ CCD của thư viện hỗ trợ.

## 1. Bối cảnh và điều kiện áp dụng

Trong một trò chơi bàn trượt ảo, một quân vuông nhỏ có thể nằm hoàn toàn bên trái vách ở đầu bước vật lý, rồi nằm hoàn toàn bên phải vách ở cuối bước. Nếu chỉ kiểm tra hai ảnh chụp trạng thái, hệ thống có thể kết luận rằng không có tiếp xúc nào. Đồ họa vẫn mượt nhưng luật chơi đã sai: quân trượt đi qua một vật cản đáng lẽ phải chặn nó.

Bài này giải thích nguyên nhân đó, cách chọn giữa chia bước và phát hiện va chạm liên tục, rồi xây dựng một ví dụ hình học tối giản có thể chạy độc lập. Mọi tình huống chỉ dùng quân đồ chơi và vách ảo; mục tiêu là giữ tính nhất quán của nguyên mẫu trò chơi, không mô phỏng vật thể ngoài đời.

Kiến thức cần có: vị trí, vận tốc, tích vô hướng, bước thời gian cố định và giao nhau giữa hai hộp AABB. AABB là hộp có các cạnh song song với trục tọa độ. Các ví dụ dùng một đơn vị chiều dài ảo thống nhất và giây; không có quy đổi bắt buộc sang pixel hay mét.

## 2. Vì sao kiểm tra rời rạc có thể bỏ sót tiếp xúc?

### 2.1. Hai trạng thái hợp lệ chưa chứng minh đoạn chuyển động hợp lệ

Gọi bước vật lý là `h`, vận tốc không đổi trong bước là `v`. Vị trí dự kiến:

\[
p_1 = p_0 + vh.
\]

Phát hiện rời rạc chỉ hỏi hai hình có giao nhau tại một thời điểm đã lấy mẫu hay không. Nó không tự kiểm tra toàn bộ khoảng từ `p0` đến `p1`.

Ví dụ một đĩa đồ chơi bán kính `r = 0,1`, tâm ban đầu `x0 = 0`, trượt ngang với `vx = 120`. Với `h = 1/60`, tâm dự kiến đến `x1 = 2`. Vách ảo chiếm khoảng `x ∈ [1; 1,05]` và đủ dài theo phương đứng:

- Đầu bước, mép phải đĩa ở `0,1`, chưa chạm vách.
- Cuối bước, mép trái đĩa ở `1,9`, đã vượt qua vách.
- Giữa bước, đĩa chắc chắn đã có thời điểm chạm vách.

Chỉ sửa vị trí sau khi tìm thấy chồng lấn ở cuối bước không giúp được trường hợp này, vì cuối bước không có chồng lấn để sửa. Hiện tượng bỏ qua vật cản giữa hai lần lấy mẫu thường được gọi là **tunneling**.

### 2.2. “Nhanh” là tương đối với hình học và bước thời gian

Quãng dời trong một bước:

\[
d = \|v\|h.
\]

Một chỉ số cảnh báo thực dụng là:

\[
q = \frac{d_{rel}}{L},
\]

trong đó `d_rel` là quãng dời tương đối giữa hai vật, còn `L` là một kích thước hình học nhỏ có ý nghĩa đối với tình huống. Đây là chỉ số lựa chọn chế độ xử lý, **không phải chứng minh không thể bỏ sót**. Hình học góc cạnh, hướng di chuyển, khoảng cách ban đầu và chuyển động quay đều làm kết quả khác đi.

Trong ví dụ một chiều, khoảng tâm đĩa tạo tiếp xúc với vách là `[1 − r; 1,05 + r] = [0,9; 1,15]`, dài `0,25`. Quãng dời `2` lớn hơn khoảng này nhiều lần. Ví dụ cho thấy phải xét kích thước vật và vách cùng nhau, không dùng ngưỡng kiểu “trên 100 thì bật CCD” cho mọi trò chơi.

### 2.3. Vật quay cũng có thể cần CCD

Một thanh đồ chơi dài quay quanh tâm có thể quét một khoảng lớn ở đầu thanh dù tâm gần như đứng yên. Với điểm cách tâm `R`, tốc độ do quay có độ lớn `|ω|R`. Vì vậy, chỉ kiểm tra vận tốc tịnh tiến của tâm chưa đủ để quyết định vật có nguy cơ bỏ sót tiếp xúc hay không.

Phép quét tuyến tính trong phần thực hành không xử lý chuyển động quay. Không dùng kết quả của nó để suy ra bảo đảm cho mọi hình lồi hoặc mọi chuyển động.

## 3. Bốn công cụ khác nhau, không thay thế hoàn toàn cho nhau

| Công cụ | Câu hỏi nó giải quyết | Điểm cần lưu ý |
|---|---|---|
| Kiểm tra rời rạc | Hai hình có giao nhau tại trạng thái đang xét không? | Có thể bỏ sót tiếp xúc giữa hai trạng thái |
| Chia bước vật lý | Có thể lấy thêm trạng thái trung gian không? | Tăng chi phí, vẫn là lấy mẫu nếu không có phép quét |
| Ray cast | Một điểm chạy theo đoạn có gặp hình nào không? | Không tự đại diện cho bề rộng của quân đồ chơi |
| Shape cast hoặc CCD | Hình chuyển động có tiếp xúc trong cả khoảng không? | Phụ thuộc loại hình, mô hình chuyển động, cặp body và sai số |

**Shape cast** thường là một truy vấn: trả kết quả quét hình theo một quãng dời được yêu cầu. **CCD** trong bộ máy vật lý là cả cơ chế phát hiện và phối hợp với bước mô phỏng; có thể gồm truy vấn quét, tìm thời điểm đầu tiên, xử lý tiếp xúc và chia phần thời gian còn lại. Một truy vấn quét không tự cập nhật toàn bộ thế giới vật lý.

### 3.1. Chia bước giúp được gì?

Nếu chia bước `h` thành `n` phần thì quãng dời mỗi phần, khi vận tốc không đổi, là `d/n`. Điều này giúp lấy mẫu dày hơn và có thể cải thiện độ ổn định của một số ràng buộc. Nhưng một con số `n` cố định không bảo đảm đúng cho mọi vách mỏng, góc chạm và vận tốc.

Trong một cảnh nhỏ, có thể dùng `n ≥ ceil(d / d_mục_tiêu)` làm quy tắc chọn ngân sách thử nghiệm. `d_mục_tiêu` phải gắn với kích thước hình học, không phải hằng số vô nghĩa. Vẫn cần giới hạn số bước để một khung hình chậm không kéo theo chi phí không giới hạn.

### 3.2. Vì sao nội suy hình ảnh không sửa lỗi này?

Nội suy đồ họa chỉ tạo tư thế để vẽ từ các trạng thái mô phỏng. Nó không bổ sung phép kiểm tra tiếp xúc bị thiếu. Cách tiếp cận đúng là sửa đường cập nhật vật lý; sau đó mới nội suy trạng thái đã hợp lệ để hiển thị.

## 4. Thời điểm tiếp xúc đầu tiên: TOI

**Time of impact**, viết tắt TOI, trong bài này là thời điểm tiếp xúc đầu tiên theo mô hình chuyển động đã giả định. Có hai cách biểu diễn:

- `t_hit`: thời gian thực tính bằng giây, thuộc `[0; h]`.
- `α`: tỷ lệ của đoạn chuyển động, thuộc `[0; 1]`.

Quan hệ:

\[
t_{hit}=\alpha h,\qquad p_{hit}=p_0+\alpha(p_1-p_0).
\]

Với đĩa và vách ở trên, tâm đĩa chạm mặt trái vách khi `x = 1 − 0,1 = 0,9`:

\[
t_{hit}=\frac{0,9-0}{120}=0,0075\;s,
\qquad \alpha=\frac{0,9}{2}=0,45.
\]

Thời gian còn lại là:

\[
h_{còn}=(1-0,45)/60\approx0,0091667\;s.
\]

Không được đưa quân đồ chơi đến `x = 2` rồi mới chạy lại toàn bộ `h`. Cũng không nên dừng hẳn ở tiếp xúc mà quên phần còn lại nếu luật chơi yêu cầu nó tiếp tục trượt dọc vách.

### 4.1. Phát hiện và phản hồi là hai bước riêng

Phát hiện cho biết hình nào gặp nhau, tỷ lệ thời gian và hướng cản trở. Phản hồi quyết định luật chơi: dừng, trượt, nảy hay chỉ ghi nhận vùng cảm biến.

Trong trường hợp đơn giản có mặt phẳng tĩnh, pháp tuyến đơn vị `n` hướng từ vách ra phía vật, thành phần vận tốc đi vào vách thỏa `v·n < 0`. Chính sách trượt không ma sát có thể dùng:

\[
v'=v-\min(v\cdot n,0)n.
\]

Nếu vật đang đi ra xa, không loại bỏ thành phần vận tốc đó. Đây không phải bộ giải vật rắn đầy đủ: chưa có mô men, ma sát, khối lượng hay truyền chuyển động giữa hai body động.

### 4.2. Trình tự xử lý một bước

```mermaid
flowchart TD
    A[Trạng thái đầu bước hợp lệ] --> B[Tính quãng dời trong thời gian còn lại]
    B --> C[Lọc ứng viên bằng vùng quét]
    C --> D[Tìm tiếp xúc sớm nhất]
    D --> E{Có tiếp xúc?}
    E -- Không --> F[Đi hết quãng dời còn lại]
    E -- Có --> G[Tiến đến thời điểm tiếp xúc]
    G --> H[Áp dụng luật phản hồi]
    H --> I{Còn thời gian và ngân sách?}
    I -- Có --> B
    I -- Không --> J[Kết thúc với trạng thái rõ ràng]
```

Với nhiều vách, phải chọn TOI nhỏ nhất trong tất cả ứng viên, không chọn vách đầu tiên trong mảng. Các tiếp xúc có TOI bằng nhau trong dung sai cần một chính sách đồng thời, nếu không thứ tự lưu trữ vật cản có thể làm quân đồ chơi rẽ theo hướng khác.

## 5. Từ quét hai hình về quét một điểm

Ta xây dựng nguyên mẫu có giới hạn rõ ràng:

- Quân đồ chơi là hộp AABB, tâm `(x, y)`, nửa kích thước `(hx, hy)`.
- Vách là AABB tĩnh `[minX, maxX] × [minY, maxY]`.
- Quân chỉ tịnh tiến với vận tốc không đổi giữa hai tiếp xúc, không quay.
- Phản hồi là dừng thành phần vận tốc đi vào vách, giữ thành phần trượt.
- Chưa giải nhiều body động, ma sát, độ đàn hồi hoặc trạng thái xuất phát chồng lấn.

### 5.1. Nới rộng vách bằng kích thước quân

Thay vì quét cả quân, nới vách thành:

\[
[minX-hx; maxX+hx]\times[minY-hy; maxY+hy].
\]

Sau đó quét **điểm tâm** của quân qua hộp nới rộng. Với hai AABB không xoay và chuyển động tịnh tiến, đây là phép biến đổi chính xác về hình học. Nếu thay quân hộp bằng đĩa tròn, nới hộp đều trên hai trục tạo góc vuông lớn hơn miền đúng ở góc, nên không được gọi là phép quét đĩa–hộp chính xác.

### 5.2. Giao khoảng thời gian trên từng trục: phương pháp slab

Viết chuyển động tâm theo tỷ lệ `α`:

\[
x(\alpha)=x_0+\alpha d_x,\qquad
 y(\alpha)=y_0+\alpha d_y.
\]

Trên trục X, tìm khoảng tỷ lệ mà tâm nằm trong dải `[loX; hiX]`. Khi `dx ≠ 0`, hai giao điểm là:

\[
a=\frac{loX-x_0}{d_x},\quad b=\frac{hiX-x_0}{d_x}.
\]

Đặt `enterX = min(a, b)`, `exitX = max(a, b)`. Làm tương tự cho Y. Khoảng giao của hai trục:

\[
enter=\max(enterX,enterY),\qquad
exit=\min(exitX,exitY).
\]

Có một tiếp xúc trên đoạn đang xét nếu các khoảng còn giao nhau và điểm vào nằm trong `[0; 1]`, theo chính sách xử lý điểm đầu. Nếu một trục không chuyển động:

- Tâm ở ngoài dải trên trục đó: không thể gặp hộp trong lần quét này.
- Tâm nằm trong hoặc đúng biên dải: trục đó không giới hạn khoảng tỷ lệ.

Trục đạt `enter` cho biết mặt cản trở. Khi cả hai trục cùng đạt `enter`, đó là ca chạm góc. Bài chọn chặn cả hai thành phần, là quy tắc trò chơi ổn định cho quân hộp, không phải mô hình tiếp xúc góc duy nhất có thể có.

## 6. Ví dụ hoàn chỉnh: quân đồ chơi trượt và dừng ở vách

Sản phẩm mẫu là một bước cập nhật cho trò chơi bàn trượt ảo: nhận trạng thái quân cùng danh sách vách tĩnh, trả về trạng thái hoàn tất hoặc lý do phải dừng an toàn. Đầu vào chuẩn là quân tại `(0; 0)`, nửa kích thước `(0,1; 0,1)`, vận tốc `(120; 0)`, vách `x ∈ [1; 1,05]`, `y ∈ [−10; 10]`, `dt = 1/60 s` và ngân sách `4` lần xử lý tiếp xúc. Đầu ra mong đợi là tâm `(0,9; 0)`, vận tốc `(0; 0)`, `events = 1`, `remaining = 0` và `status = complete`.

Đoạn dưới không gọi API của engine. Có thể chạy bằng Node.js hoặc môi trường JavaScript có `console`. Nó thực hiện quét AABB–AABB, chọn vách sớm nhất, cho phép trượt và báo rõ nếu chưa tiêu thụ hết bước.

Dung sai `FRACTION_EPS` áp dụng cho **tỷ lệ thời gian không thứ nguyên**, không được cộng trực tiếp vào tọa độ. Ví dụ chưa có khoảng cách đệm; khi tích hợp vào sản phẩm, cần thiết kế dung sai vị trí theo tỷ lệ thế giới và chính sách tiếp xúc của engine.

```javascript
const FRACTION_EPS = 1e-10;

function sweepAabb(body, dx, dy, wall) {
  const loX = wall.minX - body.hx;
  const hiX = wall.maxX + body.hx;
  const loY = wall.minY - body.hy;
  const hiY = wall.maxY + body.hy;

  // Chồng lấn nghiêm ngặt khác với chỉ chạm một biên.
  if (body.x > loX && body.x < hiX &&
      body.y > loY && body.y < hiY) {
    return { kind: "initial-overlap" };
  }

  let enter = -Infinity;
  let exit = Infinity;
  let blockX = false;
  let blockY = false;

  for (const [axis, p, d, lo, hi] of [
    ["x", body.x, dx, loX, hiX],
    ["y", body.y, dy, loY, hiY]
  ]) {
    if (d === 0) {
      if (p < lo || p > hi) return null;
      continue;
    }
    const a = (lo - p) / d;
    const b = (hi - p) / d;
    const near = Math.min(a, b);
    const far = Math.max(a, b);

    if (near > enter + FRACTION_EPS) {
      enter = near;
      blockX = axis === "x";
      blockY = axis === "y";
    } else if (Math.abs(near - enter) <= FRACTION_EPS) {
      blockX ||= axis === "x";
      blockY ||= axis === "y";
    }
    exit = Math.min(exit, far);
    if (enter > exit + FRACTION_EPS) return null;
  }

  // Bắt đầu trên biên và đi ra: thời điểm vào nằm trong quá khứ.
  if (!Number.isFinite(enter) || enter < -FRACTION_EPS ||
      exit < 0 || enter > 1 || enter > exit + FRACTION_EPS) {
    return null;
  }
  return {
    kind: "hit",
    fraction: Math.max(0, enter),
    blockX,
    blockY
  };
}

function moveToy(body, walls, dt, maxEvents = 4) {
  if (!Number.isFinite(dt) || dt < 0 ||
      !Number.isInteger(maxEvents) || maxEvents < 1) {
    throw new Error("dt và ngân sách xử lý không hợp lệ");
  }
  // Tiền điều kiện: tọa độ/vận tốc hữu hạn, hx/hy > 0,
  // mỗi vách có minX < maxX và minY < maxY.
  let remaining = dt;
  let events = 0;

  while (remaining > 0 && events < maxEvents) {
    const dx = body.vx * remaining;
    const dy = body.vy * remaining;
    let first = null;

    for (const wall of walls) {
      const hit = sweepAabb(body, dx, dy, wall);
      if (hit?.kind === "initial-overlap") {
        return { status: "initial-overlap", remaining, events };
      }
      if (!hit) continue;
      if (!first || hit.fraction < first.fraction - FRACTION_EPS) {
        first = { ...hit };
      } else if (Math.abs(hit.fraction - first.fraction) <= FRACTION_EPS) {
        first.fraction = Math.min(first.fraction, hit.fraction);
        first.blockX ||= hit.blockX;
        first.blockY ||= hit.blockY;
      }
    }

    if (!first) {
      body.x += dx;
      body.y += dy;
      remaining = 0;
      break;
    }

    body.x += dx * first.fraction;
    body.y += dy * first.fraction;
    remaining *= 1 - first.fraction;
    if (first.blockX) body.vx = 0;
    if (first.blockY) body.vy = 0;
    events++;

    // Thời gian còn lại vẫn trôi nhưng tư thế không đổi.
    if (body.vx === 0 && body.vy === 0) remaining = 0;
  }

  return {
    status: remaining === 0 ? "complete" : "budget-exhausted",
    remaining,
    events
  };
}

const wall = { minX: 1, maxX: 1.05, minY: -10, maxY: 10 };
const makeToy = (changes = {}) => ({
  x: 0, y: 0, hx: 0.1, hy: 0.1, vx: 120, vy: 0,
  ...changes
});
const close = (a, b) => Math.abs(a - b) < 1e-8;
function check(condition, label) {
  if (!condition) throw new Error(label);
}

const toy = makeToy();
const result = moveToy(toy, [wall], 1 / 60);
check(result.status === "complete", "Bước phải kết thúc");
check(close(toy.x, 0.9), "Quân dừng ở mặt vách");
check(toy.vx === 0, "Vận tốc ngang bị chặn");

const sliding = makeToy({ vy: 3 });
moveToy(sliding, [wall], 1 / 60);
check(close(sliding.x, 0.9) && close(sliding.y, 0.05), "Giữ phần trượt");

const away = makeToy({ x: 0.9, vx: -1 });
moveToy(away, [wall], 0.1);
check(close(away.x, 0.8), "Chạm biên rồi đi ra không bị giữ lại");

const into = makeToy({ x: 0.9, vx: 1 });
moveToy(into, [wall], 0.1);
check(close(into.x, 0.9) && into.vx === 0, "Đi vào từ biên bị chặn");

const still = makeToy({ x: 0.9, vx: 0, vy: 0 });
check(moveToy(still, [wall], 0.1).status === "complete", "Đứng yên trên biên");

const overlap = makeToy({ x: 1 });
check(moveToy(overlap, [wall], 0.1).status === "initial-overlap", "Báo trạng thái đầu sai");

const outside = makeToy({ y: 20 });
moveToy(outside, [wall], 1 / 60);
check(close(outside.x, 2), "Không chặn ngoài dải đứng");

const cornerWall = { minX: 1, maxX: 2, minY: 1, maxY: 2 };
const corner = makeToy({ vx: 2, vy: 2 });
moveToy(corner, [cornerWall], 1);
check(close(corner.x, 0.9) && close(corner.y, 0.9) &&
      corner.vx === 0 && corner.vy === 0, "Chạm góc chặn cả hai trục");

const farther = { ...wall, minX: 2, maxX: 2.05 };
const ordered = makeToy();
moveToy(ordered, [farther, wall], 1 / 60);
check(close(ordered.x, 0.9), "Không phụ thuộc thứ tự vách xa trước");

const limited = makeToy({ vy: 3 });
const limitedResult = moveToy(limited, [wall], 1 / 60, 1);
check(limitedResult.status === "budget-exhausted" && limitedResult.remaining > 0,
      "Không đi tiếp phần chưa được quét khi hết ngân sách");
console.log("12 kiểm tra đạt");
```

### 6.1. Đọc kết quả thay vì chỉ nhìn hình

Trong ca đầu, `x = 0,9`, `vx = 0`, `events = 1`, `status = complete`. Với ca trượt có `vy = 3`, quân chạm vách sau `0,0075 s` rồi vẫn đi lên trong phần thời gian còn lại, nên cuối bước `y = 3/60 = 0,05`.

Trong ca ngân sách bằng một, quân đã đi đến tiếp xúc đầu tiên nhưng chưa trượt hết phần còn lại. `budget-exhausted` không có nghĩa va chạm bị bỏ qua. Nó nghĩa hàm chủ động dừng tại một trạng thái đã kiểm tra và báo cho bên gọi biết bước chưa được xử lý đủ. Bản sản phẩm phải quyết định cách xử lý phần thời gian này; không lặng lẽ đưa quân đến vị trí dự kiến chưa kiểm tra.

### 6.2. Các giới hạn phải giữ nguyên khi dùng ví dụ

- Hộp tĩnh và quân không xoay là điều kiện của thuật toán, không phải một cài đặt có thể bỏ qua.
- Ca bắt đầu chồng lấn được báo lỗi trạng thái; chương trình không chọn hộ người thiết kế cách đẩy quân ra.
- Chính sách chạm góc chặn cả hai trục có thể làm cảm giác trượt góc khác với quân tròn.
- Cùng một dung sai tỷ lệ có thể tương ứng các khoảng cách khác nhau khi quãng dời khác nhau. Ví dụ minh họa, không bảo đảm độ chính xác tuyệt đối cho thế giới có tỷ lệ cực lớn hoặc cực nhỏ.
- Chương trình không giải gia tốc liên tục. Nếu cập nhật vận tốc bằng lực trước bước rồi giữ nó cố định, phép quét chỉ chính xác với chuyển động tuyến tính đã xấp xỉ đó.
- Không gắn bộ giải tự viết này đồng thời với một engine cũng đang điều khiển cùng body; phải chọn một nơi sở hữu vị trí và vận tốc.

### 6.3. Vì sao thiết kế như vậy?

1. **Nới vách rồi quét tâm:** giữ được bề rộng quân hộp nhưng chỉ cần giải giao khoảng trên hai trục. Điều này chính xác với AABB tịnh tiến, không phải lý do để thay mọi hình bằng hộp khi cần tiếp xúc chính xác.
2. **Chọn tỷ lệ nhỏ nhất và gộp tiếp xúc đồng thời:** kết quả không phụ thuộc việc vách xa hay gần đứng trước trong mảng; hai mặt cản ở cùng thời điểm được xử lý theo một chính sách góc rõ ràng.
3. **Tách vận tốc bị chặn khỏi thời gian còn lại:** quân vẫn trượt đủ theo trục tự do. Trạng thái `budget-exhausted` tránh biến giới hạn chi phí thành một lần di chuyển chưa kiểm tra.
4. **Trả lỗi trạng thái đầu riêng:** `initial-overlap` không có TOI đi vào hợp lệ trong bước hiện tại. Bên gọi phải sửa lỗi xuất hiện vật hoặc chọn quy tắc khôi phục, không giả vờ đó là tiếp xúc mới ở cuối bước.

Ngoài chạm góc đồng thời, phép quét dùng miền tiếp xúc đóng: ca chỉ lướt đúng biên hộp nới rộng có thể bị chặn theo quy tắc bảo thủ của ví dụ. Nếu muốn quân lướt qua góc theo cách khác, phải định nghĩa lại tiếp xúc tiếp tuyến và bổ sung ca thử; không tùy tiện thêm một số đệm vào tọa độ.

## 7. Khi vách ảo cũng chuyển động

Giả sử trong cùng một bước có hai cặp trạng thái đầu–cuối đã biết:

\[
a_0\rightarrow a_1,\qquad b_0\rightarrow b_1.
\]

Nếu cả hai hình chỉ tịnh tiến tuyến tính, có thể xét quãng dời tương đối:

\[
d_{rel}=(a_1-a_0)-(b_1-b_0).
\]

Về phát hiện hình học, giữ hình B ở trạng thái đầu và quét A bằng `d_rel`. Nếu tìm được `α`, tư thế thật của từng hình tại tiếp xúc vẫn phải tính riêng:

\[
a_{hit}=a_0+\alpha(a_1-a_0),\qquad
b_{hit}=b_0+\alpha(b_1-b_0).
\]

Ví dụ quân trượt đi `+2` đơn vị, vách kinematic đi `+0,5` đơn vị trong cùng một bước: quãng dời tương đối là `+1,5`, không phải `+2`. Nếu vách đi `−0,5` thì độ tiến gần là `+2,5`.

Tuy nhiên, **phản hồi không còn là đặt vận tốc thế giới của quân về 0**. Muốn quân không đi vào vách đang chuyển động, phải xét vận tốc tương đối ở mặt tiếp xúc, rồi chuyển kết quả về hệ tọa độ thế giới hoặc để bộ giải vật lý xử lý. Đoạn mã ở phần 6 chỉ nhận vách tĩnh, không được truyền ảnh chụp cuối bước của vách động vào rồi gọi đó là CCD tương đối.

Một thao tác dịch chuyển tức thời cũng không mặc nhiên là đường đi tuyến tính từ trước đến sau. Nếu trò chơi có lệnh đưa quân đến ô mới, cần định nghĩa nó là “chuyển ô tức thời” hay “di chuyển có kiểm tra dọc đường”. Không suy ra đường chuyển động chỉ vì có hai tọa độ.

## 8. Tích hợp với vòng lặp trò chơi

### 8.1. Chọn đúng nơi cập nhật

Một thứ tự rõ ràng cho nguyên mẫu:

1. Nhận đầu vào và quyết định vận tốc hoặc lệnh di chuyển.
2. Chạy các bước vật lý cố định.
3. Trong từng bước, phát hiện và xử lý tiếp xúc theo ngân sách.
4. Lưu trạng thái vật lý đã hoàn tất và các sự kiện cần cho luật chơi.
5. Vẽ bằng trạng thái đó hoặc nội suy giữa hai trạng thái hợp lệ.

Không ghi trực tiếp transform từ hoạt ảnh sau khi bộ giải vừa giữ quân ở ngoài vách. Nếu transform hình ảnh khác collider, hãy vẽ cả collider khi gỡ lỗi để phân biệt lỗi hiển thị với lỗi mô phỏng.

### 8.2. Sự kiện không đồng nghĩa với từng lần lặp CCD

Một quân trượt dọc vách có thể tạo nhiều kết quả quét hoặc nhiều tiếp xúc trong cùng một bước. Nếu mỗi lần đều phát âm thanh và cộng điểm thì luật chơi có thể bị lặp.

Tách hai tầng:

- Tầng vật lý lưu cặp hình, thời điểm trong bước và trạng thái tiếp xúc.
- Tầng trò chơi quyết định sự kiện nào là “bắt đầu chạm”, “đang chạm”, “rời chạm” hoặc “đi qua vùng cảm biến”.

Nếu cần một âm thanh cho lần bắt đầu chạm, khử trùng theo cặp collider và lần chuyển trạng thái phù hợp, không chỉ đếm số callback. Đồng thời, không giả định vùng cảm biến có cùng bảo đảm quét như vật cản rắn; phải kiểm tra tài liệu thư viện và thử đúng loại cặp mà trò chơi sử dụng.

### 8.3. Chơi nhiều người: phân biệt lỗi CCD với lỗi trạng thái

Trong nguyên mẫu nhiều người, hai máy có thể dùng đầu vào, bước mô phỏng hoặc ảnh chụp trạng thái khác nhau. CCD cục bộ không tự giải sự khác nhau đó.

- Ghi số thứ tự bước cùng trạng thái đầu và lệnh di chuyển để có thể phát lại ca lỗi.
- Để phía có thẩm quyền quyết định trạng thái luật chơi, không dùng đường nội suy hình ảnh làm dữ liệu va chạm chính.
- Sau khi hiệu chỉnh trạng thái từ mạng, kiểm tra xem quân có bắt đầu chồng lấn hay không. Một lỗi khởi tạo chồng lấn không phải ca quét bị bỏ sót.
- Không tuyên bố mô phỏng quyết định hoàn toàn chỉ vì đã dùng bước cố định và CCD; thứ tự xử lý, số học và thư viện còn ảnh hưởng kết quả.

## 9. Bật CCD có chọn lọc và đo đúng chi phí

CCD thường tốn thêm công việc. [Hướng dẫn CCD của Rapier](https://rapier.rs/docs/user_guides/javascript/rigid_body_ccd/) mô tả cách giới hạn đường chuyển động tại tiếp xúc đầu tiên và cho biết tăng số bước CCD cho phép xử lý thêm các tiếp xúc kế tiếp, đổi lại phải thực hiện thêm phép quét. Phạm vi cặp body được hỗ trợ vẫn phải tra theo phiên bản; không suy từ tên CCD rằng mọi chuyển động quay hoặc mọi cặp vật đều có cùng bảo đảm.

Không nên suy rằng một cờ mang tên “continuous” bảo đảm mọi cặp đều được xử lý như nhau. Tài liệu [Body của Box2D](https://box2d.org/documentation/group__body.html) phân biệt chế độ tốc độ cao và các loại body được quét cùng nó. Khi tích hợp, đọc đúng phiên bản đang dùng và lập ma trận kiểm tra body động, tĩnh, kinematic, cảm biến và các chế độ tốc độ cao.

### 9.1. Giảm ứng viên trước khi giải TOI

Với AABB chỉ tịnh tiến, hộp bao chung của AABB đầu và cuối tạo một vùng bao quét dùng cho broad phase. Dùng vùng này để lấy danh sách ứng viên; sau đó mới dùng narrow phase chính xác hơn. **Giao nhau giữa hai vùng bao quét không chứng minh hai hình có tiếp xúc ở cùng thời điểm.**

Với hình quay, hộp bao chung của hai hộp đầu–cuối có thể không chứa toàn bộ tư thế trung gian. Ví dụ một thanh quay có thể vươn ra xa hơn ở giữa bước. Không tái dùng cách bao quét tuyến tính mà bỏ qua quay.

### 9.2. Các số đo nên ghi

| Số đo | Nó giúp trả lời câu hỏi nào? |
|---|---|
| Thời gian bước vật lý, trung vị và các phân vị cao | CCD có tạo các bước chậm bất thường không? |
| Số body thực sự cần chế độ liên tục | Có đang bật cho cả vật đứng yên không? |
| Số ứng viên và số phép quét hẹp | Chi phí nằm ở lọc cặp hay giải TOI? |
| Số tiếp xúc xử lý trên một body mỗi bước | Có ca lặp do chạm tại tỷ lệ 0 không? |
| Số lần hết ngân sách | Hệ thống có thường dừng trước khi xử lý hết bước không? |
| Số trạng thái đầu chồng lấn | Có lỗi xuất hiện vật hoặc hiệu chỉnh vị trí không? |

Chỉ tăng ngân sách sau khi biết nó hết vì nhiều tiếp xúc thật hay vì vòng lặp không tiến triển. Một cách xử lý bảo thủ khi hết ngân sách là giữ vị trí đã xác minh và báo giảm chất lượng mô phỏng. Không nên tự bỏ kiểm tra phần còn lại chỉ để đạt thời gian khung hình.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân nên kiểm tra trước | Hướng xử lý |
|---|---|---|
| Vẽ mượt nhưng quân đi qua vách | Chỉ kiểm tra vị trí cuối bước | Quét toàn bộ khoảng hoặc dùng CCD thích hợp |
| Quân vẫn chạm muộn dù có ray cast | Ray chỉ đại diện cho tâm | Dùng quét hình hoặc biến đổi hình học đúng |
| Sau khi chạm, quân trượt chậm bất thường | Bỏ mất thời gian còn lại | Tiếp tục giải với `(1 − α)h` |
| Chạm một lần nhưng phát nhiều âm thanh | Trộn số lần giải tiếp xúc với sự kiện luật chơi | Theo dõi chuyển trạng thái của cặp collider |
| Kẹt ngay khi rời vách | Xem chạm biên đi ra như tiếp xúc đi vào | Kiểm tra hướng chuyển động và chính sách điểm đầu |
| Một thanh quay đi qua vách | CCD chỉ xét tịnh tiến hoặc tâm | Dùng chế độ hỗ trợ quay hoặc đổi thiết kế hình học |
| Chỉ lỗi sau khi nhận trạng thái mạng | Trạng thái mới đã chồng lấn | Tách kiểm tra hiệu chỉnh khỏi kiểm tra quét |
| Tăng số vòng lặp không có tác dụng | Lặp tại TOI bằng 0, không đổi vận tốc/trạng thái | Ghi log tiến triển, xử lý ca tiếp xúc ban đầu rõ ràng |

Phân biệt **nhiều vòng lặp bộ giải tiếp xúc**, **nhiều bước con thời gian** và **CCD**. Tăng số vòng lặp trên một tập tiếp xúc đã có không tự tạo ra tiếp xúc bị bỏ sót từ trước.

## Bài thực hành

### Bài 1: tính tỷ lệ tiếp xúc

Một quân vuông có nửa chiều rộng `0,2`, tâm `x0 = 0`, trượt ngang đến vị trí dự kiến `x1 = 3`. Vách tĩnh có mặt trái `x = 1,4`, đủ dài theo phương đứng. Bước dài `1/60 s`, vận tốc không đổi.

1. Tâm quân ở đâu khi bắt đầu chạm vách?
2. Tỷ lệ tiếp xúc là bao nhiêu?
3. Nếu quân dừng ngang, thời gian còn lại của bước là bao nhiêu?

### Bài 2: hai ảnh chụp kinematic

Quân A đi từ `x = 0` đến `x = 2`, có nửa chiều rộng `0,1`. Mặt trái của vách B đi từ `x = 1` đến `x = 1,5`. Hai chuyển động tuyến tính trong cùng một bước, các khoảng đứng luôn đủ gần để tiếp xúc.

Tính quãng dời tương đối và tỷ lệ tiếp xúc. Sau đó tính vị trí tâm A và mặt trái B tại tỷ lệ đó. Chỉ giải phát hiện hình học, không giả định luật phản hồi.

### Bài 3: kiểm tra ngân sách

Dùng quân `(x; y) = (0; 0)`, `(hx; hy) = (0,1; 0,1)`, vận tốc `(120; 3)`, vách chuẩn của phần 6, `dt = 1/60 s`, `maxEvents = 1`. Tính vị trí, vận tốc, số sự kiện, thời gian còn lại và trạng thái khi hàm trả về. Giải thích vì sao bước chưa hoàn tất dù vận tốc ngang đã về 0; chọn một cách xử lý an toàn và nêu đánh đổi về cảm giác điều khiển.

### Bài 4: mở rộng ma trận thử

Dùng `makeToy` và ngân sách mặc định của phần 6. Mọi giá trị không được thay trong bảng giữ nguyên; trừ ca góc, dùng vách `wall` chuẩn. Với mỗi ca, ghi kỳ vọng vị trí, vận tốc, số sự kiện, thời gian còn lại và trạng thái trước khi chạy, sau đó viết assertion để đối chiếu.

| Ca | Dữ kiện thay đổi |
|---|---|
| Đi từ phải sang trái | `x = 2`, `vx = -120`, `dt = 1/60` |
| Song song ngoài vách | `y = 20`, `vx = 0`, `vy = 3`, `dt = 1/60` |
| Chạm đúng cuối bước | `vx = 54`, `dt = 1/60` |
| Hai vách đồng thời | `vx = vy = 2`, `dt = 1`; vách đứng `[1; 1,05] × [−10; 10]` và vách ngang `[−10; 10] × [1; 1,05]` |
| Bước bằng không | `dt = 0` |

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1:** tâm chạm tại `1,4 − 0,2 = 1,2`. Tỷ lệ `α = 1,2/3 = 0,4`. Thời gian còn lại `0,6/60 = 0,01 s`. Đây là thời gian của bước chưa trôi sau thời điểm chạm, không phải thời gian cần để đi xuyên qua vách.

**Bài 2:** quãng dời tương đối `2 − 0,5 = 1,5`. Khoảng ban đầu từ mép phải quân đến vách là `1 − 0,1 = 0,9`. Do đó `α = 0,9/1,5 = 0,6`. Tại đó tâm A ở `1,2`, mặt trái B ở `1,3`; mép phải A là `1,2 + 0,1 = 1,3`, đúng bằng mặt trái B.

**Bài 3:** kết quả là tâm `(0,9; 0,0225)`, vận tốc `(0; 3)`, `events = 1`, `remaining ≈ 0,0091667 s`, `status = budget-exhausted`. Lần giải tiếp xúc đầu tiên chỉ tiêu thụ `0,45` bước. Thành phần dọc vách vẫn còn nên quân chưa đi hết đường trượt. Có thể giữ vị trí đã kiểm tra và ghi nhận cảnh báo ngân sách; cách này tránh đi tiếp không kiểm tra nhưng làm quãng di chuyển ngắn hơn bước mong muốn. Nếu dùng lại thời gian còn lại ở lần cập nhật sau, phải thiết kế rõ việc tích lũy và giới hạn, không âm thầm làm đồng hồ vật lý lệch đi.

**Bài 4:** bảng dưới là đầu ra mong đợi; so sánh số thực bằng dung sai, không dùng đẳng thức tuyệt đối cho mọi tọa độ.

| Ca | Tâm cuối | Vận tốc cuối | Sự kiện | Thời gian còn | Trạng thái |
|---|---|---|---:|---:|---|
| Phải sang trái | `(1,15; 0)` | `(0; 0)` | 1 | 0 | `complete` |
| Song song ngoài vách | `(0; 20,05)` | `(0; 3)` | 0 | 0 | `complete` |
| Chạm cuối bước | `(0,9; 0)` | `(0; 0)` | 1 | 0 | `complete` |
| Hai vách đồng thời | `(0,9; 0,9)` | `(0; 0)` | 1 | 0 | `complete` |
| Bước bằng không | `(0; 0)` | `(120; 0)` | 0 | 0 | `complete` |

Ca phải sang trái dừng ở `wall.maxX + hx`; ca song song không đi vào dải X; ca chạm cuối bước có `fraction = 1`. Hai vách góc có cùng TOI nên được gộp thành một sự kiện giải, chặn cả hai trục. Với `dt = 0`, vòng lặp không chạy: không dịch chuyển, không tạo sự kiện và cũng không kiểm tra chồng lấn; kiểm tra lúc xuất hiện vật phải là bước riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai trạng thái đầu–cuối không chồng lấn vẫn có thể tạo đường đi sai?
2. Ray cast qua tâm và shape cast khác nhau ở dữ kiện hình học nào?
3. Tại sao `fraction` không có đơn vị, còn `t_hit` phải gắn với bước đang xét?
4. Vì sao hộp bao chung đầu–cuối phù hợp cho lọc ứng viên AABB tịnh tiến nhưng chưa đủ để kết luận tiếp xúc?
5. Nếu tâm thanh đồ chơi đứng yên nhưng thanh quay nhanh, kiểm tra quãng dời tâm có bỏ sót rủi ro không?
6. Tại sao không phát âm thanh ở mọi lần xử lý TOI, và cần lưu trạng thái nào thay thế?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. **Hai ảnh chụp không bao phủ khoảng giữa:** quân có thể đi vào rồi ra khỏi vách trong cùng bước. Cần kiểm tra cả khoảng hoặc chọn cơ chế CCD phù hợp, không chỉ sửa chồng lấn cuối bước.
2. **Bề rộng và hình dạng quân:** ray chỉ quét một điểm; shape cast tính đến hình được quét. Ray qua tâm có thể chạm muộn hoặc bỏ qua tiếp xúc ở mép quân.
3. **Tỷ lệ khác thời lượng:** `fraction = α` biểu diễn phần của đoạn hiện tại, còn `t_hit = αh`. Khi quét lại phần thời gian còn lại, phải nhân với thời lượng mới, không lấy lại toàn bộ bước ban đầu.
4. **Broad phase chỉ tạo tập ứng viên:** hai vùng quét có thể chồng nhau ở những thời điểm khác nhau. Phải chạy phép kiểm tra hẹp có xét cùng tham số thời gian để xác nhận tiếp xúc; với quay, vùng bao đầu–cuối còn có thể thiếu tư thế trung gian.
5. **Có:** đầu thanh vẫn đi một quãng đáng kể do quay dù tâm không đổi. Phép quét AABB tịnh tiến của bài không giải trường hợp đó; cần chế độ hỗ trợ quay hoặc giới hạn thiết kế đã kiểm chứng.
6. **Một lần chạm có thể được giải nhiều lần:** phát ở mỗi TOI sẽ lặp âm thanh. Lưu cặp collider và chuyển trạng thái bắt đầu/đang/rời tiếp xúc; tầng trò chơi phát âm thanh theo lần bắt đầu phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận quân và vách trong ví dụ là AABB, vách tĩnh và không có chuyển động quay.
- [ ] Dùng một hệ đơn vị nhất quán cho vị trí, vận tốc và bước thời gian.
- [ ] Kiểm tra dữ kiện đầu hợp lệ, bao gồm kích thước dương và vị trí xuất hiện không chồng lấn.
- [ ] Quét bằng bề rộng quân, không thay bằng ray qua tâm nếu chưa có biến đổi hình học đúng.
- [ ] Chọn TOI nhỏ nhất từ toàn bộ ứng viên và thử đảo thứ tự danh sách vách.
- [ ] Kiểm tra chạm biên đi vào, đi ra, lướt biên và chạm góc theo chính sách đã công bố.
- [ ] Tiêu thụ đúng phần thời gian còn lại khi trượt; không chạy lại toàn bộ bước.
- [ ] Khi hết ngân sách, giữ trạng thái đã xác minh và báo rõ thời gian chưa xử lý.
- [ ] Khử sự kiện trò chơi lặp bằng trạng thái cặp collider, không bằng số vòng CCD.
- [ ] Với engine, ghi phiên bản, cặp body, hình dạng và chế độ CCD đã thử; đo chi phí cùng số lần hết ngân sách.


## Kết luận

Một trạng thái đầu đúng và một trạng thái cuối đúng chưa đủ để bảo đảm chuyển động giữa chúng đúng. Với vật thể đồ chơi đi xa trong một bước, cần xét cả khoảng chuyển động, tìm tiếp xúc đầu tiên, áp dụng luật phản hồi rồi xử lý có kiểm soát phần thời gian còn lại.

Hãy bắt đầu bằng mô hình hình học có giới hạn rõ, dùng CCD của engine đúng cặp body và đúng loại chuyển động, rồi đo các ca khó thay vì bật mọi tùy chọn. Sự nhất quán của luật chơi đến từ cả phát hiện, phản hồi, quản lý thời gian và cách tạo sự kiện, không chỉ từ một công tắc mang tên CCD.

## Tài liệu tham khảo

- [Rapier – Continuous Collision Detection](https://rapier.rs/docs/user_guides/javascript/rigid_body_ccd/): tra cơ chế giới hạn chuyển động tại tiếp xúc, cặp body được quét và ngân sách bước CCD; đối chiếu phiên bản trước khi tích hợp.
- [Box2D – Body API](https://box2d.org/documentation/group__body.html): tra loại body, chế độ xử lý tốc độ cao, giới hạn của các cặp liên tục và ý nghĩa của thay đổi transform.
- [Godot Engine – RigidBody2D](https://docs.godotengine.org/en/stable/classes/class_rigidbody2d.html): tra `CCDMode`, `continuous_cd` và phân biệt lựa chọn ray cast với shape cast trong vật lý 2D.
