# Thay thế đồng hồ và nguồn ngẫu nhiên bằng phụ thuộc có thể kiểm soát

## Mục tiêu học tập

Trong lập trình hàm (**Functional Programming**), một hàm thuần nhận cùng đầu vào sẽ trả cùng kết quả và không gây tác dụng phụ quan sát được. Tuy nhiên, mã nghiệp vụ thường cần biết **thời điểm hiện tại** hoặc **một giá trị ngẫu nhiên** để quyết định: ưu đãi đã hết hạn chưa, phiên đăng nhập còn hiệu lực không, có nên chọn một nhánh thử nghiệm hay không.

Nếu hàm nghiệp vụ tự gọi `Date.now()` hoặc `Math.random()`, kết quả phụ thuộc vào những yếu tố **không xuất hiện trong chữ ký**. Việc thay thế đồng hồ và nguồn ngẫu nhiên bằng các **phụ thuộc có thể kiểm soát** (*controllable dependencies*) giúp ta giữ logic nghiệp vụ dễ suy luận, kiểm thử lặp lại được và tách phần tương tác với môi trường ra khỏi phần tính toán.

Sau bài này, người học có thể:

- Nhận diện việc đọc đồng hồ và nguồn ngẫu nhiên là **đầu vào không tường minh**, ảnh hưởng đến tính xác định của hàm.
- Chuyển từ hàm gọi trực tiếp `Date.now()`/`Math.random()` sang phép tính thuần nhận thời gian và giá trị rút thăm dưới dạng tham số.
- Thiết kế hai cổng phụ thuộc `Clock` và `RandomSource`, rồi truyền các bộ điều hợp cho môi trường thật hoặc kiểm thử.
- Viết bài kiểm thử quyết định được kết quả ở các thời điểm biên, kiểm tra số lần đọc đồng hồ và số lần lấy số ngẫu nhiên.
- Phân biệt đồng hồ thời gian thực (*wall clock*) với đồng hồ đo khoảng thời gian (*monotonic clock*) và biết khi nào nên dùng mỗi loại.
- Nhận biết giới hạn của bộ sinh số giả ngẫu nhiên, tính tái lập, bảo mật và việc phân nhóm A/B ổn định.
- Giải thích vị trí của các kỹ thuật này trong kiến trúc **functional core – imperative shell**, dữ liệu bất biến và quản lý tác dụng phụ.

## 1. Đồng hồ và ngẫu nhiên làm kết quả phụ thuộc điều gì?

Xét hai hàm:

```ts
function isExpired(expiresAtMs: number): boolean {
  return Date.now() >= expiresAtMs;
}

function shouldShowFeature(probability: number): boolean {
  return Math.random() < probability;
}
```

Dù truyền cùng `expiresAtMs`, `isExpired` có thể trả `false` rồi `true` khi thời gian trôi qua. Dù truyền cùng `probability`, `shouldShowFeature` có thể trả hai kết quả khác nhau ở hai lần gọi.

Đây không nhất thiết là hành vi **sai**. Nó là hành vi cần thiết trong nhiều hệ thống. Vấn đề là phụ thuộc vào môi trường bị **ẩn**:

| Hàm | Đầu vào thể hiện trong chữ ký | Đầu vào thực sự ảnh hưởng kết quả | Hệ quả |
| --- | --- | --- | --- |
| `isExpired(expiresAtMs)` | Mốc hết hạn | Mốc hết hạn **và thời điểm hiện tại** | Kiểm thử có thể thay đổi kết quả theo thời gian |
| `shouldShowFeature(p)` | Xác suất `p` | `p` **và giá trị rút thăm** | Không thể đoán chắc kết quả của một lần gọi |
| `priceWithTax(amount, rate)` | Số tiền, thuế suất | Chỉ các tham số, nếu hàm thuần | Cùng đầu vào cho cùng kết quả |

Khi chuyển đầu vào môi trường thành tham số, ta có thể viết:

```ts
function isExpiredAt(
  expiresAtMs: number,
  nowMs: number,
): boolean {
  return nowMs >= expiresAtMs;
}

function shouldShowFeatureForDraw(
  probability: number,
  draw: number,
): boolean {
  return draw < probability;
}
```

Hai hàm mới **không tự đọc** đồng hồ hay nguồn ngẫu nhiên. Với các giá trị đầu vào hợp lệ, kết quả được xác định hoàn toàn từ tham số.

**Không phải loại bỏ đồng hồ hoặc ngẫu nhiên khỏi chương trình.** Ta chỉ chuyển việc lấy giá trị từ môi trường sang **ranh giới bên ngoài**, rồi đưa các giá trị ấy vào phần lõi để tính toán.

### 1.1. Đây là tác dụng phụ theo nghĩa nào?

Một hàm gọi `Date.now()` hoặc `Math.random()` không nhất thiết sửa object hay ghi tệp, nhưng nó **quan sát trạng thái môi trường có thể thay đổi**. Vì thế, khi không biểu diễn sự phụ thuộc ấy thành đối số, hàm không có tính xác định theo những tham số đã công bố và không thể tự do thay lời gọi bằng một kết quả cố định.

Trong FP, điều quan trọng là **khả năng suy luận từ đầu vào đã cho** (*referential transparency*) và sự rõ ràng về hiệu ứng. Một thao tác đọc nguồn ngoài có thể được tổ chức thành hiệu ứng ở ranh giới, còn quyết định nghiệp vụ từ giá trị đã đọc trở thành pure function.

## 2. Mùi mã thường gặp: gọi trực tiếp bên trong nghiệp vụ

Giả sử hệ thống có một tính năng thử nghiệm chỉ mở trong một khoảng thời gian và phân phối cho một tỷ lệ người tham gia.

```ts
type Offer = Readonly<{
  startsAtMs: number;
  endsAtMs: number;
  rolloutRate: number;
}>;

function decideOfferUncontrolled(offer: Offer): string {
  if (
    Date.now() < offer.startsAtMs ||
    Date.now() >= offer.endsAtMs
  ) {
    return "not-running";
  }

  return Math.random() < offer.rolloutRate
    ? "treatment"
    : "control";
}
```

Đoạn mã trộn **quy tắc nghiệp vụ** với **cách đọc môi trường**, và chứa một vấn đề tinh vi: `Date.now()` được gọi hai lần. Nếu chương trình chạy đúng lúc chuyển qua ranh giới thời gian, hai phép so sánh có thể dùng **hai thời điểm khác nhau**, khiến quyết định khó giải thích hơn.

Các khó khăn khác:

- Bài kiểm thử cho hạn sử dụng có thể thất bại khi chạy gần thời điểm hết hạn.
- Không thể chọn chắc chắn một nhánh thử nghiệm mà không can thiệp vào API toàn cục.
- Phải thay `Date.now` hoặc `Math.random` toàn cục để làm giả lập, dễ làm ảnh hưởng các phép tính và bài kiểm thử khác.
- Không có nơi rõ ràng để kiểm soát số lần rút thăm hoặc giám sát cách chọn ngẫu nhiên.
- Khi phân tích một quyết định đã xảy ra, hệ thống khó biết chính xác **thời điểm** và **giá trị rút thăm** nào tạo ra quyết định đó.

Mục tiêu cải tiến: **đọc thời gian một lần**, chỉ gọi nguồn ngẫu nhiên khi thực sự cần, và để nghiệp vụ dùng các giá trị đầu vào tường minh.

## 3. Bước đầu tiên: tách logic thành hàm thuần

Ta giữ cấu trúc `Offer` như mục trước, với quy ước:

- Khoảng hiệu lực là **nửa mở** `[startsAtMs, endsAtMs)`: gồm thời điểm bắt đầu, không gồm thời điểm kết thúc.
- `rolloutRate` nằm trong `[0, 1]`: `0` không chọn ai, `1` chọn mọi người khi có giá trị rút thăm hợp lệ.
- `draw` được giả định thuộc `[0, 1)` và là một số hữu hạn.

```ts
function isOfferActiveAt(
  offer: Offer,
  nowMs: number,
): boolean {
  return nowMs >= offer.startsAtMs &&
    nowMs < offer.endsAtMs;
}

type Group = "treatment" | "control";

function groupForDraw(
  rolloutRate: number,
  draw: number,
): Group {
  return draw < rolloutRate ? "treatment" : "control";
}
```

Đây là hai **pure function**: chúng không gọi đồng hồ, không rút số mới, không cập nhật biến ngoài và không thực hiện I/O.

```ts
const offer: Offer = {
  startsAtMs: Date.parse("2026-12-07T00:00:00.000Z"),
  endsAtMs: Date.parse("2026-12-08T00:00:00.000Z"),
  rolloutRate: 0.25,
};

isOfferActiveAt(offer, offer.startsAtMs); // true
isOfferActiveAt(offer, offer.endsAtMs);   // false

groupForDraw(0.25, 0.10); // "treatment"
groupForDraw(0.25, 0.25); // "control"
groupForDraw(0, 0);       // "control"
groupForDraw(1, 0.999);   // "treatment"
```

Các mốc được viết bằng chuỗi ISO 8601 có ký hiệu `Z` để chỉ UTC. `Date.parse(...)` trong phần khai báo dữ liệu chỉ chuyển **mốc thời gian cố định** thành số; nó không truy cập thời điểm hiện tại. Khi vận hành thật, dữ liệu thời gian nên được kiểm tra hợp lệ tại ranh giới nhập liệu.

### 3.1. Kiểm tra những mốc biên một cách xác định

| `nowMs` | Kết quả `isOfferActiveAt` | Giải thích |
| --- | --- | --- |
| `startsAtMs - 1` | `false` | Chưa bắt đầu |
| `startsAtMs` | `true` | Bắt đầu có hiệu lực |
| `endsAtMs - 1` | `true` | Vẫn còn hiệu lực |
| `endsAtMs` | `false` | Đã hết hiệu lực |
| `endsAtMs + 1` | `false` | Đã vượt mốc kết thúc |

Không cần chạy bài kiểm thử vào đúng một giờ cụ thể ngoài đời. Vì thời gian đã là tham số, ta có thể dựng tất cả trường hợp biên một cách nhanh chóng và lặp lại.

### 3.2. Khi nào pure function vẫn có thể sai?

Hàm thuần không có nghĩa là **đúng nghiệp vụ**. Ví dụ, nếu `endsAtMs <= startsAtMs` hoặc `rolloutRate > 1`, hàm `isOfferActiveAt` và `groupForDraw` vẫn có thể trả kết quả, nhưng dữ liệu đầu vào đã vi phạm hợp đồng.

Có thể bảo vệ dữ liệu ở ranh giới:

```ts
function validateOffer(offer: Offer): void {
  if (
    !Number.isFinite(offer.startsAtMs) ||
    !Number.isFinite(offer.endsAtMs) ||
    offer.endsAtMs <= offer.startsAtMs ||
    !Number.isFinite(offer.rolloutRate) ||
    offer.rolloutRate < 0 ||
    offer.rolloutRate > 1
  ) {
    throw new RangeError("Thông số ưu đãi không hợp lệ");
  }
}

function validateDraw(draw: number): void {
  if (
    !Number.isFinite(draw) ||
    draw < 0 ||
    draw >= 1
  ) {
    throw new RangeError("draw phải thuộc [0, 1)");
  }
}
```

Trong hệ thống cần biểu diễn lỗi xác thực bằng dữ liệu, hai hàm này có thể trả `Result<ValidOffer, ValidationError>` hoặc `Result<UnitDraw, ValidationError>` thay vì ném ngoại lệ. Chọn `throw` hay `Result` là quyết định về **hợp đồng xử lý lỗi**; việc tách phụ thuộc thời gian/ngẫu nhiên không buộc dùng một cơ chế duy nhất.

## 4. Bước thứ hai: định nghĩa các phụ thuộc có thể thay thế

Thay vì để code tự gọi API môi trường ở nhiều nơi, ta định nghĩa hai **cổng** (*ports*) nhỏ:

```ts
type Clock = Readonly<{
  nowMs: () => number;
}>;

type RandomSource = Readonly<{
  nextUnit: () => number;
}>;
```

Đây là **hợp đồng hành vi**:

- `Clock.nowMs()` trả số mili giây theo mốc Unix epoch cho thời gian thực tại lúc gọi.
- `RandomSource.nextUnit()` trả một số hữu hạn thuộc `[0, 1)`.
- Người sử dụng không cần biết đối tượng cụ thể lấy thời gian/ngẫu nhiên bằng cách nào.
- Việc có phương thức không tự bảo đảm instance tuân thủ miền giá trị: adapter và dữ liệu nhập vẫn cần được kiểm tra hoặc tin cậy có căn cứ.

### 4.1. Bộ điều hợp dành cho môi trường thật

```ts
const systemClock: Clock = {
  nowMs: () => Date.now(),
};

const systemRandom: RandomSource = {
  nextUnit: () => Math.random(),
};
```

Đây là nơi code **thực sự đọc** đồng hồ và nguồn giả ngẫu nhiên của runtime. Các hàm này **không thuần** khi xét đầu vào hiển thị của chúng, nhưng tác dụng phụ/đầu vào ngoại vi đã được **cô lập vào một khu vực rõ ràng**.

`Math.random()` phù hợp với một số tình huống lấy mẫu không cần bảo mật, nhưng **không phù hợp để tạo mã xác thực, token, nonce mật mã hoặc khóa bí mật**. Phần bảo mật sẽ được phân tích riêng.

### 4.2. Điều phối: đọc một lần, chỉ rút thăm khi cần

```ts
type OfferDecision =
  | Readonly<{
      kind: "not-running";
      checkedAtMs: number;
    }>
  | Readonly<{
      kind: "control" | "treatment";
      checkedAtMs: number;
    }>;

function evaluateOffer(
  offer: Offer,
  clock: Clock,
  random: RandomSource,
): OfferDecision {
  validateOffer(offer);

  // Chụp đúng một thời điểm cho toàn bộ quyết định.
  const checkedAtMs = clock.nowMs();

  if (!Number.isFinite(checkedAtMs)) {
    throw new RangeError("Clock trả thời điểm không hợp lệ");
  }

  if (!isOfferActiveAt(offer, checkedAtMs)) {
    return { kind: "not-running", checkedAtMs };
  }

  // Chỉ tiêu thụ ngẫu nhiên khi ưu đãi đang hiệu lực.
  const draw = random.nextUnit();
  validateDraw(draw);

  return {
    kind: groupForDraw(offer.rolloutRate, draw),
    checkedAtMs,
  };
}
```

`evaluateOffer` là **lớp điều phối**, không phải pure function, vì nó gọi các phụ thuộc có thể thay đổi kết quả theo môi trường. Phần logic cốt lõi `isOfferActiveAt` và `groupForDraw` vẫn thuần.

Cách tổ chức này thường gọi là **functional core – imperative shell**:

```mermaid
flowchart LR
    Env["Môi trường bên ngoài"] --> Clock["Clock.nowMs"]
    Env --> RNG["RandomSource.nextUnit"]
    Clock --> Shell["evaluateOffer: điều phối"]
    RNG --> Shell
    Shell --> Core["isOfferActiveAt / groupForDraw: hàm thuần"]
    Core --> Decision["OfferDecision"]
```

Trong ứng dụng thật, caller có thể đưa `systemClock` và `systemRandom` vào `evaluateOffer` khi khởi tạo service hoặc lúc xử lý request. Trong kiểm thử, ta thay chúng bằng adapter có thể kiểm soát mà không sửa code nghiệp vụ.

### 4.3. Vì sao không gọi `clock.nowMs()` tại mọi câu lệnh?

Một quyết định nên có **một mốc quan sát** (*snapshot*) nhất quán, trừ khi nghiệp vụ thực sự cần nhiều lần đọc thời gian. Nếu đọc hai lần, một chương trình đang chạy ở mốc chuyển ngày hoặc hết hạn có thể so sánh với hai giá trị khác nhau.

Cùng logic này áp dụng cho giá trị ngẫu nhiên: nếu quy tắc cần **một lần rút thăm**, hãy rút **một lần** rồi truyền kết quả; không âm thầm gọi nguồn ngẫu nhiên nhiều lần trong một biểu thức điều kiện.

## 5. Bước thứ ba: dùng đồng hồ giả trong kiểm thử

Một `Clock` giả đơn giản có thể trả cùng giá trị qua mọi lần gọi:

```ts
const fixedClock = (atMs: number): Clock => ({
  nowMs: () => atMs,
});

const today = Date.parse("2026-12-07T12:00:00.000Z");
const yesterday = Date.parse("2026-12-06T12:00:00.000Z");

const withinWindow = fixedClock(today);
const outsideWindow = fixedClock(yesterday);
```

Kiểm thử hành vi:

```ts
import assert from "node:assert/strict";

const alwaysLow: RandomSource = {
  nextUnit: () => 0.10,
};

const accepted = evaluateOffer(
  offer,
  withinWindow,
  alwaysLow,
);

assert.deepStrictEqual(accepted, {
  kind: "treatment",
  checkedAtMs: today,
});

const notStarted = evaluateOffer(
  offer,
  outsideWindow,
  alwaysLow,
);

assert.deepStrictEqual(notStarted, {
  kind: "not-running",
  checkedAtMs: yesterday,
});
```

Bài kiểm thử không phụ thuộc giờ chạy trên máy. Nó không cần chờ đến hôm sau và có thể chạy lại nhiều lần cho cùng kết quả.

### 5.1. Kiểm tra ranh giới hết hạn

```ts
const justBeforeEnd = fixedClock(offer.endsAtMs - 1);
const atEnd = fixedClock(offer.endsAtMs);

assert.equal(
  evaluateOffer(offer, justBeforeEnd, alwaysLow).kind,
  "treatment",
);

assert.equal(
  evaluateOffer(offer, atEnd, alwaysLow).kind,
  "not-running",
);
```

Hai trường hợp cho biết hợp đồng dùng khoảng thời gian nửa mở `[start, end)`, tránh lỗi lệch một đơn vị ở thời điểm hết hạn.

### 5.2. Kiểm tra rằng nguồn ngẫu nhiên không bị gọi sai lúc

Một ưu điểm của phụ thuộc được tiêm là ta kiểm tra được **hành vi tương tác với môi trường**, chứ không chỉ đầu ra.

```ts
const mustNotDraw: RandomSource = {
  nextUnit: () => {
    throw new Error("Không được rút số khi ưu đãi chưa chạy");
  },
};

const result = evaluateOffer(
  offer,
  fixedClock(offer.endsAtMs),
  mustNotDraw,
);

assert.equal(result.kind, "not-running");
// Không phát sinh lỗi: evaluateOffer đã bỏ qua random.
```

Để kiểm tra số lần gọi đồng hồ, có thể dùng fake ghi đếm:

```ts
let clockReads = 0;

const countedClock: Clock = {
  nowMs: () => {
    clockReads += 1;
    return today;
  },
};

evaluateOffer(offer, countedClock, alwaysLow);

assert.equal(clockReads, 1);
```

Fake có state thay đổi (`clockReads`) nhưng được **cố ý giới hạn trong bài kiểm thử** để xác nhận tương tác. Không nên nhầm “fake có thể kiểm soát” với “bản thân fake là pure function”.

## 6. Nguồn ngẫu nhiên giả lập: dãy giá trị và bộ sinh có seed

Một nguồn ngẫu nhiên trong kiểm thử thường cần mô phỏng hai trường hợp: **giá trị đã biết trước** và **chuỗi giá trị nhiều lần gọi**.

### 6.1. Fake trả giá trị cố định

```ts
const fixedRandom = (draw: number): RandomSource => ({
  nextUnit: () => draw,
});

evaluateOffer(offer, fixedClock(today), fixedRandom(0.01));
// treatment vì 0.01 < 0.25

evaluateOffer(offer, fixedClock(today), fixedRandom(0.90));
// control vì 0.90 >= 0.25
```

Ta có thể kiểm tra chính xác hai nhánh mà không phải chạy bài kiểm thử hàng trăm lần rồi hy vọng `Math.random()` tạo ra giá trị mong muốn.

### 6.2. Fake trả chuỗi giá trị theo thứ tự

```ts
function sequenceRandom(values: readonly number[]): RandomSource {
  let index = 0;

  return {
    nextUnit: () => {
      if (index >= values.length) {
        throw new Error("Đã tiêu thụ hết dãy ngẫu nhiên kiểm thử");
      }

      const value = values[index];
      index += 1;
      return value;
    },
  };
}

const scripted = sequenceRandom([0.05, 0.50, 0.24]);

evaluateOffer(offer, fixedClock(today), scripted).kind;
// "treatment"

evaluateOffer(offer, fixedClock(today), scripted).kind;
// "control"

evaluateOffer(offer, fixedClock(today), scripted).kind;
// "treatment"
```

Nếu chương trình vô tình rút nhiều lần hơn quy định, fake sẽ ném lỗi khi hết dãy. Đây là cách phát hiện **thay đổi số lần tiêu thụ ngẫu nhiên** làm sai lệch hành vi.

**Giới hạn:** nguồn dạng chuỗi có state nội bộ. Kết quả phụ thuộc vào **thứ tự các lần gọi**; nếu chia sẻ cùng instance giữa các bài kiểm thử chạy song song, chúng có thể can thiệp lẫn nhau. Hãy khởi tạo một fake riêng cho mỗi bài kiểm thử.

### 6.3. Bộ sinh giả ngẫu nhiên có seed

Khi cần nhiều giá trị ngẫu nhiên **nhưng vẫn tái lập được**, có thể dùng bộ sinh số giả ngẫu nhiên (*pseudo-random number generator*, PRNG) khởi tạo bằng seed.

Ví dụ thuật toán nhỏ để minh họa ý tưởng (không dùng cho bảo mật):

```ts
function seededRandom(seed: number): RandomSource {
  let state = seed >>> 0;

  return {
    nextUnit: () => {
      state =
        (Math.imul(state, 1664525) + 1013904223) >>> 0;

      // Chuyển số nguyên 32-bit sang khoảng [0, 1).
      return state / 4294967296;
    },
  };
}

const firstRun = seededRandom(1234);
const secondRun = seededRandom(1234);

const a = [firstRun.nextUnit(), firstRun.nextUnit()];
const b = [secondRun.nextUnit(), secondRun.nextUnit()];

// a và b có cùng hai số theo cùng thứ tự.
```

Tính tái lập phụ thuộc vào **cùng thuật toán, cùng seed và cùng thứ tự số lần gọi**. Nếu thêm một lời gọi `nextUnit()` ở giữa chương trình, các giá trị rút thăm về sau sẽ bị dịch chuyển. Bộ sinh trong ví dụ có tính xác định nhưng **không an toàn mật mã**; nó chỉ dùng để học, mô phỏng hoặc kiểm thử.

### 6.4. Ngẫu nhiên có kiểm soát không có nghĩa ngẫu nhiên luôn tốt

Một nguồn có thể trả các giá trị trong `[0, 1)` mà vẫn có phân phối kém hoặc bị lệch. Hợp đồng `nextUnit()` của ví dụ chỉ mô tả **miền giá trị**, chưa chứng minh các giá trị là độc lập hoặc phân phối đều.

Nếu một thuật toán cần lấy mẫu có bảo đảm thống kê cụ thể, phải quy định thêm chất lượng nguồn, phương pháp chuyển đổi phân phối và kiểm định thích hợp. Trong các bài kiểm thử quy tắc nghiệp vụ, fake cố định thường tốt hơn kiểm thử xác suất không ổn định.

## 7. Khi nào cần đồng hồ thời gian thực, khi nào cần đồng hồ đơn điệu?

Không phải mọi phép dùng thời gian đều cùng một mục đích.

### 7.1. Wall clock: biết hiện tại là ngày giờ nào

`Date.now()` trả số mili giây theo Unix epoch. Dùng nó cho:

- Kiểm tra token/ưu đãi đã quá hạn chưa.
- Ghi thời điểm sự kiện, mốc tạo bản ghi.
- So sánh với thời điểm hẹn đã được lưu dưới dạng timestamp.

Tuy nhiên, wall clock có thể bị điều chỉnh do đồng bộ hóa thời gian, sửa giờ hệ thống hoặc chính sách môi trường. Vì vậy, **chênh lệch giữa hai lần `Date.now()` không phải lựa chọn lý tưởng để đo khoảng thời gian đã trôi**.

### 7.2. Monotonic clock: đo thời lượng

Trong trình duyệt và nhiều môi trường JavaScript, `performance.now()` phù hợp hơn để đo khoảng thời gian trôi giữa hai mốc trong cùng ngữ cảnh chạy:

```ts
type MonotonicClock = Readonly<{
  elapsedMs: () => number;
}>;

const systemMonotonicClock: MonotonicClock = {
  elapsedMs: () => performance.now(),
};

function measureDuration<A>(
  clock: MonotonicClock,
  operation: () => A,
): Readonly<{ value: A; durationMs: number }> {
  const start = clock.elapsedMs();
  const value = operation();
  const end = clock.elapsedMs();

  return { value, durationMs: end - start };
}
```

`measureDuration` là hàm **điều phối** vì đọc đồng hồ; nó không phải pure function dù `operation` có thể thuần. Ví dụ chỉ đo thời lượng khi operation thành công; nếu operation ném lỗi mà vẫn cần ghi thời lượng, cần thiết kế thêm `try/finally` hoặc `Result`.

**Không hoán đổi tùy ý:** timestamp Unix epoch và số mili giây đo từ mốc riêng của `performance.now()` có **gốc tham chiếu khác nhau**. Không được so sánh một giá trị `performance.now()` trực tiếp với `expiresAtMs` lấy từ `Date.now()` để kết luận đã hết hạn.

### 7.3. Những vấn đề về múi giờ và đơn vị

- `Date.now()` trả **mili giây**, một số API trả **giây**. Nhầm đơn vị làm sai lệch thời điểm gấp 1.000 lần.
- Chuỗi thời gian không có múi giờ rõ ràng dễ bị diễn giải khác nhau; dùng định dạng UTC có ký hiệu `Z` cho những mốc tuyệt đối khi phù hợp.
- Việc định dạng ngày giờ theo múi giờ địa phương là một **bước trình bày**, không nên trộn với so sánh timestamp ở lõi.
- Nếu client và server có đồng hồ lệch nhau, quyết định quan trọng (hết hạn giao dịch, quyền truy cập) thường cần mốc thời gian theo **nguồn có thẩm quyền**; việc injection không tự sửa lỗi đồng bộ đồng hồ.

## 8. Ngẫu nhiên cho trải nghiệm khác ngẫu nhiên cho bảo mật

Giao diện `RandomSource.nextUnit()` thích hợp để minh họa phân nhóm thử nghiệm hoặc hiệu ứng ngẫu nhiên thông thường, nhưng **không nên dùng cho token bảo mật**.

Ví dụ nguy hiểm:

```ts
// KHÔNG dùng cách này để tạo token xác thực thật.
const insecureToken = (): string =>
  Math.random().toString(36).slice(2);
```

`Math.random()` không được thiết kế để chống dự đoán bởi kẻ tấn công. Tương tự, PRNG có seed cố định để kiểm thử càng không phù hợp để sinh bí mật.

Đối với dữ liệu bảo mật, tách **loại phụ thuộc** theo năng lực cần thiết:

```ts
type SecureRandomBytes = Readonly<{
  generateBytes: (size: number) => Uint8Array;
}>;

const browserSecureRandom: SecureRandomBytes = {
  generateBytes: (size) => {
    if (!Number.isInteger(size) || size < 0) {
      throw new RangeError("size phải là số nguyên không âm");
    }

    const bytes = new Uint8Array(size);
    crypto.getRandomValues(bytes);
    return bytes;
  },
};
```

`crypto.getRandomValues` cung cấp giá trị ngẫu nhiên theo cơ chế mật mã của nền tảng (trong môi trường hỗ trợ Web Crypto). Đây chỉ là ví dụ về **cổng tách biệt và nguồn phù hợp hơn**; thiết kế token thực tế còn phải xét độ dài, mã hóa, giới hạn API, khả năng đoán, thời hạn và cách lưu trữ/bảo vệ token. Tùy runtime, các API mật mã cụ thể sẽ khác nhau.

**Không dùng fake hoặc PRNG có seed của môi trường kiểm thử trong hệ thống phát hành bí mật**. Nếu cần test một bước có sử dụng nguồn mật mã, hãy tiêm adapter giả **chỉ trong kiểm thử** và đảm bảo cấu hình sản xuất chọn implementation an toàn.

## 9. Phân nhóm A/B: rút thăm mỗi lần không giống phân nhóm ổn định

Ví dụ `evaluateOffer` ở trên rút một giá trị mới **mỗi lần gọi**. Điều này hữu ích khi quyết định được phép thay đổi giữa các lần dùng. Nhưng nếu hệ thống A/B yêu cầu **mỗi người dùng luôn được giữ ở cùng một nhóm**, cách gọi `random.nextUnit()` cho mỗi request không đáp ứng yêu cầu.

Ví dụ:

```text
Request 1 của user A → draw = 0.11 → treatment
Request 2 của user A → draw = 0.82 → control
```

Hai lần truy cập có thể cho trải nghiệm không nhất quán. Khi nghiệp vụ cần phân nhóm ổn định, có thể:

- Phân nhóm một lần rồi **lưu kết quả** với khóa người dùng và phiên bản thử nghiệm.
- Hoặc dùng một **hàm băm ổn định được xác định rõ** trên khóa người tham gia, salt và phiên bản thử nghiệm để ánh xạ về một nhóm.

Nếu dùng cách băm, phải quy định thuật toán, cách chuẩn hóa khóa, salt, phiên bản và miền đầu ra. Đổi thuật toán hoặc salt có thể phân lại nhóm cho toàn bộ người tham gia. Các vấn đề về phân phối, riêng tư và dữ liệu định danh cũng cần được cân nhắc.

Điểm quan trọng là phân biệt:

| Nhu cầu | Phương pháp có thể phù hợp |
| --- | --- |
| Hiệu ứng ngẫu nhiên mới mỗi lần | Nguồn RNG được tiêm và lấy giá trị mỗi lần |
| Quyết định ngẫu nhiên có thể tái lập trong test | RNG fake hoặc PRNG có seed |
| Phân nhóm cố định giữa nhiều request | Gán một lần rồi lưu, hoặc hàm phân nhóm ổn định có phiên bản |
| Sinh token/nonce chống dự đoán | Nguồn ngẫu nhiên mật mã với hợp đồng riêng |

Sử dụng cùng một giao diện `RandomSource` cho mọi mục đích có thể che giấu những khác biệt quan trọng. Thiết kế phụ thuộc nên **nói rõ yêu cầu an toàn và tính ổn định**, không chỉ “cần một số ngẫu nhiên”.

## 10. Tiêm phụ thuộc theo tham số hay đưa giá trị môi trường thành dữ liệu?

Có hai cách rất gần nhau nhưng phù hợp với những ranh giới khác nhau.

### 10.1. Đưa trực tiếp giá trị vào hàm thuần

```ts
function canUseCoupon(
  nowMs: number,
  expiresAtMs: number,
): boolean {
  return nowMs < expiresAtMs;
}

function sampleByDraw(
  draw: number,
  probability: number,
): boolean {
  return draw < probability;
}
```

Ưu điểm: đầu vào hiển thị đầy đủ; hàm dễ suy luận, tái sử dụng và thử nghiệm. Nhược điểm: tầng ngoài phải quyết định cách lấy thời gian và cách lấy số ngẫu nhiên trước khi gọi.

**Ưu tiên cách này cho những quy tắc nghiệp vụ thuần** khi hợp đồng chỉ cần một timestamp hoặc một draw.

### 10.2. Tiêm adapter khi mã có trách nhiệm điều phối môi trường

```ts
function decideWithDependencies(
  offer: Offer,
  deps: Readonly<{
    clock: Clock;
    random: RandomSource;
  }>,
): OfferDecision {
  return evaluateOffer(offer, deps.clock, deps.random);
}
```

Ưu điểm: cấu hình môi trường thật và môi trường test đơn giản; có thể thay adapter mà không sửa business logic. Nhược điểm: hàm điều phối vẫn phụ thuộc vào thứ tự và số lần gọi các adapter, nên **không phải hàm thuần**.

Không nên viết một `Dependencies` khổng lồ gồm hàng chục dịch vụ rồi truyền khắp nơi nếu mỗi hàm chỉ cần thời gian. **Phụ thuộc càng nhỏ và cụ thể, lý do tồn tại của nó càng rõ**.

### 10.3. Trả dữ liệu hoặc hành động thay vì thực hiện ngay

Trong một số thiết kế FP, lõi còn có thể **trả về mô tả quyết định/hành động**, để một tầng bên ngoài thực hiện I/O:

```ts
type AuditEvent = Readonly<{
  kind: "OfferEvaluated";
  checkedAtMs: number;
  group: OfferDecision["kind"];
}>;

function toAuditEvent(decision: OfferDecision): AuditEvent {
  return {
    kind: "OfferEvaluated",
    checkedAtMs: decision.checkedAtMs,
    group: decision.kind,
  };
}

// Đây là phép biến đổi thuần từ quyết định sang dữ liệu audit.
// Việc ghi event vào log/database diễn ra ở tầng ngoài.
```

Cách biểu diễn hiệu ứng như dữ liệu giúp việc ghi log và gửi sự kiện được kiểm soát; nó không có nghĩa ứng dụng có thể bỏ qua việc thực thi hiệu ứng thật ở bước cuối.

## 11. Những sai lầm dễ gặp khi kiểm soát thời gian/ngẫu nhiên

1. **Tiêm dependency nhưng vẫn gọi `Date.now()` ở một nhánh khác.** Điều đó để lại đầu vào ẩn, khiến test không hoàn toàn xác định.
2. **Đọc đồng hồ nhiều lần cho một quyết định.** Quy tắc có thể dùng hai timestamp khác nhau tại ranh giới hết hạn.
3. **Dùng `performance.now()` để so với hạn Unix epoch.** Hai loại thời gian có mốc tham chiếu khác nhau.
4. **Nhầm giây với mili giây.** Một timestamp ngoại vi có thể trông hợp lệ nhưng sai nghiêm trọng về ý nghĩa.
5. **Dùng `Math.random()` để tạo mã bảo mật.** Đây không phải nguồn CSPRNG.
6. **Dùng PRNG có seed để sinh dữ liệu bí mật.** Tính tái lập giúp test nhưng có thể làm giá trị dễ dự đoán.
7. **Coi fake là hàm thuần.** Fake đếm lượt hoặc phát dãy vẫn có trạng thái nội bộ; cần khởi tạo riêng và quản lý thứ tự dùng.
8. **Cho rằng injection tự đảm bảo tính đúng đắn.** Bộ điều hợp có thể trả số ngoài `[0,1)`, timestamp không hữu hạn hoặc clock bị lệch.
9. **Dùng rút thăm mới mỗi request cho phân nhóm cần ổn định.** Người dùng có thể bị chuyển qua lại giữa nhóm thử nghiệm.
10. **Lạm dụng mock toàn cục.** Ghi đè `Date.now`/`Math.random` toàn cục có thể làm những kiểm thử khác bị ảnh hưởng, nhất là khi chạy đồng thời.
11. **Cho rằng hàm nhận `Clock` là pure.** Nếu nó gọi `clock.nowMs()`, kết quả vẫn phụ thuộc vào môi trường của adapter được tiêm; chỉ phần lõi nhận **giá trị timestamp** mới thuần.
12. **Không xác định mốc biên.** Điều kiện `now >= expiresAt` và `now > expiresAt` khác nhau ngay thời điểm hết hạn; cần quy ước rõ.

## 12. Bài tập thực hành

**Bài 1 — Phát hiện đầu vào ẩn.** Đọc hàm sau và giải thích vì sao không thể coi là thuần theo chữ ký:

```ts
const priceAt = (base: number): number =>
  new Date().getHours() >= 18 ? base * 0.9 : base;
```

Hãy viết lại thành một pure function nhận **giờ dùng để quyết định** dưới dạng tham số. Nêu điều cần cân nhắc nếu chương trình chạy ở nhiều múi giờ.

**Bài 2 — Kiểm tra hết hạn.** Viết `isExpiredAt(expiresAtMs, nowMs)` với quy ước hết hạn khi `nowMs >= expiresAtMs`. Tạo bốn test gồm ngay trước, đúng bằng, ngay sau mốc và nhiều thời gian trước mốc.

**Bài 3 — Injection.** Định nghĩa `Clock` và `RandomSource`. Viết hàm điều phối dùng một `Clock.nowMs()` và chỉ gọi `RandomSource.nextUnit()` nếu chương trình đang trong khoảng thời gian hiệu lực.

**Bài 4 — Fake có trình tự.** Viết một `sequenceRandom` trả các giá trị `[0.1, 0.8, 0.3]` và ném lỗi nếu gọi lần thứ tư. Sử dụng fake để kiểm tra một tính năng có tỷ lệ phân nhóm `0.5`.

**Bài 5 — Đồng hồ.** Cho `expiresAtMs` là timestamp Unix epoch, giải thích vì sao không nên so trực tiếp với `performance.now()`. Đề xuất nguồn thời gian dùng để đo **độ trễ yêu cầu HTTP** và nguồn dùng để kiểm tra **mốc hết hạn phiên**.

**Bài 6 — Phân nhóm ổn định.** Một người dùng được đưa vào nhóm thử nghiệm mỗi khi đăng nhập. Vì sao `Math.random()` mới mỗi lần không phù hợp nếu cần người dùng ở cùng một nhóm suốt chiến dịch? Đề xuất hai cách duy trì nhóm.

**Bài 7 — Bảo mật.** Vì sao không nên dùng bộ sinh `seededRandom(1234)` để tạo mã xác thực? Hãy định nghĩa một cổng riêng dành cho byte ngẫu nhiên có yêu cầu bảo mật cao hơn.

**Bài 8 — Ranh giới thuần.** Trong `evaluateOffer`, hãy chỉ ra các lệnh thuộc phần **đọc môi trường** và các hàm **xử lý nghiệp vụ thuần**. Nếu chuyển toàn bộ `checkedAtMs` và `draw` thành tham số cho một hàm mới, hàm mới cần giả định những hợp đồng dữ liệu nào?

### Gợi ý đáp án

- **Bài 1:** `new Date()` đọc thời điểm môi trường và múi giờ địa phương; viết `priceAtHour(base, hour)` và lấy `hour` ở tầng ngoài theo múi giờ nghiệp vụ đã xác định.
- **Bài 2:** Trước hạn trả `false`; bằng hạn và sau hạn trả `true`; cùng tham số luôn cho cùng kết quả.
- **Bài 3:** Dùng `Clock.nowMs()` một lần, kiểm tra `isOfferActiveAt`, rồi mới gọi RNG nếu cần; không gọi RNG cho trạng thái `not-running`.
- **Bài 4:** Với tỷ lệ `0.5`, ba lượt lần lượt là `treatment`, `control`, `treatment`; lượt thứ tư phải ném lỗi test.
- **Bài 5:** Timestamp Unix và mốc của `performance.now()` khác nhau. Dùng nguồn monotonic để đo thời lượng, wall clock đáng tin cậy để so hạn.
- **Bài 6:** Có thể gán một lần rồi lưu; hoặc dùng hàm phân nhóm ổn định theo user key, salt và phiên bản chiến dịch.
- **Bài 7:** Seed cố định làm chuỗi đầu ra có thể dự đoán; dùng cổng như `SecureRandomBytes` với implementation mật mã của nền tảng.
- **Bài 8:** `clock.nowMs()` và `random.nextUnit()` là điểm đọc môi trường; `isOfferActiveAt` và `groupForDraw` thuần. Cần `nowMs` hữu hạn, khoảng thời gian hợp lệ, `rolloutRate ∈ [0,1]` và `draw ∈ [0,1)`.

## Kết luận

**Thay thế đồng hồ và nguồn ngẫu nhiên bằng phụ thuộc có thể kiểm soát là cách biến đầu vào môi trường từ “ẩn” thành “tường minh”.** Thời điểm hiện tại và giá trị rút thăm vẫn được lấy ở ranh giới hệ thống, nhưng logic nghiệp vụ nên xử lý chúng như dữ liệu. Nhờ đó, ta viết được hàm thuần, kiểm thử các mốc biên và nhánh xác suất một cách xác định, kiểm soát số lần gọi phụ thuộc và tổ chức tác dụng phụ rõ ràng hơn.

Khi áp dụng thực tế, cần phân biệt **wall clock với monotonic clock**, **giả ngẫu nhiên để mô phỏng với ngẫu nhiên mật mã để bảo vệ bí mật**, và **rút thăm mỗi lần với phân nhóm ổn định**. Injection là công cụ thiết kế; sự đúng đắn đến từ hợp đồng thời gian, ngẫu nhiên, bảo mật, dữ liệu và nghiệp vụ được mô tả rõ ràng.
