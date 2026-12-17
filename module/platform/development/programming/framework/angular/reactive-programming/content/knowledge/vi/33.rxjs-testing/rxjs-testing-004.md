# Kiểm thử operator biến đổi, lọc và kết hợp nhiều nguồn

Một ứng dụng Angular cho phép người dùng tìm thiết bị cho thuê theo thành phố, trạng thái sẵn sàng và từ khóa. Danh sách thiết bị đến từ một Observable HTTP; lựa chọn bộ lọc có thể đến từ Reactive Forms; trạng thái đăng nhập và quyền xem được hệ thống xác định ở nơi khác. Một pipeline có thể dùng `map`, `filter`, `distinctUntilChanged` và `combineLatest` để tạo view model. Về mặt cú pháp, nó chỉ vài dòng RxJS. Nhưng khi dữ liệu, bộ lọc và lỗi đến **khác thời điểm**, kết quả có còn đúng không?

Chúng ta cần kiểm thử:

- **Biến đổi đúng**: giá trị đầu ra của `map`, `scan` và projector không sai dữ liệu nguồn.
- **Lọc đúng**: giá trị bị loại không được phát; `distinctUntilChanged` chỉ bỏ các giá trị liên tiếp được xem là bằng nhau.
- **Kết hợp đúng**: `combineLatest`, `withLatestFrom`, `zip` và `forkJoin` có điều kiện phát và hoàn tất khác nhau.
- **Thời gian đúng**: đầu ra được phát khi nào, đặc biệt khi một nguồn chưa có giá trị đầu tiên.
- **Vòng đời đúng**: nguồn được subscribe/unsubscribe vào lúc nào, luồng hoàn tất hay báo lỗi ra sao.

Bài nằm trong chương **Kiểm thử RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS, NgRx**, kết hợp đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển trạng thái. Trọng tâm trực tiếp của bài này là **kiểm thử operator biến đổi, lọc và kết hợp nhiều nguồn**, không phải viết một test HTTP duy nhất rồi mặc nhiên coi mọi operator đã đúng.

Các thiết bị, mã ID và số tiền trong ví dụ là **dữ liệu học tập**, không phải dữ liệu của hệ thống thực. Các snippet dùng TypeScript, RxJS `TestScheduler.run()`, Angular và Jasmine-style assertions; có thể đổi phần assertion sang Jest/Vitest nếu dự án sử dụng bộ test khác. Không giả định có server thật khi chạy marble tests.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải ba chiều của một test Observable: **giá trị**, **thời điểm**, **subscription/termination**.
2. Đọc và viết marble diagrams bằng `cold()`, `hot()`, `expectObservable()`, `expectSubscriptions()` trong `TestScheduler.run()`.
3. Kiểm thử `map`, `filter`, `scan` và thứ tự các operator mà không phụ thuộc dữ liệu thật.
4. Phân biệt `distinctUntilChanged` mặc định với comparator theo giá trị của một object/query.
5. Chứng minh bằng test rằng `combineLatest` chờ **mỗi nguồn phát ít nhất một lần**.
6. Phân biệt `withLatestFrom` lấy mẫu theo nguồn chính, `zip` ghép theo thứ tự, `forkJoin` đợi hoàn tất.
7. Kiểm thử `startWith`, trường hợp nguồn rỗng, nguồn không hoàn tất, lỗi và sự kiện xảy ra cùng frame.
8. Biết khi nào thêm `shareReplay`, `takeUntil`, `catchError` hoặc cancellation và cách xác minh chúng.
9. Thiết kế một hàm dựng pipeline thuần để test độc lập khỏi Angular template, HttpClient và bộ định thời thật.
10. Dùng test operator bổ sung cho `HttpTestingController`, `TestBed` và kiểm thử Signals/NgRx ở các ranh giới tương ứng.

## 2. Một test RxJS thực sự cần khẳng định điều gì?

Trong lập trình đồng bộ, test một hàm thuần thường chỉ so `actual` với `expected`. Observable chứa thêm **trục thời gian**, nên câu trả lời “có giá trị đúng” chưa đầy đủ.

Ví dụ một pipeline `filter(isEven)`:

```text
Nguồn:     -a-b-c-d-|
Giá trị:    1 2 3 4
Đầu ra:    ---b---d-|
            2     4
```

Nếu chỉ dùng `firstValueFrom` và kiểm tra giá trị `2`, ta chưa chứng minh `4` cũng được phát, `1/3` đã bị bỏ hay luồng hoàn tất đúng lúc. Nếu test `combineLatest` chỉ kiểm tra object cuối, ta chưa xác minh nó **không phát sớm khi một nguồn chưa sẵn sàng**.

Một bộ test chất lượng có thể trả lời:

| Chiều | Câu hỏi | Ví dụ assertion |
|---|---|---|
| **Next values** | Phát gì, theo thứ tự nào? | `[E-14, E-42]` |
| **Time** | Phát tại frame nào? | Sau khi cả hai input đã có giá trị |
| **Complete** | Kết thúc ở đâu? | `|` ở frame dự kiến |
| **Error** | Lỗi tại đâu? | `#` và loại lỗi mong muốn |
| **Subscription** | Nguồn được đăng ký/hủy khi nào? | `^---!` |
| **No emission** | Điều gì không được phát? | Giá trị lọc bỏ, response lỗi thời |

Đừng chỉ viết nhiều test happy path với dữ liệu đồng bộ `of(...)`. Một luồng luôn phát ngay khi subscribe sẽ không phơi bày lỗi cần chờ nguồn thứ hai, vấn đề timing hoặc lỗi subscription.

## 3. `TestScheduler` và thời gian ảo

`TestScheduler` của RxJS cho phép mô phỏng phần lớn toán tử thời gian trong **virtual time**: test chạy nhanh và xác định, không cần `setTimeout(1000)` rồi đợi thật.

```ts
import { TestScheduler } from 'rxjs/testing';

function makeScheduler(): TestScheduler {
  return new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
}
```

Khi dùng Jasmine, `expect(...).toEqual(...)` là matcher của Jasmine; với Jest/Vitest thay bằng matcher tương đương. Hàm so sánh được gọi khi `TestScheduler` flush các notification đã mô phỏng.

```ts
describe('RxJS marble testing', () => {
  it('phát đúng sequence trong thời gian ảo', () => {
    const scheduler = makeScheduler();

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('-a-b-c-|', {
        a: 1, b: 2, c: 3,
      });

      expectObservable(source$).toBe('-a-b-c-|', {
        a: 1, b: 2, c: 3,
      });
    });
  });
});
```

Trong `run()` mode, mỗi dấu `-` biểu diễn một frame thời gian ảo; mặc định một frame được ánh xạ vào 1 ms ảo. Các callback của helpers nhận cùng scheduler, và `run()` tự flush khi callback kết thúc. Không gọi `scheduler.flush()` thêm nếu không có mục đích đặc biệt.

**Những loại test phù hợp với TestScheduler:** pipeline dùng RxJS schedulers/clock mà `run()` có thể điều khiển, chẳng hạn `delay`, `debounceTime`, `bufferTime` và marble sequences. Những API dựa vào Promise/DOM/browser thực, animation, HTTP native hoặc scheduler không được mock đúng có thể cần test khác; không phải mọi code bất đồng bộ đều trở thành virtual time chỉ vì bọc trong `scheduler.run()`.

## 4. Ngôn ngữ marble cần nhớ

| Ký hiệu | Nghĩa | Ví dụ |
|---|---|---|
| `-` | Một frame trôi qua | `--a`: a đến ở frame 2 |
| `a`, `b`, `c` | Một emission `next` | Tra giá trị thật ở `values` |
| `|` | Observable hoàn tất | `-a-|` |
| `#` | Observable phát lỗi | `--#` |
| `()` | Nhiều notification **cùng một frame** | `-(a|)`: phát a và complete cùng frame 1 |
| `^` | Điểm bắt đầu subscription | Trong `expectSubscriptions` |
| `!` | Điểm kết thúc subscription | Trong `expectSubscriptions` |
| `10ms`, `2s` | Time progression syntax trong `run()` | Cần tính cả độ dài token phát |

Ví dụ:

```text
Marble:     --a--b--|
Frame:      012345678
Next:         a  b
Complete:          |
```

Đừng nhầm ký tự `|` trong marble string với union type TypeScript. Nó là **completion notification**, không phải một phần của dữ liệu.

### Thời điểm trong một biểu thức mẫu

```ts
const source$ = cold('--a--b--|', {
  a: 'E-14',
  b: 'E-42',
});
```

`a` ở frame 2, `b` ở frame 5, completion ở frame 8. Khi cùng frame có cả next và complete, viết `--(a|)`, chứ không giả định ký hiệu `--a|` có cùng thời điểm cho cả hai: `--a|` đưa complete sang frame tiếp theo.

### Quy tắc quan trọng của time progression

Trong `run()`, ký hiệu `10ms` tiến 10 frame, nhưng **chữ emission cũng chiếm một frame khi parser đi tiếp**. Ví dụ `'a 9ms b'` đặt `b` sau `a` 10 frame, không phải 9 frame, vì ký tự `a` đã tiến thời gian thêm một frame. Khi test time-based operator, tính rõ vị trí notification hoặc chọn các chuỗi dấu `-` ngắn để tránh off-by-one.

## 5. `cold` và `hot` khác nhau thế nào trong kiểm thử?

`cold()` mô tả nguồn bắt đầu lịch **từ thời điểm subscription**. Nó phù hợp để mock một HTTP response hoặc tác vụ được mở khi Effect subscribe. Nếu subscribe muộn, toàn bộ chuỗi sẽ dời tương ứng.

```ts
scheduler.run(({ cold, expectObservable }) => {
  const request$ = cold('--a|', { a: 'response' });
  expectObservable(request$).toBe('--a|', { a: 'response' });
});
```

`hot()` biểu diễn sự kiện chạy trên một trục thời gian **độc lập với subscription của consumer**. Nó phù hợp để mô phỏng action, FormControl valueChanges, key press hoặc sự kiện từ một nguồn đang hoạt động.

```ts
scheduler.run(({ hot, expectObservable }) => {
  const actions$ = hot('-a--b--|', {
    a: 'city:HCM',
    b: 'city:HN',
  });
  expectObservable(actions$).toBe('-a--b--|', {
    a: 'city:HCM',
    b: 'city:HN',
  });
});
```

**Một HTTP Observable thường là cold**, nhưng không phải mọi network abstraction đều cold: service đã `shareReplay`, cache Subject hoặc WebSocket có thể có cơ chế chia sẻ riêng. Chọn `cold` hay `hot` theo **hợp đồng thật của nguồn**, không theo tên biến.

### Lưu ý ở test có nhiều subscriptions

Với `cold` source, hai subscriber ở hai thời điểm có thể thấy **cùng sequence nhưng offset khác nhau**. Với `hot` source, subscriber đến muộn thường **không nhận lại** emission đã xảy ra trước đó, trừ khi chính nguồn có replay/BehaviorSubject semantics. Đây là điểm dễ làm test mock sai so với production.

## 6. Tách pipeline thuần để dễ test

Không cần tạo Angular component hay chạy HttpClient thật chỉ để chứng minh `map/filter/combineLatest`. Trích một hàm nhận **Observable inputs** rồi trả Observable output:

```ts
import { Observable, map } from 'rxjs';

interface PriceInput {
  readonly pricePerDayVnd: number;
  readonly days: number;
}

function totalPrice$(
  input$: Observable<PriceInput>,
): Observable<number> {
  return input$.pipe(
    map(({ pricePerDayVnd, days }) => pricePerDayVnd * days),
  );
}
```

Đây là hàm thuần theo nghĩa **không tự lấy dữ liệu từ global Store/HTTP/DOM** và không subscribe nội bộ. Đầu ra vẫn là Observable vì có nhiều input theo thời gian. Mọi request thực tế/authorization/validation được kiểm tra ở lớp phù hợp khác.

Giá trị VND trong ví dụ là số nguyên dương phục vụ test; sản phẩm thực cần quy tắc kiểm tra số ngày, giới hạn tiền và dữ liệu từ server. Không coi phép nhân ở đây là thuật toán hóa đơn đầy đủ với thuế, phí, khuyến mại hoặc làm tròn.

## 7. Kiểm thử `map`: dữ liệu thay đổi, thời điểm giữ nguyên

`map` biến đổi mỗi `next` qua một hàm projector. Khi projector đồng bộ, `map` **không chủ động dời thời điểm emission**; nó giữ đúng frame phát của nguồn.

```ts
import { map } from 'rxjs';

describe('map', () => {
  it('nhân đơn giá với số ngày ở đúng từng frame', () => {
    const scheduler = makeScheduler();

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('-a-b-c-|', {
        a: { pricePerDayVnd: 60000, days: 1 },
        b: { pricePerDayVnd: 60000, days: 2 },
        c: { pricePerDayVnd: 60000, days: 3 },
      });

      const result$ = totalPrice$(source$);

      expectObservable(result$).toBe('-x-y-z-|', {
        x: 60000,
        y: 120000,
        z: 180000,
      });
    });
  });
});
```

Một test cần kiểm tra **cả chuỗi**: x, y, z đến ở frame 1, 3, 5 và luồng complete ở frame 7. Không chỉ assert tổng cuối 180.000 rồi mặc nhiên kết luận hai giá trị trước đúng.

### Kiểm thử projector ném lỗi

Nếu phép biến đổi ném exception, Observable kết thúc bằng `error` tại **frame input gây lỗi**:

```ts
it('map ném lỗi khi số ngày không hợp lệ', () => {
  const scheduler = makeScheduler();
  const invalid = new Error('Số ngày phải dương');

  scheduler.run(({ cold, expectObservable }) => {
    const input$ = cold('-a-b-c-|', {
      a: 1,
      b: 0,
      c: 2,
    });

    const result$ = input$.pipe(
      map(days => {
        if (days <= 0) throw invalid;
        return days * 60000;
      }),
    );

    expectObservable(result$).toBe('-x-#', {
      x: 60000,
    }, invalid);
  });
});
```

Ở frame 3, `b=0` làm projector throw, tạo `#`; `c` tại frame 5 **không bao giờ được xử lý** trong subscription đó. Nếu ứng dụng muốn phát một kết quả lỗi thuộc business state và tiếp tục nghe các lệnh khác, phải bắt lỗi ở **đúng ranh giới** thay vì để stream dài hạn chết.

## 8. Kiểm thử `filter`: giữ đúng vị trí, không dồn sự kiện

`filter` chỉ chuyển tiếp các next thỏa predicate. Các frame bị bỏ **không bị nén lại**.

```ts
import { filter } from 'rxjs';

describe('filter', () => {
  it('chỉ giữ số chẵn tại frame gốc', () => {
    const scheduler = makeScheduler();

    scheduler.run(({ cold, expectObservable }) => {
      const values$ = cold('-a-b-c-d-|', {
        a: 1, b: 2, c: 3, d: 4,
      });

      expectObservable(values$.pipe(
        filter(value => value % 2 === 0),
      )).toBe('---b---d-|', { b: 2, d: 4 });
    });
  });
});
```

Hai emission được giữ ở frame **3** và **7**, không được dịch sang frame 1 và 3. Đây là khác biệt giữa “lọc theo thời gian” của Observable và “lọc array” trả về ngay lập tức.

### Không có next vẫn có thể complete

```ts
it('hoàn tất dù không có giá trị nào đạt predicate', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-a-b-|', { a: 1, b: 3 });
    const result$ = source$.pipe(filter(x => x % 2 === 0));

    expectObservable(result$).toBe('-----|');
  });
});
```

`filter` không tự biến “không có next” thành lỗi hoặc một `null`. Nó chỉ bỏ next; completion của nguồn vẫn được chuyển tiếp. Khi UI cần hiển thị “không có kết quả”, đó là logic trạng thái ứng dụng, không phải tín hiệu RxJS tự sinh.

## 9. Kiểm thử `distinctUntilChanged`: bằng nhau theo tiêu chí nào?

Với primitive, comparator mặc định thường phù hợp:

```ts
import { distinctUntilChanged } from 'rxjs';

it('bỏ các giá trị trùng liên tiếp', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-a-b-c-d-e-f-|', {
      a: 'HCM',
      b: 'HCM',
      c: 'HN',
      d: 'HN',
      e: 'HCM',
      f: 'HCM',
    });

    expectObservable(
      source$.pipe(distinctUntilChanged())
    ).toBe('-a---c---e---|', {
      a: 'HCM',
      c: 'HN',
      e: 'HCM',
    });
  });
});
```

Chú ý **`HCM` lần thứ hai sau `HN` vẫn phát**: `distinctUntilChanged` chỉ so với giá trị đã phát trước đó, không giữ một `Set` mọi giá trị từng xuất hiện. Nếu muốn bỏ mọi giá trị từng thấy, đó là semantics khác của `distinct` và có chi phí lưu trữ khác.

### Object có nội dung bằng nhau nhưng tham chiếu khác

```ts
interface Query {
  readonly text: string;
  readonly cityId: string | null;
}

const a: Query = { text: '  XE  ', cityId: 'HCM' };
const b: Query = { text: 'xe', cityId: 'HCM' };
const c: Query = { text: 'Máy', cityId: 'HN' };
const d: Query = { text: ' máy ', cityId: 'HN' };

function normalizeQuery(q: Query): Query {
  return {
    text: q.text.trim().toLocaleLowerCase('vi'),
    cityId: q.cityId,
  };
}

function sameQuery(x: Query, y: Query): boolean {
  const left = normalizeQuery(x);
  const right = normalizeQuery(y);
  return left.text === right.text && left.cityId === right.cityId;
}
```

Test **cả hai cách** để không nhầm `distinctUntilChanged()` mặc định với deep equality:

```ts
it('object mới cần comparator theo nội dung chuẩn hóa', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const changes$ = cold('-a-b-c-d-|', { a, b, c, d });

    expectObservable(changes$.pipe(
      distinctUntilChanged(),
    )).toBe('-a-b-c-d-|', { a, b, c, d });

    expectObservable(changes$.pipe(
      distinctUntilChanged(sameQuery),
    )).toBe('-a---c---|', { a, c });
  });
});
```

Vì `a`, `b`, `c`, `d` là những **object instance riêng**, comparator mặc định không bỏ chúng. Comparator `sameQuery` cho phép coi `'  XE  '` tương đương `'xe'` và `'Máy'` tương đương `' máy '`. Nếu query có thêm `sortBy`, `page`, `onlyAvailable`, comparator phải xét các field ảnh hưởng request; quên một field có thể **làm mất request đáng lẽ phải phát**.

### Chọn vị trí chuẩn hóa

Một thiết kế khác là `map(normalizeQuery)` trước `distinctUntilChanged` rồi so field chuẩn hóa. Không biến object chuẩn hóa mới thành giá trị giống tham chiếu; **`map` tạo object mới vẫn cần comparator** nếu muốn bỏ nội dung trùng. Kiểm thử chỉ `map` mà không so kết quả dedup sẽ không bắt lỗi này.

## 10. `scan` và chuỗi biến đổi có trạng thái

`scan` tích lũy state **bên trong subscription**, phát state mới sau từng emission. Không giống `reduce` thường chỉ phát khi nguồn hoàn tất.

```ts
import { scan } from 'rxjs';

it('scan phát tổng tích lũy sau từng sự kiện', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const increments$ = cold('-a-b-c-|', {
      a: 2,
      b: 3,
      c: 5,
    });

    const totals$ = increments$.pipe(
      scan((sum, amount) => sum + amount, 0),
    );

    expectObservable(totals$).toBe('-x-y-z-|', {
      x: 2,
      y: 5,
      z: 10,
    });
  });
});
```

`scan` với seed `0` ở đây **không tự phát số 0 khi subscribe**; nó phát khi có các sự kiện đầu vào. Nếu UI cần hiển thị số ban đầu, có thể dùng `startWith(0)` và phải cập nhật marble expectation.

### Kiểm thử quy tắc cập nhật bất biến

Nếu `scan` tạo một state object cho UI:

```ts
interface CounterState {
  readonly count: number;
  readonly lastEvent: string | null;
}

const counter$ = events$.pipe(
  scan(
    (state, event: { id: string; delta: number }) => ({
      count: state.count + event.delta,
      lastEvent: event.id,
    }),
    { count: 0, lastEvent: null } as CounterState,
  ),
);
```

Đây là **mảnh code** với `events$` do caller cung cấp. Reducer trong `scan` trả object mới và không sửa `state.count` tại chỗ. Một test tốt không chỉ so final count mà còn xác minh sequence state sau từng sự kiện và các trường như `lastEvent`.

## 11. Thứ tự operator làm thay đổi hợp đồng

Hai pipeline dùng cùng tên operators nhưng **khác thứ tự** có thể phát khác nhau.

Ví dụ đầu vào là từ khóa:

```ts
const text$ = cold('-a-b-c-d-|', {
  a: ' XE ',
  b: 'xe',
  c: ' MÁY ',
  d: 'máy',
});
```

Mong muốn: sau chuẩn hóa chỉ gửi `'xe'` một lần và `'máy'` một lần.

```ts
it('chuẩn hóa trước rồi distinct mới bỏ trùng nội dung', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const text$ = cold('-a-b-c-d-|', {
      a: ' XE ',
      b: 'xe',
      c: ' MÁY ',
      d: 'máy',
    });

    const query$ = text$.pipe(
      map(s => s.trim().toLocaleLowerCase('vi')),
      distinctUntilChanged(),
    );

    expectObservable(query$).toBe('-x---y---|', {
      x: 'xe',
      y: 'máy',
    });
  });
});
```

Nếu đặt `distinctUntilChanged()` **trước** `map(normalize)`, bốn chuỗi đầu vào đều khác theo string equality, nên bốn sự kiện có thể được chuyển tiếp dù query sau chuẩn hóa lặp. Một test marble cho cả chuỗi cho thấy lỗi này ngay cả khi cuối cùng UI trông vẫn giống nhau.

### Cảnh báo về `filter` và `distinctUntilChanged`

`filter` trước `distinctUntilChanged` làm comparator chỉ nhìn các giá trị đã đi qua filter; `distinctUntilChanged` trước filter so cả những giá trị mà filter sau đó có thể bỏ. Nếu quy tắc “người dùng đã rời/đến lại một trạng thái” phụ thuộc vào các sự kiện bị lọc, hai thứ tự **không tương đương**. Viết test với chuỗi *A → B bị lọc → A* để xác định đúng nhu cầu.

## 12. `combineLatest`: đợi đủ nguồn rồi cập nhật mỗi khi có nguồn đổi

`combineLatest` phù hợp khi một kết quả **luôn phụ thuộc giá trị hiện hành của nhiều nguồn**: thành phố đã chọn, cờ chỉ hiển thị thiết bị sẵn sàng và danh sách đã tải.

**Quy tắc phát:** `combineLatest([a$, b$])` chưa phát gì cho đến khi **cả a và b đều đã phát ít nhất một next**. Sau đó, bất kỳ nguồn nào phát tiếp cũng tạo tổ hợp mới, sử dụng giá trị mới nhất của nguồn còn lại.

```ts
import { combineLatest } from 'rxjs';

interface FilterPair {
  readonly cityId: string;
  readonly onlyAvailable: boolean;
}

describe('combineLatest', () => {
  it('chờ hai nguồn; sau đó phát khi một trong hai thay đổi', () => {
    const scheduler = makeScheduler();

    scheduler.run(({ cold, expectObservable }) => {
      const city$ = cold('-a---b----|', {
        a: 'HCM',
        b: 'HN',
      });
      const available$ = cold('---x---y--|', {
        x: false,
        y: true,
      });

      const vm$ = combineLatest([city$, available$]).pipe(
        map(([cityId, onlyAvailable]): FilterPair => ({
          cityId,
          onlyAvailable,
        })),
      );

      expectObservable(vm$).toBe('---u-v-w--|', {
        u: { cityId: 'HCM', onlyAvailable: false },
        v: { cityId: 'HN', onlyAvailable: false },
        w: { cityId: 'HN', onlyAvailable: true },
      });
    });
  });
});
```

Timeline theo frame:

| Frame | Event | Đầu ra |
|---:|---|---|
| 1 | `city='HCM'` | Chưa phát: chưa biết `available` |
| 3 | `available=false` | `{cityId:'HCM', onlyAvailable:false}` |
| 5 | `city='HN'` | `{cityId:'HN', onlyAvailable:false}` |
| 7 | `available=true` | `{cityId:'HN', onlyAvailable:true}` |
| 10 | Hai nguồn hoàn tất | Output complete |

Test này quan trọng vì `combineLatest` **không phát chỉ vì nguồn A đã có dữ liệu**. Nếu template hiển thị trống trong lúc nguồn B chưa phát lần đầu, đó là kết quả của semantics operator, không nhất thiết là lỗi Angular change detection.

### Khi một nguồn chưa có giá trị ban đầu

Một `FormControl.valueChanges` thường không tự phát giá trị hiện hành chỉ vì bạn subscribe. Nếu muốn VM có dữ liệu ngay, có thể đưa giá trị ban đầu qua `startWith(control.value)` hoặc một Observable state có replay semantics. Test phải mô phỏng hợp đồng ban đầu tương ứng, không lén dùng `BehaviorSubject` trong mock rồi coi việc phát tức thì là chắc chắn ở production.

## 13. `withLatestFrom`: nguồn chính quyết định **khi nào** tính

`withLatestFrom` thường dùng khi **người dùng nhấn Submit**, và tại thời điểm đó cần lấy snapshot bộ lọc đang có.

```ts
import { withLatestFrom } from 'rxjs';

describe('withLatestFrom', () => {
  it('chỉ phát khi submit và đã có latest filter', () => {
    const scheduler = makeScheduler();

    scheduler.run(({ hot, expectObservable }) => {
      const submit$ = hot('-a---b---c-|', {
        a: 's1',
        b: 's2',
        c: 's3',
      });
      const city$ = hot('---x---y----|', {
        x: 'HCM',
        y: 'HN',
      });

      const search$ = submit$.pipe(
        withLatestFrom(city$),
        map(([submitId, cityId]) => ({ submitId, cityId })),
      );

      expectObservable(search$).toBe('-----p---q-|', {
        p: { submitId: 's2', cityId: 'HCM' },
        q: { submitId: 's3', cityId: 'HN' },
      });
    });
  });
});
```

`submit s1` ở frame 1 không có output vì `city$` chưa phát (đầu tiên ở frame 3). `city` đổi ở frame 7 **không tự phát một SearchCommand**; chỉ submit ở frame 9 mới phát với HN. Output hoàn tất cùng nguồn chính `submit$` ở frame 11.

**So với `combineLatest`:** nếu dùng `combineLatest([submit$, city$])`, thay thành phố có thể phát thêm một tổ hợp với submit ID cũ, dễ vô tình biến “chỉnh filter” thành “gửi request”. Đây là một thay đổi nghiệp vụ, không chỉ khác tên operator.

### `withLatestFrom` không tự replay click đầu tiên

Nếu người dùng nhấn Submit trước khi bộ lọc được phát lần đầu, click ấy **không được giữ lại để phát sau** khi filter sẵn sàng. Thường nên bảo đảm bộ lọc có giá trị hiện hành hợp lệ ngay khi UI cho phép Submit, hoặc disable nút cho đến lúc sẵn sàng. Không dựa vào `withLatestFrom` như một hàng đợi lệnh.

## 14. `zip`: ghép các giá trị theo cặp thứ tự

`zip` không sử dụng “giá trị mới nhất” theo nghĩa `combineLatest`. Nó ghép **next thứ nhất của A với next thứ nhất của B**, thứ hai với thứ hai, rồi tiếp tục nếu đủ cặp.

```ts
import { zip } from 'rxjs';

describe('zip', () => {
  it('ghép theo thứ tự, không cập nhật theo latest', () => {
    const scheduler = makeScheduler();

    scheduler.run(({ cold, expectObservable }) => {
      const ids$ = cold('-a---b----|', {
        a: 'E-14', b: 'E-27',
      });
      const labels$ = cold('---x---y--|', {
        x: 'Xe đạp', y: 'Máy ảnh',
      });

      const pairs$ = zip(ids$, labels$).pipe(
        map(([id, label]) => ({ id, label })),
      );

      expectObservable(pairs$).toBe('---u---v--|', {
        u: { id: 'E-14', label: 'Xe đạp' },
        v: { id: 'E-27', label: 'Máy ảnh' },
      });
    });
  });
});
```

Ở frame 3, `zip` đủ cặp thứ nhất; ở frame 7 đủ cặp thứ hai. Sự kiện ID thứ hai ở frame 5 **không phát một tổ hợp với label thứ nhất đã dùng**. Với `combineLatest`, ngược lại, ID thứ hai có thể tạo ngay tổ hợp mới với label gần nhất.

**Khi nào dùng `zip`?** Khi cần ghép các luồng có quan hệ **theo thứ tự** và quy tắc đó được bảo đảm. Không dùng `zip` để nối “entity ID được người dùng chọn” với “response HTTP bất kỳ”: hai luồng có thể khác số lượng emission, lỗi hoặc hủy, dẫn tới ghép nhầm ID/response. Khi xử lý request/response, mang định danh vào cùng command/payload và kiểm tra correlation.

## 15. `forkJoin`: chờ **tất cả** nguồn hoàn tất

`forkJoin` thường hợp lý khi cần lấy nhiều nguồn hữu hạn rồi chỉ tạo kết quả **sau khi tất cả hoàn tất thành công**. Nó không phát mỗi lần một nguồn thay đổi.

```ts
import { forkJoin } from 'rxjs';

describe('forkJoin', () => {
  it('phát một bộ giá trị cuối rồi complete cùng frame', () => {
    const scheduler = makeScheduler();

    scheduler.run(({ cold, expectObservable }) => {
      const ids$ = cold('-a---b----|', {
        a: 'E-14', b: 'E-27',
      });
      const prices$ = cold('---x---y--|', {
        x: 60000, y: 120000,
      });

      const snapshot$ = forkJoin([ids$, prices$]).pipe(
        map(([id, pricePerDayVnd]) => ({
          id,
          pricePerDayVnd,
        })),
      );

      expectObservable(snapshot$).toBe('----------(z|)', {
        z: { id: 'E-27', pricePerDayVnd: 120000 },
      });
    });
  });
});
```

Hai nguồn đều complete tại frame **10**, nên `forkJoin` phát duy nhất giá trị cuối ở frame 10 rồi complete cùng frame. Dấu `(z|)` thể hiện **next và complete cùng thời điểm**. Nếu một nguồn là một luồng form không bao giờ complete, `forkJoin` cũng có thể **không bao giờ phát**; nó không phải thay thế phù hợp cho `combineLatest` khi hiển thị state form liên tục.

### Một nguồn hoàn tất không phát gì

```ts
it('forkJoin complete không có next nếu một nguồn rỗng', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const slow$ = cold('-a------|', { a: 'E-14' });
    const empty$ = cold('----|');

    expectObservable(forkJoin([slow$, empty$]))
      .toBe('----|');
    expectSubscriptions(slow$.subscriptions).toBe('^---!');
  });
});
```

`empty$` complete ở frame 4 nhưng không có `next` nào. `forkJoin` không thể tạo bộ kết quả đủ nguồn, nên complete **không phát giá trị**, đồng thời unsubscribe nguồn `slow$` còn active. Đây là case cần test nếu API service có thể trả `EMPTY` thay vì `of([])`:

- `EMPTY` nghĩa là **không có emission**.
- `of([])` nghĩa là **có một emission chứa mảng rỗng**.

Chúng dẫn tới hành vi khác nhau trong `forkJoin`. Không đồng nhất hai thứ vì cả hai “đều không có item”.

## 16. Chọn operator kết hợp qua bảng so sánh

| Operator | Khi nào phát đầu tiên? | Khi nguồn khác đổi | Completion thường gặp |
|---|---|---|---|
| `combineLatest([a,b])` | Cả a và b đã có ít nhất một next | Phát lại tổ hợp latest | Sau khi các nguồn hoàn tất |
| `withLatestFrom(b)` trên a | a phát và b đã có giá trị latest | b đổi **không tự phát** | Theo source a |
| `zip(a,b)` | Có đủ cặp theo số thứ tự | Chờ cặp tiếp theo | Khi không thể tạo thêm cặp |
| `forkJoin([a,b])` | Các nguồn có giá trị và đều complete | Không phát giữa chừng | Phát bộ latest rồi complete, hoặc complete rỗng |

**Câu hỏi nghiệp vụ:** UI cần cập nhật **khi bất kỳ state nào đổi** (`combineLatest`), chỉ tính **khi có lệnh Submit** (`withLatestFrom`), ghép **theo chỉ số emission** (`zip`) hay đợi **tập dữ liệu hữu hạn hoàn tất** (`forkJoin`)?

Một test tốt phải chứa input phân biệt được các semantics. Nếu mỗi nguồn chỉ `of(1)` đúng một giá trị và hoàn tất ngay, cả bốn operator có thể trông giống nhau, khiến test không phát hiện việc chọn nhầm operator.

## 17. `startWith` và giá trị ban đầu: tránh VM không phát

Một feature có thể cần bộ lọc default khi người dùng vừa mở trang. `startWith` tạo một `next` ban đầu **lúc subscribe**, giúp `combineLatest` có dữ liệu ngay cả khi UI chưa phát event.

```ts
import { startWith } from 'rxjs';

it('combineLatest với startWith có một snapshot ban đầu', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const cityChanges$ = cold('---a-----|', {
      a: 'HCM',
    });
    const availabilityChanges$ = cold('-----x---|', {
      x: true,
    });

    const state$ = combineLatest([
      cityChanges$.pipe(startWith(null as string | null)),
      availabilityChanges$.pipe(startWith(false)),
    ]).pipe(
      map(([cityId, onlyAvailable]) => ({
        cityId, onlyAvailable,
      })),
    );

    expectObservable(state$).toBe('u--v-w---|', {
      u: { cityId: null, onlyAvailable: false },
      v: { cityId: 'HCM', onlyAvailable: false },
      w: { cityId: 'HCM', onlyAvailable: true },
    });
  });
});
```

Output `u` ở frame 0 vì hai giá trị `startWith` được phát đồng bộ khi subscribe; các cập nhật tiếp theo ở frame 3 và 5. Ở frame 9, hai nguồn complete nên output complete.

**Không thêm `startWith` mù quáng.** Một giá trị “chưa tải” không giống “không có kết quả”; đặt `startWith([])` vào HTTP result rồi coi `[]` là thành công có thể làm UI hiện “không tìm thấy” trước khi server trả lời. Nếu muốn biểu diễn loading/idle, dùng union trạng thái rõ ràng hoặc response metadata.

## 18. Khi một nguồn lỗi hoặc không bao giờ hoàn tất

Hãy kiểm thử **khác biệt giữa lỗi, completion và một khoảng lặng**:

```ts
import { catchError, of } from 'rxjs';

it('bắt lỗi thành một giá trị fallback nhưng không giả dữ liệu success', () => {
  const scheduler = makeScheduler();
  const failure = new Error('API failed');

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-a-#', {
      a: 'E-14',
    }, failure);

    const result$ = source$.pipe(
      map(id => ({ kind: 'success' as const, id })),
      catchError(() => of({ kind: 'error' as const, id: null })),
    );

    expectObservable(result$).toBe('-x-(e|)', {
      x: { kind: 'success', id: 'E-14' },
      e: { kind: 'error', id: null },
    });
  });
});
```

Trong ví dụ, source phát success ở frame 1 và lỗi ở frame 3. `catchError` dùng `of(...)` đồng bộ làm kết quả phát error-state và hoàn tất **cùng frame 3**. Đây là một hợp đồng luồng cụ thể: không tự động tái subscribe source sau lỗi. Nếu nguồn là action/command dài hạn và phải tiếp tục xử lý các request sau, `catchError` thường nên nằm **bên trong từng inner request**, không nằm ở tầng ngoài khiến source event listener hoàn tất.

### Nguồn không complete

Nếu một input là `NEVER` hoặc một form stream liên tục, `forkJoin` có thể không bao giờ phát. Muốn test **không có emission** trong cửa sổ quan sát:

```ts
it('forkJoin không thể kết quả khi một nguồn không complete', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const neverEnds$ = cold('-a------', { a: 1 });
    const finite$ = cold('--b|', { b: 2 });

    const joined$ = forkJoin([neverEnds$, finite$]);

    expectObservable(joined$, '--------!').toBe('');
  });
});
```

`'--------!'` chỉ cho test quan sát đến frame 8, **không biến Observable thành complete**; test mong không có next, error hay complete trước lúc unsubscribe. Đối với nguồn thực, cần chính sách timeout, lifecycle hoặc cancellation nếu một request không được phép chờ vô hạn.

## 19. Kiểm thử subscription: `expectSubscriptions` không chỉ là trang trí

Marble test có thể chứng minh **dữ liệu đầu ra đúng** nhưng bỏ sót một subscription tồn tại quá lâu. Ví dụ consumer đóng panel ở frame 7 trong khi nguồn còn tiếp tục phát ở frame 8.

```ts
it('unsubscribe ở frame 7 không nhận sự kiện frame 8', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('--a--b--c--|', {
      a: 'E-14',
      b: 'E-27',
      c: 'E-42',
    });

    expectObservable(source$, '-------!').toBe('--a--b-', {
      a: 'E-14',
      b: 'E-27',
    });

    expectSubscriptions(source$.subscriptions).toBe('^------!');
  });
});
```

`^` tại frame 0, `!` tại frame 7. Nguồn đã phát E-14 ở frame 2 và E-27 ở frame 5; E-42 đáng lẽ ở frame 8 **không đến consumer đã hủy**. Expected output **không có dấu `|`** vì subscription bị hủy trước khi nguồn tự complete.

Đây là kiểm thử **vòng đời Observable subscription**, không chứng minh backend HTTP đã rollback. Trong Angular, `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` có cơ chế teardown của riêng chúng, nhưng khi quan sát một operator như `takeUntil`, test subscription vẫn giúp chứng minh logic hủy đúng.

## 20. `takeUntil`: hoàn tất khi notifier phát, không đợi source complete

Một luồng kết hợp dữ liệu theo lựa chọn user có thể phải dừng khi feature shell bị hủy hoặc session đổi. Kiểm thử frame hủy:

```ts
import { takeUntil } from 'rxjs';

it('takeUntil hoàn tất và dọn source tại thời điểm notifier', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, hot, expectObservable, expectSubscriptions }) => {
    const source$ = cold('-a--b--c---|', {
      a: 'A',
      b: 'B',
      c: 'C',
    });
    const stop$ = hot('------s-----|', { s: 'scope changed' });

    const result$ = source$.pipe(takeUntil(stop$));

    expectObservable(result$).toBe('-a--b-|', {
      a: 'A',
      b: 'B',
    });
    expectSubscriptions(source$.subscriptions).toBe('^-----!');
  });
});
```

Stop event ở frame 6 tạo completion ở frame 6; C dự kiến frame 7 không còn được phát. Chú ý `takeUntil` được kích hoạt bởi **`next` của notifier**. Chỉ việc notifier complete mà không phát next không có nghĩa source bị hủy.

### Kiểm thử notifier chỉ complete

```ts
it('notifier complete rỗng không hủy nguồn', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-a--b-|', { a: 1, b: 2 });
    const notifier$ = cold('--|');

    expectObservable(source$.pipe(takeUntil(notifier$)))
      .toBe('-a--b-|', { a: 1, b: 2 });
  });
});
```

Một số lỗi ứng dụng đến từ việc gọi `notifier.complete()` mà quên `notifier.next()`; nếu `takeUntil` đang lắng nghe tín hiệu kết thúc phiên, callback hủy phải thực sự **phát next** hoặc dùng một primitive khác có contract phù hợp.

## 21. Kiểm thử `debounceTime` trong cùng bộ test operator

Dù chủ đề chính là biến đổi, lọc và kết hợp, các luồng bộ lọc giao diện thường có `debounceTime` trước khi phát query. Đây là toán tử **lọc theo thời gian** nên cần test bằng virtual time.

```ts
import { debounceTime } from 'rxjs';

it('debounceTime bỏ input liên tiếp và giữ input cuối', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ hot, expectObservable }) => {
    const typing$ = hot('-a-b-----c------|', {
      a: 'x',
      b: 'xe',
      c: 'xe đạp',
    });

    const stable$ = typing$.pipe(debounceTime(3));

    expectObservable(stable$).toBe('------b-----c---|', {
      b: 'xe',
      c: 'xe đạp',
    });
  });
});
```

Input a ở frame 1 bị b ở frame 3 thay thế trước khi đủ 3 frame yên lặng; b được phát ở frame 6, c ở frame 12. Source complete frame 16. Không dùng `setTimeout` thật để assert một phép biến đổi mà scheduler đã có thể điều khiển chính xác.

**Lưu ý timing khi source complete:** `debounceTime` có thể xả giá trị đang chờ khi source complete; vì thế nếu test đặt completion sát emission cuối, output có thể xuất hiện **ở lúc complete** thay vì đủ toàn bộ khoảng debounce. Chọn timeline có khoảng trống rõ khi muốn test riêng hành vi debounce.

### `debounceTime` khác `distinctUntilChanged`

`debounceTime` bỏ những sự kiện có **khoảng cách thời gian ngắn** và giữ giá trị cuối. `distinctUntilChanged` bỏ các giá trị **trùng liên tiếp** theo comparator, bất kể thời gian. Pipeline tìm kiếm thường cần cả hai, với thứ tự chuẩn hóa/debounce/distinct được chọn theo UX:

```ts
const normalizedQuery$ = typing$.pipe(
  map(value => value.trim().toLocaleLowerCase('vi')),
  debounceTime(300),
  distinctUntilChanged(),
);
```

Đây là **mảnh pipeline** với `typing$` do caller cung cấp. Nếu query là command “Tải lại” cố ý gửi cùng tham số, không nên dùng `distinctUntilChanged` để vô tình bỏ click reload; tách luồng typing auto-search khỏi luồng command tường minh.

## 22. Trường hợp nhiều sự kiện cùng frame

Khi kết hợp nguồn được lập lịch cùng thời điểm, có thể có **nhiều emission trong cùng một frame**. Marble syntax dùng grouping:

```ts
it('map không làm tách các emission cùng frame', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-(ab|)', { a: 1, b: 2 });
    const mapped$ = source$.pipe(map(value => value * 10));

    expectObservable(mapped$).toBe('-(xy|)', {
      x: 10,
      y: 20,
    });
  });
});
```

Trong test này, a, b và complete cùng ở frame 1. Cú pháp grouping `(ab|)` **không phải** thứ tự tương đương của `-a-b-|`: biểu thức sau sẽ trải notification qua nhiều frame.

### Cùng frame, thứ tự subscription có thể quan trọng

`combineLatest` phát mỗi lần input phát sau khi tất cả đã có giá trị. Nếu hai nguồn phát cùng frame, nó có thể phát **hai giá trị trong cùng frame** theo thứ tự các notification được scheduler xử lý. Khi thiết kế kiểm thử:

1. Nếu thứ tự đó **là một phần hợp đồng cần kiểm chứng**, dùng `(...)` trong expected và viết rõ source scheduling.
2. Nếu chỉ quan tâm VM cuối cùng sau một transaction, cân nhắc coalescing có chủ đích ở UI/state layer và test riêng hành vi đó.
3. Không sửa test bằng cách thêm `delay(1)` chỉ để tránh một emission không mong đợi nếu ứng dụng thật vẫn có race ấy.

## 23. Case study: kiểm thử danh sách thiết bị và bộ lọc với `combineLatest`

Ta có bốn thiết bị thuộc hai thành phố:

| ID | Tên | Thành phố | Sẵn sàng | Giá VND/ngày |
|---|---|---|---|---:|
| `E-14` | Xe đạp địa hình | `HCM` | Có | 60.000 |
| `E-27` | Máy ảnh | `HN` | Có | 120.000 |
| `E-31` | Ống kính | `HCM` | Không | 45.000 |
| `E-42` | Máy khoan | `HCM` | Có | 85.000 |

Hàm projector thuần nên trả kết quả theo bộ lọc và không mutate array gốc:

```ts
// equipment-filter.models.ts
interface Equipment {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly available: boolean;
  readonly pricePerDayVnd: number;
}

interface EquipmentFilter {
  readonly cityId: string | null;
  readonly onlyAvailable: boolean;
}

const e14: Equipment = {
  id: 'E-14', title: 'Xe đạp địa hình',
  cityId: 'HCM', available: true, pricePerDayVnd: 60000,
};
const e27: Equipment = {
  id: 'E-27', title: 'Máy ảnh',
  cityId: 'HN', available: true, pricePerDayVnd: 120000,
};
const e31: Equipment = {
  id: 'E-31', title: 'Ống kính',
  cityId: 'HCM', available: false, pricePerDayVnd: 45000,
};
const e42: Equipment = {
  id: 'E-42', title: 'Máy khoan',
  cityId: 'HCM', available: true, pricePerDayVnd: 85000,
};

function selectVisible(
  items: readonly Equipment[],
  query: EquipmentFilter,
): readonly Equipment[] {
  return items
    .filter(item =>
      (query.cityId === null || item.cityId === query.cityId)
      && (!query.onlyAvailable || item.available)
    )
    .sort((a, b) =>
      a.pricePerDayVnd - b.pricePerDayVnd
      || a.id.localeCompare(b.id)
    );
}

interface EquipmentListVm {
  readonly ids: readonly string[];
  readonly count: number;
  readonly query: EquipmentFilter;
}

function equipmentListVm$(
  items$: Observable<readonly Equipment[]>,
  filter$: Observable<EquipmentFilter>,
): Observable<EquipmentListVm> {
  return combineLatest([items$, filter$]).pipe(
    map(([items, query]) => {
      const rows = selectVisible(items, query);
      return {
        ids: rows.map(item => item.id),
        count: rows.length,
        query,
      };
    }),
  );
}
```

`selectVisible` dùng `filter` trước rồi `sort` trên **mảng mới do filter trả về**, nên không mutate `items`. Hàm `equipmentListVm$` không gọi HTTP hay đọc DOM, chỉ kết hợp nguồn theo đúng ngữ nghĩa `combineLatest`.

### Timeline có thể kiểm tra bằng tay

```text
Frame 1: filter HCM, onlyAvailable=false.
Frame 2: items phát E-14 và E-27.
         → visible chỉ E-14.
Frame 6: items cập nhật thành E-14, E-27, E-31, E-42.
         → visible theo HCM: E-31, E-14, E-42.
Frame 7: filter HCM, onlyAvailable=true.
         → visible E-14, E-42.
Frame 12: cả hai nguồn đã complete.
```

```ts
describe('equipmentListVm$', () => {
  it('ghép data và filter theo latest snapshot', () => {
    const scheduler = makeScheduler();

    scheduler.run(({ cold, expectObservable }) => {
      const items$ = cold('--a---b----|', {
        a: [e14, e27],
        b: [e14, e27, e31, e42],
      });
      const filter$ = cold('-x-----y----|', {
        x: { cityId: 'HCM', onlyAvailable: false },
        y: { cityId: 'HCM', onlyAvailable: true },
      });

      const vm$ = equipmentListVm$(items$, filter$);

      expectObservable(vm$).toBe('--a---bc----|', {
        a: {
          ids: ['E-14'],
          count: 1,
          query: { cityId: 'HCM', onlyAvailable: false },
        },
        b: {
          ids: ['E-31', 'E-14', 'E-42'],
          count: 3,
          query: { cityId: 'HCM', onlyAvailable: false },
        },
        c: {
          ids: ['E-14', 'E-42'],
          count: 2,
          query: { cityId: 'HCM', onlyAvailable: true },
        },
      });
    });
  });
});
```

Output a ở frame 2, b ở frame 6, c ở frame 7, complete frame 12. Không cộng counts `1 + 3 + 2` thành “tổng thiết bị”: chúng là **các snapshot khác thời điểm** của cùng một view model, không phải các tập kết quả độc lập cần cộng.

### Test một nguồn đổi trước khi nguồn kia sẵn sàng

```ts
it('khi items đến muộn, chỉ ghép với filter mới nhất', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const items$ = cold('-----a-|', {
      a: [e14, e27, e31, e42],
    });
    const filter$ = cold('-x-y-|', {
      x: { cityId: 'HCM', onlyAvailable: false },
      y: { cityId: 'HN', onlyAvailable: true },
    });

    expectObservable(equipmentListVm$(items$, filter$))
      .toBe('-----z-|', {
        z: {
          ids: ['E-27'],
          count: 1,
          query: { cityId: 'HN', onlyAvailable: true },
        },
      });
  });
});
```

Trước frame 5, chưa có `items` nên **không có VM**. Lúc frame 5 data tới, filter latest đã là HN/available, vì vậy E-27 được phát; không có “snapshot HCM” bị phát lại do query cũ. Nếu UI muốn hiện loading trong lúc chưa có items, phải model trạng thái loading riêng, không kỳ vọng `combineLatest` tự tạo một VM loading.

## 24. Test case study: hoàn tất, lỗi và thay đổi filter không gọi HTTP lại

Giả sử `items$` là một GET HTTP cold phát **một mảng rồi complete**, còn `filter$` là luồng giá trị sống cho đến khi component bị hủy. `combineLatest` vẫn có thể dùng giá trị cuối của HTTP với các filter mới vì nó giữ **latest value** của nguồn đã hoàn tất, cho đến khi cả luồng kết hợp hoàn tất.

```ts
it('filter đổi sau khi HTTP complete vẫn cập nhật VM', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable }) => {
    const response$ = cold('--a|', {
      a: [e14, e27, e31, e42],
    });
    const filter$ = cold('-x----y----|', {
      x: { cityId: 'HCM', onlyAvailable: false },
      y: { cityId: 'HCM', onlyAvailable: true },
    });

    expectObservable(equipmentListVm$(response$, filter$))
      .toBe('--a---b----|', {
        a: {
          ids: ['E-31', 'E-14', 'E-42'],
          count: 3,
          query: { cityId: 'HCM', onlyAvailable: false },
        },
        b: {
          ids: ['E-14', 'E-42'],
          count: 2,
          query: { cityId: 'HCM', onlyAvailable: true },
        },
      });
  });
});
```

HTTP phát ở frame 2 và complete ở frame 3. Filter đổi ở frame 6 nên VM mới phát ở frame 6 **không cần HTTP emit lại**. Luồng filter complete ở frame 11; toàn VM cũng complete ở frame 11.

**Điều test này chưa chứng minh:** nó không tự chứng minh số request HTTP thật bằng một; chỉ chứng minh một subscription của pipeline không resubscribe nguồn response khi filter thay đổi. Nếu nhiều component tạo nhiều subscriptions riêng trên cold `http.get`, có thể xuất hiện nhiều request. Mục 25 kiểm tra khía cạnh này.

### Lỗi từ một input làm kết hợp thất bại

```ts
it('combineLatest chuyển tiếp lỗi của nguồn dữ liệu', () => {
  const scheduler = makeScheduler();
  const failure = new Error('data source unavailable');

  scheduler.run(({ cold, expectObservable }) => {
    const items$ = cold('--a---#', {
      a: [e14],
    }, failure);
    const filter$ = cold('-x------|', {
      x: { cityId: 'HCM', onlyAvailable: true },
    });

    expectObservable(equipmentListVm$(items$, filter$))
      .toBe('--p---#', {
        p: {
          ids: ['E-14'],
          count: 1,
          query: { cityId: 'HCM', onlyAvailable: true },
        },
      }, failure);
  });
});
```

`combineLatest` không tự biến lỗi HTTP thành một VM `{status:'error'}`: nó phát `error` và dừng luồng. Nếu UI cần hiển thị lỗi và vẫn nhận bộ lọc mới, data-access/feature layer phải model lỗi thành **trạng thái có kiểu** hoặc có chính sách retry/refetch rõ, chứ không để lỗi đẩy ra `AsyncPipe` ngoài tầm xử lý.

### Trường hợp response là `[]`

Nếu HTTP trả `of([])`, `combineLatest` **có một giá trị `items=[]`** để kết hợp với filter và có thể phát `count=0`. Nếu API trả `EMPTY` không emit `items`, `combineLatest` không có đủ giá trị đầu tiên. Đó là lý do cần test phân biệt **request success với danh sách rỗng** và **source không emit**.

## 25. Kiểm thử số subscription và tác động của `shareReplay`

Một toán tử kết hợp không nhất thiết gây thêm HTTP. Nhưng **mỗi subscription vào cold HTTP Observable** có thể mở một request mới nếu nguồn không được chia sẻ.

```ts
import { defer, shareReplay } from 'rxjs';

it('hai consumer dùng shared result chỉ subscribe nguồn một lần', () => {
  const scheduler = makeScheduler();
  let subscriptionsToSource = 0;

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = defer(() => {
      subscriptionsToSource++;
      return cold('--a|', { a: [e14, e27] });
    });

    const shared$ = source$.pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    expectObservable(shared$).toBe('--a|', {
      a: [e14, e27],
    });
    expectObservable(shared$).toBe('--a|', {
      a: [e14, e27],
    });
  });

  expect(subscriptionsToSource).toBe(1);
});
```

Hai observers subscribe trong cùng cửa sổ thời gian và cùng đọc **một instance `shared$`**. `shareReplay` ở đây ngăn hai subscriptions đồng thời tạo hai lần subscribe vào cold source. Nếu viết `source$.pipe(shareReplay(...))` **bên trong getter** được gọi lại mỗi lần, mỗi lần có thể tạo **một shared Observable khác**, nên không giải quyết việc chia sẻ giữa consumers.

### `shareReplay` không mặc nhiên an toàn cho mọi cache

`bufferSize:1` giữ giá trị gần nhất để replay. Nếu dữ liệu phụ thuộc user/tenant, việc giữ Observable root-scoped có thể trả dữ liệu của phiên trước cho phiên sau nếu không invalidate cache. `refCount:true` điều khiển subscription tới nguồn khi hết consumers, nhưng không thay thế **cache key theo scope, reset state hoặc authorization server-side**.

Khi cần xác minh số HTTP request thật, dùng `HttpTestingController` với service/facade thật; `subscriptionsToSource` trong test chỉ đếm subscription đến một Observable giả.

## 26. Kiểm thử với `Reactive Forms`: giá trị hiện hành và `valueChanges`

Marble test phù hợp để kiểm toán toán tử. Một test mức Angular form giúp bảo đảm **adapter lấy đúng input thực tế**:

```ts
import { FormControl } from '@angular/forms';
import { BehaviorSubject, startWith } from 'rxjs';

describe('Reactive Forms filter integration', () => {
  it('có filter hiện hành ngay và cập nhật khi FormControl đổi', () => {
    const city = new FormControl('HCM', { nonNullable: true });
    const onlyAvailable =
      new FormControl(false, { nonNullable: true });

    const items$ = new BehaviorSubject<readonly Equipment[]>([
      e14, e27, e31, e42,
    ]);

    const filter$ = combineLatest([
      city.valueChanges.pipe(startWith(city.value)),
      onlyAvailable.valueChanges.pipe(startWith(onlyAvailable.value)),
    ]).pipe(
      map(([cityId, available]) => ({
        cityId: cityId || null,
        onlyAvailable: available,
      })),
    );

    const seen: EquipmentListVm[] = [];
    const subscription = equipmentListVm$(items$, filter$)
      .subscribe(vm => seen.push(vm));

    expect(seen.at(-1)?.ids).toEqual(['E-31', 'E-14', 'E-42']);
    onlyAvailable.setValue(true);
    expect(seen.at(-1)?.ids).toEqual(['E-14', 'E-42']);
    city.setValue('HN');
    expect(seen.at(-1)?.ids).toEqual(['E-27']);

    subscription.unsubscribe();
    items$.complete();
  });
});
```

`FormControl.valueChanges` không tự phát giá trị ban đầu; `startWith(city.value)` và `startWith(onlyAvailable.value)` lấp khoảng trống đó. `BehaviorSubject` của test giữ danh sách hiện hành; trong ứng dụng, nó có thể đến từ một Store selector hoặc nguồn HTTP đã được lưu hợp lý.

**Lưu ý tương thích TypeScript:** `Array.prototype.at(-1)` cần môi trường/lib TypeScript hỗ trợ ES2022. Với project target cũ, dùng `seen[seen.length - 1]` thay thế mà không đổi semantics test.

### Không trộn timer thật vào một test scheduler ảo

Nếu FormControl test phải kiểm tra `debounceTime(300)`, chọn một trong hai chiến lược rõ ràng:

- Trích pipeline operator ra hàm `createStableQuery$(changes$)` và dùng `TestScheduler` như mục 21.
- Hoặc dùng `fakeAsync/tick` phù hợp trong Angular integration test để điều khiển timer đang dùng.

Không vừa dùng `TestScheduler.run()` vừa chờ `setTimeout` thật và hy vọng hai clock cùng được kiểm soát. Mục tiêu là các test **lặp lại ổn định trên CI**, không phụ thuộc máy chạy nhanh hay chậm.

## 27. Khi nào cần `HttpTestingController` thay vì marble test?

Marble tests chứng minh operator làm đúng **trên Observable đầu vào đã cho**. Chúng không tự kiểm tra URL, query params, HTTP method, header, parser runtime, cancellation của `HttpClient` hay quyền từ backend.

Một test HTTP tích hợp cho màn hình tìm kiếm có thể bắt đầu bằng:

Để ví dụ độc lập, data-access adapter tối thiểu có hợp đồng như sau:

```ts
// equipment-search-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, map } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class EquipmentSearchApiService {
  private readonly http = inject(HttpClient);

  search(criteria: {
    text: string;
    cityId: string | null;
  }): Observable<readonly Equipment[]> {
    let params = new HttpParams().set('q', criteria.text.trim());
    if (criteria.cityId !== null) {
      params = params.set('city', criteria.cityId);
    }

    return this.http.get<unknown>('/api/equipment/search', {
      params,
    }).pipe(
      map(payload => {
        if (!Array.isArray(payload)) {
          throw new Error('Invalid equipment list response');
        }
        return payload.map((raw: unknown): Equipment => {
          if (typeof raw !== 'object' || raw === null) {
            throw new Error('Invalid equipment item');
          }
          const value = raw as Record<string, unknown>;
          const id = value['id'];
          const title = value['title'];
          const cityId = value['cityId'];
          const available = value['available'];
          const price = value['pricePerDayVnd'];
          if (typeof id !== 'string'
            || typeof title !== 'string'
            || typeof cityId !== 'string'
            || typeof available !== 'boolean'
            || typeof price !== 'number'
            || !Number.isFinite(price)
            || price < 0) {
            throw new Error('Invalid equipment item');
          }
          return {
            id,
            title,
            cityId,
            available,
            pricePerDayVnd: price,
          };
        });
      }),
    );
  }
}
```

`HttpParams` là bất biến: `set()` trả params mới, nên dùng `params = params.set(...)`. `http.get<unknown>()` kết hợp parser kiểm tra các trường cần thiết tại runtime; chỉ viết `http.get<Equipment[]>()` sẽ không tự xác minh JSON được server trả. Validation nghiệp vụ và quyền truy cập vẫn là trách nhiệm backend.

```ts
// Đây là test mẫu tối thiểu cho API, không phải test tất cả operators.
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('Equipment search data access', () => {
  it('gửi đúng query và nhận mảng được parse', () => {
    TestBed.configureTestingModule({
      providers: [
        EquipmentSearchApiService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    const service = TestBed.inject(EquipmentSearchApiService);
    const http = TestBed.inject(HttpTestingController);

    let result: readonly Equipment[] | undefined;
    const subscription = service.search({
      text: 'xe',
      cityId: 'HCM',
    }).subscribe(items => { result = items; });

    const request = http.expectOne(req =>
      req.method === 'GET'
      && req.url === '/api/equipment/search'
      && req.params.get('q') === 'xe'
      && req.params.get('city') === 'HCM'
    );
    request.flush([e14, e31, e42]);

    expect(result?.map(item => item.id))
      .toEqual(['E-14', 'E-31', 'E-42']);
    subscription.unsubscribe();
    http.verify();
  });
});
```

Trong snippet, `EquipmentSearchApiService` là service định nghĩa ngay phía trên; các fixture `e14/e31/e42` và kiểu `Equipment` đã được định nghĩa ở mục 23. Trong ứng dụng thực, bổ sung kiểm tra dữ liệu/hợp đồng API và HTTP error theo yêu cầu sản phẩm; `HttpTestingController` chỉ giả lập client HTTP, không xác minh backend đã thực hiện authorization.

### Test theo từng lớp để dễ tìm lỗi

| Lớp | Công cụ | Lỗi dễ bắt |
|---|---|---|
| Pure projector | Jasmine/Jest/Vitest | Lọc sai ID, sort mutate, count không đúng |
| RxJS operator pipeline | `TestScheduler.run()` | Timing, điều kiện phát, completion, retry/cancellation |
| Angular Form/Router adapter | `TestBed` hoặc test trực tiếp `FormControl` | Thiếu giá trị ban đầu, sai query khi back/forward |
| HTTP client/API service | `HttpTestingController` | URL/params, parser, HTTP unsubscribe |
| Component + Signals/NgRx | `TestBed`, `fixture.detectChanges()` | Wiring, owner state, `OnPush`, DOM |
| Server authorization | Backend/integration tests | Quyền user/tenant thật |

Một test có thể bao phủ vài lớp, nhưng **đừng thay một bộ test operator có thời gian ảo bằng một test DOM duy nhất**. Ngược lại, marble test xanh cũng không chứng minh URL hay UI đã nối đúng.

## 28. Những lỗi phổ biến khi viết test cho operator

| Triệu chứng / cách test sai | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Test `map` chỉ so giá trị cuối | Bỏ qua intermediate emissions | Dùng `expectObservable` cho toàn sequence và completion |
| Filter giữ đúng item nhưng phát sớm hơn mong đợi | Nhầm array filter với Observable timing | Giữ frame gốc của emission được chuyển tiếp |
| `distinctUntilChanged` không bỏ object trùng nội dung | So object theo reference | Viết comparator theo field/query chuẩn hóa |
| Không phát lại HCM sau khi đi qua HN | Nhầm `distinctUntilChanged` với `distinct` | Test chuỗi HCM → HN → HCM |
| Đổi `sortOrder` nhưng query không chạy lại | Comparator bỏ sót field | So đủ các field ảnh hưởng output |
| `scan` test chỉ final sum | Không kiểm tra state từng bước | Assert tất cả emissions tích lũy |
| `combineLatest` không phát khi vừa có response A | Nguồn B chưa có giá trị đầu tiên | Test thứ tự A trước B và B trước A |
| Thay city làm HTTP chạy lại ngoài ý muốn | Ghép command với state bằng `combineLatest` | Dùng `withLatestFrom` khi command là trigger |
| Submit trước khi filter sẵn sàng bị mất | `withLatestFrom` không queue event | Khởi tạo filter hợp lệ hoặc khóa submit |
| `zip` ghép sai response với ID | Nhầm thứ tự emission với correlation request | Mang ID trong payload, không zip response tùy ý |
| `forkJoin` không phát vì form stream không complete | Dùng operator đợi completion cho luồng dài hạn | Dùng `combineLatest` hoặc snapshot theo submit |
| `forkJoin` với `EMPTY` trả không có next | Nhầm `EMPTY` với `of([])` | Test response không emit riêng với mảng rỗng |
| Test expected complete chậm hơn 1 frame | Quên `()` khi next/complete đồng thời | Dùng `(a|)` ở cùng frame |
| Test expected lệch 1 frame với `10ms` | Không tính chữ emission tiến thời gian | Tính frame cẩn thận hoặc dùng marbles ngắn |
| Mock HTTP bằng hot source vô tình replay dữ liệu | Nhầm cold subscription với hot events | Mô phỏng đúng hợp đồng của data access |
| Dùng `setTimeout` thật cho debounce | Flaky theo scheduler/máy CI | Dùng `TestScheduler.run` |
| Marble test không phát hiện leak | Chỉ assert output, không assert subscription | Bổ sung `expectSubscriptions` và cửa sổ unsubscribe |
| Dùng `notifier.complete()` mà tưởng `takeUntil` hủy | `takeUntil` chờ next | Test notifier emit và complete riêng |
| Hai subscriber làm hai GET mà unit test vẫn pass | Mock chỉ có một subscription | Test `shareReplay` và HTTP request count |
| Mock FormControl luôn phát giá trị hiện hành | Không giống `valueChanges` thật | Kiểm tra `startWith` hoặc nguồn có replay đúng |
| `catchError` ngoài cùng làm event pipeline kết thúc | Bắt lỗi sai cấp | Catch theo từng inner request |
| Test có error nhưng không kiểm tra notification `#` | Lỗi bị biến thành completion không rõ | Assert error object và frame |
| Test `combineLatest` chỉ dùng `of(1)` cho mọi nguồn | Không phân biệt các semantics operator | Dùng nhiều emission có khoảng cách thời gian |
| Test lấy `firstValueFrom` rồi kết thúc | Không nhìn được các emission sau | Test cả sequence và completion |
| Chỉ chạy operator tests, không kiểm tra URL | Test sai ranh giới | Thêm `HttpTestingController` ở data-access layer |
| Giả định cancellation nghĩa backend rollback | Nhầm unsubscribe với ngữ nghĩa nghiệp vụ | Tách client subscription khỏi server transaction |
| Gộp nhiều bài toán độc lập thành một con số tổng | Trộn snapshot khác thời điểm | Đối chiếu từng frame/query đúng bối cảnh |

### Cách đọc một test fail

Khi marble test báo actual khác expected:

1. Xác định **loại notification** sai: next, complete hay error.
2. Xem **frame** sai trước, rồi mới so giá trị.
3. Nếu output thiếu, kiểm tra nguồn đã phát giá trị đầu tiên chưa (`combineLatest`, `withLatestFrom`).
4. Nếu output quá nhiều, kiểm tra comparator và distinct, hoặc nhiều subscriptions.
5. Nếu completion lệch, kiểm tra grouping `(a|)`, `forkJoin` và source chưa hoàn tất.
6. Nếu không nhận hủy, kiểm tra `takeUntil` notifier có **next** và `expectSubscriptions` có `!` đúng frame.

Không nên “sửa” expected cho giống actual mà không giải thích tại sao pipeline đúng theo yêu cầu. Một test được sửa chỉ để xanh có thể biến bug thành hành vi được chấp nhận.

## 29. Thiết kế bộ test theo ma trận hành vi

Một pipeline kết hợp dữ liệu thiết bị với query nên có ít nhất các nhóm test:

| Nhóm | Input quan trọng | Khẳng định |
|---|---|---|
| Transform | Giá trị bình thường và invalid | `map` đúng dữ liệu hoặc error đúng frame |
| Filter | Giá trị đạt/không đạt predicate | Giữ đúng item, không dời frame, complete |
| Deduplicate | A, A, B, B, A | A sau B được phát; object comparator đúng |
| Combine basic | A đến trước B | Không emit cho tới đủ cả hai |
| Combine refresh | Data đổi, filter giữ nguyên | VM cập nhật theo latest filter |
| Combine filter | Filter đổi, data đã complete | VM tính từ dữ liệu đã giữ |
| Submit | Submit trước/sau initial filter | Chỉ submit hợp lệ tạo command |
| Pairing | Hai nguồn phát xen kẽ | `zip` đúng cặp, không dùng latest sai |
| All-completed | Nguồn hữu hạn/không complete/EMPTY | `forkJoin` đúng completion policy |
| Error | HTTP error sau một success | Error notification hoặc state error có kiểu |
| Cancellation | Unsubscribe trước sự kiện tiếp theo | Không phát late next; subscription kết thúc |
| Sharing | Hai consumers đồng thời | Số subscribe/request phù hợp |
| Angular wiring | FormControl, HTTP, DOM | Adapter và UI dùng đúng dữ liệu |

**Không cố gắng viết một test khổng lồ bao hết toàn bảng.** Test ngắn với timeline dễ đọc thường có giá trị sửa lỗi cao hơn một test 200 dòng chứa rất nhiều scheduler, spy, timer và DOM cùng lúc.

### Quy ước giúp test có thể duy trì

- Đặt tên test theo **hợp đồng**: “submit không phát khi thiếu latest filter”, thay vì “operator works”.
- Đặt nhãn `a/b/c` đơn giản và map đến object thật trong `values`; không nhét logic dữ liệu vào ký tự marble.
- Giữ một `TestScheduler` mới cho mỗi test để tránh trạng thái lịch từ test khác.
- Chỉ assert điều thuộc phạm vi operator; không đặt kỳ vọng về backend authorization vào marble test.
- Nếu source cần được share giữa nhiều consumers, tạo một instance Observable ổn định thay vì factory gọi lại trong getter.
- Dùng snapshot VM theo **đúng query/frame**, tránh so nhầm những trạng thái đã bị thay.

## 30. Bài tập thực hành: kiểm thử lọc và kết hợp dữ liệu

Một trang Angular hiển thị thiết bị có dataset học tập:

| ID | Tên | `cityId` | `available` | Giá (VND/ngày) |
|---|---|---|---|---:|
| `E-14` | Xe đạp địa hình | `HCM` | `true` | 60.000 |
| `E-27` | Máy ảnh | `HN` | `true` | 120.000 |
| `E-31` | Ống kính | `HCM` | `false` | 45.000 |
| `E-42` | Máy khoan | `HCM` | `true` | 85.000 |

Giả sử backend có quyền trả dataset này cho user hiện hành. Các tình huống bên dưới **độc lập**; không cộng giá hoặc số lượng của nhiều snapshot thành một giao dịch.

### Phần A — Biến đổi và lọc

1. Viết `TestScheduler.run` kiểm tra `map` biến số ngày `1, 2, 3` thành tổng tiền ứng với đơn giá 60.000 VND/ngày. Với `'-a-b-c-|'`, đầu ra phải có các frame nào?
2. Với `'-a-b-c-d-|'` và giá trị `1,2,3,4`, dùng `filter(x => x % 2 === 0)`. Viết marble đầu ra, bao gồm `|`.
3. Với `'-a-b-c-d-e-f-|'` chứa `HCM,HCM,HN,HN,HCM,HCM`, viết output của `distinctUntilChanged()`. Vì sao lần HCM thứ ba trong chuỗi vẫn phát?
4. Hai query object `{text:' XE ',cityId:'HCM'}` và `{text:'xe',cityId:'HCM'}` có thể bị coi là trùng không? Viết comparator và marble test.
5. Với `scan(sum+x,0)` và input `2,3,5`, viết mọi giá trị được phát, không chỉ tổng cuối.
6. Với chuỗi từ khóa `' XE ' → 'xe' → ' MÁY ' → 'máy'`, so sánh `map(normalize) → distinct` và `distinct → map(normalize)`.

### Phần B — Kết hợp nhiều nguồn

7. `city$ = '-a---b----|'` với HCM/HN; `available$ = '---x---y--|'` với false/true. Viết ba snapshot và marble đầu ra của `combineLatest`.
8. `submit$ = '-a---b---c-|'`, `city$ = '---x---y----|'`. Dùng `withLatestFrom`: submit nào không phát, submit nào ghép HCM hoặc HN?
9. Với hai nguồn ở câu 7, viết output của `zip` và giải thích vì sao có **hai** tổ hợp thay vì ba.
10. Với hai nguồn ở câu 7, `forkJoin` phát lúc nào, phát bao nhiêu lần, dùng giá trị nào?
11. Nếu một nguồn của `forkJoin` trả `EMPTY` còn nguồn khác phát dữ liệu rồi complete, có kết quả `next` không? Viết test completion.
12. Nếu một nguồn không bao giờ complete, `forkJoin` có phát kết quả không? Phải kiểm tra điều gì về unsubscribe/timeout?
13. Vì sao `combineLatest([HTTP$, FormControl.valueChanges])` có thể chưa phát VM? Nêu hai giải pháp khác nhau tùy nguồn sự thật.
14. Một submit click đến trước khi filter phát lần đầu, `withLatestFrom` xử lý ra sao? Có “đợi” click đó không?

### Phần C — Dựng VM cho danh sách thiết bị

15. Viết `selectVisible(items,query)` lọc city, available rồi sort giá tăng; input mảng không được mutate.
16. Với HCM, `onlyAvailable=false`, API đã trả đủ bốn thiết bị, các ID xuất hiện theo thứ tự nào?
17. Với HCM, `onlyAvailable=true`, các ID và `count` là gì?
18. Với HN, `onlyAvailable=true`, các ID và `count` là gì?
19. Viết `equipmentListVm$(items$,filter$)` dùng `combineLatest`. Với timeline mục 23, VM phát ở frame nào?
20. Nếu items chưa có emission mà filter đã đổi hai lần, khi items cuối cùng đến thì query nào được sử dụng?
21. Nếu HTTP source complete sau một response nhưng `filter$` vẫn tiếp tục phát, `combineLatest` có tiếp tục cập nhật VM không? Vì sao?

### Phần D — Timing, lỗi và subscription

22. Viết test `expectObservable` và `expectSubscriptions` cho nguồn `'--a--b--c--|'` bị unsubscribe frame 7. Những giá trị nào được nhận?
23. `source$='-a--b--c---|'` và notifier phát ở frame 6. Viết output của `takeUntil` và giải thích vì sao notifier chỉ complete mà không next thì khác.
24. Viết test `debounceTime(3)` cho nguồn `'-a-b-----c------|'`. Giá trị nào bị bỏ, hai giá trị nào phát ở frame nào?
25. Viết test `combineLatest` khi một nguồn phát lỗi. Nó tự tạo `{status:'error'}` cho UI hay truyền error?
26. Giải thích vì sao `of([])` và `EMPTY` phải có hai test khác nhau khi dùng `forkJoin`.
27. Tạo hai consumers đọc một cold HTTP mock. Viết test số subscription trước và sau `shareReplay({bufferSize:1,refCount:true})`.
28. Dùng `HttpTestingController` kiểm tra method `GET`, `q=xe` và `city=HCM`; nêu những điều **marble test không thể chứng minh** về backend.

### Phần E — Chọn đúng bộ test cho dự án

29. Một `FormGroup` có city default là HCM, nhưng `valueChanges` chưa phát. Viết test kiểm tra `startWith` tạo snapshot ban đầu.
30. Một component `OnPush` dùng `vm$ | async`. Nêu cách kiểm thử DOM sau khi `filter$` đổi và cách dọn subscription.
31. Nếu test scheduler xanh nhưng mở route hai lần làm hai GET trùng, lỗi có thể nằm ở đâu? Bạn cần kiểm tra tầng nào tiếp?
32. Thiết kế một test phủ lỗi “nhấn Submit không nên phát thêm request chỉ vì user đổi city” và giải thích chọn `withLatestFrom` thay `combineLatest` ở command stream.

## 31. Tự đối chiếu đáp án và phép tính

**Biến đổi/lọc:** Input `'-a-b-c-|'` cho tổng tiền **60.000, 120.000, 180.000 VND** ở frame 1,3,5 và complete frame 7. Filter chẵn từ `'-a-b-c-d-|'` cho `'---b---d-|'` (2 ở frame 3, 4 ở frame 7). Distinct liên tiếp HCM/HN/HCM phát ở frame 1,5,9: `'-a---c---e---|'`. `scan(0)` với 2,3,5 cho **2,5,10**.

**Chuẩn hóa:** `' XE '` và `'xe'` tương đương **sau trim/lowercase**, không tương đương theo mặc định nếu là hai object riêng. `map(normalize)` trước `distinctUntilChanged` với string sẽ cho `xe,máy`; đặt `distinct` trước phép normalize có thể phát dữ liệu lặp.

**Kết hợp:** Với HCM ở frame 1, HN ở frame 5, false ở frame 3 và true ở frame 7, `combineLatest` cho `[HCM,false]` tại frame 3, `[HN,false]` tại frame 5, `[HN,true]` tại frame 7, complete frame 10: `'---u-v-w--|'`. `withLatestFrom` trên submit bỏ submit ở frame 1, nhận HCM ở frame 5 và HN ở frame 9: `'-----p---q-|'`. `zip` tạo cặp đầu tiên tại frame 3 và cặp thứ hai tại frame 7: `'---u---v--|'`. `forkJoin` chỉ phát bộ **[HN,true]** khi các nguồn đã complete ở frame 10: `'----------(z|)'`.

**Dữ liệu thiết bị:** HCM/all cho **E-31 (45.000), E-14 (60.000), E-42 (85.000)**, count 3. HCM/available cho **E-14, E-42**, count 2. HN/available cho **E-27**, count 1. Với case study timeline, VM phát ở frame **2, 6, 7** rồi complete frame 12; các frame tương ứng với số lượng **1, 3, 2** là ba snapshot, **không phải tổng 6 thiết bị**. Khi filter thay đổi trước lúc data đến, `combineLatest` chỉ phát sau khi có item đầu tiên và dùng **filter mới nhất**.

**Vòng đời:** Unsubscribe frame 7 của `'--a--b--c--|'` chỉ nhận a ở frame 2 và b ở frame 5, không nhận c ở frame 8. `takeUntil` có notifier `next` frame 6 sẽ complete ở frame 6; notifier chỉ complete rỗng thì không kích hoạt hủy. `debounceTime(3)` trên `'-a-b-----c------|'` bỏ a, phát b ở frame 6 và c ở frame 12. `forkJoin` với `EMPTY` complete không next; với nguồn không complete thì không phát bộ kết quả trong cửa sổ quan sát.

**Chọn phương pháp test:** `TestScheduler` chứng minh timing/value/subscription của pipeline, `FormControl` test chứng minh adapter input và initial value, `HttpTestingController` chứng minh URL/method/params và client HTTP cancellation, `TestBed` chứng minh template/DI/OnPush wiring. Không công cụ client nào trong số đó **tự chứng minh server đã kiểm tra quyền user/tenant** hoặc một HTTP unsubscribe đã rollback giao dịch backend.

## 32. Ghi nhớ

**Kiểm thử operator RxJS không chỉ là so mảng đầu ra.** Hãy khẳng định đúng **giá trị, frame, completion, error và subscription**. `map/filter/scan` kiểm tra biến đổi và lọc; `distinctUntilChanged` phải test comparator theo đúng nghĩa query; `combineLatest`, `withLatestFrom`, `zip`, `forkJoin` phải được test với **nhiều nguồn đến lệch thời điểm** để thấy rõ điểm khác nhau.

`TestScheduler.run()` giúp biểu diễn những điều đó bằng timeline xác định, không phải chờ timer thật. Dùng marble tests cho **logic luồng**, projector tests cho **logic dữ liệu**, `HttpTestingController` cho **HTTP thực ở client**, và `TestBed` cho **wiring Angular/Signals/NgRx/DOM**. Một bộ test có nhiều lớp rõ ràng sẽ dễ tìm lỗi hơn một test khổng lồ gộp tất cả.

Cuối cùng, khi một operator test xanh, vẫn phải hỏi **nguồn thật là cold hay hot, có replay không, ai subscribe, request cũ được hủy lúc nào và dữ liệu thuộc scope nào**. Sự chính xác của một pipeline reactive đến từ việc giữ đúng hợp đồng dữ liệu **và thời gian**, không chỉ từ việc dùng đúng tên operator.
