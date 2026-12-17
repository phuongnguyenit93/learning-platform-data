# Đồng bộ bộ lọc với URL mà không tạo vòng lặp điều hướng

## 1. Bài toán: UI, URL và dữ liệu có thể lệch nhau như thế nào?

Một màn hình Angular hiển thị danh mục sản phẩm với **từ khóa, danh mục, sắp xếp và số trang**. Người dùng mong muốn sao chép URL để chia sẻ kết quả, tải lại trang mà không mất bộ lọc, và dùng Back/Forward để quay lại một lựa chọn trước đó.

Ví dụ URL có nghĩa nghiệp vụ:

```text
/products?q=angular&category=books&sort=price-asc&page=2
```

Tình huống dễ gây lỗi:

1. Người dùng nhập từ khóa `angular`. FormControl phát `valueChanges`; code gọi `router.navigate` để ghi vào URL.
2. Angular Router cập nhật `queryParamMap`. Component đọc URL rồi gọi `formControl.setValue('angular')`.
3. Lần `setValue` ấy phát `valueChanges` lần nữa, dẫn tới một lời gọi `navigate` nữa.
4. Nếu có thêm `effect` theo dõi Signal bộ lọc rồi ghi ngược URL, hai hướng đồng bộ có thể tạo một **vòng phản hồi** hoặc ít nhất nhiều navigation/GET không cần thiết.

Hậu quả thường thấy: history có nhiều mục cho từng phím, kết quả HTTP bị tải lặp, URL “giật” giữa hai trạng thái, input mất vị trí con trỏ, hoặc Back đưa người dùng về một state khác với thứ họ nhìn thấy.

Trong chương **Router và sự kiện** của module **ANGULAR_REACTIVE_PROGRAMMING**, bài này đặt nguyên tắc: **URL là nguồn sự thật cho bộ lọc đã xác nhận; tương tác người dùng là ý định yêu cầu Router thay đổi URL; Router phát ra bộ lọc mới cho UI và pipeline dữ liệu**. Chúng ta kết hợp Angular Router, Reactive Forms, Signals, RxJS và những bài kiểm thử chuyển đổi trạng thái để giữ hệ thống một chiều.

**Sau bài học, bạn có thể:**

1. Giải thích vì sao hai chiều `form ⇄ URL` dễ tạo vòng lặp.
2. Đọc `ActivatedRoute.queryParamMap` theo cách phản ứng với mọi navigation, không giữ mãi một `snapshot`.
3. Parse, chuẩn hóa và serialize query params thành một kiểu `CatalogFilters` an toàn.
4. Chỉ gọi `router.navigate` khi **ý định của người dùng** khác với state URL đã áp dụng, giữ/lược bỏ params có kiểm soát.
5. Đồng bộ dữ liệu URL về FormControl mà không phát sự kiện ngược bằng `emitEvent: false`.
6. Chọn `replaceUrl` cho chỉnh sửa từ khóa liên tiếp và lịch sử mới cho những thay đổi cần quay lại.
7. Dùng `switchMap` tải GET theo bộ lọc mới nhất, hủy yêu cầu cũ và bắt lỗi trong inner pipeline.
8. Viết unit test, router integration test và HTTP test để chứng minh không có navigation loop/race.

## 2. Định nghĩa hợp đồng URL trước khi xây component

Ở màn hình ví dụ, bộ lọc có bốn trường:

| Query key | Kiểu ở ứng dụng | Giá trị mặc định | Quy tắc |
| --- | --- | --- | --- |
| `q` | `string` | `''` | Trim; tối đa 80 ký tự; không đưa thông tin nhạy cảm vào URL. |
| `category` | `'all' \| 'books' \| 'tech'` | `'all'` | Chỉ nhận một trong các giá trị được cho phép. |
| `sort` | `'relevance' \| 'price-asc' \| 'price-desc'` | `'relevance'` | Giá trị khác danh sách cho phép trở về mặc định. |
| `page` | `number` | `1` | Số nguyên dương từ 1 đến 999 trong ví dụ. |

Quy tắc tương tác:

- **Từ khóa/danh mục/sắp xếp thay đổi:** quay về trang 1.
- **Chuyển trang:** giữ ba bộ lọc còn lại.
- **Trở về mặc định:** lược bỏ các query key mặc định để URL ngắn, ví dụ `/products`.
- **Không có thay đổi về ý nghĩa:** không yêu cầu Router điều hướng lần nữa.
- **URL đến từ bookmark, reload, Back/Forward hoặc link ngoài:** phải cập nhật UI và tải dữ liệu tương ứng mà **không tự ghi URL ngược lại**.
- **Tham số không do màn hình sở hữu:** có thể được giữ bằng `queryParamsHandling: 'merge'` nếu được phép, hoặc bỏ bằng allow-list khi chuyển sang ngữ cảnh khác.

### Các ví dụ chuẩn hóa

| URL đến | Bộ lọc ứng dụng hiểu |
| --- | --- |
| `/products` | `q=''`, `category='all'`, `sort='relevance'`, `page=1` |
| `/products?q=%20rxjs%20&category=books` | `q='rxjs'`, `category='books'`, `sort='relevance'`, `page=1` |
| `/products?page=0&sort=invalid` | `page=1`, `sort='relevance'` |
| `/products?page=02&category=tech` | `page=1`, `category='tech'` theo quy tắc chỉ nhận số có dạng chuẩn |
| `/products?page=999999` | `page=1` theo giới hạn của ví dụ |
| `/products?q=a&q=b` | `ParamMap.get('q')` lấy giá trị đầu; nếu nghiệp vụ cần mảng phải dùng `getAll` |

**Lưu ý:** parse giá trị sai thành mặc định **không đòi hỏi ngay lập tức điều hướng URL để “sửa” nó**. UI có thể hiểu đúng state mà không tạo navigation phụ. Nếu sản phẩm muốn URL luôn ở dạng canonical, việc chuẩn hóa cần một quy tắc riêng, có guard và chính sách `replaceUrl` để không lặp.

## 3. Sơ đồ một chiều: không còn hai người cùng sở hữu state

```mermaid
flowchart LR
    U["Sự kiện người dùng"] --> I["Intent: thay filter / page"]
    I --> G{"Giá trị mới khác URL?"}
    G -->|Không| X["Không navigate"]
    G -->|Có| N["router.navigate()"]
    N --> R["ActivatedRoute.queryParamMap"]
    B["Bookmark / Reload / Back / Forward"] --> R
    R --> P["Parse + chuẩn hóa"]
    P --> S["Signal / Observable bộ lọc"]
    S --> F["Form control: emitEvent false"]
    S --> H["switchMap HTTP GET"]
    H --> V["ViewModel loading / ready / error"]
    F -.->|"chỉ sự kiện người dùng"| U
```

Hai khái niệm cần tách:

1. **`appliedFilters`:** bộ lọc đã được Router xác nhận trong URL; đây là nguồn sự thật cho dữ liệu hiển thị.
2. **`queryDraft`:** chuỗi người dùng đang gõ trong input, có thể chưa được áp dụng vì debounce hoặc navigation chưa hoàn tất.

Luồng hợp lệ là `URL → appliedFilters → VM/DOM` và `UI intent → Router → URL`. **Không** tạo thêm một `effect` đọc `appliedFilters` rồi lập tức gọi `router.navigate` để “đồng bộ”, vì đọc URL vốn đã là đầu vào của appliedFilters.

Sự kiện chỉ chảy ngược lên Router **khi người dùng phát một ý định thật**, và còn phải vượt qua điều kiện no-op. Back/Forward là **đầu vào từ Router**, không phải ý định cần lặp lại bằng một `navigate` mới.

### Trường hợp nào không nên lấy URL làm nguồn sự thật?

Không phải mọi dữ liệu giao diện đều nên nằm trong query string:

- Trạng thái tạm của popup, con trỏ chuột, loading của HTTP, dữ liệu đăng nhập và token không nhất thiết thuộc URL.
- Bản nháp tìm kiếm chưa áp dụng có thể nằm trong FormControl cục bộ.
- Giỏ hàng hoặc quyền truy cập cần source of truth ở service/Store/server tương ứng.
- Token truy cập, email riêng tư, thông tin cá nhân hoặc nội dung nhạy cảm không được đưa vào URL vì có thể xuất hiện trong lịch sử, log và `Referer`.

URL phù hợp cho **trạng thái điều hướng có thể chia sẻ/khôi phục** như filter, sort và page. Các kết quả HTTP được xác nhận vẫn thuộc adapter/cache/Store; URL chỉ biểu diễn **tham số của kết quả**.

## 4. `queryParamMap` khác gì `snapshot` và `Router.events`?

Angular cung cấp các nguồn thông tin khác nhau:

| API | Dữ liệu / thời điểm | Phù hợp |
| --- | --- | --- |
| `route.snapshot.queryParamMap` | Query params ở **một thời điểm**. | Khởi tạo đồng bộ hoặc đọc nhanh trong một thao tác. |
| `route.queryParamMap` | `Observable<ParamMap>` cập nhật khi query params thay đổi. | **Nguồn chính** để đồng bộ filter theo URL. |
| `route.paramMap` | Tham số path như `/products/:id`, **không** phải query string. | Định danh tài nguyên từ đường dẫn. |
| `router.events` | Sự kiện vòng đời navigation: Start, End, Cancel, Error... | Progress/analytics và những tác vụ liên quan **đến navigation**. |
| `router.url` | Chuỗi URL hiện tại. | Kiểm tra/hiển thị URL hoặc phân tích với `parseUrl` khi cần. |

Một component có thể được Router **tái sử dụng** khi chỉ có query string thay đổi. `ngOnInit` không nhất thiết chạy lại cho mỗi lần đổi `?page=...`, nên đọc `snapshot` đúng một lần rồi không subscribe sẽ khiến UI và URL lệch nhau.

```ts
import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { map } from 'rxjs';

@Component({
  selector: 'app-query-demo',
  standalone: true,
  template: `<p>Hãy xem bộ lọc trong URL.</p>`,
})
export class QueryDemoComponent {
  private readonly route = inject(ActivatedRoute);

  readonly q$ = this.route.queryParamMap.pipe(
    map(params => params.get('q') ?? ''),
  );
}
```

Không cần subscribe vào `Router.events` rồi mỗi lần `NavigationEnd` lại gọi `this.route.snapshot.queryParamMap` chỉ để biết query đang dùng, bởi `queryParamMap` đã là một nguồn reactive chuyên dụng. `Router.events` vẫn có vai trò khi bạn cần phân biệt navigation được bắt đầu, bị hủy, redirect hay hoàn tất.

**Đặc điểm cần nhớ:** query params có phạm vi toàn URL, trong khi `paramMap` liên quan đến các segment/path đang được kích hoạt. Nếu route có nhiều cấp, phải chọn đúng `ActivatedRoute` cho path param; query params có thể được đọc ở route đang sở hữu component.

## 5. Hàm parse và so sánh semantic: nền móng chống loop

Đặt mã chuẩn hóa ở một module thuần, độc lập component và Router lifecycle. Nó giúp cùng một URL luôn ra cùng một bộ lọc đã kiểm chứng.

```ts
// catalog-filters.ts
import type { ParamMap, Params } from '@angular/router';

export type Category = 'all' | 'books' | 'tech';
export type SortOrder = 'relevance' | 'price-asc' | 'price-desc';

export interface CatalogFilters {
  readonly q: string;
  readonly category: Category;
  readonly sort: SortOrder;
  readonly page: number;
}

export const DEFAULT_FILTERS: CatalogFilters = {
  q: '',
  category: 'all',
  sort: 'relevance',
  page: 1,
};

export function cleanQuery(value: string): string {
  return value.trim().slice(0, 80);
}

export function isCategory(value: string): value is Category {
  return value === 'all' || value === 'books' || value === 'tech';
}

export function isSortOrder(value: string): value is SortOrder {
  return value === 'relevance' ||
    value === 'price-asc' ||
    value === 'price-desc';
}

export function normalizeFilters(filters: CatalogFilters): CatalogFilters {
  return {
    q: cleanQuery(filters.q),
    category: isCategory(filters.category) ? filters.category : 'all',
    sort: isSortOrder(filters.sort) ? filters.sort : 'relevance',
    page: Number.isSafeInteger(filters.page)
      ? Math.min(999, Math.max(1, filters.page))
      : 1,
  };
}

export function readFilters(params: ParamMap): CatalogFilters {
  const rawCategory = params.get('category') ?? '';
  const rawSort = params.get('sort') ?? '';
  const rawPage = params.get('page') ?? '';

  // Chỉ nhận dạng chữ số chuẩn, không nhận "1.5", "-1", "1e3", "02".
  const page = /^[1-9]\d{0,2}$/.test(rawPage)
    ? Number(rawPage)
    : 1;

  return {
    q: cleanQuery(params.get('q') ?? ''),
    category: isCategory(rawCategory) ? rawCategory : 'all',
    sort: isSortOrder(rawSort) ? rawSort : 'relevance',
    page,
  };
}

export function sameFilters(a: CatalogFilters, b: CatalogFilters): boolean {
  return a.q === b.q &&
    a.category === b.category &&
    a.sort === b.sort &&
    a.page === b.page;
}

export function filtersToQueryParams(filters: CatalogFilters): Params {
  const f = normalizeFilters(filters);
  return {
    q: f.q || null,
    category: f.category === 'all' ? null : f.category,
    sort: f.sort === 'relevance' ? null : f.sort,
    page: f.page === 1 ? null : f.page,
  };
}
```

### Giải thích các quyết định

1. `ParamMap.get` trả `string | null`; luôn parse sang kiểu có kiểm soát, không ép `Number(...)` một cách vô điều kiện.
2. `q` được trim và giới hạn độ dài ở cả hướng đọc URL lẫn hướng commit từ UI.
3. `category`/`sort` là enum allow-list; giá trị lạ không được gửi vào HTTP adapter như một giá trị được tin cậy.
4. `page` chỉ chấp nhận số nguyên dương ở dạng chuẩn, tối đa 999 trong bài. Trang vượt tổng số trang thật là một chính sách **khác**, chỉ có thể xác định sau khi nhận dữ liệu.
5. `sameFilters` so sánh **ý nghĩa**, không so reference object: parse URL mỗi lần tạo object mới nhưng không có nghĩa bộ lọc thay đổi.
6. `filtersToQueryParams` dùng `null` cho giá trị mặc định để **xóa key** khi tạo URL bằng `queryParamsHandling:'merge'`; những key không sở hữu không bị đụng tới.

**Giới hạn rõ ràng:** Hàm trên chỉ kiểm tra **hợp đồng UI của ví dụ**, không tự bảo đảm backend chấp nhận mọi chuỗi Unicode hay mọi giá trị tối đa 80 ký tự. Server vẫn phải xác thực tham số. Nếu ID danh mục có tính phân quyền hoặc theo tenant, kiểm tra danh mục ở server thay vì tin giá trị URL.

### Vì sao không dùng `JSON.stringify(a) === JSON.stringify(b)`?

So sánh JSON có thể phụ thuộc thứ tự property và những chi tiết serialization không thuộc ý nghĩa filter. Với bốn trường, so sánh field minh bạch hơn, dễ kiểm thử và không cần tạo string tạm.

### `normalizeFilters` không có side effect

Hàm thuần trả dữ liệu hợp lệ, **không gọi Router**. Tách như vậy giúp kiểm tra canonical/validity ở unit test, đồng thời tránh chuyện một setter dữ liệu bất ngờ thay đổi URL trong lúc đang parse.

## 6. Cơ chế viết URL: `merge`, `replace` và giá trị `null`

Giả sử người dùng đang ở:

```text
/products?q=angular&category=books&page=3&source=newsletter#results
```

Khi đổi sort sang `price-asc` và reset page 1, ứng dụng muốn:

```text
/products?q=angular&category=books&sort=price-asc&source=newsletter#results
```

Trong Angular Router:

```ts
import { ActivatedRoute, Router } from '@angular/router';

// Trong component đã inject router và route:
void router.navigate([], {
  relativeTo: route,
  queryParams: {
    sort: 'price-asc',
    page: null, // Bỏ page để dùng mặc định 1.
  },
  queryParamsHandling: 'merge',
  preserveFragment: true,
  replaceUrl: false,
});
```

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `relativeTo: route` | Điều hướng trên route hiện hành khi dùng `navigate([])`. |
| `queryParamsHandling: 'merge'` | Gộp param mới với param hiện có; key trùng bị giá trị mới ghi đè. |
| `queryParamsHandling: 'replace'` | Thay bộ query params bằng bộ được chỉ định; có thể làm mất các key không nêu. |
| `queryParamsHandling: 'preserve'` | Giữ query params hiện tại và **bỏ qua** các query params mới; không phù hợp để cập nhật filter. |
| `page: null` | Xóa param `page` khi tạo URL; UI hiểu thiếu `page` là trang 1. |
| `preserveFragment: true` | Giữ `#results` nếu cần giữ điểm neo. |
| `replaceUrl: true` | Thay entry hiện hành trong browser history, thay vì thêm entry mới. |
| `skipLocationChange: true` | Điều hướng mà không cập nhật URL hiển thị thông thường; **không phù hợp** khi mục tiêu chính là đồng bộ bộ lọc với URL chia sẻ được. |

Không lạm dụng `queryParamsHandling: 'merge'` cho mọi route: khi chuyển từ màn hình tìm kiếm sang một chức năng không liên quan, việc giữ token, param định tuyến cũ hoặc filter hết ý nghĩa có thể làm URL rối và tạo nguy cơ lộ dữ liệu. Với điều hướng sang route khác, cân nhắc **allow-list tham số được giữ** hoặc dùng `replace` tường minh.

**Không nối query string thủ công:** `router.navigate` xử lý encoding và fragment; dùng string concatenation dễ tạo URL sai khi người dùng nhập dấu cách, `&`, `?` hoặc ký tự Unicode.

## 7. Chặn navigation no-op bằng so sánh bộ lọc đã áp dụng

Một thay đổi UI có thể không làm thay đổi ý nghĩa. Ví dụ URL đã có `q=rxjs` mà người dùng gõ `' rxjs '`; sau trim, kết quả vẫn là `rxjs`. Gọi `navigate` thêm lần nữa không cần thiết.

```ts
// Trong component có router, route, filters Signal:
private navigateFilters(
  next: CatalogFilters,
  replaceUrl: boolean,
): Promise<boolean> {
  const desired = normalizeFilters(next);
  const current = this.filters();

  if (sameFilters(desired, current)) {
    return Promise.resolve(false); // Không tạo navigation mới.
  }

  return this.router.navigate([], {
    relativeTo: this.route,
    queryParams: filtersToQueryParams(desired),
    queryParamsHandling: 'merge',
    preserveFragment: true,
    replaceUrl,
  });
}
```

**Điều này loại hai loại công việc dư:**

1. Nếu thao tác không đổi semantics, không tạo navigation history và không yêu cầu Router xử lý URL mới.
2. Ở chiều đọc URL, `distinctUntilChanged(sameFilters)` sẽ ngăn luồng HTTP xử lý lại một bộ lọc **có ý nghĩa giống hệt** chỉ vì object parse là reference mới.

Tuy vậy, so sánh semantic **không thay thế việc kiểm soát navigation đang chờ**. Nếu hai ý định đến quá nhanh trước khi URL thứ nhất được xác nhận, cả hai có thể cùng so với state cũ. Ở phần sau ta sẽ phân tích navigation race và cách xử lý khi có yêu cầu bảo toàn toàn bộ ý định.

### Có cần tự chuẩn hóa URL từ bên trong `queryParamMap.subscribe`?

Không phải mặc định. Khi URL chứa `?page=0`, `readFilters` đã diễn giải về trang 1; việc render đúng state không đòi hỏi phải lập tức navigate sang URL khác. Nếu canonical URL là yêu cầu SEO/analytics, **chỉ** thực hiện một normalization step có guard theo `UrlTree`/semantic, dùng `replaceUrl` và test rằng sau khi canonical hóa xong **không tiếp tục điều hướng**. Đừng tạo một effect vô điều kiện ghi ngược mọi bộ lọc vừa đọc.

## 8. Lỗi thường gặp: hai chiều auto-sync lặp vô tận

Hãy quan sát anti-pattern:

```ts
// Ví dụ sai ý tưởng, trong component:
this.route.queryParamMap.subscribe(params => {
  const q = params.get('q') ?? '';
  this.queryControl.setValue(q); // Mặc định emitEvent=true.
});

this.queryControl.valueChanges.subscribe(q => {
  void this.router.navigate([], {
    relativeTo: this.route,
    queryParams: { q },
    queryParamsHandling: 'merge',
  });
});
```

Sau khi Router phát query mới, `setValue` có thể lại phát form change, kéo theo `navigate`. Angular đôi khi bỏ qua điều hướng tới cùng URL theo mặc định, nhưng **không thể lấy cơ chế ignore như một hợp đồng thiết kế đồng bộ tốt**: hệ thống vẫn có tác dụng phụ dư, và cấu hình same-URL navigation/guards/redirect có thể thay đổi hành vi.

### Sửa đúng theo vai trò của từng phía

```ts
// URL -> Form: đồng bộ giá trị, không phát một sự kiện người dùng giả.
if (this.queryControl.value !== qFromUrl) {
  this.queryControl.setValue(qFromUrl, { emitEvent: false });
}

// Form -> Router: chỉ từ sự kiện người dùng thực sự,
// debounce và so sánh với applied URL trước khi navigate.
if (normalizedInput !== this.filters().q) {
  void this.navigateFilters(
    { ...this.filters(), q: normalizedInput, page: 1 },
    true,
  );
}
```

Đây là hai đoạn minh họa ở những callback khác nhau, không phải một hàm tự chứa; `qFromUrl` và `normalizedInput` được tạo bởi pipeline tương ứng.

**Điều quan trọng hơn `emitEvent:false` là phân quyền ownership:** phần đọc Router **không sở hữu quyết định ghi Router**. Chỉ một intent xác định từ UI/handler mới được phép viết URL. Khi có trạng thái bất đồng bộ như debounce, còn cần hủy các bản nháp đang chờ khi URL mới đến từ Back/Forward.

## 9. Adapter HTTP nhận bộ lọc đã xác nhận, không đọc DOM

Tầng HTTP không cần biết FormControl hay query string ban đầu có hình dạng gì. Nó nhận một `CatalogFilters` đã được parse và chuẩn hóa, rồi tạo request GET.

```ts
// catalog-api.ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { CatalogFilters } from './catalog-filters';

export interface CatalogProduct {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

export interface CatalogPage {
  readonly items: readonly CatalogProduct[];
  readonly total: number;
}

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(filters: CatalogFilters): Observable<CatalogPage> {
    let params = new HttpParams()
      .set('page', String(filters.page))
      .set('sort', filters.sort);

    if (filters.q) {
      params = params.set('q', filters.q);
    }
    if (filters.category !== 'all') {
      params = params.set('category', filters.category);
    }

    return this.http.get<CatalogPage>('/api/products', { params });
  }
}
```

Điều cần phân biệt:

- `HttpParams` bất biến: `set()` trả một instance mới, nên phải gán lại `params = params.set(...)`.
- API có thể quy định các key khác UI, nhưng mapping nên nằm tại adapter, không nằm trong template.
- `HttpClient.get()` trả Observable lạnh; khi component subscribe qua `toSignal`, request mới được thực thi.
- Backend vẫn phải validate page, sort, category và quyền truy cập. Query params do trình duyệt gửi lên là **đầu vào không đáng tin**, dù UI đã chuẩn hóa.
- Một response thành công có `items: []` là kết quả rỗng thực, **không phải loading**. Trạng thái HTTP phải được mô hình hóa riêng.

Nếu ứng dụng dùng NgRx, adapter này có thể được gọi từ Effect; nguồn thực thi GET đổi nhưng hợp đồng filter vẫn là một kiểu dữ liệu.

## 10. Component Angular đầy đủ: URL → Signal → ViewModel

Ví dụ dưới đây chọn phiên bản **ổn định và dễ kiểm thử nhất** của bài toán: người dùng sửa từ khóa trong input rồi bấm **Tìm** để commit vào URL. Không cần debounce trong implementation chính; phần 13 bổ sung biến thể tìm kiếm khi gõ.

Component dùng:

- `ActivatedRoute.queryParamMap` làm nguồn dữ liệu đã áp dụng.
- `readFilters` parse URL; `distinctUntilChanged(sameFilters)` bỏ state tương đương về nghĩa.
- `toSignal` để template đọc bộ lọc đồng bộ.
- `FormControl` làm **bản nháp**, được cập nhật từ URL bằng `emitEvent:false`.
- `router.navigate` **chỉ trong handler ý định** như submit, đổi category/sort/page.
- `switchMap` tải GET theo bộ lọc mới nhất, `catchError` trong inner và `startWith(loading)`.
- Một `ViewModel` union để template phân biệt kết quả với lỗi.

```ts
// catalog-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { toSignal, takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs';

import {
  cleanQuery,
  filtersToQueryParams,
  isCategory,
  isSortOrder,
  normalizeFilters,
  readFilters,
  sameFilters,
} from './catalog-filters';
import type {
  CatalogFilters,
  Category,
  SortOrder,
} from './catalog-filters';
import { CatalogApi } from './catalog-api';
import type { CatalogPage } from './catalog-api';

type CatalogVm =
  | { kind: 'loading'; filters: CatalogFilters }
  | { kind: 'ready'; filters: CatalogFilters; result: CatalogPage }
  | { kind: 'failed'; filters: CatalogFilters; message: string };

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Danh mục sản phẩm</h1>

    <form (submit)="onSubmit($event)">
      <label for="search">Từ khóa</label>
      <input
        id="search"
        type="search"
        [formControl]="queryDraft"
      />
      <button type="submit">Tìm</button>
    </form>

    <label for="category">Danh mục</label>
    <select
      id="category"
      [value]="filters().category"
      (change)="onCategoryChange($event)"
    >
      <option value="all">Tất cả</option>
      <option value="books">Sách</option>
      <option value="tech">Công nghệ</option>
    </select>

    <label for="sort">Sắp xếp</label>
    <select
      id="sort"
      [value]="filters().sort"
      (change)="onSortChange($event)"
    >
      <option value="relevance">Liên quan</option>
      <option value="price-asc">Giá tăng dần</option>
      <option value="price-desc">Giá giảm dần</option>
    </select>

    @if (navigationError()) {
      <p role="alert">{{ navigationError() }}</p>
    }

    @if (vm(); as state) {
      @switch (state.kind) {
        @case ('loading') {
          <p role="status">Đang tải trang {{ state.filters.page }}...</p>
        }
        @case ('failed') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('ready') {
          @if (state.result.items.length === 0) {
            <p>Không có kết quả phù hợp.</p>
          } @else {
            <ul>
              @for (item of state.result.items; track item.id) {
                <li>{{ item.name }} — {{ item.price }} đ</li>
              }
            </ul>
          }
          <p>Tổng số kết quả: {{ state.result.total }}</p>
        }
      }
    }

    <nav aria-label="Phân trang">
      <button
        type="button"
        id="previous"
        [disabled]="filters().page <= 1"
        (click)="onPageChange(filters().page - 1)"
      >Trước</button>
      <span>Trang {{ filters().page }}</span>
      <button
        type="button"
        id="next"
        (click)="onPageChange(filters().page + 1)"
      >Sau</button>
    </nav>
  `,
})
export class CatalogPageComponent {
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(CatalogApi);

  readonly navigationError = signal<string | null>(null);

  readonly filters$ = this.route.queryParamMap.pipe(
    map(readFilters),
    distinctUntilChanged(sameFilters),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  readonly filters = toSignal(this.filters$, {
    initialValue: readFilters(this.route.snapshot.queryParamMap),
  });

  // Dữ liệu người dùng đang gõ, chưa nhất thiết được commit vào URL.
  readonly queryDraft = new FormControl(this.filters().q, {
    nonNullable: true,
  });

  readonly vm = toSignal(
    this.filters$.pipe(
      switchMap(filters => this.api.search(filters).pipe(
        map((result): CatalogVm => ({
          kind: 'ready',
          filters,
          result,
        })),
        catchError(() =>
          of<CatalogVm>({
            kind: 'failed',
            filters,
            message: 'Không thể tải danh mục. Hãy thử lại sau.',
          }),
        ),
        startWith({ kind: 'loading', filters } as CatalogVm),
      )),
    ),
    {
      initialValue: {
        kind: 'loading',
        filters: this.filters(),
      } as CatalogVm,
    },
  );

  constructor() {
    // Mọi nguồn URL (deep link, Back, Forward, navigation trong app)
    // đều được phép cập nhật bản nháp, nhưng không tạo một form event mới.
    this.filters$.pipe(takeUntilDestroyed()).subscribe(filters => {
      if (this.queryDraft.value !== filters.q) {
        this.queryDraft.setValue(filters.q, { emitEvent: false });
      }
    });
  }

  private navigateFilters(
    next: CatalogFilters,
    replaceUrl: boolean,
  ): Promise<boolean> {
    const desired = normalizeFilters(next);
    this.navigationError.set(null); // Xóa lỗi cũ trước một intent mới.
    if (sameFilters(desired, this.filters())) {
      return Promise.resolve(false);
    }
    return this.router.navigate([], {
      relativeTo: this.route,
      queryParams: filtersToQueryParams(desired),
      queryParamsHandling: 'merge',
      preserveFragment: true,
      replaceUrl,
    });
  }

  // Các hàm public có Promise giúp router integration test await chính xác.
  applyQuery(): Promise<boolean> {
    const q = cleanQuery(this.queryDraft.value);
    if (this.queryDraft.value !== q) {
      this.queryDraft.setValue(q, { emitEvent: false });
    }
    return this.navigateFilters({ ...this.filters(), q, page: 1 }, true);
  }

  changeCategory(category: Category): Promise<boolean> {
    return this.navigateFilters({
      ...this.filters(),
      q: cleanQuery(this.queryDraft.value),
      category,
      page: 1,
    }, false);
  }

  changeSort(sort: SortOrder): Promise<boolean> {
    return this.navigateFilters({
      ...this.filters(),
      q: cleanQuery(this.queryDraft.value),
      sort,
      page: 1,
    }, false);
  }

  goToPage(page: number): Promise<boolean> {
    return this.navigateFilters({
      ...this.filters(),
      page,
    }, false);
  }

  private showNavigationError(): void {
    this.navigationError.set('Không thể cập nhật đường dẫn.');
  }

  onSubmit(event: Event): void {
    event.preventDefault();
    void this.applyQuery().catch(() => this.showNavigationError());
  }

  onCategoryChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    if (!isCategory(value)) return;
    void this.changeCategory(value).catch(() => this.showNavigationError());
  }

  onSortChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    if (!isSortOrder(value)) return;
    void this.changeSort(value).catch(() => this.showNavigationError());
  }

  onPageChange(page: number): void {
    void this.goToPage(page).catch(() => this.showNavigationError());
  }
}
```

### Vì sao cách này không tự tạo vòng lặp?

**Chiều Router → UI** chỉ parse/filter/render hoặc `queryDraft.setValue(..., {emitEvent:false})`. Không có `router.navigate` trong subscription `filters$`.

**Chiều UI → Router** chỉ nằm trong `applyQuery/changeCategory/changeSort/goToPage`; ở đó có `sameFilters` bảo vệ no-op. Một navigation thành công làm Router phát `queryParamMap` và VM tải lại; nó không tạo một ý định navigation mới từ form.

**`queryDraft` là bản nháp**, nên có thể khác `filters().q` trước khi người dùng bấm Tìm. Bản này cố ý không kích hoạt request khi người dùng chỉ gõ, tránh “kết quả A đang được hiển thị nhưng ô search đã có chữ B” bị hiểu nhầm là bug state. Nếu sản phẩm muốn tìm kiếm tức thời, cần hợp đồng rõ cho khoảng debounce; xem phần 13.

### Vì sao `catchError` ở trong `switchMap`?

Khi GET của bộ lọc A lỗi, UI phát một VM `failed(A)`. Nhưng Observable `filters$` vẫn đang sống. Nếu URL đổi sang B, `switchMap` vẫn có thể gửi GET B. Đặt `catchError` ngoài `switchMap` rồi trả `of(failed)` có thể làm cả luồng kết thúc sau lỗi A, khiến Back/Forward hoặc đổi filter không tải gì nữa.

### Vì sao `shareReplay` chỉ dùng trên `filters$`?

Trong component này `filters$` được quan sát bởi `toSignal(filters)`, `toSignal(vm)` và subscription đồng bộ form. `shareReplay({bufferSize:1,refCount:true})` giúp các consumer nhận giá trị mới nhất của nguồn đã chuẩn hóa mà không phải dựng lại phép parse cho mỗi lượt. Nguồn `queryParamMap` vốn cũng có tính chất cập nhật state; `shareReplay` **không phải** một cache HTTP toàn ứng dụng, không nên tự động áp dụng lên `api.search`.

### Trạng thái navigation thất bại

`router.navigate` trả `Promise<boolean>`: navigation có thể bị guard từ chối (khi đó Promise có thể resolve `false`) hoặc lỗi (có thể reject tùy cấu hình). Ví dụ hiển thị lỗi cho nhánh reject; nếu sản phẩm muốn báo lỗi cho **cả** navigation bị từ chối, xử lý thêm kết quả `false` và sự kiện `NavigationCancel`. **Không** coi một lời gọi `navigate` chưa hoàn tất là URL đã commit.

## 11. Cấu hình router và HTTP cho ví dụ

Component có thể được gắn vào một route và dùng Angular HTTP stack:

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter, Routes } from '@angular/router';
import { CatalogPageComponent } from './catalog-page.component';

const routes: Routes = [
  { path: 'products', component: CatalogPageComponent },
  { path: '', redirectTo: 'products', pathMatch: 'full' },
];

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient(),
  ],
};
```

Ví dụ giả định backend GET `/api/products` nhận `q`, `category`, `sort`, `page` và trả `{items,total}`. Nếu API của dự án dùng tên khác, chỉ sửa adapter `CatalogApi`, không sửa nhiều template.

### Điều gì xảy ra khi refresh trình duyệt?

Khi URL là `/products?q=rxjs&category=books`:

1. Angular Router kích hoạt `CatalogPageComponent`.
2. `ActivatedRoute.queryParamMap` chứa query hiện tại.
3. `readFilters` tạo state `q='rxjs'`, `category='books'`, các giá trị còn lại mặc định.
4. `filters$` kích hoạt VM loading và GET tương ứng.
5. FormControl nhận q từ URL mà không phát form change giả.
6. Khi API trả dữ liệu, VM chuyển thành ready; **không có lần navigation thứ hai chỉ để đồng bộ form**.

Đó là lợi ích chính của URL làm nguồn sự thật: màn hình có thể khôi phục từ deep link mà không cần giữ một bộ state cục bộ song song rồi cố đoán bên nào đúng.

## 12. Back/Forward và lịch sử: khi nào dùng `replaceUrl`?

Không phải mọi thao tác filter đều đáng thêm một entry trong browser history.

| Hành động | Gợi ý cho ví dụ | Lý do |
| --- | --- | --- |
| Gõ nhiều ký tự trong chế độ live-search | `replaceUrl: true` | Không tạo hàng chục entry cho từng phím. |
| Submit từ khóa bằng nút Tìm | `replaceUrl: true` trong ví dụ | Coi thay đổi từ khóa là bản cập nhật của trang danh mục đang mở; tùy sản phẩm có thể chọn push. |
| Đổi danh mục | `replaceUrl: false` | Back có thể trở lại danh mục trước đó. |
| Đổi sắp xếp | `replaceUrl: false` | Back có thể trở lại thứ tự trước đó. |
| Chuyển trang | `replaceUrl: false` | Back có thể về trang trước. |
| Chuẩn hóa URL sai dạng | Nếu thực hiện, thường `replaceUrl: true` | Không thêm một bước “URL sai” vào history. |
| Điều hướng tới màn hình khác | Theo nghiệp vụ điều hướng | Không giữ filter vô điều kiện cho route khác. |

`replaceUrl: true` **thay entry hiện tại**, không phải “bỏ qua URL” và không phải `skipLocationChange`. Người dùng vẫn thấy một URL có thể sao chép; chỉ cách history lưu các phiên bản thay đổi.

**Lưu ý UX:** nếu dùng replaceUrl cho mọi lần submit tìm kiếm, Back có thể đưa người dùng về màn hình trước danh mục chứ không phải query trước đó. Nếu sản phẩm cần Back đi qua mỗi lần tìm kiếm đã submit, đặt `replaceUrl:false` cho submit, chỉ dùng `replaceUrl:true` cho các lần debounce trong cùng một phiên nhập. Hợp đồng history phải là **quyết định sản phẩm được kiểm thử**, không phải mặc định bí mật trong helper.

### Vì sao Back không cần gọi `router.navigate` thêm một lần?

Back/Forward làm Router nhận URL được khôi phục, cập nhật `queryParamMap`. Component đọc bộ lọc đó rồi render/GET tương ứng. Nếu trong subscription lại `router.navigate` để “đồng bộ”, lịch sử có thể bị thêm entry mới và khiến người dùng cảm giác Back không hoạt động.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as Browser history
    participant R as Angular Router
    participant C as CatalogPage
    participant A as CatalogApi
    U->>H: Back
    H->>R: URL trước đó
    R->>C: queryParamMap mới
    C->>C: readFilters / cập nhật FormControl không emit
    C->>A: GET với filter của URL
    A-->>C: dữ liệu mới
    C-->>U: render kết quả đúng
    Note over C,R: Không có navigate phát sinh từ việc đọc URL
```

## 13. Tìm kiếm khi gõ: debounce phải tôn trọng nguồn URL

Nhiều sản phẩm không yêu cầu nút Tìm mà áp dụng filter sau khi người dùng ngừng gõ **300 ms**. Khi đó phải phân biệt:

- **Input event**: diễn ra ngay, bản nháp trong FormControl thay đổi.
- **Debounced intent**: chỉ sau 300 ms không có input mới, mới yêu cầu Router cập nhật URL.
- **Navigation được chấp nhận**: Router phát query mới; applied filters và HTTP pipeline bắt đầu theo URL.
- **Back/Forward trong lúc đang chờ debounce**: URL được khôi phục từ history phải có quyền hủy bản nháp chưa commit, nếu sản phẩm chọn chính sách URL làm nguồn sự thật.

Một biến thể cho constructor ở phần 10 (thay **toàn bộ** subscription đồng bộ form trong constructor bằng pipeline dưới đây):

```ts
import {
  debounceTime,
  map,
  switchMap,
  tap,
} from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { cleanQuery } from './catalog-filters';

// Trong constructor của CatalogPageComponent:
this.filters$.pipe(
  tap(filters => {
    if (this.queryDraft.value !== filters.q) {
      this.queryDraft.setValue(filters.q, { emitEvent: false });
    }
  }),
  // URL khác có ý nghĩa -> hủy debounce của phiên URL trước.
  switchMap(() => this.queryDraft.valueChanges.pipe(
    debounceTime(300),
    map(cleanQuery),
  )),
  takeUntilDestroyed(),
).subscribe(q => {
  if (q === this.filters().q) return; // Không navigate một giá trị tương đương.

  void this.navigateFilters(
    { ...this.filters(), q, page: 1 },
    true,
  ).catch(() => this.showNavigationError());
});
```

### Tại sao `switchMap` ở ngoài luồng input?

Khi Back/Forward làm `filters$` phát một bộ lọc mới, `switchMap` **unsubscribe phiên input cũ**, hủy một `debounceTime` còn chờ. Đồng thời `tap` đặt lại bản nháp từ URL bằng `emitEvent:false` nên không tự kích hoạt một thao tác tìm kiếm mới. Đây là cơ chế khác với `switchMap` dùng cho **GET HTTP** ở phần 10, dù cùng tên toán tử.

Tuy nhiên cần nhận diện một race tinh tế: **navigation do chính input tạo ra có thể hoàn tất sau khi người dùng đã gõ thêm ký tự mới**. Nếu mọi lần route emission đều ghi đè FormControl, một query cũ được xác nhận muộn có thể làm mất phần input người dùng vừa nhập tiếp. Mẫu debounce ở trên phù hợp khi navigation nhanh và chính sách cho phép URL thắng; với live-search có yêu cầu cao về giữ bản nháp, cần một lớp **pending intent** hoặc cơ chế điều phối navigation/confirmation.

### Thiết kế bổ sung cho live-search nhiều lượt

Khi sản phẩm cần không bao giờ mất ký tự đang gõ, hãy đưa ra một hợp đồng đầy đủ:

1. Giữ `draftQuery` riêng, do người dùng sở hữu khi đang editing.
2. Ghi nhận `requestedQuery`/`navigationId` cho lượt commit đang chờ.
3. Khi URL phát đúng query vừa được commit, ghi nhận confirmation nhưng **không ghi đè draft mới hơn**.
4. Khi Back/Forward, xử lý như một ý định **đổi nguồn từ bên ngoài**, hủy pending input cũ và cập nhật draft theo URL.
5. Khi guard từ chối navigation, hiển thị lỗi hoặc quay draft về URL đã commit theo hợp đồng sản phẩm.

Để phân biệt navigation tự tạo với popstate, Router có thông tin navigation (chẳng hạn `NavigationStart.navigationTrigger`, `Navigation.extras` hoặc navigation ID tùy phiên bản). Đừng chỉ dựa trên so sánh một chuỗi query nếu yêu cầu nghiệp vụ phải phân biệt nhiều lượt A → B → A có cùng giá trị.

**Gợi ý thực tế:** nếu UX không đòi URL thay đổi sau mỗi nhịp gõ, dùng **submit rõ ràng** như phần 10 thường đơn giản và ít race hơn. Debounce là một quyết định UX và đồng bộ bất đồng bộ, không phải bước bắt buộc của mọi màn hình filter.

## 14. Đồng bộ bộ lọc liên quan: đổi category/sort phải reset page

Giả sử URL hiện là:

```text
/products?q=signals&category=books&page=5&sort=relevance
```

Người dùng đổi category sang `tech`. Nếu code chỉ ghi `category=tech` mà **giữ page 5**, server có thể trả `items: []` vì danh mục mới chỉ có hai trang, khiến UI báo “Không có sản phẩm” dù trang 1 có dữ liệu.

Vì thế phương thức đổi category trong component luôn tạo **một bộ lọc mới** với `page: 1`. Tương tự, đổi từ khóa/sắp xếp có thể reset page theo hợp đồng của bài.

```ts
// Trong component đã có filters và navigateFilters:
changeCategory(category: Category): Promise<boolean> {
  return this.navigateFilters({
    ...this.filters(),
    q: cleanQuery(this.queryDraft.value),
    category,
    page: 1,
  }, false);
}
```

Trong code này, chúng ta còn commit luôn từ khóa đang nằm trong input khi người dùng đổi danh mục, để tránh một bản nháp chưa submit bị quên. Nếu sản phẩm yêu cầu query chỉ có hiệu lực sau khi bấm Tìm, có thể **không** dùng `queryDraft.value` tại đây mà giữ `this.filters().q`, sau đó đồng bộ lại form khi navigation hoàn thành. Cần chọn một chính sách nhất quán và viết test.

### Trang quá lớn so với tổng kết quả

Ví dụ người dùng mở deep link `?page=999` trong khi API hiện chỉ có ba trang. `readFilters` vẫn coi 999 là giá trị **đúng cú pháp**. Có ba cách có chủ đích:

1. **Báo không có dữ liệu ở trang yêu cầu** và cho người dùng về trang 1.
2. **Clamping tại handler chuyển trang** khi đã biết tổng trang.
3. **Chuẩn hóa một lần sau response ready**, chuyển tới trang cuối hoặc trang 1 bằng `replaceUrl:true` và kiểm tra URL đã đạt đích trước khi điều hướng.

Đừng đặt `router.navigate` trực tiếp trong `computed` tạo danh sách hoặc không có guard trong `effect` đọc `vm()`. Khi response trả về, effect có thể điều hướng, làm request mới, lại có response mới và lặp nếu cách tính trang cuối/điều kiện reset không ổn định. Ngoài ra, khi backend thay đổi tổng số kết quả, một auto-clamp không có ngữ nghĩa rõ có thể khiến URL của người dùng đổi bất ngờ.

Với hợp đồng “tổng số item” là `total` và kích thước trang `20`, giá trị cuối có thể tính:

```ts
function finalPage(total: number, pageSize = 20): number {
  return Math.max(1, Math.ceil(Math.max(0, total) / pageSize));
}
```

Nhưng **không dùng phép tính này khi chưa có response `ready`**: `total=0` giả trong lúc loading không phải bằng chứng thật sự danh sách rỗng.

## 15. Điều hướng đồng thời: khi hai ý định đến trước khi URL cập nhật

Một no-op guard đơn giản so `desired` với `this.filters()` (URL hiện hành). Nếu người dùng đổi category và sort **rất nhanh**, cả hai handler có thể chạy trước khi Router xác nhận navigation đầu:

```text
URL hiện hành: { category=all, sort=relevance, page=1 }
t0: chọn category=books -> navigate({ books, relevance })
t1: chọn sort=price-asc -> dựa vào URL cũ -> navigate({ all, price-asc })
t2: navigation sau thắng -> URL cuối mất category=books
```

Đây **không phải vòng lặp**, mà là **race làm thất lạc một ý định**. Cần phân biệt hai loại lỗi trước khi sửa.

### Hướng giải quyết A: tạo một bộ lọc đang yêu cầu, có owner rõ

Với UI cho phép nhiều thao tác rất nhanh, có thể giữ `pendingFilters` trong một controller cục bộ để áp dụng các patch theo **state dự định mới nhất**, thay vì mỗi handler tạo filter từ URL cũ:

```ts
import type { CatalogFilters } from './catalog-filters';

type FilterPatch = Partial<
  Pick<CatalogFilters, 'q' | 'category' | 'sort' | 'page'>
>;

// Mẫu ý tưởng trong một controller có các hàm normalizeFilters/navigateFilters:
private pending: CatalogFilters | null = null;

requestPatch(patch: FilterPatch): Promise<boolean> {
  const base = this.pending ?? this.filters();
  const next = normalizeFilters({
    ...base,
    ...patch,
  });
  this.pending = next;

  return this.navigateFilters(next, false).finally(() => {
    // Không xóa một intent mới hơn vì completion của request cũ.
    if (this.pending !== null && sameFilters(this.pending, next)) {
      this.pending = null;
    }
  });
}
```

**Cảnh báo quan trọng:** code trên là **mẫu ý tưởng**, chưa đủ là controller sản xuất hoàn chỉnh. `navigateFilters` ở phần 10 chỉ so với URL đã commit; nếu có redirects/guards hoặc nhiều navigation đồng thời, `finally` không cho biết navigation nào được chấp nhận, và chỉ dùng `sameFilters` có thể gặp trường hợp A → B → A. Cần lưu **request sequence/navigation ID**, reconcile với URL thành công và xử lý navigation cancel/error để bảo toàn intent mới nhất.

Không nên giải quyết race bằng cách biến mọi source (URL, FormControl, Store) thành WritableSignal tự ghi lẫn nhau. Điều đó biến lỗi mất intent thành lỗi vòng lặp khó xác định hơn.

### Hướng giải quyết B: điều phối một luồng intent

Nếu tính đúng thứ tự rất quan trọng, tổ chức filter changes thành **action stream**:

```ts
type FilterIntent =
  | { type: 'queryChanged'; q: string }
  | { type: 'categoryChanged'; category: Category }
  | { type: 'sortChanged'; sort: SortOrder }
  | { type: 'pageChanged'; page: number }
  | { type: 'urlRestored'; filters: CatalogFilters };

function reduceIntent(
  state: CatalogFilters,
  intent: FilterIntent,
): CatalogFilters {
  switch (intent.type) {
    case 'queryChanged':
      return normalizeFilters({ ...state, q: intent.q, page: 1 });
    case 'categoryChanged':
      return normalizeFilters({
        ...state,
        category: intent.category,
        page: 1,
      });
    case 'sortChanged':
      return normalizeFilters({ ...state, sort: intent.sort, page: 1 });
    case 'pageChanged':
      return normalizeFilters({ ...state, page: intent.page });
    case 'urlRestored':
      return normalizeFilters(intent.filters);
  }
}
```

Controller sử dụng một luồng action/`scan` hoặc một reducer Signal để **tính trạng thái dự định** rồi một nơi duy nhất gửi navigation. Mỗi navigation cần được đối chiếu với URL/route đã hoàn tất; phải quyết định điều kiện coalescing/cancel cho nhiều action. `urlRestored` có thể đặt lại state dự định khi người dùng Back; **không** được phát ngược thành một navigation mới. 

Khi requirement chỉ là dropdown và nút tìm kiếm rời rạc, không nhất thiết phải xây controller này. Nhưng hãy **ghi nhận giới hạn** của giải pháp đơn giản trước khi mở rộng thành giao diện cập nhật URL liên tục nhiều lần mỗi giây.

## 16. URL → HTTP: hủy GET cũ, không dùng response của filter A cho B

Trong component chính:

```ts
readonly vm = toSignal(
  this.filters$.pipe(
    switchMap(filters =>
      this.api.search(filters).pipe(
        map((result): CatalogVm => ({
          kind: 'ready',
          filters,
          result,
        })),
        catchError(() =>
          of<CatalogVm>({
            kind: 'failed',
            filters,
            message: 'Không thể tải danh mục. Hãy thử lại sau.',
          }),
        ),
        startWith({ kind: 'loading', filters } as CatalogVm),
      ),
    ),
  ),
  { initialValue: { kind: 'loading', filters: this.filters() } as CatalogVm },
);
```

Đây là đoạn rút gọn từ component ở phần 10. Nó xử lý ba lớp trách nhiệm:

1. **URL thay đổi:** `filters$` phát `CatalogFilters` mới.
2. **GET mới nhất thắng:** `switchMap` unsubscribe Observable HTTP cũ và subscribe GET mới.
3. **UI state:** mỗi GET bắt đầu ở `loading(filters)`, kết thúc ở `ready` hoặc `failed` **của cùng filters**.

Khi Browser Back đưa người dùng từ `?q=B` về `?q=A`, một GET A mới sẽ được tạo; response của GET B cũ **không được phát vào subscriber hiện tại** sau khi đã unsubscribe. Angular HttpClient thường hủy request transport còn pending khi unsubscribe, nhưng server có thể đã nhận và xử lý nó.

### Điều không nên viết

```ts
// Sai ý tưởng: tự tạo nhiều subscription mà không hủy request cũ.
this.filters$.subscribe(filters => {
  this.api.search(filters).subscribe(result => {
    this.products.set(result.items);
  });
});
```

Với mã trên, request A và B tồn tại đồng thời. Nếu A trả muộn hơn B, `products` bị ghi đè bằng dữ liệu lỗi thời. Nó còn tạo nested subscriptions cần cleanup ở **cả hai tầng**. Dùng `switchMap` và một consumer (`toSignal`/`async` pipe) thường rõ ràng hơn.

### Thời điểm hủy: chỉ khi filter mới thực sự phát

Nếu trước `switchMap` có `debounceTime` hoặc nguồn filter được đưa qua `toObservable(signal)`, việc hủy A diễn ra khi **B tới pipeline**, không phải ngay lúc người dùng gõ. UI cần gắn `filters` với kết quả, và nếu muốn hiển thị trạng thái “đang chỉnh từ khóa” ngay khi gõ, dùng **state bản nháp** thay vì coi dữ liệu cũ là kết quả của query đang nhập.

### Hủy ở client không khẳng định server rollback

GET thường chỉ là đọc, nên bỏ kết quả cũ đủ cho giao diện. Nhưng không áp dụng máy móc `switchMap` để hủy thao tác tạo đơn, thanh toán hoặc cập nhật có side effect. `unsubscribe` không bảo đảm backend đã ngừng xử lý. Với mutation cần idempotency key/operation ID, trạng thái xác nhận và các toán tử concurrency phù hợp như `concatMap`/`exhaustMap` theo nghiệp vụ.

## 17. `Router.events` dùng ở đâu, và vì sao không nên dùng nó để tự sync filter?

`ActivatedRoute.queryParamMap` là đủ để quản lý filter. `Router.events` hữu ích khi cần quan sát **vòng đời navigation**, ví dụ hiển thị spinner điều hướng ở cấp app, phân tích số navigation đã hoàn tất hay xử lý navigation bị guard chặn.

```ts
import { Component, inject, signal } from '@angular/core';
import {
  NavigationCancel,
  NavigationEnd,
  NavigationError,
  Router,
} from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-router-status',
  standalone: true,
  template: `<p>{{ lastNavigation() }}</p>`,
})
export class RouterStatusComponent {
  private readonly router = inject(Router);
  readonly lastNavigation = signal('Chưa có điều hướng');

  constructor() {
    this.router.events.pipe(takeUntilDestroyed()).subscribe(event => {
      if (event instanceof NavigationEnd) {
        this.lastNavigation.set('Điều hướng hoàn tất');
      } else if (event instanceof NavigationCancel) {
        this.lastNavigation.set('Điều hướng bị hủy/từ chối');
      } else if (event instanceof NavigationError) {
        this.lastNavigation.set('Điều hướng bị lỗi');
      }
    });
  }
}
```

Đoạn này chỉ cập nhật **thông tin navigation**, không ghi URL từ một sự kiện của URL. Nếu cần ghi analytics, chỉ ghi sau sự kiện phù hợp như `NavigationEnd`; không tự coi `NavigationStart` là “người dùng đã tới trang mới thành công”.

### Các sự kiện không đồng nghĩa nhau

| Sự kiện | Điều nó nói | Không được suy ra |
| --- | --- | --- |
| `NavigationStart` | Router bắt đầu một navigation. | Trang đã đến đích hoặc dữ liệu đã được tải. |
| `NavigationEnd` | Navigation được hoàn tất thành công. | HTTP GET riêng trong component đã tải xong. |
| `NavigationCancel` | Navigation bị cancel, ví dụ guard chặn hoặc navigation mới thay thế. | Mọi công việc server đã bị hủy. |
| `NavigationError` | Navigation gặp lỗi. | Mọi lỗi HTTP trong component cũng là navigation error. |
| `NavigationSkipped` | Một navigation được bỏ qua theo chiến lược Router. | Có một bộ lọc mới cần tự ghi lại lần nữa. |

Theo mặc định, Router có thể bỏ qua navigation tới cùng URL; cấu hình `onSameUrlNavigation` có thể làm Router xử lý lại. **Dù cấu hình là gì, no-op guard ở tầng intent vẫn có ích** để không phát hành navigation thừa.

### Xử lý false/rejected navigation

Nếu một guard từ chối thay bộ lọc, URL có thể ở state cũ. Không nên cập nhật `appliedFilters` lạc quan bằng một WritableSignal riêng rồi giả vờ navigation đã thành công. Với mẫu URL source-of-truth, `filters()` chỉ đổi khi Router xác nhận state mới; trong khi ấy UI có thể hiển thị `navigationPending` hoặc thông báo lý do bị từ chối.

Trong chế độ live-search, navigation bị cancel còn có thể khiến draft không khớp URL; cách khôi phục phải là **quy tắc UX được xác định**, không tự động tạo một navigation mới không giới hạn.

## 18. Kết hợp NgRx/Store: đừng để Store và URL cùng viết ngược nhau

Ứng dụng lớn có thể đã dùng NgRx. Khi đó thường có ba lớp:

- **Router:** sở hữu bộ lọc có thể chia sẻ trong query string.
- **NgRx Store:** sở hữu dữ liệu nghiệp vụ chung, cache, quyền và các action tải dữ liệu.
- **Component local state:** sở hữu ô tìm kiếm đang gõ, panel mở/đóng, spinner nhập liệu.

Một flow có kiểm soát:

```text
UI filterChanged(intent)
        |
        v
Router.navigate(...)        Back / Forward / external link
        |                         |
        +-----------+-------------+
                    |
                    v
         ActivatedRoute.queryParamMap
                    |
                    v
           routeFiltersChanged(action)
                    |
                    v
       NgRx Effect (switchMap GET)
                    |
                    v
       loadSucceeded / loadFailed
                    |
                    v
          Selectors -> Component
```

**Cảnh báo:** không tạo thêm một effect NgRx “mỗi khi routeFiltersChanged thì gọi navigate để khôi phục URL”, trong khi Router vừa là nguồn của action đó. Nếu Store cần làm canonicalization hoặc redirect, thiết kế một **action khác** với guard và ownership riêng; đừng đối xứng hóa hai flow vô điều kiện.

### Ngữ nghĩa trigger trong store

Nếu URL đổi từ query A sang B, Effect có thể chọn `switchMap` cho GET mới nhất thắng. Nếu người dùng bấm “Làm mới” khi URL giữ nguyên, đó là **action riêng** (ví dụ `catalogRefreshRequested`) không nên bị lọc bởi `distinctUntilChanged(sameFilters)`.

Ngược lại, một action cập nhật địa chỉ URL không nhất thiết có nghĩa API mới đã bắt đầu nếu guard hủy navigation. Router state đã xác nhận vẫn là điểm nối giữa điều hướng và dữ liệu.

### Tránh hai nguồn state bằng cách nào?

Nếu Store giữ bản sao `filters` từ URL, nó là **read model/derived cache** để selectors dễ truy cập, không phải một nguồn thứ hai được tự do ghi lại URL. Dữ liệu được dispatch khi route đã thay đổi; các intent từ UI vẫn đi qua một controller quyết định navigation.

## 19. Unit test cho parse, normalize, serialize và no-op

Phần lớn logic cần được kiểm thử đầu tiên là những **hàm thuần**. Không cần khởi động Router, DOM, HttpClient hoặc đồng hồ thời gian cho quy tắc xử lý dữ liệu.

```ts
// catalog-filters.spec.ts
import { convertToParamMap } from '@angular/router';
import {
  DEFAULT_FILTERS,
  filtersToQueryParams,
  normalizeFilters,
  readFilters,
  sameFilters,
} from './catalog-filters';

describe('catalog filters', () => {
  it('dùng mặc định khi URL không có query params', () => {
    expect(readFilters(convertToParamMap({})))
      .toEqual(DEFAULT_FILTERS);
  });

  it('parse URL hợp lệ thành giá trị có kiểu', () => {
    const filters = readFilters(convertToParamMap({
      q: '  RxJS ',
      category: 'books',
      sort: 'price-asc',
      page: '2',
    }));

    expect(filters).toEqual({
      q: 'RxJS',
      category: 'books',
      sort: 'price-asc',
      page: 2,
    });
  });

  it('bỏ giá trị không hợp lệ, không dùng NaN làm page', () => {
    for (const page of ['0', '-1', '2.5', '1e3', '02', '9999', 'NaN']) {
      const f = readFilters(convertToParamMap({
        q: 'angular',
        category: 'unknown',
        sort: 'invalid',
        page,
      }));

      expect(f.page).withContext('page=' + page).toBe(1);
      expect(f.category).toBe('all');
      expect(f.sort).toBe('relevance');
    }
  });

  it('so sánh theo ý nghĩa, không theo object reference', () => {
    const a = readFilters(convertToParamMap({
      q: 'rxjs',
      page: '1',
    }));
    const b = readFilters(convertToParamMap({
      q: ' rxjs ',
      page: '0',
    }));

    expect(a).not.toBe(b);
    expect(sameFilters(a, b)).toBeTrue();
  });

  it('serialize key mặc định thành null để lược khỏi URL', () => {
    expect(filtersToQueryParams(DEFAULT_FILTERS)).toEqual({
      q: null,
      category: null,
      sort: null,
      page: null,
    });

    expect(filtersToQueryParams({
      q: 'angular',
      category: 'books',
      sort: 'price-desc',
      page: 3,
    })).toEqual({
      q: 'angular',
      category: 'books',
      sort: 'price-desc',
      page: 3,
    });
  });

  it('normalize trước khi commit intent không hợp lệ', () => {
    expect(normalizeFilters({
      q: '  signals  ',
      category: 'tech',
      sort: 'relevance',
      page: 2_000,
    })).toEqual({
      q: 'signals',
      category: 'tech',
      sort: 'relevance',
      page: 999,
    });
  });
});
```

**Những test này chưa chứng minh Angular Router thực sự xóa param khi nhận `null`**, cũng chưa chứng minh Back cập nhật input. Chúng chỉ chứng minh contract của **mô hình filter**. Phần Router integration test phải kiểm chứng phần còn lại.

### Trường hợp duplicate param

`ParamMap.get('q')` lấy **một giá trị**, trong khi `ParamMap.getAll('q')` cho nhiều giá trị. Nếu server diễn giải `?q=a&q=b` khác client, cần quy định nhất quán: lấy một giá trị duy nhất, từ chối URL, hoặc hỗ trợ mảng filter. Không để backend lấy tất cả trong khi UI hiển thị một giá trị và tưởng hai bên giống nhau.

### Kiểm thử thuộc tính round-trip

Với một bộ lọc `f` đã chuẩn hóa:

```text
readFilters(convertToParamMap(serializeWithoutNulls(f))) ≡ f
```

Tức là giá trị được serialize rồi parse phải **tương đương về nghĩa**, trừ những giá trị mặc định cố ý lược bỏ. Trong test có thể sinh các tổ hợp category/sort/page bằng vòng lặp xác định; nếu dùng property-based fuzzing, giữ seed để tái hiện lỗi.

## 20. RouterTestingHarness: URL bên ngoài phải cập nhật UI nhưng không gọi navigate ngược

Angular cung cấp `RouterTestingHarness` để kiểm thử component được Router kích hoạt trong một môi trường gần với navigation thực. Ta dùng một fake `CatalogApi` trả dữ liệu đồng bộ qua `of(...)` để test tập trung vào **URL và state**, không bị phụ thuộc HTTP.

```ts
// catalog-page.router.spec.ts
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { of } from 'rxjs';
import { CatalogApi } from './catalog-api';
import { CatalogPageComponent } from './catalog-page.component';

describe('CatalogPageComponent router state', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'products', component: CatalogPageComponent },
        ]),
        {
          provide: CatalogApi,
          useValue: {
            search: () => of({ items: [], total: 0 }),
          },
        },
      ],
    });
  });

  it('deep link và URL mới cập nhật filters/form, không navigate ngược', async () => {
    const harness = await RouterTestingHarness.create();
    const component = await harness.navigateByUrl(
      '/products?q=rxjs&category=books&page=2&ref=email',
      CatalogPageComponent,
    );

    expect(component.filters()).toEqual({
      q: 'rxjs',
      category: 'books',
      sort: 'relevance',
      page: 2,
    });
    expect(component.queryDraft.value).toBe('rxjs');

    const router = TestBed.inject(Router);
    const navigateSpy = spyOn(router, 'navigate').and.callThrough();

    // Mô phỏng URL đổi từ nguồn khác: bookmark / lịch sử / link.
    // Harness dùng navigateByUrl, không phát một UI intent "navigate".
    await harness.navigateByUrl(
      '/products?q=angular&category=tech&page=1&ref=email',
      CatalogPageComponent,
    );

    expect(component.filters()).toEqual({
      q: 'angular',
      category: 'tech',
      sort: 'relevance',
      page: 1,
    });
    expect(component.queryDraft.value).toBe('angular');
    expect(navigateSpy).not.toHaveBeenCalled();
  });

  it('không navigate khi state tương đương, giữ ref khi đổi sort', async () => {
    const harness = await RouterTestingHarness.create();
    const component = await harness.navigateByUrl(
      '/products?q=rxjs&category=books&page=2&ref=email',
      CatalogPageComponent,
    );

    const router = TestBed.inject(Router);
    const navigateSpy = spyOn(router, 'navigate').and.callThrough();

    // No-op: cùng category đã áp dụng -> không điều hướng.
    const resetToFirstPage = await component.changeCategory('books');
    // Handler theo hợp đồng luôn reset page khi category được chọn lại;
    // vì page trước đang là 2, đây là navigation thật về trang 1.
    expect(resetToFirstPage).toBeTrue();
    expect(component.filters().page).toBe(1);

    const callsAfterReset = navigateSpy.calls.count();
    const repeated = await component.changeCategory('books');
    expect(repeated).toBeFalse();
    expect(navigateSpy.calls.count()).toBe(callsAfterReset);

    await component.changeSort('price-asc');
    const params = router.parseUrl(router.url).queryParams;
    expect(params['q']).toBe('rxjs');
    expect(params['category']).toBe('books');
    expect(params['sort']).toBe('price-asc');
    expect(params['page']).toBeUndefined(); // Mặc định bị lược bỏ.
    expect(params['ref']).toBe('email');     // Key ngoài component được giữ.
  });
});
```

**Điểm dễ nhầm trong test thứ hai:** `changeCategory('books')` không phải no-op hoàn toàn khi URL đang ở **trang 2**; theo hợp đồng, chọn lại danh mục vẫn reset về trang 1. Chính vì thế test đầu tiên của bước này kỳ vọng có navigation, rồi **lặp lại lần thứ hai** mới đúng là no-op. Việc viết expected theo **transition nghiệp vụ** thay vì tên method là một lợi thế của test theo chuỗi.

### Test này có kiểm tra nút Back thực không?

Nó kiểm tra rằng **URL thay đổi từ bên ngoài handler** được Router truyền tới component mà không có feedback navigation. Để kiểm thử browser Back/Forward đúng nghĩa, thêm test E2E hoặc integration test với `Location.back()/forward()` và flush router stabilization theo môi trường. Không đánh đồng `harness.navigateByUrl(...)` với một event `popstate` thật; nó là mô phỏng một URL mới rất hữu ích nhưng không bao phủ toàn bộ cơ chế history của trình duyệt.

## 21. HttpTestingController: GET A bị hủy khi URL chuyển sang B

Khi route thay đổi, component `vm` dùng `switchMap`. Tầng integration test nên chứng minh **HTTP request đang chờ** được unsubscribe/cancel, không chỉ thấy `vm.kind === 'loading'`.

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { CatalogPageComponent } from './catalog-page.component';

describe('URL-driven HTTP loading', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'products', component: CatalogPageComponent },
        ]),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('GET A bị unsubscribe khi Router nhận filter B', async () => {
    const harness = await RouterTestingHarness.create();
    const component = await harness.navigateByUrl(
      '/products?q=A',
      CatalogPageComponent,
    );
    const backend = TestBed.inject(HttpTestingController);

    const requestA = backend.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('q') === 'A',
    );
    expect(component.vm().kind).toBe('loading');

    await harness.navigateByUrl(
      '/products?q=B',
      CatalogPageComponent,
    );

    expect(requestA.cancelled).toBeTrue();
    const requestB = backend.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('q') === 'B',
    );
    expect(component.vm().kind).toBe('loading');

    requestB.flush({
      items: [{ id: 'P02', name: 'Sách Angular', price: 200_000 }],
      total: 1,
    });
    harness.detectChanges();

    const state = component.vm();
    expect(state.kind).toBe('ready');
    if (state.kind === 'ready') {
      expect(state.filters.q).toBe('B');
      expect(state.result.items.map(item => item.id)).toEqual(['P02']);
    }

    backend.verify({ ignoreCancelled: true });
  });

  it('sau lỗi query A, Router vẫn tải được query B', async () => {
    const harness = await RouterTestingHarness.create();
    const component = await harness.navigateByUrl(
      '/products?q=A',
      CatalogPageComponent,
    );
    const backend = TestBed.inject(HttpTestingController);

    backend.expectOne(req =>
      req.url === '/api/products' && req.params.get('q') === 'A',
    ).flush('service unavailable', {
      status: 503,
      statusText: 'Service Unavailable',
    });
    expect(component.vm().kind).toBe('failed');

    await harness.navigateByUrl(
      '/products?q=B',
      CatalogPageComponent,
    );
    backend.expectOne(req =>
      req.url === '/api/products' && req.params.get('q') === 'B',
    ).flush({ items: [], total: 0 });

    expect(component.vm().kind).toBe('ready');
    backend.verify();
  });
});
```

**Giới hạn của test HTTP:** `TestRequest.cancelled` chứng minh việc dừng client-side request trong backend kiểm thử của Angular. Không khẳng định server đã nhận/hủy request ngoài đời. Đây là GET, nên kết quả mới nhất thắng đủ cho UI; với mutation có side effect cần hợp đồng riêng.

### Trường hợp URL đổi nhưng filter có cùng ý nghĩa

Thử từ `/products?q=rxjs&page=1` sang `/products?q=%20rxjs%20&page=0`. Cả hai được `readFilters` hiểu là `{q:'rxjs', page:1}`. `distinctUntilChanged(sameFilters)` làm pipeline **không tải GET lần hai**; bản nháp cũng không bị phát thành một navigation mới.

Đây là một bài test bổ sung rất có ích:

1. Điều hướng URL thứ nhất; flush GET và lưu số request.
2. Điều hướng URL thứ hai; kiểm tra `backend.expectNone(...)` đối với GET mới.
3. Xác nhận `component.filters()` giữ cùng semantic state và không gọi `router.navigate` từ subscription đọc URL.

Không cố canonical hóa URL thứ hai chỉ để tạo request mới; việc chuẩn hóa địa chỉ nếu cần phải được kiểm soát riêng.

## 22. Test debounce bằng thời gian ảo, không dùng `setTimeout` thật

Với live-search từ phần 13, phần quan trọng là **khi nào ý định tìm kiếm đủ yên để được commit**. `TestScheduler` cho phép mô tả thời gian ảo độc lập với máy CI:

```ts
import { debounceTime } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('debounce query intent', () => {
  it('chỉ phát giá trị cuối cùng trong mỗi đợt nhập', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, expectObservable }) => {
      const input$ = hot('-a-b----c----|', {
        a: 'r',
        b: 'rx',
        c: 'rxjs',
      });

      const commit$ = input$.pipe(debounceTime(3, scheduler));

      expectObservable(commit$).toBe('------b----c-|', {
        b: 'rx',
        c: 'rxjs',
      });
    });
  });
});
```

Với lịch ảo ở đây, `r` tại frame 1 bị `rx` tại frame 3 thay thế; `rx` phát frame 6 sau 3 frame im lặng; `rxjs` tại frame 8 phát frame 11. Không có `sleep(300)` thật. Test này **chưa kiểm tra Router**, nên phải bổ sung integration test cho `emitEvent:false` và no-op guard nếu ứng dụng bật live-search.

### Case bổ sung: Back khi debounce đang chờ

Giả lập:

```text
T=0     URL q=A, input=A
T=10    người dùng bắt đầu gõ B; debounce chưa phát
T=100   Browser Back đổi URL sang q=C
T=100   URL->Form cập nhật C, emitEvent:false
T=310   debounce cũ của B KHÔNG được gọi navigate
```

Trong biến thể `filters$.pipe(switchMap(() => input.valueChanges.pipe(debounceTime(...))))`, khi URL C phát, outer `switchMap` unsubscribe phiên debounce cũ. Test cần kiểm tra **không có một navigation tới B ở T=310**. Nếu chỉ kiểm tra input cuối là C, bug navigation phát muộn vẫn có thể bị bỏ sót.

Đừng ghép nhiều bộ fake timer không có chung scheduler. Khi integration test dùng `fakeAsync/tick` trong môi trường Zone.js, đồng hồ đó điều khiển timer đang được Zone theo dõi; `TestScheduler` chỉ điều khiển pipeline được cấu hình trong phạm vi marble test.

## 23. Khi cần URL canonical: chuẩn hóa có guard, không “effect navigate vô tận”

Đôi khi SEO, chia sẻ liên kết hoặc analytics yêu cầu URL có một hình thức duy nhất:

```text
/products?page=1&sort=relevance&q=%20rxjs%20
```

được thay bằng:

```text
/products?q=rxjs
```

**Không** thực hiện bằng một effect vô điều kiện:

```ts
// Anti-pattern: mỗi lần filters đổi đều ra lệnh navigate.
effect(() => {
  const f = filters();
  void router.navigate([], {
    relativeTo: route,
    queryParams: filtersToQueryParams(f),
    queryParamsHandling: 'merge',
  });
});
```

Đoạn trên thiếu kiểm tra raw URL đã canonical chưa, nên có thể lặp thao tác, thêm history, kích hoạt guard hoặc navigation bị skip không cần thiết. Lặp vô hạn có xảy ra hay không tùy cấu hình Router và cách dependency được đọc, nhưng ngay cả khi không lặp thì thiết kế vẫn có **hai chiều ghi không có owner rõ ràng**.

### Canonicalization là một thao tác riêng

Một quy trình hợp lệ cần:

1. Chỉ xử lý URL ở màn hình đúng ngữ cảnh (ví dụ route sản phẩm).
2. Parse và chuẩn hóa thành `CatalogFilters`.
3. Tạo **URL đích** bằng `router.createUrlTree` hoặc một hàm serialization trung lập.
4. So sánh `router.serializeUrl(currentTree)` với `router.serializeUrl(desiredTree)`, **chỉ điều hướng khi thật sự khác**.
5. Dùng `replaceUrl:true` để không thêm entry canonical hóa vào history.
6. Nếu navigation bị hủy, không lập tức lặp vô hạn; ghi nhận lỗi/trạng thái cần xử lý.

Một ví dụ minh họa hàm được gọi **tại ranh giới canonicalization có kiểm soát**, không phải effect chạy mọi lần render:

```ts
import { ActivatedRoute, Router } from '@angular/router';
import {
  filtersToQueryParams,
  readFilters,
} from './catalog-filters';

async function canonicalizeCurrentProductsUrl(
  router: Router,
  route: ActivatedRoute,
): Promise<boolean> {
  const filters = readFilters(route.snapshot.queryParamMap);

  const desired = router.createUrlTree([], {
    relativeTo: route,
    queryParams: filtersToQueryParams(filters),
    queryParamsHandling: 'replace', // Canonical URL chỉ gồm key được phép.
    preserveFragment: true,
  });

  const current = router.parseUrl(router.url);
  if (router.serializeUrl(current) === router.serializeUrl(desired)) {
    return false;
  }
  return router.navigateByUrl(desired, { replaceUrl: true });
}
```

**Cẩn trọng:** `queryParamsHandling:'replace'` loại bỏ mọi query key không được nêu. Trong màn hình có param cần giữ như `ref`, tenant scope hay tracking cho phép, hãy **xác định allow-list** của các key ấy trước khi canonicalize. Cũng cần xử lý dấu `#fragment` và encoding theo hợp đồng. `replace` trong `createUrlTree` không giống việc “thay route path”: nó mô tả xử lý query params khi tạo UrlTree.

Không thực hiện canonicalization nếu route hiện đang được guard redirect hoặc dữ liệu ban đầu chưa đủ để biết target hợp lệ. Nếu chiến lược SSR/hydration tạo URL canonical ngay ở server, client nên tôn trọng cùng quy tắc để không xảy ra lệch đường dẫn lúc hydrate.

## 24. SSR, hydration và URL có dữ liệu nhạy cảm

### Đọc filter trên server và client phải nhất quán

Nếu ứng dụng dùng Angular SSR, deep link có thể được render trước trên server. Client hydrate lại trang ấy; nếu server và client dùng **hai chính sách parse khác nhau**, UI có thể đổi nội dung sau hydration hoặc khởi động request dư.

Giải pháp:

- Dùng cùng hàm parse thuần từ `ParamMap` hoặc cùng hợp đồng serialization cho cả server và client.
- Đừng trực tiếp truy cập `window.location.search` trong constructor của component chỉ để đọc filter; Angular Router đã có `ActivatedRoute` có thể hoạt động trong nhiều môi trường.
- Không dùng thời điểm tải trước khi Route params được xác định để tạo `ready([])` giả.
- Nếu có prefetch/transfer cache, phân biệt dữ liệu đã được server xác nhận với dữ liệu chưa tải; kiểm tra khóa cache gồm những filter ảnh hưởng kết quả.

### URL không phải chỗ lưu bí mật

Query string có thể xuất hiện trong:

- Lịch sử trình duyệt, bookmark và ảnh chụp màn hình.
- Access logs, analytics, monitoring và liên kết được chia sẻ.
- Header `Referer` khi trang tải tài nguyên hoặc điều hướng sang nguồn khác, tùy chính sách referrer.
- Cache/CDN và các công cụ hỗ trợ kỹ thuật.

Không đặt access token, refresh token, mật khẩu, email nhạy cảm hoặc thông tin cá nhân vào filter URL. Một từ khóa tìm kiếm cũng có thể chứa dữ liệu nhạy cảm, nên sản phẩm cần có thông báo/giới hạn lưu trữ và chính sách log phù hợp.

### Filter trên URL không phải chứng thực quyền

`?category=internal` hoặc `?tenantId=42` chỉ là dữ liệu do client cung cấp. Backend phải áp dụng xác thực/phân quyền trên request GET; không tin rằng chỉ vì component không có option `internal` thì người dùng không thể tự sửa URL.

## 25. Những lỗi triển khai thường gặp

### Lỗi 1: Đọc `snapshot.queryParamMap` đúng một lần

Deep link ban đầu hiển thị đúng nhưng khi Back/Forward hoặc chỉ query string thay đổi, component vẫn giữ bộ lọc cũ. Dùng `route.queryParamMap` và áp dụng state theo emission.

### Lỗi 2: URL đổi → `setValue` mặc định → `valueChanges` → navigate

Đây là vòng phản hồi cơ bản. Đồng bộ URL về form bằng `setValue(..., {emitEvent:false})`; chỉ phát navigation từ intent người dùng, và có guard semantic no-op.

### Lỗi 3: Dùng `effect` trên `filters` để luôn ghi URL

`filters` đã được đọc **từ URL**. Ghi ngược vô điều kiện tạo hai chủ sở hữu. Nếu cần canonicalization, làm như một thao tác riêng có so sánh đích và `replaceUrl`.

### Lỗi 4: So object bằng reference

Mỗi lần parse có thể trả object mới dù filter cùng nghĩa. Dùng `sameFilters` và `distinctUntilChanged(sameFilters)`, không chỉ `a === b`.

### Lỗi 5: Không reset page khi đổi filter

Đổi category từ `tech` sang `books` nhưng giữ page 5 dễ tạo trang rỗng giả. Reset trang 1 theo policy khi query/category/sort thay đổi và test cả chuỗi.

### Lỗi 6: Coi `page=0`/`page=NaN`/`category=bad` là dữ liệu tin cậy

Query string là input từ bên ngoài. Parse, giới hạn, allow-list; server validate độc lập. Không gửi `NaN` vào adapter và đừng để sort bất kỳ chảy vào SQL order expression ở backend.

### Lỗi 7: Dùng `queryParamsHandling:'preserve'` để cập nhật filter

`preserve` giữ query cũ và bỏ qua bộ params mới. Nếu muốn thay filter nhưng giữ key khác, dùng `merge`; nếu muốn chỉ giữ allow-list, dùng `replace`.

### Lỗi 8: Chỉ đổi queryParams nhưng quên `null` để xóa key cũ

Khi quay về mặc định `page=1` hoặc `category=all`, nếu không xóa key cũ theo chủ đích, URL có thể tiếp tục chứa `page=9` hoặc `category=tech` và state bị diễn giải sai.

### Lỗi 9: Dùng `skipLocationChange` khi muốn chia sẻ URL

Nó không tạo đường dẫn hiển thị như mong muốn. `replaceUrl` thay entry history, còn URL vẫn được cập nhật; chọn đúng theo mục tiêu UX.

### Lỗi 10: Dùng `replaceUrl:false` cho mỗi ký tự

History có thể chứa hàng chục bộ lọc trung gian. Với live-search, debounce và `replaceUrl:true` thường hợp lý hơn; với submit rõ ràng, quyền quyết định history cần dựa trên yêu cầu.

### Lỗi 11: Dùng `router.events` thay cho `queryParamMap` ở mọi nơi

Không cần đọc lại snapshot sau mỗi `NavigationEnd` chỉ để biết query hiện hành. Dùng nguồn chuyên dụng `queryParamMap`; dùng event router khi thực sự cần biết navigation started/canceled/ended.

### Lỗi 12: Subscribe GET lồng nhau trong route subscription

Nếu không hủy đúng inner cũ, response A đến muộn có thể ghi đè B. Dùng `switchMap`/`async`/`toSignal` với owner rõ ràng.

### Lỗi 13: Bắt lỗi ngoài `switchMap` làm chết luồng route

Một request lỗi có thể khiến toàn bộ stream bộ lọc hoàn tất, sau đó Back/Forward không kích hoạt GET. Bắt lỗi bên trong inner và chuyển thành VM failure.

### Lỗi 14: Dùng `startWith([])` và nói “không có kết quả”

Một mảng rỗng phát trước response không phải kết quả GET thành công. Dùng state `loading` có kiểu, chỉ hiển thị “không có kết quả” khi `ready({items: []})`.

### Lỗi 15: Giữ một bản sao filter WritableSignal và cho cả hai phía sửa

Khi Store, FormControl và URL đều được phép chỉnh bộ lọc rồi tự đồng bộ, thứ tự sự kiện trở nên khó xác định. Chọn một nguồn sự thật cho **applied filter**, tách UI draft.

### Lỗi 16: Chặn no-op nhưng bỏ qua navigation đang pending

Hai event nhanh có thể cùng tạo patch từ URL cũ, khiến một filter bị mất. Với UI có tốc độ cập nhật cao, dùng controller/intent stream và xử lý confirmation/cancel thay vì chỉ so semantic với URL hiện hành.

### Lỗi 17: Ghi lại URL trong navigation cancel handler vô điều kiện

Một guard đã từ chối navigation có thể tiếp tục bị yêu cầu lại bởi code “tự sửa URL”, gây vòng lặp. Đối xử với cancel/error như một trạng thái có thể giải thích cho UI, không như mệnh lệnh “navigate lại cho tới khi thành công”.

### Lỗi 18: Cho rằng một URL khớp filter thì request server đã hoàn tất

Router cập nhật query params không đồng nghĩa GET trả dữ liệu. UI vẫn cần `loading/ready/failed`; `NavigationEnd` không phải `HttpResponse`.

### Lỗi 19: Kiểm thử chỉ kiểm tra text input sau khi gõ

Input có thể đúng nhưng URL vẫn cũ hoặc có ba navigation phụ; test thêm router.url, spy số navigation, state từ queryParamMap và HTTP request count.

### Lỗi 20: Cho rằng hủy GET cũ là bằng chứng server rollback

`switchMap` ngừng theo dõi dữ liệu cũ phía client; server có thể vẫn xử lý request. Với GET không có side effect thường không vấn đề; với mutation phải định nghĩa idempotency và xác nhận kết quả.

## 26. Bài tập thực hành: màn hình tìm kiếm có thể chia sẻ URL

**Bối cảnh:** Ứng dụng Angular hiển thị các khóa học với query `q`, danh mục `category`, sort `sort` và trang `page`. Để so sánh dễ dàng, sử dụng **cùng hợp đồng filter/URL** của bài, thay API sản phẩm bằng API khóa học. Không cần thêm trường mới vào kiểu nếu bài tập không yêu cầu.

**Dữ kiện khởi tạo:**

```text
URL ban đầu:
/products?q=angular&category=books&sort=relevance&page=2&ref=course

Biến thể hợp lệ:
- q: tối đa 80 ký tự, trim.
- category: all | books | tech.
- sort: relevance | price-asc | price-desc.
- page: 1..999 (số nguyên dạng chuẩn).
- ref là key ngoài component, giữ khi cùng màn hình dùng merge.
```

### Tình huống A — Đổi category và sort

1. Mở URL ban đầu. Xác minh input hiển thị `angular`, category books, sort relevance, page 2.
2. Người dùng chọn category `tech`. Page phải reset về 1, `q` và `ref` còn nguyên.
3. Người dùng chọn sort `price-desc`. Page vẫn là 1, category tech giữ nguyên.
4. Người dùng chọn lại `price-desc`. Không được phát một navigation mới khi filter không đổi.
5. Người dùng bấm Back. Màn hình phải nhận bộ lọc từ URL được khôi phục và không tạo navigation mới trong subscription đọc URL.

**Câu hỏi:** Những thao tác nào nên tạo history entry? Trường nào phải được xóa khỏi query string khi trở về mặc định?

### Tình huống B — Tìm kiếm khi gõ và quay lại

Giả sử UI dùng debounce **300 ms**:

1. URL đang có `q=A`.
2. Người dùng nhập B ở mốc 0; debounce chưa hết hạn.
3. Browser Back đổi URL về `q=C` ở mốc 100 ms.
4. Tại mốc 300 ms, **không được** tạo một navigation tới B.

**Câu hỏi:** Vì sao `emitEvent:false` chưa đủ nếu timer debounce của B đã được đăng ký trước đó? Dùng `switchMap` ở ranh giới URL → input debounce như thế nào để hủy timer cũ?

### Tình huống C — Response HTTP tới sai thứ tự

1. URL `?q=A` làm component gửi GET A; backend chưa phản hồi.
2. Người dùng chuyển URL sang `?q=B`; gửi GET B.
3. Backend trả kết quả B với item P02.
4. Kết quả A về muộn hoặc server vẫn hoàn tất xử lý A.

**Câu hỏi:** VM cuối phải thuộc query nào? Test nào chứng minh HTTP A đã unsubscribe? Có được khẳng định server chắc chắn không xử lý A không?

### Tình huống D — URL không hợp lệ, không lặp canonicalization

1. Mở URL `/products?q=%20rxjs%20&category=unknown&page=0`.
2. `readFilters` phải tạo `q='rxjs'`, `category='all'`, `page=1`.
3. Nếu sản phẩm **không yêu cầu canonical URL**, không tự navigate chỉ để xóa giá trị sai.
4. Nếu **có** yêu cầu canonical URL, tính `UrlTree` mong muốn và `replaceUrl` **chỉ một lần**, sau đó mọi lần đọc URL canonical phải là no-op.

**Câu hỏi:** Vì sao nên kiểm tra cả semantic equality và raw URL equality trong tác vụ canonicalization? Tại sao không đặt `router.navigate` trong một effect chạy mỗi khi filters đổi?

### Yêu cầu triển khai

1. Viết `CatalogFilters`, `readFilters`, `filtersToQueryParams`, `normalizeFilters` và `sameFilters`.
2. Dùng `queryParamMap` làm nguồn cho applied filters; không đọc snapshot một lần rồi bỏ qua những thay đổi tiếp theo.
3. Dùng `FormControl` cho query draft, đặt giá trị từ URL bằng `emitEvent:false`.
4. Handler change category/sort/page/submit chỉ gọi `navigate` khi bộ lọc mới khác về nghĩa.
5. Dùng `queryParamsHandling:'merge'` cho cùng màn hình; loại `page=1`, category all, sort relevance khỏi URL theo chính sách.
6. Chọn `replaceUrl` phù hợp với history UX; không dùng `skipLocationChange` để “cập nhật URL” khi người dùng cần chia sẻ link.
7. Dùng `switchMap` cho GET phụ thuộc filter URL; gắn filter với response VM và bắt lỗi trong inner.
8. Unit test parse/normalize/serialize với URL xấu.
9. Router integration test: deep link, URL bên ngoài cập nhật form, navigation no-op, giữ key `ref`.
10. HTTP test: GET A bị hủy khi B tới; lỗi A không làm chết luồng URL.
11. Nếu bật live-search, test debounce/Back bằng đồng hồ ảo và kiểm tra không có navigation muộn.
12. Mở rộng: khi hai action đến trước khi navigation đầu hoàn tất, hãy xác định chính sách bảo toàn intent và test A → B → A.

### Tự đối chiếu các kết quả then chốt

| Đầu vào / chuỗi | Kết quả đúng |
| --- | --- |
| `/products?q=angular&category=books&page=2` | Filter khởi tạo từ URL; không navigate phụ. |
| Chọn category tech | `category=tech`, `page=1`, giữ q, lược `page` mặc định. |
| Chọn sort price-desc | Ghi `sort=price-desc`, giữ category/q/ref theo policy. |
| Chọn lại sort price-desc | **Không có navigation mới**. |
| URL từ Back/Forward thay đổi | Form/VM cập nhật từ `queryParamMap`; không ghi URL ngược. |
| B đang debounce thì Back về C | Timer B bị hủy; không navigate muộn về B. |
| GET A pending, URL đổi B | Hủy subscription GET A, VM chỉ dùng B. |
| GET A lỗi rồi URL đổi B | Luồng route còn sống, B vẫn tải được. |
| Query params không hợp lệ | Parse về default; canonicalize chỉ nếu có hợp đồng, có guard. |

Các tình huống A–D độc lập; không cộng dồn số navigation/HTTP giữa các ca khi lập test. Tách dữ kiện, mốc thời gian và expected state để kết quả có thể tái hiện.

## 27. Checklist trước khi phát hành bộ lọc đồng bộ URL

1. **Một nguồn sự thật:** URL sở hữu bộ lọc đã áp dụng; form giữ bản nháp và không tự quyết định dữ liệu server.
2. **Input có kiểu:** parse `ParamMap`, chuẩn hóa chuỗi và allow-list enum; server validate độc lập.
3. **State dẫn xuất:** không giữ ba WritableSignal/Store cùng ghi vào filter và URL không có controller.
4. **Đọc URL phản ứng:** `queryParamMap` thay vì snapshot duy nhất.
5. **Không phát form event giả:** `setValue(...,{emitEvent:false})` khi URL cập nhật draft.
6. **Chỉ navigate theo intent:** không gọi Router từ subscriber đọc URL hoặc `computed` dẫn xuất filter.
7. **No-op guard:** so sánh bộ lọc theo ý nghĩa, không theo object reference; `distinctUntilChanged(sameFilters)` cho luồng đọc.
8. **History rõ:** dùng `replaceUrl` cho trường hợp không cần push history; không nhầm `skipLocationChange`.
9. **Query params rõ quyền sở hữu:** `merge` khi giữ tham số liên quan; `replace` khi cần allow-list và tránh rò param của route cũ.
10. **Reset state phụ thuộc:** query/category/sort thay đổi thì page về 1 theo hợp đồng.
11. **Back/Forward tôn trọng URL:** không tự điều hướng ngược sau khi Router đã khôi phục state.
12. **Kiểm soát debounce:** hủy input pending khi route ngoài thay đổi; xử lý draft/pending navigation nếu live-search có yêu cầu cao.
13. **Navigation thất bại:** không giả định `navigate` luôn thành công; xử lý false/rejection/guard phù hợp.
14. **GET mới nhất thắng:** `switchMap` hủy request cũ khi filter mới phát, lỗi được bắt ở inner.
15. **UI state có kiểu:** phân biệt loading, ready([]), failed và kết quả thuộc query khác.
16. **Vòng đời đúng:** `toSignal`/`AsyncPipe`/`takeUntilDestroyed` theo owner, không để nested subscription sống quá lâu.
17. **Test cả nguyên nhân và kết quả:** parse unit test; RouterTestingHarness; HTTP testing; marble debounce; no-op navigation count.
18. **Không lộ dữ liệu:** query string không chứa token/PII; backend vẫn kiểm tra quyền.
19. **Không hứa quá về cancellation:** unsubscribe client không chứng minh server rollback.
20. **Có giới hạn kiến trúc:** nếu nhiều intent xảy ra trước confirmation, cần queue/controller/sequence number thay vì chỉ một phép so sánh với URL.

## 28. Tổng kết

**Đồng bộ bộ lọc với URL không đồng nghĩa để URL và form liên tục chỉnh sửa lẫn nhau.** Thiết kế an toàn là phân biệt nguồn sự thật với ý định:

- `ActivatedRoute.queryParamMap` phát **bộ lọc đã được Router xác nhận**; `readFilters` tạo dữ liệu có kiểu và `toSignal` giúp template phản ứng.
- FormControl giữ **bản nháp người dùng đang nhập**. Khi URL đổi từ Back, Forward hoặc deep link, cập nhật form bằng `emitEvent:false` để tránh một sự kiện nhập liệu giả.
- Chỉ handler ý định người dùng mới gọi `router.navigate`, có `sameFilters` để bỏ navigation no-op, `queryParamsHandling` đúng nghĩa và `replaceUrl` phù hợp lịch sử.
- `switchMap` cho GET dựa trên URL giúp bỏ response lỗi thời; `catchError` ở inner giữ luồng filter hoạt động sau một request lỗi.
- Live-search có debounce cần thêm chính sách cancel bản nháp và quản lý navigation pending; no-op guard **không tự giải quyết** race khi nhiều intent đến trước URL confirmation.
- Các bài test phải xác minh **không có feedback navigation**, không có GET thừa với filter tương đương, không có response A ghi đè B và URL mới vẫn được áp dụng đúng sau Back/Forward.

**Nguyên tắc cuối:** **URL là trạng thái đã được áp dụng, UI phát ý định, Router xác nhận, dữ liệu phản ứng theo URL**. Khi mỗi chiều có một trách nhiệm rõ ràng và mọi thao tác ghi URL đều có điều kiện, việc đồng bộ bộ lọc sẽ ổn định, có thể chia sẻ liên kết và kiểm thử được.

### Tài liệu Angular chính thức để tra cứu API theo phiên bản

- [Read route state — ActivatedRoute, query params](https://angular.dev/guide/routing/read-route-state).
- [ActivatedRoute — queryParamMap](https://angular.dev/api/router/ActivatedRoute).
- [NavigationExtras — queryParamsHandling, replaceUrl, preserveFragment](https://angular.dev/api/router/NavigationExtras).
- [QueryParamsHandling — merge, preserve, replace](https://angular.dev/api/router/QueryParamsHandling).
- [Testing routing and navigation — RouterTestingHarness](https://angular.dev/guide/routing/testing).
- [Signals/RxJS interop — toSignal, takeUntilDestroyed](https://angular.dev/guide/signals/rxjs-interop).
