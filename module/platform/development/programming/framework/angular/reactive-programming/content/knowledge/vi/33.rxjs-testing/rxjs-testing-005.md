# Kiểm thử debounce, throttle, timeout và retry

Trong **ANGULAR_REACTIVE_PROGRAMMING**, Angular phối hợp **Signals, RxJS và NgRx** để quản lý trạng thái, tổ chức sự kiện đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Ở chương **Kiểm thử RxJS**, bốn toán tử **`debounceTime`, `throttleTime`, `timeout` và `retry`** đặc biệt dễ gây lỗi vì kết quả của chúng phụ thuộc không chỉ vào *giá trị* mà còn vào **thời điểm**.

Ví dụ: một ô tìm kiếm cần chờ người dùng ngừng gõ trước khi gửi GET; nút gửi thống kê cần hạn chế số lần phát; một API chờ quá lâu phải chuyển trạng thái lỗi; GET tạm thời thất bại có thể được thử lại theo giới hạn và backoff. Nếu test dùng `setTimeout` thật, đợi mạng thật hoặc chỉ assert kết quả cuối trong tình huống thuận lợi, rất khó chứng minh các điều kiện biên như **phát ngay tại deadline**, **request mới hủy request cũ**, **retry đúng số lần** và **hủy trước khi timer retry kích hoạt**.

Bài này xây một bộ phương pháp kiểm thử có thể tái hiện: **`TestScheduler.run` và marble diagrams** cho semantics RxJS, **`fakeAsync/tick`** khi phối hợp Angular với thời gian ảo, **`HttpTestingController`** cho HTTP request/cancellation, cùng các ví dụ về lifecycle, lỗi, và quyết định nghiệp vụ. Các ví dụ dùng phong cách **RxJS 7, Jasmine và Angular TestBed**; khi áp dụng vào codebase thật cần thống nhất phiên bản Angular/RxJS/NgRx đang sử dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **source event time**, **scheduled notification time**, **subscription/unsubscription time** và **thời điểm nhận HTTP response**.
2. Dùng `TestScheduler.run` cùng `hot`, `cold`, `expectObservable`, `expectSubscriptions` và marble syntax để kiểm thử một timeline xác định.
3. Kiểm thử `debounceTime` với chuỗi input liên tiếp, lần phát cuối và hoàn tất stream, không chỉ với một input đơn lẻ.
4. Phân biệt `debounceTime` với `throttleTime`, cấu hình **`leading`/`trailing`** và hành vi bỏ/gom event.
5. Kiểm thử `timeout({first, each})`, fallback, `TimeoutError` và việc unsubscribe nguồn không đáp ứng.
6. Kiểm thử `retry({count, delay})`: tổng số attempts, lịch delay/backoff, dừng khi thành công, dừng khi lỗi cuối, và hủy khi consumer không còn quan tâm.
7. Chọn đúng **vị trí `timeout` so với `retry`** để deadline áp dụng cho từng attempt hoặc cho cả thao tác.
8. Phân biệt **throttle UI event**, **hạn chế HTTP concurrency**, **retry server request** và **idempotency**, tránh dùng một toán tử để thay thế hợp đồng nghiệp vụ khác.
9. Viết test Angular dùng `fakeAsync/tick` và `HttpTestingController` không dựa vào network thật hay `sleep`.
10. Thiết kế bài kiểm thử có assertions về **giá trị**, **thời gian**, **số lần subscription/request** và **vòng đời teardown**.

## 2. Vì sao kiểm thử thời gian khó hơn kiểm thử map/filter?

Với `map`, cùng một input thường cho cùng một output không phụ thuộc đồng hồ. Nhưng với:

- `debounceTime(300)`, input mới tới trước khi hết 300 ms **đặt lại thời hạn**.
- `throttleTime(300)`, input đến trong một khoảng hạn chế có thể **bị bỏ** hoặc **được phát ở cuối khoảng** tùy cấu hình.
- `timeout({first:500})`, một nguồn không phát trước deadline sẽ **bị unsubscribe và phát lỗi** hoặc chuyển sang fallback.
- `retry({count:2,delay:...})`, mỗi lỗi có thể dẫn đến **đăng ký lại nguồn** sau một khoảng chờ.

### 2.1. Bốn câu hỏi cho mọi time-based operator

1. **Điểm bắt đầu tính thời gian là lúc nào?** Từ subscribe, từ event gần nhất, từ lần emit trước hay từ lần error?
2. **Điều kiện nào đặt lại/tiếp tục đồng hồ?** Có event mới, một inner complete, một error hay một lệnh cancel?
3. **Khi hết thời hạn thì phát gì?** Giá trị gần nhất, lỗi, fallback, hoặc một subscription mới?
4. **Nếu consumer unsubscribe trước deadline thì sao?** Timer và nguồn inner phải được teardown; không phát thêm tác dụng phụ không mong muốn.

### 2.2. Chọn đúng cấp độ test

| Mục tiêu | Công cụ | Vì sao phù hợp |
| --- | --- | --- |
| Semantics toán tử RxJS | `TestScheduler.run` | Timeline ảo, kết quả và subscriptions tái hiện được. |
| Timing trong Angular component/service | `fakeAsync` + `tick` | Điều khiển timer/scheduler được Zone.js hỗ trợ. |
| Request HTTP được tạo/hủy khi nào | `HttpTestingController` | Bắt URL, số GET, `TestRequest.cancelled`, flush lỗi. |
| Chuyển trạng thái Signals/NgRx | TestBed + mock API/HTTP | Kiểm tra trạng thái `idle/loading/success/error` và owner. |
| Nhiều client, ETag, server đã commit | API/contract/e2e | Không thể chứng minh bằng timer ảo ở client. |

**Không dùng thời gian thật để kiểm thử logic thời gian** nếu có thể sử dụng virtual clock. Test kiểu “`await new Promise(resolve => setTimeout(resolve,300))`” chậm, dễ flaky khi CI tải cao, và không nói rõ thời điểm biên.

## 3. Ngôn ngữ marble testing trong `TestScheduler.run`

Marble syntax mô tả notifications trên **timeline ảo**:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `-` | Một frame thời gian trôi qua. |
| `a`, `b`, `c` | Một notification `next` mang giá trị ánh xạ. |
| `\|` | `complete`. |
| `#` | `error`. |
| `(ab)` | Hai notifications xảy ra trong **cùng frame** (độ dài chuỗi syntax còn ảnh hưởng vị trí frame tiếp theo). |
| `^` | Mốc subscribe trong subscription marble. |
| `!` | Mốc unsubscribe trong subscription marble. |

Ví dụ:

```text
source$ : -a-b----c----|
               ▲
               b đến sau a nhưng trước deadline debounce(a)

result$ : ------b----c-|
          (debounceTime(3) trong TestScheduler.run)
```

Trong `run` mode, **một frame ứng với một millisecond ảo**, và scheduler chịu trách nhiệm tiến thời gian khi test flush — không cần gọi `setTimeout` hay đợi ba millisecond thực.

### 3.1. `hot`, `cold` và nguồn ở thời điểm subscribe

- **`cold`**: timeline của nguồn tính tương đối từ **mỗi lần subscribe**; retry sẽ tạo **lượt subscription mới** với cùng cold sequence.
- **`hot`**: notifications có timeline chia sẻ; subscriber đến muộn có thể không thấy sự kiện đã phát trước đó.
- **`expectObservable(source$).toBe(marble, values)`**: so actual emissions/complete/error theo thời gian.
- **`expectSubscriptions(source.subscriptions).toBe(...)`**: xác nhận thời điểm subscribe/unsubscribe, cực kỳ quan trọng với `switchMap`, `timeout` và `retry`.

```ts
// timing-basics.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { map } from 'rxjs';

describe('RxJS virtual time', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('map được kiểm tra mà không đợi đồng hồ thật', () => {
    scheduler.run(({ cold, expectObservable }) => {
      const input$ = cold('-a-b-|', { a: 2, b: 3 });
      const output$ = input$.pipe(map(n => n * 10));

      expectObservable(output$).toBe('-a-b-|', {
        a: 20,
        b: 30
      });
    });
  });
});
```

### 3.2. Cấu trúc một test rõ ràng

Một test tốt tách bốn phần:

1. **Arrange:** tạo source `hot/cold` và scheduler.
2. **Act:** áp dụng toán tử với durations/config rõ.
3. **Assert values:** `expectObservable` cho emissions, error, complete.
4. **Assert subscriptions:** `expectSubscriptions` nếu yêu cầu liên quan hủy/đăng ký lại.

Không dựa vào giá trị cuối cùng duy nhất nếu đang kiểm tra *hành vi thời gian*. Ví dụ test `lastValueFrom(source.pipe(debounceTime(...)))` không tự chứng minh đã bỏ những event nào giữa chừng.

### 3.3. Các lỗi marble syntax dễ gặp

- **Chênh một frame:** đếm sai dấu `-`, nhất là khi completion xảy ra cùng frame.
- **Dùng `(ab)` như hai frame:** nhóm `(ab)` là nhiều notifications **cùng frame**, các ký tự `(`/`)` vẫn chiếm vị trí trong chuỗi khi parser tiếp tục tiến timeline.
- **Nhầm hot/cold:** cold response của HTTP khởi động khi subscribe; hot DOM events phát độc lập với subscriber.
- **Quên completion:** `debounceTime` có hành vi đặc biệt khi source complete, trong khi `throttleTime` có thể có trailing notification.
- **Test only values:** chưa chứng minh nguồn đã unsubscribe khi timeout hoặc operator chuyển sang request khác.

Khi test cần độ chính xác tuyệt đối ở **cùng một frame**, hãy cố tình viết kịch bản có sự kiện **trước hoặc sau deadline rõ ràng**, rồi thêm test biên riêng nếu nghiệp vụ thực sự phụ thuộc vào thứ tự scheduling tại cùng timestamp.

## 4. `debounceTime`: chỉ phát khi có khoảng yên lặng

`debounceTime(dueTime)` nhận các giá trị liên tiếp và phát **giá trị gần nhất** khi đã trôi qua `dueTime` mà không có giá trị mới. Mỗi notification mới **đặt lại bộ đếm**.

```text
Thời gian:   0 1 2 3 4 5 6 7 8 9 10 11 12 13
Input:       - a - b - - - - c - -  -  -  |
debounce 3:  - - - - - - b - - - -  c  -  |

a tại 1 → deadline 4, nhưng b tại 3 hủy a.
b tại 3 → không có input tới frame 6 nên phát b.
c tại 8 → phát c ở frame 11.
```

Không nên gọi đây là “phát mỗi ba frame”: **debounce là đợi im lặng**, không phải polling định kỳ.

### 4.1. Test debounce cơ bản

```ts
// debounce.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { debounceTime } from 'rxjs';

describe('debounceTime', () => {
  it('bỏ giá trị trước khi hết hạn và phát giá trị cuối', () => {
    const scheduler = new TestScheduler((a, e) => {
      expect(a).toEqual(e);
    });

    scheduler.run(({ hot, expectObservable }) => {
      const input$ = hot('-a-b----c----|', {
        a: 'a',
        b: 'b',
        c: 'c'
      });
      const result$ = input$.pipe(debounceTime(3, scheduler));

      expectObservable(result$).toBe(
        '------b----c-|',
        { b: 'b', c: 'c' }
      );
    });
  });
});
```

Ở đây `debounceTime(3,scheduler)` làm virtual clock **tường minh**, giúp test không phụ thuộc scheduler mặc định. Trong `TestScheduler.run`, các helper RxJS dùng scheduler tương thích với virtual time; truyền `scheduler` vẫn làm rõ chủ đích.

### 4.2. Source complete trước khi hết debounce

Khi source **complete**, `debounceTime` phát **pending value** còn lại ngay lúc complete (nếu có), rồi complete — không nhất thiết đợi đủ thời hạn nữa.

```ts
it('flush pending value khi source complete', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const input$ = cold('-a-|', { a: 'A' });
    const result$ = input$.pipe(debounceTime(10, scheduler));

    expectObservable(result$).toBe('---(a|)', { a: 'A' });
  });
});
```

Input phát A tại frame 1, complete ở frame 3, trước deadline 11. Giá trị cuối được flush tại frame 3, cùng frame với complete. Đây là trường hợp dễ bị bỏ qua nếu test chỉ dùng nguồn DOM event không bao giờ complete.

### 4.3. Unsubscribe trước deadline không được phát

Nếu màn hình bị destroy, hoặc một pipeline ngoài unsubscribe trước khi debounce đến hạn, pending value không được phát về consumer:

```ts
it('unsubscribe trước deadline làm mất giá trị đang chờ', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const input$ = hot('-a------|', { a: 'A' });
    const output$ = input$.pipe(debounceTime(5, scheduler));

    expectObservable(output$, '^---!').toBe('----');
  });
});
```

Subscription `^---!` là từ frame 0 đến frame 4; A xuất hiện ở frame 1 nhưng deadline tại frame 6. Vì consumer hủy trước khi hết hạn, không có output. Đây là test về **cancellation**, khác test chỉ kiểm tra giá trị khi stream complete.

## 5. `debounceTime` trong Angular: input, cancellation và phân tách state

Một live-search thường dùng:

```ts
import {
  debounceTime, distinctUntilChanged, map, switchMap
} from 'rxjs';

const results$ = textInput$.pipe(
  map(text => text.trim()),
  distinctUntilChanged(),
  debounceTime(300),
  switchMap(query => catalogApi.search(query))
);
```

Đây là **fragment**: `textInput$` và `catalogApi` là những dependencies được owner của màn hình cung cấp. Pipeline phát một request khi input đã im lặng đủ 300 ms; `switchMap` sẽ hủy GET cũ **khi query mới thực sự tới switchMap**.

### 5.1. Bẫy: input đã thay nhưng GET cũ chưa bị hủy

```text
t=0      Query A đã qua debounce → GET A đang chạy
t=100    Người dùng gõ query B (bắt đầu debounce mới)
t=250    GET A có thể trả trước khi B qua debounce
t=400    B qua debounce → switchMap hủy A nếu A còn active
```

**Không thể kết luận GET A bị hủy tại t=100** chỉ vì trong pipeline có `switchMap`. Nếu UI cần chặn tuyệt đối kết quả A ngay khi người dùng gõ B, cần thiết kế rõ:

- **Draft query** từ form/Signal phản ánh text mới lập tức; chỉ hiển thị result khi khớp draft query.
- **Applied query** phát sau debounce và điều khiển request.
- Hoặc cấu trúc pipeline để **hủy timer/GET của lần trước ngay khi input mới đến**, rồi đợi 300 ms mới gửi GET mới.

### 5.2. Mẫu “cancel sớm, gửi GET sau debounce”

```ts
import { EMPTY, timer } from 'rxjs';
import {
  distinctUntilChanged, map, switchMap
} from 'rxjs';

const results$ = textInput$.pipe(
  map(text => text.trim()),
  distinctUntilChanged(),
  switchMap(query => {
    if (query.length === 0) return EMPTY;
    return timer(300).pipe(
      switchMap(() => catalogApi.search(query))
    );
  })
);
```

Ở đây **outer `switchMap` nhận input mới ngay**, nên hủy cả timer hoặc GET của query trước ngay lúc đó. `timer(300)` chỉ bắt đầu GET sau khoảng chờ. Đây là một cấu trúc thay thế có cùng mục tiêu giảm requests, nhưng policy kết quả và reset query rỗng phải được kiểm thử rõ.

Đối với source từ DOM, cần teardown khi màn hình destroy bằng `takeUntilDestroyed`/`AsyncPipe` hoặc owner tương ứng; tránh `subscribe` thủ công không có lifecycle.

### 5.3. So sánh hai pipeline bằng cách đọc timeline

| Trường hợp | `debounceTime → switchMap` | `switchMap(query → timer → GET)` |
| --- | --- | --- |
| Input mới đến khi timer debounce cũ chưa hết | Thay pending query. | Hủy timer cũ ngay. |
| Input mới đến khi GET A đang chạy | A có thể tiếp tục cho tới khi B qua debounce. | **Hủy A ngay** khi input mới đến. |
| GET A hoàn tất trong khoảng B đang chờ | Có thể phát A xuống consumer. | A đã bị unsubscribe, không phát A nữa. |
| Input rỗng | Tùy branch/filter ở pipeline. | Mẫu trả `EMPTY` và hủy request trước. |
| HTTP write | Không tự động phù hợp. | Cũng không được áp dụng máy móc cho PATCH/POST. |

Hai pipeline có cùng tên operator nhưng **thứ tự/owner** khác nhau, tạo ra semantics khác. Bài test tốt phải xác nhận *deadline* và *cancellation*, không chỉ số request cuối cùng.

## 6. `throttleTime`: giới hạn nhịp phát, không phải đợi yên lặng

`throttleTime(duration)` mở một **cửa sổ hạn chế** sau khi nhận event. Cấu hình quyết định sự kiện nào phát ở **đầu cửa sổ (leading)** và **cuối cửa sổ (trailing)**.

| Cấu hình | Hành vi thường dùng |
| --- | --- |
| `{leading:true,trailing:false}` (mặc định) | Phát event đầu, bỏ event tiếp theo trong cửa sổ. |
| `{leading:false,trailing:true}` | Không phát ngay; phát **event cuối đã thấy** vào cuối cửa sổ. |
| `{leading:true,trailing:true}` | Phát đầu và có thể phát event cuối nếu xuất hiện event mới trong cửa sổ. |

**Không đồng nhất throttle với debounce:**

- `debounceTime` chờ **im lặng** rồi phát mới nhất.
- `throttleTime` giới hạn nhịp bằng **cửa sổ**, có thể phát ngay và bỏ event giữa.

### 6.1. Test leading-only mặc định

```text
Input : -a-b--c-d--e----|
Thời điểm: a=1, b=3, c=6, d=8, e=11.
Window: [1,5), [6,10), [11,15).
Output: -a----c----e----|

b bị bỏ trong cửa sổ a; d bị bỏ trong cửa sổ c.
```

```ts
// throttle.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { throttleTime } from 'rxjs';

it('leading-only phát event đầu mỗi cửa sổ', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const clicks$ = hot('-a-b--c-d--e----|', {
      a: 'a', b: 'b', c: 'c', d: 'd', e: 'e'
    });

    const result$ = clicks$.pipe(
      throttleTime(4, scheduler, {
        leading: true,
        trailing: false
      })
    );

    expectObservable(result$).toBe(
      '-a----c----e----|',
      { a: 'a', c: 'c', e: 'e' }
    );
  });
});
```

**Cần kiểm tra event bị bỏ**, không chỉ xác nhận event đầu được phát. Nếu dùng `debounceTime(4)` thay thế, chuỗi emission sẽ khác vì mỗi event mới reset timer yên lặng.

### 6.2. Test trailing-only

```text
Input : -a-b-------c-----|
          a=1, b=3, c=11, complete=17
Window: 1..5 giữ cuối là b; c=11 mở window 11..15.
Output: -----b---------c-|
```

```ts
it('trailing-only phát giá trị cuối mỗi cửa sổ', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const events$ = hot('-a-b-------c-----|', {
      a: 'a', b: 'b', c: 'c'
    });

    const result$ = events$.pipe(
      throttleTime(4, scheduler, {
        leading: false,
        trailing: true
      })
    );

    expectObservable(result$).toBe(
      '-----b---------c-|',
      { b: 'b', c: 'c' }
    );
  });
});
```

**Lưu ý:** Test trên dùng các event cách xa mốc kết thúc cửa sổ để tránh nhầm scheduling order khi event mới đến **chính xác cùng frame** với timer trailing. Nếu đó là case nghiệp vụ thực, tạo test biên riêng theo hợp đồng phiên bản RxJS đang dùng.

### 6.3. Khi bật cả leading và trailing

Với `{leading:true,trailing:true}`, một cửa sổ có thể có **hai emission**: giá trị đầu ngay lập tức và giá trị cuối khi cửa sổ hết. Hành vi này hữu ích khi muốn phản hồi nhanh nhưng vẫn thu nhận event cuối trong burst, nhưng phải kiểm thử:

1. Burst chỉ có một event: không nên tự tạo một bản sao thứ hai vô nghĩa.
2. Burst nhiều event: có leading và trailing tương ứng.
3. Event đến ngay tại ranh giới cửa sổ: không được đoán theo trực giác khi scheduler ordering cùng frame.
4. Consumer unsubscribe trước thời điểm trailing: pending trailing không được xuất hiện sau unsubscribe.

Một số tình huống như **autosave** vẫn không phù hợp dùng `throttleTime` để bỏ command; việc “ít request hơn” không tự chứng minh “mọi thay đổi cần lưu đã được xử lý”.

```ts
it('leading + trailing không phát trùng khi burst chỉ có một event', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const single$ = hot('-a--------|', { a: 'A' });
    const burst$ = hot('-a-b-------|', {
      a: 'A',
      b: 'B'
    });
    const config = { leading: true, trailing: true };

    expectObservable(single$.pipe(
      throttleTime(4, scheduler, config)
    )).toBe('-a--------|', { a: 'A' });

    expectObservable(burst$.pipe(
      throttleTime(4, scheduler, config)
    )).toBe('-a---b-----|', { a: 'A', b: 'B' });
  });
});
```

Đoạn `it` là một test độc lập, có thể đặt trong `throttle.spec.ts` của mục 6.1 (đã import `TestScheduler` và `throttleTime`). Với một event A duy nhất, leading phát A rồi không tạo thêm trailing A; với A/B trong cùng cửa sổ, leading A và trailing B đều được phát.

### 6.4. Throttle UI event không tương đương giới hạn HTTP concurrency

`throttleTime` bỏ/gom **outer events**; nó không giới hạn số inner HTTP đang active nếu mỗi event được `mergeMap` vào request lâu dài. Nếu mỗi 200 ms có một click được phát nhưng GET mất 2 giây, vẫn có thể có nhiều requests đồng thời.

Để giới hạn số requests active, dùng **`mergeMap(project, concurrency)`** hoặc cơ chế queue/owner phù hợp. Để chống double-submit của **một tác vụ** mà chỉ nhận click đầu khi đang chạy, có thể cân nhắc **`exhaustMap`**, nhưng phải chấp nhận click thứ hai bị bỏ. Những chính sách đó không thể thay thế chỉ bằng một giá trị `throttleTime(200)`.

## 7. `timeout`: kiểm tra deadline và chuyển trạng thái

`timeout` theo dõi khoảng thời gian source không đáp ứng đúng chính sách:

- `timeout({first:5000})`: deadline cho **notification đầu tiên** tính từ khi subscribe.
- `timeout({each:1000})`: giới hạn khoảng chờ giữa các **notifications liên tiếp**; khi không chỉ định `first`, deadline `each` cũng có thể áp dụng trước notification đầu.
- `timeout({with:() => fallback$})`: thay error bằng **Observable dự phòng** khi timeout.
- Không có `with`: toán tử phát `TimeoutError` khi vượt deadline.

Với **HttpClient.get** thông thường chỉ phát một response rồi complete, `first` rất trực quan. Với WebSocket/stream nhiều next, `each` là cách kiểm tra **khoảng im lặng** giữa các emissions. `timeout` không phải scheduler định kỳ để tự gửi yêu cầu mới.

### 7.1. Test timeout lần phát đầu và fallback

```text
Source cold: -------a|      (a ở frame 7)
first: 5                  (deadline frame 5)
Output     : -----(f|)   (fallback tại frame 5)
Subscription source: ^----! (hủy ở frame 5)
```

```ts
// timeout.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { of, timeout } from 'rxjs';

it('first timeout dùng fallback và unsubscribe nguồn chậm', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('-------a|', { a: 'late' });

    const result$ = source$.pipe(
      timeout({
        first: 5,
        with: () => of('fallback'),
        scheduler
      })
    );

    expectObservable(result$).toBe('-----(f|)', {
      f: 'fallback'
    });
    expectSubscriptions(source$.subscriptions).toBe('^----!');
  });
});
```

Test không chỉ chứng minh fallback phát đúng lúc mà còn chứng minh **source đã bị unsubscribe trước khi giá trị chậm phát**.

### 7.2. Test `each`: có dữ liệu đầu nhưng im lặng quá lâu

```text
Source cold: -a----b---|
                ▲
                b tới frame 6
each=3: sau a ở frame 1 → deadline frame 4
Output:      -a--(t|)
```

```ts
it('each timeout khi khoảng cách giữa hai next vượt hạn', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('-a----b---|', {
      a: 'A',
      b: 'B'
    });

    const result$ = source$.pipe(
      timeout({
        each: 3,
        with: () => of('T'),
        scheduler
      })
    );

    expectObservable(result$).toBe(
      '-a--(t|)',
      { a: 'A', t: 'T' }
    );
    expectSubscriptions(source$.subscriptions).toBe('^---!');
  });
});
```

Ở đây nguồn **đã phát A**, nhưng khoảng im lặng sau A vẫn gây timeout; phép kiểm thử `first` đơn thuần sẽ không phát hiện lỗi này.

### 7.3. Kiểm tra đúng loại `TimeoutError`

```ts
import {
  TimeoutError, catchError, of, timeout
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('timeout không fallback phát TimeoutError', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const slow$ = cold('------a|', { a: 'late' });

    const result$ = slow$.pipe(
      timeout({ first: 3, scheduler }),
      catchError((error: unknown) => of(
        error instanceof TimeoutError ? 'timeout' : 'other'
      ))
    );

    expectObservable(result$).toBe(
      '---(t|)',
      { t: 'timeout' }
    );
  });
});
```

Thay vì so equality của một `TimeoutError` object mới được tạo, test biến loại lỗi thành chuỗi plain để assert semantics. Trong ứng dụng, error handling có thể phân biệt `TimeoutError` với HTTP 404/500, nhưng không được nhầm **timeout phía client** thành bằng chứng server không xử lý.

### 7.4. Test thành công sát deadline

Nên có hai tests độc lập:

- Response phát **trước deadline** ⇒ không timeout; các emissions/complete đúng.
- Response phát **sau deadline** ⇒ timeout/fallback và unsubscribe nguồn.

Khi response và deadline được lên lịch **đúng cùng một frame**, thứ tự task trên scheduler có thể quyết định bên nào thắng. Nếu yêu cầu nghiệp vụ thật sự có ranh giới chính xác tới millisecond, kiểm tra behavior theo phiên bản RxJS sử dụng, không viết một assertion biên mơ hồ rồi coi nó là quy luật chung.

### 7.5. Timeout là deadline cho client consumer, không phải backend rollback

Với request có side effect (PATCH/POST), timeout có thể xảy ra **sau khi server đã commit nhưng trước khi ACK đến**. Nếu tự retry vô điều kiện, bạn có thể tạo lệnh trùng. Khi thiết kế hệ thống có command quan trọng, cần **idempotency key, request status lookup, revision/ETag** hoặc hợp đồng backend khác; test RxJS chỉ chứng minh lifecycle ở client.

## 8. `retry`: đăng ký lại nguồn, không chỉ “gọi callback lần nữa”

`retry` xử lý **error notification** bằng cách **subscribe lại source Observable** theo policy:

```ts
import { retry } from 'rxjs';

source$.pipe(
  retry({ count: 2 })
);
```

**`count:2` nghĩa là tối đa hai lần *thử lại* sau lần subscribe ban đầu**, tức tối đa **ba attempts** nếu cả ba đều lỗi. Đây là chỗ rất dễ viết sai test “retry hai lần nghĩa là tổng hai request”.

Với `HttpClient.get` là một cold Observable, subscribe lại thường tạo **HTTP request mới**. Với nguồn hot như một Subject, subscribe lại **không phát lại** các giá trị đã xảy ra; vì vậy test retry theo request cần dùng **cold source** hoặc `defer` để mô hình hóa một operation được tạo lại trên mỗi subscription.

### 8.1. Timeline ba attempts, hai khoảng delay

Giả sử mỗi attempt lỗi ở frame 1 tương đối với lúc subscribe, và retry chờ 2 frame:

```text
Frame:     0 1 2 3 4 5 6 7
Attempt 1: ^ #          (subscribe 0, error 1)
Delay 1:       - -
Attempt 2:       ^ #    (subscribe 3, error 4)
Delay 2:             - -
Attempt 3:             ^ # (subscribe 6, error 7)
Fallback:               f| (tại frame 7)
```

Nếu không có `catchError` sau retry, kết quả cuối là **error ở lần thử thứ ba**. Nếu `catchError` đổi lỗi cuối sang `of('failed')`, output là một value rồi complete tại frame 7.

### 8.2. Test số lần đăng ký và deadline retry

```ts
// retry.spec.ts
import { TestScheduler } from 'rxjs/testing';
import {
  catchError, of, retry, timer
} from 'rxjs';

it('count=2 tạo ba subscriptions khi cả ba attempts lỗi', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const request$ = cold('-#'); // Mỗi attempt error sau 1 frame.

    const result$ = request$.pipe(
      retry({
        count: 2,
        delay: () => timer(2, scheduler)
      }),
      catchError(() => of('failed'))
    );

    expectObservable(result$).toBe(
      '-------(f|)',
      { f: 'failed' }
    );

    expectSubscriptions(request$.subscriptions).toBe([
      '^!',       // attempt 1: frame 0..1
      '---^!',    // attempt 2: frame 3..4
      '------^!'  // attempt 3: frame 6..7
    ]);
  });
});
```

**Đây là một test thực sự cho retry**, vì nó kiểm tra cả giá trị lỗi cuối lẫn **ba lần subscribe**. Nếu code đổi nhầm thành `retry({count:1})`, subscriptions và deadline cuối sẽ khác, test phát hiện ngay.

### 8.3. Test thành công ở attempt thứ ba

```ts
import { defer, retry, timer } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('dừng retry ngay khi một attempt thành công', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });
  let attempts = 0;

  scheduler.run(({ cold, expectObservable }) => {
    const request$ = defer(() => {
      attempts += 1;
      return attempts === 3
        ? cold('-s|', { s: 'OK' })
        : cold('-#');
    });

    const result$ = request$.pipe(
      retry({
        count: 2,
        delay: () => timer(2, scheduler)
      })
    );

    expectObservable(result$).toBe(
      '-------s|',
      { s: 'OK' }
    );
  });

  expect(attempts).toBe(3);
});
```

Khi lần thứ ba thành công tại frame 7, không có attempt thứ tư. `defer` được dùng để mô phỏng một **cold operation** thay đổi kết quả theo số lần subscribe; đây là cách rõ ràng hơn việc kỳ vọng một hot `Subject` tự phát lại error.

### 8.4. Test backoff tăng theo retryCount

`retry` hỗ trợ cấu hình delay phụ thuộc số lần đã retry; trong callback `delay: (error, retryCount)`, `retryCount` bắt đầu từ **1** cho lần retry đầu:

```ts
import { retry, timer, catchError, of } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('retry có backoff 2 rồi 4 frame', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('-#');
    const result$ = source$.pipe(
      retry({
        count: 2,
        delay: (_error, retryCount) =>
          timer(2 ** retryCount, scheduler)
      }),
      catchError(() => of('failed'))
    );

    // Error frame 1 → delay 2 → subscribe frame 3.
    // Error frame 4 → delay 4 → subscribe frame 8.
    // Error frame 9 → kết thúc retry, phát fallback.
    expectObservable(result$).toBe(
      '---------(f|)',
      { f: 'failed' }
    );

    expectSubscriptions(source$.subscriptions).toBe([
      '^!',
      '---^!',
      '--------^!'
    ]);
  });
});
```

**Backoff không tự đảm bảo tính đúng nghiệp vụ.** Retry quá nhiều hoặc vô hạn có thể gây quá tải server, chiếm slot của `concatMap/exhaustMap` hoặc tạo nhiều lần gửi command. Cần giới hạn attempts, chọn mã lỗi được retry và cân nhắc jitter/rate-limit trong môi trường có nhiều client.

## 9. Kiểm thử retry theo loại lỗi

Không phải HTTP error nào cũng nên retry:

| Trạng thái | Thông thường | Lý do |
| --- | --- | --- |
| Mất kết nối/`status=0` | Có thể retry **GET**, tùy policy | Có thể là lỗi mạng tạm thời; không chứng minh server chưa nhận POST. |
| `408 Request Timeout` | Có thể retry theo API contract | Cần xét idempotency và tải server. |
| `429 Too Many Requests` | Có thể sau `Retry-After`/rate-limit policy | Retry lập tức làm tình trạng xấu hơn. |
| `502/503/504` | Thường có thể retry GET giới hạn | Lỗi gateway/backend tạm thời. |
| `404` | Thường không retry | Resource không tồn tại theo hợp đồng. |
| `400/422` | Thường không retry cùng payload | Cần sửa dữ liệu đầu vào. |
| `401/403` | Thường không retry vô hạn | Cần authentication/authorization flow riêng. |
| `409/412` | Không tự retry mù | Cần resolve conflict/revision trước. |

### 9.1. Hàm lựa chọn lỗi có thể retry

```ts
// retry-policy.ts
import { HttpErrorResponse } from '@angular/common/http';

export function isTransientGetFailure(
  error: unknown
): boolean {
  return error instanceof HttpErrorResponse &&
    [0, 408, 429, 502, 503, 504].includes(error.status);
}
```

Đây chỉ là **policy minh họa cho GET**; production phải xét server contract, user experience, số concurrent clients, `Retry-After` và việc có cache/ETag. Với POST/PATCH có side effect, không tự áp dụng bảng này trước khi có idempotency/ACK bảo đảm an toàn.

### 9.2. Code GET retry có giới hạn

```ts
// catalog-retry.service.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient, HttpErrorResponse
} from '@angular/common/http';
import {
  Observable, retry, throwError, timer
} from 'rxjs';
import { isTransientGetFailure } from './retry-policy';

export interface CatalogItem {
  readonly id: string;
  readonly name: string;
}

@Injectable({ providedIn: 'root' })
export class CatalogRetryService {
  private readonly http = inject(HttpClient);

  load(): Observable<readonly CatalogItem[]> {
    return this.http.get<readonly CatalogItem[]>(
      '/api/catalog/items'
    ).pipe(
      retry({
        count: 2,
        delay: (error: unknown, retryCount: number) => {
          if (!isTransientGetFailure(error)) {
            return throwError(() => error);
          }
          const delayMs = Math.min(
            200 * 2 ** (retryCount - 1),
            2_000
          );
          return timer(delayMs);
        }
      })
    );
  }
}
```

Method `load()` trả Observable mà **component/store sẽ sở hữu subscription**; service không tự subscribe trong constructor. `HttpClient` cold nên mỗi attempt của `retry` có thể tạo request mới. Hàm này **chưa** validate DTO runtime; nếu dữ liệu dùng cho hệ thống quan trọng, parse `unknown` trước khi đưa vào Store và quyết định lỗi schema là transient hay permanent.

### 9.3. Test policy lỗi không được retry

```ts
import {
  HttpErrorResponse
} from '@angular/common/http';
import { isTransientGetFailure } from './retry-policy';

describe('GET retry policy', () => {
  it('chỉ chấp nhận các lỗi GET transient đã định', () => {
    const failure = (status: number) =>
      new HttpErrorResponse({
        status,
        statusText: 'Test failure'
      });

    expect(isTransientGetFailure(failure(503))).toBeTrue();
    expect(isTransientGetFailure(failure(429))).toBeTrue();
    expect(isTransientGetFailure(failure(422))).toBeFalse();
    expect(isTransientGetFailure(failure(404))).toBeFalse();
    expect(isTransientGetFailure(new Error('Parser error')))
      .toBeFalse();
  });
});
```

Test pure policy chỉ chứng minh **mã lỗi nào được coi transient**; chưa chứng minh thật sự có **ba requests với delay 200/400 ms**. Điều đó cần test tích hợp HTTP với virtual clock (mục 14).

### 9.4. `catchError` đặt ở đâu so với `retry`?

```ts
// ĐÚNG: retry trước, sau khi hết attempts mới map lỗi cuối.
http.get('/api/catalog/items').pipe(
  retry({ count: 2 }),
  catchError(() => of([]))
);

// KHÁC NGHĨA: catchError chuyển error thành dữ liệu rồi complete;
// retry ở sau không còn thấy error để retry.
http.get('/api/catalog/items').pipe(
  catchError(() => of([])),
  retry({ count: 2 })
);
```

Code là fragments cần `http` cùng imports `retry/catchError/of` từ `rxjs`. Đừng đặt fallback `of([])` quá sớm rồi nhầm nó với một request đã thành công thực sự: UI nên biết đó là **lỗi tải**, không phải “danh sách hợp lệ nhưng rỗng”.

## 10. Hủy trong thời gian chờ retry

Sau một GET thất bại, `retry` có thể đang đợi `timer(delay)` trước khi subscribe lại nguồn. Nếu người dùng đóng màn hình hoặc bắt đầu query mới, **không được tạo GET cũ** sau khi owner đã không còn quan tâm.

### 10.1. Marble test: unsubscribe trước thời hạn retry

```ts
// retry-cancel.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { retry, timer } from 'rxjs';

it('unsubscribe trước delay làm cancel retry đang chờ', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('-#'); // Lỗi ở frame 1.
    const result$ = source$.pipe(
      retry({
        count: 2,
        delay: () => timer(5, scheduler)
      })
    );

    // Consumer hủy frame 4, retry đầu dự kiến frame 6.
    expectObservable(result$, '^---!').toBe('----');
    expectSubscriptions(source$.subscriptions).toBe('^!');
  });
});
```

Nếu test này vô tình cho thấy một subscription ở frame 6, pipeline đã vi phạm policy **không retry sau khi consumer unsubscribe**. Đây là lý do cần assert **subscriptions**, không chỉ không có dữ liệu mới.

### 10.2. Retry timer là một resource có owner

Với Angular, nguồn `HttpClient` cùng `retry` được subscribe bởi component, `AsyncPipe`, NgRx Effect hoặc ComponentStore/SignalStore. Khi owner unsubscribe:

- Request hiện hành có thể bị hủy ở client.
- Timer đang chờ retry được dọn theo subscription.
- Không có attempt mới từ pipeline đó.

**Nhưng:** nếu code tạo một `subscribe` thủ công ở root service và không teardown, việc destroy component không tự cancel timer. Cần kiểm tra chính xác **subscription owner**, không chỉ việc template đã biến mất.

## 11. Thứ tự `timeout` và `retry` thay đổi hợp đồng

Đây là điểm đặc biệt quan trọng khi kiểm thử HTTP chịu tải:

### 11.1. Deadline cho từng attempt

```ts
http.get('/api/catalog/items').pipe(
  timeout({ first: 500 }),
  retry({
    count: 2,
    delay: () => timer(100)
  })
);
```

Ở cấu trúc này, **`timeout` nằm trong source được retry**, nên mỗi subscription mới có **deadline 500 ms riêng**. Ba attempts có thể tiêu tốn khoảng 3 × 500 ms + hai lần chờ 100 ms nếu từng attempt đều timeout (không tính overhead). Đây là một **giới hạn cho từng request**, không phải tổng deadline cho toàn bộ workflow.

### 11.2. Deadline cho toàn bộ chuỗi retry

```ts
http.get('/api/catalog/items').pipe(
  retry({
    count: 2,
    delay: () => timer(100)
  }),
  timeout({ first: 500 })
);
```

Ở đây `timeout({first:500})` đo thời gian đến **notification đầu tiên của chuỗi đã retry**, nên với GET một response, nó hoạt động như **ngân sách chờ kết quả thành công đầu tiên**. Nếu hết 500 ms trước khi có `next`, timeout unsubscribe toàn bộ retry chain kể cả request/timer đang active.

**Giới hạn diễn giải:** `first` chỉ đo đến emission đầu tiên; nếu stream phát nhiều giá trị rồi tiếp tục rất lâu, nó **không** là tổng deadline cho toàn bộ quá trình. Với long-lived streams, cần policy thời gian khác.

### 11.3. Deadline lồng nhau

Có thể kết hợp:

```ts
http.get('/api/catalog/items').pipe(
  timeout({ first: 300 }), // Mỗi HTTP attempt tối đa 300ms.
  retry({
    count: 2,
    delay: () => timer(100)
  }),
  timeout({ first: 800 })  // Cả chuỗi chờ next đầu tiên ≤ 800ms.
);
```

Giả sử mỗi attempt mất hết 300 ms, retry chờ 100 ms, thì attempt thứ ba chưa kịp đạt deadline 300 ms trước mốc 800 ms toàn cục. Test cần chứng minh **outer timeout thắng** và mọi subscriptions/timers phía trong bị cancel. Không giả định backoff và outer deadline độc lập.

### 11.4. Retry cả `TimeoutError` hay chỉ HTTP status?

Khi `timeout` nằm trước `retry`, một request quá chậm phát `TimeoutError` vào retry policy. Hàm `isTransientGetFailure` ở mục 9 chỉ nhận `HttpErrorResponse` nên **không retry `TimeoutError`** trừ khi policy mở rộng có chủ đích.

Nếu muốn retry timeout khi GET idempotent:

```ts
import { TimeoutError } from 'rxjs';

function mayRetryGet(error: unknown): boolean {
  return error instanceof TimeoutError ||
    isTransientGetFailure(error);
}
```

Phân biệt **timeout ở client** với **HTTP 408**: một cái là error do RxJS tạo, một cái là HTTP response từ backend/gateway. Chúng có thể cần chiến lược retry khác nhau.

## 12. Tạo ví dụ Angular: tìm kiếm có debounce và hủy GET cũ

Sau khi test toán tử thuần, ta cần xác minh **pipeline thật của Angular** tạo GET vào đúng thời điểm và kết quả hiển thị không bị request cũ ghi đè.

### 12.1. API service chỉ sở hữu cách gọi HTTP

```ts
// search-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface SearchItem {
  readonly id: string;
  readonly name: string;
}

@Injectable({ providedIn: 'root' })
export class SearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly SearchItem[]> {
    return this.http.get<readonly SearchItem[]>(
      '/api/search',
      { params: { q: query } }
    );
  }
}
```

Service này **không tự subscribe**; nơi gọi quyết định lifetime. `get<readonly SearchItem[]>` chỉ mô tả kiểu TypeScript; trong production, thêm schema validation khi response có thể bị sai định dạng.

### 12.2. Controller với Signals + RxJS

```ts
// search-controller.service.ts
import {
  DestroyRef, Injectable, inject, signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, debounceTime, distinctUntilChanged,
  map, of, switchMap, tap
} from 'rxjs';
import { SearchApi, SearchItem } from './search-api.service';

export interface SearchVm {
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly query: string;
  readonly items: readonly SearchItem[];
  readonly error: string | null;
}

type SearchResult =
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly items: readonly SearchItem[];
    }
  | { readonly kind: 'error'; readonly query: string };

@Injectable()
export class SearchController {
  private readonly api = inject(SearchApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly input$ = new Subject<string>();

  readonly vm = signal<SearchVm>({
    status: 'idle',
    query: '',
    items: [],
    error: null
  });

  constructor() {
    this.input$.pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      debounceTime(250),
      tap(query => {
        this.vm.update(current => ({
          ...current,
          query,
          status: 'loading',
          error: null
        }));
      }),
      switchMap(query =>
        (query === ''
          ? of([] as readonly SearchItem[])
          : this.api.search(query)
        ).pipe(
          map((items): SearchResult => ({
            kind: 'success', query, items
          })),
          catchError(() => of<SearchResult>({
            kind: 'error', query
          }))
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(result => {
      if (result.kind === 'success') {
        this.vm.set({
          status: 'success',
          query: result.query,
          items: result.items,
          error: null
        });
      } else {
        this.vm.update(current => ({
          ...current,
          status: 'error',
          query: result.query,
          error: 'Không tải được kết quả'
          // Giữ items cũ theo policy; UI cần gắn nhãn stale.
        }));
      }
    });
  }

  changeText(text: string): void {
    this.input$.next(text);
  }
}
```

**Ownership:** `SearchController` sẽ được cung cấp trong `providers` của màn hình. `takeUntilDestroyed` dọn pipeline khi injector của controller bị hủy. Controller sử dụng **Signals** làm read model và **RxJS** để điều phối timing và HTTP; không thêm một `BehaviorSubject` chứa bản sao writable của `vm`.

**Giới hạn UX cố ý:** Vì `debounceTime` nằm **trước `switchMap`**, GET A có thể còn active trong 250 ms sau khi người dùng nhập B. Đồng thời `vm.query` chưa đổi cho tới sau debounce. Nếu sản phẩm muốn phản ánh draft query và hủy A lập tức, dùng phương án mục 5.2 và thêm một draft Signal.

### 12.3. Component owner dùng controller

```ts
// search-page.component.ts
import { Component, inject } from '@angular/core';
import { SearchController } from './search-controller.service';

@Component({
  selector: 'app-search-page',
  standalone: true,
  providers: [SearchController],
  template: `
    <label>
      Tìm sản phẩm
      <input
        type="search"
        (input)="onInput($event)"
      />
    </label>

    @if (search.vm().status === 'loading') {
      <p role="status">Đang tải...</p>
    }
    @if (search.vm().status === 'error') {
      <p role="alert">{{ search.vm().error }}</p>
    }
    @for (item of search.vm().items; track item.id) {
      <p>{{ item.name }}</p>
    }
  `
})
export class SearchPageComponent {
  readonly search = inject(SearchController);

  onInput(event: Event): void {
    this.search.changeText(
      (event.target as HTMLInputElement).value
    );
  }
}
```

Component không cần một subscription riêng cho mỗi keystroke. Đối với UX production, có thể phân biệt **đang nhập**, **đang chờ debounce**, **đang tải**, **kết quả của query nào** và **lỗi**; ví dụ tập trung vào hợp đồng time-based test.

## 13. `fakeAsync` + `tick`: kiểm tra debounce trong Angular

Trong Angular test có Zone.js/fakeAsync support, `fakeAsync` điều khiển các timers được Zone theo dõi, còn `tick(ms)` tiến thời gian ảo. Đối với `debounceTime` sử dụng `asyncScheduler` mặc định, cách này thường phù hợp trong Angular TestBed.

### 13.1. Test không có HTTP trước deadline

```ts
// search-controller.spec.ts
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { SearchController } from './search-controller.service';

describe('SearchController: debounce + latest-only GET', () => {
  let controller: SearchController;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        SearchController,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    controller = TestBed.inject(SearchController);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('chỉ tạo GET sau 250ms im lặng', fakeAsync(() => {
    controller.changeText(' a ');
    tick(100);
    controller.changeText(' ab ');
    tick(249);

    http.expectNone(req => req.url === '/api/search');
    expect(controller.vm().status).toBe('idle');

    tick(1);
    const request = http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/search' &&
      req.params.get('q') === 'ab'
    );

    expect(controller.vm().status).toBe('loading');
    request.flush([{ id: 'p-2', name: 'Bàn' }]);
    expect(controller.vm().status).toBe('success');
    expect(controller.vm().items.map(item => item.id))
      .toEqual(['p-2']);
  }));
});
```

Mốc cần đọc chính xác: input A ở t=0, input B ở t=100; deadline của B là t=350. Sau `tick(249)` tính từ t=100, đồng hồ ở t=349, **chưa có GET**. Sau `tick(1)` đến t=350, GET B mới xuất hiện.

### 13.2. Test cancellation xảy ra khi B đi qua debounce

```ts
it('GET A bị hủy khi query B qua debounce', fakeAsync(() => {
  controller.changeText('a');
  tick(250);
  const first = http.expectOne(req =>
    req.url === '/api/search' &&
    req.params.get('q') === 'a'
  );

  controller.changeText('ab');
  tick(249);

  // B đang chờ debounce; A chưa bị switchMap hủy.
  expect(first.cancelled).toBeFalse();
  http.expectNone(req =>
    req.url === '/api/search' &&
    req.params.get('q') === 'ab'
  );

  tick(1);
  expect(first.cancelled).toBeTrue();

  const second = http.expectOne(req =>
    req.url === '/api/search' &&
    req.params.get('q') === 'ab'
  );
  second.flush([
    { id: 'p-new', name: 'Kết quả query mới' }
  ]);

  expect(controller.vm().query).toBe('ab');
  expect(controller.vm().items.map(item => item.id))
    .toEqual(['p-new']);
}));
```

Test này chứng minh **cả hai thời điểm**: trước khi hết debounce, A vẫn active; sau deadline, B làm `switchMap` unsubscribe A. Nếu chỉ test dữ liệu cuối, bạn sẽ không nhìn thấy cửa sổ 250 ms này.

### 13.3. Khi không nên dùng `fakeAsync`

Không phải mọi source async đều được Zone fake clock kiểm soát: API dùng native scheduler bên ngoài Zone, custom schedulers, web worker hoặc nguồn mạng thật có thể cần cách test khác. `fakeAsync` không tự phát HTTP response; **vẫn phải `flush` qua HttpTestingController**.

Với operator thuần và timeline phức tạp, `TestScheduler.run` thường gọn và độc lập Angular hơn. Đừng trộn `TestScheduler` và `fakeAsync` vô tội vạ trong cùng một test nếu không cần; chúng là **hai cơ chế đồng hồ ảo khác nhau**.

## 14. Kiểm thử HTTP timeout và retry bằng đồng hồ ảo

Ta tạo một service riêng để xem rõ **request HTTP thật ở cấp client** và lịch timer:

### 14.1. Service có timeout và retry dễ quan sát

```ts
// load-policy.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Observable, retry, timeout, timer
} from 'rxjs';

export interface StatusReply {
  readonly value: string;
}

@Injectable()
export class LoadPolicyService {
  private readonly http = inject(HttpClient);

  loadWithTimeout(): Observable<StatusReply> {
    return this.http.get<StatusReply>('/api/status').pipe(
      timeout({ first: 500 })
    );
  }

  loadWithRetry(): Observable<StatusReply> {
    return this.http.get<StatusReply>('/api/retry-demo').pipe(
      retry({
        count: 2,
        delay: () => timer(100)
      })
    );
  }
}
```

`loadWithRetry` ở đây cố tình retry **mọi error** trong demo để có thể kiểm tra timing. Production nên dùng **lỗi transient policy** ở mục 9, giới hạn tổng thời gian và cân nhắc rate-limit.

### 14.2. Test setup tích hợp

```ts
// load-policy.spec.ts
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TimeoutError } from 'rxjs';
import { LoadPolicyService } from './load-policy.service';

describe('LoadPolicyService: timeout & retry with fake time', () => {
  let service: LoadPolicyService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        LoadPolicyService,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    service = TestBed.inject(LoadPolicyService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('timeout ở 500ms unsubscribe GET chậm', fakeAsync(() => {
    let capturedError: unknown;
    service.loadWithTimeout().subscribe({
      error: error => { capturedError = error; }
    });

    const request = http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/status'
    );
    tick(499);
    expect(capturedError).toBeUndefined();
    expect(request.cancelled).toBeFalse();

    tick(1);
    expect(capturedError instanceof TimeoutError).toBeTrue();
    expect(request.cancelled).toBeTrue();
    // Request đã cancel: không gọi request.flush(...).
  }));
});
```

`tick(499)` chứng minh chưa vượt deadline, `tick(1)` chứng minh timeout xảy ra ở mốc 500 ms. `request.cancelled` xác nhận consumer HTTP đã hủy ở client, không chứng minh server không nhận GET.

### 14.3. Test retry đúng số HTTP requests và khoảng chờ

```ts
it('retry GET sau 100ms, tối đa ba attempts', fakeAsync(() => {
  let result: string | null = null;
  service.loadWithRetry().subscribe({
    next: response => { result = response.value; }
  });

  const first = http.expectOne('/api/retry-demo');
  first.flush('Transient error #1', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  tick(99);
  http.expectNone('/api/retry-demo');
  tick(1);

  const second = http.expectOne('/api/retry-demo');
  second.flush('Transient error #2', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  tick(99);
  http.expectNone('/api/retry-demo');
  tick(1);

  const third = http.expectOne('/api/retry-demo');
  third.flush({ value: 'OK' });

  expect(result).toBe('OK');
  // Không có attempt thứ tư sau success.
  http.expectNone('/api/retry-demo');
}));
```

Điểm quan trọng là **mỗi lần `expectOne` bắt một HTTP attempt riêng**. Một test chỉ kiểm tra result='OK' sẽ không phát hiện code retry ba hay ba mươi lần trước đó.

### 14.4. Test hết attempts rồi phát lỗi cuối

```ts
it('sau ba lỗi thì không retry lần thứ tư', fakeAsync(() => {
  let finalStatus: number | null = null;
  service.loadWithRetry().subscribe({
    error: error => { finalStatus = error.status; }
  });

  for (let attempt = 1; attempt <= 3; attempt += 1) {
    http.expectOne('/api/retry-demo').flush('Unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });
    if (attempt < 3) {
      tick(100);
    }
  }

  expect(finalStatus).toBe(503);
  tick(500);
  http.expectNone('/api/retry-demo');
}));
```

Một lỗi ở attempt thứ ba phải đi ra subscriber **ngay ở lần lỗi cuối** vì `count:2` đã dùng hết retry budget. `tick(500)` tiếp đó chứng minh không còn timer vô tình tạo attempt thứ tư.

### 14.5. Test hủy trong lúc đang chờ retry

```ts
it('unsubscribe trong retry delay không tạo request mới', fakeAsync(() => {
  const subscription = service.loadWithRetry().subscribe({
    next: () => fail('Không mong có response')
  });

  http.expectOne('/api/retry-demo').flush('Temporary error', {
    status: 503,
    statusText: 'Service Unavailable'
  });
  // Retry đầu đang chờ 100ms.
  subscription.unsubscribe();

  tick(200);
  http.expectNone('/api/retry-demo');
}));
```

Test này quan trọng trong Angular khi user **đổi query, logout, chuyển route hoặc đóng dialog**: một retry timer cũ không được khởi tạo GET của owner đã kết thúc.

### 14.6. Thứ tự provider trong TestBed

Khi dùng standalone HTTP providers, khai báo:

```ts
providers: [
  provideHttpClient(),
  provideHttpClientTesting()
]
```

theo thứ tự này để HTTP testing backend thay backend của HTTP client. Đừng chỉ mock `HttpClient.get` bằng một spy nếu mục tiêu test là xác nhận **request URL, cancellation và retry tạo HTTP request mới**; với test đó, `HttpTestingController` chính xác hơn.

## 15. Test vòng đời Angular: hủy debounce timer và HTTP khi component đóng

Trong `SearchController`, `takeUntilDestroyed(this.destroyRef)` gắn subscription với injector **sở hữu controller**. Nếu controller được provide ở component, khi component bị hủy:

- Một debounce timer chưa hết hạn **không tạo GET sau destroy**.
- Một GET đã phát nhưng chưa trả **được unsubscribe** ở client.
- Callback subscribe không còn cập nhật `vm` của màn hình cũ.

### 15.1. Host component sở hữu controller

```ts
// search-lifecycle.spec.ts
import { Component } from '@angular/core';
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { SearchController } from './search-controller.service';

@Component({
  standalone: true,
  template: '',
  providers: [SearchController]
})
class SearchOwnerComponent {}

describe('SearchController lifetime', () => {
  it('destroy trước debounce không sinh GET', fakeAsync(() => {
    TestBed.configureTestingModule({
      imports: [SearchOwnerComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    const fixture = TestBed.createComponent(SearchOwnerComponent);
    const controller =
      fixture.debugElement.injector.get(SearchController);
    const http = TestBed.inject(HttpTestingController);

    controller.changeText('angular');
    tick(100); // Chưa đủ 250ms.
    fixture.destroy();

    tick(1_000);
    http.expectNone('/api/search');
    http.verify();
  }));

  it('destroy khi GET active làm request.cancelled=true', fakeAsync(() => {
    TestBed.configureTestingModule({
      imports: [SearchOwnerComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    const fixture = TestBed.createComponent(SearchOwnerComponent);
    const controller =
      fixture.debugElement.injector.get(SearchController);
    const http = TestBed.inject(HttpTestingController);

    controller.changeText('angular');
    tick(250);
    const request = http.expectOne(req =>
      req.url === '/api/search' &&
      req.params.get('q') === 'angular'
    );
    expect(request.cancelled).toBeFalse();

    fixture.destroy();

    expect(request.cancelled).toBeTrue();
    http.verify({ ignoreCancelled: true });
  }));
});
```

**Đây là teardown của component-scoped controller**, không phải root service. Nếu `SearchController` được provide ở root và màn hình chỉ inject nó, hủy fixture **không tự destroy root injector**; test cần chọn owner đúng với nghiệp vụ.

### 15.2. Vì sao `finalize` vẫn chạy khi cancel?

`finalize` chạy khi inner complete, error hoặc unsubscribe. Vì vậy khi kiểm tra telemetry hoặc cập nhật trạng thái:

```ts
http.get('/api/search').pipe(
  finalize(() => {
    // Cleanup/metrics, không gắn nhãn "HTTP success".
  })
);
```

Nếu gọi `setStatus('success')` trong `finalize`, việc người dùng đổi query hoặc rời route có thể làm UI **báo thành công giả**. Phải xác định success từ response đã nhận và được kiểm tra key/scope đúng; error từ nhánh lỗi; cancel là một trạng thái khác nếu UI cần thể hiện.

## 16. Kết hợp time-based operators với NgRx state

NgRx Store, ComponentStore và SignalStore đều có thể **nhận result từ một Observable**, nhưng ownership và API khác nhau:

| Nơi điều phối | Nguồn sự kiện | Nơi lưu state | Điểm cần test |
| --- | --- | --- | --- |
| NgRx Effects | `Actions` | Reducer/NgRx Store | Action request/result, inner error isolation, request key. |
| ComponentStore | `this.effect` input | `updater/patchState` | Query/refresh/cancel cùng owner, teardown component. |
| SignalStore | `rxMethod` input | `patchState/withState` | Input timing, Signals dẫn xuất, owner injector. |
| Component + RxJS | DOM/Form/Signal bridge | Local Signals/Form | `takeUntilDestroyed`, draft vs applied query, template. |

### 16.1. NgRx Effect: debounce input trước khi dispatch search GET

Ví dụ một Effect minh họa cấu trúc logic:

```ts
// search.effects.ts — fragments giả định action creators đã khai báo.
readonly search$ = createEffect(() => this.actions$.pipe(
  ofType(searchTextChanged),
  debounceTime(300),
  map(({ query }) => query.trim()),
  distinctUntilChanged(),
  switchMap(query => this.api.search(query).pipe(
    map(items => searchSucceeded({ query, items })),
    catchError(() => of(searchFailed({ query })))
  ))
));
```

Đây là **fragment của Effect**, không phải file độc lập: cần imports từ `@ngrx/effects`, `rxjs` và action creators typed. Khi source có nhiều search boxes độc lập cùng đi vào Effect **toàn cục**, `switchMap` này có thể làm box B hủy request của box A. Cần phân scope/owner theo `searchScopeId` nếu nghiệp vụ yêu cầu hai luồng độc lập.

### 16.2. Test hành vi bằng action và HTTP, không chỉ kiểm tra reducer

Đối với Effect trên, test nên phát hai actions:

```text
SearchTextChanged("a")  ─┐
                         ├─ trong 300ms
SearchTextChanged("ab") ─┘
       │
       ▼
Chỉ một GET q=ab khi deadline qua
       │
       ▼
SearchSucceeded(query="ab", items=...)
```

Có thể dùng `provideMockActions` và `TestScheduler` để kiểm tra output action, hoặc integration `TestBed/HttpTestingController` với time control. Chọn cấp test theo mục tiêu, không tự tạo một `setTimeout` thật trong Effect rồi chờ test.

### 16.3. `retry`/`timeout` và action lifecycle

Khi request được retry:

- **Requested** phát khi user muốn thực hiện GET.
- **Loading/Started** có thể được reducer bật ngay.
- **Retrying** là trạng thái tùy chọn: nếu UI muốn hiển thị attempt, cần event/telemetry có contract, không suy từ `loading`.
- **Succeeded** chỉ phát khi có response hợp lệ.
- **Failed** phát sau khi retry budget đã hết hoặc gặp lỗi permanent.
- **Cancelled** không đồng nghĩa Failed hoặc Succeeded nếu consumer chuyển query/rời scope.

Một Effect catch lỗi **trước retry** rồi phát Failed ngay trong attempt đầu sẽ làm UI nhận failure dù pipeline sau đó vẫn đang thử, hoặc ngăn retry luôn nếu catch đổi error thành emission. Hãy kiểm tra vị trí operator và thời điểm result action bằng test.

### 16.4. Signals và computed không thay thế virtual-time test

Một Angular `computed(() => state().status === 'loading')` chỉ phản ánh state hiện có. Nếu pipeline `debounceTime`/`timeout`/`retry` hoạt động sai, computed vẫn sẽ tính **đúng trên state sai**. Vì thế:

- Test business read model ở lớp Signal/selector.
- Test time-based pipeline ở lớp RxJS.
- Test HTTP request/cancellation khi cần.
- Test integration để khẳng định **thời gian dẫn đến state đúng**.

Không thêm nhiều writable signals chỉ để giữ `isLoading`, `isRetrying` hoặc `results` mà không có một nguồn sự thật rõ.

## 17. Các trường hợp biên phải có trong bộ test

### 17.1. Debounce

| Case | Cần khẳng định |
| --- | --- |
| Một input, nguồn không complete | Chỉ phát sau deadline. |
| Nhiều input trong cùng cửa sổ | Chỉ phát giá trị cuối khi im lặng đủ. |
| Input cách nhau lớn hơn duration | Mỗi burst có thể tạo emission. |
| Source complete trước deadline | Pending value được flush khi complete. |
| Consumer unsubscribe trước deadline | Không emission sau unsubscribe. |
| Input B đến khi GET A active | Chính sách cancel trước hay sau debounce đã rõ. |

### 17.2. Throttle

| Case | Cần khẳng định |
| --- | --- |
| Leading-only | Phát event đầu, bỏ event tiếp theo trong cửa sổ. |
| Trailing-only | Phát giá trị cuối cửa sổ theo scheduler. |
| Cả leading/trailing | Có thể có hai emissions trong burst, không lặp vô nghĩa khi chỉ một event. |
| Unsubscribe trước trailing | Không emit trailing sau teardown. |
| Event sát ranh giới duration | Dùng test biên riêng với scheduling semantics đã xác nhận. |
| HTTP mất nhiều thời gian hơn throttle duration | Không nhầm throttle với concurrency limit. |

### 17.3. Timeout

| Case | Cần khẳng định |
| --- | --- |
| First notification trước deadline | Không timeout. |
| First notification sau deadline | `TimeoutError` hoặc fallback đúng thời gian. |
| Nguồn đã phát một lần rồi im lặng | `each` timeout nếu vượt khoảng cho phép. |
| Khi timeout | Nguồn trước bị unsubscribe. |
| Consumer hủy trước deadline | Timer timeout không phát lỗi sau teardown. |
| Có retry | Deadline tính theo attempt hay theo cả workflow đúng ý định. |

### 17.4. Retry

| Case | Cần khẳng định |
| --- | --- |
| Thành công ngay attempt đầu | Không retry. |
| Thất bại một lần rồi thành công | Có một lần đăng ký lại. |
| `count:2` và ba lỗi | Tổng ba attempts, error cuối đi ra. |
| Backoff | Mốc subscribe 2/3 đúng delay đã chọn. |
| Permanent 404/422 | Không retry theo policy. |
| Transient 503/429 | Retry có giới hạn, tôn trọng rate limit nếu có. |
| Consumer unsubscribe khi đang delay | Không attempt mới. |
| Source hot/multicast | Không giả định retry phát lại events quá khứ. |
| POST side effect | Không retry mù nếu thiếu idempotency. |

### 17.5. Test “tối thiểu nhưng có chiều sâu”

Nếu thời gian viết test hạn chế, chọn ít nhất **một test happy path, một test lỗi, một test cancellation và một test timing boundary** cho mỗi pipeline quan trọng. Test tổng số subscriptions/requests thường bắt được những lỗi mà nhiều assertions về output cuối không phát hiện.

## 18. Chẩn đoán những lỗi thường gặp

| Triệu chứng | Nguyên nhân hay gặp | Cách kiểm chứng/sửa |
| --- | --- | --- |
| Test debounce lúc pass lúc fail trên CI | Dùng timer thật và sleep ngắn. | `TestScheduler.run` hoặc `fakeAsync/tick`. |
| Debounce phát nhiều query hơn mong đợi | Không reset timer hoặc đặt debounce sai nhánh. | Marble hai input sát nhau. |
| Pending input cuối biến mất khi source complete | Nhầm completion với unsubscribe. | Test complete trước deadline. |
| Sau khi user gõ B, GET A vẫn còn active | `debounceTime` nằm trước `switchMap`. | Test t trước/sau deadline; đổi cấu trúc nếu cần cancel ngay. |
| Throttle cho kết quả khác debounce | Chọn sai toán tử theo ngữ nghĩa. | Test leading/trailing và cửa sổ. |
| Click submit lặp tạo giao dịch đôi | Throttle không thay idempotency. | Test command owner và backend idempotency. |
| Timeout xảy ra dù HTTP cuối cùng trả 200 | Deadline đã vượt khi response tới. | Test `first` và `TestRequest.cancelled`. |
| Timeout chỉ bắt request đầu mà không bắt khoảng im lặng | Dùng `first` cho multi-emission stream. | Test `each` sau first emission. |
| Retry nhiều hơn dự kiến một lần | Nhầm `count` với tổng attempts. | `expectSubscriptions` hoặc đếm GET. |
| Backoff không tăng | Tính sai `retryCount` hoặc dùng delay hằng. | Marble subscriptions ở các mốc. |
| GET 404 bị retry nhiều lần | Retry mọi error. | Bộ lọc lỗi permanent/transient. |
| GET lỗi, nhưng UI hiện danh sách rỗng như success | `catchError(() => of([]))` mà không phân loại lỗi. | Tách result action/status error. |
| Sau logout có một GET cũ được retry | Subscription owner không teardown. | Hủy giữa retry delay rồi test không request mới. |
| `HttpTestingController` thấy GET thứ hai quá sớm | Timer không được fake hoặc retry delay sai. | `tick(delay-1)` + `expectNone`, rồi `tick(1)`. |
| HTTP A canceled nhưng server vẫn có access log | Hiểu sai unsubscribe là rollback server. | Phân biệt client/backend contracts. |
| Test Scheduler trả sai một frame | Sai marble vị trí hoặc simultaneous notation. | Đếm frame và tách test boundary. |
| Test chỉ khẳng định output, request vẫn chạy dư | Không assert subscription teardown. | `expectSubscriptions` và `TestRequest.cancelled`. |
| POST timeout rồi retry tạo hai đơn | Idempotency key thay đổi hoặc không có. | Server ACK/idempotency/status lookup. |
| Angular component destroy nhưng timer còn chạy | Subscription nằm trong root owner/thủ công. | `takeUntilDestroyed`, kiểm tra injector lifetime. |
| Test dùng `fakeAsync` nhưng HTTP không trả | Chưa gọi `HttpTestingController.flush`. | Fake clock không tự giả response mạng. |

### 18.1. Những anti-pattern nên tránh

**Anti-pattern 1 — đợi thời gian thật:**

```ts
// Không nên dùng trong unit test timing:
await new Promise(resolve => setTimeout(resolve, 500));
expect(result).toEqual(expected);
```

**Anti-pattern 2 — chỉ kiểm tra kết quả cuối của retry:**

```ts
// Chưa đủ:
expect(result).toBe('OK');
// Cần thêm request count và khoảng chờ giữa attempts.
```

**Anti-pattern 3 — đánh dấu success ở finalize:**

```ts
http.get('/api/data').pipe(
  finalize(() => {
    // KHÔNG dispatch Success chỉ vì stream đã kết thúc.
  })
);
```

**Anti-pattern 4 — dùng retry vô hạn cho mọi operation:**

```ts
// Dễ gây request storm hoặc lặp command quan trọng.
http.post('/api/orders', order).pipe(
  retry()
);
```

**Anti-pattern 5 — test hủy bằng việc gán biến null:**

```ts
// Không phải Angular injector destroy:
let controller: SearchController | null = getController();
controller = null;
// Subscription trong service/injector có thể vẫn sống.
```

Các lỗi này đều bắt nguồn từ việc nhầm **giá trị**, **thời gian**, **owner subscription** và **sự kiện server đã xác nhận**.

## 19. Bài tập thực hành

Các bài tập dưới đây độc lập trừ khi một đề nói rõ dùng lại dữ kiện. **Một frame = 1 ms ảo** trong các bài marble có `TestScheduler.run`. Hãy thử giải và viết assertion trước khi mở đáp án ở mục 20.

### Bài 1 — Đọc marble cơ bản

Giải thích ý nghĩa của `-a-b-|`, `#`, `(ab)`, `^` và `!`. Vì sao `hot` và `cold` có thể cho kết quả khác nếu subscribe trễ?

### Bài 2 — Tính debounce bằng tay

Cho source:

```text
-a-b----c----|
```

Áp dụng `debounceTime(3)`. Hãy tính frame của từng output, viết expected marble và cho biết vì sao A không được phát.

### Bài 3 — Complete trước debounce deadline

Nguồn cold `-a-|`, `debounceTime(10)`. Giá trị A phát ở frame nào? Tại sao không cần đợi đến frame 11? Viết `expectObservable` phù hợp.

### Bài 4 — Unsubscribe trước deadline

Nguồn `-a------|`, `debounceTime(5)`. Consumer unsubscribe ở frame 4. Có output không? Hãy viết subscription marble và expected emissions.

### Bài 5 — Debounce trong search Angular

User nhập A ở t=0, B ở t=100, `debounceTime(250)` trước `switchMap`. GET B được tạo khi nào nếu không có input khác? Vì sao GET A đang chạy có thể chưa bị hủy tại t=100?

### Bài 6 — Thiết kế cancel ngay khi raw input đổi

Yêu cầu: **input B phải hủy GET A ngay**, nhưng GET B chỉ được gửi sau 250 ms im lặng. Đề xuất cấu trúc RxJS dùng outer `switchMap` và inner `timer`; giải thích vì sao nó khác `debounceTime → switchMap`.

### Bài 7 — Throttle leading-only

Nguồn:

```text
-a-b--c-d--e----|
```

Áp dụng `throttleTime(4, scheduler, {leading:true,trailing:false})`. Event nào được giữ, event nào bị bỏ? Viết expected marble.

### Bài 8 — Throttle trailing-only

Nguồn `-a-b-------c-----|`, duration=4, cấu hình `{leading:false,trailing:true}`. Tính frame của output và viết expected marble. Lưu ý event C nằm xa cửa sổ của burst A/B.

### Bài 9 — Một event với leading + trailing

Nguồn chỉ có một event A trong một cửa sổ. Với `{leading:true,trailing:true}`, có nên phát A hai lần? Hãy viết một marble test và giải thích semantics của trailing.

### Bài 10 — Throttle và HTTP concurrency

Mỗi click được throttle qua `throttleTime(200)` nhưng mỗi GET mất 2 giây. Có thể vẫn tồn tại nhiều GET đồng thời không? Toán tử hoặc chính sách nào thực sự giới hạn số inner subscriptions?

### Bài 11 — First timeout có fallback

Nguồn cold `-------a|`, `timeout({first:5,with:()=>of('fallback')})`. Tại frame nào fallback phát? Khi nào nguồn bị unsubscribe? Viết expected output và subscription marble.

### Bài 12 — Each timeout

Nguồn cold `-a----b---|`, `timeout({each:3})`. Nguồn đã phát A rồi thì còn có thể timeout không? Hãy tính frame timeout và giải thích sự khác biệt giữa `first` và `each`.

### Bài 13 — Phân biệt lỗi timeout

Một GET chờ quá 500 ms bị RxJS `timeout({first:500})` ngắt. Có nhất thiết nhận `HttpErrorResponse(status:408)` không? Viết cách kiểm tra `TimeoutError` trong test.

### Bài 14 — Đếm retry attempts

`retry({count:2})` trên cold source luôn lỗi. Có bao nhiêu **subscriptions tổng cộng**? Nếu test chỉ ghi “2 attempts”, đó là hiểu sai khái niệm nào?

### Bài 15 — Retry với delay hằng

Cold source `-#`; retry count=2; mỗi retry delay 2 frame. Ghi frame subscribe/error của từng attempt và expected marble khi đặt `catchError(() => of('failed'))` sau retry.

### Bài 16 — Retry thành công ở lần thứ ba

Attempt 1 và 2 lỗi sau 1 frame; attempt 3 phát `'OK'` sau 1 frame và complete frame kế tiếp; delay giữa retries là 2 frame. Tính output timeline và số subscriptions.

### Bài 17 — Backoff 2 rồi 4 frame

Cold source `-#`; `retry({count:2,delay:(_,retryCount)=>timer(2**retryCount)})`. Hãy tính frame của lỗi cuối và mô tả vì sao `retryCount` phải được hiểu là 1-based.

### Bài 18 — Không retry lỗi permanent

GET trả HTTP 422 rồi HTTP 503 ở một tình huống khác. Với policy `isTransientGetFailure` của bài, request nào được retry? Vì sao không nên retry 422 cùng payload?

### Bài 19 — Hủy khi chờ retry

Source lỗi frame 1 và dự kiến retry sau 5 frame. Consumer unsubscribe ở frame 4. Có attempt thứ hai không? Viết test `expectSubscriptions`.

### Bài 20 — Thứ tự timeout và retry

So sánh:

```ts
// A
http.get('/api/data').pipe(
  timeout({ first: 500 }),
  retry({ count: 2, delay: () => timer(100) })
);

// B
http.get('/api/data').pipe(
  retry({ count: 2, delay: () => timer(100) }),
  timeout({ first: 500 })
);
```

Với GET một emission, A và B giới hạn thời gian theo phạm vi nào? Cấu trúc nào có thể tồn tại quá 500 ms trước khi kết thúc toàn bộ?

### Bài 21 — Test HTTP retry bằng `fakeAsync`

Viết test cho `retry({count:2,delay:()=>timer(100)})`: attempt 1/2 trả 503, attempt 3 trả 200. Cần gọi `tick` ở các mốc nào và kiểm tra `HttpTestingController.expectNone/expectOne` thế nào để chứng minh khoảng chờ?

### Bài 22 — Test timeout bằng HTTP testing backend

GET chưa `flush`. Dùng `fakeAsync` và `tick(499)`, `tick(1)` để chứng minh timeout ở 500 ms. Những assertion nào chứng minh error type và request cancellation? Vì sao không gọi `request.flush` sau khi canceled?

### Bài 23 — Lifecycle

Một component-scoped service dùng `takeUntilDestroyed` đang có debounce timer chưa hết hạn. Component bị destroy. Sau khi tiến đồng hồ 1.000 ms, có GET mới được tạo không? Nếu đã có GET đang active khi destroy, `TestRequest.cancelled` cần là gì?

### Bài 24 — Retry POST và tính đúng nghiệp vụ

POST tạo đơn đã được server commit nhưng client mất ACK. Một `timeout` phát lỗi, `retry(2)` gửi lại POST. Nêu rủi ro và tối thiểu ba yếu tố backend/client cần có trước khi tự retry logical operation đó.

### Bài 25 — NgRx Effect catch lỗi

Một Effect lắng nghe `searchRequested`, dùng `debounceTime(300)` rồi `switchMap(http.get)`. Nếu đặt `catchError` **ngoài `switchMap`**, điều gì có thể xảy ra sau một GET 503? Đặt catch ở đâu để lần search tiếp theo vẫn hoạt động?

### Bài 26 — Test tối thiểu theo bốn loại hợp đồng

Với một search page có debounce, latest-only HTTP, per-attempt timeout và GET retry với backoff, hãy đề xuất một ma trận test gồm ít nhất tám cases. Mỗi case phải chỉ ra **giá trị**, **timing**, **subscription/request count** hoặc **state/lifecycle** là assertion chính.

## 20. Đáp án và giải thích để tự đối chiếu

<details>
<summary>Mở gợi ý đáp án cho 26 bài tập</summary>

**Bài 1.** `-` là một frame; `a/b` là next notification; `#` là error; `(ab)` phát a,b trong **cùng frame**; `^`/`!` là mốc subscribe/unsubscribe. Cold timeline chạy lại từ mỗi lần subscribe, phù hợp test HTTP/retry. Hot timeline là nguồn sự kiện chia sẻ nên subscriber đến muộn có thể đã bỏ lỡ emission.

**Bài 2.** A frame 1 bị B frame 3 hủy deadline frame 4. B phát ở frame **6**; C frame 8 phát ở frame **11**; complete frame 13. Expected `------b----c-|`. `debounceTime` không phát a khi không đủ khoảng yên lặng.

**Bài 3.** A ở frame 1 nhưng source complete frame **3**. `debounceTime` flush pending A tại completion, expected `---(a|)`. Đây là complete thật, không phải unsubscribe.

**Bài 4.** Không output: A frame 1, deadline frame 6; consumer unsubscribe frame 4. Subscription marble `^---!`; expected emissions rỗng (ví dụ `'----'` trong test giới hạn subscription). Unsubscribe không flush pending value.

**Bài 5.** B ở t=100, deadline = **t=350** nếu im lặng đủ 250 ms. GET A đang active có thể tiếp tục cho tới t=350 do B chưa qua `debounceTime` để kích hoạt outer `switchMap`. Nếu GET A trả ở t=250, nó vẫn có thể phát result trước lúc B được áp dụng.

**Bài 6.** Sử dụng `input$.pipe(switchMap(q => timer(250).pipe(switchMap(() => api.search(q)))))` và branch cho query rỗng. Outer switchMap nhận input B ngay, nên dọn timer/HTTP của A **tại thời điểm B đến**, chỉ trì hoãn việc tạo GET B.

**Bài 7.** Leading-only duration 4: giữ **a(frame1), c(frame6), e(frame11)**; bỏ b(frame3), d(frame8). Expected `-a----c----e----|`. Throttle phát đầu cửa sổ, không đợi silence như debounce.

**Bài 8.** Burst A/B mở cửa sổ từ frame 1 đến frame 5, trailing giữ **b** và phát frame **5**. C ở frame 11 mở cửa sổ mới rồi phát frame **15**. Expected `-----b---------c-|`, complete frame 17.

**Bài 9.** Không nên phát A hai lần khi không có event thứ hai trong cửa sổ. Với `-a--------|` và duration4, expected giống source. Với `-a-b-------|`, có leading A frame1 và trailing B frame5, expected `-a---b-----|`.

**Bài 10.** Có. Throttle hạn chế **event**, không bảo đảm số request HTTP đồng thời. Nếu GET mất 2 giây, nhiều GET đã được throttle cho đi qua vẫn có thể active. Để giới hạn inner concurrency dùng `mergeMap(project,N)`; nếu chỉ một task khi bận và được phép bỏ click, có thể dùng `exhaustMap`.

**Bài 11.** Deadline first ở frame **5**, fallback phát và complete cùng frame: `-----(f|)`. Cold source unsubscribe frame 5, subscription marble `^----!`. Giá trị a ở frame 7 không được nhận.

**Bài 12.** Có. A phát frame 1, `each:3` đặt deadline frame **4**; B frame 6 quá muộn. `timeout` phát lỗi/fallback tại frame4 và unsubscribe nguồn. `first` chỉ giới hạn notification đầu, còn `each` giới hạn khoảng cách giữa notifications.

**Bài 13.** Không. `timeout` do RxJS tạo **`TimeoutError`**, khác HTTP status 408 từ server. Test có thể dùng `catchError(error => of(error instanceof TimeoutError ? 'timeout' : 'other'))` rồi assert result. Đồng thời kiểm tra `TestRequest.cancelled` ở test HTTP.

**Bài 14.** Có tối đa **3 subscriptions**: 1 ban đầu và 2 retry. `count` trong `retry({count:2})` đếm **số lần thử lại**, không đếm tổng requests/attempts.

**Bài 15.** Subscribe frames **0,3,6**, error frames **1,4,7**. `catchError` sau retry phát failed và complete frame7; expected `-------(f|)`. Subscriptions `'^!'`, `'---^!'`, `'------^!'`.

**Bài 16.** Attempt 1 lỗi frame1, attempt2 bắt đầu frame3/lỗi frame4, attempt3 bắt đầu frame6, next OK frame7, complete frame8. Expected `-------s|` với `s:'OK'`. Tổng **3 subscriptions**, dừng ngay sau success.

**Bài 17.** Callback retryCount=1 cho delay `2**1=2` frame, retryCount=2 cho delay `2**2=4` frame. Attempts subscribe 0,3,8; errors 1,4,9. Error cuối ở frame **9**; nếu có catch→of('failed'), expected `---------(f|)`.

**Bài 18.** 503 thuộc nhóm transient có thể retry GET giới hạn. 422 thuộc validation error, retry lại **cùng payload** không sửa được lỗi đầu vào; policy trả error ngay. Các ngoại lệ phải theo hợp đồng API, không theo giả định chung.

**Bài 19.** Không có attempt thứ hai. Lỗi frame1 đặt timer retry tới frame6, consumer unsubscribe frame4 nên timer bị cancel. `expectSubscriptions(source.subscriptions).toBe('^!')`. Test result trong khoảng subscription `^---!` không có emission.

**Bài 20.** **A:** timeout mỗi subscription nguồn HTTP; có thể kéo dài hơn 500 ms tổng cộng vì mỗi retry có deadline mới. **B:** timeout áp dụng ngoài retry chain; với GET một emission, giới hạn chờ next đầu tiên của **toàn bộ** chain trong 500 ms tính từ subscribe, bao gồm các lần delay. Không dùng `first` để biểu diễn tổng deadline của một stream phát nhiều emissions.

**Bài 21.** Bắt request đầu với `expectOne`, flush 503; `tick(99)` và `expectNone`, `tick(1)` và bắt request thứ hai; flush 503; lại `tick(99)`/`expectNone`/`tick(1)` rồi bắt request thứ ba, flush 200. Assert success và **không request thứ tư**. Tất cả được kiểm tra bằng fake clock.

**Bài 22.** Sau subscribe, bắt GET chưa flush. `tick(499)`: chưa error, `cancelled=false`. `tick(1)`: subscriber nhận `TimeoutError` và `request.cancelled=true`. Không gọi `flush` một `TestRequest` đã bị hủy; client không còn subscription để nhận response.

**Bài 23.** Với controller component-scoped có `takeUntilDestroyed`, destroy trước deadline ⇒ không GET mới sau `tick(1000)`. Nếu GET đã được tạo và chưa complete, destroy ⇒ `TestRequest.cancelled===true`. Root-scoped controller có lifetime khác; cần test owner injector tương ứng.

**Bài 24.** Retry POST sau timeout có thể tạo **hai đơn hàng** vì server đã commit trước khi ACK mất. Cần ít nhất: (1) **idempotency key ổn định** cho cùng logical command; (2) backend dedup và trả lại ACK theo key; (3) API tra cứu command/order status; ngoài ra cần kiểm tra payload tương ứng key, auth, retry budget, revision/conflict và chính sách khi kết quả chưa rõ.

**Bài 25.** Nếu catch ở outer `switchMap` rồi trả `EMPTY` hoặc một Observable hữu hạn, outer Effect có thể complete, khiến search sau 503 không còn xử lý theo mong muốn. Đặt `catchError` **trong `http.get(...).pipe(...)`**, map error thành `SearchFailed`, sau đó inner complete để outer Actions stream tiếp tục lắng nghe.

**Bài 26.** Một ma trận tối thiểu: (1) input một lần tạo GET sau debounce (timing), (2) input burst chỉ tạo GET cuối (timing/count), (3) query B thay A hủy GET A (subscription), (4) destroy trước debounce không tạo GET (lifecycle), (5) GET success đúng query (value/state), (6) first timeout đúng deadline, hủy HTTP (timing/lifecycle), (7) 503 retry đúng hai lần với backoff (count/timing), (8) 404/422 không retry (policy/count), (9) hủy trong delay không tạo attempt mới (subscription), (10) attempt cuối lỗi tạo failure chứ không success (state). Mỗi case phải assert **hành vi phù hợp**, không chỉ một giá trị cuối.

</details>

## 21. Checklist review time-based RxJS pipeline

1. **Intent:** Bài toán cần chờ input im lặng, giới hạn nhịp, phát deadline, hay thử lại request lỗi? Có chọn đúng operator?
2. **Nguồn thời gian:** Scheduler nào được dùng? Test có kiểm soát virtual clock hay còn `setTimeout` thật?
3. **Observable type:** Nguồn là hot event hay cold HTTP? Retry subscribe lại có tạo request mới như giả định không?
4. **Debounce:** Có test burst, completion sớm, unsubscribe trước deadline và input mới khi GET cũ active không?
5. **Throttle:** Cấu hình leading/trailing có được ghi rõ, có test event bị bỏ và burst một event không phát trùng không?
6. **Timeout:** Deadline áp dụng cho first hay each? Có kiểm tra fallback, `TimeoutError` và source unsubscribe không?
7. **Retry count:** `count` là số retries; test đã kiểm tra tổng attempts không?
8. **Backoff:** Delay dựa vào retryCount 1-based, có max delay/jitter/rate-limit nếu có nhiều clients không?
9. **Permanent errors:** 400/404/422/409/412 có được xử lý riêng, tránh retry mù không?
10. **Operator order:** `timeout` nằm trước hay sau `retry`? `catchError` có đặt sau retry để giữ được error cần retry không?
11. **Error isolation:** Với Effects/ComponentStore/SignalStore, lỗi của một HTTP inner có làm chết outer stream không?
12. **Cancellation:** Nếu owner unsubscribe khi đang chờ debounce/retry timer, có còn emissions/HTTP mới không?
13. **HTTP:** Có `HttpTestingController` kiểm tra URL, request count, `cancelled`, 503/200, và `verify` không?
14. **Clock boundary:** Test rõ trước deadline, tại/qua deadline; khi cùng frame có chọn scheduling semantics hợp lệ không?
15. **State:** UI phân biệt loading, success, timeout, retrying, failed và cancel nếu nghiệp vụ cần; không đồng nhất fallback với server success?
16. **Search scope:** Nếu nhiều search boxes/view instances, `switchMap` có hủy nhầm query của scope khác không?
17. **Lifecycle:** Subscription owner là component, root service, NgRx Effect hay feature? Teardown có đúng khi route/logout không?
18. **Business safety:** Với PATCH/POST, server có idempotency/ACK/status lookup trước khi retry không?
19. **DTO/security:** JSON response có runtime validation và auth scope? Không đưa raw exception/secret vào Store/analytics.
20. **Độ bền:** Test có được viết không dựa network hoặc sleep thật; CI có thể chạy lặp lại với cùng kết quả?

## 22. Tổng kết

**Kiểm thử debounce, throttle, timeout và retry** là kiểm thử **thứ tự sự kiện và vòng đời subscription theo thời gian**, không chỉ kiểm tra dữ liệu cuối. `debounceTime` đợi khoảng yên lặng; `throttleTime` giới hạn nhịp với lựa chọn leading/trailing; `timeout` đặt deadline và có thể unsubscribe nguồn; `retry` subscribe lại nguồn sau lỗi theo số lần và khoảng chờ đã định.

Trong Angular, dùng **`TestScheduler.run`** để chứng minh timeline bằng marble và `expectSubscriptions`; dùng **`fakeAsync/tick`** phối hợp **`HttpTestingController`** để xác nhận thời điểm tạo/hủy HTTP; dùng **`takeUntilDestroyed`** hoặc owner tương đương để dọn debounce/retry timers khi view đóng. Đặt `catchError` đúng inner/outer boundary, kiểm tra thứ tự `timeout` với `retry` và không nhầm **client unsubscribe/timeout** với **server rollback hay ACK**. Khi mỗi test chỉ rõ *giá trị nào, thời điểm nào, bao nhiêu lần subscribe, và ai chịu trách nhiệm teardown*, các luồng RxJS và chuyển đổi trạng thái NgRx/Signals sẽ dễ dự đoán, tái hiện và bảo trì hơn.
