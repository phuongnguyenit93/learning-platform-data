# Đo subscription, số request và cập nhật UI trước, sau cải tiến

Trong **ANGULAR_REACTIVE_PROGRAMMING**, việc tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx** không chỉ nhằm làm code ngắn. Một thay đổi có giá trị cần được **đo và kiểm chứng**: bao nhiêu subscription được tạo, khi nào được giải phóng, bao nhiêu HTTP request thật sự bắt đầu, request nào bị hủy khi input đổi, và UI có hiển thị kết quả đúng với ngữ cảnh hiện hành hay không.

Ở chương **Thực hành tổng hợp**, bài lab này xây dựng một màn hình Angular từ bản **trước cải tiến** có `subscribe()` thủ công và race condition, sau đó chuyển sang **view model reactive + `AsyncPipe` + `switchMap`**. Ta chạy **cùng một kịch bản đầu vào** trên cả hai phiên bản, ghi số liệu với `HttpTestingController`, một bộ đếm subscription, `TestScheduler` và các DOM snapshots có kiểm soát. Cuối bài, người học có thể diễn giải kết quả chứ không chỉ nói “refactor xong thấy mượt hơn”.

> **Nguyên tắc đo:** Phải nêu định nghĩa metric, thời điểm chụp, đơn vị, môi trường và kịch bản. “Giảm subscribe”, “ít request hơn” hoặc “UI nhanh hơn” không có ý nghĩa kiểm chứng nếu hai phiên bản nhận input khác nhau hoặc metric lẫn giữa client và server.

Bài dùng ví dụ Orders Search giả định, độc lập với hệ thống thật. Những con số trong bảng dự kiến được **suy ra từ kịch bản và semantics RxJS**, không phải benchmark đã chạy trên dự án của bạn. Các test và phép đo được viết để người học có thể tái hiện trên một dự án Angular tương thích; bước kiểm chứng thực tế vẫn phải chạy trong môi trường dự án tương ứng.

## 1. Mục tiêu và sản phẩm đầu ra

Sau bài này, bạn có thể:

1. Xây dựng **measurement contract** phân biệt source subscription, inner HTTP subscription, request count, cancellation, completion và visible UI state.
2. Tái hiện lỗi **HTTP request cũ về muộn ghi đè kết quả mới** trong component tự subscribe.
3. Tính số request và số subscription còn active tại các checkpoint, không dựa vào trực giác.
4. Đo request qua `HttpTestingController` và, khi cần, một `HttpInterceptorFn` ghi nhận attempt lifecycle.
5. Dùng `defer` và `finalize` để đếm số lần subscribe/unsubscribe của Observable mà không nhầm `finalize` với “thành công”.
6. Quan sát **DOM snapshots** sau từng sự kiện, tách “số lần detectChanges chạy” với “số lần người dùng thấy state thực sự đổi”.
7. Cải tiến luồng `route + form + debounce → switchMap(GET) → ViewModel → AsyncPipe` và kiểm tra vòng đời subscription.
8. Kiểm tra cancellation do **query mới** và cancellation do **component destroy** riêng biệt.
9. Phân tích khi giảm HTTP request count là đáng mừng và khi không thể giảm chỉ vì yêu cầu nghiệp vụ bắt buộc.
10. Phân biệt test tầng RxJS, HTTP client, component DOM, NgRx Store/Effects và backend contract.
11. Đề xuất một báo cáo trước–sau công bằng: cùng dữ kiện, cùng mốc quan sát, có bảng kết quả, giới hạn và acceptance criteria.
12. Mở rộng phép đo sang `toSignal`, `shareReplay`, Signals computed, NgRx selectors và request identity.

**Sản phẩm thực hành:**

- Một component baseline cố ý có bug.
- Một component cải tiến với typed view model.
- Các công cụ/đoạn test ghi request count, lifecycle và DOM.
- Một bảng trước–sau có số liệu **dự kiến có thể kiểm thử**.
- Bộ bài tập, đáp án và checklist dùng trong code review.

## 2. Định nghĩa metric trước khi chạy lab

Người học thường nói “subscribe tăng”, trong khi thực ra đang đếm **ba tầng khác nhau**:

| Metric | Định nghĩa vận hành | Đơn vị | Điều không chứng minh |
| --- | --- | --- | --- |
| **Outer subscriptions started** | Số lần consumer subscribe vào stream route/form/view model. | Lượt `subscribe` | Không suy ra có bao nhiêu HTTP. |
| **Outer subscriptions active** | Số outer subscriptions chưa teardown tại checkpoint. | Subscription | Không tự biết inner GET còn sống. |
| **HTTP requests started** | Số lần cold HTTP Observable được subscribe và client khởi tạo request attempt. | Request attempt | Không chứng minh server đã thực thi. |
| **HTTP requests completed** | Số HTTP attempts trả response thành công qua client. | Response | Không chứng minh response đang hợp lệ cho UI. |
| **HTTP requests failed** | Số HTTP attempts kết thúc bằng error. | Error | Không đồng nghĩa server không commit. |
| **HTTP requests canceled** | Số attempts bị unsubscribe trước response/error. | Client cancellation | Không chứng minh backend rollback. |
| **HTTP requests active** | Started − completed − failed − canceled, ở checkpoint. | Request pending | Không đồng nghĩa server đang xử lý cùng lúc. |
| **DOM state snapshots** | Nội dung UI có thể đọc được sau một mốc test và một lượt render thích hợp. | Snapshot | Không phải số chu kỳ change detection. |
| **Visible transitions** | Số lần snapshot có nội dung khác snapshot quan sát trước đó. | Transition | Không đo trực tiếp FPS hay CPU. |
| **Stale UI observations** | Snapshot có order của customer/query khác với ngữ cảnh được chọn. | Vi phạm invariant | Không nói request nào bị backend xử lý. |

### 2.1. Ba nguyên tắc chống đếm sai

**Một subscription không bằng một request.** Một outer `route.paramMap` subscription có thể sống lâu nhưng tạo nhiều HTTP requests qua `switchMap`. Ngược lại, hai `AsyncPipe` đọc cùng cold source có thể tạo hai subscriptions và hai GET cho một ngữ cảnh.

**`finalize` không bằng “HTTP thành công”.** `finalize` chạy khi Observable complete, error **hoặc unsubscribe**. Một counter chỉ tăng trong `finalize` phải được đặt tên “terminated”, không phải “completed successfully”. Muốn phân loại, cần biết response/error đã xảy ra hay chưa.

**Số lần change detection không bằng số thay đổi UI.** Angular có thể kiểm tra component mà DOM không đổi. Lab sẽ lấy **snapshots của phần tử có `data-testid`** tại những checkpoint xác định; nếu muốn đo chi phí render thật, phải dùng thêm profiling/performance instrumentation khác.

### 2.2. Conservation equation

Với một tập request attempts được đo nhất quán tới thời điểm T:

\[
R_{\mathrm{started}} =
R_{\mathrm{completed}} +
R_{\mathrm{failed}} +
R_{\mathrm{canceled}} +
R_{\mathrm{active}}.
\]

Tương tự với subscriptions mà instrument đã bao phủ đầy đủ:

\[
S_{\mathrm{started}} = S_{\mathrm{ended}} + S_{\mathrm{active}}.
\]

Đây là **bất biến kế toán của instrumentation**, không phải định luật backend. Nếu các vế không khớp, có thể do không đo hết subscriptions, double-count, phân loại terminal event sai hoặc chụp metrics ở các mốc khác nhau.

## 3. Kịch bản thí nghiệm cố định

Trang `/customers/:customerId/orders` có ô tìm kiếm `query`. Khi user đổi customer/query, trang GET `/api/orders?customerId=...&q=...` rồi hiển thị order descriptions. GET là **read-only**, chỉ quan tâm kết quả mới nhất.

### 3.1. Dữ kiện giả định

| Ký hiệu | Dữ kiện |
| --- | --- |
| Customer ban đầu | `c-1` |
| Customer sau chuyển route | `c-2` |
| Query ban đầu | Chuỗi rỗng `''` |
| Query lần 1 | `'a'` |
| Query lần 2 | `'ab'` |
| Debounce phiên bản cải tiến | **300 ms** cho thay đổi query của form; initial query phát ngay. |
| Response mới nhất | Order `o-2`, description `'Đơn C2'`. |
| Response cũ đến muộn | Order `o-1`, description `'Đơn C1 cũ'`. |
| Phạm vi lifecycle | Component view Orders; GET bị hủy khi component bị destroy. |

Thí nghiệm có **một route owner và một template consumer**. Không có retries/cache để việc đếm request rõ ràng. Các lần user nhập diễn ra trước bất kỳ HTTP response nào.

### 3.2. Chuỗi sự kiện chung cho cả hai phiên bản

<escape>t</escape> là thời gian ảo của test; chúng ta không dùng sleep mạng thật:

| Mốc | Thao tác | Trạng thái ngữ cảnh |
| --- | --- | --- |
| **t = 0 ms** | Tạo/render component; route ban đầu phát `c-1`. | `c-1`, query `''`. |
| **t = 0 ms** | User nhập `'a'`. | `c-1`, query `'a'`. |
| **t = 100 ms** | User nhập tiếp `'ab'`. | `c-1`, query `'ab'`. |
| **t = 400 ms** | Hết 300 ms im lặng sau `'ab'`. | Query ổn định `'ab'`. |
| **t = 410 ms** | Route chuyển sang `c-2`. | `c-2`, query `'ab'`. |
| **t = 420 ms** | Test chủ động trả response mới của `c-2`. | Kết quả hợp lệ `'Đơn C2'`. |
| **t = 430 ms** | Test chủ động trả response cũ của `c-1/ab`, *nếu request đó còn sống*. | Kết quả lỗi thời `'Đơn C1 cũ'`. |
| **t = 440 ms** | Destroy component khi các request đầu vẫn chưa trả. | Không còn view owner. |

**Ràng buộc đo:** Ở baseline, ta giữ GET `c-1/''` và `c-1/'a'` pending tới khi component destroy. Ở phiên bản cải tiến, GET `c-1/''` bị hủy khi query `'ab'` vượt debounce ở t400; GET `c-1/'ab'` bị hủy khi route đổi ở t410. GET `c-2/'ab'` trả thành công ở t420.

### 3.3. Thứ tự trả response được cố ý đảo

```text
Thời gian      t0        t100       t400   t410   t420 t430 t440
               │           │          │     │      │    │    │
Input          '' -- 'a' -- 'ab' ----------------- route c-2
                                          │     │
GET c-1/ab       baseline tạo ở t100 ─────┼─────┼────────► stale at t430
                  improved tạo ở t400 ────┘ cancel t410

GET c-2/ab                                  start ───► valid at t420

Baseline DOM:                            Đơn C2 ───► Đơn C1 cũ (SAI)
Improved DOM:                            Đơn C2 ───► Đơn C2 (ĐÚNG)
```

Tại t430, **không thể `flush` một `TestRequest` đã canceled**. Với baseline, request cũ còn active nên có thể `flush` và phơi bày race. Với bản cải tiến, ta kiểm tra `cancelled===true` và giữ nguyên DOM, không cố giả lập server gửi kết quả tới một client đã unsubscribe.

## 4. Model và API dùng chung cho phép so sánh

Hai phiên bản phải dùng **cùng API contract**:

```ts
// orders.models.ts
export interface Order {
  readonly id: string;
  readonly customerId: string;
  readonly description: string;
  readonly version: number;
}

export interface OrdersQuery {
  readonly customerId: string;
  readonly term: string;
}

export type OrdersVm =
  | { readonly kind: 'no-customer' }
  | { readonly kind: 'loading'; readonly query: OrdersQuery }
  | {
      readonly kind: 'success';
      readonly query: OrdersQuery;
      readonly orders: readonly Order[];
    }
  | {
      readonly kind: 'error';
      readonly query: OrdersQuery;
      readonly message: string;
    };

export const currentOrder: Order = {
  id: 'o-2',
  customerId: 'c-2',
  description: 'Đơn C2',
  version: 2
};

export const staleOrder: Order = {
  id: 'o-1',
  customerId: 'c-1',
  description: 'Đơn C1 cũ',
  version: 1
};
```

```ts
// orders-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Order } from './orders.models';

@Injectable({ providedIn: 'root' })
export class OrdersApi {
  private readonly http = inject(HttpClient);

  list(
    customerId: string,
    term: string
  ): Observable<readonly Order[]> {
    return this.http.get<readonly Order[]>('/api/orders', {
      params: { customerId, q: term }
    });
  }
}
```

`HttpClient.get` thường trả **cold Observable**: mỗi subscription có thể khởi tạo một HTTP attempt. Generic `get<readonly Order[]>` không kiểm tra JSON runtime; backend vẫn phải kiểm soát authorization theo customer/tenant. Trong lab, `HttpTestingController` là backend giả được điều khiển trực tiếp, không có network thật.

### 4.1. Hai checkpoints độc lập

**Checkpoint A — trước destroy, sau t430:** kiểm tra số started/completed/canceled/active và **DOM có stale hay không**. **Checkpoint B — ngay sau destroy t440:** kiểm tra cancellation/active thay đổi do teardown. Không trộn số liệu trước và sau destroy trong một dòng “after” duy nhất.

### 4.2. Không đánh giá chỉ bằng số GET thấp hơn

Phiên bản tốt có thể vẫn tạo một GET cho mỗi lần Refresh người dùng chủ động bấm. Giảm số GET không phải mục tiêu tuyệt đối: quan trọng là **request không còn cần thiết bị hủy hoặc không được phát**, còn request cần thiết vẫn diễn ra, kết quả gắn đúng customer/query và owner cleanup đầy đủ.

## 5. Baseline: component subscribe thủ công

Component trước cải tiến lưu orders/status bằng các field mutable. Hai subscriptions dài hạn tới Router/FormControl được đưa vào `Subscription` collection, nhưng **mỗi HTTP GET subscribe bên trong hàm `load()` không được ghi nhận**. Đây là lỗi cố ý của bài lab.

```ts
// legacy-orders.component.ts — phiên bản baseline CỐ Ý CÓ LỖI.
import {
  ChangeDetectionStrategy, Component,
  OnDestroy, OnInit, inject
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { Order } from './orders.models';
import { OrdersApi } from './orders-api.service';

@Component({
  standalone: true,
  selector: 'app-legacy-orders',
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.Default,
  template: `
    <label>
      Tìm đơn
      <input [formControl]="termControl">
    </label>
    <p data-testid="state">{{ status }}</p>
    @if (status === 'error') {
      <p data-testid="error">{{ errorMessage }}</p>
    }
    @if (status === 'success') {
      @for (order of orders; track order.id) {
        <p data-testid="order">{{ order.description }}</p>
      }
    }
  `
})
export class LegacyOrdersComponent implements OnInit, OnDestroy {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(OrdersApi);
  private readonly outerSubscriptions = new Subscription();

  readonly termControl = new FormControl('', {
    nonNullable: true
  });

  customerId: string | null = null;
  status: 'idle' | 'loading' | 'success' | 'error' = 'idle';
  orders: readonly Order[] = [];
  errorMessage: string | null = null;

  ngOnInit(): void {
    this.outerSubscriptions.add(
      this.route.paramMap.subscribe(params => {
        this.customerId = params.get('customerId');
        this.load();
      })
    );

    this.outerSubscriptions.add(
      this.termControl.valueChanges.subscribe(() => {
        this.load();
      })
    );
  }

  private load(): void {
    if (!this.customerId) {
      this.status = 'idle';
      this.orders = [];
      return;
    }

    this.status = 'loading';
    this.errorMessage = null;
    const customerId = this.customerId;
    const term = this.termControl.value.trim();

    // LỖI: inner HTTP subscription không được add vào owner.
    this.api.list(customerId, term).subscribe({
      next: orders => {
        this.orders = orders;
        this.status = 'success';
      },
      error: () => {
        this.errorMessage = 'Không tải được đơn hàng';
        this.status = 'error';
      }
    });
  }

  ngOnDestroy(): void {
    this.outerSubscriptions.unsubscribe();
    // Các HTTP subscriptions tạo bên trong load() vẫn active.
  }
}
```

### 5.1. Vì sao baseline vẫn có thể “trông như chạy được”?

Nếu user chỉ mở trang và một GET trả thành công, mọi callback đều đặt đúng state. Các lỗi chỉ xuất hiện khi **requests overlap** hoặc component bị destroy trước khi inner hoàn tất. Mục tiêu của lab là chủ động tạo đúng những điều kiện đó, không dựa vào may mắn của network.

### 5.2. Ba lỗi có thể quan sát

**Request thừa:** FormControl phát `'a'` rồi `'ab'` cách nhau 100 ms, baseline tạo **hai GET ngay**, dù term trung gian không còn cần thiết.

**Stale result:** c-2 trả trước nhưng GET c-1/ab trả sau; callback cũ ghi đè `orders`. UI vẫn đang ở route c-2 nhưng hiển thị `'Đơn C1 cũ'`.

**Orphaned HTTP subscription:** sau component destroy, hai GET đầu vẫn active. `outerSubscriptions.unsubscribe()` chỉ dọn Router/FormControl consumers, không dọn các inner được subscribe độc lập.

### 5.3. Vì sao chỉ thêm `unsubscribe()` vào mọi GET chưa đủ?

Ngay cả nếu lưu mọi inner subscriptions trong collection và hủy khi `ngOnDestroy`, khi component **vẫn còn sống** mà route đổi c-1→c-2, GET c-1 có thể vẫn trả sau c-2 và làm stale UI. Cần cả **cancellation khi input đổi** (chọn flattening operator) và **cancellation khi owner destroy** (đúng subscriber lifetime).

## 6. Instrument số lần subscribe và số subscription đang sống

Một Observable có thể được subscribe nhiều lần; **số lời gọi `subscribe` viết trong source code** không bằng **số subscriptions runtime**. Ta tạo operator đo lifecycle một cách độc lập với business logic.

### 6.1. Bộ đếm tối giản cho Observable

```ts
// subscription-probe.ts
import {
  MonoTypeOperatorFunction, defer, finalize
} from 'rxjs';

export interface SubscriptionCounts {
  started: number;
  ended: number;
  active: number;
  highWaterMark: number;
}

export class SubscriptionProbe {
  private readonly counts =
    new Map<string, SubscriptionCounts>();

  private getCounter(label: string): SubscriptionCounts {
    const found = this.counts.get(label);
    if (found) return found;

    const counter: SubscriptionCounts = {
      started: 0,
      ended: 0,
      active: 0,
      highWaterMark: 0
    };
    this.counts.set(label, counter);
    return counter;
  }

  track<T>(label: string): MonoTypeOperatorFunction<T> {
    return source$ => defer(() => {
      const count = this.getCounter(label);
      count.started += 1;
      count.active += 1;
      count.highWaterMark = Math.max(
        count.highWaterMark,
        count.active
      );

      return source$.pipe(
        finalize(() => {
          count.ended += 1;
          count.active -= 1;
        })
      );
    });
  }

  snapshot(label: string): Readonly<SubscriptionCounts> {
    return { ...this.getCounter(label) };
  }
}
```

### 6.2. Dùng `track` để kiểm tra consumer lifecycle

```ts
// subscription-probe.spec.ts
import { Subject } from 'rxjs';
import { SubscriptionProbe } from './subscription-probe';

it('counts one subscribe and one teardown', () => {
  const probe = new SubscriptionProbe();
  const events$ = new Subject<number>();
  const values: number[] = [];

  const subscription = events$.pipe(
    probe.track('events')
  ).subscribe(value => values.push(value));

  expect(probe.snapshot('events')).toEqual({
    started: 1,
    ended: 0,
    active: 1,
    highWaterMark: 1
  });

  events$.next(2);
  expect(values).toEqual([2]);
  subscription.unsubscribe();

  expect(probe.snapshot('events')).toEqual({
    started: 1,
    ended: 1,
    active: 0,
    highWaterMark: 1
  });
});
```

**Vì sao dùng `defer`?** Nếu tăng counter ngay lúc khai báo pipeline thì sẽ đo **lúc tạo Observable**, không phải lúc có subscriber. `defer` chạy body **mỗi lần có subscription**. `finalize` giảm active cho cả complete, error và unsubscribe, nên snapshot phù hợp để đo **lifecycle**, không gán nguyên nhân terminal khi chưa phân loại.

### 6.3. Vị trí đặt operator quyết định “đang đo tầng nào”

```ts
// Đo subscription của source HTTP bên trong từng request:
const list$ = api.list('c-1', '').pipe(
  probe.track('http-inner')
);

// Đo subscriptions của consumers tới vm$:
const observedVm$ = vm$.pipe(
  probe.track('vm-consumer')
);
```

Nếu đặt `probe.track('source')` **trước `shareReplay`**, nhiều downstream consumers có thể vẫn chỉ tạo **một upstream subscription**. Nếu đặt **sau `shareReplay`**, mỗi downstream consumer được đếm riêng. Cả hai con số có ích, nhưng **không được so như cùng một metric**.

### 6.4. Những điều `SubscriptionProbe` không đo

- Không đo số packet HTTP hay response từ server.
- Không phân biệt hoàn thành thành công, lỗi và cancel chỉ qua `finalize`.
- Không đo số render cycles hoặc DOM updates.
- Không chứng minh memory leak bằng một snapshot ngắn; muốn kết luận leak cần quan sát những owners lặp lại hoặc active subscriptions không giảm sau teardown hợp lệ.

## 7. Instrument HTTP attempts và kết quả terminal

`HttpTestingController` giúp bắt/`flush`/kiểm tra `TestRequest.cancelled` ở **test**. Nếu muốn đo lifecycle theo cùng một bảng cả ở test và runtime phát triển, có thể dùng một `HttpInterceptorFn` chỉ theo dõi `GET /api/orders`. Bộ đo phải phân biệt success, error và cancel.

### 7.1. HTTP metrics service

```ts
// http-metrics.ts
import { Injectable } from '@angular/core';

export interface HttpMetricsSnapshot {
  readonly started: number;
  readonly succeeded: number;
  readonly failed: number;
  readonly cancelled: number;
  readonly active: number;
  readonly peakActive: number;
}

@Injectable()
export class HttpMetrics {
  started = 0;
  succeeded = 0;
  failed = 0;
  cancelled = 0;
  active = 0;
  peakActive = 0;

  begin(): void {
    this.started += 1;
    this.active += 1;
    this.peakActive = Math.max(
      this.peakActive,
      this.active
    );
  }

  finish(outcome: 'succeeded' | 'failed' | 'cancelled'): void {
    this[outcome] += 1;
    this.active -= 1;
  }

  snapshot(): HttpMetricsSnapshot {
    return {
      started: this.started,
      succeeded: this.succeeded,
      failed: this.failed,
      cancelled: this.cancelled,
      active: this.active,
      peakActive: this.peakActive
    };
  }
}
```

### 7.2. Interceptor phân loại terminal reason

```ts
// measure-orders.interceptor.ts
import { inject } from '@angular/core';
import {
  HttpEventType, HttpInterceptorFn
} from '@angular/common/http';
import { defer, finalize, tap } from 'rxjs';
import { HttpMetrics } from './http-metrics';

export const measureOrdersInterceptor: HttpInterceptorFn =
  (request, next) => {
    if (request.method !== 'GET' ||
        request.url !== '/api/orders') {
      return next(request);
    }

    // inject() phải được gọi trong interceptor injection context.
    const metrics = inject(HttpMetrics);

    return defer(() => {
      metrics.begin();
      let terminal: 'succeeded' | 'failed' | null = null;

      return next(request).pipe(
        tap({
          next: event => {
            if (event.type === HttpEventType.Response) {
              terminal = 'succeeded';
            }
          },
          error: () => {
            terminal = 'failed';
          }
        }),
        finalize(() => {
          metrics.finish(terminal ?? 'cancelled');
        })
      );
    });
  };
```

**Tại sao không đo bằng `finalize(() => succeeded++)`?** Khi `switchMap` unsubscribe GET cũ, `finalize` vẫn chạy. Interceptor ở trên đặt `terminal='succeeded'` chỉ khi nhìn thấy `HttpEventType.Response`; `error` là `failed`; nếu không có hai tín hiệu này trước teardown, phân loại là **cancelled phía client**.

**Giới hạn:** Metrics chỉ chính xác cho các attempts đi qua interceptor và đúng URL/method đã lọc. Với interceptor chain, streaming responses, caches, retries, request cloning, SSR và mocking nâng cao, phải xác định **vị trí đo**. “Canceled” nghĩa là stream bị dừng trước terminal signal trong phạm vi interceptor, không có nghĩa server chưa nhận request.

### 7.3. Cấu hình TestBed đo HTTP

```ts
// Fragment trong TestBed.configureTestingModule({ providers:[...] }).
import {
  provideHttpClient, withInterceptors
} from '@angular/common/http';
import {
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { HttpMetrics } from './http-metrics';
import { measureOrdersInterceptor } from './measure-orders.interceptor';

const providers = [
  HttpMetrics,
  provideHttpClient(
    withInterceptors([measureOrdersInterceptor])
  ),
  // Phải đứng sau provideHttpClient trong providers.
  provideHttpClientTesting()
];
```

Khi dùng provider trên, có thể đọc `TestBed.inject(HttpMetrics).snapshot()` tại mỗi checkpoint. Đặt `HttpMetrics` trong TestBed provider riêng mỗi test để tránh cộng dồn số liệu. Trong app thật, bộ đo này chỉ là **diagnostic instrumentation**; không tự gửi URL/query nhạy cảm ra analytics.

### 7.4. Check conservation equation trong test

```ts
const m = TestBed.inject(HttpMetrics).snapshot();
expect(m.started).toBe(
  m.succeeded + m.failed + m.cancelled + m.active
);
expect(m.active).toBeGreaterThanOrEqual(0);
```

Nếu assertion fail, kiểm tra: đã instrument đủ attempts chưa, có đo response thành công từ cache/streaming event đúng không, có đếm hai lần từ nhiều interceptor không, và đã chụp snapshot **sau** flush/unsubscribe đồng bộ chưa.

## 8. Đo cập nhật UI mà không nhầm với change detection

Để có số liệu đơn giản, lab dùng **DOM snapshot** tại một checkpoint: nội dung text của `[data-testid="state"]` và danh sách `[data-testid="order"]`. Snapshot này đo **thứ người dùng có thể thấy sau render**, không phải thời gian render.

### 8.1. Hàm lấy DOM snapshot

```ts
// ui-probe.ts
import { ComponentFixture } from '@angular/core/testing';

export interface UiSnapshot {
  readonly state: string;
  readonly orderLabels: readonly string[];
}

export function readUi(
  fixture: ComponentFixture<unknown>
): UiSnapshot {
  const host = fixture.nativeElement as HTMLElement;
  const state =
    host.querySelector('[data-testid="state"]')
      ?.textContent?.trim() ?? '<missing>';
  const orderLabels = Array.from(
    host.querySelectorAll('[data-testid="order"]')
  ).map(element => element.textContent?.trim() ?? '');

  return { state, orderLabels };
}

export function sameUi(a: UiSnapshot, b: UiSnapshot): boolean {
  return a.state === b.state &&
    a.orderLabels.length === b.orderLabels.length &&
    a.orderLabels.every((value, index) =>
      value === b.orderLabels[index]
    );
}
```

### 8.2. Đếm transition tại các checkpoint đã định

```ts
// Một helper cho lab; không đo ngầm tất cả DOM mutations.
import { UiSnapshot, sameUi } from './ui-probe';

export class UiTrace {
  readonly snapshots: UiSnapshot[] = [];

  record(snapshot: UiSnapshot): void {
    this.snapshots.push(snapshot);
  }

  get visibleTransitions(): number {
    let transitions = 0;
    for (let index = 1; index < this.snapshots.length; index++) {
      if (!sameUi(
        this.snapshots[index - 1],
        this.snapshots[index]
      )) {
        transitions += 1;
      }
    }
    return transitions;
  }
}
```

Để so sánh hai phiên bản, phải **ghi snapshots ở cùng checkpoints** và cùng cách chờ render. Nếu lấy 20 checkpoints từ baseline nhưng 3 checkpoints từ bản mới, số transitions không còn so sánh công bằng.

### 8.3. Với Angular OnPush, nên quan sát khi nào?

Trong test component, sau `http.flush(...)`, một phương án là `fixture.detectChanges()` rồi đọc DOM; nó chứng minh **UI đúng khi change detection được chạy**. Nếu muốn chứng minh Angular **tự schedule render** khi `AsyncPipe`/Signal notify, dùng `await fixture.whenStable()` và đọc DOM **không tự ép thêm `detectChanges()` sau notification**, theo môi trường test tương ứng.

Đây là hai câu hỏi khác nhau:

1. *Nếu render được kích hoạt, template ra nội dung đúng không?*
2. *Notification có làm Angular render đúng lịch trong cấu hình change detection hiện tại không?*

Đừng trả lời câu (2) bằng test luôn gọi `fixture.detectChanges()` ngay trước assertion.

### 8.4. Stale UI là một invariant, không chỉ là chuỗi text

Với route hiện hành `c-2`, bất kỳ visible order nào có `customerId='c-1'` đều là stale trong policy “chỉ hiển thị customer đang chọn”. Lab dùng text `'Đơn C1 cũ'` để thấy dễ, nhưng production nên gắn response với `query/requestId/scopeId` và kiểm tra state origin thay vì đoán theo label.

## 9. Chuẩn bị harness test công bằng

Ta sẽ viết hai `it` nhận **cùng input sequence**. Tên component và cancellation policy khác nhau; còn API, order payloads, thời gian và DOM probe là như nhau.

### 9.1. Hàm tìm request đúng query

```ts
// orders-test-utils.ts
import {
  HttpTestingController, TestRequest
} from '@angular/common/http/testing';

export function expectOrderGet(
  http: HttpTestingController,
  customerId: string,
  term: string
): TestRequest {
  return http.expectOne(request =>
    request.method === 'GET' &&
    request.url === '/api/orders' &&
    request.params.get('customerId') === customerId &&
    request.params.get('q') === term
  );
}
```

`HttpTestingController.expectOne` **lấy request khỏi danh sách unmatched của controller**. Sau khi match, `http.expectNone` không còn nhìn thấy request đã match, kể cả khi nó pending. Vì vậy lab lưu **`TestRequest` references** để tự assert `cancelled`, `flush` và metrics; không dùng `http.verify()` một mình làm bằng chứng “không còn request active”.

### 9.2. Chuẩn bị route mock độc lập theo mỗi spec

```ts
// Fragment trong beforeEach của từng test.
import {
  ActivatedRoute, ParamMap, convertToParamMap
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';

const routeParams$ = new BehaviorSubject<ParamMap>(
  convertToParamMap({ customerId: 'c-1' })
);

const routeProvider = {
  provide: ActivatedRoute,
  useValue: {
    paramMap: routeParams$.asObservable()
  }
};
```

Trong suite thật, tạo `BehaviorSubject` **mới mỗi test**. Nếu reuse một Subject hoặc TestBed providers giữa tests, previous subscriptions/values có thể làm metrics cộng dồn, gây flakiness.

### 9.3. Một lịch clock cho hai phiên bản

```ts
// Logic thời gian chung; test cụ thể dùng fakeAsync/tick.
// Sau fixture.detectChanges và GET ban đầu:
termControl.setValue('a');              // t=0
tick(100);                              // t=100
termControl.setValue('ab');             // t=100
tick(300);                              // t=400
tick(10);                               // t=410
routeParams$.next(
  convertToParamMap({ customerId: 'c-2' })
);
tick(10);                               // t=420, flush request c-2
// Từ đây test flush request c-2 ở t420 và stale c-1/ab ở t430.
```

`termControl` là field tương ứng của component dưới test. Timeline tính từ sau khi component render và HTTP ban đầu được nhận diện; thời gian xử lý `flush` là đồng bộ trong test, nên có thể dùng `tick(10)` để đặt các checkpoints mốc 420/430 nếu muốn bám sát bảng. **Dùng đúng một timeline cho cả hai tests** trước khi so sánh số liệu.

## 10. Chạy baseline trong test: bốn GET, hai request còn sống sau destroy

Đoạn test dưới cung cấp `HttpMetrics` interceptor, controlled route, fake clock và lưu references tới bốn `TestRequest`. Một snapshot UI được đọc sau khi chạy change detection ở mỗi checkpoint.

### 10.1. Một spec có thể tái hiện sai lệch UI

```ts
// legacy-orders.component.spec.ts
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import {
  provideHttpClient, withInterceptors
} from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  ActivatedRoute, ParamMap, convertToParamMap
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { LegacyOrdersComponent } from './legacy-orders.component';
import { HttpMetrics } from './http-metrics';
import { measureOrdersInterceptor } from './measure-orders.interceptor';
import { currentOrder, staleOrder } from './orders.models';
import { expectOrderGet } from './orders-test-utils';
import { readUi, UiTrace } from './ui-probe';

describe('BEFORE: legacy Orders component', () => {
  let routeParams$: BehaviorSubject<ParamMap>;

  beforeEach(() => {
    routeParams$ = new BehaviorSubject<ParamMap>(
      convertToParamMap({ customerId: 'c-1' })
    );

    TestBed.configureTestingModule({
      imports: [LegacyOrdersComponent],
      providers: [
        HttpMetrics,
        provideHttpClient(
          withInterceptors([measureOrdersInterceptor])
        ),
        provideHttpClientTesting(),
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: routeParams$.asObservable()
          }
        }
      ]
    });
  });

  it('measures redundant GETs, stale DOM and orphaned HTTP', fakeAsync(() => {
    const fixture = TestBed.createComponent(
      LegacyOrdersComponent
    );
    const http = TestBed.inject(HttpTestingController);
    const metrics = TestBed.inject(HttpMetrics);
    const trace = new UiTrace();
    fixture.detectChanges();

    const initial = expectOrderGet(http, 'c-1', '');
    trace.record(readUi(fixture));

    fixture.componentInstance.termControl.setValue('a');
    const a = expectOrderGet(http, 'c-1', 'a');
    tick(100);
    fixture.componentInstance.termControl.setValue('ab');
    const ab = expectOrderGet(http, 'c-1', 'ab');
    tick(300);
    tick(10); // t=410.

    routeParams$.next(
      convertToParamMap({ customerId: 'c-2' })
    );
    const current = expectOrderGet(http, 'c-2', 'ab');

    tick(10); // t=420.
    current.flush([currentOrder]);
    fixture.detectChanges();
    trace.record(readUi(fixture));
    expect(readUi(fixture).orderLabels)
      .toEqual(['Đơn C2']);

    tick(10); // t=430.
    ab.flush([staleOrder]); // Legacy vẫn lắng nghe request cũ.
    fixture.detectChanges();
    trace.record(readUi(fixture));
    expect(readUi(fixture).orderLabels)
      .toEqual(['Đơn C1 cũ']); // Reproduction của bug.

    expect(metrics.snapshot()).toEqual({
      started: 4,
      succeeded: 2,
      failed: 0,
      cancelled: 0,
      active: 2,
      peakActive: 4
    });
    expect(trace.visibleTransitions).toBe(2);

    tick(10); // t=440.
    fixture.destroy();
    expect(initial.cancelled).toBeFalse();
    expect(a.cancelled).toBeFalse();
    expect(metrics.snapshot().active).toBe(2);

    // Dọn requests còn pending để test kết thúc sạch;
    // trước đó đã ghi snapshot t440 làm số liệu bài lab.
    initial.flush([]);
    a.flush([]);
    http.verify();
    routeParams$.complete();
  }));
});
```

**Đọc kết quả:** Test cố ý **PASS khi tái hiện lỗi** của baseline: UI cuối ở t430 chứa `'Đơn C1 cũ'`, trong khi route đang `c-2`. Đây là **negative characterization test** để nêu rõ hành vi cũ, **không phải acceptance criterion cho phiên bản cải tiến**.

### 10.2. Giải thích số liệu baseline

| Mốc | GET đã started | Completed | Canceled | Active |
| --- | ---: | ---: | ---: | ---: |
| t0: route c-1, query rỗng | 1 | 0 | 0 | 1 |
| t0: gõ `'a'` | 2 | 0 | 0 | 2 |
| t100: gõ `'ab'` | 3 | 0 | 0 | 3 |
| t410: route c-2 | 4 | 0 | 0 | 4 |
| t420: trả response c-2 | 4 | 1 | 0 | 3 |
| t430: trả stale c-1/ab | 4 | 2 | 0 | 2 |
| t440: destroy view | 4 | 2 | 0 | **2** |

Tại t440, **outer Router/FormControl subscriptions đã unsubscribe**, nhưng hai HTTP inner còn sống vì `load()` subscribe độc lập. Sau khi test `flush` hai request còn lại để cleanup, `active` trở về 0 — **không được dùng số liệu sau cleanup thay cho số liệu tại t440**.

### 10.3. Chỉ số peakActive

Trước t420, bốn GET đều active vì chưa có request nào bị hủy hoặc hoàn tất, nên `peakActive=4`. Điều đó nói về **số HTTP client observables đang chờ**, không chứng minh server xử lý bốn queries đồng thời; backend/proxy/network còn có scheduling riêng.

### 10.4. DOM transitions được đo thế nào?

Với đúng ba checkpoints **đầu trang / sau response mới / sau response stale**, trace là:

```text
S0 = {state:'loading', orderLabels:[]}
S1 = {state:'success', orderLabels:['Đơn C2']}
S2 = {state:'success', orderLabels:['Đơn C1 cũ']}

S0 → S1: thay đổi có thể thấy.
S1 → S2: thay đổi có thể thấy, nhưng là stale regression.

visibleTransitions = 2.
```

Con số 2 **không có nghĩa baseline UI tốt hơn** vì “có nhiều cập nhật”; một transition là **lỗi**. Muốn đánh giá chất lượng, phải tách **valid transitions** và **invalid/stale transitions**.

## 11. Cải tiến: một reactive ViewModel và một template consumer

Phiên bản sau cải tiến có các đặc điểm:

- `paramMap` là nguồn customer ID.
- Form query phát **giá trị initial ngay**, các thay đổi sau được debounce 300 ms.
- `combineLatest` tạo cặp customer/query hiện hành.
- `switchMap` hủy GET trước khi có ý định query mới đã được phát.
- `OrdersVm` có loading/success/error/no-customer rõ ràng.
- `AsyncPipe` là **consumer duy nhất trong template**, tự cleanup khi view destroy.
- Component không gọi `subscribe()` để đồng bộ fields.

### 11.1. Code component sau cải tiến

```ts
// improved-orders.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  Observable, catchError, combineLatest,
  debounceTime, distinctUntilChanged,
  map, merge, of, startWith, switchMap
} from 'rxjs';
import { OrdersApi } from './orders-api.service';
import { OrdersQuery, OrdersVm } from './orders.models';

@Component({
  standalone: true,
  selector: 'app-improved-orders',
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label>
      Tìm đơn
      <input [formControl]="termControl">
    </label>
    @if (vm$ | async; as vm) {
      <p data-testid="state">{{ vm.kind }}</p>
      @if (vm.kind === 'error') {
        <p data-testid="error">{{ vm.message }}</p>
      }
      @if (vm.kind === 'success') {
        @for (order of vm.orders; track order.id) {
          <p data-testid="order">{{ order.description }}</p>
        }
      }
    }
  `
})
export class ImprovedOrdersComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(OrdersApi);

  readonly termControl = new FormControl('', {
    nonNullable: true
  });

  private readonly customerId$ = this.route.paramMap.pipe(
    map(params => params.get('customerId')),
    distinctUntilChanged()
  );

  // Giá trị initial phát ngay; chỉ input changes cần debounce.
  private readonly term$ = merge(
    of(this.termControl.value.trim()),
    this.termControl.valueChanges.pipe(
      map(value => value.trim()),
      debounceTime(300)
    )
  ).pipe(
    distinctUntilChanged()
  );

  readonly vm$: Observable<OrdersVm> = combineLatest([
    this.customerId$,
    this.term$
  ]).pipe(
    switchMap(([customerId, term]): Observable<OrdersVm> => {
      if (!customerId) {
        return of({ kind: 'no-customer' });
      }

      const query: OrdersQuery = { customerId, term };
      return this.api.list(customerId, term).pipe(
        map((orders): OrdersVm => ({
          kind: 'success',
          query,
          orders
        })),
        catchError(() => of<OrdersVm>({
          kind: 'error',
          query,
          message: 'Không tải được đơn hàng'
        })),
        startWith<OrdersVm>({ kind: 'loading', query })
      );
    })
  );
}
```

### 11.2. Tại sao chọn `merge(of(initial), changes.pipe(debounceTime))`?

Nếu viết đơn giản `valueChanges.pipe(startWith(''), debounceTime(300))` thì **giá trị initial cũng bị delay**, khiến lúc mở trang chưa có GET trong 300 ms. Lab cần GET ban đầu tại t0 để so sánh công bằng với baseline. `merge` cho initial value ngay, chỉ debounce các lần gõ của user:

```text
Form:      initial=''  'a'(t0)  'ab'(t100)
term$:     ''(t0)                'ab'(t400)

Không có emission 'a' được đưa tới switchMap.
```

### 11.3. Error boundary không làm chết luồng form/route

`catchError` nằm **trong** `api.list(...).pipe`. GET lỗi tạo `{kind:'error', query, message}`, outer `combineLatest` vẫn sống và input/route tiếp theo có thể tạo request mới. Nếu đặt `catchError(() => of([]))` ở ngoài `switchMap`, stream có thể complete sau lỗi và giao diện “không có dữ liệu” sai.

### 11.4. `no-customer` vẫn phải hủy GET trước

Khi route đổi sang không có `customerId`, `switchMap` nhận cặp input mới, unsubscribe request cũ và phát `no-customer`. **Không** chỉ dùng `filter(Boolean)` trên customer trước `switchMap`, vì missing ID có thể bị lọc bỏ và để GET cũ vẫn active.

### 11.5. Thời điểm hủy trong phiên bản này

Tại t0, GET c-1/'' đang active. User gõ `'a'` và `'ab'` nhưng **chưa có emission term mới qua debounce**. Vì vậy GET initial **có thể còn active tới t400**. Tại t400, term `'ab'` tới `switchMap` và GET initial bị hủy. Tại t410, route c-2 tới ngay nên GET c-1/ab bị hủy; sau đó GET c-2/ab bắt đầu.

Nếu UX yêu cầu **cancel GET cũ ngay lúc user gõ** chứ không đợi debounce, cần đặt cancellation boundary **trước** timer (mục 17); đó là thay đổi policy, không phải lỗi cú pháp.

## 12. Chạy phiên bản cải tiến bằng cùng kịch bản

Test dùng cùng `OrdersApi`, `HttpMetrics`, các order payloads và thời điểm. Điểm khác biệt duy nhất nằm trong implementation của component và expected behavior.

### 12.1. Spec trước–sau đối xứng

```ts
// improved-orders.component.spec.ts
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import {
  provideHttpClient, withInterceptors
} from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  ActivatedRoute, ParamMap, convertToParamMap
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { ImprovedOrdersComponent } from './improved-orders.component';
import { HttpMetrics } from './http-metrics';
import { measureOrdersInterceptor } from './measure-orders.interceptor';
import { currentOrder } from './orders.models';
import { expectOrderGet } from './orders-test-utils';
import { readUi, UiTrace } from './ui-probe';

describe('AFTER: reactive Orders component', () => {
  let routeParams$: BehaviorSubject<ParamMap>;

  beforeEach(() => {
    routeParams$ = new BehaviorSubject<ParamMap>(
      convertToParamMap({ customerId: 'c-1' })
    );

    TestBed.configureTestingModule({
      imports: [ImprovedOrdersComponent],
      providers: [
        HttpMetrics,
        provideHttpClient(
          withInterceptors([measureOrdersInterceptor])
        ),
        provideHttpClientTesting(),
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: routeParams$.asObservable()
          }
        }
      ]
    });
  });

  it('reduces requests, cancels stale GETs and keeps DOM valid', fakeAsync(() => {
    const fixture = TestBed.createComponent(
      ImprovedOrdersComponent
    );
    const http = TestBed.inject(HttpTestingController);
    const metrics = TestBed.inject(HttpMetrics);
    const trace = new UiTrace();
    fixture.detectChanges(); // AsyncPipe subscribe.

    const initial = expectOrderGet(http, 'c-1', '');
    trace.record(readUi(fixture));

    fixture.componentInstance.termControl.setValue('a');
    tick(100);
    fixture.componentInstance.termControl.setValue('ab');

    // Không có GET 'a'; debounce sẽ phát 'ab' sau 300 ms.
    http.expectNone(req =>
      req.url === '/api/orders' &&
      req.params.get('q') === 'a'
    );
    tick(299);
    http.expectNone(req =>
      req.url === '/api/orders' &&
      req.params.get('q') === 'ab'
    );
    tick(1); // t=400, query 'ab' được phát.

    expect(initial.cancelled).toBeTrue();
    const ab = expectOrderGet(http, 'c-1', 'ab');

    tick(10); // t=410.
    routeParams$.next(
      convertToParamMap({ customerId: 'c-2' })
    );
    expect(ab.cancelled).toBeTrue();
    const current = expectOrderGet(http, 'c-2', 'ab');

    tick(10); // t=420.
    current.flush([currentOrder]);
    fixture.detectChanges();
    trace.record(readUi(fixture));
    expect(readUi(fixture).orderLabels).toEqual(['Đơn C2']);

    tick(10); // t=430: không flush canceled GET 'ab'.
    fixture.detectChanges();
    trace.record(readUi(fixture));
    expect(readUi(fixture).orderLabels).toEqual(['Đơn C2']);

    expect(metrics.snapshot()).toEqual({
      started: 3,
      succeeded: 1,
      failed: 0,
      cancelled: 2,
      active: 0,
      peakActive: 1
    });
    expect(trace.visibleTransitions).toBe(1);

    tick(10); // t=440.
    fixture.destroy();
    expect(metrics.snapshot().active).toBe(0);
    http.verify({ ignoreCancelled: true });
    routeParams$.complete();
  }));
});
```

**Điểm then chốt:** Request `'a'` không được tạo. GET initial bị hủy **khi `'ab'` vượt debounce**. GET c-1/ab bị hủy khi route c-2 phát. Không có `TestRequest` cũ nào còn subscribe để test `flush` stale ở t430, nên DOM vẫn hiển thị `'Đơn C2'`.

### 12.2. Dòng số liệu của phiên bản cải tiến

| Mốc | GET started | Completed | Canceled | Active |
| --- | ---: | ---: | ---: | ---: |
| t0: route c-1, query rỗng | 1 | 0 | 0 | 1 |
| t0: gõ `'a'` | 1 | 0 | 0 | 1 |
| t100: gõ `'ab'` | 1 | 0 | 0 | 1 |
| t400: debounce phát `'ab'` | 2 | 0 | 1 | 1 |
| t410: chuyển route c-2 | 3 | 0 | 2 | 1 |
| t420: GET c-2 thành công | 3 | 1 | 2 | 0 |
| t430: stale checkpoint | 3 | 1 | 2 | 0 |
| t440: component destroy | 3 | 1 | 2 | **0** |

`peakActive=1` vì `switchMap` unsubscribe inner cũ trước khi subscribe inner mới, trong pipeline này. Đó là số client request attempts còn active, không phải throughput của toàn ứng dụng.

### 12.3. Vì sao improved có hai request “canceled”, không phải hai lỗi?

Hai cancellations được chủ động tạo vì GET không còn cần thiết cho **current view**. Chúng không nên được đếm là HTTP failure của người dùng. Nếu analytics/backend logs báo “request was aborted”, cần biết **lý do cancel** (query superseded, route changed, owner destroyed) trước khi xem đó là lỗi hệ thống.

## 13. Báo cáo định lượng trước–sau

Đây là bảng **kết quả dự kiến suy ra từ test**, tại checkpoint **t440 ngay sau destroy, trước khi cleanup các GET còn pending của baseline**. Các số này chỉ đúng với kịch bản, debounce và ownership đã quy định; nếu chạy với backend thật/timing khác, phải ghi số đo quan sát được thay vì sao chép bảng.

| Metric | Trước: manual subscribe | Sau: reactive VM | Diễn giải |
| --- | ---: | ---: | --- |
| GET attempts started | **4** | **3** | Bản mới tránh GET trung gian `'a'`. |
| GET trả response thành công | 2 | 1 | Baseline nhận cả result stale. |
| GET thất bại | 0 | 0 | Kịch bản này không tạo HTTP error. |
| GET canceled ở client | 0 | 2 | Hai GET đã lỗi thời được unsubscribe. |
| GET còn active sau destroy | **2** | **0** | Baseline còn hai orphaned subscriptions. |
| Peak HTTP attempts active | **4** | **1** | Bản mới chỉ có một GET inner active tại một thời điểm. |
| Stale DOM ở t430 | **Có** | **Không** | Baseline hiển thị `'Đơn C1 cũ'` dưới route c-2. |
| Visible transitions ở 3 checkpoints | 2 | 1 | Baseline có **một transition sai**, không phải nhiều cập nhật hữu ích hơn. |
| Component tự gọi `subscribe` trong source | 3 vị trí | 0 vị trí | Không đồng nghĩa runtime không còn subscriptions. |
| Consumer sở hữu read VM | Manual callbacks | Một `AsyncPipe` | Owner ở bản mới rõ ràng và tự teardown. |

### 13.1. Tính tỷ lệ thay đổi đúng mẫu số

Số HTTP attempts tránh được:

\[
\frac{4-3}{4}\times100\% = 25\%.
\]

Mức giảm **peak active requests phía client** trong đúng scenario:

\[
\frac{4-1}{4}\times100\% = 75\%.
\]

Số orphaned HTTP requests sau destroy giảm từ 2 xuống 0. Viết “loại bỏ **2/2 orphaned requests trong scenario**”, không viết “giảm 100% network traffic” hoặc “server tiết kiệm 75% CPU”, vì lab không đo bytes, CPU hay backend work.

### 13.2. Đọc đúng bản chất “completed” và “cancelled”

Bản baseline có **2 GET hoàn tất** nhưng một là stale; điều đó không phải bằng chứng thành công hơn. Bản mới có **1 GET hoàn tất hợp lệ**, hai GET bị hủy có chủ đích. Nếu đo quality, có thể định nghĩa:

```text
validVisibleStateAtT430 = (UI.orderCustomerId === route.customerId)
staleTransitionCount = số chuyển DOM sang dữ liệu sai scope
unownedActiveRequestsAfterDestroy = active GET thuộc view đã destroy
```

Với kịch bản này: baseline `validVisibleStateAtT430=false`, `staleTransitionCount=1`, `unownedActiveRequestsAfterDestroy=2`. Bản mới tương ứng `true, 0, 0`.

### 13.3. Vì sao không báo “runtime subscriptions giảm từ 3 xuống 0”?

Trong baseline có hai **outer** subscriptions route/form và tối đa bốn HTTP inner. Bản cải tiến có một `AsyncPipe` subscribe vào `vm$`; phía trong `combineLatest` vẫn tạo subscriptions tới `customerId$` và `term$`, và `switchMap` subscribe HTTP inner theo thời gian. Runtime vẫn cần subscriptions để ứng dụng reactive hoạt động!

Một bảng đo rõ hơn:

| Ranh giới | Baseline | Improved |
| --- | --- | --- |
| Component viết explicit `subscribe()` | Route, Form, HTTP callback | Không có. |
| Router source consumer khi view active | 1 | 1 qua VM pipeline. |
| Form source consumer khi view active | 1 | 1 qua VM pipeline. |
| Consumer của VM trong template | Không có | 1 `AsyncPipe`. |
| HTTP inner active tại t410 | 4 | 1. |
| Subscription HTTP thuộc view còn active sau destroy | 2 | 0. |

Đừng cộng các hàng thành “tổng subscriptions” rồi kết luận cái nào tối ưu: **VM consumer là cha của source subscriptions**, không phải tài nguyên tương đương HTTP.

### 13.4. Báo cáo UI bằng bằng chứng, không bằng số transition đơn lẻ

| Checkpoint | Baseline snapshot | Improved snapshot |
| --- | --- | --- |
| t0 | `loading, []` | `loading, []` |
| t420 | `success, [Đơn C2]` | `success, [Đơn C2]` |
| t430 | **`success, [Đơn C1 cũ]`** | **`success, [Đơn C2]`** |

Tại t430, **hai phiên bản có cùng route c-2, query 'ab'**. Chỉ cải tiến giữ được invariant. Đây là kết luận mạnh hơn “UI cập nhật một lần thay vì hai lần”.

### 13.5. Ghi lại những biến số không được đo

Không có phép đo nào ở đây về **latency thực**, throughput server, memory heap dài hạn, FPS, change detection cycles, CPU, data transfer bytes, CDN caching hay tỷ lệ network abort thành công trên backend. Muốn kết luận các vấn đề đó cần instrumentation chuyên biệt và mẫu nhiều lần, không suy từ `HttpTestingController`.

## 14. Kiểm chứng độc lập bằng `TestScheduler.run`

`fakeAsync/tick` hữu ích cho Angular + HTTP testing; `TestScheduler.run` giúp chứng minh **operator semantics** dưới virtual time mà không cần render component. Đặc biệt, `expectSubscriptions` cho biết HTTP inner bị unsubscribe lúc nào.

### 14.1. Latest-only: cancel A tại lúc B tới

```ts
// latest-only.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('latest-only subscription timeline', () => {
  it('unsubscribes GET A when query B arrives', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const queries$ = hot('-a-b-----|', {
        a: 'c-1',
        b: 'c-2'
      });
      const slowA$ = cold('-----x|', {
        x: 'A-data'
      });
      const fastB$ = cold('-x|', {
        x: 'B-data'
      });

      const result$ = queries$.pipe(
        switchMap(id =>
          id === 'c-1' ? slowA$ : fastB$
        )
      );

      expectObservable(result$).toBe(
        '----b----|',
        { b: 'B-data' }
      );
      expectSubscriptions(slowA$.subscriptions)
        .toBe('-^-!');    // A: subscribe t1, cancel t3.
      expectSubscriptions(fastB$.subscriptions)
        .toBe('---^-!');  // B: subscribe t3, complete t5.
    });
  });
});
```

**Tính frame:** A dự kiến phát t1+5=t6 nhưng đã bị cancel ở t3. B phát t3+1=t4, complete t5. Outer `queries$` complete t9, nên result outer complete t9. Test này bảo vệ **resource cancellation**, không chỉ giá trị cuối.

### 14.2. So sánh với `mergeMap`: B đúng nhưng A vẫn có thể đến

```ts
// out-of-order.spec.ts
import { mergeMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('mergeMap receives B before A but does not cancel A', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const queries$ = hot('-a-b-----|', {
      a: 'c-1', b: 'c-2'
    });
    const a$ = cold('-----x|', { x: 'A-data' });
    const b$ = cold('-x|', { x: 'B-data' });

    const result$ = queries$.pipe(
      mergeMap(id => id === 'c-1' ? a$ : b$)
    );

    expectObservable(result$).toBe(
      '----b-a--|',
      { b: 'B-data', a: 'A-data' }
    );
    expectSubscriptions(a$.subscriptions)
      .toBe('-^-----!');  // A t1..t7.
    expectSubscriptions(b$.subscriptions)
      .toBe('---^-!');    // B t3..t5.
  });
});
```

Ở đây B next t4, A next t6. Nếu component gán `this.orders` mỗi khi có result, A về muộn có thể ghi đè B. **Cả hai HTTP đều hoàn tất**; do đó việc chỉ đếm “success responses” không chứng minh UI đúng.

### 14.3. Consumer teardown: khác với query change

```ts
// consumer-teardown.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('unsubscribes active inner when owner unsubscribes', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const query$ = hot('-a-------|', { a: 'c-1' });
    const get$ = cold('------x|', { x: 'data' });
    const result$ = query$.pipe(switchMap(() => get$));

    // Owner unsubscribe t4, trước GET result dự kiến t7.
    expectObservable(result$, '^---!').toBe('----');
    expectSubscriptions(get$.subscriptions).toBe('-^--!');
  });
});
```

Trong test này **không có query B**. Inner A bị hủy vì **consumer ngừng subscribe** (mô phỏng view destroy). Nó xác minh một nghĩa vụ khác với `switchMap` hủy A khi B tới.

### 14.4. Không gộp hai clocks thành một bằng suy đoán

`TestScheduler.run` mặc định dùng **marble frames**, còn `fakeAsync/tick` điều khiển fake timers của Angular test zone. Chúng đều giúp kiểm soát thời gian nhưng **không nên gọi `tick` giữa `scheduler.run` rồi giả định cùng một queue thời gian**. Tách tests: RxJS operator invariants dùng TestScheduler; Angular HTTP/template dùng fakeAsync hoặc async fixture phù hợp.

### 14.5. Marble không đo thời gian thực

`'-a-b----|'` là lịch ảo. Nó chứng minh pipeline xử lý đúng thứ tự nếu notifications có lịch đó; không chứng minh user gõ theo một phân bố thực tế hay backend luôn trả trong vài milliseconds. Measurement ngoài production cần thêm request logs và performance marks có điều kiện.

## 15. Đo nguồn subscription trước và sau mà không double-count

Sau khi có `SubscriptionProbe`, thử instrument riêng **nguồn route/form** và **consumer VM**, không cộng lẫn chúng với HTTP metrics.

### 15.1. Một sơ đồ subscriptions của baseline

```text
LegacyOrdersComponent
  ├── subscribe(route.paramMap)           [outer route]
  ├── subscribe(termControl.valueChanges) [outer form]
  ├── subscribe(GET c-1/'')                [manual inner #1]
  ├── subscribe(GET c-1/'a')               [manual inner #2]
  ├── subscribe(GET c-1/'ab')              [manual inner #3]
  └── subscribe(GET c-2/'ab')              [manual inner #4]

After destroy:
  route/form unsubscribed
  GET #1, #2 vẫn active nếu chưa complete
```

### 15.2. Sơ đồ subscriptions của bản cải tiến

```text
ImprovedOrdersComponent
  └── AsyncPipe subscribes(vm$) [1 view consumer]
       └── combineLatest
            ├── subscribes(customerId$ ← route.paramMap)
            └── subscribes(term$ ← form.valueChanges)
                 └── switchMap
                      ├── GET #1 at t0 (cancel t400)
                      ├── GET #2 at t400 (cancel t410)
                      └── GET #3 at t410 (success t420)

After destroy:
  AsyncPipe and route/form source subscriptions ended
  HTTP active = 0
```

Trong một pipeline thực, `switchMap` nằm **sau combineLatest**, không phải bên trong nhánh `term$`; hình biểu diễn theo đường consumer để nhấn mạnh ownership. Việc tạo GET phụ thuộc **cặp source values**, không chỉ riêng FormControl.

### 15.3. Một kiểm tra runtime cho `shareReplay`

```ts
// subscription-sharing.spec.ts
import { Subject, shareReplay } from 'rxjs';
import { SubscriptionProbe } from './subscription-probe';

it('distinguishes upstream and downstream subscriptions', () => {
  const probe = new SubscriptionProbe();
  const source = new Subject<number>();
  const shared$ = source.pipe(
    probe.track('upstream'),
    shareReplay({ bufferSize: 1, refCount: true }),
    probe.track('downstream')
  );

  const a = shared$.subscribe();
  const b = shared$.subscribe();

  expect(probe.snapshot('upstream').started).toBe(1);
  expect(probe.snapshot('upstream').active).toBe(1);
  expect(probe.snapshot('downstream').started).toBe(2);
  expect(probe.snapshot('downstream').active).toBe(2);

  a.unsubscribe();
  expect(probe.snapshot('upstream').active).toBe(1);
  b.unsubscribe();
  expect(probe.snapshot('upstream').active).toBe(0);
  expect(probe.snapshot('downstream').active).toBe(0);
});
```

**Kết quả đúng:** “hai consumers” không đồng nghĩa “hai upstream subscriptions”. `refCount:true` giúp upstream subscription được dọn khi subscriber cuối rời đối với source đang active. Tuy nhiên `shareReplay` giữ buffer/cache có những semantics khác sau complete, nên không suy rằng mọi dữ liệu được xóa ngay khi refCount bằng 0.

### 15.4. Cẩn trọng khi source đã complete

HTTP GET one-shot complete khi response đến, nên `shareReplay` có thể replay kết quả cho consumer mới mà không gửi lại HTTP, tùy cấu hình/cách reuse Observable. Khi đo “request count sau navigation”, cần xác định **cache key**, **invalidation**, **lifetime của Observable instance** và đã có reset hay chưa. Một service root lưu `shared$` khác với component tạo mới `shared$` mỗi lần render.

## 16. Cùng phép đo khi dùng `toSignal` thay `AsyncPipe`

`toSignal` chuyển Observable thành một Signal đọc từ template. Nó **subscribe tại thời điểm khởi tạo bridge**, thường trong component/feature facade injection context, và tự dọn theo `DestroyRef` của owner. Do đó **mục tiêu đo vẫn là một consumer và đúng teardown**, không phải bắt buộc dùng đúng `AsyncPipe`.

### 16.1. Thay view consumer bằng một Signal

Giữ nguyên pipeline `vm$` của `ImprovedOrdersComponent` và thêm field:

```ts
// Fragment cần đặt trong component có readonly vm$ đã khai báo.
import { computed } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

readonly vm = toSignal(this.vm$);

readonly visibleOrderCount = computed(() => {
  const state = this.vm();
  return state?.kind === 'success'
    ? state.orders.length
    : 0;
});
```

Template chỉ đọc `vm()` thay cho `vm$ | async`:

```html
@if (vm(); as state) {
  <p data-testid="state">{{ state.kind }}</p>
  @if (state.kind === 'success') {
    @for (order of state.orders; track order.id) {
      <p data-testid="order">{{ order.description }}</p>
    }
  }
} @else {
  <p data-testid="state">initializing</p>
}
```

**Đừng giữ cả `AsyncPipe` và `toSignal` đọc một cold `vm$` không shared trong cùng component** nếu muốn chỉ một source subscription. `toSignal` tạo subscription ngay, trong khi `AsyncPipe` subscribe khi template render; cả hai có thể tạo hai GET.

### 16.2. Những gì bảng đo có thể thay đổi

| Đặc tính | `AsyncPipe` | `toSignal` |
| --- | --- | --- |
| Thời điểm subscribe | Khi template view chứa binding được tạo. | Khi lời gọi `toSignal` chạy. |
| Owner cleanup | Embedded view/component pipe lifetime. | `DestroyRef` của injection context chứa bridge. |
| Initial value | Binding có thể trả `null` trước emission. | Signal có thể là `undefined` hoặc `initialValue`. |
| Derived count | Truy cập `vm.orders.length` trong template. | `computed` từ một Signal bridge. |
| Nếu dùng cả hai cùng cold source | Có thể có hai subscriptions. | Tương tự, cần tránh/sharing. |

Không thể kết luận từ API alone rằng `toSignal` sẽ tạo **ít HTTP hơn** `AsyncPipe`. Với một consumer, cùng pipeline và cùng lifetime, request count có thể **bằng nhau**. Giá trị của Signals nằm ở read model/computed/template integration, không phải phép màu loại bỏ subscriptions.

### 16.3. Không dùng `requireSync: true` cho HTTP stream

`HttpClient.get` chưa có response ngay khi subscribe. `toSignal(vm$, {requireSync:true})` chỉ hợp lệ nếu `vm$` **bảo đảm phát đồng bộ** (ví dụ `startWith(loading)` trong pipeline không bị delayed bởi nguồn điều kiện). Nếu initial source Router không phát đồng bộ trong một bối cảnh khác, hợp đồng này có thể vỡ. Cách an toàn trong lab là `toSignal(vm$)` và template xử lý `undefined`.

### 16.4. Không dùng Signal để đếm từng event bị coalesced

Signals biểu diễn snapshot, không phải một durable event log. `toObservable(signal)` dùng hiệu ứng/reactive scheduling nên các `signal.set` đồng bộ liên tiếp có thể được coalesced trước khi quan sát. Nếu mục tiêu lab chuyển sang **đếm mọi Save command**, cần dùng event stream/NgRx actions với command ID, không dùng số Signal emissions làm bằng chứng có đủ từng command.

## 17. Bài thử mở rộng: cancellation xảy ra trước hay sau debounce?

Trong pipeline improved ban đầu, `debounceTime(300)` nằm **trước `switchMap`** theo nhánh form. Như vậy khi user đổi query tại t100, GET c-1/'' vẫn active tới t400, trừ khi nó hoàn tất sớm. Điều này có thể chấp nhận nếu UI có chủ ý hiển thị stale data trong lúc chờ; nhưng không phù hợp với yêu cầu **“gõ ký tự mới là mọi GET cũ phải bị hủy ngay”**.

### 17.1. Hai chính sách cancellation khác nhau

**Chính sách A — debounce trước request switch (lab chính):**

```ts
// Fragment, rawTerm$ và api được cung cấp trong owner thực.
rawTerm$.pipe(
  debounceTime(300),
  switchMap(term => api.search(term))
);
```

**Chính sách B — switch trước timer, cancel ngay lúc input tới:**

```ts
import { switchMap, timer } from 'rxjs';

rawTerm$.pipe(
  switchMap(term =>
    timer(300).pipe(
      switchMap(() => api.search(term))
    )
  )
);
```

Ở B, khi term mới đến, outer `switchMap` hủy **cả request cũ và timer chờ của term cũ** ngay lúc đó. Đổi lại, initial query cũng chờ 300 ms nếu không có nhánh initial riêng; khi so trước–sau, **phải thay measurement contract** để phản ánh thay đổi UX này.

### 17.2. Test hai thời điểm cancellation

Một test rõ nên:

1. Tạo GET A và giữ pending.
2. Phát input B tại t100.
3. Ở t100, kiểm tra `TestRequest(A).cancelled`:
   - A: **false** (đợi B qua debounce).
   - B: **true** (outer switch nhận input ngay).
4. Tiến fake clock tới t400, kiểm tra B được subscribe sau timer/debounce.
5. Assert không có GET A retry/late result, và view chỉ hiển thị B.

**Không gọi một phiên bản “đúng tuyệt đối” chỉ vì cancel sớm hơn.** Nếu thiết kế là stale-while-revalidate, policy có thể khác. Điều bắt buộc là UI gắn nhãn stale data, không trình bày result A như result B.

### 17.3. Thêm source route vào policy

Route change có thể cần cancel GET ngay, trong khi form changes debounce; vì thế pipeline đầy đủ phải quyết định cancellation theo **event kind**. Có thể tạo intent `{kind:'route-changed', ...}` và `{kind:'term-changed', ...}`, rồi chọn timer/no-timer sau khi đã hủy request cũ. Không nên debounce route change chỉ vì đang debounce ô nhập.

### 17.4. Lab đo mở rộng

Thêm metrics `cancelLatencyMs = time(clientCanceledA) − time(userTypedB)`. Đây là metric mới, không có trong bảng chính:

- Policy A: có thể khoảng 300 ms nếu input B qua debounce và A chưa complete.
- Policy B: gần thời điểm stream xử lý B (không suy rằng đúng 0 ms network-level).

Muốn đo latency thật, cần timestamp event nguồn và timestamp observable teardown được instrument nhất quán, không chỉ lấy một con số từ virtual marble.

## 18. Bài thử mở rộng: hai consumers có thể tạo hai request giống nhau

Sau cải tiến, một view model có thể được dùng ở hai nơi. Với cold source, **mỗi subscription thường tạo một lượt GET riêng**. `AsyncPipe`, `toSignal` và `shareReplay` quyết định số lần subscribe upstream.

### 18.1. Test reproduction: hai subscribers của cold HTTP

```ts
// duplicate-requests.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { OrdersApi } from './orders-api.service';

it('two subscriptions to cold GET create two requests', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const api = TestBed.inject(OrdersApi);
  const http = TestBed.inject(HttpTestingController);
  const source$ = api.list('c-1', '');
  const a = source$.subscribe();
  const b = source$.subscribe();

  const requests = http.match(req =>
    req.url === '/api/orders' &&
    req.params.get('customerId') === 'c-1'
  );
  expect(requests.length).toBe(2);
  requests.forEach(request => request.flush([]));

  a.unsubscribe();
  b.unsubscribe();
  http.verify();
});
```

Test này minh họa **duplicate client requests**, không khẳng định backend đã xử lý hai lần. Cùng một URL không có nghĩa Angular tự deduplicate.

### 18.2. Test sharing có chủ đích

```ts
// shared-requests.spec.ts
import { shareReplay } from 'rxjs';

it('shareReplay shares one active GET among two consumers', () => {
  // Dùng cùng TestBed setup với test ở 18.1.
  const api = TestBed.inject(OrdersApi);
  const http = TestBed.inject(HttpTestingController);

  const shared$ = api.list('c-1', '').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
  const receivedA: number[] = [];
  const receivedB: number[] = [];
  const a = shared$.subscribe(items => {
    receivedA.push(items.length);
  });
  const b = shared$.subscribe(items => {
    receivedB.push(items.length);
  });

  const one = http.expectOne(req =>
    req.url === '/api/orders' &&
    req.params.get('customerId') === 'c-1'
  );
  one.flush([]);
  expect(receivedA).toEqual([0]);
  expect(receivedB).toEqual([0]);

  a.unsubscribe();
  b.unsubscribe();
  http.verify();
});
```

Đây là một **fragment test đặt trong cùng `describe` có `beforeEach` cấu hình HTTP như 18.1**. Nếu đem ra một file riêng, phải thêm imports/TestBed setup tương ứng. `shareReplay` chỉ giúp **sharing trong cùng Observable instance**. Khi query/tenant đổi hoặc Save invalidate data, cần cache key và invalidation policy rõ; không mặc định giữ response mãi ở root service.

### 18.3. Một alias trong template thường đơn giản hơn sharing

```html
@if (vm$ | async; as vm) {
  <p>{{ vm.kind }}</p>
  @if (vm.kind === 'success') {
    <p>Số đơn: {{ vm.orders.length }}</p>
  }
}
```

Một `AsyncPipe` tạo một subscription cho khối; không cần hai `AsyncPipe` riêng chỉ để đọc cùng VM trong hai DOM nodes.

### 18.4. Đo trước–sau trong variant này

| Cấu hình | HTTP started dự kiến khi hai consumers cùng subscribe |
| --- | ---: |
| Cold `api.list(...)`, hai subscriptions | 2 |
| Cùng `shared$` có `shareReplay`, hai subscriptions đồng thời | 1 |
| Một `AsyncPipe` alias template | 1 |
| `toSignal(vm$)` một lần, mọi computed/template đọc Signal đó | 1 |
| `toSignal(vm$)` và `AsyncPipe(vm$)` cùng cold source, không share | Có thể 2 |

Đây là một **variant độc lập**. Đừng cộng số GET của nó vào kết quả 4→3 của kịch bản chính.

## 19. Thêm test HTTP error và owner destroy

Kịch bản chính không có 503; một implementation có thể pass latest-only nhưng **ngừng nhận query sau lỗi** nếu đặt `catchError` sai vị trí. Cần test tách biệt với counters mới, không cộng số vào bảng chính.

### 19.1. Error A rồi route B vẫn hoạt động

Đoạn dưới đặt trong `describe('AFTER: reactive Orders component')` của mục 12, sử dụng lại `beforeEach`, `routeParams$` và imports:

```ts
it('recovers from HTTP error on next route change', () => {
  const fixture = TestBed.createComponent(
    ImprovedOrdersComponent
  );
  const http = TestBed.inject(HttpTestingController);
  const metrics = TestBed.inject(HttpMetrics);
  fixture.detectChanges();

  expectOrderGet(http, 'c-1', '').flush(
    'Service unavailable',
    { status: 503, statusText: 'Service Unavailable' }
  );
  fixture.detectChanges();
  expect(readUi(fixture).state).toBe('error');
  expect(fixture.nativeElement.textContent)
    .toContain('Không tải được đơn hàng');

  routeParams$.next(
    convertToParamMap({ customerId: 'c-2' })
  );
  expectOrderGet(http, 'c-2', '').flush([currentOrder]);
  fixture.detectChanges();
  expect(readUi(fixture).orderLabels).toEqual(['Đơn C2']);

  expect(metrics.snapshot()).toEqual({
    started: 2,
    succeeded: 1,
    failed: 1,
    cancelled: 0,
    active: 0,
    peakActive: 1
  });

  fixture.destroy();
  http.verify();
});
```

**Bằng chứng:** một HTTP error không kết thúc outer route/form stream; GET c-2 vẫn được tạo và UI phục hồi. Nếu `catchError` nằm bên ngoài `switchMap` và trả một Observable hữu hạn, test này sẽ bắt được vấn đề.

### 19.2. Destroy khi GET active phải cancel

```ts
it('tears down an active GET when view is destroyed', () => {
  const fixture = TestBed.createComponent(
    ImprovedOrdersComponent
  );
  const http = TestBed.inject(HttpTestingController);
  const metrics = TestBed.inject(HttpMetrics);
  fixture.detectChanges();

  const pending = expectOrderGet(http, 'c-1', '');
  expect(pending.cancelled).toBeFalse();
  expect(metrics.snapshot().active).toBe(1);

  fixture.destroy();
  expect(pending.cancelled).toBeTrue();
  expect(metrics.snapshot()).toEqual({
    started: 1,
    succeeded: 0,
    failed: 0,
    cancelled: 1,
    active: 0,
    peakActive: 1
  });
  http.verify({ ignoreCancelled: true });
});
```

Trong scenario chính, lúc destroy đã không còn GET active; do đó chỉ thấy `active=0` sau destroy **chưa chứng minh** AsyncPipe teardown đúng khi HTTP còn pending. Test này cố ý giữ GET active trước khi destroy để kiểm tra đường lifecycle.

### 19.3. Test route thiếu customerId

```ts
it('removes obsolete GET and shows no-customer state', () => {
  const fixture = TestBed.createComponent(
    ImprovedOrdersComponent
  );
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();
  const pending = expectOrderGet(http, 'c-1', '');

  routeParams$.next(convertToParamMap({}));
  expect(pending.cancelled).toBeTrue();
  http.expectNone(req => req.url === '/api/orders');
  fixture.detectChanges();
  expect(readUi(fixture).state).toBe('no-customer');

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
});
```

Nếu dùng `filter(customerId => !!customerId)` **trước `switchMap`** thay vì branch `no-customer`, emission missing ID có thể không đến được `switchMap`, làm GET c-1 tiếp tục active. Test này phát hiện lỗi đó.

### 19.4. Phân biệt failed, canceled và empty success

- 503 ⇒ `HttpMetrics.failed++`, UI `error`.
- Route change khi GET pending ⇒ `cancelled++`, không hiển thị lỗi cũ.
- `flush([])` với status 200 ⇒ `succeeded++`, UI `success` có 0 orders.

Ba tình huống không được gộp thành `catchError(() => of([]))` rồi báo tất cả là danh sách rỗng.

## 20. Đưa phép đo sang NgRx Store/Effects mà không sai ownership

Khi state Orders được chia sẻ giữa nhiều routes hoặc components, có thể chuyển read model vào NgRx Store; **phương pháp đo không đổi**, nhưng **owner của HTTP subscription thay đổi**. Component đọc selector/Signal, Effects runner xử lý Actions. Destroy một view không mặc định destroy root Effect.

### 20.1. Typed actions có request identity

```ts
// orders.actions.ts
import { createAction, props } from '@ngrx/store';
import { Order } from './orders.models';

export const ordersLoadRequested = createAction(
  '[Orders Page] Load Requested',
  props<{
    readonly requestId: string;
    readonly customerId: string;
    readonly term: string;
  }>()
);

export const ordersLoadSucceeded = createAction(
  '[Orders API] Load Succeeded',
  props<{
    readonly requestId: string;
    readonly customerId: string;
    readonly orders: readonly Order[];
  }>()
);

export const ordersLoadFailed = createAction(
  '[Orders API] Load Failed',
  props<{
    readonly requestId: string;
    readonly customerId: string;
    readonly message: string;
  }>()
);
```

### 20.2. Effect: latest-only trong đúng một owner

```ts
// orders.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import { OrdersApi } from './orders-api.service';
import {
  ordersLoadRequested, ordersLoadSucceeded,
  ordersLoadFailed
} from './orders.actions';

@Injectable()
export class OrdersEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(OrdersApi);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(ordersLoadRequested),
    switchMap(action =>
      this.api.list(action.customerId, action.term).pipe(
        map(orders => ordersLoadSucceeded({
          requestId: action.requestId,
          customerId: action.customerId,
          orders
        })),
        catchError(() => of(ordersLoadFailed({
          requestId: action.requestId,
          customerId: action.customerId,
          message: 'Không tải được đơn hàng'
        })))
      )
    )
  ));
}
```

**Ranh giới owner:** `switchMap` ở đây là **global trong instance Effect**. Nếu hai tabs độc lập cùng dispatch `ordersLoadRequested`, B có thể hủy GET A của tab khác. Trong feature nhiều owners, phải partition theo scope/route instance hoặc có một query coordinator rõ; cũng cần lifecycle/cancellation khi scope đóng. Không mặc định copy Effect này cho ứng dụng multi-tab.

### 20.3. Reducer tránh stale success/failure từ nguồn khác

```ts
// orders.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { Order } from './orders.models';
import {
  ordersLoadRequested, ordersLoadSucceeded,
  ordersLoadFailed
} from './orders.actions';

export interface OrdersState {
  readonly activeRequestId: string | null;
  readonly customerId: string | null;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly orders: readonly Order[];
  readonly message: string | null;
}

export const initialOrdersState: OrdersState = {
  activeRequestId: null,
  customerId: null,
  status: 'idle',
  orders: [],
  message: null
};

export const ordersReducer = createReducer(
  initialOrdersState,
  on(ordersLoadRequested, (state, action): OrdersState => ({
    ...state,
    activeRequestId: action.requestId,
    customerId: action.customerId,
    status: 'loading',
    orders: [],
    message: null
  })),
  on(ordersLoadSucceeded, (state, action): OrdersState => {
    if (state.activeRequestId !== action.requestId ||
        state.customerId !== action.customerId) {
      return state;
    }
    return {
      ...state,
      activeRequestId: null,
      status: 'success',
      orders: action.orders,
      message: null
    };
  }),
  on(ordersLoadFailed, (state, action): OrdersState => {
    if (state.activeRequestId !== action.requestId ||
        state.customerId !== action.customerId) {
      return state;
    }
    return {
      ...state,
      activeRequestId: null,
      status: 'error',
      message: action.message
    };
  })
);
```

**Bổ sung production:** Nếu cùng customer có hai queries, `requestId` vẫn phân biệt request hiện hành. Với multiple scopes/tenants và cached entity state, partition theo scope và guard data authorization, không chỉ dùng một reducer global. Ví dụ trên cố ý nhỏ để giải thích metric boundary.

### 20.4. Reducer test có thể bắt stale result mà Effect đã hủy

```ts
// orders.reducer.spec.ts
import {
  ordersReducer, initialOrdersState
} from './orders.reducer';
import { staleOrder } from './orders.models';
import {
  ordersLoadRequested, ordersLoadSucceeded
} from './orders.actions';

it('does not overwrite current request B with stale A', () => {
  const afterA = ordersReducer(
    initialOrdersState,
    ordersLoadRequested({
      requestId: 'r-A',
      customerId: 'c-1',
      term: ''
    })
  );
  const afterB = ordersReducer(
    afterA,
    ordersLoadRequested({
      requestId: 'r-B',
      customerId: 'c-2',
      term: 'ab'
    })
  );
  const stale = ordersReducer(
    afterB,
    ordersLoadSucceeded({
      requestId: 'r-A',
      customerId: 'c-1',
      orders: [staleOrder]
    })
  );

  expect(stale).toBe(afterB);
  expect(stale.activeRequestId).toBe('r-B');
  expect(stale.orders).toEqual([]);
});
```

Reducer guard giúp bảo vệ state khỏi stale actions đến từ cache, Effect khác hoặc các nguồn result độc lập, **nhưng nó không tự hủy HTTP A**. Muốn đo cancellation, vẫn phải test subscriptions/`HttpTestingController` ở tầng Effects.

### 20.5. Store selectors/Signals không phải HTTP request source

`store.selectSignal(selectOrders)` đọc state đã có; nó không tự tạo GET. GET chỉ xảy ra khi command/action được điều phối qua Effect/repository thích hợp. Đừng cộng số lần selector được đọc hoặc `computed` được evaluate vào request count.

### 20.6. Không so owner khác nhau mà không ghi giả định

Trong lab chính, `AsyncPipe` thuộc view nên destroy hủy GET. Trong NgRx root Effect, destroy view **không tự hủy GET**; muốn có cùng acceptance criterion cần `scopeClosed` action/`takeUntil` matching scope, hoặc owner Effects được scope theo feature và có teardown. Khi so số requests sau destroy, phải ghi **owner configuration** rõ — nếu không, “bản Store kém hơn” là kết luận sai từ hai hợp đồng lifetime khác nhau.

## 21. Từ deterministic test sang đo thực tế trong ứng dụng

Một test có virtual time cho **bằng chứng đúng/sai trong tình huống cụ thể**. Khi muốn kiểm tra performance trên app đang chạy, cần thay đổi cách thu thập dữ liệu nhưng vẫn giữ các định nghĩa metric.

### 21.1. Ba cấp bằng chứng cần tách

| Cấp | Dùng để xác minh | Giới hạn |
| --- | --- | --- |
| **Virtual TestScheduler** | Timeline subscriptions, operator cancel/queue/parallel/drop. | Không đo latency/CPU/network thật. |
| **Angular HttpTestingController + fixture** | Số HTTP client attempts do test điều khiển, cancellation, state và DOM. | Không có backend thực hay network variability. |
| **App instrumentation / DevTools / backend logs** | Network timings, bytes, backend effects, frame/render profiling. | Có nhiễu, cache, user behavior, sampling/permissions. |

Không dùng “test này pass” để kết luận “giảm 25% traffic toàn hệ thống”. Lab chỉ chứng minh **4→3 HTTP starts với chuỗi input được mô tả**.

### 21.2. Một measurement record không ghi dữ liệu nhạy cảm

```ts
// measurement-record.ts
export interface DataFlowMeasurement {
  readonly experimentId: string;
  readonly variant: 'legacy' | 'improved';
  readonly scenario: string;
  readonly checkpoint: string;
  readonly started: number;
  readonly succeeded: number;
  readonly failed: number;
  readonly cancelled: number;
  readonly active: number;
  readonly peakActive: number;
  readonly visibleTransitions: number;
  readonly staleViolationCount: number;
  readonly durationMs: number;
}

export function hasConsistentRequestCounts(
  record: DataFlowMeasurement
): boolean {
  return record.started ===
    record.succeeded +
    record.failed +
    record.cancelled +
    record.active;
}
```

Trong production, `experimentId` là một mã nhóm đo không tiết lộ người dùng; `scenario` nên là loại hành vi (ví dụ `'rapid-search-route-change'`) chứ **không chứa query thật, customer ID, URL có token hoặc order payload**. Nếu cần correlation, dùng ID đã được bảo vệ theo chính sách observability. Một metric không cần PII thì đừng thu PII.

### 21.3. Khi đo latency thật, phải chọn mốc bắt đầu

“Thời gian tìm kiếm” có ít nhất ba nghĩa:

1. Từ lúc user gõ ký tự cuối tới khi request bắt đầu: **debounce/scheduling delay**.
2. Từ lúc request bắt đầu tới khi HTTP response tới client: **network/API latency**.
3. Từ lúc user gõ tới khi **DOM hiển thị kết quả hợp lệ**: **perceived latency**.

Một refactor tăng debounce từ 100 ms lên 500 ms có thể giảm request count nhưng tăng perceived latency. Đừng báo chỉ số request thấp hơn như một cải tiến vô điều kiện; cần theo dõi cả UX/quality.

### 21.4. Không đo “trung bình” từ một lần chạy

Nếu chạy production/real-browser benchmarks, nên:

- Dùng cùng tập input được replay hoặc so nhóm tương đương.
- Warm/cold cache phân biệt; auth/tenant/network/CPU conditions ghi rõ.
- Chạy đủ lượt để có phân bố, không chỉ một số trung bình.
- Quan sát p50/p95/p99 khi phù hợp, cùng error/abandonment rate.
- Không làm backend bị quá tải bằng load test ngoài phạm vi cho phép.
- Tách cancellation dự kiến khỏi lỗi mạng thật.

Ở lab test, thời gian virtual giúp **lặp lại y hệt timeline**; ở production, variation là hiện tượng cần phân tích thay vì che giấu.

### 21.5. Có thể thêm timestamp bằng instrumentation không?

Trong browser, có thể đo mốc bằng `performance.now()` trong những callback có owner rõ, nhưng **`performance.now()` là thời gian thật**. Không trộn timestamp này trực tiếp với `tick(300)` hoặc `TestScheduler` frames trong một phép trừ. Với deterministic tests, ưu tiên virtual scheduler frame; với runtime, dùng các marks có correlation ID và privacy policy.

### 21.6. Khi nào cần network panel, heap và render profiler?

- **Network panel:** xác nhận số lượt gửi thực qua browser, status canceled/aborted, response timing/size.
- **Angular profiler/devtools:** quan sát việc change detection/render khi nghi có cập nhật DOM thừa.
- **Heap/allocation profiling:** kiểm tra retained objects/subscriptions khi mở–đóng component nhiều lần; chỉ một callback sau destroy là bằng chứng bug, nhưng không đủ đo memory leak size.
- **Backend logs/metrics:** xác nhận server work và transaction semantics; client abort không đủ để kết luận.

Đây là các **phép đo bổ sung**, không cần để hoàn thành deterministic lab chính.

## 22. Bẫy đo lường dễ tạo kết luận sai

| Bẫy | Tại sao sai | Cách đo đúng |
| --- | --- | --- |
| Đếm số chữ `subscribe` trong source rồi gọi là runtime subscriptions | `AsyncPipe/toSignal/Effects` vẫn subscribe bên dưới. | Instrument `defer/finalize` tại đúng boundary. |
| Gọi `finalize` là HTTP success | Finalize chạy cả khi cancel/error. | Ghi terminal reason riêng bằng response/error markers. |
| Chỉ assert state cuối đúng | A có thể vẫn chạy hoặc stale result bị che bởi guard. | Assert `cancelled`/`expectSubscriptions` song song UI. |
| Chỉ assert số requests giảm | Có thể đã bỏ cả request cần thiết. | Test user intent, freshness, error recovery. |
| Đo baseline ở mạng chậm, after ở cache nóng | Không cùng điều kiện. | Cố định test backend hoặc phân nhóm cache conditions. |
| So số transitions từ số checkpoints khác nhau | Snapshot sampling bias. | Cùng checkpoints và DOM probe. |
| Coi nhiều DOM transitions là tốt | Một transition có thể là stale regression. | Ghi valid/invalid state invariants. |
| Coi canceled là request fail | Cancel có thể là hành vi expected của latest-only. | Có taxonomy cancel reason, không trộn error. |
| Coi canceled là server rollback | Client không thể chứng minh backend chưa commit. | Backend contract/status lookup khi cần. |
| Dùng `http.verify()` để chứng minh không còn request đã match | `expectOne/match` đã loại request khỏi unmatched list. | Giữ `TestRequest` reference, check `cancelled`/flush/metrics. |
| Lấy số sau cleanup thay checkpoint t440 | Baseline sau cleanup cũng active=0, che orphan bug. | Ghi snapshot **trước** cleanup và sau destroy. |
| `Subject` route reused giữa tests | Subscriber/values có thể rò sang spec khác. | Fresh Subject và TestBed trong mỗi spec. |
| `of(data)` làm HTTP complete đồng bộ | Không còn cửa sổ A/B overlap, che race. | Giữ `TestRequest` pending hoặc cold delay. |
| `shareReplay` được coi là cache đúng mãi | Sai key/tenant/invalidation có thể stale/leak data. | Chọn cache key/lifetime/auth scope và test reset. |
| Hai `AsyncPipe` trên cold stream | Có thể tạo hai GET, làm after count sai. | Một template alias hoặc sharing có kiểm thử. |
| `toSignal` được tạo mỗi lần getter chạy | Có thể tạo nhiều subscriptions và injection context lỗi. | Tạo một bridge trong field/constructor đúng context. |
| `takeUntilDestroyed` root service giả như component-scoped | Destroy view không dọn root owner. | Test đúng injector scope. |
| NgRx root Effect bị so với view AsyncPipe mà không ghi owner | Hai lifetime khác nhau. | Thống nhất yêu cầu hoặc nêu rõ khác policy. |
| `debounceTime` trước `switchMap` mà giả định cancel tại lúc gõ | B chỉ tới switchMap sau debounce. | Test exact cancellation frame. |
| GET với cùng query bị `distinctUntilChanged` bỏ dù user bấm Refresh | Refresh là action intent khác một filter change. | Test refresh cùng filter có request hợp lệ. |
| Dùng `detectChanges` để kết luận auto-scheduling | Test chủ động ép render. | Để Angular render theo notification, chờ stable rồi assert DOM. |
| Viết `TestScheduler` và `fakeAsync` vào cùng một giả định clock | Không mặc định cùng scheduler queue. | Tách operator và component tests. |
| Bỏ qua HTTP 503 | Có thể Effect/VM outer chết sau lỗi đầu. | Test error A rồi query B success. |
| Chỉ đo một route instance | Root `switchMap` có thể cross-cancel tabs độc lập. | Thêm per-scope concurrency test. |
| Thay GET policy rồi áp luôn cho POST/PATCH | Có thể hủy command bắt buộc. | Tách read/latest-only và write/ACK queues. |

### 22.1. Phân biệt được ba lỗi chỉ từ metric?

**Case A: started cao, active về 0, UI stale.** Có thể là `mergeMap` hoặc nested subscribe để mọi request hoàn tất nhưng update sai thứ tự. Cần test request identity/DOM, không chỉ cleanup.

**Case B: started thấp, active 0, UI thiếu dữ liệu.** Có thể là `exhaustMap` bỏ refresh hoặc `distinctUntilChanged` lọc nhầm command. Cần test request **bắt buộc** được tạo, không chỉ yêu cầu “ít GET”.

**Case C: started hợp lý, active 0 sau destroy nhưng lệnh Save mất ACK.** Có thể đã dùng `switchMap`/`takeUntilDestroyed` cho command write. Cần commandId/ACK/version/idempotency tests, không thể đánh giá bằng GET lab metric.

### 22.2. Một heuristic hỗ trợ code review

Khi ai đó nói “đã tối ưu”, hỏi theo thứ tự:

1. **Kịch bản nào?** Có thể replay bằng test không?
2. **Đại lượng nào?** Có phân biệt started/active/cancelled/succeeded không?
3. **Cùng owner không?** Component, facade hay root Effect?
4. **UI đúng không?** Có stale/empty/error violations?
5. **Có đổi semantics không?** Debounce/cancel/refresh/write commands?
6. **Bằng chứng nào?** HTTP TestRequest, subscription marbles, DOM, backend logs?

Một lời giải thích có cả sáu yếu tố đáng tin cậy hơn một câu “ít request hơn nên tốt hơn”.

## 23. Mở rộng lab thành kế hoạch regression thực tế

Khi đem bài vào dự án thật, nên tách **những ca có thể đo** theo tầng để tránh E2E quá lớn.

### 23.1. Matrix kiểm thử tối thiểu

| Nhóm | Kịch bản | Công cụ | Acceptance |
| --- | --- | --- | --- |
| **Số request** | Gõ `a→ab` nhanh | `fakeAsync/tick + HttpTestingController` | Không tạo GET trung gian `a` nếu debounce policy. |
| **Latest-only** | GET A pending, route B tới | `TestRequest.cancelled` | A cancel, B bắt đầu. |
| **Resource lifecycle** | Destroy view khi GET pending | Fixture + Http metrics | GET owned by view canceled, active=0. |
| **DOM correctness** | Response B rồi stale A | Fixture + UI probe | Không có stale visible state. |
| **Error recovery** | 503 rồi query mới | HTTP testing | UI error rồi success; outer stream sống. |
| **Empty vs error** | `flush([])` vs 503 | UI probe | `success([])` khác `error`. |
| **Initial load** | Mở route có customer ID | HttpTestingController | Một GET initial ngay theo contract. |
| **Missing route ID** | customerId = null | Router mock | No-customer, không GET ID rỗng, cancel request cũ. |
| **Debounce timing** | Query input chưa ổn định | Virtual clock | Chỉ GET sau deadline xác định. |
| **Render scheduling** | AsyncPipe/Signal notify | `whenStable`/fixture | DOM cập nhật theo cấu hình Angular. |
| **Duplicate consumers** | Hai template bindings | HTTP match/request count | Không gửi hai GET ngoài ý định. |
| **Subscription accounting** | Subscribe/unsubscribe nhiều consumers | `SubscriptionProbe` | Started=ended+active, owner đúng. |
| **Sharing/cache** | Có/không `shareReplay` | Unit + HTTP | Upstream request count theo contract. |
| **Cross-scope** | Hai panels độc lập | Owner/scope test | Không cancel request của panel khác. |
| **NgRx stale action** | Success A sau B đang active | Reducer unit test | A bị bỏ, không ghi đè B. |
| **Commands** | Save khi route đổi | Effects/API contract | GET được hủy nhưng Save không mất ACK trái policy. |
| **Auth** | Tenant switch/logout | Repository/backend test | Không hiển thị cache scope cũ. |

### 23.2. Một bảng lưu kết quả đo đúng định dạng

```text
Scenario: rapid-search-route-change
Variant: legacy
Checkpoint: t440-after-destroy-before-test-cleanup
Started: 4
Succeeded: 2
Failed: 0
Cancelled: 0
Active: 2
PeakActive: 4
VisibleTransitions: 2
StaleViolationCount: 1

Scenario: rapid-search-route-change
Variant: improved
Checkpoint: t440-after-destroy-before-test-cleanup
Started: 3
Succeeded: 1
Failed: 0
Cancelled: 2
Active: 0
PeakActive: 1
VisibleTransitions: 1
StaleViolationCount: 0
```

Hai records có **cùng checkpoint và scenario**, nhưng **không phải benchmark production**. Người học có thể đối chiếu với `HttpMetrics.snapshot` và `UiTrace` từ hai tests đã viết.

### 23.3. Dùng một “quality gate” rõ hơn chỉ đếm requests

```ts
// quality-gate.ts — pure function trên measurement records.
import { DataFlowMeasurement } from './measurement-record';

export function passesLabGate(
  record: DataFlowMeasurement
): boolean {
  return record.started ===
      record.succeeded +
      record.failed +
      record.cancelled +
      record.active &&
    record.active === 0 &&
    record.staleViolationCount === 0;
}
```

Với main scenario **t440 after destroy**, baseline FAIL vì `active=2` và stale violation, improved PASS. Gate này **không đủ** cho nghiệp vụ bắt buộc tạo request hoặc error recovery; phải kết hợp các tests trong matrix. Một hệ thống có `started=0, active=0, stale=0` cũng sẽ pass hàm trên dù không tải gì; do đó không dùng riêng gate này làm toàn bộ acceptance.

### 23.4. Giới hạn của việc tự động phát hiện stale UI

`readUi` chỉ lấy label, không biết `customerId` gốc nếu payload không chứa hoặc UI không render metadata. Với test lab, payload `'Đơn C1 cũ'` đủ để thấy sai. Ở hệ thống thật, test state-level nên gắn **query key/requestId/scopeId** và kiểm tra identity. Không xuất nhãn hoặc ID người dùng thật vào telemetry công khai.

### 23.5. Hệ quả về UX và bảo mật

Một UI lộ order của customer c-1 khi đang ở route c-2 là một **lỗi phân tách dữ liệu trên client**, không chỉ “UI giật”. Khi có nhiều tenants/users, phải reset/partition cache và backend xác thực phân quyền. Client latest-only guard giúp không render stale result từ một luồng, nhưng không thay được server authorization hay isolation của các nguồn khác.

## 24. Bài tập thực hành và câu hỏi đo lường

Các bài tập được thiết kế cho **đúng kịch bản giả định ở mục 3** trừ khi đề nêu một biến thể riêng. Không cộng kết quả của các bài biến thể vào bảng chính. Hãy tự vẽ timeline/viết assertions trước khi mở đáp án ở mục 25.

### Bài 1 — Định nghĩa đúng từng metric

Phân biệt `HTTP started`, `HTTP active`, `HTTP cancelled`, `outer subscription started` và `visible transition`. Một `finalize` callback có thể là bằng chứng chắc chắn cho metric nào?

### Bài 2 — Tính GET count của baseline

Với input t0 route c-1/query rỗng, t0 “a”, t100 “ab”, t410 route c-2, component legacy gọi `load()` mỗi lần route hoặc form phát. Có bao nhiêu GET trước khi response đầu tiên được flush? Liệt kê params từng GET.

### Bài 3 — Tính GET count của improved

Phiên bản improved phát initial term ngay và debounce 300 ms cho form changes. Bao nhiêu GET đến t410? Request “a” có được tạo không? Ở t400 request nào bị cancel?

### Bài 4 — Baseline sau trả response đảo thứ tự

Test flush GET c-2/ab tại t420 rồi GET c-1/ab tại t430. Mô tả nội dung DOM cuối, current route và invariant bị vi phạm.

### Bài 5 — Bản cải tiến xử lý response stale thế nào?

Tại t430, người học có thể gọi `ab.flush([staleOrder])` trên `TestRequest` c-1/ab đã bị cancel không? Cách test đúng để chứng minh không có stale UI là gì?

### Bài 6 — Conservation equation baseline

Tại t440 trước cleanup, baseline đã start 4 GET, hai response thành công, không có HTTP error hay cancellation. Tính `active`. Sau fixture.destroy, số này thay đổi không và vì sao?

### Bài 7 — Conservation equation improved

Tại t440, improved start 3 GET, một thành công, hai cancellations, không failure. Tính `active`. Nếu metrics báo active=1 thì điều gì có thể sai trong instrumentation hoặc owner?

### Bài 8 — Tỷ lệ giảm request

Từ 4 GET xuống 3 GET trong cùng kịch bản, phần trăm giảm là bao nhiêu? Có hợp lệ nói “giảm 25% network bandwidth/backend CPU” không?

### Bài 9 — Peak active và concurrency

Tại t410, baseline có bốn GET pending; improved có một GET pending. Tỷ lệ giảm peak active là bao nhiêu? `peakActive` có cho biết backend thực hiện tối đa bao nhiêu transaction đồng thời không?

### Bài 10 — Số DOM transitions và chất lượng UI

Baseline có snapshots loading→Đơn C2→Đơn C1 cũ, improved có loading→Đơn C2→Đơn C2. Vì sao không nên kết luận “baseline cập nhật UI tốt hơn” chỉ vì có hai transitions?

### Bài 11 — Dùng `finalize` sai mục đích

Developer đo:

```ts
api.list(id, term).pipe(
  finalize(() => completedCount++)
);
```

Khi GET A bị hủy bởi `switchMap`, counter sẽ tăng không? Nên đặt tên counter và phân loại outcomes thế nào?

### Bài 12 — `defer` trong `SubscriptionProbe`

Vì sao operator đo subscription tăng `started` bên trong `defer` thay vì khi pipeline được khai báo? Nếu hai consumers subscribe cùng cold source, started nên tăng bao nhiêu?

### Bài 13 — Vị trí `track` so với `shareReplay`

Cho hai consumers `a` và `b` subscribe cùng một stream:

```ts
source$.pipe(
  probe.track('upstream'),
  shareReplay({ bufferSize: 1, refCount: true }),
  probe.track('downstream')
);
```

Tính `upstream.started` và `downstream.started` khi cả hai cùng active. Khi b unsubscribe sau a, upstream.active là bao nhiêu?

### Bài 14 — Initial query bị debounce nhầm

Nếu thay `term$` bằng `termControl.valueChanges.pipe(startWith(''), debounceTime(300))`, GET ban đầu bắt đầu lúc nào? Vì sao kịch bản trước–sau không còn công bằng nếu baseline GET ngay t0?

### Bài 15 — Marble latest-only

Cho `queries$=hot('-a-b-----|')`, A cold `'-----x|'`, B cold `'-x|'`, dùng `switchMap`. Viết result marble, subscriptions của A và B, và frame complete.

### Bài 16 — Marble với `mergeMap`

Cùng nguồn bài 15 nhưng dùng `mergeMap`. Viết output marble và giải thích tại sao UI có thể stale nếu map mọi emission vào một field `orders`.

### Bài 17 — Consumer unsubscribe trước response

Query A tại t1, GET A next dự kiến t7. Owner unsubscribe ở t4. Có result được phát không? Subscription marble của GET A là gì?

### Bài 18 — Debounce và cancellation latency

GET initial đang pending; user gõ query B tại t100; B vượt `debounceTime(300)` ở t400. Với `debounceTime → switchMap`, GET initial bị hủy lúc nào? Muốn hủy ngay t100 thì đổi cấu trúc operator thế nào?

### Bài 19 — Error recovery

GET c-1 nhận HTTP 503, sau đó route đổi c-2. Nếu `catchError` nằm ngoài `switchMap`, pipeline có thể mất behavior nào? Viết một test gồm assertions tối thiểu về state và request.

### Bài 20 — Missing customerId

Route c-1→missing ID khi GET c-1 pending. Nếu dùng `filter(id => !!id)` trước `switchMap`, request cũ có thể còn active không? Nên phát state gì và test những assertions nào?

### Bài 21 — Hai `AsyncPipe` trên cùng cold `vm$`

Template có hai bindings `(vm$ | async)` độc lập và source của `vm$` chứa HTTP GET. Có thể bắt gặp bao nhiêu GET? Nêu hai phương án loại request trùng.

### Bài 22 — `toSignal` và request count

Component tạo `readonly vm=toSignal(vm$)`, template chỉ đọc `vm()`. Subscription bắt đầu vào lúc nào? Nếu template vẫn dùng `vm$ | async` thêm một lần, điều gì có thể xảy ra?

### Bài 23 — Signals không phải event log

User bấm Save hai lần với payload giống nhau. Nếu developer đưa các clicks vào một Signal rồi `toObservable(signal)` và đếm emissions, có thể bỏ sót event không? Nên dùng nguồn nào để bảo toàn từng command?

### Bài 24 — NgRx stale success

Store đang loading request B với `activeRequestId='r-B'`. Một `ordersLoadSucceeded` của request A đến muộn từ cache/websocket. Reducer phải làm gì? Vì sao `switchMap` trong một Effect chưa đủ để bảo vệ mọi nguồn?

### Bài 25 — NgRx Effect root và view destroy

Component dispatch `ordersLoadRequested`, root Effect tạo GET rồi component bị destroy. Có bắt buộc GET bị cancel không? Làm sao thiết kế nếu GET này chỉ thuộc route đã đóng?

### Bài 26 — GET khác Save command

Màn hình có search latest-only và nút Save tạo command bắt buộc có ACK. Có nên dùng `switchMap` cho cả hai rồi so requests after thấp hơn? Chính sách nào đúng và metric nào cần thêm cho Save?

### Bài 27 — Refresh cùng query

User bấm Refresh với đúng customerId/term hiện tại. Nếu toàn bộ query intent bị `distinctUntilChanged` theo key loại bỏ, test chỉ đếm ít GET hơn. Đây có phải cải tiến không? Cách xử lý refresh hợp lý?

### Bài 28 — Biểu đồ đo thực tế

Hai phiên bản đều pass deterministic tests. Nếu muốn đánh giá UX trên browser thật, đề xuất **ba metrics bổ sung** và nêu điều kiện kiểm soát để so sánh công bằng.

### Bài 29 — Privacy của instrumentation

Một engineer log nguyên URL chứa `customerId`, search term và auth token vào telemetry để đo request counts. Vấn đề gì và cần thiết kế bản ghi tối giản thế nào?

### Bài 30 — Bài toán hai panels

Hai panels độc lập (trái và phải) cùng dùng root `switchMap` Effect. Panel trái đang GET A, panel phải phát B. Có nguy cơ gì? Đề xuất test subscription và scope để kiểm tra không cross-cancel.

### Bài 31 — Viết test acceptance độc lập

Hãy đề xuất một `it(...)` mới xác minh destroy component **khi GET đang active**, với `HttpTestingController` và `HttpMetrics`. Ghi chính xác assertions trước và sau destroy; không dùng tình huống đã flush xong.

### Bài 32 — Lập báo cáo code review

Từ bảng trước–sau của mục 13, viết một báo cáo gồm **kết luận có bằng chứng**, **giới hạn chưa đo** và **ba rủi ro cần test tiếp**. Tránh phát biểu “sau cải tiến nhanh hơn 25%” nếu lab chưa đo latency.

## 25. Đáp án và lời giải để tự đối chiếu

<details>
<summary>Mở đáp án chi tiết cho 32 bài tập</summary>

**Bài 1.** `HTTP started` đếm attempts khi client subscribe tạo request; `active` là attempts chưa nhận response/error/cancel tại checkpoint; `cancelled` là unsubscribe trước terminal response ở client. `Outer subscription started` đếm consumer tới route/form/view model stream; `visible transition` là khác biệt giữa hai DOM snapshots liên tiếp trong tập checkpoints. `finalize` chỉ chắc chắn báo **Observable đã teardown** (complete/error/unsubscribe); không đủ để kết luận HTTP succeeded, failed hay canceled nếu không có thông tin terminal riêng.

**Bài 2.** **Bốn GET:** (1) `customerId=c-1, q=''` ở t0 khi route phát; (2) `c-1,a` khi nhập “a” t0; (3) `c-1,ab` khi nhập “ab” t100; (4) `c-2,ab` khi route đổi t410. Baseline không debounce, không hủy inner GET cũ khi input đổi, nên cả bốn active trước response đầu t420.

**Bài 3.** **Ba GET** tới t410: `c-1/''` ở t0, `c-1/'ab'` ở t400, `c-2/'ab'` ở t410. Không tạo GET `'a'` vì debounce chỉ phát “ab” sau 300 ms im lặng. Tại t400, `switchMap` unsubscribe GET c-1/''; tại t410 unsubscribe GET c-1/ab.

**Bài 4.** Route ở t430 là c-2, input “ab”, nhưng baseline `orders` bị callback từ c-1/ab ghi đè; DOM hiển thị **`'Đơn C1 cũ'`**. Vi phạm invariant “visible orders thuộc customer/query đang active”. Đây là race do subscription HTTP A không bị hủy và result không được request guard.

**Bài 5.** Không nên flush một canceled `TestRequest` để giả vờ server trả vào consumer đã unsubscribe. Assert `ab.cancelled===true` sau route c-2, flush đúng GET c-2, chờ/render, assert `orderLabels=['Đơn C2']`, tại t430 kiểm tra DOM vẫn là B, và `HttpMetrics.active===0` trước destroy. Nếu cần kiểm tra stale result từ **nguồn khác** (cache/NgRx action), dispatch stale result trực tiếp vào reducer test rồi assert guard.

**Bài 6.** `active=4−2−0−0=2`. Sau `fixture.destroy()`, outer route/form subscriptions được hủy nhưng các HTTP inner tạo độc lập trong `load()` không được lưu vào owner subscription, nên `active` vẫn **2**. Chỉ sau khi test chủ động `flush`/cleanup hai request pending, chúng mới hoàn tất; số đó **không phải snapshot t440**.

**Bài 7.** `active=3−1−0−2=0`. Nếu report active=1 tại t440, có thể một GET chưa được cancel/complete, owner teardown không dọn, interceptor miss event, double count hoặc checkpoint đo khác. Kiểm tra `TestRequest.cancelled` cho initial/ab, response của c-2 và conservation equation tại đúng mốc.

**Bài 8.** `(4−3)/4×100%=25%` GET attempts được **tránh trong kịch bản**. Không thể suy network bandwidth/backend CPU cùng giảm 25% vì request payload sizes, server work, network abort, cache và thời gian xử lý không được đo. Cũng không được kết luận UI latency giảm 25% — thực tế debounce có thể làm chờ lâu hơn.

**Bài 9.** `(4−1)/4×100%=75%` giảm **peak client HTTP attempts active** trong scenario. Đây không phải số lượng server transactions active; backend có worker pool, request queue, mạng và retry logic riêng, nên cần server instrumentation mới có kết luận về transaction concurrency.

**Bài 10.** Baseline có hai transitions nhưng **một transition đưa UI về dữ liệu sai** (c-1 dưới route c-2). Improved có một transition hữu ích và không vi phạm invariant. Chất lượng là **correctness/freshness**, không phải càng nhiều transitions càng tốt. Nếu cần, ghi staleViolationCount baseline 1, improved 0.

**Bài 11.** Counter **vẫn tăng** khi GET A bị unsubscribe, vì `finalize` chạy khi complete/error/unsubscribe. Tên `completedCount` là sai; dùng `terminatedCount` hoặc `endedCount` cho finalize tổng. Để phân loại HTTP, đặt flag khi nhận `HttpEventType.Response` hoặc `error`; nếu teardown trước cả hai thì phân loại client cancellation theo measurement boundary.

**Bài 12.** `defer` đợi đến lúc **subscribe runtime** mới tăng started; khai báo pipeline chưa tạo subscription. Hai subscribers độc lập vào cùng **cold source không share** khiến started tăng **2**. Nếu có `shareReplay` trước vị trí probe, có thể chỉ một upstream subscription nhưng hai downstream subscriptions.

**Bài 13.** Hai downstream consumers cùng dùng `shared$` ⇒ `downstream.started=2`, `upstream.started=1`. Khi a unsubscribe, b còn sống, upstream.active vẫn **1**. Khi b unsubscribe tiếp và refCount về 0, upstream.active về **0** (với source đang active và refCount:true). Không được cộng 1+2 thành “ba request”.

**Bài 14.** `startWith('')` sẽ phát đồng bộ vào `debounceTime(300)`, nên GET initial chỉ bắt đầu khoảng **t300** nếu không có input mới. Trong scenario user gõ “a” ngay t0 thì initial emission có thể còn bị thay trước deadline và **không tạo GET initial**. Như vậy request count và timing đã thay đổi contract; không so với baseline initial GET t0 mà không ghi lại assumptions.

**Bài 15.** A subscribe t1, dự kiến next t6 nhưng bị hủy tại t3 khi B tới. B subscribe t3, next t4, complete t5. Outer complete t9. Result `----b----|`; A subscriptions `-^-!`; B `---^-!`; output complete t9.

**Bài 16.** `mergeMap` giữ cả A/B. B next t4, A next t6, outer complete t9: result `----b-a--|`. Nếu callback ghi `this.orders=items` cho mọi result, A (cũ) có thể ghi đè B (mới). Việc cả hai subscriptions hoàn tất không đồng nghĩa state cuối đúng. Với latest-only, `switchMap`/request identity guard phù hợp hơn.

**Bài 17.** Không có result nào, vì consumer unsubscribe t4 trước GET A next t7. GET A subscribe t1 và unsubscribe t4: `-^--!`. Đây là **owner teardown**, không phải hủy bởi query B. Trong Angular, `AsyncPipe`/`toSignal` cleanup có thể tạo cùng hiệu ứng khi view/injector destroy.

**Bài 18.** Với `debounceTime → switchMap`, GET initial bị hủy **t400**, không phải t100, nếu còn active. Muốn cancel ngay t100 nhưng gửi GET B sau 300 ms, dùng `rawTerm$.pipe(switchMap(term=>timer(300).pipe(switchMap(()=>api.search(term)))))`. Cần thiết kế riêng initial query/route timing nếu initial GET phải bắt đầu ngay.

**Bài 19.** Outer `catchError` có thể replace pipeline và complete, khiến route c-2 sau error không tạo GET. Test: GET c-1 503 ⇒ VM `error`/DOM error; phát route c-2 ⇒ `expectOne(GET c-2)`, flush order B ⇒ VM `success`/DOM `'Đơn C2'`. Catch phải nằm trong inner `api.list(...).pipe(...)`.

**Bài 20.** Có thể. `filter(id=>!!id)` bỏ emission thiếu ID trước `switchMap` nên **không có intent mới để unsubscribe GET c-1**. Đúng: branch `switchMap(id=>id?api.list(...).pipe(...):of({kind:'no-customer'}))`. Assert pending A.cancelled true, không GET với ID rỗng, UI `no-customer`, không còn order c-1.

**Bài 21.** Có thể có **hai GET** nếu cold VM source được subscribe hai lần. Cách 1: một `@if (vm$ | async; as vm)` alias cho cả template. Cách 2: `shareReplay({bufferSize:1,refCount:true})` dùng cùng Observable instance/lifetime và test request count. Không gọi sharing là cache bền nếu chưa có invalidation/auth scope.

**Bài 22.** `toSignal` subscribe **ngay khi được tạo** trong injection context (thường component/facade initializer), không chờ template. Nếu vẫn có `vm$ | async` thứ hai, có **hai consumers** của source cold, có thể tạo hai GET. Tạo một bridge rồi mọi computed/template đọc `vm()`, hoặc share upstream có chủ đích.

**Bài 23.** Có. Signal lưu giá trị hiện hành, emissions từ `toObservable` có thể được coalesced theo scheduling/equality; hai clicks cùng payload không nhất thiết tạo hai observable notifications. Muốn bảo toàn từng command, dùng **Subject/NgRx Actions** phát từng event với `commandId`, sau đó `concatMap`/`mergeMap` theo business contract và backend idempotency.

**Bài 24.** Reducer phải **bỏ stale A**, trả lại state reference không đổi khi `requestId` không khớp active B (và khi scope/customer khác). `switchMap` chỉ điều phối HTTP trong **Effect chứa nó**, không kiểm soát cache, websocket, một Effect khác hoặc code dispatch success trực tiếp. Test reducer guard và HTTP cancellation riêng.

**Bài 25.** Không bắt buộc. Root Effects runner có owner lâu hơn component, nên destroy view không tự unsubscribe GET do Effect đang xử lý. Nếu GET chỉ thuộc route đã đóng, có thể dispatch `scopeClosed` rồi `takeUntil` matching scope, scope Effects theo feature owner hoặc dùng component-scoped facade. Test đúng lifetime; không giả định DestroyRef của component dọn root service.

**Bài 26.** Không. Search GET có thể latest-only dùng `switchMap`; Save must-preserve cần `concatMap` hoặc `mergeMap` đúng dependency/ordering, không bỏ ACK chỉ vì có request mới. Đo Save bằng **accepted commands, pending/ACK/failure/unknown outcomes, retry attempts, commandId idempotency và version conflicts**. Ít POST/PATCH hơn có thể đồng nghĩa làm mất tác vụ.

**Bài 27.** Không. Refresh là **intent mới** dù filter key giống, nên loại bỏ có thể vi phạm yêu cầu của user. Kết hợp filter changes với một refresh trigger (ví dụ `merge(filters$,refreshClicks$.pipe(withLatestFrom(filters$),map(([,f])=>f)))`) và đặt `switchMap` ở intent stream; test click Refresh cùng filter vẫn có request. Cần xử lý click khi chưa có filters nếu UX yêu cầu queue.

**Bài 28.** Ba ví dụ: (1) **perceived latency** từ ký tự cuối tới visible result hợp lệ; (2) **HTTP response time** từ request start tới response; (3) **render cost/long tasks hoặc frame budget** khi UI cập nhật. Kiểm soát browser/device/network/cache/auth state, cùng input replay, phân nhóm cold/warm cache, chạy đủ mẫu để so p50/p95 và error/abandonment. Không suy từ ba GET trong test ra kết quả performance production.

**Bài 29.** Log nguyên URL/query/token có thể lộ dữ liệu nhạy cảm và tạo rủi ro bảo mật/quyền riêng tư. Chỉ cần `experimentId`, variant, scenario category, checkpoint, counts và thời lượng; nếu phải correlate, dùng ID đã được bảo vệ, hạn chế retention/access. Không đưa token, raw query, customer/order payload vào telemetry request count.

**Bài 30.** Global `switchMap` khiến action B của panel phải hủy HTTP A của panel trái, dù hai scopes độc lập. Dùng per-scope owner/Effects hoặc partition stream theo `scopeId` với lifecycle rõ. Test dispatch A(left), B(right) khi A pending, assert GET A **không cancelled** chỉ vì B đến, B được tạo, cả hai scopes có result đúng; test close(left) chỉ hủy left.

**Bài 31.** Tạo ImprovedOrders fixture, render để AsyncPipe subscribe, bắt GET c-1 pending bằng `expectOrderGet`; trước destroy assert `pending.cancelled===false` và `HttpMetrics.active===1`; gọi `fixture.destroy()`; sau destroy assert `pending.cancelled===true`, metrics `cancelled===1,active===0` và `http.verify({ignoreCancelled:true})`. **Không flush trước destroy**, nếu không test không còn thử owner cleanup đối với active request.

**Bài 32.** Ví dụ báo cáo:

> Trong scenario `rapid-search-route-change`, bản legacy tạo 4 GET, peak active 4, còn 2 GET active sau destroy và DOM ở t430 bị stale; bản improved tạo 3 GET, peak active 1, còn 0 GET active sau destroy, giữ DOM c-2 đúng. Như vậy, trong chính scenario, request starts giảm 25% và stale UI/lifecycle violations bị loại bỏ. Đây là deterministic client test, chưa đo latency, network bytes, CPU, server resource savings hay memory retention dài hạn. Cần test thêm: HTTP 503 rồi query mới, component destroy khi GET pending, và nhiều panels/tenant scopes cùng hoạt động (đồng thời kiểm tra Save commands không bị hủy ngoài policy).

Đây là một **mẫu kết luận có giới hạn bằng chứng**. Một báo cáo đạt chuẩn phải có scenario ID, checkpoint và các phương trình số liệu khớp; không tự nâng con số giảm GET thành “nhanh hơn 25%”.

</details>

## 26. Checklist kiểm tra bài lab trước khi kết luận cải tiến

### 26.1. Kịch bản và measurement contract

1. **Cùng input:** Trước/sau nhận cùng route, query, thứ tự sự kiện và thời điểm response?
2. **Dữ liệu giả định:** Có ghi rõ customer/query, debounce duration, response mới và response stale không?
3. **Checkpoint:** Có tách t430 trước destroy, t440 sau destroy và thời điểm cleanup test không?
4. **Định nghĩa metrics:** `started/succeeded/failed/cancelled/active/peakActive` có đơn vị và ranh giới đo rõ?
5. **Conservation:** `started=succeeded+failed+cancelled+active` đúng tại mọi snapshot được công bố?
6. **Sampling:** DOM snapshots được ghi ở cùng checkpoints trên cả hai variants?
7. **Số liệu:** Kết quả 4→3 và peak 4→1 là số **dự kiến từ test**, không bị trình bày như performance benchmark thật?
8. **Tỷ lệ:** Phần trăm có đúng mẫu số và không bị gán nhầm sang latency/traffic server?

### 26.2. Subscription và HTTP lifecycle

9. **Source boundary:** Đếm outer route/form/view subscriptions khác inner HTTP subscriptions?
10. **Probe:** `defer` chỉ tăng started lúc runtime subscribe, không tại lúc khai báo stream?
11. **Terminal reason:** `finalize` được hiểu là teardown, không được coi là response success?
12. **HTTP scope:** Interceptor chỉ đếm đúng `GET /api/orders` và test providers được reset mỗi spec?
13. **Cancelled request:** Có giữ `TestRequest` reference để kiểm tra `cancelled` sau khi match?
14. **Orphan detection:** Baseline active=2 sau destroy được ghi **trước** khi flush cleanup?
15. **Improved teardown:** Có test riêng destroy view **khi GET vẫn pending**, không chỉ lúc active=0?
16. **Max concurrency:** Peak active được kiểm tra khi mọi pending requests còn sống, không sau khi flush?
17. **Duplicate consumers:** Có test cold source hai subscribers vs shared source/một template alias?
18. **Cache:** `shareReplay` có refCount/key/lifetime/invalidation phù hợp; không chia sẻ dữ liệu sai auth scope?

### 26.3. State và UI correctness

19. **Correct owner:** Orders visible luôn thuộc current customer/query theo contract?
20. **Stale result:** Có test response c-2 trước c-1/ab và assert UI không bị ghi đè?
21. **Loading:** VM loading không bị request cũ đặt false trong khi request mới pending?
22. **Error:** 503 tạo `error`, không bị hiểu là `success([])`?
23. **Recovery:** HTTP lỗi đầu không làm outer route/form stream complete, query mới vẫn chạy?
24. **Missing customer:** Route null phát `no-customer` và cancel GET cũ, không chỉ lọc bỏ input?
25. **DOM probe:** `visibleTransitions` không bị dùng như thước đo “càng nhiều càng tốt”?
26. **Change detection:** Test dùng `detectChanges` hay `whenStable` đúng câu hỏi cần chứng minh?
27. **Signals:** `toSignal` được tạo một lần trong injection context đúng, initial `undefined` được xử lý?
28. **Events:** Commands cần bảo toàn không bị nén thành Signal snapshots rồi làm mất emissions?

### 26.4. Kiến trúc, thử nghiệm và báo cáo

29. **Read vs write:** `switchMap` chỉ dùng cho read latest-only theo policy; Save có ACK/queue/idempotency riêng?
30. **NgRx scope:** Root Effects owner không bị nhầm với component-owned AsyncPipe?
31. **Multi-instance:** Hai panels/tenants không cross-cancel hay render cache nhầm scope?
32. **Virtual time:** `TestScheduler.run` và `fakeAsync/tick` được dùng riêng trong tests phù hợp?
33. **Test isolation:** Fresh `BehaviorSubject`, TestBed, Metrics, HTTP testing backend cho mỗi spec?
34. **Request verification:** `expectOne/expectNone/verify` được dùng đúng, không coi `verify` là bằng chứng rằng matched requests đã settle?
35. **Privacy:** Telemetry không thu raw URL query/token/order payload để chỉ đo count?
36. **Báo cáo:** Có kết luận với số đo, giới hạn chứng minh và kế hoạch kiểm thử tiếp?

### 26.5. Điều kiện hoàn thành của bài thực hành

Một bài thực hành được xem là đạt khi có thể:

- Tái hiện **stale UI của baseline** bằng response đảo thứ tự và ghi nhận GET còn active sau destroy.
- Chạy cùng input trên **improved pipeline** và chứng minh **request 'a' không được tạo**, GET cũ bị cancel đúng mốc, UI không stale.
- Đọc bảng **4 started/2 succeeded/0 canceled/2 active** của baseline và **3 started/1 succeeded/2 canceled/0 active** của improved tại checkpoint đã nêu, giải thích được từng đơn vị.
- Tách được **subscriber count** và **request count**, dùng instrumentation để thấy một subscription không nhất thiết là một request.
- Có test **HTTP 503 rồi phục hồi**, **destroy khi GET pending**, **duplicate consumer**, cùng ý thức về backend/Signals/NgRx lifetime.
- Viết kết luận không phóng đại rằng “25% ít GET” đồng nghĩa “25% nhanh hơn”.

## 27. Tổng kết

Đo **subscription, số request và cập nhật UI trước, sau cải tiến** là cách biến một refactor Angular reactive thành **một thí nghiệm có thể kiểm chứng**. Trong lab, component legacy tự subscribe tạo **bốn GET**, để **hai GET còn pending sau destroy**, có **peak bốn HTTP attempts active** và bị **stale UI** khi response c-1 về sau c-2. Phiên bản dùng **`AsyncPipe`, `combineLatest`, debounce và `switchMap`** tạo **ba GET**, hủy hai request lỗi thời, chỉ có tối đa một GET active và giữ DOM đúng route. Đây là các kết quả dự kiến của **kịch bản kiểm thử cố định**, không phải số liệu production.

Quan trọng hơn số request giảm là **phương pháp đo đúng tầng**: `SubscriptionProbe` với `defer/finalize` cho subscription lifecycle, `HttpMetrics`/`HttpTestingController` cho request attempts và cancellations, `TestScheduler.run` cho virtual-time semantics, và DOM snapshots/Angular fixture cho state người dùng nhìn thấy. **`finalize` không tự nói thành công; `cancelled` không chứng minh server rollback; visible transition không đo FPS; source code ít `subscribe()` không có nghĩa runtime không còn subscriptions.**

Khi mở rộng sang **Signals** và **NgRx**, tiếp tục chỉ rõ **ai sở hữu stream, ai hủy request, result nào được phép cập nhật state, và khi nào ViewModel được render**. Đừng áp latest-only của GET lên Save commands cần ACK; đừng đổi owner từ component sang root rồi so lifecycle như nhau; và đừng báo hiệu năng chưa đo. Một báo cáo trước–sau tốt bao gồm **kịch bản, definitions, checkpoints, số liệu có phương trình kiểm tra, UI invariant, giới hạn và regression tests** — nhờ đó cải tiến Angular với **RxJS, Signals và NgRx** vừa hiệu quả vừa đáng tin cậy.
