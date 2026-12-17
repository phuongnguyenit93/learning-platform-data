# Tách orchestration phức tạp thành các bước có thể kiểm thử

Một màn hình Angular cho phép khách hàng đặt thuê thiết bị. Người dùng chọn thiết bị và khoảng ngày, ứng dụng phải **kiểm tra còn hàng**, **lấy báo giá**, **cho xem lại**, rồi **tạo đơn thuê** sau khi người dùng xác nhận. Nếu sửa ngày trong khi báo giá cũ đang chờ, không được hiển thị báo giá của lựa chọn trước. Nếu đã gửi lệnh đặt thuê mà mạng mất phản hồi, ứng dụng không được mặc định rằng server chưa tạo đơn để rồi gửi một lệnh mới gây trùng.

Khi tất cả được nhét vào một NgRx Effect dài hàng trăm dòng, các quy tắc “chỉ gửi bước B sau khi A đạt”, “bỏ response lỗi thời”, “không nhân đôi POST” và “lỗi bước nào xử lý ở bước ấy” rất khó kiểm thử. **Tách orchestration thành các bước có hợp đồng rõ ràng** giúp kiểm tra riêng logic quyết định, từng HTTP side effect và toàn bộ chuyển trạng thái.

Bài thuộc chương **NgRx Effects** của **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; phối hợp đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử state transitions. Trọng tâm là **tách orchestration phức tạp thành các bước có thể kiểm thử**, không phải chia nhỏ một hàm bằng mọi giá.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện một Effect đang gánh quá nhiều trách nhiệm: validation, quyết định bước, HTTP, retry, mutation state và thông báo UI.
2. Phân biệt **event/action**, **guard**, **pure reducer**, **Effect side effect**, **API adapter** và **view model**.
3. Chia workflow nhiều bước thành các action outcomes có ý nghĩa: kiểm tra → báo giá → xác nhận → đặt thuê.
4. Giữ phần kiểm tra dữ liệu và chuyển trạng thái **thuần** để test không cần Angular/HTTP.
5. Thiết kế NgRx Effects mà mỗi Effect có một nguồn sự kiện, một trách nhiệm bất đồng bộ và một chính sách concurrency.
6. Dùng `switchMap`, `takeUntil` và `exhaustMap` đúng ngữ nghĩa; phân biệt hủy GET với tính idempotent của POST.
7. Gắn `requestId` và `submitAttempt` để chống kết quả cũ cập nhật state mới.
8. Kiểm tra state hiện hành **trước khi Effect mở HTTP**, kể cả khi action trễ hoặc không hợp lệ vẫn được phát.
9. Dùng `catchError` bên trong inner Observable để Effect tiếp tục sống sau một lỗi HTTP.
10. Kiểm thử riêng pure functions, reducer, Effects và integration bằng `HttpTestingController`.
11. Kiểm chứng request bị hủy, thứ tự bước, số HTTP, phản hồi thiếu dữ liệu và retry với cùng khóa ý định.
12. Kết hợp một façade đọc state bằng `Store.selectSignal`/`Store.select` mà không chuyển orchestration sang Angular template.
13. Xác định giới hạn của client cancellation, route-scoped Effects và khôi phục tiến trình phía server.

## 2. Orchestration là điều phối sự kiện và tác vụ, không phải tính toán trong selector

Một quy trình nhiều bước có hai loại công việc:

- **Tính toán/quyết định thuần:** input có hợp lệ không, response thuộc request nào, state nào được phép chuyển sang bước kế?
- **Side effects:** gọi HTTP, hủy subscription, ghi log, điều hướng sau khi hoàn tất, tương tác storage.

Trong NgRx:

```mermaid
flowchart LR
    UI[Component/Facade] --> CMD[Action: yêu cầu thao tác]
    CMD --> RED[Reducer: chuyển trạng thái]
    CMD --> EFF[Effect: điều phối IO]
    RED --> STORE[NgRx Store]
    STORE --> SEL[Selector/View Model]
    SEL --> UI
    EFF --> API[HTTP Adapter]
    API --> EFF
    EFF --> OUT[Action: kết quả]
    OUT --> RED
    OUT --> EFF
```

Một **outcome action** từ bước A có thể là sự kiện kích hoạt Effect của bước B. Nhưng bước B phải kiểm tra reducer **đã chấp nhận** outcome A trước khi mở HTTP; việc action xuất hiện không đồng nghĩa nó hợp lệ với state hiện tại.

### 2.1. Dấu hiệu một “mega-Effect”

```ts
// Anti-pattern: sketch để nhìn thấy độ khó của thiết kế.
loadAndReserve$ = createEffect(() => this.actions$.pipe(
  ofType(FlowActions.startClicked),
  switchMap(action => this.api.check(action.input).pipe(
    switchMap(check => this.api.quote(check.token).pipe(
      switchMap(quote => this.api.reserve(quote.quoteId)),
    )),
    catchError(error => {
      // Đây là lỗi check, quote hay reserve?
      // Lệnh reserve có thể đã commit chưa?
      return of(FlowActions.failed({ message: 'Lỗi' }));
    }),
  )),
));
```

Vấn đề không nằm ở việc có nhiều `switchMap`. Các lỗi sâu hơn:

- Không có bước **xem lại/chờ người dùng xác nhận** trước POST.
- Một operator `switchMap` ở ngoài có thể unsubscribe **cả POST**, nhưng backend có thể đã commit.
- Một `catchError` chung không cho biết lỗi xảy ra ở bước nào.
- Không có `requestId` hay guard chặn báo giá cũ.
- Không có request-idempotency cho retry.
- Muốn test bước Quote phải dựng cả Check; muốn test lỗi reserve phải chạy cả chain.
- Không có hợp đồng làm rõ cái gì được hủy khi người dùng Back.
- Nếu Effect chạy lại sau refactor, khó chứng minh mỗi action chỉ mở đúng request mong muốn.

**Tách hợp lý** là tách theo **ranh giới nghiệp vụ và outcome có thể quan sát**, chứ không nhất thiết một hàm/Effect cho mỗi dòng `map`.

## 3. Use case: tạo đơn thuê thiết bị qua bốn bước

Giả định ứng dụng có các endpoint:

1. `GET /api/rentals/availability` với mã thiết bị và ngày bắt đầu/kết thúc → trả `available` cùng `holdToken` tạm thời.
2. `GET /api/rentals/quote` dùng `holdToken` và thông tin chọn → trả `quoteId`, giá tiền.
3. Người dùng đọc báo giá rồi nhấn **Xác nhận**.
4. `POST /api/rentals` dùng `quoteId` và khóa `Idempotency-Key` để tạo một ý định đặt thuê → trả `rentalId`.

Các endpoint là **giả định học tập**, không phải khẳng định API của một sản phẩm đang tồn tại. Backend phải kiểm tra quyền, tính hợp lệ của ngày, giá, thời hạn token, tình trạng thiết bị và cung cấp hợp đồng idempotency/tra cứu đơn sau mất mạng.

### 3.1. Tại sao có hai nhóm concurrency khác nhau?

| Tác vụ | Có thể thay kết quả cũ bằng mới? | Policy thường hợp lý |
| --- | --- | --- |
| GET availability khi người dùng chọn ngày khác | Có | Latest-only; hủy/unsubscribe request cũ |
| GET quote cho lựa chọn vừa kiểm tra | Có | Hủy nếu bắt đầu preview mới hoặc Back |
| POST tạo đơn thuê đã xác nhận | **Không thể coi như chỉ đọc** | Không gửi trùng; giữ khóa idempotency khi retry, tra cứu kết quả |
| Tra cứu trạng thái đơn sau timeout | Có thể gọi lại | GET có scope đúng, kết quả server là nguồn xác nhận |

**Hủy subscription của POST không chứng minh server rollback.** Dù `HttpClient` ngừng theo dõi response, server có thể đã ghi nhận đơn. Bởi vậy không sao chép mù quáng chính sách `switchMap` của GET sang lệnh ghi.

### 3.2. Các trạng thái hợp lệ

| State | Dữ liệu kèm theo | Người dùng được làm gì? |
| --- | --- | --- |
| `editing` | Input thuê, lỗi trước đó nếu có | Sửa input, yêu cầu kiểm tra |
| `checking` | Input cố định, `requestId` | Back hoặc thay yêu cầu preview |
| `quoting` | Input, `requestId`, `holdToken` | Back hoặc thay yêu cầu preview |
| `review` | Input, quote đã xác minh | Xem giá, Back, xác nhận |
| `reserving` | Input, quote, `intentId`, `submitAttempt` | Chờ; không gửi lần hai |
| `reserveUnknown` | Input, quote, **cùng intentId** | Tra cứu server hoặc retry an toàn theo contract |
| `done` | Quote, `rentalId` đã được server xác nhận | Xem biên nhận, bắt đầu đơn mới |

Không có trạng thái “vừa đang GET quote vừa đã có biên nhận”. Một union TypeScript thể hiện rõ dữ liệu nào chỉ tồn tại sau khi kết quả được chấp nhận.

### 3.3. Sơ đồ workflow

```mermaid
stateDiagram-v2
    [*] --> editing
    editing --> checking: PREVIEW_REQUESTED [input đạt guard]
    checking --> quoting: AVAILABILITY_CONFIRMED [requestId đúng]
    checking --> editing: PREVIEW_FAILED
    quoting --> review: QUOTE_SUCCEEDED [requestId đúng]
    quoting --> editing: PREVIEW_FAILED
    checking --> editing: BACK_REQUESTED / cancel GET
    quoting --> editing: BACK_REQUESTED / cancel GET
    review --> editing: BACK_REQUESTED / bỏ quote cũ
    review --> reserving: CONFIRM_REQUESTED / POST
    reserving --> done: RESERVATION_SUCCEEDED [attempt đúng]
    reserving --> reserveUnknown: RESERVATION_UNCONFIRMED
    reserveUnknown --> reserving: RETRY_REQUESTED / POST cùng intent
    done --> editing: START_NEW_REQUESTED
```

Workflow chỉ có **một phiên thuê đang hoạt động** cho một feature state slice. Nếu cần nhiều widget/đơn đồng thời, state và cancellation phải được keyed theo `flowId`; dùng một action Back chung khi có nhiều phiên sẽ hủy nhầm request.

## 4. Bước 0: định nghĩa hợp đồng thuần và validation ban đầu

### 4.1. Input và response domain

```ts
export type RentalInput = Readonly<{
  itemId: string;
  startDay: string; // dạng YYYY-MM-DD
  endDay: string;   // dạng YYYY-MM-DD
}>;

export type Quote = Readonly<{
  quoteId: string;
  totalVnd: number; // số nguyên VND, không phải cent
  currency: 'VND';
}>;

export type PreviewFailure =
  | 'invalid-input'
  | 'unavailable'
  | 'network'
  | 'invalid-response';

export const EMPTY_RENTAL_INPUT: RentalInput = {
  itemId: '',
  startDay: '',
  endDay: '',
};
```

`YYYY-MM-DD` được dùng để so sánh theo dạng chuẩn cố định. Hàm kiểm tra phía client trong bài chỉ kiểm tra **cú pháp cơ bản** và `startDay <= endDay`; nó **chưa bảo đảm ngày có thật trong lịch** (ví dụ `2027-02-30` vẫn khớp regex), múi giờ hoặc quy tắc thuê. Backend phải xác thực đầy đủ.

### 4.2. Pure guard và kiểm tra response

```ts
const DAY_SHAPE = /^\d{4}-\d{2}-\d{2}$/;

export function isValidRentalInput(input: RentalInput): boolean {
  return input.itemId.trim().length > 0 &&
    DAY_SHAPE.test(input.startDay) &&
    DAY_SHAPE.test(input.endDay) &&
    input.startDay <= input.endDay;
}

export function isValidQuote(value: unknown): value is Quote {
  if (typeof value !== 'object' || value === null) {
    return false;
  }

  const quote = value as Partial<Quote>;
  return typeof quote.quoteId === 'string' &&
    quote.quoteId.trim().length > 0 &&
    typeof quote.totalVnd === 'number' &&
    Number.isSafeInteger(quote.totalVnd) &&
    quote.totalVnd >= 0 &&
    quote.currency === 'VND';
}
```

Dù TypeScript đã khai báo kiểu response, JSON từ HTTP **không được runtime type checker của TypeScript xác minh**. Ở production, adapter nên parse/validate đầy đủ response schema; guard tối giản trên đây chỉ diễn tả các trường tối quan trọng cho ví dụ.

### 4.3. Vì sao tách guard thành hàm thuần?

```ts
// Hàm thuần được test không cần TestBed.
expect(isValidRentalInput({
  itemId: 'CAM-01',
  startDay: '2027-01-10',
  endDay: '2027-01-12',
})).toBeTrue();

expect(isValidRentalInput({
  itemId: 'CAM-01',
  startDay: '2027-01-12',
  endDay: '2027-01-10',
})).toBeFalse();
```

Nếu validator bị nhét vào `switchMap` hoặc một selector đọc state toàn cục, phải dựng cả pipeline để test một điều kiện đơn giản. Tách guard giúp **phần quyết định đơn giản có test ngắn** và quy định khi nào được phép mở HTTP.

## 5. State union: mỗi bước chỉ chứa dữ liệu có ý nghĩa

```ts
export type RentalFlowState =
  | Readonly<{
      tag: 'editing';
      input: RentalInput;
      error: PreviewFailure | null;
    }>
  | Readonly<{
      tag: 'checking';
      input: RentalInput;
      requestId: number;
    }>
  | Readonly<{
      tag: 'quoting';
      input: RentalInput;
      requestId: number;
      holdToken: string;
    }>
  | Readonly<{
      tag: 'review';
      input: RentalInput;
      quote: Quote;
    }>
  | Readonly<{
      tag: 'reserving';
      input: RentalInput;
      quote: Quote;
      intentId: string;
      submitAttempt: number;
    }>
  | Readonly<{
      tag: 'reserveUnknown';
      input: RentalInput;
      quote: Quote;
      intentId: string;
    }>
  | Readonly<{
      tag: 'done';
      quote: Quote;
      rentalId: string;
    }>;

export const initialRentalState: RentalFlowState = {
  tag: 'editing',
  input: EMPTY_RENTAL_INPUT,
  error: null,
};
```

Một event `QUOTE_SUCCEEDED` không tự động hợp lệ vì nó chứa dữ liệu quote. Nó chỉ được chấp nhận khi reducer đang ở `quoting` với **đúng `requestId`**. Tương tự, một callback `RESERVATION_SUCCEEDED` cũ không được ghi đè trạng thái `done` của một intent mới.

`requestId` và `submitAttempt` chỉ là correlation IDs trong một phiên client; **không phải** idempotency keys và không thay validation backend. `intentId` là ID ổn định của **ý định POST**, phải được backend công nhận và bảo vệ chống ghi trùng.

### 5.1. Đường dữ liệu giữa các bước

```text
PREVIEW_REQUESTED(input, requestId=17)
  -> checking(input,17)
  -> GET availability
  -> AVAILABILITY_CONFIRMED(17,holdToken)
  -> quoting(input,17,holdToken)
  -> GET quote
  -> QUOTE_SUCCEEDED(17,quote)
  -> review(input,quote)
  -> người dùng xác nhận
  -> CONFIRM_REQUESTED(intentId='uuid-A',submitAttempt=18)
  -> reserving(input,quote,'uuid-A',18)
  -> POST reservation với Idempotency-Key='uuid-A'
  -> RESERVATION_SUCCEEDED(18,rentalId)
  -> done(quote,rentalId)
```

Từ `review` quay lại `editing` sẽ **loại bỏ quote và holdToken** theo kiểu state. Không có đường hợp lệ từ `editing` tới `reserving` mà không qua bước kiểm tra và báo giá.

## 6. Action contract: command từ UI khác outcome từ HTTP

Dùng `createActionGroup` tạo các action có payload được kiểm tra kiểu:

```ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

export const RentalFlowActions = createActionGroup({
  source: 'Rental Flow',
  events: {
    'Preview Requested': props<{
      input: RentalInput;
      requestId: number;
    }>(),
    'Availability Confirmed': props<{
      requestId: number;
      holdToken: string;
    }>(),
    'Preview Failed': props<{
      requestId: number;
      reason: PreviewFailure;
    }>(),
    'Quote Succeeded': props<{
      requestId: number;
      quote: Quote;
    }>(),
    'Back Requested': emptyProps(),
    'Confirm Requested': props<{
      intentId: string;
      submitAttempt: number;
    }>(),
    'Reservation Succeeded': props<{
      submitAttempt: number;
      rentalId: string;
    }>(),
    'Reservation Unconfirmed': props<{
      submitAttempt: number;
    }>(),
    'Retry Requested': props<{
      submitAttempt: number;
    }>(),
    'Start New Requested': emptyProps(),
  },
});
```

| Action | Ai thường phát? | Tại sao tồn tại? |
| --- | --- | --- |
| `previewRequested` | Facade/UI | Yêu cầu kiểm tra một snapshot input |
| `availabilityConfirmed` | Effect check | Outcome bước A, kích bước B |
| `previewFailed` | Effect check hoặc quote | Kết thúc preview bằng lỗi rõ |
| `quoteSucceeded` | Effect quote | Outcome bước B, mở review |
| `backRequested` | Facade/UI | Bỏ preview hoặc review, hủy GET liên quan |
| `confirmRequested` | Facade/UI | Một ý định POST mới, không tạo trùng |
| `reservationSucceeded` | Effect POST | Có biên nhận xác nhận |
| `reservationUnconfirmed` | Effect POST | Không biết chắc backend đã commit hay chưa |
| `retryRequested` | Facade/UI | Thử lại **cùng intentId**, attempt mới |
| `startNewRequested` | Facade/UI | Bắt đầu workflow mới sau done |

Outcome actions có `requestId` hoặc `submitAttempt` để reducer biết chúng thuộc tác vụ nào. Một action được dispatch **không có nghĩa** reducer đã chuyển trạng thái. Effects ở bước sau cần kiểm tra cả điều kiện này.

## 7. Reducer: state machine thuần với guards rõ ràng

```ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';

export const rentalFlowReducer = createReducer(
  initialRentalState,

  on(RentalFlowActions.previewRequested, (
    state,
    { input, requestId },
  ): RentalFlowState => {
    // Không tạo preview mới khi POST chưa xác nhận.
    if (state.tag === 'reserving' ||
        state.tag === 'reserveUnknown' ||
        state.tag === 'done' ||
        state.tag === 'review') {
      return state;
    }

    if (!isValidRentalInput(input)) {
      return {
        tag: 'editing',
        input,
        error: 'invalid-input',
      };
    }

    return { tag: 'checking', input, requestId };
  }),

  on(RentalFlowActions.availabilityConfirmed, (
    state,
    { requestId, holdToken },
  ): RentalFlowState => {
    if (state.tag !== 'checking' ||
        state.requestId !== requestId ||
        !holdToken.trim()) {
      return state;
    }

    return {
      tag: 'quoting',
      input: state.input,
      requestId,
      holdToken,
    };
  }),

  on(RentalFlowActions.previewFailed, (
    state,
    { requestId, reason },
  ): RentalFlowState => {
    if ((state.tag !== 'checking' &&
         state.tag !== 'quoting') ||
        state.requestId !== requestId) {
      return state;
    }

    return {
      tag: 'editing',
      input: state.input,
      error: reason,
    };
  }),

  on(RentalFlowActions.quoteSucceeded, (
    state,
    { requestId, quote },
  ): RentalFlowState => {
    if (state.tag !== 'quoting' ||
        state.requestId !== requestId ||
        !isValidQuote(quote)) {
      return state;
    }

    return {
      tag: 'review',
      input: state.input,
      quote,
    };
  }),

  on(RentalFlowActions.backRequested, (
    state,
  ): RentalFlowState => {
    if (state.tag === 'checking' ||
        state.tag === 'quoting' ||
        state.tag === 'review') {
      return {
        tag: 'editing',
        input: state.input,
        error: null,
      };
    }
    return state;
  }),

  on(RentalFlowActions.confirmRequested, (
    state,
    { intentId, submitAttempt },
  ): RentalFlowState => {
    if (state.tag !== 'review' || !intentId.trim()) {
      return state;
    }

    return {
      tag: 'reserving',
      input: state.input,
      quote: state.quote,
      intentId,
      submitAttempt,
    };
  }),

  on(RentalFlowActions.reservationSucceeded, (
    state,
    { submitAttempt, rentalId },
  ): RentalFlowState => {
    if (state.tag !== 'reserving' ||
        state.submitAttempt !== submitAttempt ||
        !rentalId.trim()) {
      return state;
    }

    return {
      tag: 'done',
      quote: state.quote,
      rentalId,
    };
  }),

  on(RentalFlowActions.reservationUnconfirmed, (
    state,
    { submitAttempt },
  ): RentalFlowState => {
    if (state.tag !== 'reserving' ||
        state.submitAttempt !== submitAttempt) {
      return state;
    }

    return {
      tag: 'reserveUnknown',
      input: state.input,
      quote: state.quote,
      intentId: state.intentId,
    };
  }),

  on(RentalFlowActions.retryRequested, (
    state,
    { submitAttempt },
  ): RentalFlowState => {
    if (state.tag !== 'reserveUnknown') return state;

    return {
      tag: 'reserving',
      input: state.input,
      quote: state.quote,
      intentId: state.intentId,
      submitAttempt,
    };
  }),

  on(RentalFlowActions.startNewRequested, (
    state,
  ): RentalFlowState =>
    state.tag === 'done'
      ? initialRentalState
      : state,
  ),
);

export const rentalFlowFeature = createFeature({
  name: 'rentalFlow',
  reducer: rentalFlowReducer,
});

export const selectRentalFlowState =
  rentalFlowFeature.selectRentalFlowState;
```

**Điểm cần quan sát:**

- `previewRequested` tới lần thứ hai trong `checking`/`quoting` sẽ thay bằng snapshot mới, còn `previewRequested` ở `reserving` bị từ chối.
- `quoteSucceeded` chỉ được chấp nhận sau `availabilityConfirmed` hợp lệ và khi `requestId` còn khớp.
- `backRequested` trong `checking`/`quoting` đưa về editing, còn ở `reserving` **không được dùng như lệnh hủy giao dịch**.
- `retryRequested` giữ nguyên `intentId` của ý định POST.
- Event outcome cũ hoặc không đúng bước trả lại **chính state hiện tại**; không phát sinh dữ liệu mới.

### 7.1. Mô hình hóa không đồng nghĩa “action là command tự động hợp lệ”

Một lỗi tinh vi:

```ts
// Sai về mặt trách nhiệm:
ofType(RentalFlowActions.availabilityConfirmed),
switchMap(action => api.quote(/* ... */)),
```

Nếu action `availabilityConfirmed` đến trễ sau khi user Back, reducer có thể **bỏ qua** outcome đó. Nhưng Effect ở trên vẫn thấy action và sẽ gọi quote. Vì vậy **Effect của bước sau phải so state đã được reducer chấp nhận** trước khi mở HTTP. Mục 10 sẽ giải quyết bằng `concatLatestFrom` và guard `tag/requestId`.

### 7.2. Reducer không tự subscribe HTTP

Reducer chỉ nhận action và trả state mới. Không gọi `api.check`, `api.quote`, `api.reserve` hay `store.dispatch` từ reducer. Điều này giúp unit test chỉ cần một `state + action` và có kết quả deterministic.

Đối với request cũ bị hủy khi Back, **reducer quyết định** state không còn chờ; **Effects quyết định** unsubscribe Observable đang chờ. Hai tầng bổ sung nhau: một tầng chặn tác dụng của response cũ, tầng kia giảm công việc/network không còn cần thiết.

## 8. Bước 1: ranh giới HTTP và mapping kết quả thuần

### 8.1. API adapter chỉ nói chuyện với mạng

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';

export type AvailabilityResponse = Readonly<{
  available: boolean;
  holdToken?: string;
}>;

export type ReservationResponse = Readonly<{
  rentalId: string;
}>;

@Injectable({ providedIn: 'root' })
export class RentalFlowApi {
  private readonly http = inject(HttpClient);

  check(input: RentalInput): Observable<AvailabilityResponse> {
    return this.http.get<AvailabilityResponse>(
      '/api/rentals/availability',
      {
        params: {
          itemId: input.itemId,
          startDay: input.startDay,
          endDay: input.endDay,
        },
      },
    );
  }

  quote(
    input: RentalInput,
    holdToken: string,
  ): Observable<Quote> {
    return this.http.get<Quote>(
      '/api/rentals/quote',
      {
        params: {
          itemId: input.itemId,
          startDay: input.startDay,
          endDay: input.endDay,
        },
        headers: {
          'X-Availability-Token': holdToken,
        },
      },
    );
  }

  reserve(
    input: RentalInput,
    quote: Quote,
    intentId: string,
  ): Observable<ReservationResponse> {
    return this.http.post<ReservationResponse>(
      '/api/rentals',
      {
        itemId: input.itemId,
        startDay: input.startDay,
        endDay: input.endDay,
        quoteId: quote.quoteId,
      },
      {
        headers: {
          'Idempotency-Key': intentId,
        },
      },
    );
  }
}
```

**Hợp đồng backend giả định:**

- `check` và `quote` là các thao tác tra cứu/ước tính có thể bỏ kết quả cũ. `holdToken` liên kết báo giá với lần kiểm tra tương ứng và không được lộ trong log công khai.
- `quote` tuy dùng GET vẫn phải kiểm tra token, phạm vi user/tenant, ngày và hiệu lực giá. Nếu báo giá có side effect tạo giữ chỗ ở backend, cần chính sách hủy/timeout riêng; không suy rằng GET luôn không có hệ quả hệ thống.
- `reserve` sử dụng **cùng `Idempotency-Key` trên mọi retry của một intent**. Backend phải thực sự thực thi idempotency, xác minh payload không thay đổi và có cơ chế truy vấn kết quả. Header tự nó không tự bảo đảm chỉ ghi một lần.
- Các kiểu generic TypeScript của `HttpClient` **không runtime-validate JSON**. Hàm mapping sau đây xử lý trường cần thiết, nhưng production nên dùng schema validation đầy đủ.

### 8.2. Chuyển availability response thành action bằng hàm thuần

```ts
export function availabilityOutcome(
  requestId: number,
  response: unknown,
) {
  if (typeof response !== 'object' || response === null) {
    return RentalFlowActions.previewFailed({
      requestId,
      reason: 'invalid-response',
    });
  }

  const result = response as Partial<AvailabilityResponse>;

  if (result.available === false) {
    return RentalFlowActions.previewFailed({
      requestId,
      reason: 'unavailable',
    });
  }

  if (result.available === true &&
      typeof result.holdToken === 'string' &&
      result.holdToken.trim()) {
    return RentalFlowActions.availabilityConfirmed({
      requestId,
      holdToken: result.holdToken,
    });
  }

  return RentalFlowActions.previewFailed({
    requestId,
    reason: 'invalid-response',
  });
}
```

HTTP 200 với `available:false` là **kết quả nghiệp vụ không đạt**, không phải network error. HTTP 200 với `available:true` nhưng thiếu token cũng không được chuyển thành bước Quote: nó là **response không đủ dữ kiện**.

### 8.3. Tách mapping báo giá và biên nhận

```ts
export function quoteOutcome(
  requestId: number,
  response: unknown,
) {
  return isValidQuote(response)
    ? RentalFlowActions.quoteSucceeded({
        requestId,
        quote: response,
      })
    : RentalFlowActions.previewFailed({
        requestId,
        reason: 'invalid-response',
      });
}

export function reservationOutcome(
  submitAttempt: number,
  response: unknown,
) {
  if (typeof response === 'object' &&
      response !== null &&
      'rentalId' in response &&
      typeof response.rentalId === 'string' &&
      response.rentalId.trim()) {
    return RentalFlowActions.reservationSucceeded({
      submitAttempt,
      rentalId: response.rentalId,
    });
  }

  // Không nhận được biên nhận đáng tin cậy.
  return RentalFlowActions.reservationUnconfirmed({
    submitAttempt,
  });
}
```

Ba mapping functions có thể test **không dựng Store, Effects, TestBed hay HTTP**. Khi thay API DTO, lỗi response được xử lý tại boundary thay vì len lỏi vào reducer hoặc template.

Với `reservationOutcome`, một response thiếu biên nhận dẫn đến `reserveUnknown` vì không thể khẳng định đã đặt thuê thành công; không tự nhận là server chưa tạo đơn.

## 9. Bước 2: Effect kiểm tra khả dụng và thay phiên GET

File ý tưởng `rental-flow.effects.ts`. Các Effects bên dưới thuộc **cùng một class** để chia sẻ `Actions`, `Store` và API adapter, nhưng mỗi Effect là một pipeline riêng.

### 9.1. Nền tảng lớp Effects

```ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import {
  EMPTY,
  catchError,
  exhaustMap,
  filter,
  map,
  of,
  switchMap,
  takeUntil,
} from 'rxjs';

@Injectable()
export class RentalFlowEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(RentalFlowApi);

  // Các fields check$, quote$ và reserve$ được
  // định nghĩa trong cùng class ở mục 9–11.
}
```

`concatLatestFrom` trong `@ngrx/operators` lấy state **khi action tới** thay vì subscribe một source liên tục từ trước. Nó cho phép Effect kiểm tra state đã được reducer cập nhật sau action.

NgRx hỗ trợ nhiều cách viết Effects, bao gồm functional Effects. Ở đây dùng **class-based Effects** để minh họa rõ từng pipeline và dễ inspect trong unit test.

### 9.2. Effect của availability

```ts
// Field trong RentalFlowEffects:
readonly check$ = createEffect(() => this.actions$.pipe(
  ofType(RentalFlowActions.previewRequested),

  // Đọc state SAU khi reducer xử lý action.
  concatLatestFrom(() =>
    this.store.select(selectRentalFlowState),
  ),

  // Quan trọng: switchMap đứng ngoài guard bên trong.
  switchMap(([action, state]) => {
    // Preview input sai hoặc bị từ chối:
    // vẫn cần hủy GET cũ, nhưng không tạo GET mới.
    if (state.tag !== 'checking' ||
        state.requestId !== action.requestId) {
      return EMPTY;
    }

    return this.api.check(state.input).pipe(
      map(response =>
        availabilityOutcome(action.requestId, response),
      ),
      catchError(() => of(
        RentalFlowActions.previewFailed({
          requestId: action.requestId,
          reason: 'network',
        }),
      )),
      takeUntil(this.actions$.pipe(
        ofType(RentalFlowActions.backRequested),
      )),
    );
  }),
));
```

### 9.3. Tại sao guard phải ở bên trong `switchMap`?

Giả sử:

1. `PREVIEW_REQUESTED(A)` hợp lệ → mở GET A.
2. Người dùng nhập một khoảng ngày không hợp lệ, phát `PREVIEW_REQUESTED(B)`.
3. Reducer từ chối mở GET B, chuyển về editing có lỗi.

Nếu viết `filter(valid)` **trước `switchMap`**, action B bị lọc, nên `switchMap` **không hề nhận B** và không unsubscribe GET A. Cách ở trên để mọi `previewRequested` đi qua `switchMap`; B vẫn **thay thế** inner A rồi trả `EMPTY`. Vì thế GET A được hủy, mà B không tạo request mới.

Một `backRequested` riêng được xử lý qua `takeUntil` trong inner để hủy GET khi người dùng Back mà không phát preview mới.

**Không hiểu nhầm:** unsubscribe GET A là hủy subscription/có thể abort network ở client, **không bảo đảm server không từng xử lý A**. State guard còn bảo vệ nếu outcome A tới muộn qua một đường không bị hủy.

### 9.4. Vì sao `catchError` nằm trong inner HTTP?

Nếu `catchError` ở bên ngoài toàn bộ pipeline và nó làm Effect complete sau một lỗi, các lần preview tiếp theo có thể không còn được xử lý. Đặt `catchError` trong request-specific inner biến error thành action `previewFailed`, **giữ outer Effect sống** để chờ command tiếp theo.

Đừng bắt mọi lỗi thành `of(null)` nếu `null` bị hiểu là “thiết bị còn hàng”. Lỗi network khác với kết quả nghiệp vụ `available:false`.

## 10. Bước 3: Effect báo giá chỉ chạy sau khi outcome được reducer chấp nhận

### 10.1. Nguyên tắc không mở HTTP chỉ vì nghe một action

`availabilityConfirmed` là action có thể bị gửi trễ, bị dispatch nhầm, hoặc đến từ một nguồn không còn hợp lệ. Reducer chỉ chấp nhận khi đang `checking` với `requestId` phù hợp. Khi đó state thành `quoting` và chứa `holdToken`.

Effect báo giá đọc state, kiểm tra `tag/requestId` rồi mới gọi API.

### 10.2. Effect của Quote

```ts
// Field trong cùng RentalFlowEffects:
readonly quote$ = createEffect(() => this.actions$.pipe(
  ofType(RentalFlowActions.availabilityConfirmed),
  concatLatestFrom(() =>
    this.store.select(selectRentalFlowState),
  ),

  // Stale outcome hoặc reducer không chấp nhận:
  // không phát quote HTTP.
  filter(([action, state]) =>
    state.tag === 'quoting' &&
    state.requestId === action.requestId,
  ),

  // Một quote job đang chạy trong workflow này.
  // Bỏ action confirmed lặp cho cùng phiên.
  exhaustMap(([action, state]) => {
    if (state.tag !== 'quoting') return EMPTY;

    return this.api.quote(
      state.input,
      state.holdToken,
    ).pipe(
      map(response =>
        quoteOutcome(action.requestId, response),
      ),
      catchError(() => of(
        RentalFlowActions.previewFailed({
          requestId: action.requestId,
          reason: 'network',
        }),
      )),
      takeUntil(this.actions$.pipe(
        ofType(
          RentalFlowActions.previewRequested,
          RentalFlowActions.backRequested,
        ),
      )),
    );
  }),
));
```

**Hai hàng rào bảo vệ cùng tồn tại:**

1. `filter` theo state hiện hành ngăn một `availabilityConfirmed` **lỗi thời** mở request Quote.
2. `exhaustMap` ngăn action confirmed **trùng lặp** mở thêm quote trong khi request đầu đang chờ. Nếu người dùng phát preview mới, `takeUntil` ngắt quote cũ; sau khi availability mới thành công, quote mới có thể bắt đầu.

Chọn `exhaustMap` ở bước Quote là một lựa chọn phù hợp với **một workflow active** và các event lặp cần bị bỏ qua. Không dùng một `exhaustMap` áp dụng cho cả luồng preview, vì nếu người dùng đổi input thật trong khi checking, preview mới phải thay thế công việc cũ.

### 10.3. Lý do không chỉ dựa vào `requestId`

Trường hợp có thể xảy ra:

```text
t0  checking(requestId=10), GET availability A đang chờ
t1  BACK -> editing; HTTP A bị unsubscribe
t2  PREVIEW_REQUESTED(requestId=11) -> checking(11)
t3  Một hệ thống khác phát AVAILABILITY_CONFIRMED(10)
    -> reducer bỏ qua
    -> quote Effect cũng bỏ qua vì state đang checking(11)
t4  AVAILABILITY_CONFIRMED(11) -> quoting(11)
    -> chỉ mở quote cho request 11
```

Nếu bỏ state guard ở Effect Quote, action ở t3 vẫn có thể khởi động một HTTP quote vô ích. Reducer vẫn ngăn kết quả cũ ghi vào review, nhưng **chi phí request, side effects của API và khả năng rò token** vẫn không được kiểm soát.

### 10.4. Duplicate event khi đang quoting

Một lần `availabilityConfirmed(11)` đã chuyển state sang `quoting(11)`. Nếu ai đó lại phát **cùng action 11** khi Quote HTTP đang pending, reducer không tạo transition mới (vì không còn ở checking), nhưng filter của Effect vẫn nhìn thấy `quoting(11)`.

Đây là lý do `quote$` dùng `exhaustMap` để bỏ duplicate trong lúc inner đang chạy. Sau khi Quote thành công, state đã sang `review`, duplicate mới bị guard `tag` loại. Cách này dựa vào giả định chỉ có **một flow active**; nếu nhiều flow song song, cần phân vùng theo `flowId` và chính sách concurrency keyed.

## 11. Bước 4: POST có chính sách khác GET

Khi có báo giá hợp lệ, UI chờ người dùng xác nhận. Lúc này effect **không tự động tạo đơn** ngay sau `quoteSucceeded`; nó chỉ nghe `confirmRequested` hoặc `retryRequested`.

### 11.1. Effect tạo đơn thuê

```ts
// Field trong cùng RentalFlowEffects:
readonly reserve$ = createEffect(() => this.actions$.pipe(
  ofType(
    RentalFlowActions.confirmRequested,
    RentalFlowActions.retryRequested,
  ),
  concatLatestFrom(() =>
    this.store.select(selectRentalFlowState),
  ),
  filter(([action, state]) =>
    state.tag === 'reserving' &&
    state.submitAttempt === action.submitAttempt,
  ),

  // Không mở hai POST song song do confirm/retry bị phát lặp.
  exhaustMap(([, state]) => {
    if (state.tag !== 'reserving') return EMPTY;

    return this.api.reserve(
      state.input,
      state.quote,
      state.intentId,
    ).pipe(
      map(response =>
        reservationOutcome(state.submitAttempt, response),
      ),
      catchError(() => of(
        RentalFlowActions.reservationUnconfirmed({
          submitAttempt: state.submitAttempt,
        }),
      )),
    );
  }),
));
```

**Tại sao không `switchMap` với `previewRequested`?** Một POST đã được gửi có thể ghi dữ liệu ở server. Việc nhận action search mới không phải yêu cầu “rollback” POST; reducer cũng không chấp nhận preview mới khi đang `reserving`.

`exhaustMap` chặn POST thứ hai trong lúc request đầu còn active. Tuy nhiên nó **không** tự chống trùng server trong tình huống mất mạng, reload hoặc retry từ thiết bị khác; cần idempotency key và khả năng đối chiếu server.

### 11.2. Cùng intent ID qua retry

```text
CONFIRM_REQUESTED(intentId=K, submitAttempt=40)
  -> reserving(K,40)
  -> POST /rentals, Idempotency-Key: K
  -> response bị mất / HTTP 503
  -> RESERVATION_UNCONFIRMED(40)
  -> reserveUnknown(K)

RETRY_REQUESTED(submitAttempt=41)
  -> reserving(K,41)
  -> POST /rentals, Idempotency-Key: K  // vẫn K
  -> RESERVATION_SUCCEEDED(41, rentalId=R-7)
  -> done(R-7)
```

`submitAttempt` là ID local để bỏ callback không thuộc lần thử hiện hành. `intentId` là khóa server nhận diện **cùng ý định nghiệp vụ**. Không đổi `intentId` khi người dùng chỉ muốn retry cùng lệnh ghi. Backend phải xác minh khóa gắn với cùng user/payload, có retention, uniqueness và trả cùng kết quả cho retry hợp lệ.

### 11.3. Không gom mọi lỗi POST thành “chưa tạo đơn”

Ví dụ `catchError` phía trên bảo thủ: mọi lỗi transport/HTTP được mô hình hóa thành `reserveUnknown` để không tự tuyên bố rollback. Trong sản phẩm thực tế, cần phân loại các tình huống theo hợp đồng server:

| Kết quả | Có thể khẳng định gì? | Hướng xử lý |
| --- | --- | --- |
| HTTP thành công, `rentalId` hợp lệ | Server xác nhận đơn | `done` |
| HTTP 200 nhưng biên nhận trống/sai schema | **Chưa** có chứng cứ hoàn tất đáng tin | Tra cứu cùng intent, không tạo intent mới |
| Mất kết nối/timeout/5xx | Không biết chắc server đã commit chưa | `reserveUnknown`, reconcile/idempotent retry |
| 422 được server cam kết từ chối **trước commit** | Input/quote không còn hợp lệ | Nhánh `reserveRejected` riêng nếu mở rộng FSM |
| 409 idempotency conflict | Có thể có request khác dùng cùng key | Xử lý theo contract server, không coi tự động là success |

Không biến response 5xx thành “đơn thất bại chắc chắn”. Một hệ thống có yêu cầu audit hoặc giao dịch có giá trị phải có endpoint tra trạng thái theo intent ID, không chỉ một nút retry.

### 11.4. Trạng thái không xác định khi rời màn hình

Nếu Effects được cung cấp ở route-level và route injector bị hủy, HTTP POST có thể bị unsubscribe phía client. Backend **vẫn có thể tạo đơn**. Sau reload, NgRx state ở client có thể biến mất; cần lưu ý định giao dịch tại owner bền vững và **tra server** khi khôi phục. Không khởi tạo một `intentId` mới chỉ vì người dùng mở lại trang sau timeout.

## 12. Facade và Angular Signals: giao diện đọc state, không tự điều phối HTTP

Một façade nhỏ có thể cung cấp các intent methods cho UI và một Signal chỉ đọc. Nó không giữ bản sao writable của `RentalFlowState`.

### 12.1. Cấp attempt ID và intent ID đúng phạm vi

```ts
import {
  Injectable,
  InjectionToken,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';

// Có thể thay factory trong test bằng một giá trị cố định.
// Ứng dụng SSR có thể cung cấp implementation khác nếu cần.
export const NEW_INTENT_ID = new InjectionToken<() => string>(
  'NEW_INTENT_ID',
  {
    providedIn: 'root',
    factory: () => () => crypto.randomUUID(),
  },
);

@Injectable()
export class RentalFlowFacade {
  private readonly store = inject(Store);
  private readonly nextIntentId = inject(NEW_INTENT_ID);
  private nextAttempt = 0;

  readonly state = this.store.selectSignal(
    selectRentalFlowState,
  );

  preview(input: RentalInput): void {
    this.store.dispatch(RentalFlowActions.previewRequested({
      input: { ...input },
      requestId: ++this.nextAttempt,
    }));
  }

  back(): void {
    this.store.dispatch(RentalFlowActions.backRequested());
  }

  confirm(): void {
    // Reducer quyết định có đang review hợp lệ hay không.
    // Nên tạo ID chỉ cho ý định mới được phép gửi;
    // nếu không, một ID bị tạo nhưng không dùng không hại,
    // nhưng cần tránh sinh lệnh POST ngoài guard.
    if (this.state().tag !== 'review') return;

    this.store.dispatch(RentalFlowActions.confirmRequested({
      intentId: this.nextIntentId(),
      submitAttempt: ++this.nextAttempt,
    }));
  }

  retry(): void {
    if (this.state().tag !== 'reserveUnknown') return;

    this.store.dispatch(RentalFlowActions.retryRequested({
      submitAttempt: ++this.nextAttempt,
    }));
  }

  newRental(): void {
    this.store.dispatch(RentalFlowActions.startNewRequested());
  }
}
```

**Phạm vi:** Bộ đếm `nextAttempt` nằm trong facade instance. Nếu có nhiều facade instance cùng tác động vào **một Store slice** thì IDs cục bộ có thể trùng. Với shared/global workflow, hãy đặt ID allocator ở một service có phạm vi phù hợp hoặc dùng request ID đủ duy nhất trong session. Ví dụ hướng tới **một façade được provide tại owner duy nhất cho một workflow**, hoặc phải bổ sung `flowId` nếu cho phép nhiều workflow song song.

**Khi thử nghiệm:** override `NEW_INTENT_ID` bằng hàm trả `'intent-test-1'`; test không phụ thuộc random UUID. Ở production, đảm bảo môi trường (browser/SSR) có UUID generator được hỗ trợ.

### 12.2. Đăng ký Store/Effects

```ts
import { provideEffects } from '@ngrx/effects';
import { provideState } from '@ngrx/store';

// Snippet trong EnvironmentProviders hoặc Route.providers:
providers: [
  provideState(rentalFlowFeature),
  provideEffects(RentalFlowEffects),
  RentalFlowFacade,
],
```

Ứng dụng cần đăng ký root `provideStore()` và `provideEffects()` trong application configuration. `provideHttpClient()` cũng phải có ở injector thích hợp. Không cung cấp nhiều lần cùng feature key một cách vô ý.

**Provider scope là một phần của kiến trúc:** route-level facade có thể hủy sau khi rời route, nhưng root Store và feature state không nhất thiết được reset tức thời chỉ vì route thay đổi. Cần chính sách rõ cho owner, logout/session và request không còn phù hợp. Component-scoped facade không tự sinh một bản NgRx Store độc lập.

### 12.3. Component dùng union tag trong template

```ts
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-rental-flow',
  standalone: true,
  template: `
    @if (flow.state(); as state) {
      @switch (state.tag) {
        @case ('editing') {
          <p>Chọn thiết bị và ngày thuê.</p>
          @if (state.error) {
            <p role="alert">Không thể lấy báo giá: {{ state.error }}</p>
          }
        }
        @case ('checking') {
          <p>Đang kiểm tra thiết bị còn hay không...</p>
          <button type="button" (click)="flow.back()">
            Quay lại
          </button>
        }
        @case ('quoting') {
          <p>Đang lấy báo giá...</p>
          <button type="button" (click)="flow.back()">
            Quay lại
          </button>
        }
        @case ('review') {
          <p>Giá dự kiến: {{ state.quote.totalVnd }} VND</p>
          <button type="button" (click)="flow.back()">
            Sửa lựa chọn
          </button>
          <button type="button" (click)="flow.confirm()">
            Xác nhận đặt thuê
          </button>
        }
        @case ('reserving') {
          <p>Đang gửi yêu cầu đặt thuê...</p>
        }
        @case ('reserveUnknown') {
          <p>
            Chưa nhận được xác nhận từ server.
            Yêu cầu có thể đã được xử lý.
          </p>
          <button type="button" (click)="flow.retry()">
            Thử lại cùng yêu cầu
          </button>
        }
        @case ('done') {
          <p>Đơn thuê: {{ state.rentalId }}</p>
          <button type="button" (click)="flow.newRental()">
            Tạo đơn mới
          </button>
        }
      }
    }
  `,
})
export class RentalFlowComponent {
  readonly flow = inject(RentalFlowFacade);
}
```

Snippet template chỉ minh họa phần trạng thái; UI nhập `RentalInput` thực tế sẽ có Reactive Forms hoặc các controls gọi `flow.preview(input)`. Không dùng button disabled như hàng rào duy nhất: reducer vẫn phải chặn `confirmRequested` ở state khác `review`.

### 12.4. Không dùng Signal effect để gọi HTTP lần nữa

```ts
// Anti-pattern: state thay đổi kéo theo HTTP không theo command.
effect(() => {
  if (this.flow.state().tag === 'checking') {
    this.api.check(/* ... */).subscribe();
  }
});
```

Cách này dễ tạo **hai owner side effect** nếu NgRx Effect đã gọi HTTP. Các lần Angular effect chạy lại hoặc lifecycle khác nhau có thể nhân đôi request; cleanup inner subscription phải tự quản lý. Trong kiến trúc bài này, **NgRx Effects sở hữu orchestration**, Signals chỉ là read model cho Angular UI.

## 13. Ma trận trách nhiệm và điểm có thể đặt test

| Phần | Trách nhiệm | Dạng test nhanh nhất |
| --- | --- | --- |
| `isValidRentalInput` | Guard input đồng bộ | Pure unit với edge cases |
| `isValidQuote` | Response tối thiểu đủ tin cậy | Pure unit với object rỗng/sai giá |
| `availabilityOutcome` | Map accepted/unavailable/invalid | Pure unit không cần HTTP |
| `quoteOutcome` | Map quote/sai schema | Pure unit |
| `reservationOutcome` | Chỉ done khi có rentalId đáng tin | Pure unit |
| `rentalFlowReducer` | Chuyển bước, giữ quote/intent, từ chối stale | Reducer unit state + action |
| `check$` | Mở một availability GET, thay phiên, Back cancel | Effect/HTTP integration |
| `quote$` | Chỉ chạy sau state quoting, hủy khi đổi preview | Effect/HTTP integration |
| `reserve$` | POST một intent, retry giữ key | Effect/HTTP integration + backend contract |
| `RentalFlowFacade` | Dispatch intent, tạo IDs, cung cấp read-only Signal | TestBed/Store hoặc mock Store |
| Component | Hiển thị đúng state và gọi intent đúng | Component test với fake facade |

Các test bên dưới được đặt theo **ranh giới chịu trách nhiệm**. Test một hàm mapping thuần không cần tạo NgRx Store; test số HTTP không nên suy từ reducer; test backend idempotency không thể được chứng minh chỉ bằng `HttpTestingController` của Angular.

## 14. Unit test các hàm thuần: xác minh logic không cần NgRx runtime

Với `isValidRentalInput`, `availabilityOutcome`, `quoteOutcome` và `reservationOutcome`, Jasmine có thể kiểm tra độc lập. Không cần `TestBed.configureTestingModule`, không cần `provideStore` và không giả lập HTTP.

### 14.1. Fixtures có thời gian và đơn vị rõ ràng

```ts
const INPUT_A: RentalInput = {
  itemId: 'CAM-01',
  startDay: '2027-01-10',
  endDay: '2027-01-12',
};

const INPUT_B: RentalInput = {
  itemId: 'CAM-01',
  startDay: '2027-01-15',
  endDay: '2027-01-18',
};

const QUOTE_A: Quote = {
  quoteId: 'Q-A',
  totalVnd: 360_000,
  currency: 'VND',
};

const QUOTE_B: Quote = {
  quoteId: 'Q-B',
  totalVnd: 480_000,
  currency: 'VND',
};
```

Đây là dữ kiện **giả định của bài học**, không phải báo giá thực. Hai khoảng ngày được viết bằng chuỗi `YYYY-MM-DD`, giá tiền bằng **đồng Việt Nam (VND)**, không cộng dồn các ca độc lập. Test không phải dùng đồng hồ hệ thống.

### 14.2. Input guard: hợp lệ, đảo ngày, thiếu dữ liệu

```ts
describe('Rental input guard', () => {
  it('nhận khoảng thuê hợp lệ', () => {
    expect(isValidRentalInput(INPUT_A)).toBeTrue();
  });

  it('từ chối ngày kết thúc đứng trước bắt đầu', () => {
    expect(isValidRentalInput({
      ...INPUT_A,
      startDay: '2027-01-12',
      endDay: '2027-01-10',
    })).toBeFalse();
  });

  it('từ chối mã thiết bị trắng và sai hình dạng ngày', () => {
    expect(isValidRentalInput({
      ...INPUT_A,
      itemId: '   ',
    })).toBeFalse();

    expect(isValidRentalInput({
      ...INPUT_A,
      startDay: '10/01/2027',
    })).toBeFalse();
  });
});
```

Đây là test **guard client tối thiểu**. Nó không khẳng định mọi ngày khớp regex đều là ngày dương lịch hợp lệ. Nếu nghiệp vụ cần tính số ngày thuê, hãy thêm một pure date parser/validator theo timezone và quy tắc định rõ, không chỉ dùng so sánh chuỗi.

### 14.3. Availability mapping: ba kết quả khác nhau

```ts
describe('Availability mapping', () => {
  it('available:true có token -> confirmed', () => {
    expect(availabilityOutcome(7, {
      available: true,
      holdToken: 'H-A',
    })).toEqual(
      RentalFlowActions.availabilityConfirmed({
        requestId: 7,
        holdToken: 'H-A',
      }),
    );
  });

  it('available:false -> unavailable, không tạo quote', () => {
    expect(availabilityOutcome(7, {
      available: false,
    })).toEqual(
      RentalFlowActions.previewFailed({
        requestId: 7,
        reason: 'unavailable',
      }),
    );
  });

  it('thiếu token hoặc response không đúng -> invalid-response', () => {
    expect(availabilityOutcome(7, {
      available: true,
      holdToken: '',
    })).toEqual(
      RentalFlowActions.previewFailed({
        requestId: 7,
        reason: 'invalid-response',
      }),
    );

    expect(availabilityOutcome(7, null)).toEqual(
      RentalFlowActions.previewFailed({
        requestId: 7,
        reason: 'invalid-response',
      }),
    );
  });
});
```

Không phải HTTP 200 nào cũng đồng nghĩa có quyền đi tiếp. Việc mapping trả action riêng giúp Effect không cần tự xử lý mọi trường hợp cạnh.

### 14.4. Quote/receipt mapping: không kẹt ở trạng thái pending

```ts
it('quote hợp lệ được chấp nhận', () => {
  expect(quoteOutcome(8, QUOTE_A)).toEqual(
    RentalFlowActions.quoteSucceeded({
      requestId: 8,
      quote: QUOTE_A,
    }),
  );
});

it('quote sai giá hoặc thiếu ID không thành review', () => {
  expect(quoteOutcome(8, {
    quoteId: ' ',
    totalVnd: -1,
    currency: 'VND',
  })).toEqual(
    RentalFlowActions.previewFailed({
      requestId: 8,
      reason: 'invalid-response',
    }),
  );

  expect(quoteOutcome(8, null)).toEqual(
    RentalFlowActions.previewFailed({
      requestId: 8,
      reason: 'invalid-response',
    }),
  );
});

it('receipt trống không được coi là đặt thuê thành công', () => {
  expect(reservationOutcome(20, {
    rentalId: '',
  })).toEqual(
    RentalFlowActions.reservationUnconfirmed({
      submitAttempt: 20,
    }),
  );

  expect(reservationOutcome(20, {
    rentalId: 'R-20',
  })).toEqual(
    RentalFlowActions.reservationSucceeded({
      submitAttempt: 20,
      rentalId: 'R-20',
    }),
  );
});
```

**Giá trị học thuật:** nếu response malformed bị đưa thẳng vào reducer và reducer no-op, UI có thể kẹt `quoting` hoặc `reserving`. Mapper chủ động phát failure outcome có ý nghĩa để workflow đi đến một state có thể xử lý.

## 15. Unit test reducer: guards, stale outcomes và tính bất biến

Những test này **không đụng HTTP**, nên cho lỗi rõ ràng khi một quy tắc state machine bị phá.

### 15.1. Input invalid không chuyển sang checking

```ts
describe('RentalFlow reducer', () => {
  it('input không hợp lệ ở editing không mở bước check', () => {
    const action = RentalFlowActions.previewRequested({
      input: {
        ...INPUT_A,
        endDay: '2027-01-09',
      },
      requestId: 1,
    });

    const state = rentalFlowReducer(initialRentalState, action);

    expect(state.tag).toBe('editing');
    if (state.tag === 'editing') {
      expect(state.error).toBe('invalid-input');
    }
  });
});
```

Reducer không phát command HTTP; Effect ở mục 9 kiểm tra `state.tag` sau action để biết **không được mở request**.

### 15.2. Outcome xác minh sai request ID phải bị bỏ

```ts
it('availability của request cũ không chuyển sang quoting', () => {
  const state = rentalFlowReducer(
    initialRentalState,
    RentalFlowActions.previewRequested({
      input: INPUT_B,
      requestId: 102,
    }),
  );

  const stale = rentalFlowReducer(
    state,
    RentalFlowActions.availabilityConfirmed({
      requestId: 101,
      holdToken: 'H-CU',
    }),
  );

  expect(state.tag).toBe('checking');
  expect(stale).toBe(state);
});
```

`toBe` ở đây chứng minh reducer trả lại **chính object state** nếu action sai request. Không đủ chỉ dùng `toEqual`: một reducer tạo object mới vô nghĩa ở mỗi outcome cũ có thể làm selectors downstream recompute không cần thiết.

### 15.3. Không thể đi thẳng từ checking tới review bằng quote action

```ts
it('QUOTE_SUCCEEDED không được bỏ qua bước availability', () => {
  const checking = rentalFlowReducer(
    initialRentalState,
    RentalFlowActions.previewRequested({
      input: INPUT_A,
      requestId: 5,
    }),
  );

  const invalidTransition = rentalFlowReducer(
    checking,
    RentalFlowActions.quoteSucceeded({
      requestId: 5,
      quote: QUOTE_A,
    }),
  );

  expect(invalidTransition).toBe(checking);

  const quoting = rentalFlowReducer(
    checking,
    RentalFlowActions.availabilityConfirmed({
      requestId: 5,
      holdToken: 'H-5',
    }),
  );

  const review = rentalFlowReducer(
    quoting,
    RentalFlowActions.quoteSucceeded({
      requestId: 5,
      quote: QUOTE_A,
    }),
  );

  expect(review.tag).toBe('review');
  if (review.tag === 'review') {
    expect(review.quote).toEqual(QUOTE_A);
  }
});
```

Một action `quoteSucceeded` không có nghĩa user đã được xác minh. **Đúng thứ tự bước** là invariant của reducer chứ không phải một giả định vô hình trong Effect.

### 15.4. Back loại quote/holdToken và stale outcome không có hiệu lực

```ts
it('BACK về editing và bỏ qua kết quả quote đến muộn', () => {
  const checking = rentalFlowReducer(
    initialRentalState,
    RentalFlowActions.previewRequested({
      input: INPUT_A,
      requestId: 10,
    }),
  );

  const quoting = rentalFlowReducer(
    checking,
    RentalFlowActions.availabilityConfirmed({
      requestId: 10,
      holdToken: 'H-10',
    }),
  );

  const back = rentalFlowReducer(
    quoting,
    RentalFlowActions.backRequested(),
  );

  expect(back.tag).toBe('editing');

  const stale = rentalFlowReducer(
    back,
    RentalFlowActions.quoteSucceeded({
      requestId: 10,
      quote: QUOTE_A,
    }),
  );

  expect(stale).toBe(back);
});
```

Unit test cho phép **cố ý tiêm outcome cũ**. Không cần tìm cách `flush` một `TestRequest` đã bị hủy trong `HttpTestingController`.

### 15.5. Confirm lặp không tạo state mới, retry giữ cùng intent

```ts
it('chỉ review được CONFIRM, retry giữ nguyên intentId', () => {
  const review: RentalFlowState = {
    tag: 'review',
    input: INPUT_A,
    quote: QUOTE_A,
  };

  const reserving = rentalFlowReducer(
    review,
    RentalFlowActions.confirmRequested({
      intentId: 'intent-K',
      submitAttempt: 40,
    }),
  );

  expect(reserving.tag).toBe('reserving');

  const duplicate = rentalFlowReducer(
    reserving,
    RentalFlowActions.confirmRequested({
      intentId: 'intent-L',
      submitAttempt: 41,
    }),
  );

  expect(duplicate).toBe(reserving);

  const unknown = rentalFlowReducer(
    reserving,
    RentalFlowActions.reservationUnconfirmed({
      submitAttempt: 40,
    }),
  );

  expect(unknown.tag).toBe('reserveUnknown');

  const retried = rentalFlowReducer(
    unknown,
    RentalFlowActions.retryRequested({
      submitAttempt: 42,
    }),
  );

  expect(retried.tag).toBe('reserving');

  if (retried.tag === 'reserving') {
    expect(retried.intentId).toBe('intent-K');
    expect(retried.submitAttempt).toBe(42);
    expect(retried.quote.quoteId).toBe('Q-A');
  }
});
```

Đây là bằng chứng **cùng ý định client** được giữ khi retry. Nó **không** chứng minh backend đã triển khai idempotency: đó là một contract/integration test riêng của server.

### 15.6. Response cũ sau retry không được ghi đè

```ts
it('receipt từ attempt cũ không xác nhận attempt đang retry', () => {
  const state: RentalFlowState = {
    tag: 'reserving',
    input: INPUT_A,
    quote: QUOTE_A,
    intentId: 'intent-K',
    submitAttempt: 42,
  };

  const stale = rentalFlowReducer(
    state,
    RentalFlowActions.reservationSucceeded({
      submitAttempt: 40,
      rentalId: 'R-OLD',
    }),
  );

  expect(stale).toBe(state);

  const done = rentalFlowReducer(
    state,
    RentalFlowActions.reservationSucceeded({
      submitAttempt: 42,
      rentalId: 'R-NEW',
    }),
  );

  expect(done.tag).toBe('done');
  if (done.tag === 'done') {
    expect(done.rentalId).toBe('R-NEW');
  }
});
```

Lưu ý nghiệp vụ: cùng intent idempotent theo backend có thể trả **cùng rentalId** qua retry; kiểm thử ở đây dùng `R-OLD` và `R-NEW` chỉ để minh họa **guard theo attempt** khi một action sai nguồn được đưa vào reducer, không mô phỏng một server idempotent đúng chuẩn. Contract test server phải kiểm tra **cùng intent/payload trả cùng kết quả**.

## 16. HTTP integration test: các bước xảy ra đúng thứ tự

Nhóm này dùng NgRx Store/Effects thật nhưng thay network bằng `HttpTestingController`. Một `HttpClient.get` sẽ không hoàn tất cho tới khi test gọi `flush`.

### 16.1. Khung TestBed

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { provideEffects } from '@ngrx/effects';
import { provideState, provideStore, Store } from '@ngrx/store';

describe('RentalFlow Effects HTTP orchestration', () => {
  let flow: RentalFlowFacade;
  let store: Store;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore(),
        provideEffects(),
        provideState(rentalFlowFeature),
        provideEffects(RentalFlowEffects),
        RentalFlowFacade,
        {
          provide: NEW_INTENT_ID,
          useValue: () => 'intent-test-K',
        },
      ],
    });

    flow = TestBed.inject(RentalFlowFacade);
    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  function expectCheck(input: RentalInput) {
    return http.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/rentals/availability' &&
      request.params.get('itemId') === input.itemId &&
      request.params.get('startDay') === input.startDay &&
      request.params.get('endDay') === input.endDay,
    );
  }

  function expectQuote(holdToken: string) {
    return http.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/rentals/quote' &&
      request.headers.get('X-Availability-Token') ===
        holdToken,
    );
  }

  function expectReserve(intentId: string) {
    return http.expectOne(request =>
      request.method === 'POST' &&
      request.url === '/api/rentals' &&
      request.headers.get('Idempotency-Key') ===
        intentId,
    );
  }

  // Các case ở 16.2–18.5 dùng khung này.
});
```

**Chú ý:** `provideHttpClient()` cần đứng **trước** `provideHttpClientTesting()` để HTTP testing backend thay thế transport. Bộ test giả định Effects được đăng ký và xử lý actions trong môi trường NgRx/Angular mặc định. Nếu dự án tùy biến scheduling/zoneless, đồng bộ hóa theo TestBed hoặc scheduler đã cấu hình trước khi assert.

Đây là integration test local của feature, không phải test backend thực hay kiểm tra tính idempotent ở database.

### 16.2. Happy path: trước khi check thành công chưa có quote

```ts
it('chạy GET check -> GET quote -> chờ confirm -> POST', () => {
  flow.preview(INPUT_A);

  expect(flow.state().tag).toBe('checking');

  const check = expectCheck(INPUT_A);

  http.expectNone(req => req.url === '/api/rentals/quote');
  http.expectNone(req => req.url === '/api/rentals');

  check.flush({
    available: true,
    holdToken: 'H-A',
  });

  expect(flow.state().tag).toBe('quoting');

  const quote = expectQuote('H-A');
  expect(quote.request.params.get('itemId')).toBe('CAM-01');

  quote.flush(QUOTE_A);

  expect(flow.state().tag).toBe('review');
  http.expectNone(req => req.url === '/api/rentals');

  flow.confirm();

  expect(flow.state().tag).toBe('reserving');

  const reserve = expectReserve('intent-test-K');

  expect(reserve.request.body).toEqual({
    itemId: 'CAM-01',
    startDay: '2027-01-10',
    endDay: '2027-01-12',
    quoteId: 'Q-A',
  });

  reserve.flush({ rentalId: 'R-A' });

  expect(flow.state().tag).toBe('done');

  const state = flow.state();
  if (state.tag === 'done') {
    expect(state.rentalId).toBe('R-A');
    expect(state.quote.totalVnd).toBe(360_000);
  }
});
```

Test chứng minh **sự phụ thuộc theo thứ tự**: GET quote chưa mở trước khi availability trả outcome đạt, và POST chưa mở chỉ vì quote đã sẵn sàng. Người dùng phải gọi `flow.confirm()`.

### 16.3. Không tạo HTTP khi input chưa đạt guard

```ts
it('input sai không gọi availability', () => {
  flow.preview({
    ...INPUT_A,
    endDay: '2027-01-09',
  });

  const state = flow.state();

  expect(state.tag).toBe('editing');
  if (state.tag === 'editing') {
    expect(state.error).toBe('invalid-input');
  }

  http.expectNone(req =>
    req.url === '/api/rentals/availability',
  );
});
```

Guard ở reducer làm state `editing`; `check$` nhìn thấy action nhưng trả `EMPTY` thay vì gọi HTTP. Cách này chặn lỗi ở cả tầng state và side effect.

### 16.4. Availability không đạt không đi tiếp tới quote

```ts
it('available:false kết thúc preview, không gọi quote', () => {
  flow.preview(INPUT_A);

  expectCheck(INPUT_A).flush({
    available: false,
  });

  expect(flow.state().tag).toBe('editing');

  const state = flow.state();
  if (state.tag === 'editing') {
    expect(state.error).toBe('unavailable');
  }

  http.expectNone(req => req.url === '/api/rentals/quote');
  http.expectNone(req => req.url === '/api/rentals');
});
```

Một HTTP 200 vẫn có thể là kết quả nghiệp vụ không được phép tiếp tục. Test cần kiểm tra **số bước được mở**, không chỉ status cuối.

### 16.5. Quote thiếu dữ liệu kết thúc bằng lỗi có thể xử lý

```ts
it('quote sai schema không kẹt quoting', () => {
  flow.preview(INPUT_A);

  expectCheck(INPUT_A).flush({
    available: true,
    holdToken: 'H-A',
  });

  expectQuote('H-A').flush({
    quoteId: '',
    totalVnd: -1,
    currency: 'VND',
  });

  const state = flow.state();
  expect(state.tag).toBe('editing');

  if (state.tag === 'editing') {
    expect(state.error).toBe('invalid-response');
  }

  http.expectNone(req => req.url === '/api/rentals');
});
```

Nếu projector/Effect chỉ phát `quoteSucceeded` với dữ liệu sai rồi reducer no-op, workflow có thể kẹt ở `quoting`. Mapping có kiểm tra response ngăn tình huống này.

## 17. Kiểm thử cancellation và outcome đến trễ

Các test ở phần này dùng `describe` và helpers `expectCheck`/`expectQuote`/`expectReserve` của mục 16. `TestRequest.cancelled` chứng minh request đã **unsubscribe ở client**; muốn kiểm tra reducer với action cũ, chủ động dispatch stale outcome. Không `flush` một request đã cancel.

### 17.1. Preview B thay GET availability của A

```ts
it('preview B hủy GET A; outcome A không được mở quote', () => {
  flow.preview(INPUT_A);
  const checkA = expectCheck(INPUT_A);

  flow.preview(INPUT_B);

  expect(checkA.cancelled).toBeTrue();
  const checkB = expectCheck(INPUT_B);

  // Trong suite mới, facade cấp requestId=1 cho A,
  // requestId=2 cho B.
  store.dispatch(RentalFlowActions.availabilityConfirmed({
    requestId: 1,
    holdToken: 'H-OLD',
  }));

  expect(flow.state().tag).toBe('checking');
  http.expectNone(req => req.url === '/api/rentals/quote');

  checkB.flush({ available: true, holdToken: 'H-B' });
  expectQuote('H-B').flush(QUOTE_B);

  const state = flow.state();
  expect(state.tag).toBe('review');
  if (state.tag === 'review') {
    expect(state.input).toEqual(INPUT_B);
    expect(state.quote).toEqual(QUOTE_B);
  }
});
```

Hai bằng chứng khác nhau: hủy GET A và từ chối outcome cũ. Nếu thiếu guard trước `quote$`, action xác minh của A vẫn có thể kích hoạt GET quote dù reducer đã từ chối nó.

### 17.2. Preview B thay GET quote đang chờ của A

```ts
it('preview mới hủy quote cũ đang pending', () => {
  flow.preview(INPUT_A);
  expectCheck(INPUT_A).flush({
    available: true,
    holdToken: 'H-A',
  });

  const quoteA = expectQuote('H-A');
  expect(quoteA.cancelled).toBeFalse();

  flow.preview(INPUT_B);
  expect(quoteA.cancelled).toBeTrue();
  expect(flow.state().tag).toBe('checking');

  expectCheck(INPUT_B).flush({
    available: true,
    holdToken: 'H-B',
  });

  expectQuote('H-B').flush(QUOTE_B);

  const state = flow.state();
  expect(state.tag).toBe('review');
  if (state.tag === 'review') {
    expect(state.quote.quoteId).toBe('Q-B');
  }
});
```

`takeUntil(previewRequested)` của inner Quote kết thúc công việc cũ. `exhaustMap` ở Quote không gây “mất request B” vì inner cũ đã được hủy trước khi `availabilityConfirmed(B)` tới.

### 17.3. Back hủy GET, giữ input có thể sửa

```ts
it('Back ở checking hủy availability GET', () => {
  flow.preview(INPUT_A);

  const request = expectCheck(INPUT_A);
  flow.back();

  expect(request.cancelled).toBeTrue();

  const state = flow.state();
  expect(state.tag).toBe('editing');

  if (state.tag === 'editing') {
    expect(state.input).toEqual(INPUT_A);
    expect(state.error).toBeNull();
  }
});

it('Back ở quoting hủy quote GET', () => {
  flow.preview(INPUT_A);
  expectCheck(INPUT_A).flush({
    available: true,
    holdToken: 'H-A',
  });

  const quote = expectQuote('H-A');
  flow.back();

  expect(quote.cancelled).toBeTrue();
  expect(flow.state().tag).toBe('editing');

  store.dispatch(RentalFlowActions.quoteSucceeded({
    requestId: 1,
    quote: QUOTE_A,
  }));

  expect(flow.state().tag).toBe('editing');
  http.expectNone(req => req.url === '/api/rentals');
});
```

Unit reducer chặn stale outcome, Effect hủy subscription thật. Nếu chỉ có guard reducer, HTTP cũ vẫn tiêu tốn tài nguyên; nếu chỉ cancel HTTP, một outcome từ nguồn khác vẫn có thể ghi state sai.

### 17.4. Một preview sai guard vẫn phải hủy request trước

```ts
it('input mới không hợp lệ vẫn hủy GET cũ', () => {
  flow.preview(INPUT_A);
  const requestA = expectCheck(INPUT_A);

  flow.preview({
    ...INPUT_B,
    endDay: '2027-01-01',
  });

  expect(requestA.cancelled).toBeTrue();

  const state = flow.state();
  expect(state.tag).toBe('editing');

  if (state.tag === 'editing') {
    expect(state.error).toBe('invalid-input');
  }

  http.expectNone(req =>
    req.url === '/api/rentals/availability',
  );
});
```

Đây là regression test cho quyết định đặt guard **bên trong `switchMap`** của `check$`. Nếu một action invalid bị `filter` trước switchMap, action đó có thể không hủy được GET A.

### 17.5. Duplicate availability action không tạo quote HTTP thứ hai

```ts
it('confirmed bị dispatch lặp khi quoting không nhân đôi GET', () => {
  flow.preview(INPUT_A);

  expectCheck(INPUT_A).flush({
    available: true,
    holdToken: 'H-A',
  });

  const current = flow.state();
  expect(current.tag).toBe('quoting');

  const firstQuote = expectQuote('H-A');

  if (current.tag === 'quoting') {
    store.dispatch(
      RentalFlowActions.availabilityConfirmed({
        requestId: current.requestId,
        holdToken: 'H-A',
      }),
    );
  }

  // firstQuote đã được expectOne lấy ra khỏi danh sách pending.
  // Nếu duplicate mở quote mới, expectNone sẽ thất bại.
  http.expectNone(req =>
    req.url === '/api/rentals/quote',
  );

  firstQuote.flush(QUOTE_A);
  expect(flow.state().tag).toBe('review');
});
```

Bộ test này bắt lỗi “action đã tồn tại nên chắc reducer đã accept”. Trong khi Quote đang pending, reducer thực ra đã ở `quoting`; `exhaustMap` giúp bỏ lần kích hoạt trùng.

## 18. Lỗi từng bước, Effect tiếp tục sống và POST retry

### 18.1. HTTP 503 ở availability rồi preview mới vẫn hoạt động

```ts
it('availability 503 không làm chết outer Effect', () => {
  flow.preview(INPUT_A);

  expectCheck(INPUT_A).flush(
    { message: 'Service Unavailable' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  const state = flow.state();
  expect(state.tag).toBe('editing');
  if (state.tag === 'editing') {
    expect(state.error).toBe('network');
  }

  flow.preview(INPUT_B);
  expectCheck(INPUT_B).flush({
    available: true,
    holdToken: 'H-B',
  });
  expectQuote('H-B').flush(QUOTE_B);

  expect(flow.state().tag).toBe('review');
});
```

`catchError` đặt trong mỗi request riêng lẻ chuyển lỗi thành `previewFailed` và cho phép action mới tiếp tục được xử lý. Nếu outer Effect đã complete, request B không được mở.

### 18.2. Quote lỗi không kích POST

```ts
it('quote 503 dừng preview và không mở reservation POST', () => {
  flow.preview(INPUT_A);

  expectCheck(INPUT_A).flush({
    available: true,
    holdToken: 'H-A',
  });

  expectQuote('H-A').flush(
    { message: 'Quote unavailable' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  const state = flow.state();
  expect(state.tag).toBe('editing');

  if (state.tag === 'editing') {
    expect(state.error).toBe('network');
  }

  http.expectNone(req => req.url === '/api/rentals');
});
```

### 18.3. POST lỗi 503 rồi retry giữ cùng intentId/payload

```ts
it('reservation retry giữ đúng idempotency key', () => {
  flow.preview(INPUT_A);
  expectCheck(INPUT_A).flush({
    available: true,
    holdToken: 'H-A',
  });
  expectQuote('H-A').flush(QUOTE_A);

  flow.confirm();

  const first = expectReserve('intent-test-K');
  const originalBody = first.request.body;

  first.flush(
    { message: 'Lost response' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  expect(flow.state().tag).toBe('reserveUnknown');

  flow.retry();

  const retry = expectReserve('intent-test-K');

  expect(retry.request.body).toEqual(originalBody);
  expect(retry.request.headers.get('Idempotency-Key'))
    .toBe(first.request.headers.get('Idempotency-Key'));

  retry.flush({ rentalId: 'R-RETRY' });

  const state = flow.state();
  expect(state.tag).toBe('done');

  if (state.tag === 'done') {
    expect(state.rentalId).toBe('R-RETRY');
  }
});
```

**Giới hạn:** Bài test này chỉ chứng minh client dùng lại cùng ID và payload. Để chứng minh server **tạo một đơn duy nhất** khi response đầu đã mất sau commit, phải có contract/integration test phía backend với hai request thật cùng idempotency key.

### 18.4. Duplicate confirm không mở POST thứ hai

```ts
it('confirm trùng khi đang reserving không gửi hai POST', () => {
  flow.preview(INPUT_A);
  expectCheck(INPUT_A).flush({
    available: true,
    holdToken: 'H-A',
  });
  expectQuote('H-A').flush(QUOTE_A);

  flow.confirm();

  const current = flow.state();

  if (current.tag === 'reserving') {
    store.dispatch(RentalFlowActions.confirmRequested({
      intentId: 'intent-other',
      submitAttempt: current.submitAttempt,
    }));
  }

  // Nếu có hai POST đồng thời, expectOne sẽ thất bại.
  const onlyPost = expectReserve('intent-test-K');
  http.expectNone(req => req.url === '/api/rentals');

  onlyPost.flush({ rentalId: 'R-ONCE' });
  expect(flow.state().tag).toBe('done');
});
```

Reducer ở `reserving` từ chối Confirm thứ hai; Effect `exhaustMap` còn bảo vệ khi có một action kỹ thuật trùng attempt lọt tới lúc POST đang chạy.

### 18.5. Response 200 nhưng biên nhận trống vẫn chưa xác nhận

```ts
it('response reservation thiếu ID không thể thành done', () => {
  flow.preview(INPUT_A);
  expectCheck(INPUT_A).flush({
    available: true,
    holdToken: 'H-A',
  });
  expectQuote('H-A').flush(QUOTE_A);

  flow.confirm();
  expectReserve('intent-test-K').flush({ rentalId: '' });

  expect(flow.state().tag).toBe('reserveUnknown');
});
```

Không map HTTP 200 thành success một cách mù quáng. `reservationOutcome` tách việc nhận response mạng và việc có bằng chứng nghiệp vụ đáng tin.

## 19. TestScheduler cho concurrency thuần, không cần HTTP

Khi muốn học một operator độc lập với NgRx, `TestScheduler` cho phép điều khiển thời gian ảo. Nó bổ sung nhưng **không thay** `HttpTestingController` và reducer tests.

### 19.1. Minh họa `switchMap` chỉ giữ kết quả mới

```ts
import { TestScheduler } from 'rxjs/testing';
import { switchMap } from 'rxjs';

it('switchMap bỏ A khi B đến trước kết quả A', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    // A frame 0, B frame 3.
    const commands = hot('a--b---|', {
      a: 'A',
      b: 'B',
    });

    // Mỗi inner phát sau bốn frame.
    const result$ = commands.pipe(
      switchMap(value =>
        cold('----x|', { x: value }),
      ),
    );

    // A định phát frame 4, nhưng bị cancel frame 3.
    // B phát frame 7, hoàn tất frame 8.
    expectObservable(result$).toBe('-------x|', {
      x: 'B',
    });
  });
});
```

Đây là test **operator semantics**, không chứng minh client đã gửi bao nhiêu HTTP, POST có commit server hay không, hoặc reducer có từ chối stale outcome. Dùng công cụ theo câu hỏi cần trả lời:

| Cần kiểm tra | Công cụ phù hợp |
| --- | --- |
| `switchMap` bỏ inner A khi có B | `TestScheduler` |
| URL/header/query/số HTTP và `cancelled` | `HttpTestingController` |
| Sai requestId không cập nhật state | Reducer unit test |
| POST retry giữ cùng key | HTTP integration test |
| Server không tạo trùng qua retry thật | Backend contract/integration test |
| Component đọc đúng view model | Angular TestBed/fake facade |
| Hủy đúng khi route/owner destroy | Test lifecycle/injector scope |

Không trộn đồng thời `fakeAsync/tick` và `TestScheduler.run` vào một test phức tạp nếu không thật sự cần. Mỗi test nên có **một nguồn điều khiển thời gian** được xác định rõ.

## 20. Unit test riêng một Effect bằng MockActions và MockStore

Tích hợp HTTP ở mục 16–18 đã kiểm tra chuỗi nhiều bước, nhưng đôi khi ta muốn test **chỉ `check$`** mà không dựng reducer thật, không gọi HTTP và không chạy `quote$`. Khi đó dùng `provideMockActions`, `provideMockStore` và API stub.

### 20.1. Cấu hình cô lập `check$`

```ts
import { TestBed } from '@angular/core/testing';
import type { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import {
  MockStore,
  provideMockStore,
} from '@ngrx/store/testing';
import { of, Subject } from 'rxjs';

describe('RentalFlowEffects.check$ isolated', () => {
  let actions$: Subject<Action>;
  let api: jasmine.SpyObj<RentalFlowApi>;
  let store: MockStore;

  beforeEach(() => {
    actions$ = new Subject<Action>();
    api = jasmine.createSpyObj<RentalFlowApi>(
      'RentalFlowApi',
      ['check', 'quote', 'reserve'],
    );

    TestBed.configureTestingModule({
      providers: [
        RentalFlowEffects,
        provideMockActions(() => actions$),
        provideMockStore({
          initialState: {
            rentalFlow: {
              tag: 'checking',
              input: INPUT_A,
              requestId: 11,
            } satisfies RentalFlowState,
          },
        }),
        { provide: RentalFlowApi, useValue: api },
      ],
    });

    store = TestBed.inject(MockStore);
  });

  afterEach(() => {
    actions$.complete();
  });

  // Các test 20.2–20.3 nằm trong describe này.
});
```

Khi dùng `provideMockActions`, chúng ta cung cấp một **action stream có thể chủ động phát**. `MockStore` cung cấp state đã được coi là sau reducer. Vì thế test Effect không tự chứng minh reducer có chuyển sang `checking` hay không — điều đó thuộc reducer test ở mục 15.

### 20.2. Action được chấp nhận tạo một outcome đúng

```ts
it('check$ gọi API một lần và map accepted outcome', () => {
  api.check.and.returnValue(
    of({ available: true, holdToken: 'H-11' }),
  );

  const results: Action[] = [];
  const effects = TestBed.inject(RentalFlowEffects);
  const subscription = effects.check$.subscribe(action => {
    results.push(action);
  });

  actions$.next(RentalFlowActions.previewRequested({
    input: INPUT_A,
    requestId: 11,
  }));

  expect(api.check).toHaveBeenCalledOnceWith(INPUT_A);
  expect(results).toEqual([
    RentalFlowActions.availabilityConfirmed({
      requestId: 11,
      holdToken: 'H-11',
    }),
  ]);

  subscription.unsubscribe();
});
```

Ở test này chỉ `check$` được subscribe thủ công, nên `availabilityConfirmed` được thu trong `results` **không tự chạy quote$**. Đó là giá trị của test một bước: có thể xác minh output action mà không cần HTTP endpoint bước kế.

### 20.3. Action không khớp state không gọi API

```ts
it('check$ không gọi API nếu reducer không ở checking', () => {
  store.setState({
    rentalFlow: initialRentalState,
  });

  const effects = TestBed.inject(RentalFlowEffects);
  const results: Action[] = [];
  const subscription = effects.check$.subscribe(action => {
    results.push(action);
  });

  actions$.next(RentalFlowActions.previewRequested({
    input: INPUT_A,
    requestId: 12,
  }));

  expect(api.check).not.toHaveBeenCalled();
  expect(results).toEqual([]);

  subscription.unsubscribe();
});
```

Nếu có lỗi “action nào tới cũng gọi GET” mà không đối chiếu state, test này bắt được. Cần nhớ:

- Test unit Effect xác thực **wiring action → state guard → API stub → action output**.
- Test reducer xác thực **state mới có hợp lệ không**.
- HTTP integration test xác thực **URL/header, số request, cancellation**.
- Backend test xác thực **giá và tính duy nhất của đơn**.

Không gộp tất cả vào một mega-test vì khi hỏng rất khó biết lỗi ở tầng nào.

### 20.4. Khi nào dùng marble test ở cấp Effects?

Nếu Effect có `debounceTime`, `delay`, `retry` hoặc phối hợp nhiều stream phụ thuộc scheduler, marble tests có thể giúp tái hiện chính xác các mốc. Tuy nhiên test thuần của `switchMap` ở mục 19 không tự kiểm tra NgRx action wiring. Với Effect thật, có thể cấp hot/cold action streams qua `provideMockActions` và mock API trả cold Observable trong `TestScheduler.run`, rồi assert output. Chọn test loại này khi concurrency/timing là hợp đồng quan trọng, tránh lặp lại quá nhiều test cùng ý nghĩa.

## 21. Khi nào nên tách Effect, khi nào nên giữ một pipeline?

Tách orchestration tốt không đồng nghĩa một request có mười lớp và mười action trung gian. Hãy tách theo **một điểm nghiệp vụ có kết quả riêng, guard riêng hoặc cần kiểm thử/hủy riêng**.

### 21.1. Dấu hiệu nên tách thành nhiều Effect

- Bước A và B có **outcome nghiệp vụ khác nhau**: “thiết bị còn hàng” khác “báo giá hợp lệ”.
- UI phải quan sát state **giữa hai bước**: hiển thị `checking` rồi `quoting`.
- Mỗi bước có chính sách lỗi khác nhau: không còn hàng khác không lấy được giá.
- Khi user Back/đổi input, một số tác vụ phải hủy nhưng một lệnh ghi phải **giữ intent**.
- Cần test “bước B tuyệt đối không gọi HTTP nếu A chưa được chấp nhận”.
- Có thể tái sử dụng một pure mapper/validator mà không cần dựng cả Effect.
- Cần tracing riêng: request ID, stage, latency và lỗi theo bước.

### 21.2. Khi nào giữ các operator trong cùng một Effect?

Nếu hai GET liên tiếp chỉ là **một bước hiển thị** và không có outcome trung gian nào cần reducer/consumer quan sát, có thể giữ chúng trong một inner pipeline:

```ts
// Biến thể: một bước read-only không cần state trung gian.
readonly previewSummary$ = createEffect(() => this.actions$.pipe(
  ofType(PreviewActions.requested),
  switchMap(({ itemId }) =>
    this.api.getItem(itemId).pipe(
      switchMap(item =>
        this.api.getSummary(item.id).pipe(
          map(summary =>
            PreviewActions.succeeded({ item, summary }),
          ),
        ),
      ),
      catchError(() => of(PreviewActions.failed())),
    ),
  ),
));
```

Đây chỉ là một **sketch cho use case khác**: `PreviewActions` và các API methods không thuộc code hoàn chỉnh của ví dụ thuê thiết bị. Nó minh họa một bước đọc có một outcome duy nhất. Không áp dụng cùng một `switchMap` chung từ GET đến **POST có thể commit** nếu chưa xác định cancellation semantics.

**Tiêu chí:** tách khi có ranh giới trách nhiệm và test có giá trị, không tách chỉ để tránh một dấu ngoặc lồng nhau.

### 21.3. Các operator theo ý nghĩa nghiệp vụ

| Ý định | Operator/chiến lược thường phù hợp | Điều cần test |
| --- | --- | --- |
| Preview mới thay kết quả cũ | `switchMap` | A bị unsubscribe khi B tới |
| Đang gửi một ý định, không nhận lệnh trùng | `exhaustMap` + reducer guard | Có đúng một POST đang hoạt động |
| Các command độc lập cần xử lý đủ và đúng thứ tự | `concatMap` | B chỉ bắt đầu sau khi A hoàn tất |
| Các tác vụ độc lập có thể song song | `mergeMap` có giới hạn concurrency | Kết quả có thể đảo thứ tự, state phải keyed |
| Nhiều GET độc lập đều cần kết thúc trước khi tổng hợp | `forkJoin` | Chỉ phát khi tất cả nguồn hoàn tất; lỗi policy rõ |
| Đọc state lúc action đến | `concatLatestFrom` | Gate theo state đã được cập nhật |
| Hủy một inner theo lệnh Back | `takeUntil` ở **inner Observable** | Request cancelled, Effect outer còn hoạt động |

Một `forkJoin` với stream không bao giờ hoàn tất sẽ không phát kết quả tổng hợp theo cách mong đợi; dùng HTTP Observables hữu hạn hoặc bảo đảm các nguồn complete đúng policy.

### 21.4. Tránh dispatch từ selector hoặc reducer

```ts
// Sai kiến trúc: selector không phải event handler.
const selectShouldQuote = createSelector(
  selectRentalFlowState,
  state => {
    if (state.tag === 'quoting') {
      store.dispatch(RentalFlowActions.confirmRequested(
        /* ... */
      ));
    }
    return state.tag === 'quoting';
  },
);
```

Đoạn trên là **anti-pattern minh họa**, không phải TypeScript hoàn chỉnh. Selectors phải là hàm thuần, không dispatch. Một lần template đọc selector có thể khiến side effect chạy ngoài ý định và gây vòng lặp. Tương tự, reducer không được gọi trực tiếp HTTP.

### 21.5. Không tự động phát POST ngay từ Quote success

Nếu `quoteSucceeded` vừa cập nhật `review` vừa kích POST từ một Effect khác, bước “người dùng xác nhận” đã bị bỏ qua. Bởi vậy `reserve$` chỉ nghe `confirmRequested`/`retryRequested`; không nghe `quoteSucceeded`.

**Trách nhiệm của UI:** phát intent khi người dùng bấm nút. **Trách nhiệm của reducer:** chỉ cho phép intent khi state hợp lệ. **Trách nhiệm của Effect:** thực thi side effect theo chính sách đã định. **Trách nhiệm backend:** xác thực quyền và chống trùng lệnh ghi.

### 21.6. Tách nhiều workflow đồng thời

Ví dụ chính có một `RentalFlowState` trong một Store slice và một owner façade. Nếu hai modal thuê khác nhau cùng hoạt động:

- Một `backRequested` chung có thể hủy request của modal còn lại.
- Một `exhaustMap` toàn cục có thể bỏ POST hợp lệ của modal thứ hai.
- Một `requestId` tăng cục bộ có thể trùng.
- Một `selectRentalFlowState` duy nhất không biểu diễn được hai workflow độc lập.

Khi đó, cần state `Record<flowId,RentalFlowState>` hoặc các owner độc lập thật sự, và Effects key theo `flowId`. Thay một `exhaustMap` toàn cục bằng policy per-flow; test hai flows chạy đồng thời và Back một flow **không hủy** flow còn lại.

Không mở rộng ví dụ một flow bằng cách “thêm `flowId` vào một action rồi xong”: tất cả selectors, reducer guards, cancellation signals và cache phải cùng dùng khóa đó.

### 21.7. Ranh giới client và transaction server

Một quy trình tạo đơn có thể gồm availability, quote, reserve. Client Effects **không phải distributed transaction manager**. Giữa quote và reserve, giá hoặc hàng tồn có thể thay đổi; backend cần xử lý conflict, hết hạn quote, authorization và transaction ở nơi có thẩm quyền.

Nếu quy trình có bước ghi nhiều dịch vụ với bù trừ/rollback, hãy thiết kế server-side workflow/saga với trạng thái bền vững, idempotency và compensation có kiểm thử. Đừng cố bảo đảm atomicity bằng một chuỗi `switchMap` trong browser.

## 22. Bài thực hành: tách và kiểm thử quy trình thuê thiết bị

Người dùng thuê camera `CAM-01` với hai khoảng thời gian giả định:

- **INPUT A:** `2027-01-10` tới `2027-01-12`.
- **INPUT B:** `2027-01-15` tới `2027-01-18`.
- **Quote A:** `Q-A`, `360000 VND`.
- **Quote B:** `Q-B`, `480000 VND`.
- **Hold token A/B:** `H-A` và `H-B`.
- **Ý định tạo đơn sau xác nhận:** `intent-K`; backend hỗ trợ idempotency theo header `Idempotency-Key`.
- **Biên nhận thành công:** `R-55`.

Đề bài dùng **một workflow active**, các request IDs của façade tăng từ 1, và dữ liệu HTTP được test chủ động `flush`. Không sử dụng backend thật.

### 22.1. Timeline chung cần tái hiện

| Mốc logic | Action/thao tác | State và HTTP phải chứng minh |
| --- | --- | --- |
| `T0` | Preview input có `endDay < startDay` | `editing(invalid-input)`, **không** mở GET |
| `T1` | `preview(INPUT_A)`, request 1 | `checking(1)`, GET availability A pending |
| `T2` | Trước khi A trả: `preview(INPUT_B)`, request 2 | A cancelled, `checking(2)`, GET B pending |
| `T3` | Backend B trả `available:true,holdToken:H-B` | `quoting(2)`, **một** GET quote B |
| `T4` | Dispatch lặp `availabilityConfirmed(2,H-B)` khi quote pending | Không mở GET quote thứ hai |
| `T5` | Người dùng Back khi quote B pending | Quote B cancelled; `editing`, không có POST |
| `T6` | `preview(INPUT_A)`, request 3; lần lượt flush H-A, Q-A | `review` với Quote A, **chưa** POST |
| `T7` | `confirm()` tạo `intent-K`, submit attempt 4 | `reserving(4)`, POST body theo Q-A, header key K |
| `T8` | Dispatch `confirmRequested` lần nữa khi POST pending | Vẫn chỉ có một POST |
| `T9` | POST trả HTTP 503 | `reserveUnknown`, chưa tuyên bố backend rollback |
| `T10` | `retry()`, submit attempt 5 | POST mới, **cùng** intent-K và body |
| `T11` | Retry trả `rentalId:R-55` | `done` với R-55 |
| `T12` | Tiêm `reservationSucceeded(4,R-OLD)` trễ | State `done(R-55)` không đổi |

Mốc T2 hủy request A ở client; **không** cố flush A sau khi cancelled. Mốc T12 là một action **do test tiêm trực tiếp vào reducer/Store** để kiểm chứng guard, không phải phản hồi từ một HTTP đã bị cancel.

### 22.2. Nhiệm vụ theo từng cấp độ test

1. Dựng sơ đồ workflow và nêu rõ trạng thái nào có `requestId`, `holdToken`, `quote` và `intentId`.
2. Viết `isValidRentalInput`, `isValidQuote`; tách lỗi input ra khỏi lỗi HTTP.
3. Viết `availabilityOutcome`, `quoteOutcome`, `reservationOutcome`; test `available:false`, token trống, quote giá âm và receipt trống.
4. Viết reducer: `previewRequested` chỉ mở checking với input hợp lệ; outcome cũ no-op.
5. Viết `check$` sao cho action B không hợp lệ vẫn hủy GET A cũ; giải thích vị trí của guard so với `switchMap`.
6. Viết `quote$` sao cho stale `availabilityConfirmed` không mở HTTP và duplicate confirmed đang pending không mở quote thứ hai.
7. Viết `reserve$` chỉ nghe Confirm/Retry, chặn duplicate POST đang pending.
8. Dùng `HttpTestingController` test T1–T6, kiểm tra `cancelled`, đúng query params và token header.
9. Dùng `HttpTestingController` test T7–T11, kiểm tra `Idempotency-Key` và body giống hệt khi retry.
10. Dùng reducer unit test để kiểm tra T12 (action success cũ không ghi đè done).
11. Viết một isolated Effect test với `provideMockActions` và API spy; assert đúng outcome action của bước availability.
12. Viết một `TestScheduler` test chứng minh `switchMap` chỉ giữ kết quả B khi A chậm hơn.
13. Trình bày một backend contract test cần có để chứng minh hai POST cùng intent-K **không tạo hai đơn**.
14. Nếu thay một workflow bằng hai modal hoạt động đồng thời, đề xuất thay đổi `flowId` và chính sách cancellation/concurrency nào cần thiết.
15. Giải thích vì sao route destroy giữa `reserving` chưa đủ kết luận đơn chưa tạo.

### 22.3. Gợi ý tự đối chiếu

- `T0`: pure guard chặn và Effect không mở GET.
- `T1`: chỉ có một GET availability A; Quote và Reserve chưa được phép.
- `T2`: `switchMap` unsubscribe GET A, request 2 thay bằng B; reducer cũng bỏ event outcome 1.
- `T3`: availability B hợp lệ thì reducer từ checking sang quoting **trước khi** quote Effect mở HTTP. `concatLatestFrom`/guard đọc state đã chấp nhận outcome.
- `T4`: repeated availability-confirmed action không tạo quote thứ hai do `exhaustMap` trong lúc quote đang chờ.
- `T5`: Back hủy GET quote B, không tạo POST hoặc giữ quote cũ làm giá đã xác minh.
- `T6`: GET check A và GET quote A hoàn tất, reducer vào review với Q-A; **người dùng chưa Confirm nên không POST**.
- `T7`: Confirm có intent-K và attempt 4, POST chứa quoteId `Q-A` và header key K.
- `T8`: action Confirm thứ hai bị reducer từ chối, `exhaustMap` không mở POST thứ hai khi request đầu còn sống.
- `T9`: lỗi 503 đưa vào reserveUnknown, không có kết luận server chưa commit.
- `T10`: retry có attempt 5 nhưng **giữ intent-K** và payload.
- `T11`: server trả R-55, reducer chuyển done; không cần tạo một intent khác.
- `T12`: event attempt 4 tới khi state đã done, reducer trả lại cùng state object. Biên nhận R-55 giữ nguyên.
- Thử nghiệm POST qua `HttpTestingController` chỉ chứng minh header/body và behavior phía client. Khả năng idempotent **phải kiểm ở backend**, kể cả trường hợp response đầu bị mất.

## 23. Checklist review orchestration NgRx Effects nhiều bước

- [ ] Workflow được mô hình hóa bằng state và action outcomes rõ, không chỉ nhiều booleans.
- [ ] Bước nào cần UI quan sát thì có state riêng; bước nào cần kết quả riêng thì có outcome rõ.
- [ ] Input validation và response mapping đã được tách thành các hàm thuần có test.
- [ ] Reducer thuần, deterministic, không gọi HTTP hoặc subscribe.
- [ ] Outcome A chỉ làm B khởi động sau khi reducer **chấp nhận** A.
- [ ] Effects đọc state hiện hành trước khi mở side effect có phụ thuộc state.
- [ ] Request IDs/attempt IDs được tạo ở owner đúng scope, outcome lỗi thời bị loại.
- [ ] Chính sách `switchMap` phù hợp với GET latest-only, hủy request cũ đúng lúc.
- [ ] Action preview mới không hợp lệ vẫn có thể hủy preview cũ.
- [ ] `takeUntil` đặt ở đúng inner request cần ngắt khi Back/đổi input.
- [ ] Duplicate action trong bước Quote không làm mở thêm GET đồng thời.
- [ ] POST chỉ bắt đầu khi người dùng Confirm hoặc Retry một intent được cho phép.
- [ ] Reducer guard và `exhaustMap` chặn double-submit phía client.
- [ ] Lỗi/timeout của POST không bị hiểu là backend chắc chắn chưa commit.
- [ ] Retry POST dùng lại **cùng idempotency key và payload**, không tự tạo ý định mới.
- [ ] Backend thật có contract idempotency/authorization và cách tra trạng thái sau mất response.
- [ ] HTTP response malformed được map thành failure/unknown, không kẹt pending vô hạn.
- [ ] `catchError` ở bên trong request-specific inner, outer Effects còn sống sau lỗi.
- [ ] Có unit test riêng cho guard, mapping, reducer và stale outcomes.
- [ ] Có isolated Effect test với MockActions/API spy khi cần xác minh một bước.
- [ ] Có HTTP integration test cho thứ tự, URL/header/body, số requests và `cancelled`.
- [ ] Không flush request đã cancelled để giả vờ response A về sau.
- [ ] Không nhầm test RxJS operator với test NgRx wiring hay backend idempotency.
- [ ] Signals và component chỉ đọc state/dispatch intent, không chạy thêm HTTP trùng Effects.
- [ ] Khi có nhiều workflow đồng thời, state và cancellation đều keyed theo `flowId`.
- [ ] Route/injector teardown không được coi là cơ chế rollback transaction server.
- [ ] Không đặt token nhạy cảm hoặc payload cá nhân không cần thiết trong telemetry/log.

**Ghi nhớ:** Tách orchestration không chỉ là chia một Effect lớn thành ba Effects nhỏ. Mỗi bước cần **đầu vào hợp lệ, outcome rõ, state guard, chính sách concurrency và test độc lập**. Với NgRx, reducer quyết định một transition có được phép không; Effects thực hiện IO và map outcome; Signals/RxJS đưa state tới Angular UI. Hãy kiểm thử hủy GET, từ chối response lỗi thời, chống command trùng, mapping lỗi và retry giữ nguyên intent; đồng thời nhớ rằng **hủy subscription không hoàn tác giao dịch backend**. Khi hợp đồng giữa các bước rõ ràng, việc sửa một API hoặc thay một operator không còn đòi đoán lại toàn bộ workflow.





