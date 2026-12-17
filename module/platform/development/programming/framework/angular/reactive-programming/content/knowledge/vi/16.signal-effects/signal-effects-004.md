# Quản lý cleanup khi effect chạy lại hoặc owner bị hủy

Một component Angular dùng **Signals** để lưu bộ lọc hiện tại. Khi bộ lọc đổi, một **effect** đăng ký sự kiện ở thư viện biểu đồ, mở kết nối dữ liệu hoặc khởi chạy timer để đồng bộ giao diện. Nếu mỗi lần chạy effect chỉ **tạo thêm tài nguyên** mà không dọn tài nguyên của lần trước, ứng dụng dễ có nhiều listener, nhiều subscription HTTP, timer chồng nhau, hoặc callback cũ sửa dữ liệu của lần lựa chọn mới.

**Cleanup trong effect** là cơ chế giải phóng tài nguyên **của một lượt chạy effect**. Angular cho phép đăng ký callback bằng **onCleanup**. Khi effect chuẩn bị chạy lại do dependency Signal đổi, Angular dọn công việc thuộc lượt trước; khi effect bị destroy cùng owner, Angular cũng dọn lượt đang hoạt động. Điều quan trọng là quản lý đúng **hai ranh giới**: **lượt chạy hiện hành** và **vòng đời của owner**.

Bài thuộc chương **Effect và side effect** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng tới tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **quản lý cleanup khi effect chạy lại hoặc owner bị hủy**: chọn nguồn lực nào cần dọn, thời điểm dọn, owner nào sở hữu và cách chứng minh bằng kiểm thử.

Sau bài này, người học có thể:

1. Giải thích vòng đời của **effect** và hai thời điểm **onCleanup** được gọi: **trước lượt chạy kế tiếp** và **khi effect bị destroy**.
2. Phân biệt **effect((onCleanup) => ...)** với **computed**, **DestroyRef.onDestroy** và **RxJS finalize/takeUntilDestroyed**.
3. Dọn đúng **setInterval, setTimeout, event listener, Observable subscription, AbortController** và đối tượng thư viện ngoài.
4. Tránh race condition khi yêu cầu cũ trả kết quả sau khi Signal lựa chọn đã đổi.
5. Chọn phạm vi **component effect**, **service effect**, **EffectRef**, **injector** và **manualCleanup** cho đúng owner.
6. Viết test xác minh **mỗi lượt chạy có đúng một teardown**, không có listener/timer/subscription tồn dư, và callback cũ không ghi đè state.
7. Quyết định lúc nào **effect không phải công cụ tốt nhất**, thay bằng **computed, RxJS switchMap, toSignal hoặc NgRx effect**.

## 1. Một effect có vòng đời như thế nào?

Trong Angular, **effect** đăng ký một hàm thực hiện side effect và theo dõi **những Signal được đọc trong lượt chạy**. Khi một Signal thuộc dependency thay đổi theo chính sách equality, Angular có thể lên lịch effect chạy lại.

~~~typescript
import { Component, effect, signal } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-filter-log',
  template: '<button (click)="next()">Đổi bộ lọc</button>',
})
export class FilterLogComponent {
  readonly filterId = signal('all');

  constructor() {
    effect(() => {
      console.log('Bộ lọc hiện tại:', this.filterId());
    });
  }

  next(): void {
    this.filterId.set('active');
  }
}
~~~

**effect** chạy ít nhất một lần trong vòng đời thích hợp của nó, rồi có thể chạy lại khi dependency thay đổi. Nó không chạy lại vì mọi property của object thay đổi ngầm: nếu Signal chứa object và code chỉ mutate property nhưng không thông báo Signal, effect không tự phát hiện mutation đó.

**Một lượt chạy** có thể tạo tài nguyên cần giữ tới khi lượt tiếp theo thay thế nó. Thay vì tự viết danh sách tài nguyên trong component rồi nhớ dọn ở nhiều nơi, ta gắn teardown ngay vào **lượt chạy đã tạo tài nguyên ấy**.

### Hai ranh giới hủy phải được tách bạch

| Ranh giới | Điều gì đã xảy ra? | Tài nguyên nào nên được dọn? |
| --- | --- | --- |
| **Effect rerun** | Dependency thay đổi, lượt mới sẽ thay thế lượt cũ | Timer/listener/subscription liên quan tới **giá trị của lượt cũ** |
| **Effect destroy** | Owner Angular bị destroy hoặc EffectRef.destroy() được gọi | Mọi tài nguyên thuộc **lượt hiện hành**, và ngừng các lượt về sau |
| **Tác vụ tự hoàn tất** | HTTP complete, timer một lần đã chạy, listener bên ngoài tự đóng | Nguồn có thể đã tự dọn; cleanup vẫn cần an toàn nếu được gọi |
| **Người dùng hủy phiên nhưng owner còn sống** | Nút Cancel, đóng panel, đổi route con | Có thể cần tín hiệu hủy nghiệp vụ riêng hoặc Signal điều khiển effect |

**Rerun không phải destroy**. Effect có thể dọn tài nguyên cũ rồi tiếp tục tạo tài nguyên mới. **Destroy** chấm dứt effect, không còn lượt chạy kế tiếp.

## 2. API onCleanup: đăng ký callback của một lượt chạy

API cốt lõi:

~~~typescript
import { effect } from '@angular/core';

effect((onCleanup) => {
  // Đọc các Signal được theo dõi và tạo tài nguyên cho lượt này.
  const resource = createResource();

  // Khi lượt này không còn hợp lệ, giải phóng resource.
  onCleanup(() => {
    resource.dispose();
  });
});
~~~

Trong đoạn code minh họa, **createResource** là hàm giả định trả object có phương thức **dispose()**. Điểm quan trọng là **onCleanup nhận một hàm callback**, không phải giá trị trả về từ effect.

Đừng nhầm với cú pháp **return cleanup** của một số framework khác. Trong Angular, hãy truyền callback tới **onCleanup**:

~~~typescript
// SAI VỀ HỢP ĐỒNG ANGULAR EFFECT:
effect(() => {
  const timer = setInterval(() => console.log('tick'), 1000);

  return () => clearInterval(timer);
  // Hàm được return không phải cơ chế đăng ký cleanup của effect.
});

// ĐÚNG:
effect((onCleanup) => {
  const timer = setInterval(() => console.log('tick'), 1000);

  onCleanup(() => clearInterval(timer));
});
~~~

Có thể đăng ký **nhiều cleanup callbacks** trong cùng một lượt chạy, nhưng thường gom các tài nguyên thuộc cùng một công việc vào một callback giúp nhìn rõ thứ tự và trách nhiệm. Callback nên **idempotent** hoặc ít nhất an toàn khi tài nguyên đã tự đóng; không giả định rằng chỉ có cleanup mới có thể khiến tài nguyên kết thúc.

### Cleanup không phát biểu tác vụ đã thành công

~~~typescript
effect((onCleanup) => {
  const id = selectedId();
  console.log('Bắt đầu theo dõi:', id);

  onCleanup(() => {
    console.log('Ngừng theo dõi:', id);
  });
});
~~~

Log **'Ngừng theo dõi'** xuất hiện khi **selectedId đổi** hoặc effect bị destroy. Nó **không** cho biết đã tải thành công dữ liệu ID đó. Nếu đang quản lý HTTP, cần phân loại **success**, **error**, **canceled** từ kết quả/luồng riêng. Callback cleanup chỉ có nghĩa rằng công việc của lượt đó **không còn được owner tiếp tục giữ**.

## 3. Timeline: cleanup trước lượt mới và khi owner bị hủy

Giả sử **selectedId** lần lượt nhận A, B, C; effect có đăng ký listener cho từng ID:

~~~text
t0: owner khởi tạo
    effect chạy với A
    └─ đăng ký resource(A), onCleanup(A)

t1: selectedId đổi sang B
    ├─ cleanup(A) trước khi lượt B chạy
    └─ effect chạy với B, đăng ký resource(B), onCleanup(B)

t2: selectedId đổi sang C
    ├─ cleanup(B) trước lượt C
    └─ effect chạy với C, đăng ký resource(C), onCleanup(C)

t3: owner bị destroy
    └─ cleanup(C); effect không chạy thêm lượt nào
~~~

**Bất biến mong muốn:** khi mỗi lượt effect chỉ sở hữu một subscription/listener, số resource đang mở từ effect đó không vượt quá một sau các lần rerun hoàn tất, và bằng không khi owner bị destroy.

Cần lưu ý rằng **effect không được hứa chạy đồng bộ ngay trong lời gọi signal.set**. Angular lên lịch thực thi effect cùng cơ chế đồng bộ/change detection của nó, và có thể gom những thay đổi diễn ra nhanh. Không được thiết kế nghiệp vụ dựa trên giả định rằng **set(A); set(B); set(C)** sẽ tạo đủ ba lượt effect và ba lượt cleanup.

Nếu trạng thái đổi liên tiếp trước lúc effect thực sự chạy, effect có thể chỉ thấy **giá trị cuối phù hợp**. Vì vậy:

- **Mỗi lượt chạy effect thực sự** cần có cleanup tương ứng.
- Không đồng nhất **số lần gọi set** với **số lượt chạy effect**.
- Không dùng effect như hàng đợi phải xử lý tất cả sự kiện; trường hợp đó thường phù hợp với **Observable** hoặc action stream hơn.

## 4. Ví dụ đầy đủ: timer phụ thuộc vào Signal

Một component hiển thị bộ đếm được tick theo một chu kỳ do người dùng chọn. Khi chu kỳ đổi, phải **dừng interval cũ** trước khi tạo interval mới; khi component rời màn hình, timer cuối cũng phải dừng.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  effect,
  signal,
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-refresh-clock',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './refresh-clock.html',
})
export class RefreshClockComponent {
  readonly intervalMs = signal(1000);
  readonly ticks = signal(0);

  constructor() {
    effect((onCleanup) => {
      const delay = this.intervalMs();

      const handle = setInterval(() => {
        this.ticks.update((count) => count + 1);
      }, delay);

      onCleanup(() => clearInterval(handle));
    });
  }

  setIntervalMs(value: number): void {
    if (!Number.isFinite(value) || value < 100) return;
    this.intervalMs.set(value);
  }
}
~~~

Template:

~~~html
<p>Đã chạy {{ ticks() }} lượt.</p>

<label for="refresh-ms">Chu kỳ</label>
<select
  id="refresh-ms"
  #chosen
  (change)="setIntervalMs(+chosen.value)"
>
  <option value="1000">1 giây</option>
  <option value="500">0,5 giây</option>
  <option value="2000">2 giây</option>
</select>
~~~

Dòng quan trọng:

~~~typescript
effect((onCleanup) => {
  const delay = this.intervalMs(); // Dependency của effect.
  const handle = setInterval(() => {
    this.ticks.update((count) => count + 1);
  }, delay);
  onCleanup(() => clearInterval(handle));
});
~~~

Effect theo dõi **intervalMs** vì nó được đọc đồng bộ trong lượt chạy. Callback của **setInterval** chỉ cập nhật **ticks**, không đọc ticks để tạo dependency mới cho effect. Khi **ticks** tăng, effect thiết lập timer **không cần rerun**; nếu không, mỗi tick có thể vô tình tạo lại timer.

### Nếu bỏ cleanup thì sao?

~~~typescript
effect(() => {
  const delay = this.intervalMs();
  setInterval(() => this.ticks.update((n) => n + 1), delay);
});
~~~

Mỗi lần **intervalMs** đổi và effect rerun, một interval mới được tạo; interval cũ vẫn chạy. Component có thể đếm nhanh dần, tiêu thụ CPU và tiếp tục bị giữ trong bộ nhớ bởi callback timer sau khi UI rời đi. Cleanup giải quyết đúng tài nguyên thuộc từng lượt chạy.

### SSR và môi trường thực thi

Nếu effect được khởi tạo trong môi trường server-side rendering, timer/listener trình duyệt cần được giới hạn theo yêu cầu ứng dụng. Với những side effect dựa vào **window/document**, hãy kiểm tra môi trường trình duyệt và dùng cơ chế lifecycle phù hợp; cleanup không tự khiến việc truy cập DOM ở SSR trở nên hợp lệ.


## 5. DOM event listener: đăng ký và gỡ cùng một handler

Một tình huống khác là component muốn lắng nghe bàn phím chỉ khi một **panel** đang mở. Khi panel đóng, listener cần bị gỡ ngay **dù component chủ vẫn tồn tại**. Khi component bị destroy trong lúc panel mở, listener cũng phải bị gỡ.

~~~typescript
import { isPlatformBrowser } from '@angular/common';
import {
  Component,
  PLATFORM_ID,
  effect,
  inject,
  signal,
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-shortcut-panel',
  template: './shortcut-panel.html',
})
export class ShortcutPanelComponent {
  private readonly platformId = inject(PLATFORM_ID);

  readonly isOpen = signal(false);
  readonly escapeCount = signal(0);

  constructor() {
    effect((onCleanup) => {
      if (!isPlatformBrowser(this.platformId) || !this.isOpen()) {
        return;
      }

      const onKeydown = (event: KeyboardEvent): void => {
        if (event.key === 'Escape') {
          this.escapeCount.update((count) => count + 1);
          this.isOpen.set(false);
        }
      };

      window.addEventListener('keydown', onKeydown);

      onCleanup(() => {
        window.removeEventListener('keydown', onKeydown);
      });
    });
  }

  open(): void {
    this.isOpen.set(true);
  }
}
~~~

Template:

~~~html
<button type="button" (click)="open()">Mở panel</button>

@if (isOpen()) {
  <section>
    <h2>Panel</h2>
    <p>Nhấn Escape để đóng.</p>
  </section>
}

<p>Số lần nhấn Escape hợp lệ: {{ escapeCount() }}</p>
~~~

Các điểm cần quan sát:

1. Effect đọc **isOpen()** để biết có phải đăng ký listener hay không.
2. Khi panel mở, nó tạo **một handler** và đăng ký với **window**.
3. Khi người dùng nhấn Escape, **isOpen** thành false. Ở lượt xử lý effect tiếp theo, Angular chạy cleanup của lượt mở panel và gỡ handler.
4. Nếu component bị destroy trước khi panel đóng, cleanup vẫn chạy và gỡ handler.
5. **escapeCount** được cập nhật trong callback sự kiện, không cần effect đăng ký listener theo dõi count.

**Cùng một function reference** phải được dùng trong cả **addEventListener** và **removeEventListener**. Viết hai arrow function có nội dung giống nhau nhưng khác reference sẽ **không gỡ được handler cũ**.

Nếu chỉ cần gắn listener khi một DOM element con tồn tại, một **directive/component con** có thể là owner tự nhiên hơn một effect ở component cha. Cleanup bằng onCleanup là giải pháp tốt khi điều kiện đăng ký **thay đổi trong lúc owner vẫn sống**.

## 6. Đồng bộ thư viện ngoài: dispose instance theo tham số

Side effect thích hợp với **effect** khi bạn cần đồng bộ state Signal tới một hệ thống **không phải Signal**: bản đồ, chart, media player, editor, hoặc một SDK có phương thức **connect/dispose**.

Giả sử thư viện ngoài trả một handle cho một luồng dữ liệu biểu đồ:

~~~typescript
type ChartSubscription = {
  dispose(): void;
};

interface ChartAdapter {
  subscribeToSymbol(
    symbol: string,
    listener: (value: number) => void,
  ): ChartSubscription;
}
~~~

Dùng effect:

~~~typescript
import { effect, signal } from '@angular/core';

const symbol = signal('AAPL');
const lastPrice = signal<number | null>(null);

// chartAdapter là một dependency được cung cấp sẵn.
effect((onCleanup) => {
  const currentSymbol = symbol();

  const handle = chartAdapter.subscribeToSymbol(
    currentSymbol,
    (price) => lastPrice.set(price),
  );

  onCleanup(() => handle.dispose());
});
~~~

Trong ví dụ này, **ChartAdapter/chartAdapter** là API minh họa, không phải thư viện Angular có sẵn. Khi **symbol** đổi, callback cleanup của symbol cũ giải phóng subscription; sau đó effect đăng ký symbol mới. Khi owner bị destroy, subscription symbol cuối cũng được dọn.

**Không đóng toàn bộ chart widget** nếu widget được dùng chung cho nhiều component và effect chỉ sở hữu một subscription của nó. Cleanup phải giải phóng **đúng thứ resource do lượt chạy tạo và sở hữu**. Nếu widget là singleton, gọi **chartAdapter.destroy()** từ cleanup của một consumer có thể làm hỏng các consumer khác.

### Chọn mức độ cleanup cho đúng

| Tài nguyên được tạo | Teardown tương ứng |
| --- | --- |
| Timer từ **setInterval** | **clearInterval(handle)** |
| Timer từ **setTimeout** | **clearTimeout(handle)** nếu chưa chạy |
| Listener từ **addEventListener** | **removeEventListener** cùng target/type/handler/options phù hợp |
| Subscription từ **Observable.subscribe** | **subscription.unsubscribe()** |
| Callback SDK đăng ký qua **subscribeToSymbol** | **handle.dispose()** hoặc phương thức được SDK cung cấp |
| Request qua **fetch** có AbortSignal | **controller.abort()** |
| Animation frame bằng **requestAnimationFrame** | **cancelAnimationFrame(id)** nếu đang chờ |
| Resource theo một phiên độc lập | Dọn khi **phiên hết hiệu lực**, không chỉ khi component bị destroy |

Nếu tài nguyên có nhiều consumer, owner của resource cần xác định rõ. Cleanup của một effect không nên tự ý đóng một nguồn dùng chung mà nó **không sở hữu**.

## 7. RxJS subscription bên trong effect: cleanup bằng unsubscribe

Đôi khi effect cần đăng ký một Observable khi một Signal điều khiển thay đổi. Khi đó, **onCleanup** có thể hủy **subscription của lượt chạy cũ**.

~~~typescript
import { Component, effect, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { interval, switchMap } from 'rxjs';

type Status = { activeJobs: number };

@Component({
  standalone: true,
  selector: 'app-status-polling',
  template: './status-polling.html',
})
export class StatusPollingComponent {
  private readonly http = inject(HttpClient);

  readonly projectId = signal<string | null>(null);
  readonly status = signal<Status | null>(null);

  constructor() {
    effect((onCleanup) => {
      const id = this.projectId();

      if (id === null) {
        this.status.set(null);
        return;
      }

      const subscription = interval(5000).pipe(
        // Minh họa: mỗi 5 giây có thể thay request cũ.
        switchMap(() =>
          this.http.get<Status>(
            '/api/projects/' + encodeURIComponent(id) + '/status',
          ),
        ),
      ).subscribe({
        next: (value) => this.status.set(value),
        error: (error) => console.error('Lỗi polling', error),
      });

      onCleanup(() => subscription.unsubscribe());
    });
  }
}
~~~

Ví dụ này khởi tạo **interval(5000)** nên request đầu tiên chỉ được gửi **sau 5 giây**. Nếu muốn gọi ngay khi chọn project rồi thăm dò mỗi 5 giây, dùng **timer(0, 5000)** thay cho interval; đây là quyết định trải nghiệm và tải server.

Giải thích vòng đời:

- **projectId** là dependency của effect.
- Subscription được tạo cho một ID cụ thể và được giữ trong biến **subscription** của lượt chạy đó.
- Khi **projectId** đổi, onCleanup unsubscribe cả polling subscription cũ; các inner HttpClient đang hoạt động cũng được hủy theo cơ chế của chuỗi RxJS.
- Khi component bị destroy, subscription của project hiện tại được dọn.
- Error chưa được bắt bên trong có thể kết thúc polling; nếu muốn tiếp tục sau lỗi, cần **catchError** trong inner HTTP hoặc chính sách retry thích hợp.

**Dùng RxJS chỉ một tầng thường đơn giản hơn:** nếu source ban đầu đã là Observable như **FormControl.valueChanges**, route params hoặc một Subject chứa ID, hãy dùng **switchMap**, **timer**, **takeUntilDestroyed** và **toSignal/AsyncPipe** để quản lý toàn bộ luồng. Không cần thêm effect chỉ để dựng và hủy một subscription mà RxJS đã biểu đạt được.

### Phân biệt hai loại cleanup

~~~text
Angular effect rerun hoặc destroy
        │
        └── onCleanup(() => subscription.unsubscribe())
                         │
                         └── RxJS teardown của chuỗi
                               ├── dừng timer
                               ├── hủy HTTP inner đang chạy
                               └── gọi finalize liên quan
~~~

**onCleanup** là cơ chế của Angular effect; **unsubscribe/finalize** là cơ chế của RxJS. Khi kết hợp, onCleanup ra lệnh chấm dứt subscription, còn RxJS thực hiện teardown tương ứng. Không có nghĩa callback **finalize** báo request thành công: nó cũng chạy do unsubscribe.

## 8. Tránh stale response: cleanup phải ngăn lượt cũ ghi đè lượt mới

Một lỗi rất phổ biến: khi **selectedId** chuyển từ A sang B, request A chậm và trả sau request B. Nếu kết quả A vẫn được áp dụng, UI hiển thị dữ liệu sai ID.

Ví dụ sai về quyền sở hữu request:

~~~typescript
effect(() => {
  const id = this.selectedId();

  if (!id) return;

  // KHÔNG CÓ CLEANUP:
  this.http.get<Product>(
    '/api/products/' + encodeURIComponent(id),
  ).subscribe((product) => {
    this.state.set({ status: 'success', product });
  });
});
~~~

Sau mỗi lượt effect, một subscription mới được tạo nhưng subscription cũ **không được hủy**. Request A có thể phát dữ liệu sau khi selectedId đã thành B. Đây còn là rủi ro giữ tài nguyên khi component bị destroy.

### Mẫu effect có cleanup và state theo request

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  effect,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';

type Product = { id: string; name: string };

type ProductState =
  | { status: 'idle' }
  | { status: 'loading'; id: string }
  | { status: 'success'; id: string; product: Product }
  | { status: 'error'; id: string; message: string };

@Component({
  standalone: true,
  selector: 'app-product-details',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './product-details.html',
})
export class ProductDetailsComponent {
  private readonly http = inject(HttpClient);

  readonly selectedId = signal<string | null>(null);
  readonly state = signal<ProductState>({ status: 'idle' });

  constructor() {
    effect((onCleanup) => {
      const id = this.selectedId();

      if (id === null) {
        this.state.set({ status: 'idle' });
        return;
      }

      this.state.set({ status: 'loading', id });

      const subscription = this.http
        .get<Product>('/api/products/' + encodeURIComponent(id))
        .subscribe({
          next: (product) => {
            this.state.set({
              status: 'success',
              id,
              product,
            });
          },
          error: () => {
            this.state.set({
              status: 'error',
              id,
              message: 'Không thể tải sản phẩm.',
            });
          },
        });

      onCleanup(() => subscription.unsubscribe());
    });
  }

  selectProduct(id: string): void {
    this.selectedId.set(id);
  }
}
~~~

Template:

~~~html
@let view = state();

@switch (view.status) {
  @case ('idle') {
    <p>Chọn sản phẩm.</p>
  }
  @case ('loading') {
    <p role="status">Đang tải {{ view.id }}...</p>
  }
  @case ('success') {
    <h2>{{ view.product.name }}</h2>
  }
  @case ('error') {
    <p role="alert">{{ view.message }}</p>
  }
}
~~~

**Giả định:** **HttpClient.get** có teardown hợp lệ; component được tạo trong injection context; ứng dụng đã cấu hình **provideHttpClient()**. Với HTTP thông thường, unsubscribe khi request còn chạy sẽ hủy quan sát/abort ở client; server có thể vẫn đã xử lý một phần hoặc hoàn tất thao tác, nên không suy ra hủy tương đương rollback.

**Cảnh báo thiết kế:** Mẫu này minh họa **onCleanup** trong effect. Khi mục tiêu chính là **lấy dữ liệu và xây state reactive**, một chuỗi **toObservable(selectedId).pipe(switchMap(...))** hoặc API resource phù hợp có thể dễ kiểm soát hơn, đặc biệt khi cần debounce, retry, paging, refresh và test theo thời gian ảo. Không nên biến mọi HTTP thành effect thủ công chỉ vì Angular có Signals.

### Khoảng thời gian trước khi effect thực sự rerun

Effect có lịch chạy do Angular điều phối. Nếu ID đổi nhưng effect chưa chạy lại để gọi cleanup, HTTP cũ có thể hoàn tất trong khoảng này. Do đó, chỉ dựa vào việc unsubscribe tại lần rerun **có thể chưa đủ** cho yêu cầu cực chặt rằng “từ đúng thời điểm chọn B, tuyệt đối không nhận success của A”.

Một lớp bảo vệ bổ sung là **kiểm tra ID hiện hành trước khi áp dụng kết quả**:

~~~typescript
next: (product) => {
  if (this.selectedId() !== id) return;

  this.state.set({ status: 'success', id, product });
},
error: () => {
  if (this.selectedId() !== id) return;

  this.state.set({
    status: 'error',
    id,
    message: 'Không thể tải sản phẩm.',
  });
},
~~~

Hoặc mô hình hóa **requestId** tăng tại hành động chọn và kiểm tra trước khi cập nhật. **onCleanup** dọn tài nguyên khi Angular rerun/destroy; **requestId/ID guard** bảo đảm quyền cập nhật state ngay cả trong khoảng lịch chạy chưa được xử lý. Với nguồn HTTP RxJS, **switchMap tại ranh giới phát sự kiện lựa chọn** cũng có thể hủy công việc cũ ngay khi luồng phát lựa chọn mới.

Đây là một khác biệt quan trọng: **cleanup quản lý resource**, còn **chống stale result quản lý tính hợp lệ của dữ liệu**. Trong nhiều trường hợp hai mục tiêu đi cùng nhau nhưng không đồng nhất.


## 9. Promise, fetch và AbortController: ngừng quan sát không đồng nghĩa ngừng tác vụ

Promise không có phương thức **unsubscribe()**. Nếu một effect gọi một hàm trả Promise rồi chuyển Signal trong **then**, callback ấy vẫn có thể chạy sau khi effect rerun hoặc component đã destroy, trừ khi có điều kiện kiểm soát.

### Mẫu sai: Promise cũ vẫn cập nhật state

~~~typescript
effect(() => {
  const id = this.selectedId();

  if (!id) return;

  loadDetailsAsPromise(id).then((data) => {
    this.details.set(data);
  });
});
~~~

Trong đoạn này, **loadDetailsAsPromise** là hàm minh họa. Nếu Promise của A hoàn tất sau khi ID đã là B, kết quả A vẫn có thể ghi đè details. Effect rerun **không tự hủy Promise**.

### Nếu API hỗ trợ AbortSignal, hủy thực sự tại nguồn

~~~typescript
import { effect, signal } from '@angular/core';

type Product = {
  id: string;
  name: string;
};

const selectedId = signal<string | null>(null);
const product = signal<Product | null>(null);
const errorText = signal<string | null>(null);

effect((onCleanup) => {
  const id = selectedId();

  if (!id) {
    product.set(null);
    return;
  }

  const controller = new AbortController();

  onCleanup(() => controller.abort());

  void fetch('/api/products/' + encodeURIComponent(id), {
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        throw new Error('HTTP ' + response.status);
      }

      return (await response.json()) as Product;
    })
    .then((result) => {
      // Abort/đổi ID có thể xảy ra sau khi response tới.
      if (controller.signal.aborted || selectedId() !== id) return;

      product.set(result);
      errorText.set(null);
    })
    .catch((error: unknown) => {
      if (controller.signal.aborted || selectedId() !== id) return;

      errorText.set(
        error instanceof Error ? error.message : 'Không tải được dữ liệu.',
      );
    });
});
~~~

Trong ví dụ minh họa, effect phải được tạo **trong injection context** (chẳng hạn constructor component/service). **AbortController** được tạo trong lượt chạy và **abort()** khi lượt đó bị hủy. Hàm **fetch** nhận signal để có khả năng abort request ở client.

Vẫn cần lưu ý:

- **Abort** không phải cam kết server hoàn tác request đã nhận.
- Nếu Promise đã resolve và callback microtask đang chờ, **kiểm tra controller.signal.aborted** và **selectedId() === id** giúp tránh state cũ.
- Không coi lỗi **AbortError** của phiên bị hủy là lỗi nghiệp vụ cần hiện cho truy vấn mới.
- Nếu API bên ngoài **không hỗ trợ cancel**, bạn vẫn có thể dùng cờ **isCurrent/generation** để **bỏ qua kết quả muộn**, nhưng không thể tuyên bố đã dừng công việc ở nguồn.
- Không nên đặt các lời gọi network phức tạp trong effect nếu RxJS với **switchMap** hoặc API resource phản ánh rõ yêu cầu hơn.

### Khi chỉ có Promise không thể hủy

~~~typescript
effect((onCleanup) => {
  const id = selectedId();
  let active = true;

  onCleanup(() => {
    active = false;
  });

  void loadDetailsAsPromise(id).then((result) => {
    if (!active) return;
    details.set(result);
  });
});
~~~

**active = false** không hủy Promise. Nó chỉ ngăn callback của lượt cũ sửa state sau khi **cleanup đã chạy**. Nếu yêu cầu cấm stale update **ngay khi ID mới được chọn**, nên kiểm tra cả **selectedId() === id** trước khi áp dụng kết quả, vì effect rerun có thể được lên lịch sau một khoảng ngắn.

Cờ này phải nằm **bên trong mỗi lượt effect**, không dùng một biến boolean chung để mọi lượt chia sẻ. Nếu mọi lượt dùng cùng cờ rồi lượt B gán true, callback A có thể thấy true và tưởng mình lại hợp lệ.

## 10. Đọc Signal và dependency tracking trong cleanup/callback

**Dependency của effect** được thu thập từ những Signal được đọc khi **hàm effect thực thi trong reactive context**. Một lượt effect có thể đọc nhiều Signal; đọc thêm một Signal vô tình có thể khiến effect rerun ngoài dự kiến.

~~~typescript
effect((onCleanup) => {
  const id = this.selectedId(); // Dependency có chủ đích.

  const subscription = this.externalSource.subscribe((event) => {
    // Callback subscription có vòng đời bất đồng bộ.
    // Không nên dựa vào nó như nơi khai báo dependency của effect.
    this.handleEvent(id, event);
  });

  onCleanup(() => subscription.unsubscribe());
});
~~~

Trong trường hợp một hàm helper do effect gọi đồng bộ có **đọc Signal khác**, Signal đó có thể trở thành dependency, dù bạn không muốn cập nhật listener khi Signal ấy đổi.

### untracked để tránh dependency tình cờ

~~~typescript
import { effect, untracked } from '@angular/core';

effect(() => {
  const id = this.selectedId();

  const settings = untracked(() => this.debugSettings());
  console.log('Chọn:', id, 'debug hiện tại:', settings.enabled);
});
~~~

Trong ví dụ trên, **selectedId** là dependency; **debugSettings** được đọc bằng **untracked** nên thay đổi riêng của nó không làm effect chạy lại. Nhưng **untracked không tắt mọi reactivity**, cũng không thay thế cleanup. Nó chỉ bỏ tracking cho những Signal được đọc bên trong phần untracked.

**Cẩn thận với nhu cầu thực:** nếu việc đổi debugSettings **thực sự cần tái cấu hình resource**, đọc nó bằng untracked là sai, vì effect sẽ không rerun. Chỉ bỏ tracking khi muốn dùng một giá trị **để ghi log/tham khảo** mà thay đổi của nó không làm thay đổi hợp đồng resource.

### Đăng ký cleanup sớm và giữ dữ liệu bất biến của lượt chạy

Trong một lượt effect, chụp giá trị Signal vào một biến local:

~~~typescript
effect((onCleanup) => {
  const channelId = this.channelId();
  const resource = connectChannel(channelId);

  onCleanup(() => {
    resource.close();
    console.log('Đã đóng channel:', channelId);
  });
});
~~~

**channelId** của cleanup là ID thuộc lượt chạy cũ, không phải ID hiện hành được đọc lại khi callback dọn. Nhờ vậy, callback không vô tình đóng resource mới hoặc ghi log nhầm ID.

**Đừng đặt toàn bộ resource trong một property duy nhất** rồi để cleanup cũ truy cập property ấy:

~~~typescript
// SAI: cleanup của lượt A có thể đóng this.currentConnection đã là B.
onCleanup(() => this.currentConnection?.close());
~~~

Hãy capture **resource/handle của chính lượt chạy** vào closure. Nếu resource được nhiều nơi dùng chung, cần quản lý **reference ownership** rõ ràng và tách hành động “consumer rời đi” khỏi “đóng nguồn dùng chung”.

## 11. Effect owner: component, service và injector không có cùng vòng đời

Hiệu lực của **onCleanup khi owner bị destroy** phụ thuộc vào **owner** của effect. Một effect được tạo trong component và một effect được tạo trong service singleton có thể sống trong các khoảng thời gian rất khác nhau.

| Nơi tạo effect | Owner/lifecycle thường gặp | Điều kiện cleanup cuối cùng |
| --- | --- | --- |
| Component/directive | View/component/directive được tạo bởi Angular | Khi owner tương ứng bị destroy |
| Service được cung cấp trong **providers** của component | Injector gắn với instance provider đó | Khi phạm vi provider/injector bị destroy |
| Service **providedIn: 'root'** | Root injector hoặc phạm vi ứng dụng của service | Thường tới khi injector cấp ứng dụng bị destroy, không phải khi một component rời đi |
| Effect dùng **manualCleanup: true** | Người tạo chủ động sở hữu EffectRef | Khi gọi **EffectRef.destroy()** hoặc cơ chế dọn khác đã thiết kế |

Nếu một màn hình chỉ cần listener khi nó hiển thị nhưng lại tạo listener trong **root service constructor**, listener có thể tiếp tục tồn tại sau khi màn hình rời đi. Lý do không phải onCleanup hỏng: **owner được chọn quá rộng**.

### Service cấp component có vòng đời ngắn hơn root service

~~~typescript
import { Injectable, effect, inject, signal } from '@angular/core';

type Connection = {
  close(): void;
};

@Injectable()
export class PanelConnectionStore {
  readonly roomId = signal('general');

  constructor() {
    const gateway = inject(RoomGateway);

    effect((onCleanup) => {
      const room = this.roomId();

      const connection: Connection = gateway.connect(room);
      onCleanup(() => connection.close());
    });
  }
}
~~~

Component sở hữu store:

~~~typescript
import { Component, inject } from '@angular/core';
import { PanelConnectionStore } from './panel-connection-store';

@Component({
  standalone: true,
  selector: 'app-room-panel',
  providers: [PanelConnectionStore],
  template: '<p>Phòng: {{ store.roomId() }}</p>',
})
export class RoomPanelComponent {
  readonly store = inject(PanelConnectionStore);
}
~~~

**RoomGateway** là dependency minh họa cần được cung cấp bởi ứng dụng; **connect(room)** trả handle có phương thức **close()**. Vì PanelConnectionStore được khai báo trong **providers của component**, vòng đời store gắn với phạm vi panel. Khi panel bị destroy, effect thuộc store cũng được dọn theo injector thích hợp.

**Không đổi @Injectable() thành providedIn: 'root'** rồi giả định panel destroy vẫn làm cleanup. Một root service tồn tại qua nhiều màn hình và có thể giữ effect lâu hơn mong muốn. Nếu cần nhiều panel độc lập, cung cấp store theo từng panel thường tránh việc thay room ở một panel ảnh hưởng tới các panel khác.

### Injection context: effect được tạo ở đâu?

**effect()** mặc định cần được gọi trong **Angular injection context**, chẳng hạn constructor/field initializer của component hoặc service đang được Angular tạo. Gọi **effect(...)** trực tiếp trong **ngOnInit()**, event handler hoặc callback timer có thể gặp lỗi kiểu **NG0203** nếu không có injection context.

Ví dụ lấy **Injector** trước, rồi truyền vào options khi tạo effect sau:

~~~typescript
import {
  Component,
  EffectRef,
  Injector,
  effect,
  inject,
  signal,
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-dynamic-effect',
  template: '<p>Đang bật: {{ enabled() }}</p>',
})
export class DynamicEffectComponent {
  private readonly injector = inject(Injector);

  readonly enabled = signal(false);
  private effectRef?: EffectRef;

  enableLogging(): void {
    if (this.effectRef) return;

    this.effectRef = effect(
      (onCleanup) => {
        const isEnabled = this.enabled();
        const handle = startLogging(isEnabled);
        onCleanup(() => handle.stop());
      },
      { injector: this.injector },
    );
  }

  disableLogging(): void {
    this.effectRef?.destroy();
    this.effectRef = undefined;
  }
}
~~~

**startLogging** là hàm minh họa trả handle có phương thức stop(). Khi truyền **injector** đã lấy trước đó, hiệu lực effect vẫn có thể gắn với injector/owner đã chọn mà không cần gọi **inject()** trong handler.

**Lưu ý:** ví dụ cho thấy **cách tạo effect từ method**; nó chưa nói method đó là nơi tốt nhất để điều phối nghiệp vụ. Nếu chỉ cần bật/tắt một listener theo Signal, một effect tạo sẵn trong constructor có nhánh **if (enabled())** thường dễ quản lý hơn.

## 12. EffectRef.destroy và manualCleanup: thay đổi trách nhiệm ownership

**effect(...)** trả về **EffectRef** có phương thức **destroy()**. Với effect tự quản lý vòng đời thông thường, Angular gắn nó với context phù hợp và tự destroy khi owner bị hủy. Bạn vẫn có thể gọi **EffectRef.destroy()** để ngừng nó sớm.

~~~typescript
import { Component, EffectRef, effect, inject, signal } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-explicit-stop',
  template: '<p>{{ active() }}</p>',
})
export class ExplicitStopComponent {
  readonly active = signal(true);

  private readonly ref: EffectRef;

  constructor() {
    this.ref = effect((onCleanup) => {
      if (!this.active()) return;

      const handle = setInterval(() => console.log('alive'), 1000);
      onCleanup(() => clearInterval(handle));
    });
  }

  stopForever(): void {
    this.ref.destroy();
  }
}
~~~

**stopForever()** chấm dứt effect, chạy cleanup của lượt hiện hành và ngăn các lượt sau. Nó **không** chỉ tạm dừng tới khi active trở lại true. Nếu muốn bật/tắt trong cùng một effect, thay đổi **active Signal** và giữ effect sống tới khi component destroy.

### manualCleanup: true có ý nghĩa gì?

~~~typescript
import { EffectRef, Injector, effect } from '@angular/core';

// injector là Injector hợp lệ mà code sở hữu.
const ref: EffectRef = effect(
  (onCleanup) => {
    const handle = beginBackgroundWork();
    onCleanup(() => handle.dispose());
  },
  {
    injector,
    manualCleanup: true,
  },
);

// Phải có thời điểm quản lý hủy rõ ràng:
ref.destroy();
~~~

**beginBackgroundWork** là API minh họa. Với **manualCleanup: true**, effect không tự đăng ký cleanup của nó theo DestroyRef mặc định; chính người tạo phải chủ động giữ **EffectRef** và gọi **destroy()** khi hết nhu cầu. Điều này có thể có ích cho một session được điều phối ngoài vòng đời một view, nhưng cũng dễ gây rò rỉ nếu không xác định owner.

**Không hiểu manualCleanup là “đừng chạy onCleanup khi rerun”.** Trong một effect còn sống, onCleanup vẫn là teardown **theo lượt chạy**. manualCleanup chủ yếu thay đổi **ai chịu trách nhiệm destroy effect cuối cùng**, không loại bỏ nhu cầu dọn mỗi khi dependency thay đổi.

### Kết hợp manualCleanup với DestroyRef có chủ đích

Nếu một lớp phải chủ động tạo effect **manualCleanup**, có thể tự liên kết nó tới owner bằng **DestroyRef.onDestroy**:

~~~typescript
import {
  DestroyRef,
  EffectRef,
  Injectable,
  Injector,
  effect,
  inject,
} from '@angular/core';
import { interval } from 'rxjs';

@Injectable()
export class ScopedWorker {
  private readonly injector = inject(Injector);
  private readonly destroyRef = inject(DestroyRef);
  private readonly stream$ = interval(1000);

  private readonly effectRef: EffectRef = effect(
    (onCleanup) => {
      const subscription = this.stream$.subscribe((tick) => {
        console.log('Tick của worker:', tick);
      });
      onCleanup(() => subscription.unsubscribe());
    },
    { injector: this.injector, manualCleanup: true },
  );

  constructor() {
    this.destroyRef.onDestroy(() => this.effectRef.destroy());
  }
}
~~~

Trong ví dụ, lớp được cung cấp qua một Angular injector thích hợp; **DestroyRef** và **Injector** được lấy trong injection context khi service được tạo. Một subscription interval được dọn bởi onCleanup; khi owner hủy service/injector, callback onDestroy gọi **effectRef.destroy()**. Trong nhiều trường hợp đơn giản, **không dùng manualCleanup** và để Angular tự dọn effect vẫn tốt hơn. Ví dụ chỉ chứng minh rằng khi chọn chế độ thủ công, trách nhiệm gọi **EffectRef.destroy()** không biến mất.


## 13. DestroyRef.onDestroy khác onCleanup của effect ở đâu?

**DestroyRef.onDestroy(callback)** được gọi khi owner Angular bị destroy. Nó **không tự chạy mỗi khi một Signal dependency thay đổi**. **onCleanup(callback)** gắn với từng lượt effect và có thể chạy **nhiều lần** trước khi owner bị destroy.

~~~typescript
import { Component, DestroyRef, effect, inject, signal } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-cleanup-scope',
  template: '<p>{{ category() }}</p>',
})
export class CleanupScopeComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly category = signal('A');

  constructor() {
    this.destroyRef.onDestroy(() => {
      console.log('Owner component bị destroy');
    });

    effect((onCleanup) => {
      const id = this.category();
      console.log('Tạo resource:', id);

      onCleanup(() => console.log('Dọn resource:', id));
    });
  }

  selectCategory(id: string): void {
    this.category.set(id);
  }
}
~~~

Dòng thời gian khi effect đã chạy với A rồi được Angular xử lý lại với B:

~~~text
Tạo resource: A
-- Chọn B, effect rerun --
Dọn resource: A
Tạo resource: B
-- Component destroy --
Dọn resource: B
Owner component bị destroy
~~~

Thứ tự **tương đối giữa các callback teardown độc lập lúc destroy** không nên dùng để quyết định nghiệp vụ khi không có hợp đồng API rõ ràng. Điều cần bảo đảm là mỗi resource được dọn theo owner tương ứng.

| Nhu cầu | Công cụ phù hợp |
| --- | --- |
| Timer/listener được tạo lại mỗi khi cấu hình Signal đổi | **effect(onCleanup)** |
| Dừng một subscription tạo một lần suốt vòng đời component | **takeUntilDestroyed** hoặc **DestroyRef.onDestroy** |
| Hủy toàn bộ effect trước khi owner bị destroy | **EffectRef.destroy()** |
| Dọn tài nguyên DOM thuần khi view bị phá hủy | **DestroyRef.onDestroy** |
| Hủy HTTP cũ khi truy vấn mới đến | **switchMap** hoặc effect cleanup + kiểm tra quyền sở hữu |
| Tính một giá trị từ các Signal khác | **computed**, không cần effect |

Nếu một handler chỉ còn có ý nghĩa khi **category A** đang được chọn, chờ tới khi component destroy mới remove listener là **quá muộn**. Hãy dùng cleanup theo lượt effect thay vì một teardown duy nhất lúc owner bị hủy.

## 14. So sánh Angular effect cleanup với RxJS finalize/takeUntilDestroyed

| Cơ chế | Phạm vi | Khi callback/teardown chạy? | Không được hiểu nhầm |
| --- | --- | --- | --- |
| **effect(onCleanup)** | Tài nguyên một lượt effect | Trước rerun, khi effect destroy | Không đồng nghĩa tác vụ thành công |
| **EffectRef.destroy()** | Toàn bộ effect | Khi được gọi | Không phải tạm dừng |
| **DestroyRef.onDestroy** | Owner Angular | Khi owner destroy | Không thay thế cleanup theo từng Signal value |
| **takeUntilDestroyed** | Subscription RxJS | Khi owner Angular destroy | Không tự hủy request cũ khi query đổi |
| **switchMap** | Inner Observable | Khi outer next mới thay inner cũ, hoặc cả chuỗi bị hủy | Không bảo đảm server rollback |
| **finalize** | Một subscription RxJS | Complete, error hoặc unsubscribe | Không đủ để xác định success |
| **AbortController.abort** | API hỗ trợ AbortSignal | Khi controller bị abort | Không nhất thiết hoàn tác tác dụng phía server |

Cùng một ý định “chỉ xử lý request hiện hành” có thể biểu đạt với effect:

~~~typescript
effect((onCleanup) => {
  const id = this.selectedId();
  if (!id) return;

  const subscription = this.api.load(id).subscribe((value) => {
    this.viewModel.set(value);
  });

  onCleanup(() => subscription.unsubscribe());
});
~~~

Hoặc với một **luồng sự kiện ID** từ RxJS:

~~~typescript
this.selectedIds$.pipe(
  switchMap((id) => this.api.load(id)),
  takeUntilDestroyed(this.destroyRef),
).subscribe((value) => this.viewModel.set(value));
~~~

Trong ví dụ, **selectedIds$** là Observable<string> và **api.load(id)** trả Observable có teardown. **switchMap** unsubscribe inner ngay trong quá trình xử lý next ID mới của RxJS, còn Angular effect chạy theo lịch Angular; khi một Signal đổi, cleanup cũ không nhất thiết diễn ra ngay trong cùng stack đồng bộ của **set**.

Với luồng HTTP nhiều bước, retry, debounce, kết hợp nguồn hoặc chính sách concurrency, **RxJS/NgRx Effect** thường mô tả nghiệp vụ rõ hơn. Với việc đồng bộ một Signal vào tài nguyên bên ngoài có hàm **connect/dispose**, Angular **effect(onCleanup)** thường rất trực quan.

### Không dùng effect để lan truyền state dẫn xuất

~~~typescript
// Không nên: cập nhật một Signal dẫn xuất thông qua side effect.
effect(() => {
  this.totalWithTax.set(this.subtotal() * 1.1);
});

// Nên:
readonly totalWithTax = computed(() => this.subtotal() * 1.1);
~~~

**computed** biểu diễn giá trị phụ thuộc; **effect** dành cho side effect thật sự. Mô hình thứ hai không tạo thêm trạng thái mutable cần đồng bộ.

## 15. Những lỗi cleanup khó nhận ra

### 15.1. Đăng ký cleanup quá muộn

~~~typescript
// RỦI RO:
effect((onCleanup) => {
  const socket = openSocket(this.roomId());
  doSomethingThatMayThrow();

  onCleanup(() => socket.close());
});
~~~

Nếu thao tác ở giữa ném lỗi trước khi callback được đăng ký, socket vừa tạo có thể không được cleanup dự kiến. Đăng ký càng sớm càng hợp lý:

~~~typescript
effect((onCleanup) => {
  const socket = openSocket(this.roomId());
  onCleanup(() => socket.close());

  doSomethingThatMayThrow();
});
~~~

**openSocket/doSomethingThatMayThrow** là các API minh họa. Khi tạo nhiều tài nguyên có thể thất bại một phần, cần xử lý **try/catch/finally** tương ứng, không chỉ trông chờ vào cleanup của lượt effect.

### 15.2. Đăng ký cleanup sau await

~~~typescript
// CẦN TRÁNH: Angular không chờ async callback của effect.
effect(async (onCleanup) => {
  const connection = await establishConnection(this.roomId());

  onCleanup(() => connection.close());
});
~~~

Khi Promise đang pending, effect có thể đã rerun hoặc bị destroy. Callback đăng ký sau **await** có thể quá muộn, còn Signal được đọc sau await không nên được giả định là dependency của lượt effect.

Thay vào đó, **đăng ký tín hiệu hủy đồng bộ trước khi bắt đầu tác vụ bất đồng bộ**:

~~~typescript
effect((onCleanup) => {
  const roomId = this.roomId();
  const controller = new AbortController();

  onCleanup(() => controller.abort());

  void establishConnection(roomId, controller.signal)
    .then((connection) => {
      if (controller.signal.aborted) {
        connection.close();
        return;
      }

      this.connection.set(connection);
    })
    .catch((error) => {
      if (!controller.signal.aborted) {
        console.error('Kết nối thất bại', error);
      }
    });
});
~~~

**establishConnection** là hàm minh họa nhận AbortSignal và trả Promise của một handle **close()**. Dù có AbortSignal, kiểm tra **aborted** sau resolve vẫn hữu ích khi một API trả về kết quả gần thời điểm hủy. Nếu API không hỗ trợ hủy, dùng **active flag** để bỏ qua và dọn resource khi nó xuất hiện muộn.

### 15.3. Cleanup dùng biến chung nên đóng nhầm lượt mới

~~~typescript
// SAI: biến có thể bị thay bởi một nguồn khác.
let activeHandle: { close(): void } | undefined;

effect((onCleanup) => {
  activeHandle = connect(this.roomId());

  onCleanup(() => activeHandle?.close());
});
~~~

Lưu **handle trong biến local của lượt effect**, rồi capture nó vào callback:

~~~typescript
effect((onCleanup) => {
  const handle = connect(this.roomId());
  onCleanup(() => handle.close());
});
~~~

### 15.4. Cleanup được dùng để công bố nghiệp vụ success

~~~typescript
effect((onCleanup) => {
  const subscription = this.api.save().subscribe();

  onCleanup(() => {
    subscription.unsubscribe();
    this.status.set('success'); // SAI: có thể là hủy hoặc destroy.
  });
});
~~~

Cleanup chỉ nói tài nguyên của lượt này không còn được giữ. **Success** phải dựa trên kết quả hợp lệ từ API, **error** có nhánh riêng, **cancel** được phân loại riêng nếu cần.

### 15.5. Hủy outer nhưng bỏ sót inner được subscribe thủ công

~~~typescript
// SAI: inner subscribe nằm ngoài cấu trúc teardown của outer.
effect((onCleanup) => {
  const outer = this.events$.subscribe((id) => {
    this.api.load(id).subscribe((value) => this.state.set(value));
  });

  onCleanup(() => outer.unsubscribe());
});
~~~

Dùng flattening operator để các inner thuộc một subscription tổng hợp:

~~~typescript
effect((onCleanup) => {
  const subscription = this.events$.pipe(
    switchMap((id) => this.api.load(id)),
  ).subscribe((value) => this.state.set(value));

  onCleanup(() => subscription.unsubscribe());
});
~~~

Trong trường hợp này, **bỏ effect và subscribe RxJS với takeUntilDestroyed** còn có thể đơn giản hơn.

### 15.6. Cleanup ghi đè dependency mới

~~~typescript
effect((onCleanup) => {
  const id = this.selectedId();

  onCleanup(() => {
    this.selectedId.set('default'); // Có thể ghi đè lựa chọn mới.
  });
});
~~~

Khi người dùng chuyển từ A sang B, cleanup A không được tự ý đặt selectedId lại thành default. Callback cleanup nên dọn resource của A; thay đổi lựa chọn hoặc trạng thái nghiệp vụ cần được quản lý tại nơi xử lý action/ý định phù hợp.


## 16. Kiểm thử cleanup với Angular TestBed

Một test chỉ kiểm tra **effect đã chạy với giá trị mới** là chưa đủ. Nó cần chứng minh **tài nguyên của giá trị cũ đã bị đóng**, **tài nguyên của giá trị mới chỉ được tạo một lần**, và **tài nguyên cuối bị đóng khi owner destroy**.

### 16.1. Test một lượt chạy và một lượt dọn bằng fake gateway

Tạo gateway giả có bộ đếm các phiên mở/đóng:

~~~typescript
import { Injectable } from '@angular/core';

@Injectable()
export class FakeSessionGateway {
  readonly opened: string[] = [];
  readonly closed: string[] = [];

  open(id: string): { close(): void } {
    this.opened.push(id);

    let isClosed = false;

    return {
      close: () => {
        if (isClosed) return;
        isClosed = true;
        this.closed.push(id);
      },
    };
  }
}
~~~

Component làm chủ effect:

~~~typescript
import { Component, effect, inject, signal } from '@angular/core';
import { FakeSessionGateway } from './fake-session-gateway';

@Component({
  standalone: true,
  selector: 'app-test-effect-host',
  providers: [FakeSessionGateway],
  template: '<p>{{ selectedId() }}</p>',
})
export class EffectTestHostComponent {
  private readonly gateway = inject(FakeSessionGateway);
  readonly selectedId = signal('A');

  constructor() {
    effect((onCleanup) => {
      const id = this.selectedId();
      const handle = this.gateway.open(id);

      onCleanup(() => handle.close());
    });
  }
}
~~~

Test:

~~~typescript
import { TestBed } from '@angular/core/testing';
import { EffectTestHostComponent } from './effect-test-host';
import { FakeSessionGateway } from './fake-session-gateway';

describe('Effect cleanup owner', () => {
  it('dọn lượt cũ trước lượt mới và dọn lượt cuối khi destroy', async () => {
    const fixture = TestBed.createComponent(EffectTestHostComponent);
    const component = fixture.componentInstance;
    const gateway = fixture.debugElement.injector.get(FakeSessionGateway);

    // Effect được Angular xử lý cùng cơ chế đồng bộ của framework.
    fixture.detectChanges();
    await fixture.whenStable();

    expect(gateway.opened).toEqual(['A']);
    expect(gateway.closed).toEqual([]);

    component.selectedId.set('B');
    fixture.detectChanges();
    await fixture.whenStable();

    expect(gateway.opened).toEqual(['A', 'B']);
    expect(gateway.closed).toEqual(['A']);

    fixture.destroy();

    expect(gateway.closed).toEqual(['A', 'B']);
  });
});
~~~

Đây là test theo **hành vi và số tài nguyên**, không phụ thuộc vào việc console.log chạy bao nhiêu lần. **fixture.whenStable()** giúp chờ các công việc Angular đang điều phối theo cơ chế test. Tùy phiên bản Angular và loại effect, có thể sử dụng API đồng bộ/flush effects tương ứng của TestBed; không nên giả định **signal.set** sẽ lập tức thực thi effect ngay trong cùng dòng lệnh.

**Bất biến quan trọng:** Sau khi chọn B và effect được xử lý, **A đóng đúng một lần**, **B đang mở**; sau destroy, **B đóng đúng một lần**.

### 16.2. Test Signal không đổi không tạo lượt effect mới

Cùng component/gateway ở trên:

~~~typescript
it('không tạo thêm resource khi set cùng giá trị', async () => {
  const fixture = TestBed.createComponent(EffectTestHostComponent);
  const component = fixture.componentInstance;
  const gateway = fixture.debugElement.injector.get(FakeSessionGateway);

  fixture.detectChanges();
  await fixture.whenStable();

  component.selectedId.set('A'); // Object.is('A', 'A') là true.
  fixture.detectChanges();
  await fixture.whenStable();

  expect(gateway.opened).toEqual(['A']);
  expect(gateway.closed).toEqual([]);

  fixture.destroy();
  expect(gateway.closed).toEqual(['A']);
});
~~~

Nếu Signal lưu **object** và code luôn gán object mới (reference mới), effect có thể rerun dù dữ liệu nghiệp vụ giống nhau. Khi đó, có thể kiểm tra giá trị trước khi **set**, hoặc chọn equality phù hợp; không dùng mutation sâu để tránh rerun.

### 16.3. Test HTTP bị hủy khi lựa chọn đổi

Dùng **ProductDetailsComponent** ở phần 8 (đã có HttpClient và effect cleanup). Test kiểm tra request A bị cancel khi B được chọn:

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { ProductDetailsComponent } from './product-details';

describe('ProductDetailsComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('hủy HTTP của lượt A khi effect chuyển sang B', async () => {
    const fixture = TestBed.createComponent(ProductDetailsComponent);
    const component = fixture.componentInstance;
    const http = TestBed.inject(HttpTestingController);

    fixture.detectChanges();
    await fixture.whenStable();

    component.selectProduct('A');
    fixture.detectChanges();

    const requestA = http.expectOne('/api/products/A');
    expect(component.state()).toEqual({
      status: 'loading',
      id: 'A',
    });

    component.selectProduct('B');
    fixture.detectChanges();

    expect(requestA.cancelled).toBeTrue();

    const requestB = http.expectOne('/api/products/B');
    requestB.flush({ id: 'B', name: 'Sản phẩm B' });

    expect(component.state()).toEqual({
      status: 'success',
      id: 'B',
      product: { id: 'B', name: 'Sản phẩm B' },
    });

    fixture.destroy();
    http.verify({ ignoreCancelled: true });
  });

  it('hủy HTTP đang chạy khi component bị destroy', async () => {
    const fixture = TestBed.createComponent(ProductDetailsComponent);
    const component = fixture.componentInstance;
    const http = TestBed.inject(HttpTestingController);

    fixture.detectChanges();
    await fixture.whenStable();

    component.selectProduct('A');
    fixture.detectChanges();

    const request = http.expectOne('/api/products/A');

    fixture.destroy();

    expect(request.cancelled).toBeTrue();
    http.verify({ ignoreCancelled: true });
  });
});
~~~

Các thao tác **request.flush** cung cấp response giả trực tiếp, không gọi API thật. **HttpTestingController.cancelled** chứng minh subscription HTTP đã bị hủy ở backend test; nó **không chứng minh server thực đã rollback**. Nếu phiên bản Angular/test environment yêu cầu flush lịch xử lý effect trước khi expectOne, hãy sử dụng cơ chế ổn định tương ứng nhưng vẫn giữ bất biến **request A canceled trước request B hoàn tất**.

### 16.4. Test callback trễ không sửa state sau cleanup

Với thư viện ngoài **không hủy được**, có thể tạo fake API giữ một callback hoàn thành:

~~~typescript
type DeferredTask<T> = {
  complete(value: T): void;
};

function createDeferredTask<T>(
  callback: (value: T) => void,
): DeferredTask<T> {
  return {
    complete(value) {
      callback(value);
    },
  };
}
~~~

Hãy kiểm thử theo trình tự:

1. Chọn A và tạo một lượt công việc A.
2. Đổi sang B; cho Angular xử lý cleanup A và tạo lượt B.
3. Kích hoạt callback A **sau cleanup** bằng fake API.
4. Xác nhận state **không** trở thành success(A).
5. Kích hoạt callback B; xác nhận state thành success(B).
6. Destroy owner; nếu callback B bị gọi lại về sau, không có side effect mới.

Để test này có ý nghĩa, implementation phải có **cờ active/generation hoặc so sánh ID hiện hành** trước khi áp dụng callback. Chỉ có onCleanup đóng một handle trong SDK nhưng SDK vẫn có callback đã xếp hàng thì chưa đủ để bảo đảm tính đúng state.

### 16.5. Test cleanup không đồng nghĩa success

Tạo một fake HTTP lỗi, một phiên bị hủy và một phiên thành công. Yêu cầu trạng thái:

| Ca | Biến cố | Điều kiện mong đợi |
| --- | --- | --- |
| Thành công | Response hợp lệ của yêu cầu hiện hành | **success** với đúng ID |
| Lỗi | HTTP trả lỗi cho yêu cầu hiện hành | **error**, không phải success |
| Hủy do đổi lựa chọn | A bị thay bởi B | Không phát success/error sai cho B từ A |
| Hủy do destroy | Owner đóng trong khi HTTP đang chạy | Teardown request và không cập nhật UI cũ |
| Promise không hủy | Callback A trả sau khi B chọn | Callback A bị bỏ qua nhờ ID/generation |
| Dependency đổi liên tiếp | set B rồi set C trước lịch effect | Không đòi một lượt effect cho mọi set; resource cuối tương ứng trạng thái hợp lệ |

**Đo đúng số lần đóng resource** là cần thiết, nhưng **kiểm tra state sau mỗi biến cố** cũng quan trọng. Một implementation có thể gọi cleanup đúng mà vẫn lộ stale response trong khoảng trước khi Angular xử lý rerun.

## 17. Bài tập tình huống và tự đối chiếu

### Bài tập A — Dự đoán số timer đang chạy

Component tạo một **setInterval** trong effect đọc **intervalMs()** nhưng không gọi onCleanup. Sau khi Angular xử lý các lượt chạy với lần lượt 1000, 500 và 2000 ms, owner chưa bị destroy.

**Yêu cầu:** Có thể tồn tại bao nhiêu interval? Điều gì xảy ra sau khi component bị destroy? Viết cách sửa.

**Tự đối chiếu:** Có thể có **ba interval** cùng hoạt động vì mỗi lượt effect tạo một timer mà không dọn timer cũ. Destroy component cũng không tự biết handle của những timer tự tạo nếu không có callback cleanup. Đăng ký **onCleanup(() => clearInterval(handle))** ngay sau khi tạo mỗi handle. Khi rerun, timer cũ được dừng; khi owner destroy, timer cuối được dừng.

### Bài tập B — Vì sao Promise vẫn cập nhật sau destroy?

Một effect gọi **fetchDetails(id).then(result => state.set(result))**. Component bị destroy trong khi Promise chưa resolve.

**Yêu cầu:** OnCleanup chỉ đặt **active = false** có làm Promise ngừng chạy không? Nếu không, nó có ích gì? Khi nào cần AbortController?

**Tự đối chiếu:** **Không**. Cờ active chỉ ngăn callback của lượt không còn hợp lệ ghi state sau khi cleanup. Nếu API hỗ trợ AbortSignal và muốn hủy công việc phía client, dùng **AbortController** được tạo ở lượt effect, đăng ký **controller.abort()** vào onCleanup. Dù có abort, nên kiểm tra quyền áp dụng kết quả theo ID/generation.

### Bài tập C — Lựa chọn mới xuất hiện trước khi effect rerun

Người dùng chọn ID B trong lúc HTTP A đang chạy. Angular chưa xử lý rerun effect, và response A đến ngay thời điểm đó.

**Yêu cầu:** Chỉ unsubscribe ở onCleanup của A có luôn ngăn response A cập nhật UI đúng ngay thời điểm user chọn B không? Đề xuất bảo vệ.

**Tự đối chiếu:** Không bảo đảm vì effect cleanup có thể chưa chạy. Kiểm tra **selectedId() === id** hoặc requestId hiện hành trước khi ghi state. Nếu nguồn ID là Observable phát ngay tại event, **switchMap** có thể hủy inner A trong xử lý event B. Cleanup và tính hợp lệ của state là hai lớp bảo vệ bổ sung cho nhau.

### Bài tập D — Owner sai

Một **providedIn: 'root'** service tạo effect mở WebSocket khi constructor chạy. Component hiển thị dữ liệu này bị destroy, nhưng service vẫn sống.

**Yêu cầu:** onCleanup có tự chạy vì component destroy không? Chọn owner thế nào nếu socket chỉ phục vụ component?

**Tự đối chiếu:** Không; effect của root service thường gắn với root injector, nên destroy của một component không chấm dứt nó. Cấp service bằng **providers: [Service]** tại component hoặc để component sở hữu subscription và cleanup. Nếu WebSocket thực sự dùng chung toàn ứng dụng, giữ root owner có thể đúng nhưng cần quy tắc session/logout riêng.

### Bài tập E — manualCleanup mà không giữ EffectRef

Developer tạo effect với **manualCleanup: true** rồi bỏ qua giá trị trả về của effect.

**Yêu cầu:** Rủi ro là gì? Làm sao ngăn tài nguyên giữ quá lâu?

**Tự đối chiếu:** Effect không được Angular tự destroy theo owner thông thường; nếu không giữ **EffectRef**, không có chỗ gọi **destroy()** theo chính sách thủ công. Hãy giữ EffectRef và liên kết nó với điểm kết thúc phiên/owner rõ ràng, hoặc **bỏ manualCleanup** khi không thật sự cần.

### Bài tập F — Phân biệt tính toán và side effect

Một effect đọc **subtotal()** rồi ghi **total.set(subtotal() * 1.1)**. Không có timer, listener, I/O hay API ngoài.

**Yêu cầu:** Có cần onCleanup không? Có nên dùng effect không?

**Tự đối chiếu:** Không có resource riêng cần cleanup. Quan trọng hơn, đây là **giá trị dẫn xuất** nên dùng **computed(() => subtotal() * 1.1)** thay vì effect viết thêm state. Việc chọn đúng công cụ giúp tránh chu trình cập nhật và mất đồng bộ.

### Bài tập G — Listener biến mất khi panel đóng

Một component giữ listener window keydown chỉ khi Signal **panelOpen** true. Khi panel đóng rồi mở lại, phải có đúng một listener, không được tăng dần.

**Yêu cầu:** Thiết kế effect và test bất biến gì?

**Tự đối chiếu:** Effect đọc panelOpen; nếu false thì không đăng ký gì. Nếu true, tạo handler và **addEventListener**; đăng ký **onCleanup(removeEventListener)** với đúng handler. Test lần lượt **open → close → open → destroy**, đếm listener attach/detach và xác nhận sau destroy không còn callback hoạt động.

## 18. Checklist cleanup trong Angular Signal effect

Trước khi merge một effect có side effect, hãy rà lại:

1. **Effect có thật sự cần thiết không?** Nếu chỉ dẫn xuất dữ liệu, chuyển sang **computed**.
2. **Owner của effect là ai?** Component, directive, component-provided service, root service hay phiên đặc biệt?
3. **Effect được tạo trong injection context hợp lệ chưa?** Nếu gọi từ method, đã truyền **Injector** phù hợp chưa?
4. **Mỗi lượt effect có tạo tài nguyên nào?** Timer, listener, subscription, handle SDK, request hay resource DOM?
5. **onCleanup có được đăng ký ngay sau khi tạo tài nguyên không?**
6. Callback cleanup có capture **handle của chính lượt chạy** thay vì tham chiếu mutable chung không?
7. Khi Signal dependency thay đổi, tài nguyên cũ có được dọn **trước khi lượt mới thiết lập tài nguyên mới** không?
8. Khi owner destroy, tài nguyên cuối có được dọn và effect có ngừng chạy không?
9. Có **manualCleanup: true** không? Nếu có, **ai giữ EffectRef và gọi destroy()**?
10. Có đang nhầm **DestroyRef.onDestroy** chỉ chạy khi owner destroy với **onCleanup** theo từng lượt không?
11. Nếu dùng RxJS, unsubscribe của effect có bao phủ **toàn bộ inner** hay chỉ một outer subscription tự subscribe lồng nhau?
12. Nếu dùng Promise/fetch, API có hỗ trợ **AbortSignal** không? Nếu không, đã ngăn callback trễ sửa state chưa?
13. Response cũ có thể cập nhật state **trước khi effect rerun** không? Đã có **ID/requestId guard** khi cần chưa?
14. Có xử lý **error và cancel** riêng, thay vì xem cleanup như tín hiệu success không?
15. Có vô tình đọc thêm Signal trong helper đồng bộ khiến effect rerun quá nhiều không? Chỉ dùng **untracked** khi thật sự không cần dependency đó.
16. Có gọi **set** lên chính dependency bên trong cleanup khiến state bị ghi đè hoặc lặp không?
17. Test có đếm **resource opened/closed**, kiểm tra **request cancelled**, kiểm tra **không có stale state**, và test **destroy** chưa?
18. Các side effect dùng **window/document** có được giới hạn đúng môi trường trình duyệt/SSR không?

**Kết luận:** **onCleanup** không chỉ để “dọn lúc component bị hủy”; nó là công cụ thiết yếu để **thu hồi tài nguyên của một lượt effect trước khi lượt mới bắt đầu**, đồng thời dọn lượt cuối khi effect bị destroy. Chọn đúng **owner**, capture đúng **resource handle**, phân biệt **cleanup với success**, và kiểm tra **kết quả bất đồng bộ thuộc đúng phiên** sẽ giúp Angular Signals phối hợp an toàn với RxJS, HttpClient và NgRx trong những giao diện thay đổi liên tục.









