# Hủy công việc ngoài khi giá trị phụ thuộc thay đổi

Giả sử một màn hình Angular hiển thị trạng thái trực tiếp của thiết bị đang cho thuê. Khi người dùng chuyển từ thiết bị `E-01` sang `E-02`, ứng dụng cần **ngừng lắng nghe dữ liệu của E-01** và kết nối tới E-02. Nếu chỉ viết một `effect(() => connect(id()))` mà không thu hồi kết nối cũ, mỗi lần đổi thiết bị có thể tạo thêm timer, listener, WebSocket hoặc request còn hoạt động. Kết quả cũ có thể tới muộn rồi ghi đè kết quả mới, trong khi màn hình đã hiển thị một thiết bị khác.

Bài học thuộc chương **Effect và side effect** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module này học cách tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển trạng thái. Trọng tâm của bài là cơ chế **`onCleanup` trong Angular `effect`**: mỗi lần một giá trị phụ thuộc thay đổi dẫn tới lần thực thi effect mới, tài nguyên do lần thực thi trước sở hữu phải được dọn đúng lúc.

Không phải mọi công việc bên ngoài đều hủy được bằng một cách. `clearTimeout`, `removeEventListener`, `AbortController.abort()`, `Subscription.unsubscribe()` và `WebSocket.close()` là những thao tác khác nhau; tất cả đều cần được đặt tại **ranh giới vòng đời** của công việc đang được tạo. Đặc biệt, hủy ở client không đảm bảo máy chủ hoàn tác những thay đổi đã nhận.

Ví dụ dùng TypeScript `strict`, Angular Signals hiện đại và RxJS 7. Những đoạn mã gắn với trình duyệt được ghi rõ khi chỉ nên chạy trong môi trường browser; các ví dụ HTTP có thể được chạy với API giả lập trong kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `computed` và `effect` để không tạo side effect cho dữ liệu dẫn xuất thuần.
2. Giải thích effect theo dõi Signal nào và khi nào phải dọn tài nguyên của một lượt chạy.
3. Dùng `effect((onCleanup) => { ... })` để hủy timer, listener, subscription hoặc một tài nguyên bên ngoài.
4. Phân biệt **cleanup trước lần chạy tiếp theo**, **cleanup khi effect bị destroy** và **hủy ngay khi một lệnh người dùng được phát**.
5. Chống phản hồi bất đồng bộ cũ ghi đè trạng thái mới bằng teardown, `AbortController` và điều kiện kiểm tra request hiện hành.
6. Chọn `switchMap` thay cho một effect tự điều phối HTTP khi nghiệp vụ chủ yếu là chuyển nguồn Observable.
7. Hiểu `DestroyRef`, `takeUntilDestroyed`, `EffectRef.destroy()` và `manualCleanup` theo vòng đời tương ứng.
8. Kiểm thử việc cleanup và kết quả đầu ra bằng Angular `TestBed` thay vì chỉ kiểm tra trạng thái cuối.

## 2. Vì sao effect cần cleanup?

`effect` là cơ chế phản ứng với các **Signal được đọc trong callback**. Nó phù hợp khi phải đồng bộ giá trị Angular với thứ gì đó bên ngoài đồ thị Signal: API của thư viện biểu đồ, timer, DOM listener, kết nối thời gian thực hoặc một hệ thống logging có chủ đích.

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-selected-device',
  template: '<p>Thiết bị: {{ deviceId() }}</p>',
})
export class SelectedDeviceComponent {
  readonly deviceId = signal('E-01');

  constructor() {
    effect(() => {
      const currentId = this.deviceId();
      console.log('Đang theo dõi:', currentId);
    });
  }
}
```

Angular ghi nhận lần chạy effect đọc `deviceId()`. Khi Signal thay đổi, effect được lên lịch chạy lại theo cơ chế đồng bộ của Angular. Effect **không chạy lại đồng bộ ngay trong cùng call stack** mỗi lần `deviceId.set(...)`; nhiều lần ghi liên tiếp có thể được gộp trước lượt chạy kế tiếp.

Ở ví dụ logging, mỗi lần chạy chỉ in một thông tin, nên không có tài nguyên dài hạn cần dọn. Nhưng hãy tưởng tượng callback thực hiện:

```ts
effect(() => {
  const id = this.deviceId();
  setInterval(() => console.log('Đang xem', id), 1000);
});
```

Mỗi lượt chạy có thể tạo **một interval mới** mà không bao giờ hủy interval cũ. Khi đổi từ E-01 sang E-02 rồi E-03, màn hình sẽ có nhiều callback tiếp tục chạy với các ID đã cũ. Đây là lỗi vòng đời tài nguyên, không phải lỗi Signal.

Nguyên tắc: **Lượt effect nào tạo tài nguyên thì lượt đó phải đăng ký cách dọn tài nguyên ấy**, trước khi mất quyền sở hữu nó.

## 3. Vòng đời của một `effect` và `onCleanup`

Angular cho callback của `effect` nhận một hàm `onCleanup`, dùng để đăng ký công việc thu hồi tài nguyên:

```ts
import { effect } from '@angular/core';

effect((onCleanup) => {
  const id = this.deviceId();

  // Tạo tài nguyên gắn với id hiện hành.
  const timerId = setInterval(() => {
    console.log('Đang theo dõi thiết bị:', id);
  }, 1000);

  onCleanup(() => {
    clearInterval(timerId);
  });
});
```

Thứ tự tư duy:

```text
effect chạy với deviceId = E-01
  ├─ tạo timer T1
  └─ đăng ký cleanup: clearInterval(T1)

deviceId thay đổi thành E-02
  └─ Angular lên lịch một lượt chạy effect phù hợp
      ├─ thực hiện cleanup của lượt E-01: clearInterval(T1)
      ├─ đọc deviceId mới = E-02
      ├─ tạo timer T2
      └─ đăng ký cleanup: clearInterval(T2)

effect bị destroy
  └─ thực hiện cleanup của lượt E-02: clearInterval(T2)
```

**Hai thời điểm cleanup quan trọng:** trước khi effect chạy lại và khi effect bị phá hủy. Callback cleanup không chỉ chạy khi Signal nhận một giá trị khác; nếu component sở hữu effect bị hủy thì tài nguyên của lượt đang hoạt động cũng cần được dọn.

Lưu ý kỹ:

- `onCleanup` **đăng ký một callback**, không thực hiện cleanup ngay tại chỗ.
- Đăng ký callback trong **lượt chạy tạo tài nguyên**; không để tới một `then(...)` bất đồng bộ mới đăng ký vì lượt chạy có thể đã bị thay thế trước đó.
- Callback teardown nên **đồng bộ, an toàn khi gọi và không tạo một tài nguyên dài hạn mới**. Nếu API bên ngoài trả Promise cho thao tác đóng, `onCleanup` không tự đợi Promise ấy trước khi khởi động lượt mới.
- Nếu nhánh effect **không tạo tài nguyên**, nhánh đó không bắt buộc gọi `onCleanup`.
- Mỗi lần effect thực sự chạy lại, dependency có thể được xác định lại theo những Signal đã đọc trong lần chạy mới.

## 4. Thời điểm hủy: `set()` khác với lượt cleanup đã chạy

Giả sử code gọi:

```ts
deviceId.set('E-02');
// Ngay dòng sau, không được mặc định rằng callback cleanup của E-01
// đã chạy xong hoặc kết nối E-01 đã được đóng.
```

`set()` cập nhật Signal ngay; nhưng effect được Angular **lên lịch** và thực thi trong cơ chế đồng bộ/change detection thích hợp. Vì cleanup của lượt cũ chạy **trước lượt effect kế tiếp**, nó không nhất thiết chạy ngay tại thời điểm `set()`. Nếu một callback Promise/HTTP cũ hoàn tất trong khoảng giữa hai thời điểm, nó có thể vẫn cố cập nhật state.

Điều này đưa tới hai tầng bảo vệ:

1. **Cleanup tài nguyên:** dọn timer, listener, subscription, request được phép hủy khi effect thực sự chuyển lượt hoặc bị destroy.
2. **Chống kết quả lỗi thời:** trước khi ghi state từ tác vụ bất đồng bộ, xác nhận kết quả vẫn thuộc điều kiện hiện tại. Có thể dùng ID, token phiên bản, Signal hiện tại hoặc cờ hiệu lực của lượt chạy.

Một phép kiểm tra bằng ID cũng có giới hạn. Nếu lựa chọn đổi **A → B → A** rất nhanh, kết quả A cũ có thể trùng ID hiện tại dù không thuộc lượt mới nhất. Khi cần bảo đảm **đúng lượt** thay vì chỉ đúng giá trị ID, dùng `requestId` tăng đơn điệu hoặc một token riêng cho từng lệnh. Trong một luồng RxJS được điều phối bằng `switchMap`, việc unsubscribing inner cũ cung cấp hàng rào subscription cho output; với callback ngoài Observable, cần kiểm soát quyền ghi state tương ứng.

### Cleanup cũng không phải rollback phía server

`AbortController.abort()` hoặc `Subscription.unsubscribe()` có thể hủy việc chờ kết quả ở client, nhưng một POST đã được backend nhận vẫn có thể tiếp tục xử lý. Với thao tác lưu hợp đồng hoặc thanh toán bắt buộc hoàn tất, đừng dùng cleanup chỉ để “xóa” tác vụ; hãy thiết kế chính sách xác nhận, idempotency và retry/queue phù hợp.

## 5. Dọn timer khi đầu vào đổi

Mô hình quen thuộc nhất là **đợi người dùng ngừng nhập một khoảng** trước khi thực hiện một side effect ngoài Signal, chẳng hạn cập nhật thuộc tính của một widget bên ngoài. Sau mỗi lần đổi query, timer trước phải bị hủy để chỉ có lượt cuối được áp dụng.

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-external-search-preview',
  template: `
    <input #search type="search"
           (input)="query.set(search.value)"
           aria-label="Từ khóa" />
    <p>Đang nhập: {{ query() }}</p>
  `,
})
export class ExternalPreviewComponent {
  readonly query = signal('');

  constructor() {
    effect((onCleanup) => {
      const keyword = this.query().trim();
      if (keyword === '') {
        return; // Không có timer cho lần chạy này.
      }

      const timerId = setTimeout(() => {
        // Minh họa: gửi giá trị cho widget ngoài Angular,
        // không phải gửi POST dữ liệu cần lưu vĩnh viễn.
        console.log('Đưa vào widget:', keyword);
      }, 300);

      onCleanup(() => clearTimeout(timerId));
    });
  }
}
```

Khi effect thực sự chuyển từ `'xe'` sang `'xe đạp'` trước khi timer hết hạn, cleanup của lượt `'xe'` sẽ hủy callback cũ. Nếu component bị phá hủy khi đang chờ, callback cũng được thu hồi.

**Giới hạn:** đây là ví dụ về cleanup của `effect`, không phải một toán tử debounce thay thế hoàn toàn RxJS. Tương tự như mục trước, nếu callback timer đã chạy **trước khi lượt effect mới được thực thi**, cleanup không thể quay ngược công việc đã xảy ra. Với tìm kiếm HTTP, `debounceTime` hoặc `switchMap` trong RxJS thường làm ý định điều phối dễ kiểm thử hơn.

## 6. Dọn event listener hoặc đăng ký thư viện ngoài

Một thư viện bản đồ có thể yêu cầu đăng ký callback theo vùng đang xem. Khi vùng thay đổi, listener dành cho vùng cũ phải được tháo đúng bằng hàm đã đăng ký:

```ts
import { Component, effect, inject, signal } from '@angular/core';
import { DOCUMENT } from '@angular/common';

@Component({
  standalone: true,
  selector: 'app-shortcut-listener',
  template: '<p>Phím tắt đang bật: {{ enabled() }}</p>',
})
export class ShortcutListenerComponent {
  private readonly document = inject(DOCUMENT);
  readonly enabled = signal(false);

  constructor() {
    effect((onCleanup) => {
      if (!this.enabled()) {
        return;
      }

      const onKeyDown = (event: KeyboardEvent): void => {
        if (event.key === 'Escape') {
          console.log('Đóng cửa sổ đang mở');
        }
      };

      this.document.addEventListener('keydown', onKeyDown);
      onCleanup(() => {
        this.document.removeEventListener('keydown', onKeyDown);
      });
    });
  }
}
```

Trong đoạn code, `DOCUMENT` được Angular cung cấp qua DI nên không cần truy cập trực tiếp biến toàn cục `document`. Với API chỉ có ở browser như một số thư viện bản đồ hoặc `window`, phải cân nhắc kiểm tra môi trường SSR trước khi khởi tạo. Ví dụ dùng `DOCUMENT` minh họa hợp đồng add/remove listener; trong ứng dụng thật, cần bảo đảm phím tắt không can thiệp ngoài ý muốn tới input, modal hoặc chức năng hỗ trợ truy cập.

Nếu dùng SDK có API kiểu:

```ts
const unsubscribe = externalSdk.watchRegion(regionId, handler);
onCleanup(() => unsubscribe());
```

thì chính hàm `unsubscribe` do SDK trả về là teardown hợp lệ. Đừng giả định mọi thư viện đều dùng `removeEventListener`; đọc hợp đồng API của tài nguyên bên ngoài và dọn theo chính nó.

**Sai lầm phổ biến:** gọi `addEventListener` mỗi lượt effect mà không gọi `removeEventListener` cùng callback; hoặc tạo một callback mới khi remove nên không tháo được callback cũ.

## 7. Hủy một `Subscription` RxJS bên trong effect

Nếu đã có nguồn Observable từ một SDK, effect có thể sở hữu một subscription theo điều kiện Signal hiện tại:

```ts
import { Component, effect, inject, signal } from '@angular/core';
import { Observable } from 'rxjs';

interface EquipmentEvent {
  readonly equipmentId: string;
  readonly state: 'available' | 'rented';
}

// Service do ứng dụng cung cấp:
abstract class EquipmentEventsService {
  abstract watch(id: string): Observable<EquipmentEvent>;
}

@Component({
  standalone: true,
  selector: 'app-equipment-events',
  template: '<p>Đang xem: {{ equipmentId() }}</p>',
})
export class EquipmentEventsComponent {
  private readonly events = inject(EquipmentEventsService);
  readonly equipmentId = signal('E-01');

  constructor() {
    effect((onCleanup) => {
      const id = this.equipmentId();
      const subscription = this.events.watch(id).subscribe(event => {
        console.log('Sự kiện thiết bị:', event);
      });

      onCleanup(() => subscription.unsubscribe());
    });
  }
}
```

Trong code này, `watch(id)` trả `Observable<EquipmentEvent>`. Khi `equipmentId` đổi và effect thực sự chạy lại, subscription cũ được unsubscribe trước khi subscription mới được tạo. Khi component bị destroy, subscription cuối cũng được dọn.

Điều cần phân biệt:

- `Subscription.unsubscribe()` ngừng lắng nghe luồng và gọi teardown do Observable cung cấp.
- Nếu nguồn bên ngoài không thực thi teardown thật, một công việc ở SDK/server vẫn có thể chạy, dù subscriber đã đóng.
- `takeUntilDestroyed()` chỉ giải quyết **vòng đời destroy của component/injector**, không tự hủy subscription mỗi khi `equipmentId` thay đổi trong khi component còn sống.
- Nếu mục tiêu chính là “mỗi ID mới → chuyển sang Observable mới nhất”, thường **dùng `switchMap` trên luồng ID** trực tiếp rõ ràng hơn, tránh subscribe thủ công trong effect (xem mục 10).

Không cần thêm `takeUntilDestroyed` vào một subscription đã được cleanup đúng theo `onCleanup` chỉ để giải quyết cùng một vòng đời. Hãy chọn một chủ sở hữu teardown rõ ràng để code dễ kiểm tra.

## 8. Hủy request ngoài bằng `AbortController`

Với `fetch`, `AbortController` cung cấp một `AbortSignal` cho việc hủy request phía client. Một lượt effect tạo controller mới, giữ token hiệu lực của lượt đó, và đăng ký cleanup đồng bộ:

```ts
import { Component, effect, signal } from '@angular/core';

interface EquipmentDetail {
  readonly id: string;
  readonly title: string;
}

type DetailView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly id: string }
  | { readonly kind: 'success'; readonly data: EquipmentDetail }
  | { readonly kind: 'failure'; readonly id: string; readonly message: string };

function parseDetail(value: unknown): EquipmentDetail {
  if (typeof value !== 'object' || value === null) {
    throw new Error('Dữ liệu không hợp lệ');
  }
  const raw = value as Record<string, unknown>;
  if (typeof raw['id'] !== 'string' || typeof raw['title'] !== 'string') {
    throw new Error('Thiếu thuộc tính dữ liệu');
  }
  return { id: raw['id'], title: raw['title'] };
}

@Component({
  standalone: true,
  selector: 'app-equipment-detail',
  template: '<p>Trạng thái: {{ view().kind }}</p>',
})
export class EquipmentDetailComponent {
  readonly selectedId = signal<string | null>(null);
  readonly view = signal<DetailView>({ kind: 'idle' });

  constructor() {
    effect((onCleanup) => {
      const id = this.selectedId();
      if (id === null) {
        this.view.set({ kind: 'idle' });
        return;
      }

      const controller = new AbortController();
      let active = true;

      // Đăng ký dọn NGAY trong lượt tạo controller.
      onCleanup(() => {
        active = false;
        controller.abort();
      });

      this.view.set({ kind: 'loading', id });

      void fetch('/api/equipment/' + encodeURIComponent(id), {
        signal: controller.signal,
      })
        .then(async response => {
          if (!response.ok) {
            throw new Error('HTTP ' + response.status);
          }
          return parseDetail(await response.json() as unknown);
        })
        .then(data => {
          // Callback Promise là bất đồng bộ: ngoài cleanup,
          // phải chống ghi kết quả của lựa chọn không còn hiện hành.
          if (!active || controller.signal.aborted
              || this.selectedId() !== id) {
            return;
          }
          this.view.set({ kind: 'success', data });
        })
        .catch(() => {
          if (!active || controller.signal.aborted
              || this.selectedId() !== id) {
            return;
          }
          this.view.set({
            kind: 'failure',
            id,
            message: 'Không thể tải thiết bị. Hãy thử lại.',
          });
        });
    });
  }
}
```

Điểm quan trọng của ví dụ:

1. **Mỗi lần effect chạy với ID khác rỗng**, một `AbortController` và một cờ `active` mới được tạo.
2. `onCleanup` thu hồi controller/cờ của lượt chạy tương ứng. Không dùng chung một controller đã bị `abort` cho lượt mới.
3. `fetch` có thể từ chối Promise khi bị hủy. Nhánh `catch` không hiển thị lỗi cho một lượt **đã hủy**; việc đổi thiết bị không phải lỗi mạng cần báo cho người dùng.
4. Trước khi ghi `success/failure`, callback còn kiểm tra `selectedId() === id` để tránh một phản hồi cũ ghi state trong **khoảng sau `set()` nhưng trước lúc cleanup effect chạy**.
5. `parseDetail` kiểm tra dữ liệu backend; TypeScript type annotation không tự xác minh JSON runtime.

**Độ chính xác cần lưu ý:** kiểm tra `selectedId() === id` chỉ phân biệt theo **giá trị ID**, không hoàn toàn phân biệt từng lượt khi điều kiện có thể đổi A → B → A quá nhanh. Nếu ứng dụng cần bảo đảm đúng **request instance mới nhất**, hãy giữ một token/phiên bản do hành động chọn thiết bị cập nhật đồng bộ, và so token trong callback; hoặc xây pipeline RxJS có chính sách hủy từng inner rõ ràng. Ví dụ tập trung minh họa cleanup và phòng stale update, không phải bộ khung bắt buộc cho mọi HTTP.

`AbortController.abort()` không bảo đảm backend dừng xử lý hay rollback công việc đã nhận. Đối với thao tác ghi bắt buộc hoàn tất, cần thiết kế hợp đồng riêng. Với `HttpClient`, nên ưu tiên Observable và `switchMap` ở lớp điều phối thay vì chuyển hết request sang `fetch` chỉ để có `AbortController`.

### Phân biệt lượt chọn ngay cả khi ID lặp lại

Nếu cần bảo đảm lượt request mới nhất khi ID có thể đổi A → B → A, mô hình hóa **cả ID lẫn số phiên bản** trong Signal. Mỗi lệnh chọn mới tạo một phiên bản khác, ngay cả khi ID trùng với lần trước:

```ts
type Selection = Readonly<{ id: string | null; version: number }>;

readonly selection = signal<Selection>({ id: null, version: 0 });

select(id: string | null): void {
  this.selection.update(previous => ({
    id,
    version: previous.version + 1,
  }));
}

// Trong mỗi lượt effect, lưu const current = this.selection().
// Trước khi ghi state từ callback bất đồng bộ:
// if (!active || this.selection().version !== current.version) return;
```

Đây là phần thuộc tính/phương thức bên trong một class Angular, dùng `signal` đã import ở các ví dụ trước. Token `version` thay đổi **ngay lúc gọi `select()`**, nên callback cũ có thể bị từ chối trước cả khi cleanup của lượt effect cũ được thực thi. Nếu dùng API trực tiếp `selection.set(...)` từ nơi khác mà không tăng phiên bản, hợp đồng này mất tác dụng; hãy giữ quyền ghi tập trung qua phương thức `select`.

## 9. Dependency động và `untracked` trong effect

Effect theo dõi **những Signal được đọc khi callback thực thi**, và tập dependency có thể thay đổi giữa các lần chạy. Cleanup gắn với mỗi lượt thực thi, không gắn cứng với danh sách Signal lúc constructor khởi tạo.

```ts
import { Component, effect, inject, signal } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-dynamic-watcher',
  template: '<p>{{ liveEnabled() ? equipmentId() : "Đã tắt" }}</p>',
})
export class DynamicWatcherComponent {
  private readonly events = inject(EquipmentEventsService);
  readonly liveEnabled = signal(false);
  readonly equipmentId = signal('E-01');

  constructor() {
    effect((onCleanup) => {
      if (!this.liveEnabled()) {
        return; // Lượt này không đọc equipmentId, không tạo subscription.
      }

      const id = this.equipmentId();
      const sub = this.events.watch(id).subscribe();
      onCleanup(() => sub.unsubscribe());
    });
  }
}
```

Khi `liveEnabled` là `false`, thay đổi `equipmentId` không phải dependency của lượt effect đã chạy; nó không nhất thiết gây thêm một lượt thực thi. Khi bật `liveEnabled` thành `true`, callback đọc `equipmentId`, tạo subscription và bắt đầu theo dõi ID. Khi tắt lại, cleanup của lượt trước dọn subscription trước khi effect chạy nhánh không tạo tài nguyên.

Một helper của thư viện ngoài có thể **vô tình đọc thêm Signal** không nên làm effect chạy lại. Angular có `untracked` cho việc đọc không được tính thành dependency:

```ts
import { effect, untracked } from '@angular/core';

effect((onCleanup) => {
  const id = this.equipmentId(); // Dependency có chủ ý.

  const label = untracked(() => this.previewLabel());
  const dispose = this.externalWidget.show(id, label);

  onCleanup(() => dispose());
});
```

Trong snippet, `previewLabel` là Signal chứa nhãn hiển thị, còn `externalWidget.show` trả hàm dọn widget. Đổi `previewLabel` **không** làm effect này chạy lại; nhãn chỉ được chụp mỗi lần `equipmentId` khiến effect chạy. Điều này đúng nếu widget chỉ cần cập nhật nhãn khi đổi thiết bị. Nếu thay nhãn độc lập phải cập nhật widget, thì việc dùng `untracked` lại **che mất dependency cần thiết**.

Không dùng `untracked` để che một vòng lặp cập nhật state chưa được thiết kế đúng. Trước hết hãy phân biệt dependency thật, giá trị dẫn xuất thuần và side effect cần chạy khi nào.

## 10. Khi nguồn ngoài là Observable: ưu tiên `switchMap` nếu mục tiêu là chuyển nguồn

RxJS có cơ chế điều phối sẵn cho bài toán “ID thay đổi → subscription cũ không còn ý nghĩa”: `switchMap` nhận giá trị outer mới, unsubscribe inner cũ và theo dõi inner mới. Khi dữ liệu đã ở dạng Observable (Angular `HttpClient`, `valueChanges`, SDK cung cấp stream), cách này thường rõ hơn việc tự tạo/hủy một subscription trong mỗi lượt `effect`.

Ví dụ facade chuyển Signal lựa chọn thành Observable và trả một luồng trạng thái:

```ts
import { Injectable, inject, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import {
  Observable,
  catchError,
  concat,
  map,
  of,
  shareReplay,
  switchMap,
} from 'rxjs';

interface Equipment {
  readonly id: string;
  readonly title: string;
}

type EquipmentView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly id: string }
  | { readonly kind: 'success'; readonly item: Equipment }
  | { readonly kind: 'failure'; readonly id: string; readonly message: string };

@Injectable()
export class EquipmentDetailFacade {
  private readonly http = inject(HttpClient);
  private readonly selectedId = signal<string | null>(null);

  // Bridge được tạo MỘT LẦN trong injection context của service.
  private readonly id$ = toObservable(this.selectedId);

  readonly view$: Observable<EquipmentView> = this.id$.pipe(
    switchMap(id => {
      if (id === null) {
        return of<EquipmentView>({ kind: 'idle' });
      }

      const result$ = this.http.get<Equipment>(
        '/api/equipment/' + encodeURIComponent(id),
      ).pipe(
        map((item): EquipmentView => ({ kind: 'success', item })),
        catchError(() => of<EquipmentView>({
          kind: 'failure',
          id,
          message: 'Không thể tải thiết bị.',
        })),
      );

      return concat(
        of<EquipmentView>({ kind: 'loading', id }),
        result$,
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  select(id: string | null): void {
    this.selectedId.set(id);
  }
}
```

Ở đây:

- `selectedId` là Signal nguồn, còn `toObservable` tạo một bridge Observable để sử dụng các toán tử RxJS.
- `switchMap` chịu trách nhiệm unsubscribe request cũ khi outer phát ID mới. Đây là điều kiện hủy **theo emission đã đến RxJS**, không phải lời hứa hủy ngay chính xác tại dòng `selectedId.set()`.
- `catchError` nằm **bên trong inner HTTP**, nên một lần lỗi chỉ trở thành state `failure`, không làm dòng ID ngừng nhận những thay đổi tiếp theo.
- `shareReplay` được tạo một lần trên `view$`, cho những subscriber cùng instance dùng chung upstream và nhận state gần nhất.
- `id === null` vẫn đi vào `switchMap`, giúp hủy request cũ và phát `idle`. Nếu lọc bỏ `null` trước `switchMap`, hành động bỏ chọn sẽ không làm hủy inner.

**Ranh giới thời gian cần hiểu:** `toObservable(signal)` phát các giá trị theo cơ chế ổn định/effect của Signals; nhiều lần `set()` liên tiếp đồng bộ có thể được hợp nhất trước khi Observable phát. Khi nghiệp vụ cần ghi nhận **từng lệnh** (lưu từng giao dịch hoặc xử lý từng lần nhấn), hãy dùng một nguồn sự kiện/lệnh thích hợp thay vì mong bridge Signal lưu đầy đủ lịch sử.

`HttpClient.get<Equipment>` chỉ khai báo kiểu TypeScript; nếu phải xác thực response từ bên ngoài, dùng `get<unknown>` và parse ở data-access service. Đối với trạng thái đồng bộ trong template, có thể dùng `AsyncPipe` để đọc `view$` hoặc `toSignal(view$, { initialValue: { kind: 'idle' } })` tạo một lần.

### Chọn kỹ thuật theo nguồn

| Tác vụ | Lựa chọn thường rõ nhất | Teardown |
|---|---|---|
| Một timer tạo khi Signal đổi | `effect(onCleanup)` | `clearTimeout`/`clearInterval` |
| Listener của SDK không cung cấp Observable | `effect(onCleanup)` | Hàm `unsubscribe/dispose` của SDK |
| Stream dữ liệu `watch(id): Observable<T>` | Luồng ID + `switchMap` | Unsubscribe inner cũ |
| HTTP tìm kiếm theo bộ lọc | `switchMap`, state union và `catchError` trong inner | Unsubscribe HTTP cũ ở client |
| Thao tác ghi bắt buộc hoàn tất | `concatMap`/`mergeMap`/`exhaustMap` tùy chính sách | Không bỏ lệnh cũ chỉ vì có lệnh mới |
| Thư viện imperative cần tạo và destroy instance | `effect(onCleanup)` hoặc hook vòng đời phù hợp | `destroy()/dispose()` |

`effect(onCleanup)` và `switchMap` không đối nghịch: chúng giải quyết teardown ở **hai ranh giới** khác nhau. Hãy dùng mức trừu tượng gần với nguồn dữ liệu nhất và tránh tạo subscription lồng nhau không cần thiết.

## 11. Tránh dùng effect để truyền state dẫn xuất

Một lỗi phổ biến khi mới học Signals là tạo thêm một Signal phụ và dùng effect để **chép giá trị** từ Signal nguồn:

```ts
import { computed, effect, signal } from '@angular/core';

const items = signal<readonly string[]>([]);
const total = signal(0);

// Không nên cho một phép tính thuần:
effect(() => {
  total.set(items().length);
});
```

`total` và `items` có thể ở trạng thái lệch nhau giữa một lần `items.set(...)` và lúc effect thực sự được thực thi. Còn nếu callback effect vừa đọc vừa ghi những Signal có quan hệ vòng, có thể tạo vòng cập nhật hoặc làm luồng trạng thái khó dự đoán.

Thay bằng:

```ts
const items = signal<readonly string[]>([]);
const total = computed(() => items().length);
```

`computed` cung cấp giá trị dẫn xuất đồng bộ theo dependency, có cache và không tạo side effect bên ngoài. Các ví dụ thuộc tính như `visibleListings`, `isValid`, `totalPrice` hoặc `selectedCount` thường nên là computed. `effect` chỉ được dùng khi thực sự cần đồng bộ sang một hệ thống nằm **ngoài** đồ thị trạng thái Angular.

### Không cập nhật cờ `loading` tùy tiện trong callback cleanup

```ts
effect((onCleanup) => {
  const id = this.selectedId();
  this.loading.set(true);

  const task = startExternalTask(id);
  onCleanup(() => {
    task.cancel();
    this.loading.set(false);
  });
});
```

Với một task A, khi chuyển sang B, callback cleanup của A có thể đặt `loading = false` ngay sát lúc task B bắt đầu. Nếu còn có callback khác cập nhật cùng cờ, UI có thể nhấp nháy hoặc đi vào trạng thái mâu thuẫn. Thay vì dùng một Boolean chung bị nhiều lượt ghi, ưu tiên **union state theo lượt** (ví dụ `{kind:'loading', id}` và `{kind:'success', id, data}`) cùng hàng rào kiểm tra request hiện hành.

Một cleanup thông thường nên **dọn tài nguyên**; các chuyển pha thành công/thất bại được phát từ kết quả của lượt còn hợp lệ. Nếu cần state riêng cho `cancelled`, hãy thiết kế sự kiện hủy đó rõ nghĩa thay vì xem mọi cleanup đều là thành công hoặc lỗi.

## 12. `EffectRef`, `DestroyRef` và `manualCleanup`

Effect tạo trong injection context của component/directive/service mặc định được tự dọn khi context sở hữu bị destroy. Với các tài nguyên chỉ cần dọn lúc component bị hủy, Angular còn có `DestroyRef` và `takeUntilDestroyed`.

| Cơ chế | Khi nào chạy? | Công việc phù hợp |
|---|---|---|
| `onCleanup(callback)` của `effect` | Trước **lượt effect kế tiếp** và khi effect bị destroy | Dọn tài nguyên gắn với dependency của lượt hiện tại |
| `EffectRef.destroy()` | Khi chủ sở hữu gọi hủy effect | Dừng phản ứng và chạy cleanup của lượt hiện tại |
| `DestroyRef.onDestroy(callback)` | Khi scope Angular tương ứng bị phá hủy | Dọn tài nguyên tồn tại suốt vòng đời scope |
| `takeUntilDestroyed(destroyRef)` | Ngắt Observable khi scope bị destroy | Dọn subscription dài hạn của component/service |
| `switchMap` | Khi outer Observable phát giá trị mới hoặc subscription bị hủy | Ngắt subscription của inner cũ |

Một minh họa ngắn cho phép chủ động dừng effect trước khi component bị destroy:

```ts
import { Component, EffectRef, effect, signal } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-manual-stop',
  template: `
    <button type="button" (click)="stop()">Ngừng theo dõi</button>
    <p>Mã: {{ id() }}</p>
  `,
})
export class ManualStopComponent {
  readonly id = signal('E-01');
  private readonly watcher: EffectRef;

  constructor() {
    this.watcher = effect((onCleanup) => {
      const currentId = this.id();
      const intervalId = setInterval(() => console.log(currentId), 1000);
      onCleanup(() => clearInterval(intervalId));
    });
  }

  stop(): void {
    this.watcher.destroy(); // Dọn interval hiện tại và ngừng effect.
  }
}
```

Mặc định effect được tự dọn khi component bị destroy, nên **không bắt buộc gọi `stop()` nếu chỉ muốn cleanup tại lúc hủy component**. `EffectRef.destroy()` có ích khi người dùng nhấn dừng theo dõi trong khi component vẫn tồn tại. Effect đã bị destroy không tự chạy lại khi `id` đổi; muốn bắt đầu trở lại cần tạo một effect mới với quyền sở hữu phù hợp.

`effect(..., { manualCleanup: true })` tắt việc tự dọn effect theo `DestroyRef` mặc định; điều đó chuyển trách nhiệm **gọi `EffectRef.destroy()`** sang chủ sở hữu. Chỉ dùng khi thật sự có vòng đời quản lý thủ công rõ ràng, ví dụ một đối tượng cần sống ngoài scope tạo ban đầu. Nếu quên hủy, effect và tài nguyên của nó có thể tồn tại lâu hơn dự kiến.

Khi tạo effect ngoài injection context, phải truyền `Injector` hợp lệ:

```ts
import { Injector, effect, inject } from '@angular/core';

// Trong một service do Angular tạo:
private readonly injector = inject(Injector);

startTracking(): EffectRef {
  return effect((onCleanup) => {
    const id = this.selectedId();
    const unsubscribe = this.externalSdk.track(id);
    onCleanup(() => unsubscribe());
  }, { injector: this.injector });
}
```

Snippet trên là phần phương thức/field của một class Angular service, không phải code độc lập ở top level; `EffectRef`, `selectedId` và `externalSdk` là các thành phần đã được nêu trong bài. Cần tránh gọi `startTracking()` nhiều lần mà không quản lý các `EffectRef` được trả về, vì mỗi lần sẽ tạo **một effect mới**. Việc truyền `injector` giúp tạo effect đúng ngữ cảnh, nhưng không tự ngăn việc tạo nhiều effect.

## 13. Tài nguyên browser và SSR

Không phải môi trường Angular nào cũng có `window`, `document` hoặc `WebSocket` theo cách trình duyệt. Khi chạy SSR/hydration, các đoạn tạo kết nối trình duyệt trong effect cần bảo đảm chỉ chạy ở nơi API tồn tại, hoặc dùng một lớp abstraction an toàn cho server.

Một ví dụ liên kết WebSocket theo phòng:

```ts
import { isPlatformBrowser } from '@angular/common';
import { Component, PLATFORM_ID, effect, inject, signal } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-room-feed',
  template: '<p>Phòng: {{ roomId() ?? "Chưa chọn" }}</p>',
})
export class RoomFeedComponent {
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));
  readonly roomId = signal<string | null>(null);

  constructor() {
    effect((onCleanup) => {
      const room = this.roomId();
      if (!this.isBrowser || room === null || typeof WebSocket === 'undefined') {
        return; // Không tạo socket trên môi trường không hỗ trợ.
      }

      const socket = new WebSocket(
        'wss://example.invalid/rooms/' + encodeURIComponent(room),
      );
      const onMessage = (event: MessageEvent): void => {
        // Event từ kết nối cũ không được dùng để cập nhật phòng mới.
        if (this.roomId() !== room) {
          return;
        }
        console.log('Thông báo phòng:', event.data);
      };

      socket.addEventListener('message', onMessage);
      onCleanup(() => {
        socket.removeEventListener('message', onMessage);
        socket.close();
      });
    });
  }
}
```

`example.invalid` chỉ là địa chỉ tượng trưng **không phải endpoint hoạt động**. Khi dùng WebSocket thật, cần xử lý kết nối lỗi, xác thực, retry/backoff, trạng thái offline, dữ liệu không tin cậy và khả năng callback đến trước khi cleanup. `socket.close()` khởi tạo quá trình đóng kết nối, không bảo đảm backend ngừng mọi công việc ngay tại thời điểm gọi.

Không dùng một `effect` được tạo trong component làm nơi mở một kết nối toàn ứng dụng nếu kết nối phải sống lâu hơn component đó. Khi cần nguồn chung, đưa nó vào service ở đúng phạm vi DI và làm rõ **ai sở hữu connection, ai subscribe, ai gọi teardown**.

Với thao tác DOM phụ thuộc phần tử đã render, cũng cần chọn lifecycle/render hook thích hợp thay vì giả định `effect` chạy sau mọi lần DOM đã vẽ xong. Đặc biệt với một thư viện đồ họa cần chiều rộng/chiều cao thực của phần tử, phải kiểm tra điều kiện browser và thời điểm DOM sẵn sàng.

## 14. Kiểm thử cleanup bằng Angular `TestBed`

Đối với bài này, một test tốt phải xác minh **subscription cũ thật sự bị hủy**, không chỉ nhìn thấy giá trị cuối. Có thể dùng Observable giả có teardown để đếm số lần bắt đầu và kết thúc theo ID.

```ts
import {
  Component,
  Injectable,
  effect,
  inject,
  signal,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';

@Injectable()
class FakeEquipmentFeed {
  readonly started: string[] = [];
  readonly stopped: string[] = [];

  watch(id: string): Observable<string> {
    return new Observable<string>(() => {
      this.started.push(id);
      return () => this.stopped.push(id);
    });
  }
}

@Component({
  standalone: true,
  selector: 'app-effect-probe',
  template: '<p>{{ id() }}</p>',
})
class EffectProbeComponent {
  private readonly feed = inject(FakeEquipmentFeed);
  readonly id = signal('E-01');

  constructor() {
    effect((onCleanup) => {
      const selected = this.id();
      const subscription = this.feed.watch(selected).subscribe();
      onCleanup(() => subscription.unsubscribe());
    });
  }
}

describe('effect cleanup theo dependency', () => {
  it('dọn lượt cũ khi ID đổi và dọn lượt cuối khi destroy', async () => {
    await TestBed.configureTestingModule({
      imports: [EffectProbeComponent],
      providers: [FakeEquipmentFeed],
    }).compileComponents();

    const feed = TestBed.inject(FakeEquipmentFeed);
    const fixture = TestBed.createComponent(EffectProbeComponent);
    fixture.detectChanges();
    await fixture.whenStable();

    expect(feed.started).toEqual(['E-01']);
    expect(feed.stopped).toEqual([]);

    fixture.componentInstance.id.set('E-02');
    fixture.detectChanges();
    await fixture.whenStable();

    expect(feed.started).toEqual(['E-01', 'E-02']);
    expect(feed.stopped).toEqual(['E-01']);

    fixture.destroy();
    expect(feed.stopped).toEqual(['E-01', 'E-02']);
  });
});
```

`FakeEquipmentFeed.watch` không phát giá trị và không hoàn tất, nên subscription chỉ bị dọn khi một callback `unsubscribe` chạy. Test thấy rõ **một lượt mở → một lượt đóng**: E-01 được dọn trước khi E-02 được mở, rồi E-02 được dọn khi component bị destroy.

Trong các môi trường kiểm thử khác nhau, effect có thể được thực thi theo lịch của Angular; `fixture.detectChanges()` và `fixture.whenStable()` làm rõ ý định đồng bộ sau khi đổi Signal. Không nên đoán rằng một lệnh `id.set(...)` có nghĩa cleanup đã chạy trước dòng assert kế tiếp.

### Kiểm thử timer với đồng hồ giả lập

Với timer, kiểm thử cần xác nhận: một ID được đặt, timer cũ bị hủy sau khi effect đổi lượt, timer mới được chạy đúng số lần và không còn callback sau khi component destroy. Có thể dùng `fakeAsync/tick` trong Angular test:

```ts
import { fakeAsync, tick } from '@angular/core/testing';

// Đây là khung test: fixture được tạo cho component có effect + setTimeout.
it('hủy timer của lượt cũ', fakeAsync(() => {
  fixture.detectChanges();         // Cho effect lượt A được thực thi.
  fixture.componentInstance.id.set('B');
  fixture.detectChanges();         // Cho effect xử lý lượt B.

  tick(300);                       // Tiến đồng hồ kiểm thử.
  expect(externalCalls).toEqual(['B']);

  fixture.destroy();
}));
```

Đây là **khung minh họa**, không phải test đầy đủ độc lập: `fixture` và `externalCalls` phải được khai báo trong cấu hình test và callback timer của component phải thực sự ghi vào `externalCalls`. Trong test thực, cần kiểm tra chính xác cơ chế ổn định của phiên bản Angular đang sử dụng, đặc biệt nếu lịch effect và timer được kiểm soát bằng các scheduler khác nhau.

### Kiểm thử không để kết quả lỗi thời ghi state

Nếu tác vụ bên ngoài trả Promise, dùng một fake client có thể chủ động resolve theo thứ tự **A hoàn tất sau B**:

1. Chọn A và giữ Promise của A chưa resolve.
2. Chọn B, đồng bộ lượt effect và kiểm tra cleanup/abort của A.
3. Resolve kết quả B trước, xác nhận UI/state nhận B.
4. Resolve Promise A muộn, xác nhận state **vẫn thuộc B**.
5. Destroy component, xác nhận tài nguyên đang hoạt động được thu hồi.

Nếu client giả **không thể hủy công việc thật** mà chỉ có cờ `active`, test phải chứng minh callback sau khi bị hủy không ghi state. Nếu chỉ kiểm tra số lần `abort()`, bạn chưa chứng minh rằng một callback Promise bị resolve muộn sẽ không làm UI bị ghi đè.

## 15. Lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Mỗi lần đổi ID có thêm interval | Effect tạo `setInterval` nhưng không `clearInterval` | Đăng ký `onCleanup` ngay sau khi tạo timer |
| Listener chạy nhiều lần cho một sự kiện | Listener cũ không được remove, hoặc remove bằng callback khác | Giữ cùng handler và tháo đúng trong cleanup |
| Ngắt theo dõi nhưng WebSocket vẫn nhận tin | Không đóng socket/hủy subscription theo lượt | Dùng teardown của SDK/WebSocket và kiểm tra stale callback |
| Gọi `selectedId.set(B)` rồi cleanup chưa chạy ngay | Effect được lên lịch, không rerun đồng bộ cùng `set` | Phân biệt scheduling và cleanup; thêm hàng rào request hiện hành |
| Kết quả A đến muộn ghi đè B | Chỉ `abort` nhưng callback ngoài còn quyền ghi state | Kiểm tra ID/token/active trước khi cập nhật state |
| A → B → A rất nhanh vẫn chấp nhận kết quả A cũ | So sánh mỗi ID chưa phân biệt được lượt | Dùng request token/version tăng theo lệnh |
| `onCleanup` đăng ký trong `then(...)` | Lượt effect có thể bị thay thế trước lúc đăng ký | Đăng ký cleanup đồng bộ khi tạo tài nguyên |
| Đóng tài nguyên nhưng báo lỗi cho người dùng | Xem `AbortError`/unsubscribe như lỗi mạng | Bỏ qua lỗi của lượt đã chủ động hủy |
| Effect luôn ghi một Signal derived | Dùng side effect thay vì `computed` | Dùng computed để diễn đạt trạng thái dẫn xuất |
| `takeUntilDestroyed` không hủy request khi đổi ID | Nó chỉ ngắt tại destroy scope | Dùng `onCleanup` theo lượt hoặc `switchMap` theo emission |
| Quên hủy `manualCleanup` effect | Không còn auto-destroy theo scope | Giữ `EffectRef` và gọi `destroy()` rõ ràng |
| HTTP gửi nhiều lần dù view chỉ đổi trạng thái | Tạo subscription trong nhiều effect/getter | Gom luồng và chọn nơi sở hữu subscription |
| Tưởng abort có thể rollback thanh toán | Teardown client không quyết định backend | Thiết kế idempotency/xác nhận ở server |
| Tạo socket trên SSR | API browser không sẵn có | Kiểm tra platform hoặc dùng lớp adapter |
| `untracked` che đi thay đổi cần phản ứng | Loại một dependency thực sự quan trọng | Chỉ untrack những lần đọc không có ý nghĩa trigger |

## 16. Bài tập thực hành: theo dõi một thiết bị cho thuê

Một màn hình quản lý **thiết bị đang thuê** có `selectedId: WritableSignal<string | null>`. Người dùng có thể chọn `E-01`, chuyển `E-02`, bỏ chọn (`null`), rồi chọn lại `E-01`. Hệ thống có ba loại công việc bên ngoài:

- Timer báo “đã theo dõi thiết bị” sau 500 ms nếu người dùng không đổi lựa chọn.
- SDK thời gian thực có `watch(id): Observable<EquipmentEvent>` phát thay đổi trạng thái thuê; teardown của Observable ngừng lắng nghe.
- API lấy chi tiết `GET /api/equipment/:id` có thể phản hồi chậm, lỗi hoặc nhận lệnh hủy.

State UI phải là một trong bốn trường hợp:

```ts
type EquipmentView =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly id: string }
  | { readonly kind: 'success'; readonly id: string; readonly title: string }
  | { readonly kind: 'failure'; readonly id: string; readonly message: string };
```

Các yêu cầu:

1. Viết effect đợi 500 ms sau khi chọn ID rồi gọi callback của widget. Dùng `onCleanup` để dọn timer cũ và dọn khi component destroy. Với `selectedId = null`, không tạo timer.
2. Viết effect đăng ký `sdk.watch(id)` khi ID khác `null`; khi ID đổi, dọn subscription cũ rồi mới subscribe nguồn mới.
3. Giải thích vì sao `takeUntilDestroyed` một mình **không đủ** để ngắt `sdk.watch('E-01')` khi component còn sống nhưng người dùng đã chọn E-02.
4. Thiết kế cơ chế hủy request `fetch` với `AbortController` và cờ hiệu lực; trước khi cập nhật `success/failure`, phải kiểm tra kết quả còn thuộc lượt đang chọn.
5. Giả sử người dùng chọn A → B → A rất nhanh. Bổ sung **request version** vào sự kiện lựa chọn để phân biệt hai lượt A, kể cả khi ID giống nhau.
6. Viết phiên bản thay thế bằng `toObservable(selectedId).pipe(switchMap(...))` cho HTTP. Phân biệt thời điểm `selectedId.set(B)` với thời điểm Observable bridge thực sự phát B và hủy inner A.
7. Viết test `TestBed` với service giả đếm `started/stopped`; xác nhận E-01 được dọn khi effect chuyển sang E-02, và E-02 được dọn khi fixture bị destroy.
8. Viết test Promise giả trả B trước A; xác nhận dữ liệu lỗi thời của A không được ghi đè B. Thêm test trường hợp API trả lỗi nhưng UI vẫn có thể chọn thiết bị khác.

### Gợi ý tự đối chiếu

Một thiết kế phiên bản hóa đơn giản là giữ một Signal chứa **cả ID và số thứ tự lựa chọn**, chẳng hạn `selection = signal({ id: null as string | null, version: 0 })`. Mỗi lần chọn, kể cả cùng ID, dùng `selection.update(previous => ({ id: nextId, version: previous.version + 1 }))`. Lượt effect lưu `const { id, version } = selection()`; callback bất đồng bộ chỉ ghi state khi `selection().version === version` và tài nguyên chưa bị cleanup. Nhờ vậy, A cũ không thể được nhận nhầm là A mới sau chuỗi A → B → A.

Nếu SDK đã trả Observable, `switchMap` thường cho phép mô hình hóa việc chuyển nguồn gọn hơn việc subscribe thủ công trong effect. Timer/SDK imperative vẫn có thể dùng `onCleanup` khi đó là nơi sở hữu vòng đời tài nguyên hợp lý. Không gọi `set()/update()` để truyền state derived nếu `computed` đã mô tả được.

## 17. Ghi nhớ

**`onCleanup` là hợp đồng dọn tài nguyên của từng lượt `effect`.** Khi dependency thay đổi và effect chạy lại, Angular thực hiện cleanup của lượt trước; khi effect bị destroy, cleanup của lượt đang hoạt động cũng chạy. Hãy đăng ký cleanup đồng bộ ngay lúc tạo timer, listener, subscription, socket hoặc controller, thay vì đợi công việc bất đồng bộ hoàn thành.

Một Signal `set()` không bảo đảm cleanup đã chạy ngay trong cùng call stack. Với kết quả bất đồng bộ, **teardown và hàng rào kiểm tra lượt hiện hành** phải phối hợp để tránh dữ liệu cũ ghi đè UI. Dùng `computed` cho dữ liệu dẫn xuất thuần; dùng `switchMap` khi nguồn bất đồng bộ đã là Observable; dùng `takeUntilDestroyed` cho vòng đời component và `EffectRef.destroy()` khi cần dừng effect chủ động. Cuối cùng, kiểm thử **tài nguyên được tạo, được hủy, và kết quả nào được quyền cập nhật state**, không chỉ kiểm tra nội dung DOM ở thời điểm cuối.
