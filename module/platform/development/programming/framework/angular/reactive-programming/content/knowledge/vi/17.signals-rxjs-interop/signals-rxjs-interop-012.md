# Kiểm thử kết quả, thứ tự và teardown tại ranh giới chuyển đổi

Một trang tìm kiếm Angular dùng `signal()` để giữ từ khóa, `toObservable()` để đưa từ khóa vào pipeline RxJS, `switchMap()` để tải danh sách mới nhất, rồi `toSignal()` để đưa kết quả về template. Chỉ kiểm tra rằng màn hình cuối cùng hiển thị đúng danh sách là **chưa đủ**: request cũ có thể tiếp tục chạy, response tới muộn có thể ghi đè dữ liệu mới, hoặc component đã bị hủy nhưng subscription vẫn giữ WebSocket. Ngoài ra, ba lời gọi `signal.set()` liên tiếp **không bảo đảm tạo ba emission** từ `toObservable()`.

Bài thuộc chương **Signals và RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung vào tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Chủ đề của bài là **kiểm thử kết quả, thứ tự và teardown tại ranh giới chuyển đổi**: xác minh điều người dùng nhận được, thứ tự hoạt động bất đồng bộ và tài nguyên nào thực sự được giải phóng.

> **Giới hạn phiên bản:** ví dụ dùng `@angular/core/rxjs-interop`, `TestBed` và RxJS 7 theo API Angular hiện đại. `toSignal` và `toObservable` được đánh dấu stable từ Angular v20.0; dự án dùng bản cũ có thể có khác biệt ở API và lịch chạy test. Không có dữ liệu phiên bản Angular thực cài trong đề bài, vì vậy phải kiểm tra package và cấu hình ZoneJS/zoneless của dự án trước khi áp dụng nguyên xi.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Tách bốn hợp đồng **giá trị**, **thứ tự**, **subscription teardown** và **vòng đời owner**.
2. Giải thích đường đi `Signal → toObservable → RxJS → toSignal → computed/template`.
3. Kiểm thử sự **gộp cập nhật Signal** trước lúc `toObservable` phát; không dùng nguồn trạng thái làm event log.
4. Kiểm tra `toSignal` subscribe ngay, đọc giá trị cuối, `initialValue`, `requireSync`, `equal`, `error` và `complete`.
5. Dùng `TestScheduler` cho timing RxJS, `TestBed`/`fixture.whenStable()` cho scheduling Angular, và fake API cho race/hủy request.
6. Chứng minh `switchMap` unsubscribe request A khi B đến và response A muộn không vào state của B.
7. Chứng minh destroy component hủy subscription mà `toSignal` sở hữu, đồng thời biết khi nào producer chia sẻ **không** bị đóng.
8. Phân biệt việc source `complete`, `error`, bị `unsubscribe` hoặc chạy `finalize`; không suy ra server rollback từ việc client cancel.
9. Thiết kế bài test thực tế cho HTTP, Reactive Forms, NgRx, nhiều subscriber và thao tác ghi bắt buộc được xử lý.

## 2. Bốn hợp đồng phải kiểm thử riêng

| Hợp đồng | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Kết quả** | State `success([])` khác `loading` và `error` chưa? Query B có đúng dữ liệu B không? | Assert giá trị Signal, state union và DOM |
| **Thứ tự** | B đến khi A đang xử lý thì A có bị hủy? B trả trước A thì UI ra sao? | Marble, Subject điều khiển thủ công |
| **Teardown** | Khi B thay A hay component destroy, subscription nào được đóng? | Observable fake có teardown spy, `HttpTestingController` |
| **Owner/vòng đời** | Teardown thuộc component, embedded view, root service hay socket chia sẻ? | TestBed destroy và fake adapter theo scope |

Một test chỉ viết `expect(screen).toContain('B')` có thể qua dù request A vẫn hoạt động. Một test chỉ quan sát `finalize` có chạy cũng không đủ, vì callback ấy chạy khi source complete/error **và** khi bị unsubscribe. Những yêu cầu này cần **assertion khác nhau**.

### 2.1. Hai loại lịch thời gian

- **Lịch RxJS:** điều khiển khi Observable phát `next`, `error`, `complete` bằng `TestScheduler`, `timer`, `Subject` hoặc HTTP mock.
- **Lịch Angular:** effect của `toObservable`, sự ổn định của Signals, change detection và render theo scheduler Angular.

`TestScheduler.flush()` **không tự chạy Angular effect** của `toObservable`. `fixture.whenStable()` **không tự phát một HTTP response** mà fake API chưa gửi. Kết hợp đúng hai mức test thay vì dùng một bộ đếm thời gian giả cho cả hai.

## 3. Bản đồ quyền sở hữu của hai adapter

```mermaid
flowchart LR
  EVT["Event người dùng"] --> S["query: Signal"]
  S --> T0["toObservable: Angular effect"]
  T0 --> RX["RxJS switchMap/catchError"]
  RX --> H["HTTP inner Observable"]
  RX --> T1["toSignal: subscribe"]
  T1 --> C["computed/template"]
  D["Destroy component"] -.-> T0
  D -.-> T1
  T1 -.->|"Unsubscribe"| RX
  RX -.->|"Teardown inner"| H
```

`toObservable` theo dõi Signal bằng một Angular effect và phát giá trị tới Observable; `toSignal` subscribe vào Observable để cung cấp một Signal đọc đồng bộ. Chúng có **quyền sở hữu khác nhau** dù thường được viết trong cùng một component.

```ts
import { Component, computed, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-bridge-demo',
  standalone: true,
  template: '<p>{{ doubled() }}</p>'
})
export class BridgeDemoComponent {
  readonly source = signal(2);
  private readonly source$ = toObservable(this.source);
  readonly copied = toSignal(this.source$, { initialValue: 2 });
  readonly doubled = computed(() => this.copied() * 2);
}
```

Đây là ví dụ minh họa **ranh giới**, không phải cách tối ưu để nhân đôi số đồng bộ. Nếu không cần operator RxJS, `computed(() => this.source() * 2)` đơn giản và tránh hai adapter thừa.

### 3.1. Cleanup của một bridge không tự dọn mọi resource

`toSignal` tự unsubscribe theo injection context tạo nó **theo mặc định**. Nhưng điều đó **không tự hủy** một `subscribe()` khác được gọi bên trong `tap`, Promise/fetch không dùng `AbortSignal`, hoặc upstream `shareReplay` cấu hình giữ producer sau khi không còn subscriber. Nó cũng không chứng minh request ghi đã được server rollback. Trong mọi test teardown phải chỉ rõ resource nào đang được đo.

## 4. `toObservable`: thời gian sau khi Signal ổn định

`toObservable(signal)` dùng Angular effect để quan sát giá trị Signal. Theo tài liệu Angular, giá trị ban đầu **nếu đã có trong bộ đệm** có thể được replay đồng bộ khi subscribe; những cập nhật tiếp theo đi qua scheduler effect. Nếu Signal đổi nhiều lần trước khi effect chạy, Observable có thể **chỉ emit giá trị cuối cùng**.

```text
T0:  query = "A"                 query$ đã phát A
T1:  query.set("B")
     query.set("C")
     query.set("D")              trong một lượt ổn định
T2:  Angular effect chạy
     query$ phát "D"

Không có hợp đồng bắt buộc: A → B → C → D.
Hợp đồng phù hợp: A → D nếu ba lần set được gộp.
```

### 4.1. TestBed xác nhận coalescing

```ts
import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { toObservable } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  template: '<p>{{ query() }}</p>'
})
class CoalescingHost {
  readonly query = signal('A');
  readonly query$ = toObservable(this.query);
}

it('toObservable chỉ phát trạng thái cuối trong một lượt', async () => {
  const fixture = TestBed.createComponent(CoalescingHost);
  await fixture.whenStable(); // Bridge đã có snapshot A.

  const seen: string[] = [];
  const sub = fixture.componentInstance.query$
    .subscribe(value => seen.push(value));

  expect(seen).toEqual(['A']);

  fixture.componentInstance.query.set('B');
  fixture.componentInstance.query.set('C');
  fixture.componentInstance.query.set('D');

  await fixture.whenStable();

  expect(seen).toEqual(['A', 'D']);
  expect(fixture.nativeElement.textContent.trim()).toBe('D');

  sub.unsubscribe();
  fixture.destroy();
});
```

Ở đây `fixture.whenStable()` chờ Angular effect và render. Nếu dùng chỉ `TestScheduler.flush()`, ta không có bằng chứng effect Angular được chạy. Nếu tạo `toObservable` ngoài injection context, cần truyền `Injector` theo API, hoặc tạo nó trong component/service như trên.

### 4.2. State khác với event

Một Signal biểu diễn **từ khóa hiện hành** rất phù hợp cho `toObservable`: chỉ truy vấn mới nhất có ý nghĩa. Trái lại, nếu người dùng nhấn **ba lần ghi đơn hàng** A/B/C, không được dùng `signal(lastCommand)` rồi mong `toObservable` xử lý cả ba. Hãy biểu diễn hành động bằng `Subject`/NgRx Actions hoặc một queue có request ID.

```ts
import { Subject, concatMap, map } from 'rxjs';

interface SaveCommand {
  requestId: string;
  draft: string;
}

// Trong service có api và consumer sở hữu subscription:
readonly saveCommands$ = new Subject<SaveCommand>();

readonly saveResults$ = this.saveCommands$.pipe(
  concatMap(command =>
    this.api.save(command).pipe(
      map(result => ({ requestId: command.requestId, result }))
    )
  )
);

// Hai event độc lập, không bị gộp vì cùng trạng thái cuối.
this.saveCommands$.next({ requestId: 'A', draft: 'v1' });
this.saveCommands$.next({ requestId: 'B', draft: 'v2' });
```

`concatMap` xếp hàng các inner theo thứ tự, nhưng Observable cần **subscriber** để chạy. Nếu giao dịch đòi hỏi giao hàng đảm bảo, browser stream một mình không đủ: cần idempotency và xác nhận từ server.

## 5. `toSignal`: giá trị mới nhất, không phải lịch sử emission

`toSignal` subscribe vào Observable **ngay khi được gọi**. Nó giữ giá trị `next` mới nhất trong một Signal; nó không biến mọi emission thành một lần render bắt buộc.

```ts
import { toSignal } from '@angular/core/rxjs-interop';
import { of } from 'rxjs';

// Trong injection context:
readonly latest = toSignal(of(1, 2, 3), { requireSync: true });
// Đọc latest() sau khi tạo trả 3.
```

Nếu muốn biết source có thực sự emit 1, 2, 3 theo thứ tự, subscribe vào **Observable** ở unit test RxJS và thu thập emission. Kiểm tra Signal cuối trả 3 **không chứng minh** từng giá trị trung gian đã tới DOM.

### 5.1. `initialValue`, `undefined` và `requireSync`

```ts
import { BehaviorSubject, Subject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

// Trong injection context:
const delayed$ = new Subject<number>();
const initial = toSignal(delayed$, { initialValue: -1 });
// initial() === -1 cho tới khi source.next(...).

const live$ = new BehaviorSubject(5);
const current = toSignal(live$, { requireSync: true });
// current(): number ngay lập tức, không cần undefined.
```

Nếu không có `initialValue` và nguồn chưa phát, Signal có thể trả `undefined`. `requireSync:true` **khẳng định source phải emit đồng bộ ngay khi subscribe**; không làm `Subject` hoặc HTTP chạy nhanh hơn. Dùng với một source chưa phát đồng bộ sẽ gây lỗi runtime.

Trong ứng dụng thực, `{kind:'loading'}` thường rõ nghĩa hơn giá trị giả `-1` vì tránh nhầm “chưa có dữ liệu” với dữ liệu số hợp lệ.

### 5.2. Error, complete và unsubscribe

| Thông báo của source | Hành vi quan sát qua `toSignal` |
| --- | --- |
| `next(value)` | Signal có giá trị mới nhất |
| `complete` sau `next` | Signal tiếp tục trả giá trị cuối |
| Terminal `error` chưa được xử lý | Lần đọc Signal có thể ném lỗi |
| Context destroy | Subscription do `toSignal` sở hữu được unsubscribe theo mặc định |
| Source chưa phát, không initial | Signal trả `undefined` |
| Source emit A,B,C đồng bộ | Đọc Signal sau đó trả C, không phải danh sách [A,B,C] |

Không bắt mọi lỗi HTTP thành `of([])` trước bridge nếu `[]` đồng nghĩa thành công không có kết quả. Nên chuyển thành union `loading/success/error` với `catchError` ở **inner** nếu muốn outer input tiếp tục hoạt động.

### 5.3. Equality không lọc emission upstream

```ts
import { toSignal } from '@angular/core/rxjs-interop';

interface Meter { value: number; }

readonly meter = toSignal(this.meterEvents$, {
  initialValue: { value: 0 },
  equal: (a: Meter, b: Meter) => a.value === b.value
});
```

Hai object mới cùng `value` có thể được xem là **cùng state** và không làm computed/template tính lại. Nhưng upstream Observable vẫn có thể đã emit cả hai. Nếu còn `timestamp`/`status` quan trọng với UI, comparator chỉ nhìn `value` là sai. Test equality phải xác nhận **mọi trường consumer cần quan sát**.

## 6. Angular hoàn chỉnh: tìm kiếm chỉ nhận query mới nhất

Ví dụ trang tìm khóa học: query là Signal; khi query thay đổi và bridge phát giá trị mới, `switchMap` hủy HTTP cũ. Kết quả và lỗi được đóng gói thành state union, rồi `toSignal` cung cấp cho template.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  Injectable,
  signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  Observable,
  of,
  startWith,
  switchMap
} from 'rxjs';

export interface Course {
  id: string;
  title: string;
}

export type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Course[] }
  | { kind: 'error'; query: string; message: string };

@Injectable({ providedIn: 'root' })
export class CourseSearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Course[]> {
    return this.http.get<Course[]>('/api/courses', {
      params: { q: query }
    });
  }
}

@Component({
  selector: 'app-course-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button (click)="setQuery('angular')">Angular</button>
    <button (click)="setQuery('rxjs')">RxJS</button>
    <button (click)="setQuery('')">Xóa bộ lọc</button>

    @if (state(); as vm) {
      @if (vm.kind === 'idle') {
        <p>Nhập từ khóa.</p>
      } @else if (vm.kind === 'loading') {
        <p>Đang tìm: {{ vm.query }}</p>
      } @else if (vm.kind === 'error') {
        <p role="alert">Không thể tìm kiếm.</p>
      } @else if (vm.kind === 'success') {
        <p>Có {{ resultCount() }} kết quả.</p>
        <ul>
          @for (course of visibleCourses(); track course.id) {
            <li>{{ course.title }}</li>
          }
        </ul>
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly api = inject(CourseSearchApi);

  readonly query = signal('angular');
  private readonly query$ = toObservable(this.query);

  readonly state = toSignal(
    this.query$.pipe(
      map(query => query.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<SearchState>({ kind: 'idle' });
        }

        return this.api.search(query).pipe(
          map(items => ({
            kind: 'success' as const,
            query,
            items
          })),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              query,
              message: 'Không thể tải khóa học'
            })
          ),
          startWith({ kind: 'loading', query } as const)
        );
      })
    ),
    { initialValue: { kind: 'idle' } as SearchState }
  );

  readonly visibleCourses = computed(() => {
    const value = this.state();
    return value.kind === 'success' ? value.items : [];
  });

  readonly resultCount = computed(() => this.visibleCourses().length);

  setQuery(next: string): void {
    this.query.set(next);
  }
}
```

Ví dụ giả định bootstrap đã có `provideHttpClient()`. Những ranh giới đáng test:

1. `query` là source state duy nhất của từ khóa.
2. `toObservable` tạo emission từ state sau khi Angular effect chạy.
3. `switchMap` hủy subscription request cũ khi query mới được emit.
4. `catchError` nằm **trong inner**, để lỗi HTTP A không làm outer query stream chết.
5. `startWith` cho `loading(query)`, `success([])` vẫn là thành công với danh sách rỗng.
6. `toSignal` tạo một subscription theo vòng đời component; `visibleCourses` và `resultCount` chỉ dẫn xuất thuần.
7. Template đọc Signals nên nhận notification Angular phù hợp trong cấu hình OnPush/zoneless.

Với ba lần `setQuery` liên tiếp trước khi Angular effect ổn định, chỉ query cuối **có thể được gọi API**. Với thao tác tìm kiếm state hiện hành, đây thường là hành vi đúng.

## 7. Fake API đo được subscription và teardown

Một `Subject` đơn lẻ giúp điều khiển response, nhưng muốn phân biệt “source complete” với “consumer unsubscribe”, cần bọc nó trong `Observable` có callback teardown và ghi nhận nguyên nhân kết thúc.

```ts
import { Observable, Subject } from 'rxjs';
import { Course } from './course-search.component';

class FakeCourseSearchApi {
  readonly started: string[] = [];
  readonly teardowns: Array<{
    query: string;
    reason: 'terminated' | 'unsubscribed';
  }> = [];

  private readonly pending =
    new Map<string, Subject<readonly Course[]>>();

  search(query: string): Observable<readonly Course[]> {
    return new Observable<readonly Course[]>(subscriber => {
      this.started.push(query);
      let terminated = false;

      const inner = this.getSubject(query).subscribe({
        next: items => subscriber.next(items),
        error: error => {
          terminated = true;
          subscriber.error(error);
        },
        complete: () => {
          terminated = true;
          subscriber.complete();
        }
      });

      return () => {
        this.teardowns.push({
          query,
          reason: terminated ? 'terminated' : 'unsubscribed'
        });
        inner.unsubscribe();
      };
    });
  }

  emit(query: string, items: readonly Course[]): void {
    this.getSubject(query).next(items);
  }

  fail(query: string): void {
    this.getSubject(query).error(new Error('mock-http-error'));
  }

  complete(query: string): void {
    this.getSubject(query).complete();
  }

  private getSubject(query: string): Subject<readonly Course[]> {
    let source = this.pending.get(query);
    if (!source) {
      source = new Subject<readonly Course[]>();
      this.pending.set(query, source);
    }
    return source;
  }
}
```

Fake này ghi `started` tại **thời điểm subscribe**, không phải lúc gọi `search(query)`. Teardown `terminated` có nghĩa inner đã complete/error; `unsubscribed` có nghĩa consumer dừng theo dõi trước terminal event. `finalize` đơn thuần không phân biệt được hai nguyên nhân.

Nếu một Subject đã error/complete, nó không thể phát thêm ở lượt retry cùng key. Test retry thực tế nên tạo Subject mới cho mỗi attempt; các test dưới đây dùng một attempt cho mỗi query.

## 8. TestBed: latest-only, response đến muộn và destroy

Kiểm thử với fake ở mục 7 cho phép chúng ta phát A/B vào đúng thời điểm và chờ `whenStable()` **chỉ sau những sự kiện mà Angular cần xử lý**, không đợi HTTP network thật.

### 8.1. Test B thắng A, đồng thời A bị hủy

```ts
import { TestBed } from '@angular/core/testing';
import {
  CourseSearchApi,
  CourseSearchComponent
} from './course-search.component';

it('query B hủy A và DOM chỉ hiển thị dữ liệu B', async () => {
  const api = new FakeCourseSearchApi();

  TestBed.configureTestingModule({
    providers: [{ provide: CourseSearchApi, useValue: api }]
  });

  const fixture = TestBed.createComponent(CourseSearchComponent);
  await fixture.whenStable();

  const component = fixture.componentInstance;
  expect(api.started).toEqual(['angular']);
  expect(component.state().kind).toBe('loading');

  component.setQuery('rxjs');
  await fixture.whenStable();

  expect(api.started).toEqual(['angular', 'rxjs']);
  expect(api.teardowns).toContain({
    query: 'angular',
    reason: 'unsubscribed'
  });

  api.emit('angular', [{ id: 'old', title: 'Dữ liệu cũ' }]);
  api.emit('rxjs', [{ id: 'new', title: 'Dữ liệu RxJS' }]);
  await fixture.whenStable();

  expect(component.state()).toEqual({
    kind: 'success',
    query: 'rxjs',
    items: [{ id: 'new', title: 'Dữ liệu RxJS' }]
  });

  expect(fixture.nativeElement.textContent)
    .toContain('Dữ liệu RxJS');
  expect(fixture.nativeElement.textContent)
    .not.toContain('Dữ liệu cũ');

  fixture.destroy();
  expect(api.teardowns).toContain({
    query: 'rxjs',
    reason: 'unsubscribed'
  });
});
```

Test này có **ba bằng chứng tách biệt**: request nào được subscribe, A đã bị unsubscribe khi B tới, và kết quả/DOM thuộc B. Một test chỉ assert kết quả B có thể qua ngẫu nhiên nếu dùng `mergeMap` mà B vô tình là response cuối.

### 8.2. Test lỗi inner không làm ngừng nhận query

```ts
it('lỗi request A thành state error, query B vẫn hoạt động', async () => {
  const api = new FakeCourseSearchApi();

  TestBed.configureTestingModule({
    providers: [{ provide: CourseSearchApi, useValue: api }]
  });

  const fixture = TestBed.createComponent(CourseSearchComponent);
  await fixture.whenStable();

  const component = fixture.componentInstance;
  api.fail('angular');
  await fixture.whenStable();

  expect(component.state()).toEqual({
    kind: 'error',
    query: 'angular',
    message: 'Không thể tải khóa học'
  });

  component.setQuery('rxjs');
  await fixture.whenStable();

  api.emit('rxjs', [{ id: 'r1', title: 'RxJS' }]);
  await fixture.whenStable();

  expect(component.state()).toEqual({
    kind: 'success',
    query: 'rxjs',
    items: [{ id: 'r1', title: 'RxJS' }]
  });

  expect(api.teardowns).toContain({
    query: 'angular',
    reason: 'terminated'
  });

  fixture.destroy();
});
```

Ở đây request A **error và complete pipeline xử lý inner**, không phải bị hủy do B đến. `catchError` đặt bên trong `switchMap` nên outer query stream tiếp tục nhận B.

### 8.3. Test destroy khi request đang hoạt động

```ts
it('destroy component unsubscribe inner chưa complete', async () => {
  const api = new FakeCourseSearchApi();

  TestBed.configureTestingModule({
    providers: [{ provide: CourseSearchApi, useValue: api }]
  });

  const fixture = TestBed.createComponent(CourseSearchComponent);
  await fixture.whenStable();

  expect(api.started).toEqual(['angular']);
  fixture.destroy();

  expect(api.teardowns).toEqual([
    { query: 'angular', reason: 'unsubscribed' }
  ]);

  api.emit('angular', [{ id: 'late', title: 'Quá muộn' }]);
  // Không gọi detectChanges() trên fixture đã destroy.
});
```

Để kiểm tra cleanup, dùng teardown spy hoặc mock HTTP `req.cancelled`; **không gọi `fixture.detectChanges()` sau destroy**. Nếu source HTTP đã complete từ trước, teardown có thể xảy ra ngay tại completion. Muốn chứng minh destroy chính là nguyên nhân, chọn một inner dài hạn **chưa complete**.

## 9. Test độc lập: `toSignal` subscribe ngay và tự dọn theo scope

`toSignal` thường không đợi template có binding mới subscribe. Một nguồn dài hạn giúp test điều này rõ hơn HTTP hữu hạn.

```ts
import { Component, Injectable, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable, Subject } from 'rxjs';

@Injectable()
class FeedProbe {
  readonly source = new Subject<number>();
  subscriptions = 0;
  teardowns = 0;

  readonly feed$ = new Observable<number>(subscriber => {
    this.subscriptions++;
    const inner = this.source.subscribe(subscriber);
    return () => {
      this.teardowns++;
      inner.unsubscribe();
    };
  });
}

@Component({
  standalone: true,
  template: '<p>{{ count() }}</p>'
})
class FeedHost {
  readonly count = toSignal(inject(FeedProbe).feed$, {
    initialValue: -1
  });
}

it('toSignal subscribe ngay, destroy thì teardown', async () => {
  TestBed.configureTestingModule({ providers: [FeedProbe] });

  const feed = TestBed.inject(FeedProbe);
  const fixture = TestBed.createComponent(FeedHost);

  expect(feed.subscriptions).toBe(1);
  expect(fixture.componentInstance.count()).toBe(-1);

  feed.source.next(7);
  expect(fixture.componentInstance.count()).toBe(7);

  await fixture.whenStable();
  expect(fixture.nativeElement.textContent.trim()).toBe('7');

  fixture.destroy();
  expect(feed.teardowns).toBe(1);

  feed.source.next(8);
  expect(fixture.componentInstance.count()).toBe(7);
});
```

Đọc instance component sau destroy ở cuối test chỉ để minh họa snapshot không còn cập nhật; trong ứng dụng thật không sử dụng một component đã destroy. Với service `providedIn:'root'`, `toSignal` được tạo **trong root service** sẽ có vòng đời khác với component; phải kiểm tra đúng nơi tạo bridge.

## 10. Test `requireSync`, giá trị cuối, error, complete và equal

`TestBed.runInInjectionContext` cung cấp ngữ cảnh cho `toSignal` khi không muốn tạo component.

### 10.1. `requireSync` đúng và sai

```ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { BehaviorSubject, Subject } from 'rxjs';

it('BehaviorSubject đáp ứng requireSync', () => {
  const source = new BehaviorSubject(10);

  const value = TestBed.runInInjectionContext(() =>
    toSignal(source, { requireSync: true })
  );

  expect(value()).toBe(10);
  source.next(12);
  expect(value()).toBe(12);
});

it('Subject chưa phát vi phạm requireSync', () => {
  const source = new Subject<number>();

  expect(() =>
    TestBed.runInInjectionContext(() =>
      toSignal(source, { requireSync: true })
    )
  ).toThrow();
});
```

`requireSync` là **assertion runtime** về nguồn, không phải scheduler hay timeout. Không dùng nó cho HTTP lạnh không phát ngay.

### 10.2. Chỉ còn giá trị cuối khi source emit đồng bộ

```ts
import { of } from 'rxjs';

it('toSignal giữ giá trị cuối từ emission đồng bộ', () => {
  const latest = TestBed.runInInjectionContext(() =>
    toSignal(of(1, 2, 3), { requireSync: true })
  );

  expect(latest()).toBe(3);
});
```

`of(1,2,3)` đã phát cả ba giá trị nhưng Signal đọc sau subscription chỉ là **3**. Test này không thể thay test ghi nhận từng emission ở RxJS.

### 10.3. Error và completion

```ts
it('error chưa xử lý được throw khi đọc Signal', () => {
  const source = new Subject<number>();
  const value = TestBed.runInInjectionContext(() =>
    toSignal(source, { initialValue: 0 })
  );

  source.next(9);
  expect(value()).toBe(9);

  source.error(new Error('boom'));
  expect(() => value()).toThrowError('boom');
});

it('complete giữ giá trị cuối', () => {
  const source = new Subject<string>();
  const value = TestBed.runInInjectionContext(() =>
    toSignal(source, { initialValue: 'loading' })
  );

  source.next('done');
  source.complete();

  expect(value()).toBe('done');
});
```

Khi cần UI state `completed`, phải phát **trạng thái nghiệp vụ** thích hợp. `complete` của Observable không tự phát một giá trị `{kind:'completed'}` qua `toSignal`.

### 10.4. `equal` ngăn recomputation nhưng không xóa emission RxJS

```ts
import { computed } from '@angular/core';

it('equal chặn derived computation cho giá trị tương đương', () => {
  const source = new Subject<{ value: number }>();

  const state = TestBed.runInInjectionContext(() =>
    toSignal(source, {
      initialValue: { value: 0 },
      equal: (a, b) => a.value === b.value
    })
  );

  let runs = 0;
  const doubled = computed(() => {
    runs++;
    return state().value * 2;
  });

  expect(doubled()).toBe(0);
  expect(runs).toBe(1);

  source.next({ value: 5 });
  expect(doubled()).toBe(10);
  expect(runs).toBe(2);

  source.next({ value: 5 }); // Object mới nhưng equal=true.
  expect(doubled()).toBe(10);
  expect(runs).toBe(2);

  source.next({ value: 6 });
  expect(doubled()).toBe(12);
  expect(runs).toBe(3);
});
```

Comparator `equal` chỉ điều khiển việc Signal **có được xem là thay đổi hay không**; upstream vẫn có thể phát cả ba object. Nếu phải lọc emission trước một HTTP request, hãy dùng operator ở đúng upstream như `distinctUntilChanged`.

## 11. `TestScheduler`: thứ tự flattening thuần RxJS

Marble test giúp chứng minh một pipeline RxJS xử lý event đúng theo **thời gian ảo**, độc lập với Angular scheduling.

Quy ước: `-` là một frame, `a/b/c` là outer event, `x/y/z` là inner result, `|` là complete và `#` là error. Với subscription marble, `^` đánh dấu subscribe và `!` đánh dấu unsubscribe.

Giả định outer phát `a` tại frame 0, `b` tại frame 2, `c` tại frame 6 rồi complete frame 7. Mỗi inner emit sau ba frame và complete sau bốn frame kể từ lúc subscribe.

```text
outer:   a-b---c|
inner:   ---x|

A nếu bắt đầu 0: result@3, complete@4
B nếu bắt đầu 2: result@5, complete@6
C nếu bắt đầu 6: result@9, complete@10
```

### 11.1. Marble cho cả bốn chính sách

```ts
import { TestScheduler } from 'rxjs/testing';
import {
  concatMap,
  exhaustMap,
  mergeMap,
  switchMap
} from 'rxjs';

it('so sánh giá trị và thứ tự flattening', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const outer$ = hot('a-b---c|');

    const inner = (key: string) =>
      cold('---x|', { x: key.toUpperCase() });

    expectObservable(
      outer$.pipe(switchMap(inner))
    ).toBe('-----y---z|', { y: 'B', z: 'C' });

    expectObservable(
      outer$.pipe(mergeMap(inner))
    ).toBe('---x-y---z|', { x: 'A', y: 'B', z: 'C' });

    expectObservable(
      outer$.pipe(concatMap(inner))
    ).toBe('---x---y---z|', { x: 'A', y: 'B', z: 'C' });

    expectObservable(
      outer$.pipe(exhaustMap(inner))
    ).toBe('---x-----z|', { x: 'A', z: 'C' });
  });
});
```

| Toán tử | Inner A | B | C | Đầu ra |
| --- | --- | --- | --- | --- |
| `switchMap` | Hủy A khi B tới frame 2 | B@5 | C@9 | B@5, C@9, complete@10 |
| `mergeMap` | A@3 | B@5 | C@9 | A@3, B@5, C@9, complete@10 |
| `concatMap` | A@3, complete@4 | B chỉ bắt đầu@4, emit@7 | C chỉ bắt đầu@8, emit@11 | A@3, B@7, C@11, complete@12 |
| `exhaustMap` | A chạy 0→4 | B bị bỏ khi A đang bận | C đến frame 6 khi rảnh, emit@9 | A@3, C@9, complete@10 |

**Giới hạn quan trọng:** outer marble phát ba event **tường minh**. Test này **không** chứng minh ba lần `Signal.set` liên tiếp sẽ phát đủ ba event qua `toObservable`. Phần đó được xác minh bằng TestBed tại mục 4.

### 11.2. Test teardown phải có spy riêng

Marble đầu ra đúng **không phải bằng chứng đầy đủ** rằng tất cả resource ngoài RxJS đã được đóng. Với HTTP, dùng `HttpTestingController`; với WebSocket và SDK, fake adapter cần theo dõi `unsubscribe/destroy`. Với `switchMap`, có thể dùng `expectSubscriptions` trong `TestScheduler` nếu cần khẳng định thời điểm subscribe/unsubscribe chính xác của từng cold inner.

## 12. Hủy inner và hủy owner khác nhau

Khi query A → B, `switchMap` hủy inner A. Khi component destroy, `toSignal` unsubscribe **toàn bộ pipeline**, làm inner B hiện hành bị teardown. Đây là hai đường hủy khác nhau.

```text
Component còn sống:  A ─────────X
                           B ────────────>
                            switchMap hủy A

Component destroy:             toSignal unsubscribe
                                      |
                                      +── outer unsubscribed
                                      +── B inner teardown
```

### 12.1. Nếu subscribe thủ công, đặt `takeUntilDestroyed` sau flattening

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { switchMap } from 'rxjs';

// Trong class component có query$, api, handle:
private readonly destroyRef = inject(DestroyRef);

constructor() {
  this.query$.pipe(
    switchMap(query => this.api.search(query)),
    takeUntilDestroyed(this.destroyRef)
  ).subscribe(result => this.handle(result));
}
```

Nếu đặt `takeUntilDestroyed` **trước** `switchMap`, khi destroy nó có thể chỉ làm outer complete; `switchMap` vẫn chờ inner hiện hành. Nếu dùng `toSignal` đúng injection context chỉ để hiển thị, không cần tạo subscription thủ công hoặc thêm cleanup trùng mục đích.

### 12.2. Test thuần RxJS chứng minh vị trí teardown

```ts
import { Subject, switchMap, takeUntil } from 'rxjs';

it('takeUntil trước switchMap có thể để inner còn chạy', () => {
  const trigger$ = new Subject<string>();
  const inner$ = new Subject<number>();
  const stop$ = new Subject<void>();
  const seen: number[] = [];

  const sub = trigger$.pipe(
    takeUntil(stop$),      // Mô phỏng vị trí sai cho destroy.
    switchMap(() => inner$)
  ).subscribe(value => seen.push(value));

  trigger$.next('A');
  stop$.next();
  inner$.next(1);

  expect(seen).toEqual([1]);
  sub.unsubscribe();
});

it('takeUntil cuối pipeline hủy luôn inner', () => {
  const trigger$ = new Subject<string>();
  const inner$ = new Subject<number>();
  const stop$ = new Subject<void>();
  const seen: number[] = [];

  trigger$.pipe(
    switchMap(() => inner$),
    takeUntil(stop$)
  ).subscribe(value => seen.push(value));

  trigger$.next('A');
  stop$.next();
  inner$.next(1);

  expect(seen).toEqual([]);
});
```

`takeUntil` là tín hiệu test thuần RxJS; `takeUntilDestroyed` dùng `DestroyRef` của Angular nhưng cùng bài toán thứ tự operator.

### 12.3. `shareReplay` có thể giữ upstream sau teardown consumer

```ts
import { shareReplay } from 'rxjs';

const sharedSocket$ = socketMessages$.pipe(
  shareReplay({ bufferSize: 1, refCount: false })
);
```

`toSignal(sharedSocket$)` vẫn unsubscribe khi owner destroy, nhưng với `refCount:false`, một upstream dài hạn đã được subscribe có thể tiếp tục hoạt động. Hãy phân biệt **subscription component đã đóng** với **producer root thực sự dừng**. `refCount:true` và teardown adapter phù hợp khi muốn kết nối chỉ sống khi còn người nghe; đó là quyết định kiến trúc, không phải lựa chọn tự động của `toSignal`.

## 13. HTTP testing: kiểm tra request hủy thật tại client

`HttpClient` tạo Observable lạnh; subscribe mới thường gửi request mới, còn unsubscribe có thể hủy request phía client. `HttpTestingController` kiểm tra được điều đó mà không cần mạng thực.

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

let httpMock: HttpTestingController;

beforeEach(() => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });
  httpMock = TestBed.inject(HttpTestingController);
});

afterEach(() => {
  httpMock.verify({ ignoreCancelled: true });
});
```

Trong một suite thường không dự đoán cancellation, dùng `verify()` mặc định. `ignoreCancelled: true` ở đây **không** thay cho assertion bắt buộc `reqA.cancelled === true` khi test chức năng hủy.

### 13.1. HTTP A bị cancel khi outer phát B

```ts
import { Subject, switchMap } from 'rxjs';

it('switchMap hủy HTTP A khi B đến', () => {
  const http = TestBed.inject(HttpClient);
  const query$ = new Subject<string>();
  const received: unknown[] = [];

  const sub = query$.pipe(
    switchMap(q =>
      http.get('/api/courses', { params: { q } })
    )
  ).subscribe(value => received.push(value));

  query$.next('A');
  const reqA = httpMock.expectOne(r =>
    r.url === '/api/courses' && r.params.get('q') === 'A'
  );

  query$.next('B');
  expect(reqA.cancelled).toBe(true);

  const reqB = httpMock.expectOne(r =>
    r.url === '/api/courses' && r.params.get('q') === 'B'
  );
  reqB.flush([{ id: 'B', title: 'Khóa B' }]);

  expect(received).toEqual([[{ id: 'B', title: 'Khóa B' }]]);
  sub.unsubscribe();
});
```

Test này xác nhận **cancellation và kết quả ở tầng RxJS/HttpClient**. Test đầy đủ với `toObservable`/`toSignal` và DOM thuộc mục 8; đừng nhét cả lịch Angular và lịch mạng vào một test dài với `setTimeout` tùy ý.

**Không suy ra server rollback từ `reqA.cancelled === true`.** Với POST/giao dịch ghi, server có thể đã xử lý. Cần idempotency key, đối soát và policy nghiệp vụ, không chỉ một test client.

## 14. Các bẫy kiểm thử làm code qua giả

### 14.1. Chỉ test kết quả cuối trong thứ tự thuận lợi

Nếu A trả trước B, cả `mergeMap` và `switchMap` có thể khiến UI cuối cùng là B. Khi B trả trước A, `mergeMap` có thể cho A đến muộn và ghi đè. Luôn thử **response đảo thứ tự** và xác minh teardown của request cũ.

### 14.2. Dùng `fixture.detectChanges()` để che thiếu notification

```ts
component.plainField = 'Đã nhận';
fixture.detectChanges();
expect(dom.textContent).toContain('Đã nhận');
```

Test này chỉ chứng minh DOM có thể đọc field **khi bị ép render**, không chứng minh một emission Signal/RxJS đã được Angular lên lịch cập nhật. Test scheduling nên thay đổi nguồn thực và dùng `await fixture.whenStable()` theo phiên bản Angular, không ép render trước assertion quan trọng.

### 14.3. Dùng `TestScheduler` để flush Angular effects

`TestScheduler` điều khiển **scheduler Observable được tạo trong phạm vi nó**, không mặc định quản lý effect của `toObservable`. Test timing thuần RxJS bằng marble, kiểm thử Signal bridge bằng TestBed.

### 14.4. Gọi `toSignal` nhiều lần trong getter hoặc `computed`

```ts
// PHẢN VÍ DỤ: mỗi lần đọc getter có thể mở thêm subscription,
// và có thể ném lỗi khi không có injection context.
get current() {
  return toSignal(this.api.load(), { initialValue: null });
}
```

Tạo `toSignal` một lần ở field/constructor rồi reuse. Với HTTP lạnh, hai `toSignal` trên cùng nguồn chưa chia sẻ có thể gửi hai request.

### 14.5. Nhầm `finalize` thành “canceled”

`finalize` chạy khi `complete`, `error` **hoặc unsubscribe**. Nếu test chỉ đếm finalize, không biết nguyên nhân. Fake có marker terminal hoặc `HttpTestingController.req.cancelled` cung cấp bằng chứng cụ thể hơn.

### 14.6. Nhầm root service với component lifecycle

`toSignal` tạo ở service root sống theo **root injector**, không tự hủy khi một component consumer biến mất. `toObservable` cũng có effect theo injector tạo nó. Cần kiểm thử ranh giới đúng: component, embedded view, route reuse, service và producer chia sẻ.

### 14.7. Biến chuỗi sự kiện thành state cuối

`toObservable(signal(lastAction))` có thể gộp nhiều lần cập nhật và bỏ những action trung gian trước stabilization. Nếu nghiệp vụ bắt buộc xử lý mọi lệnh, đây là lỗi kiến trúc dù UI cuối cùng có vẻ đúng. Dùng event stream/action queue và test số lượng đã nhận.

## 15. NgRx, Forms và nhiều consumer

### 15.1. NgRx selector và request ID

NgRx có thể cung cấp `store.selectSignal(selector)` hoặc `store.select(selector)` chuyển qua `toSignal` theo phiên bản. Với state đã chịu sự điều phối action/effect, cần kiểm thử:

- Reducer cập nhật đúng nguồn state khi action đến.
- Selector trả view model đúng.
- Request B có `requestId`/scope hiện hành; kết quả A muộn không ghi đè B.
- Signal consumer thấy state mới, không chỉ Observable phát.
- Nếu `toSignal` tạo ở component, subscription được dọn khi destroy; không suy điều đó về implementation nội bộ của `selectSignal`.

Một selector được phát hai lần không nhất thiết đồng nghĩa Angular effect đọc Signal sẽ chạy hai lần ngay lập tức. Test timing ở đúng biên.

### 15.2. Reactive Forms và `valueChanges`

```ts
import { FormControl } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import { startWith } from 'rxjs';

// Trong injection context:
readonly searchControl = new FormControl('', {
  nonNullable: true
});

readonly query = toSignal(
  this.searchControl.valueChanges.pipe(
    startWith(this.searchControl.value)
  ),
  { requireSync: true }
);
```

`startWith` bảo đảm emission đồng bộ trong ví dụ, nên `requireSync:true` phù hợp. Nếu code gọi `setValue(...,{emitEvent:false})`, pipeline `valueChanges` **không nhận emission mới**; Signal có thể vẫn giữ giá trị trước đó. Kiểm thử đường cập nhật programmatic phải ghi rõ có phát event hay không.

Không tạo hai đường “form → Signal → effect.setValue(form)” vô điều kiện; đây có thể là vòng phản hồi hai chiều. Hãy chọn một source of truth.

### 15.3. Nhiều subscriber vào HTTP lạnh

```ts
const result$ = http.get('/api/data');

// Trong cùng injection context:
const first = toSignal(result$, { initialValue: null });
const second = toSignal(result$, { initialValue: null });
// Hai call có thể tạo hai HTTP requests độc lập.
```

Nếu cần dùng chung, có thể tạo một Signal duy nhất rồi chia sẻ, đưa vào store, hoặc `shareReplay` cùng chiến lược refCount/cache key thích hợp. `shareReplay` chỉ chia sẻ subscriber của **cùng một Observable instance**, không tự thiết kế TTL, phân quyền, tenant hoặc invalidation.

## 16. Bài thực hành: kiểm thử ba tình huống tại cùng một bridge

Một màn hình Angular có `query=signal('A')` và pipeline `toObservable(query) → switchMap(api.search) → toSignal(state$)`. API `search` là GET lạnh, mỗi request phát một `Course[]` rồi complete nếu thành công; request có thể lỗi. State UI là `idle/loading/success/error`.

### Tình huống 1 — kết quả A/B và hủy

| Mốc | Sự kiện |
| --- | --- |
| T0 | Component khởi tạo, bridge phát A; HTTP A còn chạy |
| T1 | Query đổi sang B và Angular đã ổn định; A bị unsubscribe, HTTP B bắt đầu |
| T2 | B trả `[{id:'b'}]`, source B complete |
| T3 | Producer A cố phát `[{id:'a'}]` muộn |
| T4 | User xóa query thành `''`, Angular ổn định |
| T5 | Component destroy |

### Tình huống 2 — cập nhật cùng lượt ổn định

Sau khi bridge đã phát A, code gọi liên tiếp:

```ts
query.set('B');
query.set('C');
query.set('D');
// Sau đó Angular effect mới được chạy.
```

### Tình huống 3 — error và destroy

Request A phát lỗi; `catchError` nằm trong inner. User đổi sang B; B còn đang xử lý thì component destroy trước khi có response.

### Yêu cầu

1. Viết state lần lượt T0–T5 của tình huống 1. Khi nào `loading`, `success`, `idle`? Teardown của A xảy ra ở T1 hay T2?
2. Tại T3, vì sao response A không được đưa vào Signal nữa?
3. Tình huống 2 có buộc tạo đủ ba request B/C/D không? Phân biệt Signal state với action stream.
4. Tình huống 3 có làm outer query stream chết khi A lỗi không? Teardown A là terminal hay unsubscribe? B kết thúc ra sao?
5. Nếu các giá trị B/C/D là ba lệnh ghi cần thực hiện đủ, thiết kế lại nguồn thế nào?
6. Viết test marble thuần RxJS, test coalescing với TestBed, test B thắng A, test lỗi rồi tiếp tục và test destroy.
7. Với hai `toSignal` trên cùng HTTP lạnh, có thể sinh bao nhiêu request?
8. Nếu `HttpTestingController` cho biết request cancel, có thể kết luận server hoàn tác POST không?

### Tự đối chiếu

| Mốc | Kết quả đúng |
| --- | --- |
| T0 | `loading('A')`, request A active |
| T1 | `switchMap` unsubscribe A, trạng thái `loading('B')` |
| T2 | `success('B',[{id:'b'}])` |
| T3 | Vẫn success B; không còn subscriber của A |
| T4 | `idle` theo query rỗng |
| T5 | `toSignal` đóng subscription, effect bridge được cleanup theo scope component |

Tình huống 2: `toObservable` phản ánh **trạng thái cuối**, nên B và C có thể không thành emission riêng; D mới là giá trị cuối được emit sau ổn định. Không dùng test này để khẳng định người dùng đã phát ba lệnh nghiệp vụ. Với lệnh ghi, dùng `Subject`/NgRx Actions và queue/`concatMap` hoặc giao thức xử lý phù hợp.

Tình huống 3: lỗi A được chuyển thành state `error` ở inner rồi inner terminal; outer còn sống để nghe B. Teardown A được ghi theo **terminated**, không phải hủy do B. Khi component destroy giữa B, `toSignal` unsubscribe, `switchMap` dọn B trước khi B complete. Test phải phân biệt hai lý do.

Bộ test tối thiểu nên gồm:

- Marble A/B/C xác minh giá trị và frame của `switchMap`.
- TestBed ba lần Signal set trong cùng lượt chỉ quan sát trạng thái ổn định cuối.
- Fake API A đang chạy rồi B đến, assert teardown A và DOM success B dù A emit muộn.
- Error A rồi query B, assert outer tiếp tục hoạt động.
- Destroy giữa B, assert inner B unsubscribe.
- `toSignal` với `BehaviorSubject`/`Subject` để kiểm tra `requireSync`.
- Test `success([])`, terminal error và completion giữ snapshot cuối.

**Không suy server rollback từ client cancellation.** Hai `toSignal` riêng trên HTTP lạnh có thể mở hai request; giải pháp có thể là một Signal chung hoặc nguồn chia sẻ đúng scope.

## 17. Checklist và tài liệu đối chiếu

Trước khi chấp nhận pipeline Angular Signals–RxJS:

- Có phân biệt **state snapshot** và **event stream cần xử lý đủ từng lệnh** không?
- `toObservable` được tạo trong injection context phù hợp? Test có chờ effect ổn định thay vì giả định một `set` cho một emission không?
- `toSignal` được tạo một lần và có `initialValue` hoặc `requireSync` đúng hợp đồng nguồn?
- Có test `error` sẽ throw khi đọc nếu chưa xử lý, còn `complete` giữ giá trị cuối không?
- `equal` có kiểm tra đủ các trường consumer quan sát, không che dữ liệu stale?
- `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` được chọn theo chính sách nghiệp vụ, không vì “operator nào nhanh hơn”?
- HTTP lỗi có được bắt ở inner nếu muốn các query/action sau vẫn xử lý?
- Test có tình huống response B về trước A và xác minh A đã bị unsubscribe?
- Teardown được kiểm tra bằng subscription spy hoặc `req.cancelled`, không chỉ đếm `finalize`?
- Khi component destroy, inner HTTP hiện hành có được dọn? Root producer dùng chung có policy riêng?
- `takeUntilDestroyed` có nằm sau toán tử flattening nếu subscribe thủ công?
- `TestScheduler` chỉ dùng để kiểm tra thời gian RxJS; `TestBed/whenStable` dùng để kiểm tra Angular effect/render?
- Với HTTP lạnh nhiều consumer, có tránh tạo hai request và kiểm tra cache scope/refCount không?
- Reactive Forms `emitEvent:false` có được kiểm thử riêng?
- NgRx reducer có kiểm tra requestId/user scope để tránh response cũ ghi đè state mới?
- Đã xác nhận version Angular, môi trường ZoneJS/zoneless và TestBed của dự án trước khi chọn cách flush?

### Tài liệu chính thức

- [Angular — RxJS interop với Signals](https://angular.dev/ecosystem/rxjs-interop).
- [Angular — toSignal API](https://angular.dev/api/core/rxjs-interop/toSignal).
- [Angular — toObservable API](https://angular.dev/api/core/rxjs-interop/toObservable).
- [Angular — takeUntilDestroyed API](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed).
- [Angular — Component testing và whenStable](https://angular.dev/guide/testing/components-scenarios).
- [Angular — HTTP Observable và hủy request](https://angular.dev/guide/http/making-requests).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).

**Ghi nhớ:** `toObservable` phản ánh **trạng thái Signal sau ổn định** và có thể gộp nhiều lần set; `toSignal` subscribe ngay và giữ **giá trị Observable mới nhất**. Muốn chứng minh hệ thống đúng phải kiểm thử **kết quả**, **thứ tự**, **teardown** và **owner vòng đời** như bốn mệnh đề riêng. Dùng marble cho timing RxJS, TestBed cho effect/render Angular và fake API/HttpTestingController để chứng minh hủy request. Một màn hình happy path hiển thị đúng chưa đủ chứng minh pipeline phản ứng đúng.
