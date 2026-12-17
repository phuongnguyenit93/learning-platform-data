# Mô phỏng loader bị hủy, gặp lỗi và tải lại thành công trong kiểm thử resource

Một màn hình Angular có thể tải dữ liệu theo một Signal tham số: khi người dùng chọn bất động sản `p1`, loader bắt đầu; khi chuyển sang `p2` trước khi `p1` trả về, việc tải cũ không còn cần thiết; nếu `p2` gặp lỗi, người dùng bấm **Thử lại** và có thể nhận dữ liệu thành công. Ở giao diện, chuỗi này trông đơn giản. Trong kiểm thử, chúng ta cần chứng minh nhiều điều khác nhau: request cũ đã được báo hủy; kết quả cũ không ghi đè request mới; lỗi được phản ánh chính xác; lần tải lại thực sự tạo loader mới; và màn hình hiển thị đúng state.

Bài thuộc chương **Kiểm thử Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**. Chủ đề trực tiếp là **“Mô phỏng loader bị hủy, gặp lỗi và tải lại thành công trong kiểm thử resource”**. Bài dùng Angular Signals/`resource()`, `rxResource()`, RxJS và các công cụ kiểm thử của Angular để tổ chức state đồng bộ và bất đồng bộ, quan sát hủy đăng ký, xử lý lỗi và xác minh các chuyển đổi trạng thái.

Trọng tâm là **kịch bản test có thể điều khiển được** thay vì gọi API thật hoặc phụ thuộc `setTimeout` ngẫu nhiên. Ta tạo một fake loader trả về các Promise có thể resolve/reject thủ công, một fake không tuân thủ abort để kiểm thử race, và một số bài test với `HttpTestingController` khi dùng `rxResource`.

> **Phạm vi phiên bản:** Các ví dụ chính dùng API `resource({params,loader})`, `rxResource({params,stream})`, `ResourceRef.reload()` và status string `'idle'|'loading'|'reloading'|'resolved'|'error'|'local'` theo tài liệu Angular hiện đại. Angular các phiên bản cũ có khác biệt API và hành vi đọc `value()` khi lỗi; đặc biệt tài liệu Angular mới mô tả `value()` **có thể ném lỗi khi `status==='error'`**. Luôn bảo vệ bằng `hasValue()` hoặc kiểm tra `error()`; không viết test mặc định rằng `value()===undefined` sau lỗi trên mọi phiên bản.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt resource **đang có tham số**, **không có tham số**, **đang tải**, **tải lại**, **đã resolve**, **gặp lỗi** và **được đặt giá trị cục bộ**.
2. Giải thích `params` quyết định khi nào loader chạy, và vì sao trả `undefined` làm resource trở về `idle`.
3. Xây fake Promise loader với `Deferred` để chủ động hoàn tất hoặc gây lỗi từng lượt.
4. Ghi lại `AbortSignal` của từng lượt, kiểm tra `signal.aborted` và event `abort` khi params đổi.
5. Phân biệt **resource báo hủy**, **transport thực sự hỗ trợ abort**, **server đã dừng xử lý**.
6. Kiểm thử kết quả của loader cũ tới muộn không ghi đè giá trị mới, kể cả fake không tôn trọng abort.
7. Kiểm thử request mới gặp lỗi mà không cần tạo lại component hay resource.
8. Kiểm thử `reload()` sau lỗi: cùng params nhưng tạo loader mới và cuối cùng `resolved`.
9. Kiểm thử `reload()` sau khi đã resolved: giá trị cũ có thể tồn tại trong lúc `reloading`.
10. Kiểm thử `reload()` không được dùng để thay đổi params hoặc gọi lệnh ghi không idempotent.
11. Kiểm tra `hasValue()`, `error()`, `isLoading()` và `status()` ở từng checkpoint; không đọc `value()` mù quáng.
12. Kiểm thử `destroy()`/component teardown hủy công việc đang pending.
13. Dùng `TestBed.tick()` và `fixture.whenStable()` hợp lý mà không gây deadlock do Promise cố tình chưa resolve.
14. Xác minh `rxResource` unsubscribe Observable cũ và HTTP request thật bị hủy ở client.
15. Phân biệt Promise loader với RxJS stream, và trường hợp Observable complete mà chưa phát bất kỳ giá trị nào.
16. Thiết kế test bảng kịch bản và tránh phụ thuộc thứ tự chạy giữa các test.
17. Kiểm thử template OnPush hiển thị loading/error/ready mà không đọc resource value ở nhánh error.
18. Nhận diện giới hạn của test: hủy trên client không chứng minh backend rollback, và versioning giữa GET/PATCH cần bài toán riêng.

## 1. Đọc đúng hợp đồng của Angular Resource

`resource()` mô hình hóa một phụ thuộc bất đồng bộ như **tập Signals**. Nó quản lý trạng thái tải và cho phép template đọc data một cách reactive.

~~~ts
import { resource, signal } from '@angular/core';

interface Listing {
  readonly id: string;
  readonly title: string;
  readonly monthlyRentVnd: number;
}

const selectedId = signal<string | undefined>('p1');

const listing = resource({
  params: () => {
    const id = selectedId();
    return id ? { id } : undefined;
  },

  loader: async ({ params, abortSignal }): Promise<Listing> => {
    const response = await fetch(
      '/api/listings/' + encodeURIComponent(params.id),
      { signal: abortSignal },
    );

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return await response.json() as Listing;
  },
});
~~~

Đoạn này minh họa code **bên trong Angular injection context**, ví dụ field của component/service. Không gọi `resource()` tùy tiện trong một hàm JavaScript ngoài injection context mà không truyền injector thích hợp.

### 1.1. Vai trò của `params`

`params` là computation reactive. Khi `selectedId` đổi và Angular đồng bộ lại resource, computation trả giá trị mới, resource lập lịch chạy loader cho params mới. Nếu trả `undefined`, loader không chạy và trạng thái trở về `idle`.

### 1.2. Vai trò của `loader`

`loader` là hàm async, nhận `params`, `previous` và `abortSignal`. Promise resolve mang dữ liệu; reject báo lỗi. Lời gọi loader thuộc một **request generation** cụ thể — không phải tất cả các lần tải dùng một biến global `currentId`.

### 1.3. Vai trò của `AbortSignal`

Khi một request đang pending trở nên lỗi thời (chẳng hạn params đổi hoặc resource bị destroy), resource có thể báo abort cho loader cũ. Native `fetch` hỗ trợ `{signal:abortSignal}`. Fake Promise tự viết không tự dừng chỉ vì signal bị abort; test phải phân biệt **thông báo abort** với **hành động thực sự hủy công việc**.

### 1.4. Không tự quản một `loading` Signal thứ hai

`listing.status()` và `listing.isLoading()` đã biểu diễn loading. Tạo thêm `isLoading = signal(false)` rồi sửa trong `then/catch/finally` dễ gặp lỗi khi request A bị hủy nhưng request B vẫn pending: `finally` của A có thể đặt false, làm UI ẩn spinner của B.

## 2. Sơ đồ vòng đời cần kiểm thử

~~~mermaid
flowchart TD
    A["params = undefined"] --> I["idle"]
    B["params = p1"] --> L["loading p1"]
    L -->|resolve p1| R["resolved p1"]
    L -->|reject p1| E["error"]
    L -->|params -> p2| C["AbortSignal p1"]
    C --> L2["loading p2"]
    L2 -->|resolve p2| R2["resolved p2"]
    E -->|reload| RETRY["loader mới cùng params"]
    RETRY -->|resolve| R2
    R -->|reload| RL["reloading p1"]
    RL -->|resolve mới| RNEW["resolved dữ liệu mới"]
    L2 -->|params = undefined / destroy| I
~~~

Sơ đồ diễn đạt **ý nghĩa trạng thái**, không bảo đảm tất cả trạng thái trung gian đều quan sát được ở cùng tick trong mọi phiên bản Angular. Test nên có checkpoint sau khi Angular đồng bộ tác vụ reactive thay vì suy mỗi lần `set` lập tức khởi tạo request.

### 2.1. Bảng status hiện đại

| `status()` | Dữ liệu hiện hành | Có đang tải? | Cách UI nên diễn đạt |
| --- | --- | --- | --- |
| `'idle'` | Thường không có | Không | Chưa chọn mục/không có params |
| `'loading'` | Không có giá trị mới | Có | Đang tải ID mới |
| `'reloading'` | Có thể giữ giá trị cũ | Có | Đang làm mới; dữ liệu có thể cũ |
| `'resolved'` | Dữ liệu loader trả về | Không | Sẵn sàng |
| `'error'` | Không được đọc `value()` tùy tiện | Không | Lỗi, cho phép thử lại |
| `'local'` | Giá trị đặt bằng `set/update` | Không | Giá trị cục bộ được ghi |

`isLoading()` bao quát đang tải/tải lại; không thay thế `status()` nếu bạn cần phân biệt lần tải mới với reload.

### 2.2. `hasValue()` là bộ lọc an toàn

~~~ts
if (listing.hasValue()) {
  const item = listing.value();
  // Chỉ lúc này dùng item như dữ liệu hợp lệ.
} else if (listing.status() === 'error') {
  const error = listing.error();
  // Hiển thị lỗi; đừng gọi value() ở nhánh này.
}
~~~

Trên một số phiên bản, đọc `value()` khi resource lỗi sẽ ném exception. Vì vậy **test lỗi bằng `status/error/hasValue`**, không xác nhận bằng cách gọi `value()` rồi giả định nhận `undefined`.

### 2.3. `reload()` không có nghĩa đổi tham số

`reload()` yêu cầu chạy lại loader cho **tham số hiện hành**. Nếu `selectedId` là `undefined`, không có request hợp lệ để tải; API trả boolean cho biết reload có được khởi tạo hay không. Thay `selectedId` để tải resource khác; dùng `reload()` để refresh cùng resource.

### 2.4. Trạng thái sau reload có thể cần đồng bộ scheduler

Ngay khi gọi `reload()`, Angular có thể chỉ đánh dấu cần tải lại. Tài liệu API lưu ý resource chưa nhất thiết chuyển sang `reloading` cho đến khi request backend thực sự được khởi động. Trong test, dùng `TestBed.tick()` hoặc synchronization phù hợp trước khi assert trạng thái sau reload.

## 3. Ranh giới: kiểm tra hành vi gì ở tầng nào?

| Điều cần chứng minh | Công cụ phù hợp | Kết luận hợp lệ |
| --- | --- | --- |
| Params đổi khởi tạo loader mới | TestBed + fake gateway | Loader nhận ID mới |
| A bị báo abort | Ghi `AbortSignal` | Client gửi tín hiệu hủy |
| A ignore abort, trả muộn | Deferred Promise riêng A/B | Resource không áp dụng stale outcome |
| Loader reject | Deferred.reject | Resource vào error |
| Reload tạo lượt mới | `reload` + call counter | Cùng params, generation mới |
| Reload resolve | Deferred.resolve | Resource trở về resolved |
| UI không đọc error value | DOM/TestBed | Template không throw/render sai |
| Observable cũ bị unsubscribe | `rxResource` + custom Observable | Teardown callback được gọi |
| Angular HTTP canceled | HttpTestingController | HTTP request client bị unsubscribe |
| Backend đã rollback | Backend/contract test | **Không** chứng minh bởi client test |
| Component destroy | Fixture.destroy | Resource injector-owned được dọn |
| GET vs PATCH revision | Version/integration test | Không giải quyết chỉ bằng abort |

### 3.1. Vì sao không gọi API thật trong unit test?

Network thật tạo lỗi không xác định: thời gian phản hồi, tình trạng kết nối, auth, dữ liệu server, rate limits. Một test race cần cố ý “giữ A pending, khởi động B, trả A muộn”, điều khó điều khiển bằng API thật. Deferred Promise/HttpTestingController cho phép chọn **chính xác thứ tự**.

### 3.2. Test loader khác test UI

Unit/integration test Resource trả lời “Signal trạng thái gì, abort thế nào?”. DOM test còn phải trả lời “người dùng thấy loading/error/data gì?”. Nếu chỉ assert `resource.status()==='resolved'`, chưa chứng minh template `OnPush` thật sự render.

### 3.3. Không trộn `fakeAsync` và `async/await` vô kỷ luật

Nếu test cần điều khiển Promise bằng `await` và `whenStable`, ưu tiên test `async () => {...}` với controlled deferred. Nếu dùng `fakeAsync/tick` cho timer, nắm rõ yêu cầu Zone.js/test runner; Angular hiện đại có cấu hình Vitest/zoneless nơi `fakeAsync` không phù hợp. Bài sẽ dùng chủ yếu deferred + `TestBed.tick()`.

## 4. Dữ liệu giả định nhất quán

Ta dùng hai bất động sản minh họa:

~~~ts
export interface Listing {
  readonly id: string;
  readonly title: string;
  readonly monthlyRentVnd: number;
}

export const p1: Listing = {
  id: 'p1',
  title: 'Studio gần công viên',
  monthlyRentVnd: 8_500_000,
};

export const p2: Listing = {
  id: 'p2',
  title: 'Căn hộ một phòng ngủ',
  monthlyRentVnd: 11_000_000,
};

export const p1Updated: Listing = {
  ...p1,
  title: 'Studio mới sơn lại',
};
~~~

Giá thuê chỉ là **fixture thử nghiệm**, không phải báo giá thực tế. Các tests phải so ID/title với cùng dữ liệu này để thấy việc response A ghi đè B nếu có bug. Không chọn p1/p2 cùng title, vì test DOM sẽ không phát hiện stale data.

### 4.1. Kịch bản chính

~~~text
A: chọn p1 -> loader(p1) pending
B: chọn p2 -> loader(p1) nhận abort, loader(p2) pending
C: loader(p1) bị reject/resolve muộn -> không cập nhật p2
D: loader(p2) reject Error('temporary outage') -> resource error
E: bấm reload() trên p2 -> loader(p2) mới
F: loader p2 lần mới resolve -> resource resolved với p2
~~~

Chúng ta còn xét trường hợp **reload sau đã resolved**: p1 cũ có thể vẫn hiển thị trong trạng thái reloading, đến khi p1Updated hoàn tất.

### 4.2. Data rỗng không phải lỗi

Với resource tải *một* Listing, API báo không tìm thấy thường nên reject/HTTP 404, không trả object giả. Với resource tải *danh sách*, Promise resolve `[]` hợp lệ là `resolved`. Test không được xem `[]` như lỗi nếu hợp đồng trả dữ liệu cho phép danh sách trống.

## 5. Gateway tách transport khỏi Resource

Không để fake loader thực thi HTTP thật; thay gateway bằng test double qua DI token.

~~~ts
// listing.gateway.ts
import { InjectionToken, Injectable } from '@angular/core';

export interface ListingGateway {
  load(id: string, abortSignal: AbortSignal): Promise<Listing>;
}

export const LISTING_GATEWAY =
  new InjectionToken<ListingGateway>('LISTING_GATEWAY');

@Injectable({ providedIn: 'root' })
export class FetchListingGateway implements ListingGateway {
  async load(id: string, abortSignal: AbortSignal): Promise<Listing> {
    const response = await fetch(
      '/api/listings/' + encodeURIComponent(id),
      { signal: abortSignal },
    );

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return await response.json() as Listing;
  }
}
~~~

### 5.1. Tại sao token interface?

TypeScript interface không tồn tại khi chạy JavaScript nên Angular DI cần token hoặc class cụ thể. Trong test, `{provide:LISTING_GATEWAY,useValue:fake}` thay transport mà không sửa component.

### 5.2. Vì sao fake phải nhận `AbortSignal`?

Nếu giao diện chỉ có `load(id)`, resource không thể truyền tín hiệu hủy tới transport. Fake có thể cho thấy resource đã đổi params nhưng **không thể test abort propagation**. Tham số `abortSignal` làm trách nhiệm đó thành hợp đồng.

### 5.3. Loader chỉ đọc params đã được capture

~~~ts
loader: ({params, abortSignal}) =>
  this.gateway.load(params.id, abortSignal),
~~~

Không viết:

~~~ts
// Rủi ro: đọc selectedId() mutable khi callback chạy trễ.
loader: async ({abortSignal}) => {
  await delay();
  return this.gateway.load(this.selectedId()!, abortSignal);
},
~~~

Nếu params đổi trong lúc đang chờ, code xấu có thể gọi API cho ID B nhưng gán vào luồng của A. Luôn dựa vào `params` thuộc request generation mà Resource đã cung cấp.

## 6. Component host để test Resource trong injection context

~~~ts
// listing-resource-host.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  resource,
  signal,
} from '@angular/core';

import {
  LISTING_GATEWAY,
} from './listing.gateway';

@Component({
  selector: 'app-listing-resource-host',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      @switch (listing.status()) {
        @case ('idle') {
          <p data-testid="idle">Chưa chọn bất động sản.</p>
        }

        @case ('loading') {
          <p role="status">Đang tải...</p>
        }

        @case ('reloading') {
          <p role="status">Đang làm mới...</p>
          @if (listing.hasValue()) {
            <h2>{{ listing.value().title }}</h2>
          }
        }

        @case ('error') {
          <p role="alert">Tải thất bại.</p>
          <button type="button" (click)="retry()">
            Thử lại
          </button>
        }

        @case ('resolved') {
          @if (listing.hasValue()) {
            <h2>{{ listing.value().title }}</h2>
            <p>{{ listing.value().monthlyRentVnd }} VND/tháng</p>
          }
        }

        @case ('local') {
          @if (listing.hasValue()) {
            <h2>{{ listing.value().title }}</h2>
          }
        }
      }
    </section>
  `,
})
export class ListingResourceHost {
  private readonly gateway = inject(LISTING_GATEWAY);

  readonly selectedId = signal<string | undefined>('p1');

  readonly listing = resource({
    params: () => {
      const id = this.selectedId();
      return id ? { id } : undefined;
    },

    loader: ({params, abortSignal}) =>
      this.gateway.load(params.id, abortSignal),
  });

  select(id: string | undefined): void {
    this.selectedId.set(id);
  }

  retry(): boolean {
    return this.listing.reload();
  }
}
~~~

### 6.1. Một Signal input, một Resource owner

`selectedId` là nguồn tham số đồng bộ; `listing` nắm status/value/error của phép tải. Component không tạo `data` và `errorState` riêng rồi tự đồng bộ. Trong tests, chỉ cần điều khiển `selectedId` và kết quả gateway.

### 6.2. Tại sao template dùng `@switch`?

Template không đọc `listing.value()` khi resource ở trạng thái `error`. Với Angular mới, đọc value trong nhánh error có thể throw; nếu template luôn viết `{{listing.value()?.title}}` thì toán tử optional chaining không bắt được exception do **hàm value() ném**.

### 6.3. Không đăng ký loader ngoài injection context

`resource` được tạo trong field của component, thuộc lifecycle của injector/component. Đây là cách phù hợp để test destroy. Nếu tạo resource trong root service, hủy một component không tự hủy resource của root.

### 6.4. Vì sao không gọi `reload()` trong Angular `effect` quan sát `status`?

Ví dụ:

~~~ts
// Anti-pattern: feedback loop.
effect(() => {
  if (listing.status() === 'error') {
    listing.reload();
  }
});
~~~

Nếu server tiếp tục lỗi, logic có thể tạo chuỗi reload không giới hạn. Retry cần chính sách rõ (user click, bounded retry/backoff hoặc yêu cầu ứng dụng), và phải được test riêng.

## 7. Deferred Promise: điều khiển chính xác thời điểm hoàn tất

~~~ts
// deferred.ts (helper chỉ dùng trong test)
export class Deferred<T> {
  readonly promise: Promise<T>;

  resolve!: (value: T) => void;
  reject!: (reason: unknown) => void;

  constructor() {
    this.promise = new Promise<T>((resolve, reject) => {
      this.resolve = resolve;
      this.reject = reject;
    });
  }
}
~~~

### 7.1. Khi nào dùng `Deferred`?

~~~ts
const request = new Deferred<Listing>();

// Chưa có response:
expect(request.promise).toBeInstanceOf(Promise);

// Sau khi đã điều khiển các bước trong test:
request.resolve(p1);
~~~

Không cần `setTimeout` hoặc mock server chờ thật. Test có thể cố tình **giữ A pending** trong khi kích hoạt B, rồi quyết định A hay B hoàn tất trước.

### 7.2. Vì sao không `await deferred.promise` khi chưa resolve?

Một test như sau sẽ treo:

~~~ts
const deferred = new Deferred<Listing>();

// Sai: không có ai resolve/reject deferred.
await deferred.promise;
~~~

Tương tự, khi fixture đang theo dõi Resource pending, gọi `await fixture.whenStable()` ngay lúc đó **có thể chờ vô hạn**. Hãy dùng `TestBed.tick()` để khởi động/synchronize, assert pending bằng call count/status, rồi resolve hoặc reject fake trước khi chờ stability.

### 7.3. Mỗi lượt phải có Deferred riêng

Nếu cả A và B dùng **cùng Deferred**, khi resolve A bạn cũng resolve B và test không thể tạo race. Dùng một entry mới cho mỗi lần `load`, kể cả cùng ID khi `reload()`.

## 8. Fake gateway ghi lại lời gọi và tín hiệu abort

~~~ts
// controlled-listing.gateway.ts (test helper)
import {
  ListingGateway,
} from './listing.gateway';

export interface ControlledCall {
  readonly id: string;
  readonly signal: AbortSignal;
  readonly deferred: Deferred<Listing>;
  abortEvents: number;
}

export class ControlledListingGateway implements ListingGateway {
  readonly calls: ControlledCall[] = [];

  load(id: string, signal: AbortSignal): Promise<Listing> {
    const deferred = new Deferred<Listing>();

    const call: ControlledCall = {
      id,
      signal,
      deferred,
      abortEvents: 0,
    };

    signal.addEventListener(
      'abort',
      () => {
        call.abortEvents += 1;
      },
      { once: true },
    );

    this.calls.push(call);

    // Cố ý KHÔNG reject deferred khi abort.
    // Fake này kiểm thử race khi transport không tuân thủ hủy.
    return deferred.promise;
  }
}
~~~

### 8.1. Fake cố ý “không hợp tác” với abort

Khi `AbortSignal` báo abort, fake chỉ đếm event nhưng Promise vẫn pending. Nhờ đó test có thể cố ý `resolve(p1)` **sau khi A bị hủy** để xác minh Resource không commit kết quả lỗi thời. Trong transport thật với `fetch({signal})`, abort thường làm Promise reject `AbortError`.

### 8.2. Hai assertions khác nhau

~~~ts
expect(callA.signal.aborted).toBeTrue();
expect(callA.abortEvents).toBe(1);
~~~

- `signal.aborted===true` cho thấy signal đã chuyển trạng thái.
- `abortEvents===1` cho thấy listener trong fake đã quan sát event đúng một lần.

Cả hai **không** chứng minh server đã rollback hay một lệnh ghi POST đã bị hủy ở backend.

### 8.3. Nếu tín hiệu đã aborted trước khi listener đăng ký

Trong gateway production, nên kiểm tra `signal.aborted` khi bắt đầu và gắn listener an toàn; việc chỉ chờ event `abort` sau khi nó đã phát có thể bỏ sót. Trong fake, Resource thường đưa một signal active vào loader, nhưng test case riêng có thể mô phỏng pre-aborted signal để xác minh adapter.

### 8.4. Cẩn thận Promise bị bỏ mà chưa được settle

Một test kết thúc với nhiều fake Promises pending có thể để lại tasks/resource state khó chẩn đoán. Test nên **resolve/reject các deferred cần thiết rồi destroy fixture**, hoặc tạo helper cleanup có chủ đích. Với fake ignore-abort, một Promise cũ đã bị hủy không nhất thiết phải resolve nếu Resource đã ngừng chờ nó, nhưng tốt nhất vẫn settle để test có lifecycle minh bạch.


## 9. Cấu hình TestBed và quy tắc đồng bộ loader

Tạo test suite riêng cho component host. Dùng `ControlledListingGateway` như một provider thay cho gateway gọi `fetch`.

~~~ts
// listing-resource-host.component.spec.ts
import {
  ComponentFixture,
  TestBed,
} from '@angular/core/testing';

import {
  LISTING_GATEWAY,
} from './listing.gateway';
import {
  ListingResourceHost,
} from './listing-resource-host.component';
import {
  ControlledListingGateway,
} from './controlled-listing.gateway';

describe('ListingResourceHost — resource loader', () => {
  let gateway: ControlledListingGateway;
  let fixture: ComponentFixture<ListingResourceHost>;
  let host: ListingResourceHost;

  beforeEach(() => {
    gateway = new ControlledListingGateway();

    TestBed.configureTestingModule({
      imports: [ListingResourceHost],
      providers: [
        {
          provide: LISTING_GATEWAY,
          useValue: gateway,
        },
      ],
    });

    fixture = TestBed.createComponent(
      ListingResourceHost,
    );

    host = fixture.componentInstance;

    // Đồng bộ các công việc của Angular cần để khởi động
    // loader và render lần đầu; không chờ Promise chưa resolve.
    TestBed.tick();
  });

  afterEach(() => {
    // An toàn khi fixture đã bị destroy trong một test.
    fixture.destroy();
  });

  // Các it(...) bên dưới đặt trong describe này.
});
~~~

### 9.1. Tại sao `TestBed.tick()` mà không `await fixture.whenStable()` ngay?

Trong `beforeEach`, loader đầu tiên cho `p1` trả một Promise chưa settle. `whenStable()` có thể chờ tác vụ bất đồng bộ này, khiến test không đến được dòng `gateway.calls[0].deferred.resolve(...)`. `TestBed.tick()` (phương thức đồng bộ hóa Angular trong các phiên bản hiện đại) cho Angular cơ hội khởi động reactive work mà **không đợi kết quả network giả**.

### 9.2. `TestBed.tick()` khác `tick()` của `fakeAsync`

- `TestBed.tick()`: đồng bộ các công việc cần để model/view Angular cập nhật; dùng trong test bình thường.
- `tick(ms)` từ `@angular/core/testing`: giả lập thời gian bên trong `fakeAsync`, yêu cầu môi trường Zone.js thích hợp và không tương thích mọi runner như Vitest.

Hai phương thức tên gần giống nhưng không phải cùng API. Với Deferred Promise, không cần giả thời gian để test timeout/cancellation logic.

### 9.3. Nếu loader không khởi động ngay tại checkpoint

Tùy version, root/component scheduling có thể cần thêm một lượt microtask/synchronization. Khi đó chuyển setup thành helper async có chủ đích, ví dụ `await Promise.resolve(); TestBed.tick();`, rồi assert exact call count. **Không dùng `setTimeout(100)` để “chờ may mắn”**. Test runner/Angular version thật quyết định checkpoint nào phù hợp.

### 9.4. Setup mỗi test tạo instance mới

`gateway.calls` bắt đầu rỗng trước khi tạo fixture; `TestBed.tick()` làm loader p1 được khởi động một lần. Không dùng một fake singleton/một Deferred chung cho mọi tests, vì số lần gọi và abort flag của test trước sẽ ảnh hưởng test sau.

### 9.5. Helper đọc DOM

~~~ts
function textOf(
  fixture: ComponentFixture<ListingResourceHost>,
): string {
  return (
    fixture.nativeElement as HTMLElement
  ).textContent ?? '';
}
~~~

Helper này được đặt cạnh spec để kiểm tra user-visible behavior. Tuy nhiên, ngay sau khi `resource.status()` đổi, template `OnPush` có thể chưa render; phải đồng bộ Angular trước khi đọc DOM.

## 10. Test lượt tải đầu tiên: đang loading rồi resolved

Từ setup mục 9, Resource đã nhận `selectedId='p1'` và loader đầu tiên đang pending.

~~~ts
it('khởi động loader p1 và resolve dữ liệu', async () => {
  expect(gateway.calls.length).toBe(1);
  expect(gateway.calls[0].id).toBe('p1');

  expect(host.listing.status()).toBe('loading');
  expect(host.listing.isLoading()).toBeTrue();
  expect(host.listing.hasValue()).toBeFalse();

  const first = gateway.calls[0];

  first.deferred.resolve(p1);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');
  expect(host.listing.isLoading()).toBeFalse();
  expect(host.listing.hasValue()).toBeTrue();

  if (host.listing.hasValue()) {
    expect(host.listing.value()).toEqual(p1);
  }

  expect(textOf(fixture))
    .toContain('Studio gần công viên');
});
~~~

### 10.1. Vì sao phải assert loading trước khi resolve?

Nếu chỉ kiểm tra cuối cùng `resolved`, bạn có thể không phát hiện loader chạy hai lần hoặc UI không bao giờ hiển thị loading. Kiểm tra **trạng thái trung gian** làm test có giá trị hơn.

### 10.2. Vì sao không trả về `Promise.resolve(p1)` trong fake mặc định?

Promise resolve ngay khiến trạng thái loading tồn tại rất ngắn hoặc không quan sát được theo lịch test. Deferred giữ loader pending để test kiểm tra đúng loading trước rồi mới cho kết quả.

### 10.3. Kiểm tra value qua `hasValue()`

Khi resource đã resolved, `hasValue()===true` cho phép đọc `value()` an toàn. Trong TypeScript, guard còn giúp kiểm tra kiểu khi resource có kiểu `T | undefined`.

### 10.4. Không kết luận “API chỉ gọi một lần” bằng số lần DOM render

`gateway.calls.length===1` đo trực tiếp loader invocation. DOM có thể được cập nhật nhiều lần trong lifecycle mà vẫn chỉ có một loader; ngược lại, loader có thể được gọi nhiều lần nhưng DOM cuối vẫn hiển thị một title giống nhau.

## 11. Test đổi params: abort A và khởi động B

Đây là case cốt lõi của bài.

~~~ts
it('đổi p1 sang p2 báo abort A và chạy loader B', async () => {
  const first = gateway.calls[0];

  expect(first.id).toBe('p1');
  expect(first.signal.aborted).toBeFalse();

  host.select('p2');
  TestBed.tick();

  expect(gateway.calls.length).toBe(2);

  const second = gateway.calls[1];

  expect(first.signal.aborted).toBeTrue();
  expect(first.abortEvents).toBe(1);

  expect(second.id).toBe('p2');
  expect(second.signal.aborted).toBeFalse();

  expect(host.listing.status()).toBe('loading');
  expect(host.listing.hasValue()).toBeFalse();

  // Settle Promise A đã bị hủy để không để fake pending.
  first.deferred.resolve(p1);
  await Promise.resolve();
  TestBed.tick();

  expect(host.listing.status()).toBe('loading');

  // Sau đó hoàn tất loader B, rồi mới chờ fixture ổn định.
  second.deferred.resolve(p2);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');

  if (host.listing.hasValue()) {
    expect(host.listing.value()).toEqual(p2);
  }

  expect(host.listing.hasValue()).toBeTrue();
  if (host.listing.hasValue()) {
    expect(host.listing.value().id).toBe('p2');
  }
});
~~~

### 11.1. Hai mệnh đề độc lập

- `first.signal.aborted===true`: Angular đã báo hủy request generation A.
- `second.id==='p2'`: request generation B đã thực sự được khởi tạo.

Không chỉ kiểm tra mệnh đề đầu; có thể A bị hủy nhưng B **không bao giờ chạy** vì params undefined hoặc loader gặp lỗi trước khi khởi động.

### 11.2. Khi Promise A không tôn trọng abort

Fake A vẫn có thể resolve. Resource phải quản lý generation để kết quả A không trở thành dữ liệu hiển thị của B. Đó là **chính sách chấp nhận kết quả** ở tầng Resource, không phải minh chứng rằng mạng đã ngừng nhận dữ liệu.

### 11.3. Tại sao test so `id` của dữ liệu?

`p1.title` và `p2.title` phải khác nhau để test có thể phát hiện sai. So toàn `value()===p2` hoặc `value().id==='p2'` giúp chắc chắn response muộn không ghi lùi.

### 11.4. Thứ tự settle có thể đảo

Một test khác nên cố tình `first.deferred.resolve(p1)` **trong lúc B còn pending** để xác minh UI vẫn loading B, rồi mới resolve B. Case này quan trọng vì nếu luôn resolve B trước thì bug stale có thể khó thấy.

## 12. Race khó nhất: A resolve khi B còn pending

~~~ts
it('kết quả A muộn không kết thúc loading của B', async () => {
  const first = gateway.calls[0];

  host.select('p2');
  TestBed.tick();

  const second = gateway.calls[1];

  expect(second.id).toBe('p2');
  expect(first.signal.aborted).toBeTrue();

  // A đã obsolete nhưng fake cố tình vẫn trả.
  first.deferred.resolve(p1);

  // Cho handler Promise của A xử lý; không await whenStable
  // khi B vẫn là một loader pending.
  await Promise.resolve();
  TestBed.tick();

  expect(host.listing.status()).toBe('loading');
  expect(host.listing.isLoading()).toBeTrue();
  expect(host.listing.hasValue()).toBeFalse();

  // B mới là request được phép commit.
  second.deferred.resolve(p2);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');

  if (host.listing.hasValue()) {
    expect(host.listing.value()).toEqual(p2);
  }

  expect(textOf(fixture))
    .toContain('Căn hộ một phòng ngủ');
  expect(textOf(fixture))
    .not.toContain('Studio gần công viên');
});
~~~

### 12.1. Sai lầm dễ bỏ sót: dùng một boolean loading tự quản

~~~ts
// Anti-pattern: callbacks từ các request khác nhau
// ghi vào một boolean chung, không có correlation.
async function loadAny(id: string): Promise<void> {
  loading.set(true);

  try {
    data.set(await getData(id));
  } finally {
    loading.set(false);
  }
}
~~~

Nếu A bị hủy hoặc hoàn tất muộn trong lúc B đang pending, `finally` của A có thể tắt loading của B. Resource quản lý vòng đời/ownership theo request generation. Khi bạn cần trạng thái side effect bổ sung, cũng phải ràng buộc nó với đúng request ID.

### 12.2. Không cần `HttpTestingController` trong test Deferred Promise

Ta đang kiểm tra `resource` với async loader, không kiểm tra Angular `HttpClient`. `Deferred` cho phép kiểm tra race ngay cả khi transport **cố tình không hủy**. Muốn test request client thật sự bị hủy trong Angular HTTP, dùng `rxResource`/`httpResource` với HttpTestingController ở phần sau.

### 12.3. Bài test phải chỉ ra state hiện hành

Không đủ viết:

~~~ts
expect(first.signal.aborted).toBeTrue();
~~~

Hãy thêm `expect(host.listing.status()).toBe('loading')` khi B pending và xác minh `value().id==='p2'` khi B xong. Abort event không tự chứng minh correct state.

## 13. Race lỗi: A reject muộn không được báo lỗi cho B

Với fake ignore-abort, Promise A còn có thể reject sau khi B bắt đầu. Resource không nên lấy lỗi A làm lỗi của B.

~~~ts
it('lỗi của request đã abort không phá loading mới', async () => {
  const first = gateway.calls[0];

  host.select('p2');
  TestBed.tick();

  const second = gateway.calls[1];

  // Lỗi từ request p1 đã obsolete.
  first.deferred.reject(
    new Error('A timeout after cancellation'),
  );

  await Promise.resolve();
  TestBed.tick();

  expect(host.listing.status()).toBe('loading');
  expect(host.listing.error()).toBeUndefined();

  second.deferred.resolve(p2);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');
  expect(host.listing.error()).toBeUndefined();

  if (host.listing.hasValue()) {
    expect(host.listing.value()).toEqual(p2);
  }
});
~~~

### 13.1. Không biến AbortError thành lỗi người dùng

Khi một request A bị hủy vì B thay thế, đó thường là lifecycle bình thường. Hiển thị “Không thể tải dữ liệu” cho A sẽ gây thông báo lỗi sai. Với `resource`, kết quả/error của generation cũ cần bị cô lập khỏi generation mới; với code tự viết, cần guard request ID hoặc kiểm tra `signal.aborted`.

### 13.2. Lỗi hiện hành mới được hiển thị

Nếu **B** reject và B vẫn là params active, Resource phải báo error. Bài tiếp theo sẽ kiểm tra lỗi hiện hành, rồi `reload` cùng ID B.

### 13.3. Unhandled rejection trong fake test

Khi reject một Deferred, resource đã subscribe/await Promise qua loader trước khi test gọi `reject`. Không reject Promise **trước khi nó được trả từ loader**, vì rejection chưa được handle có thể làm fail runner bằng unhandled rejection. Tạo call, đồng bộ Angular, rồi mới reject.

## 14. Test lỗi hiện hành: status error, hasValue false

~~~ts
it('loader p1 lỗi và báo error thay vì ready', async () => {
  const first = gateway.calls[0];

  first.deferred.reject(
    new Error('temporary outage'),
  );

  await fixture.whenStable();

  expect(host.listing.status()).toBe('error');
  expect(host.listing.isLoading()).toBeFalse();
  expect(host.listing.hasValue()).toBeFalse();

  expect(host.listing.error()).toBeDefined();
  expect(host.listing.error()?.message)
    .toContain('temporary outage');

  expect(textOf(fixture))
    .toContain('Tải thất bại');

  expect(textOf(fixture))
    .not.toContain('Studio gần công viên');
});
~~~

### 14.1. Test lỗi không đọc `value()`

Trên Angular mới, `value()` ở status error **có thể throw**. Thay vì:

~~~ts
// Không an toàn theo mọi version.
expect(host.listing.value()).toBeUndefined();
~~~

dùng:

~~~ts
expect(host.listing.status()).toBe('error');
expect(host.listing.hasValue()).toBeFalse();
expect(host.listing.error()).toBeDefined();
~~~

### 14.2. Một response rỗng thành công là chuyện khác

Nếu gateway tải **danh sách** với type `Promise<readonly Listing[]>`, `resolve([])` là một lần resolve thành công và status `resolved`. Không tự gọi `reject` chỉ vì array dài 0.

### 14.3. Kiểm thử error message phải tránh quá ràng buộc transport

Trong fake, `new Error('temporary outage')` cho message cố định. Khi test với HTTP thật, `HttpErrorResponse` có message/version-specific shape; để test UI, tốt hơn assert category/error state và label thân thiện thay vì snapshot toàn stack.

### 14.4. Không log dữ liệu riêng tư từ Error

Lỗi `fetch` hoặc HTTP đôi khi chứa URL/query. UI và logger nên map lỗi sang category/message an toàn, tránh hiển thị token/PII. Bài test có thể khẳng định template dùng message tĩnh “Tải thất bại” thay vì in raw exception.

## 15. Test tải lại thành công ngay sau lỗi

Sau khi request hiện hành reject, người dùng bấm **Thử lại**. Ta không đổi `selectedId`; chỉ gọi `ResourceRef.reload()` và cấp kết quả cho loader mới.

~~~ts
it('error -> reload -> resolved với cùng ID', async () => {
  const first = gateway.calls[0];

  first.deferred.reject(
    new Error('temporarily unavailable'),
  );

  await fixture.whenStable();

  expect(host.listing.status()).toBe('error');
  expect(gateway.calls.length).toBe(1);

  const started = host.retry();
  expect(started).toBeTrue();

  // Reload được lên lịch; đồng bộ để loader mới chạy.
  TestBed.tick();

  expect(gateway.calls.length).toBe(2);

  const second = gateway.calls[1];

  expect(second.id).toBe('p1');
  expect(second).not.toBe(first);
  expect(second.signal).not.toBe(first.signal);

  expect(host.listing.isLoading()).toBeTrue();

  second.deferred.resolve(p1);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');
  expect(host.listing.isLoading()).toBeFalse();
  expect(host.listing.error()).toBeUndefined();
  expect(host.listing.hasValue()).toBeTrue();

  if (host.listing.hasValue()) {
    expect(host.listing.value()).toEqual(p1);
  }

  expect(textOf(fixture))
    .toContain('Studio gần công viên');
  expect(textOf(fixture))
    .not.toContain('Tải thất bại');
});
~~~

### 15.1. Vì sao phải assert `calls.length===2`?

Nếu chỉ kiểm tra cuối cùng đã resolved, code test có thể vô tình chuyển ID hoặc dựng resource khác thay vì thực sự `reload()` resource hiện hành. Số lần gọi loader và ID của call thứ hai chứng minh **cùng tham số, request generation mới**.

### 15.2. `reload()` trả boolean, không trả dữ liệu

`reload()` trả về việc reload có được khởi tạo, không phải `Promise<Listing>`. Không viết `const data = await resource.reload()`. Giá trị kết quả được quan sát từ `resource.value()/hasValue()/status()`.

### 15.3. Không assert quá sớm status cụ thể

Ngay sau `reload()`, status có thể chưa chuyển vì Angular chưa chạy backend request. Sau `TestBed.tick()`, `isLoading()` là checkpoint phù hợp; test cuối xác minh `resolved` và value chính xác. Nếu dự án dùng phiên bản Angular có status semantics khác, kiểm tra thông tin trong tài liệu của version đã pin.

### 15.4. Retry phải có điểm dừng

Bài test mô phỏng **một** lần reload khi user chủ động bấm nút. Nếu muốn tự retry, cần giới hạn số lần, backoff và cancellation theo params/destroy; không tạo vòng `effect(status==='error' -> reload)` tự phát.

## 16. Test reload sau khi đã resolved: dữ liệu cũ và mới

Khác với retry từ error, `reload` khi đã có giá trị có thể đi qua status `reloading` và giữ giá trị đã fetch trong lúc chờ dữ liệu mới.

~~~ts
it('resolved -> reloading giữ value cũ -> resolved mới', async () => {
  const first = gateway.calls[0];

  first.deferred.resolve(p1);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');

  expect(host.retry()).toBeTrue();
  TestBed.tick();

  expect(gateway.calls.length).toBe(2);
  expect(host.listing.status()).toBe('reloading');
  expect(host.listing.isLoading()).toBeTrue();

  // Tùy API/phiên bản, reloading cho đọc value trước.
  expect(host.listing.hasValue()).toBeTrue();

  if (host.listing.hasValue()) {
    expect(host.listing.value()).toEqual(p1);
  }

  const second = gateway.calls[1];

  expect(second.id).toBe('p1');

  second.deferred.resolve(p1Updated);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');

  if (host.listing.hasValue()) {
    expect(host.listing.value()).toEqual(p1Updated);
  }

  expect(textOf(fixture))
    .toContain('Studio mới sơn lại');
});
~~~

### 16.1. Đừng lẫn `loading` với `reloading`

- `loading` thường là request khi params đổi; data cũ không phải kết quả hợp lệ của params mới.
- `reloading` là nạp lại **cùng params**; trong API hiện đại, data đã resolve trước đó có thể còn trong `value()`.

UI có thể hiển thị item cũ kèm nhãn “Đang làm mới”; tránh báo “giá thuê mới nhất” khi dữ liệu vẫn là snapshot cũ.

### 16.2. Reload có thể giữ stale data, nhưng error vẫn cần guard

Trong nhánh `error`, không đọc `value()` mù quáng. Nếu lần reload mới bị lỗi, Resource có thể trở lại `error`; UI phải chuyển sang error và đưa ra khả năng thử lại, không nhầm với resolved.

### 16.3. Không dùng `set(p1Updated)` để giả vờ server vừa reload

`resource.value.set(...)` là thay đổi giá trị **cục bộ**, thường chuyển status sang `local`, không chạy loader/backend. Nếu test chỉ gọi `set` rồi assert title mới, nó không kiểm tra `reload`, Promise hay error recovery.
## 17. Test `params=undefined`: trở về idle, không gọi loader mới

Khi không có ID hợp lệ, component không nên tự gửi GET với ID rỗng hoặc `'undefined'`.

~~~ts
it('bỏ chọn item hủy request hiện tại và trở về idle', async () => {
  const first = gateway.calls[0];

  expect(first.id).toBe('p1');

  host.select(undefined);
  TestBed.tick();

  expect(first.signal.aborted).toBeTrue();
  expect(first.abortEvents).toBe(1);

  expect(gateway.calls.length).toBe(1);
  expect(host.listing.status()).toBe('idle');
  expect(host.listing.isLoading()).toBeFalse();
  expect(host.listing.hasValue()).toBeFalse();

  // Giả lập transport cũ vẫn trả sau khi bị abort.
  first.deferred.resolve(p1);
  await Promise.resolve();
  TestBed.tick();

  expect(host.listing.status()).toBe('idle');
  expect(host.listing.hasValue()).toBeFalse();
  expect(textOf(fixture))
    .toContain('Chưa chọn bất động sản');
});
~~~

### 17.1. Tại sao `undefined` khác một object chứa ID undefined?

~~~ts
// Đúng: không có params => idle.
params: () => selectedId() ?? undefined,
~~~

Cần cẩn thận với:

~~~ts
// Có object params, dù id bên trong undefined.
params: () => ({ id: selectedId() }),
~~~

Ở dạng thứ hai, params computation trả một **object đã được định nghĩa**, nên loader có thể vẫn chạy với `id===undefined`. Nếu muốn idle, hãy trả nguyên `undefined` ở cấp params.

### 17.2. Đừng lấy `''` làm URL hợp lệ

Nếu người dùng xóa lựa chọn, có thể dùng `null/undefined` trong state mô tả “không có resource”. Đừng gọi `encodeURIComponent('')` rồi GET `/api/listings/` như một chi tiết hợp lệ nếu API không định nghĩa điều đó.

### 17.3. Vì sao không cần `reload()` cho trạng thái idle?

`reload()` không phải lệnh mở resource mới. Phải chọn ID hợp lệ trước để params được thiết lập. API `reload()` có thể trả false nếu việc tải lại không cần thiết/không được hỗ trợ trong trạng thái hiện tại; không viết test buộc nó tạo request khi params undefined.

## 18. Test cùng params không tự chạy lại loader

Một Signal primitive dùng equality mặc định. Khi `selectedId` đang là `'p1'`, gọi `set('p1')` không tạo giá trị tham số mới.

~~~ts
it('set cùng ID không phát sinh loader thứ hai', async () => {
  const first = gateway.calls[0];

  host.select('p1');
  TestBed.tick();

  expect(gateway.calls.length).toBe(1);
  expect(first.signal.aborted).toBeFalse();

  first.deferred.resolve(p1);
  await fixture.whenStable();

  host.select('p1');
  TestBed.tick();

  expect(gateway.calls.length).toBe(1);
  expect(host.listing.status()).toBe('resolved');
});
~~~

### 18.1. `set(sameId)` khác `reload()`

- `selectedId.set('p1')` với cùng primitive value: không đổi dependency theo equality mặc định.
- `listing.reload()`: command chủ động tải lại resource p1 ngay cả khi ID không đổi.

Nếu muốn nút **Làm mới**, gọi `reload()`; không dựa vào `set` cùng value để ép fetch.

### 18.2. Tránh object params luôn tạo giá trị mới ở nơi không cần

`params:()=>({id:selectedId()})` tạo object khi computation chạy lại. Nếu tính toán khác làm nó chạy lại mà object luôn khác reference, có thể gây request thừa. Giữ dependencies tối thiểu hoặc dùng params primitive/object equality phù hợp với hợp đồng. Test phải xác minh *source events* và call count, không chỉ kết quả cuối.

### 18.3. Các thay đổi Signal trong cùng lượt có thể được gộp

~~~ts
host.select('p2');
host.select('p1');
TestBed.tick();
~~~

Nếu Resource chưa đồng bộ sau mỗi set, nó có thể chỉ quan sát giá trị cuối `p1` và không tạo một loader riêng cho `p2`. **Đừng test rằng mọi giá trị trung gian luôn dẫn đến loader invocation**. Để chắc chắn kiểm thử abort A→B, phải khởi động request A, rồi cập nhật B và đồng bộ Angular.

## 19. Hủy khi component bị destroy

Resource tạo trong component có lifetime gắn với injector của component. Hủy fixture khi loader đang pending phải gửi tín hiệu abort tới request đang hoạt động.

~~~ts
it('destroy component abort loader đang pending', () => {
  const first = gateway.calls[0];

  expect(first.signal.aborted).toBeFalse();
  expect(host.listing.status()).toBe('loading');

  fixture.destroy();

  expect(first.signal.aborted).toBeTrue();
  expect(first.abortEvents).toBe(1);

  // ResourceRef.destroy() và component destruction
  // đều là teardown; không cần gọi reload sau destroy.
});
~~~

### 19.1. Owner quyết định teardown

Nếu Resource được tạo trong service `providedIn:'root'`, hủy một component chỉ đọc Resource không tự hủy root service. Trong lab, Resource là field của component, nên `fixture.destroy()` kiểm tra đúng owner.

### 19.2. Không đọc DOM sau destroy

Sau `fixture.destroy()`, test không nên kỳ vọng DOM tiếp tục được cập nhật. Điều cần kiểm tra là teardown/abort. Nếu fake Promise vẫn resolve sau đó, Resource không được có consumer live trong fixture; không dùng DOM của fixture đã destroy để kết luận.

### 19.3. `ResourceRef.destroy()` là cleanup chủ động

Khi một instance Resource cần được dừng sớm mà owner chưa bị destroy, `listing.destroy()` báo hủy request pending và chuyển về `idle` theo API. Hãy dùng nó có chủ đích; một resource đã destroy không phải công cụ để retry, muốn tải lại có thể cần tạo một Resource mới trong owner thích hợp.

### 19.4. Ví dụ test destroy trực tiếp

~~~ts
it('resource.destroy() đưa pending resource về idle', () => {
  const first = gateway.calls[0];

  host.listing.destroy();
  TestBed.tick();

  expect(first.signal.aborted).toBeTrue();
  expect(host.listing.status()).toBe('idle');
  expect(host.listing.isLoading()).toBeFalse();
});
~~~

## 20. Fake loader có phản ứng hủy thật: reject `AbortError`

`ControlledListingGateway` cố tình ignore abort để kiểm tra stale result. Một test khác cần mô phỏng loader **phản ứng** với AbortSignal như `fetch`.

~~~ts
// abort-aware-listing.gateway.ts (test helper)
export class AbortAwareListingGateway
  extends ControlledListingGateway {

  override load(
    id: string,
    signal: AbortSignal,
  ): Promise<Listing> {
    const promise = super.load(id, signal);
    const call = this.calls[this.calls.length - 1];

    const rejectAsAborted = () => {
      const error = new Error('Aborted');
      error.name = 'AbortError';
      call.deferred.reject(error);
    };

    if (signal.aborted) {
      rejectAsAborted();
    } else {
      signal.addEventListener(
        'abort',
        rejectAsAborted,
        { once: true },
      );
    }

    return promise;
  }
}
~~~

### 20.1. Đăng ký fake bằng provider

~~~ts
const abortAware = new AbortAwareListingGateway();

TestBed.configureTestingModule({
  imports: [ListingResourceHost],
  providers: [
    {
      provide: LISTING_GATEWAY,
      useValue: abortAware,
    },
  ],
});
~~~

Dùng setup này **thay** controlled gateway trong một test suite riêng, không đăng ký cả hai provider rồi đoán cái nào thắng.

### 20.2. Test mong đợi khi A bị abort

~~~ts
it('AbortError của A không biến thành error state của B', async () => {
  const fixture = TestBed.createComponent(
    ListingResourceHost,
  );

  const host = fixture.componentInstance;

  TestBed.tick();

  const first = abortAware.calls[0];

  host.select('p2');
  TestBed.tick();

  const second = abortAware.calls[1];

  expect(first.signal.aborted).toBeTrue();
  expect(first.abortEvents).toBe(1);

  // Abort-aware gateway đã reject Promise A.
  await Promise.resolve();
  TestBed.tick();

  expect(host.listing.status()).toBe('loading');

  second.deferred.resolve(p2);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');
  fixture.destroy();
});
~~~

Đây là ví dụ test **trong suite khác** có `abortAware` đã khai báo ở setup của mục 20.1; không dán nguyên `it` này vào suite `beforeEach` của mục 9 rồi dùng nhầm fake `gateway`.

### 20.3. Tách nguyên nhân hủy khỏi lỗi mạng

`AbortError` phát sinh vì user đổi params/hủy owner không nên làm UI hiển thị “Mạng lỗi”. `Error('HTTP 503')` của **request hiện hành** phải được hiển thị như lỗi thật. Kiểm tra hai trường hợp tách riêng.

### 20.4. Promise cancel không phải cơ chế rollback

Reject Promise vì AbortSignal chỉ ngăn/đứt luồng dữ liệu client. Nếu công việc server đã thực hiện ghi hoặc gửi webhook, không có bảo đảm công việc được rollback. Resource phù hợp để đọc async data; side effect ghi cần policy idempotency/transaction khác.

## 21. Chuỗi tổng hợp: hủy A, B lỗi, retry B thành công

Đây là **bài kiểm thử đúng chủ đề nhất**: ba lượt loader nhưng chỉ hai params khác nhau.

~~~text
Lượt | Params | Điều khiển fake         | Status hợp lệ
-----+--------+-------------------------+------------------------
A    | p1     | pending -> aborted      | Không còn là current
B    | p2     | pending -> reject       | error
C    | p2     | reload -> resolve p2    | resolved
~~~

~~~ts
it('A abort -> B error -> reload B success', async () => {
  // GIVEN: A đang pending.
  const a = gateway.calls[0];

  expect(a.id).toBe('p1');
  expect(host.listing.status()).toBe('loading');

  // WHEN: chọn B.
  host.select('p2');
  TestBed.tick();

  const b = gateway.calls[1];

  expect(gateway.calls.length).toBe(2);
  expect(a.signal.aborted).toBeTrue();
  expect(a.abortEvents).toBe(1);
  expect(b.id).toBe('p2');

  // WHEN: một response A cũ vẫn tới; B chưa xong.
  a.deferred.resolve(p1);
  await Promise.resolve();
  TestBed.tick();

  expect(host.listing.status()).toBe('loading');
  expect(host.listing.hasValue()).toBeFalse();

  // WHEN: B gặp lỗi thật.
  b.deferred.reject(
    new Error('temporary network error'),
  );
  await fixture.whenStable();

  expect(host.listing.status()).toBe('error');
  expect(host.listing.isLoading()).toBeFalse();
  expect(host.listing.hasValue()).toBeFalse();
  expect(host.listing.error()).toBeDefined();

  expect(textOf(fixture)).toContain('Tải thất bại');

  // WHEN: user bấm Thử lại (không đổi ID).
  expect(host.retry()).toBeTrue();
  TestBed.tick();

  expect(gateway.calls.length).toBe(3);

  const c = gateway.calls[2];

  expect(c.id).toBe('p2');
  expect(c.signal.aborted).toBeFalse();
  expect(host.listing.isLoading()).toBeTrue();

  // THEN: lần tải lại thành công.
  c.deferred.resolve(p2);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');
  expect(host.listing.isLoading()).toBeFalse();
  expect(host.listing.error()).toBeUndefined();
  expect(host.listing.hasValue()).toBeTrue();

  if (host.listing.hasValue()) {
    expect(host.listing.value()).toEqual(p2);
  }

  expect(textOf(fixture))
    .toContain('Căn hộ một phòng ngủ');
  expect(textOf(fixture))
    .not.toContain('Studio gần công viên');
  expect(textOf(fixture))
    .not.toContain('Tải thất bại');
});
~~~

### 21.1. Tại sao không test chỉ `calls.length===3`?

Ba calls vẫn có thể cùng ID p1 do loader dùng một biến mutable hoặc reload dùng params lỗi thời. Test phải kiểm tra `[p1,p2,p2]`, abort A và value cuối p2.

### 21.2. Tại sao không giả lập lỗi A thay vì B?

Nếu A đã bị abort, lỗi A phải bị bỏ; nó không chứng minh UI có trạng thái error/Retry thực sự. Muốn kiểm tra **error → reload success**, phải làm **request hiện hành B** reject, rồi tạo loader C mới.

### 21.3. Các assertions giữ cùng một instance

Test không tạo lại fixture giữa lỗi B và reload C. Nếu tạo lại component, bạn đang kiểm tra initial loading của một Resource mới, không phải **tải lại một Resource đã vào error**.

### 21.4. Vì sao thứ tự cần chủ động?

Promise A phải được settle đúng lúc muốn kiểm tra stale behavior, Promise B phải reject đúng lúc muốn kiểm tra error, Promise C phải resolve đúng lúc muốn kiểm tra recovery. Dựa vào timer thật làm các nhánh khó lặp lại và test dễ flaky.

## 22. Test thao tác nút “Thử lại” trong DOM

Các test gọi `host.retry()` ở trên xác minh API-level. Nút Retry trong template còn cần một DOM test để chứng minh click thực sự gọi method.

~~~ts
it('click Retry sau lỗi tạo một loader mới', async () => {
  gateway.calls[0].deferred.reject(
    new Error('offline'),
  );

  await fixture.whenStable();

  const root = fixture.nativeElement as HTMLElement;
  const retryButton = root.querySelector(
    'button',
  ) as HTMLButtonElement | null;

  expect(retryButton).not.toBeNull();
  expect(root.textContent).toContain('Tải thất bại');

  retryButton!.click();
  TestBed.tick();

  expect(gateway.calls.length).toBe(2);
  expect(gateway.calls[1].id).toBe('p1');

  gateway.calls[1].deferred.resolve(p1Updated);
  await fixture.whenStable();

  expect(root.textContent)
    .toContain('Studio mới sơn lại');
});
~~~

### 22.1. Test DOM không cần HTTP thật

Fake gateway đủ để chứng minh từ event click đến Resource reload và template render. HTTP cancellation ở client sẽ được test riêng bằng `HttpTestingController`.

### 22.2. Không gọi `fixture.detectChanges()` chỉ để che lỗi notification

Một test luôn ép change detection sau mọi set có thể chỉ chứng minh “nếu bị ép render thì template hiển thị”. Với Signals/OnPush, `whenStable()` và lịch Angular tự nhiên giúp xác minh component phát notification đúng trong môi trường test đã cấu hình.

### 22.3. Khi DOM không còn nút Retry

Sau khi Resource resolved, template chuyển sang nhánh ready, nên nút Retry không còn xuất hiện trong demo. Sản phẩm thật có thể có nút “Làm mới” ở trạng thái resolved; khi đó dùng `reload()` và test `reloading` theo mục 16.

## 23. Test dạng bảng: checkpoints theo status và call count

Dùng một kịch bản có checkpoints xác định, thay vì test 30 cases chỉ assert trạng thái cuối:

| Checkpoint | `selectedId` | Tổng call | Call A aborted? | Status | Được đọc value? |
| --- | --- | --- | --- | --- | --- |
| Khởi tạo A pending | p1 | 1 | Không | loading | Không |
| Chọn B pending | p2 | 2 | Có | loading | Không |
| A trả muộn | p2 | 2 | Có | loading | Không |
| B reject | p2 | 2 | Có | error | Không |
| Reload C pending | p2 | 3 | Có | đang tải | Theo policy reload |
| C resolve | p2 | 3 | Có | resolved | Có, phải là p2 |
| Bỏ chọn ID | undefined | 3 | Có | idle | Không |

### 23.1. Không nhất thiết mọi trạng thái đều phát ra như event

Signals biểu diễn **trạng thái hiện hành**. Nếu thay nhiều params liên tiếp trước synchronization, Resource có thể chỉ quan sát giá trị cuối; table trên yêu cầu **synchronization ở các checkpoints** để tạo đúng ba loader calls.

### 23.2. Phân biệt resource status và network status

Resource status `'error'` không đồng nghĩa HTTP status=500; một lỗi parse, lỗi Promise hoặc timeout cũng có thể đưa resource vào error. Nếu cần phân biệt 404/500/network, adapter phải map exception thành domain error category có kiểm thử.

### 23.3. Kiểm tra error state bằng API an toàn

`status='error'` và `error()!==undefined` là những dấu mốc trực tiếp. Đừng dùng `value()` ở nhánh error chỉ để “chắc không có dữ liệu”; việc gọi đó có thể ném exception và làm test fail vì lý do khác.

## 24. Khi nào nên dùng `ResourceRef.set/update` trong test?

Resource có `value` writable hoặc methods `set/update` dành cho **giá trị local**. Điều này hữu ích để kiểm tra khả năng hiển thị local state, nhưng **không tương đương loader hoàn tất**.

~~~ts
it('set giá trị local không chạy lại loader', async () => {
  gateway.calls[0].deferred.resolve(p1);
  await fixture.whenStable();

  const previousCalls = gateway.calls.length;

  host.listing.set({
    ...p1,
    title: 'Tên tạm hiển thị',
  });

  TestBed.tick();

  expect(gateway.calls.length).toBe(previousCalls);
  expect(host.listing.status()).toBe('local');

  if (host.listing.hasValue()) {
    expect(host.listing.value().title)
      .toBe('Tên tạm hiển thị');
  }
});
~~~

### 24.1. Không lạm dụng local set để giả lập success

Một test dùng `listing.set(p1)` rồi assert `resolved` là sai: status có thể là `local`, và Promise loader không chạy. Nếu mục tiêu là kiểm thử **loader→resolved**, phải resolve Deferred.

### 24.2. Không tự “sửa lỗi” bằng `set`

Khi loader lỗi, code không nên tự `set({id:'p1',...})` để che tình trạng error nếu hợp đồng UI cần phân biệt thất bại. Có thể dùng fallback domain được xác định rõ, nhưng cần status/metadata diễn đạt “dữ liệu dự phòng” chứ không gọi thành công thật.

### 24.3. Local mutation với backend writes là bài toán khác

Nếu user thay đổi giá thuê hoặc ghi chú, `set/update` chỉ đổi client state. Backend chưa được xác nhận. Một ứng dụng cần optimistic update/rollback/versioning và test separate HTTP commands, không suy rằng Resource local set đã đồng bộ server.


## 25. Chuyển sang `rxResource`: từ Promise sang Observable

`resource()` nhận loader trả Promise; `rxResource()` nhận `stream` trả một **RxJS Observable**. Cả hai biểu diễn status/value/error qua Resource Signals, nhưng cơ chế hủy công việc có điểm khác nhau:

~~~mermaid
flowchart LR
  P["selectedId Signal"] --> R["Resource params"]
  R --> A["resource: Promise loader"]
  R --> B["rxResource: Observable stream"]
  A --> SIG["AbortSignal"]
  B --> SUB["Observable unsubscribe"]
  SIG --> API1["fetch({signal}) / fake Promise"]
  SUB --> API2["HttpClient / Observable teardown"]
  API1 --> V["Resource status/value/error"]
  API2 --> V
~~~

### 25.1. Hai nguồn hủy khác nhau

- `resource`: khi params thay đổi, resource báo abort; loader phải **truyền và xử lý `AbortSignal`** nếu muốn công việc bên dưới thật sự hủy.
- `rxResource`: khi params thay đổi, resource có thể **unsubscribe Observable cũ**; cleanup chạy từ `Subscription`/`finalize` hoặc teardown function của source.

Đừng test Promise abort bằng `subscription.closed` vì Promise không cung cấp RxJS Subscription; cũng đừng test Observable cancellation bằng `AbortSignal.aborted` nếu không có cơ chế mapping tương ứng.

### 25.2. Observable phải phát dữ liệu hoặc lỗi

Tài liệu Angular về `rxResource` lưu ý stream hoàn tất mà **chưa phát value hay error** không hợp lệ với contract của Resource; ở phiên bản hiện đại có diagnostic `NG0991`. Dữ liệu danh sách hợp lệ rỗng phải phát `[]` bằng `of([])` hoặc một HTTP response chứa `[]`, **không phải `EMPTY`**.

### 25.3. HTTP call khác Observable được tạo

`http.get(...)` trả cold Observable. Test `rxResource` phải xác minh **lượt subscribe** (thường khởi động request), không chỉ việc gọi factory `get`. Nếu Observable được share/multicast trước Resource, teardown của Resource có thể không đồng nghĩa upstream HTTP dừng, tùy cấu hình `shareReplay/refCount`.

## 26. Component host dùng `rxResource` và Angular HttpClient

Để xem HTTP cancellation thật ở phía client, ta tạo một component host thứ hai.

~~~ts
// listing-rx-resource-host.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  rxResource,
} from '@angular/core/rxjs-interop';

import { Listing } from './listing.models';

@Component({
  selector: 'app-listing-rx-resource-host',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      @if (listing.status() === 'error') {
        <p role="alert">Không tải được dữ liệu.</p>
      } @else if (listing.hasValue()) {
        <h2>{{ listing.value().title }}</h2>
      } @else if (listing.isLoading()) {
        <p role="status">Đang tải...</p>
      } @else {
        <p>Chưa có dữ liệu.</p>
      }
    </section>
  `,
})
export class ListingRxResourceHost {
  private readonly http = inject(HttpClient);

  readonly selectedId = signal<string | undefined>('p1');

  readonly listing = rxResource({
    params: () => {
      const id = this.selectedId();
      return id ? { id } : undefined;
    },

    stream: ({ params }) =>
      this.http.get<Listing>(
        '/api/listings/' + encodeURIComponent(params.id),
      ),
  });

  select(id: string | undefined): void {
    this.selectedId.set(id);
  }

  retry(): boolean {
    return this.listing.reload();
  }
}
~~~

### 26.1. Vì sao không gọi `subscribe()` bên trong `stream`?

~~~ts
// Sai mô hình:
stream: ({ params }) => {
  this.http.get('/api/listings/' + params.id)
    .subscribe(data => this.data.set(data));

  return EMPTY;
},
~~~

Ở đây `rxResource` không sở hữu subscription HTTP đã được tạo thủ công; nó cũng nhận `EMPTY` không phát dữ liệu. Cách đúng là **trả thẳng Observable** để Resource quản lý subscription theo params/lifecycle.

### 26.2. Không cần một Signal data thứ hai

`listing.value` là nguồn data của Resource. Dùng `data = signal(...)` rồi gán trong `tap` có thể khiến status và data mất đồng bộ, nhất là khi A bị cancel còn B đang tải.

### 26.3. Response type không xác thực JSON runtime

`HttpClient.get<Listing>` giúp TypeScript, nhưng không tự kiểm tra cấu trúc dữ liệu thực tế của server. Với API production, validation/decoding ở transport boundary có thể cần thiết; bài test tập trung vào Resource lifecycle và concurrency.

## 27. Test `rxResource` với `HttpTestingController`

Sử dụng provider theo đúng thứ tự: `provideHttpClient()` trước `provideHttpClientTesting()`.

~~~ts
// listing-rx-resource-host.component.spec.ts
import {
  provideHttpClient,
} from '@angular/common/http';

import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import {
  ComponentFixture,
  TestBed,
} from '@angular/core/testing';

import {
  ListingRxResourceHost,
} from './listing-rx-resource-host.component';

describe('ListingRxResourceHost', () => {
  let fixture: ComponentFixture<ListingRxResourceHost>;
  let host: ListingRxResourceHost;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ListingRxResourceHost],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    fixture = TestBed.createComponent(
      ListingRxResourceHost,
    );

    host = fixture.componentInstance;
    http = TestBed.inject(HttpTestingController);

    TestBed.tick();
  });

  afterEach(() => fixture.destroy());

  // it(...) ở các mục tiếp theo.
});
~~~

### 27.1. HTTP test xác minh thêm điều gì?

Với Promise fake, ta chỉ biết `AbortSignal` được phát. Với `HttpTestingController` và `rxResource`, ta biết Angular HTTP observable đã bị unsubscribe khi Resource bỏ request cũ.

### 27.2. Không dùng network thật

`provideHttpClientTesting()` chặn HTTP và cho phép test điều khiển `flush(...)`/response status. Không phụ thuộc backend, token, thời gian mạng hoặc dữ liệu live.

## 28. Test GET A bị hủy khi chọn B

~~~ts
it('rxResource unsubscribe HTTP A và chỉ nhận B', async () => {
  const requestA = http.expectOne(
    '/api/listings/p1',
  );

  expect(requestA.cancelled).toBeFalse();
  expect(host.listing.status()).toBe('loading');

  host.select('p2');
  TestBed.tick();

  expect(requestA.cancelled).toBeTrue();

  const requestB = http.expectOne(
    '/api/listings/p2',
  );

  requestB.flush(p2);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');
  expect(host.listing.isLoading()).toBeFalse();

  if (host.listing.hasValue()) {
    expect(host.listing.value()).toEqual(p2);
  }

  http.verify({
    ignoreCancelled: true,
  });
});
~~~

### 28.1. Hai assertions cancellation khác nhau

`requestA.cancelled===true` chứng minh Angular HttpClient request đã bị unsubscribe theo test backend. `resource.value().id==='p2'` chứng minh state còn hợp lệ. Phải kiểm tra cả hai nếu câu hỏi là “loader A đã bị hủy **và** B chiến thắng”.

### 28.2. Đừng flush request A sau khi đã bị cancel

Với HttpTestingController, một `TestRequest` đã bị cancel không phải response thông thường để flush tiếp; cố flush có thể báo lỗi từ test backend. Muốn kiểm tra **stale Promise bất chấp abort**, hãy dùng fake Deferred ở mục 12.

### 28.3. `http.verify({ignoreCancelled:true})` có mục đích gì?

Nó cho phép bỏ qua các request đã bị cancel khi xác minh không còn HTTP chưa được xử lý. Đừng dùng nó để che request lỗi không bị cancel; vẫn phải assert chính xác `requestA.cancelled` và matcher của request B.

### 28.4. Nếu không thấy request B

Có thể chưa đồng bộ Angular sau `selectedId.set('p2')` hoặc params computation đang trả `undefined`. Kiểm tra `TestBed.tick()`, ID thực sự và injection context trước khi đổ lỗi cho HttpClient.

## 29. `rxResource` lỗi HTTP rồi reload thành công

~~~ts
it('HTTP 503 -> error -> reload -> resolved', async () => {
  const first = http.expectOne('/api/listings/p1');

  first.flush(
    { message: 'Temporarily unavailable' },
    {
      status: 503,
      statusText: 'Service Unavailable',
    },
  );

  await fixture.whenStable();

  expect(host.listing.status()).toBe('error');
  expect(host.listing.hasValue()).toBeFalse();
  expect(host.listing.error()).toBeDefined();

  const initiated = host.retry();
  expect(initiated).toBeTrue();

  TestBed.tick();

  const second = http.expectOne('/api/listings/p1');

  second.flush(p1Updated);
  await fixture.whenStable();

  expect(host.listing.status()).toBe('resolved');
  expect(host.listing.error()).toBeUndefined();
  expect(host.listing.isLoading()).toBeFalse();

  if (host.listing.hasValue()) {
    expect(host.listing.value()).toEqual(p1Updated);
  }

  http.verify();
});
~~~

### 29.1. Test này là lỗi thật, không phải cancel

HTTP 503 trả lỗi cho **request đang hiện hành**. Resource phải chuyển error và có thể được reload. Đừng dùng request đã bị unsubscribe để mô phỏng 503, vì nó có thể không còn observer nhận lỗi.

### 29.2. Observable error là đường đi bình thường vào Resource error

Không bắt lỗi bằng `catchError(() => EMPTY)` nếu mục tiêu là để `rxResource` báo `error`; khi stream hoàn tất rỗng, contract Resource có thể báo vấn đề khác. Nếu muốn domain fallback hợp lệ, return `of(fallbackValue)` và ghi metadata “fallback” riêng để UI không hiểu nhầm server success.

### 29.3. Khi HTTP lỗi rồi, subscription cũ đã kết thúc

Reload tạo một Observable/HTTP subscription mới, không cần component mới. Test `expectOne('/api/listings/p1')` lần hai chứng minh request mới có cùng ID.

## 30. Test destroy của `rxResource`: HTTP pending bị unsubscribe

~~~ts
it('destroy fixture hủy HTTP đang pending', () => {
  const request = http.expectOne('/api/listings/p1');

  expect(request.cancelled).toBeFalse();

  fixture.destroy();

  expect(request.cancelled).toBeTrue();

  http.verify({
    ignoreCancelled: true,
  });
});
~~~

### 30.1. Owner resource phải đúng

Host tạo `rxResource` trực tiếp trong component, nên teardown khi fixture destroy là kỳ vọng phù hợp. Nếu resource ở singleton service root, hủy fixture này không tự giải phóng root service; kiểm tra provider/injector scope.

### 30.2. Test không chứng minh server rollback

`cancelled===true` chỉ là trạng thái request ở Angular testing backend. Server thật có thể đã nhận GET, thậm chí hoàn tất. Với POST/PATCH, càng không được xem unsubscribe là transaction rollback.

### 30.3. Nếu có nhiều người đọc một shared Observable

`shareReplay({refCount:false})` có thể giữ upstream sống ngay cả khi Resource unsubscribe downstream. Khi test “GET có dừng không”, kiểm tra chain chia sẻ và số upstream subscribers, không chỉ lifecycle Resource.

## 31. Test custom Observable teardown: không cần HTTP

Muốn biết *chính xác* lúc nào Resource unsubscribe một stream RxJS, ta dựng một source Observable có teardown callback.

~~~ts
// manual-rx-gateway.ts (chỉ dùng trong test)
import {
  Observable,
  Subscriber,
} from 'rxjs';

interface RxCall {
  readonly id: string;
  readonly subscriber: Subscriber<Listing>;
  teardowns: number;
}

export class ManualRxGateway {
  readonly calls: RxCall[] = [];

  load(id: string): Observable<Listing> {
    return new Observable<Listing>(subscriber => {
      const call: RxCall = {
        id,
        subscriber,
        teardowns: 0,
      };

      this.calls.push(call);

      return () => {
        call.teardowns += 1;
      };
    });
  }
}
~~~

Một host cho `ManualRxGateway`:

~~~ts
// manual-rx-host.component.ts
import {
  Component,
  InjectionToken,
  inject,
  signal,
} from '@angular/core';

import {
  rxResource,
} from '@angular/core/rxjs-interop';

export const MANUAL_RX_GATEWAY =
  new InjectionToken<ManualRxGateway>(
    'MANUAL_RX_GATEWAY',
  );

@Component({
  standalone: true,
  template: '',
})
export class ManualRxHost {
  private readonly api = inject(MANUAL_RX_GATEWAY);

  readonly id = signal('p1');

  readonly item = rxResource({
    params: () => ({ id: this.id() }),
    stream: ({ params }) => this.api.load(params.id),
  });
}
~~~

Test teardown:

~~~ts
it('rxResource gọi teardown của source cũ', async () => {
  const fake = new ManualRxGateway();

  TestBed.configureTestingModule({
    imports: [ManualRxHost],
    providers: [{
      provide: MANUAL_RX_GATEWAY,
      useValue: fake,
    }],
  });

  const fixture = TestBed.createComponent(ManualRxHost);
  const host = fixture.componentInstance;

  TestBed.tick();

  expect(fake.calls.length).toBe(1);
  expect(fake.calls[0].id).toBe('p1');

  host.id.set('p2');
  TestBed.tick();

  expect(fake.calls[0].teardowns).toBe(1);
  expect(fake.calls.length).toBe(2);
  expect(fake.calls[1].id).toBe('p2');

  fake.calls[1].subscriber.next(p2);
  fake.calls[1].subscriber.complete();

  await fixture.whenStable();

  expect(host.item.status()).toBe('resolved');

  if (host.item.hasValue()) {
    expect(host.item.value()).toEqual(p2);
  }

  expect(fake.calls[1].teardowns).toBe(1);

  fixture.destroy();
});
~~~

### 31.1. Vì sao `next` rồi `complete`?

Resource có dữ liệu hợp lệ khi Observable phát `next(p2)`. Khi complete, RxJS gọi teardown. Test không phụ thuộc vào luồng network/timer thật; nó kiểm tra chính việc Resource unsubscribe source A khi params đổi.

### 31.2. Observable cũ đã unsubscribe có còn gửi được next?

Một `Subscriber` đóng rồi có thể bỏ các `next` tiếp theo. Test có thể kiểm tra `fake.calls[0].subscriber.closed===true` sau params đổi, thay vì cố gửi event và dựa vào side effect không chắc chắn.

### 31.3. Teardown không nhất thiết chỉ xảy ra khi cancel

`teardown` cũng chạy khi Observable **complete hoặc error**, không chỉ khi downstream unsubscribe. Nếu cần biết lý do, thêm `tap({complete,error})` hoặc theo dõi trạng thái `subscriber.closed`/lifecycle trước khi teardown, đừng gắn mọi teardown nhãn “cancel”.

## 32. Observable complete mà chưa phát giá trị: lỗi contract cần phân biệt

Một `rxResource` phải nhận **value hoặc error** trước khi Observable complete, theo hướng dẫn hiện đại của Angular. Ví dụ:

~~~ts
import { EMPTY, of } from 'rxjs';

// Không phải empty listing success:
stream: () => EMPTY;

// Nếu danh sách hợp lệ rỗng:
stream: () => of([] as readonly Listing[]);
~~~

`EMPTY` phát completion nhưng không có dữ liệu; một số phiên bản Angular sẽ báo diagnostic `NG0991` cho trường hợp này. `of([])` phát mảng rỗng **như một value**, rồi complete.

### 32.1. Tại sao quan trọng khi test retry?

Nếu bạn dùng `catchError(() => EMPTY)` trong `stream`, HTTP lỗi có thể bị chuyển thành completion rỗng, không còn mang lỗi gốc; Resource có thể báo lỗi khác. Bạn sẽ tưởng reload từ error đang test HTTP failure trong khi test thực ra đang thử contract violation của Observable stream.

### 32.2. Cách kiểm tra trong unit test source

~~~ts
import { firstValueFrom, of } from 'rxjs';

it('stream rỗng hợp lệ vẫn phát một array', async () => {
  const value = await firstValueFrom(
    of([] as readonly Listing[]),
  );

  expect(value).toEqual([]);
});
~~~

Đây chỉ là test nguồn để minh họa `next([])`, không thay test `rxResource` thực tế. Khi cần xác minh status Resource, tạo `rxResource` với stream phát `[]` và assert `resolved`.

### 32.3. Không đánh đồng dữ liệu không tồn tại với lỗi nguồn

Một API danh sách có thể trả `[]` thành công; một API chi tiết p99 không tìm thấy có thể trả 404/error. Mapper cần dùng **contract của endpoint**, không dùng `catchError(()=>of([]))` chung cho mọi resource.

## 33. So sánh hai cách kiểm thử hủy

| Tiêu chí | `resource` + Promise | `rxResource` + Observable |
| --- | --- | --- |
| Test fake chính | Deferred Promise | Subject/custom Observable/HTTP testing |
| Dấu hủy trực tiếp | `AbortSignal.aborted` | Teardown/Subscription unsubscribe |
| Mô phỏng A không hợp tác hủy | Giữ Promise A pending rồi resolve | Có thể dùng source không đóng hoặc external callback |
| HTTP cancel ở client | `fetch(signal)` test adapter | `HttpTestingController` với HttpClient |
| Error giả | `deferred.reject(error)` | `subscriber.error(error)` hoặc HTTP 503 |
| Success giả | `deferred.resolve(value)` | `subscriber.next(value)`/`flush` |
| Reload sau lỗi | `ResourceRef.reload()` | `ResourceRef.reload()` |
| Error value guard | `hasValue()/error()` | `hasValue()/error()` |
| Resource owner teardown | `fixture.destroy()`/`destroy()` | `fixture.destroy()`/`destroy()` |
| Empty list success | `Promise.resolve([])` | `of([])`, không `EMPTY` |
| Loại test phù hợp | Promise loaders, native fetch | HttpClient, RxJS streams |

### 33.1. Không đồng nhất hai kiểu cancellation

Một loader Promise có thể nhận abort nhưng không hủy external work; resource vẫn phải bỏ stale outcome. Một Observable có thể unsubscribe mà external source không dừng nếu teardown được cài không đúng hoặc upstream share vẫn giữ nó. Vì vậy test **đúng owner và đúng ranh giới** quan trọng hơn tên API.

### 33.2. Khi nào dùng `httpResource`?

Angular còn có `httpResource` tích hợp với HTTP stack và trả Resource Signals, phù hợp các trường hợp request phản ứng theo params. Bài tập trung vào `resource` và `rxResource` để người học nắm rõ Promise/Observable lifecycle; nếu dùng `httpResource`, cần đọc API version tương ứng và dùng HTTP testing để xác minh request/cancellation tương tự.

### 33.3. Không test mọi thứ bằng một helper chung

Nếu bạn viết một abstraction chỉ có `isCancelled:boolean` cho cả Promise và Observable, nó có thể che mất khác biệt quan trọng: abort signal vs unsubscribe. Tốt hơn dùng hai nhóm helper và một bảng kỳ vọng chung.


## 34. Kiểm thử lỗi theo phân loại, không theo thông điệp thô

Một Resource có thể vào `error` vì nhiều nguyên nhân khác nhau:

| Nguyên nhân | Ví dụ | Nên test như thế nào? |
| --- | --- | --- |
| HTTP server error | 503 Service Unavailable | Fake HTTP trả status 503, assert Resource error |
| HTTP not found | 404 cho p99 | Theo contract, hiển thị not-found hoặc error |
| Network offline | fetch reject `TypeError` | Fake Promise reject, assert error/retry |
| Timeout có chính sách | AbortController timeout riêng | Test deadline và hủy theo owner |
| Parse/validation | JSON shape sai | Adapter reject lỗi domain đã chuẩn hóa |
| User đổi params | p1→p2 | A abort, **không** biến thành error của B |
| Resource destroy | Component rời route | Request pending abort/unsubscribe |
| Observable complete rỗng | `EMPTY` | Contract error/diagnostic, không phải ready [] |
| Lỗi do logging | `tap` ném exception | Phân biệt instrumentation với business failure |

### 34.1. Dùng domain category để ổn định UI

Một adapter có thể chuẩn hóa lỗi thành các category đã cho phép:

~~~ts
export type LoadFailure =
  | { readonly kind: 'not-found' }
  | { readonly kind: 'unavailable' }
  | { readonly kind: 'unknown' };

export class ListingLoadError extends Error {
  constructor(
    readonly category: LoadFailure['kind'],
  ) {
    super('Listing load failed');
  }
}
~~~

Resource có thể để nguyên Error cho test cơ bản, nhưng UI có thể dựa `error()` để map sang thông báo phù hợp. Không nên nối thẳng toàn bộ raw HTTP exception/URL vào template hoặc analytics.

### 34.2. Retry chỉ cho lỗi có ý nghĩa

HTTP 503/network transient có thể retry; 404 do ID không tồn tại có thể hiển thị not-found thay vì lặp vô hạn. Test nên theo policy đã chọn. Bài cơ bản cho phép nút Retry cho mọi error để làm rõ `reload()`, nhưng sản phẩm thực cần quy tắc nghiệp vụ.

### 34.3. Không tự động bắt mọi `AbortError` và trả dữ liệu giả

~~~ts
// Anti-pattern trong Promise loader:
loader: async ({ params, abortSignal }) => {
  try {
    return await api.load(params.id, abortSignal);
  } catch {
    return { id: params.id, title: 'Unknown' };
  }
},
~~~

Code này khiến Resource `resolved` dù có thể API đã lỗi. Nếu muốn fallback có chủ đích, type phải phản ánh `source:'fallback'` hoặc metadata tương đương, và test phải khẳng định UI không gọi đó là dữ liệu backend đã xác nhận.

## 35. Tránh test flaky do sai lịch bất đồng bộ

Đa số lỗi trong test Resource không xuất phát từ chính Resource, mà từ **test chưa tạo đúng tình huống**.

### 35.1. Phải tạo A pending trước khi thay sang B

~~~ts
// Dễ sai: chưa có checkpoint cho loader A.
host.select('p1');
host.select('p2');
TestBed.tick();

// Có thể chỉ thấy B, không thể chứng minh A bị abort.
~~~

Cách đúng trong lab:

~~~ts
TestBed.tick();
const a = gateway.calls[0];
expect(a.id).toBe('p1');

host.select('p2');
TestBed.tick();

expect(a.signal.aborted).toBeTrue();
expect(gateway.calls[1].id).toBe('p2');
~~~

### 35.2. Chỉ chờ stable sau khi current loader được settle

~~~ts
// Rủi ro treo test:
const pending = gateway.calls[0];
await fixture.whenStable(); // pending vẫn chưa resolve/reject!
pending.deferred.resolve(p1);
~~~

Đúng:

~~~ts
const pending = gateway.calls[0];
pending.deferred.resolve(p1);
await fixture.whenStable();
~~~

Khi kiểm tra trạng thái pending, dùng `TestBed.tick()`/microtask flush phù hợp; không đợi fixture hết pending rồi mới làm nó hoàn tất.

### 35.3. Test “trả A muộn” phải có hai Deferred riêng

Nếu fake dùng Promise singleton, `resolve(A)` cũng hoàn tất B; test vô tình không còn race. Quan sát `gateway.calls[0].deferred!==gateway.calls[1].deferred` khi cần chứng minh fake đúng.

### 35.4. Không cố đọc status ngay trong cùng câu lệnh set

~~~ts
host.select('p2');
expect(host.listing.status()).toBe('loading');
~~~

Có thể chưa đúng ở các version/scheduler khác. Đặt `TestBed.tick()` hoặc đồng bộ đúng runner trước assertion nếu status/loader được lên lịch.

### 35.5. Không trộn fake timers với một Promise có callback chưa có điều kiện kết thúc

`fakeAsync/tick` phù hợp cho `timer/debounceTime` nếu dùng Zone.js, nhưng không giải quyết Promise được tạo từ `new Promise(resolve=>{})` mà test chưa gọi `resolve`. Kể cả `tick(10_000)` không tự sinh HTTP response; fake phải cung cấp kết quả.

### 35.6. Không dựa vào `setTimeout(50)` để “đủ thời gian”

Trong CI chậm hoặc runner khác, 50 ms có thể không đủ; trên máy nhanh, nó là thời gian chờ thừa. Deferred và fake HTTP cho phép test có thứ tự rõ ràng, không cần thời gian ngoài đời.

### 35.7. Một test chỉ nên kiểm tra một policy chính

Test tổng hợp A abort → B error → C reload success rất hữu ích vì đúng đề bài. Nhưng khi test đó đỏ, các unit cases tách riêng abort/stale/error/reload giúp biết bước nào sai. Giữ **cả test nhỏ và test chuỗi**, không thay toàn bộ tests bằng một test dài duy nhất.

## 36. Reload và request identity: điều gì được giữ, điều gì thay?

Khi reload cùng params, resource có **generation mới** nhưng ID nghiệp vụ vẫn giữ nguyên.

~~~text
Before error:
  selectedId = p2
  load generation = B
  status = loading

After B error:
  selectedId = p2
  status = error

After reload:
  selectedId = p2      (không đổi)
  load generation = C  (mới)
  status = đang tải

After C resolve:
  selectedId = p2
  value.id = p2
  status = resolved
~~~

### 36.1. `reload()` không phải `set(sameValue)`

Nếu state `selectedId` là Signal primitive, set cùng value không làm params computation phát giá trị mới theo equality mặc định. `reload()` là một **command** khác ý nghĩa với việc đổi params, nên test count loaders tương ứng.

### 36.2. Một kết quả B cũ sau C bắt đầu

Có thể test một edge case khác: B đã bị supersede bằng C do reload khi B còn pending. Giữ fake B pending, gọi reload nếu API cho phép, đồng bộ để có C, rồi resolve B muộn. Kỳ vọng B không ghi đè C. Vì chính sách `reload()` khi đang loading có thể khác giữa các phiên bản, **chỉ viết test này sau khi chốt contract từ phiên bản dự án**; không giả định reload luôn khởi động một lượt song song.

### 36.3. Không hardcode `requestId` tự tạo vào status của Resource

Resource đã quản lý identity của generation bên trong. Thêm một `requestId` Signal ngoài có thể hữu ích cho logs/correlation nếu cần, nhưng không nên dùng nó để thay thế status/hủy của Resource một cách không nhất quán.

### 36.4. Correlation cho telemetry

Nếu cần log nhiều luồng trong sản phẩm, thêm trace context tại boundary:

~~~ts
// Minh họa metadata an toàn, không phải Resource API:
interface LoaderTrace {
  readonly ownerId: string;
  readonly listingId: string;
  readonly attempt: number;
  readonly phase: 'start' | 'abort' | 'error' | 'success';
}
~~~

Trace ID/request generation khác nhau giữa các lần reload, dù `listingId` giống nhau. Không log token, địa chỉ người dùng, nội dung private hoặc raw response chỉ để debug race.

## 37. Antipatterns cần nhận ra trong code và tests

| Anti-pattern | Hậu quả | Cách đúng |
| --- | --- | --- |
| Đọc `value()` trong error | Có thể throw | `hasValue()/error()/status()` |
| Template luôn render `value()?.title` | Optional chaining không bắt throw | Phân nhánh error trước |
| Dùng `Promise.resolve` mặc định | Không kiểm được loading/pending | Deferred |
| Dùng một Deferred cho A/B/C | Race test không có ý nghĩa | Một Deferred mỗi load |
| `await whenStable()` khi loader đang pending | Test treo | Settle current trước |
| `setTimeout` để chờ request | Flaky, chậm | TestBed synchronization |
| Không gọi `TestBed.tick()` khi cần | Loader chưa chạy lúc assert | Đồng bộ đúng scheduler |
| Đổi params hai lần trước checkpoint | Không tạo đủ requests | Tạo A trước, rồi B |
| Chỉ assert abort signal | Không biết B có thắng | Assert status/value/calls |
| Fake tự reject ngay khi abort trong mọi test | Không test được A ignore abort | Có fake hợp tác và không hợp tác |
| Gọi `reload()` nhưng tạo fixture mới | Không test recovery trên cùng Resource | Giữ instance, count calls |
| Dùng `set(value)` thay vì resolve loader | Status local, không test backend | Deferred.resolve/HttpTestingController |
| Đọc error message/stack từ HTTP raw | Quá phụ thuộc transport, rủi ro PII | Category hoặc message tĩnh |
| `catchError(()=>EMPTY)` cho rxResource | Complete không phát value | Propagate error hoặc `of(fallback)` có policy |
| `HttpClient.get(...).subscribe()` trong stream | Resource không quản teardown | Trả Observable |
| Đếm `next` mà không đếm subscribe | Không biết duplicate request | Log lifecycle của nguồn |
| Chỉ assert DOM title cuối | Có thể request A/B sai | Assert calls/cancel/status |
| Rời route rồi mong root service destroy | Sai owner lifetime | Đặt Resource ở scope phù hợp |
| Tự đặt loading=false trong A.finally | Có thể tắt spinner B | Dùng Resource status theo generation |
| Cho rằng cancel client = rollback server | Hiểu sai backend side effects | Contract/idempotency/versioning |
| Gọi `reload` trong `effect(status===error)` vô hạn | Request storm | Bounded retry/user action |
| Gộp HTTP error và success empty | UI nói “0 kết quả” khi lỗi | State error riêng |
| Mock Resource bằng object literal ở mọi integration test | Không kiểm lifecycle thật | Dùng Resource thật + fake loader |
| Dùng cùng fake singleton giữa tests | Count/error rò sang tests khác | Fresh TestBed fixture/fake |
| Assert hardcode thời gian thực | Chậm, flaky | Fake clock/Promise/HTTP |
| Dùng `shareReplay(refCount:false)` rồi tưởng upstream dừng | Request vẫn sống | Đo upstream subscriptions |
| Test GET cancel nhưng suy PATCH rollback | Mất dữ liệu/đối soát | Backend version/idempotency |
| Không dọn observers sau test | Leak, unhandled rejection | Destroy/settle/teardown |

### 37.1. Một test “xanh giả” rất điển hình

~~~ts
it('chỉ kiểm tra kết quả cuối, bỏ qua stale', async () => {
  const latest = new Deferred<Listing>();

  // Không giữ A pending hoặc mô phỏng abort.
  latest.resolve(p2);

  expect(await latest.promise).toEqual(p2);
});
~~~

Test này chỉ chứng minh JavaScript Promise resolve được p2, **không** chứng minh Resource hủy request cũ, bảo vệ stale outcome hay reload sau lỗi.

### 37.2. Một test khác chỉ kiểm tra error không đủ

~~~ts
const result = new Deferred<Listing>();
result.reject(new Error('offline'));
~~~

Không gắn Promise vào `resource.loader` thì bạn chỉ đang kiểm tra fake Promise, không kiểm tra Resource status. Test phải tạo component/resource, để loader nhận fake Promise, rồi reject và assert status/error/DOM.

## 38. Một ma trận test tối thiểu trước khi chấp nhận Resource

| Ca | Given | When | Then |
| --- | --- | --- | --- |
| Initial | Params p1 | Loader pending | 1 call p1; loading |
| Resolve | p1 pending | Resolve(p1) | resolved; value p1 |
| Abort | p1 pending | Params→p2 | A aborted; B start |
| Stale success | A aborted, B pending | A resolve | B vẫn loading |
| Stale error | A aborted, B pending | A reject | B không error |
| Error hiện hành | B pending | B reject | error, hasValue false |
| Retry | B error | reload() | C call cùng p2 |
| Recovery | C pending | C resolve | resolved p2 |
| Reload resolved | p1 resolved | reload() | reloading; giữ p1 |
| New value | p1 reloading | Resolve(updated) | resolved updated |
| Idle | p1 pending | Params undefined | A aborted; idle |
| Same params | p1 active | set('p1') | Không có call thừa |
| Destroy | p1 pending | fixture.destroy() | signal aborted |
| Rx cancel | HTTP p1 pending | Rx params p2 | requestA.cancelled |
| Rx error | HTTP 503 | flush error | Resource error |
| Rx recovery | HTTP error | reload + flush success | resolved |
| Rx teardown | Observable A | Params B | teardown(A) |
| Rx empty list | Stream `of([])` | Complete | resolved [] |
| OnPush DOM | error state | Click Retry | Data mới render |
| Local override | resolved p1 | resource.set(value) | local, không HTTP |
| Backend rollback | Client unsubscribe | — | Không test ở tầng client |

### 38.1. Ma trận cần exact resource owner

Nếu resource ở route-level service, fixture host có thể không sở hữu nó; test teardown phải destroy **đúng injector** hoặc gọi explicit `ResourceRef.destroy()`. Không chấp nhận test pass chỉ vì đã destroy một component không liên quan.

### 38.2. Bộ test rủi ro cao tối thiểu

Nếu thời gian hạn chế, ưu tiên: **A abort khi B đến**, **A trả muộn không ghi**, **B error**, **C reload success**, **fixture destroy hủy pending**, **rxResource HTTP canceled**. Đây là những transition dễ tạo bug người dùng nhìn thấy.

### 38.3. Khi mở rộng sang nhiều resources

Một danh sách có list resource và detail resource riêng; đổi detail ID không được vô tình abort list loader. Nếu hai requests thật sự độc lập, test nên giữ list A pending trong khi detail p1→p2 và xác minh chỉ detail A bị hủy — tương tự tư duy các bài RxJS/NgRx trước.

## 39. Phân biệt client cancellation với backend consistency

Resource giúp tổ chức **vòng đời đọc dữ liệu** và bỏ kết quả không còn liên quan. Nhưng giả sử user bấm nút “Lưu” thực hiện PATCH:

~~~text
t0: PATCH giá cũ được gửi
t1: user đổi trang, client unsubscribe/abort
t2: server có thể đã commit PATCH
t3: UI không còn observer đọc response
~~~

Từ client test chỉ có thể kết luận subscription bị hủy; **không thể kết luận server chưa ghi**. Với thao tác ghi quan trọng, thiết kế cần idempotency key, operation tracking, version/ETag hoặc confirmation từ server.

### 39.1. GET snapshot cũ vẫn có thể sai dù Resource quản hủy

~~~text
t0: GET p1 bắt đầu, server snapshot version 1
t1: PATCH p1 đổi dữ liệu thành version 2
t2: GET version 1 vẫn là request hiện hành và resolve
t3: Resource hiển thị version 1
~~~

Không có request mới nào để làm GET t0 bị obsolete, nên `AbortSignal` không tự giải quyết **revision conflict**. Giải pháp ở model/cache/versioning, không phải chỉ gọi `reload()` theo cảm tính.


### 39.2. Retry không đồng nghĩa idempotency

Với GET (an toàn theo contract), reload thường hợp lý. Với POST/PATCH có side effect, retry sau timeout có thể gửi lặp command đã được server xử lý. Cần xác nhận contract trước khi đưa lệnh ghi vào loader hoặc retry tự động.

### 39.3. Privacy trong tests/logs

Fixtures bài chỉ có ID/title/giá thuê minh họa. Đừng đưa tài khoản thật, địa chỉ nhà riêng, access token hoặc raw API response chứa dữ liệu người thuê vào snapshot test hay log. Với telemetry, log request ID, resource owner, operation stage và error category là đủ cho nhiều bài chẩn đoán.

## 40. Checklist review một bài test Resource

### 40.1. Setup và ownership

1. **Đã chốt phiên bản Angular dùng `resource/rxResource` chưa?**
2. **Component/service tạo Resource trong injection context hợp lệ không?**
3. **Gateway được inject bằng token/class có thể thay fake không?**
4. **Mỗi test có fake/fixture mới không?**
5. **Owner của Resource là component, feature hay root?**
6. **Destroy test có hủy đúng owner/injector không?**
7. **Initial params là giá trị cụ thể hay `undefined`?**
8. **Một lượt params phải thực sự khởi động trước khi test abort nó không?**

### 40.2. Loader invocation và cancellation

9. **Có assert call count và ID của từng loader không?**
10. **AbortSignal có được đưa qua adapter tới fetch/client không?**
11. **Có test `signal.aborted` khi A bị thay bằng B không?**
12. **Có test fake A ignore-abort vẫn không ghi đè B không?**
13. **Có test lỗi A cũ không phá error/loading của B không?**
14. **Có phân biệt abort signal với HTTP cancellation không?**
15. **Với rxResource, có assert teardown hoặc `TestRequest.cancelled` không?**
16. **Có tránh kết luận server rollback chỉ từ client abort không?**
17. **Có test params undefined trả Resource về idle không?**
18. **Có test set cùng ID không gửi loader thừa không?**

### 40.3. Error, reload và status

19. **Có test lỗi của request hiện hành không?**
20. **Có assert `status==='error'`, `error()`, `hasValue()` không?**
21. **Template có tránh gọi `value()` ở nhánh error không?**
22. **Có test reload cùng params tạo loader **mới** không?**
23. **Có test reload thành công thật bằng Deferred.resolve/HTTP flush không?**
24. **Có phân biệt `reloading` và `loading` khi đã có value cũ không?**
25. **Có kiểm tra error được clear sau success theo contract không?**
26. **Có tránh dùng `value.set` như shortcut thay cho loader success không?**
27. **Nếu retry tự động, có giới hạn số lần và backoff không?**
28. **Có phân biệt thành công rỗng với Observable complete mà không phát value không?**

### 40.4. Test scheduling và giới hạn

29. **Có dùng `TestBed.tick()` khi cần synchronization, không giả định sync tức thì không?**
30. **Có tránh `await whenStable()` khi current loader vẫn pending không?**
31. **Có dọn fake Pending Promises/fixtures sau test không?**
32. **Có tránh `setTimeout`/real network làm test flaky không?**
33. **Có phân biệt `TestBed.tick()` với `tick` trong `fakeAsync` không?**
34. **Có một test đầy đủ A abort → B error → C reload success không?**
35. **Có DOM test xác minh nút Retry và template OnPush không?**
36. **Có test HTTP cancellation khác test Promise signal abort không?**
37. **Có kiểm tra backend versioning riêng khi ứng dụng có PATCH không?**
38. **Có tránh log token, PII và raw response trong tests/telemetry không?**
39. **Có đặt expectation theo contract của phiên bản thay vì snapshot mọi trạng thái chuyển tiếp cực ngắn không?**
40. **Sau khi thay implementation, các tests còn đo *hành vi* chứ không chỉ chi tiết nội bộ không?**

### 40.5. Dấu hiệu test đạt mục tiêu

Một suite có chất lượng khi người đọc có thể trả lời trực tiếp:

- **A bị hủy ở tầng nào?** `AbortSignal`, RxJS teardown hay HttpClient?
- **B có bắt đầu không?** Số lượt loader/HTTP thực tế?
- **A trả muộn có bị bỏ không?** State hiện hành còn loading B?
- **Lỗi nào khiến UI vào error?** Lỗi của B, không phải lỗi của A đã obsolete?
- **Retry có đúng cùng params?** ID hiện hành vẫn là B, generation mới là C?
- **Sau Retry, data có thật sự cập nhật?** Giá trị/status/UI đúng?
- **Rời component có cleanup không?** Provider/owner nào sở hữu?
- **Có kết luận nào vượt quá client?** Server rollback, versioning, authorization không được suy ra từ test này?

## 41. Bài tập thực hành

Các bài dưới đây dùng dữ liệu `p1/p2/p1Updated` ở mục 4. Hãy làm bài trước, sau đó mở phần gợi ý. Mỗi bài phải ghi rõ **Given — When — Then**, đồng thời chỉ ra điều kiện để test không bị treo.

**Bài 1 — Initial pending.** Với `selectedId='p1'`, fake loader chưa resolve, hãy assert `calls.length`, `status`, `isLoading` và `hasValue`. Vì sao không gọi `whenStable()` ngay?

**Bài 2 — Resolve success.** Resolve Deferred p1 và chờ Angular ổn định. Kiểm tra `resolved`, `value().id` và text DOM.

**Bài 3 — Abort A.** Đang pending p1, đổi params sang p2. Viết assertions cho `first.signal.aborted`, số abort events, call count và ID thứ hai.

**Bài 4 — Stale success.** Sau B bắt đầu, cố tình resolve Promise A dù signal đã aborted. Trong khi B pending, expected status/value là gì?

**Bài 5 — Stale error.** Sau khi A bị abort, reject A bằng `Error('late timeout')`. Vì sao màn hình B không được hiển thị alert của A?

**Bài 6 — Error hiện hành.** Reject B bằng `Error('unavailable')`. Viết test chỉ dùng `status()`, `error()` và `hasValue()`, không gọi `value()`.

**Bài 7 — Reload sau error.** Đang error p2, bấm Retry. Expected call count/ID mới là gì? Vì sao set lại `selectedId='p2'` không đồng nghĩa reload?

**Bài 8 — Recovery.** Resolve lần Retry p2 và assert status/value/DOM. Kiểm tra alert lỗi biến mất.

**Bài 9 — Chuỗi đầy đủ.** Từ A pending: abort A → resolve A muộn → B reject → C reload p2 → C resolve. Viết test một fixture, không tạo lại Resource ở giữa.

**Bài 10 — Reload sau resolved.** Đã resolve p1, gọi reload rồi để lượt mới pending. Expected `status`, `isLoading` và `value()` của dữ liệu cũ theo Resource API hiện đại?

**Bài 11 — Params undefined.** Chọn `undefined` khi p1 đang loading. Expected abort event, number of calls, status và UI?

**Bài 12 — Params object sai.** Vì sao `params:()=>({id:selectedId()})` có thể gọi loader với `id===undefined`, còn `params:()=>selectedId() ? {id:selectedId()} : undefined` có thể đưa Resource về idle?

**Bài 13 — Cùng ID.** Gọi `selectedId.set('p1')` khi vẫn là p1. Resource có cần gọi loader lần hai không? Đâu là cách refresh đúng?

**Bài 14 — Destroy.** Hủy component khi Promise p1 đang pending. Test `signal.aborted` và giải thích vì sao không kiểm tra DOM sau destroy.

**Bài 15 — Fake tuân thủ abort.** Viết fake gateway reject bằng Error có `name='AbortError'` khi signal abort. Chứng minh lỗi A không trở thành error của B.

**Bài 16 — Test click Retry.** Sau lỗi, tìm button trong DOM và click. Kiểm tra loader count tăng và nội dung mới sau resolve.

**Bài 17 — rxResource HTTP cancel.** Dùng `HttpTestingController` tạo GET p1 pending, đổi p2; assert `requestA.cancelled===true` rồi flush p2.

**Bài 18 — rxResource error/reload.** HTTP p1 trả 503. Gọi `reload()`, dùng `expectOne` bắt GET p1 lần hai rồi flush dữ liệu thành công.

**Bài 19 — Observable teardown.** Tạo custom Observable có callback teardown. Khi params p1→p2, counter teardown của p1 phải là bao nhiêu?

**Bài 20 — EMPTY khác [].** Stream `EMPTY` và stream `of([])` khác nhau thế nào? Vì sao bài test danh sách rỗng không nên dùng `EMPTY`?

**Bài 21 — Loading flag thủ công.** Giả sử loader A và B đều gọi `finally(()=>loading.set(false))`. Chỉ ra race khi A hoàn tất trước B và cách tránh bằng Resource.

**Bài 22 — TestBed scheduling.** Giải thích khác biệt giữa `TestBed.tick()` và `fakeAsync/tick(ms)`. Khi nào cần `await fixture.whenStable()`?

**Bài 23 — Multiple params changes.** `selectedId.set('p2')` rồi `selectedId.set('p1')` trước synchronization. Có thể đảm bảo tạo hai loader mới không? Phải sửa test thế nào để thực sự kiểm tra abort?

**Bài 24 — Local set.** Đã resolved p1, gọi `listing.set(p1Updated)`. Status cuối có thể là gì, loader count có tăng không? Tại sao đây không phải test reload?

**Bài 25 — Abort vs server commit.** Nếu thay GET bằng PATCH, client cancel khi route đổi. Những thông tin nào cần lấy từ backend để biết công việc ghi có thực sự hoàn tất?

**Bài 26 — Error category.** 404 và 503 đều đưa Resource vào error. Tạo policy hiển thị not-found cho 404, Retry cho 503. Bạn sẽ test mapping đó ở đâu?

**Bài 27 — Stream chia sẻ.** Một Observable HTTP dùng `shareReplay({bufferSize:1,refCount:false})`. rxResource unsubscribe, upstream có chắc bị hủy không? Đặt trace ở đâu để biết?

**Bài 28 — Resource owner.** Tại sao destroy một component không hủy Resource được provide từ root service? Sửa provider/lifecycle hoặc test như thế nào?

**Bài 29 — Test matrix.** Đề xuất 10 testcases quan trọng nhất và gán từng test cho Promise fake, HttpTestingController hoặc component DOM.

**Bài 30 — Thiết kế Resource cho danh sách.** Đổi `Listing` thành `readonly Listing[]`. Hãy viết fake loader để `resolve([])` thành công, phân biệt với `reject(Error)` và xác minh `reload()` sau lỗi.

## 42. Gợi ý tự đối chiếu bài tập

<details>
<summary>Mở gợi ý sau khi đã tự làm</summary>

1. Một call p1, status loading, isLoading true, hasValue false. Chưa settle Promise thì chờ stable có thể treo.
2. `deferred.resolve(p1)` trước; `await fixture.whenStable()` sau; status resolved và title p1 hiển thị.
3. A.signal.aborted true, abortEvents 1, tổng 2 calls, call thứ hai id p2.
4. A đã obsolete nên B vẫn loading; không có value hợp lệ từ A; B chưa resolve.
5. Lỗi request cũ không còn quyền ảnh hưởng state của B. Test B vẫn loading và `error()===undefined`.
6. B reject → status error, hasValue false, error defined, isLoading false. Không đọc value khi error.
7. Từ hai calls A/B, reload tạo call thứ ba C với id p2. Set cùng primitive ID là no-op theo equality, còn reload là command.
8. C resolve p2 → resolved, hasValue true, error undefined, DOM chứa title p2 và không còn alert.
9. Giữ fixture/resource cũ xuyên suốt; A resolve bị bỏ; B reject để tạo error; C mới resolve.
10. `reloading`, `isLoading===true`, value cũ có thể còn hiển thị theo API hiện đại; sau reload success cập nhật value mới.
11. Abort p1, không tạo call thứ hai, idle và UI chưa chọn item. Không dùng GET '/undefined'.
12. Object luôn được xác định dù field undefined; Resource chỉ idle nếu **toàn params** là undefined.
13. Set cùng p1 không gọi loader mới; gọi `reload()` nếu cần Refresh cùng params.
14. Fixture destroy làm owner cleanup và abort pending. DOM không còn là view đang sống.
15. Fake lắng nghe AbortSignal rồi reject AbortError cho A; resource bỏ outcome A, B vẫn loading/resolved.
16. Error → DOM có nút Retry; click tạo call mới; resolve và chờ stable để kiểm tra title mới.
17. `TestRequest.cancelled===true` cho A, B flush(p2) → resolved p2; verify ignoreCancelled cho A nếu cần.
18. Flush 503 → error; reload → GET mới cùng URL; flush(p1Updated) → resolved.
19. Khi p1 bị unsubscribe, teardown p1 chạy đúng một lần; p2 có teardown khi complete/destroy.
20. `EMPTY` không phát giá trị, có thể vi phạm contract rxResource; `of([])` phát mảng rỗng thành công.
21. A.finally tắt loading dù B đang pending. Dùng resource generation/status hoặc guard request ID.
22. `TestBed.tick()` đồng bộ Angular; `fakeAsync/tick(ms)` giả thời gian trong Zone; `whenStable()` sau khi current work đã settle.
23. Có thể bị gộp thành giá trị cuối. Đặt TestBed.tick giữa A và B để chắc chắn hai generation được khởi động.
24. Status `local` và call count không tăng; không có loader/HTTP success.
25. Cần transaction status/server trace, read-back, version/idempotency key hoặc confirmation; client abort không chứng minh rollback.
26. Transport adapter map HttpErrorResponse thành domain categories, UI đọc category. Test adapter và UI tương ứng.
27. Không chắc: upstream có thể sống vì refCount false. Đặt trace trước và sau `shareReplay`.
28. Root provider sống lâu hơn component; dùng component/feature owner hoặc `ResourceRef.destroy()` đúng lúc, test đúng injector.
29. Ưu tiên initial, A abort, A stale resolve, A stale error, B error, C reload, resolved reloading, params idle, destroy, rxResource cancel/HTTP retry.
30. `Promise.resolve([])` → resolved với array rỗng; reject → error; reload tạo Promise mới rồi resolve list data đúng.

</details>

### 42.1. Cách tự kiểm điểm

Mỗi test nên viết theo mẫu:

~~~text
Given:
  Resource đang ở status nào?
  Có bao nhiêu loader calls?
  Request nào còn active?

When:
  Params đổi, Promise resolve/reject, reload hoặc destroy?

Then:
  Abort/unsubscribe của request nào?
  Request mới có được tạo không?
  Resource status/error/hasValue thế nào?
  UI hiển thị dữ liệu của request nào?
~~~

Nếu một câu hỏi không xác định được **request nào** đang được kiểm thử, hãy bổ sung call index/ID và checkpoint trước khi hoàn tất fake.

## 43. Tài liệu tham khảo và lưu ý phiên bản

- [Angular – Async reactivity with resources](https://angular.dev/guide/signals/resource): `resource`, `params`, `loader`, `abortSignal`, `reload` và status.
- [Angular – ResourceRef API](https://angular.dev/api/core/ResourceRef): `reload()`, `destroy()`, `set/update`, `hasValue` và các Signals.
- [Angular – ResourceStatus API](https://angular.dev/api/core/ResourceStatus): `idle/loading/reloading/resolved/error/local` và quy tắc đọc value.
- [Angular – Resource API](https://angular.dev/api/core/Resource): `value`, `status`, `error`, `isLoading` và `hasValue`.
- [Angular – RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `rxResource` và contract Observable.
- [Angular – rxResource API](https://angular.dev/api/core/rxjs-interop/rxResource): stream-based Resource.
- [Angular – HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `TestRequest.cancelled` và `flush`.
- [Angular – TestBed API](https://angular.dev/api/core/testing/TestBed): `TestBed.tick()` và test synchronization.
- [Angular – Component testing scenarios](https://angular.dev/guide/testing/components-scenarios): `fixture.whenStable()` và DOM assertions.
- [RxJS API](https://rxjs.dev/api): `Observable`, `of`, `EMPTY` và unsubscribe.
- [MDN – AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal): `aborted`, `abort` và chuẩn truyền tín hiệu hủy.
- [MDN – Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): `fetch(url,{signal})` và xử lý HTTP response.

### 43.1. Quan trọng: Angular Resource thay đổi giữa các major versions

Các bản Angular đời trước từng mô tả resource status với kiểu khác hoặc có quy tắc khác khi đọc `value()` trong error. Bài dùng status strings và hướng dẫn hiện đại. Khi chạy tại dự án cần:

1. Xác minh `@angular/core` và `@angular/core/rxjs-interop` cùng major version.
2. Đối chiếu Resource API của đúng version với snippet.
3. Đảm bảo test runner hỗ trợ `TestBed.tick()`/`fixture.whenStable()`.
4. Không dùng `fakeAsync` ở môi trường không hỗ trợ Zone.js/Vitest nếu runner không tương thích.
5. Chỉ assert trạng thái trung gian sau synchronization hợp lệ, tránh kết luận từ lịch thay đổi.
6. Nếu API error đọc `value()` có semantics khác, giữ test theo `hasValue/error/status` để an toàn, không phụ thuộc chi tiết không cần thiết.

### 43.2. Phân biệt unit test giả lập với build/QA chuyên môn

Code được viết để minh họa đúng nguyên lý và cung cấp mẫu test có thể ghép vào ứng dụng, nhưng các file ví dụ không phải bộ test đã được thực thi trong repository. Để chạy thực tế, cần tạo các file test/helpers như được mô tả, ghép imports và providers theo phiên bản đã cài. Quy trình hiện tại chỉ viết nội dung; build, Content QA và refactor học thuật thuộc giai đoạn tiếp theo.

### 43.3. An toàn khi dùng dữ liệu thật

Không cần user/account production để kiểm tra cancellation/error/reload. Dùng fixture p1/p2 giả, fake transport và HTTP test backend. Nếu lưu telemetry lỗi thực tế, chỉ ghi metadata được phép và không ghi URL/raw payload chứa thông tin người thuê.

## 44. Tổng kết

- **Resource là state machine bất đồng bộ có owner**, không chỉ là một Promise trả giá trị.
- **Kiểm thử theo checkpoint**: request nào đang pending, params nào active, trạng thái nào được hiển thị.
- **`Deferred` tạo race deterministic**: giữ A pending, chuyển B, trả A muộn để chứng minh stale outcome bị bỏ.
- **`AbortSignal` là dấu hủy cho Promise loader**, nhưng fake/transport phải có cơ chế phản ứng với signal nếu muốn công việc dưới nó dừng.
- **Lỗi request cũ không được trở thành lỗi của request mới**. Phân biệt A obsolete và B active.
- **`reload()` tạo lượt tải mới trên cùng params**, khác với set cùng giá trị Signal hoặc `ResourceRef.set()` cục bộ.
- **Test chuỗi hủy → lỗi → tải lại thành công phải giữ cùng Resource instance**, đồng thời assert call IDs, status, error, value và DOM.
- **Đọc `value()` an toàn**: dùng `hasValue()` hoặc status guard; đừng giả định value trả undefined trong error ở mọi phiên bản.
- **Reload sau resolved có thể giữ giá trị cũ trong lúc reloading**, cần thể hiện rõ đó là dữ liệu cũ nếu UI hiển thị.
- **Hủy owner phải được test** bằng `fixture.destroy()`/`resource.destroy()`, với scope injector đúng.
- **`rxResource` khác Promise Resource ở cancellation boundary**: subscription teardown thay vì chỉ AbortSignal; dùng `HttpTestingController` để xác minh HTTP client hủy.
- **`EMPTY` không phải thành công với danh sách rỗng**. Observable phải phát `[]` hoặc lỗi theo contract; tránh nuốt lỗi thành completion rỗng.
- **Không dùng test API Resource để chứng minh server rollback**, backend idempotency hay consistency giữa GET và PATCH.
- **Giữ test deterministic** bằng fake gateway/HTTP, scheduler phù hợp, không chờ Promise chưa settle và không dựa vào timer thật.
- **Một test hoàn chỉnh kiểm tra cả nguyên nhân lẫn kết quả**: resource A đã bị hủy ở đúng tầng, B đã lỗi hợp lệ, C đã khởi động và dữ liệu cuối cùng thực sự thuộc B.

Chất lượng của kiểm thử Resource nằm ở việc điều khiển **đúng vòng đời của từng loader**. Khi người học có thể cố tình đảo thứ tự A/B, tạo lỗi, thực hiện reload và vẫn khẳng định chính xác `status()/error()/hasValue()/value()`, họ đã có nền tảng đáng tin cậy để kết hợp Angular Signals, RxJS và NgRx trong những giao diện bất đồng bộ có khả năng phục hồi sau lỗi.


