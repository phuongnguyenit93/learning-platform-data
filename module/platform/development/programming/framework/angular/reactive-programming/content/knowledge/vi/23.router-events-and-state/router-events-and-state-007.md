# Xử lý điều hướng bị hủy hoặc tham số không hợp lệ

Người dùng đang sửa một bản nháp trong Angular, nhấn liên kết sang màn hình khác nhưng từ chối hộp thoại “Rời trang khi chưa lưu?”. Hoặc họ nhập trực tiếp URL `/products/abc`, trong khi route chỉ chấp nhận mã sản phẩm dạng số nguyên dương. Hoặc họ liên tiếp chọn sản phẩm P01 rồi P02, khiến một lần điều hướng cũ bị thay thế bởi lần mới. Cả ba tình huống đều liên quan đến Router, nhưng **không có cùng ngữ nghĩa**: một điều hướng có thể bị guard từ chối, chuyển hướng sang URL khác, bị một navigation mới thay thế, hoặc thành công nhưng dữ liệu HTTP của màn hình chưa tải xong.

Nếu chỉ đặt một cờ `isNavigating = true` khi nghe `NavigationStart` rồi đặt `false` cho bất kỳ `NavigationCancel` nào, ứng dụng có thể tắt spinner của **navigation mới** vì một sự kiện kết thúc thuộc **navigation cũ**. Nếu chỉ đọc `ActivatedRoute.snapshot.paramMap` một lần, component được Router tái sử dụng có thể tiếp tục hiển thị bản ghi sai. Nếu dùng `Number(rawId)` mà không kiểm tra, `'abc'` thành `NaN` và `''` thành `0`; code có thể gọi API với một ID không hợp lệ.

Bài thuộc chương **Router và sự kiện** trong module `ANGULAR_REACTIVE_PROGRAMMING`. Phạm vi học phần là tổ chức trạng thái và luồng sự kiện bằng **Angular Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Nội dung này tập trung vào **phản ứng đúng khi điều hướng không hoàn tất và khi tham số URL không đạt contract**, không biến Router thành một nơi chứa mọi state nghiệp vụ.

**Mục tiêu:** sau bài này, bạn cần giải thích được các sự kiện kết thúc navigation, phân biệt `NavigationCancel`/`NavigationError`/`NavigationSkipped`, hiểu tác dụng của guard trả `false` hoặc `UrlTree`, chuẩn hóa và xác thực tham số, kiểm soát trạng thái theo `navigation id`, phối hợp `paramMap` với `switchMap`, và kiểm thử các đường thành công/từ chối/redirect/hủy.

## 1. Ba tầng trạng thái không được trộn lẫn

Trong một màn hình chi tiết sản phẩm, hãy phân biệt:

1. **Trạng thái Router:** URL nào đang được điều hướng tới, navigation có thành công, bị hủy, bị bỏ qua hay lỗi?
2. **Trạng thái dữ liệu:** HTTP tải chi tiết ID đang chọn đã bắt đầu, thành công, lỗi 404 hay lỗi mạng?
3. **Trạng thái thao tác người dùng:** biểu mẫu đang có thay đổi chưa lưu, nút “Lưu” đang gửi POST, người dùng có xác nhận rời trang hay không?

```text
Người dùng / liên kết / router.navigateByUrl
                    |
                 Angular Router
             NavigationStart(id)
                    |
             Guards / Resolvers
                    |
         +----------+-----------+
         |          |           |
      Success    Cancel       Error / Skipped
         |          |           |
  NavigationEnd  NavigationCancel  NavigationError/Skipped
         |
  ActivatedRoute.paramMap
         |
  validate id -> switchMap HTTP -> load state
         |
       toSignal / AsyncPipe
         |
      OnPush template

Form.dirty + CanDeactivate guard:
  quyết định CÓ ĐƯỢC rời trang không,
  không đồng nghĩa dữ liệu đã lưu thành công.
```

Một `NavigationEnd` chứng minh điều hướng được Router hoàn tất, **không** chứng minh GET dữ liệu được khởi động sau đó đã thành công. Một `NavigationCancel` do người dùng từ chối rời trang **không** có nghĩa HTTP của trang hiện tại phải bị hủy. Một HTTP `404` cho ID hợp lệ **không** đồng nghĩa ID sai cú pháp.

### Tình huống xuyên suốt

Ứng dụng có các URL:

- `/products`: danh sách sản phẩm.
- `/products/12`: chi tiết sản phẩm ID 12.
- `/products/abc`: URL sai contract nếu ID phải là số nguyên dương.
- `/edit/12`: form sửa sản phẩm, cần hỏi khi rời trang mà chưa lưu.
- `/products/not-found`: trang không tìm thấy sản phẩm có ID hợp lệ nhưng không tồn tại, nếu ứng dụng chọn redirect khi nhận 404.

Từ các tình huống này, ta sẽ chọn đúng nơi xử lý từng lỗi: **guard** cho đầu vào route/điều kiện rời trang, **data layer** cho HTTP, **component/Signal** cho hiển thị, và **Router events** cho quan sát navigation.

## 2. Đọc đúng Router events

`Router.events` là một Observable phát các sự kiện trong quá trình điều hướng. Một nhóm sự kiện quan trọng:

| Sự kiện | Ý nghĩa điển hình | Có phải điều hướng thành công? |
|---|---|---|
| `NavigationStart` | Một navigation bắt đầu xử lý | Chưa |
| `RoutesRecognized` | Router đã nhận diện cấu hình route cho URL | Chưa |
| `GuardsCheckStart` / `GuardsCheckEnd` | Đang kiểm / đã đánh giá guard | Chưa chắc |
| `ResolveStart` / `ResolveEnd` | Bắt đầu / kết thúc resolver | Chưa chắc |
| `NavigationEnd` | Navigation hoàn tất thành công | **Có** |
| `NavigationCancel` | Navigation hiện tại bị hủy | **Không**; có nhiều lý do |
| `NavigationError` | Navigation gặp lỗi chưa được chuyển thành redirect/handling phù hợp | **Không** |
| `NavigationSkipped` | Router không thực hiện navigation đã yêu cầu trong một số tình huống | **Không phải thành công mới**, cũng không tự là lỗi |

**Không nhầm tên:** `NavigationCancel`, `NavigationError` và `NavigationSkipped` là các lớp sự kiện riêng, không phải ba tên cho cùng một trạng thái thất bại.

### 2.1. Subscribe Router events trong một owner Angular

```ts
import {
  Component, DestroyRef, inject
} from '@angular/core';
import {
  Router, NavigationStart, NavigationEnd,
  NavigationCancel, NavigationError, NavigationSkipped
} from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-navigation-observer',
  standalone: true,
  template: `<p>Theo dõi điều hướng qua Router events.</p>`
})
export class NavigationObserverComponent {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.router.events.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(event => {
      if (event instanceof NavigationStart) {
        console.log('Bắt đầu', event.id, event.url);
      } else if (event instanceof NavigationEnd) {
        console.log('Thành công', event.id, event.urlAfterRedirects);
      } else if (event instanceof NavigationCancel) {
        console.log('Bị hủy', event.id, event.code);
      } else if (event instanceof NavigationError) {
        console.log('Lỗi điều hướng', event.id);
      } else if (event instanceof NavigationSkipped) {
        console.log('Bỏ qua', event.id, event.code);
      }
    });
  }
}
```

`Router.events` thường là stream sống theo Router; subscription thủ công phải có **owner và teardown**. `takeUntilDestroyed` dọn khi component này bị destroy. Nếu logic đặt trong service `providedIn: 'root'`, DestroyRef có thể sống tới lúc root injector bị hủy; điều đó phù hợp với monitoring toàn ứng dụng nhưng khác vòng đời một trang.

### 2.2. Dùng `instanceof` thay vì so sánh chuỗi tùy ý

```ts
if (event instanceof NavigationCancel) {
  // Đúng: đã thu hẹp kiểu, có event.id và event.code.
}
```

Không kiểm `event.constructor.name === 'NavigationCancel'` rồi phụ thuộc tên class trong build. Angular export các lớp sự kiện cụ thể để dùng trực tiếp. Với logic nghiệp vụ, đọc **`code`** của sự kiện hủy/bỏ qua thay vì phân tích chuỗi mô tả lỗi tự do.

### 2.3. Event của navigation không đồng nghĩa HTTP của màn hình

`NavigationEnd` có thể xảy ra **trước khi** component mới nhận dữ liệu từ một GET khởi động trong `ngOnInit`/`toSignal`. Với resolver, một số dữ liệu có thể được tải trước activation; nhưng đó là hợp đồng khác. Vì vậy:

- Spinner **điều hướng** theo Router events.
- Spinner **GET chi tiết** theo state của request.
- Spinner **POST lưu form** theo state của command.

Đừng chỉ có một `loading` chung cho ba công việc.

## 3. Phân biệt hủy, lỗi và navigation bị bỏ qua

### 3.1. `NavigationCancel`: điều hướng được bắt đầu nhưng không hoàn tất

Các tình huống thường gặp:

- Guard trả `false`, ví dụ từ chối rời form chưa lưu.
- Guard trả `UrlTree` hoặc `RedirectCommand`, khiến navigation ban đầu bị hủy để nhường cho redirect.
- Navigation mới được yêu cầu trong lúc navigation trước chưa kết thúc.
- Resolver kết thúc **không phát giá trị nào** trong một số đường xử lý.
- Một navigation bị hủy tường minh, tùy API/phiên bản Angular đang dùng.

`NavigationCancel` có `id`, `url` và `code` (cùng thông tin lý do phục vụ chẩn đoán). **Hãy dùng `code` để phân loại**, không dựa vào việc tìm một từ tiếng Anh trong chuỗi `reason`.

### 3.2. `NavigationError`: lỗi khi xử lý navigation

Ví dụ một guard/resolver ném exception ngoài ý muốn và không có chiến lược xử lý phù hợp. Một exception từ việc lấy dữ liệu trong resolver có thể thành `NavigationError` nếu không được chuyển thành kết quả hợp lệ hay redirect.

Không tự suy rằng lỗi network của một HTTP trong component sau activation sẽ thành `NavigationError`: lỗi đó thường thuộc **data state** của component và phải được bắt bằng RxJS `catchError` hoặc error handler của request.

### 3.3. `NavigationSkipped`: bỏ qua không đồng nghĩa thất bại

Ví dụ Router có thể bỏ qua yêu cầu điều hướng tới **cùng URL hiện tại**, tùy cấu hình `onSameUrlNavigation`, hoặc theo chính sách xử lý URL khác. Việc bị bỏ qua không đồng nghĩa người dùng bị chặn bởi guard và không nên mặc định hiện toast đỏ.

Một navigation skipped có thể **không đi theo chuỗi start–end bạn tự giả định**. Do đó nếu chỉ làm báo cáo hoặc spinner, đừng đặt quy tắc “mọi skipped đều là lỗi của request mới nhất” khi chưa ghép đúng `id`.

### 3.4. `NavigationEnd` là điều kiện hoàn tất Router, không phải thành công nghiệp vụ

Một route hợp lệ có thể điều hướng tới trang chi tiết và sau đó API trả `404`. Router vẫn có thể đã phát `NavigationEnd` vì route/component được kích hoạt thành công; **HTTP data state** sẽ nhận 404 riêng.

Ngược lại, `CanDeactivate` trả `false` có thể khiến Router phát `NavigationCancel`, nhưng điều đó lại là **đúng kỳ vọng UX**: người dùng chủ động ở lại form.

## 4. `NavigationCancellationCode`: nguyên nhân hủy có ý nghĩa

Các mã phổ biến được Angular cung cấp qua `NavigationCancellationCode`:

| Mã | Diễn giải | UI/logic thường hợp lý |
|---|---|---|
| `GuardRejected` | Guard từ chối navigation, thường trả `false` | Giữ nguyên trang hiện tại; chỉ phản hồi nếu cần |
| `Redirect` | Guard/resolver chuyển hướng thay cho URL được yêu cầu | Đợi navigation đích; không báo “điều hướng thất bại” |
| `SupersededByNewNavigation` | Lượt cũ bị lượt mới thay thế | Bỏ trạng thái của lượt cũ, để lượt mới quyết định UI |
| `NoDataFromResolver` | Resolver kết thúc mà không cung cấp dữ liệu cần thiết | Xem lại resolver; tránh hoàn tất rỗng ngoài ý muốn |
| `Aborted` | Navigation bị abort tường minh ở API có hỗ trợ | Tôn trọng tác nhân hủy; xử lý theo ngữ nghĩa use case |

Tên/mức hỗ trợ cụ thể cần đối chiếu với **phiên bản Angular của dự án**; không cần hardcode tất cả code trong một feature không sử dụng chúng. Khi chỉ cần phân biệt `GuardRejected`, import enum và kiểm chính mã ấy.

```ts
import {
  NavigationCancel,
  NavigationCancellationCode
} from '@angular/router';

function wasRejectedByGuard(event: NavigationCancel): boolean {
  return event.code === NavigationCancellationCode.GuardRejected;
}
```

**Đừng đồng nhất `Redirect` với lỗi:** nếu guard phát hiện ID sai và trả `UrlTree` về danh sách, navigation đầu có thể kết thúc bằng `NavigationCancel` mã Redirect, nhưng **navigation tiếp theo** hoàn tất thành công. Một dashboard đếm mọi `NavigationCancel` là “navigation error” sẽ báo số lỗi sai.

### 4.1. `NavigationSkippedCode` khác cancellation code

`NavigationSkipped` có nhóm mã riêng `NavigationSkippedCode`, chẳng hạn tình huống cùng URL bị bỏ qua. Không so sánh code của `NavigationSkipped` với `NavigationCancellationCode.GuardRejected` để kết luận người dùng bị từ chối.

### 4.2. “Bị hủy” là sự thật kỹ thuật, không luôn là lỗi cần toast

Một lần click liên tiếp giữa các trang có thể sinh `SupersededByNewNavigation` bình thường. Một guard trả `false` vì người dùng chọn “Ở lại” cũng là kết quả đúng. Chỉ hiển thị banner/toast nếu **có một hành động cụ thể người dùng cần biết để tiếp tục**, tránh gây nhiễu bằng mọi event nội bộ của Router.

## 5. Vấn đề race: quản lý trạng thái navigation theo `id`

Mọi `NavigationStart` có `id` nhận diện lượt điều hướng. Nếu điều hướng A đang chạy rồi B bắt đầu, sự kiện hủy A có thể đến xen với các event của B. Một boolean chung có thể bị ghi sai:

```ts
// KHÔNG khuyến nghị cho UI có navigation chồng lấn.
router.events.subscribe(event => {
  if (event instanceof NavigationStart) {
    isNavigating = true;
  }
  if (event instanceof NavigationCancel ||
      event instanceof NavigationEnd) {
    isNavigating = false; // Có thể xóa trạng thái lượt mới hơn.
  }
});
```

Thiết kế tốt hơn là giữ **ID của lượt đang được UI theo dõi**, rồi chỉ cho phép event kết thúc **đúng ID** được ghi state.

### 5.1. Service trạng thái Router với Angular Signals

```ts
import {
  DestroyRef, Injectable, inject, signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Router, NavigationStart, NavigationEnd,
  NavigationCancel, NavigationError, NavigationSkipped,
  NavigationCancellationCode
} from '@angular/router';

type NavUiState =
  | { kind: 'idle' }
  | { kind: 'navigating'; id: number; url: string }
  | { kind: 'blocked'; id: number; url: string }
  | { kind: 'error'; id: number; url: string };

@Injectable({ providedIn: 'root' })
export class NavigationUiService {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  readonly state = signal<NavUiState>({ kind: 'idle' });

  constructor() {
    this.router.events.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(event => {
      if (event instanceof NavigationStart) {
        this.state.set({
          kind: 'navigating',
          id: event.id,
          url: event.url
        });
        return;
      }

      if (event instanceof NavigationEnd) {
        if (this.isCurrent(event.id)) {
          this.state.set({ kind: 'idle' });
        }
        return;
      }

      if (event instanceof NavigationCancel) {
        if (!this.isCurrent(event.id)) return;

        // Guard từ chối: navigation không thành công.
        // Redirect/superseded: không xem là lỗi hệ thống.
        if (event.code === NavigationCancellationCode.GuardRejected) {
          this.state.set({
            kind: 'blocked',
            id: event.id,
            url: event.url
          });
        } else {
          this.state.set({ kind: 'idle' });
        }
        return;
      }

      if (event instanceof NavigationError) {
        if (this.isCurrent(event.id)) {
          this.state.set({
            kind: 'error',
            id: event.id,
            url: event.url
          });
        }
        return;
      }

      if (event instanceof NavigationSkipped) {
        // Không tự coi skipped là lỗi, không ghi đè
        // trạng thái của một lượt đang theo dõi.
      }
    });
  }

  private isCurrent(id: number): boolean {
    const current = this.state();

    return current.kind === 'navigating' &&
           current.id === id;
  }
}
```

Mẫu này diễn tả **một trạng thái UI tối thiểu cho lượt đang theo dõi**. Nó tránh để cancellation của A reset spinner khi B đã có ID khác. Chưa phải một Router telemetry service toàn diện; một sản phẩm lớn có thể cần history/sổ sự kiện theo ID, tách riêng notification và navigation progress.

**Giới hạn có chủ đích:** khi nhận Redirect, code trên có thể chuyển qua `idle` rất ngắn trước khi NavigationStart mới tới. Nếu muốn spinner liền mạch qua chuỗi redirect, thiết kế state machine giữ “đang chuyển hướng” cho tới navigation đích hoặc dùng thông báo đang điều hướng do Router cung cấp trong phiên bản hỗ trợ. Đừng khắc phục bằng cách giữ `isLoading=true` vô thời hạn.

### 5.2. OnPush component đọc Signal của service

```ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { NavigationUiService } from './navigation-ui.service';

@Component({
  selector: 'app-navigation-status',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (navigation.state(); as state) {
      @switch (state.kind) {
        @case ('navigating') {
          <p role="status">Đang mở {{ state.url }}...</p>
        }
        @case ('blocked') {
          <p>Đã giữ nguyên trang hiện tại.</p>
        }
        @case ('error') {
          <p role="alert">Không thể hoàn tất điều hướng.</p>
        }
      }
    }
  `
})
export class NavigationStatusComponent {
  readonly navigation = inject(NavigationUiService);
}
```

Template OnPush đọc `navigation.state()` được Angular theo dõi như Signal. Không cần subscribe riêng ở component để sao chép dữ liệu từ service và gọi `detectChanges()` ở mọi event.

### 5.3. Phân biệt state điều hướng với trạng thái route đã kích hoạt

Một component có thể quan sát NavigationStart của một route **chưa được chấp nhận**. Đừng dùng `NavigationStart.url` làm “route hiện tại đã thay đổi” và ghi nó vào Store như entity có thẩm quyền. Chỉ khi route được kích hoạt thành công mới xem đó là route hiện hành; nơi phù hợp thường là `NavigationEnd` hoặc `ActivatedRoute` của component đã được tạo/tái sử dụng.

Nếu subscribe Router events quá muộn (ví dụ service được tạo sau initial navigation), nó có thể **không nhận lại** sự kiện `NavigationStart` trước đó. Khi cần snapshot router hiện tại, dùng dữ liệu Router đang có, không giả định `Router.events` replay toàn bộ lịch sử.

## 6. Tham số URL không hợp lệ: xác thực ở ranh giới

URL là **đầu vào không đáng tin cậy**. Một route `products/:id` có thể nhận giá trị bất kỳ như `'abc'`, `'-1'`, `'0'`, `'1.5'`, `'123x'` hoặc một số vượt phạm vi an toàn. TypeScript không tự bảo vệ mã lấy từ `paramMap.get('id')` vì runtime vẫn là `string | null`.

### 6.1. Hàm parse ID thuần, có thể unit test

Giả định domain yêu cầu ID là **số nguyên dương dạng thập phân, không có số 0 đứng đầu**. Mã `0` không hợp lệ theo **quy tắc ví dụ**; nếu domain cho phép ID 0, cần thay validator.

```ts
export function parseProductId(
  raw: string | null
): number | null {
  if (raw === null) return null;

  // Chỉ chấp nhận chữ số, ký tự đầu từ 1 đến 9.
  if (!/^[1-9]\d*$/.test(raw)) return null;

  const value = Number(raw);

  return Number.isSafeInteger(value)
    ? value
    : null;
}
```

Kết quả:

| Tham số đầu vào | Kết quả | Vì sao? |
|---|---:|---|
| `'12'` | `12` | Đúng contract |
| `'1'` | `1` | Đúng contract |
| `null` | `null` | Thiếu tham số |
| `''` | `null` | Không có chữ số |
| `' 12 '` | `null` | Sai định dạng canonical (policy ví dụ) |
| `'012'` | `null` | Số 0 đứng đầu không được cho phép |
| `'0'` | `null` | Domain yêu cầu dương |
| `'-5'` | `null` | Âm |
| `'3.14'` | `null` | Không phải số nguyên |
| `'abc'` | `null` | Không phải số |
| `'12abc'` | `null` | Có hậu tố không hợp lệ |
| `'9007199254740992'` | `null` | Vượt `Number.MAX_SAFE_INTEGER` |

**Không chỉ viết `const id = Number(raw)`**: `Number('')` thành 0 và `Number('abc')` thành `NaN`. Một `NaN` không bị loại bằng điều kiện `id <= 0` theo cách nhiều người tưởng (so sánh với `NaN` đều sai). Hàm parse cần kiểm cả **format và miền giá trị**.

### 6.2. Mã UUID hoặc slug có quy tắc khác

Không phải API nào cũng dùng ID số. Với UUID, slug chữ thường hoặc ID cho phép số 0, hãy dùng một parser/validator đúng domain. Ví dụ slug sản phẩm:

```ts
function parseSlug(raw: string | null): string | null {
  if (raw === null) return null;

  return /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(raw)
    ? raw
    : null;
}
```

Quan trọng không phải regex nào “đúng nhất” cho mọi ứng dụng, mà là **định nghĩa contract** và phân biệt:

- **Thiếu/sai định dạng**: URL không thỏa contract route.
- **Đúng định dạng nhưng không tồn tại**: request API có thể trả 404.
- **Đúng định dạng nhưng không có quyền**: API có thể trả 403 hoặc trạng thái che giấu theo chính sách bảo mật.
- **Đúng định dạng và có dữ liệu**: route/data state bình thường.

### 6.3. Không tự tin vào check phía client để bảo mật

Guard kiểm cú pháp giúp UX và giảm request không cần thiết. Server vẫn phải validate ID, xác thực quyền và kiểm data ownership. Guard **không** thay thế authorization phía backend, và việc giấu nút/route không phải biện pháp bảo mật đủ.

## 7. Guard chặn hoặc chuyển hướng trước khi vào route

Nếu ID sai ngay ở URL, một `CanActivateFn` có thể kiểm nhanh trước khi component đích được kích hoạt.

### 7.1. Trả `UrlTree` thay vì điều hướng imperative trong guard

```ts
// product-id.guard.ts
import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { parseProductId } from './product-id';

export const productIdGuard: CanActivateFn = (route) => {
  const id = parseProductId(route.paramMap.get('id'));

  if (id !== null) {
    return true;
  }

  const router = inject(Router);

  return router.createUrlTree(['/products'], {
    queryParams: { reason: 'invalid-id' }
  });
};
```

Khi ID không hợp lệ:

1. Guard trả `UrlTree` chỉ rõ URL đích.
2. Router hủy navigation tới URL sai để thực hiện **redirect**.
3. Router xử lý navigation tới `/products?reason=invalid-id`.
4. Component của route sai không được phép tải chi tiết ID không hợp lệ.

**Không nên** gọi `router.navigate(['/products'])` rồi trả `false` trong guard như một cách thay thế mặc định; nó tạo tác dụng phụ điều hướng ngoài return value của guard, khiến thứ tự/ý nghĩa sự kiện khó suy luận hơn. Trả `UrlTree` hoặc `RedirectCommand` diễn đạt redirect trực tiếp trong contract của guard.

### 7.2. Khai báo route theo thứ tự không tạo vòng redirect

```ts
import { Routes } from '@angular/router';
import { productIdGuard } from './product-id.guard';

export const routes: Routes = [
  {
    path: 'products',
    component: ProductListComponent
  },
  {
    path: 'products/not-found',
    component: ProductNotFoundComponent
  },
  {
    path: 'products/:id',
    component: ProductDetailComponent,
    canActivate: [productIdGuard]
  }
];
```

Trong ví dụ, `ProductListComponent`, `ProductNotFoundComponent` và `ProductDetailComponent` là các component đã định nghĩa trong ứng dụng.

Đặt route tĩnh `products/not-found` **trước** route động `products/:id` để chuỗi `not-found` không bị hiểu nhầm thành một `id` và vô tình tạo vòng redirect. Khi route matching phức tạp hơn, cân nhắc cấu trúc route/`matcher` có mục tiêu rõ ràng.

### 7.3. Guard trả `false` khi nào?

`false` phù hợp khi yêu cầu navigation **không được chấp nhận và cần giữ nguyên URL/view hiện tại**, ví dụ không được rời trang khi chưa xác nhận.

Với URL sản phẩm sai và yêu cầu người dùng quay về danh sách, `UrlTree` phù hợp hơn vì có **đích hợp lệ rõ ràng**. Nếu trả `false` cho một deep link không hợp lệ khi đang ở trang khác, người dùng có thể chỉ thấy mình vẫn ở trang cũ mà không hiểu cách sửa URL.

### 7.4. `CanMatchFn` trả `false` không giống từ chối toàn bộ navigation

`CanMatchFn` quyết định **một định nghĩa route có phù hợp để match hay không**. Khi nó trả `false`, Router có thể tiếp tục thử **các route khác**. Vì vậy đừng dùng `CanMatch` như một cách thay thế cơ học cho `CanActivate` rồi mặc định kết quả là `NavigationCancel.GuardRejected`.

Nếu ý định là **điều hướng sang route khác khi ID sai**, guard có thể trả `UrlTree`. Nếu ý định là **ngăn rời màn hình hiện tại**, dùng `CanDeactivate` như phần sau.

## 8. `CanDeactivate`: người dùng từ chối rời form chưa lưu

Một form chỉnh sửa đang có thay đổi. Khi user nhấn “Quay lại”, hệ thống cần hỏi xác nhận. Đây là ví dụ điển hình của `CanDeactivateFn`.

### 8.1. Biểu diễn việc xác nhận thành dependency

Đừng gọi trực tiếp `window.confirm` trong mọi unit test. Tách một hợp đồng nhỏ có thể thay bằng fake:

```ts
// leave-confirmation.ts
import { InjectionToken } from '@angular/core';

export interface LeaveConfirmation {
  confirmDiscard(): Promise<boolean>;
}

export const LEAVE_CONFIRMATION =
  new InjectionToken<LeaveConfirmation>('LEAVE_CONFIRMATION');
```

Runtime adapter có thể mở dialog của ứng dụng và trả Promise/Observable một kết quả boolean. Unit test dùng fake trả `true` hoặc `false` có chủ đích. Nếu dự án có SSR, việc không gắn hardcoded `window` vào guard cũng giúp tránh phụ thuộc môi trường browser.

### 8.2. Guard rõ ràng về điều kiện và kết quả

```ts
import { inject } from '@angular/core';
import { CanDeactivateFn } from '@angular/router';
import {
  LEAVE_CONFIRMATION
} from './leave-confirmation';

export interface DirtyFormPage {
  hasUnsavedChanges(): boolean;
}

export const unsavedChangesGuard:
    CanDeactivateFn<DirtyFormPage> = (page) => {
  if (!page.hasUnsavedChanges()) {
    return true;
  }

  return inject(LEAVE_CONFIRMATION).confirmDiscard();
};
```

Trong component:

```ts
import {
  Component
} from '@angular/core';
import {
  FormControl, FormGroup, ReactiveFormsModule
} from '@angular/forms';
import { DirtyFormPage } from './unsaved-changes.guard';

@Component({
  selector: 'app-product-editor',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <form [formGroup]="form">
      <input formControlName="name" />
    </form>
  `
})
export class ProductEditorComponent implements DirtyFormPage {
  readonly form = new FormGroup({
    name: new FormControl('', { nonNullable: true })
  });

  hasUnsavedChanges(): boolean {
    return this.form.dirty;
  }
}
```

Thêm vào route:

```ts
{
  path: 'edit/:id',
  component: ProductEditorComponent,
  canDeactivate: [unsavedChangesGuard]
}
```

Nếu form không dirty, guard cho phép rời ngay. Nếu form dirty:

- User xác nhận bỏ thay đổi → Promise resolve `true` → navigation có thể tiếp tục.
- User chọn ở lại → Promise resolve `false` → navigation bị hủy, **editor vẫn ở lại**.
- Nếu dialog có lựa chọn “Lưu rồi rời”, đó là workflow riêng, cần bảo đảm lưu thành công thật trước khi cho rời; không trả `true` ngay khi bắt đầu POST.

### 8.3. `dirty` chưa đủ cho mọi nghiệp vụ

`FormGroup.dirty` mô tả đã có tương tác thay đổi, không chứng minh payload hiện tại **khác dữ liệu đã lưu**. Người dùng sửa rồi hoàn nguyên cũng có thể vẫn dirty. Với yêu cầu chính xác, so sánh snapshot form được chuẩn hóa với bản đã lưu hoặc dùng revision/ID phiên bản rõ ràng. Một guard đơn giản dựa vào dirty là UX thường gặp, không phải định nghĩa toán học “dữ liệu khác server”.

### 8.4. Không xem việc user ở lại là lỗi hệ thống

Nếu user nhấn “Ở lại”, Router có thể phát `NavigationCancel` với `GuardRejected`. Đây là **thành công của quy tắc bảo vệ bản nháp**, không nên tự báo “Ứng dụng lỗi điều hướng”.

### 8.5. Guard bất đồng bộ phải kết thúc

Guard có thể trả Promise hoặc Observable. Nếu Observable guard **không phát kết quả**, Router không có quyết định `true`/`false` để tiếp tục; với nguồn dài hạn hoặc dialog, hãy bảo đảm có một kết quả hữu hạn. Router có thể dùng emission đầu tiên cho quyết định, nên không nên khẳng định mọi Observable guard đều phải tự complete trước khi điều hướng tiếp tục. Thông thường, giới hạn nguồn dialog thành một quyết định rõ ràng:

```ts
// Ví dụ khi confirmDiscard$ trả Observable<boolean>:
return confirmDiscard$().pipe(take(1));
```

Với dialog có thể đóng không trả giá trị, cần map trường hợp đóng sang `false` hoặc policy khác rõ ràng; không để kết quả im lặng tạo một navigation bị treo khó chẩn đoán.

## 9. Route hợp lệ nhưng ID không tồn tại: 404 là data state

Guard `parseProductId('12')` trả 12 chỉ chứng minh **đúng kiểu/cú pháp**. Nó không chứng minh server có sản phẩm ID 12, không chứng minh user được phép xem, và không chứng minh dữ liệu mới nhất đã được tải.

Có hai chiến lược chính:

1. **Giữ route chi tiết:** render `loading/ready/not-found/error` trong component.
2. **Resolver chuyển hướng:** nạp trước activation; khi server trả 404, trả redirect tới trang phù hợp thay vì kích hoạt detail.

Không chọn theo sở thích kỹ thuật đơn thuần: resolver có thể **kéo dài navigation** vì chờ dữ liệu; load trong component thường cho phép hiển thị khung trang sớm hơn.

### 9.1. Nếu tải trong component, Router vẫn có thể NavigationEnd

```text
/products/12 -> guard chấp nhận -> NavigationEnd
                               |
                           component tạo
                               |
                            GET /12
                          /         \
                     ready         HTTP 404
                       |             |
                 hiển thị data   not-found state
```

HTTP 404 ở cuối sơ đồ là lỗi **data load** của component, không nên tự phát `NavigationError` hay giả lập `NavigationCancel`. State tách riêng giúp test chính xác hơn.

### 9.2. Resolver cần phát kết quả có ý nghĩa

Nếu một resolver trả `EMPTY` hoặc complete mà không emit, Router có thể hủy navigation với mã `NoDataFromResolver`. Đây là khác biệt giữa **“không có bản ghi”** và **“Observable không phát dữ liệu nào”**.

```ts
import { EMPTY } from 'rxjs';

// KHÔNG nên mặc định dùng EMPTY để thể hiện not found:
const wrongResolver = () => EMPTY;
```

Thay vào đó, đưa ra một kết quả có chủ đích: redirect qua `RedirectCommand` ở phiên bản Angular hỗ trợ, hoặc trả một trạng thái/đối tượng thể hiện “không có bản ghi” theo contract resolver; cũng có thể để component tự tải và render `not-found`. Đừng dùng `EMPTY` như một tín hiệu redirect ngầm.

### 9.3. Đừng biến lỗi 403 thành lỗi ID không hợp lệ

Một ID số đúng định dạng nhưng bị từ chối truy cập nên được xử lý theo chính sách bảo mật/API: 403, 404 che giấu tồn tại hoặc redirect đăng nhập nếu thật sự chưa xác thực. Không “sửa” bằng cách parse ID lại rồi kết luận URL sai cú pháp.

## 10. `ActivatedRoute.paramMap` và component được Router tái sử dụng

Một route `/products/:id` thường dùng **cùng loại component** cho hai ID khác nhau. Khi di chuyển `/products/12` → `/products/13`, Router có thể **giữ lại instance component** rồi cập nhật các Observable của `ActivatedRoute`.

Mẫu dễ stale:

```ts
// Dễ sai khi chỉ chụp ID một lần trong constructor/ngOnInit.
const id = this.route.snapshot.paramMap.get('id');
this.http.get('/api/products/' + id).subscribe(...);
```

`snapshot` là dữ liệu của **một thời điểm**. Khi cần phản ứng với thay đổi params trên component còn sống, hãy đọc stream `route.paramMap` hoặc Input Signal do router/parent cấp đúng cách.

### 10.1. Đừng chỉ dùng `params['id']` rồi gửi HTTP

```ts
this.route.paramMap.pipe(
  map(params => parseProductId(params.get('id')))
);
```

`ParamMap.get` có kiểu `string | null`; parser trả `number | null`. Phân biệt `null` (không hợp lệ) với ID hợp lệ giúp không gọi `GET /NaN` hoặc `GET /undefined`.

### 10.2. `distinctUntilChanged` theo ID đã chuẩn hóa

URL `/products/12?tab=summary` → `/products/12?tab=history` có thể khiến một số route/query streams phát theo hành vi cấu hình, nhưng **ID không đổi**. Nếu GET chi tiết chỉ phụ thuộc ID, ta không cần gọi lại API chỉ vì một query parameter UI tab đổi.

```ts
this.route.paramMap.pipe(
  map(params => parseProductId(params.get('id'))),
  distinctUntilChanged()
);
```

Với ID là number/null, so sánh mặc định theo giá trị là phù hợp. Nếu request thật còn phụ thuộc `locale`, `tenantId` hoặc query filters, danh tính truy vấn phải gồm đủ các trường đó — không cố tình cache theo ID trong khi nội dung server thay đổi theo param khác.

### 10.3. Params chuyển sang invalid phải được xử lý, không `filter` bỏ qua

```ts
// Dễ sai nếu cần dừng request cũ:
route.paramMap.pipe(
  map(params => parseProductId(params.get('id'))),
  filter((id): id is number => id !== null),
  switchMap(id => http.get('/api/products/' + id))
);
```

Khi ID chuyển thành `null`, `filter` loại emission đó. `switchMap` **không nhận biết lần chuyển sang invalid**, nên request cũ có thể tiếp tục và UI vẫn hiển thị dữ liệu ID trước.

Tốt hơn: để `switchMap` nhận cả ID null và trả một state `invalid`, đồng thời hủy inner của ID cũ:

```ts
route.paramMap.pipe(
  map(params => parseProductId(params.get('id'))),
  distinctUntilChanged(),
  switchMap(id =>
    id === null
      ? of({ kind: 'invalid' } as const)
      : http.get<Product>('/api/products/' + id).pipe(
          map(product => ({ kind: 'ready' as const, id, product })),
          catchError(() =>
            of({ kind: 'error' as const, id })
          )
        )
  )
);
```

**Lưu ý:** nếu route guard đã redirect mọi ID sai trước activation, component chi tiết thường không nhận ID sai qua route đó. Pipeline `invalid` vẫn hữu ích trong **cấu hình khác không redirect**, trong component nhận ID từ query params/input Signal, hoặc khi muốn test lớp tải dữ liệu độc lập với guard.

## 11. Ví dụ đầy đủ: route detail, RxJS `switchMap`, Signals và OnPush

Mục tiêu cho một trang chi tiết sản phẩm:

- URL `/products/:id` cung cấp ID.
- ID sai → UI cho biết không hợp lệ và **không gọi HTTP** nếu trang vẫn được phép mở.
- ID đúng → loading rồi ready / not-found / error.
- ID mới tới khi request cũ đang chờ → unsubscribe request cũ.
- OnPush template cập nhật qua `toSignal`, không subscribe thủ công chỉ để gán field.

### 11.1. View model có kiểu rõ

```ts
interface Product {
  id: number;
  name: string;
  price: number;
}

type ProductDetailState =
  | { kind: 'idle' }
  | { kind: 'invalid' }
  | { kind: 'loading'; id: number }
  | { kind: 'ready'; id: number; product: Product }
  | { kind: 'not-found'; id: number }
  | { kind: 'error'; id: number; message: string };
```

`invalid` nghĩa là **route input không đạt contract**; `not-found` nghĩa là **server không có resource cho ID đã qua parse**. Dù UI có thể hiển thị hai trang tương tự, test và analytics không nên coi là một.

### 11.2. Standalone component hoàn chỉnh

```ts
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, map,
  of, startWith, switchMap
} from 'rxjs';
import { parseProductId } from './product-id';

interface Product {
  id: number;
  name: string;
  price: number;
}

type ProductDetailState =
  | { kind: 'idle' }
  | { kind: 'invalid' }
  | { kind: 'loading'; id: number }
  | { kind: 'ready'; id: number; product: Product }
  | { kind: 'not-found'; id: number }
  | { kind: 'error'; id: number; message: string };

@Component({
  selector: 'app-product-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (state(); as current) {
      @switch (current.kind) {
        @case ('idle') {
          <p>Đang xác định bản ghi...</p>
        }
        @case ('invalid') {
          <p role="alert">Mã sản phẩm không hợp lệ.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải sản phẩm {{ current.id }}...</p>
        }
        @case ('ready') {
          <h1>{{ current.product.name }}</h1>
          <p>Giá: {{ current.product.price }}</p>
        }
        @case ('not-found') {
          <p>Không tìm thấy sản phẩm {{ current.id }}.</p>
        }
        @case ('error') {
          <p role="alert">{{ current.message }}</p>
        }
      }
    }
  `
})
export class ProductDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);

  private readonly state$ = this.route.paramMap.pipe(
    map(params => parseProductId(params.get('id'))),
    distinctUntilChanged(),
    switchMap(id => {
      if (id === null) {
        return of({ kind: 'invalid' } as const);
      }

      return this.http.get<Product>('/api/products/' + id).pipe(
        map(product => ({
          kind: 'ready' as const,
          id,
          product
        })),
        catchError((error: unknown) => {
          if (error instanceof HttpErrorResponse &&
              error.status === 404) {
            return of({ kind: 'not-found' as const, id });
          }

          return of({
            kind: 'error' as const,
            id,
            message: 'Không thể tải sản phẩm. Hãy thử lại.'
          });
        }),
        startWith({ kind: 'loading' as const, id })
      );
    })
  );

  readonly state = toSignal(this.state$, {
    initialValue: { kind: 'idle' } as const
  });
}
```

Giả định Angular đã cung cấp `provideHttpClient()` và API `GET /api/products/:id` trả `Product`. Đây là **phương án trang có thể tự hiển thị invalid ID**. Nếu cấu hình `productIdGuard` chuyển hướng trước activation như phần 7, nhánh `invalid` được giữ để pipeline tự bảo vệ hoặc dùng khi guard không áp dụng.

### 11.3. Diễn giải timeline A → B → invalid

```text
URL /products/12     paramMap -> 12
        |
      switchMap -> HTTP GET /12
        |
      loading 12
        |
URL /products/13     paramMap -> 13
        |
      switchMap unsubscribe HTTP /12
        |
      HTTP GET /13 -> loading 13 -> ready 13
        |
URL /products/abc    paramMap -> null
        |
      switchMap unsubscribe HTTP /13 nếu còn pending
        |
      of(invalid) -> không gọi HTTP /abc
```

`switchMap` bảo đảm subscriber không còn nhận kết quả từ inner cũ sau khi unsubscribed. Với Angular `HttpClient`, unsubscribe thường có khả năng abort request phía client; **không khẳng định backend đã dừng công việc**. Đối với GET đọc dữ liệu, hành vi “mới nhất thắng” thường phù hợp. Không bê nguyên `switchMap` vào POST thanh toán hoặc command quan trọng.

### 11.4. Vì sao `catchError` đặt trong inner?

Nếu đặt `catchError` sau toàn bộ `switchMap` và trả `of({kind:'error'})`, luồng outer `paramMap` có thể kết thúc sau lỗi GET đầu tiên: khi user chuyển ID mới, sẽ không có request tiếp.

Đặt `catchError` **bên trong** mỗi HTTP giúp một lỗi chỉ thành state lỗi cho lượt đó, còn stream paramMap vẫn tiếp tục lắng nghe route ID mới.

### 11.5. `toSignal` và vòng đời component

`toSignal` subscribe vào Observable ngay lúc Signal được tạo và mặc định dọn subscription theo injection context. Khi component bị destroy sau navigation thành công sang trang khác, subscription HTTP đang chờ được dọn. Khi cùng component được tái sử dụng với ID khác, `switchMap` xử lý hủy inner mà **không cần destroy component**.

`toSignal` chỉ giữ **state mới nhất**, không ghi lại mọi event Router. Nếu cần telemetry đầy đủ cho mọi navigation id, hãy subscribe/dispatch một event stream riêng có teardown và logging phù hợp.

## 12. Điều hướng bị hủy không đồng nghĩa đang phải xóa dữ liệu trang hiện tại

Đây là bẫy thiết kế UX dễ thấy trong một editor có `CanDeactivate`:

```text
Đang ở /edit/12
    |
Người dùng nhấn sang /products/13
    |
NavigationStart mới
    |
CanDeactivate mở dialog
    |
Người dùng chọn "Ở lại"
    |
NavigationCancel (GuardRejected)
    |
Vẫn ở /edit/12, form chưa lưu vẫn phải còn.
```

Nếu ngay `NavigationStart` bạn gọi `form.reset()` hoặc `products.set([])`, dữ liệu của editor có thể mất **trước khi guard quyết định**, dù navigation cuối cùng bị hủy.

**Quy tắc:**

- Bắt đầu navigation mới **chưa** là bằng chứng rời trang thành công.
- `NavigationCancel.GuardRejected` nghĩa là **giữ quyền sở hữu view cũ**, nên không dọn dữ liệu của trang cũ chỉ vì URL đích đã được yêu cầu.
- Dọn form/state khi component thực sự bị destroy hoặc khi nghiệp vụ đã xác nhận user bỏ thay đổi.
- Khi guard từ chối, không gửi lệnh “cancel job server” chỉ vì đã có một `NavigationCancel`; command backend là trách nhiệm riêng.

Nếu một page có polling hoặc HTTP chạy trong lúc dialog hỏi rời trang, cần quyết định có tạm dừng hay không theo nghiệp vụ. **Router cancellation không tự xác định toàn bộ lifecycle của các tác vụ này.**

## 13. Xử lý query params sai định dạng

Không chỉ path `:id`; `queryParamMap` cũng nhận input từ URL. Ví dụ `/products?page=abc` hoặc `?page=-3`.

### 13.1. Hàm parse page có fallback rõ ràng

```ts
function parsePage(raw: string | null): number {
  if (raw === null) return 1; // Không có page: mặc định trang 1.

  if (!/^[1-9]\d*$/.test(raw)) return 1;

  const value = Number(raw);
  return Number.isSafeInteger(value) ? value : 1;
}
```

`raw === null` và `raw === 'abc'` đều có thể cho ra trang 1 theo UX; nhưng nếu cần analytics/validation, hãy phân biệt **missing** với **invalid** trong kiểu kết quả:

```ts
type PageParseResult =
  | { kind: 'default'; value: 1 }
  | { kind: 'valid'; value: number }
  | { kind: 'invalid'; raw: string };

function parsePageDetailed(raw: string | null): PageParseResult {
  if (raw === null) return { kind: 'default', value: 1 };
  if (!/^[1-9]\d*$/.test(raw)) return { kind: 'invalid', raw };

  const value = Number(raw);
  return Number.isSafeInteger(value)
    ? { kind: 'valid', value }
    : { kind: 'invalid', raw };
}
```

### 13.2. Giữ URL canonical nếu sản phẩm yêu cầu

Nếu app chọn tự sửa URL `?page=abc` thành `?page=1`, hãy thực hiện bằng Router một cách có điều kiện để tránh vòng redirect:

```ts
// Chỉ minh họa thao tác khi đã xác định page thật sự invalid.
router.navigate([], {
  relativeTo: route,
  queryParams: { page: 1 },
  queryParamsHandling: 'merge',
  replaceUrl: true
});
```

`replaceUrl: true` có thể tránh thêm một bước history không cần thiết khi canonicalize URL. Nhưng gọi `navigate` liên tục từ một `effect`/`queryParamMap.subscribe` mà không kiểm URL đã đúng có thể gây lặp navigation hoặc noise `NavigationSkipped`.

### 13.3. Guard/resolver có chạy lại khi chỉ query params đổi?

Không nên mặc định rằng mọi thay đổi query param đều làm chạy lại tất cả guards/resolvers. Angular có cấu hình `runGuardsAndResolvers` cho route; giá trị mặc định/phương án cụ thể tùy loại thay đổi. Nếu việc lấy dữ liệu phụ thuộc `page`/`sort`/`filter`, hãy xác định rõ **stream hoặc config nào** làm tải lại khi chúng đổi.

Với dữ liệu được tải **trong component**, `route.queryParamMap` kết hợp `switchMap` theo normalized query có thể cho chính sách cập nhật rõ ràng hơn là trông chờ guard tự kích hoạt lại.

## 14. Resolver rỗng, lỗi và redirect: chọn kết quả có chủ đích

Resolver phù hợp khi route cần dữ liệu **trước khi activation**. Tuy nhiên, cần phân biệt ba kết quả:

1. **Phát dữ liệu rồi complete:** navigation có thể tiếp tục.
2. **Complete mà không phát giá trị:** Router có thể hủy với `NoDataFromResolver`.
3. **Throw/error:** Router có thể phát `NavigationError` nếu lỗi không được xử lý bằng cơ chế thích hợp.

Một resolver sai:

```ts
import { ResolveFn } from '@angular/router';
import { EMPTY } from 'rxjs';

export const emptyProductResolver: ResolveFn<Product> =
  () => EMPTY; // Không có item để Router nhận.
```

`EMPTY` không phải một “kết quả 404”. Nó là một Observable complete không emission. Muốn chuyển hướng, dùng API redirect phù hợp phiên bản Angular đang dùng. Ví dụ với `RedirectCommand`:

```ts
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import {
  RedirectCommand, ResolveFn, Router
} from '@angular/router';
import { catchError, of, throwError } from 'rxjs';
import { parseProductId } from './product-id';

interface Product {
  id: number;
  name: string;
}

export const productResolver: ResolveFn<Product> = (route) => {
  const http = inject(HttpClient);
  const router = inject(Router);

  const id = parseProductId(route.paramMap.get('id'));

  if (id === null) {
    return new RedirectCommand(
      router.createUrlTree(['/products'], {
        queryParams: { reason: 'invalid-id' }
      })
    );
  }

  return http.get<Product>('/api/products/' + id).pipe(
    catchError((error: unknown) => {
      if (error instanceof HttpErrorResponse &&
          error.status === 404) {
        return of(new RedirectCommand(
          router.createUrlTree(['/products/not-found'])
        ));
      }

      return throwError(() => error); // Lỗi khác theo error policy.
    })
  );
};
```

Khi cấu hình route dùng resolver này, cần tránh vừa để component tải **cùng một entity** qua HTTP nữa mà không có chủ đích, vì có thể sinh hai request. Component có thể đọc `ActivatedRoute.data` hoặc Input dữ liệu đã resolve.

**Lưu ý:** `RedirectCommand` là API Router của Angular hiện đại; khi dự án sử dụng phiên bản cũ chưa hỗ trợ redirect từ resolver, phải chọn chiến lược được phiên bản đó hỗ trợ (ví dụ xử lý 404 trong component hoặc guard thích hợp), không chép nguyên API chưa có.

### 14.1. Không chờ resolver vô hạn

Một resolver trả Observable kéo dài không hoàn tất đúng contract có thể trì hoãn navigation. Với các nguồn dài hạn như Store selector hoặc `valueChanges`, cần chọn **một giá trị cần thiết rồi kết thúc** (ví dụ `take(1)` sau khi chọn dữ liệu hợp lệ). Nhưng `take(1)` trên một nguồn chỉ phát `undefined` có thể lấy sai dữ liệu; phải định nghĩa điều kiện sẵn sàng và xử lý trường hợp thiếu/lỗi.

### 14.2. Nguyên tắc chống trùng HTTP

Nếu dữ liệu đã được resolver tải, một component thường nên đọc dữ liệu resolve thay vì `GET` thêm lần nữa trong `ngOnInit`. Nếu data layer dùng cache theo ID, nên quy định ownership/invalidation tường minh. `NavigationEnd` thành công không tự tạo cache có TTL hay refetch logic.

## 15. NgRx và route: đừng commit state ở `NavigationStart`

Trong ứng dụng có NgRx, route có thể là nguồn của `selectedProductId`. Nhưng một navigation A có thể bị guard từ chối hoặc bị B thay thế.

### 15.1. Sai lầm phổ biến

```ts
// Không nên mặc định coi URL ở NavigationStart là route đã được chấp nhận:
router.events.pipe(
  filter((e): e is NavigationStart => e instanceof NavigationStart)
).subscribe(e => {
  store.dispatch(routeSelected({ url: e.url }));
});
```

Nếu `CanDeactivate` giữ user ở editor, Store đã bị ghi URL đích trong khi Router vẫn ở URL cũ. UI có thể hiện dữ liệu trái với URL thực.

### 15.2. Chọn thời điểm state có thẩm quyền

Có thể:

- Đọc **`ActivatedRoute.paramMap`** trong component đã kích hoạt, chuyển thành ID hợp lệ và tải dữ liệu; thích hợp với state local.
- Nếu feature thực sự cần state route trong Store, dispatch trên **navigation đã hoàn tất** (ví dụ `NavigationEnd`), hoặc dùng **`@ngrx/router-store`** với selectors và action đúng giai đoạn.
- Khi có ý định navigation chưa hoàn tất, lưu như `pendingNavigation` **riêng**, không thay `currentRoute` đã được chấp nhận.

`@ngrx/router-store` cung cấp các action cho các pha như bắt đầu, điều hướng thành công, hủy và lỗi (ví dụ `routerNavigationAction`, `routerNavigatedAction`, `routerCancelAction`, `routerErrorAction`). Phải phân biệt state đang chuẩn bị với state được chấp nhận, và lưu ý cấu hình thời điểm dispatch của router-store theo dự án.

### 15.3. Hủy theo ID, không phải theo mọi action “cancel”

Nếu Store/Effect dùng route ID để tải sản phẩm, một action kết quả cần gắn đúng entity/request ID:

```ts
interface LoadProductRequest {
  productId: number;
  requestId: string;
}
```

Khi chuyển từ ID 12 sang 13, Effect có thể dùng `switchMap` cho latest selection. Reducer cũng có thể kiểm `requestId` trước khi chấp nhận response nếu request có nhiều đường cập nhật.

**Không dùng `routerCancelAction` của navigation A để xóa toàn bộ state loading của B.** Nếu state thực sự là navigation-level, so sánh ID; nếu là HTTP-level, dùng request ID hoặc chính subscription/data layer. Hai số ID không nhất thiết cùng một namespace.

### 15.4. Route guard không thay thế quyền truy cập ở server

Dù NgRx Store có role/permissions, client guard chỉ làm UX navigation. API vẫn phải xác thực user và phân quyền dữ liệu. Khi logout/chuyển tenant, cần có policy reset state/cache để dữ liệu người trước không xuất hiện ở route hợp lệ của người sau.

## 16. Kiểm thử parser và guard bằng Jasmine/RouterTestingHarness

Bài học này nên kiểm cả **kết quả function thuần**, **sự kiện Router** và **DOM/data**. Một test chỉ assert `parseProductId` không đủ chứng minh guard thực sự redirect.

### 16.1. Unit test parser: cả dữ liệu hợp lệ và đầu vào xấu

```ts
import { parseProductId } from './product-id';

describe('parseProductId', () => {
  it('chấp nhận số nguyên dương canonical', () => {
    expect(parseProductId('1')).toBe(1);
    expect(parseProductId('12')).toBe(12);
  });

  it('từ chối thiếu ID hoặc sai cú pháp', () => {
    for (const raw of [
      null, '', 'abc', '12abc', '-1',
      '0', '01', '1.5', ' 12 '
    ]) {
      expect(parseProductId(raw)).toBeNull();
    }
  });

  it('từ chối số vượt Number.MAX_SAFE_INTEGER', () => {
    expect(parseProductId('9007199254740992')).toBeNull();
  });
});
```

Test này giữ policy **không số 0 ở đầu, ID lớn hơn 0**. Nếu backend đổi contract, test phải được cập nhật có chủ đích, không sửa regex ngẫu nhiên.

### 16.2. Integration test guard redirect bằng `RouterTestingHarness`

```ts
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  Router, NavigationCancel, NavigationCancellationCode,
  provideRouter
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { productIdGuard } from './product-id.guard';

@Component({
  standalone: true,
  template: `<p>Danh sách sản phẩm</p>`
})
class ListPage {}

@Component({
  standalone: true,
  template: `<p>Chi tiết sản phẩm</p>`
})
class DetailPage {}

describe('productIdGuard', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'products', component: ListPage },
          {
            path: 'products/:id',
            component: DetailPage,
            canActivate: [productIdGuard]
          }
        ])
      ]
    });
  });

  it('redirect khi ID sai thay vì kích hoạt trang detail', async () => {
    const router = TestBed.inject(Router);
    const cancellations: NavigationCancel[] = [];
    const sub = router.events.subscribe(event => {
      if (event instanceof NavigationCancel) {
        cancellations.push(event);
      }
    });

    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/products/abc');

    expect(router.url).toBe('/products?reason=invalid-id');
    expect(harness.routeNativeElement?.textContent)
      .toContain('Danh sách sản phẩm');

    expect(cancellations.some(event =>
      event.code === NavigationCancellationCode.Redirect
    )).toBeTrue();

    sub.unsubscribe();
  });
});
```

Điều cần kiểm không chỉ là URL cuối. `NavigationCancel` mã Redirect của lượt ban đầu **có thể là một bước bình thường** dẫn tới URL hợp lệ. Test cũng khẳng định component detail không phải là view cuối.

### 16.3. Guard trả `false` giữ URL cũ

```ts
import { CanActivateFn, provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { TestBed } from '@angular/core/testing';

const alwaysBlock: CanActivateFn = () => false;

describe('guard trả false', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'products', component: ListPage },
          {
            path: 'blocked',
            component: DetailPage,
            canActivate: [alwaysBlock]
          }
        ])
      ]
    });
  });

  it('giữ lại route cũ khi guard trả false', async () => {
    const router = TestBed.inject(Router);
    const harness = await RouterTestingHarness.create();

    await harness.navigateByUrl('/products');
    const before = router.url;

    const result = await router.navigateByUrl('/blocked');

    expect(result).toBeFalse();
    expect(router.url).toBe(before);
  });
});
```

Ví dụ này tự cấu hình route `blocked` trong `provideRouter(...)` và sử dụng hai standalone component `ListPage`/`DetailPage` đã định nghĩa ở ví dụ trước. Nếu muốn kiểm thêm mã `GuardRejected`, subscribe `router.events` và assert sự kiện `NavigationCancel` có code ấy.

**Khác biệt:** guard trả `false` dừng navigation hiện tại; guard trả `UrlTree` yêu cầu redirect mới và có thể khiến Promise navigation của caller có kết quả khác tùy chuỗi điều hướng. Dùng **event + URL cuối** để khẳng định ngữ nghĩa, không chỉ một boolean Promise cho mọi tình huống.

## 17. Kiểm thử `CanDeactivate` và quyết định của người dùng

Fake dialog giúp test không dùng hộp thoại browser thật:

```ts
import {
  LEAVE_CONFIRMATION, LeaveConfirmation
} from './leave-confirmation';

const fakeDialog: LeaveConfirmation = {
  confirmDiscard: () => Promise.resolve(false)
};

TestBed.configureTestingModule({
  providers: [
    { provide: LEAVE_CONFIRMATION, useValue: fakeDialog },
    provideRouter([
      {
        path: 'edit/:id',
        component: ProductEditorComponent,
        canDeactivate: [unsavedChangesGuard]
      },
      { path: 'products', component: ListPage }
    ])
  ]
});
```

Test thực hiện:

1. Điều hướng vào `/edit/12`.
2. Đánh dấu form của `ProductEditorComponent` là dirty bằng `markAsDirty()` (hoặc nhập vào DOM).
3. Yêu cầu điều hướng tới `/products`.
4. Fake dialog trả `false`.
5. Assert Router **vẫn ở `/edit/12`**; editor không bị destroy; navigation có `GuardRejected`.
6. Đổi fake để trả `true` trong một test khác, assert navigation hoàn tất tới `/products`.

Một đoạn test minh họa đường từ chối:

```ts
it('giữ form khi user từ chối rời trang', async () => {
  const router = TestBed.inject(Router);
  const harness = await RouterTestingHarness.create();

  const editor = await harness.navigateByUrl(
    '/edit/12',
    ProductEditorComponent
  );

  editor.form.markAsDirty();

  const outcome = await router.navigateByUrl('/products');

  expect(outcome).toBeFalse();
  expect(router.url).toBe('/edit/12');
  expect(editor.form.dirty).toBeTrue();
});
```

Đoạn test giả định cấu hình providers và routes ở trên. Trong test riêng, có thể đặt spy vào `fakeDialog.confirmDiscard` và assert chỉ được gọi khi form dirty. Khi form pristine, guard nên trả `true` mà không cần mở dialog.

### 17.1. Hủy do user từ chối khác với lỗi của dialog

Nếu dialog Promise reject vì một lỗi lập trình, đó **không** là việc người dùng chọn `false`. Hãy xác định policy lỗi của dialog (ví dụ bắt lỗi thành `false` nếu muốn an toàn cho bản nháp) và test riêng; đừng âm thầm xem mọi exception là “user chủ động từ chối”.

## 18. Kiểm thử HTTP bị hủy khi ID route đổi

Dùng `HttpTestingController` để chứng minh:

- GET /12 bắt đầu.
- Chuyển sang /13 trong cùng component.
- Subscription HTTP /12 bị hủy phía client.
- GET /13 trả dữ liệu.
- State Signal và DOM hiển thị 13, không lấy kết quả cũ từ 12.

Ví dụ test có thể điều khiển luồng route:

```ts
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

describe('ProductDetailComponent theo route param', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'products/:id',
            component: ProductDetailComponent
          }
        ]),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('bỏ GET cũ khi chuyển ID trên component được tái sử dụng', async () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const harness = await RouterTestingHarness.create();

    await harness.navigateByUrl('/products/12');
    const oldReq = httpMock.expectOne('/api/products/12');

    await harness.navigateByUrl('/products/13');

    expect(oldReq.cancelled).toBeTrue();

    const newReq = httpMock.expectOne('/api/products/13');
    newReq.flush({
      id: 13,
      name: 'Sản phẩm mới',
      price: 250
    });

    harness.detectChanges();

    expect(harness.routeNativeElement?.textContent)
      .toContain('Sản phẩm mới');

    httpMock.verify();
  });
});
```

Test này dùng route **không gắn guard** để kiểm riêng pipeline `invalid/ready` ở component. Nếu muốn kiểm guard, dùng suite phần 16.2. Tách test theo mục tiêu giúp khi thất bại có thể biết lỗi thuộc parsing/Router hay data loading.

### 18.1. Test ID invalid không gọi HTTP

```ts
it('không GET khi ID sai định dạng', async () => {
  const httpMock = TestBed.inject(HttpTestingController);
  const harness = await RouterTestingHarness.create();

  await harness.navigateByUrl('/products/abc');
  harness.detectChanges();

  expect(harness.routeNativeElement?.textContent)
    .toContain('Mã sản phẩm không hợp lệ.');

  httpMock.expectNone(req =>
    req.url.startsWith('/api/products/')
  );
  httpMock.verify();
});
```

Một test chỉ nhìn câu “invalid” chưa đủ nếu component đồng thời đã gửi request `/api/products/NaN`. `expectNone` chứng minh không có request HTTP do ID lỗi.

### 18.2. Test 404 khác invalid

```ts
it('ID hợp lệ nhưng server 404 thì hiển thị not-found', async () => {
  const httpMock = TestBed.inject(HttpTestingController);
  const harness = await RouterTestingHarness.create();

  await harness.navigateByUrl('/products/12');

  const req = httpMock.expectOne('/api/products/12');
  req.flush(
    { message: 'Not found' },
    { status: 404, statusText: 'Not Found' }
  );

  harness.detectChanges();

  expect(harness.routeNativeElement?.textContent)
    .toContain('Không tìm thấy sản phẩm 12.');

  httpMock.verify();
});
```

Ở đây **GET đã chạy** vì ID đúng định dạng; lỗi là dữ liệu server không tồn tại, không phải Router bị từ chối vì URL sai cú pháp.

### 18.3. Test quyền sở hữu subscription

Nếu component bị destroy khi GET còn chờ, `toSignal` mặc định dọn subscription theo injection context. Có thể viết test điều hướng khỏi detail tới list rồi assert `oldReq.cancelled` và không còn updates. Ngược lại, nếu guard ngăn rời, component **không bị destroy** nên không được kỳ vọng mọi request đang chạy của trang cũ tự hủy chỉ vì có `NavigationStart`.

## 19. Test resolver hoàn tất rỗng và lỗi navigation

Một test cần bao phủ các pha **sau guard nhưng trước activation**:

```ts
import { ResolveFn } from '@angular/router';
import { EMPTY } from 'rxjs';

const noDataResolver: ResolveFn<string> = () => EMPTY;

// Route minh họa:
// {
//   path: 'needs-data',
//   component: DetailPage,
//   resolve: { item: noDataResolver }
// }
```

Khi chuyển từ route đang hoạt động tới `needs-data`, resolver complete không có emission có thể tạo `NavigationCancel` mã `NoDataFromResolver`. Kiểm tra:

```ts
const observed: NavigationCancel[] = [];
const sub = router.events.subscribe(event => {
  if (event instanceof NavigationCancel) observed.push(event);
});

const ok = await router.navigateByUrl('/needs-data');

expect(ok).toBeFalse();
expect(observed.some(event =>
  event.code === NavigationCancellationCode.NoDataFromResolver
)).toBeTrue();

sub.unsubscribe();
```

Đoạn này giả định `needs-data` đã được cấu hình trong Router test và có route trước đó để giữ URL khi navigation bị hủy.

Với resolver **throw error**, test riêng một `NavigationError` hoặc cơ chế handler của dự án. Đừng dùng một test 404 trong component để kiểm `NavigationError`: hai lỗi xuất hiện ở **hai thời điểm khác nhau** của quy trình.

## 20. Những lỗi triển khai thường gặp

| Triệu chứng / code | Nguyên nhân | Hướng sửa |
|---|---|---|
| Mọi `NavigationCancel` đều hiện toast “Lỗi” | Redirect, superseded, guard reject bị gộp | Phân loại bằng `NavigationCancellationCode` |
| `NavigationSkipped` bị báo lỗi không có quyền | Skipped khác guard rejection | Xử lý theo `NavigationSkippedCode` và UX riêng |
| Spinner navigation B biến mất khi A bị hủy | Boolean chung, không so sánh `id` | Giữ navigation ID hiện hành |
| Router `NavigationEnd` nhưng trang vẫn loading | HTTP tải data là tác vụ khác | State HTTP riêng |
| Form mất dữ liệu dù user chọn ở lại | Reset form ngay tại `NavigationStart` | Chỉ cleanup sau khi thật sự rời/confirm |
| Guard `router.navigate(...)` rồi return false | Điều hướng side effect trong guard | Return `UrlTree`/`RedirectCommand` |
| `CanMatch=false` được coi như `CanActivate=false` | Router có thể tiếp tục thử route khác | Chọn guard đúng ngữ nghĩa |
| `/products/not-found` rơi vào `:id` | Thứ tự route tĩnh/động | Đặt route tĩnh trước route động |
| `Number('abc')` thành `NaN` được dùng làm ID | Thiếu validate format và phạm vi | Parser thuần, `Number.isSafeInteger` |
| `Number('')` thành 0 rồi API nhận ID 0 | Không phân biệt thiếu với số 0 | Kiểm raw trước khi Number |
| `paramMap.get('id')` bị ép `as number` | Type assertion không biến string ở runtime | Parse + validate |
| Component dùng `snapshot` ở lần khởi tạo duy nhất | Instance được Router tái sử dụng | `route.paramMap` stream hoặc Input Signal |
| `filter(id => id !== null)` trước `switchMap` | Mất sự kiện invalid nên không dừng GET cũ | Cho null vào `switchMap`, trả invalid state |
| `catchError` ngoài toàn pipeline route | Một HTTP error làm stream route ngừng lắng nghe | Đặt `catchError` trong inner |
| Resolver trả `EMPTY` để “không tìm thấy” | Có thể gây `NoDataFromResolver` | Return data/error/redirect có contract rõ |
| Component load data đã được resolver load | GET trùng, hai owner dữ liệu | Chọn resolver hoặc component data owner |
| `form.pending` bị xem là navigation pending | Validation và Router là hai hệ thống | State riêng |
| Dispatch routeSelected từ `NavigationStart` | Guard có thể từ chối, Store sai URL hiện tại | Dùng activation/NavigationEnd, phân biệt pending |
| Unsubscribe HTTP bị xem như rollback POST | Client dừng quan sát ≠ server dừng nghiệp vụ | Concurrency, idempotency, contract backend |
| Test chỉ kiểm URL cuối, không kiểm events | Không phân biệt redirect và blocked | Assert `NavigationCancel.code` nếu quan trọng |
| Test chỉ kiểm DOM invalid, không kiểm network | Có thể đã gửi `GET /NaN` | `HttpTestingController.expectNone` |
| Không teardown Router events subscription | Listener sống qua nhiều màn hình | `takeUntilDestroyed` theo owner |

### Hướng chẩn đoán có thứ tự

```text
Người dùng bấm link nhưng không đến trang mong muốn
                      |
         Có NavigationStart không?
               /                \
             Không               Có
              |                   |
        URL/link config?   Sự kiện kết thúc nào?
                              |
              +---------------+----------------+
              |               |                |
        NavigationCancel  NavigationError  NavigationSkipped
              |               |                |
       Kiểm code/guard    Exception/loader   Same URL/URL policy
              |
      GuardRejected? Redirect? Superseded?
              |
      Route hiện tại có thực sự đổi không?
              |
      Nếu route thành công nhưng data sai:
        ActivatedRoute.paramMap -> parse ID
        -> switchMap/HTTP -> data state -> DOM
```

Không thêm `detectChanges()`, `setTimeout` hoặc `location.reload()` ngay khi thấy UI sai. Trước tiên tìm đúng **tầng có trạng thái không hợp lệ**.

## 21. Bài tập thực hành

### Bài A — Hủy do guard hay redirect?

Một user đang ở `/edit/12`, form có thay đổi chưa lưu. Họ bấm `/products/13` nhưng chọn “Ở lại”. Một user khác gõ `/products/abc` và được đưa về `/products?reason=invalid-id`.

1. Trường hợp nào phù hợp với guard trả `false`?
2. Trường hợp nào phù hợp với guard trả `UrlTree`?
3. Vì sao cả hai có thể có `NavigationCancel` nhưng không phải “lỗi Router”?
4. Có nên xóa form đang sửa khi xuất hiện `NavigationStart` không?

<details>
<summary>Đáp án bài A</summary>

1. Với form chưa lưu, `CanDeactivate` trả `false` khi user chọn “Ở lại”; navigation bị hủy với ý nghĩa `GuardRejected`.
2. Với ID sai, `CanActivate` trả `UrlTree` về danh sách; navigation ban đầu được hủy để redirect, nên mã `Redirect` là bình thường.
3. Cả hai là **kết quả được thiết kế**: bảo vệ bản nháp hoặc đưa user tới URL hợp lệ. Không phải mỗi `NavigationCancel` đều do exception.
4. **Không.** Khi guard từ chối, component editor vẫn còn hoạt động và dữ liệu bản nháp phải được giữ. Cleanup chỉ sau khi rời trang thực sự hoặc theo lệnh bỏ thay đổi được xác nhận.

</details>

### Bài B — Kiểm tham số URL

Giả sử `:id` chỉ chấp nhận số nguyên dương canonical, không số 0 đứng đầu. Dự đoán kết quả:

```ts
parseProductId('12');
parseProductId('012');
parseProductId('0');
parseProductId('12x');
parseProductId('');
parseProductId('9007199254740992');
```

Sau đó trả lời: nếu `/products/12` trả HTTP 404, đó là ID sai cú pháp hay “đúng cú pháp nhưng không tìm thấy”?

<details>
<summary>Đáp án bài B</summary>

Kết quả lần lượt: **`12`, `null`, `null`, `null`, `null`, `null`**. Regex kiểm cú pháp canonical và `Number.isSafeInteger` kiểm giới hạn số nguyên an toàn.

HTTP 404 từ `/products/12` xảy ra **sau khi ID đã hợp lệ về cú pháp**. Nó biểu thị không tìm thấy dữ liệu (hoặc chính sách backend cố ý che giấu quyền), không phải lỗi parse ID. UI/router phải xử lý theo đúng contract của API.

</details>

### Bài C — Request cũ khi route params đổi

Một component đang tải `GET /api/products/12`. Router cập nhật cùng instance sang `/products/13`, sau đó tới URL có ID không hợp lệ. Code đang dùng:

```ts
route.paramMap.pipe(
  map(params => parseProductId(params.get('id'))),
  filter((id): id is number => id !== null),
  switchMap(id => http.get<Product>('/api/products/' + id))
);
```

1. Vì sao `filter` có thể làm sai hành vi khi ID đổi thành invalid?
2. Hãy sửa để ID null làm hủy inner cũ và không gửi HTTP.
3. `takeUntilDestroyed` có thay thế `switchMap` khi component được tái sử dụng không?

<details>
<summary>Đáp án bài C</summary>

1. `filter` loại emission null nên `switchMap` không nhận sự kiện này để unsubscribe inner HTTP đang chạy; kết quả cũ có thể tiếp tục được gửi tới consumer.
2. Để `switchMap` nhận cả null và trả `of({kind:'invalid'})` khi null; với ID number thì gọi HTTP rồi map thành state `ready` và catchError thành `error/not-found`.
3. **Không.** `takeUntilDestroyed` chỉ chạy khi owner bị destroy. Khi chuyển `/products/12` sang `/products/13` mà component vẫn được tái sử dụng, `switchMap` mới phụ trách hủy request cũ theo **ID mới**.

</details>

### Bài D — State navigation bị race

Giả sử:

```text
t0: NavigationStart(id=41, url='/products/12')
t1: NavigationStart(id=42, url='/products/13')
t2: NavigationCancel(id=41, code=SupersededByNewNavigation)
t3: NavigationEnd(id=42)
```

Một service dùng `isNavigating=true` khi Start và `false` khi Cancel/End. Trả lời:

1. Tại `t2`, boolean sẽ thế nào? Đúng hay sai?
2. State tối thiểu cần giữ gì?
3. Khi nhận cancel ID 41, có nên xóa trạng thái đang điều hướng ID 42 không?
4. Nếu ID 42 đã NavigationEnd nhưng GET /13 còn pending, spinner nào nên tiếp tục?

<details>
<summary>Đáp án bài D</summary>

1. Boolean bị đặt **false** tại `t2` — **sai** vì navigation ID 42 vẫn đang hoạt động.
2. Giữ ít nhất `{kind:'navigating', id: 42, url:'/products/13'}`; event kết thúc chỉ cập nhật state nếu `event.id === current.id`.
3. **Không.** ID 41 đã lỗi thời; nó không có quyền ghi state của ID 42.
4. Spinner **Router** có thể tắt vì navigation thành công, nhưng spinner **dữ liệu GET /13** vẫn cần hiển thị đến khi request ra `ready/error/not-found`. Hai trạng thái thuộc hai tác vụ khác nhau.

</details>

## 22. Checklist xử lý navigation và tham số an toàn

- [ ] Đã phân biệt **Router state**, **data loading state** và **form/command state**?
- [ ] Có hiểu `NavigationEnd` không tự chứng minh HTTP sau activation đã thành công?
- [ ] Đã phân biệt `NavigationCancel`, `NavigationError` và `NavigationSkipped`?
- [ ] Có đọc `NavigationCancellationCode` thay vì suy lỗi từ `reason` string?
- [ ] Với `Redirect`/`SupersededByNewNavigation`, có tránh báo lỗi không cần thiết?
- [ ] Nếu theo dõi loading navigation, đã giữ `navigation.id` để tránh event cũ ghi trạng thái mới?
- [ ] Guard xác thực route param có trả `UrlTree` hoặc `RedirectCommand` khi cần redirect, thay vì tự `navigate` rồi `false`?
- [ ] `CanMatch` và `CanActivate` có được chọn đúng ngữ nghĩa?
- [ ] `CanDeactivate` có bảo vệ form chưa lưu và giữ editor khi user từ chối rời?
- [ ] Có tránh reset form/chuyển current entity chỉ vì `NavigationStart` khi guard chưa quyết định?
- [ ] Parser ID có kiểm format, null, số âm/0, `NaN`, số lớn, ký tự dư theo contract domain?
- [ ] URL sai cú pháp có được phân biệt với ID hợp lệ nhưng HTTP trả 404/403?
- [ ] Routes tĩnh như `products/not-found` có được đặt trước `products/:id` nếu cần?
- [ ] Component được tái sử dụng có lắng nghe `ActivatedRoute.paramMap` thay vì chụp snapshot một lần?
- [ ] Khi ID đổi sang null/invalid, có để `switchMap` nhận sự kiện này thay vì `filter` bỏ?
- [ ] `catchError` cho GET có nằm trong inner để route param stream tiếp tục hoạt động?
- [ ] Khi GET cũ bị unsubscribe, có phân biệt cancel phía client và việc server đã thực hiện?
- [ ] Nếu dùng resolver, có tránh trả `EMPTY` ngoài ý muốn tạo `NoDataFromResolver`?
- [ ] Nếu resolver đã tải entity, component có tránh GET trùng thiếu chủ đích?
- [ ] Query params thay đổi có kích hoạt đúng data refresh/guard config mà ứng dụng muốn?
- [ ] Khi dùng NgRx, state route đã commit dựa trên navigation hoàn tất, không phải mọi `NavigationStart`?
- [ ] `Router.events` subscription có owner/`takeUntilDestroyed` phù hợp?
- [ ] OnPush template có đọc Signals/AsyncPipe thay vì một property được gán ngầm?
- [ ] Đã test parser, redirect, guard reject, cancellation code, HTTP abort, invalid no-GET và 404?
- [ ] Đã test form bị giữ khi user chọn “Ở lại”, cũng như navigation ID A/B đến chồng lấn?

**Ghi nhớ:** `NavigationCancel` cho biết một lượt điều hướng **không hoàn tất**, nhưng **mã hủy** mới giải thích đó là guard từ chối, redirect hay navigation mới thay thế. `NavigationError` là đường lỗi, còn `NavigationSkipped` không tự là lỗi. Tham số URL cần được **parse và validate đúng domain** trước khi gọi API; route ID sai khác với HTTP 404. Trong component được tái sử dụng, `ActivatedRoute.paramMap → switchMap → toSignal/AsyncPipe` giúp chỉ hiển thị dữ liệu của ID còn hiệu lực. Khi kết hợp Signals, RxJS và NgRx, hãy để **navigation ID**, **request ID** và **state đã commit** có chủ sở hữu riêng — điều hướng bị hủy không được làm mất bản nháp hoặc ghi đè trạng thái của lượt mới.

---

### Tài liệu tham khảo

- [Angular — Router lifecycle and events](https://angular.dev/guide/routing/lifecycle-and-events): thứ tự sự kiện Router và cách quan sát `Router.events`.
- [Angular — NavigationCancel](https://angular.dev/api/router/NavigationCancel) và [NavigationCancellationCode](https://angular.dev/api/router/NavigationCancellationCode): mã nguyên nhân hủy navigation.
- [Angular — NavigationSkipped](https://angular.dev/api/router/NavigationSkipped) và [NavigationSkippedCode](https://angular.dev/api/router/NavigationSkippedCode): yêu cầu điều hướng bị bỏ qua.
- [Angular — Route guards](https://angular.dev/guide/routing/route-guards): `CanActivate`, `CanDeactivate`, `CanMatch`, redirect bằng `UrlTree`/`RedirectCommand`.
- [Angular — Data resolvers](https://angular.dev/guide/routing/data-resolvers): giải quyết dữ liệu trước activation, redirect, xử lý lỗi.
- [Angular — ActivatedRoute](https://angular.dev/api/router/ActivatedRoute): `paramMap`, `queryParamMap` và `snapshot`.
- [Angular — Testing routing and navigation](https://angular.dev/guide/routing/testing): `RouterTestingHarness` và `provideRouter`.
- [Angular — HttpTestingController](https://angular.dev/guide/http/testing): kiểm HTTP/no request/cancellation ở phía client.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `takeUntilDestroyed` và vòng đời subscription.
- [NgRx — Router Store](https://ngrx.io/guide/router-store): đồng bộ Router và Store theo action/selector phù hợp.
