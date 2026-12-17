# Đo chi phí computed, selector và biến đổi danh sách lớn

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, người học tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Sau khi bảo đảm dữ liệu **đúng**, câu hỏi tiếp theo là: *mỗi thay đổi trạng thái buộc ứng dụng làm bao nhiêu việc và làm việc đó mất bao lâu?*

Bài thuộc chương **Hiệu năng và chẩn đoán**, tập trung đúng đề mục **“Đo chi phí computed, selector và biến đổi danh sách lớn”**. Ta dùng một danh sách giả định **50.000 khóa học** để kiểm chứng chi phí lọc, sắp xếp, ánh xạ card và render, đồng thời tách biệt **công thức dẫn xuất** với **chi phí tổ chức lại UI**.

Sau bài, bạn có thể:

1. Phân biệt **chi phí tính toán**, **số lần recomputation**, **cấp phát bộ nhớ**, **render/DOM** và **độ trễ cảm nhận**.
2. Mô tả chính xác tính **lazy, memoized và invalidation** của Angular `computed`.
3. Đo số lần chạy của một `computed` bằng test instrumentation, không nhầm số lần `signal.set` với số lần tính lại.
4. Giải thích cache của NgRx `createSelector` và vai trò reference identity của input selectors.
5. Kiểm tra riêng `selector.projector(...)` và selector hoàn chỉnh; không gọi trực tiếp projector rồi kết luận memoization.
6. Xây một pipeline `filter → sort → slice → map` thuần, có phép đo và kết quả kiểm chứng.
7. So sánh **cold computation** với **cache hit** trên cùng điều kiện đầu vào, tránh so sánh thiếu công bằng.
8. Dùng `performance.now()`, Performance panel và Angular DevTools để tìm bottleneck có bằng chứng.
9. Tối ưu dữ liệu lớn theo đúng nút thắt: precomputed search keys, selectors nhỏ, server pagination, top-K hoặc virtual scrolling.
10. Đề xuất bài kiểm thử tính đúng và phép đo performance có ngân sách riêng, không đặt ngưỡng thời gian mong manh trong unit tests.
11. Nhận biết các anti-pattern: mutate array trong selector, `computed` gọi trong template getter, deep equality quá đắt, cache không có invalidation và benchmark bị nhiễu.
12. Trình bày kết quả đo bằng **median/p95, thiết bị, phiên bản build, kích thước dữ liệu và điều kiện đo**, thay vì chỉ nói “nhanh hơn”.

> **Nguyên tắc:** Trước khi tối ưu một `computed` hay NgRx selector, xác định **đúng phép tính nào được thực thi, bao nhiêu lần, trên dữ liệu nào**. Một phép đo không phân biệt chi phí lọc, render và network có thể dẫn đến tối ưu nhầm tầng.

## 1. “Chi phí” của một dẫn xuất reactive có nhiều lớp

Trong Angular Reactive Programming, một thao tác “đổi bộ lọc khóa học” có thể đi qua:

```text
Người dùng nhập query
         │
         ▼
FormControl / Signal / Action / RxJS
         │
         ▼
Bộ lọc trạng thái, debounce / distinct
         │
         ▼
computed / createSelector
         │
         ├── normalize query
         ├── lọc N bản ghi
         ├── sắp xếp K bản ghi khớp
         └── ánh xạ M card
         │
         ▼
Signal/Observable cung cấp ViewModel
         │
         ▼
Angular change detection
         │
         ├── diff list / @for / track
         ├── tạo hoặc tái sử dụng DOM
         ├── style / layout / paint
         └── tương tác khả dụng trở lại
```

Một trang chậm có thể do **selector** hoặc do **50.000 DOM nodes**. Hai nguyên nhân cần công cụ kiểm tra và biện pháp khác nhau.

### 1.1. Năm nhóm chỉ số

| Chỉ số | Câu hỏi | Công cụ |
| --- | --- | --- |
| Số lần recomputation | Dẫn xuất chạy mấy lần khi state đổi? | Counter/spy trong test |
| CPU time | Một lần `filter/sort/map` mất bao lâu? | `performance.now` / browser Performance |
| Allocation và GC | Mỗi lần tạo bao nhiêu arrays/objects? | Memory/Allocation profiler |
| Render và frame | DOM/layout/paint chiếm bao lâu? | Performance panel, Angular DevTools |
| Độ trễ người dùng | Từ gõ query đến khi thấy kết quả bao lâu? | User Timing marks, interaction profiling |

Các chỉ số **không thay thế nhau**. Ví dụ một selector tính lại trong 2 ms có thể chấp nhận được, nhưng 8.000 cards tạo DOM trong một đợt có thể làm giao diện giật. Ngược lại, nếu danh sách chỉ render 30 cards mà vẫn chậm, hãy xem transform, change detection hoặc code khác trên main thread.

### 1.2. Khung thời gian 60 Hz không phải ngân sách riêng của selector

Ở màn hình 60 Hz, mỗi frame lý tưởng có khoảng **16,7 ms** cho *toàn bộ* công việc liên quan đến khung hình. JavaScript, style, layout, paint và các công việc khác cùng chia thời gian này. Không được kết luận “selector dưới 16,7 ms là chắc chắn mượt” hoặc “tất cả máy đều chạy 60 Hz”.

Ngân sách cụ thể nên dựa trên thiết bị mục tiêu, UX target và phép đo thực tế, không lấy một ngưỡng tùy tiện làm điều kiện pass của unit test.

### 1.3. Đúng trước, nhanh sau

Một phép lọc “nhanh hơn” nhưng trả sai thứ tự, thiếu bản ghi hoặc hiện kết quả cũ khi người dùng đổi filter **không phải tối ưu thành công**. Cần so **kết quả nghiệp vụ** trước khi so thời gian.

## 2. Xây bộ dữ liệu đo xác định

Bài dùng dữ liệu **giả định**, không lấy từ API thật. Người học có thể tái tạo chính xác trên bất kỳ máy nào mà không cần network.

### 2.1. Types

```ts
// courses.models.ts

export type CourseLevel = 'basic' | 'advanced';
export type SortMode = 'title-asc' | 'price-asc';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: CourseLevel;
  readonly priceVnd: number;
}

export interface CourseFilters {
  readonly query: string;
  readonly level: CourseLevel | 'all';
  readonly sort: SortMode;
  readonly limit: number;
}

export interface CourseCardVm {
  readonly id: string;
  readonly title: string;
  readonly level: CourseLevel;
  readonly priceVnd: number;
}

export interface CoursesViewModel {
  readonly totalMatches: number;
  readonly cards: readonly CourseCardVm[];
}
```

`totalMatches` là số bản ghi sau **lọc trên tập dữ liệu hiện có**, không phải tổng số bản ghi của server trong một hệ thống phân trang. `cards` là số tối đa `limit` bản ghi hiển thị; không dùng `cards.length` thay thế `totalMatches`.

### 2.2. Dữ liệu 50.000 bản ghi

```ts
// courses.fixtures.ts

import { Course } from './courses.models';

export function makeCourses(count: number): readonly Course[] {
  return Array.from({ length: count }, (_, i): Course => {
    const family =
      i % 3 === 0 ? 'Angular Signals' :
      i % 3 === 1 ? 'RxJS Operators' :
                    'NgRx Store';

    return {
      id: 'C' + String(i + 1).padStart(5, '0'),
      title: family + ' số ' + (i + 1),
      level: i % 2 === 0 ? 'basic' : 'advanced',
      priceVnd: 100_000 + (i % 40) * 5_000
    };
  });
}

export const LARGE_COURSES = makeCourses(50_000);
```

**Dữ kiện kiểm chứng:**

- IDs chạy từ `C00001` đến `C50000`.
- Title của bản ghi có `i % 3 === 0` chứa `Angular`.
- Level là `basic` khi `i` chẵn, `advanced` khi `i` lẻ.
- Giá bắt đầu 100.000 VND và tăng theo `i % 40`, không có yêu cầu tính doanh thu.
- `50_000` là kích thước fixture, **không** phải số đo hiệu năng.
- Từ khóa `angular` khớp **16.667** bản ghi.
- Điều kiện `angular` **và** `advanced` khớp **8.333** bản ghi (các chỉ số `i = 3, 9, 15, ... , 49.995`).

Tất cả số lượng vừa nêu là kết quả suy ra từ quy luật dữ liệu, không phải thời gian đã đo.

### 2.3. Bộ lọc có kết quả xác định

```ts
import type { CourseFilters } from './courses.models';

export const DEFAULT_FILTERS: CourseFilters = {
  query: 'angular',
  level: 'advanced',
  sort: 'price-asc',
  limit: 30
};
```

Với fixture trên, `totalMatches` phải bằng **8.333**, còn `cards.length` phải bằng **30**. Lưu ý số bản ghi **khớp điều kiện** khác số card **được render**.

### 2.4. Chú ý kích thước trong production

50.000 records trong memory là một bài tập hữu ích để đo O(N). Nhưng production không nhất thiết nên gửi 50.000 records về browser, nhất là với thiết bị yếu hoặc nhiều thuộc tính/ảnh. Cần xem data transfer, cache, pagination và authorization theo yêu cầu ứng dụng.

## 3. Định nghĩa một baseline thuần để đo

Không thể so “optimized” với “baseline” nếu hai hàm trả kết quả khác nhau. Ta định nghĩa một phép biến đổi có hợp đồng rõ.

### 3.1. Normalize query

```ts
// course-transform.ts

import {
  Course,
  CourseCardVm,
  CourseFilters,
  CoursesViewModel
} from './courses.models';

export function normalizeQuery(query: string): string {
  return query.trim().toLowerCase();
}
```

Ví dụ chỉ áp dụng `trim + lowercase`; không tuyên bố đã hỗ trợ tìm kiếm không dấu, stemming, typo tolerance hoặc text search theo locale phức tạp. Những yêu cầu đó cần thuật toán và tests riêng.

### 3.2. Comparator ổn định bằng tie-breaker ID

```ts
export function compareCourses(
  a: Course,
  b: Course,
  mode: CourseFilters['sort']
): number {
  const first =
    mode === 'price-asc'
      ? a.priceVnd - b.priceVnd
      : a.title.localeCompare(b.title);

  return first || a.id.localeCompare(b.id);
}
```

Tie-breaker theo `id` làm thứ tự xác định khi giá bằng nhau hoặc title bằng nhau. Không được dựa vào thứ tự tình cờ của object keys như một quy tắc sắp xếp nghiệp vụ.

### 3.3. Baseline `filter → sort → slice → map`

```ts
export function buildCoursesView(
  courses: readonly Course[],
  filters: CourseFilters
): CoursesViewModel {
  const needle = normalizeQuery(filters.query);

  const matched = courses.filter(course =>
    (filters.level === 'all' ||
      course.level === filters.level) &&
    course.title.toLowerCase().includes(needle)
  );

  // sort() mutate chính array được gọi, nên tạo bản sao.
  // matched do filter tạo ra là array mới; copy ở đây
  // làm hợp đồng bất biến rõ khi tái sử dụng helper.
  const sorted = [...matched].sort((a, b) =>
    compareCourses(a, b, filters.sort)
  );

  const limit = Math.max(0, Math.floor(filters.limit));

  const cards: CourseCardVm[] = sorted
    .slice(0, limit)
    .map(course => ({
      id: course.id,
      title: course.title,
      level: course.level,
      priceVnd: course.priceVnd
    }));

  return {
    totalMatches: matched.length,
    cards
  };
}
```

### 3.4. Tính đúng của baseline

```ts
// course-transform.spec.ts

import {
  makeCourses
} from './courses.fixtures';

import {
  buildCoursesView
} from './course-transform';

const courses = makeCourses(50_000);

it('lọc đúng, giữ totalMatches khác số cards', () => {
  const result = buildCoursesView(courses, {
    query: '  ANGULAR ',
    level: 'advanced',
    sort: 'price-asc',
    limit: 30
  });

  expect(result.totalMatches).toBe(8_333);
  expect(result.cards.length).toBe(30);

  expect(
    result.cards.every(card =>
      card.level === 'advanced' &&
      card.title.toLowerCase().includes('angular')
    )
  ).toBeTrue();

  expect(
    result.cards.every((card, i, all) =>
      i === 0 || all[i - 1].priceVnd <= card.priceVnd
    )
  ).toBeTrue();
});
```

Mảng `cards` trong bài phải sorted trước khi giới hạn còn 30. Nếu `slice(0,30)` trước rồi mới sort, kết quả có thể **không phải 30 bản ghi rẻ nhất trong toàn bộ 8.333 matches**.

### 3.5. Tránh ví dụ ngắn nhưng sai về `sort`

```ts
// Không làm nếu courses có thể là array được chia sẻ
// với NgRx Store hoặc Signal source:
courses.sort((a, b) => a.priceVnd - b.priceVnd);
```

`Array.prototype.sort` biến đổi array tại chỗ. Trong Angular/NgRx, mutation có thể làm selector trả dữ liệu stale vì **reference không đổi**, hoặc phá những consumers khác dùng cùng state.

Dùng `[...courses].sort(...)`, `courses.toSorted(...)` khi môi trường hỗ trợ và typing phù hợp, hoặc sort một array mới trả từ `filter`.

## 4. Phân tích độ phức tạp trước khi đo

Gọi:

- `N`: số khóa học nguồn.
- `K`: số khóa học khớp query và level.
- `M`: số card cần render; ở ví dụ M = min(K, 30).

| Bước | Chi phí ước lượng | Allocation |
| --- | --- | --- |
| `normalizeQuery` một lần | O(L) theo chiều dài query | String normalized |
| `filter` qua N | O(N) lần đánh giá predicate; lowercase title còn phụ thuộc chiều dài | Array có K references |
| `sort` K bản ghi | O(K log K) phép so sánh (thực tế phụ thuộc engine/dữ liệu) | Array copy, workspace engine |
| `slice(0,M)` | O(M) | Array M |
| `map` thành cards | O(M) | M card objects và array |
| Angular render M cards | Phụ thuộc DOM, styles, trạng thái view | DOM, layout/paint |

Đây là **phân tích tiệm cận**, không thay số đo runtime. `localeCompare`, lowercase và allocation có thể quyết định constant factor lớn.

### 4.1. Sắp xếp là nút thắt trong mọi trường hợp?

Không. Nếu `K=0`, sort gần như không có việc. Nếu query rỗng và level all, `K=N` và sort nhiều bản ghi có thể tốn. Nếu comparator chỉ so số nhỏ nhưng `title.toLowerCase()` chạy trên 50.000 rows mỗi lần gõ phím, bước filter cũng có thể tốn đáng kể.

**Phải đo** trên những tập query/level/sort đại diện, chứ không chọn một trường hợp thuận lợi rồi kết luận toàn bộ feature đã được tối ưu.

### 4.2. Phép đo đầu tiên nên có ba kịch bản

1. **Query hẹp:** `'angular'` + `advanced` ⇒ 8.333 matches; render 30 cards.
2. **Query rộng:** `''` + `all` ⇒ 50.000 matches; render 30 cards.
3. **Query không khớp:** `'khong-co-khoa-hoc'` + `all` ⇒ 0 matches; render 0 cards.

Đừng cộng kết quả của ba ca: đây là **ba phép đo độc lập** với tải khác nhau.

## 5. Angular `computed`: lazy, memoization và invalidation

Một Angular `computed` là phép dẫn xuất **thuần**, lazy và được memoize theo các Signal dependencies đã đọc. Nó khác một function được gọi mỗi khi template đọc.

### 5.1. Ví dụ tối giản

```ts
import { signal, computed } from '@angular/core';

const quantity = signal(2);

const total = computed(() => {
  return quantity() * 100_000;
});

const first = total();  // Tính giá trị.
const second = total(); // Dùng kết quả đã cache.

quantity.set(3);        // Invalidate computed.
const third = total();  // Tính lại khi được đọc.
```

Gọi `quantity.set(3)` không có nghĩa Angular buộc phải chạy hàm `computed` ngay trong call stack đó. Giá trị cũ bị invalidated; lần **đọc cần thiết** tiếp theo có thể yêu cầu recompute.

### 5.2. Test đếm số lần tính — chỉ trong mã kiểm thử

```ts
// computed-cost.spec.ts

import { computed, signal } from '@angular/core';

it('computed cache và chỉ recompute khi được đọc', () => {
  const quantity = signal(2);
  let executions = 0; // Counter đo trong TEST, không là state UI.

  const total = computed(() => {
    executions++;
    return quantity() * 100_000;
  });

  expect(executions).toBe(0); // Lazy.

  expect(total()).toBe(200_000);
  expect(total()).toBe(200_000);
  expect(executions).toBe(1);

  quantity.set(3);

  // Đổi dependency không buộc chạy lại ngay.
  expect(executions).toBe(1);

  expect(total()).toBe(300_000);
  expect(executions).toBe(2);
});
```

**Quan trọng:** `executions++` là instrumentation **chỉ dùng trong test/diagnostic** để đếm function calls. Production computed nên giữ thuần, không ghi vào Signal khác, dispatch action hoặc thực hiện HTTP.

### 5.3. Thay Signal nhiều lần trước khi đọc

```ts
it('ba set liên tiếp có thể dẫn tới một recomputation', () => {
  const query = signal('a');
  let calls = 0;

  const normalized = computed(() => {
    calls++;
    return query().trim().toLowerCase();
  });

  expect(normalized()).toBe('a');
  expect(calls).toBe(1);

  query.set('ab');
  query.set('abc');
  query.set('angular');

  // Chưa đọc lại nên chưa recompute.
  expect(calls).toBe(1);

  expect(normalized()).toBe('angular');
  expect(calls).toBe(2);
});
```

Vì computed biểu diễn **giá trị hiện hành**, không phải queue mọi thao tác `set`, không xây yêu cầu “mỗi lần gõ phải chạy projector một lần”. Nếu nghiệp vụ cần bảo toàn từng event, dùng Observable/command stream thích hợp.

### 5.4. Không đọc computed thì không trả phí transform?

Nếu không có consumer đọc `computed` sau invalidation, Angular có thể không tính lại. Tuy nhiên trong một component đang render, template hoặc effect có thể đọc computed, khiến nó được đánh giá. Vì vậy phải đo **trên màn hình thật có consumer**, không chỉ tạo computed và kết luận “không tốn CPU”.

### 5.5. Dependency động và nhánh ngắn mạch

```ts
const enabled = signal(false);
const courses = signal<readonly Course[]>([]);
const query = signal('angular');

let filterCalls = 0;

const visible = computed(() => {
  if (!enabled()) return [];

  filterCalls++;
  const q = normalizeQuery(query());

  return courses().filter(course =>
    course.title.toLowerCase().includes(q)
  );
});
```

Trong nhánh `enabled=false`, computed không đọc `courses` hoặc `query`; thay chúng không nhất thiết khiến computed được invalidated. Khi `enabled=true`, lần đọc tiếp theo sẽ track các dependencies mới.

Không nên nghĩ một computed phụ thuộc vào **mọi Signal xuất hiện đâu đó trong thân hàm**. Angular theo dõi những Signals **thực sự được đọc trong lần tính hiện tại**.

## 6. Đo chi phí computed trên danh sách lớn

### 6.1. Store minh họa với input Signals riêng

```ts
// courses-signals.store.ts

import {
  Injectable,
  computed,
  signal
} from '@angular/core';

import {
  Course,
  CourseFilters,
  SortMode
} from './courses.models';

import {
  buildCoursesView
} from './course-transform';

@Injectable()
export class CoursesSignalsStore {
  private readonly _courses =
    signal<readonly Course[]>([]);

  private readonly _query = signal('');
  private readonly _level =
    signal<CourseFilters['level']>('all');
  private readonly _sort =
    signal<SortMode>('price-asc');
  private readonly _limit = signal(30);

  readonly courses = this._courses.asReadonly();
  readonly query = this._query.asReadonly();

  readonly view = computed(() =>
    buildCoursesView(this._courses(), {
      query: this._query(),
      level: this._level(),
      sort: this._sort(),
      limit: this._limit()
    })
  );

  setCourses(courses: readonly Course[]): void {
    this._courses.set(courses);
  }

  setQuery(query: string): void {
    this._query.set(query);
  }

  setLevel(level: CourseFilters['level']): void {
    this._level.set(level);
  }

  setSort(sort: SortMode): void {
    this._sort.set(sort);
  }

  setLimit(limit: number): void {
    this._limit.set(limit);
  }
}
```

Mẫu đơn giản này gom tất cả các bước vào **một computed** để có baseline rõ. Thay `limit` cũng làm toàn bộ filter và sort chạy lại dù input query/sort không đổi. Đó là một cơ hội tối ưu bằng cách tách các derived computations theo dependency thực tế, sẽ thực hiện ở mục sau.

### 6.2. Quy trình đo call count bằng test thuần

Thay vì đo wall-clock time trong Jasmine (rất nhạy máy CI), ta đặt counter ở hàm xử lý giả:

```ts
it('thay input có thể invalidation, đọc lại mới compute', () => {
  const courses = signal(makeCourses(4));
  const query = signal('angular');
  let runs = 0;

  const vm = computed(() => {
    runs++;
    return buildCoursesView(courses(), {
      query: query(),
      level: 'all',
      sort: 'price-asc',
      limit: 2
    });
  });

  const first = vm();

  expect(runs).toBe(1);
  expect(vm()).toBe(first);
  expect(runs).toBe(1);

  query.set('rxjs');
  expect(runs).toBe(1);

  const second = vm();
  expect(runs).toBe(2);
  expect(second).not.toBe(first);
});
```

Snippet này cần imports `makeCourses`/`buildCoursesView` từ các file đã định nghĩa và `signal/computed` từ Angular. Đây là **test call count**, không phải microbenchmark tốc độ.

### 6.3. Khi thay một Signal không liên quan

```ts
it('thay layout ngoài dependency không recompute list', () => {
  const courses = signal(makeCourses(30));
  const query = signal('angular');
  const layout = signal<'list' | 'grid'>('list');
  let computations = 0;

  const cards = computed(() => {
    computations++;

    return buildCoursesView(courses(), {
      query: query(),
      level: 'all',
      sort: 'price-asc',
      limit: 30
    }).cards;
  });

  const first = cards();
  expect(computations).toBe(1);

  layout.set('grid');

  expect(cards()).toBe(first);
  expect(computations).toBe(1);
});
```

`layout` không được đọc trong `cards`, nên không là dependency. Trong ứng dụng, một **view model ngoài** có thể ghép `cards()` với `layout()` mà không cần lọc/sort lại.

### 6.4. Cẩn thận khi tín hiệu mảng bị mutate tại chỗ

```ts
// Anti-pattern:
const rows = courses();
(rows as Course[]).push(newCourse);

// Reference của Signal không đổi, không có set/update chính thức.
// computed có thể vẫn giữ kết quả cache cũ.
```

Nếu muốn thêm row:

```ts
const rows = signal<readonly Course[]>([]);
rows.update(current => [...current, newCourse]);
```

Duy trì immutable updates để Signal invalidation và các phép đo call count phản ánh đúng thay đổi.

## 7. Tách các `computed` để giảm recomputation vô can

Tối ưu không phải chỉ bọc mọi function trong `computed`. Điều quan trọng là **đặt ranh giới dependencies đúng nơi chi phí thực sự phát sinh**.

### 7.1. Tách normalize/search/filter/sort/limit

```ts
import {
  computed,
  signal
} from '@angular/core';

const courses = signal<readonly Course[]>([]);
const query = signal('');
const level = signal<CourseFilters['level']>('all');
const sort = signal<SortMode>('price-asc');
const limit = signal(30);

const normalizedQuery = computed(() =>
  normalizeQuery(query())
);

const filtered = computed(() => {
  const needle = normalizedQuery();
  const chosenLevel = level();

  return courses().filter(course =>
    (chosenLevel === 'all' || course.level === chosenLevel) &&
    course.title.toLowerCase().includes(needle)
  );
});

const sorted = computed(() => {
  const mode = sort();

  return [...filtered()].sort((a, b) =>
    compareCourses(a, b, mode)
  );
});

const visibleCards = computed(() =>
  sorted()
    .slice(0, Math.max(0, Math.floor(limit())))
    .map(course => ({
      id: course.id,
      title: course.title,
      level: course.level,
      priceVnd: course.priceVnd
    }))
);

const view = computed(() => ({
  totalMatches: filtered().length,
  cards: visibleCards()
}));
```

### 7.2. Điều gì thay đổi khi chỉnh `limit`?

Giả sử `filtered()` và `sorted()` đã được đọc trước đó:

- Thay `limit` chỉ invalidates `visibleCards` và `view`.
- `normalizedQuery` không phụ thuộc limit.
- `filtered` không phụ thuộc limit.
- `sorted` không phụ thuộc limit.
- Lần đọc `view()` tiếp theo có thể tái sử dụng `filtered` và `sorted`, chỉ cần slice/map M cards.

Đây là tối ưu theo **dependency graph**, không phải tối ưu bằng cách cố ép deep equality khắp nơi.

### 7.3. Điều gì thay đổi khi chỉnh `sort`?

- `sorted` và `visibleCards` được tính lại.
- `filtered` vẫn dùng kết quả đã cache, nếu courses/query/level không đổi.
- `totalMatches` không đổi vì thay sort không làm thay số bản ghi khớp.

### 7.4. Điều gì thay đổi khi chỉnh `query`?

- `normalizedQuery` tính lại.
- `filtered` tính lại trên N rows.
- `sorted` và `visibleCards` tính lại dựa trên kết quả mới.
- Đây là **tác động mong đợi**, không phải bug memoization.

### 7.5. Test call count của từng giai đoạn

```ts
it('thay limit không lọc/sắp xếp lại', () => {
  const courses = signal(makeCourses(300));
  const limit = signal(20);

  let filterRuns = 0;
  let sortRuns = 0;
  let pageRuns = 0;

  const filtered = computed(() => {
    filterRuns++;
    return courses().filter(course =>
      course.level === 'advanced'
    );
  });

  const sorted = computed(() => {
    sortRuns++;
    return [...filtered()].sort((a, b) =>
      a.priceVnd - b.priceVnd ||
      a.id.localeCompare(b.id)
    );
  });

  const page = computed(() => {
    pageRuns++;
    return sorted().slice(0, limit());
  });

  const firstPage = page();

  expect(firstPage.length).toBe(20);
  expect([filterRuns, sortRuns, pageRuns])
    .toEqual([1, 1, 1]);

  limit.set(10);

  expect(page().length).toBe(10);
  expect([filterRuns, sortRuns, pageRuns])
    .toEqual([1, 1, 2]);
});
```

Instrumentation với `filterRuns++`/`sortRuns++`/`pageRuns++` chỉ dùng ở test. Không cập nhật Signal hoặc dispatch action bên trong computed khi đo, vì side effect có thể tạo vòng reactive bất ngờ.

### 7.6. Đừng tách computed một cách máy móc

Tách quá nhiều tầng có thể thêm object/array allocations và khiến code khó hiểu. Chỉ giữ những tầng có **input thay đổi ở nhịp khác nhau** hoặc chi phí đủ lớn để cần memoization riêng. Hãy đo baseline và pipeline đã tách trên cùng thao tác người dùng.

## 8. NgRx `createSelector` và chi phí projector

NgRx Store dùng `createSelector` để tổ hợp các input selectors thành một projector được memoize. Đây là cơ chế tương tự về mục đích, nhưng **khác runtime/scheduling với Angular Signals**.

### 8.1. Root state ví dụ

```ts
// courses-ngrx.models.ts

import {
  Course,
  CourseFilters,
  SortMode
} from './courses.models';

export interface CoursesFeatureState {
  readonly rows: readonly Course[];
  readonly query: string;
  readonly level: CourseFilters['level'];
  readonly sort: SortMode;
  readonly limit: number;
}

export interface PreferencesState {
  readonly layout: 'list' | 'grid';
}

export interface AppState {
  readonly courses: CoursesFeatureState;
  readonly preferences: PreferencesState;
}
```

### 8.2. Input selectors nhỏ

```ts
// courses-ngrx.selectors.ts

import { createSelector } from '@ngrx/store';
import { AppState } from './courses-ngrx.models';

export const selectRows = (state: AppState) =>
  state.courses.rows;

export const selectQuery = (state: AppState) =>
  state.courses.query;

export const selectLevel = (state: AppState) =>
  state.courses.level;

export const selectSort = (state: AppState) =>
  state.courses.sort;

export const selectLimit = (state: AppState) =>
  state.courses.limit;

export const selectLayout = (state: AppState) =>
  state.preferences.layout;
```

### 8.3. Selectors theo tầng

```ts
import {
  Course,
  CourseCardVm,
  CoursesViewModel
} from './courses.models';

import {
  compareCourses,
  normalizeQuery
} from './course-transform';

export const selectFilteredCourses = createSelector(
  selectRows,
  selectQuery,
  selectLevel,

  (rows, query, level): readonly Course[] => {
    const needle = normalizeQuery(query);

    return rows.filter(course =>
      (level === 'all' || course.level === level) &&
      course.title.toLowerCase().includes(needle)
    );
  }
);

export const selectSortedCourses = createSelector(
  selectFilteredCourses,
  selectSort,

  (items, mode): readonly Course[] =>
    [...items].sort((a, b) =>
      compareCourses(a, b, mode)
    )
);

export const selectCourseCards = createSelector(
  selectSortedCourses,
  selectLimit,

  (sorted, limit): readonly CourseCardVm[] =>
    sorted
      .slice(0, Math.max(0, Math.floor(limit)))
      .map(course => ({
        id: course.id,
        title: course.title,
        level: course.level,
        priceVnd: course.priceVnd
      }))
);

export const selectCoursesView = createSelector(
  selectFilteredCourses,
  selectCourseCards,

  (filtered, cards): CoursesViewModel => ({
    totalMatches: filtered.length,
    cards
  })
);

export const selectCoursesPageVm = createSelector(
  selectCoursesView,
  selectLayout,

  (view, layout) => ({
    ...view,
    layout
  })
);
```

### 8.4. Lý do tách các inputs

- `selectFilteredCourses` chỉ phụ thuộc `rows/query/level`.
- `selectSortedCourses` chỉ thêm `sort`.
- `selectCourseCards` chỉ thêm `limit`.
- `selectCoursesPageVm` chỉ thêm `layout` ngoài view đã có.

Khi thay layout, projector của `selectFilteredCourses` **không cần** chạy lại nếu inputs thật sự không đổi. Nếu reducer thay toàn bộ `rows` reference ở mỗi action không liên quan, memoization có thể bị phá — lúc đó gốc vấn đề nằm ở **immutability/reducer/reference churn**, không phải cache tự nhiên “kém”.

### 8.5. Projector và memoization là hai tầng

```ts
// Projector unit test: chỉ thử công thức lọc.
const filtered = selectFilteredCourses.projector(
  makeCourses(6),
  'angular',
  'advanced'
);

// Full selector test: đầu vào là AppState,
// đi qua input selectors và memoization.
const actual = selectFilteredCourses(appState);
```

`.projector(...)` **không đi qua wrapper memoization** của `createSelector`. Không đo hai lần gọi projector rồi đòi cùng array reference như thể đã dùng selector cache.

### 8.6. NgRx selectors khác Angular effects

Selectors là phép đọc **đồng bộ và thuần**, không tự subscribe HTTP hoặc yêu cầu `effect(onCleanup)`. NgRx Store có thể expose qua `store.select(selector)` hoặc `store.selectSignal(selector)` theo version phù hợp. Việc một projector chạy ít lần **không chứng minh** Angular DOM render ít lần, và ngược lại.

## 9. Kiểm thử NgRx memoization bằng số lần chạy projector

Để đo **call count** đáng tin, tạo selector mới **bên trong test**, gắn spy vào projector. Không mutate/chèn spy trực tiếp vào selector singleton đang được import bởi nhiều tests.

### 9.1. Một test chỉ đổi layout

```ts
// courses-ngrx.selectors.spec.ts

import { createSelector } from '@ngrx/store';

it('layout không khiến projector lọc chạy lại', () => {
  const filterSpy = jasmine.createSpy('filter')
    .and.callFake(
      (rows: readonly Course[], query: string) =>
        rows.filter(course =>
          course.title.toLowerCase().includes(query)
        )
    );

  // Cố ý dùng local selector để cache riêng từng test.
  const localSelector = createSelector(
    (state: AppState) => state.courses.rows,
    (state: AppState) => state.courses.query,
    filterSpy
  );

  const state1: AppState = {
    courses: {
      rows: makeCourses(300),
      query: 'angular',
      level: 'all',
      sort: 'price-asc',
      limit: 30
    },
    preferences: { layout: 'list' }
  };

  const result1 = localSelector(state1);
  const result2 = localSelector(state1);

  expect(result2).toBe(result1);
  expect(filterSpy).toHaveBeenCalledTimes(1);

  const state2: AppState = {
    ...state1,
    preferences: { layout: 'grid' }
  };

  expect(localSelector(state2)).toBe(result1);
  expect(filterSpy).toHaveBeenCalledTimes(1);

  const state3: AppState = {
    ...state2,
    courses: { ...state2.courses, query: 'rxjs' }
  };

  expect(localSelector(state3)).not.toBe(result1);
  expect(filterSpy).toHaveBeenCalledTimes(2);
});
```

Ở đây `filterSpy` là instrumentation test, không nên đưa side effect logging vào projector production. Test này kiểm tra cache theo **giá trị đầu ra của input selectors**, không theo việc root state object có cùng reference hay không.

### 9.2. Test đúng khi input array reference được giữ

Một reducer bất biến có thể tạo root state mới để thay layout nhưng không clone `rows`. Tình huống ấy bảo toàn memoization của list. Đây là một mục tiêu kiến trúc hợp lý.

Ngược lại, nếu mọi action đều làm:

```ts
return {
  ...state,
  rows: [...state.rows]
};
```

dù rows không đổi về nội dung, `rows` có reference mới. Projector có thể phải chạy lại. Giải pháp trước tiên là **không tạo reference mới khi dữ liệu không đổi**, không vội gắn một comparator deep-equal O(N) vào mọi selector.

### 9.3. Test riêng projector logic

```ts
it('projector lọc đúng 6 rows theo query và level', () => {
  const rows = makeCourses(6);

  const result = selectFilteredCourses.projector(
    rows,
    'angular',
    'advanced'
  );

  expect(result.map(item => item.id)).toEqual([
    'C00004'
  ]);
});
```

Trong 6 rows, Angular có `i=0` và `i=3`; chỉ `i=3` là advanced ⇒ C00004. Đây là test **correctness**, không phải performance benchmark.

### 9.4. Mỗi selector có cache theo chính instance

Một selector factory được gọi lặp lại có thể tạo nhiều memoization caches riêng; dùng selector ổn định ở component/feature scope khi có thể. Đừng tạo `createSelector` ngay trong template getter trên mỗi change detection.

### 9.5. Đừng dùng call count làm proxy trực tiếp cho elapsed time

Giảm từ 5 recomputations xuống 1 không tự có nghĩa nhanh hơn 5 lần: nếu mỗi recomputation mới làm thêm bước deep equality hay cache management đắt tiền, tổng CPU có thể khác. **Đo cả số lần và thời gian** trên workload mục tiêu.

## 10. Thiết kế phép đo CPU công bằng

Một benchmark cần cùng inputs, cùng output contract, setup riêng khỏi vùng đo và số liệu phân phối. Không nên dùng một lệnh `console.time` duy nhất rồi kết luận tối ưu.

### 10.1. Utility đo median và p95

```ts
// perf-measure.ts — dùng ở môi trường browser đo riêng

import type { CoursesViewModel } from './courses.models';

export interface PerfSummary {
  readonly samples: number;
  readonly medianMs: number;
  readonly p95Ms: number;
  readonly minMs: number;
  readonly maxMs: number;
  readonly verification: number;
}

function percentileSorted(
  sorted: readonly number[],
  quantile: number
): number {
  const index = Math.max(
    0,
    Math.min(
      sorted.length - 1,
      Math.ceil(quantile * sorted.length) - 1
    )
  );

  return sorted[index];
}

export function measureCourses(
  work: () => CoursesViewModel,
  warmups = 10,
  iterations = 40
): PerfSummary {
  for (let i = 0; i < warmups; i++) {
    void work();
  }

  const samples: number[] = [];
  let verification = 0;

  for (let i = 0; i < iterations; i++) {
    const start = performance.now();
    const result = work();
    const durationMs = performance.now() - start;

    samples.push(durationMs);

    // Tiêu thụ kết quả NGOÀI vùng tính thời gian.
    verification += result.totalMatches +
      result.cards.length;
  }

  const sorted = [...samples].sort((a, b) => a - b);

  return {
    samples: sorted.length,
    medianMs: percentileSorted(sorted, 0.5),
    p95Ms: percentileSorted(sorted, 0.95),
    minMs: sorted[0],
    maxMs: sorted[sorted.length - 1],
    verification
  };
}
```

**Điều kiện:** `iterations >= 1` và `warmups >= 0`. Utility trên minh họa một phép đo có dữ liệu hợp lệ; production benchmarking tools nên validate arguments, instrument outliers, GC, CPU throttle và phiên bản build.

### 10.2. Chạy baseline

```ts
const rows = makeCourses(50_000);

const filters: CourseFilters = {
  query: 'angular',
  level: 'advanced',
  sort: 'price-asc',
  limit: 30
};

const result = buildCoursesView(rows, filters);

if (
  result.totalMatches !== 8_333 ||
  result.cards.length !== 30
) {
  throw new Error('Workload không khớp dữ kiện bài học');
}

const summary = measureCourses(() =>
  buildCoursesView(rows, filters)
);

console.table(summary);
```

Không có số ms định sẵn trong bài vì chưa thực thi benchmark trên thiết bị thật. `summary.medianMs`, `summary.p95Ms` phải được **đo** thay vì điền các kết quả tưởng tượng.

### 10.3. Vì sao có warmup?

Lần đầu có thể bao gồm khởi tạo code paths/JIT, cấp phát caches và những việc không lặp ở steady state. Warmup giúp **mô tả một kịch bản steady-state** nhưng không tự chứng minh first-interaction latency đã tốt.

Cần đo **cold-start/first interaction** riêng nếu UX phụ thuộc lần hiển thị đầu. Không gộp số cold và warm rồi kết luận một giá trị chung.

### 10.4. Median khác p95

- **Median** phản ánh phần giữa của tập mẫu.
- **p95** biểu thị vùng chậm hơn của phần lớn lần chạy, thường hữu ích để phát hiện những đợt GC hoặc tải không đều.
- Với chỉ **40 samples**, ước lượng p95 còn thô; tăng samples/repeated runs khi cần phân tích chính xác hơn.
- Max có thể là outlier; không bỏ nó mà không giải thích.

### 10.5. Những yếu tố phải cố định khi so hai thuật toán

- Cùng dataset N, K và phân bố title/level.
- Cùng query/sort/limit.
- Cùng môi trường build (ưu tiên optimized/prod build).
- Cùng browser/device, nhiệt độ/tác vụ nền tương đương.
- Cùng cách warmup và số vòng lặp.
- Cùng đầu ra; kiểm tra correctness trước benchmark.
- Cùng phạm vi đo: nếu một cách pre-index ngoài vùng đo thì phải **báo riêng thời gian tạo index và memory của index**.
- Không so **cache hit** của một cách với **cold recomputation** của cách kia rồi tuyên bố thuật toán mới nhanh hơn.

### 10.6. Khi chính benchmark đã là bottleneck

Lặp nhiều phép sort trên 50.000 rows có thể kích hoạt GC. Nếu cần so kỹ, xen kẽ thứ tự A/B qua nhiều lần chạy, ghi Chrome trace/GC, đo nhiều đợt và đối chiếu kết quả trên máy mục tiêu. Không phải lúc nào một con số `performance.now` thấp là bằng chứng đủ.

## 11. Tách chi phí dữ liệu khỏi chi phí render

Đo `buildCoursesView` chỉ bao gồm **CPU transform**, không bao gồm Angular render cards. Đây là ưu điểm để tìm bottleneck nhưng cũng là giới hạn.

### 11.1. Hai câu hỏi độc lập

1. `buildCoursesView(50_000, filters)` mất bao lâu?
2. Sau khi tạo `30` cards, browser mất bao lâu để cập nhật DOM/layout/paint?

Nếu đặt `30` cards nhưng vẫn có CSS nặng, hình ảnh tải muộn hoặc nhiều components con, phép đo transform **không** bao trùm UI cost.

### 11.2. Không trả 8.333 DOM nodes chỉ vì có 8.333 kết quả

`totalMatches=8333` phục vụ phần nhãn “Tìm thấy 8.333 khóa học”. `cards.length=30` phục vụ UI hiện tại. Nếu người dùng muốn xem thêm, ứng dụng có thể phân trang, infinite scroll hoặc virtualization theo thiết kế.

Việc tách **count** và **rendered slice** vừa cải thiện khả năng đọc VM vừa tránh đưa hàng nghìn DOM nodes vào một change detection cycle.

### 11.3. `@for track` giúp tái sử dụng DOM, không tránh phép lọc

```html
@for (course of vm().cards; track course.id) {
  <app-course-card [course]="course" />
}
```

`track course.id` giúp Angular nhận dạng các items qua lần cập nhật, giảm khả năng destroy/recreate DOM không cần thiết. Nó **không tự cache** `filter/sort/map` nếu bạn tạo mảng mới ở component mỗi lần render.

### 11.4. Không gọi phép biến đổi trực tiếp trong template

```ts
// Anti-pattern:
get filteredCourses() {
  return this.courses.filter(...).sort(...);
}
```

```html
@for (course of filteredCourses; track course.id) {
  ...
}
```

Getter có thể bị gọi nhiều lần trong change detection và tạo array mới không cần thiết. Dùng `computed`/selector có dependency rõ, rồi tham chiếu giá trị dẫn xuất từ template.

### 11.5. `OnPush` không chữa thuật toán O(N log N)

`ChangeDetectionStrategy.OnPush` giúp giới hạn một số lượt kiểm tra view theo triggers, nhưng khi Signal/input liên quan thực sự đổi và component cần render, một phép sort đắt vẫn phải chạy nếu bạn đặt nó trong đường đọc. Đừng dùng OnPush như thay thế profiling.

## 12. Dùng Chrome Performance và User Timing để tìm nút thắt

Khi đã có microbenchmark, hãy ghi một interaction trace để biết transform có gây nghẽn frame thật hay không.

### 12.1. Quy trình ghi trace

1. Mở ứng dụng với dataset/fixture kích thước đại diện, tốt nhất bằng **production/optimized build**.
2. Mở browser DevTools → **Performance** (tên tab có thể thay đổi theo browser).
3. Chọn CPU throttling phù hợp thiết bị mục tiêu nếu cần.
4. Bắt đầu recording, thực hiện **một tương tác**: nhập query hoặc đổi sort.
5. Dừng recording ngay sau khi giao diện ổn định.
6. Tìm main-thread scripting tasks, user-timing marks, render/layout/paint và GC.
7. Khoanh vùng hàm transform, frame dài hoặc nhiều DOM mutations.
8. Lặp lại với cùng thao tác sau thay đổi code.

Không kết luận chỉ từ cảm giác “nhấn có vẻ mượt”. Trường hợp thay query trong 50.000 rows có thể bị ảnh hưởng bởi hoạt động ngoài chương trình, browser extension hoặc thiết bị phát sinh throttling.

### 12.2. Gắn mark cho một phép biến đổi

```ts
export function measureTransformOnce(
  courses: readonly Course[],
  filters: CourseFilters
): CoursesViewModel {
  performance.mark('courses-transform:start');

  try {
    return buildCoursesView(courses, filters);
  } finally {
    performance.mark('courses-transform:end');

    performance.measure(
      'courses-transform',
      'courses-transform:start',
      'courses-transform:end'
    );

    performance.clearMarks('courses-transform:start');
    performance.clearMarks('courses-transform:end');
  }
}
```

`performance.measure` tạo entry trên User Timing timeline, hữu ích khi soi trace. **Instrumentation có overhead**: bật trong môi trường profiling, không nhất thiết giữ trong mọi render production.

Để tránh trộn nhiều calls, không dùng tên marks chung khi tác vụ có thể **chạy xen kẽ bất đồng bộ**; ví dụ trên đo một hàm **đồng bộ**, nên hai marks nằm trong cùng call stack. Nếu có nhiều tasks async, dùng tên/ID riêng hoặc Performance API theo thiết kế tương ứng.

### 12.3. Angular DevTools kiểm tra điều gì?

Angular DevTools có các khả năng quan sát component/change detection/profiling tùy phiên bản và môi trường. Dùng nó để nhận biết:

- View/component nào được cập nhật khi người dùng đổi bộ lọc.
- Có component nào được kiểm tra quá nhiều không?
- Render hàng chục/hàng trăm cards đang tốn gì?
- Có event nào kích hoạt chuỗi update ngoài dự kiến không?

Vị trí và tên tab có thể thay đổi theo phiên bản Angular DevTools. Đừng gọi một tính năng cụ thể “luôn có” mà không đối chiếu môi trường đang chạy.

### 12.4. Trình tự kết luận từ trace

Nếu chart cho thấy:

```text
Scripting  ────────  45 ms
Layout     ──        5 ms
Paint      ─         2 ms
```

đây là **số liệu giả định minh họa cách đọc**, không phải số đo của project. Cần mở rộng scripting call stack để xem thực sự là `sort`, logging, JSON parsing, event handler hay callback khác. Không tự quy toàn bộ 45 ms cho `computed`.

Ngược lại, nếu scripting ít nhưng layout/paint lớn, việc precompute lowercase title có thể không giải quyết nghẽn chính.

## 13. Tối ưu: tạo search index một lần cho mỗi phiên bản dữ liệu

Trong baseline, mỗi lần query đổi, filter gọi `course.title.toLowerCase()` trên từng row. Với 50.000 rows và nhiều lần gõ phím, đây có thể là chi phí lặp lại đáng kể.

Một phương án là tạo bản ghi có **search key** được chuẩn hóa từ title, rồi tái sử dụng cho những lần filter sau.

### 13.1. Chỉ mục đọc, không làm biến đổi entity gốc

```ts
// course-search-index.ts

import {
  Course,
  CourseCardVm,
  CourseFilters,
  CoursesViewModel
} from './courses.models';

import {
  compareCourses,
  normalizeQuery
} from './course-transform';

export interface CourseSearchEntry {
  readonly course: Course;
  readonly searchKey: string;
}

export function createSearchIndex(
  courses: readonly Course[]
): readonly CourseSearchEntry[] {
  return courses.map(course => ({
    course,
    searchKey: course.title.toLowerCase()
  }));
}
```

Index này cấp phát thêm **N objects** và **N normalized strings** (chi phí cụ thể tùy JS engine). Nó chỉ hợp lý nếu dữ liệu được tìm nhiều lần trong khi source tương đối ổn định. Nếu người dùng mở trang và lọc đúng một lần, chi phí tạo index có thể **không được hoàn vốn**.

### 13.2. Biến đổi dựa trên index

```ts
export function buildCoursesViewIndexed(
  index: readonly CourseSearchEntry[],
  filters: CourseFilters
): CoursesViewModel {
  const needle = normalizeQuery(filters.query);

  const matched = index.filter(entry =>
    (filters.level === 'all' ||
      entry.course.level === filters.level) &&
    entry.searchKey.includes(needle)
  );

  const sorted = [...matched].sort((a, b) =>
    compareCourses(a.course, b.course, filters.sort)
  );

  const limit = Math.max(0, Math.floor(filters.limit));

  const cards: CourseCardVm[] = sorted
    .slice(0, limit)
    .map(({ course }) => ({
      id: course.id,
      title: course.title,
      level: course.level,
      priceVnd: course.priceVnd
    }));

  return {
    totalMatches: matched.length,
    cards
  };
}
```

Hợp đồng **giống baseline**: đếm tất cả matches, sort trước slice, tie-break theo ID, dữ liệu card không đổi.

### 13.3. Test tính đúng trước benchmark

```ts
// course-search-index.spec.ts

import { makeCourses } from './courses.fixtures';
import { buildCoursesView } from './course-transform';

import {
  createSearchIndex,
  buildCoursesViewIndexed
} from './course-search-index';

it('indexed cho cùng kết quả với baseline', () => {
  const rows = makeCourses(50_000);
  const index = createSearchIndex(rows);

  const cases: CourseFilters[] = [
    {
      query: 'angular',
      level: 'advanced',
      sort: 'price-asc',
      limit: 30
    },
    {
      query: '',
      level: 'all',
      sort: 'title-asc',
      limit: 20
    },
    {
      query: 'no-match',
      level: 'all',
      sort: 'price-asc',
      limit: 30
    },
    {
      query: 'rxjs',
      level: 'basic',
      sort: 'title-asc',
      limit: 0
    }
  ];

  for (const filters of cases) {
    expect(
      buildCoursesViewIndexed(index, filters)
    ).toEqual(
      buildCoursesView(rows, filters)
    );
  }
});
```

Ca có `limit=0` đặc biệt quan trọng: `cards=[]` nhưng `totalMatches` vẫn là số hàng khớp. Đừng tối ưu thành `if (limit===0) return {totalMatches:0, cards:[]}` nếu business contract cần count chính xác.

### 13.4. Phân biệt chi phí xây index và chi phí query

Khi đo, báo riêng:

- **Build index:** `createSearchIndex(rows)` mất bao lâu và cấp phát bao nhiêu.
- **Query baseline:** mỗi lần `buildCoursesView(rows,filters)`.
- **Query indexed:** mỗi lần `buildCoursesViewIndexed(index,filters)`.
- **Tổng cho k lượt tìm kiếm:** build-index cost + k × indexed-query cost, so với k × baseline-query cost.

Không lấy thời gian query đã index rồi cố tình giấu chi phí tạo index. Với danh sách thay đổi liên tục, chi phí reindex có thể lớn hơn lợi ích giảm lowercase.

### 13.5. Invalidation của index

Nếu title của C101 đổi, `searchKey` đã tính trước sẽ sai cho đến khi tạo index mới.

Đúng:

```ts
const rows = signal<readonly Course[]>([]);

const searchIndex = computed(() =>
  createSearchIndex(rows())
);

const query = signal('angular');

const filteredEntries = computed(() => {
  const needle = normalizeQuery(query());

  return searchIndex().filter(entry =>
    entry.searchKey.includes(needle)
  );
});
```

- Đổi query → tính lại filter, **không reindex**.
- Thay rows bằng array mới → reindex theo snapshot mới.
- Mutate object/array cũ tại chỗ → có nguy cơ cache stale.

Nếu entities thường update từng phần, có thể dùng Map index cập nhật gia tăng theo action ID; nhưng điều đó thêm sự phức tạp về invalidation, đồng bộ và bộ nhớ. Chỉ áp dụng khi profiling cho thấy reindex là nút thắt.

### 13.6. Index này không phải full-text search engine

`searchKey.includes(needle)` chỉ là substring search. Nó không xử lý stemming, ranking, typo tolerance hay inverted index. Với query phức tạp trên dữ liệu rất lớn, cân nhắc **server search index** thay vì tự cài một công cụ tìm kiếm nặng trong main thread.

## 14. Tối ưu thuật toán sort/limit cho danh sách lớn

Một VM chỉ cần **30 cards** nhưng baseline sort **8.333 rows khớp**. Đây là chỗ có thể tối ưu thuật toán, nhưng không được thay thứ tự kết quả.

### 14.1. Lỗi phổ biến: slice trước khi sort

```ts
// SAI về kết quả top 30 toàn bộ tập khớp:
const page = matched
  .slice(0, 30)
  .sort((a, b) => a.priceVnd - b.priceVnd);
```

Thao tác này chỉ tìm 30 phần tử đầu rồi sort chúng, không chọn 30 bản ghi rẻ nhất trong **toàn bộ matched**.

### 14.2. Test nhỏ bắt lỗi `slice` quá sớm

Dữ liệu đầu vào cố ý đảo thứ tự giá:

```ts
const prices: readonly Course[] = [
  {
    id: 'C303',
    title: 'NgRx State',
    level: 'advanced',
    priceVnd: 300_000
  },
  {
    id: 'C101',
    title: 'Angular Signals',
    level: 'basic',
    priceVnd: 250_000
  },
  {
    id: 'C202',
    title: 'RxJS Operators',
    level: 'advanced',
    priceVnd: 180_000
  }
];

const vm = buildCoursesView(prices, {
  query: '',
  level: 'all',
  sort: 'price-asc',
  limit: 2
});

expect(vm.totalMatches).toBe(3);
expect(vm.cards.map(card => card.id)).toEqual([
  'C202',
  'C101'
]);
```

Nếu `slice` trước, hai phần tử đầu là C303/C101 và C202 **biến mất khỏi lựa chọn** — sai nghiệp vụ dù code có vẻ nhanh hơn.

### 14.3. Top-K với max-heap

Nếu chỉ cần M item rẻ nhất trên K matches và M nhỏ hơn K rất nhiều, có thể duy trì một **max-heap kích thước M** trong quá trình quét:

1. Lọc tất cả N rows theo query/level, đồng thời đếm `totalMatches`.
2. Với mỗi match, đưa vào heap nếu heap chưa đủ M.
3. Nếu heap đầy, so item mới với item “tệ nhất” trong heap.
4. Khi item mới tốt hơn, thay đỉnh và cân bằng heap.
5. Sort **M item cuối** theo comparator để trả đúng order như baseline.

Độ phức tạp phần chọn top M xấp xỉ **O(K log M)**; bộ nhớ heap **O(M)** thay vì sort toàn K. Nhưng viết heap đúng **tie-breaker theo ID, empty case, limit=0 và comparator tổng quát** phức tạp hơn sort mặc định.

Không tự chọn heap chỉ vì nghe O(K log M) tốt hơn O(K log K); với K nhỏ, array sort native thường đơn giản và hiệu quả. Benchmark cùng output và workloads mới quyết định.

### 14.4. Chỉ mục đã sort trước

Nếu dữ liệu khóa học hiếm khi thay giá, có thể duy trì danh sách ID theo price/title order một lần, rồi filter theo query/level trên thứ tự đó. Tuy nhiên:

- Khi title/price đổi, index sort phải cập nhật.
- Mỗi sort mode có thể cần index riêng.
- Query và level vẫn cần xét đủ rows để tính count chính xác.
- Cache nhiều sort orders tăng bộ nhớ.
- Lọc trên index đã sort vẫn phải bảo đảm quyền truy cập/tenant và ổn định thứ tự.

Một chỉ mục pre-sorted không tự phù hợp cho tập dữ liệu cập nhật liên tục hoặc có nhiều chế độ sort tùy biến.

### 14.5. Sắp xếp trên server

Nếu dữ liệu có 100.000 hoặc hàng triệu rows và UI chỉ cần 30 items/trang, giải pháp hợp lý thường là **server-side filter + sort + pagination**. Client nhận `items + totalMatches` và không cần tải toàn bộ tập rồi sort trên main thread.

Điều này chuyển một phần chi phí sang backend/network. Cần đo latency mạng, round-trip, cache, tính nhất quán trang, authorization và chi phí query server. Không tuyên bố server-side luôn nhanh hơn khi offline/local-first là yêu cầu.

## 15. Tránh copy/format data lặp lại

### 15.1. Đừng normalize title trong comparator

```ts
// Dễ tốn thêm chi phí O(K log K) lần tạo string:
items.sort((a, b) =>
  a.title.toLowerCase().localeCompare(
    b.title.toLowerCase()
  )
);
```

Comparator có thể được gọi nhiều lần trong quá trình sort. Nếu query thực sự cần sort theo title chuẩn hóa, hãy chuẩn bị sort key ở bước lập index hoặc dùng comparator nhất quán theo locale — rồi đo tổng chi phí precompute và memory.

### 15.2. Tạo `Intl.Collator` một lần khi cần sort locale

```ts
const collator = new Intl.Collator('vi-VN', {
  sensitivity: 'base',
  numeric: true
});

const byVietnameseTitle = (
  a: Course,
  b: Course
): number =>
  collator.compare(a.title, b.title) ||
  a.id.localeCompare(b.id);
```

Một `Intl.Collator` có chi phí khởi tạo và cơ chế so sánh riêng. Không khẳng định nó luôn nhanh hơn `localeCompare` ở mọi engine, nhưng tái dùng collator giúp tránh chi phí tạo object mỗi comparator call.

**Chú ý correctness:** collator có `sensitivity:'base'` có thể coi một số ký tự khác nhau là tương đương theo locale. Tie-breaker ID giúp output xác định; **đây là một sort policy khác** so với baseline `title.localeCompare`. Nếu thay policy, phải cập nhật test expected rõ ràng, không so deep-equal với baseline khác contract.

### 15.3. Format giá ngoài vòng filter/sort

```ts
// Đúng khi chỉ cần số học và sort:
const minPrice = Math.min(
  ...visible.map(course => course.priceVnd)
);
```

Với mảng rất lớn, spread cả mảng vào `Math.min` có thể gặp giới hạn số arguments của engine. Với tập lớn, dùng vòng lặp hoặc `reduce` thay vì spread toàn bộ dữ liệu. Ví dụ trên chỉ thích hợp cho **visible đã giới hạn**, như 30 cards.

Giá hiển thị có thể format trong Angular template bằng pipe phù hợp hoặc tạo một formatter được tái sử dụng cho các cards. Đừng format 50.000 giá thành chuỗi mỗi khi query đổi nếu UI chỉ hiển thị 30.

### 15.4. Không bỏ kiểm tra đầu ra để “benchmark công bằng”

Khi so hai pipeline, hãy so `totalMatches`, thứ tự IDs, giá và level trước. Có thể một cách nhanh hơn vì nó **không làm đầy đủ công việc**. Correctness là điều kiện tiên quyết.

## 16. Tách RxJS event rate khỏi chi phí `computed`/selector

Một input tìm kiếm có thể phát sự kiện mỗi lần người dùng gõ, nhưng UI không nhất thiết cần chạy phép lọc 50.000 rows tại **mọi keystroke**.

### 16.1. Debounce trước tầng xử lý nặng

```ts
import {
  debounceTime,
  distinctUntilChanged,
  map
} from 'rxjs';

const queries$ = searchControl.valueChanges.pipe(
  map(value => normalizeQuery(value ?? '')),
  debounceTime(200),
  distinctUntilChanged()
);
```

Đây là ví dụ một luồng Angular Reactive Forms với `searchControl` đã được tạo. `debounceTime(200)` là **200 ms delay sau lần input cuối** trước khi phát query; nó không làm thuật toán lọc O(N) trở thành O(log N), mà chỉ giảm số lần tính không cần thiết.

### 16.2. Kết hợp Observable với Signal một lần ở owner thích hợp

```ts
import {
  toSignal
} from '@angular/core/rxjs-interop';

readonly debouncedQuery = toSignal(
  this.queries$,
  { initialValue: '' }
);
```

Đoạn này nằm trong một class được khởi tạo ở Angular injection context và có `queries$` hợp lệ. `toSignal` nên được tạo **một lần**, không gọi từ template hoặc `computed` lặp lại. Nó quản lý subscription theo owner mặc định, trừ khi dùng cấu hình lifecycle khác.

### 16.3. Kết hợp filter với switchMap khi chuyển xử lý sang server

```ts
import {
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';

interface ApiCoursePage {
  readonly items: readonly Course[];
  readonly totalMatches: number;
}

type LoadResult =
  | { readonly kind: 'success'; readonly page: ApiCoursePage }
  | { readonly kind: 'error'; readonly message: string };

const results$ = queries$.pipe(
  switchMap(query =>
    api.search({
      query,
      level: 'all',
      sort: 'price-asc',
      limit: 30
    }).pipe(
      map((page): LoadResult => ({
        kind: 'success',
        page
      })),

      catchError(() =>
        of<LoadResult>({
          kind: 'error',
          message: 'Không tải được khóa học.'
        })
      )
    )
  )
);
```

`api.search(...)` là adapter giả định trả `Observable<ApiCoursePage>`. Bắt lỗi **trong inner** giúp một HTTP error không kết thúc toàn stream query. `switchMap` chỉ giữ kết quả request mới nhất trong subscription, nhưng không đảm bảo backend đã rollback công việc khi unsubscribe.

### 16.4. Debounce không dùng để che lỗi tính toán

Nếu kết quả cần cập nhật ngay khi user bấm nút, debounce 200 ms có thể làm UX kém. Đo thời gian thực:

`Tổng trễ cảm nhận = chờ debounce + CPU transform hoặc network + render`.

Giảm số lần CPU chạy nhưng thêm 200 ms phản hồi không tự là một cải thiện nếu SLA giao diện yêu cầu phản hồi tức thì.

### 16.5. Retry và refresh cùng query

`distinctUntilChanged` hợp lý trên *typing stream*, nhưng một lệnh người dùng bấm **Thử lại** cùng query có thể bị lọc nếu dùng chung một pipeline chỉ so query string. Tách intent `typing/refresh/retry` hoặc thiết kế reducer/Effect khác để retry có ý nghĩa.

## 17. Angular rendering: danh sách 30 và danh sách 50.000

### 17.1. Ranh giới giữa data VM và DOM

Khi `totalMatches=8333` nhưng `cards.length=30`, component chỉ cần render 30 cards và nhãn tổng. Không kéo toàn bộ 8.333 match vào `@for` nếu chưa có nhu cầu.

```html
<p>Tìm thấy {{ view().totalMatches }} khóa học</p>

@for (card of view().cards; track card.id) {
  <app-course-card [card]="card" />
}
```

`track card.id` giúp Angular nhận dạng items ổn định; nó **không** cắt giảm chi phí filter/sort đang chạy phía trước.

### 17.2. Khi thật sự cần cuộn trên danh sách dài

Angular CDK virtual scrolling có thể giảm số DOM nodes render cùng lúc:

```ts
// course-list.component.ts — minh họa
import {
  ChangeDetectionStrategy,
  Component,
  Input
} from '@angular/core';

import {
  ScrollingModule
} from '@angular/cdk/scrolling';

import {
  CourseCardVm
} from './courses.models';

@Component({
  standalone: true,
  selector: 'app-course-virtual-list',
  imports: [ScrollingModule],
  changeDetection: ChangeDetectionStrategy.OnPush,

  template: `
    <cdk-virtual-scroll-viewport
      itemSize="48"
      class="viewport"
    >
      <div
        *cdkVirtualFor="
          let card of cards;
          trackBy: trackById
        "
        class="row"
      >
        {{ card.title }}
      </div>
    </cdk-virtual-scroll-viewport>
  `,

  styles: [`
    .viewport { height: 480px; width: 100%; }
    .row { height: 48px; }
  `]
})
export class CourseVirtualListComponent {
  @Input({ required: true })
  cards: readonly CourseCardVm[] = [];

  readonly trackById = (
    _index: number,
    item: CourseCardVm
  ) => item.id;
}
```

Đây là ví dụ **fixed-size virtualization**: chiều cao row phải nhất quán với `itemSize=48`; các cards có chiều cao biến động cần strategy phù hợp. Virtualization giảm lượng DOM đang sống, nhưng **không tự giảm số rows mà filter/sort ở client đã xử lý**.

### 17.3. Không nhầm `OnPush`, `track` và virtualization

| Cơ chế | Tác dụng chính | Không tự giải quyết |
| --- | --- | --- |
| `computed` / selector memoization | Giảm tính lại derivation khi inputs không đổi | DOM quá nhiều |
| `ChangeDetectionStrategy.OnPush` | Giới hạn/điều khiển những lượt check view | Sort O(K log K) khi inputs đổi |
| `@for ... track id` | Giúp tái sử dụng views/DOM items | Chi phí filter N records |
| CDK virtual scroll | Giới hạn DOM nodes/render ở viewport | Tải và giữ N records trong RAM |
| Server pagination | Giảm data transfer và client work | Network latency / backend query cost |

Không có một công tắc “tối ưu Angular” áp dụng đúng cho mọi bottleneck.

### 17.4. Khi list component vẫn render nhiều lần

Nếu mỗi lần thay `layout`, toàn bộ `cards` array bị map lại dù data không đổi, kiểm tra:

- Selector/computed tạo array mới ở đúng tầng nào?
- Input references có bị clone vô cớ bởi reducer?
- Getter/template method có gọi `map/filter/sort` lần nữa không?
- `track` có dùng **ID ổn định** thay vì index cho danh sách reordering không?
- Component con có nhận object identity mới không cần thiết không?
- Có Pipe/presentation logic nặng chạy trên mọi item không?

Dùng Angular DevTools và Performance trace để xác nhận, không chỉ nhìn `console.log` từ constructor.

## 18. Bộ nhớ, allocation và garbage collection

Tối ưu CPU mà không đo allocation có thể chuyển bottleneck sang GC.

### 18.1. Một lần tính baseline tạo gì?

Với K = 8.333, M = 30:

- `matched`: array chứa ~8.333 references.
- `sorted`: array copy ~8.333 references; sort có thể dùng thêm memory nội bộ.
- `slice`: array 30 references.
- `map`: array mới và 30 card objects.
- Normalized query string và lowercase title strings khi lọc.
- Objects/buffers khác của JS engine tùy môi trường.

Đây là **ước lượng theo cấu trúc phép toán**, không là số heap bytes đã đo. Cùng một object có thể được engine tối ưu/cấp phát khác nhau.

### 18.2. Pre-index tăng memory để giảm CPU lặp lại

Với `createSearchIndex(50_000)`, có thêm ~50.000 entries và search strings. Nếu dataset cập nhật nhiều, có thể đồng thời tồn tại index cũ và mới cho đến khi GC chạy. Một bài toán có ít RAM có thể thích baseline dù query chạy chậm hơn một chút.

### 18.3. Quy trình đo memory

1. Chạy application với dataset cố định và production-like build.
2. Đặt trạng thái ổn định, ghi baseline memory/heap snapshot.
3. Thực hiện chuỗi query **có số lượt cố định**.
4. Dùng DevTools Memory/Allocation profiler để so allocations, retained objects và GC.
5. Thay đổi code, lặp lại cùng kịch bản.
6. Đối chiếu số subscriptions đang sống và retained references.

Đừng dựa vào một lần `performance.memory` vì API đó không có hợp đồng phổ quát trên mọi browser, và một số giá trị phụ thuộc implementation. Memory panel/snapshots có ngữ cảnh thực tế hơn.

### 18.4. Phân biệt allocation ngắn hạn với memory leak

Tạo 30 card objects mỗi lần query đổi không tự là leak nếu chúng được giải phóng. Leak xảy ra khi resource vẫn **bị giữ tham chiếu** ngoài vòng đời mong muốn: subscription không dọn, cache không giới hạn, closures giữ array lớn, global map không xóa keys cũ.

Lưu dữ liệu lớn trong RxJS `shareReplay` không có chính sách scope/teardown hoặc giữ nhiều phiên bản state cũng có thể tăng retained memory. Cần xem ai còn sở hữu reference, không chỉ nhìn số allocations.

### 18.5. Cẩn thận với cache theo query không giới hạn

```ts
// Anti-pattern nếu query có thể là gần như vô hạn:
const cache = new Map<string, CoursesViewModel>();

function viewForQuery(query: string) {
  if (!cache.has(query)) {
    cache.set(
      query,
      buildCoursesView(rows, { ...filters, query })
    );
  }

  return cache.get(query)!;
}
```

Mỗi lần người dùng gõ một query mới, Map có thể giữ một VM mới, không có eviction, dataset versioning hay tenant isolation. Một cache đúng cần:

- Cache key đủ input: query, level, sort, limit, dataset version, scope.
- Giới hạn size/TTL hoặc eviction policy.
- Invalidate khi rows/permission/tenant đổi.
- Đánh đổi memory với compute có đo.

Đôi khi **không cache** là lựa chọn đơn giản và an toàn hơn.

## 19. Số lần change detection không đồng nghĩa số lần projector chạy

NgRx/Signals có thể trả về cùng một reference của VM khi input không đổi, nhưng Angular vẫn có những sự kiện khác khiến component được kiểm tra. Ngược lại, một selector tính lại nhưng output rất nhỏ và DOM reuse tốt có thể không gây vấn đề đáng kể.

### 19.1. Bốn counters hữu ích

Trong giai đoạn profiling, ghi riêng:

1. Số lần input event phát.
2. Số lần computed/projector function chạy.
3. Số lần component nhận VM reference mới.
4. Số lần render/update frame thực sự phát sinh.

Nếu 20 keystrokes → 20 query events nhưng chỉ 1 request/do transform do debounce, công cụ đo cần chỉ ra đó là **giảm nhịp input**. Nếu 1 event → 12 projector runs, cần kiểm tra duplicated subscriptions/selectors hoặc reference churn.

### 19.2. Không đặt logging không kiểm soát trong hot path

```ts
const vm = computed(() => {
  console.log('đang tính lại 50.000 rows');
  return expensiveTransform(rows());
});
```

`console.log` trên mỗi lần recompute có overhead và có thể làm trace sai lệch. Trong code production, computed nên là phép tính thuần. Với diagnostics, dùng một wrapper công cụ có bật/tắt hoặc counter ngoài state chỉ trong test/profile.

### 19.3. Instrumentation cũng có chi phí

Nếu cần đo thời gian của từng stage, đưa `performance.mark`/`measure` vào một phiên profiling xác định. Đừng giữ hàng nghìn PerformanceEntry không cần thiết trong phiên production dài; clear measures có chủ đích sau khi thu thập kết quả.

Với các thao tác cực ngắn, overhead của `performance.now()` có thể chiếm tỷ lệ lớn. Khi đó nên đo **một batch nhiều operations** và chia trung bình, đồng thời vẫn kiểmtra kết quả để compiler/runtime không dễ loại bỏ công việc.

## 20. Cách kiểm tra chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Bằng chứng nên thu | Hướng sửa sau khi xác nhận |
| --- | --- | --- | --- |
| Đổi layout làm lọc 50k rows | Dependencies quá rộng hoặc reducer clone rows | Call-count filter trước/sau đổi layout | Tách selector/computed theo input |
| Mỗi keystroke đóng băng UI | Lọc/sort quá thường xuyên | Timeline scripting và event count | Debounce hợp lý; optimize/search server |
| Cards chỉ 30 mà vẫn lag | Sort K lớn, title normalization hoặc component khác | CPU profile call tree | Pre-index/top-K/split stages |
| Có 8k cards DOM | Render toàn match set | DOM count, layout/paint trace | Pagination/virtual scroll |
| Lần đầu chậm, lần sau nhanh | Cold-start/index/JIT/lazy compute | First-read vs warm-run | Hoãn/batch precompute khi phù hợp |
| Đổi query làm tăng heap lâu dài | Cache không eviction, subscription leak | Heap snapshots, retained objects | Scope cache và cleanup |
| Selector luôn rerun sau action khác | Input array identity đổi | Reference comparison + projector spy | Không clone state vô can |
| Kết quả sort sai sau “tối ưu” | Slice trước sort hoặc sai tie-break | Golden output test | Sửa correctness trước timing |
| UI vẫn chậm sau khi giảm projector count | Render/style/layout là bottleneck | Angular DevTools + Performance | Tối ưu DOM/styling |
| Số đo run-to-run biến động | GC, CPU throttling, noise, cache | Repeated runs, median/p95 | Chuẩn hóa môi trường đo |

### 20.1. Một quy trình điều tra có thứ tự

1. Ghi lại **hành động gây chậm**, dataset N/K/M và thiết bị.
2. Dùng một test correctness để bảo vệ output trước khi chỉnh code.
3. Dùng call counter xác nhận projector/computed chạy bao nhiêu lần.
4. Dùng CPU profile tìm stage mất thời gian.
5. Dùng memory/DOM tools để phát hiện allocations/GC/layout.
6. Chọn một tối ưu **có giả thuyết cụ thể**.
7. Chạy lại cùng benchmark và kiểm tra output không đổi.
8. Ghi nhận điều kiện áp dụng, trade-offs và giới hạn.

Không tối ưu tất cả các tầng cùng lúc; làm vậy khó chứng minh cải thiện đến từ thay đổi nào.

## 21. Cấu trúc report đo hiệu năng có thể tái lập

Một báo cáo gọn có thể dùng mẫu:

```text
MỤC TIÊU
- Hành động: đổi sort 'price-asc' sau khi nhập 'angular'.
- Dataset: 50.000 rows; 8.333 matches; limit=30.
- Kết quả đúng: totalMatches=8333, cards.length=30.

MÔI TRƯỜNG
- Angular/RxJS/NgRx version: ghi bản đã pin.
- Browser/version + OS + device/CPU: ghi thực tế.
- Build mode: production/optimized hoặc development.
- CPU throttling: có/không, cấu hình.
- Warmup: 10; samples: 40; số lần lặp độc lập: ...

BASELINE
- First-read latency (ms): [đo]
- Query median / p95 (ms): [đo]
- Sort median / p95 (ms): [đo]
- Main thread scripting (ms): [đo]
- DOM nodes / peak heap: [đo]

THAY ĐỔI
- Tách selector theo query/sort/limit hoặc pre-index title.
- Dataset/contract output giữ nguyên.
- Chi phí tạo index và memory tăng: [đo]

SAU THAY ĐỔI
- Query median / p95 (ms): [đo]
- DOM/frame time: [đo]
- Kiểm thử correctness: PASS/FAIL
- Các rủi ro khác: cache invalidation, memory, build support.

KẾT LUẬN
- Chỉ tuyên bố cải thiện khi các điều kiện đo tương đương.
- Nêu giới hạn thiết bị/queries và follow-up đo production.
```

**Các ô [đo] là chỗ điền số liệu sau khi chạy benchmark thật**; bài học không bịa số benchmark. Nếu không đo được một chỉ số, ghi “chưa đo”, không suy diễn từ chỉ số khác.

### 21.1. Khi nói “cải thiện 40%” phải có cơ sở

Nếu median baseline là B ms và median mới là A ms trên **cùng điều kiện**, phần trăm giảm thời gian được tính:

```text
giảm thời gian (%) = (B - A) / B × 100
```

Chỉ áp dụng khi B > 0 và B/A là các giá trị đo thật. Nếu biến động giữa các runs lớn hơn chênh lệch, không kết luận chắc chắn từ một số thập phân.

### 21.2. Performance budget trong CI

Có thể có quy trình **performance regression suite** trên hardware ổn định với budget thống kê, nhưng **unit tests** thông thường không nên fail vì `medianMs < 3` trên máy CI bất kỳ. Nên tách:

- Test deterministic cho correctness và recomputation count.
- Benchmark/trace có thiết bị, build và workload được kiểm soát.
- Alert với điều kiện định nghĩa rõ, có so baseline và vùng noise.

Không đưa timing ngẫu nhiên vào một bài test logic rồi gọi đó là đảm bảo hiệu năng.

## 22. Các anti-pattern cần tránh

### 22.1. Đo dev mode rồi mặc định production cũng thế

Angular dev mode có kiểm tra/instrumentation khác production. Dùng production-like build để quyết định tối ưu, dù dev mode vẫn hữu ích để tìm bug logic.

### 22.2. So cache hit với cold computation

`computed()` lần hai dùng cache và gần như không làm lọc; so nó với một `array.filter(...)` bắt buộc tính lại không cùng workload. Tách benchmark **cold compute**, **warm cache read**, **invalidation + recompute**.

### 22.3. Đếm số `set` như số recomputations

Computed lazy và có thể gom thay đổi trước khi đọc. Một test cần counter trong function thực sự tính toán, không dựa vào số event.

### 22.4. Gọi `selector.projector` rồi đánh giá cache

Projector bỏ qua wrapper memoization. Đo call count/cache bằng selector hoàn chỉnh với input selectors.

### 22.5. Dùng deep equality mọi nơi để giữ cache

So sâu 50.000 rows cũng tốn O(N) hoặc hơn và có thể làm chậm hơn việc recompute đơn giản. Sửa nguồn reference churn và chia dependency trước.

### 22.6. Sửa array state tại chỗ

`rows.sort(...)` hoặc `rows.push(...)` trong selector/reducer vi phạm immutable update, có thể giữ reference cũ và làm cache sai.

### 22.7. Map/filter/sort trực tiếp trong template getter

Angular có thể gọi lại trên mỗi lượt view check; dùng computed/selector thuần thay vì tính ngẫu nhiên trong getter.

### 22.8. Tách computed nhưng các tầng vẫn đọc chung toàn bộ feature object

Nếu mọi tầng đọc một Signal object lớn thay vì chỉ đọc fields cần thiết, thay field phụ vẫn có thể invalidate cả graph. Thiết kế state granularity đúng mục tiêu.

### 22.9. Tối ưu bằng `slice` trước `sort`

Trả kết quả sai top M toàn bộ tập. Chỉ làm nếu yêu cầu là “sort những phần tử trong trang hiện tại”, và ghi rõ semantics khác.

### 22.10. Precompute index nhưng không invalidate khi data đổi

Title mới sẽ không được tìm thấy hoặc title cũ vẫn khớp. Index phải có owner và phiên bản dataset rõ.

### 22.11. Tạo cache Map không giới hạn

Query strings, filter combinations và dataset versions có thể tạo vô hạn entries. Cần giới hạn, invalidation và isolation theo user/tenant.

### 22.12. Dùng `track index` cho danh sách bị reorder

Khi sort thay, index không đại diện identity của entity. Dùng `track course.id` khi ID ổn định.

### 22.13. Nghĩ virtual scroll làm giảm chi phí lọc

Virtual scroll chủ yếu giảm DOM/layout; filter/sort 50.000 rows vẫn diễn ra nếu pipeline vẫn ở client.

### 22.14. Giảm số lần CPU chạy bằng debounce quá dài

Một delay lớn có thể làm người dùng thấy app chậm hơn dù CPU rảnh. Đo tổng interaction latency.

### 22.15. Cài một cache thứ hai quanh mọi NgRx selector

NgRx đã có memoization cho `createSelector`. Cache thêm có thể tạo stale data, memory growth và invalidate sai. Chỉ mở rộng cache nếu có **workload cụ thể** yêu cầu.

### 22.16. Đo một lần rồi kết luận

JIT, GC, CPU throttling và công việc nền có thể gây lệch. Dùng warmups, repeated samples, median/p95 và điều kiện đo.

### 22.17. Không kiểm định cùng kết quả khi so hai implementations

Một cách “nhanh” vì trả ít items hoặc bỏ sort không được xem tương đương. Luôn so golden output, kể cả empty/limit 0/tie-break.

### 22.18. Dùng fixed threshold trên mọi máy CI

Thời gian chạy khác nhau theo hardware/thermal/build. Unit tests chỉ nên assert deterministic behavior; performance budgets cần suite/environment riêng.

### 22.19. Đọc raw `performance.memory` như bằng chứng duy nhất

API/browser có giới hạn. Dùng memory profiler, heap snapshots và retained-object analysis phù hợp.

### 22.20. Đánh đồng unsubscription với server cancellation

Nếu chuyển từ client sort sang server search, `switchMap` unsubscribe request cũ không chắc hủy công việc phía server; race/idempotency/authorization vẫn cần đúng.

### 22.21. Dùng computed để làm side effect đo lường production

Một computed nên thuần. Test counter làm instrumentation có kiểm soát, nhưng không viết Signal hoặc dispatch action trong body computed chỉ để thống kê.

### 22.22. Không đo trên thiết bị mục tiêu

Một desktop nhanh có thể xử lý 50.000 rows ổn nhưng điện thoại tầm trung có thể giật; cần profile trên lớp thiết bị người dùng thật sự sử dụng.

### 22.23. Không tách cold-start khỏi warm state

Tạo index và render đầu có thể chậm dù những lần lọc sau nhanh. Trình bày cả hai khi so sánh công bằng.

### 22.24. Dùng instrumentation quá nặng trên mỗi item

`console.log` trong 50.000 vòng lặp có thể biến logger thành bottleneck chính. Đo stage tổng thể, hạn chế tracing quá chi tiết trừ khi thật sự cần.

## 23. Bài tập thực hành: tối ưu có kiểm chứng

Tập dữ liệu **dùng chung định nghĩa** `makeCourses(50_000)` ở mục 2. Mỗi ca là một thí nghiệm **độc lập**, không cộng CPU times, caches, query counts hoặc card totals giữa các ca. Tất cả numbers dưới đây là dữ liệu giả định để tái tạo phép tính, **không phải số đo latency**.

### 23.1. Ca A — kiểm chứng baseline

Input:

```ts
const filters: CourseFilters = {
  query: 'angular',
  level: 'advanced',
  sort: 'price-asc',
  limit: 30
};
```

Nhiệm vụ:

1. Chạy `buildCoursesView(makeCourses(50_000),filters)`.
2. Assert `totalMatches` và `cards.length`.
3. Assert mọi card level advanced, title chứa angular.
4. Assert cards theo price-asc và tie-break ID.
5. Ghi rõ đây là test correctness, **chưa đo performance**.

### 23.2. Ca B — cold và warm computed

1. Tạo `signal(2)` và `computed` nhân 100.000, có counter test.
2. Chưa đọc computed: assert counter 0.
3. Đọc hai lần: assert counter 1.
4. `set(3)`: trước khi đọc lại vẫn counter 1.
5. Đọc lần kế: counter 2.

**Mục tiêu:** giải thích lazy cache/invalidation thay vì chỉ đo thời gian `total()` lần hai.

### 23.3. Ca C — grouped Signal updates

1. Computed normalize `query`, có counter.
2. Đọc lần đầu `'a'`.
3. `set('ab')`, `set('abc')`, `set('angular')` trước khi đọc lại.
4. Đọc computed.

**Kỳ vọng:** computed quan sát `angular` và chỉ cần **một recomputation** sau các sets đó. Không biến Signal thành event queue.

### 23.4. Ca D — thay limit không được filter/sort lại

1. Xây `filtered`, `sorted`, `page` bằng ba computed.
2. Đọc page lần đầu, counter mỗi tầng = 1.
3. Thay `limit` từ 20 sang 10, đọc page lại.

**Kỳ vọng:** filter=1, sort=1, page=2, số items page=10.

### 23.5. Ca E — NgRx layout thay nhưng filter không đổi

1. Tạo local `createSelector` có `filterSpy` đếm calls.
2. Gọi với root state layout list, rows/query ổn định.
3. Tạo root state mới chỉ đổi layout grid.
4. Gọi lại local selector.

**Kỳ vọng:** không tăng projector calls; output array reference được tái sử dụng nếu input selectors trả cùng values.

### 23.6. Ca F — reference churn không cần thiết

1. Tạo `AppState` có `rows` array.
2. Gọi `selectFilteredCourses(stateA)`.
3. Tạo `stateB` clone `rows=[...rows]` nhưng nội dung không đổi.
4. Gọi lại selector.

**Kỳ vọng:** kết quả nội dung bằng nhau nhưng projector **có thể** chạy lại do rows reference mới. Thảo luận cách sửa reducer thay vì thêm deep equality trên 50.000 items.

### 23.7. Ca G — baseline vs indexed cùng output

1. Dựng index một lần bằng `createSearchIndex(rows)`.
2. Chạy baseline và indexed cho query hẹp, query rộng, query không khớp và limit 0.
3. So deep-equal `totalMatches/cards`.
4. Chỉ khi mọi ca pass mới đo median/p95.

**Kỳ vọng:** không có “tối ưu” nào được phép làm giảm count hoặc đổi sort policy.

### 23.8. Ca H — amortized cost của index

Giả định bạn đã đo được các số **thực trên máy**:

- `B`: median time baseline per query.
- `I`: median time indexed query.
- `C`: time build index.

Tính số lượt query `k` sao cho indexed có lợi:

```text
C + k × I < k × B

Nếu B > I:
k > C / (B - I)
```

**Nhiệm vụ:** thay B/I/C bằng số đã đo thật, nêu không tính memory hay GC thì bất đẳng thức có giới hạn gì. Không bịa B/I/C nếu chưa có kết quả.

### 23.9. Ca I — sửa sai `slice-before-sort`

Dùng ba items giá 300.000, 250.000, 180.000 VND theo thứ tự C303, C101, C202; sort price-asc, limit 2.

**Kỳ vọng:** C202 và C101. Viết test khiến code `slice(0,2).sort(...)` thất bại.

### 23.10. Ca J — count và DOM không phải cùng một số

Query `angular` + advanced trên 50.000 rows, limit 30.

**Kỳ vọng:** 8.333 matches, **30 rendered cards**. Cho biết phép đo nào xem selector CPU, phép đo nào xem DOM/layout, vì sao `@for track` không thể giảm số lượt filter của selector.

### 23.11. Ca K — profiling trên main thread

1. Bật production-like build, ghi thiết bị/browser/version.
2. Performance recording cho query hẹp.
3. Phân biệt scripting, layout, paint và GC.
4. Đánh dấu transform đồng bộ bằng `performance.mark/measure`.
5. Ghi thời gian thật vào template báo cáo, không lấy số giả định ở mục 12.

**Kỳ vọng:** báo cáo có ranh giới đo và giả thuyết bottleneck, không chỉ ảnh chụp một thanh timeline.

### 23.12. Ca L — kiểm tra phân trang và UI

1. Trả 30 cards và `totalMatches=8333` từ VM.
2. Render bằng `@for (card of ...; track card.id)`.
3. Thay sort, kiểm tra cards vẫn đúng; nếu nhu cầu render nhiều rows, thử CDK virtual scrolling.
4. Chỉ số render được đo bằng Performance panel.

**Kỳ vọng:** không tạo 8.333 DOM nodes khi UI chỉ cần trang 30; không tự nhận virtual scroll làm selector nhanh hơn.

### 23.13. Ca M — lỗi cache/invalidation

1. Tạo `searchIndex=computed(()=>createSearchIndex(rows()))`.
2. Đọc index và lọc C101 theo title hiện hành.
3. Thay C101 title bằng **bản sao object mới và rows array mới**.
4. Đọc lại index/query results.

**Kỳ vọng:** searchKey được cập nhật; title cũ không còn khớp khi title thực sự đổi. Nếu mutate object/array tại chỗ, test có thể bắt stale cache.

### 23.14. Ca N — đo nhiều workloads

Với mỗi case **riêng**:

- Case 1: query hẹp `angular` + advanced + price-asc + limit 30.
- Case 2: query rỗng + all + price-asc + limit 30.
- Case 3: query không khớp + all + price-asc + limit 30.

Chạy baseline/optimized theo cùng quy trình warmup/samples. So median, p95 và output. **Không cộng số ms giữa ba case** thành “tổng một lần tìm kiếm”.

### 23.15. Ca O — chọn giải pháp theo evidence

Cho ba profile **giả định, chỉ để chọn hướng điều tra**:

1. Filter/sort chiếm đa số thời gian CPU; DOM 30 cards.
2. Filter nhanh; layout/paint kéo dài vì 10.000 DOM rows.
3. Query mới mỗi keystroke làm nhiều phép transform nhưng từng lần khá nhẹ.

**Nhiệm vụ:** chọn một giả thuyết tối ưu đầu tiên tương ứng: chia/preindex/thuật toán; virtualization/pagination; giảm event rate bằng debounce hợp lý. Nêu **phép đo** sẽ dùng để xác nhận.

### 23.16. Yêu cầu nộp bài

1. Viết `makeCourses(50_000)` deterministic và các types.
2. Viết baseline `buildCoursesView` thuần, có tie-break ID.
3. Viết test correctness cho query hẹp/rộng/empty và limit=0.
4. Viết `computed` baseline và pipeline tách filter/sort/limit.
5. Đo recomputation count bằng counters test, không gọi HTTP hoặc timer thật.
6. Xây NgRx selectors theo tầng với input selectors cụ thể.
7. Viết test local projector spy để chứng minh layout không invalidate filter.
8. Viết indexed version và so cùng kết quả với baseline.
9. Đo index build time và query time riêng.
10. Ghi median/p95/first-read và môi trường đo thực tế.
11. Dùng Performance/Angular DevTools để xác nhận bottleneck trong UI.
12. Trình bày trade-offs CPU/memory/UX và kế hoạch kiểm tra regression.
13. Không đặt một ngưỡng ms cố định làm điều kiện pass trên CI ngẫu nhiên.
14. Không quy “có 50.000 entities” thành “phải render 50.000 DOM nodes”.

### 23.17. Bảng tự đối chiếu

| Ca | Bất biến cần chứng minh |
| --- | --- |
| A | `totalMatches=8333`, `cards.length=30`, đúng level/sort |
| B | `computed` lazy; cache hit không tăng counter |
| C | Nhiều `set` trước read, một recomputation cho giá trị cuối |
| D | Đổi limit chỉ tăng page count, không tăng filter/sort |
| E | Đổi layout không làm lại filter projector |
| F | Clone rows làm reference mới, có thể phá memoization |
| G | Baseline và index trả cùng VM với mọi input đã nêu |
| H | Điểm hòa vốn `k > C/(B-I)` khi B > I |
| I | Sort-before-slice trả C202, C101 |
| J | 8.333 matches khác 30 cards DOM |
| K | Báo cáo có trace, điều kiện và timings đo thật |
| L | Chỉ render số items cần; track theo ID |
| M | Thay title bằng immutable update làm index cập nhật |
| N | Ba workloads đo riêng, không cộng |
| O | Chọn tối ưu đúng bottleneck qua evidence |

**Tất cả 15 ca là các thí nghiệm độc lập.** Số lượng 8.333 là kết quả suy ra từ generator, không phải kết quả benchmark. Những trường hợp tối ưu phải kiểm định output trước, rồi mới so thời gian.

## 24. Checklist trước khi chấp nhận tối ưu

- [ ] Có workload cụ thể: N/K/M, query/sort/limit và thiết bị.
- [ ] Output baseline được xác minh độc lập theo dữ kiện nghiệp vụ.
- [ ] Không mutate input arrays hoặc entity objects trong computed/selector.
- [ ] Phân biệt `computed` lazy cache hit, invalidation và recompute.
- [ ] Không đếm số `set` thay cho số lần projector thực sự chạy.
- [ ] Dùng selector đầy đủ để test NgRx memoization, không dùng riêng `projector`.
- [ ] Input selectors trả reference ổn định khi phần liên quan không đổi.
- [ ] Không clone rows vô can trong reducer.
- [ ] Không đưa side effect/HTTP/dispatch vào computed hoặc selector projector.
- [ ] Các tầng filter/sort/limit có dependency graph rõ ràng.
- [ ] Tối ưu query không làm thay sort order hoặc totalMatches.
- [ ] Với index, tính cả cost xây, memory và invalidation.
- [ ] Không slice trước sort nếu contract là top-M toàn dataset.
- [ ] Nếu dùng precomputed key, xử lý cập nhật title/tenant/scope.
- [ ] Không dùng deep equality O(N) như phản xạ đầu tiên.
- [ ] Có kiểm tra empty query/no results/limit=0/tie-break.
- [ ] Có đo first-read và steady-state riêng.
- [ ] Benchmark dùng cùng output, cùng build/device và đủ repeated samples.
- [ ] Ghi median/p95, không tuyên bố từ một lần console.time.
- [ ] Không có ms “kết quả đo” do suy đoán từ thuật toán.
- [ ] Profile CPU và memory/GC khi có dấu hiệu allocation.
- [ ] Phân biệt selector cost với Angular CD/DOM/layout/paint.
- [ ] `@for track` dùng ID ổn định, không dựa index khi reorder.
- [ ] Chỉ render số cards cần hoặc dùng virtualization/pagination.
- [ ] Không kỳ vọng OnPush/track/virtualization tự giảm O(N) filter.
- [ ] Nếu debounce, có tính cả UX latency được thêm.
- [ ] Nếu server search, có đo network/backend và bảo vệ request cũ.
- [ ] Cache có giới hạn và invalidation đúng phiên bản dữ liệu.
- [ ] Performance tests có môi trường/budget riêng, unit tests deterministic.
- [ ] Không dùng profiler chỉ từ một screenshot thiếu call tree/context.
- [ ] Chưa coi Markdown hoàn thành là đã chạy build hay QA học thuật.

## 25. Tài liệu tham khảo và phạm vi phiên bản

Những điểm cần đối chiếu khi áp dụng vào dự án:

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — Computed Signals](https://angular.dev/guide/signals#computed-signals-are-both-lazily-evaluated-and-memoized)
- [Angular — Performance](https://angular.dev/best-practices/runtime-performance)
- [Angular — Angular DevTools](https://angular.dev/tools/devtools)
- [Angular CDK — Scrolling](https://material.angular.dev/cdk/scrolling/overview)
- [NgRx Store — Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx Store — Testing](https://ngrx.io/guide/store/testing)
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [MDN — Performance.now](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now)
- [MDN — Performance.mark](https://developer.mozilla.org/en-US/docs/Web/API/Performance/mark)
- [Chrome DevTools — Performance](https://developer.chrome.com/docs/devtools/performance/)

Angular, NgRx, RxJS, CDK và browser APIs thay đổi theo phiên bản. Khi copy snippets, đối chiếu **Angular/NgRx/RxJS/CDK versions đã pin**, bundler target và browser support của dự án. Các số `50_000`, `8_333`, `30`, danh sách IDs và giá đều là **fixtures minh họa**. Chúng không đại diện thời gian đo trên sản phẩm thật.

Những snippet `it(...)` được rải theo chủ đề; khi ghép thành spec file cần imports/fixtures và test runner tương ứng. Bài chỉ hoàn thành **việc soạn và xác minh Markdown** ở bước viết; phép đo benchmark, chạy ứng dụng thật và QA nội dung chuyên sâu thuộc các bước thực thi/đánh giá tiếp theo.

## Ghi nhớ

- **Không tối ưu khi chưa xác định nút thắt.** Tách đo CPU, recomputation count, memory/GC và DOM/render.
- **Angular `computed` là lazy và memoized.** Dependency đổi có thể invalidate; nó recompute khi được đọc, không có nghĩa mỗi `set` tương ứng một lần chạy.
- **NgRx `createSelector` memoize dựa trên input selector values.** Projector trực tiếp kiểm logic, không kiểm wrapper cache.
- **Tách filter, sort và limit theo dependencies** giúp thay layout/limit không buộc lọc và sort lại khi dữ liệu nguồn không đổi.
- **Đo 50.000 records với output xác định:** query Angular + advanced có 8.333 matches; UI chỉ render 30 cards trong ví dụ.
- **Tính đúng là bất biến.** `slice-before-sort` không tương đương sort-before-slice nếu yêu cầu top-M toàn tập.
- **Pre-index/search cache đổi CPU lấy memory và chi phí invalidation.** Đừng loại cost khởi tạo khỏi benchmark.
- **Đo cold-start riêng steady-state**; cùng dữ liệu/build/thiết bị và báo median/p95 chứ không bịa số ms.
- **`@for track`/OnPush/virtualization giải quyết các phần khác nhau.** Không có một giải pháp tự giảm mọi chi phí từ filter đến DOM.
- **Performance diagnosis là quy trình có thể tái lập**, gồm baseline, giả thuyết, thay đổi, đo lại và kiểm chứng regression.
