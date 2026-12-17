# Ngăn dữ liệu cache của tài khoản trước xuất hiện sau đăng xuất

Hãy hình dung một ứng dụng Angular có thanh điều hướng hiển thị tên khách hàng và trang lịch sử giao dịch. Người A đăng nhập, ứng dụng lấy hồ sơ A bằng `HttpClient` rồi dùng `shareReplay(1)` để hai component cùng nhận kết quả mà không gọi API hai lần. A đăng xuất, người B đăng nhập ngay trên cùng trình duyệt. Nếu Observable cache vẫn giữ response của A, B có thể nhìn thấy **tên hoặc lịch sử của A**, dù chỉ trong chốc lát. Đây không đơn thuần là lỗi giao diện: dữ liệu nhạy cảm của một phiên đã vượt qua ranh giới sang phiên khác.

Bài học thuộc chương **Chia sẻ và cache** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, chuyên tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **ngăn dữ liệu cache của tài khoản trước xuất hiện sau đăng xuất**: từ nguyên nhân, thiết kế ranh giới phiên, chính sách cache đến kiểm thử hồi quy nhiều tài khoản.

**Nguyên tắc cốt lõi:** cache của dữ liệu cá nhân phải thuộc **đúng phiên/chủ thể và phạm vi quyền truy cập**. Khi phiên không còn hợp lệ, phải **ngừng hiển thị dữ liệu cũ ngay tại tầng trạng thái**, vô hiệu hóa những kết quả bất đồng bộ đến muộn và xử lý những bộ nhớ đệm có thể tiếp tục phát lại dữ liệu.

Sau bài này, bạn cần có thể:

- Nhận diện nguy cơ từ `shareReplay`, các singleton service, Store, Signals, bộ nhớ trình duyệt và request đang chạy.
- Phân biệt unsubscribe, xóa entry cache, đổi khóa cache, reset state và hủy phiên server.
- Tạo ranh giới phiên có định danh thay đổi sau **mỗi lần đăng nhập**, kể cả cùng tài khoản.
- Dùng `switchMap` để hủy luồng tải dữ liệu người dùng cũ; dùng `shareReplay` mà không chia sẻ nhầm giữa hai phiên.
- Kiểm soát Promise hoặc callback không thể hủy bằng kiểm tra phiên trước khi ghi state.
- Thiết kế chính sách logout cho Angular Signals, RxJS và NgRx.
- Kiểm thử kịch bản A → logout → B và tình huống response A về trễ hơn response B.

## 1. Mô hình lỗi: cache tồn tại lâu hơn phiên đăng nhập

Một mẫu code tưởng như hợp lý:

~~~typescript
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { shareReplay } from 'rxjs';

interface Profile {
  id: string;
  displayName: string;
}

@Injectable({ providedIn: 'root' })
export class UnsafeProfileService {
  private readonly http = inject(HttpClient);

  // CẢNH BÁO: cache này không có ranh giới theo phiên.
  readonly profile$ = this.http.get<Profile>('/api/me').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
~~~

Đoạn code chia sẻ một HTTP Observable duy nhất trong **root service**. Với HTTP body request thông thường, nguồn phát profile rồi complete. `shareReplay` ghi nhớ giá trị để subscriber đến sau có thể nhận lại. Khi A đăng xuất và B đăng nhập nhưng service root vẫn là cùng instance, subscriber mới có thể nhận **profile A** từ cache đã hoàn tất, thay vì tạo request mới cho B.

Tùy thuộc cách nguồn được hoàn tất và chính sách reset, `refCount: true` **không có nghĩa cache chắc chắn bị xóa khi user logout hoặc khi subscriber cuối cùng rời trang**. Với nguồn HTTP đã complete, giá trị replay có thể tiếp tục tồn tại trong đối tượng Observable đang được giữ tham chiếu. `shareReplay` không biết khái niệm người dùng, quyền truy cập hay hành động đăng xuất.

~~~text
Thời gian -------------------------------------------------------------------->

Phiên:         [  A đăng nhập  ] [logout] [ B đăng nhập               ]
API /api/me:       response A                         ?
Cache root:        [profile A] ----------- giữ ---------> phát lại A
View A:            thấy profile A
View B:                                         nhận profile A từ replay!

Kỳ vọng:
Cache/State:   dữ liệu A -> xóa hoặc cô lập -> signedOut -> loading B -> B
~~~

Lỗi tương tự có thể xảy ra với:

- `BehaviorSubject<Profile | null>` lưu A nhưng không `next(null)` khi logout.
- `signal<Profile | null>` trong root service vẫn chứa A.
- NgRx Store giữ feature state A sau khi phiên xác thực đã kết thúc.
- `Map<string, Observable<...>>` dùng khóa URL `'/api/me'` chung cho A và B.
- Query cache, IndexedDB, localStorage, sessionStorage hoặc bộ nhớ đệm service worker lưu dữ liệu cá nhân không gắn với phiên.
- Một request đã bắt đầu dưới A trả kết quả **sau logout** và ghi lại A vào state tưởng như vừa được reset.

**Không phải chỉ một cache cần kiểm tra.** Vấn đề là mọi nơi dữ liệu có thể được giữ và tái sử dụng: Observable replay, state store, các callback bất đồng bộ và lớp lưu trữ của ứng dụng.

## 2. Phân biệt năm thao tác thường bị xem là giống nhau

| Thao tác | Thực sự có tác dụng gì? | Có đủ để chống lộ dữ liệu giữa phiên không? |
|---|---|---|
| `unsubscribe()` | Ngừng một consumer nhận dữ liệu; teardown tùy nguồn | **Không**: giá trị đã được lưu trong cache/Signal/Store vẫn tồn tại |
| `Map.clear()` / xóa entry | Xóa tham chiếu từ bảng cache để lookup mới không thấy | **Không luôn đủ**: Observable/subscriber đã được giữ nơi khác vẫn có thể phát |
| Reset Signal/BehaviorSubject/Store | Thay trạng thái đang hiển thị bằng `signedOut`/`null`, loại bỏ dữ liệu A | **Cần**, nhưng chưa chặn mọi response A đang chạy |
| Đổi khóa/phiên cache | Buộc request của phiên B không dùng entry của A | **Cần** nếu còn cơ chế cache; phải đi với reset/teardown |
| Xóa xác thực hoặc revoke phiên server | Ngăn tiếp tục xác thực dưới quyền A theo hợp đồng auth | **Bắt buộc theo chính sách bảo mật**, nhưng không tự xóa các object A đã ở trong bộ nhớ client |

Trong ứng dụng thực, logout có ít nhất **hai mục tiêu độc lập**:

1. **Bảo mật phiên:** ngừng sử dụng thông tin xác thực của A, thực hiện quy trình logout/revoke phía server theo cơ chế auth.
2. **Cô lập dữ liệu giao diện:** không hiển thị và không cho response bất đồng bộ của A được ghi vào bộ nhớ dùng cho B.

Chỉ gọi endpoint logout rồi đợi Promise thành công **trước khi** xóa giao diện là một thiết kế dễ gây sai: trong thời gian chờ mạng, dữ liệu A có thể vẫn xuất hiện. Nên **vô hiệu hóa phiên và state cục bộ đồng bộ**, sau đó hoàn tất phần công việc từ xa theo quy tắc bảo mật phù hợp; logout từ xa thất bại cũng không được làm giao diện tự động phục hồi dữ liệu A.

## 3. Quy định rõ ranh giới phiên: userId chưa đủ

Nhiều cache dùng khóa `userId` và có vẻ đã phân biệt A với B. Tuy nhiên, **một tài khoản có thể đăng xuất rồi đăng nhập lại**; quyền hạn có thể đổi, token có thể bị thay, một response từ phiên cũ có thể về muộn. Vì vậy nên có một **định danh đời phiên** bên cạnh danh tính người dùng.

Một lựa chọn đơn giản trong bộ nhớ ứng dụng là bộ đếm `epoch` thay đổi khi bắt đầu hoặc kết thúc một phiên:

~~~typescript
import { Injectable } from '@angular/core';
import { BehaviorSubject } from 'rxjs';

export interface SessionScope {
  readonly userId: string;
  readonly epoch: number;
}

@Injectable({ providedIn: 'root' })
export class SessionScopeService {
  private generation = 0;
  private readonly subject =
    new BehaviorSubject<SessionScope | null>(null);

  readonly scope$ = this.subject.asObservable();

  snapshot(): SessionScope | null {
    return this.subject.getValue();
  }

  // Chỉ gọi sau khi lớp xác thực xác nhận phiên hợp lệ.
  beginAuthenticatedSession(userId: string): void {
    this.generation += 1;
    this.subject.next({
      userId,
      epoch: this.generation,
    });
  }

  // Vô hiệu hóa scope trước khi chờ logout/network async.
  endLocalSession(): void {
    this.generation += 1;
    this.subject.next(null);
  }
}
~~~

Đây là **mô hình ranh giới client**, không phải một triển khai đăng nhập hay cấp token. `userId` phải đến từ kết quả xác thực tin cậy, không nhận tùy tiện từ query parameter. Hệ thống auth thực tế còn phải xóa/thu hồi credentials, cookie hoặc phiên server theo đúng kiến trúc của mình.

Khi A đăng nhập:

~~~text
SessionScope { userId: "A", epoch: 1 }
~~~

Sau logout:

~~~text
null; generation tăng thành 2
~~~

Khi B đăng nhập:

~~~text
SessionScope { userId: "B", epoch: 3 }
~~~

Nếu A đăng nhập trở lại, epoch vẫn là một giá trị **mới**, không tái sử dụng khóa của phiên A cũ. Trong cùng một runtime, `epoch` có thể dùng để so sánh tính hợp lệ của callback. **Không dùng bộ đếm này như token bảo mật, định danh duy nhất toàn hệ thống hoặc khóa persisted cache qua nhiều lần khởi động.** Nếu cache tồn tại trên đĩa, cần định danh phiên hoặc namespace bền vững được thiết kế cho lưu trữ, cùng quy tắc xóa khi logout.

### Khóa cache thực tế phải tính cả phạm vi quyền

Với dữ liệu phụ thuộc quyền, khóa logic có thể cần:

~~~text
(namespace ứng dụng, userId, tenantId/workspaceId,
 sessionEpoch hoặc auth-session-id, resourceType, resourceId,
 tham số truy vấn và những chiều ảnh hưởng quyền truy cập)
~~~

Không phải tất cả trường đều phù hợp với mọi hệ thống. Ví dụ, số đơn theo tổ chức phải tách theo cả `userId` và `tenantId`; khi đổi workspace hoặc quyền truy cập, cần **invalidate** cache liên quan dù chưa logout. Khóa cache chỉ là biện pháp quản lý client, không thay thế kiểm tra ủy quyền ở backend.

## 4. shareReplay làm gì, và refCount không làm gì?

`shareReplay({ bufferSize: 1, refCount: true })` thường dùng để **chia sẻ subscription** và **phát lại một kết quả gần nhất** cho subscriber đến sau. Khi nhiều component cùng dùng một luồng HTTP hữu hạn, cách này có thể tránh việc tải lại không cần thiết. Nhưng `shareReplay` không tự biết thời điểm session thay đổi.

~~~typescript
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

// Giả định http được inject và consumer tái sử dụng cùng biến.
const profile$ = http.get<{ id: string }>('/api/me').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

Cần hiểu cụ thể:

- **`bufferSize: 1`**: giữ một emission gần nhất cho subscriber muộn.
- **`refCount: true`**: khi không còn subscriber, RxJS có thể ngừng subscription nguồn và reset sharing theo trạng thái nguồn; với một nguồn **đã complete**, giá trị replay không được tự động xem là hết hạn theo quyền truy cập.
- **`refCount: false`**: có thể giữ nguồn được subscribe dù không còn consumer, đặc biệt nguy hiểm với nguồn dài hạn nếu không có chính sách teardown.
- **Không có option `userId`/`logout`** trong `shareReplay`; session boundary là trách nhiệm của code ứng dụng.
- **Observable được tạo một lần tại root** vẫn có thể giữ cache sau khi component consumer bị hủy; lifecycle của consumer không mặc nhiên là lifecycle của cache.

Vì vậy, **đặt `refCount: true` không phải giải pháp logout**. Ta cần đặt cơ chế cache trong một ranh giới phiên và **thay giá trị hiển thị** khi phiên kết thúc.

### Khi nào cần shareReplay?

| Nhu cầu | Cân nhắc |
|---|---|
| Hai component hiện tại cùng đọc một profile đã xác thực | Chia sẻ một luồng theo **session scope** |
| Profile có thể đổi giữa phiên | Cần trigger refresh/invalidation hoặc state owner riêng |
| Dữ liệu nhạy cảm sau logout | Không phát lại giá trị cuối của phiên cũ |
| Mỗi lần mở trang cần dữ liệu server mới nhất | Có thể không cache, hoặc cache với TTL/chính sách rõ |
| Luồng HTTP đã complete | Không giả định `refCount` sẽ tự xóa buffer |
| Consumer đến sau cần nhìn thấy loading/signedOut trước dữ liệu | Mô hình hóa **trạng thái** và đặt session boundary phía ngoài request |

## 5. Mẫu an toàn: session$ → switchMap → HTTP → shareReplay

Một hướng tổ chức rõ ràng là **để luồng phiên quyết định luồng dữ liệu đang hợp lệ**. Mỗi lần scope thay đổi, `switchMap` unsubscribe request cũ và chọn pipeline của scope mới. Khi scope trở thành `null`, pipeline **phát trạng thái signedOut ngay**, để replay buffer chứa trạng thái không có dữ liệu cá nhân thay vì profile A.

### Xây dựng state và facade

~~~typescript
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import {
  catchError,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs';
import {
  SessionScope,
  SessionScopeService,
} from './session-scope.service';

interface UserProfile {
  id: string;
  displayName: string;
  email: string;
}

type AccountViewState =
  | { kind: 'signedOut' }
  | { kind: 'loading'; scope: SessionScope }
  | { kind: 'ready'; scope: SessionScope; profile: UserProfile }
  | { kind: 'error'; scope: SessionScope; message: string };

@Injectable({ providedIn: 'root' })
export class AccountFacade {
  private readonly http = inject(HttpClient);
  private readonly session = inject(SessionScopeService);

  readonly state$ = this.session.scope$.pipe(
    switchMap((scope) => {
      if (scope === null) {
        // Không dùng profile A làm fallback.
        return of<AccountViewState>({ kind: 'signedOut' });
      }

      return this.http.get<UserProfile>('/api/me').pipe(
        map((profile): AccountViewState => {
          // Phòng thủ thêm khi API/cache ngoài dự kiến trả sai chủ thể.
          // Server vẫn phải xác thực và phân quyền đúng.
          if (profile.id !== scope.userId) {
            throw new Error('Response belongs to another account');
          }

          return { kind: 'ready', scope, profile };
        }),
        startWith<AccountViewState>({
          kind: 'loading',
          scope,
        }),
        catchError(() =>
          of<AccountViewState>({
            kind: 'error',
            scope,
            message: 'Không thể tải hồ sơ.',
          })
        )
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
~~~

Trong ví dụ, `/api/me` phải trả dữ liệu **theo credentials hiện tại của request**, không lấy `userId` do client gửi làm căn cứ ủy quyền. So sánh `profile.id !== scope.userId` là một lớp kiểm tra bổ sung để **không hiển thị response sai chủ thể** nếu xảy ra lỗi cache; nó không bảo đảm backend đã phân quyền đúng.

**Thứ tự toán tử có chủ đích:**

1. `scope$` là `BehaviorSubject`, luôn cho subscriber mới biết trạng thái phiên hiện tại.
2. `switchMap` đặt **ở ngoài HTTP**: khi A → logout, nó unsubscribe HTTP A; khi B đăng nhập, nó bắt đầu HTTP B.
3. Khi phiên đổi thành `null`, `of({kind:'signedOut'})` phát trạng thái không chứa dữ liệu A.
4. `startWith({kind:'loading'})` thuộc từng request: khi B bắt đầu, subscriber thấy đang tải **B**, không còn ảnh profile A trong state.
5. `catchError` nằm trong inner HTTP để một lần lỗi API không làm chết luồng phiên; đăng nhập phiên khác vẫn hoạt động.
6. `shareReplay` ở **cuối pipeline đã gắn ranh giới phiên**, nên chia sẻ **state mới nhất hợp lệ theo scope** thay vì ghi nhớ riêng một HTTP response toàn ứng dụng.

Đoạn ví dụ giả định ứng dụng có `provideHttpClient()` và đã xác định trạng thái xác thực ban đầu. Khi app vừa khởi động và đang kiểm tra phiên, nên mô hình hóa trạng thái `checkingSession`/`unknown` riêng thay vì tự coi `null` là đã xác nhận logout, nếu UX hoặc bảo mật cần phân biệt hai trường hợp.

### Template chỉ đọc trạng thái từ facade

~~~typescript
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { AccountFacade } from './account-facade.service';

@Component({
  selector: 'app-account-panel',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (facade.state$ | async; as state) {
      @switch (state.kind) {
        @case ('signedOut') {
          <p>Đã đăng xuất.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải hồ sơ...</p>
        }
        @case ('ready') {
          <p>Xin chào, {{ state.profile.displayName }}.</p>
        }
        @case ('error') {
          <p role="alert">Không thể hiển thị hồ sơ.</p>
        }
      }
    }
  `,
})
export class AccountPanelComponent {
  readonly facade = inject(AccountFacade);
}
~~~

`AsyncPipe` tự subscribe/unsubscribe theo vòng đời view. Nếu nhiều nơi cùng quan sát `state$`, chúng có thể dùng chung subscription upstream nhờ `shareReplay` khi đang có consumer. Mỗi consumer **không tự sở hữu dữ liệu của phiên cũ**: khi scope đổi thành `null`, state mới được phát và phần giao diện riêng tư không còn dữ liệu để hiển thị sau lượt cập nhật của Angular.

**Cần phân biệt xóa state đồng bộ với render:** `scopeSubject.next(null)` cập nhật giá trị RxJS đồng bộ đối với observer đang subscribe; Angular cập nhật DOM theo chu trình render/change detection. Đối với nội dung cực nhạy cảm, nên kết hợp thêm điều kiện render dựa trên auth hiện hành và điều hướng về màn hình không chứa dữ liệu riêng tư, thay vì hứa rằng DOM sẽ bị xóa ngay trong cùng một instruction CPU.

## 6. Logout đúng thứ tự: cô lập tại client trước khi chờ network

Một quy trình logout cần được điều phối tại **một nơi duy nhất** (auth service/facade), thay vì để từng component tự xóa dữ liệu khi nhận sự kiện.

Gợi ý thứ tự ở tầng ứng dụng:

1. **Đánh dấu phiên hiện tại không còn được phép hiển thị**: cập nhật scope sang `null`/tăng epoch ngay, làm các consumer nhận `signedOut`.
2. **Ngừng xử lý công việc liên quan phiên cũ**: pipeline dựa trên session ngừng HTTP cũ; các timer, WebSocket, poller hoặc listener riêng của A phải được đóng/hủy theo owner.
3. **Reset toàn bộ state cá nhân**: Signals, BehaviorSubject, NgRx feature slices, dữ liệu đang được form giữ, các object cache/memoization và truy vấn đang chờ.
4. **Vô hiệu hóa credentials ở client** và thực hiện quy trình revoke/đóng phiên server theo giải pháp xác thực. Đừng tái hiển thị dữ liệu A chỉ vì một bước mạng thất bại.
5. **Điều hướng hoặc thay vùng hiển thị riêng tư**; không cho tài khoản mới sử dụng bất kỳ entry cache cũ nào.
6. **Chỉ bắt đầu phiên mới sau khi auth xác nhận B**, và tạo epoch/namespace mới.

Tùy auth flow, việc revoke server có thể cần credentials của phiên cũ. Vì vậy lớp auth phải lập kế hoạch hủy/revoke sao cho không gửi nhầm credentials hoặc hủy nhầm phiên mới. Điều quan trọng ở cấp UI là **không chờ phản hồi revoke để che dữ liệu cũ**, và các callback async từ thao tác logout cũ không được vô tình reset một phiên mới đã bắt đầu.

Ví dụ API local logout của một facade:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { SessionScopeService } from './session-scope.service';

@Injectable({ providedIn: 'root' })
export class LocalSessionBoundary {
  private readonly session = inject(SessionScopeService);

  // Bước cô lập trạng thái, không tự thay cho server logout.
  invalidateVisibleSession(): void {
    this.session.endLocalSession();

    // Hệ thống thật còn cần:
    // - xóa user-scoped caches/persisted state;
    // - dispatch reset trong Store nếu có;
    // - đóng tài nguyên user-scoped;
    // - giao credentials/revocation cho auth workflow.
  }
}
~~~

Đoạn code này minh họa **bước bảo đảm UI không còn dùng phiên cũ**, không phải một hệ thống xác thực đầy đủ. Không được triển khai logout thật chỉ với `endLocalSession()` mà bỏ qua phần quản lý credentials và server session.

## 7. Một phương án không đủ an toàn: chỉ clear Map

Giả sử service giữ cache theo URL:

~~~typescript
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, shareReplay } from 'rxjs';

interface PrivateOrder {
  id: string;
  amount: number;
}

@Injectable({ providedIn: 'root' })
export class IncompleteOrderCache {
  private readonly http = inject(HttpClient);
  private readonly cache =
    new Map<string, Observable<PrivateOrder[]>>();

  getOrders(): Observable<PrivateOrder[]> {
    const key = '/api/orders';

    let result$ = this.cache.get(key);

    if (!result$) {
      result$ = this.http.get<PrivateOrder[]>(key).pipe(
        shareReplay({ bufferSize: 1, refCount: true })
      );
      this.cache.set(key, result$);
    }

    return result$;
  }

  clear(): void {
    this.cache.clear();
  }
}
~~~

`clear()` xóa các entry khỏi `Map`, nên những lần lookup **sau đó** không lấy được entry cũ. Tuy nhiên:

- Một component đã giữ tham chiếu đến Observable `orders$` cũ có thể tiếp tục subscribe và nhận dữ liệu đã replay.
- Một subscriber đang hoạt động có thể còn nhận kết quả request trước khi nó được teardown.
- Nếu B gọi `getOrders()` trước khi cache được clear đúng thời điểm, vẫn có cơ hội thấy A.
- Khóa `'/api/orders'` không phân biệt tài khoản, phiên hoặc workspace.

**Xóa map chỉ là một bước invalidation, không phải toàn bộ ranh giới bảo mật.** Cần thay đổi nguồn state, hủy hoặc cô lập các subscription còn sống và định danh cache theo phiên. Không dùng URL đơn lẻ làm khóa cho dữ liệu cá nhân.

## 8. Hai cơ chế phòng vệ bổ sung: session key và stale-response guard

### 8.1. Cache key có scope phiên

Khi muốn lưu nhiều resource trong một phiên (ví dụ từng trang đơn hàng), tạo khóa gồm các trường định danh scope và tham số ảnh hưởng response.

~~~typescript
interface ScopedQuery {
  readonly userId: string;
  readonly epoch: number;
  readonly tenantId: string;
  readonly page: number;
  readonly status: 'all' | 'open' | 'closed';
}

function queryCacheKey(q: ScopedQuery): string {
  // Chỉ minh họa key có cấu trúc, không lưu token vào key.
  return JSON.stringify([
    q.userId,
    q.epoch,
    q.tenantId,
    'orders',
    q.page,
    q.status,
  ]);
}

const key = queryCacheKey({
  userId: 'A',
  epoch: 7,
  tenantId: 'workspace-1',
  page: 1,
  status: 'open',
});
~~~

Khóa này ngăn truy vấn B đụng **cùng entry** của A nếu scope chính xác. Nhưng nó vẫn không dọn entry A khỏi bộ nhớ và không ngăn consumer cũ giữ Observable; cần clear/eviction và kiểm soát UI cùng lúc. Với persisted cache, epoch chỉ có ý nghĩa trong vòng đời runtime; phải thiết kế namespace bền vững và xóa đúng khi logout.

**Không đưa access token, refresh token hoặc secret vào key cache**: key có thể bị log hoặc ghi vào storage và tạo ra nguy cơ khác.

### 8.2. Kiểm tra epoch trước khi ghi kết quả không thể hủy

Một callback `async/await` hoặc Promise độc lập có thể trả về sau khi phiên đã đổi. Không nên cho callback ấy ghi vào Signal/Store chỉ vì request đã thành công.

~~~typescript
import { Injectable, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { HttpClient } from '@angular/common/http';
import { SessionScopeService } from './session-scope.service';

interface Profile {
  id: string;
  displayName: string;
}

@Injectable({ providedIn: 'root' })
export class ProfileSnapshotService {
  private readonly http = inject(HttpClient);
  private readonly session = inject(SessionScopeService);

  readonly profile = signal<Profile | null>(null);

  constructor() {
    // Khi phiên thay đổi, xóa dữ liệu trước đó.
    this.session.scope$.subscribe(() => this.profile.set(null));
    // Subscription ở root theo chủ đích. Với scope ngắn hơn, thêm
    // teardown tương ứng.
  }

  async refreshOnce(): Promise<void> {
    const requestedScope = this.session.snapshot();

    if (!requestedScope) {
      return;
    }

    try {
      const profile = await firstValueFrom(
        this.http.get<Profile>('/api/me')
      );

      const current = this.session.snapshot();

      if (!current
          || current.epoch !== requestedScope.epoch
          || current.userId !== requestedScope.userId
          || profile.id !== current.userId) {
        return; // Kết quả thuộc phiên cũ hoặc sai user.
      }

      this.profile.set(profile);
    } catch {
      // Tùy nghiệp vụ: báo lỗi nếu vẫn là phiên hiện hành.
    }
  }
}
~~~

Trong ví dụ, listener `scope$` là root-scoped và sống cùng root service theo chủ đích. Khi scope chuyển `null`, Signal bị xóa trước; khi Promise A trả về muộn, kiểm tra epoch không cho phép nó khôi phục dữ liệu A.

Tuy nhiên, **epoch guard không hủy network request**; nó chỉ từ chối *commit kết quả*. Với dữ liệu Observable có thể điều phối, pipeline `switchMap` ở mục 5 thường phù hợp hơn và tự xử lý teardown. Nếu dùng `firstValueFrom`, cần biết Promise không có API `unsubscribe()` cho consumer.

Còn một tình huống cần phòng ngừa: callback của **phiên A cũ** không được thực hiện các thao tác `finally` như `profile.set(null)` hoặc `loading.set(false)` sau khi B đăng nhập nếu các thao tác ấy không kiểm tra epoch. Guard cần đặt **trước mọi thao tác ghi**, không chỉ trước nhánh thành công.

## 9. NgRx Store: reset dữ liệu riêng tư và bỏ qua action cũ

Với NgRx, dữ liệu A có thể nằm trong feature state ngay cả sau khi component A bị hủy. Vì Store thường sống lâu hơn một route, việc xóa một `AsyncPipe` hoặc unsubscribe selector không làm dữ liệu trong Store biến mất.

Thiết kế nên có một **action thay đổi phiên** và một quy tắc reducer **reset dữ liệu riêng tư**. Kết quả async cũng nên mang `scope`/`epoch` để reducer từ chối nếu thuộc đời phiên đã cũ.

~~~typescript
import { SessionScope } from './session-scope.service';
import {
  createActionGroup,
  emptyProps,
  props,
  createReducer,
  on,
} from '@ngrx/store';

interface Profile {
  id: string;
  displayName: string;
}

interface PrivateState {
  scope: SessionScope | null;
  profile: Profile | null;
  error: string | null;
}

export const PrivateActions = createActionGroup({
  source: 'Private Session',
  events: {
    'Session Opened': props<{ scope: SessionScope }>(),
    'Signed Out': emptyProps(),
    'Profile Loaded': props<{
      scope: SessionScope;
      profile: Profile;
    }>(),
    'Profile Load Failed': props<{ scope: SessionScope }>(),
  },
});

const initialState: PrivateState = {
  scope: null,
  profile: null,
  error: null,
};

function isCurrent(
  state: PrivateState,
  scope: SessionScope
): boolean {
  return state.scope !== null
    && state.scope.epoch === scope.epoch
    && state.scope.userId === scope.userId;
}

export const privateReducer = createReducer(
  initialState,

  // Phiên mới không được giữ profile hoặc error của phiên cũ.
  on(PrivateActions.sessionOpened, (_state, { scope }) => ({
    scope,
    profile: null,
    error: null,
  })),

  on(PrivateActions.signedOut, () => initialState),

  // Chặn action trả về muộn từ phiên cũ.
  on(PrivateActions.profileLoaded, (state, { scope, profile }) => {
    if (!isCurrent(state, scope)
        || profile.id !== scope.userId) {
      return state;
    }

    return { ...state, profile, error: null };
  }),

  on(PrivateActions.profileLoadFailed, (state, { scope }) =>
    isCurrent(state, scope)
      ? { ...state, error: 'Không thể tải hồ sơ.' }
      : state
  )
);
~~~

**Hai lớp phòng vệ đang làm việc cùng nhau:**

1. `signedOut` xóa dữ liệu A khỏi state ngay khi nhận action.
2. `isCurrent(...)` bảo đảm một `profileLoaded(A)` đến sau khi B đã mở phiên **không thể ghi profile A vào state B**.

Khi có nhiều feature như lịch sử giao dịch, thông tin thanh toán, danh sách đơn hàng và dữ liệu người dùng, phải lập danh sách các slice cần reset và đảm bảo tất cả chúng tuân theo chính sách phiên. Không nên reset bừa toàn bộ Store nếu ứng dụng có state công khai hoặc cài đặt không liên quan người dùng; cũng không nên giữ sót bất kỳ dữ liệu cá nhân nào chỉ vì nó ở một feature riêng.

### Effect hủy công việc trước khi phát action

Reducer guard là lớp an toàn cuối; nên ngừng luôn công việc không còn cần thiết.

~~~typescript
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  map,
  of,
  switchMap,
  takeUntil,
} from 'rxjs';
import { PrivateActions } from './private.actions';

interface Profile {
  id: string;
  displayName: string;
}

@Injectable()
export class PrivateEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly loadProfile$ = createEffect(() =>
    this.actions$.pipe(
      ofType(PrivateActions.sessionOpened),
      switchMap(({ scope }) =>
        this.http.get<Profile>('/api/me').pipe(
          map((profile) =>
            PrivateActions.profileLoaded({ scope, profile })
          ),
          catchError(() =>
            of(PrivateActions.profileLoadFailed({ scope }))
          ),
          takeUntil(
            this.actions$.pipe(
              ofType(PrivateActions.signedOut)
            )
          )
        )
      )
    )
  );
}
~~~

- `switchMap` hủy subscription request của phiên trước nếu một `sessionOpened` mới đến.
- `takeUntil(signedOut)` khiến request hiện tại ngừng được theo dõi khi logout.
- `catchError` ở bên trong request giúp Effect không chết hoàn toàn chỉ vì một lần HTTP lỗi.
- Ngay cả khi có callback ngoại vi không thể hủy hoặc một Effect khác vô tình phát action A, **reducer vẫn kiểm tra scope**.

Ứng dụng phải đăng ký reducer, Effect và auth workflow theo cấu trúc NgRx đang dùng, ví dụ `provideState(...)`/`provideEffects(...)` nếu dùng standalone providers. **Không dispatch `signedOut` lần thứ hai từ callback logout server cũ** sau khi một phiên B đã bắt đầu: bước xóa state phải gắn với hành động kết thúc phiên cục bộ đúng thời điểm, không phụ thuộc thời gian trả về của mạng.

Lưu ý bảo mật: NgRx DevTools, logging action/state và cơ chế persist có thể giữ bản sao dữ liệu cá nhân. Nếu cần dùng những công cụ này, cần có chính sách redaction, quyền truy cập và dọn dữ liệu phù hợp. Reset Store ở runtime không tự xóa history của mọi công cụ debug hoặc persisted state.

## 10. Signals và SignalStore: luôn ràng buộc dữ liệu với phiên

Signal rất phù hợp cho **giá trị hiện tại** và `computed`, nhưng một `signal<Profile | null>` trong root service vẫn có thể giữ A sau logout nếu không được reset.

~~~typescript
import { Injectable, inject, signal } from '@angular/core';
import { SessionScopeService } from './session-scope.service';

interface Profile {
  id: string;
  displayName: string;
}

@Injectable({ providedIn: 'root' })
export class PrivateProfileState {
  private readonly scope = inject(SessionScopeService);
  private readonly profileState = signal<Profile | null>(null);

  readonly profile = this.profileState.asReadonly();

  reset(): void {
    this.profileState.set(null);
  }

  acceptFromApi(
    profile: Profile,
    requestedEpoch: number
  ): void {
    const current = this.scope.snapshot();

    if (!current
        || current.epoch !== requestedEpoch
        || current.userId !== profile.id) {
      return; // Không ghi dữ liệu của phiên cũ.
    }

    this.profileState.set(profile);
  }
}
~~~

Khi logout, auth coordinator phải gọi `reset()` hoặc để state được suy ra từ nguồn phiên như phần `AccountFacade`. Nếu một component đã lấy sẵn `const profile = state.profile()` và sao chép dữ liệu sang một biến riêng, biến riêng đó cũng phải được loại bỏ khỏi view; đừng tạo quá nhiều bản copy writable của dữ liệu nhạy cảm.

Với SignalStore (`@ngrx/signals`), quyền sở hữu cũng quan trọng tương tự:

- SignalStore cấp **component** có thể được hủy khi component bị hủy, nhưng **logout không đồng nghĩa component chắc chắn bị hủy ngay**.
- SignalStore cấp **root** sống qua nhiều route; phải có phương thức/state transition để xóa user-scoped state.
- Method bất đồng bộ hoặc `rxMethod` phải từ chối commit kết quả A sau khi scope đã đổi; dùng `switchMap` theo nguồn phiên hoặc epoch guard.
- `computed` không thay thế backend authorization và không tự xóa persist cache.

### Chuyển AccountFacade thành Signal ở ranh giới component

~~~typescript
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { AccountFacade } from './account-facade.service';

@Component({
  selector: 'app-private-account',
  standalone: true,
  template: `
    @if (state(); as vm) {
      @switch (vm.kind) {
        @case ('signedOut') { <p>Vui lòng đăng nhập.</p> }
        @case ('loading') { <p>Đang tải dữ liệu...</p> }
        @case ('ready') {
          <p>Xin chào {{ vm.profile.displayName }}.</p>
        }
        @case ('error') { <p>Không thể tải hồ sơ.</p> }
      }
    }
  `,
})
export class PrivateAccountComponent {
  private readonly facade = inject(AccountFacade);

  readonly state = toSignal(this.facade.state$, {
    initialValue: { kind: 'signedOut' } as const,
  });
}
~~~

`toSignal` subscribe vào luồng `state$` và mặc định dọn subscription theo injection context. Giá trị khởi đầu ở đây không chứa thông tin người dùng. Khi session scope chuyển `null`, Signal sẽ nhận `signedOut` thay vì giữ dữ liệu A.

**Chú ý:** `toSignal` trong một root service vẫn thuộc vòng đời root, không tự biến thành component-scoped. Nếu dữ liệu cần reset vì logout, hãy bảo đảm nguồn Observable tự phát trạng thái logout hoặc có cơ chế reset độc lập.

## 11. Browser cache và dữ liệu lưu bền vững cũng phải được kiểm soát

Xóa `Map`, `BehaviorSubject` hoặc NgRx Store chưa đủ nếu ứng dụng còn dùng storage khác. Với dữ liệu cá nhân, cần kiểm tra:

| Nơi dữ liệu có thể còn tồn tại | Rủi ro | Chính sách gợi ý |
|---|---|---|
| HTTP cache của trình duyệt | Response A bị dùng lại sau khi B đăng nhập nếu HTTP cache policy sai | Dùng response header phù hợp, thường `Cache-Control: no-store` cho dữ liệu nhạy cảm; cấu hình backend đúng |
| Angular Service Worker / data cache | URL API được cache theo chính sách ứng dụng dù user đã đổi | Tránh cache phản hồi xác thực nhạy cảm bằng cấu hình dataGroups; xác minh hành vi logout |
| Query cache của thư viện khác | Query key không chứa user/tenant; dữ liệu A tái sử dụng | Đưa identity/scope vào key, cancel và clear/invalidate user queries lúc logout |
| IndexedDB | Dữ liệu A lưu lâu trên thiết bị dùng chung | Namespace theo user/tenant, xóa có kiểm soát và xem xét mã hóa/quy tắc retention |
| localStorage/sessionStorage | Dữ liệu cá nhân còn sau logout hoặc refresh | Hạn chế lưu; xóa dữ liệu user-scoped trên logout |
| Persisted NgRx state | Hydration đưa profile A trở lại Store sau B đăng nhập | Không persist PII không cần thiết; kiểm tra scope trước hydrate và reset khi logout |
| Browser history/back-forward cache | UI cũ có thể được khôi phục khi quay lại trang | Dùng auth guard, kiểm tra lại phiên, dọn dữ liệu riêng tư khi logout và khi view được khôi phục |
| DevTools/logging/analytics | Payload cá nhân được ghi lại ngoài cache ứng dụng | Redact dữ liệu nhạy cảm và quản lý quyền truy cập/retention |

**Phân biệt `private` và `no-store` trong HTTP:** `Cache-Control: private` chỉ giới hạn phạm vi cache chia sẻ, nhưng vẫn có thể cho phép browser cache cá nhân lưu response; với nội dung nhạy cảm không được lưu, `no-store` thường phù hợp hơn. Đừng coi việc thêm một HTTP header là cách duy nhất bảo đảm không lộ dữ liệu: ứng dụng vẫn có thể giữ object ở root memory, Store hoặc IndexedDB.

`Vary: Authorization` hay `Vary: Cookie` có thể là một phần chiến lược HTTP caching ở môi trường thích hợp, nhưng không thay thế chính sách `no-store` cho dữ liệu nhạy cảm hay việc cấu hình cache/CDN/server an toàn. Backend **phải** kiểm tra quyền của mỗi request; cache client không thể cấp quyền truy cập.

### Dữ liệu công khai không cần xóa cùng dữ liệu cá nhân

Cache ảnh logo, stylesheet hoặc danh sách danh mục công khai thường không có cùng ranh giới với số dư tài khoản. Nên chia các vùng cache:

- **Global/public cache:** nội dung công khai, có TTL hoặc chính sách versioning.
- **Session/user cache:** dữ liệu cá nhân, đóng theo scope của phiên và quyền.
- **Ephemeral view state:** bộ lọc, kết quả nhập và trạng thái tạm của một component, dọn khi view không còn tồn tại hoặc khi logout.
- **Persisted user data:** chỉ lưu khi có mục đích, namespace và chiến lược xóa rõ ràng.

Mục tiêu là **xóa đúng dữ liệu nhạy cảm mà không phá hủy tài nguyên công khai không liên quan**, đồng thời không để sót dữ liệu từ phiên cũ.

## 12. Nhiều tab và chuyển tài khoản trong cùng trình duyệt

Một tab đã logout không có nghĩa mọi tab khác tự động biết, nhất là khi mỗi tab giữ một root Angular app riêng và các cache trong RAM không chia sẻ với nhau.

Một thiết kế thường có:

1. Mỗi tab có session state riêng nhưng theo dõi biến cố logout chung từ auth/session layer.
2. Khi tab A logout, nó phát **thông điệp invalidation** cho tab khác bằng cơ chế như `BroadcastChannel` hoặc sự kiện storage, nếu môi trường hỗ trợ.
3. Tab nhận được thông điệp lập tức `endLocalSession()`, dọn state/cache user-scoped và điều hướng/che view.
4. Server cũng phải vô hiệu hóa credentials/phiên theo chính sách, vì thông điệp giữa các tab không phải biện pháp xác thực đáng tin cậy.
5. Sau khi tab đang mở lại được kích hoạt, ứng dụng nên kiểm tra phiên hiện hành và quyền truy cập trước khi hiển thị dữ liệu nhạy cảm đã lưu.

Ví dụ thông điệp chỉ truyền sự kiện, **không chứa token hoặc profile**:

~~~typescript
// Minh họa ở browser có hỗ trợ BroadcastChannel.
const channel = new BroadcastChannel('session-events');

channel.postMessage({ type: 'signed-out' });

// Ở tab khác: listener nhận 'signed-out' rồi gọi
// auth coordinator để vô hiệu hóa scope và private state.
channel.addEventListener('message', (event) => {
  if (event.data?.type === 'signed-out') {
    // localSessionBoundary.invalidateVisibleSession();
  }
});

// Khi owner không còn dùng channel:
// channel.close();
~~~

Đoạn trên là phác thảo giao thức, không phải ví dụ auth hoàn chỉnh. Không được dùng `BroadcastChannel` làm căn cứ duy nhất cho ủy quyền hoặc cho rằng mọi tab luôn nhận đủ event; cần cơ chế đồng bộ phiên từ backend khi cần.

### Cùng user nhưng phiên mới vẫn phải tách dữ liệu

Bản cache của A từ **phiên A số 1** có thể không phù hợp ở **phiên A số 2** nếu quyền truy cập đã đổi. Vì vậy, chỉ kiểm tra `userId === 'A'` là chưa đủ để bảo vệ khỏi stale data. Cần cân nhắc epoch, phiên thực tế, quyền/tenant và thời điểm invalidate.

## 13. Kiểm thử RxJS: A → logout → B, kể cả A vẫn phát kết quả

Một bài test tốt phải thử **hai lớp**: dữ liệu bị xóa khi logout và dữ liệu cũ **không quay lại** do callback đến muộn. Dùng Subject giúp điều khiển chính xác trình tự mà không gọi backend thật.

~~~typescript
import {
  BehaviorSubject,
  Observable,
  Subject,
  finalize,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs';

type Scope = { userId: string; epoch: number };

type ViewState =
  | { kind: 'signedOut' }
  | { kind: 'loading'; userId: string }
  | { kind: 'ready'; userId: string; name: string };

describe('session-scoped stream', () => {
  it('xóa A khi logout và không cho response A lấn B', () => {
    const scope$ = new BehaviorSubject<Scope | null>(null);
    const resultA$ = new Subject<string>();
    const resultB$ = new Subject<string>();

    let aTeardown = false;
    const events: ViewState[] = [];

    function fetchProfile(scope: Scope): Observable<string> {
      if (scope.userId === 'A') {
        return resultA$.pipe(
          finalize(() => { aTeardown = true; })
        );
      }
      return resultB$;
    }

    const view$ = scope$.pipe(
      switchMap((scope): Observable<ViewState> => {
        if (!scope) {
          return of<ViewState>({ kind: 'signedOut' });
        }

        return fetchProfile(scope).pipe(
          map((name): ViewState => ({
            kind: 'ready',
            userId: scope.userId,
            name,
          })),
          startWith<ViewState>({
            kind: 'loading',
            userId: scope.userId,
          })
        );
      }),
      shareReplay({ bufferSize: 1, refCount: true })
    );

    const mainSubscription = view$.subscribe(
      (value) => events.push(value)
    );

    scope$.next({ userId: 'A', epoch: 1 });
    resultA$.next('Tên A');

    expect(events[events.length - 1]).toEqual({
      kind: 'ready', userId: 'A', name: 'Tên A',
    });

    scope$.next(null); // Logout.
    expect(aTeardown).toBeTrue();
    expect(events[events.length - 1]).toEqual({
      kind: 'signedOut',
    });

    const lateEvents: ViewState[] = [];
    const lateSubscription = view$.subscribe(
      (value) => lateEvents.push(value)
    );

    // Subscriber đến sau logout không nhận lại tên A.
    expect(lateEvents).toEqual([{ kind: 'signedOut' }]);

    scope$.next({ userId: 'B', epoch: 3 });
    expect(events[events.length - 1]).toEqual({
      kind: 'loading', userId: 'B',
    });

    // Mô phỏng nguồn A vẫn cố phát sau khi bị unsubscribe.
    resultA$.next('A trả lời muộn');
    expect(events[events.length - 1]).toEqual({
      kind: 'loading', userId: 'B',
    });

    resultB$.next('Tên B');
    expect(events[events.length - 1]).toEqual({
      kind: 'ready', userId: 'B', name: 'Tên B',
    });

    mainSubscription.unsubscribe();
    lateSubscription.unsubscribe();
    scope$.complete();
    resultA$.complete();
    resultB$.complete();
  });
});
~~~

Test chứng minh:

- Khi A logout, `switchMap` teardown inner A.
- Replay buffer cập nhật thành trạng thái `signedOut`.
- Subscriber đến muộn trong trạng thái logout không nhận profile A.
- Khi B mở phiên, trạng thái đầu là `loading B`, sau đó chỉ nhận response B.
- Dữ liệu từ nguồn A không còn consumer trong pipeline nên không thể ghi đè B.

### Trường hợp HTTP đã hoàn tất và replay buffer còn tồn tại

Nên có một test riêng cho cache HTTP hữu hạn đã hoàn tất trước logout: tạo `http.get(...).pipe(shareReplay(...))` trong service root, xác minh rằng nếu không thay nguồn theo phiên nó có thể replay dữ liệu A cho B; sau đó thay bằng `session.scope$.pipe(switchMap(...))` và xác nhận cache mới không phát A. Đây là lỗi khác với request A đang chạy, vì trong trường hợp này request đã **complete từ lâu**.

## 14. Kiểm thử Angular HttpClient: cancellation và ranh giới phiên

Có thể dùng `HttpTestingController` của Angular để kiểm tra request bị hủy khi session kết thúc. Sau đây là phác thảo kiểm thử cho `AccountFacade` và `SessionScopeService` ở mục 5.

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { AccountFacade } from './account-facade.service';
import { SessionScopeService } from './session-scope.service';

describe('AccountFacade logout isolation', () => {
  it('không giữ dữ liệu A và hủy request A đang chờ', () => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    const facade = TestBed.inject(AccountFacade);
    const session = TestBed.inject(SessionScopeService);
    const http = TestBed.inject(HttpTestingController);

    const observed: string[] = [];
    const sub = facade.state$.subscribe((state) => {
      observed.push(
        state.kind === 'ready'
          ? 'ready:' + state.profile.id
          : state.kind
      );
    });

    session.beginAuthenticatedSession('A');
    const requestA = http.expectOne('/api/me');

    session.endLocalSession();

    expect(requestA.cancelled).toBeTrue();
    expect(observed[observed.length - 1]).toBe('signedOut');

    session.beginAuthenticatedSession('B');
    const requestB = http.expectOne('/api/me');

    requestB.flush({
      id: 'B',
      displayName: 'Người B',
      email: 'b@example.test',
    });

    expect(observed[observed.length - 1]).toBe('ready:B');
    expect(observed).not.toContain('ready:A');

    sub.unsubscribe();
    http.verify({ ignoreCancelled: true });
  });
});
~~~

`provideHttpClient()` phải được khai báo trước `provideHttpClientTesting()` theo hướng dẫn Angular. `requestA.cancelled` xác minh client đã hủy request đang chờ khi scope trở thành `null`. Tuy nhiên, **một request đã được server xử lý trước lúc bị hủy** vẫn có thể có tác động phía server; kiểm thử cancellation không thay thế kiểm thử phân quyền và nhất quán backend.

Các test nên bổ sung:

| Kịch bản | Kết quả bắt buộc |
|---|---|
| A load xong, sau đó logout | State được thay bằng `signedOut`, không giữ profile A |
| B login trên cùng root service | B nhận `loading B`, không replay profile A |
| A request đang pending khi logout | Subscription của A được teardown/cancel; không ghi A vào state |
| A callback Promise trả muộn khi B đã login | Epoch guard từ chối commit |
| A logout API trả lỗi sau khi B login | Không reset lại state của B bởi callback cũ |
| Cùng user A logout rồi login lại | Epoch mới; không dùng kết quả của đời phiên trước |
| B và A cùng dùng URL `/api/me` | Cache phải phân biệt session; không dùng khóa URL chung |
| Chuyển tenant hoặc thay đổi quyền | Invalidate state/cache thuộc tenant/quyền cũ |
| Refresh trang và hydrate Store | Không phục hồi dữ liệu A nếu auth session đã đổi |
| Tab 1 logout khi tab 2 vẫn mở | Tab 2 nhận invalidation hoặc xác thực lại trước khi hiển thị |
| UI nhạy cảm bị khôi phục từ lịch sử trình duyệt | Auth guard và kiểm tra session không để dữ liệu cũ tồn tại |
| HTTP API trả profile.id không khớp scope | Không hiển thị dữ liệu sai tài khoản; ghi nhận lỗi an toàn |

## 15. Những sai lầm dễ gây lộ dữ liệu

| Sai lầm | Vì sao nguy hiểm? | Hướng xử lý |
|---|---|---|
| Cache `'/api/me'` một lần trong root service | URL giống nhau giữa các user | Gắn request với scope, không dùng cache xuyên phiên |
| Tin `refCount: true` tự xóa cache khi logout | HTTP đã complete vẫn có thể giữ replay | Cô lập cache theo phiên và phát `signedOut` |
| Chỉ gọi `unsubscribe()` khi rời route | State A đã lưu trong singleton vẫn tồn tại | Reset state user-scoped ngay khi logout |
| Chỉ gọi `cache.clear()` | Consumer khác còn giữ Observable/giá trị A | Xóa state, teardown, đổi namespace cache |
| Đợi API logout xong mới xóa profile | Trong lúc chờ mạng vẫn hiển thị A | Vô hiệu hóa local session đồng bộ trước |
| Luồng A trả muộn và gọi `profile.set(A)` | Dữ liệu cũ quay lại sau khi đã xóa | `switchMap`, kiểm tra epoch trước mọi write |
| Check userId nhưng không check đời phiên | Cùng user đăng nhập lại có thể bị dữ liệu cũ chi phối | Dùng epoch/session identity và invalidate phù hợp |
| Cache chỉ theo tenant, không xét quyền user | Người cùng tenant có thể có quyền khác nhau | Phân tách theo principal và phạm vi authorization |
| Reset Auth state nhưng không reset feature NgRx | Các selector vẫn trả giao dịch A | Reset các private slices và chặn action cũ |
| Persist profile trong localStorage không xóa | B hoặc người dùng máy chung có thể đọc lại A | Hạn chế persist, namespace/xóa theo session |
| Xóa client cache nhưng backend trả sai dữ liệu | Backend không phân quyền hoặc shared cache cấu hình sai | Phân quyền ở server, cache headers, test end-to-end |
| Logout tab này nhưng tab khác còn A | Mỗi tab có RAM state độc lập | Đồng bộ logout, revalidate với server |
| Dùng `finally` của request A để reset loading B | Callback cũ không kiểm tra scope | Guard mọi write theo epoch, không chỉ nhánh thành công |

**Không coi biện pháp client là ranh giới ủy quyền cuối cùng.** Các kỹ thuật RxJS/Signals/Store ngăn lỗi hiển thị và phát lại cache giữa phiên; server phải xác thực chủ thể, kiểm tra quyền truy cập từng resource và không cho response nhạy cảm bị chia sẻ sai qua proxy/CDN/cache trung gian.

## 16. Bài thực hành: tìm và sửa lỗi cache giữa hai tài khoản

Giả sử hệ thống Angular có:

~~~typescript
@Injectable({ providedIn: 'root' })
export class BillingService {
  private readonly http = inject(HttpClient);

  readonly invoices$ = this.http.get<Invoice[]>('/api/invoices').pipe(
    shareReplay(1)
  );
}
~~~

Giả định `Invoice` là kiểu dữ liệu hóa đơn được định nghĩa trong ứng dụng. Người A mở trang hóa đơn, API trả các hóa đơn A. Sau đó A đăng xuất; `BillingService` vẫn nằm ở root. B đăng nhập cùng browser và đi vào trang hóa đơn.

**Yêu cầu:**

1. Chỉ ra lý do cụ thể vì sao `invoices$` có nguy cơ phát hóa đơn A cho B.
2. Thay `shareReplay(1)` bằng `shareReplay({ bufferSize: 1, refCount: true })` có tự giải quyết rò rỉ không? Vì sao?
3. Nếu chỉ gọi `Map.clear()` ở lúc logout mà component cũ vẫn giữ `invoices$`, còn rủi ro nào?
4. Thiết kế `SessionScopeService` với `userId` và `epoch`; đề xuất cách kết hợp `scope$`, `switchMap` và HTTP để phát `signedOut/loading/success/error`.
5. Khi request A chưa hoàn tất mà B đã đăng nhập, hai biện pháp nào vừa giảm công việc dư vừa ngăn kết quả A ghi lên giao diện B?
6. Nếu ứng dụng có `NgRx Store` giữ danh sách hóa đơn, nên reset và bảo vệ reducer bằng cách nào?
7. Nếu dùng localStorage để lưu bộ lọc và danh sách hóa đơn, có nên giữ cả hai khi logout không? Nếu muốn giữ bộ lọc chung, cần đánh giá tiêu chí gì?
8. Đề xuất kiểm thử với ba mốc: API A trả trước logout; A trả sau logout; B đăng nhập bằng cùng tài khoản A nhưng đời phiên mới.

### Gợi ý tự đối chiếu

1. Root service tạo một Observable HTTP được cache và hoàn tất trong đời A, nên subscriber ở đời B có thể nhận lại replay buffer của A. Tên URL không làm nguồn tự thay theo credentials mới.
2. Không. `refCount` không tương đương invalidation theo phiên, đặc biệt với HTTP đã hoàn tất.
3. Xóa Map chỉ bỏ entry lookup; subscriber hoặc biến đã giữ tham chiếu Observable cũ vẫn có thể nhận replay/response A.
4. `scope$` phát `null` khi logout; `switchMap` trả `signedOut` ở nhánh `null`, còn nhánh có scope tạo HTTP mới, phát `loading` và `ready/error`. `shareReplay` đặt sau ranh giới scope để consumer mới không được phát dữ liệu A trong đời B.
5. `switchMap` giúp unsubscribe HTTP A; kiểm tra `epoch`/`userId` trước mọi write giúp chống callback A về muộn, nhất là tác vụ không thể hủy.
6. Dispatch logout để reset private feature state, đồng thời reducer chỉ nhận response action có scope khớp với phiên hiện tại; Effects hủy tác vụ cũ khi logout.
7. Danh sách hóa đơn là dữ liệu riêng tư, cần xóa hoặc cô lập chặt. Bộ lọc có thể là cấu hình UI không nhạy cảm, nhưng nếu nó chứa thông tin người dùng, tenant hoặc bộ lọc tài chính riêng, cũng phải reset/namespace phù hợp.
8. Test API A đã hoàn tất trước logout phải xác nhận cache không replay A; test request A pending phải xác nhận teardown và không commit; test cùng user đăng nhập lại phải xác nhận epoch mới khiến response cũ không còn hợp lệ.

## 17. Checklist trước khi bàn giao tính năng logout

- [ ] Có **một nguồn đáng tin cậy** định nghĩa phiên đang hoạt động không?
- [ ] Khi logout, UI đổi sang trạng thái không có dữ liệu cá nhân **trước khi** chờ network chưa?
- [ ] Mỗi lần login có một **session epoch/identity mới**, kể cả cùng tài khoản chưa?
- [ ] Những nơi `shareReplay`/BehaviorSubject/Signal/Store giữ dữ liệu cá nhân đã được liệt kê chưa?
- [ ] Cache key có đủ user, tenant/workspace, session và thông số ảnh hưởng quyền chưa?
- [ ] Cache của HTTP đã complete có bị nhầm là tự reset nhờ `refCount` không?
- [ ] Request đang chạy được hủy khi không còn hợp lệ, và callback muộn bị chặn bởi scope guard chưa?
- [ ] Reducer/Effect NgRx xử lý logout đồng bộ, reset private slices và từ chối action stale chưa?
- [ ] Persisted storage, service worker, browser cache, Query cache và DevTools có chính sách dữ liệu riêng tư chưa?
- [ ] Logout ở tab khác hoặc thay tenant/quyền có kích hoạt invalidation cần thiết không?
- [ ] Backend đã kiểm tra quyền và cấu hình cache headers thích hợp cho dữ liệu nhạy cảm chưa?
- [ ] Test đã bao phủ A → logout → B, cùng user login lại, Promise muộn và HTTP đã complete chưa?

**Điểm cần ghi nhớ:** chia sẻ luồng giúp tiết kiệm tài nguyên, nhưng cache chỉ an toàn khi **được giới hạn bởi đúng phiên và quyền truy cập**. Logout phải là một **chuyển đổi trạng thái có kiểm soát**: xóa khả năng hiển thị dữ liệu A, dừng các công việc liên quan A, vô hiệu hóa cache và từ chối mọi kết quả không còn thuộc phiên hiện hành. `shareReplay` là công cụ tối ưu hóa luồng, **không phải cơ chế phân quyền**.

### Tài liệu tham khảo

- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay)
- [RxJS — share](https://rxjs.dev/api/operators/share)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — BehaviorSubject](https://rxjs.dev/api/index/class/BehaviorSubject)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Security best practices](https://angular.dev/best-practices/security)
- [Angular — Service worker configuration](https://angular.dev/ecosystem/service-workers/config)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [MDN — HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching)
- [MDN — BroadcastChannel](https://developer.mozilla.org/en-US/docs/Web/API/BroadcastChannel)


