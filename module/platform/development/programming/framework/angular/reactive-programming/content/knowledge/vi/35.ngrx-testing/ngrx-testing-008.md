# Sử dụng MockStore hoặc fake theo hợp đồng của consumer

> **Chương:** Kiểm thử NgRx  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một trang chi tiết đơn hàng trong Angular hiển thị dữ liệu NgRx và cho phép người dùng bấm “Tải lại”. Test của trang ấy cần trả lời hai câu hỏi: **màn hình phản ứng đúng với trạng thái mà Store đưa ra không?** và **click có phát đúng action không?** Nó **không nhất thiết** phải dựng reducer, Effects, HttpClient và backend thật. Ngược lại, nếu test đang chứng minh reducer thực sự chuyển `loading → success/error`, chỉ cung cấp một selector giả luôn trả success sẽ che mất bug.

Bài học so sánh hai lựa chọn thường gặp:

- **`MockStore`** của `@ngrx/store/testing` khi consumer thực sự phụ thuộc `Store`, `select`, `selectSignal`, `dispatch` hoặc selector identities.
- **Fake theo hợp đồng consumer** khi thành phần được test chỉ phụ thuộc một **facade/port** hẹp (ví dụ `vm: Signal<ProductPageVm>`, `load()`, `select(id)`). Fake có hành vi đúng hợp đồng ấy, không cần giả lập cả NgRx.

Điều cần nhớ: **test double được chọn theo ranh giới sở hữu trách nhiệm, không theo sở thích “mock càng nhiều càng nhanh”**. Bài có ví dụ Angular standalone, Signals, RxJS, NgRx selectors/actions, unit và integration tests, các lỗi mock thường gặp, 10 bài tập độc lập có đáp án.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định đúng **consumer** và tập thao tác nó kỳ vọng ở dependency.
2. Phân biệt `MockStore`, fake facade, spy/stub, real Store, `provideMockActions` và Mock HTTP.
3. Dùng `provideMockStore`, `MockStore.overrideSelector`, `setResult` và `refreshState` để kiểm thử component đọc selectors.
4. Dùng `initialState/setState` khi cần chạy **selector logic thật** trên giả lập state, và nhận biết trường hợp selector bị override khiến state mới không ảnh hưởng.
5. Kiểm thử `dispatch` action payload/intent mà không nhầm rằng một action dispatch trong MockStore đã chạy reducer/Effect.
6. Test cả consumer dùng `store.select(...)` + `AsyncPipe` lẫn `store.selectSignal(...)`.
7. Thiết kế fake typed facade có `Signal`, `Observable` và command methods đúng hợp đồng consumer; tránh fake toàn bộ `Store` bằng `as unknown as Store`.
8. Chọn đúng cấp kiểm thử cho selector, reducer, Effects, HTTP và UI integration.
9. Kiểm soát initial emissions, `distinctUntilChanged`, asynchronous scheduling, cleanup, state isolation giữa tests, authorization/scope/race.
10. Thiết kế test matrix và phát hiện false positives khi fake quá mức hoặc đổi MockStore state không đúng cách.

## 1. Consumer contract là gì?

Trong bài này, **consumer** là code đang được kiểm thử — ví dụ một component, directive, service/facade hoặc Effect. “Hợp đồng” là các giá trị và hành vi mà consumer **thực sự nhìn thấy và sử dụng** trên dependency.

Ví dụ hai component khác nhau:

~~~ts
// Consumer A phụ thuộc NgRx Store trực tiếp.
readonly vm = this.store.selectSignal(selectProductPageVm);

reload(): void {
  this.store.dispatch(productsReloadRequested());
}

// Consumer B chỉ biết một application port.
readonly vm = this.productPage.vm;

reload(): void {
  this.productPage.reload();
}
~~~

Consumer A biết `Store`, selector identity và action type. Consumer B chỉ cần `vm`, `reload()`. Test B không nhất thiết phải biết NgRx tồn tại.

### 1.1. Ba câu hỏi trước khi tạo test double

1. **Dependency nằm ở ranh giới nào?** `Store`, facade, API gateway, Router, timer hay server?
2. **Consumer gọi gì và chờ điều gì?** Signal đọc đồng bộ? Observable emits? Command void? Promise? Có error/completion/cancel contract không?
3. **Test định chứng minh điều gì?** DOM/interaction, selector transformation, reducer transition, Effect orchestration hay HTTP protocol?

Trả lời đủ ba câu hỏi trước khi chọn `MockStore` hoặc fake. Hai loại đều là test doubles, nhưng chúng tạo **độ trung thực khác nhau** ở những cấp trách nhiệm khác nhau.

### 1.2. Bảng chọn sơ bộ

| Consumer được test | Dependency nó sử dụng | Test double phù hợp | Phần không được chứng minh |
| --- | --- | --- | --- |
| Component đọc `selectSignal`, gọi `dispatch` | NgRx Store | `MockStore` + selector override + spy dispatch | Reducer/Effect thật |
| Component dùng `AsyncPipe` từ `store.select` | NgRx Store Observable | `MockStore` hoặc TestBed real Store | Backend/Effect |
| Component phụ thuộc facade có `vm` + `reload()` | Facade/port hẹp | Fake facade theo hợp đồng | Facade adapter NgRx |
| Facade triển khai bằng NgRx | Store/selectors | `MockStore` | Reducer, nếu chỉ spy dispatch |
| Selector/projector thuần | State object | Không cần MockStore | Angular DI/DOM |
| Reducer | State và Action | Không cần MockStore | Effects/HTTP |
| Effect | Actions$, Store selectors, API | `provideMockActions`, `MockStore`, fake API | End-to-end binding real reducer |
| Full feature flow | Store + Effects + HTTP | `provideStore`, `provideEffects`, `HttpTestingController` | Backend thật |

### 1.3. Không nhầm “hợp đồng consumer” với “test implementation details”

Một test UI đáng tin không cần biết reducer dùng `createReducer` hay `EntityAdapter`. Nó nên biết:

- Khi `vm.kind='loading'`, hiển thị tiến trình.
- Khi `vm.kind='ready'`, hiển thị sản phẩm được cung cấp.
- Khi `vm.kind='error'`, hiển thị thông báo.
- Khi người dùng nhấn “Tải lại”, phát đúng intent qua dependency.

Ngược lại, test reducer phải khẳng định business invariant và tính immutable; giả dữ liệu ViewModel ở UI không thay cho test ấy.

## 2. Một domain tối thiểu để dùng xuyên suốt

Ví dụ dùng trang sản phẩm trong tenant đang hoạt động. Mỗi bài thực hành cuối sẽ nói rõ dữ liệu độc lập, không cộng dồn giữa các case.

### 2.1. Domain và union ViewModel

~~~ts
// products.models.ts
export interface Product {
  id: string;
  name: string;
  priceCents: number;
  revision: number;
}

export type ProductPageVm =
  | { kind: 'idle' }
  | { kind: 'loading'; productId: string }
  | { kind: 'ready'; product: Product; refreshing: boolean }
  | { kind: 'missing'; productId: string }
  | { kind: 'error'; productId: string; message: string };

export const P42: Product = {
  id: 'P42',
  name: 'Sách RxJS',
  priceCents: 12500,
  revision: 7
};

export const P41: Product = {
  id: 'P41',
  name: 'Sách Angular',
  priceCents: 15000,
  revision: 4
};
~~~

`priceCents` là đơn vị cent để các phép tính nguyên dễ test, không dựa vào format tiền tệ theo locale. Type union giúp test tạo trạng thái hợp lệ mà không dùng các boolean mâu thuẫn như `loading=true, error!=null, product!=null` cùng lúc.

### 2.2. Actions biểu diễn intent

~~~ts
// products.actions.ts
import { createAction, props } from '@ngrx/store';

export const productPageOpened = createAction(
  '[Product Page] Opened',
  props<{ productId: string }>()
);

export const productsReloadRequested = createAction(
  '[Product Page] Reload Requested'
);

export const productSelected = createAction(
  '[Product Page] Selected',
  props<{ productId: string }>()
);

export const productLoadSucceeded = createAction(
  '[Products API] Load Succeeded',
  props<{ product: Product }>()
);

export const productLoadFailed = createAction(
  '[Products API] Load Failed',
  props<{ productId: string; message: string }>()
);
~~~

Action `productsReloadRequested()` không chứa payload: nó biểu diễn reload trang hiện hành, còn selection/context có thể được Effect đọc qua selector. Thiết kế khác có thể truyền `productId`, `scopeId` hay `requestId` nếu contract yêu cầu.

### 2.3. State và selectors thật

~~~ts
// products.selectors.ts
import {
  createFeatureSelector,
  createSelector
} from '@ngrx/store';

export interface ProductsState {
  selectedId: string | null;
  entities: Readonly<Record<string, Product>>;
  loading: boolean;
  error: string | null;
}

export const initialProductsState: ProductsState = {
  selectedId: null,
  entities: {},
  loading: false,
  error: null
};

export const selectProductsState =
  createFeatureSelector<ProductsState>('products');

export const selectSelectedId = createSelector(
  selectProductsState,
  state => state.selectedId
);

export const selectProductEntities = createSelector(
  selectProductsState,
  state => state.entities
);

export const selectProductPageVm = createSelector(
  selectProductsState,
  (state): ProductPageVm => {
    const id = state.selectedId;
    if (!id) return { kind: 'idle' };

    const product = state.entities[id];
    if (product) {
      return {
        kind: 'ready',
        product,
        refreshing: state.loading
      };
    }
    if (state.loading) return { kind: 'loading', productId: id };
    if (state.error) {
      return { kind: 'error', productId: id, message: state.error };
    }
    return { kind: 'missing', productId: id };
  }
);
~~~

Đây là selector mẫu đủ để luyện MockStore. Production có thể dùng NgRx EntityAdapter, per-entity request ID, tenant scope/tombstone và version guard; bài này tập trung **consumer contract và test doubles**, không gợi ý dùng state đơn giản này để thay thế modeling cần thiết trong ứng dụng lớn.

### 2.4. Cấu trúc trách nhiệm

~~~mermaid
flowchart LR
  UI["ProductPageComponent"] --> S["Store.selectSignal / dispatch"]
  S --> M["selectProductPageVm"]
  M --> ST["ProductsState"]
  S --> ACT["Actions"]
  ACT --> EFF["Effects + HTTP"]
  ACT --> RED["Reducer"]
  RED --> ST
  subgraph ConsumerTest["Component test"]
    UI
    S
    M
  end
~~~

Trong **MockStore test** ta thay Store selector output và giám sát action. Trong **real Store integration** ta giữ reducer/Effects và mock HTTP. Diagram chỉ nêu lớp trách nhiệm; không hàm ý component test phải chạy đủ tất cả đường đi mỗi lần.

## 3. Consumer trực tiếp dùng Store: ví dụ component

~~~ts
// product-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  standalone: true,
  selector: 'app-product-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let view = vm();

    @switch (view.kind) {
      @case ('idle') {
        <p>Chưa chọn sản phẩm.</p>
      }
      @case ('loading') {
        <p role="status">
          Đang tải {{ view.productId }}...
        </p>
      }
      @case ('ready') {
        <h1>{{ view.product.name }}</h1>
        <p>Mã: {{ view.product.id }}</p>
        <p>Giá (cent): {{ view.product.priceCents }}</p>
        @if (view.refreshing) {
          <p role="status">Đang làm mới dữ liệu...</p>
        }
      }
      @case ('missing') {
        <p role="status">
          Không tìm thấy {{ view.productId }}.
        </p>
      }
      @case ('error') {
        <p role="alert">{{ view.message }}</p>
      }
    }

    <button type="button" (click)="reload()">
      Tải lại
    </button>
  `
})
export class ProductPageComponent {
  private readonly store = inject(Store);

  readonly vm = this.store.selectSignal(selectProductPageVm);

  reload(): void {
    this.store.dispatch(productsReloadRequested());
  }
}
~~~

Hợp đồng consumer này gồm **một selector identity** `selectProductPageVm` đọc bằng `selectSignal` và **một command** `dispatch(productsReloadRequested())`. Component không gọi `HttpClient`, không phụ thuộc action success/error và không sửa EntityState.

### 3.1. Khi nào `MockStore` hợp lý?

Trong test riêng của component, ta muốn đưa các trạng thái `idle/loading/ready/missing/error` cho `vm` rồi kiểm tra template. Sử dụng `MockStore` tránh phải tạo Effects và HTTP. Chỉ cần xác nhận NgRx testing package đã tương thích với Angular/NgRx version đã khóa.

### 3.2. Khi nào `MockStore` **không đủ**?

Nếu test tuyên bố “click Tải lại gọi API đúng một lần, nhận 503 thì hiển thị error”, MockStore đơn thuần **không chạy reducer/Effects**. Component có thể dispatch đúng action nhưng pipeline Effect bị sai và test vẫn xanh. Khi đó cần ít nhất **Effect unit test** và **feature integration test** tương ứng.

## 4. `provideMockStore`: cung cấp đúng selector mà component đọc

### 4.1. Tạo fixture với selector override

~~~ts
// product-page.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { MockStore, provideMockStore } from '@ngrx/store/testing';

async function createPageWithVm(vm: ProductPageVm) {
  await TestBed.configureTestingModule({
    imports: [ProductPageComponent],
    providers: [
      provideMockStore({
        selectors: [
          {
            selector: selectProductPageVm,
            value: vm
          }
        ]
      })
    ]
  }).compileComponents();

  const store = TestBed.inject(MockStore);
  const fixture = TestBed.createComponent(
    ProductPageComponent
  );
  fixture.detectChanges();

  return { store, fixture };
}
~~~

`provideMockStore` đăng ký Store double vào Angular DI; nó không tạo một full NgRx runtime có real reducer và Effects. Khi consumer gọi `selectSignal(selectProductPageVm)`, selector có giá trị do test cung cấp theo cơ chế MockStore của phiên bản tương thích.

### 4.2. Test trạng thái loading

~~~ts
it('hiển thị loading theo selector contract', async () => {
  const { fixture } = await createPageWithVm({
    kind: 'loading',
    productId: 'P42'
  });

  expect(
    fixture.nativeElement
      .querySelector('[role="status"]')
      .textContent
  ).toContain('Đang tải P42');
  expect(fixture.nativeElement.querySelector('h1'))
    .toBeNull();
});
~~~

Test **không cần** dispatch `productPageOpened` và đợi Effect chạy, vì responsibility của component là render một ViewModel đã có.

### 4.3. Test trạng thái ready, không dùng HTTP mock thừa

~~~ts
it('render tên và giá từ ready ViewModel', async () => {
  const { fixture } = await createPageWithVm({
    kind: 'ready',
    product: P42,
    refreshing: false
  });

  expect(
    fixture.nativeElement.querySelector('h1')
      .textContent.trim()
  ).toBe('Sách RxJS');

  expect(
    fixture.nativeElement.textContent
  ).toContain('12500');
});
~~~

Nếu đổi `ProductPageVm` từ `priceCents` sang một format khác, test này chỉ bị ảnh hưởng ở **hợp đồng UI**, không bị ảnh hưởng bởi việc reducer chuyển sang EntityAdapter.

### 4.4. Test error/missing/refreshing

~~~ts
it('render lỗi thay vì sản phẩm rỗng', async () => {
  const { fixture } = await createPageWithVm({
    kind: 'error',
    productId: 'P42',
    message: 'Không thể tải sản phẩm.'
  });

  expect(
    fixture.nativeElement
      .querySelector('[role="alert"]')
      .textContent
  ).toContain('Không thể tải sản phẩm');
  expect(fixture.nativeElement.querySelector('h1'))
    .toBeNull();
});

it('hiển thị trạng thái làm mới khi đã có cache', async () => {
  const { fixture } = await createPageWithVm({
    kind: 'ready',
    product: P42,
    refreshing: true
  });

  expect(
    fixture.nativeElement.querySelector('h1')
      .textContent
  ).toContain(P42.name);
  expect(fixture.nativeElement.textContent)
    .toContain('Đang làm mới dữ liệu');
});
~~~

Những case này có thể tách thành từng `it` để TestBed teardown cô lập rõ. Nếu dùng table-driven tests, bảo đảm mỗi test tạo một TestBed mới và không tái sử dụng override selector hoặc mutable object vô tình.

### 4.5. Test dispatch command từ button

~~~ts
it('click Tải lại dispatch đúng action intent', async () => {
  const { fixture, store } = await createPageWithVm({
    kind: 'ready',
    product: P42,
    refreshing: false
  });

  // Jasmine style. Jest/Vitest dùng spyOn tương ứng.
  const dispatchSpy = spyOn(store, 'dispatch');

  const button = fixture.nativeElement.querySelector('button');
  button.click();

  expect(dispatchSpy).toHaveBeenCalledOnceWith(
    productsReloadRequested()
  );
});
~~~

Điều này chứng minh **click dẫn tới đúng action object**. Nó **không** chứng minh Effects có nghe action, có gửi GET hay reducer có chuyển `refreshing=true`. Không đặt tên test “reload API thành công” nếu nó chỉ spy dispatch.

### 4.6. Test không dispatch khi không có intent

~~~ts
it('render không tự dispatch Reload Requested', async () => {
  const { fixture, store } = await createPageWithVm({
    kind: 'idle'
  });
  const dispatchSpy = spyOn(store, 'dispatch');

  fixture.detectChanges();
  expect(dispatchSpy).not.toHaveBeenCalled();
});
~~~

Đây là assertion về consumer: render state idle không tự phát intent reload. Tuy nhiên spy được gắn **sau khi fixture đã tạo và detectChanges đầu tiên** trong helper, nên test không chứng minh “không dispatch trong constructor/initial render”. Nếu yêu cầu kiểm tra từ lúc khởi tạo, phải gắn spy **trước** khi tạo component (xem mục 8). Test scope phải khớp thời điểm gắn spy.

## 5. Thay đổi selector output trong cùng một test

Khi kiểm tra `loading → ready → error` theo thời gian, không nên tạo component mới cho mỗi trạng thái nếu mục tiêu là chứng minh **component đang mở** phản ứng đúng với dữ liệu cập nhật.

### 5.1. Dùng `overrideSelector` và `setResult/refreshState`

~~~ts
it('render lại khi MockStore selector thay output', async () => {
  await TestBed.configureTestingModule({
    imports: [ProductPageComponent],
    providers: [provideMockStore()]
  }).compileComponents();

  const store = TestBed.inject(MockStore);
  const selector = store.overrideSelector(
    selectProductPageVm,
    { kind: 'loading', productId: 'P42' } as ProductPageVm
  );

  const fixture = TestBed.createComponent(
    ProductPageComponent
  );
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('Đang tải P42');

  selector.setResult({
    kind: 'ready',
    product: P42,
    refreshing: false
  });
  store.refreshState();
  fixture.detectChanges();

  expect(fixture.nativeElement.querySelector('h1')
    .textContent.trim()).toBe('Sách RxJS');

  store.resetSelectors();
});
~~~

`selector.setResult(...)` thay **kết quả memoized của selector**. `store.refreshState()` yêu cầu MockStore phát trạng thái để các consumers có cơ hội reevaluate selector. `fixture.detectChanges()` đồng bộ DOM sau khi Signal/Observable đã nhận giá trị.

Các API và đường phát cụ thể của `selectSignal` phụ thuộc bản NgRx/Angular đã khóa; trên một setup có scheduling thêm, có thể dùng `await fixture.whenStable()` trước assertion DOM nếu đã hiểu pending tasks. Không dùng `setTimeout(50)` để “đợi MockStore”.

### 5.2. Vì sao `setResult` riêng có thể chưa đủ?

Nếu đã có subscriber Signal/Observable, chỉ đổi một giá trị nội bộ của memoized selector **không** nhất thiết khiến Store phát một state notification mới. Không có notification, consumer có thể vẫn giữ kết quả trước đó.

~~~ts
selector.setResult(nextVm);
// Thiếu MockStore.refreshState():
// Không nên khẳng định component đã nhận nextVm.
~~~

Vì vậy khi muốn chủ động thay output selector trong một test, thông thường theo cặp:

~~~ts
selector.setResult(nextVm);
store.refreshState();
fixture.detectChanges();
~~~

### 5.3. Bất biến quan trọng: output phải là *giá trị khác* khi cần phát

Nhiều đường `Store.select` có ngữ nghĩa bỏ emission trùng (chẳng hạn `distinctUntilChanged` theo equality phù hợp). Nếu set selector sang **cùng object reference**, test không nên mặc định Observable emit lại.

~~~ts
const readyVm: ProductPageVm = {
  kind: 'ready',
  product: P42,
  refreshing: false
};

selector.setResult(readyVm);
store.refreshState();

selector.setResult(readyVm);
store.refreshState();
// Không nên yêu cầu "hai emissions" chỉ vì refresh hai lần.
~~~

Nếu UI cần thay đổi nested field, dùng **immutable next value** thay vì mutate object đang cache:

~~~ts
selector.setResult({
  kind: 'ready',
  product: { ...P42, name: 'Sách RxJS nâng cao' },
  refreshing: false
});
store.refreshState();
~~~

### 5.4. Reset selectors để test không rò sang test khác

`MockStore.resetSelectors()` giúp dọn override được đặt trong test, và TestBed teardown hủy injector/component. Nếu cùng suite dùng root service singleton hoặc mock module scope, đặc biệt cần tránh chia sẻ selector override qua tests.

Một pattern phù hợp:

~~~ts
let store: MockStore;

beforeEach(() => {
  TestBed.configureTestingModule({
    providers: [provideMockStore()]
  });
  store = TestBed.inject(MockStore);
});

afterEach(() => {
  store.resetSelectors();
});
~~~

Nếu unit test còn tạo EffectRef, fake timers, Subject hoặc HTTP mocks, cleanup **cả những nguồn đó**, không nghĩ resetSelectors đủ dọn mọi resource.

## 6. `setState` hay `overrideSelector`?

Hai kỹ thuật có mục đích khác nhau.

| Kỹ thuật | Test điều gì? | Tác động tới selectors |
| --- | --- | --- |
| `overrideSelector(selectVm, value)` | Consumer phản ứng với giá trị selector cung cấp | Không chạy logic projector thật của selector đó |
| `setResult` + `refreshState` | Consumer phản ứng qua nhiều output | Giá trị selector bị ép theo test |
| `provideMockStore({initialState})` | Consumer kết hợp với real selector trên state giả | Chạy selector thật nếu chưa override |
| `store.setState(nextState)` | Consumer thay đổi output khi real state mới | Chạy selector thật nếu chưa override |
| Real `provideStore({products:reducer})` | Reducer + selectors theo dispatch | Không còn chỉ là mock Store |

### 6.1. Khi dùng `setState` để kiểm tra real selectors

~~~ts
it('real selector phản ứng với feature state mới', async () => {
  await TestBed.configureTestingModule({
    imports: [ProductPageComponent],
    providers: [
      provideMockStore({
        initialState: {
          products: {
            ...initialProductsState,
            selectedId: 'P42',
            loading: true
          }
        }
      })
    ]
  }).compileComponents();

  const store = TestBed.inject(MockStore);
  const fixture = TestBed.createComponent(
    ProductPageComponent
  );
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('Đang tải P42');

  store.setState({
    products: {
      selectedId: 'P42',
      entities: { P42 },
      loading: false,
      error: null
    }
  });
  fixture.detectChanges();

  expect(fixture.nativeElement.querySelector('h1')
    .textContent.trim()).toBe('Sách RxJS');
});
~~~

NgRx selector projector `selectProductPageVm` thật được chạy trên dữ liệu State do test đặt. Điều này bắt được một số lỗi mapping selectors mà test override ViewModel bỏ qua, nhưng vẫn **không có reducer/Effect** tự chạy vì `setState` là thao tác test double.

### 6.2. Khi selector đã override, `setState` có thể không làm điều bạn nghĩ

~~~ts
store.overrideSelector(selectProductPageVm, {
  kind: 'loading',
  productId: 'P42'
});

store.setState({
  products: {
    selectedId: 'P42',
    entities: { P42 },
    loading: false,
    error: null
  }
});

// selectProductPageVm vẫn có thể trả forced loading,
// vì selector projector đã bị override.
~~~

Đừng dùng `setState` để cố đổi kết quả selector **đang bị override** mà không reset override hoặc gọi `setResult` tương ứng. Tương tự, đừng vừa override một selector cấp cha, vừa mong selector cấp con recompute theo state thật.

### 6.3. Chọn theo tiêu chí kiểm thử

- **Chỉ test HTML/interaction:** override `selectProductPageVm` bằng từng case rõ ràng.
- **Test component và selector mapping:** dùng `initialState/setState` để chạy real selectors.
- **Test selector business logic:** unit test `projector` riêng sẽ gọn hơn.
- **Test action→reducer→selector:** dùng real Store integration, không `setState` để giả vờ reducer đúng.

Không có chiến lược nào đúng cho tất cả tests. Test đôi khi cần **vài lớp với độ trung thực khác nhau** để cân bằng tốc độ và độ tin cậy.

## 7. Consumer dùng Observable: hợp đồng emissions và `AsyncPipe`

Không phải mọi Angular component đọc Store bằng `selectSignal`. Nhiều dự án vẫn dùng `store.select(selectVm)` và `AsyncPipe`; đối với consumer này, **thời điểm subscribe và emissions** là một phần hợp đồng.

### 7.1. Component Observable-based

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-product-summary',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as vm) {
      @switch (vm.kind) {
        @case ('ready') {
          <strong>{{ vm.product.name }}</strong>
        }
        @case ('loading') {
          <span role="status">Đang tải...</span>
        }
        @case ('error') {
          <span role="alert">{{ vm.message }}</span>
        }
        @default {
          <span>Không có sản phẩm.</span>
        }
      }
    }
  `
})
export class ProductSummaryComponent {
  private readonly store = inject(Store);
  readonly vm$ = this.store.select(selectProductPageVm);
}
~~~

`AsyncPipe` chịu trách nhiệm subscribe/unsubscribe theo lifetime view; không cần component tự gọi `subscribe` để đẩy giá trị vào writable Signal khác.

### 7.2. Test output selector thay đổi

~~~ts
it('AsyncPipe phản ứng với MockStore selector update',
  async () => {
    await TestBed.configureTestingModule({
      imports: [ProductSummaryComponent],
      providers: [provideMockStore()]
    }).compileComponents();

    const store = TestBed.inject(MockStore);
    const selector = store.overrideSelector(
      selectProductPageVm,
      { kind: 'loading', productId: 'P42' } as ProductPageVm
    );
    const fixture = TestBed.createComponent(
      ProductSummaryComponent
    );

    fixture.detectChanges();
    expect(fixture.nativeElement.textContent)
      .toContain('Đang tải');

    selector.setResult({
      kind: 'ready',
      product: P42,
      refreshing: false
    });
    store.refreshState();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Sách RxJS');
  }
);
~~~

Test này còn kiểm chứng binding `AsyncPipe`, không chỉ selector result thuần. Nhưng nó **không chứng minh** stream HTTP phía Effect có phát `productLoadSucceeded` hay không.

### 7.3. Initial emission: `BehaviorSubject` khác `Subject` trong fake

Nếu consumer được thiết kế với hợp đồng “luôn có ViewModel hiện hành ngay khi subscribe”, fake facade dùng:

~~~ts
import { BehaviorSubject } from 'rxjs';

const state = new BehaviorSubject<ProductPageVm>({
  kind: 'idle'
});
const vm$ = state.asObservable();
~~~

`BehaviorSubject` phát **current value** cho subscriber mới. Một `Subject` thông thường không replay giá trị đã phát trước subscription.

Sai giả lập:

~~~ts
const vm$ = new Subject<ProductPageVm>();
vm$.next({ kind: 'ready', product: P42, refreshing: false });

// Component subscribe sau đó: không thấy event trên!
~~~

Nếu consumer thật phụ thuộc “current state stream”, dùng fake Subject có thể tạo test fail giả, hoặc giấu lỗi nếu test chỉ subscribe sau các thao tác đặc biệt.

### 7.4. Không mặc định Store emissions sẽ phát lại cùng object

NgRx `select` thường có distinct emission semantics; `BehaviorSubject.next(sameObject)` có thể phát thêm lần mà real selector sẽ bỏ qua. Fake muốn mô phỏng đúng ngữ nghĩa consumer có thể dùng `distinctUntilChanged` và immutable updates:

~~~ts
import {
  BehaviorSubject,
  distinctUntilChanged
} from 'rxjs';

const subject = new BehaviorSubject<ProductPageVm>({
  kind: 'idle'
});
const vm$ = subject.pipe(distinctUntilChanged());
~~~

Với object, `distinctUntilChanged` mặc định so tham chiếu. Nếu production selector dùng custom equality/selector memoization khác, test cần định nghĩa **hợp đồng giá trị** mà consumer được phép dựa vào, không mù quáng giả tất cả emissions như nhau.

## 8. Spy dispatch: đúng thời điểm và đúng ý nghĩa

### 8.1. Spy trước hay sau component creation?

Nếu component dispatch `productPageOpened` trong constructor hoặc `ngOnInit`, gắn spy sau `createComponent/fixture.detectChanges` sẽ bỏ qua action đầu.

~~~ts
it('bắt action phát trong ngOnInit', async () => {
  await TestBed.configureTestingModule({
    imports: [AutoOpenProductComponent],
    providers: [provideMockStore({
      selectors: [{
        selector: selectProductPageVm,
        value: { kind: 'idle' } as ProductPageVm
      }]
    })]
  }).compileComponents();

  const store = TestBed.inject(MockStore);
  const dispatchSpy = spyOn(store, 'dispatch');

  const fixture = TestBed.createComponent(
    AutoOpenProductComponent
  );
  fixture.detectChanges();

  expect(dispatchSpy).toHaveBeenCalledWith(
    productPageOpened({ productId: 'P42' })
  );
});
~~~

`AutoOpenProductComponent` là một consumer minh họa có lifecycle như sau:

~~~ts
import { Component, inject, OnInit } from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  standalone: true,
  template: `<p>Product P42</p>`
})
export class AutoOpenProductComponent implements OnInit {
  private readonly store = inject(Store);
  ngOnInit(): void {
    this.store.dispatch(
      productPageOpened({ productId: 'P42' })
    );
  }
}
~~~

Ví dụ cần khai báo class component trước test trong file thực tế; thứ tự trình bày giải thích **vì sao phải spy trước thời điểm action được dispatch**.

### 8.2. Assert action object, không assert implementation call chain

~~~ts
expect(dispatchSpy).toHaveBeenCalledWith(
  productSelected({ productId: 'P41' })
);
~~~

Nếu user click “Chọn P41”, contract của consumer là phát action đúng type/payload. Không cần assert rằng component gọi một private method tên `_internalDispatchWrapper`; tên method nội bộ có thể đổi mà hành vi vẫn đúng.

### 8.3. Không biến spy dispatch thành bằng chứng state đã đổi

~~~ts
store.dispatch(productSelected({ productId: 'P41' }));
expect(store.selectSignal(selectSelectedId)()).toBe('P41');
// SAI nếu test giả định MockStore đã chạy reducer.
~~~

`MockStore.dispatch` không thực thi reducer như một Store đầy đủ. Nếu state phải đổi, **test tự cung cấp output mới** bằng `setState` hoặc selector override; còn nếu mục tiêu là transition thực do action, dùng real reducer/Store integration.

### 8.4. Spy có thể chặn implementation cần thiết trong integration

Ở một test dùng real Store, `spyOn(store,'dispatch')` mặc định có thể không gọi implementation gốc (tùy spy API). Nếu bạn vừa spy vừa kỳ vọng reducer thay state, test có thể không chuyển. Khi cần đếm action **và** để reducer thật xử lý, dùng spy strategy `and.callThrough()` của Jasmine, hoặc công cụ tương đương của runner; tránh đoán default.

~~~ts
// Jasmine khi test real Store:
const dispatchSpy = spyOn(store, 'dispatch').and.callThrough();
store.dispatch(productSelected({ productId: 'P41' }));
// Reducer vẫn được phép chạy.
~~~

Với `MockStore`, `callThrough()` không biến mock thành real reducer.

## 9. Fake facade/port theo hợp đồng của consumer

Nếu UI **không cần biết NgRx**, có thể tránh phụ thuộc trực tiếp vào selector identities/actions. Một facade/port định nghĩa “những gì trang sản phẩm cần” và adapter NgRx triển khai chúng.

### 9.1. Port chỉ khai báo đầu vào/đầu ra của consumer

~~~ts
// product-page.port.ts
import { Injectable, Signal } from '@angular/core';

@Injectable()
export abstract class ProductPagePort {
  abstract readonly vm: Signal<ProductPageVm>;
  abstract reload(): void;
  abstract select(productId: string): void;
}
~~~

Đây là **hợp đồng hẹp**, không có `select(selector)` tổng quát, không có `dispatch(action: Action)`, không expose `MockStore`. Consumer chỉ được đọc ViewModel và gọi hai intents.

### 9.2. Adapter sản xuất dùng NgRx bên trong

~~~ts
// ngrx-product-page.adapter.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Injectable()
export class NgRxProductPageAdapter extends ProductPagePort {
  private readonly store = inject(Store);

  readonly vm = this.store.selectSignal(selectProductPageVm);

  reload(): void {
    this.store.dispatch(productsReloadRequested());
  }

  select(productId: string): void {
    this.store.dispatch(productSelected({ productId }));
  }
}
~~~

Adapter là nơi ánh xạ port → NgRx selectors/actions. Component không bị ràng buộc vào Store. App có thể đăng ký port ở root/route tùy owner:

~~~ts
{
  provide: ProductPagePort,
  useClass: NgRxProductPageAdapter
}
~~~

Lưu ý scope providers: nếu adapter dùng root Store nhưng port được provide mỗi component, bạn sẽ có adapter instance per component, không nhất thiết là vấn đề; nhưng cần xác định owner nếu adapter có subscriptions hoặc cache.

### 9.3. Component chỉ dùng port

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';

@Component({
  selector: 'app-product-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let state = vm();
    @switch (state.kind) {
      @case ('ready') {
        <h2>{{ state.product.name }}</h2>
      }
      @case ('loading') {
        <p role="status">Đang tải...</p>
      }
      @case ('error') {
        <p role="alert">{{ state.message }}</p>
      }
      @default {
        <p>Không có dữ liệu.</p>
      }
    }

    <button type="button" (click)="reload()">
      Làm mới
    </button>
    <button type="button" (click)="selectP41()">
      Chọn P41
    </button>
  `
})
export class ProductPanelComponent {
  private readonly page = inject(ProductPagePort);
  readonly vm = this.page.vm;

  reload(): void {
    this.page.reload();
  }

  selectP41(): void {
    this.page.select('P41');
  }
}
~~~

Component không biết `selectProductPageVm`, `productsReloadRequested`, `Store` hoặc `MockStore`. Khi đổi NgRx sang local Signals service, component không cần đổi nếu port contract được giữ.

## 10. Fake facade: typed, nhỏ và có thể điều khiển

### 10.1. Fake implements đúng port

~~~ts
// fake-product-page.port.ts
import { Signal, signal } from '@angular/core';

export class FakeProductPagePort
  implements ProductPagePort {

  private readonly state = signal<ProductPageVm>({
    kind: 'idle'
  });

  readonly vm: Signal<ProductPageVm> =
    this.state.asReadonly();

  reloadCalls = 0;
  readonly selectedIds: string[] = [];

  setVm(next: ProductPageVm): void {
    this.state.set(next);
  }

  reload(): void {
    this.reloadCalls += 1;
  }

  select(productId: string): void {
    this.selectedIds.push(productId);
  }
}
~~~

Fake không xây một Store thu nhỏ, không cần `ActionReducerMap`, không biết EntityAdapter. Nó chỉ cung cấp **đúng những thao tác consumer gọi** và một cơ chế test điều khiển ViewModel.

### 10.2. Test render không có NgRx test provider

~~~ts
it('port fake đưa ready ViewModel vào component', async () => {
  const fake = new FakeProductPagePort();
  fake.setVm({
    kind: 'ready',
    product: P42,
    refreshing: false
  });

  await TestBed.configureTestingModule({
    imports: [ProductPanelComponent],
    providers: [
      { provide: ProductPagePort, useValue: fake }
    ]
  }).compileComponents();

  const fixture = TestBed.createComponent(
    ProductPanelComponent
  );
  fixture.detectChanges();

  expect(
    fixture.nativeElement.querySelector('h2')
      .textContent.trim()
  ).toBe('Sách RxJS');
});
~~~

Không cần `provideMockStore`, vì consumer không inject Store. Cấp `provideMockStore` ở test này là dependency thừa và dễ khiến thiết kế “port nhưng lại biết Store” mập mờ.

### 10.3. Test interaction qua command contract

~~~ts
it('nút UI gọi đúng hai intents của port', async () => {
  const fake = new FakeProductPagePort();
  await TestBed.configureTestingModule({
    imports: [ProductPanelComponent],
    providers: [
      { provide: ProductPagePort, useValue: fake }
    ]
  }).compileComponents();

  const fixture = TestBed.createComponent(
    ProductPanelComponent
  );
  fixture.detectChanges();
  const buttons =
    fixture.nativeElement.querySelectorAll('button');

  buttons[0].click();
  buttons[1].click();

  expect(fake.reloadCalls).toBe(1);
  expect(fake.selectedIds).toEqual(['P41']);
});
~~~

Test không khẳng định `productSelected` action tồn tại. Đó là trách nhiệm của **adapter contract test**, không phải component port consumer.

### 10.4. Test fake cập nhật Signal mà UI đang subscribe

~~~ts
it('fake cập nhật state sau khi component được tạo', async () => {
  const fake = new FakeProductPagePort();
  await TestBed.configureTestingModule({
    imports: [ProductPanelComponent],
    providers: [
      { provide: ProductPagePort, useValue: fake }
    ]
  }).compileComponents();

  const fixture = TestBed.createComponent(
    ProductPanelComponent
  );
  fixture.detectChanges();

  fake.setVm({ kind: 'loading', productId: 'P42' });
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('Đang tải');

  fake.setVm({
    kind: 'ready',
    product: P42,
    refreshing: false
  });
  fixture.detectChanges();
  expect(fixture.nativeElement.querySelector('h2')
    .textContent.trim()).toBe(P42.name);
});
~~~

Một Signal đọc được từ port giúp Angular tracking cập nhật OnPush component khi value đổi. Ở test cần kiểm soát DOM, `fixture.detectChanges()` cung cấp render boundary; trong Angular testing setup có async scheduling bổ sung, dùng stability API phù hợp version thay vì sleep.

## 11. Adapter contract test: nối facade vào Store đúng action/selector

Nếu component test chỉ dùng fake port, cần một lớp test khác chứng minh `NgRxProductPageAdapter` **thực sự triển khai port** bằng đúng selector/action. Nếu bỏ lớp này, adapter có thể dispatch sai action trong khi toàn bộ UI tests vẫn xanh.

### 11.1. Test đọc selector theo hợp đồng

~~~ts
it('NgRx adapter cung cấp ViewModel từ selector', () => {
  TestBed.configureTestingModule({
    providers: [
      NgRxProductPageAdapter,
      provideMockStore({
        selectors: [{
          selector: selectProductPageVm,
          value: {
            kind: 'ready',
            product: P42,
            refreshing: false
          } as ProductPageVm
        }]
      })
    ]
  });

  const adapter = TestBed.inject(NgRxProductPageAdapter);
  expect(adapter.vm()).toEqual({
    kind: 'ready',
    product: P42,
    refreshing: false
  });
});
~~~

Adapter test được quyền biết `selectProductPageVm` vì nó **chịu trách nhiệm ánh xạ** NgRx → port. Test component sử dụng port thì không cần.

### 11.2. Test mapping command

~~~ts
it('NgRx adapter ánh xạ reload/select sang actions', () => {
  TestBed.configureTestingModule({
    providers: [
      NgRxProductPageAdapter,
      provideMockStore({
        selectors: [{
          selector: selectProductPageVm,
          value: { kind: 'idle' } as ProductPageVm
        }]
      })
    ]
  });

  const store = TestBed.inject(MockStore);
  const dispatchSpy = spyOn(store, 'dispatch');
  const adapter = TestBed.inject(NgRxProductPageAdapter);

  adapter.reload();
  adapter.select('P41');

  expect(dispatchSpy.calls.allArgs()).toEqual([
    [productsReloadRequested()],
    [productSelected({ productId: 'P41' })]
  ]);
});
~~~

Đây là điểm hợp lý để kiểm tra NgRx action type/payload. Không nên nhân đôi cùng assertions ấy vào tất cả test của `ProductPanelComponent`.

### 11.3. Contract không chỉ là method signature

`ProductPagePort.vm` còn có semantics:

- Luôn cung cấp **trạng thái hiện hành** theo `Signal<ProductPageVm>`, không cần subscribe để có initial value.
- Dữ liệu `ready` có Product hợp lệ; `error` có message; `loading` có productId.
- Khi `setVm` hoặc Store selector thay output, component đọc snapshot mới.
- Command `reload()` có nghĩa **request reload**, không giả định synchronous HTTP success.
- `select(productId)` chấp nhận ID theo policy (validation thuộc consumer hay adapter phải được mô tả rõ).

Nếu fake thực hiện `reload()` bằng cách tự động đặt `vm=ready`, trong khi port thật chỉ dispatch intent và có thể chuyển loading/error bất đồng bộ, fake đã **làm sai hợp đồng quan sát** và che các tình huống failure.

### 11.4. Một contract matrix giữa fake và adapter

| Hợp đồng | Fake port | NgRx adapter |
| --- | --- | --- |
| Đọc initial ViewModel | `signal(initialVm)` | `store.selectSignal(selector)` |
| Cập nhật ViewModel | Test gọi `fake.setVm(next)` | Store/selector output đổi |
| Reload intent | Lưu `reloadCalls` | Dispatch `productsReloadRequested` |
| Select intent | Lưu ID trong array | Dispatch `productSelected` |
| Không tự khẳng định HTTP success | Không set ready từ `reload()` | Chỉ dispatch, Effect xử lý |
| Cleanup | Signal state owner theo test | Injector/Store ownership |

Điểm bắt buộc là **hành vi được consumer quan sát tương đồng**, không phải fake và production có cùng implementation.

## 12. Fake Observable port và cancellation theo hợp đồng

Một số consumer không đọc `Signal`; họ cần stream `vm$: Observable<ProductPageVm>`. Khi đó fake phải mô phỏng **semantics của stream**, không chỉ có cùng tên property.

### 12.1. Port Observable riêng

~~~ts
import { Observable } from 'rxjs';

export abstract class ProductStreamPort {
  abstract readonly vm$: Observable<ProductPageVm>;
  abstract refresh(): void;
}
~~~

Fake tối thiểu cho “current-state stream”:

~~~ts
import { BehaviorSubject, Observable } from 'rxjs';

export class FakeProductStreamPort
  implements ProductStreamPort {

  private readonly state = new BehaviorSubject<ProductPageVm>({
    kind: 'idle'
  });

  readonly vm$: Observable<ProductPageVm> =
    this.state.asObservable();

  refreshCount = 0;

  emit(next: ProductPageVm): void {
    this.state.next(next);
  }

  refresh(): void {
    this.refreshCount += 1;
  }

  complete(): void {
    this.state.complete();
  }
}
~~~

Test kiểm soát được emissions bằng `emit`, không cần MockStore. Tuy nhiên, nếu stream production có `distinctUntilChanged`/throttle/debounce, fake nên mô phỏng **ngữ nghĩa consumer thật sự phụ thuộc** hoặc chuyển kiểm tra operators ấy sang unit tests của adapter/stream pipeline.

### 12.2. Consumer cần một HTTP request trả Observable: fake khác

Một API port có thể được định nghĩa:

~~~ts
export abstract class ProductLookupPort {
  abstract byId(productId: string): Observable<Product>;
}
~~~

Fake cho phép test giữ A pending:

~~~ts
import { Observable, Subject } from 'rxjs';

export class FakeProductLookup implements ProductLookupPort {
  readonly requestedIds: string[] = [];
  readonly subjects = new Map<string, Subject<Product>>();

  byId(productId: string): Observable<Product> {
    this.requestedIds.push(productId);
    const subject = new Subject<Product>();
    this.subjects.set(productId, subject);
    return subject.asObservable();
  }

  resolve(productId: string, product: Product): void {
    const subject = this.subjects.get(productId);
    if (!subject) throw new Error('Unknown request: ' + productId);
    subject.next(product);
    subject.complete();
  }
}
~~~

Đây là fake **request Observable**, nên không cần initial emission. Một `Subject` ở đây đúng vì HTTP response **chưa tồn tại trước khi test gọi resolve**. Ngược lại, dùng Subject cho ViewModel hiện hành có thể sai vì consumer kỳ vọng current value ngay khi subscribe.

### 12.3. Cảnh báo khi test cùng ID có nhiều request

Fake dùng `Map<productId, Subject>` chỉ biểu diễn **một outstanding request cho mỗi ID**. Nếu consumer có thể gửi hai GET P42 đồng thời, fake này sẽ ghi đè entry cũ và không mô phỏng đúng cancellation/correlation. Khi hợp đồng cần nhiều requests đồng thời, key theo **requestId** hoặc lưu mảng request records:

~~~ts
interface PendingProductRequest {
  productId: string;
  requestId: string;
  response: Subject<Product>;
}
~~~

Không vì fake đơn giản mà vô tình làm mất race test. Fake phải đủ sức mô phỏng **những trường hợp consumer có quyền gặp**, nhưng không cần triển khai cả networking stack.

### 12.4. Observable cold/hot là một phần hợp đồng

HTTP `HttpClient.get` thường là **cold Observable**: subscribe mới khởi chạy request; unsubscribe có thể cancel request client. A `BehaviorSubject` là **hot state stream** và luôn phát snapshot hiện hành cho subscriber mới. Nếu fake `HttpClient.get` bằng một hot global Subject chia sẻ sai, test có thể không phát hiện duplicate HTTP subscriptions.

Hãy viết rõ consumer cần loại nào:

| Hợp đồng | Fake phù hợp |
| --- | --- |
| Current UI state | Signal / BehaviorSubject |
| Một response HTTP per subscription | Cold Observable / Subject per request |
| Event không replay | Subject/event emitter |
| Một operation có thể bị cancel | Observable có teardown được đo |
| Promise chỉ trả một lần, không cancel được | Deferred Promise + stale-response guard |

## 13. Anti-pattern: giả lập nguyên Store bằng object và ép type

### 13.1. Fake quá nhỏ nhưng nói dối type

~~~ts
// Anti-pattern:
const fake = {
  dispatch: jasmine.createSpy('dispatch')
} as unknown as Store;

TestBed.configureTestingModule({
  providers: [{ provide: Store, useValue: fake }]
});
~~~

Fake này có thể chạy nếu consumer **chỉ gọi `dispatch`**. Nhưng khi component được sửa để dùng `store.selectSignal` hoặc `store.select`, test sẽ vỡ runtime. Type cast đã che chuyện fake **không thực thi hợp đồng `Store`**.

Nếu consumer thật sự inject `Store` và dùng nhiều API, dùng `provideMockStore`. Nếu consumer chỉ cần một command hẹp, hãy khai báo một `ProductPagePort` có method `reload()` thay vì ép fake vào một interface quá rộng.

### 13.2. Fake quá thông minh cũng nguy hiểm

Một fake “siêu Store” tự triển khai `dispatch`, reducer, selector memoization, Effect và HTTP bằng code test có thể tạo hệ thống **khác NgRx thật**.

~~~text
MockStore:
  Giả output selectors, thu actions; không giả rằng reducer chạy.

Typed facade fake:
  Giả đúng ViewModel và methods consumer nhìn thấy.

Real NgRx integration:
  Chạy reducer/Effects thật; mock transport ở ngoài.
~~~

Đừng chọn fake phức tạp chỉ để né một integration test đúng trách nhiệm.

### 13.3. Fake trả giá trị “đẹp” có thể che trạng thái thực

Giả sử production ViewModel có các nhánh:

~~~ts
type ProductPageVm =
  | { kind: 'loading'; productId: string }
  | { kind: 'ready'; product: Product; refreshing: boolean }
  | { kind: 'error'; productId: string; message: string }
  // ... idle/missing
~~~

Nếu fake `reload()` luôn `setVm(ready)`, test UI **không bao giờ gặp loading/error**. Phải có riêng case cho các trạng thái thất bại/không có dữ liệu và command method không tự làm công việc ngoài hợp đồng.

### 13.4. Fake nhận dạng lỗi sai vì quá khớp implementation

Một fake tự dispatch `productsReloadRequested` và ngay sau đó `productLoadSucceeded` có thể khiến component test “chứng minh” Effects thành công, trong khi nó không dùng Effects thật. Test này chỉ chứng minh fake đã làm điều mà **chính tác giả fake** viết. Tách UI test khỏi Effect test.

## 14. Unit test selector và reducer: không cần MockStore

Ở lớp pure logic, một mock Store chỉ tăng thêm indirection. NgRx selectors và reducers có thể nhận state/action như dữ liệu đầu vào và trả kết quả đồng bộ.

### 14.1. Test selector projector trực tiếp

~~~ts
describe('selectProductPageVm', () => {
  it('return idle khi không có selectedId', () => {
    expect(
      selectProductPageVm.projector(initialProductsState)
    ).toEqual({ kind: 'idle' });
  });

  it('return loading khi ID có nhưng entity chưa có', () => {
    const state: ProductsState = {
      selectedId: 'P42',
      entities: {},
      loading: true,
      error: null
    };

    expect(selectProductPageVm.projector(state)).toEqual({
      kind: 'loading',
      productId: 'P42'
    });
  });

  it('return ready + refreshing khi có cache', () => {
    const state: ProductsState = {
      selectedId: 'P42',
      entities: { P42 },
      loading: true,
      error: null
    };

    expect(selectProductPageVm.projector(state)).toEqual({
      kind: 'ready',
      product: P42,
      refreshing: true
    });
  });

  it('return error khi không có cache và load thất bại', () => {
    const state: ProductsState = {
      selectedId: 'P42',
      entities: {},
      loading: false,
      error: 'HTTP 503'
    };

    expect(selectProductPageVm.projector(state)).toEqual({
      kind: 'error',
      productId: 'P42',
      message: 'HTTP 503'
    });
  });
});
~~~

Test chỉ biết projector nhận `ProductsState`; nó không cần TestBed, DI, MockStore hoặc Angular DOM. Nếu một selector gồm các selectors con với nhiều input, `projector` của selector cuối có chữ ký theo **các giá trị input**; hãy truyền các input đúng thứ tự thay vì đoán một state tổng.

### 14.2. Reducer tối thiểu phục vụ bài test integration

~~~ts
// products.reducer.ts
import { createReducer, on } from '@ngrx/store';

export const productsReducer = createReducer(
  initialProductsState,

  on(productPageOpened, productSelected, (
    state,
    { productId }
  ): ProductsState => {
    if (!productId.trim()) return state;
    return {
      ...state,
      selectedId: productId,
      loading: true,
      error: null
    };
  }),

  on(productsReloadRequested, (state): ProductsState => {
    if (!state.selectedId) return state;
    return {
      ...state,
      loading: true,
      error: null
    };
  }),

  on(productLoadSucceeded, (
    state,
    { product }
  ): ProductsState => {
    // Chặn response của selection cũ trong ví dụ đơn giản.
    if (!state.selectedId ||
        product.id !== state.selectedId) {
      return state;
    }
    return {
      ...state,
      entities: {
        ...state.entities,
        [product.id]: product
      },
      loading: false,
      error: null
    };
  }),

  on(productLoadFailed, (
    state,
    { productId, message }
  ): ProductsState =>
    state.selectedId === productId
      ? { ...state, loading: false, error: message }
      : state
  )
);
~~~

Đây chỉ là reducer mẫu để minh họa test boundary; production còn cần server revision, request ID, tenant/auth context và xử lý stale results của **cùng ID** khi nhiều requests chạy song song. Test `product.id === selectedId` không đủ bảo vệ tất cả concurrency cases.

### 14.3. Test reducer thuần, không thay state bằng tay

~~~ts
it('Reload Request đặt loading nhưng giữ cached entity', () => {
  const previous: ProductsState = {
    selectedId: 'P42',
    entities: { P42 },
    loading: false,
    error: 'Lỗi trước đó'
  };

  const next = productsReducer(
    previous,
    productsReloadRequested()
  );

  expect(next.loading).toBeTrue();
  expect(next.error).toBeNull();
  expect(next.entities['P42']).toEqual(P42);
  expect(previous.loading).toBeFalse(); // immutable
});

it('stale result P41 không thay selection P42', () => {
  const previous: ProductsState = {
    selectedId: 'P42',
    entities: { P42 },
    loading: true,
    error: null
  };

  const result = productsReducer(
    previous,
    productLoadSucceeded({ product: P41 })
  );

  expect(result).toBe(previous);
  expect(result.selectedId).toBe('P42');
  expect(result.entities['P41']).toBeUndefined();
});
~~~

Test này thực sự gọi **reducer**. Nếu dùng `MockStore.setState(next)` thay cho `productsReducer(previous, action)` thì không chứng minh reducer đã biến đổi dữ liệu đúng.

### 14.4. Tính đúng đắn của selector không phải điều MockStore override chứng minh

Giả sử một developer sửa selector:

~~~ts
// Bug: luôn coi loading là true khi đã có product.
return {
  kind: 'ready',
  product,
  refreshing: true
};
~~~

Test component override `selectProductPageVm` bằng `{refreshing:false}` vẫn xanh vì không chạy projector thật. Unit selector ở mục 14.1 (với `loading=false`) hoặc component test dùng `setState` sẽ phát hiện bug.

## 15. Effect unit test: MockStore cho selector, MockActions cho event

Effect là một **consumer khác** với component. Nó tiêu thụ action stream và current state selector, gọi API rồi phát action kết quả. Vì vậy không dùng fake ViewModel facade của component để giả rằng Effect đã được kiểm thử.

### 15.1. API adapter thật và Effect

~~~ts
// products.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  byId(id: string): Observable<Product> {
    return this.http.get<Product>(
      '/api/products/' + encodeURIComponent(id)
    );
  }
}
~~~

`http.get<Product>()` gán kiểu TypeScript, **không xác minh JSON runtime**. Production nên parse payload và correlation trước khi đưa vào domain action nếu dữ liệu có thể sai shape, revision hoặc tenant.

~~~ts
// products.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import { Store } from '@ngrx/store';
import {
  catchError,
  EMPTY,
  map,
  of,
  switchMap
} from 'rxjs';

@Injectable()
export class ProductsEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(ProductsApi);

  readonly reload$ = createEffect(() =>
    this.actions$.pipe(
      ofType(productsReloadRequested),
      concatLatestFrom(() =>
        this.store.select(selectSelectedId)
      ),
      switchMap(([, productId]) => {
        if (!productId) return EMPTY;

        return this.api.byId(productId).pipe(
          map(product => productLoadSucceeded({ product })),
          catchError(() => of(productLoadFailed({
            productId,
            message: 'Không tải được sản phẩm.'
          })))
        );
      })
    )
  );
}
~~~

Trong feature thực, `switchMap` cho reload GET nghĩa là **request mới hủy subscription GET cũ**. Điều này thường hợp lý với read-only latest intent, nhưng không nên áp tự động cho DELETE/POST có side effects server. `catchError` bên trong inner giữ Effect stream sống sau lỗi HTTP.

### 15.2. `provideMockActions` và fake API cho Effect

~~~ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import {
  MockStore,
  provideMockStore
} from '@ngrx/store/testing';
import {
  Observable,
  firstValueFrom,
  of
} from 'rxjs';

it('Effect biến Reload thành Load Succeeded', async () => {
  const actions$: Observable<Action> = of(
    productsReloadRequested()
  );
  const apiFake = {
    byId: jasmine.createSpy('byId').and.returnValue(of(P42))
  };

  TestBed.configureTestingModule({
    providers: [
      ProductsEffects,
      provideMockActions(() => actions$),
      provideMockStore({
        selectors: [{
          selector: selectSelectedId,
          value: 'P42'
        }]
      }),
      { provide: ProductsApi, useValue: apiFake }
    ]
  });

  const effects = TestBed.inject(ProductsEffects);
  const result = await firstValueFrom(effects.reload$);

  expect(apiFake.byId).toHaveBeenCalledOnceWith('P42');
  expect(result).toEqual(
    productLoadSucceeded({ product: P42 })
  );
});
~~~

Test này không dùng real HTTP, không tạo reducer, nhưng thực sự chạy **Effect stream logic**. Nó chứng minh rằng action Reload + selectedId P42 dẫn tới lời gọi API và action kết quả.

### 15.3. Test nhánh lỗi không làm Effect chết

~~~ts
import { throwError } from 'rxjs';

it('Effect bắt lỗi trong inner và phát Load Failed',
  async () => {
    const actions$: Observable<Action> = of(
      productsReloadRequested()
    );
    const apiFake = {
      byId: jasmine.createSpy('byId').and.returnValue(
        throwError(() => new Error('HTTP 503'))
      )
    };

    TestBed.configureTestingModule({
      providers: [
        ProductsEffects,
        provideMockActions(() => actions$),
        provideMockStore({
          selectors: [{
            selector: selectSelectedId,
            value: 'P42'
          }]
        }),
        { provide: ProductsApi, useValue: apiFake }
      ]
    });

    const effects = TestBed.inject(ProductsEffects);
    const result = await firstValueFrom(effects.reload$);

    expect(result).toEqual(productLoadFailed({
      productId: 'P42',
      message: 'Không tải được sản phẩm.'
    }));
  }
);
~~~

Muốn chứng minh Effect **tiếp tục xử lý một action thứ hai sau lỗi thứ nhất**, không chỉ dùng `firstValueFrom` một action. Hãy dùng `Subject<Action>` hoặc marble actions stream phát hai reload intents và assert cả hai outputs. Test một result error chưa chứng minh liveness lâu dài.

### 15.4. Sự khác nhau giữa MockStore và MockActions

| Dependency của Effect | Test double | Ví dụ |
| --- | --- | --- |
| State hiện hành | `MockStore` | `selectSelectedId='P42'` |
| Intent/event stream | `provideMockActions` | `productsReloadRequested()` |
| HTTP API gateway | Fake/spy API | `byId('P42') → of(P42)` |
| Result Effect | Observable phát Action | `productLoadSucceeded({product:P42})` |
| Store transition sau result | **Không có** trong unit Effect test | Cần reducer/integration riêng |

Vì MockStore không chạy reducers, test Effect dùng selector override phải tự cung cấp các state values phù hợp với mỗi action. Nếu Effect dùng `concatLatestFrom` để lấy state sau reducer cập nhật, real integration test mới chứng minh được thứ tự action→state→Effect trong runtime.

## 16. Real Store integration: nơi MockStore và fake dừng lại

Một test feature integration cần **real reducer**, **real Effect pipeline** và một API transport có thể điều khiển. Đây không phải full end-to-end tới server thật, nhưng đủ để kiểm tra chính xác action→state→HTTP→state.

### 16.1. Setup NgRx standalone + Angular HTTP testing

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { provideStore, Store } from '@ngrx/store';

async function setupRealFeature() {
  await TestBed.configureTestingModule({
    imports: [ProductPageComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideStore({ products: productsReducer }),
      provideEffects(ProductsEffects)
    ]
  }).compileComponents();

  const store = TestBed.inject(Store);
  const httpMock = TestBed.inject(HttpTestingController);
  const fixture = TestBed.createComponent(
    ProductPageComponent
  );
  fixture.detectChanges();

  return { store, httpMock, fixture };
}
~~~

Trong test này **không dùng `provideMockStore`**. `provideStore` và `provideEffects` khởi tạo real NgRx pipeline, còn HTTP được thay bằng test backend có khả năng `expectOne/flush/error/verify`.

### 16.2. Test từ click tới DOM sau HTTP success

~~~ts
it('click Reload → GET → reducer → ready DOM', async () => {
  const { store, httpMock, fixture } =
    await setupRealFeature();

  store.dispatch(productSelected({ productId: 'P42' }));
  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('Đang tải P42');

  fixture.nativeElement.querySelector('button').click();

  const request = httpMock.expectOne(
    '/api/products/P42'
  );
  expect(request.request.method).toBe('GET');
  request.flush(P42);

  await fixture.whenStable();
  fixture.detectChanges();

  expect(fixture.nativeElement.querySelector('h1')
    .textContent.trim()).toBe('Sách RxJS');
  expect(store.selectSignal(selectProductPageVm)()).toEqual({
    kind: 'ready',
    product: P42,
    refreshing: false
  });

  httpMock.verify();
});
~~~

Đây là bằng chứng mạnh hơn test spy dispatch: reducer nhận `productSelected`, Effect đọc `selectedId` mới, HTTP được gửi và result cập nhật Store/DOM. Nếu `provideEffects` bị thiếu, `httpMock.expectOne` sẽ fail; nếu reducer không nhận `productLoadSucceeded`, ViewModel sẽ không trở thành ready.

### 16.3. Test HTTP error rồi recovery

~~~ts
it('GET 503 hiển thị lỗi, retry click kế tiếp hồi phục',
  async () => {
    const { store, httpMock, fixture } =
      await setupRealFeature();
    store.dispatch(productSelected({ productId: 'P42' }));
    fixture.detectChanges();

    const button = fixture.nativeElement
      .querySelector('button');
    button.click();
    httpMock.expectOne('/api/products/P42').flush(
      { message: 'Unavailable' },
      { status: 503, statusText: 'Service Unavailable' }
    );
    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('[role="alert"]')
      .textContent).toContain('Không tải được');

    button.click();
    httpMock.expectOne('/api/products/P42')
      .flush(P42);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('h1')
      .textContent.trim()).toBe('Sách RxJS');
    httpMock.verify();
  }
);
~~~

Lưu ý: `button` là DOM node của component không bị destroy giữa hai clicks; `fixture.detectChanges()` có thể thay nội dung con trong template nhưng nút ở ngoài `@switch` vẫn tồn tại. Nếu template có conditionally recreated button, hãy query lại node sau render thay vì giữ một reference đã bị tháo.

### 16.4. Test latest reload hủy GET cũ

~~~ts
it('reload lần 2 hủy GET lần 1 qua switchMap', async () => {
  const { store, httpMock, fixture } =
    await setupRealFeature();
  store.dispatch(productSelected({ productId: 'P42' }));
  fixture.detectChanges();

  const button = fixture.nativeElement.querySelector('button');
  button.click();
  const oldGet = httpMock.expectOne('/api/products/P42');

  button.click();
  const currentGet = httpMock.expectOne('/api/products/P42');

  expect(oldGet.cancelled).toBeTrue();
  currentGet.flush(P42);
  await fixture.whenStable();
  fixture.detectChanges();

  expect(fixture.nativeElement.querySelector('h1')
    .textContent.trim()).toBe(P42.name);
  httpMock.verify({ ignoreCancelled: true });
});
~~~

`oldGet.cancelled` chứng minh **HTTP client subscription** đã bị hủy. Nó không chứng minh backend đã ngừng xử lý một POST/DELETE; ở đây là GET read-only.

### 16.5. Scope test này còn giới hạn gì?

Test integration trên vẫn chưa chứng minh:

- Server phát Product schema/runtime version hợp lệ.
- Backend kiểm tra authorization/tenant.
- Cơ chế requestId/revision của real feature chịu được **hai requests cùng ID từ kênh khác**.
- Backend thực thi idempotency/cascade.
- UI hoạt động hoàn chỉnh dưới real browser/network và mọi router flows.

Tại những ranh giới đó cần tests phù hợp hơn. Không phóng đại một integration test thành chứng nhận toàn hệ thống.

## 17. Selector identity, factory selectors và memoization

### 17.1. `overrideSelector` cần selector identity đúng

Một selector factory thường tạo **một instance mới cho mỗi lần gọi**:

~~~ts
export const selectProductById = (productId: string) =>
  createSelector(
    selectProductEntities,
    entities => entities[productId] ?? null
  );

const selectorA = selectProductById('P42');
const selectorB = selectProductById('P42');
// Về identity hai selector objects thường khác nhau:
expect(selectorA).not.toBe(selectorB);
~~~

Nếu component tạo `selectProductById('P42')` và test lại `overrideSelector(selectProductById('P42'), P42)` bằng **một instance khác**, override có thể không áp dụng cho selector mà component thật sự sử dụng.

### 17.2. Hai cách xử lý factory selector trong tests

**Cách A: dùng state thật với MockStore**, cho selector factory được tính từ entity map:

~~~ts
provideMockStore({
  initialState: {
    products: {
      selectedId: 'P42',
      entities: { P42 },
      loading: false,
      error: null
    }
  }
});
~~~

**Cách B: cung cấp stable selector instance** qua một facade/port hoặc tạo selector một lần ở field initializer/DI service rồi cho test truy cập đúng instance đó. Tránh tạo selector mới **mỗi lần render/change detection** vì sẽ mất lợi ích memoization và khó override.

### 17.3. Mock selector cấp cha làm selector cấp con bị ảnh hưởng

Giả sử `selectProductPageVm` phụ thuộc `selectProductsState` trực tiếp. Test override `selectSelectedId` riêng **không nhất thiết thay** input của `selectProductPageVm`, vì hai selectors cùng phụ thuộc feature state nhưng không gọi nhau.

~~~text
selectProductsState ─► selectSelectedId
         │
         └────────────► selectProductPageVm
~~~

Muốn test `selectProductPageVm` có output cụ thể:

- Override **chính selector đó**, hoặc
- Cấp feature state đúng qua `initialState/setState` để chạy projector thật.

Không suy “override một selector bất kỳ có liên quan là đủ để mọi derived selector thay đổi”.

### 17.4. Reset selectors và memoized results

Selector overrides có thể set kết quả cưỡng bức trên `MemoizedSelector`. Nếu suite tái sử dụng selector global và không reset đúng cách, test sau có thể thấy output của test trước. Dùng `store.resetSelectors()` và TestBed teardown; khi cần, gọi reset memoization phù hợp API selector version nhưng **không tự thêm thao tác reset nội bộ không public**.

### 17.5. `selectSignal` và Observable không có API completion giống nhau

Component dùng `selectSignal` đọc **giá trị hiện hành**:

~~~ts
expect(fixture.componentInstance.vm().kind).toBe('ready');
~~~

Component dùng `store.select` có Observable:

~~~ts
const values: ProductPageVm[] = [];
const sub = store.select(selectProductPageVm)
  .subscribe(vm => values.push(vm));
// ... updates ...
sub.unsubscribe();
~~~

Test đọc Signal không cần `subscribe`; test Observable cần quan tâm initial emission, equality, completion và subscription teardown. Không chế fake trả `Observable` khi consumer đòi `Signal` mà ép kiểu để TypeScript im lặng.

## 18. Asynchronous timing: “fake đơn giản” nhưng test vẫn cần ổn định

### 18.1. `MockStore.setState` không tự nói DOM đã render

`store.setState(next)` hoặc `store.refreshState()` có thể khiến Signal/Observable nhận dữ liệu mới, nhưng Angular component OnPush vẫn cần một render/synchronization boundary trong test. Tùy phiên bản Angular/runner:

~~~ts
store.setState(nextState);
fixture.detectChanges();
// Hoặc await fixture.whenStable() rồi detectChanges,
// nếu setup có công việc Angular còn pending.
~~~

Không dùng `sleep(100)` để chờ một hành động mà fixture có cơ chế đồng bộ phù hợp.

### 18.2. Fake Signal update có thể cần CD để nhìn thấy DOM

~~~ts
fake.setVm({ kind: 'loading', productId: 'P42' });
expect(fake.vm().kind).toBe('loading'); // Đồng bộ.

fixture.detectChanges();
expect(fixture.nativeElement.textContent).toContain('Đang tải');
~~~

Hai assertions có trách nhiệm khác nhau: fake Signal state vs DOM render.

### 18.3. `BehaviorSubject` có current emission, nhưng `AsyncPipe` vẫn cần render

~~~ts
fakeStream.emit({
  kind: 'ready',
  product: P42,
  refreshing: false
});
fixture.detectChanges();
~~~

Nếu subscriber không được tạo trước khi fake emit, `BehaviorSubject` giữ latest value cho subscriber mới; `Subject` không có guarantee ấy. Đó là điểm lựa chọn fake phải theo đúng consumer contract.

### 18.4. Đừng await stability khi test đang giữ HTTP pending

Trong real feature integration:

~~~ts
button.click();
const req = httpMock.expectOne('/api/products/P42');

// Nếu HttpClient request được Angular TestBed theo dõi,
// whenStable() có thể chờ request này:
// await fixture.whenStable();  // Không nên đặt ở đây.

req.flush(P42);
await fixture.whenStable();
fixture.detectChanges();
~~~

Tương tự với deferred Promise/Subject hoặc timer không hoàn tất: **test phải chủ động cấp completion** trước khi yêu cầu toàn bộ application ổn định.

### 18.5. Tránh trộn Jest/Vitest fake timers với Angular scheduler vô thức

Test chạy bằng Jasmine/Karma, Jest hoặc Vitest có thể dùng Zone-based hay zoneless Angular configuration. Runner không tự quyết định Angular stabilization. Nếu fake timers được bật global, `fixture.whenStable()` có thể chờ scheduler đã bị mock clock giữ lại. Chỉ dùng fake time cho business timers cần kiểm tra và theo integration của bản Angular/runner; với MockStore/typed fake không có timer, real timers thường đơn giản và ít flaky hơn.

## 19. Hợp đồng dữ liệu và các trạng thái consumer ít được test

### 19.1. Test “không có dữ liệu” không giống test loading

`ProductPageVm` có:

~~~ts
{ kind: 'missing', productId: 'P42' }
~~~

và:

~~~ts
{ kind: 'loading', productId: 'P42' }
~~~

Hai trạng thái có ý nghĩa khác nhau. Nếu fake chỉ trả `ready(P42)`, UI có thể không hề xử lý được deep link tới một ID đã bị xóa, hoặc màn hình vẫn hiển thị thông tin cũ trong lúc loading.

~~~ts
it('missing không đọc thuộc tính Product undefined', async () => {
  const { fixture } = await createPageWithVm({
    kind: 'missing',
    productId: 'P42'
  });

  expect(fixture.nativeElement.textContent)
    .toContain('Không tìm thấy P42');
  expect(fixture.nativeElement.querySelector('h1'))
    .toBeNull();
});
~~~

Một union ViewModel giúp compiler hướng component sang template guards đúng. Fake chỉ tạo **giá trị hợp lệ** của union, không dùng `undefined as unknown as Product` trong nhánh ready để cố kiểm tra UI.

### 19.2. Permission và tenant là những ranh giới ngoài fake

Ở một ứng dụng có authorization, ViewModel có thể bổ sung trạng thái `forbidden` hoặc `notAuthorized`. Component test có thể fake trạng thái ấy để kiểm tra không render dữ liệu nhạy cảm. Nhưng điều này **không chứng minh backend đã thực thi phân quyền**, hoặc adapter NgRx đã purge cache khi user đổi tenant.

Một strategy đầy đủ:

- Component contract test: fake `forbidden` → không hiển thị data.
- Selector/reducer test: khi nhận `AuthScopeChanged` hoặc `AccessRevoked`, state/view chuyển đúng, cache không rò rỉ.
- Feature integration: response từ tenant trước không làm Store của tenant mới thay đổi.
- Backend integration/security: request không có quyền không lấy được dữ liệu.

Không vì fake đơn giản mà bỏ kiểm thử ở các ranh giới còn lại.

### 19.3. Thử response cũ đến muộn

Giả sử người dùng mở P42/R1 rồi chuyển P41/R2; GET R1 trả muộn. Component test với fake port chỉ xác nhận **nếu ViewModel hiện hành là ready P41 thì UI hiển thị P41**. Nó không chứng minh Effect có hủy GET R1 hoặc reducer có bỏ result của R1.

Để chứng minh:

1. Effect/Observable test với `switchMap` kiểm cancellation.
2. Reducer test với `requestId/productId` guard (nếu production model có fields này).
3. Integration HTTP test `requestA.cancelled=true` và Store vẫn chứa đúng P41.

Một fake port không nên bí mật áp dụng business guard rồi khiến team tưởng production đã an toàn.

### 19.4. Không phải consumer nào cũng cần biết tất cả state fields

Một component chỉ render `ProductPageVm` nên fake theo ViewModel, không phải `ProductsState` thô có 30 fields. Càng nhiều fields giả phải giữ đồng bộ, fake càng dễ phản ánh **implementation** thay vì contract.

Nếu UI chỉ cần:

~~~ts
interface ProductCardVm {
  id: string;
  label: string;
  loading: boolean;
}
~~~

thì fake port cung cấp `ProductCardVm` trực tiếp có thể là phương án tốt, miễn production adapter có test ánh xạ Product/Store → ProductCardVm đúng.

### 19.5. Giữ dữ liệu bài test độc lập

Một test dùng P42/rev7 và test sau dùng P42/rev8 là **hai ca độc lập** nếu không được nói rõ. Không tái sử dụng mutable singleton `P42` rồi sửa:

~~~ts
// Anti-pattern:
P42.name = 'Tên khác';
~~~

Hãy tạo next object bất biến:

~~~ts
const updated: Product = {
  ...P42,
  name: 'Tên khác',
  revision: 8
};
~~~

Điều này tránh tình huống test pass riêng, fail khi chạy cả suite do shared object bị mutate.

## 20. Ma trận mức độ tin cậy: test nào chứng minh gì?

### 20.1. Độ trung thực là quyết định theo ranh giới

| Kiểm thử | Real component | Real selector | Real reducer | Real Effect | Real HTTP transport |
| --- | --- | --- | --- | --- | --- |
| Component + `MockStore.overrideSelector` | Có | Không cho selector bị override | Không | Không | Không |
| Component + `MockStore.setState` | Có | Có (nếu chưa override) | Không | Không | Không |
| Component + fake `ProductPagePort` | Có | Không | Không | Không | Không |
| Adapter + `MockStore` | Không bắt buộc | Output giả | Không | Không | Không |
| Selector projector unit | Không | Có | Không | Không | Không |
| Reducer unit | Không | Không bắt buộc | Có | Không | Không |
| Effect + MockActions/MockStore/fake API | Không | Giá trị giả | Không | Có | Không |
| Real Store + Effects + HttpTestingController | Có | Có | Có | Có | **Test backend**, không phải network thật |
| Browser/backend E2E | Có | Có | Có | Có | Có theo hệ thống thử nghiệm |

Ở dòng integration, `HttpTestingController` không phải real network transport; nó mô phỏng HTTP server response bên trong Angular test backend. Vì vậy dù UI và Effect thật, test vẫn chưa chứng minh API server response đúng.

### 20.2. Một tầng test nhanh không làm tầng khác biến mất

Giả sử có 50 component chỉ đọc `vm` và gọi `reload()`. Fake port có thể làm 50 test nhanh, dễ bảo trì. Nhưng vẫn nên có:

- Một nhóm **adapter contract tests** kiểm mapping port → NgRx selector/action.
- Một nhóm **selector/reducer tests** giữ invariant.
- Một nhóm **Effect tests** kiểm workflow.
- Một số ít **feature integration tests** kiểm wiring.

Không cần mọi component test dựng full NgRx + HTTP. Cũng không thể chỉ có fake UI tests rồi tuyên bố feature đã được kiểm thử hết.

### 20.3. Chọn kỹ thuật theo độ thay đổi mong muốn

| Khi codebase thay đổi | Test ít bị ảnh hưởng nhất |
| --- | --- |
| Reducer chuyển từ object map sang EntityAdapter, UI giữ ViewModel | Fake port UI |
| NgRx action type/payload thay đổi | Adapter contract/Effect tests |
| Selector mapping đổi | Selector projector/real-state tests |
| Template labels/roles đổi | Component UI tests |
| HTTP endpoint đổi | HTTP integration/API adapter tests |
| Async retry/cancellation đổi | Effect/RxJS tests |
| Facade API `reload()` đổi thành `refresh()` | Port consumer & adapter tests |

Fake port tạo tính linh hoạt **khi abstraction boundary thực sự có ý nghĩa**. Nếu một component đơn giản chỉ dùng Store và không có kế hoạch chia sẻ facade, thêm port cho mỗi component có thể tạo boilerplate không cần thiết; `MockStore` là lựa chọn trực tiếp.

### 20.4. Tín hiệu test đang mock nhầm cấp

Nếu một test bắt đầu:

~~~ts
store.overrideSelector(selectProductPageVm, {
  kind: 'ready',
  product: P42,
  refreshing: false
});
~~~

nhưng cuối test lại nói “đã chứng minh server 200 thì reducer cho ready” — đó là **mismatch giữa test double và claim**. Đổi tên test cho đúng consumer behavior hoặc thay setup bằng real reducer/Effects/HttpTestingController.

Ngược lại, nếu một component test chỉ assert `h1` nhưng phải boot database/container và replay WebSocket, test đang vượt xa trách nhiệm consumer; độ chậm và flaky khó mang lại giá trị tương xứng.

## 21. Anti-pattern và phương án thay thế

| Anti-pattern | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| Dùng `MockStore` để “kiểm reducer” | MockStore không reduce actions | Pure reducer test / real Store |
| `overrideSelector` rồi kết luận selector logic đúng | Projector bị bypass | Projector unit / `setState` |
| `setState` khi selector vẫn override | Output có thể vẫn forced | `setResult/refreshState` hoặc reset |
| `selector.setResult` nhưng quên `refreshState` | Consumer không được notify | Refresh và render boundary |
| Test update same object reference rồi chờ emission | Distinct/memoization có thể bỏ | Immutable next object |
| Override selector factory khác instance | Override không chạm selector consumer dùng | Stable identity / initialState |
| Fake toàn bộ Store bằng `as unknown as Store` | Thiếu API/cấu trúc, type safety giả | MockStore hoặc typed port |
| Fake `reload()` tự phát success ngay | Che loading/error/async race | Chỉ record command, test chủ động setVm |
| Fake state stream bằng plain Subject khi cần current value | Subscriber mới bỏ lỡ initial state | Signal/BehaviorSubject |
| Fake HTTP bằng BehaviorSubject global khi mỗi subscription là request | Không mô phỏng cold/cancel semantics | Cold Observable/per-request Subject |
| Fake một Subject theo ID nhưng có nhiều requests cùng ID | Ghi đè pending request, che race | Key requestId/array requests |
| Spy dispatch sau khi component đã init | Bỏ lỡ lifecycle actions | Spy trước create/detectChanges |
| Spy real Store dispatch không callThrough rồi chờ reducer | Spy chặn real dispatch | callThrough hoặc đo Store state khác |
| `dispatch` trên MockStore rồi đợi state tự đổi | Không có reducer | setState/override hoặc real Store |
| Component test fake ViewModel rồi tuyên bố Effect gửi HTTP | Không có Effect thực | Effect unit + HTTP integration |
| Fake port trả Observable thay Signal bằng ép kiểu | Consumer contract sai | Typed port implements |
| Fake sửa mutable Product singleton giữa tests | Cross-test leakage | Immutable fixture per case |
| Override quá nhiều selectors không đúng dependency graph | Kết quả không như tưởng | Override đúng selector/real state |
| Test only happy path ready | Bỏ loading/missing/error | Contract states matrix |
| Không reset selectors/teardown | Test suite bị ô nhiễm | resetSelectors + TestBed teardown |
| `await whenStable` khi HTTP chưa flush | Có thể treo | Controlled response rồi stabilize |
| `setTimeout(100)` chờ Signal/CD | Flaky với runner/CI | Fixture/TestBed stabilization |
| Assert exact emissions không xét `distinctUntilChanged` | Sai contract Observable | Test value/equality semantics |
| Không kiểm authorization/scope vì UI fake có forbidden | Bỏ lỗ hổng cache/tenant/backend | Unit reducer + integration/security |
| Chỉ có integration test lớn cho mọi thành phần | Chậm, khó chẩn đoán | Test pyramid theo owner |
| Chỉ có unit fake tests, không có wiring test | Adapter/action/reducer drift | Một số end-to-end feature flows |

### 21.1. Dấu hiệu một fake đang phục vụ tốt

Một fake facade tốt thường:

1. Có public contract rõ và type-check khi code thay đổi.
2. Chỉ có những methods/properties consumer cần.
3. Cho test **chủ động** phát state/error/completion.
4. Không tự thực hiện business logic của reducer/Effects dưới vỏ bọc giả.
5. Dọn các resources nó tạo ra và không mutate singleton dùng chung.
6. Có adapter contract tests đảm bảo fake/production cùng ý nghĩa.

### 21.2. Dấu hiệu nên quay lại `MockStore`

Nếu facade chỉ là wrapper một dòng quanh `Store.selectSignal`/`dispatch`, luôn được dùng bởi **một** component và không tạo ranh giới application có ích, giữ direct Store consumer + `MockStore` có thể đơn giản hơn. Đừng tạo abstraction chỉ vì “mock Store trông không đẹp”.

### 21.3. Dấu hiệu cần nâng lên real integration

Nếu bug xảy ra vì thứ tự `dispatch → reducer → concatLatestFrom → HTTP response → reducer`, component fake và MockStore output override đều không tái hiện được toàn bộ. Dùng real Store/Effects với HTTP testing backend và assert **actual state transitions**, không mô phỏng transitions bằng tay rồi nói integration đã đúng.

## 22. Bài tập thực hành

Mỗi bài dưới đây **độc lập**. Không cộng dồn `ProductPageVm`, `MockStore` hoặc action history giữa bài này và bài khác. Các tên P41/P42, giá và revision dùng đúng dữ liệu ví dụ ở mục 2, trừ khi bài ghi dữ liệu mới. Mỗi câu yêu cầu nêu **test boundary** trước khi chọn double.

### 22.1. Bài A — Chọn MockStore, fake port hay real Store

Một team cần kiểm thử năm trường hợp:

1. `ProductPageComponent` inject Store, đọc `selectProductPageVm` qua `selectSignal` và dispatch `productsReloadRequested`.
2. `ProductPanelComponent` chỉ inject `ProductPagePort`, đọc `vm: Signal<ProductPageVm>` và gọi `reload()`.
3. Hàm `selectProductPageVm.projector(state)` phải trả ready khi cache có P42.
4. `ProductsEffects.reload$` nhận action Reload và gọi API theo `selectSelectedId`.
5. Click Reload phải tạo một GET HTTP và sau response thành công DOM phải hiển thị P42.

**Yêu cầu:** chọn công cụ chính cho từng case; nói test ấy **không chứng minh** điều gì.

### 22.2. Bài B — Selector override đổi từ loading sang ready

Ban đầu component đã được tạo với:

~~~ts
store.overrideSelector(
  selectProductPageVm,
  { kind: 'loading', productId: 'P42' }
);
~~~

Sau đó test gọi:

~~~ts
const nextVm: ProductPageVm = {
  kind: 'ready',
  product: P42,
  refreshing: false
};
// Người học bổ sung những bước cần thiết.
~~~

**Yêu cầu:** viết các lệnh đổi selector result, yêu cầu MockStore phát lại và cập nhật DOM. Vì sao chỉ gọi `setResult` rồi assert có thể sai? Vì sao test này **không** chứng minh selector projector thật tính ready đúng?

### 22.3. Bài C — `setState` không thắng selector override

Giả sử:

~~~ts
const selector = store.overrideSelector(
  selectProductPageVm,
  { kind: 'loading', productId: 'P42' }
);

store.setState({
  products: {
    selectedId: 'P42',
    entities: { P42 },
    loading: false,
    error: null
  }
});
~~~

**Yêu cầu:** `selectProductPageVm` chắc chắn đã trả ready chưa? Nêu hai cách test có thể đạt ready và phân biệt cách nào chạy real selector mapping. Nếu test muốn chứng minh `refreshing=false` khi state.loading=false, nên chọn cách nào?

### 22.4. Bài D — Typed fake facade không tự xử lý HTTP

Một test dùng `FakeProductPagePort`:

~~~text
Initial fake VM=idle, reloadCalls=0.
Test setVm(loading P42).
User click "Làm mới" một lần.
Test setVm(ready P42, refreshing=false).
User click "Chọn P41" một lần.
~~~

**Yêu cầu:** cuối cùng `reloadCalls` là bao nhiêu, `selectedIds` là gì, DOM hiển thị gì? Nếu fake `reload()` tự động chuyển sang ready không cần test gọi `setVm`, nguy cơ gì? Test này có chứng minh NgRx dispatch action P41 không?

### 22.5. Bài E — Hot current state hay per-request response?

Hai consumer:

- C1 subscribe `vm$: Observable<ProductPageVm>` và phải nhận **current value ngay lúc subscribe**.
- C2 gọi `byId('P42'): Observable<Product>`; mỗi subscription cần một request riêng, test có thể giữ response pending và unsubscribe.

**Yêu cầu:** chọn loại fake phù hợp cho C1/C2. Điều gì xảy ra nếu fake C1 bằng Subject và emit ready **trước** khi component subscribe? Điều gì sai nếu fake C2 bằng một shared global BehaviorSubject đã chứa P42?

### 22.6. Bài F — Spy lifecycle action bị bỏ lỡ

`AutoOpenProductComponent.ngOnInit()` dispatch:

~~~ts
productPageOpened({ productId: 'P42' })
~~~

Một test:

~~~ts
const fixture = TestBed.createComponent(
  AutoOpenProductComponent
);
fixture.detectChanges();
const spy = spyOn(store, 'dispatch');
expect(spy).toHaveBeenCalled();
~~~

**Yêu cầu:** vì sao test có thể fail dù component đúng? Sắp xếp lại các lệnh. Nếu đổi sang real Store và vẫn muốn reducer chạy sau khi spy, cần xử lý spy thế nào?

### 22.7. Bài G — Factory selector identity

Định nghĩa:

~~~ts
const selectProductById = (id: string) =>
  createSelector(
    selectProductEntities,
    entities => entities[id] ?? null
  );
~~~

Component gọi `selectProductById('P42')` tạo selector instance S1. Test lại gọi `store.overrideSelector(selectProductById('P42'), P42)` tạo instance S2.

**Yêu cầu:** override có chắc tác động tới S1 không? Có thể test bằng `initialState/setState` thế nào? Nếu component phải chọn nhiều IDs động, tổ chức selector identity hoặc facade ra sao?

### 22.8. Bài H — Effect unit với MockActions và MockStore

Effect nghe `productsReloadRequested`, đọc `selectSelectedId='P42'`, gọi `api.byId('P42')`, phát action success/error. Hai trường hợp **độc lập**:

- H1: API trả `of(P42)`.
- H2: API trả `throwError(() => new Error('HTTP 503'))`.

**Yêu cầu:** action đầu ra mỗi case; những dependency nào phải fake? Nếu muốn chứng minh Effect còn xử lý reload thứ hai sau lỗi đầu, `firstValueFrom` của một action đã đủ chưa?

### 22.9. Bài I — Một test full feature cần gì?

Feature dùng reducer/Effects ở mục 14–16. Bắt đầu state selectedId=null, entities rỗng. Kịch bản:

~~~text
t0: dispatch Product Selected(P42).
t1: UI click Reload.
t2: HTTP GET /api/products/P42 trả 503.
t3: UI click Reload lần nữa.
t4: HTTP GET /api/products/P42 trả P42/rev7.
~~~

**Yêu cầu:** mô tả `ProductsState` và ViewModel sau từng mốc; mức test nào phù hợp; cần HTTP mocks với assertions gì; vì sao MockStore override ready từ đầu không chứng minh kịch bản ấy?

### 22.10. Bài J — Thiết kế chiến lược test cho ứng dụng lớn

Một dự án có 40 components dùng `ProductPagePort`, một adapter NgRx, nhiều selectors/reducers, hai Effects và API có tenant/auth context. Sau khi refactor, các test UI vẫn xanh nhưng trên production xuất hiện lỗi “GET P42 của tenant T1 về muộn sau khi user chuyển T2, làm T2 hiển thị dữ liệu T1”.

**Yêu cầu:**

1. Vì sao fake port UI tests không bắt bug này?
2. Cần contract fields/guards nào trên action/state để chống cross-tenant stale data?
3. Đề xuất ít nhất năm test đúng cấp.
4. Có cần chuyển cả 40 component tests sang real Store + HTTP không?
5. Một fake port tốt cần giữ nguyên những semantics nào?
6. Test báo cáo rằng “MockStore đã kiểm reducer” có đúng không?

## 23. Đáp án và tự đối chiếu

### 23.1. Bài A — Chọn test double theo consumer boundary

| Case | Phương án chính | Chứng minh | Không chứng minh |
| --- | --- | --- | --- |
| 1. Component inject Store | `provideMockStore`, override `selectProductPageVm`, spy dispatch | Render ViewModel và intent action | Reducer/Effect/HTTP |
| 2. Component inject Port | Typed `FakeProductPagePort` | UI phản ứng với `vm`, gọi `reload/select` | Mapping sang NgRx |
| 3. Selector projector | Pure unit test `selectProductPageVm.projector(state)` | Mapping state → ViewModel | Angular DOM/Effects |
| 4. Effect pipeline | `provideMockActions` + MockStore selector + fake API | Input action/state → API call/result action | Reducer thật |
| 5. Click → HTTP → DOM | Real Store/Effects + HttpTestingController | Wiring và state transitions | Backend production thật |

Nếu case 5 chỉ `spyOn(store,'dispatch')` và `overrideSelector(ready)`, nó không chứng minh server request hay reducer. Nếu case 1 dựng full backend chỉ để test một câu HTML, đó là quá mức cần thiết.

### 23.2. Bài B — Cập nhật overridden selector

Giả định đã giữ selector reference trả về bởi `overrideSelector`:

~~~ts
const selector = store.overrideSelector(
  selectProductPageVm,
  { kind: 'loading', productId: 'P42' } as ProductPageVm
);

// Sau khi fixture đã tạo:
selector.setResult({
  kind: 'ready',
  product: P42,
  refreshing: false
});
store.refreshState();
fixture.detectChanges();

expect(fixture.nativeElement.querySelector('h1')
  .textContent.trim()).toBe('Sách RxJS');
~~~

`setResult` chỉ thay forced result; `refreshState` giúp subscriber nhận một lần phát trạng thái mới. `fixture.detectChanges` render DOM. Nếu môi trường cần Angular stabilization thêm, chờ `fixture.whenStable()` theo setup, không sleep.

Test **không chạy projector thật** vì `selectProductPageVm` đang bị override. Nó chứng minh consumer có thể nhận và render ready output.

### 23.3. Bài C — Hai cách đạt ready

**Chưa thể khẳng định** selector đã trả ready chỉ vì `store.setState({products: readyState})`, do selector output vẫn đang bị force loading.

**Cách 1: tiếp tục test consumer theo override**

~~~ts
selector.setResult({
  kind: 'ready',
  product: P42,
  refreshing: false
});
store.refreshState();
fixture.detectChanges();
~~~

**Cách 2: bỏ override, chạy real selector trên feature state**

~~~ts
store.resetSelectors();
store.setState({
  products: {
    selectedId: 'P42',
    entities: { P42 },
    loading: false,
    error: null
  }
});
fixture.detectChanges();
~~~

Nếu cần kiểm tra `refreshing=false` do `state.loading=false` **được selector tính đúng**, dùng **Cách 2** hoặc test `selectProductPageVm.projector(state)` riêng; Cách 1 chỉ dùng giá trị test tự cung cấp.

Việc reset/refresh và reselect có thể có chi tiết khác theo NgRx phiên bản, nên trong component test dùng state thật tốt nhất **không override selector ngay từ đầu**, thay vì phải chuyển mode giữa cùng một test.

### 23.4. Bài D — Fake port chỉ ghi nhận intent

Cuối cùng:

~~~text
fake.reloadCalls = 1
fake.selectedIds = ['P41']
fake.vm() = { kind:'ready', product:P42, refreshing:false }
DOM h2 = "Sách RxJS"
~~~

Nút “Chọn P41” trong `ProductPanelComponent` chỉ gọi `port.select('P41')`. Fake ghi nhận intent nhưng **không tự đổi ViewModel** vì không có hợp đồng rằng chọn ID lập tức có dữ liệu P41. Muốn test UI chuyển sang loading P41, test phải chủ động `fake.setVm({kind:'loading',productId:'P41'})`.

Nếu fake.reload tự động success, nó che failure/async/stale paths. Test này **không chứng minh** `productSelected({productId:'P41'})` được dispatch: adapter contract test ở mục 11 mới kiểm ánh xạ đó.

### 23.5. Bài E — Chọn hot vs cold đúng nghĩa

- **C1**: Fake dùng `Signal<ProductPageVm>` nếu contract cho phép Signal, hoặc `BehaviorSubject<ProductPageVm>` nếu contract là Observable current state. Subscriber mới cần được nhận snapshot ngay. Plain Subject emit ready trước subscription → subscriber mới **không thấy ready**.
- **C2**: Fake dùng cold Observable hoặc **mỗi request/subscription một Subject** với teardown/correlation rõ. Response chỉ phát khi test hoàn tất request, không tự replay last Product cho mọi GET.

Dùng một shared BehaviorSubject chứa P42 để giả C2 có thể khiến GET của A/B hoặc hai subscribers cùng lấy một data, không có request isolation/cancellation, bỏ lỡ bug liên quan multiple HTTP requests. Fake phải tôn trọng loại stream consumer thật sự có thể quan sát.

### 23.6. Bài F — Spy phải gắn trước lifecycle action

Test fail vì `fixture.detectChanges()` chạy `ngOnInit` và dispatch trước khi spy được tạo. Sắp xếp đúng:

~~~ts
const store = TestBed.inject(MockStore);
const dispatchSpy = spyOn(store, 'dispatch');

const fixture = TestBed.createComponent(
  AutoOpenProductComponent
);
fixture.detectChanges();

expect(dispatchSpy).toHaveBeenCalledWith(
  productPageOpened({ productId: 'P42' })
);
~~~

Nếu đang test **real Store** và muốn reducer thực thi, spy Jasmine cần `.and.callThrough()` (hoặc tương đương runner). Gọi `callThrough` trên MockStore không biến mock thành real reducer.

### 23.7. Bài G — Selector factory mới mỗi lần gọi

S1 và S2 là hai selector instances khác nhau, nên override trên S2 **không bảo đảm** component dùng S1 nhận forced result. Với factory selector, một hướng test ổn định là:

~~~ts
provideMockStore({
  initialState: {
    products: {
      selectedId: 'P42',
      entities: { P42 },
      loading: false,
      error: null
    }
  }
});
~~~

Khi selector factory S1 đọc `selectProductEntities` thật, nó có thể tính P42 từ state và không cần override theo identity. Nếu muốn override, phải dùng **đúng instance** component đã tạo hoặc thiết kế nơi cung cấp selector ổn định qua facade/DI. Với nhiều IDs động, nên chọn một selector dựa trên `selectedId` trong Store, một selector factory được memoized và quản lý lifecycle rõ, hoặc port cung cấp kết quả theo ID mà consumer thật sự cần.

### 23.8. Bài H — Hai kết quả Effect

Với `selectSelectedId='P42'` và input `productsReloadRequested()`:

| API fake | Action emitted |
| --- | --- |
| H1: `of(P42)` | `productLoadSucceeded({product:P42})` |
| H2: `throwError(Error('HTTP 503'))` | `productLoadFailed({productId:'P42',message:'Không tải được sản phẩm.'})` |

Dependencies của Effect test: `provideMockActions` cho Actions$, `provideMockStore` cho `selectSelectedId`, fake `ProductsApi.byId` cho HTTP boundary; inject real `ProductsEffects`.

`firstValueFrom(effects.reload$)` chỉ lấy **emission đầu tiên**. Muốn kiểm Effect vẫn sống sau một lỗi, dùng `Subject<Action>` hoặc marble `hot`/`cold` để phát **ít nhất hai Reload actions**, API mock trả error cho lần đầu và success cho lần sau, assert có đủ hai output actions. `catchError` phải nằm trong HTTP inner, không làm outer Actions stream hoàn tất.

### 23.9. Bài I — State và ViewModel sau từng mốc

Giả định reducer/Effect ở mục 14–16, không có cache trước test:

| Mốc | selectedId | loading | entities | error | ViewModel |
| --- | --- | --- | --- | --- | --- |
| Ban đầu | null | false | rỗng | null | idle |
| t0 Select P42 | P42 | true | rỗng | null | loading P42 |
| t1 Click Reload | P42 | true | rỗng | null | loading P42 |
| t2 GET 503 | P42 | false | rỗng | “Không tải được sản phẩm.” | error P42 |
| t3 Click Reload | P42 | true | rỗng | null | loading P42 |
| t4 GET P42/rev7 | P42 | false | có P42 | null | ready P42, refreshing=false |

Dùng **real `provideStore({products:productsReducer})` + `provideEffects(ProductsEffects)` + `HttpTestingController`**, tạo fixture component, dispatch Select P42, click hai lần, `expectOne('/api/products/P42')` cho mỗi request, flush 503 và P42 theo thứ tự. Sau response, assert real selector/DOM.

`MockStore.overrideSelector(ready P42)` từ đầu bỏ qua t0–t4: không chạy reducer, Effect hoặc HTTP. Nó chỉ chứng minh template có thể render ready P42.

### 23.10. Bài J — Bắt lỗi cross-tenant response cũ

1. Fake port tests cho component kiểm tra “nếu vm là P42 của T2 thì UI render gì”. Fake **không chạy** API/Effect/reducer của T1/T2, nên không thể chứng minh data isolation.
2. Thêm `tenantId/scopeId` theo phiên đăng nhập và `requestId/productId` theo request trong Actions; reducer kiểm current scope/request và server revision/tombstone trước khi upsert. Backend vẫn enforce authorization; client check là phòng thủ cache.
3. Bộ tests tối thiểu:

   - Pure reducer: result `scopeId=S1` bị từ chối sau activation `S2`.
   - Selector: không trả cached entity của T1 cho request view T2.
   - Effect: đổi scope hủy GET của S1, khởi động đúng request T2.
   - NgRx/HTTP integration: S1 GET pending, switch sang S2, response S1 cũ không xuất hiện ở Store/DOM.
   - Backend security test: T2 không thể truy cập dữ liệu private của T1 ngay cả khi biết ID.
   - (Bổ sung) Reconnect WebSocket T1 sau logout không dispatch event vào S2; tombstone/revision không trộn giữa tenants.

4. **Không** cần chuyển cả 40 component fake tests sang real Store. Giữ UI contract tests nhanh, thêm adapter contract, reducer/Effect/integration/security tests ở đúng owner.
5. Fake port cần giữ semantics của `Signal<ProductPageVm>`, union ViewModel hợp lệ, update hiện hành, command intent và cleanup; không tự success hoặc tự lọc tenant thay production.
6. Tuyên bố “MockStore đã kiểm reducer” là **sai**, vì MockStore không chạy reducer. Để kiểm reducer, gọi reducer thuần hoặc dùng real Store pipeline.

**Tự đánh giá:** nếu người học có thể nêu rõ mỗi test **chạy thật lớp nào, giả lớp nào và không chứng minh lớp nào**, người học đã hiểu trọng tâm của bài này hơn cả việc thuộc tên một mock API.

## 24. Checklist review và khung áp dụng

### 24.1. Đúng dependency boundary

| Câu hỏi review | Tiêu chí đạt |
| --- | --- |
| **Ai là consumer đang test?** | Component, adapter, Effect, selector hay reducer được gọi tên rõ |
| **Consumer inject Store trực tiếp?** | MockStore khi chỉ kiểm UI/action |
| **Consumer inject facade/port hẹp?** | Fake typed port khi chỉ kiểm ViewModel/commands |
| **Có cần real reducer không?** | Dùng reducer unit hoặc real Store, không MockStore |
| **Có cần real Effect không?** | Dùng provideMockActions+API fake, hoặc integration |
| **Có cần kiểm HTTP request thực từ client?** | Dùng HttpTestingController ở integration |
| **Fake có triển khai đúng interface không?** | Implements/extends typed contract, không ép Store giả |
| **Fake có đang tự chạy business logic không?** | Không, trừ khi behavior ấy là hợp đồng có chủ đích |
| **Có adapter contract tests không?** | Mapping port → selector/actions được kiểm tra |
| **Test description có đúng phạm vi chứng minh?** | Không gán “HTTP/reducer đúng” cho test chỉ override VM |

### 24.2. MockStore và selector lifecycle

| Câu hỏi review | Tiêu chí đạt |
| --- | --- |
| **Selector override đúng identity?** | Trùng selector consumer đọc, không factory instance khác |
| **Đã set đúng initial selector output?** | Có trạng thái hợp lệ trước khi component subscribe |
| **Thay output đúng cách?** | `setResult` + `refreshState` rồi render boundary |
| **Test dùng `setState` có selector override không?** | Không nhầm hai mode |
| **Test muốn real selector logic?** | `initialState/setState` hoặc `projector` unit, không override nó |
| **Có nhiều selectors phụ thuộc nhau?** | Kiểm tra dependency graph, không đoán |
| **Có memoization/distinct emissions không?** | Dùng immutable values và assertion phù hợp |
| **Cần initial state shape nào?** | Feature key `products` đúng selector, không thiếu root field |
| **Dispatch spy gắn trước đúng lifecycle?** | Bắt được constructor/OnInit action nếu cần |
| **Spy có chặn real reducer trong integration?** | Dùng callThrough khi cần |
| **Đã reset selectors và teardown?** | Không rò state giữa tests |

### 24.3. Hợp đồng Signals và RxJS

| Câu hỏi review | Tiêu chí đạt |
| --- | --- |
| **Consumer đòi Signal hay Observable?** | Fake trả đúng kiểu, không cast tùy ý |
| **Consumer đòi current state ngay?** | Signal/BehaviorSubject có initial value |
| **Consumer đòi mỗi request độc lập?** | Cold Observable/Subject per request |
| **Có thể có hai requests cùng ID?** | Fake key theo requestId hoặc lưu queue |
| **Có cancellation/unsubscribe contract?** | Test teardown/abort khi cần |
| **Có Promise không cancel được?** | Deferred completion + stale request guard |
| **Có dùng AsyncPipe không?** | Cần render boundary và test initial emission |
| **Có selectSignal trong OnPush template?** | Đọc snapshot rồi detectChanges/stabilize |
| **Có custom equality không?** | Không yêu cầu duplicate emissions sai contract |
| **Có fake timers đang giữ scheduler?** | Dùng Angular runner configuration được hỗ trợ |

### 24.4. Rủi ro nghiệp vụ không được che bởi test double

| Câu hỏi review | Tiêu chí đạt |
| --- | --- |
| **Có tested loading/ready/missing/error không?** | Mỗi ViewModel variant có case thích hợp |
| **Có test API error rồi retry không?** | Effect/integration làm việc thật |
| **Có test GET cũ bị hủy không?** | Marble/HttpTestingController, không chỉ fake UI |
| **Reducer có bỏ result sai selectedId không?** | Pure unit test |
| **Cùng ID có thể có nhiều requests?** | RequestId/version guard trong production model |
| **Có tenant/session switching không?** | Scope guard + integration, backend auth |
| **Authorization có được test ở server không?** | Không chỉ fake forbidden UI |
| **Có cache/tombstone/revision business invariant không?** | Pure reducer + real Store integration |
| **NgRx port adapter và UI có cùng semantics không?** | Contract tests cho cả hai phía |
| **Có một số real wiring tests không?** | Tránh 100% fake UI nhưng không ai kiểm Effects |

### 24.5. Bản mô tả test plan cho pull request

~~~text
Feature: Product page / NgRx consumer testing
Consumer A:
  ProductPageComponent injects Store
  Contract: selectSignal(selectProductPageVm), dispatch(ReloadRequested)
  Tests: provideMockStore selector variants, spy dispatch
  Explicitly NOT tested: reducer, Effects, HTTP

Consumer B:
  ProductPanelComponent injects ProductPagePort
  Contract: vm: Signal<ProductPageVm>; reload(); select(id)
  Tests: FakeProductPagePort implements exact port; UI/intent
  Adapter test: NgRxProductPageAdapter uses correct selector/actions

Pure domain:
  Selector projector: state → ProductPageVm
  Reducer: actions → state; immutable/stale guards

Async orchestration:
  ProductsEffects: provideMockActions, MockStore selectedId,
                   fake ProductsApi; success/error/cancellation

Feature integration:
  provideStore({products: productsReducer})
  provideEffects(ProductsEffects)
  provideHttpClient / provideHttpClientTesting
  Test click → HTTP → result → state → DOM

Cleanup:
  MockStore.resetSelectors(), fixture/TestBed teardown,
  HTTP verify(), fake timers restored, subscriptions cancelled

Boundaries outside this test plan:
  Backend auth/tenant, server revision and API contract,
  browser/router E2E where required
~~~

### 24.6. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
  A["Bạn đang test consumer nào?"] --> B{"Component phụ thuộc facade/port?"}
  B -->|"Có"| C["Fake typed port + component test"]
  B -->|"Không"| D{"Component phụ thuộc Store?"}
  D -->|"Có"| E["MockStore, selector override/state + dispatch spy"]
  D -->|"Không"| F{"Pure selector/reducer?"}
  F -->|"Có"| G["Unit test trực tiếp"]
  F -->|"Không"| H{"Effect orchestration?"}
  H -->|"Có"| I["MockActions + MockStore + API fake"]
  H -->|"Không"| J["Real Store + Effects + HTTP integration"]
  C --> K["Test adapter contract riêng"]
  E --> L["Đừng nhận nhầm là reducer/Effect test"]
  G --> M["Invariant/value assertions"]
  I --> N["Actions/HTTP semantics"]
  J --> O["Actual state transitions / DOM"]
~~~

### 24.7. Tóm tắt theo bốn câu hỏi

1. **Consumer đang nhìn thấy interface nào?** Nếu là `Store`, dùng `MockStore`; nếu là port hẹp, dùng fake đúng port.
2. **Test có chạy logic thật cần chứng minh không?** Override selector bỏ qua projector; MockStore không chạy reducer; fake port không chạy NgRx adapter.
3. **Thời gian/stream có đúng hợp đồng không?** Initial Signal/BehaviorSubject, cold HTTP, request isolation, cancellation, distinct emissions và render synchronization.
4. **Có test riêng cho ranh giới bị fake không?** Selector, reducer, Effect, integration và backend authorization/cursor/version khi ứng dụng đòi hỏi.

**Kết luận:** `MockStore` và fake facade đều hữu ích khi kiểm thử Angular + NgRx, nhưng chúng giải quyết **hai loại hợp đồng consumer khác nhau**. Nếu component thật sự inject Store, `provideMockStore` và selector overrides giúp kiểm tra UI/dispatch nhanh, rõ ràng; khi cần real selector projector, dùng `initialState/setState` hoặc unit test projector. Nếu component chỉ cần `Signal<ViewModel>` và các command methods, một **fake typed port** thường nhỏ hơn, bền hơn và không buộc UI tests biết NgRx; bù lại cần adapter contract tests. Cả hai cách **không chạy reducer/Effects/HTTP thật** nếu ta không chủ động tạo những lớp ấy: việc click dispatch đúng action không tự chứng minh server request hay state transition. Hãy chọn test double theo **boundary mà consumer dùng**, tạo đủ case idle/loading/ready/missing/error, mô phỏng đúng Signal/Observable semantics và cleanup, rồi kiểm tra business invariants bằng pure reducer/selector tests, Effect orchestration bằng MockActions/fake API và một số real Store + HttpTestingController integration tests. Một chiến lược như vậy vừa tránh “mock quá nhiều nên mọi test đều xanh” vừa tránh “mọi test đều là E2E chậm, khó chẩn đoán”.









