# Trả về undefined từ params để hoãn truy vấn khi thiếu mã bản ghi

Một màn hình Angular thường được tạo **trước khi biết mã bản ghi cần tải**. Chẳng hạn, component chi tiết hồ sơ chờ `recordId` từ route, một biểu mẫu chờ người dùng chọn sản phẩm, hoặc màn hình đơn hàng chờ kết quả xác định mã đơn hiện hành. Nếu bắt đầu HTTP ngay khi ID chưa hợp lệ, ứng dụng có thể gửi đường dẫn `/api/records/undefined`, tạo lỗi 404 giả, hoặc hiển thị trạng thái *đang tải* dù không có truy vấn hợp lệ nào.

Với API **`resource`** của Angular Signals, cách diễn đạt đúng là:

> **Nếu chưa có mã bản ghi, hàm `params` trả về chính giá trị `undefined`. Angular sẽ không gọi `loader` và resource chuyển sang trạng thái `'idle'`.**

```ts
import { resource, signal } from '@angular/core';

interface RecordDto {
  id: string;
  title: string;
}

const selectedId = signal<string | undefined>(undefined);

const record = resource({
  params: () => {
    const id = selectedId()?.trim();
    return id ? { id } : undefined;
  },
  loader: async ({ params, abortSignal }): Promise<RecordDto> => {
    const response = await fetch(
      '/api/records/' + encodeURIComponent(params.id),
      { signal: abortSignal }
    );

    if (!response.ok) {
      throw new Error('Không tải được bản ghi: HTTP ' + response.status);
    }

    return (await response.json()) as RecordDto;
  }
});
```

Đoạn trên phải được tạo **trong Angular injection context** (ví dụ property của component/service) hoặc được cung cấp `injector` thích hợp; khi tách thành hàm độc lập cần chú ý điều kiện này.

Bài thuộc chương **Tải dữ liệu với Signals** của module `ANGULAR_REACTIVE_PROGRAMMING`, tập trung tổ chức **trạng thái và luồng sự kiện bằng Signals, RxJS và NgRx**, phân biệt đồng bộ/bất đồng bộ, quản lý vòng đời tải dữ liệu, hủy yêu cầu cũ và kiểm thử chuyển trạng thái. Đây là bài về **điều kiện được phép bắt đầu một truy vấn**, không phải kỹ thuật tự động gọi lại mọi API.

## 1. Tình huống nghiệp vụ: thiếu ID là trạng thái hợp lệ

Hình dung một component hiện chi tiết hồ sơ:

1. Trang mở, chưa có `recordId` hoặc route chưa cung cấp ID.
2. Người dùng chọn `R01`, yêu cầu GET `/api/records/R01` được phép bắt đầu.
3. Trong lúc R01 đang tải, người dùng chuyển sang `R02`. R01 không còn là request hiện hành.
4. Người dùng bỏ chọn bản ghi. Tại thời điểm này **không còn ID nào để tải**.
5. Sau đó người dùng lại chọn `R03`, truy vấn tiếp tục bình thường.

Không nên ánh xạ tất cả các bước thành `loading`. Một state machine gọn:

```text
ID:        undefined        R01              R02        undefined        R03
           |                |                |          |                |
params:    undefined       {id:'R01'}        {id:'R02'} undefined       {id:'R03'}
           |                |                |          |                |
resource:  idle         loading→resolved  loading...     idle         loading→resolved
           |                |                |          |                |
loader:    KHÔNG CHẠY     GET /R01          GET /R02    KHÔNG CHẠY       GET /R03

Nếu ID đổi khi request cũ còn chạy: resource báo hủy lượt cũ;
loader cần tôn trọng abortSignal để hủy công việc hỗ trợ abort.
```

**`idle` không phải lỗi.** Nó biểu thị *chưa có tham số hợp lệ để tiến hành truy vấn*. HTTP 404, lỗi mạng hay lỗi phân quyền xảy ra sau khi loader đã chạy là các trạng thái khác.

Không nên biến `undefined` thành chuỗi `'undefined'` hoặc `'null'` trong URL chỉ để “đảm bảo luôn có URL”. Hãy bảo vệ điều kiện đầu vào **trước khi loader chạy**.

## 2. `resource` gồm những phần nào?

`resource` giúp đưa dữ liệu bất đồng bộ về giao diện Signal. Hai cấu hình cốt lõi:

| Thành phần | Trách nhiệm | Có chạy khi chưa có ID? |
|---|---|---|
| `params: () => ...` | Tính **tham số truy vấn** từ Signal nguồn; được theo dõi reactive | Có, để xác định ID hiện tại |
| `loader: ({ params, abortSignal, previous }) => ...` | Chạy công việc bất đồng bộ cho **một params hợp lệ** | **Không**, nếu `params` trả về `undefined` |
| `value()` | Signal chứa dữ liệu hiện tại khi có giá trị hợp lệ | Có thể chưa có giá trị |
| `status()` | Signal mô tả `idle/loading/resolved/error/...` | Có, dùng để phân nhánh UI |
| `isLoading()` | Cho biết lượt tải/reload đang hoạt động | `false` khi `idle` |
| `error()` | Cho biết lỗi của loader khi ở trạng thái lỗi | Không phải dấu hiệu “ID rỗng” |
| `hasValue()` | Kiểm tra và thu hẹp kiểu trước khi đọc giá trị | `false` khi thiếu dữ liệu thông thường |

Callback `loader` nhận một object chứa:

- **`params`**: giá trị hợp lệ do hàm `params` tạo ra, **không phải `undefined`** khi loader được gọi đúng theo contract.
- **`abortSignal`**: tín hiệu để một hoạt động đang chạy biết rằng lượt tải đã bị hủy do tham số đổi hoặc resource bị dọn.
- **`previous.status`**: trạng thái của resource trước lần tải này; hữu ích cho một số quyết định, nhưng không nên dùng để suy diễn ID cũ còn hợp lệ.

Từ đây có một nguyên tắc thiết kế:

**Hàm `params` trả lời “có truy vấn hợp lệ hay không?”; `loader` trả lời “tải dữ liệu cho truy vấn hợp lệ ấy bằng cách nào?”.**

Không chuyển việc kiểm tra ID vào `loader` rồi vẫn gửi một request rỗng, trừ khi API của ứng dụng thật sự có ý nghĩa cho trường hợp không có ID.

## 3. Quy tắc chính xác: phải trả về `undefined` từ chính hàm `params`

Đây là trung tâm của bài. Xét các cách viết:

```ts
import { resource, signal } from '@angular/core';

const recordId = signal<string | undefined>(undefined);

// ĐÚNG: khi thiếu ID, toàn bộ kết quả params là undefined.
const good = resource({
  params: () => {
    const id = recordId()?.trim();
    return id ? { id } : undefined;
  },
  loader: async ({ params }) => loadRecord(params.id)
});
```

Trong code trên, `loadRecord(id)` là hàm bất đồng bộ giả định đã có trong data-access layer và trả `Promise<RecordDto>`. Khi `recordId()` trả `undefined` hoặc chuỗi rỗng/blank, `loader` không được gọi.

### 3.1. Sai: một object chứa field `undefined` vẫn là object

```ts
// SAI nếu mục tiêu là hoãn truy vấn khi ID thiếu.
const wrong = resource({
  params: () => ({ id: recordId() }),
  loader: async ({ params }) =>
    loadRecord(String(params.id))
});
```

Khi `recordId() === undefined`, giá trị trả về là:

```ts
{ id: undefined } // Một object thực sự tồn tại!
```

Nó **không phải** chính `undefined`. Vì vậy Angular nhìn thấy một tham số có định nghĩa và có thể gọi loader, khiến code gọi `loadRecord('undefined')`. Việc loader tiếp tục biến `undefined` thành chuỗi chỉ làm lỗi khó thấy hơn.

Sửa:

```ts
params: () => {
  const id = recordId();
  return id === undefined ? undefined : { id };
}
```

Nếu thêm quy tắc bỏ ID trắng, dùng `trim()` như ví dụ đầy đủ.

### 3.2. Sai: `null` và `''` không đồng nhất với `undefined`

```ts
const id = signal<string | null>(null);

// Không nên coi đây là "skip" mà không chuẩn hóa:
params: () => id()
// Giá trị trả về có thể là null, không phải undefined.

params: () => ({ id: id() })
// Luôn trả object, kể cả { id: null }.
```

Contract đặc biệt được Angular ghi rõ là **`params` trả `undefined`**. Nếu ứng dụng dùng `null`, `''`, chuỗi toàn khoảng trắng hoặc sentinel `'none'` để biểu thị chưa chọn, hãy **chuẩn hóa** về `undefined` trước khi giao cho resource.

```ts
function normalizeRecordId(raw: string | null | undefined) {
  const id = raw?.trim();
  return id ? id : undefined;
}

params: () => {
  const id = normalizeRecordId(recordId());
  return id === undefined ? undefined : { id };
}
```

### 3.3. Mã số `0` có thể là ID hợp lệ

Không áp dụng `if (!id)` cho mọi kiểu ID:

```ts
import { signal } from '@angular/core';

const numericId = signal<number | null>(0);

// 0 là ID hợp lệ theo giả định bài toán.
const numericParams = () => {
  const id = numericId();
  return id === null ? undefined : { id };
};
```

Nếu viết `return id ? { id } : undefined` cho số, số `0` sẽ bị coi là thiếu. **Điều kiện hợp lệ phải do domain quyết định**, không chỉ dựa vào truthiness.

### 3.4. `undefined` trong loader **không** tương đương skip

```ts
// Không đúng nếu muốn resource ở idle khi thiếu ID:
const wrongAgain = resource({
  params: () => ({ id: recordId() }),
  loader: async ({ params }) => {
    if (!params.id) return undefined;
    return loadRecord(params.id);
  }
});
```

Ở đây **loader vẫn được gọi**. Nó có thể resolve với `undefined` như **kết quả của một lượt tải**, thay vì resource không tạo lượt tải. Đây là khác biệt giữa **điều kiện khởi động request** và **dữ liệu của request**.

Đối với bài toán hoãn truy vấn, kiểm tra phải ở **`params`**, không đặt chốt chặn duy nhất trong loader.

## 4. Bảng trạng thái: `idle`, `loading`, `resolved` và `error`

Resource cung cấp các Signal trạng thái để template hiển thị đúng ngữ nghĩa. Không nên chỉ dùng điều kiện `if (!record.value())` rồi kết luận “đang tải” — vì dữ liệu chưa có có thể do **chưa có ID**, đang tải, bị lỗi hoặc API trả một giá trị rỗng hợp lệ.

| `status()` | Ý nghĩa điển hình | Cách hiển thị |
|---|---|---|
| `'idle'` | `params` không cung cấp truy vấn hợp lệ (ví dụ `undefined`) | “Chọn một bản ghi để xem” |
| `'loading'` | Có params mới, loader đang chạy | Spinner hoặc skeleton |
| `'resolved'` | Loader hoàn tất với dữ liệu | Chi tiết bản ghi |
| `'error'` | Loader thất bại | Thông báo lỗi, retry khi hợp lý |
| `'reloading'` | Đang tải lại theo `reload()`, có thể giữ giá trị trước đó | Dữ liệu cũ với nhãn “đang cập nhật” |
| `'local'` | Giá trị resource được đặt cục bộ qua API ghi | Hiển thị state local theo chính sách |

Các trạng thái trên phản ánh API Angular hiện đại. Với `resource` không cấu hình `defaultValue`, khi chưa có kết quả hợp lệ `value()` thường là `undefined`; **khi trạng thái `error`, việc đọc trực tiếp `value()` có thể ném lỗi**. Vì vậy nên dùng `status()` và `hasValue()` để bảo vệ truy cập.

Ví dụ dẫn xuất an toàn:

```ts
import { computed, resource, signal } from '@angular/core';

interface RecordDto {
  id: string;
  title: string;
}

const id = signal<string | undefined>(undefined);

const record = resource({
  params: () => id(),
  loader: async ({ params, abortSignal }): Promise<RecordDto> => {
    const response = await fetch(
      '/api/records/' + encodeURIComponent(params),
      { signal: abortSignal }
    );
    if (!response.ok) throw new Error('HTTP ' + response.status);
    return (await response.json()) as RecordDto;
  }
});

const title = computed(() =>
  record.hasValue()
    ? record.value().title
    : 'Chưa có dữ liệu bản ghi'
);
```

`hasValue()` vừa kiểm tra có giá trị phù hợp, vừa giúp TypeScript thu hẹp kiểu. Khi cần thông báo cụ thể, vẫn phải đọc `record.status()`: nhãn chung ở ví dụ trên không phân biệt `idle` và `error`.

### 4.1. Không nhầm “không có ID” với HTTP 404

- **Thiếu ID** → `params` trả `undefined` → `idle`, **không có HTTP request**.
- **ID hợp lệ nhưng không tồn tại trên server** → loader chạy và GET có thể trả `404` → `error` hoặc lỗi nghiệp vụ được ánh xạ theo contract.
- **API trả object có danh sách rỗng** → `resolved` với dữ liệu hợp lệ.
- **Người dùng đổi ID khi request đang chạy** → một vòng tải khác, không mặc định coi là lỗi tải hiện tại.

Phân biệt các trạng thái này giúp UI không hiển thị “Không tìm thấy bản ghi” ngay khi người dùng chưa chọn gì.

### 4.2. `defaultValue` không thay thế điều kiện skip

`defaultValue` có thể cung cấp giá trị dự phòng cho resource khi dữ liệu server chưa sẵn sàng. Nhưng nó **không tự ngăn loader chạy** và không quyết định `params` đã hợp lệ hay chưa.

Đừng dùng một object giả `{ id: '', title: '' }` làm “bản ghi” để thay nhu cầu thể hiện `idle`. Nếu muốn placeholder, hãy dùng UI theo `status()`; còn dữ liệu fallback cần hợp đồng nghiệp vụ tường minh.

## 5. Ví dụ Angular đầy đủ: Input Signal chưa có ID

Một standalone component nhận mã bản ghi từ parent:

- `recordId` có thể thiếu lúc component khởi tạo.
- Khi ID vắng mặt hoặc toàn khoảng trắng, không gọi API.
- Khi có ID, tự tải.
- Khi ID đổi, request cũ được báo abort.
- OnPush template phân biệt `idle/loading/error/resolved`.
- Có nút “Tải lại” chỉ dùng khi ID hợp lệ.

```ts
import {
  ChangeDetectionStrategy, Component, computed, input, resource
} from '@angular/core';

interface RecordDto {
  id: string;
  title: string;
  owner: string;
}

@Component({
  selector: 'app-record-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section aria-label="Chi tiết bản ghi">
      @switch (record.status()) {
        @case ('idle') {
          <p>Hãy chọn một bản ghi để xem chi tiết.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải bản ghi...</p>
        }
        @case ('error') {
          <p role="alert">Tải thất bại: {{ record.error()?.message }}</p>
        }
        @default {
          @if (record.hasValue()) {
            <h2>{{ record.value().title }}</h2>
            <p>Người phụ trách: {{ record.value().owner }}</p>

            @if (record.isLoading()) {
              <p role="status">Đang làm mới...</p>
            }
          }
        }
      }

      <button type="button"
              [disabled]="!canReload()"
              (click)="reload()">
        Tải lại
      </button>
    </section>
  `
})
export class RecordDetailComponent {
  // Parent có thể chưa truyền ID; điều này được coi là hợp lệ.
  readonly recordId = input<string | undefined>();

  readonly record = resource({
    params: () => {
      const normalized = this.recordId()?.trim();
      return normalized ? { id: normalized } : undefined;
    },

    loader: async ({ params, abortSignal }): Promise<RecordDto> => {
      const response = await fetch(
        '/api/records/' + encodeURIComponent(params.id),
        { signal: abortSignal }
      );

      if (!response.ok) {
        throw new Error('Mã ' + params.id + ': HTTP ' + response.status);
      }

      return (await response.json()) as RecordDto;
    }
  });

  readonly canReload = computed(
    () => this.record.status() !== 'idle' && !this.record.isLoading()
  );

  reload(): void {
    if (!this.canReload()) return;
    this.record.reload();
  }
}
```

*Đây là ví dụ API minh họa.* Ứng dụng phải có endpoint GET đúng contract `RecordDto`; API có thể yêu cầu authentication/authorization. Ví dụ dùng `fetch` vì `resource` nhận **Promise loader** và hỗ trợ truyền `abortSignal` trực tiếp. Nếu dự án cần Angular `HttpClient` interceptors, cân nhắc `rxResource` hoặc `httpResource` ở phần sau.

### 5.1. Vì sao property initializer có thể dùng `input()` và `resource()`?

Hai API được tạo trong ngữ cảnh xây dựng component Angular. `recordId` là một Input Signal; `params` đọc `recordId()` như dependency reactive. Khi parent thay input, `params` được xác định lại mà không cần `ngOnChanges` thủ công.

**Không gọi `resource(...)` trong template hoặc trong một `computed` mỗi khi change detection chạy.** Resource là một đối tượng quản lý công việc/vòng đời, nên cần được tạo **một lần ở owner thích hợp**.

### 5.2. Tại sao template dùng `status` thay vì chỉ `value`?

Nếu ID chưa có, câu đúng là “Hãy chọn bản ghi”, không phải “Đang tải” hoặc “Không tìm thấy”. `status() === 'idle'` là một tín hiệu trực tiếp, có thể kiểm thử.

Nếu API lỗi, đọc `record.value()` khi `status === 'error'` có thể ném lỗi; truy cập trong nhánh đã được bảo vệ bằng `hasValue()` là cách an toàn.

### 5.3. `reload()` không phải cách sửa ID trống

`reload()` yêu cầu tải lại cho **params hiện hành**. Nó không biến `undefined` thành ID hợp lệ. Trong trạng thái `idle`, `reload()` có thể trả `false` vì không có truy vấn để tải.

Một nút “Tải lại” nên bị vô hiệu hóa hoặc không có tác dụng khi chưa chọn bản ghi. Đừng dùng reload để tạo một request `/api/records/undefined`.

## 6. Dòng thời gian khi mã bản ghi thay đổi

Giả sử component được giữ nguyên instance và Input Signal lần lượt nhận:

```text
t0: recordId = undefined
t1: recordId = 'R01'
t2: recordId = 'R02'   (R01 còn đang tải)
t3: recordId = '   '
t4: recordId = 'R03'
```

Kỳ vọng:

| Thời điểm | Giá trị `params` | Hành vi |
|---|---|---|
| `t0` | `undefined` | `idle`; loader không chạy |
| `t1` | `{ id: 'R01' }` | Bắt đầu GET R01 |
| `t2` | `{ id: 'R02' }` | Lượt R01 bị báo hủy; bắt đầu GET R02 |
| `t3` | `undefined` | Không tạo GET cho ID rỗng; resource về `idle`; lượt R02 đang chạy được báo hủy |
| `t4` | `{ id: 'R03' }` | Bắt đầu GET R03 |

Giả định mỗi lần thay đổi đều được hệ thống reactive xử lý trước lần thay đổi tiếp theo. Trong thực tế, nhiều cập nhật Signal rất sát nhau có thể được gom trong một lượt đồng bộ, nên **không dựa vào số lần loader chạy để ghi nhận mọi click**.

Điểm quan trọng là **trạng thái hợp lệ cuối**: một ID rỗng không được tạo request.

### 6.1. Thay đổi params không phải retry và không phải queue

Đổi R01 → R02 diễn đạt rằng **R02 là truy vấn mới có thẩm quyền cho view hiện tại**. Resource quản lý một lượt load theo params hiện tại và thông báo abort cho request cũ đang hoạt động. Nó không xếp hàng R01 để tiếp tục hiển thị sau R02, cũng không mặc định retry lỗi mạng mãi.

Nếu nghiệp vụ yêu cầu **mọi lệnh phải chạy đủ** (ví dụ ghi log hoặc thanh toán), không đặt chúng vào một `resource` đọc dữ liệu theo ID rồi hy vọng công việc cũ được giữ. Dùng luồng command và chính sách concurrency phù hợp.

### 6.2. `abortSignal` cần được loader sử dụng

`resource` cung cấp `abortSignal` để thông báo một lượt tải đã lỗi thời/bị dọn. Với `fetch`:

```ts
loader: async ({ params, abortSignal }): Promise<RecordDto> => {
  const response = await fetch(
    '/api/records/' + encodeURIComponent(params.id),
    { signal: abortSignal }
  );
  if (!response.ok) throw new Error('HTTP ' + response.status);
  return (await response.json()) as RecordDto;
}
```

Nếu bỏ `{ signal: abortSignal }`, Angular vẫn có thể đánh dấu lượt tải cũ là không còn hiện hành, nhưng **Promise/fetch thực tế không tự ngừng hoạt động chỉ vì bạn ngừng quan tâm kết quả**. Hủy subscription và hủy công việc mạng là hai tầng khác nhau.

Ngay cả khi HTTP request bị abort ở browser, backend có thể đã nhận và vẫn xử lý. `resource` được thiết kế chủ yếu cho **read operations**, không nên dùng loader để thực hiện một lệnh có tác dụng phụ quan trọng như tạo đơn/thu tiền vì request có thể bị hủy theo vòng đời view.

## 7. Chuẩn hóa ID trước khi tạo params

Một hàm nhỏ sẽ hữu ích nếu ID đến từ nhiều nguồn:

```ts
function normalizeId(value: string | null | undefined): string | undefined {
  const normalized = value?.trim();

  return normalized && normalized.length > 0
    ? normalized
    : undefined;
}
```

Các ca:

| Đầu vào | `normalizeId(...)` | Có query? |
|---|---|---|
| `undefined` | `undefined` | Không |
| `null` | `undefined` | Không |
| `''` | `undefined` | Không |
| `'   '` | `undefined` | Không |
| `' R01 '` | `'R01'` | Có |
| `'R01'` | `'R01'` | Có |
| `'0'` | `'0'` | Có nếu domain cho phép |

Dùng trong resource:

```ts
const details = resource({
  params: () => {
    const id = normalizeId(recordId());
    return id === undefined ? undefined : { id };
  },
  loader: ({ params, abortSignal }) =>
    fetchRecord(params.id, abortSignal)
});
```

`fetchRecord(id, signal)` trong ví dụ là hàm data-access giả định trả `Promise<RecordDto>`, đã truyền abort signal xuống vận chuyển.

**Không tự áp đặt `trim` trong mọi domain.** Ví dụ mã ký tự có khoảng trắng ở đầu/cuối là giá trị có nghĩa thì chính sách hợp lệ phải khác. Quan trọng là hàm `params` phản ánh **điều kiện nghiệp vụ** và trả `undefined` đúng lúc chưa được phép tải.

### 7.1. Đơn giản hóa params thành chuỗi ID

Với loader chỉ cần ID, bạn có thể trả **chính chuỗi** thay vì object:

```ts
const user = resource({
  params: () => normalizeId(recordId()),
  loader: async ({ params: id, abortSignal }): Promise<RecordDto> => {
    const response = await fetch(
      '/api/records/' + encodeURIComponent(id),
      { signal: abortSignal }
    );
    if (!response.ok) throw new Error('HTTP ' + response.status);
    return (await response.json()) as RecordDto;
  }
});
```

Cách này giúp type inference xác định `params` của loader là **`string` đã được loại trừ `undefined`**. Còn khi có nhiều tham số như `id`, `locale`, `includeHistory`, object có tên field rõ ràng hơn.

### 7.2. Tránh tạo tham số mới không cần thiết

`params` là một reactive computation. Nếu một Signal không liên quan bị đọc trong `params`, thay đổi Signal đó có thể kích hoạt lại việc xác định request. Chỉ đọc những Signal thật sự quyết định **danh tính/điều kiện truy vấn**.

```ts
// Chỉ ID quyết định request:
params: () => normalizeId(recordId())

// Không nên thêm một Signal theme vào params nếu
// theme không hề ảnh hưởng kết quả API.
```

Khi đối tượng tham số được tạo mới trên các lần tính, identity của object cũng có thể là một yếu tố khiến resource nhận thấy request khác. Với ID đơn, trả chuỗi chuẩn hóa thường dễ suy luận. Nếu cần object, cân nhắc làm tham số ổn định và tránh thêm field vô nghĩa.

## 8. Route ID: trang có thể chưa có tham số và component có thể được tái sử dụng

Một component route `/records/:id` có thể được tạo ở thời điểm `id` chưa có, hoặc cùng instance được dùng khi đi từ R01 sang R02. Đừng dựa vào `ngOnDestroy` để xử lý thay đổi ID vì component có thể **không bị destroy** lúc param đổi.

`ActivatedRoute.paramMap` là Observable phát giá trị route; ta chuyển nó thành Signal rồi dùng Signal đó trong `params`:

```ts
import {
  ChangeDetectionStrategy, Component, inject, resource
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { map } from 'rxjs';

interface RecordDto {
  id: string;
  title: string;
}

@Component({
  selector: 'app-record-route',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @switch (record.status()) {
      @case ('idle') {
        <p>URL chưa có mã bản ghi hợp lệ.</p>
      }
      @case ('loading') {
        <p>Đang tải chi tiết...</p>
      }
      @case ('error') {
        <p role="alert">Không tải được bản ghi.</p>
      }
      @default {
        @if (record.hasValue()) {
          <h1>{{ record.value().title }}</h1>
        }
      }
    }
  `
})
export class RecordRouteComponent {
  private readonly route = inject(ActivatedRoute);

  readonly routeId = toSignal(
    this.route.paramMap.pipe(
      map(params => params.get('id'))
    ),
    { initialValue: this.route.snapshot.paramMap.get('id') }
  );

  readonly record = resource({
    params: () => {
      const id = this.routeId()?.trim();
      return id ? { id } : undefined;
    },
    loader: async ({ params, abortSignal }): Promise<RecordDto> => {
      const response = await fetch(
        '/api/records/' + encodeURIComponent(params.id),
        { signal: abortSignal }
      );
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return (await response.json()) as RecordDto;
    }
  });
}
```

Ở đây:

1. `route.paramMap` là **dòng sự kiện đầu vào**.
2. `toSignal` giữ **ID hiện tại**; ban đầu có thể là `null`.
3. `params` chuẩn hóa ID và trả `undefined` khi thiếu.
4. `resource` thực hiện fetch chỉ khi có ID hợp lệ, quản lý hủy khi ID thay đổi.
5. Template đọc `status/hasValue/value` như Signal, hợp với OnPush.

`toSignal` mặc định subscribe trong injection context và dọn subscription theo vòng đời component. Nó **không có nghĩa route là Promise**, và nó cũng không bảo đảm mỗi event param trở thành một request: request chỉ được tạo cho params hợp lệ được xử lý bởi resource.

### 8.1. Không chỉ đọc route snapshot một lần

`this.route.snapshot.paramMap.get('id')` là **ảnh chụp** ở một thời điểm. Nếu chỉ dùng snapshot để tạo một biến ID thường, khi component được tái sử dụng ở URL mới, dữ liệu có thể bị giữ ở R01.

Đọc `paramMap` thành Signal như ví dụ, hoặc truyền ID qua **Input Signal** do router/parent quản lý. Khi dùng route input binding, vẫn cần guard thiếu ID trong `params`.

## 9. Phối hợp với `computed` và `linkedSignal`

Một `computed` có thể biến giá trị từ nhiều Signal nguồn thành ID hợp lệ, trước khi resource dùng nó:

```ts
import { computed, resource, signal } from '@angular/core';

const selectedFromList = signal<string | null>(null);
const fallbackFromRoute = signal<string | null>(null);

const effectiveId = computed(() => {
  const selected = selectedFromList()?.trim();

  if (selected) return selected;

  const route = fallbackFromRoute()?.trim();
  return route || undefined;
});

const detail = resource({
  params: () => effectiveId(),
  loader: ({ params: id, abortSignal }) =>
    fetchRecord(id, abortSignal)
});
```

Trong ví dụ, `effectiveId` có dependency động: nếu list đã chọn một ID, callback có thể không cần đọc fallback route. `resource` không phải nơi bắt buộc phải gộp mọi quy tắc lựa chọn ID; có thể tách logic đồng bộ thành computed dễ kiểm thử.

`linkedSignal` phù hợp nếu lựa chọn ID mặc định phụ thuộc vào một danh sách nhưng người dùng được phép sửa. Sau khi lựa chọn được xác định và không rỗng, resource mới tải chi tiết:

```ts
import { linkedSignal, resource, signal } from '@angular/core';

const availableIds = signal<readonly string[]>([]);
const selectedId = linkedSignal(() => availableIds()[0] ?? null);

const record = resource({
  params: () => {
    const id = selectedId();
    return id ? id : undefined;
  },
  loader: ({ params: id, abortSignal }) =>
    fetchRecord(id, abortSignal)
});
```

Khi danh sách ban đầu rỗng, `selectedId()` là `null` và resource **idle**. Khi danh sách có phần tử đầu tiên, resource được phép tải. Tuy nhiên, dạng đơn giản của `linkedSignal` có thể reset lựa chọn khi source đổi; nếu UX muốn **giữ lựa chọn người dùng khi còn hợp lệ**, cần một policy dạng `linkedSignal({ source, computation })` thích hợp.

Đừng dùng `effect` chỉ để gọi `record.reload()` mỗi lần ID đổi. Chính `params` đã là cơ chế reactive đúng mục tiêu đó.

## 10. `resource`, `rxResource` và `httpResource`: cùng cần guard truy vấn

Angular có các công cụ phục vụ những lớp I/O khác nhau:

| Công cụ | Đầu vào thay đổi | Cơ chế tải | Khi không có ID |
|---|---|---|---|
| `resource` | `params` | `loader` trả Promise/giá trị async | `params` trả `undefined` → không gọi loader |
| `rxResource` | `params` | `stream` trả RxJS Observable | `params` trả `undefined` → không tạo stream request |
| `httpResource` | Hàm request phản ứng theo Signal | Tích hợp Angular HttpClient/interceptors | Hàm request trả `undefined` → không gửi HTTP |

**Không nhầm tên callback:** `resource` dùng `loader`; `rxResource` dùng **`stream`** trả Observable. `httpResource` thường nhận một **request factory** (chuỗi URL hoặc cấu hình request), không phải callback `params` theo đúng chữ ký của `resource`.

### 10.1. `rxResource` với Angular `HttpClient`

Nếu data-access layer đã trả Observable từ `HttpClient`, dùng `rxResource` để không phải chuyển qua Promise:

```ts
import { HttpClient } from '@angular/common/http';
import { Component, inject, input } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';

interface RecordDto {
  id: string;
  title: string;
}

@Component({
  selector: 'app-rx-record-detail',
  standalone: true,
  template: `
    @if (record.hasValue()) {
      <p>{{ record.value().title }}</p>
    } @else if (record.status() === 'idle') {
      <p>Chưa chọn bản ghi.</p>
    } @else if (record.isLoading()) {
      <p>Đang tải...</p>
    } @else if (record.status() === 'error') {
      <p>Không tải được.</p>
    }
  `
})
export class RxRecordDetailComponent {
  private readonly http = inject(HttpClient);

  readonly recordId = input<string | null>(null);

  readonly record = rxResource({
    params: () => {
      const id = this.recordId()?.trim();
      return id ? id : undefined;
    },
    stream: ({ params: id }) =>
      this.http.get<RecordDto>(
        '/api/records/' + encodeURIComponent(id)
      )
  });
}
```

Nếu `recordId` đang `null`/trống, **không tạo Observable HTTP**. Khi ID đổi, resource quản lý subscription theo params; unsubscribe khỏi Angular HTTP Observable có thể abort request phía client. Tuy nhiên backend vẫn có thể xử lý một công việc đã nhận.

**Cẩn thận:** với `rxResource`, một stream bị complete **trước khi phát bất kỳ giá trị hay error** (ví dụ `EMPTY`, hoặc `catchError(() => EMPTY)`) không cung cấp kết quả; Angular có thể báo lỗi resource `NG0991`. Khi không có ID, hãy trả `undefined` từ `params`, **không** trả `EMPTY` từ `stream` như cách thay thế cơ chế skip.

### 10.2. `httpResource`: guard ngay tại request factory

`httpResource` tận dụng Angular HTTP stack, gồm interceptors và API test HTTP:

```ts
import { httpResource } from '@angular/common/http';
import { Component, input } from '@angular/core';

interface RecordDto {
  id: string;
  title: string;
}

@Component({
  selector: 'app-http-record-detail',
  standalone: true,
  template: `
    @if (record.status() === 'idle') {
      <p>Chưa chọn bản ghi.</p>
    } @else if (record.hasValue()) {
      <p>{{ record.value().title }}</p>
    } @else if (record.isLoading()) {
      <p>Đang tải...</p>
    }
  `
})
export class HttpRecordDetailComponent {
  readonly recordId = input<string | undefined>();

  readonly record = httpResource<RecordDto>(() => {
    const id = this.recordId()?.trim();
    return id
      ? '/api/records/' + encodeURIComponent(id)
      : undefined;
  });
}
```

Khác biệt cú pháp: ở `httpResource`, **hàm tạo request** trả `undefined` để bỏ request. Ý tưởng về điều kiện đầu vào giống `resource.params`, nhưng không nên lấy nhầm object `{ id: undefined }` làm một request hợp lệ.

### 10.3. Không chọn `resource` cho mutation quan trọng

Theo tài liệu Angular, `resource` chủ yếu dành cho thao tác **đọc**. Request có thể bị hủy khi params đổi hoặc owner bị destroy. Đối với `POST` tạo đơn, chuyển tiền hoặc ghi log bắt buộc, không được kỳ vọng cơ chế resource đảm bảo mọi command được thực hiện đủ.

Với command, hãy dùng service/NgRx Effect và chọn `concatMap`, `exhaustMap`, `switchMap` hoặc `mergeMap` theo **quy tắc nghiệp vụ**. Việc client hủy một request không đồng nghĩa backend đã rollback giao dịch.

## 11. Dùng NgRx Store làm nguồn ID hiện hành

Trong hệ thống lớn, **selectedRecordId** có thể nằm ở NgRx Store. Component có thể đọc bằng `selectSignal` rồi cấp vào `resource.params`.

```ts
import { Component, inject, resource } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectCurrentRecordId } from './record.selectors';

interface RecordDto {
  id: string;
  title: string;
}

@Component({
  selector: 'app-selected-record',
  standalone: true,
  template: `
    @switch (record.status()) {
      @case ('idle') { <p>Chưa chọn bản ghi.</p> }
      @case ('loading') { <p>Đang tải...</p> }
      @case ('error') { <p>Không tải được.</p> }
      @default {
        @if (record.hasValue()) {
          <p>{{ record.value().title }}</p>
        }
      }
    }
  `
})
export class SelectedRecordComponent {
  private readonly store = inject(Store);

  // Selector giả định trả string | null.
  readonly currentId = this.store.selectSignal(selectCurrentRecordId);

  readonly record = resource({
    params: () => {
      const id = this.currentId()?.trim();
      return id ? { id } : undefined;
    },
    loader: async ({ params, abortSignal }): Promise<RecordDto> => {
      const response = await fetch(
        '/api/records/' + encodeURIComponent(params.id),
        { signal: abortSignal }
      );
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return (await response.json()) as RecordDto;
    }
  });
}
```

Lúc reducer đưa `currentId` về `null` (không còn bản ghi được chọn), `params` về `undefined`, tránh GET ID trống. Tuy nhiên, cần quyết định **ai sở hữu dữ liệu bản ghi**:

- Nếu resource là chủ dữ liệu của component, Store chỉ cần giữ ID đã chọn.
- Nếu NgRx Effects đã tải và reducer lưu entity vào Store, không nên vô tình tạo **GET thứ hai** từ resource cho cùng thông tin mà không có chủ đích.
- Nếu có cache theo ID, cần quy tắc invalidation khi mutation thành công, logout hoặc đổi tenant.

**Điều kiện `params` là tầng guard**, không phải cơ chế cache toàn bộ entity. Một giá trị ID hợp lệ không tự bảo đảm kết quả server vẫn mới sau khi người dùng chỉnh sửa bản ghi.

## 12. So sánh với RxJS `filter` và `switchMap`

Cách RxJS truyền thống cho cùng bài toán:

```ts
import {
  catchError, map, of, switchMap
} from 'rxjs';

// id$: Observable<string | null | undefined>
const state$ = id$.pipe(
  map(raw => raw?.trim()),
  switchMap(id => {
    if (!id) {
      return of({ kind: 'idle' } as const);
    }

    return http.get<RecordDto>(
      '/api/records/' + encodeURIComponent(id)
    ).pipe(
      map(record => ({ kind: 'ready' as const, record })),
      catchError(() =>
        of({ kind: 'error' as const, message: 'Không tải được' })
      )
    );
  })
);
```

Dùng `switchMap` giúp:

- Khi ID mới đến, ngừng subscription HTTP của ID cũ.
- Khi ID rỗng, phát **state `idle`** qua RxJS thay vì gọi HTTP.
- Để consumer dùng `AsyncPipe` hoặc `toSignal` đọc state.

Vậy chọn công cụ nào?

| Nhu cầu | Cân nhắc |
|---|---|
| Cần status/value/error qua Signal có sẵn | `resource`/`rxResource`/`httpResource` |
| Nguồn ID và các thao tác đã thuộc Observable dài hạn | RxJS `switchMap` + state union + `AsyncPipe`/`toSignal` |
| Cần nhiều event, debounce/retry/backoff phức tạp | RxJS pipeline có thể diễn đạt linh hoạt hơn |
| Dữ liệu thuộc toàn ứng dụng, nhiều action và nhiều entity | NgRx Store/Effect hoặc query layer |
| Chỉ cần trì hoãn vì chưa có ID | `params: () => undefined` là cách trực tiếp với `resource` |

Ở ví dụ RxJS, `filter(id => !!id)` đặt riêng trước `switchMap` **không luôn đủ** nếu cần dừng HTTP cũ khi ID bị xóa. Khi ID rỗng bị `filter` bỏ qua, `switchMap` **không nhận được sự kiện xóa ID**, nên request của ID trước có thể vẫn chạy. Thay vì lọc mất sự kiện ấy, hãy để `switchMap` nhận cả ID rỗng và trả state `idle` như code.

Đây là tương đương quan trọng: **`resource.params` về `undefined` không phải là sự kiện “bị mất”; nó là chuyển trạng thái có ý nghĩa, có thể làm lượt tải cũ không còn hợp lệ.**

## 13. Reload, cache và trạng thái dữ liệu cũ

### 13.1. Khi `reload()` được phép chạy

`reload()` yêu cầu resource làm mới dữ liệu cho **tham số hiện tại**. Khi `params` trả `undefined`, không có truy vấn hợp lệ và reload không tạo ID từ khoảng trống.

```ts
const id = signal<string | undefined>(undefined);

const record = resource({
  params: () => id(),
  loader: ({ params, abortSignal }) =>
    fetchRecord(params, abortSignal)
});

// Sau khi Angular đồng bộ trạng thái:
console.log(record.status()); // 'idle'
console.log(record.reload()); // false khi không có params hợp lệ.
```

Ngược lại, khi `id` hợp lệ và request đã hoàn tất, có thể gọi `reload()` để lấy bản mới theo policy của ứng dụng. Trong pha reload, `status` có thể là `'reloading'` và giá trị trước có thể còn khả dụng cho UI cho tới khi kết quả mới xuất hiện.

### 13.2. Không giữ stale value dưới ID mới nếu UI không cho phép

Ví dụ user đổi từ R01 sang R02, UI không nên trình bày chi tiết R01 như bản ghi của R02. Hãy ràng buộc data với params của **lượt hiện hành** và render theo `status()`/`hasValue()`.

Nếu sản phẩm cần hiệu ứng “giữ nội dung cũ trong lúc tải mới”, hãy thể hiện rõ đó là **dữ liệu cũ đang được làm mới**, thay vì âm thầm coi nó là record của ID mới.

### 13.3. Resource không phải cache theo mọi ID đã xem

Một resource tạo từ selected ID giữ state cho truy vấn hiện hành, không tự bảo đảm một Map cache theo các ID R01, R02, R03. Khi user quay lại R01, đừng mặc định cho rằng không có HTTP mới vì “đã tải R01 rồi”.

Muốn cache theo ID, cần một lớp cache có khóa, thời hạn, invalidation và quyền truy cập phù hợp; có thể là Store, query layer hoặc service có cấu trúc riêng. `shareReplay` cũng chỉ chia sẻ một Observable khi consumer dùng **cùng instance**, không tự là cache toàn cục cho mọi ID.

## 14. Kiểm thử: bảo đảm không gọi loader nếu `params` là `undefined`

Với bài này, test quan trọng nhất là **không có HTTP/loader call** khi thiếu ID. Chỉ kiểm UI hiện câu “chưa chọn” chưa đủ, vì code có thể vừa hiển thị câu ấy vừa gửi request sai.

### 14.1. Test guard bằng spy, không cần HTTP thật

Có thể tạo resource trong Angular `TestBed` injection context và dùng `TestBed.tick()` để đồng bộ công việc reactive đang chờ.

```ts
import { resource, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

interface RecordDto {
  id: string;
  title: string;
}

describe('resource params guard', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({});
  });

  it('không gọi loader khi ID chưa tồn tại', () => {
    const id = signal<string | undefined>(undefined);
    const loader = jasmine.createSpy('loader')
      .and.callFake(async (): Promise<RecordDto> => ({
        id: 'R01',
        title: 'Bản ghi R01'
      }));

    const record = TestBed.runInInjectionContext(() =>
      resource({
        params: () => id(),
        loader
      })
    );

    TestBed.tick();

    expect(record.status()).toBe('idle');
    expect(record.isLoading()).toBeFalse();
    expect(loader).not.toHaveBeenCalled();

    record.destroy();
  });
});
```

Đây là test đơn vị cho **điều kiện khởi động**; không cần máy chủ hay mock fetch. Hạn chế dùng `setTimeout` và ngủ thật để “đợi resource idle”. Trong các bản Angular có lịch scheduler khác nhau, dùng API đồng bộ hóa TestBed phù hợp thay vì giả định callback đã chạy trong cùng dòng `signal.set`.

### 14.2. Có ID mới được gọi loader, xóa ID thì trở về idle

```ts
import { resource, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

it('chỉ gọi loader với ID hợp lệ, không gọi với ID trống', () => {
  const id = signal<string | undefined>(undefined);
  const loaded: string[] = [];

  const record = TestBed.runInInjectionContext(() =>
    resource({
      params: () => {
        const normalized = id()?.trim();
        return normalized ? normalized : undefined;
      },
      loader: async ({ params }): Promise<string> => {
        loaded.push(params);
        return 'Bản ghi ' + params;
      }
    })
  );

  TestBed.tick();
  expect(loaded).toEqual([]);
  expect(record.status()).toBe('idle');

  id.set(' R01 ');
  TestBed.tick();
  expect(loaded).toEqual(['R01']);

  id.set('   ');
  TestBed.tick();
  expect(record.status()).toBe('idle');
  expect(loaded).toEqual(['R01']);

  record.destroy();
});
```

Việc `loader` chạy và Promise resolve là hai thời điểm khác nhau. Vì vậy test trên chỉ khẳng định **đã gọi loader hay chưa** và resource trở về idle; không cần đoán chính xác mọi microtask làm status chuyển từ loading sang resolved khi Promise hoàn tất.

Nếu cần khẳng định `resolved` và `value()`, hãy đợi Promise loader hoàn tất theo cách đồng bộ hóa phù hợp rồi mới assert dữ liệu.

### 14.3. Test trực tiếp hàm chuẩn hóa ID

```ts
describe('normalizeId', () => {
  it('trả undefined cho ID thiếu hoặc trắng', () => {
    expect(normalizeId(undefined)).toBeUndefined();
    expect(normalizeId(null)).toBeUndefined();
    expect(normalizeId('')).toBeUndefined();
    expect(normalizeId('   ')).toBeUndefined();
  });

  it('giữ ID hợp lệ sau trim', () => {
    expect(normalizeId(' R01 ')).toBe('R01');
    expect(normalizeId('0')).toBe('0');
  });
});
```

Đây là test thuần cho chính sách nghiệp vụ. Test thêm `0` dạng number nếu module có ID số; không trộn lẫn logic `number | null` với `string | undefined` mà không định nghĩa rõ kiểu.

### 14.4. Test abort khi params đổi hoặc bị xóa

Một test tích hợp có thể dùng fake loader giữ `AbortSignal` của từng lượt:

```ts
import { resource, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

it('báo abort cho lượt tải đang chờ khi ID bị xóa', () => {
  const id = signal<string | undefined>('R01');
  const signals: AbortSignal[] = [];

  const record = TestBed.runInInjectionContext(() =>
    resource({
      params: () => id(),
      loader: ({ abortSignal }): Promise<string> => {
        signals.push(abortSignal);

        return new Promise<string>((_resolve, reject) => {
          abortSignal.addEventListener('abort', () => {
            reject(new Error('Đã abort'));
          }, { once: true });
        });
      }
    })
  );

  TestBed.tick();
  expect(signals.length).toBe(1);

  id.set(undefined);
  TestBed.tick();

  expect(signals[0].aborted).toBeTrue();
  expect(record.status()).toBe('idle');

  record.destroy();
});
```

Mẫu test trên kiểm **tín hiệu abort**, không cần mạng. Với loader thực, `fetch` phải nhận `signal` để teardown vận chuyển có tác dụng. Nếu dùng `rxResource`, thay test bằng Observable có teardown spy và xác nhận unsubscribe khi params chuyển về `undefined`.

### 14.5. Các nhánh kiểm thử UI quan trọng

| Ca thử | Đầu vào | Mong đợi |
|---|---|---|
| Khởi tạo không có ID | `undefined` | Không loader call; `idle`; UI yêu cầu chọn |
| Chuỗi chỉ khoảng trắng | `'   '` | Sau normalize, `idle`; không HTTP |
| Chọn ID | `'R01'` | Loader nhận R01; UI loading rồi dữ liệu |
| Đổi ID nhanh | R01 → R02 | Loader R01 bị báo abort; chỉ kết quả hợp lệ cho ID hiện tại |
| Xóa ID giữa request | R01 → `undefined` | Request cũ bị báo abort; UI về idle |
| API 404 cho ID có thật dạng chuỗi | `'R404'` | Loader đã chạy; UI error, không coi là idle |
| Reload khi thiếu ID | `undefined` | Không có request mới |
| Reload khi đã có ID | `'R01'` | Có thể làm mới theo trạng thái hiện hành |
| Parent truyền ID mới khi component được giữ lại | R01 → R02 | `params` reactive, không cần tạo component mới |
| Destroy component giữa request | R01 đang tải | Resource/owner dọn; abort signal được báo |

Không kiểm thử số request bằng cách chỉ đếm callback click. Hãy assert ở **loader spy** hoặc `HttpTestingController` của `rxResource`/`httpResource`; kiểm DOM để bảo đảm các trạng thái `idle/loading/resolved/error` khác nhau.

## 15. Các lỗi thường gặp

| Lỗi triển khai | Vì sao sai? | Sửa |
|---|---|---|
| `params: () => ({ id: recordId() })` | Object vẫn được trả dù `id` là `undefined` | Khi thiếu ID, trả **chính `undefined`** |
| `params: () => recordId()` khi nguồn dùng `null` | `null` không phải sentinel `undefined` được docs bảo đảm skip | Chuẩn hóa `null` về `undefined` |
| `params: () => recordId() || undefined` cho ID số | ID `0` hợp lệ bị bỏ | Check `id === null/undefined` rõ |
| `loader` tự `return undefined` khi thiếu ID | Loader đã chạy; không phải trạng thái “không truy vấn” | Guard trong `params` |
| Trong loader gọi `fetch('/api/records/' + params.id)` khi ID thiếu | Có thể gửi `undefined` trong URL | Bảo đảm params được chuẩn hóa và loader chỉ nhận ID hợp lệ |
| Chỉ đọc `record.value()` để phân biệt idle/error | Trong error, `value()` có thể throw | `status()` và `hasValue()` |
| Khi thiếu ID hiển thị spinner | Lẫn `idle` với `loading` | Render “chọn bản ghi” ở `idle` |
| Dùng `record.reload()` để ép tải dù ID rỗng | Không có params hợp lệ để tải | Đợi ID xuất hiện |
| Bỏ `abortSignal` trong loader `fetch` | Công việc mạng cũ có thể vẫn chạy | Chuyển signal xuống fetch/API hỗ trợ hủy |
| Trả `EMPTY` từ `rxResource.stream` để skip | Stream hoàn tất không emission có thể gây `NG0991` | `params` trả `undefined` |
| Dùng `resource` loader cho POST thanh toán | Params đổi/destroy có thể hủy tác vụ đang chạy | Dùng command service/Effect và idempotency |
| Chỉ đọc `ActivatedRoute.snapshot` một lần | Không phản ứng khi route param đổi trên cùng component | `paramMap` → `toSignal` → `params` |
| Coi resource là cache mọi ID từng mở | Không có TTL/invalidation keyed cache tự động | Thiết kế Store/query cache riêng khi cần |
| Cả Store Effect và resource cùng fetch vô tình | Hai nguồn sự thật/network request | Chọn ownership và ranh giới rõ ràng |
| Test chỉ assert UI có câu “chưa chọn” | Request sai vẫn có thể đã gửi | Assert loader/HTTP **không được gọi** |

## 16. Bài tập thực hành

### Bài A — Phân biệt `undefined` và object chứa `undefined`

Cho hai resource:

```ts
const id = signal<string | undefined>(undefined);

const a = resource({
  params: () => ({ id: id() }),
  loader: ({ params }) => fetchRecord(String(params.id))
});

const b = resource({
  params: () => {
    const value = id();
    return value === undefined ? undefined : { id: value };
  },
  loader: ({ params }) => fetchRecord(params.id)
});
```

Hỏi: khi `id() === undefined`, resource nào hoãn truy vấn? Giải thích vì sao object không rỗng về mặt kiểu dù field là undefined.

<details>
<summary>Đáp án bài A</summary>

**Resource B** hoãn truy vấn vì **toàn bộ** kết quả của callback `params` là `undefined`. Resource A trả object `{ id: undefined }` nên vẫn có params hợp lệ ở cấp object và có thể gọi loader với chuỗi `'undefined'`. Muốn skip phải trả đúng sentinel `undefined` ở cấp **giá trị trả về của hàm `params`**, không chỉ trong một field.

</details>

### Bài B — Trạng thái nào đúng khi thiếu ID?

Một trang chi tiết khởi tạo với `recordId = null`. Người lập trình chuẩn hóa thành `undefined` trong params.

1. Loader có chạy ngay không?
2. `status()` là gì sau khi Angular đồng bộ?
3. Có nên hiển thị lỗi 404 hay spinner không?
4. Sau khi ID đổi thành `'R01'`, resource cần làm gì?

<details>
<summary>Đáp án bài B</summary>

1. **Không.** Không có params hợp lệ.
2. `'idle'`.
3. **Không.** Hiển thị trạng thái chờ lựa chọn/chưa có mã. Chưa có HTTP nên không có cơ sở để khẳng định 404.
4. Khi params trở thành ID hợp lệ, loader được gọi để tải R01; UI chuyển loading rồi resolved/error theo kết quả thực.

</details>

### Bài C — Xóa ID khi request còn đang chạy

Giả sử lượt R01 đang tải, sau đó người dùng bỏ chọn bản ghi làm `params` trả `undefined`. Loader có truyền `abortSignal` vào `fetch`.

1. Resource có nên bắt đầu một request mới cho `undefined` không?
2. Request R01 đang hoạt động nhận tín hiệu gì?
3. Có thể khẳng định backend đã rollback một lệnh ghi dữ liệu không?
4. Khi chọn R02 sau đó, resource có hoạt động lại không?

<details>
<summary>Đáp án bài C</summary>

1. **Không**, params không hợp lệ.
2. Resource báo **abort** cho lượt R01 cũ; `fetch` nhận signal có thể ngắt yêu cầu phía client.
3. **Không**. Abort phía client không chứng minh backend đã rollback công việc. Vì vậy `resource` nên dùng cho read; mutation cần hợp đồng riêng.
4. **Có**. Khi params trở thành R02 hợp lệ, resource có thể bắt đầu lượt tải mới; `idle` là trạng thái tạm thời chứ không đóng vĩnh viễn resource.

</details>

### Bài D — Sửa `rxResource` hoàn tất rỗng

Code:

```ts
const detail = rxResource({
  params: () => ({ id: recordId() }),
  stream: ({ params }) => {
    if (!params.id) return EMPTY;

    return http.get<RecordDto>(
      '/api/records/' + encodeURIComponent(params.id)
    );
  }
});
```

Hãy sửa để khi chưa có ID, resource về idle mà không tạo stream rỗng. Giải thích vì sao `EMPTY` không phải cách thay thế.

<details>
<summary>Đáp án bài D</summary>

```ts
const detail = rxResource({
  params: () => {
    const id = recordId()?.trim();
    return id ? { id } : undefined;
  },
  stream: ({ params }) =>
    http.get<RecordDto>(
      '/api/records/' + encodeURIComponent(params.id)
    )
});
```

Khi thiếu ID, `params` trả **`undefined`** nên Angular không gọi `stream`. `EMPTY` là một Observable **complete mà không phát giá trị**; với `rxResource`, việc nguồn hoàn tất không có `next`/`error` có thể gây lỗi `NG0991` vì resource không nhận được giá trị để dùng. Hai cách có ngữ nghĩa khác nhau.

</details>

## 17. Checklist trước khi dùng `resource.params`

- [ ] Đầu vào nào biểu thị **chưa có mã bản ghi**: `undefined`, `null`, chuỗi rỗng, whitespace hay sentinel khác?
- [ ] Hàm `params` đã chuẩn hóa các giá trị thiếu đó thành **đúng `undefined`** chưa?
- [ ] Có vô tình trả `{ id: undefined }`, `{ id: null }` hoặc object hợp lệ khác khi ID thiếu không?
- [ ] Nếu ID là số, đã tránh bỏ nhầm `0` hợp lệ bằng truthiness chưa?
- [ ] `loader` chỉ chạy khi params hợp lệ; có tránh build URL `/undefined` không?
- [ ] `idle` được xem là **chưa có truy vấn**, phân biệt `loading` và `error`?
- [ ] Template có dùng `status()`/`hasValue()` để không đọc `value()` sai khi error?
- [ ] Có hiểu `reload()` không tạo request khi params vẫn thiếu?
- [ ] Khi ID thay đổi, loader có nhận `abortSignal` và truyền đến nguồn hỗ trợ hủy?
- [ ] Có phân biệt hủy công việc mạng phía client và hủy nghiệp vụ phía server?
- [ ] Resource chỉ được dùng cho **read operation** phù hợp, không phải command quan trọng phải thực thi đủ?
- [ ] ID đến từ Input Signal, `toSignal(route.paramMap)` hoặc `Store.selectSignal` với ownership rõ?
- [ ] Route reuse có khiến ID đổi mà component không bị destroy không?
- [ ] Có tránh cùng lúc Effect và resource fetch trùng một entity mà thiếu chính sách cache?
- [ ] Nếu dùng `rxResource`, có nhớ callback là `stream` và không dùng `EMPTY` để giả lập skip?
- [ ] Nếu dùng `httpResource`, đã để **request factory trả `undefined`** khi thiếu ID?
- [ ] Có test **loader không được gọi** khi ID thiếu/trống và **abortSignal** khi xóa ID đang tải?
- [ ] Đã kiểm test UI ở các trạng thái `idle/loading/resolved/error`, thay ID nhanh và reload chưa?

**Ghi nhớ:** Với **`resource`** và **`rxResource`**, trả về **chính `undefined` từ hàm `params`** là cách Angular biết **chưa được phép chạy loader/stream**; resource ở `'idle'`. Một object `{ id: undefined }` không phải sentinel đó. Hãy chuẩn hóa ID ở ranh giới đầu vào, kiểm tra trạng thái Signal trước khi đọc giá trị, và tôn trọng `abortSignal` khi ID thay đổi. Với data-access dùng RxJS/NgRx, giữ một nguồn sự thật rõ ràng và kiểm thử cả **sự vắng mặt của request**, không chỉ dữ liệu cuối.

---

### Tài liệu tham khảo

- [Angular — Async reactivity with resources](https://angular.dev/guide/signals/resource): `params`, `loader`, `abortSignal` và các trạng thái.
- [Angular — Resource API](https://angular.dev/api/core/Resource): `value`, `status`, `error`, `isLoading`, `hasValue`.
- [Angular — ResourceStatus](https://angular.dev/api/core/ResourceStatus): ý nghĩa `idle`, `loading`, `reloading`, `resolved`, `error`, `local`.
- [Angular — rxResource](https://angular.dev/api/core/rxjs-interop/rxResource) và [RxJS interop](https://angular.dev/ecosystem/rxjs-interop): Observable `stream` với params reactive.
- [Angular — httpResource](https://angular.dev/api/common/http/httpResource): điều kiện tạo request thông qua Signal.
