# Tích hợp Store Devtools trong môi trường phù hợp

Ứng dụng Angular có một màn hình danh sách khóa học. Khi người dùng bấm **Tải lại**, UI chuyển từ `idle` sang `loading`, NgRx Effect gọi HTTP, rồi reducer nhận action `coursesLoadSucceeded` hoặc `coursesLoadFailed`. Nhưng đôi khi một spinner chạy mãi, một lần logout không xóa danh sách cũ, hay màn hình hiển thị dữ liệu khác với dự đoán. Chỉ nhìn template rất khó xác định **action nào đã được dispatch, state trước/sau action ra sao, và transition bắt đầu sai ở đâu**.

**NgRx Store Devtools** giúp quan sát lịch sử action và các snapshot của `@ngrx/store` thông qua **Redux DevTools**. Trong môi trường phát triển, người học có thể xem action, state, state diff và thử đi về những snapshot trước để debug reducer. Tuy nhiên, bật instrumentation vô điều kiện trong production có thể tăng chi phí CPU/bộ nhớ, giữ dữ liệu trong lịch sử, chuyển dữ liệu qua extension và tạo rủi ro quyền riêng tư. Một cấu hình “có Devtools” chỉ là khởi đầu; cấu hình **phù hợp môi trường** mới là mục tiêu của bài.

Bài thuộc chương **NgRx Store** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Devtools là **công cụ quan sát quá trình Store chuyển trạng thái**, không thay thế logging request, unit test, kiểm soát HTTP cancellation hay cơ chế bảo mật.

**Phiên bản tham chiếu:** những ví dụ dùng các API được tài liệu NgRx **v22** mô tả tại thời điểm biên soạn: `provideStore`, `provideStoreDevtools`, `StoreDevtoolsModule.instrument`, `Store.selectSignal` và `StoreDevtoolsConfig`. Tên hàm có thể đã tồn tại từ các bản cũ nhưng tùy chọn/cách cấu hình khác nhau. Luôn đồng bộ phiên bản `@angular/core`, `@ngrx/store` và `@ngrx/store-devtools` theo ma trận tương thích của dự án. Bài dùng các route/HTTP giả lập; không yêu cầu ứng dụng học có backend thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **Store**, **action**, **reducer**, **selector**, **Effect** và vai trò riêng của Store Devtools.
2. Kích hoạt Devtools cho ứng dụng **standalone** bằng `provideStoreDevtools` và nhận biết cấu hình **NgModule** bằng `StoreDevtoolsModule.instrument`.
3. Chọn môi trường **local development**, **staging**, **production**, **SSR**, **unit test** và **E2E** theo nhu cầu quan sát/rủi ro dữ liệu.
4. Phân biệt `logOnly: true` với **không đăng ký instrumentation**; giải thích vì sao `logOnly` không phải hàng rào chống rò dữ liệu.
5. Cấu hình `maxAge`, `autoPause`, `trace`, `traceLimit`, `name`, `actionSanitizer`, `stateSanitizer` và bộ lọc action một cách có chủ đích.
6. Dùng action timeline/state diff để tìm lỗi reducer, kiểm tra thứ tự `loadRequested → loadSucceeded/loadFailed` và hiểu giới hạn của time travel với side effect.
7. Kiểm thử reducer/selector/Effect riêng, kiểm tra cấu hình provider theo môi trường và lập quy trình xác minh Devtools thủ công trên browser.
8. Tránh các nhầm lẫn giữa `@ngrx/store` Devtools và các Signal/`@ngrx/signals`/ComponentStore không đi qua cùng luồng instrumentation.

## 2. Devtools quan sát cái gì và không quan sát cái gì?

NgRx Store thường được tổ chức:

```text
Angular component
   | (click)
   v
store.dispatch(action) ------------------------+
   |                                           |
   v                                           v
reducer(previousState, action)            NgRx Effect
   |                                           |
   v                                           v
nextState                               HttpClient / RxJS
   |                                           |
   +-------> Store selectors / selectSignal    |
                   |                           |
                   v                           |
             Angular UI                        |
                                               v
                                   success/failure action
                                               |
                                               +--> reducer...

@ngrx/store-devtools instrumentation:
    ghi nhận action + state trước/sau + lịch sử để extension kiểm tra
```

### 2.1. Phân biệt ba lớp công cụ

| Lớp | Đơn vị quan sát | Có thể trả lời | Không tự bảo đảm |
| --- | --- | --- | --- |
| **NgRx Store Devtools** | Action, state snapshot, diff, history của `@ngrx/store` | Reducer nào làm state thay đổi? Action nào đến trước/sau? | HTTP đã thật sự hủy? Server có commit mutation? |
| **Browser Network panel** | HTTP request/response, status, timing | GET nào được gửi? Response 401/503? | Reducer đã áp dụng response vào state ra sao? |
| **Angular/Chrome performance & app logging** | Render, JS CPU, lifecycle, logs có chủ đích | UI chậm ở đâu? Subscription nào tăng? | Đúng nghiệp vụ theo action/reducer hay chưa? |

Devtools không phải một “nguồn sự thật thứ hai”; **Store thật** vẫn là state được reducer duy trì. Extension chỉ trình bày một view của hành động và lịch sử instrumentation. Khi Devtools có khả năng replay/time-travel, nó có thể tác động đến state được quan sát của app trong **phiên debug**; không được coi thao tác này là một undo đã thực thi trên backend.

### 2.2. Action lịch sử khác với sự kiện UI và HTTP

Ví dụ:

```text
[Course Page] Load Requested       -> state.status = loading
[Courses API] Load Succeeded       -> state.status = success
[Auth] Logout Completed            -> state reset về idle
```

Trong Devtools, người phát triển đọc được **tên action** và diff của state. Tuy nhiên, chỉ thấy `Load Requested` **không chứng minh GET đã khởi chạy**. Cần xác minh Effect có đăng ký, `HttpClient` được subscribe và Network/HTTP testing thực sự thấy request. Tương tự, thiếu `Load Succeeded` có thể do HTTP lỗi, Effect bị cancel hoặc một luồng catchError đặt sai — phải kết hợp các nguồn quan sát.

### 2.3. Time travel và side effect không hoàn toàn đối xứng

Giả sử đã dispatch `orderSubmitted`, Effect gửi POST tạo đơn trên server, rồi Store nhận `orderCreated`. Dùng extension quay lại state trước `orderSubmitted` **không xóa đơn ở backend**. Một số thao tác replay/lifted state trong Devtools phục vụ thử reducer, nhưng không phải cơ chế rollback giao dịch thật hoặc tái thực thi HTTP với semantics an toàn.

Vì vậy: **chỉ thử time travel trên dữ liệu phát triển giả/không nhạy cảm**. Không dùng nó để “thử lại thanh toán” hay sửa dữ liệu production.

## 3. Điều kiện để dùng NgRx Store Devtools

Bạn cần hai phần độc lập:

1. **Instrumentation trong ứng dụng**: package `@ngrx/store-devtools` và provider/module tương ứng.
2. **Giao diện quan sát**: Redux DevTools extension trong browser hỗ trợ, hoặc công cụ tương thích được tổ chức cho môi trường debug cụ thể.

Không có extension, ứng dụng với Store và reducer vẫn phải chạy bình thường. Không nên viết nghiệp vụ phụ thuộc `window.__REDUX_DEVTOOLS_EXTENSION__` hoặc giả định browser nào cũng cài extension.

### 3.1. Cài package theo phiên bản dự án

Trong một dự án Angular/NgRx đã cấu hình `@ngrx/store`:

```sh
npm install @ngrx/store-devtools
```

Trước khi chạy lệnh thực, kiểm tra phiên bản `@ngrx/store` đang có và chọn `@ngrx/store-devtools` **tương thích cùng release line**; không vô tình nâng riêng một package NgRx sang major khác. Ví dụ một dự án NgRx 22 nên dùng bộ packages NgRx 22 phù hợp với phiên bản Angular/TypeScript hiện hành. Đây là hướng dẫn cho người học, **không thực thi npm trong bước viết tài liệu**.

Mở trình duyệt hỗ trợ và cài **Redux DevTools** extension từ nguồn chính thức của browser. Với môi trường doanh nghiệp, cần tuân thủ chính sách cài extension; không tự động cấp quyền đọc dữ liệu cho một extension chưa được duyệt.

### 3.2. Tính hiện diện của extension không đồng nghĩa instrumentation được bật

Tình huống:

| Ứng dụng có `provideStoreDevtools`? | Browser có extension? | Hành vi thường thấy |
| --- | --- | --- |
| Có | Có | Có thể xem action/state qua panel DevTools |
| Có | Không | Store chạy bình thường; không có panel hiển thị |
| Không | Có | Extension không thấy Store này qua cơ chế NgRx instrumentation |
| Không | Không | Ứng dụng vẫn chạy với `@ngrx/store` |

Nếu mở extension mà “không thấy store”, kiểm tra **cả hai phía**, không vội kết luận reducer không chạy.

## 4. Ví dụ Store tối thiểu để quan sát Devtools

Ta dựng một counter có action rõ nghĩa, reducer thuần và component đọc bằng `Store.selectSignal`. Ví dụ này là một ứng dụng **standalone** độc lập, dễ kiểm tra trong extension trước khi thêm HTTP/Effects.

### 4.1. Định nghĩa actions

Tệp `counter.actions.ts`:

```ts
import { createAction, props } from '@ngrx/store';

export const increment = createAction('[Counter UI] Increment');
export const decrement = createAction('[Counter UI] Decrement');
export const reset = createAction('[Counter UI] Reset');

export const addAmount = createAction(
  '[Counter UI] Add Amount',
  props<{ amount: number }>()
);
```

Tên action mô tả **nguồn phát** và **ý định nghiệp vụ**. Tránh các tên khó tìm như `'SET'` hay `'ACTION_1'`: Devtools timeline rất hữu ích khi tên action phản ánh hành vi. Không đưa password, access token hoặc toàn bộ HTTP response nhạy cảm vào `props` chỉ để tiện debug.

### 4.2. Reducer thuần, bất biến

Tệp `counter.reducer.ts`:

```ts
import { createReducer, on } from '@ngrx/store';
import { addAmount, decrement, increment, reset } from './counter.actions';

export interface CounterState {
  readonly value: number;
  readonly lastChange: 'increment' | 'decrement' | 'add' | 'reset' | null;
}

export const initialCounterState: CounterState = {
  value: 0,
  lastChange: null
};

export const counterReducer = createReducer(
  initialCounterState,
  on(increment, (state): CounterState => ({
    value: state.value + 1,
    lastChange: 'increment'
  })),
  on(decrement, (state): CounterState => ({
    value: state.value - 1,
    lastChange: 'decrement'
  })),
  on(addAmount, (state, { amount }): CounterState => ({
    value: state.value + amount,
    lastChange: 'add'
  })),
  on(reset, (): CounterState => ({
    ...initialCounterState,
    lastChange: 'reset'
  }))
);
```

`createReducer` không gọi HTTP, `router.navigate` hoặc `localStorage.setItem`; nó chuyển `previousState + action` thành một state object mới. Điều này khiến state diff có thể giải thích được và reducer test được độc lập. Giới hạn nghiệp vụ như số nguyên/NaN cần được định nghĩa ở command/API contract; ví dụ chỉ tập trung instrumentation.

### 4.3. Selector và component

Tệp `counter.selectors.ts`:

```ts
import { createFeatureSelector, createSelector } from '@ngrx/store';
import type { CounterState } from './counter.reducer';

export const selectCounterState =
  createFeatureSelector<CounterState>('counter');

export const selectCounterValue = createSelector(
  selectCounterState,
  state => state.value
);

export const selectCounterDescription = createSelector(
  selectCounterState,
  state => `Giá trị: ${state.value}, tác vụ cuối: ${state.lastChange ?? 'chưa có'}`
);
```

Tệp `counter.component.ts`:

```ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { addAmount, decrement, increment, reset } from './counter.actions';
import {
  selectCounterDescription, selectCounterValue
} from './counter.selectors';

@Component({
  selector: 'app-counter',
  standalone: true,
  template: `
    <h1>NgRx Devtools Counter</h1>
    <p>Giá trị hiện tại: {{ value() }}</p>
    <p>{{ description() }}</p>

    <button type="button" (click)="plus()">Tăng</button>
    <button type="button" (click)="minus()">Giảm</button>
    <button type="button" (click)="plusFive()">Thêm 5</button>
    <button type="button" (click)="clear()">Đặt lại</button>
  `
})
export class CounterComponent {
  private readonly store = inject(Store);

  readonly value = this.store.selectSignal(selectCounterValue);
  readonly description = this.store.selectSignal(selectCounterDescription);

  plus(): void {
    this.store.dispatch(increment());
  }

  minus(): void {
    this.store.dispatch(decrement());
  }

  plusFive(): void {
    this.store.dispatch(addAmount({ amount: 5 }));
  }

  clear(): void {
    this.store.dispatch(reset());
  }
}
```

`selectSignal` là **API đọc state**; nó không tạo action mới khi template gọi `value()`. Mỗi nút dispatch action **tại event handler**. Nếu người dùng bấm `Tăng` rồi `Thêm 5`, state lần lượt là 1 và 6, Devtools nên cho thấy hai action có thứ tự. Nếu trong Devtools chỉ thấy action nhưng value không đổi, kiểm reducer/feature key; nếu value đổi mà template không đổi, kiểm selector và view ownership.

## 5. Đăng ký Devtools cho ứng dụng standalone theo môi trường

NgRx hiện đại sử dụng `provideStore(...)` để đăng ký root Store và `provideStoreDevtools(...)` để cung cấp instrumentation. Điều kiện môi trường phải được quyết định **ở bootstrap/configuration**, không nên rải các lệnh `if (dev)` quanh mọi action/reducer: logic nghiệp vụ phải giống nhau giữa các môi trường.

### 5.1. Cách tích hợp khuyến nghị khi chỉ muốn debug local

Tệp `app.config.ts`:

```ts
import { ApplicationConfig, isDevMode } from '@angular/core';
import { provideStore } from '@ngrx/store';
import { provideStoreDevtools } from '@ngrx/store-devtools';
import { counterReducer } from './counter.reducer';

export const appConfig: ApplicationConfig = {
  providers: [
    // Store hoạt động ở mọi môi trường.
    provideStore({ counter: counterReducer }),

    // Chỉ đăng ký instrumentation khi Angular đang ở dev mode.
    ...(isDevMode()
      ? [
          provideStoreDevtools({
            name: 'Angular Reactive Learning — Counter',
            maxAge: 25,
            autoPause: true,
            trace: false,
            connectInZone: true
          })
        ]
      : [])
  ]
};
```

Tệp `main.ts`:

```ts
import { bootstrapApplication } from '@angular/platform-browser';
import { CounterComponent } from './counter.component';
import { appConfig } from './app.config';

bootstrapApplication(CounterComponent, appConfig).catch(error => {
  console.error('Ứng dụng không khởi động:', error);
});
```

**Hợp đồng của cấu hình:** `provideStore` luôn hiện diện để reducer/selector chạy trong production; `provideStoreDevtools` chỉ được gọi khi `isDevMode()` true. Angular production build thường tắt dev mode; tuy nhiên một deployment bị cấu hình sai có thể vẫn chạy dev mode trên hostname production. Hãy coi **build/deployment mode** là một chính sách cần kiểm chứng, không chỉ tin vào tên file `environment.ts`.

**Lưu ý về bundle:** điều kiện runtime ở trên ngăn **đăng ký instrumentation** khi dev mode tắt, nhưng `import { provideStoreDevtools } ...` vẫn xuất hiện trong source. Việc code Devtools có thực sự bị tree-shake khỏi bundle production phụ thuộc bundler và cấu trúc import. Nếu yêu cầu bảo mật/chính sách triển khai là **không có mã debug trong production**, dùng cấu hình/build entrypoint riêng không import package Devtools ở entrypoint production, sau đó kiểm tra artifact production thực tế.

### 5.2. `logOnly` không đồng nghĩa “tắt Devtools”

Tài liệu NgRx có ví dụ phổ biến:

```ts
provideStoreDevtools({
  maxAge: 25,
  logOnly: !isDevMode()
});
```

Ý nghĩa: vẫn **đăng ký instrumentation** trong production, nhưng giới hạn extension ở chế độ chỉ ghi/quan sát, không dùng các tính năng gửi lệnh/time travel tương tác. Cách này hữu ích trong một số môi trường debug được kiểm soát, **không có nghĩa production đã tắt instrumentation**, và dữ liệu vẫn có thể được trình bày cho extension khi kết nối.

So sánh:

| Cách cấu hình | Devtools được đăng ký trong production? | Rủi ro hiệu năng/riêng tư | Khi dùng |
| --- | --- | --- | --- |
| `provideStoreDevtools({...})` vô điều kiện | Có | Có thể đáng kể; tùy payload/tần suất action | Chỉ trong môi trường dev/test có dữ liệu phù hợp |
| `provideStoreDevtools({logOnly: !isDevMode()})` vô điều kiện | **Có** | Vẫn chuyển action/state tới extension; không phải biện pháp bảo mật | Debug được cấp phép ở nơi cần quan sát |
| `...(isDevMode() ? [provideStoreDevtools(...)] : [])` | Không gọi provider khi dev mode tắt | Tốt hơn cho production runtime, nhưng không tự chứng minh mã đã bị loại khỏi bundle | Mẫu chung cho nhiều app |
| Entry/build config production **không import/không đăng ký** Devtools | Không | Giảm bề mặt debug, dễ kiểm chứng hơn | Khuyến nghị cho production xử lý dữ liệu thực |

**Kết luận thực hành:** nếu không có yêu cầu đặc biệt, **đừng bật Store Devtools cho production**. Không dùng `logOnly` làm lý do để giữ toàn bộ lịch sử action/state của người dùng thực.

### 5.3. Cách tách rõ cấu hình debug và production

Một mô hình đơn giản là tạo **hai entrypoint**; hệ thống build/CI chọn đúng một entrypoint theo môi trường. Nội dung dưới đây minh họa **cách phân tách**, không yêu cầu người học sử dụng đúng tên file.

Tệp `app.providers.base.ts`:

```ts
import { provideStore } from '@ngrx/store';
import { counterReducer } from './counter.reducer';

export const baseProviders = [
  provideStore({ counter: counterReducer })
];
```

Tệp `main.dev.ts`:

```ts
import { bootstrapApplication } from '@angular/platform-browser';
import { provideStoreDevtools } from '@ngrx/store-devtools';
import { CounterComponent } from './counter.component';
import { baseProviders } from './app.providers.base';

bootstrapApplication(CounterComponent, {
  providers: [
    ...baseProviders,
    provideStoreDevtools({
      name: 'Courses — Local Debug',
      maxAge: 25,
      autoPause: true,
      trace: false
    })
  ]
});
```

Tệp `main.prod.ts`:

```ts
import { bootstrapApplication } from '@angular/platform-browser';
import { CounterComponent } from './counter.component';
import { baseProviders } from './app.providers.base';

bootstrapApplication(CounterComponent, {
  providers: [...baseProviders]
});
```

Để triển khai hai file này, cấu hình toolchain/build theo phiên bản Angular CLI hoặc hệ thống bundling thực tế: build debug chọn `main.dev.ts`, build production chọn `main.prod.ts`. **Đừng chỉ đặt hai file trong source rồi giả định CLI tự biết chọn**. Build production thực sự phải có entrypoint/trình thay thế file được cấu hình rõ; kiểm tra output cuối để chắc chắn không có `provideStoreDevtools`.

### 5.4. Nếu dùng `ApplicationConfig` có feature Store

Có thể thêm `provideState` và `provideEffects` vào route hoặc application providers. Devtools vẫn nên được **đăng ký một lần ở root**; đừng thêm `provideStoreDevtools` vào mỗi lazy route:

```ts
import { ApplicationConfig, isDevMode } from '@angular/core';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideStoreDevtools } from '@ngrx/store-devtools';
import { counterReducer } from './counter.reducer';
import { coursesReducer } from './courses.reducer';
import { CoursesEffects } from './courses.effects';

export const appConfigWithFeatures: ApplicationConfig = {
  providers: [
    provideStore({ counter: counterReducer }),
    provideState('courses', coursesReducer),
    provideEffects(CoursesEffects),
    ...(isDevMode() ? [provideStoreDevtools({ maxAge: 25 })] : [])
  ]
};
```

Ở ví dụ này, `coursesReducer` và `CoursesEffects` là các phần được định nghĩa ở mục 11. Trên một ứng dụng production lớn, có thể register feature bằng route providers để giảm scope. Dù root/feature được tạo ở đâu, Devtools cần nhìn thấy **cùng Store instance** mà component đang dispatch action. Nếu tạo nhiều root Store/provider thiếu chủ đích, extension có thể hiển thị dữ liệu khó hiểu hoặc người học đang debug nhầm Store.

## 6. NgModule: `StoreDevtoolsModule.instrument` trong codebase cũ

Không phải mọi dự án đã chuyển sang standalone. Với một NgModule, cách quen thuộc là đặt `StoreModule.forRoot(...)` rồi `StoreDevtoolsModule.instrument(...)` trong `imports`.

Tệp `app.module.ts`:

```ts
import { Component, NgModule, isDevMode } from '@angular/core';
import { BrowserModule } from '@angular/platform-browser';
import { StoreModule } from '@ngrx/store';
import { StoreDevtoolsModule } from '@ngrx/store-devtools';
import { CounterComponent } from './counter.component';
import { counterReducer } from './counter.reducer';

@Component({
  selector: 'app-legacy-root',
  standalone: false,
  template: `<app-counter />`
})
export class LegacyRootComponent {}

@NgModule({
  imports: [
    BrowserModule,
    StoreModule.forRoot({ counter: counterReducer }),
    StoreDevtoolsModule.instrument({
      name: 'Counter — NgModule Legacy',
      maxAge: 25,
      logOnly: !isDevMode()
    }),
    CounterComponent
  ],
  declarations: [LegacyRootComponent],
  bootstrap: [LegacyRootComponent]
})
export class AppModule {}
```

Đoạn này minh họa **cú pháp instrumentation truyền thống**. `LegacyRootComponent` không phải standalone nên được khai báo ở `declarations` và bootstrap bằng NgModule; `CounterComponent` từ mục 4 là standalone nên nằm ở `imports`. Nó vẫn instrument production ở chế độ `logOnly`; nếu sản phẩm yêu cầu loại bỏ Devtools hoàn toàn, **không đưa module instrumentation vào cấu hình production**. Với dự án legacy, cần bootstrap bằng `platformBrowserDynamic().bootstrapModule(AppModule)` thay cho `bootstrapApplication(CounterComponent)` của ví dụ standalone.

**Không đăng ký cả hai kiểu** `StoreDevtoolsModule.instrument` và `provideStoreDevtools` cho cùng root Store. Chọn kiểu phù hợp kiến trúc app.

## 7. Làm việc với Redux DevTools extension theo từng bước

Giả định ứng dụng counter ở mục 4 đang chạy ở **local development**, Devtools đã được đăng ký và browser extension được cài/cho phép.

### 7.1. Quan sát một chuỗi action có thể dự đoán

Thực hiện trong ứng dụng:

1. Nút **Tăng**.
2. Nút **Thêm 5**.
3. Nút **Giảm**.
4. Nút **Đặt lại**.

Dự kiến:

| Bước | Action | `counter.value` | `counter.lastChange` |
| --- | --- | ---: | --- |
| Khởi tạo | NgRx/Store initialization (tên tùy phiên bản) | 0 | `null` |
| Tăng | `[Counter UI] Increment` | 1 | `increment` |
| Thêm 5 | `[Counter UI] Add Amount` | 6 | `add` |
| Giảm | `[Counter UI] Decrement` | 5 | `decrement` |
| Đặt lại | `[Counter UI] Reset` | 0 | `reset` |

Mở panel Redux DevTools trong Developer Tools của browser. Chọn kết nối ứng dụng có tên `Angular Reactive Learning — Counter` (nếu có nhiều Store/page), sau đó:

- **Actions**: tìm các action với tên nguồn rõ ràng; phân biệt `[Counter UI] ...` với action khởi tạo Store.
- **State**: xem snapshot `counter.value` và `lastChange` sau từng action.
- **Diff**: kiểm field nào đã đổi; reducer đúng thì `value` và `lastChange` phản ánh bảng trên.
- **Action payload**: action `Add Amount` mang `amount: 5`, trừ khi sanitizer đã ẩn trường này.
- **Trace** (nếu được bật): xem stack dispatch để hỗ trợ tìm nơi phát action bất thường. Không phải trace của toàn bộ HTTP/network.

Tên tab/điều khiển của extension có thể khác theo phiên bản browser extension, nhưng ý tưởng **action → state snapshot → diff** là không đổi.

### 7.2. Debug một reducer sai bằng State Diff

Giả sử sau `Add Amount {amount:5}`, `counter.value` từ 1 nhảy thành 11, thay vì 6. Những câu hỏi theo thứ tự:

1. **Có action trùng không?** Nếu timeline có hai `Add Amount`, kiểm handler UI, event subscription hoặc Effect dispatch thừa.
2. **Payload có đúng 5 không?** Nếu action chỉ chứa `amount:10`, lỗi nằm trước reducer.
3. **Một action có làm value tăng 10 không?** Nếu diff từ 1 → 11 sau **một** action amount=5, kiểm reducer hoặc meta-reducer.
4. **Selector có tính toán lại sai không?** Nếu state thực là 6 nhưng UI hiện 11, kiểm selector/template (Devtools cho thấy state đúng).
5. **Có hydration/cache ghi đè không?** Nếu một action không liên quan khôi phục state cũ, kiểm meta-reducer, persistence và chính sách reset.

Devtools giúp khoanh vùng **điểm lệch đầu tiên**; việc sửa lỗi vẫn cần unit test cho hành vi đúng. Không sửa bằng cách “đưa state về trước trên panel” rồi coi bug đã hết.

### 7.3. Ghi nhận điều gì vào bug report?

Trong môi trường dữ liệu giả, một báo cáo debug có thể ghi:

```text
Module: Courses
Build: local development (NgRx 22 / Angular tương thích)
URL: /courses/C-101 (không có token/query nhạy cảm)
Actions:
  [Course Page] Load Requested {id: C-101}
  [Courses API] Load Succeeded {id: C-101}
  [Course Page] Load Requested {id: C-202}
Expected:
  status=loading, selectedId=C-202, course=null
Observed:
  status=success, selectedId=C-202, course.id=C-101
Network:
  GET C-101 returned after GET C-202
Suspected boundary:
  thiếu switchMap hoặc thiếu kiểm tra requestId ở reducer
```

**Không gửi nguyên file export Store Devtools** nếu nó chứa dữ liệu người dùng, session, query, URL riêng tư hoặc token. Dùng fixture giả và tạo bản mô tả tối thiểu an toàn; lưu log theo chính sách của tổ chức.

## 8. Tùy chọn `StoreDevtoolsConfig` ảnh hưởng hiệu năng và trải nghiệm

NgRx exposes những tùy chọn có ý nghĩa khác nhau. Không nên bật tất cả vì thấy chúng có sẵn.

| Tùy chọn | Tác dụng chính | Khuyến nghị |
| --- | --- | --- |
| `name` | Đặt tên kết nối Store trong extension | Gắn tên module/app và môi trường để tránh nhầm tab |
| `maxAge` | Giới hạn độ dài lịch sử action/state được giữ | Khởi đầu 20–30, tăng tạm khi debug; không dùng vô hạn trong app bận |
| `autoPause` | Tạm dừng recording khi panel extension không mở (tùy tích hợp) | Hữu ích để giảm chi phí khi không quan sát |
| `trace` | Bổ sung stack trace lúc action được dispatch | Mặc định false; bật tạm khi truy ngược nguồn action |
| `traceLimit` | Giới hạn số frame stack khi bật trace | Giữ đủ dùng; không giả định càng lớn càng tốt |
| `logOnly` | Hạn chế extension chỉ quan sát/log (không tương tác time travel) | Không nhầm với disable instrumentation |
| `connectInZone` | Chọn cách kết nối với extension liên quan Angular zone | Kiểm theo ZoneJS/zoneless và phiên bản app; tránh coi là một nút tối ưu chung |
| `actionSanitizer` | Chuyển đổi biểu diễn action gửi tới Devtools | Ẩn payload nhạy cảm, giảm kích thước |
| `stateSanitizer` | Chuyển đổi biểu diễn state gửi tới Devtools | Chỉ cho phép những field cần debug |
| `actionsBlocklist`/`actionsSafelist` | Lọc loại action được record | Giảm noise, không dùng làm cơ chế bảo mật duy nhất |
| `serialize` | Cấu hình cách serialize dữ liệu khó biểu diễn | Chỉ bật khi cần; không lạm dụng cho class/Date/Map phức tạp |

**Điểm phiên bản:** danh sách ở trên phù hợp API `StoreDevtoolsConfig` của NgRx v22 tại thời điểm biên soạn. Với repository đang ở phiên bản khác, xem chữ ký TypeScript thực tế thay vì chép mọi tùy chọn trong một lần.

### 8.1. Một cấu hình debug có kiểm soát

```ts
import { provideStoreDevtools } from '@ngrx/store-devtools';

export const debugInstrumentation = provideStoreDevtools({
  name: 'Courses — Local Dev',
  maxAge: 25,
  autoPause: true,
  trace: false,
  traceLimit: 25,
  connectInZone: true
});
```

Đặt provider này **chỉ** trong config local/debug được chọn. Trong ngày thường, `trace:false` và `autoPause:true` giảm áp lực ghi lịch sử. Nếu cần truy nơi một action được dispatch, bật `trace:true` tạm thời, giảm `traceLimit` khi stack quá lớn, và đo lại hiệu năng.

### 8.2. `maxAge` là giới hạn history, không phải giới hạn state gốc

Nếu Store có 10.000 Course, một snapshot có thể rất lớn. `maxAge:25` giới hạn số entry history theo cấu hình extension/instrumentation, **không rút gọn 10.000 Course của state hiện tại**. Cần cải thiện cấu trúc Store/selector và dùng sanitizer nếu muốn giảm dữ liệu chuyển đến extension.

Ngược lại, nếu một app dispatch 100 action/giây, history 25 entry nhanh chóng bị trôi. Khi cần trace nhiều bước, có thể:

- Giảm tần suất các action không cần thiết (đừng dispatch mỗi pixel mousemove lên global Store).
- Dùng filter action để giảm noise, nhưng vẫn kiểm state thực sau những action đó.
- Tăng `maxAge` có kiểm soát cho một phiên debug ngắn.
- Dùng test deterministic hoặc log có correlation ID cho những chuỗi dài, không phụ thuộc duy nhất extension.

### 8.3. `autoPause` có thể làm timeline không đầy đủ

Với `autoPause:true`, mục tiêu là tạm dừng ghi khi cửa sổ extension không mở. Vì thế **không thấy action khởi tạo app** sau khi mở panel muộn chưa đủ để khẳng định ứng dụng không dispatch action. Để debug bootstrap:

1. Mở extension sớm và bật recording trước khi trigger logic cần quan sát.
2. Reload trang khi cần xem action khởi tạo từ đầu.
3. Hoặc tạm tắt `autoPause` trong phiên debug có kiểm soát và hạ `maxAge` phù hợp.

Đừng giữ `autoPause:false` và history vô hạn trong app có lượng action lớn để “khỏi bỏ sót”, vì chi phí có thể tăng mạnh.

### 8.4. `trace` là stack của dispatch, không phải APM

Trace hỗ trợ câu hỏi “code nào dispatch action này?”, không thay Distributed Tracing hoặc Network panel để xác định backend latency, retries và request cancellation. Trong app lớn, capture stack cho nhiều action có chi phí. Nếu bật:

```ts
provideStoreDevtools({
  maxAge: 15,
  autoPause: false,
  trace: true,
  traceLimit: 20
});
```

Chỉ dùng cấu hình này trong một phiên debug local ngắn với dữ liệu giả; sau đó quay về `trace:false`. Đừng bật trace production chỉ vì đang tìm bug khó.

## 9. An toàn dữ liệu: sanitizer, allowlist và nguyên tắc tối thiểu

Các bản ghi Store có thể chứa tên, email, lịch sử khóa học, trạng thái thanh toán hoặc thậm chí token nếu app thiết kế không tốt. **Action và state có thể được truyền tới extension và được giữ trong lịch sử**, bao gồm các entry trước khi bạn bắt đầu nhìn panel (tùy recording). Đây là một ranh giới xử lý dữ liệu khác với component template.

### 9.1. Quy tắc ưu tiên

1. **Không đặt secret lâu dài vào NgRx Store** nếu có lựa chọn an toàn hơn. Token/credential cần được quản lý theo kiến trúc auth phù hợp; tránh mang thẳng token/password qua action payload.
2. **Không instrument production** khi không có lý do, phê duyệt và biện pháp bảo vệ rõ.
3. Trong môi trường debug bắt buộc chứa dữ liệu đặc biệt, **giảm payload trước khi đưa vào Store**, sau đó sanitize action/state gửi cho extension.
4. **Không tin sanitizer là hàng rào bảo mật**: dữ liệu vẫn tồn tại trong browser Store/memory, có thể xuất hiện ở log, network và các công cụ khác.
5. Không xuất/share snapshot có dữ liệu người dùng; không dùng browser extension không được tổ chức chấp thuận.

### 9.2. `actionSanitizer`: chỉ gửi type của action

```ts
import { provideStoreDevtools } from '@ngrx/store-devtools';

export const privacyFirstDevtools = provideStoreDevtools({
  name: 'Courses — Sanitized Debug',
  maxAge: 15,
  autoPause: true,

  // Mỗi action trong extension chỉ còn type; mọi payload đều bị lược bỏ.
  actionSanitizer: action => ({
    type: action.type
  })
});
```

Mẫu này hy sinh khả năng đọc payload để bảo vệ dữ liệu. Nếu cần quan sát một field an toàn như `courseId` (không phải bí mật trong ngữ cảnh đã đánh giá), có thể sử dụng allowlist theo từng action type. **Không tự động spread `...action`** rồi chỉ xóa một field `password`: các field nhạy cảm có thể nằm ở cấp khác, bị đặt tên khác hoặc xuất hiện trong payload nested.

Lưu ý: nếu tên `action.type` được tạo động từ email/token (anti-pattern), giữ type cũng có thể làm lộ dữ liệu. Nên dùng các chuỗi action type **hằng số**, không nhúng thông tin người dùng vào tên action.

### 9.3. `stateSanitizer`: chỉ hiển thị slice cần debug

Tệp `devtools-sanitizers.ts`:

```ts
import type { CounterState } from './counter.reducer';

interface DebuggableRootState {
  readonly counter?: CounterState;
  readonly auth?: unknown;
  readonly courses?: {
    readonly status?: string;
    readonly ids?: ReadonlyArray<string>;
  };
}

export function sanitizeStateForDevtools(raw: unknown) {
  const state = (raw ?? {}) as DebuggableRootState;

  // Đây là một view mới, KHÔNG mutate state gốc của NgRx Store.
  return {
    counter: state.counter
      ? {
          value: state.counter.value,
          lastChange: state.counter.lastChange
        }
      : null,
    courses: state.courses
      ? {
          status: state.courses.status ?? 'unknown',
          totalEntities: state.courses.ids?.length ?? null
        }
      : null,
    auth: '[REDACTED]'
  };
}
```

Tệp `app.config.dev.ts` (trích phần provider):

```ts
import { provideStoreDevtools } from '@ngrx/store-devtools';
import { sanitizeStateForDevtools } from './devtools-sanitizers';

export const storeDebugProvider = provideStoreDevtools({
  maxAge: 15,
  autoPause: true,
  actionSanitizer: action => ({ type: action.type }),
  stateSanitizer: state => sanitizeStateForDevtools(state)
});
```

Trong extension, bạn chỉ thấy `counter.value/lastChange` và metadata tổng quát của Courses; state `auth` được thay bằng chuỗi `[REDACTED]`. **Store thật không bị viết lại**; component vẫn đọc state thực. Đừng nhầm view đã sanitize với shape thực của reducer khi debug sâu. Việc sanitize mạnh có thể khiến một số tính năng import/replay/time travel không phản ánh đủ state thực; vì thế hãy ưu tiên **dữ liệu giả + instrumentation dev-only**, sau đó mới cân nhắc sanitizer.

### 9.4. Filter action không đủ để bảo vệ thông tin

`StoreDevtoolsConfig` có `actionsBlocklist` và `actionsSafelist`. Có thể giảm noise cho các action tần suất cao:

```ts
provideStoreDevtools({
  maxAge: 25,
  actionsBlocklist: [
    '[Pointer UI] Mouse Moved',
    '[Scroll UI] Position Updated'
  ]
});
```

Đây là **bộ lọc loại action được ghi nhận**, không phải sự bảo đảm loại bỏ mọi ảnh hưởng của action khỏi state snapshot, extension hoặc các nguồn dữ liệu khác. Đừng đưa token vào state rồi dựa vào `actionsBlocklist` để “ẩn” token; phải xử lý cả thiết kế state, sanitizer và **việc tắt instrumentation nơi không được phép**.

## 10. Ma trận môi trường: bật Devtools khi nào?

“Môi trường phù hợp” không chỉ là `if (environment.production)`. Hãy phân loại **dữ liệu**, **người có quyền truy cập** và **mục tiêu quan sát**.

| Môi trường | Mục tiêu chính | Devtools | Chính sách dữ liệu và hiệu năng |
| --- | --- | --- | --- |
| **Local development** với fixture giả | Debug reducer, state diff, action sequence | **Bật** | `maxAge` hữu hạn, `autoPause`; trace theo nhu cầu |
| **Local development** dùng dữ liệu người thật | Sửa bug liên quan phiên thật | **Hạn chế tối đa** hoặc tắt | Xin phép/quyền phù hợp; không export logs; sanitize và reset session |
| **PR preview / shared development** | Review UI, tái hiện lỗi | Chỉ bật nếu kiểm soát truy cập và dùng dữ liệu giả | Name theo build; không cho bất kỳ ai xem snapshot nhạy cảm |
| **Staging** với data test | Điều tra lỗi tích hợp | Có thể bật **tạm thời** | `logOnly`/sanitizer nếu cần, policy cleanup, đo performance |
| **Production** | Phục vụ người dùng thật | **Không đăng ký** theo mặc định | Dùng telemetry/monitoring có kiểm soát thay cho extension |
| **SSR server** | Kết xuất theo request | Không có browser extension theo cách thông thường | Tránh bất kỳ state/log dùng chung xuyên request người dùng |
| **Unit tests** | Kiểm tính đúng của reducer/selector/Effect | **Không cần** | Test input/output trực tiếp; dùng MockStore/HTTP testing |
| **E2E / CI browser** | Kiểm workflow đầu-cuối | Thường **tắt** để deterministic | Assert DOM/Store effects/HTTP, không dựa UI extension |

### 10.1. Dữ liệu và người dùng quan trọng hơn hostname

`staging.myapp.example` vẫn có thể chứa dữ liệu người dùng thật do đồng bộ bản sao production. Đừng bật instrumentation chỉ vì tên domain là staging. Ngược lại, một phiên local với tài khoản thật có thể nhạy cảm hơn một staging được seed bằng dữ liệu giả. Chính sách phải kết hợp:

```text
shouldEnableDevtools =
    isApprovedDebugBuild
    AND hasAppropriateAccessControl
    AND dataClassificationPermitsInstrumentation
    AND performanceBudgetAllowsIt
```

Đây là **quyết định triển khai**; code `isDevMode()` chỉ là một tín hiệu kỹ thuật. Không đặt một cờ “debug=true” tùy ý trong URL/localStorage để người dùng production tự bật instrumentation.

### 10.2. SSR: đừng đồng nhất `isDevMode()` với “đang chạy trong browser”

Angular SSR có thể chạy trong dev mode trên Node ở lúc phát triển. `isDevMode()` không phải một API kiểm tra `window`/`document` hiện diện. Nếu server code cần quyết định browser-only:

```ts
import {
  inject, isDevMode, isPlatformBrowser, PLATFORM_ID
} from '@angular/core';

// Bên trong factory chạy trong injection context:
const platformId = inject(PLATFORM_ID);
const isBrowserDebug = isDevMode() && isPlatformBrowser(platformId);
```

Đoạn này minh họa **policy check**, không dùng trực tiếp trong top-level của `app.config.ts` vì top-level đó chưa chắc có injection context. Trong cấu hình SSR, chọn root providers/entrypoint tương ứng để Devtools chỉ ở phía browser nếu cần, và không import/cấu hình debug trên server production.

Nếu chạy SSR cho nhiều request, **không tạo biến module-global mang state người dùng rồi tái dùng xuyên request**. NgRx Store/user session phải có scope theo request/app instance hợp lệ; backend vẫn kiểm quyền. Không serialize token hoặc thông tin riêng tư vào HTML chỉ để dễ nhìn trong Devtools.

### 10.3. Zoneless và `connectInZone`

`connectInZone` liên quan cách Devtools kết nối với Angular zone. Nó không tự biến một ứng dụng ZoneJS thành zoneless hay sửa toàn bộ vấn đề change detection. Với Angular chạy zoneless, hãy kiểm behavior theo phiên bản NgRx/Angular và bằng test thao tác thực:

1. Dispatch action rồi đọc `Store.selectSignal` hoặc selector ở template.
2. Xác nhận UI cập nhật sau chu kỳ synchronization.
3. Mở/đóng extension, bật/tắt time travel và quan sát nếu có khác biệt.
4. So sánh chi phí và tính nhất quán trước khi chọn `connectInZone`.

Đừng chuyển giá trị `connectInZone` dựa trên một lời đồn “false luôn nhanh hơn”. Hành vi khác nhau theo phiên bản extension/Angular, và mục tiêu chính là chính xác về reactivity/lifecycle.

### 10.4. Production cần observability khác Devtools

Khi không có Store Devtools, bạn vẫn có thể quan sát lỗi bằng:

- Error monitoring có loại bỏ PII và correlation ID.
- HTTP telemetry gồm route pattern, status và latency, không log token/body tùy tiện.
- Action-level metrics **đã được đánh giá riêng tư** (ví dụ đếm `loadFailed` theo feature), không dump toàn bộ state.
- Unit/integration/E2E tests chạy cùng build config và test dữ liệu mô phỏng.

Không gắn `StoreDevtools` vào production chỉ vì cần đo số lần dispatch action; dùng một cơ chế monitoring phù hợp và giới hạn retention.

## 11. Bài toán bất đồng bộ: đọc timeline `loading → success/error`

Counter giúp hiểu reducer. Nhưng NgRx Store Devtools hữu ích nhất khi **UI command, Effect, HTTP và reducer** đi qua nhiều giai đoạn. Ví dụ tiếp theo mô phỏng tìm khóa học với query mới nhất thắng, có **hủy HTTP cũ** và **reset khi logout**.

### 11.1. Actions phân biệt request và kết quả

Tệp `courses.actions.ts`:

```ts
import { createAction, props } from '@ngrx/store';

export interface Course {
  readonly id: string;
  readonly title: string;
}

export const coursesLoadRequested = createAction(
  '[Courses Page] Load Requested',
  props<{ query: string }>()
);

export const coursesLoadSucceeded = createAction(
  '[Courses API] Load Succeeded',
  props<{ query: string; courses: ReadonlyArray<Course> }>()
);

export const coursesLoadFailed = createAction(
  '[Courses API] Load Failed',
  props<{ query: string; message: string }>()
);

export const coursesCleared = createAction(
  '[Auth] Courses Cleared'
);
```

`query` trong action là tham số tìm kiếm ví dụ; production có thể cần loại bỏ/chuẩn hóa nếu query chứa dữ liệu riêng tư. Không đưa access token hoặc response đầy đủ của những endpoint nhạy cảm vào action chỉ để tiện nhìn Devtools.

### 11.2. Reducer có trạng thái đầy đủ

Tệp `courses.reducer.ts`:

```ts
import { createReducer, on } from '@ngrx/store';
import type { Course } from './courses.actions';
import {
  coursesLoadRequested, coursesLoadSucceeded,
  coursesLoadFailed, coursesCleared
} from './courses.actions';

export interface CoursesState {
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly query: string;
  readonly courses: ReadonlyArray<Course>;
  readonly error: string | null;
}

export const initialCoursesState: CoursesState = {
  status: 'idle',
  query: '',
  courses: [],
  error: null
};

export const coursesReducer = createReducer(
  initialCoursesState,
  on(coursesLoadRequested, (_state, { query }): CoursesState => ({
    status: 'loading',
    query,
    courses: [],
    error: null
  })),
  on(coursesLoadSucceeded, (state, { query, courses }): CoursesState =>
    state.query === query
      ? {
          ...state,
          status: 'success',
          courses: [...courses],
          error: null
        }
      : state
  ),
  on(coursesLoadFailed, (state, { query, message }): CoursesState =>
    state.query === query
      ? {
          ...state,
          status: 'error',
          courses: [],
          error: message
        }
      : state
  ),
  on(coursesCleared, (): CoursesState => initialCoursesState)
);
```

Reducer chỉ áp kết quả nếu query khớp. Đây là một lớp phòng vệ cơ bản trước response lỗi thời **giữa hai query khác nhau**. Tuy nhiên, nếu hai request cùng query đồng thời xảy ra, so query **không phân biệt được request cũ/mới**; cần request ID hoặc chính sách hủy/serialize. Ví dụ sử dụng `switchMap` để hủy GET cũ, và test chính cơ chế này.

### 11.3. Effect dùng `switchMap` và hủy khi reset phiên

Tệp `courses.effects.ts`:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, map, of, switchMap, takeUntil
} from 'rxjs';
import type { Course } from './courses.actions';
import {
  coursesLoadRequested, coursesLoadSucceeded,
  coursesLoadFailed, coursesCleared
} from './courses.actions';

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(coursesLoadRequested),
      switchMap(({ query }) =>
        this.http.get<Course[]>('/api/courses', {
          params: { q: query }
        }).pipe(
          map(courses => coursesLoadSucceeded({ query, courses })),
          catchError(() => of(coursesLoadFailed({
            query,
            message: 'Không tải được khóa học.'
          }))),
          takeUntil(this.actions$.pipe(ofType(coursesCleared)))
        )
      )
    )
  );
}
```

**Giải thích thứ tự:**

- `coursesLoadRequested` làm reducer chuyển `loading`.
- Effect nhận action, `switchMap` subscribe một GET với query hiện tại; query mới đến sẽ unsubscribe GET cũ.
- HTTP thành công → `coursesLoadSucceeded` → reducer `success` và state dữ liệu mới.
- HTTP thất bại → `coursesLoadFailed` → reducer `error`. `catchError` **bên trong inner**, nên Effect không chết và lần request sau vẫn chạy.
- `coursesCleared` (do logout/đổi phiên) hủy GET pending với `takeUntil` và reset state về `idle`. Nó **không** chứng minh server chưa nhận GET, chỉ đảm bảo subscription client đã được dọn.

**Giới hạn production:** app phải ngăn dispatch `coursesLoadRequested` mới sau logout cho tới khi có session hợp lệ; chỉ có `takeUntil` của request cũ chưa đủ làm auth guard. Với dữ liệu phụ thuộc user/tenant, nên đưa session identity vào request epoch/Store key hoặc reset Store theo phiên. Backend luôn tự kiểm quyền.

### 11.4. Gắn vào root Store khi dùng ví dụ Courses

Nếu dùng độc lập với Counter:

```ts
import { ApplicationConfig, isDevMode } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideStoreDevtools } from '@ngrx/store-devtools';
import { coursesReducer } from './courses.reducer';
import { CoursesEffects } from './courses.effects';

export const coursesAppConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ courses: coursesReducer }),
    provideEffects(CoursesEffects),
    ...(isDevMode()
      ? [provideStoreDevtools({ maxAge: 25, autoPause: true })]
      : [])
  ]
};
```

Trong một app vừa có Counter vừa có Courses, đăng ký cả hai reducer ở **cùng một root Store** hoặc feature providers phù hợp; **đừng tạo hai lần `provideStore` root** chỉ để kết nối Devtools. `provideStoreDevtools` cũng chỉ đăng ký một lần cho ứng dụng.

### 11.5. Timeline mong đợi và cách đọc

```text
[Courses Page] Load Requested { query: "angular" }
    courses.status: idle -> loading

[Courses Page] Load Requested { query: "rxjs" }
    courses.query: "angular" -> "rxjs"
    inner GET "angular" bị unsubscribe

[Courses API] Load Succeeded { query: "rxjs", courses: [...] }
    courses.status: loading -> success
    courses.courses: [] -> dữ liệu query "rxjs"

[Auth] Courses Cleared
    courses.status: success -> idle
    courses.courses: [...] -> []
```

Devtools cho thấy **actions và diff**. Nó không hiện trực tiếp “inner GET angular đã canceled” như một action bắt buộc; cancellation là chi tiết subscription/RxJS/HttpClient. Muốn chứng minh, test `HttpTestingController` và kiểm `request.cancelled`, không tự suy từ sự thiếu vắng `Load Succeeded`.

### 11.6. Một kịch bản lỗi thật

Nếu developer viết:

```ts
// KHÔNG NÊN: catchError ngoài toàn action stream.
this.actions$.pipe(
  ofType(coursesLoadRequested),
  switchMap(({ query }) =>
    this.http.get<Course[]>('/api/courses', { params: { q: query } })
  ),
  catchError(() => of(coursesLoadFailed({
    query: 'unknown',
    message: 'HTTP error'
  })))
);
```

Lỗi HTTP đầu có thể khiến stream Effect hoàn tất sau khi phát action fallback; những `Load Requested` tiếp theo không còn được xử lý bởi chính pipeline đó. Devtools có thể hiển thị `Load Requested` lặp lại không có `Load Succeeded` tương ứng — dấu hiệu để kiểm **vị trí `catchError`**. Trong NgRx, cơ chế error handler của Effects cũng có thể tác động đến hành vi resubscribe khi lỗi chưa được bắt; đừng dựa vào nó như một chiến lược phục hồi nghiệp vụ thay cho catch inner.

## 12. Có phải mọi Signal đều xuất hiện trong NgRx Store Devtools?

**Không.** `@ngrx/store-devtools` instrument **NgRx global Store** (`@ngrx/store`), chủ yếu theo actions và state của reducers đã đăng ký. “Một giá trị reactive” không tự trở thành action:

```ts
import { computed, signal } from '@angular/core';

const localCount = signal(0);
const localDouble = computed(() => localCount() * 2);

localCount.set(10);
console.log(localDouble()); // 20

// Không có store.dispatch(...), không có action mới của @ngrx/store.
```

So sánh:

| Nguồn state | NgRx Store Devtools tự ghi nhận? | Vì sao? |
| --- | --- | --- |
| `store.dispatch(increment())` + reducer NgRx | **Có**, nếu instrumentation được bật | Có action đi qua `@ngrx/store` và state được reducer cập nhật |
| `store.selectSignal(selector)` | Đọc cùng NgRx Store đã instrument | `selectSignal` không tạo một timeline thứ hai; nó chỉ là API đọc |
| `signal(0).set(1)` của Angular thuần | **Không** | Không đi qua actions/reducers của `@ngrx/store` |
| `@ngrx/signals` SignalStore riêng | **Không mặc định** theo instrumentation `@ngrx/store-devtools` | State/commands không nhất thiết nằm trong NgRx global Store |
| `@ngrx/component-store` | **Không mặc định** | Có cơ chế state riêng |
| `BehaviorSubject.next(...)` trong service | **Không** | Là luồng RxJS riêng, không dispatch NgRx action |
| HTTP GET bên trong Effect | Chỉ action do Effect phát ra được nhìn thấy | Network request/abort thuộc HttpClient/RxJS |

Vì vậy, khi UI đổi nhưng extension không có action tương ứng, có thể đó là **local Signal state** hoàn toàn hợp lệ. Đừng “dispatch action giả” chỉ để mọi thao tác hiện lên timeline nếu thao tác ấy không thuộc trách nhiệm global Store. Thay vào đó, chọn đúng công cụ quan sát: Angular DevTools, unit tests cho Signal, RxJS marble tests hoặc log nghiệp vụ đã được sanitize.

Có một số thư viện/công cụ hỗ trợ instrumentation cho SignalStore, nhưng đó là **tích hợp riêng**, không phải tự động do `provideStoreDevtools` cung cấp. Kiểm tra tài liệu và phiên bản công cụ đang dùng trước khi kỳ vọng mọi `patchState` sẽ hiện trong Redux DevTools.

### 12.1. Phân biệt Signal đọc Store với nguồn Signal riêng

```ts
import { Component, computed, inject, signal } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectCounterValue } from './counter.selectors';

@Component({
  selector: 'app-counter-summary',
  standalone: true,
  template: `
    <p>Counter Store: {{ count() }}</p>
    <p>Nhân hệ số local: {{ scaledCount() }}</p>
    <button type="button" (click)="setScale(3)">Nhân 3</button>
  `
})
export class CounterSummaryComponent {
  private readonly store = inject(Store);
  readonly count = this.store.selectSignal(selectCounterValue);
  private readonly scaleState = signal(1);
  readonly scaledCount = computed(() => this.count() * this.scaleState());

  setScale(scale: number): void {
    this.scaleState.set(scale);
  }
}
```

Thao tác `setScale(3)` chỉ thay một Signal local; Devtools **không có `[Counter] Set Scale` action**, và đó là hành vi đúng. Khi Store dispatch `increment`, `count` và `scaledCount` phản ánh state mới, nhưng extension chỉ có action của Store.

## 13. Kiểm thử hành vi Store **không cần** Devtools

Một sai lầm khi tích hợp instrumentation là khiến unit tests phụ thuộc browser extension, devtools history hoặc tính năng time travel. Unit tests của reducer/selector cần deterministic và chạy **ngay cả khi không cài extension**.

### 13.1. Test reducer thuần

Tệp `counter.reducer.spec.ts`:

```ts
import { addAmount, decrement, increment, reset } from './counter.actions';
import {
  counterReducer, initialCounterState
} from './counter.reducer';

describe('counterReducer', () => {
  it('tăng, cộng, giảm, reset theo đúng action', () => {
    const a = counterReducer(initialCounterState, increment());
    expect(a.value).toBe(1);
    expect(a.lastChange).toBe('increment');

    const b = counterReducer(a, addAmount({ amount: 5 }));
    expect(b.value).toBe(6);
    expect(b.lastChange).toBe('add');

    const c = counterReducer(b, decrement());
    expect(c.value).toBe(5);

    const d = counterReducer(c, reset());
    expect(d.value).toBe(0);
    expect(d.lastChange).toBe('reset');
  });

  it('không mutate state đầu vào', () => {
    const before = Object.freeze({
      value: 10,
      lastChange: 'increment' as const
    });

    const after = counterReducer(before, addAmount({ amount: 3 }));
    expect(after.value).toBe(13);
    expect(before.value).toBe(10);
    expect(after).not.toBe(before);
  });
});
```

Test này giúp phát hiện sai reducer **trước khi** cần mở extension. Devtools là công cụ tìm nguyên nhân khi một tình huống bất ngờ xảy ra trong ứng dụng, không phải một thay thế cho test.

### 13.2. Test selector thuần

Với NgRx selector được tạo bằng `createSelector`, có thể kiểm trực tiếp projector:

```ts
import { selectCounterValue } from './counter.selectors';

it('selectCounterValue chiếu đúng phần value', () => {
  const input = {
    value: 42,
    lastChange: 'add' as const
  };

  expect(selectCounterValue.projector(input)).toBe(42);
});
```

Đây là test **hàm dẫn xuất**. Không cần dựng Router, Angular fixture hay Devtools. Với selector có nhiều input, truyền các giá trị đầu vào tương ứng cho `projector`; đừng dùng test projector để kết luận feature key trong root Store đã được đăng ký đúng.

### 13.3. Test HTTP và Effect bằng TestBed

Tệp `courses.effects.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideStore } from '@ngrx/store';
import { CoursesEffects } from './courses.effects';
import { coursesReducer } from './courses.reducer';
import type { CoursesState } from './courses.reducer';
import {
  coursesLoadRequested, coursesCleared
} from './courses.actions';

describe('NgRx Courses Effect + HTTP', () => {
  let store: Store<{ courses: CoursesState }>;
  let controller: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ courses: coursesReducer }),
        provideEffects(CoursesEffects),
        provideHttpClient(),
        provideHttpClientTesting()
        // Không có provideStoreDevtools: tests vẫn phải pass.
      ]
    });

    store = TestBed.inject(Store) as Store<{ courses: CoursesState }>;
    controller = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    controller.verify({ ignoreCancelled: true });
  });

  it('query mới hủy HTTP cũ, state nhận dữ liệu mới', () => {
    const state = store.selectSignal(root => root.courses);

    store.dispatch(coursesLoadRequested({ query: 'angular' }));
    expect(state().status).toBe('loading');

    const requestA = controller.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'angular'
    );
    expect(requestA.request.method).toBe('GET');

    store.dispatch(coursesLoadRequested({ query: 'rxjs' }));
    expect(requestA.cancelled).toBeTrue();
    expect(state().query).toBe('rxjs');

    const requestB = controller.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'rxjs'
    );
    requestB.flush([
      { id: 'R-101', title: 'RxJS' }
    ]);

    expect(state().status).toBe('success');
    expect(state().courses).toEqual([
      { id: 'R-101', title: 'RxJS' }
    ]);
  });

  it('mất phiên phải dừng HTTP và reset state', () => {
    const state = store.selectSignal(root => root.courses);

    store.dispatch(coursesLoadRequested({ query: 'angular' }));
    const pending = controller.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'angular'
    );

    store.dispatch(coursesCleared());
    expect(pending.cancelled).toBeTrue();
    expect(state().status).toBe('idle');
    expect(state().courses).toEqual([]);
  });

  it('HTTP lỗi tạo action failure và lần sau vẫn hoạt động', () => {
    const state = store.selectSignal(root => root.courses);

    store.dispatch(coursesLoadRequested({ query: 'angular' }));
    controller.expectOne(request =>
      request.params.get('q') === 'angular'
    ).flush({ message: 'Unavailable' }, {
      status: 503,
      statusText: 'Service Unavailable'
    });

    expect(state().status).toBe('error');
    expect(state().error).toContain('Không tải');

    store.dispatch(coursesLoadRequested({ query: 'rxjs' }));
    controller.expectOne(request =>
      request.params.get('q') === 'rxjs'
    ).flush([{ id: 'R-101', title: 'RxJS' }]);

    expect(state().status).toBe('success');
    expect(state().courses[0].id).toBe('R-101');
  });
});
```

**Những điểm test chứng minh được:**

- Có một request HTTP thực sự được tạo qua `HttpClient` và backend kiểm thử.
- `switchMap` hủy request A khi query mới đến (`requestA.cancelled === true`).
- `coursesCleared` hủy request đang pending và xóa state.
- Lỗi một GET không làm Effect mất khả năng xử lý request sau.

**Những điểm test không chứng minh:** server chưa xử lý request A (abort của client không khẳng định điều đó), hay extension có/không hiển thị một action. Đó là các ranh giới khác. `Store.selectSignal` cho phép đọc state đồng bộ trong test; với UI asynchronous change detection, vẫn phải dùng fixture/synchronization phù hợp.

### 13.4. Test `MockStore` và component không cần extension

Nếu chỉ kiểm component render giá trị selector, có thể dùng `provideMockStore`:

```ts
import { provideMockStore } from '@ngrx/store/testing';
import { TestBed } from '@angular/core/testing';
import { CounterComponent } from './counter.component';
import { selectCounterDescription, selectCounterValue } from './counter.selectors';

it('component đọc giá trị từ selector mà không cần Devtools', () => {
  TestBed.configureTestingModule({
    imports: [CounterComponent],
    providers: [
      provideMockStore({
        selectors: [
          { selector: selectCounterValue, value: 12 },
          {
            selector: selectCounterDescription,
            value: 'Giá trị: 12, tác vụ cuối: add'
          }
        ]
      })
    ]
  });

  const fixture = TestBed.createComponent(CounterComponent);
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Giá trị hiện tại: 12');
});
```

Ở đây test **chỉ kiểm read/render selector**. Nếu cần xác minh click dispatch đúng action, inject `MockStore` và spy vào `dispatch` hoặc test integration Store thật. `MockStore` không cần kết nối browser extension, và không phải nơi để test Devtools time travel.

## 14. Kiểm thử policy môi trường và sanitizer

Trong ứng dụng lớn, cấu hình có thể được tạo bởi một hàm thuần để kiểm tra policy **không đăng ký Devtools** khi không được phép.

### 14.1. Hàm chọn provider rõ nghĩa

Tệp `debug-provider-policy.ts`:

```ts
import type { EnvironmentProviders } from '@angular/core';
import { provideStoreDevtools } from '@ngrx/store-devtools';

// shouldEnable được tính ở bootstrap từ môi trường/deployment policy,
// không lấy từ URL query hoặc localStorage do người dùng tùy ý sửa.
export function selectDebugProviders(
  shouldEnable: boolean
): EnvironmentProviders[] {
  return shouldEnable
    ? [
        provideStoreDevtools({
          name: 'Courses — Debug Build',
          maxAge: 25,
          autoPause: true,
          trace: false
        })
      ]
    : [];
}
```

Nếu production cần **loại cả code debug khỏi artifact**, **đừng import hàm này trong entrypoint production**. Hàm giúp kiểm nhánh policy ở mức mã nguồn, nhưng một unit test không chứng minh bundler đã tree-shake package. Cần kiểm actual build artifact hoặc entrypoint cấu hình production do CI chọn.

### 14.2. Test policy thuần, không cần browser extension

Tệp `debug-provider-policy.spec.ts`:

```ts
import { selectDebugProviders } from './debug-provider-policy';

describe('Devtools provider policy', () => {
  it('không tạo provider khi môi trường không cho phép', () => {
    expect(selectDebugProviders(false)).toEqual([]);
  });

  it('đăng ký một bộ instrumentation cho debug build', () => {
    const providers = selectDebugProviders(true);
    expect(providers.length).toBe(1);
  });
});
```

Test này chỉ khẳng định **hàm trả đúng số providers**. Nó không khẳng định trình duyệt đã cài extension, không chứng minh extension nhận state, và không đo file bundle production. Những phần đó cần smoke test/kiểm tra build riêng.

### 14.2.1. Kiểm DI không chứa `StoreDevtools` khi policy tắt

Trong một TestBed mới, có thể kiểm tra provider thực sự không được đăng ký:

```ts
import { TestBed } from '@angular/core/testing';
import { provideStore } from '@ngrx/store';
import { StoreDevtools } from '@ngrx/store-devtools';
import { counterReducer } from './counter.reducer';
import { selectDebugProviders } from './debug-provider-policy';

it('không đăng ký StoreDevtools khi policy là false', () => {
  TestBed.configureTestingModule({
    providers: [
      provideStore({ counter: counterReducer }),
      ...selectDebugProviders(false)
    ]
  });

  expect(TestBed.inject(StoreDevtools, null)).toBeNull();
});
```

Đây là **test DI ở runtime của nhánh false**; nó vẫn không chứng minh bundle production không chứa code debug. Không cài/khởi chạy browser extension trong unit test. Dùng TestBed riêng cho mỗi test để tránh provider từ test khác còn tồn tại.

### 14.3. Test sanitizer không lộ payload nhạy cảm

Tệp `devtools-sanitizers.spec.ts`:

```ts
import { sanitizeStateForDevtools } from './devtools-sanitizers';

it('stateSanitizer chỉ cho phép metadata an toàn', () => {
  const source = {
    counter: {
      value: 3,
      lastChange: 'add'
    },
    courses: {
      status: 'success',
      ids: ['C-101', 'C-202'],
      entities: {
        'C-101': {
          id: 'C-101',
          title: 'Course belongs to USER_SECRET'
        }
      }
    },
    auth: {
      userEmail: 'alice@example.test',
      accessToken: 'TOKEN_SECRET'
    }
  };

  const sanitized = sanitizeStateForDevtools(source);
  const printed = JSON.stringify(sanitized);

  expect(sanitized.counter?.value).toBe(3);
  expect(sanitized.courses?.totalEntities).toBe(2);
  expect(printed).not.toContain('TOKEN_SECRET');
  expect(printed).not.toContain('alice@example.test');
  expect(printed).not.toContain('USER_SECRET');
  expect(printed).toContain('[REDACTED]');
});
```

Điều test kiểm là **output cụ thể của hàm sanitizer**, không chứng minh toàn bộ browser/app an toàn. Nếu một field nhạy cảm mới được thêm vào state, một sanitizer dạng **allowlist** như ở đây thường an toàn hơn kiểu `{ ...state, token: undefined }`. Tuy vậy, vẫn cần review classification của các field được giữ (ví dụ ID bản ghi ở một tổ chức có thể chính là PII).

### 14.4. Trình tự xác minh trên môi trường thật

Để kiểm tra Devtools được tích hợp đúng, theo trình tự:

| Bước | Môi trường | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| 1 | Local debug | Build/chạy app với provider Devtools | App hoạt động như khi không có Devtools |
| 2 | Local debug | Mở Redux DevTools extension | Thấy tên app/Store tương ứng |
| 3 | Local debug | Bấm Tăng, Thêm 5, Giảm | Action và diff đúng bảng mục 7 |
| 4 | Local debug | Bật trace tạm thời | Có stack phù hợp khi dispatch, theo giới hạn cấu hình |
| 5 | Local debug | Dùng state/action sanitizer | Không còn secret trong snapshot xuất ra |
| 6 | Local debug | Đóng panel khi `autoPause:true` | Không mặc định có đầy đủ action lúc panel đóng |
| 7 | Production build | Chạy artifact đúng entrypoint production | Không đăng ký Store Devtools |
| 8 | Production build | Kiểm bundle/network/runtime theo chính sách | Không còn instrumentation/extension bridge ngoài ý muốn |
| 9 | Unit/CI | Chạy reducer/Effect tests không có extension | Tests vẫn pass, không phụ thuộc Devtools |

Trong bài tập học, các bước 1–6 là thao tác **thủ công** trên dữ liệu giả; không chạy trên khách hàng thật. Việc quan sát extension cần hỗ trợ browser UI và có thể khác với môi trường CI headless.

## 15. Giải quyết lỗi thường gặp khi bật Devtools

### 15.1. Extension hiện “No store found”

Kiểm theo thứ tự:

1. App đã đăng ký `provideStore(...)` hoặc `StoreModule.forRoot(...)` chưa?
2. Code path đang chạy có gọi `provideStoreDevtools(...)` hoặc `StoreDevtoolsModule.instrument(...)` không?
3. `isDevMode()` có đang false nên config cố ý bỏ provider không?
4. Browser có cài/cho phép Redux DevTools extension cho đúng tab/origin không?
5. `autoPause:true` có làm không ghi history khi panel chưa mở không?
6. Có nhiều iframe/tab/app và đang chọn sai Store connection không?

Không có extension **không phải lỗi Store**. Ngược lại, có extension **không có nghĩa provider đã đúng**. Khi Devtools intentionally off trong production, “No store found” là kết quả **đúng yêu cầu bảo mật**.

### 15.2. Có action nhưng state không đổi

Kiểm:

- Reducer/feature key có được đăng ký đúng tên `'counter'`/`'courses'` không?
- Action type có khớp action được `on(...)` trong reducer không?
- Reducer có trả state mới đúng ý định hay chỉ trả state cũ?
- Có action không liên quan tới slice đang mở hay không?
- Một meta-reducer/hydration có làm khác state mong đợi không?

Ví dụ:

```ts
// Sai nếu action increment cần tăng, nhưng reducer không thay đổi state.
on(increment, state => state);

// Đúng theo counter mẫu:
on(increment, state => ({
  ...state,
  value: state.value + 1,
  lastChange: 'increment' as const
}));
```

Đừng sửa bằng cách dispatch action nhiều lần. Viết unit test reducer đầu vào/đầu ra và xác minh feature key ở bootstrap.

### 15.3. State đổi trong Devtools nhưng template không cập nhật

Kiểm selector, `selectSignal`, component import/template và quá trình render, không mặc định kết luận Devtools bị lỗi. Nếu app còn dùng các service Signal/BehaviorSubject độc lập, xác nhận template đang đọc **đúng nguồn**.

`Store.selectSignal` đọc NgRx Store state; `signal(0)` riêng trong component không tự đồng bộ với reducer. Dùng một nguồn sự thật và adapter chỉ đọc thay vì hai writable sources bị sync bằng `effect`/`subscribe` hai chiều.

### 15.4. Mở Devtools làm ứng dụng chậm rõ rệt

Nguyên nhân có thể là:

- `maxAge` quá lớn; state snapshots nặng hoặc nhiều entities.
- `trace:true` với stack dài cho rất nhiều action.
- Action dispatch quá thường xuyên (mousemove, scroll, timer ngắn).
- State chứa object sâu/khó serialize hoặc circular reference.
- Browser extension/panel render diff của object quá lớn.
- `autoPause:false` giữ history ngay cả khi không xem.

Giảm `maxAge`, tắt trace, dùng sanitizer cắt field nặng, hạn chế action tần suất cao trên global Store và đo performance với/không Devtools. **Không phá cấu trúc state nghiệp vụ chỉ để extension nhìn đẹp**; tối ưu hóa theo mục tiêu thiết kế Store và cache thật.

### 15.5. Devtools thấy action nhưng không thấy HTTP

Về thiết kế, Devtools **không phải Network panel**. Nếu đã có `coursesLoadRequested`, nhưng không có `coursesLoadSucceeded`:

1. Kiểm Effects đã được `provideEffects`/`EffectsModule` đăng ký.
2. Kiểm `HttpClient` có được provide và Observable có subscriber.
3. Kiểm request trong Network panel/`HttpTestingController`.
4. Kiểm `switchMap` đã hủy inner do một action load khác hoặc logout chưa.
5. Kiểm `catchError` nằm trong inner, không làm chết outer action stream.
6. Kiểm reducer có xử lý action success/failure, và action được phép đi qua sanitizer/filter.

Nếu `actionSanitizer` chỉ cho phép `type`, payload không còn hiển thị; điều này không có nghĩa action không mang query trong Store thật.

### 15.6. Time travel làm UI khác backend

Đó không nhất thiết là bug Devtools. State đang được thao tác **ở phía client**; server không tự “quay về”. Với dữ liệu nghiệp vụ có side effect, tránh giữ time travel trong khi đang gửi mutation thật; reload/reconcile từ server để lấy trạng thái có thẩm quyền sau khi kết thúc phiên debug.

### 15.7. Có nhiều Store hoặc nhiều bản ghi đồng tên

Đặt `name` phân biệt môi trường và instance:

```ts
provideStoreDevtools({
  name: 'Learning Platform — Development',
  maxAge: 25
});
```

Nếu app nhúng nhiều micro-frontend mỗi cái có Store riêng, cần xác định architecture sở hữu root Store nào. Đừng “sửa” bằng cách register thêm `provideStore` và `provideStoreDevtools` ở mỗi route mà không rõ giới hạn dependency injection; điều đó có thể khiến debug/feature providers phức tạp hơn.

## 16. Checklist review cấu hình trước khi merge

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Đã có `provideStore` root và reducer/feature key đúng? | Selector đọc đúng state; action có transition test |
| Dùng standalone hay NgModule? | Chỉ một cơ chế instrument phù hợp |
| Devtools có được đăng ký ở production không? | **Không**, trừ khi được phê duyệt đặc biệt |
| `logOnly` có bị hiểu nhầm là “off” không? | Team biết `logOnly` vẫn có instrumentation |
| `maxAge` có giới hạn? | Không giữ history vô hạn mặc định |
| `trace` có bật thường xuyên? | Mặc định false; debug ngắn hạn khi cần |
| `autoPause` có policy? | Biết rằng timeline có thể thiếu khi panel đóng |
| Action/state có chứa PII/token? | Thiết kế tránh secret; sanitizer allowlist nếu cần |
| SSR/browser có phân biệt? | Không dùng browser globals trên server; scope theo request |
| Unit tests có phụ thuộc extension? | Không; reducer/Effect test deterministic |
| HTTP cancel đã được chứng minh? | `HttpTestingController`/Network, không chỉ timeline |
| NgRx SignalStore/local Signals có bị kỳ vọng tự hiện? | Không; chọn instrumentation phù hợp riêng |
| Build production đã được kiểm? | Entrypoint đúng và output không có debug ngoài ý muốn |

## 17. Bài tập thực hành

### Bài 1 — Tự quan sát timeline của Counter

Dùng `CounterComponent` và `counterReducer` ở mục 4 trong **local debug build** có `provideStoreDevtools({maxAge:25})`. Thực hiện bốn hành động:

```text
Tăng → Thêm 5 → Giảm → Đặt lại
```

Hãy ghi lại action type, payload nếu có, giá trị `counter.value` sau mỗi action và field `lastChange`. Xác minh kết quả bằng bảng ở mục 7 và giải thích vì sao bốn nút phải dispatch action từ handler thay vì đặt side effect vào `computed`.

### Bài 2 — Phân biệt `logOnly` với tắt instrumentation

Xét hai cấu hình:

```ts
// A: luôn đăng ký instrumentation, production ở log-only mode.
provideStoreDevtools({
  maxAge: 25,
  logOnly: !isDevMode()
});

// B: chỉ đăng ký instrumentation khi dev mode.
...(isDevMode()
  ? [provideStoreDevtools({ maxAge: 25 })]
  : []);
```

Ở production, cái nào vẫn kết nối được tới extension theo policy? Cái nào không đăng ký provider Devtools? Có thể dùng cấu hình B làm bằng chứng package đã bị loại khỏi bundle production không? Đề xuất giải pháp nếu yêu cầu kiểm soát source/build nghiêm ngặt.

### Bài 3 — Chọn policy cho ba môi trường

Bạn có ba môi trường:

- Local dev: dữ liệu hoàn toàn là fixture.
- Staging: một số dữ liệu sao chép từ production đã được gán ID giả nhưng phần mô tả có thể còn tên thật.
- Production: dữ liệu khách hàng thực và policy không cho phép debug extension.

Với từng môi trường, quyết định có bật Devtools không, giá trị `maxAge`/`autoPause`/`trace` nếu bật, và điều kiện riêng tư cần chứng minh.

### Bài 4 — Tìm secret trong một action

Giả sử một action:

```ts
const authSucceeded = createAction(
  '[Auth API] Login Succeeded',
  props<{
    email: string;
    accessToken: string;
    userId: string;
  }>()
);
```

Một developer đặt `actionsBlocklist: ['[Auth API] Login Succeeded']` rồi kết luận token không thể xuất hiện trong Devtools. Lập luận sai chỗ nào? Tạo một `actionSanitizer` chỉ trả `type`, nêu các biện pháp ngoài sanitizer cần dùng.

### Bài 5 — State sanitizer có đúng là data minimization?

Cho state:

```ts
{
  counter: { value: 3, lastChange: 'add' },
  courses: {
    status: 'success',
    ids: ['C-101'],
    entities: {
      'C-101': { title: 'Khóa học của khách hàng A' }
    }
  },
  auth: { accessToken: 'SECRET' }
}
```

Viết sanitizer để Devtools chỉ thấy `counter.value`, `courses.status`, số lượng Course và `auth:'[REDACTED]'`. Chứng minh với unit test rằng chuỗi `SECRET` và tên khách hàng không có trong JSON đã sanitize. Vì sao vẫn không được gọi sanitizer là giải pháp bảo mật đầy đủ?

### Bài 6 — Debug màn hình không nhận action success

Timeline Devtools chỉ có:

```text
[Courses Page] Load Requested { query: 'angular' }
[Courses Page] Load Requested { query: 'rxjs' }
[Auth] Courses Cleared
```

Không có `Load Succeeded`. Liệt kê ít nhất năm nguyên nhân có thể và cách kiểm bằng Browser Network panel, `HttpTestingController`, vị trí `catchError`, `switchMap`, `takeUntil` và cấu hình Devtools.

### Bài 7 — Một request đến trễ sau chuyển query

HTTP A cho query `angular` đang pending; người dùng nhập `rxjs`, HTTP B bắt đầu. A trả sau B. Kết quả UI có thể sai nếu code dùng nested subscriptions như thế nào? Vì sao chỉ nhìn action timeline không đủ chứng minh cancellation? Viết test `requestA.cancelled === true`.

### Bài 8 — Time travel và backend mutation

Người dùng gửi POST tạo đơn. Devtools có các action:

```text
[Order UI] Submit Requested
[Order API] Submit Succeeded
```

Sau đó người phát triển dùng time travel quay lại state trước `Submit Requested`. Đơn trên server có bị hủy không? Nếu cần “Hoàn tác tạo đơn” thực sự, hệ thống phải làm gì? Nêu rủi ro khi replay action có side effect.

### Bài 9 — Vì sao Devtools không thấy Signal local?

Một component:

```ts
readonly selectedTab = signal<'overview' | 'reviews'>('overview');
chooseReviews(): void {
  this.selectedTab.set('reviews');
}
```

Template hiển thị tab mới nhưng Redux DevTools không có action. Đây có phải lỗi `provideStoreDevtools` không? Nếu team dùng `@ngrx/signals` SignalStore, có tự động có timeline của global `@ngrx/store` hay không?

### Bài 10 — Gỡ lỗi hiệu năng trong dev build

Ứng dụng dispatch `[Pointer UI] Mouse Moved` khoảng 150 lần/giây; `maxAge` được đặt rất lớn và `trace:true`. Khi mở extension, tab chậm. Hãy đề xuất thay đổi cấu hình/nghiệp vụ và nêu rủi ro của việc chỉ tăng `maxAge` vô hạn để “giữ hết lịch sử”.

### Bài 11 — Unit test khi không có browser extension

Viết test cho `counterReducer(initialCounterState, increment())` và `selectCounterValue.projector(...)`. Test đó có cần `provideStoreDevtools` không? Test Effect nào mới thực sự chứng minh GET cũ bị hủy và GET mới thành công?

### Bài 12 — Build production không được chứa Devtools

Một nhóm kiểm thử thấy `isDevMode() === false` trong production và coi đó là đủ để kết luận package Devtools không nằm trong bundle. Bạn có đồng ý không? Mô tả cách dùng entrypoint/cấu hình riêng và kiểm artifact sau build.

### Bài 13 — NgRx feature key sai

Selector đọc:

```ts
createFeatureSelector<CounterState>('counter');
```

nhưng `provideStore({ counting: counterReducer })`. Devtools cho thấy action `[Counter UI] Increment` và state `counting.value` tăng, nhưng component đọc selector bị lỗi/undefined. Giải thích nguyên nhân, sửa theo hai cách và đề xuất test phòng ngừa.

### Bài 14 — SSR và dữ liệu phiên

Một app SSR giữ state `auth.user` trong một biến module-level và bật debug instrumentation trên server development. Nếu nhiều request đồng thời đến từ hai tài khoản, có rủi ro gì? Devtools extension thông thường có chạy trên Node server không? Đề xuất owner/scope và quy tắc serialize an toàn.

### Bài 15 — Chọn công cụ quan sát đúng

Với từng câu hỏi, chọn **Redux DevTools**, **Browser Network/HttpTestingController**, **Angular DevTools/performance**, hoặc **unit reducer/selector test**:

1. Action nào làm `status` đổi thành `error`?
2. GET C-101 có thực sự bị abort khi chọn C-202 không?
3. Template vì sao render chậm dù state reducer đúng?
4. Reducer có mutate input state không?
5. Sau logout, Store đã reset slice Course hay chưa?
6. POST đã commit trên server hay chưa?

## 18. Đáp án gợi ý và lập luận

1. **Bài 1:** Chuỗi value sau từng action: `1 → 6 → 5 → 0`; `lastChange` lần lượt `increment/add/decrement/reset`. Action type có tiền tố `[Counter UI]`; `Add Amount` mang `amount:5` nếu không sanitize. Handler phát command rõ nghĩa; `computed` dùng để dẫn xuất, không dùng để dispatch.
2. **Bài 2:** A vẫn register instrumentation production (chỉ `logOnly`), B không register khi `isDevMode()` false. B không tự chứng minh tree shaking vì source vẫn import package. Nếu policy yêu cầu loại mã, dùng production entrypoint/config không import Devtools và kiểm bundle thực tế.
3. **Bài 3:** Local fixture: bật với `maxAge:25`, `autoPause:true`, `trace:false` mặc định. Staging dù ID giả vẫn có thể rò tên thật, nên chưa đủ điều kiện; cần dọn/anonymize dữ liệu thật hoặc tắt, và chỉ bật có phê duyệt. Production: không instrumentation; dùng observability riêng đã sanitize.
4. **Bài 4:** Blocklist chỉ lọc một action type khỏi timeline, không chứng minh token biến mất khỏi state snapshot, log hay network. `actionSanitizer: action => ({type:action.type})` giảm payload đưa tới extension. Thiết kế tránh token trong Store/action, giới hạn môi trường, làm sạch state và kiểm soát export/bundle/extension.
5. **Bài 5:** Hàm `sanitizeStateForDevtools` ở mục 9 chỉ chiếu các field an toàn và thay auth bằng `[REDACTED]`; test bằng `JSON.stringify` không có `SECRET` hay tên khách hàng. Browser thật vẫn có state/HTTP và nguồn rò khác; sanitizer chỉ là một lớp tối thiểu hóa dữ liệu hiển thị ở Devtools.
6. **Bài 6:** Query thứ hai dùng `switchMap` hủy A; logout dùng `takeUntil` hủy B; Effect có thể chưa đăng ký; HTTP có thể lỗi và inner/outer `catchError` sai; action success có thể bị filter trong extension hoặc recording đang pause; backend chưa response; selector/reducer không xử lý action. Kiểm request/`cancelled`, action timeline, network, Effects registration và policy recorder.
7. **Bài 7:** Nested `subscribe` có thể để A trả sau rồi ghi đè state B. `switchMap` newest-wins nên cần test `HttpTestingController`: dispatch load A → `expectOne` A; dispatch B → `expect(requestA.cancelled).toBeTrue()`; flush B → assert state query B. Timeline không hiển thị cancellation network như một action bắt buộc.
8. **Bài 8:** Time travel phía client **không** hoàn tác đơn server. Cần mutation hủy đơn/compensation do backend cho phép và kiểm tra trạng thái/điều kiện; tránh replay thao tác POST như thể idempotent, cân nhắc idempotency key và correlation ID.
9. **Bài 9:** Không phải lỗi. Signal local không dispatch NgRx global Store action. `@ngrx/signals` SignalStore có mô hình khác và không tự được instrument bởi `@ngrx/store-devtools`; cần công cụ/tích hợp riêng nếu muốn ghi lịch sử.
10. **Bài 10:** Giảm action high-frequency gửi vào global Store (throttle/chỉ lưu trạng thái thật sự có giá trị), `maxAge` hữu hạn, `trace:false`, `autoPause:true`, sanitizer cho payload lớn, filter noise và đo profile. `maxAge` quá lớn cộng trace có thể làm tăng bộ nhớ/CPU và rủi ro lưu dữ liệu nhạy cảm.
11. **Bài 11:** Reducer và selector thuần không cần Devtools. Test HTTP với `provideEffects`, `provideStore`, `provideHttpClientTesting` như mục 13; assert `requestA.cancelled` và state thành công cho B. Không dùng extension UI trong unit test.
12. **Bài 12:** Không đồng ý. Không gọi provider ở runtime khác với không còn code import trong bundle. Dùng config/entrypoint production riêng không import package, CI kiểm output/runtime theo tiêu chuẩn, không xem `isDevMode` là biện pháp bảo mật duy nhất.
13. **Bài 13:** Selector chọn slice `'counter'` nhưng Store chỉ đăng ký `'counting'`. Sửa selector thành `'counting'` hoặc đăng ký reducer dưới key `'counter'`. Unit test selector và integration test với root Store/providers để phát hiện mismatch.
14. **Bài 14:** Module-global auth state ở SSR có nguy cơ rò dữ liệu giữa request người dùng. Server Node không có extension browser theo cách thông thường; cần scope Store/auth theo request, không serialize secret vào HTML và không dùng debug instrumentation toàn cục trên server production.
15. **Bài 15:** (1) Redux DevTools action/state diff; (2) Browser Network hoặc `HttpTestingController`, đặc biệt kiểm `cancelled`; (3) Angular DevTools/performance; (4) reducer unit test; (5) Redux DevTools kết hợp reducer test; (6) bằng chứng backend/API/transaction log có phân quyền — Network chỉ cho biết response phía client, không bảo đảm chắc chắn hậu quả server trong mọi tình huống.

## 19. Kết luận và quy trình áp dụng

**Store Devtools nên được tích hợp như một công cụ debug có giới hạn, không phải một dependency nghiệp vụ.** Một triển khai tốt bảo đảm ba điều:

1. **Đúng state:** reducers, selectors và Effects hoạt động với hoặc không có extension; Devtools chỉ giúp quan sát action → state.
2. **Đúng môi trường:** local có fixture thì bật; staging phải đánh giá quyền/dữ liệu; production mặc định không đăng ký instrumentation. `logOnly` không thay thế việc loại Devtools khỏi runtime/build.
3. **Đúng trách nhiệm:** Devtools cho timeline và diff; Network/HTTP testing chứng minh request/cancellation; unit tests bảo đảm reducer/selector/Effect; backend chịu trách nhiệm authorization và kết quả mutation.

Khi đưa một feature mới vào NgRx, hãy làm theo vòng ngắn:

```text
1. Định nghĩa action theo ý định + nguồn phát.
2. Viết reducer thuần, selector và unit tests.
3. Nếu có HTTP: Effect + switchMap/concatMap/exhaustMap thích hợp,
   catchError đúng vị trí, test hủy request/trạng thái lỗi.
4. Đăng ký root Store và đúng feature providers.
5. Chỉ trong debug build: thêm Store Devtools, maxAge hữu hạn,
   autoPause, trace có chủ đích, redaction nếu cần.
6. Mở extension, tái hiện bug với dữ liệu giả, xem action/state diff.
7. Viết regression test cho lỗi đã tìm thấy.
8. Kiểm production build không đưa instrumentation ngoài policy.
```

Trong mô-đun Angular reactive programming, **Signals** cung cấp cách đọc state dễ dàng từ template; **RxJS** xử lý các luồng bất đồng bộ và hủy request; **NgRx Store** đặt các transition toàn cục sau actions/reducers có thể kiểm chứng. **Store Devtools** giúp nhìn rõ những transition ấy, nhưng chỉ hữu ích khi được bật **đúng nơi, đúng mục đích, đúng mức dữ liệu được phép quan sát**.

## Tài liệu tham khảo

- [NgRx — Store Devtools](https://ngrx.io/guide/store-devtools): cách đăng ký `provideStoreDevtools`, các tùy chọn khởi đầu và extension.
- [NgRx — StoreDevtoolsConfig API](https://ngrx.io/api/store-devtools/StoreDevtoolsConfig): `maxAge`, `logOnly`, `autoPause`, `trace`, `traceLimit`, `connectInZone`, sanitizer và action filters.
- [NgRx — StoreDevtoolsModule API](https://ngrx.io/api/store-devtools/StoreDevtoolsModule): `StoreDevtoolsModule.instrument` cho NgModule.
- [NgRx — Store guide](https://ngrx.io/guide/store): `createAction`, `createReducer`, `provideStore`, selectors và Store.
- [NgRx — Effects guide](https://ngrx.io/guide/effects): `createEffect`, `provideEffects`, HTTP và xử lý lỗi.
- [NgRx — Store API](https://ngrx.io/api/store/Store): `selectSignal`, `select` và `dispatch`.
- [NgRx — Store testing](https://ngrx.io/guide/store/testing): MockStore và chiến lược unit test.
- [NgRx — Router Store](https://ngrx.io/guide/router-store): trường hợp cần ghi router state vào NgRx global Store.
- [NgRx — Signals](https://ngrx.io/guide/signals): NgRx SignalStore có cơ chế state riêng, không đồng nghĩa global Store instrumentation.
- [Redux DevTools — Browser extension](https://github.com/reduxjs/redux-devtools): extension và kiến thức về action/state history.
- [Redux DevTools — Extension arguments](https://github.com/reduxjs/redux-devtools/blob/main/extension/docs/API/Arguments.md): maxAge, trace, serialize và hành vi cấu hình extension.
- [Angular — isDevMode](https://angular.dev/api/core/isDevMode): nhận biết Angular dev mode, không phải security policy hoàn chỉnh.
- [Angular — Dependency injection](https://angular.dev/guide/di): provider scope, root/injector và phân biệt môi trường.
- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed` và cách state cập nhật UI.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne`, `flush`, `cancelled`.
- [Angular — SSR](https://angular.dev/guide/ssr): rendering trên server, giới hạn browser APIs và dữ liệu theo request.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy inner Observable khi input mới đến.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): kết thúc subscription theo notifier.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): kiểm thử operator/timing ngoài browser Devtools.






