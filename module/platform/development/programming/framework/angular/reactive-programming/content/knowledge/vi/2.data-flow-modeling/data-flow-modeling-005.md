# Mô hình hóa loading, success, error, empty và refreshing

Trong Angular, một màn hình lấy dữ liệu từ API thường không chỉ có hai tình huống “đang tải” và “đã tải”. Người dùng có thể chưa gửi yêu cầu, đang tải lần đầu, nhận danh sách có dữ liệu, nhận danh sách rỗng, gặp lỗi mạng hoặc làm mới dữ liệu trong khi nội dung cũ vẫn hiển thị. Nếu mô hình hóa các tình huống này bằng nhiều biến boolean rời rạc, giao diện dễ rơi vào trạng thái mâu thuẫn: vừa báo lỗi vừa báo thành công, hiện màn hình rỗng khi yêu cầu còn chạy, hoặc làm mất dữ liệu đang xem chỉ vì người dùng bấm “Làm mới”.

Bài học thuộc chương **Mô hình luồng dữ liệu** của module **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu là tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và tư duy quản lý trạng thái của NgRx**; kết hợp dữ liệu đồng bộ với kết quả HTTP bất đồng bộ; quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

Sau bài này, bạn có thể:

- Phân biệt chính xác **loading**, **success**, **empty**, **error** và **refreshing** theo ý nghĩa nghiệp vụ.
- Biểu diễn trạng thái bằng một kiểu dữ liệu có ràng buộc thay vì các cờ boolean độc lập.
- Xác định khi nào giữ dữ liệu cũ, khi nào xóa dữ liệu cũ và khi nào cho phép thử lại.
- Xử lý nhiều yêu cầu nối tiếp bằng RxJS, tránh kết quả cũ ghi đè kết quả mới.
- Thiết kế giao diện, luồng sự kiện và ca kiểm thử từ cùng một mô hình trạng thái.

## 1. Năm trạng thái mô tả điều gì?

Giả sử màn hình hiển thị danh sách sản phẩm theo từ khóa tìm kiếm. Người dùng mở trang, nhập từ khóa, nhấn làm mới hoặc thử lại sau lỗi. Mỗi tình huống cần một trạng thái có nghĩa rõ ràng.

| Trạng thái | Điều đã biết | Cách hiển thị thường dùng |
| --- | --- | --- |
| **loading** | Yêu cầu đang chạy; chưa có dữ liệu hợp lệ cho ngữ cảnh hiện tại để hiển thị | Skeleton hoặc thông báo đang tải ở vùng nội dung |
| **success** | Yêu cầu thành công và có ít nhất một phần tử | Danh sách dữ liệu; thao tác liên quan đến dữ liệu được bật |
| **empty** | Yêu cầu thành công nhưng kết quả hợp lệ không có phần tử | Thông báo “Không có kết quả”, hướng dẫn điều chỉnh bộ lọc |
| **error** | Yêu cầu thất bại; có thể còn bản dữ liệu thành công trước đó | Thông báo lỗi, thao tác thử lại; nếu có dữ liệu cũ thì ghi rõ độ mới |
| **refreshing** | Đang tải lại **cùng ngữ cảnh** và có kết quả thành công trước đó để giữ trên màn hình | Tiếp tục hiển thị dữ liệu cũ cùng chỉ báo cập nhật nhỏ |

Có thể bổ sung **idle** để biểu diễn thời điểm chưa từng kích hoạt tải dữ liệu. Đây là trạng thái khởi tạo hữu ích, không phải trạng thái kết quả của API.

Hai phân biệt đặc biệt quan trọng:

1. **empty khác error**: API trả về HTTP thành công với danh sách rỗng là một kết quả hợp lệ. Không được biến “không có dữ liệu” thành lỗi mạng, cũng không được suy ra “rỗng” trước khi yêu cầu hoàn thành.
2. **refreshing khác loading**: Khi tải lại cùng bộ lọc, màn hình thường có dữ liệu trước đó. Xóa dữ liệu rồi hiện skeleton toàn trang làm giao diện nhấp nháy, mất ngữ cảnh và khiến người dùng tưởng nội dung đã biến mất.

Ví dụ, với từ khóa “angular”: lần đầu mở trang chuyển sang **loading**; API trả ba sản phẩm thì thành **success**; nhấn “Làm mới” thì thành **refreshing** nhưng vẫn thấy ba sản phẩm; nếu API trả danh sách rỗng thì thành **empty**. Nếu API thất bại trong lần làm mới, trạng thái **error** có thể vẫn mang theo ba sản phẩm cũ và nhãn “Dữ liệu có thể đã cũ”.

## 2. Định nghĩa các bất biến của trạng thái

*Bất biến* là điều phải luôn đúng khi trạng thái tồn tại. Viết bất biến trước khi viết component giúp người triển khai và người kiểm thử cùng hiểu một trạng thái có ý nghĩa gì.

| Trạng thái | Bất biến đề xuất |
| --- | --- |
| idle | Chưa có yêu cầu; không tự nhận dữ liệu là mới nhất |
| loading | Đang tải cho một khóa truy vấn; không dùng dữ liệu từ khóa truy vấn khác như kết quả mới |
| success | Yêu cầu cuối cùng cho khóa hiện tại đã thành công; số phần tử lớn hơn 0 |
| empty | Yêu cầu cuối cùng cho khóa hiện tại đã thành công; số phần tử bằng 0 |
| refreshing | Có dữ liệu thành công trước đó của **cùng khóa** và đang có yêu cầu mới |
| error | Có thông tin lỗi đủ để hiển thị/thử lại; dữ liệu cũ nếu có phải được đánh dấu là cũ |

Trong ứng dụng thật, “khóa truy vấn” có thể gồm từ khóa, bộ lọc, phân trang, quyền truy cập hoặc định danh tài nguyên. Ví dụ, danh sách sản phẩm của cửa hàng A và cửa hàng B phải có khóa khác nhau, dù cả hai đều tìm chuỗi “angular”.

Không nên suy luận trạng thái từ dữ liệu đơn lẻ:

- Danh sách rỗng **trước khi gọi API** không có nghĩa là **empty**.
- Giá trị không xác định chưa chắc là **error**; cũng có thể là chưa tải.
- Danh sách còn ba phần tử **trong lúc refresh** không có nghĩa là yêu cầu mới đã **success**.
- HTTP trả 204 hoặc mảng rỗng chỉ là **empty** khi giao thức API và nghiệp vụ định nghĩa đó là kết quả rỗng hợp lệ.

Một cách mô hình hóa tốt là dùng **discriminated union**: mỗi trạng thái chỉ mang những trường phù hợp với ý nghĩa của nó.

~~~typescript
type Snapshot<T> = {
  data: readonly T[];
  loadedAt: number;
};

type FetchState<T> =
  | { status: 'idle' }
  | { status: 'loading'; key: string }
  | {
      status: 'success';
      key: string;
      data: readonly T[];
      loadedAt: number;
    }
  | { status: 'empty'; key: string; loadedAt: number }
  | {
      status: 'refreshing';
      key: string;
      data: readonly T[];
      loadedAt: number;
    }
  | {
      status: 'error';
      key: string;
      errorMessage: string;
      stale?: Snapshot<T>;
    };
~~~

Ở kiểu trên, TypeScript bảo đảm không thể đưa **errorMessage** vào một nhánh **success** một cách tùy ý. Tuy nhiên, kiểu **readonly T[]** chưa bảo đảm rằng danh sách ở nhánh **success** không rỗng. Quy tắc “success có phần tử” vẫn phải được thực thi khi chuyển từ kết quả API sang trạng thái. Nếu muốn ràng buộc ở cấp kiểu mạnh hơn, có thể dùng kiểu mảng không rỗng và một hàm kiểm tra trước khi tạo trạng thái.

Trường **loadedAt** chỉ thời điểm dữ liệu thực sự được tải thành công. Khi bắt đầu refresh hoặc refresh thất bại, giữ nguyên thời điểm này: không được coi dữ liệu cũ là vừa cập nhật chỉ vì có yêu cầu mới.

### Vì sao không dùng nhiều cờ boolean?

Mẫu sau dễ viết nhưng cho phép những tổ hợp vô nghĩa:

~~~typescript
const isLoading = signal(false);
const isSuccess = signal(false);
const isError = signal(false);
const isEmpty = signal(false);
const isRefreshing = signal(false);
~~~

Năm cờ độc lập có thể tạo ra tới 32 tổ hợp, trong khi phần lớn không có ý nghĩa. Khi một yêu cầu bị hủy và yêu cầu khác bắt đầu, các lệnh đặt cờ ở nhiều nhánh **subscribe**, **catchError** và **finalize** càng dễ tạo ra kết quả sai. Một giá trị **FetchState<T>** làm cho *trạng thái chính* chỉ có một nhánh tại một thời điểm. Những thông tin trực giao như “đang chọn hàng nào”, “dialog nào đang mở” vẫn có thể nằm ở state riêng.

## 3. Chuyển trạng thái là một phần của mô hình dữ liệu

Luồng dữ liệu có hai loại sự kiện:

- **Ý định từ giao diện**: mở trang, thay đổi truy vấn, bấm làm mới, bấm thử lại.
- **Kết quả bất đồng bộ**: yêu cầu hoàn tất với dữ liệu, hoàn tất với danh sách rỗng, thất bại hoặc bị hủy do yêu cầu mới.

Không nên xử lý kết quả HTTP mà bỏ qua ý định khởi tạo nó. Ví dụ, phản hồi thành công cho từ khóa cũ không được ghi đè kết quả đang chờ cho từ khóa mới.

~~~mermaid
stateDiagram-v2
    [*] --> idle
    idle --> loading: tải lần đầu
    loading --> success: kết quả có phần tử
    loading --> empty: kết quả rỗng hợp lệ
    loading --> error: yêu cầu thất bại
    success --> refreshing: làm mới cùng khóa
    empty --> refreshing: làm mới cùng khóa
    refreshing --> success: kết quả có phần tử
    refreshing --> empty: kết quả rỗng hợp lệ
    refreshing --> error: làm mới thất bại
    error --> refreshing: thử lại, có snapshot cùng khóa
    error --> loading: thử lại, không có snapshot
    success --> loading: đổi khóa truy vấn
    empty --> loading: đổi khóa truy vấn
    refreshing --> loading: đổi khóa truy vấn
    error --> loading: đổi khóa truy vấn
~~~

Sơ đồ cho thấy **refreshing** có thể bắt đầu từ cả **success** và **empty**. Một kết quả rỗng cũng là dữ liệu hợp lệ của lần tải trước: khi refresh, ứng dụng có thể tiếp tục hiển thị thông báo rỗng và thêm biểu tượng đang cập nhật.

Bảng quyết định sau giúp xác định hành vi nhất quán:

| Sự kiện | Điều kiện | Trạng thái ngay sau sự kiện | Kết quả sau khi API hoàn tất |
| --- | --- | --- | --- |
| load(key) | Chưa có dữ liệu cho key | loading | success / empty / error |
| changeQuery(newKey) | Khóa mới khác khóa đang xem | loading cho newKey | success / empty / error của newKey |
| refresh() | Có snapshot thành công cùng key | refreshing, giữ snapshot | success / empty / error có thể kèm snapshot |
| refresh() | Chưa có snapshot hợp lệ | loading | success / empty / error |
| retry() | error có snapshot cùng key | refreshing, giữ snapshot | success / empty / error |
| retry() | error không có snapshot | loading | success / empty / error |

**Lưu ý về dữ liệu cũ:** Có thể giữ dữ liệu khi refresh **cùng một khóa**, nhưng không mặc nhiên giữ dữ liệu của truy vấn A trong khi hiển thị tiêu đề và bộ lọc của truy vấn B. Nếu sản phẩm yêu cầu “giữ kết quả cũ trong khi tìm kiếm mới”, phải thiết kế rõ trạng thái dữ liệu đang hiển thị thuộc khóa nào, chẳng hạn **displayedKey** khác **requestedKey**.

## 4. Triển khai với Angular Signals và RxJS

Ví dụ dưới đây minh họa một màn hình danh sách sản phẩm. **Signal** lưu trạng thái hiện thời để template đọc đồng bộ; **Subject** nhận ý định tải dữ liệu; **RxJS switchMap** kết nối các ý định đó với HTTP và hủy đăng ký ở yêu cầu cũ khi có yêu cầu mới.

Đầu tiên, giả định API trả về một mảng sản phẩm:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';

export type Product = {
  id: number;
  name: string;
};

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  list(key: string) {
    return this.http.get<Product[]>('/api/products', {
      params: { q: key },
    });
  }
}
~~~

Ví dụ dùng **HttpClient** của Angular. Ứng dụng cần cấu hình **provideHttpClient()** trong phần providers ở cấp ứng dụng. Đường dẫn API chỉ là minh họa; dự án thực tế cần thay bằng endpoint của mình.

Tiếp theo, tạo hàm lấy snapshot hiện có, chỉ khi dữ liệu thuộc đúng khóa truy vấn:

~~~typescript
function snapshotFor<T>(
  state: FetchState<T>,
  key: string,
): Snapshot<T> | undefined {
  if (!('key' in state) || state.key !== key) {
    return undefined;
  }

  switch (state.status) {
    case 'success':
    case 'refreshing':
      return { data: state.data, loadedAt: state.loadedAt };

    case 'empty':
      return { data: [], loadedAt: state.loadedAt };

    case 'error':
      return state.stale;

    default:
      return undefined;
  }
}
~~~

Hàm này thể hiện một quy tắc nghiệp vụ quan trọng: **được làm mới cùng khóa thì có thể giữ snapshot; đổi khóa thì không tự nhận snapshot cũ là dữ liệu của khóa mới**.

Store dưới đây chỉ tạo trạng thái kết quả tại một nơi, khi HTTP phát dữ liệu hoặc báo lỗi:

~~~typescript
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import { Product, ProductApi } from './product-api';

type Request = {
  key: string;
  kind: 'replace' | 'refresh';
};

// FetchState và snapshotFor là các khai báo ở phần trên.
@Injectable()
export class ProductsStore {
  private readonly api = inject(ProductApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly requests = new Subject<Request>();

  private readonly writableState =
    signal<FetchState<Product>>({ status: 'idle' });

  readonly state = this.writableState.asReadonly();

  readonly visibleItems = computed<readonly Product[]>(() => {
    const current = this.state();

    if (
      current.status === 'success' ||
      current.status === 'refreshing'
    ) {
      return current.data;
    }

    if (current.status === 'error') {
      return current.stale?.data ?? [];
    }

    return [];
  });

  readonly isInitialLoading = computed(
    () => this.state().status === 'loading',
  );

  readonly isRefreshing = computed(
    () => this.state().status === 'refreshing',
  );

  readonly isEmpty = computed(
    () => this.state().status === 'empty',
  );

  readonly errorMessage = computed(() => {
    const current = this.state();
    return current.status === 'error'
      ? current.errorMessage
      : null;
  });

  constructor() {
    this.requests.pipe(
      switchMap(({ key, kind }) => {
        const previous = this.writableState();
        const stale =
          kind === 'refresh'
            ? snapshotFor(previous, key)
            : undefined;

        if (stale) {
          this.writableState.set({
            status: 'refreshing',
            key,
            data: stale.data,
            loadedAt: stale.loadedAt,
          });
        } else {
          this.writableState.set({ status: 'loading', key });
        }

        return this.api.list(key).pipe(
          map((data): FetchState<Product> => {
            const loadedAt = Date.now();

            return data.length > 0
              ? { status: 'success', key, data, loadedAt }
              : { status: 'empty', key, loadedAt };
          }),
          catchError(() =>
            of<FetchState<Product>>({
              status: 'error',
              key,
              errorMessage: 'Không tải được sản phẩm. Hãy thử lại.',
              ...(stale ? { stale } : {}),
            }),
          ),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(next => this.writableState.set(next));
  }

  load(key: string): void {
    this.requests.next({ key, kind: 'replace' });
  }

  refresh(): void {
    const current = this.state();
    if (!('key' in current)) return;

    this.requests.next({ key: current.key, kind: 'refresh' });
  }

  retry(): void {
    const current = this.state();
    if (current.status !== 'error') return;

    this.requests.next({
      key: current.key,
      kind: current.stale ? 'refresh' : 'replace',
    });
  }
}
~~~

### Đọc luồng dữ liệu trong ví dụ

1. **load(key)** phát ra ý định tải mới; **switchMap** tạo một luồng HTTP và đồng thời hủy đăng ký HTTP trước đó nếu có.
2. Trước khi chờ HTTP trả dữ liệu, store thiết lập trạng thái **loading** hoặc **refreshing**. Quyết định giữ snapshot là quyết định đồng bộ và có thể hiển thị ngay trong template.
3. Khi HTTP trả mảng có phần tử, luồng phát **success**. Nếu trả mảng rỗng hợp lệ, luồng phát **empty**.
4. **catchError** nằm *bên trong* luồng HTTP của **switchMap**, chuyển lỗi thành một giá trị **error**. Vì vậy, lỗi của một request không làm chết luôn Subject nhận các yêu cầu về sau.
5. **takeUntilDestroyed(destroyRef)** dọn đăng ký của store khi injector sở hữu store bị hủy. Việc dùng **switchMap** xử lý hủy yêu cầu cũ; **takeUntilDestroyed** xử lý vòng đời của chính store. Hai cơ chế giải quyết hai vấn đề khác nhau.
6. Signal **visibleItems** là dữ liệu dẫn xuất. Component không phải tự sửa danh sách khi thấy **loading**, **refreshing** hoặc **error**.

Ở đây, **switchMap** phù hợp với GET danh sách mà người dùng chỉ cần kết quả của yêu cầu mới nhất. Hủy subscription thường khiến HTTP do **HttpClient** quản lý bị hủy ở phía client. Điều đó không có nghĩa một tác vụ đã chạy trên server sẽ được đảo ngược. Với các hành động ghi dữ liệu, phải chọn toán tử và chiến lược nhất quán theo nghiệp vụ, không áp dụng **switchMap** một cách máy móc.

### Hiển thị trong Angular template

Có thể đặt store tại **providers** của component trang để mỗi màn hình có một instance và một vòng đời riêng:

~~~typescript
import { Component, inject } from '@angular/core';
import { ProductsStore } from './products-store';

@Component({
  standalone: true,
  selector: 'app-products-page',
  providers: [ProductsStore],
  templateUrl: './products-page.html',
})
export class ProductsPage {
  readonly store = inject(ProductsStore);

  constructor() {
    this.store.load('');
  }

  onSearch(key: string): void {
    this.store.load(key);
  }
}
~~~

Ví dụ template dùng cú pháp control flow **@if** và **@for** của Angular:

~~~html
<button
  type="button"
  (click)="store.refresh()"
  [disabled]="store.isInitialLoading() || store.isRefreshing()">
  Làm mới
</button>

@if (store.isInitialLoading()) {
  <p role="status">Đang tải sản phẩm...</p>
} @else if (store.errorMessage() && store.visibleItems().length === 0) {
  <p role="alert">{{ store.errorMessage() }}</p>
  <button type="button" (click)="store.retry()">Thử lại</button>
} @else {
  @if (store.visibleItems().length > 0) {
    <ul>
      @for (product of store.visibleItems(); track product.id) {
        <li>{{ product.name }}</li>
      }
    </ul>
  } @else if (
    store.isEmpty() ||
    (store.isRefreshing() && store.visibleItems().length === 0)
  ) {
    <p>Chưa có sản phẩm phù hợp.</p>
  }

  @if (store.isRefreshing()) {
    <p role="status">Đang cập nhật danh sách...</p>
  }

  @if (store.errorMessage()) {
    <p role="alert">
      {{ store.errorMessage() }} Dữ liệu đang hiển thị có thể đã cũ.
    </p>
    <button type="button" (click)="store.retry()">Thử lại</button>
  }
}
~~~

Mẫu giao diện trên giữ danh sách khi refresh. Nếu lần refresh thất bại nhưng còn snapshot có phần tử, danh sách vẫn hiển thị cùng cảnh báo. Nếu lỗi xảy ra trước khi có dữ liệu, vùng nội dung hiển thị thông báo lỗi và nút thử lại. Trong một ứng dụng hoàn chỉnh, nên bổ sung trạng thái **idle**, thời điểm cập nhật cuối, điều khiển tìm kiếm thực tế và nội dung phù hợp với ngữ cảnh sản phẩm.

Lưu ý: ví dụ dùng thuộc tính **readonly** ở kiểu TypeScript để hạn chế thao tác sửa mảng từ bên ngoài. Đây là ràng buộc tại thời điểm biên dịch; nếu có code cố tình đột biến đối tượng/mảng, cần dùng quy ước dữ liệu bất biến hoặc tạo bản sao ở ranh giới thích hợp.

## 5. Ba tình huống dễ làm sai mô hình

### 5.1. Đổi bộ lọc trong khi request cũ chưa trả về

Giả sử người dùng tìm “ang”, sau đó nhanh chóng đổi thành “angular”:

~~~text
t0: load("ang")       -> loading(key = "ang")
t1: load("angular")   -> loading(key = "angular")
t2: API("angular")    -> success(key = "angular")
t3: API("ang")        -> phản hồi cũ, không được ghi đè
~~~

Với một luồng duy nhất dùng **switchMap**, subscription của yêu cầu “ang” bị hủy khi “angular” bắt đầu. Nếu kết quả còn đến qua nguồn không hủy được (Promise hoặc callback khác), cần kiểm tra **requestId** hoặc **key** trước khi áp dụng kết quả. Một trường **key** trong state giúp định nghĩa rõ “kết quả này thuộc truy vấn nào”, nhưng **chỉ lưu key trong state không tự động ngăn phản hồi cũ**; phải có cơ chế kiểm soát kết quả tại luồng cập nhật.

Với ô tìm kiếm phát liên tục theo từng ký tự, có thể bổ sung **debounceTime** và **distinctUntilChanged** trước khi tạo request. Đây là cách giảm số lần gọi; **switchMap** vẫn là cơ chế xử lý việc chỉ lấy kết quả mới nhất. Không nên nhầm hai mục đích này.

### 5.2. Làm mới thất bại sau khi đã có dữ liệu

Chuỗi trạng thái hợp lý là:

~~~text
success(data = [A, B], loadedAt = 10:00)
  -> refreshing(data = [A, B], loadedAt = 10:00)
  -> error(stale = [A, B], loadedAt = 10:00)
  -> retry
  -> refreshing(data = [A, B], loadedAt = 10:00)
  -> success(data = [A, B, C], loadedAt = 10:05)
~~~

Trong chuỗi này, **error** không bắt buộc đồng nghĩa màn hình trắng. Dữ liệu cũ vẫn hữu ích khi người dùng biết nó chưa được làm mới. Với màn hình có yêu cầu chính xác tuyệt đối (ví dụ báo giá theo thời gian thực hoặc trạng thái thanh toán), chính sách có thể không cho phép thao tác với dữ liệu cũ; khi đó cần mã hóa thêm trạng thái “stale” hoặc cờ cho phép tương tác phù hợp với nghiệp vụ.

### 5.3. Nhầm “rỗng” của một trang với “rỗng” của toàn bộ danh sách

Khi sử dụng phân trang, trang thứ ba trả mảng rỗng có thể có nghĩa **hết trang**, không có nghĩa toàn bộ danh sách đang hiển thị là **empty**. Hãy xác định đơn vị dữ liệu của state: toàn bộ tập kết quả, một trang, hay một phần được nạp thêm. Với chức năng “Tải thêm”, nên tách trạng thái của danh sách khỏi trạng thái **loadingMore** và lỗi của trang kế tiếp. Không nên cho một kết quả rỗng ở trang tiếp theo xóa dữ liệu các trang đã tải.

## 6. Signals, RxJS và NgRx đảm nhận phần nào?

Ba công cụ này có thể cùng tham gia một luồng nhưng giải quyết những vấn đề khác nhau.

| Công cụ | Vai trò phù hợp trong mô hình này | Điểm cần chú ý |
| --- | --- | --- |
| **Signals** | Giữ trạng thái hiện thời; tạo **computed** như visibleItems, isRefreshing, errorMessage; cập nhật template | **computed** phải dẫn xuất từ state, tránh phát HTTP hoặc sửa state trong computed |
| **RxJS** | Xử lý nguồn sự kiện bất đồng bộ, debounce, hủy request cũ, gom dữ liệu và lỗi về một luồng | Chọn **switchMap**, **concatMap**, **exhaustMap** hoặc **mergeMap** theo ý nghĩa của hành động |
| **NgRx** | Chuẩn hóa event/action, reducer, effect, selector khi trạng thái chia sẻ nhiều màn hình hoặc yêu cầu truy vết | Reducer phải thuần; side effect HTTP thuộc effect; đối chiếu key/requestId khi cần |

Nếu sử dụng Observable làm nguồn trạng thái chính, có thể biến nó thành Signal bằng **toSignal(state$, { initialValue: ... })** để template đọc đồng bộ, hoặc dùng **AsyncPipe** trong template. Nên có **một nguồn sự thật** cho trạng thái chính; đừng vừa duy trì thủ công một Signal vừa dùng một Observable khác có logic chuyển trạng thái độc lập cho cùng dữ liệu.

Trong NgRx, tư duy chuyển trạng thái không đổi. Một bộ action có thể gồm **loadRequested**, **refreshRequested**, **loadSucceeded**, **loadFailed**; reducer nhận action và tạo state mới; effect gọi API, phát action kết quả. Với tìm kiếm, effect thường dùng **switchMap** để ưu tiên truy vấn mới nhất. Nếu nhiều effect hoặc nhiều nguồn sự kiện cùng cập nhật một slice, reducer có thể kiểm tra **key/requestId** để loại kết quả không còn thuộc yêu cầu hiện hành.

Không phải trường hợp nào cũng dùng **switchMap**:

- Tìm kiếm/danh sách mà kết quả mới nhất thắng: thường dùng **switchMap**.
- Ghi nhiều thay đổi bắt buộc theo thứ tự: cân nhắc **concatMap**.
- Chặn thao tác gửi lặp khi thao tác trước chưa xong: cân nhắc **exhaustMap**.
- Các yêu cầu độc lập có thể chạy đồng thời: cân nhắc **mergeMap**, kèm chiến lược gom kết quả.

Ví dụ store ở trên dùng **Subject** cùng một subscription được quản lý vòng đời; nếu chỉ gọi HTTP một lần trong component, cách dùng **AsyncPipe**, **toSignal** hoặc cơ chế HTTP tương ứng có thể đơn giản hơn. Chọn cấu trúc theo số nguồn sự kiện, nhu cầu chia sẻ state và độ phức tạp thực tế.

## 7. Quy tắc hiển thị và trải nghiệm người dùng

Trạng thái dữ liệu là hợp đồng giữa luồng bất đồng bộ và giao diện. Khi đặt tên trạng thái, hãy đồng thời xác định người dùng được nhìn thấy và thực hiện điều gì.

| Trạng thái | Nội dung chính | Trạng thái tương tác |
| --- | --- | --- |
| loading | Skeleton/thông báo đang tải, tránh kết luận “không có dữ liệu” | Có thể cho sửa từ khóa; cân nhắc vô hiệu hóa nút tải lặp |
| success | Danh sách mới nhất | Cho chọn, xem, thao tác theo quyền |
| empty | Thông báo rỗng theo bộ lọc, gợi ý thay đổi điều kiện | Cho thay đổi bộ lọc hoặc làm mới |
| error không có snapshot | Lỗi rõ ràng và nút thử lại | Không giả vờ hiển thị dữ liệu thành công |
| refreshing | Nội dung lần tải trước, chỉ báo cập nhật không che toàn màn hình | Có thể cho đọc; tránh phát refresh lặp không cần thiết |
| error có snapshot | Nội dung cũ, dấu hiệu dữ liệu chưa cập nhật và nút thử lại | Hạn chế thao tác phụ thuộc dữ liệu mới theo nghiệp vụ |

Với accessibility, dùng thông báo trạng thái ngắn gọn cho thao tác đang tải và cảnh báo lỗi có thể được công nghệ hỗ trợ đọc. Tránh tạo nhiều vùng thông báo lặp đi lặp lại cho cùng một sự kiện. Nếu có hiển thị **loadedAt**, hãy cho biết đó là thời điểm dữ liệu thành công gần nhất, không phải thời điểm người dùng vừa bấm refresh.

**Empty** nên có nội dung cụ thể: “Không có sản phẩm phù hợp với bộ lọc hiện tại” truyền đạt tốt hơn “Không có dữ liệu”. Nếu đây là danh sách chưa từng có sản phẩm, có thể đưa lời kêu gọi tạo sản phẩm. Nếu là kết quả tìm kiếm rỗng, có thể gợi ý xóa từ khóa. Cùng một trạng thái kỹ thuật nhưng thông điệp phụ thuộc nghiệp vụ.

## 8. Kiểm thử chuyển trạng thái

Đừng chỉ kiểm thử rằng Signal cuối cùng có dữ liệu. Cần kiểm thử **chuỗi trạng thái**, tính đúng khóa truy vấn và cách giữ snapshot trong lỗi làm mới.

| Ca kiểm thử | Chuỗi thao tác | Kết quả cần xác nhận |
| --- | --- | --- |
| Tải lần đầu có dữ liệu | load(A) rồi API trả [1, 2] | loading(A) → success(A, 2 phần tử) |
| Tải lần đầu rỗng | load(A) rồi API trả [] | loading(A) → empty(A), không có error |
| Lỗi lần đầu | load(A) rồi HTTP lỗi | loading(A) → error(A, không có stale) |
| Refresh thành công | success(A) → refresh() → API trả [3] | refreshing(A, vẫn thấy dữ liệu cũ) → success(A, [3]) |
| Refresh rỗng | success(A) → refresh() → API trả [] | refreshing(A) → empty(A) |
| Refresh lỗi | success(A) → refresh() → HTTP lỗi | error(A) có stale của A và loadedAt cũ |
| Thử lại sau lỗi | error(A) có stale → retry() | trở lại refreshing; nếu không có stale thì loading |
| Đổi khóa truy vấn | success(A) → load(B) | loading(B), không gán dữ liệu A là kết quả B |
| Hai request cạnh tranh | load(A) → load(B) → A trả sau B | kết quả A không ghi đè trạng thái của B |
| Hủy component | request đang chạy → hủy component | subscription của store được dọn, không cập nhật từ luồng đã hủy |

Với **HttpTestingController**, có thể kích hoạt **load(A)** và **load(B)** trước khi phản hồi, rồi xác nhận request A đã bị hủy và chỉ kết quả B cập nhật state. Với **RxJS TestScheduler**, có thể mô phỏng nhiều thời điểm phát sự kiện để kiểm tra tính chất “yêu cầu mới nhất thắng”. Với Signals, kiểm tra các **computed** dựa trên từng nhánh state, đặc biệt là **visibleItems**, **isRefreshing** và **errorMessage**.

Ngoài kết quả cuối cùng, những câu hỏi sau cần có câu trả lời trong test:

- Khi refresh bắt đầu, danh sách có biến mất không?
- Khi refresh thất bại, **loadedAt** có bị đổi sai không?
- Một yêu cầu bị hủy có còn được phép phát trạng thái **error** lên giao diện không?
- Khi đổi bộ lọc, dữ liệu cũ có bị gán nhầm cho bộ lọc mới không?
- Sau một lỗi, lần tải tiếp theo có còn hoạt động không?

## 9. Bài luyện tập mô hình hóa

Cho màn hình “Danh sách khóa học” với khóa truy vấn là bộ lọc chủ đề. Ban đầu người dùng chọn chủ đề **Angular** và chưa có request nào được gửi.

1. Gửi yêu cầu Angular, API trả ba khóa học.
2. Người dùng bấm làm mới Angular. Trong lúc yêu cầu chạy, người dùng vẫn xem ba khóa học cũ. Lần làm mới thất bại.
3. Người dùng chọn chủ đề **RxJS**; API trả danh sách rỗng hợp lệ.
4. Người dùng bấm làm mới RxJS; lần này API trả hai khóa học.

Hãy tự ghi lại **status**, **key**, dữ liệu được phép hiển thị và trạng thái của **loadedAt** sau từng sự kiện. Xác định ở bước nào phải hủy yêu cầu trước đó nếu thao tác diễn ra quá nhanh.

**Gợi ý tự đối chiếu:**

| Mốc | Trạng thái chính | Dữ liệu hiển thị |
| --- | --- | --- |
| Chưa gửi yêu cầu | idle | Chưa có kết luận về dữ liệu |
| Đang tải Angular | loading(Angular) | Chưa có dữ liệu của Angular |
| Angular trả ba khóa học | success(Angular) | Ba khóa học mới |
| Đang làm mới Angular | refreshing(Angular) | Vẫn ba khóa học cũ |
| Làm mới Angular lỗi | error(Angular, stale) | Ba khóa học cũ, kèm cảnh báo |
| Đổi sang RxJS | loading(RxJS) | Không gán ba khóa Angular cho RxJS |
| RxJS trả [] | empty(RxJS) | Thông báo không có khóa học |
| Đang làm mới RxJS | refreshing(RxJS) | Giữ ngữ cảnh “không có kết quả cũ”, kèm chỉ báo cập nhật |
| RxJS trả hai khóa học | success(RxJS) | Hai khóa học mới |

Thời điểm **loadedAt** của Angular phải được giữ nguyên suốt lần refresh thất bại. Thời điểm **loadedAt** của RxJS cập nhật khi phản hồi rỗng thành công, rồi cập nhật lần nữa khi phản hồi hai khóa học thành công. Nếu đổi chủ đề khi request cũ còn chạy, dùng chiến lược ưu tiên truy vấn mới nhất và kiểm tra khóa của kết quả.

## 10. Danh sách tự kiểm tra khi thiết kế màn hình

Trước khi hoàn thiện một luồng tải dữ liệu, tự trả lời các câu hỏi sau:

1. **Empty** có thật sự là kết quả thành công từ server hay chỉ là mảng khởi tạo chưa tải?
2. **Loading** của lần đầu có khác **refreshing** khi dữ liệu cũ còn hữu ích không?
3. Dữ liệu cũ thuộc **khóa truy vấn** nào, và khi nào được giữ lại?
4. Yêu cầu A và B chạy sát nhau thì kết quả nào có quyền cập nhật state?
5. Nếu HTTP thất bại, luồng nhận yêu cầu tiếp theo có còn hoạt động?
6. Subscription được dọn khi component/store bị hủy bằng cơ chế nào?
7. Template có thể hiển thị trạng thái mâu thuẫn hoặc đánh dấu dữ liệu cũ thành mới không?
8. Test đã bao phủ chuỗi **loading → success/empty/error** và **refreshing → success/empty/error** chưa?

Mô hình trạng thái tốt giúp biến các sự kiện bất đồng bộ khó dự đoán thành những chuyển đổi rõ ràng và có thể kiểm thử. Với Angular, **Signals** làm rõ trạng thái hiện thời, **RxJS** kiểm soát thời gian và thứ tự sự kiện, còn **NgRx** mở rộng cùng tư duy đó cho luồng trạng thái chung của ứng dụng.
