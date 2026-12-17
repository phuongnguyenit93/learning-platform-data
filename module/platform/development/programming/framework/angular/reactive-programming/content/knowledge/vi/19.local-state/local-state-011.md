# Kiểm thử chuỗi tương tác thay vì từng thuộc tính riêng lẻ

## 1. Tại sao từng thuộc tính đều đúng mà màn hình vẫn lỗi?

Một màn hình danh mục Angular cho phép người dùng **tìm kiếm, đổi danh mục, chuyển trang, chọn sản phẩm và xem chi tiết**. Developer viết các bài test riêng:

- Thay đổi `query` thì giá trị `query` mới được lưu.
- Nhấn chọn sản phẩm thì `selectedId` đổi.
- Nhấn “Trang tiếp” thì `page` tăng.
- Nhấn “Đóng chi tiết” thì `detailsOpen` thành `false`.

Mọi test đều xanh, nhưng người dùng thực hiện chuỗi sau:

1. Chọn **P02** trong danh mục *Công nghệ*.
2. Chuyển sang *Sách*, nơi không có P02.
3. Nhấn vào vùng chi tiết.

Giao diện có thể vẫn hiển thị P02, dù danh sách vừa lọc đã loại P02. Một thuộc tính riêng lẻ không sai theo test đơn giản; **quan hệ giữa các thuộc tính đã sai sau một chuyển trạng thái**.

Với trạng thái cục bộ (*local state*) trong Angular, lỗi thường nằm ở **chuỗi chuyển đổi** hơn là ở một phép gán đơn lẻ: filter đổi nhưng trang không reset, mục chọn bị xóa nhưng panel chi tiết vẫn mở, response cũ về sau response mới, hoặc component bị destroy trong khi một subscription tiếp tục cập nhật trạng thái cũ.

Trong chương **Trạng thái cục bộ** của module **ANGULAR_REACTIVE_PROGRAMMING**, ta học cách kiểm thử **hành vi theo thời gian** trên Signals, RxJS và các luồng trạng thái Angular. Trọng tâm là trạng thái nhất quán, xử lý đồng bộ và bất đồng bộ, vòng đời đăng ký, hủy yêu cầu cũ và kiểm chứng các chuyển đổi. Một chuỗi tương tác tốt phải có:

- **Trạng thái khởi đầu** được xác định.
- **Các sự kiện/ý định người dùng** được đưa vào theo thứ tự.
- **Bất biến nghiệp vụ** phải đúng sau từng bước.
- **Kết quả quan sát được** từ giao diện hoặc API component, không phụ thuộc chi tiết triển khai không cần thiết.

**Mục tiêu học tập:**

1. Hiểu vì sao unit test một thuộc tính không đủ kiểm chứng cả luồng tương tác.
2. Định nghĩa state, action, transition và bất biến cho một component nhiều trạng thái.
3. Thiết kế reducer thuần giúp cập nhật nhiều thuộc tính **nhất quán trong một lần**.
4. Kiểm thử chuỗi sự kiện bằng bảng kịch bản và assert sau **mỗi bước**, kể cả hành động không hợp lệ.
5. Kiểm thử từ DOM bằng Angular `TestBed`, không chỉ gọi method riêng của component.
6. Mở rộng sang HTTP/RxJS để xác minh race condition và response đến sai thứ tự.
7. Phân biệt kiểm thử state machine, integration test, test đồng hồ ảo và kiểm thử vòng đời.

## 2. Một kịch bản cố định để người học tự tái hiện

Ta dùng một danh mục có năm sản phẩm ban đầu:

| ID | Sản phẩm | Danh mục | Giá |
| --- | --- | --- | ---: |
| P01 | Bàn phím | `tech` | 700.000 đ |
| P02 | Chuột | `tech` | 200.000 đ |
| P03 | Sách Angular | `books` | 150.000 đ |
| P04 | Sách RxJS | `books` | 160.000 đ |
| P05 | Tai nghe | `tech` | 350.000 đ |

**Quy ước của bài:**

- Có hai danh mục thật là `books` và `tech`; `all` nghĩa là tất cả.
- Ô tìm kiếm khởi tạo bằng `''` (người dùng chưa nhập gì).
- Mỗi trang hiển thị tối đa **hai sản phẩm**, theo đúng thứ tự hiện có.
- Khi đổi từ khóa/danh mục, quay về **trang 1**.
- Khi chọn sản phẩm đang nằm trên trang hiển thị, panel chi tiết mở.
- Khi chuyển trang, giữ lựa chọn cũ **nếu sản phẩm vẫn thuộc tập kết quả lọc**, dù nó không xuất hiện trên trang hiện tại. Panel chi tiết vẫn có thể xem sản phẩm đó.
- Khi đổi bộ lọc hoặc khi dữ liệu thực thay đổi khiến ID đã chọn **không còn trong tập kết quả**, xóa lựa chọn và đóng panel.
- Khi danh sách lọc không còn sản phẩm, chỉ số trang vẫn là **1** và lựa chọn là `null`.
- Khi nhấn “Đặt lại”, trả từ khóa/danh mục/trang/lựa chọn/panel về mặc định nhưng **không xóa dữ liệu sản phẩm**.

Đây là **hợp đồng của ví dụ**, không phải quy tắc Angular áp đặt. Ứng dụng khác có thể chọn reset selection khi đổi trang, hoặc cho phép chọn xuyên trang; khi ấy bảng test phải đổi cùng với yêu cầu nghiệp vụ.

### Chuỗi thao tác cần kiểm thử

```text
Ban đầu      [P01, P02] | page 1 | selected=null
click P02    [P01, P02] | page 1 | selected=P02, chi tiết mở
category tech [P01,P02] | page 1 | selected=P02
next page    [P05]      | page 2 | selected=P02 (vẫn thuộc tập tech)
click P01    [P05]      | page 2 | không đổi (P01 không ở trang hiện tại)
click P05    [P05]      | page 2 | selected=P05
query "sách" []         | page 1 | selected=null, chi tiết đóng
category books [P03,P04]| page 1 | selected=null
click P04    [P03,P04]  | page 1 | selected=P04
API thay list [P03,P06] | page 1 | selected=null (P04 bị loại)
reset filters [P03,P06] | page 1 | selected=null, query="", category=all
```

Chuỗi này kiểm tra **quan hệ giữa query, category, page, selectedId, detailsOpen và dữ liệu**. Test chỉ kiểm tra `selectedId` ở bước click P02 sẽ không phát hiện lỗi tại bước đổi bộ lọc hoặc tải lại.

## 3. Định nghĩa bất biến trước khi viết code

Gọi `M` là tập sản phẩm khớp với từ khóa/danh mục, `V` là tập sản phẩm của trang đang hiển thị, `s` là ID đang chọn. Với quy ước của bài, những điều kiện phải đúng sau **mọi transition** là:

1. `1 <= page <= max(1, ceil(|M| / 2))`.
2. `selectedId === null` hoặc ID này **thuộc M**.
3. Nếu `detailsOpen === true` thì `selectedId !== null`.
4. Nếu `|M| === 0` thì `page === 1`, `selectedId === null` và `detailsOpen === false`.
5. Action `productClicked(id)` chỉ có hiệu lực khi `id` thuộc **V**. Click ID ngoài trang đang hiển thị phải bị từ chối hoặc bỏ qua.
6. Đổi `query` hoặc `category` làm `page = 1`.
7. Action thay danh sách không tự chọn một mục khác thay người dùng trong bài này; nếu mục cũ không còn hợp lệ thì về `null`.

Các điều kiện này là **bất biến (invariants)**, nghĩa là test phải xác nhận sau từng action, không phải chỉ ở trạng thái cuối.

Ví dụ: sau khi lọc ra `[]`, nếu `selectedId` vẫn là P05 thì điều kiện 2 và 4 sai, kể cả hàm `setQuery()` đã lưu từ khóa đúng.

### Phân biệt action, transition và effect

| Khái niệm | Ví dụ | Điều cần kiểm thử |
| --- | --- | --- |
| **Action / intent** | `{ type: 'categoryChanged', category: 'books' }` | Dữ liệu đầu vào hợp lệ theo UI/API. |
| **Transition** | Tính trạng thái mới từ state cũ + action. | Bất biến đúng, không mutate state trước. |
| **Derived state** | Danh sách lọc, mục đang chọn, số trang tối đa. | Được suy ra từ một nguồn sự thật, không bị lệch. |
| **Effect ngoài** | Gọi GET, điều hướng, ghi log, lưu dữ liệu. | Được thực hiện đúng lượt; có hủy/cleanup khi cần. |
| **Render** | Template phản ánh state. | Người dùng nhìn thấy điều đúng sau chuỗi event. |

Không nên kiểm tra tất cả thông qua private fields của component. Với state thuần, test reducer là đủ; với hành vi người dùng, test DOM; với HTTP/race, dùng nguồn bất đồng bộ được kiểm soát.

## 4. Vì sao test từng thuộc tính tạo cảm giác an toàn giả

Giả sử component ban đầu được viết như sau:

```ts
class FragilePicker {
  query = '';
  category: 'all' | 'books' | 'tech' = 'all';
  page = 1;
  selectedId: string | null = null;
  detailsOpen = false;

  changeCategory(category: 'all' | 'books' | 'tech'): void {
    this.category = category; // Quên reset page và kiểm tra selectedId.
  }

  selectProduct(id: string): void {
    this.selectedId = id;
    this.detailsOpen = true; // Không kiểm tra sản phẩm thuộc trang hiện tại.
  }
}
```

Hai test riêng biệt vẫn có thể đạt:

```ts
it('đổi category', () => {
  const picker = new FragilePicker();
  picker.changeCategory('books');
  expect(picker.category).toBe('books');
});

it('chọn product', () => {
  const picker = new FragilePicker();
  picker.selectProduct('P02');
  expect(picker.selectedId).toBe('P02');
});
```

Nhưng test phối hợp lại thất bại nếu ta bổ sung bất biến:

```ts
it('không giữ P02 sau khi người dùng chuyển sang books', () => {
  const picker = new FragilePicker();
  picker.selectProduct('P02');
  picker.changeCategory('books');

  // Hành vi mong muốn: P02 thuộc tech, không còn hợp lệ.
  expect(picker.selectedId).toBeNull();      // FAIL.
  expect(picker.detailsOpen).toBeFalse();    // FAIL.
  expect(picker.page).toBe(1);               // Test này tình cờ pass.
});
```

Đây là một **red test có chủ đích**: đoạn code lỗi được đưa ra để minh họa rằng test từng setter không bảo đảm quan hệ nghiệp vụ. Ta sẽ viết implementation theo mô hình transition thuần để test chuỗi có thể kiểm tra được.

## 5. Thiết kế một state cục bộ với nguồn sự thật thống nhất

Thay vì giữ sáu WritableSignal có thể bị cập nhật rời rạc, ta giữ **một Signal chứa local state** cho phiên bản ví dụ. Mỗi action tạo **một state snapshot mới**. Các phép lọc/phân trang là hàm thuần và có thể được đưa vào `computed` khi render Angular.

### Kiểu dữ liệu và dữ liệu mẫu

```ts
// picker-state.ts
export type Category = 'all' | 'books' | 'tech';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly category: Exclude<Category, 'all'>;
  readonly price: number;
}

export interface PickerState {
  readonly products: readonly Product[];
  readonly query: string;
  readonly category: Category;
  readonly page: number;
  readonly selectedId: string | null;
  readonly detailsOpen: boolean;
}

export type PickerAction =
  | { readonly type: 'queryChanged'; readonly query: string }
  | { readonly type: 'categoryChanged'; readonly category: Category }
  | { readonly type: 'pageChanged'; readonly page: number }
  | { readonly type: 'productClicked'; readonly id: string }
  | { readonly type: 'detailsClosed' }
  | { readonly type: 'catalogReplaced'; readonly products: readonly Product[] }
  | { readonly type: 'filtersReset' };

export const PAGE_SIZE = 2;

export const DEMO_PRODUCTS: readonly Product[] = [
  { id: 'P01', name: 'Bàn phím', category: 'tech', price: 700_000 },
  { id: 'P02', name: 'Chuột', category: 'tech', price: 200_000 },
  { id: 'P03', name: 'Sách Angular', category: 'books', price: 150_000 },
  { id: 'P04', name: 'Sách RxJS', category: 'books', price: 160_000 },
  { id: 'P05', name: 'Tai nghe', category: 'tech', price: 350_000 },
];

export function initialPickerState(
  products: readonly Product[] = DEMO_PRODUCTS,
): PickerState {
  return {
    products,
    query: '',
    category: 'all',
    page: 1,
    selectedId: null,
    detailsOpen: false,
  };
}
```

`products` nằm trong state cùng các bộ lọc để một hành động `catalogReplaced` cập nhật danh sách và xác thực lại selection trong **cùng một transition**. Với ứng dụng thật, danh sách có thể thuộc service/Store chung thay vì component; khi đó vẫn cần cùng một quy tắc bảo toàn bất biến trong ranh giới sở hữu thích hợp.

### Hàm dẫn xuất có thể gọi trực tiếp trong test

```ts
// Phần tiếp theo của picker-state.ts
export function matchingProducts(state: PickerState): readonly Product[] {
  const keyword = state.query.trim().toLocaleLowerCase('vi');

  return state.products.filter(product => {
    const matchesCategory = state.category === 'all' ||
      product.category === state.category;
    const matchesQuery = product.name.toLocaleLowerCase('vi')
      .includes(keyword);
    return matchesCategory && matchesQuery;
  });
}

export function maxPage(state: PickerState): number {
  return Math.max(1, Math.ceil(matchingProducts(state).length / PAGE_SIZE));
}

export function pageProducts(state: PickerState): readonly Product[] {
  const start = (state.page - 1) * PAGE_SIZE;
  return matchingProducts(state).slice(start, start + PAGE_SIZE);
}

export function selectedProduct(state: PickerState): Product | null {
  if (state.selectedId === null) return null;
  return matchingProducts(state).find(
    product => product.id === state.selectedId,
  ) ?? null;
}
```

Đây là phép tính **đồng bộ, không side effect**, không cần mock HTTP. Từ khóa `' SÁCH '` khớp tên “Sách Angular” và “Sách RxJS” sau khi chuẩn hóa khoảng trắng/chữ hoa theo quy tắc của bài. Nếu ứng dụng yêu cầu tìm kiếm không dấu, phải định nghĩa thêm chuẩn hóa Unicode riêng; `toLocaleLowerCase('vi')` **không tự bỏ dấu tiếng Việt**.

## 6. Viết reducer thuần để giữ các thuộc tính nhất quán

Reducer nhận `state` cũ và `action`, trả một **state mới**. Hàm `reconcile` đảm bảo page không vượt giới hạn, ID được chọn thuộc tập lọc và panel không mở khi không có selection.

```ts
// Phần tiếp theo của picker-state.ts
function reconcile(next: PickerState): PickerState {
  const matches = matchingProducts(next);
  const lastPage = Math.max(1, Math.ceil(matches.length / PAGE_SIZE));

  const selectedId = next.selectedId !== null &&
    matches.some(item => item.id === next.selectedId)
    ? next.selectedId
    : null;

  return {
    ...next,
    page: Math.max(1, Math.min(next.page, lastPage)),
    selectedId,
    detailsOpen: selectedId !== null && next.detailsOpen,
  };
}

export function reducePicker(
  state: PickerState,
  action: PickerAction,
): PickerState {
  switch (action.type) {
    case 'queryChanged':
      return reconcile({
        ...state,
        query: action.query,
        page: 1,
      });

    case 'categoryChanged':
      return reconcile({
        ...state,
        category: action.category,
        page: 1,
      });

    case 'pageChanged': {
      const requestedPage = Number.isFinite(action.page)
        ? Math.trunc(action.page)
        : state.page;
      return reconcile({ ...state, page: requestedPage });
    }

    case 'productClicked': {
      // Chỉ chấp nhận ID đang được render trong trang hiện hành.
      const clickable = pageProducts(state).some(
        product => product.id === action.id,
      );
      return clickable
        ? { ...state, selectedId: action.id, detailsOpen: true }
        : state;
    }

    case 'detailsClosed':
      return { ...state, detailsOpen: false };

    case 'catalogReplaced':
      return reconcile({ ...state, products: action.products });

    case 'filtersReset':
      return {
        ...state,
        query: '',
        category: 'all',
        page: 1,
        selectedId: null,
        detailsOpen: false,
      };
  }
}
```

**Các quyết định cần chú ý:**

- `queryChanged` và `categoryChanged` reset `page` trước khi kiểm tra selection.
- `pageChanged` được chặn trong phạm vi hợp lệ; đầu vào không hữu hạn (NaN/Infinity) không được đưa vào state. Dữ liệu đầu vào UI vẫn cần validation ở ranh giới thực tế.
- `productClicked` kiểm tra **trang hiện hành**, không chỉ kiểm tra sản phẩm có mặt đâu đó trong dữ liệu gốc.
- `catalogReplaced` không reset lựa chọn vô điều kiện: **giữ ID cũ nếu vẫn còn trong danh sách lọc**; nếu không có thì đóng panel. Cập nhật danh sách và selection trong cùng kết quả reducer.
- `filtersReset` không xóa `products`: dữ liệu tải từ server không nên biến mất chỉ vì người dùng reset bộ lọc.
- `reconcile` không tự chọn ID khác khi ID cũ biến mất, đúng với quy tắc “không tự chọn hộ người dùng” của ví dụ.

Hàm `reconcile` phụ thuộc vào giả định `page` được tạo bởi `initialPickerState`/`reducePicker`. Nếu ứng dụng nhận state khởi tạo từ storage hoặc JSON tùy ý, cần validation/normalization ở điểm nhập và nên bảo vệ trường hợp `page` không nguyên/hữu hạn trước khi đi vào reducer.

### Vì sao một reducer dễ kiểm thử chuỗi hơn nhiều setter?

```text
UI event ──> action ──> reducePicker(state, action) ──> state mới
                                                       │
                          matching/page/selection <────┘
                                                       │
                                               Angular template
```

Không có giai đoạn “đã sửa query nhưng chưa kịp sửa selectedId” bị lộ thành một state snapshot riêng. Một `state.update` của Angular sẽ đưa toàn bộ state mới vào Signal. Đây là một cách tổ chức state cục bộ, không có nghĩa mọi component nhỏ đều phải dùng reducer; khi nhiều thuộc tính có bất biến liên quan, reducer cho phép tập trung quy tắc chuyển trạng thái.

## 7. Kiểm thử một chuỗi hành động như một kịch bản nghiệp vụ

Ta bắt đầu bằng test thuần TypeScript/Jasmine: không cần component, DOM, HTTP, timer hay `TestBed`. Mỗi hành động được đưa qua cùng `reducePicker`, và **mỗi kết quả trung gian** được đối chiếu.

### Snapshot đủ để phát hiện sai hành vi

```ts
// picker-state.spec.ts
import {
  initialPickerState,
  matchingProducts,
  maxPage,
  pageProducts,
  reducePicker,
  selectedProduct,
} from './picker-state';
import type { PickerAction, PickerState } from './picker-state';

function inspect(state: PickerState) {
  return {
    query: state.query,
    category: state.category,
    page: state.page,
    maxPage: maxPage(state),
    visibleIds: pageProducts(state).map(item => item.id),
    selectedId: state.selectedId,
    detailsOpen: state.detailsOpen,
  };
}

function apply(
  state: PickerState,
  action: PickerAction,
): PickerState {
  const next = reducePicker(state, action);
  assertPickerInvariant(next);
  return next;
}

function assertPickerInvariant(state: PickerState): void {
  const matches = matchingProducts(state);

  expect(Number.isInteger(state.page)).toBeTrue();
  expect(state.page).toBeGreaterThanOrEqual(1);
  expect(state.page).toBeLessThanOrEqual(maxPage(state));

  if (state.selectedId !== null) {
    expect(matches.some(item => item.id === state.selectedId)).toBeTrue();
  }
  if (state.detailsOpen) {
    expect(state.selectedId).not.toBeNull();
  }
  if (matches.length === 0) {
    expect(state.page).toBe(1);
    expect(state.selectedId).toBeNull();
    expect(state.detailsOpen).toBeFalse();
  }
}
```

`inspect` cố ý chỉ lấy dữ liệu có ý nghĩa cho UI; không so sánh toàn bộ object sản phẩm ở mỗi bước. Khi sản phẩm được làm mới với cùng ID nhưng giá khác, cần thêm assertion ở phần chi tiết chứ không phải trộn cả dữ liệu vào mọi snapshot.

### Test theo “Given → When → Then” trên cả chuỗi

```ts
describe('chuỗi tương tác của danh mục', () => {
  it('giữ các bất biến qua lọc, phân trang, chọn và cập nhật dữ liệu', () => {
    let state = initialPickerState();
    assertPickerInvariant(state);

    expect(inspect(state)).toEqual({
      query: '', category: 'all', page: 1, maxPage: 3,
      visibleIds: ['P01', 'P02'],
      selectedId: null, detailsOpen: false,
    });

    state = apply(state, { type: 'productClicked', id: 'P02' });
    expect(inspect(state)).toEqual({
      query: '', category: 'all', page: 1, maxPage: 3,
      visibleIds: ['P01', 'P02'],
      selectedId: 'P02', detailsOpen: true,
    });

    state = apply(state, { type: 'categoryChanged', category: 'tech' });
    expect(inspect(state)).toEqual({
      query: '', category: 'tech', page: 1, maxPage: 2,
      visibleIds: ['P01', 'P02'],
      selectedId: 'P02', detailsOpen: true,
    });

    state = apply(state, { type: 'pageChanged', page: 2 });
    expect(inspect(state)).toEqual({
      query: '', category: 'tech', page: 2, maxPage: 2,
      visibleIds: ['P05'],
      selectedId: 'P02', detailsOpen: true,
    });

    const beforeInvalidClick = state;
    state = apply(state, { type: 'productClicked', id: 'P01' });
    expect(state).toBe(beforeInvalidClick);
    expect(state.selectedId).toBe('P02'); // P01 không thuộc trang 2.

    state = apply(state, { type: 'productClicked', id: 'P05' });
    expect(state.selectedId).toBe('P05');
    expect(state.detailsOpen).toBeTrue();

    state = apply(state, { type: 'queryChanged', query: 'sách' });
    expect(inspect(state)).toEqual({
      query: 'sách', category: 'tech', page: 1, maxPage: 1,
      visibleIds: [], selectedId: null, detailsOpen: false,
    });

    state = apply(state, { type: 'categoryChanged', category: 'books' });
    expect(inspect(state)).toEqual({
      query: 'sách', category: 'books', page: 1, maxPage: 1,
      visibleIds: ['P03', 'P04'],
      selectedId: null, detailsOpen: false,
    });

    state = apply(state, { type: 'productClicked', id: 'P04' });
    expect(state.selectedId).toBe('P04');
    expect(state.detailsOpen).toBeTrue();

    state = apply(state, {
      type: 'catalogReplaced',
      products: [
        { id: 'P03', name: 'Sách Angular', category: 'books', price: 150_000 },
        { id: 'P06', name: 'Sách Signals', category: 'books', price: 170_000 },
      ],
    });
    expect(inspect(state)).toEqual({
      query: 'sách', category: 'books', page: 1, maxPage: 1,
      visibleIds: ['P03', 'P06'],
      selectedId: null, detailsOpen: false,
    });

    state = apply(state, { type: 'filtersReset' });
    expect(inspect(state)).toEqual({
      query: '', category: 'all', page: 1, maxPage: 1,
      visibleIds: ['P03', 'P06'],
      selectedId: null, detailsOpen: false,
    });
  });
});
```

**Vì sao test này mạnh hơn những test trước?** Nó không chỉ chứng minh từng action lưu đúng trường của nó. Nó còn chứng minh:

- Chuyển trang giữ P02 vì P02 vẫn thuộc bộ lọc *tech*.
- Không thể chọn P01 qua một action trỏ tới phần tử không có trên trang 2.
- Lọc ra danh sách rỗng làm page về 1, selection thành `null` và panel đóng.
- Cập nhật danh sách từ server loại bỏ P04 sẽ vô hiệu hóa lựa chọn cũ.
- Reset bộ lọc **không** khôi phục dữ liệu mẫu ban đầu hoặc xóa dữ liệu đã tải.

Mỗi assertion có thể chỉ ra **bước đầu tiên làm hỏng bất biến**, thay vì một snapshot cuối “không đúng” nhưng không biết lỗi phát sinh từ bước nào.

## 8. Những ca biên độc lập vẫn cần test riêng

Kiểm thử chuỗi là trọng tâm nhưng **không thay thế hoàn toàn unit test ngắn**. Các ca biên có thể được kiểm tra bằng test riêng hoặc thêm vào chuỗi phù hợp:

```ts
describe('biên của reducePicker', () => {
  it('chặn trang âm, trang vượt giới hạn và trang NaN', () => {
    let s = initialPickerState();
    s = reducePicker(s, { type: 'pageChanged', page: 999 });
    expect(s.page).toBe(3);

    s = reducePicker(s, { type: 'pageChanged', page: -10 });
    expect(s.page).toBe(1);

    s = reducePicker(s, { type: 'pageChanged', page: Number.NaN });
    expect(s.page).toBe(1);
  });

  it('không mutate state gốc khi reducer chạy', () => {
    const before = initialPickerState();
    const next = reducePicker(before, {
      type: 'categoryChanged',
      category: 'books',
    });
    expect(before.category).toBe('all');
    expect(before.page).toBe(1);
    expect(next.category).toBe('books');
    expect(next).not.toBe(before);
  });

  it('giữ ID còn hợp lệ dù dữ liệu object được làm mới', () => {
    let s = reducePicker(initialPickerState(), {
      type: 'productClicked',
      id: 'P02',
    });

    s = reducePicker(s, {
      type: 'catalogReplaced',
      products: [
        { id: 'P02', name: 'Chuột mới', category: 'tech', price: 190_000 },
      ],
    });

    expect(s.selectedId).toBe('P02');
    expect(s.detailsOpen).toBeTrue();
    expect(selectedProduct(s)?.price).toBe(190_000);
  });
});
```

Trong file test thật, các import nên gom ở đầu file; `selectedProduct` đã được import ở khối đầu. Việc giữ ID theo định danh ổn định giúp không lệ thuộc object reference từ response HTTP, đồng thời phần chi tiết nhận giá mới.

## 9. Gắn reducer với Angular Signals: một lần cập nhật, nhiều giá trị dẫn xuất

Component standalone dưới đây dùng **một WritableSignal `state`** để giữ toàn bộ state cục bộ; các giá trị cần render được dẫn xuất bằng `computed`. UI không cần subscribe vào state để tự sao chép sang nhiều biến khác.

```ts
// product-picker.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  signal,
} from '@angular/core';
import {
  initialPickerState,
  matchingProducts,
  maxPage,
  pageProducts,
  reducePicker,
  selectedProduct,
} from './picker-state';
import type { Category, PickerAction } from './picker-state';

@Component({
  selector: 'app-product-picker',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Danh mục</h2>

    <label for="picker-query">Tìm kiếm</label>
    <input
      id="picker-query"
      type="search"
      [value]="state().query"
      (input)="onQuery($event)"
    />

    <label for="picker-category">Danh mục</label>
    <select
      id="picker-category"
      [value]="state().category"
      (change)="onCategory($event)"
    >
      <option value="all">Tất cả</option>
      <option value="tech">Công nghệ</option>
      <option value="books">Sách</option>
    </select>

    <p role="status">{{ matches().length }} sản phẩm phù hợp</p>
    <ul>
      @for (product of visiblePage(); track product.id) {
        <li>
          <button
            type="button"
            [attr.data-product-id]="product.id"
            [attr.aria-pressed]="state().selectedId === product.id"
            (click)="choose(product.id)"
          >
            {{ product.name }}
          </button>
        </li>
      } @empty {
        <li>Không có kết quả.</li>
      }
    </ul>

    <nav aria-label="Phân trang">
      <button
        type="button"
        id="previous-page"
        [disabled]="state().page <= 1"
        (click)="changePage(state().page - 1)"
      >
        Trước
      </button>
      <span>Trang {{ state().page }} / {{ lastPage() }}</span>
      <button
        type="button"
        id="next-page"
        [disabled]="state().page >= lastPage()"
        (click)="changePage(state().page + 1)"
      >
        Sau
      </button>
    </nav>

    @if (state().detailsOpen) {
      @if (selected(); as item) {
        <aside aria-label="Chi tiết sản phẩm">
          <h3>{{ item.name }}</h3>
          <p>Giá: {{ item.price }} đ</p>
          <button
            type="button"
            id="close-details"
            (click)="dispatch({ type: 'detailsClosed' })"
          >Đóng</button>
        </aside>
      }
    }

    <button type="button" id="reset-filters"
      (click)="dispatch({ type: 'filtersReset' })"
    >Đặt lại</button>
  `,
})
export class ProductPickerComponent {
  readonly state = signal(initialPickerState());

  readonly matches = computed(() => matchingProducts(this.state()));
  readonly visiblePage = computed(() => pageProducts(this.state()));
  readonly lastPage = computed(() => maxPage(this.state()));
  readonly selected = computed(() => selectedProduct(this.state()));

  dispatch(action: PickerAction): void {
    this.state.update(previous => reducePicker(previous, action));
  }

  choose(id: string): void {
    this.dispatch({ type: 'productClicked', id });
  }

  changePage(page: number): void {
    this.dispatch({ type: 'pageChanged', page });
  }

  onQuery(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.dispatch({ type: 'queryChanged', query: input.value });
  }

  onCategory(event: Event): void {
    const input = event.target as HTMLSelectElement;
    const value = input.value;
    if (value === 'all' || value === 'books' || value === 'tech') {
      this.dispatch({
        type: 'categoryChanged',
        category: value as Category,
      });
    }
  }
}
```

**Điểm đáng chú ý:**

1. `state.update(...)` trả **một snapshot mới**; component không cần cập nhật từng Signal riêng biệt theo thứ tự phức tạp.
2. `computed` chỉ tính các giá trị trình bày; không tạo HTTP, không tự sửa `selectedId` và không phát side effect.
3. Event handler của template phát `action`, không tự tính trang, selection và danh sách ở nhiều nơi.
4. `OnPush` đọc Signals trong template; Angular theo dõi các lần đọc và đánh dấu view cho kiểm tra lại khi dữ liệu thay đổi theo cơ chế Signals/change detection.
5. Nếu phần chi tiết phải giữ một sản phẩm nằm ngoài trang hiện tại, `selected()` tìm trong **tập matching**, không chỉ `visiblePage()`, đúng với hợp đồng ở phần 2.
6. Template dùng `@for (...; track product.id)` để giữ nhận dạng DOM theo ID khi danh sách cập nhật, thay vì phụ thuộc vị trí và object reference.

Nếu bộ dữ liệu lớn, không nhất thiết lưu toàn bộ sản phẩm trong state component; có thể chỉ giữ filter/page/selectedId cục bộ, để dữ liệu do service/Store sở hữu. Tuy nhiên ranh giới xử lý selection và tập kết quả hợp lệ phải được thiết kế rõ để tránh state chắp vá.

## 10. Kiểm thử chuỗi từ DOM thay vì chỉ gọi reducer

Reducer đã đúng không có nghĩa **template và event binding** chắc chắn đúng. Ví dụ UI có thể gửi sai ID ở nút chọn, bind bộ lọc sai event hoặc bỏ qua lời gọi `dispatch` khi người dùng click.

Ta bổ sung **integration test của Angular component**: dùng `TestBed` tạo view, phát sự kiện DOM như người dùng, sau đó kiểm tra **kết quả quan sát được** lẫn bất biến state.

```ts
// product-picker.component.spec.ts
import { TestBed } from '@angular/core/testing';
import type { ComponentFixture } from '@angular/core/testing';
import { ProductPickerComponent } from './product-picker.component';

function buttonFor(
  fixture: ComponentFixture<ProductPickerComponent>,
  id: string,
): HTMLButtonElement | null {
  return fixture.nativeElement.querySelector(
    '[data-product-id="' + id + '"]',
  ) as HTMLButtonElement | null;
}

describe('ProductPickerComponent: chuỗi sự kiện qua DOM', () => {
  it('chọn, lọc, đổi trang, sửa dữ liệu và reset đúng thứ tự', () => {
    TestBed.configureTestingModule({
      imports: [ProductPickerComponent],
    });

    const fixture = TestBed.createComponent(ProductPickerComponent);
    fixture.detectChanges();

    const component = fixture.componentInstance;
    const input = fixture.nativeElement.querySelector(
      '#picker-query',
    ) as HTMLInputElement;
    const category = fixture.nativeElement.querySelector(
      '#picker-category',
    ) as HTMLSelectElement;

    expect(buttonFor(fixture, 'P02')).not.toBeNull();

    buttonFor(fixture, 'P02')!.click();
    fixture.detectChanges();
    expect(component.state().selectedId).toBe('P02');
    expect(fixture.nativeElement.querySelector('aside')).not.toBeNull();

    category.value = 'tech';
    category.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
    expect(component.state().selectedId).toBe('P02');
    expect(component.state().page).toBe(1);

    const next = fixture.nativeElement.querySelector(
      '#next-page',
    ) as HTMLButtonElement;
    next.click();
    fixture.detectChanges();
    expect(component.state().page).toBe(2);
    expect(buttonFor(fixture, 'P01')).toBeNull();
    expect(buttonFor(fixture, 'P05')).not.toBeNull();
    expect(component.state().selectedId).toBe('P02');

    buttonFor(fixture, 'P05')!.click();
    fixture.detectChanges();
    expect(component.state().selectedId).toBe('P05');

    input.value = 'sách';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();
    expect(component.state().page).toBe(1);
    expect(component.state().selectedId).toBeNull();
    expect(fixture.nativeElement.querySelector('aside')).toBeNull();
    expect(fixture.nativeElement.textContent).toContain('Không có kết quả');

    category.value = 'books';
    category.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
    expect(buttonFor(fixture, 'P04')).not.toBeNull();

    buttonFor(fixture, 'P04')!.click();
    fixture.detectChanges();
    expect(component.state().selectedId).toBe('P04');

    // Sự kiện dữ liệu thay đổi từ adapter/service:
    component.dispatch({
      type: 'catalogReplaced',
      products: [
        { id: 'P03', name: 'Sách Angular', category: 'books', price: 150_000 },
        { id: 'P06', name: 'Sách Signals', category: 'books', price: 170_000 },
      ],
    });
    fixture.detectChanges();
    expect(component.state().selectedId).toBeNull();
    expect(fixture.nativeElement.querySelector('aside')).toBeNull();
    expect(buttonFor(fixture, 'P06')).not.toBeNull();

    const reset = fixture.nativeElement.querySelector(
      '#reset-filters',
    ) as HTMLButtonElement;
    reset.click();
    fixture.detectChanges();

    expect(component.state().query).toBe('');
    expect(component.state().category).toBe('all');
    expect(component.state().products.map(p => p.id)).toEqual(['P03', 'P06']);
    expect(input.value).toBe('');
    expect(category.value).toBe('all');

    fixture.destroy();
  });
});
```

Helper `buttonFor` nhận `ComponentFixture<ProductPickerComponent>` và truy vấn nút theo ID ổn định. Mục tiêu của ví dụ là dùng DOM thực tế và test theo chuỗi, không phụ thuộc cách đặt tên method riêng của component.

### Những điều test DOM phát hiện thêm

- Nút P05 có được render thật trên trang 2 hay không.
- Nút P01 **không** còn trong DOM khi trang hiện hành là trang 2 của danh mục tech.
- Sự kiện `input`/`change` có đi tới đúng handler và mang giá trị hiện hành không.
- Panel chi tiết đóng khi selection trở thành không hợp lệ, thay vì chỉ có `detailsOpen = false` trong nội bộ.
- Dữ liệu được refresh vẫn tồn tại sau khi nhấn reset bộ lọc.

Không nên chỉ dùng `component.choose('P02')` trong tất cả integration test: cách đó bỏ qua template binding. Ngược lại, không cần test DOM cho mọi nhánh thuần túy của reducer; phần lớn tổ hợp nên được kiểm tra ở lớp nhanh, nhỏ và dễ chẩn đoán hơn.

## 11. Quy tắc chọn assertion: hành vi, bất biến và nguyên nhân đầu tiên

Một test dễ bị giòn (*brittle*) khi nó chụp toàn bộ DOM hoặc toàn bộ object state quá thường xuyên, kể cả những trường không liên quan tới yêu cầu đang kiểm tra.

Thay vào đó, chia assertion theo ba cấp:

| Cấp độ | Câu hỏi | Ví dụ assertion |
| --- | --- | --- |
| **Bất biến chung** | Có state không hợp lệ nào xuất hiện không? | `selectedId` luôn thuộc danh sách đã lọc, page nằm trong khoảng. |
| **Hành vi của bước** | Action này phải đổi/giữ điều gì? | Đổi category reset page; giữ selection nếu vẫn hợp lệ. |
| **Quan sát từ UI** | Người dùng thấy điều gì? | Có nút P05; không có P01 ở trang 2; không còn panel lỗi thời. |

Với mỗi bước trong chuỗi, kiểm tra đủ thông tin để **phát hiện lỗi sớm**, nhưng không assert những chi tiết nội bộ không thuộc hợp đồng. Ví dụ một refactor đổi tên class CSS không nên làm test hành vi thất bại nếu trang vẫn hoạt động đúng.

### Assertion sai chỗ có thể che bug

```ts
// Quá yếu: chỉ biết category mới đã được gán.
expect(component.state().category).toBe('books');

// Mạnh hơn: kiểm tra đồng thời các hệ quả nghiệp vụ.
expect(component.state().category).toBe('books');
expect(component.state().page).toBe(1);
expect(component.state().selectedId).toBeNull();
expect(component.state().detailsOpen).toBeFalse();
```

Khi viết một test mới, nên tự hỏi: “Nếu developer quên điều chỉnh **một state liên quan**, test này có đỏ không?” Nếu câu trả lời là không, test có thể mới kiểm tra setter chứ chưa kiểm tra chuyển trạng thái.

## 12. Biến chuỗi thành bảng tình huống để bao phủ nhiều nhánh

Không cần copy cả test dài khi muốn thêm kịch bản. Có thể tạo một hàm chạy các bước và so sánh **một snapshot ổn định** sau mỗi bước:

```ts
interface ExpectedView {
  readonly page: number;
  readonly visibleIds: readonly string[];
  readonly selectedId: string | null;
  readonly detailsOpen: boolean;
}

interface ScenarioStep {
  readonly name: string;
  readonly action: PickerAction;
  readonly expected: ExpectedView;
}

function viewOf(state: PickerState): ExpectedView {
  return {
    page: state.page,
    visibleIds: pageProducts(state).map(p => p.id),
    selectedId: state.selectedId,
    detailsOpen: state.detailsOpen,
  };
}

function runScenario(steps: readonly ScenarioStep[]): void {
  let current = initialPickerState();

  for (const step of steps) {
    current = reducePicker(current, step.action);
    assertPickerInvariant(current);
    expect(viewOf(current)).withContext(step.name).toEqual(step.expected);
  }
}
```

Đoạn này sử dụng các kiểu và helper đã định nghĩa trước. Trong test thực, giữ chúng trong module test hoặc import từ `picker-state`; **không copy hai định nghĩa `assertPickerInvariant` khác nhau** với hợp đồng lệch nhau.

```ts
it('giữ lựa chọn khi reorder nhưng bỏ khi mục bị xóa', () => {
  runScenario([
    {
      name: 'Chọn P02 ở trang đầu',
      action: { type: 'productClicked', id: 'P02' },
      expected: {
        page: 1,
        visibleIds: ['P01', 'P02'],
        selectedId: 'P02',
        detailsOpen: true,
      },
    },
    {
      name: 'Server trả cùng P02 với vị trí và giá mới',
      action: {
        type: 'catalogReplaced',
        products: [
          { id: 'P03', name: 'Sách Angular', category: 'books', price: 150_000 },
          { id: 'P02', name: 'Chuột mới', category: 'tech', price: 190_000 },
        ],
      },
      expected: {
        page: 1,
        visibleIds: ['P03', 'P02'],
        selectedId: 'P02',
        detailsOpen: true,
      },
    },
    {
      name: 'Server xóa P02',
      action: {
        type: 'catalogReplaced',
        products: [
          { id: 'P03', name: 'Sách Angular', category: 'books', price: 150_000 },
        ],
      },
      expected: {
        page: 1,
        visibleIds: ['P03'],
        selectedId: null,
        detailsOpen: false,
      },
    },
  ]);
});
```

**Lợi ích của `withContext(step.name)`:** khi test đỏ, kết quả cho biết bước xảy ra lỗi; không chỉ báo rằng hai array cuối cùng khác nhau. Với framework test không hỗ trợ `withContext`, có thể đưa tên bước vào thông báo assertion tương đương.

### Đừng viết kịch bản chỉ kiểm tra state cuối

```ts
// Yếu: một bug ở bước giữa có thể tự bị bước reset che mất.
let state = initialPickerState();
state = reducePicker(state, { type: 'productClicked', id: 'P02' });
state = reducePicker(state, { type: 'categoryChanged', category: 'books' });
state = reducePicker(state, { type: 'filtersReset' });
expect(state.selectedId).toBeNull(); // Pass dù selection sai ở bước books.
```

Test chuỗi không chỉ là “gọi nhiều method rồi kiểm tra một thuộc tính ở cuối”; nó là **dãy các trạng thái được xác minh tại đúng ranh giới**.

## 13. Kiểm thử mọi chuyển trạng thái hợp lệ: tổ hợp chuỗi ngắn

Một kịch bản được viết tay phản ánh luồng quan trọng nhất, nhưng còn nhiều đường đi khác. Khi reducer thuần và bộ action nhỏ, có thể **sinh các chuỗi ngắn xác định** để kiểm tra bất biến mà không phải ghi từng snapshot mong đợi.

```ts
it('giữ invariant cho mọi chuỗi 3 action trong tập mẫu', () => {
  const actions: readonly PickerAction[] = [
    { type: 'categoryChanged', category: 'books' },
    { type: 'categoryChanged', category: 'tech' },
    { type: 'queryChanged', query: 'sách' },
    { type: 'queryChanged', query: '' },
    { type: 'pageChanged', page: 2 },
    { type: 'productClicked', id: 'P02' },
    { type: 'detailsClosed' },
    { type: 'filtersReset' },
  ];

  for (const a of actions) {
    for (const b of actions) {
      for (const c of actions) {
        let state = initialPickerState();
        for (const action of [a, b, c]) {
          state = reducePicker(state, action);
          assertPickerInvariant(state);
        }
      }
    }
  }
});
```

Với 8 action mẫu và độ dài 3, test thử **8³ = 512 chuỗi**, mỗi chuỗi có 3 lần kiểm tra. Đây là bao phủ tổ hợp **giới hạn** chứ không phải chứng minh mọi hành vi trên mọi đầu vào.

Điều test này rất giỏi phát hiện:

- Page vượt phạm vi khi có các filter liên tiếp.
- Panel vẫn mở khi selection bị xóa.
- ID rơi ra khỏi tập lọc sau một tổ hợp action không lường trước.

Điều test này **không đủ** để phát hiện:

- Reducer luôn trả page 1 nhưng hợp đồng mong muốn chuyển trang 2.
- Nút DOM không phát action `productClicked`.
- GET A vẫn ghi đè GET B do subscription sai.
- Một thao tác bị gửi lên server hai lần.

Vì vậy, **invariant test + kịch bản có expected outcome + DOM test + async test** bổ sung cho nhau, không phải bốn bản sao kiểm tra cùng một thứ.

### Sinh dữ liệu ngẫu nhiên: cần seed và đường tái hiện

Property-based testing có thể tạo nhiều chuỗi action hoặc danh sách sản phẩm khác nhau. Khi dùng ngẫu nhiên:

- Cố định **seed** và in seed/kịch bản thất bại để tái hiện.
- Dùng thư viện có *shrinking* để thu nhỏ chuỗi gây lỗi, nếu được phép trong dự án.
- Không dựa vào `Math.random()` không seed hoặc đồng hồ thật làm chuẩn kết quả.
- Đảm bảo generator không tạo ra ID trùng khi hợp đồng yêu cầu ID duy nhất, trừ khi cố ý test dữ liệu không hợp lệ.

Một chuỗi ngẫu nhiên làm test lúc đỏ lúc xanh mà không lưu seed sẽ phản tác dụng. **Tính tái hiện** quan trọng hơn việc sinh thật nhiều test nhưng không gỡ lỗi được.

## 14. Chuyển sang dữ liệu HTTP: kiểm thử phải giữ cả trạng thái tải

Kịch bản từ phần 2 dùng danh sách **đã có sẵn**. Trong ứng dụng thực, sản phẩm có thể đến từ HTTP hoặc NgRx Store; một request mới thường đi qua nhiều trạng thái:

```text
query "chuột" -> loading("chuột") -> ready("chuột", [P02])
query "sách"  -> loading("sách")  -> ready("sách", [P03, P04])
query "khác" -> loading("khác") -> ready("khác", [])
query "lỗi"  -> loading("lỗi")  -> failed("lỗi", message)
```

**Không dùng `startWith([])` để giả làm kết quả server**. Danh sách rỗng `[]` sau HTTP thành công có ý nghĩa khác với “chưa có response”.

Trong một màn hình tải từ server, ta có thể biểu diễn trạng thái nguồn như sau:

```ts
type RemoteCatalog =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'failed'; query: string; message: string };
```

**Lưu ý về hợp đồng:** reducer đơn giản ở phần 6 là **bộ lọc trên một danh sách đã có**, nên nó kiểm tra tính hợp lệ của selection ngay sau khi query đổi. Nếu ứng dụng phải **giữ lựa chọn qua trạng thái loading** cho tới khi có danh sách mới được xác nhận, cần mở rộng state/transition để phân biệt nguồn đang tải và nguồn `ready`; không thể coi danh sách cũ là tập kết quả đã được server xác minh cho query mới.

Đây là một ví dụ vì sao ta phải định nghĩa **chuỗi tương tác đầy đủ và ngữ nghĩa từng trạng thái trước khi viết assertion**. Hai chính sách hợp lệ:

1. **Lựa chọn phụ thuộc bộ lọc hiện tại:** đổi query làm lựa chọn cũ mất hiệu lực ngay nếu không còn thuộc danh sách được lọc cục bộ.
2. **Giữ lựa chọn tạm qua tải mới:** trong `loading`/`failed` giữ ID như “ý định trước đó”, nhưng **không hiển thị sản phẩm cũ như dữ liệu của query mới**; chỉ xác minh membership lại khi `ready`.

Không pha trộn hai chính sách trong cùng test rồi coi đó là bug framework.

## 15. Xây pipeline RxJS kiểm thử được khi yêu cầu đến sai thứ tự

Ta tách nguồn input và hàm tải dữ liệu khỏi Angular component. Hàm `buildRemoteCatalog` nhận một luồng query và adapter HTTP để có thể kiểm thử bằng `TestScheduler` mà không cần server thật.

```ts
// remote-catalog.ts
import {
  Observable,
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';
import type { Product } from './picker-state';

export type RemoteCatalog =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'failed'; query: string; message: string };

export function buildRemoteCatalog(
  query$: Observable<string>,
  load: (query: string) => Observable<readonly Product[]>,
): Observable<RemoteCatalog> {
  return query$.pipe(
    map(query => query.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query === '') return of<RemoteCatalog>({ kind: 'idle' });

      return load(query).pipe(
        map((products): RemoteCatalog => ({
          kind: 'ready',
          query,
          products,
        })),
        catchError(() =>
          of<RemoteCatalog>({
            kind: 'failed',
            query,
            message: 'Không thể tải danh sách. Hãy thử lại.',
          }),
        ),
        startWith({ kind: 'loading', query } as RemoteCatalog),
      );
    }),
  );
}
```

**Hợp đồng chuyển trạng thái:**

- Mỗi query không rỗng tạo `loading(query)` trước khi có kết quả.
- Response trả thành công `[]` vẫn là `ready(query, [])`, không phải `failed`.
- Lỗi được bắt ở **inner request**, cho phép luồng query còn sống sau một lỗi.
- `switchMap` hủy inner đang theo dõi khi query **mới thực sự phát**, ngăn response lỗi thời cập nhật VM.
- `distinctUntilChanged` bỏ query trùng sau trim. Nếu cần “Thử lại” với query không đổi, phải thêm một reload trigger riêng.

### Marble test: query A bị thay bởi B

```ts
// remote-catalog.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { buildRemoteCatalog } from './remote-catalog';
import type { Product } from './picker-state';

describe('chuỗi bất đồng bộ: latest wins', () => {
  it('phát loading A/B nhưng chỉ dùng ready của B', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
      const queries$ = hot('-a---b------|', {
        a: 'chuột',
        b: 'sách',
      });
      const productA: Product = {
        id: 'P02', name: 'Chuột', category: 'tech', price: 200_000,
      };
      const productB: Product = {
        id: 'P03', name: 'Sách Angular', category: 'books', price: 150_000,
      };
      const requestA$ = cold('--------x|', { x: [productA] });
      const requestB$ = cold('--y|', { y: [productB] });

      const vm$ = buildRemoteCatalog(
        queries$,
        query => query === 'chuột' ? requestA$ : requestB$,
      );

      expectObservable(vm$).toBe('-l---m-y----|', {
        l: { kind: 'loading', query: 'chuột' },
        m: { kind: 'loading', query: 'sách' },
        y: { kind: 'ready', query: 'sách', products: [productB] },
      });

      expectSubscriptions(requestA$.subscriptions).toBe('-^---!');
      expectSubscriptions(requestB$.subscriptions).toBe('-----^--!');
    });
  });
});
```

Ở frame 1, A bắt đầu; frame 5, B tới khiến A được unsubscribe; frame 7, B trả kết quả. Kết quả A dự kiến đến frame 9 **không xuất hiện** trong VM. Test còn kiểm tra thời điểm đóng subscription, chứ không chỉ nhìn sản phẩm cuối.

**Giới hạn cần hiểu:** đây là việc hủy subscription ở phía client. Request HTTP đã gửi có thể vẫn được xử lý trên server. Với GET, chính sách “kết quả mới nhất thắng” thường phù hợp; không tự áp dụng ngữ nghĩa ấy cho lệnh POST tạo giao dịch.

### Marble test: sau lỗi vẫn xử lý query mới

```ts
it('failed A không làm chết luồng query khi người dùng chuyển sang B', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const queries$ = hot('-a---b------|', {
      a: 'chuột',
      b: 'sách',
    });
    const requestA$ = cold('--#', undefined, new Error('HTTP 503'));
    const productsB = [{
      id: 'P03', name: 'Sách Angular',
      category: 'books' as const, price: 150_000,
    }];
    const requestB$ = cold('--y|', { y: productsB });

    const vm$ = buildRemoteCatalog(
      queries$,
      query => query === 'chuột' ? requestA$ : requestB$,
    );

    expectObservable(vm$).toBe('-l-f-m-y----|', {
      l: { kind: 'loading', query: 'chuột' },
      f: {
        kind: 'failed',
        query: 'chuột',
        message: 'Không thể tải danh sách. Hãy thử lại.',
      },
      m: { kind: 'loading', query: 'sách' },
      y: { kind: 'ready', query: 'sách', products: productsB },
    });
  });
});
```

Test này nằm trong bộ import của `remote-catalog.spec.ts`. Nếu `catchError` đặt sai ở **ngoài `switchMap`** và chỉ trả `of(failed)` một lần, toàn chuỗi có thể hoàn tất sau lỗi A, làm B không bao giờ tải. Đây là lỗi **chuỗi tương tác** mà test “request lỗi thì có thông báo” đơn lẻ sẽ bỏ sót.

## 16. Kiểm thử HTTP ở Angular mà không chờ thời gian ngẫu nhiên

Sau khi logic RxJS đã được kiểm tra ở mức luồng, một integration test dùng `HttpTestingController` xác minh adapter `HttpClient` thực sự dừng request cũ:

```ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';
import { buildRemoteCatalog } from './remote-catalog';
import type { Product } from './picker-state';

describe('HTTP + chuỗi query', () => {
  it('hủy request A khi query chuyển B, rồi dùng dữ liệu B', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });

    const http = TestBed.inject(HttpClient);
    const backend = TestBed.inject(HttpTestingController);
    const queries$ = new Subject<string>();
    const states: string[] = [];

    const subscription = buildRemoteCatalog(
      queries$,
      query => http.get<readonly Product[]>('/api/products', {
        params: { q: query },
      }),
    ).subscribe(vm => states.push(
      vm.kind === 'idle' ? 'idle' : vm.kind + ':' + vm.query,
    ));

    queries$.next('chuột');
    const reqA = backend.expectOne(req =>
      req.url === '/api/products' && req.params.get('q') === 'chuột',
    );

    queries$.next('sách');
    expect(reqA.cancelled).toBeTrue();
    const reqB = backend.expectOne(req =>
      req.url === '/api/products' && req.params.get('q') === 'sách',
    );

    reqB.flush([{
      id: 'P03',
      name: 'Sách Angular',
      category: 'books',
      price: 150_000,
    }]);

    expect(states).toEqual([
      'loading:chuột',
      'loading:sách',
      'ready:sách',
    ]);

    subscription.unsubscribe();
    backend.verify({ ignoreCancelled: true });
  });
});
```

Trong ví dụ này, `Subject` được test gọi trực tiếp nên `queries$.next('sách')` phát **đồng bộ**; `switchMap` hủy request A ngay lúc nhận B. Nếu nguồn query đến từ `toObservable(signal)` hoặc có `debounceTime(250)` ở trước, **thời điểm unsubscribe có thể đến sau** lúc người dùng nhập. Test cần mô phỏng đúng nguồn và scheduler của ứng dụng, không đánh đồng hai trường hợp.

### Khi dữ liệu trả về phải đi vào local state

Nếu adapter phát `ready(query, products)` rồi component dispatch `catalogReplaced` vào reducer, cần bảo đảm **kết quả thuộc đúng query đang hiển thị**. Chỉ chuyển dữ liệu đã xác nhận, không dispatch `catalogReplaced([])` khi `loading`; nếu không, reducer sẽ nghĩ server đã trả thành công danh sách rỗng và xóa selection quá sớm.

Có thể dùng một quy tắc kiểm tra:

```ts
// Mẫu tại ranh giới adapter/component:
if (vm.kind === 'ready' && vm.query === currentQuery.trim()) {
  dispatch({ type: 'catalogReplaced', products: vm.products });
}
```

Đây là đoạn minh họa với `vm`, `currentQuery` và `dispatch` đã được định nghĩa. Nếu pipeline thực tế cho phép nhiều request song song, nên dùng thêm **requestId/version** để xác định kết quả mới nhất; chỉ so query có thể không đủ khi người dùng tìm A → B → A và request A cũ trở về muộn.

## 17. Kiểm thử tương tác với clock giả: debounce không có nghĩa hủy tức thời

Nhiều màn hình sử dụng `debounceTime(250)` để giảm request khi gõ. Có hai thời điểm khác nhau:

1. **Người dùng thay đổi input.** UI biết query hiện tại ngay.
2. **Nguồn đã debounce phát query mới.** `switchMap` lúc này mới nhận ý định tải khác và unsubscribe request cũ.

Vì vậy, nếu sản phẩm yêu cầu **ẩn dữ liệu cũ ngay khi người dùng gõ**, hãy kiểm tra trạng thái trình bày đối chiếu query hiện hành với query mà dữ liệu thuộc về, thay vì giả định `debounceTime` tự hủy request ngay ở event input.

```text
0 ms:   query = A, request A đang chờ
10 ms:  người dùng nhập B
10 ms:  UI có thể chuyển sang trạng thái "đang chờ bộ lọc B"
260 ms: debounce phát B -> switchMap unsubscribe A, bắt đầu GET B
...:    GET B trả dữ liệu, chỉ hiện kết quả có query B
```

Trong test có thể dùng `TestScheduler`/marbles để tạo thời gian ảo; hoặc `fakeAsync/tick` khi Angular test environment tương thích. **Không dùng `await sleep(300)`** để đoán request cũ chắc chắn đã bị hủy.

Một cấu trúc màn hình rõ nghĩa là:

```ts
type SearchView =
  | { kind: 'waiting'; query: string }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'failed'; query: string; message: string };
```

`waiting` có thể biểu diễn khoảng debounce trước request; `loading` biểu diễn request đang chạy. Không bắt buộc tách hai trạng thái trong mọi UI, nhưng nếu người dùng phải biết chính xác trạng thái mạng thì tách như vậy giúp test kiểm tra được **thời điểm** và **ý nghĩa** thay vì chỉ boolean `isLoading`.

## 18. Vòng đời component: chuỗi tương tác kết thúc ở destroy

Một chuỗi tương tác thực tế không chỉ có thao tác lọc và chọn. Người dùng có thể rời màn hình trong lúc một Observable còn hoạt động. Nếu component thủ công `subscribe()` vào `Subject` của root service mà quên unsubscribe, callback cũ có thể tiếp tục chạy.

Với dữ liệu chỉ cần hiển thị, nên dùng `AsyncPipe` hoặc `toSignal` trong injection context:

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Trong component với remoteVm$ đã định nghĩa:
readonly remote = toSignal(this.remoteVm$, {
  initialValue: { kind: 'idle' } as RemoteCatalog,
});
```

`toSignal` subscribe khi được tạo và mặc định dọn subscription theo vòng đời context. Nếu thực sự cần `subscribe()` để thực thi hành động, dùng `takeUntilDestroyed` với `DestroyRef`:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

constructor() {
  this.events$.pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(action => this.dispatch(action));
}
```

Đây là các member minh họa trong một component đã có `events$` và `dispatch`. Vị trí `takeUntilDestroyed` phải bao phủ cả pipeline/inner cần dọn; nếu dùng `switchMap`, đặt ở ranh giới cuối của pipeline để hủy toàn chuỗi theo vòng đời owner. Không gắn một subscription mới ở mỗi `effect` rerun rồi chỉ dựa vào `takeUntilDestroyed` khi component bị hủy: inner cũ vẫn có thể sống giữa các lần rerun; cần `onCleanup` hoặc điều phối bằng `switchMap`.

### Kiểm thử sau destroy

Không nên giữ component reference trong một service test rồi dùng memory snapshot để tuyên bố GC chắc chắn đã thu hồi nó. Nhưng có thể **xác minh teardown ở mức chức năng**: sau khi destroy, fake source không còn subscriber, không có callback mới hay request client tiếp tục thuộc về component.

Ví dụ một nguồn tùy biến đếm subscriber:

```ts
import { Observable, Subject } from 'rxjs';

class TrackedActions {
  private readonly source = new Subject<PickerAction>();
  active = 0;

  readonly actions$ = new Observable<PickerAction>(subscriber => {
    this.active += 1;
    const inner = this.source.subscribe(subscriber);
    return () => {
      inner.unsubscribe();
      this.active -= 1;
    };
  });

  emit(action: PickerAction): void {
    this.source.next(action);
  }
}
```

Với component tiêu thụ `actions$` bằng `takeUntilDestroyed` hoặc `toSignal`, test tạo/hủy component nhiều lần và assert `active === 0` sau mỗi lần destroy. Đó là kiểm chứng **subscription không tích lũy**, không phải chứng minh toàn bộ heap đã được giải phóng.

## 19. NgRx và Signals: local state có thể ở đâu?

Không bắt buộc mọi trạng thái component phải đưa lên NgRx Store. Nên phân biệt:

| Trạng thái | Owner thường phù hợp | Cách kiểm thử |
| --- | --- | --- |
| Trang đang xem, panel mở, query nháp, tab đang chọn | Component Signals hoặc một local state service theo scope | Chuỗi action/DOM, bất biến và lifecycle. |
| Sản phẩm lấy từ API dùng chung nhiều màn hình | Data service/cache hoặc NgRx Store | Kiểm thử API adapter, selectors và invalidation. |
| Giỏ hàng, phiên đăng nhập, quyền truy cập | Store/service toàn ứng dụng nếu nhiều feature cùng dùng | Chuỗi action + reducer/selector/effect tests. |
| Request GET theo filter hiện hành | RxJS/HttpClient, resource phù hợp phiên bản Angular | Marble test và HTTP test cho loading/error/cancellation. |

Reducer thuần `reducePicker` có hình thức gần với reducer NgRx nhưng không có nghĩa phải tạo Store toàn cục cho một ô tìm kiếm. Nếu state đã ở NgRx, cách kiểm thử **chuỗi tương tác** vẫn giữ nguyên về nguyên tắc:

```ts
// Pseudocode luồng hành động NgRx, không phải một bộ import tự chứa:
// filtersChanged({ category: 'books' })
// productSelected({ id: 'P03' })
// productsLoaded({ products: [/* ... */] })
// panelClosed()
//
// Sau từng action, kiểm tra selector:
// selectCurrentPage, selectSelectedProduct, selectDetailsOpen.
```

Sự khác biệt là **state được sở hữu ở đâu** và **điểm điều phối bất đồng bộ thuộc Effect hay component**. Bất biến nghiệp vụ (không chọn ID đã bị loại, trang hợp lệ) vẫn phải có một nguồn sự thật và một bộ chuyển trạng thái nhất quán.

## 20. Các lỗi kiểm thử thường gặp

### Lỗi 1: Mỗi `it()` chỉ kiểm tra một setter

Các test như “`setPage(2)` lưu page=2” không xác minh page có còn hợp lệ sau khi filter thay đổi. Cần ít nhất một test chuỗi có action liên tiếp cùng expected intermediate state.

### Lỗi 2: Chỉ assert trạng thái cuối sau reset

Reset thường đưa nhiều state về mặc định, che mất một state sai ở bước trước. Assert **sau từng action** và gắn tên bước vào thông báo.

### Lỗi 3: Test trực tiếp reducer nhưng không test event binding

Reducer đúng mà nút DOM phát sai ID vẫn làm ứng dụng sai. Có ít nhất một integration test đi qua hành động người dùng thật trong template.

### Lỗi 4: So sánh tất cả HTML hoặc class CSS ở mọi bước

Test thành giòn khi đổi layout. Ưu tiên ID ổn định, role/label và trạng thái người dùng quan sát được; chỉ snapshot rộng khi cần kiểm tra layout riêng.

### Lỗi 5: Trộn “trang hiện tại” với “toàn bộ tập kết quả”

Lựa chọn có thể thuộc tập kết quả nhưng không thuộc trang đang hiển thị. Chính sách giữ/xóa selection khi đổi trang phải được ghi rõ; không suy ra bằng `pageProducts.some(...)` nếu nghiệp vụ yêu cầu giữ xuyên trang.

### Lỗi 6: Dùng dữ liệu giả `[]` trong lúc HTTP chưa trả

`[]` sau response thành công khác `loading`. Gán rỗng giả có thể xóa selection và khiến test sai nghĩa.

### Lỗi 7: Chờ request bằng timer thật

`setTimeout(500)` có thể vừa chậm vừa flaky. Dùng `HttpTestingController`, `TestScheduler` hoặc clock giả theo nguồn đang điều khiển.

### Lỗi 8: Test random không lưu seed

Không tái hiện được chuỗi gây lỗi. Dùng danh sách action xác định trước, hoặc generator có seed và khả năng thu nhỏ trường hợp thất bại.

### Lỗi 9: Chỉ kiểm tra callback thành công, bỏ quên lỗi rồi thao tác tiếp

Một `catchError` đặt sai vị trí có thể làm toàn bộ stream kết thúc khi lần tải đầu lỗi. Test chuỗi `loading(A) → failed(A) → loading(B) → ready(B)` phát hiện điều đó.

### Lỗi 10: Kiểm tra HTTP cũ bị hủy ngay khi gọi `signal.set()`

Nếu ID đi qua `toObservable` hoặc debounce, hủy chỉ diễn ra khi event mới tới `switchMap`. Test phải phản ánh đúng scheduler; không suy luận từ thứ tự câu lệnh.

### Lỗi 11: Dùng `unsubscribe()` để kết luận thao tác server đã rollback

Hủy consumer và hủy giao dịch server là hai việc khác nhau. Test HTTP client không thay thế test idempotency/xác nhận kết quả nghiệp vụ.

### Lỗi 12: Lưu nhiều bản sao của state dẫn xuất

Nếu vừa có `selectedId` vừa có một WritableSignal `selectedProduct` độc lập, sau refetch hai giá trị dễ lệch. Dùng `computed`/selector suy ra object hiện hành từ ID và danh sách.

### Lỗi 13: Coi một snapshot DOM tăng/giảm là bằng chứng leak

Test teardown có thể chứng minh subscription đã đóng. Memory leak thực còn cần xem object bị giữ qua retaining paths; không nên nhầm hai loại chứng cứ.

## 21. Bài tập thực hành: tái hiện và sửa một lỗi chỉ xuất hiện sau nhiều bước

**Đề bài:** Ứng dụng Angular có 5 sản phẩm P01–P05 như bảng ở phần 2. Mỗi trang hiển thị tối đa 2 sản phẩm. Component hiện dùng các state độc lập: `query`, `category`, `page`, `selectedId`, `detailsOpen`. Khi đổi bộ lọc, code chỉ thay `query`/`category` mà không xem xét selection và page.

### Phần A — Viết red test cho code lỗi

1. Mở trang với filter `all` và page 1.
2. Click P02, xác minh panel chi tiết mở.
3. Đổi danh mục sang `books`; P02 không còn thuộc tập kết quả.
4. Assert `selectedId === null`, `detailsOpen === false` và `page === 1`.
5. Tối giản chuỗi còn gây lỗi và ghi rõ bug thuộc transition nào.

### Phần B — Sửa bằng reducer và kiểm thử chuỗi

1. Viết `PickerState`, `PickerAction` và `reducePicker` thuần, không sửa object state cũ.
2. Xây `matchingProducts`, `pageProducts` và `selectedProduct`.
3. Đưa các bất biến về trang, ID và panel vào một helper assertion.
4. Chạy chuỗi: click P02 → category tech → page 2 → click P05 → query sách → category books → click P04.
5. Thay dữ liệu bằng `[P03, P06]`, trong đó P06 là *Sách Signals*, giá 170.000 đ. Kiểm tra P04 không còn được chọn.
6. Nhấn reset, bảo đảm sản phẩm [P03, P06] còn trong state; không tự khôi phục năm sản phẩm ban đầu.

### Phần C — Kiểm thử DOM và bất đồng bộ

1. Tạo standalone component dùng `state = signal(...)` và `computed` cho view.
2. Test qua DOM: input, select, click sản phẩm, trang sau, nút reset.
3. Viết một luồng RxJS tải danh sách theo query với `switchMap`; giả lập A trả muộn hơn B và đảm bảo B mới được render.
4. Giả lập lỗi request A, sau đó người dùng nhập B; verify stream vẫn tiếp tục và không có state giả.
5. Thêm một lượt tải thành công trả `[]`; phân biệt `ready([])` với `loading`.
6. Khi component bị hủy trong lúc request còn chờ, xác nhận subscription phía client được dọn theo cơ chế sở hữu.

### Tự đối chiếu chuỗi chính

| Bước | Trang | Danh sách hiển thị | Lựa chọn | Chi tiết |
| --- | ---: | --- | --- | --- |
| Khởi tạo | 1 | P01, P02 | null | Đóng |
| Click P02 | 1 | P01, P02 | P02 | Mở |
| Chọn tech | 1 | P01, P02 | P02 | Mở |
| Trang 2 | 2 | P05 | P02 | Mở |
| Click P05 | 2 | P05 | P05 | Mở |
| Query “sách” (vẫn tech) | 1 | Rỗng | null | Đóng |
| Chọn books | 1 | P03, P04 | null | Đóng |
| Click P04 | 1 | P03, P04 | P04 | Mở |
| Cập nhật [P03, P06] | 1 | P03, P06 | null | Đóng |
| Reset bộ lọc | 1 | P03, P06 | null | Đóng |

**Câu hỏi tự đánh giá:** test nào sẽ bắt được bug nếu developer quên dọn `selectedId` sau khi lọc? Test nào sẽ bắt được việc DOM click không gọi `dispatch`? Test nào sẽ chứng minh response HTTP cũ không ghi đè mới? Ba câu hỏi đó cần **ba lớp bằng chứng bổ sung**, không thể trả lời bằng một assertion `expect(query()).toBe(...)`.

## 22. Checklist thiết kế một bộ kiểm thử theo chuỗi

1. **Viết quy tắc nghiệp vụ trước:** ID hợp lệ ở tập lọc hay trang hiện hành? Đổi trang có giữ lựa chọn? Khi reset có giữ dữ liệu không?
2. **Nhận diện state gốc:** query, category, page, selectedId, detailsOpen, dữ liệu có owner rõ ràng.
3. **Dẫn xuất, không nhân bản:** matching/pageItems/selectedProduct được tính thuần từ state.
4. **Đặt bất biến:** trang trong phạm vi, panel chỉ mở khi có selection, selection thuộc tập hợp hợp lệ.
5. **Xác định action:** không để template trực tiếp sửa nhiều state liên quan ở các đường đi khác nhau.
6. **Giữ transition nhất quán:** dùng reducer hoặc method thực hiện thay đổi có kiểm soát, tránh snapshot trung gian trái quy tắc.
7. **Test sau từng bước:** không chỉ chờ reset rồi kiểm tra state cuối.
8. **Phân lớp kiểm thử:** reducer unit tests, một số chuỗi DOM tests, async/race tests, lifecycle teardown tests.
9. **Kiểm tra ca sai:** click ID không hiển thị, page vượt giới hạn, danh sách rỗng, object mới cùng ID, response đến muộn.
10. **Phân biệt nguồn dữ liệu:** `loading` không phải `ready([])`, dữ liệu của query A không phải kết quả của B.
11. **Dùng scheduler có kiểm soát:** `TestScheduler`/`HttpTestingController`/clock giả thay cho sleep thật.
12. **Test tương thích refactor:** ưu tiên hành vi và bất biến thay vì phụ thuộc sâu vào private method hoặc cấu trúc HTML không liên quan.
13. **Không nhầm hủy:** unsubscribe client không chứng minh transaction server đã rollback.
14. **Giữ test tái hiện được:** tên bước, seed cố định khi fuzz, dữ liệu mẫu và thời điểm rõ ràng.

## 23. Tổng kết

Kiểm thử trạng thái cục bộ hiệu quả không dừng ở câu hỏi **“từng thuộc tính có đổi đúng không?”** mà phải hỏi **“sau chuỗi hành động, mọi thuộc tính còn nhất quán với nhau và với điều người dùng nhìn thấy không?”**

- Một **action** có thể tác động nhiều trường state; reducer thuần hoặc một ranh giới cập nhật thống nhất giúp giữ invariant.
- **Unit test** cho từng hàm vẫn hữu ích, nhưng **test chuỗi** cần xác nhận trạng thái trung gian sau từng bước, nhất là các quan hệ filter/page/selection/panel.
- **Angular Signals** cho phép giữ local state bằng một `signal` và dẫn xuất bằng `computed`, tránh cập nhật chồng chéo.
- **DOM integration test** phát hiện lỗi event binding mà reducer test không thể nhìn thấy.
- **RxJS TestScheduler** và **HttpTestingController** giúp kiểm tra response đến sai thứ tự, lỗi rồi tiếp tục và teardown client, không cần chờ thời gian ngẫu nhiên.
- **Bất biến** cùng **snapshot hành vi** bổ sung cho nhau: một bộ phát hiện trạng thái không hợp lệ, một bộ chứng minh tương tác thực sự đúng theo yêu cầu.

**Nguyên tắc cuối:** hãy kiểm thử những *hành trình thay đổi trạng thái* mà người dùng thực hiện, không chỉ các phép gán. Mỗi action phải để lại một state hợp lệ; mỗi chuỗi phải có kết quả quan sát được; và mỗi lỗi phải chỉ ra được bước đầu tiên làm sai hợp đồng của màn hình.
