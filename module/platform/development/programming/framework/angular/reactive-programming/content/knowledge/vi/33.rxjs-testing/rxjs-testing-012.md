# Viết test theo hợp đồng hành vi thay vì sao chép chuỗi operator

Một màn hình Angular tìm kiếm khóa học theo từ khóa. Người dùng gõ `angular`, rồi nhanh chóng đổi thành `rxjs`. API của `angular` có thể trả kết quả sau API của `rxjs`; người dùng cũng có thể xóa từ khóa, bấm **Thử lại**, rời trang hoặc gặp HTTP 503. Chúng ta cần chứng minh rằng giao diện hiển thị **kết quả tương ứng với yêu cầu hợp lệ mới nhất**, báo lỗi đúng, không giữ spinner vô hạn và hủy các subscription không còn cần thiết.

Có hai cách nghĩ về kiểm thử. Cách thứ nhất đọc source và cố xác nhận trong `pipe(...)` có đúng chuỗi `map → debounceTime → distinctUntilChanged → switchMap → catchError`. Cách thứ hai mô tả điều người dùng và các thành phần khác **được quyền kỳ vọng**: sau query B, kết quả A không ghi đè B; khi 503 xảy ra, UI báo lỗi nhưng lần tìm kiếm tiếp theo vẫn hoạt động; khi component bị hủy, HTTP pending không còn subscription từ component đó. **Cách thứ hai là kiểm thử theo hợp đồng hành vi** (*behavioral contract testing*).

Bài thuộc chương **Kiểm thử RxJS** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING** — tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Bài dùng RxJS `TestScheduler`, marble tests, Angular `HttpTestingController` và ví dụ NgRx/Signals để biến các yêu cầu đó thành test có khả năng phát hiện regression.

**Phạm vi:** ví dụ minh họa sử dụng TypeScript, RxJS 7+, Angular standalone và NgRx hiện đại. Các endpoint `/api/courses` và dữ liệu Course là giả định học tập. Marble diagrams mô tả **thời điểm tương đối trong virtual time**, không phải SLA mạng thật. Kiểm thử client không thay thế kiểm thử quyền truy cập hoặc transaction của backend.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa hợp đồng của Observable bằng **emissions**, thứ tự, thời điểm, `error`, `complete` và **subscription/teardown**, thay vì liệt kê operators phải có.
2. Phân biệt test mang tính **implementation-coupled** (mong manh khi refactor) với test hành vi bền vững và có sức phát hiện lỗi.
3. Viết bảng **Given–When–Then** cho latest-wins search, query rỗng, HTTP 200 `[]`, lỗi/retry, hủy và vòng đời component.
4. Dùng `TestScheduler.run`, `hot`, `cold`, `expectObservable` và `expectSubscriptions` để kiểm thời gian ảo mà không dùng `setTimeout` thật.
5. Hiểu giới hạn của marble test: emission đúng **chưa** chứng minh HTTP cũ đã bị hủy, hoặc backend đã dừng xử lý request.
6. Viết hàm RxJS thuần tách khỏi Angular để test nhanh, sau đó test tích hợp `HttpClient`/NgRx Effects và `toSignal` theo ranh giới phù hợp.
7. Thiết kế test cho **empty/error/never**, retry, cancellation, debounce và loading state mà không phụ thuộc cấu trúc nội bộ của `pipe`.
8. Kiểm tra tính bất biến của hành vi qua refactor: thay operator hoặc tách hàm nhưng **test vẫn pass khi contract được giữ**.
9. Tránh test giả: chỉ assert `isLoading===false`, chỉ đếm spy operator hoặc dùng `http.verify({ignoreCancelled:true})` mà không assert cancellation.

## 2. Hợp đồng hành vi của một luồng reactive là gì?

Một Observable có ba loại notification đến observer: **next(value)**, **error(reason)** và **complete()**. `error` hoặc `complete` là notification cuối của một subscription; sau đó subscription ấy không tiếp tục phát `next`. Còn **unsubscribe** là hành động của consumer/teardown, thường **không** tạo `complete` đến observer.

### 2.1. Hợp đồng rộng hơn danh sách kết quả

Giả sử một luồng trả state của màn hình tìm kiếm:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
}

type SearchState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'ready';
      readonly query: string;
      readonly courses: ReadonlyArray<Course>;
    }
  | { readonly kind: 'empty'; readonly query: string }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
    };
```

Với input `search('angular')`, hợp đồng có thể gồm:

| Chiều quan sát | Điều cần kiểm | Không suy ra được chỉ từ kết quả cuối |
| --- | --- | --- |
| **Value** | `loading('angular')` rồi `ready('angular',courses)` | Spinner có hiển thị đúng thời điểm không |
| **Order** | Query B được chọn sau A thì kết quả A không thể thay B | Subscription A đã dừng hay chưa |
| **Timing** | Có debounce đúng policy trước khi gửi GET | Việc chờ có dùng `debounceTime` hay operator khác |
| **Error** | HTTP 503 thành `error` có message an toàn | Outer stream còn nghe input mới hay không |
| **Completion** | Response GET hoàn tất nhưng stream query vẫn nhận input | Source nào được complete; có bị complete nhầm không |
| **Cancellation** | GET A không còn subscription sau khi B bắt đầu | Server có hủy xử lý GET A không |
| **Lifecycle** | Destroy component giải phóng subscription của component | Root service và cache toàn app có bị destroy không |
| **State identity** | `courses` hiển thị thuộc đúng `query` và user/tenant | Đã kiểm quyền backend hay chưa |

Một test tốt chọn **mức quan sát vừa đủ để bảo vệ yêu cầu**. Ví dụ nếu contract nói “GET A phải được unsubscribe khi B đến”, assert kết quả cuối là B **chưa đủ**; phải kiểm teardown/subscription hoặc request `cancelled`.

### 2.2. Phân biệt state contract và event contract

**State contract:** người dùng quan tâm trạng thái hiện tại của màn hình, ví dụ `loading/ready/empty/error`. Các giá trị state cũ có thể bị thay, và selector/computed có thể lấy snapshot cuối.

**Event contract:** mỗi thao tác phải được xử lý theo quy tắc, ví dụ “mỗi click Thanh toán hợp lệ chỉ tạo một transaction”. Không thể dùng một Signal giữ giá trị boolean để đại diện đầy đủ cho mọi click; hai click có thể cùng payload mà vẫn là hai sự kiện độc lập.

Với cùng input `'angular'`, **typing stream** có thể loại emission trùng; nhưng **nút Retry** phải tạo request mới kể cả khi query không đổi. Test theo hành vi giúp phát hiện sự khác nhau này mà không ép implementation phải đặt `distinctUntilChanged` ở vị trí cố định.

### 2.3. Hợp đồng phải phân biệt “không có giá trị” với “giá trị rỗng”

```text
HTTP 200 trả []:
  next([])
  complete()

Một Observable EMPTY:
  complete()               // KHÔNG có next([])

Một Observable NEVER:
  không next/error/complete

HTTP lỗi:
  error(HttpErrorResponse)
```

Bốn trường hợp yêu cầu test khác nhau. Nếu adapter chỉ xử lý `next/error`, một nguồn `EMPTY` có thể khiến UI kẹt ở loading; `NEVER` cần timeout, Cancel hoặc teardown. Test chỉ dùng happy-path `[course]` thường không phát hiện các lỗi này.

## 3. Test sao chép operator là một anti-pattern ra sao?

### 3.1. Test bám implementation thay vì hành vi

Ví dụ *không nên làm*:

```ts
// Pseudo-test mong manh: introspection cách cài đặt.
expect(sourceText).toContain('switchMap(');
expect(sourceText).toContain('catchError(');
expect(sourceText.indexOf('debounceTime('))
  .toBeLessThan(sourceText.indexOf('switchMap('));
```

Nó có thể pass dù:

- `switchMap` đang bọc **sai** Observable hoặc HTTP không dùng luồng đó.
- `catchError` nằm ngoài stream dài hạn và khiến stream chết sau lỗi đầu.
- `debounceTime` không dùng đúng scheduler hoặc chặn Retry.
- Không có `takeUntil`, component destroy nhưng HTTP vẫn chạy.

Ngược lại, một implementation khác dùng `AbortController` + request token hoặc cấu trúc service khác **có thể giữ nguyên contract** nhưng fail test chỉ vì source không chứa `switchMap(`.

### 3.2. Test chỉ assert kết quả cuối cũng chưa đủ

```ts
// Kiểm chưa đủ cho yêu cầu latest-wins:
expect(vm.items.map(item => item.id)).toEqual(['R-1']);
```

Test này không chứng minh GET A đã bị unsubscribe, không kiểm `loading` trong lúc B pending, không kiểm lỗi sau đó có phục hồi và không kiểm HTTP thực tế có duplicate subscriptions.

**Không phải mọi test cần kiểm mọi thứ.** Thay vì một “mega-test” cố bao quát toàn ứng dụng, chia theo các ranh giới: pure RxJS timeline; HTTP cancellation; reducer acceptance; component lifecycle. Mỗi test có một mô tả hành vi cụ thể và một tập assertions đủ để phân biệt implementation đúng/sai.

### 3.3. Test có ích sau refactor

Hợp đồng “chỉ kết quả của query mới nhất xuất hiện” có thể được hiện thực bằng:

- `switchMap` trên một stream HTTP cold Observable.
- Service quản lý `AbortController` và token generation.
- Facade với request registry/caching có chính sách latest-wins.

Nếu thay thiết kế và giữ đúng contract, **test ở mức hành vi nên tiếp tục pass**. Những test chi tiết về teardown có thể thay harness (RxJS subscription vs AbortSignal), nhưng yêu cầu “tác vụ cũ không còn tiêu tài nguyên khi hỗ trợ cancellation” vẫn được bảo vệ.

## 4. Viết bảng hợp đồng trước khi viết code

Ví dụ hệ thống “tìm khóa học” dùng HTTP GET `/api/courses?q=...`.

| Mã | Given | When | Then quan sát được |
| --- | --- | --- | --- |
| **S1** | Query rỗng | Người dùng gửi `'   '` | `idle`, không phát GET |
| **S2** | Chưa có request | Gửi `'angular'` | `loading(angular)`, một GET đúng query |
| **S3** | GET `angular` trả 200 có 1 item | Response tới | `ready(angular,[item])` |
| **S4** | GET `angular` trả 200 `[]` | Response tới | `empty(angular)`, không phải lỗi |
| **S5** | GET A pending | Gửi query B | A unsubscribe; `loading(B)` rồi chỉ B được commit |
| **S6** | GET A lỗi 503 | Sau đó gửi B | `error(A)` rồi `loading(B)/ready(B)`; outer stream sống |
| **S7** | Gửi cùng query bằng nút Retry | Sau một lỗi | Có GET mới, không bị typing dedupe chặn |
| **S8** | Source query có debounce policy | Gõ nhanh A→B | Chỉ query đã ổn định phát GET |
| **S9** | Có GET đang chờ | Component bị destroy | HTTP subscription thuộc component bị hủy |
| **S10** | User A/tenant T1 đang chờ GET | Logout/chuyển tenant | Không hiển thị dữ liệu A cho B, request cũ bị hủy/guard |
| **S11** | HTTP source complete không có next | Request kết thúc | Không giữ spinner mãi; map theo contract |
| **S12** | Nguồn không bao giờ emit | Timeout/Cancel/destroy | Có policy kết thúc chờ, không leak |

Đây là một **bảng giả định và acceptance criteria**, không phải quy tắc RxJS mặc định. Ví dụ S8 nói “có debounce policy”: nếu UX muốn phản hồi ngay từng phím, test không nên tự ép 300 ms. Nếu kết quả A được giữ có nhãn *stale-while-revalidate*, S5 phải viết rõ cách hiển thị dữ liệu cũ thay vì mặc định cấm mọi stale data.

### 4.1. Cấu trúc Given–When–Then có thể kiểm được

```text
GIVEN
  - input sequence/initial state
  - quyền và phạm vi lifetime
  - backend response/latency/error
WHEN
  - command / time advance / component destroy
THEN
  - output values/notifications và thứ tự
  - số subscriptions / cancellation
  - trạng thái cuối và khả năng nhận command tiếp
  - không có side effect ngoài kỳ vọng
```

Đừng viết “When gọi `switchMap`, Then có `switchMap`”. Hãy viết “When query B xuất hiện trước khi GET A hoàn tất, Then A không còn subscription và chỉ B cập nhật kết quả”. Test này sẽ phát hiện `mergeMap` sai nhưng cho phép bất kỳ implementation nào đáp ứng cùng hợp đồng.

## 5. Tách lõi RxJS thuần để kiểm hành vi

Một thiết kế dễ kiểm thử đưa phần **chuyển input → trạng thái** vào hàm thuần nhận một Observable input và một hàm truy vấn được truyền từ ngoài. Hàm không cần `TestBed`, không biết Router/DOM/HttpClient và không chạm `Date.now()`.

### 5.1. Model dùng chung

Tệp `course.model.ts`:

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
}

export type SearchState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'ready';
      readonly query: string;
      readonly courses: ReadonlyArray<Course>;
    }
  | { readonly kind: 'empty'; readonly query: string }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
    };
```

Không viết một writable `isLoading` riêng nếu đã có `SearchState.kind` và UI chỉ cần `state.kind==='loading'`. Với app có yêu cầu giữ kết quả cũ trong khi refetch, bổ sung nhánh `refreshing` cùng field `previousQuery`; không âm thầm gắn data A vào query B.

### 5.2. Hàm tạo stream có injection seam và scheduler

Tệp `course-search.stream.ts`:

```ts
import {
  Observable, SchedulerLike, asyncScheduler,
  catchError, defer, map, of, startWith,
  switchMap, throwIfEmpty, timeout
} from 'rxjs';
import type { Course, SearchState } from './course.model';

export type FindCourses = (
  query: string
) => Observable<ReadonlyArray<Course>>;

export interface SearchOptions {
  readonly responseTimeoutMs?: number;
  readonly scheduler?: SchedulerLike;
}

export function searchStates(
  queries$: Observable<string>,
  findCourses: FindCourses,
  options: SearchOptions = {}
): Observable<SearchState> {
  const scheduler = options.scheduler ?? asyncScheduler;
  const responseTimeoutMs = options.responseTimeoutMs ?? 10_000;

  return queries$.pipe(
    map(input => input.trim()),

    switchMap(query => {
      if (query.length === 0) {
        return of<SearchState>({ kind: 'idle' });
      }

      return defer(() => findCourses(query)).pipe(
        // Hạn chế nguồn không phát/không kết thúc.
        timeout({ first: responseTimeoutMs, scheduler }),

        // Complete mà không next là lỗi hợp đồng của API adapter.
        throwIfEmpty(
          () => new Error('API completed without a result')
        ),

        map((courses): SearchState =>
          courses.length === 0
            ? { kind: 'empty', query }
            : { kind: 'ready', query, courses }
        ),

        // Catch LỖI inner, không kết thúc stream query dài hạn.
        catchError(() => of<SearchState>({
          kind: 'error',
          query,
          message: 'Không tải được khóa học.'
        })),

        // Loading phát ngay khi request inner được subscribe.
        startWith({ kind: 'loading', query } as SearchState)
      );
    })
  );
}
```

Hợp đồng của hàm này:

- Query rỗng hoặc chỉ có khoảng trắng → phát `idle`, **không** gọi `findCourses`.
- Query hợp lệ → phát `loading(query)` trước giá trị/lỗi của chính GET ấy.
- Mảng có phần tử → `ready`; mảng rỗng `[]` → `empty`.
- HTTP error hoặc nguồn complete không phát → `error` với message an toàn; **luồng query bên ngoài còn hoạt động**.
- Nguồn không phát trong thời gian `responseTimeoutMs` → `error`; không treo vô hạn.
- Query mới tới → subscription inner cũ được unsubscribe; việc gọi HTTP không được trùng vì chỉ có một owner của `searchStates`.
- Retry bằng cách emit lại **cùng chuỗi query** vẫn tạo lệnh mới: **không có `distinctUntilChanged` ở lớp command này**.

Ở đây `switchMap` là **một lựa chọn implementation** đáp ứng hợp đồng latest-wins. Test phía dưới tập trung vào những gì consumer quan sát được. Nếu thay bằng cách cài đặt khác nhưng vẫn giữ loading/result/error/cancel/timeout và request policy, test phù hợp vẫn nên pass.

### 5.3. Tại sao dùng `defer`?

`defer(() => findCourses(query))` gọi factory ở thời điểm subscribe inner. Nếu một adapter tự **ném lỗi đồng bộ** trước khi trả Observable, `defer` biến lỗi đó thành Observable error cho `catchError` xử lý. Nó không tự tạo khả năng hủy cho một Promise không hợp tác.

`HttpClient.get` Angular thường là **cold Observable**: có subscription mới mới kích hoạt request. Vì thế bạn có thể đưa một hàm `findCourses` giả trả `cold(...)` vào unit test, hoặc hàm dùng `HttpClient` vào integration test. Nhưng **nếu có hai subscriber riêng vào cùng cold search pipeline**, có thể tạo hai HTTP requests; đó là một hợp đồng chia sẻ subscription khác cần thiết kế riêng.

### 5.4. Không đồng nhất input typing và input command

Hàm `searchStates` không debounce/dedupe ở nguồn chung, để **Retry cùng query** có thể hoạt động. Component có thể xây riêng nguồn typing:

```ts
import {
  Observable, SchedulerLike,
  debounceTime, distinctUntilChanged, map
} from 'rxjs';

export function stableTypedQueries(
  valueChanges$: Observable<string>,
  waitMs: number,
  scheduler?: SchedulerLike
): Observable<string> {
  return valueChanges$.pipe(
    map(value => value.trim()),
    debounceTime(waitMs, scheduler),
    distinctUntilChanged()
  );
}
```

Trong ứng dụng, input từ `FormControl.valueChanges` có thể qua `stableTypedQueries(...,300)`. Nút Retry phát command qua một nguồn **không bị distinct lọc**. Test sẽ kiểm hai hành vi độc lập, thay vì đòi tìm đúng chuỗi operators trong source.

**Điểm ranh giới:** `debounceTime(300)` nghĩa là request A đang chạy có thể tiếp tục đến khi typing B ổn định và được phát vào `searchStates`. Nếu yêu cầu UX “ngay ký tự đầu tiên của B đã phải hủy A”, cần intent cancellation stream ở nguồn typing, đồng thời debounce GET B; phải viết riêng contract và test cho khoảng chờ.

## 6. Sử dụng `TestScheduler.run` đúng cách

### 6.1. Virtual time thay cho `sleep(300)`

`TestScheduler` chạy test RxJS theo **thời gian ảo**. Thay vì đợi đồng hồ thật, test mô tả khi nào input xuất hiện, khi nào cold HTTP phản hồi và khi nào subscription bắt đầu/kết thúc.

```ts
import { TestScheduler } from 'rxjs/testing';

describe('searchStates behavior', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('một test marble có đầu vào và đầu ra', () => {
    scheduler.run(({ hot, cold, expectObservable }) => {
      // Điền nguồn, expected trace và assertion thực tế.
    });
  });
});
```

`TestScheduler.run` cung cấp các helper như `hot`, `cold`, `expectObservable`, `expectSubscriptions`, `flush` và `time`. Trong run mode, **mỗi ký tự `-` thường đại diện một frame virtual time** (theo đơn vị 1 ms trong parser), nhưng khi dùng time progression như `300ms` hoặc grouping `(ab)` phải tính theo cú pháp cụ thể. Đừng coi marble là thời gian HTTP thực hoặc khẳng định mọi runtime dùng cùng frame-time factor ngoài run mode.

### 6.2. Đọc marble như một hợp đồng đầu vào/đầu ra

| Ký hiệu | Ý nghĩa | Điều dễ nhầm |
| --- | --- | --- |
| `-` | Một frame không có notification | Không phải “đợi 1 giây” |
| `a`, `b` | Giá trị `next` được map qua object | Chữ cái chỉ là nhãn, không phải operator |
| `\|` | `complete` | Unsubscribe không nhất thiết tạo complete |
| `#` | `error` | Không phải `next(new Error())` |
| `(ab)` | Hai notifications trong cùng frame | Group chiếm vị trí cú pháp; cần tính frame đúng |
| `^` | Thời điểm **subscribe** trong subscription marble | Không dùng nó như output value |
| `!` | Thời điểm **unsubscribe** trong subscription marble | Không chứng minh server đã dừng |
| `100ms` | Tiến thời gian 100 ms trong run mode | Không trộn bừa ký hiệu thời gian/cú pháp nhóm |

`hot` là nguồn phát theo một timeline **không phụ thuộc vào từng subscription** (ví dụ click/query event đã diễn ra). `cold` mô tả luồng bắt đầu timeline **khi được subscribe** (ví dụ HTTP cold Observable được tạo cho từng query). Một cold HTTP được subscribe ở frame 5 với `--x|` sẽ phát `x` ở frame 7 và complete ở frame 8.

### 6.3. Cần test cả trace lẫn subscriptions

`expectObservable` kiểm output `next/error/complete` trong một cửa sổ. `expectSubscriptions` kiểm **khoảng sống thực tế** của nguồn `cold`.

Ví dụ contract “A bị hủy khi B tới” nên bao gồm cả:

```text
Query:    -a---b---------|
HTTP A:   -^---!          (subscribe 1, unsubscribe 5)
HTTP B:   -----^--!       (subscribe 5, complete 8)
Output:   -l---m-r-------|
          l = loading A
          m = loading B
          r = ready B
```

Nếu chỉ test output `ready B`, một implementation dùng `mergeMap` có thể tình cờ pass khi A lỗi muộn, bị filter ở downstream hoặc không được assert đến. Kiểm subscription trực tiếp biến “A thực sự dừng” thành điều kiện rõ ràng.

### 6.4. Cẩn trọng với “too exact” marbles

Marble test **có thể** trở thành test implementation-coupled nếu bạn khóa **từng frame không được nghiệp vụ yêu cầu**. Hãy phân biệt:

- **Yêu cầu timing thật:** debounce 300 ms, timeout 10 giây, không emit trước khi response, hủy khi B đến; kiểm thời điểm hoặc khoảng cho phép là hợp lý.
- **Chi tiết không quan trọng:** internal microtask/notification phụ không được UI sử dụng; đừng bắt cả cấu trúc nội bộ phải giống snapshot đầu tiên.
- **Tính đúng theo thứ tự:** ready B không được bị ready A ghi đè; nên dùng marble/HTTP test có latency đảo thứ tự để bắt lỗi.

Tách test pure marble chặt chẽ cho **contract thời gian** và test tích hợp quan sát UI/HTTP ở mức ít phụ thuộc frame sẽ giúp suite vẫn bền sau refactor.

## 7. Marble tests theo hành vi: latest-wins, lỗi và retry

Các test sau đặt trong `course-search.stream.spec.ts`. Mục tiêu là kiểm **hợp đồng từ bảng S1–S8**. Chúng không đọc source để đếm `switchMap`, không spy vào `map`/`catchError` và không khẳng định HTTP thật đã được gửi (đó là việc của integration tests).

### 7.1. Setup chung

```ts
import { TestScheduler } from 'rxjs/testing';
import { EMPTY } from 'rxjs';
import {
  searchStates, stableTypedQueries
} from './course-search.stream';
import type { Course, SearchState } from './course.model';

const angularCourse: Course = {
  id: 'C-101',
  title: 'Angular'
};

const rxjsCourse: Course = {
  id: 'C-202',
  title: 'RxJS'
};

describe('searchStates behavior contract', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  // Các it ở những tiểu mục bên dưới nằm trong describe này.
});
```

Trong từng test, `hot` mô phỏng các query command còn `cold` mô phỏng API lookup được **subscribe khi query đến**. Việc truyền `{scheduler}` vào `searchStates` giúp các timer của timeout cũng chạy theo cùng virtual time.

### 7.2. S5: GET A đang chờ, query B đến, A phải unsubscribe

```ts
it('latest-wins: hủy lookup A và chỉ phát ready của B', () => {
  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const requestA = cold('--------x|', {
      x: [angularCourse]
    });
    const requestB = cold('--y|', {
      y: [rxjsCourse]
    });

    const commands = hot('-a---b---------|', {
      a: 'angular',
      b: 'rxjs'
    });

    const states = searchStates(
      commands,
      query => query === 'angular' ? requestA : requestB,
      { scheduler }
    );

    expectObservable(states).toBe('-l---m-r-------|', {
      l: { kind: 'loading', query: 'angular' },
      m: { kind: 'loading', query: 'rxjs' },
      r: {
        kind: 'ready',
        query: 'rxjs',
        courses: [rxjsCourse]
      }
    });

    // A subscribe tại frame 1, bị hủy lúc B đến frame 5.
    expectSubscriptions(requestA.subscriptions).toBe('-^---!');
    // B subscribe frame 5, phát y frame 7, complete frame 8.
    expectSubscriptions(requestB.subscriptions).toBe('-----^--!');
  });
});
```

**Ý nghĩa:** A không chỉ “không được hiển thị”, mà **subscription A bị hủy trước khi dữ liệu A phát**. Nếu đổi `switchMap` thành `mergeMap`, A vẫn có thể phát `ready(angular)` muộn và `expectSubscriptions` sẽ khác; test phát hiện regression hành vi. Nếu đổi implementation sang một cơ chế latest-wins khác nhưng teardown tương đương ở boundary này, test vẫn có thể pass.

**Không được suy luận quá mức:** subscription bị unsubscribe không chứng minh HTTP server đã dừng xử lý, và marble test không xác minh endpoint/path hay browser/network stack thực.

### 7.3. S3–S4: success có dữ liệu và success rỗng

```ts
it('HTTP 200 có item tạo ready, HTTP 200 [] tạo empty', () => {
  scheduler.run(({ hot, cold, expectObservable }) => {
    const commands = hot('-a-----b-----|', {
      a: 'angular',
      b: 'no-results'
    });

    const states = searchStates(
      commands,
      query => query === 'angular'
        ? cold('--x|', { x: [angularCourse] })
        : cold('--z|', { z: [] }),
      { scheduler }
    );

    expectObservable(states).toBe('-l-r---m-e---|', {
      l: { kind: 'loading', query: 'angular' },
      r: {
        kind: 'ready',
        query: 'angular',
        courses: [angularCourse]
      },
      m: { kind: 'loading', query: 'no-results' },
      e: { kind: 'empty', query: 'no-results' }
    });
  });
});
```

Đầu ra phản ánh contract UI: `[]` là một **next mang mảng rỗng** và trở thành `empty`, không phải `error`; input `no-results` vẫn có loading trước khi response.

### 7.4. S1: query whitespace không gọi service

```ts
it('query chỉ có khoảng trắng không gọi API', () => {
  const lookup = jasmine.createSpy('lookup').and.returnValue(EMPTY);

  scheduler.run(({ hot, expectObservable }) => {
    const commands = hot('-a----|', {
      a: '    '
    });
    const states = searchStates(commands, lookup, {
      scheduler
    });

    expectObservable(states).toBe('-i----|', {
      i: { kind: 'idle' }
    });
  });

  expect(lookup).not.toHaveBeenCalled();
});
```

Không chỉ test `items===[]`: một implementation sai có thể gọi API với query rỗng rồi vẫn render danh sách rỗng. **Không gửi GET** là một phần rõ ràng của contract và phải được assert tại seam `lookup` hoặc qua `HttpTestingController.expectNone`.

### 7.5. S6: error của request A không kết thúc khả năng nhận query B

```ts
it('sau lỗi network của A vẫn xử lý B', () => {
  scheduler.run(({ hot, cold, expectObservable }) => {
    const commands = hot('-a-----b-------|', {
      a: 'angular',
      b: 'rxjs'
    });

    const states = searchStates(
      commands,
      query => query === 'angular'
        ? cold('--#', {}, new Error('offline'))
        : cold('--x|', { x: [rxjsCourse] }),
      { scheduler }
    );

    expectObservable(states).toBe('-l-e---m-r-----|', {
      l: { kind: 'loading', query: 'angular' },
      e: {
        kind: 'error',
        query: 'angular',
        message: 'Không tải được khóa học.'
      },
      m: { kind: 'loading', query: 'rxjs' },
      r: {
        kind: 'ready',
        query: 'rxjs',
        courses: [rxjsCourse]
      }
    });
  });
});
```

Nếu `catchError` bị đặt ở một vị trí làm **source command hoàn tất sau lỗi đầu**, test sẽ không thấy `loading/ready` cho B. Test kiểm khả năng phục hồi, không đòi catch phải có một vị trí textual cụ thể.

### 7.6. S7: Retry cùng query tạo một subscription mới

```ts
it('hai command cùng query vẫn cho phép retry', () => {
  const requested: string[] = [];

  scheduler.run(({ hot, cold, expectObservable }) => {
    const commands = hot('-a----a------|', {
      a: 'angular'
    });

    const states = searchStates(
      commands,
      query => {
        requested.push(query);
        return cold('--x|', { x: [angularCourse] });
      },
      { scheduler }
    );

    expectObservable(states).toBe('-l-r--m-r----|', {
      l: { kind: 'loading', query: 'angular' },
      m: { kind: 'loading', query: 'angular' },
      r: {
        kind: 'ready',
        query: 'angular',
        courses: [angularCourse]
      }
    });
  });

  expect(requested).toEqual(['angular', 'angular']);
});
```

`distinctUntilChanged` là hợp lý cho **input gõ chữ** nhưng không thích hợp nếu áp lên stream gộp cả **command Retry**. Bài test này bảo vệ ngữ nghĩa “mỗi lần chủ động Retry đều tạo một lần tải mới”, không quan tâm implementation có dùng `merge` từ hai nguồn hay một command dispatcher.

### 7.7. S8: typing debounce theo contract thời gian

```ts
it('typing nhanh chỉ phát query cuối sau thời gian ổn định', () => {
  scheduler.run(({ hot, expectObservable }) => {
    const typing = hot('-a-b----c---|', {
      a: 'a',
      b: 'ang',
      c: 'angular'
    });

    // 3 frame là tham số thời gian test; production có thể 300ms.
    const stable = stableTypedQueries(typing, 3, scheduler);

    expectObservable(stable).toBe('------b----c|', {
      b: 'ang',
      c: 'angular'
    });
  });
});
```

Tại frame 1 xuất hiện `a`, frame 3 là `ang`; `a` bị debounce loại. `ang` phát ở frame 6, `angular` đến frame 8 và phát ở frame 11. Test sẽ fail nếu thay debounce bằng throttle làm phát `a` ngay, nhưng không cần xem source có đúng chữ `debounceTime` hay không.

### 7.8. S11: nguồn hoàn tất không có `next`

Hàm mẫu có `throwIfEmpty` nên một `EMPTY` trả từ API được xem là **lỗi hợp đồng adapter**, khác `of([])`.

```ts
it('service complete rỗng không để loading kẹt', () => {
  const observed: SearchState[] = [];

  scheduler.run(({ hot }) => {
    const commands = hot('-a----|', { a: 'angular' });
    searchStates(commands, () => EMPTY, { scheduler })
      .subscribe(state => observed.push(state));
  });

  expect(observed).toEqual([
    { kind: 'loading', query: 'angular' },
    {
      kind: 'error',
      query: 'angular',
      message: 'Không tải được khóa học.'
    }
  ]);
});
```

Test ở đây so sánh **trace giá trị** thay vì khóa frame cho hai notifications có thể phát cùng frame. Nó có thể tiếp tục pass nếu implementation dùng `defaultIfEmpty` theo một hợp đồng khác **chỉ khi** acceptance criteria đã được đổi sang `empty`; khi ấy cần cập nhật test chủ động, không để implementation tự quyết.

### 7.9. S12: nguồn không bao giờ emit phải có lối thoát

```ts
it('NEVER chuyển error khi quá hạn timeout', () => {
  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const commands = hot('-a----------|', {
      a: 'angular'
    });
    const pendingForever = cold('-------------');

    const states = searchStates(
      commands,
      () => pendingForever,
      { scheduler, responseTimeoutMs: 5 }
    );

    expectObservable(states).toBe('-l----e-----|', {
      l: { kind: 'loading', query: 'angular' },
      e: {
        kind: 'error',
        query: 'angular',
        message: 'Không tải được khóa học.'
      }
    });

    expectSubscriptions(pendingForever.subscriptions)
      .toBe('-^----!');
  });
});
```

Ở frame 1 GET bắt đầu; sau 5 frame không có notification, `timeout` phát lỗi cho inner, `catchError` đổi thành `SearchState.error` và subscription bị teardown ở frame 6. **Không nhất thiết phải dùng `timeout`** nếu contract quy định chờ tới khi người dùng Cancel hoặc component destroy; nhưng phải có một **exit policy được kiểm thử**.

## 8. Hạn chế của marble test và cách đặt đúng ranh giới

Một marble test mô tả timeline của **Observable giả**. Nó rất hiệu quả cho thứ tự emission, cancellation và scheduler, nhưng không thể tự chứng minh:

- HTTP URL/query parameters và headers có đúng không.
- Angular `HttpClient` có thực sự hủy request client khi component destroy không.
- Có hai component cùng subscribe làm nhân đôi GET cold Observable không.
- NgRx reducer có nhận đúng action/context token không.
- Server đã commit/rollback POST/PATCH hay chưa.

Những câu hỏi này cần **HTTP integration, component lifecycle, reducer/Store** hoặc backend tests, không thêm một chuỗi operator spy vào test marble.

### 8.1. Cẩn trọng với test hoàn tất và cleanup

`source$.complete` có thể làm pipeline complete sau inner cuối, nhưng **unsubscribe** không tự gọi observer `complete`. Ví dụ khi `switchMap` bỏ GET A, A có teardown/subscription kết thúc; người quan sát `SearchState` **không** nhận một state `'completed-A'` tự động. Nếu UI muốn hiển thị `cancelled` khi người dùng bấm nút Hủy, cần **command/state transition rõ**, không suy `complete` từ `takeUntil`.

### 8.2. Đừng bỏ qua ngữ nghĩa khi thay operator

| Thay đổi implementation | Hợp đồng bị ảnh hưởng | Test nào sẽ phát hiện |
| --- | --- | --- |
| `switchMap` → `mergeMap` | Query cũ có thể trả muộn; không unsubscribe A | Latest-wins + `expectSubscriptions` |
| `switchMap` → `concatMap` | B chờ A, không tải ngay | Loading/ready B theo timeline |
| `switchMap` → `exhaustMap` | B bị bỏ khi A pending | Không thấy B và A không bị unsubscribe |
| Bỏ `catchError` inner | Lỗi đầu kết thúc stream | Error-then-recovery |
| Đưa `distinctUntilChanged` vào command chung | Retry cùng query bị chặn | Retry same query |
| Bỏ `throwIfEmpty` | `EMPTY` có thể giữ loading mãi | Complete-without-next |
| Bỏ timeout khi contract yêu cầu | `NEVER` khiến trạng thái kẹt | Timeout/teardown |
| Dùng `filter(q => !!q)` mà không reset | Xóa input có thể giữ data cũ | Empty query/idle |
| Đặt `finalize` patch idle vô điều kiện | Cleanup A làm tắt loading B | State timeline khi A→B |

Đây là **mutation testing bằng tư duy**: thử tưởng tượng một thay đổi implementation sai nhưng dễ xảy ra; test phải fail nếu thay đổi đó vi phạm contract. Một test chỉ pass cho happy path nhưng không fail khi dùng `mergeMap` sai chưa bảo vệ đúng yêu cầu latest-wins.

## 9. Đưa stream vào Angular Signals mà không đổi hợp đồng

Angular `toSignal` có thể **subscribe** một Observable và công bố giá trị mới nhất thành Signal đọc trong template. `toSignal` không làm HTTP `HttpClient` trở thành dữ liệu đồng bộ tức thì; nếu Observable chưa phát, phải cung cấp `initialValue` hoặc xử lý `undefined`. Với component-scoped injection context, subscription của `toSignal` được dọn khi component bị destroy (trừ khi dùng các lựa chọn lifecycle đặc biệt như `manualCleanup`).

### 9.1. Component vừa có typing debounce vừa có Retry command

Tệp `course-search.component.ts`:

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal, takeUntilDestroyed } from
  '@angular/core/rxjs-interop';
import {
  Subject, debounceTime, distinctUntilChanged
} from 'rxjs';

import type { Course, SearchState } from './course.model';
import { searchStates } from './course-search.stream';

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <main>
      <label for="search">Từ khóa khóa học</label>
      <input id="search"
             type="search"
             [formControl]="queryControl" />

      <button type="button" (click)="retry()">
        Tìm lại cùng từ khóa
      </button>
      <button type="button" (click)="clear()">
        Xóa tìm kiếm
      </button>

      @if (state(); as view) {
        @switch (view.kind) {
          @case ('idle') {
            <p>Nhập từ khóa.</p>
          }
          @case ('loading') {
            <p role="status">Đang tìm "{{ view.query }}"...</p>
          }
          @case ('ready') {
            <ul>
              @for (course of view.courses; track course.id) {
                <li>{{ course.title }}</li>
              }
            </ul>
          }
          @case ('empty') {
            <p>Không có khóa học phù hợp.</p>
          }
          @case ('error') {
            <p role="alert">{{ view.message }}</p>
          }
        }
      }
    </main>
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly commands$ = new Subject<string>();

  readonly queryControl = new FormControl('', {
    nonNullable: true
  });

  readonly state = toSignal(
    searchStates(
      this.commands$,
      query => this.http.get<Course[]>('/api/courses', {
        params: { q: query }
      })
    ),
    { initialValue: { kind: 'idle' } as SearchState }
  );

  constructor() {
    this.queryControl.valueChanges.pipe(
      debounceTime(300),
      distinctUntilChanged(),
      takeUntilDestroyed()
    ).subscribe(query => {
      // Một owner cho input; không subscribe lại HTTP ở đây.
      this.search(query);
    });
  }

  search(query: string): void {
    this.commands$.next(query);
  }

  retry(): void {
    // Command trực tiếp không bị distinctUntilChanged của typing chặn.
    this.search(this.queryControl.value);
  }

  clear(): void {
    this.queryControl.setValue('');
    // Reset ngay, không chờ 300ms debounce.
    this.search('');
  }
}
```

Lớp này có **hai subscriptions với trách nhiệm khác nhau**:

1. `valueChanges.pipe(...,takeUntilDestroyed()).subscribe(...)` theo dõi input FormControl và phát **command**; nó không trực tiếp gọi API.
2. `toSignal(searchStates(...))` tạo **một subscription** tới search stream, sở hữu các inner HTTP theo `switchMap`. Nó được cleanup theo component.

Đây không phải nested HTTP subscription anti-pattern, vì FormControl subscription chỉ chuyển một event vào `Subject` đã có owner. Không gọi `toSignal` lại trong getter hoặc mỗi lần template render; mỗi lần gọi thêm một `toSignal` trên cold stream có thể tạo subscription/HTTP khác.

### 9.2. Hai điểm khác nhau giữa event và state

`state()` là **snapshot mới nhất**; dùng nó để render `@switch`. `commands$.next(query)` là một **event**: hai lời gọi cùng query vẫn là hai lần Retry khác nhau. Đừng dùng `querySignal.set(querySignal())` như cơ chế Retry vì Angular Signal equality mặc định có thể không phát thay đổi khi giá trị không đổi.

`Subject` không giữ lại các command trước lúc subscribe. Trong component trên, `toSignal` subscribe `searchStates` trong field initializer khi instance được tạo; constructor và event handlers mới phát command sau đó. Nếu bạn hoãn subscription đến sau khi phát, cần xem lại semantics replay và ownership.

### 9.3. Đăng ký HttpClient

Tệp `app.config.ts` (phương án tối thiểu cho component):

```ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';

export const appConfig: ApplicationConfig = {
  providers: [provideHttpClient()]
};
```

Trong ứng dụng có interceptor cho auth, caching và retry, integration test cũng phải cân nhắc behavior của interceptor. Với test unit tập trung vào component, `provideHttpClientTesting()` thay HTTP backend, không thay mọi interceptor contract hay backend authorization.

## 10. Angular `HttpTestingController`: kiểm HTTP thật ở phía client

Marble test kiểm `cold(...)` là Observable giả. `HttpTestingController` kiểm rằng component thật yêu cầu đúng URL/query và khi query B đến hoặc component destroy, request A **bị unsubscribe** ở HttpClient.

### 10.1. Setup TestBed và request matcher

Tệp `course-search.component.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed, fakeAsync, tick } from
  '@angular/core/testing';
import { CourseSearchComponent } from './course-search.component';

describe('CourseSearchComponent contract', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseSearchComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các it ở mục 10 nằm trong describe này.
});
```

**Thứ tự provider quan trọng:** gọi `provideHttpClient()` trước `provideHttpClientTesting()`. `HttpTestingController` cho phép `expectOne`, `expectNone`, `flush` và kiểm `TestRequest.cancelled`.

**Kiểm URL có query parameters:** `http.expectOne('/api/courses')` có thể không match `/api/courses?q=angular` nếu dùng so khớp URL đầy đủ. Dùng predicate tách `req.url` và `req.params`:

```ts
const request = http.expectOne(req =>
  req.method === 'GET' &&
  req.url === '/api/courses' &&
  req.params.get('q') === 'angular'
);
```

Tương tự, `expectNone(req => req.url === '/api/courses')` giúp phát hiện mọi GET tới endpoint này kể cả khi query string khác. Test không nên “pass” do matcher quá hẹp.

### 10.2. Happy path và empty: phải thấy loading trước khi flush

```ts
it('GET pending hiển thị loading; 200 có Course thành ready', () => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  fixture.detectChanges();
  const component = fixture.componentInstance;

  component.search('angular');

  expect(component.state()).toEqual({
    kind: 'loading',
    query: 'angular'
  });

  const request = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/courses' &&
    req.params.get('q') === 'angular'
  );
  expect(request.cancelled).toBeFalse();

  request.flush([{ id: 'C-101', title: 'Angular' }]);

  expect(component.state()).toEqual({
    kind: 'ready',
    query: 'angular',
    courses: [{ id: 'C-101', title: 'Angular' }]
  });
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent).toContain('Angular');
  fixture.destroy();
});

it('HTTP 200 [] là empty; không biến thành HTTP error', () => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  const component = fixture.componentInstance;

  component.search('not-found');
  expect(component.state().kind).toBe('loading');

  http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'not-found'
  ).flush([]);

  expect(component.state()).toEqual({
    kind: 'empty',
    query: 'not-found'
  });
  fixture.destroy();
});
```

Nếu test chỉ flush HTTP trước khi assert loading, một implementation chưa từng đặt loading đúng cách có thể vẫn pass. **Giữ request pending và kiểm trạng thái trung gian** là một phần có ý nghĩa của contract.

### 10.3. Query B hủy request A

```ts
it('query mới unsubscribe GET cũ, không hiển thị A', () => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  const component = fixture.componentInstance;

  component.search('angular');
  const requestA = http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'angular'
  );

  component.search('rxjs');

  expect(requestA.cancelled).toBeTrue();
  expect(component.state()).toEqual({
    kind: 'loading',
    query: 'rxjs'
  });

  http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'rxjs'
  ).flush([{ id: 'C-202', title: 'RxJS' }]);

  expect(component.state()).toEqual({
    kind: 'ready',
    query: 'rxjs',
    courses: [{ id: 'C-202', title: 'RxJS' }]
  });
  fixture.destroy();
});
```

`requestA.cancelled===true` chứng minh **subscription HttpClient phía client** đã bị hủy. Nó không chứng minh server chưa nhận request, không thể giả lập “server vẫn trả data A” bằng cách `flush` vào một `TestRequest` đã bị cancel để kiểm kết quả cũ. Để kiểm một nguồn Promise **không hợp tác với cancellation**, dùng deferred Promise fake và request token ở test riêng.

### 10.4. Lỗi 503 rồi Retry cùng query

```ts
it('HTTP 503 báo lỗi; Retry cùng query vẫn gửi GET', () => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  const component = fixture.componentInstance;

  component.queryControl.setValue('angular', { emitEvent: false });
  component.search('angular');

  http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'angular'
  ).flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(component.state().kind).toBe('error');

  component.retry();
  expect(component.state()).toEqual({
    kind: 'loading',
    query: 'angular'
  });

  const retry = http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'angular'
  );
  retry.flush([{ id: 'C-101', title: 'Angular' }]);

  expect(component.state().kind).toBe('ready');
  fixture.destroy();
});
```

Sử dụng `setValue(...,{emitEvent:false})` ở test này chỉ để đặt giá trị FormControl mà **không tự tạo một typing command/debounce timer khác**. Test tập trung vào hợp đồng Retry; kiểm debounce riêng ở mục kế tiếp.

### 10.5. Hủy khi component destroy

```ts
it('destroy component hủy HTTP mà toSignal đang sở hữu', () => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  const component = fixture.componentInstance;
  component.search('angular');

  const pending = http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'angular'
  );
  expect(pending.cancelled).toBeFalse();

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
});
```

Kết luận chính xác: **component đã unsubscribe request pending mà nó sở hữu**. Nếu một service `providedIn:'root'` còn một subscription riêng cùng HTTP, nó không tự bị hủy chỉ vì component destroy. Test này không khẳng định mọi HTTP của toàn app đã dừng.

### 10.6. Debounce bằng `fakeAsync/tick`

```ts
it('gõ nhanh chỉ gửi GET sau khi input ổn định', fakeAsync(() => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  fixture.detectChanges();
  const component = fixture.componentInstance;

  component.queryControl.setValue('ang');
  tick(100);
  component.queryControl.setValue('angular');
  tick(299);

  // Kiểm đúng endpoint dù URL có ?q=...
  http.expectNone(req => req.url === '/api/courses');

  tick(1);
  http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'angular'
  ).flush([{ id: 'C-101', title: 'Angular' }]);

  expect(component.state().kind).toBe('ready');
  fixture.destroy();
}));
```

`fakeAsync/tick` dùng **fake clock của Angular test environment**; nó không giống `TestScheduler.run` mặc dù cùng kiểm timing. Với Angular zoneless hoặc setup test khác, cần dùng utilities phù hợp phiên bản. Không dùng `setTimeout` thật chỉ để “hy vọng request xong”, vì test như vậy chậm và flaky.

### 10.7. Clear là sự kiện ngay, không chờ debounce

```ts
it('Clear khi GET pending hủy ngay và về idle', fakeAsync(() => {
  const fixture = TestBed.createComponent(CourseSearchComponent);
  const component = fixture.componentInstance;

  component.search('angular');
  const pending = http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'angular'
  );

  component.clear();
  expect(pending.cancelled).toBeTrue();
  expect(component.state()).toEqual({ kind: 'idle' });
  expect(component.queryControl.value).toBe('');

  // Emission từ FormControl sau debounce cũng không gửi HTTP rỗng.
  tick(300);
  http.expectNone(req => req.url === '/api/courses');
  fixture.destroy();
}));
```

### 10.8. `verify({ignoreCancelled:true})` không thay assertion hủy

`afterEach(() => http.verify({ignoreCancelled:true}))` thường hữu ích khi suite chủ động hủy GET. Nhưng nếu test contract yêu cầu **A phải bị hủy**, hãy luôn có:

```ts
expect(requestA.cancelled).toBeTrue();
```

Nếu không, tùy timing và việc đã match request bằng `expectOne`, suite có thể không phát hiện thiếu cancellation. **Đừng coi `ignoreCancelled:true` là bằng chứng rằng mọi request đều được dọn đúng.**

## 11. NgRx Store: hợp đồng của reducer khác hợp đồng của Effect

Trong NgRx, một Effect có thể dùng `switchMap` để hủy GET cũ. Nhưng một action `searchCompleted` từ nguồn khác, hoặc callback thuộc một adapter không hỗ trợ hủy, vẫn có thể tới reducer **sau** khi request mới bắt đầu. Vì vậy state phải có **request identity** để chỉ chấp nhận kết quả hợp lệ. Test reducer không nên phụ thuộc vào tên operator đang dùng trong Effect.

Phần này là **một implementation thay thế** của search UI ở các mục trước, không phải yêu cầu chạy đồng thời NgRx global Store và component HTTP owner cho cùng query.

### 11.1. Actions theo ý nghĩa nghiệp vụ

Tệp `course-search.actions.ts`:

```ts
import { createAction, props } from '@ngrx/store';
import type { Course } from './course.model';

export const searchRequested = createAction(
  '[Courses Page] Search Requested',
  props<{ requestId: number; query: string }>()
);

export const searchCompleted = createAction(
  '[Courses API] Search Completed',
  props<{
    requestId: number;
    query: string;
    courses: ReadonlyArray<Course>;
  }>()
);

export const searchFailed = createAction(
  '[Courses API] Search Failed',
  props<{
    requestId: number;
    query: string;
    message: string;
  }>()
);

export const searchCancelled = createAction(
  '[Courses Page] Search Cancelled'
);

export const searchSessionCleared = createAction(
  '[Auth] Search Session Cleared'
);
```

Một tên action như `searchRequested` nói **điều đã xảy ra**, không nêu operator cụ thể. Các action kết quả mang `requestId` và `query` để reducer kiểm tính hợp lệ. Những request ID này phải được cấp bởi một command owner chung và không bị dùng lại lẫn lộn giữa nhiều session; production có thể cần thêm context/epoch (user/tenant) nếu data riêng tư.

### 11.2. Reducer bảo vệ bất biến latest-wins

Tệp `course-search.reducer.ts`:

```ts
import { createReducer, on } from '@ngrx/store';
import type { Course } from './course.model';
import {
  searchRequested, searchCompleted,
  searchFailed, searchCancelled, searchSessionCleared
} from './course-search.actions';

export type FeaturePhase =
  | 'idle' | 'loading' | 'ready'
  | 'empty' | 'error' | 'cancelled';

export interface CourseSearchFeatureState {
  readonly query: string;
  readonly items: ReadonlyArray<Course>;
  readonly phase: FeaturePhase;
  readonly error: string | null;
  readonly activeRequestId: number | null;
}

export const initialCourseSearchFeatureState:
  CourseSearchFeatureState = {
    query: '',
    items: [],
    phase: 'idle',
    error: null,
    activeRequestId: null
  };

function matchesCurrentRequest(
  state: CourseSearchFeatureState,
  requestId: number,
  query: string
): boolean {
  return state.activeRequestId === requestId &&
    state.query === query;
}

export const courseSearchReducer = createReducer(
  initialCourseSearchFeatureState,

  on(searchRequested, (state, action): CourseSearchFeatureState => {
    const query = action.query.trim();
    if (!query) return initialCourseSearchFeatureState;

    return {
      ...state,
      query,
      items: [],
      phase: 'loading',
      error: null,
      activeRequestId: action.requestId
    };
  }),

  on(searchCompleted, (state, action): CourseSearchFeatureState =>
    !matchesCurrentRequest(
      state, action.requestId, action.query
    )
      ? state
      : {
          ...state,
          items: action.courses,
          phase: action.courses.length ? 'ready' : 'empty',
          error: null,
          activeRequestId: null
        }
  ),

  on(searchFailed, (state, action): CourseSearchFeatureState =>
    !matchesCurrentRequest(
      state, action.requestId, action.query
    )
      ? state
      : {
          ...state,
          items: [],
          phase: 'error',
          error: action.message,
          activeRequestId: null
        }
  ),

  on(searchCancelled, (state): CourseSearchFeatureState =>
    state.phase !== 'loading'
      ? state
      : {
          ...state,
          phase: 'cancelled',
          items: [],
          error: null,
          activeRequestId: null
        }
  ),

  on(
    searchSessionCleared,
    (): CourseSearchFeatureState =>
      initialCourseSearchFeatureState
  )
);
```

Ví dụ này cố tình giữ **hợp đồng state** đơn giản: response chỉ được nhận khi request ID + query khớp request đang active. Nó **không** chứng minh một user khác không thể dùng trùng request ID và query; nếu state chứa dữ liệu theo user/tenant, bổ sung context key + session epoch và reset khi auth đổi, như các bài nhất quán dữ liệu của mô-đun.

### 11.3. NgRx Effect sở hữu HTTP

Tệp `course-search.effects.ts`:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  EMPTY, catchError, map, of,
  switchMap, takeUntil
} from 'rxjs';
import {
  searchRequested, searchCompleted, searchFailed,
  searchCancelled, searchSessionCleared
} from './course-search.actions';
import type { Course } from './course.model';

@Injectable()
export class CourseSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(searchRequested),

      switchMap(({ requestId, query: rawQuery }) => {
        const query = rawQuery.trim();
        if (!query) return EMPTY;

        return this.http.get<Course[]>('/api/courses', {
          params: { q: query }
        }).pipe(
          map(courses => searchCompleted({
            requestId,
            query,
            courses
          })),

          catchError(() => of(searchFailed({
            requestId,
            query,
            message: 'Không tải được khóa học.'
          }))),

          // Cancel/reset hủy HTTP đang pending, không hủy
          // cả outer actions$ để vẫn xử lý request sau.
          takeUntil(this.actions$.pipe(
            ofType(searchCancelled, searchSessionCleared)
          ))
        );
      })
    )
  );
}
```

Nếu HTTP error của một request được catch **bên trong inner**, Effect vẫn còn lắng nghe `searchRequested` sau đó. Nếu `takeUntil` được áp vào **toàn actions$ outer** cho một Cancel, Effect có thể dừng hẳn và không nhận Retry; test cần bảo vệ điều kiện đó.

**Chính sách mutation khác:** `switchMap` hợp lý cho GET latest-wins, không mặc định đúng với POST/PATCH đã gửi tới server. Khi bài toán là lưu đơn hàng hoặc thanh toán, contract có thể đòi `exhaustMap`/`concatMap`, idempotency và rollback riêng; xem mục 14.

### 11.4. Selectors và cấu hình Store tối thiểu

Tệp `course-search.selectors.ts`:

```ts
import { createFeatureSelector, createSelector } from '@ngrx/store';
import type { CourseSearchFeatureState } from './course-search.reducer';

export const selectSearchState =
  createFeatureSelector<CourseSearchFeatureState>('search');

export const selectIsSearchLoading = createSelector(
  selectSearchState,
  state => state.phase === 'loading'
);

export const selectSearchItems = createSelector(
  selectSearchState,
  state => state.items
);
```

Tệp `app.config.ts` cho phương án NgRx:

```ts
import type { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { courseSearchReducer } from './course-search.reducer';
import { CourseSearchEffects } from './course-search.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ search: courseSearchReducer }),
    provideEffects(CourseSearchEffects)
  ]
};
```

Component đọc state bằng `store.selectSignal(selectSearchState)` hoặc `store.select(selectSearchState)` qua `AsyncPipe`; các thay đổi state vẫn xảy ra tại reducer. Không tạo thêm một writable Signal chứa bản sao của `items` rồi mutate độc lập.

## 12. Test reducer và Effect theo cùng hợp đồng, khác ranh giới

Test **reducer** có thể tự dispatch action lỗi thời sau khi Cancel mà không cần HTTP. Test **Effect + HTTP** kiểm subscription được hủy và dữ liệu trả từ backend đi qua success/failure đúng contract. Hai bài test bổ sung nhau, không sao chép nội dung operator.

### 12.1. Reducer chặn kết quả cũ ngay cả khi action được dispatch

Tệp `course-search.reducer.spec.ts`:

```ts
import {
  searchRequested, searchCompleted, searchCancelled,
  searchSessionCleared
} from './course-search.actions';
import {
  courseSearchReducer,
  initialCourseSearchFeatureState
} from './course-search.reducer';

it('response của A không sửa state sau request B', () => {
  const a = courseSearchReducer(
    initialCourseSearchFeatureState,
    searchRequested({ requestId: 11, query: 'angular' })
  );
  const b = courseSearchReducer(
    a,
    searchRequested({ requestId: 12, query: 'rxjs' })
  );

  const afterLateA = courseSearchReducer(
    b,
    searchCompleted({
      requestId: 11,
      query: 'angular',
      courses: [{ id: 'C-101', title: 'Angular' }]
    })
  );

  expect(afterLateA).toBe(b);  // Không đổi object state.
  expect(afterLateA.phase).toBe('loading');
  expect(afterLateA.query).toBe('rxjs');
  expect(afterLateA.items).toEqual([]);
});

it('sau Cancel, response của request cũ bị bỏ qua', () => {
  const loading = courseSearchReducer(
    initialCourseSearchFeatureState,
    searchRequested({ requestId: 5, query: 'angular' })
  );
  const cancelled = courseSearchReducer(
    loading,
    searchCancelled()
  );

  const stale = courseSearchReducer(
    cancelled,
    searchCompleted({
      requestId: 5,
      query: 'angular',
      courses: [{ id: 'C-OLD', title: 'Kết quả muộn' }]
    })
  );

  expect(stale).toBe(cancelled);
  expect(stale.phase).toBe('cancelled');
  expect(stale.activeRequestId).toBeNull();
  expect(stale.items).toEqual([]);
});

it('reset phiên xóa trạng thái và không nhận response cũ', () => {
  const loading = courseSearchReducer(
    initialCourseSearchFeatureState,
    searchRequested({ requestId: 99, query: 'private' })
  );
  const cleared = courseSearchReducer(
    loading,
    searchSessionCleared()
  );

  expect(cleared).toEqual(initialCourseSearchFeatureState);

  const late = courseSearchReducer(
    cleared,
    searchCompleted({
      requestId: 99,
      query: 'private',
      courses: [{ id: 'P-1', title: 'Riêng tư' }]
    })
  );
  expect(late).toBe(cleared);
});
```

Test này **không** assert “reducer gọi `switchMap`” (reducer không có HTTP hoặc flattening operator). Nó chỉ bảo vệ quy tắc tiếp nhận state. Nếu hiệu ứng HTTP không hủy A, reducer vẫn chặn A; nếu có HTTP cancel nhưng một action khác đến muộn, reducer vẫn chặn.

### 12.2. Integration test NgRx + HttpTestingController

Tệp `course-search.effects.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { CourseSearchEffects } from './course-search.effects';
import { courseSearchReducer } from './course-search.reducer';
import { selectSearchState } from './course-search.selectors';
import {
  searchRequested, searchCancelled,
  searchSessionCleared
} from './course-search.actions';

describe('CourseSearchEffects HTTP contract', () => {
  let store: Store;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ search: courseSearchReducer }),
        provideEffects(CourseSearchEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  function expectSearch(query: string) {
    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/courses' &&
      req.params.get('q') === query
    );
  }

  it('A pending, B mới: A bị hủy và chỉ B update Store', () => {
    const state = store.selectSignal(selectSearchState);

    store.dispatch(searchRequested({
      requestId: 1, query: 'angular'
    }));
    const requestA = expectSearch('angular');

    store.dispatch(searchRequested({
      requestId: 2, query: 'rxjs'
    }));

    expect(requestA.cancelled).toBeTrue();
    expect(state().phase).toBe('loading');
    expect(state().query).toBe('rxjs');

    expectSearch('rxjs').flush([
      { id: 'C-202', title: 'RxJS' }
    ]);

    expect(state().phase).toBe('ready');
    expect(state().items.map(course => course.id))
      .toEqual(['C-202']);
  });

  it('HTTP 503 không làm Effect chết; cùng query Retry vẫn chạy', () => {
    const state = store.selectSignal(selectSearchState);

    store.dispatch(searchRequested({
      requestId: 1, query: 'angular'
    }));
    expectSearch('angular').flush(
      { message: 'Unavailable' },
      { status: 503, statusText: 'Service Unavailable' }
    );

    expect(state().phase).toBe('error');
    expect(state().error).toContain('Không tải');

    store.dispatch(searchRequested({
      requestId: 2, query: 'angular'
    }));
    expectSearch('angular').flush([
      { id: 'C-101', title: 'Angular' }
    ]);

    expect(state().phase).toBe('ready');
    expect(state().items[0].id).toBe('C-101');
  });

  it('Cancel đang loading dừng HTTP; request sau vẫn chạy', () => {
    const state = store.selectSignal(selectSearchState);
    store.dispatch(searchRequested({
      requestId: 1, query: 'angular'
    }));
    const pending = expectSearch('angular');

    store.dispatch(searchCancelled());

    expect(pending.cancelled).toBeTrue();
    expect(state().phase).toBe('cancelled');
    expect(state().activeRequestId).toBeNull();

    store.dispatch(searchRequested({
      requestId: 2, query: 'rxjs'
    }));
    expectSearch('rxjs').flush([]);
    expect(state().phase).toBe('empty');
  });

  it('reset phiên hủy GET và trả về idle', () => {
    const state = store.selectSignal(selectSearchState);
    store.dispatch(searchRequested({
      requestId: 10, query: 'private'
    }));
    const pending = expectSearch('private');

    store.dispatch(searchSessionCleared());
    expect(pending.cancelled).toBeTrue();
    expect(state().phase).toBe('idle');
    expect(state().items).toEqual([]);
  });

  it('query trống không gửi GET', () => {
    const state = store.selectSignal(selectSearchState);
    store.dispatch(searchRequested({
      requestId: 1, query: '   '
    }));

    expect(state().phase).toBe('idle');
    http.expectNone(req => req.url === '/api/courses');
  });
});
```

### 12.3. Vì sao test NgRx này bền hơn test spy operator?

Chúng không kiểm source có chứa `switchMap`. Nếu implementation đổi mà vẫn giữ các hợp đồng:

- Query B được thực thi khi A pending.
- GET A được unsubscribe.
- B một mình cập nhật Store.
- Lỗi HTTP không chấm dứt khả năng xử lý command tiếp.
- Cancel/reset dọn HTTP và state.

thì test vẫn pass. Nếu đổi `switchMap` thành `mergeMap` mà không có cơ chế hủy khác, test **bắt lỗi** dù API cuối cùng đôi khi vẫn trả đúng.

### 12.4. Một test reducer chưa chứng minh context isolation thật

`requestId` bảo vệ trong phạm vi bộ cấp ID có quy tắc duy nhất. Khi đăng xuất A rồi đăng nhập B, nếu một command owner khác **tái sử dụng `requestId=1` và `query='angular'`**, action result cũ có thể trùng token/query mới. Hợp đồng dữ liệu riêng tư cần thêm `contextKey`/`sessionEpoch` vào request/result và guard ở reducer, đồng thời hủy HTTP cũ khi auth đổi. Test `searchSessionCleared` ở trên chứng minh reset hiện tại, **chưa phải chứng minh toàn bộ chính sách multi-user isolation**.

## 13. Kiểm thử loading, finalization và cancellation theo vòng đời

Một bộ test chỉ kiểm `ready` sau HTTP thành công có thể bỏ qua lỗi nghiêm trọng: spinner bị tắt khi query mới đang pending, hoặc spinner kẹt khi nguồn hoàn tất không phát giá trị.

### 13.1. Vì sao `finalize` có thể phá state dù teardown đúng?

Xem implementation **có lỗi**:

```ts
// MINH HỌA ANTI-PATTERN:
query$.pipe(
  tap(() => patchState(store, { phase: 'loading' })),
  switchMap(query =>
    api.search(query).pipe(
      finalize(() => patchState(store, { phase: 'idle' }))
    )
  )
);
```

Khi input B tới:

```text
1. tap(B) đặt phase='loading'
2. switchMap unsubscribe HTTP A
3. finalize(A) chạy, đặt phase='idle'
4. HTTP B bắt đầu nhưng phase có thể vẫn 'idle'
```

Vấn đề **không nằm ở teardown**: A được hủy đúng. Vấn đề là **callback cleanup của A sửa trạng thái nghiệp vụ của B**.

Một hướng đúng là đặt trạng thái loading **bên trong project của `switchMap`** sau cleanup A, rồi chỉ cho response/error của request còn hợp lệ cập nhật terminal state:

```ts
// KHUNG THIẾT KẾ, dùng typed phases/identity trong Store thực:
query$.pipe(
  switchMap(query => {
    const myGeneration = ++generation;
    patchState(store, {
      phase: 'loading',
      query,
      error: null
    });

    return api.search(query).pipe(
      tapResponse({
        next: courses => {
          if (myGeneration !== generation) return;
          patchState(store, {
            phase: courses.length ? 'ready' : 'empty',
            courses
          });
        },
        error: () => {
          if (myGeneration !== generation) return;
          patchState(store, { phase: 'error' });
        }
      })
    );
  })
);
```

Đây là **đoạn khung cho NgRx SignalStore** (giả sử `store`, `generation`, `api`, `tapResponse` và fields phù hợp đã được khai báo), không phải một file TypeScript độc lập. Nó chỉ minh họa logic ownership; nếu cần Cancel, thêm `takeUntil` và state transition riêng. Điểm chính là **không tự động đặt idle trong mỗi finalize khi request cũ bị unsubscribe**.

### 13.2. Viết test để bắt lỗi thay vì kiểm tên `finalize`

Một test có thể chỉ kiểm trạng thái tại hai mốc:

```text
Given:
  GET A đang pending
When:
  input B tới và GET A bị unsubscribe
Then:
  A.cancelled === true
  state.phase === 'loading'
  state.query === 'B'
  Không có một khoảng 'idle' do cleanup A ở thời điểm B đang chờ.
```

Trong `HttpTestingController`, giữ HTTP B pending sau khi dispatch B rồi assert state như mục 10.3/12.2. Nếu muốn bắt **notification trung gian ở cùng frame**, dùng `TestScheduler` hoặc ghi log transition tại boundary state; đừng chỉ assert sau khi B hoàn tất vì khi ấy bug spinner có thể đã biến mất.

### 13.3. `unsubscribe` khác `complete` và `finalize`

`finalize(callback)` chạy khi Observable **complete**, **error** hoặc bị **unsubscribe**. Nó hữu ích để giải phóng tài nguyên và ghi log cleanup, nhưng không phân biệt nguyên nhân nếu không có thêm thông tin.

```ts
import { Observable, finalize } from 'rxjs';

function trackedSource(
  onTeardown: () => void
): Observable<number> {
  return new Observable(subscriber => {
    subscriber.next(1);
    return () => onTeardown();
  });
}

it('unsubscribe gọi teardown nhưng không gọi observer.complete', () => {
  let teardownCount = 0;
  let completeCount = 0;
  let finalizeCount = 0;

  const subscription = trackedSource(() => {
    teardownCount++;
  }).pipe(
    finalize(() => finalizeCount++)
  ).subscribe({
    next: () => {},
    complete: () => completeCount++
  });

  subscription.unsubscribe();

  expect(teardownCount).toBe(1);
  expect(finalizeCount).toBe(1);
  expect(completeCount).toBe(0);
});
```

Đây là test **hành vi vòng đời**: consumer yêu cầu ngừng, nguồn dọn tài nguyên, observer không bị gọi `complete` vì hành động unsubscribe. Không cần biết trong source có bao nhiêu `map` hay `filter`.

### 13.4. Test không có emission sau teardown

```ts
import { Subject } from 'rxjs';

it('observer không nhận next sau unsubscribe', () => {
  const source = new Subject<number>();
  const received: number[] = [];
  const subscription = source.subscribe(v => received.push(v));

  source.next(1);
  subscription.unsubscribe();
  source.next(2);

  expect(received).toEqual([1]);
});
```

Đây là thuộc tính subscription cơ bản. Nó không chứng minh một **side effect ngoài Observable** đã dừng. Một Promise hoặc callback bên ngoài vẫn có thể chạy; phải có request identity/abort để bảo vệ state.

## 14. Hợp đồng concurrency cho mutation: không sao chép `switchMap`

Một câu hỏi review quan trọng là: “Nếu command B đến trong khi A chưa xong, hệ thống phải làm gì?” Trả lời câu hỏi này trước khi chọn operator.

| Nghiệp vụ | Hợp đồng khi A pending, B đến | Operator thường phù hợp | Test hành vi cần có |
| --- | --- | --- | --- |
| GET tìm kiếm | A bị hủy; B thay thế A | `switchMap` | A unsubscribed, B chạy ngay |
| Submit form chống double-click | B bị bỏ khi A đang thực hiện | `exhaustMap` | Chỉ một request trong cửa sổ pending |
| Đồng bộ thay đổi phải giữ thứ tự | B chờ A rồi mới chạy | `concatMap` | Không overlap, thứ tự commit |
| Tải ảnh cho nhiều ID độc lập | A và B có thể chạy song song | `mergeMap` | Kết quả gắn đúng ID, giới hạn concurrency |

### 14.1. Behavior test cho “bỏ click khi đang submit”

Giả sử policy rõ: khi một submit đang pending, mọi click mới bị bỏ qua; sau khi hoàn tất mới được submit tiếp. Một hàm thuần:

```ts
import { Observable, exhaustMap } from 'rxjs';

function submitWithoutOverlap(
  clicks$: Observable<string>,
  submit: (id: string) => Observable<string>
): Observable<string> {
  return clicks$.pipe(
    exhaustMap(id => submit(id))
  );
}
```

Test:

```ts
it('khi A pending thì B bị bỏ; sau A xong C chạy', () => {
  const sent: string[] = [];

  scheduler.run(({ hot, cold, expectObservable }) => {
    const clicks = hot('-a-b----c------|', {
      a: 'A', b: 'B', c: 'C'
    });

    const result = submitWithoutOverlap(clicks, id => {
      sent.push(id);
      return cold('----x|', { x: id });
    });

    expectObservable(result).toBe('-----a------c--|', {
      a: 'A',
      c: 'C'
    });
  });

  expect(sent).toEqual(['A', 'C']);
});
```

**Chú ý cách kiểm side effect:** `sent` được khai báo ở scope ngoài `scheduler.run` và assert **sau khi run kết thúc**, khi các virtual frames đã được flush. Không assert `sent` ngay trong callback trước khi pipeline được scheduler thực thi.

Với bảng hợp đồng này, thay `exhaustMap` bằng `switchMap` sẽ khiến B thay A; thay bằng `concatMap` sẽ xếp hàng B. Test sẽ fail vì hành vi gửi request/thời điểm/kết quả khác yêu cầu. Tuy nhiên `exhaustMap` không bảo đảm **idempotency xuyên thiết bị/tabs**: backend vẫn phải chống lặp mutation nếu nghiệp vụ cần.

### 14.2. Behavior test cho xử lý tuần tự

Với `concatMap`, test nên xác nhận:

1. Khi A còn pending, B **chưa subscribe** vào inner save.
2. Khi A complete, B mới bắt đầu.
3. Nếu A lỗi và contract yêu cầu tiếp tục queue, lỗi A phải được xử lý **trong inner**, không làm outer queue chết.
4. Nếu logout xảy ra, queue cũ phải có policy dừng/reset; chỉ hủy inner hiện tại **không chắc đã bỏ toàn bộ commands đang queued**.

Đừng viết “expect to have concatMap” trong test. Hãy dùng `expectSubscriptions`, log `sentIds` và kết quả server giả để kiểm **không overlap**.

### 14.3. Behavior test cho nhiều request song song

Với `mergeMap` hoặc `forkJoin`/`combineLatest` tùy contract, cần nêu:

- Có cần **mọi kết quả** hay chỉ mới nhất?
- Completion của tổng luồng có phải chờ từng inner không?
- Có được phép emit một phần khi vài inner lỗi?
- Phản hồi có phải gắn chính xác với ID đã gửi, bất kể thứ tự hoàn thành?
- Giới hạn concurrency tối đa là bao nhiêu?

Với `mergeMap(project, 2)`, một test hợp đồng có thể giữ hai HTTP pending rồi phát lệnh thứ ba, assert **chưa có request thứ ba** cho đến khi một trong hai request hoàn tất. Đây là yêu cầu về tài nguyên, không phải ý thích dùng operator nào.

## 15. Test ranh giới không hợp tác với cancellation

Một Observable chuẩn tuân thủ unsubscribe: observer không nhận emission sau khi đã đóng subscription. Nhưng **nguồn ngoài Observable** (Promise, callback SDK, tác vụ server) có thể tiếp tục và dispatch action khi đã đổi user/request. Test cần phân biệt “đã unsubscribed” và “kết quả cũ không còn được phép commit”.

### 15.1. Promise fake resolve muộn

```ts
interface Deferred<T> {
  readonly promise: Promise<T>;
  readonly resolve: (value: T) => void;
  readonly reject: (reason: unknown) => void;
}

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((yes, no) => {
    resolve = yes;
    reject = no;
  });
  return { promise, resolve, reject };
}

async function latestOnly<T>(
  fetch: () => Promise<T>,
  ownsResult: () => boolean,
  commit: (result: T) => void
): Promise<void> {
  const result = await fetch();
  if (!ownsResult()) return;
  commit(result);
}

it('kết quả Promise A không commit sau khi generation đổi', async () => {
  const a = deferred<string>();
  const committed: string[] = [];
  let generation = 1;

  const operation = latestOnly(
    () => a.promise,
    () => generation === 1,
    result => committed.push(result)
  );

  generation = 2; // Request mới hoặc logout.
  a.resolve('dữ liệu A trả muộn');
  await operation;

  expect(committed).toEqual([]);
});
```

Test này chỉ chứng minh **result acceptance guard**; `a.promise` vẫn chạy và resolve. Nếu API hỗ trợ `AbortSignal`, thêm test `controller.signal.aborted===true` sau Cancel/destroy. Không gọi một Promise không hỗ trợ abort là “đã bị hủy” chỉ vì ứng dụng bỏ qua kết quả.

### 15.2. Race do tái sử dụng token khác context

Nếu user A và B cùng phát request ID `1` với query `angular`, chỉ so `requestId===1` và query có thể chấp nhận response A trong context B. Đối với dữ liệu riêng, token phải gắn **context/epoch**; test cho phép hai request có ID và query **giống nhau** nhưng khác `contextKey`:

```ts
interface RequestIdentity {
  readonly id: number;
  readonly query: string;
  readonly contextKey: string;
  readonly epoch: number;
}

function sameRequest(
  active: RequestIdentity | null,
  incoming: RequestIdentity
): boolean {
  return active !== null &&
    active.id === incoming.id &&
    active.query === incoming.query &&
    active.contextKey === incoming.contextKey &&
    active.epoch === incoming.epoch;
}

it('không nhận response của user A khi context đã sang B', () => {
  const activeB: RequestIdentity = {
    id: 1, query: 'angular', contextKey: 'T2:U2', epoch: 5
  };
  const resultA: RequestIdentity = {
    id: 1, query: 'angular', contextKey: 'T1:U1', epoch: 4
  };

  expect(sameRequest(activeB, resultA)).toBeFalse();
});
```

Đây là test **state identity**, không cần TestScheduler. Nó bảo vệ tính nhất quán dữ liệu theo phiên, còn server phải xác minh quyền thực tế — client contextKey không thay authorization.

## 16. NgRx SignalStore: cùng hợp đồng, điểm quan sát khác

Một feature dùng `@ngrx/signals` thay cho global `@ngrx/store` vẫn cần kiểm “loading → ready/empty/error”, latest-wins và Cancel. Đừng thay test hành vi bằng cách spy từng lần `patchState` — số lần patch có thể thay đổi sau refactor mà UI contract vẫn đúng.

### 16.1. SignalStore tự chứa cho một GET mới nhất

Tệp `signal-course-search.store.ts`:

```ts
import { inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  patchState, signalStore, withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import {
  EMPTY, Subject, pipe, switchMap, takeUntil
} from 'rxjs';
import type { Course } from './course.model';

type Phase =
  | 'idle' | 'loading' | 'ready'
  | 'empty' | 'error' | 'cancelled';

interface SignalSearchState {
  readonly query: string;
  readonly items: ReadonlyArray<Course>;
  readonly phase: Phase;
  readonly error: string | null;
}

const initial: SignalSearchState = {
  query: '',
  items: [],
  phase: 'idle',
  error: null
};

export const SignalCourseSearchStore = signalStore(
  withState<SignalSearchState>(initial),

  withMethods((store, http = inject(HttpClient)) => {
    const cancel$ = new Subject<void>();
    let generation = 0;

    return {
      load: rxMethod<string>(
        pipe(
          switchMap(raw => {
            const mine = ++generation;
            const query = raw.trim();
            if (!query) {
              patchState(store, { ...initial });
              return EMPTY;
            }

            patchState(store, {
              query,
              items: [],
              phase: 'loading',
              error: null
            });

            return http.get<Course[]>('/api/courses', {
              params: { q: query }
            }).pipe(
              takeUntil(cancel$),
              tapResponse({
                next: courses => {
                  if (mine !== generation) return;
                  patchState(store, {
                    items: courses,
                    phase: courses.length ? 'ready' : 'empty',
                    error: null
                  });
                },
                error: () => {
                  if (mine !== generation) return;
                  patchState(store, {
                    items: [],
                    phase: 'error',
                    error: 'Không tải được khóa học.'
                  });
                }
              })
            );
          })
        )
      ),

      cancel(): void {
        if (store.phase() !== 'loading') return;
        ++generation;
        patchState(store, {
          phase: 'cancelled',
          error: null
        });
        cancel$.next();
      },

      clear(): void {
        ++generation;
        patchState(store, { ...initial });
        cancel$.next();
      }
    };
  })
);
```

Hàm `load` nhận **static command** `store.load('angular')`. Khi gắn Observable hoặc Signal input vào `rxMethod`, cần gọi ở injection context có lifecycle hợp lệ theo phiên bản NgRx; không tạo binding mới trong getter mỗi lần template render. Với GET của Store này, `switchMap` và `takeUntil` làm cleanup HTTP, `generation` guard callback lỗi thời.

### 16.2. Test SignalStore bằng Signals và HTTP

Tệp `signal-course-search.store.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SignalCourseSearchStore } from './signal-course-search.store';

describe('SignalCourseSearchStore contract', () => {
  let http: HttpTestingController;
  let store: InstanceType<typeof SignalCourseSearchStore>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        SignalCourseSearchStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    http = TestBed.inject(HttpTestingController);
    store = TestBed.inject(SignalCourseSearchStore);
  });

  afterEach(() => http.verify({ ignoreCancelled: true }));

  it('loading -> ready; không phụ thuộc số lần patchState', () => {
    store.load('angular');
    expect(store.phase()).toBe('loading');
    expect(store.query()).toBe('angular');

    http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'angular'
    ).flush([{ id: 'C-101', title: 'Angular' }]);

    expect(store.phase()).toBe('ready');
    expect(store.items().map(c => c.id)).toEqual(['C-101']);
  });

  it('Cancel hủy GET, sau đó Retry vẫn hoạt động', () => {
    store.load('angular');
    const pending = http.expectOne(req =>
      req.params.get('q') === 'angular'
    );

    store.cancel();
    expect(pending.cancelled).toBeTrue();
    expect(store.phase()).toBe('cancelled');

    store.load('angular');
    http.expectOne(req =>
      req.params.get('q') === 'angular'
    ).flush([]);

    expect(store.phase()).toBe('empty');
    expect(store.error()).toBeNull();
  });

  it('HTTP lỗi không giết rxMethod, query sau vẫn chạy', () => {
    store.load('angular');
    http.expectOne(req =>
      req.params.get('q') === 'angular'
    ).flush(
      { message: 'Unavailable' },
      { status: 503, statusText: 'Service Unavailable' }
    );
    expect(store.phase()).toBe('error');

    store.load('rxjs');
    http.expectOne(req =>
      req.params.get('q') === 'rxjs'
    ).flush([{ id: 'C-202', title: 'RxJS' }]);
    expect(store.phase()).toBe('ready');
    expect(store.items()[0].id).toBe('C-202');
  });
});
```

Test này quan sát **Signal values và HTTP subscriptions**, không assert `withMethods` phải dùng chính xác bao nhiêu `patchState` hay `tapResponse` callback. Nếu implementation thay đổi mà state transitions, error recovery và cancellation vẫn đúng, bộ test được thiết kế để còn giá trị.

### 16.3. Store scope là một phần hợp đồng

Nếu một component khai báo `providers:[SignalCourseSearchStore]`, Store instance có lifecycle thuộc component injector; `rxMethod` được gắn vào lifetime của Store. Khi destroy component, các subscriptions thuộc method được cleanup. Nếu khai báo `providedIn:'root'`, Store tồn tại suốt root app, **không tự hủy chỉ vì một component rời route**.

Một test lifecycle cần tạo **component host** có Store provider, gọi `store.load()`, giữ `HttpTestingController` request pending, destroy fixture và assert `pending.cancelled===true`. Không đủ chỉ assert `fixture.destroy()` không ném exception.

Nếu một component còn tự `http.get(...).subscribe(...)` ngoài `rxMethod`, cleanup tự động của rxMethod **không quản lý subscription ngoài ấy**. Khi đó cần `takeUntilDestroyed`, `toSignal`, `AsyncPipe` hoặc một owner teardown khác được test riêng.

## 17. Thiết kế test theo dữ liệu và bất biến, không theo source text

### 17.1. Table-driven tests cho nhiều tình huống cùng contract

Thay vì một test dài có quá nhiều nhánh, tách **hợp đồng nhiều input** thành các ca nhỏ cùng một test harness:

```ts
type SearchCase = {
  readonly input: string;
  readonly response: ReadonlyArray<Course>;
  readonly expectedKind: 'ready' | 'empty';
};

const cases: ReadonlyArray<SearchCase> = [
  {
    input: 'angular',
    response: [{ id: 'C-101', title: 'Angular' }],
    expectedKind: 'ready'
  },
  {
    input: 'none',
    response: [],
    expectedKind: 'empty'
  }
];

for (const spec of cases) {
  it('maps HTTP response to ' + spec.expectedKind, () => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const component = fixture.componentInstance;

    component.search(spec.input);
    http.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === spec.input
    ).flush(spec.response);

    expect(component.state().kind).toBe(spec.expectedKind);
    fixture.destroy();
  });
}
```

Đặt đoạn này **trong cùng `describe` của mục 10** để dùng `http` và `TestBed` setup, không copy độc lập nếu thiếu imports. Mục đích của table-driven test là tái sử dụng **hợp đồng** chứ không copy một danh sách operators vào expected.

### 17.2. Property/invariant testing thay vì snapshot implementation

Với một cache/map hoặc stream nhận nhiều command, có những tính chất luôn cần đúng:

- **No stale overwrite:** khi B đã được chọn sau A, kết quả cuối không thuộc A.
- **No post-destroy emissions:** sau khi owner destroy, không có subscriber UI nào được cập nhật bởi HTTP cũ.
- **Error recovery:** lỗi một GET không làm source lệnh vĩnh viễn chết.
- **One request per accepted command:** nếu đó là contract, một lệnh tạo đúng một HTTP request (trừ retry policy được định nghĩa).
- **No unauthorized cross-context state:** response context A không được commit vào state B.
- **Immutability:** reducer không sửa trực tiếp snapshot trước; selector memoization có input reference rõ.

Với một bộ sinh input/fuzz/property-based testing, có thể tạo nhiều chuỗi A→B→C, xen kẽ error/cancel và kiểm invariants. Nhưng tránh việc test chỉ tạo ngẫu nhiên không kiểm kết quả quan trọng; mọi lần lỗi phải có seed/case reproduction để debug.

### 17.3. Mô phỏng thứ tự đảo ngược mà không phụ thuộc thời gian thật

Một test race tốt **kiểm soát được khi nào response đến**:

```text
T0: send GET A -> giữ pending
T1: send GET B -> A must be cancelled
T2: flush GET B -> state ready B
T3: verify A không có quyền commit
```

Với HTTP đã cancel, không cần flush A. Nếu muốn chứng minh reducer từ chối **action lỗi thời từ nguồn khác**, trực tiếp dispatch `searchCompleted(A)` vào reducer test, như mục 12.1. Cách này kiểm đúng hai ranh giới độc lập mà không làm các HTTP test giả định một behavior của testing backend không có thật.

### 17.4. Phân loại fake, spy và mock theo boundary

| Công cụ | Dùng để kiểm | Rủi ro nếu lạm dụng |
| --- | --- | --- |
| `cold/hot` trong `TestScheduler` | Timeline input/output và subscription | Quá gắn vào frame nội bộ không thuộc contract |
| Spy `FindCourses` | Số lần gọi, query truyền vào | Chỉ spy method không chứng minh HTTP được hủy |
| `HttpTestingController` | URL/method/body, flush error, `cancelled` | Không chứng minh backend commit/rollback |
| Reducer unit test | Tiếp nhận/từ chối action, immutability | Không chứng minh effects đã hủy HTTP |
| Component fixture | Template, lifecycle, Angular change detection | Có thể quá nặng cho pure operator math |
| Deferred Promise | Kết quả trả muộn không hợp tác cancel | Không chứng minh network đã abort |
| Marble subscriptions | Subscribe/unsubscribe chính xác | Không suy ra resource ngoài Observable đã dừng |

Mock là công cụ để **kiểm soát input ở một ranh giới**, không phải thay thế toàn bộ hệ thống bằng spies rồi assert “spy A gọi spy B”, bỏ qua kết quả thật mà người dùng thấy.

### 17.5. Cần test `error`, `complete` hay unsubscribe?

Xem hợp đồng từng nguồn:

| Nguồn | Contract thường gặp | Test đáng có |
| --- | --- | --- |
| `HttpClient.get` | Một response rồi complete, hoặc error | 200 body, error, cancel |
| `FormControl.valueChanges` | Long-lived cho tới owner destroy | Value order, debounce, teardown |
| `interval`/polling | Phát lặp cho tới stop/destroy | Tần suất, không phát sau stop |
| `Subject` commands | Event stream sống theo owner | Click/Retry không bị dedupe ngoài ý muốn |
| `Promise` converted to Observable | Có thể không abort task gốc | Guard stale result, lifecycle policy |
| NgRx `Actions` | Long-lived global event stream | Một lỗi inner không terminate Effect |
| Angular `toSignal` | Snapshot từ Observable theo owner | Initial value, updates, cleanup |

Không test “`complete` phải luôn xảy ra” cho `FormControl.valueChanges` hoặc global `Actions`; chúng được thiết kế sống lâu. Với HTTP request đơn lẻ, test completion có thể có ý nghĩa. Với polling, test stop có ý nghĩa hơn một kỳ vọng complete tự phát.

### 17.6. Cùng một hợp đồng, hai implementation khác nhau

Đây là một cách trực quan để thấy **test không nên gắn với một operator cụ thể**. Hai hàm dưới cùng thực hiện latest-wins đối với các lookup Observable:

```ts
import {
  Observable, map, switchAll, switchMap
} from 'rxjs';

type Latest = (
  commands: Observable<string>,
  lookup: (query: string) => Observable<string>
) => Observable<string>;

const implementations: ReadonlyArray<{
  readonly name: string;
  readonly run: Latest;
}> = [
  {
    name: 'switchMap',
    run: (commands, lookup) =>
      commands.pipe(switchMap(query => lookup(query)))
  },
  {
    name: 'map rồi switchAll',
    run: (commands, lookup) =>
      commands.pipe(
        map(query => lookup(query)),
        switchAll()
      )
  }
];
```

Cả hai có thể được chạy **qua cùng một bộ kiểm thử contract**:

```ts
import { TestScheduler } from 'rxjs/testing';

for (const implementation of implementations) {
  it(implementation.name + ': A bị hủy khi B đến', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const commands = hot('-a---b--------|', {
        a: 'A', b: 'B'
      });
      const requestA = cold('-------x|', { x: 'A-result' });
      const requestB = cold('--y|', { y: 'B-result' });

      const results = implementation.run(
        commands,
        query => query === 'A' ? requestA : requestB
      );

      expectObservable(results).toBe('-------y------|', {
        y: 'B-result'
      });
      expectSubscriptions(requestA.subscriptions).toBe('-^---!');
      expectSubscriptions(requestB.subscriptions).toBe('-----^--!');
    });
  });
}
```

**Điều test chứng minh:** cả hai implementation đều unsubscribe A tại frame 5, subscribe B và chỉ phát kết quả B ở frame 7. Test **không** assert “implementation phải là `switchMap`”; vì thế refactor từ `switchMap` sang `map + switchAll` không làm suite fail nếu semantics không đổi.

Ví dụ này kiểm **riêng hợp đồng latest-wins của flattening**; nó chưa có loading/error/timeout như `searchStates` ở mục 5. Một implementation ứng dụng thực cần chạy **toàn bộ các hợp đồng liên quan**, không được viện cớ hai cách flattening tương đương để bỏ error recovery/lifecycle tests.

## 18. Khi nào dùng `TestScheduler`, `fakeAsync` và HTTP testing?

### 18.1. Lựa chọn dựa trên yêu cầu, không theo framework ưa thích

| Yêu cầu test | Công cụ ưu tiên | Lý do |
| --- | --- | --- |
| `debounceTime`/`delay`/`retryWhen` thuần RxJS | `TestScheduler.run` | Điều khiển virtual subscriptions/timing |
| Thay query A→B hủy cold Observable | `TestScheduler` + `expectSubscriptions` | Kiểm teardown chính xác |
| Angular FormControl + DOM + timers | `fakeAsync/tick` nếu test setup hỗ trợ | Kiểm tương tác Angular và thời gian giả |
| GET thực từ `HttpClient`, cancel/reset | `HttpTestingController` | Xem URL/status, flush và cancel |
| Reducer ignore stale action | Gọi reducer trực tiếp | Không cần DI, network hay scheduler |
| NgRx Effect + Store + HTTP | `TestBed`, `provideStore`, `provideEffects`, `HttpTestingController` | Kiểm wiring async boundary |
| `toSignal` component destroy | Component fixture + HTTP test | Kiểm cleanup theo injector |
| Backend thực, ETag/permissions | API/E2E/security tests | Client mock không chứng minh server |

### 18.2. Không dùng nhiều “đồng hồ” trong một test nếu không cần

Một test có thể bị flaky khi trộn `jasmine.clock()`, `fakeAsync/tick`, `TestScheduler` và timers thật mà không quản lý rõ clock owner. Hãy dùng **một đồng hồ ảo thích hợp cho boundary đang test**:

- Pure RxJS: `TestScheduler.run` với các marbles và scheduler injection.
- Angular component: `fakeAsync/tick` nếu dùng zone-based fake timers; hoặc utilities phù hợp setup zoneless.
- HTTP: `HttpTestingController.flush` để điều khiển response, thường không cần timer nếu không có debounce/retry delay.

Khi dùng `retry({delay:...})` hoặc `timeout`, đừng để test ngủ thời gian thật; truyền scheduler hoặc đặt marble source theo thời gian ảo. Nếu code dùng trực tiếp `Date.now()` ngoài scheduler, phải có clock abstraction để test deterministic.

### 18.3. Không lạm dụng snapshot cả Observable implementation

Một snapshot các operator được string hóa có thể đổi khi nâng cấp RxJS hoặc refactor, dù behavior không đổi. Snapshot dữ liệu **người dùng nhìn thấy** hoặc state machine ở ranh giới có ý nghĩa hơn. Nếu cần xem chi tiết operator để chẩn đoán, đó là **developer diagnostic**, không phải nguồn chân lý cho acceptance test.

## 19. Những anti-pattern và cách sửa test

### 19.1. Bảng chẩn đoán

| Anti-pattern/triệu chứng | Vì sao test yếu hoặc sai | Hợp đồng cần kiểm thay thế |
| --- | --- | --- |
| Đọc source assert có `switchMap` | Không biết GET nào thật sự bị hủy | Input A/B, A unsubscribed và B commit |
| Spy số lần `map`/`filter` chạy | Gắn với implementation và từng emission trung gian | Input hợp lệ → output đúng |
| Chỉ kiểm final `items` | Có thể bỏ qua loading/teardown/error | State trace + HTTP subscriptions |
| Một mega-test bao phủ mọi đường | Khó xác định vì sao fail, dễ che nhánh | Chia hợp đồng theo từng boundary |
| Test `setTimeout(...,300)` thật | Chậm, race theo máy CI | `TestScheduler`/`fakeAsync` |
| Dùng sai `hot` cho HTTP cold | Subscription timeline không phản ánh GET | `cold` theo lần subscribe |
| Chỉ assert một marble output | Không chứng minh resource teardown | `expectSubscriptions` nếu cancel là contract |
| Assert frame chính xác dù UX không cần | Fail khi refactor scheduling hợp lệ | Kiểm order và thời hạn có ý nghĩa |
| Không test `error` | Outer stream có thể chết sau HTTP đầu | Error → request tiếp thành công |
| Catch mọi lỗi thành `[]` | 503 bị hiểu thành “không có kết quả” | `empty` và `error` khác nhau |
| Test `EMPTY` như `of([])` | Bỏ sót complete không có next | Complete-without-value policy |
| Không test `NEVER` | Loading có thể kẹt vô hạn | Timeout/Cancel/destroy |
| Assert retry với query khác | Không phát hiện dedupe chặn Retry cùng query | Gửi cùng query hai lần |
| Test debounce nhưng không test Retry | Đặt `distinctUntilChanged` sai scope | Typing dedupe, Retry luôn là command |
| Test Cancel chỉ xem label UI | HTTP vẫn pending, callback có thể tới muộn | `TestRequest.cancelled` + state |
| Gọi `http.verify({ignoreCancelled:true})` rồi tin đã hủy | Flag bỏ qua request canceled, không tự assert | Kiểm trực tiếp `pending.cancelled` |
| `expectNone('/api/courses')` với query params | Matcher có thể bỏ sót URL có `?q=...` | Predicate `req.url` và `req.params` |
| Gọi `flush` trước assert loading | Không chứng minh trạng thái đang chờ | Assert khi GET còn pending |
| Dùng Promise chờ thật trong unit test | Không control được thứ tự resolve | Deferred Promise |
| Thấy UI không update rồi kết luận task đã abort | Có thể chỉ guard stale callback | Test AbortSignal/unsubscribe riêng |
| Chỉ test Effect, không test reducer | Action stale khác nguồn có thể ghi đè | Request identity/epoch guard |
| Chỉ test reducer, không test Effect | HTTP cũ vẫn dùng network | HttpTestingController cancel |
| Assert subscribe count bằng spy vào operator | Không chứng minh HttpClient cold behavior | Quan sát số GET thật tại backend giả |
| Tạo `toSignal` trong getter và test snapshot cuối | Có thể tạo nhiều subscriptions | Test số GET + destroy lifecycle |
| Dùng `switchMap` cho POST rồi coi như rollback | Server có thể đã commit | Mutation policy và backend idempotency |
| Test NgRx Store nhưng không xét auth context | Request ID có thể trùng phiên khác | Context key/epoch + reset |
| Kết quả B đúng nhưng A vẫn chạy | Thiếu cleanup nhưng state may still be correct | Teardown invariant nếu yêu cầu |
| Marble pass nhưng integration fail | DI/interceptor/URL/provider wiring sai | HTTP/Angular integration tests |
| E2E pass ngẫu nhiên | Timing của mạng tình cờ thuận lợi | Deterministic race tests + E2E hợp đồng |
| Chỉ assert `complete` khi unsubscribe | Trộn notification cuối và consumer teardown | Test `completeCount===0`, teardown được gọi |

### 19.2. Đặt tên test bằng hành vi

So sánh:

```ts
// Không tốt:
it('uses switchMap and catchError', () => { /* ... */ });
it('calls pipe twice', () => { /* ... */ });

// Tốt:
it('hủy GET A khi query B đến trước khi A hoàn tất', () => { /* ... */ });
it('HTTP 503 không làm mất khả năng Retry cùng query', () => { /* ... */ });
it('HTTP 200 [] chuyển empty, không báo error', () => { /* ... */ });
it('component destroy hủy HTTP chưa trả', () => { /* ... */ });
it('action success phiên cũ không commit vào phiên mới', () => { /* ... */ });
```

Tên test nên trả lời: **hành vi nào bị phá nếu test fail?**. Nếu câu trả lời là “đã đổi từ một operator sang operator khác” mà không chỉ ra ảnh hưởng quan sát được, tên và assertions có thể đang quá phụ thuộc implementation.

### 19.3. Kiểm thử không nên tạo side effect ngoài ý định

Test pure RxJS:

```ts
// Sai khi gọi subscribe nhiều lần chỉ để debug:
const output$ = searchStates(commands$, lookup);
output$.subscribe(console.log);
output$.subscribe(value => results.push(value));
```

Mỗi subscription lên một cold pipeline có thể kích hoạt lại HTTP. Nếu một test muốn quan sát trace, dùng **một subscription** hoặc `expectObservable`; nếu muốn test multicast/caching, tạo test riêng nêu rõ contract share, có `shareReplay`/cache policy và assert số subscription mong muốn.

Tương tự, `toSignal` và `AsyncPipe` mỗi thứ có thể subscribe Observable nếu dùng đồng thời cho cùng nguồn cold không chia sẻ; test cần phát hiện duplicate GET ở boundary HttpClient khi đó là rủi ro sản phẩm.

### 19.4. Khi nào test biết quá nhiều về implementation?

Một dấu hiệu là test phải sửa hàng loạt expected marbles mỗi khi bạn **tách function**, **đổi tên operator**, **đưa debounce vào FormControl facade** hoặc **thay một `map` bằng `scan`** nhưng UX không đổi. Hãy chuyển assertions lên ranh giới:

```text
UI command      -> state transitions
FormControl     -> accepted search commands
HttpClient      -> HTTP request + cancellation
NgRx Effect     -> success/failure action semantics
Reducer         -> state acceptance and invariants
Component owner -> teardown on destroy
```

Không phải mọi refactor đều giữ nguyên timing. Nếu thay đổi dẫn tới UX chờ khác 300 ms đã quy định, test timing **được phép fail**. Mục tiêu là **không fail vì chi tiết vô nghĩa**, chứ không phải viết test dễ dãi pass mọi thay đổi.

## 20. Quy trình review một PR RxJS theo hợp đồng

### 20.1. Trước khi viết code

1. Mô tả nguồn input: event hay state? Có thể emit cùng giá trị nhiều lần không?
2. Ghi rõ trạng thái đầu, trung gian và terminal mà consumer quan sát.
3. Xác định concurrency policy: latest-wins, drop, queue hay parallel.
4. Quy định thế nào là empty, error, timeout và Cancel.
5. Xác định owner: component, route, root service hay feature Store; có context/session reset không?
6. Định nghĩa các mốc thời gian có giá trị nghiệp vụ (debounce/timeout/backoff), không chốt mọi frame nội bộ.

### 20.2. Trong lúc triển khai

1. Viết **một test fail được** cho mỗi hợp đồng quan trọng, đặc biệt race A/B.
2. Dùng `TestScheduler` với nguồn cold/hot được kiểm soát cho logic RxJS thuần.
3. Dùng `HttpTestingController` cho số request và teardown phía HttpClient.
4. Dùng reducer tests cho stale action/identity guard, không rely duy nhất trên cancellation của Effect.
5. Kiểm cả empty, lỗi, Retry, Cancel, destroy và input rỗng.
6. Dọn subscriptions/timers của test, tránh state leak giữa các `it`.

### 20.3. Trước khi merge

1. **Giả định refactor:** nếu đổi `switchMap` thành `mergeMap` sai, test latest-wins có fail không?
2. Nếu bỏ `catchError` inner, test error-then-retry có fail không?
3. Nếu bỏ `takeUntilDestroyed` hoặc provider scope sai, test lifecycle có fail không?
4. Nếu chỉ còn response `[]`, UI có báo empty hay error?
5. Nếu HTTP 503 rồi cùng query Retry, có request thứ hai?
6. Nếu result action của user A về sau logout, reducer có reject không?
7. Nếu dùng `http.verify({ignoreCancelled:true})`, đã assert `cancelled` ở những test yêu cầu cancel?
8. Có test nào chỉ kiểm tên operator hoặc quá khóa implementation không?

### 20.4. Một hình ảnh về các tầng tin cậy

```mermaid
flowchart TD
  A[Hợp đồng sản phẩm: Given / When / Then] --> B[Pure RxJS tests: values, time, subscriptions]
  A --> C[Angular HTTP tests: URL, status, cancellation]
  A --> D[NgRx / SignalStore tests: state transitions]
  A --> E[Lifecycle tests: owner destroy / logout]
  C --> F[API / E2E tests: backend rights and transactions]
  D --> F
  B --> G[Refactor implementation without breaking contract]
  C --> G
  D --> G
  E --> G
```

**Khác biệt cốt lõi:** các test ở tầng dưới làm rõ **điều người dùng/consumer được bảo đảm**. Chúng không buộc mọi implementation phải có cùng shape `pipe`. Một số constraints kỹ thuật (không leak HTTP, giới hạn concurrency) cũng là contract nếu được ghi rõ, dù người dùng không nhìn thấy trực tiếp.

## 21. Bài tập thực hành

### Bài 1 — Viết contract trước khi nhìn source

Cho một màn hình Course Search có `query`, `state`, nút Retry và GET `/api/courses?q=...`. Viết **Given–When–Then** cho sáu trường hợp: query whitespace, GET pending, GET trả `[Course]`, GET trả `[]`, HTTP 503, Retry cùng query sau lỗi. Với mỗi trường hợp, nêu **giá trị output/state** và **side effect HTTP** cần hoặc không cần xảy ra. Không được yêu cầu một operator cụ thể trong Then.

### Bài 2 — Đọc marble và subscription timeline

Cho:

```text
queries:     -a---b---------|
requestA:    --------x|   (cold, x là data A)
requestB:    --y|         (cold, y là data B)
```

Giả sử hợp đồng latest-wins và mỗi query phát `loading` ngay. Tính frame subscribe/unsubscribe A và B, frame output `loading(A)`, `loading(B)`, `ready(B)` và frame outer stream complete. Vì sao test chỉ kiểm `ready(B)` là chưa đủ?

### Bài 3 — Sửa một test sao chép operator

Test hiện tại:

```ts
expect(sourceText).toContain('switchMap(');
expect(sourceText).toContain('catchError(');
```

Hãy viết lại thành hai test hành vi độc lập. Với mỗi test, nêu input giả, kết quả mong muốn, và công cụ (`TestScheduler` hoặc `HttpTestingController`). Giải thích ít nhất hai implementation sai có thể pass test cũ.

### Bài 4 — Empty completion, empty payload và never

Một API adapter có thể trả:

```ts
of([])  // một next chứa mảng rỗng
EMPTY   // chỉ complete
NEVER   // không next/error/complete
```

Nếu contract quy định `[]` → `empty`, complete không next → `error`, NEVER quá 5 frame → `error`, hãy nêu cách dùng `throwIfEmpty` và `timeout`, rồi mô tả ba tests riêng. Vì sao không thể chỉ assert `items.length===0`?

### Bài 5 — Lỗi đầu tiên và khả năng phục hồi

GET `angular` trả 503; sau đó người dùng gửi `rxjs` và GET thành công. Hãy viết expected state trace. Nếu `catchError` đặt ngoài `switchMap` khiến source command complete sau lỗi đầu, test nào phải fail? Có cần assert outer `complete` không mong đợi không?

### Bài 6 — Debounce typing khác Retry

FormControl phát `'a'` ở frame 1, `'ang'` ở frame 3, `'angular'` ở frame 8. Debounce 3 frames. Ghi các emission ổn định và frame tương ứng. Sau đó user bấm Retry `'angular'` khi HTTP trước vừa lỗi: lệnh Retry có được phép bị loại bởi `distinctUntilChanged` không? Nên đặt deduplication ở đâu?

### Bài 7 — Đọc nguyên nhân bug từ test chỉ có final state

Một test:

```ts
search('angular');
search('rxjs');
flushRxjs([{ id: 'R-1', title: 'RxJS' }]);
expect(items()).toEqual([{ id: 'R-1', title: 'RxJS' }]);
```

Test này có thể pass dù HTTP `angular` vẫn pending. Hãy bổ sung assertions để chứng minh **cancellation** và **loading trong lúc B pending**. Nêu test khác cần viết để đảm bảo không có nhiều subscription khi component destroy.

### Bài 8 — HttpTestingController với query parameters

Viết test Angular/NgRx dùng `provideHttpClient` + `provideHttpClientTesting` để:

1. Gửi GET `/api/courses?q=angular`.
2. Giữ request A pending.
3. Gửi GET `?q=rxjs`.
4. Assert request A `cancelled===true`.
5. Flush B, assert state thuộc B.

Vì sao `http.expectNone('/api/courses')` có thể khiến test về số request bị sai? Viết predicate an toàn.

### Bài 9 — `unsubscribe`, `complete` và `finalize`

Một Observable emit `1` rồi không complete; consumer unsubscribe sau đó. Hãy dự đoán số lần gọi `next`, `complete`, teardown và `finalize`. Viết unit test kiểm các số lần. Có phải unsubscribe HTTP nghĩa là backend rollback giao dịch hay không?

### Bài 10 — Loading bị `finalize` của A ghi đè

Pipeline sai:

```ts
queries$.pipe(
  tap(() => setLoading(true)),
  switchMap(query =>
    http.search(query).pipe(
      finalize(() => setLoading(false))
    )
  )
);
```

Với A pending rồi B đến, giải thích **thứ tự callback** dẫn tới spinner có thể tắt sai. Đề xuất test giữ B pending và implementation sửa theo request generation/phase. Vì sao assert state sau khi B đã complete không đủ?

### Bài 11 — Concurrency contract của nút Submit

Nút Submit được bấm A tại frame 1, B tại frame 3 (A vẫn pending), C tại frame 8 (A đã complete ở frame 6). Contract: **bỏ B, xử lý A rồi C**. Chọn operator thường dùng, viết expected outputs nếu mỗi save emit sau 4 frames, và nêu một nguy cơ nghiệp vụ vẫn còn dù client bỏ B.

### Bài 12 — Reducer từ chối kết quả lỗi thời

State ban đầu `activeRequestId=11`, `query='angular'`, `phase='loading'`. Action mới `searchRequested({requestId:12,query:'rxjs'})` đến. Sau đó một adapter cũ dispatch `searchCompleted({requestId:11,query:'angular',courses:[A]})`. Viết rule của reducer và assertion để chứng minh action cũ không sửa state. Test này chứng minh được HTTP A đã hủy chưa?

### Bài 13 — Đổi user với requestId trùng

User A gửi request `id=1,q=angular`; logout rồi user B cũng gửi request `id=1,q=angular`. Action result A trả muộn. Vì sao chỉ so `id/query` là chưa đủ? Thiết kế `contextKey/sessionEpoch` và unit test từ chối result A, kể cả khi ID và query giống nhau. Nêu kiểm thử backend vẫn cần làm.

### Bài 14 — Promise không hỗ trợ AbortSignal

Một SDK trả Promise `load(A)` không hỗ trợ abort. Người dùng đổi sang B; Promise A resolve sau B. Bạn không thể hủy task gốc bằng `unsubscribe`. Hãy viết deferred Promise fake để chứng minh UI chỉ commit B bằng generation token. Nếu API hỗ trợ `AbortSignal`, bổ sung một assertion nào để kiểm abort?

### Bài 15 — Review PR dưới góc nhìn refactor-resilience

Một PR thay pipeline:

```ts
debounceTime(300),
distinctUntilChanged(),
switchMap(...)
```

thành facade tách typing stream và Retry command, có thể dùng một adapter khác để hủy GET cũ. Bộ test cũ kiểm **chuỗi operators bằng text snapshot** và fail dù UX vẫn đúng. Hãy đề xuất một **ma trận tests 3 tầng** (pure RxJS, Angular/HTTP, reducer/SignalStore), nêu ít nhất 8 hợp đồng cần giữ và 3 thay đổi sai mà suite phải phát hiện. Chỉ ra đâu là yêu cầu timing thật và đâu chỉ là cấu trúc nội bộ.

## 22. Đáp án gợi ý và cách tự đối chiếu

### Bài 1 — Hợp đồng không nêu operator

1. **Whitespace:** Given chưa có GET; When gửi `'   '`; Then `idle`, zero HTTP requests.
2. **GET pending:** When tìm `angular`; Then `loading(angular)` ngay và một GET `q=angular`, chưa có `ready/empty/error`.
3. **Có dữ liệu:** When GET 200 trả `[C-101]`; Then `ready(angular,[C-101])`, spinner tắt.
4. **Rỗng:** When GET 200 trả `[]`; Then `empty(angular)`, không phải `error`.
5. **HTTP 503:** When request lỗi; Then `error(angular,message an toàn)`, không nhận data giả `[]` như thành công.
6. **Retry cùng query:** When user bấm Retry `angular` sau 503; Then một GET **mới** được phát, state vào `loading` và có thể hoàn tất thành `ready/empty`.

Các Then được viết theo output/HTTP observable behavior, không ép một chuỗi `pipe`.

### Bài 2 — Timeline latest-wins

`a` phát frame 1, `b` frame 5. GET A `--------x|` từ frame 1 đáng ra phát x tại frame 9, nhưng B đến frame 5 và A bị unsubscribe trước đó. GET B `--y|` subscribe frame 5, phát y frame 7, complete frame 8. Luồng output:

```text
frame 1: loading(A)
frame 5: loading(B)
frame 7: ready(B)
frame 15: outer stream complete
```

Subscription marbles:

```text
A: -^---!
B: -----^--!
```

Chỉ kiểm `ready(B)` chưa chứng minh A unsubscribed; nếu A vẫn pending thì vẫn dùng network/tài nguyên và có thể gây regression ở trường hợp A trả muộn khác.

### Bài 3 — Sửa test source text

**Test 1: cancellation**

Given query A pending; When B đến; Then A subscription kết thúc trước khi A phát, B phát `ready(B)`. Dùng `TestScheduler.expectSubscriptions` hoặc `HttpTestingController.cancelled`.

**Test 2: error recovery**

Given A lỗi 503; When B được gửi sau đó; Then `error(A)` rồi `loading(B)/ready(B)`, stream vẫn sống. Dùng cold `--#` cho A, cold `--x|` cho B.

Test cũ có thể pass khi `switchMap` bọc sai nguồn (HTTP vẫn chạy độc lập), hoặc `catchError` nằm ngoài outer source và làm Effect complete sau lỗi đầu. Nó cũng fail vô cớ khi implementation đổi sang cơ chế cancellation khác vẫn đúng.

### Bài 4 — Ba loại “rỗng”

`of([])` phát một mảng rỗng → `empty`; `EMPTY` complete không next → `throwIfEmpty` tạo lỗi → `error`; `NEVER` không phát → `timeout({first:5,scheduler})` tạo lỗi sau 5 frames → `error` và unsubscribe. Test riêng:

```ts
it('of([]) -> empty', () => { /* next([]), expect empty */ });
it('EMPTY -> error', () => { /* no next, expect error */ });
it('NEVER -> timeout error', () => { /* expect teardown */ });
```

`items.length===0` có thể đúng ở `idle/loading/empty/error`, không thể phân biệt các trạng thái này.

### Bài 5 — Lỗi không làm outer stream chết

Expected:

```text
loading(angular)
error(angular, safeMessage)
loading(rxjs)
ready(rxjs, [Course])
```

Test A lỗi rồi B thành công bắt buộc fail nếu outer stream complete sau lỗi đầu; có thể assert bằng `expectObservable` có timeline chứa cả B và completion đúng thời điểm khi command stream đã complete. Không cần đòi inner HTTP error “hoàn tất thành công”; error của inner được chuyển thành một **state next** trong outer.

### Bài 6 — Debounce không chặn Retry

Input frames: `a` 1, `ang` 3, `angular` 8. Debounce 3 frames → `ang` phát ở frame 6, `angular` phát frame 11. `a` bị loại vì chưa ổn định đủ lâu.

Sau khi `angular` lỗi và user bấm Retry, command `'angular'` vẫn **phải phát lại**; không đặt `distinctUntilChanged` vào nguồn gộp cả Retry. Chỉ dedupe/debounce `FormControl.valueChanges`, còn Retry gọi `search('angular')` riêng. Test Retry cùng query xác nhận hai lần gọi API.

### Bài 7 — Chỉ final state chưa đủ

Thêm:

```ts
const requestA = http.expectOne(req =>
  req.url === '/api/courses' &&
  req.params.get('q') === 'angular'
);

search('rxjs');
expect(requestA.cancelled).toBeTrue();
expect(state().kind).toBe('loading');
expect(state().query).toBe('rxjs');
```

Test lifecycle khác: giữ GET B pending, destroy component, expect `pendingB.cancelled===true`. Nếu component root service vẫn có subscription riêng, cần kiểm owner và teardown tương ứng; không kết luận toàn bộ network app đã dừng.

### Bài 8 — HTTP matcher đúng

`provideHttpClient()` rồi `provideHttpClientTesting()`. Ví dụ:

```ts
store.search('angular');
const a = http.expectOne(req =>
  req.method === 'GET' &&
  req.url === '/api/courses' &&
  req.params.get('q') === 'angular'
);

store.search('rxjs');
expect(a.cancelled).toBeTrue();

http.expectOne(req =>
  req.method === 'GET' &&
  req.url === '/api/courses' &&
  req.params.get('q') === 'rxjs'
).flush([{ id: 'C-202', title: 'RxJS' }]);

expect(store.state().kind).toBe('ready');
```

Tên `store.search/store.state` ở đoạn này là interface giả định của app đang test; với `CourseSearchComponent` thực trong mục 9–10, gọi `component.search(...)` và đọc `component.state()`. Predicate `req.url===...` không bỏ sót requests có query string như so chuỗi URL trần.

### Bài 9 — Teardown nhưng không phải complete

Nguồn emit 1; observer `nextCount=1`, `completeCount=0`. Sau consumer unsubscribe, `teardownCount=1` và nếu có `finalize` thì `finalizeCount=1`. Gửi `next(2)` sau unsubscribe không đến observer. `unsubscribe` phía client không xác nhận server rollback giao dịch; backend có thể đã commit POST trước đó.

### Bài 10 — Finalize ghi đè loading

Khi B đến, `tap` đặt `loading=true` **trước** khi `switchMap` hủy A; `finalize(A)` chạy và đặt false. B đang pending nhưng spinner có thể tắt. Sửa: đặt loading **bên trong projection switchMap** sau cleanup A; terminal state do result/error thuộc current generation cập nhật. Test giữ B pending và assert state vẫn `loading(B)`, không chỉ assert sau B success, vì bug có thể chỉ tồn tại trong khoảng chờ.

### Bài 11 — Submit chống double-click

`exhaustMap` thường phù hợp với hợp đồng “B đến khi A pending thì bị bỏ”. Với A frame 1, B frame 3, C frame 8 và inner phát sau 4 frames:

```text
submit(A): subscribe 1 -> next A tại 5 -> complete 6
submit(B): bị bỏ
submit(C): subscribe 8 -> next C tại 12 -> complete 13
```

Expected output:

```text
-----a------c--|
```

Nguy cơ còn lại: sau refresh tab hoặc gửi từ thiết bị khác, backend vẫn có thể nhận double submit; cần idempotency/transaction guard nếu nghiệp vụ yêu cầu.

### Bài 12 — Guard reducer

Rule:

```ts
if (
  action.requestId !== state.activeRequestId ||
  action.query !== state.query
) {
  return state;
}
```

Assertion sau khi dispatch B và success A:

```ts
expect(afterOldAction).toBe(stateAfterB);
expect(afterOldAction.query).toBe('rxjs');
expect(afterOldAction.phase).toBe('loading');
expect(afterOldAction.items).toEqual([]);
```

Unit reducer test chỉ chứng minh **state không nhận action cũ**, không chứng minh HTTP A đã unsubscribe. Việc đó phải kiểm tại Effect/HttpClient boundary.

### Bài 13 — Token cùng ID nhưng khác user

Thêm `contextKey` và `sessionEpoch` vào identity:

```ts
interface Key {
  id: number;
  query: string;
  contextKey: string;
  epoch: number;
}

function matches(a: Key, b: Key): boolean {
  return a.id === b.id &&
    a.query === b.query &&
    a.contextKey === b.contextKey &&
    a.epoch === b.epoch;
}

const a = {
  id: 1, query: 'angular',
  contextKey: 'T1:U1', epoch: 4
};
const b = {
  id: 1, query: 'angular',
  contextKey: 'T2:U2', epoch: 5
};
expect(matches(a, b)).toBeFalse();
```

Đây là cách ngăn state A bị gắn sang B khi client đã chuyển phiên. Backend vẫn cần test xác thực token, tenant permissions, xử lý SSR/CDN/service worker cache đúng phạm vi; `contextKey` không phải credential.

### Bài 14 — Deferred Promise

Một implementation testable:

```ts
let generation = 0;
let committed: string | null = null;

async function load(
  source: () => Promise<string>
): Promise<void> {
  const mine = ++generation;
  const result = await source();
  if (mine === generation) committed = result;
}

const a = deferred<string>();
const b = deferred<string>();

const pA = load(() => a.promise);
const pB = load(() => b.promise);

b.resolve('B');
await pB;
a.resolve('A');
await pA;

expect(committed).toBe('B');
```

`deferred` là helper của mục 15.1. Không Promise nào tự dừng vì generation đổi; code chỉ ngăn commit cũ. Nếu API hỗ trợ abort:

```ts
controller.abort();
expect(controller.signal.aborted).toBeTrue();
```

Và test API fake/network adapter phải chứng minh nó thực sự **tôn trọng AbortSignal**, không chỉ nhận một biến tên `signal` rồi bỏ qua.

### Bài 15 — Ma trận tests chịu được refactor

Một ma trận mẫu:

| Tầng | Hợp đồng | Test |
| --- | --- | --- |
| Pure RxJS | Query whitespace → idle, không lookup | `TestScheduler` + spy lookup |
| Pure RxJS | A→B: A unsubscribed, B ready | Marble + `expectSubscriptions` |
| Pure RxJS | HTTP error → error, B tiếp tục | Error-then-recovery |
| Pure RxJS | `[]` khác `EMPTY`/`NEVER` | Empty/error/timeout |
| Pure RxJS | Typing debounce 300 ms | Virtual time policy |
| Angular/HTTP | URL/params chính xác, một GET cho command | `HttpTestingController` |
| Angular/HTTP | Destroy component hủy HTTP | Component fixture + `cancelled` |
| Angular/HTTP | Retry cùng query gửi GET mới | FormControl + Retry event |
| NgRx/SignalStore | Loading/ready/error transition | Reducer hoặc Signal values |
| NgRx/SignalStore | Result action stale không commit | Reducer request identity guard |
| NgRx/SignalStore | Context A result không vào B | Context epoch/unit test |

Ba thay đổi sai suite phải bắt:

1. `switchMap` → `mergeMap` cho latest-wins làm A không hủy; teardown test fail.
2. Đưa `distinctUntilChanged` vào command chung khiến Retry cùng query bị bỏ; Retry test fail.
3. Đặt `catchError` ngoài stream làm source chết sau lỗi; test error-then-B fail.

**Timing là contract thật** nếu UX quy định debounce 300 ms, timeout 10 giây hoặc không có HTTP trước khi input ổn định; khi đó test được phép khóa timing/giới hạn. Ngược lại, tên/chỗ đặt helper `map`, số `patchState`, thứ tự textual của những operators có thể refactor mà không đổi hành vi là **chi tiết implementation**, không nên snapshot thành tiêu chí chấp nhận.

## 23. Tổng kết: test phải bảo vệ điều gì?

### 23.1. Mười nguyên tắc ghi nhớ

1. **Bắt đầu bằng hành vi:** viết Given–When–Then cho input, output, lỗi, completion và cancellation; **không bắt đầu bằng danh sách operators**.
2. **Quan sát đúng ranh giới:** marble cho thời gian/notifications; HTTP testing cho URL/cancel; reducer cho state acceptance; component fixture cho UI/lifecycle.
3. **Hợp đồng latest-wins gồm cả teardown nếu đã cam kết:** `ready B` đúng chưa chứng minh GET A bị hủy; cần `expectSubscriptions` hoặc `TestRequest.cancelled`.
4. **Phân biệt `[]`, `EMPTY`, `NEVER` và HTTP error:** một mảng rỗng là giá trị; complete không next và chờ vô hạn là các tình huống khác.
5. **Lỗi một request không được giết source command dài hạn:** kiểm `error(A) → loading(B) → ready(B)` để phát hiện catch sai scope.
6. **Retry là event:** cùng query có thể là command mới; typing dedupe không được chặn Retry.
7. **Loading phải được kiểm trong lúc request pending:** không chỉ assert sau khi `flush`; chú ý cleanup/finalize của A khi B bắt đầu.
8. **Unsubscribe ≠ complete ≠ server rollback:** test resource cleanup theo đúng tầng; Promise/server task có thể không hợp tác cancel.
9. **State phải có identity:** requestId/query, và khi dữ liệu theo user/tenant phải bổ sung context/epoch để tránh response cũ commit vào phiên mới.
10. **Một test có giá trị khi nó fail với một lỗi nghiệp vụ có thật nhưng vẫn pass sau refactor hợp lệ.** Thử “thay `switchMap` bằng `mergeMap` sai”, “bỏ catch inner” hoặc “bỏ teardown” để đánh giá sức bắt lỗi.

### 23.2. Checklist ngắn khi viết một test mới

| Câu hỏi | Dấu hiệu test tốt |
| --- | --- |
| Người dùng/consumer nhận được bảo đảm gì? | Test name nói rõ input → observable behavior |
| Kiểm value, error, complete hay unsubscribe? | Chọn đúng notification và lifecycle |
| Cần thời gian chính xác hay chỉ thứ tự? | Không khóa frame không thuộc yêu cầu |
| Nếu lookup trả `[]`, `EMPTY`, `NEVER` hoặc error thì sao? | Có ca kiểm hoặc policy rõ |
| Nếu A và B chồng nhau? | Test concurrency và stale-result semantics |
| Nếu user bấm Retry cùng query? | Command mới không bị dedupe nhầm |
| Nếu Cancel/destroy? | Assert teardown ở owner đúng |
| Nếu backend không hợp tác abort? | Có request token và test result guard |
| Nếu đổi user/tenant? | Context+epoch và reset được kiểm |
| Có thể thay helper/operator mà giữ UX? | Test không fail vì text/shape implementation |
| Một test pass nhưng vẫn có 2 GET trùng được không? | Kiểm số subscriptions ở boundary HTTP |
| Test có deterministic không? | Virtual scheduler, controlled `flush`, deferred Promise |

### 23.3. Bản đồ lựa chọn test

```text
YÊU CẦU HÀNH VI
      |
      +-- Thời gian / thứ tự next-error-complete?
      |        -> TestScheduler.run + expectObservable
      |
      +-- Resource A có được unsubscribe khi B đến?
      |        -> expectSubscriptions
      |        -> HttpTestingController.cancelled (khi dùng HttpClient)
      |
      +-- Request thực dùng URL/query đúng? Có HTTP trùng?
      |        -> HttpTestingController.expectOne/expectNone
      |
      +-- State đã vào loading trước response?
      |        -> TestBed/Signals/NgRx state khi request pending
      |
      +-- Action cũ có bị reducer từ chối?
      |        -> Reducer unit test với token/context/epoch
      |
      +-- Angular component đã cleanup?
      |        -> Fixture.destroy + pending HTTP cancelled
      |
      +-- Promise không hỗ trợ hủy?
      |        -> Deferred Promise + generation guard
      |
      +-- Server thật có quyền/idempotency/transaction đúng?
               -> API/backend/E2E/security tests
```

### 23.4. Thế nào là bài test vừa chính xác vừa bền?

Một test quá trừu tượng như “`expect(items.length).toBeGreaterThan(0)`” có thể bỏ lọt lỗi sai query, duplicate HTTP và resource leak. Ngược lại, một test quá cụ thể như “`sourceText` phải chứa `debounceTime(300), distinctUntilChanged(), switchMap()` theo thứ tự” sẽ hỏng khi refactor hợp lệ.

**Điểm cân bằng** là nêu rõ **hợp đồng quan sát được với mức chi tiết mà nghiệp vụ, API và lifecycle thật sự yêu cầu**:

- Nếu contract là **300 ms debounce**, kiểm thời gian ảo tương ứng.
- Nếu contract là **hủy request cũ**, kiểm unsubscribe/cancel thật ở boundary.
- Nếu contract là **giữ hiệu lực qua lỗi**, kiểm error rồi command sau.
- Nếu contract là **không lộ dữ liệu user khác**, kiểm context reset/guard và backend quyền.
- Nếu contract không yêu cầu tên operator, **đừng assert tên operator**.

Viết test theo cách này cho phép đổi từ RxJS thuần sang Angular Signals hoặc NgRx Effects/SignalStore mà không mất các bảo đảm quan trọng: dữ liệu đúng, trạng thái đúng, subscription được dọn đúng và lỗi được xử lý theo chính sách. Đó là mục tiêu của **kiểm thử reactive theo hợp đồng hành vi**.

## Tài liệu tham khảo

- [RxJS — Testing guide](https://rxjs.dev/guide/testing/marble-testing): virtual time, `TestScheduler.run`, marble syntax và `expectSubscriptions`.
- [RxJS — TestScheduler API](https://rxjs.dev/api/testing/TestScheduler): helper và scheduling semantics.
- [RxJS — Observable](https://rxjs.dev/guide/observable): `next`, `error`, `complete` và subscription lifecycle.
- [RxJS — Subscription](https://rxjs.dev/guide/subscription): `unsubscribe` và teardown.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): latest-wins, unsubscribe inner cũ.
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap): bỏ input khi inner đang active.
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap): queue requests theo thứ tự.
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap): concurrency và quản lý inner streams.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): error handling và recovery.
- [RxJS — throwIfEmpty](https://rxjs.dev/api/operators/throwIfEmpty): phân biệt complete không phát giá trị.
- [RxJS — timeout](https://rxjs.dev/api/operators/timeout): giới hạn thời gian chờ.
- [RxJS — finalize](https://rxjs.dev/api/operators/finalize): callback khi complete/error/unsubscribe.
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime): debounce theo scheduler.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): dedupe emissions theo equality.
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne`, `flush`, `verify` và cancellation.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): cold HttpClient Observables và unsubscribe.
- [Angular — Test utility APIs](https://angular.dev/api/core/testing): `TestBed`, `fakeAsync` và `tick`.
- [Angular — RxJS interoperability](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `takeUntilDestroyed`, injection context và cleanup.
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms): `FormControl.valueChanges` và UI event streams.
- [Angular — Signals](https://angular.dev/guide/signals): reactive state/computed và change detection.
- [NgRx — Effects](https://ngrx.io/guide/effects): side effects qua actions, `ofType` và HTTP.
- [NgRx — Store testing](https://ngrx.io/guide/store/testing): reducer, selectors và MockStore.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `withMethods`, state methods và lifecycle.
- [NgRx — RxJS integration](https://ngrx.io/guide/signals/rxjs-integration): `rxMethod` và reactive method inputs.
- [NgRx — tapResponse](https://ngrx.io/api/operators/tapResponse): xử lý `next/error` trong inner stream.
- [TypeScript — Type narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html): discriminated unions để kiểm state đúng nhánh.











