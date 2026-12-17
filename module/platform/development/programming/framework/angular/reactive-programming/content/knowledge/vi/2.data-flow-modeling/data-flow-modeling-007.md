# Phân biệt event cần xử lý mọi lần với state chỉ cần giá trị mới nhất

Trong Angular, **event** (một việc đã xảy ra) và **state** (trạng thái đang có) thường đi cùng nhau nhưng mang hai ý nghĩa khác nhau. Một lượt nhấn nút “Ghi nhận quét” cần được xử lý mỗi lần; ngược lại, giao diện hiển thị “mã sản phẩm vừa quét” có thể chỉ cần giá trị mới nhất. Nếu dùng nhầm trạng thái để biểu diễn từng lần xảy ra sự kiện, ứng dụng có thể bỏ sót thao tác. Nếu xử lý mọi thay đổi trạng thái như một nghiệp vụ độc lập, ứng dụng có thể gọi API thừa hoặc ghi dữ liệu trùng.

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, phân biệt hai loại dữ liệu này là bước quan trọng trước khi thiết kế luồng với **Angular Signals**, **RxJS** hoặc **NgRx**: xác định điều gì phải được xử lý đầy đủ, điều gì có thể thay thế bằng giá trị gần nhất, và cơ chế đăng ký/hủy nào phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **sự kiện có danh tính theo lần xảy ra** với **ảnh chụp trạng thái tại một thời điểm**, ngay cả khi cả hai có cùng payload.
- Chỉ ra trường hợp được phép gộp/bỏ qua cập nhật cũ và trường hợp phải tiếp nhận mọi sự kiện được chấp nhận.
- Chuyển event thành state suy diễn bằng RxJS **Subject**, **scan** và Angular **toSignal**, đồng thời hiểu giới hạn vòng đời của chúng.
- Chọn **switchMap**, **concatMap**, **mergeMap**, **exhaustMap** và các toán tử lọc theo ngữ nghĩa nghiệp vụ.
- Mô tả vai trò của action, reducer, selector và effect trong NgRx; kiểm thử chuỗi sự kiện và chuyển trạng thái.

## 1. Event và state trả lời hai câu hỏi khác nhau

**Event** mô tả **điều đã xảy ra** ở một thời điểm cụ thể: người dùng nhấn “Gửi”, máy quét đọc một mã, hệ thống nhận thông báo mới, đơn hàng được xác nhận. Mỗi lần xảy ra có thể có ý nghĩa riêng, dù nội dung giống hệt lần trước.

**State** mô tả **hệ thống hiện đang như thế nào**: mã quét gần nhất là gì, tổng số lượt quét là bao nhiêu, truy vấn đang nhập là gì, danh sách tìm kiếm đang hiển thị ra sao. Người tiêu thụ state thường cần ảnh chụp hiện tại để hiển thị hoặc tính toán; họ không nhất thiết phải thấy từng trạng thái trung gian.

| Tiêu chí | Event: xử lý theo lần xuất hiện | State: đọc giá trị hiện tại |
| --- | --- | --- |
| Câu hỏi | “Điều gì vừa xảy ra?” | “Bây giờ dữ liệu là gì?” |
| Ý nghĩa của hai giá trị giống nhau | Có thể là **hai sự kiện khác nhau** | Có thể không có thay đổi đáng quan sát |
| Thông tin quan trọng | Lần xảy ra, thứ tự, payload, danh tính/timestamp nếu cần | Giá trị và tính nhất quán tại thời điểm đọc |
| Người tiêu thụ mới | Có thể **không biết** các event đã qua nếu không có lịch sử/replay | Có thể nhận/đọc trạng thái mới nhất |
| Mất một bản cập nhật trung gian | Có thể làm mất thao tác nghiệp vụ | Có thể chấp nhận được nếu chỉ cần ảnh chụp mới nhất |
| Ví dụ | Quét mã, ghi giao dịch, yêu cầu lưu, phát thông báo | Mã quét gần nhất, số dư đang hiển thị, từ khóa đang nhập |

Phân biệt này không dựa vào việc dữ liệu là chuỗi, số, object hay Observable. Cùng một chuỗi <code>"A"</code> có thể là **payload của hai lượt quét riêng biệt** hoặc là **giá trị hiện tại của mã quét cuối cùng**.

### Ví dụ: quét mã A hai lần rồi quét B

Giả sử hệ thống ghi nhận ba lượt quét hợp lệ theo đúng thứ tự:

| Thời điểm | Event nhận được | Tổng lượt quét sau khi xử lý | State “mã gần nhất” |
| --- | --- | ---: | --- |
| 10:00:00 | Quét <code>A</code> | 1 | <code>A</code> |
| 10:00:01 | Quét <code>A</code> | 2 | <code>A</code> |
| 10:00:02 | Quét <code>B</code> | 3 | <code>B</code> |

Nếu chỉ đọc state “mã gần nhất”, ta không thể suy ra rằng <code>A</code> đã được quét hai lần. Nhưng nếu *giảm* toàn bộ event thành state đếm tích lũy, cả ba lượt quét vẫn được tính:

~~~text
Nguồn event:          --A------A------B-------->
                        │      │      │
                        ▼      ▼      ▼
Reducer/scan:          +1     +1     +1
                        │      │      │
State tổng lượt:        1      2      3
State mã gần nhất:      A      A      B
Hiển thị ở cuối:        total = 3, latest = B
~~~

**Điểm mấu chốt:** “Chỉ cần state mới nhất” không có nghĩa là “được phép bỏ mọi event trước đó”. Có thể phải xử lý **tất cả event** để xây dựng **một state mới nhất chính xác**. Điều được phép bỏ qua là một số *ảnh chụp giao diện trung gian*, không phải các nghiệp vụ làm thay đổi kết quả.

## 2. Hai sai lầm đối xứng thường gặp

### 2.1. Biến event thành một Signal chứa payload cuối cùng

Đoạn sau cố dùng một Signal để thông báo “mỗi lần quét phải ghi nhật ký”:

~~~ts
import { effect, signal } from '@angular/core';

readonly lastScannedCode = signal<string | null>(null);

constructor() {
  effect(() => {
    const code = this.lastScannedCode();
    if (code !== null) {
      this.writeAuditLog(code);
    }
  });
}

onScan(code: string): void {
  this.lastScannedCode.set(code);
}
~~~

Đây là **thiết kế sai** cho yêu cầu “mỗi lượt quét đều phải ghi log”:

- Theo mặc định, Signal dùng so sánh tương đương kiểu <code>Object.is</code>. Khi đang là <code>"A"</code> mà lại <code>set("A")</code>, nó không coi là một thay đổi state mới.
- Angular **effect** được lên lịch chạy theo cơ chế phản ứng và có thể quan sát trạng thái sau khi nhiều lần ghi đã ổn định; không nên suy ra rằng effect sẽ chạy đúng một lần cho từng lời gọi <code>set()</code>.
- Nếu người dùng quét hai lần cùng mã, nhật ký có thể chỉ có một lượt. Hành vi cập nhật state không phải là cam kết chuyển phát từng event.

Signal vẫn rất phù hợp để lưu **mã quét gần nhất**. Sai lầm ở đây là đặt một nghiệp vụ cần nhận **mọi lần quét** phía sau việc **state có thay đổi hay không**.

### 2.2. Xử lý mọi giá trị state như một yêu cầu HTTP độc lập

Giả sử ô tìm kiếm phát ra các giá trị <code>a</code>, <code>an</code>, <code>ang</code>, <code>angular</code>. Nếu cứ thay đổi là khởi tạo một HTTP request riêng rồi nhận mọi kết quả, yêu cầu cho <code>an</code> có thể trả về muộn và ghi đè kết quả của <code>angular</code>.

Với màn hình này, ý định nghiệp vụ thường là **hiển thị kết quả tương ứng truy vấn hiện tại**; kết quả của truy vấn cũ đã hết giá trị. Các phép biến đổi như <code>debounceTime</code>, <code>distinctUntilChanged</code> và <code>switchMap</code> có ích vì **được phép bỏ qua công việc lỗi thời**.

Ngược lại, đem chính các phép lọc ấy áp dụng cho luồng quét mã, yêu cầu lưu hoặc nhật ký nghiệp vụ có thể làm mất những lần xảy ra hợp lệ.

## 3. Mô hình đúng: tiếp nhận event, tích lũy thành state, rồi hiển thị

Với ví dụ quét mã, có thể dùng **RxJS Subject** làm nguồn event, **scan** làm phép cập nhật state và **Angular toSignal** cung cấp ảnh chụp state cho template:

~~~ts
import { Component } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { scan, Subject } from 'rxjs';

interface ScanState {
  total: number;
  latest: string | null;
  counts: Record<string, number>;
}

const initialState: ScanState = {
  total: 0,
  latest: null,
  counts: {},
};

@Component({
  selector: 'app-scan-counter',
  standalone: true,
  template: `
    <label for="barcode">Mã sản phẩm</label>
    <input id="barcode" #barcode />

    <button (click)="record(barcode.value); barcode.value = ''">
      Ghi nhận lượt quét
    </button>

    <p>Tổng lượt quét: {{ state().total }}</p>
    <p>Mã gần nhất: {{ state().latest ?? 'Chưa có' }}</p>
    <p>Số lượt mã A: {{ state().counts['A'] ?? 0 }}</p>
  `,
})
export class ScanCounterComponent {
  private readonly scanEvents = new Subject<string>();

  readonly state = toSignal(
    this.scanEvents.pipe(
      scan(
        (current: ScanState, code: string): ScanState => ({
          total: current.total + 1,
          latest: code,
          counts: {
            ...current.counts,
            [code]: (current.counts[code] ?? 0) + 1,
          },
        }),
        initialState,
      ),
    ),
    { initialValue: initialState },
  );

  record(rawCode: string): void {
    const code = rawCode.trim();
    if (code.length === 0) return;

    this.scanEvents.next(code);
  }
}
~~~

Ví dụ này hoạt động theo bốn bước:

1. Mỗi lần nhấn nút hợp lệ gọi **next(code)**: nguồn event phát một lần, kể cả mã trùng.
2. Toán tử **scan** chạy một phép tích lũy cho **mỗi event mà nó nhận được**. Với hai event <code>A</code>, <code>A</code>, giá trị <code>total</code> tăng từ 0 lên 1 rồi 2.
3. **toSignal** đăng ký nhận kết quả và giữ **ScanState mới nhất** để template đọc qua <code>state()</code>.
4. Angular có thể gộp những lần cập nhật giao diện rất sát nhau; điều đó không làm phép tích lũy <code>scan</code> mất hai event đã nhận.

Trong ví dụ này, thành phần tạo **toSignal** ở ngữ cảnh component nên việc đăng ký được thiết lập ngay khi component khởi tạo và được dọn khi component bị hủy. **Subject không lưu lịch sử**: event phát ra trước khi có subscriber sẽ bị mất. Vì vậy đây là mô hình phù hợp để học cách xử lý event trong một component đang hoạt động, **không phải kho sự kiện bền vững**.

Hàm tích lũy cũng cố ý tạo object mới, không sửa trực tiếp <code>current</code> hoặc <code>counts</code>. Điều này giúp chuyển trạng thái dễ dự đoán và dễ kiểm thử.

### Event và state có thể cùng tồn tại

~~~mermaid
flowchart LR
  A[Nhấn ghi nhận quét] --> B[Event: scanEvents]
  B --> C[scan: tích lũy từng lượt]
  C --> D[State: total, latest, counts]
  D --> E[toSignal]
  E --> F[Angular template]
  B --> G[Xử lý nghiệp vụ nếu cần]
~~~

Một lần nhấn nút là **event**. Tổng lượt và mã gần nhất là **state**. Luồng event có thể có nhiều người tiêu thụ với trách nhiệm khác nhau, nhưng cần tránh đăng ký trùng khiến cùng một tác động phụ chạy nhiều lần.

## 4. Trường hợp chỉ cần kết quả mới nhất: tìm kiếm sản phẩm

Đối với ô tìm kiếm, đầu vào của người dùng mô tả **trạng thái truy vấn muốn xem**. Khi người dùng đổi từ <code>ang</code> thành <code>angular</code>, yêu cầu trước thường không còn cần thiết.

~~~ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  switchMap,
} from 'rxjs';

interface Product {
  id: number;
  name: string;
}

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input
      [formControl]="queryControl"
      aria-label="Tìm sản phẩm"
    />
    <p>Đang hiển thị {{ products().length }} sản phẩm</p>
    <ul>
      @for (product of products(); track product.id) {
        <li>{{ product.name }}</li>
      }
    </ul>
  `,
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', {
    nonNullable: true,
  });

  readonly products = toSignal(
    this.queryControl.valueChanges.pipe(
      map(query => query.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      switchMap(query =>
        query.length === 0
          ? of([] as Product[])
          : this.http.get<Product[]>('/api/products', {
              params: { q: query },
            }).pipe(
              catchError(() => of([] as Product[])),
            ),
      ),
    ),
    { initialValue: [] as Product[] },
  );
}
~~~

Đoạn mã giả định ứng dụng đã cấu hình <code>provideHttpClient()</code> và API trả <code>Product[]</code>. Để ngắn gọn, lỗi HTTP đang dẫn đến danh sách rỗng; sản phẩm thực tế nên có state <code>loading</code>, <code>success</code>, <code>empty</code>, <code>error</code> riêng.

- **debounceTime(250)** bỏ các lần nhập quá sát nhau nếu không có khoảng lặng đủ dài.
- **distinctUntilChanged()** tránh làm lại cùng một truy vấn đã chuẩn hóa.
- **switchMap** hủy đăng ký Observable request cũ khi truy vấn mới đi đến toán tử; với Angular <code>HttpClient</code>, việc hủy đăng ký thường hủy yêu cầu ở client. Yêu cầu đã tới máy chủ vẫn có thể được máy chủ xử lý.
- **toSignal** lưu kết quả mới nhất để template hiển thị; không cần hiển thị từng ảnh chụp danh sách trung gian.

**Lưu ý về thời gian:** Do <code>debounceTime</code> đứng trước <code>switchMap</code>, yêu cầu cũ chỉ được hủy khi truy vấn mới **qua được thời gian debounce**. Trong khoảng chờ, phản hồi cũ vẫn có thể được hiển thị tạm thời. Nếu UX yêu cầu xóa kết quả cũ ngay khi người dùng bắt đầu nhập, cần mô hình thêm trạng thái “đang nhập/chờ” hoặc điều chỉnh điểm hủy.

Ở tình huống này, *bỏ công việc cũ* là quyết định nghiệp vụ hợp lý. Nhưng nếu nút **“Tải lại kết quả”** phải tạo một request dù truy vấn không đổi, đó là một **event làm mới riêng**; không thể dựa vào việc state chuỗi truy vấn đổi giá trị mới kích hoạt nó.

## 5. Nếu bắt buộc xử lý mỗi event bất đồng bộ

Một event có thể mở đầu công việc tốn thời gian: ghi log quét mã, lưu một thay đổi hoặc gọi API. Khi yêu cầu là **mỗi event được chấp nhận phải có một lượt xử lý**, hãy chọn chiến lược điều phối có chủ đích.

| Cơ chế RxJS | Khi nguồn phát event mới mà công việc cũ chưa xong | Phù hợp khi |
| --- | --- | --- |
| **concatMap** | Xếp công việc mới vào hàng và xử lý lần lượt | Cần tiếp nhận từng event và giữ thứ tự xử lý |
| **mergeMap** | Cho phép công việc chạy đồng thời; thứ tự hoàn tất có thể khác thứ tự phát | Các event độc lập, được phép song song |
| **switchMap** | Hủy đăng ký công việc cũ, chuyển sang công việc mới | Chỉ kết quả mới nhất còn giá trị |
| **exhaustMap** | Bỏ qua event mới cho tới khi công việc hiện tại kết thúc | Chủ ý không nhận thêm yêu cầu khi đang bận |

Chẳng hạn, dùng **concatMap** để gửi tuần tự từng lượt quét đến API:

~~~ts
import { DestroyRef, inject, Injectable, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { catchError, concatMap, EMPTY, Subject } from 'rxjs';

interface ScanRequest {
  code: string;
  observedAt: number;
}

@Injectable({ providedIn: 'root' })
export class ScanAuditService {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly requests = new Subject<ScanRequest>();

  readonly failedRequests = signal<ScanRequest[]>([]);

  constructor() {
    this.requests.pipe(
      concatMap(request =>
        this.http.post<void>('/api/scan-logs', request).pipe(
          catchError(() => {
            this.failedRequests.update(items => [...items, request]);
            return EMPTY;
          }),
        ),
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe();
  }

  recordScan(code: string): void {
    const normalized = code.trim();
    if (normalized.length === 0) return;

    this.requests.next({
      code: normalized,
      observedAt: Date.now(),
    });
  }
}
~~~

Ở ví dụ này, dịch vụ phải được **inject/khởi tạo** trước khi nhận event; subscription trong constructor lắng nghe từ lúc đó. Hai lời gọi <code>recordScan("A")</code> tạo **hai ScanRequest riêng**, mỗi yêu cầu có thời điểm ghi nhận của chính nó. Chúng được xếp hàng; mỗi request HTTP được thực hiện khi tới lượt. Nếu request lỗi, **catchError đặt bên trong concatMap** ghi nhận lỗi và cho phép các event tiếp theo tiếp tục được xử lý.

Giá trị <code>observedAt</code> được chụp **lúc event xảy ra**, tránh trường hợp event nằm trong hàng chờ rồi mã mới được đọc từ state hiện tại khi bắt đầu xử lý. Nếu cần chống gửi trùng trên mạng hoặc thực hiện retry, event nên có thêm **eventId duy nhất** được sinh lúc tiếp nhận và máy chủ cần hỗ trợ **idempotency** theo ID đó.

**Giới hạn bảo đảm:** <code>concatMap</code> giúp xử lý từng event **đã vào luồng trong lúc subscription hoạt động**. Nó không tự bảo đảm lưu thành công khi mạng lỗi, ứng dụng tắt, service bị hủy hoặc hàng chờ chưa xử lý xong. Ví dụ trên ghi yêu cầu thất bại vào Signal <code>failedRequests</code> để quan sát, nhưng **chưa retry và chưa lưu bền vững**. Với yêu cầu không được thất lạc, cần cơ chế lưu hàng đợi, xác nhận, retry, idempotency và có thể là giao dịch phía máy chủ.

Cũng cần giới hạn tốc độ/hàng chờ nếu nguồn phát nhanh hơn khả năng xử lý: <code>concatMap</code> có thể tích hàng chờ lớn; <code>mergeMap</code> có thể đẩy quá nhiều yêu cầu đồng thời nếu không giới hạn concurrency.

### Khi nào được phép bỏ event?

Một số event là **yêu cầu thử thực hiện hành động**, và nghiệp vụ cố ý chỉ chấp nhận một yêu cầu khi đang bận. Ví dụ, nút thanh toán có thể vô hiệu hóa trong khi đơn đang gửi, hoặc dùng <code>exhaustMap</code> để bỏ lần nhấn lặp trong lúc yêu cầu trước đang chạy.

Khi đó, phát biểu đúng là **“mỗi yêu cầu đã được chấp nhận phải xử lý đúng theo chính sách”**. Không nên tuyên bố “xử lý mọi click” nếu giao diện hoặc toán tử chủ động loại bỏ click. Việc ngăn thanh toán trùng trên máy chủ vẫn cần cơ chế bảo vệ riêng; <code>exhaustMap</code> phía trình duyệt không thay thế idempotency.

## 6. Signal, Subject, BehaviorSubject và NgRx nhìn từ cùng một yêu cầu

| Cơ chế | Cung cấp giá trị gì cho người tiêu thụ? | Điều phải lưu ý |
| --- | --- | --- |
| **signal** | Giá trị state hiện tại qua cú pháp gọi hàm | Việc gán giá trị tương đương theo hàm so sánh mặc định không tạo thay đổi mới; không dùng làm bộ phát event “mỗi lần” |
| **computed** | State suy diễn từ Signal phụ thuộc | Phù hợp với phép tính thuần, không phải nơi làm nghiệp vụ phụ cần chạy cho từng event |
| **Subject** | Các lần phát <code>next</code> tới subscriber đang tồn tại | Không replay lịch sử và không bảo đảm bền vững |
| **BehaviorSubject** | Có giá trị hiện tại; subscriber mới được phát giá trị cuối cùng | <code>next</code> có thể phát cả giá trị trùng nếu không lọc; có “last value” không làm nó thành hệ thống lưu event |
| **ReplaySubject** | Phát lại số/tập giá trị lịch sử theo cấu hình | Replay có thể làm tác động phụ chạy lại nếu không thiết kế; không tự động bảo đảm ghi bền |
| **NgRx action** | Thông điệp về sự việc/ý định để reducer hoặc effect xử lý | Action có payload trùng vẫn là những lần dispatch riêng; luồng action không tự là hàng đợi bền vững |
| **NgRx selector/store** | State hiện tại hoặc state suy diễn từ Store | Phù hợp để đọc ảnh chụp; subscriber có thể chỉ thấy kết quả state đã đổi |

Không nên phân loại đơn giản rằng “Subject luôn là event” hoặc “Observable luôn là state”. **Observable** chỉ là cơ chế biểu diễn luồng; ngữ nghĩa do nguồn và hợp đồng nghiệp vụ quyết định. Một Observable có thể phát từng click, từng trạng thái hiện tại, từng response HTTP, hoặc một kết quả đã tích lũy từ event.

### Mẫu thiết kế trong NgRx

Với NgRx Store, **action** diễn đạt từng lần xảy ra; **reducer** cập nhật trạng thái; **selector** đọc trạng thái đã được tạo từ những lần ấy:

~~~ts
import { createAction, createReducer, on, props } from '@ngrx/store';

export const scanRecorded = createAction(
  '[Scanner] Scan Recorded',
  props<{ code: string }>(),
);

export interface ScannerState {
  total: number;
  latest: string | null;
}

const initialScannerState: ScannerState = {
  total: 0,
  latest: null,
};

export const scannerReducer = createReducer(
  initialScannerState,
  on(scanRecorded, (state, { code }) => ({
    total: state.total + 1,
    latest: code,
  })),
);
~~~

Nếu component dispatch liên tiếp:

~~~ts
store.dispatch(scanRecorded({ code: 'A' }));
store.dispatch(scanRecorded({ code: 'A' }));
store.dispatch(scanRecorded({ code: 'B' }));
~~~

thì reducer nhận ba action và tạo state cuối cùng <code>{ total: 3, latest: 'B' }</code>. Component lấy <code>total</code> và <code>latest</code> từ selector/Store như state; một **NgRx effect** riêng có thể dùng action để gọi API hoặc ghi log. Nếu effect có yêu cầu phải nhận mọi action được chấp nhận, toán tử của effect cũng phải giữ đúng ngữ nghĩa đó; chọn <code>switchMap</code> chỉ vì quen tay có thể làm mất công việc trước.

Ví dụ reducer đang **đếm lượt quét khi được ghi nhận ở client**. Nếu yêu cầu nghiệp vụ là “chỉ đếm khi máy chủ xác nhận lưu thành công”, hãy phát action kết quả khác sau khi API thành công và cập nhật tổng ở action kết quả đó. Xác định rõ thời điểm chuyển từ “đã yêu cầu” sang “đã xác nhận” là một phần của mô hình dữ liệu.

## 7. Kiểm thử: có giữ đủ lần xảy ra không?

Kiểm thử state cuối cùng thôi có thể chưa đủ: một luồng làm mất một event nhưng bị thao tác khác bù trừ cũng có thể tạo kết quả khó phát hiện. Với nguồn **phải xử lý mọi lần**, nên assert cả **số lượng**, **thứ tự** và **kết quả tích lũy**.

### 7.1. Phép tích lũy phải đếm cả giá trị trùng

~~~ts
import { scan, Subject } from 'rxjs';

const events = new Subject<string>();
const accepted: string[] = [];
const totals: number[] = [];

const rawSubscription = events.subscribe(code => {
  accepted.push(code);
});

const totalSubscription = events.pipe(
  scan((total, _code) => total + 1, 0),
).subscribe(total => {
  totals.push(total);
});

events.next('A');
events.next('A');
events.next('B');

expect(accepted).toEqual(['A', 'A', 'B']);
expect(totals).toEqual([1, 2, 3]);

rawSubscription.unsubscribe();
totalSubscription.unsubscribe();
~~~

Tổng cuối là 3 dù state “mã mới nhất” là <code>B</code>. Kiểm thử nên có ít nhất một trường hợp **hai event liên tiếp có payload bằng nhau**; đó là tình huống phân biệt rõ nhất event với state.

### 7.2. Chứng minh việc lọc trùng làm mất ý nghĩa của event

~~~ts
import { distinctUntilChanged, of, toArray } from 'rxjs';

const output: string[] = [];

of('A', 'A', 'B').pipe(
  distinctUntilChanged(),
  toArray(),
).subscribe(values => output.push(...values));

expect(output).toEqual(['A', 'B']);
~~~

Kết quả trên **đúng** nếu mục tiêu là chỉ quan sát *sự thay đổi mã hiện tại*, nhưng **sai** nếu đầu vào là ba lượt quét phải được đếm riêng. Toán tử không “có lỗi”; **hợp đồng dữ liệu** mới quyết định dùng nó có đúng không.

### 7.3. Những ca kiểm thử bổ sung

| Hợp đồng | Tình huống tối thiểu cần kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Mỗi event hợp lệ được tiếp nhận | Gửi cùng payload hai lần | Hai lượt xử lý hoặc tổng tăng hai |
| Công việc giữ thứ tự | Event thứ nhất hoàn tất chậm hơn event thứ hai | Khi dùng <code>concatMap</code>, tác vụ thứ hai bắt đầu sau tác vụ thứ nhất kết thúc |
| Chỉ giữ kết quả mới nhất | Hai truy vấn, response cũ về muộn | Response cũ không ghi đè kết quả mới |
| Xử lý lỗi theo từng event | Request đầu lỗi, request sau thành công | Luồng vẫn nhận và xử lý event tiếp theo |
| Hủy theo vòng đời | Component bị hủy giữa luồng | Subscription dọn đúng; không giả định tác vụ còn được xử lý |
| Ghi nhận bền vững | Mạng mất, retry hoặc khởi động lại | Thực hiện theo chính sách hàng đợi, xác nhận và idempotency của hệ thống |

Với luồng có độ trễ, có thể dùng **RxJS TestScheduler** để kiểm tra trật tự phát theo thời gian, hoặc bộ kiểm thử HTTP của Angular để chủ động hoàn tất/hủy yêu cầu. Với NgRx, reducer kiểm thử qua <code>(state, action) → nextState</code>; effect kiểm thử qua action đầu vào, response giả lập và action đầu ra.

## 8. Cách quyết định trước khi viết code

Hãy trả lời lần lượt:

1. **Hai lần payload giống hệt nhau có phải hai ý định riêng không?** Nếu có, phải giữ danh tính/lượt phát ở ranh giới event. Ví dụ hai lần quét mã giống nhau.
2. **Người dùng/nghiệp vụ có cần từng kết quả trung gian không?** Nếu không, có thể biểu diễn state mới nhất và bỏ công việc lỗi thời. Ví dụ truy vấn gợi ý tìm kiếm.
3. **Nếu một công việc còn chạy mà event mới xuất hiện, quy tắc là gì?** Chờ theo thứ tự (<code>concatMap</code>), chạy song song (<code>mergeMap</code>), thay công việc cũ (<code>switchMap</code>), hay từ chối event mới khi đang bận (<code>exhaustMap</code>)?
4. **Giá trị state được tính từ đâu?** Nếu state là kết quả của mọi event, dùng reducer/<code>scan</code> để tích lũy; nếu là giá trị suy diễn từ state khác, dùng <code>computed</code>/selector.
5. **Ai sở hữu subscription và mức bảo đảm xử lý đến đâu?** Cần dọn vòng đời bằng <code>AsyncPipe</code>, <code>toSignal</code>, <code>takeUntilDestroyed</code> hoặc chính sách subscription phù hợp. Khi bắt buộc không thất lạc, cần cơ chế ngoài bộ nhớ của component.

Bảng quyết định nhanh:

| Tình huống | Bản chất chính | Hướng mô hình hóa |
| --- | --- | --- |
| Quét mã A hai lần | Hai event dù payload trùng | Event stream → reducer → state đếm; giữ cả hai |
| Mã sản phẩm vừa quét | State hiện tại | Signal/selector đọc giá trị cuối |
| Tìm kiếm khi thay từ khóa | Nhu cầu xem state mới nhất | <code>debounceTime</code> + <code>distinctUntilChanged</code> + <code>switchMap</code> |
| Nhấn “Tải lại” cùng truy vấn | Event làm mới riêng | Nguồn trigger riêng; không đợi chuỗi truy vấn đổi |
| Ghi từng thay đổi cần giữ thứ tự | Chuỗi command/event được chấp nhận | <code>concatMap</code> và xử lý lỗi từng request |
| Một thao tác không cho nhấn trùng khi đang gửi | Quy tắc chỉ chấp nhận một event trong lúc bận | Khóa nút hoặc <code>exhaustMap</code>, cộng với bảo vệ ở máy chủ |
| Hiển thị tổng tiền từ số lượng và đơn giá | Derived state | <code>computed</code> hoặc selector, không phát event “tính lại” ở mọi nơi |

## 9. Bài tập tự luyện

**Bài 1 — Phân loại.** Với từng thao tác sau, hãy xác định nên mô hình là event, state hay cả hai: (a) người dùng nhấn “Tăng số lượng” ba lần, (b) số lượng hiện đang hiển thị, (c) người dùng đổi từ khóa từ <code>an</code> thành <code>angular</code>, (d) người dùng nhấn “Tải lại” hai lần dù từ khóa không đổi.

**Bài 2 — Chọn operator.** Hệ thống nhận ba yêu cầu lưu bản ghi đã được chấp nhận. Mỗi yêu cầu phải được gửi tới máy chủ và thứ tự gửi phải được giữ. Bạn sẽ dùng <code>switchMap</code>, <code>concatMap</code>, <code>mergeMap</code> hay <code>exhaustMap</code>? Điều gì sẽ xảy ra nếu request đầu lỗi và <code>catchError</code> bị đặt ở ngoài toàn bộ pipeline?

**Bài 3 — Thiết kế state.** Máy quét lần lượt phát <code>A</code>, <code>B</code>, <code>B</code>, <code>A</code>. Hãy viết state cuối gồm <code>total</code>, <code>latest</code>, <code>counts</code> và đề xuất hai assertion bảo đảm không bỏ sót event trùng.

**Bài 4 — Bảo đảm xử lý.** Một ứng dụng dùng <code>Subject</code> và <code>concatMap</code> để lưu log. Khi ứng dụng đóng lúc hàng chờ còn ba event, có thể khẳng định ba event được lưu thành công không? Cần bổ sung những thành phần nào nếu không được phép thất lạc?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. (a) là ba event tăng số lượng, thường tích lũy thành state; (b) là state; (c) là thay đổi state truy vấn, thường chỉ cần kết quả mới nhất; (d) là hai event làm mới riêng, có thể có chính sách nhận/bỏ khi đang bận.
2. Chọn <code>concatMap</code> cho yêu cầu giữ thứ tự và xử lý mọi tác vụ được chấp nhận. Nếu lỗi không được bắt bên trong từng inner Observable, một lỗi có thể kết thúc pipeline, làm các yêu cầu sau không được xử lý.
3. State cuối: <code>total = 4</code>, <code>latest = 'A'</code>, <code>counts = { A: 2, B: 2 }</code>. Assertion có thể kiểm tra tổng bằng 4 và số lượt của từng mã bằng 2.
4. Không. <code>Subject</code> và <code>concatMap</code> chỉ giữ hàng chờ trong bộ nhớ/subscription đang sống. Muốn tăng độ tin cậy, cần ghi hàng chờ bền vững, xác nhận từ máy chủ, retry có kiểm soát, ID event và idempotency khi gửi lại.

</details>

## Ghi nhớ

- **Event** là **mỗi lần xảy ra**; hai event có nội dung giống nhau vẫn có thể phải xử lý cả hai.
- **State** là **giá trị hiện tại**; nhiều cập nhật trung gian có thể không cần hiển thị, nhưng state phải phản ánh đúng các event có ý nghĩa.
- **Subject/action** có thể mang event; **scan/reducer** dùng event để tạo state; **Signal/selector** đưa state hiện tại tới giao diện.
- **switchMap** phù hợp với công việc lỗi thời có thể thay thế; **concatMap** phù hợp với xử lý tuần tự; **mergeMap** cho tác vụ độc lập; **exhaustMap** cho chính sách từ chối yêu cầu mới khi đang bận.
- **Xử lý mọi event trong luồng đang hoạt động** khác với **bảo đảm không thất lạc trên toàn hệ thống**. Bài toán thứ hai còn cần lưu bền vững, xác nhận, retry và idempotency.

Khi mô hình dữ liệu, hãy viết rõ hợp đồng **“mọi lần xảy ra”** hoặc **“chỉ cần trạng thái mới nhất”** trước khi chọn Signal, Observable hay operator. Quyết định ấy chi phối tính đúng đắn của luồng xử lý, chiến lược hủy yêu cầu và cách kiểm thử sau này.
