# Xác nhận thời điểm subscribe và unsubscribe của inner stream

Một component Angular dùng `switchMap` để tải kết quả tìm kiếm khi người dùng đổi bộ lọc. Test chỉ kiểm tra “cuối cùng màn hình hiển thị kết quả của truy vấn mới” vẫn có thể bỏ sót lỗi: request cũ tiếp tục chạy, subscription vào WebSocket không được dọn hoặc callback cũ ghi lại state sau khi component đã bị hủy. Đối với `concatMap`, test chỉ kiểm tra mảng kết quả cuối cùng cũng chưa chứng minh thao tác B thật sự **đợi A unsubscribe/complete** rồi mới được subscribe.

Để kiểm thử đúng một pipeline có **higher-order Observable**, cần quan sát cả **hai mặt**:

1. **Notification contract** — stream kết quả phát giá trị nào, lúc nào, hoàn tất hoặc lỗi khi nào?
2. **Subscription contract** — từng **inner stream** được subscribe vào frame nào, bị unsubscribe hoặc kết thúc tại frame nào, có bao giờ được subscribe hay không?

Bài này thuộc chương **Kiểm thử RxJS**, chủ đề trực tiếp **“Xác nhận thời điểm subscribe và unsubscribe của inner stream”**, trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS, NgRx; kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Ta dùng **`TestScheduler.run`, `expectObservable`, `expectSubscriptions`** và test tích hợp Angular `HttpTestingController` để biến các giả định về vòng đời inner stream thành assertions kiểm chứng được.

Sau khi học, bạn có thể:

- Phân biệt **outer**, **inner**, **subscription** và **flattening operator**; biết inner nào bắt đầu hay không bao giờ bắt đầu.
- Đọc và viết marble diagram cho **emission** và **subscription/unsubscription**.
- Kiểm thử thời điểm `switchMap` hủy inner cũ; `concatMap` trì hoãn inner mới; `mergeMap` chồng lấp subscriptions; `exhaustMap` bỏ qua outer emissions khi đang bận.
- Chứng minh `takeUntil` có ngắt **đúng vị trí của pipeline**, kể cả outer và active inner.
- Dùng log sự kiện subscribe/teardown để giải thích điểm mà `finalize` không tự thể hiện.
- Kiểm thử error, completion, synchronous/cold/hot sources, request đổi nhanh và Angular component destroy.
- Biết giới hạn của virtual-time marble tests: unsub phía client không đảm bảo rollback thao tác đã được backend thực thi.
- Thiết kế test không phụ thuộc `setTimeout`, đồng hồ thật hay timing may rủi.

## 1. Tại sao chỉ kiểm tra output vẫn chưa đủ?

Giả sử luồng tham số:

~~~text
Outer:        --A------B-------|
                 |      |
Inner A:         subscribe ---- đang tải ----
                        \       unsubscribe khi B tới?
Inner B:                       subscribe ---> kết quả B
Result:       -----------------------B------|
~~~

Hai pipeline có thể cho **cùng kết quả cuối** trong một test đơn giản, dù cách quản lý tài nguyên khác nhau.

~~~typescript
import {
  map,
  mergeMap,
  switchMap,
} from 'rxjs';

const latestOnly$ = searchTerm$.pipe(
  switchMap((term) => api.search(term))
);

const concurrentButFiltered$ = searchTerm$.pipe(
  mergeMap((term) =>
    api.search(term).pipe(
      map((results) => ({ term, results }))
    )
  ),
  // Ví dụ bỏ qua kết quả cũ ở downstream, nhưng
  // request cũ vẫn có thể tiếp tục chạy phía upstream.
);
~~~

Chú ý đoạn `concurrentButFiltered$` chỉ có ý nghĩa minh họa: chưa cài logic filter. Dù downstream có filter đúng, **`mergeMap` vẫn đã subscribe vào các inner và có thể duy trì request cũ**. Với kết nối vô hạn, listener, timer hoặc nguồn tốn tài nguyên, “không render kết quả cũ” **khác** “đã unsubscribe nguồn cũ”.

Một bài test vòng đời cần trả lời:

| Câu hỏi | Tại sao quan trọng? |
|---|---|
| Inner A có được subscribe khi outer phát A? | Tránh pipeline không khởi chạy hoặc bị gate sai |
| Khi B đến, A được unsubscribe chính xác lúc nào? | Phát hiện leak/race và cancellation sai |
| Inner B được subscribe ngay hay phải đợi A complete? | Phân biệt `switchMap` với `concatMap` |
| Có lúc nào A và B cùng active? | Đo concurrency, phát hiện thiếu giới hạn |
| Khi owner destroy, inner còn subscription không? | Tránh cập nhật UI/State sau khi đóng component |
| Khi inner error/complete, teardown có xảy ra? | Phân biệt kết thúc tự nhiên và explicit cancel |
| Outer complete thì active inner có bị hủy ngay? | Nhiều higher-order operators **đợi active inner kết thúc** |
| Khi outer emission bị bỏ, inner factory có chạy không? | Quan trọng với `exhaustMap` và side effects |

## 2. Outer, inner và teardown: mô hình tối thiểu

Một higher-order pipeline thường có dạng:

~~~typescript
import { Observable, switchMap } from 'rxjs';

function fetchFor(id: string): Observable<string> {
  // Trả về một Observable; logic request bắt đầu khi subscribe
  // đối với nguồn HTTP cold thông thường.
  return api.getName(id);
}

const result$ = selectedId$.pipe(
  switchMap((id) => fetchFor(id))
);
~~~

- **Outer stream:** `selectedId$` phát ID A, B, C.
- **Projection function:** `(id) => fetchFor(id)` tạo/chọn Observable inner.
- **Inner stream:** Observable do `fetchFor(id)` trả về.
- **Subscription:** việc kết nối subscriber đến một Observable. Inner có thể có **nhiều subscription khác nhau** nếu được dùng lại.
- **Teardown/unsubscribe:** ngắt liên kết subscriber với nguồn; cleanup có thể chạy khi explicit unsubscribe, complete hoặc error.
- **Flattened result:** `result$` phát notification từ các inner theo quy tắc của operator.

### 2.1. Thứ tự lifecycle khác thứ tự dữ liệu

~~~mermaid
flowchart LR
  O["Outer: A, B, C"] --> M["switchMap"]
  M --> IA["Inner A"]
  M --> IB["Inner B"]
  M --> IC["Inner C"]
  IA --> RA["A có thể bị hủy trước khi phát"]
  IB --> RB["B có thể bị hủy trước khi phát"]
  IC --> RC["C có thể hoàn tất"]
~~~

`switchMap` không cần thấy một giá trị của A rồi mới unsubscribe A. Nếu outer phát B **trước khi A phát lần đầu**, inner A có thể có subscription thật nhưng **không có output nào**. Vì thế `expectObservable(result$)` một mình không chứng minh A chưa từng chạy.

### 2.2. Subscription không đồng nghĩa “server đã hủy công việc”

Với `HttpClient.get`, unsubscribe một inner đang pending thường ngừng quan sát request và có thể abort transport. Nhưng nếu một request đã tới server, thao tác trên server có thể vẫn tiếp diễn. Đặc biệt với `POST/PATCH`, `switchMap` không bảo đảm backend rollback đã commit.

Bài kiểm thử này xác nhận **vòng đời subscription phía client**. Các bảo đảm như “không ghi đè dữ liệu mới”, “không xử lý cùng mutation hai lần” phải có thêm **request/scope identity, server version/idempotency và test tích hợp backend** khi liên quan.

## 3. TestScheduler.run và ngôn ngữ marble

`TestScheduler` thuộc `rxjs/testing`. Với `run`, mỗi dấu `-` trong marble string tương ứng **một frame ảo** theo run mode; không phải một millisecond đồng hồ thật trong môi trường bên ngoài. Một notification như `a` xảy ra ở vị trí ký tự tương ứng.

~~~typescript
import { TestScheduler } from 'rxjs/testing';

describe('marble test', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('kiểm tra emission bằng virtual time', () => {
    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('--a--b-|', {
        a: 'A',
        b: 'B',
      });

      expectObservable(source$).toBe('--a--b-|', {
        a: 'A',
        b: 'B',
      });
    });
  });
});
~~~

Tùy runner, `expect(...)` có thể đến từ Jasmine, Jest hoặc Vitest tương ứng. **Không dùng fakeAsync/tick chỉ để mô phỏng marble** khi tất cả operators đã dựa trên `TestScheduler`. `run` cho phép tạo/test scheduled Observable và flush các assertions trong virtual time.

### 3.1. Bảng ký hiệu hai loại marble

| Ký hiệu | Trong **emission marble** | Trong **subscription marble** |
|---|---|---|
| `-` | Một khoảng frame trống | Một khoảng frame trống |
| `a`, `b` | Notification `next` với giá trị tra trong map | Không dùng để mô tả subscription |
| `|` | Observable complete | Không phải ký hiệu unsubscribe |
| `#` | Observable error | Không phải ký hiệu unsubscribe |
| `(ab)` | Hai emissions trong cùng nhóm frame | Không dùng cho subscribe/unsubscribe |
| `^` | Vị trí bắt đầu subscribe khi mô tả subscription | Bắt đầu subscription |
| `!` | Dùng trong subscription expectation/cancel marker | Frame unsubscribe/termination |
| `10ms` | Time progression trong `run` theo cú pháp hỗ trợ | Có thể dùng khi cần đọc gọn, cần tuân parser |

**Quan trọng:** `^` và `!` trong `expectSubscriptions(...).toBe(...)` **không giống** `|` và `#` trong `expectObservable`. Subscription log ghi thời điểm đăng ký và thời điểm kết thúc đăng ký, chứ không ghi notification kết thúc thuộc loại complete hay error.

### 3.2. Vị trí ký tự và frame

~~~text
Ký tự:       0 1 2 3 4 5 6 7 8
Emission:    - - a - - b - - |
Frame:       0 1 2 3 4 5 6 7 8

Subscription:
             - ^ - - - ! 
Frame:       0 1 2 3 4 5
             subscribe @1, unsubscribe @5
~~~

Với chuỗi `'-^---!'`, dấu `^` nằm frame 1, `!` nằm frame 5. Không phải “từ frame 1 đến hết frame 5 mới ngừng”; log lưu `unsubscribedFrame=5`. Nếu có notification cùng frame 5, thứ tự scheduler callbacks có thể quan trọng. Để bài kiểm thử không vô tình phụ thuộc thứ tự cùng frame, ví dụ ban đầu nên chọn các mốc không va nhau.

### 3.3. cold và hot: khác nhau ngay ở gốc thời gian

~~~typescript
scheduler.run(({ cold, hot, expectObservable }) => {
  const cold$ = cold('--x|');   // Bắt đầu timeline khi subscribe.
  const hot$ = hot('--x|');     // Timeline phát theo virtual clock chung.

  expectObservable(cold$).toBe('--x|');
  expectObservable(hot$).toBe('--x|');
});
~~~

Hai chuỗi trông giống nhau nếu subscribe từ frame 0, **nhưng khác khi subscribe muộn**:

- **Cold inner:** cùng một Observable `cold('--x|')` mà subscribe ở frame 5 sẽ phát `x` ở frame 7.
- **Hot inner:** event `x` đã xảy ra ở frame 2; subscribe ở frame 5 **không nhận lại x** nếu nguồn không replay.
- Đối với HTTP `HttpClient.get`, một subscription mới thường tạo một request mới vào cold Observable; với `Subject`/WebSocket gateway, nguồn thường hot, subscription chỉ lắng nghe từ khi tham gia.

### 3.4. Hai câu khẳng định riêng biệt trong mỗi marble test

~~~typescript
scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
  const source$ = cold('--x--|');

  // A. Giá trị/complete:
  expectObservable(source$).toBe('--x--|');

  // B. Thời điểm subscription:
  // subscribe frame 0, end frame 5.
  expectSubscriptions(source$.subscriptions).toBe('^----!');
});
~~~

**Lưu ý cú pháp:** `expectSubscriptions` nhận một `SubscriptionLog[]` (ví dụ `source$.subscriptions`), không nhận trực tiếp Observable. Với nhiều lần subscribe vào cùng Observable, truyền **một mảng các subscription marbles**, thứ tự phần tử tương ứng các subscription đã được tạo.

## 4. Cách thiết kế test theo bảng thời gian trước khi viết marble

Hãy lập bảng riêng cho outer emission, subscription và notification. Ví dụ một test `switchMap`:

~~~text
Outer A @1
Inner cold: --x---y---|   (x sau 2 frame, y sau 6)
Outer B @6

Kỳ vọng:
A subscribe @1 -> x(A) @3
A unsubscribe @6 -> y(A) đáng lẽ @7, không tới result

B subscribe @6 -> x(B) @8, y(B) @12
B complete @16
Outer complete @13
Result complete @16 (sau active inner)
~~~

Marbles sẽ là:

~~~text
Outer:      -a----b------|
Inner:      --x---y---|
Result:     ---x----x---y---|

A sub:      -^----!
B sub:      ------^---------!
~~~

Bốn dòng **không thay thế nhau**. `Result` xác nhận notification; `A sub/B sub` xác nhận chính xác inner nào được kết nối và hủy. Test cần assert đủ cả hai để tránh trường hợp “kết quả đúng do filter downstream nhưng nguồn cũ vẫn sống”.

## 5. switchMap: chứng minh inner A bị hủy ngay khi B đến

Ví dụ có **hai lượt subscribe vào cùng cold inner template**. Test kỳ vọng inner A bị hủy ở frame 6, trước khi A kịp phát `y`.

~~~typescript
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('switchMap hủy A ở frame B và subscribe B ngay', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const outer$ = cold('-a----b------|');

    const inner$ = cold('--x---y---|');

    const result$ = outer$.pipe(
      switchMap(() => inner$)
    );

    expectObservable(result$).toBe('---x----x---y---|');

    expectSubscriptions(inner$.subscriptions).toBe([
      '-^----!',          // A: subscribe @1, unsubscribe @6.
      '------^---------!', // B: subscribe @6, end @16.
    ]);
  });
});
~~~

**Phân tích từng mốc:**

| Frame | Sự kiện | Có thể quan sát |
|---:|---|---|
| 1 | Outer phát a | Subscribe inner A |
| 3 | Inner A phát x | Result phát x |
| 6 | Outer phát b | Hủy A, subscribe B |
| 7 | A đáng lẽ phát y | **Không phát**, vì A đã bị hủy |
| 8 | Inner B phát x | Result phát x |
| 12 | Inner B phát y | Result phát y |
| 13 | Outer complete | B đang sống, result **chưa** complete |
| 16 | Inner B complete | Result complete |

### 5.1. Tại sao cần expectSubscriptions nếu output đã đúng?

Một implementation khác có thể chạy A và B đồng thời nhưng **lọc A.y** ở downstream. Nếu kết quả cuối vẫn giống `'---x----x---y---|'`, `expectObservable` không thể phát hiện tài nguyên A vẫn sống. Assertion `'-^----!'` chứng minh subscription A **đã kết thúc ở frame 6**, không chỉ bị ẩn kết quả.

### 5.2. Thứ tự thay thế inner và phiên bản RxJS

Khi outer B phát, `switchMap` hủy subscription inner hiện tại rồi subscribe inner mới. Tuy nhiên, nếu A có **teardown đồng bộ phát side effect** hoặc A và B cùng có sự kiện ở **đúng một frame**, test có thể cần quan sát thêm thứ tự callbacks, không chỉ so frame. Ta sẽ dùng một `Observable` ghi log trực tiếp ở mục kiểm thử teardown.

### 5.3. Khi dùng switchMap với HTTP GET

~~~typescript
const searchResults$ = query$.pipe(
  switchMap((query) =>
    http.get<SearchResult[]>('/api/search', {
      params: { q: query },
    })
  )
);
~~~

Đổi `query` sẽ unsubscribe HTTP inner trước khi tạo inner mới. Khi backend vẫn trả kết quả A (hoặc một lớp cache không tôn trọng cancellation), thiết kế UI/Store có thể cần kiểm tra query/request identity trước khi commit. Không dùng test vòng đời `switchMap` làm bằng chứng server đã hủy request.

## 6. concatMap: B **chưa được subscribe** khi A còn chạy

Với `concatMap`, outer B có thể phát khi inner A vẫn active, nhưng B **xếp hàng**; projection/inner subscription B chỉ bắt đầu sau khi A hoàn tất. Điều này đặc biệt quan trọng khi thực hiện các thao tác ghi tuần tự.

~~~typescript
import { concatMap } from 'rxjs';

it('concatMap đợi A complete rồi mới subscribe B', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a-b----|');
    const inner$ = cold('--x--|');

    const result$ = outer$.pipe(
      concatMap(() => inner$)
    );

    expectObservable(result$).toBe('---x----x--|');

    expectSubscriptions(inner$.subscriptions).toBe([
      '-^----!',     // A: @1 đến @6.
      '------^----!', // B: @6 đến @11, không phải @3.
    ]);
  });
});
~~~

| Frame | Sự kiện | Tại sao quan trọng? |
|---:|---|---|
| 1 | Outer a, inner A subscribe | Bắt đầu A |
| 3 | Outer b, A phát x | B được ghi nhận vào queue nhưng **chưa subscribe** |
| 6 | A complete | B mới được subscribe |
| 8 | Inner B phát x | Result phát x(B) |
| 8 | Outer đã complete | Còn B nên result chưa complete |
| 11 | B complete | Result complete |

Với source trong ví dụ, outer hoàn tất ở frame 8; `concatMap` vẫn cho B đã queue chạy đến frame 11. Đây là một trong những điểm dễ nhầm giữa **outer completion** và **active/queued inner completion**.

### 6.1. Với thao tác ghi, serialize chưa đủ

Giả sử A và B đều sửa entity `task-42`. Nếu B được chuẩn bị từ lúc click với `expectedVersion=7`, `concatMap` sẽ gửi B tuần tự **nhưng vẫn dùng version cũ** sau khi A xác nhận version 8. Hàng đợi bảo vệ thứ tự client, **không thay** việc đọc version mới tại thời điểm inner B bắt đầu và server kiểm tra CAS nguyên tử.

### 6.2. Một inner không complete thì điều gì xảy ra?

Nếu A là một `Subject` không bao giờ complete, `concatMap` sẽ **không subscribe B**, dù B đã phát từ outer. Với HTTP hữu hạn điều này thường không xảy ra, nhưng với WebSocket/hot stream dài hạn, `concatMap` có thể khiến queue tắc vô hạn. Marble test cần kiểm tra completion policy, `take`/`timeout` hoặc thiết kế inner hữu hạn khi nghiệp vụ yêu cầu tuần tự.

## 7. mergeMap: hai inner tồn tại đồng thời

`mergeMap` subscribe mỗi inner khi outer phát, trong giới hạn concurrency đã cấu hình. Với mặc định không hạn chế theo bài toán nhỏ, A và B có thể cùng active.

~~~typescript
import { mergeMap } from 'rxjs';

it('mergeMap cho A và B active đồng thời', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a---b----|');
    const inner$ = cold('---x---|');

    const result$ = outer$.pipe(
      mergeMap(() => inner$)
    );

    expectObservable(result$).toBe('----x---x---|');

    expectSubscriptions(inner$.subscriptions).toBe([
      '-^------!',      // A: @1 đến @8.
      '-----^------!',  // B: @5 đến @12.
    ]);
  });
});
~~~

Ở frame 5, B được subscribe trong khi A vẫn active cho đến frame 8. Khoảng **[5,8)** có hai inner subscriptions đồng thời. Đây là điều cần xác nhận nếu ứng dụng yêu cầu concurrency tối đa 2 hoặc muốn tránh hai subscription vào cùng hot resource.

### 7.1. Không phải lúc nào song song cũng là lỗi

Nếu A tải dữ liệu của sản phẩm 1 và B tải sản phẩm 2 độc lập, `mergeMap` có thể hợp lý. Nhưng với hai POST/PATCH cùng entity, response về đảo thứ tự có thể dẫn đến state sai nếu không có server version và callback guard.

### 7.2. Giới hạn concurrency

`mergeMap(project, concurrent)` có thể giới hạn số inner active. Khi đạt giới hạn, các outer emissions còn lại được xếp chờ. Muốn test giới hạn, phải assert **không có subscription của inner thứ ba trước khi một inner trước kết thúc**, không chỉ assert thứ tự output.

## 8. exhaustMap: outer B bị bỏ nên **không có inner B subscription**

`exhaustMap` không xếp hàng B và cũng không hủy A. Khi inner A còn active, B bị bỏ qua; sau khi A complete, outer C tới thì mới được subscribe.

~~~typescript
import { exhaustMap } from 'rxjs';

it('exhaustMap bỏ B và chỉ subscribe A, C', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a--b----c----|');
    const inner$ = cold('----x--|');

    const result$ = outer$.pipe(exhaustMap(() => inner$));

    expectObservable(result$).toBe('-----x-------x--|');

    expectSubscriptions(inner$.subscriptions).toBe([
      '-^------!',         // A bắt đầu @1, end @8.
      '---------^------!', // C bắt đầu @9, end @16.
    ]);
  });
});
~~~

| Frame | Outer/inner | Kết quả |
|---:|---|---|
| 1 | Outer phát a | Subscribe inner A |
| 4 | Outer phát b | B **bị bỏ**, không có subscription |
| 5 | A phát x | Result phát x |
| 8 | A complete | `exhaustMap` hết bận |
| 9 | Outer phát c | Subscribe inner C |
| 13 | C phát x | Result phát x |
| 14 | Outer complete | Result chờ inner C |
| 16 | C complete | Result complete |

Để chứng minh B thật sự bị bỏ, cần **hai subscription logs A và C, không phải ba**. Một test chỉ kiểm tra output đôi khi không phân biệt “không tạo B” và “B có chạy nhưng không phát gì”.

### 8.1. Khi nào dùng exhaustMap?

- Nút **Submit một lần**: bỏ double-click khi request trước pending có thể phù hợp.
- Hai ý định **Save khác nhau đều phải được xử lý**: bỏ B có thể sai; nên dùng queue hoặc thông báo rõ B không được nhận.
- Các thao tác không được mất như ghi nhận thanh toán/bình luận: cần hiểu ngữ nghĩa command và idempotency; đừng xem `exhaustMap` là bảo đảm giao dịch.

Khi outer B bị bỏ, **UI không được báo “Đang lưu B”** nếu executor không nhận lệnh B. Test state acceptance cần tương ứng với subscription test.

## 9. Ma trận kiểm thử bốn higher-order operators

| Operator | B đến khi A active | B subscribe lúc nào? | A bị hủy vì B? | B có thể bị mất? |
|---|---|---|---|---|
| `switchMap` | Thay inner | Ngay lúc B | **Có** | Không |
| `concatMap` | B được queue | Sau khi A complete | Không | Không, nếu queue còn tồn tại |
| `mergeMap` | B chạy song song | Ngay nếu còn concurrency slot | Không | Không mặc định |
| `exhaustMap` | B bị bỏ | **Không subscribe** | Không | **Có** |

~~~text
Minh họa trừu tượng khi B tới lúc A đang active:

switchMap:
  A:  --^----!
  B:  -------^----!

concatMap:
  A:  --^--------!
  B:  -----------^----!

mergeMap:
  A:  --^--------!
  B:  -------^--------!

exhaustMap:
  A:  --^--------!
  B:  (không có subscription)
~~~

Đây là sơ đồ minh họa **không có outer/inner marble cụ thể**, không phải code `toBe` có thể dùng nguyên xi. Các frame đúng phải được suy ra từ nguồn cold/hot trong từng bài test.

### Cẩn thận khi dùng spy cho projection function

~~~typescript
const inner$ = cold('--x|');
const getInner = jasmine.createSpy('getInner')
  .and.returnValue(inner$);
~~~

Một `outer.next('b')` không chứng minh `getInner` đã được gọi, cũng không chứng minh inner B đã được subscribe. `concatMap` có thể trì hoãn việc xử lý B; `exhaustMap` bỏ B. Nếu điều bạn cần chứng minh là **tài nguyên thực sự được mở**, hãy assert `inner$.subscriptions` hoặc đếm callback từ `new Observable(subscriber => ...)`.

## 10. Outer complete không nhất thiết ngừng active inner

Với `switchMap`, khi outer complete bình thường và đang có inner active, flattened result thường **chờ inner complete**. Điều này khác việc consumer chủ động unsubscribe result.

~~~typescript
import { switchMap } from 'rxjs';

it('outer complete @5 nhưng result đợi inner complete @7', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a---|');
    const inner$ = cold('-----x|');

    const result$ = outer$.pipe(switchMap(() => inner$));

    expectObservable(result$).toBe('------x|');
    expectSubscriptions(outer$.subscriptions).toBe('^----!');
    expectSubscriptions(inner$.subscriptions).toBe('-^-----!');
  });
});
~~~

Outer complete frame 5; inner subscribe frame 1, phát x frame 6 và complete frame 7; result không complete tại frame 5. Khi outer đã complete nhưng active inner là `NEVER`, flattened result cũng có thể không complete.

**Với explicit unsubscribe thì khác:**

~~~typescript
const subscription = selectedId$.pipe(
  switchMap((id) => api.watch(id))
).subscribe(consume);

subscription.unsubscribe();
// Dọn subscription tree: outer và active inner,
// miễn custom Observable tuân thủ teardown contract.
~~~

Có thể kiểm thử explicit unsubscribe bằng tham số thứ hai của `expectObservable(result$, '...!')` rồi so `inner.subscriptions`. Đừng sử dụng việc outer phát `|` làm giả lập cho component destroy; hai sự kiện có semantics khác nhau.

## 11. Vị trí takeUntil: trước switchMap có thể để inner sống tiếp

Một lỗi điển hình trong Angular là viết `takeUntil(destroy$)` hoặc `takeUntilDestroyed(destroyRef)` **trước** `switchMap`. Khi notifier phát, outer được complete, nhưng inner đang active có thể còn sống và tiếp tục emit.

### 11.1. Đặt sau switchMap: toàn bộ pipeline dừng ở frame 9

~~~typescript
import { switchMap, takeUntil } from 'rxjs';

it('takeUntil sau switchMap dọn cả outer và inner', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, hot, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a----b-----|');
    const inner$ = cold('--x---y---|');
    const destroy$ = hot('---------s');

    const result$ = outer$.pipe(
      switchMap(() => inner$),
      takeUntil(destroy$)
    );

    expectObservable(result$).toBe('---x----x|');
    expectSubscriptions(outer$.subscriptions).toBe('^--------!');
    expectSubscriptions(inner$.subscriptions).toBe([
      '-^----!',    // A bị B thay ở @6.
      '------^--!', // B bị notifier hủy ở @9.
    ]);
  });
});
~~~

Frame 8, B phát x; frame 9, notifier phát và result complete; B chưa được phát y ở frame 12. `expectSubscriptions(outer$.subscriptions)` cũng chứng minh outer bị dọn ở frame 9, **trước** complete tự nhiên của outer frame 12.

### 11.2. Đặt trước switchMap: inner vẫn tới frame 12

~~~typescript
it('takeUntil trước switchMap KHÔNG dọn active inner', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, hot, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a---------|');
    const inner$ = cold('--x----y---|');
    const destroy$ = hot('-----s');

    const result$ = outer$.pipe(
      takeUntil(destroy$),
      switchMap(() => inner$)
    );

    expectObservable(result$).toBe('---x----y---|');
    expectSubscriptions(outer$.subscriptions).toBe('^----!');
    expectSubscriptions(inner$.subscriptions)
      .toBe('-^----------!');
  });
});
~~~

**Giải nghĩa:** outer A ở frame 1 làm inner subscribe; notifier ở frame 5 complete outer; inner vẫn phát y frame 8 và complete frame 12, nên result cũng complete frame 12.

### 11.3. Cách dùng trong component Angular

~~~typescript
// DỄ GÂY LEAK inner khi component destroy:
route.paramMap.pipe(
  takeUntilDestroyed(destroyRef),
  switchMap((params) => api.watch(params.get('id')))
).subscribe(render);

// THƯỜNG ĐÚNG với yêu cầu hủy toàn cây subscription:
route.paramMap.pipe(
  switchMap((params) => api.watch(params.get('id'))),
  takeUntilDestroyed(destroyRef)
).subscribe(render);
~~~

`takeUntilDestroyed` đến từ `@angular/core/rxjs-interop`; `DestroyRef` cần được lấy trong DI scope thực sự sở hữu subscription. Một service ở root dùng `DestroyRef` root không tự dừng subscription chỉ vì component gọi service bị hủy.

### 11.4. Notifier complete không phải notifier next

`takeUntil(notifier$)` dừng nguồn khi notifier **phát next**. Notifier chỉ `complete` thì không cắt nguồn:

~~~typescript
it('notifier complete không ngắt source', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('--a--b--|');
    const notifier$ = cold('----|');

    expectObservable(source$.pipe(takeUntil(notifier$)))
      .toBe('--a--b--|');

    expectSubscriptions(source$.subscriptions).toBe('^-------!');
  });
});
~~~

Nếu notifier `error`, result cũng error; không được coi error như một `next` dừng sạch. Với notifier dùng `Subject<void>`, cần chắc chắn lúc destroy có `next()` trước khi `complete()` nếu dựa vào `takeUntil` theo cách thủ công.

## 12. Đọc teardown log khi hai hành động cùng frame

`expectSubscriptions` cho biết hai mốc subscribe/unsubscribe, nhưng không luôn nói rõ **thứ tự callback trong cùng một frame**. Có thể đo trực tiếp bằng `new Observable` và closure, trong khi scheduler vẫn điều khiển emissions.

~~~typescript
import { Observable, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('teardown A trước khi subscribe B', () => {
  const events: string[] = [];
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const outer$ = hot('-a----b------|');

    const result$ = outer$.pipe(
      switchMap((key) =>
        new Observable<string>((observer) => {
          events.push('subscribe:' + key + '@' + scheduler.frame);

          const sub = cold('---v----|', {
            v: key,
          }).subscribe(observer);

          return () => {
            sub.unsubscribe();
            events.push('unsubscribe:' + key + '@' + scheduler.frame);
          };
        })
      )
    );

    expectObservable(result$).toBe('----a----b----|');
  });

  expect(events).toEqual([
    'subscribe:a@1',
    'unsubscribe:a@6',
    'subscribe:b@6',
    'unsubscribe:b@14',
  ]);
});
~~~

Dòng `unsubscribe:a@6` đứng **trước** `subscribe:b@6`, cho thấy callback teardown A được chạy trước khi B mở subscription. B tự complete tại frame 14 nên callback teardown B chạy frame 14.

**Chú ý:** `TestScheduler.run` flush các subscription và assertions trong quá trình run; mảng `events` phải được kiểm tra **sau khi `run` trả về**, không assert trước khi virtual scheduler thực thi.

### 12.1. Teardown của Observable so với finalize

~~~typescript
import {
  finalize,
  Observable,
} from 'rxjs';

const stream$ = new Observable<number>((subscriber) => {
  console.log('subscribe');
  const timer = setInterval(() => subscriber.next(1), 1000);

  return () => {
    clearInterval(timer);
    console.log('source teardown');
  };
}).pipe(
  finalize(() => console.log('finalize'))
);
~~~

`finalize` chạy khi stream kết thúc bằng **complete, error hoặc unsubscribe**. Test chỉ assert `finalize` đã chạy **không đủ** để kết luận stream đã phát `complete`. Cần thêm `expectObservable(...).toBe('...|')` nếu completion là hợp đồng, hoặc ghi log callback `complete/error` để phân biệt nguyên nhân. Ví dụ timer ở trên chỉ giải thích cách teardown; test thật nên thay timer bằng virtual scheduler/fake clock.

### 12.2. Explicit unsubscribe output hủy cả active inner

~~~typescript
it('unsubscribe result ở frame 6 dọn active inner', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a---------|');
    const inner$ = cold('--x---y---|');
    const result$ = outer$.pipe(switchMap(() => inner$));

    // Subscribe result @0, chủ động unsubscribe @6.
    expectObservable(result$, '^-----!').toBe('---x');

    expectSubscriptions(outer$.subscriptions).toBe('^-----!');
    expectSubscriptions(inner$.subscriptions).toBe('-^----!');
  });
});
~~~

Inner A subscribe frame 1, phát x frame 3, sắp phát y frame 7; consumer unsubscribe result ở frame 6 nên A kết thúc frame 6, y không đến. Test **không mong result complete**, vì subscriber tự unsubscribe trước khi Observable phát completion.

## 13. Error: inner kết thúc và cách đặt catchError ảnh hưởng subscription sau đó

Nếu một inner error và không được catch, flattened result có thể error ngay, unsubscribe outer và không có cơ hội nhận emission B. Nếu xử lý lỗi **trong từng inner**, outer có thể tiếp tục nhận B.

### 13.1. Không catch: inner A error và outer bị hủy

~~~typescript
import { switchMap } from 'rxjs';

it('inner error chấm dứt toàn switchMap result', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a----b---|');
    const failing$ = cold('--#', undefined, 'network');

    const result$ = outer$.pipe(
      switchMap(() => failing$)
    );

    expectObservable(result$).toBe('---#', undefined, 'network');
    expectSubscriptions(outer$.subscriptions).toBe('^--!');
    expectSubscriptions(failing$.subscriptions).toBe('-^-!');
  });
});
~~~

A subscribe frame 1, inner error frame 3, result error ở frame 3; outer unsub frame 3, nên B phát frame 6 **không còn được xử lý**.

### 13.2. Catch trong inner: A lỗi nhưng B vẫn được subscribe

~~~typescript
import {
  catchError,
  of,
  switchMap,
} from 'rxjs';

it('catchError bên trong giữ outer tiếp tục nhận B', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a----b---|');
    const failing$ = cold('--#', undefined, 'network');
    const succeeding$ = cold('--x|');

    const result$ = outer$.pipe(
      switchMap((key) =>
        (key === 'a' ? failing$ : succeeding$).pipe(
          catchError(() => of('E'))
        )
      )
    );

    expectObservable(result$).toBe('---E----x-|');
    expectSubscriptions(failing$.subscriptions).toBe('-^-!');
    expectSubscriptions(succeeding$.subscriptions).toBe(
      '------^--!'
    );
  });
});
~~~

`catchError(() => of('E'))` biến lỗi A thành một notification `next('E')` rồi inner A complete. B đến frame 6, subscribe inner B, phát x frame 8; outer complete frame 10 nên result cũng complete frame 10 khi inner B đã complete frame 9.

**Chú ý:** trạng thái lỗi UI không nhất thiết là chuỗi `'E'`. Production có thể map sang kiểu discriminated union, ví dụ `{kind:'error', query}`, để render/Retry đúng. Mục đích test là xác nhận **luồng nhận query B không bị lỗi A chấm dứt**.

### 13.3. finalize có chạy sau error không?

Có, `finalize` được gọi khi subscription kết thúc vì error. Nếu bạn cần chứng minh “request bị **cancel do query mới**” thay vì “request tự error”, chỉ kiểm tra `finalized=true` không đủ; cần phối hợp subscription marbles, timeline outer và error/output expectations.

## 14. Hot inner: subscribe muộn không nhận lại sự kiện đã phát

Không phải inner nào cũng `cold`. Ví dụ khi outer chọn một kênh WebSocket có sẵn, mỗi lần subscribe tham gia một stream **đang phát theo thời gian chung**.

~~~typescript
it('hot inner không replay event phát trước subscribe', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, hot, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-----x------|'); // Chọn kênh ở @5.
    const inner$ = hot('--a---b---c---|');

    const result$ = outer$.pipe(
      switchMap(() => inner$)
    );

    expectObservable(result$).toBe('------b---c---|');

    expectSubscriptions(inner$.subscriptions).toBe(
      '-----^--------!' // Subscribe @5, source complete @14.
    );
  });
});
~~~

Inner hot phát a ở frame 2 **trước** lúc subscribe frame 5 nên subscriber không thấy a; b ở frame 6 và c ở frame 10 được nhận. Outer complete frame 12, nhưng result đợi hot inner complete frame 14.

### 14.1. Không nhầm hot Observable với ReplaySubject

Một `BehaviorSubject` hoặc `ReplaySubject(1)` có thể phát lại giá trị ngay lúc subscribe, nên output khác một `Subject` thuần. Nếu yêu cầu test là “subscriber mới có được snapshot hiện tại không?”, cần xác định **semantics của nguồn**; không giả định mọi hot source đều không replay.

### 14.2. Hot stream chia sẻ và quyền sở hữu tài nguyên

Unsubscribe một consumer của hot stream không nhất thiết đóng WebSocket mà service root sở hữu. Marble subscription cho biết consumer nào không còn đăng ký, **không tự chứng minh socket đã được close**. Nếu kiểm thử gateway có reference counting, cần thêm spy/assertion trên logic `connect/disconnect/close` của gateway.

## 15. Async timing: debounce và thời điểm thay inner

Một UX search thường có:

~~~typescript
query$.pipe(
  debounceTime(250),
  distinctUntilChanged(),
  switchMap((term) => api.search(term))
);
~~~

`switchMap` chỉ nhận input **sau khi debounce phát giá trị**. Khi người dùng vừa gõ query B, request A có thể vẫn active **cho đến khi B qua debounce**. Đây không nhất thiết là lỗi; đó là hợp đồng pipeline.

Có thể test với frame ảo và khoảng debounce 2 units:

~~~typescript
import {
  debounceTime,
  switchMap,
} from 'rxjs';

it('request A chỉ bị thay khi B qua debounce', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const rawQuery$ = cold('-a--b-----------|');
    const http$ = cold('----x|');

    const result$ = rawQuery$.pipe(
      debounceTime(2),
      switchMap(() => http$)
    );

    expectObservable(result$).toBe('----------x-----|');

    expectSubscriptions(http$.subscriptions).toBe([
      '---^--!',      // A subscribe @3, hủy @6.
      '------^----!', // B subscribe @6, complete @11.
    ]);
  });
});
~~~

Trong ví dụ, A raw @1 → debounce A emit @3 → inner A subscribe @3. Raw B tới @4, nhưng B chỉ qua debounce ở @6, nên inner A **chưa bị hủy tại @4**; A bị hủy ở @6. Inner A đáng lẽ phát x @7, không kịp. Inner B phát x @10, hoàn tất @11; outer complete @16 nên result complete @16.

Nếu UX yêu cầu **ngay lập tức ẩn data A khi input raw B đổi**, cần một Signal/UI state biểu đạt `draftQuery` khác `submittedQuery`, hoặc một cơ chế invalidation sớm. Không suy việc debounce + switchMap đồng nghĩa cancel ngay trên mỗi phím.

### 15.1. Dùng time progression thay vì đếm hàng trăm dấu -

Với `TestScheduler.run` có thể dùng cú pháp progression như `'250ms'` theo đúng cách parser chèn khoảng thời gian; khi ghi chuỗi kết hợp emission với time progression, nên tránh vô tình cộng thừa frame tại ký tự `a`/`|`. Với bài cần kiểm tra chính xác subscribe/unsubscribe, các test ngắn bằng `-` thường dễ audit hơn. Khi duration lớn, tạo helper timeline hoặc assert `scheduler.frame` trong test để tránh sơ đồ khó đọc.

## 16. Synchronous inner: mốc subscription có thể bằng mốc kết thúc

Không phải inner nào cũng kéo dài nhiều frames. Ví dụ:

~~~typescript
import {
  of,
  switchMap,
} from 'rxjs';

const result$ = outer$.pipe(
  switchMap((id) => of(id))
);
~~~

`of(id)` có thể phát và complete **đồng bộ ngay trong lời gọi subscribe**. Khi ghi subscription log, `subscribedFrame` và `unsubscribedFrame` có thể bằng nhau. Đây không phải leak hoặc lỗi test; đó là kết quả inner hoàn tất đồng bộ.

**Bẫy thường gặp:** dùng inner `of(...)` để test `switchMap` cancellation. Vì inner đã complete trước outer B, B **không có gì để hủy**, nên test đó không thể chứng minh khả năng unsubscribe inner đang chạy. Muốn xác minh cancellation, chọn inner cold/hot **đủ dài để B đến trước inner complete**.

### 16.1. Sự kiện đúng cùng frame

Nếu outer B phát ở đúng frame mà inner A dự kiến phát y/complete, thứ tự notification có thể tùy cách scheduler đã enqueue callbacks. Để test hợp đồng nghiệp vụ dễ đọc, hãy chọn thời điểm B không trùng y khi không cần kiểm tra tie-breaking. Nếu phải kiểm tra tie-breaking, dùng log từ `Observable`/`tap`/teardown và assert **thứ tự thực tế**, không chỉ subscription frames.

### 16.2. Promise không tự trở thành virtual time

`TestScheduler.run` không biến mọi `Promise.resolve(...)` bản địa hoặc lời gọi `fetch` thành emissions ảo theo cùng cách với `cold/hot`. Nếu code sử dụng native Promise/microtask, nên:
- Tách phần transformation RxJS và test bằng cold Observables;
- Dùng `fakeAsync/flushMicrotasks` hoặc test async phù hợp cho Promise thực;
- Dùng `HttpTestingController` cho Angular HttpClient;
- Không trộn đồng hồ thật với TestScheduler rồi kỳ vọng tests luôn deterministic.

## 17. Angular HttpTestingController: kiểm tra inner HTTP đã bị hủy

Marble test tốt cho operator semantics, nhưng khi nối với Angular `HttpClient`, cần thêm **test tích hợp** xác nhận inner HTTP subscription đang pending thực sự bị unsubscribe. `HttpTestingController` cho phép tạo request thử nghiệm, kiểm tra `TestRequest.cancelled` và quyết định khi nào flush response.

### 17.1. Test search dùng switchMap

~~~typescript
// search.service.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  HttpClient,
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  Subject,
  switchMap,
} from 'rxjs';

describe('HTTP inner subscription lifecycle', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('query B hủy GET A và chỉ nhận B', () => {
    const http = TestBed.inject(HttpClient);
    const controller = TestBed.inject(HttpTestingController);
    const queries$ = new Subject<string>();
    const results: string[][] = [];

    const subscription = queries$.pipe(
      switchMap((q) =>
        http.get<string[]>('/api/search', {
          params: { q },
        })
      )
    ).subscribe((items) => results.push(items));

    queries$.next('alpha');
    const requestA = controller.expectOne(
      (request) =>
        request.url === '/api/search'
        && request.params.get('q') === 'alpha'
    );

    expect(requestA.cancelled).toBeFalse();

    queries$.next('beta');

    // B kích hoạt switchMap unsubscribe inner A.
    expect(requestA.cancelled).toBeTrue();

    const requestB = controller.expectOne(
      (request) =>
        request.url === '/api/search'
        && request.params.get('q') === 'beta'
    );

    requestB.flush(['Kết quả beta']);

    expect(results).toEqual([
      ['Kết quả beta'],
    ]);

    subscription.unsubscribe();
    controller.verify({ ignoreCancelled: true });
  });
});
~~~

Điểm kiểm chứng không chỉ là `results` không chứa A: **`requestA.cancelled === true`** cho thấy client đã unsubscribe HTTP transport A. `ignoreCancelled:true` phù hợp khi test cố tình tạo request rồi hủy; trong các test không dự kiến cancellation, nên dùng `controller.verify()` chặt để phát hiện request còn tồn.

### 17.2. Mô phỏng timeout/lỗi A sau khi hủy

Sau khi `requestA.cancelled`, không nên cố `requestA.flush(...)` rồi xem như server đã gửi response thật vào Observable bị hủy: trong `HttpTestingController`, request đã cancelled không còn consumer thông thường. Nếu muốn chứng minh một **Promise/custom source không tôn trọng cancel** vẫn không ghi state cũ, viết fake API hỗ trợ kiểm soát resolve trực tiếp và kiểm tra **generation/request identity** ở tầng state.

**NgRx Signals, RxJS và backend là ba lớp bảo vệ khác nhau:**
- RxJS có thể unsubscribe inner cũ;
- reducer/SignalStore cần tránh commit callback không còn thuộc query/tenant/session hiện tại;
- backend quyết định kết quả truy vấn/mutation và quyền.

### 17.3. Test không được flush B trước khi B được tạo

Một test sai có thể `flush` response tự dựng trước khi pipeline tạo request và không thực sự kiểm tra inner lifecycle. Với `HttpTestingController`, hãy kiểm tra `expectOne` đúng mốc sau emission, rồi mới `flush`. Với `switchMap`, request B thường được tạo đồng bộ khi `queries$.next('beta')` nếu không có `debounceTime`/delay.

## 18. HTTP concatMap, mergeMap và exhaustMap: kiểm tra thứ tự tạo request

Cùng một API GET thử nghiệm có thể giúp phân biệt operators bằng **số lượng request đang active**. Chọn dữ liệu đơn giản để không trộn lỗi HTTP và event timing.

### 18.1. concatMap: B chưa tạo request trước khi A được flush

~~~typescript
import { concatMap, Subject } from 'rxjs';
import {
  HttpClient,
} from '@angular/common/http';

it('HTTP B chỉ mở sau khi HTTP A hoàn tất', () => {
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);
  const tasks$ = new Subject<string>();
  const values: string[] = [];

  const subscription = tasks$.pipe(
    concatMap((id) =>
      http.get<string>('/api/tasks/' + id)
    )
  ).subscribe((value) => values.push(value));

  tasks$.next('A');
  const reqA = controller.expectOne('/api/tasks/A');

  tasks$.next('B');
  controller.expectNone('/api/tasks/B'); // B đang queue.

  reqA.flush('Đã tải A');

  // A complete rồi mới có HTTP B.
  const reqB = controller.expectOne('/api/tasks/B');
  reqB.flush('Đã tải B');

  expect(values).toEqual(['Đã tải A', 'Đã tải B']);

  subscription.unsubscribe();
  controller.verify();
});
~~~

Đối với **PATCH ghi tuần tự**, nguyên tắc tương tự nhưng cần thêm test expectedVersion: nếu A trả version 8, request B phải được **tạo với version 8 tại thời điểm B bắt đầu**, không phải version 7 được chụp trước khi queue. Test chỉ xét order của GET chưa chứng minh business concurrency trên server.

### 18.2. mergeMap: A và B tạo request trước khi request nào complete

~~~typescript
import { mergeMap } from 'rxjs';

it('mergeMap có hai inner HTTP cùng active', () => {
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);
  const ids$ = new Subject<string>();
  const results: string[] = [];

  const subscription = ids$.pipe(
    mergeMap((id) => http.get<string>('/api/tasks/' + id))
  ).subscribe((result) => results.push(result));

  ids$.next('A');
  ids$.next('B');

  const a = controller.expectOne('/api/tasks/A');
  const b = controller.expectOne('/api/tasks/B');

  // Response về đảo thứ tự.
  b.flush('B');
  a.flush('A');

  expect(results).toEqual(['B', 'A']);

  subscription.unsubscribe();
  controller.verify();
});
~~~

Với `mergeMap`, output theo **thời điểm inner phát**, không nhất thiết theo thứ tự outer A/B. Điều này bình thường với GET hai entity độc lập, nhưng cần thận trọng với concurrent writes cùng entity.

### 18.3. exhaustMap: B không tạo request

~~~typescript
import { exhaustMap } from 'rxjs';

it('exhaustMap bỏ B khi A đang pending, nhưng nhận C sau A', () => {
  const http = TestBed.inject(HttpClient);
  const controller = TestBed.inject(HttpTestingController);
  const clicks$ = new Subject<string>();
  const result: string[] = [];

  const subscription = clicks$.pipe(
    exhaustMap((id) => http.get<string>('/api/tasks/' + id))
  ).subscribe((value) => result.push(value));

  clicks$.next('A');
  const a = controller.expectOne('/api/tasks/A');

  clicks$.next('B');
  controller.expectNone('/api/tasks/B');

  a.flush('A');

  clicks$.next('C');
  const c = controller.expectOne('/api/tasks/C');
  c.flush('C');

  expect(result).toEqual(['A', 'C']);

  subscription.unsubscribe();
  controller.verify();
});
~~~

Trong sản phẩm, “B không tạo request” cũng phải tương ứng với UI: nếu B là một Save được chấp nhận như một command bắt buộc, bỏ B có thể là lỗi nghiệp vụ; không nên chỉ nhìn test PASS của `exhaustMap` rồi cho là thiết kế đúng.

### 18.4. Ba test này đo được gì?

| Assertion | Kết luận được hỗ trợ | Không kết luận được |
|---|---|---|
| `controller.expectNone('/api/tasks/B')` khi A pending | Chưa tạo HTTP B tại mốc đó | B sẽ luôn thành công về sau |
| Hai `expectOne` đồng thời | Có hai HTTP inner subscriptions | Backend sẽ commit theo thứ tự outer |
| `requestA.cancelled` | Client đã unsubscribe GET A | Server chắc chắn ngừng xử lý A |
| B tạo sau `flush(A)` | B chỉ bắt đầu sau inner A complete | B dùng đúng server version nếu không assert body |
| `controller.verify()` PASS | Không còn HTTP requests chưa match/flush theo test | Không còn mọi subscription ngoài HttpClient |

## 19. Test Angular component destroy: ngừng toàn pipeline

Một component Angular có thể inject `DestroyRef` và dùng `takeUntilDestroyed` ở **cuối pipeline**. Cần test destroy **fixture**, không chỉ gọi method `stop()` tự tạo để chứng minh DI lifecycle cleanup đúng.

~~~typescript
import {
  Component,
  DestroyRef,
  inject,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  HttpClient,
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';

@Component({
  standalone: true,
  template: '',
})
class SearchHostComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly query$ = new Subject<string>();
  readonly results: string[] = [];

  constructor() {
    this.query$.pipe(
      switchMap((query) =>
        this.http.get<string>(
          '/api/search/' + encodeURIComponent(query)
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((result) => this.results.push(result));
  }
}

it('destroy fixture hủy inner HTTP đang pending', () => {
  TestBed.configureTestingModule({
    imports: [SearchHostComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(
    SearchHostComponent
  );
  const controller = TestBed.inject(HttpTestingController);

  fixture.componentInstance.query$.next('A');

  const request = controller.expectOne('/api/search/A');
  expect(request.cancelled).toBeFalse();

  fixture.destroy();

  expect(request.cancelled).toBeTrue();
  controller.verify({ ignoreCancelled: true });
});
~~~

**Vì sao test component khác marble test?** `expectSubscriptions` chứng minh ngữ nghĩa RxJS với virtual time. `fixture.destroy()` chứng minh **DestroyRef của component đúng scope** thực sự trigger teardown của HTTP inner tại runtime Angular test.

### 19.1. Root service không tự destroy khi component đóng

Nếu bạn chuyển `query$`/pipeline vào một service `providedIn:'root'`, `DestroyRef` lấy trong service có thể thuộc root scope. Destroy component **không** nhất thiết unsubscribe service pipeline. Khi cần consumer-specific lifetime, component nên sở hữu subscription, hoặc root service phải cung cấp method `connect/disconnect` với contract rõ.

### 19.2. Route reuse và scope thay đổi

Destroy không phải cách duy nhất ngừng inner. Khi Angular Router giữ nguyên component mà chỉ đổi route param, `switchMap` cần thấy ID mới để unsubscribe inner cũ. Test có thể dùng `Subject<ParamMap>` thay Router thật cho operator contract, hoặc RouterTestingHarness cho integration behavior. Đừng chỉ test destroy trong khi lỗi thực xảy ra khi **ID đổi mà component vẫn sống**.

### 19.3. Dừng client không phải rollback mutation backend

Nếu inner là `PATCH /api/order` thay vì GET, `request.cancelled` không chứng minh server chưa commit. Với writes cần thêm contract server như ETag/version hoặc idempotency key. Test của bài này kiểm tra vòng đời inner; **bảo đảm nhất quán dữ liệu xuyên nhiều client** thuộc các tầng xử lý khác.

## 20. Các trường hợp nâng cao: retry, shareReplay, source vô hạn

### 20.1. retry tạo **nhiều subscriptions** từ cùng một outer emission

Một outer phát đúng một ID A, nhưng inner bị lỗi và `retry(1)` sẽ tạo **lần subscription mới vào inner**. Nếu test chỉ đếm số outer emissions rồi giả định số inner subscriptions bằng nó, test sẽ sai.

~~~typescript
import { retry, switchMap } from 'rxjs';

it('retry(1) subscribe inner hai lần dù outer chỉ phát A', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a------|');
    const failingInner$ = cold('--#', undefined, 'boom');

    const result$ = outer$.pipe(
      switchMap(() =>
        failingInner$.pipe(retry(1))
      )
    );

    expectObservable(result$).toBe('-----#', undefined, 'boom');

    expectSubscriptions(failingInner$.subscriptions).toBe([
      '-^-!',   // Lượt đầu subscribe @1, error @3.
      '---^-!', // Retry subscribe @3, error @5.
    ]);

    expectSubscriptions(outer$.subscriptions).toBe('^----!');
  });
});
~~~

Khi source cold error ở frame 3, retry resubscribe ngay frame 3. Inner tiếp tục error frame 5, làm flattened result error và outer unsubscribe frame 5. **Không phải leak** khi thấy hai subscriptions: chúng là hai lượt thử thuộc cùng command A, theo retry policy.

Với HTTP mutation, retry không tự động an toàn: nếu server đã commit nhưng response thất lạc, retry có thể làm tác dụng kép. Cần idempotency/reconciliation contract phía backend; test inner subscriptions chỉ cho thấy số lần client đã cố gửi.

### 20.2. shareReplay có thể giữ upstream sống sau khi consumer unsubscribe

~~~typescript
import { shareReplay } from 'rxjs';

const shared$ = source$.pipe(
  shareReplay({
    bufferSize: 1,
    refCount: false,
  })
);
~~~

Với `refCount:false`, shared subscription có thể tiếp tục sống ở upstream sau khi một consumer unsubscribes; một inner subscription của consumer đã dừng **không đồng nghĩa upstream nguồn dùng chung đã dừng**. Đây là lựa chọn thiết kế cache/chia sẻ nguồn, không nhất thiết là bug, nhưng phải được kiểm thử đúng owner:

- **Consumer subscription:** khi query B đến, subscriber A vào `shared$` có bị dọn không?
- **Shared upstream:** khi số consumer về 0, nguồn `source$` có còn active không theo policy?
- **Cache/replay:** subscriber mới có nhận lại dữ liệu cũ hay không? Có được phép replay sau logout/đổi tenant?
- **Source completion:** stream shared đã complete có thể giữ giá trị cache tùy cấu hình/phiên bản; không tự suy refCount xử lý mọi trường hợp.

Với `refCount:true`, shared source thường có thể unsubscribe upstream khi subscriber count về 0 nếu nguồn còn sống, nhưng semantics reset/cache phụ thuộc operator và lifecycle. Test `source$.subscriptions` chứ không chỉ test output `shared$`. Đặc biệt tránh dùng `shareReplay(1)` singleton không giới hạn với dữ liệu nhạy cảm xuyên nhiều phiên.

### 20.3. Inner vô hạn: completion assertion cần thiết kế rõ

~~~typescript
import { NEVER, concatMap } from 'rxjs';

const result$ = outer$.pipe(
  concatMap(() => NEVER)
);
~~~

Khi A được subscribe vào `NEVER`, B của `concatMap` sẽ nằm trong queue mãi nếu không có operator giới hạn hoặc explicit unsubscribe. Một marble test phải có **điểm unsub rõ** (tham số subscription của `expectObservable`) thay vì chờ test tự complete. Nếu bài toán muốn “nhận một event đầu rồi chuyển sang B”, hãy dùng `take(1)` cho inner hoặc một protocol chấm dứt hữu hạn rõ ràng.

### 20.4. Grouped synchronous emissions và tie-breaking

Marble `'(ab)'` phát a và b trong cùng frame. Nó hữu ích để test kết quả đồng thời, nhưng các ký tự ngoặc vẫn tham gia quy ước parser/time progression; đừng cộng trừ frame bằng mắt dựa trên số ký tự thô mà bỏ qua cú pháp nhóm. Nếu cần xác minh thứ tự teardown và subscribe **trong cùng frame**, dùng log `scheduler.frame` như mục 12 để assertion dễ hiểu hơn.

### 20.5. Kiểm thử cancellation và lỗi không được chỉ dựa vào complete flag

Một inner có thể hoàn tất tự nhiên, error hoặc bị cancel; ba trường hợp đều làm `Subscription.closed===true` và có thể gọi `finalize`. Kiểm thử tốt sẽ phân biệt bằng **lý do và thời gian**:

| Tình huống | Assertion chính |
|---|---|
| Inner tự complete | `expectObservable` có `|`; `expectSubscriptions` end tại frame complete |
| Inner error | `expectObservable` có `#`; outer có thể bị unsub |
| Inner bị outer B thay | Subscription A end **đúng lúc B**, trước complete dự kiến của A |
| Inner bị component destroy | End đúng lúc destroy notifier/`fixture.destroy()` |
| Inner không bao giờ subscribe | Không có subscription log của inner đó |
| Retry sau error | Có **thêm một subscription log** cho cùng source |
| Shared upstream còn sống | Quan sát upstream/log riêng, không suy từ consumer |

## 21. Quy trình thiết kế marble test đáng tin cậy

### 21.1. Bước 1: viết hợp đồng bằng câu văn

Ví dụ: “Khi query B đến, inner HTTP A phải unsubscribe **trước khi** response A phát; B phải được subscribe ngay; nếu component destroy, cả outer và inner active phải được dọn.”

Đừng bắt đầu bằng việc đoán một chuỗi `'-a---b-| '` rồi sửa kỳ vọng đến khi test PASS. Hãy bắt đầu từ **semantics**; marbles là biểu diễn có thể thực thi của semantics đó.

### 21.2. Bước 2: lập bảng frame

| Frame | Outer | Inner A | Inner B | Result |
|---:|---|---|---|---|
| 1 | A | subscribe | — | — |
| 3 | — | x | — | x |
| 6 | B | unsubscribe | subscribe | — |
| 8 | — | — | x | x |
| 12 | — | — | y | y |
| 13 | complete | — | vẫn active | chưa complete |
| 16 | — | — | complete | complete |

Từ bảng này, viết output marble và subscription marbles. Nếu test cần xem **synchronous ordering** trong cùng frame, thêm event log.

### 21.3. Bước 3: kiểm tra cả outer lẫn inner khi có hủy

~~~typescript
expectObservable(result$).toBe(expectedOutput);
expectSubscriptions(outer$.subscriptions)
  .toBe(expectedOuterSubs);
expectSubscriptions(inner$.subscriptions)
  .toBe(expectedInnerSubs);
~~~

Nếu outer source là hot Subject/ngữ cảnh DI không trực tiếp có `.subscriptions`, có thể bọc `new Observable` ghi log subscribe/teardown. Không ép `Subject` thật thành một cold source chỉ để có sẵn log nếu điều đó thay đổi contract cần kiểm thử.

### 21.4. Bước 4: chọn nguồn chạy đủ lâu

Để chứng minh hủy A khi B tới, **A phải còn active lúc B tới**. Nếu A là `of(value)` hoàn tất đồng bộ, cancellation không xảy ra. Một inner `cold('--x---y---|')` với outer B ở frame 6 có thể cho thấy A.y bị loại do unsubscribe.

### 21.5. Bước 5: assert kết quả và side effect riêng

Giá trị result đúng không chứng minh HTTP cũ bị hủy. `expectSubscriptions` đúng không chứng minh state được cập nhật với query B. Cần cả hai và đôi khi thêm:

- Spy vào `connect/close` của gateway thực sự sở hữu WebSocket.
- Test NgRx reducer/SignalStore guard theo request ID, route/tenant/session.
- `HttpTestingController` xác nhận `cancelled` khi Angular component destroy.
- Backend integration test cho transaction/idempotency nếu inner là mutation.

### 21.6. Bước 6: tránh tests phụ thuộc may rủi

- Không dùng `setTimeout(1000)` trong test marble.
- Không phối trộn fake timers của test runner với TestScheduler mà không hiểu scheduler nào sở hữu thời gian.
- Không tạo native Promise “lén” trong virtual-time stream rồi cho rằng `flush` sẽ chạy microtask đó.
- Không dùng `done` callback và `scheduler.run` lẫn nhau khi toàn bộ pipeline có thể mô phỏng đồng bộ.
- Không assert `inner$.subscriptions` trong callback `run` **trước khi scheduler flush**, nếu dùng event log được tính sau.
- Không tạo các mốc sự kiện cùng frame khi không cần kiểm tra tie-breaking.
- Không ghép nhiều test tình huống độc lập thành một mutable Subject dùng chung, dễ bị state leak giữa test cases.

### 21.7. Test runner, phiên bản và tính tương thích

Các ví dụ dùng `TestScheduler.run` theo RxJS 7 và APIs thường dùng của Angular `HttpTestingController`. Tùy dự án dùng Jasmine/Jest/Vitest, cú pháp `expect`, cách chạy async test và import paths có thể khác. Tách mỗi `TestScheduler` riêng theo test, hoặc tạo mới trong `beforeEach`; không giữ một scheduler đang có queued tasks dùng lại giữa các bài test.

**Không giả định test PASS vì TypeScript compile:** các chuỗi marbles phải được kiểm tra bằng runner của dự án ở bước Content QA/CI thích hợp. Khi nguyên nhân thay đổi do source hot/cold hoặc thời điểm subscription, cập nhật hợp đồng/test chứ không chỉ thêm dấu `-` ngẫu nhiên để đổi kỳ vọng.

## 22. Bài thực hành: xác định thời điểm subscription trước khi chạy test

Bạn đang triển khai một màn hình Angular tải danh sách theo tham số. Bốn bộ dữ liệu dưới đây là **bốn ca độc lập**, không phải một pipeline nối tiếp; không cộng dồn frame giữa chúng. Mỗi ca dùng `TestScheduler.run` với quy ước một dấu `-` tương ứng một frame ảo.

**Yêu cầu chung cho mỗi ca:** xác định (1) output marble; (2) mọi inner subscription marble; (3) inner nào bị cancel/bỏ/đợi; (4) khi nào result complete. Sau đó viết `expectObservable` **và** `expectSubscriptions` để chứng minh câu trả lời.

### Ca A — switchMap thay inner cũ bằng inner mới

~~~typescript
const outer$ = cold('-a----b------|');
const inner$ = cold('--x---y---|');
const result$ = outer$.pipe(
  switchMap(() => inner$)
);
~~~

Hãy trả lời:

1. A được subscribe ở frame nào? Khi nào A lẽ ra phát `x` và `y`?
2. B đến frame nào? A có còn active khi B đến không?
3. A bị unsubscribe ở frame nào? Vì sao A.y không xuất hiện?
4. B được subscribe vào frame nào? B phát x/y khi nào?
5. Outer complete frame nào? Result complete frame nào?
6. Nếu thay `switchMap` bằng `mergeMap`, A.y có bị bỏ không (giả định không có filter khác)?

### Ca B — concatMap và hàng đợi

~~~typescript
const outer$ = cold('-a-b----|');
const inner$ = cold('--x--|');
const result$ = outer$.pipe(
  concatMap(() => inner$)
);
~~~

Hãy trả lời:

1. B là **outer emission** ở frame nào? Điều đó có nghĩa inner B đã subscribe chưa?
2. A complete frame nào? Inner B bắt đầu lúc nào?
3. Inner B phát x/complete khi nào?
4. Result complete tại frame của outer hay của inner B?
5. Nếu inner A không bao giờ complete, B có được subscribe không?
6. Vì sao trường hợp ghi hai thay đổi trên cùng entity vẫn cần backend version/CAS ngoài `concatMap`?

### Ca C — exhaustMap bỏ emission khi đang bận

~~~typescript
const outer$ = cold('-a--b----c----|');
const inner$ = cold('----x--|');
const result$ = outer$.pipe(
  exhaustMap(() => inner$)
);
~~~

Hãy trả lời:

1. Inner A sống ở khoảng frame nào?
2. B phát ở frame nào; liệu có xuất hiện một subscription B không?
3. C đến khi A còn active không?
4. Inner C phát x khi nào; result complete khi nào?
5. Nếu B là lệnh Save bắt buộc, chọn `exhaustMap` có phù hợp không?

### Ca D — takeUntil đặt trước hoặc sau switchMap

~~~typescript
const outer$ = cold('-a---------|');
const inner$ = cold('--x----y---|');
const destroy$ = hot('-----s');

const unsafe$ = outer$.pipe(
  takeUntil(destroy$),
  switchMap(() => inner$)
);

const safe$ = outer$.pipe(
  switchMap(() => inner$),
  takeUntil(destroy$)
);
~~~

**Làm hai test tách biệt:** mỗi test tạo một `outer$/inner$/destroy$` mới trong `TestScheduler.run` riêng; đừng subscribe cả `unsafe$` và `safe$` vào cùng nguồn rồi ghép SubscriptionLogs khiến việc chấm bài khó đọc.

Hãy xác định:

1. Notifier phát frame nào?
2. Với `unsafe$`, inner có phát y sau notifier không? Khi nào complete?
3. Với `safe$`, inner bị unsubscribe khi nào? Có nhận x và y không?
4. Vì sao test `status() === 'idle'` ở component sau destroy không thay thế test unsubscribe?
5. Nếu notifier **chỉ complete** mà không phát next, `takeUntil` có dừng upstream không?

### Ca E — mergeMap giới hạn concurrency=2

Dùng thêm một tình huống độc lập:

~~~typescript
const outer$ = cold('-a-b-c------|');
const inner$ = cold('-----x--|');
const result$ = outer$.pipe(
  mergeMap(() => inner$, 2)
);
~~~

Hãy tính:

1. A và B subscribe lúc nào?
2. C phát lúc nào nhưng phải **đợi** lúc nào mới subscribe?
3. Có bao nhiêu inner active trong khoảng từ frame 5 đến trước frame 9?
4. Output x xuất hiện ở những frame nào?
5. Outer complete frame nào? Result complete khi nào?
6. Nếu cần giới hạn 2 HTTP GET trên một feature, test này bảo vệ yêu cầu gì?
7. Tại sao test chỉ kiểm tra output không đủ để chứng minh concurrency limit?

### Ca F — Angular HTTP và lifecycle

Viết một test sử dụng `HttpTestingController` cho:

~~~typescript
queries$.pipe(
  switchMap((q) => http.get('/api/search', {
    params: { q },
  })),
  takeUntilDestroyed(destroyRef)
);
~~~

Kịch bản:

| Mốc thực thi trong test | Hành động |
|---|---|
| Bước 1 | Component khởi tạo và subscribe |
| Bước 2 | `queries$.next('A')` |
| Bước 3 | Lấy `TestRequest A` bằng `expectOne` |
| Bước 4 | `queries$.next('B')` |
| Bước 5 | Kiểm tra `A.cancelled` |
| Bước 6 | Lấy `TestRequest B`, chưa flush |
| Bước 7 | `fixture.destroy()` |
| Bước 8 | Kiểm tra `B.cancelled` |

**Câu hỏi:** ở bước 5 và 8, giá trị `cancelled` nào là đúng? Test ấy có chứng minh server chưa xử lý request A/B không? Cần test gì nếu chính sách sản phẩm yêu cầu không nhận dữ liệu user A sau logout rồi login B?

### Tiêu chí tự đánh giá

Một bài giải đạt khi **mỗi câu kết luận về subscription** đều có assertion trực tiếp trên `.subscriptions`, `TestRequest.cancelled` hoặc teardown log, ngoài assertion về emissions/UI. Chỉ viết `expectObservable` đúng chưa đủ nếu mục tiêu là vòng đời inner.

## 23. Đáp án tự đối chiếu cho các ca thực hành

Các đáp án giữ nguyên dữ kiện ở mục 22. Để tránh nhầm, **mỗi ca tự bắt đầu ở frame 0**; không lấy frame cuối Ca A làm thời điểm bắt đầu Ca B.

### Ca A — switchMap

~~~typescript
expectObservable(result$).toBe('---x----x---y---|');

expectSubscriptions(inner$.subscriptions).toBe([
  '-^----!',          // A: [1,6).
  '------^---------!', // B: [6,16).
]);
~~~

A subscribe @1, dự kiến x@3 và y@7, nhưng B phát ở @6 khiến A unsubscribe @6. B subscribe @6, phát x@8 và y@12, complete @16. Outer complete @13, flattened result complete @16. Nếu là `mergeMap`, A.y ở @7 có thể được nhận vì A không bị B hủy.

### Ca B — concatMap

~~~typescript
expectObservable(result$).toBe('---x----x--|');

expectSubscriptions(inner$.subscriptions).toBe([
  '-^----!',      // A: [1,6).
  '------^----!', // B: [6,11).
]);
~~~

B đến **frame 3** nhưng không subscribe ngay. Inner A complete frame 6; B bắt đầu frame 6, phát x frame 8, complete frame 11. Outer complete frame 8; result complete frame 11. Nếu A là inner vô hạn không complete, B bị giữ trong queue và không subscribe cho tới khi executor được giải phóng. Hàng đợi không thay backend CAS: tab khác vẫn có thể sửa entity.

### Ca C — exhaustMap

~~~typescript
expectObservable(result$).toBe('-----x-------x--|');

expectSubscriptions(inner$.subscriptions).toBe([
  '-^------!',         // A: [1,8).
  '---------^------!', // C: [9,16).
]);
~~~

A active từ frame 1 tới 8; B đến frame 4 và **không có subscription**; C đến frame 9 sau khi A complete, subscribe ngay, phát x@13, complete @16. Outer complete @14, result complete @16. Nếu B là command bắt buộc không được mất, chọn `exhaustMap` sẽ sai hợp đồng.

### Ca D — takeUntil trước/sau

Với `safe$`:

~~~typescript
expectObservable(safe$).toBe('---x-|');

expectSubscriptions(outer$.subscriptions).toBe('^----!');
expectSubscriptions(inner$.subscriptions).toBe('-^---!');
~~~

Chú ý theo dữ kiện Ca D: outer A @1, inner x @3, notifier next @5, vì vậy safe result complete @5. Emission marble `'---x-|'`: x ở frame 3, `|` ở frame 5. Inner `'-^---!'` subscribe @1 và unsubscribe @5.

Với `unsafe$` (tạo test riêng):

~~~typescript
expectObservable(unsafe$).toBe('---x----y---|');

expectSubscriptions(outer$.subscriptions).toBe('^----!');
expectSubscriptions(inner$.subscriptions).toBe(
  '-^----------!'
);
~~~

Inner của unsafe vẫn phát y@8 và complete @12 dù notifier đã next ở @5. Nếu notifier chỉ complete không next, `takeUntil` không ngắt nguồn. Component state reset không bảo đảm tài nguyên đã được dọn: phải kiểm tra subscription/teardown thật.

### Ca E — mergeMap concurrency=2

~~~typescript
expectObservable(result$).toBe('------x-x-----x--|');

expectSubscriptions(inner$.subscriptions).toBe([
  '-^-------!',         // A: [1,9).
  '---^-------!',       // B: [3,11).
  '---------^-------!', // C: [9,17).
]);
~~~

A bắt đầu frame 1, B bắt đầu frame 3. C **phát ở frame 5 nhưng đợi tới frame 9** vì lúc đó A complete và giải phóng một slot. A phát x@6, B x@8, C x@14. Outer complete frame 12; result đợi C complete frame 17. Trong khoảng từ frame 5 đến trước frame 9, A và B cùng active, có **2 inner** chứ không có 3. Test output không trực tiếp chứng minh C chưa subscribe trước frame 9; subscription marbles xác nhận điều đó.

### Ca F — Angular HTTP

- Bước 5: `A.cancelled === true` do `switchMap` unsubscribe A khi nhận query B.
- Bước 8: `B.cancelled === true` do `takeUntilDestroyed` unsubscribe result khi fixture bị hủy.
- Client cancellation không chứng minh backend chưa nhận hoặc chưa xử lý GET/POST.
- Với logout/login, cần thêm **reset cache/private state theo auth scope**, guard `userId/tenantId/sessionEpoch/requestId` trước khi commit và backend authorization từng request. Chỉ test `TestRequest.cancelled` không chứng minh không thể replay dữ liệu người dùng A sang B.

### Test ngắn kiểm chứng đáp án concurrency

~~~typescript
it('mergeMap(2) chỉ có hai inner active cùng lúc', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const outer$ = cold('-a-b-c------|');
    const inner$ = cold('-----x--|');

    const result$ = outer$.pipe(
      mergeMap(() => inner$, 2)
    );

    expectObservable(result$).toBe('------x-x-----x--|');

    expectSubscriptions(inner$.subscriptions).toBe([
      '-^-------!',
      '---^-------!',
      '---------^-------!',
    ]);
  });
});
~~~

Không cần chạy đồng hồ thật. Nếu thay `mergeMap(...,2)` bằng `mergeMap(...)` mặc định, C có thể subscribe ngay frame 5 và test subscription sẽ thất bại, dù một output assertion thô có thể vẫn không phát hiện sự khác biệt.

## 24. Lỗi thường gặp khi kiểm thử subscribe/unsubscribe của inner stream

| Hiện tượng | Nguyên nhân khả dĩ | Hướng kiểm tra và sửa |
|---|---|---|
| Output test PASS nhưng HTTP cũ vẫn chạy | Chỉ assert `expectObservable`, không assert inner subscription | Thêm `expectSubscriptions(inner.subscriptions)` hoặc `TestRequest.cancelled` |
| B được subscribe khi A còn đang chạy dù muốn tuần tự | Dùng `mergeMap`/`switchMap` thay vì `concatMap` | Test B subscription **sau** A complete |
| B không được subscribe dù outer đã phát | `concatMap` đang chờ inner vô hạn hoặc `exhaustMap` bỏ B | Kiểm tra inner completion và số subscription logs |
| `switchMap` dường như không hủy A | Inner A đã complete trước khi B đến | Dùng inner đủ dài để B phát giữa vòng đời A |
| Test fail lệch đúng một frame | Đếm ký tự marble/thời gian sai | Lập bảng frame; xem nhóm `(...)` và time progression |
| Source phát event trước subscribe nhưng vẫn mong nhận | Nhầm hot source với cold source | Phân biệt `hot`, `cold`, replay behavior |
| Assert subscription ngay trong callback run, mảng vẫn rỗng | `TestScheduler` chưa flush các scheduled actions | Assert qua `expectSubscriptions` hoặc kiểm tra log sau `run` |
| `takeUntil` đã dừng outer nhưng inner vẫn tiếp tục | Đặt notifier **trước** `switchMap` | Test lại với `takeUntil` sau flattening |
| Notifier complete nhưng stream không dừng | `takeUntil` cần notifier phát **next** | Test `next/complete` đúng thứ tự hoặc dùng `takeUntilDestroyed` |
| Outer complete nhưng result không complete | Active inner còn sống | Test inner completion; explicit cancel nếu owner destroy |
| `finalize` được gọi nên tưởng source complete | Finalize cũng chạy khi unsubscribe/error | Kiểm tra notification `|`/`#` và log teardown |
| Một outer emission tạo nhiều inner subscription | `retry/repeat` tái subscribe cold source | Test cả số attempts và policy retry |
| Hai component cùng nghe stream bị coi là leak | Mỗi component có instance/subscription hợp lệ | So active subscribers với số owners thực sự còn sống |
| Destroy component không cancel HTTP | Pipeline được sở hữu bởi root service hoặc `takeUntilDestroyed` sai scope/vị trí | Test `fixture.destroy()` + `cancelled`; kiểm tra DI |
| `shareReplay` giữ upstream dù component unsubscribe | Nguồn shared có `refCount:false` hoặc cache owner dài hạn | Test source upstream subscriptions, không chỉ inner consumer |
| Test ngẫu nhiên fail trên CI | Dựa vào `setTimeout`/đồng hồ thật | TestScheduler virtual time hoặc HttpTestingController |
| Promise callback chạy ngoài virtual scheduler | Native Promise không được virtualize như `cold/hot` | Dùng async/fakeAsync tương ứng hoặc inject Observable giả |
| HTTP B xuất hiện trước A flush | Projection không được serialize hoặc HTTP được gọi trước `concatMap` | Đảm bảo API được gọi ở inner subscription, test `expectNone(B)` |
| Test không thấy request B dù lẽ ra có | `debounceTime` chưa phát query B; fake timers chưa chạy | Tách test debounce và test HTTP layer, xác định clock |
| Test gọi `flush` một request đã canceled | Không còn subscriber quan sát response | Assert `cancelled`; chỉ flush requests còn active |
| Dùng `controller.verify()` fail do request cố ý canceled | Test có request canceled chưa xử lý theo mock | `verify({ignoreCancelled:true})` ở test cancellation có chủ đích |
| Dùng `ignoreCancelled:true` mọi nơi nên bỏ sót leak | Cho phép request canceled không được match | Dùng `verify()` strict ở tests không kỳ vọng cancellation |
| Test đếm số request mà bỏ qua version | HTTP được serialize nhưng dùng stale expectedVersion | Assert request body/version và backend conflict contract |
| Dữ liệu A vẫn xuất hiện sau đổi user dù HTTP canceled | Root cache/replay/Promise thuộc scope cũ | Guard tenant/session/request ID và invalidate cache |
| Thay `switchMap` bằng `concatMap` mà test chỉ so cuối cùng | Test không theo dõi thời điểm B start | So subscription marbles cho cả A, B |
| Dùng `Subject` và xem `.subscriptions` không tồn tại | `.subscriptions` là helper log của TestScheduler hot/cold test sources | Bọc Observable ghi log subscribe/teardown |
| Test thực thi hai lần subscribe vào cùng source | Vừa test result bằng subscribe thủ công, vừa `expectObservable` | Mỗi assertion nên dùng đúng subscription được thiết kế; test đa subscriber rõ ràng |
| Chọn inner thuộc nguồn shared và hiểu sai việc ngắt gateway | Consumer teardown không nhất thiết close nguồn singleton | Theo dõi service/gateway owner riêng |
| Comment nói B hủy A nhưng test không kiểm tra | Không có `expectSubscriptions` | Thêm assertions mà nếu bỏ cancellation thì phải FAIL |

### 24.1. Một bài test “xanh giả” điển hình

~~~typescript
it('CHƯA ĐỦ: chỉ nhìn kết quả của query mới', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const query$ = cold('-a----b----|');

    const output$ = query$.pipe(
      switchMap(() => cold('--x|'))
    );

    expectObservable(output$).toBe('---x----x--|');
  });
});
~~~

Test trên nhìn có vẻ kiểm tra `switchMap`, nhưng **inner A complete trước khi B tới**. Không có cancellation nào cần diễn ra. Kể cả đổi operator, một vài trường hợp vẫn cho output giống nhau.

Cách cải thiện:

1. Cho inner A tồn tại lâu hơn thời điểm outer B.
2. Lưu một `inner$ = cold('--x---y---|')` có `subscriptions`.
3. Assert A `!` đúng lúc B phát và trước khi y(A) phát.
4. Nếu mục tiêu là lifecycle Angular, thêm `fixture.destroy()` hoặc notifier có frame xác định.
5. Thử cố tình thay `switchMap` bằng `mergeMap`: test subscription **phải fail** nếu hợp đồng là latest-only.

### 24.2. Không phụ thuộc chỉ một test level

- **Marble/unit:** chứng minh semantics của higher-order operator trong virtual time.
- **HTTP integration:** chứng minh Angular unsubscribe request đang chờ.
- **Component/DI integration:** chứng minh owner destroy/route change dừng đúng pipeline.
- **State transition:** chứng minh stale callback không được commit vào SignalStore/NgRx state.
- **Backend integration:** với writes, chứng minh conflict/version/idempotency và authorization.

Các tầng này hỗ trợ nhau. Không cần mọi feature đều có đủ năm loại test; chọn theo rủi ro thực tế và hợp đồng cần bảo vệ.

## 25. Checklist trước khi bàn giao bài kiểm thử inner subscriptions

- [ ] Đã xác định rõ outer emission nào tạo inner nào và phạm vi owner của subscription?
- [ ] Inner là **cold**, **hot**, **replay** hay một shared stream có cache?
- [ ] Test đã dùng `TestScheduler.run` và ngôn ngữ marble có frame được tính rõ?
- [ ] `expectObservable(result$)` có kiểm tra đúng values, complete/error và thời điểm?
- [ ] `expectSubscriptions(inner$.subscriptions)` có kiểm tra đủ mọi lần subscribe?
- [ ] Có assert thời điểm `^` và `!` chính xác, không chỉ số lượng inner?
- [ ] Với `switchMap`, A còn active khi B đến và được hủy ngay lúc B?
- [ ] Với `concatMap`, B phát từ outer nhưng **chưa subscribe** trước A complete?
- [ ] Với `mergeMap`, có kiểm tra overlap hoặc concurrency limit theo yêu cầu?
- [ ] Với `exhaustMap`, có chứng minh B bị bỏ và không có inner subscription B?
- [ ] Test có phân biệt outer completion với explicit unsubscribe consumer?
- [ ] Nếu owner destroy, có assert cả outer và active inner bị dọn?
- [ ] `takeUntil`/`takeUntilDestroyed` được đặt sau higher-order operator nếu cần dọn toàn pipeline?
- [ ] Notifier có thực sự phát `next` hay chỉ complete?
- [ ] `finalize` có được hiểu là teardown, không phải bằng chứng complete duy nhất?
- [ ] Nếu có retry, test đã tính cả các subscriptions bổ sung của cùng một inner?
- [ ] Nếu có `shareReplay`, test đã kiểm tra upstream ownership/refCount policy?
- [ ] Các sự kiện cùng frame có cần log thứ tự callbacks ngoài subscription marbles không?
- [ ] Có tránh dùng `of` complete ngay khi cần chứng minh cancellation giữa chừng?
- [ ] Có tránh trộn native Promise/clock thật với virtual RxJS scheduler thiếu kiểm soát?
- [ ] Với debounce, có test thời điểm query **sau debounce** thay inner hiện tại?
- [ ] Test hiện rõ mỗi inner bắt đầu/complete/error ở frame nào trong comment/bảng?
- [ ] Nếu dùng Angular `HttpClient`, có test `HttpTestingController.expectOne/expectNone` đúng lúc?
- [ ] Request cũ bị unsubscribe có `TestRequest.cancelled===true` khi kỳ vọng?
- [ ] `controller.verify()`/`verify({ignoreCancelled:true})` dùng theo đúng tình huống?
- [ ] Test component có `fixture.destroy()` để kiểm chứng `DestroyRef` đúng scope?
- [ ] Có phân biệt root service lifetime và component lifetime?
- [ ] Có test route param đổi khi component vẫn sống, không chỉ test destroy?
- [ ] State/NgRx SignalStore có guard session/request identity để không nhận callback cũ?
- [ ] Không xem unsubscribe POST/PATCH là bằng chứng backend đã rollback?
- [ ] Test khi thay operator sai phải **thất bại**, không PASS nhờ output tình cờ giống?
- [ ] Các marble strings được đọc lại theo bảng frame, không cộng/trừ dấu `-` tùy tiện?
- [ ] Không chạy clock thật hoặc setTimeout trong virtual-time test khi không cần?
- [ ] Không tạo một global Subscription/Subject dùng chung gây state leak giữa test cases?

**Ghi nhớ:** Kiểm thử RxJS không dừng ở câu hỏi “Observable trả về đúng dữ liệu không?”. Với higher-order streams, cần thêm câu hỏi **“inner được subscribe khi nào, và ngừng nhận sự kiện/tài nguyên khi nào?”**. Một `switchMap` đúng phải hủy inner A khi B thay thế; một `concatMap` đúng phải đợi A hoàn tất trước khi subscribe B; `mergeMap` có thể cho nhiều inner cùng tồn tại; `exhaustMap` có thể không bao giờ subscribe B. `TestScheduler.run` và `expectSubscriptions` biến những quy tắc này thành kiểm thử có thời gian ảo, lặp lại được. Kết hợp với `HttpTestingController` và `fixture.destroy()` giúp xác nhận cancellation thực tế trong Angular, đồng thời giữ đúng ranh giới: **client unsubscribe không đồng nghĩa backend rollback**.

## 26. Tài liệu tham khảo

- [RxJS — Testing RxJS Code with Marble Diagrams](https://rxjs.dev/guide/testing/marble-testing)
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler)
- [RxJS — Subscription](https://rxjs.dev/guide/subscription)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap)
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap)
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil)
- [RxJS — finalize](https://rxjs.dev/api/operators/finalize)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [RxJS — retry](https://rxjs.dev/api/operators/retry)
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime)
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay)
- [RxJS — Observable](https://rxjs.dev/guide/observable)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [Angular — Component lifecycle](https://angular.dev/guide/components/lifecycle)
- [Angular — Signals and RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [NgRx — SignalStore RxJS integration](https://ngrx.io/guide/signals/rxjs-integration)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Store Testing](https://ngrx.io/guide/store/testing)













