# Xử lý nguồn không hỗ trợ hủy và ngăn kết quả cũ ghi đè trạng thái

Trong giao diện tìm kiếm Angular, người dùng nhập `angular` rồi nhanh chóng đổi sang `rxjs`. Yêu cầu đầu tiên có thể phản hồi **chậm hơn** yêu cầu thứ hai. Nếu mọi callback đều được phép ghi trạng thái, màn hình vừa hiển thị kết quả `rxjs` có thể bị ghi đè bằng kết quả `angular` đã cũ. Vấn đề nghiêm trọng hơn khi nguồn đến từ Promise, SDK bên thứ ba, công việc chạy phía server hoặc callback không cung cấp chức năng hủy.

Bài học thuộc chương **Luồng bậc cao** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng đến tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm ở đây là phân biệt **hủy subscription**, **dừng công việc thực tế** và **từ chối kết quả không còn hợp lệ tại điểm ghi state**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả lỗi *stale result/race condition* khi hai lần tải hoàn thành ngược thứ tự bắt đầu.
2. Giải thích chính xác bảo đảm của `switchMap` với một nguồn không hỗ trợ hủy như `Promise`.
3. Nhận biết các side effect nằm **ngoài** subscription, nơi `switchMap` không ngăn được việc ghi trạng thái.
4. Thiết kế cơ chế **request ID / generation / version** để xác thực kết quả ngay trước khi cập nhật Signals hoặc NgRx Store.
5. Xử lý nhất quán các đường thành công, thất bại, xóa từ khóa, retry và hủy component.
6. Viết kiểm thử cố ý cho phản hồi **B về trước A**, kể cả trường hợp A → B → A có cùng từ khóa xuất hiện lại.

## 1. Bài toán: công việc cũ kết thúc sau công việc mới

Giả sử người dùng thay đổi bộ lọc hai lần:

| Thời điểm minh họa | Sự kiện | Điều gì xảy ra |
| --- | --- | --- |
| t = 0 ms | Chọn bộ lọc **A** | Bắt đầu tác vụ A, dự kiến chạy 700 ms |
| t = 100 ms | Chọn bộ lọc **B** | Bắt đầu tác vụ B, dự kiến chạy 150 ms |
| t = 250 ms | B hoàn tất | UI hiển thị dữ liệu B |
| t = 700 ms | A hoàn tất | **Nguy cơ** UI bị ghi đè bằng dữ liệu A |

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Component
    participant A as Tác vụ A
    participant B as Tác vụ B
    participant S as State
    U->>C: Chọn A
    C->>A: Bắt đầu A
    U->>C: Chọn B
    C->>B: Bắt đầu B
    B-->>C: Kết quả B
    C->>S: Ghi success(B)
    A-->>C: Kết quả A đến muộn
    C-->>S: KHÔNG ghi A nếu đã lỗi thời
~~~

Hai tác vụ có thể hoàn thành theo **bất kỳ thứ tự nào**. Điều kiện đúng của màn hình “chỉ hiện dữ liệu mới nhất” không phải là *request hoàn thành sau cùng thắng*, mà là **request vẫn còn là yêu cầu hiện hành tại thời điểm commit mới được phép ghi state**.

Thuật ngữ cần phân biệt:

- **Fresh/current result:** kết quả tương ứng với lần yêu cầu vẫn đang được chấp nhận.
- **Stale result:** kết quả của một yêu cầu đã bị một yêu cầu mới thay thế.
- **Race condition:** kết quả hiển thị phụ thuộc vào thời điểm tác vụ chạy xong thay vì quy tắc nghiệp vụ.
- **Commit point:** vị trí thực sự ghi state, ví dụ `signal.set`, reducer NgRx nhận action thành công, hoặc store service cập nhật dữ liệu.

Không thể giải quyết hoàn toàn race condition bằng cách giả định mạng “thường đủ nhanh” hay bằng cách tăng thời gian debounce.

## 2. Ba tầng cần tách riêng: ngừng quan sát, dừng công việc, chấp nhận kết quả

Khi gọi `unsubscribe()` hoặc khi `switchMap` chuyển sang inner Observable mới, RxJS đóng **subscription cũ**. Nhưng công việc bên dưới có thể có hợp đồng riêng.

| Tầng | Câu hỏi | Cơ chế điển hình | Điều được bảo đảm |
| --- | --- | --- | --- |
| **1. Delivery/quan sát** | Subscriber cũ còn nhận `next/error/complete` không? | `unsubscribe`, `switchMap` | Thông báo từ subscription đã đóng không còn được chuyển đến observer đó |
| **2. Thực thi tài nguyên** | Công việc nền có thật sự ngừng không? | `AbortController`, teardown của Observable, API hủy của SDK | **Chỉ có** khi nguồn hỗ trợ và thao tác hủy được nối đúng |
| **3. Quyền ghi state** | Kết quả đến muộn có quyền thay đổi state hiện hành không? | So sánh `requestId`, `generation`, `version` ở điểm ghi | Chặn commit cũ nếu mọi đường ghi đều tuân theo kiểm tra |

~~~mermaid
flowchart TD
    E["Event mới B"] --> SW["switchMap unsubscribe nhánh A"]
    SW --> SUB["Subscription A đóng"]
    SW --> WORK{"Nguồn A hỗ trợ dừng thực sự?"}
    WORK -->|Có| STOP["Tín hiệu abort/teardown được gửi"]
    WORK -->|Không| CONT["Công việc A vẫn chạy"]
    CONT --> OLD["A hoàn tất muộn"]
    OLD --> CHECK{"A còn là request hiện hành?"}
    CHECK -->|Không| IGNORE["Bỏ kết quả, không ghi state"]
    CHECK -->|Có| COMMIT["Chấp nhận và cập nhật state"]
~~~

**Ví dụ thực tế:**

- `HttpClient` trong Angular thường có thể hủy yêu cầu HTTP phía client khi unsubscribe nhờ cơ chế của backend HTTP đang dùng; điều đó **không chứng minh server đã ngừng xử lý** yêu cầu đã nhận.
- `from(promise)` có thể ngừng chuyển kết quả đến subscriber bị hủy, nhưng bản thân Promise **không có phương thức hủy chung**.
- SDK chỉ cho callback, tác vụ chạy trên server, WebSocket message độc lập hoặc job đã đưa vào queue có thể tiếp tục sau khi component không còn quan tâm.
- Callback trực tiếp gọi `state.set(...)` mà không đi qua observer đã bị hủy thì **không được bảo vệ** chỉ bằng `unsubscribe`.

Vì vậy, “không hủy được nguồn” và “không ngăn được kết quả cũ cập nhật UI” **không đồng nghĩa**. Ta có thể không dừng được công việc, nhưng vẫn có thể từ chối kết quả tại điểm nhận.

## 3. switchMap bảo vệ điều gì với Promise?

Trong RxJS, luồng bậc cao (*higher-order Observable*) là luồng mà mỗi emission đầu vào có thể sinh ra **một Observable bên trong**. `switchMap` chỉ giữ subscription của nhánh inner mới nhất; khi nguồn ngoài phát giá trị mới, nó unsubscribe nhánh cũ rồi chuyển sang nhánh mới.

~~~typescript
import { from, Subject, switchMap } from 'rxjs';

function slowSdk(query: string): Promise<string> {
  return new Promise(resolve => {
    const delayMs = query === 'A' ? 80 : 20;
    setTimeout(() => {
      console.log('SDK hoàn tất:', query);
      resolve('Kết quả ' + query);
    }, delayMs);
  });
}

const query$ = new Subject<string>();

query$.pipe(
  switchMap(query => from(slowSdk(query)))
).subscribe(result => console.log('UI nhận:', result));

query$.next('A');
query$.next('B');
~~~

Sau khi hai timer hoàn thành, thứ tự log dự kiến:

~~~text
SDK hoàn tất: B
UI nhận: Kết quả B
SDK hoàn tất: A
~~~

Hai Promise vẫn được tạo và công việc A vẫn hoàn tất sau B. Nhưng **không có** dòng `UI nhận: Kết quả A`, bởi subscription inner A đã đóng khi B tới. Các ví dụ dùng `setTimeout` chỉ mô phỏng nguồn không thể abort; độ trễ thực tế có thể dao động.

Điều này là một bảo đảm hữu ích: **với kết quả được đưa vào state chỉ ở phía subscriber của luồng `switchMap`**, Promise cũ không còn tạo emission đến subscriber đó dù công việc nền chưa dừng.

### Điều mà switchMap không thể sửa

Nếu code ghi state **ngay trong Promise hoặc callback ngoài luồng**, thao tác ghi này vẫn có thể xảy ra:

~~~typescript
import { from, Subject, switchMap } from 'rxjs';

const state = { current: '' };
const query$ = new Subject<string>();

query$.pipe(
  switchMap(query =>
    from(
      slowSdk(query).then(result => {
        // SAI: side effect bên ngoài observer của switchMap.
        state.current = result;
        return result;
      })
    )
  )
).subscribe(result => console.log('Subscriber nhận', result));

query$.next('A');
query$.next('B');
// Subscriber chỉ nhận B, nhưng state.current cuối cùng có thể là A.
~~~

Hàm `then` ở đây thuộc chính Promise: sau khi nhánh Observable A bị unsubscribe, Promise A vẫn có thể resolve và chạy callback `then` ghi vào `state.current`. `switchMap` chỉ kiểm soát đường emission xuống dưới; nó không hoàn tác code đã đặt **bên ngoài** đường này.

**Nguyên tắc:** ưu tiên để nguồn bên ngoài chỉ **trả dữ liệu**, rồi cập nhật state ở một **điểm commit tập trung** sau bước điều phối. Nếu phải sử dụng callback/SDK ghi dữ liệu ngoài Observable, điểm ghi đó phải kiểm tra phiên bản yêu cầu.

## 4. Chọn toán tử bậc cao theo hợp đồng nghiệp vụ

Không phải mọi yêu cầu mới đều có nghĩa hủy hoặc bỏ kết quả cũ. Chọn toán tử phụ thuộc vào thứ mà hệ thống phải bảo toàn:

| Toán tử | Khi event B đến lúc A còn chạy | Có phù hợp “chỉ kết quả mới nhất” không? |
| --- | --- | --- |
| `switchMap` | Unsubscribe nhánh A, chuyển sang B | **Có**, nếu state chỉ ghi từ emission được bảo vệ |
| `concatMap` | Xếp B vào hàng đợi, đợi A hoàn tất | Không, nếu muốn lập tức thay thế A |
| `exhaustMap` | Bị bỏ qua trong khi A đang chạy | Không, nếu B phải trở thành yêu cầu hiện hành |
| `mergeMap` | A và B có thể chạy đồng thời | **Cần thêm gate** nếu cùng ghi một state “mới nhất” |

Với thao tác **lưu đơn hàng** hoặc lệnh có side effect không thể hoàn tác, `switchMap` không tự biến công việc thành “an toàn để hủy”. Cần xét idempotency, quy tắc thứ tự, khả năng retry và chống lệnh trùng ở **server**, thay vì chỉ dùng toán tử để che giấu kết quả cũ.

### Hai chiến lược phòng vệ có thể phối hợp

1. **Điều phối tại luồng:** dùng `switchMap` để kết quả cũ không đi tới observer hiện tại và có cơ hội hủy nguồn nếu nguồn hỗ trợ.
2. **Kiểm tra quyền ghi tại state:** gắn ID/phiên bản vào yêu cầu và kết quả; chỉ chấp nhận nếu ID đó vẫn đang được xem là hiện hành.

Không bắt buộc luôn sử dụng cả hai nếu luồng hoàn toàn đóng gói và kết quả chỉ đi qua một `switchMap`. Tuy nhiên, **gate tại điểm ghi** đặc biệt quan trọng khi nhiều effect, callback SDK, stream độc lập hoặc action NgRx có thể đưa kết quả về cùng một state.

## 5. Request ID / generation: quy tắc commit không thể bị nhầm

Một cách đơn giản là tăng biến đếm mỗi khi người dùng tạo **ý định mới**. Gọi biến này là `generation` hoặc `requestId`.

~~~text
Ý định A       -> requestId = 1
Ý định B       -> requestId = 2  (ID 1 mất hiệu lực)
B hoàn tất     -> ID 2 == currentId 2 -> ghi
A hoàn tất     -> ID 1 != currentId 2 -> bỏ
~~~

**Vị trí kiểm tra quan trọng hơn tên biến.** Luôn kiểm tra **ngay trước khi state được cập nhật**, trên cả nhánh thành công và nhánh lỗi:

~~~typescript
type LoadResult<T> =
  | { kind: 'success'; items: T }
  | { kind: 'error'; message: string };

let generation = 0;
let current: LoadResult<readonly string[]> | null = null;

async function loadLatest(
  query: string,
  lookup: (query: string) => Promise<readonly string[]>
): Promise<void> {
  const myGeneration = ++generation;

  try {
    const items = await lookup(query);
    if (myGeneration !== generation) return;
    current = { kind: 'success', items };
  } catch {
    if (myGeneration !== generation) return;
    current = { kind: 'error', message: 'Tải dữ liệu thất bại' };
  }
}

function invalidatePreviousRequests(): void {
  ++generation;
}
~~~

Nếu người dùng **xóa từ khóa**, đổi route hoặc nhấn nút **Hủy**, phải làm mất hiệu lực request hiện hành **ngay tại thời điểm đó**, ngay cả khi không khởi chạy request mới. Nếu không, request cũ vẫn có ID hợp lệ và có thể ghi trở lại màn hình đã được chuyển về `idle`.

### Vì sao chỉ so sánh query là chưa đủ?

Xét chuỗi yêu cầu: `A → B → A`. Yêu cầu A đầu tiên và A cuối có cùng text, nhưng **không phải cùng một lượt yêu cầu**. So sánh `response.query === currentQuery` có thể chấp nhận kết quả của A **đầu tiên** chỉ vì người dùng vừa quay lại A. Điều này nguy hiểm khi dữ liệu server đã thay đổi giữa hai lượt.

| Lượt | Query | ID | Khi kết quả về |
| --- | --- | --- | --- |
| 1 | A | 10 | Cũ, dù query trùng với lượt 3 |
| 2 | B | 11 | Cũ sau lượt 3 |
| 3 | A | 12 | **Chỉ lượt này** được phép ghi |

ID tạo theo **từng lượt yêu cầu** giải quyết tình huống A → B → A. Trong một phiên chạy đơn, bộ đếm tăng dần là đủ; trong hệ thống phân tán hoặc có hydrate/khôi phục state, cần thiết kế ID có tính duy nhất tương ứng với phạm vi thực tế.

## 6. Mẫu Angular Signals: SDK không có API abort

Giả sử SDK cũ chỉ trả Promise và **không nhận `AbortSignal`**. Ta vẫn có thể giữ UI an toàn bằng một chủ sở hữu state và kiểm tra `requestId` khi Promise hoàn tất.

Ví dụ dưới đây cố ý dùng `setTimeout` trong adapter để **mô phỏng** SDK không thể dừng, không phải cách khuyến nghị để tạo dữ liệu thật trong production.

### Adapter mô phỏng nguồn không hỗ trợ hủy

~~~typescript
import { Injectable } from '@angular/core';

export interface Course {
  id: number;
  title: string;
}

@Injectable({ providedIn: 'root' })
export class LegacyCourseApi {
  search(query: string): Promise<readonly Course[]> {
    return new Promise(resolve => {
      const delayMs = query === 'angular' ? 800 : 100;

      // Không trả một cancellation handle.
      setTimeout(() => {
        resolve([{ id: query.length, title: query }]);
      }, delayMs);
    });
  }
}
~~~

### Component sở hữu điểm ghi trạng thái

~~~typescript
import {
  ChangeDetectionStrategy, Component, DestroyRef,
  inject, signal
} from '@angular/core';
import { Course, LegacyCourseApi } from './legacy-course-api';

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Course[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-legacy-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="search">Tìm khóa học</label>
    <input
      id="search"
      type="search"
      [value]="query()"
      (input)="onInput($event)"
    />

    @let s = state();
    @switch (s.kind) {
      @case ('idle') {
        <p>Nhập ít nhất hai ký tự.</p>
      }
      @case ('loading') {
        <p role="status">Đang tìm "{{ s.query }}"...</p>
      }
      @case ('error') {
        <p role="alert">{{ s.message }}</p>
      }
      @case ('success') {
        <p>Tìm thấy {{ s.items.length }} khóa học.</p>
        <ul>
          @for (course of s.items; track course.id) {
            <li>{{ course.title }}</li>
          } @empty {
            <li>Không có kết quả.</li>
          }
        </ul>
      }
    }
  `
})
export class LegacySearchComponent {
  private readonly api = inject(LegacyCourseApi);
  private readonly destroyRef = inject(DestroyRef);
  private generation = 0;

  private readonly queryWritable = signal('');
  private readonly stateWritable = signal<SearchState>({ kind: 'idle' });

  readonly query = this.queryWritable.asReadonly();
  readonly state = this.stateWritable.asReadonly();

  onInput(event: Event): void {
    this.setQuery((event.target as HTMLInputElement).value);
  }

  setQuery(rawQuery: string): void {
    const query = rawQuery.trim();
    this.queryWritable.set(rawQuery);

    // Vô hiệu hóa mọi yêu cầu trước, kể cả khi query hiện tại rỗng.
    const requestId = ++this.generation;

    if (query.length < 2) {
      this.stateWritable.set({ kind: 'idle' });
      return;
    }

    this.stateWritable.set({ kind: 'loading', query });

    // Promise vẫn chạy đến khi xong; chỉ kết quả hiện hành có quyền ghi.
    void Promise.resolve()
      .then(() => this.api.search(query))
      .then(
        items => {
          if (this.destroyRef.destroyed ||
              requestId !== this.generation) return;

          this.stateWritable.set({ kind: 'success', query, items });
        },
        () => {
          if (this.destroyRef.destroyed ||
              requestId !== this.generation) return;

          this.stateWritable.set({
            kind: 'error',
            query,
            message: 'Không thể tải kết quả. Vui lòng thử lại.'
          });
        }
      );
  }
}
~~~

**Từng hàng rào bảo vệ trong ví dụ:**

1. `generation` tăng **trước** khi quyết định có gọi SDK hay không. Người dùng xóa hết từ khóa khiến request cũ mất quyền ghi.
2. `requestId` được giữ riêng cho lượt yêu cầu; khi Promise hoàn tất, so sánh ID với `generation` hiện hành.
3. `destroyRef.destroyed` chặn callback cập nhật Signal sau khi component đã bị hủy. **Không** có nghĩa Promise đã bị dừng; nó chỉ bỏ qua kết quả.
4. Nhánh lỗi **cũng so sánh ID**, để lỗi của request cũ không ghi đè kết quả thành công mới.
5. `Promise.resolve().then(...)` đưa lời gọi SDK vào chuỗi Promise, để cả trường hợp SDK ném lỗi đồng bộ được chuyển đến nhánh xử lý lỗi của chuỗi.

Ví dụ cố ý giữ quy trình đơn giản, **chưa debounce** các lần nhập. Nếu SDK tính phí theo request hoặc tác vụ rất nặng, một cơ chế chỉ bỏ kết quả cũ **không tiết kiệm** công việc đã bắt đầu. Cần giảm số lần gọi bằng debounce/throttling hoặc chính sách yêu cầu khác **trước khi khởi chạy SDK** nếu nghiệp vụ cho phép; không được giả định gate là cancellation.

### Quy tắc trách nhiệm

`queryWritable` và `stateWritable` là các Signal ghi **private**; template chỉ đọc các Signal đã expose qua `asReadonly()`. Không ghi thẳng từ callback của SDK vào một service/store khác mà bỏ qua request ID. Nếu state thuộc service dùng chung cho nhiều component, bộ đếm và điểm commit cũng nên thuộc **chính service** đó, không đặt generation riêng lẻ ở mỗi component rồi cùng ghi vào store dùng chung.

## 7. Mẫu RxJS: giữ công việc chạy nhưng bỏ emission lỗi thời

Nếu SDK trả Promise **và toàn bộ kết quả chỉ được sử dụng qua Observable**, `switchMap` đã cung cấp cơ chế bỏ emission cũ. Đây thường là cách tổ chức dễ kiểm soát hơn khi đầu vào đến từ form, router hoặc nhiều stream khác nhau.

~~~typescript
import { AsyncPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, concat, defer, distinctUntilChanged,
  from, map, of, shareReplay, startWith, switchMap, timer
} from 'rxjs';
import { Course, LegacyCourseApi } from './legacy-course-api';

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Course[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-reactive-legacy-search',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="keyword">Tìm khóa học</label>
    <input id="keyword" [formControl]="keyword" />
    @if (state$ | async; as state) {
      @switch (state.kind) {
        @case ('idle') { <p>Hãy nhập từ khóa.</p> }
        @case ('loading') { <p>Đang tải {{ state.query }}...</p> }
        @case ('error') { <p role="alert">{{ state.message }}</p> }
        @case ('success') {
          <ul>
            @for (course of state.items; track course.id) {
              <li>{{ course.title }}</li>
            } @empty { <li>Không có kết quả.</li> }
          </ul>
        }
      }
    }
  `
})
export class ReactiveLegacySearchComponent {
  private readonly api = inject(LegacyCourseApi);
  readonly keyword = new FormControl('', { nonNullable: true });

  readonly state$ = this.keyword.valueChanges.pipe(
    startWith(this.keyword.value),
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>({ kind: 'idle' });
      }

      return concat(
        of<SearchState>({ kind: 'loading', query }),
        timer(250).pipe(
          switchMap(() =>
            defer(() => from(this.api.search(query)))
          ),
          map((items): SearchState => ({
            kind: 'success', query, items
          })),
          catchError(() => of<SearchState>({
            kind: 'error',
            query,
            message: 'Tải dữ liệu thất bại.'
          }))
        )
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
~~~

Sơ đồ:

~~~mermaid
flowchart TD
    I["FormControl.valueChanges"] --> N["trim + distinctUntilChanged"]
    N --> SW["switchMap ngoài: thay yêu cầu"]
    SW --> VALID{"Query đủ dài?"}
    VALID -->|Không| IDLE["Phát idle, hủy nhánh cũ"]
    VALID -->|Có| LOAD["Phát loading"]
    LOAD --> WAIT["Chờ 250 ms"]
    WAIT --> PROMISE["defer: khởi chạy Promise SDK"]
    PROMISE -->|Resolve của nhánh còn sống| OK["success(items)"]
    PROMISE -->|Reject của nhánh còn sống| ERR["error(message)"]
    IDLE --> SHARE["shareReplay"]
    OK --> SHARE
    ERR --> SHARE
    LOAD --> SHARE
    SHARE --> UI["AsyncPipe → UI"]
~~~

**Phân tích hành vi:**

- `timer(250)` nằm **trong switchMap ngoài cùng**, vì vậy event mới sẽ hủy cả thời gian chờ lẫn đường nhận kết quả cũ. Khi event đến trước khi timer xong, SDK **chưa được gọi**.
- `defer(() => from(this.api.search(query)))` chỉ tạo Promise khi inner Observable thực sự được đăng ký sau thời gian chờ.
- Nếu SDK **đã bắt đầu** và không hỗ trợ hủy, công việc vẫn chạy sau khi inner bị unsubscribe, nhưng `from(Promise)` không tiếp tục gửi kết quả tới subscriber đã đóng.
- Giá trị query rỗng vẫn đi **qua switchMap** để hủy nhánh đang hoạt động. Đặt `filter(query => query.length >= 2)` trước `switchMap` sẽ làm mất tín hiệu xóa từ khóa và có thể để request cũ tiếp tục cập nhật kết quả.
- `catchError` ở **nhánh inner** chuyển lỗi thành state thay vì làm chết toàn bộ luồng nhập; từ khóa tiếp theo vẫn có thể kích hoạt tìm kiếm.
- `shareReplay` chia sẻ pipeline giữa subscriber của cùng `state$`, tránh tự gọi lại SDK trong một lượt khi nhiều nơi cùng đọc.

**Giới hạn:** `distinctUntilChanged` không tạo request mới khi người dùng yêu cầu retry với **đúng từ khóa đã chuẩn hóa**. Muốn có nút thử lại cùng query, hãy hợp nhất sự kiện retry thành một lượt yêu cầu mới có ID riêng; đừng trông chờ gõ lại cùng text sẽ phát lại emission.

## 8. Những đường ghi nằm ngoài luồng RxJS

Một hệ thống thật có thể nhận kết quả qua nhiều tuyến: Promise từ SDK, push event từ WebSocket, một worker khác, hoặc NgRx Effect độc lập. Đặt `switchMap` ở **một** tuyến không đương nhiên điều phối **mọi tuyến** có quyền ghi cùng state.

~~~mermaid
flowchart TD
    REQ["Yêu cầu mới, requestId = 42"] --> ACTIVE[("activeRequestId = 42")]
    A["Promise SDK trả result ID 41"] --> GATE{"ID có bằng activeRequestId?"}
    B["Effect/HTTP trả result ID 42"] --> GATE
    C["Push message trả result ID 39"] --> GATE
    ACTIVE -. "Phiên bản hiện hành" .-> GATE
    GATE -->|Có| COMMIT["Cập nhật state"]
    GATE -->|Không| DROP["Bỏ kết quả stale"]
    COMMIT --> UI["Template / Selector / Signal"]
~~~

Quy tắc hiệu quả là **mọi writer đều đi qua cùng một cổng kiểm tra**. Khi dữ liệu đã chuyển thành action có `requestId`, reducer NgRx có thể thực thi cổng này. Với service Signals, method nội bộ như `applyResult(requestId, result)` có thể là điểm chấp nhận duy nhất.

**Không áp dụng request ID một cách máy móc cho mọi dữ liệu.** Nếu WebSocket gửi bản cập nhật trạng thái *toàn cục* với `entityVersion` do server quyết định, version của thực thể có thể là ràng buộc đúng hơn ID yêu cầu UI. Cần xác định rõ nghiệp vụ đang so sánh **độ mới của ý định tìm kiếm**, **độ mới của bản ghi server** hay **thứ tự lệnh thay đổi dữ liệu**.

## 9. NgRx: khóa quyền ghi kết quả cũ ngay trong reducer

Với NgRx, một cách bảo vệ bền vững là gắn `requestId` vào **action yêu cầu**, truyền theo `success/failure` và kiểm tra trong reducer. Khi nhiều effect hoặc cơ chế phát action khác nhau tồn tại, reducer vẫn giữ được một quy tắc commit thống nhất.

### Actions và state

~~~typescript
import { createAction, props } from '@ngrx/store';

export interface Course {
  id: number;
  title: string;
}

export const searchRequested = createAction(
  '[Courses] Search Requested',
  props<{ requestId: number; query: string }>()
);

export const searchSucceeded = createAction(
  '[Courses] Search Succeeded',
  props<{
    requestId: number;
    items: readonly Course[];
  }>()
);

export const searchFailed = createAction(
  '[Courses] Search Failed',
  props<{ requestId: number; message: string }>()
);

export const searchCleared = createAction(
  '[Courses] Search Cleared'
);
~~~

Trạng thái giữ **ID hiện hành**, không chỉ giữ query:

~~~typescript
import { createReducer, on } from '@ngrx/store';
import {
  Course, searchCleared, searchFailed,
  searchRequested, searchSucceeded
} from './course.actions';

export interface CourseSearchState {
  readonly activeRequestId: number | null;
  readonly query: string;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly items: readonly Course[];
  readonly error: string | null;
}

export const initialState: CourseSearchState = {
  activeRequestId: null,
  query: '',
  status: 'idle',
  items: [],
  error: null
};

export const courseSearchReducer = createReducer(
  initialState,
  on(searchRequested, (state, { requestId, query }) => ({
    ...state,
    activeRequestId: requestId,
    query,
    status: 'loading' as const,
    error: null
  })),
  on(searchSucceeded, (state, { requestId, items }) => {
    if (requestId !== state.activeRequestId) return state;
    return {
      ...state,
      items,
      status: 'success' as const,
      error: null
    };
  }),
  on(searchFailed, (state, { requestId, message }) => {
    if (requestId !== state.activeRequestId) return state;
    return {
      ...state,
      status: 'error' as const,
      error: message
    };
  }),
  on(searchCleared, state => ({
    ...state,
    activeRequestId: null,
    query: '',
    items: [],
    status: 'idle' as const,
    error: null
  }))
);
~~~

Ở đây `searchCleared` đặt `activeRequestId = null`, vô hiệu hóa mọi kết quả còn đang bay. Reducer **không gọi API** và không cần biết Promise cũ đã ngừng thật hay chưa. Điều kiện `requestId !== state.activeRequestId` được áp dụng cả đường thành công lẫn thất bại.

### Effect xử lý bất đồng bộ

~~~typescript
import { inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, defer, from, map, of, switchMap } from 'rxjs';
import {
  searchFailed, searchRequested, searchSucceeded
} from './course.actions';
import { LegacyCourseApi } from './legacy-course-api';

export const searchCoursesEffect = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(LegacyCourseApi)
  ) => actions$.pipe(
    ofType(searchRequested),
    switchMap(({ requestId, query }) =>
      defer(() => from(api.search(query))).pipe(
        map(items => searchSucceeded({ requestId, items })),
        catchError(() => of(searchFailed({
          requestId,
          message: 'Không thể tải khóa học'
        })))
      )
    )
  ),
  { functional: true }
);
~~~

Trong mô hình này, `switchMap` tránh dispatch kết quả từ nhánh effect đã bị thay thế. Reducer vẫn giữ kiểm tra ID như **hàng rào thứ hai** nếu có action được dispatch từ nguồn khác hoặc một tác vụ không tuân theo vòng đời của effect.

**Điều kiện bắt buộc:** `requestId` phải được tạo **khi phát sinh lượt yêu cầu mới** và có tính duy nhất trong phạm vi quản lý state, chứ không tạo lại tùy tiện trong effect sau khi reducer đã nhận action. Một facade/service có thể cấp số tăng dần rồi dispatch `searchRequested({requestId, query})`. Nếu state được tái khởi tạo giữa các phiên hoặc có nhiều cửa sổ, cần chính sách ID phù hợp hơn một bộ đếm cục bộ.

### Kiểm thử reducer cho action stale

~~~typescript
import {
  courseSearchReducer, initialState
} from './course.reducer';
import {
  searchRequested, searchSucceeded, searchFailed
} from './course.actions';

describe('courseSearchReducer: chống ghi đè cũ', () => {
  it('chỉ nhận kết quả của request mới nhất', () => {
    const stateA = courseSearchReducer(
      initialState,
      searchRequested({ requestId: 1, query: 'A' })
    );
    const stateB = courseSearchReducer(
      stateA,
      searchRequested({ requestId: 2, query: 'B' })
    );

    const successB = courseSearchReducer(
      stateB,
      searchSucceeded({
        requestId: 2,
        items: [{ id: 2, title: 'B' }]
      })
    );
    const lateA = courseSearchReducer(
      successB,
      searchSucceeded({
        requestId: 1,
        items: [{ id: 1, title: 'A' }]
      })
    );
    const lateErrorA = courseSearchReducer(
      lateA,
      searchFailed({ requestId: 1, message: 'Lỗi A' })
    );

    expect(lateA).toBe(successB);
    expect(lateErrorA).toBe(successB);
    expect(lateErrorA.items).toEqual([{ id: 2, title: 'B' }]);
    expect(lateErrorA.status).toBe('success');
  });
});
~~~

Reducer là hàm thuần nên test này không cần timer, network hoặc SDK thật. Nó kiểm chứng **quyền ghi state**, không kiểm chứng việc hủy tài nguyên phía server.

## 10. Kiểm thử Promise không hủy: ép B về trước A

Muốn chứng minh gate thực sự hoạt động, cần điều khiển thời điểm hai Promise hoàn tất thay vì dựa vào độ trễ không ổn định.

Một helper `deferred` cho phép test chủ động gọi `resolve`:

~~~typescript
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}
~~~

Ví dụ kiểm thử Angular component `LegacySearchComponent` ở mục 6; dùng adapter giả, không tạo request mạng:

~~~typescript
import { TestBed } from '@angular/core/testing';
import { LegacySearchComponent } from './legacy-search.component';
import { LegacyCourseApi, Course } from './legacy-course-api';

describe('LegacySearchComponent', () => {
  it('không cho A cũ ghi đè B mới', async () => {
    const a = deferred<readonly Course[]>();
    const b = deferred<readonly Course[]>();
    const search = jasmine.createSpy('search')
      .and.returnValues(a.promise, b.promise);

    TestBed.configureTestingModule({
      imports: [LegacySearchComponent],
      providers: [
        { provide: LegacyCourseApi, useValue: { search } }
      ]
    });

    const fixture = TestBed.createComponent(LegacySearchComponent);
    const component = fixture.componentInstance;

    component.setQuery('angular');
    component.setQuery('rxjs');

    // Cho microtask Promise.resolve().then(api.search) chạy.
    await Promise.resolve();

    b.resolve([{ id: 2, title: 'Khóa RxJS' }]);
    await Promise.resolve();
    await Promise.resolve();

    expect(component.state()).toEqual({
      kind: 'success',
      query: 'rxjs',
      items: [{ id: 2, title: 'Khóa RxJS' }]
    });

    a.resolve([{ id: 1, title: 'Khóa Angular' }]);
    await Promise.resolve();
    await Promise.resolve();

    // A đã hoàn tất nhưng không còn quyền thay đổi state.
    expect(component.state()).toEqual({
      kind: 'success',
      query: 'rxjs',
      items: [{ id: 2, title: 'Khóa RxJS' }]
    });

    fixture.destroy();
  });
});
~~~

Tùy môi trường test Angular đang dùng (Zone hoặc zoneless), có thể cần cơ chế flush microtask/chờ ổn định tương ứng. Điều quan trọng không phải số lần gọi `await Promise.resolve()` cố định, mà là **test chủ động điều khiển hai Promise và chờ callback state hoàn tất trước khi assert**.

### Những ca không được bỏ qua

| Tình huống | Thứ tự trả kết quả | Điều cần khẳng định |
| --- | --- | --- |
| A rồi B, B nhanh hơn | B thành công → A thành công | State vẫn là B |
| A rồi B, A báo lỗi muộn | B thành công → A lỗi | Lỗi A không ghi đè B |
| A rồi xóa từ khóa | State idle → A hoàn tất | State vẫn idle |
| A → B → A | A lần 3 thành công → A lần 1 về muộn | Chỉ kết quả của **ID lần 3** có quyền ghi |
| Người dùng rời component | Component bị hủy → Promise resolve | Không còn gọi `state.set` lên component đã hủy |
| Promise lỗi hiện hành | B thất bại khi B đang là request mới nhất | State chuyển sang error của B |
| Retry cùng query | Tạo request mới với ID mới | Retry có quyền ghi; kết quả lượt trước thì không |
| Hai writer khác nhau | Effect và callback SDK cùng nhận kết quả | Cùng đi qua kiểm tra version/ID |

## 11. Kiểm thử switchMap bằng thời gian ảo

Với luồng RxJS thuần, `TestScheduler` giúp kiểm chứng việc unsubscribe nhánh cũ và chỉ phát kết quả mới. Ở đây, các Observable nội bộ là **nguồn cold mô phỏng** để kiểm tra cơ chế delivery của `switchMap`; chúng không chứng minh Promise thật hoặc server đã dừng.

~~~typescript
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('switchMap: chỉ phát dữ liệu mới nhất', () => {
  it('không phát kết quả của nhánh A bị thay thế', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      const queries$ = hot('a--b---|', { a: 'A', b: 'B' });

      const results$ = queries$.pipe(
        switchMap(query =>
          query === 'A'
            ? cold('------x|', { x: 'A-result' })
            : cold('--y|', { y: 'B-result' })
        )
      );

      // A dự kiến phát tại frame 6 nhưng đã bị hủy ở frame 3.
      // B phát tại frame 5; outer complete tại frame 7.
      expectObservable(results$).toBe('-----y-|', {
        y: 'B-result'
      });
    });
  });
});
~~~

Để kiểm tra công việc **không thể hủy** vẫn tiếp tục, dùng một spy bên trong Promise/SDK và một deferred test riêng: assert rằng công việc A vẫn có thể resolve, nhưng state/observer không nhận kết quả A.

## 12. Các phương án khác và giới hạn của chúng

### AbortController: khi nguồn hỗ trợ dừng thật

Nếu adapter có thể truyền `AbortSignal` đến `fetch` hoặc một API hỗ trợ abort, nên nối thao tác unsubscribe vào `abort()` để giảm tài nguyên client:

~~~typescript
import { Observable } from 'rxjs';

function fetchText$(url: string): Observable<string> {
  return new Observable<string>(subscriber => {
    const controller = new AbortController();

    fetch(url, { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.text();
      })
      .then(text => {
        if (subscriber.closed) return;
        subscriber.next(text);
        subscriber.complete();
      })
      .catch(error => {
        if (!subscriber.closed) subscriber.error(error);
      });

    return () => controller.abort();
  });
}
~~~

Khi `switchMap` unsubscribe inner trên, teardown gọi `abort()`. Nhưng **server có thể đã nhận yêu cầu**; abort client không phải là cơ chế giao dịch đảo ngược. Nếu hành động ghi dữ liệu có thể tạo side effect vĩnh viễn, cần ràng buộc idempotency/phiên bản ở server.

### Version do server cấp: tránh cập nhật thực thể sai thứ tự

Request ID thuộc UI giải quyết **“ý định người dùng nào hiện hành?”**. Với nhiều nguồn cập nhật cùng một entity, có thể cần `revision` hoặc `updatedAt` do backend cấp và chỉ chấp nhận bản ghi mới hơn theo giao thức backend. Không tùy tiện dùng đồng hồ client để quyết định dữ liệu nào mới hơn: đồng hồ các thiết bị có thể lệch, và timestamp không nhất thiết thay thế được một revision có thứ tự xác định.

### Debounce và cache không thay thế gate

- `debounceTime` giảm số lần khởi chạy request khi thao tác nhập liên tục, nhưng một request **đã bắt đầu** vẫn có thể trả muộn.
- `shareReplay` chia sẻ/cached emission từ một Observable; nó **không** kiểm tra tính hợp lệ của một callback SDK đang ghi trực tiếp vào state ngoài pipeline.
- `distinctUntilChanged` lọc giá trị đầu vào trùng; nó **không** giải quyết A → B → A nếu hai yêu cầu A có dữ liệu khác nhau.
- `takeUntilDestroyed` đóng subscription theo vòng đời Angular; nó **không** ngăn Promise vốn không hủy được tự hoàn tất và gọi side effect ngoài subscription.
- `mergeMap` cho phép chạy song song; nếu cùng viết một state “mới nhất”, cần điều kiện version ở điểm ghi hoặc quy tắc thứ tự khác.

## 13. Checklist triển khai chống kết quả cũ

Khi duyệt một luồng bậc cao trong Angular, hãy trả lời:

1. **Ai tạo request?** Event đến từ form, Signal, router, action NgRx hay SDK?
2. **Ai quyết định request hiện hành?** Có một chủ sở hữu `activeRequestId` hoặc một subscription `switchMap` rõ ràng không?
3. **Nguồn có thật sự abort được không?** Nếu không, code còn nơi nào ghi state **ngoài observer**?
4. **Vị trí commit ở đâu?** Mọi writer có phải kiểm tra ID/version tại đó không?
5. **Khi input rỗng, route đổi hoặc component bị hủy**, yêu cầu trước có bị vô hiệu hóa không?
6. **Nhánh lỗi** có chịu quy tắc chống stale giống nhánh thành công không?
7. **Retry cùng query** có tạo một lượt yêu cầu mới, thay vì bị `distinctUntilChanged` chặn không?
8. **A → B → A** có phân biệt lượt A đầu với lượt A cuối không?
9. **HTTP/server side effect** có cần thêm idempotency, request sequencing hoặc optimistic concurrency ở backend không?
10. **Test** đã ép kết quả về sai thứ tự và chứng minh state cuối vẫn đúng chưa?

## 14. Bài tập tự thực hành

**Tình huống:** ứng dụng Angular dùng SDK đối tác trả `Promise<PriceQuote>`, không có AbortSignal hay hàm cancel. Người dùng chọn gói đăng ký lần lượt `basic → pro → basic`. Ba lần gọi SDK đều được gửi, thời gian phản hồi có thể đảo thứ tự. Giao diện phải hiển thị giá của **lượt chọn mới nhất**, phân biệt `idle/loading/success/error` và không cập nhật sau khi component bị hủy.

### Yêu cầu

1. Vẽ sequence diagram cho ba lượt yêu cầu và chỉ rõ nơi kết quả cũ bị bỏ.
2. Thiết kế kiểu state và request ID; giải thích vì sao **so sánh tên gói** là không đủ.
3. Chọn cách tổ chức **`switchMap` với `from(Promise)`** hoặc một method cập nhật **Signal với generation guard**; nêu ưu/nhược điểm.
4. Thêm hành vi khi người dùng chọn “không có gói”: màn hình chuyển `idle` và mọi Promise trước đó mất quyền ghi.
5. Viết kiểm thử cho lượt cuối thành công trước lượt đầu và lượt giữa lỗi muộn.
6. Giải thích tại sao giải pháp của bạn bảo vệ UI nhưng **không hủy ba tác vụ** đã bắt đầu trong SDK.

### Gợi ý tự đối chiếu

Một thiết kế generation phù hợp:

~~~typescript
interface PriceQuote {
  plan: 'basic' | 'pro';
  amount: number;
}

type QuoteState =
  | { kind: 'idle' }
  | { kind: 'loading'; plan: PriceQuote['plan'] }
  | { kind: 'success'; quote: PriceQuote }
  | { kind: 'error'; plan: PriceQuote['plan']; message: string };

let activeId = 0;
let quoteState: QuoteState = { kind: 'idle' };

async function choosePlan(
  plan: PriceQuote['plan'] | null,
  sdk: (plan: PriceQuote['plan']) => Promise<PriceQuote>
): Promise<void> {
  const id = ++activeId;

  if (plan === null) {
    quoteState = { kind: 'idle' };
    return;
  }

  quoteState = { kind: 'loading', plan };
  try {
    const quote = await sdk(plan);
    if (id !== activeId) return;
    quoteState = { kind: 'success', quote };
  } catch {
    if (id !== activeId) return;
    quoteState = {
      kind: 'error', plan, message: 'Không lấy được báo giá'
    };
  }
}
~~~

Đây là code minh họa logic thuần. Khi đặt vào Angular, state nên được sở hữu bởi Signal/store và khi sử dụng callback Promise trực tiếp trong component, cần kiểm tra thêm vòng đời trước khi ghi. Lượt `basic` cuối có ID **khác** lượt `basic` đầu. Khi lượt đầu hoàn tất muộn, ID không khớp, vì vậy không thay thế báo giá hiện hành; nhưng SDK vẫn có thể hoàn thành công việc đã chạy ở nền.

## Tổng kết

Với nguồn không hỗ trợ hủy, phải phân biệt **công việc có ngừng chạy không** với **kết quả có còn quyền cập nhật UI không**. `switchMap` đóng subscription cũ và ngăn emission cũ đi tới observer còn hoạt động; nó không dừng một Promise, job server hoặc side effect ghi state nằm ngoài luồng. Khi có nhiều writer hoặc callback khó kiểm soát, hãy gắn **request ID/version**, vô hiệu hóa lượt cũ ngay khi ý định thay đổi và kiểm tra ID trên **mọi đường thành công/lỗi trước khi ghi state**. Kết hợp thiết kế đó với Signals, RxJS hoặc reducer NgRx và kiểm thử cố ý đảo thứ tự phản hồi sẽ giúp giao diện Angular luôn phản ánh đúng yêu cầu hiện hành.
