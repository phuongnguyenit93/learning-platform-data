# Đánh giá hành vi trong cấu hình zoneless theo phiên bản dự án

Một component Angular có thể chạy đúng khi dùng ZoneJS nhưng ngừng cập nhật giao diện sau khi chuyển sang **zoneless**: HTTP vẫn trả response, callback `subscribe()` vẫn chạy, trường TypeScript đã thay đổi, song DOM không hiển thị giá trị mới. Điều đó không đồng nghĩa RxJS bị hỏng. Nó cho thấy ứng dụng đang dựa vào một **cơ chế thông báo change detection** không còn có hiệu lực trong cấu hình mới.

Bài thuộc chương **RxJS trong Angular** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Chủ đề bài này là **đánh giá hành vi trong cấu hình zoneless theo phiên bản dự án**: xác định đúng version/API đang sử dụng, tìm đường thông báo cho Angular khi state đổi, thiết kế pipeline có vòng đời rõ ràng và kiểm thử không vô tình che lỗi bằng việc ép render.

> **Giới hạn ngữ cảnh:** không có dữ liệu phiên bản `@angular/core`, cấu hình bootstrap hay polyfills của một dự án cụ thể được cung cấp. Những ví dụ dưới đây là các nhánh **để đối chiếu với dự án thực tế**, không phải khẳng định dự án đang dùng Angular v18, v20 hay v22. API thực tế phải được xác nhận theo phiên bản package đã cài và cấu hình khởi động.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **ZoneJS**, **zoneless change detection**, **OnPush/Eager** và **RxJS**; giải thích vì sao chúng không phải cùng một khái niệm.
2. Đối chiếu cách bật zoneless ở Angular v18–19, v20, v21 và v22; không sao chép tên provider giữa các major version.
3. Kiểm tra phiên bản dự án, providers, polyfills, test environment và cách ứng dụng được bootstrap trước khi kết luận “đang zoneless”.
4. Xác định notification hợp lệ làm Angular lên lịch cập nhật view: `AsyncPipe`, Signal đọc trong template, `ChangeDetectorRef.markForCheck()`, listener được Angular bind, cập nhật input theo API framework.
5. Phát hiện phản ví dụ “`subscribe` đổi plain field nhưng không có notification”; sửa bằng Observable + `AsyncPipe`, `toSignal` hoặc `markForCheck` có quản lý vòng đời.
6. Phân biệt hủy subscription HTTP do `switchMap` với việc thông báo render khi state thay đổi; xử lý programmatic Reactive Forms, code thư viện ngoài Angular và SSR.
7. Viết unit test chạy theo cơ chế scheduling tự nhiên với `fixture.whenStable()`, tránh chỉ dùng `fixture.detectChanges()` che khuyết điểm về thông báo thay đổi.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Nó giải quyết vấn đề gì? | Không bảo đảm điều gì? |
| --- | --- | --- |
| **RxJS Observable** | Phát giá trị, lỗi, hoàn tất; kết hợp, lọc và hủy luồng | Bản thân `next` không nói cho Angular rằng một field thường trong component đã đổi |
| **ZoneJS / zone-based scheduler** | Theo dõi một số tác vụ bất đồng bộ đã patch để hỗ trợ lập lịch đồng bộ giao diện | Không thay cho state đúng hoặc bảo đảm mọi API đều được patch; `OnPush` vẫn có quy tắc dirty riêng |
| **Zoneless change detection** | Angular lên lịch thay đổi theo notification từ API Angular thay vì dựa vào ZoneJS để phát hiện tác vụ | Không tự chạy change detection sau mọi `setTimeout`, `Promise.then` hoặc mọi callback `subscribe` |
| **`OnPush` / `Eager`** | Quyết định **view nào được kiểm tra** khi Angular đã tiến hành đồng bộ giao diện | Không phải công tắc bật/tắt ZoneJS hay API thay thế provider zoneless |

Trong chế độ ZoneJS, framework có thể được báo về sự kết thúc của các tác vụ bất đồng bộ do ZoneJS theo dõi rồi thực hiện một lượt change detection. Với zoneless, ứng dụng cần những **thông báo có ý nghĩa** như “Signal mà template đang đọc đã đổi”, “`AsyncPipe` có `next` mới”, “Angular xử lý một template event”, hoặc “component được `markForCheck`”.

Do đó, câu đúng không phải “zoneless tắt tự động change detection”, mà là: **cơ chế quyết định khi nào cần kiểm tra thay đổi và view nào cần cập nhật khác với cách dựa trên ZoneJS**.

### 2.1. Luồng giá trị và luồng thông báo render

```text
HTTP / WebSocket / Subject
        |
        v
  Observable next(value)
        |
        +--> AsyncPipe --> markForCheck --> Angular render
        |
        +--> toSignal --> Signal đọc trong template --> Angular render
        |
        +--> subscribe --> plainField = value
                               |
                               +-- KHÔNG mặc định thông báo Angular
                                   trong cấu hình zoneless.
```

`Observable` và `Subscription` có thể hoàn toàn đúng về mặt RxJS trong cả ba nhánh. Chỉ hai nhánh đầu đã nối rõ dữ liệu tới cơ chế Angular nhận biết thay đổi. Nhánh cuối cần một bước notification bổ sung nếu plain field là dữ liệu của template.

## 3. Ma trận phiên bản: không áp dụng một snippet cho mọi Angular

Tại thời điểm biên soạn **16/12/2026**, đối chiếu tài liệu Angular chính thức cho thấy các mốc chính:

| Phiên bản Angular | Cách đánh giá/bật zoneless | Trạng thái/tính chất cần lưu ý | Change detection mặc định cần kiểm tra |
| --- | --- | --- | --- |
| **v18** | `provideExperimentalZonelessChangeDetection()` | Tính năng thử nghiệm; API/hành vi có thể thay đổi ở bản vá | `Default` (CheckAlways), `OnPush` là tùy chọn |
| **v19** | `provideExperimentalZonelessChangeDetection()` | Vẫn thuộc nhóm experimental theo tài liệu v19 | `Default`, có thể chọn `OnPush` |
| **v20.0–v20.1** | `provideZonelessChangeDetection()` | API đã dùng tên mới nhưng chưa đạt mốc stable v20.2 | `Default`, có thể chọn `OnPush` |
| **v20.2+** | `provideZonelessChangeDetection()` | Provider được đánh dấu **stable từ v20.2** | `Default`, có thể chọn `OnPush` |
| **v21** | **Zoneless mặc định**; không phải thêm provider chỉ để bật | `provideZoneChangeDetection()` có thể cấu hình ngược về zone-based | `Default`, `OnPush` vẫn tùy chọn |
| **v22** | **Zoneless mặc định** | Cần xác nhận cấu hình nếu app nâng cấp từ version cũ | **`OnPush` mặc định cho component mới**; `Eager` là tên rõ nghĩa của chiến lược kiểm tra háo hức trước đây, `Default` là alias deprecated |

**Điểm quan trọng nhất về v22:** **zoneless mặc định từ v21** và **OnPush mặc định từ v22** là **hai thay đổi ở hai thời điểm khác nhau**. Một ứng dụng được nâng cấp có thể giữ chiến lược cũ nhờ migration/metadata được cập nhật. Không suy luận rằng “dự án Angular 22 thì mọi component cũ đều OnPush”.

Tài liệu tham khảo phiên bản:
- [Hướng dẫn zoneless hiện hành](https://angular.dev/guide/zoneless).
- [API `provideZonelessChangeDetection`](https://angular.dev/api/core/provideZonelessChangeDetection).
- [Hướng dẫn zoneless Angular v18](https://v18.angular.dev/guide/experimental/zoneless/).
- [Hướng dẫn zoneless Angular v19](https://v19.angular.dev/guide/experimental/zoneless).
- [Cấu hình change detection component hiện hành](https://angular.dev/guide/components/advanced-configuration).
- [Bảng tương thích phiên bản Angular](https://angular.dev/reference/versions).

Hướng dẫn hiện hành mô tả **Angular v21+ zoneless là mặc định**, và API `provideZonelessChangeDetection()` ổn định từ v20.2. Khi phiên bản được nâng cấp trong tương lai, phải đọc **tài liệu theo đúng version dự án**, không chỉ dựa vào bài học này.

### 3.1. Ví dụ cấu hình theo từng nhánh phiên bản

**Angular v18–19, chỉ khi version đã cài hỗ trợ experimental provider:**

```ts
import { bootstrapApplication } from '@angular/platform-browser';
import {
  provideExperimentalZonelessChangeDetection
} from '@angular/core';

bootstrapApplication(AppComponent, {
  providers: [
    provideExperimentalZonelessChangeDetection()
  ]
});
```

**Angular v20, đặc biệt v20.2+, dùng provider ổn định:**

```ts
import { bootstrapApplication } from '@angular/platform-browser';
import { provideZonelessChangeDetection } from '@angular/core';

bootstrapApplication(AppComponent, {
  providers: [
    provideZonelessChangeDetection()
  ]
});
```

**Angular v21–22:** theo mặc định không cần thêm provider chỉ để kích hoạt zoneless.

```ts
import { bootstrapApplication } from '@angular/platform-browser';

bootstrapApplication(AppComponent, {
  providers: [
    // Các provider ứng dụng khác ở đây.
  ]
});
```

Đây là các **đoạn minh họa độc lập**, không phải ba provider được sử dụng đồng thời. Trong app dùng NgModule, provider cũng có thể cấu hình ở phạm vi bootstrap/module tương ứng theo tài liệu của version đó.

Nếu ứng dụng v21+ có `provideZoneChangeDetection()` trong cấu hình bootstrap, nó có thể **chủ động sử dụng change detection dựa trên ZoneJS** thay vì mặc định zoneless. Việc có `zone.js` trong dependency hoặc trang web **không đủ kết luận** Angular scheduler đang dùng ZoneJS, vì chính sách có thể do provider quyết định.

### 3.2. Thay đổi `OnPush` trong v22 không chỉ là đổi cú pháp

```ts
import {
  ChangeDetectionStrategy,
  Component
} from '@angular/core';

// Minh họa v22: không khai báo strategy -> OnPush mặc định
// cho component mới theo cấu hình mặc định của phiên bản.
@Component({
  selector: 'app-status',
  standalone: true,
  template: '<p>Trạng thái đang hoạt động</p>'
})
export class StatusComponent {}
```

Nếu một component thực sự cần hành vi kiểm tra eager:

```ts
@Component({
  selector: 'app-eager-status',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.Eager,
  template: '<p>Legacy eager component</p>'
})
export class EagerStatusComponent {}
```

`ChangeDetectionStrategy.Eager` là tên trong API mới; dùng trong project v18–21 có thể không biên dịch nếu version chưa có tên đó. Trong code cũ, `ChangeDetectionStrategy.Default` biểu diễn hành vi tương tự nhưng trong tài liệu API hiện hành nó là alias deprecated. **Eager vẫn cần notification để scheduler zoneless biết khi nào cần đi qua cây view**, chứ không làm ứng dụng quay lại ZoneJS.

## 4. Checklist xác minh dự án thực tế trước khi kết luận

Không nên sửa cấu hình hoặc thử migration chỉ dựa trên tên file. Một quy trình đánh giá theo thứ tự:

1. **Xác nhận installed version:** kiểm tra `@angular/core`, `@angular/common`, `@angular/cli` và RxJS trong dependencies/lockfile. Version trong `package.json` dạng caret có thể khác bản thực tế đang cài.
2. **Xem nơi bootstrap:** `main.ts`, `app.config.ts`, providers của `bootstrapApplication`, hoặc `AppModule` đối với cấu hình NgModule.
3. **Xác nhận provider:** có `provideExperimentalZonelessChangeDetection`, `provideZonelessChangeDetection`, hay `provideZoneChangeDetection`? Chúng được import từ API nào tương ứng version?
4. **Kiểm tra polyfills:** `angular.json` cho cả build/test targets, file polyfills riêng và bất kỳ import `zone.js`/`zone.js/testing` nào. Tồn tại ZoneJS chưa đủ kết luận scheduler; nhưng để tối ưu bundle zoneless, tài liệu khuyên loại ZoneJS không cần thiết.
5. **Kiểm tra change detection metadata:** version v22 có thể tạo component mới theo OnPush, nhưng component cũ/nâng cấp có thể có `Eager`, `Default` hoặc `OnPush` được khai báo rõ.
6. **Xác nhận test runner và cấu hình test:** `TestBed`, setup file, polyfills và providers có thể khác runtime production.
7. **Chọn một case phát xạ bất đồng bộ có test:** HTTP, timer, form valueChanges, NgRx selector; quan sát DOM **sau notification tự nhiên**, không chỉ sau `detectChanges()`.
8. **Ghi lại kết luận:** phiên bản, provider thực tế, zone.js có được nạp, hành vi test và các component chưa tương thích.

Các lệnh sau là **gợi ý kiểm tra khi người phát triển được phép chạy trong dự án**, không phải lệnh đã được thực thi cho module học này:

```bash
npm ls @angular/core @angular/common @angular/cli rxjs
npx ng version
```

Với monorepo, nhiều ứng dụng hoặc microfrontend, phải xác minh **đúng application target đang chạy**. Một app có thể zoneless và app khác vẫn zone-based ngay trên cùng trang; không suy luận toàn repository từ một provider duy nhất.

## 5. Angular nhận notification từ đâu khi zoneless?

Các cơ chế mà tài liệu Angular mô tả bao gồm:

| Nguồn notification | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `ChangeDetectorRef.markForCheck()` | Subscriber gán plain field rồi đánh dấu view | Yêu cầu Angular xem xét view cần cập nhật |
| `AsyncPipe` | `vm$ | async` nhận `next` mới | Pipe tự gọi cơ chế đánh dấu kiểm tra |
| Signal được đọc trong template | `count()` thay bằng `count.set(n)` | Angular theo dõi dependency của template và lên lịch cập nhật |
| Listener template/host do Angular đăng ký | `(click)="increment()"` | Khi callback event được xử lý, Angular có notification phù hợp |
| `ComponentRef.setInput(...)` | Thay input của component được tạo động | Thông báo input mới cho Angular |
| Gắn view đã được đánh dấu dirty hoặc tháo view | Thao tác framework quản lý view | Thay đổi cấu trúc/độ bẩn view được biết đến |

Những điều **không nên coi mặc định là notification** trong zoneless:

- Callback từ `setTimeout`, `setInterval` hoặc `Promise.then` chỉ viết vào một plain field.
- Một `Subject.next(...)` được gọi ở service nếu component chỉ tự gán `this.value = result`.
- Callback từ WebSocket hoặc thư viện bên ngoài không đi qua cơ chế signal/pipe/markForCheck.
- Lời gọi `NgZone.run(...)` được dùng như “bùa sửa render” mà không có notification Angular tương ứng.
- `form.patchValue(...)` do code gọi rồi mong mọi binding về trạng thái form được Angular tự lên lịch render (xem mục Reactive Forms).

**Zoneless không cấm dùng RxJS hoặc ZoneJS có mặt trên trang.** Vấn đề là **đường đi từ emission tới thông báo render**.

### 5.1. Tại sao dùng `AsyncPipe` thường đúng ngay?

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component
} from '@angular/core';
import { interval, map } from 'rxjs';

@Component({
  selector: 'app-clock',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: '<p>Tick: {{ ticks$ | async }}</p>'
})
export class ClockComponent {
  readonly ticks$ = interval(1000).pipe(
    map(index => index + 1)
  );
}
```

Khi `interval` phát `next`, `AsyncPipe` nhận giá trị và đánh dấu view để Angular cập nhật, dù không cần ZoneJS nhận diện timer. Khi view bị phá hủy, pipe unsubscribe và teardown timer của subscription. Trong v22, `OnPush` có thể là mặc định nhưng khai báo rõ giúp đoạn minh họa dễ mang sang các version trước.

### 5.2. Signal giúp kết nối RxJS với template ra sao?

```ts
import {
  ChangeDetectionStrategy,
  Component,
  signal
} from '@angular/core';

@Component({
  selector: 'app-count',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: '<p>Count: {{ count() }}</p>'
})
export class CountComponent {
  readonly count = signal(0);

  incrementLater(): void {
    setTimeout(() => {
      this.count.update(value => value + 1);
    }, 300);
  }
}
```

`setTimeout` tự nó không còn là notification Angular, nhưng **cập nhật Signal mà template đang đọc** là đường thông báo hợp lệ. Khi phương thức được gọi, DOM có thể được cập nhật sau lượt synchronization được lên lịch. Không cần gọi `detectChanges()` thủ công chỉ vì callback nằm trong timer.

## 6. Phản ví dụ kinh điển: `subscribe()` cập nhật field thường

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';

@Component({
  selector: 'app-profile',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: '<p>{{ displayName }}</p>'
})
export class ProfileComponent {
  private readonly api = inject(ProfileApi);
  displayName = 'Đang tải...';

  ngOnInit(): void {
    this.api.loadProfile().subscribe(profile => {
      this.displayName = profile.displayName;
    });
  }
}
```

Giả định `ProfileApi.loadProfile()` trả `Observable<Profile>` với một response HTTP. Dữ liệu **đã được gán** nhưng callback chỉ thay plain field. Trong cấu hình zoneless, không có notification rõ ràng để Angular biết rằng view này cần kiểm tra lại. `OnPush` càng làm triệu chứng dễ thấy, nhưng việc đổi sang Eager/Default không phải chữa đúng gốc.

### 6.1. Sửa bằng `AsyncPipe` (ưu tiên nếu chỉ hiển thị)

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import {
  catchError,
  map,
  of,
  startWith
} from 'rxjs';

type ProfileVm =
  | { kind: 'loading' }
  | { kind: 'ready'; displayName: string }
  | { kind: 'error' };

@Component({
  selector: 'app-profile',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as vm) {
      @if (vm.kind === 'loading') {
        <p>Đang tải hồ sơ...</p>
      } @else if (vm.kind === 'ready') {
        <p>{{ vm.displayName }}</p>
      } @else {
        <p role="alert">Không thể tải hồ sơ.</p>
      }
    }
  `
})
export class ProfileComponent {
  private readonly api = inject(ProfileApi);

  readonly vm$ = this.api.loadProfile().pipe(
    map(profile => ({
      kind: 'ready' as const,
      displayName: profile.displayName
    })),
    catchError(() => of<ProfileVm>({ kind: 'error' })),
    startWith({ kind: 'loading' } as const)
  );
}
```

Không cần `subscribe` thủ công. `AsyncPipe` quản lý subscription theo view, gọi notification khi có `next` và hủy khi view chứa pipe bị phá hủy. Nhánh `ready` và `error` là dữ liệu có kiểu rõ ràng, không dùng `null` để đoán network status.

### 6.2. Sửa bằng `markForCheck` nếu subscription cần side effect

```ts
import {
  ChangeDetectionStrategy,
  ChangeDetectorRef,
  Component,
  DestroyRef,
  inject
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-manual-profile',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: '<p>{{ displayName }}</p>'
})
export class ManualProfileComponent {
  private readonly api = inject(ProfileApi);
  private readonly cdr = inject(ChangeDetectorRef);
  private readonly destroyRef = inject(DestroyRef);

  displayName = 'Đang tải...';

  constructor() {
    this.api.loadProfile().pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: profile => {
        this.displayName = profile.displayName;
        this.cdr.markForCheck(); // Notification tường minh.
      },
      error: () => {
        this.displayName = 'Không thể tải';
        this.cdr.markForCheck();
      }
    });
  }
}
```

`markForCheck` đánh dấu thay đổi để Angular kiểm tra theo scheduler; không phải `detectChanges` bắt chạy ngay một lượt kiểm tra bằng tay. `takeUntilDestroyed` dọn subscription theo vòng đời component. Nếu muốn một nguồn xử lý nhiều lượt yêu cầu, chọn toán tử flattening và đặt xử lý lỗi ở phạm vi phù hợp.

**Không dùng `subscribe` chỉ để copy Observable vào plain field nếu `AsyncPipe` hoặc `toSignal` đủ đáp ứng.** Cách thủ công tạo thêm một đường notification và trách nhiệm teardown phải kiểm thử.

## 7. `toSignal`: chuyển nguồn RxJS thành Signal có notification

`toSignal` trong `@angular/core/rxjs-interop` subscribe vào Observable và cung cấp giá trị qua Signal. Nếu Signal được đọc trong template, cập nhật từ Observable tạo notification phù hợp cho zoneless.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

interface Summary {
  unread: number;
}

@Component({
  selector: 'app-unread-badge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: '<p>Chưa đọc: {{ unread() }}</p>'
})
export class UnreadBadgeComponent {
  private readonly service = inject(NotificationService);

  readonly unread = toSignal(
    this.service.summary$.pipe(
      map((summary: Summary) => summary.unread)
    ),
    { initialValue: 0 }
  );
}
```

Trong ví dụ `NotificationService.summary$` là một Observable phát các snapshot số lượng thông báo. `toSignal` thường **subscribe ngay khi được gọi trong injection context**, khác `AsyncPipe` bắt đầu subscribe khi template có binding. Theo mặc định nó dọn subscription theo vòng đời injection context phù hợp.

Không gọi `toSignal` nhiều lần trong một `computed` hoặc getter chỉ để đọc lại Observable. Không gọi `toSignal` ngoài injection context mà không cung cấp `Injector` phù hợp. Nếu nguồn có lỗi, nên chuyển sang một state union rõ ràng trước khi đưa vào Signal; nếu nguồn chưa phát giá trị, `initialValue` phải có nghĩa nghiệp vụ.

### 7.1. Dữ liệu đồng bộ: dùng `computed` thay vì copy state

```ts
import { computed, signal } from '@angular/core';

readonly courses = signal<readonly Course[]>([]);
readonly count = computed(() => this.courses().length);
```

Một `computed` diễn tả phụ thuộc đồng bộ thuần, còn `toSignal` diễn tả ranh giới Observable → Signal. Không cần một `effect` chỉ để cập nhật `countSignal.set(courses().length)`; việc nhân bản state có thể tạo vòng phản hồi hoặc dữ liệu không đồng bộ khi chuyển đổi.

### 7.2. Phân biệt notify và unsubscribe

Một component dùng `toSignal` vẫn cần thiết kế Observable bên trong: `switchMap` để hủy request cũ, `catchError` để giữ luồng input sống, `shareReplay` khi có nhiều consumer dùng chung nguồn. `toSignal` không tự biết HTTP nào thuộc truy vấn mới nhất nếu code đã tự mở subscription rời rạc ở nơi khác.

## 8. Ví dụ Angular hoàn chỉnh: tìm kiếm sống trong zoneless

Trang tìm kiếm nhận từ khóa từ Reactive Form, hủy request cũ khi truy vấn mới đến, biểu diễn rõ trạng thái `idle/loading/success/error` và hiển thị bằng `AsyncPipe`. Pattern này phù hợp cho zoneless ở các version hỗ trợ `AsyncPipe` và RxJS hiện hành; **bootstrap provider zoneless phải chọn theo version như mục 3**.

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  Injectable
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  FormControl,
  ReactiveFormsModule
} from '@angular/forms';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  Observable,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Course[] }
  | { kind: 'error'; query: string; message: string };

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Course[]> {
    return this.http.get<Course[]>('/api/courses', {
      params: { q: query }
    });
  }
}

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule, AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label>
      Tìm khóa học
      <input [formControl]="queryControl" />
    </label>

    @if (state$ | async; as state) {
      @if (state.kind === 'idle') {
        <p>Nhập từ khóa.</p>
      } @else if (state.kind === 'loading') {
        <p>Đang tìm: {{ state.query }}</p>
      } @else if (state.kind === 'success') {
        <p>Có {{ state.items.length }} kết quả.</p>
      } @else if (state.kind === 'error') {
        <p role="alert">Không thể tìm kiếm.</p>
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly api = inject(CourseApi);

  readonly queryControl = new FormControl('', {
    nonNullable: true
  });

  readonly state$: Observable<SearchState> =
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      map(value => value.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<SearchState>({ kind: 'idle' });
        }

        return this.api.search(query).pipe(
          map(items => ({
            kind: 'success' as const,
            query,
            items
          })),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              query,
              message: 'Không thể tải khóa học'
            })
          ),
          startWith({ kind: 'loading' } as const)
        );
      })
    );
}
```

Giả định ứng dụng đã thiết lập `provideHttpClient()`. Hãy phân tích từng ranh giới:

1. `queryControl.valueChanges` là nguồn form sống, phát khi người dùng đổi input; `startWith` cho giá trị khởi tạo.
2. `map` chuẩn hóa từ khóa; `debounceTime` tránh gọi HTTP mỗi ký tự tức thì; `distinctUntilChanged` tránh query trùng.
3. `switchMap` theo dõi request của query hiện hành và unsubscribe request cũ khi **giá trị đã qua debounce** thay đổi.
4. `catchError` nằm **bên trong** inner request, nên lỗi HTTP được chuyển thành state và các lần gõ sau vẫn còn hoạt động.
5. `startWith({kind:'loading'})` tạo trạng thái chờ rõ ràng cho query hợp lệ; `success([])` vẫn là thành công với danh sách rỗng.
6. `AsyncPipe` làm cầu nối từ emission Observable sang **notification Angular**, hoạt động trong zoneless và quản lý subscription theo view.

Lưu ý về debounce: khi user bắt đầu gõ query mới nhưng `debounceTime` chưa phát, HTTP cũ có thể vẫn chạy trong khoảng đó. Nếu sản phẩm yêu cầu hủy ngay khi có raw input thay đổi, phải điều phối tín hiệu hủy sớm hơn hoặc gắn request ID; `switchMap` ở sau debounce chỉ hủy theo các query đã qua debounce.

### 8.1. Điều gì xảy ra nếu dùng subscribe thủ công với cùng pipeline?

```ts
// PHẢN VÍ DỤ nếu không đánh dấu view:
this.state$.subscribe(state => {
  this.currentState = state;
});
```

Dù RxJS `switchMap` có thể hủy HTTP cũ đúng, plain field `currentState` chưa tự tạo notification trong zoneless. Nếu code này thật sự cần side effect, phải quản lý vòng đời và gọi `markForCheck` sau cập nhật; còn khi chỉ render state, dùng `AsyncPipe` như ví dụ trên.

## 9. Reactive Forms: có emission chưa chắc có change-detection notification

**Điểm dễ nhầm đặc biệt trong zoneless:** các lệnh programmatic như `formControl.setValue()`, `FormGroup.patchValue()` hoặc `FormArray.push()` cập nhật form state và có thể phát Observable sự kiện của form, nhưng **không tự bảo đảm lên lịch cập nhật component template**.

Hãy phân biệt hai tình huống:

- Template dùng `[formControl]`/`formControlName` và Angular Forms cập nhật trạng thái DOM của control theo cơ chế Forms tương ứng.
- Template có **binding khác** như `{{ control.valid }}`, `{{ formGroup.status }}` hoặc một field plain được cập nhật gián tiếp sau `patchValue`: nếu không có notification, phần binding ấy có thể chưa được refresh.

### 9.1. Cầu nối qua `valueChanges | async`

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { map, startWith } from 'rxjs';

@Component({
  selector: 'app-form-state',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input [formControl]="nameControl" />
    <p>Độ dài: {{ length$ | async }}</p>
  `
})
export class FormStateComponent {
  readonly nameControl = new FormControl('', {
    nonNullable: true
  });

  readonly length$ = this.nameControl.valueChanges.pipe(
    startWith(this.nameControl.value),
    map(value => value.length)
  );

  setFromApi(name: string): void {
    this.nameControl.setValue(name);
  }
}
```

Khi `setValue` phát qua `valueChanges` (mặc định `emitEvent: true`), `AsyncPipe` nhận emission và `markForCheck`, nên cả phần “Độ dài” có đường thông báo rõ. Nếu gọi `setValue(name, {emitEvent:false})`, pipeline này không có `next` mới; phải chủ động thiết kế cơ chế notification khác nếu UI cần phản ánh dữ liệu dẫn xuất.

### 9.2. Nếu template đọc trực tiếp trạng thái form

```ts
import { ChangeDetectorRef, inject } from '@angular/core';

private readonly cdr = inject(ChangeDetectorRef);

updateFromExternalSource(value: string): void {
  this.nameControl.setValue(value);
  this.cdr.markForCheck();
}
```

Đoạn code là phương thức trong component (có `nameControl`), phù hợp khi template phụ thuộc trạng thái form mà không đọc qua `AsyncPipe` hay Signal. Cũng có thể chuyển dữ liệu form cần hiển thị thành một Signal được template đọc. Không dùng `detectChanges()` ở mọi lần patch form như giải pháp mặc định; điều đó làm code khó theo dõi và có thể che lỗi scheduling.

## 10. Tác vụ bên ngoài Angular và NgZone

Các sự kiện từ WebSocket, native browser API hoặc SDK của bên thứ ba có thể chạy mà không thông báo cho Angular nếu chúng chỉ gán plain field.

```ts
// PHẢN VÍ DỤ:
socket.addEventListener('message', event => {
  this.latest = event.data; // Field thường, không notification.
});
```

Có ít nhất ba cách nối vào giao diện:

1. Đưa callback vào Observable rồi bind bằng `AsyncPipe`.
2. Cập nhật Signal được template đọc.
3. Nếu cần plain field và side effect thủ công, `markForCheck` cùng cleanup đúng vòng đời.

```ts
import { signal } from '@angular/core';

readonly latest = signal('');

attachSocket(socket: WebSocket): () => void {
  const onMessage = (event: MessageEvent) => {
    this.latest.set(String(event.data));
  };

  socket.addEventListener('message', onMessage);

  return () => {
    socket.removeEventListener('message', onMessage);
  };
}
```

Hàm trả về callback teardown để caller có thể gắn với `DestroyRef.onDestroy` hoặc vòng đời service/socket thích hợp. Đừng chỉ sửa phần render mà quên giải phóng listener.

### 10.1. `NgZone.run()` không phải sửa chữa tổng quát

Trong app zone-based, `NgZone.run()` có thể được dùng để đưa code thư viện ngoài về Angular zone cho scheduling. Trong app zoneless, tài liệu Angular nói `NgZone.run` và `runOutsideAngular` **vẫn tương thích**, không bắt buộc xóa chúng. Nhưng để Angular nhận thay đổi của plain field trong zoneless, **thông báo qua Signal, `AsyncPipe` hoặc `markForCheck` mới là điều cần xác định**.

Không xóa toàn bộ `runOutsideAngular` một cách máy móc khi migration; một thư viện vẫn dùng ZoneJS có thể chịu ảnh hưởng hiệu năng. Đánh giá hành vi trên phiên bản/framework và thư viện thực tế.

### 10.2. Phân biệt `NgZone.onStable` với khả năng render

Trong zoneless, các Observable như `NgZone.onMicrotaskEmpty`, `onUnstable`, `onStable` **không phát như cơ chế theo dõi ZoneJS**, và `NgZone.isStable` không dùng làm điều kiện suy luận hoàn tất công việc. Tài liệu khuyên dùng các hook render như `afterNextRender`/`afterEveryRender` (tên và tính khả dụng cần đối chiếu version) cho tác vụ phụ thuộc thời điểm Angular render.

Không dùng `ngZone.onStable.pipe(take(1))` để chờ UI cập nhật trong zoneless: nó có thể chờ mãi. Cũng không dùng `setTimeout(...,0)` như thay thế chắc chắn cho “view đã render”. Hãy dùng đúng render hook hoặc `fixture.whenStable()` trong test khi phù hợp.

## 11. SSR và hydration: zoneless cần biết tác vụ nào còn đang chờ

Khi render phía server, Angular cần biết khi nào ứng dụng đủ ổn định để **serialize HTML**. Trong mô hình không dựa ZoneJS để theo dõi async tasks, Angular có `PendingTasks` và các cơ chế tương ứng để báo việc cần đợi.

Với **HTTP do Angular `HttpClient` quản lý**, framework có hỗ trợ theo dõi các công việc bất đồng bộ nhất định. Nhưng với một Promise từ SDK riêng, tác vụ cần có dữ liệu trước khi server serialize HTML có thể cần đăng ký pending task một cách tường minh.

Đây là **ví dụ theo API của tài liệu Angular hiện hành**; trước khi chép vào code v18–19 cần kiểm tra API tương đương của version đã cài:

```ts
import { inject, PendingTasks, signal } from '@angular/core';

class ServerDataState {
  private readonly pendingTasks = inject(PendingTasks);
  readonly summary = signal<string>('Đang chuẩn bị');

  async prepare(): Promise<void> {
    await this.pendingTasks.run(async () => {
      const result = await loadServerSummary();
      this.summary.set(result);
    });
  }
}
```

`loadServerSummary` minh họa một Promise từ nguồn ngoài. `PendingTasks.run(...)` báo rằng công việc này cần tham gia phép tính ổn định/serialization. Điều này **khác** với việc Signal đổi và Angular biết cần render.

Với Observable, một số phiên bản Angular cung cấp `pendingUntilEvent()` trong `@angular/core/rxjs-interop`:

```ts
import { pendingUntilEvent } from '@angular/core/rxjs-interop';

readonly initialData$ = this.loadInitialData().pipe(
  pendingUntilEvent()
);
```

Nó giúp giữ trạng thái chưa ổn định tới khi Observable phát, complete, error hoặc subscription đóng theo hợp đồng API. Không đặt một pending task mở vô hạn cho WebSocket/`interval` rồi mong SSR luôn hoàn tất. Cần giới hạn điều kiện dữ liệu cần cho HTML ban đầu và quy tắc timeout/teardown cụ thể.

**Lưu ý version:** API SSR/zoneless thay đổi đáng kể giữa giai đoạn experimental và stable. Phải đọc đúng tài liệu version đang chạy trước khi cập nhật SSR, hydration hoặc kiểm thử server; không suy đoán chỉ từ API của phiên bản hiện hành.

## 12. Kiểm thử zoneless: đừng chỉ ép `detectChanges()`

Một test chỉ viết:

```ts
fixture.componentInstance.value = 'Đã tải';
fixture.detectChanges();
expect(fixture.nativeElement.textContent).toContain('Đã tải');
```

chứng minh rằng **khi bị ép kiểm tra**, template có thể đọc field mới. Nó **không chứng minh** Angular sẽ tự lên lịch kiểm tra trong zoneless sau tác vụ thực tế.

Đối với test hành vi change detection, ưu tiên:

1. Thiết lập TestBed tương ứng version/scheduler production.
2. Tạo component và chờ Angular render bằng `await fixture.whenStable()`.
3. Thay đổi state **qua đường mà ứng dụng sử dụng**: Signal.set, emission Observable mà `AsyncPipe` đang nghe, listener Angular, `markForCheck`.
4. `await fixture.whenStable()` lần nữa và quan sát DOM.
5. Tránh gọi `fixture.detectChanges()` như một bước trung gian trước assertion quan trọng về scheduling.

Hướng dẫn Angular hiện hành ghi rõ **TestBed dùng zoneless change detection mặc định**, kể cả khi ZoneJS được nạp qua polyfills. Có thể thêm `provideZonelessChangeDetection()` để diễn đạt chủ đích; nếu muốn test zone-based, dùng provider thích hợp. Với **dự án cũ**, TestBed có thể cần cấu hình thử nghiệm theo đúng version. Không dùng quy tắc của v22 để suy ra mặc định test trong v18.

### 12.1. Test `Signal` gây notification

Đoạn test dưới đây dùng API `provideZonelessChangeDetection` (phù hợp nhánh v20+ nơi API tồn tại; trong v21+ có thể không cần provider này):

```ts
import {
  Component,
  provideZonelessChangeDetection,
  signal
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-signal-counter',
  standalone: true,
  template: '<p>{{ count() }}</p>'
})
class SignalCounterComponent {
  readonly count = signal(0);
}

it('cập nhật DOM qua Signal mà không ép detectChanges', async () => {
  TestBed.configureTestingModule({
    providers: [provideZonelessChangeDetection()]
  });

  const fixture = TestBed.createComponent(SignalCounterComponent);
  await fixture.whenStable();

  expect(fixture.nativeElement.textContent.trim()).toBe('0');

  fixture.componentInstance.count.set(5);
  await fixture.whenStable();

  expect(fixture.nativeElement.textContent.trim()).toBe('5');
  fixture.destroy();
});
```

Nếu thay `count` bằng một plain field và chỉ gán ở callback từ bên ngoài, test như trên sẽ không tự có một notification tương đương để DOM đổi trong production zoneless.

### 12.2. Test `AsyncPipe` đánh dấu view

```ts
import { AsyncPipe } from '@angular/common';
import {
  Component,
  provideZonelessChangeDetection
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';

@Component({
  selector: 'app-async-test',
  standalone: true,
  imports: [AsyncPipe],
  template: '<p>{{ value$ | async }}</p>'
})
class AsyncTestComponent {
  readonly value$ = new Subject<string>();
}

it('nhận emission RxJS qua AsyncPipe trong zoneless', async () => {
  TestBed.configureTestingModule({
    providers: [provideZonelessChangeDetection()]
  });

  const fixture = TestBed.createComponent(AsyncTestComponent);
  await fixture.whenStable();

  fixture.componentInstance.value$.next('sẵn sàng');
  await fixture.whenStable();

  expect(fixture.nativeElement.textContent).toContain('sẵn sàng');

  fixture.destroy();
});
```

Điều test xác nhận là **emission + AsyncPipe → Angular render**, không phải mọi `Subject.next` ở mọi nơi đều tự render.

### 12.3. Test programmatic Forms update

```ts
import { AsyncPipe } from '@angular/common';
import {
  Component,
  provideZonelessChangeDetection
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { map, startWith } from 'rxjs';

@Component({
  selector: 'app-form-test',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  template: `
    <input [formControl]="name" />
    <p>{{ length$ | async }}</p>
  `
})
class FormTestComponent {
  readonly name = new FormControl('', { nonNullable: true });

  readonly length$ = this.name.valueChanges.pipe(
    startWith(this.name.value),
    map(value => value.length)
  );
}

it('setValue phát qua AsyncPipe để render lại', async () => {
  TestBed.configureTestingModule({
    providers: [provideZonelessChangeDetection()]
  });

  const fixture = TestBed.createComponent(FormTestComponent);
  await fixture.whenStable();

  fixture.componentInstance.name.setValue('rxjs');
  await fixture.whenStable();

  expect(fixture.nativeElement.querySelector('p').textContent)
    .toContain('4');

  fixture.destroy();
});
```

Nếu form được cập nhật với `emitEvent: false`, đoạn test này không còn bảo đảm `length$` phát `next` mới; phải lựa chọn một notification khác theo yêu cầu UI.

### 12.4. Test RxJS đúng không đủ: phải test cả DOM

Một test marble dùng `TestScheduler` có thể xác nhận `switchMap` đã loại response cũ, nhưng không chứng minh view zoneless được cập nhật. Ngược lại, một test DOM thành công sau `fixture.detectChanges()` không chứng minh luồng đã hủy request cũ. Với một màn hình quan trọng, cần **cả hai lớp kiểm thử**:

- Kiểm thử RxJS behavior: phát xạ, error, cancellation, teardown.
- Kiểm thử Angular scheduling/render: notification từ Signal/AsyncPipe/markForCheck thực sự đưa dữ liệu đến DOM sau `whenStable`.

### 12.5. Kiểm thử component nâng cấp qua nhiều version

Các bản Angular khác nhau có thể mặc định TestBed/OnPush khác nhau. Để tái hiện production:
- Xác nhận provider zoneless trong TestBed **theo version cài đặt**, không import provider mới vào code v18/19.
- Không dùng `fakeAsync/tick` hoặc ZoneJS testing API như một giả định mặc định khi đã loại ZoneJS; kiểm tra cơ chế fake timers mà test runner/version hỗ trợ.
- Hạn chế reliance vào `NgZone.onStable`, kể cả khi test zone-based cũ từng sử dụng.
- Ưu tiên chờ trạng thái render theo hook/test API hỗ trợ; không viết `setTimeout` ngẫu nhiên để làm test qua.

## 13. Chẩn đoán khi “RxJS vẫn phát nhưng DOM không đổi”

Một sơ đồ phân tích:

```mermaid
flowchart TD
  A["Observable đã phát next?"] -->|Không| B["Kiểm tra subscribe, filter, HTTP, lỗi, hủy"]
  A -->|Có| C["Giá trị đã vào state mà template đọc?"]
  C -->|Không| D["Kiểm tra map, selector, stale request, object identity"]
  C -->|Có| E["Có notification Angular hợp lệ?"]
  E -->|Không| F["AsyncPipe / Signal / markForCheck"]
  E -->|Có| G["View còn tồn tại và được kiểm tra?"]
  G -->|Không| H["OnPush/Eager, nhánh @if, DestroyRef, detached view"]
  G -->|Có| I["Kiểm tra template và assertion DOM"]
```

Quy trình chẩn đoán theo thứ tự:

1. **Xác nhận nguồn đã phát:** dùng một `tap` quan sát có kiểm soát ở gần nguồn, tránh log dữ liệu nhạy cảm.
2. **Xác nhận subscription còn sống:** `AsyncPipe`/`toSignal`/`takeUntilDestroyed` có nằm trong view hoặc scope đã bị destroy không?
3. **Xác nhận kết quả đúng truy vấn:** nếu `switchMap` hủy request A rồi B thành công, đừng debug render bằng response A đến muộn.
4. **Xác nhận state đích:** template đọc Signal `count()`, Observable `count$ | async` hay plain field `count`? Đường notification phụ thuộc lựa chọn đó.
5. **Xác nhận strategy và version:** component đã OnPush mặc định ở v22 hay Eager từ migration? Có provider `provideZoneChangeDetection` override không?
6. **Xác nhận form path:** `patchValue` có phát `valueChanges` hay dùng `emitEvent:false`?
7. **Xác nhận không dựa vào NgZone lifecycle:** code chờ `onStable` có thể không chạy trong zoneless.
8. **Xác nhận test không ép render:** loại bỏ `fixture.detectChanges()` trước assertion của ca muốn kiểm tra scheduling, thay bằng `whenStable` theo API version.

### 13.1. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Giả thuyết hợp lý | Hướng kiểm tra/sửa |
| --- | --- | --- |
| HTTP thành công nhưng plain field trên template cũ | Không có notification zoneless | Dùng `AsyncPipe`, `toSignal` hoặc `markForCheck` |
| Click button khiến field đổi và DOM cập nhật, HTTP callback sau đó không cập nhật | Listener Angular đã notify ở click, HTTP callback chỉ gán field | Chuyển response vào Signal/Observable template |
| Form `patchValue` thay state nhưng dòng mô tả không đổi | Programmatic form update không tự schedule CD | Nối `valueChanges/statusChanges` tới `AsyncPipe`/Signal hoặc markForCheck |
| Test qua khi gọi `detectChanges`, production không qua | Test che thiếu notification | Test với `whenStable` và nguồn cập nhật thực |
| NgRx selector cập nhật nhưng field copy từ subscribe không render | Selector phát nhưng plain field chưa notify | Bind selector qua `AsyncPipe`/`toSignal` |
| `onStable` không phát, Promise chờ mãi | Dựa vào ZoneJS lifecycle | Dùng render hooks/API phù hợp |
| Component bị destroy, timer vẫn phát | Có subscription riêng không được dọn | `AsyncPipe` hoặc `takeUntilDestroyed` ở đúng phạm vi |
| UI nhảy về dữ liệu request cũ | Lỗi cạnh tranh RxJS, không chỉ lỗi CD | Dùng `switchMap`/requestId và test thứ tự response |

## 14. Bài thực hành: đánh giá màn hình tiến độ trong ba phiên bản

Một nhóm đang nâng cấp ứng dụng Angular từ code cũ sang zoneless. **Chưa biết version thực tế của dự án**, nên trước hết phải kiểm tra. Màn hình đọc tiến độ đồng bộ dữ liệu qua WebSocket và một HTTP request GET.

Code ban đầu:

```ts
@Component({
  selector: 'app-progress',
  template: `
    <p>{{ percent }}%</p>
    <p>{{ status }}</p>
  `
})
export class ProgressComponent {
  percent = 0;
  status = 'Đang chờ';

  ngOnInit(): void {
    this.api.progress$.subscribe(value => {
      this.percent = value;
    });

    this.api.loadStatus().subscribe(value => {
      this.status = value;
    });
  }
}
```

Giả định `progress$` là Observable từ WebSocket tiếp tục phát lâu dài; `loadStatus()` là HTTP Observable phát một response rồi complete nếu thành công. Các nguồn có thể lỗi, component có thể bị phá hủy, và `progress$` có thể phát ngay sau khi request trả.

### Yêu cầu

1. Giải thích vì sao cả hai `subscribe` có thể nhận giá trị nhưng DOM zoneless vẫn không đổi theo ý định.
2. Xác định phương thức kích hoạt zoneless thích hợp cho dự án **v19**, **v20.2** và **v22**. Với v22, nên kiểm tra chiến lược change detection nào trên component đã được migration?
3. Sửa bằng `AsyncPipe` hoặc `toSignal` để hiển thị percent/status, có state loading/error rõ ràng và không tạo subscription thủ công chỉ để copy dữ liệu.
4. Nếu bắt buộc giữ plain field vì tích hợp thư viện ngoài Angular, hãy thêm notification và teardown đúng phạm vi.
5. Thiết kế test tái hiện hai emission WebSocket và một HTTP response, kiểm tra DOM với `fixture.whenStable()` mà không ép `detectChanges` che lỗi.
6. Vì sao `NgZone.onStable` không nên là điều kiện chờ trong cấu hình zoneless?
7. Nếu SSR phải đợi một tác vụ Promise ngoài Angular để render đúng HTML, cần xem xét cơ chế nào và tại sao?

### Tự đối chiếu

**Lỗi của code ban đầu:** `subscribe` chỉ gán plain field nên không có notification tường minh cho zoneless; subscription WebSocket có thể sống sau khi component destroy; HTTP error không được chuyển thành UI state; progress/status có thể cập nhật ở những thời điểm khác nhau mà UI không diễn tả rõ tính nhất quán.

**Provider theo version:**

| Version kiểm tra | Hướng dẫn |
| --- | --- |
| v19 | `provideExperimentalZonelessChangeDetection()` theo tài liệu v19 |
| v20.2 | `provideZonelessChangeDetection()` (stable từ v20.2) |
| v22 | Zoneless mặc định; xem có `provideZoneChangeDetection()` override không; component mới OnPush mặc định, component cũ có thể giữ Eager/Default qua migration |

**Hướng sửa với hai Observable riêng (nhằm minh họa phần hiển thị):**

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import {
  catchError,
  map,
  of,
  startWith
} from 'rxjs';

type StatusVm =
  | { kind: 'loading' }
  | { kind: 'ready'; label: string }
  | { kind: 'error' };

@Component({
  selector: 'app-progress',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Tiến độ: {{ api.progress$ | async }}%</p>
    @if (status$ | async; as state) {
      @if (state.kind === 'loading') {
        <p>Đang tải trạng thái...</p>
      } @else if (state.kind === 'ready') {
        <p>{{ state.label }}</p>
      } @else {
        <p role="alert">Không thể tải trạng thái.</p>
      }
    }
  `
})
export class ProgressComponent {
  readonly api = inject(ProgressApi);

  readonly status$ = this.api.loadStatus().pipe(
    map(label => ({ kind: 'ready' as const, label })),
    catchError(() => of<StatusVm>({ kind: 'error' })),
    startWith({ kind: 'loading' } as const)
  );
}
```

Giả định `ProgressApi` có `progress$: Observable<number>` và `loadStatus(): Observable<string>`. `AsyncPipe` tự sở hữu subscription theo view. Nếu muốn thống nhất hai nguồn thành **một view model**, có thể dùng `combineLatest` với giá trị khởi tạo có ý nghĩa và pipeline trạng thái, hoặc tạo Signals dẫn xuất tương ứng. Chỉ ghép khi nghiệp vụ cho phép diễn giải một snapshot status cùng progress hiện tại; không dùng `forkJoin` với WebSocket không hoàn tất.

**Phương án thủ công khi thật sự cần:** `progress$.pipe(takeUntilDestroyed(destroyRef)).subscribe(v => { percent = v; cdr.markForCheck(); })`; xử lý lỗi của nguồn và cleanup bắt buộc. Đừng dùng `NgZone.run` như cách sửa duy nhất, và đừng lưu subscription trong component mà không có teardown.

**Kiểm thử:** cấu hình TestBed theo version, cung cấp `ProgressApi` giả có `Subject` và HTTP mock. Sau khi component được tạo và `await fixture.whenStable()`, phát `next(20)` rồi chờ stable và xác nhận DOM; tiếp tục `next(45)`, xác nhận DOM cập nhật; trả response status và kiểm tra nhánh `ready`. Hủy fixture rồi phát thêm để bảo đảm subscriber không còn cập nhật view. Với v19, test config dùng experimental provider tương ứng, không import tên API mới vào bản v19.

**SSR:** xem `PendingTasks` hoặc API pending task tương đương của version; Signal update chỉ thông báo render, không tự bảo đảm server chờ xong mọi Promise ngoài framework trước khi serialize.

## 15. Checklist trước khi xác nhận một component zoneless-compatible

- Đã xác minh **phiên bản @angular/core thực cài** và bootstrap provider, thay vì suy đoán từ file?
- Đã phân biệt **zoneless mặc định v21+** và **OnPush mặc định v22**? Migration có giữ Eager cho component cũ không?
- Có dùng đúng tên `provideExperimentalZonelessChangeDetection` hay `provideZonelessChangeDetection` theo version không?
- Đã kiểm tra `provideZoneChangeDetection` có override mặc định và polyfills có tải ZoneJS không?
- Mỗi Observable đi đến UI bằng **`AsyncPipe`, `toSignal` hoặc `markForCheck`** chưa?
- Subscription thủ công có cleanup bằng `DestroyRef/takeUntilDestroyed` đúng phạm vi không?
- `switchMap` có hủy request cũ theo nghiệp vụ không, và `catchError` có nằm trong inner để xử lý những yêu cầu tiếp theo không?
- Plain field cập nhật từ timer/Promise/WebSocket/HTTP có notification Angular hợp lệ không?
- Các thao tác `setValue/patchValue/FormArray.push` có kết nối form state đến notification nếu template cần dữ liệu dẫn xuất không?
- Có dựa vào `NgZone.onStable`, `onMicrotaskEmpty` hay `NgZone.isStable` để chờ render không?
- Với SSR, tác vụ async ngoài framework cần cho HTML ban đầu có được theo dõi bằng PendingTasks/interop tương ứng không?
- Test có dùng `fixture.whenStable()` theo behavior tự nhiên và phân biệt test RxJS timing với test DOM scheduling không?
- Có test component v22 mặc định OnPush và component legacy Eager theo metadata thật sau migration không?
- Khi view destroy, subscription, HTTP và listener ngoài Angular có được dọn và không cập nhật state cũ không?

**Nguyên tắc ghi nhớ:** zoneless **không làm RxJS ngừng phát**. Thứ cần đánh giá là **đường thông báo từ dữ liệu đến Angular** và **cấu hình thực tế của đúng phiên bản dự án**. Từ Angular v21, zoneless là mặc định; từ v22, OnPush mặc định cho component mới. `AsyncPipe`, Signal đọc trong template và `markForCheck` là những cầu nối cốt lõi giúp Angular cập nhật giao diện có chủ đích, trong khi `switchMap`, `catchError` và quản lý subscription vẫn giữ trách nhiệm riêng đối với luồng bất đồng bộ.
