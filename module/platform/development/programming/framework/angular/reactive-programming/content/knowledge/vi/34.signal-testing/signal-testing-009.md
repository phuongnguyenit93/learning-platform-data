# Thay thế nguồn bất đồng bộ bằng fake có thể điều khiển

Một màn hình Angular tìm kiếm thiết bị cho thuê. Người dùng nhập “máy ảnh”, rồi đổi sang “ống kính” trước khi request đầu hoàn tất. UI phải thể hiện **loading** theo truy vấn hiện hành, không được nhận kết quả của truy vấn cũ, phân biệt dữ liệu rỗng với lỗi và cho phép thử lại. Khi component bị hủy, các subscription thuộc component phải kết thúc.

Test dùng HTTP thật hoặc `setTimeout` không kiểm soát được các tình huống “request B trả trước A”, “user reset khi GET đang chờ”, “response lỗi sau khi đổi query”. Giải pháp là **thay nguồn bất đồng bộ tại dependency boundary bằng fake có thể điều khiển**. Test quyết định lúc nào request được subscribe, phát `next`, phát `error`, `complete` hoặc bị unsubscribe. Khi đó, Signals là **kết quả quan sát được**, không phải thứ cần gán giả tạo để “làm test xanh”.

Bài thuộc chương **Kiểm thử Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**, nghiên cứu việc tổ chức trạng thái và luồng sự kiện bằng Signals, RxJS và NgRx, tích hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp: **Thay thế nguồn bất đồng bộ bằng fake có thể điều khiển**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt fake, stub giá trị tĩnh, spy, mock và HTTP testing backend.
2. Xác định **async port** đúng chỗ để DI có thể hoán đổi implementation thật và fake.
3. Chọn `Subject`, `BehaviorSubject`, `ReplaySubject`, cold `Observable` hoặc Deferred Promise theo semantics của nguồn.
4. Tạo fake ghi lại từng lần subscribe và phân loại lifecycle **pending/completed/failed/cancelled**.
5. Dùng `toSignal` và `computed` để kiểm tra state trước và sau một response do test điều khiển.
6. Kiểm tra `switchMap` hủy request cũ khi có search mới, reset hoặc destroy.
7. Phân biệt **cancellation** với **guard chống dữ liệu lỗi thời** khi nguồn không thể bị hủy.
8. Kiểm tra lỗi, empty success, retry, hai request cùng query, và response đảo thứ tự.
9. Dùng `TestBed`/fixture cho component hiển thị Signals mà không dựa vào sleep thật.
10. Test async Promise bằng `Deferred<T>`, với generation/request key guard.
11. Hiểu `toSignal` initial value, `requireSync` và ảnh hưởng của Signal stabilization.
12. Chọn đúng cấp test: fake port, `TestScheduler`, `HttpTestingController`, NgRx Effect/reducer.
13. Xác minh owner và teardown đúng vòng đời, tránh giả tạo success bằng cách patch Signal trực tiếp.

## 2. Vì sao nguồn bất đồng bộ cần thuộc quyền điều khiển của test?

Một cách test không ổn định:

```ts
it('tải dữ liệu', async () => {
  vm.search('máy ảnh');
  await new Promise(resolve => setTimeout(resolve, 300));
  expect(vm.count()).toBe(1);
});
```

300 ms không mô tả trạng thái của một request nào. CI chậm có thể fail ngẫu nhiên; CI nhanh có thể pass dù cancellation sai.

Một stub phát đồng bộ chưa đủ cho race condition:

```ts
api.search.and.returnValue(of([CAMERA_A]));
vm.search('máy ảnh');
expect(vm.state().tag).toBe('ready');
```

`of(...)` phát/complete trong cùng call stack, nên không có giai đoạn pending để phát lệnh B trước khi A trả.

| Khả năng fake | Điều test có thể chứng minh |
| --- | --- |
| Giữ request pending | UI có trạng thái loading thật |
| Tự phát `next`/`complete` | Giao diện cập nhật đúng query và dữ liệu |
| Tự phát `error` | Failure state và retry |
| Ghi nhận thời điểm subscribe | Command có tạo inner request không |
| Ghi nhận unsubscribe khi pending | SwitchMap/reset/destroy có cancel không |
| Giữ nhiều requests riêng | B trả trước A, trùng query, đổi scope |
| Không dựa vào real timer | Test nhanh, lặp lại xác định |

**Quan trọng:** việc test không thấy kết quả A có thể do A bị unsubscribe, do reducer bỏ outcome A, hoặc vì A chưa được subscribe. Một fake tốt phải giúp phân biệt những tình huống đó.

## 3. Dữ liệu và mô hình state xuyên suốt

### 3.1. Domain fixtures

```ts
export type InventoryItem = Readonly<{
  id: string;
  name: string;
  workspaceId: string;
  available: boolean;
}>;

export const CAMERA_A: InventoryItem = {
  id: 'CAM-A',
  name: 'Máy ảnh A',
  workspaceId: 'W1',
  available: true,
};

export const LENS_B: InventoryItem = {
  id: 'LENS-B',
  name: 'Ống kính B',
  workspaceId: 'W1',
  available: false,
};

export const LIGHT_C: InventoryItem = {
  id: 'LIGHT-C',
  name: 'Đèn C',
  workspaceId: 'W2',
  available: true,
};
```

Đây là các bản ghi học tập giả định. Backend thật phải xác thực quyền theo phiên/workspace; một fake không thay thế authorization.

### 3.2. State union có ý nghĩa rõ ràng

```ts
export type SearchState =
  | Readonly<{ tag: 'idle' }>
  | Readonly<{ tag: 'loading'; query: string }>
  | Readonly<{
      tag: 'ready';
      query: string;
      items: readonly InventoryItem[];
    }>
  | Readonly<{
      tag: 'failure';
      query: string;
      message: string;
    }>;

export const IDLE: SearchState = { tag: 'idle' };

export function itemCount(state: SearchState): number {
  return state.tag === 'ready' ? state.items.length : 0;
}
```

`ready` với `items=[]` là **thành công không có kết quả**, không giống `failure`. Trường `query` giúp kiểm tra response thuộc command nào. Nếu dữ liệu gồm nhiều workspace, thêm scope key; chỉ so chuỗi tìm kiếm thường không đủ.

## 4. Dependency boundary: định nghĩa cổng tìm kiếm

```ts
import { InjectionToken } from '@angular/core';
import type { Observable } from 'rxjs';

export interface SearchGateway {
  search(query: string): Observable<readonly InventoryItem[]>;
}

export const SEARCH_GATEWAY =
  new InjectionToken<SearchGateway>('SEARCH_GATEWAY');
```

Một adapter production có thể dùng Angular HttpClient:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';

@Injectable()
export class HttpSearchGateway implements SearchGateway {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly InventoryItem[]> {
    return this.http.get<readonly InventoryItem[]>(
      '/api/inventory/search',
      { params: { q: query } },
    );
  }
}
```

Ví dụ application provider:

```ts
import { provideHttpClient } from '@angular/common/http';

// Trong mảng providers của app/feature:
providers: [
  provideHttpClient(),
  { provide: SEARCH_GATEWAY, useClass: HttpSearchGateway },
],
```

Trong unit tests, cung cấp fake bằng chính token `SEARCH_GATEWAY`. Nhờ vậy ViewModel không biết HTTP, `TestScheduler` hay test spies.

**Không đánh đồng compile-time type với validation:** `HttpClient.get<T>` không xác thực JSON ở runtime. Production adapter có thể parse schema và chuẩn hóa dữ liệu, còn backend phải giữ quyền truy cập.

## 5. ViewModel: RxJS command stream tạo một Signal UI state

```ts
import {
  Injectable,
  Signal,
  computed,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  concat,
  map,
  of,
  switchMap,
} from 'rxjs';

@Injectable()
export class InventorySearchVm {
  private readonly gateway = inject(SEARCH_GATEWAY);
  private readonly commands$ = new Subject<string>();

  readonly state: Signal<SearchState> = toSignal(
    this.commands$.pipe(
      switchMap(query => {
        if (!query) return of(IDLE);

        return concat(
          // Trước khi mở request, xuất hiện loading.
          of({ tag: 'loading', query } as SearchState),

          this.gateway.search(query).pipe(
            map(items => ({
              tag: 'ready',
              query,
              items: [...items],
            } as SearchState)),
            catchError(() => of({
              tag: 'failure',
              query,
              message: 'Không tải được danh sách.',
            } as SearchState)),
          ),
        );
      }),
    ),
    { initialValue: IDLE },
  );

  readonly count = computed(() => itemCount(this.state()));
  readonly loading = computed(() =>
    this.state().tag === 'loading',
  );

  search(query: string): void {
    this.commands$.next(query.trim());
  }

  reset(): void {
    // Empty command vẫn đi qua switchMap, hủy inner cũ.
    this.commands$.next('');
  }
}
```

**Giải thích:**

- `commands$` là event stream để giữ mỗi lần user phát search.
- `switchMap`: query B thay request A. Với query rỗng, nó hủy inner cũ rồi trả `idle`.
- `concat(of(loading), gateway.search(...))`: phát loading đồng bộ **trước** khi subscribe request.
- `catchError` ở trong inner: error của A không chấm dứt outer command stream.
- `toSignal` subscribe vào pipeline khi ViewModel được tạo trong **injection context** và tự quản lý cleanup theo owner.
- `computed` suy ra count/loading; không tạo một writable Signal thứ hai chứa cùng items.

Đây là ví dụ latest-only search. Không dùng `switchMap` một cách máy móc cho POST đặt thuê: hủy subscription không đảm bảo server đã rollback giao dịch ghi.

## 6. Fake request-per-subscription: giữ lại việc điều khiển thời điểm

Để kiểm tra GET thật sự được subscribe, mỗi lời gọi `search` trả một **cold Observable** riêng. Fake tạo một object request khi Observable được **subscribe**, không phải chỉ khi hàm `search` được gọi.

### 6.1. Model một request có thể điều khiển

```ts
import type { Subscriber } from 'rxjs';

export type FakeRequestStatus =
  | 'pending'
  | 'cancelled'
  | 'completed'
  | 'failed';

export class ControlledSearchRequest {
  status: FakeRequestStatus = 'pending';

  constructor(
    readonly query: string,
    private readonly sink: Subscriber<readonly InventoryItem[]>,
  ) {}

  respond(items: readonly InventoryItem[]): boolean {
    if (this.status !== 'pending' || this.sink.closed) {
      return false;
    }

    this.status = 'completed';
    this.sink.next([...items]);
    this.sink.complete();
    return true;
  }

  fail(reason: unknown = new Error('fake failure')): boolean {
    if (this.status !== 'pending' || this.sink.closed) {
      return false;
    }

    this.status = 'failed';
    this.sink.error(reason);
    return true;
  }

  markUnsubscribed(): void {
    if (this.status === 'pending') {
      this.status = 'cancelled';
    }
  }
}
```

Phải phân biệt **completed** với **cancelled**. RxJS chạy teardown khi subscription complete/error **hoặc** unsubscribe. Nếu fake gán `cancelled=true` cho mọi teardown, một request thành công sẽ bị báo “đã bị hủy”, khiến assertion sai. Ở đây status được đổi trước khi `complete`/`error` để cleanup không nhầm.

### 6.2. Implement cổng giả

```ts
import { Observable } from 'rxjs';

export class FakeSearchGateway implements SearchGateway {
  readonly requests: ControlledSearchRequest[] = [];

  search(query: string): Observable<readonly InventoryItem[]> {
    return new Observable(subscriber => {
      const request =
        new ControlledSearchRequest(query, subscriber);

      this.requests.push(request);

      return () => request.markUnsubscribed();
    });
  }

  pending(query: string): ControlledSearchRequest {
    const matches = this.requests.filter(request =>
      request.query === query &&
      request.status === 'pending',
    );

    if (matches.length !== 1) {
      throw new Error(
        'Cần đúng một request đang chờ cho "' +
        query + '", thực tế=' + matches.length,
      );
    }

    return matches[0];
  }
}
```

Một `ControlledSearchRequest` có quyền tự `respond(...)` hoặc `fail(...)`; nếu request đã cancelled, hai method trả `false` và không phát data. Mỗi request có một Subscriber riêng nên test có thể giữ A pending rồi tạo B mà không nhầm hai request với cùng một stream dùng chung.

**Giới hạn fake:** nó mô phỏng lifecycle ở **client**. Nó không mô phỏng HTTP headers/interceptors, mạng thật, quyền backend hay việc server có xử lý request trước khi phía client hủy hay không.

## 7. Thiết lập TestBed: thay gateway thật bằng fake

Trong nhóm test này, không đăng ký `HttpSearchGateway` hoặc `provideHttpClient`. Đối tượng được kiểm tra là `InventorySearchVm`; source bất đồng bộ được cung cấp từ fake.

```ts
import { TestBed } from '@angular/core/testing';

describe('InventorySearchVm', () => {
  let fake: FakeSearchGateway;
  let vm: InventorySearchVm;

  beforeEach(() => {
    fake = new FakeSearchGateway();

    TestBed.configureTestingModule({
      providers: [
        InventorySearchVm,
        { provide: SEARCH_GATEWAY, useValue: fake },
      ],
    });

    // toSignal phải được khởi tạo trong injection context.
    vm = TestBed.inject(InventorySearchVm);
  });

  // Các test ở mục 8–12 dùng bộ fixture này.
});
```

TestBed cung cấp một ViewModel instance và fake mới trong **mỗi** `it`; không dùng singleton fake chia sẻ giữa toàn suite. Do đó `fake.requests` bắt đầu rỗng, không phụ thuộc test nào chạy trước.

### 7.1. Trạng thái ban đầu chưa gửi request

```ts
it('khởi tạo idle và chưa có request', () => {
  expect(vm.state()).toEqual({ tag: 'idle' });
  expect(vm.loading()).toBeFalse();
  expect(vm.count()).toBe(0);
  expect(fake.requests).toEqual([]);
});
```

`toSignal` đã subscribe vào `commands$` nhưng chưa có command search, nên chưa tạo inner HTTP. Cần phân biệt **subscription vào outer stream** với **subscription vào gateway request**.

## 8. Test loading, success và dữ liệu rỗng

### 8.1. Loading phải tồn tại trước khi fake được cho phép trả data

```ts
it('giữ loading cho tới khi fake trả dữ liệu', () => {
  vm.search('máy ảnh');

  expect(vm.state()).toEqual({
    tag: 'loading',
    query: 'máy ảnh',
  });
  expect(vm.loading()).toBeTrue();
  expect(vm.count()).toBe(0);

  const request = fake.pending('máy ảnh');
  expect(request.status).toBe('pending');

  expect(request.respond([CAMERA_A])).toBeTrue();

  expect(vm.state()).toEqual({
    tag: 'ready',
    query: 'máy ảnh',
    items: [CAMERA_A],
  });
  expect(vm.loading()).toBeFalse();
  expect(vm.count()).toBe(1);
  expect(request.status).toBe('completed');
});
```

Không cần `fakeAsync`, `tick` hay ngủ 200 ms: test tự phát response. Cả trạng thái trước khi hoàn tất và sau khi hoàn tất đều là assertions có ý nghĩa.

### 8.2. Empty success không phải lỗi

```ts
it('response rỗng là ready với danh sách rỗng', () => {
  vm.search('không có');

  const request = fake.pending('không có');
  expect(request.respond([])).toBeTrue();

  expect(vm.state()).toEqual({
    tag: 'ready',
    query: 'không có',
    items: [],
  });
  expect(vm.count()).toBe(0);
  expect(vm.loading()).toBeFalse();
});
```

Mục tiêu là không biến `[]` thành `failure` chỉ vì UI không có dòng nào để render. Domain có thể phân biệt “chưa tìm” và “đã tìm nhưng rỗng” thông qua `idle`/`ready`.

### 8.3. Copy container để tránh mutation từ fixture

```ts
it('ready state không giữ cùng array container của fake', () => {
  const source: InventoryItem[] = [CAMERA_A];

  vm.search('camera');
  fake.pending('camera').respond(source);

  const result = vm.state();
  expect(result.tag).toBe('ready');

  if (result.tag === 'ready') {
    expect(result.items).toEqual(source);
    expect(result.items).not.toBe(source);
  }
});
```

`map(items => ({items:[...items]}))` copy mảng, **không** deep-clone từng record. Bản ghi nên là immutable; nếu domain cho phép thay đổi một entity, thay object bằng cập nhật bất biến tại state owner.

### 8.4. Fake đã complete không thể respond lần thứ hai

```ts
it('một request one-shot chỉ phát kết quả một lần', () => {
  vm.search('camera');

  const request = fake.pending('camera');
  expect(request.respond([CAMERA_A])).toBeTrue();
  expect(request.status).toBe('completed');

  expect(request.respond([LENS_B])).toBeFalse();

  expect(vm.state()).toEqual({
    tag: 'ready',
    query: 'camera',
    items: [CAMERA_A],
  });
});
```

Nếu fake cho phép phát sau complete, nó mô phỏng sai một HTTP one-shot. Với streaming API/WebSocket, phải thiết kế fake khác có thể phát nhiều `next` trước khi complete.

## 9. Test switchMap: A đang chờ, B đến, A bị hủy

Đây là trọng tâm của **thay nguồn bất đồng bộ bằng fake có thể điều khiển**. Test điều khiển thứ tự thủ công:

1. Mở request A và giữ pending.
2. Phát command B.
3. Kiểm tra subscription A đã bị unsubscribe.
4. Cố trả A sau khi đã bị hủy.
5. Trả B, kiểm tra UI chỉ có dữ liệu B.

```ts
it('request B thay A, A không thể ghi đè dữ liệu B', () => {
  vm.search('máy ảnh');
  const a = fake.pending('máy ảnh');

  expect(a.status).toBe('pending');

  vm.search('ống kính');
  const b = fake.pending('ống kính');

  expect(a.status).toBe('cancelled');
  expect(b.status).toBe('pending');

  expect(vm.state()).toEqual({
    tag: 'loading',
    query: 'ống kính',
  });

  // Fake không còn subscriber A nên không chấp nhận response.
  expect(a.respond([CAMERA_A])).toBeFalse();

  expect(b.respond([LENS_B])).toBeTrue();

  expect(vm.state()).toEqual({
    tag: 'ready',
    query: 'ống kính',
    items: [LENS_B],
  });
  expect(vm.count()).toBe(1);
});
```

**Hai điều kiện được kiểm chứng riêng:**

- `a.status === 'cancelled'`: đã unsubscribe A ở client.
- State chỉ nhận B: dữ liệu UI thuộc query hiện hành.

Không kết luận backend chưa xử lý A chỉ từ `cancelled`. `switchMap` quản lý subscription phía client, không làm mất một side effect server đã được thực hiện.

### 9.1. B hoàn tất trước, A không được “đến muộn” vào state

```ts
it('kết quả B đã ready vẫn không bị A cũ ghi đè', () => {
  vm.search('A');
  const first = fake.pending('A');

  vm.search('B');
  const second = fake.pending('B');
  second.respond([LENS_B]);

  const readyB = vm.state();
  expect(readyB.tag).toBe('ready');

  expect(first.respond([CAMERA_A])).toBeFalse();
  expect(vm.state()).toBe(readyB);
});
```

Dùng `toBe` ở đây kiểm tra fake cố phát A không tạo **một state object mới**. Nó không phải lời hứa rằng mọi lần response B giống nhau phải giữ reference; chủ đề đang kiểm tra một outcome cũ đã bị hủy.

### 9.2. Hai command cùng query không tự động gộp

```ts
it('hai lần search cùng query vẫn là hai command riêng', () => {
  vm.search('camera');
  const first = fake.pending('camera');

  vm.search('camera');
  const second = fake.pending('camera');

  expect(first).not.toBe(second);
  expect(first.status).toBe('cancelled');
  expect(second.status).toBe('pending');
  expect(fake.requests.length).toBe(2);

  second.respond([CAMERA_A]);
  expect(vm.count()).toBe(1);
});
```

Ví dụ ViewModel **không dùng `distinctUntilChanged`** vì một command search trùng từ khóa có thể là chủ ý refresh. Nếu sản phẩm muốn không tải lại query giống hệt, thêm policy dedupe rõ và test theo key tương ứng. Không tự suy `switchMap` có chức năng dedupe.

## 10. Test reset giữa lúc request đang chờ

```ts
it('reset hủy request và lập tức trở về idle', () => {
  vm.search('camera');

  const request = fake.pending('camera');
  vm.reset();

  expect(request.status).toBe('cancelled');
  expect(vm.state()).toEqual({ tag: 'idle' });
  expect(vm.loading()).toBeFalse();
  expect(vm.count()).toBe(0);
  expect(fake.requests.length).toBe(1);

  expect(request.respond([CAMERA_A])).toBeFalse();
  expect(vm.state()).toEqual({ tag: 'idle' });
});
```

Một command reset đi qua **cùng `switchMap`** giúp thay inner hiện hành bằng `of(IDLE)`. Nếu đặt filter bỏ chuỗi rỗng **trước `switchMap`**, reset có thể bị lọc và request A vẫn pending, dù UI tưởng đã reset.

### 10.1. Nếu sản phẩm cần giữ dữ liệu stale khi refresh?

Ví dụ này chọn policy xóa rows khi bắt đầu request: `loading` không có `items`. Một ứng dụng khác có thể dùng:

```ts
type RefreshingState = Readonly<{
  tag: 'refreshing';
  query: string;
  staleItems: readonly InventoryItem[];
}>;
```

Khi refresh **cùng query key**, có thể giữ dữ liệu cũ với nhãn stale. Khi đổi workspace/query khác, tuyệt đối không hiển thị stale data từ key trước như kết quả mới. Fake cần test cả key và việc đổi scope, không chỉ số hàng.

## 11. Test error và retry: outer stream tiếp tục sống

```ts
it('lỗi request A không làm mất khả năng tìm lại', () => {
  vm.search('camera');

  const a = fake.pending('camera');
  expect(a.fail(new Error('503'))).toBeTrue();

  expect(vm.state()).toEqual({
    tag: 'failure',
    query: 'camera',
    message: 'Không tải được danh sách.',
  });
  expect(a.status).toBe('failed');
  expect(vm.loading()).toBeFalse();

  vm.search('camera');
  const retry = fake.pending('camera');

  expect(retry).not.toBe(a);
  expect(retry.respond([CAMERA_A])).toBeTrue();

  expect(vm.state()).toEqual({
    tag: 'ready',
    query: 'camera',
    items: [CAMERA_A],
  });
});
```

Test này phát lỗi **trong inner Observable**. `catchError` xử lý lỗi của request và chuyển nó thành `SearchState.failure`; outer `commands$` vẫn nhận lệnh sau. Nếu catch error ở ngoài toàn bộ pipeline rồi trả một Observable complete, luồng nhận search có thể chết sau một lỗi.

### 11.1. Một request đã fail không thể respond tiếp

```ts
it('không tiếp tục phát từ một inner đã error', () => {
  vm.search('camera');

  const request = fake.pending('camera');
  expect(request.fail(new Error('network'))).toBeTrue();
  expect(request.respond([CAMERA_A])).toBeFalse();
  expect(request.status).toBe('failed');
});
```

Điều này kiểm tra fake tuân thủ Observable contract: sau một terminal event `error`/`complete` không có next hợp lệ nữa.

### 11.2. Error do fake phát khác throw đồng bộ từ gateway

Đoạn `catchError` trong `gateway.search(query).pipe(...)` xử lý **Observable error notification**. Nếu method `gateway.search(query)` tự `throw` ngay lúc được gọi trước khi trả Observable, lỗi xảy ra trong projector của `switchMap` và có thể làm chết outer stream. Production adapter nên theo contract trả một Observable lỗi (ví dụ `throwError`) thay vì throw bất ngờ; test có thể bổ sung case cho synchronous throw nếu adapter cho phép điều đó.

## 12. Test owner teardown: khi injector bị destroy

`toSignal` tự dọn subscription khi injection context bị hủy theo cơ chế Angular. Để kiểm tra, giữ request đang chờ rồi destroy owner.

```ts
it('destroy TestBed injector hủy request pending của toSignal', () => {
  vm.search('camera');

  const request = fake.pending('camera');
  expect(request.status).toBe('pending');

  // Destroy các providers/service của TestBed.
  TestBed.resetTestingModule();

  expect(request.status).toBe('cancelled');
  expect(request.respond([CAMERA_A])).toBeFalse();
});
```

Đoạn trên dùng **một test riêng** vì `resetTestingModule` hủy injector của suite hiện hành. Những test khác không nên tiếp tục dùng `vm` sau khi injector bị destroy. TestBed hiện đại thường tự teardown sau test theo cấu hình; nếu dự án tắt teardown, cần cấu hình hợp lệ để bảo đảm dọn.

**Nếu ViewModel được provide ở root injector**, destroy một component dùng ViewModel **không nhất thiết destroy root provider**; subscription có thể vẫn sống có chủ đích. Muốn lifecycle theo route/component, cung cấp ViewModel ở owner tương ứng hoặc có command reset khi scope hết hiệu lực.

### 12.1. Không nhầm fake cancellation với HTTP backend cancellation

`request.status='cancelled'` chứng minh **Subscriber client** bị unsubscribe lúc pending. `HttpClient` có thể abort request ở network layer, nhưng server có thể đã nhận và thực hiện công việc. Nếu đó là POST tạo đơn thuê, cần thêm backend idempotency và trạng thái giao dịch; không dùng kết quả test teardown để nói rằng server đã rollback.

## 13. Subject, BehaviorSubject và ReplaySubject: chọn fake theo loại nguồn

Không phải mọi async port đều đại diện một HTTP GET. Nếu production source là một stream hot của trạng thái, một `Subject`/`BehaviorSubject` có thể là fake thích hợp hơn. Nhưng chọn sai loại source sẽ làm test pass với semantics không giống production.

| Fake | Khi subscribe lần đầu | Phát từ test | Nên dùng cho |
| --- | --- | --- | --- |
| `Subject<T>` | Không có giá trị sẵn; event trước subscription bị mất | `next/error/complete` | Event hot không replay |
| `BehaviorSubject<T>` | **Ngay lập tức** phát current value | `next/error/complete` | Nguồn state có giá trị hiện hành |
| `ReplaySubject<T>(1)` | Phát giá trị gần nhất nếu đã từng được cấp | `next/error/complete` | State hot cần replay sau khi đã phát |
| `of(value)` | Phát/complete đồng bộ | Không điều khiển sau khi subscribe | Stub tĩnh/happy path |
| `new Observable(subscriber => ...)` | Do fake quyết định theo từng subscription | Có thể giữ pending, ghi teardown | HTTP cold, request count/cancel |
| `Deferred Promise<T>` | Promise tồn tại ngay, không có unsubscribe theo RxJS contract | `resolve/reject` | Promise API không hủy được |

### 13.1. `Subject`: test tự chọn thời điểm phát

```ts
import { Subject } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';
import { TestBed } from '@angular/core/testing';

it('Subject fake giữ state ban đầu tới khi test next', () => {
  const source = new Subject<number>();

  const value = TestBed.runInInjectionContext(
    () => toSignal(source, { initialValue: 0 }),
  );

  expect(value()).toBe(0);

  source.next(12);
  expect(value()).toBe(12);

  source.next(25);
  expect(value()).toBe(25);

  source.complete();
});
```

`toSignal` subscribe khi gọi trong injection context. `source.next` trong ví dụ phát đồng bộ, nên Signal có giá trị mới ngay khi được đọc. Nếu source là Observable có `delay`, `observeOn` hoặc kết nối tới Angular `toObservable`, không mặc định cùng thứ tự đồng bộ này.

### 13.2. `BehaviorSubject`: có giá trị ngay khi subscribe

```ts
import { BehaviorSubject } from 'rxjs';

it('BehaviorSubject thỏa hợp đồng requireSync của toSignal', () => {
  const source = new BehaviorSubject<number>(7);

  const value = TestBed.runInInjectionContext(
    () => toSignal(source, { requireSync: true }),
  );

  expect(value()).toBe(7);

  source.next(8);
  expect(value()).toBe(8);

  source.complete();
});
```

`requireSync: true` có nghĩa **nguồn phải phát ít nhất một value ngay trong subscription**, chứ không phải yêu cầu Angular tự biến mọi Observable thành đồng bộ.

### 13.3. Vì sao Subject thường không phù hợp với `requireSync`?

```ts
it('Subject chưa phát không thỏa requireSync', () => {
  const source = new Subject<number>();

  expect(() =>
    TestBed.runInInjectionContext(() =>
      toSignal(source, { requireSync: true }),
    ),
  ).toThrow();
});
```

`Subject` chưa có value lúc `toSignal` subscribe nên invariant `requireSync` bị vi phạm. Nếu API vốn phát dữ liệu bất đồng bộ, dùng `initialValue`, union state loading hoặc một `BehaviorSubject` có giá trị thật sự phù hợp. **Không ép `requireSync` để TypeScript khỏi có `undefined`** khi nguồn không có sync emission.

### 13.4. ReplaySubject cần xem nó đã có giá trị chưa

```ts
import { ReplaySubject } from 'rxjs';

it('ReplaySubject(1) chưa seed cần initialValue', () => {
  const source = new ReplaySubject<number>(1);

  const value = TestBed.runInInjectionContext(
    () => toSignal(source, { initialValue: -1 }),
  );

  expect(value()).toBe(-1);

  source.next(21);
  expect(value()).toBe(21);

  source.complete();
});
```

Nếu `ReplaySubject(1)` được `next(21)` **trước khi subscribe**, nó sẽ phát lại 21 đồng bộ khi subscribe; nếu chưa có next, nó **không tự** có current value. Fake không được pre-seed ngầm nếu production source không làm vậy.

### 13.5. Một fake Subject duy nhất không mô tả nhiều request cold

```ts
const sharedResponse$ = new Subject<readonly InventoryItem[]>();

const fakePort: SearchGateway = {
  search: () => sharedResponse$.asObservable(),
};
```

Cách này hợp lệ **nếu production nguồn thật sự là một hot shared stream**. Nhưng nếu muốn test hai HTTP GET A/B độc lập, cả hai `search` lại trả cùng Subject; một lần `next` không đại diện response cho query nào, và việc một inner bị hủy có thể làm test khó quan sát. Dùng `FakeSearchGateway` tạo request mới theo subscription ở mục 6.

## 14. Khi nguồn là Promise: fake Deferred và guard request lỗi thời

Một Promise đã bắt đầu không có `unsubscribe` theo contract JavaScript. Chuyển Promise sang Observable bằng `from(promise)` rồi `switchMap` có thể ngăn subscriber cũ nhận kết quả, nhưng **không tự hủy tác vụ Promise hoặc HTTP underlying**. Nếu code đang dùng `async/await` trực tiếp và ghi vào Signal, phải có **generation/request key guard**.

### 14.1. Một Deferred Promise có thể resolve/reject theo lệnh test

```ts
export class Deferred<T> {
  readonly promise: Promise<T>;

  private doResolve!: (value: T) => void;
  private doReject!: (reason: unknown) => void;

  constructor() {
    this.promise = new Promise<T>((resolve, reject) => {
      this.doResolve = resolve;
      this.doReject = reject;
    });
  }

  resolve(value: T): void {
    this.doResolve(value);
  }

  reject(reason: unknown): void {
    this.doReject(reason);
  }
}
```

Một `Deferred<T>` không cần timer; test giữ reference của nó và chỉ resolve sau khi đã thiết lập trạng thái mong muốn. Mỗi lời gọi API có thể tạo Deferred riêng.

### 14.2. Một port Promise khác với SearchGateway Observable

```ts
import { InjectionToken } from '@angular/core';

export interface DetailGateway {
  load(id: string): Promise<InventoryItem>;
}

export const DETAIL_GATEWAY =
  new InjectionToken<DetailGateway>('DETAIL_GATEWAY');
```

Đây là **ví dụ thứ hai, độc lập** với `SearchGateway`. Nó minh họa trường hợp source không có cancellation API. Không cần sửa code ViewModel tìm kiếm ở mục 5 để dùng Promise.

### 14.3. ViewModel với generation guard

```ts
import {
  DestroyRef,
  Injectable,
  inject,
  signal,
} from '@angular/core';

export type DetailState =
  | Readonly<{ tag: 'idle' }>
  | Readonly<{ tag: 'loading'; id: string }>
  | Readonly<{ tag: 'ready'; id: string; item: InventoryItem }>
  | Readonly<{ tag: 'failure'; id: string; message: string }>;

@Injectable()
export class ItemDetailsVm {
  private readonly gateway = inject(DETAIL_GATEWAY);
  private readonly destroyRef = inject(DestroyRef);
  private readonly writable =
    signal<DetailState>({ tag: 'idle' });

  private generation = 0;

  readonly state = this.writable.asReadonly();

  constructor() {
    // Promise không tự hủy; khi owner kết thúc, mọi
    // callback đang chờ đều trở thành stale.
    this.destroyRef.onDestroy(() => {
      this.generation++;
    });
  }

  async load(id: string): Promise<void> {
    const mine = ++this.generation;

    this.writable.set({ tag: 'loading', id });

    try {
      const item = await this.gateway.load(id);

      if (mine !== this.generation) return;

      this.writable.set({
        tag: 'ready',
        id,
        item,
      });
    } catch {
      if (mine !== this.generation) return;

      this.writable.set({
        tag: 'failure',
        id,
        message: 'Không tải được chi tiết.',
      });
    }
  }

  reset(): void {
    // Vô hiệu hóa cả Promise đang pending.
    this.generation++;
    this.writable.set({ tag: 'idle' });
  }
}
```

`generation` tăng với mỗi lệnh `load` và `reset`, bảo đảm callback của yêu cầu cũ không được cập nhật state mới. Nó **không thực sự cancel Promise**; server vẫn có thể xử lý. Với multi-tenant, còn cần scope/auth guard ở backend và query key/owner đúng.

### 14.4. Test B hoàn tất trước A: kết quả cũ không ghi đè

```ts
it('Promise B về trước; A về muộn không được overwrite B', async () => {
  const requests = new Map<string, Deferred<InventoryItem>>();

  const fake: DetailGateway = {
    load(id) {
      const deferred = new Deferred<InventoryItem>();
      requests.set(id, deferred);
      return deferred.promise;
    },
  };

  TestBed.configureTestingModule({
    providers: [
      ItemDetailsVm,
      { provide: DETAIL_GATEWAY, useValue: fake },
    ],
  });

  const vm = TestBed.inject(ItemDetailsVm);

  const loadA = vm.load('CAM-A');
  expect(vm.state()).toEqual({
    tag: 'loading',
    id: 'CAM-A',
  });

  const loadB = vm.load('LENS-B');
  expect(vm.state()).toEqual({
    tag: 'loading',
    id: 'LENS-B',
  });

  requests.get('LENS-B')!.resolve(LENS_B);
  await loadB;

  expect(vm.state()).toEqual({
    tag: 'ready',
    id: 'LENS-B',
    item: LENS_B,
  });

  requests.get('CAM-A')!.resolve(CAMERA_A);
  await loadA;

  expect(vm.state()).toEqual({
    tag: 'ready',
    id: 'LENS-B',
    item: LENS_B,
  });
});
```

Test chủ động chọn B về trước A bằng hai Deferred; không có `setTimeout` hoặc HTTP thật. Đây là bằng chứng cho **guard kết quả lỗi thời**, không phải cancellation. Cả A và B đã được gọi và đều resolve.

### 14.5. Reset trước khi Promise hoàn tất

```ts
it('Promise không được ghi state sau reset', async () => {
  const deferred = new Deferred<InventoryItem>();

  TestBed.configureTestingModule({
    providers: [
      ItemDetailsVm,
      {
        provide: DETAIL_GATEWAY,
        useValue: {
          load: () => deferred.promise,
        } satisfies DetailGateway,
      },
    ],
  });

  const vm = TestBed.inject(ItemDetailsVm);

  const task = vm.load('CAM-A');
  vm.reset();

  expect(vm.state()).toEqual({ tag: 'idle' });

  deferred.resolve(CAMERA_A);
  await task;

  expect(vm.state()).toEqual({ tag: 'idle' });
});
```

Nếu thiếu `generation++` trong `reset()`, một Promise A giải quyết muộn có thể chuyển state từ `idle` sang `ready` không đúng.

### 14.6. Error cũ cũng cần bị guard

```ts
it('lỗi Promise A không ghi failure lên dữ liệu B', async () => {
  const a = new Deferred<InventoryItem>();
  const b = new Deferred<InventoryItem>();

  const fake: DetailGateway = {
    load: id => id === 'CAM-A' ? a.promise : b.promise,
  };

  TestBed.configureTestingModule({
    providers: [
      ItemDetailsVm,
      { provide: DETAIL_GATEWAY, useValue: fake },
    ],
  });

  const vm = TestBed.inject(ItemDetailsVm);

  const taskA = vm.load('CAM-A');
  const taskB = vm.load('LENS-B');

  b.resolve(LENS_B);
  await taskB;

  a.reject(new Error('late failure'));
  await taskA;

  expect(vm.state()).toEqual({
    tag: 'ready',
    id: 'LENS-B',
    item: LENS_B,
  });
});
```

Không chỉ success callback có thể tới muộn; error callback cũng có thể ghi một thông báo lỗi A khi user đang xem B. Vì vậy cả `try` và `catch` đều kiểm tra generation.

### 14.7. Promise còn pending khi owner bị hủy

Guard generation còn được tăng trong `DestroyRef.onDestroy`. Trong test sau, ta giữ tham chiếu đến Signal đọc trước khi TestBed teardown để xác nhận một Promise giải quyết muộn không ghi dữ liệu mới. Việc đọc Signal đã giữ lại chỉ phục vụ **kiểm chứng cleanup**, không phải mẫu thiết kế cho component tiếp tục dùng một service đã bị hủy.

```ts
it('destroy owner vô hiệu hóa kết quả Promise còn pending', async () => {
  const deferred = new Deferred<InventoryItem>();

  TestBed.configureTestingModule({
    providers: [
      ItemDetailsVm,
      {
        provide: DETAIL_GATEWAY,
        useValue: {
          load: () => deferred.promise,
        } satisfies DetailGateway,
      },
    ],
  });

  const vm = TestBed.inject(ItemDetailsVm);
  const readable = vm.state;
  const task = vm.load('CAM-A');

  expect(readable().tag).toBe('loading');

  TestBed.resetTestingModule();
  deferred.resolve(CAMERA_A);
  await task;

  expect(readable()).toEqual({
    tag: 'loading',
    id: 'CAM-A',
  });
});
```

Không có thao tác unsubscribe Promise trong test này: nguồn vẫn resolve bình thường. Điều được xác minh là **ViewModel không commit response sau khi owner destroy**. Nếu transport hỗ trợ `AbortSignal`, có thể bổ sung abort để tiết kiệm tài nguyên nhưng vẫn nên giữ correlation guard khi correctness phụ thuộc scope/phiên yêu cầu.

## 15. Signals và thời điểm ổn định: đừng nhầm đồng bộ với bất đồng bộ

### 15.1. Signal `set` và `computed` khi đọc khác với Angular `effect`

Một `computed` thuần được tính lại khi dependency thay đổi và nó được đọc:

```ts
import { computed, signal } from '@angular/core';

it('computed đồng bộ theo giá trị source khi đọc', () => {
  const source = signal(2);
  const doubled = computed(() => source() * 2);

  expect(doubled()).toBe(4);

  source.set(3);
  expect(doubled()).toBe(6);
});
```

Không cần fake timer để kiểm tra computed thuần. Điều cần kiểm soát là **nguồn bất đồng bộ cấp giá trị cho Signal**; khi giá trị đã vào Signal, nhiều derived computations có thể được kiểm tra đồng bộ.

### 15.2. `toObservable` phản ánh Signal theo cơ chế stabilization

Ngược lại, `toObservable(signal)` dùng Angular effect để đưa Signal sang Observable. Khi có nhiều `signal.set(...)` liên tục trong một chu kỳ đồng bộ, nguồn Observable **có thể chỉ phát giá trị ổn định cuối**, thay vì mọi giá trị trung gian. Hành vi lên lịch còn phụ thuộc Angular testing/lifecycle.

Nếu nghiệp vụ là “phát mọi command Save được bấm”, đừng dùng writable Signal state rồi kỳ vọng `toObservable` sẽ đóng vai trò một hàng đợi event bất biến. Dùng `Subject`/NgRx action stream hoặc một command channel phù hợp. Fake test phải khớp **event vs state**.

### 15.3. Test ở đúng tầng

| Đối tượng | Nguồn fake phù hợp | Đồng bộ test |
| --- | --- | --- |
| `computed` thuần | `signal` writable test input | `expect(computed())` trực tiếp |
| `toSignal(Subject)` | `Subject` hoặc gateway fake | `next` rồi đọc Signal |
| `toObservable(signal)` | Writable Signal test input | Angular fixture/`whenStable`/scheduling API đúng version |
| HTTP search dùng `switchMap` | Per-request cold fake | `respond`, `fail`, `cancelled` |
| Promise async/await | `Deferred<T>` | `resolve/reject` rồi `await` task |
| RxJS operators có `debounceTime/delay` | `TestScheduler` | Marble expectations |
| Angular DOM đọc Signal | Component TestBed + fake provider | `fixture.detectChanges` và `whenStable` nếu cần |

Không đưa `fakeAsync/tick` vào mọi test chỉ vì tiêu đề có chữ “async”. Fake có thể phát đồng bộ theo lệnh test, còn Promise cần đợi microtask. Dùng đúng mức đồng bộ hóa cần thiết sẽ làm test dễ hiểu hơn.

## 16. Test component/template đọc Signal bằng fake gateway

Unit test ViewModel cho biết `state()` đúng, nhưng chưa chứng minh template hiển thị đúng. Một standalone test component nhỏ là đủ để kiểm tra binding và vòng đời owner.

### 16.1. Host component dùng ViewModel ở phạm vi component

```ts
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-inventory-search-test-host',
  standalone: true,
  providers: [InventorySearchVm],
  template: `
    <section aria-label="Tìm thiết bị">
      @if (vm.loading()) {
        <p role="status">Đang tải...</p>
      }

      @if (vm.state().tag === 'ready') {
        <p>Kết quả: {{ vm.count() }}</p>
      }

      @if (vm.state().tag === 'failure') {
        <p role="alert">Không tải được danh sách.</p>
      }
    </section>
  `,
})
export class InventorySearchTestHost {
  readonly vm = inject(InventorySearchVm);
}
```

Đoạn template trên dùng Angular control-flow syntax. Trong các ứng dụng Angular cũ dùng `*ngIf`, component test tương tự nhưng import `NgIf`/`CommonModule` theo kiểu codebase.

### 16.2. Host test dùng cùng fake, không có HTTP thật

```ts
import { TestBed } from '@angular/core/testing';

describe('InventorySearchTestHost', () => {
  let fake: FakeSearchGateway;

  beforeEach(() => {
    fake = new FakeSearchGateway();

    TestBed.configureTestingModule({
      imports: [InventorySearchTestHost],
      providers: [
        { provide: SEARCH_GATEWAY, useValue: fake },
      ],
    });
  });

  it('hiển thị loading rồi đếm kết quả sau respond', () => {
    const fixture =
      TestBed.createComponent(InventorySearchTestHost);

    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .not.toContain('Đang tải');

    fixture.componentInstance.vm.search('camera');
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Đang tải');

    const request = fake.pending('camera');
    request.respond([CAMERA_A, LENS_B]);

    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Kết quả: 2');

    fixture.destroy();
  });
});
```

`fixture.detectChanges()` làm template đọc giá trị Signals hiện tại. Fake trong ví dụ phát `next` đồng bộ theo lệnh `respond`, nên sau `respond` ta có thể chủ động chạy change detection. Nếu component dùng một Angular effect, `toObservable` hoặc async scheduling khác, có thể cần `await fixture.whenStable()`/cơ chế flush thích hợp trước khi assert. Không dùng một `setTimeout` đoán thời điểm.

### 16.3. Component destroy phải hủy request nếu nó sở hữu ViewModel

```ts
it('destroy host hủy request pending', () => {
  const fixture =
    TestBed.createComponent(InventorySearchTestHost);

  fixture.detectChanges();
  fixture.componentInstance.vm.search('camera');

  const request = fake.pending('camera');
  expect(request.status).toBe('pending');

  fixture.destroy();

  expect(request.status).toBe('cancelled');
});
```

Test này có kết luận đúng vì `InventorySearchVm` được provide **trong component**. Nếu thay provider đó bằng `providedIn:'root'`, destroy fixture sẽ không hủy root ViewModel một cách tự động. Provider ownership là một phần của test contract.

### 16.4. Component test không chứng minh backend policy

Một test DOM hiển thị “Kết quả: 2” không kiểm tra query parameters, interceptor authorization hay server trả đúng tenant. Khi cần những điều đó, chuyển sang HTTP adapter integration test ở mục kế tiếp.

## 17. So sánh fake port với `HttpTestingController`

Fake port là lựa chọn gọn để kiểm tra **logic ViewModel và Signal state**. `HttpTestingController` hữu ích khi phải kiểm tra **URL, HTTP params, status code và sự hủy request Angular HttpClient thực sự**.

### 17.1. Cấp adapter thật nhưng thay transport bằng HTTP testing backend

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('InventorySearchVm with HttpClient testing', () => {
  let vm: InventorySearchVm;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        InventorySearchVm,
        {
          provide: SEARCH_GATEWAY,
          useClass: HttpSearchGateway,
        },
      ],
    });

    vm = TestBed.inject(InventorySearchVm);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  // Các test 17.2–17.4 đặt ở đây.
});
```

`provideHttpClient()` phải được đăng ký **trước `provideHttpClientTesting()`** để testing backend thay HTTP transport. Test này không cần gọi ra mạng thật.

### 17.2. Search B hủy HTTP A đang chờ

```ts
it('HTTP GET A cancelled khi query B đến', () => {
  vm.search('máy ảnh');

  const a = http.expectOne(request =>
    request.method === 'GET' &&
    request.url === '/api/inventory/search' &&
    request.params.get('q') === 'máy ảnh',
  );

  expect(a.cancelled).toBeFalse();

  vm.search('ống kính');

  expect(a.cancelled).toBeTrue();

  const b = http.expectOne(request =>
    request.method === 'GET' &&
    request.url === '/api/inventory/search' &&
    request.params.get('q') === 'ống kính',
  );

  b.flush([LENS_B]);

  expect(vm.state()).toEqual({
    tag: 'ready',
    query: 'ống kính',
    items: [LENS_B],
  });
});
```

Khác fake `ControlledSearchRequest`, `HttpTestingController` dùng một `TestRequest` từ Angular backend. Nó kiểm tra cả adapter URL/params. Không cố `a.flush(...)` sau khi `a.cancelled===true`; testing backend có thể không cho flush request đã bị hủy.

### 17.3. HTTP lỗi được ánh xạ thành failure, outer còn sống

```ts
it('HTTP 503 tạo failure, lần tìm sau vẫn mở GET', () => {
  vm.search('camera');

  const a = http.expectOne(request =>
    request.url === '/api/inventory/search' &&
    request.params.get('q') === 'camera',
  );

  a.flush(
    { message: 'temporary failure' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  expect(vm.state().tag).toBe('failure');

  vm.search('lens');

  const b = http.expectOne(request =>
    request.url === '/api/inventory/search' &&
    request.params.get('q') === 'lens',
  );

  b.flush([LENS_B]);

  expect(vm.state()).toEqual({
    tag: 'ready',
    query: 'lens',
    items: [LENS_B],
  });
});
```

Test này bổ sung một contract của adapter: backend trả HTTP 503 phải được truyền thành error notification, rồi ViewModel chuyển thành `failure`. Fake error test ở mục 11 chỉ kiểm tra việc **đã có error notification** thì ViewModel làm gì.

### 17.4. Reset không tạo request rỗng

```ts
it('reset hủy pending GET và không gửi query rỗng', () => {
  vm.search('camera');

  const request = http.expectOne(req =>
    req.url === '/api/inventory/search' &&
    req.params.get('q') === 'camera',
  );

  vm.reset();

  expect(request.cancelled).toBeTrue();
  expect(vm.state()).toEqual({ tag: 'idle' });

  http.expectNone(req =>
    req.url === '/api/inventory/search' &&
    req.params.get('q') === '',
  );
});
```

### 17.5. Hai tầng test bổ sung nhau

| Câu hỏi | Fake SearchGateway | HttpTestingController |
| --- | --- | --- |
| Signal chuyển idle → loading → ready? | Có, rất trực tiếp | Có |
| A và B có request riêng? | Có, qua `requests` | Có, qua request matcher |
| A bị unsubscribe khi B tới? | `status='cancelled'` | `TestRequest.cancelled` |
| HTTP URL/params đúng? | Không | Có |
| Interceptor/response transport hoạt động? | Không | Có nếu được đăng ký |
| Có gọi backend mạng thật? | Không | Không |
| Backend thực sự xử lý request thế nào? | Không | Không |
| Đơn giản nhất để test Promise? | Deferred fake khác | Không phù hợp trực tiếp |

**Chọn cấp thấp nhất có thể chứng minh yêu cầu**. Nếu chỉ cần Signal state khi source phát lỗi, không nhất thiết dựng HTTP testing backend. Nếu contract là query param `q` của adapter, fake port không đủ.

## 18. Test RxJS timing bằng `TestScheduler` khi cần

Một fake manual control không thay thế mọi bài toán về **thời gian ảo**, đặc biệt `debounceTime`, `delay`, `throttleTime` và thứ tự các inner theo scheduler. Khi câu hỏi trọng tâm là timing của RxJS, dùng `TestScheduler.run`.

### 18.1. Ví dụ kiểm tra latest-only và subscription window

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('switchMap unsub A khi B đến, chỉ phát B', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source$ = hot('a--b----|');

    const a$ = cold('----a|'); // A dự định next@4.
    const b$ = cold('--b|');   // B subscribe@3, next@5.

    const result$ = source$.pipe(
      switchMap(key => key === 'a' ? a$ : b$),
    );

    // Outer complete@8; inner B complete@6.
    expectObservable(result$).toBe('-----b--|');

    // A unsubscribe@3, chưa phát next.
    expectSubscriptions(a$.subscriptions).toBe('^--!');
    // B subscribe@3 và complete@6.
    expectSubscriptions(b$.subscriptions).toBe('---^--!');
  });
});
```

Marble test chứng minh **subscription semantics của `switchMap`**; fake port test còn chứng minh Signal ViewModel nhận đúng state. Chúng là hai cấp khác nhau, không phải duplication vô ích nếu từng cấp có contract riêng.

### 18.2. Kiểm thử debounce không cần ngủ thời gian thật

```ts
import { debounceTime } from 'rxjs';

it('debounceTime chỉ phát sau khoảng im lặng', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({ hot, expectObservable }) => {
    // a@0, b@2, c@6, source complete@11.
    const input$ = hot('a-b---c----|');

    const output$ = input$.pipe(debounceTime(3));

    // a bị b thay; b phát@5; c phát@9.
    expectObservable(output$).toBe('-----b---c-|');
  });
});
```

`TestScheduler` quản lý RxJS scheduling của test này. Nếu source chứa native Promise, Angular Signal effect scheduling hoặc browser APIs, chúng có thể cần một harness riêng. Không mặc định TestScheduler có thể thay TestBed đồng bộ hóa Angular.

### 18.3. Không trộn nhiều fake time sources nếu không cần thiết

Một test kết hợp `fakeAsync/tick`, `TestScheduler.run`, `fixture.whenStable` và real timers có thể khó lý giải thứ tự microtasks/render. Nên tách:

- Test operator thuần bằng `TestScheduler`.
- Test UI state bằng manual fake và đọc Signal.
- Test Promise bằng Deferred + `await task`.
- Test DOM bằng fixture/change detection.
- Test HTTP adapter bằng `HttpTestingController`.

Chọn một nguồn điều khiển thời gian chính cho mỗi assertion.

## 19. Kiểm thử nhiều scope và response sai phiên

Trong ví dụ đơn giản, `SearchGateway.search(query)` chỉ nhận từ khóa. Với sản phẩm nhiều workspace, **query** không đủ làm identity của request. Hai phiên đăng nhập khác nhau có thể cùng tìm `'camera'` nhưng không được chia sẻ dữ liệu trái quyền.

### 19.1. Mô hình key của truy vấn thực tế

```ts
export type ScopedSearchKey = Readonly<{
  workspaceId: string;
  query: string;
  generation: number;
}>;

export function sameSearchRequest(
  current: ScopedSearchKey,
  outcome: ScopedSearchKey,
): boolean {
  return current.workspaceId === outcome.workspaceId &&
    current.query === outcome.query &&
    current.generation === outcome.generation;
}
```

`generation` là số phiên/lượt yêu cầu ở **client owner**, không phải token cấp quyền và không thay phiên bản của backend. Nó giúp loại một outcome cũ ngay cả khi người dùng rời workspace W1 rồi quay lại W1 với cùng query.

### 19.2. Test hai request trùng key text nhưng khác generation

```ts
it('không coi cùng query là cùng phiên bất đồng bộ', () => {
  const current: ScopedSearchKey = {
    workspaceId: 'W1',
    query: 'camera',
    generation: 9,
  };

  const stale: ScopedSearchKey = {
    workspaceId: 'W1',
    query: 'camera',
    generation: 7,
  };

  expect(sameSearchRequest(current, stale)).toBeFalse();

  expect(sameSearchRequest(current, {
    ...current,
    generation: 9,
  })).toBeTrue();
});
```

Đây là unit test **guard thuần**, không phải test cancel. Khi dùng `switchMap`, nhiều stale emissions đã bị chặn bởi unsubscribe; khi dùng Promise hoặc action outcomes từ nguồn khác, guard là lớp bảo vệ bổ sung.

### 19.3. Cẩn thận với shared singleton fake và root service

Nếu test tạo `FakeSearchGateway` singleton và reuse giữa các test, request A của test trước có thể vẫn nằm trong `requests`. Assertion `fake.pending('camera')` lúc ấy có thể tìm thấy nhiều requests hoặc một request không thuộc ca hiện tại.

Giải pháp: tạo fake mới ở `beforeEach`, cung cấp qua TestBed, và để owner teardown sau từng test. Chỉ chia sẻ fake khi **chính hợp đồng** cần nhiều consumer dùng chung cùng nguồn, đồng thời test phải xác định rõ các subscription nào là chủ ý.

### 19.4. Cập nhật state không đồng nghĩa quyền dữ liệu hợp lệ

Nếu backend trả LIGHT-C của W2 cho query ở W1, ViewModel trong ví dụ này sẽ hiển thị nó vì source trả như vậy. Điều đó nêu rõ giới hạn: **fake giúp test mapping và concurrency, không tự xác nhận authorization**. Production cần backend kiểm tra quyền và adapter/feature guard scope; khi thêm `workspaceId` vào request, test cũng phải xác nhận không cho stale/cross-scope outcome ghi state.

## 20. Các kiểu fake và tình huống dương tính giả

### 20.1. Khi dùng stub tĩnh là đủ

Một unit test chỉ hỏi “derived count của ba items là bao nhiêu?” có thể dùng:

```ts
const source = signal<readonly InventoryItem[]>([
  CAMERA_A,
  LENS_B,
  LIGHT_C,
]);

const count = computed(() => source().length);

expect(count()).toBe(3);
```

Không cần tạo fake HTTP nếu chỉ test `computed` với input trực tiếp. **Tăng độ phức tạp của test double chỉ khi tính bất đồng bộ là một phần của contract.**

### 20.2. Khi cần controlled fake

Một query có thể bị thay bởi query mới khi request cũ đang pending. `of(...)` quá nhanh, và `timer(...)` nếu dùng real time có thể flaky. Một controlled fake giữ A pending theo ý test để quan sát state trước khi B đến.

### 20.3. Các anti-pattern quan trọng

| Anti-pattern | Vì sao test sai hoặc kém giá trị | Cách thay |
| --- | --- | --- |
| `setTimeout(300)` rồi assert | Không điều khiển response thực | `respond/fail` thủ công |
| Spy luôn trả `of(items)` | Không kiểm tra được loading/race | Fake giữ pending |
| Gán thẳng `state.set(ready)` trong test ViewModel | Bỏ qua pipeline/HTTP mapper | Inject fake rồi phát outcome |
| Một `Subject` chia sẻ cho mọi GET giả | Không phân biệt request A/B | Cold fake per subscription |
| Fake tạo request khi gọi method thay vì subscribe | Đếm cả Observable chưa được dùng | Ghi request trong `new Observable` subscribe function |
| Đánh dấu cancelled trong mọi teardown | Complete/error bị nhầm là cancel | Status machine cho fake |
| Fake vẫn cho phát sau `complete` | Sai Observable contract | Chặn `respond` sau terminal event |
| Test chỉ thấy B rồi kết luận A cancelled | Có thể chỉ lọc kết quả | Inspect unsubscribe/`cancelled` |
| Test chỉ thấy `cancelled` rồi kết luận server rollback | HTTP server có thể đã xử lý | Backend contract/reconciliation |
| Quên reset khi query rỗng | GET cũ có thể còn chạy | Cho reset đi qua `switchMap` |
| Dùng `requireSync` với nguồn chưa phát | `toSignal` vi phạm invariant | `initialValue`/state union |
| Dùng `BehaviorSubject([])` để giả HTTP loading | Fake phát success rỗng ngay, che loading | Cold controlled request |
| Dùng `ReplaySubject(1)` mà quên seed | Không có emission đồng bộ như tưởng | Test initial state rõ |
| Dùng writable Signal để log mọi click | Stabilization có thể gộp state updates | Command event stream |
| Dùng Promise resolve ngay trong test race | Không kiểm soát được thứ tự hai request | `Deferred<T>` riêng |
| Không guard lỗi Promise đến muộn | Failure A có thể ghi đè B | Guard ở cả success/catch |
| Không guard theo session/workspace | Response đúng query nhưng sai owner | Scope key + generation |
| Chia sẻ fake giữa các `it` | Test có dependency lẫn nhau | Tạo fake mới trong beforeEach |
| Không teardown TestBed/fixture | Pending request/leak sau test | Destroy owner đúng scope |
| Test chỉ assert giá trị Signal, bỏ DOM | UI template có thể binding sai | Component fixture test |
| Test chỉ assert DOM, bỏ network | Request thừa vẫn có thể chạy | Fake requests/HTTP controller |
| Dùng `fakeAsync` và real timers lẫn lộn | Lịch microtasks khó lặp lại | Chọn một time source |
| Cho rằng `HttpClient.get<T>` đã validate JSON | TypeScript generic không parse schema | Runtime boundary validation |

### 20.4. Câu hỏi đánh giá một fake

Một fake chất lượng không cần nhiều code tùy ý; nó cần mô phỏng đúng **hợp đồng quan sát**:

1. Observable là hot hay cold?
2. Khi nào source được subscribe?
3. Nó phát một hay nhiều `next`?
4. Có cần `complete`/`error` không?
5. Unsubscribe pending có dừng được emissions không?
6. Cùng query phát hai lần có tạo hai request độc lập không?
7. Fake có giúp kiểm tra đúng lifecycle owner không?
8. Response có scope/query key không?
9. Test có thể biết request đã bị cancel khác request thành công không?
10. Việc fake không mô phỏng được nằm ở cấp test nào khác?

## 21. Mở rộng sang NgRx SignalStore và facade

Ngữ nghĩa fake **không phụ thuộc** việc dùng plain Angular service, NgRx SignalStore hay một facade đọc Store. Bản chất là thay dependency tại biên bất đồng bộ và kiểm tra public read model.

### 21.1. Khi SignalStore dùng `rxMethod`

Một store có thể gọi `api.search(query)` bên trong `rxMethod`, cập nhật state bằng `patchState` và expose `withComputed` Signals. Vẫn inject `SEARCH_GATEWAY`, cung cấp `FakeSearchGateway` trong TestBed, gọi public `store.load('camera')` rồi giữ request pending trước khi `respond`.

Điều cần kiểm tra:

- `loading()` đã true trước response?
- Query mới có unsubscribe request cũ?
- `error()` không làm chết pipeline cho lần load sau?
- `entities()` chỉ phản ánh dữ liệu của request/key được chấp nhận?
- Store provider scope có khớp component/route/session lifecycle?

**Không cần** gọi trực tiếp `patchState(store,{items:[...]})` trong test orchestration nếu mục tiêu là kiểm chứng HTTP→state transitions. Cách đó bỏ qua chính nhánh code cần test.

### 21.2. Khi NgRx Effects xử lý HTTP, Signals chỉ đọc selector

Một component có thể đọc `store.selectSignal(selectItemsVm)`, còn request do NgRx Effect mở sau action `loadRequested`. Trong trường hợp đó:

- Unit test Effect inject fake API/`provideMockActions` và kiểm tra output action.
- Reducer test xác minh stale `requestId` bị từ chối.
- Selector/Signal test xác minh view model đọc đúng state.
- Component test xác minh template rendering.
- HTTP adapter test xác minh URL/params/interceptors khi cần.

**Một fake ở API port không thay thế tất cả tầng test.** Tách responsibilities cho phép lỗi phát sinh ở bước nào được xác định rõ.

### 21.3. Signals có thể chỉ là đầu ra, không phải nguồn tạo request

Đừng tạo một Angular `effect` trong component chỉ để lắng nghe `state()===loading` rồi gọi cùng một HTTP mà NgRx Effect hay `rxMethod` đã gọi. Hai owner sẽ nhân đôi request. Component nên phát **intent**, còn một owner quản lý side effects và cung cấp Signals đọc kết quả.

## 22. Bài thực hành: điều khiển kết quả, lỗi và vòng đời

Dùng các fixtures mục 3 và `InventorySearchVm`/`FakeSearchGateway` từ mục 5–6. Mỗi ca dưới đây có **TestBed mới**, không phụ thuộc kết quả ca khác.

### 22.1. Dữ kiện bài tập

| Kịch bản | Thao tác do test quyết định | Kết quả cần xác minh |
| --- | --- | --- |
| S0 | Khởi tạo ViewModel | `idle`, không có request |
| S1 | `search('máy ảnh')`, giữ pending | `loading('máy ảnh')`, count=0 |
| S2 | `respond([CAMERA_A])` | `ready`, items CAM-A, count=1 |
| S3 | `search('không có')`, `respond([])` | `ready` với mảng rỗng, không phải failure |
| S4 | `search('A')` pending, sau đó `search('B')` | A cancelled, B pending |
| S5 | B `respond([LENS_B])` rồi A cố `respond([CAMERA_A])` | Chỉ có dữ liệu B; A respond bị từ chối |
| S6 | `search('camera')` rồi `fail(Error('503'))` | `failure`, loading=false |
| S7 | Search lại cùng 'camera', `respond([CAMERA_A])` | `ready`, outer command stream còn sống |
| S8 | `search('camera')` pending rồi `reset()` | A cancelled, `idle`, không thêm GET |
| S9 | `search('camera')` pending, destroy component-scoped ViewModel | Request cancelled |
| S10 | Hai Deferred Promise A/B, resolve B trước A | Detail VM chỉ giữ dữ liệu B |
| S11 | Promise A pending, `reset()`, sau đó resolve A | Vẫn `idle` |
| S12 | Hai phiên cùng W1 + query nhưng generation khác | Outcome cũ bị guard |
| S13 | Host component: loading → fake success | DOM hiển thị đúng trạng thái và số lượng |

### 22.2. Nhiệm vụ thực hành

1. Định nghĩa `SearchGateway` và `SEARCH_GATEWAY` để production/test có thể hoán đổi.
2. Tạo `FakeSearchGateway` mới trong từng `beforeEach`; chỉ ghi một request khi Observable được subscribe.
3. Thiết kế `ControlledSearchRequest` phân biệt `pending`, `cancelled`, `completed`, `failed`.
4. Viết test S0/S1/S2, bảo đảm nhìn được `loading` **trước** khi fake trả data.
5. Viết test S3 để không nhầm mảng rỗng thành network error.
6. Viết test S4/S5, kiểm tra **cả unsubscribe A và state cuối B**.
7. Viết test S6/S7 chứng minh `catchError` không dừng outer pipeline.
8. Viết test S8, đảm bảo reset đi qua `switchMap` và không gửi request rỗng.
9. Viết test S9 với component-scoped provider; giải thích vì sao root provider có behavior khác.
10. Tạo `Deferred<InventoryItem>`, test S10/S11 bằng `await` mà không `setTimeout`.
11. Viết guard `sameSearchRequest` và test S12.
12. Dựng một host component đọc `vm.loading()`/`vm.count()` rồi test S13.
13. Viết thêm một test `HttpTestingController` xác minh URL query `q` và `TestRequest.cancelled`.
14. Giải thích tại sao test fake không chứng minh authorization/backend rollback.
15. So sánh `Subject` và `BehaviorSubject` khi sử dụng `toSignal(requireSync:true)`; nêu trường hợp nên dùng `initialValue`.

### 22.3. Gợi ý bộ test độc lập cho chuỗi S4/S5/S6/S7

```ts
it('tách cancellation, error và retry thành outcome rõ', () => {
  vm.search('A');
  const a = fake.pending('A');

  vm.search('B');
  const b = fake.pending('B');

  expect(a.status).toBe('cancelled');

  b.respond([LENS_B]);
  expect(vm.count()).toBe(1);

  // Test này chọn command mới để mở request lỗi
  // thay vì cố error một request đã complete.
  vm.search('C');
  const c = fake.pending('C');

  c.fail(new Error('503'));
  expect(vm.state().tag).toBe('failure');

  vm.search('C');
  const retry = fake.pending('C');
  retry.respond([CAMERA_A]);

  expect(vm.state()).toEqual({
    tag: 'ready',
    query: 'C',
    items: [CAMERA_A],
  });

  // Response A cũ bị fake từ chối sau cancellation.
  expect(a.respond([CAMERA_A])).toBeFalse();
});
```

**Lưu ý:** S4/S5 và S6/S7 là hai tình huống độc lập trong đề. Test ở trên cố ý ghép để minh họa lifecycle của **một owner duy nhất** trong một kịch bản tích hợp nhỏ, nhưng không thay các unit tests riêng cho từng failure mode.

### 22.4. Đáp án tự đối chiếu

- **S0:** `toSignal` subscribe outer nhưng chưa có command; `fake.requests=[]` và `state=idle`.
- **S1:** `concat(of(loading),...)` phát loading ngay; fake giữ GET pending theo lệnh test.
- **S2:** Fake `respond` tạo một next rồi complete; `toSignal` cập nhật `ready`; count=1.
- **S3:** Ready với items rỗng là success; failure chỉ đến từ error.
- **S4:** `switchMap` unsubscribe A khi B đến; A chuyển `cancelled` trước khi B trả.
- **S5:** B success; A đã cancel nên `respond` trả false, không được overwrite B.
- **S6:** `catchError` trong inner map lỗi thành failure, outer `commands$` vẫn sống.
- **S7:** Search lại cùng query là command mới; không có `distinctUntilChanged` trong ViewModel.
- **S8:** Empty command thay inner hiện hành bằng `of(IDLE)`; không mở GET rỗng.
- **S9:** Provider component-scoped bị destroy cùng fixture → `toSignal` cleanup. Root-scoped provider có thể sống lâu hơn fixture.
- **S10:** B resolve trước A; guard generation giữ B dù A hoàn tất sau.
- **S11:** Reset tăng generation, nên Promise A resolve không ghi vào state.
- **S12:** Cùng query/workspace nhưng khác generation phải bị từ chối; generation không phải authorization token.
- **S13:** Fake phát Signal state, sau `fixture.detectChanges()` DOM phản ánh đúng loading/success.

**Điều cần phân biệt khi chấm:** Một test chỉ thấy B trong UI **chưa chứng minh A từng được unsubscribe**. Cần trạng thái fake request hoặc `TestRequest.cancelled`. Ngược lại, test cancellation **không chứng minh backend đã ngừng xử lý request**.

## 23. Checklist trước khi chấp nhận bộ test Signals bất đồng bộ

- [ ] Đã xác định đúng async boundary: gateway, API adapter, store hoặc effect.
- [ ] Production logic không bị thay bằng lệnh gán trực tiếp state trong test.
- [ ] Fake mô phỏng đúng hot/cold và one-shot/streaming semantics.
- [ ] Với HTTP-like fake, request được ghi khi **subscribe**, không chỉ khi method được gọi.
- [ ] Fake có thể giữ request pending trước khi phát data.
- [ ] Có test `idle`, `loading`, `ready`, `failure` và empty success.
- [ ] Có test command B tới lúc A pending, phân biệt cancel với stale guard.
- [ ] Fake phân biệt completion/error/explicit unsubscribe, không gọi tất cả teardown là cancel.
- [ ] Có test retry sau error, outer stream không chết.
- [ ] Có test reset trong lúc request pending.
- [ ] Có test hai command cùng query nếu refresh trùng là hành vi cần hỗ trợ.
- [ ] `toSignal` được tạo trong injection context phù hợp, có initial value khi source không phát sync.
- [ ] Không dùng `requireSync` chỉ để tránh `undefined` với nguồn async.
- [ ] `computed` là derived data thuần; không giữ writable copies của state HTTP.
- [ ] Component fixture test kiểm tra DOM đọc Signal đúng và có change detection.
- [ ] Teardown test xác định rõ component/route/root owner.
- [ ] Promise fake dùng Deferred + `await`, không chờ timer thật.
- [ ] Promise success và error đều có generation/request key guard.
- [ ] Khi dùng `toObservable`, không giả định mọi `signal.set` là một event sẽ phát riêng.
- [ ] Có test HTTP adapter bằng `HttpTestingController` khi cần URL, params, status hoặc cancellation thực của Angular.
- [ ] `provideHttpClient` đứng trước `provideHttpClientTesting`.
- [ ] Không flush request đã cancelled để giả lập server response cũ.
- [ ] Với RxJS timing, dùng `TestScheduler` thay real delay khi phù hợp.
- [ ] Test mỗi kịch bản có fresh fake/TestBed; không phụ thuộc thứ tự các `it`.
- [ ] Scope user/workspace/session và data authorization vẫn được backend xác nhận.
- [ ] Không xem client unsubscribe POST là server rollback.
- [ ] Cảnh báo rõ giới hạn của fake và dành backend contract/integration tests cho điều fake không chứng minh.

## 24. Tóm tắt

| Nhu cầu | Double/công cụ | Bảo đảm có thể kiểm tra |
| --- | --- | --- |
| Test `computed` đơn giản | Writable `signal` | Derived value chính xác |
| Giữ một HTTP-like request pending | Controllable cold fake | Loading, next/error/complete/cancel |
| Nguồn event hot không có initial state | `Subject` | Event theo lệnh test |
| Nguồn state có current value ngay | `BehaviorSubject` | `toSignal(requireSync:true)` khi đúng contract |
| Promise không hủy được | `Deferred<T>` + generation guard | Outcome A muộn không ghi đè B |
| Test component hiển thị Signals | TestBed + fake provider | DOM phản ánh state theo timeline |
| Test HTTP params/cancellation | `HttpTestingController` | Adapter tạo đúng request, unsubscribe GET |
| Test RxJS scheduler/timing | `TestScheduler.run` | Frames và subscription lifetime |
| Test NgRx action/state | MockActions/reducer/selector tests | Outcome và guards đúng state |
| Test backend authorization/idempotency | Backend integration/contract test | Hành vi server có thẩm quyền |

**Ghi nhớ:** Một test Signals bất đồng bộ đáng tin cậy cần **kiểm soát nguồn**, không chỉ chờ một khoảng thời gian rồi nhìn giá trị cuối. Hãy inject fake ở async boundary; cho test tự mở request, giữ pending, phát response hoặc error, quan sát cancellation và phá vỡ thứ tự phản hồi theo chủ ý. Với `toSignal`, kiểm tra state trước/sau mỗi mốc; với Promise, dùng Deferred và generation guard; với Angular DOM và HTTP, dùng TestBed/`HttpTestingController` ở tầng tương ứng. Như vậy ta có thể chứng minh **đúng state, đúng request, đúng vòng đời** mà không nhầm cancellation phía client với xác nhận của backend.


