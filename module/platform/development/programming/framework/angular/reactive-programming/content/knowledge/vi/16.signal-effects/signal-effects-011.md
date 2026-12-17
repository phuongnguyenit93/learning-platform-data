# Kiểm thử side effect và cleanup mà không phụ thuộc thời gian ngẫu nhiên

## 1. Vấn đề: một bài test lúc xanh, lúc đỏ

Giả sử một component Angular theo dõi phòng chat đang chọn. Khi `roomId` thay đổi, component đăng ký kênh sự kiện của phòng mới và phải dọn kênh phòng cũ. Một màn hình khác tự lưu bản nháp sau khi người dùng ngừng nhập 400 ms. Cả hai đều cần **side effect**: kết nối một hệ thống ngoài hoặc lên lịch công việc.

Một kiểu kiểm thử thiếu ổn định thường là:

```ts
// Không nên dùng độ trễ thực để đoán một effect đã chạy xong.
component.roomId.set('B');
await new Promise(resolve => setTimeout(resolve, 100));
expect(gateway.activeRoom).toBe('B');
```

Nếu môi trường CI chậm, 100 ms có thể không đủ. Nếu thay 100 thành 2.000 ms, test chậm hơn nhưng vẫn không chứng minh đúng quan hệ nhân quả. Với debounce hoặc timer thật, test còn phải phụ thuộc tốc độ event loop, nền tảng chạy và lịch thực thi của framework.

**Cách làm tốt hơn:** kiểm soát được đầu vào, tài nguyên và thời gian; đo những bất biến cụ thể như “subscriber cũ được gỡ trước khi subscriber mới trở thành owner” hay “timer cũ không thể ghi bản nháp A sau khi có bản nháp B”.

Trong chương **Effect và side effect** thuộc module **ANGULAR_REACTIVE_PROGRAMMING**, bài này kết nối Angular Signals, `effect()`, `onCleanup`, RxJS và kiểm thử các chuyển đổi trạng thái. Trọng tâm không phải nhớ một số mili giây “đủ lớn”, mà là **kiểm thử chính xác thời điểm tạo/dọn tài nguyên theo hợp đồng**.

**Mục tiêu học tập:**

1. Phân biệt `computed`, `effect` và các tác dụng phụ thực sự nên được kiểm thử.
2. Giải thích khi nào Angular chạy effect, khi nào callback `onCleanup` được gọi và ai sở hữu vòng đời.
3. Dùng gateway giả hoặc event source giả để quan sát lượt subscribe/unsubscribe mà không cần HTTP, WebSocket hay mạng thật.
4. Dùng đồng hồ giả hoặc `fakeAsync/tick` có kiểm soát để kiểm thử debounce, autosave và hủy timer.
5. Kiểm tra việc hủy công việc cũ khi dependency thay đổi, khi component bị hủy và khi kết quả cũ đến muộn.
6. Phân biệt cleanup client với việc rollback một tác vụ đã tới máy chủ.
7. Biết những lỗi test dễ gây flaky: chờ bằng `setTimeout`, kỳ vọng effect chạy đồng bộ ngay khi `set()` và quên xử lý nguồn bất đồng bộ chưa kết thúc.

## 2. Effect làm gì, và vì sao không nên thử nó như một hàm thường?

`signal()` giữ trạng thái có thể thay đổi, `computed()` tạo giá trị dẫn xuất, còn `effect()` đăng ký một callback có thể được chạy lại khi các Signal được đọc trong lần thực thi thay đổi.

```ts
import { Component, computed, effect, signal } from '@angular/core';

@Component({
  selector: 'app-counter-demo',
  standalone: true,
  template: `<p>{{ doubled() }}</p>`,
})
export class CounterDemoComponent {
  readonly count = signal(1);
  readonly doubled = computed(() => this.count() * 2);

  constructor() {
    effect(() => {
      console.debug('Đã quan sát count =', this.count());
    });
  }
}
```

Ở đây `doubled` là dữ liệu dẫn xuất và có thể kiểm tra trực tiếp bằng `expect(component.doubled()).toBe(...)`. `console.debug` là tác dụng phụ: nó tương tác với hệ thống ghi log bên ngoài phép tính state.

**Không nên giả định** lời gọi `count.set(2)` sẽ chạy callback `effect` ngay lập tức trên cùng call stack. Angular lên lịch effect theo ngữ cảnh và chu kỳ đồng bộ hóa; component effect và root effect có đặc điểm scheduling khác nhau. Việc một Signal đã đổi là điều có thể đọc đồng bộ; việc callback effect đã thực thi hay chưa cần được xác minh sau khi môi trường test tiến tới **điểm đồng bộ hóa phù hợp**.

### Phân biệt các trách nhiệm

| Công cụ | Trách nhiệm chính | Kiểm thử điều gì? |
| --- | --- | --- |
| `signal` | Nguồn trạng thái đồng bộ. | `set/update` làm giá trị đổi đúng. |
| `computed` | Giá trị dẫn xuất thuần túy; có cache/phụ thuộc. | Kết quả, nhánh dependency và tính bất biến. |
| `effect` | Đồng bộ với hệ thống/tài nguyên ngoài. | Side effect được gọi đúng điều kiện, đúng dữ liệu, dọn đúng vòng đời. |
| `Observable` / RxJS | Điều phối emission, request, hủy và lỗi. | Thứ tự phát, subscription, retry/cancellation. |
| `NgRx Effect` | Xử lý action thành công việc và action kết quả. | Action vào/ra, điều phối inner, side effect, hủy theo scope. |

Không nên tạo `effect` chỉ để tính `total = price() * quantity()` rồi `total.set(...)`. Với giá trị dẫn xuất đó, `computed` rõ ràng và ít rủi ro vòng phản hồi hơn. Kiểm thử cleanup chỉ cần thiết với code **thực sự sở hữu tài nguyên hoặc tác dụng phụ**.

## 3. Hợp đồng `onCleanup`: dọn trước lần chạy kế tiếp và khi destroy

Callback đưa vào `effect()` có thể nhận một hàm đăng ký cleanup:

```ts
effect((onCleanup) => {
  const id = this.roomId(); // Dependency của effect.

  const stop = this.gateway.listen(id, event => {
    this.handleEvent(event);
  });

  onCleanup(() => {
    stop(); // Gỡ subscription của lượt chạy này.
  });
});
```

Đây là các member của một component/service đã có `roomId`, `gateway` và `handleEvent`. Quy tắc:

1. Khi effect được thực thi, Angular theo dõi các Signal được đọc **đồng bộ trong lượt chạy ấy**.
2. Lượt chạy tạo tài nguyên, ví dụ đăng ký listener cho phòng A.
3. Khi dependency thay đổi và effect **chuẩn bị chạy lại**, cleanup của lượt trước được thực thi để gỡ tài nguyên A.
4. Lượt mới tạo tài nguyên cho phòng B.
5. Khi effect bị hủy theo owner hoặc `EffectRef.destroy()`, cleanup của lượt đang hoạt động được gọi.

**Chính xác về thời điểm:** không nên khẳng định cleanup được gọi ngay trong `roomId.set('B')`. Cleanup gắn với **vòng đời thực thi effect**, thường xảy ra trước lần chạy lại, hoặc tại lúc destroy. Trong test, hãy tiến môi trường Angular đến thời điểm effect đã xử lý rồi mới xác nhận.

```mermaid
sequenceDiagram
    participant UI as Component
    participant E as effect
    participant G as Gateway giả
    UI->>E: roomId = A
    E->>G: listen(A)
    G-->>E: disposer A
    UI->>UI: roomId.set(B)
    Note over E: Angular lên lịch thực thi lại
    E->>G: disposer A()
    E->>G: listen(B)
    G-->>E: disposer B
    UI->>E: destroy component
    E->>G: disposer B()
```

### Cleanup có thể dọn những tài nguyên nào?

| Tài nguyên | Khi tạo | Khi cleanup |
| --- | --- | --- |
| DOM event listener | `addEventListener` | `removeEventListener` với đúng listener và options. |
| RxJS subscription | `source$.subscribe(...)` | `subscription.unsubscribe()`. |
| Timer | `setTimeout` / `setInterval` | `clearTimeout` / `clearInterval`. |
| WebSocket theo phiên/phòng | Mở kết nối hoặc đăng ký topic | Bỏ đăng ký/đóng kết nối theo quyền sở hữu. |
| Fetch / HTTP có thể abort | Tạo `AbortController` | `controller.abort()` nếu công việc chưa hoàn tất. |
| Thư viện vẽ biểu đồ, bản đồ | Khởi tạo widget hoặc listener | `dispose()/destroy()` hoặc gỡ callback tương ứng. |

Không phải cleanup nào cũng “hoàn tác” được mọi tác dụng phụ. Ví dụ, một email đã gửi hoặc đơn hàng đã commit không thể bị rollback chỉ bằng `unsubscribe()`, `abort()` hay `clearTimeout()`. Cleanup dọn **quyền sở hữu công việc phía client**; hủy nghiệp vụ ở server cần một hợp đồng khác.

## 4. Thiết kế để kiểm thử: tách Effect khỏi hệ thống bên ngoài

Thay vì để component mở WebSocket thật, định nghĩa một **port** mô tả API tối thiểu mà effect cần:

```ts
export interface Notice {
  readonly text: string;
}

export interface FeedPort {
  listen(
    roomId: string,
    onNotice: (notice: Notice) => void,
  ): () => void;
}
```

`listen` trả về hàm **disposer**. Component sở hữu disposer của lần đăng ký tương ứng; việc dọn không phụ thuộc gateway dùng WebSocket, DOM event hay nguồn dữ liệu giả trong test.

### Component tạo một listener cho mỗi room đang chọn

```ts
import {
  ChangeDetectionStrategy,
  Component,
  InjectionToken,
  effect,
  inject,
  signal,
} from '@angular/core';

export interface Notice {
  readonly text: string;
}

export interface FeedPort {
  listen(roomId: string, onNotice: (notice: Notice) => void): () => void;
}

export const FEED_PORT = new InjectionToken<FeedPort>('FeedPort');

@Component({
  selector: 'app-room-feed',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Đang theo dõi phòng: {{ roomId() }}</p>
    <ul>
      @for (message of messages(); track $index) {
        <li>{{ message }}</li>
      }
    </ul>
  `,
})
export class RoomFeedComponent {
  private readonly feed = inject(FEED_PORT);
  readonly roomId = signal('A');
  readonly messages = signal<readonly string[]>([]);

  constructor() {
    effect((onCleanup) => {
      const activeRoom = this.roomId();

      const stop = this.feed.listen(activeRoom, notice => {
        // Đây là callback của nguồn ngoài, không phải computation của effect.
        this.messages.update(items => [...items, notice.text]);
      });

      onCleanup(() => stop());
    });
  }
}
```

Ví dụ tập trung vào cleanup listener. Một ứng dụng chat thật còn cần quyết định liệu danh sách `messages` có được xóa khi đổi phòng hay lưu riêng theo từng phòng. Nếu không muốn trộn tin của A/B, hãy lưu message theo phòng hoặc kiểm tra lại room trước khi hiển thị. **Quản lý subscription đúng không thay thế quy tắc state nghiệp vụ.**

Ở đây `effect` được tạo trong constructor của component, thuộc injection context hợp lệ. Nó được quản lý theo vòng đời component, trừ khi ứng dụng chủ động tạo cơ chế sở hữu khác.

## 5. Nguồn sự kiện giả: không cần WebSocket và không cần chờ thời gian

Một fake gateway có thể lưu callback theo room trong một `Map`. Test trực tiếp gọi `emit` để tạo sự kiện, đồng thời kiểm tra số listener còn hoạt động:

```ts
import type { FeedPort, Notice } from './room-feed.component';

export class ManualFeed implements FeedPort {
  private readonly listeners =
    new Map<string, Set<(notice: Notice) => void>>();

  readonly operations: string[] = [];

  listen(
    roomId: string,
    onNotice: (notice: Notice) => void,
  ): () => void {
    let group = this.listeners.get(roomId);
    if (!group) {
      group = new Set();
      this.listeners.set(roomId, group);
    }
    group.add(onNotice);
    this.operations.push('open:' + roomId);

    let disposed = false;
    return () => {
      if (disposed) return;
      disposed = true;
      group!.delete(onNotice);
      if (group!.size === 0) this.listeners.delete(roomId);
      this.operations.push('close:' + roomId);
    };
  }

  emit(roomId: string, text: string): void {
    for (const listener of this.listeners.get(roomId) ?? []) {
      listener({ text });
    }
  }

  activeCount(roomId: string): number {
    return this.listeners.get(roomId)?.size ?? 0;
  }
}
```

Fake có ba ưu điểm:

1. **Không có mạng thật.** Không cần khởi động server và không phụ thuộc tốc độ nhận WebSocket event.
2. **Không có thời gian ngẫu nhiên.** Test quyết định chính xác khi nào một tin nhắn xuất hiện.
3. **Kiểm chứng cleanup trực tiếp.** Sau khi đổi room, số listener của room cũ phải bằng 0; khi destroy component, mọi listener do component này sở hữu phải được gỡ.

Lưu ý: `operations` là lịch sử kiểm thử của fake, **cố ý được giữ để quan sát**, không phải bằng chứng fake không còn object nào trong heap. Bất biến cốt lõi là listener đang hoạt động theo quyền sở hữu, không phải tổng số phần tử của log.

## 6. Kiểm thử Angular: đăng ký mới, cleanup cũ và destroy

Ta có thể kiểm tra component bằng `TestBed` với fake port. Khi cần đợi Angular hoàn tất công việc effect đã được lên lịch, dùng cơ chế đồng bộ hóa của framework như `fixture.detectChanges()` và `fixture.whenStable()`, thay vì chờ một khoảng mili giây đoán trước.

```ts
import { TestBed } from '@angular/core/testing';
import {
  FEED_PORT,
  RoomFeedComponent,
} from './room-feed.component';
import { ManualFeed } from './manual-feed';

describe('RoomFeedComponent cleanup', () => {
  let feed: ManualFeed;

  beforeEach(() => {
    feed = new ManualFeed();
    TestBed.configureTestingModule({
      imports: [RoomFeedComponent],
      providers: [{ provide: FEED_PORT, useValue: feed }],
    });
  });

  it('chỉ giữ listener của phòng hiện hành', async () => {
    const fixture = TestBed.createComponent(RoomFeedComponent);
    fixture.detectChanges();
    await fixture.whenStable();

    expect(feed.activeCount('A')).toBe(1);
    expect(feed.activeCount('B')).toBe(0);

    feed.emit('A', 'Tin A1');
    expect(fixture.componentInstance.messages()).toEqual(['Tin A1']);

    fixture.componentInstance.roomId.set('B');
    fixture.detectChanges();
    await fixture.whenStable();

    expect(feed.activeCount('A')).toBe(0);
    expect(feed.activeCount('B')).toBe(1);

    feed.emit('A', 'Tin đến muộn của A');
    expect(fixture.componentInstance.messages()).toEqual(['Tin A1']);

    feed.emit('B', 'Tin B1');
    expect(fixture.componentInstance.messages()).toEqual(['Tin A1', 'Tin B1']);

    fixture.destroy();
    expect(feed.activeCount('B')).toBe(0);
    expect(feed.operations).toEqual([
      'open:A',
      'close:A',
      'open:B',
      'close:B',
    ]);
  });
});
```

**Test đang chứng minh gì?**

- Đăng ký nguồn A sau khi component thực sự được Angular đồng bộ hóa.
- Mỗi lần đổi dependency sang B, cleanup A xảy ra trước khi listener B trở thành tài nguyên hoạt động của lượt mới.
- Một sự kiện giả gửi vào A sau khi cleanup không thể tác động tới component này.
- Destroy component giải phóng listener B, dù B chưa phát bất kỳ thông báo nào.

Không cần `await new Promise(r => setTimeout(r, 100))`. Ta **không đo thời gian effect chạy nhanh hay chậm**, mà buộc test thực thi đến ranh giới framework cần thiết rồi kiểm tra bất biến.

### Không lạm dụng việc kiểm tra thứ tự tuyệt đối

Với một effect cụ thể quản lý một listener, thứ tự `close:A` trước `open:B` xuất phát từ hợp đồng `onCleanup`. Nhưng nếu hệ thống có **nhiều effect độc lập**, đừng viết test phụ thuộc thứ tự ngẫu nhiên giữa các callback không có quan hệ nhân quả được xác định. Kiểm tra từng effect và trạng thái cuối, hoặc xây một luồng điều phối tập trung khi **thứ tự nghiệp vụ** thật sự quan trọng.

## 7. Kiểm thử số lượng: nhiều vòng tạo/hủy không được tích lũy listener

Một bug phổ biến là component bị hủy nhưng observer còn nằm trong service `providedIn: 'root'`. Sau 10 lần điều hướng, một sự kiện tạo 10 callback. Bài test không cần chụp heap để **phát hiện lỗi teardown về mặt chức năng**:

```ts
it('không tích lũy consumer sau nhiều lần tạo và hủy', async () => {
  for (let round = 0; round < 5; round++) {
    const fixture = TestBed.createComponent(RoomFeedComponent);
    fixture.detectChanges();
    await fixture.whenStable();

    expect(feed.activeCount('A')).toBe(1);

    fixture.destroy();
    expect(feed.activeCount('A')).toBe(0);
  }
});
```

Đoạn này nằm trong cùng `describe` và tái sử dụng `feed`/`TestBed` đã định nghĩa ở phần 6. Nó kiểm tra đúng quyền sở hữu của component; số lượt 5 là một mức lặp minh họa, không phải một ngưỡng ma thuật.

**Phân biệt:** số listener về 0 là bằng chứng cleanup nguồn đang theo dõi, nhưng không chứng minh mọi object đã được garbage collector thu hồi. Nếu cần xác định memory leak thực, hãy xem thêm heap snapshot và retaining path. Ngược lại, một bộ nhớ tăng do cache hợp lệ không nhất thiết nghĩa là listener chưa được gỡ.

## 8. Autosave và debounce: thay đồng hồ thật bằng đồng hồ giả

Màn hình chỉnh sửa có thể yêu cầu:

> Sau khi người dùng ngừng nhập **400 ms**, lưu bản nháp mới nhất. Nếu bản nháp đổi trong lúc timer đang chờ, hủy timer cũ. Nếu component bị hủy, không được để timer cũ tự chạy.

Nếu dùng `setTimeout` thật, test có thể phải chờ hàng trăm mili giây cho mỗi lần kiểm tra. Một cách tốt hơn là trừu tượng hóa clock:

```ts
export interface CancelHandle {
  cancel(): void;
}

export interface ClockPort {
  after(delayMs: number, task: () => void): CancelHandle;
}

export interface DraftWriter {
  save(text: string): void;
}
```

Ứng dụng thật có thể triển khai bằng timer của trình duyệt:

```ts
export class BrowserClock implements ClockPort {
  after(delayMs: number, task: () => void): CancelHandle {
    const id = setTimeout(task, delayMs);
    return { cancel: () => clearTimeout(id) };
  }
}
```

Trong test, `ClockPort` được thay bởi một đồng hồ điều khiển thủ công. Hai cách triển khai cùng hợp đồng nên component không biết mình đang dùng timer thật hay giả.

### Component dùng `effect(onCleanup)` để hủy timer cũ

```ts
import {
  Component,
  InjectionToken,
  effect,
  inject,
  signal,
} from '@angular/core';

export interface CancelHandle {
  cancel(): void;
}
export interface ClockPort {
  after(delayMs: number, task: () => void): CancelHandle;
}
export interface DraftWriter {
  save(text: string): void;
}

export const CLOCK_PORT = new InjectionToken<ClockPort>('ClockPort');
export const DRAFT_WRITER = new InjectionToken<DraftWriter>('DraftWriter');

@Component({
  selector: 'app-draft-autosave',
  standalone: true,
  template: `
    <textarea
      [value]="draft()"
      (input)="onInput($event)"
      aria-label="Bản nháp"
    ></textarea>
  `,
})
export class DraftAutosaveComponent {
  private readonly clock = inject(CLOCK_PORT);
  private readonly writer = inject(DRAFT_WRITER);
  readonly draft = signal('');

  constructor() {
    effect((onCleanup) => {
      const text = this.draft();
      if (text.trim() === '') return;

      const timer = this.clock.after(400, () => {
        this.writer.save(text);
      });
      onCleanup(() => timer.cancel());
    });
  }

  onInput(event: Event): void {
    this.draft.set((event.target as HTMLTextAreaElement).value);
  }
}
```

**Giới hạn nghiệp vụ:** code này mô hình hóa **lập lịch gọi một writer đồng bộ** sau 400 ms. Nó **không tự hủy một lệnh ghi đã được gửi**. Nếu `writer.save` thực hiện HTTP, phải thiết kế riêng chính sách đồng thời, idempotency, lỗi mạng và trạng thái “kết quả chưa xác định”. Trong nhiều ứng dụng autosave thật, một RxJS pipeline với `debounceTime`, `switchMap/concatMap` hoặc một state service có điều phối rõ ràng sẽ phù hợp hơn; ở đây `effect` phục vụ việc học **cleanup của timer**.

## 9. Một đồng hồ giả có thể tự điều khiển

Đồng hồ giả lưu các task dự kiến, có `advanceBy(ms)` để tiến thời gian **ảo**. Không có `setTimeout`, không có sleep, không có tác vụ nào tự chạy nếu test chưa yêu cầu:

```ts
import type { CancelHandle, ClockPort } from './draft-autosave.component';

interface ScheduledTask {
  readonly dueAt: number;
  readonly run: () => void;
}

export class ManualClock implements ClockPort {
  private nowMs = 0;
  private nextId = 1;
  private readonly tasks = new Map<number, ScheduledTask>();

  after(delayMs: number, task: () => void): CancelHandle {
    if (!Number.isFinite(delayMs) || delayMs < 0) {
      throw new Error('delayMs phải là số không âm');
    }

    const id = this.nextId++;
    this.tasks.set(id, {
      dueAt: this.nowMs + delayMs,
      run: task,
    });

    return {
      cancel: () => {
        this.tasks.delete(id);
      },
    };
  }

  get pendingCount(): number {
    return this.tasks.size;
  }

  advanceBy(deltaMs: number): void {
    if (!Number.isFinite(deltaMs) || deltaMs < 0) {
      throw new Error('deltaMs phải là số không âm');
    }

    const target = this.nowMs + deltaMs;

    while (true) {
      const due = [...this.tasks.entries()]
        .filter(([, task]) => task.dueAt <= target)
        .sort((a, b) =>
          a[1].dueAt - b[1].dueAt || a[0] - b[0],
        )[0];

      if (!due) break;

      const [id, task] = due;
      this.nowMs = task.dueAt;
      this.tasks.delete(id);
      task.run();
    }

    this.nowMs = target;
  }
}
```

Đồng hồ này được thiết kế tối thiểu cho bài học: task có ID tăng dần, có thể hủy, thực thi theo `dueAt` và thứ tự đăng ký nếu trùng thời điểm. Một clock giả sản xuất thực tế có thể bổ sung bảo vệ vòng lặp vô hạn, interval, microtask và khả năng tiến tới thời điểm kế tiếp. Ở đây chỉ cần đủ để chứng minh **timer cũ không được thực thi**.

### Test autosave với đồng hồ giả

```ts
import { TestBed } from '@angular/core/testing';
import {
  CLOCK_PORT,
  DRAFT_WRITER,
  DraftAutosaveComponent,
} from './draft-autosave.component';
import { ManualClock } from './manual-clock';

describe('DraftAutosaveComponent', () => {
  it('chỉ lưu bản nháp mới và hủy timer cũ', async () => {
    const clock = new ManualClock();
    const saved: string[] = [];

    TestBed.configureTestingModule({
      imports: [DraftAutosaveComponent],
      providers: [
        { provide: CLOCK_PORT, useValue: clock },
        {
          provide: DRAFT_WRITER,
          useValue: { save: (text: string) => saved.push(text) },
        },
      ],
    });

    const fixture = TestBed.createComponent(DraftAutosaveComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(clock.pendingCount).toBe(0); // Draft ban đầu rỗng.

    fixture.componentInstance.draft.set('A');
    fixture.detectChanges();
    await fixture.whenStable();
    expect(clock.pendingCount).toBe(1);

    clock.advanceBy(250); // 250 ms ảo, A chưa được lưu.
    expect(saved).toEqual([]);

    fixture.componentInstance.draft.set('AB');
    fixture.detectChanges();
    await fixture.whenStable();
    expect(clock.pendingCount).toBe(1); // Timer A đã bị hủy.

    clock.advanceBy(399);
    expect(saved).toEqual([]);

    clock.advanceBy(1);
    expect(saved).toEqual(['AB']);
    expect(clock.pendingCount).toBe(0);

    fixture.destroy();
    expect(clock.pendingCount).toBe(0);
  });
});
```

Vì sao test quyết định được kết quả?

1. `fixture.whenStable()` đưa Angular tới điểm effect đã xử lý các thay đổi trong ngữ cảnh test; **không đợi đồng hồ thật**.
2. `ManualClock.advanceBy(250)` tạo chính xác 250 ms ảo; chưa có task nào đến hạn.
3. Khi `draft` đổi từ A sang AB, Angular chạy cleanup của lượt A rồi đăng ký timer cho AB.
4. Timer của AB được tính từ thời điểm clock đang ở mốc 250 ms, nên tới mốc 650 ms mới chạy.
5. Sau 399 ms kế tiếp (đến mốc 649), `saved` rỗng; thêm 1 ms (mốc 650) chỉ lưu `AB`.

Không có thời gian ngẫu nhiên hay điều kiện “máy CI phải đủ nhanh”. Test chỉ cần đồng bộ đúng **hai bộ lập lịch độc lập**: effect của Angular qua test fixture và timer của ứng dụng qua clock giả.

### Kiểm tra hủy component trước khi timer chạy

```ts
it('không lưu sau khi component đã destroy', async () => {
  const clock = new ManualClock();
  const saved: string[] = [];
  TestBed.configureTestingModule({
    imports: [DraftAutosaveComponent],
    providers: [
      { provide: CLOCK_PORT, useValue: clock },
      {
        provide: DRAFT_WRITER,
        useValue: { save: (text: string) => saved.push(text) },
      },
    ],
  });

  const fixture = TestBed.createComponent(DraftAutosaveComponent);
  fixture.detectChanges();
  await fixture.whenStable();

  fixture.componentInstance.draft.set('Chưa lưu');
  fixture.detectChanges();
  await fixture.whenStable();
  expect(clock.pendingCount).toBe(1);

  fixture.destroy();
  expect(clock.pendingCount).toBe(0);

  clock.advanceBy(10_000);
  expect(saved).toEqual([]);
});
```

Đoạn này nằm trong cùng `describe` và dùng các import của test trước. Điều được xác nhận là **timer do component sở hữu không chạy nữa** sau destroy. Nếu một cuộc gọi ghi dữ liệu đã được khởi động trước destroy, không nên dùng test này để suy ra server đã rollback.

## 10. Khi nào dùng `fakeAsync()` và `tick()` thay clock tự viết?

Khi side effect thực sự dùng `setTimeout`/`setInterval` và môi trường kiểm thử Angular hỗ trợ cơ chế `fakeAsync` tương ứng (thường phụ thuộc Zone.js testing), có thể kiểm soát timer bằng `tick`:

```ts
import { Component, effect, signal } from '@angular/core';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';

@Component({
  selector: 'app-timeout-probe',
  standalone: true,
  template: `<p>{{ draft() }}</p>`,
})
class TimeoutProbeComponent {
  readonly draft = signal('');
  readonly writes: string[] = [];

  constructor() {
    effect(onCleanup => {
      const text = this.draft();
      if (!text) return;

      const id = setTimeout(() => this.writes.push(text), 200);
      onCleanup(() => clearTimeout(id));
    });
  }
}

describe('timeout cleanup with fakeAsync', () => {
  it('không thực thi timer cũ sau khi draft đổi', fakeAsync(() => {
    TestBed.configureTestingModule({
      imports: [TimeoutProbeComponent],
    });
    const fixture = TestBed.createComponent(TimeoutProbeComponent);
    fixture.detectChanges();

    fixture.componentInstance.draft.set('A');
    fixture.detectChanges(); // Đồng bộ hóa component effect.
    tick(100);

    fixture.componentInstance.draft.set('B');
    fixture.detectChanges(); // Cleanup A, lên lịch B.
    tick(199);
    expect(fixture.componentInstance.writes).toEqual([]);

    tick(1);
    expect(fixture.componentInstance.writes).toEqual(['B']);

    fixture.destroy();
  }));
});
```

Trong test sử dụng Zone.js tương thích, `tick(100)` tiến thời gian ảo của timer, không chờ 100 ms thật. `fixture.detectChanges()` được dùng để thực thi component effect ở ranh giới change detection phù hợp trước khi kiểm tra timer. Với một test environment **zoneless** hoặc fake timers của framework khác, cần dùng bộ điều khiển thời gian tương ứng thay vì giả định `fakeAsync` luôn khả dụng.

**So sánh hai cách:**

| Cách | Ưu điểm | Cẩn trọng |
| --- | --- | --- |
| Gateway/clock giả qua DI | Rõ ranh giới tài nguyên; không phụ thuộc timer thực; quan sát disposer. | Cần một abstraction phù hợp, tránh tạo abstraction chỉ để test một dòng đơn giản. |
| Angular `fakeAsync/tick` | Ít sửa code timer hiện có; dễ kiểm tra timeout/interval. | Phụ thuộc môi trường test và sự khác biệt giữa các hàng đợi microtask/macrotask. |
| RxJS `TestScheduler` | Mạnh với marble test: thời điểm emission và unsubscribe. | Không tự điều khiển mọi effect/change detection Angular hoặc mọi Promise bên ngoài. |
| `fixture.whenStable()` | Đợi các tác vụ mà Angular test environment theo dõi. | Không thay clock ảo; không tự giải quyết timer định kỳ hoặc HTTP chưa hoàn tất. |
| Sleep thật bằng `setTimeout` | Hầu như không có lợi thế trong unit test. | Chậm, flaky, không chứng minh causal ordering. |

Không trộn nhiều hệ thống fake timer mà không hiểu ai đang sở hữu lịch: Zone fakeAsync, Jest/Vitest fake timers, RxJS TestScheduler và manual clock **không tự chia sẻ cùng một đồng hồ**.

## 11. Cleanup Observable: tránh subscribe chồng mỗi lần effect chạy

Khi `effect` đăng ký một RxJS Observable theo ID hiện hành, mỗi lần ID đổi phải dọn **subscription của lượt trước**:

```ts
import { effect } from '@angular/core';

// Ở component có selectedId và api:
effect(onCleanup => {
  const id = this.selectedId();
  const subscription = this.api.watchUpdates$(id).subscribe({
    next: event => this.applyEvent(event),
    error: error => this.reportError(error),
  });

  onCleanup(() => subscription.unsubscribe());
});
```

Nếu không có `onCleanup`, mỗi lần ID đổi có thể tạo thêm một subscriber của ID cũ. Việc component còn sống không đồng nghĩa cần giữ **mọi subscription từng tạo** trong quá khứ.

### `takeUntilDestroyed` có thay thế `onCleanup` ở đây không?

`takeUntilDestroyed(this.destroyRef)` dừng subscription khi **owner bị destroy**, nhưng không tự dừng một subscription cũ mỗi khi **effect được chạy lại do dependency đổi**:

```ts
// Chưa đủ khi một effect có thể rerun nhiều lần:
effect(() => {
  const id = this.selectedId();
  this.api.watchUpdates$(id).pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(event => this.applyEvent(event));
});
```

Khi component còn sống, mỗi lượt của effect có thể để lại subscription cũ cho tới lúc component destroy. Sửa bằng `onCleanup(() => subscription.unsubscribe())` hoặc, tốt hơn khi bài toán thuần dữ liệu, **không subscribe trong effect** mà dùng một pipeline RxJS:

```ts
import { switchMap } from 'rxjs';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';

toObservable(this.selectedId).pipe(
  switchMap(id => this.api.watchUpdates$(id)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(event => this.applyEvent(event));
```

Trong ví dụ này, `switchMap` hủy inner cũ khi ID mới phát, còn `takeUntilDestroyed` dọn toàn chuỗi khi component bị hủy. **Hai phạm vi hủy khác nhau** và cần kiểm thử riêng. Đối với trạng thái cần render, có thể chuyển Observable đã chuẩn hóa sang `toSignal` để tránh subscription thủ công.

## 12. Kiểm thử cancellation và race condition: abort không phải rollback

Một effect có thể tạo `AbortController` để hủy theo thay đổi dependency:

```ts
import { effect } from '@angular/core';

// Trong component/service có api, logger, selectedId:
effect(onCleanup => {
  const id = this.selectedId();
  const controller = new AbortController();

  void this.api.prefetchDetails(id, controller.signal).catch(error => {
    if (!controller.signal.aborted) {
      this.logger.report(error);
    }
  });

  onCleanup(() => controller.abort());
});
```

Ở đây `prefetchDetails` là API minh họa có hỗ trợ `AbortSignal`. Nếu API không chấp nhận signal hoặc không hợp tác khi hủy, `abort()` có thể không ngăn toàn bộ công việc. Với Promise thuần không có cơ chế cancellation, cleanup chỉ có thể dùng **token/generation guard** để bỏ response cũ; bản thân Promise vẫn có thể hoàn tất.

### Test không cần fetch thật

Một fake adapter có thể lưu từng `AbortSignal`:

```ts
class PrefetchSpy {
  readonly requests: Array<{
    id: string;
    signal: AbortSignal;
    finish: () => void;
    fail: (reason: unknown) => void;
  }> = [];

  prefetchDetails(id: string, signal: AbortSignal): Promise<void> {
    return new Promise<void>((resolve, reject) => {
      // Test chủ động quyết định lúc hoàn thành hoặc báo lỗi.
      this.requests.push({
        id,
        signal,
        finish: resolve,
        fail: reject,
      });
    });
  }
}
```

Trong một test component được thiết kế tương tự, tiến hành:

1. Khởi tạo effect cho ID A; xác nhận fake ghi nhận một request A và `signal.aborted === false`.
2. Đổi dependency sang B, đồng bộ hóa effect bằng cơ chế test thích hợp.
3. Kiểm tra signal A chuyển thành `aborted === true`, signal B vẫn `false`.
4. Destroy owner; signal B cũng chuyển thành `true`.

Fake ở trên cung cấp **deferred Promise có thể chủ động resolve/reject**: sau khi kiểm tra các `AbortSignal`, test gọi `requests[i].finish()` hoặc `requests[i].fail(error)` và flush microtask theo môi trường test nếu cần. Nên giải quyết các Promise giả còn chờ trước khi kết thúc test, đặc biệt nếu môi trường ổn định Angular đang theo dõi chúng; tránh để một yêu cầu không bao giờ hoàn tất khiến `whenStable()` bị treo. Đây là minh họa về cấu trúc adapter, không phải một test component hoàn chỉnh.

### Định danh phiên để bỏ kết quả cũ

Với API không thể abort, có thể kiểm soát việc áp dụng response bằng mã lượt:

```ts
let generation = 0;

function loadLatest(id: string): void {
  const mine = ++generation;

  void api.load(id).then(result => {
    if (mine !== generation) return;
    render(result);
  }).catch(error => {
    if (mine !== generation) return;
    report(error);
  });
}

function invalidatePendingResults(): void {
  ++generation;
}
```

Đây là mẫu kiểm soát tính mới của kết quả phía client: một response cũ không được cập nhật màn hình. Nó **không hủy công việc server** và không bảo đảm một lệnh ghi đã commit hay rollback. Đối với HTTP GET, RxJS `switchMap` hoặc một API hỗ trợ AbortSignal thường biểu diễn chính sách “mới nhất thắng” rõ ràng hơn.

## 13. TestScheduler: kiểm soát luồng RxJS theo thời gian ảo

Khi tác dụng phụ được sinh từ Observable, `TestScheduler` có thể kiểm tra thời điểm subscription/hủy bằng marble test mà không đợi millisecond thật:

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('switchMap cancellation', () => {
  it('ngừng theo dõi request A khi có B', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
      const ids$ = hot('-a---b-------|', { a: 'A', b: 'B' });
      const requestA$ = cold('--------x|', { x: 'result A' });
      const requestB$ = cold('--y|', { y: 'result B' });

      const output$ = ids$.pipe(
        switchMap(id => id === 'A' ? requestA$ : requestB$),
      );

      expectObservable(output$).toBe('-------y-----|', {
        y: 'result B',
      });
      expectSubscriptions(requestA$.subscriptions).toBe('-^---!');
      expectSubscriptions(requestB$.subscriptions).toBe('-----^--!');
    });
  });
});
```

Diễn biến thời gian ảo:

- Frame 1: đăng ký request A.
- Frame 5: outer phát B, `switchMap` unsubscribe A rồi đăng ký B.
- Frame 7: chỉ có kết quả B được chuyển tới subscriber.
- Frame 13: outer hoàn tất; inner B đã hoàn tất nên output hoàn thành.

Test bảo đảm **subscription đã bị hủy ở client và response cũ không được phát**. Nếu request A là thao tác ghi tại server, việc unsubscribe **không chứng minh** server đã hủy tác vụ đó.

### TestScheduler không thay thế đồng bộ hóa effect Angular

`TestScheduler` điều khiển scheduler của Observable nằm trong phạm vi test RxJS. Nó không tự flush một root effect Angular đang được lên lịch bằng cơ chế khác, không tự tạo response HTTP và không tự resolve một Promise tùy ý. Khi test vừa có Angular effect vừa có Observable, hãy xác định **phần nào do scheduler nào điều khiển**, rồi chọn ranh giới test nhỏ nhất có thể.

## 14. Những race cần chủ động kiểm thử

| Tình huống | Cách mô phỏng xác định | Kết quả mong muốn |
| --- | --- | --- |
| Đổi nguồn A → B trước khi A phát | Fake gateway, đổi Signal rồi flush effect | Listener A bị gỡ; B hoạt động. |
| A phát sau khi đã cleanup | `manualFeed.emit('A', ...)` | Component không nhận A. |
| Destroy trước khi timer autosave chạy | ManualClock, `fixture.destroy()`, `advanceBy` | Không có lệnh lưu. |
| Bản nháp đổi A → AB ở mốc 250 ms | ManualClock `advanceBy(250)` | Chỉ lưu AB sau 400 ms kể từ lần nhập mới. |
| Timer đã chạy trước khi hủy | Advance clock tới hạn rồi destroy | Tác dụng phụ đã xảy ra không được giả vờ hoàn tác. |
| Nguồn Observable lỗi | Fake source phát `error` | Xử lý lỗi theo hợp đồng; teardown chạy. |
| Event listener được tạo ở mỗi rerun | Đếm `activeCount` theo từng lần thay đổi | Không tăng tích lũy subscription. |
| Một effect đọc Signal ngoài ý muốn | Đổi riêng Signal phụ, quan sát số lần kết nối | Không đăng ký lại nếu đó không phải dependency nghiệp vụ. |
| HTTP response cũ đến sau response mới | `TestScheduler` hoặc `HttpTestingController` | Response cũ không ghi đè UI hiện hành. |
| Component destroy khi request đang chạy | Fake AbortSignal hoặc HTTP test | Client dọn subscription / báo abort; không suy luận rollback server. |

Kiểm thử nên cố ý đẩy hệ thống vào những ranh giới này, thay vì chỉ kiểm tra “đợi đủ lâu thì cuối cùng giao diện hiện đúng”.

## 15. Tránh dependency tình cờ khiến effect làm lại side effect

Angular ghi nhận những Signal được đọc đồng bộ trong lượt effect. Nếu effect đăng ký nguồn theo `roomId` nhưng cũng đọc một Signal chỉ dùng để logging, thay đổi giá trị log có thể khiến effect **dọn và tạo lại listener không cần thiết**:

```ts
import { effect, signal, untracked } from '@angular/core';

const roomId = signal('A');
const debugLabel = signal('dev');

effect(onCleanup => {
  const id = roomId();
  const label = untracked(() => debugLabel());
  console.debug('Đăng ký', id, '(', label, ')');

  const stop = gateway.listen(id, notice => {
    consume(notice);
  });
  onCleanup(stop);
});
```

Đoạn code là mẫu trong injection context đã cung cấp `gateway` và `consume`. `untracked` cho phép đọc `debugLabel` mà không làm nó trở thành dependency của effect. Như vậy, chỉ đổi nhãn debug không cần gây cleanup/re-subscribe phòng hiện hành.

**Cần kiểm thử điều gì?** Khởi tạo một listener cho A, đổi `debugLabel`, đồng bộ hóa Angular rồi xác minh `operations` không có cặp `close:A/open:A` mới. Nếu có, thử xem effect đã vô ý đọc một Signal khác trong lượt hiện hành hay chưa.

`untracked` không phải cơ chế giấu một dependency nghiệp vụ thật. Nếu listener phải thay khi locale, quyền truy cập hoặc room thay đổi, các Signal đó **phải được track** và test cần xác nhận cleanup/rerun tương ứng.

## 16. Vòng đời component effect, root effect và cleanup thủ công

Effect được tạo trong context component thường gắn với vòng đời của component. Effect được tạo trong một root service có thể sống lâu hơn nhiều component và được lên lịch theo cơ chế khác. Vì thế phải xác định rõ **ai là owner**.

### Trường hợp component effect

```ts
@Component({
  selector: 'app-room',
  standalone: true,
  template: `<p>{{ roomId() }}</p>`,
})
export class RoomComponent {
  readonly roomId = signal('A');

  constructor() {
    effect(onCleanup => {
      // Tài nguyên chỉ cần khi component sống.
      const stop = startListening(this.roomId());
      onCleanup(stop);
    });
  }
}
```

Đây là mẫu rút gọn với các import Angular và `startListening` được cung cấp bởi ứng dụng. Khi component bị hủy, effect và cleanup của tài nguyên do nó sở hữu được dọn theo vòng đời.

### Trường hợp quản lý bằng `EffectRef`

`effect()` trả về `EffectRef`. Nếu một effect cần được hủy **trước khi owner bị destroy**, có thể gọi `destroy()` có chủ đích:

```ts
import { effect, EffectRef } from '@angular/core';

// Trong injection context của component/service:
const ref: EffectRef = effect(onCleanup => {
  const stop = gateway.listen(selectedRoom(), handleNotice);
  onCleanup(stop);
});

// Khi nghiệp vụ không cần đồng bộ nữa:
ref.destroy();
```

`EffectRef.destroy()` đóng effect và chạy cleanup đã đăng ký cho lượt đang hoạt động. Không nên dùng cách này để thay vòng đời Angular nếu chỉ cần dọn bình thường khi component destroy.

### `manualCleanup` là trách nhiệm bổ sung

Khi dùng `effect(..., { manualCleanup: true })`, bạn chủ động nhận trách nhiệm gọi `EffectRef.destroy()`. Nếu không quản lý ownership rõ, có nguy cơ effect và tài nguyên sống quá lâu. Tạo một root effect rồi mong nó tự dừng khi một component con rời trang cũng là nhầm phạm vi.

### Không biến một callback cleanup thành nơi phát trạng thái giả

`onCleanup` chỉ cho biết lượt effect bị thay thế hoặc effect bị hủy. Nó **không nói** request HTTP thành công, đơn hàng đã bị hủy ở server hay dữ liệu đã lưu xong. Cleanup phù hợp để:

- Gỡ listener.
- Hủy timer đang chờ.
- Hủy subscription cũ.
- Gửi yêu cầu abort hợp tác.
- Giải phóng tài nguyên mà lượt effect đang sở hữu.

Nếu nghiệp vụ cần phân biệt `saved/failed/unknown/canceled`, phải dựa vào kết quả thực tế từ adapter/server và thiết kế kiểu state tương ứng.

## 17. Các sai lầm gây flaky test và sai ngữ nghĩa

### Sai lầm 1: ngủ 50–500 ms rồi đoán effect đã chạy

`setTimeout` thật không cho biết Angular đã thực thi lượt effect cần kiểm tra hay chưa. Dùng `fixture.detectChanges()/whenStable()`, đồng hồ ảo hoặc scheduler tương ứng.

### Sai lầm 2: kiểm tra cleanup ngay sau `signal.set()` mà không đồng bộ hóa effect

Cleanup thường chạy **trước lượt effect kế tiếp** hoặc khi destroy, không phải luôn đồng bộ ngay trong `set()`. Test phải cho Angular xử lý thay đổi trước khi assert.

### Sai lầm 3: tin rằng `onCleanup` chỉ chạy khi component bị hủy

Callback cleanup cũng chạy trước mỗi lần effect được thực thi lại. Điều này là chìa khóa để không tích lũy subscription/timer khi dependency đổi.

### Sai lầm 4: chỉ dùng `takeUntilDestroyed` cho các subscription tạo bên trong effect

`takeUntilDestroyed` dọn lúc owner destroy nhưng không tự hủy inner cũ sau mỗi rerun của effect. Cần `onCleanup` hoặc chuyển sang `switchMap` với cơ chế teardown toàn chuỗi.

### Sai lầm 5: dùng `computed` để mở WebSocket hoặc gửi HTTP

Computed là giá trị dẫn xuất, có cache và đánh giá lười; không phải nơi thực hiện side effect. Đưa việc mở/đóng tài nguyên vào layer hiệu ứng có ownership rõ ràng.

### Sai lầm 6: dùng `EffectRef.destroy()` mà quên dọn tài nguyên đã tạo ở ngoài effect

`destroy()` chỉ chạy những cleanup thực sự được đăng ký cho effect. Timer, listener hoặc subscription được tạo ở code khác vẫn cần owner và teardown riêng.

### Sai lầm 7: test chỉ kiểm tra có gọi API mà không kiểm tra gỡ đăng ký

Một component có thể tạo đúng listener B nhưng vẫn giữ listener A. Hãy kiểm tra `activeCount(A) === 0` và thứ tự cleanup/rerun cần thiết.

### Sai lầm 8: trộn đồng hồ thật và đồng hồ giả

Khi timer do `ManualClock` quản lý, gọi `tick(400)` của Angular không làm clock đó tiến. Khi sử dụng RxJS `TestScheduler`, đừng tưởng mọi Promise và Angular root effect cũng chạy theo thời gian marble.

### Sai lầm 9: coi abort/unsubscribe là rollback server

Cleanup ngừng theo dõi hoặc yêu cầu hủy phía client; một thao tác ghi đã đến server vẫn có thể commit. Cần trạng thái server, idempotency và hủy nghiệp vụ khi yêu cầu điều đó.

### Sai lầm 10: test phụ thuộc thứ tự giữa nhiều effect độc lập

Không nên giả định một thứ tự lịch chạy ngẫu nhiên nếu Angular không cung cấp hợp đồng nhân quả ấy. Nếu nghiệp vụ cần thứ tự, tạo một pipeline/hàng đợi có quy tắc rõ rồi kiểm thử chính quy tắc đó.

### Sai lầm 11: để test `whenStable()` chờ một nguồn không thể hoàn tất

Timer định kỳ, request giả không bao giờ hoàn thành hoặc task bị treo có thể khiến test mất ổn định. Fake nên cung cấp khả năng resolve/reject/cancel, và test nên điều khiển từng trường hợp thay vì đợi một lời hứa vô hạn.

## 18. Bài tập thực hành: autosave và theo dõi phòng thông báo

**Bối cảnh:** Một component Angular cho phép người dùng chọn phòng thông báo và chỉnh sửa ghi chú. Phần thông báo nhận dữ liệu từ service sống lâu; phần ghi chú tự lưu sau **400 ms không có thay đổi mới**. Khi đổi phòng hoặc đóng component, không được giữ listener/timer cũ.

**Dữ kiện mô phỏng:**

- Ban đầu `roomId = 'A'` và bản nháp rỗng.
- Sau khi đã đăng ký phòng A, người dùng đổi sang B.
- Người dùng nhập bản nháp `'H'` tại mốc 0 ms ảo.
- Tại mốc **250 ms**, người dùng sửa thành `'Hello'`.
- Không có thay đổi nào khác cho tới mốc 650 ms.
- Sau đó, có một kịch bản **độc lập** trong đó component bị hủy trước khi timer đến hạn.

**Yêu cầu:**

1. Viết `effect(onCleanup)` đăng ký listener theo `roomId` và dọn listener cũ khi phòng thay đổi.
2. Tạo fake gateway lưu các listener theo phòng. Không sử dụng WebSocket thật trong test; kiểm tra `activeCount('A')` và `activeCount('B')`.
3. Phát một thông báo cho A sau khi đã chuyển sang B. Chứng minh callback của component cũ không chạy.
4. Tạo một `ClockPort` và fake clock có `advanceBy` để kiểm thử autosave mà không dùng sleep.
5. Với bản nháp 'H' rồi 'Hello' tại mốc 250 ms, xác nhận 'H' **không được lưu** và 'Hello' chỉ được lưu tại mốc **650 ms**, tức 400 ms sau lần chỉnh sửa cuối.
6. Ở kịch bản destroy độc lập, xác minh timer còn chờ được hủy; tiến đồng hồ 10 giây ảo cũng không tạo lệnh lưu.
7. Viết test tạo/hủy component năm lần. Xác nhận số listener và task do mỗi component sở hữu trở về 0.
8. Tạo một lỗi cố tình: đặt `takeUntilDestroyed` bên trong effect nhưng không dùng `onCleanup`; giải thích vì sao subscription cũ vẫn có thể sống tới khi component destroy.
9. Tạo một test RxJS với `TestScheduler` để chứng minh `switchMap` unsubscribe request A khi có B.
10. Giả sử autosave chuyển thành HTTP POST: giải thích vì sao hủy timer khác hủy HTTP, và vì sao HTTP bị abort không chứng minh bản lưu đã rollback ở server.

### Gợi ý tự đối chiếu

| Mốc | Sự kiện | Timer / listener đúng |
| --- | --- | --- |
| Đăng ký A | Effect chạy | A = 1, B = 0. |
| Đổi A → B, effect chạy lại | Cleanup A trước, tạo B | A = 0, B = 1. |
| 0 ms ảo | Nhập H | Timer H đến hạn ở 400 ms. |
| 250 ms ảo | Nhập Hello | Timer H bị hủy; timer Hello đến hạn ở 650 ms. |
| 649 ms ảo | Chưa tới hạn Hello | Chưa lưu gì. |
| 650 ms ảo | Timer Hello chạy | Chỉ lưu 'Hello'. |
| Destroy trước deadline, trong test khác | Cleanup timer và listener | Sau destroy không có callback/lệnh lưu mới. |

Đề bài dùng **hai kịch bản autosave độc lập**: kịch bản thứ nhất kiểm tra giờ lưu 650 ms; kịch bản destroy kiểm tra không còn tác dụng phụ sau khi owner biến mất. Không cộng dồn dữ liệu giữa các test rồi hiểu sai mốc thời gian.

## 19. Checklist trước khi kết luận test side effect ổn định

1. **Xác định owner:** component effect, root service, NgRx Effect hay một subscription riêng đang sở hữu tài nguyên nào?
2. **Có cleanup đúng:** đăng ký bằng `onCleanup` cho mỗi lượt effect; dọn trước rerun và khi destroy.
3. **Không chờ may rủi:** không dùng sleep thật để đoán Angular đã chạy; chọn ranh giới change detection và scheduler được điều khiển.
4. **Fake kiểm soát đầu vào:** gateway có `emit` và `activeCount`; clock có `advanceBy`, task có `cancel`.
5. **Dọn đúng lượt cũ:** đổi A → B phải gỡ A; component destroy phải gỡ B.
6. **Kiểm tra thời gian ảo chính xác:** timer mới tính từ lần cập nhật mới; không vô tình giữ deadline của timer cũ.
7. **Tách nhiều scheduler:** Angular effect, timer, Promise, RxJS TestScheduler không được giả định cùng một hàng đợi.
8. **Không tạo state giả:** cleanup là dọn tài nguyên, không phải tín hiệu giao dịch thành công hay thất bại.
9. **Không rò subscription:** test nhiều vòng tạo/hủy và kiểm tra số consumer hiện hoạt động trở về mức dự kiến.
10. **Kiểm tra cả nhánh lỗi:** test adapter thất bại, hủy và kết quả đến muộn; log không được che một lỗi lập trình.
11. **Giữ computation thuần túy:** `computed` cho state dẫn xuất, `effect` cho tích hợp bên ngoài có lifecycle rõ.
12. **Hiểu giới hạn của test:** test cleanup client không xác minh rollback một thao tác đã được máy chủ xử lý.

## 20. Tổng kết

**Kiểm thử side effect đáng tin cậy không phải kiểm tra “đã đợi bao lâu”, mà là kiểm tra “sự kiện nào phải khiến tài nguyên nào được tạo hoặc dọn”.**

- `effect(onCleanup)` cho phép gắn một disposer với **mỗi lượt chạy** của effect; cleanup được thực hiện trước lần chạy tiếp theo và khi effect bị destroy.
- `TestBed` cùng `fixture.detectChanges()/whenStable()` cho phép quan sát sau khi Angular đồng bộ hóa những thay đổi đã được lên lịch; không nên trông đợi `set()` đồng bộ chạy callback effect ngay.
- Gateway giả giúp kiểm tra số listener và việc phát sự kiện cũ; đồng hồ giả hoặc `fakeAsync/tick` giúp kiểm tra timer mà không chờ thời gian thực.
- `TestScheduler` phù hợp để chứng minh thời điểm emission và unsubscribe của luồng RxJS; không tự điều khiển mọi Promise hay effect Angular.
- `takeUntilDestroyed` xử lý vòng đời của owner; `onCleanup` và `switchMap` giải quyết việc **thay thế công việc cũ** khi dependency hoặc sự kiện mới xuất hiện.
- Side effect đã thực hiện, nhất là lệnh ghi tại máy chủ, không thể được tuyên bố rollback chỉ vì callback cleanup đã chạy.

**Nguyên tắc cuối:** hãy thiết kế sao cho mỗi tài nguyên có một owner, mỗi tác vụ có một điểm cleanup, mỗi test có một đồng hồ hoặc nguồn sự kiện có thể điều khiển, và mỗi assertion kiểm tra một bất biến nghiệp vụ rõ ràng.
