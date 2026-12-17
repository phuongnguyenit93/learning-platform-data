# Kiểm thử projector, dữ liệu đầu vào và tính ổn định đầu ra

Một màn hình quản lý đơn hàng Angular hiển thị những đơn phù hợp với **workspace**, trạng thái thanh toán và ô tìm kiếm. Dữ liệu nguồn được chuẩn hóa trong NgRx Store, còn template đọc danh sách đã lọc qua selector. Khi người dùng mở một hộp thoại không liên quan, danh sách không nên tính lại vô cớ. Khi người dùng đổi bộ lọc, danh sách phải thay đổi đúng. Khi reducer cập nhật giá tiền của một đơn theo cách bất biến, selector phải nhận ra thay đổi; nếu code lén mutate entity tại chỗ, memoization có thể giữ một kết quả cũ.

Bài toán này có **ba câu hỏi kiểm thử khác nhau**:

1. **Projector có đúng không?** Với cùng các đầu vào, nó lọc, sắp xếp và tính toán đúng, không mutate dữ liệu chứ?
2. **Các input selector chọn đúng dữ liệu không?** Selector tổng hợp có thực sự nhận danh sách, trạng thái, query và workspace từ state hay đang dùng nhầm field?
3. **Kết quả có ổn định không?** Khi các đầu vào *theo tham chiếu* không đổi, selector memoized có trả lại cùng kết quả và tránh chạy lại phép biến đổi tốn kém không?

Bài thuộc chương **Selector** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong Angular, NgRx selectors kết nối state với Signals và RxJS để tạo giao diện phản ứng; kiểm thử tốt giúp giữ mô hình trạng thái đồng bộ/bất đồng bộ nhất quán mà không rò phép tính vào component, không làm tăng render và không chấp nhận dữ liệu sai scope.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **input selector**, **projector**, **memoized selector** và **consumer**.
2. Test `selector.projector(...)` độc lập, biết phải truyền **đầu ra của từng input selector theo đúng thứ tự**.
3. Kiểm tra selector gọi với **root state thật** để phát hiện sai đường dẫn hoặc sai thứ tự input.
4. Phân biệt `toEqual` và `toBe` khi kiểm tra giá trị, tham chiếu và sự ổn định.
5. Tạo test chứng minh projector không mutate array/entity đầu vào.
6. Chứng minh memoization bỏ qua tính toán lại khi dependency references không đổi, dù root state object thay đổi.
7. Biết tại sao một object/array mới nhưng có nội dung bằng cũ **vẫn có thể làm projector chạy lại**.
8. Kiểm tra selectors tham số và factory selectors, tránh tạo selector mới trong template hoặc ở mỗi lần đọc.
9. Dùng Jasmine spy để đo **số lần projector thực sự chạy** thay vì chỉ đếm emission của Observable.
10. Kiểm tra empty, missing entity, filter kết hợp, data key và workspace scope.
11. So sánh kết quả projector với `Store.select`, `Store.selectSignal` và `computed` trong Angular.
12. Thiết kế bộ kiểm thử chịu được refactor reducer/entity adapter mà vẫn giữ public view model đúng.

## 2. Vị trí của selector trong luồng Angular phản ứng

```mermaid
flowchart LR
    A[NgRx Actions/Effects] --> B[Reducer]
    B --> C[Root/Feature State]
    C --> D[Input selectors]
    D --> E[Projector]
    E --> F[Memoized selector]
    F --> G[Store.select / Store.selectSignal]
    G --> H[Angular template / facade]
```

Selector không phải một Effect thu nhỏ. Nó **đọc và suy diễn dữ liệu**:

- **Không** phát HTTP.
- **Không** dispatch action.
- **Không** mutate state.
- **Không** dựa vào đồng hồ hiện tại hay biến ngẫu nhiên để suy ra cùng một state.
- **Không** giữ thêm state writable của riêng nó.

Với một `createSelector`, NgRx kết hợp input selectors và một **projector** (hàm biến đổi kết quả từ các input). Việc **memoize** quyết định lúc nào có thể tái sử dụng kết quả cũ dựa trên các đầu vào mà selector nhìn thấy.

| Thành phần | Nhận dữ liệu | Trả dữ liệu | Kiểm thử trọng tâm |
| --- | --- | --- | --- |
| Input selector | Root/feature state | Slice hoặc giá trị nguồn | Đúng đường dẫn và scope |
| Projector | Kết quả của input selectors | Giá trị dẫn xuất | Logic thuần, không mutate |
| Memoized selector | State + chuỗi input selectors | Kết quả được cache | Reference stability, tránh chạy lại |
| `Store.select(selector)` | Store emissions | `Observable` đầu ra | Emission và subscription behavior |
| `Store.selectSignal(selector)` | Store và Angular reactive tracking | `Signal` chỉ đọc | Tích hợp component/view, state hiện tại |

**Điểm dễ nhầm:** `selector.projector(...)` là một đường kiểm thử riêng để gọi phép tính, **không phải phép kiểm chứng memoization của selector đầy đủ**. Nếu projector tạo mảng mới mỗi lần, hai lần gọi trực tiếp projector có thể trả **hai tham chiếu khác nhau**, nhưng selector đầy đủ có thể vẫn trả **cùng một tham chiếu** khi input references không đổi.

## 3. Ngữ cảnh dữ liệu: đơn hàng theo workspace

Ta dùng một feature có entity collection đã chuẩn hóa, bộ lọc và một nhánh UI khác chỉ phục vụ thử tính độc lập.

### 3.1. Kiểu dữ liệu

```ts
export type OrderStatus = 'draft' | 'paid' | 'cancelled';
export type StatusFilter = OrderStatus | 'all';

export type Order = Readonly<{
  id: string;
  label: string;
  status: OrderStatus;
  amountCents: number;
  workspaceId: string;
}>;

export type OrdersState = Readonly<{
  ids: readonly string[];
  entities: Readonly<Record<string, Order>>;
  statusFilter: StatusFilter;
  searchText: string;
  workspaceId: string;
}>;

export type RootState = Readonly<{
  orders: OrdersState;
  ui: Readonly<{
    dialogOpen: boolean;
    theme: 'light' | 'dark';
  }>;
}>;
```

Đơn vị `amountCents` là số nguyên đơn vị nhỏ, không phải một số float được format thành tiền. Trong hệ thống nhiều currency, domain cần trường currency và quy tắc tổng hợp riêng; ở bài này giả định cùng một đơn vị tiền để tập trung vào selectors.

### 3.2. Dữ kiện cố định cho các test

```ts
export const A: Order = {
  id: 'O-A',
  label: 'Bàn A',
  status: 'paid',
  amountCents: 120_000,
  workspaceId: 'W1',
};

export const B: Order = {
  id: 'O-B',
  label: 'Bàn B',
  status: 'draft',
  amountCents: 200_000,
  workspaceId: 'W1',
};

export const C: Order = {
  id: 'O-C',
  label: 'Đèn C',
  status: 'paid',
  amountCents: 80_000,
  workspaceId: 'W2',
};

export const D: Order = {
  id: 'O-D',
  label: 'Đèn D',
  status: 'cancelled',
  amountCents: 60_000,
  workspaceId: 'W1',
};

export function makeRootState(): RootState {
  return {
    orders: {
      ids: ['O-B', 'O-A', 'O-C', 'O-D'],
      entities: {
        'O-A': A,
        'O-B': B,
        'O-C': C,
        'O-D': D,
      },
      statusFilter: 'all',
      searchText: 'bàn',
      workspaceId: 'W1',
    },
    ui: {
      dialogOpen: false,
      theme: 'light',
    },
  };
}
```

Với dữ kiện này:

- Tìm `'bàn'`, trạng thái `'all'`, workspace `W1` → **O-A, O-B** sau sắp xếp.
- Lọc thêm `'paid'` → **O-A**.
- Workspace `W2` với tìm `'bàn'` → **không có đơn**.
- Tổng tiền các đơn đang hiển thị với filter `'paid'` tại W1 → **120.000 cents**.
- Bản ghi `O-C` ở W2 không bao giờ được lọt vào danh sách hiển thị của W1 chỉ vì nó có cùng trạng thái thanh toán.

**Giả định:** Danh sách IDs không chứa ID trùng. Nếu reducer/adapter có thể nhận ID trùng, invariant unique IDs cần được kiểm thử ngay ở tầng tạo state; selector không được âm thầm dùng duplicate như thể đó là hai đơn khác nhau.

## 4. Xây selectors theo từng phép biến đổi có trách nhiệm

### 4.1. Input selectors: nhỏ, ổn định, không tạo object thừa

```ts
import { createSelector } from '@ngrx/store';

export const selectOrdersState = (root: RootState) =>
  root.orders;

export const selectOrderIds = createSelector(
  selectOrdersState,
  state => state.ids,
);

export const selectOrderEntities = createSelector(
  selectOrdersState,
  state => state.entities,
);

export const selectStatusFilter = createSelector(
  selectOrdersState,
  state => state.statusFilter,
);

export const selectSearchText = createSelector(
  selectOrdersState,
  state => state.searchText,
);

export const selectWorkspaceId = createSelector(
  selectOrdersState,
  state => state.workspaceId,
);
```

Selector đầu vào không trả một `{ids, entities, filter}` object mới ở mỗi lần chạy khi không có lý do. Trả đúng trường giúp các selector downstream phụ thuộc chính xác vào thứ họ cần.

### 4.2. Selector tạo danh sách có thứ tự từ normalized entities

```ts
export const selectOrderedOrders = createSelector(
  selectOrderIds,
  selectOrderEntities,
  (ids, entities): readonly Order[] =>
    ids
      .map(id => entities[id])
      .filter((order): order is Order => order !== undefined),
);
```

Projector nhận **hai tham số**, tương ứng với hai output của `selectOrderIds` và `selectOrderEntities`. Nó không nhận root state. Nếu một ID đang thiếu trong dictionary (state hydrate chưa đầy đủ hoặc dữ liệu bị xóa), ví dụ này bỏ ID không có record thay vì throw. Với domain đòi bảo toàn quan hệ, có thể chọn fail-fast ở development và test invariant khác; chính sách phải được xác định rõ.

### 4.3. Chuẩn hóa query trước khi lọc

```ts
export function normalizeSearch(value: string): string {
  return value.trim().toLowerCase();
}

export const selectNormalizedSearch = createSelector(
  selectSearchText,
  normalizeSearch,
);
```

`' BÀN '` và `'bàn'` cho cùng chuỗi chuẩn hóa với cách viết Unicode phổ biến, nhưng đây chỉ là **lowercase + trim**, không phải tìm kiếm bỏ dấu hay full-text search. Nếu sản phẩm cần Unicode normalization/diacritic folding, cần định nghĩa chính sách riêng và kiểm thử cho input đặc biệt.

Việc đặt normalize thành một input selector tạo **giá trị string primitive ổn định**. Khi `searchText` đổi từ `'bàn'` sang `' bàn '`, `selectNormalizedSearch` có thể chạy lại nhưng downstream vẫn nhận chuỗi `'bàn'` giống nhau, từ đó có thể tránh lọc và sort lại.

### 4.4. Selector lọc và sắp xếp danh sách

```ts
export const selectVisibleOrders = createSelector(
  selectOrderedOrders,
  selectStatusFilter,
  selectNormalizedSearch,
  selectWorkspaceId,
  (
    orders,
    status,
    query,
    workspaceId,
  ): readonly Order[] => {
    const visible = orders.filter(order =>
      order.workspaceId === workspaceId &&
      (status === 'all' || order.status === status) &&
      order.label.toLowerCase().includes(query),
    );

    // Sort trên mảng mới do filter tạo, không mutate orders.
    return visible.sort((a, b) => {
      const labelOrder = a.label.localeCompare(b.label, 'vi');
      return labelOrder !== 0
        ? labelOrder
        : a.id.localeCompare(b.id);
    });
  },
);
```

Ở đây `Array.prototype.filter` trả **mảng mới**. `sort` mutate chính mảng mới đó, không mutate input `orders` hay mảng `ids` của Store. Nếu thay bằng `orders.sort(...)` sẽ mutate dữ liệu thuộc upstream selector và có thể phá memoization hoặc runtime immutability checks.

Thêm tie-breaker theo ID để thứ tự xác định khi hai label bằng nhau. Các test bên dưới kiểm tra IDs và tính ổn định tương đối; không cố suy tất cả quy tắc so sánh Unicode từ một locale không được kiểm soát trong môi trường CI.

### 4.5. Selector tổng hợp số tiền

```ts
export const selectVisibleTotalCents = createSelector(
  selectVisibleOrders,
  orders => orders.reduce(
    (sum, order) => sum + order.amountCents,
    0,
  ),
);
```

Tổng được tính từ danh sách **đang hiển thị**, không phải toàn bộ entities. Thay filter sẽ thay tổng. Giá trị trả về là `number` primitive; sự ổn định tham chiếu chỉ có ý nghĩa cho output là object/array. Với tổng số nguyên quá lớn, cần cách biểu diễn tiền và số học phù hợp của domain.

### 4.6. Selector chọn đơn hiện hành và view model

```ts
export type OrdersListVm = Readonly<{
  items: readonly Order[];
  totalCents: number;
  count: number;
  query: string;
  workspaceId: string;
}>;

export const selectOrdersListVm = createSelector(
  selectVisibleOrders,
  selectVisibleTotalCents,
  selectNormalizedSearch,
  selectWorkspaceId,
  (items, totalCents, query, workspaceId): OrdersListVm => ({
    items,
    totalCents,
    count: items.length,
    query,
    workspaceId,
  }),
);
```

View model dùng các selectors đã được memoize. Nếu mọi input references/giá trị vẫn giống nhau, `selectOrdersListVm` có thể trả lại **cùng object** thay vì tạo object ở mọi lần Store phát state không liên quan.

Trong app thật, nên cân nhắc contract giữa feature và consumer: có thể public `OrdersListVm` nhưng giữ `selectOrderEntities`/`selectVisibleOrders` ở private. UI không nên biết cấu trúc normalization nếu nó chỉ cần items/total/loading.

## 5. Bốn lớp kiểm thử cần tách đúng

| Lớp | Gọi gì? | Phát hiện lỗi nào? | Không chứng minh điều gì? |
| --- | --- | --- | --- |
| **Projector unit** | `selectVisibleOrders.projector(...)` | Sai filter/sort, mutate input, sai xử lý rỗng | Không chứng minh memoization hoặc đường input selectors |
| **Input selector test** | `selectStatusFilter(root)` | Đọc sai state key/slice | Không tự xác nhận logic filter cuối |
| **Selector integration** | `selectVisibleOrders(root)` | Wiring input → projector, kết quả, memoized refs | Không đảm bảo HTTP hoặc Angular DOM |
| **Store/Angular integration** | `Store.select`/`selectSignal` và component | Wiring provider/Store, giá trị consumer nhận | Không thay test thuật toán projector hoặc Effect |

Đừng dùng một phép assert `expect(result).toEqual([...])` duy nhất rồi tuyên bố đã kiểm tra **đầu vào, tính thuần, memoization và render**. Mỗi thuộc tính có bằng chứng khác nhau.

## 6. Kiểm thử projector trực tiếp, đúng chữ ký đầu vào

Trong Jasmine, gọi projector qua thuộc tính `.projector` trên kết quả `createSelector`. Lời gọi này dùng **đầu ra của các input selectors**, theo thứ tự lúc khai báo.

### 6.1. Happy path: lọc theo workspace, status và từ khóa

```ts
describe('selectVisibleOrders projector', () => {
  it('lọc W1 + all + bàn, trả thứ tự A rồi B', () => {
    const source: readonly Order[] = [B, A, C, D];

    const actual = selectVisibleOrders.projector(
      source,
      'all',
      'bàn',
      'W1',
    );

    expect(actual.map(order => order.id)).toEqual([
      'O-A',
      'O-B',
    ]);
  });

  it('lọc thêm paid chỉ trả O-A', () => {
    const actual = selectVisibleOrders.projector(
      [B, A, C, D],
      'paid',
      'bàn',
      'W1',
    );

    expect(actual.map(order => order.id)).toEqual([
      'O-A',
    ]);
  });
});
```

**Chú ý đầu vào:** đối số đầu tiên của projector là **mảng orders đã được `selectOrderedOrders` tạo ra**, không phải `RootState`. `'bàn'` là kết quả **đã được chuẩn hóa** của `selectNormalizedSearch`, không phải chuỗi gốc `' BÀN '`. Nếu muốn kiểm tra normalize, cần test `selectNormalizedSearch` riêng hoặc gọi selector đầy đủ với root state.

### 6.2. Dữ liệu trống và bộ lọc không khớp

```ts
it('input rỗng trả mảng rỗng, tổng bằng 0', () => {
  const visible = selectVisibleOrders.projector(
    [],
    'all',
    '',
    'W1',
  );

  expect(visible).toEqual([]);
  expect(selectVisibleTotalCents.projector(visible)).toBe(0);
});

it('workspace khác không lấy dữ liệu của W1', () => {
  const visible = selectVisibleOrders.projector(
    [A, B, D],
    'all',
    '',
    'W2',
  );

  expect(visible).toEqual([]);
});

it('query không khớp không tạo kết quả giả', () => {
  const visible = selectVisibleOrders.projector(
    [A, B, C, D],
    'all',
    'xyz',
    'W1',
  );

  expect(visible).toEqual([]);
});
```

Những test này bảo vệ hành vi khi danh sách rỗng, một workspace không có dữ liệu và từ khóa không xuất hiện. Nếu kết quả không khớp, selector nên trả `[]` theo contract, không throw và không mượn items của query trước.

### 6.3. Dữ liệu không đầy đủ: IDs trỏ tới entity thiếu

```ts
it('selectOrderedOrders bỏ ID không có entity', () => {
  const ids = ['O-A', 'MISSING', 'O-B'];
  const entities: Readonly<Record<string, Order>> = {
    'O-A': A,
    'O-B': B,
  };

  const actual = selectOrderedOrders.projector(ids, entities);

  expect(actual.map(order => order.id)).toEqual([
    'O-A',
    'O-B',
  ]);
});
```

Đây là test cho **projector của selector upstream**, không phải `selectVisibleOrders`. Có thể dùng dữ kiện này để tránh crash trong giai đoạn state hydrate chưa hoàn tất. Trong hệ thống yêu cầu danh sách ID không được thiếu entity, bổ sung test ở reducer/adapter để phát hiện state sai ngay từ nguồn.

### 6.4. Tổng tiền đúng với input, không tự lọc lại

```ts
it('tính tổng đúng trên danh sách đã visible', () => {
  const visible = [A, B];

  const actual = selectVisibleTotalCents.projector(visible);

  expect(actual).toBe(320_000);
});

it('không cộng các đơn không được truyền vào', () => {
  const visible = [A];

  expect(selectVisibleTotalCents.projector(visible))
    .toBe(120_000);
});
```

Projector của `selectVisibleTotalCents` chỉ nhận mảng visible. Nó không biết workspace hoặc query; trách nhiệm filter thuộc `selectVisibleOrders`. Nhờ tách trách nhiệm, test có thể chỉ rõ lỗi phát sinh ở phần nào.

## 7. Kiểm thử tính thuần và không mutate đầu vào

Một selector có thể trả đúng **giá trị** nhưng vẫn mutate mảng của state. Test tốt không dừng ở `toEqual`.

### 7.1. Bảo toàn thứ tự và nội dung array đầu vào

```ts
it('sort output không đổi thứ tự mảng nguồn', () => {
  const source: Order[] = [B, A, C];
  const originalIds = source.map(order => order.id);

  const visible = selectVisibleOrders.projector(
    source,
    'all',
    '',
    'W1',
  );

  expect(visible.map(order => order.id))
    .toEqual(['O-A', 'O-B']);

  // Đầu vào vẫn giữ thứ tự B, A, C.
  expect(source.map(order => order.id))
    .toEqual(originalIds);

  // Output array là container mới.
  expect(visible).not.toBe(source);
});
```

`filter` tạo mảng mới, nên sort trong ví dụ không làm thay đổi `source`. Nếu thay projector bằng `return orders.sort(...)`, test này sẽ giúp phát hiện việc đột biến dữ liệu đầu vào.

### 7.2. Dùng `Object.freeze` phát hiện mutation sớm

```ts
it('projector hoạt động với nguồn đã freeze', () => {
  const source: readonly Order[] = Object.freeze([
    Object.freeze({ ...B }),
    Object.freeze({ ...A }),
  ]);

  const result = selectVisibleOrders.projector(
    source,
    'all',
    '',
    'W1',
  );

  expect(result.map(x => x.id)).toEqual([
    'O-A',
    'O-B',
  ]);
  expect(source[0].id).toBe('O-B');
});
```

Đây là test **ràng buộc thực thi**: code thử `orders.sort()` trực tiếp trên mảng frozen thường gây lỗi, làm test thất bại. Không cần freeze mọi object trên toàn bộ ứng dụng; áp dụng ở fixture quan trọng hoặc dùng runtime checks của NgRx phù hợp để phát hiện mutation.

### 7.3. Vì sao không chỉ dựa vào `Readonly`?

`Readonly` là hạn chế ở **kiểu TypeScript**, không đảm bảo runtime. Một type cast `as Order[]` hoặc JS runtime vẫn có thể mutate mảng. Ngược lại, `Object.freeze` ở runtime chỉ freeze một tầng nếu không deep-freeze. Kết hợp immutable reducer, pure projector và test freeze sẽ thực tế hơn chỉ tuyên bố “đã dùng readonly là đủ”.

### 7.4. Không side effect trong projector

```ts
// Anti-pattern: không gọi API/logics có side effect trong selector.
const selectOrdersBad = createSelector(
  selectOrderIds,
  ids => {
    analytics.track('selector-evaluated', { count: ids.length });
    return ids;
  },
);
```

Projector có thể chạy nhiều lần hơn hoặc ít lần hơn bạn tưởng tùy trạng thái memoization, số selector instance và cách consumer gọi. Vì vậy không đặt analytics, HTTP, dispatch action, `Date.now()` hay `Math.random()` trong projector. Test purity nên kiểm tra logic bằng input/output; kiểm tra side effect là trách nhiệm command/Effect.

## 8. Memoization: tính ổn định theo input, không phải theo hình dạng root state

Đây là khác biệt quan trọng nhất giữa **test projector** và **test selector hoàn chỉnh**.

Một memoized selector thông thường có thể tái sử dụng kết quả gần nhất khi các input selector outputs không đổi theo phép so sánh mặc định, thường là `===`. Nếu dependency là object/array, điều quan trọng là **tham chiếu**.

### 8.1. Unrelated state update không tạo array mới

```ts
it('đổi ui.theme không làm visible output đổi tham chiếu', () => {
  const root1 = makeRootState();

  const first = selectVisibleOrders(root1);

  const root2: RootState = {
    ...root1,
    ui: { ...root1.ui, theme: 'dark' },
  };

  const second = selectVisibleOrders(root2);

  expect(second).toBe(first);
  expect(second.map(order => order.id))
    .toEqual(['O-A', 'O-B']);
});
```

Root object `root2 !== root1` nhưng `root2.orders === root1.orders`. Đầu ra của các input selectors phụ thuộc Orders không đổi, nên một selector memoized thường trả lại chính mảng `first`.

Một assert `toEqual` không phát hiện việc projector đã chạy và tạo mảng mới nội dung giống hệt. `toBe` kiểm tra identity.

### 8.2. Clone OrdersState nhưng giữ input references

```ts
it('orders object mới, nhưng input values giữ nguyên thì output ổn định', () => {
  const root1 = makeRootState();
  const first = selectVisibleOrders(root1);

  const root2: RootState = {
    ...root1,
    orders: {
      ...root1.orders,
    },
  };

  expect(root2.orders).not.toBe(root1.orders);
  expect(root2.orders.ids).toBe(root1.orders.ids);
  expect(root2.orders.entities).toBe(root1.orders.entities);

  const second = selectVisibleOrders(root2);

  expect(second).toBe(first);
});
```

`selectOrderIds` và `selectOrderEntities` có thể chạy projector để đọc field khi reference của OrdersState đổi. Nhưng chúng **trả lại cùng ids/entities references**; selector downstream `selectOrderedOrders` và `selectVisibleOrders` không cần tạo mảng mới nếu tất cả đầu vào của chúng giữ nguyên.

**Cẩn thận khi đếm lần chạy:** Việc một input selector projector chạy để lấy field **không có nghĩa** projector cuối `selectVisibleOrders` chạy lại. Hãy đặt spy đúng tầng cần đo.

### 8.3. Một input tham chiếu thay đổi dù nội dung bằng nhau

```ts
it('clone ids khiến projector downstream có thể chạy lại', () => {
  const root1 = makeRootState();
  const first = selectVisibleOrders(root1);

  const root2: RootState = {
    ...root1,
    orders: {
      ...root1.orders,
      ids: [...root1.orders.ids],
    },
  };

  // Same contents:
  expect(root2.orders.ids).toEqual(root1.orders.ids);
  // Different reference:
  expect(root2.orders.ids).not.toBe(root1.orders.ids);

  const second = selectVisibleOrders(root2);

  expect(second).toEqual(first);
  expect(second).not.toBe(first);
});
```

Với implementation ở mục 4, `selectOrderedOrders` thấy mảng IDs mới → map ra danh sách mới → `selectVisibleOrders` thấy input array mới và tạo kết quả mới. Đây không phải bug NgRx; đây là hệ quả của **so sánh tham chiếu mặc định**.

Reducer cần trả lại reference cũ cho field không đổi, thay vì clone mọi array ở mỗi action. Nếu ứng dụng cần tránh recompute khi input object mới nhưng nội dung bằng cũ, có thể cân nhắc comparator/result memoization chuyên biệt, nhưng chỉ sau khi đo và có test.

### 8.4. Projector trực tiếp không qua memoization

```ts
it('gọi projector trực tiếp hai lần không kiểm tra cache', () => {
  const source = [B, A];

  const first = selectVisibleOrders.projector(
    source, 'all', '', 'W1',
  );
  const second = selectVisibleOrders.projector(
    source, 'all', '', 'W1',
  );

  expect(second).toEqual(first);
  expect(second).not.toBe(first);
});
```

Hai lời gọi projector tạo hai mảng mới vì logic `filter(...).sort(...)`. **Không được kết luận “selector memoization bị hỏng” từ test này.** Test memoization phải gọi `selectVisibleOrders(root)` hoặc dùng một selector test được tạo qua `createSelector`.

## 9. Dùng spy đo projector có thực sự bị gọi lại

Đếm output emissions của `Store.select` không trực tiếp trả lời projector đã chạy bao nhiêu lần. Một projector có thể chạy lại và tạo đúng primitive như cũ; consumer vẫn có thể không nhận emission mới do `distinctUntilChanged` hoặc cơ chế equality khác.

### 9.1. Tạo selector test với projector spy ngay từ đầu

```ts
import { createSelector } from '@ngrx/store';

it('không chạy lại projector khi dependency giữ nguyên', () => {
  const selectOrders = (state: RootState) => state.orders;
  const selectIds = createSelector(
    selectOrders,
    orders => orders.ids,
  );
  const selectStatus = createSelector(
    selectOrders,
    orders => orders.statusFilter,
  );

  const projector = jasmine
    .createSpy('projector')
    .and.callFake((
      ids: readonly string[],
      status: StatusFilter,
    ) => ({
      ids,
      status,
    }));

  const selectProbe = createSelector(
    selectIds,
    selectStatus,
    projector,
  );

  const state1 = makeRootState();
  const first = selectProbe(state1);

  expect(projector).toHaveBeenCalledTimes(1);

  const state2: RootState = {
    ...state1,
    ui: { ...state1.ui, dialogOpen: true },
  };

  const second = selectProbe(state2);

  expect(projector).toHaveBeenCalledTimes(1);
  expect(second).toBe(first);

  const state3: RootState = {
    ...state2,
    orders: {
      ...state2.orders,
      statusFilter: 'paid',
    },
  };

  const third = selectProbe(state3);

  expect(projector).toHaveBeenCalledTimes(2);
  expect(third).not.toBe(second);
  expect(third.status).toBe('paid');
});
```

Điểm cần ghi nhớ: **spy phải được truyền vào `createSelector` khi tạo selector**. Làm `spyOn(selectVisibleOrders, 'projector')` sau đó không nhất thiết quan sát đúng lần chạy projector đã được NgRx memoizer đóng gói bên trong; test có thể cho kết luận sai.

### 9.2. Không biến “chạy lại một lần” thành một cam kết UI tuyệt đối

Một selector có thể chạy nhiều lần nếu:
- Có nhiều **instance selector** khác nhau.
- Input references thật sự khác nhau.
- Bộ nhớ memoization bị reset.
- Dự án dùng custom memoization policy.
- Tầng consumer có thêm chuyển đổi hoặc signal computed riêng.

Vì vậy test kiểu `toHaveBeenCalledTimes(1)` phù hợp với **một selector instance và chuỗi state cụ thể** đã kiểm soát. Đừng biến con số đó thành giả định mọi môi trường/lifecycle đều gọi projector đúng một lần trong đời ứng dụng.

## 10. Kiểm thử input selectors và wiring ở cấp root state

Test projector trực tiếp có thể đều xanh nhưng app vẫn sai nếu input selector trỏ nhầm field.

### 10.1. Kiểm tra đường input

```ts
it('các input selectors lấy đúng state fields', () => {
  const root = makeRootState();

  expect(selectOrderIds(root)).toBe(root.orders.ids);
  expect(selectOrderEntities(root))
    .toBe(root.orders.entities);
  expect(selectStatusFilter(root)).toBe('all');
  expect(selectSearchText(root)).toBe('bàn');
  expect(selectWorkspaceId(root)).toBe('W1');
  expect(selectNormalizedSearch(root)).toBe('bàn');
});
```

Nếu ai đó sửa `selectWorkspaceId` trỏ vào một field sai nhưng projector vẫn nhận 'W1' trong unit test, test projector không phát hiện. Selector integration test với root state là bằng chứng cho **chuỗi nối input → projector**.

### 10.2. Kiểm tra tổng thể với root state

```ts
it('selector đầy đủ kết hợp đúng cả bốn input', () => {
  const root = makeRootState();

  const visible = selectVisibleOrders(root);
  const vm = selectOrdersListVm(root);

  expect(visible.map(order => order.id))
    .toEqual(['O-A', 'O-B']);
  expect(vm.count).toBe(2);
  expect(vm.totalCents).toBe(320_000);
  expect(vm.workspaceId).toBe('W1');
  expect(vm.query).toBe('bàn');
});
```

Ở đây test không gọi projector thẳng, nên nó bao phủ input selectors, normalize, filter, sort, total và VM mapping. Đây là **integration ở lớp selector**, chưa liên quan HTTP hoặc Angular TestBed.

### 10.3. Test chuỗi chuẩn hóa không làm tính lại danh sách vô ích

```ts
it('searchText khác dạng nhưng normalize bằng nhau giữ result', () => {
  const root1 = makeRootState();
  const first = selectVisibleOrders(root1);

  const root2: RootState = {
    ...root1,
    orders: {
      ...root1.orders,
      searchText: '  BÀN  ',
    },
  };

  expect(selectNormalizedSearch(root2)).toBe('bàn');

  const second = selectVisibleOrders(root2);

  expect(second).toBe(first);
});
```

`searchText` khác nên `selectNormalizedSearch` có thể chạy lại; tuy nhiên kết quả primitive `'bàn'` giống nhau và mảng orders/status/workspace cùng references/giá trị. Vì vậy selector cuối có thể giữ output reference. Đây là lợi ích của việc **chuẩn hóa ở một input selector riêng**, thay vì tạo một object filter mới trong projector upstream mỗi lần.

## 11. Kiểu equality: `toBe`, `toEqual` và trách nhiệm của reducer

| Assert | Kiểm tra | Dùng cho |
| --- | --- | --- |
| `toEqual(expected)` | Giá trị/cấu trúc theo matcher | Logic lọc, sort, tổng |
| `toBe(expected)` | Identity hoặc equality primitive | Referencial stability, chính array/object cũ |
| `not.toBe(expected)` | Không phải cùng tham chiếu | Input đổi và projector tạo kết quả mới |
| `toHaveBeenCalledTimes(n)` | Số lần gọi spy | Đo chính xác recomputation trong một chuỗi test |
| `toBeFrozen()` | Không phải matcher Jasmine phổ thông mặc định | Tránh phụ thuộc matcher chưa đăng ký |
| `Object.isFrozen(value)` | Runtime frozen | Kiểm tra fixture freeze nếu cần |

**Không phải cứ đầu ra bằng nhau là nên cùng reference.** Nếu trạng thái thay đổi thật, nhưng kết quả data bằng nhau, mặc định projector tạo mảng mới vẫn là hành vi hợp lệ. Có thể tối ưu giữ reference qua custom memoization nếu đo thấy lợi ích, nhưng phải tránh trả lại giá trị lỗi thời.

### 11.1. Khi reducer mutate object tại chỗ

```ts
// Anti-pattern: làm thay đổi entity nhưng giữ cùng dictionary reference.
const current = state.entities[id];
(current as { amountCents: number }).amountCents = 999;
// Memoized selector có thể không thấy input reference đổi.
```

Đoạn trên chỉ minh họa lỗi, **không** là code nên chạy. Cách sửa là reducer bất biến:

```ts
const updatedEntities = {
  ...state.entities,
  [id]: {
    ...state.entities[id],
    amountCents: 999,
  },
};

const updatedOrders: OrdersState = {
  ...state,
  entities: updatedEntities,
};
```

Khi `entities` có reference mới, `selectOrderedOrders` có cơ sở recompute, từ đó `selectVisibleOrders` và `selectVisibleTotalCents` có thể thấy giá trị mới.

### 11.2. Test một cập nhật bất biến được selector nhìn thấy

```ts
it('entity update bất biến đổi total nhưng giữ order IDs', () => {
  const root1 = makeRootState();
  const first = selectVisibleOrders(root1);
  const total1 = selectVisibleTotalCents(root1);

  const root2: RootState = {
    ...root1,
    orders: {
      ...root1.orders,
      entities: {
        ...root1.orders.entities,
        'O-A': { ...A, amountCents: 150_000 },
      },
    },
  };

  const second = selectVisibleOrders(root2);
  const total2 = selectVisibleTotalCents(root2);

  expect(root2.orders.ids).toBe(root1.orders.ids);
  expect(second).not.toBe(first);
  expect(second.map(order => order.id))
    .toEqual(['O-A', 'O-B']);
  expect(total1).toBe(320_000);
  expect(total2).toBe(350_000);
});
```

Cùng mảng IDs nhưng entities dictionary mới và Order A mới. Selector cuối recompute và tổng thay đổi. Đây là bằng chứng liên kết giữa **bất biến ở reducer** và **độ đúng của memoization**.

## 12. Tránh mutation và allocation vô ích trong projector

### 12.1. Hai anti-pattern đối lập

```ts
// Sai: mutate input có thể thuộc Store.
const selectSortedBad = createSelector(
  selectOrderedOrders,
  orders => (orders as Order[]).sort(
    (a, b) => a.label.localeCompare(b.label),
  ),
);

// Không mutate nhưng có thể tạo object mới quá thường xuyên
// nếu input selector bị thiết kế rộng.
const selectFiltersBad = createSelector(
  selectOrdersState,
  state => ({
    status: state.statusFilter,
    query: state.searchText,
  }),
);
```

Trong ví dụ thứ hai, khi `OrdersState` được clone vì một field khác, input của projector downstream là một filter object **mới** dù nội dung status/query không đổi. Cách tốt hơn là selectors trả **primitive values riêng** (`selectStatusFilter`, `selectNormalizedSearch`), trừ khi filter object có reference ổn định do state owner duy trì.

### 12.2. Đầu ra ổn định không có nghĩa “luôn tái sử dụng mảng đầu vào”

Projector có thể được tối ưu để trả input khi không cần lọc/sort, nhưng chỉ hợp lệ nếu output contract không cần bản sao và không có consumer được mutate dữ liệu đó. Trong ví dụ, projector luôn tạo array mới khi thực sự chạy; việc **memoize** sẽ giữ array đó cho các lần gọi selector sau với input giống nhau.

Không cố tối ưu bằng cách giữ một mảng biến toàn cục rồi `push/splice` để tái sử dụng reference. Làm vậy có thể khiến template/`distinctUntilChanged` không thấy thay đổi dù phần tử đã khác.

### 12.3. Tránh làm việc không cần thiết trong projector

```ts
// Anti-pattern: mỗi lần tính một đơn lại parse tất cả JSON.
const selectBad = createSelector(
  selectOrderedOrders,
  orders => orders.map(order =>
    expensiveParseAndEnrich(order),
  ),
);
```

Nếu enrichment nặng, cân nhắc:

- Chuẩn hóa dữ liệu khi HTTP/Effect nhận về hoặc ở domain adapter phù hợp.
- Memoize selector ở cấp per-entity nếu có lợi ích được đo.
- Chia selector theo những field/component thực sự cần.
- Tránh filter/sort lại khi chỉ thay UI field không liên quan.
- Không đặt cache mutable toàn cục ngoài kiểm soát scope user/tenant.

**Đừng tối ưu sớm chỉ dựa vào đếm dòng.** Thêm memoization phức tạp phải đi kèm profiling, test identity và invalidation đúng.

## 13. Selector factory và tham số động

Một trang chi tiết cần lấy đơn theo ID. Nếu dữ liệu đã được chuẩn hóa, một selector factory có thể chọn đúng entity.

### 13.1. Factory selector với ID cố định

```ts
import { createSelector } from '@ngrx/store';

export function makeSelectOrderById(id: string) {
  return createSelector(
    selectOrderEntities,
    entities => entities[id] ?? null,
  );
}
```

Mỗi lần gọi `makeSelectOrderById('O-A')` tạo một **memoized selector instance mới**. Nó có cache riêng, không phải cache toàn cục theo ID. Khi một component cần đọc một ID cố định, hãy tạo selector **một lần tại owner** rồi dùng lại; đừng gọi factory bên trong template mỗi lần change detection.

### 13.2. Kiểm thử output và identity của factory

```ts
it('factory selector tìm đúng entity và giữ tham chiếu', () => {
  const root = makeRootState();
  const selectA = makeSelectOrderById('O-A');
  const selectMissing = makeSelectOrderById('MISSING');

  const first = selectA(root);
  const second = selectA(root);

  expect(first).toBe(A);
  expect(second).toBe(first);
  expect(selectMissing(root)).toBeNull();
});
```

**Không suy cache được chia sẻ chỉ từ entity reference.** Hai selector instances khác nhau có thể cùng trả `A` vì đều đọc entity object đã có sẵn trong Store, không phải vì chúng cùng dùng memoization cache.

```ts
it('hai factory selectors là hai instances khác nhau', () => {
  const firstSelector = makeSelectOrderById('O-A');
  const secondSelector = makeSelectOrderById('O-A');

  expect(firstSelector).not.toBe(secondSelector);

  const root = makeRootState();
  expect(firstSelector(root)).toBe(A);
  expect(secondSelector(root)).toBe(A);
});
```

Muốn kiểm tra **số lần projector chạy của từng instance**, phải dùng projector tạo output mới hoặc spy riêng ở lúc tạo selector, tương tự mục 9.

### 13.3. Phần tử được chọn có ID thay đổi

Nếu user có thể chọn ID mới ngay trong một component đang sống, factory selector tạo với `id` tại constructor không tự đổi ID sau này. Có vài chiến lược:

- Đưa `selectedOrderId` vào state và dùng selector ghép `selectOrderEntities` với `selectSelectedOrderId`.
- Với route ID ở bên ngoài Store, quản lý một Observable/Signal ID, derive entity qua một phép map có lifecycle phù hợp.
- Chỉ tạo lại factory selector **khi ID thật sự đổi**, và hủy/subscription lại đúng owner, không tạo mới ở mọi lần render.

Ví dụ selector state-driven (giả định feature có một selector chọn ID theo nghiệp vụ):

```ts
// selectSelectedOrderId được định nghĩa tại feature,
// không cần liên quan tới thứ tự phần tử đầu trong mảng.
export const selectSelectedOrder = createSelector(
  selectOrderEntities,
  selectSelectedOrderId,
  (entities, id) => id ? entities[id] ?? null : null,
);
```

Nếu `selectedOrderId` đến từ router, có thể dùng NgRx Router Store hoặc lớp adapter thích hợp. Đừng nhầm “selector factory” là API phản ứng với mọi input động mà không có bước cập nhật key.

### 13.4. Không cache vô hạn các selector factory

Một `Map<string, MemoizedSelector>` sống suốt phiên và không xóa entry có thể tích lũy hàng nghìn selectors theo ID/filter từng được xem. Cần giới hạn cache theo owner, session, hoặc dùng một selector chung có input ID phản ứng. Thử nghiệm bằng profiling thay vì mặc định “memoize càng nhiều càng nhanh”.

## 14. Tham chiếu khác giá trị: những góc cạnh khó

### 14.1. Tạo object đầu ra bên trong projector

```ts
const selectVisibleSummary = createSelector(
  selectVisibleOrders,
  orders => ({
    count: orders.length,
    ids: orders.map(order => order.id),
  }),
);
```

Mỗi lần **projector thật sự chạy** sẽ tạo một object và array IDs mới. Khi input mảng `orders` giữ cùng tham chiếu, selector đầy đủ có thể trả đúng object đã cache. Khi input array có reference mới nhưng nội dung bằng nhau, projector có thể chạy lại và cho một object khác.

Kiểm thử:

```ts
it('summary giữ ref khi chỉ ui state đổi', () => {
  const root1 = makeRootState();
  const a = selectVisibleSummary(root1);

  const root2: RootState = {
    ...root1,
    ui: { ...root1.ui, dialogOpen: true },
  };

  const b = selectVisibleSummary(root2);

  expect(b).toBe(a);
  expect(b.ids).toEqual(['O-A', 'O-B']);
});
```

Nếu UI chỉ cần `count`, một selector riêng trả primitive `number` có thể giảm phụ thuộc vào object summary rộng.

### 14.2. Đầu vào bị mutate nhưng root object đổi

```ts
// Sai: mutate nested Order rồi chỉ clone root.
function badUpdate(root: RootState): RootState {
  (root.orders.entities['O-A'] as { amountCents: number })
    .amountCents = 999;
  return { ...root };
}
```

Mã trên là **anti-pattern**, không phải cách thực thi nên dùng. Root reference mới không đảm bảo selector downstream biết `entities` đã đổi, vì dictionary/entity references còn y nguyên. Test cập nhật bất biến ở mục 11.2 mới thể hiện contract đúng.

### 14.3. Referential stability không cam kết số vòng render tuyệt đối

Angular có thể chạy change detection bởi event, parent binding hoặc cơ chế scheduling khác ngay cả khi selector trả cùng reference. Test selector có thể cam kết `toBe` cho result của **cùng selector instance** với inputs giữ nguyên; nó không thể cam kết cả component sẽ không bao giờ chạy change detection. Nếu cần đánh giá performance rendering, đo bằng profiler và integration test theo chỉ tiêu riêng.

### 14.4. Projector trả primitive có đặc tính khác mảng

```ts
const selectOrderCount = createSelector(
  selectVisibleOrders,
  orders => orders.length,
);
```

Hai lần tính ra `2` không có khái niệm “mảng mới”. NgRx/RxJS consumer có thể chỉ phát khi kết quả primitive thay đổi, ngay cả khi upstream projector phải chạy lại. Đếm emissions của `Store.select(selectOrderCount)` không chứng minh số lần projector chạy — cần spy khi kiểm tra recomputation.

## 15. Scope, query key và sự ổn định theo nghiệp vụ

Selector có thể filter theo workspace hiện hành, nhưng **không phải bộ kiểm tra quyền**. Data backend phải được authorize; session owner phải xóa/khóa dữ liệu khi logout/đổi tenant.

### 15.1. Đổi workspace không được hiển thị dữ liệu W1

```ts
it('đổi workspace, cùng query, không trả dữ liệu cũ', () => {
  const root = makeRootState();

  const w1 = selectVisibleOrders(root);
  expect(w1.map(x => x.id)).toEqual(['O-A', 'O-B']);

  const w2: RootState = {
    ...root,
    orders: {
      ...root.orders,
      workspaceId: 'W2',
    },
  };

  const resultW2 = selectVisibleOrders(w2);

  expect(resultW2).toEqual([]);
  expect(resultW2).not.toBe(w1);
});
```

Với query rỗng, W2 có `O-C`:

```ts
it('workspace W2 với query rỗng chỉ trả O-C', () => {
  const root = makeRootState();

  const w2: RootState = {
    ...root,
    orders: {
      ...root.orders,
      workspaceId: 'W2',
      searchText: '',
    },
  };

  expect(selectVisibleOrders(w2).map(x => x.id))
    .toEqual(['O-C']);
});
```

Cả hai test cần thiết: chỉ kiểm tra “kết quả W2 rỗng” không chứng minh selector thực sự lấy dữ liệu W2 đúng khi có kết quả.

### 15.2. Selector không tự cancel HTTP hoặc invalidate cache

Khi đổi workspace/đăng xuất, owner phải:

1. Dừng các HTTP request cũ theo scope hoặc làm chúng không còn quyền update state.
2. Xóa/phân vùng cache theo workspace/user/query key.
3. Chặn outcome cũ nếu request từ phiên trước về sau.
4. Không render dữ liệu người dùng cũ trước khi state được reset.
5. Giữ authorization ở backend.

Một selector có thể lọc W1/W2 đúng nhưng dữ liệu W1 vẫn còn trong client memory. Điều đó không tự đáp ứng toàn bộ yêu cầu bảo mật hoặc xóa dữ liệu nhạy cảm.

### 15.3. Loading/error và kết quả cũ

Khi xây view model còn có `loading`, `error` và `hasStaleData`, hãy phân biệt:

- Refresh **cùng query/workspace key** có thể giữ danh sách cũ với nhãn stale.
- Chuyển sang **query/workspace key khác** không được hiển thị kết quả trước như đã được xác minh cho key mới.
- HTTP lỗi không đồng nghĩa truy vấn hợp lệ trả danh sách rỗng.
- Memoization giữ reference cũ không phải lý do để dùng state sai key.

Test pure selector kiểm tra mapping; integration test cần thêm reducer/Effects và request identities để xác nhận mọi output không nhận nhầm phiên.

## 16. Test NgRx Store thật và tích hợp Signals/RxJS

Test projector có tốc độ nhanh và đủ cho logic thuần. Test với NgRx Store giúp kiểm chứng selector được nối vào provider và consumer phản ứng đúng với state thay đổi.

### 16.1. Cấu hình Store tối giản

Các test bên dưới thuộc cùng một `describe`, dùng `RootState` và các selectors đã định nghĩa.

```ts
import { TestBed } from '@angular/core/testing';
import {
  Store,
  createAction,
  createReducer,
  on,
  props,
  provideStore,
} from '@ngrx/store';

const ordersReplaced = createAction(
  '[Test] Orders Replaced',
  props<{ orders: OrdersState }>(),
);

const dialogToggled = createAction(
  '[Test] Dialog Toggled',
);

const initial = makeRootState();

const ordersReducer = createReducer(
  initial.orders,
  on(ordersReplaced, (_, { orders }) => orders),
);

const uiReducer = createReducer(
  initial.ui,
  on(dialogToggled, ui => ({
    ...ui,
    dialogOpen: !ui.dialogOpen,
  })),
);

describe('NgRx Store selector integration', () => {
  let store: Store<RootState>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({
          orders: ordersReducer,
          ui: uiReducer,
        }),
      ],
    });

    store = TestBed.inject(Store<RootState>);
  });

  // Các test 16.2–16.4 nằm trong describe này.
});
```

Không cần Effects/HTTP backend để kiểm tra selector-only integration. Muốn kiểm tra network cancellation hoặc thứ tự response, đó là test NgRx Effects và `HttpTestingController` riêng.

### 16.2. `Store.selectSignal` giữ VM reference khi UI đổi

```ts
it('selectSignal không thay VM khi chỉ toggle dialog', () => {
  const vm = store.selectSignal(selectOrdersListVm);

  expect(vm().count).toBe(2);
  expect(vm().totalCents).toBe(320_000);

  const before = vm();

  store.dispatch(dialogToggled());

  expect(vm()).toBe(before);
});
```

Đây là test data/referential stability, **không** assert số lần toàn bộ Angular component render.

### 16.3. Update entity bất biến làm Signal có tổng mới

```ts
it('selectSignal phản ánh cập nhật amountCents', () => {
  const vm = store.selectSignal(selectOrdersListVm);
  const before = vm();

  const updatedOrders: OrdersState = {
    ...initial.orders,
    entities: {
      ...initial.orders.entities,
      'O-A': { ...A, amountCents: 150_000 },
    },
  };

  store.dispatch(ordersReplaced({
    orders: updatedOrders,
  }));

  expect(vm().totalCents).toBe(350_000);
  expect(vm()).not.toBe(before);
});
```

`Store.selectSignal` đọc selector; không cần tạo một writable Signal thứ hai chứa bản sao entities.

### 16.4. `Store.select` không nhất thiết phát khi VM bằng tham chiếu

```ts
it('Observable VM không phát lại khi dependency không đổi', () => {
  const seen: OrdersListVm[] = [];

  const sub = store.select(selectOrdersListVm).subscribe(vm => {
    seen.push(vm);
  });

  expect(seen.length).toBe(1);

  store.dispatch(dialogToggled());
  expect(seen.length).toBe(1);

  store.dispatch(ordersReplaced({
    orders: {
      ...initial.orders,
      statusFilter: 'paid',
    },
  }));

  expect(seen.length).toBe(2);
  expect(seen.at(-1)?.count).toBe(1);
  expect(seen.at(-1)?.totalCents).toBe(120_000);

  sub.unsubscribe();
});
```

NgRx `Store.select` thường có equality filtering nên một kết quả selector không đổi không tạo emission mới. Số emission không phải bằng chứng projector đã chạy đúng một lần; test spy ở mục 9 đo điều đó trực tiếp.

## 17. MockStore, selector overrides và giới hạn của test double

Khi kiểm thử component chỉ cần hiển thị VM, `provideMockStore` có thể giảm cấu hình. Nhưng **override selector không chạy projector thực**, vì test đã cung cấp sẵn kết quả.

### 17.1. MockStore cho consumer test

```ts
import { TestBed } from '@angular/core/testing';
import {
  MockStore,
  provideMockStore,
} from '@ngrx/store/testing';

const initialVm: OrdersListVm = {
  items: [A],
  count: 1,
  totalCents: 120_000,
  query: 'bàn',
  workspaceId: 'W1',
};

TestBed.configureTestingModule({
  providers: [
    provideMockStore({
      initialState: makeRootState(),
    }),
  ],
});

const mockStore = TestBed.inject(MockStore);

mockStore.overrideSelector(selectOrdersListVm, initialVm);
mockStore.refreshState();
```

Đây là cách hợp lệ để test một component subscribe `store.select(selectOrdersListVm)`, nhưng không phải test bộ lọc/sort. Nếu consumer dùng một facade public thay vì Store trực tiếp, fake facade theo public contract có thể phù hợp hơn cả MockStore.

### 17.2. Tránh kết luận sai sau override

```ts
// Chỉ tạo giá trị test cho consumer:
mockStore.overrideSelector(selectVisibleOrders, [A, B]);

// Đây là một lời gọi projector riêng, không kiểm tra
// rằng override phía trên chạy đúng selector memoization.
const actual = selectVisibleOrders.projector(
  [B, A, C, D],
  'all',
  'bàn',
  'W1',
);

expect(actual.map(x => x.id)).toEqual(['O-A', 'O-B']);
```

Hai thao tác không xác thực cùng một tầng. Nếu mục tiêu là kiểm tra memoization, hãy dùng một selector instance thật gọi với root state hoặc `Store` thật (mục 8 và 16). Nếu mục tiêu chỉ là kiểm tra DOM của consumer, override VM là đủ và nhanh.

### 17.3. MockStore và `selectSignal`

Một số codebases dùng `Store.selectSignal` cùng MockStore; cách cập nhật override và chạy synchronization cần nhất quán với phiên bản NgRx/Angular dự án. Tránh giả định một lần `mockStore.setState(...)` tự đồng bộ mọi Signal và DOM ngay tức thì trong mọi test runtime. Khi test renderer, dùng cơ chế cập nhật change detection của `TestBed` phù hợp và assert **trạng thái mà component thực sự đọc**.

Với bài học này, test giá trị/referential stability được minh họa ở `Store` thật của mục 16, để không nhầm hành vi mock với memoization thực.

## 18. Angular Signals, RxJS và selector dùng chung một nguồn

Selector giữ phần derived data gần nguồn state; consumer Angular có thể đọc bằng Signal hoặc Observable mà không tái triển khai bộ lọc.

### 18.1. Component dùng `Store.selectSignal`

```ts
import { Component, computed, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-orders-summary',
  standalone: true,
  template: `
    <section aria-label="Tóm tắt đơn hàng">
      <p>{{ vm().count }} đơn phù hợp</p>
      <p>Tổng: {{ vm().totalCents }} cents</p>
      @if (hasResults()) {
        <p>Có dữ liệu phù hợp bộ lọc.</p>
      }
    </section>
  `,
})
export class OrdersSummaryComponent {
  private readonly store = inject(Store<RootState>);

  readonly vm = this.store.selectSignal(selectOrdersListVm);
  readonly hasResults = computed(() => this.vm().count > 0);
}
```

`computed` chỉ dùng dữ liệu đã có để tạo boolean UI, không lọc lại toàn bộ `Order[]`. Nếu trang chỉ cần count, nên cân nhắc selector số đếm riêng để giảm phụ thuộc vào view model quá rộng.

### 18.2. Component dùng `Store.select` và `AsyncPipe`

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-orders-summary-async',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (vm$ | async; as vm) {
      <p>{{ vm.count }} đơn phù hợp</p>
      <p>Tổng: {{ vm.totalCents }} cents</p>
    }
  `,
})
export class OrdersSummaryAsyncComponent {
  private readonly store = inject(Store<RootState>);
  readonly vm$ = this.store.select(selectOrdersListVm);
}
```

`AsyncPipe` tự quản lý subscription theo vòng đời view. Khi hai component đọc cùng NgRx Store, điều đó **không tự tạo hai HTTP request**. HTTP thường được bắt đầu từ action → Effects, còn selectors đọc state.

### 18.3. Không bọc mọi Store selector bằng `shareReplay` chỉ để “cache”

```ts
// Store đã giữ state; selector đã memoize phép biến đổi.
readonly vm$ = this.store.select(selectOrdersListVm);
```

`shareReplay` hữu ích với các cold Observables và bài toán multicast/cache riêng, nhưng không sửa được projector mutate, input selector sai hoặc reducer mất structural sharing. Đừng nhầm **sharing một HTTP Observable** với **memoizing một selector NgRx**.

### 18.4. Tách bốn dạng “ổn định”

| Thuộc tính | Câu hỏi | Công cụ kiểm thử |
| --- | --- | --- |
| **Projector đúng** | Input A/B tạo danh sách nào? | `.projector(...)`, `toEqual` |
| **Selector giữ identity** | Input references không đổi, output có tái sử dụng? | `selector(root)`, `toBe` |
| **Consumer emission** | Observable phát bao nhiêu lần? | Subscribe và thu mảng `seen` |
| **Template render** | DOM có hiển thị nội dung đúng? | TestBed/fixture/DOM |
| **HTTP count** | Có request mới khi action chạy? | `HttpTestingController` tại Effect/API |

Đừng kết luận từ một test `toBe` rằng HTTP chỉ gọi một lần. Cũng đừng suy từ việc HTTP chỉ gọi một lần rằng selector luôn giữ cùng array reference. Các tầng có trách nhiệm khác nhau.

## 19. Bộ test ma trận và các lỗi thường gặp

### 19.1. Dùng bảng tình huống thay vì chỉ một happy path

Có thể chuyển các trường hợp filter thành dữ liệu kiểm thử:

```ts
type FilterCase = Readonly<{
  name: string;
  status: StatusFilter;
  query: string;
  workspaceId: string;
  expectedIds: readonly string[];
}>;

const cases: readonly FilterCase[] = [
  {
    name: 'W1 all bàn',
    status: 'all',
    query: 'bàn',
    workspaceId: 'W1',
    expectedIds: ['O-A', 'O-B'],
  },
  {
    name: 'W1 paid bàn',
    status: 'paid',
    query: 'bàn',
    workspaceId: 'W1',
    expectedIds: ['O-A'],
  },
  {
    name: 'W1 cancelled đèn',
    status: 'cancelled',
    query: 'đèn',
    workspaceId: 'W1',
    expectedIds: ['O-D'],
  },
  {
    name: 'W2 all đèn',
    status: 'all',
    query: 'đèn',
    workspaceId: 'W2',
    expectedIds: ['O-C'],
  },
  {
    name: 'W2 all bàn',
    status: 'all',
    query: 'bàn',
    workspaceId: 'W2',
    expectedIds: [],
  },
];

for (const testCase of cases) {
  it(testCase.name, () => {
    const result = selectVisibleOrders.projector(
      [B, A, C, D],
      testCase.status,
      testCase.query,
      testCase.workspaceId,
    );

    expect(result.map(order => order.id))
      .toEqual(testCase.expectedIds);
  });
}
```

Các case sử dụng dữ liệu `A/B/C/D` đã định nghĩa, không tạo fixtures tùy hứng ở mỗi test. Hãy xác minh expected IDs với định nghĩa domain: `O-D` có `status='cancelled'`, `workspaceId='W1'` và label `'Đèn D'`.

**Một hạn chế:** bộ test projector này vẫn giả định chuỗi query đã normalize. Phải có test riêng cho `selectNormalizedSearch` và test root state để đảm bảo query thô được nối vào đúng vị trí.

### 19.2. Kiểm thử normalize riêng, không phụ thuộc sort

```ts
it('normalizeSearch loại khoảng trắng và lowercase', () => {
  expect(normalizeSearch('  BÀN  ')).toBe('bàn');
  expect(normalizeSearch('ĐÈN')).toBe('đèn');
  expect(normalizeSearch('')).toBe('');
});
```

Nếu muốn bỏ dấu (ví dụ `'den'` khớp `'Đèn'`), phải định nghĩa một thuật toán domain khác. Không sửa kỳ vọng test để ép `toLowerCase()` thành một bộ tìm kiếm Unicode không dấu.

### 19.3. Projector không dùng đồng hồ hoặc dữ liệu biến đổi tự phát

```ts
// Anti-pattern: giá trị đầu ra thay đổi theo giờ dù state giữ nguyên.
const selectRecentBad = createSelector(
  selectOrderedOrders,
  orders => orders.filter(order =>
    someTimestamp(order) > Date.now() - 60_000,
  ),
);
```

Nếu muốn danh sách “gần đây”, hãy đưa một giá trị `now`/time-window được sở hữu rõ ràng vào state hoặc input signal theo nhịp ứng dụng mong muốn, rồi test bằng thời gian giả. Không gọi `Date.now()` trực tiếp trong projector vì cùng input reference có thể bị cache và không tự recompute khi đồng hồ thực đi qua ngưỡng.

### 19.4. Các anti-pattern kiểm thử quan trọng

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Truyền root state trực tiếp vào `selector.projector` | Projector cần outputs của input selectors | Truyền đúng thứ tự inputs |
| Chỉ test projector | Không phát hiện input selector sai path | Test selector với root state |
| Dùng `toEqual` để chứng minh memoization | Hai arrays khác ref vẫn equal | `toBe`, spy projector |
| Kỳ vọng projector trực tiếp trả cùng ref hai lần | Bỏ qua memoized wrapper | Gọi selector đầy đủ |
| Spy vào `selector.projector` sau khi tạo selector | Có thể không intercept cached closure | Truyền spy vào `createSelector` |
| Sort trực tiếp array input | Mutate Store/upstream selector | Sort bản sao/filter output |
| Clone mọi IDs/entities dù không đổi | Ép downstream recompute | Giữ reference bất biến khi không sửa |
| Mutate entity rồi chỉ clone root | Memoization bỏ qua thay đổi sâu | Immutable update dictionary/entity |
| Tạo filter object mới mỗi lần | Input ref khác dù giá trị bằng | Dùng primitive input selectors |
| Tạo factory selector trong template | Mỗi lần có cache mới, tốn allocation | Tạo instance ở owner |
| Cache tất cả factory selectors vô hạn | Tích lũy memory theo key | Giới hạn cache và lifecycle |
| Dùng `overrideSelector` để “test logic” | Override bỏ qua projector thật | Tách unit/integration |
| Đếm `Store.select` emission thay vì projector calls | Equality filtering che recomputation | Dùng spy vào projector |
| Dùng selector để gọi HTTP | Side effect phụ thuộc tần suất đọc | Effects/service quản lý HTTP |
| Dùng `Date.now()` hoặc random trong projector | Không deterministic, cache sai | Thời gian/seed là input |
| Chỉ kiểm tra một workspace | Dễ lộ dữ liệu cross-scope | Test W1/W2/đổi session |
| Thấy output đúng rồi bỏ qua input mutation | Store có thể bị phá âm thầm | Freeze và assert source unchanged |
| Suy từ `toBe` rằng DOM không render | Angular change detection còn nguyên nhân khác | Test render/perf riêng |
| Coi selector client là kiểm tra quyền | Data nhạy cảm vẫn có thể vào client | Authorization backend |

## 20. Bài thực hành: kiểm thử danh sách đơn hàng không tính toán lại vô cớ

Một feature Orders dùng `A/B/C/D` trong mục 3 và các selectors ở mục 4. Giao diện có bộ lọc trạng thái, ô tìm kiếm và workspace hiện hành. Người dùng còn có thể mở dialog trợ giúp — state này nằm tại `root.ui`, không ảnh hưởng kết quả danh sách.

### 20.1. Dữ kiện bài tập

| Bước | Thay đổi state | Kết quả cần dự đoán |
| --- | --- | --- |
| `S0` | `searchText='bàn'`, `statusFilter='all'`, `workspaceId='W1'` | Hai items O-A/O-B; total 320.000 cents |
| `S1` | `ui.dialogOpen: false → true`; `orders` ref giữ nguyên | Output `selectVisibleOrders` cùng ref |
| `S2` | Clone `orders` bằng spread nhưng giữ `ids/entities` và mọi filter primitives | Output visible cùng ref |
| `S3` | Clone `ids` thành mảng mới, nội dung không đổi | Default memoization có thể recompute và output array mới |
| `S4` | Chuyển `statusFilter='paid'`, giữ workspace W1 và search bàn | Chỉ O-A, total 120.000 |
| `S5` | Cập nhật bất biến `O-A.amountCents=150000` | Chỉ O-A, total 150.000 |
| `S6` | `searchText='  BÀN  '`, các input khác giữ nguyên | Query normalized vẫn bàn, visible ref có thể giữ |
| `S7` | `workspaceId='W2'`, search vẫn bàn | Không có item, total 0 |
| `S8` | `searchText=''`, workspace W2, status all | Chỉ O-C, total 80.000 |

Đây là **chuỗi bước minh họa**; khi chạy unit test độc lập, phải thiết lập state trước từng bước theo đúng dữ kiện mong muốn, không dựa vào thứ tự thực thi `it(...)` của Jasmine. Ở `S8` phải đổi `statusFilter` từ `paid` sang `all` nếu trước đó đang ở trạng thái `paid`; trong ví dụ này O-C vốn `paid` nên cả hai filter có thể cho O-C, nhưng yêu cầu chọn `all` rõ ràng để kiểm tra đúng chính sách.

### 20.2. Nhiệm vụ

1. Viết `selectOrderIds`, `selectOrderEntities`, `selectStatusFilter`, `selectNormalizedSearch` và `selectWorkspaceId`.
2. Viết `selectOrderedOrders` bỏ IDs thiếu entity và giữ thứ tự source IDs.
3. Viết projector `selectVisibleOrders` lọc theo cả workspace/status/query, sort ổn định mà không mutate source.
4. Test projector với ma trận `W1/W2` và `paid/draft/cancelled/all`, có kết quả rỗng.
5. Test `selectVisibleTotalCents.projector(...)` với danh sách có hai, một và không có item.
6. Test `S1`/`S2` bằng `toBe` cho output; giải thích khác biệt khi clone root/state.
7. Test `S3` bằng cả `toEqual` và `not.toBe`; giải thích vì sao cùng nội dung nhưng reference mới làm recompute.
8. Test `S4`/`S5` với root state và immutable entity update; đếm tổng mới.
9. Test `S6` chứng minh chuẩn hóa query có thể giữ reference downstream.
10. Test `S7`/`S8` để ngăn dữ liệu workspace cũ hiển thị sai key.
11. Tạo projector spy ngay lúc `createSelector` và assert số lần gọi trong chuỗi: initial, chỉ UI đổi, filter đổi.
12. Thử unit test `Object.freeze` để tìm ra một projector vô tình `orders.sort(...)`.
13. Viết một `Store.selectSignal` integration test và một `Store.select` test đo emissions; nói rõ chúng khác spy recomputation.
14. Tạo selector factory theo ID, chứng minh mỗi lần gọi factory sinh instance mới; xác định nơi owner nên lưu nó.
15. Giải thích vì sao những test trên **không** chứng minh số lần HTTP gọi, và cần test Effects như thế nào nếu search được trigger bởi actions.

### 20.3. Đáp án tự đối chiếu

- `S0`: visible `[O-A,O-B]` vì cùng workspace W1, label chứa bàn. Tổng `120000+200000=320000` cents.
- `S1`: chỉ nhánh UI đổi, input selectors Orders không đổi; kết quả memoized giữ cùng array reference.
- `S2`: OrdersState object mới nhưng `ids/entities` references và filter primitive giữ nguyên; selector downstream có thể vẫn giữ output ref.
- `S3`: IDs array mới dù nội dung bằng; `selectOrderedOrders` recompute, projector visible tạo array mới theo implementation bài này.
- `S4`: chỉ O-A đạt `paid` và query bàn trong W1; total 120000.
- `S5`: entity O-A được cập nhật bất biến lên 150000, nên selector có thể thấy input entities mới và total = 150000.
- `S6`: `normalizeSearch('  BÀN  ')` trả `'bàn'`; nếu các input khác giữ ref, visible selector có thể giữ output ref dù input search thô khác.
- `S7`: query bàn không khớp bất kỳ order ở W2; visible rỗng, total = 0.
- `S8`: query rỗng và workspace W2 chỉ nhận O-C, amount 80000; O-A/O-B/O-D không thể lọt vì thuộc W1.
- Test `projector` phải truyền **mảng orders, filter, normalized query, workspace ID**, theo đúng thứ tự khai báo `createSelector`.
- Test memoization gọi **selector đầy đủ**, không gọi `.projector` hai lần.
- Một selector trong Store không tạo HTTP; HTTP có thể đến từ Effects/service khi action được dispatch. Nếu cần chứng minh cancellation/count, dùng `HttpTestingController` và test riêng.

## 21. Checklist trước khi chấp nhận bộ test selectors

- [ ] Projector được gọi với đúng kiểu, đúng thứ tự **outputs của input selectors**.
- [ ] Có test input selectors đọc đúng đường dẫn trong root/feature state.
- [ ] Có unit test cho projector lọc, sort, tổng, empty và missing entity.
- [ ] Có test workspace/status/query kết hợp, không chỉ happy path.
- [ ] Có test chuẩn hóa query riêng và integration test với query thô.
- [ ] Projector thuần, không HTTP, dispatch, đồng hồ hoặc random.
- [ ] Projector không mutate input array hoặc entity; có test giữ thứ tự input/freeze.
- [ ] `toEqual` dùng cho giá trị; `toBe` dùng khi contract cần tham chiếu ổn định.
- [ ] Không suy memoization từ hai lần gọi `.projector(...)`.
- [ ] Có test selector đầy đủ với root state, bảo vệ chuỗi input → projector.
- [ ] Có test unrelated state update giữ output reference.
- [ ] Có test clone object nhưng giữ input refs và test clone input array tạo ref mới.
- [ ] Projector spy được đưa vào `createSelector` trước khi tạo memoized selector.
- [ ] Có test immutable update đổi giá trị tính toán; không chấp nhận nested mutation.
- [ ] Selector factory có owner/lifecycle, không tạo trong template và không cache vô hạn.
- [ ] Có test `Store.selectSignal`/`Store.select` khi code consumer cần tích hợp.
- [ ] Test emission và recomputation được diễn giải là hai đại lượng khác nhau.
- [ ] MockStore override không bị nhầm là test logic selector thực.
- [ ] Bộ lọc theo workspace/session không được dùng thay authorization backend.
- [ ] Khi scope/query đổi, state/cache có đường invalidation và guard outcome thích hợp.
- [ ] Selector public trả view model ổn định, không buộc component hiểu entity normalization.
- [ ] Có test regression khi refactor reducer hoặc thêm EntityAdapter.
- [ ] Tối ưu memoization được quyết định theo profiling và contract, không theo trực giác.

**Ghi nhớ:** Kiểm thử selector đạt yêu cầu phải kiểm tra **ba tầng tách biệt**: projector có tính đúng và thuần; input selectors nối đúng state; memoized selector giữ **đầu ra ổn định theo dependency references** khi không có thay đổi liên quan. `toEqual` xác nhận cấu trúc, `toBe` xác nhận identity, còn spy truyền vào `createSelector` đo recomputation. Dùng NgRx selectors làm nguồn derived data cho Signals/RxJS, update Store bất biến và quản lý scope/query rõ ràng; như vậy các màn hình Angular nhận đúng dữ liệu mà không phải tính lại vô cớ hoặc vô tình giữ dữ liệu lỗi thời.


