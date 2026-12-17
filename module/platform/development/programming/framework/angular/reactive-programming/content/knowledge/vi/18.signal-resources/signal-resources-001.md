# Tạo resource với params phản ứng và loader trả về Promise

Trong Angular, **signal** và **computed** cung cấp các giá trị đồng bộ. Nhưng dữ liệu của màn hình thường đến từ HTTP, bộ nhớ lưu trữ hoặc một API bất đồng bộ. Nếu mỗi lần đổi ID sản phẩm bạn phải tự bật **loading**, gọi HTTP, hủy yêu cầu cũ, nhận kết quả và cập nhật **error**, code rất dễ tạo các trạng thái trái ngược nhau.

**resource** kết nối hai thế giới: một hàm **params** đọc các Signal để xác định *cần tải cái gì*, còn một hàm **loader** trả về **Promise** để *thực hiện lần tải đó*. Angular quản lý trạng thái bất đồng bộ qua các Signal như **value()**, **status()**, **isLoading()** và **error()**. Khi params thay đổi, resource chuyển sang yêu cầu mới và phát tín hiệu **abortSignal** cho công việc cũ.

Bài thuộc chương **Tải dữ liệu với Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module học cách tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx, phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Bài này tập trung đúng vào **cách tạo một resource với params phản ứng và loader Promise**, làm rõ cả luồng dữ liệu, vòng đời, lỗi và kiểm thử.

Sau bài học, bạn có thể:

1. Viết **resource({ params, loader })** trong Angular với kiểu TypeScript phù hợp.
2. Xác định Signal nào làm **params** thay đổi, và khi nào **undefined** ngăn loader chạy.
3. Sử dụng **loader({ params, abortSignal, previous })** để trả Promise, kiểm tra lỗi HTTP và hỗ trợ hủy.
4. Hiển thị chính xác **idle, loading, resolved, error, reloading** và kết quả rỗng.
5. Phân biệt **params đổi** với gọi **reload()**, và không nhầm hủy request với hoàn tất thành công.
6. Tránh stale response, params thiếu, request trùng, Promise không hủy được và state cũ xuất hiện ở sai truy vấn.
7. Kiểm thử số lượt loader, giá trị params, trạng thái error, hủy khi đổi params và khi owner bị destroy.
8. Chọn đúng công cụ giữa **resource**, **httpResource**, **rxResource**, **RxJS switchMap** và **NgRx Effect**.

> **Phạm vi phiên bản:** Ví dụ sử dụng API **params/loader** của Angular hiện đại. Một số bản Angular cũ hoặc bản preview từng dùng tên **request** thay cho **params** và có khác biệt chi tiết trong API. Khi áp dụng, hãy đối chiếu phiên bản Angular thực tế trong dự án với tài liệu chính thức. Không trộn lẫn hai kiểu tên tham số trong cùng một ví dụ.

## 1. Từ computed đồng bộ tới resource bất đồng bộ

Với dữ liệu đồng bộ, **computed** là lựa chọn tự nhiên:

~~~typescript
import { computed, signal } from '@angular/core';

const price = signal(100);
const quantity = signal(2);

const subtotal = computed(() => price() * quantity());

console.log(subtotal()); // 200

quantity.set(3);
console.log(subtotal()); // 300
~~~

**computed** tính toán từ các Signal và trả kết quả đồng bộ. Nhưng một API HTTP không thể trả kết quả ngay trong cùng lời gọi:

~~~typescript
// Ý tưởng SAI: computed không biến Promise thành kết quả đồng bộ.
const userId = signal('u-1');
const user = computed(() =>
  fetch('/api/users/' + encodeURIComponent(userId())),
);

// user() ở đây là Promise<Response>, không phải User.
// Không có state loading/error chuẩn và chính sách hủy rõ ràng.
~~~

Nếu đưa lệnh fetch vào computed, mỗi lần tính lại có thể bắt đầu side effect, trong khi computed nên là phép dẫn xuất thuần. **resource** tách hai trách nhiệm:

~~~text
Signal: selectedUserId()
          │
          ▼
params: () => selectedUserId()
          │
          ├─ undefined ──> resource idle, không gọi loader
          │
          └─ ID hợp lệ
                 │
                 ▼
loader: async ({ params, abortSignal }) => Promise<User>
                 │
           ┌─────┴──────────────┐
           │                    │
        resolve               reject
           │                    │
    status resolved        status error
    value = User           error = Error
~~~

**params** là phép tính reactive; **loader** là tác vụ bất đồng bộ. **Resource** đưa trạng thái của công việc về các Signal mà Angular template có thể đọc.

### Resource thích hợp cho loại công việc nào?

Một **loader** phù hợp với tác vụ *đọc dữ liệu một lần cho mỗi tập params*, chẳng hạn:

- Lấy chi tiết sản phẩm theo **productId**.
- Tìm khóa học theo **keyword** hoặc **category/page**.
- Lấy tùy chọn cấu hình màn hình theo ID hiện hành.
- Đọc một snapshot dữ liệu bất đồng bộ rồi hiển thị.

**Không nên dùng resource cho thao tác ghi quan trọng** như thanh toán, gửi đơn hàng, ghi audit bắt buộc hoặc một thao tác POST cần thực hiện đủ: resource có thể hủy lượt tải khi params mới xuất hiện hoặc owner bị hủy. Hủy ở client không đảm bảo server hoàn tác, nên luồng ghi cần hợp đồng riêng về idempotency, thành công/thất bại và retry.

Với WebSocket hoặc sự kiện liên tục phát nhiều giá trị, **một loader Promise một lần** không phải mô hình đầy đủ. Có thể dùng API stream/resource tương ứng hoặc RxJS/NgRx theo nhu cầu.

## 2. Cú pháp tối thiểu: params và loader

Một ví dụ độc lập trong **injection context** của Angular:

~~~typescript
import { Component, resource, signal } from '@angular/core';

type User = {
  id: string;
  displayName: string;
};

@Component({
  standalone: true,
  selector: 'app-user-summary',
  template: './user-summary.html',
})
export class UserSummaryComponent {
  readonly selectedUserId = signal<string | undefined>('u-1');

  readonly userResource = resource({
    params: () => this.selectedUserId(),

    loader: async ({ params, abortSignal }): Promise<User> => {
      const url = '/api/users/' + encodeURIComponent(params);
      const response = await fetch(url, { signal: abortSignal });

      if (!response.ok) {
        throw new Error('HTTP ' + response.status);
      }

      return (await response.json()) as User;
    },
  });

  selectUser(id: string): void {
    this.selectedUserId.set(id);
  }
}
~~~

Trong đoạn mã:

- **selectedUserId** là nguồn yêu cầu thay đổi từ tương tác của người dùng.
- **params** đọc selectedUserId, nên Angular theo dõi dependency đó.
- Khi **selectedUserId** đổi từ **u-1** sang **u-2**, params tạo giá trị mới, resource bắt đầu một lượt tải tương ứng.
- **loader** nhận **params** đã được tính cho lượt tải, thay vì tự đọc lại selectedUserId giữa các bước await.
- **abortSignal** được truyền vào fetch để tác vụ đang chờ có thể được hủy khi lượt mới thay thế hoặc resource bị destroy.
- Promise **resolve** đưa giá trị vào Resource; **reject** làm Resource chuyển sang trạng thái lỗi.

### Vì sao phải kiểm tra response.ok?

**fetch()** thường **không reject chỉ vì HTTP trả 404 hoặc 500**. Nó có thể resolve một **Response** với **ok = false**. Nếu loader không kiểm tra **response.ok**, code có thể gọi **response.json()** trên body lỗi rồi coi nó như một User thành công.

~~~typescript
const response = await fetch(url, { signal: abortSignal });

if (!response.ok) {
  throw new Error('Không lấy được User (HTTP ' + response.status + ')');
}

return (await response.json()) as User;
~~~

**Ép kiểu as User không kiểm tra JSON lúc runtime.** Khi API là nguồn không hoàn toàn đáng tin, cần kiểm tra schema hoặc validation phù hợp trước khi trả về User. Một response **200** nhưng thiếu trường bắt buộc vẫn có thể là dữ liệu không hợp lệ.

### Hàm loader trả về Promise, không phải Observable

~~~typescript
// Hợp đồng mong muốn của loader thông thường:
loader: async ({ params, abortSignal }): Promise<User> => {
  // ... đọc dữ liệu bất đồng bộ ...
  return result;
}
~~~

Đừng đưa **HttpClient.get<User>()** (Observable) làm kết quả loader trực tiếp rồi coi nó là Promise. Nếu dữ liệu vốn từ **HttpClient** hoặc stream RxJS, cân nhắc **httpResource** hoặc **rxResource**, thay vì ép tất cả Observable vào Promise mà không hiểu teardown.

## 3. Cách resource theo dõi params như một computed

**params** là một hàm reactive. Các Signal **được đọc trong lúc tính params** trở thành dependency; Angular sẽ tính lại params khi dependency có thay đổi được thông báo.

~~~typescript
import { resource, signal } from '@angular/core';

const categoryId = signal('angular');
const page = signal(1);

const courseList = resource({
  params: () => ({
    category: categoryId(),
    page: page(),
  }),

  loader: async ({ params, abortSignal }) => {
    const search = new URLSearchParams({
      category: params.category,
      page: String(params.page),
    });

    const response = await fetch('/api/courses?' + search.toString(), {
      signal: abortSignal,
    });

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return (await response.json()) as readonly Course[];
  },
});
~~~

Ở đây **Course** là kiểu dữ liệu cần được khai báo trong ứng dụng (ví dụ có **id** và **title**); đoạn này minh họa cách dùng **hai Signal trong params**. Khi **categoryId** hoặc **page** đổi, params được tính lại và resource quản lý lượt tải phù hợp.

### Dependency đọc theo nhánh điều kiện

~~~typescript
const advanced = signal(false);
const keyword = signal('');
const category = signal('all');

const results = resource({
  params: () => {
    // Luôn phụ thuộc advanced.
    if (!advanced()) {
      return category();
    }

    // Trong nhánh advanced, phụ thuộc cả keyword.
    return category() + ':' + keyword().trim();
  },

  loader: ({ params, abortSignal }) =>
    fetchResults(params, abortSignal),
});
~~~

**fetchResults** là hàm minh họa trả Promise dữ liệu. Khi **advanced = false**, nhánh params không đọc keyword; do vậy thay đổi keyword đơn lẻ **không nhất thiết** làm params tính lại. Khi chuyển advanced sang true, keyword trở thành dependency của lượt tính mới.

Đây là quy tắc **dynamic dependency tracking** tương tự computed. Không nên lén đọc Signal trong loader rồi kỳ vọng nó tham gia dependency của **params**:

~~~typescript
// KHÔNG NÊN: ID đọc trong loader không phải cách khai báo params reactive.
const resourceWithHiddenDependency = resource({
  loader: async () => {
    const id = selectedUserId();
    return fetchUser(id);
  },
});
~~~

Nếu muốn **selectedUserId** điều khiển lượt tải, hãy đọc nó trong **params**. Loader nên sử dụng **snapshot params của lượt đó** để tránh dữ liệu thay đổi trong lúc đang await.

## 4. Trả undefined từ params để không tải dữ liệu

Đây là một tính năng nền tảng: khi **params trả undefined**, resource không gọi loader và chuyển sang trạng thái **idle**.

~~~typescript
import { resource, signal } from '@angular/core';

const productId = signal<string | null>(null);

const productResource = resource({
  params: () => {
    const id = productId()?.trim();
    return id || undefined;
  },

  loader: async ({ params, abortSignal }) => {
    const response = await fetch(
      '/api/products/' + encodeURIComponent(params),
      { signal: abortSignal },
    );

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return (await response.json()) as Product;
  },
});
~~~

**Product** là kiểu dữ liệu của ứng dụng. Trạng thái:

| productId | Kết quả params | Loader có chạy? | Trạng thái cơ bản |
| --- | --- | --- | --- |
| **null** | **undefined** | Không | **idle** |
| **''** | **undefined** | Không | **idle** |
| **'   '** | **undefined** | Không | **idle** |
| **'P-1'** | **'P-1'** | Có | **loading → resolved/error** |
| Chuyển từ **'P-1'** sang **null** | **undefined** | Ngừng lượt cũ khi cần | **idle** |

**undefined là tín hiệu “không có yêu cầu hợp lệ”**, không phải trạng thái “API trả một danh sách rỗng”. Cần phân biệt:

- **undefined params**: chưa có truy vấn, không gọi loader.
- **Promise resolve([])**: đã tải thành công, danh sách rỗng hợp lệ.
- **Promise reject(error)**: tải thất bại.
- **Promise đang pending**: đang tải.

### Lỗi thường gặp: object có trường undefined vẫn là params hợp lệ

~~~typescript
// Sai nếu mục tiêu là KHÔNG gọi loader khi id chưa có:
params: () => ({ id: productId() })

// Với productId() === null/undefined, object vẫn tồn tại.
// Loader có thể nhận { id: undefined } rồi gọi URL không hợp lệ.
~~~

Hãy trả **undefined ở cấp params**, không phải chỉ để một thuộc tính của object là undefined:

~~~typescript
params: () => {
  const id = productId();
  return id ? { id } : undefined;
}
~~~

**0** có thể là một ID hợp lệ nếu ID dùng number; đừng kiểm tra **if (!id)** một cách máy móc cho mọi domain. Với number, có thể kiểm tra **id == null** để phân biệt null/undefined với 0.

## 5. Một Angular component có giao diện đầy đủ

Ví dụ tìm khóa học: người dùng nhập mã danh mục, component hiển thị **chưa chọn**, **đang tải**, **thành công có dữ liệu**, **thành công rỗng** hoặc **lỗi**. Nó cũng cho phép tải lại cùng params bằng nút **Thử lại / Làm mới**.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  resource,
  signal,
} from '@angular/core';

type Course = {
  id: string;
  title: string;
};

@Component({
  standalone: true,
  selector: 'app-courses-by-category',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './courses-by-category.html',
})
export class CoursesByCategoryComponent {
  readonly categoryId = signal<string>('');

  readonly courses = resource({
    params: () => {
      const id = this.categoryId().trim();
      return id.length > 0 ? id : undefined;
    },

    loader: async ({ params, abortSignal }): Promise<readonly Course[]> => {
      const response = await fetch(
        '/api/courses?category=' + encodeURIComponent(params),
        { signal: abortSignal },
      );

      if (!response.ok) {
        throw new Error('Không thể tải khóa học. HTTP ' + response.status);
      }

      return (await response.json()) as readonly Course[];
    },
  });

  onCategoryInput(value: string): void {
    this.categoryId.set(value);
  }

  refresh(): void {
    this.courses.reload();
  }
}
~~~

Template (Angular control flow):

~~~html
<label for="category">Danh mục</label>
<input
  id="category"
  #categoryInput
  type="search"
  [value]="categoryId()"
  (input)="onCategoryInput(categoryInput.value)"
/>

<button
  type="button"
  (click)="refresh()"
  [disabled]="courses.isLoading() || courses.status() === 'idle'"
>
  Làm mới
</button>

@let state = courses.status();

@if (state === 'idle') {
  <p>Nhập danh mục để xem khóa học.</p>
} @else if (state === 'error') {
  <p role="alert">Không thể tải khóa học: {{ courses.error()?.message }}</p>
} @else {
  @if (courses.isLoading()) {
    <p role="status">
      {{ state === 'reloading' ? 'Đang làm mới...' : 'Đang tải...' }}
    </p>
  }

  @if (courses.hasValue()) {
    @if (courses.value().length === 0) {
      <p>Danh mục hiện không có khóa học.</p>
    } @else {
      <ul>
        @for (course of courses.value(); track course.id) {
          <li>{{ course.title }}</li>
        }
      </ul>
    }
  }
}
~~~

**Vì sao kiểm tra hasValue()?** Trong API hiện đại, đọc **value()** khi resource có **status === 'error'** có thể **ném lỗi**; **hasValue()** là guard xác định lúc có giá trị hợp lệ. Nếu chưa có dữ liệu, **value()** có thể là **undefined**. Template đặt nhánh **error** trước, rồi kiểm tra **hasValue()**, để không gọi **.length** trên dữ liệu không tồn tại.

**reload()** kích hoạt loader với **cùng params hiện hành** khi việc làm mới được hỗ trợ. Khác với việc thay categoryId, reload có thể giữ giá trị trước trong trạng thái **reloading**; template có thể tiếp tục hiển thị dữ liệu cũ cùng nhãn “Đang làm mới”. Khi categoryId thực sự đổi, resource chuyển sang một request khác và giá trị của params cũ không nên được coi là dữ liệu thành công của params mới.

**Mẫu này chưa debounce input.** Nếu người dùng nhập liên tiếp A, An, Ang, ... thì nhiều lần thay params có thể khởi tạo nhiều request và hủy request cũ. Với API đắt đỏ, có thể thêm một lớp Signal từ khóa đã ổn định trước khi đưa vào params; sẽ được phân tích ở phần sau.


## 6. Vòng đời trạng thái: idle, loading, resolved, error, reloading và local

Một Resource không chỉ là **Promise đã được đưa vào Signal**. Nó còn biểu diễn **trạng thái của chính yêu cầu bất đồng bộ**. Những thành phần quan trọng có thể đọc từ template hoặc computed:

| Thuộc tính | Kiểu ý nghĩa | Dùng khi |
| --- | --- | --- |
| **value()** | Giá trị được loader resolve hoặc giá trị mặc định nếu có | Hiển thị dữ liệu, nhưng phải bảo vệ trường hợp không có giá trị/lỗi |
| **hasValue()** | Có giá trị hợp lệ và giúp thu hẹp kiểu | Trước khi truy cập các thuộc tính bắt buộc của kết quả |
| **status()** | Trạng thái cụ thể: idle, loading, reloading, resolved, error, local | Tách các tình huống nghiệp vụ khác nhau |
| **isLoading()** | Loader đang chạy ở trạng thái loading/reloading | Hiển thị tiến trình tải |
| **error()** | Error của lượt tải thất bại hoặc undefined | Thông báo thất bại, nút thử lại |
| **reload()** | Yêu cầu chạy lại loader cho params hiện hành | Refresh/trial sau lỗi, không đổi khóa yêu cầu |

Với hành vi API Resource hiện đại, có thể diễn giải:

| **status()** | **value()** thông thường | **isLoading()** | Ý nghĩa |
| --- | --- | --- | --- |
| **'idle'** | undefined | false | Không có params hợp lệ; loader không chạy |
| **'loading'** | undefined | true | Đang tải vì params thay đổi |
| **'resolved'** | Dữ liệu vừa resolve | false | Loader đã hoàn thành thành công |
| **'error'** | Đọc value() có thể ném lỗi | false | Loader thất bại; đọc error() thay vì value() |
| **'reloading'** | Có thể giữ giá trị thành công trước | true | reload() đang tải lại cùng params |
| **'local'** | Giá trị được set/update trực tiếp | false | Giá trị Resource đã được cập nhật cục bộ |

Với **defaultValue** được cấu hình, hành vi giá trị mặc định cần được xét cùng status; không mặc định mọi resource đều có value undefined. Trạng thái **loading** và **reloading** khác nhau quan trọng về trải nghiệm: khi đổi params, kết quả cũ không nên được hiển thị như dữ liệu đúng cho params mới; khi reload cùng params, có thể giữ snapshot trước để không làm giao diện nhấp nháy.

### Không đọc value() vô điều kiện trong trạng thái lỗi

~~~typescript
import { computed } from '@angular/core';

// courses là ResourceRef đã được tạo ở component.
const courseTitles = computed(() => {
  if (!courses.hasValue()) {
    return [] as string[];
  }

  return courses.value().map((course) => course.title);
});
~~~

**hasValue()** có chức năng guard, đặc biệt quan trọng nếu value() có thể throw trong trạng thái error. Tránh:

~~~typescript
// DỄ SAI: value() có thể undefined hoặc ném khi Resource error.
const titles = computed(() => courses.value().map((item) => item.title));
~~~

Nếu muốn component phân biệt **thành công trả []** và **chưa nhận được dữ liệu**, hãy dùng status/hasValue chứ không dùng biểu thức fallback **value() ?? []** ở mọi nơi: fallback có thể giấu mất lỗi và làm UI trông như một lần tải rỗng thành công.

### Đọc error() có chọn lọc

~~~typescript
const message = computed(() => {
  if (courses.status() !== 'error') {
    return null;
  }

  return courses.error()?.message ?? 'Có lỗi khi tải dữ liệu.';
});
~~~

**error()** có kiểu lỗi, không phải nội dung HTTP tùy tiện từ server. Không nên hiển thị thẳng thông điệp thô chứa nội dung riêng tư hoặc stack trace cho end user. Có thể map lỗi sang thông điệp thân thiện trong giao diện, đồng thời báo telemetry phù hợp ở nơi chuyên trách.

## 7. Params thay đổi: hủy cũ, tải mới và tránh kết quả lạc hậu

Giả định màn hình chi tiết sản phẩm có một Signal **productId**. Người dùng chọn A, rồi nhanh chóng chọn B trước khi A tải xong.

~~~text
Thời gian             0 ms       100 ms              260 ms      400 ms
                      │             │                    │           │
productId()           A             B                    B           B
                      │             │                    │           │
loader A              START  ────── ABORT               (response A nếu có)
                      │             │                    x
loader B                            START ──────────── RESOLVE
                                                           │
resource.value()          không có dữ liệu A hợp lệ ──────> B
~~~

Resource tự quản lý thế hệ yêu cầu theo **params**. Khi params mới xuất hiện trong lúc loader cũ đang chạy, nó hủy lượt tải cũ và cung cấp **abortSignal** tương ứng. Nếu loader dùng **fetch** cùng signal đó, fetch có thể bị abort; nếu loader trả một Promise không hỗ trợ hủy, resource vẫn quản lý việc chỉ nhận kết quả thuộc lượt hợp lệ, nhưng **công việc bên ngoài có thể tiếp tục chạy**.

Một loader đúng:

~~~typescript
loader: async ({ params, abortSignal }): Promise<Product> => {
  const response = await fetch(
    '/api/products/' + encodeURIComponent(params),
    { signal: abortSignal },
  );

  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  return (await response.json()) as Product;
}
~~~

Khi **abortSignal** bị kích hoạt:

- Promise từ fetch thường reject với lỗi hủy, thay vì trả dữ liệu.
- Resource quản lý status theo yêu cầu hiện hành, không lấy response A làm giá trị của B.
- Không nên tự đưa lỗi hủy của A vào trạng thái **error của B**.
- **Server có thể đã nhận/yêu cầu xử lý request A**, nên giảm số response được hiển thị không nhất thiết đồng nghĩa server tránh được toàn bộ chi phí.

### Vì sao không đọc params Signal lại sau await?

~~~typescript
// RỦI RO: đọc lại ID hiện hành có thể khác ID của response.
loader: async ({ params, abortSignal }) => {
  const response = await fetch('/api/products/' + params, {
    signal: abortSignal,
  });

  const product = await response.json();

  // Không gắn response của params cũ bằng một selectedId mới:
  return {
    ...product,
    requestedId: selectedId(),
  };
}
~~~

Đoạn này có thể trả product của A nhưng gắn nhãn requestedId B nếu Signal đổi giữa hai await. **params trong tham số loader là snapshot cho lần tải này**. Hãy dùng nó khi cần biết yêu cầu dữ liệu thuộc khóa nào:

~~~typescript
loader: async ({ params, abortSignal }) => {
  const response = await fetch(
    '/api/products/' + encodeURIComponent(params),
    { signal: abortSignal },
  );

  if (!response.ok) throw new Error('HTTP ' + response.status);

  const product = (await response.json()) as Product;
  return { ...product, requestedId: params };
}
~~~

Dù Resource kiểm soát kết quả của lượt cũ, **side effect tự gọi bên trong loader** như ghi vào một global store hoặc gửi sự kiện nghiệp vụ **không tự bị hoàn tác**. Loader nên ưu tiên **trả về dữ liệu**, không tự phát ra các cập nhật state toàn cục từ những callback không kiểm soát.

## 8. previous.status, reload() và việc giữ dữ liệu cũ

Hàm loader nhận một object thường có ba thuộc tính:

~~~typescript
loader: async ({ params, previous, abortSignal }) => {
  // params: khóa/dữ liệu của lượt tải này
  // previous.status: trạng thái Resource trước lượt mới
  // abortSignal: tín hiệu hủy của lượt này
  return loadData(params, abortSignal);
}
~~~

**previous** cung cấp metadata như **status** của Resource trước đó. Nó **không phải một response cũ đầy đủ** để bạn tùy tiện lấy dữ liệu từ đó rồi áp cho key mới. Nếu cần cache snapshot theo key hoặc giữ dữ liệu stale có chủ đích, hãy mô hình hóa ở tầng state/cache rõ ràng.

Ví dụ ghi nhận vì sao loader được gọi:

~~~typescript
const userResource = resource({
  params: () => selectedUserId(),

  loader: async ({ params, previous, abortSignal }) => {
    console.debug('Tải User:', params, 'trạng thái trước:', previous.status);

    const response = await fetch(
      '/api/users/' + encodeURIComponent(params),
      { signal: abortSignal },
    );

    if (!response.ok) throw new Error('HTTP ' + response.status);

    return (await response.json()) as User;
  },
});
~~~

Đoạn này giả định **selectedUserId** là Signal<string | undefined> và **User** được khai báo trong ứng dụng. **previous.status** giúp theo dõi bối cảnh lần tải; không thay thế **isLoading()/status()** ở nơi hiển thị.

### reload không có nghĩa params thay đổi

~~~typescript
// ID hiện hành vẫn là 'u-1'.
userResource.reload();
~~~

Resource gọi lại loader cho **params hiện tại**. Với cùng khóa yêu cầu, giao diện có thể giữ value cũ và báo trạng thái **reloading**, cho phép người dùng xem dữ liệu đã nhận trong lúc chờ kết quả mới.

Nếu resource đang **idle** do params undefined, reload thường không có gì để thực hiện; nên vô hiệu hóa nút reload khi không có yêu cầu hợp lệ. **reload()** không phải API gán dữ liệu và không đảm bảo sẽ luôn bắt đầu một request mới trong mọi trạng thái (chẳng hạn khi đã loading).

### Giao diện phân biệt tải mới và tải lại

~~~html
@let mode = userResource.status();

@if (mode === 'idle') {
  <p>Chọn người dùng.</p>
} @else if (mode === 'error') {
  <p role="alert">Không thể tải dữ liệu.</p>
  <button type="button" (click)="userResource.reload()">Thử lại</button>
} @else {
  @if (userResource.isLoading()) {
    <p role="status">
      {{ mode === 'reloading' ? 'Đang làm mới...' : 'Đang tải...' }}
    </p>
  }

  @if (userResource.hasValue()) {
    <p>{{ userResource.value().displayName }}</p>
  }
}
~~~

Khi **reloading** giữ dữ liệu trước, điều quan trọng là nhận biết nó có thể **chưa phải bản mới nhất**. Nếu cần bảo đảm dữ liệu mới hoàn toàn trước khi cho phép hành động (ví dụ cập nhật giá/giao dịch), có thể vô hiệu hóa tác vụ dựa trên trạng thái tải lại.

### Không dùng reload để mô phỏng thay key

Nếu UI chuyển từ user A sang user B, hãy cập nhật **selectedUserId.set('B')**. Đừng chỉ gọi reload() rồi hy vọng loader đọc Signal B ở nơi khác; làm vậy làm mất sự rõ ràng của quan hệ **params → loader**.

## 9. Params nhiều trường: filter, page và object identity

Một màn hình danh sách thường cần nhiều tham số:

~~~typescript
type CatalogParams = {
  categoryId: string;
  page: number;
  keyword: string;
};

readonly categoryId = signal('all');
readonly page = signal(1);
readonly keyword = signal('');

readonly catalog = resource({
  params: (): CatalogParams => ({
    categoryId: this.categoryId(),
    page: this.page(),
    keyword: this.keyword().trim(),
  }),

  loader: async ({ params, abortSignal }): Promise<readonly Product[]> => {
    const query = new URLSearchParams({
      category: params.categoryId,
      page: String(params.page),
      q: params.keyword,
    });

    const response = await fetch('/api/catalog?' + query.toString(), {
      signal: abortSignal,
    });

    if (!response.ok) throw new Error('HTTP ' + response.status);

    return (await response.json()) as readonly Product[];
  },
});
~~~

Đây là đoạn thân của một component Angular; **Product** là DTO cần khai báo. Cả ba Signal đọc trong params đều tạo dependency reactive. Nếu thay **categoryId**, có thể cần đặt **page = 1** theo quy tắc nghiệp vụ; Resource chỉ điều phối việc tải, không tự biết quy tắc phân trang đó.

### Tránh object params mới không cần thiết

Khi params trả object literal, mỗi lần hàm thực sự được tính lại có thể tạo **reference mới**. Nếu một dependency thay đổi nhưng sau chuẩn hóa params vẫn có cùng giá trị nghiệp vụ, một object mới có thể khiến resource coi đó là yêu cầu mới.

Ví dụ, người dùng đổi keyword từ **'angular'** sang **' angular '**; nếu params luôn tạo object mới, cả hai có keyword sau trim là **'angular'** nhưng reference khác. Có thể tránh bằng cách:

- Chuẩn hóa đầu vào **trước khi set Signal** nếu nghiệp vụ cho phép.
- Tách các Signal primitive quan trọng để giữ identity khi không đổi.
- Dùng **computed** với equality so sánh đúng tập trường, trả object params ổn định khi giá trị nghiệp vụ bằng nhau.
- Không thêm **Date.now()**, object bất ổn hoặc giá trị random vào params nếu không muốn mỗi lần tính tạo request mới.

Ví dụ computed params có comparator:

~~~typescript
import { computed, resource, signal } from '@angular/core';

type Query = {
  category: string;
  keyword: string;
};

const category = signal('all');
const rawKeyword = signal('');

const normalizedQuery = computed(
  (): Query => ({
    category: category(),
    keyword: rawKeyword().trim(),
  }),
  {
    equal: (a, b) =>
      a.category === b.category &&
      a.keyword === b.keyword,
  },
);

const results = resource({
  params: () => normalizedQuery(),
  loader: ({ params, abortSignal }) => fetchCatalog(params, abortSignal),
});
~~~

**fetchCatalog** là hàm minh họa trả **Promise** dữ liệu và nhận AbortSignal. Khi rawKeyword thay đổi nhưng giá trị sau trim không đổi, computed có thể chặn notification downstream theo equality của nó.

**Không mutate Query object trong normalizedQuery** rồi hy vọng comparator tự phát hiện thay đổi sâu. Equality chỉ giúp so sánh snapshot; state đầu vào vẫn cần được cập nhật bất biến.

### Khi có nhiều Signal đổi trong một thao tác

Chẳng hạn đổi danh mục và reset page:

~~~typescript
selectCategory(id: string): void {
  this.categoryId.set(id);
  this.page.set(1);
}
~~~

Tùy thời điểm Angular xử lý các cập nhật reactive, resource có thể quan sát một trạng thái đã được gom hoặc một số trạng thái trung gian; **đừng lấy việc tự động coalescing làm đảm bảo về nghiệp vụ**. Nếu cặp category/page phải luôn đồng bộ như một giao dịch, cân nhắc giữ chúng trong **một Signal state** và cập nhật cùng một lần:

~~~typescript
readonly filters = signal({
  categoryId: 'all',
  page: 1,
  keyword: '',
});

selectCategory(id: string): void {
  this.filters.update((current) => ({
    ...current,
    categoryId: id,
    page: 1,
  }));
}
~~~

Sau đó **params** có thể đọc **filters()** và chuẩn hóa. Mô hình một state chung giúp tránh cặp tham số không hợp lệ; đổi lại cần updater bất biến để Signal thông báo chính xác.


## 10. Loader Promise cần dọn công việc và xử lý lỗi đúng cấp

Khi viết loader, ta cần kiểm tra **bốn đường đi**: resolve dữ liệu, reject do lỗi thật, bị abort do params thay đổi và owner bị destroy.

### Một hàm fetch riêng giúp code dễ test

~~~typescript
export type Course = {
  id: string;
  title: string;
};

export async function loadCourses(
  category: string,
  abortSignal: AbortSignal,
): Promise<readonly Course[]> {
  const response = await fetch(
    '/api/courses?category=' + encodeURIComponent(category),
    { signal: abortSignal },
  );

  if (!response.ok) {
    throw new Error(
      'Không tải được khóa học, mã HTTP ' + response.status,
    );
  }

  const data: unknown = await response.json();

  if (!Array.isArray(data)) {
    throw new Error('Dữ liệu khóa học phải là một mảng.');
  }

  // Kiểm tra cơ bản: ứng dụng production có thể dùng schema validator.
  const valid = data.every(
    (entry) =>
      typeof entry === 'object' &&
      entry !== null &&
      typeof entry.id === 'string' &&
      typeof entry.title === 'string',
  );

  if (!valid) {
    throw new Error('Dữ liệu khóa học không đúng cấu trúc.');
  }

  return data as Course[];
}
~~~

Hàm trên có **hợp đồng đầu ra Promise<Course[]>** và nhận **AbortSignal** do caller cung cấp. Trong resource:

~~~typescript
readonly categoryId = signal('angular');

readonly courses = resource({
  params: () => this.categoryId(),
  loader: ({ params, abortSignal }) =>
    loadCourses(params, abortSignal),
});
~~~

**Tách loader khỏi component** giúp kiểm thử riêng logic HTTP và validation. Resource chỉ cần kiểm thử việc truyền params/abortSignal và chuyển trạng thái.

### HTTP 204, body rỗng và dữ liệu không đúng schema

Không phải mọi API đều trả JSON khi thành công. Nếu endpoint trả **204 No Content**, gọi **response.json()** có thể reject dù **response.ok = true**. Hãy xác định rõ hợp đồng:

- Nếu 204 đại diện danh sách rỗng hợp lệ, có thể trả **[]**.
- Nếu 204 không hợp lệ với endpoint, throw lỗi giao thức.
- Nếu API trả **null** khi không có dữ liệu, quyết định **null có phải kết quả hợp lệ** hay phải chuyển thành empty/not-found.
- Không mặc định **Promise resolve(undefined)** có nghĩa cùng tình huống **params undefined**: một bên là **kết quả của loader**, bên kia là **không có yêu cầu**.

Ví dụ một nhánh 204 có chủ đích:

~~~typescript
if (response.status === 204) {
  return [] as Course[];
}

if (!response.ok) {
  throw new Error('HTTP ' + response.status);
}

return (await response.json()) as Course[];
~~~

### Không nuốt lỗi rồi trả một dữ liệu giả mà không thông báo

~~~typescript
// DỄ GÂY HIỂU LẦM:
loader: async ({ params, abortSignal }) => {
  try {
    return await loadCourses(params, abortSignal);
  } catch {
    return [];
  }
}
~~~

Đoạn này biến **mất mạng**, **server 500**, **schema lỗi** và **không có khóa học** thành một tình huống **resolved([])**. Resource không có cơ hội thể hiện error; giao diện có thể báo sai “không có dữ liệu”.

Nếu nghiệp vụ cho phép fallback, hãy phân biệt **nguồn dữ liệu dự phòng** bằng kiểu kết quả:

~~~typescript
type ResultWithSource<T> =
  | { source: 'network'; value: T }
  | { source: 'fallback'; value: T; warning: string };

loader: async ({ params, abortSignal }): Promise<
  ResultWithSource<readonly Course[]>
> => {
  try {
    return {
      source: 'network',
      value: await loadCourses(params, abortSignal),
    };
  } catch (error) {
    if (abortSignal.aborted) throw error;

    return {
      source: 'fallback',
      value: [],
      warning: 'Đang hiển thị dữ liệu dự phòng.',
    };
  }
}
~~~

Đây là **mẫu lựa chọn nghiệp vụ**, không phải mặc định bắt buộc. Với lỗi cần người dùng thử lại, **throw** để Resource chuyển sang **error** thường trung thực hơn. Đặc biệt, đừng coi **AbortError của yêu cầu bị thay** là tín hiệu để trả một mảng dự phòng cho yêu cầu mới.

## 11. Debounce trước resource: giảm số loader được khởi tạo

Một ô tìm kiếm có thể nhận 10–20 ký tự liên tiếp. Nếu **params** đọc trực tiếp Signal thay đổi ở mỗi lần gõ, Resource có thể liên tục bắt đầu loader rồi abort loader cũ. Điều đó tránh kết quả lạc hậu nhưng **không đảm bảo giảm số request đã tới server**.

Có thể tạo hai Signal:

- **rawInput**: giá trị đang gõ, dùng để cập nhật UI ngay.
- **stableQuery**: giá trị đã qua khoảng yên lặng, dùng làm params của resource.

Ví dụ sử dụng **toObservable** và RxJS debounce:

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  resource,
  signal,
} from '@angular/core';
import {
  takeUntilDestroyed,
  toObservable,
} from '@angular/core/rxjs-interop';
import {
  debounceTime,
  distinctUntilChanged,
  map,
} from 'rxjs';

type Suggestion = { id: string; label: string };

@Component({
  standalone: true,
  selector: 'app-search-suggestions',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './search-suggestions.html',
})
export class SearchSuggestionsComponent {
  readonly rawInput = signal('');
  readonly stableQuery = signal('');

  readonly suggestions = resource({
    params: () => {
      const query = this.stableQuery();
      return query.length >= 2 ? query : undefined;
    },

    loader: async ({ params, abortSignal }): Promise<
      readonly Suggestion[]
    > => {
      const response = await fetch(
        '/api/suggestions?q=' + encodeURIComponent(params),
        { signal: abortSignal },
      );

      if (!response.ok) throw new Error('HTTP ' + response.status);
      return (await response.json()) as Suggestion[];
    },
  });

  constructor() {
    toObservable(this.rawInput).pipe(
      map((value) => value.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      takeUntilDestroyed(),
    ).subscribe((query) => {
      this.stableQuery.set(query);
    });
  }

  onInput(value: string): void {
    this.rawInput.set(value);
  }
}
~~~

Template:

~~~html
<input
  #searchBox
  type="search"
  [value]="rawInput()"
  (input)="onInput(searchBox.value)"
  placeholder="Tìm gợi ý..."
/>

@if (rawInput().trim() !== stableQuery()) {
  <p>Đã nhận từ khóa, đang chờ trước khi tìm...</p>
}

@if (suggestions.isLoading()) {
  <p role="status">Đang tải gợi ý...</p>
}

@if (suggestions.status() === 'error') {
  <p role="alert">Không tải được gợi ý.</p>
} @else if (suggestions.hasValue()) {
  <ul>
    @for (item of suggestions.value(); track item.id) {
      <li>{{ item.label }}</li>
    }
  </ul>
}
~~~

**toObservable** tạo một luồng quan sát Signal; debounceTime chờ khoảng yên lặng 250 ms; distinctUntilChanged giảm giá trị trùng; takeUntilDestroyed dọn subscription khi component bị hủy. **stableQuery** là params của resource, nên chỉ sau khi qua debounce mới bắt đầu fetch.

**Đánh đổi quan trọng:** Trong 250 ms chờ từ khóa mới, Resource **vẫn có params stableQuery cũ**. Nếu HTTP của từ khóa cũ đã chạy, nó **có thể tiếp tục và thậm chí hoàn tất** trong khoảng này. Giao diện đang hiển thị rawInput mới nhưng chưa cập nhật resource params. Điều đó chấp nhận được nếu UX chủ đích **giữ kết quả cũ với nhãn stale/chờ**. Nếu yêu cầu *hủy ngay khi rawInput đổi*, cần thiết kế khác.

### Hủy ngay nhưng trì hoãn gửi HTTP bên trong loader

Có thể cho resource **đổi params ngay theo rawInput**, nhưng loader **chờ trước khi gọi fetch** bằng một Promise có khả năng abort. Như vậy:

- Ý định mới làm resource bỏ ngay lượt trước.
- Trong lúc chờ, UI phản ánh loading/waiting theo yêu cầu mới.
- Nếu có ý định khác trong khoảng chờ, timer bị abort và **không gửi HTTP cho lượt cũ**.

Hàm delay có hỗ trợ AbortSignal:

~~~typescript
export function abortableDelay(
  milliseconds: number,
  signal: AbortSignal,
): Promise<void> {
  return new Promise<void>((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException('Đã hủy', 'AbortError'));
      return;
    }

    const onAbort = (): void => {
      clearTimeout(handle);
      reject(new DOMException('Đã hủy', 'AbortError'));
    };

    const handle = setTimeout(() => {
      signal.removeEventListener('abort', onAbort);
      resolve();
    }, milliseconds);

    signal.addEventListener('abort', onAbort, { once: true });
  });
}
~~~

Kết hợp vào Resource:

~~~typescript
readonly rawInput = signal('');

readonly suggestions = resource({
  params: () => {
    const query = this.rawInput().trim();
    return query.length >= 2 ? query : undefined;
  },

  loader: async ({ params, abortSignal }) => {
    await abortableDelay(250, abortSignal);

    const response = await fetch(
      '/api/suggestions?q=' + encodeURIComponent(params),
      { signal: abortSignal },
    );

    if (!response.ok) throw new Error('HTTP ' + response.status);
    return (await response.json()) as Suggestion[];
  },
});
~~~

Khi loader đang đợi 250 ms và params đổi, Angular phát abortSignal; **abortableDelay** clear timer và reject. Fetch của lượt cũ chưa được gọi. Nếu fetch đã bắt đầu, tín hiệu hủy cũng được truyền tới fetch để hủy request khi có thể.

**Đổi lại**, Resource có thể báo **loading** ngay khi bắt đầu khoảng chờ — trạng thái đó bao gồm cả **đang chờ chính sách** chứ không chỉ thời gian network. Nếu cần hiển thị hai nhãn **waiting** và **loading HTTP** riêng, phải có state điều phối bổ sung, không suy diễn chỉ từ isLoading().

### Chọn thiết kế nào?

| Thiết kế | Bắt đầu resource khi nào? | Hủy dữ liệu cũ | Chi phí/UX |
| --- | --- | --- | --- |
| **rawInput → resource(params)** | Khi rawInput thay | Khi params mới được xử lý | Phản hồi nhanh, có thể bắt nhiều HTTP |
| **rawInput → debounce → stableQuery → resource** | Sau khoảng im lặng | Chỉ khi stableQuery mới được đưa vào resource | Ít request nhưng có khoảng hiển thị kết quả cũ |
| **rawInput → resource → abortableDelay trong loader** | Ngay khi params thay | Cơ chế hủy gắn với params hiện hành | Hủy sớm, tránh HTTP trong khoảng chờ, cần mô hình hóa waiting |

Chính sách nào đúng phụ thuộc vào yêu cầu sản phẩm. **Không có một toán tử debounce hay một Resource config tối ưu trong mọi bối cảnh**.

## 12. Resource không tự là cache toàn ứng dụng

**Resource** giữ giá trị và trạng thái cho một instance. Nó **không mặc định** cung cấp cache theo nhiều key, TTL, deduplication giữa mọi component hoặc cơ chế invalidation của toàn ứng dụng.

Giả sử:

~~~typescript
@Component({
  standalone: true,
  selector: 'app-product-card',
  template: '<p>Chi tiết sản phẩm</p>',
})
export class ProductCardComponent {
  readonly productId = signal('P-1');

  readonly product = resource({
    params: () => this.productId(),
    loader: ({ params, abortSignal }) =>
      loadProduct(params, abortSignal),
  });
}
~~~

Hai instance **ProductCardComponent** có hai instance Resource độc lập. Cùng params **'P-1'** không có nghĩa chỉ một Promise/load duy nhất chạy. Nếu cần chia sẻ, có thể đặt Resource trong **service/store có scope phù hợp** và cho các component đọc cùng một instance, hoặc có cache key ở tầng dữ liệu.

### Service giữ một Resource dùng chung

~~~typescript
import { Injectable, resource, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class SelectedProductStore {
  readonly productId = signal<string | undefined>(undefined);

  readonly product = resource({
    params: () => this.productId(),
    loader: ({ params, abortSignal }) =>
      loadProduct(params, abortSignal),
  });

  select(id: string): void {
    this.productId.set(id);
  }
}
~~~

**loadProduct** là hàm Promise có hỗ trợ abort. Nhiều component đọc **cùng instance SelectedProductStore** có thể quan sát cùng Resource. Nhưng store này chỉ lưu **một lựa chọn sản phẩm hiện hành**: nếu A chọn P-1 và B chọn P-2, hai consumer ảnh hưởng lẫn nhau. Nó **không phải** một cache đa key.

Vì là **providedIn: 'root'**, Resource sống theo owner/root injector phù hợp, không tự destroy khi một component riêng rời đi. Nếu dữ liệu chỉ phục vụ một màn hình/panel, có thể cung cấp store tại **providers** của component thay vì root. Phạm vi DI và thời gian giữ dữ liệu là quyết định kiến trúc.

### defaultValue và cập nhật cục bộ

Một resource có thể được tạo với **defaultValue** để có một giá trị mặc định khi chưa có kết quả:

~~~typescript
const courses = resource({
  defaultValue: [] as readonly Course[],
  params: () => selectedCategory(),
  loader: ({ params, abortSignal }) =>
    loadCourses(params, abortSignal),
});
~~~

Điều này giúp kiểu giá trị có sẵn một mảng mặc định, nhưng **không có nghĩa** trạng thái đang loading/idle tương đương một lần tải thành công rỗng. Luôn đọc **status()** để quyết định thông điệp hiển thị.

Resource cũng có thể hỗ trợ cập nhật value cục bộ qua **set/update**, với trạng thái **local**. Dùng khả năng đó khi bạn **biết rõ owner của giá trị** và có chiến lược đồng bộ lại server. Ví dụ chỉ cho một thao tác sửa nhãn UI tạm thời:

~~~typescript
if (courses.hasValue()) {
  courses.value.update((current) => [
    ...current,
    { id: 'draft', title: 'Bản xem trước' },
  ]);
}
~~~

Đây chỉ sửa giá trị Resource tại client; **không tự gửi HTTP ghi dữ liệu**. Khi params đổi hoặc loader tải lại, giá trị cục bộ có thể bị thay bởi dữ liệu mới. Với các cập nhật optimistic quan trọng, cần quản lý thành công/thất bại và rollback ở tầng state phù hợp, không coi resource.value.update là một giao dịch đã lưu server.


## 13. Kiểm thử resource bằng loader Promise điều khiển được

Kiểm thử Resource không chỉ là đợi API trả về rồi kiểm tra DOM. Những ca quan trọng nhất nằm ở **thời điểm chưa có kết quả**:

- **params = undefined**: chưa gọi loader.
- **params chuyển sang A**: loader A nhận đúng A và một AbortSignal chưa bị hủy.
- **params chuyển sang B khi A pending**: signal của A bị abort; loader B được khởi tạo.
- **Promise A resolve muộn**: Resource không được hiển thị dữ liệu A như kết quả hiện hành của B.
- **Promise B resolve**: Resource trở thành resolved với B.
- **owner destroy**: yêu cầu đang chờ bị abort.
- **Promise reject do lỗi thật**: status error và thông tin lỗi có thể được quan sát.

Cần một fake loader mà test có thể quyết định chính xác khi nào resolve/reject, không dùng timeout thật hoặc chờ network thật.

### 13.1. Dựng một gateway giả có Promise trì hoãn

~~~typescript
import { Injectable } from '@angular/core';

export type Course = {
  id: string;
  title: string;
};

export type PendingCourseCall = {
  category: string;
  signal: AbortSignal;
  resolve: (courses: readonly Course[]) => void;
  reject: (reason: unknown) => void;
};

@Injectable()
export class DeferredCoursesGateway {
  readonly calls: PendingCourseCall[] = [];

  load(
    category: string,
    signal: AbortSignal,
  ): Promise<readonly Course[]> {
    return new Promise<readonly Course[]>((resolve, reject) => {
      this.calls.push({ category, signal, resolve, reject });
    });
  }
}
~~~

Fake này **không tự reject khi signal bị abort**, có chủ đích. Nó giúp kiểm tra hai vấn đề độc lập:

1. Resource có **gửi tín hiệu hủy** cho lượt cũ không?
2. Nếu một thư viện ngoài không hủy Promise được và **trả kết quả muộn**, Resource có **bỏ qua kết quả hết hiệu lực** không?

Nếu muốn kiểm tra thực sự **fetch bị abort**, dùng một fake fetch nhận AbortSignal hoặc HTTP test riêng. Fake này chỉ chứng minh quan hệ **params → loader → AbortSignal → result**.

### 13.2. Host component tạo resource trong injection context

~~~typescript
import {
  Component,
  inject,
  resource,
  signal,
} from '@angular/core';
import {
  DeferredCoursesGateway,
} from './deferred-courses-gateway';

@Component({
  standalone: true,
  selector: 'app-resource-test-host',
  template: '',
})
export class ResourceTestHostComponent {
  private readonly gateway = inject(DeferredCoursesGateway);

  readonly category = signal<string | undefined>(undefined);

  readonly courses = resource({
    params: () => this.category(),
    loader: ({ params, abortSignal }) =>
      this.gateway.load(params, abortSignal),
  });
}
~~~

**resource(...)** được gọi trong field initializer khi Angular tạo component, nên có injection context hợp lệ. Khi component bị destroy, Resource thuộc owner tương ứng được dọn theo vòng đời Angular.

### 13.3. Test params undefined và một lượt tải thành công

~~~typescript
import { TestBed } from '@angular/core/testing';
import {
  DeferredCoursesGateway,
} from './deferred-courses-gateway';
import {
  ResourceTestHostComponent,
} from './resource-test-host';

describe('resource params + Promise loader', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [DeferredCoursesGateway],
    });
  });

  it('không gọi loader khi params undefined', () => {
    const fixture = TestBed.createComponent(ResourceTestHostComponent);
    const gateway = TestBed.inject(DeferredCoursesGateway);

    fixture.detectChanges();
    TestBed.tick();

    expect(fixture.componentInstance.courses.status()).toBe('idle');
    expect(gateway.calls.length).toBe(0);

    fixture.destroy();
  });

  it('resolve dữ liệu của category hợp lệ', async () => {
    const fixture = TestBed.createComponent(ResourceTestHostComponent);
    const component = fixture.componentInstance;
    const gateway = TestBed.inject(DeferredCoursesGateway);

    component.category.set('angular');
    fixture.detectChanges();
    TestBed.tick();

    expect(gateway.calls.length).toBe(1);
    expect(gateway.calls[0].category).toBe('angular');
    expect(gateway.calls[0].signal.aborted).toBeFalse();

    gateway.calls[0].resolve([
      { id: 'C-1', title: 'Angular Signals' },
    ]);

    await Promise.resolve();
    TestBed.tick();

    expect(component.courses.status()).toBe('resolved');
    expect(component.courses.hasValue()).toBeTrue();

    if (component.courses.hasValue()) {
      expect(component.courses.value()).toEqual([
        { id: 'C-1', title: 'Angular Signals' },
      ]);
    }

    fixture.destroy();
  });
});
~~~

**Lưu ý công cụ test:** ví dụ sử dụng **TestBed.tick()** để đồng bộ phần công việc Angular cần xử lý và **await Promise.resolve()** để nhường lượt cho microtask Promise. Lịch chạy chính xác của Resource có thể thay đổi giữa các phiên bản Angular và giữa runner/Zone; khi đưa vào dự án thật, cần điều chỉnh bước đồng bộ theo môi trường test. Tránh gọi **whenStable()** trong lúc có những Promise giả **cố ý chưa resolve**, vì test có thể đợi vô hạn.

### 13.4. Test A bị abort và B thắng dù A resolve muộn

~~~typescript
it('không áp dụng Promise của params cũ', async () => {
  const fixture = TestBed.createComponent(ResourceTestHostComponent);
  const component = fixture.componentInstance;
  const gateway = TestBed.inject(DeferredCoursesGateway);

  component.category.set('A');
  fixture.detectChanges();
  TestBed.tick();

  expect(gateway.calls.length).toBe(1);
  const callA = gateway.calls[0];

  component.category.set('B');
  fixture.detectChanges();
  TestBed.tick();

  expect(callA.signal.aborted).toBeTrue();
  expect(gateway.calls.length).toBe(2);

  const callB = gateway.calls[1];
  expect(callB.category).toBe('B');

  // Giả lập một thư viện vẫn resolve A dù đã nhận abort.
  callA.resolve([{ id: 'A-1', title: 'Dữ liệu A cũ' }]);

  await Promise.resolve();
  TestBed.tick();

  // Resource hiện hành đang chờ B, không trở thành success(A).
  expect(component.courses.status()).toBe('loading');

  callB.resolve([{ id: 'B-1', title: 'Dữ liệu B' }]);

  await Promise.resolve();
  TestBed.tick();

  expect(component.courses.status()).toBe('resolved');

  if (component.courses.hasValue()) {
    expect(component.courses.value()).toEqual([
      { id: 'B-1', title: 'Dữ liệu B' },
    ]);
  }

  fixture.destroy();
});
~~~

Điểm cần kiểm tra **không phải chỉ là signal.aborted = true**. Promise A có thể vẫn hoàn tất nếu thư viện không hợp tác hủy; Resource cần bảo đảm **giá trị hiển thị thuộc params hiện hành**.

### 13.5. Test error và owner destroy

~~~typescript
it('đưa lỗi loader vào status error', async () => {
  const fixture = TestBed.createComponent(ResourceTestHostComponent);
  const component = fixture.componentInstance;
  const gateway = TestBed.inject(DeferredCoursesGateway);

  component.category.set('broken');
  fixture.detectChanges();
  TestBed.tick();

  const call = gateway.calls[0];
  call.reject(new Error('API unavailable'));

  await Promise.resolve();
  TestBed.tick();

  expect(component.courses.status()).toBe('error');
  expect(component.courses.error()?.message).toContain('API unavailable');
  expect(component.courses.hasValue()).toBeFalse();

  fixture.destroy();
});

it('abort loader khi component owner bị destroy', () => {
  const fixture = TestBed.createComponent(ResourceTestHostComponent);
  const component = fixture.componentInstance;
  const gateway = TestBed.inject(DeferredCoursesGateway);

  component.category.set('angular');
  fixture.detectChanges();
  TestBed.tick();

  const call = gateway.calls[0];
  expect(call.signal.aborted).toBeFalse();

  fixture.destroy();
  expect(call.signal.aborted).toBeTrue();

  // Không cần resolve Promise trong test này để kiểm tra abort signal.
});
~~~

Nếu bộ test của dự án theo dõi Promise pending làm test chưa ổn định, nên thiết kế fake gateway **phản hồi AbortSignal bằng reject** hoặc hủy các tác vụ giả còn mở trong **afterEach**. Trong test production, test nào tạo Promise pending cần có chính sách dọn thực sự, không chỉ kiểm tra một flag rồi bỏ mặc task mãi.

### 13.6. Test reload cùng params

~~~typescript
it('reload tạo lượt tải mới cho cùng category', async () => {
  const fixture = TestBed.createComponent(ResourceTestHostComponent);
  const component = fixture.componentInstance;
  const gateway = TestBed.inject(DeferredCoursesGateway);

  component.category.set('angular');
  fixture.detectChanges();
  TestBed.tick();

  gateway.calls[0].resolve([{ id: '1', title: 'Bản đầu' }]);
  await Promise.resolve();
  TestBed.tick();

  expect(component.courses.status()).toBe('resolved');
  expect(gateway.calls.length).toBe(1);

  component.courses.reload();
  TestBed.tick();

  expect(gateway.calls.length).toBe(2);
  expect(gateway.calls[1].category).toBe('angular');
  expect(component.courses.isLoading()).toBeTrue();

  gateway.calls[1].resolve([{ id: '2', title: 'Bản mới' }]);
  await Promise.resolve();
  TestBed.tick();

  expect(component.courses.status()).toBe('resolved');

  if (component.courses.hasValue()) {
    expect(component.courses.value()[0].title).toBe('Bản mới');
  }

  fixture.destroy();
});
~~~

Tùy thời điểm chạy async trong môi trường test, bước **reload → loader mới** có thể cần một nhịp đồng bộ phù hợp. Bất biến quan trọng là **category không đổi**, nhưng số lượt loader tăng khi người dùng chủ động yêu cầu làm mới.

## 14. Kiểm thử fetch/AbortSignal khác với kiểm thử HttpClient

Trong bài này loader gọi **fetch** và trả Promise. Vì vậy, **HttpTestingController** của Angular **không tự chặn các lời gọi fetch() gốc**. Viết:

~~~typescript
const response = await fetch('/api/courses', {
  signal: abortSignal,
});
~~~

không tương đương với:

~~~typescript
const response$ = httpClient.get<readonly Course[]>('/api/courses');
~~~

Hai transport có cơ chế kiểm thử, interceptor và teardown khác nhau. Khi dùng fetch trong loader, có thể:

- Truyền một service **FetchGateway** được inject và mock trong TestBed.
- Truyền một **fetch function** qua adapter có thể thay thế bằng fake trong test.
- Dùng công cụ mock/network interception phù hợp với fetch của môi trường.
- Giữ test Resource **không phụ thuộc mạng** bằng deferred Promise như phần 13, rồi kiểm tra transport riêng.

Nếu dự án cần **HttpClient interceptors, HttpTestingController, policy xác thực, retry và tracing đã chuẩn hóa trong Angular**, cân nhắc **httpResource** hoặc mô hình HttpClient/RxJS phù hợp.

### Không ép HTTP Observable thành Promise mà bỏ mất hủy

~~~typescript
// Cần cân nhắc kỹ trước khi dùng với loader Promise:
loader: async () => {
  return await firstValueFrom(httpClient.get<Data>('/api/data'));
}
~~~

**firstValueFrom** tạo subscription tới HttpClient, nhưng nếu loader của Resource bị hủy, **AbortSignal không tự động unsubscribe subscription do firstValueFrom tạo ra**. Về mặt Resource, kết quả cũ có thể bị bỏ qua; nhưng request phía HttpClient vẫn có thể đang hoạt động cho tới khi nguồn tự phát/complete.

Nếu buộc phải chuyển Observable thành Promise, cần liên kết **abortSignal** với teardown của Observable một cách đúng đắn. Thường đơn giản và sáng rõ hơn khi dùng **rxResource/httpResource** cho một nguồn vốn là Observable, thay vì tự viết cầu nối dễ sai.

## 15. So sánh các công cụ tải dữ liệu trong Angular

| Công cụ | Nguồn đầu vào | Kết quả cho template | Chính sách hủy/điều phối phù hợp | Tình huống chọn |
| --- | --- | --- | --- | --- |
| **resource({params, loader})** | Params là reactive Signal; loader trả Promise | Resource value/status/error/isLoading | AbortSignal cho từng lượt params | Đọc một giá trị async theo key/params |
| **httpResource** | Request HTTP reactive qua Angular HTTP stack | Resource-like signals | Hủy HTTP theo request reactive | Muốn tận dụng HttpClient/interceptors/test backend |
| **rxResource** | Params reactive; stream loader trả Observable | Resource-like signals | Subscription của Observable được quản lý theo params | Data source đã là RxJS Observable |
| **toSignal(observable$)** | Observable được xây dựng sẵn | Một Signal chứa giá trị hiện hành | Dựa vào các toán tử upstream và vòng đời subscription | Luồng RxJS đã được điều phối |
| **AsyncPipe** | Observable trong template | Binding được cập nhật theo emissions | Dọn subscription khi view/binding thay đổi | Hiển thị Observable không cần chuyển sang Signal |
| **NgRx Effect + Store** | Action stream và reducers/state | Selectors, Signals hoặc Observable từ store | Theo operator và action nghiệp vụ | State chia sẻ nhiều feature, quy tắc nghiệp vụ phức tạp |

### Resource và computed

**computed** dành cho dữ liệu đồng bộ, không có trạng thái Promise. Ví dụ **fullName = computed(() => firstName() + ' ' + lastName())** không cần resource.

### Resource và Angular effect(onCleanup)

**effect** thích hợp cho side effect với một API bên ngoài: thêm listener, tạo chart handle, ghi log hoặc đồng bộ một thiết bị. Bạn có thể tự gọi fetch trong effect và quản lý AbortController, nhưng lúc đó phải tự mô hình hóa value/status/error, race và cleanup.

**resource** chuyên biệt cho **giá trị async cần hiển thị**. Khi chỉ cần đọc dữ liệu theo params, resource giúp giảm boilerplate.

### Resource và switchMap

**switchMap** là toán tử của RxJS, dùng với luồng sự kiện/query thay đổi. Nó unsubscribe inner cũ khi outer phát giá trị mới. Nếu yêu cầu còn chứa debounce, kết hợp nhiều nguồn, concurrency hoặc cần xử lý sự kiện ở tốc độ cao, RxJS thường mang lại mô hình rõ ràng.

**resource** lấy **snapshot params hiện hành từ Signal**, điều phối Promise và trạng thái async. Không nên ép nó thay thế mọi nhu cầu xử lý stream liên tục.

### NgRx Effect khác Angular effect

Trong NgRx, **Effect** phản ứng với action stream và thường dùng **switchMap/concatMap/mergeMap/exhaustMap** để chọn chính sách chạy request. **Angular effect()** phản ứng với các Signal được đọc, có **onCleanup** khi rerun. Hai API có cùng từ “effect” nhưng hợp đồng và vòng đời khác nhau. Resource thích hợp với dữ liệu đọc async theo params; một quy trình ghi quan trọng có nhiều action thường thuộc service/NgRx Effect hơn.


## 16. SSR, hydration và phạm vi dữ liệu Resource

Khi dùng Angular **server-side rendering (SSR)**, việc gọi **fetch** không thể luôn giả định code chỉ chạy trong browser. Loader cần hoạt động với transport, URL và cơ chế cấu hình phù hợp cả môi trường server, nếu trang thực sự thực hiện lượt tải trên server.

Một vấn đề hay gặp: server đã tải dữ liệu để render HTML, nhưng client sau hydration lại tải đúng dữ liệu đó lần nữa. Các phiên bản Angular hiện đại có cơ chế liên kết Resource với trạng thái được truyền từ server sang client, chẳng hạn tùy chọn **id** của Resource. Đây là tính năng **phụ thuộc phiên bản**, cần đối chiếu tài liệu dự án khi dùng.

Ví dụ minh họa đối với dữ liệu **công khai**:

~~~typescript
readonly publicCatalog = resource({
  id: 'public-catalog',
  loader: async ({ abortSignal }) => {
    const response = await fetchPublicCatalog(abortSignal);
    return response;
  },
});
~~~

**fetchPublicCatalog** là hàm minh họa trả Promise dữ liệu công khai, có trách nhiệm xử lý URL phù hợp trên server và client. **id** cần nhận diện resource nhất quán và không trùng với những Resource khác trên trang dùng cùng cơ chế trao đổi kết quả.

**Cảnh báo bảo mật:** dữ liệu Resource được đưa vào HTML/TransferState có thể được người truy cập trang nhìn thấy, hoặc bị cache/chia sẻ nếu hạ tầng cấu hình sai. **Không dùng cơ chế SSR cache cho dữ liệu riêng tư theo người dùng** nếu chưa bảo đảm biên bảo mật theo phiên và chính sách cache. Không chỉ vì loader có authenticated request mà mặc định dữ liệu an toàn để serialize vào HTML.

### Resource không tự giải quyết mọi vấn đề cache

Một Resource có thể giữ dữ liệu trong instance của nó, nhưng không tự có đầy đủ:

- Chính sách **TTL** cho từng khóa.
- Cache đa khóa **productId → value**.
- Xóa dữ liệu khi đổi **user/tenant**.
- Quyền truy cập và version của bản ghi.
- Đồng bộ dữ liệu sau thao tác **POST/PATCH/DELETE**.
- Deduplication giữa nhiều trang/browser/session.
- Đồng bộ giữa server và client ngoài cơ chế được cấu hình rõ ràng.

Khi những yêu cầu này xuất hiện, cần một cache layer/store hoặc cơ chế invalidation riêng. Đừng chỉ gọi **reload()** rồi coi như đã có hệ thống cache hoàn chỉnh.

## 17. Sai sót phổ biến và cách sửa

| Sai sót | Vì sao gây lỗi? | Cách sửa |
| --- | --- | --- |
| **computed(() => fetch(...))** thay cho Resource | Computed trả Promise và không có hợp đồng trạng thái async/hủy rõ ràng | Dùng **resource({params,loader})** cho một giá trị bất đồng bộ |
| Đọc Signal định danh **chỉ trong loader** | Resource không biết dependency đó thuộc params reactive | Đọc Signal trong **params** và dùng snapshot params tại loader |
| Trả **{ id: undefined }** | Object vẫn là params đã được định nghĩa | Trả **undefined** từ params khi chưa đủ khóa |
| Dùng **if (!id)** với ID số 0 hợp lệ | Bỏ qua dữ liệu hợp lệ | Kiểm tra null/undefined theo domain |
| Không truyền **abortSignal** cho fetch | Resource có thể bỏ kết quả cũ nhưng công việc network còn tiếp tục | Truyền **{ signal: abortSignal }** vào fetch |
| Đọc Signal hiện hành sau **await** rồi gắn vào response cũ | Response A có thể bị gắn nhãn key B | Dùng snapshot **params** từ lượt loader |
| Không kiểm tra **response.ok** | HTTP 404/500 vẫn có thể resolve fetch Response | Kiểm tra status rồi throw lỗi phù hợp |
| **catch mọi lỗi → return []** | Biến lỗi thật thành resolved empty | Throw để Resource báo error hoặc dùng fallback có nhãn |
| Gọi **value().length** vô điều kiện | value() có thể undefined hoặc throw trong error | Dùng **hasValue()** và kiểm tra **status()** |
| Coi **params undefined** giống loader trả **[]** | Một bên không chạy, bên kia hoàn tất thành công | Dùng idle/empty/resolved đúng ý nghĩa |
| Lấy **isLoading() === false** làm bằng chứng success | Có thể idle hoặc error | Kiểm tra status/hasValue rõ ràng |
| Gọi **reload()** để đổi khóa | Reload cùng params; có thể lấy lại dữ liệu cũ | Cập nhật Signal của params |
| Dùng object params mới nhưng không chuẩn hóa | Có thể tạo request không cần thiết dù key nghiệp vụ giống nhau | Normalize và equality phù hợp |
| Đặt debounce trước cập nhật params rồi hiển thị kết quả cũ như mới | Trong khoảng chờ, Resource chưa biết query mới | Gắn nhãn waiting/stale hoặc hủy sớm bằng delay trong loader |
| Chuyển **HttpClient Observable** sang Promise không kết nối abort | Request có thể tiếp tục sau Resource cancel | Ưu tiên **httpResource/rxResource** hoặc liên kết teardown đúng |
| Dùng Resource cho một thao tác ghi bắt buộc phải thực hiện | Params đổi hoặc owner chết có thể hủy lượt ghi | Dùng luồng mutation nghiệp vụ có xác nhận và idempotency |
| Tạo Resource cho từng component rồi tưởng có cache chung | Mỗi instance độc lập có loader riêng | Chọn service/store scope hoặc cache rõ ràng |
| Quên lifecycle của root service | Root Resource có thể sống lâu hơn view dùng nó | Chọn owner theo phạm vi dữ liệu và làm rõ chính sách reset |
| Test fetch bằng HttpTestingController mà không có HttpClient | Test backend Angular không tự chặn fetch toàn cục | Mock fetch adapter hoặc test loader với deferred Promise |

### Phân biệt ba trường hợp “không có dữ liệu”

~~~text
Trường hợp A: chưa chọn khóa
params() = undefined
status() = idle
loader chưa chạy

Trường hợp B: tìm thành công nhưng không có phần tử
params() = "angular"
loader resolve []
status() = resolved
hasValue() = true

Trường hợp C: yêu cầu thất bại
params() = "angular"
loader reject Error
status() = error
error() có thông tin lỗi
~~~

Nếu UI đều hiển thị “Không tìm thấy” cho cả ba tình huống, người dùng không biết cần **nhập thêm**, **đổi bộ lọc** hay **thử lại khi lỗi**. Thiết kế Resource đúng là phải phân biệt chúng bằng state, không chỉ bằng giá trị fallback.

### Mỗi Promise resolve tương ứng một snapshot

Resource Promise loader phù hợp cho một kết quả cuối. Nếu cần hiển thị **progress events**, **nhiều bản tin trong một request** hoặc **dòng dữ liệu liên tục**, một Promise duy nhất không thể biểu diễn chuỗi notification đó. Có thể cần **stream resource**, **Observable**, hoặc một state machine theo sự kiện, tùy API được dự án sử dụng.

## 18. Bài tập tình huống và tự đối chiếu

### Bài tập A — Không tải khi ID chưa hợp lệ

Một màn hình có:

~~~typescript
const productId = signal<string | null>(null);

const product = resource({
  params: () => ({ id: productId() }),
  loader: ({ params, abortSignal }) =>
    loadProduct(params.id, abortSignal),
});
~~~

**Yêu cầu:** Tìm lỗi khi productId là null. Sửa params để loader **không chạy** khi chưa có ID. Xác định status mong đợi trước khi chọn sản phẩm.

**Tự đối chiếu:** Object **{ id: null }** vẫn là một params có giá trị; loader có thể bị gọi với ID không hợp lệ. Sửa:

~~~typescript
params: () => {
  const id = productId();
  return id === null ? undefined : { id };
}
~~~

Khi ID null, Resource ở trạng thái **idle** và không gọi loader. Nếu dùng kiểu number trong ứng dụng, kiểm tra null rõ ràng cũng giúp không bỏ ID 0 hợp lệ.

### Bài tập B — A về sau B

Người dùng chọn sản phẩm A tại 0 ms, rồi chọn B tại 50 ms. Promise A dự kiến resolve ở 300 ms; Promise B resolve ở 180 ms. Loader nhận AbortSignal nhưng API bên ngoài không thể abort công việc thực sự.

**Yêu cầu:** Resource cần làm gì ở 50, 180 và 300 ms? Việc gọi abort() có tự bảo đảm server không xử lý A không?

**Tự đối chiếu:**

- **50 ms:** Resource chuyển sang params B và phát abortSignal cho lượt A. Loader B được tạo theo lịch resource.
- **180 ms:** B resolve; Resource đưa dữ liệu B vào value và chuyển resolved.
- **300 ms:** A resolve muộn; Resource không được ghi đè kết quả hợp lệ của B.
- **AbortSignal** là tín hiệu cho nguồn hợp tác hủy; nếu nguồn không hỗ trợ hoặc request đã đến server, công việc A vẫn có thể chạy. Không suy diễn abort = rollback.

### Bài tập C — 404 bị hiển thị thành success

Loader viết:

~~~typescript
loader: async ({ params, abortSignal }) => {
  const response = await fetch('/api/products/' + params, {
    signal: abortSignal,
  });

  return response.json();
}
~~~

**Yêu cầu:** Vì sao một HTTP 404 có thể dẫn đến resolved thay vì error? Sửa loader.

**Tự đối chiếu:** **fetch** có thể resolve Response dù status là 404. Nếu body JSON lỗi hợp lệ, response.json() cũng resolve, làm resource coi như thành công. Sửa:

~~~typescript
if (!response.ok) {
  throw new Error('HTTP ' + response.status);
}

return await response.json();
~~~

Nên có validation hoặc kiểu DTO phù hợp trước khi dùng response trong UI.

### Bài tập D — Params nhiều trường gây request thừa

Người dùng nhập **'angular'**, rồi thêm khoảng trắng thành **'angular '**. Màn hình luôn tính:

~~~typescript
params: () => ({
  category: categoryId(),
  keyword: rawKeyword().trim(),
})
~~~

**Yêu cầu:** Vì sao có thể có một lượt tải mới dù hai giá trị nghiệp vụ sau trim giống nhau? Đề xuất cách sửa.

**Tự đối chiếu:** Hàm params tạo object mới ở mỗi lần tính; object reference mới có thể bị xem như khác với object trước. Chuẩn hóa trước khi ghi Signal, hoặc dùng computed params với comparator đúng theo **category/keyword**. Không đặt object mutation vào comparator và không dùng deep equality tốn kém nếu không cần.

### Bài tập E — Đếm request trước và sau debounce

Một người gõ các chuỗi:

| Thời điểm | Giá trị |
| --- | --- |
| 0 ms | A |
| 80 ms | An |
| 160 ms | Ang |
| 550 ms | Angu |

Giả định mỗi giá trị đều hợp lệ, không có giá trị mới sau 550 ms và debounceTime là **200 ms**.

**Yêu cầu:** Nếu mỗi giá trị đưa thẳng vào params, có thể bắt đầu tối đa bao nhiêu lượt loader theo các lần thay params? Nếu dùng stableQuery với debounceTime(200), các truy vấn nào được đưa vào Resource, tại thời điểm nào? Không tính retry/cache hay scheduling overhead.

**Tự đối chiếu:**

- Đưa trực tiếp từng giá trị vào params có thể tạo tối đa **4 lượt loader** (các lượt cũ có thể bị abort trước khi gửi HTTP hoàn chỉnh).
- Debounce 200 ms: A bị An thay ở 80 ms; An bị Ang thay ở 160 ms; **Ang** được phát ở **360 ms**; **Angu** được phát ở **750 ms**.
- Vì vậy, có **2 lần cập nhật stableQuery** dẫn tới tối đa 2 lượt loader hợp lệ. Kết quả còn tùy nguồn ban đầu và môi trường scheduling; các thời điểm là mô hình lý tưởng.
- Trong khoảng 550–750 ms, Resource vẫn có stableQuery **Ang**, nên phải cân nhắc có hiển thị kết quả cũ với nhãn đang chờ hay cần hủy ngay qua cách khác.

### Bài tập F — Reload khác thay params

Một Resource đang resolved với dữ liệu theo category **angular**. Người dùng bấm **Làm mới** mà không đổi category; sau đó đổi category sang **rxjs**.

**Yêu cầu:** Phân biệt hai chuỗi trạng thái và ý nghĩa của giá trị cũ.

**Tự đối chiếu:** **reload()** tạo một lượt tải mới cho cùng params angular, Resource có thể chuyển sang **reloading** và giữ dữ liệu cũ tạm thời cho UI. Khi category đổi sang rxjs, đó là một **yêu cầu mới**; Resource vào **loading** và không được hiển thị danh sách angular như thể đã là kết quả thành công của rxjs. State hiển thị cần gắn rõ khóa params của dữ liệu.

### Bài tập G — Chuyển HttpClient Observable sang Promise

Đồng nghiệp viết:

~~~typescript
const data = resource({
  params: () => selectedId(),
  loader: ({ params }) =>
    firstValueFrom(http.get<Data>('/api/data/' + params)),
});
~~~

**Yêu cầu:** Hợp đồng Promise có vẻ đúng, nhưng rủi ro hủy gì còn tồn tại khi params đổi? Nên cân nhắc công cụ nào khác?

**Tự đối chiếu:** **firstValueFrom** tự subscribe HTTP Observable nhưng không được liên kết trực tiếp với **abortSignal** của lượt resource, nên request HttpClient có thể không bị unsubscribe chỉ vì Resource hủy lượt cũ. Cân nhắc **httpResource** hoặc **rxResource** để dùng cơ chế hủy của Angular/RxJS. Nếu vẫn phải chuyển sang Promise, cần cầu nối abort/teardown được kiểm thử, không chỉ bỏ qua kết quả cũ.

### Bài tập H — Resource dùng chung nhưng không phải cache đa key

Hai component đều inject một **SelectedProductStore** cấp root, store có **selectedId Signal** và một Resource phụ thuộc selectedId. Component A chọn P-1, component B chọn P-2.

**Yêu cầu:** Các component có hai Resource riêng hay một Resource chung? Dữ liệu cuối sẽ thuộc ID nào? Nếu mỗi component cần ID độc lập nhưng vẫn muốn cache theo ID thì cần thiết kế gì?

**Tự đối chiếu:** Nếu dùng cùng root service instance, hai component cùng đọc **một Resource và một selectedId chung**; thay ID ở B ảnh hưởng dữ liệu mà A thấy. Đây không phải cache theo mỗi ID. Nếu mỗi component có lựa chọn riêng, có thể để mỗi component sở hữu Resource riêng hoặc một cache đa key do service quản lý, tách rõ **selection state** khỏi **data cache**.

### Bài tập I — Promise thất bại và giá trị mặc định

Một Resource có **defaultValue: []** và loader reject vì mất mạng. Một template chỉ đọc mảng hiện hành và hiện “Không có khóa học”.

**Yêu cầu:** Điều gì sai về UX? Tại sao defaultValue không thay thế error handling?

**Tự đối chiếu:** **[]** là dữ liệu dự phòng hoặc giá trị khởi đầu, không chứng minh API trả danh sách rỗng thành công. Khi status **error**, cần hiển thị lỗi và cho phép thử lại; đọc value() trong trạng thái error còn có thể throw. Dựa vào **status()/error()/hasValue()** để phân biệt idle, loading, success empty và error.

## 19. Checklist tạo Resource đúng với params và Promise

Trước khi đưa Resource vào component/service, hãy trả lời:

1. **Công việc có phải thao tác đọc bất đồng bộ** không, hay là thao tác ghi không được phép bị hủy giữa chừng?
2. Những **Signal nào phải điều khiển params**? Chúng đã được đọc trong **params** chưa?
3. Khi chưa đủ dữ liệu, **params có trả đúng undefined** để resource idle không?
4. Có đang trả object **{ id: undefined }** và vô tình gọi loader không?
5. Params có được **chuẩn hóa** (trim, page range, key) và tránh identity mới không cần thiết?
6. Nếu params chứa nhiều trường liên quan, đã bảo vệ **bất biến của một thao tác cập nhật** chưa?
7. Loader có **trả Promise đúng hợp đồng** thay vì Observable chưa chuyển đổi phù hợp không?
8. Loader có dùng **params snapshot** của lượt tải, tránh đọc lại Signal sau await không?
9. **abortSignal** có được truyền tới fetch/API hỗ trợ hủy không?
10. Nếu API không hỗ trợ hủy, có bảo đảm kết quả muộn **không được áp dụng cho params mới** không?
11. **response.ok** và schema dữ liệu có được kiểm tra để 404/500/bad JSON không thành resolved giả không?
12. UI đã phân biệt **idle, loading, resolved-empty, error, reloading** chưa?
13. Có guard **hasValue()** trước khi gọi **value()** trong tình huống có thể error/undefined không?
14. Có phân biệt **params đổi** với **reload()** cùng params chưa?
15. Nếu cần debounce, đã quyết định rõ việc **giữ kết quả cũ trong khoảng chờ** hay **hủy ngay từ input thô** chưa?
16. Có nhầm Resource thành cache đa key, cache dùng chung nhiều instance, hoặc TTL tự động không?
17. Nếu dùng **defaultValue** hay **value.update**, UI có phân biệt dữ liệu local/fallback và dữ liệu server xác nhận không?
18. Nếu dùng **HttpClient**, đã cân nhắc **httpResource/rxResource** thay vì một Promise wrapper mất hủy chưa?
19. Owner của Resource là **component hay service root**? Đã chọn vòng đời và chính sách cleanup phù hợp chưa?
20. Test có bao phủ **undefined params, đổi A → B, AbortSignal, resolve muộn, reject, reload, owner destroy** không?
21. Với SSR/hydration, có nguy cơ **truyền hoặc cache dữ liệu riêng tư** qua HTML/TransferState không?

## 20. Tóm tắt và tài liệu tham khảo

**Công thức tư duy:**

~~~text
Signals đầu vào
     │
     ├─ chuẩn hóa / kiểm tra hợp lệ
     ▼
params() ── undefined ──> idle (không tải)
     │
     └─ giá trị hợp lệ
            │
            ▼
loader({ params, abortSignal, previous })
     │
     ├─ Promise pending ──> loading/reloading
     ├─ Promise resolve ──> resolved + value
     ├─ Promise reject  ──> error + error()
     └─ params khác/owner destroy ──> abort lượt cũ
            │
            ▼
Angular template đọc status/isLoading/hasValue/value/error
~~~

**Một Resource tốt có ba ranh giới rõ ràng:**

- **Ranh giới đầu vào:** params phản ứng đúng với Signal nào, khi nào một truy vấn hợp lệ và khi nào phải idle.
- **Ranh giới bất đồng bộ:** loader trả Promise có validation/error handling, nhận AbortSignal và không gây side effect khó hoàn tác.
- **Ranh giới hiển thị:** UI đọc status/hasValue đúng, giữ dữ liệu cũ chỉ khi có chủ đích, không để kết quả từ yêu cầu A xuất hiện như kết quả của B.

Khi một luồng đã phức tạp hơn “một giá trị async theo params”, hãy cân nhắc **RxJS và các toán tử bậc cao**, **httpResource/rxResource**, hoặc **NgRx** theo độ phức tạp nghiệp vụ và yêu cầu chia sẻ state. Resource không thay thế các công cụ ấy; nó giúp diễn đạt gọn gàng một lớp bài toán **đọc dữ liệu phản ứng theo tham số**.

**Tài liệu đối chiếu API Angular chính thức:**

- [Async reactivity with resources](https://angular.dev/guide/signals/resource)
- [API resource](https://angular.dev/api/core/resource)
- [API ResourceLoaderParams](https://angular.dev/api/core/ResourceLoaderParams)
- [API ResourceStatus](https://angular.dev/api/core/ResourceStatus)
- [API Angular TestBed](https://angular.dev/api/core/testing/TestBed)

Đối chiếu tài liệu theo phiên bản Angular của dự án, đặc biệt khi làm việc với các API Resources đã thay đổi qua các bản preview. Những ví dụ trong bài minh họa hợp đồng về dữ liệu và vòng đời; **Content QA chuyên môn và chạy test tích hợp** vẫn thuộc bước kiểm tra riêng của quy trình.









