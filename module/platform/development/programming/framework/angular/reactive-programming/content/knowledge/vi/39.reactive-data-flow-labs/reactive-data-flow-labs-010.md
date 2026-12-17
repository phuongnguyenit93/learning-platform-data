# Viết marble test xác nhận hủy subscription và thứ tự kết quả

Một màn hình Angular cho thuê thiết bị có ô tìm kiếm. Người dùng nhập `camera` rồi nhanh chóng đổi thành `lens`. Yêu cầu tìm `camera` mất nhiều thời gian, còn `lens` trả sớm. Nếu không hủy yêu cầu cũ hoặc không kiểm tra khóa truy vấn khi nhận kết quả, màn hình có thể hiển thị `camera` **sau** khi người dùng đã chọn `lens`. Một test chỉ khẳng định “cuối cùng có kết quả” không chứng minh hệ thống xử lý đúng thứ tự hoặc đã hủy subscription.

Bài thực hành này dùng **RxJS `TestScheduler.run`** và marble diagrams để biến thời gian, phát giá trị, lỗi và vòng đời subscription thành những dữ kiện kiểm thử có thể tái hiện. Bài thuộc chương **Thực hành tổng hợp** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Ví dụ được viết bằng TypeScript, Jasmine và RxJS; các mã thiết bị/workspace chỉ là dữ kiện giả định của bài lab.

## 1. Mục tiêu và điều kiện đạt

Sau bài này, bạn có thể:

1. Mô tả khác biệt giữa **thứ tự command**, **thứ tự response**, **thứ tự output** và **thứ tự unsubscribe**.
2. Đọc và viết marble syntax cho hot/cold Observable, thời gian, completion, error, simultaneous values và subscription logs.
3. Dùng `TestScheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => ...)` để kiểm thử thời gian ảo, không cần `setTimeout` thật.
4. Xác nhận `switchMap` thực sự **unsubscribe yêu cầu A** tại mốc B xuất hiện, không chỉ bỏ qua giá trị A trong UI.
5. Chứng minh kết quả muộn của A không ghi đè kết quả đúng của B.
6. Kiểm thử `catchError` nằm ở inner để lỗi của một GET không chấm dứt toàn bộ stream command.
7. Kiểm thử query rỗng, input trùng sau chuẩn hóa, yêu cầu hủy chủ động và việc unsubscribe consumer.
8. So sánh `switchMap`, `concatMap`, `mergeMap`, `exhaustMap` trên **cùng dữ liệu thời gian**.
9. Viết marble tests cho `debounceTime` và biết chính xác thời điểm một request **chưa** bị hủy.
10. Phân biệt một HTTP cold stream tự complete với stream hot sống lâu; chọn test phù hợp để kiểm tra teardown.
11. Kết hợp TestScheduler unit tests với TestBed/`HttpTestingController` và Signals/NgRx ở đúng tầng.
12. Diễn giải một test thất bại: sai giá trị, sai frame, sai thứ tự, hoặc sai subscription lifetime.
13. Thiết kế ma trận hồi quy cho hành vi “latest-only search” và một ví dụ thực hành có thể mở rộng.

**Điều kiện đạt cốt lõi:** với A bắt đầu trước B nhưng dự kiến trả **sau** B, stream kết quả chỉ chứa trạng thái loading của A, loading và thành công của B; subscription tới A dừng **ngay khi B được nhận**, không phải đợi A hoàn thành.

## 2. Ba trục thời gian cần quan sát cùng lúc

```mermaid
flowchart TD
  INPUT[Query commands: camera rồi lens] --> FLOW[Operator xử lý thứ tự]
  FLOW --> A[Cold GET A]
  FLOW --> B[Cold GET B]
  A --> OUT[Output về UI]
  B --> OUT
  FLOW --> LIFE[Subscription lifecycle logs]
  LIFE --> ASSERT[expectSubscriptions]
  OUT --> EXPECT[expectObservable]
```

| Trục | Câu hỏi | Assertion |
| --- | --- | --- |
| Input commands | A và B đến vào frame nào? | `hot('a---b...')` |
| Output values | Loading, ready, failure hoặc idle phát lúc nào và thứ tự ra sao? | `expectObservable(...).toBe(...)` |
| Subscription lifetime | A/B bắt đầu và bị hủy/tự complete frame nào? | `expectSubscriptions(cold$.subscriptions).toBe(...)` |

### 2.1. Vì sao test chỉ xem output có thể chưa đủ?

Một pipeline dùng `mergeMap` nhưng gắn `requestId` guard có thể bỏ qua response A lỗi thời nên output vẫn đúng. Tuy nhiên, GET A vẫn chạy, lãng phí network/tài nguyên. Nếu contract là **hủy GET cũ**, phải có test `expectSubscriptions` chứng minh A đã unsubscribe.

Ngược lại, một pipeline thực sự hủy A nhưng xử lý map của B sai vẫn tạo subscription logs đúng. Vì vậy **cả output lẫn subscriptions** là hai lớp bằng chứng độc lập.

### 2.2. Hủy client không hoàn tác server

`switchMap` unsubscribe một Observable HTTP cũ. Với Angular `HttpClient`, unsubscribe thường hủy kết nối/request phía client, nhưng server có thể đã xử lý. Với GET tìm kiếm, latest-only cancellation thường phù hợp. Với POST tạo hợp đồng, phải xem xét idempotency, giao dịch và reconciliation; không dùng marble cancellation như bằng chứng backend rollback.

## 3. Hiểu marble notation trong `TestScheduler.run`

Trong `run` mode của RxJS TestScheduler, một ký tự frame thông thường tương ứng **1 ms thời gian ảo**. Các trường hợp dưới đây dùng khoảng cách ngắn để tự tính tay.

| Ký hiệu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `-` | Trôi qua một frame không phát giá trị | `--a`: a ở frame 2 |
| `a`, `b`, `r` | Notification `next`, ánh xạ tới value qua object | `a-b|` |
| `|` | Observable `complete` ở frame hiện tại | `--a|`: a frame 2, complete frame 3 |
| `#` | Observable `error` ở frame hiện tại | `--#`: error frame 2 |
| `(ab)` | Hai notifications đồng frame | `--(ab)`; cú pháp nhóm cũng tiêu thụ vị trí khi viết marbles |
| `^` | Bắt đầu subscription trong **subscription diagram** | `--^---!` |
| `!` | Unsubscribe trong subscription diagram hoặc kết thúc kỳ vọng với explicit unsubscription | `^----!` |
| `2ms`, `10ms` | Time progression syntax trong `run` mode, có quy tắc khoảng trắng | `a 3ms b` |
| Ký tự chữ bất kỳ | Alias của dữ liệu, không phải dữ liệu thật | `{a:'camera'}` |

Ví dụ:

```text
frame:      0 1 2 3 4 5 6 7
source:     a - - - b - - |
request A:  ^ - - - !        (bắt đầu 0, hủy 4)
request B:          ^ - - !  (bắt đầu 4, complete 7)
```

Trong mọi test của bài, **giá trị** được truyền rõ qua map `{a:'camera',b:'lens'}` và `{r:['LENS-B']}`. Một chữ `a` trong chuỗi marble không có nghĩa “camera” nếu thiếu mapping hoặc không nhất quán với test.

### 3.1. Cold Observable

`cold('---r|')` bắt đầu tính thời gian **khi có subscription**. Nếu subscribe frame 4, `r` ở frame 7 và completion ở frame 8.

Ví dụ một HTTP giả là cold; subscribe mới có một request execution mới. `cold` phù hợp để biểu diễn GET với latency được kiểm soát.

### 3.2. Hot Observable

`hot('a---b------|')` có lịch phát riêng, không đợi consumer subscribe mới bắt đầu. Trong lab, nó mô phỏng dòng command từ user hoặc event bus. Những events xảy ra trước khi một subscriber bắt đầu nghe có thể bị bỏ lỡ, trừ khi source có replay/buffering policy riêng.

### 3.3. Subscription logs có đơn vị frame rõ ràng

`expectSubscriptions(requestA$.subscriptions).toBe('^---!')` có nghĩa A subscribe frame 0, unsubscribe frame 4. Ký hiệu `!` là **mốc đóng**, không có nghĩa `error`. Nếu A cold đã complete tự nhiên ở frame 7, log tương ứng có thể là `'^------!'`.

**Lưu ý:** subscription marble không dùng ký hiệu `|` để biểu diễn complete; ngay cả khi source complete tự nhiên, log cũng ghi mốc kết thúc bằng `!`.

### 3.4. Dùng nhóm đồng thời và time progression một cách thận trọng

`(ab)` diễn tả a và b cùng frame; chuỗi ký tự để viết nhóm vẫn ảnh hưởng vị trí frame tiếp theo trong nhiều tình huống. Trong bài này, các ca chính chủ động chọn khoảng thời gian đủ xa để không cần nhóm. Với `'a 3ms b'`, lưu ý khoảng trắng ở time progression syntax cũng là một phần quy tắc parser; kiểm tra đúng tính toán của `TestScheduler.run` thay vì tự thêm khoảng trắng ngẫu nhiên.

## 4. Khung TestScheduler cho Jasmine

### 4.1. Tạo scheduler trong từng `it`

```ts
import { TestScheduler } from 'rxjs/testing';

function makeScheduler(): TestScheduler {
  return new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
}
```

Callback nhận hai mảng notification/subscription records mà TestScheduler dựng từ actual và expected. Dùng deep equality của Jasmine để nhận thông tin sai frame, sai next/complete/error hoặc sai payload. Không dùng `JSON.stringify` để so sánh những Error instances mà test runner có thể biểu diễn khác.

### 4.2. Một test nhỏ xác nhận quy ước frame

```ts
it('cold bắt đầu ở frame subscribe', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const response$ = cold('--r|', {
      r: ['CAM-A'],
    });

    expectObservable(response$).toBe('--r|', {
      r: ['CAM-A'],
    });

    expectSubscriptions(response$.subscriptions)
      .toBe('^--!');
  });
});
```

Ở đây subscribe ở frame 0, `r` ở frame 2, complete ở frame 3. `expectSubscriptions(...).toBe('^--!')` khớp 0→3.

### 4.3. Khi nào assertions thực sự chạy?

Bên trong callback `scheduler.run`, bạn khai báo sources và expectations; scheduler sau đó **flush** lịch ảo và đối chiếu. Không gọi real `setTimeout` và không dùng `await fixture.whenStable()` trong một unit test thuần chỉ có marbles. Nếu một stream dùng scheduler bên ngoài TestScheduler (native Promise, một SDK không tích hợp RxJS scheduler), marble test đơn thuần không kiểm soát được toàn bộ bất đồng bộ ấy.

### 4.4. Cấu trúc `it` độc lập

Mỗi `it` tạo scheduler mới, hot/cold sources mới và mappings mới. Không chia sẻ một TestScheduler đã flush hoặc subscriptions log của test trước. Với source bên ngoài Angular injection context, giữ bài test RxJS thuần; kiểm thử tích hợp TestBed ở tầng riêng.

## 5. Dữ liệu thực hành và hợp đồng tìm kiếm

### 5.1. Danh mục giả định

| Truy vấn | Kết quả minh họa | Lưu ý |
| --- | --- | --- |
| `camera` | `['CAM-A']` | Request A được cố ý làm chậm |
| `lens` | `['LENS-B']` | Request B trả sớm hơn A |
| `light` | `['LIGHT-C']` | Dùng cho bài tập mở rộng |
| Chuỗi rỗng | `idle` | Không mở HTTP |
| Query sai | `failure` | Không làm command stream chết |

Các chuỗi chỉ là IDs sản phẩm giả định; không có API thật. Các tests là những **kịch bản độc lập**: không cộng số requests của test 7 với test 11.

### 5.2. Discriminated union giữ contract UI rõ ràng

```ts
export type SearchState =
  | Readonly<{ tag: 'idle' }>
  | Readonly<{ tag: 'loading'; query: string }>
  | Readonly<{
      tag: 'ready';
      query: string;
      ids: readonly string[];
    }>
  | Readonly<{
      tag: 'failure';
      query: string;
      message: 'LOAD_FAILED';
    }>;

export type SearchGateway = (
  query: string,
) => Observable<readonly string[]>;
```

`loading` phát ngay khi một query hợp lệ được xử lý; `ready` chỉ phát khi request của query đó thành công; `failure` đại diện lỗi được chuyển thành state. `idle` phát khi input sau chuẩn hóa rỗng.

### 5.3. State là output; mỗi search command là input

Trong bản lab, cùng query sau chuẩn hóa liên tiếp bị `distinctUntilChanged` bỏ qua để hạn chế GET trùng. Nếu tính năng có nút “Thử lại/Tải lại”, việc nhấn hai lần giống nhau có thể là **hai commands có ý nghĩa**; hãy dùng event channel riêng hoặc thêm refresh generation, không vô tình để `distinctUntilChanged` xóa mất lệnh.

## 6. Pipeline chính: `switchMap` và lỗi ở inner

### 6.1. Implementation có thể đưa vào project

```ts
import {
  Observable,
  catchError,
  concat,
  defer,
  distinctUntilChanged,
  map,
  of,
  switchMap,
} from 'rxjs';

export type SearchState =
  | Readonly<{ tag: 'idle' }>
  | Readonly<{ tag: 'loading'; query: string }>
  | Readonly<{
      tag: 'ready';
      query: string;
      ids: readonly string[];
    }>
  | Readonly<{
      tag: 'failure';
      query: string;
      message: 'LOAD_FAILED';
    }>;

export type SearchGateway =
  (query: string) => Observable<readonly string[]>;

export function latestSearch(
  query$: Observable<string>,
  search: SearchGateway,
): Observable<SearchState> {
  return query$.pipe(
    map(value => value.trim().toLowerCase()),
    distinctUntilChanged(),

    switchMap(query => {
      if (!query) {
        // ĐI QUA switchMap để hủy GET trước.
        return of({
          tag: 'idle',
        } as SearchState);
      }

      return concat(
        of({
          tag: 'loading',
          query,
        } as SearchState),

        defer(() => search(query)).pipe(
          map(ids => ({
            tag: 'ready',
            query,
            ids: [...ids],
          } as SearchState)),

          // Catch ở INNER; sau một lỗi vẫn nghe query mới.
          catchError(() => of({
            tag: 'failure',
            query,
            message: 'LOAD_FAILED',
          } as SearchState)),
        ),
      );
    }),
  );
}
```

### 6.2. Bốn quyết định quan trọng

1. `map(trim/toLowerCase)` tạo **normalized query** trước so sánh và gọi API.
2. `distinctUntilChanged` loại bỏ hai *normalized queries liên tiếp* giống nhau; không phải cơ chế cancel.
3. `switchMap` unsubscribe inner của query trước khi query mới đến, kể cả query mới là chuỗi rỗng.
4. `catchError` **bên trong** request Observable để lỗi A không complete cả stream nhận commands.

`concat(of(loading), defer(...))` phát loading trong cùng frame mà query được xử lý. Cold GET chỉ được subscribe sau đó và phát ready/failure theo lịch riêng của request.

### 6.3. Vì sao không viết `filter(Boolean)` trước `switchMap`?

```ts
// Anti-pattern nếu blank query phải hủy GET trước:
query$.pipe(
  map(q => q.trim()),
  filter(Boolean),
  switchMap(q => search(q)),
);
```

Nếu user xóa query trong lúc A còn pending, giá trị rỗng bị filter trước `switchMap`; A **không bị hủy** và có thể trả sau khi ô tìm kiếm đã trống. Pipeline chính để blank đi vào `switchMap`, khiến inner trước bị unsubscribe và output thành `idle`.

### 6.4. Loading không được nhầm với response thành công

`concat` phát loading tại command time, không đợi HTTP response. Một request hoàn tất rỗng vẫn tạo `ready(ids:[])`; request lỗi tạo `failure`. Test sẽ kiểm tra cả trạng thái trung gian và thứ tự.

## 7. Marble test chính: B đến và hủy A đang chờ

### 7.1. Dữ liệu thời gian cố định

Dòng query:

```text
frame:          0 1 2 3 4 5 6 7 8 9 10 11
query$:         a - - - b - - - - -  -  |
a = camera     ^
b = lens               ^
GET A:         ^ - - - !           (nếu không hủy, A phát ở frame 8)
GET B:                 ^ - y |     (B phát ở frame 6)
output:        l - - - m - r - - -  -  |
```

- Query A được nhận ở frame **0**, tạo loading A và subscribe GET A.
- Query B đến frame **4**, khiến `switchMap` hủy GET A đúng frame **4**, rồi mở GET B.
- GET B phát `['LENS-B']` ở frame **6**; nó complete frame **7**.
- Nếu không bị hủy, GET A mới phát ở frame **8**.
- Dòng query hoàn tất ở frame **11**, sau khi B đã complete, nên output complete ở frame **11**.

### 7.2. Test vừa kiểm tra output vừa kiểm tra subscriptions

```ts
import { TestScheduler } from 'rxjs/testing';

it('switchMap hủy A khi B đến và chỉ nhận kết quả B', () => {
  const scheduler = makeScheduler();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const query$ = hot('a---b------|', {
      a: 'camera',
      b: 'lens',
    });

    const getA$ = cold('--------x|', {
      x: ['CAM-A'],
    });

    const getB$ = cold('--y|', {
      y: ['LENS-B'],
    });

    const search: SearchGateway = query =>
      query === 'camera' ? getA$ : getB$;

    const result$ = latestSearch(query$, search);

    expectObservable(result$).toBe('l---m-r----|', {
      l: { tag: 'loading', query: 'camera' },
      m: { tag: 'loading', query: 'lens' },
      r: {
        tag: 'ready',
        query: 'lens',
        ids: ['LENS-B'],
      },
    });

    // A: subscribe frame 0, unsubscribe frame 4.
    expectSubscriptions(getA$.subscriptions)
      .toBe('^---!');

    // B: subscribe frame 4, complete frame 7.
    expectSubscriptions(getB$.subscriptions)
      .toBe('----^--!');
  });
});
```

Đây là **hai khẳng định khác nhau**. Nếu chỉ có `expectObservable`, một giải pháp “không hủy A nhưng tự bỏ kết quả cũ” có thể vẫn pass. Nếu chỉ có `expectSubscriptions`, implementation có thể hủy đúng nhưng map sai query hoặc payload.

### 7.3. Tại sao không xuất hiện `ready(camera)`?

GET A được lập lịch phát ở frame 8 tính từ subscription, nhưng `switchMap` đã unsubscribe ở frame 4. Notification của cold Observable sẽ không đến consumer đã bị hủy. Bởi vậy output **không có** trạng thái `ready(query:'camera')`, ngay cả khi latency của A dài hơn B.

### 7.4. Vì sao complete ở frame 11 chứ không phải frame 7?

GET B complete ở frame 7, nhưng dòng `query$` vẫn tồn tại đến frame 11. `switchMap` không làm outer complete chỉ vì một inner GET complete. Khi outer complete ở frame 11 và không còn inner active, output mới complete.

**Bài tự kiểm:** nếu đổi `getB$` thành `cold('-----y|')`, B sẽ phát ở frame 9, complete frame 10; output ready B chuyển từ frame 6 sang frame 9, còn A vẫn bị hủy ở frame 4.

## 8. Test subscription log: đo cleanup, không suy từ giá trị cuối

### 8.1. Các mốc cần khóa trong test

| GET | Subscribe | Unsubscribe | Nếu không hủy sẽ phát | Thực tế |
| --- | --- | --- | --- | --- |
| A `camera` | 0 | **4** | 8 | Không phát |
| B `lens` | 4 | 7 do complete | 6 | Phát ready B |

Hai subscription strings đã chỉ rõ hợp đồng:

```ts
expectSubscriptions(getA$.subscriptions).toBe('^---!');
expectSubscriptions(getB$.subscriptions).toBe('----^--!');
```

Nếu code refactor thay `switchMap` bằng `mergeMap` nhưng thêm một guard bỏ giá trị A lỗi thời, kỳ vọng output có thể vẫn đúng, nhưng `getA$.subscriptions` sẽ kết thúc tự nhiên ở frame 9 thay vì frame 4. Test teardown lập tức phát hiện chính sách hủy bị thay đổi.

### 8.2. `!` không phải lúc phát giá trị

Trong `'----^--!'`, subscription B bắt đầu ở frame 4, giá trị ready xuất hiện ở frame 6, subscription kết thúc ở frame 7. Chuỗi `expectSubscriptions` chỉ ghi **hai mốc** bắt đầu và kết thúc; để biết value phát frame nào, phải xem cold/source diagram hoặc `expectObservable`.

### 8.3. Không nhìn `subscription.closed` ngay trong callback xây test

`scheduler.run` khai báo expectations rồi tự flush lịch. Khi đang khai báo `getA$` hoặc `result$`, cold Observable chưa chắc đã được subscribe. Đừng đọc `subscriptions.length` trước scheduler flush rồi kết luận “không có request”. Dùng `expectSubscriptions` là cách khớp với lịch TestScheduler.

### 8.4. Đếm request bằng cold subscription log

Một `cold` được subscribe hai lần có hai subscription records. Nếu policy là một GET cho mỗi normalized command, test có thể assert mảng nhiều subscription diagrams, chẳng hạn:

```ts
expectSubscriptions(getA$.subscriptions).toBe([
  '^--!',
  '----^--!',
]);
```

Đây là **ví dụ minh họa cú pháp** cho hai subscriptions khác nhau tới cùng một cold source, không phải expected log của test `switchMap` mục 7. Khi dùng source factory tạo một cold observable **mới** mỗi lần, bạn cần giữ từng cold instance riêng để kiểm tra logs, hoặc đo qua fake adapter ở tầng integration.

## 9. Counterexample: `mergeMap` để A cũ ghi đè B

### 9.1. B trả sớm, A trả muộn

Với cùng `query$='a---b------|'`, `mergeMap` giữ A và B song song. B trả frame 6, A trả frame 8. Output sắp xếp theo thời điểm **response**, không theo ý định query mới nhất.

```text
query$:      a---b------|
GET A:       ^--------!   response A @ 8
GET B:           ^--!     response B @ 6
output:      l---m-u-v--|
                   ^ ^     
                   B A     (kết quả A lỗi thời đến cuối)
```

### 9.2. Test chứng minh hành vi của `mergeMap`

```ts
import {
  concat,
  map,
  mergeMap,
  of,
} from 'rxjs';

it('mergeMap giữ A và B; A muộn xuất hiện sau B', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const query$ = hot('a---b------|', {
      a: 'camera',
      b: 'lens',
    });

    const a$ = cold('--------x|', {
      x: ['CAM-A'],
    });
    const b$ = cold('--y|', {
      y: ['LENS-B'],
    });

    const result$ = query$.pipe(
      mergeMap(query =>
        concat(
          of({ tag: 'loading', query } as SearchState),
          (query === 'camera' ? a$ : b$).pipe(
            map(ids => ({
              tag: 'ready',
              query,
              ids,
            } as SearchState)),
          ),
        ),
      ),
    );

    expectObservable(result$).toBe('l---m-u-v--|', {
      l: { tag: 'loading', query: 'camera' },
      m: { tag: 'loading', query: 'lens' },
      u: {
        tag: 'ready',
        query: 'lens',
        ids: ['LENS-B'],
      },
      v: {
        tag: 'ready',
        query: 'camera',
        ids: ['CAM-A'],
      },
    });

    // Không hủy A tại frame 4.
    expectSubscriptions(a$.subscriptions)
      .toBe('^--------!');
    expectSubscriptions(b$.subscriptions)
      .toBe('----^--!');
  });
});
```

**Nhận định:** `mergeMap` không “sai” nói chung; nó phù hợp khi hai requests độc lập cần cùng hoàn tất. Nó **không phù hợp cho latest-only search** nếu không có chính sách correlation/guard và chấp nhận tài nguyên song song. Nếu bạn dùng guard chặn state của A, vẫn nên kiểm tra network resource policy riêng.

## 10. `concatMap`: giữ thứ tự command, không phải latest-only

### 10.1. Timeline phải được hiểu đúng

Dòng query A ở frame 0, B ở frame 4. GET A hoàn tất frame 7; do `concatMap` chỉ xử lý một inner tại một thời điểm, B **đợi** đến frame 7 mới được subscribe.

```text
query$:       a---b--------|
GET A:        ^------!        A ready @6; complete @7
GET B:               ^--!     subscribe @7; B ready @9
output:       l-----rm-s---|
                      ^ ^
                      6 7  (ready A rồi loading B)
```

### 10.2. Marble test cho queue semantics

```ts
import {
  concat,
  concatMap,
  map,
  of,
} from 'rxjs';

it('concatMap xếp B đợi A complete', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const query$ = hot('a---b--------|', {
      a: 'camera',
      b: 'lens',
    });

    const a$ = cold('------x|', {
      x: ['CAM-A'],
    });
    const b$ = cold('--y|', {
      y: ['LENS-B'],
    });

    const result$ = query$.pipe(
      concatMap(query =>
        concat(
          of({ tag: 'loading', query } as SearchState),
          (query === 'camera' ? a$ : b$).pipe(
            map(ids => ({
              tag: 'ready',
              query,
              ids,
            } as SearchState)),
          ),
        ),
      ),
    );

    expectObservable(result$).toBe('l-----rm-s---|', {
      l: { tag: 'loading', query: 'camera' },
      r: {
        tag: 'ready',
        query: 'camera',
        ids: ['CAM-A'],
      },
      m: { tag: 'loading', query: 'lens' },
      s: {
        tag: 'ready',
        query: 'lens',
        ids: ['LENS-B'],
      },
    });

    expectSubscriptions(a$.subscriptions)
      .toBe('^------!');
    expectSubscriptions(b$.subscriptions)
      .toBe('-------^--!');
  });
});
```

`concatMap` có thể là lựa chọn đúng cho **queue lưu thao tác** nơi mọi command cần được xử lý theo thứ tự. Nhưng nếu user đang tìm kiếm mới nhất, chờ A xong mới mở B tạo UX chậm và có thể hiển thị A cũ trong khoảng chờ B.

## 11. `exhaustMap`: bỏ B khi A còn active

### 11.1. Timeline

Khi A chưa complete ở frame 4, `exhaustMap` bỏ command B. A trả ở frame 6, hoàn tất frame 7; source query hoàn tất frame 11.

```ts
import {
  concat,
  exhaustMap,
  map,
  of,
} from 'rxjs';

it('exhaustMap bỏ query B lúc A còn pending', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const query$ = hot('a---b------|', {
      a: 'camera',
      b: 'lens',
    });

    const a$ = cold('------x|', {
      x: ['CAM-A'],
    });
    const b$ = cold('--y|', {
      y: ['LENS-B'],
    });

    const result$ = query$.pipe(
      exhaustMap(query =>
        concat(
          of({ tag: 'loading', query } as SearchState),
          (query === 'camera' ? a$ : b$).pipe(
            map(ids => ({
              tag: 'ready',
              query,
              ids,
            } as SearchState)),
          ),
        ),
      ),
    );

    expectObservable(result$).toBe('l-----r----|', {
      l: { tag: 'loading', query: 'camera' },
      r: {
        tag: 'ready',
        query: 'camera',
        ids: ['CAM-A'],
      },
    });

    expectSubscriptions(a$.subscriptions)
      .toBe('^------!');
    expectSubscriptions(b$.subscriptions)
      .toBe([]);
  });
});
```

`exhaustMap` thích hợp khi muốn **bỏ double-submit** trong lúc một tác vụ đang chạy. Không dùng nó cho search latest-only nếu yêu cầu mới B phải thay A. B không bị hoãn để xử lý sau; nó **bị bỏ**, khác `concatMap`.

### 11.2. Bốn operators, một bảng so sánh

| Operator | Khi B đến lúc A pending | Thứ tự kết quả có thể thấy | Phù hợp với |
| --- | --- | --- | --- |
| `switchMap` | Unsubscribe A, mở B | Chỉ B (A cũ không phát) | Search latest-only |
| `mergeMap` | Giữ A, mở B song song | B rồi A nếu A muộn | Requests độc lập |
| `concatMap` | Queue B đợi A | A rồi B | Bảo toàn thứ tự commands |
| `exhaustMap` | B bị bỏ | Chỉ A | Chống bấm lặp trong lúc pending |

Khi test operator, phải viết **đúng chính sách nghiệp vụ**, không chỉ chọn operator có số request ít nhất.

## 12. Lỗi HTTP A không làm dòng command chết

### 12.1. Timeline lỗi và hồi phục

- A `camera` đến frame 0: loading A.
- GET A `cold('--#')` error ở frame 2; inner `catchError` phát failure A ở frame 2.
- B `lens` đến frame 5: loading B.
- GET B `cold('--y|')` trả thành công frame 7 và complete frame 8.
- Dòng query complete frame 13; output complete frame 13.

### 12.2. Test lỗi A rồi B thành công trên cùng pipeline

```ts
it('inner catchError giữ stream sống cho query B', () => {
  const scheduler = makeScheduler();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const query$ = hot('a----b-------|', {
      a: 'camera',
      b: 'lens',
    });

    const getA$ = cold<readonly string[]>(
      '--#',
      undefined,
      new Error('503'),
    );

    const getB$ = cold('--y|', {
      y: ['LENS-B'],
    });

    const result$ = latestSearch(
      query$,
      query => query === 'camera' ? getA$ : getB$,
    );

    expectObservable(result$).toBe('l-e--m-s-----|', {
      l: { tag: 'loading', query: 'camera' },
      e: {
        tag: 'failure',
        query: 'camera',
        message: 'LOAD_FAILED',
      },
      m: { tag: 'loading', query: 'lens' },
      s: {
        tag: 'ready',
        query: 'lens',
        ids: ['LENS-B'],
      },
    });

    expectSubscriptions(getA$.subscriptions)
      .toBe('^-!');
    expectSubscriptions(getB$.subscriptions)
      .toBe('-----^--!');
  });
});
```

### 12.3. Vì sao `catchError` phải ở inner?

Nếu đặt `catchError` sau `switchMap` trên **toàn bộ** output stream và handler trả `of(failure)` hoặc `EMPTY` rồi complete, subscription nghe query mới có thể kết thúc ngay ở frame 2. Query B ở frame 5 sẽ không còn được nhận. Regression test phải gồm **một lỗi và một lần tìm mới trên cùng instance**, không dựng pipeline mới sau lỗi A.

### 12.4. Success rỗng khác với error

Nếu GET B phát `[]` rồi complete bình thường, output phải là `{tag:'ready', query:'lens', ids:[]}`. Không dùng `catchError(()=>of([]))` để chuyển network error thành danh sách rỗng thành công; như vậy UI không thể phân biệt “không tìm thấy” với “không tải được”.

## 13. Query rỗng phải hủy GET đang pending

### 13.1. Timeline

```text
query$:       a---e----|
a = camera   ^
e = ""
GET A:       ^---!        (đáng lẽ phát muộn ở frame 8)
output:      l---i----|   (loading frame 0, idle frame 4)
```

### 13.2. Test hủy khi user xóa từ khóa

```ts
it('query rỗng cancel A và phát idle', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const query$ = hot('a---e----|', {
      a: 'camera',
      e: '   ',
    });

    const getA$ = cold('--------x|', {
      x: ['CAM-A'],
    });

    const result$ = latestSearch(query$, query => {
      if (query !== 'camera') {
        throw new Error('Không được gọi API với query rỗng');
      }
      return getA$;
    });

    expectObservable(result$).toBe('l---i----|', {
      l: { tag: 'loading', query: 'camera' },
      i: { tag: 'idle' },
    });

    expectSubscriptions(getA$.subscriptions)
      .toBe('^---!');
  });
});
```

Nếu bạn di chuyển `filter(q=>q.length>0)` lên **trước `switchMap`**, test này có thể fail: A vẫn active đến khi hoàn tất. Đó là một lỗi logic mà test chỉ kiểm tra “không gọi API với query rỗng” sẽ bỏ sót.

## 14. `distinctUntilChanged`: input trùng không mở GET mới

Trong lab, hai queries liên tiếp giống nhau **sau chuẩn hóa** không tạo thêm request. Đây là chính sách tiết kiệm GET cho một ô tìm kiếm tự động; nó không phải mặc định đúng cho nút refresh.

### 14.1. Timeline ba input nhưng hai subscriptions

```text
query$:      a--a--b------|
frame:       0  3  6        13
a lần 1:    " camera "
a lần 2:    "CAMERA"   -> normalize thành "camera", bỏ qua
b:          "lens"     -> hủy A ở frame 6, mở B
GET A:      ^-----!
GET B:            ^--!
output:     l-----m-r----|
```

A đáng lẽ phát ở frame 8, nhưng bị B hủy ở frame 6. B phát ở frame 8.

### 14.2. Test normalization, dedupe và cancellation

```ts
it('query trùng sau trim/lowercase không tạo request mới',
  () => {
    const scheduler = makeScheduler();

    scheduler.run(({
      hot,
      cold,
      expectObservable,
      expectSubscriptions,
    }) => {
      const query$ = hot('a--a--b------|', {
        a: '  CAMERA  ',
        b: 'lens',
      });

      const a$ = cold('--------x|', {
        x: ['CAM-A'],
      });
      const b$ = cold('--y|', {
        y: ['LENS-B'],
      });

      const result$ = latestSearch(
        query$,
        query => query === 'camera' ? a$ : b$,
      );

      expectObservable(result$).toBe('l-----m-r----|', {
        l: { tag: 'loading', query: 'camera' },
        m: { tag: 'loading', query: 'lens' },
        r: {
          tag: 'ready',
          query: 'lens',
          ids: ['LENS-B'],
        },
      });

      // A chỉ có một subscription dù "a" phát hai lần.
      expectSubscriptions(a$.subscriptions)
        .toBe('^-----!');
      expectSubscriptions(b$.subscriptions)
        .toBe('------^--!');
    });
  },
);
```

Nếu bỏ `distinctUntilChanged`, `getA$` có thể có **hai** subscriptions do query trùng frame 3, và cancellation/timing của A thay đổi. Test sẽ thất bại ở subscription log.

### 14.3. Dedupe khác với bỏ tất cả lần nhấn nút trùng

Nếu user bấm “Tìm lại” cùng `camera` hai lần, có thể đó là một refresh command cần mở request mới. Khi ấy input stream nên chứa `{query,refreshId}` hoặc tách `searchClicked$` khỏi stream text; `distinctUntilChanged` chỉ dùng cho các state values thực sự được phép coi là trùng.

### 14.4. Query rỗng liên tiếp

Sau một lần query rỗng, các lần rỗng tiếp theo bị distinct bỏ, nhưng request đã được hủy **ngay ở lần blank đầu tiên** do `switchMap` nhận giá trị rỗng. Không đặt filter bỏ query rỗng trước `switchMap`.

## 15. Hủy subscription do chính consumer rời màn hình

`switchMap` hủy request A khi query B đến. Nhưng nếu người dùng **rời route** mà không có query B, một lifetime operator như `takeUntilDestroyed`/`AsyncPipe` vẫn phải hủy consumer pipeline. TestScheduler có thể kiểm tra điều đó bằng tham số **explicit unsubscription marble**.

### 15.1. Test unsub ở frame 5, trước HTTP response

```ts
it('consumer unsubscribe frame 5 thì GET pending bị hủy', () => {
  const scheduler = makeScheduler();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const query$ = hot('a----------|', {
      a: 'camera',
    });

    const getA$ = cold('---------x|', {
      x: ['CAM-A'],
    });

    const result$ = latestSearch(
      query$,
      () => getA$,
    );

    // Tham số thứ 2 của expectObservable:
    // ngắt subscription tại frame 5.
    expectObservable(result$, '-----!').toBe('l----', {
      l: { tag: 'loading', query: 'camera' },
    });

    // Cold GET A cũng phải unsubscribe frame 5.
    expectSubscriptions(getA$.subscriptions)
      .toBe('^----!');

    // Cả consumer của query$ cũng ngừng nghe.
    expectSubscriptions(query$.subscriptions)
      .toBe('^----!');
  });
});
```

**Phân biệt hai dạng expected:** `'l----'` **không** có `|` vì consumer bị unsubscribe trước khi source complete. Nếu expected viết `'l----|'`, đó là assertion source đã **complete** ở frame 5, không phải unsubscribe im lặng.

### 15.2. Kết nối với Angular destroy

Trong component Angular:

```ts
query$.pipe(
  switchMap(query => search(query)),
  takeUntilDestroyed(destroyRef),
).subscribe(updateState);
```

`takeUntilDestroyed` làm consumer unsubscribe khi component owner destroy. Marble `'-----!'` mô phỏng **kết quả unsub của consumer** mà không cần TestBed. Phần tích hợp Angular phải test riêng `fixture.destroy()` để chứng minh `DestroyRef` thực sự kết thúc pipeline.

### 15.3. Đặt operator hủy sau higher-order operator

```ts
// Dễ sai với một inner hot không complete:
query$.pipe(
  takeUntilDestroyed(destroyRef),
  switchMap(query => sourceFor(query)),
).subscribe(updateState);

// Đúng với cleanup cả inner:
query$.pipe(
  switchMap(query => sourceFor(query)),
  takeUntilDestroyed(destroyRef),
).subscribe(updateState);
```

Trong phiên bản sai, owner destroy có thể chỉ complete outer; `switchMap` vẫn chờ inner đang active hoàn tất. Đó là nguyên nhân test cần quan sát inner subscriptions sau destroy, không chỉ outer đã dừng.

## 16. Outer complete khác consumer unsubscribe

Một nguồn command hoàn tất khi form hoặc route đóng **không mặc nhiên hủy inner** đang thực hiện: `switchMap` có thể chờ inner complete rồi mới complete output. Ngược lại, unsubscribe ở đầu ra cắt cả inner.

### 16.1. Test outer complete trước GET A

```ts
it('outer complete vẫn chờ inner GET A hoàn tất', () => {
  const scheduler = makeScheduler();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const query$ = hot('a--|', {
      a: 'camera',
    });

    const getA$ = cold('------r|', {
      r: ['CAM-A'],
    });

    const result$ = latestSearch(query$, () => getA$);

    // Query$ complete frame 3, nhưng A ready frame 6
    // và output complete frame 7.
    expectObservable(result$).toBe('l-----r|', {
      l: { tag: 'loading', query: 'camera' },
      r: {
        tag: 'ready',
        query: 'camera',
        ids: ['CAM-A'],
      },
    });

    expectSubscriptions(getA$.subscriptions)
      .toBe('^------!');
  });
});
```

### 16.2. Bảng phân biệt bốn nguyên nhân kết thúc

| Sự kiện | Outer | Active inner | Output |
| --- | --- | --- | --- |
| Query B đến khi A active qua `switchMap` | Vẫn sống | A unsubscribe, B subscribe | Loading B, rồi outcome B |
| Outer `complete`, inner còn active | Đã complete | Có thể tiếp tục | Complete sau inner |
| Consumer unsubscribes | Subscription đầu ra đóng | Unsubscribe | Không tự phát completion notification |
| Inner HTTP error được `catchError` bắt | Outer vẫn sống | Inner lỗi được xử lý/đóng | Failure state, chờ query kế tiếp |

### 16.3. Test có thể báo pass sai nếu chỉ dùng nguồn finite

Nếu `getA$` luôn complete trước frame destroy, một pipeline đặt `takeUntilDestroyed` sai vị trí có thể vẫn không lộ lỗi. Khi cần kiểm tra **inner leak**, dùng cold `'-'` không complete, `NEVER` hoặc hot `Subject` giữ active qua destroy; `expectSubscriptions` phải ghi mốc hủy đúng. Với HTTP, thêm test request đang pending ở `HttpTestingController`.

## 17. `takeUntil` biểu diễn cancellation event riêng

Một command stream có thể bị kết thúc bởi sự kiện `destroy$` trong test thuần. Dùng `takeUntil` để mô phỏng một notification hủy có ý nghĩa.

### 17.1. Test destroy notification ở frame 5

```ts
import { takeUntil } from 'rxjs';

it('destroy notifier complete output và hủy inner ở frame 5',
  () => {
    const scheduler = makeScheduler();

    scheduler.run(({
      hot,
      cold,
      expectObservable,
      expectSubscriptions,
    }) => {
      const query$ = hot('a----------|', {
        a: 'camera',
      });

      const destroy$ = hot('-----d------|', {
        d: true,
      });

      const getA$ = cold('--------r|', {
        r: ['CAM-A'],
      });

      const result$ = latestSearch(query$, () => getA$)
        .pipe(takeUntil(destroy$));

      expectObservable(result$).toBe('l----|', {
        l: { tag: 'loading', query: 'camera' },
      });

      expectSubscriptions(getA$.subscriptions)
        .toBe('^----!');

      expectSubscriptions(query$.subscriptions)
        .toBe('^----!');
    });
  },
);
```

Khác với `expectObservable(result$, '-----!')` ở mục 15, `takeUntil` làm output **complete** khi notifier phát `next`, nên expected có `|` ở frame 5.

### 17.2. Notifier chỉ complete mà không next thì sao?

`takeUntil(notifier$)` hủy khi notifier **phát một giá trị**, không phải chỉ vì notifier complete rỗng. Một `destroy$` kiểu Subject thường được gọi `next()` rồi `complete()` trong destroy hook. `takeUntilDestroyed` có adapter lifecycle của Angular, tránh phải tự tạo Subject ở mỗi component.

### 17.3. Đừng ghép nhầm trigger

`destroy$` biểu thị lifetime của component, trong khi **query B** biểu thị cần hủy GET A trong cùng component. Có thể cần **cả hai**: `switchMap` cho latest-only và `takeUntilDestroyed` sau flattening để cleanup toàn pipeline khi component destroy.

## 18. Test `debounceTime` bằng đồng hồ ảo

Marble tests đặc biệt hữu ích khi code dùng time-based operators như `debounceTime`, `delay`, `throttleTime`, `auditTime` và `retry` với backoff.

### 18.1. Debounce stream thuần

```ts
import { debounceTime } from 'rxjs';

it('debounceTime(3) chỉ giữ giá trị sau khoảng yên 3 frames',
  () => {
    const scheduler = makeScheduler();

    scheduler.run(({ hot, expectObservable }) => {
      const query$ = hot('a-b---c------|', {
        a: 'c',
        b: 'ca',
        c: 'camera',
      });

      const stable$ = query$.pipe(
        debounceTime(3),
      );

      // a@0 bị b@2 thay trước khi đủ 3 frames.
      // b@2 -> emit ở frame 5.
      // c@6 -> emit ở frame 9.
      expectObservable(stable$).toBe('-----b---c---|', {
        b: 'ca',
        c: 'camera',
      });
    });
  },
);
```

Các mốc cần phân biệt: người dùng gõ `c` ở frame 0 và `ca` ở frame 2; đó là **input events**. Vì `debounceTime(3)` chờ đến frame 5 mới emit `ca`, không có API request cho `c` nếu search subscription nằm **sau** debounce.

### 18.2. Debounce không mặc nhiên hủy GET đang chạy ngay khi gõ

Một request A đã khởi động ở frame 2. Người dùng bắt đầu nhập B ở frame 4 nhưng B chỉ qua debounce ở frame 6. Trong khoảng frame 4–6, **GET A vẫn active** nếu chỉ dựa vào `switchMap` sau debounce.

```ts
it('debounce hủy GET A khi B được phát sau debounce',
  () => {
    const scheduler = makeScheduler();

    scheduler.run(({
      hot,
      cold,
      expectObservable,
      expectSubscriptions,
    }) => {
      const raw$ = hot('a---b-------|', {
        a: 'camera',
        b: 'lens',
      });

      const a$ = cold('---x|', {
        x: ['CAM-A'],
      });
      const b$ = cold('--y|', {
        y: ['LENS-B'],
      });

      const result$ = latestSearch(
        raw$.pipe(debounceTime(2)),
        query => query === 'camera' ? a$ : b$,
      );

      // A emitted by debounce @2, ready @5.
      // User typed B @4, but debounce emits B @6.
      // B loading @6, ready @8.
      expectObservable(result$).toBe('--l--rm-s---|', {
        l: { tag: 'loading', query: 'camera' },
        r: {
          tag: 'ready',
          query: 'camera',
          ids: ['CAM-A'],
        },
        m: { tag: 'loading', query: 'lens' },
        s: {
          tag: 'ready',
          query: 'lens',
          ids: ['LENS-B'],
        },
      });

      // A completed @6; not canceled when raw B typed @4.
      expectSubscriptions(a$.subscriptions)
        .toBe('--^---!');
      expectSubscriptions(b$.subscriptions)
        .toBe('------^--!');
    });
  },
);
```

**Đây là hành vi có chủ đích trong test, không phải khuyến nghị UX cho mọi ứng dụng.** Nếu yêu cầu mới B phải làm kết quả A biến mất **ngay khi raw input đổi**, cần phát một cancel/invalidate event ở raw input boundary hoặc guard scope/status theo current query, rồi debounce chỉ điều khiển thời điểm mở GET mới. Không thể chỉ nhìn `switchMap` sau `debounceTime` mà kết luận hủy tức thời.

### 18.3. Completion của source có thể flush giá trị debounce pending

Một source hoàn tất trước khi hết khoảng yên có thể khiến `debounceTime` phát giá trị pending khi complete, thay vì đợi đến thời điểm timer dự kiến. Đừng tự suy kết quả từ delay đơn giản khi có `|`; viết marble riêng cho terminal behavior.

## 19. `time` helper và các đơn vị thời gian

### 19.1. Sử dụng `time` trong `run`

```ts
it('time helper trả số frames trong run mode', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ time }) => {
    const three = time('---|');
    const five = time('-----|');

    expect(three).toBe(3);
    expect(five).toBe(5);
  });
});
```

`time` cần một marker `|` để định vị thời lượng; nó không đại diện một giá trị Observable. Khi test `debounceTime(3)` trong run mode, con số `3` có đơn vị ms/thời gian ảo tương ứng, không phải 3 giây hoặc 3 lần browser animation frame.

### 19.2. Không phối hợp một real scheduler ngoài ý muốn

Nếu pipeline dùng `Date.now()`, `new Promise(resolve=>...)`, callback SDK hoặc một scheduler không chịu sự điều khiển của TestScheduler, chạy `run` không bảo đảm mọi thời điểm được ảo hóa. Tách port/clock adapter, hoặc test integration bằng fake/`fakeAsync` phù hợp với loại bất đồng bộ đó. RxJS `TestScheduler` **không phải** một browser clock đầy đủ.

### 19.3. Tần suất phát vs số lượt render

Marble frame là thời điểm **Observable phát** hoặc **subscribe/unsubscribe**, không phải mốc change detection Angular, DOM repaint hay Signal stabilization. Test scheduler chứng minh contract của RxJS pipeline; test Angular template cần TestBed và notifications phù hợp.

## 20. Kết nối kết quả marble với Angular Signals

Marble test kiểm tra **một hàm RxJS thuần**. Khi đưa pipeline vào Angular, cần biết ai sở hữu subscription và vì sao một thành phần OnPush nhận được current state.

### 20.1. Injection token cho HTTP gateway

```ts
import {
  InjectionToken,
} from '@angular/core';

export const SEARCH_GATEWAY =
  new InjectionToken<SearchGateway>('SEARCH_GATEWAY');
```

Production adapter có thể dùng `HttpClient.get<readonly string[]>(url,{params})`. Trong unit test marble, gateway chỉ là hàm trả `cold`; **không cần HTTP/Angular injector** để xác minh RxJS timing.

### 20.2. Facade biến Observable result thành Signal

```ts
import {
  Injectable,
  inject,
} from '@angular/core';
import {
  toSignal,
} from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

@Injectable()
export class EquipmentSearchFacade {
  private readonly gateway = inject(SEARCH_GATEWAY);
  private readonly searchCommands = new Subject<string>();

  readonly state = toSignal(
    latestSearch(
      this.searchCommands.asObservable(),
      this.gateway,
    ),
    {
      initialValue: {
        tag: 'idle',
      } as SearchState,
    },
  );

  submit(query: string): void {
    this.searchCommands.next(query);
  }
}
```

`toSignal` tạo một subscription tới pipeline trong injection context của facade và theo mặc định dọn nó khi owner injector bị destroy. `Subject` gửi một command cho mỗi lần `submit`; việc normalized duplicate bị loại hay không vẫn do `distinctUntilChanged` trong `latestSearch` quyết định.

### 20.3. Component OnPush chỉ đọc Signal và phát intent

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-search-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [EquipmentSearchFacade],
  template: `
    <label for="search-input">Tìm thiết bị</label>
    <input #searchInput id="search-input" type="search" />

    <button
      type="button"
      (click)="facade.submit(searchInput.value)">
      Tìm
    </button>

    @if (facade.state(); as view) {
      <p class="state-tag">{{ view.tag }}</p>

      @if (view.tag === 'ready') {
        <p class="result-query">
          Kết quả cho: {{ view.query }}
        </p>
        <ul>
          @for (id of view.ids; track id) {
            <li>{{ id }}</li>
          }
        </ul>
      }

      @if (view.tag === 'failure') {
        <p role="alert">Không tải được dữ liệu.</p>
      }
    }
  `,
})
export class SearchPanelComponent {
  readonly facade = inject(EquipmentSearchFacade);
}
```

Facade được provide **ở component scope**. Khi màn hình đóng, injector của component/facade được destroy và `toSignal` unsubscribe upstream, bao gồm GET đang pending. Nếu facade được provide root, lifetime sẽ khác; không dùng cùng một regression test destroy component để khẳng định root service phải chết.

### 20.4. Không copy Signal vào field thường chỉ để render

Không cần:

```ts
// Anti-pattern nếu chỉ để template hiển thị:
this.facade.state$.subscribe(
  state => this.localState = state,
);
```

Khi `facade.state()` đã là Signal, template đọc trực tiếp. Việc subscribe thủ công thêm vào cùng source có thể mở duplicate HTTP nếu source cold và không được share đúng. Nếu vẫn cần Observable cho một async operator, hãy xác định một owner riêng cho nhánh đó.

## 21. TestBed + `HttpTestingController`: kiểm chứng HTTP thực và component destroy

### 21.1. Fixture HTTP testing backend

```ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';

describe('SearchPanelComponent with HttpTestingController', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [SearchPanelComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: SEARCH_GATEWAY,
          useFactory: (): SearchGateway => {
            const client = inject(HttpClient);

            return query =>
              client.get<readonly string[]>(
                '/api/equipment/search',
                { params: { q: query } },
              );
          },
        },
      ],
    });

    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  // Các test 21.2–21.3 thuộc suite này.
});
```

Thứ tự `provideHttpClient()` rồi `provideHttpClientTesting()` là quan trọng để testing backend thay transport thật. Ở đây `SearchPanelComponent` tự provide `EquipmentSearchFacade`; không inject một facade root khác và tưởng là instance template đang dùng.

### 21.2. GET A bị hủy khi người dùng tìm B

```ts
it('Angular HTTP hủy A khi tìm B và DOM hiển thị B',
  async () => {
    const fixture =
      TestBed.createComponent(SearchPanelComponent);

    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const input = root.querySelector('input')!;
    const button = root.querySelector('button')!;

    input.value = 'camera';
    button.click();

    const a = http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/equipment/search' &&
      req.params.get('q') === 'camera',
    );

    expect(a.cancelled).toBeFalse();

    input.value = 'lens';
    button.click();

    // switchMap đã unsubscribe A khi có B.
    expect(a.cancelled).toBeTrue();

    const b = http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/equipment/search' &&
      req.params.get('q') === 'lens',
    );

    b.flush(['LENS-B']);
    await fixture.whenStable();

    expect(
      root.querySelector('.state-tag')?.textContent?.trim(),
    ).toBe('ready');

    expect(root.querySelector('.result-query')?.textContent)
      .toContain('lens');

    expect(root.textContent).toContain('LENS-B');
    expect(root.textContent).not.toContain('CAM-A');

    fixture.destroy();
  },
);
```

**Không gọi `a.flush(...)` sau khi `a.cancelled===true`**. HTTP testing backend có thể từ chối thao tác trên một `TestRequest` đã bị hủy. Marble test mục 7 xác nhận không có output A khi cold subscription đã bị cancel; integration test xác nhận HTTP request thực tế được Angular đánh dấu cancelled.

### 21.3. Component destroy hủy GET còn pending

```ts
it('destroy component đóng GET chưa có response', () => {
  const fixture = TestBed.createComponent(SearchPanelComponent);
  fixture.detectChanges();

  const root = fixture.nativeElement as HTMLElement;
  const input = root.querySelector('input')!;
  const button = root.querySelector('button')!;

  input.value = 'camera';
  button.click();

  const request = http.expectOne(req =>
    req.url === '/api/equipment/search' &&
    req.params.get('q') === 'camera',
  );

  expect(request.cancelled).toBeFalse();

  fixture.destroy();

  expect(request.cancelled).toBeTrue();
});
```

Nếu chuyển `EquipmentSearchFacade` từ component scope sang root một cách vô tình, test có thể thất bại: root facade và `toSignal` subscription vẫn sống sau component destroy. Lúc đó phải kiểm tra kiến trúc scope, không chỉ thêm một `unsubscribe` giả vào test.

### 21.4. Những điều TestBed chưa chứng minh

- HTTP testing backend không thay thế backend authorization.
- `TestRequest.cancelled` là phía client, không khẳng định server rollback.
- `fixture.whenStable()` giúp chờ Angular UI notifications, **không** tự trả response HTTP pending; chính `b.flush(...)` làm điều đó.
- Một component có thể render đúng B nhưng vẫn có source/root subscription leak; kết hợp teardown test và owner inventory khi cần.

## 22. NgRx Effects/SignalStore: đặt marble ở đúng ranh giới

### 22.1. NgRx Effect cũng có core stream có thể kiểm thử

Một Effect lắng nghe action tìm kiếm, gọi GET rồi phát success/failure actions. Về bản chất, flattening operator vẫn có cùng quy tắc:

```ts
// Sketch của NgRx Effects, nơi actions$ là dòng action thực.
readonly search$ = createEffect(() =>
  this.actions$.pipe(
    ofType(InventoryActions.searchRequested),
    switchMap(({ query, workspaceId, requestId }) =>
      this.api.search({ query, workspaceId }).pipe(
        map(items => InventoryActions.searchSucceeded({
          query,
          workspaceId,
          requestId,
          items,
        })),
        catchError(() => of(
          InventoryActions.searchFailed({
            query,
            workspaceId,
            requestId,
          }),
        )),
      ),
    ),
  ),
);
```

Đây là **sơ đồ code tích hợp**; `InventoryActions`, `this.api`, `this.actions$` cần được feature thực khai báo. Khi viết test, dùng `provideMockActions` hoặc một core helper nhận `Observable<Action>` để tạo `hot` action stream. Đừng chỉ spy GET trả `of(items)` và kết luận cancellation đúng: `of` complete quá sớm để bộc lộ race.

### 22.2. Cancellation và reducer guard là hai lớp

`switchMap` hủy inner Observable A khi B action đến. Nhưng trong app thực có thể có action A đến từ cache, callback bên ngoài hoặc request A đã hoàn tất trước B. Reducer/state owner nên kiểm tra `requestId`/scope phù hợp trước khi commit outcome.

Test nào bảo vệ tầng nào?

| Tầng | Bằng chứng |
| --- | --- |
| Effect RxJS flattening | `expectObservable` + `expectSubscriptions` |
| NgRx reducer | Unit test state transition và stale requestId guard |
| Angular Store selector | Selector projector/root state test |
| Component | TestBed DOM sau action/Signal update |
| HTTP adapter | `HttpTestingController` method/params/cancel |
| Backend | Authorization, idempotency, session scope |

### 22.3. SignalStore với `rxMethod`

`rxMethod` có thể dùng `switchMap` bên trong để xử lý commands và hủy GET cũ. Bạn có thể tách **pure RxJS operator function** như `latestSearch` để marble test, sau đó dùng fake gateway/TestBed kiểm tra `rxMethod`, `patchState` và lifecycle của SignalStore. Không mặc định TestScheduler sẽ điều khiển được Angular Signal effects.

### 22.4. `toObservable(signal)` không tự tái tạo đủ từng `set`

`toObservable` theo dõi Signal bằng Angular effect; các cập nhật Signal liên tiếp có thể được gộp theo stabilization. Do đó:

```ts
const query = signal('');

query.set('c');
query.set('ca');
query.set('camera');
```

Không được tự suy rằng `toObservable(query)` sẽ phát đúng ba emissions `c`, `ca`, `camera` theo ba frames của một `hot('abc')`. Marble source mô phỏng **các emissions thực sự được một Observable phát**, không mô phỏng mọi lần gọi Signal setter. Khi cần ghi nhận mỗi command, dùng `Subject`/NgRx actions hoặc callback event rõ ràng.

### 22.5. Không thay “mỗi sự kiện” bằng “giá trị mới nhất” vô tình

Một click “Lưu hợp đồng” hai lần có thể yêu cầu xử lý hai commands hoặc chống double-submit theo `exhaustMap`; dùng Signal current payload thay event stream có thể mất một occurrence. Nếu bài toán cần bảo toàn mỗi event, kiểm tra cả số commands và subscription windows, không chỉ state cuối.

## 23. Bẫy operator ordering trong marble test

Một test chỉ có inner tự complete nhanh không thể phát hiện lỗi teardown khi `takeUntil` nằm trước `switchMap`. Dùng một inner lâu hơn mốc destroy.

### 23.1. Hai pipeline, cùng một destroy event

```ts
import { switchMap, takeUntil } from 'rxjs';

it('takeUntil trước switchMap có thể để inner chạy sau destroy',
  () => {
    const scheduler = makeScheduler();

    scheduler.run(({
      hot,
      cold,
      expectObservable,
      expectSubscriptions,
    }) => {
      const outer$ = hot('a----------|', {
        a: 'start',
      });
      const destroy$ = hot('-----d------|', {
        d: true,
      });

      const wrongInner$ = cold('---------v|', {
        v: 'CAM-A',
      });
      const rightInner$ = cold('---------v|', {
        v: 'CAM-A',
      });

      const wrong$ = outer$.pipe(
        takeUntil(destroy$),
        switchMap(() => wrongInner$),
      );

      const right$ = outer$.pipe(
        switchMap(() => rightInner$),
        takeUntil(destroy$),
      );

      // Sai: outer bị đóng @5, inner vẫn phát @9.
      expectObservable(wrong$).toBe('---------v|', {
        v: 'CAM-A',
      });

      // Đúng: complete tại destroy @5, không còn value.
      expectObservable(right$).toBe('-----|');

      expectSubscriptions(wrongInner$.subscriptions)
        .toBe('^---------!');
      expectSubscriptions(rightInner$.subscriptions)
        .toBe('^----!');
    });
  },
);
```

**Giải thích:** `takeUntil` trước `switchMap` chỉ complete source của `switchMap`, còn `switchMap` có thể đợi active inner complete. Với `takeUntil` sau `switchMap`, toàn bộ subscription đầu ra bị đóng và inner unsubscribe ngay ở frame 5.

### 23.2. Đừng dùng `NEVER` mà không có đường giải phóng trong test

`NEVER` thích hợp để mô phỏng source vô hạn; tuy nhiên nếu test cố ý giữ một wrong subscription chưa hủy và scheduler flush có `maxFrames`/infinite source, có thể làm phép đo khó kết thúc hoặc để test không có completion mong đợi. Dùng cold source **phát sau destroy rồi complete** như ví dụ trên để quan sát trực tiếp leak và giữ test deterministic.

### 23.3. Khi chuyển sang `takeUntilDestroyed`

Trong component, truyền đúng `DestroyRef` và đặt `takeUntilDestroyed` sau flattening khi cần hủy active inner. Marble `takeUntil(destroy$)` là mô hình behavior của cancellation notification; TestBed vẫn cần xác nhận `DestroyRef` thật sự thông báo khi `fixture.destroy()`.

## 24. `switchMap` không xóa lịch sử đã phát thành công

### 24.1. A đã hoàn tất trước B

Nếu A trả ở frame 2 và complete frame 3, còn B mới đến ở frame 7, A **đã từng là kết quả hợp lệ** và output của nó vẫn tồn tại trong lịch sử. `switchMap` chỉ hủy inner còn active; nó không đảo ngược một emission đã gửi.

```ts
it('A hoàn tất trước B nên output có cả A rồi B', () => {
  const scheduler = makeScheduler();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const query$ = hot('a------b----|', {
      a: 'camera',
      b: 'lens',
    });

    const a$ = cold('--r|', {
      r: ['CAM-A'],
    });
    const b$ = cold('--s|', {
      s: ['LENS-B'],
    });

    const result$ = latestSearch(
      query$,
      query => query === 'camera' ? a$ : b$,
    );

    expectObservable(result$).toBe('l-r----m-s--|', {
      l: { tag: 'loading', query: 'camera' },
      r: {
        tag: 'ready',
        query: 'camera',
        ids: ['CAM-A'],
      },
      m: { tag: 'loading', query: 'lens' },
      s: {
        tag: 'ready',
        query: 'lens',
        ids: ['LENS-B'],
      },
    });

    expectSubscriptions(a$.subscriptions)
      .toBe('^--!');
    expectSubscriptions(b$.subscriptions)
      .toBe('-------^--!');
  });
});
```

### 24.2. Đừng gọi kết quả A trước B là “stale” theo cùng một nghĩa

A được emit ở frame 2 trong khi query hiện hành vẫn là A. Đến frame 7, B xuất hiện và loading B thay thế state hiển thị. Đó là flow bình thường. “Stale result” trong latest-only contract là **A phát *sau* khi B đã trở thành query mới**, không phải bất kỳ kết quả A từng xuất hiện trước B.

## 25. Ma trận lỗi thường gặp khi viết marble test

| Anti-pattern | Vì sao dễ sai | Cách xử lý |
| --- | --- | --- |
| Chỉ assert output cuối B | A có thể vẫn chạy ngầm | Thêm `expectSubscriptions(A)` |
| Chỉ assert A cancelled | B có thể map sai payload/query | Thêm `expectObservable` |
| Dùng `of(response)` cho GET A | Complete ngay, không còn active khi B tới | Dùng cold có latency |
| Dùng timer thật/`sleep(100)` | Test flaky và chậm | `TestScheduler.run` |
| Quên ánh xạ `{a:'camera'}` | Dữ liệu input không đúng mục đích | Values map tường minh |
| Nhầm `!` với source error | Unsubscribe khác error | Dùng `#` cho error |
| Dùng `|` trong subscription log | Sai grammar | `^` và `!` cho lifetime |
| Cho cold value tính từ frame 0 toàn cục | Cold bắt đầu khi subscribe | Cộng offset subscribe |
| Cho rằng outer complete hủy inner | Higher-order output có thể đợi inner | Test inner subscriptions |
| Đặt `takeUntil` trước `switchMap` | Active inner có thể còn sống | Đặt downstream teardown |
| `filter(Boolean)` trước `switchMap` | Blank query không cancel GET cũ | Blank thành idle trong switchMap |
| `catchError` ngoài `switchMap` | Một lỗi có thể complete stream command | Catch ở inner |
| Coi `mergeMap` là latest-only | A muộn có thể ghi đè B | `switchMap` hoặc guard có policy |
| Coi `concatMap` là cancel A | B phải chờ A | Test subscription B start frame |
| Coi `exhaustMap` là queue B | B bị bỏ | Dùng `concatMap` nếu cần queue |
| `distinctUntilChanged` lên event refresh | Bỏ commands trùng có ý nghĩa | Command ID/refresh trigger |
| Chỉ assert loading/ready cuối cùng | Bỏ sót intermediate notification | Assert timeline đầy đủ |
| Viết expected completion ở frame GET complete | Outer còn sống đến frame sau | Phân biệt inner/outer complete |
| Quên explicit unsubscribe test | Không kiểm tra component teardown | `expectObservable(...,'---!')` |
| Cho rằng `debounceTime` cancel lúc raw input | Debounced query đến muộn | Test raw vs stabilized timing |
| Hardcode Signal setter = mỗi Observable emission | `toObservable` có stabilization | Test adapter riêng |
| Dùng TestScheduler để xác minh DOM paint | Marble đo RxJS, không phải browser render | TestBed/DevTools |
| Gọi `flush` trên cancelled HTTP TestRequest | Không mô phỏng HTTP client đúng | Assert `cancelled`, test stale reducer riêng |
| Không kiểm tra provider scope | Component destroy có thể không destroy root service | Scoped TestBed tests |
| Test dùng một scheduler qua nhiều `it` | Lịch và logs lẫn nhau | Scheduler mới mỗi test |
| Dùng group syntax `(ab)` mà không tính frame parser | Expected lệch thời gian | Giản lược diagrams hoặc tính đúng groups |
| Bỏ query/workspace khỏi outcome | Không biết kết quả thuộc request nào | Typed state/Correlation ID |
| Assert network cancel = server rollback | Semantics khác nhau | Server contract/idempotency tests |

## 26. Lỗi của A đã bị hủy không được trở thành failure của B

Có hai cách A có thể đến muộn: một **success** đến muộn và một **error** đến muộn. Một pipeline `switchMap` đúng phải unsubscribe A ở thời điểm B được nhận; một failure từ A sau đó cũng không được ghi vào UI và làm biến mất loading/ready của B.

### 26.1. Timeline A dự kiến error sau B

- Frame 0: nhận `camera`, phát loading A, subscribe GET A.
- Frame 4: nhận `lens`, **unsubscribe GET A**, phát loading B, subscribe B.
- Frame 6: GET B trả `['LENS-B']`.
- Frame 8: nếu không hủy, GET A sẽ throw error.
- Frame 11: query stream complete.

### 26.2. Marble test xác nhận stale error không xuất hiện

```ts
it('error muộn từ A đã cancel không ảnh hưởng B', () => {
  const scheduler = makeScheduler();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const query$ = hot('a---b------|', {
      a: 'camera',
      b: 'lens',
    });

    // Error dự kiến ở frame 8 tính từ subscription.
    const a$ = cold<readonly string[]>(
      '--------#',
      undefined,
      new Error('A timeout'),
    );
    const b$ = cold('--r|', {
      r: ['LENS-B'],
    });

    const result$ = latestSearch(
      query$,
      query => query === 'camera' ? a$ : b$,
    );

    expectObservable(result$).toBe('l---m-r----|', {
      l: { tag: 'loading', query: 'camera' },
      m: { tag: 'loading', query: 'lens' },
      r: {
        tag: 'ready',
        query: 'lens',
        ids: ['LENS-B'],
      },
    });

    // Không có failure(camera).
    expectSubscriptions(a$.subscriptions)
      .toBe('^---!');
    expectSubscriptions(b$.subscriptions)
      .toBe('----^--!');
  });
});
```

Nếu test này thất bại và phát `failure(camera)` ở frame 8, cần kiểm tra liệu implementation có còn subscriber vào A hoặc một callback ngoài RxJS đang tự commit state không. Nếu A được xử lý qua action/reducer ngoài pipeline, correlation guard theo `requestId` và workspace/query có thể vẫn cần thiết.

### 26.3. Không dùng một outcome stale để suy quyền truy cập

Nếu A thuộc workspace W1 và B thuộc W2, việc hủy consumer A giúp tránh hiển thị dữ liệu W1 không còn phù hợp. Nhưng backend phải xác thực quyền W1/W2 ở mỗi request độc lập. Marble test không chứng minh backend authorization.

### 26.4. Phát hai commands cùng key trong workflow refresh

`latestSearch` hiện bỏ hai normalized queries liên tiếp bằng `distinctUntilChanged`. Nếu một nút “Tải lại” phải mở GET thứ hai với cùng query, thêm một `requestGeneration` hoặc stream refresh riêng. `switchMap` sẽ hủy GET cũ theo **mỗi command hợp lệ**, còn `distinctUntilChanged` chỉ nên bỏ những state transitions mà hợp đồng cho phép coi là giống nhau.

## 27. Khi marble test thất bại: quy trình đọc lỗi

### 27.1. Sai payload, đúng frame

Nếu expected `ready(query:'lens', ids:['LENS-B'])` nhưng actual `ready(query:'camera', ids:['CAM-A'])` ở cùng frame, kiểm tra closure/request key bị lấy từ state hiện hành hay từ request origin. Đừng sửa expected sang payload lỗi chỉ để test xanh.

### 27.2. Đúng payload, lệch frame

Nếu expected `r` ở frame 6 nhưng actual ở frame 7:

1. Đếm lại số dấu `-` trong hot source đến lúc B phát.
2. Xem cold latency tính từ **subscribe B**, không phải từ lúc tạo `cold`.
3. Kiểm tra operator thêm `debounceTime`, `delay` hoặc `observeOn`.
4. Kiểm tra marble group và time progression syntax có làm lệch vị trí hay không.
5. Tìm việc B phải đợi A do `concatMap` hoặc bị bỏ do `exhaustMap`.

### 27.3. Đúng output nhưng sai subscriptions

Đây là một trong những phát hiện giá trị nhất: UI vẫn hiển thị B nhưng A không bị hủy đúng thời điểm. Kiểm tra `switchMap` có bị đổi thành `mergeMap` kèm guard, `shareReplay` phía upstream giữ một subscription khác, hoặc một observer phụ vẫn đang nghe HTTP.

### 27.4. Actual không complete khi expected có `|`

Xem outer source còn sống, inner chưa complete, một hot source vô hạn, hoặc `takeUntil` nằm trước higher-order operator. Không thêm `|` vào source giả để ép pass nếu production source thật không complete.

### 27.5. Actual complete sớm sau một lỗi

`catchError` có thể nằm ngoài `switchMap` và trả một Observable finite làm outer pipeline kết thúc. Viết test “A lỗi rồi B thành công trên cùng pipeline” (mục 12) để bắt. Không tạo service/scheduler mới sau A rồi tuyên bố stream vẫn sống.

### 27.6. Test chỉ fail khi chạy toàn bộ suite

Kiểm tra nguồn test có bị share sang `it` khác không, subject chưa unsubscribe, TestBed provider scope sai, fake timers chưa reset hoặc một TestScheduler bị tái sử dụng sau flush. Mỗi marble test dùng `makeScheduler()` mới; mỗi Angular integration test dùng fixture/injector isolation đúng.

### 27.7. Assert phải đặt ở đúng tầng

| Nhận định muốn chứng minh | Test nên ưu tiên |
| --- | --- |
| A bị unsubscribe ở frame 4 | `expectSubscriptions` |
| B ready ở frame 6 | `expectObservable` |
| HTTP URL/params đúng | `HttpTestingController.expectOne` |
| Component destroy hủy client GET | `fixture.destroy` + `TestRequest.cancelled` |
| Signal template hiển thị đúng | TestBed DOM sau notification |
| Reducer không nhận stale outcome | Reducer state transition unit test |
| Backend không trả dữ liệu trái workspace | Backend authorization integration test |
| Client không dùng quá nhiều CPU khi list lớn | Profiler/benchmark trên workload thực |

## 28. Bài thực hành tổng hợp: tự viết marble theo timeline

### 28.1. Dữ kiện chung của bài tập

Tất cả ca dưới đây dùng cùng mô hình `SearchState` và `latestSearch` đã định nghĩa. Giá trị giả định:

- Query A: `camera`, response `['CAM-A']`.
- Query B: `lens`, response `['LENS-B']`.
- Query C: `light`, response `['LIGHT-C']`.
- `loading(query)` phát ngay khi query được xử lý.
- `ready(query,ids)` phát khi cold request thành công.
- `failure(query)` phát nếu cold request lỗi và inner catch xử lý.
- Query rỗng phát `idle`, đồng thời cancel inner cũ.
- Hai normalized query strings liên tiếp giống nhau bị distinct bỏ.
- Mỗi ca khởi tạo **TestScheduler, hot/cold sources và subscriptions logs mới**.
- Không cộng số subscriptions của các ca độc lập.
- Một frame là một đơn vị thời gian ảo trong `run` mode.

### 28.2. Ma trận đề bài

| Ca | Query / request marbles | Yêu cầu tự tính |
| --- | --- | --- |
| A | Query `a---b------|`, A `--------x|`, B `--y|` | Output, A/B subscription, stale protection |
| B | Như A nhưng dùng `mergeMap` | Vì sao A có thể là ready cuối |
| C | Query `a---b--------|`, A `------x|`, B `--y|`, dùng `concatMap` | Khi nào B mới được subscribe? |
| D | Query `a---b------|`, A `------x|`, B `--y|`, dùng `exhaustMap` | B có được subscribe không? |
| E | Query `a----b-------|`, A `--#`, B `--y|` | Error A rồi success B, outer còn sống? |
| F | Query `a---e----|` với e rỗng, A `--------x|` | A cancel và idle frame nào? |
| G | Query `a--a--b------|` sau normalize, A `--------x|`, B `--y|` | Có bao nhiêu subscriptions A? |
| H | Query `a----------|`, A `---------x|`, consumer unsubscribe `-----!` | Output có complete không, A unsub frame nào? |
| I | Query `a--|`, A `------x|` | Outer complete frame 3; result complete frame nào? |
| J | Raw query `a---b-------|`, debounce 2, A `---x|`, B `--y|` | A có kịp ready trước khi B được debounce không? |
| K | Query `a---b------|`, A `--------#`, B `--y|` | Failure A có xuất hiện không? |
| L | Query `a------b----|`, A `--x|`, B `--y|` | A trước B có được giữ trong lịch sử không? |
| M | Outer `a----------|`, destroy notifier `-----d------|`, inner `---------x|`, `takeUntil` trước `switchMap` | Inner còn sống đến frame nào? |
| N | Như M, `takeUntil` sau `switchMap` | Inner unsubscribe lúc nào? |
| O | Query blank ngay từ đầu; gateway không được gọi | Output idle và completion thế nào? |
| P | Error A ở frame 2, B ở frame 5 nhưng catchError ở outer | Vì sao B có thể bị bỏ? |

**Bổ sung thực hành:** thay các query string bằng object `{workspaceId,query,requestId}`; viết test A thuộc W1 bị hủy khi B W2 đến. Payload của state phải giữ đúng scope và ID; backend vẫn có authorization riêng.

### 28.3. Viết ít nhất ba loại assertion cho mỗi ca latest-only

1. **Giá trị:** loading/ready/failure/idle đầy đủ, không chỉ final ready.
2. **Thời điểm:** mỗi emission và completion ở đúng virtual frame.
3. **Subscription:** cold request bị hủy/complete đúng frame; có request không hề subscribe hay không.

Với những ca như O không mở GET, có thể dùng `expectSubscriptions(unused$.subscriptions).toBe([])` hoặc gateway fake đếm calls. Chỉ assert output idle không đủ chứng minh HTTP không bị mở ngầm.

### 28.4. Bài mẫu hoàn chỉnh để đối chiếu sau khi tự làm

```ts
it('A: hủy request cũ khi query B đến', () => {
  const scheduler = makeScheduler();

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const queries$ = hot('a---b------|', {
      a: 'camera',
      b: 'lens',
    });

    const a$ = cold('--------x|', { x: ['CAM-A'] });
    const b$ = cold('--y|', { y: ['LENS-B'] });

    const result$ = latestSearch(
      queries$,
      query => query === 'camera' ? a$ : b$,
    );

    expectObservable(result$).toBe('l---m-r----|', {
      l: { tag: 'loading', query: 'camera' },
      m: { tag: 'loading', query: 'lens' },
      r: {
        tag: 'ready',
        query: 'lens',
        ids: ['LENS-B'],
      },
    });

    expectSubscriptions(a$.subscriptions)
      .toBe('^---!');
    expectSubscriptions(b$.subscriptions)
      .toBe('----^--!');
  });
});
```

**Cách học:** trước tiên che ba assertions trong bài mẫu và tự viết từ timeline của ca A; sau đó đối chiếu cả output và hai subscription diagrams. Test ở mục 28.4 là implementation hoàn chỉnh, không cần điền thêm; phần tiếp theo cung cấp đáp án tóm tắt cho ma trận A–P.

### 28.5. Bài tập test phá hỏng để hiểu operator

- Đổi `switchMap` trong `latestSearch` sang `mergeMap`; xem assertion nào fail trước.
- Di chuyển `catchError` ra ngoài `switchMap`; test E và P phải chỉ ra pipeline không xử lý B đúng.
- Di chuyển filter bỏ query rỗng lên trước `switchMap`; test F phải thấy A không được cancel.
- Xóa `distinctUntilChanged`; test G phải thấy request trùng làm thay đổi subscription logs.
- Đặt `takeUntil` trước flattening; test M phải thấy inner còn sống.
- Thêm `debounceTime` nhưng không update diagrams; test J phải làm lộ kỳ vọng về cancellation bị sai.
- Chuyển facade từ component scope sang root; TestBed destroy test phải giải thích vì sao scope thay đổi contract.

**Không sửa expected một cách máy móc để làm bài pass.** Mục tiêu của bài “test phá hỏng” là liên kết lỗi assertion với thay đổi semantics.

## 29. Đáp án tự đối chiếu

### 29.1. Kết quả và subscription frames

| Ca | Output marble (tóm tắt) | Subscription A | Subscription B |
| --- | --- | --- | --- |
| A | `l---m-r----|` | `^---!` | `----^--!` |
| B | `l---m-u-v--|` (B rồi A) | `^--------!` | `----^--!` |
| C | `l-----rm-s---|` | `^------!` | `-------^--!` |
| D | `l-----r----|` (B bị bỏ) | `^------!` | Không subscribe |
| E | `l-e--m-s-----|` | `^-!` | `-----^--!` |
| F | `l---i----|` | `^---!` | Không có |
| G | `l-----m-r----|` | `^-----!` (một lần) | `------^--!` |
| H | `l----` (unsub frame 5) | `^----!` | Không có |
| I | `l-----r|` | `^------!` | Không có |
| J | `--l--rm-s---|` | `--^---!` | `------^--!` |
| K | `l---m-r----|` | `^---!` | `----^--!` |
| L | `l-r----m-s--|` | `^--!` | `-------^--!` |
| M | `---------v|` với inner không cancel | Inner `^---------!` | Không có |
| N | `-----|`, không có inner value | Inner `^----!` | Không có |

Ký hiệu trong bảng: `l` = loading A, `m` = loading B, `r/s/u/v` là ready tương ứng theo **mapping của từng test**, `e` = failure A, `i` = idle. Một ký tự `r` không phải một giá trị cố định giữa các ca; hãy dùng values map đi kèm test.

### 29.2. Đáp án O – query rỗng ngay từ đầu

```ts
it('O: query rỗng phát idle và không gọi API', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const query$ = hot('e----|', {
      e: '  ',
    });

    const unused$ = cold('--x|', {
      x: ['CAM-A'],
    });

    const result$ = latestSearch(query$, () => unused$);

    expectObservable(result$).toBe('i----|', {
      i: { tag: 'idle' },
    });

    expectSubscriptions(unused$.subscriptions)
      .toBe([]);
  });
});
```

Kết quả `idle` phát ở frame 0, outer complete ở frame 5. Không có GET được subscribe, vì branch empty trả `of(idle)`.

### 29.3. Đáp án P – lỗi ở outer làm stream kết thúc sớm

```ts
import {
  EMPTY,
  catchError,
  switchMap,
} from 'rxjs';

it('P: catchError ngoài switchMap có thể nuốt query B', () => {
  const scheduler = makeScheduler();

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const query$ = hot('a----b-------|', {
      a: 'camera',
      b: 'lens',
    });

    const a$ = cold<readonly string[]>(
      '--#',
      undefined,
      new Error('503'),
    );
    const b$ = cold('--y|', { y: ['LENS-B'] });

    const broken$ = query$.pipe(
      switchMap(query => query === 'camera' ? a$ : b$),
      catchError(() => EMPTY),
    );

    // Không có ready; outer complete ở frame 2 sau error A.
    expectObservable(broken$).toBe('--|');

    expectSubscriptions(a$.subscriptions)
      .toBe('^-!');

    // B frame 5 không còn subscriber vào outer.
    expectSubscriptions(b$.subscriptions)
      .toBe([]);
  });
});
```

Đây là test minh họa **anti-pattern**; nó không khẳng định mọi pipeline với `catchError` ngoài đều sai, mà cho thấy khi policy là “mỗi lỗi GET chỉ fail một lần tìm, nhưng vẫn tiếp tục nghe query mới”, catch ở outer rồi complete không đáp ứng contract.

### 29.4. Đáp án về lựa chọn operator

- Muốn chỉ nhận yêu cầu tìm kiếm mới nhất: `switchMap`.
- Muốn xử lý mọi lệnh ghi theo đúng thứ tự: `concatMap` với policy lỗi/cancel rõ ràng.
- Muốn các yêu cầu độc lập chạy song song: `mergeMap` và kết quả được gắn correlation key.
- Muốn bỏ click mới khi một submit đang pending: `exhaustMap`.
- Muốn hủy toàn pipeline khi component destroy: `takeUntilDestroyed` ở cuối chuỗi có higher-order mapping, hoặc cleanup tương đương được test.
- Muốn hủy GET ngay khi raw input thay đổi dù có debounce: cần cancel/invalidations từ raw input, không chỉ `switchMap` sau debounce.

### 29.5. Bảng lỗi và cách sửa

| Nếu assertion thất bại… | Khả năng cao | Điều chỉnh |
| --- | --- | --- |
| A unsub ở frame 9 thay vì 4 | `mergeMap` hoặc upstream shared retention | Dùng `switchMap`/xem refCount |
| B subscribe ở frame 7 thay vì 4 | `concatMap` queue | Chọn latest-only policy |
| B không subscribe | `exhaustMap` bỏ khi A active | Chọn flattening phù hợp |
| Failure A làm không có B | Outer catch complete | Catch ở request inner |
| Xóa query nhưng A còn active | Blank bị filter trước switchMap | Empty branch trong switchMap |
| Input trùng tạo GET lần hai | Thiếu semantic dedupe | `distinctUntilChanged` hoặc key compare |
| GET A chưa hủy ngay lúc raw B | `debounceTime` trì hoãn B | Cancel từ raw input nếu cần |
| Consumer destroy nhưng inner còn | Operator hủy đặt trước flattening | Đặt teardown downstream |
| DOM pass nhưng A không hủy | Guard stale output che resource leak | Thêm subscription test |
| Kết quả đúng nhưng query label sai | Map response với current query, không request query | Giữ key trong inner closure |

## 30. Checklist trước khi chấp nhận bài marble test

### 30.1. Hợp đồng nghiệp vụ

- [ ] Đã xác định rõ latest-only, queue, parallel hay drop-while-busy.
- [ ] Request key (query/workspace/session) được chụp tại thời điểm command.
- [ ] Đã xác định query rỗng phải idle/cancel hay vẫn gọi API.
- [ ] Đã xác định input trùng có cần GET mới hay được dedupe.
- [ ] Hai lần click “Tải lại” trùng payload không bị gộp nếu business cần cả hai.
- [ ] Có chính sách xử lý error, retry và loading state rõ.
- [ ] Có correlation/requestId guard ở state owner khi kết quả có thể tới từ các đường khác RxJS pipeline.
- [ ] Không dùng cancellation của GET để suy POST được rollback.
- [ ] Backend authorization được kiểm tra riêng nếu dữ liệu theo workspace/user.

### 30.2. Quy ước thời gian và TestScheduler

- [ ] Mỗi `it` tạo một `TestScheduler` mới.
- [ ] Dùng `TestScheduler.run` và Jasmine deep equality.
- [ ] Hiểu `-`, `|`, `#`, `^`, `!` và value aliases.
- [ ] Cold request delay tính từ **subscribe frame**, không phải frame tạo `cold`.
- [ ] Hot command events có lịch độc lập với thời điểm subscribe.
- [ ] Dùng value maps tường minh, không lẫn ký tự marble với domain data.
- [ ] Không nhầm subscription `!` với Observable error `#`.
- [ ] Biết completion của inner và completion của outer có thể khác frame.
- [ ] Không viết `|` trong subscription marble.
- [ ] Không dùng `setTimeout` thật khi nguồn thời gian đã được TestScheduler ảo hóa.
- [ ] Khi dùng group hoặc `time` syntax, đã tính đúng frames sau group.
- [ ] Không giả định TestScheduler tự điều khiển native Promise, browser paint hoặc Angular Signal effect stabilization.

### 30.3. Bằng chứng về hủy subscription

- [ ] `expectObservable` bao gồm loading/ready/failure/idle theo thứ tự.
- [ ] `expectSubscriptions(A)` ghi đúng mốc A unsubscribe khi B đến.
- [ ] `expectSubscriptions(B)` ghi đúng thời điểm subscribe và complete.
- [ ] Có test A sẽ phát **sau B** nếu không cancel.
- [ ] Có test lỗi A đến muộn không ảnh hưởng B đã trở thành query mới.
- [ ] Có test source query rỗng hủy A, không chỉ bỏ request mới.
- [ ] Có test normalized duplicate không tạo subscription thừa theo policy.
- [ ] Có test consumer unsubscribe độc lập với query B.
- [ ] Có test outer complete khác consumer unsubscribe.
- [ ] Có test notifier `takeUntil` và/hoặc `takeUntilDestroyed` ở vị trí đúng.
- [ ] Với higher-order stream, test cả inner chứ không chỉ outer.
- [ ] Có test response A đã hoàn tất trước B để không kết luận sai một event lịch sử.
- [ ] Nếu có `shareReplay`, đã xét upstream vs downstream subscriptions và refCount.

### 30.4. Thời gian, lỗi và operators

- [ ] `switchMap` được chọn vì latest-only, không theo thói quen.
- [ ] `concatMap` test đợi inner trước xong rồi mới subscribe inner sau.
- [ ] `mergeMap` test out-of-order results và guard nếu dùng.
- [ ] `exhaustMap` test command bị bỏ khi inner bận.
- [ ] `catchError` nằm ở đúng request-specific inner khi stream commands phải tiếp tục.
- [ ] Có test lỗi A rồi B thành công **cùng một pipeline**.
- [ ] HTTP error không bị biến nhầm thành success rỗng.
- [ ] `debounceTime` test chờ khoảng yên bằng virtual frames.
- [ ] Nếu cần cancel ngay khi raw input đổi, có một cancel source **trước debounce**.
- [ ] Retry/backoff có chính sách dừng và loại lỗi phù hợp.
- [ ] Không hardcode số emissions từ `toObservable(signal)` theo số setter calls.

### 30.5. Angular/NgRx integration

- [ ] Unit marble test độc lập với TestBed nếu chỉ kiểm tra RxJS core.
- [ ] TestBed xác minh facade/component provider scope.
- [ ] OnPush template đọc Signal hoặc `AsyncPipe` đúng owner.
- [ ] `HttpTestingController` xác nhận method/URL/query params.
- [ ] `TestRequest.cancelled` được assert khi B thay A hoặc component destroy.
- [ ] Không flush một request đã bị cancelled.
- [ ] `http.verify()` xác nhận không có outstanding requests bất ngờ.
- [ ] Component destroy hủy pending GET khi store/facade thuộc component scope.
- [ ] NgRx Effects có unit tests cho action/result order, reducer có stale request guard.
- [ ] SignalStore `rxMethod` có integration test riêng về patchState/lifecycle.
- [ ] DOM/`whenStable` không được dùng như bằng chứng duy nhất về RxJS cancellation.
- [ ] Các ca test không chia sẻ scheduler/fixture/Subject pending ngoài ý muốn.

## 31. Tổng kết và bản đồ chọn công cụ

| Cần xác minh | Công cụ thích hợp | Bằng chứng quan trọng |
| --- | --- | --- |
| A bị B hủy ở đúng thời điểm | `expectSubscriptions` | `^---!` cho A |
| Output chỉ có ready B khi A muộn | `expectObservable` | Không có ready A sau B |
| B thực sự bắt đầu ở frame 4 | Cold subscription log | `----^--!` |
| Một lỗi GET không giết commands | Inner `catchError` + marble | Failure A rồi ready B |
| Blank query cancel request cũ | Marble with idle branch | Idle và A unsubscribe |
| Dedupe sau normalize | `distinctUntilChanged` + subscriptions | Không có GET thứ hai cho input trùng |
| Consumer rời route | Explicit unsubscription hoặc `takeUntil` marble | Inner closed |
| Higher-order teardown | Two-inner/outer source marbles | Không còn inner sau destroy |
| Debounce delay | `debounceTime` + TestScheduler | Emission ở đúng frame |
| So sánh flattening operators | Cùng input/cold requests | Queue/parallel/drop/latest khác nhau |
| Angular HTTP thật | `HttpTestingController` | `cancelled` và đúng URL/params |
| Angular OnPush view | TestBed + Signal/AsyncPipe | DOM phản ánh kết quả mới |
| NgRx Effect + reducer | Marble Effect và state transition tests | Outcome/correlation đúng |
| Backend tenant isolation | Backend integration/security tests | Quyền và scope được kiểm soát |

**Bài học chính:** marble test không chỉ là cách “vẽ dòng thời gian cho đẹp”. Với bài toán tìm kiếm bất đồng bộ, phải kiểm chứng đồng thời **command đến lúc nào, output phát thứ tự nào, và inner subscription tồn tại trong khoảng nào**. `switchMap` chỉ thực sự đáp ứng latest-only khi GET A được unsubscribe đúng mốc B đến; `expectObservable` bảo vệ trạng thái người dùng thấy, còn `expectSubscriptions` bảo vệ việc hủy tài nguyên. `catchError` ở inner cho phép hồi phục sau lỗi, blank query phải đi qua cancellation boundary và debounce cần được kiểm tra với thời điểm phát thật sự của query đã ổn định. Kết hợp marble unit tests với TestBed, `HttpTestingController` và state/DOM tests, bạn có thể bảo vệ cả **thứ tự kết quả, hủy subscription, lifecycle và tính nhất quán UI** trong Angular/RxJS/NgRx.
