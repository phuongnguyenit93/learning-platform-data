# throttleTime, auditTime và sampleTime theo nhu cầu lấy mẫu

## Mục tiêu học tập

Trong chương **Thời gian và scheduler** của module **ANGULAR_REACTIVE_PROGRAMMING**, có những luồng phát nhiều sự kiện hơn mức giao diện hoặc dịch vụ cần xử lý: di chuyển con trỏ, cuộn trang, thay đổi kích thước cửa sổ, cảm biến hoặc tín hiệu cập nhật liên tục. **RxJS** cung cấp các toán tử thời gian để giảm số lần xử lý, trong khi **Angular Signals** và **NgRx** giúp biểu diễn trạng thái đang được sử dụng. Chọn sai cách lấy mẫu có thể khiến giao diện bỏ lỡ giá trị cuối, cập nhật quá muộn hoặc phát request ngoài ý muốn.

Bài học tập trung vào ba toán tử:

- `throttleTime`: thường cho giá trị đầu tiên đi qua ngay, rồi tạm bỏ các giá trị mới trong một khoảng thời gian.
- `auditTime`: chờ hết một cửa sổ thời gian bắt đầu từ sự kiện đầu, rồi phát **giá trị mới nhất đã thấy** trong cửa sổ đó.
- `sampleTime`: kiểm tra nguồn theo **nhịp định kỳ** và phát giá trị mới nhất nếu có giá trị chưa được lấy mẫu.

Sau bài này, bạn có thể phân tích chuỗi sự kiện theo trục thời gian, chọn toán tử đúng theo nhu cầu lấy mẫu, hiểu vai trò scheduler, kiểm soát subscription theo vòng đời Angular và dùng thời gian ảo để kiểm thử chính xác.

## 1. Vì sao cần lấy mẫu một luồng sự kiện?

Giả sử `pointermove` phát hàng chục lần trong một khoảng rất ngắn. Mỗi sự kiện có thể làm thay đổi tọa độ, kéo theo một phép đo hoặc một cập nhật giao diện. Nếu mọi sự kiện đều gây một lần tính toán nặng, chi phí xử lý sẽ tăng dù người dùng không cần nhìn thấy từng điểm trung gian.

Một ví dụ chuỗi sự kiện (thời gian tương đối, đơn vị mili giây):

| Thời điểm | 0 ms | 30 ms | 60 ms | 140 ms | 180 ms |
| --- | --- | --- | --- | --- | --- |
| Giá trị | A | B | C | D | E |

Ba nhu cầu khác nhau có thể xuất hiện:

1. **Phản hồi ngay khi có động tác**, rồi tạm ngừng: mở chỉ báo “đang kéo”, ngăn tính toán lại quá dày. Đây thường là `throttleTime` mặc định.
2. **Muốn giá trị cuối trong từng đợt quan sát có độ dài giới hạn**: cập nhật vị trí tổng kết sau một khoảng đo. Đây thường là `auditTime`.
3. **Muốn kiểm tra theo nhịp đều**: lấy điểm dữ liệu để vẽ biểu đồ hoặc cập nhật bản xem trước khoảng mỗi 100 ms. Đây thường là `sampleTime`.

Cần phân biệt hai khái niệm:

- **Giảm tần suất**: bớt số giá trị downstream phải xử lý.
- **Đảm bảo nghiệp vụ**: mỗi tác vụ quan trọng có được thực hiện hay không. Ba toán tử này **có chủ đích bỏ qua một số giá trị**, nên không thích hợp để xử lý mọi lệnh thanh toán, mọi thay đổi phải lưu hoặc mọi action bắt buộc ghi nhận.

> Một luồng cập nhật giao diện có thể bỏ qua vị trí trung gian; một luồng ghi lệnh quan trọng thường không thể bỏ qua lệnh chỉ vì hai sự kiện đến gần nhau.

## 2. Cùng một nguồn, ba chính sách lấy mẫu

Giả sử chuỗi A, B, C, D, E ở trên tiếp tục được duy trì sau 280 ms; mọi cửa sổ sử dụng thời lượng **100 ms**.

```text
Thời gian (ms)  0    30   60   100  140  180  200  240  280
Nguồn           A     B    C          D    E

throttleTime    A                         D
(mặc định)      └── bỏ B, C trong 100 ms ┘

auditTime                           C                 E
                  cửa sổ A → 100 ──┘    cửa sổ D → 240 ┘

sampleTime                          C         E
                  nhịp 100 ────────┘ nhịp 200 ┘
```

Ký hiệu thể hiện **thời điểm dự kiến trong ví dụ lý tưởng**, không phải cam kết timer trình duyệt luôn chạy đúng từng mili giây. Khi triển khai thực tế, callback có thể bị trì hoãn do tải CPU, tab nền hoặc cơ chế điều tiết timer.

| Tiêu chí | `throttleTime(100)` mặc định | `auditTime(100)` | `sampleTime(100)` |
| --- | --- | --- | --- |
| Giá trị được ưu tiên | **Đầu cửa sổ** | **Cuối cửa sổ** | Mới nhất tại **nhịp lấy mẫu** |
| Phát ngay khi nhận A? | Có | Không | Không; đợi nhịp |
| Cửa sổ bắt đầu khi nào? | Khi một giá trị được cho đi qua hoặc cửa sổ mới được khởi động theo cấu hình | Khi có giá trị trong lúc chưa có cửa sổ đang hoạt động | Theo các nhịp định kỳ từ lúc subscription |
| Nguồn phát liên tục | Bỏ các giá trị trong thời gian bị chặn; có thể phát lại ở cửa sổ sau | Mỗi cửa sổ phát giá trị mới nhất tại lúc hết hạn | Phát ở các nhịp có dữ liệu mới |
| Khoảng không có sự kiện | Không tự tạo giá trị | Không tự tạo cửa sổ mới | Vẫn có nhịp, nhưng **không phát lại** giá trị cũ nếu không có dữ liệu mới |
| Bài toán tiêu biểu | Phản hồi tức thời, giới hạn thao tác dày | Tổng hợp điểm gần nhất trong một đợt | Cập nhật định kỳ, nhịp quan sát tương đối đều |

Trong ví dụ, với `throttleTime` mặc định, A ở 0 ms được phát, B và C bị bỏ. Đến D ở 140 ms, khoảng chặn đầu đã hết nên D được phát, còn E ở 180 ms bị bỏ. `auditTime` không phát ngay A mà phát C khi cửa sổ đầu kết thúc tại 100 ms; cửa sổ tiếp theo bắt đầu khi D đến và phát E tại 240 ms. `sampleTime` có nhịp ở 100, 200, 300 ms: phát C tại nhịp 100, E tại nhịp 200, và sẽ không phát gì ở nhịp 300 nếu không có giá trị mới.

## 3. `throttleTime`: ưu tiên giá trị sớm

### 3.1. Cú pháp và mặc định

```ts
import { asyncScheduler, fromEvent, throttleTime } from 'rxjs';

const clicks$ = fromEvent<MouseEvent>(button, 'click').pipe(
  throttleTime(500)
);

// Viết tường minh mặc định leading/trailing:
const explicitClicks$ = fromEvent<MouseEvent>(button, 'click').pipe(
  throttleTime(500, asyncScheduler, {
    leading: true,
    trailing: false
  })
);
```

Trong đoạn mã trên, `button` là `HTMLButtonElement` đã được lấy ở vị trí chỉ có DOM (ví dụ sau khi Angular render). `throttleTime(500)` cho phép sự kiện đầu tiên đi qua ngay, sau đó chặn các sự kiện đến trong khoảng 500 ms. Khi thời gian chặn kết thúc, giá trị mới tiếp theo có thể được phát.

Đây là chính sách **leading**: phản hồi nhanh với tín hiệu đầu tiên. Không nên hiểu là “cứ đúng 500 ms sẽ có một giá trị”; nếu nguồn không phát thêm thì không có gì để phát.

### 3.2. Tùy chọn `leading` và `trailing`

`throttleTime` nhận tham số cấu hình thứ ba:

```ts
throttleTime(500, asyncScheduler, {
  leading: true,
  trailing: true
})
```

- `leading: true`: cho phép phát giá trị ở đầu cửa sổ.
- `trailing: true`: khi có giá trị bị giữ trong cửa sổ, có thể phát giá trị mới nhất ở cuối khoảng chặn.
- Mặc định là `{ leading: true, trailing: false }`.

Ví dụ một người dùng di chuyển chuột liên tục: chỉ dùng leading có thể khiến tọa độ cuối cùng của động tác bị bỏ. Bật trailing có thể hữu ích nếu cần cả phản hồi ban đầu lẫn cập nhật cuối của cửa sổ. Tuy nhiên, **không coi `throttleTime` có trailing là bản sao của `auditTime`**: cơ chế bắt đầu hoặc nối tiếp cửa sổ khác nhau, nhất là khi dòng sự kiện vẫn tiếp tục.

Nếu cần chắc chắn xử lý **giá trị cuối sau khi người dùng ngừng thao tác**, hãy xem `debounceTime` ở mục 6; trailing của throttle không phải một cam kết “chờ người dùng dừng hẳn”.

### 3.3. Tình huống phù hợp

- Đổi màu/chỉ báo trạng thái tức thời khi người dùng bắt đầu kéo.
- Giới hạn số lần thực hiện một phép tính nặng trong sự kiện `scroll` hoặc `pointermove`, khi giá trị đầu của đợt cần có phản hồi ngay.
- Ngăn thao tác UI nhẹ bị thực hiện liên tiếp quá nhanh, **khi việc bỏ một số thao tác là chấp nhận được**.

**Cẩn thận với hành động ghi**: dùng `throttleTime` để bỏ lần bấm “Lưu” có thể làm mất thay đổi mới. Nếu mỗi lệnh phải được xử lý theo thứ tự, có thể cần `concatMap` và cơ chế hàng đợi; nếu chỉ một lần gửi nên chạy trong lúc bận, cân nhắc `exhaustMap`.

## 4. `auditTime`: lấy giá trị cuối mỗi cửa sổ

### 4.1. Cú pháp

```ts
import { auditTime, fromEvent, map } from 'rxjs';

const scrollY$ = fromEvent<Event>(window, 'scroll').pipe(
  map(() => window.scrollY),
  auditTime(100)
);
```

Đoạn này dành cho môi trường trình duyệt có `window`; trong Angular có SSR, cần tạo listener ở thời điểm DOM đã khả dụng và dọn nó theo vòng đời. `map` đọc vị trí cuộn **khi sự kiện đến**, trước khi được lấy mẫu, nên giá trị đi qua `auditTime` là vị trí cụ thể được ghi nhận ở thời điểm đó.

Khi một sự kiện đến mà không có cửa sổ đang hoạt động, `auditTime(100)` mở cửa sổ 100 ms. Các giá trị trong cửa sổ được ghi nhận để chọn giá trị cuối; khi cửa sổ hết hạn, nó phát **một giá trị mới nhất**. Một sự kiện sau thời điểm đó mới khởi động cửa sổ tiếp theo.

### 4.2. Cửa sổ do sự kiện khởi động

Giả sử có sự kiện:

```text
0 ms:   A ── mở cửa sổ [0,100)
30 ms:  B ── thay giá trị tạm giữ
60 ms:  C ── thay giá trị tạm giữ
100 ms: phát C

140 ms: D ── mở cửa sổ [140,240)
180 ms: E ── thay giá trị tạm giữ
240 ms: phát E
```

So với `debounceTime(100)`, `auditTime` **không đặt lại thời điểm hết hạn** mỗi khi B hoặc C xuất hiện. Vì vậy khi sự kiện liên tục không ngừng, `auditTime` vẫn có thể phát một giá trị sau mỗi cửa sổ hoạt động; `debounceTime` có thể tiếp tục chờ đến khi nguồn ngừng phát trong một khoảng đủ dài.

### 4.3. Khi nào dùng?

- Cập nhật vị trí kéo hoặc cuộn theo **giá trị cuối trong mỗi nhóm sự kiện**.
- Đo kích thước thành phần sau các thay đổi liên tục mà không thực hiện việc tính toán cho mọi giá trị trung gian.
- Tổng hợp dữ liệu một lần sau mỗi cửa sổ ngắn được kích hoạt bởi sự kiện, khi không cần phản hồi ngay giá trị đầu.

`auditTime` không cần một đồng hồ lấy mẫu liên tục khi không có sự kiện. Nếu muốn định kỳ kiểm tra nguồn trên các mốc thời gian đều, `sampleTime` diễn đạt ý định phù hợp hơn.

## 5. `sampleTime`: lấy mẫu trên nhịp thời gian cố định

### 5.1. Cú pháp

```ts
import { fromEvent, map, sampleTime } from 'rxjs';

const move$ = fromEvent<PointerEvent>(area, 'pointermove').pipe(
  map(event => ({
    x: event.clientX,
    y: event.clientY
  })),
  sampleTime(100)
);
```

`area` là một `HTMLElement`; ví dụ lấy giá trị tọa độ theo hệ viewport. `sampleTime(100)` thiết lập các mốc lấy mẫu tương đối đều, tính từ khi luồng được subscribe. Tại mỗi nhịp, nó kiểm tra nguồn đã có **giá trị mới chưa được phát bởi lần lấy mẫu trước** hay không; nếu có thì phát giá trị mới nhất. Nếu không có, nhịp đó không tạo `next` mới.

Nhờ vậy một luồng `pointermove` có thể được giảm xuống tối đa khoảng một giá trị mỗi 100 ms trong điều kiện thời gian lý tưởng, nhưng **không được bảo đảm** nhịp đều tuyệt đối khi trình duyệt bị tải nặng.

### 5.2. Khác `auditTime` ở chỗ nào?

Với `sampleTime`, các mốc 100, 200, 300 ms được thiết lập từ lúc subscription. Dữ liệu đến lúc 140 ms có thể được phát tại mốc 200 ms, ngay cả nếu đó là sự kiện duy nhất trong quãng này.

Với `auditTime(100)`, chính sự kiện ở 140 ms mới bắt đầu cửa sổ và giá trị được phát khoảng 240 ms. Vì vậy:

- `sampleTime` phù hợp với một **nhịp quan sát** được chủ động đặt ra.
- `auditTime` phù hợp với **cửa sổ đếm từ sự kiện** và phát giá trị ở cuối cửa sổ đó.

Khi nguồn hoàn tất **trước nhịp lấy mẫu kế tiếp**, `sampleTime` có thể không phát giá trị cuối đang chờ: nó không phải toán tử “flush khi complete”. Khi bắt buộc phải lấy giá trị cuối trước khi kết thúc, cần chọn thiết kế khác hoặc bổ sung logic hoàn tất có chủ đích.

### 5.3. Không phát lại vô hạn giá trị cũ

```text
Nguồn:        A ─────────────────────── (im lặng)
Nhịp 100 ms:       |       |       |
Đầu ra:            A       -       -
```

Sau khi A đã được lấy mẫu ở nhịp đầu, hai nhịp tiếp theo không tự phát A lần nữa nếu nguồn không gửi giá trị mới. Nếu yêu cầu là **định kỳ lấy trạng thái hiện tại kể cả không thay đổi**, có thể dùng `timer`/`interval` kết hợp đọc Signal tại mỗi nhịp; đó là một hợp đồng khác với `sampleTime`.

Ví dụ:

```ts
import { interval, map } from 'rxjs';

// Giả định currentPrice là một Angular Signal<number>.
const currentPriceSnapshot$ = interval(1000).pipe(
  map(() => currentPrice()) // đọc trạng thái hiện tại mỗi giây
);
```

Luồng này có thể phát cùng giá trị nhiều lần; `sampleTime` chỉ phát nếu upstream có giá trị mới trong khoảng trước nhịp.

## 6. So sánh với `debounceTime` và `throttle` theo điều kiện

Bốn ý định thường bị trộn lẫn:

| Ý định nghiệp vụ | Công cụ nên cân nhắc | Hành vi đặc trưng |
| --- | --- | --- |
| Nhận sự kiện đầu ngay rồi bỏ phần lớn sự kiện đến gần nhau | `throttleTime(duration)` | Leading mặc định |
| Mỗi cửa sổ do sự kiện khởi động, lấy giá trị mới nhất khi hết cửa sổ | `auditTime(duration)` | Trailing theo cửa sổ |
| Lấy mẫu trên những nhịp định kỳ | `sampleTime(period)` | Theo nhịp từ subscription |
| Chờ người dùng **ngừng phát sự kiện** đủ lâu mới xử lý | `debounceTime(duration)` | Đặt lại khoảng chờ với mỗi `next` |

### 6.1. Vì sao tìm kiếm khi gõ thường dùng `debounceTime`?

Với ô tìm kiếm, người dùng có thể gõ chuỗi `a → an → ang → angular` rất nhanh. Mục tiêu thường là đợi người dùng tạm ngừng rồi gửi query cuối, thay vì gửi query ngay ở phím đầu hoặc gửi một query mỗi 100 ms trong lúc họ vẫn gõ.

```ts
import {
  debounceTime,
  distinctUntilChanged,
  map,
  startWith,
  switchMap,
  catchError,
  of
} from 'rxjs';

// Giả định keywordControl là FormControl<string> không nullable.
// Giả định http là HttpClient đã được inject.
const results$ = keywordControl.valueChanges.pipe(
  startWith(keywordControl.value),
  map(value => value.trim()),
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(term =>
    http.get<Product[]>('/api/products', {
      params: { q: term }
    }).pipe(
      catchError(() => of<Product[]>([]))
    )
  )
);
```

Trong snippet này, fallback `[]` khi lỗi chỉ là chính sách minh họa; sản phẩm thực tế có thể cần phân biệt `error` và danh sách rỗng. `switchMap` sẽ thay thế request cũ **khi từ khóa mới phát sau debounce**. Trong khoảng 300 ms chờ nhập, request cũ vẫn có thể hoàn tất; nếu cần làm mất hiệu lực kết quả ngay tại thời điểm người dùng gõ, phải bổ sung logic phù hợp.

### 6.2. `throttleTime` không thay `exhaustMap`

Ví dụ một lệnh gửi mất hai giây nhưng `throttleTime(500)` chỉ bỏ click trong nửa giây. Click thứ hai sau 700 ms vẫn đi qua trong khi lệnh trước còn chạy. Nếu mục tiêu là **không bắt đầu lệnh mới trong toàn thời gian lệnh đầu đang xử lý**, `exhaustMap` thường phù hợp hơn:

```ts
import { exhaustMap, fromEvent } from 'rxjs';

const submit$ = fromEvent<MouseEvent>(submitButton, 'click').pipe(
  exhaustMap(() => http.post('/api/submit', payload))
);
```

Trong ví dụ, `submitButton` và `payload` được cung cấp từ component/form. `exhaustMap` bỏ các click trong lúc inner HTTP còn hoạt động. Dù vậy, backend vẫn cần cơ chế idempotency hoặc kiểm soát thao tác lặp nếu nghiệp vụ đòi hỏi.

### 6.3. `auditTime` và `throttleTime` có giống khi phát liên tục?

Nếu dòng sự kiện cực dày và các cửa sổ tương tự, cả hai có thể tạo tần suất đầu ra gần giống nhau. Nhưng điều quyết định là **giá trị nào và thời điểm nào được chọn**:

- `throttleTime` mặc định có thể phát ngay giá trị *đầu* của một khoảng.
- `auditTime` phát *cuối* cửa sổ, vì nó đợi hết thời lượng.
- Với `throttleTime({ trailing: true })`, hành vi cửa sổ và giá trị đã phát có thể khác `auditTime`, nhất là khi phối hợp `leading`.

Đừng chỉ so sánh “mỗi giây phát bao nhiêu lần”; hãy xác nhận **giá trị đầu/cuối nào cần giữ**.

## 7. Scheduler ảnh hưởng gì đến toán tử thời gian?

RxJS `throttleTime`, `auditTime` và `sampleTime` sử dụng scheduler để lập lịch. Mặc định các toán tử này dùng **`asyncScheduler`** (trong môi trường hỗ trợ lập lịch bất đồng bộ). Có thể truyền scheduler tường minh:

```ts
import {
  asyncScheduler,
  auditTime,
  sampleTime,
  throttleTime
} from 'rxjs';

const first$ = source$.pipe(
  throttleTime(100, asyncScheduler, { leading: true, trailing: false })
);

const lastOfWindow$ = source$.pipe(
  auditTime(100, asyncScheduler)
);

const fixedTicks$ = source$.pipe(
  sampleTime(100, asyncScheduler)
);
```

### 7.1. Scheduler không chỉ là “một con số mili giây”

Scheduler quyết định **khi nào và theo cơ chế nào** một hành động được đưa vào hàng đợi. Trong trình duyệt, lịch thực tế còn chịu ảnh hưởng event loop, điều tiết timer khi tab ẩn, tốc độ máy và công việc đang chạy.

- `duration` hoặc `period` là tham số điều khiển lịch, **không phải đảm bảo thời gian thực**.
- Mỗi operator có **cách mở cửa sổ khác nhau**. Dùng cùng scheduler không làm `auditTime` và `sampleTime` giống nhau.
- `unsubscribe()` dọn các subscription và công việc lập lịch mà toán tử đang sở hữu, ngăn các lần phát downstream tiếp theo.
- Giá trị tại đúng ranh giới cửa sổ (ví dụ sự kiện rơi vào đúng 100 ms khi timer cũng đáo hạn) có thể phụ thuộc thứ tự tác vụ được lập lịch; tránh dựa vào race ở biên.

### 7.2. Liên hệ `animationFrameScheduler`

Với cập nhật hình ảnh liên quan chuyển động, có thể muốn phối hợp với nhịp vẽ khung hình. RxJS có `animationFrameScheduler` dành cho các tác vụ liên quan `requestAnimationFrame` trong môi trường hỗ trợ.

```ts
import { animationFrameScheduler, fromEvent, map, sampleTime } from 'rxjs';

const framePosition$ = fromEvent<PointerEvent>(area, 'pointermove').pipe(
  map(event => ({ x: event.clientX, y: event.clientY })),
  sampleTime(0, animationFrameScheduler)
);
```

Ví dụ này diễn đạt ý định lấy mẫu theo các lượt lập lịch của animation frame khi scheduler đó khả dụng. Không nên cho rằng việc thay scheduler sẽ tự động cải thiện hiệu năng mọi màn hình; vẫn cần đo số lần xử lý, chi phí render và vòng đời. Với SSR, hãy bảo đảm code đụng tới DOM/animation frame chỉ chạy trong môi trường phù hợp.

### 7.3. Dùng `TestScheduler` để kiểm thử thời gian ảo

Không cần chờ thật 100 ms, 1 giây hay 5 giây trong unit test. `TestScheduler` của RxJS cho phép mô phỏng thời gian và xác định giá trị nào đi qua mỗi toán tử; test chạy nhanh và có kết quả lặp lại ổn định.

Ở phần 10, ta dùng `TestScheduler.run` với các marble cố định và **truyền chính scheduler thử nghiệm vào toán tử**, để cửa sổ 5 frame được điều khiển bởi đồng hồ ảo.

## 8. Ví dụ Angular: theo dõi `pointermove` với ba chế độ lấy mẫu

Giả sử một màn hình giảng dạy cần hiển thị tọa độ con trỏ gần nhất trong một vùng tương tác. Người học có thể đổi chế độ: **throttle** để thấy phản hồi sớm, **audit** để thấy giá trị cuối cửa sổ, hoặc **sample** để thấy các điểm lấy mẫu trên nhịp 200 ms.

Đây là ví dụ có vòng đời rõ ràng:

- DOM event `pointermove` là nguồn phát sinh dữ liệu.
- `switchMap` thay thế subscription sự kiện khi người dùng đổi chế độ.
- Mỗi chế độ áp dụng một toán tử thời gian với chu kỳ 200 ms.
- Angular **Signal** lưu tọa độ và số lần UI đã nhận mẫu; template đọc bằng `latest()` và `emissions()`.
- `afterNextRender` lấy phần tử DOM khi đã render trong browser; `takeUntilDestroyed` dọn listener khi component kết thúc.

Ví dụ dùng Angular 17+ với standalone component và cú pháp control flow mới. Chỉ cần Angular, RxJS và `@angular/core/rxjs-interop`; không cần tạo `Subject` trung gian.

```ts
import {
  afterNextRender,
  Component,
  DestroyRef,
  ElementRef,
  inject,
  signal,
  ViewChild
} from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import {
  asyncScheduler,
  auditTime,
  fromEvent,
  map,
  sampleTime,
  switchMap,
  throttleTime
} from 'rxjs';

type SamplingMode = 'throttle' | 'audit' | 'sample';

interface Position {
  x: number;
  y: number;
}

const WINDOW_MS = 200;

@Component({
  selector: 'app-pointer-sampling',
  standalone: true,
  template: `
    <label for="samplingMode">Cách lấy mẫu</label>
    <select
      id="samplingMode"
      #modeSelect
      (change)="setMode(modeSelect.value)"
    >
      <option value="throttle">throttleTime — lấy đầu cửa sổ</option>
      <option value="audit">auditTime — lấy cuối cửa sổ</option>
      <option value="sample">sampleTime — theo nhịp 200 ms</option>
    </select>

    <div
      #trackingArea
      style="height: 180px; border: 1px solid #888; padding: 12px;"
    >
      Di chuyển chuột hoặc bút trong vùng này
    </div>

    <p>Chế độ: {{ mode() }}</p>
    <p>Số mẫu đã nhận: {{ emissions() }}</p>
    @if (latest(); as point) {
      <p>Tọa độ trên viewport: ({{ point.x }}, {{ point.y }})</p>
    } @else {
      <p>Chưa có mẫu nào.</p>
    }
  `
})
export class PointerSamplingComponent {
  private readonly destroyRef = inject(DestroyRef);

  @ViewChild('trackingArea')
  private trackingArea!: ElementRef<HTMLDivElement>;

  readonly mode = signal<SamplingMode>('throttle');
  readonly latest = signal<Position | null>(null);
  readonly emissions = signal(0);

  // Được tạo trong injection context của component.
  private readonly mode$ = toObservable(this.mode);

  constructor() {
    afterNextRender(() => {
      const area = this.trackingArea.nativeElement;

      this.mode$.pipe(
        switchMap(mode => {
          // Mỗi lần đổi mode, switchMap bỏ listener/window cũ.
          const position$ = fromEvent<PointerEvent>(
            area, 'pointermove'
          ).pipe(
            map(event => ({
              x: Math.round(event.clientX),
              y: Math.round(event.clientY)
            }))
          );

          if (mode === 'throttle') {
            return position$.pipe(
              throttleTime(WINDOW_MS, asyncScheduler, {
                leading: true,
                trailing: false
              })
            );
          }

          if (mode === 'audit') {
            return position$.pipe(
              auditTime(WINDOW_MS, asyncScheduler)
            );
          }

          return position$.pipe(
            sampleTime(WINDOW_MS, asyncScheduler)
          );
        }),
        takeUntilDestroyed(this.destroyRef)
      ).subscribe(position => {
        this.latest.set(position);
        this.emissions.update(count => count + 1);
      });
    });
  }

  setMode(value: string): void {
    if (value === 'throttle' || value === 'audit' || value === 'sample') {
      this.mode.set(value);
      this.latest.set(null);
      this.emissions.set(0);
    }
  }
}
```

### 8.1. Đọc ví dụ theo vòng đời

1. `mode` là trạng thái đồng bộ của giao diện. `toObservable(mode)` tạo luồng thay đổi chế độ để tham gia RxJS.
2. `afterNextRender` chỉ truy cập `ElementRef.nativeElement` khi DOM đã được dựng ở browser.
3. `switchMap` tạo một inner Observable từ `fromEvent` cho chế độ được chọn. Khi chế độ thay đổi, subscription của chế độ trước bị hủy; timer và listener liên quan cũng được dọn.
4. `map` đổi sự kiện DOM thành một `Position` không mang thông tin thừa.
5. Toán tử thời gian quyết định vị trí nào được đưa tới subscriber để cập nhật Signal.
6. `takeUntilDestroyed(destroyRef)` hủy subscription khi component bị hủy. Nó cũng giúp tránh việc một listener `pointermove` sống lâu hơn màn hình.

Vì `toObservable` xuất phát từ Signal, sự thay đổi có thể được phát sau quá trình ổn định của Angular; khi cần đổi chế độ và ngắt listener **ngay trong cùng call stack**, cần thiết kế đường điều khiển subscription trực tiếp hơn. Trong ví dụ trình diễn, mỗi lần đổi chế độ sẽ thiết lập một vòng quan sát mới, và phép đếm được đặt lại để dễ đối chiếu.

### 8.2. Vì sao không xử lý trực tiếp trong mọi `(pointermove)`?

Cách template `(pointermove)="..."` rất phù hợp cho handler đơn giản. Nhưng khi cần **chính sách lấy mẫu có thể chuyển đổi và kiểm thử**, `fromEvent` cộng toán tử RxJS giúp quy tắc được mô tả trong pipeline. Đổi lại, người lập trình phải quản lý subscription và bảo đảm chỉ truy cập DOM trong môi trường tương thích.

Nếu chỉ cần dữ liệu dẫn xuất đồng bộ từ một Signal, dùng `computed()` phù hợp hơn; không cần tạo Observable chỉ để tính cùng một giá trị theo thời gian.

### 8.3. Kết hợp với HTTP, router, NgRx

Dữ liệu lấy mẫu có thể là tham số truy vấn nhưng không nên tự động gửi HTTP cho mọi lần di chuyển nếu chỉ cần cập nhật bản xem trước. Khi giá trị đã được lấy mẫu thật sự cần tạo request, đặt `switchMap` sau toán tử thời gian:

```ts
const preview$ = position$.pipe(
  auditTime(200),
  switchMap(position =>
    http.get<Preview>('/api/preview', {
      params: {
        x: String(position.x),
        y: String(position.y)
      }
    })
  )
);
```

Ở đây `position$` là `Observable<Position>` đã có, `Preview` là kiểu phản hồi API và `http` là `HttpClient` được inject. `switchMap` hủy đăng ký request cũ khi điểm lấy mẫu mới xuất hiện; hủy ở client không bảo đảm server hoàn tác tác vụ đã bắt đầu. Nếu HTTP cần thể hiện `loading/error/ready` trong template, ánh xạ từng request thành trạng thái rồi dùng `toSignal` hoặc cập nhật store có chủ sở hữu rõ ràng.

Trong ứng dụng sử dụng **NgRx**, các mẫu vị trí chỉ nên đi vào store nếu trạng thái đó cần chia sẻ và có ý nghĩa nghiệp vụ. Selector hoặc computed state của Signal Store nên dẫn xuất giá trị hiển thị; một luồng xử lý tác dụng phụ có thể nằm ở service/facade/NgRx Effect. Không cần `Subject` thứ hai chỉ để sao chép các giá trị đã lấy mẫu.

## 9. Cạm bẫy thường gặp

### 9.1. Chọn theo tần suất mà quên giá trị cần giữ

Nếu yêu cầu là “lấy vị trí cuối sau mỗi cửa sổ”, `throttleTime` mặc định có thể bỏ vị trí cuối. Nếu yêu cầu là “phản hồi ngay”, `auditTime` hoặc `sampleTime` sẽ trì hoãn lần phản hồi đầu.

**Câu hỏi tốt nhất:** cần **sự kiện đầu**, **giá trị cuối cửa sổ**, **giá trị tại nhịp định kỳ**, hay **giá trị cuối sau khi ngừng nhập**?

### 9.2. Nhầm `sampleTime` với việc phát lặp giá trị hiện tại

Một lần A đã được lấy mẫu không có nghĩa A tiếp tục được phát ở mọi nhịp sau. Khi cần trạng thái hiện tại ở mọi nhịp, dùng đồng hồ riêng và đọc nguồn trạng thái tại mỗi nhịp.

### 9.3. Dùng `throttleTime` cho thao tác ghi không được phép mất

Một chuỗi bấm Lưu có thể bị bỏ giữa các cửa sổ. Điều đó là **mất sự kiện theo thiết kế**. Với thao tác bắt buộc thực hiện theo thứ tự, cân nhắc `concatMap` hoặc cơ chế nghiệp vụ chuyên biệt.

### 9.4. Dùng `auditTime` để chờ người dùng dừng gõ

`auditTime` không đặt lại cửa sổ sau mỗi phím gõ, nên nó có thể phát từ khóa trung gian trong khi người dùng vẫn nhập. Với tìm kiếm cần “chỉ khi ngừng nhập”, `debounceTime` thường đúng hơn.

### 9.5. Giữ tham chiếu sự kiện thay vì trích xuất dữ liệu

Trong luồng lấy mẫu, nên `map` từ DOM event sang giá trị cần thiết **trước** khi trì hoãn. Ví dụ:

```ts
const width$ = fromEvent(window, 'resize').pipe(
  map(() => window.innerWidth),
  auditTime(100)
);
```

Đoạn này chụp chiều rộng tại thời điểm nhận event, rồi audit chọn mẫu cuối. Nếu ý định là đo chiều rộng **chính tại thời điểm cửa sổ kết thúc**, có thể audit tín hiệu sự kiện rồi mới đọc `window.innerWidth`. Hai cách có ý nghĩa thời điểm khác nhau; cần diễn đạt rõ trong thiết kế.

### 9.6. Không dọn `fromEvent` và lịch timer

`fromEvent`, `interval` hoặc một luồng sự kiện không tự hoàn tất có thể tồn tại lâu hơn component nếu tự `subscribe` mà quên hủy. Dùng `takeUntilDestroyed`, `async` pipe hoặc `toSignal` theo injection context thích hợp. Khi downstream unsubscribe, các lịch của operator thời gian cũng được dọn theo subscription.

### 9.7. Dựa vào ranh giới mili giây tuyệt đối

Sự kiện đúng lúc timeout đáo hạn có thể cạnh tranh với callback timer. Timer trên tab nền có thể bị giảm tần suất. Không dùng các operator này như đồng hồ thời gian thực hay cơ chế bảo đảm tần suất chuẩn xác.

### 9.8. Đặt xử lý lỗi ở sai vị trí trong HTTP

Nếu dùng `switchMap` để gọi HTTP sau một luồng lấy mẫu, đặt `catchError` **bên trong mỗi request** khi cần cho sự kiện sau tiếp tục hoạt động. Nếu bắt lỗi ở ngoài cùng rồi thay cả luồng bằng `of(errorValue)`, pipeline dài hạn có thể hoàn tất sau lỗi.

### 9.9. Lạm dụng `Subject` chỉ để chuyển tiếp dữ liệu đã có

Nếu có `sampledPosition$` và cần trạng thái hiện tại cho template, có thể dùng `toSignal(sampledPosition$, { initialValue })` trong injection context phù hợp. Không cần thêm `positionSubject.next(value)` trong một subscription riêng chỉ để giữ một bản sao.

## 10. Kiểm thử lấy mẫu bằng thời gian ảo

### 10.1. Bộ dữ liệu thử nghiệm có ranh giới rõ ràng

Dùng một nguồn **cold Observable** phát bốn giá trị theo thứ tự A, B, C, D:

```text
Frame:   0   3   6        14           27
Source:  A   B   C         D            |

Độ dài cửa sổ / chu kỳ lấy mẫu: 5 frame.
```

Kết quả dự kiến:

- `throttleTime(5)` mặc định: A ở frame 0, C ở frame 6, D ở frame 14.
- `auditTime(5)`: B ở frame 5 (cửa sổ từ A), C ở frame 11, D ở frame 19.
- `sampleTime(5)`: B ở frame 5, C ở frame 10, D ở frame 15.

Các thời điểm A/B/C/D được cố ý đặt **cách xa ranh giới timer** để không biến bài kiểm tra thành cuộc đua callback đồng thời.

### 10.2. TestScheduler với marble

```ts
import {
  auditTime,
  sampleTime,
  throttleTime
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('sampling policies', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('chọn giá trị đúng với cùng một nguồn', () => {
    scheduler.run(({ cold, expectObservable }) => {
      // A: frame 0; B: frame 3; C: frame 6; D: frame 14.
      // Nguồn hoàn tất tại frame 27.
      const events$ = cold('a--b--c-------d------------|');

      expectObservable(
        events$.pipe(
          throttleTime(5, scheduler, {
            leading: true,
            trailing: false
          })
        )
      ).toBe('a-----c-------d------------|');

      expectObservable(
        events$.pipe(auditTime(5, scheduler))
      ).toBe('-----b-----c-------d-------|');

      expectObservable(
        events$.pipe(sampleTime(5, scheduler))
      ).toBe('-----b----c----d-----------|');
    });
  });
});
```

Đây là **test hành vi**, không cần truy cập lịch timer thực tế. `TestScheduler.run` chạy với đơn vị frame ảo (trong ngữ cảnh này một frame ứng với một đơn vị thời gian marble). Các toán tử được truyền `scheduler` để cửa sổ thời gian sử dụng đúng đồng hồ thử nghiệm.

Trong ví dụ, `TestScheduler` được truyền tường minh thay cho `asyncScheduler` để bài test điều khiển thời gian ảo. Ở production, các toán tử thời gian không nhận scheduler riêng vẫn mặc định dùng lịch bất đồng bộ.

### 10.3. Test việc không phát lại giá trị cũ ở mọi nhịp

```ts
import { sampleTime } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('sampleTime không lặp giá trị khi không có next mới', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    // A ở frame 0; nguồn còn hoạt động đến frame 17.
    const source$ = cold('a----------------|');

    // Chỉ nhịp frame 5 lấy A, các nhịp 10 và 15 không phát lại.
    expectObservable(
      source$.pipe(sampleTime(5, scheduler))
    ).toBe('-----a-----------|');
  });
});
```

Nếu ứng dụng cần phát dữ liệu ở **mọi nhịp** dù giá trị không đổi, phải chọn một nguồn tick riêng và đọc trạng thái hiện tại, chứ không mong `sampleTime` tự tạo các lần phát từ một giá trị cũ.

### 10.4. Kiểm thử vòng đời Angular

Ở test tích hợp của `PointerSamplingComponent`, nên khẳng định:

| Tình huống | Hành vi cần xác nhận |
| --- | --- |
| Di chuyển chuột nhanh ở chế độ `throttle` | Có mẫu đầu sớm; các mẫu trong cửa sổ bị bỏ theo cấu hình |
| Di chuyển nhanh ở chế độ `audit` | Không phát ngay; giá trị cuối cửa sổ được phát khi timer đáo hạn |
| Chế độ `sample`, không có sự kiện mới | Không tăng bộ đếm khi các nhịp tiếp theo chạy |
| Đổi chế độ | Subscription lấy mẫu của chế độ cũ bị hủy; chế độ mới nhận event mới |
| Component bị hủy | Listener `pointermove` và lịch lấy mẫu dừng; không cập nhật Signal từ subscription đã dọn |
| Luồng mẫu tạo HTTP | Request cũ bị `switchMap` hủy khi mẫu mới đến; lỗi HTTP có state riêng |

Đối với kiểm thử Angular có timer thật, dùng `fakeAsync`/`tick` trong môi trường hỗ trợ, hoặc kiểm thử logic lấy mẫu bằng `TestScheduler` và kiểm thử component theo hợp đồng tích hợp. Tránh để unit test ngủ thực 200 ms.

## 11. Bài tập tự thực hành

Một giao diện phân tích dữ liệu trong Angular nhận sự kiện giá cảm biến từ nguồn Observable; mỗi sự kiện có dạng:

```ts
interface SensorValue {
  timestampMs: number;
  temperatureC: number;
}

declare const sensor$: Observable<SensorValue>;
```

Yêu cầu nghiệp vụ gồm ba màn hình độc lập:

1. **Cảnh báo phản hồi tức thời:** khi cảm biến mới phát, cập nhật đèn cảnh báo ngay nhưng không cần xử lý mọi giá trị liên tiếp trong 500 ms.
2. **Bảng tóm tắt theo cửa sổ sự kiện:** cần nhiệt độ mới nhất ở cuối mỗi cửa sổ 500 ms bắt đầu từ lúc có sự kiện.
3. **Biểu đồ theo nhịp:** cần tối đa một điểm mới ở mỗi mốc 500 ms tính từ khi bắt đầu quan sát; không phát lại điểm cũ trong những khoảng không có dữ liệu mới.

Hãy thực hiện:

- Chọn `throttleTime`, `auditTime` hoặc `sampleTime` cho từng màn hình, giải thích giá trị đầu/cuối nào được giữ.
- Với dữ liệu phát ở 0, 100, 300, 700, 850 ms, vẽ đầu ra dự kiến của ba toán tử với chu kỳ 500 ms. Giả định dòng quan sát tiếp tục sống qua mốc 1500 ms.
- Tạo service hoặc component nhận mẫu, chuyển mẫu thành Signal để template đọc, có cơ chế hủy subscription.
- Nếu một mẫu mới kích hoạt HTTP, dùng `switchMap` và biểu diễn `loading / loaded / error`; giải thích khi nào bỏ kết quả cũ là hợp lệ.
- Viết test `TestScheduler` so sánh ba chính sách và test không phát lại giá trị khi `sampleTime` đến nhịp mà upstream chưa có gì mới.
- Giải thích tại sao dùng `throttleTime` để gửi mọi lệnh ghi dữ liệu quan trọng có thể làm mất thao tác.

**Gợi ý tự đối chiếu:** màn hình phản hồi tức thời dùng `throttleTime(500)` mặc định; bảng tóm tắt lấy cuối cửa sổ dùng `auditTime(500)`; biểu đồ theo nhịp dùng `sampleTime(500)`. Với đầu vào 0, 100, 300, 700, 850 ms: throttle mặc định phát ở 0 và 700 ms; audit phát giá trị tại 300 ms ở mốc 500 ms, sau đó giá trị tại 850 ms ở mốc 1200 ms; sample phát mẫu 300 ms ở nhịp 500 ms và mẫu 850 ms ở nhịp 1000 ms. Nếu không có sự kiện tiếp theo, nhịp 1500 ms không tự phát lại mẫu cũ.

## Ghi nhớ

- **`throttleTime` mặc định ưu tiên sự kiện đầu**, phù hợp yêu cầu phản hồi nhanh và bỏ các sự kiện quá dày.
- **`auditTime` phát giá trị mới nhất ở cuối một cửa sổ do sự kiện khởi động**, phù hợp nhu cầu lấy kết quả cuối của từng đợt đo.
- **`sampleTime` lấy mẫu theo nhịp định kỳ tính từ subscription**, không phát lại giá trị cũ ở các nhịp không có dữ liệu mới.
- **`debounceTime` giải quyết yêu cầu chờ nguồn ngừng phát**, đặc biệt hữu ích cho tìm kiếm khi gõ; không thể thay thế bằng ba toán tử trên mà giữ nguyên hành vi.
- **Scheduler và vòng đời quan trọng:** sử dụng thời gian ảo để kiểm thử, dọn subscription khi Angular component bị hủy và chỉ bỏ dữ liệu khi nghiệp vụ chấp nhận. Với Signals hoặc NgRx, giữ nguồn sự thật rõ ràng và dùng RxJS để điều phối các luồng sự kiện theo thời gian.
