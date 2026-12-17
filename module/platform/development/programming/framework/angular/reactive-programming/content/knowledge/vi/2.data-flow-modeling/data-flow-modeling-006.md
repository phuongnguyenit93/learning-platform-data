# Thiết kế dữ liệu bất biến và kiểu trạng thái loại trừ trường hợp không hợp lệ

Trong Angular, giao diện thường phản ánh nhiều sự kiện diễn ra ở những thời điểm khác nhau: người dùng thay đổi bộ lọc, HTTP trả dữ liệu, một yêu cầu bị hủy, hoặc máy chủ báo lỗi. Nếu trạng thái được ghép từ các biến rời rạc và có thể sửa trực tiếp, ứng dụng rất dễ hiển thị những tổ hợp vô lý như **vừa tải dữ liệu, vừa báo thành công, vừa báo lỗi**.

Hai kỹ thuật bổ trợ nhau để tránh vấn đề này:

1. **Dữ liệu bất biến (immutable data):** mỗi thay đổi tạo một giá trị trạng thái mới; không sửa ngầm đối tượng hoặc mảng đã được chia sẻ.
2. **Kiểu trạng thái phân biệt (discriminated union):** mỗi trạng thái hợp lệ là một biến thể có cấu trúc riêng, giúp TypeScript phát hiện nhiều cách sử dụng sai ngay khi biên dịch.

Bài học thuộc chương **Mô hình luồng dữ liệu**, đặt hai kỹ thuật đó vào luồng dữ liệu đồng bộ và bất đồng bộ với **Angular Signals, RxJS và NgRx**. Ví dụ xuyên suốt là màn hình tìm kiếm tin cho thuê; các mẫu thiết kế có thể áp dụng tương tự cho đơn hàng, hồ sơ, danh sách sản phẩm hoặc biểu mẫu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện lỗi phát sinh khi nhiều cờ Boolean và trường tùy chọn cùng biểu diễn một quy trình.
- Dùng `readonly`, `ReadonlyArray` và sao chép có chủ đích để tạo snapshot trạng thái mới.
- Xây dựng một *discriminated union* để mỗi biến thể chỉ mang dữ liệu phù hợp với nó.
- Viết hàm chuyển trạng thái thuần (*pure reducer*), kiểm soát phản hồi bất đồng bộ cũ và kiểm tra đầy đủ các nhánh bằng `never`.
- Đưa mô hình vào Angular Signals/RxJS hoặc NgRx, đồng thời chọn chiến lược hủy đăng ký phù hợp.

## 2. Vấn đề: nhiều biến độc lập tạo ra trạng thái bất hợp lệ

Giả sử màn hình tìm kiếm phải có bốn trạng thái: chưa tìm kiếm, đang tải, thành công và thất bại. Cách viết sau có vẻ đơn giản nhưng cho phép nhiều tổ hợp không có ý nghĩa:

```ts
interface SearchStateBad {
  loading: boolean;
  success: boolean;
  errorMessage?: string;
  items: Listing[] | null;
}

const impossible: SearchStateBad = {
  loading: true,
  success: true,
  errorMessage: 'Máy chủ không phản hồi',
  items: null,
};
```

Đối tượng trên hợp lệ với TypeScript dù giao diện không thể đồng thời tải, thành công và thất bại trong cùng một yêu cầu. Khi có thêm `isRefreshing`, `hasData`, `isEmpty` hoặc `isCancelled`, số tổ hợp cờ tăng rất nhanh, trong khi chỉ một phần nhỏ là hợp lệ.

`items: []` cũng không tự nói lên được người dùng **chưa tìm** hay **đã tìm thành công nhưng không có kết quả**. Đây là hai trải nghiệm khác nhau và phải được mô hình hóa rõ ràng.

Một trạng thái tốt nên trả lời được ba câu hỏi: ứng dụng đang ở pha nào, pha đó cần dữ liệu gì, và sự kiện nào được phép đưa nó sang pha kế tiếp?

## 3. Thiết kế kiểu dữ liệu bất biến

Trước tiên, định nghĩa bản ghi tin cho thuê với các thuộc tính chỉ đọc:

```ts
export interface Listing {
  readonly id: string;
  readonly title: string;
  readonly pricePerDayVnd: number;
  readonly tags: readonly string[];
}

const listing: Listing = {
  id: 'L-101',
  title: 'Xe đạp thành phố',
  pricePerDayVnd: 80_000,
  tags: ['xe đạp', 'nội thành'],
};

// Lỗi biên dịch: thuộc tính chỉ đọc.
// listing.title = 'Tên khác';
// listing.tags.push('ưu đãi');

const renamed: Listing = { ...listing, title: 'Xe đạp đi làm' };
const retagged: Listing = {
  ...listing,
  tags: [...listing.tags, 'giao tận nơi'],
};
```

`renamed` và `retagged` là những giá trị mới. Đối tượng `listing` vẫn giữ nguyên nội dung, nên một component hoặc selector khác đang tham chiếu đến nó không bị thay đổi âm thầm. Khi cập nhật một phần tử trong mảng, dùng `map` thay cho việc sửa tại chỗ:

```ts
function renameListing(
  items: readonly Listing[],
  targetId: string,
  title: string,
): readonly Listing[] {
  return items.map(item =>
    item.id === targetId ? { ...item, title } : item
  );
}
```

Đây là **structural sharing**: mảng kết quả là mảng mới, phần tử thay đổi là đối tượng mới, còn những phần tử không đổi có thể giữ nguyên tham chiếu. Cách này thường phù hợp với cơ chế theo dõi giá trị của Signals, selector NgRx và chiến lược phát hiện thay đổi trong Angular.

Lưu ý phạm vi bảo đảm:

| Cơ chế | Bảo đảm | Giới hạn |
|---|---|---|
| `readonly` trên thuộc tính | Ngăn gán lại thuộc tính qua kiểu TypeScript | Chỉ được kiểm tra khi biên dịch; không tự đóng băng đối tượng lúc chạy |
| `readonly T[]` / `ReadonlyArray<T>` | Ngăn `push`, `splice`, gán phần tử qua tham chiếu đã định kiểu | Không ngăn nơi khác đang giữ tham chiếu mutable sửa cùng mảng |
| `Readonly<T>` | Đánh dấu các thuộc tính cấp đầu là chỉ đọc | Không tự áp dụng sâu vào mọi đối tượng lồng nhau |
| `{ ...obj }`, `[...array]` | Tạo bản sao nông (*shallow copy*) | Đối tượng con vẫn được chia sẻ nếu không sao chép riêng |
| `Object.freeze(obj)` | Chặn nhiều thao tác sửa trực tiếp ở thời điểm chạy | Mặc định chỉ đóng băng cấp đầu; không thay thế thiết kế kiểu dữ liệu |

Vì vậy, bất biến là **hợp đồng thiết kế** xuyên suốt quá trình tạo và chuyển trạng thái, không đơn giản là thêm một từ khóa. Đối với dữ liệu API chưa đáng tin, nên kiểm tra và chuyển đổi dữ liệu ở biên hệ thống trước khi đưa vào state; nếu muốn snapshot tách biệt khỏi dữ liệu đầu vào, cần sao chép cả những tầng lồng nhau có thể bị sửa.

## 4. Dùng discriminated union để biểu diễn đúng các pha

Một trường phân biệt cố định, ví dụ `kind`, cho phép TypeScript biết chính xác những trường hiện diện trong từng trạng thái:

```ts
export type SearchState =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'loading';
      readonly query: string;
      readonly requestId: number;
    }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly items: readonly Listing[];
    }
  | {
      readonly kind: 'failure';
      readonly query: string;
      readonly message: string;
    };

const initialState: SearchState = { kind: 'idle' };
```

| `kind` | Dữ liệu bắt buộc | Ý nghĩa |
|---|---|---|
| `idle` | Không có | Người dùng chưa gửi truy vấn hoặc đã xóa tìm kiếm |
| `loading` | `query`, `requestId` | Đang xử lý một lần tìm kiếm xác định |
| `success` | `query`, `items` | Đã có kết quả; `items: []` là kết quả rỗng hợp lệ |
| `failure` | `query`, `message` | Lần tìm kiếm thất bại và có thông báo hiển thị |

Không thể vô tình tạo một trạng thái `loading` chứa `message` và `items`, hay đọc `items` khi đang `failure`, nếu dữ liệu tuân theo kiểu đã định nghĩa và không bị ép kiểu vượt qua bộ kiểm tra:

```ts
function describeState(state: SearchState): string {
  switch (state.kind) {
    case 'idle':
      return 'Hãy nhập từ khóa tìm kiếm';
    case 'loading':
      return `Đang tìm: ${state.query}`;
    case 'success':
      return `Tìm được ${state.items.length} tin`;
    case 'failure':
      return state.message;
    default:
      return assertNever(state);
  }
}

function assertNever(value: never): never {
  throw new Error(`Biến thể chưa được xử lý: ${JSON.stringify(value)}`);
}
```

Trong từng nhánh `case`, TypeScript tự thu hẹp kiểu (*narrowing*). Nếu sau này thêm `kind: 'refreshing'` nhưng quên xử lý, `assertNever(state)` sẽ tạo lỗi kiểu tại vị trí thiếu nhánh. Để có lợi ích này, dự án cần bật chế độ kiểm tra kiểu chặt, đặc biệt là `strict`/`strictNullChecks`, và tránh lạm dụng `any` hoặc ép kiểu `as SearchState` đối với dữ liệu chưa kiểm chứng.

**Giới hạn quan trọng:** union type loại trừ các *hình dạng trạng thái* bất hợp lệ trong mã TypeScript. Nó không thể tự bảo đảm `pricePerDayVnd >= 0`, `query` khác chuỗi trắng hoặc dữ liệu JSON từ máy chủ đúng cấu trúc. Những điều kiện đó cần quy tắc tạo dữ liệu, kiểm tra lúc chạy hoặc parser/validator tại ranh giới I/O.

## 5. Biểu diễn thay đổi bằng sự kiện và reducer thuần

Thay vì cho các nơi tự thay từng cờ, hãy định nghĩa một tập sự kiện. `requestId` giúp nhận diện phản hồi thuộc yêu cầu hiện tại, kể cả khi người dùng tìm cùng một từ khóa nhiều lần.

```ts
export type SearchEvent =
  | { readonly type: 'start'; readonly query: string; readonly requestId: number }
  | { readonly type: 'succeeded'; readonly requestId: number; readonly items: readonly Listing[] }
  | { readonly type: 'failed'; readonly requestId: number; readonly message: string }
  | { readonly type: 'reset' };

export function reduceSearch(
  state: SearchState,
  event: SearchEvent,
): SearchState {
  switch (event.type) {
    case 'start':
      return {
        kind: 'loading',
        query: event.query,
        requestId: event.requestId,
      };

    case 'succeeded':
      if (state.kind !== 'loading' || state.requestId !== event.requestId) {
        return state; // Bỏ qua phản hồi của yêu cầu cũ.
      }
      return {
        kind: 'success',
        query: state.query,
        items: event.items.map(item => ({ ...item, tags: [...item.tags] })),
      };

    case 'failed':
      if (state.kind !== 'loading' || state.requestId !== event.requestId) {
        return state;
      }
      return {
        kind: 'failure',
        query: state.query,
        message: event.message,
      };

    case 'reset':
      return { kind: 'idle' };

    default:
      return assertNever(event);
  }
}
```

Hàm `reduceSearch` có ba tính chất đáng giữ:

- **Thuần:** với cùng `state` và `event`, nó trả về cùng kết quả; không gọi HTTP, ghi log thay đổi dữ liệu, đổi mảng đầu vào hay tạo `requestId` bên trong reducer.
- **Bất biến:** nhánh chuyển pha tạo object mới; nhánh bỏ qua phản hồi giữ nguyên tham chiếu `state`. Dữ liệu nhận từ API được sao chép tới cấp `tags` để tránh chia sẻ các mảng có thể bị sửa ở nơi khác.
- **Có quy tắc chuyển pha:** chỉ phản hồi có `requestId` khớp với trạng thái `loading` hiện tại mới được nhận. Phản hồi đến sau `reset` hoặc sau khi một yêu cầu mới bắt đầu sẽ bị bỏ qua.

Ví dụ, yêu cầu 11 đang tải nhưng yêu cầu 12 được gửi ngay sau đó:

```ts
const first = reduceSearch(initialState, {
  type: 'start', query: 'xe đạp', requestId: 11,
});
const second = reduceSearch(first, {
  type: 'start', query: 'máy ảnh', requestId: 12,
});
const afterStaleResponse = reduceSearch(second, {
  type: 'succeeded', requestId: 11, items: [],
});

console.log(afterStaleResponse === second); // true: không ghi đè dữ liệu mới.
```

Sơ đồ chuyển pha cốt lõi:

```mermaid
stateDiagram-v2
  [*] --> idle
  idle --> loading: start
  loading --> success: succeeded (đúng requestId)
  loading --> failure: failed (đúng requestId)
  success --> loading: start
  failure --> loading: start
  loading --> loading: start mới
  loading --> idle: reset
  success --> idle: reset
  failure --> idle: reset
```

Phản hồi có `requestId` không khớp không tạo chuyển pha. Với ví dụ này, trạng thái `success` không giữ `requestId` vì sau khi nhận kết quả, ứng dụng không cần xử lý thêm phản hồi cho yêu cầu đó.

## 6. Tổ chức luồng Angular với RxJS và Signals

Mô hình trên có thể được dùng như phần lõi độc lập với framework. Ở lớp kết nối, RxJS điều phối các yêu cầu bất đồng bộ, còn Signal cung cấp một giá trị trạng thái hiện tại để template đọc.

Giả sử `ListingApi` đã có phương thức:

```ts
search(query: string): Observable<readonly Listing[]>;
```

Một facade Angular có thể triển khai như sau (các kiểu và `reduceSearch` lấy từ các đoạn mã trước):

```ts
import { computed, inject, Injectable } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, concat, map, Observable, of, scan, Subject, switchMap,
} from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ListingSearchFacade {
  private readonly api = inject(ListingApi);
  private readonly queryInput$ = new Subject<string>();
  private nextRequestId = 0;

  private readonly events$: Observable<SearchEvent> = this.queryInput$.pipe(
    map(rawQuery => rawQuery.trim()),
    switchMap((query): Observable<SearchEvent> => {
      if (query === '') {
        return of<SearchEvent>({ type: 'reset' });
      }

      const requestId = ++this.nextRequestId;
      const response$ = this.api.search(query).pipe(
        map((items): SearchEvent => ({
          type: 'succeeded', requestId, items,
        })),
        catchError(() => of<SearchEvent>({
          type: 'failed', requestId,
          message: 'Không thể tải danh sách. Vui lòng thử lại.',
        })),
      );

      return concat(
        of<SearchEvent>({ type: 'start', query, requestId }),
        response$,
      );
    }),
  );

  readonly state = toSignal(
    this.events$.pipe(scan(reduceSearch, initialState)),
    { initialValue: initialState },
  );

  readonly visibleCount = computed(() => {
    const state = this.state();
    return state.kind === 'success' ? state.items.length : 0;
  });

  search(rawQuery: string): void {
    this.queryInput$.next(rawQuery);
  }
}
```

Diễn biến khi người dùng tìm kiếm:

1. `search()` đẩy truy vấn vào `queryInput$`; `map` chuẩn hóa khoảng trắng đầu/cuối.
2. `switchMap` ngừng theo dõi Observable của truy vấn trước khi truy vấn mới xuất hiện. Với `HttpClient`, việc hủy đăng ký thường làm hủy yêu cầu HTTP đang chờ; máy chủ vẫn có thể đã xử lý yêu cầu trước đó.
3. `concat` phát sự kiện `start` trước, sau đó mới nhận `succeeded` hoặc `failed`, nên giao diện nhìn thấy pha tải trong thời gian chờ.
4. `catchError` được đặt **bên trong** `switchMap`, biến lỗi của một lần tìm kiếm thành sự kiện `failed` mà không làm chết luồng nhận truy vấn mới.
5. `scan` áp dụng reducer để tạo snapshot `SearchState` mới; `toSignal` đưa snapshot đó cho Angular và tự quản lý vòng đời đăng ký theo injection context.

`switchMap` giải quyết việc ngừng tiêu thụ kết quả cũ; `requestId` trong reducer vẫn là một hàng rào bảo vệ khi sự kiện phản hồi được đưa tới từ nguồn khác hoặc từ API không có cơ chế hủy thực sự. Không nên hiểu việc unsubscribe là bảo đảm mọi tác động phía máy chủ sẽ được hoàn tác.

Nếu thay nút “Tìm” bằng tìm kiếm ngay khi gõ, có thể thêm `debounceTime(250)` trước `switchMap` để giảm số yêu cầu; cân nhắc riêng việc xóa từ khóa cần đưa giao diện về `idle` ngay hay sau debounce. Với ví dụ nút “Tìm”, không dùng `distinctUntilChanged` để người dùng vẫn có thể gửi lại cùng truy vấn sau lỗi.

### Template chỉ đọc các biến thể hợp lệ

Với cú pháp control flow và `@let` của các phiên bản Angular hỗ trợ, template có thể giữ một snapshot Signal cho mỗi lần đánh giá:

```html
<input #keyword type="search" aria-label="Từ khóa tìm kiếm" />
<button type="button" (click)="facade.search(keyword.value)">Tìm</button>

@let vm = facade.state();

@if (vm.kind === 'idle') {
  <p>Nhập từ khóa để bắt đầu.</p>
} @else if (vm.kind === 'loading') {
  <p role="status">Đang tìm: {{ vm.query }}</p>
} @else if (vm.kind === 'failure') {
  <p role="alert">{{ vm.message }}</p>
} @else if (vm.kind === 'success') {
  @if (vm.items.length === 0) {
    <p>Không có tin phù hợp với “{{ vm.query }}”.</p>
  } @else {
    @for (item of vm.items; track item.id) {
      <article>
        <h3>{{ item.title }}</h3>
        <p>{{ item.pricePerDayVnd }} VND/ngày</p>
      </article>
    }
  }
}
```

`facade` ở đây là instance `ListingSearchFacade` đã được inject vào component và được template truy cập. Mỗi nhánh hiển thị đúng dữ liệu mà biến thể của nó có. Không cần ép kiểu `items!` hay dùng hàng loạt điều kiện `loading && !errorMessage && items != null`.

## 7. Áp dụng cùng nguyên tắc với NgRx

NgRx phù hợp khi nhiều phần giao diện dùng chung trạng thái hoặc luồng cập nhật lớn cần lịch sử sự kiện rõ ràng. Các nguyên tắc giữ nguyên:

| Thành phần | Trách nhiệm |
|---|---|
| `Action` | Biểu diễn sự kiện `start`, `succeeded`, `failed`, `reset` cùng payload cần thiết |
| `Reducer` với `createReducer`/`on` | Áp dụng chuyển pha thuần, không sửa trực tiếp state, bỏ phản hồi sai `requestId` |
| `Effect` | Gọi API, chọn `switchMap`/`concatMap`/`exhaustMap` theo ý nghĩa nghiệp vụ, biến kết quả thành action |
| Selector / `selectSignal` | Tính dữ liệu hiển thị từ một nguồn trạng thái đáng tin cậy |

Ví dụ, handler của action thành công trong reducer NgRx có thể tái sử dụng quy tắc chuyển trạng thái:

```ts
on(ListingActions.searchSucceeded, (state, { requestId, items }) =>
  reduceSearch(state, { type: 'succeeded', requestId, items })
)
```

Trong Effect tìm kiếm, `switchMap` thường phù hợp vì chỉ kết quả của truy vấn mới nhất mới nên cập nhật màn hình. Tuy nhiên, không nên sử dụng `switchMap` một cách máy móc cho mọi thao tác:

- **`switchMap`** cho tìm kiếm/lọc mà phản hồi cũ không còn giá trị; luồng cũ bị hủy đăng ký khi có đầu vào mới.
- **`concatMap`** cho những thao tác cần thực hiện tuần tự và giữ thứ tự, chẳng hạn ghi các thay đổi theo hàng đợi.
- **`exhaustMap`** cho thao tác chỉ nên chạy một lần tại một thời điểm, chẳng hạn ngăn gửi lặp một yêu cầu khi nút đang xử lý.
- **`mergeMap`** khi các tác vụ được phép chạy đồng thời và có cơ chế gắn đúng kết quả với từng tác vụ.

Nếu ứng dụng đã dùng NgRx làm nguồn trạng thái chính, hãy đọc qua selector hoặc `selectSignal` thay vì tạo thêm một bản sao state mutable độc lập trong service. Cả Signal và NgRx đều hưởng lợi từ cùng một kiểu union và các hàm biến đổi bất biến.

## 8. Kiểm thử các bất biến và chuyển đổi trạng thái

Với reducer thuần, phần lớn lỗi logic có thể được bắt mà không cần khởi động component hay giả lập DOM. Những kiểm thử có giá trị nhất là **bỏ qua phản hồi cũ**, **không làm đổi đầu vào**, và **phân biệt kết quả rỗng với chưa tìm**:

```ts
describe('reduceSearch', () => {
  const item: Listing = {
    id: 'L-101',
    title: 'Xe đạp thành phố',
    pricePerDayVnd: 80_000,
    tags: ['xe đạp'],
  };

  it('bỏ qua phản hồi không thuộc lần tải hiện tại', () => {
    const loading = reduceSearch(initialState, {
      type: 'start', query: 'xe đạp', requestId: 2,
    });
    const result = reduceSearch(loading, {
      type: 'succeeded', requestId: 1, items: [item],
    });
    expect(result).toBe(loading);
  });

  it('tạo snapshot mới mà không sửa dữ liệu nguồn', () => {
    const source: readonly Listing[] = [item];
    const loading = reduceSearch(initialState, {
      type: 'start', query: 'xe đạp', requestId: 3,
    });
    const result = reduceSearch(loading, {
      type: 'succeeded', requestId: 3, items: source,
    });

    expect(result.kind).toBe('success');
    if (result.kind === 'success') {
      expect(result.items).not.toBe(source);
      expect(result.items[0]).not.toBe(item);
      expect(result.items[0].tags).not.toBe(item.tags);
      expect(result.items).toHaveSize(1);
    }
    expect(source[0].title).toBe('Xe đạp thành phố');
  });

  it('coi thành công rỗng là success, không phải idle', () => {
    const loading = reduceSearch(initialState, {
      type: 'start', query: 'không có', requestId: 4,
    });
    const result = reduceSearch(loading, {
      type: 'succeeded', requestId: 4, items: [],
    });
    expect(result.kind).toBe('success');
  });
});
```

Với tầng RxJS, bổ sung kiểm thử dùng Observable có thể điều khiển thời điểm phát để xác nhận truy vấn B xuất hiện sau A sẽ khiến kết quả trễ của A không thể ghi đè B. Nếu dùng marble test, kiểm tra cả hành vi `switchMap` hủy luồng trước và việc lỗi của một request không làm mất khả năng nhận request sau.

Đối với hành vi UI, kiểm tra đủ bốn pha: `idle` hiển thị hướng dẫn, `loading` hiển thị trạng thái chờ, `failure` hiển thị thông báo, `success` hiển thị danh sách hoặc thông báo rỗng. Các phép thử đó xác nhận rằng kiểu dữ liệu và cách trình bày thống nhất với nhau.

## 9. Khi nào cần mở rộng mô hình?

Mô hình bốn pha phù hợp khi bắt đầu tìm kiếm mới thì dữ liệu cũ không còn xuất hiện. Nếu yêu cầu sản phẩm là **giữ dữ liệu cũ trong lúc làm mới**, hãy bổ sung một biến thể rõ nghĩa thay vì đặt `isRefreshing: boolean` tự do vào mọi trạng thái:

```ts
type Refreshing = {
  readonly kind: 'refreshing';
  readonly query: string;
  readonly requestId: number;
  readonly previousItems: readonly Listing[];
};

type SearchStateWithRefresh = SearchState | Refreshing;
```

Khi đó phải bổ sung nhánh xử lý `refreshing` vào reducer, giao diện và kiểm thử. `previousItems` chỉ tồn tại trong pha làm mới, nên không thể vô tình đọc nó ở lần tải đầu tiên.

Một số nguyên tắc giúp mô hình giữ được tính rõ ràng khi lớn dần:

- Chỉ đặt chung những dữ liệu thuộc **cùng một quy trình trạng thái**; hai luồng độc lập (ví dụ tìm kiếm và lưu mục yêu thích) nên có hai state riêng, tránh tích hợp mọi tổ hợp vào một union khổng lồ.
- Đặt dữ liệu ở đúng biến thể sử dụng nó. Nếu nhiều biến thể cùng cần một trường, có thể tạo kiểu chung bằng giao hoặc cấu trúc lồng nhau, miễn không mở lại các tổ hợp vô lý.
- Chỉ đưa vào state những gì không thể tính lại rẻ và chắc chắn từ state khác. Số kết quả có thể suy ra từ `items.length` qua `computed` hoặc selector.
- Khi cần đảm bảo sâu tính bất biến, định nghĩa kiểu lồng nhau dưới dạng chỉ đọc và kiểm soát tất cả đường cập nhật. Chọn sao chép có chủ đích hoặc công cụ hỗ trợ bất biến nếu cấu trúc phức tạp, đồng thời quan tâm chi phí bộ nhớ/CPU.
- Kiểm tra dữ liệu tại biên API: TypeScript không xác minh JSON lúc chạy; `readonly` cũng không thay thế kiểm tra giá âm, mã định danh trống hoặc dữ liệu thiếu trường.

## 10. Bài tập vận dụng

Một giao diện tra cứu hợp đồng cần hiển thị các pha `idle`, `loading`, `success` và `failure`. Hợp đồng có `id`, `customerName`, `amountVnd` và danh sách `documents`. Người dùng có thể gửi truy vấn mới trước khi truy vấn trước hoàn thành.

**Yêu cầu:**

1. Định nghĩa `Contract` bất biến, bảo đảm không thể `push` trực tiếp vào `documents` thông qua kiểu TypeScript.
2. Định nghĩa union `ContractSearchState`: `success` chứa `contracts`, `failure` chứa `message`, `loading` chứa `requestId`. Phân biệt rõ `success` với mảng rỗng và `idle`.
3. Viết `reduceContractSearch(state, event)` tạo snapshot mới cho lần tải thành công, bỏ qua phản hồi `requestId` cũ và xử lý `reset`.
4. Chọn toán tử RxJS cho giao diện tra cứu kiểu “chỉ kết quả mới nhất được phép hiển thị” và giải thích vì sao.
5. Đề xuất ít nhất ba kiểm thử nhằm chứng minh mô hình xử lý đúng phản hồi đến trễ, tính bất biến và kết quả rỗng.

**Gợi ý tự đối chiếu:** `documents` nên có dạng `readonly string[]` (hoặc mảng chỉ đọc của một kiểu tài liệu rõ ràng); `success` là một biến thể riêng ngay cả khi `contracts.length === 0`; `switchMap` phù hợp cho luồng truy vấn mới nhất; reducer nên so khớp `requestId` trước khi nhận kết quả; khi cập nhật một hợp đồng, tạo object/mảng mới ở các cấp bị thay đổi.

## 11. Ghi nhớ

Một mô hình trạng thái đáng tin cậy gồm **kiểu dữ liệu diễn đạt các pha hợp lệ**, **hàm chuyển pha thuần không sửa đầu vào**, và **cơ chế điều phối sự kiện bất đồng bộ đúng thứ tự**. `readonly` và sao chép bất biến làm cho mỗi snapshot ổn định; discriminated union khiến dữ liệu cần thiết đi cùng đúng pha; `never` giúp phát hiện nhánh mới chưa được xử lý; RxJS kiểm soát đăng ký và hủy yêu cầu; Signals hoặc NgRx đưa kết quả tới giao diện một cách nhất quán.

Khi có yêu cầu nghiệp vụ mới, hãy bắt đầu từ câu hỏi **“trạng thái hợp lệ mới là gì, và sự kiện nào tạo ra nó?”** rồi mới thêm trường và cập nhật component. Cách đó giúp mã Angular dễ đọc, kiểm thử được và ít bị lỗi do những thay đổi bất đồng bộ đến không đúng thời điểm.
