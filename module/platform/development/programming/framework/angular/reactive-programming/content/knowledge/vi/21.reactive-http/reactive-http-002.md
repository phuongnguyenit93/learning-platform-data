# Tìm kiếm tức thời bằng debounce, distinctUntilChanged và switchMap

Một người dùng mở màn hình tìm sản phẩm Angular và gõ lần lượt **“a” → “an” → “ang” → “angular”**. Nếu gọi API mỗi lần một ký tự thay đổi, trình duyệt có thể phát bốn HTTP request hoặc nhiều hơn. Các request không nhất thiết hoàn thành theo thứ tự được gửi: kết quả “an” đôi khi trả về **sau** kết quả “angular” và làm danh sách mới nhất bị thay bởi dữ liệu cũ. Nếu thêm nút “Tìm” để tránh vấn đề, trải nghiệm lại chậm và kém tự nhiên.

RxJS cho phép mô hình hóa **một luồng truy vấn theo thời gian**:

~~~text
Giá trị ô nhập
     |
     v
chuẩn hóa dữ liệu
     |
     v
debounceTime(300)       Đợi người dùng tạm ngừng gõ
     |
     v
distinctUntilChanged() Chỉ chuyển tiếp truy vấn khác lần trước
     |
     v
switchMap(...)          Chỉ giữ luồng request mới nhất
     |
     v
HttpClient GET          Nhận kết quả/lỗi của truy vấn hiện hành
     |
     v
Angular UI              loading / empty / success / error
~~~

Bài thuộc chương **HTTP phản ứng** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, chuyên tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **“Tìm kiếm tức thời bằng debounce, distinctUntilChanged và switchMap”**: không chỉ ghép ba toán tử, mà còn hiểu thứ tự, ý nghĩa nghiệp vụ, thời điểm hủy request, trạng thái giao diện và cách kiểm thử.

Sau bài học, bạn sẽ có thể:

- Phân biệt việc thay đổi ký tự trong ô nhập với một **truy vấn đủ điều kiện gửi server**.
- Giải thích chính xác `debounceTime`, `distinctUntilChanged` và `switchMap` trong một pipeline.
- Viết một component Angular có Reactive Forms, `HttpClient`, trạng thái tải rõ ràng và teardown.
- Ngăn dữ liệu truy vấn A hiển thị sai khi truy vấn B đã bắt đầu được nhập.
- Hiểu vì sao thứ tự `debounceTime → distinctUntilChanged → switchMap` vẫn có một khoảng trì hoãn hủy request.
- Xử lý truy vấn rỗng, kết quả rỗng, lỗi HTTP và recovery sau lỗi.
- Kiểm thử thời gian debounce, request bị hủy, truy vấn trùng và trường hợp response đến muộn.
- Chọn mô hình Signal, Observable hoặc NgRx đúng theo nguồn chân lý và phạm vi chia sẻ.

## 1. Tìm kiếm tức thời là một luồng, không phải một chuỗi lời gọi độc lập

Giả sử giao diện dùng trực tiếp sự kiện input:

~~~typescript
// PHẢN VÍ DỤ: gửi GET ngay mỗi lần người dùng nhập.
onInput(event: Event): void {
  const query = (event.target as HTMLInputElement).value;

  this.http.get<SearchItem[]>('/api/search', {
    params: { q: query },
  }).subscribe((items) => {
    this.items.set(items);
  });
}
~~~

Vấn đề:

1. **Nhiều request:** mỗi thay đổi ký tự tạo một GET, kể cả khi người dùng vẫn chưa nhập xong.
2. **Phản hồi đến không đúng thứ tự:** response cũ có thể cập nhật `items` sau response mới, vì mỗi `subscribe` hoạt động độc lập.
3. **Không quản lý vòng đời:** subscription không được sở hữu theo component hoặc request; source HTTP hữu hạn thường tự hoàn tất nhưng vẫn có request đang chờ khi rời trang.
4. **Không phân biệt trạng thái:** nếu `items` khởi tạo bằng `[]`, UI không biết đang chờ server hay server thực sự trả kết quả rỗng.
5. **Không tránh truy vấn trùng:** thêm/bớt khoảng trắng hoặc thay value rồi quay về cùng query có thể tạo GET không cần thiết.

Cách tiếp cận phản ứng chuyển từ “mỗi event tự gọi API” sang **“một Observable biểu diễn ý định tìm kiếm; toán tử quyết định khi nào và request nào còn hợp lệ”**.

### Ba lớp cần tách

| Lớp | Ví dụ | Chủ sở hữu |
|---|---|---|
| **Raw input** | Chuỗi trong `FormControl`, kể cả dấu cách và ký tự chưa hoàn chỉnh | Người dùng/FormControl |
| **Search intent đã ổn định** | `'angular'` sau chuẩn hóa, debounce và distinct | RxJS pipeline |
| **Server result** | Danh sách cho `q='angular'` cùng trạng thái loading/error | HTTP response và view model |

Không nên dùng một writable `results` rồi để nhiều callback HTTP ghi tùy ý. Tên truy vấn phải đi cùng kết quả để biết một response thuộc **đúng truy vấn hiện hành**.

## 2. HttpClient.get là cold Observable: điều này ảnh hưởng gì?

Trong Angular, `HttpClient.get<T>()` thường trả một **cold Observable**: khi subscribe, request được khởi tạo; nếu tạo hai subscription độc lập vào cùng một Observable HTTP, có thể phát hai HTTP request. Một observable HTTP body thông thường phát dữ liệu rồi complete, nhưng không có nghĩa mọi nguồn khác cũng hữu hạn.

~~~typescript
import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';

interface SearchItem {
  id: string;
  title: string;
}

// Đặt trong injection context của component/service.
const http = inject(HttpClient);

const result$ = http.get<SearchItem[]>('/api/search', {
  params: { q: 'angular' },
});

// result$ chưa tự gửi GET cho đến khi có consumer subscribe.
// Mỗi subscription độc lập có thể tạo một request riêng.
// Trong Angular component, ưu tiên AsyncPipe/toSignal hoặc
// quản lý teardown nếu subscribe thủ công.
~~~

Khi `switchMap` chuyển sang inner Observable mới, nó **unsubscribe inner trước đó**. Với `HttpClient` đang chờ, unsubscribe thường khiến Angular abort request phía client. Tuy nhiên:

- Một request đã được server nhận vẫn có thể tiếp tục được xử lý; unsubscribe **không rollback** nghiệp vụ server.
- Nếu inner không phải `HttpClient` mà là Promise không hỗ trợ hủy, unsubscribe Observable wrapper có thể **ngừng nhận kết quả** nhưng không dừng công việc đang chạy.
- Request đã complete trước lúc truy vấn đổi thì không có I/O nào còn để hủy, nhưng UI vẫn cần chính sách không hiển thị dữ liệu sai truy vấn.

Khi xây search API, dùng **GET** cho truy vấn đọc dữ liệu. Đừng dùng `switchMap` như cơ chế hủy các lệnh ghi đơn hàng hoặc thanh toán; thao tác mutation cần hợp đồng riêng.

## 3. debounceTime: đợi một khoảng yên tĩnh sau emission mới nhất

`debounceTime(300)` đặt một “cửa sổ im lặng” 300 ms sau **mỗi emission đầu vào**. Nếu có emission mới trước khi hết 300 ms, bộ đếm được đặt lại. Chỉ emission cuối được phát khi luồng tạm yên.

~~~text
Thời gian (ms):   0      100      200      300      400      500      600
Input:             a ------an-------ang----------------angular------------
                             ^        ^                           ^
Cửa sổ 300 ms:    reset   reset    hết lúc 500             hết lúc 900
Debounced:                                  ang                 ... angular ở 900

Khoảng debounce giúp giảm số request khi người dùng gõ liên tiếp,
nhưng không cam kết chỉ gửi đúng một GET cho cả phiên nhập dài.
~~~

Với một ví dụ cụ thể khác:

| Mốc | Người dùng nhập | Có emission sau debounce? |
|---|---|---|
| t = 0 ms | `'a'` | Chưa |
| t = 100 ms | `'an'` | Chưa; timer của `'a'` bị thay |
| t = 180 ms | `'ang'` | Chưa; timer của `'an'` bị thay |
| t = 480 ms | Không nhập thêm | `'ang'` được phát |
| t = 700 ms | `'angular'` | Chưa |
| t = 1000 ms | Không nhập thêm | `'angular'` được phát |

**Debounce không phải throttle.** `throttleTime` có thể phát giá trị sớm rồi bỏ/gộp các giá trị trong một khoảng thời gian tùy cấu hình, trong khi debounce đợi người dùng tạm dừng. Với gợi ý tìm kiếm, debounce thường phù hợp hơn vì ưu tiên **truy vấn cuối**.

### Chọn 300 ms có luôn đúng không?

Không. 300 ms là giá trị minh họa thường gặp, nhưng còn phụ thuộc:

- Khả năng chịu tải API và latency thực tế.
- Thiết bị và tốc độ nhập, hỗ trợ bàn phím/IME.
- Search local hay search server; local có thể không cần debounce.
- Thời gian người dùng mong đợi nhìn thấy trạng thái loading.
- Có yêu cầu tìm ngay bằng Enter, nút Submit hoặc autocomplete đặc biệt không.

Không tăng `debounceTime` tùy tiện để chữa lỗi hủy request hay cache: debounce giải quyết **nhịp phát**, không thay thế `switchMap` và không bảo đảm kết quả phản hồi đúng thứ tự.

## 4. distinctUntilChanged: so sánh với emission ngay trước đó

`distinctUntilChanged()` mặc định chỉ phát nếu giá trị mới **khác giá trị vừa được phát trước đó** theo so sánh bằng nhau mặc định. Với chuỗi primitive, việc so sánh đơn giản. Nó **không nhớ tất cả truy vấn từng gặp** và không phải bộ nhớ cache.

~~~typescript
import { from } from 'rxjs';
import {
  distinctUntilChanged,
  map,
} from 'rxjs';

from([
  'Angular',
  '  Angular  ',
  'Angular',
  'RxJS',
  'Angular',
]).pipe(
  map((text) => text.trim().toLowerCase()),
  distinctUntilChanged()
).subscribe(console.log);

// angular
// rxjs
// angular
~~~

Hai bản nhập `'Angular'` và `'  Angular  '` trở thành cùng giá trị `'angular'`, nên chỉ có một emission liên tiếp. Nhưng `'angular' → 'rxjs' → 'angular'` là ba thay đổi hợp lệ: emission thứ ba vẫn được phát vì khác emission gần nhất `'rxjs'`.

### Chuẩn hóa trước hay sau distinct?

**Đặt chuẩn hóa trước `distinctUntilChanged`** nếu backend coi các chuỗi đã chuẩn hóa là cùng một truy vấn:

~~~typescript
import { map, distinctUntilChanged } from 'rxjs';

const normalized$ = rawInput$.pipe(
  map((value: string) => value.trim().toLowerCase()),
  distinctUntilChanged()
);
~~~

Nếu đặt distinct trước chuẩn hóa, `'angular'` và `' angular '` là hai chuỗi khác nhau ở thời điểm so sánh, dễ tạo GET trùng sau khi trim.

**Tôn trọng hợp đồng backend:** không phải hệ thống nào cũng tìm kiếm không phân biệt hoa/thường. Nếu API phân biệt case, chỉ `trim()` hoặc chuẩn hóa theo quy tắc server; không tự `toLowerCase()` chỉ để tiết kiệm request. Với Unicode/locale, `toLocaleLowerCase(locale)` cũng phải phù hợp với cách backend chuẩn hóa.

### Object cần phép so sánh riêng

~~~typescript
import { distinctUntilChanged, map } from 'rxjs';

interface SearchParams {
  query: string;
  page: number;
}

const params$ = rawParams$.pipe(
  map((p: SearchParams) => ({
    query: p.query.trim(),
    page: p.page,
  })),
  distinctUntilChanged(
    (a, b) => a.query === b.query && a.page === b.page
  )
);
~~~

Nếu mỗi emission là object mới `{query:'angular',page:1}`, mặc định hai object khác nhau theo identity dù nội dung bằng nhau. Truyền comparator phù hợp hoặc chuyển các trường thành key ổn định.

**Không dùng deep-equality tùy tiện** nếu query còn có trường ảnh hưởng quyền như workspace, user hoặc sort: comparator bỏ sót trường có thể khiến ứng dụng không gọi lại API khi nội dung thực sự phải đổi.

## 5. switchMap: hủy inner cũ khi có truy vấn ổn định mới

`switchMap(project)` nhận mỗi emission từ stream bên ngoài, tạo một inner Observable theo `project` và chỉ giữ subscription của **inner mới nhất**. Khi emission mới đến, nó unsubscribe inner trước khi subscribe inner mới.

~~~text
Outer search query:     "ang" -------------------- "angular"
                            |                          |
HttpClient inner:          GET ang ---- pending ---X    GET angular ---- OK
                                                    |                |
                              không nhận kết quả ang sau X          items(angular)
~~~

Khi `GET ang` vẫn pending và `'angular'` đến `switchMap`, request `ang` bị ngừng theo dõi/cancel ở client. Điều này giải quyết bài toán **stale result** và request thừa.

~~~typescript
import { switchMap } from 'rxjs';

const result$ = query$.pipe(
  switchMap((query: string) =>
    http.get<SearchItem[]>('/api/search', {
      params: { q: query },
    })
  )
);
~~~

`switchMap` không tự debounce hoặc lọc trùng. Nếu `query$` phát mọi ký tự, nó vẫn có thể tạo/cancel rất nhiều GET. Vì vậy bộ ba toán tử giải quyết **ba vấn đề khác nhau**:

| Toán tử | Câu hỏi được giải quyết | Không tự làm |
|---|---|---|
| `debounceTime(300)` | Khi nào nên gửi truy vấn sau khi người dùng tạm ngừng gõ? | Không hủy request đã tạo ngay từ đầu |
| `distinctUntilChanged()` | Query ổn định có thật sự khác query đã gửi trước đó không? | Không cache mọi query từng dùng |
| `switchMap(...)` | Request nào được phép còn hoạt động khi query mới đến? | Không giảm nhịp emission hoặc rollback server |

### So sánh với concatMap, mergeMap và exhaustMap

| Toán tử | Với query A → B khi A pending | Phù hợp tìm kiếm chỉ cần kết quả mới nhất? |
|---|---|---|
| `switchMap` | Unsubscribe A, subscribe B | **Thường là lựa chọn chính** |
| `concatMap` | Đợi A complete mới chạy B | Không: kết quả mới bị xếp hàng chờ |
| `mergeMap` | Cùng lúc A và B | Không mặc định: kết quả có thể đến sai thứ tự |
| `exhaustMap` | Bị bỏ qua khi A còn chạy | Không: bỏ qua thao tác tìm mới của người dùng |

Lựa chọn phụ thuộc nghiệp vụ. Với **autosave từng chỉnh sửa phải giữ thứ tự**, `concatMap` có thể phù hợp hơn; với **chỉ lấy kết quả query mới nhất**, `switchMap` thường đúng.

## 6. Thứ tự toán tử và vị trí normalize quyết định hành vi

Pipeline cơ bản:

~~~typescript
import {
  debounceTime,
  distinctUntilChanged,
  map,
  startWith,
  switchMap,
} from 'rxjs';

const results$ = input$.pipe(
  map((raw: string) => raw.trim()),
  debounceTime(300),
  distinctUntilChanged(),
  switchMap((query) => findOnServer(query))
);
~~~

### Vì sao đặt debounce trước distinct?

Với chuỗi đã chuẩn hóa, `debounceTime` chỉ đưa ra các giá trị sau khoảng yên tĩnh; `distinctUntilChanged` loại query ổn định giống emission trước đó. Đây là cách tổ chức dễ hiểu khi chỉ muốn gọi API cho truy vấn cuối và không lặp lại query trước.

Trong một số bài toán, `distinctUntilChanged` trước `debounceTime` cũng hợp lý, nhưng cho **ngữ nghĩa thời gian hơi khác**. Ví dụ: người dùng lặp lại một giá trị giống emission trước; nếu distinct ở trước, emission đó bị chặn và có thể không kéo dài cửa sổ debounce. Không nên hoán đổi toán tử mà không xét timeline.

### Vì sao loading và catchError nên nằm trong inner HTTP?

~~~typescript
import {
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'success'; query: string; items: readonly SearchItem[] }
  | { status: 'error'; query: string; message: string };

const searchState$ = normalizedQuery$.pipe(
  switchMap((query) => {
    if (query === '') {
      return of<SearchState>({ status: 'idle' });
    }

    return http.get<SearchItem[]>('/api/search', {
      params: { q: query },
    }).pipe(
      map((items): SearchState => ({
        status: 'success',
        query,
        items,
      })),
      startWith<SearchState>({ status: 'loading', query }),
      catchError(() =>
        of<SearchState>({
          status: 'error',
          query,
          message: 'Không tìm kiếm được.',
        })
      )
    );
  })
);
~~~

- `startWith({status:'loading',query})` nằm **trong** mỗi inner để mỗi request mới có loading riêng.
- `catchError` nằm **trong** inner để API lỗi một lần không kết thúc toàn bộ luồng tìm kiếm. Khi người dùng sửa query, vẫn có thể gửi GET khác.
- Query rỗng trả `idle` mà **không gửi HTTP**.
- Kết quả có `query` đi kèm: UI/kiểm thử có thể đối chiếu đúng truy vấn của response.
- Nếu API trả `[]` hợp lệ, đó là **kết quả rỗng đã được xác nhận**, không nên nhầm với loading.
- Nếu cần một trạng thái `empty` riêng, có thể mapping `items.length === 0` thành `{status:'empty',query}`.

**Đừng đặt `catchError` ngoài `switchMap`** nếu muốn search tiếp sau lỗi. Một lỗi inner không được xử lý có thể làm Observable outer kết thúc, rồi control `valueChanges` về sau không còn consumer.

## 7. Điểm khó: debounce trước switchMap làm chậm thời điểm hủy request cũ

Đây là chi tiết quan trọng nhất khi áp dụng công thức:

~~~typescript
input$.pipe(
  debounceTime(300),
  distinctUntilChanged(),
  switchMap((query) => http.get('/api/search', {
    params: { q: query },
  }))
);
~~~

**Giả sử:**

1. `t = 0 ms`: `switchMap` đã nhận query `'ang'` và bắt đầu GET A.
2. `t = 50 ms`: người dùng gõ thêm để input thành `'angular'`.
3. `t = 50–349 ms`: query mới vẫn nằm trong `debounceTime`. **`switchMap` chưa được báo**, nên GET A vẫn có thể đang hoạt động.
4. `t = 200 ms`: A có thể hoàn tất; nếu UI hiển thị mọi state vừa nhận, nó có thể hiển thị kết quả của `'ang'` dù người dùng đang nhìn thấy `'angular'` trong ô nhập.
5. `t = 350 ms`: query `'angular'` đến `switchMap`. Từ đây A (nếu còn pending) bị unsubscribe và GET B bắt đầu.

~~~text
Thời gian     0        50            200               350         500
Query raw     ang ---> angular -------------------------- angular
Query debounce ang ------------------------------------> angular
GET A         [----------------- có thể trả kết quả -----]
GET B                                                  [-------> trả]
Vấn đề UI?             Kết quả A có thể hiện trong lúc input đã là B.
~~~

**Không gọi đây là “switchMap hỏng”.** `switchMap` chỉ có thể phản ứng với những giá trị thực sự đến nó. `debounceTime` đã chủ động giữ query B trong 300 ms; việc không abort A ngay tại lần gõ B là hệ quả của **thứ tự toán tử**.

Có ít nhất hai chiến lược:

- **Giữ pipeline chuẩn nhưng che dữ liệu không khớp raw input**: dùng một Signal cho giá trị ô nhập ngay lúc gõ và một state result gắn query; nếu query result khác raw input hiện tại, hiển thị `typing`/loading, không hiển thị kết quả cũ. Đây là lựa chọn minh bạch và thường dễ áp dụng.
- **Hủy ngay khi raw query thay đổi, nhưng trì hoãn việc gọi GET mới**: đưa `switchMap` ra ngoài, đặt `timer(300)` trong inner. Khi query thô đổi, outer `switchMap` unsubscribe request/timer cũ ngay; chỉ gửi HTTP cho query mới sau 300 ms. Phần sau có ví dụ.

**Hai yêu cầu khác nhau:** “chỉ hiển thị dữ liệu đúng query đang nhập” và “ngừng mạng cũ ngay lúc input thay đổi”. Một ứng dụng có thể cần cả hai, hoặc chỉ cần một trong hai.

## 8. Ví dụ đầy đủ: Angular Reactive Forms + RxJS + Signals

Xây một component có:

- Ô tìm kiếm được **Reactive Forms** sở hữu.
- `rawQuery` là Signal chỉ đọc từ `valueChanges`, để UI biết điều đang gõ **ngay**.
- `fetchedState` nhận stream kết quả đã qua debounce, distinct và switchMap.
- `viewState` là `computed` ngăn hiển thị response của truy vấn cũ trong khoảng chờ debounce.
- Trạng thái `idle`, `typing`, `loading`, `empty`, `success` và `error` được biểu diễn tường minh.
- Không dùng `subscribe` thủ công trong component; `toSignal` tạo subscription một lần và dọn theo injection context.

Giả định API: `GET /api/search?q=<encoded query>` trả mảng object `{ id: string, title: string }`. Backend xác thực/phân quyền theo hệ thống thực tế và hỗ trợ response JSON.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  FormControl,
  ReactiveFormsModule,
} from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs';

interface SearchItem {
  readonly id: string;
  readonly title: string;
}

type SearchState =
  | { status: 'idle' }
  | { status: 'typing'; query: string }
  | { status: 'loading'; query: string }
  | { status: 'empty'; query: string }
  | { status: 'success'; query: string; items: readonly SearchItem[] }
  | { status: 'error'; query: string; message: string };

@Component({
  selector: 'app-reactive-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="search-box">Tìm kiếm sản phẩm</label>
    <input
      id="search-box"
      type="search"
      [formControl]="searchControl"
      autocomplete="off"
      aria-describedby="search-hint"
    />
    <p id="search-hint">Danh sách tự cập nhật khi ngừng gõ.</p>

    @if (viewState(); as vm) {
      @switch (vm.status) {
        @case ('idle') {
          <p>Nhập từ khóa để bắt đầu.</p>
        }
        @case ('typing') {
          <p role="status">Đang chờ bạn nhập xong...</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm kiếm...</p>
        }
        @case ('empty') {
          <p>Không có kết quả cho "{{ vm.query }}".</p>
        }
        @case ('success') {
          <p>Tìm thấy {{ vm.items.length }} kết quả.</p>
          <ul>
            @for (item of vm.items; track item.id) {
              <li>{{ item.title }}</li>
            }
          </ul>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
      }
    }
  `,
})
export class ReactiveSearchComponent {
  private readonly http = inject(HttpClient);

  readonly searchControl = new FormControl('', {
    nonNullable: true,
  });

  // Nguồn chân lý là FormControl. Stream này chia sẻ được
  // giữa rawQuery và fetchedState mà không tạo hai Form owner.
  private readonly input$ = this.searchControl.valueChanges.pipe(
    startWith(this.searchControl.value),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  // Dữ liệu người dùng đang nhìn thấy ở ô nhập, chưa debounce.
  readonly rawQuery = toSignal(this.input$, {
    initialValue: this.searchControl.value,
  });

  // Dữ liệu HTTP đã đi qua chiến lược timing & concurrency.
  private readonly fetchedState = toSignal(
    this.input$.pipe(
      map((raw) => raw.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap((query) => {
        if (query === '') {
          return of<SearchState>({ status: 'idle' });
        }

        return this.http.get<SearchItem[]>('/api/search', {
          params: { q: query },
        }).pipe(
          map((items): SearchState =>
            items.length === 0
              ? { status: 'empty', query }
              : { status: 'success', query, items }
          ),
          startWith<SearchState>({
            status: 'loading',
            query,
          }),
          catchError(() =>
            of<SearchState>({
              status: 'error',
              query,
              message: 'Không tải được kết quả. Vui lòng thử lại.',
            })
          )
        );
      })
    ),
    {
      initialValue: { status: 'idle' } as SearchState,
    }
  );

  // Chặn UI hiển thị kết quả của truy vấn khác raw input.
  readonly viewState = computed<SearchState>(() => {
    const raw = this.rawQuery().trim();
    const fetched = this.fetchedState();

    if (raw === '') {
      return { status: 'idle' };
    }

    if (!('query' in fetched) || fetched.query !== raw) {
      return { status: 'typing', query: raw };
    }

    return fetched;
  });
}
~~~

### Giải thích từng lớp

1. **`FormControl` là owner:** nó lưu chuỗi người dùng gõ và phát `valueChanges`. Không có một `signal('')` writable nữa phải cố đồng bộ hai chiều với form.
2. **`startWith(control.value)`:** consumer biết giá trị ban đầu dù `valueChanges` chưa có emission. Nếu control khởi tạo bằng chuỗi khác rỗng, component vẫn có thể tự tìm sau debounce.
3. **`shareReplay`:** ở đây chia sẻ **input stream**, không cache response HTTP. `bufferSize:1` giúp nhiều consumer nhận input hiện hành; `refCount:true` dọn subscription upstream khi không còn consumer.
4. **`rawQuery`:** là một Signal nhận input mới ngay khi `FormControl.valueChanges` phát. Nó chỉ đọc từ phía component, không tự sửa giá trị form.
5. **`map(trim) → debounceTime → distinctUntilChanged`:** chuẩn hóa trước khi đợi và so sánh; khoảng trắng đầu/cuối không tạo một query mới nếu giá trị ổn định giống nhau.
6. **`switchMap`:** chọn request mới nhất **theo query đã debounce**; khi query rỗng phát, không gọi HTTP.
7. **`startWith(loading)` và `catchError` trong inner:** mỗi lượt GET có trạng thái riêng, và lỗi không làm hỏng stream nhập liệu.
8. **`viewState`:** một `computed` so sánh query đi kèm kết quả với chuỗi người dùng đang nhập, ngăn hiển thị response cũ trong khoảng debounce.
9. **`toSignal`:** subscribe một lần trong injection context và tự teardown khi component bị hủy; `computed` không cần subscription RxJS riêng.

**Điều kiện tiên quyết:** ứng dụng phải cấu hình `provideHttpClient()`; API demo phải đáp ứng `GET /api/search?q=...`. `http.get<SearchItem[]>()` là contract kiểu ở TypeScript, **không tự validate JSON tại runtime**. Khi API không đáng tin hoặc có thể trả payload không đúng schema, cần bước kiểm tra dữ liệu trước khi đưa vào `success`.

### Về giá trị khởi tạo

`{status:'idle'}` là seed có nghĩa vì chưa có truy vấn. Không dùng `[]` rồi suy ra “không có kết quả” khi HTTP vẫn pending. Nếu API trả HTTP 200 với `[]`, chỉ lúc ấy mới phát `empty`.

### Một giới hạn của ví dụ

`viewState` ngăn hiển thị **response sai query** trước khi `switchMap` kịp hủy request cũ. Tuy nhiên, GET cũ **vẫn có thể chạy** trong cửa sổ debounce. Nếu cần thật sự abort ngay khi người dùng bắt đầu gõ query mới, phải thay chiến lược concurrency như mục tiếp theo. Ngoài ra, nếu người dùng nhập một truy vấn từng dùng trước đó, `distinctUntilChanged` chỉ so với emission liền trước, **không phải cache kết quả theo lịch sử**.

## 9. Chiến lược nâng cao: hủy request cũ ngay, debounce request mới

Khi yêu cầu sản phẩm nói rõ: **“vừa sửa một ký tự, request của query trước phải bị hủy ngay”**, có thể đổi vị trí debounce so với `switchMap`.

Thay vì đặt debounce trước switchMap, dùng một `switchMap` bên ngoài nhận **raw normalized query**, rồi đặt `timer(300)` trước GET:

~~~typescript
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

const immediatelyCancelled$ = input$.pipe(
  map((raw: string) => raw.trim()),
  distinctUntilChanged(),
  switchMap((query) => {
    if (query === '') {
      return of<SearchState>({ status: 'idle' });
    }

    // Vừa đổi query: outer switchMap hủy inner cũ ngay.
    return timer(300).pipe(
      switchMap(() =>
        http.get<SearchItem[]>('/api/search', {
          params: { q: query },
        }).pipe(
          map((items): SearchState =>
            items.length === 0
              ? { status: 'empty', query }
              : { status: 'success', query, items }
          ),
          startWith<SearchState>({ status: 'loading', query }),
          catchError(() =>
            of<SearchState>({
              status: 'error',
              query,
              message: 'Lỗi tìm kiếm.',
            })
          )
        )
      ),
      startWith<SearchState>({ status: 'typing', query })
    );
  })
);
~~~

**Điểm khác với pipeline chuẩn:**

- Khi input mới đi đến **outer `switchMap`**, nó unsubscribe inner trước đó **ngay tại emission mới**. Nếu inner đang chứa HTTP của query A, HTTP A bị cancel phía client.
- Inner mới bắt đầu `timer(300)`; nếu người dùng đổi query tiếp trước khi timer phát, timer cũ bị unsubscribe mà không tạo GET.
- Trong lúc chờ timer, stream phát `typing`. Đến lúc timer phát và GET được subscribe, phát `loading`.
- Query rỗng phát `idle` ngay, không phải đợi debounce.
- `distinctUntilChanged` vẫn có nghĩa: nếu normalized query thật sự không đổi, không restart timer hoặc request.

**Không coi đây là cách debounce duy nhất hoặc luôn tốt hơn.** Một lần nhập mới có thể làm GET cũ bị hủy dù giá trị mới sau chuẩn hóa/trimming rồi quay lại như cũ; tác động đến latency và server load phụ thuộc UX. Với nhiều nguồn query như filter, page, locale hoặc tenant, cần thiết kế kiểu identity đầy đủ và chính sách cancel tương ứng.

### Đặt catchError ở đâu trong phương án này?

`catchError` vẫn ở **inner HTTP**. Nếu đẩy lỗi ra ngoài outer `switchMap` rồi trả một Observable hoàn tất cho cả luồng, input về sau có thể ngừng hoạt động. Tách scope lỗi giúp mỗi request có thể thất bại độc lập và search tiếp được.

### Trạng thái loading phải tương ứng thời điểm nào?

Nếu `loading` xuất hiện ngay khi input đổi, người dùng có thể thấy spinner trong toàn bộ 300 ms debounce dù mạng chưa chạy. Nếu UX muốn phân biệt hai giai đoạn, phát `typing` trong lúc chờ timer và `loading` khi HTTP thực sự bắt đầu, như ví dụ trên.

**Kết luận phần timing:** `debounceTime → distinctUntilChanged → switchMap` là lựa chọn dễ hiểu và phổ biến. Nếu yêu cầu nghiêm ngặt về hủy ngay, đổi cách tổ chức thành `distinctUntilChanged → switchMap(timer → HTTP)`; không chỉ thay một option của `switchMap`.

## 10. Truy vấn rỗng, minLength và dữ liệu trong lúc nhập

Một search UI tốt không chỉ “gọi GET khi có chữ”. Nó cần **quy tắc rõ ràng về đầu vào nào được phép gửi server**.

Ví dụ, API chỉ nhận query có ít nhất 2 ký tự:

~~~typescript
import { map, of, switchMap } from 'rxjs';

function normalized(raw: string): string {
  return raw.trim();
}

const state$ = stableQuery$.pipe(
  map(normalized),
  switchMap((query) => {
    if (query.length === 0) {
      return of<SearchState>({ status: 'idle' });
    }

    if (query.length < 2) {
      return of<SearchState>({
        status: 'typing',
        query,
      });
    }

    return searchApi(query);
  })
);
~~~

Trong đoạn này, `stableQuery$` và `searchApi` là nguồn/hàm giả định đã được định nghĩa; hãy đặt `debounceTime` và `distinctUntilChanged` tại nơi phù hợp trong pipeline trước `switchMap`. Khi cần ngăn request từ một ký tự duy nhất, kiểm tra `query.length` **trước** khi gọi HTTP.

**Đừng chỉ dùng `filter(query => query.length >= 2)` sau debounce rồi bỏ qua query rỗng** nếu yêu cầu là hủy/ẩn dữ liệu cũ: emission rỗng có thể bị lọc mất, khiến `switchMap` không nhận giá trị mới để unsubscribe request cũ và UI vẫn giữ kết quả trước. Nhánh trả `idle`/`typing` trong `switchMap` giúp duy trì một thay đổi trạng thái hợp lệ.

### Xóa hết từ khóa phải làm gì?

Khi người dùng xóa ô nhập:

- **UI** nên trở về `idle` ngay (hoặc theo một chính sách hiển thị rõ) và bỏ danh sách kết quả cũ.
- **Request đang chờ** cần được hủy khi luồng query trống thực sự đến `switchMap`. Với pipeline debounce trước switchMap, hủy có thể đến muộn 300 ms; với pipeline `switchMap(timer → HTTP)`, hủy đến ngay khi input rỗng được phát.
- **Cache** không nhất thiết phải bị xóa chỉ vì ô nhập rỗng, nhưng cache theo user/tenant và dữ liệu riêng tư phải tuân thủ chính sách phiên.
- **Keyboard focus** và nội dung hỗ trợ người dùng không nên thay đổi thất thường.

### Đặt giới hạn độ dài ở đâu?

Đầu vào có thể dài hơn giới hạn backend. Nếu API chỉ chấp nhận tối đa 100 ký tự, hãy validate trong client để báo lỗi thân thiện, nhưng backend **vẫn phải** áp dụng giới hạn thực sự. Đừng cắt query âm thầm nếu việc cắt làm thay đổi ý định tìm kiếm; nếu cắt theo hợp đồng, hãy thông báo/quy định rõ.

### Input Method Editor (IME) và gõ tiếng Việt

Với bộ gõ tiếng Việt hoặc các ngôn ngữ dùng composition, một từ có thể đi qua nhiều trạng thái đang ghép ký tự. Angular Reactive Forms và browser có cơ chế xử lý composition tùy control value accessor và môi trường. Cần kiểm thử trên trình duyệt/bộ gõ mục tiêu để tránh gửi truy vấn từ một trạng thái **chưa hoàn thành composition**, không giả định mỗi phím tương đương một ký tự hoàn chỉnh.

`debounceTime` giảm số GET nhưng không tự hiểu sự kiện `compositionstart`/`compositionend`. Nếu sản phẩm yêu cầu kiểm soát chặt quá trình này, thiết kế nguồn input có xét trạng thái composition và chỉ cho truy vấn ổn định sau composition end.

## 11. Loading, empty, error và dữ liệu trả về sai hợp đồng

Khi gọi API, không nên chỉ có `items = signal<SearchItem[]>([])`. Mảng rỗng có thể nghĩa là:

- Chưa gửi request.
- Đang chờ request.
- Server trả thành công nhưng không có kết quả.
- Response cũ đã bị hủy, query mới đang được nhập.

Một union state diễn đạt khác biệt:

~~~typescript
type SearchState =
  | { status: 'idle' }
  | { status: 'typing'; query: string }
  | { status: 'loading'; query: string }
  | { status: 'empty'; query: string }
  | { status: 'success'; query: string; items: readonly SearchItem[] }
  | { status: 'error'; query: string; message: string };
~~~

### Khi nào phải dùng empty?

Nếu HTTP 200 trả `[]` hợp lệ, map thành `empty`. Nếu HTTP 404, 500 hoặc network error, tùy hợp đồng backend mà chuyển thành `error`. Một endpoint search chuẩn thường trả `200 []` cho “không có kết quả”; **không tự biến mọi 404/500 thành mảng rỗng**, vì như vậy che mất lỗi API.

~~~typescript
import { catchError, map, of } from 'rxjs';

function toSearchState(
  query: string,
  source$: Observable<SearchItem[]>,
): Observable<SearchState> {
  return source$.pipe(
    map((items): SearchState =>
      items.length === 0
        ? { status: 'empty', query }
        : { status: 'success', query, items }
    ),
    catchError(() =>
      of<SearchState>({
        status: 'error',
        query,
        message: 'Không lấy được kết quả.',
      })
    )
  );
}
~~~

Đoạn này giả định `Observable`, `SearchItem`, `SearchState` được import/định nghĩa như ở mục 8.

### TypeScript generic không kiểm tra JSON runtime

~~~typescript
interface SearchItem {
  id: string;
  title: string;
}

function isSearchItem(value: unknown): value is SearchItem {
  if (value === null || typeof value !== 'object') {
    return false;
  }

  const v = value as Record<string, unknown>;

  return typeof v['id'] === 'string'
    && typeof v['title'] === 'string';
}

function isSearchItemArray(value: unknown): value is SearchItem[] {
  return Array.isArray(value) && value.every(isSearchItem);
}
~~~

`http.get<SearchItem[]>()` chỉ là thông tin kiểu ở compile time. Nếu server có thể trả object, `null`, format sai hoặc dữ liệu không đáng tin, dùng `http.get<unknown>()` rồi kiểm tra `isSearchItemArray` trước khi tạo `success`. Không nên gọi `items.length` trên một response chưa được xác nhận có kiểu mảng nếu nguồn không đáng tin.

### Lỗi một request không được làm chết toàn bộ input

Trong RxJS, một stream phát `error` sẽ kết thúc. Nếu `catchError` nằm ngoài pipeline tìm kiếm và thay error bằng `of({status:'error'})`, outer Observable có thể complete; người dùng gõ tiếp cũng không còn nhận GET mới.

Nên để `catchError` **bên trong inner** của `switchMap`, để lỗi của query A trở thành **một state của A**, còn outer `valueChanges` vẫn sống và nhận query B.

### Retry cần được giới hạn

Không nên tự retry vô hạn chỉ vì nhận 500. Với các GET có thể retry:

~~~typescript
import {
  catchError,
  retry,
  of,
} from 'rxjs';

const request$ = http.get<SearchItem[]>('/api/search', {
  params: { q: query },
}).pipe(
  retry({
    count: 2,
    delay: 400,
  }),
  catchError(() =>
    of([] as SearchItem[])
  )
);
~~~

Đoạn ngắn minh họa cú pháp retry nhưng **không nên copy chính sách fallback `[]` này cho UI production**: nó sẽ làm lỗi bị hiển thị như “không có kết quả”. Hãy chuyển lỗi thành `SearchState.error` như ở trên. `retry({count:2})` là hai lần thử lại sau lần đầu thất bại, và còn cần đánh giá loại lỗi có đáng retry hay không (ví dụ lỗi 401/403 thường cần xử lý auth, không nên lặp lại mù quáng).

## 12. Cache, shareReplay và distinctUntilChanged là ba cơ chế khác nhau

Ba khái niệm thường bị nhầm:

| Cơ chế | Chức năng | Có nhớ kết quả search cũ theo query? |
|---|---|---|
| `distinctUntilChanged` | Chặn query liền kề trùng nhau | **Không** |
| `shareReplay({bufferSize:1,...})` | Chia sẻ một Observable và replay emission cuối | Chỉ theo Observable instance được chia sẻ; **không phải cache keyed query tổng quát** |
| Query cache `Map<key, Observable>` hoặc query library | Lưu kết quả theo key, TTL/invalidation | Có, nếu code thiết kế đúng |

Nếu người dùng nhập `angular → rxjs → angular`, `distinctUntilChanged` **không** chặn lần `angular` thứ hai. Nếu bạn muốn tái sử dụng kết quả, cần một **cache có key và chính sách invalidation** riêng.

### shareReplay đặt ở đâu có thể gây lỗi?

~~~typescript
import { shareReplay } from 'rxjs';

const sharedResults$ = searchState$.pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true,
  })
);
~~~

Đây là cách chia sẻ **trạng thái tìm kiếm hiện hành** cho nhiều consumer, không phải lưu mãi mọi kết quả theo query. Khi cùng một component có template và logic đều đọc một stream, `toSignal` tạo một consumer và `computed` có thể tận dụng cùng Signal; không nhất thiết phải thêm `shareReplay` vào từng tầng.

**Cache dữ liệu riêng tư phải có ranh giới phiên.** Nếu root service giữ `shareReplay(1)` của `GET /api/search` được thực thi khi người A đăng nhập, sau logout người B có thể nhận dữ liệu A từ replay buffer. `refCount:true` không tự coi logout là lúc xóa cache, đặc biệt với HTTP đã complete. Cần đưa user/tenant/session vào key và reset các private caches/states khi logout.

### TTL, stale và trải nghiệm tìm kiếm

Nếu cache có thời hạn (ví dụ 60 giây), cần xác định:

- Query key gồm những trường nào: normalized query, page, sort, locale, tenant, quyền truy cập?
- Sau khi 60 giây, có xóa và gọi mới, hay hiển thị stale data trong lúc refresh?
- Khi server thêm sản phẩm, làm sao invalidation cache đúng lúc?
- Khi người dùng logout, dữ liệu riêng tư có bị xóa ngay không?
- Nếu hai subscriber cùng tìm một query, request có được chia sẻ và lifecycle được quản lý không?

Một cache chỉ theo URL `/api/search?q=...` có thể thiếu context quyền truy cập nếu cùng URL trả kết quả khác theo user. Không đặt access token trong key hoặc log để “phân biệt user”.

**Không dùng cache để che bug race.** `switchMap` và phân loại result theo query giải quyết **tính hợp lệ của lượt tải**; cache giải quyết **tái sử dụng dữ liệu**, hai trách nhiệm khác nhau.

## 13. Khi search có thêm filter, page, sort và workspace

Một search thực tế không chỉ có query. Thường có:

- `query`: từ khóa.
- `categoryId`: danh mục.
- `sort`: kiểu sắp xếp.
- `page`: số trang.
- `workspaceId`/`tenantId`: phạm vi quyền.
- `locale`: ngôn ngữ có thể ảnh hưởng dữ liệu.

Nếu chỉ so sánh `query`, thay bộ lọc hoặc trang có thể không tạo GET mới. Nhưng nếu đặt toàn bộ object `{query, page, sort}` vào `distinctUntilChanged()` mặc định, mỗi object mới có identity khác dù nội dung không đổi.

### Dùng comparator theo những chiều có ý nghĩa

~~~typescript
import {
  combineLatest,
  debounceTime,
  distinctUntilChanged,
  map,
  switchMap,
} from 'rxjs';

interface SearchParams {
  readonly q: string;
  readonly category: string;
  readonly sort: 'relevance' | 'newest';
  readonly page: number;
}

const results$ = combineLatest({
  query: queryControl.valueChanges.pipe(
    startWith(queryControl.value),
    map((raw: string) => raw.trim()),
    debounceTime(300),
    distinctUntilChanged()
  ),
  category: category$,
  sort: sort$,
  page: page$,
}).pipe(
  map(({ query, category, sort, page }): SearchParams => ({
    q: query,
    category,
    sort,
    page,
  })),
  distinctUntilChanged(
    (a, b) => a.q === b.q
      && a.category === b.category
      && a.sort === b.sort
      && a.page === b.page
  ),
  switchMap((params) => searchApi(params))
);
~~~

Trong ví dụ, `queryControl` là `FormControl<string>`; `category$`, `sort$` và `page$` là các Observable **đã có emission đầu** (chẳng hạn từ `BehaviorSubject` hoặc `startWith`), còn `searchApi(params)` trả Observable kết quả. `combineLatest` **không phát** cho đến khi mỗi nguồn có ít nhất một giá trị, nên nếu một nguồn không bao giờ phát, search sẽ không chạy.

**Hai điểm cần cân nhắc:**

1. `debounceTime` chỉ đặt trên **query input**, vì đổi page/category thường được người dùng mong đợi áp dụng ngay. Nếu đặt debounce sau `combineLatest`, mọi thay đổi page/sort đều bị chậm 300 ms.
2. `switchMap` ở sau `combineLatest` sẽ thay request khi **bất kỳ thành phần nào của query identity** thay đổi. Nếu workspace/user khác nhau nhưng không nằm trong params, ứng dụng có nguy cơ dùng dữ liệu sai phạm vi.

### Reset trang khi filter thay đổi

Khi người dùng ở trang 7 rồi đổi từ khóa, trang 7 có thể không còn tồn tại. Không nên viết hai `effect` cùng cập nhật `page` và `query` qua lại. Hãy chọn một hành động cập nhật rõ ràng: khi event query/filter đổi, reset `page=1`; hoặc tạo một view model có `effectivePage` được tính theo metadata server.

Trong NgRx hoặc Router, có thể dispatch một action/điều hướng để cập nhật nhiều trường **như một transition**. Nếu `query` và `page` là hai emission riêng, `combineLatest` có thể tạm phát một tổ hợp trung gian; cân nhắc snapshot/transaction/command có cấu trúc khi yêu cầu phải tránh cả request trung gian.

## 14. RxJS và Signals: chọn một nguồn ghi, không nhân bản trạng thái

Có hai hướng tổ chức hợp lý:

**Hướng A — Reactive Forms là owner của input**: như component ở mục 8, `FormControl` là nơi ghi, `valueChanges` là Observable để timing, `toSignal` biến stream kết quả thành state mà template đọc. Không cần writable Signal song song cho query.

**Hướng B — Signal là owner của input**: với component đơn giản, giữ `query = signal('')`, cập nhật bằng `(input)`, dùng `toObservable(query)` cho debounce và `toSignal(...)` cho kết quả. Ở đây cũng chỉ có **một writable nguồn**.

~~~typescript
import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  switchMap,
} from 'rxjs';

@Component({
  selector: 'app-signal-search',
  standalone: true,
  template: `
    <input [value]="query()" (input)="onInput($event)" />
    <p>Trạng thái: {{ state().status }}</p>
  `,
})
export class SignalSearchComponent {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  readonly state = toSignal(
    toObservable(this.query).pipe(
      map((value) => value.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap((value) =>
        value === ''
          ? of({ status: 'idle' as const })
          : this.http.get<unknown[]>('/api/search', {
              params: { q: value },
            }).pipe(
              map((items) => ({
                status: 'success' as const,
                items,
              }))
            )
      )
    ),
    { initialValue: { status: 'idle' as const } }
  );

  onInput(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
~~~

Đây là **ví dụ tối giản về ownership**, không phải thay thế component hoàn chỉnh: chưa có loading/error và chưa che stale result trong khoảng debounce. Mẫu đầy đủ ở mục 8 vẫn là phiên bản nên áp dụng khi người dùng cần phản hồi trạng thái chính xác.

### toObservable không phải event log

`toObservable(signal)` được tích hợp với cơ chế ổn định hóa Signals của Angular. Nhiều lệnh `query.set(...)` đồng bộ liên tiếp có thể chỉ hiện ra **giá trị cuối** trong stream, không phải ba emission một-một. Điều này thường phù hợp với **state hiện tại của ô nhập**. Nếu nghiệp vụ cần ghi nhận mọi command hoặc sự kiện độc lập, nên dùng event stream/action thay vì giả định Signal giữ lịch sử mọi lần set.

### NgRx thích hợp khi search là state dùng chung

Nếu nhiều màn hình cần cùng query/result/cache, NgRx có thể giúp tách:

- **Action ý định:** `QueryChanged({query})` hoặc `SearchRequested`.
- **Effect:** debounce, distinct, switchMap HTTP, chuyển success/error thành action.
- **Reducer:** cập nhật `loading/success/error`.
- **Selector:** tạo view model chỉ đọc cho component.

~~~typescript
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface SearchItem {
  id: string;
  title: string;
}

export const CatalogSearchActions = createActionGroup({
  source: 'Catalog Search',
  events: {
    'Query Changed': props<{ query: string }>(),
    'Search Started': props<{ query: string }>(),
    'Search Succeeded': props<{
      query: string;
      items: SearchItem[];
    }>(),
    'Search Failed': props<{
      query: string;
      message: string;
    }>(),
    'Search Cleared': emptyProps(),
  },
});

@Injectable()
export class CatalogSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CatalogSearchActions.queryChanged),
      map(({ query }) => query.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap((query) => {
        if (query === '') {
          return of(CatalogSearchActions.searchCleared());
        }

        return this.http.get<SearchItem[]>('/api/search', {
          params: { q: query },
        }).pipe(
          map((items) =>
            CatalogSearchActions.searchSucceeded({ query, items })
          ),
          startWith(
            CatalogSearchActions.searchStarted({ query })
          ),
          catchError(() =>
            of(CatalogSearchActions.searchFailed({
              query,
              message: 'Không thể tìm kiếm.',
            }))
          )
        );
      })
    )
  );
}
~~~

Đoạn Effect là ví dụ điều phối; app phải cấu hình Store/Effects, reducer và `provideHttpClient()` theo cấu trúc hiện hành. Khi đăng xuất hoặc đổi workspace, **phải thêm chính sách hủy/reset theo phiên**, không chỉ dựa vào query `distinctUntilChanged`. Và giống pipeline mục 8, nếu reducer giữ dữ liệu cho query cũ trong lúc debounce, selector UI phải che dữ liệu không khớp raw query nếu UX yêu cầu không có stale display.

**Không đưa mọi hover/tooltip state vào Store** chỉ vì đã dùng NgRx. Từ khóa dùng chung và kết quả API có thể ở Store; trạng thái một autocomplete popup riêng vẫn có thể ở component.

## 15. Vòng đời subscription, AsyncPipe, toSignal và request bị hủy

Một pipeline đúng toán tử vẫn có thể tạo request thừa nếu **nhiều consumer subscribe độc lập vào cùng một cold stream** hoặc tạo `toSignal` lặp đi lặp lại.

### Dùng AsyncPipe trong template

~~~typescript
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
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

@Component({
  selector: 'app-search-async-pipe',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  template: `
    <input [formControl]="query" aria-label="Từ khóa" />

    @if (state$ | async; as state) {
      <p>{{ state.status }}</p>
    }
  `,
})
export class SearchAsyncPipeComponent {
  private readonly http = inject(HttpClient);

  readonly query = new FormControl('', { nonNullable: true });

  readonly state$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map((raw) => raw.trim()),
    debounceTime(300),
    distinctUntilChanged(),
    switchMap((value) => {
      if (value === '') {
        return of({ status: 'idle' as const });
      }

      return this.http.get<unknown[]>('/api/search', {
        params: { q: value },
      }).pipe(
        map(() => ({ status: 'success' as const })),
        startWith({ status: 'loading' as const }),
        catchError(() =>
          of({ status: 'error' as const })
        )
      );
    })
  );
}
~~~

`AsyncPipe` subscribe/unsubscribe cùng view; cú pháp `@if (state$ | async; as state)` tạo một consumer Observable cho block. Không gọi `state$ | async` lặp nhiều lần ở nhiều nơi nếu muốn chắc chắn chỉ có một subscription khi không share.

### Dùng takeUntilDestroyed khi bắt buộc subscribe thủ công

~~~typescript
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

const destroyRef = inject(DestroyRef); // Trong injection context.

this.results$.pipe(
  takeUntilDestroyed(destroyRef)
).subscribe((state) => {
  // Một consumer imperative cần cập nhật thư viện bên ngoài.
  renderInThirdPartyWidget(state);
});
~~~

Đoạn cuối là mẫu đặt trong component/service có `results$` và `renderInThirdPartyWidget` phù hợp. Nếu code đã dùng `AsyncPipe` hoặc `toSignal`, thường không cần tự tạo một subscription thứ hai chỉ để copy Observable thành writable Signal khác.

### Hai chiều hủy khác nhau

| Khi nào | Ai xử lý? | Kết quả |
|---|---|---|
| Query B đến `switchMap` khi GET A đang pending | `switchMap` | Unsubscribe inner A |
| Component bị hủy khi GET B pending | `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` | Unsubscribe toàn bộ pipeline theo owner |
| Request hoàn tất trước khi query đổi | `HttpClient` finite stream | Không còn network pending để hủy |
| User logout nhưng root search cache còn dữ liệu | Auth/session state + cache invalidation | Phải reset rõ ràng; unsubscribe đơn thuần không đủ |
| Promise riêng không hỗ trợ abort bị unsubscribe | Consumer không nhận kết quả | Công việc Promise có thể vẫn tiếp tục |

Tạo một component search scoped theo route thường giúp vòng đời đơn giản hơn một root singleton giữ mọi query trước đó. Nhưng nếu search là tính năng chia sẻ xuyên route, có thể dùng service/Store owner rõ ràng với chính sách reset theo user và query identity.

## 16. Accessibility và trải nghiệm người dùng

Search tức thời là tính năng giao diện nhiều trạng thái; mã chỉ gửi ít request là chưa đủ.

**Trạng thái có thể nhận biết:**

- Ô input có `<label>` rõ ràng.
- Thông báo “Đang tìm kiếm” có `role="status"` hoặc vùng `aria-live="polite"` để công nghệ hỗ trợ có thể nhận biết, nhưng tránh phát thông báo quá dày cho mỗi ký tự.
- Lỗi có thể dùng `role="alert"` với nội dung ngắn, không ném stack trace hoặc endpoint nội bộ cho người dùng.
- `empty` cần thông báo “Không có kết quả”, phân biệt với `idle`.
- Focus không bị tự động chuyển khỏi input khi danh sách thay đổi.
- Nếu là autocomplete có điều hướng mũi tên và chọn gợi ý, cần tuân thủ mẫu keyboard/ARIA combobox/listbox phù hợp, không chỉ thêm một thẻ `<ul>` rồi coi là widget hoàn chỉnh.

### Không để spinner nhấp nháy vô nghĩa

Nếu response cực nhanh, loading có thể xuất hiện rồi biến mất trong vài mili giây. Có thể cân nhắc threshold trước khi hiện spinner, nhưng **không giấu trạng thái request** khỏi logic nghiệp vụ. Không tạo một writable `isLoading` độc lập rồi dùng effect đuổi theo `SearchState` nếu có thể suy ra:

~~~typescript
import { computed } from '@angular/core';

const isLoading = computed(() =>
  viewState().status === 'loading'
);
~~~

Ở đây `viewState` là Signal có kiểu từ mục 8. `computed` giúp tránh trạng thái cờ loading bị quên reset sau lỗi.

### Bảo vệ dữ liệu cá nhân trong gợi ý tìm kiếm

Các query có thể chứa email, mã khách hàng hoặc thông tin cá nhân. Không log raw query tùy tiện vào analytics, URL query string hay console production; xem xét chính sách lưu và redaction. Với search theo tài khoản, backend phải kiểm tra quyền truy cập ở mỗi request. Cancellation từ client không phải cơ chế phân quyền.

Nếu dùng URL query params để hỗ trợ deep link, cần cân nhắc việc URL xuất hiện trong browser history, logs, referrer và chia sẻ liên kết. Query bí mật không nên bị đưa vào URL chỉ để dùng GET nếu kiến trúc yêu cầu bảo mật đặc biệt; hãy thiết kế API và giao diện tương ứng.

## 17. Kiểm thử với Angular HttpTestingController và fakeAsync

Kiểm thử search phải kiểm tra **cả thời gian lẫn trạng thái cuối**: debounce chưa hết thì không có GET; hết debounce thì có đúng GET; query mới đến `switchMap` sẽ cancel GET cũ; lỗi của một query không giết outer stream.

Các ví dụ dưới đây dùng `ReactiveSearchComponent` ở mục 8 và **Jasmine + Angular TestBed**. Các fixture được tạo mới giữa mỗi test. Cần đăng ký `provideHttpClient()` **trước** `provideHttpClientTesting()`.

### 17.1. Setup

~~~typescript
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { ReactiveSearchComponent } from './reactive-search.component';

describe('ReactiveSearchComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ReactiveSearchComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  // Đặt từng it(...) bên dưới trong describe này.
});
~~~

### 17.2. Debounce: nhiều lần gõ, chỉ một GET cuối

~~~typescript
it('chỉ gửi truy vấn cuối sau 300 ms yên tĩnh', fakeAsync(() => {
  const fixture = TestBed.createComponent(ReactiveSearchComponent);
  fixture.detectChanges();

  const page = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  page.searchControl.setValue('a');
  tick(100);
  page.searchControl.setValue('an');
  tick(100);
  page.searchControl.setValue('angular');

  tick(299);
  http.expectNone((req) => req.method === 'GET');
  expect(page.viewState().status).toBe('typing');

  tick(1);
  const request = http.expectOne((req) =>
    req.method === 'GET'
    && req.url === '/api/search'
    && req.params.get('q') === 'angular'
  );

  expect(page.viewState().status).toBe('loading');

  request.flush([
    { id: '1', title: 'Angular Guide' },
  ]);

  const ready = page.viewState();
  expect(ready.status).toBe('success');

  if (ready.status === 'success') {
    expect(ready.items.length).toBe(1);
    expect(ready.query).toBe('angular');
  }

  http.verify();
  fixture.destroy();
}));
~~~

Mốc thời gian trong test: `a` ở 0 ms, `an` ở 100 ms, `angular` ở 200 ms; request chỉ bắt đầu ở 500 ms khi query cuối yên 300 ms. Vì dùng `fakeAsync/tick`, test không chờ đồng hồ thật.

### 17.3. Cancellation: A vẫn pending khi B vượt qua debounce

~~~typescript
it('hủy GET A khi query B thực sự đến switchMap', fakeAsync(() => {
  const fixture = TestBed.createComponent(ReactiveSearchComponent);
  fixture.detectChanges();

  const page = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  page.searchControl.setValue('ang');
  tick(300);

  const requestA = http.expectOne((req) =>
    req.url === '/api/search'
    && req.params.get('q') === 'ang'
  );

  expect(requestA.cancelled).toBeFalse();

  page.searchControl.setValue('angular');

  // UI che kết quả cũ ngay khi raw input đổi.
  expect(page.viewState().status).toBe('typing');

  tick(299);
  // Debounce chưa kết thúc: A chưa bị unsubscribe.
  expect(requestA.cancelled).toBeFalse();

  tick(1);
  // Lúc này switchMap nhận B và hủy A.
  expect(requestA.cancelled).toBeTrue();

  const requestB = http.expectOne((req) =>
    req.url === '/api/search'
    && req.params.get('q') === 'angular'
  );

  requestB.flush([]);

  expect(page.viewState().status).toBe('empty');

  http.verify({ ignoreCancelled: true });
  fixture.destroy();
}));
~~~

Đây là lý do không nên viết assertion “vừa gọi `setValue('angular')` thì request A đã bị hủy” cho pipeline `debounceTime → switchMap`: cancellation xảy ra **khi B đi qua debounce và đến switchMap**.

### 17.4. distinctUntilChanged: query chuẩn hóa không đổi

~~~typescript
it('không gửi lại query giống emission trước', fakeAsync(() => {
  const fixture = TestBed.createComponent(ReactiveSearchComponent);
  fixture.detectChanges();

  const page = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  page.searchControl.setValue('  angular  ');
  tick(300);

  http.expectOne((req) =>
    req.url === '/api/search'
    && req.params.get('q') === 'angular'
  ).flush([{ id: '1', title: 'Angular' }]);

  // Sau trim vẫn là 'angular', giống lần đã phát trước.
  page.searchControl.setValue('angular');
  tick(300);
  http.expectNone((req) => req.method === 'GET');

  expect(page.viewState().status).toBe('success');

  // Query khác -> gửi GET.
  page.searchControl.setValue('rxjs');
  tick(300);
  http.expectOne((req) =>
    req.params.get('q') === 'rxjs'
  ).flush([]);

  // Quay về angular sau rxjs: khác emission gần nhất.
  page.searchControl.setValue('angular');
  tick(300);
  http.expectOne((req) =>
    req.params.get('q') === 'angular'
  ).flush([]);

  http.verify();
  fixture.destroy();
}));
~~~

Điều này chứng minh `distinctUntilChanged` không phải cache: cùng `'angular'` có thể được gửi lại nếu query gần nhất là `'rxjs'`.

### 17.5. Lỗi HTTP không làm ngừng những lần tìm sau

~~~typescript
it('chuyển lỗi thành state và vẫn tìm tiếp được', fakeAsync(() => {
  const fixture = TestBed.createComponent(ReactiveSearchComponent);
  fixture.detectChanges();

  const page = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  page.searchControl.setValue('angular');
  tick(300);

  http.expectOne((req) =>
    req.params.get('q') === 'angular'
  ).flush(
    { message: 'Server unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(page.viewState().status).toBe('error');

  page.searchControl.setValue('rxjs');
  tick(300);

  http.expectOne((req) =>
    req.params.get('q') === 'rxjs'
  ).flush([{ id: '2', title: 'RxJS' }]);

  expect(page.viewState().status).toBe('success');

  http.verify();
  fixture.destroy();
}));
~~~

Nếu `catchError` nằm ngoài outer pipeline và làm outer complete, case “lỗi rồi search tiếp” sẽ thất bại. Đây là test regression quan trọng.

### 17.6. Dọn request khi component bị hủy

~~~typescript
it('teardown HTTP pending khi component bị hủy', fakeAsync(() => {
  const fixture = TestBed.createComponent(ReactiveSearchComponent);
  fixture.detectChanges();

  const page = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  page.searchControl.setValue('angular');
  tick(300);

  const pending = http.expectOne((req) =>
    req.params.get('q') === 'angular'
  );

  expect(pending.cancelled).toBeFalse();

  fixture.destroy(); // toSignal được teardown theo injection context.

  expect(pending.cancelled).toBeTrue();
  http.verify({ ignoreCancelled: true });
}));
~~~

`http.verify({ignoreCancelled:true})` phù hợp khi test **có chủ đích** hủy request. Không dùng option này để che mọi request bị bỏ quên trong test suite.

### Một lưu ý về môi trường kiểm thử

Các ví dụ giả định runner Angular có `fakeAsync` và timer RxJS mặc định hoạt động dưới zone/testing setup phù hợp. Với ứng dụng zoneless hoặc phiên bản Angular sử dụng hệ thống đồng bộ hóa test khác, cần chọn harness/timer API tương ứng; **giữ nguyên các điều kiện cần chứng minh** (thời điểm gọi GET, cancellation, state và teardown) thay vì dựa vào độ trễ thực.

## 18. Kiểm thử luồng RxJS độc lập bằng Subject

Ngoài HttpTestingController, một test thuần RxJS giúp chứng minh `switchMap` unsubscribe inner cũ **mà không cần mạng**.

~~~typescript
import { Observable, Subject, switchMap } from 'rxjs';

describe('switchMap latest-only', () => {
  it('teardown luồng A và bỏ emission cũ', () => {
    const query$ = new Subject<string>();
    const sources = new Map<string, Subject<string>>();
    const disposed: string[] = [];
    const values: string[] = [];

    function requestFor(query: string): Observable<string> {
      const source = new Subject<string>();
      sources.set(query, source);

      return new Observable<string>((subscriber) => {
        const inner = source.subscribe(subscriber);

        return () => {
          disposed.push(query);
          inner.unsubscribe();
        };
      });
    }

    const sub = query$.pipe(
      switchMap(requestFor)
    ).subscribe((value) => values.push(value));

    query$.next('A');
    query$.next('B');

    expect(disposed).toContain('A');

    // Source A vẫn có thể next, nhưng consumer A đã bị hủy.
    sources.get('A')!.next('stale-A');
    sources.get('B')!.next('current-B');

    expect(values).toEqual(['current-B']);

    sub.unsubscribe();
    query$.complete();
    sources.forEach((source) => source.complete());
  });
});
~~~

Test thuần RxJS này kiểm tra **semantics của flattening**. Nó không chứng minh browser abort request HTTP; điều đó thuộc về kiểm thử HttpClient ở mục trước. Cả hai dạng test bổ sung cho nhau.

### Những case khác nên kiểm tra

| Kịch bản | Kết quả mong đợi |
|---|---|
| Mở trang, input rỗng | `idle`, không gửi GET |
| Chỉ nhập khoảng trắng | Không GET, không hiển thị empty giả |
| Gõ nhanh nhiều ký tự | GET sau debounce cho query cuối |
| Hai query liên tiếp khác raw nhưng cùng normalized | Không GET thứ hai nếu normalized không đổi |
| GET A pending, B đã debounce | Unsubscribe A, bắt đầu GET B |
| A trả trước khi B qua debounce | UI không hiển thị kết quả A nếu raw query đang là B |
| B trả `[]` | `empty`, không phải `loading` |
| HTTP B trả 500 | `error`, không biến thành danh sách rỗng |
| Sau lỗi B, nhập C | Có thể tạo GET C và nhận success |
| Component bị hủy trong lúc GET chờ | Teardown subscription, không cập nhật view đã hủy |
| Đổi user/tenant khi search root còn cache | Reset/cô lập dữ liệu A trước khi B đọc |
| Có hai consumer cùng đọc search stream | Không nhân request ngoài dự kiến, chia sẻ đúng scope |

## 19. Các lỗi phổ biến và cách chẩn đoán

| Dấu hiệu | Nguyên nhân khả dĩ | Hướng kiểm tra/sửa |
|---|---|---|
| Gõ từng ký tự đều tạo GET | Thiếu `debounceTime` hoặc debounce đặt sau HTTP | Chuẩn hóa rồi debounce **trước** việc tạo HTTP |
| Nhập cùng query vẫn gọi GET hai lần | Chưa `distinctUntilChanged`, comparator sai hoặc có hai subscription | So sánh normalized query; kiểm tra consumer |
| `' a '` và `'a'` phát hai GET | Distinct chạy trước trim/normalize hoặc chuẩn hóa sai | `map(trim)` trước `distinctUntilChanged` |
| Query A trả muộn đè kết quả B | `mergeMap`, nhiều `subscribe` độc lập hoặc callback chưa guard | `switchMap` theo identity, kiểm tra view/query |
| A vẫn chạy trong 300 ms sau khi gõ B | `debounceTime` nằm trước `switchMap` | Đây là timing đã thiết kế; cân nhắc hủy sớm với outer switchMap |
| UI hiện dữ liệu A khi input đã là B | Kết quả A về trong cửa sổ debounce | Gắn query vào result, che state không khớp raw input |
| Xóa ô tìm kiếm nhưng kết quả còn nguyên | Lọc bỏ query `''` bằng `filter` trước `switchMap` | Cho query rỗng tạo `idle` và hủy inner khi đến |
| Mảng rỗng hiển thị trước khi có HTTP | Dùng `[]` làm seed và coi là “empty” | Union `idle/loading/empty/success/error` |
| Một HTTP 500 làm ô tìm kiếm ngừng hoạt động | `catchError` ở ngoài khiến outer stream complete | `catchError` bên trong từng inner request |
| HTTP 500 bị coi là không có kết quả | Catch trả `[]` | Phát `error` riêng, không đánh đồng empty |
| Đổi category nhưng query giống nhau không GET | Distinct chỉ so query, không xét category | Comparator trên toàn bộ query identity |
| Đổi workspace vẫn thấy dữ liệu user cũ | Cache/Store không ràng buộc user/session | Scope cache/params, reset khi logout |
| API chạy nhiều lần dù input không đổi | Nhiều `AsyncPipe` hoặc `toSignal` độc lập vào cold stream | Chia sẻ một stream/state có owner rõ |
| `FormControl` và Signal tự sửa qua lại | Hai writable nguồn chân lý | Một owner, bridge một chiều |
| UI nhấp nháy spinner | `loading` phát ngay mỗi request nhanh | Tối ưu UX theo threshold nhưng giữ state chính xác |
| Test đôi khi pass đôi khi fail | Chờ thời gian thật hoặc thiếu flush/tick | `fakeAsync/tick`, mock HTTP có thứ tự xác định |
| Request đã cancel nhưng server vẫn ghi | Dùng cancellation client cho mutation | Tách command, idempotency/kiểm tra server |
| Mỗi lần điều hướng lại thêm một subscriber | Teardown chưa đúng owner | `AsyncPipe`, `toSignal`, `takeUntilDestroyed` |

### Chẩn đoán một lượt search từ đầu đến cuối

Khi thấy hai GET giống nhau trong Network, đừng mặc định đó là do `distinctUntilChanged` “không hoạt động”. Hãy kiểm tra theo thứ tự:

1. **Nguồn query:** `valueChanges` có thực sự phát hai lần (ví dụ do `setValue` trong cả handler và effect)?
2. **Chuẩn hóa:** hai query có cùng nghĩa không; có khác khoảng trắng/locale/case theo hợp đồng backend không?
3. **Debounce:** emission nào đã sống đủ thời gian không có emission khác?
4. **Distinct:** comparator có kiểm tra đúng các trường ảnh hưởng API không?
5. **Số subscription:** stream cold có bị subscribe hai lần bởi template, service hoặc `toSignal` khác nhau không?
6. **Cache/HTTP interceptor:** một cơ chế retry hoặc auth refresh có chủ động gửi lại request không?
7. **Vòng đời:** consumer cũ còn sống sau route destroy không?
8. **Server:** có redirect, proxy hoặc request từ thành phần khác tới cùng URL không?

Có thể instrument **các cột mốc** một cách an toàn trong môi trường phát triển:

~~~typescript
import { tap } from 'rxjs';

const debug$ = source$.pipe(
  tap(() => console.debug('[search] nguồn có emission')),
  debounceTime(300),
  tap(() => console.debug('[search] qua debounce')),
  distinctUntilChanged(),
  tap(() => console.debug('[search] qua distinct')),
  switchMap((query) =>
    searchApi(query).pipe(
      tap(() => console.debug('[search] response hiện hành'))
    )
  )
);
~~~

Đoạn ngắn giả định `source$` và `searchApi` được định nghĩa trong ứng dụng. Với request nhạy cảm, **không in raw query, token hay response chứa PII vào log production**. `tap` dùng quan sát, không nên chứa logic đổi state để “sửa” một pipeline gây race.

## 20. Bài thực hành: phân tích timeline và xây search đúng nghiệp vụ

Một ứng dụng Angular có ô tìm khách hàng và API:

~~~text
GET /api/customers?q=<query>
Response HTTP 200: Customer[]
Customer = { id: string; displayName: string }
Không có kết quả: []
Lỗi server: HTTP 503
Người dùng tìm dữ liệu riêng tư trong tenant hiện hành.
~~~

Yêu cầu nghiệp vụ:

- Khi người dùng nhập, chuẩn hóa bằng `trim()`, API tìm **không phân biệt chữ hoa/thường** theo hợp đồng server.
- Chỉ gọi API khi query có ít nhất **2 ký tự**.
- Chờ **300 ms** từ lần input cuối.
- Nếu query mới đến, chỉ kết quả của query hiện hành được phép hiển thị.
- Có trạng thái `idle`, `typing`, `loading`, `empty`, `success` và `error`.
- Khi đổi tenant hoặc đăng xuất, phải hủy công việc cũ và reset dữ liệu riêng tư.
- Người dùng muốn gõ tiếp sau một lần HTTP 503, không cần refresh cả trang.

### Phần A — Phân tích timing của pipeline chuẩn

Giả sử **query `'ang'` đã qua debounce và GET A được khởi tạo ở t=0 ms**. Sau đó:

| Mốc tương đối | Sự kiện |
|---|---|
| t = 0 ms | `GET /api/customers?q=ang` đang pending |
| t = 40 ms | Người dùng thêm ký tự, raw input thành `'angular'` |
| t = 160 ms | Server trả kết quả A cho `'ang'` |
| t = 340 ms | Query `'angular'` qua `debounceTime(300)`, đến `switchMap` |
| t = 460 ms | Server trả kết quả B `[]` |
| t = 500 ms | Người dùng nhập `' Angular '` (thêm hoa/thường/khoảng trắng) |
| t = 800 ms | Khoảng debounce kết thúc |

**Câu hỏi:**

1. GET A có bị hủy **ngay ở t=40 ms** không? Vì sao?
2. Ở t=160 ms, kết quả A có thể đến outer stream không? Giao diện nên làm gì để không hiển thị sai so với raw input?
3. Ở t=340 ms, có chắc còn một GET A đang chạy để hủy không?
4. Ở t=460 ms, trạng thái đúng là `empty` hay `loading`?
5. Nếu chuẩn hóa query bằng `trim().toLowerCase()` trước `distinctUntilChanged`, truy vấn `' Angular '` ở t=500 ms có tạo GET mới vào t=800 ms không?
6. Nếu thay pipeline bằng `distinctUntilChanged → switchMap(timer(300) → HTTP)`, việc hủy A sẽ xảy ra tại mốc nào?
7. Nếu GET B trả 503 thay vì `[]`, sau đó người dùng nhập `'rxjs'`, toán tử lỗi nên đặt ở đâu để vẫn tìm tiếp?

### Phần B — Tự xây component

Viết một component Angular có:

- `FormControl<string>` không nhận `null`, dùng `ReactiveFormsModule`.
- Một pipeline RxJS theo query và scope tenant.
- Chính sách `minLength=2`: với query ngắn hơn, không gửi GET, UI hiển thị `idle/typing` thích hợp.
- `debounceTime(300)`, `distinctUntilChanged` và `switchMap` theo thứ tự được chọn và giải thích lý do.
- `HttpClient.get<Customer[]>` với `params` đúng và backend authentication phù hợp.
- State có query đi kèm để chống hiển thị response cũ.
- Teardown khi component bị hủy.
- Test rằng hai query khác nhau phát theo thứ tự sẽ cancel inner cũ và callback cũ không làm UI đổi ngược.
- Test rằng logout giữa lúc GET đang chờ sẽ không hiển thị dữ liệu tenant/tài khoản cũ.

Không cần lưu toàn bộ raw query trong NgRx nếu nó chỉ phục vụ một input. Nếu data/search state được nhiều route cùng dùng, nêu lý do chọn service hoặc Store và cách invalidate theo phiên.

### Gợi ý tự đối chiếu

1. **Không**. Vì B còn nằm trong `debounceTime`, `switchMap` chưa nhận query B.
2. **Có thể**, vì request A vẫn pending tới t=160 ms và có thể complete trước khi B qua debounce. UI nên so sánh query đi cùng state kết quả với **normalized raw input hiện tại**; nếu khác, hiển thị `typing`/loading thay vì A.
3. **Không**. Theo giả định A đã trả ở t=160 ms; tới t=340 ms `switchMap` đổi sang B, nhưng inner A đã hoàn tất nên không còn network để hủy.
4. `empty`: HTTP 200 trả `[]` là **kết quả rỗng đã xác nhận**, không phải pending.
5. **Không**, nếu cả hai trở thành normalized query `'angular'` và không có emission khác xen giữa; `distinctUntilChanged` chặn emission liên tiếp trùng query. Nếu tenant/page đổi, comparator/key còn phải xét các trường đó.
6. Outer `switchMap` nhận raw normalized query mới ngay ở **t=40 ms**, nên có thể unsubscribe A lúc ấy; GET B chỉ bắt đầu sau timer 300 ms. Cần xét nguồn input/`toObservable` cụ thể để biết chính xác lúc nó phát; không buộc mọi lệnh `set` đồng bộ tương đương một emission.
7. Đặt `catchError` **trong inner HTTP** của `switchMap`, chuyển lỗi thành `SearchState.error`; không để outer `valueChanges` hoàn tất do lỗi của một request.

### Gợi ý kiểm thử tối thiểu

| Test | Khẳng định |
|---|---|
| `'a'` rồi `'an'` rồi `'angular'` trong 300 ms | Chỉ GET query cuối đủ điều kiện |
| `'angular'` và `' Angular '` sau normalize | Không gửi GET trùng liên tiếp |
| `'angular'` → `'rxjs'` → `'angular'` | Lần `'angular'` cuối vẫn có thể GET vì distinct không phải cache |
| A pending, B qua debounce | A bị cancel, B bắt đầu |
| A complete khi B còn debounce | Raw-query guard che A |
| HTTP 200 trả `[]` | `empty` |
| HTTP 503 rồi input khác | `error` rồi có thể `success` |
| Query rỗng, dưới 2 ký tự | Không gửi GET |
| Component destroy | Pipeline/GET đang chờ được teardown |
| Đổi tenant/logout | Private data và query state theo phạm vi cũ không hiện lại |

## 21. Checklist trước khi bàn giao tìm kiếm tức thời

- [ ] Input có **một owner writable** (FormControl hoặc Signal), không tạo vòng đồng bộ hai chiều?
- [ ] Chuỗi được chuẩn hóa **theo đúng hợp đồng API** trước khi so sánh trùng?
- [ ] `debounceTime` có thời lượng hợp lý và đã kiểm thử nhập nhanh/IME?
- [ ] `distinctUntilChanged` so sánh đúng query identity (kể cả filter/page/tenant nếu cần)?
- [ ] `switchMap` là toán tử đúng cho “chỉ kết quả mới nhất”, không dùng nhầm cho mutation?
- [ ] Đã phân biệt **thời điểm raw input đổi** với **thời điểm query qua debounce đến switchMap**?
- [ ] Nếu request cũ còn chạy trong cửa sổ debounce, UI có che dữ liệu không khớp raw query?
- [ ] Nếu yêu cầu hủy ngay, đã cân nhắc `switchMap(timer → HTTP)` thay vì chỉ debounce bên ngoài?
- [ ] Query rỗng và query quá ngắn có tạo state hợp lệ, không gửi GET và không giữ dữ liệu sai?
- [ ] `startWith(loading)` cùng `catchError` có nằm trong **mỗi inner request**?
- [ ] HTTP trả mảng rỗng được hiển thị là **empty đã xác nhận**, không phải lỗi hoặc pending?
- [ ] Một lần 503 không làm chết toàn bộ luồng nhập liệu?
- [ ] Component có teardown bằng `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed`?
- [ ] Có tránh hai subscription độc lập làm nhân đôi HTTP cold không?
- [ ] Cache/`shareReplay` có ranh giới phiên và không phát dữ liệu người trước sau logout?
- [ ] UI có label, thông báo trạng thái/lỗi và keyboard accessibility phù hợp?
- [ ] Backend vẫn kiểm tra quyền và giới hạn input; cancellation client không bị coi là phân quyền?
- [ ] Unit test đã bao phủ debounce timing, distinct, cancel, query rỗng, lỗi và vòng đời component?

**Ghi nhớ:** `debounceTime` giảm nhịp tìm, `distinctUntilChanged` loại truy vấn **liên tiếp** không đổi, còn `switchMap` bỏ theo dõi request cũ khi nhận query mới. Bộ ba này tạo nền tảng tìm kiếm HTTP phản ứng trong Angular, nhưng ứng dụng đáng tin cậy còn cần **chuẩn hóa đúng**, **trạng thái UI tường minh**, **đối chiếu raw query để tránh dữ liệu cũ trong cửa sổ debounce**, **teardown**, **cache theo phiên** và **kiểm thử thời gian/cancellation**. Đây là chỗ Signals, RxJS và NgRx bổ sung cho nhau thay vì trở thành ba bản sao writable của cùng một dữ liệu.

### Tài liệu tham khảo

- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [Angular — takeUntilDestroyed](https://angular.dev/ecosystem/rxjs-interop/take-until-destroyed)
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime)
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay)
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Store](https://ngrx.io/guide/store)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)
- [MDN — ARIA live regions](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions)



