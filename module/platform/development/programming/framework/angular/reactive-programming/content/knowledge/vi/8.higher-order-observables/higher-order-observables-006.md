# Lựa chọn operator cho tìm kiếm, gửi biểu mẫu, lưu dữ liệu và tải tệp

Trong Angular, nhiều thao tác trông giống nhau ở phần giao diện: người dùng gõ từ khóa, bấm “Gửi”, sửa tài liệu hoặc chọn vài tệp để tải lên. Mỗi thao tác đều có thể tạo **Observable của một công việc bất đồng bộ**, chẳng hạn một HTTP request. Tuy nhiên, **cách xử lý khi công việc mới xuất hiện trong lúc công việc trước chưa xong** khác nhau hoàn toàn theo nghiệp vụ.

Ví dụ, khi tìm kiếm, kết quả cũ thường hết giá trị; khi gửi biểu mẫu, ta thường muốn chống bấm lặp; khi lưu từng bản thay đổi cần giữ thứ tự, việc bỏ qua một yêu cầu là sai; còn khi tải nhiều tệp độc lập, thực hiện song song có giới hạn giúp tận dụng mạng. Bốn toán tử higher-order quan trọng của RxJS là **`switchMap`**, **`exhaustMap`**, **`concatMap`** và **`mergeMap`**.

Bài thuộc chương **Luồng bậc cao** của module **ANGULAR_REACTIVE_PROGRAMMING**. Ta sẽ kết hợp luồng sự kiện với trạng thái đồng bộ/bất đồng bộ qua **RxJS và Angular Signals**, liên hệ **NgRx Effects**, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện **higher-order Observable** và vai trò của bốn toán tử ánh xạ kết hợp luồng (flattening).
- Chọn operator dựa trên hợp đồng nghiệp vụ: **thay thế**, **bỏ khi bận**, **xếp hàng** hay **song song**.
- Triển khai tìm kiếm dùng `switchMap`, submit dùng `exhaustMap`, lưu tuần tự dùng `concatMap` và tải nhiều tệp dùng `mergeMap` với giới hạn concurrency.
- Giải thích khác biệt giữa **hủy subscription phía client** và **khả năng máy chủ đã xử lý request**, cùng ảnh hưởng của retry và idempotency.
- Dùng `catchError` đúng phạm vi, giới hạn vòng đời bằng `toSignal`/`takeUntilDestroyed` và kiểm thử tác động của thứ tự thời gian.

## 1. Vì sao cần higher-order Observable?

Giả sử một luồng chứa các từ khóa:

~~~ts
import { Subject, map } from 'rxjs';

const searchText$ = new Subject<string>();

const nested$ = searchText$.pipe(
  map(query => http.get<Product[]>('/api/products', {
    params: { q: query },
  })),
);
~~~

Kết quả của `nested$` là **`Observable<Observable<Product[]>>`**: mỗi emission từ nguồn ngoài chứa **một Observable HTTP mới**. Chỉ dùng `map` khiến ta có các inner Observable chưa được điều phối. Cần cơ chế **subscribe vào inner, chuyển emission ra ngoài và quyết định làm gì khi inner trước chưa hoàn tất**.

~~~text
Nguồn ngoài (outer):     query-1 ------ query-2 ------- query-3
                             |             |               |
                             v             v               v
Inner Observable:         HTTP-1         HTTP-2          HTTP-3
                             \             |               /
                              \-- flatten theo một quy tắc --/
                                             |
                                      Kết quả cho UI
~~~

Bốn toán tử thường dùng có cấu trúc chung:

~~~ts
outer$.pipe(
  switchMap(value => inner$(value)),
);
~~~

Chúng đều nhận mỗi emission của nguồn ngoài, tạo một Observable bên trong rồi phát kết quả của những inner được chấp nhận. Điểm khác nhau nằm ở **hành vi khi outer phát tiếp trong lúc inner đang hoạt động**.

## 2. Bốn chính sách xử lý công việc

| Operator | Inner đang chạy, outer phát thêm | Thứ tự kết quả | Ngữ nghĩa phù hợp |
| --- | --- | --- | --- |
| **`switchMap`** | Hủy đăng ký inner cũ, chuyển sang inner mới | Quan tâm kết quả của lần mới nhất được theo dõi | **Thay thế công việc lỗi thời**: tìm kiếm, gợi ý |
| **`exhaustMap`** | **Bỏ qua** emission mới khi còn inner hoạt động | Hoàn tất công việc đã nhận, không xếp hàng cái bị bỏ | **Chỉ nhận một việc khi rảnh**: chống submit trùng |
| **`concatMap`** | **Xếp hàng** emission mới để xử lý sau | Các inner được đăng ký tuần tự, giữ thứ tự hoàn tất theo hàng | **Không bỏ việc, giữ thứ tự**: lưu từng bản thay đổi |
| **`mergeMap`** | Cho inner mới chạy **đồng thời**, có thể giới hạn số lượng | Kết quả có thể đến không theo thứ tự đầu vào | **Độc lập, song song**: tải nhiều tệp |

Hình dung outer phát `A`, `B` và `C` trước khi tác vụ `A` hoàn tất:

~~~text
switchMap:   A bắt đầu -- hủy A --> B bắt đầu -- hủy B --> C
exhaustMap:  A bắt đầu -- B bị bỏ -- C bị bỏ ----------- A xong
concatMap:   A bắt đầu -- B vào hàng -- C vào hàng --> A xong --> B --> C
mergeMap:    A bắt đầu -- B bắt đầu -- C bắt đầu ------> hoàn tất theo tốc độ riêng
~~~

**Không có operator “đúng nhất” cho mọi API.** Phải xác định **event nào được chấp nhận**, **công việc nào có thể hủy/bỏ**, **có cần giữ thứ tự** và **có được phép chạy song song** trước khi chọn operator.

### 2.1. Hủy Observable không đồng nghĩa hoàn tác ở máy chủ

Khi `switchMap` unsubscribe một inner HTTP, Angular `HttpClient` thường hủy request đang chạy ở phía client. Nhưng request có thể đã tới máy chủ và được xử lý. Vì vậy:

- Dùng `switchMap` cho **GET tìm kiếm** thường hợp lý: chỉ cần kết quả mới nhất trên UI.
- Không mặc định dùng `switchMap` cho **POST thanh toán**, **PUT lưu bản ghi** hoặc yêu cầu ghi có hậu quả nghiệp vụ: hủy đăng ký phía trình duyệt **không bảo đảm** server chưa ghi.
- `exhaustMap` ngăn event lặp khi một inner đang hoạt động **trong đúng subscription đó**; nó không thay thế idempotency và xác nhận giao dịch phía server.
- `concatMap` giữ thứ tự **đăng ký/hoàn tất trong pipeline đó**; nó không bảo đảm dữ liệu được lưu bền vững nếu ứng dụng đóng hoặc mạng mất.

## 3. Tìm kiếm: chọn `switchMap` để bỏ kết quả lỗi thời

Yêu cầu: người dùng nhập `a`, `an`, `angular`. Nếu HTTP cho `an` trả về sau HTTP cho `angular`, giao diện vẫn phải giữ kết quả của truy vấn mới nhất được chấp nhận.

Mô hình phù hợp:

~~~text
Input thay đổi
    |
    v
Chuẩn hóa -> debounce -> bỏ trùng
    |
    v
switchMap(query => HTTP GET)
    |
    v
State kết quả mới nhất -> Angular template
~~~

Ví dụ component Angular:

~~~ts
import { HttpClient } from '@angular/common/http';
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Product {
  id: number;
  name: string;
}

type SearchState =
  | { status: 'idle'; items: Product[] }
  | { status: 'loading'; items: Product[] }
  | { status: 'success'; items: Product[] }
  | { status: 'error'; items: Product[]; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="query">Tìm sản phẩm</label>
    <input id="query" [formControl]="queryControl" />

    @if (result().status === 'loading') {
      <p>Đang tìm kiếm...</p>
    }
    @if (result().status === 'error') {
      <p role="alert">Không tải được kết quả.</p>
    }
    @if (result().status === 'success') {
      <ul>
        @for (product of result().items; track product.id) {
          <li>{{ product.name }}</li>
        } @empty {
          <li>Không tìm thấy sản phẩm</li>
        }
      </ul>
    }
  `,
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', {
    nonNullable: true,
  });

  readonly result = toSignal(
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      map(query => query.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<SearchState>({
            status: 'idle',
            items: [],
          });
        }

        return this.http.get<Product[]>('/api/products', {
          params: { q: query },
        }).pipe(
          map((items): SearchState => ({
            status: 'success',
            items,
          })),
          catchError(() => of<SearchState>({
            status: 'error',
            items: [],
            message: 'Không kết nối được máy chủ.',
          })),
          startWith({
            status: 'loading' as const,
            items: [] as Product[],
          }),
        );
      }),
    ),
    {
      initialValue: {
        status: 'idle',
        items: [],
      } as SearchState,
    },
  );
}
~~~

Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()` và API `GET /api/products?q=...` trả về `Product[]`. `toSignal` đăng ký vào pipeline ngay khi component khởi tạo và tự dọn theo injection context mặc định; template đọc `result()` như trạng thái hiện tại.

### Từng operator trong pipeline làm gì?

1. `startWith` đưa giá trị control ban đầu vào luồng; `valueChanges` không tự phát giá trị này khi subscribe.
2. `map(trim)` chuẩn hóa chuỗi; `debounceTime(300)` chờ khoảng ngừng nhập; `distinctUntilChanged` tránh gọi lại cùng truy vấn liên tiếp.
3. `switchMap` unsubscribe Observable HTTP trước khi đăng ký Observable của truy vấn mới.
4. `startWith({status:'loading'})` nằm **bên trong mỗi request** để mỗi lần tìm kiếm đã qua debounce có trạng thái tải riêng.
5. `catchError` nằm **trong inner HTTP**, trả state lỗi cho lần tìm kiếm đó; một lỗi request không kết thúc toàn bộ stream theo dõi input.

**Giới hạn thời điểm:** Request cũ chỉ bị hủy khi giá trị mới **đi qua `debounceTime` và đến `switchMap`**. Trong 300 ms chờ debounce, response cũ vẫn có thể hoàn tất và xuất hiện tạm thời. Nếu UX yêu cầu ẩn kết quả cũ ngay từ phím gõ đầu tiên, phải mô hình thêm trạng thái “đang sửa truy vấn” hoặc thay đổi điểm hủy theo nhu cầu.

Không chọn `concatMap` cho gợi ý chỉ cần kết quả mới nhất: nó có thể làm nhiều kết quả cũ xuất hiện theo hàng đợi. `mergeMap` có thể khiến response cũ ghi đè response mới. `exhaustMap` có thể bỏ qua truy vấn mới trong lúc một request còn chạy. Các hành vi ấy thường sai cho ô tìm kiếm.

## 4. Gửi biểu mẫu: `exhaustMap` khi đang gửi thì không nhận lần bấm mới

Giả sử biểu mẫu gửi yêu cầu hỗ trợ. Người dùng có thể nhấp nút “Gửi” vài lần rất nhanh, nhưng hợp đồng UI là **chỉ tiếp nhận một lần gửi trong lúc lần trước chưa xong**. Operator phù hợp là `exhaustMap`.

~~~ts
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError,
  exhaustMap,
  of,
  startWith,
  Subject,
  map,
} from 'rxjs';

type SubmitState =
  | { status: 'idle' }
  | { status: 'submitting' }
  | { status: 'success'; ticketId: string }
  | { status: 'error'; message: string };

@Component({
  selector: 'app-support-form',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="subject">Nội dung yêu cầu</label>
    <input id="subject" [formControl]="subjectControl" />
    <button (click)="submit()" [disabled]="isSubmitting()">
      {{ isSubmitting() ? 'Đang gửi...' : 'Gửi yêu cầu' }}
    </button>
    @if (state().status === 'success') {
      <p role="status">Đã gửi thành công.</p>
    }
    @if (state().status === 'error') {
      <p role="alert">Gửi thất bại hoặc dữ liệu không hợp lệ.</p>
    }
  `,
})
export class SupportFormComponent {
  private readonly http = inject(HttpClient);
  private readonly submitClicks = new Subject<void>();

  readonly subjectControl = new FormControl('', {
    nonNullable: true,
  });

  readonly state = toSignal(
    this.submitClicks.pipe(
      exhaustMap(() => {
        const subject = this.subjectControl.value.trim();

        if (!subject) {
          return of<SubmitState>({
            status: 'error',
            message: 'Vui lòng nhập nội dung.',
          });
        }

        return this.http.post<{ ticketId: string }>(
          '/api/support-tickets',
          { subject },
        ).pipe(
          map((response): SubmitState => ({
            status: 'success',
            ticketId: response.ticketId,
          })),
          catchError(() => of<SubmitState>({
            status: 'error',
            message: 'Không gửi được yêu cầu.',
          })),
          startWith({ status: 'submitting' as const }),
        );
      }),
    ),
    { initialValue: { status: 'idle' } as SubmitState },
  );

  readonly isSubmitting = computed(
    () => this.state().status === 'submitting',
  );

  submit(): void {
    this.submitClicks.next();
  }
}
~~~

**Vì sao lấy snapshot form bên trong `exhaustMap`?** Callback chỉ được gọi khi một lần submit **được operator chấp nhận**. Khi request đang chạy, những click mới không đi vào callback, nên không đọc form và không tạo request thừa. Giá trị `subject` được chụp tại thời điểm chấp nhận và dùng cho toàn bộ request đó.

`startWith` tạo state `submitting` ngay khi inner mới được subscribe; `computed` dùng state đó để vô hiệu hóa nút. Kể cả khi click vẫn được phát theo cách khác, `exhaustMap` tiếp tục bỏ qua click trong lúc request chưa hoàn tất. Sau success/error, inner kết thúc và một lần bấm mới có thể được chấp nhận.

**Không nên nhầm “bỏ click khi đang bận” với “xử lý mọi yêu cầu”.** Nếu nghiệp vụ yêu cầu nhận cả các lần bấm đã được chấp nhận trước đó, `concatMap` hoặc mô hình queue sẽ thích hợp hơn. Mặt khác, `exhaustMap` không ngăn người dùng gửi trùng sau khi request đầu đã hoàn tất, hoặc gửi cùng yêu cầu từ hai tab. API cần **idempotency key**, ràng buộc nghiệp vụ hoặc cơ chế chống trùng phía server khi có yêu cầu.

### `exhaustMap` và trạng thái lỗi

Nếu một HTTP request lỗi nhưng `catchError` đặt **bên ngoài toàn bộ stream** và biến nó thành kết thúc Observable, các lần submit sau có thể không còn được xử lý. Trong ví dụ, lỗi được xử lý **bên trong inner**, nhờ đó sau lỗi operator sẵn sàng tiếp nhận một lần bấm mới.

Nếu có yêu cầu tự retry, cần cân nhắc liệu request có an toàn để gửi lại. Với POST tạo tài nguyên, retry không có idempotency có thể sinh bản ghi trùng nếu response thất lạc sau khi server đã tạo tài nguyên.

## 5. Lưu dữ liệu: `concatMap` khi mọi bản thay đổi phải giữ thứ tự

Giả sử trình chỉnh sửa phát ra các snapshot đã được người dùng chấp nhận lưu:

~~~text
Lưu #1: title = "A"
Lưu #2: title = "AB"
Lưu #3: title = "ABC"
~~~

Nếu ba request PUT chạy song song, response đến sai thứ tự có thể khiến phiên bản cũ ghi đè phiên bản mới, tùy backend. Nếu yêu cầu là **mỗi lệnh lưu đã chấp nhận đều phải gửi tuần tự**, `concatMap` cung cấp một hàng đợi trên client.

~~~ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { catchError, concatMap, map, of, Subject } from 'rxjs';

interface DraftSnapshot {
  documentId: string;
  revision: number;
  text: string;
}

type SaveOutcome =
  | { kind: 'saved'; revision: number }
  | { kind: 'failed'; revision: number };

@Injectable()
export class DocumentSaveQueue {
  private readonly http = inject(HttpClient);
  private readonly saveRequests = new Subject<DraftSnapshot>();

  // Observable chỉ đọc để một subscriber có vòng đời rõ ràng tiêu thụ.
  readonly outcomes$ = this.saveRequests.pipe(
    concatMap(snapshot =>
      this.http.put<void>(
        '/api/documents/' + encodeURIComponent(snapshot.documentId),
        snapshot,
      ).pipe(
        map((): SaveOutcome => ({
          kind: 'saved',
          revision: snapshot.revision,
        })),
        catchError(() => of<SaveOutcome>({
          kind: 'failed',
          revision: snapshot.revision,
        })),
      ),
    ),
  );

  enqueue(snapshot: DraftSnapshot): void {
    this.saveRequests.next({ ...snapshot });
  }
}
~~~

Đây là một **hàng đợi trong bộ nhớ**, hoạt động khi có subscriber của `outcomes$`. Cần thiết lập subscription **trước khi gọi `enqueue`**, vì `Subject` sẽ không lưu lại emission trước đó.

Ví dụ sử dụng trong component sở hữu thao tác lưu:

~~~ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-document-editor',
  standalone: true,
  providers: [DocumentSaveQueue],
  template: `<button (click)="save()">Lưu phiên bản</button>`,
})
export class DocumentEditorComponent {
  private readonly queue = inject(DocumentSaveQueue);
  private readonly destroyRef = inject(DestroyRef);
  private revision = 0;
  private currentText = 'Nội dung đang chỉnh sửa';

  constructor() {
    this.queue.outcomes$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(outcome => {
      // Cập nhật thông báo và revision theo kết quả thực tế.
      console.log(outcome);
    });
  }

  save(): void {
    this.queue.enqueue({
      documentId: 'doc-42',
      revision: ++this.revision,
      text: this.currentText,
    });
  }
}
~~~

Trong trường hợp này, `concatMap` subscribe vào request #2 **sau khi request #1 kết thúc**, rồi mới request #3. Việc xử lý lỗi bên trong từng HTTP giúp request lỗi tạo ra `failed` và hàng tiếp theo vẫn được chạy.

### Điều gì `concatMap` bảo đảm và không bảo đảm?

- **Có:** thứ tự tiếp nhận các snapshot trong **một subscription đang hoạt động**, và thứ tự subscribe inner HTTP theo hàng.
- **Có:** giữ những event mới trong hàng chờ trong lúc inner đang chạy, thay vì bỏ hoặc hủy chúng.
- **Không:** lưu bền hàng đợi khi trình duyệt đóng; nếu component bị hủy, các request đang chờ trong pipeline mất.
- **Không:** bảo đảm không có tác nhân khác (tab khác, thiết bị khác) cùng ghi tài liệu; cần revision/ETag/optimistic locking ở server.
- **Không:** bảo đảm mỗi request đã hoàn tất **thành công**; ví dụ trên còn có nhánh `failed`, chưa tự retry.

Nếu nguồn phát cực nhanh (ví dụ auto-save theo từng phím), hàng chờ có thể tăng không giới hạn. Có thể **debounce** hoặc **gộp snapshot chưa được chấp nhận** ở phía nguồn, nhưng không tự ý bỏ các command mà sản phẩm đã hứa sẽ lưu từng lần.

### Nếu chỉ muốn “bản mới nhất” thì sao?

Với tính năng **preview** hoặc lấy dữ liệu để hiển thị, `switchMap` có thể hợp lý. Với autosave dữ liệu ghi thật, việc hủy request cũ ở client **không bảo đảm** ngăn cập nhật cũ tới server; chỉ đổi `concatMap` thành `switchMap` không đủ để đảm bảo “bản cuối cùng thắng”. Cần hợp đồng ghi có revision, version guard, idempotency hoặc API chỉ chấp nhận bản có phiên bản mới hơn.

## 6. Tải nhiều tệp: `mergeMap` với giới hạn đồng thời

Khi người dùng chọn ba tệp độc lập, thứ tự hoàn tất có thể không quan trọng. Gửi từng tệp tuần tự bằng `concatMap` làm giảm mức tận dụng mạng; dùng `mergeMap` cho phép song song. Tuy nhiên, để không phát quá nhiều request cùng lúc, dùng tham số concurrency:

~~~ts
source$.pipe(
  mergeMap(request => uploadOne(request), 2),
);
~~~

Số `2` nghĩa là **tối đa hai inner Observable đang hoạt động cùng lúc** trong một subscription. Các request còn lại đợi trong hàng nội bộ cho đến khi có slot. Đây là giới hạn ở pipeline này, không phải giới hạn chung cho mọi tab của ứng dụng.

### Ví dụ Angular upload có progress từng tệp

~~~ts
import {
  HttpClient,
  HttpEventType,
  HttpResponse,
  HttpUploadProgressEvent,
} from '@angular/common/http';
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, filter, map, mergeMap, of, scan, startWith, Subject } from 'rxjs';

interface UploadReceipt {
  id: string;
}

interface UploadRequest {
  localId: number;
  file: File;
}

interface UploadUpdate {
  localId: number;
  filename: string;
  phase: 'uploading' | 'completed' | 'failed';
  percentage: number | null;
}

@Component({
  selector: 'app-multi-upload',
  standalone: true,
  template: `
    <input
      #picker type="file" multiple
      (change)="addFiles(picker.files); picker.value = ''"
    />
    @for (item of entries(); track item.localId) {
      <p>
        {{ item.filename }} — {{ item.phase }}
        @if (item.percentage !== null) {
          ({{ item.percentage }}%)
        }
      </p>
    }
  `,
})
export class MultiUploadComponent {
  private readonly http = inject(HttpClient);
  private readonly pending = new Subject<UploadRequest>();
  private nextLocalId = 0;

  readonly updates = toSignal(
    this.pending.pipe(
      mergeMap(({ localId, file }) => {
        const body = new FormData();
        body.append('file', file, file.name);

        return this.http.post<UploadReceipt>(
          '/api/uploads',
          body,
          {
            observe: 'events',
            reportProgress: true,
          },
        ).pipe(
          filter(
            (event): event is
              | HttpUploadProgressEvent
              | HttpResponse<UploadReceipt> =>
              event.type === HttpEventType.UploadProgress ||
              event.type === HttpEventType.Response,
          ),
          map((event): UploadUpdate => {
            if (event.type === HttpEventType.UploadProgress) {
              return {
                localId,
                filename: file.name,
                phase: 'uploading',
                percentage: event.total
                  ? Math.round(100 * event.loaded / event.total)
                  : null,
              };
            }

            return {
              localId,
              filename: file.name,
              phase: 'completed',
              percentage: 100,
            };
          }),
          catchError(() => of<UploadUpdate>({
            localId,
            filename: file.name,
            phase: 'failed',
            percentage: null,
          })),
          startWith({
            localId,
            filename: file.name,
            phase: 'uploading' as const,
            percentage: 0,
          }),
        );
      }, 2),
      scan(
        (all, update) => ({ ...all, [update.localId]: update }),
        {} as Record<number, UploadUpdate>,
      ),
    ),
    { initialValue: {} as Record<number, UploadUpdate> },
  );

  readonly entries = computed(() => Object.values(this.updates()));

  addFiles(files: FileList | null): void {
    if (!files) return;

    for (const file of Array.from(files)) {
      this.pending.next({
        localId: ++this.nextLocalId,
        file,
      });
    }
  }
}
~~~

Ví dụ giả định ứng dụng cấu hình `provideHttpClient()` và API `POST /api/uploads` chấp nhận `multipart/form-data` với trường `file`. Không tự đặt header `Content-Type` cho `FormData` vì trình duyệt cần tạo `boundary` phù hợp. `localId` giúp phân biệt **hai lần tải hai tệp có cùng tên** trong một phiên, tránh ghi đè trạng thái UI.

Ở pipeline này:

1. Mỗi tệp được phát thành một `UploadRequest` riêng qua `Subject`.
2. `mergeMap(..., 2)` xử lý tối đa **hai** request đồng thời; request thứ ba chờ slot.
3. Inner HTTP có `reportProgress: true` và `observe: 'events'` để nhận event tiến độ cùng HTTP response cuối.
4. `filter` chỉ lấy upload progress và response; `map` chuyển chúng thành `UploadUpdate` có kiểu.
5. `catchError` nằm **bên trong inner**, nên một tệp lỗi không làm chết toàn bộ luồng xử lý các tệp còn lại.
6. `scan` tích lũy trạng thái **mới nhất của từng `localId`**; `toSignal` cung cấp state hiện tại cho giao diện.

**Giới hạn quan trọng:**

- Không phải mọi cấu hình/backend HTTP đều phát upload progress. Chẳng hạn, backend `fetch` của Angular không hỗ trợ báo tiến độ upload theo cùng cách với backend XHR. Khi không có `total`, mã hiển thị phần trăm là `null` và nên dùng chỉ báo tiến độ không xác định.
- `startWith` ở inner chỉ phát `uploading` **khi request được `mergeMap` đăng ký**, tức khi có slot. Tệp đang chờ trong hàng nội bộ chưa có dòng trạng thái trong `updates` của ví dụ này. Nếu cần hiển thị “đang chờ”, hãy có state queue ở lúc chọn tệp, độc lập với inner.
- `toSignal` dọn subscription khi component bị hủy, làm hủy những HTTP request còn chạy phía client; server có thể đã nhận một phần hoặc toàn bộ nội dung. Upload có khôi phục cần hợp đồng riêng (upload session, chunk, resume, retry, trạng thái lưu bền).
- Upload song song **không được bảo đảm hoàn tất theo thứ tự chọn tệp**. Nếu server yêu cầu thứ tự, cân nhắc `concatMap` hoặc quy trình upload theo batch có thứ tự.

### Dùng `exhaustMap` cho upload một tệp khi nào?

Nếu màn hình chỉ có **một nút “Bắt đầu tải tệp”** và chính sách là **đang tải thì không nhận lần bấm mới**, `exhaustMap` phù hợp. Nếu người dùng chọn **nhiều tệp độc lập và mọi tệp đều được chấp nhận**, `exhaustMap` ở nguồn tệp sẽ **làm mất những tệp sau** trong lúc đang tải — không phù hợp.

Cùng là upload nhưng quyết định có thể khác tùy hợp đồng: **mỗi tệp là một công việc riêng**, hay **mỗi click bắt đầu một phiên upload**.

## 7. Bảng quyết định theo tình huống nghiệp vụ

| Tình huống | Quy tắc khi event mới đến | Operator gợi ý | Cần chú ý |
| --- | --- | --- | --- |
| Gợi ý tìm kiếm, lọc danh sách từ server | Chỉ kết quả truy vấn mới nhất có giá trị | `switchMap` | Debounce, tránh race ở UI |
| Tạo ticket khi bấm Gửi | Đang gửi thì từ chối bấm lặp | `exhaustMap` | Nút disabled, idempotency phía API |
| Lưu các lệnh chỉnh sửa đã chấp nhận theo thứ tự | Từng lệnh phải được xử lý lần lượt | `concatMap` | Hàng chờ, lỗi, revision ở backend |
| Upload nhiều tệp độc lập | Mọi tệp được nhận, song song tối đa N | `mergeMap(upload, N)` | Tài nguyên mạng, UI theo từng tệp |
| Tải bản xem trước khi người dùng chọn ảnh mới | Bản xem trước cũ không còn cần | `switchMap` | Hủy tác vụ cũ, chỉ hiện bản mới |
| Gửi email hàng loạt theo thứ tự bắt buộc | Từng lệnh theo thứ tự | `concatMap` | Retry an toàn, queue bền nếu cần |
| Lấy nhiều API độc lập cùng lúc | Không cần thứ tự | `mergeMap` hoặc `forkJoin` tùy kết quả mong muốn | `forkJoin` cần nguồn hữu hạn hoàn tất |
| Một lần thanh toán đang xử lý | Bỏ lần bấm khi đang bận | `exhaustMap` phía UI, cộng bảo vệ server | Không thay thế xác nhận giao dịch |

Một câu hỏi ngắn giúp quyết định: **“Khi tác vụ A chưa hoàn tất, tác vụ B tới thì B phải thay A, bị bỏ, xếp sau hay chạy đồng thời?”** Câu trả lời tương ứng với `switchMap`, `exhaustMap`, `concatMap` hoặc `mergeMap`.

## 8. Kết hợp operator với Signals và NgRx Effects

### 8.1. Signals giữ state, RxJS điều phối thời gian

Angular Signals phù hợp để đọc **trạng thái hiện tại** và suy diễn với `computed`. RxJS phù hợp để điều phối **các lần phát và công việc bất đồng bộ**. Một component có thể:

~~~text
FormControl.valueChanges / click / file input
                   |
                   v
         RxJS higher-order operator
                   |
                   v
          HTTP / async operation
                   |
                   v
          toSignal(state stream)
                   |
                   v
           Template Angular
~~~

`toSignal` **đăng ký ngay khi được tạo**, không đợi template đọc giá trị. Vì thế, các `Subject` phát event trước khi `toSignal` được thiết lập sẽ không tự được phát lại. Với nguồn state cần giá trị khởi tạo, dùng `initialValue` hoặc cơ chế seed state phù hợp.

Không nên dùng `effect` chỉ để gọi API ở mỗi lần thay Signal khi bài toán cần một chuỗi event rõ ràng, kiểm soát hủy/queue và xử lý lỗi. Nếu cần biến Signal thành Observable, `toObservable` có thể dùng nhưng phát theo sự ổn định của Signal: nhiều lần `set` liên tiếp có thể chỉ tạo một emission. Nó thích hợp với **thay đổi state**, không mặc định phù hợp với **mỗi command nghiệp vụ phải được xử lý**.

### 8.2. NgRx Effects cũng cần chọn operator theo nghiệp vụ

NgRx Effects nhận action và tạo action kết quả sau công việc bất đồng bộ. Các toán tử flatten **không đổi ngữ nghĩa khi dùng trong effect**:

~~~ts
import { createEffect, Actions, ofType } from '@ngrx/effects';
import { Injectable, inject } from '@angular/core';
import { catchError, map, of, switchMap } from 'rxjs';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CatalogActions.searchRequested),
      switchMap(({ query }) =>
        this.api.search(query).pipe(
          map(items => CatalogActions.searchSucceeded({ items })),
          catchError(() => of(
            CatalogActions.searchFailed({
              message: 'Tìm kiếm thất bại',
            }),
          )),
        ),
      ),
    ),
  );
}
~~~

Giả định `CatalogActions` và `CatalogApi` đã được khai báo; đây là đoạn rút gọn để thấy vị trí `switchMap` trong effect. Với action **lưu tuần tự**, chọn `concatMap`; với action **gửi không cho phép bấm lặp trong lúc bận**, chọn `exhaustMap`; với các tác vụ độc lập, cân nhắc `mergeMap` và giới hạn concurrency.

**Reducer** chỉ xử lý state theo action, không gọi HTTP. **Selector** đọc state; **effect** đặt tác động phụ ở ranh giới có thể kiểm thử. Khi action cần giữ snapshot giá trị tại lúc người dùng xác nhận, đưa snapshot vào payload action; đừng đọc lại state tùy ý sau khi thao tác đã xảy ra.

## 9. Lỗi, retry, unsubscribe và khả năng bảo đảm nghiệp vụ

### 9.1. Đặt `catchError` ở đâu?

~~~ts
// Lỗi trong một request được chuyển thành một kết quả;
// outer stream vẫn tiếp tục nhận event sau đó.
commands$.pipe(
  concatMap(command =>
    api.save(command).pipe(
      map(result => ({ kind: 'ok' as const, result })),
      catchError(() => of({ kind: 'error' as const })),
    ),
  ),
);
~~~

Ngược lại, nếu đặt `catchError` **chỉ ở ngoài `concatMap`** rồi trả về một Observable hoàn tất (ví dụ `of(...)`), luồng outer ban đầu đã bị lỗi và **pipeline nhận command có thể kết thúc**. Sau đó các event mới không được xử lý. Một hệ thống cần sống lâu nên có chính sách **lỗi của từng tác vụ** và **lỗi của cả stream** tách biệt.

### 9.2. `retry` có thể khởi chạy lại side effect

`retry` thực hiện đăng ký lại nguồn khi nguồn lỗi. Với HTTP `POST`/`PUT`, đăng ký lại có thể phát **request mới**, có nguy cơ thao tác lặp nếu request đầu đã được server xử lý nhưng response bị mất.

Nếu không được phép tạo trùng tài nguyên/giao dịch, hãy dùng **operation ID/idempotency key** và xác nhận phía server. Với lưu bản thảo, có thể dùng `revision` hoặc `If-Match/ETag`. Operator RxJS không thay thế thiết kế tính nhất quán dữ liệu.

### 9.3. Hủy khi component bị phá hủy

Các subscription vào nguồn dài hạn cần ràng buộc vòng đời:

~~~ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

startListening(): void {
  this.actions$.pipe(
    // map/exhaustMap/concatMap/mergeMap ở đây tùy nghiệp vụ
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(result => this.handleResult(result));
}
~~~

Đoạn này chỉ minh họa các thành viên trong một component/service đã có `actions$` và `handleResult`. Nếu `startListening()` bị gọi nhiều lần, mỗi lần tạo subscription mới dù cùng `DestroyRef`, nên cần chỉ đăng ký một lần hoặc quản lý đăng ký trước.

Khi component destroy, pipeline có thể bị hủy **kể cả các task đang chạy hoặc đang chờ trong `concatMap`**. Nếu cần công việc sống qua việc đóng UI, hãy chuyển quyền sở hữu sang service/quy trình có vòng đời phù hợp; nếu cần bảo đảm qua reload, dùng hàng đợi bền và phía server xác nhận.

## 10. Kiểm thử để khẳng định chọn đúng operator

Không chỉ assert “HTTP đã được gọi”; hãy kiểm tra **event bị bỏ hay không**, **thứ tự subscribe**, **kết quả nào được nhận** và **khi nào subscription kết thúc**.

### 10.1. `switchMap`: bỏ response cũ đến muộn

~~~ts
import { Subject, switchMap } from 'rxjs';

const query$ = new Subject<'first' | 'second'>();
const firstResponse = new Subject<string>();
const secondResponse = new Subject<string>();
const received: string[] = [];

const subscription = query$.pipe(
  switchMap(query =>
    query === 'first' ? firstResponse : secondResponse,
  ),
).subscribe(value => received.push(value));

query$.next('first');
query$.next('second');
firstResponse.next('kết quả lỗi thời');
secondResponse.next('kết quả mới');

expect(received).toEqual(['kết quả mới']);
subscription.unsubscribe();
~~~

Vì `switchMap` đã unsubscribe `firstResponse`, emission đến muộn không được đưa vào `received`.

### 10.2. `exhaustMap`: bỏ submit thứ hai khi công việc đầu chưa xong

~~~ts
import { exhaustMap, Subject } from 'rxjs';

const clicks = new Subject<number>();
const pending = new Subject<string>();
const accepted: number[] = [];
const results: string[] = [];

const subscription = clicks.pipe(
  exhaustMap(id => {
    accepted.push(id);
    return pending;
  }),
).subscribe(value => results.push(value));

clicks.next(1); // Chấp nhận, inner đang hoạt động.
clicks.next(2); // Bị bỏ qua.
expect(accepted).toEqual([1]);

pending.next('done-1');
pending.complete();

clicks.next(3); // Chấp nhận inner đã complete; ví dụ này
                // dùng cùng Subject đã complete nên hoàn tất ngay.

expect(accepted).toEqual([1, 3]);
expect(results).toEqual(['done-1']);
subscription.unsubscribe();
~~~

Ở bài test này, `pending` là Subject đã complete sau lần đầu; lần click #3 vẫn được `exhaustMap` **chấp nhận** nhưng inner hoàn tất ngay vì dùng lại Subject cũ. Trong ứng dụng thực tế, callback thường tạo **HTTP Observable mới cho mỗi lần được chấp nhận**. Có thể viết test nâng cao với factory tạo Subject mới để assert kết quả riêng của lần #3.

### 10.3. `concatMap`: task thứ hai chờ task thứ nhất kết thúc

~~~ts
import { concatMap, of, Subject } from 'rxjs';

const commands = new Subject<number>();
const firstTask = new Subject<string>();
const started: number[] = [];
const received: string[] = [];

const subscription = commands.pipe(
  concatMap(id => {
    started.push(id);
    return id === 1 ? firstTask : of('saved-' + id);
  }),
).subscribe(value => received.push(value));

commands.next(1);
commands.next(2);

expect(started).toEqual([1]); // #2 chưa được subscribe.

firstTask.next('saved-1');
firstTask.complete();

expect(started).toEqual([1, 2]);
expect(received).toEqual(['saved-1', 'saved-2']);
subscription.unsubscribe();
~~~

Kết quả chứng minh `concatMap` đã đợi inner #1 complete trước khi bắt đầu inner #2.

### 10.4. `mergeMap` với concurrency = 2

~~~ts
import { mergeMap, Subject } from 'rxjs';

const tasks = new Subject<number>();
const pending: Record<number, Subject<string>> = {
  1: new Subject<string>(),
  2: new Subject<string>(),
  3: new Subject<string>(),
};
const started: number[] = [];

const subscription = tasks.pipe(
  mergeMap(id => {
    started.push(id);
    return pending[id];
  }, 2),
).subscribe();

tasks.next(1);
tasks.next(2);
tasks.next(3);

expect(started).toEqual([1, 2]);

pending[1].complete(); // Giải phóng một slot.
expect(started).toEqual([1, 2, 3]);

subscription.unsubscribe();
~~~

Để kiểm thử upload trong Angular, bổ sung ca HTTP trả progress, response thành công, một tệp lỗi không ảnh hưởng tệp khác, và component bị hủy khi đang upload. Với `HttpTestingController` có thể kiểm soát request/response; với trật tự emission và concurrency, có thể dùng **RxJS TestScheduler** để xác minh lịch phát theo thời gian.

### Các assertion quan trọng trong sản phẩm

| Nghiệp vụ | Tình huống lỗi cần mô phỏng | Kỳ vọng |
| --- | --- | --- |
| Tìm kiếm | Query mới đến khi response cũ chưa xong | Chỉ kết quả mới được hiển thị |
| Submit | Nhấn hai lần khi HTTP đầu đang chạy | Một request được nhận trong giai đoạn bận |
| Lưu tuần tự | Command thứ hai đến khi request đầu chưa xong | Request #2 bắt đầu sau #1 |
| Upload song song | Ba tệp, concurrency = 2 | Ban đầu tối đa hai upload hoạt động |
| Lỗi HTTP | Request thứ nhất lỗi, sau đó có event mới | Pipeline vẫn hoạt động theo chính sách |
| Hủy component | Có inner đang hoạt động và event đang xếp hàng | Subscription của component được dọn; không giả định command chờ sẽ được hoàn tất |

## 11. Bài tập tự luyện

**Bài 1 — Tìm kiếm.** Người dùng gõ `an` rồi `angular`, HTTP cho `angular` hoàn tất trước `an`. Chọn operator để chỉ hiển thị kết quả mới nhất. Giải thích vì sao `mergeMap` có thể gây lỗi và vai trò của `debounceTime`.

**Bài 2 — Submit.** Một form bị nhấn Gửi ba lần khi request đầu chưa hoàn tất. Yêu cầu chỉ chấp nhận **một request trong lúc bận**, không xếp hàng. Chọn operator và nêu giới hạn chống gửi trùng của nó.

**Bài 3 — Lưu dữ liệu.** Một editor phát ba bản snapshot đã chấp nhận lưu: revision 10, 11, 12. Server trả response không theo thứ tự nếu gửi đồng thời. Chọn operator phù hợp để gửi tuần tự, và nêu thêm cơ chế nào cần ở server khi có hai thiết bị chỉnh cùng tài liệu.

**Bài 4 — Upload.** Người dùng chọn năm tệp độc lập; yêu cầu tối đa hai request upload cùng lúc, không quan trọng thứ tự hoàn tất. Chọn operator và giải thích điều gì xảy ra với tệp #3 khi hai slot đều bận.

**Bài 5 — Lỗi và vòng đời.** Trong một pipeline `concatMap`, request đầu lỗi. `catchError` ở ngoài pipeline trả `of([])`. Sau đó người dùng gửi thêm event, nhưng không có kết quả. Hãy giải thích vì sao và sửa vị trí `catchError`. Điều gì xảy ra với các task đang chờ nếu component bị hủy?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Dùng `switchMap`; `mergeMap` cho phép hai HTTP đồng thời, nên response cũ có thể về muộn và ghi đè UI. `debounceTime` giảm request khi gõ liên tục, nhưng không tự xử lý race giữa request.
2. Dùng `exhaustMap`. Nó bỏ click đến khi inner hoàn tất; vẫn cần disable button và idempotency ở backend để chống trùng giữa các phiên hoặc sau khi request đã xong.
3. Dùng `concatMap` cho thứ tự trong cùng pipeline. Server cần revision/ETag hoặc optimistic concurrency control để tránh ghi đè giữa các client.
4. Dùng `mergeMap(uploadFile, 2)`. Tệp #3 chờ trong hàng nội bộ cho đến khi một trong hai upload đầu kết thúc.
5. Lỗi thoát khỏi inner làm outer bị kết thúc; bắt lỗi **bên trong `concatMap`** để xử lý từng request và tiếp tục stream. Khi component unsubscribe, hàng đợi trong bộ nhớ không tự tiếp tục; công việc cần bảo đảm phải thuộc quy trình có vòng đời/lưu bền riêng.

</details>

## Ghi nhớ

- **`switchMap`:** thay inner cũ bằng inner mới — phù hợp tìm kiếm và dữ liệu chỉ cần phiên bản mới nhất.
- **`exhaustMap`:** bỏ emission mới khi đang bận — phù hợp một số loại submit chống thao tác lặp.
- **`concatMap`:** xếp hàng inner và xử lý lần lượt — phù hợp các yêu cầu lưu đã chấp nhận cần giữ thứ tự.
- **`mergeMap`:** chạy inner song song, có thể giới hạn concurrency — phù hợp nhiều tệp hoặc tác vụ độc lập.
- **`catchError` trong inner** giúp một công việc lỗi không làm chết cả luồng nhận event; **`toSignal`/`takeUntilDestroyed`** giúp quản lý subscription theo vòng đời.
- **Hủy ở client không hoàn tác ở server**; xử lý đúng giao dịch còn đòi hỏi revision, idempotency, xác nhận và đôi khi hàng đợi bền vững.

Khi lựa chọn operator, hãy xuất phát từ **cam kết của nghiệp vụ đối với các event đã được chấp nhận**. Từ đó mới quyết định công việc nào có thể thay thế, bỏ qua, xếp hàng hay xử lý song song, rồi viết kiểm thử chứng minh chính sách đó được thực hiện.
