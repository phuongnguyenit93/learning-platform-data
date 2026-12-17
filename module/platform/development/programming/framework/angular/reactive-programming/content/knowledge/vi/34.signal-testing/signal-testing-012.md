# Kiểm thử nhiều cập nhật liên tiếp và invariant trạng thái

Một màn hình Angular hiển thị danh sách khóa học và khóa đang được chọn. Người dùng chọn khóa A, danh sách được refresh rồi A biến mất, tiếp đó người dùng chọn B và một phản hồi HTTP cũ trả về. Từng dòng code có thể “chạy đúng”, nhưng toàn màn hình lại có lúc hiển thị **đã chọn A** khi A không còn trong danh sách; hoặc loading đã tắt trong khi một request khác vẫn đang chạy.

Đó là lý do kiểm thử Signals không nên chỉ viết `expect(count()).toBe(3)` sau ba lần `set`. Chúng ta còn phải xác minh **invariant trạng thái** — các điều kiện luôn phải đúng tại những điểm quan sát được — và kiểm tra chuỗi chuyển trạng thái liên tiếp, điểm cập nhật bất biến, tác động của `computed`, lịch chạy `effect`, thay đổi template và kết quả bất đồng bộ đến sai thứ tự.

Bài **“Kiểm thử nhiều cập nhật liên tiếp và invariant trạng thái”** thuộc chương **Kiểm thử Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong phạm vi module, Angular **Signals** giữ trạng thái đồng bộ và derived state; **RxJS** xử lý sự kiện, HTTP và hủy request; **NgRx** hỗ trợ tổ chức state/actions/effects ở phạm vi lớn hơn. Bài phát triển một mô hình trạng thái khóa học có invariant rõ ràng, kiểm thử bằng Jasmine, Angular `TestBed`, rồi mở rộng sang RxJS interop và SignalStore.

**Nguyên tắc nền tảng:** `signal.set/update` thay đổi giá trị đồng bộ; `computed` được invalidated và tính lại khi đọc; Angular `effect` chạy theo cơ chế lập lịch riêng nên **không phải nhật ký đồng bộ của mọi phép cập nhật**. Vì vậy cần kiểm tra invariant tại **điểm commit state**, không chỉ kỳ vọng một Effect có thể “nhìn thấy” mọi trạng thái trung gian.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa invariant từ hợp đồng nghiệp vụ và phân biệt với một assertion chỉ kiểm tra giá trị cuối.
2. Giải thích khác biệt giữa `set`, `update`, `computed`, `effect` và thời điểm Angular change detection quan sát state.
3. Tìm ra trạng thái trung gian không hợp lệ khi cập nhật nhiều writable Signals tách rời.
4. Thiết kế một **state snapshot** và hàm chuyển trạng thái thuần để cập nhật nhiều field nhất quán qua **một `signal.update`**.
5. Test chuỗi `select → remove → refresh → retry`, khẳng định invariant đúng **sau từng bước**, không chỉ sau bước cuối.
6. Viết test cho Signals derived: lazy computation, dependency tracking, equality, dữ liệu bất biến và reference mutation.
7. Test Angular `OnPush` template sau nhiều updates bằng `TestBed`/change detection mà không phụ thuộc cứng vào số lần Effect chạy.
8. Xác minh xử lý HTTP đến muộn (A → B → A), kiểm tra `requestId` và cancellation giới hạn ở client.
9. Kiểm tra nối Signal ↔ Observable không suy ra tất cả cập nhật đồng bộ đều phải phát thành Observable event riêng.
10. Dùng các test theo bảng chuyển trạng thái, deterministic randomized sequences và mô hình tham chiếu để giảm lỗi hiếm ở ranh giới state.

## 1. Invariant là gì và khác “giá trị mong muốn” thế nào?

**Invariant** là điều kiện phải đúng cho mọi state hợp lệ của feature, không phụ thuộc user vừa nhấn nút nào. Với màn hình Course Catalogue:

- `selectedId === null` **hoặc** danh sách `courses` chứa Course có ID đang chọn.
- Không có hai Course cùng ID trong danh sách (theo hợp đồng dữ liệu của ví dụ).
- `phase === 'loading'` **khi và chỉ khi** `activeRequestId !== null`.
- `phase === 'error'` **khi và chỉ khi** `error !== null`; error phải là message không rỗng.
- `phase === 'ready'` có thể có danh sách rỗng: **không đánh đồng ready với “ít nhất một khóa”**.
- Phản hồi request cũ **không có quyền ghi** nếu request không còn active.

Các điều kiện ấy tạo **một bộ ràng buộc liên hệ nhiều field**, không thể test chỉ bằng một giá trị.

### Giá trị cuối cùng đúng chưa chắc mọi bước đều đúng

~~~typescript
// Hai Signals tách rời, minh họa dễ sinh trạng thái trung gian:
const courses = signal([
  { id: 'A', title: 'Angular' },
  { id: 'B', title: 'RxJS' }
]);
const selectedId = signal<string | null>('A');

courses.set([{ id: 'B', title: 'RxJS' }]);
// Ở dòng này: selectedId() vẫn là 'A' nhưng A đã biến mất.

selectedId.set(null);
// Cuối cùng thì invariant lại đúng.
~~~

Một test chỉ assert `selectedId() === null` ở dòng cuối sẽ **bỏ sót** điểm sau `courses.set`. Một computed hoặc callback đọc state **giữa hai dòng** có thể thấy kết hợp không hợp lệ. Angular `effect` có thể được lên lịch và gộp thay đổi nên không thể dựa vào log của Effect để kiểm tra mọi bước trung gian.

### Sơ đồ hai lối cập nhật

~~~mermaid
flowchart TD
    START["State: courses=[A,B], selected=A"]
    SPLIT["Hai Signals độc lập"]
    BAD["courses=[B], selected=A - invariant sai"]
    END["courses=[B], selected=null"]
    ATOMIC["Một state.update"]
    COMMIT["Commit {courses:[B], selected:null}"]
    START --> SPLIT
    SPLIT --> BAD
    BAD --> END
    START --> ATOMIC
    ATOMIC --> COMMIT
~~~

**Lựa chọn của bài:** dùng một Signal cho các field cần giữ nhất quán cùng nhau; derived Signals đọc từ snapshot đó. Đây là cách dễ xác định **một commit point**. Không cần gom mọi thứ của cả ứng dụng vào một object khổng lồ; chỉ gom những field có invariant liên quan vào đúng **state owner**.

## 2. Đồng bộ của set/update và lịch chạy của computed/effect

~~~typescript
import { computed, signal } from '@angular/core';

const count = signal(0);
const doubled = computed(() => count() * 2);

count.set(1);
expect(count()).toBe(1);       // Read sau set nhìn thấy giá trị mới.
expect(doubled()).toBe(2);     // computed đọc giá trị hiện hành.

count.update(value => value + 1);
count.update(value => value + 1);

expect(count()).toBe(3);
expect(doubled()).toBe(6);
~~~

`set` ghi giá trị mới; `update` tính giá trị tiếp theo từ **giá trị hiện hành**. Trong các ví dụ này không có `await` và không có timer: đọc Signal ngay sau update phản ánh snapshot vừa commit.

### computed không phải một stream phát từng sự kiện

~~~typescript
const reads: number[] = [];
const source = signal(0);
const triple = computed(() => {
  const value = source();
  reads.push(value);
  return value * 3;
});

source.set(1);
source.set(2);
source.set(3);

expect(triple()).toBe(9);
// Nếu computed chưa hề được đọc trước đó, nó chỉ cần tính
// từ giá trị hiện tại; không phải bắt buộc tính 1, 2, 3.
expect(reads).toEqual([3]);
~~~

`computed` được đánh giá **lazy** và ghi nhớ giá trị tính theo dependency/equality; nó không có nghĩa là “event listener” sẽ gọi lần lượt cho từng `set` trước khi ai đó đọc nó. Nếu bài toán cần audit **mọi sự kiện**, dùng action/event stream hoặc ghi event tại boundary thao tác; đừng dùng `computed` làm lịch sử.

### effect cũng không phải vòng lặp đồng bộ sau mỗi set

Angular `effect` chạy theo cơ chế lập lịch của Angular, phụ thuộc loại effect và vòng đời owner. Viết:

~~~typescript
count.set(1);
count.set(2);
count.set(3);
~~~

không tạo hợp đồng rằng một `effect(() => count())` phải quan sát **đúng ba lần** với 1, 2, 3. Nhiều cập nhật có thể được **coalesce** trước một lượt Effect chạy. Trong test, hãy kiểm tra **trạng thái ổn định sau change detection** hoặc test chuỗi event ở nơi sản sinh chúng, không assert số lần effect chạy cho từng synchronous write nếu nghiệp vụ không yêu cầu.

## 3. Mô hình Course Catalogue: các kiểu dữ liệu

~~~typescript
// course-catalogue.model.ts
export interface Course {
  readonly id: string;
  readonly title: string;
}

export type CataloguePhase =
  | 'idle'
  | 'loading'
  | 'ready'
  | 'error';

export interface CatalogueState {
  readonly courses: readonly Course[];
  readonly selectedId: string | null;
  readonly phase: CataloguePhase;
  readonly activeRequestId: string | null;
  readonly error: string | null;
}

export const initialCatalogueState: CatalogueState = {
  courses: [],
  selectedId: null,
  phase: 'idle',
  activeRequestId: null,
  error: null
};
~~~

**State này cố ý không lưu** `selectedCourse` hay `courseCount` dưới dạng writable fields; đó là derived state có thể tính từ `courses` và `selectedId`. Cũng không lưu `isLoading` đồng thời với `phase` vì hai cờ dễ mâu thuẫn sau cập nhật liên tiếp.

### Hợp đồng invariant được viết thành code

~~~typescript
// course-catalogue.invariants.ts
import { CatalogueState } from './course-catalogue.model';

export function catalogueInvariantErrors(
  state: CatalogueState
): readonly string[] {
  const issues: string[] = [];
  const ids = state.courses.map(course => course.id);
  const unique = new Set(ids);

  if (unique.size !== ids.length) {
    issues.push('courses chứa ID trùng');
  }
  if (state.courses.some(course =>
    course.id.trim() === '' || course.title.trim() === ''
  )) {
    issues.push('Course ID/title không hợp lệ');
  }
  if (state.selectedId !== null &&
      !unique.has(state.selectedId)) {
    issues.push('selectedId không còn thuộc courses');
  }
  if ((state.phase === 'loading') !==
      (state.activeRequestId !== null)) {
    issues.push('loading và activeRequestId không khớp');
  }
  if ((state.phase === 'error') !==
      (state.error !== null)) {
    issues.push('error/phase không khớp');
  }
  if (state.error !== null && state.error.trim() === '') {
    issues.push('error message phải có nội dung');
  }
  return issues;
}

export function assertCatalogueInvariant(
  state: CatalogueState
): void {
  const problems = catalogueInvariantErrors(state);
  if (problems.length) {
    throw new Error('Invariant failed: ' + problems.join('; '));
  }
}
~~~

**Hợp đồng của bài:** dữ liệu Course phải có ID và title khác rỗng; đây là một quyết định kiểm thử, không phải quy định chung của Angular. Nếu backend cho phép placeholder title rỗng ở trạng thái draft, invariant tương ứng phải nới đúng theo domain. Validation runtime API sẽ xử lý thêm các field ngoài mô hình này.

## 4. Pure transition function: một nơi định nghĩa các phép chuyển

Để test logic không phụ thuộc Angular scheduler, ta viết một **hàm chuyển trạng thái thuần**:

~~~typescript
// course-catalogue.transition.ts
import {
  CatalogueState, Course
} from './course-catalogue.model';
import {
  assertCatalogueInvariant
} from './course-catalogue.invariants';

export type CatalogueAction =
  | { readonly type: 'select'; readonly id: string | null }
  | { readonly type: 'remove'; readonly id: string }
  | {
      readonly type: 'startLoad';
      readonly requestId: string;
    }
  | {
      readonly type: 'loadSuccess';
      readonly requestId: string;
      readonly courses: readonly Course[];
    }
  | {
      readonly type: 'loadFailure';
      readonly requestId: string;
      readonly message: string;
    }
  | { readonly type: 'reset' };

function validCourses(
  courses: readonly Course[]
): boolean {
  const ids = courses.map(course => course.id);
  return new Set(ids).size === ids.length &&
    courses.every(course =>
      course.id.trim() !== '' &&
      course.title.trim() !== ''
    );
}

export function transitionCatalogue(
  state: CatalogueState,
  action: CatalogueAction
): CatalogueState {
  // Phát hiện caller đưa vào state vốn đã sai.
  assertCatalogueInvariant(state);
  let next: CatalogueState;

  switch (action.type) {
    case 'select': {
      // Không cho chọn ID không có trong danh sách hiện tại.
      const permitted = action.id === null ||
        state.courses.some(course => course.id === action.id);
      next = permitted
        ? { ...state, selectedId: action.id }
        : state;
      break;
    }

    case 'remove': {
      const remaining = state.courses.filter(
        course => course.id !== action.id
      );
      next = remaining.length === state.courses.length
        ? state
        : {
            ...state,
            courses: remaining,
            selectedId: state.selectedId === action.id
              ? null
              : state.selectedId
          };
      break;
    }

    case 'startLoad': {
      if (action.requestId.trim() === '') {
        throw new Error('requestId bắt buộc');
      }
      next = {
        ...state,
        phase: 'loading',
        activeRequestId: action.requestId,
        error: null
      };
      break;
    }

    case 'loadSuccess': {
      if (state.phase !== 'loading' ||
          state.activeRequestId !== action.requestId) {
        next = state; // Result stale không có quyền ghi.
        break;
      }
      if (!validCourses(action.courses)) {
        throw new Error('API trả Course list không hợp lệ');
      }

      // Clone cấu trúc để state owner không giữ object mutable
      // của API caller; thay theo policy snapshot immutable.
      const courses = action.courses.map(course => ({ ...course }));
      const stillSelected = state.selectedId !== null &&
        courses.some(course => course.id === state.selectedId);

      next = {
        ...state,
        courses,
        selectedId: stillSelected ? state.selectedId : null,
        phase: 'ready',
        activeRequestId: null,
        error: null
      };
      break;
    }

    case 'loadFailure': {
      if (state.phase !== 'loading' ||
          state.activeRequestId !== action.requestId) {
        next = state;
        break;
      }
      next = {
        ...state,
        phase: 'error',
        activeRequestId: null,
        error: action.message.trim() ||
          'Không thể tải khóa học.'
      };
      break;
    }

    case 'reset': {
      next = {
        courses: [],
        selectedId: null,
        phase: 'idle',
        activeRequestId: null,
        error: null
      };
      break;
    }
  }

  assertCatalogueInvariant(next);
  return next;
}
~~~

### Vì sao phải validate cả đầu vào và đầu ra?

Khi test `transitionCatalogue`, assert state đầu vào hợp lệ giúp phát hiện một writer trước đó đã làm hỏng invariant; assert state đầu ra chứng minh **từng action** giữ contract. Ở production có thể cân nhắc chi phí validation (nhất là scan hàng nghìn items), nhưng trong bài test/đường biên decode đây là công cụ chẩn đoán hữu ích.

### Vì sao select ID không hợp lệ trả nguyên state?

Đây là policy của ví dụ: một click cũ vào Course đã bị xóa được **bỏ qua**. Sản phẩm khác có thể phát validation error hoặc điều hướng về danh sách. Điểm quan trọng là transition không được tạo trạng thái `selectedId` trỏ đến record không tồn tại.

### Sơ đồ trạng thái tải

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: startLoad R1
    Loading --> Loading: startLoad R2 (thay R1)
    Loading --> Ready: loadSuccess đúng R2
    Loading --> Error: loadFailure đúng R2
    Ready --> Loading: refresh R3
    Error --> Loading: retry R4
    Ready --> Idle: reset
    Error --> Idle: reset
    Loading --> Idle: reset / bỏ result cũ
~~~

Trong ví dụ, `courses` có thể được giữ lại khi phase `loading` hoặc `error`; `selectedId` vẫn phải chỉ tới một Course trong danh sách hiện hành. Template nên thể hiện đây là **dữ liệu cũ** khi phase đang loading/error, không âm thầm gắn nhãn “mới nhất”.

## 5. Một Signal owner, một commit cho mỗi action

Thay vì tạo writable `courses`, `selectedId`, `phase` và `error` riêng lẻ, model giữ **một Signal cho CatalogueState**.

~~~typescript
// course-catalogue.model-signals.ts
import { computed, signal } from '@angular/core';
import {
  CatalogueAction, transitionCatalogue
} from './course-catalogue.transition';
import {
  CatalogueState, initialCatalogueState
} from './course-catalogue.model';

export function createCatalogueModel(
  initial: CatalogueState = initialCatalogueState
) {
  const state = signal<CatalogueState>(initial);

  const selectedCourse = computed(() => {
    const snapshot = state();
    return snapshot.courses.find(
      course => course.id === snapshot.selectedId
    ) ?? null;
  });

  const courseCount = computed(
    () => state().courses.length
  );
  const isLoading = computed(
    () => state().phase === 'loading'
  );

  function dispatch(action: CatalogueAction): void {
    state.update(current => transitionCatalogue(current, action));
  }

  return {
    state: state.asReadonly(),
    selectedCourse,
    courseCount,
    isLoading,
    dispatch
  };
}
~~~

Khi `dispatch` gọi `state.update`, transition tính **toàn bộ snapshot tiếp theo** rồi trả về. Các field liên quan được commit cùng một giá trị Signal. Component bên ngoài chỉ được đọc qua `state.asReadonly()`, không thể tùy ý `state.set` phá invariant.

**Giới hạn của `asReadonly`:** nó chỉ ngăn gọi `set/update` qua type/API Signal, **không đóng băng sâu object hoặc array bên trong**. Caller giữ một tham chiếu tới object rồi mutate nested fields vẫn có thể phá state; bài sẽ test điều này và dùng immutability tại boundaries.

### Vì sao một update khác nhiều set?

~~~typescript
// Không nên tách hai field liên quan:
courses.set(remaining);
selectedId.set(null);

// Nên gom một snapshot có invariant:
state.update(previous => ({
  ...previous,
  courses: remaining,
  selectedId: previous.selectedId === removedId
    ? null
    : previous.selectedId
}));
~~~

Ở ví dụ thứ hai, `remaining` phải là danh sách đã được tính bất biến từ snapshot `previous` trong phạm vi logic thực tế, không dùng một biến toàn cục có thể stale. Hàm transition ở mục 4 đảm nhiệm điều đó. Một commit Signal giúp tránh trạng thái kết hợp **không hợp lệ giữa hai set calls**; không biến nhiều network requests thành giao dịch atomic ở backend.

## 6. Test thuần: invariant đúng sau từng action

Một test đơn giản có thể chạy mà không cần `TestBed`:

~~~typescript
// course-catalogue.transition.spec.ts
import {
  CatalogueState, Course, initialCatalogueState
} from './course-catalogue.model';
import {
  transitionCatalogue
} from './course-catalogue.transition';
import {
  assertCatalogueInvariant
} from './course-catalogue.invariants';

const A: Course = { id: 'A', title: 'Angular' };
const B: Course = { id: 'B', title: 'RxJS' };
const C: Course = { id: 'C', title: 'NgRx' };

const ready: CatalogueState = {
  courses: [A, B],
  selectedId: 'A',
  phase: 'ready',
  activeRequestId: null,
  error: null
};

describe('Catalogue transitions', () => {
  it('xóa khóa đang chọn phải reset selectedId cùng một lần chuyển', () => {
    const result = transitionCatalogue(ready, {
      type: 'remove', id: 'A'
    });

    expect(result.courses).toEqual([B]);
    expect(result.selectedId).toBeNull();
    expect(result.phase).toBe('ready');
    expect(() => assertCatalogueInvariant(result))
      .not.toThrow();
    expect(ready.selectedId).toBe('A'); // Không mutate đầu vào.
    expect(ready.courses).toEqual([A, B]);
  });

  it('xóa khóa khác vẫn giữ selection hợp lệ', () => {
    const result = transitionCatalogue(ready, {
      type: 'remove', id: 'B'
    });
    expect(result.courses).toEqual([A]);
    expect(result.selectedId).toBe('A');
    expect(() => assertCatalogueInvariant(result))
      .not.toThrow();
  });

  it('chọn ID không tồn tại không được làm state sai', () => {
    const result = transitionCatalogue(ready, {
      type: 'select', id: 'MISSING'
    });
    expect(result).toBe(ready);
    expect(result.selectedId).toBe('A');
  });
});
~~~

### Test một chuỗi dài, không chỉ state cuối

~~~typescript
it('mọi snapshot sau chuỗi actions đều hợp lệ', () => {
  let state: CatalogueState = initialCatalogueState;
  const actions = [
    { type: 'startLoad', requestId: 'r1' },
    { type: 'loadSuccess', requestId: 'r1', courses: [A, B] },
    { type: 'select', id: 'A' },
    { type: 'remove', id: 'B' },
    { type: 'startLoad', requestId: 'r2' },
    { type: 'loadSuccess', requestId: 'r2', courses: [B, C] },
    { type: 'select', id: 'C' },
    { type: 'remove', id: 'C' },
    { type: 'reset' }
  ] as const;

  const snapshots: CatalogueState[] = [state];

  actions.forEach((action, index) => {
    state = transitionCatalogue(state, action);
    snapshots.push(state);
    expect(() => assertCatalogueInvariant(state))
      .withContext('action index ' + index)
      .not.toThrow();
  });

  // Bước refresh loại A khỏi danh sách; selection phải reset
  // ngay trong snapshot của chính action loadSuccess(r2).
  expect(snapshots[6].selectedId).toBeNull();
  expect(snapshots[snapshots.length - 1])
    .toEqual(initialCatalogueState);
});
~~~

**Lưu ý index:** `snapshots[0]` là state ban đầu. Hành động thứ 6 trong mảng (index 5) là `loadSuccess(r2)`; vì vậy snapshot sau hành động ấy là `snapshots[6]`. Nếu chỉ assert snapshot cuối sau `reset`, bạn có thể bỏ qua bug ở lúc refresh.

## 7. Kiểm tra trạng thái trung gian bằng một test cố tình thất bại

Để thấy lý do thiết kế một snapshot, ta minh họa một phản ví dụ. Đừng giữ test thất bại này trong suite production; dùng làm bài tập thảo luận.

~~~typescript
// PHẢN VÍ DỤ: hai Signal writes tạo window bất hợp lệ.
const courses = signal<readonly Course[]>([A, B]);
const selectedId = signal<string | null>('A');

function check(): boolean {
  const chosen = selectedId();
  return chosen === null ||
    courses().some(course => course.id === chosen);
}

expect(check()).toBeTrue();
courses.set([B]);
expect(check()).toBeFalse(); // Đã thấy trạng thái lỗi.
selectedId.set(null);
expect(check()).toBeTrue();
~~~

**Không có nghĩa Angular effect chắc chắn render trạng thái trung gian đó.** Ví dụ chứng minh rằng **synchronous read giữa hai writes** có thể thấy invariant sai. Component, computed được đọc thủ công, callback cùng call stack hoặc service khác có thể quan sát tại đây. Reactive rendering có thể coalesce updates, nhưng coalescing không phải cơ chế thay thế invariant ở owner.

## 8. Test Signals thật: set/update nhiều lần và derived state

~~~typescript
// course-catalogue.model-signals.spec.ts
import {
  createCatalogueModel
} from './course-catalogue.model-signals';
import {
  assertCatalogueInvariant
} from './course-catalogue.invariants';

describe('Catalogue Signals model', () => {
  it('mọi dispatch commit snapshot hợp lệ', () => {
    const model = createCatalogueModel();

    model.dispatch({ type: 'startLoad', requestId: 'r1' });
    expect(model.isLoading()).toBeTrue();
    expect(model.state().activeRequestId).toBe('r1');

    model.dispatch({
      type: 'loadSuccess',
      requestId: 'r1',
      courses: [A, B]
    });
    expect(model.courseCount()).toBe(2);
    expect(model.isLoading()).toBeFalse();

    model.dispatch({ type: 'select', id: 'A' });
    expect(model.selectedCourse()?.title).toBe('Angular');

    model.dispatch({ type: 'remove', id: 'A' });
    expect(model.selectedCourse()).toBeNull();
    expect(model.state().selectedId).toBeNull();
    expect(model.courseCount()).toBe(1);
    expect(() => assertCatalogueInvariant(model.state()))
      .not.toThrow();
  });

  it('liên tiếp select → remove → select không để ID mồ côi', () => {
    const model = createCatalogueModel(ready);
    model.dispatch({ type: 'select', id: 'B' });
    expect(model.selectedCourse()?.id).toBe('B');

    model.dispatch({ type: 'remove', id: 'B' });
    expect(model.selectedCourse()).toBeNull();

    model.dispatch({ type: 'select', id: 'A' });
    expect(model.selectedCourse()?.id).toBe('A');
    expect(() => assertCatalogueInvariant(model.state()))
      .not.toThrow();
  });
});
~~~

Trong những test trên, `A`, `B` và `ready` là các fixtures từ phần trước; nếu lưu ở file test độc lập, chuyển chúng vào một helper **trong chính spec** hoặc import từ file fixtures của dự án. Chúng chỉ là dữ liệu đầu vào, không phải state lưu trữ bên ngoài model.

### Một kiểm thử tránh assertion quá yếu

~~~typescript
// YẾU: đúng count nhưng có thể sai selection.
expect(model.courseCount()).toBe(1);

// MẠNH HƠN: kiểm tra số lượng, selection và invariant.
expect(model.courseCount()).toBe(1);
expect(model.selectedCourse()).toBeNull();
expect(model.state().selectedId).toBeNull();
assertCatalogueInvariant(model.state());
~~~

**Chú ý:** không kiểm tra mọi field không liên quan ở mỗi test. Thay vào đó, chọn assertions mô tả đặc tả của action và thêm **một invariant checker dùng lại** để không bỏ sót quan hệ giữa các fields.

## 9. Test computed lazy evaluation và cache

`computed` chỉ chạy lại khi cần để cung cấp giá trị phù hợp với các dependencies đã được tracking. Vì thế một test nên kiểm tra **output**, và nếu thật sự cần kiểm tra lazy/memoization thì dùng bộ đếm chạy có kiểm soát:

~~~typescript
import {
  computed, signal
} from '@angular/core';

it('computed lazy và không bắt buộc chạy cho từng set liên tiếp', () => {
  const source = signal(0);
  const executions: number[] = [];
  const doubled = computed(() => {
    const current = source();
    executions.push(current);
    return current * 2;
  });

  source.set(1);
  source.set(2);
  source.set(3);

  expect(executions).toEqual([]);
  expect(doubled()).toBe(6);
  expect(executions).toEqual([3]);

  // Đọc lại không có dependency change:
  expect(doubled()).toBe(6);
  expect(executions).toEqual([3]);
});
~~~

### Tracking động theo nhánh điều kiện

~~~typescript
it('computed chỉ tracking branch được đọc ở lần tính gần nhất', () => {
  const enabled = signal(false);
  const data = signal('A');
  const runs: string[] = [];

  const label = computed(() => {
    if (!enabled()) {
      runs.push('disabled');
      return 'N/A';
    }
    const current = data();
    runs.push(current);
    return current;
  });

  expect(label()).toBe('N/A');
  data.set('B');
  expect(label()).toBe('N/A');
  expect(runs).toEqual(['disabled']);

  enabled.set(true);
  expect(label()).toBe('B');
  expect(runs).toEqual(['disabled', 'B']);

  data.set('C');
  expect(label()).toBe('C');
  expect(runs).toEqual(['disabled', 'B', 'C']);
});
~~~

Khi nhánh `enabled=false`, computed **không đọc `data()`**, nên thay `data` chưa phải lý do invalidation. Khi bật enabled, computed đọc `data()` và bắt đầu tracking. Đừng viết test luôn giả định mọi biến được khai báo trong thân computed đều là dependency; chỉ những Signals **được đọc trong lần chạy thực tế** mới được tracking.

## 10. Immutability: mutate một object không phải cách cập nhật Signal

Writable Signal mặc định dùng equality theo cách so sánh giá trị/tham chiếu (mặc định dựa trên `Object.is`). Khi state chứa array hoặc object, mutate tại chỗ có thể làm **nội dung object thực sự đổi nhưng dependency không được invalidated**:

~~~typescript
import { computed, signal } from '@angular/core';

const courses = signal<readonly Course[]>([
  { id: 'A', title: 'Angular' }
]);
const firstTitle = computed(() =>
  courses()[0]?.title ?? '(empty)'
);

expect(firstTitle()).toBe('Angular');

// PHẢN VÍ DỤ: bypass type readonly bằng cast chỉ để
// minh họa một mutation sai trong code legacy.
const raw = courses() as Course[];
raw[0] = { id: 'A', title: 'RxJS' };
courses.set(raw); // Cùng array reference!

// Không có bảo đảm computed được invalidated đúng.
// Đừng dùng kiểu mutation này trong ứng dụng.
~~~

Trong nhiều trường hợp computed đã cache `'Angular'` và `courses.set(raw)` với cùng reference không phát notification mới. Cũng không cần thử “chọc” vào state bằng `as any` trong production chỉ để ép rerender; giải pháp là **copy-on-write**.

~~~typescript
courses.update(current =>
  current.map(course =>
    course.id === 'A'
      ? { ...course, title: 'RxJS' }
      : course
  )
);

expect(firstTitle()).toBe('RxJS');
~~~

### Test reference mới và bản gốc không bị sửa

~~~typescript
it('update tạo snapshot bất biến, không sửa array cũ', () => {
  const source = signal<readonly Course[]>([A, B]);
  const before = source();
  const oldFirst = before[0];

  source.update(items => items.map(course =>
    course.id === 'A'
      ? { ...course, title: 'Angular mới' }
      : course
  ));

  const after = source();
  expect(after).not.toBe(before);
  expect(after[0]).not.toBe(oldFirst);
  expect(after[0].title).toBe('Angular mới');
  expect(before[0].title).toBe('Angular');
  expect(after[1]).toBe(before[1]); // Chia sẻ object không đổi.
});
~~~

Khi giữ cấu trúc bất biến, ta có thể dùng **structural sharing** để không clone mọi object; phần thay đổi có object/reference mới, phần không đổi được tái sử dụng. Nếu Course chứa nested mutable fields, hợp đồng immutable phải áp dụng ở cấp nested fields liên quan, không chỉ outer array.

### Freeze fixture để bắt mutation vô tình

~~~typescript
function freezeCourses(courses: readonly Course[]): readonly Course[] {
  for (const course of courses) {
    Object.freeze(course);
  }
  return Object.freeze([...courses]);
}

it('transition không mutate frozen input', () => {
  const original: CatalogueState = {
    ...ready,
    courses: freezeCourses(ready.courses)
  };
  const next = transitionCatalogue(original, {
    type: 'remove', id: 'A'
  });
  expect(next.courses).toEqual([B]);
  expect(original.courses).toEqual([A, B]);
});
~~~

`Object.freeze` là **shallow freeze**. Ở đây Course chỉ có string fields nên đủ cho fixture; một domain object nested phải freeze từng phần hoặc dùng helper deep-freeze **trong test**, có kiểm soát về Map/Date/cycles. Không deep-freeze toàn app trong production một cách máy móc.

## 11. Equality và custom comparator ảnh hưởng điều gì?

~~~typescript
import { signal } from '@angular/core';

const amount = signal(1);
amount.set(1); // Cùng giá trị.
amount.set(2); // Thay đổi.

const course = signal({ id: 'A', title: 'Angular' });
course.set({ id: 'A', title: 'Angular' });
// Object mới; mặc định reference khác, nên Signal thay đổi.
~~~

Angular cho phép truyền tùy chọn `equal` khi tạo Signal hoặc computed. Ví dụ:

~~~typescript
const selected = signal({ id: 'A', version: 1 }, {
  equal: (oldValue, nextValue) =>
    oldValue.id === nextValue.id
});
~~~

Khi dùng comparator trên, `selected.set({id:'A',version:2})` có thể bị xem là **không đổi** vì comparator chỉ so ID; Signal có thể tiếp tục giữ giá trị cũ. Đây không phải lỗi Angular: comparator đã khai báo `version` **không quan trọng**. Nếu version là freshness metadata nghiệp vụ, comparator này sai và có thể che dữ liệu mới.

### Test chứng minh comparator che update

~~~typescript
it('custom equality phải bao phủ field có ý nghĩa', () => {
  const selected = signal({ id: 'A', version: 1 }, {
    equal: (left, right) => left.id === right.id
  });

  selected.set({ id: 'A', version: 2 });
  expect(selected().version).toBe(1);
});
~~~

**Khuyến nghị:** trước khi dùng deep-equality/comparator tùy biến cho state object, định nghĩa **ngữ nghĩa “cùng state”**. Nếu comparator bỏ qua `error`, `status` hoặc `activeRequestId`, bạn có thể phá hợp đồng bất đồng bộ mà tất cả test giá trị “chính” vẫn pass.

## 12. Invariant không được phụ thuộc vào derived view không đáng tin

Trong Course Catalogue, nếu lưu cả `selectedId` và writable `selectedCourse`:

~~~typescript
// PHẢN VÍ DỤ:
const selectedId = signal<string | null>('A');
const selectedCourse = signal<Course | null>(A);

selectedId.set('B'); // Quên set selectedCourse = B.
~~~

Hai state có thể mâu thuẫn; test có thể kiểm tra `selectedId()===B` mà không nhận ra template đang hiển thị Course A. Cách tốt hơn:

~~~typescript
const selectedCourse = computed(() => {
  const id = selectedId();
  return courses().find(course => course.id === id) ?? null;
});
~~~

Nếu vẫn dùng nhiều Signals vì ownership khác nhau, ít nhất dùng computed cho derived state và một API owner xác thực các cập nhật. Không viết Effect để liên tục copy `selectedId` sang `selectedCourse` rồi hy vọng consistency sau scheduling.

## 13. Test negative cases: lỗi phải bị chặn ở đúng boundary

Một invariant checker tốt nên có test chứng minh nó **phát hiện state sai**, không chỉ test state đúng:

~~~typescript
// course-catalogue.invariants.spec.ts
it('bắt selectedId trỏ tới khóa đã bị xóa', () => {
  const invalid: CatalogueState = {
    courses: [B],
    selectedId: 'A',
    phase: 'ready',
    activeRequestId: null,
    error: null
  };

  expect(catalogueInvariantErrors(invalid))
    .toContain('selectedId không còn thuộc courses');
  expect(() => assertCatalogueInvariant(invalid))
    .toThrowError(/Invariant failed/);
});

it('bắt loading thiếu requestId', () => {
  const invalid: CatalogueState = {
    ...initialCatalogueState,
    phase: 'loading'
  };

  expect(catalogueInvariantErrors(invalid))
    .toContain('loading và activeRequestId không khớp');
});

it('bắt error phase nhưng message null', () => {
  const invalid: CatalogueState = {
    ...initialCatalogueState,
    phase: 'error',
    error: null
  };
  expect(catalogueInvariantErrors(invalid))
    .toContain('error/phase không khớp');
});

it('bắt Course ID trùng', () => {
  const invalid: CatalogueState = {
    ...ready,
    courses: [A, { id: 'A', title: 'NgRx' }]
  };
  expect(catalogueInvariantErrors(invalid))
    .toContain('courses chứa ID trùng');
});
~~~

Không gộp nhiều lỗi vào một fixture rồi chỉ assert một message mơ hồ, vì có thể test pass do **một lỗi khác**. Mỗi negative test ở trên cố ý vi phạm đúng một quy tắc chính để bảo đảm invariant checker thực sự bảo vệ điều mong muốn.

## 14. Test chuỗi cập nhật nhanh với bảng trường hợp

~~~typescript
interface TransitionCase {
  readonly name: string;
  readonly actions: readonly CatalogueAction[];
  readonly expectedPhase: CatalogueState['phase'];
  readonly expectedSelectedId: string | null;
  readonly expectedIds: readonly string[];
}

const cases: readonly TransitionCase[] = [
  {
    name: 'xóa item đang chọn',
    actions: [{ type: 'remove', id: 'A' }],
    expectedPhase: 'ready',
    expectedSelectedId: null,
    expectedIds: ['B']
  },
  {
    name: 'xóa item khác',
    actions: [{ type: 'remove', id: 'B' }],
    expectedPhase: 'ready',
    expectedSelectedId: 'A',
    expectedIds: ['A']
  },
  {
    name: 'start mới rồi response cũ',
    actions: [
      { type: 'startLoad', requestId: 'r2' },
      {
        type: 'loadSuccess', requestId: 'r1',
        courses: [C]
      },
      {
        type: 'loadSuccess', requestId: 'r2',
        courses: [A, C]
      }
    ],
    expectedPhase: 'ready',
    expectedSelectedId: 'A',
    expectedIds: ['A', 'C']
  },
  {
    name: 'response mới bỏ selected A',
    actions: [
      { type: 'startLoad', requestId: 'r2' },
      {
        type: 'loadSuccess', requestId: 'r2',
        courses: [B, C]
      }
    ],
    expectedPhase: 'ready',
    expectedSelectedId: null,
    expectedIds: ['B', 'C']
  }
];

for (const testCase of cases) {
  it(testCase.name, () => {
    let state: CatalogueState = ready;
    for (const action of testCase.actions) {
      state = transitionCatalogue(state, action);
      assertCatalogueInvariant(state);
    }

    expect(state.phase).toBe(testCase.expectedPhase);
    expect(state.selectedId).toBe(testCase.expectedSelectedId);
    expect(state.courses.map(course => course.id))
      .toEqual(testCase.expectedIds);
  });
}
~~~

**Lợi ích của table-driven tests:** nhiều chuỗi có đặc điểm khác nhau vẫn dùng cùng logic assert invariant. Khi thêm action `remove/reset/loadFailure`, có thể bổ sung row mà không cần copy hàng chục dòng setup.

## 15. State transition có thể bỏ action stale mà giữ nguyên reference

Một result HTTP cũ bị từ chối không nên tạo snapshot mới chỉ để báo “đã nhìn thấy result”. Nó nên trả lại **đúng state object hiện tại**, giúp tránh thay đổi không cần thiết ở Signals/computed:

~~~typescript
it('stale response không thay reference và không đổi state', () => {
  let state = transitionCatalogue(ready, {
    type: 'startLoad', requestId: 'r2'
  });

  const before = state;
  state = transitionCatalogue(state, {
    type: 'loadSuccess',
    requestId: 'r1', // Không còn active.
    courses: [C]
  });

  expect(state).toBe(before);
  expect(state.activeRequestId).toBe('r2');
  expect(state.phase).toBe('loading');
  expect(state.courses).toEqual([A, B]);
  assertCatalogueInvariant(state);
});
~~~

Trong `signal.update(previous => previous)`, equality mặc định không phát thay đổi mới. Đó là hành vi hữu ích cho action stale. Tuy nhiên invariant checker nên được dùng đúng ở transition function; không nên tùy ý tạo object copy mới cho mọi event chỉ để “trigger UI”.

## 16. Bắt duplicate terminal outcome của cùng request

Sau khi `loadSuccess(r1)`, state không còn `loading` và `activeRequestId` được reset null. Nếu một writer khác vô tình phát thêm `loadFailure(r1)`, nó **không được đảo lại** state success:

~~~typescript
it('một request không nhận hai terminal outcomes', () => {
  let state = transitionCatalogue(initialCatalogueState, {
    type: 'startLoad', requestId: 'r1'
  });

  state = transitionCatalogue(state, {
    type: 'loadSuccess',
    requestId: 'r1',
    courses: [A]
  });
  const successState = state;
  expect(state.phase).toBe('ready');

  state = transitionCatalogue(state, {
    type: 'loadFailure',
    requestId: 'r1',
    message: 'Lỗi giả đến sau success'
  });

  expect(state).toBe(successState);
  expect(state.phase).toBe('ready');
  expect(state.courses).toEqual([A]);
});
~~~

Đây là một chính sách **terminal once per attempt** cho GET đơn lẻ. Nếu domain dùng streaming partial data hoặc WebSocket updates, phải thiết kế action state machine khác; đừng áp một invariant của HTTP đơn-response lên một stream đa-response.

## 17. Angular OnPush: test state và DOM sau nhiều updates

Một Signal model có thể đúng ở unit test nhưng template lại đọc nhầm field hoặc giữ cached value khác. Angular `OnPush` theo dõi Signals được đọc trong template; khi Signal thay đổi, Angular đánh dấu view để kiểm tra trong lượt render thích hợp.

~~~typescript
// course-picker.component.ts
import {
  ChangeDetectionStrategy, Component
} from '@angular/core';
import {
  createCatalogueModel
} from './course-catalogue.model-signals';

@Component({
  selector: 'app-course-picker',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p data-testid="phase">
      {{ model.state().phase }}
    </p>
    <p data-testid="count">
      {{ model.courseCount() }}
    </p>
    <p data-testid="selected">
      {{ model.selectedCourse()?.title ?? '(none)' }}
    </p>
    <button type="button" (click)="removeSelected()">
      Bỏ khóa đang chọn
    </button>
  `
})
export class CoursePickerComponent {
  readonly model = createCatalogueModel();

  removeSelected(): void {
    const id = this.model.state().selectedId;
    if (id !== null) {
      this.model.dispatch({ type: 'remove', id });
    }
  }
}
~~~

### Test nhiều updates trước một lượt detectChanges

~~~typescript
// course-picker.component.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  CoursePickerComponent
} from './course-picker.component';

it('OnPush DOM hiện snapshot cuối của các updates liên tiếp', () => {
  TestBed.configureTestingModule({
    imports: [CoursePickerComponent]
  });

  const fixture = TestBed.createComponent(CoursePickerComponent);
  const model = fixture.componentInstance.model;
  const queryText = (selector: string) =>
    (fixture.nativeElement as HTMLElement)
      .querySelector(selector)?.textContent?.trim();

  fixture.detectChanges();
  expect(queryText('[data-testid="count"]')).toBe('0');

  model.dispatch({ type: 'startLoad', requestId: 'r1' });
  model.dispatch({
    type: 'loadSuccess',
    requestId: 'r1',
    courses: [A, B]
  });
  model.dispatch({ type: 'select', id: 'A' });
  model.dispatch({ type: 'remove', id: 'A' });

  // State Signals đã commit đồng bộ trước detectChanges.
  expect(model.courseCount()).toBe(1);
  expect(model.selectedCourse()).toBeNull();

  fixture.detectChanges();
  expect(queryText('[data-testid="phase"]')).toBe('ready');
  expect(queryText('[data-testid="count"]')).toBe('1');
  expect(queryText('[data-testid="selected"]')).toBe('(none)');

  fixture.destroy();
});
~~~

Kết luận của test là **DOM sau một lượt change detection** phản ánh snapshot hợp lệ mới nhất. Nó **không chứng minh** Angular đã render các trạng thái trung gian của từng action trước đó. Nếu yêu cầu là nhìn thấy từng bước/animation, cần một event/progress model riêng, không dùng số lượt `detectChanges` làm số lượng user intents.

### Test click thật thay vì gọi method trực tiếp

~~~typescript
it('click nút bỏ selection cũng giữ invariant', () => {
  TestBed.configureTestingModule({
    imports: [CoursePickerComponent]
  });
  const fixture = TestBed.createComponent(CoursePickerComponent);
  const model = fixture.componentInstance.model;

  model.dispatch({ type: 'startLoad', requestId: 'r1' });
  model.dispatch({
    type: 'loadSuccess',
    requestId: 'r1',
    courses: [A, B]
  });
  model.dispatch({ type: 'select', id: 'B' });
  fixture.detectChanges();

  const button = (
    fixture.nativeElement as HTMLElement
  ).querySelector('button')!;
  button.click();
  fixture.detectChanges();

  expect(model.state().courses).toEqual([A]);
  expect(model.state().selectedId).toBeNull();
  expect(model.selectedCourse()).toBeNull();
  assertCatalogueInvariant(model.state());

  fixture.destroy();
});
~~~

Trong test thực tế, `A`, `B` và `assertCatalogueInvariant` được import từ model/test fixtures phù hợp. Gọi `button.click()` kiểm tra được wiring `(click)` của template; gọi trực tiếp method chỉ kiểm tra logic component, không chứng minh nút bấm có được kết nối đúng.

## 18. Effect trong Angular: kiểm tra trạng thái đã ổn định

Một `effect` có thể đồng bộ hóa giá trị với một hệ thống ngoài Signals (ví dụ logger/UI integration). Nhưng `effect` không phải hook đồng bộ chạy ngay sau từng `set`.

~~~typescript
// effect-probe.component.ts
import {
  Component, ChangeDetectionStrategy,
  effect, signal
} from '@angular/core';

@Component({
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: '<output>{{ count() }}</output>'
})
export class EffectProbeComponent {
  readonly count = signal(0);
  readonly observed: number[] = [];

  constructor() {
    effect(() => {
      this.observed.push(this.count());
    });
  }
}
~~~

~~~typescript
// effect-probe.component.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  EffectProbeComponent
} from './effect-probe.component';

it('effect quan sát snapshot ổn định, không đòi 1 log mỗi set', async () => {
  TestBed.configureTestingModule({
    imports: [EffectProbeComponent]
  });

  const fixture = TestBed.createComponent(EffectProbeComponent);
  fixture.detectChanges();
  await fixture.whenStable();

  const component = fixture.componentInstance;
  component.count.set(1);
  component.count.set(2);
  component.count.set(3);

  // Synchronous read của Signal có giá trị 3 ngay.
  expect(component.count()).toBe(3);

  fixture.detectChanges();
  await fixture.whenStable();
  const observed = component.observed;

  expect(observed.length).toBeGreaterThan(0);
  expect(observed[observed.length - 1]).toBe(3);
  expect((
    fixture.nativeElement as HTMLElement
  ).querySelector('output')?.textContent).toBe('3');

  // KHÔNG assert:
  // expect(observed).toEqual([0, 1, 2, 3]);
  fixture.destroy();
});
~~~

Test xác nhận **giá trị cuối sau Angular ổn định**, không áp đặt một lịch cụ thể cho Effect. Ở các phiên bản Angular khác nhau, cách flush Effect trong test có thể thay đổi; nếu cần điều khiển sâu, dùng `TestBed` API scheduling của **phiên bản dự án**, không tạo `setTimeout(100)` để “chờ may mắn”.

### Đâu là chỗ kiểm thử mọi event?

Nếu nghiệp vụ cần audit từng action `select/remove/retry`, ghi action ngay tại **dispatch boundary**:

~~~typescript
const actions: CatalogueAction[] = [];
function dispatchWithAudit(action: CatalogueAction): void {
  actions.push(action); // Mỗi user intent đều được ghi.
  model.dispatch(action);
}
~~~

Đây là *event logging*, không phải derived Signal. Để có audit bảo mật/độ bền cao, cần backend log/event store theo domain; mảng trong bộ nhớ chỉ dùng minh họa và unit test.

## 19. linkedSignal: lựa chọn tự điều chỉnh khi nguồn thay đổi

`linkedSignal` của Angular hỗ trợ writable Signal có giá trị liên kết với một source và có thể tính lại khi source đổi. Với một UI cho phép chọn một Course trong danh sách, nó có thể giúp giữ selection hợp lệ:

~~~typescript
// linked-selection.example.ts
import {
  linkedSignal, signal
} from '@angular/core';

const courses = signal<readonly Course[]>([A, B]);
const selection = linkedSignal({
  source: courses,
  computation: (
    available,
    previous
  ): string | null => {
    const oldSelection = previous?.value ?? null;
    if (oldSelection !== null &&
        available.some(item => item.id === oldSelection)) {
      return oldSelection;
    }
    return available[0]?.id ?? null;
  }
});

expect(selection()).toBe('A');
selection.set('B');
expect(selection()).toBe('B');

courses.set([A]);
expect(selection()).toBe('A'); // B biến mất → fallback A.

courses.set([]);
expect(selection()).toBeNull();
~~~

**Policy:** bài này chọn fallback sang item đầu tiên nếu selection cũ bị xóa. Model `CatalogueState` ở các mục trước lại chọn **reset thành null**. Hai policy đều hợp lệ theo product; không áp test của policy này cho policy kia rồi kết luận Angular sai.

### Invariant test cho linkedSignal

~~~typescript
it('linked selection luôn thuộc danh sách sau source update', () => {
  const courses = signal<readonly Course[]>([A, B, C]);
  const selected = linkedSignal({
    source: courses,
    computation: (items, previous): string | null => {
      const previousId = previous?.value ?? null;
      return previousId &&
        items.some(course => course.id === previousId)
        ? previousId
        : items[0]?.id ?? null;
    }
  });

  selected.set('C');
  courses.set([A, B]);
  const selectedId = selected();

  expect(selectedId).toBe('A');
  expect(
    selectedId === null ||
    courses().some(course => course.id === selectedId)
  ).toBeTrue();
});
~~~

### Giới hạn khi kết hợp nhiều owner

Nếu source `courses` được đổi bởi một service còn `selectedId` được ghi bởi một service khác, `linkedSignal` chỉ bảo vệ selection theo những dependency mà bạn khai báo; nó không tự khóa HTTP races, không tự persist, cũng không biến hai network writes thành atomic commit.

## 20. Test invariant khi dùng FormControl và Signals

Trong một form Angular, người dùng có thể nhập text rỗng, chọn Course rồi reset form. Nếu model giữ `query` và `selectedId` tách rời, một UI rule có thể yêu cầu “đổi query thì selection không còn hợp lệ”. Hãy viết invariant thành state transition trước khi quyết định cách kết nối form.

~~~typescript
interface SearchSelectionState {
  readonly query: string;
  readonly selectedId: string | null;
}

function changeQuery(
  state: SearchSelectionState,
  query: string
): SearchSelectionState {
  const normalized = query.trim();
  if (normalized === state.query) return state;
  return {
    query: normalized,
    selectedId: null
  };
}
~~~

### Test ba lần nhập trước khi view cập nhật

~~~typescript
it('đổi query luôn reset selection trong cùng commit', () => {
  const state = signal<SearchSelectionState>({
    query: 'angular',
    selectedId: 'A'
  });

  for (const input of ['ang', 'angular s', 'rxjs']) {
    state.update(current => changeQuery(current, input));
    expect(state().selectedId).toBeNull();
  }
  expect(state().query).toBe('rxjs');
});
~~~

**Chú ý:** sau lần đổi query đầu, selected đã null. Test này khẳng định invariant không bị tái sinh bất ngờ ở các lượt sau; có thể bổ sung test reset/undo/selection mới để bao phủ các trường hợp phức tạp hơn. Nếu sản phẩm muốn giữ selection khi user chỉ sửa cách viết hoa/trắng của query, chính sách normalized equality phải được định nghĩa rõ.

## 21. HTTP và Signal: cần requestId tại điểm commit

Không chỉ nhiều cập nhật đồng bộ gây lỗi. Với request bất đồng bộ, A1 có thể trả về sau A2; hoặc user chuyển route A → B → A, khi đó chỉ so `courseId=A` không phân biệt được **A lần đầu** và **A lần sau**.

~~~text
t0  startLoad(r1) → GET danh sách lần 1
t1  startLoad(r2) → GET danh sách lần 2
t2  callback r1 trả về courses=[A] (stale)
t3  callback r2 trả về courses=[B,C] (current)
~~~

Model đã có guard:

~~~typescript
if (state.phase !== 'loading' ||
    state.activeRequestId !== action.requestId) {
  return state;
}
~~~

Điều này bảo vệ **điểm ghi**: r1 không được update khi r2 là request hiện hành, kể cả khi callback r1 đến từ Promise/SDK không hỗ trợ abort hoặc một writer khác ngoài `switchMap`.

### Test out-of-order responses bằng pure transitions

~~~typescript
it('A1 về muộn không được ghi đè request hiện hành', () => {
  let state: CatalogueState = ready;

  state = transitionCatalogue(state, {
    type: 'startLoad', requestId: 'r1'
  });
  state = transitionCatalogue(state, {
    type: 'startLoad', requestId: 'r2'
  });

  const beforeStale = state;
  state = transitionCatalogue(state, {
    type: 'loadSuccess',
    requestId: 'r1',
    courses: [C]
  });
  expect(state).toBe(beforeStale);
  expect(state.activeRequestId).toBe('r2');

  state = transitionCatalogue(state, {
    type: 'loadSuccess',
    requestId: 'r2',
    courses: [B, C]
  });
  expect(state.phase).toBe('ready');
  expect(state.courses).toEqual([B, C]);
  expect(state.selectedId).toBeNull();
  assertCatalogueInvariant(state);
});
~~~

### Trường hợp A → B → A

~~~text
A1: entity=A, requestId=r1
B : entity=B, requestId=r2
A2: entity=A, requestId=r3
~~~

Nếu chỉ guard `entityId===A`, response A1 có thể được chấp nhận nhầm khi UI đã quay về A2. `requestId`/generation giúp biết **lượt request** nào còn quyền ghi. Nếu dữ liệu có nhiều writer hoặc WebSocket, còn cần version/revision server khi canonical entity có thể thay đổi ở nơi khác.

## 22. HttpClient service: validate response trước khi patch state

Ví dụ API đọc danh sách Course:

~~~typescript
// catalogue-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { map, Observable } from 'rxjs';
import { Course } from './course-catalogue.model';

function isCourse(value: unknown): value is Course {
  if (typeof value !== 'object' || value === null) {
    return false;
  }
  const raw = value as Record<string, unknown>;
  return typeof raw['id'] === 'string' &&
    raw['id'].trim() !== '' &&
    typeof raw['title'] === 'string' &&
    raw['title'].trim() !== '';
}

function decodeCourses(raw: unknown): readonly Course[] {
  if (!Array.isArray(raw) || !raw.every(isCourse)) {
    throw new Error('Response phải là Course[] hợp lệ');
  }
  const parsed = raw as readonly Course[];
  const ids = parsed.map(course => course.id);
  if (new Set(ids).size !== ids.length) {
    throw new Error('Response chứa Course ID trùng');
  }
  return parsed.map(course => ({ ...course }));
}

@Injectable({ providedIn: 'root' })
export class CatalogueApi {
  private readonly http = inject(HttpClient);

  list(): Observable<readonly Course[]> {
    return this.http.get<unknown>('/api/courses').pipe(
      map(decodeCourses)
    );
  }
}
~~~

**HTTP 200 không tự bảo đảm schema.** Generic `http.get<Course[]>` chỉ hỗ trợ TypeScript tại compile time; nếu server trả `null`, object thiếu ID hay duplicate IDs, model sẽ bị hỏng nếu không validate. Ở đây decoder kiểm tra trước khi Effect/facade phát `loadSuccess`. Nếu API hợp đồng cho phép duplicate IDs nhưng view muốn dedupe, phải thiết kế canonicalization hoặc rule riêng, không âm thầm bỏ record trong test.

## 23. Facade: switchMap điều phối, transition bảo vệ invariant

Một facade component-scoped giữ Signal model và đưa các request IDs vào RxJS pipeline:

~~~typescript
// catalogue.facade.ts
import {
  DestroyRef, Injectable, inject
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, map, of, switchMap
} from 'rxjs';
import {
  createCatalogueModel
} from './course-catalogue.model-signals';
import { Course } from './course-catalogue.model';
import { CatalogueApi } from './catalogue-api.service';

type LoadOutcome =
  | {
      readonly kind: 'success';
      readonly requestId: string;
      readonly courses: readonly Course[];
    }
  | {
      readonly kind: 'failure';
      readonly requestId: string;
      readonly message: string;
    };

@Injectable()
export class CatalogueFacade {
  readonly model = createCatalogueModel();
  private readonly api = inject(CatalogueApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly requests$ = new Subject<string>();

  constructor() {
    this.requests$.pipe(
      switchMap(requestId =>
        this.api.list().pipe(
          map(courses => ({
            kind: 'success' as const,
            requestId,
            courses
          })),
          catchError(() => of({
            kind: 'failure' as const,
            requestId,
            message: 'Không tải được danh sách khóa học.'
          }))
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((result: LoadOutcome) => {
      this.model.dispatch(
        result.kind === 'success'
          ? {
              type: 'loadSuccess',
              requestId: result.requestId,
              courses: result.courses
            }
          : {
              type: 'loadFailure',
              requestId: result.requestId,
              message: result.message
            }
      );
    });
  }

  load(requestId: string): void {
    this.model.dispatch({ type: 'startLoad', requestId });
    this.requests$.next(requestId);
  }
}
~~~

`LoadOutcome` là discriminated union nội bộ của facade; đây không phải NgRx Action và không cần `createActionGroup` nếu feature chỉ có một owner local.

### Các bảo vệ hoạt động ở hai tầng

1. `switchMap` hủy **Observable HTTP trước** khi ID request mới tới trong cùng pipeline.
2. `takeUntilDestroyed` sau higher-order operator hủy **inner HTTP hiện hành** khi facade/component scope bị destroy.
3. `transitionCatalogue` vẫn kiểm tra `requestId` tại điểm commit nếu có callback bất thường hoặc writer khác.
4. `catchError` nằm **bên trong inner**, nên một lỗi HTTP không làm `requests$` chết; retry vẫn có thể gọi `load`.

**Giới hạn:** unsubscribe HTTP ở client không bảo đảm backend production ngừng xử lý. Ví dụ chỉ dùng GET, không coi hủy subscription là rollback của POST/PUT.

### Thành phần Angular sở hữu facade

~~~typescript
// catalogue-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { CatalogueFacade } from './catalogue.facade';

@Component({
  standalone: true,
  selector: 'app-catalogue-page',
  providers: [CatalogueFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @switch (facade.model.state().phase) {
      @case ('idle') {
        <p>Chưa tải dữ liệu.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải khóa học...</p>
      }
      @case ('ready') {
        <p>Khóa học: {{ facade.model.courseCount() }}</p>
        <p>
          Đang chọn:
          {{ facade.model.selectedCourse()?.title ?? '(none)' }}
        </p>
      }
      @case ('error') {
        <p role="alert">{{ facade.model.state().error }}</p>
      }
    }
    <button type="button" (click)="reload()">
      Tải lại
    </button>
  `
})
export class CataloguePageComponent {
  readonly facade = inject(CatalogueFacade);
  private sequence = 0;

  reload(): void {
    const requestId = 'page-request-' + String(++this.sequence);
    this.facade.load(requestId);
  }
}
~~~

`sequence` là ID theo **một page instance** của ví dụ. Với nhiều writers/instances cần correlation xuyên phạm vi rộng hơn, dùng service ID provider phù hợp; không giả định cùng local request ID tạo ở hai component instances là globally unique. Component-scoped facade giúp xác định chính xác owner của request và cleanup.

## 24. HttpTestingController: success, error, cancellation và destroy

~~~typescript
// catalogue-page.component.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  CataloguePageComponent
} from './catalogue-page.component';
import {
  assertCatalogueInvariant
} from './course-catalogue.invariants';

describe('CataloguePageComponent HTTP state', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CataloguePageComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('loading chỉ đổi thành ready sau khi flush response', () => {
    const fixture = TestBed.createComponent(
      CataloguePageComponent
    );
    fixture.detectChanges();
    const http = TestBed.inject(HttpTestingController);
    const facade = fixture.componentInstance.facade;

    fixture.componentInstance.reload();
    const pending = http.expectOne('/api/courses');
    expect(facade.model.state().phase).toBe('loading');
    expect(facade.model.state().activeRequestId)
      .toBe('page-request-1');

    pending.flush([
      { id: 'A', title: 'Angular' },
      { id: 'B', title: 'RxJS' }
    ]);

    expect(facade.model.state().phase).toBe('ready');
    expect(facade.model.state().activeRequestId).toBeNull();
    expect(facade.model.courseCount()).toBe(2);
    assertCatalogueInvariant(facade.model.state());

    fixture.detectChanges();
    expect((
      fixture.nativeElement as HTMLElement
    ).textContent).toContain('Khóa học: 2');
    fixture.destroy();
    http.verify();
  });

  it('A → B hủy request đầu và chỉ nhận response mới', () => {
    const fixture = TestBed.createComponent(
      CataloguePageComponent
    );
    fixture.detectChanges();
    const http = TestBed.inject(HttpTestingController);
    const facade = fixture.componentInstance.facade;

    fixture.componentInstance.reload();
    const first = http.expectOne('/api/courses');
    expect(facade.model.state().activeRequestId)
      .toBe('page-request-1');

    fixture.componentInstance.reload();
    expect(first.cancelled).toBeTrue();
    const second = http.expectOne('/api/courses');
    expect(facade.model.state().activeRequestId)
      .toBe('page-request-2');

    second.flush([{ id: 'B', title: 'RxJS' }]);
    expect(facade.model.state().phase).toBe('ready');
    expect(facade.model.state().courses.map(course => course.id))
      .toEqual(['B']);
    assertCatalogueInvariant(facade.model.state());

    fixture.destroy();
    http.verify({ ignoreCancelled: true });
  });

  it('503 chuyển error rồi retry vẫn có thể thành ready', () => {
    const fixture = TestBed.createComponent(
      CataloguePageComponent
    );
    fixture.detectChanges();
    const http = TestBed.inject(HttpTestingController);
    const facade = fixture.componentInstance.facade;

    fixture.componentInstance.reload();
    http.expectOne('/api/courses').flush(
      'Service Unavailable',
      { status: 503, statusText: 'Service Unavailable' }
    );
    expect(facade.model.state().phase).toBe('error');
    expect(facade.model.state().error).toContain('Không tải');
    expect(facade.model.state().activeRequestId).toBeNull();

    fixture.componentInstance.reload();
    expect(facade.model.state().phase).toBe('loading');
    expect(facade.model.state().error).toBeNull();
    http.expectOne('/api/courses').flush([]);

    expect(facade.model.state().phase).toBe('ready');
    expect(facade.model.courseCount()).toBe(0);
    assertCatalogueInvariant(facade.model.state());
    fixture.destroy();
    http.verify();
  });

  it('HTTP 200 sai schema không làm state ready giả', () => {
    const fixture = TestBed.createComponent(
      CataloguePageComponent
    );
    fixture.detectChanges();
    const http = TestBed.inject(HttpTestingController);
    const facade = fixture.componentInstance.facade;

    fixture.componentInstance.reload();
    http.expectOne('/api/courses').flush([
      { id: 'A', title: 'Angular' },
      { id: 'A', title: 'Một bản trùng' }
    ]);

    expect(facade.model.state().phase).toBe('error');
    expect(facade.model.state().courses).toEqual([]);
    assertCatalogueInvariant(facade.model.state());
    fixture.destroy();
    http.verify();
  });

  it('destroy component hủy request GET đang pending', () => {
    const fixture = TestBed.createComponent(
      CataloguePageComponent
    );
    fixture.detectChanges();
    const http = TestBed.inject(HttpTestingController);
    fixture.componentInstance.reload();
    const req = http.expectOne('/api/courses');

    fixture.destroy();
    expect(req.cancelled).toBeTrue();
    http.verify({ ignoreCancelled: true });
  });
});
~~~

**Phạm vi test:** `HttpTestingController` kiểm soát request/subscription của client. `req.cancelled` chỉ chứng minh Angular HTTP testing backend đã quan sát unsubscribe; không chứng minh server thật đã hủy công việc. Các test pure ở mục 21 kiểm tra stale writer dù client cancellation không khả dụng.

## 25. NgRx SignalStore: nhiều patchState calls khác một transition

Trong dự án dùng NgRx SignalStore, `withState` tạo state Signals và `patchState` cập nhật Store. Giống với model ở mục 5, điều quan trọng là các field có liên hệ invariant cần được tính thành **một patch nhất quán**, thay vì patch từng field rồi để lộ snapshot trung gian.

### Phản ví dụ nhiều patch độc lập

~~~typescript
// PHẢN VÍ DỤ với store có courses/selectedId:
patchState(store, { courses: [B] });
// Ở điểm này selectedId vẫn A nhưng A đã biến mất.
patchState(store, { selectedId: null });
~~~

Kết quả cuối có thể đúng, nhưng giữa hai lời gọi code đồng bộ vẫn có một điểm không hợp lệ.

### Một wrapper method dùng hàm chuyển trạng thái thuần

~~~typescript
// catalogue-signal.store.ts
import { computed } from '@angular/core';
import {
  patchState, signalStore, withComputed,
  withMethods, withState
} from '@ngrx/signals';
import {
  CatalogueState, initialCatalogueState
} from './course-catalogue.model';
import {
  CatalogueAction, transitionCatalogue
} from './course-catalogue.transition';

export const CatalogueSignalStore = signalStore(
  withState<CatalogueState>(initialCatalogueState),

  withComputed(({ courses, selectedId, phase }) => ({
    selectedCourse: computed(() =>
      courses().find(course => course.id === selectedId()) ?? null
    ),
    isLoading: computed(() => phase() === 'loading'),
    courseCount: computed(() => courses().length)
  })),

  withMethods(store => ({
    dispatch(action: CatalogueAction): void {
      // Snapshot thống nhất để đưa qua reducer thuần.
      const previous: CatalogueState = {
        courses: store.courses(),
        selectedId: store.selectedId(),
        phase: store.phase(),
        activeRequestId: store.activeRequestId(),
        error: store.error()
      };
      const next = transitionCatalogue(previous, action);

      // Một action invalid/stale không cần patch lại cùng snapshot.
      if (next === previous) return;

      // Một patchState chứa TẤT CẢ các field của snapshot.
      patchState(store, next);
    }
  }))
);
~~~

`patchState` của SignalStore cập nhật một state source nội bộ; một lời gọi với **một object đầy đủ** giúp duy trì snapshot invariant ở boundary method. `withComputed` chỉ derive values; đừng viết effect sao chép `selectedCourse` thành writable state khác.

### Test SignalStore qua TestBed

~~~typescript
// catalogue-signal.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { CatalogueSignalStore } from './catalogue-signal.store';

describe('CatalogueSignalStore transitions', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [CatalogueSignalStore]
    });
  });

  it('select → remove cập nhật danh sách và selection nhất quán', () => {
    const store = TestBed.inject(CatalogueSignalStore);
    store.dispatch({ type: 'startLoad', requestId: 'r1' });
    store.dispatch({
      type: 'loadSuccess',
      requestId: 'r1',
      courses: [A, B]
    });
    store.dispatch({ type: 'select', id: 'A' });
    expect(store.selectedCourse()?.id).toBe('A');

    store.dispatch({ type: 'remove', id: 'A' });
    expect(store.courses()).toEqual([B]);
    expect(store.selectedId()).toBeNull();
    expect(store.selectedCourse()).toBeNull();
    expect(store.courseCount()).toBe(1);
    expect(store.isLoading()).toBeFalse();
  });

  it('stale result không được đổi active state', () => {
    const store = TestBed.inject(CatalogueSignalStore);
    store.dispatch({ type: 'startLoad', requestId: 'r1' });
    store.dispatch({ type: 'startLoad', requestId: 'r2' });

    store.dispatch({
      type: 'loadSuccess',
      requestId: 'r1',
      courses: [A]
    });
    expect(store.phase()).toBe('loading');
    expect(store.activeRequestId()).toBe('r2');
    expect(store.courses()).toEqual([]);
  });
});
~~~

Các spec dùng `A`, `B` là fixtures đã định nghĩa trong bài; khi triển khai file spec thật, đặt fixtures trong chính spec hoặc import helper test. **Chỉ dựa vào `patchState` không tạo tự động validation**; hàm `transitionCatalogue` mới chịu trách nhiệm giữ invariant.

### Chọn một state owner

Không để cùng một Course Catalogue bị ghi **đồng thời** bởi local Signal model, SignalStore và Global NgRx Store mà không có arbitration. Nếu nhiều writer cùng ghi entity, cần source canonical hoặc revision/version authoritative; một invariant checker trên từng store không tự đồng bộ được ba nguồn.

## 26. Signal ↔ Observable: sự kiện có thể bị coalesce

Angular cung cấp `toObservable` và `toSignal` cho ranh giới Signals/RxJS. Chúng hữu ích, nhưng **không bảo đảm một Observable emission cho từng synchronous `signal.set`**.

### Signal dùng cho trạng thái hiện hành

~~~typescript
import { signal } from '@angular/core';

const query = signal('');
query.set('a');
query.set('an');
query.set('ang');

expect(query()).toBe('ang');
~~~

`query()` là giá trị **hiện hành**. Nếu một `toObservable(query)` được tạo bằng effect dưới cơ chế lập lịch Angular, nó có thể quan sát **giá trị đã ổn định** sau nhiều lần set; không nên giả định output là `['a','an','ang']` chỉ vì ba lệnh `set` đã xảy ra trước một lượt synchronization.

### Nếu cần giữ mọi sự kiện, tạo event stream ở nơi phát

~~~typescript
import { Subject } from 'rxjs';

const queryEvents$ = new Subject<string>();
const query = signal('');
const eventLog: string[] = [];

queryEvents$.subscribe(value => {
  eventLog.push(value);
  query.set(value);
});

queryEvents$.next('a');
queryEvents$.next('an');
queryEvents$.next('ang');

expect(eventLog).toEqual(['a', 'an', 'ang']);
expect(query()).toBe('ang');
~~~

`Subject.next` tạo **event emission** cho mỗi lời gọi nếu observer còn subscribe; Signal giữ **snapshot cuối cùng**. Trong production phải có lifecycle cleanup cho subscription dài hạn; snippet này thuần minh họa khác biệt giữa event history và current state.

### toSignal từ nguồn đồng bộ

~~~typescript
// to-signal.spec.ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { BehaviorSubject } from 'rxjs';

it('toSignal với requireSync từ BehaviorSubject nhận giá trị hiện tại', () => {
  TestBed.configureTestingModule({});
  const source$ = new BehaviorSubject(0);

  const current = TestBed.runInInjectionContext(() =>
    toSignal(source$, { requireSync: true })
  );
  expect(current()).toBe(0);

  source$.next(1);
  source$.next(2);
  source$.next(3);
  expect(current()).toBe(3);

  source$.complete();
});
~~~

`BehaviorSubject` phát giá trị hiện hành **ngay khi subscribe**, phù hợp với `requireSync:true`. Với HTTP/Subject chưa phát gì, dùng `requireSync:true` có thể ném lỗi vì chưa có emission đồng bộ; hãy chọn `initialValue`/nullable state hoặc xử lý nguồn theo contract. Đừng dùng Signal `current` như bằng chứng mỗi event đã được audit.

### Khi dùng toObservable trong Angular

~~~typescript
// Trong component/service có injection context:
import { toObservable } from '@angular/core/rxjs-interop';
const state$ = toObservable(store.courses);
~~~

`toObservable` tạo cầu nối bằng cơ chế reactive effect của Angular và chịu ảnh hưởng scheduling. Để test nghiệp vụ “từng action được xử lý một lần”, hãy kiểm thử **action source**; để test UI phản ánh state đúng, kiểm tra **Signal/DOM sau synchronization**; để test concurrency/timing RxJS, dùng `TestScheduler` hoặc `fakeAsync` cho pipeline thật. Đừng chọn sai tầng assertion.

## 27. Nhiều writes trong một tick không đồng nghĩa transaction server

Một chuỗi:

~~~typescript
model.dispatch({ type: 'select', id: 'A' });
model.dispatch({ type: 'remove', id: 'A' });
model.dispatch({ type: 'select', id: 'B' });
~~~

được áp dụng tuần tự và đồng bộ vào một state Signal, với invariant được giữ tại mỗi commit. Nhưng nếu một method trong chuỗi còn gọi POST cập nhật dữ liệu ở server, **không có đảm bảo atomic across network**. Backend cần transaction, idempotency và version conflict handling khi nghiệp vụ yêu cầu.

### Khác biệt giữa UI invariant và domain invariant

| Invariant | Ai bảo vệ thực sự? |
| --- | --- |
| `selectedId` trỏ tới Course còn trong view list | State owner của UI |
| `phase` khớp `activeRequestId` | Facade/SignalStore transition |
| Response A1 không ghi đè A2 | Request correlation ở điểm commit |
| Một học viên chỉ có một enrollment cùng kỳ | Backend unique constraint |
| Số chỗ đăng ký không vượt capacity | Server concurrency control |
| UI hiển thị latest snapshot sau detection | Angular template + state binding |

Test unit Signal có thể chứng minh ba invariant đầu; không được dùng kết quả ấy để kết luận transaction backend đảm bảo số ghế hay idempotency.

## 28. Ngăn Promise không abort được ghi vào store đã destroy

RxJS `switchMap` chỉ hủy inner Observable **nằm trong pipeline của nó**. Một SDK trả Promise không abort được vẫn có thể callback muộn. Với trường hợp ấy, cần generation guard và lifecycle owner:

~~~typescript
// promise-catalogue.store.ts — ví dụ thay thế
import {
  DestroyRef, Injectable, InjectionToken, inject, signal
} from '@angular/core';
import {
  CatalogueState, Course, initialCatalogueState
} from './course-catalogue.model';
import {
  transitionCatalogue
} from './course-catalogue.transition';

interface CourseSdk {
  readCourses(): Promise<readonly Course[]>;
}

// Adapter phải được provide bởi ứng dụng thật.
export const COURSE_SDK = new InjectionToken<CourseSdk>('COURSE_SDK');

@Injectable()
export class PromiseCatalogueStore {
  private readonly sdk = inject(COURSE_SDK);
  private readonly destroyRef = inject(DestroyRef);
  private readonly stateSource = signal<CatalogueState>(
    initialCatalogueState
  );
  readonly state = this.stateSource.asReadonly();
  private generation = 0;
  private alive = true;

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.alive = false;
      this.generation++;
    });
  }

  async load(): Promise<void> {
    const requestId = 'sdk-' + String(++this.generation);
    this.stateSource.update(state =>
      transitionCatalogue(state, {
        type: 'startLoad', requestId
      })
    );

    try {
      const courses = await this.sdk.readCourses();
      if (!this.alive ||
          requestId !== 'sdk-' + String(this.generation)) return;

      this.stateSource.update(state =>
        transitionCatalogue(state, {
          type: 'loadSuccess', requestId, courses
        })
      );
    } catch {
      if (!this.alive ||
          requestId !== 'sdk-' + String(this.generation)) return;

      this.stateSource.update(state =>
        transitionCatalogue(state, {
          type: 'loadFailure',
          requestId,
          message: 'SDK không trả được danh sách.'
        })
      );
    }
  }
}
~~~

**Điều được bảo đảm:** Promise cũ có thể vẫn hoàn thành nhưng không patch state nếu đã có generation mới hoặc store bị destroy. **Điều không được bảo đảm:** Promise/SDK thật đã ngừng chạy. Với service này, phải cung cấp `COURSE_SDK` và `PromiseCatalogueStore` trong injection context/DI; snippet không tự tạo SDK.

### Test deferred Promise: A1 trả sau A2

~~~typescript
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((ok, fail) => {
    resolve = ok;
    reject = fail;
  });
  return { promise, resolve, reject };
}

it('chỉ kết quả Promise mới nhất có quyền patch state', async () => {
  const first = deferred<readonly Course[]>();
  const second = deferred<readonly Course[]>();
  const queue = [first.promise, second.promise];

  TestBed.configureTestingModule({
    providers: [
      PromiseCatalogueStore,
      {
        provide: COURSE_SDK,
        useValue: {
          readCourses: () => queue.shift()!
        }
      }
    ]
  });

  const store = TestBed.inject(PromiseCatalogueStore);
  const task1 = store.load();
  const task2 = store.load();

  first.resolve([A]); // Callback A1 đến trước/hoặc sau tùy test.
  await task1;
  expect(store.state().phase).toBe('loading');
  expect(store.state().courses).toEqual([]);

  second.resolve([B, C]);
  await task2;
  expect(store.state().phase).toBe('ready');
  expect(store.state().courses).toEqual([B, C]);
  assertCatalogueInvariant(store.state());
});
~~~

Ví dụ dùng `first.resolve` trước `second.resolve` để khẳng định **request cũ không được phép ghi ngay cả khi nó settle trước request mới**. Có thể đảo thứ tự resolve trong test thứ hai để kiểm tra kết quả cũ đến **sau** success mới; trong cả hai tình huống invariant/freshness phải giữ.

## 29. Test Promise kết quả cũ đến *sau* success mới

Ở lần test trước, r1 settle khi r2 còn pending. Một lỗi khác là r2 đã success, sau đó callback r1 mới tới và ghi đè thành dữ liệu cũ.

~~~typescript
it('Promise A1 trả sau success A2 không được ghi đè', async () => {
  const first = deferred<readonly Course[]>();
  const second = deferred<readonly Course[]>();
  const queue = [first.promise, second.promise];

  TestBed.configureTestingModule({
    providers: [
      PromiseCatalogueStore,
      {
        provide: COURSE_SDK,
        useValue: {
          readCourses: () => queue.shift()!
        }
      }
    ]
  });

  const store = TestBed.inject(PromiseCatalogueStore);
  const pending1 = store.load();
  const pending2 = store.load();

  second.resolve([B, C]);
  await pending2;
  const accepted = store.state();
  expect(accepted.phase).toBe('ready');
  expect(accepted.courses).toEqual([B, C]);

  first.resolve([A]); // Đến SAU success mới.
  await pending1;
  expect(store.state()).toBe(accepted);
  expect(store.state().courses).toEqual([B, C]);
  assertCatalogueInvariant(store.state());
});
~~~

**Vì sao assert `toBe(accepted)`?** Writer stale không chỉ bị cấm thay nội dung; nó còn không nên tạo một snapshot mới không cần thiết. Guard `mine !== generation`/`requestId` phải chặn **trước `state.update`**.

## 30. Test khi destroy owner nhưng Promise còn đang chạy

Một promise được tạo từ SDK không có signal abort có thể settle sau khi component destroy. Trạng thái bên trong instance cũ không nên được patch sau thời điểm destroy.

~~~typescript
// promise-owner.component.spec.ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  PromiseCatalogueStore, COURSE_SDK
} from './promise-catalogue.store';

@Component({
  standalone: true,
  selector: 'app-promise-owner',
  providers: [PromiseCatalogueStore],
  template: ''
})
class PromiseOwnerComponent {
  readonly store = inject(PromiseCatalogueStore);
}

it('DestroyRef chặn callback Promise sau owner destroy', async () => {
  const delayed = deferred<readonly Course[]>();
  TestBed.configureTestingModule({
    imports: [PromiseOwnerComponent],
    providers: [{
      provide: COURSE_SDK,
      useValue: {
        readCourses: () => delayed.promise
      }
    }]
  });

  const fixture = TestBed.createComponent(PromiseOwnerComponent);
  const store = fixture.componentInstance.store;
  const task = store.load();
  const beforeDestroy = store.state();
  expect(beforeDestroy.phase).toBe('loading');

  fixture.destroy();
  delayed.resolve([A]);
  await task;

  expect(store.state()).toBe(beforeDestroy);
  expect(store.state().phase).toBe('loading');
  // Đây là snapshot CỦA INSTANCE ĐÃ DESTROY, không phải
  // UI đang còn hiển thị loading.
});
~~~

Test không kỳ vọng `Promise` bị abort: nó vẫn resolve bình thường. Điều được xác minh là **lifecycle guard ngăn thay đổi state sau destroy**. Đừng dùng `store.state().phase==='loading'` sau khi fixture đã destroy để kết luận người dùng còn thấy loading; view đã không tồn tại.

## 31. Chuỗi hành động có seed cố định: test invariant qua 500 bước

Một bug hiếm có thể chỉ xuất hiện khi người dùng xen kẽ chọn, xóa, refresh, lỗi và reset hàng chục lần. Có thể sinh một chuỗi **deterministic pseudo-random** rồi kiểm tra invariant sau mỗi step.

### Hàm sinh số giả ngẫu nhiên tái lập được

~~~typescript
function seededRandom(seed: number): () => number {
  let value = seed >>> 0;
  return () => {
    value = (
      Math.imul(value, 1664525) + 1013904223
    ) >>> 0;
    return value;
  };
}
~~~

Không dùng `Math.random()` không seed trong test hồi quy nếu lỗi cần được tái hiện. Với generator này, báo cáo `seed` và `step` đủ để dựng lại sequence giả lập.

### Generate actions với dữ liệu hợp lệ

~~~typescript
const datasets: ReadonlyArray<readonly Course[]> = [
  [],
  [A],
  [A, B],
  [B, C],
  [C]
];

function syntheticAction(
  code: number,
  step: number,
  state: CatalogueState
): CatalogueAction {
  switch (code % 7) {
    case 0:
      return {
        type: 'startLoad',
        requestId: 'load-' + step
      };
    case 1:
      return {
        type: 'loadSuccess',
        requestId: state.activeRequestId ?? 'stale',
        courses: datasets[step % datasets.length]
      };
    case 2:
      return {
        type: 'loadFailure',
        requestId: state.activeRequestId ?? 'stale',
        message: 'Lỗi giả lập'
      };
    case 3:
      return {
        type: 'select',
        id: ['A', 'B', 'C', 'MISSING'][step % 4]
      };
    case 4:
      return {
        type: 'remove',
        id: ['A', 'B', 'C'][step % 3]
      };
    case 5:
      return { type: 'reset' };
    default:
      return {
        type: 'loadSuccess',
        requestId: 'stale-other-request',
        courses: [C]
      };
  }
}
~~~

### Test invariant và không-mutate đầu vào sau mỗi step

~~~typescript
it('500 actions deterministically không phá invariant', () => {
  const nextRandom = seededRandom(0xC0FFEE);
  let state: CatalogueState = initialCatalogueState;

  for (let step = 0; step < 500; step++) {
    const action = syntheticAction(
      nextRandom(), step, state
    );
    const beforeJson = JSON.stringify(state);
    const previous = state;

    state = transitionCatalogue(state, action);

    expect(() => assertCatalogueInvariant(state))
      .withContext('step=' + step +
        ', action=' + JSON.stringify(action))
      .not.toThrow();
    expect(JSON.stringify(previous))
      .withContext('mutation at step=' + step)
      .toBe(beforeJson);
  }
});
~~~

**Test này chứng minh invariant với 500 bước được sinh**, không chứng minh mọi sequence trong một không gian vô hạn. Khi lỗi xảy ra, lưu **seed, step và phần actions gây lỗi** vào issue; cố rút gọn sequence để tạo một test hồi quy ngắn, dễ đọc. Không cần chạy test random này như benchmark liên tục trên mọi render.

### Thêm nhiều seed mà vẫn deterministic

~~~typescript
for (const seed of [1, 42, 2027, 0xC0FFEE]) {
  it('invariant seed=' + seed, () => {
    const random = seededRandom(seed);
    let state: CatalogueState = initialCatalogueState;
    for (let step = 0; step < 200; step++) {
      state = transitionCatalogue(
        state,
        syntheticAction(random(), step, state)
      );
      assertCatalogueInvariant(state);
    }
  });
}
~~~

Các seed phải được định nghĩa cố định trong source; nếu dùng một test framework property-based thực thụ, hãy khai báo arbitrary generators, shrinking và seed replay theo tài liệu của framework phiên bản đang dùng.

## 32. Invariant test không thay thế oracle nghiệp vụ

Hãy tưởng tượng một reducer **luôn reset selection thành null** sau mọi action. Invariant `selectedId null hoặc thuộc courses` sẽ luôn đúng, nhưng người dùng chọn B rồi vẫn không thể giữ selection B — đó là bug nghiệp vụ.

Vì vậy cần test thêm **postcondition cụ thể**:

~~~typescript
it('chọn B hợp lệ phải giữ B, không chỉ giữ invariant', () => {
  const state = transitionCatalogue(ready, {
    type: 'select',
    id: 'B'
  });
  assertCatalogueInvariant(state);
  expect(state.selectedId).toBe('B');
  expect(state.courses).toEqual([A, B]);
});
~~~

### Một mô hình tham chiếu tối giản cho select/remove

~~~typescript
type SelectionOracle = {
  ids: readonly string[];
  selected: string | null;
};

function referenceApply(
  oracle: SelectionOracle,
  action: Extract<
    CatalogueAction,
    { type: 'select' | 'remove' }
  >
): SelectionOracle {
  if (action.type === 'select') {
    return {
      ...oracle,
      selected: action.id === null ||
        oracle.ids.includes(action.id)
        ? action.id
        : oracle.selected
    };
  }
  const ids = oracle.ids.filter(id => id !== action.id);
  return {
    ids,
    selected: oracle.selected === action.id
      ? null
      : oracle.selected
  };
}
~~~

Mô hình tham chiếu cố ý nhỏ, độc lập khỏi `transitionCatalogue` và không có HTTP. Khi kiểm tra nhiều sequences của `select/remove`, so cả `selected` và `ids` với model này; như vậy một lỗi “vẫn giữ invariant nhưng xử lý sai ý định” cũng có thể bị phát hiện.

## 33. Test selector và state mutation sau nhiều bước

Đừng chỉ assert rằng hàm `selectedCourse` trả cùng ID; title mới của một Course khi list refresh cũng phải được reflected nếu ID giữ nguyên:

~~~typescript
it('refresh cùng ID cập nhật title nhưng giữ selection', () => {
  const model = createCatalogueModel(ready);
  expect(model.selectedCourse()?.title).toBe('Angular');

  model.dispatch({ type: 'startLoad', requestId: 'r2' });
  model.dispatch({
    type: 'loadSuccess',
    requestId: 'r2',
    courses: [
      { id: 'A', title: 'Angular đã cập nhật' },
      B
    ]
  });

  expect(model.state().selectedId).toBe('A');
  expect(model.selectedCourse()?.title)
    .toBe('Angular đã cập nhật');
  expect(model.courseCount()).toBe(2);
  assertCatalogueInvariant(model.state());
});
~~~

Nếu custom `equal` chỉ xét ID của state hoặc Course và bỏ qua title, computed/view có thể không được invalidated dù response mới hợp lệ. Test title mới sẽ phát hiện lỗi đó.

## 34. Nếu người dùng thay đổi selection trong lúc refresh?

Một câu hỏi thường bị bỏ qua: Khi HTTP đang tải, user có thể chọn một Course khác trong **danh sách cũ** hay không? Trong model của bài, có: phase loading chỉ nói API đang refresh, còn `courses` cũ vẫn tồn tại.

~~~typescript
it('selection mới trong khi loading được giữ nếu vẫn tồn tại', () => {
  let state: CatalogueState = ready;

  state = transitionCatalogue(state, {
    type: 'startLoad', requestId: 'r2'
  });
  state = transitionCatalogue(state, {
    type: 'select', id: 'B'
  });

  expect(state.phase).toBe('loading');
  expect(state.selectedId).toBe('B');

  state = transitionCatalogue(state, {
    type: 'loadSuccess',
    requestId: 'r2',
    courses: [B, C]
  });

  expect(state.phase).toBe('ready');
  expect(state.selectedId).toBe('B');
  assertCatalogueInvariant(state);
});
~~~

Nếu response mới **không còn B**, transition reset `selectedId=null`. Đây là policy của bài. Sản phẩm khác có thể disable selection trong lúc refresh hoặc dùng server-authoritative selection; test phải phản ánh policy đã chọn, không dựa trên kỳ vọng ngầm.

## 35. Reset trong lúc loading: state đúng chưa đủ, còn phải hiểu cleanup

~~~typescript
it('reset vô hiệu hóa response cũ của request đang chạy', () => {
  let state = transitionCatalogue(ready, {
    type: 'startLoad', requestId: 'r1'
  });
  expect(state.phase).toBe('loading');

  state = transitionCatalogue(state, { type: 'reset' });
  expect(state).toEqual(initialCatalogueState);

  const afterReset = state;
  state = transitionCatalogue(state, {
    type: 'loadSuccess',
    requestId: 'r1',
    courses: [A]
  });

  expect(state).toBe(afterReset);
  assertCatalogueInvariant(state);
});
~~~

Điều test này chứng minh là **reducer/transition guard** bỏ kết quả cũ. Nó **không chứng minh HTTP request thực đã bị abort**: để tiết kiệm tài nguyên, facade/Effect có thể cần phát cancellation hoặc destroy owner. Nếu subscription đã bị hủy nhưng backend vẫn đang xử lý, domain POST/PUT còn cần chính sách idempotency/reconciliation.

### Nếu reset xảy ra sau success?

Sau `loadSuccess`, state `ready` và requestId null. Một reset mới phải xóa courses/selection/error theo policy, nhưng không nên tự gây thêm API request:

~~~typescript
it('reset sau ready trả đúng trạng thái khởi tạo', () => {
  const model = createCatalogueModel(ready);
  model.dispatch({ type: 'reset' });

  expect(model.state()).toEqual(initialCatalogueState);
  expect(model.courseCount()).toBe(0);
  expect(model.selectedCourse()).toBeNull();
  expect(model.isLoading()).toBeFalse();
});
~~~

## 36. Error recovery: không để message cũ xuất hiện trong lần retry mới

~~~typescript
it('fail r1 → retry r2 → success r2 không còn error r1', () => {
  let state = transitionCatalogue(
    initialCatalogueState,
    { type: 'startLoad', requestId: 'r1' }
  );
  state = transitionCatalogue(state, {
    type: 'loadFailure',
    requestId: 'r1',
    message: 'HTTP 503'
  });

  expect(state.phase).toBe('error');
  expect(state.error).toBe('HTTP 503');
  expect(state.activeRequestId).toBeNull();

  state = transitionCatalogue(state, {
    type: 'startLoad', requestId: 'r2'
  });
  expect(state.phase).toBe('loading');
  expect(state.error).toBeNull();
  expect(state.activeRequestId).toBe('r2');

  // Lỗi muộn r1 đến sau retry: phải bị bỏ qua.
  const pendingR2 = state;
  state = transitionCatalogue(state, {
    type: 'loadFailure',
    requestId: 'r1',
    message: 'HTTP 500 muộn'
  });
  expect(state).toBe(pendingR2);

  state = transitionCatalogue(state, {
    type: 'loadSuccess',
    requestId: 'r2',
    courses: []
  });
  expect(state.phase).toBe('ready');
  expect(state.error).toBeNull();
  expect(state.courses).toEqual([]);
  assertCatalogueInvariant(state);
});
~~~

Lỗi cũ là **thông tin thuộc request r1**, không được gắn lên request r2. `ready + []` là trạng thái hợp lệ “đã tải và không có Course”, khác `idle` (chưa tải) và `error` (không tải được).

### Lỗi API validation có thể xảy ra sau HTTP 200

Nếu API trả hai Course có cùng ID, decoder ném lỗi. Facade chuyển thành `loadFailure` thuộc request hiện hành và model vào `phase='error'`, không giữ `ready` với danh sách sai.

Không nên đổi toàn bộ lỗi schema thành “danh sách rỗng” để test pass: đó là che một vi phạm hợp đồng dữ liệu. Chỉ dùng fallback `[]` nếu domain thật sự định nghĩa nguồn hoàn tất rỗng là “không có Course”.

## 37. Các góc biên nên kiểm thử riêng

| Tình huống | Expected invariant | Postcondition cần thêm |
| --- | --- | --- |
| `loadSuccess([])` | Ready với 0 items hợp lệ | `selectedId=null` |
| `select(null)` | Selection không mồ côi | Courses không bị xóa |
| `select('MISSING')` | Không chọn ID sai | State không thay reference |
| `remove('MISSING')` | Vẫn hợp lệ | State không thay reference |
| Xóa item đang chọn | Selection reset trong cùng commit | Items khác được giữ |
| Xóa item khác | Selection cũ còn hợp lệ | ID đang chọn được giữ |
| Refresh cùng Course ID, title khác | Selection còn thuộc list | Computed title phản ánh dữ liệu mới |
| Refresh không chứa selected ID | Selection reset | Count cập nhật đúng |
| Hai Course cùng ID | Dữ liệu không hợp lệ | Decoder/transition báo lỗi |
| Course title rỗng | Dữ liệu không hợp lệ theo ví dụ | Không commit success |
| Start request r1 rồi r2 | `activeRequestId=r2` | Result r1 bị bỏ |
| Success r1 rồi Failure r1 | Không nhận terminal thứ hai | Trạng thái vẫn ready |
| Failure r1 rồi retry r2 | Loading r2 không chứa lỗi r1 | Retry có thể thành success |
| Reset khi đang loading | Idle, requestId null | Kết quả r1 cũ không được chấp nhận |
| Promise settle sau destroy | Không patch instance đã destroy | Không giả vờ abort Promise |
| Object cùng reference bị mutate | Có thể không invalidation | Test phải phát hiện anti-pattern |
| Signal custom comparator bỏ qua version | Dễ che dữ liệu mới | Test version thay đổi |

**Đừng viết một test dài duy nhất cho cả bảng.** Chia test theo policy/đường biên, rồi dùng một checker chung để assert invariant. Test thuần chuyển trạng thái giúp chạy nhanh; component/HTTP test bao phủ integration cần thiết.

## 38. Test status combinations không hợp lệ

Một nguồn dữ liệu bên ngoài có thể vô tình cung cấp các cặp field sai:

~~~text
phase='loading', activeRequestId=null
phase='ready', activeRequestId='r1'
phase='error', error=null
phase='ready', error='HTTP 500'
selectedId='A', courses=[B]
~~~

Thay vì chỉ assert một biến:

~~~typescript
expect(model.state().phase).toBe('ready');
~~~

hãy dùng:

~~~typescript
const snapshot = model.state();
expect(snapshot.phase).toBe('ready');
expect(snapshot.activeRequestId).toBeNull();
expect(snapshot.error).toBeNull();
assertCatalogueInvariant(snapshot);
~~~

### Derived status không nên tự mâu thuẫn

~~~typescript
const isLoading = computed(
  () => model.state().phase === 'loading'
);
const hasError = computed(
  () => model.state().phase === 'error'
);
~~~

Với một union `phase` duy nhất, chúng không thể đồng thời true. Nếu thay bằng hai writable booleans riêng, test phải kiểm tra không thể xảy ra `isLoading=true && hasError=true` — một trường hợp rất dễ xuất hiện khi error được set nhưng quên reset loading.

## 39. Test effect teardown và cleanup không trộn với business invariant

Angular Effect được tạo trong injection context có owner; khi owner bị destroy, Effect được cleanup theo lifecycle. Nếu một Effect theo dõi `state` để ghi analytics, có thể test rằng **sau destroy không còn side effect**, nhưng không nên dựa vào analytics Effect để bảo vệ state invariant.

~~~typescript
// Mẫu trách nhiệm đúng:
model.dispatch(action);  // Pure transition giữ invariant.

// Effect có thể đọc model.state() để đồng bộ analytics
// hoặc hệ thống ngoài Signals, nhưng không phải nơi
// vá selectedId sau khi courses đã bị set sai.
~~~

Nếu write logic phụ thuộc Effect chạy “ngay sau state update”, test có thể pass ở một scheduler và fail ở scheduler khác. Đưa invariant vào **transition/update boundary**; Effect chỉ làm side effects mà nếu trễ một lượt render thì không phá dữ liệu canonical.

## 40. Nếu cần audit chính xác mỗi event, ghi action riêng

Signals giữ **giá trị hiện tại**, còn lịch sử những thay đổi là một loại dữ liệu khác:

~~~typescript
interface RecordedAction {
  readonly ordinal: number;
  readonly action: CatalogueAction;
}

function withRecording(
  model: ReturnType<typeof createCatalogueModel>
) {
  const events: RecordedAction[] = [];

  return {
    events,
    dispatch(action: CatalogueAction): void {
      events.push({
        ordinal: events.length + 1,
        action
      });
      model.dispatch(action);
    }
  };
}
~~~

### Test mọi intent xuất hiện đúng một lần

~~~typescript
it('ghi nhận ba intents dù DOM chỉ render state cuối', () => {
  const model = createCatalogueModel(ready);
  const recorder = withRecording(model);

  recorder.dispatch({ type: 'select', id: 'B' });
  recorder.dispatch({ type: 'remove', id: 'B' });
  recorder.dispatch({ type: 'select', id: 'A' });

  expect(recorder.events.map(record => record.ordinal))
    .toEqual([1, 2, 3]);
  expect(recorder.events.map(record => record.action.type))
    .toEqual(['select', 'remove', 'select']);
  expect(model.state().selectedId).toBe('A');
});
~~~

**Giới hạn:** mảng `events` này lưu trong RAM của một instance, không phải audit log toàn hệ thống; không chống mất dữ liệu khi reload/crash, không cung cấp replay xuyên phiên hoặc chống chỉnh sửa. Khi dùng NgRx global Store, DevTools/action streams có thể giúp chẩn đoán; khi cần kiểm toán nghiệp vụ, hãy có backend event log/timestamp/identity theo yêu cầu bảo mật.

## 41. Trường hợp nhiều concurrent owners

Một instance Course Catalogue dùng chung cho nhiều tab nội bộ có thể nhận actions từ hai component:

~~~text
Panel A: select(A)
Panel B: refresh courses=[B,C]
Panel A: select(A) từ click cũ
~~~

Nếu owner là **một global shared selection**, việc refresh làm mất A thì `select(A)` bị bỏ theo rule. Nếu mỗi panel có selection độc lập, mô hình `selectedId` toàn cục lại **sai về phạm vi state**:

~~~typescript
interface MultiPanelState {
  readonly courses: readonly Course[];
  readonly selectedByPanel: Readonly<Record<string, string | null>>;
}
~~~

Invariant lúc này:

~~~text
Với mọi panelId:
  selectedByPanel[panelId] === null
  HOẶC ID ấy phải tồn tại trong courses.
~~~

Refresh phải dọn **mọi selection đã mồ côi**, không chỉ selectedId của panel cuối cùng. Test property-based nên sinh ngẫu nhiên panelId cùng các thao tác select/remove/refresh. Đây là ví dụ vì sao invariant phải được viết từ **nghiệp vụ và ownership**, không cố ép mọi feature vào một state shape.

## 42. Không dùng clock hoặc sleep để “sửa” test Signals

Nếu test thất bại vì DOM chưa cập nhật, câu hỏi trước tiên không phải “tăng `setTimeout` lên 200 ms?” mà là:

1. `Signal.set/update` đã commit đồng bộ chưa?
2. `computed()` có đọc đúng dependencies không?
3. Template `OnPush` có đọc Signal đúng chỗ không?
4. Đã chạy `fixture.detectChanges()` hoặc chờ `whenStable()` theo Angular test API chưa?
5. Nếu có Observable/Promise, đã `flush`/resolve request đúng chưa?
6. Có một writer stale ghi sau test assertion không?

### Bảng chọn công cụ

| Mục tiêu | Công cụ phù hợp |
| --- | --- |
| Pure transition và invariant | Jasmine + TypeScript trực tiếp |
| Synchronous `signal.set/update` và `computed` | Unit test đọc Signals |
| Component `OnPush`/template | `TestBed`, `fixture.detectChanges`, `whenStable` |
| Angular Effect scheduling | `TestBed` synchronization API đúng phiên bản |
| RxJS `switchMap`/debounce/timer | `TestScheduler` hoặc `fakeAsync/tick` tùy tầng |
| HttpClient request và cancellation | `HttpTestingController` |
| Promise SDK không abort | Deferred Promise + generation + DestroyRef |
| NgRx SignalStore methods | `TestBed.inject(Store)` và assert Signals |
| Backend giao dịch dữ liệu | Integration test database/API |

**Không đưa Signal `set` vào marble diagram trực tiếp** nếu bài toán chỉ là cập nhật đồng bộ; marble dành cho Observable emissions. Khi thử cầu nối `toObservable`, phải tính đến cơ chế stabilization/effect scheduling và dùng assertions đúng tầng.

## 43. Model-based test: một oracle độc lập cho select/remove

Invariant checker bảo đảm **state hợp lệ**, còn oracle kiểm tra **state đúng với quy tắc nghiệp vụ**. Với một tập hành động con nhỏ, có thể viết reference model độc lập:

~~~typescript
it('select/remove khớp reference model sau từng bước', () => {
  let state: CatalogueState = ready;
  let expected: SelectionOracle = {
    ids: ['A', 'B'],
    selected: 'A'
  };

  const operations: Array<
    Extract<CatalogueAction, { type: 'select' | 'remove' }>
  > = [
    { type: 'select', id: 'B' },
    { type: 'remove', id: 'A' },
    { type: 'select', id: 'A' },  // ID đã bị xóa.
    { type: 'remove', id: 'B' },
    { type: 'select', id: null }
  ];

  for (const [index, action] of operations.entries()) {
    state = transitionCatalogue(state, action);
    expected = referenceApply(expected, action);

    expect(state.courses.map(course => course.id))
      .withContext('step ' + index + ', ids')
      .toEqual(expected.ids);
    expect(state.selectedId)
      .withContext('step ' + index + ', selection')
      .toBe(expected.selected);
    assertCatalogueInvariant(state);
  }
});
~~~

Giá trị của oracle là cách viết **khác với implementation chính**: source truth của bài tập chỉ chứa IDs và selection. Nếu test gọi lại cùng `transitionCatalogue` để tính cả expected và actual, nó có nguy cơ “tự chứng minh đúng” ngay cả khi cả hai phía cùng dùng logic sai.

## 44. Test transition ném lỗi phải không commit state nửa chừng

Nếu một response sai schema xuất hiện, cần bảo đảm state source **không nhận một snapshot lỗi trước khi decoder báo exception**:

~~~typescript
it('loadSuccess duplicate IDs bị từ chối trước Signal commit', () => {
  const model = createCatalogueModel();
  model.dispatch({
    type: 'startLoad', requestId: 'r1'
  });

  const before = model.state();
  expect(() => model.dispatch({
    type: 'loadSuccess',
    requestId: 'r1',
    courses: [
      { id: 'A', title: 'Angular' },
      { id: 'A', title: 'Trùng ID' }
    ]
  })).toThrowError(/không hợp lệ/);

  expect(model.state()).toBe(before);
  expect(model.state().phase).toBe('loading');
  assertCatalogueInvariant(model.state());
});
~~~

Trong model thuần, `state.update(callback)` chỉ commit sau khi callback trả về một state hợp lệ; callback ném exception thì write không thành công. Một facade thật cần **bắt lỗi tại boundary** và phát `loadFailure` hợp lệ; test above chỉ chứng minh **không commit nửa chừng**. Không để một HTTP decoder error chưa được bắt làm crash UI rồi treo loading.

## 45. Các lỗi thường gặp khi kiểm thử nhiều cập nhật Signals

| Lỗi | Hậu quả | Cách kiểm tra/sửa |
| --- | --- | --- |
| Chỉ assert state cuối sau 10 actions | Bỏ qua snapshot trung gian sai | Assert invariant sau **mỗi** transition |
| Hai writable Signals có ràng buộc liên quan | Synchronous read giữa hai set thấy state bất hợp lệ | Gom vào một state snapshot/update |
| `selectedCourse` là writable copy của `selectedId`/`courses` | Hai nguồn sự thật mâu thuẫn | Derive bằng `computed` |
| Dùng Angular Effect để vá invariant sau set | Chạy trễ, có thể coalesce changes | Đưa logic vào pure transition |
| Assert effect gọi đúng 3 lần cho 3 set đồng bộ | Phụ thuộc scheduler | Assert trạng thái ổn định, audit tại event boundary |
| Mutate array rồi `signal.set(sameArray)` | Không invalidation đúng | Immutable copy-on-write |
| Custom equal chỉ so ID, bỏ version/title | Dữ liệu mới bị coi là cũ | Test các field có nghĩa trong comparator |
| Chỉ so count | Selection có thể trỏ ID bị xóa | Reusable invariant checker |
| Invalid action tự tạo state lỗi | UI mồ côi/phase sai | Reject/no-op hoặc domain error rõ |
| Trả object mới khi stale result | Trigger computed/render thừa | Giữ reference cũ khi không có thay đổi |
| Chỉ so entity ID khi A → B → A | Kết quả A1 bị nhận như A2 | Guard requestId/generation |
| Chỉ rely `switchMap` cho Promise SDK riêng | Callback cũ vẫn ghi | Writer-level guard và DestroyRef |
| Reset state nhưng quên hủy pending HTTP | Network vẫn chạy | Test owner teardown/cancel riêng |
| `patchState` từng field rời rạc | Trung gian không giữ invariant | Tính next snapshot và patch một lần |
| `toObservable(signal)` được coi là event log | Bỏ các updates trung gian do scheduling | Subject/Actions cho mỗi intent |
| OnPush test chỉ đọc component field | Không phát hiện template wiring sai | DOM assertions sau `detectChanges` |
| Đặt `setTimeout` để chờ template | Test flaky/chậm | `fixture.whenStable`/testing utilities |
| Test random dùng seed không công bố | Khó tái hiện CI failure | Lưu seed + step + shrink |
| Invariant checker chỉ test state hợp lệ | Checker có thể không bắt được lỗi | Negative tests cố ý vi phạm |
| Chỉ test invariant, không test postcondition | Reducer “reset mọi thứ” vẫn hợp lệ | Oracle/property/business assertions |
| Cho UI invariant thay server unique constraint | Duplicate domain records | Integration test backend |

### Trạng thái nhất quán không có nghĩa giao diện phải render mọi bước

Giả sử:

~~~typescript
model.dispatch({ type: 'select', id: 'A' });
model.dispatch({ type: 'select', id: 'B' });
model.dispatch({ type: 'select', id: 'A' });
~~~

UI sau change detection có thể chỉ cần hiển thị A. Điều cần đúng là **mỗi commit đã hợp lệ**, và nếu nghiệp vụ cần ghi nhận mọi user intent thì event log có đủ ba events. Không tạo test flaky bằng việc kỳ vọng template phải xuất hiện A, B, A trong ba renders cho ba synchronous writes.

## 46. Bài tập thực hành: kiểm tra một màn hình bị stale selection

### Bối cảnh và dữ liệu

Một trang Angular `OnPush` dùng SignalStore/Signals để hiển thị khóa học. Dữ liệu ban đầu:

~~~typescript
const initialForExercise: CatalogueState = {
  courses: [
    { id: 'A', title: 'Angular Signals' },
    { id: 'B', title: 'RxJS Basics' }
  ],
  selectedId: 'A',
  phase: 'ready',
  activeRequestId: null,
  error: null
};
~~~

Sản phẩm có quy tắc:

1. `selectedId` luôn null hoặc tồn tại trong `courses`.
2. Khi refresh, có thể giữ danh sách cũ, nhưng phase phải là loading kèm request ID.
3. Nếu Course đang chọn biến mất khỏi response mới, reset selection về null.
4. Không chấp nhận result của một request cũ sau khi request mới bắt đầu.
5. Một request không nhận hai terminal outcomes.
6. Sau lỗi mạng, retry phải xóa thông báo lỗi cũ.

### Timeline thao tác

~~~text
0. Initial: [A, B], selected=A, phase=ready.
1. User select(B).
2. startLoad(r1).
3. startLoad(r2) trước khi r1 hoàn tất.
4. loadSuccess(r1, [C]) đến muộn.
5. loadFailure(r2, "HTTP 503").
6. startLoad(r3) do user bấm Retry.
7. loadSuccess(r3, [A, C]).
8. User select(C).
9. User remove(C).
10. loadFailure(r3, "Lỗi giả sau success").
11. User reset.
~~~

### Phần A — Vẽ bảng state

Điền các cột:

~~~text
step | action | courses IDs | selectedId | phase
     | activeRequestId | error | action accepted?
~~~

Kiểm tra invariant **sau từng bước**, không chỉ sau step 11.

### Phần B — Chỉ ra ba bug trong implementation

Đoạn code cố tình sai:

~~~typescript
// PHẢN VÍ DỤ: nhiều writable Signals với invariant liên quan.
const courses = signal<readonly Course[]>([A, B]);
const selectedId = signal<string | null>('A');
const loading = signal(false);
const error = signal<string | null>(null);

function applyResponse(items: readonly Course[]) {
  courses.set(items);
  loading.set(false);
  if (!items.some(item => item.id === selectedId())) {
    selectedId.set(null);
  }
}

function beginLoad() {
  loading.set(true);
  // Quên xóa error cũ và không gắn requestId.
}
~~~

Hãy nêu ít nhất ba vấn đề độc lập: trạng thái trung gian sai, dữ liệu đến muộn, error cũ không reset, loading không có correlation, hoặc thiếu error/loading policy rõ ràng.

### Phần C — Viết implementation

1. Định nghĩa `CatalogueState` theo union `idle/loading/ready/error`.
2. Viết `assertCatalogueInvariant` trả message rõ cho selected ID, duplicate Course IDs, phase/request và error.
3. Viết `transitionCatalogue(state,action)` thuần, không mutate.
4. Bọc trong `signal<CatalogueState>` và chỉ expose `asReadonly`.
5. Derive `selectedCourse`, `courseCount`, `isLoading` bằng `computed`.
6. Nếu dùng NgRx SignalStore, gọi **một `patchState` cho mỗi transition** có thay đổi.
7. Với HTTP, dùng `switchMap`/lifecycle cleanup và giữ request ID guard tại commit.

### Phần D — Viết test

- **Pure state:** assert invariant sau từng action của timeline 0–11.
- **Reference identity:** stale r1 sau r2 phải trả đúng state object hiện hành.
- **Terminal outcome:** error r3 sau success r3 không được đổi `ready` thành `error`.
- **Angular OnPush:** sau remove C, template hiển thị `selected=(none)`.
- **HTTP:** giả lập hai request; request cũ bị `cancelled` phía client khi r2 bắt đầu.
- **SDK Promise:** result cũ đến sau result mới, không patch; destroy chặn callback.
- **Input error:** response chứa duplicate Course IDs bị từ chối, state không nhận half-commit.
- **Model-based:** kiểm tra một chuỗi select/remove bằng oracle độc lập.
- **Randomized deterministic:** chạy 500 bước, log seed/step nếu fail.

### Phần E — Tư duy về lịch chạy

Với ba cập nhật:

~~~typescript
const counter = signal(0);
const double = computed(() => counter() * 2);
counter.set(1);
counter.set(2);
counter.set(3);
~~~

Trả lời:

1. `counter()` và `double()` trả gì nếu được đọc ngay sau ba set?
2. `computed` có bắt buộc được tính ba lần trong thời gian ấy không?
3. Một `effect` quan sát `counter` có được bảo đảm callback ba lần với 1, 2, 3 không?
4. Nếu cần ghi mọi increment, nên kiểm tra ở đâu?
5. Khi template `OnPush` render sau một change detection, nó cần hiển thị giá trị gì?

## 47. Đáp án tự đối chiếu

### Bảng expected state

Ở bảng sau, dấu “—” nghĩa là null; cột “Accepted?” cho biết action có cập nhật state hay bị guard bỏ qua.

| Step | Action | Courses | Selected | Phase | Active request | Error | Accepted? |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 0 | Initial | A, B | A | ready | — | — | — |
| 1 | select B | A, B | B | ready | — | — | Có |
| 2 | start r1 | A, B | B | loading | r1 | — | Có |
| 3 | start r2 | A, B | B | loading | r2 | — | Có |
| 4 | success r1 (stale) | A, B | B | loading | r2 | — | **Không** |
| 5 | failure r2 | A, B | B | error | — | HTTP 503 | Có |
| 6 | start r3 | A, B | B | loading | r3 | — | Có |
| 7 | success r3 ([A,C]) | A, C | — | ready | — | — | Có |
| 8 | select C | A, C | C | ready | — | — | Có |
| 9 | remove C | A | — | ready | — | — | Có |
| 10 | failure r3 (late) | A | — | ready | — | — | **Không** |
| 11 | reset | (empty) | — | idle | — | — | Có |

### Các invariant cần giữ tại mốc đặc biệt

- **Step 4:** r1 không còn active, không được thay `courses` bằng [C], dù response hợp lệ về schema.
- **Step 5:** phase error đi với message HTTP 503; request ID phải null.
- **Step 6:** retry tạo r3 và xóa message 503 trước HTTP response; không được vừa loading vừa giữ error theo invariant đã định.
- **Step 7:** B biến mất khỏi [A,C] nên selected phải null **trong cùng transition**.
- **Step 9:** xóa C cũng phải xóa selected=C, danh sách chỉ còn A.
- **Step 10:** một result terminal muộn cho r3 bị từ chối sau khi r3 đã success.

### Đáp án cho ba set liên tiếp

`counter()=3` và `double()=6` khi đọc sau các cập nhật. `computed` không bắt buộc tính 1/2/3 nếu chưa được đọc, có thể tính trực tiếp theo giá trị cuối. `effect` phụ thuộc scheduler nên không được bảo đảm một callback cho từng `set`; nếu cần audit từng increment, ghi action/event khi thao tác xảy ra. Template `OnPush` sau change detection nên hiển thị state hiện hành 3 hoặc 6 tùy binding.

### Đáp án cho implementation phản ví dụ

Vấn đề gồm: tách writable fields có quan hệ khiến `courses` đổi trước khi `selectedId` được sửa; không có request correlation nên response r1 có thể ghi sau r2; `beginLoad` không reset lỗi cũ; `loading` không đi cùng một request ID; không có distinct states idle/ready/error; không validate response duplicate IDs; và không có cleanup cho request còn chạy.

**Sửa đúng:** dùng transition thuần để tính toàn bộ snapshot, commit một lần bằng `state.update` hoặc một `patchState`, thêm request ID/guard và test invariant sau **mỗi** action; đừng chỉ thêm một Effect để vá selectedId sau khi dữ liệu đã đổi.

## 48. Checklist kiểm thử nhiều cập nhật liên tiếp

1. **Invariant:** đã nêu rõ những quan hệ phải đúng giữa các field chưa?
2. **Owner:** các field phụ thuộc nhau có cùng một owner hay bị ghi từ nhiều nơi?
3. **Atomic snapshot:** một user action có tạo một snapshot hợp lệ trong một `set/update/patchState` không?
4. **Pure transition:** logic chuyển trạng thái đã được tách khỏi DOM/HTTP để test trực tiếp chưa?
5. **Intermediate states:** test invariant sau mỗi action, không chỉ sau action cuối?
6. **Postcondition:** test selection/count/title và yêu cầu nghiệp vụ, không chỉ invariant chung?
7. **Negative states:** checker có test cố ý đưa state sai vào để chứng minh nó bắt lỗi?
8. **Input validation:** Course IDs trùng, title sai, payload HTTP không đúng schema có bị từ chối?
9. **Immutability:** array/object cũ không bị mutate, reference mới cho field được sửa?
10. **Equality:** custom comparator có tính đến version/status/error và freshness không?
11. **Computed:** derived Signals có đọc đúng dependencies, không có writable copy mâu thuẫn?
12. **Dynamic dependencies:** có test branch được/không được đọc trong computed không?
13. **Effect:** có tránh kỳ vọng effect chạy đồng bộ một lần cho mỗi `set` không?
14. **OnPush:** DOM đã được assert sau `detectChanges/whenStable` đúng vòng đời?
15. **Correlation:** request ID có phân biệt A1, B và A2 khi entity ID có thể lặp lại?
16. **Stale results:** response cũ có trả nguyên snapshot/reference hiện hành không?
17. **Terminal policy:** một HTTP attempt đã success/error có bị cấm nhận outcome thứ hai?
18. **Retry:** lỗi cũ có được reset trước khi bắt đầu request mới?
19. **Cancellation:** `switchMap` và `takeUntilDestroyed` có dọn HTTP đúng phạm vi không?
20. **Promise SDK:** callback đến sau generation mới/destroy có bị chặn tại điểm ghi?
21. **Signals ↔ RxJS:** có phân biệt snapshot current state với event stream mỗi user intent?
22. **SignalStore:** nhiều field invariant có được patch trong một object duy nhất?
23. **Long sequences:** có test table-driven, seeded random và model-based độc lập?
24. **Failure diagnostics:** test fail có in step/seed/action để tái hiện dễ dàng?
25. **Backend boundary:** test Signal có tránh khẳng định sai về transaction/rollback server?

## 49. Tài liệu đối chiếu

- [Angular — Signals](https://angular.dev/guide/signals): writable Signals, `computed`, dependency tracking, equality và Effect.
- [Angular — LinkedSignal](https://angular.dev/guide/signals/linked-signal): writable state phụ thuộc source và giữ lựa chọn khi source thay đổi.
- [Angular — Testing](https://angular.dev/guide/testing): cấu hình `TestBed`, fixture và change detection.
- [Angular — Component Testing](https://angular.dev/guide/testing/components-basics): xác minh DOM/interaction của component.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable`, `takeUntilDestroyed` và lifecycle.
- [Angular — HTTP Testing](https://angular.dev/guide/http/testing): `provideHttpClientTesting`, `HttpTestingController`, `flush` và `cancelled`.
- [Angular — HttpClient](https://angular.dev/guide/http/making-requests): cold HTTP Observables, response và error handling.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `withComputed`, `withMethods`, `patchState`.
- [NgRx — RxJS Integration](https://ngrx.io/guide/signals/rxjs-integration): `rxMethod` và reactive input lifecycle.
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers): pure state transitions và immutable updates khi dùng Global Store.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy inner đang chạy khi input mới tới.
- [Jasmine — Matchers](https://jasmine.github.io/api/edge/matchers.html): `toBe`, `toEqual`, `toThrowError` và thông báo test failures.

## Tổng kết

**Kiểm thử nhiều cập nhật liên tiếp và invariant trạng thái** đòi hỏi nhìn xa hơn giá trị cuối của một Signal. `signal.set/update` commit đồng bộ; `computed` tính theo dependencies khi được đọc, còn `effect` và Angular rendering tuân theo lịch synchronization nên có thể không quan sát từng update trung gian. Vì vậy, hãy **định nghĩa invariant tại state owner**, áp mỗi hành động bằng một **pure transition** tạo snapshot hợp lệ, rồi kiểm tra invariant **sau từng bước**. Derive state qua `computed` thay vì lưu writable bản sao, giữ immutability/reference semantics, và test rõ policy khi danh sách thay đổi khiến selection cũ không còn hợp lệ. Với HTTP hoặc Promise SDK, kết hợp cancellation đúng vòng đời với `requestId`/generation guard tại **điểm ghi** để chặn kết quả stale; không suy cancellation client là rollback backend. Dùng Jasmine tests, `TestBed`/`OnPush` DOM tests, `HttpTestingController`, deterministic seeded sequences và oracle độc lập để chứng minh cả **state luôn hợp lệ** lẫn **hành vi đúng theo nghiệp vụ**.
