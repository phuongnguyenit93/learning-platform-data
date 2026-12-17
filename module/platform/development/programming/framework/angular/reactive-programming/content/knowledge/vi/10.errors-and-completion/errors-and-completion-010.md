# Ghi log có ngữ cảnh mà không tạo side effect lặp theo subscriber

Một màn hình Angular có thể hiển thị cùng một kết quả HTTP ở danh sách khóa học, bộ đếm kết quả và bảng tóm tắt. Nếu mỗi phần giao diện tự đăng ký một Observable lạnh, mỗi subscription có thể tạo **một HTTP request mới** và chạy lại `tap(() => log(...))`. Hậu quả là một thao tác của người dùng bị ghi nhận thành nhiều lần tải, số liệu telemetry bị sai hoặc một side effect quan trọng bị thực hiện lặp ngoài ý muốn.

Bài thuộc chương **Lỗi và hoàn tất** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi ta tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm bài này là: **ghi log đúng ngữ cảnh, đúng vòng đời của công việc và đúng số lần cần ghi**, kể cả khi nhiều subscriber cùng tiêu thụ kết quả hoặc request kết thúc bằng `error`, `complete` hay cancellation.

Sau bài học, bạn có thể:

1. Phân biệt **một subscription**, **một lần chạy producer**, **một HTTP request** và **một hành động nghiệp vụ**.
2. Giải thích vì sao `tap`, `finalize` hoặc lời gọi `subscribe` có thể làm log bị lặp.
3. Đặt log **trước điểm multicast** và dùng `shareReplay`/`share` đúng phạm vi để chia sẻ một lần thực thi.
4. Gắn `feature`, `operation`, `attemptId`, trạng thái cuối và thời lượng vào sự kiện log.
5. Phân loại `success`, `error`, `cancelled` mà không nhầm `unsubscribe` với `complete`.
6. Viết kiểm thử xác nhận nhiều consumer cùng nhận dữ liệu nhưng side effect theo producer chỉ chạy một lần.

## 1. Trước khi log: xác định “một lần” nghĩa là gì

Trong lập trình phản ứng, câu “log một lần” chưa đủ chính xác. Có ít nhất bốn đơn vị khác nhau:

| Đơn vị | Khi nào xuất hiện? | Ví dụ | Nên đếm khi nào? |
| --- | --- | --- | --- |
| **Hành động nghiệp vụ** | Người dùng thực hiện một thao tác | Nhấn “Tải khóa học” | Khi cần số lần người dùng yêu cầu |
| **Lượt thực thi producer** | Observable nguồn thực sự được đăng ký/chạy | Một lần thực hiện `HttpClient.get` | Khi đo một lượt thực hiện công việc |
| **Subscription của consumer** | Một nơi gọi `subscribe`, `AsyncPipe` hoặc `toSignal` | Danh sách và bộ đếm cùng đọc kết quả | Khi cần biết số consumer đang quan sát |
| **Thông báo Observable** | Nguồn gửi `next`, `error`, `complete` | Một HTTP response hoặc sự kiện tiến độ | Khi cần log từng sự kiện trong luồng |

Với ứng dụng Angular, các đơn vị này **không luôn có quan hệ một-một**. Một nút nhấn có thể kích hoạt một request rồi được ba consumer quan sát; cũng có thể có ba HTTP request nếu mỗi consumer tạo subscription vào nguồn lạnh độc lập.

Vì vậy, trước khi viết code hãy đặt câu hỏi:

- Đây là log **một thao tác của người dùng**, **một lần gọi API**, hay **mỗi lần một subscriber nhận dữ liệu**?
- Log được tạo tại **nguồn dữ liệu**, **ranh giới nghiệp vụ**, hay **điểm hiển thị UI**?
- Nếu request bị thay thế/hủy, có cần ghi một sự kiện `cancelled` không?
- Nếu retry được kích hoạt, muốn đếm **một lần bấm** hay **mỗi lượt thử HTTP**?

Từ đây, bài học dùng **log theo lượt thực thi upstream** làm yêu cầu mặc định: nếu hai subscriber cùng quan sát **một request chia sẻ**, log request chỉ chạy **một lần**, không chạy một lần cho mỗi subscriber.

## 2. Observable lạnh có thể chạy lại khi subscribe

`HttpClient.get(...)` của Angular thông thường trả Observable **cold**: mô tả request nhưng chỉ thực sự bắt đầu gửi khi được đăng ký. Hai subscription độc lập vào một Observable HTTP lạnh thường dẫn đến **hai HTTP request**.

Minh họa không cần mạng thật:

```ts
import { defer, of, tap } from 'rxjs';

let producerRuns = 0;
const courses$ = defer(() => {
  producerRuns += 1;
  console.log('Bắt đầu producer:', producerRuns);
  return of(['Angular', 'RxJS']);
}).pipe(
  tap(courses => console.log('Log nguồn:', courses.length)),
);

courses$.subscribe(courses => console.log('Danh sách:', courses));
courses$.subscribe(courses => console.log('Bộ đếm:', courses.length));
```

Đầu ra có thể được quan sát theo trình tự:

```text
Bắt đầu producer: 1
Log nguồn: 2
Danh sách: ['Angular', 'RxJS']
Bắt đầu producer: 2
Log nguồn: 2
Bộ đếm: 2
```

Không có lỗi RxJS ở đây: mỗi subscription yêu cầu một lần thực thi **đúng với hợp đồng nguồn lạnh**. Lỗi nằm ở việc đặt một side effect theo “mỗi request” rồi kỳ vọng nó chỉ chạy một lần khi thực chất đã tạo hai request.

### `tap` không tự chống trùng

`tap` quan sát thông báo và thực hiện callback nhưng **không chia sẻ subscription**:

```ts
import { tap } from 'rxjs';

const logged$ = courses$.pipe(
  tap(() => console.log('Đã nhận kết quả')),
);
```

Nếu `logged$` là nguồn lạnh và được subscribe hai lần, callback trong `tap` cũng có thể chạy hai lần. Tương tự, `finalize` được chạy **khi subscription của vị trí đó kết thúc**; nó không đồng nghĩa “mỗi thao tác nghiệp vụ chỉ log một lần”.

Phân biệt rõ: callback trong `tap` là **side effect quan sát luồng**, không phải operator biến đổi dữ liệu. Nó không thay thế cho `map`, `catchError`, hoặc cơ chế quản lý state.

## 3. Điểm multicast quyết định log tính theo producer hay consumer

Trong RxJS, `share()` và `shareReplay()` có thể cho nhiều subscriber **cùng quan sát một subscription upstream** tại một thời điểm. Vị trí đặt `tap` so với điểm chia sẻ rất quan trọng.

```mermaid
flowchart LR
    H["HTTP/cold producer"] --> L["tap: log theo producer"]
    L --> S["shareReplay(1)"]
    S --> A["Subscriber A"]
    S --> B["Subscriber B"]
    S --> C["Subscriber C"]
```

Ở sơ đồ trên, `tap` nằm **trước** điểm multicast. Khi A, B và C thực sự dùng chung một lần thực thi upstream, mỗi thông báo upstream đi qua `tap` **một lần**, rồi được phân phối đến các consumer.

Ngược lại:

```mermaid
flowchart LR
    H["HTTP/cold producer"] --> S["shareReplay(1)"]
    S --> LA["tap: log A"] --> A["Subscriber A"]
    S --> LB["tap: log B"] --> B["Subscriber B"]
```

Mỗi subscriber có **nhánh `tap` riêng**. Một response được chia sẻ có thể vẫn tạo hai dòng log ở phía downstream. Đặc biệt với `shareReplay`, subscriber đến sau có thể nhận **giá trị replay** và làm callback `tap` phía sau chạy lại dù không hề có HTTP mới.

### Kiểm chứng bằng code

```ts
import { defer, of, shareReplay, tap } from 'rxjs';

let httpRuns = 0;
let upstreamLogs = 0;
let consumerLogs = 0;

const shared$ = defer(() => {
  httpRuns += 1;
  return of({ total: 5 });
}).pipe(
  tap(() => { upstreamLogs += 1; }),
  shareReplay({ bufferSize: 1, refCount: true }),
);

// Hai consumer tự thêm tap sau điểm share.
shared$.pipe(
  tap(() => { consumerLogs += 1; }),
).subscribe();

shared$.pipe(
  tap(() => { consumerLogs += 1; }),
).subscribe();

console.log({ httpRuns, upstreamLogs, consumerLogs });
// { httpRuns: 1, upstreamLogs: 1, consumerLogs: 2 }
```

Kết quả trên dựa vào Observable `of(...)` **đã hoàn thành thành công** và bộ nhớ replay của `shareReplay`. Lần đăng ký thứ hai lấy giá trị đã lưu; `tap` upstream không phải chạy lại, nhưng `tap` ở mỗi nhánh consumer vẫn chạy.

**Quy tắc chọn vị trí:**

| Ý định | Vị trí phù hợp |
| --- | --- |
| Ghi một event cho mỗi thông báo **thực sự đến từ producer chung** | `tap` **trước** `share`/`shareReplay` |
| Ghi một event cho **mỗi subscriber đã xem dữ liệu** | `tap` **sau** điểm share (đây là chủ ý, không phải trùng lỗi) |
| Ghi một event cho **mỗi HTTP attempt**, kể cả lỗi hoặc hủy | Tạo context/`finalize` trong phần producer **trước** điểm share |
| Ghi **một sự kiện business** khi người dùng bấm nút | Ở event/action boundary, không trong Observable HTTP được nhiều nơi subscribe |
| Ghi log **một lần trong toàn vòng đời hệ thống** | Cần idempotency/deduplication bền vững ở lớp nghiệp vụ/backend; `shareReplay` không đủ bảo đảm |

Không nên tuyên bố “cứ thêm `shareReplay` là side effect chạy đúng một lần mãi mãi”. Nó chỉ thay đổi **phạm vi chia sẻ subscription** theo cấu hình và vòng đời của Observable được tạo.

## 4. `share` khác `shareReplay` và giới hạn của `refCount`

Cả `share()` và `shareReplay(...)` đều có thể multicast một producer; khác biệt là có cần phát lại giá trị cho người đến sau hay không.

| Công cụ | Subscriber đồng thời | Subscriber đến sau khi nguồn phát giá trị | Vòng đời cần chú ý |
| --- | --- | --- | --- |
| `share()` | Dùng chung một nguồn upstream | Thường **không** nhận lại giá trị cũ | Có thể đăng ký upstream lại khi nhóm subscriber trước rời đi hoặc nguồn reset |
| `shareReplay({ bufferSize: 1, refCount: true })` | Dùng chung một nguồn upstream | Có thể nhận giá trị cuối đã lưu | Khi số subscriber về 0 **trước lúc nguồn hoàn thành**, upstream được hủy; lần subscribe sau có thể chạy request mới |
| Observable lạnh không share | Mỗi subscriber có producer riêng | Mỗi subscriber có chuỗi của riêng mình | Dễ sinh request/log lặp ngoài ý muốn |

Với `shareReplay({ bufferSize: 1, refCount: true })`, một HTTP request đã **hoàn thành thành công** có thể giữ lại response để subscriber muộn nhận ngay mà không có request mới. Nhưng nếu tất cả consumer hủy đăng ký trong lúc HTTP đang chạy, upstream thường bị tháo; đăng ký sau có thể kích hoạt một HTTP request khác.

Một lần thực thi mới cũng có thể xuất hiện khi Observable được **tạo lại**, khi cache được thay mới, hoặc sau lỗi theo cơ chế reset. Vì vậy, chính xác hơn là:

> Log phía trước điểm share chạy một lần cho **mỗi lần thực thi upstream được chia sẻ**, không phải một lần tuyệt đối cho mọi lượt đăng ký hoặc mọi lần người dùng mở màn hình.

### Cạm bẫy: tạo stream mới ở mỗi lời gọi hàm

Cách sau chỉ share **trong từng kết quả trả về của hàm**, không chia sẻ giữa hai lần gọi hàm:

```ts
import { shareReplay } from 'rxjs';

function loadCourses() {
  return http.get('/api/courses').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}

// Đây là HAI Observable khác nhau, mỗi cái có điểm share riêng.
const list$ = loadCourses();
const summary$ = loadCourses();
```

Nếu mong một request cho cả danh sách và bộ đếm, hãy lưu **cùng một instance Observable** ở nơi chủ sở hữu phù hợp:

```ts
const courses$ = http.get('/api/courses').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

// Cả hai consumer dùng chính biến courses$.
const list$ = courses$;
const summary$ = courses$;
```

Cần xác định chính sách làm mới: `shareReplay` có thể cache kết quả cũ sau khi HTTP hoàn thành, nên việc muốn “bấm Refresh tạo request mới” cần một event làm mới hoặc tạo **lượt nguồn mới theo yêu cầu**, không chỉ subscribe lại và hy vọng có HTTP mới.

## 5. Log có ngữ cảnh: gắn thông tin với đúng lượt công việc

Log không có ngữ cảnh như `console.log('API lỗi')` khó sử dụng khi nhiều request chạy song song. Một sự kiện log hữu ích cần trả lời được “**công việc nào**”, “**lượt nào**”, “**kết quả ra sao**” và “**mất bao lâu**”.

Ví dụ kiểu dữ liệu:

```ts
type Outcome = 'success' | 'error' | 'cancelled';

interface LoadLog {
  readonly event: 'catalog.load.finished';
  readonly feature: 'catalog';
  readonly attemptId: number;
  readonly outcome: Outcome;
  readonly durationMs: number;
}
```

`attemptId` định danh **một lượt thực thi request**, không phải **một subscriber**. Nếu có nhiều consumer cùng theo dõi một request, chúng phải dùng cùng context của request đó.

Cách cấp context phù hợp là **tại ranh giới bắt đầu thực thi công việc**, thường bằng `defer` khi nguồn cold bắt đầu:

```ts
import { defer } from 'rxjs';

let nextAttemptId = 0;

const source$ = defer(() => {
  const attemptId = ++nextAttemptId;
  const startedAt = Date.now();

  console.log('Bắt đầu attempt', { attemptId, startedAt });

  return api.loadCourses();
});
```

Khác biệt với việc cấp ID trong một `tap` sau `shareReplay`: ID ở đó là context **lần consumer nhận thông báo**, không phải context **một request**. Với `defer` trước điểm share, một attempt của producer có một ID và tất cả consumer có thể cùng đối chiếu.

Nên bổ sung `operation` hoặc `feature`, nhưng **không mặc định ghi thông tin riêng tư**. Từ khóa tìm kiếm, token, email, payload API và URL có query nhạy cảm không nên đưa thẳng vào log. Nếu cần correlation xuyên dịch vụ, dùng ID không chứa bí mật và tuân thủ hợp đồng trace/correlation của hệ thống.

## 6. Đánh dấu `success`, `error`, `cancelled` bằng `tap` và `finalize`

`finalize` chạy khi đăng ký kết thúc vì **`complete`, `error` hoặc `unsubscribe`**. Bởi vậy, callback `finalize(() => log('success'))` là **sai** nếu request có thể thất bại hoặc bị hủy.

Mẫu đúng hơn là giữ một trạng thái kết quả **theo từng lần đăng ký nguồn**, bắt đầu bằng `cancelled`, rồi cập nhật khi có terminal notification:

```ts
import { defer, finalize, tap } from 'rxjs';

type Outcome = 'success' | 'error' | 'cancelled';

let nextAttemptId = 0;

const loggedRequest$ = defer(() => {
  const attemptId = ++nextAttemptId;
  const startedAt = Date.now();
  let outcome: Outcome = 'cancelled';

  return api.loadCourses().pipe(
    tap({
      complete: () => { outcome = 'success'; },
      error: () => { outcome = 'error'; },
    }),
    finalize(() => {
      telemetry.write({
        event: 'catalog.load.finished',
        feature: 'catalog',
        attemptId,
        outcome,
        durationMs: Date.now() - startedAt,
      });
    }),
  );
});
```

`api.loadCourses()` trả Observable, `telemetry.write(...)` là API logging minh họa. Đoạn code trên **mới** bảo đảm outcome được phân loại theo một subscription nguồn; nếu nhiều nơi subscribe `loggedRequest$` lạnh, mỗi nơi vẫn tạo attempt mới. Để **chia sẻ một attempt**, đặt `shareReplay` ở **sau** phần producer/log:

```ts
import { shareReplay } from 'rxjs';

const sharedLoggedRequest$ = loggedRequest$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Sơ đồ vòng đời:

```text
subscribe upstream   outcome = cancelled (mặc định)
           │
           ├── source complete ──► outcome = success ──► finalize(log)
           ├── source error ─────► outcome = error ────► finalize(log)
           └── unsubscribe ──────► outcome = cancelled ► finalize(log)
```

**Lưu ý:** Không phải mọi Observable HTTP đều chỉ có một giá trị `next`. Ví dụ request quan sát tiến độ có thể gửi nhiều event. Vì thế “đã nhận một `next`” **không** luôn chứng minh thành công của tác vụ; trong mẫu này success được gắn với `complete()` của nguồn đang đo. Với luồng vô hạn như WebSocket, sẽ không có “success khi complete” theo nghĩa một request hữu hạn; cần hợp đồng telemetry riêng cho từng sự kiện/kết nối.

### Vị trí `catchError` có thể làm thay đổi outcome

Sai về mặt ngữ nghĩa:

```ts
const request$ = api.loadCourses().pipe(
  catchError(() => of([])), // Biến lỗi thành next([]), complete.
  tap({ complete: () => console.log('success?') }),
);
```

Trong code này, `tap.complete` thấy **luồng đã phục hồi thành công theo thông báo RxJS**, chứ không biết request gốc đã lỗi. Nếu muốn ghi **kết quả request gốc**, đặt `tap({error, complete})` và `finalize` **trước `catchError`**. Nếu muốn ghi **kết quả phục hồi toàn luồng**, đặt một logger riêng sau `catchError` với nhãn sự kiện khác, tránh tính hai sự kiện là cùng loại.

Cũng không nên log một `error` trong `tap.error` **rồi lại log cùng một lỗi** trong `catchError` mà không phân biệt mục đích. Chọn một điểm chịu trách nhiệm chính về telemetry theo attempt.

## 7. Ví dụ Angular: một HTTP attempt, nhiều nơi đọc, một log kết thúc

Ví dụ dưới minh họa một service sở hữu Observable chia sẻ. Đây là đoạn code đầy đủ cho phần dữ liệu và telemetry của một lần tải khóa học.

### 7.1. Logger có hợp đồng rõ ràng

```ts
import { Injectable } from '@angular/core';

export type Outcome = 'success' | 'error' | 'cancelled';

export interface CatalogLoadLog {
  readonly event: 'catalog.load.finished';
  readonly feature: 'catalog';
  readonly attemptId: number;
  readonly outcome: Outcome;
  readonly durationMs: number;
}

@Injectable({ providedIn: 'root' })
export class CatalogTelemetry {
  write(log: CatalogLoadLog): void {
    // Minh họa: thực tế dùng logging/telemetry adapter của ứng dụng.
    console.info('[catalog telemetry]', log);
  }
}
```

Hàm `write` ở đây chỉ log ra console để dễ quan sát. Trong ứng dụng thật, một adapter có thể gửi telemetry lên hệ thống theo dõi. Adapter nên xử lý lỗi gửi log **theo chính sách riêng**, tránh để lỗi logging làm biến dạng luồng dữ liệu nghiệp vụ.

### 7.2. Service: tạo context trước khi share, log trước điểm multicast

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { defer, finalize, shareReplay, tap } from 'rxjs';
import { CatalogTelemetry, type Outcome } from './catalog-telemetry';

interface Course {
  readonly id: string;
  readonly title: string;
}

@Injectable({ providedIn: 'root' })
export class CatalogDataService {
  private readonly http = inject(HttpClient);
  private readonly telemetry = inject(CatalogTelemetry);

  private nextAttemptId = 0;

  // Chỉ tạo MỘT Observable chia sẻ cho instance service này.
  readonly courses$ = defer(() => {
    const attemptId = ++this.nextAttemptId;
    const startedAt = Date.now();
    let outcome: Outcome = 'cancelled';

    return this.http.get<readonly Course[]>('/api/courses').pipe(
      tap({
        complete: () => { outcome = 'success'; },
        error: () => { outcome = 'error'; },
      }),
      // Logger ở UPSTREAM so với shareReplay.
      finalize(() => {
        this.telemetry.write({
          event: 'catalog.load.finished',
          feature: 'catalog',
          attemptId,
          outcome,
          durationMs: Date.now() - startedAt,
        });
      }),
    );
  }).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Yêu cầu áp dụng: ứng dụng Angular phải có `provideHttpClient()`, và đường dẫn `./catalog-telemetry` chỉ tên module minh họa chứa logger. Đây là service `providedIn: 'root'`, tức cache và Observable có vòng đời theo instance dùng chung ở cấp ứng dụng.

Khi hai consumer cùng subscribe **`catalog.courses$` của cùng một instance service**, chúng chia sẻ một upstream. Nếu HTTP trả response và hoàn thành, log kết thúc chạy **một lần cho attempt đó**. Nếu hai consumer lần lượt đọc kết quả đã được `shareReplay` lưu sau khi hoàn thành, consumer đến sau vẫn có thể nhận giá trị mà không phát sinh log/request mới.

Nhưng nếu **cả hai hủy trước khi HTTP hoàn thành**, với `refCount: true`, upstream bị hủy và logger ghi `cancelled` cho attempt đó. Một consumer mới xuất hiện sau đó có thể tạo **attempt mới với ID mới**, vì đó thực sự là một lần thực thi mới. Đây không phải “log trùng” mà là **hai attempt khác nhau**.

### 7.3. Consumer: hiển thị bằng một subscription trong template

Một component có thể ánh xạ kết quả sang state UI rồi dùng `AsyncPipe`:

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { catchError, map, of } from 'rxjs';
import { CatalogDataService } from './catalog-data.service';

type CatalogView =
  | { readonly kind: 'ready'; readonly names: readonly string[] }
  | { readonly kind: 'error'; readonly message: string };

@Component({
  selector: 'app-catalog',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (view$ | async; as view) {
      @if (view.kind === 'ready') {
        <p>Số khóa học: {{ view.names.length }}</p>
        <ul>
          @for (name of view.names; track $index) {
            <li>{{ name }}</li>
          }
        </ul>
      } @else {
        <p role="alert">{{ view.message }}</p>
      }
    }
  `,
})
export class CatalogComponent {
  private readonly data = inject(CatalogDataService);

  readonly view$ = this.data.courses$.pipe(
    map((courses): CatalogView => ({
      kind: 'ready',
      names: courses.map(course => course.title),
    })),
    catchError(() => of<CatalogView>({
      kind: 'error',
      message: 'Không tải được danh sách khóa học',
    })),
  );
}
```

Một `AsyncPipe` trong ví dụ là một subscription consumer. Nếu một widget khác cùng sử dụng service `courses$`, source HTTP vẫn được chia sẻ. `catchError` trong component chủ yếu quyết định **cách hiển thị lỗi**; logger nguồn đã phân loại lỗi trước khi kết quả được chuyển sang state UI.

**Không nên dùng nhiều `AsyncPipe` trên những Observable lạnh độc lập** chỉ để hiển thị các thuộc tính khác nhau của cùng response. Cách đơn giản là bind một lần vào một view model rồi tái sử dụng. Nếu thực sự có nhiều consumer, chia sẻ nguồn ở **scope phù hợp** thay vì hy vọng Angular tự gộp subscription của từng pipe.

### Giới hạn của cache

Với service ở scope `root`, kết quả `courses$` đã hoàn thành có thể được replay lâu hơn mong muốn. Khi cần **Refresh**, thay đổi filter hoặc invalidation theo quyền truy cập, thiết kế luồng **tạo lượt tải mới**, ví dụ trigger làm mới kết hợp `switchMap` và một điểm share. Không biến `shareReplay` thành cache vô hạn không có chính sách làm mới.

## 8. Hủy request cũ và log đúng ngữ cảnh với `switchMap`

Một trang tìm kiếm có thể phát các từ khóa `a`, `an`, `angular` liên tiếp. Mỗi lần nhập mới phải thay thế request cũ, và logger cần biết request nào **thành công**, **thất bại** hay **bị hủy do truy vấn mới**.

Cần tách **ngữ cảnh của một lần tìm kiếm** khỏi **ngữ cảnh của subscriber UI**. Một mẫu để quan sát lượt HTTP:

```ts
import {
  Observable, catchError, defer, finalize, map, of, switchMap, tap,
} from 'rxjs';

interface SearchContext {
  readonly attemptId: number;
  readonly feature: 'catalog-search';
}

interface Course {
  readonly id: string;
  readonly title: string;
}

type SearchResult =
  | { readonly kind: 'ready'; readonly courses: readonly Course[] }
  | { readonly kind: 'error'; readonly message: string };

let nextAttemptId = 0;

// query$ là Observable<string> từ form/event.
// api.search(query) trả Observable<readonly Course[]>.
// telemetry.write(...) là adapter ghi log.
function searchResult$(
  query$: Observable<string>,
  api: { search(query: string): Observable<readonly Course[]> },
  telemetry: {
    write(event: {
      readonly context: SearchContext;
      readonly outcome: 'success' | 'error' | 'cancelled';
      readonly durationMs: number;
    }): void;
  },
): Observable<SearchResult> {
  return query$.pipe(
    switchMap(query =>
      defer(() => {
        const context: SearchContext = {
          feature: 'catalog-search',
          attemptId: ++nextAttemptId,
        };
        const startedAt = Date.now();
        let outcome: 'success' | 'error' | 'cancelled' = 'cancelled';

        return api.search(query).pipe(
          tap({
            complete: () => { outcome = 'success'; },
            error: () => { outcome = 'error'; },
          }),
          map((courses): SearchResult => ({
            kind: 'ready',
            courses,
          })),
          // Đánh dấu kết quả request GỐC trước khi phục hồi.
          finalize(() => telemetry.write({
            context,
            outcome,
            durationMs: Date.now() - startedAt,
          })),
          catchError(() => of<SearchResult>({
            kind: 'error',
            message: 'Không tìm được khóa học',
          })),
        );
      }),
    ),
  );
}
```

Với **một subscriber** của luồng kết quả, mỗi sự kiện truy vấn tạo một inner request. Khi truy vấn mới đến, `switchMap` hủy inner trước, `finalize` của inner cũ ghi `cancelled` nếu nó chưa `complete`/`error`. Lỗi HTTP biến thành giá trị `kind: 'error'` cho UI và không làm nguồn truy vấn bên ngoài kết thúc.

**Điều kiện quan trọng:** nếu hai consumer cùng đăng ký vào **`searchResult$(...)` không được chia sẻ**, mỗi người vẫn tạo một pipeline `switchMap` riêng và có thể sinh HTTP/log theo mỗi consumer. Khi cần nhiều consumer, tạo **một instance kết quả đã chia sẻ** ở service/feature owner rồi dùng chung:

```ts
import { shareReplay } from 'rxjs';

const sharedSearchResult$ = searchResult$(query$, api, telemetry).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`shareReplay` ở đây chia sẻ **toàn pipeline gồm cả `switchMap`** giữa các subscriber đồng thời. Nếu cần tách quyền sở hữu từng query theo user/session, lưu ý phải tạo một stream cho **đúng scope**; không dùng chung một stream tìm kiếm cho các phiên không có cùng điều kiện truy vấn.

### Một điểm tinh tế về “không log trùng”

Nếu API thật sự phát sinh **hai HTTP attempts** do người dùng đổi truy vấn, có hai log là **đúng**: một log `cancelled` của attempt cũ và một log `success` của attempt mới. “Tránh trùng” nghĩa là **không nhân log của cùng một attempt lên theo số subscriber**, chứ không phải ép toàn bộ phiên tìm kiếm chỉ được ghi một dòng.

## 9. `error`, `complete`, `catchError` và logger: phân tầng trách nhiệm

Trong chương **Lỗi và hoàn tất**, cần hiểu terminal notification có ý nghĩa gì ở từng tầng.

### 9.1. Log nguồn gốc hay log kết quả sau phục hồi?

```ts
import { catchError, finalize, of, tap } from 'rxjs';

const recovered$ = api.loadCourses().pipe(
  tap({
    error: err => console.warn('Nguồn gốc lỗi:', err),
  }),
  finalize(() => console.log('Nguồn gốc đã dọn')),
  catchError(() => of([])),
  tap({
    complete: () => console.log('Luồng sau phục hồi complete'),
  }),
);
```

Hai câu log mô tả **hai chuyện khác nhau**:

- Nguồn gốc có thể **lỗi** và thực hiện teardown.
- Luồng sau `catchError` có thể **hoàn thành bình thường** bằng dữ liệu dự phòng.

Nếu cùng ghi cả hai thành metric `request.success`, số liệu sẽ sai. Hãy dùng tên sự kiện và outcome có ngữ nghĩa rõ, chẳng hạn `http.attempt.finished` khác `ui.load.resolved`.

### 9.2. `finalize` trước hay sau `shareReplay`?

```ts
const shared$ = source$.pipe(
  finalize(() => console.log('Dọn MỘT upstream execution')),
  shareReplay({ bufferSize: 1, refCount: true }),
);

const consumerA$ = shared$.pipe(
  finalize(() => console.log('Consumer A rời')),
);

const consumerB$ = shared$.pipe(
  finalize(() => console.log('Consumer B rời')),
);
```

Khi hai consumer dùng chung nguồn, `finalize` **trước share** chạy cho lần upstream kết thúc; `finalize` **sau share** chạy riêng khi mỗi consumer kết thúc/hủy subscription. Cả hai đều hợp lệ, nhưng **không dùng cùng tên metric “request finished” cho cả hai nơi**.

Nếu A hủy còn B vẫn lắng nghe, chỉ A có finalize downstream; upstream vẫn hoạt động. Nếu B cũng hủy trước khi source hoàn thành, upstream finalize chạy lúc subscriber cuối rời đi và `refCount` giảm về 0.

### 9.3. Lỗi trong logger không nên phá pipeline nghiệp vụ

`tap` thực thi callback đồng bộ trong chuỗi Observable. Nếu callback logging **ném exception**, RxJS có thể biến exception đó thành lỗi của luồng, khiến dữ liệu bị gián đoạn **do chính logging**. Tương tự, gọi API log bằng `subscribe()` ngay trong `tap` có thể tạo một side effect bất đồng bộ **không cùng vòng đời** với request chính.

Nên thiết kế logging adapter theo nguyên tắc:

- Chuẩn hóa cấu trúc log, kiểm soát dữ liệu nhạy cảm và chịu trách nhiệm xử lý lỗi gửi log.
- Log thông tin quan sát theo attempt; không để lỗi telemetry không thiết yếu phá thành công nghiệp vụ.
- Không `subscribe()` lồng trong `tap` để gửi một request telemetry mới mà không có chủ sở hữu/hủy. Nếu cần gửi telemetry bất đồng bộ, đặt nó trong một hàng đợi/adapter có vòng đời và chính sách mất dữ liệu rõ ràng.
- Không cho `tap` cập nhật nhiều bản sao state để cố giữ dữ liệu đồng bộ. Với Angular, ưu tiên `computed`/selector cho giá trị dẫn xuất; dùng `tap` cho quan sát hoặc side effect có hợp đồng rõ ràng.

### 9.4. Retry tạo nhiều attempt thật

```ts
import { catchError, retry, tap } from 'rxjs';

const retried$ = api.loadCourses().pipe(
  tap({ error: () => console.log('HTTP attempt lỗi') }),
  retry({ count: 2 }),
  catchError(() => of([])),
);
```

Với nguồn cold lỗi hai lần rồi thành công lần ba, `retry({ count: 2 })` tạo **tối đa ba lượt đăng ký nguồn**, tức có thể là ba HTTP attempts. Log theo mỗi attempt là **chính xác**, không phải nhân đôi do subscriber. Nhưng nếu muốn một event “người dùng bấm tải”, event đó phải được tạo **bên ngoài retry** ở ranh giới thao tác, không trong nguồn được đăng ký lại.

Lưu ý: `retry` đặt **trước** hoặc **sau** điểm share sẽ thay đổi việc nhiều consumer có cùng chia sẻ một quy trình retry hay mỗi consumer tạo retry riêng. Chọn vị trí theo đơn vị log/đơn vị công việc đã xác định ban đầu.

## 10. NgRx Effects, Signals và ranh giới action

Nếu ứng dụng dùng NgRx, action có thể là điểm bắt đầu **một sự kiện nghiệp vụ**, Effect xử lý request bất đồng bộ, reducer cập nhật state thuần. Nên tránh ghi cùng một “load requested” ở cả component, một Effect chuyên log và interceptor mà không có quy ước phân biệt nguồn số liệu.

Ví dụ luồng khái niệm:

```text
Người dùng bấm Tải
    │
    ├─ dispatch(loadRequested({ requestId }))
    │         │
    │         ├─ Effect gọi API và xử lý cancellation/retry
    │         └─ API hoàn thành → loadSucceeded / loadFailed
    │
    └─ UI đọc state qua selector hoặc Signal
```

Một thiết kế hợp lý phân biệt:

| Loại log | Ranh giới nên chịu trách nhiệm |
| --- | --- |
| `load_requested` | Nơi tạo một action nghiệp vụ (hoặc một Effect chuyên theo dõi action được đăng ký đúng một lần) |
| `http_attempt_finished` | Adapter dữ liệu/HTTP tại mỗi lượt request thật |
| `state_transition` | Công cụ quan sát store/trạng thái, nếu được bật và có chính sách riêng |
| `screen_viewed` | Ranh giới hiển thị màn hình nếu cần đo mỗi lần xem |

Với NgRx, **một action có thể làm nhiều Effect phản ứng**. Nếu cùng log trong nhiều Effect cho action đó, số dòng log không phản ánh duy nhất một action. Tương tự, nếu đăng ký trùng một Effect instance hoặc kích hoạt hai luồng side effect độc lập, có thể phát sinh log thừa. Cần một owner rõ cho mỗi loại sự kiện và mã `requestId` từ action làm correlation.

Signals trong Angular là cơ chế trạng thái: `computed` dùng để dẫn xuất giá trị từ Signal khác. Không nên gắn một “log request thành công” vào `computed` vì nó có thể được đọc/tính lại theo nhu cầu người tiêu thụ; đó không phải ranh giới request. `effect` của Angular dùng cho side effect phản ứng với state, nhưng không phải mặc nhiên nơi thích hợp để đếm HTTP attempt nếu có các consumer/tác vụ khác nhau. Log request nên đặt tại lớp sở hữu request hoặc business operation.

## 11. Kiểm thử không log lặp khi có nhiều subscriber

Một giải pháp chống log trùng cần kiểm tra **cả số lần producer chạy lẫn số lần logger được gọi**, không chỉ nội dung màn hình.

### 11.1. Hai subscriber, một lần producer, một log

```ts
import { defer, of, shareReplay, tap } from 'rxjs';

it('chia sẻ một lần thực thi và log upstream đúng một lần', () => {
  let starts = 0;
  const logs: number[] = [];
  const first: number[] = [];
  const second: number[] = [];

  const shared$ = defer(() => {
    starts += 1;
    return of(42);
  }).pipe(
    tap(value => logs.push(value)),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  shared$.subscribe(value => first.push(value));
  shared$.subscribe(value => second.push(value));

  expect(first).toEqual([42]);
  expect(second).toEqual([42]);
  expect(starts).toBe(1);
  expect(logs).toEqual([42]);
});
```

Đây là ca hoàn thành thành công có cache replay. Consumer thứ hai vẫn nhận `42`, nhưng callback `tap` upstream không chạy lần thứ hai.

### 11.2. `finalize` của upstream khác với của consumer

```ts
import { Observable, finalize, shareReplay } from 'rxjs';

it('chỉ dọn upstream khi subscriber cuối rời đi', () => {
  let starts = 0;
  let stops = 0;
  let upstreamFinalizes = 0;
  const consumerFinalizes: string[] = [];

  const shared$ = new Observable<number>(() => {
    starts += 1;
    // Nguồn giữ mở, không tự next/complete.
    return () => { stops += 1; };
  }).pipe(
    finalize(() => { upstreamFinalizes += 1; }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const a = shared$.pipe(
    finalize(() => consumerFinalizes.push('A')),
  ).subscribe();

  const b = shared$.pipe(
    finalize(() => consumerFinalizes.push('B')),
  ).subscribe();

  expect(starts).toBe(1);

  a.unsubscribe();
  expect(consumerFinalizes).toEqual(['A']);
  expect(stops).toBe(0);
  expect(upstreamFinalizes).toBe(0);

  b.unsubscribe();
  expect(consumerFinalizes).toEqual(['A', 'B']);
  expect(stops).toBe(1);
  expect(upstreamFinalizes).toBe(1);
});
```

Nếu thay `refCount: true` bằng một cấu hình không dọn upstream khi hết consumer, kết quả cleanup có thể khác. Vì vậy không tách phép kiểm thử khỏi cấu hình chia sẻ đã chọn.

### 11.3. Kiểm tra theo thời gian ảo bằng TestScheduler

```ts
import { shareReplay, tap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('hai consumer đồng thời không nhân đôi log của nguồn lạnh', () => {
  const events: string[] = [];
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const values = { a: 'A', b: 'B' };
    const source$ = cold('--a--b|', values);

    const shared$ = source$.pipe(
      tap(value => events.push(value)),
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    expectObservable(shared$).toBe('--a--b|', values);
    expectObservable(shared$).toBe('--a--b|', values);
  });

  expect(events).toEqual(['A', 'B']);
});
```

Hai `expectObservable` subscribe đồng thời vào cùng `shared$`. Subscriber nào cũng nhận `A`, `B`, nhưng callback phía trước share chạy đúng một lần cho từng thông báo nguồn. Đây là phép kiểm tra mạnh hơn việc chỉ thấy số phần tử của mảng UI đúng.

### 11.4. Bổ sung ca lỗi và hủy

| Ca kiểm thử | Hành động | Kỳ vọng |
| --- | --- | --- |
| Hai consumer cùng đọc một request thành công | Cùng subscribe vào một stream được lưu và share | Một producer execution, một log `success` cho attempt |
| Consumer A rời trước, B còn chờ | A `unsubscribe`, B còn subscribe | Không log `cancelled` upstream chỉ vì A rời |
| Cả A và B rời khi request chưa hoàn thành | Hủy A rồi B | Một upstream teardown và một log `cancelled` |
| Một request lỗi | Nguồn phát `error(e)` | Một log `error`, không gắn nhầm `success` |
| Subscriber đến sau response được replay | Subscribe sau khi nguồn đã complete thành công | Nhận cache, không có HTTP/log upstream mới |
| Upstream bị hủy rồi subscriber mới tới | Tất cả rời trước complete, sau đó subscribe lại | Một attempt mới với ID mới và log theo attempt mới |
| `catchError` đổi lỗi thành fallback | Lỗi gốc, fallback phát và complete | Log gốc là `error`; view có thể hiển thị `failure` hoặc fallback |
| Query B thay Query A | `switchMap` hủy A | Attempt A có `cancelled`, attempt B có outcome riêng |
| Retry tối đa hai lần | Nguồn lạnh lỗi rồi thử lại | Số attempt/log phù hợp số lần thực thi thật |

Khi kiểm thử Angular HTTP, `HttpTestingController` hỗ trợ kiểm soát request và xác minh trạng thái hủy của request. Điều này có ích vì chỉ đếm giá trị `next` chưa chứng minh được request cũ đã thực sự được tháo subscription.

## 12. Lỗi thường gặp và quy tắc thực hành

| Sai lầm | Vì sao có log/side effect lặp hoặc sai? | Cách khắc phục |
| --- | --- | --- |
| `tap(log)` trên HTTP cold, nhiều `subscribe()` | Mỗi subscription chạy HTTP và `tap` riêng | Tạo một Observable dùng chung, đặt `tap` trước `shareReplay` |
| `tap(log)` sau `shareReplay` | Mỗi consumer, kể cả consumer nhận replay, đều chạy log | Đặt log theo producer ở upstream |
| Gọi hàm tạo Observable mới ở từng consumer | Mỗi lần gọi có điểm share riêng | Lưu chung một instance ở service/feature owner |
| Ghi `success` trong `finalize` | `finalize` còn chạy khi lỗi hoặc hủy | Dùng `tap.complete`/`tap.error` để phân loại rồi log trong `finalize` |
| Đặt log kết quả request sau `catchError` | Lỗi gốc đã thành fallback `next`/`complete` | Log outcome request trước handler phục hồi |
| Gọi `subscribe()` bên trong `tap` để gửi telemetry | Tạo side effect bất đồng bộ ngoài vòng đời request | Dùng logger/queue có owner và chính sách hủy riêng |
| Dùng `shareReplay` nhưng không kiểm soát cache | Người dùng có thể nhận dữ liệu cũ khi cần refresh | Thiết kế trigger làm mới/invalidation rõ ràng |
| `refCount: true` nhưng tưởng một HTTP tồn tại mãi | Khi mọi consumer rời trước complete, upstream có thể bị hủy | Coi lượt subscribe mới là attempt mới |
| Log từ khóa/headers/token trực tiếp | Rò rỉ dữ liệu nhạy cảm và tăng cardinality | Redact, giới hạn trường và dùng correlation ID an toàn |
| Log business action trong nhiều Effect và component | Cùng action được ghi ở nhiều owner | Quy định một điểm sở hữu cho mỗi loại log |
| Biến telemetry lỗi thành lỗi dữ liệu | Logging không thiết yếu làm hỏng UX | Adapter tự cô lập lỗi gửi log và không thay đổi dữ liệu nghiệp vụ |
| Cho rằng “một log” đồng nghĩa “exactly once” bền vững | Retry, reload, offline và gửi telemetry lại có thể lặp | Dùng idempotency/deduplication phía nhận nếu cần bảo đảm cao |

### Checklist review

Trước khi đưa pipeline vào production, kiểm tra:

1. **Phạm vi:** Một log là theo action, attempt, subscription hay thông báo?
2. **Owner:** Ai sở hữu logger, HTTP producer và cache chia sẻ?
3. **Vị trí:** `tap/finalize` đứng trước hay sau điểm multicast?
4. **Vòng đời:** `refCount` có làm ngắt request khi consumer cuối rời không? Cache được làm mới bằng cách nào?
5. **Kết quả:** Có phân biệt `success`, `error`, `cancelled` theo terminal gốc trước `catchError` không?
6. **Bảo mật:** Log có vô tình chứa token, thông tin người dùng hoặc payload nhạy cảm không?
7. **Kiểm thử:** Có kiểm tra hai consumer đồng thời, subscriber đến sau, lỗi và cancellation không?

## 13. Bài tập: một trang, ba consumer, một attempt

Một trang khóa học có các consumer: **danh sách**, **bộ đếm** và **widget tóm tắt**. Cả ba cần cùng dữ liệu từ `/api/courses`. Một lần tải có thể thành công, trả lỗi HTTP hoặc bị hủy khi người dùng rời trang.

**Yêu cầu:**

1. Viết một Observable cold minh họa mỗi lần subscribe tạo một producer execution. Đăng ký hai lần rồi cho biết số lần chạy.
2. Chỉnh Observable thành một `shared$` dùng `shareReplay({ bufferSize: 1, refCount: true })` và đặt `tap` để log **mỗi emission upstream** chỉ một lần, dù có ba consumer.
3. Vì sao `shared$.pipe(tap(log)).subscribe()` ở cả ba consumer vẫn có thể log ba lần?
4. Tạo `attemptId` khi bắt đầu producer bằng `defer`. Đặt `tap({error,complete})` và `finalize` để ghi một event `catalog.load.finished` với outcome `success/error/cancelled`.
5. Consumer A unsubscribe trước khi HTTP xong, B và C vẫn đang dùng chung. Logger nguồn có nên ghi `cancelled` ngay không? Điều gì xảy ra khi cả B và C cũng rời trước khi hoàn thành?
6. Nếu request đã hoàn thành và được replay cho widget mở muộn, việc nhận lại kết quả có cần log thêm một HTTP attempt không?
7. Nếu retry tạo ba lần HTTP thực, log mấy attempt? Hãy phân biệt với chỉ một thao tác nhấn “Tải”.
8. Viết một kiểm thử đồng bộ và một kiểm thử dùng `TestScheduler` để xác nhận source/log chỉ chạy một lần khi có hai subscriber.
9. Nêu ít nhất ba loại dữ liệu không nên đưa trực tiếp vào log và một cách nối các sự kiện không cần dữ liệu nhạy cảm.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `defer(() => { count++; return of(data); })` tạo một producer execution theo mỗi lần subscribe; hai subscription cold độc lập làm `count === 2`.
2. Đặt `tap(log)` **trước** `shareReplay` trong một Observable được lưu và dùng chung. Log chạy theo emission của lần upstream đang chia sẻ.
3. Vì mỗi consumer có một `tap` downstream riêng; việc replay lại dữ liệu cũng là một `next` tới consumer, dù không có HTTP mới.
4. `defer` cấp ID khi nguồn thực thi; mặc định outcome `cancelled`, cập nhật thành `success` ở `complete` hoặc `error` ở kênh lỗi; log ở `finalize` trước điểm share.
5. Không, vì upstream còn subscriber B và C. Khi subscriber cuối rời trước completion, refCount về 0, upstream teardown và logger ghi một lần `cancelled`.
6. Không. Đó là giá trị cache đã replay từ attempt cũ, không phải một lần chạy producer mới.
7. Log ba HTTP attempts nếu ba request thật sự được thực hiện; business event “người dùng bấm Tải” vẫn chỉ là một lần nếu chỉ có một thao tác.
8. Test `defer + of + shareReplay` đếm `starts` và `logs`; TestScheduler dùng một source lạnh và hai `expectObservable` cùng thời điểm.
9. Tránh token, email/định danh cá nhân, nội dung tìm kiếm hoặc payload API nhạy cảm. Dùng `attemptId`/correlation ID không chứa bí mật, kèm loại sự kiện và trạng thái đã chuẩn hóa.

</details>

## Ghi nhớ

**Tránh log lặp theo subscriber bắt đầu từ việc chọn đúng đơn vị log và đúng vị trí đặt side effect.** Observable cold có thể chạy lại khi được đăng ký; `tap`/`finalize` không tự chia sẻ producer. Muốn log **một lần cho mỗi lượt request thực sự**, tạo context ở ranh giới producer (`defer`), đặt logging **trước** điểm multicast, và dùng `share`/`shareReplay` với phạm vi cache/vòng đời có chủ đích. Ghi rõ `success`, `error`, `cancelled`; tránh nhầm `finalize` với thành công và không để telemetry làm hỏng luồng nghiệp vụ. Trong Angular, phối hợp `switchMap` để hủy yêu cầu cũ, `takeUntilDestroyed` hoặc `AsyncPipe` để quản lý vòng đời và kiểm thử nhiều consumer để bảo vệ tính đúng đắn của telemetry.
