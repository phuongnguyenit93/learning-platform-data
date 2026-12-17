# Thử đổi nhanh hai mã bản ghi và kiểm tra kết quả khi phản hồi đến sai thứ tự

## Mục tiêu bài học

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular cần tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ với dữ liệu bất đồng bộ, hủy yêu cầu cũ và kiểm thử những lần chuyển trạng thái. Một tình huống rất thường gặp là: người dùng chọn bản ghi **A**, ngay sau đó chọn bản ghi **B**, nhưng server trả dữ liệu **B trước A**.

Nếu callback của request A vẫn được phép ghi vào màn hình, kết quả A có thể **ghi đè dữ liệu B** dù lựa chọn hiện tại đã là B. Đây là **race condition**: kết quả phụ thuộc thời điểm những thao tác bất đồng bộ hoàn thành, thay vì phụ thuộc ý định mới nhất của người dùng.

Bài thuộc chương **Tải dữ liệu với Signals**. Chủ đề trực tiếp là **“Thử đổi nhanh hai mã bản ghi và kiểm tra kết quả khi phản hồi đến sai thứ tự”**. Ta sẽ tự tạo hai yêu cầu có thể điều khiển thứ tự phản hồi, quan sát trạng thái trước/sau mỗi lượt và kiểm tra tính đúng đắn khi A về muộn.

Sau bài này, bạn có thể:

1. Mô tả chính xác race condition khi đổi nhanh **A → B** và phản hồi theo thứ tự **B → A**.
2. Phân biệt **lựa chọn hiện tại**, **yêu cầu đang hoạt động**, **kết quả hiển thị** và **phản hồi đã lỗi thời**.
3. Dùng `resource({ params, loader })` để tải dữ liệu theo Signal, hiểu `abortSignal` và các trạng thái `idle/loading/resolved/error`.
4. Dùng `httpResource` hoặc `rxResource` khi nguồn là Angular `HttpClient`/RxJS, kiểm tra cơ chế hủy yêu cầu cũ.
5. Viết **kiểm thử xác định (deterministic)** bằng deferred Promise và `HttpTestingController`, không phụ thuộc tốc độ mạng thật.
6. Giải thích vì sao **abort** khác **bỏ qua phản hồi lỗi thời**, và vì sao unsubscribe không phải rollback phía server.
7. Xem xét các ca khó hơn: **A → B → A**, lỗi đến muộn, refresh cùng ID, input rỗng và request không hỗ trợ abort.

> **Tiêu chí thành công quan trọng nhất:** sau khi người dùng chọn B, kết quả A của request cũ **không được trở thành dữ liệu hiển thị của B**, bất kể A trả lời trước hay sau B.

## 1. Dữ kiện của thí nghiệm A/B

Giả sử màn hình hiển thị hồ sơ bản ghi:

```ts
interface RecordDetail {
  id: string;
  title: string;
  revision: number;
}
```

API đọc dữ liệu:

```text
GET /api/records/A
→ { "id": "A", "title": "Bản ghi A", "revision": 1 }

GET /api/records/B
→ { "id": "B", "title": "Bản ghi B", "revision": 2 }
```

**Giả định thí nghiệm:** thời điểm và thứ tự phản hồi do test quyết định, không phải số liệu từ hệ thống thật.

| Mốc tương đối | Hành động | Công việc đang chờ | Kỳ vọng màn hình |
| --- | --- | --- | --- |
| T0 | Người dùng chọn **A** | Request A bắt đầu | Đang tải A |
| T1 | Người dùng chọn **B** trước khi A xong | B bắt đầu, A trở thành lỗi thời | Đang tải B |
| T2 | **B trả lời thành công** | A vẫn chưa trả | Hiển thị **B** |
| T3 | **A trả lời muộn** | A đã không còn hợp lệ | **Vẫn hiển thị B** |
| T4 | Người dùng chọn **A** lần nữa (tác vụ mới) | Tạo chu kỳ A mới | Tải bản ghi A của chu kỳ mới |

Một đáp án chỉ kiểm thử “A trả trước rồi B trả sau” là chưa đủ. Khi đó lỗi ghi đè có thể không xuất hiện. Muốn bắt lỗi race, test phải **cố tình đảo thứ tự hoàn thành**.

### 1.1. Sơ đồ thời gian

```text
thời gian ───────────────────────────────────────────────────>

selectedId:   A ─────── B ───────────────────────────────────
                  │
GET A:        [─────────────── chậm ──────────────────── A ]
GET B:              [────── B ]
                             │                          │
response:                    B                          A
                             ▼                          ▼
UI đúng:                     B ──────────────────────── B
UI sai:                      B ──────────────────────── A   ✗
```

Khi sử dụng một resource có hỗ trợ hủy, request A thường sẽ **bị abort** khi B thay thế. Tuy nhiên, thí nghiệm với Promise điều khiển được vẫn cần thiết để mô phỏng một API **không tuân thủ AbortSignal** hoặc một callback cũ đã được lên lịch. Nó chứng minh rằng thiết kế không nên để một phản hồi lỗi thời thay đổi kết quả đang được chọn.

### 1.2. Ba bất biến cần kiểm tra

**Bất biến 1 — danh tính:** trạng thái dữ liệu đang hiển thị phải gắn với ID được chọn, không chỉ là một object có `title`.

**Bất biến 2 — phiên yêu cầu:** khi một request bị thay thế, việc nó hoàn tất muộn không được ghi dữ liệu vào trạng thái của request mới. Trong trường hợp **A → B → A**, chỉ so sánh `response.id === selectedId()` chưa đủ, vì **A cũ** và **A mới** có cùng ID.

**Bất biến 3 — trạng thái lỗi/tải:** một lỗi của request đã lỗi thời không được làm mất kết quả thành công của request hiện tại; lúc đang tải B không được vô tình hiện lỗi từ A.

## 2. Nguyên nhân lỗi: hai callback cùng ghi một Signal

Một cách triển khai vội vàng là để mỗi lần click tự bắt đầu Promise, rồi bất cứ Promise nào hoàn thành cũng ghi vào một Signal dùng chung.

```ts
import { signal } from '@angular/core';

interface RecordDetail {
  id: string;
  title: string;
  revision: number;
}

interface RecordApi {
  get(id: string): Promise<RecordDetail>;
}

class NaiveViewer {
  readonly selectedId = signal('A');
  readonly displayed = signal<RecordDetail | null>(null);

  constructor(private readonly api: RecordApi) {}

  async select(id: string): Promise<void> {
    this.selectedId.set(id);
    this.displayed.set(null);

    const data = await this.api.get(id);

    // LỖI: callback không kiểm tra request còn hiệu lực không.
    this.displayed.set(data);
  }
}
```

Hai lời gọi:

```ts
void viewer.select('A'); // Promise A còn chờ.
void viewer.select('B'); // Promise B cũng còn chờ.
```

Giả sử B trả trước:

```text
Promise B resolve → displayed = B   ✓
Promise A resolve → displayed = A   ✗
selectedId vẫn = B
```

Điều kiện sai chính là **mọi callback đều có quyền ghi**, kể cả callback thuộc ý định cũ.

### 2.1. Vì sao `await` không tự giải quyết race?

`await` chỉ tạm dừng **hàm async mà nó nằm trong đó**. Nó không khóa những lần gọi hàm khác. Hai lời gọi `select('A')` và `select('B')` có thể tồn tại đồng thời với hai Promise độc lập.

`try/finally` cũng không tự giải quyết stale update. Nếu viết:

```ts
async select(id: string) {
  this.loading.set(true);
  try {
    const detail = await this.api.get(id);
    this.displayed.set(detail);
  } finally {
    this.loading.set(false);
  }
}
```

thì request A có thể hoàn tất muộn và đặt `loading = false` trong khi B vẫn đang tải. **Cả dữ liệu lẫn spinner** đều có thể bị cập nhật sai khi dùng một trạng thái ghi chung không phân biệt request.

### 2.2. Sửa thủ công bằng mã phiên: được, nhưng có chi phí

Một cách bảo vệ với API Promise tự viết là gắn số thứ tự cho mỗi ý định:

```ts
class GuardedViewer {
  readonly selectedId = signal('A');
  readonly displayed = signal<RecordDetail | null>(null);
  readonly loading = signal(false);

  private generation = 0;

  constructor(private readonly api: RecordApi) {}

  async select(id: string): Promise<void> {
    const mine = ++this.generation;
    this.selectedId.set(id);
    this.loading.set(true);
    this.displayed.set(null);

    try {
      const data = await this.api.get(id);

      // Kiểm tra cả phiên yêu cầu, không chỉ ID.
      if (mine !== this.generation) return;

      this.displayed.set(data);
    } catch {
      if (mine === this.generation) {
        this.displayed.set(null);
        // Ở ứng dụng thật: chuyển trạng thái sang error.
      }
    } finally {
      if (mine === this.generation) {
        this.loading.set(false);
      }
    }
  }
}
```

Cách này **chặn việc ghi kết quả cũ**, nhưng:

- Nó **không tự hủy** HTTP/timer đang chạy.
- Người viết phải tự cập nhật mọi nhánh `loading/error/success` theo cùng generation.
- Khi làm mới, đổi trang hoặc hủy component, phải tự quyết định tăng generation và teardown.
- Khi đã có Angular resource hoặc RxJS, việc viết lại cơ chế phiên yêu cầu có thể không cần thiết.

**Mục đích của ví dụ:** hiểu điều kiện chống race, không khuyến nghị tự xây `generation` cho mọi màn hình.

## 3. Dùng Angular `resource`: biến ID hiện tại thành tham số tải

Angular resource đưa công việc tải dữ liệu bất đồng bộ vào mô hình Signals. Một resource thường có:

- `params`: phép tính reactive từ Signal nguồn.
- `loader`: hàm bất đồng bộ chạy theo params hiện tại.
- `abortSignal`: tín hiệu hủy được cung cấp cho lượt load hiện tại.
- `value()`, `hasValue()`, `status()`, `isLoading()` và `error()`: các Signal mô tả kết quả và trạng thái.

Đây là API dành chủ yếu cho **đọc dữ liệu**. Không dùng resource mặc định để điều phối những lệnh ghi quan trọng có thể bị hủy giữa chừng.

### 3.1. Chuyển `selectedId` thành params

```ts
import { resource, signal } from '@angular/core';

const selectedId = signal<string | null>('A');

const record = resource({
  params: () => {
    const id = selectedId();
    return id ? { id } : undefined;
  },
  loader: async ({ params, abortSignal }): Promise<RecordDetail> => {
    const response = await fetch(
      '/api/records/' + encodeURIComponent(params.id),
      { signal: abortSignal }
    );

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return await response.json() as RecordDetail;
  }
});
```

Đoạn này minh họa logic của một resource được tạo trong **injection context** hợp lệ, ví dụ field initializer của component. Trong file thực tế, `RecordDetail` là interface đã định nghĩa ở mục 1.

Điểm quan trọng:

1. `params` **đọc `selectedId()`**, nên khi ID đổi, Angular có thể tính một tham số tải mới.
2. Nếu trả `undefined`, resource không chạy loader và đi vào trạng thái `idle`.
3. `loader` được gọi với params tương ứng **lượt đang thực hiện**, không đọc lại một biến snapshot từ lần khởi tạo component.
4. `abortSignal` được truyền trực tiếp vào `fetch` để transport có thể dừng request cũ khi B thay A.
5. Lỗi HTTP được chuyển thành lỗi của resource; đừng để một HTTP 404 được xử lý như JSON thành công chỉ vì `fetch` đã resolve.

**Lưu ý kiểu dữ liệu:** `as RecordDetail` chỉ là TypeScript assertion, **không xác minh JSON runtime**. Với dữ liệu thực, cần validate object (ví dụ có `id`, `title`, `revision` đúng kiểu) trước khi dùng.

### 3.2. Vòng đời từ A sang B

```mermaid
flowchart TD
    ID["selectedId: Signal"] --> P["params(): { id }"]
    P --> R["resource"]
    R --> A["Loader cho A"]
    P -- "params thành B" --> B["Loader cho B"]
    R -. "abortSignal cho A" .-> A
    B --> V["ResourceRef: value / status"]
    V --> UI["Angular template"]
    A -. "kết quả A lỗi thời" .-> X["Không được ghi đè B"]
```

Khi params thay đổi trong lúc A đang tải, resource báo hủy lượt A bằng `AbortSignal` rồi thực hiện lượt tương ứng B. Sử dụng `fetch(..., { signal: abortSignal })` có nghĩa transport biết cách nhận tín hiệu hủy.

**Hai mức bảo vệ khác nhau:**

- **Abort:** cố gắng dừng công việc cũ để tiết kiệm tài nguyên và không tiếp tục callback hữu ích.
- **Không chấp nhận kết quả cũ:** nếu Promise/transport bỏ qua abort, kết quả không thuộc lượt hiện hành vẫn không được chiếm chỗ của kết quả mới.

Đây là các yêu cầu riêng. Trong thí nghiệm ở mục 7, ta cố ý dùng Promise bỏ qua `abortSignal` để kiểm tra lớp bảo vệ thứ hai.

### 3.3. Trạng thái Resource khi load và reload

| Trạng thái | Khi thường gặp | Cách UI xử lý |
| --- | --- | --- |
| `idle` | `params` trả `undefined`, chưa có yêu cầu hợp lệ | “Chưa chọn bản ghi” |
| `loading` | ID/params đổi, đang tải bản ghi mới | Hiển thị spinner cho ID hiện tại |
| `resolved` | Loader của lượt hiện tại hoàn tất thành công | Hiển thị bản ghi hiện tại |
| `error` | Loader của lượt hiện tại thất bại | Hiển thị lỗi, tránh đọc `value()` không bảo vệ |
| `reloading` | Gọi `reload()` cho cùng params | Có thể giữ dữ liệu cũ trong lúc đang làm mới |
| `local` | Dùng API ghi giá trị cục bộ vào resource | Cần hiểu đây không phải response mới từ server |

Ở trạng thái `error`, việc đọc `value()` có thể **throw**. Vì vậy template và computed nên kiểm tra `hasValue()` trước khi đọc dữ liệu. `isLoading()` giúp nhận biết đang tải; đừng dùng “`value()` khác null” làm toàn bộ state machine.

**Phân biệt quan trọng:** `loading` do **đổi params** thường đưa giá trị về undefined/default, trong khi `reloading` do **reload cùng params** có thể tạm giữ giá trị trước đó. Không được mặc định mọi thao tác tải đều giữ bản ghi cũ.

## 4. Component Angular: chọn nhanh A/B với `resource`

Ta xây một component standalone có hai nút chọn bản ghi. Người dùng có thể nhấn A rồi B trong lúc mạng chậm. Component chỉ có **một Signal ID nguồn** và **một resource**.

Ví dụ dùng Angular phiên bản hỗ trợ `resource({ params, loader })` và cú pháp template control flow. Endpoint là giả định học tập; không yêu cầu backend thật khi chạy unit test.

### 4.1. Mã component

```ts
import { Component, computed, resource, signal } from '@angular/core';

interface RecordDetail {
  id: string;
  title: string;
  revision: number;
}

type RecordId = 'A' | 'B';

@Component({
  selector: 'app-record-viewer',
  standalone: true,
  template: `
    <h2>Xem bản ghi</h2>

    <button type="button" (click)="choose('A')">Chọn A</button>
    <button type="button" (click)="choose('B')">Chọn B</button>
    <button type="button" (click)="refresh()">Tải lại</button>

    <p>Đang chọn: {{ selectedId() ?? 'chưa chọn' }}</p>

    @if (!selectedId()) {
      <p>Hãy chọn một bản ghi.</p>
    } @else if (record.isLoading()) {
      <p>Đang tải {{ selectedId() }}...</p>
    } @else if (record.error()) {
      <p role="alert">
        Không tải được {{ selectedId() }}.
      </p>
    } @else if (record.hasValue()) {
      <p>Mã phản hồi: {{ record.value().id }}</p>
      <p>Tiêu đề: {{ record.value().title }}</p>
      <p>Phiên bản: {{ record.value().revision }}</p>
    }

    @if (mismatch()) {
      <p role="alert">Dữ liệu không khớp bản ghi đã chọn.</p>
    }
  `
})
export class RecordViewerComponent {
  readonly selectedId = signal<RecordId | null>('A');

  readonly record = resource({
    params: () => {
      const id = this.selectedId();
      return id ? { id } : undefined;
    },
    loader: async ({ params, abortSignal }): Promise<RecordDetail> => {
      const response = await fetch(
        '/api/records/' + encodeURIComponent(params.id),
        { signal: abortSignal }
      );

      if (!response.ok) {
        throw new Error('Không tải được bản ghi ' + params.id);
      }

      const value = await response.json() as RecordDetail;

      // Kiểm tra bổ sung hợp đồng API; không thay thế runtime validation.
      if (value.id !== params.id) {
        throw new Error('Phản hồi mang sai ID.');
      }

      return value;
    }
  });

  // Chỉ đọc resource.value() khi đã có giá trị hợp lệ.
  readonly mismatch = computed(() => {
    const currentId = this.selectedId();

    return this.record.hasValue() &&
      this.record.value().id !== currentId;
  });

  choose(id: RecordId): void {
    this.selectedId.set(id);
  }

  refresh(): void {
    this.record.reload();
  }
}
```

### 4.2. Phân tích quyền sở hữu trạng thái

- `selectedId`: **nguồn sự thật** về lựa chọn hiện tại.
- `params`: phép dẫn xuất reactive từ `selectedId`; không phải state ghi khác.
- `record`: sở hữu trạng thái bất đồng bộ cho yêu cầu hiện tại.
- `mismatch`: một phép kiểm tra dẫn xuất, không tạo request và không có side effect.
- Nút `choose`: cập nhật ID; **không gọi `fetch` riêng** và không tạo thêm resource.
- Nút `refresh`: yêu cầu resource chạy lại loader cho ID hiện tại; không bắt đầu một chuỗi Promise ngoài resource.

Với URL thực, cần dùng endpoint và xác thực phù hợp. Khi trả JSON, chỉ so sánh `id` là kiểm tra bổ sung; production cần xác minh schema và quyền truy cập do backend thực thi.

### 4.3. Điều gì xảy ra khi phản hồi đến ngược thứ tự?

Khi chọn A, resource tạo lượt A. Khi chuyển sang B, resource coi A không còn là lượt hiện hành và gửi tín hiệu hủy. Nếu B hoàn tất thành công, `record.value()` là B.

Nếu A trả về sau đó do nguồn thử nghiệm không tôn trọng abort, kết quả cũ **không được cập nhật thành giá trị của lượt B**. Thí nghiệm kiểm thử ở mục 7 sẽ khẳng định hành vi này bằng deferred Promise.

**Không nên tạo thêm một effect chỉ để copy `record.value()` sang `displayedRecord = signal(...)`.** Làm vậy đưa trở lại hai chủ sở hữu dữ liệu và nguy cơ race. Nếu cần dựng view model đồng bộ, dùng `computed` đọc `record.hasValue()`/`record.value()` khi thích hợp.

### 4.4. Trường hợp đang chọn B nhưng server trả object A

Đây là lỗi **hợp đồng response**, khác với A request cũ trả muộn:

- Request `GET /api/records/B` trả một object có `id: 'A'`: đó là response **sai ID** cho request hiện tại, cần xử lý như lỗi hoặc dữ liệu không hợp lệ.
- Request `GET /api/records/A` trước đó trả muộn sau khi người dùng đã đổi sang B: đó là **response của một lượt cũ**, cần bị loại vì đã lỗi thời.

Kiểm tra `response.id` hỗ trợ phát hiện sai hợp đồng nhưng **không thay** cơ chế phiên yêu cầu.

## 5. Nếu dùng Angular `HttpClient`: chọn `httpResource` hoặc `rxResource`

Với Angular `HttpClient` và interceptor, hai API tích hợp tiện hơn so với tự viết `fetch` trong `resource`:

- `httpResource` là wrapper HTTP reactive, trả Signal trạng thái/giá trị và hủy request đang chờ khi tham số request đổi.
- `rxResource` nhận `stream` trả **Observable**, phù hợp khi đã có service RxJS với chính sách operator.

Các ví dụ dưới đây dùng API của những phiên bản Angular hỗ trợ các hàm tương ứng. Khi bảo trì dự án cụ thể, đối chiếu tên tham số và chính sách kiểm thử với phiên bản đã cài.

### 5.1. `httpResource`: một request reactive theo ID

```ts
import { Component, signal } from '@angular/core';
import { httpResource } from '@angular/common/http';

interface RecordDetail {
  id: string;
  title: string;
  revision: number;
}

@Component({
  selector: 'app-http-record-viewer',
  standalone: true,
  template: `
    <button (click)="choose('A')">A</button>
    <button (click)="choose('B')">B</button>

    @if (record.isLoading()) {
      <p>Đang tải {{ selectedId() }}</p>
    } @else if (record.error()) {
      <p role="alert">Lỗi tải bản ghi.</p>
    } @else if (record.hasValue()) {
      <p>ID: {{ record.value().id }}</p>
      <p>{{ record.value().title }}</p>
    }
  `
})
export class HttpRecordViewerComponent {
  readonly selectedId = signal<'A' | 'B'>('A');

  readonly record = httpResource<RecordDetail>(() =>
    '/api/records/' + encodeURIComponent(this.selectedId())
  );

  choose(id: 'A' | 'B'): void {
    this.selectedId.set(id);
  }
}
```

`httpResource` gửi HTTP theo request reactive và tích hợp đường xử lý `HttpClient` như interceptor. Nó **eager** theo lifecycle của resource; khác với một cold `http.get(...)` vốn chỉ khởi động khi có subscription.

Khi B thay A trong lúc HTTP A đang chờ, resource hủy subscription của A ở phía client. Với `HttpTestingController`, ta có thể xác minh `TestRequest.cancelled`. **Không cần** dùng `Subject` thủ công chỉ để đưa ID sang một request mới.

### 5.2. `rxResource`: dùng service trả Observable

```ts
import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { rxResource } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-rx-record-viewer',
  standalone: true,
  template: `
    @if (record.hasValue()) {
      <p>{{ record.value().title }}</p>
    } @else if (record.isLoading()) {
      <p>Đang tải...</p>
    } @else if (record.error()) {
      <p role="alert">Lỗi tải dữ liệu.</p>
    }
  `
})
export class RxRecordViewerComponent {
  private readonly http = inject(HttpClient);

  readonly selectedId = signal('A');

  readonly record = rxResource({
    params: () => ({ id: this.selectedId() }),
    stream: ({ params }) =>
      this.http.get<RecordDetail>(
        '/api/records/' + encodeURIComponent(params.id)
      )
  });
}
```

`rxResource` theo dõi thay đổi params và quản lý subscription đến stream tương ứng. Khi ID đổi, Observable của request cũ không còn là nguồn giá trị của request hiện hành. Với `HttpClient` cold Observable, unsubscribe giúp dừng công việc phía client khi có thể.

**Chú ý:** một `stream` dùng cho `rxResource` phải phát dữ liệu hoặc lỗi trước khi hoàn tất theo hợp đồng RxJS resource; đừng trả một Observable hoàn tất rỗng mà vẫn kỳ vọng có giá trị thành công.

### 5.3. Bảng lựa chọn

| Nguồn và yêu cầu | Công cụ | Điểm kiểm tra quan trọng |
| --- | --- | --- |
| Promise/`fetch` thuần, dữ liệu đọc theo Signal | `resource` | Truyền `abortSignal` cho transport |
| Angular HTTP GET theo URL/params Signal | `httpResource` | Hủy request cũ, trạng thái/resource signals |
| Service đã trả Observable, cần RxJS operators | `rxResource` | Subscription của stream cũ được thay đúng |
| Luồng sự kiện phức tạp, nhiều bước hoặc nhiều loại tác vụ | `toObservable` + RxJS `switchMap` + `toSignal` | Lỗi trong inner, hủy request và vòng đời |
| Dữ liệu dẫn xuất đồng bộ từ kết quả tải | `computed` | Không tạo thêm HTTP hoặc trạng thái writable |
| Tạo đơn hàng/thanh toán | Event handler, service/NgRx Effect | Không dùng resource tự hủy cho mutation bắt buộc |

Cả `resource`, `httpResource` và `rxResource` đều cần được tạo trong **injection context phù hợp**. Không tạo một instance resource mới mỗi lần template render hoặc getter được gọi.

## 6. Thiết kế thí nghiệm không phụ thuộc mạng thật

Muốn biết ứng dụng chống race đúng, phải **quyết định được thứ tự Promise/HTTP hoàn thành**. Dùng API thật với `setTimeout` tùy ý thường tạo test ngẫu nhiên và dễ sai trên CI.

Hai phép kiểm tra khác nhau:

1. **Deferred Promise bỏ qua abort:** A và B đều có Promise đang chờ. B resolve trước, A resolve sau. Ta xác nhận ResourceRef vẫn hiển thị B và `AbortSignal` của A đã được kích hoạt. Đây là phép thử về **phản hồi lỗi thời**.
2. **HttpTestingController:** A bắt đầu qua `httpResource`, đổi sang B khiến A `cancelled`, B được `flush` để thành công. Đây là phép thử về **hủy subscription HTTP**.

### 6.1. Vì sao cần cả hai?

`HttpTestingController` là một backend giả của HTTP. Khi request A đã bị hủy, **không nên cố `flush` nó như một request thành công**: TestRequest đã cancelled không còn là lượt HTTP hợp lệ để trả response. Vì vậy test HTTP nên khẳng định cancellation, không cố “buộc một request đã hủy trả muộn”.

Ngược lại, deferred Promise cho phép **cố ý bỏ qua abort** để tái hiện trường hợp một công việc ngoài hệ thống HTTP không ngừng được. Ta vẫn có thể gọi `resolve(A)` ở cuối và xem resource có vô tình nhận A không.

### 6.2. Dữ liệu thử nghiệm nhất quán

```ts
const RECORD_A: RecordDetail = {
  id: 'A',
  title: 'Bản ghi A',
  revision: 1
};

const RECORD_B: RecordDetail = {
  id: 'B',
  title: 'Bản ghi B',
  revision: 2
};
```

Trong toàn bài, mỗi phản hồi tương ứng chính xác với ID của request đã tạo nó. Ta không giả lập “GET B nhưng trả A” trong test race; đó là một test schema/hợp đồng API khác.

## 7. Kiểm thử cốt lõi: B resolve trước, A resolve sau

Ta dùng deferred Promise để điều khiển response mà **không** gọi mạng. Một deferred Promise bao gồm `promise` đang chờ và một hàm `resolve` do test giữ.

### 7.1. Hàm hỗ trợ deferred Promise

```ts
interface Deferred<T> {
  promise: Promise<T>;
  resolve(value: T): void;
}

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;

  const promise = new Promise<T>(done => {
    resolve = done;
  });

  return { promise, resolve };
}
```

Trong mã test thật, có thể bổ sung `reject` để thử lỗi; bài kiểm tra đầu tiên chỉ cần điều khiển hai kết quả thành công.

### 7.2. Test một `resource` trong injection context

```ts
import { ApplicationRef, resource, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

interface RecordDetail {
  id: string;
  title: string;
  revision: number;
}

describe('resource - race giữa A và B', () => {
  it('giữ B khi B trả trước, A cũ trả sau', async () => {
    TestBed.configureTestingModule({});

    const selectedId = signal<'A' | 'B'>('A');

    const pending = new Map<string, Deferred<RecordDetail>>();
    const abortSignals = new Map<string, AbortSignal>();

    const record = TestBed.runInInjectionContext(() =>
      resource({
        params: () => ({ id: selectedId() }),
        loader: ({ params, abortSignal }) => {
          const d = deferred<RecordDetail>();

          pending.set(params.id, d);
          abortSignals.set(params.id, abortSignal);

          // CỐ Ý không lắng nghe abortSignal ở Promise giả.
          // Mục đích: mô phỏng callback cũ vẫn resolve sau hủy.
          return d.promise;
        }
      })
    );

    // Tạo lượt tải A và chờ loader A đã được gọi.
    TestBed.tick();
    expect(pending.has('A')).toBeTrue();

    // A chưa xong; người dùng chuyển sang B.
    selectedId.set('B');
    TestBed.tick();

    expect(abortSignals.get('A')?.aborted).toBeTrue();
    expect(pending.has('B')).toBeTrue();

    // B trả kết quả trước.
    pending.get('B')!.resolve({
      id: 'B',
      title: 'Bản ghi B',
      revision: 2
    });

    await TestBed.inject(ApplicationRef).whenStable();

    expect(record.hasValue()).toBeTrue();
    expect(record.value().id).toBe('B');
    expect(record.value().revision).toBe(2);

    // A cũ bất ngờ trả MUỘN, dù đã nhận tín hiệu abort.
    pending.get('A')!.resolve({
      id: 'A',
      title: 'Bản ghi A',
      revision: 1
    });

    await Promise.resolve();
    TestBed.tick();

    // Bất biến: A cũ KHÔNG ghi đè dữ liệu B.
    expect(selectedId()).toBe('B');
    expect(record.hasValue()).toBeTrue();
    expect(record.value().id).toBe('B');

    record.destroy();
  });
});
```

Test này kiểm tra một hành vi rất cụ thể:

- `selectedId` đã đổi thành B và resource bắt đầu một lượt B.
- `abortSignals.get('A')?.aborted` chứng minh lượt A được báo hủy.
- Deferred A **không tôn trọng** abort, nên vẫn resolve cuối cùng.
- Dữ liệu hiện hành vẫn là **B** khi tất cả Promise test đã được xử lý.

Không có `setTimeout` thật, không có request mạng, không cần đo thời gian 100/500 ms. **Thứ tự resolve hoàn toàn do test kiểm soát**.

**Lưu ý chạy test theo phiên bản Angular:** `TestBed.tick()` dùng để đồng bộ các hiệu ứng/tác vụ Angular đang chờ; `ApplicationRef.whenStable()` giúp đợi phần công việc đang được Angular theo dõi. Nếu môi trường test có lịch Promise/Zone khác, hãy dùng phương thức đồng bộ test được phiên bản dự án hỗ trợ, thay vì thêm sleep thật. Test này là ví dụ học tập cần được tích hợp vào cấu hình Jasmine/Karma/Vitest cụ thể khi sử dụng.

### 7.3. Vì sao test này có giá trị hơn việc xem UI bằng mắt?

Lỗi race có thể chỉ xuất hiện 1 trong 50 lần vì phụ thuộc tốc độ server. Một test điều khiển Promise luôn tái hiện chính xác trường hợp:

```text
call A → call B → resolve B → assert B → resolve A → assert vẫn B
```

Khi viết sai luồng thủ công kiểu `displayed.set(await load(id))`, test sẽ **thất bại đúng chỗ** khi A trả cuối. Khi dùng resource theo params hiện tại, test bảo vệ hành vi mong đợi.

## 8. Kiểm thử HTTP: request A bị hủy khi chuyển sang B

Giờ kiểm tra tích hợp thực tế hơn với Angular `HttpClient` thông qua `httpResource` và `HttpTestingController`. Test không cần server hoặc trì hoãn nhân tạo.

### 8.1. Cấu hình TestBed

```ts
import { ApplicationRef } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

// Import HttpRecordViewerComponent từ mã ứng dụng.

describe('HttpRecordViewerComponent', () => {
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [HttpRecordViewerComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    // Cho phép các request mà test chủ động cancel.
    httpMock.verify({ ignoreCancelled: true });
  });

  it('hủy A, lấy B và chỉ hiển thị B', async () => {
    const fixture = TestBed.createComponent(HttpRecordViewerComponent);
    fixture.detectChanges();

    // Resource kích hoạt request theo selectedId ban đầu.
    TestBed.tick();

    const reqA = httpMock.expectOne('/api/records/A');

    // Đổi sang B trong khi HTTP A vẫn đang chờ.
    fixture.componentInstance.choose('B');
    fixture.detectChanges();
    TestBed.tick();

    expect(reqA.cancelled).toBeTrue();

    // Một request mới cho B được tạo.
    const reqB = httpMock.expectOne('/api/records/B');

    reqB.flush({
      id: 'B',
      title: 'Bản ghi B',
      revision: 2
    });

    await TestBed.inject(ApplicationRef).whenStable();
    fixture.detectChanges();

    expect(fixture.componentInstance.selectedId()).toBe('B');
    expect(fixture.componentInstance.record.hasValue()).toBeTrue();
    expect(fixture.componentInstance.record.value().id).toBe('B');
    expect(fixture.nativeElement.textContent)
      .toContain('Bản ghi B');

    // Không flush reqA sau khi reqA đã cancelled.
    // Thí nghiệm phản hồi muộn được thực hiện riêng bằng Promise.
    fixture.destroy();
  });
});
```

**Điều test xác nhận:** với backend giả Angular, khi B được chọn, subscription của HTTP A đã bị hủy; chỉ request B được hoàn tất và hiển thị. Đây là kiểm chứng cho cơ chế **cancel request cũ**, không phải test “A trả kết quả sau B” theo cách ép `flush` request đã hủy.

### 8.2. Test lỗi của B không bị trộn với A

```ts
it('biểu diễn lỗi của request hiện tại B', async () => {
  const fixture = TestBed.createComponent(HttpRecordViewerComponent);
  fixture.detectChanges();
  TestBed.tick();

  const reqA = httpMock.expectOne('/api/records/A');

  fixture.componentInstance.choose('B');
  fixture.detectChanges();
  TestBed.tick();

  expect(reqA.cancelled).toBeTrue();

  const reqB = httpMock.expectOne('/api/records/B');
  reqB.flush('Service Unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  await TestBed.inject(ApplicationRef).whenStable();
  fixture.detectChanges();

  expect(fixture.componentInstance.selectedId()).toBe('B');
  expect(fixture.componentInstance.record.status()).toBe('error');
  expect(fixture.componentInstance.record.error()).toBeDefined();
  expect(fixture.nativeElement.textContent)
    .toContain('Lỗi tải bản ghi.');

  // Không đọc record.value() khi status = error.
  fixture.destroy();
});
```

Hai test trên được hiểu đặt **trong cùng `describe`** ở mục 8.1. Khi tách ra file riêng, nhập đầy đủ component, interface và helper. Chúng kiểm tra **kết quả hiện tại** chứ không đếm tùy tiện những lần change detection.

### 8.3. Test khi component bị hủy trước khi request trả

```ts
it('hủy HTTP còn chờ khi component bị destroy', () => {
  const fixture = TestBed.createComponent(HttpRecordViewerComponent);
  fixture.detectChanges();
  TestBed.tick();

  const pending = httpMock.expectOne('/api/records/A');

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
});
```

Test khẳng định việc dọn **tài nguyên client** thuộc lifecycle của component. Nếu một service singleton root sở hữu resource, hủy component đang đọc service đó **không nhất thiết** hủy resource thuộc service root; cần xác định đúng chủ sở hữu.

## 9. Test đường sai: nhìn thấy race trước khi sửa

Để người học thấy bug rõ ràng, dùng cùng hai deferred Promise với class `NaiveViewer` đã nêu. Thí nghiệm này có thể viết dạng test mô tả **hành vi lỗi có chủ đích**:

```ts
it('minh họa bug: A cũ có thể ghi đè B', async () => {
  const a = deferred<RecordDetail>();
  const b = deferred<RecordDetail>();

  const api: RecordApi = {
    get: id => id === 'A' ? a.promise : b.promise
  };

  const viewer = new NaiveViewer(api);

  const taskA = viewer.select('A');
  const taskB = viewer.select('B');

  b.resolve({ id: 'B', title: 'Bản ghi B', revision: 2 });
  await taskB;

  expect(viewer.displayed()?.id).toBe('B');

  a.resolve({ id: 'A', title: 'Bản ghi A', revision: 1 });
  await taskA;

  // Đây là điều sai được chủ động tái hiện, KHÔNG phải kỳ vọng sản phẩm.
  expect(viewer.selectedId()).toBe('B');
  expect(viewer.displayed()?.id).toBe('A');
});
```

Khi chuyển sang thiết kế `resource` hoặc một pipeline có phiên yêu cầu đúng, hãy **đổi kỳ vọng cuối** thành `displayed()?.id === 'B'`. Không giữ một test khẳng định bug như một “đặc tả chức năng” sau khi triển khai đã được sửa; trong tài liệu này nó dùng để minh họa cơ chế lỗi.

### 9.1. Tách lỗi race khỏi lỗi đọc sai ID

Nếu code luôn gửi `GET /api/records/A` dù selectedId đã B do một biến snapshot trong closure, đó là **lỗi tạo request**.

Nếu code đã gửi hai request A và B đúng nhưng callback A trả muộn vẫn ghi đè B, đó là **lỗi chấp nhận kết quả lỗi thời**.

Hai vấn đề có thể cùng tồn tại, nhưng test cần chỉ ra lỗi nào đang xảy ra:

- Assert **URL/params** để bắt trường hợp lấy sai ID.
- Assert **cancelled/abortSignal** để kiểm tra hủy request cũ.
- Assert **giá trị cuối sau B → A** để kiểm tra chống ghi đè.
- Assert **status/error** để kiểm tra lỗi của request cũ không đẩy UI sai.

## 10. Kịch bản khó hơn: A → B → A và mã phiên yêu cầu

Chỉ kiểm tra `response.id === selectedId()` không đủ cho mọi race.

Giả sử:

```text
T0  chọn A  → request A#1 (rất chậm)
T1  chọn B  → request B#2
T2  chọn A  → request A#3 (mới)
T3  A#3 trả revision 5 → UI hiển thị A mới
T4  A#1 trả revision 1 → không được ghi đè A mới
```

Ở T4, cả **A#1** lẫn **A#3** đều có `response.id === selectedId() === 'A'`. Một guard chỉ so sánh ID sẽ **nhầm A#1 là kết quả hợp lệ**, mặc dù nó thuộc request cũ.

### 10.1. Vì sao resource làm tốt hơn một phép so sánh ID?

Resource quản lý **lượt tải hiện hành** theo params/chu kỳ tải, không chỉ có dữ liệu của response. Lượt bị thay thế được abort và kết quả của lượt cũ không còn quyền thay đổi resource hiện tại.

Với một pipeline RxJS `switchMap`, subscription của inner cũ bị hủy khi emission mới đến. Kể cả khi lại quay về cùng ID, đây là **một inner mới**, không phải phục hồi quyền nhận dữ liệu từ inner A#1.

### 10.2. Khi nào cần request token riêng?

Nếu tích hợp một callback API ngoài không thể cancel, hoặc nhiều tác vụ song song cùng ghi vào một store, có thể cần **requestId/generation** để quyết định hành động nào được chấp nhận:

```ts
interface LoadSucceeded {
  requestId: number;
  id: string;
  detail: RecordDetail;
}
```

Một reducer hoặc facade có thể kiểm tra `requestId === activeRequestId` trước khi ghi vào vùng “bản ghi hiện tại”. Đây là lớp bảo vệ theo **lần yêu cầu**, mạnh hơn kiểm tra ID đơn thuần.

Nếu dùng resource hoặc `switchMap` đúng cách cho một màn hình đọc dữ liệu, không nên nhân bản một request token thủ công chỉ để làm lại hành vi đã được framework điều phối.

## 11. Phân biệt `reload()` và đổi sang ID khác

### 11.1. Đổi ID

`selectedId.set('B')` làm `params` reactive thay đổi. Resource bắt đầu lượt cho B. Trong trạng thái tải mới theo params, UI nên ưu tiên biểu diễn **B đang tải**; không hiển thị A như thể đó là dữ liệu của B.

### 11.2. Tải lại cùng ID

`record.reload()` yêu cầu loader chạy lại cho **ID hiện tại**, ngay cả khi `selectedId` không thay đổi. Trong trạng thái `reloading`, resource có thể giữ dữ liệu của lượt thành công trước trong lúc refetch.

```ts
refresh(): void {
  this.record.reload();
}
```

Không cần tự tạo một resource mới, gọi `fetch` ngoài resource hoặc gán lại cùng một ID chỉ để ép phản ứng.

**Quy tắc UI:** nếu giữ dữ liệu cũ khi reload, hãy hiển thị nhãn “Đang làm mới...” hoặc một dấu hiệu stale hợp lý. Nếu đổi sang **ID khác**, nên hiển thị loading cho ID mới, không đánh tráo dữ liệu của bản ghi trước.

### 11.3. Resource không phải cache nhiều bản ghi tự động

Sau A → B, nếu quay về A, resource có thể tải lại A. Nó không mặc định lưu vĩnh viễn từng phiên bản của mọi ID trong một `Map` và tự có TTL/invalidation. Đừng nhầm “resource có value gần nhất” với “cache dữ liệu theo key”.

Nếu nhiều component cần cùng bản ghi, cache theo ID cần quản lý key, quyền truy cập, thời gian sống và cập nhật sau mutation; điều đó là bài toán kiến trúc riêng.

## 12. Vòng đời, thời điểm phát và những giới hạn cần hiểu đúng

### 12.1. Đổi Signal liên tục trong một lượt đồng bộ hóa

Giả sử code gọi:

```ts
selectedId.set('A');
selectedId.set('B');
selectedId.set('A');
```

trước khi Angular có cơ hội xử lý lần cập nhật reactive. Không nên giả định luôn có ba lượt tải A/B/A. Tương tự `toObservable`, việc resource quan sát params xảy ra theo cơ chế reactive và lịch thực thi Angular; thay đổi đồng bộ có thể được **gộp** trước khi loader được gọi.

**Muốn kiểm thử A đang chạy rồi mới đổi sang B, phải bảo đảm request A thực sự đã bắt đầu** trước khi cập nhật selectedId. Trong test dùng `TestBed.tick()` giữa hai thao tác, hoặc dùng cơ chế ổn định phù hợp với phiên bản Angular.

### 12.2. Trì hoãn debounce khác với hủy tức thì

Nếu selectedId không được đưa trực tiếp vào resource mà đi qua một nguồn Observable có `debounceTime(300)`, request cũ chỉ được thay thế **khi giá trị mới đi tới điểm điều phối**. Trong khoảng chờ, response cũ vẫn có thể hoàn tất trước khi hệ thống biết có yêu cầu mới.

Nếu UX cần đánh dấu lựa chọn đã đổi **ngay khi click**, Signal nguồn phải thể hiện sự lựa chọn tức thì; đừng chỉ cập nhật hiển thị theo một luồng debounce không có trạng thái stale rõ ràng.

### 12.3. Abort là yêu cầu hủy, không phải cam kết mọi công việc đều dừng

- Với `fetch(..., { signal: abortSignal })`, browser có khả năng abort request đang hoạt động.
- Với loader bọc một thư viện **bỏ qua abortSignal**, Promise cũ vẫn có thể resolve/reject.
- Với HTTP đã đến server, server có thể đã xử lý request dù client đã hủy.
- Với một thao tác ghi, hủy ở client không tự động rollback database.

Trong API đọc dữ liệu, tài nguyên cũ trở nên vô hiệu trên UI là điều đúng. Nhưng **không dùng resource tự hủy để gửi một lệnh thanh toán hoặc tạo đơn hàng mà bắt buộc phải hoàn thành**, nếu chưa thiết kế giao thức xử lý hủy/idempotency.

### 12.4. Phạm vi component so với service

`resource`, `httpResource`, `rxResource` cần scope sở hữu rõ ràng:

| Nơi tạo resource | Vòng đời dự kiến | Ghi chú |
| --- | --- | --- |
| Field initializer trong component | Gắn với component | Hợp lý cho màn hình chi tiết độc lập |
| Service được cung cấp trong component/route | Gắn với phạm vi feature | Có thể dùng chung cho các component con |
| Service singleton root | Có thể sống lâu hơn nhiều màn hình | Cần cân nhắc cache, user/tenant và hủy sau logout |
| Getter của template | Tạo lại không kiểm soát | Anti-pattern, dễ tạo request trùng |

Tạo resource **một lần theo chủ sở hữu**, sau đó để `params` phản ứng với thay đổi ID. Không tạo resource mới trong handler `choose` hoặc trong `computed`.

## 13. Phương án RxJS: `switchMap` và `toSignal` cho dự án chưa dùng resources

Không phải dự án Angular nào cũng đang dùng resource API. Cùng một bài toán A/B có thể được giải bằng một pipeline RxJS:

```ts
import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith, switchMap } from 'rxjs';

interface RecordDetail {
  id: string;
  title: string;
  revision: number;
}

type DetailState =
  | { kind: 'loading'; id: string; data: null }
  | { kind: 'ready'; id: string; data: RecordDetail }
  | { kind: 'error'; id: string; data: null; message: string };

@Component({
  selector: 'app-rxjs-detail',
  standalone: true,
  template: `
    <button (click)="selectedId.set('A')">A</button>
    <button (click)="selectedId.set('B')">B</button>

    @if (state().kind === 'loading') {
      <p>Đang tải {{ state().id }}</p>
    } @else if (state().kind === 'error') {
      <p role="alert">Không thể tải bản ghi.</p>
    } @else if (state().kind === 'ready') {
      <p>{{ state().data?.title }}</p>
    }
  `
})
export class RxjsDetailComponent {
  private readonly http = inject(HttpClient);

  readonly selectedId = signal('A');

  private readonly id$ = toObservable(this.selectedId);

  private readonly state$ = this.id$.pipe(
    switchMap(id =>
      this.http.get<RecordDetail>(
        '/api/records/' + encodeURIComponent(id)
      ).pipe(
        map((data): DetailState => ({
          kind: 'ready',
          id,
          data
        })),
        startWith({
          kind: 'loading',
          id,
          data: null
        } as DetailState),
        catchError(() => of<DetailState>({
          kind: 'error',
          id,
          data: null,
          message: 'Không thể tải bản ghi.'
        }))
      )
    )
  );

  readonly state = toSignal(this.state$, {
    initialValue: { kind: 'loading', id: 'A', data: null } as DetailState
  });
}
```

### 13.1. Cơ chế chống race của RxJS

Khi `id$` phát B, `switchMap` unsubscribe inner Observable của A. `HttpClient` thường dọn request phía client khi unsubscribe. Một callback cũ thuộc subscription đã bị hủy không được chuyển tiếp như kết quả mới.

`catchError` ở **trong mỗi inner HTTP** để lỗi A không làm chết cả luồng ID. `toSignal` subscribe pipeline một lần trong injection context của component và dọn khi component bị hủy.

### 13.2. Khác biệt giữa resource và RxJS pipeline

| Tiêu chí | `resource/httpResource/rxResource` | `toObservable + switchMap + toSignal` |
| --- | --- | --- |
| Khai báo tải theo Signal | Trực tiếp qua params/request | Qua cầu nối Observable |
| Trạng thái tải/lỗi | API resource cung cấp sẵn | Tự mô hình hóa union trạng thái |
| Hủy yêu cầu khi ID mới đến | Resource điều phối lượt đang hoạt động | `switchMap` unsubscribe inner |
| Refetch cùng ID | `reload()` | Cần refresh trigger trong Observable |
| Tác vụ bất đồng bộ phức tạp | Tùy khả năng resource/stream | RxJS có nhiều operator/time/concurrency |
| Kiểm thử | Deferred Promise hoặc HTTP testing | `TestScheduler`, `Subject`, HTTP testing |

Không nhất thiết phải chuyển toàn bộ ứng dụng sang resource nếu RxJS hiện tại đã đúng và có kiểm thử rõ. Mục tiêu là **luồng tải chỉ nhận kết quả phù hợp với ý định hiện hành**.

### 13.3. NgRx: đừng để action cũ ghi đè dữ liệu đang chọn

Với NgRx Effect xử lý action `selectedRecord({ id })`:

```ts
loadSelected$ = createEffect(() =>
  this.actions$.pipe(
    ofType(RecordActions.selected),
    switchMap(({ id }) =>
      this.api.getById(id).pipe(
        map(detail =>
          RecordActions.loaded({ id, detail })
        ),
        catchError(() =>
          of(RecordActions.loadFailed({ id }))
        )
      )
    )
  )
);
```

Giả định `RecordActions`/`api` là code ứng dụng đã định nghĩa. `switchMap` biểu diễn chính sách chỉ tải lựa chọn mới nhất. Khi state được cập nhật từ nhiều effect hoặc nhiều request độc lập, reducer nên có logic đối chiếu request ID/generation phù hợp để tránh ghi đè ngoài ý muốn.

Nếu tác vụ là **lưu mọi thay đổi** hay **giao dịch** chứ không phải đọc record đang chọn, `switchMap` có thể không đúng. Chọn `concatMap`/`mergeMap`/`exhaustMap` theo chính sách nghiệp vụ.

## 14. Bộ tình huống kiểm thử tối thiểu và các anti-pattern

### 14.1. Ma trận test

| Ca | Trình tự | Bất biến cần xác nhận |
| --- | --- | --- |
| Thành công thông thường | Chọn A, A trả thành công | UI hiển thị A |
| Đổi nhanh hai ID | Chọn A, chọn B, **B trả rồi A trả** | UI cuối là B |
| Hủy transport | A đang chờ, đổi B | AbortSignal A hoặc `TestRequest.cancelled` là true |
| A lỗi muộn | Chọn A, chọn B, B thành công, A reject | UI không chuyển sang lỗi A |
| B lỗi thật | Chọn A, chọn B, B trả 503 | UI báo lỗi B, không hiện A như B |
| A → B → A | A#1 chậm, B#2, A#3 thành công, A#1 về cuối | UI giữ kết quả A#3, không nhận A#1 |
| Không có ID | params trả undefined | `idle`, không gọi loader |
| Reload cùng ID | B thành công, nhấn reload | Có lượt B mới; UI biểu diễn `reloading` phù hợp |
| Hủy component | Request đang chờ, fixture destroy | Request/loader thuộc scope được dọn |
| Response sai hợp đồng | GET B nhưng body có id A | Báo lỗi dữ liệu, không nhận như B |
| Nhiều component cùng xem | Mỗi component có request/resource riêng hoặc shared service | Số request theo đúng chính sách chia sẻ |
| Chuyển người dùng | ID giống nhau nhưng scope dữ liệu đổi | Không dùng cache dữ liệu riêng tư từ phiên trước |

### 14.2. Các anti-pattern cần loại bỏ

1. **Mọi Promise hoàn thành đều gọi `displayed.set(result)`** mà không có cơ chế chống stale.
2. **Chỉ so sánh `response.id === selectedId()`** và bỏ qua tình huống A → B → A với hai lượt A khác nhau.
3. **Giữ snapshot ID của lần tạo component** trong closure thay vì dùng `params` hoặc Observable input.
4. **Tạo resource mới trong getter/template/`computed`** mỗi lần render, gây request trùng và vòng đời không rõ.
5. **Không truyền `abortSignal` vào API fetch** dù loader hỗ trợ nhận nó; request cũ có thể tiếp tục tiêu tốn tài nguyên.
6. **Coi abort là rollback giao dịch**; server có thể đã xử lý tác vụ ghi.
7. **Đọc `resource.value()` không bảo vệ khi `status() === 'error'`**; có thể throw khi đọc.
8. **Coi `reloading` giống hoàn toàn `loading` do đổi ID**; có thể vô tình hiển thị record cũ dưới nhãn ID mới.
9. **Test với delay mạng thật rồi khẳng định không có race**; cần điều khiển thứ tự response bằng deferred Promise hoặc HTTP testing.
10. **Cố `flush` một request đã bị hủy trong `HttpTestingController`** để mô phỏng phản hồi đến muộn; đây không phải cách kiểm tra đúng của backend HTTP giả.
11. **Ẩn lỗi mạng bằng `[]` hoặc object trống** khiến không phân biệt response hợp lệ với thất bại.
12. **Giữ hai state có quyền ghi cho cùng kết quả** (resource và một Signal copy), tạo thêm ranh giới đồng bộ lỗi.

### 14.3. Checklist trước khi kết luận đã xử lý race

- [ ] Cả A và B đều **đã bắt đầu request** trước khi điều khiển thứ tự phản hồi.
- [ ] B thực sự trả thành công **trước** A trong test deferred.
- [ ] Có assertion **giữa chừng** sau B, không chỉ assertion ở cuối.
- [ ] A trả muộn và có assertion UI **vẫn là B**.
- [ ] Kiểm tra `abortSignal` hoặc `cancelled` một cách độc lập.
- [ ] Trạng thái `loading/error/resolved` không bị request cũ thay đổi.
- [ ] Có ít nhất một test A → B → A để phát hiện guard dựa trên ID quá yếu.
- [ ] Không dựa vào `sleep` hoặc mạng thật để tạo race.
- [ ] Code production có owner/lifecycle và teardown rõ.
- [ ] Không dùng cơ chế auto-cancel cho lệnh ghi bắt buộc hoàn tất.

## 15. Bài tập thực hành

Xây màn hình **Chi tiết khóa học** trong Angular. Người dùng có thể đổi nhanh giữa hai ID:

- `courseId = 'C101'`: “Angular Signals”, phiên bản dữ liệu `revision = 1`.
- `courseId = 'C202'`: “RxJS nâng cao”, phiên bản dữ liệu `revision = 3`.

API giả định:

```text
GET /api/courses/C101
→ { "id": "C101", "title": "Angular Signals", "revision": 1 }

GET /api/courses/C202
→ { "id": "C202", "title": "RxJS nâng cao", "revision": 3 }
```

Dữ kiện thí nghiệm **độc lập với thời gian thực**:

- Lần chọn C101 đầu tiên tạo request #1 nhưng chưa hoàn tất.
- Người dùng chọn C202 tạo request #2.
- Request #2 trả dữ liệu C202 **trước** request #1.
- Request #1 về muộn (trong thí nghiệm deferred Promise, nó cố tình bỏ qua tín hiệu abort).
- Sau đó người dùng có thể chọn C101 lần nữa để khởi tạo **request #3**.

### 15.1. Yêu cầu

1. Viết một phiên bản **cố tình sai** dùng `async/await` và một `displayed = signal(...)` để minh họa C101 cũ ghi đè C202 mới.
2. Viết lại bằng `resource({ params, loader })` đọc `selectedCourseId()` và truyền `abortSignal` vào `fetch`; điều kiện không có ID phải đưa resource về `idle`.
3. Hiển thị `loading`, `resolved`, `error` trên template; chỉ đọc `value()` khi resource có giá trị.
4. Viết test deferred Promise: khởi động C101, chuyển C202, **resolve C202 trước**, assert C202, sau đó **resolve C101**, assert vẫn C202.
5. Kiểm tra `abortSignal.aborted` của request C101 sau khi đổi ID.
6. Viết biến thể `httpResource` với `HttpTestingController`: khẳng định request C101 bị `cancelled` và request C202 được `flush` thành công; **không flush request đã hủy**.
7. Viết test C101 → C202 → C101: response của C101 lần đầu không được ghi đè response C101 lần thứ hai.
8. Thêm nút “Tải lại” dùng `resource.reload()`; phân biệt `reloading` cùng ID với `loading` khi đổi ID.
9. Giải thích vì sao không áp dụng trực tiếp auto-cancel của resource cho `POST /api/payments` hoặc `POST /api/orders` mà không có hợp đồng nghiệp vụ.
10. Nếu codebase dùng RxJS/NgRx, mô tả cách dùng `switchMap` hoặc request token để bảo vệ cùng bất biến.

### 15.2. Tự đối chiếu kỳ vọng

| Bước | Lựa chọn đang có | Request có hiệu lực | Kết quả UI đúng |
| --- | --- | --- | --- |
| Bắt đầu | C101 | #1 | Đang tải C101 |
| Chọn C202 | C202 | #2 | Đang tải C202; #1 bị thay |
| #2 trả trước | C202 | #2 | “RxJS nâng cao”, revision 3 |
| #1 trả sau | C202 | #2 | **Vẫn “RxJS nâng cao”**, revision 3 |
| Chọn lại C101 | C101 | #3 | Tải C101 theo lượt mới |
| #3 thành công | C101 | #3 | “Angular Signals”, kết quả lượt #3 |
| #1 cũ bất ngờ trả cuối | C101 | #3 | **Giữ dữ liệu #3**, không nhận #1 |

Nếu chương trình quay lại hiển thị C101 ngay sau khi #1 trả muộn trong giai đoạn đang chọn C202, đó là race. Nếu chương trình nhận #1 sau khi đã có #3 mới dù cùng ID C101, đó là race **theo lượt request**. Cả hai phải bị loại bỏ.

**Điều kiện hoàn thành bài tập:** thí nghiệm A/B có thể chạy nhiều lần với cùng thứ tự response, cho cùng kết quả; không dựa vào delay mạng thật; kiểm tra trạng thái lẫn cancellation và xác định rõ phạm vi sở hữu của resource.

## Ghi nhớ

- **Thứ tự chọn ID không bảo đảm thứ tự phản hồi.** A được gửi trước vẫn có thể trả sau B.
- **Đúng dữ liệu hiện hành không chỉ là đúng ID, mà còn đúng lượt request.** A → B → A là phép thử quan trọng cho các guard quá đơn giản.
- **`resource({ params, loader })`** nối Signal tham số với thao tác tải; `abortSignal` giúp hủy lượt cũ khi params đổi. `httpResource` và `rxResource` kết nối tương ứng với HTTP và Observable.
- **Abort và chống stale là hai thuộc tính riêng.** Dùng deferred Promise bỏ qua abort để kiểm tra phản hồi lỗi thời; dùng `HttpTestingController` để kiểm tra hủy HTTP.
- **`value()` cần được bảo vệ khi lỗi.** Dùng `hasValue()`, `isLoading()`, `error()` và `status()` đúng ngữ nghĩa; phân biệt tải ID mới và reload cùng ID.
- **Đừng dùng resource auto-cancel cho mutation bắt buộc hoàn tất.** Hủy phía client không bảo đảm server rollback.
- **RxJS `switchMap`, `toSignal` và NgRx Effects** có thể giải quyết cùng bài toán theo kiến trúc khác, miễn là kết quả từ yêu cầu lỗi thời không được ghi đè state hiện tại.
- **Kiểm thử race phải có chủ đích:** B trả trước, A trả sau, assert ở cả hai thời điểm, và bổ sung test A → B → A để bảo vệ tính đúng đắn theo phiên yêu cầu.

## Tài liệu tham khảo

- [Angular — Async reactivity with resources](https://angular.dev/guide/signals/resource): `resource`, `params`, `loader`, `abortSignal`, `reload` và trạng thái.
- [Angular — Reactive data fetching with httpResource](https://angular.dev/guide/http/http-resource): tích hợp `HttpClient`, hủy request cũ và kiểm thử HTTP.
- [Angular — rxResource API](https://angular.dev/api/core/rxjs-interop/rxResource): dùng nguồn Observable với mô hình Resource.
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing): cách dùng `HttpTestingController` để kiểm thử request mà không phụ thuộc mạng.
