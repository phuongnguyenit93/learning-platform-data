# Đặt catchError làm luồng dài hạn kết thúc ngoài ý muốn

Một màn hình Angular dùng `FormControl.valueChanges` để tìm kiếm có thể hoạt động tốt cho đến khi API trả HTTP 500. Sau đó, người dùng gõ từ khóa khác nhưng không còn request nào được gửi, dù input vẫn thay đổi. Trong nhiều trường hợp, nguyên nhân không phải `FormControl`, không phải Change Detection và cũng không phải server: **`catchError` đã được đặt ngoài `switchMap`, khiến toàn bộ luồng sự kiện dài hạn kết thúc ngay sau khi trả về fallback**.

Đây là một anti-pattern khó nhận biết vì UI đôi khi vẫn hiển thị thông báo lỗi hợp lý và không còn exception trong console. Hàm `catchError` đã “bắt” được lỗi, nhưng **đã làm mất subscription lắng nghe các input tiếp theo**.

Bài thuộc chương **Mẫu và lỗi thường gặp** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, kết hợp đồng bộ/bất đồng bộ, kiểm soát subscriptions, hủy request cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm ở đây là hiểu chính xác **đặt `catchError` ở đâu, thay thế Observable nào, và luồng nào còn sống**; sau đó áp dụng vào tìm kiếm, gửi biểu mẫu, Router, ComponentStore, NgRx Effects và Signals/RxJS interop.

> Quy tắc trọng tâm: **Muốn một nguồn sự kiện dài hạn tiếp tục nhận lệnh sau khi một tác vụ HTTP thất bại, hãy bắt lỗi của tác vụ trong inner Observable, trước khi lỗi vượt qua flattening operator.** Điều này không có nghĩa mọi lỗi đều phải bị nuốt; lỗi lập trình hoặc lỗi nghiêm trọng vẫn cần được báo đúng cách.

## Mục tiêu học tập

Kết thúc bài, bạn có thể:

1. Mô tả hợp đồng của `catchError((error, caught) => replacement$)` và phân biệt **bắt lỗi** với **tiếp tục cùng subscription gốc**.
2. Giải thích vì sao `catchError(() => EMPTY)` ở cuối pipeline có thể làm `FormControl.valueChanges` ngừng được xử lý.
3. Giải thích vì sao `catchError(() => of(fallback))` ở outer phát fallback rồi **complete**, không tự lắng nghe input mới.
4. Phân biệt lỗi trong HTTP inner Observable với lỗi phát sinh trong `map`/`tap` ở các stage khác.
5. Phân tích thứ tự giữa `switchMap`, `concatMap`, `exhaustMap`, `mergeMap` và `catchError`.
6. Dùng inner `catchError` để chuyển một lỗi HTTP thành **giá trị hoặc action lỗi** mà không kết thúc outer stream.
7. Thiết kế state `idle/loading/ready/empty/error` theo ý nghĩa nghiệp vụ, không biến HTTP error thành “kết quả rỗng thành công”.
8. Dùng `retry` với giới hạn và điều kiện thích hợp trong inner để không retry cả nguồn sự kiện dài hạn.
9. Dùng `finalize`, `tap` và log subscription để xác định một pipeline **complete**, **error** hay bị **unsubscribe**.
10. Viết unit tests tái hiện bug “lần đầu lỗi, lần thứ hai không chạy”.
11. Viết test xác minh sau lỗi HTTP, input kế tiếp vẫn tạo HTTP request và được render.
12. Giải thích sự khác biệt giữa `catchError(() => caught)`, `retry` và cơ chế resubscribe của các thư viện.
13. Tránh hủy nhầm một lệnh ghi POST/PATCH bằng `switchMap` khi sửa lỗi ở inner.
14. Áp dụng nguyên tắc cho `ComponentStore.effect`, NgRx Effects, SignalStore `rxMethod`, `toSignal` và `rxResource` đúng phạm vi.
15. Xây checklist review và ma trận test cho các luồng sống theo vòng đời component/feature.

## 1. Triệu chứng điển hình: chỉ lỗi một lần rồi “im lặng”

Giả sử một màn hình tìm kiếm gắn với Reactive Forms:

~~~ts
import { FormControl } from '@angular/forms';
import {
  catchError,
  EMPTY,
  switchMap,
} from 'rxjs';

const searchControl = new FormControl('', {
  nonNullable: true,
});

searchControl.valueChanges.pipe(
  switchMap(term => api.search(term)),
  catchError(() => EMPTY),
).subscribe(items => {
  renderItems(items);
});
~~~

`api.search` và `renderItems` là các dependency giả định: điểm cần quan sát là **vị trí** của `catchError`.

Timeline:

~~~text
t0  user gõ "angular"
t1  valueChanges phát "angular"
t2  switchMap subscribe HTTP A
t3  HTTP A lỗi 500
t4  lỗi truyền ra ngoài switchMap
t5  catchError bắt lỗi, thay bằng EMPTY
t6  EMPTY complete -> output stream complete
t7  subscription tới valueChanges được teardown

t8  user gõ "rxjs"
t9  FormControl vẫn thay giá trị
t10 không còn observer trong pipeline này
t11 không có HTTP B
~~~

Không có chuyện `catchError` “tắt” `FormControl`. **Chỉ subscription đã đăng ký vào form qua pipeline này chấm dứt**. Một subscriber khác của `valueChanges` vẫn có thể hoạt động bình thường.

### 1.1. Vì sao lỗi bị che?

`catchError(() => EMPTY)` thay notification error bằng một Observable **complete ngay, không phát giá trị**. Error handler của final subscriber không được gọi. Nếu không theo dõi `complete/finalize`, người phát triển dễ tưởng pipeline vẫn còn sống.

### 1.2. Cách sửa trực tiếp

~~~ts
searchControl.valueChanges.pipe(
  switchMap(term =>
    api.search(term).pipe(
      catchError(error => {
        showSearchError(error);
        return EMPTY; // Chỉ kết thúc request inner hiện hành.
      }),
    ),
  ),
).subscribe(items => {
  renderItems(items);
});
~~~

`showSearchError` trong snippet là một callback minh họa. Ở kiến trúc thực tế, nên trả một **status/error value** để UI render, thay vì thay đổi state từ nhiều nơi không có policy rõ.

Điểm khác biệt: `catchError` nay nằm **bên trong Observable được `switchMap` tạo cho mỗi term**. Khi HTTP A lỗi, **inner A** hoàn tất sau khi recovery, nhưng **outer valueChanges** vẫn đang subscribed. Term B sau đó có thể tạo HTTP B.

### 1.3. Không nên dừng ở câu “bọc thêm pipe”

Cần biết:

- `catchError` bên ngoài xử lý lỗi của **toàn pipeline trước nó**.
- `catchError` bên trong xử lý lỗi của **tác vụ con được tạo cho một sự kiện**.
- `EMPTY`, `of(...)` hay `throwError(...)` là **Observable thay thế**; mỗi loại có semantics khác nhau.
- `switchMap` có thể hủy inner cũ do input mới **ngay cả khi không có lỗi**. Hủy không giống error.
- Luồng search sống đến khi component bị destroy, người dùng rời tính năng hoặc nguồn thật sự complete theo hợp đồng.

## 2. Mô hình hai tầng: outer source và inner task

Trong ứng dụng Angular, rất nhiều pipeline có hình dạng:

~~~mermaid
flowchart LR
  A["Outer: form / clicks / route / Actions"] --> B["switchMap / concatMap / exhaustMap / mergeMap"]
  B --> C["Inner: HttpClient / Promise / SDK"]
  C --> D["Result hoặc lỗi"]
  D --> E["State / UI / action"]
~~~

Ví dụ:

~~~ts
const result$ = commands$.pipe(
  switchMap(command => http.get(buildUrl(command))),
);
~~~

- **Outer** = `commands$`, nguồn sự kiện sống lâu.
- **Inner** = Observable HTTP cho từng command, thường sống ngắn.
- **Flattening operator** = `switchMap`, nơi quyết định công việc cũ và mới tương tác ra sao.
- **Consumer** = `subscribe`, `AsyncPipe`, `toSignal`, NgRx Effect hoặc Store method.

Khi một **inner** phát `error` và không có handler trong inner, error đi qua flattening operator ra **output**. Output báo error thì subscription ở downstream kết thúc; operator unsubscribe khỏi outer, không còn xử lý command tiếp theo.

### 2.1. Outer có thể là nguồn hot không bao giờ tự complete

~~~ts
import { Subject } from 'rxjs';

const commands$ = new Subject<string>();
~~~

`commands$` còn sống sau khi output pipeline chết. Bạn có thể gọi `commands$.next('rxjs')` nhưng subscription đã chấm dứt **không nhận được event**. Chính sự khác nhau giữa “source tồn tại” và “consumer còn subscription” là chìa khóa chẩn đoán.

### 2.2. `catchError` là ranh giới thay Observable

~~~ts
import { catchError, of } from 'rxjs';

const recovered$ = source$.pipe(
  catchError(error => of({ kind: 'error' as const })),
);
~~~

Khi upstream `source$` error:

1. `catchError` nhận error.
2. Nó **unsubscribe/tear down upstream bị lỗi**.
3. Nó **subscribe vào Observable thay thế** do callback trả.
4. Observable thay thế phát value(s)/complete/error theo hợp đồng riêng.
5. Nếu replacement complete, output của `catchError` cũng complete, trừ khi có tổ chức khác làm việc tiếp ở tầng khác.

Đây không phải `try/catch` bao một vòng lặp vô hạn; không có cơ chế “nhảy về chỗ cũ rồi tiếp tục nghe source” tự động.

### 2.3. `catchError` đặt trước flattening cũng có ngữ nghĩa khác

~~~ts
const result$ = commands$.pipe(
  catchError(() => EMPTY),
  switchMap(command => api.search(command)),
);
~~~

Handler này bắt error của `commands$` **trước** `switchMap`; nó **không bắt lỗi** phát sinh từ `api.search` ở operator phía sau. Đặt operator sớm hơn không phải một phương pháp sửa tổng quát.

### 2.4. Khi nào outer handler là có chủ đích?

Nếu nguồn *phải dừng* khi bị lỗi — ví dụ một quá trình import một lần, kết nối bị đánh dấu không thể phục hồi, hoặc một fatal programmer error cần làm feature thất bại — outer `catchError` có thể dùng để trả state cuối rồi complete. Anti-pattern ở đây xảy ra khi **nguồn lâu dài đáng ra phải tiếp tục** nhưng lại vô tình kết thúc.

## 3. `EMPTY`, `of(...)`, `throwError(...)` và `NEVER` khác nhau thế nào?

Bốn Observable thay thế không thể dùng tùy tiện:

| Replacement | Notifications | Hành vi sau lỗi của outer pipeline |
| --- | --- | --- |
| `EMPTY` | Complete ngay, không `next` | Output complete; mất subscription outer |
| `of(fallback)` | `next(fallback)` rồi complete | Có thể hiển thị fallback, nhưng outer vẫn kết thúc |
| `throwError(() => error)` | Báo error mới | Final subscriber error; output kết thúc |
| `NEVER` | Không `next/error/complete` | Output treo, nhưng upstream cũ đã bị thay/unsubscribed |
| `caught` | Resubscribe vào nguồn đầu vào của `catchError` | Có thể nghe lại nguồn, nhưng mang rủi ro loop/resubscribe |

### 3.1. `EMPTY` hữu ích cho một inner task

~~~ts
switchMap(command =>
  api.execute(command).pipe(
    catchError(() => EMPTY),
  ),
);
~~~

Điều này có nghĩa: “tác vụ con thất bại; bỏ kết quả của nó và chờ event khác”. Nhưng nếu UI đã đặt `loading=true`, chỉ trả `EMPTY` **không tự tắt loading**. Cần cập nhật error state hoặc dùng `finalize` có guard identity.

### 3.2. `of([])` có thể tạo “thành công rỗng” giả

~~~ts
switchMap(term =>
  api.search(term).pipe(
    catchError(() => of([])),
  ),
);
~~~

Luồng outer còn sống, nhưng UI nhận `[]` cả khi server thực sự trả danh sách rỗng **và** khi HTTP lỗi. Nếu nghiệp vụ cần phân biệt, trả union `{kind:'ready',items:[]}` và `{kind:'error'}`.

### 3.3. `throwError` không giữ outer sống một cách kỳ diệu

~~~ts
switchMap(term =>
  api.search(term).pipe(
    catchError(error => throwError(() => error)),
  ),
);
~~~

Lỗi vẫn truyền qua `switchMap` ra outer và giết subscription nếu không có một handler khác phù hợp. Rethrow có ích khi muốn propagation có chủ đích, không phải cách sửa lỗi “input sau không chạy”.

### 3.4. `NEVER` ở outer làm giao diện treo

~~~ts
commands$.pipe(
  switchMap(command => api.search(command)),
  catchError(() => NEVER),
);
~~~

Sau lỗi, output không complete nhưng cũng **không còn nghe `commands$` như trước** vì handler đã thay upstream bị lỗi bằng `NEVER`. “Subscription còn open” không đồng nghĩa “feature còn xử lý input”. Tránh dùng `NEVER` để che lỗi.

### 3.5. `caught` resubscribe không giống inner error recovery

~~~ts
const output$ = commands$.pipe(
  switchMap(command => api.search(command)),
  catchError((error, caught) => caught),
);
~~~

Sau lỗi, `catchError` subscribe lại **đầu vào của chính nó**. Với hot Subject, emissions đã mất trong khoảng không đăng ký **không được replay** mặc định; với cold stream, side effects có thể bị tạo lại. Nếu lỗi lặp ngay trong lúc subscribe, cấu trúc này có thể tạo **vòng retry vô hạn, tốn CPU/stack hoặc flood request**. Chỉ dùng khi có thiết kế resubscribe, backoff, giới hạn và lifecycle rõ. Đối với search, bắt lỗi bên trong từng HTTP inner dễ đọc và an toàn hơn.

## 4. Nhìn bằng timeline: cùng lỗi HTTP, khác vị trí handler

Giả định hai người dùng gõ A rồi B, HTTP A trả 503, HTTP B lẽ ra trả 200.

### 4.1. Handler bên ngoài `switchMap` — sai cho search dài hạn

~~~text
FormControl:     --A---------B----------->
Outer pipeline:  --subscribe---[error]|
HTTP A:          ----subscribe--#503
catchError:                   EMPTY|
HTTP B:                                  (không được tạo)
UI:            loading -> [có thể đứng yên]
~~~

B không thể đi tiếp vì outer subscription đã kết thúc.

### 4.2. Handler trong HTTP inner — đúng theo policy latest-only

~~~text
FormControl:     --A---------B----------->
Outer pipeline:  --subscribe--------------------(vẫn nghe)
HTTP A:          ----subscribe--#503
inner A:                       catch->of(error)|
HTTP B:                         ----subscribe--200|
UI:            loading -> error -> loading -> ready
~~~

Lỗi A được chuyển thành outcome **của A**, không thành terminal notification của nguồn input.

### 4.3. Nếu B đến trước khi A lỗi?

Với `switchMap`, B sẽ unsubscribe inner A. Nếu A bị hủy trước khi phát error thì inner `catchError` không cần chạy cho A, và `finalize` sẽ thấy teardown do unsubscribe. Không nên viết test mong A error callback chạy sau khi đã bị hủy bởi B; browser/server có thể xử lý A theo cơ chế riêng.

### 4.4. Khi user đổi route?

Nếu route component còn đúng lifecycle, outer có thể sống tới khi `takeUntilDestroyed` phát tín hiệu destroy. Sau destroy, sự kiện tiếp không phải “được phục hồi” vì chính sách là dừng. Điều quan trọng là **lỗi HTTP không được phá lifetime sớm hơn owner**.

## 5. Tái hiện bug với `Subject`, không cần Angular

Đây là test đơn giản nhất để chứng minh sự khác biệt trước khi xem UI.

~~~ts
import {
  Subject,
  EMPTY,
  catchError,
  of,
  switchMap,
  throwError,
} from 'rxjs';

describe('catchError ngoài switchMap', () => {
  it('sau lần lỗi, không xử lý command tiếp theo', () => {
    const commands = new Subject<string>();
    const values: string[] = [];
    let completeCount = 0;
    const called: string[] = [];

    const run = (value: string) => {
      called.push(value);

      return value === 'A'
        ? throwError(() => new Error('503'))
        : of('result-' + value);
    };

    commands.pipe(
      switchMap(run),
      catchError(() => EMPTY),
    ).subscribe({
      next: value => values.push(value),
      complete: () => completeCount++,
    });

    commands.next('A');
    commands.next('B');

    expect(called).toEqual(['A']);
    expect(values).toEqual([]);
    expect(completeCount).toBe(1);
  });
});
~~~

### 5.1. Test nói chính xác điều gì?

- Source `commands` phát cả A và B theo thứ tự.
- Handler `run` chỉ được gọi cho A.
- Lỗi A được bắt, replacement `EMPTY` complete.
- Đường subscription xử lý commands đã mất, vì thế B không được đưa vào `run`.
- `completeCount===1` là output completion, **không** chứng minh Subject bị complete.

### 5.2. Nếu thay `EMPTY` bằng `of('fallback')`?

~~~ts
commands.pipe(
  switchMap(run),
  catchError(() => of('fallback')),
).subscribe({
  next: value => values.push(value),
  complete: () => completeCount++,
});
~~~

Sau A lỗi, `values===['fallback']`, `completeCount===1`; B vẫn không được xử lý. Một fallback có hiển thị được **không chứng minh** luồng dài hạn tiếp tục hoạt động.

## 6. Viết lại unit test để chứng minh luồng còn sống

~~~ts
describe('catchError trong HTTP inner', () => {
  it('A lỗi rồi B vẫn chạy bình thường', () => {
    const commands = new Subject<string>();
    const values: string[] = [];
    const called: string[] = [];
    let completeCount = 0;

    const run = (value: string) => {
      called.push(value);

      return value === 'A'
        ? throwError(() => new Error('503'))
        : of('result-' + value);
    };

    const subscription = commands.pipe(
      switchMap(value =>
        run(value).pipe(
          catchError(() => of('error-' + value)),
        ),
      ),
    ).subscribe({
      next: value => values.push(value),
      complete: () => completeCount++,
    });

    commands.next('A');
    commands.next('B');

    expect(called).toEqual(['A', 'B']);
    expect(values).toEqual([
      'error-A',
      'result-B',
    ]);
    expect(completeCount).toBe(0);
    expect(subscription.closed).toBeFalse();

    subscription.unsubscribe();
    expect(subscription.closed).toBeTrue();
  });
});
~~~

### 6.1. Vì sao kiểm tra `subscription.closed`?

Chỉ kiểm tra kết quả B có thể đủ cho bug chính. `subscription.closed===false` trước teardown còn cho thấy output pipeline vẫn đang nghe input sau error. Trong test đầy đủ nên unsubscribe/destroy ở cuối để không để nguồn dài hạn còn sống ngoài test.

### 6.2. Nếu A lỗi rồi gửi C cũng lỗi?

Mỗi inner có `catchError` riêng. Hai lỗi HTTP liên tiếp tạo hai error outcomes nhưng không tự phá outer; lệnh D thành công vẫn có thể chạy. Đó là case quan trọng cho retry/backoff UI.

### 6.3. Đừng chỉ kiểm tra lần đầu

Test một pipeline với HTTP thành công lần đầu **không phân biệt được** đặt `catchError` trong hay ngoài. Cần chuỗi **lỗi → input mới → thành công** để có regression test phát hiện đúng bug.

## 7. Phân biệt loại lỗi trước khi chọn catch boundary

| Nguồn lỗi | Ví dụ | Nơi nên xử lý |
| --- | --- | --- |
| HTTP inner | 500, timeout, mất mạng | Trong HTTP inner; tạo error outcome |
| Parse/validation response trong inner | Response không đúng schema | Trong inner cùng tác vụ; phân loại error |
| `map` trên outer input | Hàm normalize ném do bug | Xem lại code; xử lý input invalid có chủ đích |
| `tap` logging ném exception | Sink lỗi | Bảo vệ sink; không dùng catch HTTP để che |
| Subject phát lỗi terminal | `commands$.error(...)` | Phải tái tạo/đổi nguồn có policy; inner catch không chặn |
| NgRx Effect mapping outcome ném | Type/payload bug | Bắt/chẩn đoán đúng stage; không nuốt mọi lỗi |
| User hủy request | `switchMap` unsubscribe | Không phải error; theo dõi `finalize` |
| Component destroy | `takeUntilDestroyed` | Teardown đúng owner; không retry sau destroy |

### 7.1. Lỗi không thuộc HTTP inner không được handler inner bắt

~~~ts
commands$.pipe(
  map(command => parseCommand(command)), // Có thể throw.
  switchMap(command =>
    api.search(command).pipe(
      catchError(() => of({ kind: 'error' as const })),
    ),
  ),
);
~~~

Nếu `parseCommand` ném trước `switchMap`, lỗi đã phát sinh **ở ngoài** HTTP inner. Handler inner không xử lý lỗi này. Bạn phải:

- Sửa bug hoặc validate input ở nguồn.
- Di chuyển parse vào **per-command inner** nếu đó là lỗi dữ liệu dự kiến và muốn request kế tiếp còn hoạt động.
- Dùng error boundary riêng cho luồng input nếu nguồn có contract recoverable.

### 7.2. Đưa normalization có thể lỗi vào boundary mỗi event

~~~ts
commands$.pipe(
  switchMap(raw =>
    defer(() => of(parseCommand(raw))).pipe(
      switchMap(command => api.search(command)),
      catchError(error => of({
        kind: 'error' as const,
        message: toSafeMessage(error),
      })),
    ),
  ),
);
~~~

Trong snippet, `parseCommand` và `toSafeMessage` là functions nghiệp vụ được định nghĩa ở nơi tích hợp. `defer` làm parse chạy **khi inner được subscribe**, nên error nằm trong boundary để catch. Tuy nhiên, đừng biến mọi programmer error thành thông báo “lỗi mạng” cho người dùng: phân loại dựa trên error type/domain.

### 7.3. Đừng “nuốt tất cả lỗi” chỉ để giữ stream

Nếu log/telemetry tự phát sinh lỗi, sửa logger thay vì để `catchError(() => EMPTY)` che một bug lập trình nghiêm trọng. Nếu JSON schema sai, UI cần error category phù hợp thay vì hiển thị danh sách rỗng thành công.

## 8. Chọn flattening operator không thay nguyên tắc error boundary

Lỗi inner không được xử lý có thể phá output của **bất kỳ** higher-order mapping operator nào:

| Operator | Concurrency policy | Khi inner error không catch |
| --- | --- | --- |
| `switchMap` | Lượt mới thay inner cũ | Output error, không nhận lượt tiếp |
| `concatMap` | Xếp hàng tuần tự | Output error, hàng đợi bị bỏ |
| `exhaustMap` | Bỏ input mới khi đang bận | Output error, không nhận lượt sau |
| `mergeMap` | Chạy nhiều inner song song | Output error; inner khác có thể bị unsubscribe |

Sửa vị trí `catchError` không tự chứng minh flattening operator bạn chọn đã phù hợp nghiệp vụ. Search GET latest-only, Save PATCH không hủy tùy tiện, Submit có thể single-flight, Bulk tasks có thể cần queue hoặc parallel theo ID.

### 8.1. `concatMap` cho hàng đợi lệnh cần xử lý mọi lần

~~~ts
saveCommands$.pipe(
  concatMap(command =>
    api.save(command).pipe(
      map(result => ({
        kind: 'saved' as const,
        result,
      })),
      catchError(error => of({
        kind: 'save-error' as const,
        commandId: command.id,
        message: safeError(error),
      })),
    ),
  ),
);
~~~

Nếu command A lỗi, inner A trả error outcome rồi complete; `concatMap` mới có thể tiến tới command B. Nếu catch ở **ngoài concatMap**, pipeline có thể kết thúc và queue bị bỏ.

### 8.2. `exhaustMap` cho Submit không nhận click trùng lúc pending

~~~ts
submitClicks$.pipe(
  exhaustMap(payload =>
    api.submit(payload).pipe(
      map(response => ({
        kind: 'success' as const,
        response,
      })),
      catchError(error => of({
        kind: 'error' as const,
        category: classifyError(error),
      })),
    ),
  ),
);
~~~

Khi inner đang pending, `exhaustMap` bỏ clicks tiếp; khi HTTP lỗi đã được recovery và inner complete, click **mới sau đó** được phép mở một inner mới. Không dùng handler outer khiến form vĩnh viễn mất khả năng Submit sau lỗi đầu.

### 8.3. `mergeMap` với tác vụ độc lập

~~~ts
deleteCommands$.pipe(
  mergeMap(command =>
    api.delete(command.id).pipe(
      map(() => ({
        kind: 'deleted' as const,
        id: command.id,
      })),
      catchError(error => of({
        kind: 'delete-error' as const,
        id: command.id,
        message: safeError(error),
      })),
    ),
  ),
);
~~~

Một delete A lỗi không nên phá pending delete B. Nhưng concurrent deletion có thể yêu cầu giới hạn concurrency, keyed duplicate guard, backend idempotency hoặc version. Inner catch bảo vệ vòng đời outer, không giải quyết mọi concurrency bug.

### 8.4. `switchMap` đúng với GET tìm kiếm

~~~ts
query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map(items => ({
        kind: 'ready' as const,
        query,
        items,
      })),
      catchError(error => of({
        kind: 'error' as const,
        query,
        message: safeError(error),
      })),
    ),
  ),
);
~~~

Response của A bị hủy khi query B được nhận; khi A lỗi trước B, error outcome của A phát mà outer vẫn tiếp tục. Nếu cần tránh request trước debounce, đặt pipeline debounce đúng theo yêu cầu hủy — trình bày ở mục sau.


## 9. Debounce và vị trí `catchError` là hai quyết định độc lập

Một đoạn code có thể đặt `catchError` đúng bên trong HTTP nhưng vẫn tạo cảm giác “B không hủy A ngay”, vì `debounceTime` nằm sai chỗ với yêu cầu UX.

### 9.1. Debounce trước `switchMap`

~~~ts
searchTerms$.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(term =>
    api.search(term).pipe(
      catchError(() => of({ kind: 'error' as const })),
    ),
  ),
);
~~~

Nếu GET A đã pending, user gõ B:

~~~text
t0: GET A đang pending
t1: user gõ B -> debounceTime chờ 300 ms
t2: trong 300 ms, A vẫn còn subscription
t3: B đi qua debounce -> switchMap mới unsubscribe A
~~~

Đoạn này **không sai** nếu yêu cầu chỉ là “hủy A khi B thực sự được nhận làm query”. Nhưng nếu giao diện đòi “ngay khi user gõ B, ngừng công việc của A”, nó chưa đáp ứng.

### 9.2. Đặt `switchMap` nhận raw input trước timer

~~~ts
searchTerms$.pipe(
  switchMap(term =>
    timer(300).pipe(
      switchMap(() =>
        api.search(term).pipe(
          catchError(() => of({
            kind: 'error' as const,
          })),
        ),
      ),
    ),
  ),
);
~~~

Khi B đến outer `switchMap`, nó unsubscribe toàn bộ inner A ngay, kể cả HTTP đang pending hoặc timer đang chờ. Sau đó inner B mới chờ 300 ms.

### 9.3. `distinctUntilChanged` và Refresh

Nếu đưa mọi command vào một chuỗi query string rồi dùng `distinctUntilChanged()`, hai lần bấm Refresh với cùng query có thể bị bỏ. Tốt hơn phân biệt:

~~~ts
type SearchAction =
  | { kind: 'typed'; term: string }
  | { kind: 'refresh'; term: string };
~~~

- `typed` có thể debounce và dedup theo normalized term.
- `refresh` là event mới có chủ đích, thường phải thực hiện kể cả term không đổi.
- `retry` có thể là command riêng hoặc tái dùng refresh với semantics rõ.

`catchError` vẫn phải ở trong tác vụ HTTP của từng command. Debounce/dedupe xử lý **sự kiện nào sinh request**, còn error handler xử lý **request lỗi thì outer còn sống hay không**.

### 9.4. Không cần một `distinctUntilChanged` toàn cục để giữ outer sống

Một số ứng dụng “sửa” bug bằng cách bỏ `distinctUntilChanged`. Nếu vấn đề thật là outer đã complete do `catchError`, bỏ dedupe **không cứu được subscription đã chết**. Hãy kiểm tra `complete`, `finalize` và có request mới sau lỗi trước khi đổi operator khác.

## 10. Thiết kế trạng thái lỗi đúng semantics

Một fallback `[]` chỉ hợp lệ khi nghiệp vụ chủ đích coi lỗi như kết quả rỗng (thường rất hiếm ở truy vấn hiển thị). Với tìm kiếm, ta cần phân biệt:

| State | Ý nghĩa | UI phù hợp |
| --- | --- | --- |
| `idle` | Chưa có query hợp lệ | Hướng dẫn nhập từ khóa |
| `debouncing` | User vừa nhập; chờ ổn định | Chờ ngắn, tránh spinner dày đặc |
| `loading` | HTTP đã bắt đầu | Loading/skeleton |
| `ready` với items | HTTP thành công và có dữ liệu | Danh sách |
| `ready` với `[]` | HTTP thành công nhưng không có kết quả | Empty state |
| `error` | HTTP thất bại | Thông báo và nút Retry |

### 10.1. Sử dụng discriminated union

~~~ts
export interface Listing {
  readonly id: string;
  readonly title: string;
  readonly monthlyRent: number;
}

export type SearchViewState =
  | {
      readonly phase: 'idle';
      readonly query: '';
      readonly items: readonly [];
      readonly requestId: null;
    }
  | {
      readonly phase: 'debouncing' | 'loading';
      readonly query: string;
      readonly items: readonly Listing[];
      readonly requestId: number;
    }
  | {
      readonly phase: 'ready';
      readonly query: string;
      readonly items: readonly Listing[];
      readonly requestId: number;
    }
  | {
      readonly phase: 'error';
      readonly query: string;
      readonly items: readonly Listing[];
      readonly requestId: number;
      readonly category: 'network' | 'unknown';
    };
~~~

Ở đây `items` vẫn giữ danh sách lần tải thành công trước khi HTTP lỗi; component có thể chọn ẩn hoặc hiển thị rõ dữ liệu cũ. **Không hiển thị danh sách cũ như kết quả hiện hành** nếu không kèm nhãn stale.

### 10.2. Outcome khác state

~~~ts
export type SearchOutcome =
  | {
      readonly kind: 'success';
      readonly requestId: number;
      readonly items: readonly Listing[];
    }
  | {
      readonly kind: 'failure';
      readonly requestId: number;
      readonly category: 'network' | 'unknown';
    };
~~~

HTTP inner biến response/lỗi thành một **outcome value**. Sau đó owner cập nhật state bằng một transition nhất quán và có thể kiểm tra `requestId`.

### 10.3. Outcome error không phải terminal Observable error

~~~ts
of({
  kind: 'failure',
  requestId: 1,
  category: 'network',
});
~~~

đây là Observable **phát một object có ý nghĩa lỗi**, rồi complete bình thường. Subscriber không đi vào callback `error` vì lỗi HTTP đã được xử lý tại boundary. Điều này **không che lỗi** nếu UI thực sự dùng `kind:'failure'` để trình bày.

### 10.4. Vì sao giữ `requestId`?

Nếu về sau thêm một nguồn callback khác hoặc cùng resource được điều phối bởi nhiều thao tác, `requestId` giúp guard outcome lỗi thời. Tuy nhiên, `switchMap` đã unsubscribe inner cũ theo policy; guard bổ sung là lớp phòng vệ khi đường xử lý phức tạp. Nó không tự giải quyết server version conflict hay cache invalidation.

## 11. Ví dụ Angular hoàn chỉnh: search state owner có catch trong HTTP inner

Giả định endpoint học tập:

~~~http
GET /api/listings?q=studio

[
  { "id": "p1", "title": "Căn hộ studio", "monthlyRent": 8500000 }
]
~~~

Đây là endpoint và dữ liệu **minh họa**, không phản ánh listing hay giá thuê thực. Mục tiêu là quan sát flow error→retry→ready trong cùng store instance.

### 11.1. Định nghĩa input command

~~~ts
// search-intent.ts
export type SearchIntent =
  | {
      readonly kind: 'typed';
      readonly query: string;
      readonly requestId: number;
    }
  | {
      readonly kind: 'refresh';
      readonly query: string;
      readonly requestId: number;
    };
~~~

### 11.2. State service với private WritableSignal

~~~ts
// listing-search.state.ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl } from '@angular/forms';
import {
  EMPTY,
  Subject,
  catchError,
  map,
  of,
  switchMap,
  tap,
  timer,
} from 'rxjs';

import {
  Listing,
  SearchOutcome,
  SearchViewState,
} from './search.models';
import { SearchIntent } from './search-intent';

@Injectable()
export class ListingSearchState {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly input = new Subject<SearchIntent>();
  private nextRequestId = 0;
  private connectedToForm = false;

  private readonly _view = signal<SearchViewState>({
    phase: 'idle',
    query: '',
    items: [],
    requestId: null,
  });

  readonly view = this._view.asReadonly();
  readonly phase = computed(() => this.view().phase);
  readonly items = computed(() => this.view().items);

  constructor() {
    this.input.pipe(
      switchMap(intent => {
        // Mỗi intent mới unsubscribe inner cũ ngay.
        if (!intent.query) {
          this._view.set({
            phase: 'idle',
            query: '',
            items: [],
            requestId: null,
          });

          return EMPTY;
        }

        if (intent.kind === 'typed') {
          this._view.update(state => ({
            ...state,
            phase: 'debouncing',
            query: intent.query,
            requestId: intent.requestId,
          }));
        }

        const delay$ =
          intent.kind === 'typed' ? timer(250) : of(0);

        return delay$.pipe(
          switchMap(() => {
            this._view.update(state => ({
              ...state,
              phase: 'loading',
              query: intent.query,
              requestId: intent.requestId,
            }));

            return this.http.get<readonly Listing[]>(
              '/api/listings',
              {
                params: {
                  q: intent.query,
                },
              },
            ).pipe(
              map((items): SearchOutcome => ({
                kind: 'success',
                requestId: intent.requestId,
                items,
              })),

              // QUAN TRỌNG: catchError ở HTTP inner,
              // trong switchMap của từng intent.
              catchError((error: unknown) =>
                of<SearchOutcome>({
                  kind: 'failure',
                  requestId: intent.requestId,
                  category:
                    error instanceof HttpErrorResponse &&
                    error.status === 0
                      ? 'network'
                      : 'unknown',
                }),
              ),
            );
          }),

          tap(outcome => {
            const previous = this._view();

            // Bảo vệ khi nhiều đường async cùng tồn tại.
            if (
              previous.requestId !== outcome.requestId ||
              previous.phase !== 'loading'
            ) {
              return;
            }

            if (outcome.kind === 'success') {
              this._view.set({
                phase: 'ready',
                query: previous.query,
                requestId: outcome.requestId,
                // Snapshot response cho boundary state.
                items: outcome.items.map(item => ({ ...item })),
              });
            } else {
              this._view.set({
                phase: 'error',
                query: previous.query,
                items: previous.items,
                requestId: outcome.requestId,
                category: outcome.category,
              });
            }
          }),
        );
      }),

      // Subscription của state owner dừng khi owner destroy.
      takeUntilDestroyed(this.destroyRef),
    ).subscribe();
  }

  connect(control: FormControl<string>): void {
    if (this.connectedToForm) {
      return;
    }

    this.connectedToForm = true;

    control.valueChanges.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(value => this.search(value));
  }

  search(rawQuery: string): void {
    this.dispatch('typed', rawQuery);
  }

  refresh(rawQuery: string): void {
    this.dispatch('refresh', rawQuery);
  }

  private dispatch(
    kind: SearchIntent['kind'],
    rawQuery: string,
  ): void {
    const query = rawQuery.trim().toLowerCase();

    this.input.next({
      kind,
      query,
      requestId: ++this.nextRequestId,
    });
  }
}
~~~

Đọc theo thứ tự:

1. `search()`/`refresh()` phát `SearchIntent` vào Subject dài hạn.
2. Outer `switchMap` nhận **mỗi** intent.
3. Intent mới unsubscribe timer/HTTP cũ ngay.
4. Input `typed` chờ 250 ms; Refresh không chờ.
5. HTTP Observable phát kết quả hoặc lỗi.
6. **`catchError` đặt trong chính HTTP Observable** và trả `SearchOutcome.failure`.
7. `tap` cập nhật một Signal state object thành `ready` hoặc `error`.
8. Outer subscription vẫn sống; request sau tiếp tục hoạt động.
9. Khi `DestroyRef` của service bị destroy, subscription dừng theo owner.

### 11.3. Vì sao `catchError` không nằm sau `takeUntilDestroyed`?

Sai cho yêu cầu của ví dụ:

~~~ts
this.input.pipe(
  switchMap(intent => this.http.get('/api/listings')),
  takeUntilDestroyed(this.destroyRef),
  catchError(() => EMPTY),
).subscribe();
~~~

Handler outer thay cả stream bằng `EMPTY` ngay khi HTTP lỗi. Nó không có cơ chế gắn lỗi với một intent và không còn nghe các commands khác.

### 11.4. Có nhất thiết dùng `tap` để ghi state không?

Không. Có thể để Observable phát state VM và component dùng `AsyncPipe`/`toSignal`, hoặc dùng ComponentStore/NgRx reducer. Trong ví dụ, `tap` là ranh giới state owner; test kiểm tra nó **không làm chết outer** và commit theo request ID. Tính đúng nghiệp vụ quan trọng hơn việc chọn một cách lưu state duy nhất.

### 11.5. Một lỗi dễ bỏ sót: cleanup A đặt loading false

Nếu thêm:

~~~ts
finalize(() => this._view.update(state => ({
  ...state,
  phase: 'idle',
})));
~~~

vào mỗi HTTP inner, A có thể finalize khi B vừa đến và ghi đè state của B. Snippet trên **không tự reset state trong finalize**. Khi cần cleanup theo operation, luôn kiểm tra `requestId` hiện hành và chọn transition được phép.

### 11.6. Duplicate input và refresh cùng query

Demo cố tình **không dedup tất cả typed commands**. Nếu người dùng hoặc FormControl phát cùng normalized query hai lần, nó có thể tải lại; đó là policy đơn giản để thấy từng event. Production có thể dedup typed commands theo query nhưng phải giữ Refresh là event độc lập và test lại timing/cancellation. Không chỉ thêm `distinctUntilChanged()` cho cả action union mà không xét nghĩa của Refresh.

### 11.7. `EMPTY` ở nhánh query rỗng là an toàn vì ở trong outer projection

~~~ts
switchMap(intent => {
  if (!intent.query) {
    return EMPTY;
  }

  return requestFor(intent);
});
~~~

`EMPTY` ở đây chỉ **hoàn tất inner dành cho một intent rỗng**. Outer Subject vẫn sống; input mới sau query rỗng vẫn được xử lý. Nó khác hoàn toàn `catchError(() => EMPTY)` **ngoài `switchMap`**.

## 12. Angular component: lỗi được hiển thị và Retry vẫn hoạt động

~~~ts
// listing-search.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  OnInit,
} from '@angular/core';
import {
  FormControl,
  ReactiveFormsModule,
} from '@angular/forms';
import { ListingSearchState } from './listing-search.state';

@Component({
  selector: 'app-listing-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  providers: [ListingSearchState],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <label for="query">Từ khóa căn hộ</label>

      <input
        id="query"
        [formControl]="query"
      />

      <button
        type="button"
        (click)="retry()"
      >
        Làm mới / Thử lại
      </button>

      @switch (state.phase()) {
        @case ('idle') {
          <p data-testid="idle">
            Nhập từ khóa để tìm kiếm.
          </p>
        }
        @case ('debouncing') {
          <p data-testid="debouncing">
            Đang nhận từ khóa...
          </p>
        }
        @case ('loading') {
          <p data-testid="loading" role="status">
            Đang tải dữ liệu...
          </p>
        }
        @case ('error') {
          <p data-testid="error" role="alert">
            Không tải được dữ liệu.
            Bấm Làm mới / Thử lại.
          </p>
        }
        @case ('ready') {
          @if (state.items().length === 0) {
            <p data-testid="empty">
              Không có kết quả phù hợp.
            </p>
          } @else {
            <ul data-testid="items">
              @for (
                item of state.items();
                track item.id
              ) {
                <li>{{ item.title }}</li>
              }
            </ul>
          }
        }
      }
    </section>
  `,
})
export class ListingSearchComponent implements OnInit {
  readonly state = inject(ListingSearchState);
  readonly query = new FormControl('', {
    nonNullable: true,
  });

  ngOnInit(): void {
    this.state.connect(this.query);
  }

  retry(): void {
    this.state.refresh(this.query.value);
  }
}
~~~

### 12.1. Tại sao lỗi hiển thị mà FormControl vẫn còn?

`catchError` trong HTTP inner đã chuyển HTTP error thành outcome value. `ListingSearchState` commit `phase:'error'`, component render thông báo. Outer `input` vẫn subscribed, vì vậy người dùng có thể gõ term khác hoặc bấm Retry.

### 12.2. Vì sao provider ở component?

State và subscription thuộc vòng đời của màn hình. Khi component thực sự destroy, `DestroyRef` dọn connection với form và HTTP. Nếu provide state ở root, cần explicit policy teardown khi rời màn hình hoặc chuyển user; không giả định route change tự destroy root store.

### 12.3. Không subscribe HTTP thủ công trong template handler

Tránh:

~~~ts
retry(): void {
  this.api.search(this.query.value).subscribe(...);
}
~~~

nếu toàn bộ search đã có một pipeline chính. Tạo HTTP ở cả `retry()` và effect có thể làm hai nguồn kết quả đua nhau ghi state. `retry()` chỉ phát command `refresh` vào cùng state owner để giữ policy latest-only và inner error handling thống nhất.

### 12.4. Phân biệt error với empty

Trong template, `phase:'error'` không render `empty`. Khi server trả `[]` thành công, `phase:'ready'` và length 0 mới render “Không có kết quả”. Điều này tránh biến lỗi hạ tầng thành dữ liệu kinh doanh sai.


## 13. TestBed cho HTTP: một framework test thực sự phát hiện sai vị trí

Các unit tests `Subject` đã chứng minh RxJS semantics. Với Angular, dùng `HttpTestingController` để kiểm soát chính xác khi request lỗi, khi request tiếp theo được tạo và khi request cũ bị hủy.

### 13.1. Setup được dùng trong các test

~~~ts
// listing-search.state.spec.ts
import { FormControl } from '@angular/forms';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';

import { ListingSearchState } from './listing-search.state';

function setupSearch() {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      ListingSearchState,
    ],
  });

  const state = TestBed.inject(ListingSearchState);
  const http = TestBed.inject(HttpTestingController);

  return { state, http };
}

function expectGet(
  http: HttpTestingController,
  term: string,
) {
  return http.expectOne(request =>
    request.method === 'GET' &&
    request.url === '/api/listings' &&
    request.params.get('q') === term,
  );
}
~~~

### 13.2. Bắt đầu ở idle và chưa có HTTP

~~~ts
it('initial state idle, không auto-fetch', () => {
  const { state, http } = setupSearch();

  expect(state.view()).toEqual({
    phase: 'idle',
    query: '',
    items: [],
    requestId: null,
  });

  http.expectNone(req => req.url === '/api/listings');
  http.verify();
});
~~~

Nếu constructor vô tình gọi API và có subscription, `expectNone` sẽ phát hiện. Điều đó không trực tiếp liên quan lỗi catch, nhưng bảo vệ baseline để các test sau có ý nghĩa.

## 14. Test cho debounce + ready thành công

~~~ts
it('typed tạo HTTP sau 250ms, nhận ready', fakeAsync(() => {
  const { state, http } = setupSearch();

  state.search('  Studio  ');

  expect(state.view().query).toBe('studio');
  expect(state.phase()).toBe('debouncing');

  tick(249);

  http.expectNone(req => req.url === '/api/listings');

  tick(1);

  expect(state.phase()).toBe('loading');

  const request = expectGet(http, 'studio');

  request.flush([
    {
      id: 'p1',
      title: 'Studio A',
      monthlyRent: 8_500_000,
    },
  ]);

  expect(state.phase()).toBe('ready');
  expect(state.items().map(item => item.id))
    .toEqual(['p1']);

  http.verify();
}));
~~~

Giá trị 250 ms là giả định của ví dụ, không phải con số “tốt nhất” cho mọi input. `tick` kiểm tra timer policy; nó **không đo network latency**.

### 14.1. Test query rỗng hủy pending GET

~~~ts
it('query rỗng hủy HTTP và về idle', () => {
  const { state, http } = setupSearch();

  state.refresh('studio');

  const pending = expectGet(http, 'studio');

  expect(state.phase()).toBe('loading');

  state.search('   ');

  expect(pending.cancelled).toBeTrue();
  expect(state.view()).toEqual({
    phase: 'idle',
    query: '',
    items: [],
    requestId: null,
  });

  http.verify({ ignoreCancelled: true });
});
~~~

`pending.cancelled===true` chỉ chứng minh subscription HttpClient client đã bị hủy; không nói server đã ngừng nhận hay xử lý request.

### 14.2. Test Refresh không chờ debounce

~~~ts
it('refresh cùng query lập tức tạo HTTP', () => {
  const { state, http } = setupSearch();

  state.refresh('studio');

  const first = expectGet(http, 'studio');
  first.flush([]);

  expect(state.phase()).toBe('ready');
  expect(state.items()).toEqual([]);

  state.refresh('studio');

  // Vẫn gửi GET thứ hai dù cùng query.
  const second = expectGet(http, 'studio');
  second.flush([
    {
      id: 'p2',
      title: 'Studio B',
      monthlyRent: 9_000_000,
    },
  ]);

  expect(state.phase()).toBe('ready');
  expect(state.items()[0].id).toBe('p2');

  http.verify();
});
~~~

Nếu đẩy cả `typed` và `refresh` qua `distinctUntilChanged` chỉ theo query, test này rất dễ fail — đó là lý do command semantics và value state phải được phân biệt.

## 15. Regression test cốt lõi: lỗi HTTP rồi input sau vẫn chạy

~~~ts
it('HTTP lỗi rồi user gõ từ khóa mới vẫn gửi GET', fakeAsync(() => {
  const { state, http } = setupSearch();

  state.search('studio');
  tick(250);

  const requestA = expectGet(http, 'studio');

  requestA.flush(
    { message: 'Unavailable' },
    {
      status: 503,
      statusText: 'Service Unavailable',
    },
  );

  expect(state.phase()).toBe('error');
  expect(state.items()).toEqual([]);

  // Cùng một instance state service, không tạo lại.
  state.search('one bedroom');

  expect(state.phase()).toBe('debouncing');

  tick(250);

  const requestB = expectGet(http, 'one bedroom');

  requestB.flush([
    {
      id: 'p3',
      title: 'Một phòng ngủ',
      monthlyRent: 10_000_000,
    },
  ]);

  expect(state.phase()).toBe('ready');
  expect(state.view().query).toBe('one bedroom');
  expect(state.items().map(item => item.id))
    .toEqual(['p3']);

  http.verify();
}));
~~~

Đây là test **quan trọng nhất cho chủ đề**. Nếu thay inner `catchError` bằng handler nằm ngoài `switchMap` và trả `EMPTY`, sau A lỗi outer pipeline complete, câu lệnh `state.search('one bedroom')` phát vào Subject không còn subscriber; không tạo GET B.

### 15.1. Lỗi rồi Retry cùng query phải được

~~~ts
it('HTTP lỗi rồi Refresh cùng query có thể phục hồi', () => {
  const { state, http } = setupSearch();

  state.refresh('studio');

  expectGet(http, 'studio').flush(
    { message: 'Server error' },
    {
      status: 500,
      statusText: 'Internal Server Error',
    },
  );

  expect(state.phase()).toBe('error');

  state.refresh('studio');

  expectGet(http, 'studio').flush([]);

  expect(state.phase()).toBe('ready');
  expect(state.items()).toEqual([]);

  http.verify();
});
~~~

Ở bước cuối, kết quả rỗng là **ready thành công**, không phải error. Nếu dùng `catchError(() => of([]))` mà không có status union, UI sẽ khó phân biệt hai trường hợp.

### 15.2. Hai lần lỗi liên tiếp rồi lần ba thành công

~~~ts
it('nhiều lỗi không giết pipeline dài hạn', () => {
  const { state, http } = setupSearch();

  for (const status of [500, 503]) {
    state.refresh('studio');

    expectGet(http, 'studio').flush(
      { message: 'Temporary failure' },
      {
        status,
        statusText: 'Unavailable',
      },
    );

    expect(state.phase()).toBe('error');
  }

  state.refresh('studio');

  expectGet(http, 'studio').flush([
    {
      id: 'p4',
      title: 'Studio recovered',
      monthlyRent: 7_000_000,
    },
  ]);

  expect(state.phase()).toBe('ready');
  expect(state.items().length).toBe(1);
  http.verify();
});
~~~

Nếu test chỉ có một lỗi rồi kết thúc, một implementation sử dụng outer catch có thể trông như “đã xử lý lỗi thành công”. Thử lỗi→lỗi→success phát hiện subscription bị kết thúc sau bất kỳ lỗi nào.

## 16. Test cancellation độc lập với error handling

Một request bị hủy do input mới không nên hiện “lỗi HTTP” của request cũ.

~~~ts
it('B hủy GET A ngay, rồi B có kết quả đúng', fakeAsync(() => {
  const { state, http } = setupSearch();

  // Refresh A bắt đầu ngay.
  state.refresh('studio');

  const requestA = expectGet(http, 'studio');

  // User gõ B; ngay lúc này chưa gửi GET B vì debounce.
  state.search('one bedroom');

  expect(requestA.cancelled).toBeTrue();
  expect(state.phase()).toBe('debouncing');

  http.expectNone(req => req.url === '/api/listings');

  tick(250);

  const requestB = expectGet(http, 'one bedroom');

  requestB.flush([
    {
      id: 'p5',
      title: 'Căn hộ B',
      monthlyRent: 11_000_000,
    },
  ]);

  expect(state.phase()).toBe('ready');
  expect(state.view().query).toBe('one bedroom');
  expect(state.items().map(item => item.id))
    .toEqual(['p5']);

  http.verify({ ignoreCancelled: true });
}));
~~~

### 16.1. Vì sao không chờ `requestA.flush(error)` sau khi B đến?

Đối với một HTTP request đã bị `switchMap` unsubscribe, `HttpTestingController` có thể đánh dấu cancelled và không còn observer nhận outcome. Cố tình flush một response cho request đã hủy không chứng minh outcome sẽ ghi vào state. Test cancellation nên xác minh `cancelled` và outcome B, không giả lập một hành vi vi phạm semantics của subscription.

### 16.2. Khi muốn test stale action từ nguồn thứ ba

Nếu app còn websocket/cache callback dispatch outcome riêng, test reducer hoặc state owner guard `requestId` bằng cách đưa action cũ vào **đường outcome công khai được thiết kế cho test**. Không nên ép private HTTP handler hoặc dùng `as any` để sửa Signal private nếu không cần.

### 16.3. Error callback không được gắn vào unsubscribe

~~~ts
source$.pipe(
  tap({
    error: () => console.info('error'),
  }),
  finalize(() => console.info('finalize')),
);
~~~

`finalize` chạy khi unsubscribe nhưng `tap.error` không. Đừng đặt `setError()` vào `finalize` vô điều kiện; nó có thể hiện false error khi user chỉ đổi từ khóa.

## 17. Test lỗi ngoài `switchMap` ngay với HttpTestingController

Một test tái hiện anti-pattern ở tầng Angular để reviewer thấy **chính request tiếp theo bị mất**:

~~~ts
import {
  EMPTY,
  catchError,
  switchMap,
} from 'rxjs';
import {
  HttpClient,
  provideHttpClient,
} from '@angular/common/http';

it('outer catchError làm mất yêu cầu sau lỗi', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const httpClient = TestBed.inject(HttpClient);
  const http = TestBed.inject(HttpTestingController);
  const control = new FormControl('', {
    nonNullable: true,
  });

  const subscription = control.valueChanges.pipe(
    switchMap(term =>
      httpClient.get('/api/listings', {
        params: { q: term },
      }),
    ),
    catchError(() => EMPTY),
  ).subscribe();

  control.setValue('A');

  expectGet(http, 'A').flush(
    'fail',
    {
      status: 503,
      statusText: 'Service Unavailable',
    },
  );

  expect(subscription.closed).toBeTrue();

  control.setValue('B');

  http.expectNone(req =>
    req.url === '/api/listings' &&
    req.params.get('q') === 'B',
  );

  http.verify();
});
~~~

Test này **được cố ý viết cho code sai**, để tái hiện sự cố. Khi sửa ứng dụng, thay pipeline bằng inner catch và đổi assertions: subscription phải còn mở, HTTP B phải tồn tại.

### 17.1. So sánh trong một bảng

| Tiêu chí sau HTTP A lỗi | Outer `catchError(() => EMPTY)` | Inner `catchError(() => EMPTY)` |
| --- | --- | --- |
| HTTP A error đi vào đâu? | Outer handler | Inner handler của A |
| Inner A kết thúc? | Có | Có |
| Outer input subscription còn? | Không | Có |
| `FormControl` bản thân bị destroy? | Không | Không |
| Gõ B gửi HTTP mới? | Không | Có |
| Có thông báo lỗi UI? | Không tự có | Không tự có nếu dùng `EMPTY` |
| `finalize` outer đã chạy? | Có thể, khi output complete | Chưa nếu outer còn sống |
| `finalize` của A đã chạy? | Có | Có |

### 17.2. Tại sao nhìn `subscription.closed` vẫn chưa đủ?

Một subscription có thể còn mở nhưng bị “kẹt” ở `NEVER` hoặc pipeline không nhận commands do operator/filter. Test tốt luôn kết hợp **trạng thái subscription**, **số HTTP thực tạo** và **outcome sau lỗi**.

## 18. Kiểm thử component DOM sau lỗi và Retry

Trong component thật, test giá trị state không đủ để bảo đảm UI thông báo lỗi và sau đó trở về kết quả bình thường.

~~~ts
// listing-search.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import {
  ListingSearchComponent,
} from './listing-search.component';

it('lỗi rồi bấm Retry render empty thành công', async () => {
  TestBed.configureTestingModule({
    imports: [ListingSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(
    ListingSearchComponent,
  );

  fixture.detectChanges();
  await fixture.whenStable();

  const http = TestBed.inject(HttpTestingController);
  const root = fixture.nativeElement as HTMLElement;

  // Nút Retry dùng form value hiện tại.
  fixture.componentInstance.query.setValue('studio', {
    emitEvent: false,
  });
  fixture.componentInstance.retry();

  http.expectOne(req =>
    req.url === '/api/listings' &&
    req.params.get('q') === 'studio',
  ).flush('fail', {
    status: 500,
    statusText: 'Server Error',
  });

  await fixture.whenStable();

  expect(root.querySelector('[data-testid="error"]'))
    .not.toBeNull();

  fixture.componentInstance.retry();

  http.expectOne(req =>
    req.url === '/api/listings' &&
    req.params.get('q') === 'studio',
  ).flush([]);

  await fixture.whenStable();

  expect(root.querySelector('[data-testid="error"]'))
    .toBeNull();

  expect(root.querySelector('[data-testid="empty"]'))
    .not.toBeNull();

  http.verify();
  fixture.destroy();
});
~~~

### 18.1. Vì sao test không cần `fakeAsync` ở đây?

Nút Retry phát `refresh` nên HTTP được tạo ngay, không qua timer 250 ms. `await fixture.whenStable()` dùng để đợi Angular ổn định thay đổi DOM do Signal. Nếu test typed debounce, dùng `fakeAsync/tick` hoặc scheduler chuyên dụng một cách nhất quán, tránh trộn `fakeAsync` và `await` khi chưa kiểm soát microtasks.

### 18.2. Đọc Signal đồng bộ khác assert DOM

Sau `request.flush`, `state.phase()` có thể trả `'error'` ngay. DOM của `OnPush` có lịch render riêng; test nên đợi fixture ổn định hoặc gọi `detectChanges` có chủ đích theo phiên bản Angular/test environment.

### 18.3. Cùng service instance qua hai lần Retry

Test ở mục 18 **không recreate fixture** giữa lỗi và retry. Đây là điều kiện quan trọng: nếu mỗi lần tạo component/store mới, một pipeline đã chết có thể bị che vì instance mới có subscription mới.

## 19. Error handling với `startWith` và `shareReplay`

Một pattern UI phổ biến là Observable VM:

~~~ts
const vm$ = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map(items => ({
        phase: 'ready' as const,
        items,
      })),
      catchError(() => of({
        phase: 'error' as const,
        items: [] as readonly Listing[],
      })),
      startWith({
        phase: 'loading' as const,
        items: [] as readonly Listing[],
      }),
    ),
  ),
  shareReplay({
    bufferSize: 1,
    refCount: true,
  }),
);
~~~

### 19.1. Tại sao `catchError` vẫn phải ở inner?

`shareReplay` chia sẻ/replay output theo cấu hình; nó **không cứu được** nguồn sự kiện dài hạn đã complete do outer `catchError` trả `EMPTY` hoặc `of(fallback)`. Multicast không thay đổi nghĩa của error replacement.

### 19.2. Khi `startWith` nằm trong inner

Mỗi query tạo một inner có `startWith(loading)`, nên UI có loading theo từng yêu cầu. Error inner trả `error` và complete; outer tiếp tục cho query tiếp. Nhưng nếu cần giữ stale results, VM này không giữ chúng — phải thay contract state.

### 19.3. Khi catch ở ngoài `shareReplay`

~~~ts
const shared$ = query$.pipe(
  switchMap(query => api.search(query)),
  shareReplay({
    bufferSize: 1,
    refCount: true,
  }),
  catchError(() => of([])),
);
~~~

Handler ở cuối thay **downstream output** sau error; nó không tự bảo đảm source tiếp tục nhận query sau đó. `shareReplay` có các chính sách reset/subscription riêng và mỗi consumer có thể thấy ngữ nghĩa khác theo vị trí catch. Đừng dùng việc một subscriber mới tự tạo stream mới sau lỗi như bằng chứng rằng **subscriber cũ** vẫn đang hoạt động.

### 19.4. `refCount` và ngữ nghĩa teardown

`shareReplay({bufferSize:1,refCount:true})` có thể unsubscribe upstream khi subscriber count về 0 trước khi source complete. `refCount:false` có thể giữ HTTP upstream dù view không còn subscriber. Lỗi catch đặt sai và vấn đề lifetime share là **hai chủ đề khác nhau**; cần test riêng để không sửa nhầm.

## 20. Khi nào dùng `finalize` để dọn state và khi nào không?

`finalize` chạy khi Observable complete, error hoặc unsubscribe. Vì vậy nó phù hợp cho **cleanup tài nguyên theo operation** nhưng không phải chỗ duy nhất để quyết định “HTTP đã thành công”.

~~~ts
api.search(query).pipe(
  tap(() => {
    // Quan sát dữ liệu có về, chưa chắc state được commit.
  }),
  catchError(error => {
    // Chuyển error thành outcome.
    return of({ kind: 'error' as const });
  }),
  finalize(() => {
    // Cleanup của inner, chạy cả khi bị switchMap hủy.
  }),
);
~~~

### 20.1. Cleanup cần guard theo request

~~~ts
finalize(() => {
  if (this.activeRequestId() === requestId) {
    this.loading.set(false);
  }
});
~~~

Đây là snippet mô tả policy nếu service có `activeRequestId()` và `loading` private. Cần xem xét thứ tự `switchMap` teardown: input B có thể đến, inner A finalize trước khi state của B được commit. Một **status union per operation** hoặc cập nhật atomically theo command thường dễ giữ nhất quán hơn việc mọi inner tự set một boolean loading.

### 20.2. Không coi unsubscribe là lỗi

~~~ts
finalize(() => this.status.set('error'));
~~~

là anti-pattern: người dùng gõ B làm A bị cancel, finalize A hiển thị lỗi dù request B chưa hề thất bại. Error state phải đến từ một **error outcome**; unsubscribe là một lifecycle event khác.

### 20.3. Không đồng nhất HTTP client abort với server rollback

Đối với POST/PATCH, `switchMap` có thể unsubscribe client nhưng backend đã nhận và xử lý. Dù inner catch có đúng, business correctness của write command cần version/idempotency và policy xác nhận riêng.


## 21. `retry` ở ngoài không nhất thiết retry HTTP hiện hành

Một workaround thường gặp:

~~~ts
const results$ = searchTerms$.pipe(
  switchMap(term => api.search(term)),
  retry({ count: 2 }),
);
~~~

Khi HTTP A lỗi, `retry` này **resubscribe toàn bộ pipeline**, bao gồm `searchTerms$`. Với hot `FormControl.valueChanges` hay `Subject`, event A đã phát thường không được replay; nó không thực sự retry HTTP A theo cách người dùng kỳ vọng. Với cold source như `of('A')`, resubscribe có thể chạy lại mọi lệnh trong source — nguy hiểm khi nguồn chứa write commands.

### 21.1. Đúng hơn: retry trong HTTP inner

~~~ts
searchTerms$.pipe(
  switchMap(term =>
    api.search(term).pipe(
      retry({
        count: 2,
        delay: (_error, retryCount) =>
          timer(retryCount * 500),
      }),
      map(items => ({
        kind: 'ready' as const,
        term,
        items,
      })),
      catchError(error => of({
        kind: 'error' as const,
        term,
        message: safeError(error),
      })),
    ),
  ),
);
~~~

Giờ mỗi term có HTTP inner và retry riêng. Query mới khiến `switchMap` unsubscribe HTTP/timer retry cũ. Khi hết giới hạn retry, inner phát typed error outcome rồi hoàn tất; outer input vẫn nghe sự kiện tiếp.

### 21.2. Retry chỉ với lỗi có khả năng phục hồi

| Lỗi | Chính sách cần xét |
| --- | --- |
| Network tạm thời, 502/503 | Có thể retry GET idempotent với backoff |
| 429 | Tuân thủ quota/`Retry-After` |
| 400 | Sửa input thay vì retry y nguyên |
| 401/403 | Xử lý quyền, tránh retry vô hạn |
| 404 | Hiển thị not found theo domain |
| POST/PATCH không idempotent | Cần idempotency key hoặc server contract |

`retry({count:2})` chỉ là ví dụ. Không tự áp dụng với mọi lệnh ghi.

### 21.3. Đúng thứ tự `retry` và `catchError`

~~~ts
api.get().pipe(
  retry({ count: 2 }),
  catchError(() => of({ kind: 'error' })),
);
~~~

cho phép retry trước, rồi mới tạo error outcome. Ngược lại:

~~~ts
api.get().pipe(
  catchError(() => of({ kind: 'error' })),
  retry({ count: 2 }),
);
~~~

sẽ không retry lỗi HTTP đã được chuyển thành một giá trị bình thường.

### 21.4. Test retry không dùng sleep thực

Dùng `fakeAsync/tick` hoặc `TestScheduler` để chứng minh HTTP đầu lỗi, retry chưa xuất hiện trước timer, request tiếp theo xuất hiện sau timer và hủy được retry khi input mới tới.

## 22. NgRx Effects: outer `catchError` làm nguồn Actions có thể ngừng được xử lý

NgRx Effects nghe nguồn `Actions` dài hạn. Khi HTTP A lỗi rồi handler ngoài `switchMap` trả một failure action và complete, Effect có thể không còn nghe `Load Requested` B.

### 22.1. Anti-pattern trong Effect

~~~ts
readonly load$ = createEffect(() =>
  this.actions$.pipe(
    ofType(ListingActions.loadRequested),
    switchMap(action =>
      this.http.get<readonly Listing[]>(
        '/api/listings',
        { params: { q: action.term } },
      ).pipe(
        map(items => ListingActions.loadSucceeded({
          items,
          requestId: action.requestId,
        })),
      ),
    ),

    // SAI: catch nằm ngoài switchMap.
    catchError(() =>
      of(ListingActions.loadFailed({
        requestId: -1,
        message: 'Không tải được',
      })),
    ),
  ),
);
~~~

Đoạn này minh họa cấu trúc với các action creators được định nghĩa ở mục 22.3. Giá trị `requestId:-1` là placeholder cố ý cho thấy outer catch **đã mất ngữ cảnh action hiện hành**; ngoài vấn đề luồng complete, nó còn làm việc xử lý outcome theo request ID thiếu chính xác. `this.actions$` và `this.http` được inject trong Effect thực tế.

~~~text
dispatch A -> GET A lỗi
         -> outer catchError phát loadFailed rồi complete
dispatch B -> Effect Observable có thể không còn subscription
~~~

### 22.2. NgRx global error handler không thay thế inner catch

NgRx Effects có thể cấu hình cơ chế xử lý **unhandled error** và resubscribe trong giới hạn. Nhưng `catchError` đã trả `of(failureAction)` rồi complete bình thường không tạo unhandled error để framework xử lý. Không dựa vào cơ chế đó để giải quyết lỗi HTTP dự kiến; ngay cả khi resubscribe cũng có rủi ro bỏ lỡ actions hoặc chạy lại tác vụ.

### 22.3. Cách đúng với NgRx action creators

~~~ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createActionGroup, props } from '@ngrx/store';
import { catchError, map, of, switchMap } from 'rxjs';

interface Listing {
  readonly id: string;
  readonly title: string;
}

const ListingActions = createActionGroup({
  source: 'Listing Search',
  events: {
    'Load Requested': props<{
      term: string;
      requestId: number;
    }>(),
    'Load Succeeded': props<{
      items: readonly Listing[];
      requestId: number;
    }>(),
    'Load Failed': props<{
      requestId: number;
      message: string;
    }>(),
  },
});

@Injectable()
class ListingEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ListingActions.loadRequested),
      switchMap(action =>
        this.http.get<readonly Listing[]>(
          '/api/listings',
          { params: { q: action.term } },
        ).pipe(
          map(items =>
            ListingActions.loadSucceeded({
              items,
              requestId: action.requestId,
            }),
          ),
          // ĐÚNG: mỗi HTTP có handler lỗi riêng.
          catchError(() =>
            of(ListingActions.loadFailed({
              requestId: action.requestId,
              message: 'Không thể tải dữ liệu',
            })),
          ),
        ),
      ),
    ),
  );
}
~~~

### 22.4. Bằng chứng test Effect cần có

Một action A sinh `loadFailed` là chưa đủ. Cần phát action B **trên cùng Effect instance sau A đã lỗi** và assert Effect vẫn gửi HTTP B/phát `loadSucceeded`. Nếu dùng `provideMockActions` hoặc `TestScheduler`, nguồn actions phải có vòng đời dài đủ để phát hai commands.

### 22.5. Failure action khác ready rỗng

`loadFailed` làm reducer chuyển state `error`; `loadSucceeded({items:[]})` là HTTP thành công với 0 kết quả. Đừng chuyển 500 thành mảng rỗng thành công chỉ để giữ Effect không error.

### 22.6. Concurrency vẫn phải đúng nghiệp vụ

`switchMap` phù hợp GET latest-only. Save/Delete có thể chọn `exhaustMap`, `concatMap`, `mergeMap` và keyed guard. Inner catch bảo vệ subscription, không làm server write idempotent.

## 23. ComponentStore `effect` và `tapResponse`

ComponentStore effect nhận stream input theo vòng đời của store:

~~~ts
// Snippet bên trong một ComponentStore<State> có API và state.
readonly load = this.effect<string>(query$ =>
  query$.pipe(
    switchMap(query =>
      this.api.search(query).pipe(
        tapResponse({
          next: items => {
            this.patchState({
              items,
              phase: 'ready',
            });
          },
          error: () => {
            this.patchState({
              phase: 'error',
            });
          },
        }),
      ),
    ),
  ),
);
~~~

`tapResponse` từ `@ngrx/operators` trong NgRx hiện đại giúp xử lý `next/error` của **một tác vụ**. Đặt nó trong Observable HTTP inner, không ở ngoài `switchMap`.

### 23.1. Lỗi phải có state transition

Nếu trước đó store đã ghi `phase:'loading'`, chỉ trả `EMPTY` mà không cập nhật state có thể khiến spinner treo. Error handler nên ghi `phase:'error'` hoặc một state union có thể Retry.

### 23.2. Không nested `subscribe()` trong `tap`

~~~ts
// Anti-pattern:
readonly load = this.effect<string>(query$ =>
  query$.pipe(
    tap(query => {
      this.api.search(query).subscribe(items =>
        this.patchState({ items }),
      );
    }),
  ),
);
~~~

HTTP đã thoát khỏi flattening/lifetime pipeline: `switchMap` không thể cancel HTTP nested, catch của outer cũng không bắt lỗi của subscription độc lập. Trả HTTP Observable về operator chain.

### 23.3. Test trên cùng store instance

Gọi trigger A, cho HTTP A lỗi, gọi trigger B, cho HTTP B thành công rồi assert state/selector. Trigger `this.load('angular')` không phải Promise trả kết quả HTTP; hãy đọc state output.


## 24. SignalStore `rxMethod`: đổi state library không tự sửa sai error boundary

NgRx SignalStore cung cấp `rxMethod` để xử lý input bằng RxJS và cập nhật state qua `patchState`.

~~~ts
import { inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withMethods,
  withState,
} from '@ngrx/signals';
import {
  rxMethod,
} from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { pipe, switchMap, tap } from 'rxjs';

interface SearchState {
  readonly phase: 'idle' | 'loading' | 'ready' | 'error';
  readonly items: readonly Listing[];
}

export const ListingSignalStore = signalStore(
  withState<SearchState>({
    phase: 'idle',
    items: [],
  }),

  withMethods((store, api = inject(ListingApi)) => ({
    load: rxMethod<string>(
      pipe(
        tap(() => patchState(store, {
          phase: 'loading',
        })),

        switchMap(query =>
          api.search(query).pipe(
            tapResponse({
              next: items => {
                patchState(store, {
                  phase: 'ready',
                  items,
                });
              },
              error: () => {
                patchState(store, {
                  phase: 'error',
                });
              },
            }),
          ),
        ),
      ),
    ),
  })),
);
~~~

`ListingApi` là service minh họa có `search(query): Observable<readonly Listing[]>`, cần implement/inject trong app. Snippet tập trung vào **vị trí xử lý lỗi**, không cung cấp full HTTP adapter.

### 24.1. Điều gì vẫn có thể sai?

Nếu thay `tapResponse` inner bằng một outer `catchError(() => EMPTY)` của toàn `rxMethod`, lỗi request A vẫn có thể phá subscription đang nhận các inputs tiếp. `rxMethod` có reactive pipeline, không miễn nhiễm với quy tắc RxJS.

### 24.2. Vòng đời Store khác vòng đời HTTP

SignalStore có thể được provide trong feature, component hoặc root. `rxMethod` sống theo injection/owner scope của nó. Inner error recovery giữ **pipeline còn sống trong owner**, nhưng không có nghĩa phải giữ nó qua logout, destroy hoặc route change. Lifecycle teardown vẫn cần đúng.

### 24.3. Loading state và `finalize`

Đặt `tap(patchState(loading))` trước `switchMap` thường chạy khi input mới đến; nếu `finalize` của inner A tự ghi idle, nó có thể ghi đè loading B. Dùng request identity guard hoặc một state union được điều phối ở outer command boundary.

### 24.4. Không lấy `rxMethod` thay cho business cache

Một error không kết thúc stream là điều kiện cần, không phải toàn bộ caching policy. Retry, cache key, TTL, invalidation, pagination và dữ liệu nhiều user cần thiết kế riêng.

## 25. Router params: một HTTP lỗi không được làm route stream “chết”

Khi cùng một component điều hướng từ `/listing/1` tới `/listing/2`, `ActivatedRoute.paramMap` có thể phát nhiều lần trong vòng đời component.

~~~ts
this.route.paramMap.pipe(
  map(params => params.get('id')),
  filter((id): id is string => id !== null),

  switchMap(id =>
    this.api.getListing(id).pipe(
      map(listing => ({
        kind: 'ready' as const,
        id,
        listing,
      })),
      catchError(() => of({
        kind: 'error' as const,
        id,
      })),
    ),
  ),

  takeUntilDestroyed(this.destroyRef),
).subscribe(result => this.applyResult(result));
~~~

### 25.1. Nếu catch nằm ngoài?

HTTP ID 1 lỗi, outer pipeline chuyển sang `EMPTY`/`of(error)` rồi complete. User chuyển sang ID 2 nhưng stream này không còn subscribe paramMap; URL đổi mà panel có thể giữ lỗi/placeholder của ID 1.

### 25.2. Route ID không hợp lệ

`params.get('id')===null` trong snippet được filter bỏ. Nếu nghiệp vụ cần hiển thị `missing-id` và vẫn nhận route kế tiếp, model kết quả rõ ràng thay vì ném exception ở `map` ngoài inner rồi dùng outer catch để che.

### 25.3. Router reuse và teardown

Navigation đổi ID có thể tái sử dụng component. Vì vậy stream paramMap cần sống qua các ID; nhưng khi owner thực sự destroy, `takeUntilDestroyed` dọn subscription. “Sống sau HTTP error” không đồng nghĩa “sống mãi mãi”.

## 26. `toSignal`: convert sang Signal không hồi sinh Observable đã complete

~~~ts
import { toSignal } from '@angular/core/rxjs-interop';

readonly vm = toSignal(this.vm$, {
  initialValue: { kind: 'idle' as const },
});
~~~

`toSignal` subscribe Observable khi conversion được tạo trong injection context phù hợp. Đọc `vm()` nhiều lần là đọc giá trị mới nhất, không tự tạo lại một HTTP subscription cho mỗi lần đọc.

### 26.1. Nếu `vm$` đã có outer catch sai?

`this.vm$` có thể phát một fallback rồi complete sau HTTP error. Signal giữ giá trị cuối và không nhận cập nhật từ các query kế tiếp, vì **nguồn input đã không còn được subscribe**. Conversion sang Signal không thay đổi semantics này.

### 26.2. Nếu Observable phát error chưa xử lý?

Theo API/phiên bản, `toSignal` có thể phản ánh lỗi khi Signal được đọc hoặc xử lý theo options. Đừng mặc định “đã có Signal thì lỗi tự phục hồi”. Cần error outcome có kiểu rõ trong per-command HTTP inner.

### 26.3. `toObservable` không phải event bus

`toObservable(querySignal)` phản ánh các giá trị Signal theo lịch stabilization; nó có thể gộp các lần `set` liên tiếp. Refresh cùng query không nên phụ thuộc vào việc gọi `querySignal.set(querySignal())` để kích hoạt lại request. Dùng event/command stream riêng nếu cần xử lý mỗi lần click.

### 26.4. Đừng tạo lại conversion để vá subscription đã chết

Tạo `toSignal(http$)` mới trong getter hoặc mỗi lần render có nguy cơ gây nhiều HTTP subscriptions, lỗi injection context và vòng đời rối. Sửa đúng **pipeline gốc**, không dựng lại owner sau mỗi lỗi để giấu bug.

## 27. `rxResource`: xác định ai sở hữu error status

Một resource Angular có thể tạo Observable loader mới khi params thay đổi:

~~~ts
// Minh họa ý tưởng; chữ ký phụ thuộc Angular version.
readonly listingResource = rxResource({
  params: () => ({
    id: this.selectedId(),
  }),

  stream: ({ params }) =>
    this.api.getListing(params.id),
});
~~~

Đừng sao chép máy móc `catchError(() => EMPTY)` vào stream: resource có thể không nhận giá trị để chuyển sang trạng thái thành công, còn cơ chế xử lý error/status do resource đảm nhiệm theo phiên bản.

### 27.1. Hai policy cần chọn rõ

- **Để resource sở hữu lỗi:** cho lỗi loader đi tới API quản lý error của resource, UI đọc status/error phù hợp.
- **Dùng typed value outcome:** map HTTP error thành `{kind:'error'}` cho params generation hiện hành, đảm bảo resource nhận đúng value type.

Cả hai phải giữ lifecycle params/reload đúng contract; không tự khẳng định resource “chạy mãi” khi loader throw.

### 27.2. Hủy loader cũ không rollback server

Đổi params có thể unsubscribe loader cũ. Đó là subscription cancellation phía client, không phải server rollback. Resource phù hợp chủ yếu với read; write cần command và confirmation policy.

## 28. Lỗi trong `map` hoặc `tap`: inner catch không phải “bắt mọi lỗi”

### 28.1. Parse response nằm trong inner

~~~ts
switchMap(query =>
  api.getRaw(query).pipe(
    map(raw => parseListingResponse(raw)),
    catchError(error => of({
      kind: 'error' as const,
      category: classifyError(error),
    })),
  ),
);
~~~

Lỗi HTTP và lỗi parse đều nằm trong boundary, nên có thể được chuyển thành error outcome. Nhưng hãy **phân loại đúng** network vs schema; đừng báo “không có kết quả” khi parser gặp dữ liệu sai.

### 28.2. Parse input nằm ngoài inner

~~~ts
commands$.pipe(
  map(raw => parseCommand(raw)),
  switchMap(command =>
    api.search(command).pipe(
      catchError(() => of({ kind: 'error' as const })),
    ),
  ),
);
~~~

Nếu `parseCommand` ném lỗi ở outer, handler của HTTP inner **không bắt được**. Nếu input sai là một tình huống dự kiến, đưa parse vào per-command boundary:

~~~ts
commands$.pipe(
  switchMap(raw =>
    defer(() => of(parseCommand(raw))).pipe(
      switchMap(command => api.search(command)),
      catchError(error => of({
        kind: 'error' as const,
        message: safeError(error),
      })),
    ),
  ),
);
~~~

### 28.3. Logger trong `tap` có thể gây lỗi giả

~~~ts
api.search(query).pipe(
  tap(items => unsafeLogger.write(items)),
  catchError(() => of({
    kind: 'error' as const,
  })),
);
~~~

Nếu `unsafeLogger.write` ném, UI nhận search error dù HTTP đã thành công. Tốt hơn dùng log sink không throw vào business pipeline, có redaction và chi phí thấp. `catchError` không thay thế error isolation cho side effects phụ trợ.

### 28.4. Không che mọi programmer error

`Cannot read properties of undefined` có thể là bug thực sự. Chuyển mọi exception thành `EMPTY` khiến sự cố im lặng và UI sai. Hãy bắt **lỗi dự kiến của mỗi tác vụ**, báo programmer errors theo diagnostic policy và sửa nguyên nhân, không chỉ cố giữ subscription bằng mọi giá.

## 29. `shareReplay` và `catchError`: vị trí tạo ra hành vi khác nhau

Ví dụ Observable VM:

~~~ts
const vm$ = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map(items => ({
        phase: 'ready' as const,
        items,
      })),
      catchError(() => of({
        phase: 'error' as const,
        items: [] as readonly Listing[],
      })),
      startWith({
        phase: 'loading' as const,
        items: [] as readonly Listing[],
      }),
    ),
  ),

  shareReplay({
    bufferSize: 1,
    refCount: true,
  }),
);
~~~

### 29.1. Vì sao inner catch có ích?

Mỗi query có một HTTP inner, loading/ready/error là **VM values**, outer vẫn nhận query sau một lỗi. `shareReplay` chỉ chia sẻ/replay theo policy, không biến terminal output thành một nguồn sự kiện dài hạn mới.

### 29.2. Catch ngoài share không sửa lỗi gốc

~~~ts
const shared$ = query$.pipe(
  switchMap(query => api.search(query)),
  shareReplay({
    bufferSize: 1,
    refCount: true,
  }),
  catchError(() => of([])),
);
~~~

Handler cuối thay **downstream output** sau error; subscriber hiện hành có thể nhận `[]` rồi complete. Một subscriber mới có thể trải qua semantics replay/reset khác do share policy, nhưng không chứng minh subscriber cũ vẫn nghe query sau lỗi.

### 29.3. `refCount` thuộc lifecycle, không thuộc recovery semantics

Với `refCount:true`, khi downstream count về 0 trước source completion, share có thể unsubscribe upstream. Với `refCount:false`, upstream có thể sống dù view đã unsubscribe. Test source subscription count và HTTP cancellation riêng; đừng đổ mọi bất thường lên `catchError`.

### 29.4. `startWith` trong inner tạo loading mỗi request

`startWith({phase:'loading'})` nằm **trong** inner, nên mỗi query phát loading riêng. Khi catch lỗi trả typed error, UI có thể hiển thị Retry. Nếu muốn giữ stale results, thiết kế VM khác; đừng lẫn stale cache và error recovery.


## 30. Quan sát nguồn còn sống: `tap({complete,error})` và `finalize`

Một pipeline lỗi rồi im lặng có thể do ba chuyện khác nhau:

1. **Outer complete** bởi `catchError(() => EMPTY)` hay `of(fallback)`.
2. **Outer error** vì lỗi không được xử lý hoặc bị rethrow.
3. **Outer còn sống nhưng không phát** do `NEVER`, `filter`/`distinctUntilChanged`, `exhaustMap` đang bận hoặc không có subscriber input hợp lệ.

Muốn phân biệt, instrument hai tầng:

~~~ts
import {
  catchError,
  EMPTY,
  finalize,
  switchMap,
  tap,
} from 'rxjs';

const subscription = commands$.pipe(
  tap({
    next: () => log('outer.input.next'),
    error: () => log('outer.input.error'),
    complete: () => log('outer.input.complete'),
  }),

  switchMap(command =>
    api.search(command).pipe(
      tap({
        next: () => log('inner.http.next'),
        error: () => log('inner.http.error'),
        complete: () => log('inner.http.complete'),
      }),

      catchError(() => {
        log('inner.http.recovered');
        return EMPTY;
      }),

      finalize(() => log('inner.http.finalize')),
    ),
  ),

  tap({
    next: () => log('output.next'),
    error: () => log('output.error'),
    complete: () => log('output.complete'),
  }),

  finalize(() => log('output.finalize')),
).subscribe();
~~~

`commands$`, `api` và `log` là các dependency minh họa. Log trong example **không chứa raw payload**; khi dùng thực tế cần context `traceId/requestId/ownerId` để phân biệt nhiều requests.

### 30.1. Cách đọc khi HTTP A lỗi mà inner có catch

~~~text
outer.input.next(A)
inner.http.error(A)
inner.http.recovered(A)
inner.http.finalize(A)
... outer vẫn đang subscribed ...
outer.input.next(B)
inner.http.next(B)
inner.http.complete(B)
output.next(B)
inner.http.finalize(B)
~~~

Không thấy `output.complete` cho đến khi source complete hoặc owner unsubscribe. Lưu ý thứ tự log `output.next` và `inner.http.complete` phụ thuộc vị trí `tap` và nguồn, nhưng **event types** vẫn rõ.

### 30.2. Cách đọc khi catch ở outer

~~~text
outer.input.next(A)
inner.http.error(A)
outer catchError -> EMPTY
output.complete
output.finalize
outer.input.next(B)   (không còn được pipeline này nhận)
~~~

Nếu `tap` đặt **sau** handler outer, nó sẽ ghi output.complete; nếu đặt trước handler, nó có thể ghi output.error. Vị trí instrumentation quyết định sự thật đang được quan sát.

### 30.3. `finalize` không phải onError

`finalize` chạy khi complete, error hoặc unsubscribe. Khi B tới làm `switchMap` hủy HTTP A, `finalize(A)` chạy dù A không error. Không được dùng `finalize(() => showError())` làm error handler.

### 30.4. Client unsubscribe không chứng minh backend rollback

HTTP cancellation phía Angular/browser là một phần của client subscription lifetime. Với POST/PATCH/DELETE, server có thể đã nhận, xử lý hoặc commit dù client unsubscribe. Luồng lỗi được bắt đúng **không thay thế** business transaction confirmation/version.

### 30.5. Test teardown của owner sau khi đã phục hồi

Sau error A rồi success B, destroy Angular component/test root và kiểm tra input subscription dừng. Một luồng phải **sống đủ lâu để xử lý lệnh tiếp**, nhưng cũng **phải dừng khi owner thực sự bị destroy**. Không sửa bug bằng cách giữ một manual subscription root vĩnh viễn.

## 31. `catchError((error, caught) => caught)`: resubscribe có mục đích hay vòng lặp?

RxJS cung cấp đối số thứ hai `caught`:

~~~ts
const result$ = source$.pipe(
  catchError((error, caught) => caught),
);
~~~

Nó có nghĩa: khi lỗi xuất hiện, subscribe lại input Observable của `catchError`. Đây **không** giống giữ nguyên một subscription đã lỗi; nó thay thế bằng lượt đăng ký mới.

### 31.1. Ví dụ cold stream phục hồi sau hai lần lỗi

~~~ts
import {
  defer,
  of,
  throwError,
  catchError,
} from 'rxjs';

it('resubscribe cold source có thể chạy lại setup', () => {
  let attempts = 0;
  const received: string[] = [];

  const unstable$ = defer(() => {
    attempts++;

    return attempts < 3
      ? throwError(() => new Error('temporary'))
      : of('OK');
  });

  unstable$.pipe(
    catchError((_error, caught) => caught),
  ).subscribe(value => received.push(value));

  expect(attempts).toBe(3);
  expect(received).toEqual(['OK']);
});
~~~

Test này chứng minh resubscribe tạo lại cold factory. Nếu factory **luôn** throw synchronous error, `caught` sẽ resubscribe không giới hạn — một kiểu retry loop nguy hiểm. Demo được giới hạn bằng `attempts < 3` để không tạo vòng vô tận.

### 31.2. Với nguồn hot, các events cũ không tự replay

Nếu outer là `Subject`/`FormControl.valueChanges`, resubscribe sau lỗi không lấy lại một event vừa phát trước đó. Có thể cần user phát lệnh mới, và input xảy ra trong khoảng không có subscriber có thể mất.

### 31.3. Với write commands, resubscribe cold input có thể lặp thao tác

Nếu cold source chứa command submit đã chạy một lần, resubscribe cả nguồn có thể gửi lại PATCH/POST. Không dùng `caught` như generic workaround cho mọi Effect, nhất là với side effects không idempotent.

### 31.4. Dùng `retry` có giới hạn khi thật sự cần retry

Nếu một **HTTP GET duy nhất** cần retry, gắn `retry({count,delay})` trong HTTP inner, không resubscribe toàn bộ input pipeline. Khi vượt giới hạn, inner catch chuyển thành error outcome và outer giữ khả năng nhận command mới.

## 32. Bảng chẩn đoán nhanh: “sau khi lỗi thì không chạy nữa”

| Triệu chứng | Giả thuyết | Kiểm tra nhanh | Cách xử lý |
| --- | --- | --- | --- |
| HTTP đầu lỗi, gõ tiếp không GET | Outer catch complete | `subscription.closed`, output.complete | Inner catch theo request |
| HTTP lỗi được coi như [] | Catch trả fallback không có error status | UI empty vs error | Typed outcome |
| Spinner treo sau lỗi | `catchError(() => EMPTY)` nhưng không cập nhật state | Status còn loading | Error transition |
| Chỉ request đầu chạy sau mọi input | `exhaustMap` đang bận/NEVER | Inner finalize/complete? | Chọn operator đúng |
| GET A vẫn pending khi B vừa gõ | Debounce trước switchMap | Log raw input vs cancellation time | Outer switchMap trước timer nếu cần |
| B không GET do giống A | `distinctUntilChanged` hoặc dedupe quá rộng | Input stage logs | Tách typed/refresh |
| Input B không chạy dù outer mở | Source không subscribe hoặc filter bỏ | Source event/subscribe count | Kiểm tra kết nối/lifecycle |
| HTTP A lỗi làm tất cả tác vụ B dừng | `mergeMap` inner không catch | Error/finalize các inners | Catch từng inner |
| Queue B bị bỏ sau A lỗi | `concatMap` inner không catch | Queue/outer error | Catch trong concat inner |
| Submit lần hai không chạy sau lỗi | `exhaustMap` output đã error | Output closed | Catch trong submit inner |
| NgRx Effect chỉ nhận action đầu | Outer catch trả failure action rồi complete | Test action A error → B | Inner catch trước trở lại Actions |
| Signal đứng giá trị lỗi | `toSignal` source đã complete | Check Observable lifecycle | Sửa source pipeline |
| Router đổi ID nhưng UI không tải | Outer catch trên paramMap | ParamMap emission vs HTTP | Inner catch per ID |
| Component destroy nhưng HTTP còn | Provider root/shareReplay | Owner IDs, teardown | Scope/cancel đúng |
| Retry làm API gọi lại hàng loạt | Retry cả outer cold pipeline | Source subscribe count | Retry HTTP inner |
| Error biến thành complete trong log | `catchError` trước logger | Trace before/after | Đặt log đúng boundary |

### 32.1. Câu hỏi đầu tiên phải hỏi

**“Observable nào đã kết thúc?”** Một inner HTTP complete sau khi catch error là bình thường. **Outer input stream complete** dù FormControl/Actions vẫn cần nghe lâu dài mới là anti-pattern.

### 32.2. Đừng kết luận từ `console.error` không xuất hiện

Lỗi đã được handler bắt và thay bằng `EMPTY` thì final subscriber không nhận error. Không thấy exception không đồng nghĩa pipeline còn sống. Kiểm tra complete/finalize và thử phát input tiếp theo.

### 32.3. Đừng coi tất cả pipeline phải sống mãi

Một import file một lần có thể chủ đích complete sau lỗi, trả failure outcome rồi dừng. Quy tắc chỉ áp dụng khi **hợp đồng nguồn là tiếp tục nhận lệnh theo vòng đời feature**.

## 33. Các anti-pattern gần giống nhưng hậu quả khác

### 33.1. Catch ngoài rồi trả `of(error)`

~~~ts
actions$.pipe(
  switchMap(task => api.run(task)),
  catchError(error => of(toErrorAction(error))),
);
~~~

Một error action được phát, nhưng output vẫn complete sau fallback. Thông báo lỗi có thể khiến reviewer tưởng tất cả ổn; cần regression test **action tiếp theo**.

### 33.2. Catch trong inner nhưng trả `EMPTY` và không thay state

~~~ts
switchMap(term => {
  loading.set(true);

  return api.search(term).pipe(
    catchError(() => EMPTY),
  );
});
~~~

Outer sống, nhưng nếu không có error/finalize state policy, loading có thể treo mãi. Inner catch đúng vị trí **chưa đủ**, cần outcome/error transition đúng.

### 33.3. Catch toàn pipeline rồi dùng `NEVER`

~~~ts
source$.pipe(
  switchMap(work),
  catchError(() => NEVER),
);
~~~

Output không complete nhưng cũng không xử lý source tiếp như trước; subscription treo là một dạng **liveness bug**, không phải recovery thành công.

### 33.4. Catch rồi rethrow mà không có handler khác

~~~ts
switchMap(term =>
  api.search(term).pipe(
    catchError(error => throwError(() => error)),
  ),
);
~~~

Rethrow giữ error terminal semantics; outer có thể chết. Dùng khi thật sự muốn propagate fatal error đến một boundary có chủ đích, không phải để “giữ search”.

### 33.5. Đặt `retry` ngoài source event

~~~ts
inputs$.pipe(
  switchMap(apiCall),
  retry({ count: 3 }),
);
~~~

Có thể resubscribe toàn bộ source thay vì HTTP inner; với hot source mất event cũ, với cold source replay commands. Đặt retry đúng task boundary.

### 33.6. Nested subscribe khiến outer catch không thấy inner error

~~~ts
inputs$.pipe(
  tap(input => apiCall(input).subscribe()),
  catchError(() => EMPTY),
);
~~~

HTTP error ở **subscription độc lập** không đi qua outer pipeline. Chỉ xử lý lỗi outer không giải quyết HTTP lifecycle, đồng thời mất cancellation/teardown.

### 33.7. Error bị che thành success data

~~~ts
api.search(term).pipe(
  catchError(() => of([])),
);
~~~

Nếu UI phân biệt “không có kết quả” với “không kết nối được”, fallback này sai semantics. Trả typed failure outcome hoặc hiển thị status riêng.

### 33.8. Cleanup cũ ghi đè request mới

~~~ts
finalize(() => loading.set(false));
~~~

Khi `switchMap` hủy A vì B, finalize A có thể chạy trong lúc B được thiết lập. Nếu dùng loading boolean chung, cần guard request identity hoặc điều phối state ở outer boundary.

### 33.9. Phục hồi lỗi nhưng không quản connection

Sau khi sửa inner catch, một component vẫn có thể connect `valueChanges` hai lần và gửi HTTP thừa. Test source subscription count và cung cấp connection đúng một lần; error recovery không chữa subscription duplication.

### 33.10. Hủy writes chỉ vì muốn latest-only

Một `switchMap` cho PATCH có thể unsubscribe client write A, nhưng backend có thể vẫn commit. Chọn concurrency theo nghiệp vụ, có version/idempotency và confirmation; giữ inner catch đúng trong từng operator.

## 34. So sánh lựa chọn khi review một đoạn code

| Mong muốn nghiệp vụ | Pattern đề xuất | Pattern cần tránh |
| --- | --- | --- |
| Search theo từ khóa mới nhất | Raw input `switchMap`, inner HTTP catch | Outer catch trả EMPTY |
| Search chỉ gửi sau debounce | Timer trong inner khi cần cancel ngay | Debounce ngoài switchMap nếu yêu cầu cancel ngay |
| Retry cùng query khi user click | Refresh command riêng | Dedupe mọi query |
| Tải lại sau HTTP 503 | Error VM + input mới | Nuốt lỗi thành [] |
| Gửi biểu mẫu một lần khi pending | `exhaustMap` + inner catch | Outer catch khiến form chết |
| Queue commands theo thứ tự | `concatMap` + inner catch | Lỗi A giết cả queue |
| Nhiều tasks độc lập | `mergeMap` + inner catch và keyed policy | Một lỗi hủy tất cả inners |
| NgRx Effect nghe Actions | Inner catch phát failure action | Outer catch phát failure rồi complete |
| ComponentStore effect | Inner `tapResponse`/catch | Nested manual subscribe |
| SignalStore rxMethod | Inner `tapResponse`/catch | Outer catch làm rxMethod mất liveness |
| Router theo param ID | Inner catch per ID | Outer catch của `paramMap` |
| Signal từ Observable | Typed VM/error outcome trong source | Tạo lại toSignal để vá source chết |
| Resource theo params | Theo error/status contract resource | Tùy tiện catch EMPTY không có value |
| Ghi log | Trace subscribe/error/complete/finalize | Ghi finalize là success |
| Teardown khi owner destroy | `takeUntilDestroyed`/AsyncPipe | Giữ root subscription vô hạn |
| Lệnh ghi có hậu quả server | Version/idempotency/confirmed outcome | Tin client cancel là rollback |


## 35. Checklist review error handling cho luồng dài hạn

### 35.1. Xác định đúng phạm vi

1. **Nguồn ngoài là hot/long-lived hay one-shot?** `FormControl.valueChanges`, Router, Subject, NgRx Actions, timer hay HTTP?
2. **Subscription cần sống tới khi nào?** Component destroy, route reuse, Store destroy hay app shutdown?
3. **Một inner task là gì?** HTTP GET, POST, validation, SDK callback hay retry operation?
4. **Lỗi dự kiến thuộc inner nào?** Network, timeout, schema parse hay command validation?
5. **Lỗi nào là programmer error không nên im lặng nuốt?**
6. **`catchError` đang nằm trước, trong hay sau flattening operator?**
7. **Observable nào bị `catchError` thay thế khi lỗi xuất hiện?**
8. **Replacement là `EMPTY`, `of(value)`, `throwError`, `NEVER` hay `caught`?**
9. **Sau replacement, outer còn nghe input hay đã complete?**
10. **Có test gửi input thứ hai *sau lần lỗi đầu* không?**

### 35.2. State và trải nghiệm người dùng

11. **Loading có được chuyển thành error khi request lỗi không?**
12. **Response `[]` thành công có khác HTTP error không?**
13. **UI có Retry action rõ ràng không?**
14. **Refresh cùng query có thực sự tạo request mới không?**
15. **`distinctUntilChanged` có vô tình bỏ Refresh/Retry không?**
16. **Khi input rỗng, có về idle và hủy request pending đúng policy không?**
17. **HTTP A lỗi rồi B thành công có cập nhật đúng query và items B không?**
18. **Khi A bị hủy do B, có tránh hiển thị lỗi A không?**
19. **`finalize` A có thể ghi đè loading B không?**
20. **Một response stale có bị chặn bằng request/operation ID khi cần không?**
21. **Nếu giữ stale data, UI có nói rõ đó là dữ liệu cũ không?**
22. **Error category/message có an toàn, không lộ raw HTTP payload không?**

### 35.3. Operator, retry và concurrency

23. **`switchMap` có đúng cho latest-only GET không?**
24. **Với POST/PATCH/DELETE, policy xử lý cạnh tranh có được định nghĩa không?**
25. **`concatMap` queue có sống sau inner failure không?**
26. **`exhaustMap` có nhận click mới sau failure không?**
27. **`mergeMap` error một task có làm hủy tasks khác không?**
28. **`retry` có nằm trong HTTP inner cần retry không?**
29. **Retry có giới hạn, backoff và chỉ cho errors phù hợp không?**
30. **Query mới có hủy HTTP/retry timer cũ đúng thời điểm không?**
31. **Debounce trước/sau switchMap có đúng yêu cầu cancel không?**
32. **Có nested manual subscribe che giấu HTTP/error không?**
33. **`shareReplay/refCount` có lifecycle phù hợp không?**
34. **Có hiểu rằng resubscribe outer qua `caught` có thể mất hot events/replay cold work không?**

### 35.4. Test, cleanup và công cụ

35. **Có assert `subscription.closed` sau lỗi với pattern sai và còn mở với pattern đúng không?**
36. **Có dùng `HttpTestingController.expectOne/expectNone` để kiểm request thật không?**
37. **Có test HTTP error → request mới → success trên cùng instance không?**
38. **Có test hai lỗi rồi success, không chỉ lỗi một lần không?**
39. **Có test `TestRequest.cancelled` cho A khi B đến không?**
40. **Có test component destroy dọn input stream và HTTP pending không?**
41. **Có log phân biệt `complete`, `error`, `unsubscribe` và `finalize` không?**
42. **NgRx Effect có test action thứ hai sau lỗi đầu không?**
43. **Test DOM OnPush có kiểm error rồi ready/empty sau Retry không?**
44. **Bộ test có dùng clock/timer deterministic thay vì sleep không?**
45. **Không dùng code test của `TestBed` như bằng chứng server rollback chứ?**
46. **Nếu có `toSignal`/`rxResource`, đã kiểm error/status semantics theo version chưa?**
47. **Có test subscription lifetime theo đúng provider scope không?**
48. **Có regression test mô tả chính xác bug đã gặp không?**

## 36. Ma trận kiểm thử tối thiểu

| Given | When | Then |
| --- | --- | --- |
| Outer chưa lỗi | HTTP A thành công | Ready A, outer vẫn subscribed |
| Outer đang nghe | HTTP A lỗi 503 | Error A, outer vẫn subscribed |
| Sau error A | Gửi query B | GET B được tạo |
| Sau error A | B trả thành công | Ready B, không còn error A |
| Sau error A | B cũng lỗi | Error B, outer vẫn sống |
| Sau lỗi A,B | Gửi C thành công | Ready C |
| HTTP A pending | Raw input B tới | A unsubscribe theo latest-only |
| Raw B vừa tới | Chưa hết debounce | Chưa có HTTP B |
| Raw B hết debounce | HTTP B subscribe | B loading |
| HTTP A bị hủy | B loading | Không hiển thị error A |
| HTTP trả `[]` | Response 200 | Ready rỗng, không phải error |
| HTTP trả 500 | Inner catch | Error VM, không phát ready `[]` |
| Query rỗng | Input mới | Idle và hủy GET pending |
| Refresh cùng query | Bấm Retry | GET mới dù value không đổi |
| Save A thất bại | Save B tiếp theo | Policy queue/single-flight tiếp tục |
| NgRx load A failed | Dispatch load B | Effect xử lý B |
| Router ID 1 failed | Chuyển ID 2 | HTTP ID 2 được tạo |
| Owner component destroy | Request pending | Unsubscribe/teardown |
| Outer catch cố ý trả `EMPTY` | HTTP lỗi | Subscription output closed |
| `catchError(() => caught)` trên cold source | Nguồn lỗi lặp | Có resubscribe, phải giới hạn |
| `catchError(() => NEVER)` ngoài | Lỗi xuất hiện | Không còn input mới được xử lý như cũ |
| `shareReplay` có hai subscribers | Một HTTP lỗi | Hiểu đúng vị trí handler/replay/reset |

### 36.1. Những assertion có độ phân biệt cao

Một test “gặp lỗi sẽ hiển thị thông báo” **không phân biệt được** outer catch sai hay inner catch đúng. Cần thêm:

~~~ts
commands.next('A'); // Lỗi.
commands.next('B'); // Thành công.
expect(apiCalls).toEqual(['A', 'B']);
expect(output).toEqual(['error-A', 'ready-B']);
~~~

Với HTTP Angular, thay `apiCalls` bằng `HttpTestingController.expectOne` và `request.flush` để kiểm tra request thực sự được tạo.

### 36.2. Bảo vệ chống regression khi refactor operator

Khi chuyển `switchMap` sang `exhaustMap`/`concatMap` theo nhu cầu, giữ test “lỗi→command mới” cùng các test thời điểm và concurrency. **Chuyển operator** không được làm mất error recovery hoặc thay đổi semantics vô tình.

### 36.3. Đừng chỉ test inner observable độc lập

~~~ts
api.search('A').pipe(
  catchError(() => of('error')),
).subscribe();
~~~

Test này chứng minh một HTTP inner recover được, **chưa** chứng minh outer input stream còn nghe sự kiện B. Một regression test phải có source outer dài hạn và phát nhiều inputs.

## 37. Bài tập tự luyện

**Bài 1 — Đọc pipeline.** `valueChanges.pipe(switchMap(api.search),catchError(()=>EMPTY))`: Khi HTTP đầu lỗi, điều gì xảy ra với output subscription, FormControl và lần gõ kế tiếp?

**Bài 2 — Sửa tối thiểu.** Di chuyển `catchError` vào đúng vị trí mà không đổi `switchMap` hoặc thêm một `subscribe` mới. Giải thích Observable nào được thay bằng `EMPTY`.

**Bài 3 — Outer fallback.** Thay `EMPTY` bằng `of([])` ở outer. Vì sao UI có thể trông hợp lệ nhưng query mới vẫn không chạy?

**Bài 4 — Inner fallback.** Bọc HTTP inner bằng `catchError(()=>of([]))`. Outer còn sống không? Có rủi ro nghiệp vụ gì với giá trị `[]`?

**Bài 5 — Typed error.** Tạo union `{kind:'ready',items} | {kind:'error',message}`. Viết pipeline `switchMap` để HTTP lỗi phát typed error outcome mà không complete outer.

**Bài 6 — Unit test Subject.** Dùng `Subject<string>` và một hàm A trả `throwError`, B trả `of('B')`. Test pattern sai chỉ gọi API A, pattern đúng gọi cả A/B.

**Bài 7 — Subscription.closed.** Test pattern inner catch sau A lỗi có `subscription.closed===false` cho tới khi chủ động unsubscribe. Vì sao chỉ kiểm tra `closed===false` chưa đủ?

**Bài 8 — `NEVER`.** Vì sao `catchError(()=>NEVER)` ngoài có thể tạo liveness bug dù subscription chưa đóng?

**Bài 9 — `caught`.** Giải thích `catchError((error,caught)=>caught)` trên hot Subject và cold `defer` khác nhau. Nêu một rủi ro vòng lặp vô hạn.

**Bài 10 — `retry`.** Đặt `retry({count:2})` vào HTTP inner, sau đó catch error. Nếu query B đến giữa lúc A chờ backoff, điều gì nên xảy ra?

**Bài 11 — Retry status.** Chọn các status 400, 429, 500, 503 và đề xuất status nào có thể retry. Có nên retry PATCH không có idempotency key không?

**Bài 12 — `concatMap` queue.** Có command A rồi B, A HTTP lỗi. Sửa pipeline để B vẫn được xử lý, nhưng không gửi A và B đồng thời.

**Bài 13 — `exhaustMap` Submit.** A đang pending nên click B bị bỏ. A lỗi. User click C sau lỗi. Để C hoạt động, catch ở đâu?

**Bài 14 — `mergeMap` song song.** A và B cùng pending, A lỗi. Vì sao outer catch có thể hủy B? Sửa để chỉ A trả error outcome.

**Bài 15 — Debounce.** GET A đang pending, user nhập B. Dùng outer `switchMap` nhận raw input rồi inner `timer(250)` để hủy A ngay và chờ B.

**Bài 16 — Refresh.** User Refresh cùng query hai lần. Nêu vì sao `distinctUntilChanged` trên một chuỗi query duy nhất có thể làm mất lệnh thứ hai.

**Bài 17 — Loading treo.** Một inner catch trả `EMPTY` sau khi `loading=true`. Sửa thành typed error outcome hoặc cleanup có guard request identity.

**Bài 18 — `finalize` race.** A bị hủy bởi B, finalize A luôn `setIdle()`. Mô tả vì sao có thể ghi đè state B và đề xuất cách kiểm thử.

**Bài 19 — HttpTestingController.** GET A lỗi 503, cùng store instance nhận query B. Viết test phải assert request B thật tồn tại và trả ready.

**Bài 20 — Error vs empty DOM.** HTTP 500 rồi Retry trả `[]`. Vì sao DOM phải hiển thị “lỗi” trước, “không có kết quả” sau?

**Bài 21 — NgRx Effects.** Một Effect catch error ở ngoài `switchMap` rồi `of(failureAction)`. Vì sao framework error handler không nhất thiết tự cứu luồng?

**Bài 22 — ComponentStore.** Viết `effect<string>` dùng `tapResponse` trong từng HTTP inner, cập nhật loading/ready/error và test trigger sau lỗi.

**Bài 23 — SignalStore.** Với `rxMethod`, vì sao `patchState(error)` trong inner tốt hơn một outer catch trả `EMPTY`? Provider lifetime ảnh hưởng gì?

**Bài 24 — Router.** Component tái sử dụng khi URL đổi từ `/listing/1` sang `/listing/2`. ID 1 lỗi. Test gì để chứng minh ID 2 vẫn tải?

**Bài 25 — `toSignal`.** Vì sao đọc Signal nhiều lần không resubscribe một Observable đã complete do outer catch sai?

**Bài 26 — Error parse.** `map(parseCommand)` nằm ngoài switchMap và có thể throw. Đưa parse vào per-command boundary bằng `defer` rồi catch typed error. Lỗi HTTP và lỗi parse nên được phân loại thế nào?

**Bài 27 — Logger gây lỗi.** `tap(logger.write)` throw dù HTTP thành công. Tại sao catch có thể báo nhầm “HTTP failure”? Đề xuất cách cô lập logger.

**Bài 28 — Shared cache.** `shareReplay` nằm trước outer catch. Một subscriber mới thấy giá trị nhưng subscriber cũ không nhận input mới sau lỗi. Điều này có chứng minh fix đã đúng không?

**Bài 29 — Client cancel.** PATCH bị unsubscribe do route change. Có thể kết luận server không commit không? Cần backend version/idempotency/confirmation nào?

**Bài 30 — Lập checklist kiểm thử.** Viết ma trận cho một feature có search, Refresh, Submit và route param, trong đó mọi lỗi expected không giết event stream nhưng owner destroy vẫn dọn đúng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Output subscription complete do outer `catchError→EMPTY`; FormControl vẫn sống nhưng handler qua pipeline đã mất.
2. `switchMap(term => api.search(term).pipe(catchError(...)))`; chỉ HTTP inner được thay.
3. `of([])` phát fallback rồi complete; query mới không có subscriber, UI còn có thể báo empty giả.
4. Outer còn; nhưng `[]` che sự khác biệt thành công rỗng với lỗi HTTP.
5. Inner `map(items=>ready)`, `catchError(err=>of(errorOutcome))`, outer `switchMap` tiếp tục nghe.
6. Wrong: calls=[A]; correct: calls=[A,B]; test nên assert complete/closed tương ứng.
7. Subscription vẫn mở có thể bị kẹt `NEVER` hoặc filter bỏ input; còn phải assert B thực sự được xử lý.
8. Nó thay outer source bằng một Observable không phát gì, không complete, nên nguồn events không được tiếp tục nhận như trước.
9. Hot resubscribe có thể mất events cũ; cold chạy lại factory/side effects; lỗi synchronous lặp lại có thể tạo loop.
10. SwitchMap unsubscribe cả HTTP/timer retry A; B có lifecycle riêng.
11. 429/500/503 có thể retry có điều kiện, 400 thường không; PATCH cần idempotency/version contract trước retry tự động.
12. `concatMap(command=>api.save(command).pipe(catchError(...)))`; A error outcome rồi B chạy.
13. Trong inner API do `exhaustMap` tạo; sau inner complete, click C mới được nhận.
14. Unhandled error trong mergeMap error toàn output và teardown các inners; catch trong từng inner.
15. `raw$.pipe(switchMap(query=>timer(250).pipe(switchMap(()=>api.get(query).pipe(catchError(...))))))`.
16. Cùng value không đồng nghĩa cùng event; typed có thể dedup, refresh phải xử lý mỗi lần.
17. Trả typed error hoặc patch state error trong handler; cleanup requestId guard không đè B.
18. Finalize A chạy khi B tới, có thể set idle sau khi B loading; test A cancelled/B remains loading.
19. Error A rồi B: `http.expectOne(B)` phải pass, flush B và assert ready; không tạo store mới.
20. Error là failure; ready+[] là HTTP 200 thành công.
21. Outer catch complete không phát unhandled error; NgRx handler không nhận fatal exception để resubscribe.
22. Error handler trong `api.search(...).pipe(tapResponse({...}))`; test vẫn nhận trigger tiếp theo.
23. rxMethod vẫn là pipeline RxJS; store owner có lifetime riêng và inner error nên được convert thành state error.
24. Mock paramMap stream với ID1 lỗi, phát ID2, assert API ID2 được gọi/ready.
25. `toSignal` subscribe lúc conversion; đọc giá trị không restart nguồn đã complete.
26. `defer(()=>of(parseCommand(raw)))` trong inner; phân biệt invalid input/schema và lỗi network.
27. Exception của logger trong tap có thể bị catch như lỗi task; sửa logger không throw và log metadata allowlist.
28. Không; subscription cũ có thể đã complete, subscriber mới có policy replay/reset khác.
29. Không; client unsubscribe không rollback server. Xác nhận backend qua version/ETag/idempotency/query lại.
30. Test lỗi→input mới, request count, cancellation, error vs empty, submit policy, route reuse và owner teardown.

</details>

## 38. Tài liệu tham khảo và phạm vi áp dụng

Các APIs được minh họa theo kiểu sử dụng Angular/RxJS/NgRx hiện đại. Khi đưa vào dự án thực tế, cần đối chiếu phiên bản thư viện đã cài:

- [RxJS catchError](https://rxjs.dev/api/operators/catchError): selector, Observable thay thế và đối số `caught`.
- [RxJS retry](https://rxjs.dev/api/operators/retry): số lần retry, delay và subscription.
- [RxJS switchMap](https://rxjs.dev/api/operators/switchMap), [concatMap](https://rxjs.dev/api/operators/concatMap), [exhaustMap](https://rxjs.dev/api/operators/exhaustMap), [mergeMap](https://rxjs.dev/api/operators/mergeMap): flattening và concurrency.
- [RxJS finalize](https://rxjs.dev/api/operators/finalize): cleanup khi complete/error/unsubscribe.
- [Angular Reactive Forms](https://angular.dev/guide/forms/reactive-forms): `FormControl.valueChanges` và vòng đời component.
- [Angular HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController` và kiểm tra cancellation.
- [Angular RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed`, `toSignal` và `toObservable`.
- [Angular Signals](https://angular.dev/guide/signals): Signal equality, `computed` và effect scheduling.
- [NgRx Effects](https://ngrx.io/guide/effects): Actions, Effects và xử lý error trong async operators.
- [NgRx ComponentStore](https://ngrx.io/guide/component-store/effect): effect và `tapResponse`.
- [NgRx SignalStore](https://ngrx.io/guide/signals/signal-store): `rxMethod` và cập nhật state theo reactive inputs.

Endpoint `/api/listings`, các căn hộ, dữ liệu giá và trạng thái UI trong bài chỉ là tình huống học tập. Một số snippet rời cần ghép imports/types/service adapters được mô tả ở phần trước; test Angular và NgRx phải điều chỉnh theo major version dự án. Vòng Content QA chuyên môn, kiểm thử biên dịch và benchmark trên repository thực thuộc giai đoạn kiểm tra riêng, **không phải bước viết Markdown này**.

## 39. Tổng kết

- **`catchError` không “tiếp tục source bị lỗi”; nó thay thế Observable phát lỗi bằng Observable trả về.** Replacement `EMPTY` hoặc `of(fallback)` thường complete sau khi hoàn tất.
- **Đặt catch ở outer có thể làm mất nguồn sự kiện dài hạn.** FormControl, Router params, Subject và NgRx Actions vẫn có thể phát, nhưng pipeline cũ không còn subscriber.
- **Đặt catch trong từng HTTP inner để giữ outer sống.** `switchMap(term => http(term).pipe(catchError(...)))` là pattern cốt lõi cho search latest-only.
- **Phân biệt lỗi HTTP với giá trị rỗng thành công.** Trả typed ready/error outcomes thay vì luôn `of([])`.
- **Vị trí flattening operator còn quyết định concurrency.** Inner catch áp dụng cho `switchMap`, `concatMap`, `exhaustMap` và `mergeMap`; chọn operator theo nghiệp vụ riêng.
- **`retry` thuộc về tác vụ cần thử lại.** Retry ở outer có thể resubscribe toàn event source và replay/mất events, không chỉ HTTP hiện hành.
- **`finalize` không có nghĩa thất bại hoặc thành công.** Nó chạy cả khi client unsubscribe do input mới hoặc owner destroy.
- **`NEVER` và `caught` không phải bản vá an toàn mặc định.** Một cái làm output treo, cái còn lại có thể resubscribe vô hạn hoặc lặp side effects.
- **NgRx Effects, ComponentStore, SignalStore, Router và toSignal đều chịu cùng semantics RxJS.** Đổi framework/state API không tự bảo đảm luồng tiếp tục sau lỗi.
- **Client cancellation không phải server rollback.** Với writes, cần version/idempotency/confirmation và tests ở tầng backend khi quan trọng.
- **Regression test phải có ít nhất hai commands trên cùng instance:** lỗi A → input/Refresh B → HTTP B được tạo → ready B.
- **Luồng dài hạn phải sống đúng vòng đời owner.** Hết lỗi vẫn nhận input mới; khi component/feature destroy vẫn được teardown đúng cách.

Anti-pattern này nguy hiểm vì nó tạo cảm giác “đã bắt lỗi” trong khi thực chất làm hỏng **khả năng tiếp tục xử lý sự kiện** của feature. Cách sửa đáng tin cậy không phải thêm nhiều lớp `catchError` hay resubscribe mù quáng, mà là **xác định nguồn nào phải sống lâu, tác vụ nào được phép thất bại độc lập, kết quả lỗi được biểu diễn thành state nào, và chứng minh bằng test rằng event tiếp theo vẫn hoạt động**.
