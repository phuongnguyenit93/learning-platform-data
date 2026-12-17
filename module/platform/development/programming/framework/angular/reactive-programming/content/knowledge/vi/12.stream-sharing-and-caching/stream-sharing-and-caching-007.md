# Invalidation, refresh, thời gian hết hạn và dữ liệu stale

Một trang Angular tải danh sách khóa học từ HTTP và có hai component cùng hiển thị kết quả. Ta không muốn hai component gửi hai request giống nhau. Tuy nhiên, **chia sẻ được một request** chưa đủ để có **cache đúng**: sau khi người dùng chỉnh sửa khóa học, dữ liệu đã lưu có thể sai; sau một phút, bản dữ liệu có thể quá hạn; khi mạng mất kết nối, giao diện cần quyết định có tiếp tục hiển thị dữ liệu cũ hay không.

Bài này thuộc chương **Chia sẻ và cache** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Ta sẽ thiết kế rõ **cache key, thời gian còn mới, invalidation, refresh, stale-while-revalidate và quyền ghi cache**, thay vì cho rằng cứ thêm `shareReplay(1)` là mọi vấn đề đã được giải quyết.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **sharing**, **caching**, **invalidation**, **refresh**, **expiration** và dữ liệu **stale**.
2. Mô tả chính xác khả năng và giới hạn của `shareReplay({ bufferSize: 1, refCount: true })` đối với HTTP và Observable dài hạn.
3. Chọn một chính sách **cache-first**, **network-first** hoặc **stale-while-revalidate (SWR)** phù hợp nghiệp vụ.
4. Định nghĩa khóa cache và TTL rõ ràng; phân biệt bản dữ liệu chưa có, còn mới, đã quá hạn và chủ động bị vô hiệu hóa.
5. Viết Angular service dùng chung request đang chạy, giữ snapshot cũ, làm mới có kiểm soát và ngăn request cũ ghi đè kết quả mới.
6. Kiểm thử bằng đồng hồ giả, `HttpTestingController` và test RxJS để kiểm tra thời điểm hết hạn, nhiều subscriber và phản hồi đảo thứ tự.

## 1. Sáu thuật ngữ dễ bị dùng lẫn

| Khái niệm | Câu hỏi cần trả lời | Hành vi mong đợi |
| --- | --- | --- |
| **Sharing / multicast** | Hai subscriber đang hoạt động có dùng chung **một producer** không? | Tránh hai request cùng lúc khi đọc cùng một luồng được chia sẻ |
| **Caching** | Đã lưu kết quả của lượt tải trước để đọc lại chưa? | Có thể phục vụ subscriber đến sau mà không cần gọi HTTP |
| **Freshness** | Kết quả còn đáp ứng chính sách “mới” không? | Quyết định có thể dùng ngay hay cần tải lại |
| **Expiration / TTL** | Đã quá khoảng thời gian quy định chưa? | Một snapshot chuyển từ fresh sang stale theo đồng hồ |
| **Invalidation** | Có sự kiện làm mất hiệu lực bản đã lưu không? | Đánh dấu stale ngay, không cần đợi TTL |
| **Refresh / revalidation** | Có cần kiểm tra/lấy bản mới từ nguồn gốc không? | Khởi chạy request mới, cập nhật cache khi thành công |

**Stale không đồng nghĩa với không tồn tại.** Một cache có thể đang giữ danh sách khóa học đầy đủ nhưng danh sách đó đã quá hạn. Một lỗi mạng cũng không biến nội dung cũ thành “chưa từng có dữ liệu”.

~~~mermaid
flowchart TD
    R["Người đọc yêu cầu dữ liệu"] --> K["Xác định cache key"]
    K --> H{"Có snapshot?"}
    H -->|Không| L["Tải từ mạng"]
    H -->|Có| F{"Còn fresh?"}
    F -->|Có| C["Trả snapshot ngay"]
    F -->|Không| P{"Chính sách cache?"}
    P -->|"Cache-first chặt"| L
    P -->|"Stale-while-revalidate"| S["Hiển thị stale + đang làm mới"]
    S --> L
    L --> G{"Kết quả có còn hợp lệ?"}
    G -->|"Có, thành công"| U["Lưu snapshot + cập nhật thời điểm"]
    G -->|"Lỗi"| E["Thông báo lỗi, cân nhắc giữ stale"]
    G -->|"Không: request cũ"| D["Bỏ, không commit"]
~~~

### Invalidate không nhất thiết xóa bộ nhớ

Ta có thể **đánh dấu stale** nhưng vẫn giữ dữ liệu cũ để render trong lúc tải lại. Đó là lựa chọn của UI. Ngược lại, khi người dùng **đăng xuất** hoặc đổi tài khoản, dữ liệu trước đó thường phải được **xóa hoặc cô lập theo phạm vi người dùng**; không được dùng SWR để hiển thị dữ liệu riêng tư của phiên trước.

### TTL không tự tạo timer

Một snapshot lưu lúc `t = 0` với TTL 60 giây sẽ hết hạn tại `t = 60_000 ms`. Nhưng bản thân phép so sánh thời gian **không phát ra một sự kiện** ở giây 60. Nếu không có subscriber mới, nút refresh hoặc lịch polling, giao diện đang mở có thể tiếp tục hiển thị bản hiện tại cho đến trigger tiếp theo. Muốn tự kiểm tra đúng thời điểm, phải thiết kế thêm nguồn sự kiện theo lịch.

## 2. Sharing một HTTP Observable không có nghĩa đã có chiến lược cache

`HttpClient.get(...)` trong Angular thông thường trả về Observable **cold**: mỗi lượt subscribe có thể kích hoạt một request mạng mới.

~~~typescript
import { HttpClient } from '@angular/common/http';

interface Course {
  id: number;
  title: string;
}

function loadCourses(http: HttpClient) {
  const courses$ = http.get<readonly Course[]>('/api/courses');

  // Hai subscription độc lập: thông thường tạo hai request.
  courses$.subscribe(items => console.log('A', items));
  courses$.subscribe(items => console.log('B', items));
}
~~~

Muốn hai subscriber cùng dùng producer, cần chia sẻ Observable được **lưu và tái sử dụng**:

~~~typescript
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

interface Course { id: number; title: string }

function sharedCourses(http: HttpClient): void {
  const sharedCourses$ = http.get<readonly Course[]>(
    '/api/courses'
  ).pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  // Cả hai nơi phải subscribe đúng biến sharedCourses$ này.
  sharedCourses$.subscribe(items => console.log('A', items));
  sharedCourses$.subscribe(items => console.log('B', items));
}
~~~

Nếu cả hai subscriber cùng tồn tại trong lúc HTTP chạy, `shareReplay` giúp chia sẻ một subscription upstream. Với một HTTP hữu hạn đã thành công và complete, Observable chia sẻ có thể replay kết quả cho subscriber đến sau **khi chính instance sharedCourses$ đó vẫn được giữ**.

**Nhưng `shareReplay` không tự hiểu:**

- TTL là bao lâu, bản cache đã quá hạn chưa.
- Tham số tìm kiếm nào tạo ra kết quả nào.
- Người dùng vừa thay đổi dữ liệu trên server hay chưa.
- Khi nào cần gọi API lần nữa.
- Dữ liệu có thuộc cùng tenant/tài khoản hiện tại không.
- Có được dùng kết quả cũ nếu mạng bị lỗi không.

Do đó, `shareReplay` chủ yếu giải quyết **vòng đời producer và chia sẻ emission**; một **chính sách cache** cần trạng thái, key và các sự kiện invalidation/refresh riêng.

### Khác nhau giữa share và shareReplay

~~~typescript
import { Subject, share, shareReplay } from 'rxjs';

const source$ = new Subject<number>();
const live$ = source$.pipe(share());
const latest$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

const liveA = live$.subscribe(value => console.log('Live A', value));
const a = latest$.subscribe(value => console.log('A', value));
source$.next(10); // Live A 10 và A 10.
const liveB = live$.subscribe(value => console.log('Live B', value));
// Live B không được phát lại 10.
const b = latest$.subscribe(value => console.log('B', value));
// B 10: nhận lại giá trị đang được buffer.
source$.next(20); // Cả Live A, Live B, A và B nhận 20.

liveA.unsubscribe();
liveB.unsubscribe();
a.unsubscribe();
b.unsubscribe();
~~~

`share()` không chủ động lưu giá trị để replay theo kiểu `ReplaySubject(1)`. `shareReplay(1)` có replay, nhưng **không phải mọi event đều nên replay**: một sự kiện “nhấn Xóa” không có nghĩa nên tự chạy lại khi subscriber đến muộn. Với state có snapshot, replay thường hợp lý hơn.

## 3. Cửa sổ replay không đồng nghĩa thời hạn cache nghiệp vụ

RxJS cho phép cấu hình `shareReplay` với `windowTime`, nhưng điều đó chỉ giới hạn **tuổi các notification được giữ trong replay buffer**. Nó không chủ động invalidate dữ liệu nghiệp vụ hoặc bắt đầu một HTTP request mới đúng lúc TTL hết hạn.

~~~typescript
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

interface Course { id: number; title: string }

function createReplayWindow(http: HttpClient) {
  return http.get<readonly Course[]>(
    '/api/courses'
  ).pipe(
    shareReplay({
      bufferSize: 1,
      windowTime: 60_000,
      refCount: true
    })
  );
}
~~~

Trong ví dụ trên, nếu HTTP đã complete và emission quá cũ để replay, subscriber đến muộn có thể chỉ thấy **thông báo complete mà không có dữ liệu mới**. Nó không tự làm HTTP request khác để thay thế. Một cache TTL đúng cần quyết định **tạo Observable request mới** hoặc đánh dấu snapshot stale sau khi hết hạn.

### refCount và upstream còn chạy

| Cấu hình | Khi subscriber cuối cùng rời đi trước khi upstream hoàn tất | Ngữ cảnh phù hợp |
| --- | --- | --- |
| `shareReplay({bufferSize:1, refCount:true})` | Unsubscribe upstream; có thể dừng timer/HTTP client nếu nguồn hỗ trợ | Request đang chạy hoặc nguồn chỉ cần khi có người đọc |
| `shareReplay({bufferSize:1, refCount:false})` | Upstream có thể tiếp tục hoạt động, kể cả khi không ai đọc | Chỉ khi chủ đích giữ kết nối/chạy nền và có chủ sở hữu rõ |

Với nguồn dài hạn như `interval`, `refCount:false` có thể giữ timer chạy lâu hơn view. Với HTTP hữu hạn, chọn `refCount` cần cân nhắc liệu việc người đọc rời đi có nên hủy request hay không. **Tùy chọn này không phải cơ chế invalidation.**

## 4. Định nghĩa thời gian hết hạn đúng ranh giới

Một cache entry cần tối thiểu:

~~~typescript
interface CacheSnapshot<T> {
  value: T;
  fetchedAtMs: number;
  invalidated: boolean;
}

function isFresh<T>(
  entry: CacheSnapshot<T>,
  nowMs: number,
  ttlMs: number
): boolean {
  const ageMs = nowMs - entry.fetchedAtMs;

  return !entry.invalidated &&
    ageMs >= 0 &&
    ageMs < ttlMs;
}
~~~

Giả sử `fetchedAtMs = 10_000`, `ttlMs = 60_000`:

| Thời điểm hiện tại | Tuổi snapshot | Kết quả |
| --- | --- | --- |
| 69.999 ms | 59.999 ms | Fresh |
| 70.000 ms | 60.000 ms | **Stale** (vừa chạm ranh giới) |
| 70.001 ms | 60.001 ms | Stale |
| 30.000 ms nhưng `invalidated = true` | 20.000 ms | **Stale ngay**, dù chưa quá TTL |

**Quy ước phải ghi rõ:** trong bài này, `age < ttlMs` là fresh, nên `age === ttlMs` đã stale. Một hệ thống khác có thể chọn ranh giới khác, nhưng code và test phải nhất quán.

### fetchedAt khác updatedAt

`fetchedAtMs` là thời điểm client nhận và lưu kết quả; `updatedAt` hoặc `version` trong dữ liệu thường mô tả thời điểm/phiên bản mà **server** cập nhật bản ghi. Không thể thay thế tùy tiện:

- TTL phía client: có thể tính từ lúc client nhận kết quả hợp lệ.
- Độ mới của bản ghi server: xét `revision`, `ETag`, `updatedAt` theo hợp đồng API.
- Ngăn response cũ ghi đè: xét **request ID** hoặc sequence/version tại điểm commit, không chỉ thời gian nhận phản hồi.

Đồng hồ client có thể bị chỉnh lùi, vì vậy ví dụ kiểm tra `ageMs >= 0` để không coi age âm là fresh vô hạn. Với dữ liệu quan trọng hoặc lưu cache lâu dài, cần xem xét nguồn thời gian đáng tin cậy và quy tắc theo server, thay vì dùng `Date.now()` như một bằng chứng tuyệt đối về phiên bản.

## 5. Chọn cache policy theo sản phẩm

| Chính sách | Khi có snapshot fresh | Khi snapshot stale | Khi mạng lỗi |
| --- | --- | --- | --- |
| **Cache-first** | Trả cache ngay | Gọi mạng, thường chờ kết quả | Có thể phát lỗi; tùy chọn fallback |
| **Network-first** | Vẫn ưu tiên mạng nếu cần dữ liệu mới | Ưu tiên mạng | Có thể fallback snapshot khi được phép |
| **Stale-while-revalidate** | Thường trả cache ngay | Hiển thị stale ngay **và** làm mới nền | Giữ stale + cảnh báo nếu nghiệp vụ cho phép |
| **Network-only** | Bỏ qua cache | Gọi mạng | Lỗi |
| **Cache-only** | Trả snapshot đã có | Theo chính sách cho phép stale hay không | Không truy cập mạng |

Ví dụ SWR:

~~~text
t=0          Người dùng mở màn hình; chưa có cache.
t=150 ms     HTTP trả danh sách A, cache ghi A và fetchedAtMs.
t=30 s       Mở lại màn hình, cache A còn fresh → hiển thị A.
t=70 s       Một yêu cầu mới đến, cache A đã stale.
t=70 s       UI lập tức hiển thị A (gắn nhãn "đang cập nhật").
t=70.3 s     HTTP trả danh sách B → cache ghi B, UI chuyển fresh.
~~~

Giả sử TTL bằng 60 giây và các thời điểm là minh họa. SWR cải thiện cảm giác phản hồi, nhưng **UI phải nói rõ khi dữ liệu cũ**. Với số dư tài khoản, quyền truy cập, giá thanh toán hoặc các quyết định nhạy cảm, chính sách “tạm dùng stale” có thể không được phép. Cần phân loại dữ liệu trước khi chọn.

### Khi refresh thất bại

Một trạng thái tốt thường tách hai ý:

- **Dữ liệu nào đang hiển thị?** Có thể vẫn là snapshot stale.
- **Lần cập nhật gần nhất thế nào?** Có thể là lỗi mạng.

Đừng tự động xóa một danh sách cũ còn có ích chỉ vì lần refresh lỗi. Nhưng cũng đừng giả vờ dữ liệu stale là kết quả fresh. Nếu chưa có snapshot, lỗi mạng cần hiển thị nhánh `error` thật sự.

## 6. Ba nguồn invalidation phổ biến

1. **Theo thời gian:** TTL hết hạn khi một lượt đọc hoặc trigger kiểm tra freshness.
2. **Theo sự kiện thay đổi dữ liệu:** sau khi thao tác tạo/sửa/xóa thành công, những cache key liên quan bị đánh dấu stale.
3. **Theo ranh giới ngữ cảnh:** người dùng đổi tài khoản, tenant, quyền truy cập, ngôn ngữ, hoặc bộ lọc; cần đổi cache key hay xóa dữ liệu không còn được phép tái sử dụng.

~~~mermaid
flowchart LR
    WRITE["Mutation thành công"] --> INV["invalidate(cacheKey)"]
    TTL["TTL hết hạn"] --> CHECK["Freshness check"]
    CONTEXT["Đổi user/tenant/filter"] --> KEY["Đổi key hoặc xóa cache"]
    INV --> STALE["Snapshot stale"]
    CHECK --> STALE
    KEY --> STALE
    STALE --> RELOAD["Trigger đọc / refresh"]
    RELOAD --> HTTP["HTTP hoặc SDK"]
    HTTP -->|"Thành công, đúng phiên"| NEW["Commit snapshot fresh"]
    HTTP -->|"Lỗi"| OLD["Giữ stale nếu được phép"]
~~~

**Invalidate khác refresh:** `invalidate(key)` chỉ đánh dấu một bản cache không còn đáng tin. `refresh(key)` phải khởi tạo quá trình lấy mới. Có trường hợp người dùng sửa một khóa học trong popup, ta chỉ invalidate danh sách và đợi đến khi màn hình danh sách mở lại mới refresh. Ngược lại, nút **Làm mới** có thể vừa invalidated vừa gọi mạng ngay.

**Invalidate khác xóa:** với SWR, giữ nội dung cũ có thể hữu ích; với thay đổi tài khoản, **xóa/cô lập** mới là lựa chọn phù hợp.

## 7. Cache key là một phần của tính đúng đắn

Nếu API nhận `category`, `page` và `sort`, không được dùng một key cố định cho mọi request:

~~~typescript
interface CourseQuery {
  category: string;
  page: number;
  sort: 'newest' | 'title';
}

function courseKey(query: CourseQuery): string {
  return JSON.stringify([
    query.category.trim().toLowerCase(),
    query.page,
    query.sort
  ]);
}
~~~

`JSON.stringify` ở đây hoạt động ổn định vì mảng có **thứ tự field cố định**. Nếu thành phần query có thể chứa nhiều lựa chọn không có thứ tự, phải chuẩn hóa chúng (ví dụ sắp xếp ID) trước khi làm key. Chỉ gộp những giá trị thực sự tương đương về nghiệp vụ; không làm mất khác biệt chữ hoa/chữ thường nếu backend coi đó là khác nhau.

**Đặc biệt quan trọng:** với dữ liệu riêng tư, key còn cần phân vùng bởi người dùng/tenant/session hoặc cache phải thuộc service có đúng vòng đời phiên. Không bao giờ để snapshot của một tài khoản được phát cho tài khoản khác chỉ vì họ dùng cùng chuỗi tìm kiếm.

### Giới hạn kích thước cache

Một `Map<string, Entry>` nằm trong root service có thể lớn dần nếu chứa mọi từ khóa từng gõ. TTL chỉ nói về **độ mới**, **không tự xóa entry khỏi bộ nhớ**. Với dữ liệu lớn, bổ sung giới hạn số key (ví dụ LRU), thu hồi entry không còn dùng, hoặc scope theo feature. Cần dọn cả trạng thái request đang chạy khi xóa.

## 8. Xây Angular cache service có TTL, invalidation và in-flight sharing

Ta triển khai một cache **trong bộ nhớ của một phiên ứng dụng**, không phải cache persistent qua reload trang. Hợp đồng:

- Cache theo `category`. Danh sách rỗng `[]` vẫn là kết quả hợp lệ; `null` biểu thị chưa có snapshot.
- TTL = **60.000 ms**, tính từ lúc nhận thành công.
- Nếu snapshot fresh, `load(category)` trả ngay, không gọi HTTP.
- Nếu snapshot stale/missing, một request đang chạy cho cùng key được chia sẻ.
- `invalidate(category)` giữ snapshot nhưng đánh dấu stale và làm mất hiệu lực request cũ.
- Chỉ request có **generation mới nhất** được cập nhật cache; response cũ bị bỏ.
- HTTP lỗi không thay thế snapshot cũ bằng danh sách rỗng.

### Đồng hồ có thể inject để kiểm thử

~~~typescript
// course-cache-clock.ts
import { InjectionToken } from '@angular/core';

export interface Clock {
  now(): number; // epoch milliseconds
}

export const COURSE_CACHE_CLOCK = new InjectionToken<Clock>(
  'COURSE_CACHE_CLOCK',
  { providedIn: 'root', factory: () => ({ now: () => Date.now() }) }
);
~~~

### Triển khai service

~~~typescript
// course-cache.service.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import {
  catchError, defer, EMPTY, filter, finalize, Observable,
  of, shareReplay, tap, throwError
} from 'rxjs';
import { COURSE_CACHE_CLOCK } from './course-cache-clock';

export interface Course {
  readonly id: number;
  readonly title: string;
}

interface Entry {
  data: readonly Course[] | null;
  fetchedAtMs: number | null;
  invalidated: boolean;
  generation: number;
  inFlight$: Observable<readonly Course[]> | null;
}

export interface Snapshot {
  readonly items: readonly Course[];
  readonly fetchedAtMs: number;
  readonly stale: boolean;
}

@Injectable({ providedIn: 'root' })
export class CourseCacheService {
  private readonly http = inject(HttpClient);
  private readonly clock = inject(COURSE_CACHE_CLOCK);
  private readonly ttlMs = 60_000;
  private readonly entries = new Map<string, Entry>();

  private entry(key: string): Entry {
    let current = this.entries.get(key);
    if (!current) {
      current = {
        data: null,
        fetchedAtMs: null,
        invalidated: false,
        generation: 0,
        inFlight$: null
      };
      this.entries.set(key, current);
    }
    return current;
  }

  private isFresh(entry: Entry): boolean {
    if (entry.data === null ||
        entry.fetchedAtMs === null ||
        entry.invalidated) return false;

    const ageMs = this.clock.now() - entry.fetchedAtMs;
    return ageMs >= 0 && ageMs < this.ttlMs;
  }

  snapshot(category: string): Snapshot | null {
    const entry = this.entry(category);
    if (entry.data === null || entry.fetchedAtMs === null) {
      return null;
    }
    return {
      items: entry.data,
      fetchedAtMs: entry.fetchedAtMs,
      stale: !this.isFresh(entry)
    };
  }

  load(category: string): Observable<readonly Course[]> {
    const entry = this.entry(category);

    // Thứ tự quan trọng: nếu một lượt refresh đã bắt đầu,
    // các subscriber tiếp theo cùng nhận request đang chạy.
    if (entry.inFlight$) return entry.inFlight$;
    if (this.isFresh(entry)) return of(entry.data!);

    const generation = ++entry.generation;
    let shared$: Observable<readonly Course[]>;

    shared$ = defer(() =>
      this.http.get<readonly Course[]>(
        '/api/courses', { params: { category } }
      )
    ).pipe(
      // Chỉ thế hệ hiện hành mới được phát/ghi kết quả.
      filter(() => generation === entry.generation),
      tap(items => {
        entry.data = items;
        entry.fetchedAtMs = this.clock.now();
        entry.invalidated = false;
      }),
      catchError(error =>
        generation === entry.generation
          ? throwError(() => error)
          : EMPTY
      ),
      finalize(() => {
        // Không để request cũ dọn mất con trỏ request mới.
        if (entry.inFlight$ === shared$) entry.inFlight$ = null;
      }),
      shareReplay({ bufferSize: 1, refCount: true })
    );

    entry.inFlight$ = shared$;
    return shared$;
  }

  invalidate(category: string): void {
    const entry = this.entry(category);
    entry.generation++;      // Vô hiệu hóa kết quả đang chạy.
    entry.invalidated = true;
    entry.inFlight$ = null;  // Lượt đọc mới có thể tạo request mới.
    // Giữ data và fetchedAtMs để UI có thể hiển thị stale.
  }

  refresh(category: string): Observable<readonly Course[]> {
    this.invalidate(category);
    return this.load(category);
  }

  clearAll(): void {
    for (const entry of this.entries.values()) {
      entry.generation++;
      entry.data = null;
      entry.inFlight$ = null;
    }
    this.entries.clear();
  }
}
~~~

Với Angular, ứng dụng cần cấu hình `provideHttpClient()`; `/api/courses` là endpoint minh họa. Service này chỉ làm việc với **một khóa category**, không tự gộp các tham số khác. Nếu API phụ thuộc thêm `page`, `sort`, người dùng hoặc tenant, hãy mở rộng API service và tạo key đầy đủ như mục 7.

### Phân tích vòng đời trong service

1. **Cache hit:** `isFresh` đúng thì `of(entry.data)` phát snapshot đồng bộ rồi hoàn tất. Không có HTTP.
2. **Cache miss/stale:** chỉ tạo **một** Observable có `shareReplay` cho key; mọi subscriber của lượt tải hiện hành nhận cùng kết quả.
3. **Kết quả thành công:** `tap` nằm **trước `shareReplay`**, vì vậy một subscription upstream ghi cache một lần; cập nhật `fetchedAtMs` khi phản hồi thành công.
4. **Hủy subscriber cuối:** với `refCount:true`, upstream HTTP được unsubscribe; `finalize` xóa con trỏ `inFlight$`. Lần đọc sau có thể tạo request khác.
5. **Invalidate khi request cũ đang chạy:** tăng `generation`; nếu request cũ vẫn hoàn tất do một subscriber còn giữ, `filter` chặn `next` của generation cũ trước khi ghi. Nhánh lỗi cũ cũng bị chuyển thành `EMPTY` để không phát lỗi lỗi thời.
6. **Tài khoản thay đổi:** `clearAll` vô hiệu hóa entry cũ rồi xóa snapshot; mọi UI cũ cũng phải bị ngắt hoặc chuyển đúng ngữ cảnh người dùng mới.

**Giới hạn được nêu rõ:** `invalidate` và `clearAll` trong ví dụ **vô hiệu hóa kết quả**, không chủ động gọi `unsubscribe()` lên mọi consumer của request cũ. Nếu các consumer còn giữ subscription, HTTP cũ có thể tiếp tục chiếm tài nguyên tới khi kết thúc. Với màn hình dùng `switchMap` và lifecycle theo view, consumer thường sẽ đóng nhánh cũ khi nhận trigger mới. Nếu một yêu cầu cần hủy thật trên toàn hệ thống, phải thiết kế cơ chế cancellation riêng bên cạnh generation guard.

`refresh(category)` đánh dấu stale ngay khi phương thức được gọi, nhưng Observable HTTP được trả về vẫn là **cold**: phải có subscriber (`AsyncPipe`, `toSignal` hoặc `subscribe`) thì request mới chạy. Chỉ gọi `cache.refresh('angular')` rồi bỏ giá trị trả về sẽ **không** gửi HTTP.

**Invalidation cũng chưa phải một notification tới mọi màn hình.** Trong mẫu này, `invalidate(category)` cập nhật entry trong `Map` nhưng **không phát sự kiện RxJS/Signal**. Những view đang mở chỉ biết dữ liệu stale khi được kích hoạt đọc lại. Nếu cần đồng bộ tức thì nhiều view sau mutation, thêm một `invalidated$` hoặc Signal trạng thái trong facade dùng chung, để các view nhận trigger và đọc lại theo chính sách; không mặc định `shareReplay` sẽ tự thông báo rằng cache đã hết hiệu lực.

**Tính bất biến:** kiểu `readonly Course[]` ngăn sửa trực tiếp ở mức TypeScript nhưng không tự đóng băng object khi runtime. Không mutate mảng/object đã cache tại chỗ; nếu nhận dữ liệu từ code có thể mutate, tạo snapshot mới/copy hoặc sử dụng mô hình entity state bất biến. Nếu không, một snapshot có thể thay đổi âm thầm mà không có emission hay timestamp mới.

### Vì sao không để lỗi thay cache bằng mảng rỗng?

Nếu API thất bại và code dùng `catchError(() => of([]))` rồi lưu `[]` với timestamp mới, giao diện có thể hiểu “không có khóa học” là dữ liệu fresh. Đây là sai khác nghiêm trọng giữa **không có kết quả** và **không lấy được kết quả**. Service trả lỗi cho tầng UI; UI mới quyết định giữ stale kèm cảnh báo hay hiển thị error khi chưa có snapshot.

## 9. Angular UI với stale-while-revalidate

Service cache lưu snapshot; component quyết định **trạng thái hiển thị**. Chúng ta dùng:

- `FormControl.valueChanges` làm sự kiện đổi category.
- `Subject<void>` cho nút **Làm mới**.
- `merge` hợp nhất sự kiện, `switchMap` thay phiên đọc khi category hoặc ý định refresh đổi.
- `defer` đọc snapshot **tại thời điểm subscribe**, không tạo snapshot cố định khi khai báo pipeline.
- `concat` hiển thị stale/loading trước, rồi đợi fresh/error.
- `AsyncPipe` và `shareReplay` quản lý subscription/chia sẻ pipeline.

### Trạng thái giao diện

~~~typescript
import { Course } from './course-cache.service';

export type CourseView =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | {
      kind: 'ready';
      items: readonly Course[];
      stale: boolean;
      refreshing: boolean;
      warning?: string;
    };
~~~

Ở đây, `kind:'ready', stale:true, refreshing:true` **không phải thành công mới**; nó có nghĩa “đang hiển thị bản cũ trong lúc tải lại”. Sau khi refresh thất bại, vẫn có thể giữ `kind:'ready', stale:true` nhưng `refreshing:false` và thông báo `warning`. Không có snapshot mà request lỗi thì mới vào nhánh `error`.

### Component có thể sử dụng trực tiếp

~~~typescript
import { AsyncPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, concat, defer, map, merge, Observable,
  of, shareReplay, startWith, Subject, switchMap
} from 'rxjs';
import { CourseCacheService } from './course-cache.service';
import { CourseView } from './course-view';

type LoadIntent = {
  category: string;
  force: boolean;
};

@Component({
  selector: 'app-cached-courses',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="category">Danh mục</label>
    <input id="category" [formControl]="category" />
    <button type="button" (click)="refresh()">Làm mới</button>

    @if (view$ | async; as view) {
      @switch (view.kind) {
        @case ('loading') {
          <p role="status">Đang tải dữ liệu lần đầu...</p>
        }
        @case ('error') {
          <p role="alert">{{ view.message }}</p>
        }
        @case ('ready') {
          @if (view.stale) {
            <p role="status">Đang hiển thị dữ liệu đã cũ.</p>
          }
          @if (view.refreshing) {
            <p role="status">Đang cập nhật...</p>
          }
          @if (view.warning) {
            <p role="alert">{{ view.warning }}</p>
          }
          <ul>
            @for (course of view.items; track course.id) {
              <li>{{ course.title }}</li>
            } @empty {
              <li>Danh sách hiện tại trống.</li>
            }
          </ul>
        }
      }
    }
  `
})
export class CachedCoursesComponent {
  private readonly cache = inject(CourseCacheService);
  private readonly refreshClick$ = new Subject<void>();
  readonly category = new FormControl('angular', { nonNullable: true });

  private readonly intent$ = merge(
    this.category.valueChanges.pipe(
      startWith(this.category.value),
      map((category): LoadIntent => ({ category, force: false }))
    ),
    this.refreshClick$.pipe(
      map((): LoadIntent => ({
        category: this.category.value, force: true
      }))
    )
  );

  readonly view$ = this.intent$.pipe(
    switchMap(({ category, force }) => {
      if (force) this.cache.invalidate(category);
      return this.loadView(category);
    }),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  refresh(): void {
    this.refreshClick$.next();
  }

  private loadView(category: string): Observable<CourseView> {
    return defer(() => {
      const snapshot = this.cache.snapshot(category);

      if (snapshot && !snapshot.stale) {
        return of<CourseView>({
          kind: 'ready',
          items: snapshot.items,
          stale: false,
          refreshing: false
        });
      }

      const initial: CourseView = snapshot
        ? {
            kind: 'ready',
            items: snapshot.items,
            stale: true,
            refreshing: true
          }
        : { kind: 'loading' };

      return concat(
        of<CourseView>(initial),
        this.cache.load(category).pipe(
          map((items): CourseView => ({
            kind: 'ready',
            items,
            stale: false,
            refreshing: false
          })),
          catchError(() => of<CourseView>(
            snapshot
              ? {
                  kind: 'ready',
                  items: snapshot.items,
                  stale: true,
                  refreshing: false,
                  warning: 'Cập nhật thất bại, đang dùng dữ liệu cũ.'
                }
              : {
                  kind: 'error',
                  message: 'Không tải được danh sách.'
                }
          ))
        )
      );
    });
  }
}
~~~

**Diễn tiến cụ thể:**

1. **Chưa có cache:** `snapshot() === null`; UI phát `loading`, sau đó phát `ready(fresh)` khi HTTP trả.
2. **Cache fresh, người đọc mới:** `loadView` trả `ready(fresh)` ngay, không gửi HTTP.
3. **Cache stale vì TTL:** UI phát `ready(stale, refreshing)` ngay và khởi chạy HTTP.
4. **Nhấn Làm mới khi cache còn fresh:** component gọi `invalidate`, khiến lượt tiếp theo xử lý như stale; không bị đường cache-first chặn.
5. **Đổi category khi HTTP đang chạy:** `switchMap` unsubscribe nhánh view cũ; request mới thuộc key mới, nên kết quả cũ không ghi đè **view** hiện hành.
6. **Mạng lỗi khi có snapshot cũ:** UI tiếp tục hiển thị dữ liệu cũ nhưng gắn cảnh báo; cache không bị ghi thành “dữ liệu rỗng mới”.
7. **Rời màn hình:** `AsyncPipe` unsubscribe; khi không có subscriber khác, `shareReplay(refCount:true)` có thể đóng HTTP và các listener của pipeline.

**Một giới hạn chủ đích:** khi TTL hết hạn nhưng không có emission mới từ input/nút, `view$` **không tự phát một event** để refresh. Có thể thêm `timer`/polling vào `intent$` nếu sản phẩm muốn cập nhật định kỳ; việc đó phải tính đến tab ẩn, offline, tần suất request và vòng đời feature.

### State lưu ở component hay service?

Ví dụ trên giữ một **snapshot cache** trong service và một **view state** ở component. Nếu nhiều component cần nhìn **cùng một trạng thái loading/error/stale đang cập nhật**, không chỉ cùng snapshot và request, nên đặt view state trong **feature facade/store dùng chung**. Không giả định hai component khác nhau, mỗi nơi tự tạo `view$`, luôn hiển thị cùng một cờ `refreshing`.

## 10. Dữ liệu stale và lỗi mạng không nên bị trộn với trạng thái HTTP

Có ba sự thật khác nhau:

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `data` | `[{id:1,title:'Signals'}]` | Nội dung snapshot đang hiển thị |
| `freshness` | `fresh` hoặc `stale` | Có đủ mới theo chính sách hay không |
| `requestStatus` | `idle/loading/error` | Lần kiểm tra mới nhất đang làm gì |

Không nên đặt tất cả vào một boolean `loading`. Một UI đang revalidate có thể đồng thời **có dữ liệu stale và đang loading**. Có thể mô hình bằng một kiểu object gồm các trường độc lập hoặc discriminated union như `CourseView` ở trên.

~~~mermaid
stateDiagram-v2
    [*] --> NoCache
    NoCache --> Loading: đọc lần đầu
    Loading --> Fresh: HTTP thành công
    Loading --> ErrorNoData: HTTP lỗi
    Fresh --> Stale: TTL hết hạn / invalidate
    Stale --> Revalidating: có trigger refresh
    Revalidating --> Fresh: HTTP mới thành công
    Revalidating --> Stale: HTTP lỗi, giữ snapshot
    ErrorNoData --> Loading: retry
~~~

Sơ đồ mô tả **logic dữ liệu**, không khẳng định TTL tự bắn sự kiện chuyển state. Để hiển thị sự chuyển đổi Fresh → Stale đúng tại thời điểm hết hạn khi UI đang mở, cần có trigger kiểm tra thời gian và phát view state mới.

## 11. Phòng chống race condition khi refresh liên tiếp

Một vấn đề phổ biến:

~~~text
t=0      Gửi request A (chậm).
t=100    Người dùng refresh → gửi request B.
t=200    B trả danh sách mới → ghi cache.
t=700    A trả danh sách cũ → nếu ghi bừa sẽ ghi đè B.
~~~

**Chỉ giữ kết quả của request còn quyền commit.** Trong `CourseCacheService`, mỗi request mang một `generation`; `invalidate` làm generation cũ mất hiệu lực. Đường `filter(() => generation === entry.generation)` đứng trước `tap` ngăn A ghi cache khi B đã trở thành lượt hiện hành.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Cache Service
    participant A as HTTP A
    participant B as HTTP B
    U->>C: load(key), gen = 1
    C->>A: subscribe A
    U->>C: refresh(key), invalidate gen = 2
    C->>B: load, gen = 3
    B-->>C: B thành công
    C->>C: gen 3 == current 3, ghi B
    A-->>C: A hoàn tất muộn
    C->>C: gen 1 != current 3, bỏ A
~~~

**Không chỉ so sánh query:** tình huống A → B → A có thể có cùng query ở hai lượt A, nhưng dữ liệu server đã thay đổi. So sánh request ID/generation tránh chấp nhận bản A cũ chỉ vì key trùng.

**Cũng kiểm tra đường lỗi:** nếu một request cũ thất bại sau khi request mới thành công, lỗi cũ không được làm UI chuyển về `error`. Trong component, `switchMap` giúp bỏ emission của nhánh cũ; trong cache service, `catchError` bỏ lỗi stale để chúng không phá luồng mới.

## 12. Signals và NgRx: ai sở hữu cache?

### Signals làm snapshot state đồng bộ

Nếu feature dùng Signals, một service có thể giữ `signal<CacheState>`, expose bằng `asReadonly()` và cập nhật bằng `set/update` **sau khi đã kiểm tra generation**. Ví dụ logic cốt lõi:

~~~typescript
import { Injectable, signal } from '@angular/core';

interface Item {
  readonly id: number;
  readonly name: string;
}

type State =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'ready'; items: readonly Item[]; stale: boolean }
  | { kind: 'error'; message: string };

@Injectable()
export class ItemFacade {
  private generation = 0;
  private readonly writableState = signal<State>({ kind: 'idle' });
  readonly state = this.writableState.asReadonly();

  beginRefresh(): number {
    const id = ++this.generation;
    this.writableState.set({ kind: 'loading' });
    return id;
  }

  commitSuccess(id: number, items: readonly Item[]): void {
    if (id !== this.generation) return;
    this.writableState.set({ kind: 'ready', items, stale: false });
  }

  invalidate(): void {
    ++this.generation;
    const previous = this.writableState();
    if (previous.kind === 'ready') {
      this.writableState.set({ ...previous, stale: true });
    }
  }
}
~~~

Đây là ví dụ **quyền ghi state**, chưa phải service cache đầy đủ: nó chưa có HTTP, không giữ timestamp và nếu bắt đầu refresh từ state ready thì chuyển sang loading, làm mất hiển thị stale trong thời gian chờ. Với yêu cầu SWR, nên dùng cấu trúc state giữ `items` và `refreshing` đồng thời như `CourseView`. Quan trọng là Signal không tự “biết” HTTP nào mới nhất; gate vẫn phải nằm trong các method cập nhật.

### NgRx Store và action có requestId

Với NgRx, reducer là điểm kiểm soát ghi chung, thuận tiện cho nhiều Effect hoặc nguồn sự kiện:

~~~typescript
import { createAction, createReducer, on, props } from '@ngrx/store';

export const refreshRequested = createAction(
  '[Courses] Refresh Requested',
  props<{ key: string; requestId: number }>()
);
export const refreshSucceeded = createAction(
  '[Courses] Refresh Succeeded',
  props<{
    key: string;
    requestId: number;
    items: readonly string[];
    fetchedAtMs: number;
  }>()
);

interface NgRxCacheState {
  readonly activeRequestId: number | null;
  readonly key: string;
  readonly items: readonly string[];
  readonly fetchedAtMs: number | null;
  readonly stale: boolean;
}

const initialState: NgRxCacheState = {
  activeRequestId: null,
  key: '',
  items: [],
  fetchedAtMs: null,
  stale: true
};

export const reducer = createReducer(
  initialState,
  on(refreshRequested, (state, { key, requestId }) => ({
    ...state,
    key,
    activeRequestId: requestId,
    stale: true
  })),
  on(refreshSucceeded, (state, action) => {
    if (action.requestId !== state.activeRequestId ||
        action.key !== state.key) return state;

    return {
      ...state,
      items: action.items,
      fetchedAtMs: action.fetchedAtMs,
      stale: false
    };
  })
);
~~~

Đoạn reducer chỉ minh họa **một khóa đang được xem**, chưa phải cache nhiều key. Khi cần cache nhiều danh mục, state thường dùng dictionary `entitiesByKey` và metadata riêng theo key. `requestId` nên được tạo tại nguồn ý định mới và đi theo request tới action success/error; timestamp nên được cấp từ một Clock/Effect phù hợp thay vì gọi `Date.now()` trực tiếp trong reducer.

NgRx Effect có thể dùng `switchMap` khi **chỉ kết quả mới nhất** được dùng, `concatMap` khi lệnh cần thực thi tuần tự, hoặc `exhaustMap` khi không muốn nhận lệnh lặp trong lúc đang bận. **Cache invalidation** là quyết định domain; không phải một hiệu ứng ngẫu nhiên của việc dispatch action.

## 13. Kiểm thử cache bằng đồng hồ giả

Không kiểm thử TTL bằng `await sleep(60_000)`. Inject một Clock thay thế và tiến thời gian theo ý muốn:

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { COURSE_CACHE_CLOCK } from './course-cache-clock';
import { CourseCacheService, Course } from './course-cache.service';

describe('CourseCacheService', () => {
  let nowMs = 10_000;
  let cache: CourseCacheService;
  let http: HttpTestingController;

  beforeEach(() => {
    nowMs = 10_000;
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: COURSE_CACHE_CLOCK,
          useValue: { now: () => nowMs }
        }
      ]
    });
    cache = TestBed.inject(CourseCacheService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('cache hit trước TTL và stale đúng tại ranh giới', () => {
    const firstSeen: (readonly Course[])[] = [];
    cache.load('angular').subscribe(items => firstSeen.push(items));
    const first = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('category') === 'angular'
    );
    first.flush([{ id: 1, title: 'Angular' }]);
    expect(firstSeen).toEqual([[{ id: 1, title: 'Angular' }]]);

    nowMs += 59_999;
    const cached: (readonly Course[])[] = [];
    cache.load('angular').subscribe(items => cached.push(items));
    http.expectNone(request =>
      request.url === '/api/courses' &&
      request.params.get('category') === 'angular'
    );
    expect(cached).toEqual([[{ id: 1, title: 'Angular' }]]);
    expect(cache.snapshot('angular')?.stale).toBeFalse();

    nowMs += 1; // Chạm đúng TTL 60_000 ms.
    expect(cache.snapshot('angular')?.stale).toBeTrue();

    cache.load('angular').subscribe();
    const second = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('category') === 'angular'
    );
    second.flush([{ id: 2, title: 'RxJS' }]);
    expect(cache.snapshot('angular')?.items).toEqual([
      { id: 2, title: 'RxJS' }
    ]);
  });

  it('hai subscriber đồng thời dùng chung một request', () => {
    const a: (readonly Course[])[] = [];
    const b: (readonly Course[])[] = [];

    cache.load('rxjs').subscribe(items => a.push(items));
    cache.load('rxjs').subscribe(items => b.push(items));

    const onlyRequest = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('category') === 'rxjs'
    );
    onlyRequest.flush([{ id: 7, title: 'Signals' }]);

    expect(a).toEqual([[{ id: 7, title: 'Signals' }]]);
    expect(b).toEqual(a);
  });
});
~~~

Các test dùng cùng instance service và đúng Clock giả, **không chờ một phút thật**. `HttpTestingController` xác nhận số request, còn `snapshot` cho biết freshness. Trong test TTL, `59_999` ms vẫn fresh; thêm `1` ms là stale.

### Hủy request cuối và chống response cũ ghi đè

Một bài test bổ sung có thể chủ động giữ request A mở, invalidate rồi tạo request B:

~~~typescript
it('invalidate làm kết quả A cũ mất quyền ghi', () => {
  const oldSeen: (readonly Course[])[] = [];
  const newSeen: (readonly Course[])[] = [];

  cache.load('angular').subscribe(items => oldSeen.push(items));
  const oldRequest = http.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('category') === 'angular'
  );

  cache.invalidate('angular');
  cache.load('angular').subscribe(items => newSeen.push(items));
  const newRequest = http.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('category') === 'angular'
  );

  // B về trước A.
  newRequest.flush([{ id: 2, title: 'B mới' }]);
  oldRequest.flush([{ id: 1, title: 'A cũ' }]);

  expect(newSeen).toEqual([[{ id: 2, title: 'B mới' }]]);
  expect(oldSeen).toEqual([]);
  expect(cache.snapshot('angular')?.items).toEqual([
    { id: 2, title: 'B mới' }
  ]);
});
~~~

Đoạn kiểm thử này thuộc cùng `describe` của ví dụ trước, dùng các biến `cache` và `http` đã chuẩn bị trong `beforeEach`. Nó cho thấy **có thể hủy quyền commit** ngay cả khi request cũ chưa hoàn tất.

Nếu đang kiểm thử **unsubscribe thực sự**, giữ `const subscription = cache.load(...).subscribe()`, gọi `subscription.unsubscribe()` rồi kiểm tra `TestRequest.cancelled`. Với `shareReplay(refCount:true)`, upstream chỉ bị unsubscribe khi **subscriber cuối cùng** của lượt request đó rời đi; một subscriber rời đi trong khi người khác còn xem sẽ không hủy request dùng chung.

### Test lỗi khi có stale snapshot

Kiểm thử thêm tình huống:

1. HTTP đầu trả dữ liệu A và cache ghi timestamp.
2. Clock tiến qua TTL; snapshot A trở thành stale.
3. Component bắt đầu refresh và phát `ready(A, stale=true, refreshing=true)`.
4. HTTP mới phát lỗi; UI chuyển `ready(A, stale=true, refreshing=false, warning=...)`.
5. Cache không được ghi `[]` và cũng không được cập nhật `fetchedAtMs` như một lần thành công.

Một test khác phải xác nhận **chưa từng có snapshot + HTTP lỗi** dẫn đến `kind:'error'`, chứ không hiển thị “Danh sách trống”. Đây là điểm test state chuyển đổi quan trọng không kém test HTTP thành công.

## 14. Một số lỗi thiết kế thường gặp

| Giả định sai | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| “`shareReplay(1)` tự biết TTL.” | Dữ liệu hết hạn nhưng vẫn replay mãi | Giữ `fetchedAtMs` và freshness policy riêng |
| “`windowTime` hết là HTTP tự tải lại.” | Có thể chỉ complete mà không có giá trị | Tạo lượt request mới khi cache stale |
| “`refCount:false` luôn tốt vì giữ cache.” | Timer/WebSocket có thể chạy khi không ai đọc | Xác định chủ sở hữu upstream, cân nhắc `refCount:true` |
| “Invalidate phải xóa mọi snapshot.” | Không còn khả năng SWR khi mạng chập chờn | Tách đánh dấu stale và xóa dữ liệu |
| “Refresh chỉ là trả lại cache cũ.” | Nút Làm mới không tạo request mới | Ép invalidation trước khi gọi load |
| “TTL tự phát sự kiện mỗi phút.” | UI mở lâu không đổi freshness | Thêm trigger timer nếu cần cập nhật đúng hạn |
| “Không có dữ liệu tức là mảng rỗng.” | Lỗi mạng bị giả thành kết quả trống hợp lệ | Phân biệt `null` chưa có và `[]` có dữ liệu trống |
| “Chỉ cần so sánh query của response.” | A → B → A nhận nhầm kết quả A cũ | So sánh request ID/generation |
| “Hủy view là dừng server.” | Server có thể vẫn xử lý request | Hiểu unsubscribe client và side effect server |
| “Cache key chỉ cần route.” | Trộn trang, bộ lọc, user hoặc tenant | Key đầy đủ và cô lập dữ liệu riêng tư |
| “Cache TTL sẽ tự thu hồi RAM.” | Map tăng không giới hạn | Thêm LRU/giới hạn key/cleanup |
| “Error khi refresh thì phải xóa dữ liệu đang hiển thị.” | UX tệ, mất khả năng offline | Giữ stale với cảnh báo khi chính sách cho phép |
| “NgRx reducer có thể gọi Date.now để tính TTL.” | Khó test và giảm tính thuần | Cấp timestamp từ Clock/Effect hoặc selector |

## 15. Quy trình thiết kế một cache trong Angular

Hãy trả lời lần lượt:

1. **Nội dung gì đang cache?** Snapshot của danh sách, chi tiết khóa học, option filter hay chỉ một event?
2. **Khóa cache là gì?** Những tham số nào làm thay đổi kết quả; dữ liệu có cần phân vùng theo người dùng/tenant không?
3. **Độ mới nghĩa là gì?** TTL tính từ nhận dữ liệu hay từ server; có điều kiện invalidation ngay lập tức không?
4. **Khi stale, UI làm gì?** Chờ mạng, hiển thị stale có cảnh báo hay cấm sử dụng dữ liệu cũ?
5. **Ai sở hữu cache?** Component, service theo feature, root service hay NgRx Store? Vòng đời đó có phù hợp không?
6. **Ai sở hữu request đang chạy?** Có dùng chung `inFlight$`, `shareReplay` và `refCount` đúng mục đích không?
7. **Khi refresh liên tiếp, ai được quyền ghi?** Có `switchMap` ở viewer và generation gate tại cache/reducer không?
8. **Khi lỗi, có giữ snapshot?** Phân biệt error của refresh với trạng thái dữ liệu đang hiển thị.
9. **Khi đăng xuất/đổi ngữ cảnh, cache ra sao?** Cần xóa và vô hiệu hóa yêu cầu cũ, không rò dữ liệu nhạy cảm.
10. **Đã kiểm thử những gì?** Hai subscriber, boundary TTL, invalidate trước TTL, B về trước A, lỗi với/không có stale, teardown.

## 16. Bài tập thực hành: cache danh sách khóa học theo category

**Tình huống:** trang quản lý khóa học của một trung tâm dùng Angular và RxJS. API `GET /api/courses?category=...` trả mảng khóa học. Hệ thống quy định:

- TTL cache theo mỗi category là **90 giây**, tính từ lúc nhận phản hồi thành công.
- Hai component đồng thời đọc cùng category phải dùng **một** request đang chạy.
- Nếu cache còn fresh, hiển thị ngay mà **không** gửi HTTP.
- Nếu đã stale, hiển thị snapshot cũ có nhãn “Đang làm mới” và bắt đầu một request mới.
- Nhấn **Làm mới** phải ép revalidate cả khi chưa hết TTL.
- Sau khi sửa/xóa khóa học thành công, cache của category bị ảnh hưởng mất hiệu lực ngay.
- Lỗi mạng trong lúc refresh không được biến một danh sách cũ thành danh sách trống.
- Người dùng có thể đổi category nhanh; kết quả của category trước không được ghi đè màn hình hiện tại.

### Yêu cầu

1. Xây kiểu `CacheEntry` tách `data`, `fetchedAtMs`, `invalidated`, `inFlight$` và `generation`.
2. Định nghĩa freshness rõ tại ranh giới 89.999 ms và 90.000 ms.
3. Mô tả các trạng thái UI khi chưa có cache, còn fresh, đang SWR và refresh thất bại.
4. Thiết kế `invalidate(category)` và `refresh(category)`: giải thích vì sao đây là hai thao tác khác nhau.
5. Vẽ sequence diagram cho hai request A và B về ngược thứ tự và vị trí gate chống ghi đè.
6. Viết kiểm thử `HttpTestingController` cho hai subscriber cùng category, TTL, lỗi có stale và request cũ về muộn.
7. Đề xuất cách làm khi người dùng đăng xuất hoặc đổi tenant để không tái dùng dữ liệu trái ngữ cảnh.

### Gợi ý tự đối chiếu

**Điểm kiểm tra TTL:**

~~~typescript
function freshAt(
  fetchedAtMs: number,
  nowMs: number,
  invalidated: boolean
): boolean {
  const ageMs = nowMs - fetchedAtMs;
  return !invalidated && ageMs >= 0 && ageMs < 90_000;
}

freshAt(0, 89_999, false); // true
freshAt(0, 90_000, false); // false
freshAt(0, 10_000, true); // false
~~~

**Quy trình hợp lệ:**

~~~mermaid
flowchart TD
    ASK["Cần category X"] --> SNAP{"Có snapshot?"}
    SNAP -->|Không| FETCH["load X"]
    SNAP -->|Có| FRESH{"Fresh?"}
    FRESH -->|Có| SHOW["Hiển thị cache X"]
    FRESH -->|Không| SWR["Hiển thị stale X + loading"]
    SWR --> FETCH
    FETCH --> SHARE["Dùng chung inFlight theo key"]
    SHARE --> HTTP["HTTP response"]
    HTTP --> GUARD{"generation hiện hành?"}
    GUARD -->|Có| SAVE["Commit cache và trả fresh"]
    GUARD -->|Không| IGNORE["Bỏ kết quả cũ"]
~~~

Khi hai component cùng subscribe, cả hai phải nhận kết quả từ **cùng Observable in-flight**. Khi người dùng chuyển từ category X sang Y, `switchMap` của view ngừng quan sát X và chuyển sang Y. Khi có invalidation, `generation` của X tăng; response X cũ mất quyền cập nhật cache dù tác vụ nền có thể vẫn chạy. Trong cả hai trường hợp, đừng quên dọn subscription khi màn hình bị hủy.

## Tổng kết

**Sharing** giải quyết số producer phục vụ nhiều subscriber; **caching** lưu snapshot để dùng lại; **TTL** định nghĩa khi nào một snapshot stale; **invalidation** chủ động làm mất hiệu lực; **refresh** thực hiện lượt tải mới. `shareReplay` hỗ trợ chia sẻ emission nhưng không tự quyết định chính sách thời gian, key hay quyền ghi. Trong Angular, một cache đáng tin cậy cần **key đúng ngữ cảnh, Clock có thể kiểm thử, trạng thái fresh/stale minh bạch, in-flight sharing, generation guard và cleanup subscription**. Khi kết hợp những phần này với Signals, RxJS hoặc NgRx, giao diện có thể nhanh nhờ dữ liệu cũ nhưng không âm thầm trình bày kết quả stale như dữ liệu mới nhất.
