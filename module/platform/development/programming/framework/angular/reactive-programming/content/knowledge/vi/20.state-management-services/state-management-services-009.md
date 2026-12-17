# Thiết kế dependency có thể thay thế khi unit test

Một dịch vụ trạng thái Angular thường vừa **giữ dữ liệu hiện tại**, vừa **điều phối sự kiện** và **gọi API bất đồng bộ**. Nếu lớp này trực tiếp tạo `HttpClient`, gọi đồng hồ hệ thống, truy cập `localStorage` và quyết định cách giao diện hiển thị lỗi, một unit test nhỏ cũng có thể cần môi trường trình duyệt, network thật hoặc nhiều mock khó kiểm soát. Ngược lại, nếu dependency được thể hiện thành **hợp đồng rõ ràng** và được cấp qua **Angular Dependency Injection (DI)**, bài test có thể thay thế đúng ranh giới cần thiết bằng một fake có thể điều khiển.

Bài thuộc chương **Dịch vụ trạng thái** của module `ANGULAR_REACTIVE_PROGRAMMING`. Phạm vi module là tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, kết hợp giá trị đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề ở đây không chỉ là viết `TestBed.configureTestingModule`, mà là **thiết kế kiến trúc ngay từ đầu để dependency có thể thay thế**: chọn ranh giới, mô tả contract, xác định vòng đời provider, giữ kiểm thử quyết định và không mock sai đối tượng cần kiểm tra.

**Sau bài này**, bạn có thể:

- Thiết kế một state service/facade không phụ thuộc trực tiếp vào cơ chế network hoặc thời gian của môi trường thật.
- Dùng `InjectionToken<T>` và `inject(...)` để khai báo dependency có thể hoán đổi mà vẫn có type checking.
- Chọn đúng `useValue`, `useClass`, `useExisting` và `useFactory`; hiểu component-level provider có thể che root provider.
- Test **state transitions**, request concurrency và teardown của Signals/RxJS bằng fake Observable có thể điều khiển.
- Phân biệt unit test facade, integration test HTTP adapter và component test, kể cả khi dự án dùng NgRx Store.

## 1. Bài toán: trạng thái đúng phụ thuộc vào đúng ranh giới

Giả sử một trang sản phẩm có thao tác **tải danh sách** và **tạo sản phẩm**. `ProductFacade` nên làm những việc sau:

1. Nhận sự kiện `refresh()` và `save(name)`.
2. Giữ `products`, `loadState` và `saveState` bằng Signals.
3. Hủy lượt GET trước khi một GET mới được chấp nhận: **latest wins**.
4. Bỏ thao tác tạo mới trùng khi POST đang chạy: **at most one in-flight** theo chính sách màn hình.
5. Phân biệt lỗi tải danh sách với lỗi tạo sản phẩm.
6. Dọn subscription khi **owner của facade** bị destroy.

Nó **không** cần biết HTTP endpoint là `/api/products` hay một SDK bên ngoài. Đó là trách nhiệm của một data-access dependency có thể thay thế.

```text
                   ProductPageComponent
                     OnPush + Signals
                            |
                    inject(ProductFacade)
                            |
             +--------------+--------------+
             |                             |
      Signals hiện tại               RxJS orchestration
  products/loadState/saveState     switchMap/exhaustMap
             |                             |
             +--------------+--------------+
                            |
                   inject(PRODUCT_GATEWAY)
                            |
                 ProductGateway contract
                       /          \
                      /            \
          Runtime HttpGateway     Test FakeGateway
             HttpClient          Subject/spy có điều khiển
                 |                       |
             Backend                Test assertions
```

Hai cấu hình sử dụng **cùng một ProductFacade thực**, chỉ khác provider của `PRODUCT_GATEWAY`. Nhờ vậy unit test kiểm tra **logic thực** chứ không kiểm một bản sao tự viết lại của facade.

### 1.1. Dependency là thứ được thay thế; hành vi của SUT là thứ cần kiểm

Trong kiểm thử, SUT (*system under test*) là **ProductFacade**. Ta thay thế phụ thuộc I/O của nó là **ProductGateway**. Không thay cả facade bằng mock rồi kết luận “đã test logic facade”.

| Tầng | Cần kiểm chứng | Dependency thích hợp |
|---|---|---|
| **Facade/state service** | State transition, retry, concurrency, teardown | Fake `ProductGateway` |
| **Gateway HTTP** | URL, method, body, header, response mapping | `HttpTestingController` |
| **Component** | DOM, nút disabled, thông báo và event gọi facade | Fake facade hoặc facade thật với fake gateway |
| **NgRx Effect** | Action → request → action kết quả; hủy theo action | Fake gateway, controlled actions stream |
| **NgRx reducer/selector** | Biến đổi state thuần và memoization | Không cần DI hay HTTP |

Không nên đồng nhất “mock càng nhiều càng tốt” với “test càng độc lập”. Mỗi test phải giữ lại **thành phần chứa logic mà nó tuyên bố kiểm tra**.

## 2. Vì sao cần tách phần phụ thuộc ra khỏi state service?

Một mẫu khó thay thế:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class HardToTestProductService {
  private readonly http = inject(HttpClient);

  readonly products = signal<readonly Product[]>([]);
  readonly loading = signal(false);

  refresh(): void {
    this.loading.set(true);

    this.http.get<Product[]>('/api/products').subscribe({
      next: data => {
        this.products.set(data);
        this.loading.set(false);
      },
      error: () => this.loading.set(false)
    });
  }
}
```

Vấn đề không nằm ở `HttpClient` — đây là API Angular được thiết kế để test. Vấn đề nằm ở **kết hợp nhiều mối quan tâm vào một lớp**:

- Chọn endpoint, giao thức HTTP và mapping response.
- Quản lý vòng đời subscription.
- Quyết định state `loading/error/data`.
- Chọn cách xử lý các lần `refresh()` chồng lấn.
- Quyết định cách giữ dữ liệu cũ khi refresh thất bại.

Một test ở lớp này phải biết nhiều chi tiết transport khi thực ra chỉ muốn khẳng định: “refresh B đến sau refresh A thì A không được ghi đè B”.

Tách thành **port/gateway** giúp test facade không cần HTTP test backend. Đổi lại, port cũng phải được kiểm tra ở một test riêng để bảo đảm adapter gọi đúng API.

### 2.1. Tách ở ranh giới có biến động, không tạo abstraction vô nghĩa

Không cần tạo một interface cho mọi phép cộng hai số hoặc mọi phương thức private. Một dependency đáng tách khi nó:

- Phụ thuộc network, thời gian, random, storage hoặc API hệ thống.
- Có thể thay cơ chế thực thi (HTTP ↔ SDK, local ↔ remote, một backend ↔ backend khác).
- Khiến test phải đợi không xác định hoặc phải chuẩn bị môi trường phức tạp.
- Là một cộng tác viên có hành vi riêng và cần fake để điều khiển thứ tự phản hồi.

Nếu dịch vụ chỉ chứa một `computed(() => price() * quantity())` thuần, không cần DI chỉ để test phép tính ấy.

## 3. Thiết kế hợp đồng `ProductGateway`

Trong TypeScript, `interface` mô tả kiểu tại compile time nhưng **không tồn tại như một token để Angular DI nhận ở runtime**. Ta dùng `InjectionToken<ProductGateway>` làm khóa DI.

```ts
// product-gateway.ts
import { InjectionToken } from '@angular/core';
import { Observable } from 'rxjs';

export interface Product {
  id: string;
  name: string;
}

export interface CreateProductInput {
  name: string;
}

export interface ProductGateway {
  loadProducts(): Observable<readonly Product[]>;
  createProduct(input: CreateProductInput): Observable<Product>;
}

export const PRODUCT_GATEWAY =
  new InjectionToken<ProductGateway>('PRODUCT_GATEWAY');
```

Phạm vi hợp đồng được thiết kế theo **ý nghĩa nghiệp vụ**:

- `loadProducts()` biểu diễn lấy snapshot danh sách.
- `createProduct(input)` biểu diễn yêu cầu tạo một sản phẩm.
- Cả hai trả **Observable** để người gọi kiểm soát subscription/cancellation phù hợp Angular/RxJS.
- Contract không buộc consumer biết URL, status code hay object `HttpRequest`.

Điều này không có nghĩa gateway che giấu mọi lỗi: lỗi vẫn đi qua `error` channel của Observable nếu adapter chưa chuyển thành một dạng lỗi có kiểu.

### 3.1. Vì sao không inject interface trực tiếp?

```ts
interface ProductGateway {
  loadProducts(): Observable<readonly Product[]>;
}

// Không hợp lệ theo kỳ vọng DI nếu chỉ có interface:
// constructor(private readonly gateway: ProductGateway) {}
```

TypeScript xóa interface khi biên dịch sang JavaScript, nên Angular không có runtime token để tra. Cần:

```ts
import { inject } from '@angular/core';
import { PRODUCT_GATEWAY } from './product-gateway';

const gateway = inject(PRODUCT_GATEWAY);
```

Hoặc dùng một **abstract class** làm runtime token nếu kiến trúc đã chọn cách đó. `InjectionToken<T>` hữu ích khi muốn contract chỉ có TypeScript interface và không ép adapter phải kế thừa một lớp cụ thể.

### 3.2. Type parameter giúp compiler, không phải runtime validator

`new InjectionToken<ProductGateway>(...)` giúp TypeScript hiểu kiểu mà `inject` trả về, nhưng không tự kiểm tra JSON response từ backend lúc runtime. Adapter có thể cần validation/schema nếu dữ liệu không đáng tin. Fake trong test cũng phải giữ đúng contract, tránh dùng `any` vô tội vạ che lỗi chữ ký.

## 4. Adapter thực: `HttpProductGateway` chỉ lo HTTP

```ts
// http-product-gateway.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import {
  CreateProductInput, Product, ProductGateway
} from './product-gateway';

@Injectable()
export class HttpProductGateway implements ProductGateway {
  private readonly http = inject(HttpClient);

  loadProducts(): Observable<readonly Product[]> {
    return this.http.get<Product[]>('/api/products');
  }

  createProduct(input: CreateProductInput): Observable<Product> {
    return this.http.post<Product>('/api/products', input);
  }
}
```

Bằng cách tách này, adapter không cần giữ `loading`/`error` của UI. Nếu backend trả DTO khác với model ứng dụng, gateway có thể `map` kết quả tại đây; test gateway sẽ kiểm ánh xạ đó.

Provider sản xuất:

```ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  PRODUCT_GATEWAY
} from './product-gateway';
import { HttpProductGateway } from './http-product-gateway';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    HttpProductGateway,
    {
      provide: PRODUCT_GATEWAY,
      useExisting: HttpProductGateway
    }
  ]
};
```

Với `useExisting`, token `PRODUCT_GATEWAY` trỏ tới **cùng instance** của `HttpProductGateway` do injector quản lý, không tạo instance thứ hai cho cùng mục đích.

Nếu ứng dụng đã có `appConfig`, thêm các provider tương ứng vào config hiện có; không cần tạo một `ApplicationConfig` mới rồi đăng ký độc lập trùng nhau.

### 4.1. Các chiến lược provider thường gặp

| Cách | Ý nghĩa | Tình huống |
|---|---|---|
| `useValue: fake` | Đăng ký **đúng object** được cấp | Unit test dùng fake/spy có thể điều khiển |
| `useClass: FakeGateway` | Injector tự tạo một instance theo lớp | Fake có dependency/logic riêng |
| `useExisting: HttpProductGateway` | Alias sang instance đã được cung cấp | Runtime adapter hoặc alias dịch vụ |
| `useFactory: () => ...` | Tạo dependency bằng factory trong injection context | Adapter phụ thuộc config, clock, môi trường |
| `useFactory: (dep) => ..., deps: [...]` | Factory nhận dependency qua danh sách `deps` | Cấu hình rõ khi cần tham số |

Ví dụ thay adapter trong test:

```ts
TestBed.configureTestingModule({
  providers: [
    ProductFacade,
    {
      provide: PRODUCT_GATEWAY,
      useValue: fakeGateway
    }
  ]
});
```

Phân biệt quan trọng: `useValue` không tự reset fake giữa các test. Nên **tạo fake mới trong mỗi `beforeEach`**, tránh trạng thái/chủ thể Observable của test trước ảnh hưởng test sau.

## 5. State facade: giữ state, điều phối RxJS, không biết HTTP URL

Ta chọn ba nhóm state:

- `products`: snapshot dữ liệu cho giao diện.
- `loadState`: `idle/loading/success/error` của GET.
- `saveState`: `idle/loading/success/error` của POST.

`switchMap` cho tải danh sách mới nhất; `exhaustMap` cho POST tạo sản phẩm để **bỏ submit mới** khi POST trước chưa hoàn tất. Những lựa chọn này là **ngữ nghĩa UI**: không xếp hàng submit trùng; không để GET cũ ghi đè GET mới.

### 5.1. Hợp đồng state

```ts
export type LoadState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success' }
  | { kind: 'error'; message: string };

export type SaveState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; productId: string }
  | { kind: 'error'; message: string };
```

Không nhất thiết phải tạo cùng một union có 10 field cho mọi thao tác. `saveState` giữ `productId` sau thành công vì đó là dữ liệu cần cho UI; `loadState` không cần mang một ID như thế.

### 5.2. Code `ProductFacade`

```ts
// product-facade.ts
import {
  DestroyRef, Injectable, computed, inject, signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, exhaustMap, map, of,
  startWith, switchMap
} from 'rxjs';

import {
  CreateProductInput, Product, PRODUCT_GATEWAY
} from './product-gateway';

export type LoadState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success' }
  | { kind: 'error'; message: string };

export type SaveState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; productId: string }
  | { kind: 'error'; message: string };

type LoadResult =
  | { kind: 'success'; items: readonly Product[] }
  | { kind: 'error'; message: string };

type SaveResult =
  | { kind: 'success'; item: Product }
  | { kind: 'error'; message: string };

@Injectable()
export class ProductFacade {
  private readonly gateway = inject(PRODUCT_GATEWAY);
  private readonly destroyRef = inject(DestroyRef);

  private readonly refreshCommands$ = new Subject<void>();
  private readonly saveCommands$ = new Subject<CreateProductInput>();

  readonly products = signal<readonly Product[]>([]);
  readonly loadState = signal<LoadState>({ kind: 'idle' });
  readonly saveState = signal<SaveState>({ kind: 'idle' });

  readonly isBusy = computed(
    () => this.loadState().kind === 'loading' ||
          this.saveState().kind === 'loading'
  );

  constructor() {
    this.refreshCommands$.pipe(
      startWith(undefined), // GET ban đầu.
      switchMap(() => {
        this.loadState.set({ kind: 'loading' });

        return this.gateway.loadProducts().pipe(
          map(items =>
            ({ kind: 'success' as const, items })
          ),
          catchError(() =>
            of({
              kind: 'error' as const,
              message: 'Không tải được danh sách sản phẩm'
            })
          )
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((result: LoadResult) => {
      if (result.kind === 'success') {
        this.products.set(result.items);
        this.loadState.set({ kind: 'success' });
      } else {
        // Chính sách UI: giữ danh sách cũ khi refresh lỗi.
        this.loadState.set({
          kind: 'error',
          message: result.message
        });
      }
    });

    this.saveCommands$.pipe(
      exhaustMap(input => {
        // Chỉ được gọi cho một submit đã được exhaustMap chấp nhận.
        this.saveState.set({ kind: 'loading' });

        return this.gateway.createProduct(input).pipe(
          map(item => ({ kind: 'success' as const, item })),
          catchError(() =>
            of({
              kind: 'error' as const,
              message: 'Không tạo được sản phẩm'
            })
          )
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((result: SaveResult) => {
      if (result.kind === 'success') {
        this.saveState.set({
          kind: 'success',
          productId: result.item.id
        });

        // POST hoàn thành; GET mới có trạng thái riêng.
        this.refresh();
      } else {
        this.saveState.set({
          kind: 'error',
          message: result.message
        });
      }
    });
  }

  refresh(): void {
    this.refreshCommands$.next();
  }

  save(name: string): void {
    const trimmed = name.trim();
    if (trimmed.length === 0) return;

    this.saveCommands$.next({ name: trimmed });
  }
}
```

Điểm thiết kế quan trọng:

1. **SUT không có `HttpClient`**. Duy nhất dependency ngoại vi là `PRODUCT_GATEWAY`.
2. `startWith(undefined)` kích hoạt GET đầu tiên khi facade được tạo; test có thể kiểm tra lần tải này mà không sleep.
3. Mỗi `refresh()` mới qua `switchMap` hủy subscription GET cũ; kết quả cũ không thể ghi đè state hiện tại.
4. `catchError` nằm **bên trong** từng GET/POST nên lỗi không kết thúc toàn bộ luồng command.
5. `exhaustMap` bỏ submit trùng khi inner POST còn hoạt động; nó **không xếp hàng** lần bấm sau.
6. `saveState` và `loadState` độc lập: POST thành công có thể kích hoạt GET refresh đang loading nhưng `saveState` vẫn success.
7. `takeUntilDestroyed(this.destroyRef)` ở **cuối pipeline** dọn cả upstream event và inner request khi owner của facade bị destroy.
8. Hai union state biểu diễn kết quả nghiệp vụ, tránh dựa vào `finalize` để tuyên bố success. `finalize` cũng chạy khi error/unsubscribe.

### 5.3. Vì sao không gọi `new HttpProductGateway()` trong facade?

```ts
// KHÔNG tạo cứng dependency:
private readonly gateway = new HttpProductGateway();
```

Bỏ qua việc ví dụ này còn thiếu `HttpClient` injection context, tạo trực tiếp adapter khiến unit test khó thay bằng fake, service tự quyết định transport, và việc đổi cấu hình production cần sửa source facade.

Dùng `inject(PRODUCT_GATEWAY)` sẽ để **injector** quyết định instance. Đây là điểm thay thế (*seam*) của bài test.

## 6. Scope của provider cũng là vòng đời state

Cùng một lớp `ProductFacade` có thể được cung cấp ở các scope khác nhau:

```ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { ProductFacade } from './product-facade';

@Component({
  selector: 'app-product-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [ProductFacade],
  template: `
    <section>
      <button type="button" (click)="facade.refresh()">
        Làm mới
      </button>

      @if (facade.loadState(); as load) {
        @switch (load.kind) {
          @case ('loading') {
            <p role="status">Đang tải danh sách...</p>
          }
          @case ('error') {
            <p role="alert">{{ load.message }}</p>
          }
        }
      }

      <ul>
        @for (product of facade.products(); track product.id) {
          <li>{{ product.name }}</li>
        }
      </ul>

      <input #nameInput aria-label="Tên sản phẩm" />
      <button type="button"
              (click)="facade.save(nameInput.value)"
              [disabled]="facade.saveState().kind === 'loading'">
        Tạo mới
      </button>

      @if (facade.saveState(); as save) {
        @switch (save.kind) {
          @case ('loading') {
            <p role="status">Đang tạo sản phẩm...</p>
          }
          @case ('error') {
            <p role="alert">{{ save.message }}</p>
          }
          @case ('success') {
            <p>Đã tạo {{ save.productId }}</p>
          }
        }
      }
    </section>
  `
})
export class ProductPageComponent {
  readonly facade = inject(ProductFacade);
}
```

Ở đây `providers: [ProductFacade]` đặt facade ở **element injector của component**. Một instance facade được tạo cho mỗi instance của trang và thường được dọn khi component bị destroy. `DestroyRef` của facade được gắn với scope injection mà facade được tạo; vì vậy phải xác định **scope thực** chứ không mặc định mọi service tự hủy cùng màn hình.

### 6.1. `providedIn: 'root'` khác `providers: [ProductFacade]`

| Provider | Ai thường dùng chung instance? | Vòng đời đáng chú ý |
|---|---|---|
| `@Injectable({ providedIn: 'root' })` | Các consumer trong root injector | Có thể sống tới khi application/root injector bị hủy |
| `@Component({ providers: [ProductFacade] })` | Component và subtree nhận provider đó | Gắn với vòng đời element injector/component |
| `providers` ở một route | Những consumer trong route injector tương ứng | Theo vòng đời route injector, phụ thuộc chiến lược router/reuse |
| `TestBed.configureTestingModule({ providers: [...] })` | Test injector của bài test | Theo vòng đời test, thường được TestBed teardown |

Một facade root thực hiện polling vô hạn có thể **không dừng** chỉ vì một component đọc nó đã biến mất. `takeUntilDestroyed` trong service chỉ dọn theo **DestroyRef của chính scope DI đó**.

### 6.2. Chọn scope theo ownership nghiệp vụ

- Form ngắn hạn, modal, màn hình độc lập: cân nhắc **component-scoped facade**.
- State chia sẻ qua một feature hoặc một router outlet: cân nhắc **route/feature scope**.
- Authentication, current tenant hoặc công việc nền xuyên ứng dụng: có thể **root-scoped**, nhưng phải có chính sách cleanup/reset riêng.
- Task backend sống sau khi UI rời trang: state/owner có thể cần Store/service cấp cao hoặc backend, không phải một modal component.

**Một dependency chỉ thay thế được đúng nơi khi test override đúng injector đang cung cấp nó.** Đây là nguồn lỗi rất phổ biến với Angular component tests.

## 7. Fake có thể điều khiển: không network, không timer thật

Để test facade, ta cần điều khiển **thời điểm GET/POST phát next, error, complete**. Một fake trả `of(...)` ngay luôn hữu ích cho happy path, nhưng không đủ để test request chồng lấn.

```ts
// fake-product-gateway.spec-helper.ts (minh họa, không cần tạo file thật)
import { Observable, Subject } from 'rxjs';
import {
  CreateProductInput, Product, ProductGateway
} from './product-gateway';

interface CreateCall {
  input: CreateProductInput;
  reply: Subject<Product>;
}

export class FakeProductGateway implements ProductGateway {
  readonly loads: Array<Subject<readonly Product[]>> = [];
  readonly creates: CreateCall[] = [];

  loadProducts(): Observable<readonly Product[]> {
    const reply = new Subject<readonly Product[]>();
    this.loads.push(reply);
    return reply.asObservable();
  }

  createProduct(input: CreateProductInput): Observable<Product> {
    const reply = new Subject<Product>();
    this.creates.push({ input, reply });
    return reply.asObservable();
  }
}
```

`FakeProductGateway` thực hiện **đúng contract**. Nó không có HTTP, không có URL, không cần delay. Test giữ `fake.loads[0]` và `fake.loads[1]` để phát theo thứ tự bất kỳ.

Lưu ý:

- `Subject` không tự complete sau một lần `next`; trong fake hãy gọi `complete()` sau emission nếu muốn mô phỏng `HttpClient.get/post` hữu hạn.
- Fake ghi lại đầu vào `input` giúp test assert payload đã được trim và đúng operation.
- Khi một subscription bị `switchMap` hủy, `reply.next(...)` đến muộn **không truyền tới facade** nữa, dù fake vẫn có thể phát.
- Fake này không khẳng định server/HTTP transport thật có hỗ trợ abort; điều đó cần adapter/integration test khác.

### 7.1. Fake quyết định vs mock dự đoán

**Fake có điều khiển** cho phép test tạo ra các chuỗi:

```text
GET A subscribe → GET B subscribe → A next muộn → B next
POST A subscribe → user click B bị bỏ → A complete → POST C subscribe
GET trả 500 giả → facade nhận error state → reload thành công
```

Một mock chỉ trả `of(products)` ngay sẽ bỏ qua chính sự cạnh tranh thời gian mà chúng ta muốn kiểm.

**Spy** phù hợp để assert một hàm được gọi bao nhiêu lần và với tham số nào. **Fake Observable/Subject** phù hợp để mô phỏng lifecycle của dữ liệu bất đồng bộ. Có thể kết hợp hai cách trong cùng test.

## 8. Unit test facade với `TestBed` và `useValue`

Nguyên tắc: **inject facade thật, thay gateway**, không cần `provideHttpClient()` vì unit test này không dùng adapter HTTP.

```ts
import { TestBed } from '@angular/core/testing';
import { ProductFacade } from './product-facade';
import { PRODUCT_GATEWAY } from './product-gateway';
import { FakeProductGateway } from './fake-product-gateway';

describe('ProductFacade', () => {
  let facade: ProductFacade;
  let fake: FakeProductGateway;

  beforeEach(() => {
    fake = new FakeProductGateway();

    TestBed.configureTestingModule({
      providers: [
        ProductFacade,
        { provide: PRODUCT_GATEWAY, useValue: fake }
      ]
    });

    facade = TestBed.inject(ProductFacade);
  });

  it('tải ban đầu và cập nhật Signals từ kết quả fake', () => {
    expect(fake.loads.length).toBe(1);
    expect(facade.loadState().kind).toBe('loading');

    fake.loads[0].next([
      { id: 'P01', name: 'Bàn phím' }
    ]);
    fake.loads[0].complete();

    expect(facade.products()).toEqual([
      { id: 'P01', name: 'Bàn phím' }
    ]);
    expect(facade.loadState().kind).toBe('success');
  });
});
```

Test không phụ thuộc:

- API có chạy hay không.
- Máy thật có kết nối mạng không.
- HTTP endpoint triển khai ra sao.
- `setTimeout` chạy nhanh hay chậm.

Nó chỉ chứng minh **ProductFacade chuyển state đúng khi gateway phát dữ liệu**.

### 8.1. Đừng “mock” luôn `loadState.set` của facade

Nếu test thay toàn bộ facade bằng một object chứa `loadState = signal({ kind: 'success' })` rồi assert nó vẫn success, bạn chỉ kiểm **fake tự giữ giá trị nó đã được cấp**. Đó là **component test** hợp lệ khi muốn kiểm template, nhưng không phải **unit test hành vi facade**.

### 8.2. Một fake mới cho mỗi test

`Subject` giữ subscriber và các thông báo phát theo từng instance. Reuse fake qua nhiều `it` dễ làm test phụ thuộc thứ tự. TestBed cũng nên được cấu hình trước khi gọi `TestBed.inject`; sau khi injector đã instantiate, sửa providers có thể thất bại hoặc không tác động instance cũ.

## 9. Test cạnh tranh GET: lượt mới thay lượt cũ

Đây là yêu cầu trực tiếp của một dịch vụ trạng thái reactive. Unit test cần chứng minh **response muộn của A không được ghi vào Signal khi B đã bắt đầu**.

```ts
it('bỏ kết quả GET cũ khi có refresh mới', () => {
  // Sau beforeEach: GET A được tạo trong constructor.
  const first = fake.loads[0];

  facade.refresh();
  expect(fake.loads.length).toBe(2);

  const latest = fake.loads[1];
  expect(facade.loadState().kind).toBe('loading');

  // Fake vẫn có thể phát, nhưng subscription A đã bị switchMap hủy.
  first.next([{ id: 'A', name: 'Dữ liệu cũ' }]);
  first.complete();

  expect(facade.products()).toEqual([]);

  latest.next([{ id: 'B', name: 'Dữ liệu mới' }]);
  latest.complete();

  expect(facade.products()).toEqual([
    { id: 'B', name: 'Dữ liệu mới' }
  ]);
  expect(facade.loadState().kind).toBe('success');
});
```

Không dùng `Thread.sleep` hay delay ngẫu nhiên để ép race condition. Fake Subject cho phép thực thi các mốc thời gian **theo đúng thứ tự mà test chọn**, nên test lặp lại được.

### 9.1. Một lỗi GET không làm chết luồng refresh

```ts
it('sau GET error vẫn refresh lại được', () => {
  fake.loads[0].error(new Error('Network unavailable'));

  expect(facade.loadState().kind).toBe('error');
  expect(facade.products()).toEqual([]);

  facade.refresh();
  expect(fake.loads.length).toBe(2);
  expect(facade.loadState().kind).toBe('loading');

  fake.loads[1].next([{ id: 'P02', name: 'Chuột' }]);
  fake.loads[1].complete();

  expect(facade.loadState().kind).toBe('success');
  expect(facade.products()[0].id).toBe('P02');
});
```

Vì `catchError` nằm **trong inner GET**, outer `refreshCommands$` không kết thúc sau một request error. Đây là ranh giới error handling cần được kiểm tra, không phải chỉ assert một chuỗi thông báo.

### 9.2. Một refresh lỗi có thể giữ dữ liệu cũ

```ts
it('giữ snapshot cũ khi refresh thất bại', () => {
  fake.loads[0].next([
    { id: 'P01', name: 'Bàn phím' }
  ]);
  fake.loads[0].complete();

  facade.refresh();
  fake.loads[1].error(new Error('503'));

  expect(facade.loadState().kind).toBe('error');
  expect(facade.products()[0].id).toBe('P01');
});
```

Đây là **chính sách UI có chủ ý**: giữ last known data nhưng hiển thị trạng thái lỗi refresh. Một màn hình khác có thể xóa dữ liệu cũ khi key/tenant thay đổi; lúc đó phải gắn state với đúng key, không âm thầm hiển thị dữ liệu của người dùng hoặc entity cũ.

## 10. Test POST: một lượt đang chạy, lỗi độc lập với GET

`exhaustMap` đang thực thi chính sách “khi tạo sản phẩm đang chạy thì bỏ những lần submit thêm”. Vì vậy state loading chỉ được đặt **khi inner được chấp nhận**.

### 10.1. Bỏ submit trùng và trim input

```ts
it('bỏ submit mới khi POST trước chưa xong', () => {
  facade.save('  Bàn phím  ');
  facade.save('Chuột'); // Bị exhaustMap bỏ trong lúc đang POST.

  expect(fake.creates.length).toBe(1);
  expect(fake.creates[0].input).toEqual({
    name: 'Bàn phím'
  });
  expect(facade.saveState().kind).toBe('loading');

  fake.creates[0].reply.next({
    id: 'P01',
    name: 'Bàn phím'
  });
  fake.creates[0].reply.complete();

  expect(facade.saveState()).toEqual({
    kind: 'success',
    productId: 'P01'
  });

  // POST thành công làm GET refresh mới (dù GET trước còn pending).
  expect(fake.loads.length).toBe(2);

  facade.save('Chuột');
  expect(fake.creates.length).toBe(2);
});
```

Nếu sản phẩm **phải ghi nhận mọi click** thì `exhaustMap` không phù hợp; chọn `concatMap`, hoặc một quy trình command có idempotency/retry theo yêu cầu. Việc test được phép dự đoán “click B bị bỏ” chỉ đúng vì contract UI đã nói rõ điều đó.

### 10.2. Lỗi POST không thay trạng thái GET

```ts
it('lỗi POST nằm trong saveState, không gán lỗi vào loadState', () => {
  expect(facade.loadState().kind).toBe('loading');

  facade.save('Chuột');
  expect(fake.creates.length).toBe(1);

  fake.creates[0].reply.error(new Error('POST thất bại'));

  expect(facade.saveState()).toEqual({
    kind: 'error',
    message: 'Không tạo được sản phẩm'
  });

  expect(facade.loadState().kind).toBe('loading');

  // GET vẫn đang chạy và có thể thành công độc lập.
  fake.loads[0].next([
    { id: 'P01', name: 'Bàn phím' }
  ]);
  fake.loads[0].complete();

  expect(facade.loadState().kind).toBe('success');
  expect(facade.saveState().kind).toBe('error');
});
```

Ở đây lỗi HTTP thô không bị lộ ra UI. Unit test không cần biết status code 500 hay 503; test mapper HTTP có thể nằm ở adapter hoặc một error translator được inject riêng nếu chính sách phân loại lỗi phức tạp.

## 11. Teardown là hành vi cần test, không chỉ cấu hình

Với `takeUntilDestroyed`, việc owner bị destroy phải dọn subscription đang hoạt động. Để kiểm tra **teardown**, dùng một `EnvironmentInjector` con làm chủ facade và một fake Observable có callback dọn tài nguyên.

### 11.1. Một bài test teardown gọn, dùng cách chuẩn

```ts
import { EnvironmentInjector, createEnvironmentInjector } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';
import { ProductFacade } from './product-facade';
import {
  Product, ProductGateway, PRODUCT_GATEWAY
} from './product-gateway';

it('unsubscribe request pending khi child injector destroy', () => {
  let tornDown = 0;

  const fake: ProductGateway = {
    loadProducts: () => new Observable<readonly Product[]>(() => {
      return () => { tornDown++; };
    }),
    createProduct: () => new Observable<Product>(() => {
      return () => { tornDown++; };
    })
  };

  const child = createEnvironmentInjector(
    [
      ProductFacade,
      { provide: PRODUCT_GATEWAY, useValue: fake }
    ],
    TestBed.inject(EnvironmentInjector)
  );

  const facade = child.get(ProductFacade);
  expect(facade.loadState().kind).toBe('loading');
  expect(tornDown).toBe(0);

  child.destroy();
  expect(tornDown).toBe(1);
});
```

Test xác minh **subscription bị unsubscribe**, không tuyên bố backend đã hủy command đã gửi. Một `HttpClient` GET được unsubscribe thường hủy request ở phía client, nhưng một POST đã tới backend vẫn có thể được xử lý; thiết kế business command cần idempotency/hợp đồng hủy riêng.

### 11.2. Đặt `takeUntilDestroyed` cuối pipeline

```ts
events$.pipe(
  switchMap(() => gateway.loadProducts()),
  takeUntilDestroyed(destroyRef)
);
```

Khi owner destroy, toán tử cuối có thể hủy **cả outer và inner**. Nếu đặt `takeUntilDestroyed` trước `switchMap`, outer có thể complete nhưng `switchMap` vẫn chờ inner đang chạy hoàn tất; như vậy không luôn dừng request đang chạy ngay lúc destroy.

## 12. Cẩn thận với provider ở component: root mock có thể không thắng

Một source khó kiểm thử:

```ts
@Component({
  selector: 'app-feature',
  standalone: true,
  providers: [
    ProductFacade,
    { provide: PRODUCT_GATEWAY, useClass: HttpProductGateway }
  ],
  template: `...`
})
export class FeatureComponent {}
```

Ở đây component **tự cấp** cả facade lẫn gateway. Unit/component test chỉ viết:

```ts
TestBed.configureTestingModule({
  providers: [
    { provide: PRODUCT_GATEWAY, useValue: fakeGateway }
  ]
});
```

**không tự bảo đảm thay được gateway tại element injector**. Angular tra provider gần nhất trước; component-level `PRODUCT_GATEWAY` có thể che provider ở test/root injector.

Cách sửa trong component test:

```ts
import { TestBed } from '@angular/core/testing';

TestBed.overrideComponent(FeatureComponent, {
  set: {
    providers: [
      ProductFacade,
      { provide: PRODUCT_GATEWAY, useValue: fakeGateway }
    ]
  }
});

const fixture = TestBed.createComponent(FeatureComponent);
fixture.detectChanges();
```

Nếu component chỉ có `providers: [ProductFacade]` và gateway ở root/injector cha, TestBed provider cho `PRODUCT_GATEWAY` thường đủ vì facade trong component sẽ tra gateway lên cha. Nhưng nếu component **tự cấp token gateway**, phải override đúng scope.

### 12.1. Cách khác: thay toàn bộ facade khi test component

Nếu test chỉ nhằm kiểm **DOM và event của component**, có thể thay facade bằng một fake có Signals:

```ts
import { signal } from '@angular/core';

const fakeFacade = {
  products: signal<readonly Product[]>([]),
  loadState: signal<LoadState>({ kind: 'idle' }),
  saveState: signal<SaveState>({ kind: 'idle' }),
  refresh: jasmine.createSpy('refresh'),
  save: jasmine.createSpy('save')
};

TestBed.overrideComponent(ProductPageComponent, {
  set: {
    providers: [
      { provide: ProductFacade, useValue: fakeFacade }
    ]
  }
});
```

Ở đây component vẫn dùng `inject(ProductFacade)` nhưng nhận **fake value**. Test có thể đổi `fakeFacade.loadState.set({ kind: 'loading' })` và kiểm template, hoặc click button rồi kiểm `fakeFacade.save` được gọi với tên nhập.

**Đây là component unit test**, không phải kiểm facade thật. Cần **bộ unit test facade riêng** như phần 8–11.

### 12.2. Thay provider trước khi tạo fixture/injector

Nên gọi `TestBed.configureTestingModule(...)` và `TestBed.overrideComponent(...)` **trước** `TestBed.createComponent(...)` hoặc `TestBed.inject(...)` tạo instance cần thay. Nếu đổi provider sau khi instance đã được tạo, test có thể vẫn giữ reference đến dependency cũ.

## 13. Component test: khi Signal đổi, OnPush template có cập nhật?

Component dùng `OnPush` và template đọc `facade.loadState()`. Ta có thể thay facade để kiểm DOM mà không chạy HTTP.

```ts
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

describe('ProductPageComponent', () => {
  it('hiển thị lỗi tải và gọi refresh qua nút', async () => {
    const fakeFacade = {
      products: signal<readonly Product[]>([]),
      loadState: signal<LoadState>({ kind: 'idle' }),
      saveState: signal<SaveState>({ kind: 'idle' }),
      refresh: jasmine.createSpy('refresh'),
      save: jasmine.createSpy('save')
    };

    TestBed.overrideComponent(ProductPageComponent, {
      set: {
        providers: [
          { provide: ProductFacade, useValue: fakeFacade }
        ]
      }
    });

    const fixture = TestBed.createComponent(ProductPageComponent);
    fixture.detectChanges();

    fakeFacade.loadState.set({
      kind: 'error',
      message: 'Không tải được'
    });

    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Không tải được');

    const button = fixture.nativeElement.querySelector('button');
    button.click();

    expect(fakeFacade.refresh).toHaveBeenCalledTimes(1);
  });
});
```

Test này chứng minh sự kết nối giữa **Signal state và DOM OnPush**, không chứng minh mạng hoạt động. Thay vào đó, integration test toàn luồng có thể giữ facade thật và fake gateway để kiểm cả **DI + state + render**, nhưng không cần kiểm mọi chi tiết adapter HTTP trong một bài test như vậy.

### Tại sao không dùng `fakeFacade.loadState = ...`?

Template đang gọi `facade.loadState()`: nó cần một **Signal function**. Thay property bằng object thường làm hỏng contract. Test nên cấp `signal(...)` thật, rồi điều khiển bằng `set`. Với NgRx, tương đương là dùng `MockStore` hoặc selector override đúng loại consumer.

## 14. Test HTTP adapter riêng với `HttpTestingController`

Khi muốn kiểm request URL/method/body, **không mock `HttpProductGateway`**. Đây chính là SUT, chỉ thay phần backend của `HttpClient`.

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { HttpProductGateway } from './http-product-gateway';

describe('HttpProductGateway', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        HttpProductGateway
      ]
    });
  });

  it('GET danh sách đúng endpoint', () => {
    const gateway = TestBed.inject(HttpProductGateway);
    const controller = TestBed.inject(HttpTestingController);

    let received: readonly Product[] | undefined;

    gateway.loadProducts().subscribe(items => {
      received = items;
    });

    const request = controller.expectOne('/api/products');
    expect(request.request.method).toBe('GET');

    request.flush([{ id: 'P01', name: 'Bàn phím' }]);

    expect(received).toEqual([
      { id: 'P01', name: 'Bàn phím' }
    ]);

    controller.verify();
  });

  it('POST truyền đúng body', () => {
    const gateway = TestBed.inject(HttpProductGateway);
    const controller = TestBed.inject(HttpTestingController);

    let created: Product | undefined;

    gateway.createProduct({ name: 'Chuột' }).subscribe(item => {
      created = item;
    });

    const request = controller.expectOne('/api/products');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({ name: 'Chuột' });

    request.flush({ id: 'P02', name: 'Chuột' });

    expect(created?.id).toBe('P02');
    controller.verify();
  });
});
```

**Thứ tự providers quan trọng:** `provideHttpClient()` trước `provideHttpClientTesting()` để test backend ghi đè backend transport thật theo cách Angular khuyến nghị.

Trong test adapter, `HttpTestingController` có thể kiểm request đã được cancel khi consumer unsubscribe trước response:

```ts
const subscription = gateway.loadProducts().subscribe();

const request = controller.expectOne('/api/products');
subscription.unsubscribe();

expect(request.cancelled).toBeTrue();
controller.verify({ ignoreCancelled: true });
```

Đây là bằng chứng **hủy request tại lớp HTTP testing client**, không phải backend đã rollback giao dịch.

## 15. Phụ thuộc thời gian, ID và storage: thiết kế token riêng

Những nguồn không quyết định dễ khiến unit test thất bại ngẫu nhiên:

- `Date.now()` hoặc timezone hiện tại.
- `Math.random()` / `crypto.randomUUID()`.
- `localStorage`/`sessionStorage`.
- Scheduler/timer thật.
- Tính năng trình duyệt hoặc SDK ngoài Angular.

Đừng mock toàn bộ global object khi có thể **inject một contract nhỏ**.

### 15.1. Clock có thể điều khiển

```ts
import { InjectionToken, inject } from '@angular/core';

export interface Clock {
  now(): number;
}

export const CLOCK = new InjectionToken<Clock>('CLOCK', {
  providedIn: 'root',
  factory: () => ({ now: () => Date.now() })
});
```

Service dùng clock:

```ts
@Injectable()
export class ExpiringSelectionService {
  private readonly clock = inject(CLOCK);

  readonly lastChangedAt = signal<number | null>(null);

  select(id: string): void {
    // ...ghi ID theo policy...
    this.lastChangedAt.set(this.clock.now());
  }
}
```

Test:

```ts
const fakeClock: Clock = { now: () => 1_700_000_000_000 };

TestBed.configureTestingModule({
  providers: [
    ExpiringSelectionService,
    { provide: CLOCK, useValue: fakeClock }
  ]
});

const service = TestBed.inject(ExpiringSelectionService);
service.select('P01');

expect(service.lastChangedAt()).toBe(1_700_000_000_000);
```

Không cần đổi timezone máy, không cần spy `Date.now` toàn môi trường. Nếu logic dựa vào khoảng thời gian hết hạn, fakeClock có thể giữ một biến `now` writable trong test để tiến thời gian chính xác.

### 15.2. Token dành cho ID generator

```ts
export interface IdGenerator {
  next(): string;
}

export const ID_GENERATOR = new InjectionToken<IdGenerator>(
  'ID_GENERATOR', {
    providedIn: 'root',
    factory: () => ({
      next: () => crypto.randomUUID()
    })
  }
);
```

Test thay bằng fake:

```ts
const ids: IdGenerator = {
  next: jasmine.createSpy('next').and.returnValue('REQ-TEST-001')
};
```

Nhờ ID cố định, mọi assertion về `requestId` hoặc deduplication dễ đọc và ổn định.

### 15.3. Storage: tách hợp đồng hơn là truy cập global

```ts
export interface DraftStore {
  load(key: string): string | null;
  save(key: string, value: string): void;
  remove(key: string): void;
}
```

Production adapter có thể dùng `localStorage` khi chạy ở browser, trong khi test dùng `Map` trong memory. Nếu ứng dụng có SSR, việc truy cập `window.localStorage` trong constructor có thể không hợp lệ; DI giúp trì hoãn/chọn adapter đúng môi trường.

Bất kể storage thật hay fake, **không lưu dữ liệu nhạy cảm không cần thiết** và cần làm rõ scope user/tenant, thời hạn và quy tắc xóa dữ liệu.

## 16. Khi dependency là Observable, đừng tạo fake sai ngữ nghĩa

Một fake quá “dễ tính” có thể khiến unit test thành công nhưng production sai. Cần giữ các thuộc tính liên quan đến contract:

| Contract runtime | Fake cần mô phỏng |
|---|---|
| HTTP Observable là cold | Mỗi lời gọi hoặc subscription tạo hành vi tương ứng với API |
| GET/POST HTTP hữu hạn | Sau response, có `complete` |
| HTTP có thể error | Có cách phát `error` |
| Request có thể bị unsubscribe | Có teardown hoặc tối thiểu không phát tới subscriber đã đóng |
| Cùng source được chia sẻ | Fake phải mô phỏng đúng sharing nếu logic test dựa vào nó |
| Stream vô hạn/polling | Không tự complete sau emission đầu nếu runtime không như vậy |

Ví dụ fake **đồng bộ**:

```ts
const fakeGateway: ProductGateway = {
  loadProducts: () =>
    of([{ id: 'P01', name: 'Bàn phím' }]),
  createProduct: input =>
    of({ id: 'P02', name: input.name })
};
```

Phù hợp test đường **happy path**, nhưng không giúp kiểm `switchMap` hủy request A khi B bắt đầu. Vì vậy dùng `Subject` hoặc `TestScheduler` khi cần test concurrency.

### 16.1. Test scheduler và thời gian ảo

Với `debounceTime(300)`, `retry({ delay: ... })` hoặc `timer`, đừng dùng `await new Promise(resolve => setTimeout(resolve, 500))` trong mọi test. Có thể chọn:

- `fakeAsync`/`tick` khi Angular test đang chạy timer với cơ chế được hỗ trợ.
- `TestScheduler`/marble tests để kiểm các emission theo thời gian ảo thuần RxJS.
- Một `SchedulerLike` được inject ở ranh giới dữ liệu nếu chính sách scheduling là logic riêng cần thay.

```ts
import { debounceTime, distinctUntilChanged, switchMap } from 'rxjs';

// Trong service có stream query$ do caller cấp:
const results$ = query$.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap(query => gateway.search(query))
);
```

Test cần chỉ ra **khi nào query mới được chuyển đến gateway**. Nếu `debounceTime` đứng trước `switchMap`, request cũ còn có thể phát trong khoảng chờ debounce; đây là **ngữ nghĩa pipeline**, không phải bug của TestBed.

### 16.2. Không nhầm fake Promise với cancellation

Nếu contract trả `Promise`, thay bằng Promise có thể điều khiển:

```ts
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}
```

Nhưng khi Promise đã bắt đầu, `unsubscribe` khỏi `from(promise)` **không hủy công việc Promise**. Nếu production API hỗ trợ `AbortSignal`, contract nên biểu diễn signal và fake phải kiểm abort. Còn nếu chỉ muốn ngăn response cũ ghi state, kiểm `requestId`/generation guard riêng.

## 17. NgRx: fake repository/gateway nhưng giữ Store hoặc Effect thật

Với NgRx, cách thay dependency cũng tương tự, nhưng cần xác định **SUT là gì**.

### 17.1. Nếu kiểm reducer/selector, không cần DI

`createReducer` và `createSelector` là hàm thuần trong trường hợp thông thường. Unit test tạo state/actions rồi assert kết quả:

```ts
const initialState = {
  products: [] as readonly Product[],
  load: { kind: 'idle' as const }
};

// Pseudocode cho reducer thuộc feature của bạn:
// const next = productsReducer(initialState, productsLoaded({ products }));
// expect(next.products).toEqual(products);
// expect(next).not.toBe(initialState);
```

Không nên tạo HTTP fake chỉ để test reducer. Tách test theo trách nhiệm giúp dễ chẩn đoán lỗi.

### 17.2. Nếu kiểm component đọc Store, dùng `MockStore`

```ts
import { TestBed } from '@angular/core/testing';
import { MockStore, provideMockStore } from '@ngrx/store/testing';

// Giả định selectProductVm đã được định nghĩa trong feature.
TestBed.configureTestingModule({
  providers: [
    provideMockStore({
      selectors: [
        {
          selector: selectProductVm,
          value: {
            products: [],
            loading: false,
            error: null
          }
        }
      ]
    })
  ]
});

const store = TestBed.inject(MockStore);
store.overrideSelector(selectProductVm, {
  products: [{ id: 'P01', name: 'Bàn phím' }],
  loading: false,
  error: null
});
store.refreshState();
```

Một component dùng `store.selectSignal(selectProductVm)` hoặc `store.select(selectProductVm)` có thể được test với selector value có kiểm soát. Với một số kiểu selector factory có tham số, cần thiết kế khác thay vì trông chờ override theo function identity bất kỳ.

### 17.3. Nếu kiểm Effect, thay gateway chứ không mock cả Effect

Giả sử Effect xử lý `loadRequested`:

```ts
@Injectable()
export class ProductsEffects {
  private readonly actions$ = inject(Actions);
  private readonly gateway = inject(PRODUCT_GATEWAY);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(loadRequested),
      switchMap(() =>
        this.gateway.loadProducts().pipe(
          map(products => loadSucceeded({ products })),
          catchError(() =>
            of(loadFailed({ message: 'Tải thất bại' }))
          )
        )
      )
    )
  );
}
```

Trong test Effect:

- Cấp một `Actions` stream có thể phát `loadRequested` theo thứ tự muốn.
- Cấp `PRODUCT_GATEWAY` fake qua `useValue`.
- Subscribe output Effect hoặc dùng công cụ test Effect tương ứng.
- Assert action thành công/thất bại và hủy lượt cũ.
- Test riêng reducer để xác nhận action áp dụng state đúng, có `requestId` nếu nhiều entity hoặc nhiều lượt có thể cùng chạy.

Không dùng `exhaustMap` toàn cục nếu nghiệp vụ cho phép tải nhiều product ID đồng thời; nó có thể bỏ action ID khác đang tới trong lúc bận. Concurrency là hợp đồng nghiệp vụ, không phải chỉ là chi tiết DI.

### 17.4. Đừng tạo hai nguồn sự thật

Nếu Store đã giữ `products` và `loadState`, một ProductFacade local cũng giữ bản sao writable có thể gây lệch. Có thể chọn:

- Facade mỏng **ủy quyền đến Store**, expose selector/`selectSignal` và dispatch actions.
- Facade local **sở hữu state** chỉ dùng trong component, gateway cung cấp dữ liệu.
- Query/cache service sở hữu server data, component giữ operation UI state độc lập.

Kiểm thử tốt phải làm rõ **lớp nào được phép ghi state có thẩm quyền**.

## 18. Design for testability không làm mất encapsulation

Một số cách “cho dễ test” có thể làm hỏng thiết kế:

### Sai: mở hết private fields

```ts
// Không nên biến gateway thành public chỉ để test có thể gọi.
public gateway = inject(PRODUCT_GATEWAY);
```

Test nên kích hoạt hành vi qua **API công khai** như `refresh()`, `save()` và quan sát **Signal public readonly**. Chỉ kiểm việc gateway được gọi qua fake, không cần truy cập member private.

### Sai: thêm `if (isTest)` vào production code

```ts
// Không nên:
if (environment.test) {
  return of(fakeProducts);
}
```

Điều đó trộn cấu hình test vào runtime logic, có nguy cơ chạy sai nhánh khi build. Thay provider theo injection token ở **test setup** là một ranh giới sạch hơn.

### Sai: mock nội dung mà bạn muốn kiểm

Nếu SUT là `ProductFacade`, không nên spy toàn bộ `ProductFacade.refresh` rồi assert state của một fake khác. Nếu SUT là `HttpProductGateway`, không được mock cả gateway; dùng `HttpTestingController` để kiểm HTTP request.

### Sai: fake phát sai hợp đồng

Fake `loadProducts()` trả `NEVER` trong một test đang mong happy path mà không có cách complete; test có thể treo. Fake `createProduct()` phát nhiều `next` nếu production HTTP chỉ phát một response có thể che lỗi thiết kế. Hãy mô tả rõ **nguồn fake cold/hot**, emission, error, teardown.

### Sai: test phụ thuộc thứ tự chạy của suite

Tạo fake singleton ở file scope và reuse qua nhiều `it` có thể giữ calls/Subjects từ test trước. Mỗi test nên có fixture/injector/fake mới hoặc reset minh bạch. Không dựa vào test A đã nạp dữ liệu cho test B.

## 19. Checklist chẩn đoán lỗi Dependency Injection trong test

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa |
|---|---|---|
| `NullInjectorError` cho `PRODUCT_GATEWAY` | Chưa đăng ký token ở injector có hiệu lực | Cấp provider `useValue` hoặc adapter runtime |
| “Không có provider cho HttpClient” trong unit test facade | Test đã lỡ tạo adapter HTTP thật | Fake `PRODUCT_GATEWAY`; nếu test adapter thì `provideHttpClient()` |
| Test có fake nhưng vẫn thấy HTTP thật | Component/route cung cấp provider gần hơn, hoặc factory tạo adapter khác | Kiểm tra scope; `overrideComponent`/provider ở đúng injector |
| `NG0203: inject() must be called from an injection context` | Gọi `inject` trong hàm thường hoặc dùng `new Service()` ngoài DI | `TestBed.inject` hoặc `runInInjectionContext` |
| Test GET response muộn không tái hiện được | Fake trả `of(...)` đồng bộ | Fake `Subject`/TestScheduler có điều khiển |
| Test dùng `tick` vẫn chưa xong | Promise/microtask khác timer; stream chưa complete | Dùng API chờ microtask/scheduler phù hợp |
| Test hủy subscription nhưng fake không có teardown | Fake không mô phỏng lifecycle | Thêm Observable teardown spy, kiểm owner destroy |
| `MockStore` không cập nhật selector trong component | Override sai selector hoặc chưa refresh state | `overrideSelector`, `refreshState`, đúng identity selector |
| Fake giữa nhiều test “rò” dữ liệu | Fake/Subject singleton, không reset | Tạo mới trong `beforeEach` |
| Test component che lỗi thật của facade | Component dùng fake facade | Có unit test facade thật với fake gateway riêng |
| Test adapter pass nhưng UI không update | Chưa kiểm state/Signal/OnPush | Thêm facade/component test đúng tầng |

### `TestBed.runInInjectionContext` dùng khi nào?

Một function không phải class DI vẫn có thể gọi `inject(...)` nếu chạy trong injection context:

```ts
import { inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';

function createGatewayConsumer() {
  return inject(PRODUCT_GATEWAY);
}

const gateway = TestBed.runInInjectionContext(
  () => createGatewayConsumer()
);
```

Dùng khi **API đang kiểm** thật sự là một factory/function sử dụng `inject`. Đối với `ProductFacade` là `@Injectable`, `TestBed.inject(ProductFacade)` đã là đường phù hợp; đừng dùng `new ProductFacade()` bên ngoài injector.

## 20. Bài tập thực hành

### Bài A — Chọn dependency nào nên thay

Một service quản lý trạng thái đang gọi:

```ts
const now = Date.now();
const id = crypto.randomUUID();
return this.http.get('/api/products/' + id);
```

Câu hỏi: phải thay thế những dependency nào để test có thể quyết định hoàn toàn đầu vào, và nên **giữ thật** thành phần nào khi test state transitions?

<details>
<summary>Đáp án bài A</summary>

Tách ít nhất `Clock` cho thời điểm hiện tại, `IdGenerator` cho ID và `ProductGateway`/HTTP adapter cho I/O. Unit test cấp fake clock, ID generator và gateway qua DI, nhưng **giữ thật service state** chứa transitions và concurrency cần kiểm. Kiểm HTTP endpoint trong test adapter riêng với `HttpTestingController`. Không thêm `environment.test` vào logic production.

</details>

### Bài B — Tại sao root fake không được dùng?

Một component khai báo:

```ts
@Component({
  providers: [
    ProductFacade,
    { provide: PRODUCT_GATEWAY, useClass: HttpProductGateway }
  ]
})
class FeatureComponent {}
```

Trong test, bạn chỉ cấu hình:

```ts
TestBed.configureTestingModule({
  providers: [
    { provide: PRODUCT_GATEWAY, useValue: fakeGateway }
  ]
});
```

Nhưng component vẫn gọi gateway HTTP. Giải thích và đưa cách sửa.

<details>
<summary>Đáp án bài B</summary>

Component có **element injector** cấp `PRODUCT_GATEWAY` bằng `HttpProductGateway`, gần điểm inject hơn provider ở TestBed injector. Cần `TestBed.overrideComponent(FeatureComponent, { set: { providers: [ProductFacade, { provide: PRODUCT_GATEWAY, useValue: fakeGateway }] } })` **trước khi tạo fixture**, hoặc thiết kế lại component chỉ cấp `ProductFacade` còn gateway do parent/root injector cung cấp.

</details>

### Bài C — Kiểm GET A/B không bị ghi đè

Facade dùng `switchMap` cho refresh. Test tạo fake có hai `Subject` làm response cho GET A và GET B:

```ts
const first = fake.loads[0];

facade.refresh();
const latest = fake.loads[1];

first.next([{ id: 'A', name: 'Cũ' }]);
latest.next([{ id: 'B', name: 'Mới' }]);
```

Hãy nêu assertion quan trọng và tại sao test dùng `Subject` thay vì `of(...)`.

<details>
<summary>Đáp án bài C</summary>

Assert `fake.loads.length === 2`; sau khi A đến muộn, `facade.products()` **không** chứa A; sau khi B phát, chỉ chứa B và `loadState().kind === 'success'`. Dùng `Subject` để điều khiển thứ tự sự kiện và giữ A pending khi B subscribe. `of(...)` phát/complete đồng bộ, không tái hiện được hai request chồng lấn và response sai thứ tự.

</details>

### Bài D — Chọn cấp độ kiểm thử

Có ba yêu cầu:

1. POST dùng URL/body đúng contract.
2. Sau khi POST thành công và GET refresh lỗi, UI vẫn phân biệt `saveState=success` với `loadState=error`.
3. Khi component OnPush đọc Signal `loadState()` chuyển error, DOM hiện cảnh báo.

Bạn sẽ test ở tầng nào và thay dependency gì?

<details>
<summary>Đáp án bài D</summary>

1. **Adapter test:** giữ `HttpProductGateway` thật, dùng `provideHttpClientTesting` và `HttpTestingController` để kiểm URL/method/body.
2. **Facade unit test:** giữ `ProductFacade` thật, cấp `FakeProductGateway` bằng `useValue`; điều khiển POST success và GET error, assert hai Signals độc lập.
3. **Component test:** giữ `ProductPageComponent` thật, thay facade bằng fake Signals hoặc dùng facade thật + gateway fake; đổi `loadState`, chạy ổn định change detection rồi assert DOM chứa thông báo lỗi. Khi component tự cấp facade ở `providers`, cần `overrideComponent` đúng scope.

</details>

## 21. Checklist thiết kế service dễ thay thế và dễ kiểm

- [ ] Xác định **SUT** của từng test: facade, adapter, component hay NgRx Effect/reducer?
- [ ] Facade có giữ trách nhiệm **state transitions và concurrency**, không chứa URL/transport không cần thiết?
- [ ] Dependency ngoại vi có contract nhỏ theo nghiệp vụ (`ProductGateway`) thay vì API quá rộng?
- [ ] Nếu contract là TypeScript `interface`, đã có runtime DI token (`InjectionToken<T>` hoặc abstract class) chưa?
- [ ] Adapter production được cấp đúng bằng `useExisting`/`useClass`/`useFactory`; không vô tình tạo instance thứ hai?
- [ ] Test facade thay **gateway** chứ không thay logic facade?
- [ ] Provider fake được đăng ký **trước khi instance SUT được tạo**?
- [ ] Đã kiểm tra component-/route-/root-level provider precedence chưa?
- [ ] Nếu component tự cấp token, đã dùng `overrideComponent` thay đúng scope chưa?
- [ ] Fake có thể điều khiển `next`, `error`, `complete` và teardown khi test timing?
- [ ] Test có kiểm **refresh A/B**, lỗi retry, submit trùng và trạng thái load/save độc lập?
- [ ] Có tránh timer thật, network thật, random ID và system clock không kiểm soát?
- [ ] Với `HttpClient` adapter, đã dùng `provideHttpClient()` rồi `provideHttpClientTesting()` đúng thứ tự?
- [ ] Với Signals và OnPush, có component test DOM thay vì chỉ kiểm property?
- [ ] Nếu dùng `takeUntilDestroyed`, đã hiểu DestroyRef thuộc **scope owner** nào?
- [ ] Test teardown có chứng minh unsubscribe/cancellation ở **client** mà không suy diễn rollback backend?
- [ ] NgRx selector/reducer thuần có test riêng; Effect thay gateway và action stream, không mock cả effect?
- [ ] Nếu dữ liệu có nhiều source of truth, đã xác định ai thực sự sở hữu state và cache?
- [ ] Fake có được reset/tạo lại mỗi test để không phụ thuộc thứ tự suite không?
- [ ] Có tránh thêm nhánh `if (isTest)` hoặc mở API private chỉ để test không?

**Ghi nhớ:** Một state service **dễ unit test** không phải service chứa hàng loạt `spyOn`, mà là service có **dependency được định danh bằng contract** và được cấp qua injector. Hãy giữ **ProductFacade thật** để kiểm Signals, RxJS concurrency và vòng đời; thay **ProductGateway** bằng fake có thể điều khiển. Kiểm adapter HTTP thật với `HttpTestingController`, kiểm component OnPush với Signal fake, và kiểm NgRx theo đúng tầng reducer/selector/Effect. Đặc biệt, phải hiểu **scope DI**: thay provider ở sai injector có thể khiến test âm thầm dùng dependency sản xuất.

---

### Tài liệu tham khảo

- [Angular — Dependency injection](https://angular.dev/guide/di): tokens, injectors, provider configuration.
- [Angular — Configuring dependency providers](https://angular.dev/guide/di/dependency-injection-providers): `useValue`, `useClass`, `useExisting` và `useFactory`.
- [Angular — Testing services](https://angular.dev/guide/testing/services): `TestBed` và thử nghiệm service có DI.
- [Angular — Test HTTP requests](https://angular.dev/guide/http/testing): `provideHttpClientTesting`, `HttpTestingController`.
- [Angular — Signals](https://angular.dev/guide/signals): Signals, computed và change detection.
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed): teardown theo `DestroyRef`.
- [NgRx — Store testing](https://ngrx.io/guide/store/testing): `MockStore` và selector overrides.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `exhaustMap`, `catchError` và lifecycle.
