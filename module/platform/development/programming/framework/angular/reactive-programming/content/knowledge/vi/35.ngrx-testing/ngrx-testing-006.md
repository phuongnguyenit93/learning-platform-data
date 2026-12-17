# Kiểm thử operator concurrency khi nhiều action đến gần nhau

Trong **ANGULAR_REACTIVE_PROGRAMMING**, Angular tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**. Khi component phát nhiều action gần nhau — người dùng tìm kiếm liên tiếp, bấm Lưu hai lần, làm mới dữ liệu trong lúc request trước chưa xong hoặc thực hiện nhiều thao tác độc lập — vấn đề không chỉ là HTTP trả thành công. Ứng dụng còn phải quyết định **action nào được xử lý, action nào bị bỏ, request nào bị hủy, các kết quả được áp dụng theo thứ tự nào và có giữ đủ mọi tác vụ quan trọng không**.

Trong chương **Kiểm thử NgRx**, bài này tập trung vào bốn toán tử xử lý **higher-order Observable** thường xuất hiện trong NgRx Effects: `switchMap`, `concatMap`, `mergeMap` và `exhaustMap`. Mỗi toán tử thể hiện một **hợp đồng concurrency** khác nhau. Một test chỉ thấy dữ liệu cuối đúng không đủ để chứng minh hợp đồng đó: request dư có thể vẫn chạy; một lệnh ghi có thể đã bị hủy trên client nhưng vẫn được server thực hiện; một lần click có thể bị bỏ; hoặc reducer có thể nhận success của truy vấn lỗi thời.

Chúng ta sẽ dùng **`TestScheduler.run`, marble diagrams, `expectSubscriptions`, `provideMockActions`, Jasmine/TestBed và `HttpTestingController`** để kiểm tra cùng một chuỗi action theo các policy khác nhau. Ví dụ dùng API NgRx Effects và RxJS 7 phổ biến trong Angular hiện đại; phiên bản chính xác của dự án có thể ảnh hưởng cách cấu hình provider và môi trường test. Nội dung này là một bài độc lập, không cần mở bài học khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **action arrival order**, **inner subscription start/end**, **response order**, **reducer commit order** và **DOM render order**.
2. Giải thích chính xác semantics của `switchMap`, `concatMap`, `mergeMap`, `exhaustMap` khi action B đến trong lúc request A còn active.
3. Chọn operator theo hợp đồng nghiệp vụ: **latest-only query**, **xử lý tuần tự mọi command**, **độc lập song song có giới hạn** hoặc **bỏ input mới khi đang bận**.
4. Dùng **`TestScheduler.run`** với `hot` Actions, `cold` HTTP và `expectSubscriptions` để chứng minh operator có hủy/queue/drop đúng.
5. Viết **NgRx Effect test** thực sự phát action typed qua `provideMockActions`, không chỉ test trực tiếp operator trên chuỗi ký tự.
6. Dùng **`HttpTestingController`** để kiểm tra số GET/POST, params, request cancellation và kết quả action.
7. Kiểm thử `catchError` đặt trong inner stream để một HTTP failure không làm mất khả năng xử lý action tiếp theo.
8. Bảo vệ state bằng `requestId`, `scopeId`, revision/ack khi kết quả có thể đến từ nhiều nguồn hoặc reducer nhận action lỗi thời.
9. Phân biệt **client unsubscribe** với **server rollback**; tránh áp dụng `switchMap` cho mutation phải được thực hiện đầy đủ.
10. Kiểm thử debounce, retry, teardown và tình huống nhiều component phát action vào một global stream mà không làm sai phạm vi concurrency.

## 2. Mô hình đúng: action đến nhanh không đồng nghĩa response đến đúng thứ tự

Xét một màn hình quản lý công việc:

```text
Người dùng:    tìm "a"        tìm "ab"
                   │              │
Actions:      --- search(A) --- search(B) -------------------->
                   │              │
HTTP GET:          ├───────────── GET A (chậm) ───┐
                                  ├── GET B ──┐  │
Responses:                              B     │  A
                                          └────┘  │
Reducer:       A có được commit khi B đã active?  │
```

**Action order** là A rồi B. **Response order** có thể là B rồi A. Không có bảo đảm tự nhiên rằng request phát trước sẽ trả trước. NgRx Effects xử lý luồng Actions bằng RxJS; operator flattening quy định điều gì xảy ra khi inner Observable của A đang active mà B xuất hiện.

### 2.1. Năm mốc trong một trace

| Mốc | Điều gì cần quan sát | Công cụ kiểm thử |
| --- | --- | --- |
| 1. Action đến | A, B phát ở frame nào? | `hot`, `provideMockActions`. |
| 2. Subscribe inner | GET A/B bắt đầu lúc nào? | `expectSubscriptions`, API spy, HTTP `expectOne`. |
| 3. Unsubscribe/queue/drop | A bị hủy, B chờ hay B bị bỏ? | Subscription marbles, `TestRequest.cancelled`, request count. |
| 4. Result action | Success/failure nào, vào frame nào? | `expectObservable(effect.load$)`, action payload. |
| 5. State/view | Reducer áp dụng kết quả cho scope nào? | Reducer tests, Store selectors/Signals, fixture DOM khi cần. |

Nếu test chỉ assert cuối cùng `state.items===itemsB`, ta không biết A có thực sự bị hủy, B có bị queue hay không, request dư có gây side effect không, và liệu trạng thái trung gian có sai.

### 2.2. Observable ngoài và Observable trong

Một Effect thường có dạng:

```ts
// Fragment về hình dạng pipeline, chưa phải một Effect hoàn chỉnh.
actions$.pipe(
  ofType(searchRequested),        // Outer: actions đến theo thời gian.
  switchMap(action =>
    api.search(action.query).pipe( // Inner: mỗi action tạo HTTP Observable.
      map(items => searchSucceeded({
        requestId: action.requestId,
        query: action.query,
        items
      }))
    )
  )
);
```

`switchMap` là một **flattening operator**: nó subscribe inner do callback tạo ra và điều phối việc phát output. Khi đổi thành `concatMap`, `mergeMap` hoặc `exhaustMap`, cùng API và action có thể tạo behavior hoàn toàn khác.

### 2.3. Một số điều không được suy diễn

- `dispatch(action)` thành công **không phải** bằng chứng server đã nhận/ACK.
- `HttpClient.get` được unsubscribe **không có nghĩa** backend chắc chắn chưa thấy request.
- `switchMap` bỏ inner result cũ **không đồng nghĩa** reducer không thể nhận stale success từ một Effect khác, cache hoặc websocket.
- `concatMap` giữ thứ tự **xử lý trong pipeline đó**, không tạo transaction liên máy hoặc thứ tự commit độc lập của backend.
- `mergeMap` phát result theo **thời điểm hoàn thành**, không giữ thứ tự phát action.
- `exhaustMap` bỏ action B khi A đang active; nó **không tự queue** B để chạy sau.

## 3. Bảng so sánh bốn operator khi action B đến sát A

Giả sử A vào lúc t=10, B vào t=20, API A mất 100 ms, API B mất 10 ms nếu được chạy; cả hai Observable hoàn tất bình thường.

| Operator | B đến khi A chưa xong | A | B | Hợp đồng thường phù hợp |
| --- | --- | --- | --- | --- |
| **`switchMap`** | Unsubscribe A, subscribe B | Result A bị bỏ ở consumer | Chạy ngay | GET latest-only: query, route, tab, filter. |
| **`concatMap`** | B được xếp chờ cho đến khi A complete | Chạy đến xong | Chạy sau A | Những command **đều phải thử**, cần thứ tự trong pipeline. |
| **`mergeMap`** | Subscribe B ngay, chạy song song | Vẫn chạy | Chạy ngay | Các thao tác độc lập; có thể giới hạn concurrency. |
| **`exhaustMap`** | **B bị bỏ** vì A đang active | Vẫn chạy | Không chạy | Một submit/load đang bận, click dư được phép bỏ. |

### 3.1. Timeline cùng một nguồn cho cả bốn operator

Ta dùng hai action ở frame 1 và 3. Mỗi inner cold Observable phát value sau **4 frame** và complete sau **5 frame** kể từ lúc được subscribe:

```text
Action$ hot:  -a-b-----|
              0 1 2 3 4 5 6 7 8 9

A được subscribe tại frame 1:
              -^---a|         (A next frame 5, complete frame 6)

B nếu subscribe ngay tại frame 3:
              ---^---b|       (B next frame 7, complete frame 8)

switchMap:    -------b-|      (A cancel frame 3, B next frame 7)
concatMap:    -----a----b|    (B đợi A complete frame 6;
                                B next frame 10, complete frame 11)
mergeMap:     -----a-b-|      (A next frame 5, B next frame 7)
exhaustMap:   -----a---|      (B bị bỏ trong lúc A active)
```

Ký hiệu trong sơ đồ là **marble frames**, không phải số milliseconds của server thật. Completion của output phụ thuộc outer đã complete và mọi inner cần chờ đã complete. Với `concatMap`, outer hoàn tất ở frame 9 nhưng output phải chờ inner B complete ở frame 11.

### 3.2. Không chọn operator theo “cảm giác nhanh”

Một nút **Lưu** mà lần A và B đều đại diện thay đổi nghiệp vụ bắt buộc không thể tùy tiện dùng `switchMap` chỉ để UI “nhanh hơn”. Ngược lại, ô **Tìm kiếm** thường không muốn queue mọi query qua `concatMap`, vì kết quả cho từ khóa đã cũ vẫn sẽ đi qua pipeline. Chọn operator cần trả lời **có được phép hủy/bỏ/đổi thứ tự một action không?**

## 4. Ngôn ngữ marble và các assertion cần thiết

`TestScheduler.run` cho phép kiểm tra thời gian ảo, không phải `setTimeout` thật:

| Ký hiệu | Nghĩa |
| --- | --- |
| `-` | Một frame; ở chế độ `run` thường là 1 ms ảo. |
| `a` | Một `next` notification mang value từ mapping. |
| `\|` | `complete`; không phải một result action. |
| `#` | `error`. |
| `(ab)` | Hai emissions trong cùng frame (lưu ý nhóm có độ dài syntax). |
| `^` | Bắt đầu subscription trong subscription marble. |
| `!` | Kết thúc subscription hoặc unsubscribe. |

- **`hot` Actions:** action tồn tại trên một timeline chung, thường không phát lại nếu Effect subscribe muộn.
- **`cold` HTTP:** mỗi lần subscribe bắt đầu timeline riêng; phù hợp mô hình hóa request theo action.
- **`expectObservable`:** kiểm tra thứ tự, frame, values và complete/error.
- **`expectSubscriptions`:** kiểm tra **start/end** của các inner subscriptions; đây là assertion then chốt khi người dùng hỏi về concurrency.

### 4.1. Khung test scheduler

```ts
// operator-basics.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { map } from 'rxjs';

describe('virtual-time tests', () => {
  it('kiểm tra output theo timeline ảo', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, expectObservable }) => {
      const actions$ = hot('-a-b--|', { a: 2, b: 3 });
      const result$ = actions$.pipe(map(value => value * 10));

      expectObservable(result$).toBe('-a-b--|', {
        a: 20,
        b: 30
      });
    });
  });
});
```

### 4.2. Trước khi tính marble, hãy ghi riêng từng mốc

**Phương pháp chống sai một frame:**

1. Ghi frame action A và B.
2. Ghi thời điểm subscribe inner A/B theo operator.
3. Cộng thời gian relative của cold next/complete để ra absolute frame.
4. Ghi thời điểm operator unsubscribe/cancel.
5. Sau cùng mới viết `expectObservable` và `expectSubscriptions`.

Khi một action xuất hiện **đúng cùng frame** với inner complete hoặc timer, thứ tự task đã schedule có thể quyết định kết quả; nếu hợp đồng nghiệp vụ không phụ thuộc vào trường hợp đồng thời tuyệt đối, hãy đặt các event lệch nhau rõ ràng. Khi cần test ranh giới, nêu rõ thứ tự scheduler đang kiểm tra.

## 5. Bối cảnh code xuyên suốt: action, API và read model

Để tránh test chỉ bằng chuỗi `'a'/'b'` mà thiếu ý nghĩa NgRx, ta định nghĩa actions có request ID, scope và payload:

```ts
// tasks.models.ts
export interface Task {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
  readonly version: number;
}

export interface TaskDraft {
  readonly title: string;
  readonly done: boolean;
}

export interface TaskQuery {
  readonly scopeId: string;
  readonly query: string;
  readonly requestId: string;
}

export interface SaveCommand {
  readonly taskId: string;
  readonly draft: TaskDraft;
  readonly commandId: string;
  readonly expectedVersion: number;
}
```

```ts
// tasks.actions.ts
import { createAction, props } from '@ngrx/store';
import { Task, TaskQuery, SaveCommand } from './tasks.models';

export const searchRequested = createAction(
  '[Tasks Page] Search Requested',
  props<TaskQuery>()
);
export const searchSucceeded = createAction(
  '[Tasks API] Search Succeeded',
  props<TaskQuery & { readonly tasks: readonly Task[] }>()
);
export const searchFailed = createAction(
  '[Tasks API] Search Failed',
  props<TaskQuery & { readonly message: string }>()
);

export const saveRequested = createAction(
  '[Task Editor] Save Requested',
  props<SaveCommand>()
);
export const saveSucceeded = createAction(
  '[Tasks API] Save Succeeded',
  props<{
    readonly commandId: string;
    readonly task: Task;
  }>()
);
export const saveFailed = createAction(
  '[Tasks API] Save Failed',
  props<{
    readonly commandId: string;
    readonly message: string;
  }>()
);

export const refreshRequested = createAction(
  '[Tasks Page] Refresh Requested',
  props<TaskQuery>()
);
export const refreshSucceeded = createAction(
  '[Tasks API] Refresh Succeeded',
  props<TaskQuery & { readonly tasks: readonly Task[] }>()
);
export const refreshFailed = createAction(
  '[Tasks API] Refresh Failed',
  props<TaskQuery & { readonly message: string }>()
);
```

### 5.1. API service trả cold Observables

```ts
// tasks-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Task, TaskDraft } from './tasks.models';

@Injectable({ providedIn: 'root' })
export class TasksApi {
  private readonly http = inject(HttpClient);

  search(scopeId: string, query: string): Observable<readonly Task[]> {
    return this.http.get<readonly Task[]>('/api/tasks', {
      params: { scopeId, q: query }
    });
  }

  save(
    taskId: string,
    draft: TaskDraft,
    expectedVersion: number,
    commandId: string
  ): Observable<Task> {
    return this.http.patch<Task>(
      '/api/tasks/' + encodeURIComponent(taskId),
      draft,
      {
        headers: {
          'If-Match': String(expectedVersion),
          'Idempotency-Key': commandId
        }
      }
    );
  }
}
```

Đây là **API giả định dùng cho bài học**; các route và headers chỉ minh họa hợp đồng. `HttpClient.get/patch` thường là cold Observables, mỗi subscription tạo một lượt HTTP. Generic TypeScript **không tự xác minh schema JSON runtime**, nên hệ thống thật phải validate DTO, authorization, tenant/scope và revision tại API boundary.

### 5.2. Vì sao action cần `requestId`, `scopeId` và `commandId`?

| Metadata | Vai trò | Không bảo đảm |
| --- | --- | --- |
| `scopeId` | Phân biệt tab/tenant/query-owner để tránh hủy/ghi nhầm giữa các view. | Không thay backend authorization. |
| `requestId` | Nối request với success/failure; guard reducer không nhận stale result. | Không tự hủy HTTP hay chứng minh dữ liệu server mới nhất. |
| `commandId` | Nhận diện một lệnh Save logic, đối soát ACK và có thể dùng idempotency. | Không tự sinh bảo đảm idempotency nếu backend không hỗ trợ. |
| `expectedVersion` | Kiểm soát optimistic concurrency khi server hỗ trợ. | Không tự giải quyết conflict nếu hai client sửa song song. |

**Chú ý:** `searchRequested` khác `saveRequested` về nghĩa nghiệp vụ. Search thường latest-only; Save thường phải theo dõi từng command/ACK. Không copy một `switchMap` từ GET sang PATCH chỉ vì code trông giống nhau.

## 6. Kiểm thử thuần RxJS: cùng hai action, bốn operator

Ta kiểm tra cùng input `-a-b-----|` với hai nguồn cold:

- A bắt đầu khi action a được nhận, sau bốn frame phát `'A'` và một frame sau complete.
- B có cùng thời lượng nhưng bắt đầu tùy theo cách operator xử lý action b.
- Cả hai action đến gần nhau hơn thời gian hoàn thành của request đầu.

Mục tiêu: **nếu thay operator, các emissions và subscriptions phải thay đổi đúng theo hợp đồng**. Những test dưới đây sử dụng Jasmine, không cần Angular TestBed; đây là kiểm thử **RxJS semantics**.

### 6.1. `switchMap`: hủy A, lấy kết quả B mới nhất

```ts
// concurrency-operators.spec.ts
import {
  concatMap, exhaustMap, mergeMap, switchMap
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('4 flattening operators: cùng một kịch bản', () => {
  function scheduler(): TestScheduler {
    return new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  }

  it('switchMap unsubscribe A khi B đến', () => {
    scheduler().run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const actions$ = hot('-a-b-----|', {
        a: 'A', b: 'B'
      });
      const requestA$ = cold('----x|', { x: 'A' });
      const requestB$ = cold('----x|', { x: 'B' });

      const result$ = actions$.pipe(
        switchMap(key =>
          key === 'A' ? requestA$ : requestB$
        )
      );

      expectObservable(result$).toBe(
        '-------b-|',
        { b: 'B' }
      );
      expectSubscriptions(requestA$.subscriptions)
        .toBe('-^-!');      // Subscribe t1, cancel t3.
      expectSubscriptions(requestB$.subscriptions)
        .toBe('---^----!'); // Subscribe t3, complete t8.
    });
  });
});
```

**Điều test này chứng minh:**

1. A được subscribe tại frame 1.
2. B tới tại frame 3 nên A bị unsubscribe ở frame 3, trước khi A có thể phát ở frame 5.
3. B được subscribe ngay frame 3 và phát tại frame 7.
4. Output hoàn tất ở frame 9, khi Actions đã complete và B đã complete.

Chỉ assert output `B` **chưa đủ**: một cách cài đặt dùng request ID guard vẫn có thể cho kết quả cuối đúng nhưng HTTP A tiếp tục chạy. `expectSubscriptions` chứng minh chính xác thao tác unsubscribe trong pipeline.

### 6.2. `concatMap`: B được xếp chờ, không bị mất

```ts
it('concatMap xử lý A rồi B theo thứ tự', () => {
  scheduler().run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$ = hot('-a-b-----|', {
      a: 'A', b: 'B'
    });
    const requestA$ = cold('----x|', { x: 'A' });
    const requestB$ = cold('----x|', { x: 'B' });

    const result$ = actions$.pipe(
      concatMap(key =>
        key === 'A' ? requestA$ : requestB$
      )
    );

    expectObservable(result$).toBe(
      '-----a----b|',
      { a: 'A', b: 'B' }
    );
    expectSubscriptions(requestA$.subscriptions)
      .toBe('-^----!');      // A: t1 đến t6.
    expectSubscriptions(requestB$.subscriptions)
      .toBe('------^----!'); // B chỉ bắt đầu ở t6.
  });
});
```

**Giải thích:** A phát ở t5 và complete t6. B đã tới từ t3 nhưng chưa được subscribe; chỉ sau A complete t6, B mới bắt đầu, phát t10 và complete t11. Outer Actions complete t9 nhưng `concatMap` còn phải chờ B, nên output hoàn tất t11.

Test này bảo vệ **không mất command** và **tuần tự trong pipeline**. Tuy nhiên nếu A không bao giờ complete (ví dụ websocket), B sẽ nằm trong queue vô thời hạn; `concatMap` không tự tạo timeout.

### 6.3. `mergeMap`: A và B cùng active

```ts
it('mergeMap subscribe A và B song song', () => {
  scheduler().run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$ = hot('-a-b-----|', {
      a: 'A', b: 'B'
    });
    const requestA$ = cold('----x|', { x: 'A' });
    const requestB$ = cold('----x|', { x: 'B' });

    const result$ = actions$.pipe(
      mergeMap(key =>
        key === 'A' ? requestA$ : requestB$
      )
    );

    expectObservable(result$).toBe(
      '-----a-b-|',
      { a: 'A', b: 'B' }
    );
    expectSubscriptions(requestA$.subscriptions)
      .toBe('-^----!');     // A: t1 → t6.
    expectSubscriptions(requestB$.subscriptions)
      .toBe('---^----!');   // B: t3 → t8.
  });
});
```

Hai subscriptions chồng nhau từ t3 đến t6. Nếu API A chậm hơn B thì **result B có thể về trước A**; test trên chỉ tình cờ cho A trước B vì cả hai inner có cùng độ trễ. Phải có test bổ sung với thời lượng khác nhau ở mục 9.

### 6.4. `exhaustMap`: B bị bỏ khi A active

```ts
it('exhaustMap không subscribe B khi A còn chạy', () => {
  scheduler().run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$ = hot('-a-b-----|', {
      a: 'A', b: 'B'
    });
    const requestA$ = cold('----x|', { x: 'A' });
    const requestB$ = cold('----x|', { x: 'B' });

    const result$ = actions$.pipe(
      exhaustMap(key =>
        key === 'A' ? requestA$ : requestB$
      )
    );

    expectObservable(result$).toBe(
      '-----a---|',
      { a: 'A' }
    );
    expectSubscriptions(requestA$.subscriptions)
      .toBe('-^----!');
    expectSubscriptions(requestB$.subscriptions)
      .toBe([]); // Không có subscription của B.
  });
});
```

**Điểm dễ nhầm:** B không tự chạy sau khi A complete. Không có queue. Để cho phép một action tiếp theo, cần **một action C mới được phát sau khi A complete**; operator không ghi nhớ B giúp bạn.

### 6.5. Bảng kết quả chính xác của bốn tests

| Operator | Result marbles | Subscription A | Subscription B |
| --- | --- | --- | --- |
| `switchMap` | `-------b-\|` | `-^-!` | `---^----!` |
| `concatMap` | `-----a----b\|` | `-^----!` | `------^----!` |
| `mergeMap` | `-----a-b-\|` | `-^----!` | `---^----!` |
| `exhaustMap` | `-----a---\|` | `-^----!` | Không có. |

Tất cả test đều cố ý chọn mốc không trùng thời điểm source complete với action mới. Điều này giúp tập trung vào **semantics operator**, không nhầm với chi tiết scheduler khi hai nhiệm vụ xảy ra cùng frame.

## 7. Effect tìm kiếm thực tế dùng `switchMap`

Với một màn hình chỉ quan tâm query mới nhất, Effect phát result action kèm metadata của request. Nó **không tự cập nhật state**: NgRx reducer/store tiêu thụ result actions.

### 7.1. Class-based SearchEffects

```ts
// search.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import { TasksApi } from './tasks-api.service';
import {
  searchRequested, searchSucceeded, searchFailed
} from './tasks.actions';

@Injectable()
export class SearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(TasksApi);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchRequested),
    switchMap(action =>
      this.api.search(action.scopeId, action.query).pipe(
        map(tasks => searchSucceeded({
          scopeId: action.scopeId,
          query: action.query,
          requestId: action.requestId,
          tasks
        })),
        catchError(() => of(searchFailed({
          scopeId: action.scopeId,
          query: action.query,
          requestId: action.requestId,
          message: 'Không tải được công việc'
        })))
      )
    )
  ));
}
```

Đoạn này sử dụng **một Effect/outer Actions stream**. Nếu `searchRequested` đến từ nhiều màn hình khác nhau cùng được Effect nhận, `switchMap` sẽ hủy **request trước trên toàn stream**, kể cả request của màn hình khác. Đây là lựa chọn có chủ đích cho **một owner tìm kiếm active**; nếu có nhiều owner đồng thời, phải tách scope (mục 16).

### 7.2. Lỗi phải được bắt trong inner request

`catchError` nằm **trong** `api.search(...).pipe(...)`. Lỗi của GET A tạo một `searchFailed` result cho A; inner hoàn thành, nhưng **outer Effect vẫn lắng nghe searchRequested mới**.

Nếu để:

```ts
// KHÔNG DÙNG nguyên mẫu này để triển khai:
this.actions$.pipe(
  ofType(searchRequested),
  switchMap(action => this.api.search(
    action.scopeId, action.query
  )),
  catchError(() => EMPTY) // Bắt ở ngoài: có thể complete Effect.
);
```

thì sau lỗi, outer Observable có thể complete, các action mới không còn được nhận bởi subscription đó. NgRx effect error handler có cơ chế xử lý riêng ở một số cấu hình, nhưng **không nên dựa vào recovery ngầm thay vì bắt lỗi đúng inner và phát một result action có nghĩa nghiệp vụ**.

### 7.3. Một request result cần đủ danh tính

`searchSucceeded` mang `scopeId`, `query`, `requestId` và `tasks`. Reducer phải có thể xác định đây là **result thuộc query đang active**, không chỉ chép đè `tasks` bất cứ khi nào có success. `switchMap` bảo vệ inner của Effect này, còn request key giúp xử lý result đến từ cache/Effect khác hoặc trong quá trình refactor.

### 7.4. NgRx action không tự có “ngữ nghĩa await”

`store.dispatch(searchRequested(...))` không phải một Promise trả về `Task[]`. Effect xử lý action theo dòng thời gian; success/failure là action riêng; reducer chuyển state theo result. UI đọc selector/Signal để thể hiện loading/success/error. Test concurrency nên kiểm tra **result actions và state transitions**, không cố `await store.dispatch(...)` để lấy HTTP response.

## 8. NgRx Effect test với `provideMockActions` và `TestScheduler`

Đây là bước kết nối **operator test thuần** với **Effect thật**. Ta không gọi `switchMap` trên chuỗi string nữa, mà:

1. Cung cấp `SearchEffects` thực trong `TestBed`.
2. Dùng `provideMockActions` đưa một hot Observable chứa **action creators thật**.
3. Mock đúng **TasksApi**, không mock luôn `effects.search$`.
4. Trả cold Observables từ API spy để điều khiển relative response time.
5. Assert result actions của Effect và subscription windows của API calls.

### 8.1. Setup với Jasmine và TestBed

```ts
// search.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Observable } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';
import { SearchEffects } from './search.effects';
import { TasksApi } from './tasks-api.service';
import { Task } from './tasks.models';
import {
  searchRequested, searchSucceeded, searchFailed
} from './tasks.actions';

describe('SearchEffects: concurrency', () => {
  let actions$: Observable<Action>;
  let api: jasmine.SpyObj<TasksApi>;
  let scheduler: TestScheduler;

  const tasksB: readonly Task[] = [
    { id: 't-b', title: 'Kết quả B', done: false, version: 1 }
  ];

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
    api = jasmine.createSpyObj<TasksApi>(
      'TasksApi',
      ['search', 'save']
    );
    TestBed.configureTestingModule({
      providers: [
        SearchEffects,
        provideMockActions(() => actions$),
        { provide: TasksApi, useValue: api }
      ]
    });
  });

  it('search B thay A: chỉ dispatch success B', () => {
    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const a = searchRequested({
        scopeId: 'page-1',
        query: 'a',
        requestId: 'r-a'
      });
      const b = searchRequested({
        scopeId: 'page-1',
        query: 'ab',
        requestId: 'r-b'
      });

      actions$ = hot('-a-b-----|', { a, b });
      const httpA$ = cold('----x|', {
        x: [] as readonly Task[]
      });
      const httpB$ = cold('----x|', { x: tasksB });

      api.search.and.callFake((_scope, query) =>
        query === 'a' ? httpA$ : httpB$
      );

      // Inject sau khi actions$ được gán.
      const effects = TestBed.inject(SearchEffects);
      const expected = searchSucceeded({
        scopeId: 'page-1',
        query: 'ab',
        requestId: 'r-b',
        tasks: tasksB
      });

      expectObservable(effects.search$).toBe(
        '-------s-|',
        { s: expected }
      );
      expectSubscriptions(httpA$.subscriptions).toBe('-^-!');
      expectSubscriptions(httpB$.subscriptions).toBe('---^----!');
    });
  });
});
```

**Điểm cốt lõi:** `TestBed.inject(SearchEffects)` được thực hiện **sau khi test tạo `actions$` trong `scheduler.run`**. Như vậy dependency mock Actions đã có nguồn hợp lệ trước khi Effect được sử dụng. Ta không subscribe cả một Effects runner thứ hai trong test; `expectObservable` chính là consumer kiểm tra `effects.search$`.

### 8.2. Test lỗi GET A rồi tiếp tục B

Đây là test khác với cancellation: lần A **thực sự phát error và được catch**, sau đó B vẫn phải được xử lý.

```ts
it('HTTP error A không làm chết Effect; B vẫn chạy', () => {
  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const a = searchRequested({
      scopeId: 'page-1',
      query: 'broken',
      requestId: 'r-a'
    });
    const b = searchRequested({
      scopeId: 'page-1',
      query: 'working',
      requestId: 'r-b'
    });

    // A frame 1, B frame 5, outer complete frame 13.
    actions$ = hot('-a---b-------|', { a, b });
    const httpA$ = cold<readonly Task[]>('--#'); // Error frame 3.
    const httpB$ = cold('--x|', {
      x: tasksB                         // Success frame 7.
    });

    api.search.and.callFake((_scope, query) =>
      query === 'broken' ? httpA$ : httpB$
    );
    const effects = TestBed.inject(SearchEffects);

    const failed = searchFailed({
      scopeId: 'page-1',
      query: 'broken',
      requestId: 'r-a',
      message: 'Không tải được công việc'
    });
    const succeeded = searchSucceeded({
      scopeId: 'page-1',
      query: 'working',
      requestId: 'r-b',
      tasks: tasksB
    });

    expectObservable(effects.search$).toBe(
      '---f---s-----|',
      { f: failed, s: succeeded }
    );
    expectSubscriptions(httpA$.subscriptions).toBe('-^-!');
    expectSubscriptions(httpB$.subscriptions).toBe('-----^--!');
  });
});
```

**Vì sao cần test này?** Test A bị cancel không đi qua error path; code có thể pass latest-only nhưng sau lỗi HTTP thật Effect lại ngừng nghe Actions vì đặt `catchError` sai. Hai hợp đồng **cancellation** và **error recovery** phải được kiểm tra độc lập.

### 8.3. Test số lần gọi API song song với marbles

Trong `scheduler.run`, ngoài marbles có thể dùng spy:

```ts
// Ở cuối test sau scheduler.run(...):
expect(api.search).toHaveBeenCalledTimes(2);
expect(api.search).toHaveBeenCalledWith('page-1', 'broken');
expect(api.search).toHaveBeenCalledWith('page-1', 'working');
```

Nhưng nhớ rằng **Effect là lazy Observable** trong test này: các calls do `expectObservable` kích hoạt khi scheduler chạy. Nếu assert spy **trước khi scheduler flush**, nó có thể vẫn là 0. Nên đặt assertions về call count **sau** `run`, hoặc dùng subscriptions/virtual-time assertions trong callback.

### 8.4. `provideMockActions` không phải mock reducer/store

`provideMockActions` chỉ cung cấp **nguồn Actions cho Effect**. Test `effects.search$` chứng minh **Effect tạo đúng result action** chứ chưa chứng minh reducer đã commit đúng hoặc view đã render. Muốn test reducer, dùng `reducer(state,action)`; muốn test Store/Signal/DOM, thêm TestBed provider và component fixture ở cấp tích hợp.

## 9. Kiểm tra trường hợp B về trước A với `mergeMap`

Nếu A mất nhiều thời gian còn B rất nhanh, `mergeMap` **không giữ thứ tự output theo Actions**.

### 9.1. Marble test result đảo thứ tự

```ts
// merge-order.spec.ts
import { mergeMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('mergeMap phát B trước A nếu B hoàn thành trước', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$ = hot('-a-b-----|', {
      a: 'A', b: 'B'
    });
    const slowA$ = cold('------x|', { x: 'A' });
    const fastB$ = cold('-x|', { x: 'B' });

    const result$ = actions$.pipe(
      mergeMap(key => key === 'A' ? slowA$ : fastB$)
    );

    expectObservable(result$).toBe(
      '----b--a-|',
      { a: 'A', b: 'B' }
    );
    expectSubscriptions(slowA$.subscriptions).toBe('-^------!');
    expectSubscriptions(fastB$.subscriptions).toBe('---^-!');
  });
});
```

A subscribe frame 1, next frame 7. B subscribe frame 3, next frame 4. Vì vậy output B ở frame 4 rồi A frame 7. Nếu result A/B đều update **cùng một `state.items` global**, result A có thể ghi đè danh sách mới hơn từ B. Với GET latest-only, `switchMap` hoặc guard theo request ID phù hợp hơn.

### 9.2. `mergeMap` vẫn đúng cho thao tác độc lập

Nếu A cập nhật task t-1, B cập nhật task t-2 và hai task **không phụ thuộc nhau**, cả hai có thể chạy song song; reducer upsert kết quả vào `entities[task.id]`. Nhưng nếu A/B đều sửa **cùng task**, chỉ dùng `mergeMap` không bảo đảm thứ tự version; cần policy theo entity, server optimistic concurrency và ACK.

### 9.3. Response order khác commit order của server

Ngay cả khi client nhìn thấy response B trước response A, backend có thể đã commit A trước hoặc sau B. Marble test kiểm tra **các notification đến client**. Nó không mô phỏng lock, transaction, replication hay race trên database. Không dùng test RxJS để kết luận server nhất định đã thực hiện lệnh nào trước.

## 10. `mergeMap(project, concurrency)`: kiểm tra giới hạn song song

`mergeMap` có thể nhận **tham số concurrency** để giới hạn tối đa số inner subscriptions đang active:

```ts
// Fragment cho một pipeline thao tác độc lập.
actions$.pipe(
  ofType(loadOneRequested),
  mergeMap(
    action => api.loadOne(action.taskId),
    2 // Tối đa hai inner subscriptions cùng lúc.
  )
);
```

Đây là fragment minh họa: `loadOneRequested` và `api.loadOne` phải được khai báo trong feature cụ thể. Ý nghĩa chính là **không có quá hai inner subscriptions cùng active trong pipeline này**, không phải “cứ hai actions thì tự gom thành một HTTP request”.

### 10.1. Marble test ba action A/B/C, giới hạn hai slots

```ts
// merge-concurrency.spec.ts
import { mergeMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('mergeMap concurrency=2 để C chờ slot trống', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$ = hot('-abc--------|', {
      a: 'A', b: 'B', c: 'C'
    });
    const a$ = cold('----x|', { x: 'A' });
    const b$ = cold('----x|', { x: 'B' });
    const c$ = cold('----x|', { x: 'C' });

    const result$ = actions$.pipe(
      mergeMap(key => {
        if (key === 'A') return a$;
        if (key === 'B') return b$;
        return c$;
      }, 2)
    );

    expectObservable(result$).toBe(
      '-----ab---c-|',
      { a: 'A', b: 'B', c: 'C' }
    );
    expectSubscriptions(a$.subscriptions).toBe('-^----!');
    expectSubscriptions(b$.subscriptions).toBe('--^----!');
    expectSubscriptions(c$.subscriptions).toBe('------^----!');
  });
});
```

A bắt đầu t1 và complete t6. B bắt đầu t2, complete t7. C đến t3 nhưng **hai slot đang bận**, nên chưa subscribe; khi A complete t6, C bắt đầu, phát t10, complete t11. Outer complete t12. Test này trực tiếp chứng minh **concurrency limit** bằng subscription của C.

### 10.2. Bị giới hạn concurrency không đồng nghĩa FIFO theo response

Khi A/B chạy song song, ai phát result trước tùy thời gian API. `mergeMap(project,2)` chỉ queue **các action chưa có slot**. Nó không sắp xếp response theo thứ tự action như `concatMap`. Nếu nghiệp vụ cần giữ thứ tự update tuyệt đối, hãy chọn serial queue hoặc guard/rules khác.

### 10.3. Backpressure và queue dài

Nếu một burst có 10.000 actions và concurrency=2, phần còn lại có thể chờ rất lâu trong bộ nhớ. Giới hạn concurrency **không tự giải quyết backpressure**. Có thể cần:

- Chặn/gom input có thể mất (telemetry, preview).
- Batch các thao tác bằng `bufferTime/bufferCount` nếu contract cho phép.
- Queue bền vững bên ngoài client nếu mọi command phải tồn tại sau reload.
- Theo dõi backlog, timeouts, retries, cancel theo scope.

Một `Subject`/NgRx Actions Observable không phải message broker bền vững. Không hứa “mọi command sẽ được lưu mãi” nếu tab bị đóng giữa chừng.

## 11. `concatMap` cho Save: giữ mọi command và xử lý lần lượt

Nếu một người dùng sửa cùng một form theo nhiều bước và **mọi command đều phải được gửi tới server theo thứ tự**, `concatMap` là một lựa chọn. Mỗi action mang **snapshot draft** và `commandId` tại thời điểm dispatch, không đọc một form mutable sau khi action đã vào queue.

### 11.1. SaveEffects với lỗi được bắt trong inner

```ts
// save.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, concatMap, map, of } from 'rxjs';
import { TasksApi } from './tasks-api.service';
import {
  saveRequested, saveSucceeded, saveFailed
} from './tasks.actions';

@Injectable()
export class SaveEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(TasksApi);

  readonly save$ = createEffect(() => this.actions$.pipe(
    ofType(saveRequested),
    concatMap(command =>
      this.api.save(
        command.taskId,
        command.draft,
        command.expectedVersion,
        command.commandId
      ).pipe(
        map(task => saveSucceeded({
          commandId: command.commandId,
          task
        })),
        catchError(() => of(saveFailed({
          commandId: command.commandId,
          message: 'Không lưu được thay đổi'
        })))
      )
    )
  ));
}
```

Ở đây, **Save A lỗi cũng phải hoàn tất inner** (sau khi phát `saveFailed`) để B trong queue được bắt đầu. Nếu một request bị treo vô hạn, B vẫn bị chặn; vì vậy hệ thống thật cần deadline, xử lý conflict, hủy queue hoặc cơ chế retry theo nghiệp vụ.

### 11.2. Marble test typed SaveEffects: B chưa được subscribe khi A active

```ts
// save.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Observable } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';
import { TasksApi } from './tasks-api.service';
import { SaveEffects } from './save.effects';
import {
  saveRequested, saveSucceeded
} from './tasks.actions';
import { Task } from './tasks.models';

describe('SaveEffects: serial command queue', () => {
  let actions$: Observable<Action>;
  let api: jasmine.SpyObj<TasksApi>;
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((a, e) => {
      expect(a).toEqual(e);
    });
    api = jasmine.createSpyObj<TasksApi>(
      'TasksApi', ['search', 'save']
    );
    TestBed.configureTestingModule({
      providers: [
        SaveEffects,
        provideMockActions(() => actions$),
        { provide: TasksApi, useValue: api }
      ]
    });
  });

  it('không mất B và chờ A complete rồi mới subscribe B', () => {
    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const a = saveRequested({
        taskId: 't-1',
        draft: { title: 'Bản A', done: false },
        commandId: 'cmd-a',
        expectedVersion: 1
      });
      const b = saveRequested({
        taskId: 't-2',
        draft: { title: 'Bản B', done: true },
        commandId: 'cmd-b',
        expectedVersion: 4
      });
      const savedA: Task = {
        id: 't-1', title: 'Bản A', done: false, version: 2
      };
      const savedB: Task = {
        id: 't-2', title: 'Bản B', done: true, version: 5
      };

      actions$ = hot('-a-b-----|', { a, b });
      const saveA$ = cold('----x|', { x: savedA });
      const saveB$ = cold('--x|', { x: savedB });
      api.save.and.callFake(taskId =>
        taskId === 't-1' ? saveA$ : saveB$
      );

      const effects = TestBed.inject(SaveEffects);
      expectObservable(effects.save$).toBe(
        '-----s--t|',
        {
          s: saveSucceeded({
            commandId: 'cmd-a', task: savedA
          }),
          t: saveSucceeded({
            commandId: 'cmd-b', task: savedB
          })
        }
      );
      expectSubscriptions(saveA$.subscriptions).toBe('-^----!');
      expectSubscriptions(saveB$.subscriptions).toBe('------^--!');
    });
  });
});
```

Kết quả A phát t5, A complete t6. B mới subscribe t6 và phát t8; output complete t9. Test này bảo vệ hai điều **khác nhau**: cả hai commands có result, và B **không được subscribe trước khi A complete**.

### 11.3. Nếu hai saves cùng sửa một task?

Không nên suy rằng `concatMap` tự giải quyết version. Ví dụ command A có `expectedVersion=4` và command B đã được dispatch ngay sau A **cũng có version=4**. Sau khi A được server chấp nhận lên version 5, B có thể bị từ chối `409/412` vì version đã cũ.

Các lựa chọn đúng theo nghiệp vụ:

- B được hình thành **sau ACK của A**, dùng version mới.
- Queue lưu **intent** và lấy revision hiện hành khi gửi từng command (cần contract rõ; đừng thay payload người dùng ngầm).
- Backend cung cấp sequence/idempotency/merge semantics cho nhiều chỉnh sửa.
- Nếu B là bản thay thế A và chỉ snapshot mới nhất cần lưu, cân nhắc một cơ chế **coalescing draft** có ACK rõ, không tự suy rằng unsubscribe request ghi sẽ rollback server.

Test phải bao gồm **version conflict**, không chỉ happy path của `concatMap`.

### 11.4. Failure A không được làm mất B

Ngoài test cả hai success, cần một test A lỗi rồi B success. Vì `catchError` ở inner, result phải là `saveFailed(cmd-a)` rồi `saveSucceeded(cmd-b)`. Nếu ngược lại, `catchError` đặt ngoài có thể complete entire queue hoặc bỏ các lệnh còn chờ.

## 12. `exhaustMap` cho một lượt submit/load: bỏ action tới khi rảnh

Ví dụ: một nút **Gửi biểu mẫu** không muốn xử lý click thứ hai khi request đầu đang active. Nếu nghiệp vụ cho phép **bỏ click dư**, `exhaustMap` là một cách. Nhưng nếu action B là “thay đổi nội dung đơn” quan trọng thì **không được bỏ** B.

### 12.1. RefreshEffects dạng exclusive-flow

```ts
// refresh.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, exhaustMap, map, of } from 'rxjs';
import { TasksApi } from './tasks-api.service';
import {
  refreshRequested, refreshSucceeded, refreshFailed
} from './tasks.actions';

@Injectable()
export class RefreshEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(TasksApi);

  readonly refresh$ = createEffect(() => this.actions$.pipe(
    ofType(refreshRequested),
    exhaustMap(action =>
      this.api.search(action.scopeId, action.query).pipe(
        map(tasks => refreshSucceeded({
          scopeId: action.scopeId,
          query: action.query,
          requestId: action.requestId,
          tasks
        })),
        catchError(() => of(refreshFailed({
          scopeId: action.scopeId,
          query: action.query,
          requestId: action.requestId,
          message: 'Không làm mới được danh sách'
        })))
      )
    )
  ));
}
```

**Ranh giới quan trọng:** Đây là **phương án độc lập cho một flow refresh-only**. Không nên đồng thời đăng ký `SearchEffects` và `RefreshEffects` để cả hai **tự cập nhật cùng một danh sách** mà không thống nhất ownership: một Effect không tự hủy request của Effect khác. Nếu search, refresh, route change cùng tác động một read model, hãy hợp nhất các intents vào **một pipeline có concurrency policy chung** hoặc có request ID/state guard phù hợp.

### 12.2. Marble test: A được giữ, B bị bỏ, C chạy sau A

```ts
// exhaust-mapping.spec.ts
import { exhaustMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('exhaustMap bỏ B nhưng chấp nhận C khi A complete', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$ = hot('-a-b---c-----|', {
      a: 'A', b: 'B', c: 'C'
    });
    const a$ = cold('----x|', { x: 'A' });
    const b$ = cold('----x|', { x: 'B' });
    const c$ = cold('----x|', { x: 'C' });
    const result$ = actions$.pipe(
      exhaustMap(key => {
        if (key === 'A') return a$;
        if (key === 'B') return b$;
        return c$;
      })
    );

    expectObservable(result$).toBe(
      '-----a-----c-|',
      { a: 'A', c: 'C' }
    );
    expectSubscriptions(a$.subscriptions).toBe('-^----!');
    expectSubscriptions(b$.subscriptions).toBe([]);
    expectSubscriptions(c$.subscriptions).toBe('-------^----!');
  });
});
```

A bắt đầu t1, complete t6. B tới t3 khi A active nên bị bỏ, không subscribe. C tới t7 khi không còn inner active, nên được subscribe và phát t11. Nếu B là event quan trọng, test này sẽ **phơi bày việc B bị mất theo design**, không phải lỗi ngẫu nhiên.

### 12.3. Exclude duplicate chỉ trong lúc busy

`exhaustMap` không phải `distinctUntilChanged` và không nhớ rằng action B giống A. Khi A complete, một action C mới có cùng payload vẫn được xử lý. Nếu muốn ngăn lặp theo idempotency key dù qua nhiều lượt, phải có **policy khác** (Store state, backend key, cache/status).

### 12.4. Hành vi sau lỗi

Lỗi inner được bắt, map sang result action và inner complete, nên `exhaustMap` có thể nhận action **tiếp theo phát sau đó**. Action đã bị bỏ trong lúc inner lỗi/chưa complete **không tự được replay**.

## 13. Chọn operator theo yêu cầu nghiệp vụ, không theo HTTP verb máy móc

| User intent | Khi action đến sát nhau | Policy thường phù hợp | Điều phải test |
| --- | --- | --- | --- |
| Search “a” rồi “ab” | “a” không còn hữu ích | `switchMap` | A canceled, B accepted, không stale result. |
| Chuyển tab/route, GET cũ chưa trả | Chỉ tab mới cần render | `switchMap` + scope guard | Request cũ không ghi view mới. |
| Mỗi click Save là một command cần thử | Không được mất B | `concatMap` | Cả A/B được subscribe, thứ tự rõ. |
| Nhiều product IDs độc lập | Có thể chạy song song | `mergeMap` giới hạn N | Max N subscriptions active, reducer upsert đúng entity. |
| Nhấn Refresh liên tiếp, click dư được phép bỏ | Chỉ một request active | `exhaustMap` | B không subscribe khi A active; C sau A được nhận. |
| User phải được phép “yêu cầu refresh lại” trong lúc đang tải | Không được bỏ request mới | `switchMap` hoặc queue, theo contract | B có chạy/hủy A như đã thiết kế. |
| Upload lớn vẫn tiếp tục khi rời view | Request có owner dài hạn hơn | Facade/service/feature owner riêng | Destroy view không hủy upload trái ý muốn. |
| PATCH có thể commit dù mất ACK | Không tự retry/hủy mù | Command flow + idempotency/version | Backend ACK, conflict, retry safety. |
| Ghi analytics độc lập | Có thể bỏ/gom theo chính sách telemetry | `mergeMap`/buffer/throttle | Concurrency limit và dropped-event policy. |

**Lưu ý:** `concatMap`/`mergeMap`/`exhaustMap` không quyết định việc server có idempotent hay không. Những operator này **chỉ** điều phối Observable của client.

## 14. Kiểm thử reducer không áp dụng stale success

Một lỗi phổ biến là Effect phát result actions chính xác trong happy path, nhưng reducer lại nhận một **success từ request cũ** (do cache, another effect, hydration hoặc công cụ test tự dispatch) và ghi đè query mới. `switchMap` chỉ kiểm soát **inner subscriptions của Effect chứa nó**; reducer phải có **invariant riêng** nếu cùng state có nhiều nguồn cập nhật.

### 14.1. State phân biệt query và active request

```ts
// tasks-page.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { Task, TaskQuery } from './tasks.models';
import {
  searchRequested, searchSucceeded, searchFailed
} from './tasks.actions';

export interface TasksPageState {
  readonly scopeId: string | null;
  readonly query: string;
  readonly activeRequestId: string | null;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly tasks: readonly Task[];
  readonly errorMessage: string | null;
}

export const initialTasksPageState: TasksPageState = {
  scopeId: null,
  query: '',
  activeRequestId: null,
  status: 'idle',
  tasks: [],
  errorMessage: null
};

function matchesActive(
  state: TasksPageState,
  result: TaskQuery
): boolean {
  return state.activeRequestId === result.requestId &&
    state.scopeId === result.scopeId &&
    state.query === result.query;
}

export const tasksPageReducer = createReducer(
  initialTasksPageState,

  on(searchRequested, (state, action): TasksPageState => ({
    ...state,
    scopeId: action.scopeId,
    query: action.query,
    activeRequestId: action.requestId,
    status: 'loading',
    errorMessage: null,
    // Policy demo: bỏ list cũ khi query đổi, tránh hiểu nhầm.
    tasks: []
  })),

  on(searchSucceeded, (state, action): TasksPageState => {
    if (!matchesActive(state, action)) return state;
    return {
      ...state,
      activeRequestId: null,
      status: 'success',
      tasks: action.tasks.map(task => ({ ...task })),
      errorMessage: null
    };
  }),

  on(searchFailed, (state, action): TasksPageState => {
    if (!matchesActive(state, action)) return state;
    return {
      ...state,
      activeRequestId: null,
      status: 'error',
      errorMessage: action.message
    };
  })
);
```

Policy ví dụ **xóa tasks cũ khi bắt đầu query mới**. Một UI khác có thể giữ cache và thêm `lastLoadedQuery` để gắn nhãn stale data, nhưng không được trình bày dữ liệu của A là dữ liệu mới của B.

### 14.2. Test reducer khi B bắt đầu trước result A

```ts
// tasks-page.reducer.spec.ts
import {
  tasksPageReducer, initialTasksPageState
} from './tasks-page.reducer';
import {
  searchRequested, searchSucceeded, searchFailed
} from './tasks.actions';
import { Task } from './tasks.models';

describe('Tasks page reducer: request identity guard', () => {
  const resultA: readonly Task[] = [
    { id: 't-a', title: 'A cũ', done: false, version: 1 }
  ];
  const resultB: readonly Task[] = [
    { id: 't-b', title: 'B mới', done: true, version: 2 }
  ];

  const requestA = searchRequested({
    scopeId: 'page-1', query: 'a', requestId: 'r-a'
  });
  const requestB = searchRequested({
    scopeId: 'page-1', query: 'ab', requestId: 'r-b'
  });

  it('bỏ success A khi B đang active', () => {
    const afterA = tasksPageReducer(
      initialTasksPageState, requestA
    );
    const afterB = tasksPageReducer(afterA, requestB);

    const afterStaleA = tasksPageReducer(
      afterB,
      searchSucceeded({
        scopeId: 'page-1',
        query: 'a',
        requestId: 'r-a',
        tasks: resultA
      })
    );

    expect(afterStaleA).toBe(afterB); // No-op thật, không copy.
    expect(afterStaleA.activeRequestId).toBe('r-b');
    expect(afterStaleA.status).toBe('loading');
    expect(afterStaleA.tasks).toEqual([]);

    const afterValidB = tasksPageReducer(
      afterStaleA,
      searchSucceeded({
        scopeId: 'page-1',
        query: 'ab',
        requestId: 'r-b',
        tasks: resultB
      })
    );
    expect(afterValidB.status).toBe('success');
    expect(afterValidB.activeRequestId).toBeNull();
    expect(afterValidB.tasks.map(t => t.id)).toEqual(['t-b']);
  });

  it('bỏ failure A khi B đang active', () => {
    const started = tasksPageReducer(
      tasksPageReducer(initialTasksPageState, requestA),
      requestB
    );
    const afterStaleFailure = tasksPageReducer(
      started,
      searchFailed({
        scopeId: 'page-1',
        query: 'a',
        requestId: 'r-a',
        message: 'Lỗi của request A'
      })
    );

    expect(afterStaleFailure).toBe(started);
    expect(afterStaleFailure.status).toBe('loading');
    expect(afterStaleFailure.errorMessage).toBeNull();
  });
});
```

Nếu reducer không guard `requestId/query/scopeId`, `searchSucceeded(A)` có thể ghi đè `tasks` khi B đang active. `switchMap` giúp không có action stale từ chính Effect trong happy path, nhưng reducer guard vẫn là **defense-in-depth** khi state có nhiều nguồn result hoặc test dispatch trực tiếp.

### 14.3. Reducer guard không thay thế cancellation

Giả sử hai HTTP GET cùng chạy theo `mergeMap` và reducer có request ID guard. State cuối vẫn đúng B, nhưng **A không hề bị hủy**, có thể tốn bandwidth và backend resources. Vì vậy:

- Test Effect: **A subscription cancelled** khi cần latest-only.
- Test Reducer: **stale action bị bỏ** nếu vẫn đến.
- Test Integration: **GET A canceled và state hiện B**.

Ba assertion bảo vệ **ba lớp độc lập**.

### 14.4. RequestId phải duy nhất trong đúng scope

Ví dụ dùng `requestId:'r-a'` và `'r-b'` để học dễ đọc. Trong thực tế, generator request ID cần tránh trùng giữa những request có thể đồng thời trong cùng owner. Nếu logout/user switch, cần reset/cách ly theo auth scope. `scopeId` ở client không thay thế **quyền xem do server xác thực**.

## 15. Kiểm thử NgRx Effect với HTTP thực ở phía client

Mock API + `cold` chứng minh semantics RxJS, nhưng không xác nhận API thực sự gửi đúng URL/params, request nào bị hủy ở `HttpClient` hoặc có bao nhiêu HTTP requests thật được tạo. `HttpTestingController` đưa ra một tầng kiểm thử bổ sung, **không cần server thực**.

### 15.1. Setup sử dụng Actions Subject và HTTP testing backend

```ts
// search-http.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';
import { SearchEffects } from './search.effects';
import { Task } from './tasks.models';
import {
  searchRequested, searchSucceeded, searchFailed
} from './tasks.actions';

describe('SearchEffects + HttpTestingController', () => {
  let actions$: Subject<Action>;
  let effects: SearchEffects;
  let http: HttpTestingController;

  const tasksB: readonly Task[] = [
    { id: 't-b', title: 'B mới', done: false, version: 1 }
  ];

  beforeEach(() => {
    actions$ = new Subject<Action>();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        SearchEffects,
        provideMockActions(() => actions$)
      ]
    });
    effects = TestBed.inject(SearchEffects);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    actions$.complete();
    http.verify({ ignoreCancelled: true });
  });

  it('GET A canceled khi search B; chỉ phát result B', () => {
    const results: Action[] = [];
    const subscription = effects.search$.subscribe(action => {
      results.push(action);
    });

    actions$.next(searchRequested({
      scopeId: 'page-1', query: 'a', requestId: 'r-a'
    }));
    const first = http.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/tasks' &&
      request.params.get('scopeId') === 'page-1' &&
      request.params.get('q') === 'a'
    );
    expect(first.cancelled).toBeFalse();

    actions$.next(searchRequested({
      scopeId: 'page-1', query: 'ab', requestId: 'r-b'
    }));
    expect(first.cancelled).toBeTrue();

    const second = http.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/tasks' &&
      request.params.get('scopeId') === 'page-1' &&
      request.params.get('q') === 'ab'
    );
    second.flush(tasksB);

    expect(results).toEqual([
      searchSucceeded({
        scopeId: 'page-1',
        query: 'ab',
        requestId: 'r-b',
        tasks: tasksB
      })
    ]);
    subscription.unsubscribe();
    // Không flush request A đã bị hủy.
  });

  it('GET lỗi 503 rồi search tiếp vẫn phát success', () => {
    const results: Action[] = [];
    const subscription = effects.search$.subscribe(action => {
      results.push(action);
    });

    actions$.next(searchRequested({
      scopeId: 'page-1',
      query: 'broken',
      requestId: 'r-1'
    }));
    http.expectOne(req =>
      req.url === '/api/tasks' &&
      req.params.get('q') === 'broken'
    ).flush('Unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    actions$.next(searchRequested({
      scopeId: 'page-1',
      query: 'working',
      requestId: 'r-2'
    }));
    http.expectOne(req =>
      req.url === '/api/tasks' &&
      req.params.get('q') === 'working'
    ).flush(tasksB);

    expect(results).toEqual([
      searchFailed({
        scopeId: 'page-1',
        query: 'broken',
        requestId: 'r-1',
        message: 'Không tải được công việc'
      }),
      searchSucceeded({
        scopeId: 'page-1',
        query: 'working',
        requestId: 'r-2',
        tasks: tasksB
      })
    ]);
    subscription.unsubscribe();
  });
});
```

**Vì sao không cung cấp `provideEffects(SearchEffects)` trong test này?** Vì ta **chủ động subscribe `effects.search$`** để thu result actions. Nếu đồng thời đăng ký Effects runner có thể có một consumer thứ hai của Effect, tạo HTTP trùng và làm test khó hiểu. Trong integration test qua Store/runner, hãy để Effects runner sở hữu subscription và assert state/Actions ở cấp phù hợp.

### 15.2. `HttpTestingController` xác nhận điều gì?

`TestRequest.cancelled===true` nghĩa là client subscription của request đó bị cancel. Nó **không** chứng minh backend chưa nhận GET, không chứng minh server rollback và không đảm bảo mọi upstream cache/proxy không xử lý request.

`http.verify({ignoreCancelled:true})` hữu ích khi test có request intentionally canceled. Nó kiểm tra request chưa xử lý còn lại sau khi bỏ qua các request đã cancel. Không `flush` trên một request đã canceled; nếu muốn mô phỏng một result stale **ngoài** HTTP pipeline đã unsubscribe, hãy dispatch một `searchSucceeded(A)` trực tiếp trong reducer test (mục 14).

### 15.3. Test HTTP Save queue: GET và PATCH không có cùng policy

`SaveEffects` dùng `concatMap`; B không được tạo PATCH cho tới khi A complete. Test riêng:

```ts
// save-http.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';
import { SaveEffects } from './save.effects';
import { saveRequested, saveSucceeded } from './tasks.actions';

it('Save B đợi server ACK của A rồi mới gửi PATCH', () => {
  const actions$ = new Subject<Action>();
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      SaveEffects,
      provideMockActions(() => actions$)
    ]
  });
  const effects = TestBed.inject(SaveEffects);
  const http = TestBed.inject(HttpTestingController);
  const results: Action[] = [];
  const sub = effects.save$.subscribe(action => results.push(action));

  actions$.next(saveRequested({
    taskId: 't-1', commandId: 'cmd-a', expectedVersion: 1,
    draft: { title: 'A', done: false }
  }));
  const first = http.expectOne(req =>
    req.method === 'PATCH' &&
    req.url === '/api/tasks/t-1' &&
    req.headers.get('If-Match') === '1' &&
    req.headers.get('Idempotency-Key') === 'cmd-a'
  );

  actions$.next(saveRequested({
    taskId: 't-2', commandId: 'cmd-b', expectedVersion: 1,
    draft: { title: 'B', done: true }
  }));

  // First đã được match; B vẫn trong queue, chưa tạo HTTP.
  http.expectNone(req =>
    req.method === 'PATCH' &&
    req.url === '/api/tasks/t-2'
  );

  const taskA = {
    id: 't-1', title: 'A', done: false, version: 2
  };
  first.flush(taskA);

  const second = http.expectOne(req =>
    req.method === 'PATCH' &&
    req.url === '/api/tasks/t-2'
  );
  expect(second.request.body).toEqual({
    title: 'B', done: true
  });
  const taskB = {
    id: 't-2', title: 'B', done: true, version: 2
  };
  second.flush(taskB);

  expect(results).toEqual([
    saveSucceeded({ commandId: 'cmd-a', task: taskA }),
    saveSucceeded({ commandId: 'cmd-b', task: taskB })
  ]);

  sub.unsubscribe();
  actions$.complete();
  http.verify();
});
```

Đoạn test dùng hai **task IDs khác nhau** để không vô tình kiểm thử conflict version của cùng entity. Nếu cả A/B cùng sửa `t-1` với `If-Match=1`, server hợp lệ có thể từ chối B sau khi A tăng version lên 2; đó là một bài test **conflict** riêng, không phải lỗi của `concatMap`.

### 15.4. `exhaustMap` test qua số requests

Với `RefreshEffects`, giữ GET A pending, dispatch refresh B và dùng `http.expectNone` để xác nhận **B không tạo request**. Sau khi flush A, dispatch refresh C và bắt GET C. Không chỉ assert `results` thiếu B: test request count giúp phân biệt “không tạo B” với “tạo B rồi bỏ result”.

## 16. Scope của concurrency: nhiều màn hình có thể cùng phát action

`SearchEffects` ở mục 7 có một `switchMap` **trên stream Actions toàn cục**. Nếu hai tab độc lập đều dispatch `searchRequested`, request của tab B có thể hủy request của tab A:

```text
Actions toàn app:
    Search(scope=left,  query="ghế") ── GET left active
    Search(scope=right, query="bàn") ── switchMap hủy GET left

Kết quả:
    right có data, left không có data dù không đổi query.
```

Đây không phải lỗi của RxJS; nó là **sai ranh giới owner** khi áp dụng latest-only một cách global.

### 16.1. Hai cấp điều phối cần phân biệt

- **Latest-only toàn app:** hợp lệ nếu chỉ có một trang tìm kiếm active và điều hướng mới luôn thay thế trang cũ.
- **Latest-only cho từng scope:** hợp lệ khi có nhiều panels/tabs; query mới trong scope A chỉ hủy GET trước của A, không ảnh hưởng B.
- **Per-entity serial:** Save nhiều task IDs có thể không cần queue global; queue **theo task ID** nếu yêu cầu thứ tự chỉ trong cùng entity.

Các lớp concurrency có thể là **global**, **per route instance**, **per user/tenant**, **per entity key** hoặc **per command type**. Test cần nêu **key** rõ.

### 16.2. Pure RxJS ví dụ partition theo scope

Đoạn dưới chứng minh semantics với một Actions Observable **hữu hạn dành cho test**:

```ts
// scoped-switch.spec.ts
import { groupBy, mergeMap, switchMap, map } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

interface QueryAction {
  readonly scope: 'left' | 'right';
  readonly query: string;
}

it('switchMap riêng từng scope, không cross-cancel', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$ = hot('-a-b------|', {
      a: { scope: 'left', query: 'ghế' } as QueryAction,
      b: { scope: 'right', query: 'bàn' } as QueryAction
    });
    const left$ = cold('------x|', { x: 'left-data' });
    const right$ = cold('--x|', { x: 'right-data' });

    const result$ = actions$.pipe(
      groupBy(action => action.scope),
      mergeMap(scope$ =>
        scope$.pipe(
          switchMap(action =>
            (action.scope === 'left' ? left$ : right$).pipe(
              map(value => action.scope + ':' + value)
            )
          )
        )
      )
    );

    // right next frame 5, left next frame 7.
    expectObservable(result$).toBe(
      '-----r-l--|',
      {
        r: 'right:right-data',
        l: 'left:left-data'
      }
    );
    expectSubscriptions(left$.subscriptions).toBe('-^------!');
    expectSubscriptions(right$.subscriptions).toBe('---^--!');
  });
});
```

Test này cho thấy GET trái không bị hủy bởi action phải; hai scope có hai inner streams riêng. **Quan trọng với production:** `groupBy` không tự thu hồi group khi Actions root sống mãi. Nếu có hàng nghìn scope IDs sinh rồi bỏ, các nhóm có thể lưu lâu gây leak. Cần cơ chế **duration/close theo scope**, hoặc kiến trúc feature/component-scoped owner phù hợp, đồng thời test cleanup. Đoạn trên chỉ là **mô hình hóa concurrency key** với source hữu hạn, không phải một Effect root-scoped hoàn chỉnh.

### 16.3. Test cross-scope phải nằm trong bộ regression

Ngay cả khi một Effect chỉ dùng cho một view hôm nay, ứng dụng có thể mở thêm **side panel hoặc modal** sau này. Có test A/B khác scope sẽ bắt regression “bấm tìm trong modal làm trang chính mất data”. Nếu hiệu năng hoặc tenant isolation quan trọng, test thêm **scope closed/cancellation** và **auth reset**.

### 16.4. Tránh dùng ngẫu nhiên `groupBy` cho Save

Queue per entity có thể dùng `groupBy(taskId)` + `concatMap` trong từng nhóm, nhưng phải xử lý lifetime, error trong inner, backpressure và cleanup nhóm. Không chỉ đặt `groupBy` để giải quyết đồng bộ state rồi bỏ qua bộ nhớ và thứ tự ACK. Nếu một domain yêu cầu **global serial** (ví dụ thay đổi thứ tự trong một danh sách), per-task grouping có thể phá bất biến toàn cục.

## 17. Debounce trước switchMap: action đến nhưng cancellation bị trì hoãn

Live search thường thêm `debounceTime(300)` trước `switchMap`:

```ts
// Fragment trong search Effect:
this.actions$.pipe(
  ofType(searchRequested),
  debounceTime(300),
  switchMap(action => this.api.search(
    action.scopeId, action.query
  ))
);
```

Hợp đồng của pipeline trên là **chỉ khi action mới vượt qua debounce thì `switchMap` mới hủy inner cũ**. Nếu GET A đã active, action B đến **chưa tự cancel A ngay**: B còn chờ debounce.

### 17.1. Timeline: A active, B vừa đến

```text
t=0      Action A đã qua debounce → GET A bắt đầu.
t=100    Người dùng đổi query, Action B tới trước debounce.
t=250    GET A có thể trả; B vẫn đang chờ debounce.
t=400    B qua debounce → switchMap mới hủy GET A nếu còn.
```

Nếu UI cần “input mới tới là kết quả cũ tuyệt đối không được hiển thị”, nên **cancel trước debounce**, hoặc giữ draft query để không render result sai.

### 17.2. Hai cấu trúc khác nhau

**A. Debounce trước switchMap:**

```ts
actions$.pipe(
  debounceTime(300),
  switchMap(action => api.search(action.query))
);
```

**B. Nhận action trước, hủy inner cũ rồi mới chờ timer:**

```ts
actions$.pipe(
  switchMap(action =>
    timer(300).pipe(
      switchMap(() => api.search(action.query))
    )
  )
);
```

Hai fragments giả định `actions$`, `api` và `timer` đã được import/phụ thuộc rõ. Bảo đảm **query mới hủy cả timer lẫn GET cũ ngay lúc action đến** thuộc cấu trúc B, vì `switchMap` ngoài cùng nhận B ngay. Tuy nhiên đây là semantics **bỏ action cũ**; không dùng nó cho Save command cần phải xử lý hết.

### 17.3. Marble test cho cửa sổ debounce và GET

```ts
// debounce-cancellation.spec.ts
import { debounceTime, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('debounce trì hoãn việc switchMap hủy request A', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    // A frame 1, B frame 6.
    const actions$ = hot('-a----b-------|', {
      a: 'A', b: 'B'
    });
    const a$ = cold('------x|', { x: 'A-result' });
    const b$ = cold('-x|', { x: 'B-result' });

    const result$ = actions$.pipe(
      debounceTime(3, scheduler),
      switchMap(value => value === 'A' ? a$ : b$)
    );

    // A qua debounce ở frame 4, B qua debounce frame 9.
    // A bị hủy frame 9, trước next dự kiến frame 10.
    // B next frame 10; outer complete frame 14.
    expectObservable(result$).toBe(
      '----------b---|',
      { b: 'B-result' }
    );
    expectSubscriptions(a$.subscriptions).toBe('----^----!');
    expectSubscriptions(b$.subscriptions).toBe('---------^-!');
  });
});
```

Khi B **tới** ở frame 6, A **vẫn active** tới frame 9. Test subscriptions chứng minh cửa sổ này; nếu yêu cầu nghiệp vụ là cancel ngay frame 6, phải đổi cấu trúc pipeline và expected subscriptions.

### 17.4. Thay đổi từ khóa và lệnh Refresh không nên có cùng debounce policy

Một nút **Refresh** thường phải tạo GET với params hiện hành ngay, ngay cả khi params không đổi. Nếu dùng `distinctUntilChanged` và `debounceTime` cho **cả queryChanged lẫn refreshRequested** mà không phân biệt intent, bạn có thể vô tình:

- Bỏ refresh trùng params.
- Trì hoãn refresh không cần thiết.
- Cancel nhầm Save hoặc request của scope khác.

Hãy phân loại command (ví dụ `{kind:'query',...}` và `{kind:'refresh',...}`) rồi đưa qua một điều phối thống nhất với policy rõ. Test phải có ca **refresh cùng params** và **query mới đến khi GET còn active**.

## 18. Retry và timeout làm concurrency phức tạp hơn

Một GET không chỉ gồm một inner subscription duy nhất nếu có `retry`:

```ts
// Fragment: mỗi request con có timeout, retry tối đa 2 lần.
api.search(scopeId, query).pipe(
  timeout({ first: 500 }),
  retry({
    count: 2,
    delay: () => timer(100)
  })
);
```

**`count:2` là tối đa 2 lần thử lại sau attempt đầu** (tổng 3 attempts), không phải tổng 2 GET. Một action mới có thể đến **trong lúc GET cũ chờ timer retry**; nếu `switchMap` hủy đúng inner, timer retry cũ phải được dọn, không tạo request sau khi query đã đổi.

### 18.1. Test hủy lịch retry của request cũ

```ts
// retry-cancellation.spec.ts
import { retry, switchMap, timer } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('action B hủy timer retry của A', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    // A frame 1, B frame 3, outer complete frame 11.
    const actions$ = hot('-a-b-------|', {
      a: 'A', b: 'B'
    });
    const a$ = cold('-#'); // A errors frame 2.
    const b$ = cold('--x|', { x: 'B' });

    const result$ = actions$.pipe(
      switchMap(key => key === 'A'
        ? a$.pipe(
            retry({
              count: 2,
              delay: () => timer(5, scheduler)
            })
          )
        : b$
      )
    );

    expectObservable(result$).toBe(
      '-----b-----|',
      { b: 'B' }
    );
    expectSubscriptions(a$.subscriptions).toBe('-^!');
    expectSubscriptions(b$.subscriptions).toBe('---^--!');
  });
});
```

Lỗi A xảy ra ở t2, lịch retry dự kiến t7. Nhưng B đến t3 nên `switchMap` unsubscribe toàn bộ inner A **cùng timer chờ retry**. Nếu test thấy A subscribe lần thứ hai ở t7, có lỗi ownership/cancellation.

### 18.2. Đặt `catchError` và `retry` theo đúng tầng

Ví dụ GET latest-only có retry và failure action:

```ts
// Fragment bên trong switchMap(action => ...).
return this.api.search(action.scopeId, action.query).pipe(
  retry({
    count: 2,
    delay: () => timer(100)
  }),
  map(tasks => searchSucceeded({ ...action, tasks })),
  catchError(() => of(searchFailed({
    ...action,
    message: 'GET thất bại sau các lần thử'
  })))
);
```

Chỉ phát failure sau khi đã **dùng hết retry budget**, không dispatch failure ngay sau attempt 1 nếu tiếp tục retry. Nếu cần trạng thái `retrying`/attempt count cho UI, thiết kế telemetry/result action riêng thay vì diễn giải một failure action thành việc retry vẫn đang chạy.

### 18.3. Timeout trước hay sau retry?

```ts
// Timeout từng attempt:
api.search(scopeId, query).pipe(
  timeout({ first: 500 }),
  retry({ count: 2 })
);

// Timeout cho thời gian tới next đầu tiên của toàn chuỗi:
api.search(scopeId, query).pipe(
  retry({ count: 2 }),
  timeout({ first: 500 })
);
```

Hai cấu trúc **khác nghĩa**. Cấu trúc đầu cho mỗi attempt deadline 500 ms nên tổng chờ có thể vượt 500 ms; cấu trúc sau giới hạn thời gian chờ tới emission đầu tiên của **toàn bộ** chain, bao gồm retry delays nếu có. Với stream nhiều emissions, `first` không phải tổng deadline cho toàn bộ tuổi thọ stream.

### 18.4. Không retry mutation một cách mù

Nếu PATCH/POST mất ACK hoặc timeout, server có thể **đã commit**. Retry có thể lặp command nếu backend không có `Idempotency-Key`, unique command IDs, revision/If-Match hoặc status lookup phù hợp. `switchMap` unsubscribe một PATCH **không bảo đảm rollback**. Cần test backend/API contract riêng; TestScheduler chỉ kiểm tra client subscriptions.

## 19. Teardown, route leave và action hủy request trong NgRx Effects

`SearchEffects` được đăng ký với NgRx Effects runner thường có **vòng đời dài hơn một component**. Nếu component phát `searchRequested` rồi bị destroy, không được mặc định nghĩ request sẽ bị hủy chỉ vì component hoặc `AsyncPipe` đã biến mất. **Effect subscription thuộc Effects runner**, không nhất thiết thuộc view gửi action.

### 19.1. Thêm action scopeClosed

Một cơ chế explicit là đưa “owner đã đóng” thành action:

```ts
// Bổ sung vào tasks.actions.ts.
// createAction và props đã được import ở phần khai báo actions.

export const scopeClosed = createAction(
  '[Tasks Page] Scope Closed',
  props<{ readonly scopeId: string }>()
);
```

Sau đó một Effect có thể dừng **inner request** khi action matching scope được dispatch:

```ts
// ScopedSearchEffects: phương án thay thế SearchEffects của mục 7.
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, filter, map, of, switchMap, takeUntil
} from 'rxjs';
import { TasksApi } from './tasks-api.service';
import {
  searchRequested, searchSucceeded,
  searchFailed, scopeClosed
} from './tasks.actions';

@Injectable()
export class ScopedSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(TasksApi);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchRequested),
    switchMap(action =>
      this.api.search(action.scopeId, action.query).pipe(
        takeUntil(this.actions$.pipe(
          ofType(scopeClosed),
          filter(close => close.scopeId === action.scopeId)
        )),
        map(tasks => searchSucceeded({ ...action, tasks })),
        catchError(() => of(searchFailed({
          ...action,
          message: 'Không tải được công việc'
        })))
      )
    )
  ));
}
```

**Quan trọng:** Đây là **một giải pháp thay thế**, không đăng ký đồng thời với `SearchEffects` gốc để xử lý cùng `searchRequested`, vì hai Effects có thể tạo hai GET giống nhau. `ScopedSearchEffects` trên vẫn dùng **global `switchMap`** nên query ở scope khác có thể hủy scope trước; `takeUntil(scopeClosed)` xử lý **rời scope**, không giải quyết **độc lập song song giữa nhiều scope**. Nếu cần nhiều scope cùng active, kết hợp với kiến trúc scope isolation của mục 16.

### 19.2. Integration test hủy request khi scope đóng

```ts
// scoped-search.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';
import { ScopedSearchEffects } from './scoped-search.effects';
import { searchRequested, scopeClosed } from './tasks.actions';

it('scopeClosed đúng owner hủy GET đang chờ', () => {
  const actions$ = new Subject<Action>();
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      ScopedSearchEffects,
      provideMockActions(() => actions$)
    ]
  });

  const effects = TestBed.inject(ScopedSearchEffects);
  const http = TestBed.inject(HttpTestingController);
  const results: Action[] = [];
  const sub = effects.search$.subscribe(action => {
    results.push(action);
  });

  actions$.next(searchRequested({
    scopeId: 'panel-1',
    query: 'rxjs',
    requestId: 'r-1'
  }));
  const pending = http.expectOne(req =>
    req.url === '/api/tasks' &&
    req.params.get('scopeId') === 'panel-1'
  );

  actions$.next(scopeClosed({ scopeId: 'panel-other' }));
  expect(pending.cancelled).toBeFalse();

  actions$.next(scopeClosed({ scopeId: 'panel-1' }));
  expect(pending.cancelled).toBeTrue();
  expect(results).toEqual([]); // Không có success/failure giả.

  sub.unsubscribe();
  actions$.complete();
  http.verify({ ignoreCancelled: true });
});
```

Test bắt được hai lỗi: đóng **scope khác** không được hủy nhầm, và đóng **đúng scope** phải unsubscribe GET. Không dispatch success chỉ vì inner hoàn tất do `takeUntil`.

### 19.3. `finalize` chạy cả khi hủy

```ts
// Fragment trong một inner HTTP request:
return api.search(scopeId, query).pipe(
  finalize(() => {
    // Cleanup/telemetry, KHÔNG dispatch Success ở đây.
  })
);
```

`finalize` chạy khi **complete, error hoặc unsubscribe**. Với `switchMap`, A bị thay bởi B cũng kích hoạt finalize A. Nếu viết “status=success” trong finalize, bạn sẽ báo thành công cho **request bị hủy**.

### 19.4. Unsubscribe khỏi Effect trong unit test khác với destroy component

Trong test isolated, `const sub=effects.search$.subscribe(...)` rồi `sub.unsubscribe()` sẽ dọn inner request do **chính subscription test** sở hữu. Nhưng trong ứng dụng, Effects runner thường là consumer dài hạn hơn. **Destroy component** không tương đương gọi `sub.unsubscribe()` trên Effects runner.

Vì vậy kiểm thử lifecycle phải đặt đúng **người sở hữu subscription**: component-scoped ComponentStore/SignalStore có thể teardown cùng injector, còn global NgRx Effect thường cần explicit cancellation action hoặc policy riêng.

## 20. Đừng để lỗi một inner phá hàng đợi của các action còn lại

Đặt `catchError` trong inner quan trọng với **tất cả** flattening operators, không chỉ `switchMap`. Ví dụ `concatMap` A lỗi trong lúc B đang chờ: A phải phát failure rồi complete để B được bắt đầu.

### 20.1. Test A lỗi nhưng B đang xếp chờ vẫn được xử lý

```ts
// concat-error.spec.ts
import { concatMap, catchError, of } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('concatMap bắt lỗi riêng A và tiếp tục B', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    // A t1, B t3, outer complete t9.
    const actions$ = hot('-a-b-----|', {
      a: 'A', b: 'B'
    });
    const failA$ = cold('----#');   // A lỗi t5.
    const successB$ = cold('--x|', { x: 'B' });

    const result$ = actions$.pipe(
      concatMap(key =>
        (key === 'A' ? failA$ : successB$).pipe(
          catchError(() => of('A-failed'))
        )
      )
    );

    expectObservable(result$).toBe(
      '-----f-b-|',
      { f: 'A-failed', b: 'B' }
    );
    expectSubscriptions(failA$.subscriptions).toBe('-^---!');
    expectSubscriptions(successB$.subscriptions).toBe('-----^--!');
  });
});
```

**Trace:** B đến t3, phải chờ. A lỗi t5; `catchError` biến lỗi thành một value và inner complete ngay t5; B được subscribe t5, phát t7 và complete t8; outer hoàn tất t9. Test kiểm tra cả **failure action không mất** lẫn **B không bị bỏ**.

### 20.2. `mergeMap`: lỗi một inner cũng cần được cô lập

Với `mergeMap`, nếu inner A error mà không catch, **outer Effect có thể error**, kéo theo việc unsubscribe cả B đang chạy. Đặt `catchError` trong từng `api.call(...).pipe` cho phép mỗi operation có result/failure riêng, và những operation độc lập khác tiếp tục.

Nếu failure cần làm dừng **toàn bộ batch**, đó phải là yêu cầu nghiệp vụ explicit (ví dụ atomic operation), không phải hậu quả tình cờ vì quên `catchError`.

### 20.3. `exhaustMap`: lỗi có mở lại quyền nhận click mới không?

Nếu inner A lỗi, nhánh `catchError` phát failure và complete; `exhaustMap` sau đó có thể nhận **action C mới**. Nhưng action B đã tới trong lúc A active vẫn bị bỏ. Test nên có cả ba:

1. A active.
2. B tới và bị bỏ.
3. A lỗi, rồi C tới và được nhận.

Đừng ghi “sau lỗi sẽ tự replay B” vì đó không phải semantics của `exhaustMap`.

### 20.4. Result action nên đủ metadata của lệnh gốc

Nếu một Effect map mọi lỗi thành duy nhất `loadFailed()` không có requestId/scope, reducer không biết lỗi thuộc query nào. Trong dòng action nhanh, lỗi A đến sau B có thể làm B đang loading chuyển sang error. **Hãy giữ request/command identity trong result actions**, và test stale failure giống stale success.

## 21. Các tình huống biên có thể làm test concurrency pass giả

### 21.1. Mock HTTP bằng `of(...)`: inner hoàn tất ngay

Nếu test `exhaustMap` như sau:

```ts
// Đây KHÔNG phải tình huống inner A còn active khi B tới.
const source$ = new Subject<string>();
const results: string[] = [];
const sub = source$.pipe(
  exhaustMap(value => of(value))
).subscribe(value => results.push(value));

source$.next('A'); // Inner of('A') phát và complete đồng bộ.
source$.next('B'); // A đã complete, nên B được nhận.

expect(results).toEqual(['A', 'B']);
sub.unsubscribe();
```

Đoạn trên chỉ là **fragment** cần import `Subject`, `exhaustMap`, `of` từ `rxjs`. Nó chứng minh `exhaustMap` **không phải một bộ lọc action trùng**: chỉ bỏ B khi A **vẫn active**. Nếu mock API bằng `of(result)` thì A có thể complete trước cả khi test phát B, làm test bỏ lỡ concurrency branch.

Để kiểm tra **B bị bỏ**, mock A bằng `Subject` chưa complete hoặc `cold` có độ trễ rõ, rồi phát B trước khi A trả.

### 21.2. Hai action cùng frame không có nghĩa hai HTTP cùng lúc

Marble `-(ab)----|` biểu diễn A và B **cùng một frame ảo**, nhưng operator vẫn xử lý các notifications theo thứ tự trong frame. Với `switchMap`, A có thể được subscribe rồi unsubscribe **ngay trong cùng frame**, trước khi HTTP Observable phát. Với `concatMap`, B có thể queue; với `exhaustMap`, B có thể bị bỏ **nếu A chưa complete**.

Nếu inner A là synchronous `of(x)`, A có thể complete ngay trước khi B được xử lý dù cùng frame, và `exhaustMap` **vẫn nhận B**. Đừng suy từ “hai action cùng timestamp” rằng cả hai inner chắc chắn overlap.

### 21.3. Khác nhau giữa một subscription bị hủy và một request chưa được tạo

| Trường hợp | Có subscribe inner B không? | Điều test nên assert |
| --- | --- | --- |
| `switchMap`: A bị thay bởi B | Có subscribe B ngay | A `!` ở thời điểm B, B `^`. |
| `concatMap`: B đến khi A active | **Chưa**, nhưng B chờ | B `^` tại lúc A complete, không ở lúc action đến. |
| `mergeMap`: B đến khi còn slot | Có subscribe B ngay | A/B overlap trong subscription marbles. |
| `mergeMap` full slots | B chờ slot | B `^` tại lúc một inner kết thúc. |
| `exhaustMap`: B đến khi A active | **Không bao giờ subscribe B** | B subscriptions rỗng, không result. |

Trong `HttpTestingController`, cả “B bị queue” và “B bị drop” đều có thể khiến `expectNone(GET B)` đúng **ngay sau action B**. Phải tiếp tục test sau khi A complete:

- Queue đúng: **B được tạo sau A**.
- Drop đúng: **B vẫn không được tạo** cho tới khi có action C mới.

### 21.4. API spy chỉ kiểm tra lời gọi, không kiểm tra subscription

Trong RxJS, callback `project` có thể gọi một hàm API trả cold Observable khi action được xử lý; nhưng HTTP thật chỉ chạy khi Observable đó được **subscribe**. Với `concatMap`, callback có thể không chạy cho B tới khi có slot, tùy flattening; với một repository có cache/hot stream, lời gọi method không phản ánh chính xác resource lifetime.

Vì vậy kiểm tra theo thứ tự ưu tiên:

1. `expectSubscriptions` cho semantics time-based.
2. `HttpTestingController.expectOne`/`cancelled` cho network request lifecycle.
3. Spy call count khi muốn kiểm tra API method invocation.
4. Result action/state/DOM khi muốn bảo vệ hành vi người dùng.

Một spy pass không thay thế được assertions còn lại.

### 21.5. Không tin thứ tự của HTTP GET nếu không kiểm soát response

Một test sử dụng network thật rồi giả định response A luôn về trước B sẽ flaky. Trong `HttpTestingController`, giữ cả requests pending, `flush` B trước A khi muốn test out-of-order. Nếu A đã bị `switchMap` unsubscribe, nó là **canceled TestRequest**: không flush A; thay vào đó test stale action ở reducer để đảm bảo defense-in-depth.

### 21.6. Request đã được HTTP server nhận có thể còn side effect

HTTP cancellation/timeout chỉ là trạng thái của **consumer client**. Với POST/PATCH, server có thể commit dù consumer unsubscribe, hoặc response bị mất trên đường về. Test marble không chứng minh server transaction rollback. Những assertions đó phải thuộc API contract test, ví dụ kiểm tra idempotency key với backend.

### 21.7. Tránh subscribe effect hai lần trong unit test

`effects.search$` là Observable có side effect khi được subscribe. Nếu bạn vừa đăng ký `provideEffects(SearchEffects)` (Effects runner), vừa `effects.search$.subscribe(...)` để xem result, **hai consumers** có thể tạo **hai HTTP calls** cho một action. Unit test Effect nên dùng **chỉ một consumer test**; integration test qua runner thì quan sát state/actions ở ranh giới Store thay vì subscribe thêm tùy tiện.

### 21.8. Không dùng `finalize` làm bằng chứng thành công

Khi A bị `switchMap` cancel, `finalize` của A vẫn chạy. Khi B lỗi, finalize của B cũng chạy. Khi inner complete thành công, finalize cũng chạy. Nó chỉ hữu ích cho cleanup/telemetry; test “finalize được gọi” **không** chứng minh success/ACK.

## 22. Ma trận kiểm thử NgRx concurrency tối thiểu

| Nhóm | Kịch bản | Công cụ chính | Assertion không thể thiếu |
| --- | --- | --- | --- |
| Pure RxJS | A rồi B trong lúc A active: `switchMap` | `TestScheduler` | A hủy ở B; chỉ result B. |
| Pure RxJS | A rồi B: `concatMap` | `TestScheduler` | B start sau A complete; cả hai results. |
| Pure RxJS | A rồi B: `mergeMap` | `TestScheduler` | A/B subscriptions overlap. |
| Pure RxJS | A rồi B: `exhaustMap` | `TestScheduler` | B subscriptions rỗng. |
| Pure RxJS | A chậm, B nhanh: `mergeMap` | `TestScheduler` | B result trước A. |
| Pure RxJS | Concurrency=2 và A/B/C | `TestScheduler` | C chỉ start khi slot trống. |
| NgRx Effect | Search B thay A | `provideMockActions` + cold API | Result action B và cancel A. |
| NgRx Effect | A HTTP error, B success | `provideMockActions` | Failure A rồi Success B. |
| NgRx Effect | Save A/B | `provideMockActions` | Queue B, giữ command IDs. |
| NgRx Effect | Refresh A/B/C | `provideMockActions` | B bỏ khi A active; C nhận sau A. |
| Reducer | Result A đến khi B đang active | Reducer thuần | Trả cùng state reference, không stale commit. |
| Reducer | Failure A đến khi B loading | Reducer thuần | Không biến B thành error. |
| HTTP integration | GET B cancel A | `HttpTestingController` | A.cancelled=true; đúng query params. |
| HTTP integration | PATCH B queue sau ACK A | `HttpTestingController` | B chưa tạo trước A.flush. |
| HTTP integration | GET 503 rồi GET mới | `HttpTestingController` | Outer Effect còn sống. |
| Scoped concurrency | A/B khác scope | `TestScheduler` | Không cross-cancel nếu yêu cầu độc lập. |
| Cancellation | scopeClosed đúng owner | `HttpTestingController` | Matching GET cancelled, khác scope không. |
| Debounce | Action B tới nhưng chưa qua debounce | `TestScheduler` | A chưa bị cancel trước deadline. |
| Retry | B đến khi A chờ retry | `TestScheduler` | Timer retry A không tạo subscription mới. |
| Lifecycle | Destroy component dùng root Effect | Integration owner test | Không giả định root request auto-cancel. |
| Command safety | PATCH timeout/mất ACK | Backend contract | Không tạo transaction trùng, xử lý version conflict. |

### 22.1. Thứ tự ưu tiên khi thời gian test hạn chế

**Ưu tiên 1:** Với mỗi Effect quan trọng, có ít nhất **một test hai actions overlap** và **một test error recovery**. Đây là nơi lựa chọn operator sai thường gây bug khó tái hiện.

**Ưu tiên 2:** Với GET latest-only, kiểm tra **request cancellation** và **reducer guard stale result**. Hai test này không trùng trách nhiệm.

**Ưu tiên 3:** Với mutation, kiểm tra **không mất command**, ACK, số attempts và version/idempotency policy; một test `concatMap` chỉ đảm bảo tuần tự ở client, chưa đủ cho business correctness.

**Ưu tiên 4:** Với nhiều panels/tabs, thêm **scope isolation** và lifecycle test; không được bỏ vì feature ban đầu chỉ có một trang.

### 22.2. Quan sát state/DOM ở cấp integration

Một test Effects không cần render Angular component. Nhưng nếu bug người dùng thấy là “list A ghi đè B”, cần thêm integration test `provideStore` + `provideEffects` + HTTP testing backend + selector/Signal. Khi đó:

- Dispatch A/B vào **Store** (không phát lại qua một `provideMockActions` khác).
- Để **Effects runner** sở hữu Effect subscription (không subscribe thủ công thêm).
- `flush` B và kiểm tra selector state khớp B.
- Nếu view dùng `store.selectSignal` và `OnPush`, chờ `fixture.whenStable()` rồi assert DOM.
- Dùng requestId guard từ reducer để không ghi đè khi result stale được dispatch qua nguồn khác.

Không cần dựng full UI cho test chọn operator; **tách các tầng** để test ngắn và lỗi dễ định vị.

## 23. Bài tập thực hành

Các bài tập sau giả định **một frame = 1 ms ảo** trong `TestScheduler.run`. Ký hiệu `-a-b-----|` có A tại frame 1, B tại frame 3 và outer complete frame 9. Trừ khi đề nêu khác, mỗi nguồn `cold('----x|')` phát next sau 4 frame và complete sau 5 frame kể từ lúc subscribe. Hãy tự vẽ timeline và viết assertions trước khi đọc đáp án ở mục 24.

### Bài 1 — Nhận diện bốn hợp đồng

Với action A rồi B, B đến khi request A còn active. Hãy nói rõ chuyện gì xảy ra với A/B trong `switchMap`, `concatMap`, `mergeMap` và `exhaustMap`. Không dùng các mô tả mơ hồ như “cái nào nhanh hơn”.

### Bài 2 — Output và subscriptions của `switchMap`

Cho source `-a-b-----|` và requestA/requestB cùng cold `----x|`. Hãy tính expected result marble và subscription marbles của A/B khi dùng `switchMap`.

### Bài 3 — `concatMap` phải chờ bao lâu?

Cùng nguồn bài 2, hãy tính lúc B **được subscribe**, lúc B phát next, lúc output hoàn tất. Vì sao output có thể hoàn tất **sau** khi outer Actions complete?

### Bài 4 — `mergeMap` với hai request hoàn thành đảo thứ tự

Action A frame1, B frame3. API A cold `------x|`, API B cold `-x|`. Hãy tính thứ tự result và expected output marble. Vì sao một reducer ghi thẳng vào `state.items` có thể tạo bug?

### Bài 5 — `exhaustMap`: có tự replay B không?

Với `-a-b---c-----|` và mỗi inner cold `----x|`: A/B/C nào được subscribe, event nào bị bỏ, output marble là gì? Tại sao B không tự chạy sau A?

### Bài 6 — Giới hạn `mergeMap` concurrency=2

Ba actions A/B/C đến tại frame1/2/3, mỗi inner mất 5 frames để complete. Hãy tính thời điểm C subscribe, rồi ghi subscription của A/B/C và kết quả output.

### Bài 7 — Hot Actions và cold API

Tại sao `provideMockActions` thường dùng một `hot` Observable cho Actions, còn API spy có thể trả `cold` Observable cho HTTP? Điều gì xảy ra khi Effect subscribe vào hot Actions muộn?

### Bài 8 — Test typed SearchEffects

Thiết kế một test với `provideMockActions`: A query `'a'`, requestId `r-a`; B query `'ab'`, requestId `r-b`. API A chậm, API B nhanh. Test phải assert **ít nhất ba điều** nào để chứng minh latest-only?

### Bài 9 — Lỗi HTTP và recovery

A GET phát 503 rồi B được dispatch. Nếu `catchError` nằm ngoài `switchMap` và trả `EMPTY`, điều gì có thể xảy ra với Effect? Viết vị trí đúng cho `catchError` và expected result actions.

### Bài 10 — Reducer nhận stale success

State đang `loading` cho query B với `activeRequestId='r-b'`. Có `searchSucceeded` cho query A và `requestId='r-a'` đến muộn. Reducer cần làm gì, và test nên assert identity hay chỉ deep equality?

### Bài 11 — Reducer nhận stale failure

Tương tự bài 10, nhưng result cũ là `searchFailed(A)`. Nếu reducer không kiểm tra request ID thì UI B có thể hiển thị trạng thái gì sai? Hãy đề xuất assertion bảo vệ.

### Bài 12 — Save A/B phải đều được thực hiện

Hai `saveRequested` đến gần nhau, cả hai có ý nghĩa nghiệp vụ. Chọn operator phù hợp nếu yêu cầu “mọi command được thử theo thứ tự trong pipeline”. Test phải chứng minh điều gì về B trước và sau khi A complete?

### Bài 13 — Save cùng một entity và version

A và B đều sửa `taskId='t-1'`, mỗi action mang `expectedVersion=4`. A được server ACK và version tăng 5. Liệu chỉ dùng `concatMap` có đảm bảo B thành công không? Vì sao?

### Bài 14 — `exhaustMap` và click trùng

Nút Refresh được bấm A rồi B trước khi A hoàn tất. B được phép bỏ, nên dùng `exhaustMap`. Viết hai assertions **khác nhau**: một assertion ngay sau B, một assertion sau A complete; mỗi assertion phải làm rõ rằng B **không phải đang chờ**.

### Bài 15 — Inner hoàn tất đồng bộ

Một `exhaustMap(value=>of(value))` nhận A rồi B đồng bộ. Vì sao B có thể vẫn được phát? Trường hợp này có kiểm thử được việc bỏ B khi request A active không?

### Bài 16 — Scope toàn cục gây cross-cancel

Một root `SearchEffects` nhận action từ tab trái và tab phải. A của tab trái đang active; B của tab phải xuất hiện. Với một global `switchMap`, điều gì xảy ra? Chọn một cách thiết kế để mỗi tab có latest-only độc lập.

### Bài 17 — Lifetime của `groupBy`

`groupBy(scopeId)` giúp partition concurrency, nhưng Actions của root Effect không bao giờ complete trong quá trình app chạy. Vấn đề gì có thể xảy ra sau khi hàng nghìn tab/scope xuất hiện rồi đóng? Cần thêm contract nào?

### Bài 18 — HTTP cancellation thật ở client

Dùng `HttpTestingController`: bắt GET A, dispatch B trước khi `flush` A, assert `first.cancelled`, rồi `flush` B. Vì sao không nên `flush` request A đã cancelled? Cancellation đó **không** chứng minh điều gì ở server?

### Bài 19 — Phân biệt B được queue với B bị drop

Sau khi action B tới khi A active, `http.expectNone(GET B)` đúng trong cả `concatMap` và `exhaustMap`. Hãy nêu bước test tiếp theo để phân biệt hai operator.

### Bài 20 — Debounce làm trì hoãn hủy request

A action qua debounce ở frame4 và GET A active. B action tới frame6, `debounceTime(3)` chưa phát B tới frame9. Với `debounceTime → switchMap`, A bị hủy frame nào? Nếu UX cần hủy A ngay frame6, thay pipeline thế nào?

### Bài 21 — Retry timer bị hủy khi query mới tới

A GET lỗi frame2, retry dự định xảy ra frame7. B action đến frame3 và dùng `switchMap` thay A. Lần retry của A có nên tạo HTTP thứ hai ở frame7 không? Viết expected subscriptions.

### Bài 22 — Scope closed trong root Effect

GET thuộc `scopeId='panel-1'` còn pending. Dispatch `scopeClosed('panel-other')`, sau đó `scopeClosed('panel-1')`. Hãy viết expected cancellation sau mỗi action và giải thích vì sao chỉ destroy component không đủ nếu Effect là root-scoped.

### Bài 23 — Error trong `concatMap` và B đang queue

Action B tới khi A đang active. A lỗi, đã được `catchError` trong inner xử lý. B có được chạy không? Nếu bắt lỗi ngoài toàn bộ `concatMap` thì nguy cơ nào?

### Bài 24 — Error trong `mergeMap`

A/B chạy song song. A phát error mà không catch trong inner. Điều gì có thể xảy ra với B đang active và outer Effect? Hãy đề xuất test nhận diện lỗi.

### Bài 25 — RequestId và scopeId

Vì sao result action cần mang `requestId`, `scopeId` và query? Khi một panel đổi tenant nhưng reuse lại cùng query text, chỉ so query có đủ bảo vệ state không?

### Bài 26 — POST timeout và client unsubscribe

POST đã được backend commit nhưng response bị mất. Client timeout, người dùng bấm lại. Vì sao `switchMap`, `timeout` hay `retry` riêng lẻ không thể bảo đảm không tạo lệnh trùng? Liệt kê ít nhất ba yếu tố của API/backend.

### Bài 27 — Kiểm thử bằng spy hay HTTP?

Một test chỉ assert `expect(api.search).toHaveBeenCalledTimes(2)`. Nó có chứng minh GET A đã bị unsubscribe và B response thắng chưa? Nên dùng assertion/công cụ nào để bổ sung?

### Bài 28 — Hai subscriber của Effect

Một test đăng ký `provideEffects(SearchEffects)`, đồng thời tự gọi `effects.search$.subscribe(...)`. Có nguy cơ gì khi dispatch một action? Làm sao tách unit Effect test và integration Store test?

### Bài 29 — Chọn operator cho từng use case

Chọn chính sách thích hợp cho bốn yêu cầu: (a) live search chỉ cần query mới nhất, (b) hai commands Save bắt buộc thử theo thứ tự, (c) GET độc lập theo entity với tối đa ba requests concurrent, (d) bỏ click Submit khi request trước chưa xong. Nêu thêm **một nguy cơ** của mỗi lựa chọn.

### Bài 30 — Tự thiết kế ma trận regression

Một ứng dụng có hai tabs cùng tìm kiếm, một Save queue, một nút Refresh, một `retry({count:2})` và dữ liệu dùng chung qua NgRx Store selectors. Đề xuất ít nhất **10 tests**, mỗi test gắn với một trong bốn nhóm: **output timeline**, **inner subscription/request**, **reducer invariant** hoặc **lifecycle/backend contract**. Chọn hai tests giúp bắt regression khó phát hiện nhất khi thêm tab thứ hai.

## 24. Đáp án và hướng dẫn tự đối chiếu

<details>
<summary>Mở đáp án chi tiết cho 30 bài tập</summary>

**Bài 1.** `switchMap` unsubscribe A và subscribe B ngay; chỉ nhận result của B từ pipeline. `concatMap` giữ A, queue B đến khi A complete, rồi chạy B. `mergeMap` subscribe B ngay song song A, outputs theo thời điểm response. `exhaustMap` giữ A và **bỏ B** khi A chưa complete, không queue. Đây là bốn **hợp đồng giữ/bỏ/đặt thứ tự action**, không phải thước đo nhanh/chậm đơn giản.

**Bài 2.** A subscribe t1, B tới t3 khiến A unsubscribe t3 trước next t5; B subscribe t3, next t7, complete t8. Outer complete t9. Expected result `-------b-|`; subscription A `-^-!`; B `---^----!`.

**Bài 3.** A subscribe t1, next t5, complete t6. B đã tới t3 nhưng chỉ subscribe t6, next t10, complete t11. Outer complete t9 nhưng output complete t11 vì queue B chưa xong. Expected result `-----a----b|`, subscription B `------^----!`.

**Bài 4.** API A subscribe t1, next t7; API B subscribe t3, next t4. Result B trước A, expected `----b--a-|`; outer complete t9. Nếu reducer chỉ `tasks:action.tasks` cho cả hai success, A có thể ghi đè B dù query B mới hơn.

**Bài 5.** A subscribe t1 và complete t6. B tới t3 bị bỏ vì A active. C tới t7 được subscribe, next t11, complete t12. Expected `-----a-----c-|`, A `-^----!`, B không subscription, C `-------^----!`. `exhaustMap` không lưu B để chạy sau.

**Bài 6.** A subscribe t1, complete t6; B subscribe t2, complete t7; C tới t3 nhưng hai slots bận, subscribe t6. Subscriptions A `-^----!`, B `--^----!`, C `------^----!`. Outputs A t5, B t6, C t10, outer complete t12: `-----ab---c-|`. Chỉ có tối đa hai inner active tại một thời điểm.

**Bài 7.** Actions là luồng sự kiện chia sẻ, `hot` giúp biểu diễn action xuất hiện ở absolute frame. HTTP thường cold, mỗi subscription có relative timeline riêng. Effect subscribe vào hot Actions muộn có thể **bỏ lỡ action đã phát**; retry một cold HTTP thường tạo subscribe/request mới, còn retry hot Subject không phát lại sự kiện cũ.

**Bài 8.** (1) Result action duy nhất là `searchSucceeded` của B đúng `requestId='r-b'`, query='ab' và payload. (2) `expectSubscriptions(A)` chứng minh cancel tại frame B tới. (3) `expectSubscriptions(B)` chứng minh B được subscribe và complete. Có thể thêm API spy call count/args. Chỉ nhìn B trong state cuối chưa chứng minh A bị hủy.

**Bài 9.** Catch ở outer `switchMap` rồi trả `EMPTY` có thể khiến Effect observable complete và ngừng nghe action tiếp theo. Đặt `catchError` **bên trong `api.search(...).pipe(...)`**, map lỗi A thành `searchFailed({requestId:'r-a',...})` rồi inner complete; B vẫn được xử lý và phát `searchSucceeded({requestId:'r-b',...})` khi API trả.

**Bài 10.** Reducer phải **return state** không đổi khi `activeRequestId !== action.requestId` hoặc query/scope khác. Assert `afterStaleA===before` bằng `toBe(before)`, cùng `status='loading'` và active ID='r-b'. Deep equality cũng hữu ích nhưng reference identity chứng minh no-op/không tạo object mới vô nghĩa.

**Bài 11.** Nếu nhận stale failure A, reducer có thể đổi `loading(B)` thành `error(A)`, hiển thị lỗi sai query. Guard phải bỏ action A, giữ `status='loading'`, `errorMessage=null`, `activeRequestId='r-b'` và cùng state reference.

**Bài 12.** Chọn `concatMap` nếu cả hai commands phải được thử theo thứ tự. Khi A chưa complete, B **chưa subscribe HTTP** (khác với bỏ B). Sau ACK/complete của A, B phải subscribe và phát success/failure riêng. Test `expectSubscriptions` của A/B hoặc `HttpTestingController.expectNone(PATCH B)` trước A.flush, rồi `expectOne(PATCH B)` sau.

**Bài 13.** Không. `concatMap` giữ thứ tự client subscriptions, nhưng B vẫn có thể mang `If-Match=4` khi server hiện đã ở version 5 sau A. Server hợp lệ có thể trả 409/412. Cần cập nhật revision từ ACK A khi tạo/gửi B, hoặc backend có contract merge/sequence riêng; test phải bao gồm conflict.

**Bài 14.** Sau B khi A active: `http.expectNone(GET B)`. Sau A.flush: **vẫn** `expectNone(GET B)`, bởi B đã bị bỏ chứ không queue. Chỉ một action C **mới** sau A mới tạo GET. Với `concatMap`, B sẽ xuất hiện ngay khi A complete; đó là điểm phân biệt.

**Bài 15.** `of(value)` phát và complete đồng bộ trước khi `source$.next('B')` tiếp theo, nên `exhaustMap` không còn busy và nhận B. `expect(results).toEqual(['A','B'])` là đúng cho tình huống này nhưng không chứng minh behavior bỏ B khi request A pending. Dùng `Subject` chưa complete hoặc `cold` có delay để test overlap.

**Bài 16.** Global `switchMap` hủy GET A của tab trái khi action B của tab phải tới, dù hai tabs độc lập. Có thể partition theo `scopeId` với per-scope latest-only (ví dụ `groupBy` + `switchMap` trong từng group có lifecycle) hoặc tách owner/feature instance; test phải có hai scopes và assert **A/B đều active**, không cross-cancel.

**Bài 17.** `groupBy` trên Actions root dài hạn có thể giữ nhiều group/subscription sau khi tab đóng, gây leak. Cần duration/close theo `scopeClosed` hoặc owner có lifetime phù hợp; test tạo/đóng scope để xác nhận cleanup. Không coi `groupBy` là giải pháp tự thu hồi nhóm theo cách vô điều kiện.

**Bài 18.** Bắt request A chưa flush, dispatch B, assert `first.cancelled===true`, bắt request B rồi `flush(tasksB)`; result B đúng, không có A. Không flush A đã canceled vì client không còn subscriber của request đó. Cancellation chỉ chứng minh **client unsubscribe**, không chứng minh server chưa nhận hoặc chưa thực thi request.

**Bài 19.** Giữ A pending và dispatch B: cả queue và drop chưa tạo HTTP B ngay. **Flush/complete A**, sau đó kiểm tra: với `concatMap`, GET/PATCH B được tạo; với `exhaustMap`, B **không bao giờ** được tạo. Dispatch C mới khi rảnh để chứng minh `exhaustMap` còn hoạt động.

**Bài 20.** Với `debounceTime(3)` trước `switchMap`, action B t6 chỉ được phát vào switchMap t9, nên A bị hủy **t9**, không phải t6. Nếu muốn cancel ngay t6 nhưng chỉ gửi B sau thời gian yên lặng, dùng outer `switchMap(action=>timer(3).pipe(switchMap(()=>api.search(...))))` để action B dọn timer/HTTP A lập tức.

**Bài 21.** Không có retry thứ hai của A ở t7. A subscribe t1, error t2, timer chờ 5 frames; B tới t3 khiến `switchMap` unsubscribe chain A và cancel timer. Expected subscription A `-^!` đúng **một** lần, B `---^--!`; output `-----b-----|` trong ví dụ mục 18.

**Bài 22.** `scopeClosed('panel-other')` không hủy GET của panel-1. `scopeClosed('panel-1')` hủy đúng GET, `TestRequest.cancelled===true`. Root Effects runner thường còn sống khi view destroy; cần explicit cancel event/owner khác để kết thúc request trong scope đã đóng.

**Bài 23.** Nếu catch trong inner của A và trả một failure result rồi complete, `concatMap` tiếp tục subscribe B từ queue. Nếu catch ở outer rồi trả một Observable hữu hạn như `EMPTY`, whole pipeline có thể complete và bỏ luôn B đang chờ. Test cả result failure A và subscription B sau A.

**Bài 24.** Error A không catch có thể error entire `mergeMap`, unsubscribe B đang active và làm Effect ngừng xử lý như mong muốn. Test cho A/B overlap, cho A error khi B còn pending, rồi assert B **vẫn** phát result nếu nghiệp vụ yêu cầu độc lập. Sửa bằng `catchError` trong từng inner.

**Bài 25.** `requestId` xác định lượt request, `scopeId` xác định owner, query giúp đối chiếu read model. Chỉ so query text không đủ: hai users/tenants có thể cùng tìm “angular” nhưng quyền và dữ liệu khác nhau. Backend phải xác thực scope, client phải reset/partition state/cache khi đổi auth context.

**Bài 26.** HTTP timeout/unsubscribe không chứng minh backend rollback. Nếu gửi lại POST, có thể tạo transaction trùng. Cần ít nhất: **idempotency key ổn định** cho cùng logical command, backend lưu và deduplicate key + payload, API tra cứu command status/ACK. Thêm authorization, retry budget, version/If-Match và conflict handling theo domain.

**Bài 27.** Spy call count=2 chỉ chứng minh method API được gọi hai lần, không chứng minh subscription A đã hủy hay B là result duy nhất. Cần `expectSubscriptions(A)` với marble đúng hoặc `HttpTestingController.first.cancelled===true`, cùng assert result action/state B.

**Bài 28.** Một Effect có thể bị subscribe **hai lần** (runner và consumer test), từ đó tạo HTTP requests đôi cho mỗi action. Unit Effect test: `provideMockActions` + `TestBed.inject(Effects)` + **một** `expectObservable`/manual subscription, không `provideEffects`. Integration Store test: dùng `provideEffects` để runner sở hữu Effect, dispatch vào Store và assert state/selector/DOM, không subscribe `effects.search$` lần nữa.

**Bài 29.** (a) `switchMap`: nguy cơ dùng global khiến cross-cancel scope khác hoặc dùng nhầm cho PATCH. (b) `concatMap`: giữ thứ tự nhưng backlog có thể lớn, request treo chặn queue. (c) `mergeMap(project,3)`: tối đa ba inner active nhưng result order không cố định. (d) `exhaustMap`: click B trong lúc A active bị bỏ vĩnh viễn, không được dùng nếu B quan trọng.

**Bài 30.** Ví dụ ma trận: (1) A/B query cùng tab → cancel A (subscription), (2) A/B query khác tabs → không cross-cancel (subscription/scope), (3) B trả trước A → reducer chỉ commit đúng request (invariant), (4) stale failure A không làm B error (invariant), (5) Save A/B → B queue, không mất (subscriptions), (6) Save A lỗi, B vẫn chạy (output/recovery), (7) Refresh A/B/C → B bị drop, C nhận (output/subscription), (8) retry A pending bị hủy khi B tới (lifecycle), (9) scopeClosed hủy matching GET, không hủy scope khác (lifecycle), (10) PATCH timeout không tạo lệnh trùng với idempotency contract (backend), (11) GET HTTP URL/params/cancel đúng (integration), (12) selector Signal và DOM phản ánh B (integration). **Hai regression quan trọng khi thêm tab thứ hai:** không cross-cancel request giữa các scope, và không cross-commit result từ scope A vào state của scope B.

</details>

## 25. Bảng lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng gây lỗi | Test sửa lỗi phù hợp |
| --- | --- | --- |
| Tìm “a” rồi “ab” nhưng data “a” xuất hiện cuối | Hai GET song song hoặc reducer không guard stale result. | `switchMap` subscription marbles + reducer guard. |
| Test chỉ thấy result B nhưng GET A vẫn chạy | Chỉ dùng request ID guard, không unsubscribe A. | `expectSubscriptions(A)` hoặc `first.cancelled`. |
| Click Save B bị mất | Dùng `switchMap` hoặc `exhaustMap` cho command bắt buộc. | `concatMap` queue test, cả A/B có result. |
| Click Save B được gửi trước A ACK | Dùng `mergeMap` thay serial policy. | `HttpTestingController.expectNone(PATCH B)` trước A.flush. |
| Save B cùng task bị 412 sau A | Hai actions mang cùng expectedVersion cũ. | Integration test conflict/version chain. |
| Refresh B bị bỏ nhưng UI muốn refresh mới nhất | `exhaustMap` sai với hợp đồng yêu cầu B bắt buộc. | Test B active sau A, đổi policy `switchMap`/queue. |
| User bấm Refresh hai lần, tạo hai GET song song | Dùng `mergeMap` không giới hạn. | Test pending A, B dispatch, request count. |
| NgRx Effect xử lý một action thành hai GET | Hai subscriptions/Effects registrations cho cùng flow. | Kiểm tra test provider và số consumers. |
| Outer Effect chết sau HTTP 503 | `catchError` nằm sai tầng. | A error rồi B success test. |
| A error làm B `mergeMap` đang chạy bị hủy | Không catch inner A. | Marble B còn active sau A error. |
| `concatMap` queue chờ mãi | Inner A không complete hoặc retry vô hạn. | Test timeout/cancel/backlog; không dùng infinite source. |
| `mergeMap` gây hàng nghìn request active | Không giới hạn concurrency. | Test concurrency=2/3 bằng subscriptions. |
| `mergeMap` concurrency=2 nhưng kết quả không theo thứ tự | Nhầm giới hạn active với giữ thứ tự output. | Test B nhanh hơn A, assert B trước A. |
| `exhaustMap` test luôn nhận B | Mock API trả `of(...)` complete đồng bộ. | Dùng `Subject`/cold delay để A vẫn busy. |
| `exhaustMap` tưởng queue B | B bị drop vĩnh viễn trong lúc A active. | Flush A rồi `expectNone(GET B)`. |
| Search ở modal hủy search của trang | `switchMap` toàn cục cho nhiều scope. | Test cross-scope với group/keyed ownership. |
| Group scopes tăng mãi | `groupBy` không có duration/lifetime trên root Actions. | Test scopeClosed/release, đo subscriptions/cleanup. |
| B đã được gõ nhưng A vẫn trả kết quả | `debounceTime` đặt trước `switchMap`. | Test mốc trước/sau debounce; cancel trước debounce nếu cần. |
| Query A retry sau khi người dùng chuyển B | Timer retry không được gắn với inner bị hủy. | Test subscription A chỉ một lần, không retry sau B. |
| GET cũ bị hủy nhưng request vẫn thấy trên server log | Hiểu sai client unsubscribe là server rollback. | Phân biệt client/HTTP/backend evidence. |
| Lỗi A hiển thị khi B đang loading | Reducer nhận stale `searchFailed(A)`. | Guard ID/query/scope và test no-op. |
| Scope đóng nhưng root Effect vẫn chạy GET | Destroy component không dọn global Effect. | Action `scopeClosed` + `takeUntil`/owner test. |
| Test marble sai một frame | Nhầm relative cold time và absolute hot time. | Ghi subscribe frame rồi cộng delay; test subscriptions. |
| Source không complete nhưng `concatMap` B không chạy | Queue đợi A complete vô hạn, đúng semantics. | Test deadline/complete/cancel policy. |
| GET success và fallback error bị coi như nhau | `catchError(() => of([]))` biến failure thành data. | Typed result actions, reducer status error. |
| Task t-1 update ghi đè t-2 | Dùng global list snapshot hoặc reducer replace bất kể entity. | Upsert per entity + request/revision guard. |
| Command POST được retry hai lần và tạo duplicate | Thiếu idempotency key/backend dedup. | API contract test, không chỉ RxJS marble. |
| Test Angular flake vì đợi timer thật | `setTimeout`/real HTTP không có virtual time. | `TestScheduler.run` hoặc `fakeAsync/tick` và HTTP testing. |
| Actions phát trước khi Effect được subscribe | Hot stream không replay action đã qua. | Tạo/subscribe Effect trước khi `actions$.next` trong test. |
| Test result đúng nhưng DOM stale | Chưa kiểm tra selector/Signal/OnPush view. | Integration Store→Signal→DOM sau CD/stable. |

### 25.1. Anti-pattern: chỉ gọi API rồi assert “được gọi hai lần”

```ts
// Chưa đủ để chứng minh concurrency contract.
actions$.next(searchRequested({
  scopeId: 'page-1',
  query: 'a',
  requestId: '1'
}));
actions$.next(searchRequested({
  scopeId: 'page-1',
  query: 'ab',
  requestId: '2'
}));
expect(api.search).toHaveBeenCalledTimes(2);
```

Đoạn trên không biết A đã bị cancel, B có làm state mới nhất chưa, output order ra sao. **Bổ sung subscriptions và result/state assertions**.

### 25.2. Anti-pattern: test operator bằng hai `of(...)` synchronous

```ts
// Cả hai inner có thể complete trước action kế tiếp.
actions$.pipe(
  exhaustMap(action => of(action))
);
```

Nếu muốn kiểm tra input B đến khi A active, phải chủ động giữ inner A mở qua thời điểm B; nếu không, test có thể kết luận sai `exhaustMap` không drop gì.

### 25.3. Anti-pattern: `catchError` outer kết thúc Effect

```ts
// Sai với yêu cầu: tiếp tục xử lý Actions sau một HTTP error.
actions$.pipe(
  ofType(searchRequested),
  mergeMap(action => api.search(
    action.scopeId, action.query
  )),
  catchError(() => EMPTY)
);
```

Đặt catch trong inner và phát `searchFailed` typed. Với `mergeMap`, outer error không được phép làm mất các operations độc lập khác nếu chúng phải tiếp tục.

### 25.4. Anti-pattern: tưởng cancel đồng nghĩa rollback

```ts
// Không an toàn nếu mỗi save là một command bắt buộc:
saveClicks$.pipe(
  switchMap(draft => api.save(draft))
);
```

Khi Save B đến, HTTP client unsubscribe Save A, nhưng server **có thể vẫn đã nhận hoặc commit A**. Test RxJS không chứng minh server rollback. Nếu cần coalescing autosave, cần protocol ACK, revision và reconciliation rõ ràng.

### 25.5. Anti-pattern: `groupBy` không đóng scope

```ts
// Minh họa phần logic thiếu lifecycle:
actions$.pipe(
  groupBy(action => action.scopeId),
  mergeMap(group$ => group$.pipe(
    switchMap(action => api.search(action.query))
  ))
);
```

Đây không phải kiến trúc root Effect đầy đủ vì **groups có thể sống tới khi root Actions complete**. Cần đóng group khi owner ra khỏi scope, hoặc dùng một owner/component/feature instance có lifetime phù hợp và test teardown.

### 25.6. Anti-pattern: dùng số lần chạy reducer thay cho số HTTP

Một Effect có thể retry GET ba lần nhưng chỉ dispatch **một** success cuối, nên reducer chỉ chạy một lần cho success. Ngược lại, một action success stale có thể bị reducer bỏ. **Số lần reducer chạy không đồng nghĩa số HTTP attempts**; hãy test ở đúng tầng:

- `expectSubscriptions` cho RxJS.
- `HttpTestingController` cho HTTP.
- Reducer/selectors cho state.
- Component fixture cho DOM.

## 26. Checklist review trước khi chấp nhận một NgRx Effect có concurrency

1. **Hợp đồng action:** Khi B đến lúc A active, B phải hủy A, queue, chạy song song hay bị bỏ? Đã viết ra bằng ngôn ngữ nghiệp vụ chưa?
2. **Operator:** `switchMap/concatMap/mergeMap/exhaustMap` có khớp hợp đồng không? Có phiên bản operator khác vô tình được copy sang Save không?
3. **Scope:** Concurrency là global hay theo route/component/tenant/entity? Action/result có `scopeId` đủ phân biệt owner không?
4. **Request identity:** Mỗi request có `requestId`, mỗi command quan trọng có `commandId` và khi cần có expected version?
5. **Actions tests:** `provideMockActions` dùng action creators thật, nguồn hot phát theo timeline xác định?
6. **Cold API:** Mock API dùng cold/controlled source để request A còn active khi B đến? Có tránh mock `of(...)` làm test overlap vô nghĩa?
7. **Result marbles:** Test có khẳng định đúng action types, payload, IDs, frame và completion không?
8. **Subscription marbles:** Test có `expectSubscriptions` chứng minh A cancel, B queued, parallel overlap hoặc B drop đúng?
9. **HTTP verification:** Khi cần, `HttpTestingController` có kiểm tra method, URL, params, body, headers và `cancelled`?
10. **No double subscribe:** Unit test có tránh đăng ký Effect runner và tự subscribe cùng Effect lần thứ hai không?
11. **Error isolation:** `catchError` ở inner, không làm chết outer Actions stream hoặc hủy các operations độc lập?
12. **Failure identity:** `searchFailed(A)` có bị bỏ khi B đang active? Reducer có cùng guard cho success và failure?
13. **Queue:** Với `concatMap`, inner có cách complete/error/timeout; có backlog limit và xử lý leave/unload khi cần?
14. **Parallel:** Với `mergeMap`, cần limit N hay per-entity ordering? Result có upsert vào key đúng?
15. **Drop:** Với `exhaustMap`, thật sự được phép bỏ click B không? Có test B không chạy sau A complete?
16. **Cancellation:** Với `switchMap`, có test A unsubscribe đúng thời điểm B đến; debounce có trì hoãn thời điểm đó?
17. **Retry:** Timer retry của A có được cancel khi B/scopeClosed đến; có test không tạo attempt mới sau cancel?
18. **Timeout:** Deadline áp dụng cho attempt hay toàn bộ chain? Timeout HTTP client có bị hiểu sai thành server rollback không?
19. **Reducer invariant:** Action result đến sai thứ tự có được loại bằng requestId/query/scope guard; có test cùng reference no-op không?
20. **Auth scope:** Có reset/partition state/cache khi user/tenant đổi, và backend luôn kiểm tra quyền không?
21. **Lifetime:** Effect được đăng ký root/feature hay component-scoped? Destroy view có thật sự hủy subscription đang hoạt động không?
22. **Backend writes:** PATCH/POST có idempotency, revision, ACK/status lookup/compensation khi lỗi thời điểm không rõ?
23. **Test clock:** Marble/fake clock kiểm soát timing thay vì sleep/network thật? Có tránh các mốc cùng-frame mơ hồ?
24. **Test independence:** Mỗi spec có fresh TestBed/Actions/spy state, không còn pending HTTP sau test; `verify` sạch?
25. **State/UI:** Nếu bug hiện trên view, có integration test Store→selector/Signal→DOM sau change detection phù hợp không?
26. **Góc nhìn người dùng:** Kết quả A có từng hiển thị như kết quả B, nút Save có bị mất event, hoặc status “đã lưu” có được báo trước ACK không?

## 27. Tổng kết

**Kiểm thử operator concurrency khi nhiều action đến gần nhau** là kiểm thử **ngữ nghĩa điều phối** chứ không chỉ kiểm tra một HTTP response thành công. `switchMap` giữ request mới nhất bằng cách unsubscribe request cũ; `concatMap` giữ các lệnh theo thứ tự bằng hàng đợi; `mergeMap` cho phép song song và có thể giới hạn số inner active; `exhaustMap` bỏ action mới trong lúc inner trước còn chạy. Mỗi policy có trường hợp đúng và trường hợp nguy hiểm, đặc biệt với các lệnh ghi dữ liệu.

Để kiểm thử đáng tin cậy trong **NgRx Effects**, dùng **`TestScheduler.run` + `expectSubscriptions`** chứng minh *khi nào request bắt đầu/kết thúc*, **`provideMockActions`** kiểm tra result actions typed, **`HttpTestingController`** xác minh GET/PATCH cancellation và số requests, và **reducer tests** bảo vệ requestId/query/scope invariants khi success/failure đến sai thứ tự. Test thêm **error isolation, retry cancellation, per-scope ownership** và ACK/version/idempotency cho mutation; đừng nhầm client unsubscribe với server rollback. Khi mỗi test nêu rõ **action nào được giữ, action nào được bỏ, kết quả nào được áp dụng, và ai sở hữu subscription**, các luồng trạng thái Angular với **RxJS, Signals và NgRx** sẽ dễ dự đoán, tái hiện và bảo trì hơn.
