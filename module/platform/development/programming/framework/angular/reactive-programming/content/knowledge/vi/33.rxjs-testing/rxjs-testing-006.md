# Kiểm tra hành vi switchMap, concatMap, mergeMap và exhaustMap

Một màn hình Angular có ô tìm kiếm, nút lưu, chức năng tải nhiều tệp và một nút gửi biểu mẫu. Cả bốn đều nhận sự kiện từ người dùng và có thể mở một tác vụ bất đồng bộ. Tuy nhiên, **ý nghĩa nghiệp vụ của sự kiện mới khi tác vụ cũ vẫn đang chạy** hoàn toàn khác nhau:

- Tìm kiếm mới cần **thay thế** tìm kiếm cũ.
- Các bản ghi cần lưu theo thứ tự phải **xếp hàng**.
- Các tệp độc lập có thể **tải đồng thời**.
- Khi đã gửi một biểu mẫu không được gửi thêm lần nữa cho đến khi lần hiện tại hoàn tất.

RxJS cung cấp bốn toán tử ánh xạ sang Observable bên trong (higher-order mapping): `switchMap`, `concatMap`, `mergeMap` và `exhaustMap`. Chỉ nhớ định nghĩa của từng toán tử là chưa đủ: cần **kiểm thử emission, thứ tự, thời điểm subscription và teardown**, cũng như kiểm tra HTTP/NgRx integration để tránh những lỗi không xuất hiện trong một bài kiểm tra giá trị đơn giản.

Bài thuộc chương **Kiểm thử RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm là **kiểm tra hành vi của bốn operator dưới các sự kiện có thời điểm và tác vụ chồng lấn**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Observable ngoài (*outer*) và Observable bên trong (*inner*) khi dùng higher-order mapping.
2. Dự đoán output của `switchMap`, `concatMap`, `mergeMap` và `exhaustMap` khi outer phát lúc inner chưa hoàn tất.
3. Diễn giải **subscription window** của từng inner: bắt đầu, hoàn tất, bị hủy hoặc bị bỏ qua.
4. Dùng `TestScheduler.run` và marble syntax để kiểm thử thời gian ảo một cách xác định.
5. Viết `expectObservable(...)` cho emitted values/completion/error, và `expectSubscriptions(...)` cho lifetime.
6. Kiểm thử cancellation của `switchMap` khác với việc chỉ không hiển thị kết quả cũ.
7. Kiểm thử `concatMap` giữ thứ tự, chờ inner hoàn tất và rủi ro backlog.
8. Kiểm thử `mergeMap` chạy song song, có thể đảo thứ tự kết quả và tùy chọn giới hạn concurrency.
9. Kiểm thử `exhaustMap` bỏ sự kiện khi inner bận, **không** xếp hàng hay replay.
10. Kiểm tra error boundary, outer completion, inner không hoàn tất và unsubscribe do consumer.
11. Viết integration test Angular với `HttpTestingController` để phân biệt số HTTP, trạng thái `cancelled` và emission.
12. Liên hệ với NgRx Effects và Signals mà không trộn responsibilities của reducer, network và UI.
13. Lựa chọn operator dựa trên **contract nghiệp vụ**, không chỉ dựa trên việc test hiện tại đang xanh.

## 2. Higher-order Observable: cùng phép map, bốn chính sách

Một pipeline điển hình:

```ts
source$.pipe(
  switchMap(command => api.run(command)),
);
```

`source$` phát command A, B, C. Hàm `api.run(command)` trả **inner Observable** cho mỗi command. Toán tử flattening quyết định các inner này có thể cùng hoạt động không và phải làm gì khi command mới đến.

| Operator | Khi outer phát B mà inner A chưa xong | Xử lý A | Xử lý B | Kết quả dễ quan sát |
| --- | --- | --- | --- | --- |
| `switchMap` | Thay inner hiện hành | **Unsubscribe A** | Subscribe B ngay | Chỉ theo dõi inner mới nhất từ thời điểm thay |
| `concatMap` | Xếp B vào hàng chờ | Tiếp tục A | Đợi A hoàn tất mới subscribe B | Theo thứ tự nhận lệnh |
| `mergeMap` | Mở thêm inner | Tiếp tục A | Subscribe B ngay | Concurrent; kết quả có thể đảo thứ tự |
| `exhaustMap` | Đang bận | Tiếp tục A | **Bị bỏ qua** | Không có backlog, chỉ nhận khi rảnh |

**Điểm cần phân biệt:**

- **Unsubscribe** không đồng nghĩa backend rollback. Với HTTP GET, việc unsubscribe thường có thể abort phía client; server vẫn có thể đã nhận request.
- **Bỏ qua** trong `exhaustMap` là không subscribe inner của B, chứ không phải subscribe rồi hủy.
- **Xếp hàng** trong `concatMap` chỉ xảy ra khi có inner đang hoạt động. Không có giới hạn queue mặc định nên một nguồn nhanh có thể gây backlog.
- **Merge** không hứa thứ tự hoàn tất giống thứ tự đầu vào. `mergeMap(project, concurrent)` có thể giới hạn số inner đồng thời.

### 2.1. Một sơ đồ thời gian đơn giản

```mermaid
flowchart TD
    S[Outer emits command B] --> D{Inner A đang chạy?}
    D -->|Không| N[Subscribe inner B]
    D -->|Có| M{Chọn policy}
    M --> SW[switchMap: unsubscribe A, subscribe B]
    M --> CO[concatMap: queue B, chờ A complete]
    M --> ME[mergeMap: subscribe B song song A]
    M --> EX[exhaustMap: bỏ B, không subscribe]
```

Điều kiện “A đang chạy” nghĩa là **subscription A chưa kết thúc**. A có thể đã phát một hoặc nhiều giá trị nhưng chưa complete; điều đó vẫn ảnh hưởng policy. Đừng coi “đã có một response value” là chắc inner hoàn tất nếu inner là streaming Observable.

## 3. Một lịch thử thống nhất cho cả bốn operator

Để so sánh công bằng, dùng **cùng outer emissions và cùng độ dài inner**:

```text
Outer timeline (TestScheduler.run, mỗi "-" = 1 frame):
a--b-----c----|
0  3     9    14

Với mỗi command, inner riêng:
-----x|
     phát tại +5, complete tại +6
```

Như vậy:

- A đến ở frame **0**, nếu được subscribe sẽ phát A ở frame 5, hoàn tất frame 6.
- B đến ở frame **3**, nếu subscribe ngay sẽ phát B ở frame 8, hoàn tất frame 9.
- C đến ở frame **9**, nếu subscribe ngay sẽ phát C ở frame 14, hoàn tất frame 15.
- Outer complete ở frame **14**.

Đây là **thời gian ảo**, không phải mili giây thật. Trong `TestScheduler.run`, mỗi dấu `-` thường tương ứng **một frame**; khi dùng `time()` hoặc marbles có số lượng ký tự khác, phải tính theo cú pháp hiện hành.

### 3.1. Bảng kết quả dự đoán

| Operator | Inner thật sự subscribe | Giá trị được phát (frame) | Output complete |
| --- | --- | --- | --- |
| `switchMap` | A: 0–3; B: 3–9; C: 9–15 | B@8, C@14 | 15 |
| `concatMap` | A: 0–6; B: 6–12; C: 12–18 | A@5, B@11, C@17 | 18 |
| `mergeMap` | A: 0–6; B: 3–9; C: 9–15 | A@5, B@8, C@14 | 15 |
| `exhaustMap` | A: 0–6; B: bỏ; C: 9–15 | A@5, C@14 | 15 |

**Đừng suy sai kết quả của switchMap:** B đã phát tại frame 8 **trước** khi C xuất hiện frame 9, nên B vẫn đến người nhận. `switchMap` không “xóa lại” kết quả đã phát; nó chỉ ngắt inner cũ kể từ lúc inner mới được chọn.

### 3.2. Lịch trong marble notation

```text
source:
a--b-----c----|

switchMap:
--------b-----c|

concatMap:
-----a-----b-----c|

mergeMap:
-----a--b-----c|

exhaustMap:
-----a--------c|
```

Các kết quả này là **bốn output stream độc lập trên cùng fixture**, không phải bốn luồng được chạy cùng lúc và cộng dồn vào một state.

## 4. TestScheduler.run: setup test RxJS đúng cách

`TestScheduler` từ `rxjs/testing` cho phép dùng thời gian ảo. Trong `run(callback)`, helper `hot` tạo một nguồn đã có lịch emissions tương đối với subscription point; `cold` tạo một inner bắt đầu tính thời gian từ lúc được subscribe.

### 4.1. Import và test đơn giản

```ts
import { TestScheduler } from 'rxjs/testing';
import { map } from 'rxjs';

describe('RxJS marble testing basics', () => {
  it('map giữ lịch phát của source', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('--a--b|', {
        a: 1,
        b: 2,
      });

      const result$ = source$.pipe(
        map(value => value * 10),
      );

      expectObservable(result$).toBe('--x--y|', {
        x: 10,
        y: 20,
      });
    });
  });
});
```

Một `TestScheduler` mới trong mỗi test giúp tránh trạng thái hoặc virtual-time jobs của test khác ảnh hưởng kết quả. Callback assertion dùng matcher của Jasmine; với Jest/Vitest có thể dùng matcher tương ứng theo runner dự án.

### 4.2. Cú pháp marble cần nhớ

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `-` | Một frame thời gian ảo |
| `a`, `b`, `x` | Một next emission tại vị trí ký tự |
| `|` | Observable complete |
| `#` | Observable error |
| `(...)` | Nhiều notifications cùng frame; cần lưu ý cách ký tự nhóm ảnh hưởng timeline |
| `^` | Thời điểm subscribe trong subscription marble |
| `!` | Thời điểm unsubscribe trong subscription marble |
| `hot('...')` | Emissions có lịch chung, độc lập thời điểm subscription của mỗi observer |
| `cold('...')` | Emissions tính từ lúc mỗi subscription bắt đầu |
| `expectObservable(result$).toBe(...)` | Kiểm tra output notifications |
| `expectSubscriptions(inner$.subscriptions).toBe(...)` | Kiểm tra actual subscription windows |

Ví dụ `hot('--a--b|')` phát A/B vào các frame cố định; `cold('--x|')` phát X sau 2 frames kể từ **lúc inner được subscribe**. Vì vậy cùng một cold inner template được subscribe ở frame 0 và frame 3 sẽ cho kết quả ở frame 2 và frame 5 tương ứng.

### 4.3. Test giá trị chưa đủ nếu mục tiêu là cancellation

```ts
expectObservable(result$).toBe('--------b-----c|', {
  b: 'B',
  c: 'C',
});
```

Assertion này kiểm tra output nhưng **không trực tiếp chứng minh** inner A bị unsubscribe tại frame 3. Một implementation lọc kết quả muộn theo ID có thể tạo output giống vậy dù vẫn để HTTP A chạy. Để test subscription semantics, kiểm tra thêm `expectSubscriptions`; với Angular HTTP thật, kiểm tra `TestRequest.cancelled`.

### 4.4. Không dùng `setTimeout` thật khi có thể dùng scheduler

```ts
// Không nên test switchMap bằng delay thật:
await new Promise(resolve => setTimeout(resolve, 500));
```

Test dùng real time chậm và dễ flaky khi CI tải nặng. Marble tests mô phỏng chính xác thứ tự/scheduler do `TestScheduler` kiểm soát. Tuy nhiên, Observable dựa trên **native Promise/async function hoặc timer ngoài RxJS scheduler** không tự động được điều khiển hoàn toàn bởi TestScheduler; cần chọn loại test/hệ thống giả lập phù hợp.

## 5. Case chuẩn: kiểm thử switchMap

`switchMap` phù hợp với latest-only GET search: khi người dùng nhập query mới, inner GET cũ bị unsubscribe.

### 5.1. Test emissions và subscription window

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('switchMap hủy A, giữ B đã phát và chuyển sang C', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source$ = hot('a--b-----c----|', {
      a: 'a',
      b: 'b',
      c: 'c',
    });

    const a$ = cold('-----a|');
    const b$ = cold('-----b|');
    const c$ = cold('-----c|');

    const inner = { a: a$, b: b$, c: c$ };

    const result$ = source$.pipe(
      switchMap(key => inner[key as keyof typeof inner]),
    );

    expectObservable(result$).toBe('--------b-----c|');

    expectSubscriptions(a$.subscriptions).toBe('^--!');
    expectSubscriptions(b$.subscriptions).toBe('---^-----!');
    expectSubscriptions(c$.subscriptions)
      .toBe('---------^-----!');
  });
});
```

**Diễn giải chi tiết:**

- A subscribe ở 0, nhưng B xuất hiện ở 3 → A unsubscribe tại 3, trước next dự định ở 5.
- B subscribe ở 3, phát ở 8, hoàn tất ở 9.
- C subscribe ở 9 và phát ở 14; outer cũng complete ở 14, nhưng inner C còn đến frame 15 nên output complete ở 15.
- `b$` được kết thúc ở frame 9. Không có chuyện `switchMap` gỡ notification B đã tới ở frame 8.

### 5.2. Khi một emission cũ đã tới trước request mới

Một timeline khác:

```text
source: a------b----|
inner:  --x|
A output: frame 2
B đến: frame 7
```

Output A ở frame 2 là **hợp lệ** vì lúc đó B chưa xuất hiện. Nếu yêu cầu UX “không bao giờ hiển thị bất cứ dữ liệu cũ nào sau khi user đổi input”, cần đảm bảo reducer/VM xóa hoặc gắn data key khi B đến. `switchMap` chỉ bảo đảm **các phát ra trong tương lai** của A không tiếp tục đến subscription hiện hành.

### 5.3. Quan sát hủy bằng `finalize`

```ts
import { Subject, finalize, switchMap } from 'rxjs';

it('switchMap teardown inner A khi có B', () => {
  const commands$ = new Subject<'A' | 'B'>();
  const innerA$ = new Subject<string>();
  const innerB$ = new Subject<string>();
  const cleaned: string[] = [];
  const seen: string[] = [];

  const sub = commands$.pipe(
    switchMap(key =>
      (key === 'A' ? innerA$ : innerB$).pipe(
        finalize(() => cleaned.push(key)),
      ),
    ),
  ).subscribe(value => seen.push(value));

  commands$.next('A');
  innerA$.next('A-1');

  commands$.next('B');

  expect(cleaned).toEqual(['A']);

  innerA$.next('A-2');
  innerB$.next('B-1');

  expect(seen).toEqual(['A-1', 'B-1']);

  sub.unsubscribe();
  expect(cleaned).toEqual(['A', 'B']);
});
```

`finalize` chạy khi inner complete, error **hoặc unsubscribe**. Vì vậy riêng `finalize` không nói lý do teardown nếu không biết timeline; trong test này A chưa complete/error nên có thể suy nó bị hủy khi B đến.

### 5.4. `switchMap` hủy subscription, không hủy giao dịch server

Với `HttpClient.get`, unsub thường làm request bị abort phía client. Với `HttpClient.post` tạo đơn thuê, unsub không chứng minh backend chưa ghi đơn. Nếu bấm “Thanh toán” hai lần và dùng `switchMap`, việc ngắt POST trước có thể tạo UI sai hoặc retry gây ghi trùng. Test RxJS phải đi cùng contract nghiệp vụ.

## 6. Case chuẩn: kiểm thử concatMap

`concatMap` **xếp hàng mọi emission** và subscribe lần lượt vào từng inner. Đây là lựa chọn khi từng command cần được xử lý đủ và **theo thứ tự**, ví dụ lưu các thao tác chỉnh sửa có phụ thuộc nhau.

### 6.1. Emissions giữ thứ tự dù command đến khi busy

```ts
import { concatMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('concatMap xếp B và C sau A', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source$ = hot('a--b-----c----|');

    const a$ = cold('-----a|');
    const b$ = cold('-----b|');
    const c$ = cold('-----c|');
    const inner = { a: a$, b: b$, c: c$ };

    const result$ = source$.pipe(
      concatMap(key => inner[key as keyof typeof inner]),
    );

    expectObservable(result$)
      .toBe('-----a-----b-----c|');

    expectSubscriptions(a$.subscriptions)
      .toBe('^-----!');
    expectSubscriptions(b$.subscriptions)
      .toBe('------^-----!');
    expectSubscriptions(c$.subscriptions)
      .toBe('------------^-----!');
  });
});
```

Các lần subscribe:

- A mở ở 0, hoàn tất 6.
- B **đến ở 3 nhưng chờ tới 6** mới subscribe; phát B ở 11, complete 12.
- C **đến ở 9 nhưng chờ tới 12** mới subscribe; phát C ở 17, complete 18.
- Outer complete ở 14, nhưng output **đợi queue/inner kết thúc** nên complete ở 18.

### 6.2. Vì sao cần test subscription, không chỉ output order?

Một implementation dùng `mergeMap` kết hợp buffer/sort output có thể vô tình trả A/B/C đúng thứ tự nhưng **đã gọi HTTP B/C song song**. Nếu nghiệp vụ yêu cầu “lệnh cập nhật B chỉ bắt đầu sau khi server xác nhận A”, output order chưa đủ. `expectSubscriptions` hoặc một spy API call-order cần chứng minh B chưa được subscribe khi A pending.

### 6.3. Nếu inner A không complete, B sẽ chờ vô hạn

```ts
import { concatMap, NEVER, Subject } from 'rxjs';

it('concatMap không subscribe B khi A không hoàn tất', () => {
  const commands$ = new Subject<'A' | 'B'>();
  const calls: string[] = [];

  const sub = commands$.pipe(
    concatMap(key => {
      calls.push(key);
      return key === 'A' ? NEVER : ['B-result'];
    }),
  ).subscribe();

  commands$.next('A');
  commands$.next('B');

  expect(calls).toEqual(['A']); // B còn nằm trong queue.

  sub.unsubscribe();
});
```

`NEVER` không phát và không complete. Trong `concatMap`, projection của B **chưa được gọi** khi B còn ở queue. Nếu inner A là một WebSocket/event stream không bao giờ hoàn tất, `concatMap` có thể ngăn mọi công việc phía sau vô thời hạn.

### 6.4. Nguy cơ queue tích lũy

Khi source phát 100 lệnh/giây mà mỗi inner mất 1 giây, `concatMap` có thể tích lũy một hàng chờ dài. Không dùng nó như giải pháp throughput tự động. Cần throttle/batch/backpressure policy, giới hạn queue hoặc thay mô hình nghiệp vụ nếu workload lớn. Test nên kiểm tra **ngưỡng chấp nhận**, không chỉ ba event A/B/C.

## 7. Case chuẩn: kiểm thử mergeMap

`mergeMap` subscribe các inner ngay khi outer phát, có thể chạy song song. Kết quả ra **theo thời điểm từng inner phát**, không theo thứ tự command.

### 7.1. Ba inner cùng tồn tại khi cần

```ts
import { mergeMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('mergeMap chạy A, B, C đồng thời theo lịch nguồn', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source$ = hot('a--b-----c----|');

    const a$ = cold('-----a|');
    const b$ = cold('-----b|');
    const c$ = cold('-----c|');
    const inner = { a: a$, b: b$, c: c$ };

    const result$ = source$.pipe(
      mergeMap(key => inner[key as keyof typeof inner]),
    );

    expectObservable(result$).toBe('-----a--b-----c|');

    expectSubscriptions(a$.subscriptions).toBe('^-----!');
    expectSubscriptions(b$.subscriptions).toBe('---^-----!');
    expectSubscriptions(c$.subscriptions)
      .toBe('---------^-----!');
  });
});
```

A và B cùng active trong các frame 3–6. `mergeMap` không hủy A khi B đến, cũng không chờ A xong mới subscribe B.

### 7.2. Kết quả có thể đảo thứ tự

```ts
it('mergeMap phát B trước A nếu inner B nhanh hơn', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const commands$ = hot('a-b---|');

    const slowA$ = cold('------a|');
    const fastB$ = cold('--b|');

    const result$ = commands$.pipe(
      mergeMap(key => key === 'a' ? slowA$ : fastB$),
    );

    // B ở frame 4; A ở frame 6.
    // Outer complete ở frame 6, A complete ở frame 7.
    expectObservable(result$).toBe('----b-a|');
  });
});
```

Nếu UI lưu kết quả của nhiều “last write wins” commands vào **cùng một field** theo thứ tự hoàn tất, A có thể ghi đè B dù B là thao tác mới hơn. Với các tác vụ độc lập (tải nhiều tệp, gửi telemetry không phụ thuộc thứ tự), đây có thể là hành vi đúng; với tìm kiếm latest-only, thường không đúng.

### 7.3. Giới hạn concurrency có chủ đích

```ts
it('mergeMap(..., 2) chỉ mở tối đa hai inner', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source$ = hot('abc------|');

    const a$ = cold('----a|');
    const b$ = cold('----b|');
    const c$ = cold('----c|');
    const inner = { a: a$, b: b$, c: c$ };

    const result$ = source$.pipe(
      mergeMap(key => inner[key as keyof typeof inner], 2),
    );

    expectObservable(result$).toBe('----ab---c|');
    expectSubscriptions(a$.subscriptions).toBe('^----!');
    expectSubscriptions(b$.subscriptions).toBe('-^----!');
    expectSubscriptions(c$.subscriptions)
      .toBe('-----^----!');
  });
});
```

Ở frame 2, đã có hai inner A/B, nên C vào hàng đợi của `mergeMap` với `concurrent=2`. Khi A complete ở frame 5, C mới subscribe. Đây là **giới hạn số inner active**, không phải giới hạn tổng số queued commands. Nếu source phát quá nhanh, queue vẫn có thể phình.

### 7.4. Ngữ nghĩa lỗi trong song song

Một inner B error không được xử lý có thể làm **cả result Observable error**, khiến những inner A/C còn active bị unsubscribe. Nếu muốn ghi nhận lỗi của từng file độc lập và để các file khác tiếp tục, cần `catchError` **bên trong mỗi inner** và chuyển lỗi thành giá trị/trạng thái có nghĩa. Bài sẽ kiểm tra kỹ ở mục 11.

## 8. Case chuẩn: kiểm thử exhaustMap

`exhaustMap` nghe lệnh mới **chỉ khi không có inner đang hoạt động**. Trong thời gian một tác vụ còn pending, các lệnh tiếp theo bị bỏ qua; không có queue để phát lại sau khi tác vụ hoàn tất.

### 8.1. B đến khi A đang chạy nên bị bỏ; C đến sau A được nhận

```ts
import { exhaustMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('exhaustMap bỏ B khi A bận và nhận C khi đã rảnh', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source$ = hot('a--b-----c----|');

    const a$ = cold('-----a|');
    const b$ = cold('-----b|');
    const c$ = cold('-----c|');

    const inner = { a: a$, b: b$, c: c$ };

    const result$ = source$.pipe(
      exhaustMap(key => inner[key as keyof typeof inner]),
    );

    expectObservable(result$).toBe('-----a--------c|');

    expectSubscriptions(a$.subscriptions).toBe('^-----!');
    expectSubscriptions(b$.subscriptions).toBe([]);
    expectSubscriptions(c$.subscriptions)
      .toBe('---------^-----!');
  });
});
```

**Kết quả:**

- A subscribe ở frame 0, phát A ở 5, complete ở 6.
- B xuất hiện ở frame 3 **trong khi A chưa complete**; không có subscription B.
- C xuất hiện ở frame 9, sau khi A kết thúc, nên C được nhận.
- `expectSubscriptions(b$.subscriptions).toBe([])` là bằng chứng trực tiếp B **chưa từng** được subscribe.

### 8.2. `exhaustMap` không phải `debounceTime`

- `debounceTime` đợi khoảng im lặng rồi phát sự kiện cuối; nó có thể bỏ những emissions quá gần nhau theo thời gian.
- `exhaustMap` bỏ sự kiện dựa trên **trạng thái inner đang active**, không dựa trên một khoảng thời gian cố định.
- Nếu inner hoàn tất nhanh, sự kiện mới được nhận nhanh. Nếu inner `NEVER` complete, mọi sự kiện sau khi A bắt đầu đều bị bỏ cho tới khi subscription bị hủy.
- Không có “giữ B mới nhất” như `switchMap` hoặc “xếp B vào queue” như `concatMap`.

### 8.3. Test lệnh bị bỏ không tự chạy lại

```ts
import { Subject, exhaustMap, of } from 'rxjs';

it('exhaustMap không lưu lệnh B để chạy sau A', () => {
  const actions$ = new Subject<'A' | 'B'>();
  const requestA$ = new Subject<string>();
  const calls: string[] = [];
  const values: string[] = [];

  const sub = actions$.pipe(
    exhaustMap(action => {
      calls.push(action);
      return action === 'A' ? requestA$ : of('B-done');
    }),
  ).subscribe(value => values.push(value));

  actions$.next('A');
  actions$.next('B');

  expect(calls).toEqual(['A']);

  requestA$.next('A-done');
  requestA$.complete();

  expect(values).toEqual(['A-done']);

  // B không được replay sau khi A complete.
  expect(calls).toEqual(['A']);

  actions$.next('B');
  expect(calls).toEqual(['A', 'B']);
  expect(values).toEqual(['A-done', 'B-done']);

  sub.unsubscribe();
});
```

Test chỉ dùng Subject và synchronous `of`, nhưng xác thực rất rõ điểm mà người học hay nhầm: B bị bỏ, không còn nằm trong hàng đợi để thực hiện sau A.

### 8.4. Khi nào `exhaustMap` hợp lý cho submit?

Nó có thể giúp **chặn double-click** khi một POST tạo đơn đang pending. Tuy nhiên:

1. POST có thể đã hoàn tất ở backend dù client mất response.
2. Sau error/complete, `exhaustMap` lại rảnh và sẽ nhận click tiếp theo.
3. Nếu người dùng refresh trang, subscription cũ không còn; UI mới có thể gửi lại.
4. Nếu backend không thực thi idempotency, hai lần submit ở các phiên khác nhau vẫn có thể tạo hai bản ghi.

Do đó test phía client cần được bổ sung bằng **state machine/guard, idempotency key và backend contract**. Không coi `exhaustMap` tự nó là cơ chế chống ghi trùng tuyệt đối.

## 9. Bảng kiểm chứng đầy đủ trên cùng lịch A/B/C

Có thể chạy bốn cases cùng một nhóm dữ kiện bằng helper khởi tạo TestScheduler cho từng test. Tách từng `it` có ích khi lỗi: tên test chỉ thẳng policy bị sai.

### 9.1. Kết quả theo frame

Outer: `a--b-----c----|` — A@0, B@3, C@9, complete@14.

| Operator | A có phát không? | B có phát không? | C có phát không? | Ai bị hủy hoặc bỏ? |
| --- | --- | --- | --- | --- |
| `switchMap` | Không | Có, @8 | Có, @14 | A unsubscribe @3 |
| `concatMap` | Có, @5 | Có, @11 | Có, @17 | Không bị bỏ; B/C chờ |
| `mergeMap` | Có, @5 | Có, @8 | Có, @14 | Không bị hủy/bỏ |
| `exhaustMap` | Có, @5 | Không | Có, @14 | B không subscribe |

### 9.2. So sánh vòng đời inner

```text
TIME  0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18
OUTER A     B           C              complete at 14

switchMap:
  A    [---------unsubscribe at 3
  B          [-------------complete at 9
  C                            [--------------complete at 15

concatMap:
  A    [-----------------complete at 6
  B                      [-----------------complete at 12
  C                                        [----------------complete at 18

mergeMap:
  A    [-----------------complete at 6
  B          [-----------------complete at 9
  C                            [--------------complete at 15

exhaustMap:
  A    [-----------------complete at 6
  B          (ignored)
  C                            [--------------complete at 15
```

Sơ đồ khoảng hoạt động ở trên có tính minh họa; **source of truth cho thời gian chính xác** là bảng frame ở mục 3 và các `expectSubscriptions` trong test. Không dùng độ dài dấu gạch ASCII trong sơ đồ này để tính giờ ảo.

### 9.3. Một bộ test regression nên kiểm tra điều gì?

| Thuộc tính | switch | concat | merge | exhaust |
| --- | --- | --- | --- | --- |
| Output values | B, C | A, B, C | A, B, C | A, C |
| Đúng thời điểm next | B@8, C@14 | 5, 11, 17 | 5, 8, 14 | 5, 14 |
| Inner A cancellation | Có | Không | Không | Không |
| B subscribe ngay @3 | Có | Không | Có | **Không** |
| B có được xử lý sau khi A complete? | Đã nhận ngay | **Có, ở 6** | Đã nhận ngay | **Không** |
| Có chờ inner sau outer complete? | Có (C) | Có (C đang xếp hàng) | Có (C) | Có (C) |
| Thứ tự kết quả luôn theo command? | Không phải mục tiêu | Có | Không | Chỉ với các command được nhận |

Chọn một dòng contract nghiệp vụ rồi viết test xác thực nó; đừng chỉ đổi tên operator và coi mọi output mong muốn là như nhau.

## 10. Khi inner nhanh/chậm khác nhau: một test đối chiếu đáng giá

Tạo outer `a-b---|`:

- A đến ở frame 0, inner A phát ở +6, complete ở +7.
- B đến ở frame 2, inner B phát ở +2, complete ở +3.
- Outer complete ở frame 6.

Các operator cho khác biệt rõ hơn:

| Operator | Output | Vì sao |
| --- | --- | --- |
| `switchMap` | B@4, complete@6 | A bị hủy ở 2; B hoàn tất ở 5, outer hoàn tất ở 6 |
| `concatMap` | A@6, B@9, complete@10 | B đợi A complete@7 rồi mới chạy |
| `mergeMap` | B@4, A@6, complete@7 | B nhanh hơn A nên phát trước |
| `exhaustMap` | A@6, complete@7 | B đến lúc A bận nên bị bỏ |

### 10.1. Code test bảng thời gian

```ts
import {
  switchMap,
  concatMap,
  mergeMap,
  exhaustMap,
} from 'rxjs';
import type { Observable } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('bốn policy khác nhau khi inner B nhanh hơn A', () => {
  type RunPolicy = (
    source$: Observable<string>,
    slowA$: Observable<string>,
    fastB$: Observable<string>,
  ) => Observable<string>;

  const cases: ReadonlyArray<{
    name: string;
    expected: string;
    run: RunPolicy;
  }> = [
    {
      name: 'switch',
      expected: '----b-|',
      run: (source$, a$, b$) => source$.pipe(
        switchMap(key => key === 'a' ? a$ : b$),
      ),
    },
    {
      name: 'concat',
      expected: '------a--b|',
      run: (source$, a$, b$) => source$.pipe(
        concatMap(key => key === 'a' ? a$ : b$),
      ),
    },
    {
      name: 'merge',
      expected: '----b-a|',
      run: (source$, a$, b$) => source$.pipe(
        mergeMap(key => key === 'a' ? a$ : b$),
      ),
    },
    {
      name: 'exhaust',
      expected: '------a|',
      run: (source$, a$, b$) => source$.pipe(
        exhaustMap(key => key === 'a' ? a$ : b$),
      ),
    },
  ];

  for (const item of cases) {
    // Mỗi lần chạy scheduler là một timeline độc lập.
    const scheduler = new TestScheduler((a, e) => {
      expect(a).toEqual(e);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      const source$ = hot('a-b---|');
      const slowA$ = cold('------a|');
      const fastB$ = cold('--b|');

      const result$ = item.run(source$, slowA$, fastB$);

      expectObservable(result$).toBe(item.expected);
    });
  }
});
```

**Ghi chú TypeScript:** Mỗi case cung cấp một wrapper `run` có chữ ký `RunPolicy` chung thay vì gom trực tiếp các operator generic/overloaded vào một mảng rồi gọi `item.op(...)`. Cách này tương thích hơn với TypeScript strict, không cần ép kiểu `any` và vẫn giữ mỗi `TestScheduler` độc lập.

### 10.2. Phân biệt completion và emission

Trong timeline này, outer complete ở frame 6. Với `mergeMap`, A cũng phát frame 6 nhưng inner A chưa complete cho tới frame 7, nên output complete ở frame 7. `concatMap` còn B trong queue, nên complete ở frame 10. Đây là bằng chứng **outer complete không tự động unsubscribe inner hoặc xóa hàng đợi**.

## 11. Test error boundary: lỗi của một inner ảnh hưởng pipeline thế nào?

Một HTTP request hoặc inner Observable có thể error. Vị trí `catchError` quyết định outer stream còn sống để nhận command khác hay không.

### 11.1. Catch error bên trong từng inner

```ts
import { catchError, of, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('inner catchError giữ outer sống sau lỗi A', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const source$ = hot('a---b---|');

    const result$ = source$.pipe(
      switchMap(key =>
        (key === 'a'
          ? cold('--#', undefined, new Error('A-failed'))
          : cold('--x|', { x: 'B-ok' })
        ).pipe(
          catchError(() => of('A-error')),
        ),
      ),
    );

    // A error tại frame 2, được map thành next "error".
    // B đến frame 4, phát B-ok tại frame 6.
    // Outer complete ở frame 8.
    expectObservable(result$).toBe('--e---x-|', {
      e: 'A-error',
      x: 'B-ok',
    });
  });
});
```

`catchError` ở trong inner giữ subscription **outer `source$`** hoạt động. Error A không khiến lệnh B bị mất.

### 11.2. Catch error bên ngoài có thể kết thúc cả workflow

```ts
// Dễ sai nếu mong tiếp tục nghe command:
const result$ = commands$.pipe(
  switchMap(cmd => api.run(cmd)),
  catchError(() => of({ status: 'error' })),
);
```

Sau error, `catchError` thay pipeline lỗi bằng một Observable chỉ phát error object rồi **complete**; subscription outer gốc không còn tiếp tục nhận các command tới sau. Nếu muốn tiếp tục nhận lệnh, catch error trong inner mapping; hoặc thiết kế một outer retry/re-subscription policy rõ ràng (cẩn thận tác dụng với nguồn hot).

### 11.3. `mergeMap`: lỗi một inner mặc định hủy các inner khác

```ts
it('mergeMap error chưa catch làm result error và ngắt peer', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source$ = hot('ab------|');

    const a$ = cold('------a|'); // A dự định phát frame 6.
    const b$ = cold('--#', undefined, 'B-fail');
    const inner = { a: a$, b: b$ };

    const result$ = source$.pipe(
      mergeMap(key => inner[key as keyof typeof inner]),
    );

    // B đến frame 1, error sau 2 frames => frame 3.
    expectObservable(result$).toBe('---#', undefined,
      'B-fail');

    // A bị unsubscribe ở frame 3 trước khi phát.
    expectSubscriptions(a$.subscriptions).toBe('^--!');
    expectSubscriptions(b$.subscriptions).toBe('-^-!');
  });
});
```

Ở đây test kiểm tra error của cả result và teardown peer. `mergeMap` không tự cô lập lỗi giữa các task độc lập; để các file upload khác tiếp tục sau một file lỗi, **bắt lỗi bên trong mỗi inner và phát một result mang trạng thái lỗi**.

### 11.4. `concatMap`: lỗi A có thể làm mất queue

Nếu A error không được catch, result error ngay và B/C đang chờ **không được subscribe**. Khi business yêu cầu mọi command được xử lý, cần xử lý lỗi A thành một outcome và cho phép queue tiếp tục. Nhưng nếu lỗi A khiến trạng thái của command sau không còn hợp lệ, dừng cả queue có thể là **chính sách đúng**. Test phải nêu kỳ vọng nghiệp vụ.

### 11.5. `exhaustMap`: một inner error phải được xử lý theo workflow

Trong submit button flow, nếu request A lỗi và error không được catch, subscription ngoài có thể error/stop, những click tiếp theo không được lắng nghe. Nếu catch error trong inner, outer tiếp tục và click mới có thể được nhận. Với POST kết quả chưa rõ, việc cho phép click lại **không đồng nghĩa** nên tạo intent mới: cần trạng thái `unknown` và idempotent retry.

## 12. Outer complete, inner complete và unsubscribe: ba thời điểm khác nhau

Một test hiệu quả phải nêu rõ **ai complete, ai unsubscribe và khi nào**.

### 12.1. Outer complete không lập tức hủy inner

```ts
import { switchMap } from 'rxjs';

it('switchMap đợi inner hiện hành hoàn tất sau outer complete', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const source$ = hot('a-|'); // A frame 0, outer complete frame 2.
    const inner$ = cold('----x|'); // x frame 4, complete frame 5.

    const result$ = source$.pipe(switchMap(() => inner$));

    expectObservable(result$).toBe('----x|');
  });
});
```

Bốn flattening operators đều có thể đợi những inner **đã được nhận/subscribed** kết thúc trước khi output complete. Điểm khác nhau là `concatMap` còn queue, `mergeMap` có nhiều inner, `exhaustMap` bỏ các command tới lúc busy, còn `switchMap` chỉ giữ inner hiện hành.

### 12.2. Unsubscribe của consumer cắt toàn bộ chuỗi

```ts
it('unsubscribe consumer hủy inner dù outer chưa complete', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source$ = hot('a----------b----|');
    const inner$ = cold('------x|');

    const result$ = source$.pipe(
      switchMap(() => inner$),
    );

    // Subscriber ngắt tại frame 4, trước next của inner.
    expectObservable(result$, '^---!').toBe('');
    expectSubscriptions(inner$.subscriptions).toBe('^---!');
  });
});
```

Trong subscription marbles, `^---!` nghĩa là subscribe ở frame 0, unsubscribe ở frame 4. Khi Angular component bị destroy và `takeUntilDestroyed`/`AsyncPipe` hủy subscription, inner hiện hành cũng bị hủy theo chain, trừ khi có một nguồn shared/hot được quản lý bởi owner khác.

### 12.3. Inner `NEVER` và các policy

- `switchMap`: `NEVER` của A sẽ bị hủy khi B tới; nếu **không có B**, output không thể complete chừng nào inner hiện hành còn `NEVER`.
- `concatMap`: inner A là `NEVER` sẽ khóa mọi command đợi phía sau và output không complete.
- `mergeMap`: một inner `NEVER` không chặn inner khác phát nhưng có thể khiến output không complete và giữ tài nguyên.
- `exhaustMap`: inner `NEVER` khiến mọi lệnh tiếp theo bị bỏ chừng nào inner chưa teardown.

Với các streaming inner không hoàn tất (WebSocket, sự kiện UI), hãy chọn operator theo lifecycle thực sự, không lấy giả định HTTP one-shot áp dụng máy móc.

## 13. Test Angular HttpClient: kiểm chứng hành vi thật ở tầng request

Marble tests xác nhận ngữ nghĩa RxJS với cold/hot Observables giả lập. Nhưng khi operator được dùng với `HttpClient`, ta còn muốn biết:

- Request nào **được tạo**?
- Request nào đang **pending**?
- Request nào bị **cancelled** phía client?
- B có bị queue, chạy song song hay bị bỏ?
- Response B về trước A có được consumer nhận theo đúng policy không?

`HttpTestingController` từ Angular cung cấp những quan sát này mà không gọi mạng thật.

### 13.1. API adapter cho bộ test

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';

export type ItemReply = Readonly<{
  id: string;
  label: string;
}>;

@Injectable()
export class ItemApi {
  private readonly http = inject(HttpClient);

  load(id: string): Observable<ItemReply> {
    return this.http.get<ItemReply>('/api/items', {
      params: { id },
    });
  }
}
```

Mỗi lần **subscribe** vào `HttpClient.get(...)` thường tạo một request; gọi hàm trả Observable mà không subscribe chưa tự gửi mạng. Trong bốn tests bên dưới, chính higher-order operator quyết định lúc nào `api.load(id)` được gọi và Observable được subscribe.

### 13.2. Khung test chung

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Subject } from 'rxjs';

describe('flattening operators with HttpClient', () => {
  let api: ItemApi;
  let http: HttpTestingController;
  let commands$: Subject<string>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        ItemApi,
      ],
    });

    api = TestBed.inject(ItemApi);
    http = TestBed.inject(HttpTestingController);
    commands$ = new Subject<string>();
  });

  afterEach(() => {
    commands$.complete();
    http.verify();
  });

  function expectLoad(id: string) {
    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/items' &&
      req.params.get('id') === id,
    );
  }

  function expectNoLoad(id: string): void {
    http.expectNone(req =>
      req.url === '/api/items' &&
      req.params.get('id') === id,
    );
  }

  // Bốn test tiếp theo nằm trong describe này.
});
```

**Thứ tự quan trọng:** `provideHttpClient()` đứng trước `provideHttpClientTesting()`; HTTP testing backend phải thay transport sau khi provider HTTP đã được cấu hình.

Trong mỗi `it`, `commands$` là nguồn sự kiện chủ động, không có timeouts thật. Mỗi test có TestBed mới và helper `expectLoad/expectNoLoad` riêng, nên không cộng dồn requests giữa các trường hợp.

## 14. Angular integration: switchMap hủy GET cũ

```ts
import { switchMap } from 'rxjs';

it('switchMap unsubscribe GET A khi query B đến', () => {
  const seen: ItemReply[] = [];

  const subscription = commands$.pipe(
    switchMap(id => api.load(id)),
  ).subscribe(reply => seen.push(reply));

  commands$.next('A');
  const requestA = expectLoad('A');

  expect(requestA.cancelled).toBeFalse();

  commands$.next('B');

  // switchMap đã unsubscribe Observable A.
  expect(requestA.cancelled).toBeTrue();

  const requestB = expectLoad('B');
  requestB.flush({ id: 'B', label: 'Thiết bị B' });

  expect(seen).toEqual([
    { id: 'B', label: 'Thiết bị B' },
  ]);

  subscription.unsubscribe();
});
```

Test chứng minh **có một request A thật được tạo rồi bị hủy**, không chỉ output `seen` thiếu A. Nếu chỉ dùng `filter` sau `mergeMap` để bỏ kết quả cũ, request A vẫn có thể tiếp tục active, và assertion `requestA.cancelled` sẽ thất bại.

**Không `requestA.flush(...)` sau khi đã cancel.** Testing backend có thể không hỗ trợ flush một `TestRequest` bị hủy; muốn test outcome lỗi thời xuất hiện qua một nguồn khác, đưa event đó vào reducer/state machine test riêng.

### 14.1. Cần kiểm tra kết quả cũ đã phát trước B không?

Nếu A được `flush` **trước khi** B xuất hiện, `seen` đã nhận A. `switchMap` không rút lại nó; code UI cần reset/gắn `queryKey` khi command B đến để không hiển thị A như kết quả đã xác nhận cho B. Kiểm thử end-to-end có thể xác nhận VM chuyển `loading(query=B)` ngay khi dispatch B và bỏ dữ liệu query khác.

## 15. Angular integration: concatMap chỉ mở B sau khi A xong

```ts
import { concatMap } from 'rxjs';

it('concatMap queue GET B cho tới khi A complete', () => {
  const seen: string[] = [];

  const subscription = commands$.pipe(
    concatMap(id => api.load(id)),
  ).subscribe(reply => seen.push(reply.id));

  commands$.next('A');
  const requestA = expectLoad('A');

  commands$.next('B');

  // B đã là một event, nhưng chưa có HTTP B.
  expectNoLoad('B');
  expect(requestA.cancelled).toBeFalse();

  requestA.flush({ id: 'A', label: 'A' });

  // Sau khi HTTP A phát response và complete,
  // concatMap mới subscribe inner B.
  const requestB = expectLoad('B');
  requestB.flush({ id: 'B', label: 'B' });

  expect(seen).toEqual(['A', 'B']);

  subscription.unsubscribe();
});
```

Test không chỉ đo thứ tự next, mà còn đo **thứ tự mở HTTP**. Trong workflow ghi dữ liệu phụ thuộc nhau, khác biệt này là phần quan trọng nhất của contract.

### 15.1. Nếu chỉ có B nhưng chưa flush A?

Trong test, `expectNoLoad('B')` xác nhận B chưa được subscribe. Nếu client gửi 20 lệnh B/C/D... trong lúc A pending, `concatMap` giữ chúng trong queue và sẽ mở tuần tự sau khi A complete. Nếu A mất mạng và không complete/timeout, queue tiếp tục chờ; cần policy timeout/error, không chỉ test happy path.

## 16. Angular integration: mergeMap cho hai GET chạy song song

```ts
import { mergeMap } from 'rxjs';

it('mergeMap cho B hoàn tất trước A', () => {
  const seen: string[] = [];

  const subscription = commands$.pipe(
    mergeMap(id => api.load(id)),
  ).subscribe(reply => seen.push(reply.id));

  commands$.next('A');
  const requestA = expectLoad('A');

  commands$.next('B');
  const requestB = expectLoad('B');

  expect(requestA.cancelled).toBeFalse();
  expect(requestB.cancelled).toBeFalse();

  // B về trước dù A được yêu cầu trước.
  requestB.flush({ id: 'B', label: 'B' });
  requestA.flush({ id: 'A', label: 'A' });

  expect(seen).toEqual(['B', 'A']);

  subscription.unsubscribe();
});
```

Với các tác vụ độc lập, đây là hành vi đúng và giúp tăng throughput. Nhưng nếu component `subscribe(value => latestResult.set(value))`, response A về muộn có thể ghi đè result B. Đó là lỗi **chọn policy cho use case**, không phải `mergeMap` bị lỗi.

### 16.1. Đếm concurrent HTTP thay vì đếm số emission

`HttpTestingController.match(predicate)` có thể lấy nhiều requests đang pending để kiểm tra số lượng, nhưng vì `match` cũng loại chúng khỏi danh sách chờ của controller, nên phải giữ references rồi `flush`/assert cụ thể. Với hai requests, dùng `expectLoad('A')` và `expectLoad('B')` như trên giúp kết luận rõ hơn.

### 16.2. Trường hợp giới hạn concurrency trong Angular

Nếu dùng `mergeMap(id => api.load(id), 2)` với A/B đang pending, lệnh C sẽ chờ. Test:

```ts
it('mergeMap concurrency=2 không mở GET C khi A/B pending', () => {
  const seen: string[] = [];

  const sub = commands$.pipe(
    mergeMap(id => api.load(id), 2),
  ).subscribe(reply => seen.push(reply.id));

  commands$.next('A');
  const a = expectLoad('A');

  commands$.next('B');
  const b = expectLoad('B');

  commands$.next('C');
  expectNoLoad('C');

  b.flush({ id: 'B', label: 'B' });

  // Slot B được giải phóng; C mới mở.
  const c = expectLoad('C');

  c.flush({ id: 'C', label: 'C' });
  a.flush({ id: 'A', label: 'A' });

  expect(seen).toEqual(['B', 'C', 'A']);

  sub.unsubscribe();
});
```

Giới hạn hai subscriptions đồng thời không có nghĩa các tasks hoàn tất theo lệnh. C vừa mở khi B xong, có thể phát trước A.

## 17. Angular integration: exhaustMap bỏ GET B khi đang bận

```ts
import { exhaustMap } from 'rxjs';

it('exhaustMap bỏ B, nhận C sau khi A complete', () => {
  const seen: string[] = [];

  const subscription = commands$.pipe(
    exhaustMap(id => api.load(id)),
  ).subscribe(reply => seen.push(reply.id));

  commands$.next('A');
  const requestA = expectLoad('A');

  commands$.next('B');
  expectNoLoad('B'); // Không có request B.

  requestA.flush({ id: 'A', label: 'A' });

  // A đã complete; B vẫn không được replay.
  expectNoLoad('B');

  commands$.next('C');
  const requestC = expectLoad('C');
  requestC.flush({ id: 'C', label: 'C' });

  expect(seen).toEqual(['A', 'C']);

  subscription.unsubscribe();
});
```

**Điểm kiểm tra chính:** B **chưa từng tạo request**, khác hẳn `switchMap` (A có request và bị hủy). `concatMap` sẽ tạo B *sau* A; `mergeMap` tạo B *ngay* khi nhận event. Kết quả `seen=['A','C']` chỉ là một phần bằng chứng; `expectNoLoad('B')` chứng minh policy “drop when busy”.

### 17.1. Không dùng exhaustMap cho hành vi latest-only

Nếu người dùng chọn ngày B khi đang tải dữ liệu ngày A, `exhaustMap` sẽ bỏ B hoàn toàn. Sau khi A xong, UI vẫn có kết quả A dù input đã là B. Cho tìm kiếm hoặc filter mới nhất, `switchMap` thường phù hợp hơn, có thêm request key/state guard nếu dữ liệu cũ đã phát trước lệnh mới.

## 18. Phân biệt bốn loại kiểm thử trong hệ Angular

| Kiểu test | Mục tiêu | Công cụ |
| --- | --- | --- |
| **Operator unit test** | Timeline, output, subscription/cancellation | `TestScheduler.run` + marble |
| **HTTP integration test** | URL, số HTTP, hủy request và thứ tự flush | `HttpTestingController` |
| **NgRx Effect test** | Action vào → policy → outcome action, lỗi inner | `provideMockActions`/API stub hoặc TestBed Effects |
| **State/VM test** | Outcome cũ có bị loại, loading/error có đúng | Reducer, selector, SignalStore/ComponentStore |
| **Component test** | Nút/UI phát đúng intent và hiển thị dữ liệu | Angular TestBed với facade/service fake |

**Không lấy một test marble làm bằng chứng backend rollback hoặc HTTP interceptor hoạt động.** Tương tự, một `HttpTestingController` test chứng minh request đã bị hủy nhưng không tự chứng minh reducer đã guard outcome từ một nguồn độc lập.

### 18.1. Tách “event occurrence” với “latest state”

Một `Subject` dùng phát lệnh “lưu tất cả thay đổi” có thể cần `concatMap`. Một `Signal` biểu diễn “giá trị filter hiện hành” có thể cần `switchMap` sau khi chuyển sang Observable.

Đừng suy rằng mỗi lần `signal.set(...)` là một event bắt buộc phải xử lý riêng: khi chuyển Signal sang Observable bằng `toObservable`, Angular hiệu ứng đồng bộ hóa theo stabilization có thể gộp nhiều thay đổi đồng bộ trước khi phát. Với những command không được mất (mỗi lần bấm “Xuất hóa đơn”), dùng một event stream có semantics lưu mọi lần phát hoặc một action flow phù hợp, không dùng một Signal state để “đếm mọi sự kiện”.

### 18.2. NgRx Effects không tự lựa chọn operator đúng

`createEffect` nghe `Actions`, nhưng chọn `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` vẫn là quyết định của người thiết kế. Với một search effect có reducer guard request ID:

```ts
// Sketch của một Effect chỉ để nhấn mạnh policy.
readonly search$ = createEffect(() => this.actions$.pipe(
  ofType(CatalogActions.searchRequested),
  switchMap(({ query, requestId }) =>
    this.api.search(query).pipe(
      map(items =>
        CatalogActions.searchSucceeded({ requestId, items }),
      ),
      catchError(() => of(
        CatalogActions.searchFailed({ requestId }),
      )),
    ),
  ),
));
```

Đây là **mẫu minh họa**; `CatalogActions` và `api.search` phụ thuộc một feature cụ thể, không nằm trong `ItemApi` test ở mục 13. Nếu đổi `switchMap` sang `mergeMap`, reducer phải có policy chấp nhận/cự tuyệt kết quả lỗi thời. Nếu đổi sang `exhaustMap`, yêu cầu search mới có thể bị bỏ. Test phải bao gồm **cả effect policy và state guard**.

### 18.3. Signals không tự tạo HTTP khi đọc

`Store.selectSignal` hoặc một Signal computed của state chỉ nên **đọc dữ liệu**, không tự phát request trong getter. HTTP có owner riêng (Effect, service hoặc `rxMethod`). Nếu chỉ test bốn toán tử với cold HTTP giả mà component còn subscribe thêm một HTTP riêng trong template, ứng dụng vẫn có thể gọi request dư. Kiểm tra boundary và số HTTP ở integration test.

## 19. Những trường hợp biên khiến việc kiểm thử dễ kết luận sai

### 19.1. Inner hoàn tất đồng bộ thì cả bốn policy có thể phát mọi giá trị

Nếu project trả `of(value)`, inner phát và complete ngay trong cùng call stack trước khi outer phát command kế tiếp.

```ts
import {
  of,
  exhaustMap,
} from 'rxjs';

it('exhaustMap không bỏ B khi inner A đã complete đồng bộ', () => {
  const seen: string[] = [];

  of('A', 'B', 'C').pipe(
    exhaustMap(value => of(value)),
  ).subscribe(value => seen.push(value));

  expect(seen).toEqual(['A', 'B', 'C']);
});
```

Ví dụ tương tự với `switchMap`, `concatMap` hoặc `mergeMap` cũng có thể cho A/B/C. Không thể kết luận “exhaustMap không bỏ lệnh” hoặc “switchMap không hủy được” từ test này: **không có inner nào còn active lúc sự kiện mới đến**. Khi testing concurrency, phải tạo khoảng pending thực sự.

### 19.2. Inner phát nhiều giá trị rồi mới complete

Một stream tiến độ có thể phát `10%`, `50%` rồi `100%` trước khi complete. Nếu B tới giữa chừng:

- `switchMap` có thể đã phát progress A ban đầu; sau B sẽ unsubscribe progress A còn lại.
- `concatMap` giữ progress A cho tới complete, sau đó mới chạy B.
- `mergeMap` có thể đan xen progress A và B.
- `exhaustMap` giữ A, bỏ B hoàn toàn.

Vì vậy test phải kiểm tra **các next emissions và completion**, không chỉ final result. Với inner không bao giờ complete (WebSocket/`NEVER`), semantics khác hẳn một HTTP GET.

### 19.3. Một result bị bỏ khỏi UI không chứng minh request được hủy

Có thể một pipeline `mergeMap` vẫn gửi cả A/B, nhưng reducer chỉ chấp nhận response chứa request ID mới nhất. UI có thể hiển thị đúng B, trong khi network A vẫn đang chạy. Đây là thiết kế có thể có chủ đích, song nếu requirement là **hủy request cũ**, cần `expectSubscriptions` hoặc `TestRequest.cancelled`.

### 19.4. Nhiều subscriber có thể tạo nhiều lần subscription vào cold inner

```ts
const result$ = commands$.pipe(
  switchMap(id => api.load(id)),
);

const a = result$.subscribe();
const b = result$.subscribe();
```

Nếu `commands$` là nguồn hot và cả hai subscriber đã đăng ký khi lệnh phát, mỗi subscriber có thể tự chạy pipeline và subscribe một HTTP cold Observable riêng. `switchMap` không tự chia sẻ request.

Muốn chia sẻ state/HTTP giữa nhiều consumer, dùng một owner được xác định rõ (service, NgRx Store, shared resource) và cơ chế sharing/caching thích hợp, với timeout, error, refCount hoặc invalidation policy được kiểm thử. Không thêm `shareReplay` một cách máy móc để che duplication.

### 19.5. Error khác complete; `NEVER` khác `EMPTY`

- `EMPTY` complete ngay không phát next. Nếu concat/exhaust nhận inner `EMPTY`, nó được coi là đã rảnh, cho phép outer event sau.
- `NEVER` không next/complete/error. Nếu concat/exhaust đang giữ `NEVER`, queue có thể kẹt hoặc sự kiện mới luôn bị bỏ.
- `throwError` tạo error. Nếu không catch trong inner, pipeline thường kết thúc bằng error và hủy các subscriptions liên quan.
- `catchError(() => NEVER)` có thể vô tình biến một request lỗi thành một inner **không bao giờ hoàn tất**.

Test cần đặt đúng loại inner cho yêu cầu nghiệp vụ, không chỉ thay một Observable bằng thứ dễ mock nhất.

### 19.6. Kết quả cũ đã phát thì không thể “rút lại”

`switchMap` ngăn **emissions tương lai của inner A** khi command B đến. Nếu A đã phát thành công trước B, dữ liệu A có thể vẫn còn trong Store/Signal. Khi đổi query, cần reducer/VM gắn query key, reset stale rows hoặc hiển thị trạng thái loading theo policy; đó là state test khác với operator test.

## 20. Kiểm thử teardown và giới hạn của TestScheduler

### 20.1. Subscription assertion mô tả một bảo đảm khác emission

```ts
// A subscribe từ frame 0 đến frame 3:
expectSubscriptions(a$.subscriptions).toBe('^--!');

// B không hề được subscribe:
expectSubscriptions(b$.subscriptions).toBe([]);

// C bắt đầu ở frame 12 sau khi A/B chạy tuần tự:
expectSubscriptions(c$.subscriptions)
  .toBe('------------^-----!');
```

Các đoạn này là **trích dẫn từng phần của những test khác nhau**: dòng thứ nhất thuộc `switchMap`, dòng thứ hai thuộc `exhaustMap`, dòng thứ ba thuộc `concatMap`. Không ghép chúng thành ba assertions cho **một** pipeline, vì như vậy sẽ mô tả một chính sách không tồn tại.

### 20.2. `finalize` trong inner khác với `finalize` ngoài pipeline

```ts
const result$ = commands$.pipe(
  switchMap(command =>
    api.load(command).pipe(
      finalize(() => {
        // Teardown của từng inner:
        // complete, error hoặc unsubscribe.
      }),
    ),
  ),
  finalize(() => {
    // Teardown của subscription toàn pipeline.
  }),
);
```

Đặt `finalize` ở bên trong giúp kiểm tra request A đã teardown khi B tới. Đặt `finalize` ngoài giúp biết subscription tổng thể đã hoàn tất/hủy. Nếu dùng finalize để tắt `loading`, phải guard theo request ID: finalize của A bị hủy bởi B không được đặt loading của B thành false.

### 20.3. TestScheduler không tự điều khiển mọi API bất đồng bộ

`TestScheduler.run` mô phỏng các nguồn sử dụng RxJS scheduling theo cơ chế thích hợp. Native Promise, HTTP thật, browser events và Angular Signal effect scheduling có vòng đời riêng; chúng không mặc nhiên đi qua TestScheduler chỉ vì nằm trong `switchMap`.

Chọn công cụ theo ranh giới:

- Pure RxJS operator và thời gian emission: `TestScheduler`.
- HTTP trong Angular: `HttpTestingController`.
- Angular Signal/effect stabilization: TestBed và cơ chế đồng bộ hóa Angular phù hợp.
- NgRx reducer guard: unit test reducer.
- Server idempotency/authorization: backend contract/integration tests.

Không trộn `fakeAsync/tick` và `TestScheduler.run` trong một test phức tạp nếu không thật sự hiểu các scheduler đang hoạt động.

### 20.4. Unsubscribe một luồng chưa complete

```ts
it('marble test có cửa sổ quan sát hữu hạn', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--a--b--c--d--');

    // Subscribe frame 0, unsubscribe frame 9.
    // Phát a@2, b@5, c@8; không nhận d@11.
    expectObservable(source$, '^--------!')
      .toBe('--a--b--c');
  });
});
```

Không có ký hiệu complete trong expected marble vì consumer chủ động unsubscribe trước khi source hoàn tất. Khi dùng `interval`/WebSocket hoặc một stream `NEVER`, cần thiết kế subscription teardown và test rõ điều đó.

## 21. Chọn operator theo hợp đồng nghiệp vụ

Hãy hỏi trước khi viết code: **Khi B đến trong lúc A đang chạy, B phải thay, chờ, chạy song song hay bị bỏ?**

| Use case | Policy thường hợp lý | Chứng cứ cần có |
| --- | --- | --- |
| Search mới thay search cũ | `switchMap` | A cancelled khi B đến, chỉ nhận kết quả mới hợp lệ |
| Filter state hiện hành chuyển từ Signal sang Observable | `switchMap` | Latest state thắng; không giả định mỗi `signal.set` là một event |
| Lưu thay đổi phụ thuộc thứ tự | `concatMap` | HTTP B chưa bắt đầu trước khi A hoàn tất |
| Queue command phải xử lý đủ | `concatMap` + backpressure | Thứ tự/độ dài queue và error handling |
| Tải nhiều file độc lập | `mergeMap` | A/B active đồng thời, kết quả có thể đảo |
| Giới hạn ba upload cùng lúc | `mergeMap(project, 3)` | Tối đa ba inner active |
| Nút submit chặn double-click đang pending | `exhaustMap` + state guard | B không subscribe trong lúc A active |
| Refresh nếu refresh trước còn chạy | `exhaustMap` nếu business cho phép bỏ lệnh | B bị bỏ, không tự chạy sau A |
| Hủy GET khi component destroy | `takeUntilDestroyed`/`AsyncPipe` | Teardown subscription đúng owner |
| Tránh tạo hai bản ghi khi retry POST | Không thể chỉ dựa vào flattening operator | Idempotency và server reconciliation |

### 21.1. Những câu hỏi trong code review

1. Source là **event cần giữ mọi lần phát**, hay **state cuối cùng**?
2. Inner là HTTP one-shot, POST có side effect, hay stream dài hạn?
3. Inner có complete không?
4. Khi B đến lúc A active, policy đúng là gì?
5. Error A có được làm mất command B hoặc dừng pipeline không?
6. Kết quả về sai thứ tự có cần request ID/scope guard trong Store?
7. Queue và số inner đồng thời có giới hạn không?
8. Component/route/service nào sở hữu subscription và teardown?
9. Test đã assert output, subscription lifetime và HTTP count chưa?
10. Backend có thực thi authorization/idempotency cho lệnh ghi không?

### 21.2. Một operator không thay thế state machine

`exhaustMap` giúp bỏ double-click trong lúc đang pending, nhưng sau một lỗi transport, lệnh tiếp theo có thể được nhận dù server đã commit. `switchMap` giúp bỏ kết quả GET cũ, nhưng dữ liệu A đã render trước B vẫn có thể nằm trong state. `concatMap` giữ thứ tự đã nhận nhưng không giúp khôi phục commands sau reload. `mergeMap` chạy song song nhưng không tự giải quyết conflict.

Những vấn đề đó cần state modeling, response correlation, retry policy và backend contract **bên cạnh** lựa chọn operator.

## 22. Bài thực hành: kiểm chứng bốn policy trên timeline mới

Dùng một bộ dữ kiện **độc lập** với bài kiểm thử A/B/C ở mục 3.

```text
Outer: a-b-c----d----|
       A@0 B@2 C@4 D@9; outer complete@14

Mỗi inner: ----x|
           next ở start+4, complete ở start+5.
```

Bốn commands giả định tương ứng bốn yêu cầu xử lý tài nguyên. **Không** coi chúng mặc định là POST; mục tiêu là phân tích flattening semantics trước khi gắn với nghiệp vụ cụ thể.

### 22.1. Dữ kiện cần giữ nguyên

- A đến frame **0**; nếu subscribe ngay thì phát A@4, complete@5.
- B đến frame **2**; nếu subscribe ngay thì phát B@6, complete@7.
- C đến frame **4**; nếu subscribe ngay thì phát C@8, complete@9.
- D đến frame **9**; nếu subscribe ngay thì phát D@13, complete@14.
- Outer complete@14; không có lỗi và không có consumer unsubscribe sớm.

**Điểm khó:** C đến đúng frame A **next@4**, nhưng A chưa complete cho đến frame 5. `exhaustMap` vẫn đang bận khi C đến; không coi một next notification là inner đã xong.

### 22.2. Yêu cầu thực hành

1. Vẽ một trục thời gian từ frame 0 tới frame 20.
2. Đối với `switchMap`, ghi thời điểm subscribe/unsubscribe của A/B/C/D; xác định những emissions nào bị hủy và những emissions nào đã phát nên còn.
3. Đối với `concatMap`, xác định B/C/D được đưa vào queue lúc nào và subscribe thực tế lúc nào.
4. Đối với `mergeMap`, xác định các khoảng chồng lấn subscriptions; dự đoán thứ tự next.
5. Đối với `exhaustMap`, liệt kê inner nào **không hề subscribe**.
6. Viết bốn `expectObservable` assertions với output marbles đầy đủ và thời điểm complete.
7. Bổ sung `expectSubscriptions` cho từng inner, kể cả mảng rỗng `[]` cho dropped commands.
8. Thay A bằng `NEVER`; dự đoán điều xảy ra với `concatMap` và `exhaustMap`.
9. Thay B bằng inner phát lỗi ở +2, rồi so sánh `catchError` trong inner và ngoài flattened pipeline.
10. Viết Angular HTTP test chứng minh `switchMap` hủy GET A khi B đến.
11. Viết Angular HTTP test chứng minh `concatMap` chưa mở B khi A đang pending.
12. Viết Angular HTTP test chứng minh `mergeMap` cho phép B trả trước A.
13. Viết Angular HTTP test chứng minh `exhaustMap` bỏ B, không queue và không tạo request.
14. Chọn operator cho bốn use cases: search, save phải có thứ tự, upload độc lập, submit tránh double-click. Ghi rõ hạn chế của operator với POST.
15. Giải thích tại sao output-only test không thể chứng minh việc A đã bị hủy hoặc B chưa từng tạo request.

### 22.3. Bảng tự đối chiếu

| Operator | Inner được subscribe | Output notifications | Output complete |
| --- | --- | --- | --- |
| `switchMap` | A@0, B@2, C@4, D@9 | C@8, D@13 | Frame 14 |
| `concatMap` | A@0, B@5, C@10, D@15 | A@4, B@9, C@14, D@19 | Frame 20 |
| `mergeMap` | A@0, B@2, C@4, D@9 | A@4, B@6, C@8, D@13 | Frame 14 |
| `exhaustMap` | A@0, D@9; B/C không subscribe | A@4, D@13 | Frame 14 |

Marbles kỳ vọng:

```text
switchMap:  --------c----d|
concatMap:  ----a----b----c----d|
mergeMap:   ----a-b-c----d|
exhaustMap: ----a--------d|
```

### 22.4. Một bài giải mẫu cho exhaustMap

```ts
import { exhaustMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('exhaustMap bỏ B/C khi A vẫn active', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions,
  }) => {
    const source$ = hot('a-b-c----d----|');

    const a$ = cold('----a|');
    const b$ = cold('----b|');
    const c$ = cold('----c|');
    const d$ = cold('----d|');
    const inner = { a: a$, b: b$, c: c$, d: d$ };

    const result$ = source$.pipe(
      exhaustMap(key => inner[key as keyof typeof inner]),
    );

    expectObservable(result$).toBe('----a--------d|');

    expectSubscriptions(a$.subscriptions).toBe('^----!');
    expectSubscriptions(b$.subscriptions).toBe([]);
    expectSubscriptions(c$.subscriptions).toBe([]);
    expectSubscriptions(d$.subscriptions)
      .toBe('---------^----!');
  });
});
```

### 22.5. Vì sao đáp án là như vậy?

- **switchMap:** A bị hủy khi B đến@2; B bị hủy khi C đến@4. C đã phát@8 trước khi D đến@9, nên C **không bị xóa khỏi output**. D phát@13.
- **concatMap:** A complete@5 mới mở B; B complete@10 mới mở C; C complete@15 mới mở D. Outer complete@14 nhưng queue còn nên output complete@20.
- **mergeMap:** A/B/C có khoảng active chồng nhau; mỗi inner phát theo lịch +4 của chính nó. D được subscribe ngay@9.
- **exhaustMap:** A active tới@5 nên B@2 và C@4 bị bỏ. D@9 được nhận vì A đã complete. Không có B/C queue.
- Nếu A là `NEVER`, `concatMap` không tới B/C/D và `exhaustMap` bỏ tất cả B/C/D cho tới khi consumer unsubscribe hoặc A được kết thúc bằng cơ chế khác.

### 22.6. Một đáp án đúng values nhưng chưa đủ chứng cứ

Giả sử bài test cho switch chỉ kiểm tra:

```ts
expect(seen).toEqual(['C', 'D']);
```

Có thể implementation vẫn gửi request A/B rồi giấu kết quả bằng request ID guard. Nếu yêu cầu là **unsubscribe A/B**, bắt buộc kiểm tra subscription logs hoặc `TestRequest.cancelled`. Ngược lại, nếu yêu cầu business chỉ là “state không bị stale”, kiểm thử reducer/VM cần đảm bảo kết quả C/D gắn đúng query/scope, không chỉ kiểm tra RxJS emissions.

## 23. Các lỗi kiểm thử thường gặp và checklist

### 23.1. Bảng lỗi và cách sửa

| Lỗi | Vì sao gây hiểu nhầm | Cách kiểm tra đúng |
| --- | --- | --- |
| Nghĩ `switchMap` chỉ phát kết quả cuối cùng của toàn lịch | Giá trị cũ có thể đã phát trước lệnh mới | Test lúc B đến trước và sau next của A |
| Chỉ assert output, không assert subscriptions | Không biết inner có bị hủy hay không | `expectSubscriptions` |
| Dùng `of(...)` đồng bộ để thử policy busy | Inner đã complete trước command tiếp | Dùng cold delayed inner/Subject pending |
| Nghĩ `concatMap` subscribe B ngay rồi chặn output | B thực tế đợi trong queue | Test B chưa được subscribe |
| Nghĩ `mergeMap` giữ input order | Kết quả theo thời điểm của từng inner | Cho B nhanh hơn A |
| Nghĩ `exhaustMap` replay B khi A hoàn tất | B bị bỏ hoàn toàn | Assert subscriptions B là `[]` |
| Nghĩ outer complete là output complete ngay | Inner/queue còn active | Test output completion frame |
| Không catch inner error | Outer có thể error, bỏ pending tasks | Inner `catchError` theo policy |
| Dùng `catchError(() => NEVER)` vô ý | Concat/exhaust có thể kẹt | Test completion/next command |
| Dùng `mergeMap` cho latest-only state | Response cũ về sau ghi đè mới | Chọn policy/guard request ID |
| Dùng `switchMap` cho POST mutation rồi suy rollback | Backend có thể đã commit | Test idempotency/reconcile |
| Không unsubscribe subscription sau test | Leak/side effects qua test sau | `unsubscribe`, AsyncPipe, `takeUntilDestroyed` |
| Dùng real `setTimeout` để đợi HTTP giả | Chậm, dễ flaky | Virtual scheduler hoặc HTTP flush |
| Trộn lịch của nhiều `it` | Mốc thời gian không độc lập | Tạo TestScheduler/TestBed mới |
| Quên `HttpTestingController.verify` | Request chưa flush/cancel bị bỏ sót | Verify ở `afterEach` |
| Flush một request đã cancelled | Không đúng transport lifecycle | Test canceled riêng và stale action riêng |
| Đếm emissions như số HTTP | Multicast/cold differences | Kiểm tra API subscription/HTTP controller |
| Dùng Signal state để lưu mọi command click | State stabilization có thể coalesce | Dùng event stream có semantics phù hợp |
| Quên subscription của outer cũng có lifecycle | View destroy có thể ngắt inner | Test unsubscribe/owner |
| Tin `mergeMap(project, n)` giới hạn queue | Chỉ giới hạn số active inners | Test backpressure |
| Dùng `exhaustMap` cho search/filter mới nhất | Lệnh mới có thể bị bỏ | `switchMap` hoặc policy product rõ |
| Nhầm operator test với backend contract | Không chứng minh authorization/idempotency | Test server riêng |

### 23.2. Checklist trước khi chấp nhận một bộ test

- [ ] Đã định nghĩa contract nghiệp vụ: thay, queue, parallel hoặc drop.
- [ ] Đã xác định outer là event stream hay state stream.
- [ ] Đã xác định inner là one-shot HTTP hay multi-value/long-lived Observable.
- [ ] Có timeline xác định outer events, inner next/complete và outer complete.
- [ ] Dùng `TestScheduler.run` thay real sleep khi kiểm thử toán tử thuần.
- [ ] Có `expectObservable` cho đúng values, frames, complete hoặc error.
- [ ] Có `expectSubscriptions` cho inner lifetime và dropped commands.
- [ ] `switchMap` được test cancellation và output đã phát trước lệnh mới.
- [ ] `concatMap` được test thứ tự subscribe, queue và hoàn tất sau outer.
- [ ] `mergeMap` được test overlap, out-of-order và concurrent limit nếu có.
- [ ] `exhaustMap` được test drop **không replay**, không subscribe B.
- [ ] Có test inner đồng bộ lẫn inner pending/slow để tránh suy sai policy.
- [ ] Có test error boundary và khả năng nhận command sau lỗi.
- [ ] Có test với inner không complete nếu use case có streaming.
- [ ] Có test unsubscribe khi consumer destroy nếu tài nguyên kéo dài.
- [ ] Angular HTTP test có `provideHttpClient` trước `provideHttpClientTesting`.
- [ ] Có test HTTP URL/params, pending count và `cancelled` khi cần.
- [ ] Không flush `TestRequest` đã bị hủy để giả lập stale response.
- [ ] NgRx Effects test action outcome riêng với reducer guards.
- [ ] Signal-derived state không được xem như log của mọi user events.
- [ ] Không cho rằng client unsubscribe POST là backend rollback.
- [ ] Từng test độc lập, không sử dụng kết quả hoặc request của test trước.
- [ ] Đã xem lại queue/memory/concurrency theo workload thật.

## 24. Tóm tắt

| Điều cần bảo đảm | Operator thường dùng | Bằng chứng kiểm thử |
| --- | --- | --- |
| Theo dõi yêu cầu mới nhất | `switchMap` | Inner A unsubscribe khi B tới |
| Xử lý đủ, đúng thứ tự | `concatMap` | Inner B đợi A complete |
| Nhiều tác vụ độc lập song song | `mergeMap` | A/B active cùng lúc; output có thể đảo |
| Bỏ sự kiện mới trong lúc bận | `exhaustMap` | B không subscribe, không queue/replay |
| Chính xác frame và cleanup | Cả bốn | `TestScheduler` + subscription marbles |
| Quan sát HTTP client | Cả bốn theo use case | `HttpTestingController` |
| Chống ghi trùng trên server | Không có một operator đơn lẻ nào đủ | Backend idempotency/contract test |

**Ghi nhớ:** Kiểm thử `switchMap`, `concatMap`, `mergeMap` và `exhaustMap` không dừng ở “giá trị nào được phát”. Cần chứng minh **inner nào từng subscribe, bị hủy lúc nào, có queue không, có chạy song song không, và stream complete khi nào**. Dùng `TestScheduler.run` cho timeline và teardown, `HttpTestingController` cho HTTP trong Angular, còn NgRx reducer/SignalStore tests cho tính hợp lệ của state. Bốn policy cốt lõi là **thay thế – xếp hàng – song song – bỏ khi bận**; lựa chọn và kiểm thử phải theo ý nghĩa nghiệp vụ, không theo toán tử nào đang có sẵn trong code.



