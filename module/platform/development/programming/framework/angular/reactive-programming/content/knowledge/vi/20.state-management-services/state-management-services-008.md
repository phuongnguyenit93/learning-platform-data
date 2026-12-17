# Reset state khi đổi ngữ cảnh, người dùng hoặc phiên làm việc

Hãy tưởng tượng một ứng dụng Angular quản lý yêu cầu thuê thiết bị. Người dùng An đang xem yêu cầu của không gian làm việc **A**; sau đó chuyển sang không gian **B**, đăng xuất, rồi đăng nhập lại bằng tài khoản khác. Nếu service trạng thái giữ `selectedRequestId`, bộ lọc, response HTTP hoặc cache của A, màn hình B có thể thoáng hiển thị dữ liệu cũ. Nguy hiểm hơn, một request A đang chạy có thể trả về sau khi ngữ cảnh đã đổi và ghi đè danh sách B.

Bài thuộc chương **Dịch vụ trạng thái** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Bài này giải quyết một trách nhiệm quan trọng của service quản lý state: **đưa state về đúng phạm vi khi ngữ cảnh nghiệp vụ, danh tính người dùng hoặc phiên làm việc thay đổi**.

Reset không chỉ là `items.set([])`. Một thiết kế đáng tin cậy cần trả lời đủ bốn câu hỏi:

1. **Phạm vi nào đã thay đổi?** Người dùng, tenant/không gian làm việc, dự án, route hay một lần đăng nhập mới?
2. **State nào phải bỏ?** Bộ lọc, lựa chọn, quyền tương tác, dữ liệu tải trước, cache, lỗi và cờ loading?
3. **Công việc nào phải dừng?** HTTP, polling, WebSocket, subscription, timer hay effect có tài nguyên?
4. **Nếu kết quả cũ vẫn đến thì sao?** Làm thế nào để nó không được phép xuất hiện trong giao diện hay ghi vào kho dữ liệu mới?

Các ví dụ dùng TypeScript `strict`, Angular standalone, Signals và RxJS 7. Tình huống user/tenant trong bài chỉ minh họa **quản lý state phía client**; xác thực, phân quyền và cô lập dữ liệu thật **phải được backend kiểm tra**, không được dựa vào việc giao diện đã xóa state.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **reset giá trị**, **hủy subscription**, **vô hiệu hóa cache** và **kết thúc phiên xác thực**.
2. Thiết kế một `SessionScope` có người dùng, tenant và **epoch** để phân biệt những lần chuyển ngữ cảnh, kể cả đăng nhập lại cùng tài khoản.
3. Tạo service quản lý scope với một nguồn sự thật và sự kiện thay đổi rõ ràng.
4. Dùng `switchMap` để ngắt HTTP theo scope, `catchError` trong inner để không làm chết luồng dài hạn.
5. Reset state cục bộ như từ khóa, ID được chọn và trang đang xem đúng thời điểm scope thay đổi.
6. Ngăn response cũ được render bằng **scope tag/epoch guard** và xử lý callback Promise không thể hủy.
7. Tổ chức cache theo phạm vi người dùng/tenant/phiên và vô hiệu hóa trên logout hoặc đổi quyền.
8. Chọn scope DI, route-scoped service hoặc NgRx Store phù hợp với vòng đời.
9. Kiểm thử logout/chuyển tenant khi request còn chạy, đổi người dùng, đổi phiên cùng người dùng và reset lựa chọn.

## 2. Những kiểu ngữ cảnh có thể làm state hết hiệu lực

“Ngữ cảnh” không chỉ là một route URL. Nó là tập điều kiện quyết định **dữ liệu nào được phép hiển thị và hành động nào còn hợp lệ**.

| Thay đổi | Ví dụ | State thường phải reset hoặc kiểm tra lại |
|---|---|---|
| **Người dùng** | An đăng xuất, Bình đăng nhập | Mọi dữ liệu cá nhân, cache theo user, selection, draft nhạy cảm, request đang chờ |
| **Phiên làm việc** | An đăng xuất rồi đăng nhập lại | Dữ liệu thuộc phiên trước, quyền cũ, request/callback mang scope cũ, đôi khi cả state của cùng user |
| **Tenant/workspace** | User đang ở workspace A đổi sang B | Danh sách thuộc tenant, bộ lọc/ID chọn theo tenant, cache tenant và request cũ |
| **Dự án/tài nguyên** | Chuyển từ dự án X sang Y | State phục vụ một project, subscription WebSocket/timer của X |
| **Route hoặc tab** | Rời trang chi tiết hợp đồng | State riêng của view, listener và subscription của component |
| **Quyền truy cập** | Vai trò của user bị thu hồi | Dữ liệu/khả năng thao tác phụ thuộc quyền, cache và state không còn được phép xem |

Có thể **giữ** một số state không nhạy cảm giữa các scope, ví dụ chế độ giao diện sáng/tối hoặc số dòng mỗi trang nếu sản phẩm quy định đó là sở thích toàn ứng dụng. Nhưng không được tự động giữ một `selectedRequestId` hoặc danh sách có dữ liệu tenant A trên trang tenant B.

Một quy tắc thực tế:

> State thuộc scope nào thì chỉ có hiệu lực trong scope đó. Khi scope đổi, hoặc **destroy toàn bộ chủ sở hữu state**, hoặc **reset và từ chối dữ liệu cũ** trước khi hiển thị scope mới.

**Không nhầm làm sạch giao diện với bảo mật.** Frontend có thể xóa cache và ẩn dữ liệu cũ, nhưng máy chủ vẫn phải xác thực token, kiểm tra quyền đối với tenant, resource ID và mọi HTTP request. Không tin `tenantId` gửi từ browser như bằng chứng người dùng có quyền truy cập.

## 3. Reset, teardown và invalidation là ba thao tác khác nhau

Giả sử trang đang có:

```ts
// Biểu diễn ý tưởng: ba loại tài nguyên độc lập.
const query = signal('máy ảnh');
const selectedId = signal<string | null>('R-17');
const requests$ = http.get<readonly RentalRequest[]>('/api/rental-requests');
```

Khi ngữ cảnh đổi, chỉ thực hiện:

```ts
query.set('');
selectedId.set(null);
```

thì mới reset **hai giá trị UI**. Một subscription HTTP cũ có thể vẫn đang chạy; kết quả HTTP có thể vẫn được cache hoặc viết vào state sau đó.

Ngược lại, chỉ `unsubscribe()` HTTP không tự xóa dữ liệu `success` đã lưu trong Signal hoặc `shareReplay`; nếu giao diện tiếp tục đọc cache, nó vẫn có thể hiện bản ghi cũ.

| Thao tác | Giải quyết | Không tự giải quyết |
|---|---|---|
| `signal.set(initial)` | Giá trị state cục bộ hiện tại | HTTP đang chạy, callback ngoài, cache của nơi khác |
| `Subscription.unsubscribe()` | Dừng theo dõi và gọi teardown của Observable | Xóa state đã phát, hoàn tác công việc server |
| `switchMap` nhận scope mới | Unsubscribe inner Observable của scope cũ | Callback không thuộc inner, cache độc lập, rollback HTTP POST |
| `cache.clear()` hoặc đổi cache key | Không tái sử dụng kết quả đã lưu | Ngắt subscription đã giữ một Observable cũ |
| Destroy component/injector | Cleanup các tài nguyên gắn với vòng đời đó | Xóa singleton root/store dùng chung nếu không được reset |
| Logout qua hệ thống xác thực | Kết thúc/ngắt phiên theo hợp đồng auth | Không nhất thiết tự reset mọi state do component/service khác lưu |

Thiết kế đầy đủ cần **cả reset + cancellation + guard/cache invalidation**, theo mức độ rủi ro của dữ liệu.

```mermaid
flowchart TD
  A[Auth / tenant / phiên được xác minh thay đổi] --> B[Chốt scope mới + epoch mới]
  B --> C[Reset local UI state]
  B --> D[Hủy các subscription/request của scope cũ]
  B --> E[Vô hiệu cache theo scope cũ]
  B --> F[Chặn view đọc state có epoch cũ]
  D --> G[Chạy request cho scope mới nếu được phép]
  G --> H[Chỉ công bố kết quả thuộc scope hiện hành]
```

## 4. Vì sao chỉ so `userId` hoặc `tenantId` chưa đủ?

Giả sử An đăng nhập, tải yêu cầu thuê, đăng xuất rồi đăng nhập lại **cùng An**. `userId` vẫn giống nhau nhưng phiên trước có thể đã bị thu hồi quyền hoặc bắt đầu khi hệ thống có context khác. Tương tự, người dùng đổi nhanh tenant **A → B → A**; request từ A **lượt đầu** không nên được chấp nhận như request A **lượt sau** chỉ vì cùng `tenantId`.

Hãy dùng **epoch/generation** tăng mỗi lần scope được thay thế:

```ts
type SessionScope =
  | { readonly kind: 'signed-out'; readonly epoch: number }
  | {
      readonly kind: 'active';
      readonly epoch: number;
      readonly userId: string;
      readonly tenantId: string;
    };
```

`epoch` là **số phiên bản state trong tiến trình ứng dụng**, không phải token xác thực hoặc ID phiên trên backend. Nó không được dùng để chứng minh quyền truy cập. Khi user/tenant/phiên thay đổi, tăng epoch. Một response được gắn với scope khi bắt đầu:

```ts
interface ScopedResponse<T> {
  readonly scopeEpoch: number;
  readonly data: T;
}
```

Trước khi hiển thị hoặc commit vào cache, có thể đối chiếu `scopeEpoch` với epoch hiện tại. So epoch giúp phân biệt **A cũ** và **A mới** trong chuỗi A → B → A. Một giá trị epoch chỉ có ý nghĩa trong vòng đời ứng dụng tạo ra nó; nếu cần ID request phân tán hoặc kiểm tra bảo mật, phải dùng hợp đồng backend riêng.

## 5. Mô hình dữ liệu cho màn hình theo scope

Ví dụ màn hình “Yêu cầu thuê thiết bị” có danh sách trên backend và một bộ lọc/selection cục bộ:

```ts
// rental-request.models.ts
export interface RentalRequest {
  readonly id: string;
  readonly equipmentTitle: string;
  readonly totalVnd: number;
}

export type ActiveScope = Extract<SessionScope, { kind: 'active' }>;

export type RemoteRequests =
  | { readonly kind: 'signed-out' }
  | { readonly kind: 'loading'; readonly scope: ActiveScope }
  | {
      readonly kind: 'success';
      readonly scope: ActiveScope;
      readonly items: readonly RentalRequest[];
    }
  | {
      readonly kind: 'failure';
      readonly scope: ActiveScope;
      readonly message: string;
    };

export type RequestsVm =
  | { readonly kind: 'signed-out' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'failure'; readonly message: string }
  | {
      readonly kind: 'success';
      readonly items: readonly RentalRequest[];
      readonly totalMatches: number;
      readonly query: string;
      readonly selected: RentalRequest | null;
    };
```

**Hai kiểu state có trách nhiệm khác nhau:** `RemoteRequests` mang `scope` để chứng minh dữ liệu thuộc lượt nào. `RequestsVm` là hợp đồng template **không phơi các khóa session/user/tenant ra HTML** khi không cần.

`loading` không chứa `items`; ví dụ chọn chính sách **không hiển thị dữ liệu cũ khi đổi scope**. Nếu cần stale-while-revalidate trong **cùng** scope, có thể lưu `previous` nhưng phải gắn epoch và bỏ dữ liệu này ngay khi scope thay đổi. Không mang stale data tenant A vào UI tenant B.

Với dữ liệu `totalVnd`, ứng dụng thực nên quy định đơn vị tiền tệ và kiểm tra tính hợp lệ của payload. Trong ví dụ này, số nguyên VND không âm là hợp đồng minh họa.

## 6. Service nguồn sự thật của phiên: một Observable và một Signal chỉ đọc

Một cách quản lý scope dễ kiểm thử là dùng **một `BehaviorSubject<SessionScope>` làm nguồn sự thật**. Angular component cần đọc đồng bộ có thể dùng `toSignal` bắt nguồn từ Observable ấy; các pipeline RxJS cũng nhận **cùng dòng thay đổi**.

```ts
// session-scope.service.ts
import { Injectable } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { BehaviorSubject } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class SessionScopeService {
  private readonly source = new BehaviorSubject<SessionScope>({
    kind: 'signed-out',
    epoch: 0,
  });

  readonly scope$ = this.source.asObservable();

  // BehaviorSubject bảo đảm phát đồng bộ ngay khi subscribe.
  readonly scope = toSignal(this.scope$, { requireSync: true });

  // Chỉ lớp auth đã xác minh identity/tenant được gọi phương thức này.
  acceptVerifiedContext(userId: string, tenantId: string): void {
    const epoch = this.source.value.epoch + 1;
    this.source.next({ kind: 'active', userId, tenantId, epoch });
  }

  // Kích hoạt khi auth xác nhận logout/phiên không còn hiệu lực.
  clearSession(): void {
    const epoch = this.source.value.epoch + 1;
    this.source.next({ kind: 'signed-out', epoch });
  }
}
```

Tác dụng của thiết kế này:

1. `source` là state **private**; component không thể trực tiếp gọi `next(...)` với userId tùy ý.
2. `scope$` phát thay đổi **đồng bộ** khi `source.next()` được gọi. Nếu facade đang subscribe, `switchMap` ở nhánh dưới sẽ nhận scope mới và teardown inner cũ trong chính dòng phát đó.
3. `scope` là Signal chỉ đọc từ `toSignal(..., { requireSync: true })`, giúp computed và template đọc scope hiện tại; không lưu thêm một WritableSignal song song để phải tự đồng bộ.
4. Mỗi thay đổi user/tenant hoặc **đăng nhập lại cùng identity** đều tăng epoch, buộc mọi dữ liệu phụ thuộc scope phải được xem xét lại.
5. `requireSync` chỉ hợp lệ vì `BehaviorSubject` phát giá trị hiện tại đồng bộ khi subscribe. **Không** dùng `requireSync: true` với HTTP hoặc các nguồn async chưa được đảm bảo phát ngay.

Tên `acceptVerifiedContext` nói rõ tiền đề: `userId` và `tenantId` phải đến từ **luồng xác thực và phân quyền đã được xác minh**. API này chỉ quản lý state client, không tự xác thực danh tính. Trong production, nên hạn chế nơi có quyền gọi nó (ví dụ adapter auth hoặc một cổng event nội bộ), không để form tùy ý quyết định mình là người dùng nào.

### Vì sao ở đây không bắt đầu từ `signal → toObservable`?

`toObservable(signal)` đưa các thay đổi Signal sang RxJS theo cơ chế ổn định/effect của Angular; một số lần `set()` đồng bộ liên tiếp có thể được gộp và emission không nhất thiết xảy ra ngay trong cùng call stack. Khi **logout cần phát tín hiệu hủy request tới mọi subscriber một cách đồng bộ**, `BehaviorSubject.next()` là một lựa chọn rõ ràng. `toSignal` được dùng **một chiều** cho nơi cần đọc Signal.

Điều đó không nghĩa mọi app phải dùng `BehaviorSubject` cho auth state. Một ứng dụng đã có luồng auth events qua RxJS, NgRx actions hoặc một cơ chế session khác có thể dùng chính nguồn đó. Mục tiêu là **không tạo hai nguồn sự thật khác nhau** và biết chính xác tại ranh giới nào lệnh hủy được phát.

## 7. Data-access service: chỉ truy cập dữ liệu của scope đã xác minh

API service nhận tenant ID như một **tham số truy vấn** để chọn dữ liệu cần đọc, không coi ID ấy là bằng chứng quyền truy cập. Backend phải kiểm tra tài khoản/token thực tế có quyền đối với tenant đó.

```ts
// rental-requests-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';

function isRentalRequest(value: unknown): value is RentalRequest {
  if (typeof value !== 'object' || value === null) return false;
  const item = value as Record<string, unknown>;
  const total = item['totalVnd'];
  return typeof item['id'] === 'string'
    && typeof item['equipmentTitle'] === 'string'
    && typeof total === 'number'
    && Number.isFinite(total)
    && Number.isInteger(total)
    && total >= 0;
}

function parseRequests(value: unknown): readonly RentalRequest[] {
  if (!Array.isArray(value) || !value.every(isRentalRequest)) {
    throw new Error('Danh sách yêu cầu thuê không hợp lệ');
  }
  return value;
}

@Injectable({ providedIn: 'root' })
export class RentalRequestsApiService {
  private readonly http = inject(HttpClient);

  list(tenantId: string): Observable<readonly RentalRequest[]> {
    return this.http.get<unknown>('/api/rental-requests', {
      params: { tenantId },
    }).pipe(
      map(parseRequests),
    );
  }
}
```

`HttpClient.get<unknown>` nhắc rằng generic TypeScript không tự validate JSON runtime; hàm parser ở biên là một phần hợp đồng dữ liệu. Khi lỗi HTTP hoặc payload không hợp lệ, lớp này để lỗi truyền qua kênh `error`; facade sẽ quyết định chuyển thành state `failure`.

Không gọi `subscribe()` bên trong API service, vì như vậy facade sẽ mất khả năng hủy đúng subscription của request cũ. Không cache một response “latest” không gắn tenant/user ở lớp này; việc dùng chung cache, nếu cần, phải định nghĩa **scope key và chính sách invalidation** rõ ràng.

## 8. Facade theo scope: hủy nguồn cũ và reset state cục bộ

Facade dưới đây được cung cấp ở phạm vi trang. Nó nhận scope từ `SessionScopeService`, dùng RxJS điều phối HTTP theo scope, giữ bộ lọc và ID chọn bằng Signals, rồi cung cấp **một VM an toàn cho template**.

```ts
// rental-requests.facade.ts
import { Injectable, computed, inject, signal } from '@angular/core';
import {
  takeUntilDestroyed,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  Observable,
  Subject,
  catchError,
  concat,
  map,
  merge,
  of,
  switchMap,
} from 'rxjs';

function sameScope(a: ActiveScope, b: ActiveScope): boolean {
  return a.epoch === b.epoch
    && a.userId === b.userId
    && a.tenantId === b.tenantId;
}

@Injectable()
export class RentalRequestsFacade {
  private readonly sessions = inject(SessionScopeService);
  private readonly api = inject(RentalRequestsApiService);
  private readonly reloadCommands = new Subject<void>();

  private readonly queryState = signal('');
  private readonly selectedIdState = signal<string | null>(null);

  readonly query = this.queryState.asReadonly();
  readonly selectedId = this.selectedIdState.asReadonly();

  private readonly remote$: Observable<RemoteRequests> =
    this.sessions.scope$.pipe(
      switchMap(scope => {
        if (scope.kind === 'signed-out') {
          return of<RemoteRequests>({ kind: 'signed-out' });
        }

        // Mỗi scope tạo một nhánh reload riêng.
        return merge(of(void 0), this.reloadCommands).pipe(
          switchMap(() => {
            const response$: Observable<RemoteRequests> =
              this.api.list(scope.tenantId).pipe(
                map((items): RemoteRequests => ({
                  kind: 'success',
                  scope,
                  items,
                })),
                catchError(() => of<RemoteRequests>({
                  kind: 'failure',
                  scope,
                  message: 'Không thể tải yêu cầu thuê. Vui lòng thử lại.',
                })),
              );

            return concat(
              of<RemoteRequests>({ kind: 'loading', scope }),
              response$,
            );
          }),
        );
      }),
    );

  // Một bridge và một subscription trong vòng đời facade.
  readonly remote = toSignal(this.remote$, {
    initialValue: { kind: 'signed-out' } as RemoteRequests,
  });

  readonly view = computed<RequestsVm>(() => {
    const current = this.sessions.scope();
    if (current.kind === 'signed-out') {
      return { kind: 'signed-out' };
    }

    const remote = this.remote();
    if (remote.kind === 'signed-out' || !sameScope(current, remote.scope)) {
      // Không bao giờ render kết quả của một scope khác hoặc epoch cũ.
      return { kind: 'loading' };
    }
    if (remote.kind === 'loading') {
      return { kind: 'loading' };
    }
    if (remote.kind === 'failure') {
      return { kind: 'failure', message: remote.message };
    }

    const query = this.queryState().trim().toLocaleLowerCase('vi');
    const items = remote.items.filter(item =>
      item.equipmentTitle.toLocaleLowerCase('vi').includes(query)
    );
    const selected = remote.items.find(
      item => item.id === this.selectedIdState()
    ) ?? null;

    return {
      kind: 'success',
      items,
      totalMatches: items.length,
      query: this.queryState(),
      selected,
    };
  });

  constructor() {
    // BehaviorSubject phát scope đầu tiên ngay khi subscribe.
    // Mỗi lần scope mới được công bố, xóa state chỉ thuộc scope cũ.
    this.sessions.scope$.pipe(
      takeUntilDestroyed(),
    ).subscribe(() => {
      this.queryState.set('');
      this.selectedIdState.set(null);
    });
  }

  setQuery(query: string): void {
    if (this.sessions.scope().kind === 'signed-out') return;
    this.queryState.set(query);
  }

  selectRequest(id: string | null): void {
    if (id === null) {
      this.selectedIdState.set(null);
      return;
    }

    const scope = this.sessions.scope();
    const remote = this.remote();
    if (scope.kind !== 'active'
      || remote.kind !== 'success'
      || !sameScope(scope, remote.scope)) {
      return;
    }
    if (remote.items.some(item => item.id === id)) {
      this.selectedIdState.set(id);
    }
  }

  reload(): void {
    if (this.sessions.scope().kind !== 'active') return;
    this.reloadCommands.next();
  }
}
```

### Bốn lớp bảo vệ trong facade

**Lớp 1 — Scope là đầu vào của `switchMap` ngoài cùng.** Khi `scope$` phát `signed-out` hoặc một active scope khác, inner của scope trước bị unsubscribe. Điều này giải phóng subscription của `reloadCommands` và của HTTP hiện hành trước khi mở nguồn mới.

**Lớp 2 — Reload cũng có `switchMap` riêng.** Trong *cùng* scope, người dùng bấm “Tải lại” lần nữa khi request cũ đang chờ thì inner cũ bị hủy, `loading` được phát và một HTTP mới bắt đầu. Nếu muốn cho phép nhiều request độc lập, toán tử có thể khác; với danh sách chỉ cần lần tải mới nhất, `switchMap` là phù hợp.

**Lớp 3 — Reset UI qua subscription theo scope.** Constructor đăng ký một lần vào `scope$` bằng `takeUntilDestroyed()` (không tham số vì constructor chạy trong injection context). Mỗi scope mới làm `queryState = ''` và `selectedIdState = null`. Đây là subscription có tác dụng phụ **có chủ đích** và được dọn theo vòng đời facade; nó không tạo HTTP.

**Lớp 4 — Chặn render bằng scope tag.** Dù dữ liệu chưa kịp bị dọn hoặc một callback ngoài gửi muộn, `view` đọc scope hiện tại và chỉ cho render `success/failure` nếu epoch, userId và tenantId khớp. Nếu không khớp, VM trả `loading` trong lúc nguồn mới được thiết lập.

**Điểm cần phân biệt:** `scope$` dùng `BehaviorSubject`, nên khi gọi `source.next(...)` thay ngữ cảnh, các subscriber RxJS thấy thay đổi **đồng bộ trong luồng gọi đó**. Điều này khác với việc chuyển một Signal qua `toObservable` rồi mặc định mong unsubscribe xảy ra đồng bộ ngay lúc `signal.set()`. Cả hai mô hình đều có thể dùng, nhưng phải hiểu ranh giới thời gian thật.

### Vì sao vẫn cần guard khi đã dùng `switchMap`?

`switchMap` kiểm soát **subscription của inner được RxJS sở hữu**. Nó không tự thu hồi một object đã được lưu trong cache khác, một Promise đã được chuyển ra callback tự do, hay một state đã được công bố trước khi scope thay đổi. Scope tag/epoch cho phép **kiểm tra quyền hiển thị của snapshot hiện tại** thay vì chỉ hy vọng không còn kết quả cũ.

Ví dụ nếu một request A đã hoàn tất và `remote` đang giữ `success(A)`, logout làm `sessions.scope()` thành `signed-out`; `view()` lập tức trả `signed-out` mà không cần truy cập `remote.items`. Nếu người dùng lại đăng nhập A ở epoch mới, kết quả A cũ mang epoch cũ **không được render như dữ liệu của phiên mới**.

**Giới hạn của ví dụ:** Nó reset query và selected ID, nhưng chưa có phân trang/draft. Nếu trang có thêm `page`, `sort`, form nhập hợp đồng hoặc selected tab chứa dữ liệu nhạy cảm, hãy đưa chúng vào cùng chính sách reset. Nếu draft cần được giữ qua chuyển route nhưng **không** qua logout, phải nêu rõ quyền sở hữu và nơi xóa.

## 9. Vòng đời cụ thể: A → B → đăng xuất → đăng nhập lại

Giả sử ban đầu:

```text
Phiên chưa xác thực
  scope = { kind: signed-out, epoch: 0 }
  UI = signed-out; không có HTTP.
```

Sau khi hệ thống auth xác minh An trong workspace A:

```text
acceptVerifiedContext("user-an", "tenant-A")
  scope = { kind: active, userId: user-an, tenantId: tenant-A, epoch: 1 }
  → reset query, selectedId
  → remote = loading(A, epoch 1)
  → HTTP GET /api/rental-requests?tenantId=tenant-A
  → success(A, epoch 1) nếu response thành công.
```

Người dùng chọn yêu cầu `R-17` và nhập từ khóa `"máy ảnh"`. Các thao tác ấy chỉ cập nhật local Signals. Khi chuyển sang workspace B:

```text
acceptVerifiedContext("user-an", "tenant-B")
  scope = { kind: active, userId: user-an, tenantId: tenant-B, epoch: 2 }
  → unsubscribe HTTP A còn đang chạy (nếu có)
  → reset query="", selectedId=null
  → VM không cho render success(A, epoch 1)
  → HTTP tải dữ liệu B và chỉ công bố state có scope B, epoch 2.
```

Logout:

```text
clearSession()
  scope = { kind: signed-out, epoch: 3 }
  → unsubscribe HTTP/stream của B
  → reset local state
  → VM = signed-out; không render thông tin người dùng trước.
```

Đăng nhập lại **cùng An, cùng tenant A**:

```text
acceptVerifiedContext("user-an", "tenant-A")
  scope = { kind: active, userId: user-an, tenantId: tenant-A, epoch: 4 }
  → không tái sử dụng success(A, epoch 1) chỉ vì trùng userId/tenantId
  → bắt đầu request của epoch 4.
```

`epoch` là một số đếm minh họa trong runtime hiện tại. Trong ứng dụng có cơ chế refresh token, không nhất thiết **mỗi lần refresh token** phải reset toàn UI: hãy định nghĩa rõ thế nào là **scope/session thực sự thay đổi**. Một token được thay thế kỹ thuật trong cùng phiên còn hiệu lực không tự tương đương logout, trừ khi chính sách auth của sản phẩm yêu cầu.

### Trường hợp A → B → A

Nếu một request A của epoch 1 trả về khi scope hiện tại đã là A của epoch 3, phép so `tenantId === 'tenant-A'` sẽ chấp nhận nhầm. So cả `epoch` ngăn trường hợp đó. Với các callback ngoài RxJS hoặc kết quả từ cache nền, kiểm tra epoch trước khi **commit** và trước khi **render** nếu có nguy cơ kết quả chạy ngoài luồng điều phối.

## 10. Component `OnPush` chỉ nhận VM không mang dữ liệu phiên cũ

Trang có một facade riêng theo phạm vi component; root service của phiên vẫn dùng chung toàn ứng dụng.

```ts
// rental-requests.component.ts
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

@Component({
  selector: 'app-rental-requests',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [RentalRequestsFacade],
  templateUrl: './rental-requests.component.html',
})
export class RentalRequestsComponent {
  readonly facade = inject(RentalRequestsFacade);
}
```

```html
<!-- rental-requests.component.html -->
@if (facade.view(); as vm) {
  @if (vm.kind === 'signed-out') {
    <p>Vui lòng đăng nhập để xem yêu cầu thuê.</p>
  } @else if (vm.kind === 'loading') {
    <p role="status">Đang tải dữ liệu của không gian hiện tại…</p>
  } @else if (vm.kind === 'failure') {
    <p role="alert">{{ vm.message }}</p>
    <button type="button" (click)="facade.reload()">Thử lại</button>
  } @else if (vm.kind === 'success') {
    <label for="request-query">Tìm theo tên thiết bị</label>
    <input
      #queryInput
      id="request-query"
      type="search"
      [value]="vm.query"
      (input)="facade.setQuery(queryInput.value)"
    />

    <button type="button" (click)="facade.reload()">Tải lại</button>
    <p>Có {{ vm.totalMatches }} yêu cầu phù hợp.</p>

    @for (request of vm.items; track request.id) {
      <article>
        <h3>{{ request.equipmentTitle }}</h3>
        <p>{{ request.totalVnd }} VND</p>
        <button type="button"
                (click)="facade.selectRequest(request.id)">
          Xem yêu cầu
        </button>
      </article>
    } @empty {
      <p>Không có yêu cầu phù hợp.</p>
    }

    @if (vm.selected; as selected) {
      <aside>Đang chọn: {{ selected.equipmentTitle }}</aside>
      <button type="button" (click)="facade.selectRequest(null)">
        Bỏ chọn
      </button>
    }
  }
}
```

Trong template, `facade.view()` là **Signal dẫn xuất**. Angular theo dõi Signal này và đánh dấu view `OnPush` khi giá trị mới cần render. Khi scope là `signed-out`, nhánh hiển thị yêu cầu thuê không tồn tại. `@for track request.id` duy trì danh tính view của bản ghi trong cùng danh sách; `track` không phải biện pháp bảo vệ dữ liệu xuyên tenant — việc kiểm tra scope thuộc facade/backend.

Mẫu này không lưu bản sao `selectedRequest` trong component. Chỉ giữ `selectedId`, còn `selected` được tra từ danh sách **đã xác minh thuộc scope hiện hành**. Nếu response mới loại bỏ ID được chọn, `selected` trở thành `null`, không hiển thị object cũ.

## 11. Cache theo scope: điều gì phải xóa và xóa khi nào?

Ứng dụng lớn thường có cache ở nhiều tầng: `shareReplay` của Observable, `Map` trong service, query cache, NgRx Store, bộ nhớ của SDK hoặc trình duyệt. Reset một Signal cục bộ **không xóa** toàn bộ những nơi đó.

### Cache key phải mang quyền sở hữu thực sự

Ví dụ cache HTTP bằng khóa chỉ có từ khóa:

```ts
// Sai khi dữ liệu có phạm vi tài khoản hoặc tenant:
const cache = new Map<string, readonly RentalRequest[]>();
cache.set('máy ảnh', requestsForTenantA);
// Tenant B tìm 'máy ảnh' có thể đọc nhầm kết quả của A.
```

Khóa cache cần phân biệt ít nhất **user, tenant và điều kiện truy vấn**, đồng thời cân nhắc **phiên/epoch** nếu chính sách không cho phép tái sử dụng qua đăng nhập lại:

```ts
type ScopedCacheKey = Readonly<{
  readonly epoch: number;
  readonly userId: string;
  readonly tenantId: string;
  readonly query: string;
}>;

function cacheKey(key: ScopedCacheKey): string {
  // Ví dụ minh họa khóa dữ liệu: không dùng cho chứng thực.
  return JSON.stringify([
    key.epoch,
    key.userId,
    key.tenantId,
    key.query,
  ]);
}
```

Nếu có quyền truy cập theo role, locale hoặc số phiên bản dữ liệu, khóa và invalidation còn phải xét các yếu tố đó. Một cache key đầy đủ **không tự xử lý chuyện logout**: cache còn chứa dữ liệu cá nhân trong bộ nhớ vẫn cần được xóa theo chính sách phiên.

### `shareReplay` không tự xóa cache khi logout

```ts
const cached$ = api.list('tenant-A').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`shareReplay({ bufferSize: 1, refCount: true })` giúp nhiều subscriber chồng lấn dùng chung upstream. Tuy nhiên, **sau khi một HTTP đã hoàn tất thành công**, Observable multicast có thể giữ lại kết quả để phát cho subscriber đến sau, dù tất cả subscriber trước đã rời đi. `refCount: true` không có nghĩa “xóa cache trên logout”.

Một số lỗi đặc biệt nguy hiểm:

- Service root giữ `readonly cached$ = ...` với response user A, nhưng view user B sau logout/login vẫn dùng đúng object Observable đó.
- `Map` cache lưu dữ liệu theo tenant nhưng không có cơ chế clear khi đổi user hoặc quyền bị thu hồi.
- Một subscription cũ còn giữ tham chiếu tới Observable cache; gọi `cache.clear()` trên Map **không tự hủy subscription đó**.
- Cache được lưu trong `localStorage`/`IndexedDB` mà không có mã hóa/quy tắc xóa phù hợp dữ liệu nhạy cảm; dữ liệu có thể còn sau khi trình duyệt đóng hoặc user khác dùng thiết bị.

**Chính sách an toàn điển hình** khi thay đổi danh tính/tenant:

1. Công bố scope mới hoặc `signed-out` để VM ngừng hiển thị dữ liệu cũ.
2. Hủy subscription/stream/HTTP thuộc scope cũ; vô hiệu hóa callback bất đồng bộ cũ.
3. Xóa các cache nhạy cảm thuộc scope cũ, kể cả bản persist nếu thiết kế có.
4. Tải dữ liệu mới bằng quyền hiện hành, không tái sử dụng response có tag epoch cũ.
5. Xác nhận test rằng dữ liệu của người dùng/tenant trước **không bao giờ** được hiển thị dưới scope mới.

Thứ tự chi tiết phụ thuộc kiến trúc xác thực và những thao tác nguyên tử có sẵn; điều quan trọng là người dùng **không nhìn thấy snapshot không còn hợp lệ** trong khi cleanup đang diễn ra. Mô hình `view` có guard epoch ở mục 8 tạo một hàng rào tại ranh giới render.

### Khi nào có thể giữ cache qua hai phiên?

Một số dữ liệu **công khai** như danh mục địa lý hoặc đơn vị tiền tệ có thể được dùng chung an toàn và có TTL riêng. Dữ liệu thuê thiết bị gắn người dùng/tenant lại cần chính sách chặt hơn. Nếu muốn tái sử dụng cache theo user sau đăng nhập lại để tăng tốc, phải cân nhắc quyền có thể thay đổi, tuổi dữ liệu, mức nhạy cảm và cơ chế xác minh lại. **Không mặc định xem trùng `userId` là được phép đọc cache phiên trước.**

## 12. Phạm vi Dependency Injection và reset khi điều hướng

Không phải lúc nào cũng cần viết `reset()` cho mọi Signal. Nếu state chỉ thuộc một trang và component bị destroy khi rời trang, **vòng đời của component injector** có thể làm state biến mất tự nhiên.

| Nơi lưu | Khi nào bị destroy thông thường? | Giải pháp reset phù hợp |
|---|---|---|
| Signal trực tiếp trong component | Khi component bị destroy | State tự mất khi tạo component mới |
| Service trong `providers` của component | Khi host component/injector bị destroy | Subscription do `toSignal` và `takeUntilDestroyed` được dọn; thêm reset nếu scope đổi **khi trang còn sống** |
| Service cấp route | Theo vòng đời route injector/cấu hình Router | Reset khi đổi tham số/ngữ cảnh nếu route được tái sử dụng |
| Service `providedIn: 'root'` | Thường sống suốt vòng đời ứng dụng | Phải nhận auth/tenant event và reset theo scope |
| NgRx feature/root Store | Theo vòng đời feature/store đã đăng ký | Reducer/action reset hoặc thay feature scope |

Tránh giả định **đổi URL là component chắc chắn bị destroy**. Angular Router có thể tái sử dụng component trên cùng route khi chỉ đổi tham số; một `RouteReuseStrategy` tùy chỉnh còn có thể giữ lại component. Nếu một màn hình dùng `route.paramMap` để chọn request hoặc project, hãy điều phối thay đổi đó qua `switchMap` và reset state theo **giá trị scope mới**, không chỉ dựa vào `ngOnDestroy()`.

Ví dụ một component detail có ID lấy từ route:

```ts
import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import {
  distinctUntilChanged, map, switchMap,
} from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-rental-detail',
  template: '...',
})
export class RentalDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(RentalDetailApiService);

  readonly detail$ = this.route.paramMap.pipe(
    map(params => params.get('requestId')),
    distinctUntilChanged(),
    switchMap(id =>
      id === null ? of(null) : this.api.load(id)
    ),
  );
}
```

Trong đoạn minh họa, `RentalDetailApiService.load(id)` trả `Observable<RentalRequestDetail>`, `of` được import từ `rxjs` và template có thể dùng `AsyncPipe` (cần thêm vào component `imports`). Với dữ liệu nhạy cảm, ngoài route ID vẫn phải xem xét **user/tenant/session scope**; chỉ `paramMap` đổi ID không đủ bảo vệ khi cùng ID được xem dưới hai phiên khác nhau. Có thể kết hợp `combineLatest` với nguồn scope hoặc để facade nhận cả hai; backend luôn kiểm tra quyền đối với ID.

Một điều quan trọng: **service root có thể nên sống lâu, nhưng dữ liệu riêng của phiên không được mặc nhiên sống lâu theo nó**. Phạm vi DI và phạm vi hiệu lực dữ liệu là hai khái niệm liên quan nhưng không đồng nhất.

## 13. Reset qua NgRx: reducer, Effect và selector theo scope

Khi ứng dụng đã dùng NgRx, đừng xây thêm một store độc lập trong từng component rồi cố đồng bộ hai nơi. Store có thể là nguồn sự thật cho danh sách, trong khi auth/tenant action đánh dấu điểm reset của feature state.

### Reducer xóa state khi đổi phiên

Giả sử feature `rentalRequests` có state:

```ts
interface RentalFeatureState {
  readonly status: 'idle' | 'loading' | 'success' | 'failure';
  readonly items: readonly RentalRequest[];
  readonly selectedId: string | null;
  readonly scopeEpoch: number | null;
  readonly errorMessage: string | null;
}

const initialState: RentalFeatureState = {
  status: 'idle',
  items: [],
  selectedId: null,
  scopeEpoch: null,
  errorMessage: null,
};
```

Một reducer có thể reset khi nhận action từ auth/tenant:

```ts
import { createReducer, on } from '@ngrx/store';

// AuthActions.signedOut và AuthActions.scopeChanged được định nghĩa
// trong feature auth; RentalActions được định nghĩa cho feature thuê.
const rentalReducer = createReducer(
  initialState,
  on(AuthActions.signedOut, () => initialState),
  on(AuthActions.scopeChanged, (_state, { epoch }) => ({
    ...initialState,
    scopeEpoch: epoch,
  })),
  on(RentalActions.loadRequested, (state, { epoch }) => ({
    ...state,
    status: 'loading',
    scopeEpoch: epoch,
    errorMessage: null,
  })),
  on(RentalActions.loadSucceeded, (state, { epoch, items }) =>
    state.scopeEpoch !== epoch
      ? state
      : {
          ...state,
          status: 'success',
          items,
          errorMessage: null,
        },
  ),
);
```

`AuthActions` và `RentalActions` là các action đã được khai báo với payload tương ứng. Đây là ví dụ về logic reducer, không phải toàn bộ cấu hình Store/Effects. Khi scope thay đổi, state được reset bằng **một action có ý nghĩa nghiệp vụ**; `loadSucceeded` mang epoch của lượt request và reducer bỏ kết quả nếu epoch hiện hành không khớp.

### Effect cũng phải điều phối cancellation

Reducer guard **không thay** việc dọn HTTP/stream cũ. Với Effect, cần đảm bảo một action đổi scope cũng có thể ngắt request còn chạy. Nếu Effect chỉ nghe `RentalActions.loadRequested` mà không quan tâm `AuthActions.signedOut`, một HTTP cũ có thể tiếp tục chạy tới khi hoàn tất; reducer có thể từ chối kết quả, nhưng vẫn tốn tài nguyên và side effect ở tầng ngoài.

Một phác thảo:

```ts
// Ý tưởng ở Effect; currentScope$ phát scope đã xác minh.
const load$ = currentScope$.pipe(
  switchMap(scope => {
    if (scope.kind === 'signed-out') {
      return EMPTY; // Không tải dữ liệu khi không có phiên hợp lệ.
    }
    return loadCommands$.pipe(
      switchMap(() => api.list(scope.tenantId).pipe(
        map(items => RentalActions.loadSucceeded({
          epoch: scope.epoch,
          items,
        })),
        catchError(() => of(RentalActions.loadFailed({
          epoch: scope.epoch,
        }))),
      )),
    );
  }),
);
```

Ở đây `currentScope$` là nguồn RxJS từ auth/store, `loadCommands$` là luồng lệnh đã có, `api` là data-access service; `EMPTY`, `of`, `map`, `switchMap`, `catchError` được import từ `rxjs`. Để sử dụng như một NgRx Effect thật, cần đăng ký đúng `createEffect`, kết nối action yêu cầu và dispatch action reset/loading. Vấn đề cốt lõi là **scope mới thay outer Observable**, giúp unsubscribe toàn bộ nhánh của scope cũ.

Nếu một lệnh POST cần hoàn tất hoặc có tác dụng ở server, không tự động dùng `switchMap` cho mọi công việc. Quy tắc ghi dữ liệu, retry và idempotency phải được định nghĩa riêng.

### Selector chỉ hiển thị state còn hợp lệ

Kể cả có reducer guard, selector/view model có thể kiểm tra `scopeEpoch` trước khi trả dữ liệu. Cách này đặc biệt hữu ích khi feature được khôi phục từ persisted state hoặc hydrated cache. Không hiện dữ liệu cũ chỉ vì cache còn `items` trong khi quyền/phiên chưa được xác minh.

## 14. Promise, SDK và callback ngoài RxJS: cần hàng rào epoch khi commit

`switchMap` chỉ có thể unsubscribe thứ mà Observable inner của nó **sở hữu**. Một Promise đã tạo rồi không có cơ chế hủy thực sự hoặc callback của SDK không tuân teardown vẫn có thể gọi tiếp sau khi user đã đổi.

Mẫu không an toàn:

```ts
// Không an toàn nếu state có thể đổi trong khi Promise đang chờ:
const result = await externalSdk.getRequests('tenant-A');
sharedItems.set(result); // Có thể ghi đè state tenant B.
```

Mẫu có guard theo epoch:

```ts
async function loadForScope(
  scope: ActiveScope,
  readCurrent: () => SessionScope,
  sdk: {
    getRequests(tenantId: string): Promise<readonly RentalRequest[]>;
  },
  commit: (items: readonly RentalRequest[]) => void,
): Promise<void> {
  const items = await sdk.getRequests(scope.tenantId);
  const current = readCurrent();

  if (current.kind !== 'active'
    || current.epoch !== scope.epoch
    || current.userId !== scope.userId
    || current.tenantId !== scope.tenantId) {
    return; // Kết quả thuộc scope không còn hợp lệ.
  }

  commit(items);
}
```

Mẫu trên chứng minh **hàng rào ghi state**, không chứng minh có thể hủy tác vụ SDK. Nếu SDK hỗ trợ `AbortSignal`, hàm `unsubscribe` hoặc `dispose`, hãy **hủy tài nguyên nữa**. Nếu một Promise từ chối, phải bắt lỗi đúng scope và kiểm tra lại epoch trước khi công bố `failure`; nếu không, lỗi của tenant A cũng có thể hiện trên trang tenant B.

Guard theo epoch quan trọng trong chuỗi **A → B → A**. Chỉ so `tenantId` dễ chấp nhận dữ liệu A lượt đầu trong lượt A thứ hai. Khi callback cũ đã cập nhật một cache **trước khi kiểm tra**, guard ở template không xóa được dữ liệu cache đã nhiễm; vì vậy hãy kiểm tra tại **nơi commit** và, với dữ liệu nhạy cảm, cả tại **nơi render**.

## 15. Logout, reset state và ranh giới bảo mật

Khi người dùng logout, ứng dụng có thể thực hiện những việc ở nhiều tầng:

1. **Auth:** thu hồi/xóa thông tin xác thực theo cơ chế session, cookie hoặc token đã chọn; quyết định thời điểm phiên được xem là không còn hợp lệ.
2. **State:** công bố `signed-out` / epoch mới để mọi view phụ thuộc scope ngừng đọc dữ liệu phiên trước.
3. **Subscription:** hủy HTTP/polling/WebSocket có quyền sở hữu thuộc phiên cũ.
4. **Cache:** vô hiệu hóa dữ liệu nhạy cảm trong bộ nhớ, persisted storage và lớp query cache liên quan.
5. **Navigation:** đưa người dùng về màn hình hợp lệ; không dựa vào điều hướng làm bước reset duy nhất.

Không nên trình bày `clearSession()` như một thao tác logout đầy đủ: nó chỉ xử lý **state ở client** theo ví dụ này. Logout thật phải phối hợp auth provider và backend. Nếu một request đang chạy bị abort ở browser, server vẫn có thể đã nhận, ghi log hoặc xử lý nó. Các thao tác ghi có hậu quả cần idempotency/authorization server-side.

**Không sử dụng `epoch`, userId hoặc tenantId để làm thông tin xác thực.** Không lưu access token trong tên cache key hoặc log. Không trộn dữ liệu tenant bằng cách “lọc ở UI” rồi nghĩ đó là bảo mật; server phải trả đúng tập dữ liệu được quyền xem.

### Quyền thay đổi trong cùng phiên

Phiên user vẫn đang hoạt động nhưng role/permission bị thu hồi cũng có thể khiến cache và state cũ không còn hợp lệ. Có thể công bố một **scope/authorization version** mới, hủy request cần quyền cũ, xóa cache và yêu cầu tải lại theo quyền hiện hành. Nếu dùng role làm một phần khóa cache, việc đổi role cần vô hiệu hóa cả các khóa cũ; không chỉ đổi hiển thị nút thao tác.

## 16. Kiểm thử reset và cancellation ở ranh giới service

Các test có ý nghĩa nhất cho bài này không chỉ hỏi “màn hình cuối cùng có dữ liệu đúng không?”, mà còn xác nhận **request thuộc scope cũ đã bị ngắt**, **các giá trị cục bộ đã reset**, **scope tag không bị lẫn** và **lỗi một lượt không làm pipeline ngừng hoạt động**.

### 16.1. Test đổi tenant khi HTTP A chưa hoàn tất

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('RentalRequestsFacade theo scope', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        SessionScopeService,
        RentalRequestsApiService,
        RentalRequestsFacade,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('hủy HTTP A, reset query và chỉ render dữ liệu của B', () => {
    const sessions = TestBed.inject(SessionScopeService);
    const facade = TestBed.inject(RentalRequestsFacade);
    const http = TestBed.inject(HttpTestingController);

    expect(facade.view().kind).toBe('signed-out');
    http.expectNone('/api/rental-requests');

    sessions.acceptVerifiedContext('user-an', 'tenant-A');
    const oldRequest = http.expectOne(req =>
      req.url === '/api/rental-requests'
      && req.params.get('tenantId') === 'tenant-A'
    );
    facade.setQuery('máy ảnh');
    expect(facade.query()).toBe('máy ảnh');

    // Đổi tenant trước khi HTTP A trả.
    sessions.acceptVerifiedContext('user-an', 'tenant-B');

    expect(oldRequest.cancelled).toBeTrue();
    expect(facade.query()).toBe('');
    expect(facade.selectedId()).toBeNull();
    expect(facade.view().kind).toBe('loading');

    const newRequest = http.expectOne(req =>
      req.url === '/api/rental-requests'
      && req.params.get('tenantId') === 'tenant-B'
    );
    newRequest.flush([{
      id: 'R-B1',
      equipmentTitle: 'Bàn làm việc',
      totalVnd: 200000,
    }]);

    const view = facade.view();
    if (view.kind !== 'success') {
      throw new Error('Mong đợi success của tenant B');
    }
    expect(view.items.map(item => item.id)).toEqual(['R-B1']);
    expect(view.totalMatches).toBe(1);

    http.verify({ ignoreCancelled: true });
  });
});
```

Test này tách bạch hai tác dụng: `oldRequest.cancelled` xác minh client đã unsubscribe request A trong `HttpClientTestingController`, còn `view.items` xác minh **chỉ dữ liệu B xuất hiện**. Không thử `oldRequest.flush(...)` sau khi request bị hủy để chứng minh “server không trả dữ liệu”: HTTP test controller chỉ mô phỏng client, và máy chủ thật vẫn có thể đã xử lý một phần request.

`toSignal` trong facade tạo subscription ngay tại lúc `TestBed.inject(RentalRequestsFacade)`; `SessionScopeService.scope$` là `BehaviorSubject` phát đồng bộ, nên không cần dùng timer thật hay `tick(300)` trong test này.

### 16.2. Test logout xóa lựa chọn và phiên mới không dùng cache cũ

```ts
it('logout ẩn dữ liệu, re-login cùng user vẫn tạo epoch mới', () => {
  const sessions = TestBed.inject(SessionScopeService);
  const facade = TestBed.inject(RentalRequestsFacade);
  const http = TestBed.inject(HttpTestingController);

  sessions.acceptVerifiedContext('user-an', 'tenant-A');
  http.expectOne('/api/rental-requests?tenantId=tenant-A').flush([{
    id: 'R-A1',
    equipmentTitle: 'Xe đạp',
    totalVnd: 90000,
  }]);

  facade.setQuery('xe');
  facade.selectRequest('R-A1');
  expect(facade.selectedId()).toBe('R-A1');
  expect(facade.view().kind).toBe('success');
  const oldEpoch = sessions.scope().epoch;

  sessions.clearSession();
  expect(facade.view().kind).toBe('signed-out');
  expect(facade.query()).toBe('');
  expect(facade.selectedId()).toBeNull();
  http.expectNone('/api/rental-requests');

  sessions.acceptVerifiedContext('user-an', 'tenant-A');
  expect(sessions.scope().epoch).toBeGreaterThan(oldEpoch);
  expect(facade.view().kind).toBe('loading');

  const fresh = http.expectOne(
    '/api/rental-requests?tenantId=tenant-A'
  );
  fresh.flush([]); // Lượt mới không được mượn success cũ.

  const vm = facade.view();
  if (vm.kind !== 'success') {
    throw new Error('Mong đợi kết quả hợp lệ của phiên mới');
  }
  expect(vm.items).toEqual([]);
  expect(vm.selected).toBeNull();
  http.verify();
});
```

Test này được đặt **trong cùng `describe` và cấu hình `beforeEach` ở mục 16.1** để dùng lại TestBed. `HttpTestingController.expectOne` nhận URL có query string ở đây theo cách kiểm thử URL đầy đủ của request; nếu API thực tế có tham số bổ sung, nên dùng predicate `req.url` và `req.params` như test trước để không phụ thuộc thứ tự query string.

**Lưu ý:** test xác minh state scope và request mới, **không** tự chứng minh token đã bị thu hồi ở backend hay cache trong storage đã được xóa. Những trách nhiệm đó cần test cho auth adapter/cache layer tương ứng.

### 16.3. Test lỗi rồi tải lại trong cùng scope

```ts
it('HTTP lỗi thành failure, tải lại vẫn chạy và không dùng success cũ', () => {
  const sessions = TestBed.inject(SessionScopeService);
  const facade = TestBed.inject(RentalRequestsFacade);
  const http = TestBed.inject(HttpTestingController);

  sessions.acceptVerifiedContext('user-binh', 'tenant-B');

  const failed = http.expectOne(req =>
    req.url === '/api/rental-requests'
    && req.params.get('tenantId') === 'tenant-B'
  );
  failed.flush(
    { message: 'Tạm thời không khả dụng' },
    { status: 503, statusText: 'Service Unavailable' },
  );
  expect(facade.view().kind).toBe('failure');

  facade.reload();
  const retried = http.expectOne(req =>
    req.url === '/api/rental-requests'
    && req.params.get('tenantId') === 'tenant-B'
  );
  retried.flush([]); // HTTP 200, không có yêu cầu nào.

  const view = facade.view();
  expect(view.kind).toBe('success');
  if (view.kind === 'success') {
    expect(view.items).toEqual([]);
    expect(view.totalMatches).toBe(0);
  }
  http.verify();
});
```

Vì `catchError` ở trong inner của `switchMap`, HTTP lỗi không làm nguồn scope/reload bị lỗi terminal. Nếu đặt `catchError(() => of(failure))` **ngoài cùng** trên stream đang chờ scope, có thể khiến cả pipeline hoàn tất sau lỗi đầu và không còn tải khi phiên mới tới.

### 16.4. Test đổi scope nhiều lần mà userId/tenantId lặp lại

Một bài test bổ sung có thể làm:

1. Login `user-an, tenant-A` ở epoch 1, giữ HTTP đầu chưa hoàn tất.
2. Chuyển `tenant-B` ở epoch 2, xác minh request A bị hủy.
3. Chuyển **ngay lại `tenant-A`** ở epoch 3.
4. Xác minh request B bị hủy, request A **mới** bắt đầu với epoch 3.
5. Flush request A mới; `view()` chỉ nhận dữ liệu của epoch 3.

Test này quan trọng vì nếu service chỉ dùng comparator so `tenantId` mà không gắn generation, một callback A cũ có thể bị nhầm với kết quả A mới. `epoch` cũng bảo vệ trường hợp đăng nhập lại cùng user sau logout.

### 16.5. Test UI `OnPush` không hiện tên thiết bị của phiên cũ

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('RentalRequestsComponent', () => {
  it('ẩn yêu cầu của A sau logout và chuyển về signed-out', async () => {
    await TestBed.configureTestingModule({
      imports: [RentalRequestsComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();

    const fixture = TestBed.createComponent(RentalRequestsComponent);
    const sessions = TestBed.inject(SessionScopeService);
    const http = TestBed.inject(HttpTestingController);

    fixture.detectChanges();
    sessions.acceptVerifiedContext('user-an', 'tenant-A');
    const request = http.expectOne(req =>
      req.url === '/api/rental-requests'
      && req.params.get('tenantId') === 'tenant-A'
    );
    request.flush([{
      id: 'R-A1',
      equipmentTitle: 'Máy ảnh của A',
      totalVnd: 50000,
    }]);

    await fixture.whenStable();
    fixture.detectChanges();
    const htmlText = () =>
      (fixture.nativeElement as HTMLElement).textContent ?? '';

    expect(htmlText()).toContain('Máy ảnh của A');

    sessions.clearSession();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(htmlText()).toContain('Vui lòng đăng nhập');
    expect(htmlText()).not.toContain('Máy ảnh của A');

    fixture.destroy();
    http.verify();
  });
});
```

Test kiểm tra đường đi **auth scope event → RxJS cancellation/reset → Signal VM → template `OnPush` → DOM**. Nó không đặt kỳ vọng DOM cập nhật ngay trong cùng dòng lệnh `clearSession()`; dùng `whenStable()` và `detectChanges()` để đồng bộ lượt render theo môi trường test.

## 17. Kiểm thử trường hợp stale callback không thuộc RxJS

Khi tích hợp SDK trả Promise, có thể dùng một deferred Promise giả để chủ động resolve theo thứ tự bất lợi:

```ts
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(done => {
    resolve = done;
  });
  return { promise, resolve };
}

it('không commit Promise A sau khi scope đã sang B', async () => {
  const old = deferred<readonly RentalRequest[]>();
  const newOne = deferred<readonly RentalRequest[]>();
  const scopeA: ActiveScope = {
    kind: 'active', epoch: 1, userId: 'an', tenantId: 'A',
  };
  let current: SessionScope = scopeA;
  const commits: (readonly RentalRequest[])[] = [];

  const sdk = {
    getRequests: (tenantId: string) =>
      tenantId === 'A' ? old.promise : newOne.promise,
  };

  const runA = loadForScope(scopeA, () => current, sdk, items => {
    commits.push(items);
  });

  current = {
    kind: 'active', epoch: 2, userId: 'an', tenantId: 'B',
  };
  const runB = loadForScope(
    current as ActiveScope,
    () => current,
    sdk,
    items => commits.push(items),
  );

  newOne.resolve([{ id: 'R-B', equipmentTitle: 'Bàn B', totalVnd: 1 }]);
  await runB;

  old.resolve([{ id: 'R-A', equipmentTitle: 'Bàn A', totalVnd: 2 }]);
  await runA;

  expect(commits.map(items => items[0].id)).toEqual(['R-B']);
});
```

Hàm `deferred` chỉ dành cho kiểm thử: nó giữ quyền resolve Promise ở bên ngoài để mô phỏng response đến muộn. Bài test không có HTTP thật; nó kiểm tra **chính hàm guard trước commit** được định nghĩa ở mục 14.

Để kiểm thử tình huống A → B → A, tạo thêm Promise A2 và tăng epoch lên 3, rồi resolve A1 sau A2. Chỉ kết quả của lượt có epoch 3 được phép commit. Với SDK có teardown, viết thêm test xác minh `dispose` hoặc `AbortController.abort()` thực sự được gọi, thay vì chỉ test guard.

## 18. Reset biểu mẫu, timer và state dẫn xuất đúng cách

Ứng dụng thật thường có nhiều dạng state hơn `query` và `selectedId`. Khi thiết kế reset, nên lập **ma trận quyền sở hữu**:

| State/tài nguyên | Ví dụ | Đổi tenant | Logout | Rời route |
|---|---|---|---|---|
| Bộ lọc/selection của trang | `query`, `page`, `selectedId` | Reset nếu thuộc tenant | Reset | Thường tự hủy cùng trang |
| Response dữ liệu thuê | Danh sách yêu cầu thuê | Bỏ kết quả cũ, tải lại | Xóa/ẩn hoàn toàn | Tùy cache policy |
| Lỗi/loading của request | HTTP 503, spinner | Hủy lượt cũ, chuyển sang pha mới | Không hiển thị lỗi phiên cũ | Dọn theo view |
| Timer/WebSocket theo dự án | Polling, live updates | Dừng nguồn cũ | Dừng tất cả nguồn cần auth | Dừng khi scope chủ sở hữu bị hủy |
| Draft hợp đồng nhạy cảm | Ghi chú/chỉnh sửa chưa lưu | Không mặc định mang sang tenant khác | Cần xóa theo chính sách | Có thể hỏi người dùng trước khi bỏ |
| Sở thích UI không nhạy cảm | Theme, density, locale | Có thể giữ | Có thể giữ | Có thể giữ |
| Cache dữ liệu theo account | Query cache, feature Store | Invalidate phần không còn hợp lệ | Xóa theo user/session | Tùy scope/lifetime |

Đối với **Reactive Forms**, có thể reset biểu mẫu theo sự kiện scope:

```ts
// Bên trong component có FormGroup và DestroyRef:
this.sessions.scope$.pipe(
  takeUntilDestroyed(this.destroyRef),
).subscribe(() => {
  this.filters.reset(
    { query: '', cityId: null },
    { emitEvent: false },
  );
});
```

Trong ví dụ, `filters` là `FormGroup` gồm control `query` và `cityId`, `destroyRef` là `DestroyRef` đã được inject, còn `sessions` là `SessionScopeService`. `emitEvent: false` tránh vô tình phát nhiều thay đổi `valueChanges` để khởi tạo lại request không đúng lúc. Nhưng nếu form và facade có **hai nguồn state song song**, việc tắt emission còn có thể làm chúng **lệch nhau**: cần quy định một nguồn sự thật hoặc gọi **một phương thức reset có chủ đích** để cả hai đồng nhất.

Nếu form đang có `debounceTime` hoặc `setTimeout` cho lệnh cũ, reset giá trị form **không mặc định thu hồi tất cả timer/pipeline đã tạo ở nơi khác**. Phải dọn subscription hoặc cho scope change đi qua `switchMap` ngoài cùng để loại nhánh cũ. Với Signal `effect(onCleanup)`, cleanup chạy trước lượt effect mới hoặc khi bị destroy, không nhất thiết ngay tại dòng `signal.set()`; cân nhắc guard epoch khi có kết quả bất đồng bộ.

### Đừng tự động đặt mọi thứ về mặc định mà không xét UX

Một form có chỉnh sửa chưa lưu có thể cần hộp thoại xác nhận trước khi đổi workspace. Tuy nhiên, nếu phiên đã hết hiệu lực, UI không được tiếp tục xem dữ liệu nhạy cảm chỉ để giữ draft. Chính sách đúng phải xét **khả năng bảo vệ dữ liệu**, hành vi mong muốn của sản phẩm và khả năng khôi phục an toàn theo đúng user/tenant.

## 19. Checklist lỗi thường gặp

| Triệu chứng | Sai lầm thường gặp | Hướng xử lý |
|---|---|---|
| Người dùng B nhìn thấy yêu cầu của A trong một khoảnh khắc | Giữ `success(A)` sau scope change, thiếu epoch guard | Công bố scope mới, VM từ chối state scope cũ |
| Logout xong vẫn thấy tên thiết bị trong màn hình quay lại | Cache `shareReplay` hoặc singleton root không invalidate | Reset cache/state theo session, không chỉ chuyển route |
| Đổi workspace mà HTTP A tiếp tục chạy | Scope không phải outer input của pipeline | Dùng `switchMap` / teardown theo scope |
| HTTP đã cancel nhưng dữ liệu A vẫn hiện | Subscription dừng nhưng giá trị cached/signal cũ chưa xóa | Reset dữ liệu lưu, gắn scope tag cho VM |
| Chuyển A → B → A nhưng chấp nhận response A đầu | Chỉ so tenantId, không có generation | Tăng epoch mỗi lần scope đổi |
| Đăng nhập lại cùng user vẫn lấy response phiên cũ | Dùng userId làm khóa cache duy nhất | Tag epoch, invalidation theo session |
| Session scope lưu ở cả Signal và BehaviorSubject | Hai nguồn sự thật có thể lệch | Chọn một nguồn, bridge một chiều khi cần |
| Dùng `toObservable` nhưng kỳ vọng cancel đồng bộ ngay lúc `signal.set()` | Không xét lịch stabilization/effect | Dùng nguồn lệnh RxJS đồng bộ nếu cần; vẫn có guard |
| Reset form phát hàng loạt HTTP ngoài dự kiến | `reset()` làm `valueChanges` phát từng nơi | Reset có chủ đích, xem xét `emitEvent: false` và đồng bộ state |
| `takeUntilDestroyed` không hủy request khi đổi tenant | Chỉ gắn với destroy scope | Dùng outer `switchMap` theo tenant/epoch |
| Lỗi 503 của tenant A xuất hiện ở tenant B | Catch/commit lỗi không kiểm tra scope hiện hành | Tag epoch cả success lẫn failure |
| `cache.clear()` nhưng request cũ vẫn cập nhật UI | Cache Map khác subscription/Promise đã mở | Dọn nguồn và guard trước commit |
| API để client gửi `tenantId` rồi tự tin rằng đã phân quyền | Kiểm soát truy cập chỉ ở frontend | Backend xác thực và kiểm tra quyền theo tenant |
| Feature NgRx reset state nhưng Effect cũ vẫn dispatch | Reducer reset không đồng nghĩa Effect ngừng HTTP | Effect lắng nghe scope change; reducer guard epoch |
| Route đổi param nhưng detail vẫn hiện dữ liệu cũ | Chỉ dựa vào `ngOnDestroy` | Theo dõi `paramMap` và auth scope, dùng `switchMap` |
| HTTP lỗi lần đầu khiến mọi reload sau không chạy | `catchError` ngoài luồng scope/reload dài hạn | Bắt lỗi ở inner request |
| Một phần ứng dụng giữ state qua logout không có chủ ý | Không có ma trận reset/ownership | Xác định scope của từng dữ liệu và test theo ma trận |

Một điều nên kiểm tra riêng là **trình tự chuyển state**. Ví dụ reset UI sau khi remote state mới được phát không nhất thiết sai nếu hai việc cùng diễn ra đồng bộ trước render, nhưng một callback async nằm giữa có thể làm snapshot bị lệch. Nếu việc reset phải có tính nguyên tử cao hơn, có thể gộp UI state và scope epoch trong một state object hoặc một reducer xử lý một action đổi scope. Khi đọc, vẫn cần bảo đảm VM chỉ công bố dữ liệu có tag đúng.

## 20. Bài tập thực hành: chuyển phiên khi đang tải yêu cầu thuê

Một ứng dụng Angular quản lý yêu cầu thuê của hai workspace:

| Người dùng | Workspace | Có quyền truy cập |
|---|---|---|
| `user-an` | `tenant-A` | Các yêu cầu của A |
| `user-an` | `tenant-B` | Các yêu cầu của B |
| `user-binh` | `tenant-B` | Các yêu cầu của B theo quyền của Bình |

Mỗi yêu cầu có `id: string`, `equipmentTitle: string`, `totalVnd: number`. Backend có endpoint `GET /api/rental-requests?tenantId=...`; đây là dữ liệu giả lập, server thực phải xác minh quyền và không tin ID client như chứng cứ phân quyền.

Trạng thái ban đầu của ứng dụng là `signed-out`. Sau đó diễn ra các bước độc lập:

1. Hệ thống xác minh `user-an` trên `tenant-A`. HTTP A được gửi nhưng chưa phản hồi.
2. Người dùng đổi sang `tenant-B` trước khi HTTP A hoàn tất. HTTP B cũng đang tải.
3. Người dùng đăng xuất khi B còn chạy.
4. `user-binh` đăng nhập trên `tenant-B`; HTTP mới thành công trả `[{ id:'R-B1', equipmentTitle:'Máy ảnh', totalVnd:100000 }]`.
5. Bình lọc từ khóa `'máy'` và chọn `R-B1`. Sau đó logout.
6. Bình đăng nhập lại **cùng tenant-B**; backend lần mới trả `[]`.

**Phần A — Thiết kế và code**

1. Định nghĩa `SessionScope` gồm `signed-out` hoặc `active(userId, tenantId, epoch)`; mỗi sự kiện chuyển scope tăng epoch.
2. Viết service scope có nguồn Observable và Signal chỉ đọc. Giải thích tại sao việc phát scope **đồng bộ** có thể quan trọng với teardown request.
3. Viết `RentalRequestsApiService` trả Observable đã kiểm tra JSON ở runtime; không `subscribe()` bên trong API service.
4. Viết facade có `queryState`, `selectedIdState`, luồng HTTP theo scope qua `switchMap` và `reload()`. Khi scope đổi, reset local state; khi signed-out, không gửi HTTP.
5. Tạo một VM union `signed-out/loading/success/failure`. Không đưa danh sách A/B vào nhánh `signed-out`; chỉ render response có tag epoch/user/tenant trùng scope hiện hành.
6. Thiết kế cách hủy polling hoặc SDK listener theo scope nếu ứng dụng có live updates. Phân biệt dọn lúc đổi tenant với dọn khi component bị destroy.

**Phần B — Dự đoán kết quả**

7. Ở bước 2, request A phải có trạng thái gì phía client? VM có được hiển thị dữ liệu A nếu A trả về muộn không?
8. Ở bước 3, một callback A/B đã resolve bất chấp abort phải kiểm tra điều kiện gì trước khi commit? Vì sao chỉ so `tenantId` không đủ?
9. Sau bước 4, VM có bao nhiêu yêu cầu? Khi Bình chọn `R-B1` ở bước 5 rồi logout, `query` và `selectedId` phải là gì?
10. Ở bước 6, mặc dù `userId` và `tenantId` lặp lại, có được dùng cache của phiên trước không? Vì sao?
11. Nếu người dùng chỉ đổi dark mode trong lúc đăng nhập, dark mode có phải reset khi chuyển tenant không? Giải thích theo quyền sở hữu dữ liệu.

**Phần C — Kiểm thử và mở rộng**

12. Viết test `HttpTestingController` xác minh HTTP A bị cancel khi đổi sang B, HTTP B bị cancel khi logout, và HTTP Bình sau login mới dùng đúng tenant.
13. Viết test route/component `OnPush` bảo đảm sau logout DOM không còn tên thiết bị hoặc yêu cầu thuộc phiên trước.
14. Viết test Promise fake trả A sau B và kiểm tra guard epoch; sau đó mô phỏng A → B → A để chứng minh phiên bản mới hơn không chấp nhận response cũ.
15. Nếu ứng dụng dùng NgRx, thiết kế action `scopeChanged/signedOut`, reducer reset state và Effect hủy request. Vì sao reducer reset một mình chưa đủ?
16. Đề xuất ma trận cache: dữ liệu công khai nào có thể giữ, dữ liệu nào bắt buộc xóa khi đổi tenant hoặc logout, và ai chịu trách nhiệm thực hiện.

### Tự đối chiếu

**Bước 1:** scope `user-an/tenant-A` có epoch 1, HTTP A đang chạy; UI đang `loading`. **Bước 2:** epoch 2 cho tenant B, request A được unsubscribe ở client, query/selection reset, UI chỉ được hiển thị loading hoặc dữ liệu B; response A cũ bị từ chối. **Bước 3:** epoch 3 `signed-out`, HTTP B được unsubscribe và VM không được chứa dữ liệu tenant B.

**Bước 4:** `user-binh/tenant-B` ở epoch 4, HTTP mới trả một yêu cầu `R-B1`; `success` có `totalMatches = 1`. **Bước 5:** sau nhập `'máy'` và chọn ID, local state là `query='máy'`, `selectedId='R-B1'`; sau logout epoch 5 chúng trở về `''` và `null`. **Bước 6:** đăng nhập lại ở epoch 6 phải tạo request mới; `success([])` có `totalMatches = 0`, không được giữ `R-B1` hay selection từ epoch 4.

Với HttpTestingController, `cancelled === true` xác minh cancellation ở client, không khẳng định backend đã rollback. Với SDK Promise, guard epoch cần bảo vệ trước khi commit, kể cả khi không thể hủy công việc. State theme công khai có thể sống qua các phiên theo UX, nhưng cache yêu cầu thuê phải được quản lý theo đúng phạm vi quyền và phiên.

## 21. Ghi nhớ

**Reset state khi đổi ngữ cảnh không phải chỉ gán lại vài biến.** Đó là một hợp đồng vòng đời: **công bố scope mới, reset local UI state, hủy nguồn bất đồng bộ cũ, vô hiệu hóa cache và chỉ cho phép kết quả thuộc scope hiện hành được commit/render**. Dùng `epoch` để phân biệt những lần đăng nhập hay đổi tenant trùng ID, đặc biệt trong chuỗi A → B → A.

Trong Angular, một service quản lý scope có thể cung cấp luồng RxJS cho `switchMap` và một Signal chỉ đọc cho `computed`; facade giữ các state của trang, còn API service chỉ trả Observable đã kiểm tra dữ liệu. Với NgRx, reset reducer và cancellation ở Effect đều cần thiết. `takeUntilDestroyed` dọn tài nguyên khi injector bị destroy, nhưng không tự giải quyết thay đổi scope trong lúc component vẫn tồn tại; cache đã hoàn tất cũng không tự biến mất chỉ vì `unsubscribe`.

Cuối cùng, **frontend reset không phải cơ chế phân quyền**: máy chủ luôn phải xác minh user/tenant/session. Hãy kiểm thử cả request bị hủy, dữ liệu nhạy cảm không hiển thị sau logout, callback đến muộn, cache của phiên trước, error/retry và trường hợp đăng nhập lại cùng tài khoản. Một hệ thống reactive đáng tin cậy không chỉ hiển thị dữ liệu mới, mà còn bảo đảm **dữ liệu cũ không còn quyền xuất hiện đúng lúc ngữ cảnh thay đổi**.
