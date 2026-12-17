# Sử dụng dependency injection để thay thế nguồn khi kiểm thử

> **Chương:** RxJS trong Angular  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong Angular, luồng dữ liệu có thể đến từ HTTP, WebSocket, sự kiện DOM, router, đồng hồ, NgRx Store hoặc một service khác. Nếu class xử lý nghiệp vụ tự tạo mọi nguồn, bài kiểm thử sẽ phụ thuộc mạng, thời gian thực và trạng thái bên ngoài. **Dependency injection (DI)** cho phép cung cấp một Observable hoặc một hàm tạo Observable từ bên ngoài: khi chạy ứng dụng dùng nguồn thật, khi kiểm thử thay bằng nguồn điều khiển được.

Ý tưởng cốt lõi là **giữ nguyên logic xử lý stream, thay riêng nơi phát dữ liệu**. Ta có thể phát snapshot theo ý muốn, kiểm tra chuyển trạng thái, tạo lỗi và xác nhận hủy request cũ mà không cần gọi API thật.

## 1. Bài toán: nguồn dữ liệu gắn chặt với logic

Giả sử trang quản lý ticket hiển thị số ticket đang mở. Cách triển khai sau hoạt động khi ứng dụng chạy, nhưng service phụ thuộc trực tiếp vào HTTP:

```ts
@Injectable({ providedIn: 'root' })
export class TicketsFacade {
  private readonly http = inject(HttpClient);

  readonly openCount$ = this.http
    .get<readonly Ticket[]>('/api/tickets')
    .pipe(
      map(tickets => tickets.filter(t => t.status === 'open').length)
    );
}
```

Muốn kiểm tra quy tắc đếm ticket, test buộc phải cung cấp `HttpClient`, chặn request hoặc giả lập HTTP. Điều đó vẫn hữu ích khi kiểm tra tích hợp HTTP, nhưng làm unit test của phép biến đổi `Ticket[] → number` phụ thuộc chi tiết truyền tải. Nếu sau này nguồn chuyển sang WebSocket hay NgRx selector, cách test cũ sẽ phải thay đổi dù quy tắc đếm không đổi.

Ta tách làm hai trách nhiệm:

1. **Nguồn:** cung cấp luồng `Observable<readonly Ticket[]>`.
2. **Consumer:** nhận luồng qua DI và áp dụng RxJS operators để tạo trạng thái giao diện.

```mermaid
flowchart LR
    A[HTTP thật trong ứng dụng] --> T[InjectionToken: TICKETS_SOURCE]
    B[Subject hoặc cold observable trong test] --> T
    T --> F[TicketsFacade: map, distinctUntilChanged]
    F --> U[Component, AsyncPipe hoặc toSignal]
```

Sơ đồ thể hiện **hai cách cung cấp token ở hai môi trường**, không phải hai nguồn chạy đồng thời. Consumer chỉ biết hợp đồng kiểu dữ liệu, không biết nguồn đến từ đâu.

## 2. Tạo nguồn Observable bằng `InjectionToken`

`InjectionToken<T>` phù hợp khi thứ cần inject không phải một class cụ thể, chẳng hạn `Observable<T>`, callback hay cấu hình. Mỗi token là một định danh DI riêng; tên hiển thị trong constructor chỉ hỗ trợ debug, không tạo khóa định danh bằng chuỗi.

### 2.1. Định nghĩa kiểu dữ liệu và nguồn mặc định

```ts
import { inject, Injectable, InjectionToken } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, defer, distinctUntilChanged, map } from 'rxjs';

export interface Ticket {
  id: string;
  status: 'open' | 'closed';
}

export const TICKETS_SOURCE = new InjectionToken<
  Observable<readonly Ticket[]>
>('TICKETS_SOURCE', {
  providedIn: 'root',
  factory: () => {
    // inject() phải được gọi trong injection context của factory.
    const http = inject(HttpClient);

    // Request HTTP chỉ bắt đầu khi có subscription.
    return defer(() => http.get<readonly Ticket[]>('/api/tickets'));
  }
});

@Injectable({ providedIn: 'root' })
export class TicketsFacade {
  private readonly tickets$ = inject(TICKETS_SOURCE);

  readonly openCount$ = this.tickets$.pipe(
    map(tickets => tickets.filter(ticket => ticket.status === 'open').length),
    distinctUntilChanged()
  );
}
```

Giờ đây `TicketsFacade` không phụ thuộc `HttpClient`. Provider mặc định của `TICKETS_SOURCE` vẫn phục vụ môi trường chạy thật. Trong test, ta thay provider của token trước khi Angular tạo `TicketsFacade`.

**Điểm cần hiểu về thời điểm thực thi:** Angular tạo giá trị token khi token được resolve. Việc `inject(TICKETS_SOURCE)` lấy về một Observable **không tự subscribe**. `HttpClient` trả cold Observable: mỗi subscription có thể kích hoạt một HTTP request riêng. DI chỉ chịu trách nhiệm cấp nguồn, **không mặc nhiên chia sẻ subscription hoặc cache dữ liệu**. Nếu muốn chia sẻ request, hãy thiết kế `shareReplay` với vòng đời và chính sách cache rõ ràng ở lớp thích hợp.

Ở ví dụ này, `defer` giúp diễn đạt rõ rằng việc tạo request là hành vi khi subscribe; không gọi `inject(HttpClient)` bên trong callback `defer`, bởi callback đó có thể chạy sau khi Angular đã rời injection context. Chụp tham chiếu `http` ngay trong factory là cách an toàn.

### 2.2. Thay nguồn trong unit test bằng `BehaviorSubject`

`BehaviorSubject` phù hợp khi nguồn mô tả trạng thái hiện tại: phát ngay giá trị khởi tạo cho subscriber mới và cho phép test điều khiển các lần cập nhật bằng `next()`.

```ts
import { TestBed } from '@angular/core/testing';
import { BehaviorSubject } from 'rxjs';

describe('TicketsFacade', () => {
  let source: BehaviorSubject<readonly Ticket[]>;
  let facade: TicketsFacade;

  beforeEach(() => {
    source = new BehaviorSubject<readonly Ticket[]>([]);

    TestBed.configureTestingModule({
      providers: [
        TicketsFacade,
        {
          provide: TICKETS_SOURCE,
          useValue: source.asObservable()
        }
      ]
    });

    facade = TestBed.inject(TicketsFacade);
  });

  afterEach(() => source.complete());

  it('đếm ticket mở khi nguồn thay đổi', () => {
    const actual: number[] = [];
    const subscription = facade.openCount$.subscribe(count => {
      actual.push(count);
    });

    source.next([
      { id: 'T-1', status: 'open' },
      { id: 'T-2', status: 'closed' }
    ]);
    source.next([
      { id: 'T-1', status: 'open' },
      { id: 'T-2', status: 'open' }
    ]);
    source.next([
      { id: 'T-3', status: 'open' },
      { id: 'T-4', status: 'closed' }
    ]);

    // Giá trị 1 cuối không phát thêm vì distinctUntilChanged().
    expect(actual).toEqual([0, 1, 2, 1]);
    subscription.unsubscribe();
  });
});
```

Test không khai báo HTTP provider và không thực hiện request. Nó kiểm tra trực tiếp quy tắc chuyển đổi trạng thái: `0 → 1 → 2 → 1`. Mỗi bài test tạo một subject mới trong `beforeEach`, tránh dữ liệu phát từ test này ảnh hưởng test khác.

### 2.3. Chọn loại nguồn giả phù hợp

| Nguồn trong test | Khi dùng | Hạn chế cần nhớ |
| --- | --- | --- |
| `of(value)` | Một phản hồi cố định rồi complete | Không mô phỏng các thay đổi về sau |
| `Subject<T>` | Sự kiện chỉ phát sau khi subscriber tham gia | Không có giá trị ban đầu; phát trước subscribe có thể bị bỏ lỡ |
| `BehaviorSubject<T>` | Trạng thái có giá trị hiện tại và thay đổi liên tục | Phát đồng bộ giá trị ban đầu khi subscribe |
| `ReplaySubject<T>(n)` | Cần xác nhận phát lại `n` sự kiện | Giữ buffer; đặt `n` hữu hạn |
| `throwError(() => error)` | Kiểm tra nhánh lỗi, retry, fallback | Luồng báo lỗi ngay khi subscribe nếu không có scheduler |
| `cold()` trong `TestScheduler.run()` | Kiểm tra thứ tự, độ trễ, hủy luồng và operator theo thời gian ảo | Cần hiểu marble syntax và thời điểm subscription |

Chọn đúng dạng nguồn giúp kiểm thử gần với **ngữ nghĩa** của nguồn thật. Ví dụ: dùng `of([])` cho một luồng realtime sẽ không thể kiểm tra cập nhật về sau; dùng `Subject` cho state nhưng không phát giá trị khởi tạo dễ khiến `toSignal` hoặc template thiếu trạng thái đầu tiên.

## 3. Kiểm thử component dùng `toSignal` với cùng nguồn thay thế

Trong Angular hiện đại, component thường chuyển Observable thành Signal để đọc trong template. Ta vẫn thay nguồn ở lớp DI; component không cần biết test dùng `BehaviorSubject`.

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-ticket-summary',
  standalone: true,
  template: '<output>{{ openCount() }}</output>'
})
export class TicketSummaryComponent {
  readonly openCount = toSignal(inject(TicketsFacade).openCount$, {
    initialValue: 0
  });
}
```

```ts
import { TestBed } from '@angular/core/testing';
import { BehaviorSubject } from 'rxjs';

it('cập nhật DOM khi dữ liệu được phát từ token', () => {
  const source = new BehaviorSubject<readonly Ticket[]>([]);

  TestBed.configureTestingModule({
    imports: [TicketSummaryComponent],
    providers: [{ provide: TICKETS_SOURCE, useValue: source.asObservable() }]
  });

  const fixture = TestBed.createComponent(TicketSummaryComponent);
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent.trim()).toBe('0');

  source.next([{ id: 'T-7', status: 'open' }]);
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent.trim()).toBe('1');

  fixture.destroy();
  source.complete();
});
```

`toSignal` subscribe ngay khi được tạo, cập nhật Signal khi Observable phát và thông thường dọn subscription theo `DestroyRef` của injection context. `initialValue` định nghĩa giá trị trước emission đầu tiên; nó cần phù hợp trạng thái nghiệp vụ (trong ứng dụng có thể cần biểu diễn `loading` thay vì tạm hiển thị `0`). Không tạo `toSignal` lặp lại trong getter hoặc template vì như vậy có thể sinh nhiều subscription không cần thiết.

Nếu consumer dùng `AsyncPipe` thay cho `toSignal`, ý tưởng test vẫn giống nhau: override provider, tạo fixture, `detectChanges()`, phát dữ liệu, rồi kiểm tra DOM. Thay đổi giữa Signals và RxJS không buộc test quay lại gọi API thật.

## 4. Nguồn phụ thuộc tham số: inject một hàm tạo Observable

Một `Observable<readonly Ticket[]>` cố định phù hợp để biểu diễn trạng thái hoặc một truy vấn duy nhất. Với chức năng tìm kiếm có bộ lọc, nguồn cần nhận tham số. Đừng cố gọi `inject()` tùy ý bên trong callback của `switchMap`: callback chạy khi luồng phát, có thể nằm ngoài injection context. Hãy inject **hàm** trước, rồi gọi hàm trong operator.

```ts
import { inject, Injectable, InjectionToken } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  BehaviorSubject, Observable, distinctUntilChanged, switchMap
} from 'rxjs';

type TicketFilter = 'all' | 'open';
type LoadTickets = (filter: TicketFilter) => Observable<readonly Ticket[]>;

export const LOAD_TICKETS = new InjectionToken<LoadTickets>(
  'LOAD_TICKETS',
  {
    providedIn: 'root',
    factory: () => {
      const http = inject(HttpClient);
      return filter => http.get<readonly Ticket[]>('/api/tickets', {
        params: { status: filter }
      });
    }
  }
);

@Injectable({ providedIn: 'root' })
export class TicketSearchFacade {
  private readonly load = inject(LOAD_TICKETS);
  private readonly filterSubject = new BehaviorSubject<TicketFilter>('all');

  readonly tickets$ = this.filterSubject.pipe(
    distinctUntilChanged(),
    switchMap(filter => this.load(filter))
  );

  setFilter(filter: TicketFilter): void {
    this.filterSubject.next(filter);
  }
}
```

Trong ứng dụng thật, khi bộ lọc chuyển `all → open`, `switchMap` unsubscribe khỏi luồng cũ rồi subscribe luồng mới. Với `HttpClient`, unsubscribe thường hủy request đang chạy. **Việc hủy được điều khiển bởi luồng consumer**, còn nguồn giả được DI cung cấp có thể cho test quan sát hành vi đó.

### Kiểm tra hủy nguồn cũ mà không cần HTTP

```ts
import { TestBed } from '@angular/core/testing';
import { Observable, Subject, Subscription } from 'rxjs';

it('hủy subscription của truy vấn cũ khi đổi bộ lọc', () => {
  const responses = {
    all: new Subject<readonly Ticket[]>(),
    open: new Subject<readonly Ticket[]>()
  };
  const cancelled: TicketFilter[] = [];

  const loadMock: LoadTickets = filter => new Observable(subscriber => {
    const inner = responses[filter].subscribe(subscriber);
    return () => {
      cancelled.push(filter);
      inner.unsubscribe();
    };
  });

  TestBed.configureTestingModule({
    providers: [
      TicketSearchFacade,
      { provide: LOAD_TICKETS, useValue: loadMock }
    ]
  });

  const facade = TestBed.inject(TicketSearchFacade);
  const seen: string[][] = [];
  const subscription: Subscription = facade.tickets$.subscribe(tickets => {
    seen.push(tickets.map(ticket => ticket.id));
  });

  facade.setFilter('open');
  expect(cancelled).toEqual(['all']);

  // Một nguồn cũ vẫn cố phát cũng không cập nhật kết quả mới.
  responses.all.next([{ id: 'OLD', status: 'open' }]);
  responses.open.next([{ id: 'NEW', status: 'open' }]);
  expect(seen).toEqual([['NEW']]);

  subscription.unsubscribe();
  responses.all.complete();
  responses.open.complete();
});
```

Test chứng minh hai điều khác nhau: có **teardown** của subscription cũ (`cancelled` chứa `'all'`) và kết quả cũ không đi tới consumer (`seen` không chứa `'OLD'`). Ta không cần chờ mạng hay dùng `setTimeout()`. Trong ứng dụng, cần bảo đảm vòng đời consumer kết thúc bằng `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed()`; `switchMap` chỉ quản lý nguồn bên trong subscription hiện hành.

## 5. Kiểm thử thời gian với `TestScheduler`

Nếu cần kiểm tra `debounceTime`, `throttleTime`, `delay`, `retry` hoặc tổ hợp stream, dùng scheduler ảo giúp test nhanh và có tính quyết định. Sau khi nguồn đã tách qua DI, test có thể cung cấp một cold Observable bằng marble diagram.

Ví dụ kiểm tra thứ tự các lần đếm từ `TicketsFacade`:

```ts
import { TestBed } from '@angular/core/testing';
import { TestScheduler } from 'rxjs/testing';

it('biến đổi chính xác từng emission theo thời gian ảo', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const snapshots = {
      a: [] as readonly Ticket[],
      b: [{ id: 'T-1', status: 'open' }] as readonly Ticket[],
      c: [{ id: 'T-1', status: 'closed' }] as readonly Ticket[]
    };
    const source$ = cold<readonly Ticket[]>('a-b--c|', snapshots);

    TestBed.configureTestingModule({
      providers: [
        TicketsFacade,
        { provide: TICKETS_SOURCE, useValue: source$ }
      ]
    });

    const facade = TestBed.inject(TicketsFacade);
    expectObservable(facade.openCount$).toBe('a-b--c|', {
      a: 0,
      b: 1,
      c: 0
    });
  });
});
```

Trong marble `a-b--c|`, các ký tự `a`, `b`, `c` là emission; dấu `-` là khoảng thời gian ảo; `|` biểu thị complete. Test này kiểm tra mapper không bỏ sót hoặc đảo thứ tự các thay đổi. Với `debounceTime` hoặc `switchMap` có thời gian, cần định nghĩa chính xác cả lịch phát và thời điểm hủy subscription của từng cold stream. Dữ liệu và dự đoán trong `expectObservable` phải khớp từng frame ảo.

## 6. Khi cần kiểm thử cả adapter HTTP: dùng `HttpTestingController`

**Thay nguồn qua DI** phù hợp cho unit test xử lý RxJS. Nhưng vẫn cần một số bài kiểm thử riêng cho provider mặc định để xác nhận URL, params, headers, ánh xạ API và nhánh lỗi. Angular cung cấp backend HTTP test, cho phép chạy nguồn mặc định mà không thực hiện request mạng.

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

it('nguồn production gọi đúng endpoint khi được subscribe', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const source$ = TestBed.inject(TICKETS_SOURCE);
  const httpMock = TestBed.inject(HttpTestingController);
  const received: Ticket[][] = [];

  source$.subscribe(rows => received.push([...rows]));

  const request = httpMock.expectOne('/api/tickets');
  expect(request.request.method).toBe('GET');
  request.flush([{ id: 'T-9', status: 'open' }]);

  expect(received).toEqual([[{ id: 'T-9', status: 'open' }]]);
  httpMock.verify();
});
```

Thứ tự `provideHttpClient()` rồi `provideHttpClientTesting()` là quan trọng: provider sau cấu hình backend test thay vì gửi request thật. Ở test này **không override `TICKETS_SOURCE`**, vì mục tiêu là kiểm tra factory thật của token. Ngược lại, nếu đang kiểm tra quy tắc của `TicketsFacade`, override token và loại bỏ phụ thuộc HTTP khỏi test.

## 7. Phạm vi DI và thời điểm override

Angular có cây injector. Token ở `root` có thể bị che bởi provider ở component hoặc route. Test phải thay provider tại **đúng injector mà consumer thực sự dùng**.

| Tình huống | Cách cung cấp nguồn | Điều cần chú ý |
| --- | --- | --- |
| Token được cung cấp ở root | `TestBed.configureTestingModule({ providers: [...] })` | Override trước `TestBed.inject()` hoặc `createComponent()` |
| Đã cấu hình TestBed nhưng cần đổi provider | `TestBed.overrideProvider(TOKEN, { useValue: mock$ })` | Thực hiện trước khi TestBed khởi tạo injector/fixture |
| Component khai báo `providers: [...]` riêng | `TestBed.overrideComponent(Component, { set: { providers: [...] } })` | Provider ở component có thể che provider TestBed ở root |
| Source được đóng gói trong service class | `{ provide: RealSourceService, useClass: FakeSourceService }` hoặc `useValue` | Stub phải giữ đúng hợp đồng phương thức và kiểu trả về |
| Source phụ thuộc route hoặc một feature injector | Cấu hình provider cùng phạm vi mà instance được tạo | Không mặc định mọi instance đều lấy provider root |

Ví dụ component tự cấp token:

```ts
@Component({
  selector: 'app-feature',
  standalone: true,
  template: '...',
  providers: [
    {
      provide: TICKETS_SOURCE,
      useFactory: () => inject(HttpClient)
        .get<readonly Ticket[]>('/api/local-tickets')
    }
  ]
})
export class FeatureComponent {}
```

Nếu `FeatureComponent` inject token trực tiếp hoặc có service cũng được cung cấp trong injector component, provider tại component có thể được chọn. Khi cần thay nguồn **tại phạm vi component**:

```ts
TestBed.overrideComponent(FeatureComponent, {
  set: {
    providers: [
      { provide: TICKETS_SOURCE, useValue: fakeTickets$ }
    ]
  }
});
```

`set.providers` thay danh sách provider cục bộ được khai báo trên component; nếu component còn cần các provider cục bộ khác thì đưa chúng vào danh sách mới, hoặc dùng cách override phù hợp để giữ chúng. Với service singleton `providedIn: 'root'`, hãy xác định service đó được tạo ở injector nào trước khi kỳ vọng provider con tác động đến nó.

### Nguồn nên được cấp ở mức nào?

- **Một giá trị stream cố định:** `InjectionToken<Observable<T>>` thích hợp khi mọi consumer cùng phụ thuộc một nguồn theo hợp đồng rõ ràng.
- **Nguồn theo tham số:** `InjectionToken<(params) => Observable<T>>` hoặc service có method `load(params)` thích hợp khi consumer yêu cầu dữ liệu theo khóa; điều này giúp test hủy request qua `switchMap`.
- **Adapter phức tạp:** một `@Injectable()` có nhiều phương thức `connect()`, `refresh()`, `close()` diễn đạt vòng đời tốt hơn một token quá lớn. Trong test, override bằng stub chỉ mô phỏng hành vi cần thiết.
- **NgRx:** nếu đối tượng cần kiểm thử chủ yếu là selector/effect của Store, có thể dùng `provideMockStore()`/`MockStore` từ `@ngrx/store/testing`. Không nhất thiết bọc mọi selector trong token riêng; hãy chọn ranh giới phù hợp giữa test xử lý stream và test tích hợp Store.
- **Signals:** với tín hiệu trạng thái, token có thể cấp `Signal<T>` hoặc service expose readonly Signal. Khi giao thoa Signals/RxJS, dùng `toObservable`/`toSignal` ở tầng rõ vòng đời và test sự thay đổi bằng nguồn điều khiển được.

## 8. Những sai lầm thường gặp

**Tạo nguồn bên trong class cần kiểm thử.** Ví dụ `new WebSocket(...)`, `interval(...)` hoặc `window.addEventListener(...)` nằm trực tiếp trong facade khiến test khó thay thế và khó dọn tài nguyên. Đưa các nguồn có tác dụng phụ ra adapter injectable, rồi expose Observable/hàm tải. Nếu dùng `window` hay API trình duyệt, định nghĩa adapter phù hợp với môi trường SSR.

**Inject ở sai thời điểm.** `inject()` được phép trong constructor, field initializer, provider factory và các injection context hợp lệ. Một callback RxJS như `switchMap(() => inject(HttpClient))` thường chạy muộn và có thể gây `NG0203`. Capture dependency trước khi đăng ký operator, hoặc dùng `runInInjectionContext` chỉ khi thực sự cần và hiểu rõ phạm vi của nó.

**Override sau khi consumer đã được tạo.** Nếu `TestBed.inject(TicketsFacade)` hoặc `createComponent()` đã khởi tạo instance, thay token sau đó không đổi dependency mà instance cũ đã lấy. Configure và override **trước lần tạo đầu tiên**.

**Dùng chung Subject giữa các test.** Một subject module-level có thể giữ subscriber, emission và trạng thái complete qua nhiều test. Tạo nguồn mới trong mỗi `beforeEach` và dọn subscription/test fixture khi xong.

**Chỉ kiểm tra kết quả cuối.** Một `expect(lastValue).toBe(...)` có thể bỏ qua emission trung gian sai, kết quả từ request đã bị hủy hoặc nhiều HTTP call thừa. Hãy kiểm tra chuỗi emission, teardown và số lần gọi nguồn tùy mục tiêu.

**Nhầm DI với chia sẻ dữ liệu.** Cấp cùng một `Observable` qua token không nhất thiết khiến nó hot hoặc chỉ gửi một request. `shareReplay`, cache, `Subject` và vòng đời subscription cần được thiết kế độc lập với DI. Nếu dùng `shareReplay`, phải xem xét kích thước buffer, `refCount` và dữ liệu còn sống trong service.

**Mock quá xa ngữ nghĩa thật.** Một stream realtime không nhất thiết complete; `HttpClient` thường phát một response rồi complete; nguồn router có thể phát nhiều lần. Fake nên mô phỏng các đặc tính ảnh hưởng đến logic: tính cold/hot, emission ban đầu, lỗi, complete, teardown và thời điểm phát.

## 9. Bài thực hành tự kiểm tra

Một màn hình Angular nhận dữ liệu từ `loadItems(query): Observable<Item[]>`. Người dùng gõ `a`, rồi nhanh chóng đổi sang `ab`. Yêu cầu:

1. Dùng `InjectionToken` hoặc injectable adapter để tách việc tạo HTTP request khỏi class điều khiển tìm kiếm.
2. Dùng `switchMap` sao cho khi truy vấn đổi, subscription cho `a` bị hủy.
3. Trong unit test, thay hàm tải bằng mock trả về các `Subject` riêng theo từng query; kiểm tra teardown của `a` và bảo đảm response cũ không xuất hiện trên UI.
4. Trong integration test của adapter HTTP, dùng `HttpTestingController` để xác nhận query parameter của `ab` được gửi đúng; không dùng request mạng thật.
5. Khi component biến mất, kiểm tra subscription được dọn thông qua `AsyncPipe`, `toSignal` hay `takeUntilDestroyed()` phù hợp với cách triển khai.

**Gợi ý tự đối chiếu:** nếu luồng được khởi tạo từ `query$`, có thể đặt `distinctUntilChanged()` trước `switchMap(query => loadItems(query))`; với input người dùng, thêm `debounceTime` nếu nghiệp vụ cần tránh request quá dày. Mục tiêu test unit là phân biệt **request cũ đã hủy** và **response cũ có bị rò sang kết quả mới hay không**. Mục tiêu test HTTP là xác nhận adapter gửi đúng endpoint, method và params. Không gộp hai mục tiêu vào một test phụ thuộc thời gian thực.

## 10. Checklist thiết kế và kiểm thử

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Nguồn đã tách khỏi logic RxJS? | Consumer inject Observable hoặc hàm nguồn qua token/service rõ ràng |
| Nguồn production hoạt động? | Provider mặc định tạo đúng adapter, subscribe mới gây tác dụng phụ mong muốn |
| Nguồn test có điều khiển được? | Có thể phát trạng thái ban đầu, cập nhật, lỗi và complete khi cần |
| Test có độc lập? | Mỗi test cấu hình provider trước khởi tạo consumer và không chia sẻ state giả ngoài ý muốn |
| Hủy luồng cũ được chứng minh? | Teardown có thể quan sát; emission của luồng cũ không xuất hiện ở consumer |
| Thời gian có xác định? | Dùng `TestScheduler` hoặc fake time cho operator phụ thuộc thời gian |
| Vòng đời component hợp lý? | `AsyncPipe`, `toSignal`, `takeUntilDestroyed` và phạm vi service được kiểm soát |
| Có kiểm tra adapter thật riêng? | `HttpTestingController`/test adapter xác nhận giao thức và xử lý lỗi |

## Kết luận

Dependency injection biến nguồn RxJS thành một **hợp đồng có thể thay thế**. Với `InjectionToken<Observable<T>>`, test cung cấp `Subject`, `BehaviorSubject` hoặc marble Observable để kiểm tra các chuyển đổi trạng thái; với `InjectionToken<(args) => Observable<T>>`, test có thể đo cả việc hủy request cũ bằng `switchMap`. Angular `TestBed` kiểm soát provider và injector, còn `HttpTestingController` kiểm tra riêng adapter HTTP. Ranh giới rõ ràng giữa **nguồn**, **logic luồng** và **consumer dùng Signals/NgRx hoặc template** giúp bài kiểm thử nhanh, có tính quyết định và ít phụ thuộc vào hạ tầng bên ngoài.
