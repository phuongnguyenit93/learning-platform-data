# Đồng bộ bộ lọc với router mà không tạo vòng cập nhật

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện của Angular bằng **Signals, RxJS và NgRx**: kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Bài thuộc chương **Thực hành tổng hợp**, đúng đề mục **“Đồng bộ bộ lọc với router mà không tạo vòng cập nhật”**.

Tình huống: trang danh sách khóa học có ô tìm kiếm, trình độ, thứ tự sắp xếp và phân trang. Người dùng muốn chia sẻ URL chứa bộ lọc, tải lại trang không mất lựa chọn và dùng **Back/Forward** để khôi phục màn hình; nhưng đồng bộ hai chiều form và router có thể tạo vòng **form → router → form → router**. Chúng ta xây một mẫu có trách nhiệm rõ: **URL là nguồn sự thật cho bộ lọc đã áp dụng**, còn Reactive Form là bản nháp người dùng đang chỉnh.

Sau bài, bạn có thể:

1. Phân biệt applied filters từ URL với form draft chưa ghi vào route trong thời gian debounce.
2. Thiết kế contract bộ lọc typed và pure functions parse, normalize, serialize, equality.
3. Dùng `ActivatedRoute.queryParamMap` với giá trị mặc định và validation khi query params không hợp lệ.
4. Đồng bộ **route → form** bằng `patchValue({ ... }, { emitEvent:false })`.
5. Đồng bộ **user form edit → router** bằng một RxJS pipeline có debounce, no-op guard và chính sách history.
6. Xóa default params bằng `null`, giữ những query params ngoài phạm vi bằng `queryParamsHandling:'merge'` khi phù hợp.
7. Chặn timer nhập liệu cũ khi URL thay do Back/Forward hoặc thao tác khác, không chỉ ngăn vòng lặp trực tiếp.
8. Giải thích `replaceUrl:true` cho typing và history entry riêng cho level/sort/page.
9. Cho API đọc applied filters từ URL, không đọc form draft; hủy HTTP cũ bằng `switchMap`.
10. Kiểm thử deep links, query invalid, Back/Forward, input nhanh, no-op navigation và cleanup đúng owner.
11. Phân biệt Angular Router integration tests, RxJS virtual-time tests và HttpTestingController tests.
12. Nhận biết các giới hạn concurrency khi nhiều Router.navigate bất đồng bộ, auth/tenant và cache.

> **Bất biến chính:** URL quyết định **bộ lọc đang áp dụng**. Khi URL thay, form cập nhật **không phát ra một thao tác sửa mới**. Khi người dùng sửa form, chỉ yêu cầu navigation nếu bộ lọc sau chuẩn hóa **khác** URL hiện tại.

## 1. Yêu cầu thực hành và dữ liệu giả định

Chúng ta xây trang `/courses`, sử dụng các khóa học minh họa:

| Mã | Tiêu đề | Trình độ | Giá giả định |
| --- | --- | --- | ---: |
| C101 | Angular Signals | basic | 250.000 VND |
| C202 | RxJS Operators | advanced | 180.000 VND |
| C303 | NgRx Effects | advanced | 300.000 VND |

Các ID, giá và endpoint trong bài đều là **fixtures học tập**, không phải dữ liệu sản phẩm thật.

| Query param | Giá trị chấp nhận | Default | Ví dụ |
| --- | --- | --- | --- |
| `q` | String trim, gộp whitespace, tối đa 80 ký tự | `''` | `q=rxjs` |
| `level` | `all/basic/advanced` | `all` | `level=advanced` |
| `sort` | `price-asc/title-asc` | `price-asc` | `sort=title-asc` |
| `page` | Số nguyên 1..9999 | `1` | `page=2` |

Deep link:

```text
/courses?q=rxjs&level=advanced&sort=title-asc&page=2
```

Bài yêu cầu các kịch bản độc lập:

- Truy cập deep link, form hiển thị đúng và API nhận cùng tiêu chí.
- Tải lại URL giữ applied filters.
- Gõ `r` → `rx` → `rxjs`; chỉ navigates sau khoảng debounce khi query ổn định.
- Chọn level/sort, URL đổi nhưng không mất query.
- Back/Forward khôi phục form theo URL **mà không phát navigation mới**.
- Query mới từ trang 5 tự về trang 1.
- Đổi form giống hệt URL hiện hành không tạo navigation dư.
- Đổi level khi đang chờ debounce query không để timer cũ ghi đè level.
- Bấm Back trong lúc query timer còn chờ không để timer cũ phục hồi URL vừa rời.
- Request A chưa xong mà URL chuyển B: chỉ kết quả B được chấp nhận.
- Rời trang: subscriptions và request thuộc component được dọn.

### 1.1. Vòng phản hồi trực tiếp

```text
User gõ query
      ↓
FormControl.valueChanges
      ↓
router.navigate({q:...})
      ↓
ActivatedRoute.queryParamMap
      ↓
form.patchValue({query:...})  ← quên emitEvent:false
      ↓
FormControl.valueChanges
      ↓
router.navigate(...) ...
```

Router có thể bỏ qua navigation cùng URL tùy cấu hình. Tuy nhiên đó **không phải** cơ chế chống vòng lặp của ứng dụng: analytics, NgRx actions và các form observers vẫn có thể xử lý đi xử lý lại.

### 1.2. Hai trạng thái có vai trò khác nhau

- **Applied filters:** snapshot của URL; API, refresh, pagination và danh sách nhìn thấy chỉ nhận trạng thái này.
- **Draft filters:** form value người dùng đang nhập; trong 250 ms debounce có thể khác URL.

Không cần một writable Signal thứ ba tự đồng bộ hai chiều với cả form và Router. Trong bài, Signal được tạo từ Router chỉ là **read model**.

## 2. Bản đồ trách nhiệm

| Công việc | Owner | Công cụ |
| --- | --- | --- |
| Parse URL | Hàm thuần | `ParamMap → CourseFilters` |
| Validate/normalize | Hàm thuần | `normalizeQuery`, `parsePage` |
| Applied filters | Router | `queryParamMap` |
| User draft | Reactive Forms | `FormGroup` |
| URL → form | Một adapter | `patchValue({emitEvent:false})` |
| Form → URL | Một event pipeline | `valueChanges`, debounce, equality guard |
| History | Router navigation policy | `replaceUrl` |
| HTTP theo applied filters | RxJS inner | `switchMap`, inner `catchError` |
| UI read model | Signal | `toSignal` một lần |
| Lifecycle | Component owner | `takeUntilDestroyed` / `toSignal` |
| Validation | Từng tầng | Jasmine, TestScheduler, RouterTestingHarness, HTTP testing |

**Tại sao không gọi API theo `form.controls.query.value` ngay?** Khi user đang gõ `rxjs` nhưng URL vẫn còn `angular`, UI sẽ hiển thị kết quả rxjs dưới một URL chia sẻ thành angular. Nếu không có policy riêng cho draft preview, điều này làm mất ý nghĩa nguồn sự thật.

## 3. Xây mô hình bộ lọc typed

```ts
// course-filters.ts

import { ParamMap, Params } from '@angular/router';

export type CourseLevel = 'basic' | 'advanced';
export type LevelFilter = CourseLevel | 'all';
export type SortMode = 'price-asc' | 'title-asc';

export interface CourseFilters {
  readonly query: string;
  readonly level: LevelFilter;
  readonly sort: SortMode;
  readonly page: number;
}

export interface FilterDraft {
  readonly query: string;
  readonly level: LevelFilter;
  readonly sort: SortMode;
}

export const DEFAULT_FILTERS: CourseFilters = {
  query: '',
  level: 'all',
  sort: 'price-asc',
  page: 1
};
```

`page` nằm trong applied filters nhưng **không là một FormControl**. Trang sau/trước là command riêng. Bất cứ khi nào query/level/sort thay, trang được đưa về 1 trước khi điều hướng.

### 3.1. Chuẩn hóa query

```ts
export function normalizeQuery(input: string): string {
  return input
    .trim()
    .replace(/\s+/g, ' ')
    .slice(0, 80);
}
```

`'  RxJS   Operators  '` thành `'RxJS Operators'`. Bài giữ nguyên hoa/thường khi serialize URL; backend có thể tự thực hiện tìm kiếm không phân biệt hoa thường. Đây **không** là thuật toán tìm kiếm không dấu.

### 3.2. Enum phải validate ở runtime

```ts
export function parseLevel(
  value: string | null
): LevelFilter {
  return value === 'basic' || value === 'advanced'
    ? value
    : 'all';
}

export function parseSort(
  value: string | null
): SortMode {
  return value === 'title-asc'
    ? 'title-asc'
    : 'price-asc';
}
```

URL do người dùng nhập không chịu ràng buộc TypeScript. Đừng viết `params.get('level') as LevelFilter` rồi bỏ qua giá trị `level=super`. Bài trả default khi enum không hợp lệ.

### 3.3. Parse trang với một policy rõ

```ts
export function parsePage(
  value: string | null
): number {
  if (!value || !/^[1-9]\d*$/.test(value)) {
    return 1;
  }

  const parsed = Number(value);

  return Number.isSafeInteger(parsed) &&
    parsed >= 1 &&
    parsed <= 9_999
      ? parsed
      : 1;
}
```

| Giá trị URL | Trang hiểu được |
| --- | ---: |
| Không có | 1 |
| `'1'` | 1 |
| `'2'` | 2 |
| `'02'` | 1 |
| `'0'` | 1 |
| `'-1'` | 1 |
| `'1.5'` | 1 |
| `'abc'` | 1 |
| `'10000'` | 1 |

Nếu dự án muốn clamp trang vượt phạm vi về 9999, hãy đổi cả implementation lẫn tests; bài này chọn **invalid → 1**.

## 4. Hàm parse URL: nguồn applied filters

```ts
export function fromQueryParamMap(
  params: ParamMap
): CourseFilters {
  return {
    query: normalizeQuery(params.get('q') ?? ''),
    level: parseLevel(params.get('level')),
    sort: parseSort(params.get('sort')),
    page: parsePage(params.get('page'))
  };
}
```

Ví dụ:

```text
/courses
→ {query:'', level:'all', sort:'price-asc', page:1}

/courses?q=rxjs&level=advanced&page=2
→ {query:'rxjs', level:'advanced', sort:'price-asc', page:2}

/courses?level=unknown&sort=desc&page=-3
→ {query:'', level:'all', sort:'price-asc', page:1}
```

### 4.1. ParamMap có thể có nhiều giá trị cùng key

`ParamMap.get('q')` lấy một giá trị ngay cả khi URL có `?q=a&q=b`. Bài chỉ quản lý **một giá trị cho mỗi key**, lấy kết quả `get` theo contract Router. Nếu sản phẩm cần reject duplicate params hoặc preserve multi-select, dùng `getAll` và một parse policy khác có test tương ứng.

### 4.2. Parse không tự đổi URL

`?page=0` được **diễn giải** là page=1, nhưng Router **chưa rewrite** URL. Tách:

- **Semantic validation:** bảo vệ UI/API khỏi giá trị sai.
- **Canonical URL rewrite:** một navigation có guard để sửa URL raw.

Bài mặc định không điều hướng ngay khi chỉ đọc query params, nhằm giảm nguy cơ redirect loop. Canonicalization được trình bày riêng ở phần nâng cao.

## 5. Serialize URL: bỏ keys mặc định

```ts
export function toQueryParams(
  filters: CourseFilters
): Params {
  return {
    q: filters.query || null,
    level: filters.level === 'all'
      ? null
      : filters.level,
    sort: filters.sort === 'price-asc'
      ? null
      : filters.sort,
    page: filters.page === 1
      ? null
      : filters.page
  };
}
```

Khi dùng `queryParamsHandling:'merge'`, các keys do component sở hữu sẽ được thêm, cập nhật hoặc **xóa khi giá trị là `null`** (theo semantics Angular Router). Các query keys khác được giữ. Test URL serialize thực tế theo Angular version của dự án.

| Filters | Query params đề nghị |
| --- | --- |
| Defaults | `{q:null,level:null,sort:null,page:null}` |
| Query rxjs | `{q:'rxjs',level:null,sort:null,page:null}` |
| Advanced, page 3 | `{q:null,level:'advanced',sort:null,page:3}` |
| Title-asc | `{q:null,level:null,sort:'title-asc',page:null}` |

**Không tự gọi `encodeURIComponent`** trước khi đưa `q` cho Router. Router serialize giá trị và xử lý encoding. Nếu encode hai lần, URL có thể chứa `%2526` thay vì `%26`.

### 5.1. Vì sao xóa default?

URL `/courses` dễ đọc hơn `/courses?q=&level=all&sort=price-asc&page=1`. Cả hai có **cùng nghĩa** với contract bài học, nhưng dạng canonical rút gọn có lợi khi chia sẻ và debug.

Nếu analytics/SEO của dự án cần luôn ghi đầy đủ keys, đó là một chính sách khác, không phải yêu cầu mặc định của Angular.

## 6. So sánh filters theo ngữ nghĩa

Mỗi lần `queryParamMap` phát, object có thể khác reference dù giá trị filter bằng nhau. Không so `oldParamMap === newParamMap` hay `oldFilters === newFilters` để quyết định có navigate hay không.

```ts
export function sameFilters(
  a: CourseFilters,
  b: CourseFilters
): boolean {
  return a.query === b.query &&
    a.level === b.level &&
    a.sort === b.sort &&
    a.page === b.page;
}

export function fromDraft(
  draft: FilterDraft,
  page = 1
): CourseFilters {
  return {
    query: normalizeQuery(draft.query),
    level: draft.level,
    sort: draft.sort,
    page
  };
}
```

### 6.1. So `normalized values`, không so raw query strings

`q=%20rxjs%20` và `q=rxjs` cùng được parse thành `'rxjs'`. Nếu người dùng không thay gì, ứng dụng không cần navigate chỉ để “giống chính tả URL”; canonical rewrite có thể là một nhiệm vụ riêng.

### 6.2. Form draft đã typed không đồng nghĩa mọi nguồn hợp lệ

`FilterDraft` giúp Angular/TypeScript kiểm soát các FormControls. Nếu draft đọc từ localStorage, JSON, postMessage hoặc SDK ngoài, vẫn cần runtime validation trước khi gọi `fromDraft`.

### 6.3. Reset page là một transition có chủ ý

Đổi query khi page=5 có thể khiến page 5 không còn kết quả. Trong lab, ta **so bộ lọc trong form với URL theo page hiện hành trước**; chỉ khi query/level/sort thực sự khác mới đặt page về 1 trong **cùng một lệnh navigate**. Nếu người dùng nhập lại đúng query hiện hành khi đang ở page 5, đây là **no-op**, không phải lệnh chuyển về page 1. Không cần Signal effect thứ hai tự reset page.

## 7. Mẫu đơn giản: bấm “Áp dụng” trước khi auto-sync

Đây là baseline để hiểu ranh giới: form là draft, URL là applied state; nút Áp dụng quyết định khi nào URL đổi.

```ts
apply(): void {
  const current = this.appliedFilters();
  const candidate = fromDraft(
    this.form.getRawValue(),
    current.page
  );

  if (sameFilters(candidate, current)) {
    return;
  }

  const next = { ...candidate, page: 1 };

  void this.router.navigate([], {
    relativeTo: this.route,
    queryParams: toQueryParams(next),
    queryParamsHandling: 'merge',
    replaceUrl: false
  });
}
```

`appliedFilters` là Signal chỉ đọc từ URL. **Đừng** gọi `appliedFilters.set(next)` trước khi Router xác nhận navigation; làm vậy tạo nguồn truth thứ hai.

Khi URL đổi từ Back/Forward, form được patch:

```ts
this.route.queryParamMap.pipe(
  map(fromQueryParamMap),
  distinctUntilChanged(sameFilters),
  takeUntilDestroyed(this.destroyRef)
).subscribe(applied => {
  this.form.patchValue({
    query: applied.query,
    level: applied.level,
    sort: applied.sort
  }, {
    emitEvent: false
  });
});
```

Với cơ chế Áp dụng, người dùng quyết định khi nào form draft trở thành URL. Đây là phương án **đơn giản, ít race** và phù hợp cho màn hình có nhiều bộ lọc phức tạp. Nếu UX yêu cầu tự đồng bộ khi gõ, cần thiết kế thêm luồng user edits và hủy debounce cũ.

## 8. Sơ đồ auto-sync hai chiều nhưng một nguồn truth

```text
         Angular Router URL
                 │
                 ▼
         queryParamMap
                 │
        parse + equality
                 │
        ┌────────┴──────────┐
        │                   │
        ▼                   ▼
 AppliedFilters Signal    patch form
        │                emitEvent:false
        │                   │
        ▼                   └── không phát user event
 HTTP switchMap
        │
     SearchVm → template

Người dùng đổi FormControl
                 │
                 ▼
      valueChanges (edit intent)
                 │
      debounce / revision guard
                 │
       compare with applied URL
                 │
      giống nhau ──→ NO OP
                 │ khác
                 ▼
          router.navigate
                 │
           URL cập nhật
                 └── quay về nguồn truth
```

### 8.1. Hai lớp chặn vòng lặp

**`emitEvent:false`** khi URL patch form ngăn vòng trực tiếp. **`sameFilters` trước navigate** ngăn lệnh điều hướng vô ích từ event lặp hoặc normalization.

Chỉ dùng một trong hai chưa đủ:

- Equality guard không ngăn những side effects khác nghe `valueChanges` khi route patch.
- `emitEvent:false` không chặn một watcher khác gửi navigate với cùng state.

### 8.2. Tránh hai effects đối xứng

```ts
// ANTI-PATTERN:
effect(() => {
  form.patchValue(filtersFromUrl());
});

effect(() => {
  router.navigate([], {
    queryParams: toQueryParams(draftSignal())
  });
});
```

Cả hai có thể phát sinh side effects từ một thay đổi của chính mình. Angular `computed`/NgRx selectors là read model, không nên tạo Router.navigate trong projector hoặc computed. Nếu dùng một effect làm adapter, vẫn cần source of truth và guard rõ ràng.

## 9. Reactive Form typed

```ts
// types đặt cạnh component

import {
  FormControl,
  FormGroup,
  ReactiveFormsModule
} from '@angular/forms';

import {
  LevelFilter,
  SortMode
} from './course-filters';

type FilterControls = {
  query: FormControl<string>;
  level: FormControl<LevelFilter>;
  sort: FormControl<SortMode>;
};

readonly form = new FormGroup<FilterControls>({
  query: new FormControl('', {
    nonNullable: true
  }),

  level: new FormControl<LevelFilter>('all', {
    nonNullable: true
  }),

  sort: new FormControl<SortMode>('price-asc', {
    nonNullable: true
  })
});
```

Đây là **fragment class** minh họa FormGroup, không phải top-level TypeScript hợp lệ khi tách riêng. Nó được ghép vào component hoàn chỉnh ở mục sau.

### 9.1. Tại sao `nonNullable`?

Giữ query là string và level/sort là unions sau `reset()`. Tránh phải xử lý `null` không nằm trong contract form. Khi dữ liệu lấy từ ngoài form, vẫn validate runtime.

### 9.2. Route → form patch

```ts
this.form.patchValue({
  query: applied.query,
  level: applied.level,
  sort: applied.sort
}, {
  emitEvent: false
});
```

Form chỉ có query/level/sort; `page` không tự thành FormControl. Nếu muốn UI chọn page number, thêm một command riêng với validation và history policy rõ.

## 10. Policy thời gian và lịch sử browser

Trong bài chọn:

- **Typing query:** debounce 250 ms và `replaceUrl:true` để các từ khóa trung gian không tạo liên tiếp history entries.
- **Level/sort:** không debounce, `replaceUrl:false` để Back có thể quay về lựa chọn trước.
- **Next/Previous page:** không debounce, `replaceUrl:false`.
- **Back/Forward:** chỉ route → form, không có form → router mới.

```ts
// Gõ query: thay history entry hiện tại.
router.navigate([], {
  relativeTo: route,
  queryParams: { q: 'rxjs' },
  queryParamsHandling: 'merge',
  replaceUrl: true
});

// Chọn level: cho phép một history entry mới.
router.navigate([], {
  relativeTo: route,
  queryParams: { level: 'advanced' },
  queryParamsHandling: 'merge',
  replaceUrl: false
});
```

`replaceUrl:false` **không bảo đảm** mọi call sẽ tạo một entry mới: Router có thể skip no-op, guards có thể từ chối hoặc navigation khác có thể hủy navigation này. App phải kiểm tra ý nghĩa của navigation, không chỉ gọi rồi coi đã thành công.

### 10.1. `queryParamsHandling:'merge'`

Từ `/courses?q=angular&utm_source=mail` đổi level sang advanced sẽ giữ query và unknown key `utm_source` theo policy merge. Nếu ứng dụng cần whitelist URL strict (bỏ unknown), hãy chọn serializer/hành vi khác và test; `merge` không tự là một chuẩn bảo mật hay privacy.

### 10.2. Xóa default bằng `null`

Đổi level về all truyền `level:null` để bỏ key trong canonical URL. Test browser/router thực để xác nhận theo Angular version, không chỉ so object arguments.

## 11. Vòng cập nhật gián tiếp do debounce cũ

Ngay cả khi route patch form với `emitEvent:false`, một timer từ user edit cũ vẫn có thể đẩy route ngược lại.

```text
T0 URL q=angular.
T1 Người dùng gõ 'rxjs' → timer 250 ms bắt đầu.
T2 Người dùng bấm Back → URL q=ngrx.
T3 Route patch form q=ngrx (emitEvent:false).
T4 Timer cũ của 'rxjs' hết hạn → navigate q=rxjs.
   Back vừa thực hiện bị ghi đè.
```

Bài sử dụng hai tầng:

1. `switchMap` cho **edit events**: user edit mới hủy timer edit trước.
2. `routeRevision`: khi applied filters từ URL đổi, timer được tạo ở revision cũ không còn được phát thành lệnh điều hướng.

### 11.1. Luồng hủy timer

```ts
type EditKind = 'typing' | 'level' | 'sort';

const edits$ = merge(
  this.form.controls.query.valueChanges.pipe(
    map((): EditKind => 'typing')
  ),
  this.form.controls.level.valueChanges.pipe(
    map((): EditKind => 'level')
  ),
  this.form.controls.sort.valueChanges.pipe(
    map((): EditKind => 'sort')
  )
);

const writes$ = edits$.pipe(
  switchMap(kind => {
    const revisionAtEdit = this.routeRevision;

    return (
      kind === 'typing'
        ? timer(250)
        : of(0)
    ).pipe(
      filter(() => revisionAtEdit === this.routeRevision),
      map(() => kind)
    );
  })
);
```

Khi level/sort đổi trong lúc đang gõ, một edit mới làm `switchMap` hủy timer typing cũ. Callback lấy **toàn form hiện hành**, không dùng một query string đã capture từ trước. Route thay từ Back/Forward khiến `routeRevision` mới, nên timer cũ không được đi tới `navigate`.

### 11.2. Ý nghĩa và giới hạn

Revision guard bảo vệ **timer chưa phát**, không tự rollback một `Router.navigate` đã bắt đầu. Angular Router quản lý các navigation cạnh tranh nhưng các hệ thống có nhiều nguồn navigation (auth redirect, modal, route reuse, guards async) cần coordinator/correlation ID chuyên biệt và tests riêng.

Bài tăng revision khi **semantic filters** thay qua `distinctUntilChanged(sameFilters)`, không theo mọi đổi fragment hoặc key tracking khác. Nếu cần hủy draft bởi mọi navigation, mở rộng revision policy một cách chủ đích.

## 12. Component standalone hoàn chỉnh

Mọi subscription quan trọng đều tạo **một lần** theo component owner; API network được bổ sung ở mục tiếp theo.

```ts
// courses-filter-lab.component.ts

import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject
} from '@angular/core';

import {
  FormControl,
  FormGroup,
  ReactiveFormsModule
} from '@angular/forms';

import {
  ActivatedRoute,
  Router
} from '@angular/router';

import {
  toSignal,
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';

import {
  distinctUntilChanged,
  filter,
  map,
  merge,
  of,
  shareReplay,
  switchMap,
  tap,
  timer
} from 'rxjs';

import {
  CourseFilters,
  LevelFilter,
  SortMode,
  fromDraft,
  fromQueryParamMap,
  sameFilters,
  toQueryParams
} from './course-filters';

type FilterControls = {
  query: FormControl<string>;
  level: FormControl<LevelFilter>;
  sort: FormControl<SortMode>;
};

type EditKind = 'typing' | 'level' | 'sort';

@Component({
  standalone: true,
  selector: 'app-courses-filter-lab',
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,

  template: `
    <form [formGroup]="form">
      <input
        aria-label="Tìm khóa học"
        formControlName="query"
      />

      <select
        aria-label="Trình độ"
        formControlName="level"
      >
        <option value="all">Tất cả</option>
        <option value="basic">Cơ bản</option>
        <option value="advanced">Nâng cao</option>
      </select>

      <select
        aria-label="Sắp xếp"
        formControlName="sort"
      >
        <option value="price-asc">Giá tăng dần</option>
        <option value="title-asc">Tên tăng dần</option>
      </select>
    </form>

    <p data-testid="applied-query">
      Query đang áp dụng: {{ filters().query }}
    </p>

    <p data-testid="applied-page">
      Trang: {{ filters().page }}
    </p>

    <button type="button" (click)="previousPage()">
      Trang trước
    </button>

    <button type="button" (click)="nextPage()">
      Trang sau
    </button>
  `
})
export class CoursesFilterLabComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  // Revision chỉ hủy user edit timers đã lỗi thời.
  private routeRevision = 0;

  readonly form = new FormGroup<FilterControls>({
    query: new FormControl('', {
      nonNullable: true
    }),
    level: new FormControl<LevelFilter>('all', {
      nonNullable: true
    }),
    sort: new FormControl<SortMode>(
      'price-asc',
      { nonNullable: true }
    )
  });

  private readonly routeFilters$ =
    this.route.queryParamMap.pipe(
      map(fromQueryParamMap),
      distinctUntilChanged(sameFilters),

      tap(filters => {
        this.routeRevision++;

        // Route → form: đây KHÔNG là user edit.
        this.form.patchValue({
          query: filters.query,
          level: filters.level,
          sort: filters.sort
        }, {
          emitEvent: false
        });
      }),

      shareReplay({
        bufferSize: 1,
        refCount: true
      })
    );

  // Applied filters readonly, chỉ đọc từ Router.
  readonly filters = toSignal(this.routeFilters$, {
    initialValue: fromQueryParamMap(
      this.route.snapshot.queryParamMap
    )
  });

  private readonly edits$ = merge(
    this.form.controls.query.valueChanges.pipe(
      map((): EditKind => 'typing')
    ),
    this.form.controls.level.valueChanges.pipe(
      map((): EditKind => 'level')
    ),
    this.form.controls.sort.valueChanges.pipe(
      map((): EditKind => 'sort')
    )
  );

  // Tạo một subscription duy nhất trong constructor.
  constructor() {
    this.edits$.pipe(
      switchMap(kind => {
        const revision = this.routeRevision;

        return (
          kind === 'typing'
            ? timer(250)
            : of(0)
        ).pipe(
          filter(() => revision === this.routeRevision),
          map(() => kind)
        );
      }),

      takeUntilDestroyed(this.destroyRef)
    ).subscribe(kind => {
      const current = this.filters();
      const candidate = fromDraft(
        this.form.getRawValue(),
        current.page
      );

      // Đừng reset page nếu user edit không đổi filter.
      if (sameFilters(candidate, current)) {
        return;
      }

      const next = { ...candidate, page: 1 };

      this.navigateFilters(
        next,
        kind === 'typing'
      );
    });
  }

  private navigateFilters(
    next: CourseFilters,
    replaceUrl: boolean
  ): void {
    if (sameFilters(next, this.filters())) {
      return;
    }

    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: toQueryParams(next),
      queryParamsHandling: 'merge',
      replaceUrl
    }).catch(error => {
      // Đặt logging/error reporting của ứng dụng tại đây.
      // Không mặc định router.navigate() luôn thành công.
      console.error('Filter navigation failed', error);
    });
  }

  nextPage(): void {
    const current = this.filters();

    if (current.page >= 9_999) return;

    this.navigateFilters({
      ...current,
      page: current.page + 1
    }, false);
  }

  previousPage(): void {
    const current = this.filters();

    if (current.page <= 1) return;

    this.navigateFilters({
      ...current,
      page: current.page - 1
    }, false);
  }
}
```

### 12.1. Tại sao thứ tự fields có ý nghĩa?

1. Injection context đã có `Router`, `ActivatedRoute`, `DestroyRef`.
2. Form đã khởi tạo trước `routeFilters$`.
3. `toSignal(routeFilters$)` subscribe ngay, nhận route hiện hành và patch form bằng `emitEvent:false`.
4. Subscription điều phối user edits được tạo **một lần trong constructor**, sau route bridge.
5. `takeUntilDestroyed` đóng edit stream/timer khi component destroy.

Không subscribe trong getter, `computed` hoặc template helper. `routeFilters$` dùng `shareReplay` trên **một instance**, nên nhiều consumers không chạy lại `tap` một cách độc lập.

### 12.2. `tap` ở route bridge là side effect có kiểm soát

`tap(filters => form.patchValue(...))` có side effect, nhưng nó là một **adapter imperative rõ chủ sở hữu**, khác `createSelector`/`computed` vốn nên thuần. Chỗ patch được gom vào một boundary thay vì phát sinh qua nhiều effects.

### 12.3. Khi component bị destroy

`toSignal` unsubscribe route source theo injection context (mặc định). `takeUntilDestroyed` hủy edit subscription và timer còn pending. Không tự suy rằng root-scoped API cache hoặc NgRx Store cũng bị hủy theo component; chúng có owner khác.

### 12.4. Limit của ví dụ auto-sync

Nếu nhiều `Router.navigate` bất đồng bộ đang cạnh tranh hoặc có redirects/guards phức tạp, cần thêm request/navigation coordinator theo yêu cầu app. Bài hiện xử lý **vòng trực tiếp và stale timer**; không hứa chính sách serializable navigation cho mọi router setup.

## 13. Pagination command không tạo vòng cập nhật

`nextPage` và `previousPage` đọc applied filters từ `filters()` rồi tạo một URL mới. Vì page không là FormControl, route patch query/level/sort với `emitEvent:false` **không sinh navigation mới**.

Ví dụ:

```text
/courses?q=angular&page=5
   → user gõ 'rxjs'
   → fromDraft(..., page=1)
   → /courses?q=rxjs
```

Nếu server trả `totalPages` hoặc page cursor, dùng metadata ấy để quyết định có Next hay không. Chỉ dựa vào `items.length` để suy hết trang có thể sai trong server pagination.

## 14. RxJS HTTP theo URL, không theo form draft

### 14.1. Domain API port

```ts
// course-search.api.ts

import { InjectionToken } from '@angular/core';
import { Observable } from 'rxjs';
import { CourseFilters } from './course-filters';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'basic' | 'advanced';
  readonly priceVnd: number;
}

export interface CoursePage {
  readonly items: readonly Course[];
  readonly totalCount: number;
}

export interface CourseSearchApi {
  search(filters: CourseFilters): Observable<CoursePage>;
}

export const COURSE_SEARCH_API =
  new InjectionToken<CourseSearchApi>('Course Search API');
```

### 14.2. Typed view model

```ts
// course-search.vm.ts

import { CoursePage } from './course-search.api';
import { CourseFilters } from './course-filters';

export type SearchVm =
  | {
      readonly kind: 'loading';
      readonly filters: CourseFilters;
    }
  | {
      readonly kind: 'ready';
      readonly filters: CourseFilters;
      readonly page: CoursePage;
    }
  | {
      readonly kind: 'error';
      readonly filters: CourseFilters;
      readonly message: string;
    };
```

### 14.3. Thêm fields vào component ở mục 12

```ts
// Bổ sung trong CoursesFilterLabComponent:
// import { catchError, startWith } from 'rxjs';
// import { COURSE_SEARCH_API } from './course-search.api';
// import { SearchVm } from './course-search.vm';

private readonly api = inject(COURSE_SEARCH_API);

private readonly searchVm$ = this.routeFilters$.pipe(
  switchMap(filters =>
    this.api.search(filters).pipe(
      map((page): SearchVm => ({
        kind: 'ready',
        filters,
        page
      })),

      catchError(() =>
        of<SearchVm>({
          kind: 'error',
          filters,
          message: 'Không tải được khóa học.'
        })
      ),

      startWith({
        kind: 'loading',
        filters
      } as SearchVm)
    )
  )
);

readonly searchVm = toSignal(this.searchVm$, {
  initialValue: {
    kind: 'loading',
    filters: this.filters()
  } as SearchVm
});
```

Trong dự án thật, cung cấp `COURSE_SEARCH_API` implementation trong DI. `searchVm$` và `searchVm` được tạo **một lần**, không đặt chúng trong getter. `routeFilters$` đã share một instance, nên đồng thời `toSignal(filters$)` và `toSignal(searchVm$)` không phải hai nguồn sự thật.

### 14.4. Cancellation A → B

```text
URL A: q=angular → GET A pending
URL B: q=rxjs    → switchMap unsubscribe GET A, start B
Response A       → không được đưa vào SearchVm của B
Response B       → ready với filters q=rxjs
```

Với Angular HttpClient Observable, unsubscribe thường hủy request phía client. Không tuyên bố backend đã rollback; với writes cần idempotency/version hoặc transaction strategy.

### 14.5. Lỗi HTTP không giết URL stream

`catchError` nằm **bên trong** `switchMap`, cho phép lần query A lỗi 503 trở thành `kind:'error'`, nhưng khi URL chuyển B, API vẫn được gọi. Nếu đặt catch ở outer rồi trả `of(errorVm)`, outer có thể complete và mất khả năng xử lý các route transitions tiếp theo.

### 14.6. Success rỗng và error khác nhau

API `{items:[],totalCount:0}` với HTTP thành công là `kind:'ready'`. HTTP fail là `kind:'error'`. Không chuyển mọi error thành `[]` khiến UI báo “không có kết quả” khi server đang lỗi.

## 15. Các biến thể vòng lặp ngoài `patchValue`

- **Hai effects đối xứng:** một effect copy URL vào form Signal; effect kia navigate mỗi khi form đổi. Cả hai có thể kích hoạt nhau.
- **NgRx router→store→router:** action “filters hydrated from URL” bị một effect khác diễn giải lại thành “user requested change” rồi navigate cùng URL.
- **Hai subscriptions chồng nhau:** subscribe cả `form.valueChanges` lẫn từng `control.valueChanges` làm một edit tạo hai navigation intents.
- **Canonicalization không guard:** route phát query params, callback luôn navigate về URL “sạch”, tạo redirects lặp.
- **Selector/computed có side effect:** gọi `router.navigate` trong `createSelector`/`computed`; một phép đọc giao diện vô tình kích hoạt command.
- **Array/string object identity:** so reference của raw `ParamMap` rồi coi cùng nội dung là thay đổi.
- **Pending debounce không bị hủy:** `emitEvent:false` không hủy timer cũ được tạo bởi user trước Back/Forward.

Cách sửa chung là **một nguồn truth, một chỗ chuyển mỗi chiều, một command pipeline, một equality contract và cleanup theo owner**.


## 16. Kiểm thử pure functions trước khi chạy Router

Đây là tầng **đơn giản nhất và đáng tin nhất**. `normalizeQuery`, `parseLevel`, `parseSort`, `parsePage`, `fromQueryParamMap`, `toQueryParams`, `sameFilters` không cần TestBed, browser hay timers.

### 16.1. Dùng `convertToParamMap`

```ts
// course-filters.spec.ts

import {
  convertToParamMap
} from '@angular/router';

import {
  DEFAULT_FILTERS,
  fromQueryParamMap,
  normalizeQuery,
  parseLevel,
  parsePage,
  parseSort,
  sameFilters,
  toQueryParams
} from './course-filters';

describe('course filter contract', () => {
  it('URL không có params trả defaults', () => {
    const params = convertToParamMap({});

    expect(fromQueryParamMap(params))
      .toEqual(DEFAULT_FILTERS);
  });

  it('đọc đúng deep link', () => {
    const params = convertToParamMap({
      q: '  RxJS   Operators ',
      level: 'advanced',
      sort: 'title-asc',
      page: '2'
    });

    expect(fromQueryParamMap(params)).toEqual({
      query: 'RxJS Operators',
      level: 'advanced',
      sort: 'title-asc',
      page: 2
    });
  });
});
```

### 16.2. Kiểm thử invalid values theo bảng

```ts
it('không tin enum và page từ URL', () => {
  expect(parseLevel('expert')).toBe('all');
  expect(parseLevel('advanced')).toBe('advanced');

  expect(parseSort('desc')).toBe('price-asc');
  expect(parseSort('title-asc')).toBe('title-asc');

  const cases: ReadonlyArray<{
    raw: string | null;
    expected: number;
  }> = [
    { raw: null, expected: 1 },
    { raw: '', expected: 1 },
    { raw: '0', expected: 1 },
    { raw: '-2', expected: 1 },
    { raw: '02', expected: 1 },
    { raw: '1.5', expected: 1 },
    { raw: 'abc', expected: 1 },
    { raw: '2', expected: 2 },
    { raw: '9999', expected: 9999 },
    { raw: '10000', expected: 1 }
  ];

  for (const c of cases) {
    expect(parsePage(c.raw))
      .withContext('page=' + String(c.raw))
      .toBe(c.expected);
  }
});
```

### 16.3. Query normalization và Unicode

```ts
it('trim/gộp whitespace mà không tự lowercase', () => {
  expect(normalizeQuery('  RxJS   Operators  '))
    .toBe('RxJS Operators');

  expect(normalizeQuery('  Tín   hiệu  '))
    .toBe('Tín hiệu');

  expect(normalizeQuery(' x '.repeat(100)).length)
    .toBeLessThanOrEqual(80);
});
```

Sử dụng `String.prototype.slice` theo code units UTF-16 có thể cắt giữa một surrogate pair ở ranh giới 80 ký tự (ví dụ emoji). Nếu app cần độ dài theo grapheme clusters, dùng một chính sách Unicode rõ (`Intl.Segmenter`/validation backend), thay vì coi `slice(0,80)` luôn tương đương “80 ký tự người dùng nhìn thấy”.

### 16.4. Serialize các keys default

```ts
it('xóa default params bằng null', () => {
  expect(toQueryParams(DEFAULT_FILTERS)).toEqual({
    q: null,
    level: null,
    sort: null,
    page: null
  });

  expect(toQueryParams({
    query: 'Angular & RxJS',
    level: 'basic',
    sort: 'title-asc',
    page: 3
  })).toEqual({
    q: 'Angular & RxJS',
    level: 'basic',
    sort: 'title-asc',
    page: 3
  });
});
```

Test này mới chứng minh **params object**. Angular Router integration test ở phần sau phải xác minh URL serialize và removal thực tế.

### 16.5. So semantic equality thay vì object identity

```ts
it('hai filters object mới cùng nghĩa là bằng nhau', () => {
  const a = {
    ...DEFAULT_FILTERS,
    query: 'rxjs'
  };

  const b = {
    ...DEFAULT_FILTERS,
    query: 'rxjs'
  };

  expect(a).not.toBe(b);
  expect(sameFilters(a, b)).toBeTrue();
  expect(sameFilters(a, {
    ...b,
    page: 2
  })).toBeFalse();
});
```

### 16.6. Bảo toàn tính thuần

Không mutate `ParamMap` hoặc `DEFAULT_FILTERS` từ trong parse/serialize. Dùng `Object.freeze` trên fixture object nếu muốn bắt những sửa đổi vô tình. Một pure parsing test không cần `fakeAsync` hoặc `HttpTestingController`.

## 17. RouterTestingHarness: deep link và route → form không phát ngược

Khi các pure functions pass, cần xác nhận **Angular Router thực sự tạo và phát queryParamMap**. Dùng `RouterTestingHarness` cho route integration thay vì tạo một `ActivatedRoute` giả thiếu behavior quan trọng.

### 17.1. Test setup

```ts
// courses-filter-lab.component.spec.ts

import {
  TestBed
} from '@angular/core/testing';

import {
  provideRouter,
  Router
} from '@angular/router';

import {
  RouterTestingHarness
} from '@angular/router/testing';

import {
  CoursesFilterLabComponent
} from './courses-filter-lab.component';

describe('Course filter URL sync', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{
          path: 'courses',
          component: CoursesFilterLabComponent
        }])
      ]
    });
  });

  it('mở deep link → form và Signal đúng URL', async () => {
    const harness = await RouterTestingHarness.create();

    const component = await harness.navigateByUrl(
      '/courses?q=rxjs&level=advanced&sort=title-asc&page=2',
      CoursesFilterLabComponent
    );

    expect(component.form.getRawValue()).toEqual({
      query: 'rxjs',
      level: 'advanced',
      sort: 'title-asc'
    });

    expect(component.filters()).toEqual({
      query: 'rxjs',
      level: 'advanced',
      sort: 'title-asc',
      page: 2
    });

    expect(
      TestBed.inject(Router).url
    ).toContain('q=rxjs');
  });
});
```

### 17.2. Tại sao test cả form và applied Signal?

Một test chỉ thấy `router.url` đúng không chứng minh form đã patch. Ngược lại, một form test có thể pass dù `filters()` không nhận route update vì component giữ một writable copy không đồng bộ.

Cần xác minh **hai consumer của một nguồn**: applied state nhận URL và form nhận projection của state đó.

### 17.3. Test route thay mà không tạo user edits

```ts
it('route thay nhưng không emit form valueChanges', async () => {
  const harness = await RouterTestingHarness.create();

  const component = await harness.navigateByUrl(
    '/courses?q=angular',
    CoursesFilterLabComponent
  );

  const seen: string[] = [];

  const sub = component.form.controls.query
    .valueChanges.subscribe(value => {
      seen.push(value);
    });

  const router = TestBed.inject(Router);

  // Spy chỉ vào Router.navigate của component;
  // RouterTestingHarness dùng navigation API riêng.
  const navigateSpy = spyOn(router, 'navigate')
    .and.callThrough();

  await harness.navigateByUrl(
    '/courses?q=rxjs&level=basic',
    CoursesFilterLabComponent
  );

  expect(component.form.controls.query.value)
    .toBe('rxjs');

  expect(component.form.controls.level.value)
    .toBe('basic');

  expect(seen).toEqual([]);
  expect(navigateSpy).not.toHaveBeenCalled();

  sub.unsubscribe();
});
```

Nếu test harness/version tạo lại component dù route config giống nhau, assertions trên instance cũ sẽ không phù hợp; trong Angular Router reuse mặc định khi cùng route config, instance thường được giữ. Để bảo đảm trong dự án có custom RouteReuseStrategy, hãy kiểm tra instance được trả về từ lần navigate thứ hai và yêu cầu reuse cụ thể trong test setup. Không dùng test này làm cam kết mọi router setup đều reuse component.

### 17.4. Test invalid URL không ép control type sai

```ts
it('invalid query params được hiểu thành defaults', async () => {
  const harness = await RouterTestingHarness.create();

  const component = await harness.navigateByUrl(
    '/courses?level=expert&sort=desc&page=0',
    CoursesFilterLabComponent
  );

  expect(component.filters()).toEqual({
    query: '',
    level: 'all',
    sort: 'price-asc',
    page: 1
  });

  expect(component.form.getRawValue()).toEqual({
    query: '',
    level: 'all',
    sort: 'price-asc'
  });
});
```

`RouterTestingHarness` điều hướng thật trong test, nhưng các inputs/URLs trong bài vẫn chỉ là fixture.

### 17.5. Browser Back khác “navigate về URL trước”

Một test gọi `harness.navigateByUrl(previousUrl)` chứng minh **route transition → form projection**; nó chưa xác nhận browser **history stack** có những entries nào sau `replaceUrl`/`push`. Muốn xác nhận Back/Forward thực, dùng `Location` với test location mocks theo Angular version hoặc E2E browser history. Không gọi mọi điều hướng trong harness là “Back test” nếu không có một thao tác history.

## 18. Test command → Router với no-op guard và params merge

Ở tầng này, đặt spy trên `router.navigate` để kiểm số lệnh do **component tự tạo**, không chỉ nhìn URL cuối.

### 18.1. Chọn level tạo một navigation có semantics mới

```ts
it('đổi level dùng merge và giữ unknown param', async () => {
  const harness = await RouterTestingHarness.create();

  const component = await harness.navigateByUrl(
    '/courses?q=angular&utm_source=mail',
    CoursesFilterLabComponent
  );

  const router = TestBed.inject(Router);
  const navigateSpy = spyOn(router, 'navigate')
    .and.callThrough();

  component.form.controls.level.setValue('advanced');

  await harness.fixture.whenStable();

  expect(navigateSpy).toHaveBeenCalledTimes(1);

  const args = navigateSpy.calls.mostRecent().args[1];

  expect(args?.replaceUrl).toBeFalse();
  expect(args?.queryParamsHandling).toBe('merge');

  expect(router.url).toContain('q=angular');
  expect(router.url).toContain('level=advanced');
  expect(router.url).toContain('utm_source=mail');
});
```

### 18.2. No-op khi gán lại cùng level, kể cả ở page 2

```ts
it('cùng level trên page 2 không reset về page 1', async () => {
  const harness = await RouterTestingHarness.create();

  const component = await harness.navigateByUrl(
    '/courses?q=rxjs&level=advanced&page=2',
    CoursesFilterLabComponent
  );

  const router = TestBed.inject(Router);
  const spy = spyOn(router, 'navigate').and.callThrough();

  // Reactive Form có thể emit dù setValue bằng giá trị cũ.
  component.form.controls.level.setValue('advanced');

  await harness.fixture.whenStable();

  expect(spy).not.toHaveBeenCalled();
  expect(component.filters().page).toBe(2);
  expect(router.url).toContain('page=2');
});
```

Test này bắt lỗi nếu code luôn `fromDraft(form,1)` rồi compare full filters: ở page 2 nó sẽ navigate về page 1 dù filter không đổi. Mẫu đã dùng `fromDraft(form,current.page)` để so trước rồi mới reset page nếu có criteria thay đổi thật.

### 18.3. Đổi filter mới thì reset page

```ts
it('đổi sort trên page 5 đặt page về 1', async () => {
  const harness = await RouterTestingHarness.create();

  const component = await harness.navigateByUrl(
    '/courses?q=angular&page=5',
    CoursesFilterLabComponent
  );

  component.form.controls.sort.setValue('title-asc');

  await harness.fixture.whenStable();

  const router = TestBed.inject(Router);

  expect(component.filters().page).toBe(1);
  expect(component.filters().sort).toBe('title-asc');

  expect(router.url).toContain('sort=title-asc');
  expect(router.url).not.toContain('page=5');
});
```

### 18.4. Quay về default thì xóa key

```ts
it('level=all xóa level key khỏi URL', async () => {
  const harness = await RouterTestingHarness.create();

  const component = await harness.navigateByUrl(
    '/courses?level=advanced',
    CoursesFilterLabComponent
  );

  component.form.controls.level.setValue('all');

  await harness.fixture.whenStable();

  const router = TestBed.inject(Router);
  const tree = router.parseUrl(router.url);

  expect(tree.queryParams['level']).toBeUndefined();
  expect(component.filters().level).toBe('all');
});
```

Dùng `router.parseUrl` để kiểm đúng **query param đã bị xóa**, tránh false positive khi so `url.includes('level=')` với URL có tên key gần giống.

### 18.5. Test URL encoding

```ts
it('không encode query hai lần', async () => {
  const harness = await RouterTestingHarness.create();

  const component = await harness.navigateByUrl(
    '/courses',
    CoursesFilterLabComponent
  );

  component.form.controls.level.setValue('basic');

  await harness.fixture.whenStable();

  // Kiểm serialize bằng Router; không chạy debounce ở đây.
  const router = TestBed.inject(Router);

  const tree = router.createUrlTree(['/courses'], {
    queryParams: { q: 'Angular & RxJS' }
  });

  const serialized = router.serializeUrl(tree);

  expect(serialized).not.toContain('%2526');
  expect(serialized).toContain('%26');
  expect(
    router.parseUrl(serialized).queryParams['q']
  ).toBe('Angular & RxJS');
});
```

`createUrlTree(['/courses'],...)` tạo URL tuyệt đối cho kiểm thử encoding; không giả định `TestBed.inject(ActivatedRoute)` root sẽ luôn tương ứng route của component. Các test khác sử dụng `component.navigateFilters` gián tiếp nên đã có injected route đúng.

## 19. Virtual time: kiểm tra debounce và revision gate

Đo thời gian bằng `setTimeout(...,300)` thật sẽ làm test chậm và dễ bất ổn. Với RxJS, tách quy tắc time thành helper thuần để dùng `TestScheduler`.

### 19.1. Extract một helper cho edit intents

```ts
// filter-edit-gate.ts

import {
  Observable,
  of,
  timer,
  filter,
  map,
  switchMap
} from 'rxjs';

export type EditKind = 'typing' | 'level' | 'sort';

export function gateFilterEdits(
  edits$: Observable<EditKind>,
  getRouteRevision: () => number,
  typingDelayMs = 250
): Observable<EditKind> {
  return edits$.pipe(
    switchMap(kind => {
      const revisionAtEdit = getRouteRevision();

      return (
        kind === 'typing'
          ? timer(typingDelayMs)
          : of(0)
      ).pipe(
        filter(() =>
          revisionAtEdit === getRouteRevision()
        ),
        map(() => kind)
      );
    })
  );
}
```

Helper này mô tả logic giống component, không có Router/Form hay side effects. Nếu đã trích helper để dùng production, component nên gọi helper này thay vì duy trì hai bản logic riêng. Trong bài, đó là một **bước refactor tùy chọn để test virtual time**.

### 19.2. Test edit mới hủy timer cũ

```ts
// filter-edit-gate.spec.ts

import {
  TestScheduler
} from 'rxjs/testing';

import {
  gateFilterEdits
} from './filter-edit-gate';

it('level edit hủy hai typing timers trước đó', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => {
      expect(actual).toEqual(expected);
    }
  );

  scheduler.run(({
    hot,
    expectObservable
  }) => {
    const edits$ = hot(
      'a-b-c-----|',
      {
        a: 'typing' as const,
        b: 'typing' as const,
        c: 'level' as const
      }
    );

    // Dùng 3 virtual frames thay 250 ms.
    const output$ = gateFilterEdits(
      edits$,
      () => 0,
      3
    );

    // a@0: timer bị b@2 hủy.
    // b@2: timer bị c@4 hủy.
    // c@4: immediate emission; không còn typing timer.
    expectObservable(output$).toBe(
      '----l-----|',
      { l: 'level' }
    );
  });
});
```

Test này không khẳng định mọi hành động level trong production luôn chạy ở frame 4; **đó là timeline giả định trong marble test**.

### 19.3. Test Back/Forward tăng revision trước khi timer hết

```ts
it('route mới vô hiệu hóa typing timer cũ', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => {
      expect(actual).toEqual(expected);
    }
  );

  scheduler.run(({
    hot,
    expectObservable
  }) => {
    let routeRevision = 0;

    // URL đổi tại frame 3, trước typing timer frame 5.
    const routeChanges$ = hot('---r---|');

    const routeSub = routeChanges$.subscribe(() => {
      routeRevision++;
    });

    const edits$ = hot('a------|', {
      a: 'typing' as const
    });

    const output$ = gateFilterEdits(
      edits$,
      () => routeRevision,
      5
    );

    expectObservable(output$).toBe(
      '-------|'
    );

    // Subscription test ở virtual time đóng khi run kết thúc;
    // ở code thật outer owner phải unsubscribe.
    void routeSub;
  });
});
```

Ở frame 5, predicate thấy `revisionAtEdit=0` nhưng `routeRevision=1` nên không phát lệnh navigate. Đây là bằng chứng chống **stale timer**, khác với `emitEvent:false` chống loop trực tiếp.

### 19.4. Cần test kết hợp timer và Router thật không?

Có, nếu feature quan trọng. Virtual test chứng minh helper; Router integration test chứng minh URL/form. Một test UI end-to-end hoặc TestBed fakeAsync có thể ghép cả hai, nhưng đừng tạo hàng loạt test chỉ đợi `setTimeout(250)` rồi suy đó là chắc chắn.

Khi test dùng `fakeAsync/tick`, cần đồng bộ thêm các microtasks của `Router.navigate`. Một `tick(250)` chỉ kiểm timer không tự đảm bảo navigation Promise đã resolve.

## 20. HttpTestingController: request A bị hủy theo URL B

`RouterTestingHarness` test URL/form; `HttpTestingController` test HTTP cancellation. Để tránh trộn Router navigation timing với XHR pending, ta dùng một stream applied filters giả được điều khiển bằng `Subject` và cùng toán tử `switchMap`.

### 20.1. Adapter HTTP trong bài

```ts
// http-course-search.api.ts

import {
  Injectable,
  inject
} from '@angular/core';

import {
  HttpClient
} from '@angular/common/http';

import {
  CourseFilters
} from './course-filters';

import {
  CoursePage,
  CourseSearchApi
} from './course-search.api';

@Injectable()
export class HttpCourseSearchApi implements CourseSearchApi {
  private readonly http = inject(HttpClient);

  search(filters: CourseFilters) {
    return this.http.get<CoursePage>(
      '/api/courses',
      {
        params: {
          q: filters.query,
          level: filters.level,
          sort: filters.sort,
          page: filters.page
        }
      }
    );
  }
}
```

`'/api/courses'` là endpoint giả định cho test. Khi dùng trong app thật, map query params/backend API schema và auth policy theo dự án.

### 20.2. Kiểm chứng unsubscribe khi B đến

```ts
// route-search.http.spec.ts

import {
  TestBed
} from '@angular/core/testing';

import {
  provideHttpClient
} from '@angular/common/http';

import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

import {
  Subject,
  switchMap
} from 'rxjs';

import {
  CourseFilters,
  DEFAULT_FILTERS
} from './course-filters';

import {
  HttpCourseSearchApi
} from './http-course-search.api';

import {
  CoursePage
} from './course-search.api';

describe('applied filters → HTTP latest-only', () => {
  let api: HttpCourseSearchApi;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        HttpCourseSearchApi
      ]
    });

    api = TestBed.inject(HttpCourseSearchApi);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('B đến thì GET A cancelled, chỉ output B', () => {
    const filters$ = new Subject<CourseFilters>();
    const pages: CoursePage[] = [];

    const sub = filters$.pipe(
      switchMap(filters => api.search(filters))
    ).subscribe(page => {
      pages.push(page);
    });

    filters$.next({
      ...DEFAULT_FILTERS,
      query: 'angular'
    });

    const reqA = httpMock.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'angular'
    );

    filters$.next({
      ...DEFAULT_FILTERS,
      query: 'rxjs'
    });

    expect(reqA.cancelled).toBeTrue();

    const reqB = httpMock.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'rxjs'
    );

    reqB.flush({
      items: [{
        id: 'C202',
        title: 'RxJS Operators',
        level: 'advanced',
        priceVnd: 180_000
      }],
      totalCount: 1
    });

    expect(pages.length).toBe(1);
    expect(pages[0].items.map(c => c.id))
      .toEqual(['C202']);

    sub.unsubscribe();
  });
});
```

### 20.3. Error A rồi query B vẫn hoạt động

```ts
it('catchError trong inner giữ outer route stream sống', () => {
  const filters$ = new Subject<CourseFilters>();
  const seen: Array<'ready' | 'error'> = [];

  const sub = filters$.pipe(
    switchMap(filters =>
      api.search(filters).pipe(
        map(() => 'ready' as const),
        catchError(() => of('error' as const))
      )
    )
  ).subscribe(kind => {
    seen.push(kind);
  });

  filters$.next({
    ...DEFAULT_FILTERS,
    query: 'angular'
  });

  const reqA = httpMock.expectOne(req =>
    req.params.get('q') === 'angular'
  );

  reqA.flush(
    { message: 'Server unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  filters$.next({
    ...DEFAULT_FILTERS,
    query: 'rxjs'
  });

  const reqB = httpMock.expectOne(req =>
    req.params.get('q') === 'rxjs'
  );

  reqB.flush({
    items: [],
    totalCount: 0
  });

  expect(seen).toEqual(['error', 'ready']);

  sub.unsubscribe();
});
```

Đoạn test bổ sung `map`, `catchError`, `of` imports từ `rxjs` khi ghép vào spec thật. Điểm kiểm tra là **outer sống sau lỗi inner**, không ép HTTP error thành success rỗng ở UI.

### 20.4. Phạm vi của các tests

- `reqA.cancelled` xác nhận HTTP request A bị hủy **ở client testing layer**, không bảo đảm server rollback.
- `pages` chỉ nhận B không tự chứng minh Router navigation đúng URL; đó là test riêng.
- `httpMock.verify()` kiểm outstanding requests của controller; không kiểm browser history.
- Dữ liệu sample C202 là fixture; không gọi mạng thật.
- Nếu API adapter bọc Promise/SDK không cancel, cần request generation guard riêng khi kết quả từ tác vụ cũ vẫn có thể ghi state.

## 21. Back/Forward và history: kiểm thử đúng thao tác

### 21.1. Dòng history kỳ vọng

Giả sử trang trước là `/dashboard`:

```text
H0 /dashboard
   user mở /courses?q=angular
H1 /courses?q=angular

   user gõ query rxjs (replaceUrl:true)
H1 /courses?q=rxjs

   user chọn level advanced (replaceUrl:false)
H2 /courses?q=rxjs&level=advanced

   Back
H1 /courses?q=rxjs

   Back
H0 /dashboard
```

**Không** kỳ vọng Back phục hồi `q=angular` sau typing vì policy đã chọn dùng `replaceUrl:true`: lịch sử hiện tại bị thay, không thêm entry mới.

### 21.2. Một trường hợp filter trước có thể quay lại

Nếu người dùng đã mở một deep link khác dưới dạng **navigation history entry riêng**, rồi sau đó thay level/sort với `replaceUrl:false`, Back sẽ trở về entry cũ. Form nhận URL cũ mà không cần user event. Đừng dùng ví dụ chỉ có một entry được replace để test “Back qua từng ký tự đã gõ”.

### 21.3. Test browser-history thật

Có thể dùng `Location.back()/forward()` với location mocks theo Angular version hoặc chạy Playwright/Cypress/E2E. Những assertions cần có:

1. URL hiện tại và `filters()` có cùng q/level/sort/page.
2. Form controls bằng applied filters của URL.
3. Đếm `FormControl.valueChanges` không tăng do route patch.
4. Không có một `Router.navigate` mới do chính route→form sync sinh ra.
5. Nếu search đang chạy, GET của URL rời đi được hủy, GET URL mới được tạo.
6. Pending query typing timer không khôi phục URL bị Back rời đi.

`RouterTestingHarness.navigateByUrl` chỉ kiểm **navigation-driven updates**; không tự là phép kiểm tra `history.back()`.

### 21.4. Khi reload

Một trang được reload từ `/courses?q=rxjs&level=advanced` phải parse từ URL đầu tiên, không để một localStorage draft cũ ghi đè bộ lọc đã chia sẻ. Nếu muốn nhớ bộ lọc giữa những lần truy cập `/courses` không có params, có thể dùng defaults từ preferences nhưng phải phân biệt **URL explicit** với **saved preferences**, thiết kế precedence rule và test riêng.

## 22. Canonical URL rewrite là một lựa chọn có guard

Bài mặc định **parse invalid → fallback** mà chưa tự rewrite. Nếu yêu cầu URL sạch, có thể tạo một **canonicalization adapter**. Không được gọi `navigate` vô điều kiện mỗi lần `queryParamMap` phát.

### 22.1. So UrlTree đã serialize với URL hiện tại

```ts
function canonicalizeIfNeeded(
  router: Router,
  route: ActivatedRoute,
  filters: CourseFilters
): Promise<boolean> {
  const desired = router.createUrlTree([], {
    relativeTo: route,
    queryParams: toQueryParams(filters),
    queryParamsHandling: 'merge',
    preserveFragment: true
  });

  if (router.serializeUrl(desired) === router.url) {
    return Promise.resolve(false);
  }

  // Chỉ replace khi URL khác thực.
  return router.navigateByUrl(desired, {
    replaceUrl: true
  });
}
```

### 22.2. Vì sao phải thận trọng?

- `router.url` có thể khác về thứ tự query keys hoặc encoding dù semantic filters giống nhau.
- `merge` giữ unknown keys; nếu policy muốn bỏ, phải dùng whitelist.
- Khi deep link `?page=0` bị rewrite, `page` sẽ bị xóa vì fallback=1.
- `preserveFragment:true` cần khi fragment là trạng thái hợp lệ cần giữ.
- Canonical rewrite phát một route navigation mới; nếu không có equality guard, có thể gây vòng lặp.
- Một navigation khác đang chạy có thể làm snapshot đang canonicalize trở nên stale; dùng coordinator phù hợp nếu ứng dụng có guards/redirects phức tạp.

Mẫu trên là **hàm lựa chọn**, không nên gọi tùy tiện từ mọi selector, computed hay template getter. Thiết lập một owner rõ và test navigation count.

### 22.3. Khi không nên rewrite

Nếu URL đang được external provider ký bằng chữ ký dựa trên raw query string, rewrite có thể làm chữ ký invalid. Nếu query params chứa state của feature khác hoặc OAuth flow, `merge`/canonicalization cần được thiết kế theo toàn route schema, không chỉ filter. Với ứng dụng có compliance yêu cầu, không tự chuẩn hóa URL nếu chưa biết side effect.

## 23. Quy tắc bảo mật và cache khi filter nằm trên URL

### 23.1. URL có thể bị ghi lại ở nhiều nơi

Browser history, analytics, server logs và referrer có thể chứa query params. Không đưa credentials, access tokens, thông tin bí mật hoặc dữ liệu nhạy cảm vào `q` chỉ vì “router sync tiện”.

### 23.2. Backend luôn validate lại

TypeScript union trong form không ngăn người dùng gửi `?level=admin` hoặc `?page=999999999`. Frontend parse giúp UI ổn định nhưng backend vẫn cần authorize/filter theo user/tenant và chống query abuse phù hợp.

### 23.3. Cache key phải gồm mọi chiều ảnh hưởng response

Nếu API cache theo:

```text
q + level + sort + page
```

nhưng còn có `tenantId`, `category`, auth scope hoặc version dữ liệu, cache có thể trả sai tập. Cần key và invalidation đầy đủ, không dùng `shareReplay(1)` như một cache endpoint đa tham số tự động.

### 23.4. URL replace và sharing không đồng nghĩa server cache

`replaceUrl:true` chỉ thay browser history entry; nó không invalidate HTTP cache hoặc NgRx Entity state. Router query thay là một **event nguồn** cho pipeline; cache/result policy là lớp kiến trúc khác.

### 23.5. Đổi tenant/authorization phải được ưu tiên

Nếu auth scope thay, request thuộc tenant cũ không được tiếp tục ghi UI; có thể cần reset view ngay, hủy request và clear cache theo scope. Không trì hoãn security-context change chỉ vì query input đang debounce. Đây là lý do nên **tách scope state/commands** khỏi keystroke stream khi ứng dụng thực có tenant.

## 24. Nếu dùng NgRx Store: đừng biến route hydration thành user command

Trong ứng dụng dùng NgRx, một feature có thể cần state bộ lọc để selectors tạo view model. Điểm nguy hiểm là có **hai đường cập nhật**: Router đọc URL, Store nhận action; rồi một Effect quan sát Store và lại navigate.

### 24.1. Phân biệt hai ý định bằng action names

```ts
// filters.actions.ts

import {
  createActionGroup,
  props
} from '@ngrx/store';

import {
  CourseFilters
} from './course-filters';

export const FiltersActions = createActionGroup({
  source: 'Courses Filters',

  events: {
    'URL Observed':
      props<{ filters: CourseFilters }>(),

    'User Requested':
      props<{ filters: CourseFilters }>()
  }
});
```

**`urlObserved`** có nghĩa “Router đã thay trạng thái áp dụng”; reducer có thể cập nhật Store read model.

**`userRequested`** có nghĩa “người dùng muốn áp dụng bộ lọc này”; adapter có thể điều hướng. Không tự dispatch action userRequested mỗi khi Store nhận urlObserved.

### 24.2. Luồng đúng

```text
Router queryParamMap
      │
      ▼
FiltersActions.urlObserved
      │
      ▼
Reducer lưu appliedFilters
      │
      ▼
Selector / Store.selectSignal
      │
      ▼
Template UI

User event
      │
      ▼
FiltersActions.userRequested
      │
      ▼
NgRx Effect / Router adapter
      │    sameFilters guard
      ▼
router.navigate(...)
      │
      ▼
Router emits queryParamMap
      │
      └── urlObserved (không lại thành userRequested)
```

### 24.3. Effect điều hướng phải giữ đúng owner/intent

```ts
// Pseudocode gần TypeScript cho adapter:
readonly navigateFilters$ = createEffect(
  () => this.actions$.pipe(
    ofType(FiltersActions.userRequested),

    tap(({ filters }) => {
      const applied = fromQueryParamMap(
        this.route.snapshot.queryParamMap
      );

      if (sameFilters(filters, applied)) return;

      void this.router.navigate([], {
        relativeTo: this.route,
        queryParams: toQueryParams(filters),
        queryParamsHandling: 'merge'
      });
    })
  ),
  { dispatch: false }
);
```

Các dependencies `this.actions$`, `this.route`, `this.router` cần được inject/cung cấp theo feature owner. Đây là **mẫu kiến trúc**; nếu route-scoped `ActivatedRoute` được inject vào root Effect có thể không chỉ tới route đúng. Trong dự án thật, đưa route identity/URL tree vào action hoặc dùng `@ngrx/router-store`/router selectors đã đăng ký đúng scope. Đồng thời xử lý navigation Promise/error thay vì fire-and-forget nếu UX có yêu cầu.

### 24.4. Không duy trì hai writable filters không có agreement

Nếu NgRx Store cũng có `filters` và Router cũng có `filters`, phải chọn:

- Router authoritative, Store là projection/read model; hoặc
- Store authoritative, Router là serialized output và cần guard chống echo.

Bài chọn **Router authoritative** cho applied filters. Đây là quyết định kiến trúc, không phải NgRx bắt buộc luôn phải như thế.

### 24.5. Nếu đã dùng `@ngrx/router-store`

Có thể dùng router state selectors/actions thay `ActivatedRoute.queryParamMap` ở nhiều components. Tránh vừa subscribe direct Router vừa subscribe store router events rồi dispatch cùng action hai lần. Kiểm tra provider/middleware phiên bản NgRx đã pin; test rằng một user edit dẫn tới **một semantic applied state transition**.

## 25. Ma trận lỗi và dấu hiệu chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Phép thử | Sửa |
| --- | --- | --- | --- |
| URL liên tục thay đi đổi lại | Route patch form phát `valueChanges` | Spy navigate + form emissions | `emitEvent:false` |
| URL không đổi nhưng action/analytics lặp | Thiếu no-op guard | Gán cùng level/sort | `sameFilters` |
| Back bị tự quay về filter vừa gõ | Timer debounce cũ chưa hủy | Gõ → Back trong 250 ms | Revision gate/cancel timer |
| Chọn level tạo hai requests | Subscribe cả form và controls | Đếm navigation intents | Một edit pipeline |
| Query cũ ghi đè level mới | Capture stale draft trước timer | Gõ query → chọn level | `switchMap`/đọc current form |
| Page 2 tự về page 1 dù input giống hệt | So với `fromDraft(...,1)` quá sớm | Set same level ở page 2 | So criteria tại current page trước |
| Thay filter mới vẫn ở page 5 | Không reset page | Query thay khi đang page 5 | Next filters có page=1 |
| Xóa level về all mà URL còn `level=all` | Không serialize canonical | Parse URL sau nav | `level:null` |
| Đổi sort làm mất tracking param | Replace query params không merge | Test `utm_source` | `merge` hoặc schema toàn route |
| Search chạy từ draft trước URL | API đọc form trực tiếp | Gõ khi debounce chưa hết | API đọc routeFilters$ |
| HTTP lỗi rồi không tìm tiếp | `catchError` đặt outer | A 503, B success | Catch trong inner |
| Response A hiển thị dưới URL B | `mergeMap`/subscribe nhiều GET | HTTP A→B slow/fast | `switchMap`/request identity |
| Browser Back không khôi phục form | Chỉ đọc `route.snapshot` lúc init | Route reuse navigation | Subscribe `queryParamMap` |
| Tải lại mất bộ lọc | Form defaults ghi đè URL ngay đầu | Deep link + reload | Route initialize trước user writes |
| URL có `page=abc` gây NaN | Không parse/validate | Pure parse test | `parsePage` |
| Query bị double encoded | Tự encode rồi Router encode | `q=Angular & RxJS` | Đưa raw value cho Router |
| Mọi keystroke tạo history entry | Không dùng debounce/replace | History E2E | `replaceUrl:true` cho typing |
| Không quay lại level trước | Tất cả thay đổi đều replace | Back sau level change | `replaceUrl:false` theo policy |
| Root filter cache lẫn tenant | Cache key thiếu scope | Đổi user/tenant | Invalidate + authorize |
| Test chỉ nhìn URL cuối | Không test resource/side effect | Spy navigate, HTTP cancelled | Tách tests đúng tầng |
| Router guard fail mà UI báo đã áp dụng | Assumed navigate success | Guard trả false | Xử lý navigation result/error |
| Route filter change không gọi API | Outer stream complete do HTTP error | A 503, route B | Catch inner; test continuation |

### 25.1. Không mọi navigation request là navigation thành công

`router.navigate` trả `Promise<boolean>`. Promise có thể resolve `false` khi navigation bị bỏ/hủy và cũng có thể reject khi gặp lỗi (tùy cấu hình và phiên bản Router). Một `.catch(...)` chỉ xử lý rejection, **không xử lý `false`**.

Nếu UX cần hiển thị “Đã áp dụng”, hãy kiểm kết quả:

```ts
void router.navigate([], extras)
  .then(success => {
    if (!success) {
      // Báo navigation bị hủy/bỏ qua theo UX policy.
      return;
    }

    // Router đã hoàn thành navigation thành công.
  })
  .catch(error => {
    // Log/báo lỗi một cách có kiểm soát.
  });
```

Trong code lab mục 12, `navigateFilters` đã có `.catch` để tránh unhandled rejection; khi sản phẩm cần trạng thái navigation thành công/thất bại, bổ sung nhánh `.then(success => ...)` và tests. Đừng cập nhật một writable applied Signal theo “kỳ vọng” trong lúc Router chưa chấp nhận URL mới.

## 26. Các cuộc đua navigation khó hơn revision guard

### 26.1. User edit khi navigation cũ chưa hoàn thành

Giả sử:

```text
T0 URL q=angular
T1 User chọn level advanced → navigate N1 (guard đang chờ)
T2 User gõ query rxjs → chờ debounce
T3 N1 hoàn thành/Router emit q=angular&level=advanced
T4 Form patch q=angular, có thể ghi đè draft rxjs
T5 Timer q=rxjs bị revision gate bỏ
```

Đây là một **race giữa navigation đang chờ và draft mới**. Mẫu lab giải quyết vòng update và stale timer trước/Back, **không** tự đảm bảo giữ draft mới trước một navigation cũ có guard bất đồng bộ.

### 26.2. Khi cần mạnh hơn, thiết kế navigation intent coordinator

Một kiến trúc production có thể dùng:

- Mỗi user edit được gắn `intentId`/generation.
- Một nơi duy nhất gửi Router.navigate.
- Khi navigation kết thúc, phân biệt kết quả của intent hiện hành với intent đã cũ.
- Khi external Back/Forward xảy ra, có policy ưu tiên rõ: external route reset draft, hay giữ draft và hỏi xác nhận?
- Nếu guard đang chờ, quyết định khóa input, queue edits, supersede navigation, hoặc hiển thị pending.
- Test các lịch A→B→A, navigation cancel, guard redirect, component destroy.

**Không có một operator RxJS duy nhất giải quyết mọi trường hợp** vì Router.navigate là navigation Promise gắn Router state/history, không phải HTTP Observable có cùng cancel semantics.

### 26.3. Generation chỉ chặn **local stale callbacks**

Một pattern có thể phân biệt result:

```ts
private latestNavigationIntent = 0;

async requestNavigation(next: CourseFilters): Promise<void> {
  const ownIntent = ++this.latestNavigationIntent;

  const success = await this.router.navigate([], {
    relativeTo: this.route,
    queryParams: toQueryParams(next),
    queryParamsHandling: 'merge'
  });

  if (ownIntent !== this.latestNavigationIntent) {
    // Kết quả của một intent cũ, không cập nhật UI status.
    return;
  }

  if (!success) {
    // Không coi intent này đã áp dụng thành công.
  }
}
```

Đoạn này **không tự hủy navigation trước** và **không bảo đảm URL cuối cùng** nếu external navigation/guards có policy riêng. Nó chỉ ngăn callback của Promise cũ ghi đè **trạng thái phụ của component**. Phải dùng Router URL làm nguồn truth cuối cùng và test Router events thực tế.

### 26.4. Form draft vs URL sau Back

Bài quyết định **Back/Forward ưu tiên URL**, route patch sẽ thay draft. Nếu người dùng đang nhập một form dài chưa lưu, UX có thể cần hỏi xác nhận hoặc giữ draft ngoài URL. Không áp dụng auto-sync này một cách máy móc cho form thông tin cá nhân hoặc tài liệu dài.

### 26.5. Đối với navigation từ nhiều nơi

Nếu có một sidebar thay category, một dialog đổi sorting, và một global search bar, hãy xác định **owner của những query params**. Hai components cùng gọi navigate với `merge` từ snapshots cũ có thể ghi đè nhau. Có thể cần một facade chung với serialized command stream, hoặc RouterStore reducer chọn một nguồn truth rõ.

## 27. Chẩn đoán thực tế và đo hiệu quả

### 27.1. Đếm navigation theo loại

Trong quá trình điều tra có thể subscribe `router.events` để phân biệt:

- `NavigationStart`: một lượt điều hướng được khởi động.
- `NavigationEnd`: điều hướng hoàn tất thành công.
- `NavigationCancel`: bị hủy.
- `NavigationError`: lỗi.
- `NavigationSkipped`: bị bỏ qua trong các phiên bản Router hỗ trợ.

Không coi tất cả `NavigationStart` là thành công. Một user edit có thể tạo navigation start rồi bị guard hủy; số start và số URL changes không phải luôn giống nhau.

### 27.2. Đếm side effects nhưng không log dữ liệu nhạy cảm

Ví dụ diagnostic:

```ts
import {
  NavigationEnd,
  Router
} from '@angular/router';

import {
  filter,
  tap
} from 'rxjs';

const navigationEnds$ = router.events.pipe(
  filter(
    (event): event is NavigationEnd =>
      event instanceof NavigationEnd
  ),
  tap(() => {
    metrics.navigationEnds++;
  })
);
```

Đoạn này định nghĩa Observable; muốn thực thi phải có **một subscription được quản lý** bởi owner, hoặc kết hợp với một diagnostics collector có lifecycle rõ. Không `subscribe` trong getter/template để đếm metrics.

### 27.3. Quan sát đủ cả URL/form/API

Trong một phiên debug:

```text
User edit count:       [đo]
Router.navigate count: [đo]
NavigationEnd count:   [đo]
Route filter emissions:[đo]
GET started count:     [đo]
GET cancelled count:   [đo]
Ready VM count:        [đo]
Active subscriptions:  [đo]
```

Các ô là nơi điền số đo, **không phải kết quả đã được thực thi**. Nếu số navigate > số user edits có ngữ nghĩa, hãy tìm vòng feedback hoặc duplicate consumers. Nếu HTTP request count > applied URL transitions, kiểm tra multiple subscriptions, refresh policy hoặc retry.

### 27.4. Đừng tối ưu bằng cách “bỏ qua mọi sự kiện lặp”

Nếu một người bấm Refresh cùng filter, đó là một **command có ý nghĩa** dù URL không đổi. `sameFilters` nên chặn những navigation không có giá trị, nhưng **không** ngăn user chủ động refresh HTTP nếu feature yêu cầu.

Một cách mở rộng sạch là `refreshClicks$` (event stream) và `withLatestFrom(routeFilters$)` để lấy criteria hiện hành; `merge(routeCriteriaChanges$, refreshCriteria$)` sẽ phát search intent mỗi lần refresh, còn route filter state vẫn có một nguồn truth. Không dùng `distinctUntilChanged` trên toàn merged intents để vô tình chặn refresh cùng query.

## 28. Bài tập thực hành độc lập

Dữ liệu: các bộ lọc `q/level/sort/page` và ba khóa học C101, C202, C303 trong mục 1. **Mỗi ca A–R độc lập**, tạo URL, component/test owner và fake API mới. Không cộng số lần navigation, số HTTP hoặc timers giữa những ca.

### 28.1. Ca A — URL không có query params

Input: `/courses`.

**Yêu cầu:** parse filters, giá trị ba FormControls và page. Assert không tự navigate chỉ vì được khởi tạo.

### 28.2. Ca B — deep link đầy đủ

Input: `/courses?q=rxjs&level=advanced&sort=title-asc&page=2`.

**Yêu cầu:** form query/level/sort và `filters().page` bằng URL, API nhận applied criteria tương ứng. Không gọi form `setValue` có emit để “mô phỏng URL”.

### 28.3. Ca C — input invalid

Input: `/courses?q=%20%20Angular%20&level=expert&sort=desc&page=0`.

**Yêu cầu:** normalize q, level/sort fallback, page=1; không để dữ liệu sai đi vào API. Nói rõ URL có tự được rewrite không theo policy mặc định.

### 28.4. Ca D — serialize default

Input: `DEFAULT_FILTERS`.

**Yêu cầu:** `toQueryParams` trả 4 keys null. Dùng Router integration để xác nhận khi bỏ level advanced về all, key `level` biến mất khỏi URL.

### 28.5. Ca E — URI có ký tự đặc biệt

Input query `'Angular & RxJS'`.

**Yêu cầu:** Router serialize đúng, không tự encode hai lần; parse lại được cùng semantic query.

### 28.6. Ca F — route → form không phát `valueChanges`

Khởi tạo `/courses?q=angular`, rồi Router điều hướng `/courses?q=rxjs&level=advanced`.

**Yêu cầu:** kiểm form khôi phục rxjs/advanced nhưng subscription đo query `valueChanges` không nhận event do route patch; không tạo navigation từ component.

### 28.7. Ca G — cùng filter ở page 2 là no-op

Input `/courses?q=rxjs&level=advanced&page=2`; gọi `form.controls.level.setValue('advanced')`.

**Yêu cầu:** navigation count không tăng, page vẫn 2. Bắt lỗi nếu code reset page=1 trước equality check.

### 28.8. Ca H — đổi filter trên page 5

Input `/courses?q=angular&page=5`; đổi sort thành title-asc.

**Yêu cầu:** URL có query angular, sort title-asc và **không có page=5**; applied page=1. Chỉ một semantic change.

### 28.9. Ca I — gõ nhanh

Từ URL `/courses?q=angular`, user gõ `'r'` tại t=0, `'rx'` tại 50 ms, `'rxjs'` tại 100 ms.

**Yêu cầu:** với debounce 250 ms, nếu không có route change khác, lệnh navigation của typing chỉ xảy ra sau khoảng **t=350 ms** (tương đối trong lịch giả định) và áp dụng q=rxjs. Test bằng virtual time/fakeAsync, không sleep wall-clock.

### 28.10. Ca J — level đổi khi query timer còn chờ

User gõ `rxjs` rồi, trước khi hết 250 ms, chọn level advanced.

**Yêu cầu:** event level hủy timer typing cũ, dùng **current form draft** với query rxjs + level advanced, navigate ngay theo policy. Không phát lại một navigation từ typing timer sau đó.

### 28.11. Ca K — Back trong lúc typing chưa debounce xong

Đang ở URL `?q=angular`, user gõ `rxjs`. Trước khi timer hết, external history Back làm applied URL thành `?q=ngrx`.

**Yêu cầu:** form trở về ngrx với `emitEvent:false`; timer cũ bị revision guard loại; URL vẫn ngrx sau khi 250 ms trôi qua.

### 28.12. Ca L — lịch sử typing vs level

Giả định history: Dashboard → `/courses?q=angular`; user gõ rxjs (replaceUrl), rồi chọn advanced (push entry).

**Yêu cầu:** biểu diễn history sau mỗi bước và Back lần một/lần hai. Không kỳ vọng Back trở về q=angular vì query change đã replace entry cũ.

### 28.13. Ca M — unknown query key

URL `/courses?q=angular&utm_source=mail`; chọn level basic.

**Yêu cầu:** giữ `utm_source=mail` nếu dùng `merge`; khi trả level all, xóa `level` nhưng không xóa q/utm. Giải thích khi nào whitelist thay merge hợp lý hơn.

### 28.14. Ca N — HTTP A/B sai thứ tự

URL A có q=angular, HTTP A chưa trả; URL B có q=rxjs, HTTP B trả C202 thành công.

**Yêu cầu:** `switchMap` cancel A ở HttpTestingController; ready VM thuộc B, không hiển thị response A dưới URL B. Không suy server đã rollback.

### 28.15. Ca O — lỗi HTTP rồi route mới

GET A trả HTTP 503, sau đó URL chuyển q=rxjs và B thành công với C202.

**Yêu cầu:** inner `catchError` cho A tạo error VM; B vẫn tạo GET và ready. Không để outer route stream complete.

### 28.16. Ca P — phân trang

URL `/courses?q=rxjs&page=2`; user bấm Next rồi đổi query thành angular.

**Yêu cầu:** sau Next page=3; sau đổi query page=1 và URL canonical bỏ `page`. Hai thao tác độc lập trong một scenario, không lấy page=3 cộng vào test khác.

### 28.17. Ca Q — NgRx route hydrate không loop

Router nhận q=angular → dispatch `urlObserved` vào Store. User action `userRequested({q:'rxjs'})` mới tạo navigate.

**Yêu cầu:** chỉ Effect nghe `userRequested`, không nghe `urlObserved` để navigate. Kiểm applied route update không làm dispatch userRequested ngược.

### 28.18. Ca R — navigation đang chờ và tenant scope

Một route guard trì hoãn navigation N1, user sửa draft thêm trước N1 hoàn thành; sau đó tenant thay.

**Yêu cầu:** chỉ ra giới hạn revision guard; đề xuất coordinator, policy ưu tiên external navigation và reset/hủy cache theo tenant. Không tuyên bố đã giải quyết hoàn toàn bằng `emitEvent:false`.

### 28.19. Yêu cầu triển khai và tự chứng minh

1. Viết pure parser/serializer/equality với query max length, enum và page validation.
2. Dùng một typed FormGroup và route applied state.
3. Định nghĩa chính xác URL → form `emitEvent:false`.
4. Dùng một edit stream để viết URL; không subscribe cả FormGroup và controls tạo trùng lặp.
5. Debounce typing, level/sort immediate, reset page khi tiêu chí thực đổi.
6. Chặn edit timer cũ khi route revision thay.
7. Thực hiện no-op guard trước `router.navigate`.
8. Test history replace cho typing và push cho lựa chọn.
9. Dùng `queryParamsHandling:'merge'` và xóa default bằng `null` theo policy.
10. Gắn HTTP vào applied URL, không vào draft, dùng `switchMap`/inner `catchError`.
11. Đọc UI qua một `toSignal` hoặc AsyncPipe có owner ổn định.
12. Test deep link, Back/Forward, invalid query, same filter ở page>1.
13. Kiểm tra route→form không phát valueChanges.
14. Kiểm tra HTTP cancellation riêng bằng HttpTestingController.
15. Dùng virtual time cho typing/debounce/route revision.
16. Báo những giới hạn về Router guards, Promise navigation và tenant cache.
17. Không giả định code ví dụ đã được build/test trong ứng dụng thật.
18. Không cộng dồn sự kiện hoặc requests của những ca độc lập.

## 29. Bảng tự đối chiếu

| Ca | Kết quả mong đợi |
| --- | --- |
| A | Defaults: query rỗng, all, price-asc, page 1; không auto navigate |
| B | Deep link khôi phục đúng form và applied filters |
| C | Query Angular, invalid level/sort/page → defaults, URL raw chưa tự rewrite |
| D | Default keys serialize thành null; level all xóa key |
| E | Encode một lần, parse lại `Angular & RxJS` |
| F | Route patch không phát form `valueChanges` hay navigate ngược |
| G | Same level trên page 2 → no-op, giữ page 2 |
| H | Sort thực sự đổi → page 1, giữ q |
| I | Ba edits nhanh → một typing navigation sau debounce cuối |
| J | Level mới hủy pending typing timer, dùng draft mới nhất |
| K | External Back làm revision mới → timer cũ không ghi đè URL |
| L | Typing replace entry; level tạo entry mới; Back theo policy |
| M | Merge giữ unknown param; trở all xóa level |
| N | Request A canceled, chỉ B ready |
| O | A 503 không giết outer; B vẫn ready |
| P | Next page tăng; đổi query reset page 1 |
| Q | `urlObserved` không bị biến thành `userRequested` |
| R | Router guard/tenant races cần coordinator/owner policy thêm |

**Mỗi ca độc lập.** Dữ liệu URL/ID/giá trong bài chỉ là fixtures; không có yêu cầu tính tổng doanh thu hay tự suy backend.

## 30. Checklist review trước khi merge

- [ ] URL là một nguồn truth rõ cho applied filters.
- [ ] Form chứa draft, không tự coi mọi keystroke là filter đã áp dụng.
- [ ] `fromQueryParamMap` validate enum, page và normalize q.
- [ ] Không tin `as LevelFilter` khi nhận string từ URL.
- [ ] `toQueryParams` chỉ sở hữu q/level/sort/page.
- [ ] Default keys được xóa hoặc giữ theo canonical URL policy đã ghi.
- [ ] Không tự double-encode URL query values.
- [ ] So filters sau normalize bằng semantic equality, không bằng object identity.
- [ ] Route → form dùng `emitEvent:false`.
- [ ] Form → route chỉ có **một** command pipeline, không subscribe trùng.
- [ ] Không navigate khi form criteria cùng nghĩa với applied URL.
- [ ] Ở page>1, same edit không reset page vô ích.
- [ ] Khi filter thực đổi, page được reset đúng cùng một navigation.
- [ ] Typing debounce và level/sort immediate theo UX.
- [ ] Pending typing timer bị hủy khi edit mới hoặc route transition thay thế.
- [ ] Không nhận revision guard như bằng chứng mọi navigation Promise đã được cancel.
- [ ] `replaceUrl`/history push đúng từng loại tương tác.
- [ ] Back/Forward khôi phục form và URL mà không có navigation echo.
- [ ] Không coi harness navigateByUrl là test browser history.back.
- [ ] `queryParamsHandling:'merge'` hay whitelist được chọn có chủ ý.
- [ ] Form patch không ghi ngược unknown keys hoặc xóa keys của route khác.
- [ ] Route parameter changes trong component reuse được theo dõi.
- [ ] Không dùng một lần `route.snapshot` để thay toàn bộ queryParamMap stream.
- [ ] Không dùng NgRx selector/Signal computed để gọi Router.navigate.
- [ ] NgRx url hydrate action khác user command action.
- [ ] HTTP/search chỉ nhận applied URL criteria.
- [ ] `switchMap` hủy inner GET cũ; không suy backend rollback.
- [ ] Inner `catchError` giữ outer route stream sống sau HTTP failure.
- [ ] Loading/ready/error được phân biệt; success rỗng khác error.
- [ ] Query params không chứa secrets hoặc dữ liệu cần giữ riêng tư.
- [ ] Server vẫn validation/authorization dù frontend typed.
- [ ] Cache key bao gồm user/tenant/category/query/sort/page khi cần.
- [ ] Component destroy đóng subscriptions/timers do component sở hữu.
- [ ] Router navigate Promise `false`/reject được xử lý theo UX policy.
- [ ] Test pure functions độc lập với Router TestBed.
- [ ] RouterTestingHarness test deep link, route updates và no-op guard.
- [ ] RxJS virtual time test typing debounce/revision gate.
- [ ] HttpTestingController test cancel GET A và lỗi A→B.
- [ ] Browser-history/E2E test Back/Forward bằng history thực nếu cần.
- [ ] Không dùng timer wall-clock trong unit tests.
- [ ] Không trộn state của các test cases độc lập.
- [ ] Đã xác định phần QA content/build/tests thuộc các bước sau.

## 31. Tài liệu tham khảo và phạm vi phiên bản

Các APIs dùng trong bài có tài liệu chính thức:

- [Angular Router — đọc route state](https://angular.dev/guide/routing/read-route-state)
- [Angular Router — navigation](https://angular.dev/guide/routing/navigate-to-routes)
- [Angular ActivatedRoute](https://angular.dev/api/router/ActivatedRoute)
- [Angular Router.navigate](https://angular.dev/api/router/Router)
- [Angular NavigationExtras](https://angular.dev/api/router/NavigationExtras)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — RxJS Interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — RouterTestingHarness](https://angular.dev/api/router/testing/RouterTestingHarness)
- [Angular — HTTP Testing](https://angular.dev/guide/http/testing)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime)
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler)
- [NgRx Store — Effects](https://ngrx.io/guide/effects)
- [NgRx Store — Selectors](https://ngrx.io/guide/store/selectors)

Angular, RxJS và NgRx thay đổi theo phiên bản. `RouterTestingHarness`, `toSignal`, `takeUntilDestroyed`, `provideRouter`, `provideHttpClientTesting` và `TestBed.tick` cần được đối chiếu với **package versions đã pin** trong dự án. Các snippets `it(...)` tách theo mục tiêu; khi ghép thành spec file phải bổ sung imports và các providers cần thiết. Đây là **bài Markdown kiến thức tại STEP 4**, chưa chạy build, test runner hoặc Content QA của STEP 6.

## Ghi nhớ

- **URL là nguồn sự thật của applied filters**, form chỉ là bản nháp cho thao tác nhập.
- **Router → form dùng `emitEvent:false`**, còn form → router chỉ được tạo bởi user edit pipeline có equality guard.
- **So semantic filters trước khi reset page**: same level/query trên trang 2 không phải lý do tự về trang 1.
- **Revision gate xử lý timer debounce lỗi thời**, nhưng không thay một coordinator cho nhiều Router.navigate bất đồng bộ.
- **Typing dùng debounce/replaceUrl, level/sort/page có thể tạo history entries** theo UX; Back/Forward phải khôi phục từ URL mà không phát vòng phản hồi.
- **HTTP dùng applied URL stream qua `switchMap`**, lỗi catch ở inner và UI phân biệt loading/ready/error.
- **Test theo tầng:** pure parse/serialize tests; RouterTestingHarness cho route/form; TestScheduler cho time; HttpTestingController cho hủy request.
- **Không nhân đôi state writable trong NgRx/Signals**, không đưa navigation side effect vào selector/computed.
- **Thực hành tổng hợp thành công khi đúng cả dữ liệu, lịch sử, số lệnh navigate và vòng đời resource** — không chỉ khi text cuối trông đúng.
