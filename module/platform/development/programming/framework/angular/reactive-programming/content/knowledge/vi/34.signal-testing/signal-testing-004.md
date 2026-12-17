# Kiểm thử effect bằng cơ chế ổn định phù hợp runner, TestBed và phiên bản

> **Chương:** Kiểm thử Signals  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Khi một Angular Signal được cập nhật, giá trị của nó có thể đọc ngay:

~~~ts
const count = signal(1);
count.set(2);
expect(count()).toBe(2);
~~~

Nhưng điều đó **không có nghĩa callback của `effect()` đã chạy** ngay tại dòng `set(2)`. Angular lên lịch thực thi effect trong cơ chế đồng bộ hóa phù hợp với injection context, change detection và phiên bản framework. Đối với một bài kiểm thử, câu hỏi quan trọng không phải “có thể `sleep(10)` được không?”, mà là:

**Test đang chờ cơ chế nào để trạng thái ứng dụng ổn định, và cơ chế ấy có đúng với loại effect, runner và phiên bản Angular đang sử dụng không?**

Bài học đi từ mô hình lập lịch, cách dựng TestBed, ví dụ component effect và root effect đến việc xử lý asynchronous work, cleanup, fake timers và các biến thể của Jasmine/Jest/Vitest. Mục tiêu là viết **kiểm thử có ranh giới thời gian rõ**, ít phụ thuộc chi tiết nội bộ và phát hiện được lỗi thực tế.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một lời gọi `signal.set()` đồng bộ không chứng minh callback của `effect()` đã thực thi.
2. Phân biệt kiểm thử `computed()` thuần với kiểm thử `effect()` có lịch chạy và side effect.
3. Phân biệt **component/view effect** và **root effect** theo nơi tạo, vòng đời và cơ chế đồng bộ hóa.
4. Chọn đúng công cụ ổn định của Angular TestBed như `TestBed.tick()`, `fixture.detectChanges()` và `fixture.whenStable()` theo API của **phiên bản đã cài**.
5. Hiểu vì sao `TestBed.flushEffects()` xuất hiện trong code cũ, và vì sao không nên sao chép máy móc sang Angular mới.
6. Phân biệt Jasmine/Karma, Jest, Vitest; **Zone-based** và **zoneless**, native async và `fakeAsync`/timer mocks.
7. Kiểm thử việc effect chạy lần đầu, rerun khi dependency đổi, không rerun khi dependency không đổi, dynamic dependencies và `untracked()`.
8. Kiểm thử `EffectRef.destroy()`, `DestroyRef`, cleanup callback và request/subscription hết hạn.
9. Tách việc Angular đồng bộ effect khỏi việc HTTP, RxJS, Promise, timer và UI thực sự hoàn tất.
10. Viết test matrix, chẩn đoán flaky tests và giải các bài tập thực hành có đáp án.

## 1. Bản chất: Signals đọc đồng bộ, effects được lên lịch

### 1.1. Ba API có ba vai trò khác nhau

~~~ts
import { computed, effect, signal } from '@angular/core';

const quantity = signal(2);
const unitPrice = signal(50);

const total = computed(() =>
  quantity() * unitPrice()
);

// Lệnh này cần injection context hợp lệ; chỉ minh họa ý tưởng.
effect(() => {
  console.log('Tổng mới:', total());
});
~~~

| Thành phần | Kết quả chính | Dùng kiểm thử nào? |
| --- | --- | --- |
| `signal()` | Writable state đồng bộ | Gọi `set/update` rồi đọc lại giá trị |
| `computed()` | Giá trị dẫn xuất, lazy và được memoize | Đọc `computed()`, assert đầu ra; không cần effect |
| `effect()` | Công việc có tác động phụ khi dependency thay đổi | Chờ Angular thực thi lịch effect, assert hành vi |

Một `computed` có thể được đánh giá khi đọc và chỉ tính lại lúc dependency làm nó invalidated. Một effect có **chu kỳ thực thi** riêng. Không được lấy kết luận “computed cập nhật ngay” rồi áp lên effect.

### 1.2. Ví dụ “test pass ở máy tôi” dễ sai

~~~ts
const counter = signal(0);
const observed: number[] = [];

// Chỉ có thể tạo trong injection context phù hợp.
effect(() => observed.push(counter()));

counter.set(1);
expect(observed).toEqual([0, 1]); // Không đáng tin!
~~~

Test trên có ít nhất ba giả định sai:

1. `effect()` được phép tạo tại vị trí bất kỳ, không cần injection context.
2. Effect lần đầu đã chạy trước khi `counter.set(1)`.
3. Update `counter.set(1)` lập tức gọi lại callback.

Trong thực tế, việc tạo effect cần injection context hoặc injector được truyền rõ, và thời điểm callback chạy phụ thuộc cơ chế scheduling của Angular.

### 1.3. Một effect đọc “giá trị mới nhất” khi được chạy

~~~text
Input signal: 0
Test tạo effect, Angular đánh dấu cần chạy.
Test set(1).
Test set(2).
Angular mới chạy effect một lần sau đó.
Effect có thể quan sát 2; không có nghĩa phải log 0,1,2.
~~~

Đừng yêu cầu một effect ghi nhận **mọi giá trị trung gian** nếu đó không phải hợp đồng của API. Nếu nghiệp vụ cần xử lý *từng event* (mỗi click/order), dùng Observable/event stream hoặc command queue có semantics rõ; `effect()` không thay thế hàng đợi sự kiện không được mất phần tử.

### 1.4. Sự khác nhau giữa “được lên lịch” và “đã ổn định”

- **Signal write:** đã ghi state hiện hành.
- **Scheduling:** Angular biết effect/change detection có công việc cần thực thi.
- **Execution:** effect callback thực sự chạy.
- **Stabilization:** các công việc Angular đang theo dõi theo cơ chế thích hợp đã được xử lý đến trạng thái ổn định.
- **External completion:** một Promise/HTTP/Observable/timer bên ngoài đã xong, nếu nó **được test điều khiển và theo dõi**.

Chờ Angular stable không mặc nhiên đồng nghĩa một backend request đã có response, hoặc một interval vô hạn đã dừng. Test cần xác định **ranh giới nào** nó phải điều khiển.

## 2. Hai nơi tạo effect: component context và root context

Angular có những cơ chế chạy effect phụ thuộc vào **context sở hữu effect**. Các chi tiết lịch chạy đã được framework điều chỉnh qua các phiên bản; test không nên dựa trên một thứ tự microtask cụ thể nếu không được công khai bảo đảm.

### 2.1. Effect gắn với component/directive/service trong component tree

Ví dụ component:

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  effect,
  signal
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-counter-panel',
  template: `
    <button type="button" (click)="increment()">
      Tăng
    </button>
    <output>{{ count() }}</output>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class CounterPanelComponent {
  readonly count = signal(0);
  readonly effectRuns: number[] = [];

  constructor() {
    effect(() => {
      this.effectRuns.push(this.count());
    });
  }

  increment(): void {
    this.count.update(value => value + 1);
  }
}
~~~

Effect được tạo trong injection context của component, gắn với lifecycle của component. Khi component bị destroy, effect tương ứng được cleanup theo ownership mặc định.

Trong nhiều phiên bản Angular gần đây, **component effects** được xử lý trong quá trình Angular đồng bộ hóa/change detection của component tree, khác với root effects có thể chạy ngoài tree. Điều cần kiểm thử là hành vi cuối, không hard-code “effect chạy trước/giữa/sau hook X” khi điều đó không phải hợp đồng rõ của phiên bản dự án.

### 2.2. Root effect trong TestBed injection context

~~~ts
import { TestBed } from '@angular/core/testing';
import { effect, signal } from '@angular/core';

const source = signal(0);
const observed: number[] = [];

const ref = TestBed.runInInjectionContext(() =>
  effect(() => {
    observed.push(source());
  })
);
~~~

`runInInjectionContext` cung cấp injection context đúng cho việc tạo effect. Trong ví dụ TestBed environment, effect thường là **root effect**; TestBed sẽ sở hữu resource lifecycle phù hợp, và ta cũng giữ `EffectRef` để chủ động destroy nếu cần.

Điểm khác: ở component test ta có `fixture` và change-detection lifecycle; ở root effect test có thể **không có component fixture**, nên `fixture.detectChanges()` không phải thứ có sẵn để gọi.

### 2.3. Matrix khái niệm

| Loại | Tạo ở đâu | Owner lifetime | Cơ chế đồng bộ hóa cần xét |
| --- | --- | --- | --- |
| Component effect | Constructor/component injection context | Component/host view | Component CD + Angular stabilization |
| Root effect | Root/environment injector hoặc TestBed injection context | Injector, hoặc EffectRef nếu manual cleanup | Root scheduling + Angular TestBed synchronization |
| Effect tạo với `injector` option | Nơi có injector được truyền | Theo injector/options | Phải biết injector đó là component hay root |
| Effect trong service provided tại component | Service sở hữu bởi component injector | Thường theo component injector | Không mặc định đồng nhất với root-provided service |

**Câu hỏi đầu tiên khi test bị fail:** effect này thực sự được tạo bằng injector nào? Nếu câu trả lời không rõ, rất dễ chọn nhầm cách flush hoặc destroy.

## 3. Cơ chế ổn định: đừng áp một công thức cho mọi dự án

### 3.1. Các công cụ có mục đích khác nhau

| API/test technique | Nó làm gì | Không nên tự suy |
| --- | --- | --- |
| `TestBed.tick()` | Đồng bộ Angular TestBed theo khả năng của phiên bản hỗ trợ; xử lý công việc Angular cần đồng bộ | Không phải đồng hồ giả tăng thời gian N ms |
| `fixture.detectChanges()` | Kích hoạt change detection cho fixture | Không bảo đảm mọi HTTP/timer/root async đã xong |
| `fixture.whenStable()` | Trả Promise khi cơ chế stability của fixture cho biết app ổn định | Không tự cấp dữ liệu cho request bị mock chưa trả |
| `fakeAsync(...)` | Zone-based virtual async testing ở môi trường hỗ trợ | Không phù hợp mặc định với mọi zoneless/Jest/Vitest setup |
| `tick(ms)` từ `@angular/core/testing` | Tiến đồng hồ ảo trong fakeAsync zone | **Khác** `TestBed.tick()`; không là universal effect flush |
| `flushMicrotasks()` | Flush microtask queue của fakeAsync zone | Không thay CD/synchronization trên mọi Angular version |
| Runner fake timers | Thay thế timer APIs theo Jest/Vitest | Không tự động tương đương Angular scheduler |
| `HttpTestingController.flush()` | Cung cấp response HTTP test theo chủ ý | Không tự chạy mọi phase component CD |

### 3.2. Cẩn trọng với hai tên “tick”

~~~ts
import { TestBed, tick } from '@angular/core/testing';

// Angular TestBed synchronization (khi phiên bản hỗ trợ):
TestBed.tick();

// Tiến N mili-giây trong fakeAsync zone:
tick(1000);
~~~

Đây là **hai API khác nhau**, có công việc khác nhau. Nếu gặp code đang `tick(0)` để “flush effect”, cần hỏi effect thuộc loại nào, runner có Zone fakeAsync hay không, và Angular đã cung cấp API stabilization mới chưa.

### 3.3. API cũ `flushEffects` và đường chuyển đổi

Một số dự án Angular cũ dùng:

~~~ts
// Ví dụ code lịch sử; chỉ dùng khi phiên bản thực tế hỗ trợ.
TestBed.flushEffects();
~~~

API này xuất hiện trong hướng dẫn/test suite của các phiên bản trước, nhưng không nên coi nó là **lựa chọn mặc định xuyên mọi Angular version**. Trong các Angular mới hỗ trợ `TestBed.tick()`, cách đồng bộ TestBed đầy đủ hơn được ưu tiên khi phù hợp; trong codebase cũ cần theo public testing APIs đúng phiên bản được khóa trong dependency.

**Quy tắc thực hành:** kiểm tra API đang tồn tại trên **Angular đã cài** và migration guide của phiên bản đó trước khi đổi hàng loạt `flushEffects()` sang `tick()`. Đổi tên API máy móc không bảo đảm thứ tự effect/CD và assertions vẫn tương đương.

### 3.4. Runner là một trục, Zone mode là một trục khác

Đừng đánh đồng:

~~~text
"Jasmine = Zone"
"Jest = fakeAsync"
"Vitest = zoneless"
~~~

Jasmine, Jest và Vitest là **runner/assertion/mocking ecosystem**. Zone-based hay zoneless là **cách Angular application/testing environment được cấu hình**. Một runner có thể được dùng với các tích hợp khác nhau, và setup quyết định việc `fakeAsync`, fake timers, `whenStable()` có tương tác đúng hay không.

| Runner | Điểm cần xác nhận trước khi test effect |
| --- | --- |
| Jasmine/Karma | Angular test environment, Zone/testing integration, fixture setup |
| Jest | Angular preset, test environment, fake timers có được bật toàn cục không |
| Vitest | Angular test environment/integration, zoneless hoặc Zone mode, fake timers |
| Bất kỳ runner nào | Phiên bản `@angular/core` + `@angular/core/testing`, CD scheduling, cleanup |

Không suy lịch effect từ runner name; hãy dựa trên **Angular testing integration thực tế**.

## 4. Một helper ổn định fixture có chủ đích

Đối với component test, mục tiêu thường là **component đã qua change detection và effect/view đã được Angular xử lý**. Một helper đơn giản:

~~~ts
// Dùng trong các test có Angular ComponentFixture.
import { ComponentFixture } from '@angular/core/testing';

async function settleComponent<T>(
  fixture: ComponentFixture<T>
): Promise<void> {
  fixture.detectChanges();
  await fixture.whenStable();
  // Cập nhật DOM sau khi các công việc được Angular theo dõi
  // đã làm trạng thái component thay đổi.
  fixture.detectChanges();
}
~~~

Helper này chỉ có nghĩa **nếu TestBed/fixture đã được khởi tạo đúng** và application thực sự đạt stability. Nếu có interval vô hạn đang được theo dõi, một Promise không resolve, hoặc fake timers khóa scheduler thì `whenStable()` có thể không kết thúc. Không “sửa” trường hợp đó bằng cách tăng thời gian sleep: hãy điều khiển nguồn bất đồng bộ gây pending.

### 4.1. Kiểm thử effect chạy lần đầu

Sử dụng component `CounterPanelComponent` ở mục 2:

~~~ts
import { TestBed } from '@angular/core/testing';

describe('CounterPanelComponent', () => {
  it('chạy effect lần đầu sau Angular stabilization', async () => {
    await TestBed.configureTestingModule({
      imports: [CounterPanelComponent]
    }).compileComponents();

    const fixture = TestBed.createComponent(
      CounterPanelComponent
    );

    await settleComponent(fixture);
    expect(fixture.componentInstance.effectRuns).toEqual([0]);
  });
});
~~~

Test **không** assert rằng `effectRuns=[0]` ngay sau `createComponent`. Thời điểm cần kiểm tra là **sau khi Angular đã có cơ hội thực thi effect** trong fixture.

### 4.2. Kiểm thử rerun khi Signal thay đổi

~~~ts
it('effect quan sát phiên bản mới sau stabilization', async () => {
  await TestBed.configureTestingModule({
    imports: [CounterPanelComponent]
  }).compileComponents();

  const fixture = TestBed.createComponent(
    CounterPanelComponent
  );
  await settleComponent(fixture);
  expect(fixture.componentInstance.effectRuns).toEqual([0]);

  fixture.componentInstance.count.set(3);
  await settleComponent(fixture);

  expect(fixture.componentInstance.effectRuns).toEqual([0, 3]);
  expect(
    fixture.nativeElement.querySelector('output')
      .textContent.trim()
  ).toBe('3');
});
~~~

Test này kiểm tra **hai hợp đồng**: effect quan sát state mới và DOM hiển thị đúng count. Nếu mục tiêu chỉ là tính toán dẫn xuất, không cần test effect; đọc `computed` trực tiếp nhanh và rõ hơn.

### 4.3. Kiểm thử click thay vì gán Signal trực tiếp khi cần UI behavior

~~~ts
it('click Tăng cập nhật Signal và effect', async () => {
  await TestBed.configureTestingModule({
    imports: [CounterPanelComponent]
  }).compileComponents();

  const fixture = TestBed.createComponent(
    CounterPanelComponent
  );
  await settleComponent(fixture);

  const button = fixture.nativeElement.querySelector('button');
  button.click();
  await settleComponent(fixture);

  expect(fixture.componentInstance.count()).toBe(1);
  expect(fixture.componentInstance.effectRuns).toEqual([0, 1]);
  expect(
    fixture.nativeElement.querySelector('output')
      .textContent.trim()
  ).toBe('1');
});
~~~

Nếu dùng browser-style testing library, thường nên tận dụng helper event/auto-stabilization do thư viện cung cấp thay vì chồng thêm thủ công nhiều flush không cần thiết. Quan trọng là **biết ai sở hữu việc chờ ổn định**.

### 4.4. Kiểm thử Signal không đổi thì effect không cần rerun

~~~ts
it('set cùng giá trị không tạo lần thực thi mới', async () => {
  await TestBed.configureTestingModule({
    imports: [CounterPanelComponent]
  }).compileComponents();

  const fixture = TestBed.createComponent(
    CounterPanelComponent
  );
  await settleComponent(fixture);

  fixture.componentInstance.count.set(0);
  await settleComponent(fixture);

  expect(fixture.componentInstance.effectRuns).toEqual([0]);
});
~~~

Với Signal có equality mặc định, set cùng giá trị nguyên thủy thường không tạo invalidation mới. Nếu dùng custom `equal` function cho Signal, test phải dựa trên semantics equality mà ứng dụng đã chọn, không mặc định mọi object reference mới đều là update.

### 4.5. Một cảnh báo về test helper

Nếu `settleComponent` bị gọi trong một test `fakeAsync(...)` nhưng bên trong dùng `await fixture.whenStable()`, bạn đã trộn **Promise/native async** với một mô hình virtual async không tương thích trong nhiều setups. Hãy chọn **một chiến lược async chủ đạo cho mỗi test**:

- Async/await + fixture stability cho component effects.
- Hoặc `fakeAsync/tick/flushMicrotasks` nếu test environment có Zone fakeAsync và test thực sự cần virtual clock.
- Hoặc TestBed synchronization API đúng phiên bản khi test root/injection-context effects.

Không dùng toàn bộ công cụ một lần chỉ để “chắc chắn flush hết”.

## 5. Root effect và `TestBed.tick()` trong phiên bản hỗ trợ

Root effect không nhất thiết có component fixture. Trên Angular hỗ trợ public `TestBed.tick()`, có thể dùng nó để yêu cầu TestBed thực hiện vòng đồng bộ cần thiết **thay vì trông chờ Signal write tự chạy callback**.

### 5.1. Kiểm thử một root effect chủ động

~~~ts
import { effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

describe('root effect scheduling', () => {
  it('đọc state mới sau mỗi TestBed synchronization', () => {
    TestBed.configureTestingModule({});

    const count = signal(0);
    const observed: number[] = [];
    const effectRef = TestBed.runInInjectionContext(() =>
      effect(() => observed.push(count()))
    );

    // Chỉ áp dụng cho Angular version có TestBed.tick().
    TestBed.tick();
    expect(observed).toEqual([0]);

    count.set(2);
    // Việc set Signal không tự là assertion boundary.
    TestBed.tick();
    expect(observed).toEqual([0, 2]);

    effectRef.destroy();
  });
});
~~~

Ở đây ta **cố ý tách mỗi mutation khỏi bước đồng bộ Angular**. Nếu phiên bản dự án chưa có `TestBed.tick()`, không copy-paste rồi gọi một API không tồn tại. Hãy dùng public testing/stabilization API phù hợp phiên bản, hoặc kiểm thử thông qua component/injector fixture theo hướng dẫn của bản Angular đã khóa.

### 5.2. Không kỳ vọng effect phải log mọi giá trị trung gian

~~~ts
it('test snapshot sau các writes cùng lượt', () => {
  TestBed.configureTestingModule({});

  const value = signal(0);
  const history: number[] = [];
  const ref = TestBed.runInInjectionContext(() =>
    effect(() => history.push(value()))
  );

  TestBed.tick();
  expect(history).toEqual([0]);

  value.set(1);
  value.set(2);
  value.set(3);
  TestBed.tick();

  expect(value()).toBe(3);
  // Với những writes được gom trước một lần effect
  // synchronization, ta kiểm tra snapshot mới nhất,
  // không khẳng định history phải có đủ 1,2,3.
  expect(history.at(-1)).toBe(3);

  ref.destroy();
});
~~~

Trong test này **không** yêu cầu `history === [0,1,2,3]`. Effect không phải một event log bảo đảm phát mỗi chuyển đổi trung gian.

### 5.3. Kiểm thử chủ yếu trên hành vi, không số microtasks nội bộ

Một test vững thường kiểm tra:

~~~ts
expect(observed.at(-1)).toBe(expectedValue);
expect(auditService.record).toHaveBeenCalledWith(expectedValue);
~~~

Số lần gọi chính xác vẫn có thể quan trọng **nếu nghiệp vụ yêu cầu**. Khi đó cần kiểm soát môi trường, khởi tạo effect, flush một cách nhất quán, rồi ghi số lần baseline trước mutation. Không lạm dụng `toHaveBeenCalledTimes(1)` để kiểm thử một chi tiết scheduler không phải behavior contract.

### 5.4. Tránh tạo effect bên ngoài injection context

~~~ts
// Anti-pattern trong một test:
const ref = effect(() => {
  // ...
});
~~~

Nếu không ở injection context, Angular có thể ném lỗi (thường được nhận diện bằng mã NG0203 trong những phiên bản liên quan). Cách đúng:

~~~ts
const ref = TestBed.runInInjectionContext(() =>
  effect(() => {
    // ...
  })
);
~~~

Hoặc tạo effect trong constructor của component/service đúng injector, hoặc truyền `{injector}` theo public API được phiên bản hỗ trợ.

## 6. Không trộn root effect và component effect một cách tình cờ

### 6.1. Dùng một effect thực sự thuộc component khi muốn kiểm thử lifecycle

~~~ts
import {
  Component,
  Injectable,
  effect,
  inject,
  signal
} from '@angular/core';

@Injectable()
export class AuditSink {
  readonly events: number[] = [];

  record(value: number): void {
    this.events.push(value);
  }
}

@Component({
  selector: 'app-audit-counter',
  standalone: true,
  template: `<output>{{ count() }}</output>`,
  providers: [AuditSink]
})
export class AuditCounterComponent {
  readonly count = signal(0);
  private readonly audit = inject(AuditSink);

  constructor() {
    effect(() => {
      this.audit.record(this.count());
    });
  }
}
~~~

`AuditSink` được provide ở **component injector**, nên có thể đọc service instance qua injector của fixture trong test. Lưu ý import `inject` cùng các APIs của Angular trong file thực tế.

### 6.2. Component effect dừng khi component bị destroy

~~~ts
it('component effect cleanup theo fixture owner', async () => {
  await TestBed.configureTestingModule({
    imports: [AuditCounterComponent]
  }).compileComponents();

  const fixture = TestBed.createComponent(
    AuditCounterComponent
  );
  const audit = fixture.debugElement.injector.get(AuditSink);
  const instance = fixture.componentInstance;

  await settleComponent(fixture);
  expect(audit.events).toEqual([0]);

  instance.count.set(1);
  await settleComponent(fixture);
  expect(audit.events).toEqual([0, 1]);

  fixture.destroy();
  instance.count.set(2);

  // Khi fixture đã destroy, effect không còn là owner
  // cần chạy. Không gọi fixture.detectChanges() nữa.
  expect(audit.events).toEqual([0, 1]);
});
~~~

Để kiểm tra cả việc scheduling cleanup sau destruction, một test đầy đủ có thể đồng bộ TestBed thêm một lượt nếu phiên bản hỗ trợ, hoặc assert cleanup callback đã được gọi ở thời điểm `fixture.destroy()`. Điều quan trọng là **không gọi CD trên fixture đã bị destroy**.

### 6.3. Root-provided service có thể sống lâu hơn fixture

Nếu một service được provide ở root và tạo root effect, hủy một component dùng service **không tự hủy root service**. Test phải xác định owner thực:

~~~text
Component-created effect:
  fixture.destroy() → effect cleanup theo component.

Root service effect:
  fixture.destroy() → service/root injector vẫn có thể sống.
  TestBed teardown / EffectRef.destroy / root injector destroy
  mới quyết định vòng đời effect.
~~~

Đừng viết test “khi rời trang thì API tự ngừng” chỉ dựa trên việc component biến mất nếu một root effect vẫn đang theo dõi state global.

## 7. Kiểm thử cleanup của effect và vòng đời subscription

Callback của `effect()` có thể đăng ký một `onCleanup`. Cleanup được gọi trước lần thực thi tiếp theo của effect hoặc khi effect bị destroy. Điều này rất quan trọng nếu effect tạo một Observable subscription, timer hoặc listener cần giải phóng.

### 7.1. Effect theo dõi một khóa hiện hành

Giả sử mỗi lần chọn một phòng chat, chúng ta theo dõi một stream khác:

~~~ts
import { effect, signal } from '@angular/core';
import { Subject } from 'rxjs';

const selectedRoom = signal<'A' | 'B'>('A');
const streamA = new Subject<string>();
const streamB = new Subject<string>();

const records: string[] = [];
const cleanedUp: string[] = [];

const ref = TestBed.runInInjectionContext(() =>
  effect(onCleanup => {
    const room = selectedRoom();
    const source = room === 'A' ? streamA : streamB;

    const subscription = source.subscribe(message => {
      records.push(room + ':' + message);
    });

    onCleanup(() => {
      cleanedUp.push(room);
      subscription.unsubscribe();
    });
  })
);
~~~

**Lưu ý thiết kế:** đây là ví dụ kiểm thử ownership/cleanup. Nếu mục tiêu chính là chuyển stream khi ID thay đổi, một RxJS pipeline dùng `switchMap` cùng `takeUntilDestroyed` có thể dễ đọc và test hơn việc thủ công subscribe trong effect. Nhưng nếu effect thực sự sở hữu một side effect subscription, test cleanup phải chính xác.

### 7.2. Test cleanup khi dependency đổi

~~~ts
it('unsub stream A trước khi chuyển sang B', () => {
  TestBed.configureTestingModule({});

  const selectedRoom = signal<'A' | 'B'>('A');
  const streamA = new Subject<string>();
  const streamB = new Subject<string>();
  const records: string[] = [];
  const cleanup: string[] = [];

  const ref = TestBed.runInInjectionContext(() =>
    effect(onCleanup => {
      const room = selectedRoom();
      const source = room === 'A' ? streamA : streamB;
      const subscription = source.subscribe(value => {
        records.push(room + ':' + value);
      });
      onCleanup(() => {
        cleanup.push(room);
        subscription.unsubscribe();
      });
    })
  );

  TestBed.tick();
  streamA.next('first');
  expect(records).toEqual(['A:first']);

  selectedRoom.set('B');
  TestBed.tick();
  expect(cleanup).toEqual(['A']);

  // Stream cũ vẫn có thể phát, nhưng không còn subscriber.
  streamA.next('late');
  streamB.next('current');
  expect(records).toEqual(['A:first', 'B:current']);

  ref.destroy();
  expect(cleanup).toEqual(['A', 'B']);
  streamB.next('after-destroy');
  expect(records).toEqual(['A:first', 'B:current']);
});
~~~

**Điều test chứng minh:** source A không còn tác động sau khi selection chuyển B; source B cũng không còn sau destroy. Không chỉ dựa trên số lần callback của effect, mà kiểm tra trực tiếp **subscription cũ không còn gây side effect**.

### 7.3. Cleanup không phải “HTTP đã rollback”

Nếu một effect subscribe `HttpClient.get()` và cleanup unsubscribe, request đọc thường bị cancel phía client. Nhưng nếu đó là một POST/PUT đã gửi, unsubscribe **không** chứng minh backend chưa commit. Với workflows ghi, cần operation ID, server idempotency và trạng thái `unconfirmed` nếu response bị mất.

### 7.4. Cleanup của effect và `DestroyRef` khác vai trò

| Cơ chế | Khi nào chạy? | Dùng cho |
| --- | --- | --- |
| `onCleanup` trong effect | Trước rerun và lúc effect bị destroy | Cleanup của *lần effect execution* trước |
| `DestroyRef.onDestroy` | Khi injection context/owner bị destroy | Cleanup theo lifetime component/service |
| `EffectRef.destroy()` | Khi chủ động destroy effect | Dừng effect và cleanup tương ứng |
| `takeUntilDestroyed` | Khi owner destroy | Cleanup subscription RxJS theo component/injector |

Nếu một effect có thể thay nguồn nhiều lần trong lifetime component, chỉ cleanup lúc component destroy là **chưa đủ**. Source A cần được hủy **trước khi** source B được theo dõi.

## 8. Kiểm thử dependencies động và `untracked()`

Angular theo dõi những Signals thực sự được đọc trong lần chạy effect gần nhất. Khi có nhánh `if`, tập phụ thuộc có thể thay đổi; `untracked()` cho phép đọc mà không đăng ký dependency.

### 8.1. Effect chỉ theo dõi nhánh đang được chọn

~~~ts
import { effect, signal } from '@angular/core';

const usePrimary = signal(true);
const primary = signal('P-1');
const secondary = signal('S-1');
const log: string[] = [];

const ref = TestBed.runInInjectionContext(() =>
  effect(() => {
    log.push(
      usePrimary() ? primary() : secondary()
    );
  })
);
~~~

Test phải có **bước đồng bộ hóa sau mỗi mutation cần quan sát**, thay vì dự đoán scheduler:

~~~ts
it('dynamic dependencies chuyển khi nhánh đổi', () => {
  TestBed.configureTestingModule({});
  const usePrimary = signal(true);
  const primary = signal('P-1');
  const secondary = signal('S-1');
  const log: string[] = [];

  const ref = TestBed.runInInjectionContext(() =>
    effect(() => {
      log.push(usePrimary() ? primary() : secondary());
    })
  );

  TestBed.tick();
  expect(log).toEqual(['P-1']);

  secondary.set('S-2');  // Không phải dependency hiện hành.
  TestBed.tick();
  expect(log).toEqual(['P-1']);

  primary.set('P-2');
  TestBed.tick();
  expect(log).toEqual(['P-1', 'P-2']);

  usePrimary.set(false);
  TestBed.tick();
  expect(log).toEqual(['P-1', 'P-2', 'S-2']);

  primary.set('P-3');   // Không còn là dependency.
  TestBed.tick();
  expect(log).toEqual(['P-1', 'P-2', 'S-2']);

  secondary.set('S-3');
  TestBed.tick();
  expect(log.at(-1)).toBe('S-3');

  ref.destroy();
});
~~~

Test này chứng minh **dependency graph thay đổi theo nhánh đọc**. Nếu test thay `secondary` khi `usePrimary=true` rồi kỳ vọng effect rerun, đó là một kỳ vọng sai về dynamic tracking.

### 8.2. `untracked`: đọc thông tin chẩn đoán nhưng không làm dependency

~~~ts
import { effect, signal, untracked } from '@angular/core';

it('untracked read không làm effect chạy lại', () => {
  TestBed.configureTestingModule({});

  const selectedId = signal('J41');
  const debugMode = signal(false);
  const records: string[] = [];

  const ref = TestBed.runInInjectionContext(() =>
    effect(() => {
      const id = selectedId();
      const debugSnapshot = untracked(debugMode);
      records.push(id + ':' + debugSnapshot);
    })
  );

  TestBed.tick();
  expect(records).toEqual(['J41:false']);

  debugMode.set(true);
  TestBed.tick();
  expect(records).toEqual(['J41:false']);

  selectedId.set('J42');
  TestBed.tick();
  expect(records).toEqual(['J41:false', 'J42:true']);

  ref.destroy();
});
~~~

Ở đây việc đọc debug mode không tạo dependency. Nhưng nếu debugMode ảnh hưởng **đúng/sai của business result**, sử dụng `untracked` có thể tạo dữ liệu stale. Bài test phải đi theo **yêu cầu nghiệp vụ**, không dùng `untracked` chỉ để giảm số lần chạy.

### 8.3. Test “không rerun” cần ranh giới ổn định

Sai:

~~~ts
debugMode.set(true);
expect(records.length).toBe(1); // Có thể chưa flush gì cả.
~~~

Đúng: đồng bộ Angular **trước** khi assert records vẫn chỉ có 1 phần tử. Nếu không, một effect có thể đang pending nhưng test đã vội kết luận “không rerun”.

### 8.4. Khi nào đếm exact calls và khi nào chỉ kiểm trạng thái cuối?

| Mục tiêu | Assertion phù hợp |
| --- | --- |
| Dependency không đổi không gây side effect | Số lần callback/spy không đổi **sau stabilization** |
| Nhánh động cũ không còn được theo dõi | Bật nhánh mới, thay signal nhánh cũ, assert no rerun |
| Mỗi lần effect chạy phải cleanup subscription cũ | Assert unsubscribe/cleanup trước source mới |
| UI hiển thị giá trị mới nhất | Assert ViewModel/DOM cuối |
| Nhiều writes cùng turn | Không giả định effect nhận đủ mọi giá trị trung gian |
| Mỗi sự kiện người dùng phải được xử lý | Kiểm thử event stream/command queue, không ép effect làm log |

## 9. Kiểm thử Signal equality và tác động lên effect

Signal có equality semantics; việc gán object mới không nhất thiết làm effect rerun nếu custom equality coi hai object tương đương.

### 9.1. Equality mặc định và custom equality

~~~ts
const value = signal(1);
value.set(1); // Cùng primitive value.

const profile = signal(
  { id: 'P1', name: 'A' },
  {
    equal: (a, b) =>
      a.id === b.id && a.name === b.name
  }
);

profile.set({ id: 'P1', name: 'A' });
// Custom equal coi hai object tương đương.
~~~

### 9.2. Test equality + effect

~~~ts
it('custom equality tránh rerun cho dữ liệu tương đương', () => {
  TestBed.configureTestingModule({});

  const profile = signal(
    { id: 'P1', name: 'A' },
    {
      equal: (a, b) =>
        a.id === b.id && a.name === b.name
    }
  );
  const names: string[] = [];
  const ref = TestBed.runInInjectionContext(() =>
    effect(() => names.push(profile().name))
  );

  TestBed.tick();
  expect(names).toEqual(['A']);

  profile.set({ id: 'P1', name: 'A' });
  TestBed.tick();
  expect(names).toEqual(['A']);

  profile.set({ id: 'P1', name: 'B' });
  TestBed.tick();
  expect(names).toEqual(['A', 'B']);

  ref.destroy();
});
~~~

Không để custom equality bỏ qua những trường **thực sự quan trọng với business**. Ví dụ nếu effect chịu trách nhiệm audit giá tiền, equality chỉ so `id` mà không so `price` có thể khiến test “ít rerun hơn” nhưng ứng dụng sai.

## 10. Effect đã chạy không có nghĩa tác vụ bất đồng bộ đã xong

Một effect có thể khởi động công việc khác:

~~~ts
effect(() => {
  const id = selectedId();
  void api.load(id).then(result => {
    // Promise resolved sau thời điểm effect callback kết thúc.
    display.set(result);
  });
});
~~~

Ngay cả khi TestBed đã thực thi callback, Promise do `api.load` trả về có thể vẫn pending. Cần phân biệt:

~~~text
Signal updated
    ↓
Effect scheduled
    ↓
Angular executes effect callback
    ↓
Effect starts Promise / HTTP / timer
    ↓
External work completes later
    ↓
Callback updates state
    ↓
Angular synchronizes UI again
~~~

Chỉ “flush effect” ở bước thứ ba **không tự động** tạo response HTTP ở bước thứ năm.

### 10.1. Dùng deferred Promise thay vì sleep

Trong test, tạo một Promise có thể được resolve chủ động:

~~~ts
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}
~~~

Helper này cho phép test quyết định chính xác thời điểm API hoàn tất, thay vì chờ một khoảng thời gian tùy ý:

~~~ts
const result = deferred<string>();
const gateway = {
  load: (_id: string) => result.promise
};

// ... tạo component/effect cần kiểm tra ...
result.resolve('Tên mới');
await result.promise; // Chủ động biết Promise đã settled.
// Sau đó đồng bộ Angular để kiểm tra DOM hoặc effect tiếp theo.
~~~

Nếu một effect callback khởi động Promise được theo dõi như pending task bởi Angular, `fixture.whenStable()` có thể chờ chính Promise ấy. Do đó **đừng await whenStable trước khi bạn resolve deferred**. Điều này cũng áp dụng với mock HTTP chưa `flush()`.

### 10.2. Khi Promise không thể hủy, dùng generation/cancellation guard

Một Promise thường không thể được cancel bằng cách unsubscribe. Nếu selection đổi từ A sang B, kết quả A có thể về sau B. Effect cần loại bỏ callback cũ.

~~~ts
import {
  Component,
  effect,
  inject,
  Injectable,
  signal
} from '@angular/core';

@Injectable()
export class NameGateway {
  load(_id: string): Promise<string> {
    return Promise.reject(
      new Error('Test phải provide mock gateway')
    );
  }
}

@Component({
  standalone: true,
  template: `<output>{{ display() }}</output>`,
  providers: [NameGateway]
})
export class AsyncNameComponent {
  readonly selectedId = signal('A');
  readonly display = signal('Đang tải');
  private readonly gateway = inject(NameGateway);

  constructor() {
    effect(onCleanup => {
      const id = this.selectedId();
      let current = true;

      this.display.set('Đang tải');
      void this.gateway.load(id)
        .then(name => {
          if (current) this.display.set(name);
        })
        .catch(() => {
          if (current) this.display.set('Không tải được');
        });

      onCleanup(() => {
        current = false;
      });
    });
  }
}
~~~

Ví dụ cố ý cho thấy **cleanup guard**, không khuyến khích mọi HTTP call được thực hiện bằng Promise bên trong effect. Với API trả Observable, `switchMap` thường dễ mô hình hóa hủy request cũ, còn Signal/NgRx có thể chỉ dùng để hiển thị kết quả. Nhưng nếu đang kiểm thử legacy effect dùng Promise, test cần kiểm tra A không ghi đè B.

### 10.3. Test kết quả A muộn không được ghi đè B

~~~ts
it('Promise A đến muộn bị bỏ sau khi chọn B', async () => {
  const a = deferred<string>();
  const b = deferred<string>();

  await TestBed.configureTestingModule({
    imports: [AsyncNameComponent]
  })
    .overrideComponent(AsyncNameComponent, {
      set: {
        providers: [{
          provide: NameGateway,
          useValue: {
            load: (id: string) =>
              id === 'A' ? a.promise : b.promise
          }
        }]
      }
    })
    .compileComponents();

  const fixture = TestBed.createComponent(
    AsyncNameComponent
  );

  // Trigger effect nhưng không await khiStable lúc
  // deferred A còn pending.
  fixture.detectChanges();

  fixture.componentInstance.selectedId.set('B');
  fixture.detectChanges(); // Rerun effect, cleanup A.

  b.resolve('Tên B');
  await b.promise;
  // Chờ callback .then của B bằng một microtask rõ ràng;
  // chưa gọi whenStable khi deferred A vẫn pending.
  await Promise.resolve();
  expect(fixture.componentInstance.display()).toBe('Tên B');

  a.resolve('Tên A');
  await a.promise;
  await Promise.resolve();
  await fixture.whenStable();
  fixture.detectChanges();
  expect(fixture.componentInstance.display()).toBe('Tên B');
});
~~~

Nếu effect không cleanup flag khi chọn B, Promise A về muộn có thể thay `display` bằng “Tên A”. Test trực tiếp đo **state cuối khi hai completion bị đảo thứ tự**, không phải đo một delay đoán chừng.

**Chú ý:** một số môi trường Angular test có chính sách stability theo dõi cả các Promise pending được tạo trong application. Nếu `whenStable()` vẫn phải chờ cả deferred A, hãy resolve A **trước khi** await stability rồi assert thứ tự state theo microtasks được kiểm soát; hoặc kiểm tra riêng logic cancellation trong pure unit test và để HTTP/component test dùng dependency mock có completion do test chủ động. Không dùng `setTimeout(100)` để chữa hiện tượng không stable.

## 11. Kiểm thử HTTP effect có subscription cleanup

### 11.1. Ví dụ component sở hữu Observable từ HttpClient

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  Component,
  effect,
  inject,
  Injectable,
  signal
} from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  byId(id: string) {
    return this.http.get<{ name: string }>(
      '/api/products/' + encodeURIComponent(id)
    );
  }
}

@Component({
  standalone: true,
  template: `<output>{{ productName() }}</output>`
})
export class ProductPreviewComponent {
  readonly productId = signal('A');
  readonly productName = signal('Đang tải');
  private readonly api = inject(ProductApi);

  constructor() {
    effect(onCleanup => {
      const id = this.productId();
      this.productName.set('Đang tải');

      const subscription = this.api.byId(id).subscribe({
        next: product => this.productName.set(product.name),
        error: () => this.productName.set('Không tải được')
      });

      onCleanup(() => subscription.unsubscribe());
    });
  }
}
~~~

Component trên minh họa test cleanup khi Signal ID đổi. Ứng dụng thật có thể chọn RxJS `toObservable(productId) → switchMap(api.byId) → toSignal`, hoặc một NgRx Effect, để tránh nested subscribe code khó bảo trì. Tuy nhiên, nếu effect thực sự sở hữu subscription, nó **bắt buộc** cleanup trên rerun/destroy.

### 11.2. Test HTTP: điều khiển response trước khi hỏi ổn định

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

it('đổi ID hủy GET cũ và chỉ hiển thị kết quả mới', async () => {
  await TestBed.configureTestingModule({
    imports: [ProductPreviewComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  }).compileComponents();

  const fixture = TestBed.createComponent(
    ProductPreviewComponent
  );
  const httpMock = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  const requestA = httpMock.expectOne('/api/products/A');
  expect(requestA.request.method).toBe('GET');

  fixture.componentInstance.productId.set('B');
  fixture.detectChanges();
  const requestB = httpMock.expectOne('/api/products/B');
  expect(requestA.cancelled).toBeTrue();

  requestB.flush({ name: 'Sản phẩm B' });
  await fixture.whenStable();
  fixture.detectChanges();

  expect(fixture.componentInstance.productName())
    .toBe('Sản phẩm B');
  expect(
    fixture.nativeElement.querySelector('output')
      .textContent.trim()
  ).toBe('Sản phẩm B');

  httpMock.verify({ ignoreCancelled: true });
});
~~~

**Thứ tự quan trọng:** test không await `fixture.whenStable()` **trước khi** cấp response cho request B. Một mock HTTP pending là một tài nguyên chưa hoàn tất; tùy Angular integration, nó có thể ảnh hưởng stability.

### 11.3. Test lỗi HTTP rồi retry theo một intent mới

~~~ts
it('HTTP error được render, yêu cầu sau vẫn hoạt động', async () => {
  await TestBed.configureTestingModule({
    imports: [ProductPreviewComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  }).compileComponents();

  const fixture = TestBed.createComponent(
    ProductPreviewComponent
  );
  const httpMock = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  httpMock.expectOne('/api/products/A').flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  await fixture.whenStable();
  fixture.detectChanges();
  expect(fixture.componentInstance.productName())
    .toBe('Không tải được');

  fixture.componentInstance.productId.set('B');
  fixture.detectChanges();
  httpMock.expectOne('/api/products/B')
    .flush({ name: 'Sản phẩm B' });
  await fixture.whenStable();
  fixture.detectChanges();
  expect(fixture.componentInstance.productName())
    .toBe('Sản phẩm B');

  httpMock.verify();
});
~~~

Lỗi của inner HTTP phải được xử lý bên trong callback/Observable phù hợp, không làm toàn bộ owner hoặc subscription to Signal “chết” vĩnh viễn ngoài ý định.

### 11.4. HttpTestingController chỉ chứng minh client subscription

`requestA.cancelled === true` chứng minh client đã unsubscribe/cancel GET khi ID đổi. Nó **không chứng minh backend đã dừng hoàn toàn một operation ghi**. Nếu cần kiểm thử POST/PUT/payment, thêm backend idempotency và operation reconciliation tests.

## 12. RxJS interop: hai scheduler không được nhập làm một

Angular Signals + RxJS interop thường đi qua:

~~~ts
import {
  toObservable,
  toSignal
} from '@angular/core/rxjs-interop';
import {
  catchError,
  of,
  switchMap
} from 'rxjs';

// Trong một Angular injection context hợp lệ:
const selectedId = signal('A');
const product$ = toObservable(selectedId).pipe(
  switchMap(id =>
    api.byId(id).pipe(
      catchError(() => of({ name: 'Không tải được' }))
    )
  )
);
const product = toSignal(product$, {
  initialValue: { name: 'Đang tải' }
});
~~~

`toObservable` dùng cơ chế hiệu ứng/ổn định của Angular để xuất giá trị Signal ra RxJS; `switchMap` quyết định subscription HTTP nào còn active; `toSignal` biến emission thành một giá trị đọc đồng bộ. Một test cần điều khiển **cả synchronization của Signals lẫn emission HTTP/Observable**.

### 12.1. Vì sao không chỉ flush RxJS TestScheduler?

Một marble test có thể chứng minh `switchMap` unsubscribe A khi B đến trong **Observable stream đã có**. Nhưng nếu đầu vào là `toObservable(selectedId)` thì phải đảm bảo Angular đã publish Signal changes sang Observable trong môi trường test. Một `TestScheduler.flush()` tự nó không nhất thiết kích hoạt Angular effect/CD.

### 12.2. Vì sao không chỉ TestBed.tick?

Ngược lại, `TestBed.tick()` có thể giúp Angular chạy effect/interop callbacks theo version, nhưng **không tự tạo HTTP response** từ một `HttpTestingController` chưa `flush()`. Để test toàn pipeline, cần cấp response rồi mới ổn định UI.

### 12.3. Tách unit tests theo ownership để ít flaky

| Phần muốn test | Công cụ thường phù hợp |
| --- | --- |
| `switchMap` latest wins với Observable đầu vào | RxJS TestScheduler/marble |
| Signal/computed thuần | Unit test đồng bộ |
| Angular effect đọc Signal | TestBed synchronization theo phiên bản |
| `toObservable/toSignal` integration | Angular TestBed + controlled Observable |
| HTTP request cancellation | HttpTestingController |
| DOM cập nhật sau emission | ComponentFixture stability + change detection |

Không cần một test end-to-end khổng lồ để kiểm tra lại tất cả các operator ở mọi lớp. Một test integration ngắn kết hợp với các test thuần thường dễ chẩn đoán hơn.

## 13. `fakeAsync`, `tick(ms)` và timers: chỉ dùng khi môi trường phù hợp

Nếu code thật có `setTimeout`, debounce hoặc delay có ý nghĩa nghiệp vụ, virtual clock là công cụ hữu ích. Nhưng **kiểm soát timer không đồng nghĩa tự kiểm soát Angular effect scheduling**. Đây là nguyên nhân nhiều test pass khi chạy riêng nhưng fail khi chạy cả suite.

### 13.1. Một effect dùng timer và cleanup

~~~ts
import {
  Component,
  effect,
  signal
} from '@angular/core';

@Component({
  standalone: true,
  template: `<output>{{ status() }}</output>`
})
export class DelayedStatusComponent {
  readonly delayMs = signal(100);
  readonly status = signal('pending');

  constructor() {
    effect(onCleanup => {
      const delay = this.delayMs();
      this.status.set('pending');

      const handle = setTimeout(() => {
        this.status.set('ready:' + delay);
      }, delay);

      onCleanup(() => clearTimeout(handle));
    });
  }
}
~~~

Lưu ý: effect này có side effect timer nên cleanup nó khi dependency `delayMs` đổi là cần thiết. Nếu chỉ muốn tạo một giá trị dẫn xuất từ `delayMs` thì `computed` đơn giản và dễ test hơn.

### 13.2. Test timer trong Zone-based fakeAsync

~~~ts
import {
  TestBed,
  fakeAsync,
  tick
} from '@angular/core/testing';

it('timer hoàn tất sau đúng độ trễ', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [DelayedStatusComponent]
  });

  const fixture = TestBed.createComponent(
    DelayedStatusComponent
  );
  fixture.detectChanges();

  expect(fixture.componentInstance.status())
    .toBe('pending');

  tick(99);
  fixture.detectChanges();
  expect(fixture.componentInstance.status())
    .toBe('pending');

  tick(1);
  fixture.detectChanges();
  expect(fixture.componentInstance.status())
    .toBe('ready:100');

  fixture.destroy();
}));
~~~

Đoạn test này dành cho **Zone-based test environment hỗ trợ `fakeAsync`**. Không áp dụng máy móc nếu ứng dụng đang dùng zoneless testing integration mà `fakeAsync` không được hỗ trợ theo cùng cơ chế.

### 13.3. Test cleanup timer cũ trước khi schedule timer mới

~~~ts
it('đổi delay hủy timer cũ trước khi chạy timer mới',
  fakeAsync(() => {
    TestBed.configureTestingModule({
      imports: [DelayedStatusComponent]
    });

    const fixture = TestBed.createComponent(
      DelayedStatusComponent
    );
    fixture.detectChanges();
    tick(50);

    fixture.componentInstance.delayMs.set(200);
    fixture.detectChanges(); // Effect cleanup timer 100.

    tick(50); // Chạm mốc timer cũ; không được ready:100.
    fixture.detectChanges();
    expect(fixture.componentInstance.status())
      .toBe('pending');

    tick(150); // Tổng 200 ms kể từ khi set delay mới.
    fixture.detectChanges();
    expect(fixture.componentInstance.status())
      .toBe('ready:200');

    fixture.destroy();
  })
);
~~~

Nếu không gọi cleanup trước rerun, timer cũ có thể chuyển UI thành `ready:100` trong khi người dùng đã chọn delay 200. Test phải kiểm tra cả **không có kết quả cũ** và **có kết quả mới**.

### 13.4. Không nhầm `TestBed.tick()` với `tick(200)`

~~~text
TestBed.tick():
  "Hãy đồng bộ công việc Angular Testing đang cần xử lý."

tick(200) trong fakeAsync:
  "Hãy tiến 200 ms của virtual clock do Zone fakeAsync quản lý."
~~~

Trong một test timer có cả effect lẫn setTimeout, có thể cần đưa effect vào trạng thái đã chạy (fixture.detectChanges/TestBed synchronization) **trước khi** bắt đầu tiến virtual clock. Nếu không, bạn có thể tick 200 ms khi timer **chưa từng được tạo**, rồi test fail không phải vì business code sai mà do thiết lập test sai.

### 13.5. `flushMicrotasks()` không thay `flush()` và không thay fixture

Trong Zone fakeAsync:

- `flushMicrotasks()` xử lý microtasks đã queue.
- `tick(ms)` tiến virtual time và xử lý các tasks tương ứng theo cơ chế fakeAsync.
- `flush()` có thể drain các macrotasks cho tới khi queue rỗng hoặc chạm giới hạn.

Một interval vô hạn có thể khiến `flush()` không kết thúc theo mong muốn; phải cleanup/discard phù hợp. Không dùng `flushMicrotasks()` như lời gọi thần kỳ để ép mọi loại effect của mọi Angular version chạy, vì component effects còn liên quan change-detection synchronization.

### 13.6. Khi nào **không** dùng fake clock?

Nếu chỉ muốn kiểm tra “sau khi count Signal đổi, AuditSink ghi giá trị mới”, hãy dùng Angular synchronization. Fake timer là chi phí cấu hình thừa.

Nếu muốn kiểm tra “search debounce sau 250 ms”, có thể test RxJS `debounceTime` bằng TestScheduler hoặc Zone `fakeAsync/tick` ở integration boundary, nhưng phải phân biệt **debounce scheduler** với **effect scheduler**. Không cố kiểm thử hai vấn đề bằng một chuỗi `tick(0); flushMicrotasks(); detectChanges(); tick(0)` không giải thích được.

## 14. Jest, Vitest và zoneless: giữ scheduler thực khi không cần fake time

### 14.1. Vì sao fake timers toàn cục gây deadlock cho stability?

Tùy Angular version và môi trường, framework có thể dùng microtasks, timers, requestAnimationFrame hoặc một cơ chế đồng bộ hóa khác để đưa component tới trạng thái ổn định.

Nếu runner đã **mock toàn bộ timers từ setup**, Angular có thể chờ một callback đã bị fake clock giữ lại. Đồng thời test lại:

~~~ts
await fixture.whenStable();
~~~

Kết quả là Promise không resolve hoặc test timeout. Tăng `timeout=30_000` không giải quyết việc scheduler callback chưa được tiến.

### 14.2. Jest: không bật fake timers nếu không kiểm thử thời gian

~~~ts
// Ví dụ dành riêng cho dự án dùng Jest.
describe('Angular effect without fake time', () => {
  beforeEach(() => {
    jest.useRealTimers();
  });

  it('đọc kết quả sau ổn định', async () => {
    // TestBed.configureTestingModule(...)
    // fixture.detectChanges()
    // await fixture.whenStable()
    // expect(...)
  });
});
~~~

Trong dự án dùng Jest, cần kiểm tra setup/preset Angular tương thích và trạng thái fake timers từ tests khác. Không gọi `jest.advanceTimersByTime(...)` rồi mặc nhiên coi nó đã chạy mọi Angular effects.

### 14.3. Vitest: nguyên tắc tương tự

~~~ts
// Ví dụ dành riêng cho dự án dùng Vitest.
describe('Angular effect with real timers', () => {
  beforeEach(() => {
    vi.useRealTimers();
  });

  it('kiểm tra state sau Angular stabilization', async () => {
    // TestBed setup
    // fixture.detectChanges()
    // await fixture.whenStable()
  });
});
~~~

Một bộ test Vitest có thể sử dụng zoneless integration hoặc cấu hình khác. Không kết luận “Vitest không cần TestBed” hoặc “Vitest luôn có microtask flush chuẩn” chỉ vì runner hỗ trợ async/await.

### 14.4. Khi thật sự phải dùng Jest/Vitest fake timers

Hãy xác định:

1. Timer nào thuộc **business logic** cần tiến N ms?
2. Timer/microtask/RAF nào được **Angular test scheduler** sử dụng trong phiên bản này?
3. Runner fake timers có mock `queueMicrotask`, `requestAnimationFrame` hoặc `setTimeout` không?
4. Angular test harness có helper hoặc integration riêng được hỗ trợ để chờ stability không?
5. Test có outstanding Promise/HTTP hay subscription vô hạn không?

Nếu không chắc, **đừng đồng thời mock scheduler của Angular và chờ nó tự chạy**. Ưu tiên dùng các nguồn có thể điều khiển như Subject/deferred Promise/HttpTestingController; chỉ fake time ở unit test của logic timer độc lập.

### 14.5. Zoneless không đồng nghĩa không có bất đồng bộ

Không dùng Zone.js vẫn có:

~~~text
Signal writes → Angular schedules synchronization
Promise continuations → JavaScript microtasks
Timers / RAF → host scheduler
HttpClient → network/test backend
RxJS → own schedulers or synchronous emissions
~~~

Zoneless không biến effect thành hàm gọi đồng bộ ngay khi `set()`. Nó chỉ thay cách Angular biết và điều phối work cần đồng bộ. Test vẫn phải gọi public stabilization APIs phù hợp phiên bản và cấu hình đang dùng.

### 14.6. Kiểm tra bản cài thay vì nhớ một phiên bản tưởng tượng

Trong bài này **không** giả định chính xác Angular major version của repo. Để áp dụng:

- Đọc phiên bản `@angular/core`, `@angular/core/testing` trong lockfile/dependency của dự án khi triển khai thực tế.
- Xác nhận `TestBed.tick()` có mặt trong public type declarations của bản đó.
- Nếu code cũ gọi `TestBed.flushEffects()`, xác minh tình trạng deprecated/removed và migration guide tương ứng.
- Xác nhận test setup có Zone fakeAsync hay zoneless integration, và fake timers có bật mặc định không.
- Chạy một **smoke test hiệu ứng ban đầu + rerun + cleanup** trên chính cấu hình runner trước khi refactor cả test suite.

Các bước trên là **quy trình lựa chọn API**, không phải chỉ thị worker này được phép đọc thêm file dự án. Nội dung bài tự chứa và độc lập với phiên bản cụ thể đang cài.

## 15. Kiểm thử lỗi, lặp effect và tính thuần của state

### 15.1. Effect không phải nơi tạo source of truth mới

Một lỗi kiến trúc phổ biến:

~~~ts
const price = signal(100);
const quantity = signal(2);
const total = signal(0);

// Anti-pattern: copy derived value bằng effect.
effect(() => {
  total.set(price() * quantity());
});
~~~

`total` là **giá trị dẫn xuất** nên tốt hơn viết:

~~~ts
const total = computed(() =>
  price() * quantity()
);
~~~

Khi dùng computed, kiểm thử đơn giản và đồng bộ:

~~~ts
it('total luôn phản ánh price và quantity', () => {
  const price = signal(100);
  const quantity = signal(2);
  const total = computed(() => price() * quantity());

  expect(total()).toBe(200);
  price.set(150);
  expect(total()).toBe(300);
  quantity.set(3);
  expect(total()).toBe(450);
});
~~~

Không cần TestBed hay effect flush. Việc viết computed thay một effect setter giúp bỏ cả một lớp race và test flaky.

### 15.2. Effect có thể vô tình tạo vòng lặp

~~~ts
const count = signal(0);

effect(() => {
  // Anti-pattern: effect phụ thuộc count và viết count.
  count.set(count() + 1);
});
~~~

Code này có thể dẫn đến vòng lặp cập nhật hoặc lỗi không ổn định, tùy framework scheduler/equality và các guard. Không giải quyết bằng cách test `flush()` nhiều lần: phải sửa ownership và kiến trúc. Nếu cần xử lý command “Increment Requested”, nên có method/event handler duy nhất thay đổi count; nếu cần dữ liệu dẫn xuất, dùng computed.

### 15.3. Kiểm thử lỗi trong effect không nên gọi `expect(set).toThrow`

Sai về mặt thời gian:

~~~ts
expect(() => count.set(1)).toThrow();
~~~

Một lỗi xảy ra trong effect callback thường xuất hiện **khi Angular thực thi effect**, không nhất thiết ở dòng write Signal. Ngoài ra, Angular có thể chuyển lỗi qua cơ chế ErrorHandler/testing infrastructure tùy context và version.

Chiến lược đúng:

1. Tạo effect trong injection context được kiểm soát.
2. Cập nhật Signal gây lỗi.
3. Đưa TestBed/fixture tới ranh giới synchronization phù hợp.
4. Kiểm tra thông báo lỗi được test harness ném ra hoặc `ErrorHandler` nhận, **theo contract của phiên bản**.
5. Không dùng spy trên `console.error` như bằng chứng duy nhất, vì Angular/runner có thể xử lý logging khác nhau.

Trong unit test của pure validation function, có thể assert `toThrow` trực tiếp. Trong effect test, phải phân biệt **nguyên nhân đồng bộ** và **thời điểm callback thực thi**.

### 15.4. Test một effect không được phá TestBed của test khác

Khi một test tạo root effect, timer và Subject:

~~~ts
const ref = TestBed.runInInjectionContext(() =>
  effect(() => {
    // Subscribe or side effect.
  })
);
~~~

Nên bảo đảm:

- `ref.destroy()` nếu test quản lý effect chủ động.
- `fixture.destroy()` hoặc TestBed teardown cho component.
- Hủy outstanding Subjects/subscriptions và mocked HTTP.
- Dùng `httpMock.verify()` khi có HttpTestingController.
- Khôi phục fake timers/real timers theo runner.
- Không để singleton spy, Signal, TestBed injector hoặc global mock leak giữa tests.

Một test pass khi chạy riêng nhưng fail khi chạy sau test khác thường là dấu hiệu **shared mutable state hoặc fake timer/config teardown rò rỉ**, không nhất thiết lỗi Signal.

## 16. Quy trình chẩn đoán test effect không ổn định

### 16.1. Triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Khả năng cần kiểm tra | Hành động |
| --- | --- | --- |
| Array observed rỗng ngay sau tạo effect | Callback chưa được Angular chạy | Dùng đúng TestBed synchronization; đừng assert trước |
| Ngay sau `set()` spy chưa có call mới | Effect chưa chạy lại | Chờ stabilization |
| Test luôn thiếu initial call | Baseline chưa được flush | Chờ lần đầu trước mutation |
| Test có thêm unexpected calls | Component rerender/scheduler khác, multiple effect owners | Xác định owner, test semantics thay vì timing incidental |
| `NG0203` / inject context error | Effect tạo ngoài injection context | Constructor hoặc `runInInjectionContext` |
| `whenStable()` treo | Outstanding Promise/HTTP/timer hoặc fake scheduler paused | Flush/resolve có kiểm soát, kiểm tra fake timers |
| Test chỉ fail ở Jest/Vitest | Global fake timers/setup integration | Dùng real timers khi không cần fake time |
| `fakeAsync` báo thiếu Zone | Test đang zoneless/thiếu Zone testing integration | Dùng async fixture hoặc setup phù hợp |
| `tick(0)` không chạy effect | Nhầm virtual clock với Angular synchronization | Dùng TestBed.tick/fixture theo version |
| HTTP test không nhận GET | Effect chưa được khởi tạo/flush hoặc API mocked sai | Trigger CD, kiểm tra providers và HTTP matcher |
| GET cũ vẫn cập nhật UI sau đổi ID | Thiếu cleanup hoặc request correlation | Test canceled request + stale response guard |
| Cleanup không xảy ra khi destroy fixture | Effect thực ra thuộc root injector | Xác định injector, EffectRef ownership |
| Test loop/hang sau `flush()` | Interval vô hạn, feedback effect writes | Cleanup timer, sửa kiến trúc |
| Works alone, fails in suite | TestBed/fake timers/global mocks rò rỉ | Teardown, restore real timers |
| DOM chưa đổi dù Signal đúng | Chưa CD/render | `fixture.detectChanges()` + stability |
| Runner báo timeout ngẫu nhiên | Sleep/race với scheduler và CI speed | Controlled Promise/Subject/HTTP; bỏ time-based guesses |

### 16.2. Không dùng “sleep để chữa flaky”

~~~ts
// Anti-pattern:
count.set(1);
await new Promise(resolve =>
  setTimeout(resolve, 100)
);
expect(spy).toHaveBeenCalled();
~~~

Vấn đề: test phụ thuộc thời gian máy và scheduling, dễ fail dưới CI hoặc suite lớn. Nó cũng không nói **đang chờ cái gì**.

Thay bằng ranh giới có ý nghĩa:

~~~ts
count.set(1);
TestBed.tick(); // Khi version có API và context phù hợp.
expect(spy).toHaveBeenCalledWith(1);
~~~

Hoặc:

~~~ts
fixture.componentInstance.count.set(1);
await settleComponent(fixture);
expect(fixture.componentInstance.effectRuns.at(-1)).toBe(1);
~~~

Nếu công việc cần HTTP response, chính test cung cấp response bằng `HttpTestingController.flush()` rồi mới chờ Angular.

### 16.3. Hai kiểm tra giúp khoanh vùng lỗi nhanh

1. **Effect có thực sự được đăng ký?** Kiểm tra component/service constructor/injection context, provider scope, TestBed fixture initialized, không tạo class bằng `new` khi nó phụ thuộc Angular DI.
2. **Điểm chờ đang phục vụ scheduler nào?** Angular TestBed, component CD, Zone virtual clock, Jest/Vitest fake clock, Promise microtask, HTTP Observable hay RxJS TestScheduler?

Nếu biết rõ hai câu trả lời, hầu hết tình huống “Signal đã set nhưng effect không chạy” đều có thể phân tích mà không cần loop `flush()`.

## 17. Chọn kỹ thuật kiểm thử theo chiều ranh giới

### 17.1. Ma trận quyết định

| Đối tượng đang test | Setup | Điểm đồng bộ/điều khiển | Assertion |
| --- | --- | --- | --- |
| Signal writable | Không TestBed | Không cần | `signal()` |
| Computed thuần | Không TestBed | Đọc computed | Giá trị dẫn xuất |
| Component effect | `TestBed.createComponent` | `detectChanges`, `whenStable` theo runner | Spy/DOM/cleanup |
| Root effect | `runInInjectionContext` | `TestBed.tick()` nếu version hỗ trợ | Side effect sau synchronization |
| Legacy Angular root effect | Public API của bản đã khóa | API tương ứng, có thể gặp `flushEffects` lịch sử | Side effect |
| Timer effect Zone-based | `fakeAsync` + fixture | `tick(ms)` và CD | Trạng thái trước/sau mốc |
| Jest/Vitest real timers | Runner + Angular integration | Angular fixture/TestBed stability | Side effect/DOM |
| Jest/Vitest fake timers | Chỉ khi thật cần | Fake clock **và** Angular scheduling theo setup | Timer-specific behavior |
| Promise API | Deferred Promise | Chủ động resolve/reject | Stale result guard |
| HttpClient effect | HttpTestingController | `expectOne/flush` rồi Angular stability | Request/cancel/UI |
| RxJS switchMap | RxJS TestScheduler | Marble frames/subscriptions | Emission order/cancel |
| `toSignal/toObservable` integration | TestBed + controlled stream | Angular sync + stream emissions | Giá trị cuối/DOM |
| Component destroy | Fixture + injector ownership | `fixture.destroy()` | Cleanup/no further effects |
| Root destroy | EffectRef/root injector | `effectRef.destroy()` | Cleanup/no further effects |

### 17.2. Sơ đồ chọn phương pháp

~~~mermaid
flowchart TD
  A["Cần test điều gì?"] --> B{"Chỉ Signal/computed?"}
  B -->|"Có"| C["Unit đồng bộ, không TestBed"]
  B -->|"Không"| D{"Có effect của Angular?"}
  D -->|"Không"| E["Test Observable/HTTP/timer ở owner tương ứng"]
  D -->|"Có"| F{"Effect thuộc component?"}
  F -->|"Có"| G["Fixture + detectChanges/whenStable"]
  F -->|"Không"| H["Injector/TestBed synchronization theo version"]
  G --> I{"Có công việc bên ngoài effect?"}
  H --> I
  I -->|"HTTP"| J["HttpTestingController.flush + stabilize"]
  I -->|"Promise"| K["Deferred resolve/reject + stabilize"]
  I -->|"Timer"| L["Zone fakeAsync hoặc runner clock phù hợp"]
  I -->|"Không"| M["Assert side effect sau Angular synchronization"]
  J --> N["Assert cleanup/negative cases"]
  K --> N
  L --> N
  M --> N
~~~

Sơ đồ nhấn mạnh: **đầu tiên chọn owner của effect**, sau đó mới chọn cách điều khiển các nguồn async được effect tạo ra. Không dùng nhãn “Jest” hoặc “Vitest” để quyết định toàn bộ chiến lược.

### 17.3. Một smoke test nên có sau khi nâng Angular major version

Trước khi nâng hàng trăm test:

1. Một component effect đọc Signal và ghi spy, kiểm tra initial + rerun bằng fixture stabilization.
2. Một root effect từ `runInInjectionContext`, kiểm tra API TestBed synchronization.
3. Một test timer có `fakeAsync/tick` **nếu** dự án dùng Zone.
4. Một test `whenStable()` với real timers trong Jest/Vitest setup, không bị global fake timers giữ lại.
5. Một test cleanup khi component/root effect bị destroy.
6. Một test HTTP pending, được chủ động `flush()` rồi mới chờ stable.

Nếu những smoke tests trên fail, cần sửa integration của test environment hoặc migration API trước khi đổi assertions theo cảm tính.

### 17.4. Đừng cố chốt phiên bản từ tên method

Codebase có thể chứa `flushEffects` vì đoạn test cũ được copy từ thời điểm framework khác. Cũng có thể test runner đổi sang Vitest nhưng package Angular vẫn ở major khác. Tính ổn định phụ thuộc **bộ phiên bản và cấu hình đang chạy**, không phụ thuộc một từ khóa trong file test.

## 18. Năm timelines để đọc đúng thời điểm assertion

### 18.1. Timeline A — Root effect được tạo rồi Signal set ngay

~~~text
t0: count=0
t1: Tạo root effect (scheduled)
t2: count.set(1)
t3: count.set(2)
t4: TestBed synchronization
t5: Effect đọc count hiện hành = 2
~~~

Một số phiên bản/test harness có thể đã chạy callback ban đầu ở một thời điểm khác, nếu test chủ động đồng bộ giữa các bước. Không suy từ timeline này rằng mọi effect chỉ chạy một lần trong mọi Angular version; điều chính xác là **test chỉ nên assert sau một ranh giới đồng bộ rõ**. Nếu cần assert initial 0, phải chờ callback đầu tiên **trước khi** set 1.

### 18.2. Timeline B — Component effect và template

~~~text
t0: fixture tạo component; Signal count=0.
t1: fixture.detectChanges()
t2: Effect ghi AuditSink(0), template render output=0.
t3: button.click() → count=1.
t4: fixture synchronization/whenStable
t5: Effect ghi AuditSink(1), template render output=1.
~~~

Một test chỉ `expect(count()).toBe(1)` sau t3 chứng minh Signal method đúng nhưng **không chứng minh effect và DOM đã được cập nhật**. Nếu đang test effect, cần assertion về AuditSink và ranh giới stabilization.

### 18.3. Timeline C — Promise B xong trước A

~~~text
t0: selectedId=A → effect gọi load(A).
t1: selectedId=B → cleanup A; effect gọi load(B).
t2: Promise B resolve "Tên B".
t3: display="Tên B".
t4: Promise A resolve "Tên A" muộn.
t5: callback A có guard current=false → bỏ.
Final: display vẫn "Tên B".
~~~

Test cần chủ động điều khiển thứ tự hoàn thành. Nếu dùng mock `Promise.resolve(...)` cho cả A/B, hai Promise có thể hoàn tất quá nhanh để mô phỏng race. Dùng deferred Promises hoặc HttpTestingController để giữ A pending trong lúc B đã được nhận.

### 18.4. Timeline D — Effect timer bị thay trước deadline

~~~text
t=0:   delayMs=100 → effect schedule timer T1(100ms).
t=50:  delayMs.set(200) → cleanup T1, schedule T2(200ms).
t=100: T1 không được chạy; status vẫn pending.
t=250: T2 chạy → status=ready:200.
~~~

Test `fakeAsync/tick` phải tính **thời gian bắt đầu timer mới**. Nếu tick 200 ms tính từ t0 và đòi ready:200, đó là sai dữ kiện: T2 hoàn tất ở t250, không phải t200.

### 18.5. Timeline E — HTTP mock và fixture stability

~~~text
fixture.detectChanges → effect tạo GET /api/products/A
HttpTestingController.expectOne(A) → request đang pending
selected ID đổi B → effect cleanup GET A
requestA.cancelled = true
HttpTestingController.expectOne(B)
requestB.flush({name:"B"})
fixture.whenStable + detectChanges
DOM hiển thị "B"
~~~

Nếu gọi `await fixture.whenStable()` khi GET B còn đang chờ response và Angular test environment đang theo dõi request đó, test có thể treo. Hãy **flush request trước**, rồi chờ stabilization.

## 19. Anti-pattern khi test Angular effect

| Anti-pattern | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Assert spy ngay sau `signal.set()` | Effect chưa chắc chạy | Angular synchronization trước assertion |
| Tạo effect ngoài injection context | Angular DI error | Constructor hoặc `runInInjectionContext` |
| Giả định effect chạy đồng bộ lần đầu | Flaky initial assertions | Chủ động chạy/stabilize initial pass |
| Giả định effect ghi đủ mọi intermediate values | Test phụ thuộc batching/scheduling | Kiểm tra state cuối hoặc event stream riêng |
| Dùng `setTimeout(100)` cho mọi test | Flaky theo CI/runner | Deterministic TestBed/fixture/HTTP/Promise |
| Nhầm `TestBed.tick()` với `tick(ms)` | Không advance timer hoặc không flush Angular | Hiểu public API và vùng áp dụng |
| Dùng `flushMicrotasks()` để chữa mọi effect | Component CD/root sync khác nhau | Đúng ranh giới scheduling |
| Copy `TestBed.flushEffects()` bất kể Angular major | API có thể deprecated/removed/khác semantics | Xác minh bản cài, migrate có test |
| Chạy `fakeAsync` trên test setup zoneless không tương thích | Lỗi Zone, deadlock | Async fixture hoặc integration tương thích |
| Jest/Vitest mock timers toàn cục | Angular scheduler có thể bị khóa | Real timers mặc định nếu không cần fake time |
| Dùng `whenStable()` trước khi flush mock HTTP | Promise có thể không resolve | Controlled HTTP response trước stabilization |
| Dùng `whenStable()` với deferred Promise chưa resolve | Pending task không hoàn tất | Chủ động resolve/reject và theo dõi |
| Chỉ TestScheduler.flush cho `toObservable(signal)` | Angular chưa publish signal change | Kết hợp Angular sync và RxJS test |
| Chỉ TestBed.tick cho HTTP Observable | HTTP chưa có response | HttpTestingController.flush |
| Test `effectRuns=[0,1,2]` sau ba set liền | Phụ thuộc intermediate scheduling | Đặt stabilization giữa writes hoặc test latest snapshot |
| Assert không rerun ngay sau `set()` | False positive nếu callback đang pending | Flush/stabilize rồi assert |
| `fixture.destroy()` nhưng effect sống tiếp ở root | Test hiểu sai owner | Xác định injector lifetime |
| Không test `onCleanup` khi dependency đổi | Old subscription tiếp tục nhận event | Assert unsubscribe/cancel |
| Timer cũ không được clear khi rerun | UI bị response stale | Test virtual time + cleanup |
| Kích hoạt API từ effect mà không guard Promise muộn | A có thể ghi đè B | Generation/current guard hoặc switchMap |
| NgRx/HTTP side effect được test bằng spy DOM בלבד | Không chứng minh request count/cancel | HttpTestingController/observable tests |
| Dùng effect copy computed vào writable Signal | Hai nguồn state, race | Dùng `computed` |
| Effect vừa đọc vừa ghi cùng Signal không kiểm soát | Vòng lặp/hang | Event method hoặc architecture owner |
| Đếm calls mà không flush initial run | Off-by-one | Tạo baseline sau stabilization |
| Không teardown TestBed/restore timers | Tests ảnh hưởng lẫn nhau | Cleanup EffectRef, fixture, HTTP, runner timers |
| Dùng console.error spy làm assert lỗi duy nhất | Angular ErrorHandler khác nhau theo version | TestHarness/ErrorHandler theo setup |
| Chỉ chạy riêng test, bỏ test suite | Không phát hiện leak/runner integration | Chạy cả suite và CI matrix |
| Dùng `Date.now()` để quyết định effect “đã ổn định” | Clock không chứng minh scheduler | Public stabilization API |

### 19.1. Review một test effect theo thứ tự

~~~text
1. Effect được tạo ở đâu?
   Component injector hay root/environment injector?
2. Test đang dùng Angular version nào?
   Public TestBed sync APIs nào đang có?
3. Runner/Zone mode là gì?
   Fake timers có được bật từ setup không?
4. Effect có phụ thuộc Signal nào?
   Có nhánh động/custom equality/untracked không?
5. Test đã chạy initial effect chưa?
6. Mutation đã được Angular đồng bộ chưa?
7. Có HTTP/Promise/timer/Observable phát sinh không?
   Ai điều khiển completion?
8. Cleanup có được test khi rerun/destroy không?
9. Assertions đo business behavior hay internal timing?
10. Teardown có trả runner về trạng thái sạch không?
~~~

### 19.2. Ba việc không nên làm để “test xanh nhanh”

**Không** bỏ assertion effect để chỉ kiểm tra Signal nếu yêu cầu thực sự là audit/HTTP/UI side effect. **Không** tăng timeout vì scheduler đã bị fake clock giữ lại. **Không** thêm nhiều flush calls ngẫu nhiên mà không biết work nào còn pending. Những cách này làm lỗi bị che chứ không cải thiện chất lượng test.

## 20. Bài tập thực hành

Mỗi bài dưới đây **độc lập**, không kế thừa Signal, fixture hay timer từ bài trước. Các trường hợp yêu cầu `TestBed.tick()` giả định Angular đã cài **có public API ấy**; nếu không, người học phải mô tả API tương đương được hỗ trợ trong phiên bản đã khóa thay vì gọi một method không tồn tại.

### 20.1. Bài A — Signal và effect có cùng thời gian cập nhật?

Cho:

~~~ts
const count = signal(0);
const observed: number[] = [];
const ref = TestBed.runInInjectionContext(() =>
  effect(() => observed.push(count()))
);
count.set(1);
~~~

**Yêu cầu:**

1. Ngay sau `count.set(1)`, `count()` là bao nhiêu?
2. Có thể khẳng định `observed === [0,1]` không?
3. Nếu muốn khẳng định initial run ghi 0, test cần đặt synchronization ở đâu?
4. Nếu test chỉ kiểm tra tính toán `count()*2`, API Angular nào đơn giản hơn effect?
5. Vì sao `sleep(100)` không phải lời giải đúng?

### 20.2. Bài B — Root effect và component effect

Hai effect:

~~~ts
// E1: tạo bên trong constructor component.
effect(() => audit.record(component.count()));

// E2: tạo trong TestBed environment injector.
const ref = TestBed.runInInjectionContext(() =>
  effect(() => audit.record(rootCount()))
);
~~~

**Yêu cầu:** phân biệt owner lifecycle, cách test lần chạy đầu/rerun, cách cleanup. Có được gọi `fixture.detectChanges()` để chắc chắn E2 đã chạy trong mọi Angular version không?

### 20.3. Bài C — Phụ thuộc động

~~~ts
const primaryMode = signal(true);
const primary = signal('A1');
const secondary = signal('B1');
effect(() => log.push(
  primaryMode() ? primary() : secondary()
));
~~~

Sau initial stabilization, thay `secondary` thành B2, rồi `primary` thành A2, rồi đặt `primaryMode=false`, rồi thay primary thành A3, sau mỗi mutation đều synchronization. **Yêu cầu:** tính log sau từng bước; giải thích tại sao việc thay secondary ở bước đầu không rerun.

### 20.4. Bài D — `untracked` và false-positive test

~~~ts
const id = signal('J41');
const debug = signal(false);
effect(() => {
  records.push(id() + ':' + untracked(debug));
});
~~~

**Yêu cầu:** sau initial stabilization có records gì? Thay `debug=true` rồi assert ngay thấy records không đổi có đủ để chứng minh untracked chưa? Cần làm gì trước assertion? Sau khi đổi ID sang J42 và stabilization, record mới là gì?

### 20.5. Bài E — Cleanup subscription

Một effect theo dõi stream A khi `selectedRoom='A'`, stream B khi `selectedRoom='B'`, đăng ký `onCleanup(() => sub.unsubscribe())`.

~~~text
Initial: selectedRoom=A.
Effect chạy, bắt đầu subscription A.
Stream A phát "a1".
selectedRoom=B, Angular synchronization.
Stream A phát "a2".
Stream B phát "b1".
EffectRef.destroy().
Stream B phát "b2".
~~~

**Yêu cầu:** các record nào được phép xuất hiện? Cleanup chạy khi nào? Nếu subscription là HTTP PUT, unsubscribe có chứng minh server rollback không?

### 20.6. Bài F — Zone fakeAsync timer

Một component effect schedule `setTimeout` với delay 100 ms. Sau 50 ms, Signal đổi delay thành 200 ms; effect cleanup timer cũ và tạo timer mới.

**Yêu cầu:** tại t=100 trạng thái là gì; tại t=200 và t=250 trạng thái là gì; `tick(200)` từ t0 có tương đương `TestBed.tick()` không? Nên dùng chiến lược nào nếu runner/test environment là zoneless và không hỗ trợ Zone fakeAsync?

### 20.7. Bài G — HTTP GET A/B

Component effect mở GET A. Người dùng chọn B trước response A; effect cleanup unsubscribe A và mở GET B. B được `flush({name:'B'})` trước.

**Yêu cầu:** viết thứ tự test với `fixture.detectChanges()`, `httpMock.expectOne`, `request.cancelled`, `flush()`, `whenStable()` và DOM assertion. Giải thích tại sao không gọi `whenStable()` lúc mock request còn pending nếu test environment theo dõi request đó.

### 20.8. Bài H — Deferred Promise và stale result

Effect gọi `load(A): Promise<string>`, rồi khi selection đổi sang B thì gọi `load(B)`. B resolve trước A.

**Yêu cầu:** cách test không dùng sleep; tại sao Promise A cần guard `current`/generation; nếu runner báo `whenStable()` treo trong lúc A pending, phải thay đổi thứ tự test thế nào?

### 20.9. Bài I — Runner, Zone và version

Xét bốn trường hợp **độc lập**:

| Case | Setup |
| --- | --- |
| I1 | Angular version có `TestBed.tick()`, root effect, không có timer |
| I2 | Component effect, async/await TestBed fixture, real timers |
| I3 | Zone-based test, component effect có debounce 250 ms |
| I4 | Vitest zoneless integration, fake timers toàn cục đang mock scheduler |

**Yêu cầu:** chọn cơ chế chờ/điều khiển phù hợp cho từng case; chỉ ra nguy cơ riêng của I4. Nếu một test cũ dùng `TestBed.flushEffects()`, có được chỉ đổi tên thành `TestBed.tick()` mà không chạy smoke tests không?

### 20.10. Bài J — Thiết kế ma trận kiểm thử

Một team báo rằng sau nâng Angular, các test `effect()` vừa fail trong CI vừa flake trên máy local. Trong 10 test liên quan, có component effect, root effect, HTTP/Promise, custom equality, cleanup timer và `toObservable → switchMap → toSignal`.

**Yêu cầu:**

1. Đề xuất thứ tự điều tra.
2. Chọn test level phù hợp cho computed, root effect, component effect, HTTP, debounce và RxJS cancellation.
3. Viết ít nhất **năm assertions có thể đo** thay vì “đợi 100ms”.
4. Nêu cách khôi phục fake timers và TestBed teardown.
5. Giải thích vì sao một `expect(spy).toHaveBeenCalledTimes(2)` đôi khi chỉ cho biết test đếm initial effect sai.

## 21. Lời giải và tự đối chiếu

### 21.1. Đáp án bài A — Signal đồng bộ, effect có lịch

1. Ngay sau `count.set(1)`, `count()===1`. Writable Signal được cập nhật đồng bộ.
2. **Không** thể khẳng định `observed === [0,1]`. Effect lần đầu có thể chưa chạy trước `set(1)`; nếu các writes gom trong một lượt, effect có thể chỉ quan sát snapshot mới nhất.
3. Nếu cần test initial 0: tạo effect, gọi **Angular synchronization phù hợp** (ví dụ `TestBed.tick()` nếu phiên bản hỗ trợ), assert `[0]`; sau đó set 1, đồng bộ thêm lượt rồi assert `[0,1]`.
4. Nếu chỉ là `count()*2`, dùng `computed(() => count()*2)` và assert giá trị đồng bộ, không cần effect.
5. `sleep(100)` dựa vào tốc độ máy, runner timers và scheduler, không diễn đạt công việc cần chờ và có thể flaky.

Mẫu:

~~~ts
TestBed.configureTestingModule({});

const count = signal(0);
const seen: number[] = [];
const ref = TestBed.runInInjectionContext(() =>
  effect(() => seen.push(count()))
);

TestBed.tick();
expect(seen).toEqual([0]);
count.set(1);
TestBed.tick();
expect(seen).toEqual([0, 1]);
ref.destroy();
~~~

Đoạn này giả định phiên bản Angular có public `TestBed.tick()`. Một dự án cũ chưa có API phải chọn công cụ đồng bộ phù hợp với bản đã khóa.

### 21.2. Đáp án bài B — Xác định đúng injector owner

| | E1: Component effect | E2: Root/TestBed effect |
| --- | --- | --- |
| Được tạo ở | Component constructor/injection context | TestBed environment injector |
| Owned by | Component lifecycle | Environment injector/EffectRef |
| Initial/rerun test | `fixture.detectChanges()` và `fixture.whenStable()` | TestBed synchronization theo version (ví dụ `TestBed.tick()`) |
| Cleanup | `fixture.destroy()` | `ref.destroy()` hoặc injector teardown |
| Bằng chứng | Spy/DOM sau fixture stability | Spy sau TestBed stabilization |

Không thể khẳng định `fixture.detectChanges()` của một fixture bất kỳ luôn flush root effect E2 trong **mọi** Angular version. Root effect có lifecycle/scheduler riêng, nên test phải dùng API của Angular TestBed phù hợp.

### 21.3. Đáp án bài C — Phụ thuộc động

| Bước | Trạng thái | Log sau Angular synchronization |
| --- | --- | --- |
| Initial | primaryMode=true, primary=A1 | `['A1']` |
| Set secondary=B2 | secondary không được đọc ở nhánh active | `['A1']` |
| Set primary=A2 | primary là dependency | `['A1','A2']` |
| Set primaryMode=false | Effect chuyển sang đọc secondary=B2 | `['A1','A2','B2']` |
| Set primary=A3 | primary đã hết là dependency active | `['A1','A2','B2']` |

Ở mỗi lần effect chạy, Angular chỉ ghi nhận Signals được đọc. Khi `primaryMode=true`, nhánh secondary không được đọc, nên thay secondary không tạo rerun. Khi đổi nhánh, effect bắt đầu theo dõi secondary và bỏ primary khỏi dependencies.

### 21.4. Đáp án bài D — Untracked phải được kiểm tra sau stabilization

Sau initial stabilization:

~~~ts
records = ['J41:false'];
~~~

Đổi `debug=true` không được khiến effect rerun, nhưng **assert ngay sau set** chưa chứng minh gì vì callback có thể vẫn chưa được scheduling/flush. Cần gọi Angular synchronization rồi mới assert:

~~~ts
debug.set(true);
TestBed.tick();
expect(records).toEqual(['J41:false']);
~~~

Khi đổi ID sang J42 và đồng bộ, effect rerun do `id()` là dependency, đọc snapshot debug mới và thêm `'J42:true'`:

~~~ts
records = ['J41:false', 'J42:true'];
~~~

Nếu debug là một yếu tố business phải khiến effect cập nhật, việc bọc `untracked` sẽ sai yêu cầu; test cần căn cứ nghiệp vụ thay vì cố làm số lần chạy ít hơn.

### 21.5. Đáp án bài E — Cleanup per rerun và destroy

Những records hợp lệ:

~~~text
A:a1
B:b1
~~~

Không được có `A:a2` sau khi chọn B và effect rerun, vì subscription A đã cleanup. Không được có `B:b2` sau `EffectRef.destroy()`, vì subscription B phải được unsubscribe khi effect bị destroy.

Cleanup được gọi **trước lần chạy mới** khi selectedRoom đổi và **khi destroy**. Với HTTP PUT, client unsubscribe **không chứng minh server rollback**; cần operation/result protocol khác.

### 21.6. Đáp án bài F — Đồng hồ ảo được tính từ lần schedule

~~~text
t=0:   delay100 → timer T1 scheduled at t100.
t=50:  delay200 → cleanup T1, timer T2 scheduled at t250.
t=100: Không có timer hợp lệ chạy, status=pending.
t=200: T2 vẫn chưa tới hạn, status=pending.
t=250: T2 chạy, status=ready:200.
~~~

`tick(200)` từ t0 là tiến virtual time 200 ms trong Zone fakeAsync; **không** là `TestBed.tick()`. Nếu setup zoneless không hỗ trợ Zone fakeAsync, nên dùng async TestBed fixture và **timer dependency có thể điều khiển** trong test hoặc runner timing APIs có integration được xác minh, không ép `fakeAsync` vào môi trường không hỗ trợ.

### 21.7. Đáp án bài G — Thứ tự HTTP test đúng

Một skeleton:

~~~ts
const fixture = TestBed.createComponent(
  ProductPreviewComponent
);
const httpMock = TestBed.inject(HttpTestingController);

fixture.detectChanges();
const requestA = httpMock.expectOne('/api/products/A');

fixture.componentInstance.productId.set('B');
fixture.detectChanges();
const requestB = httpMock.expectOne('/api/products/B');
expect(requestA.cancelled).toBeTrue();

requestB.flush({ name: 'B' });
await fixture.whenStable();
fixture.detectChanges();

expect(fixture.componentInstance.productName()).toBe('B');
expect(
  fixture.nativeElement.querySelector('output')
    .textContent.trim()
).toBe('B');
httpMock.verify({ ignoreCancelled: true });
~~~

Điều kiện tiên quyết: đã configure TestBed với `ProductPreviewComponent`, `provideHttpClient()` và `provideHttpClientTesting()` đúng thứ tự. Không await `whenStable()` khi mock GET B còn pending nếu Angular đang theo dõi task HTTP ấy: test sẽ đợi response mà chính test chưa cấp.

### 21.8. Đáp án bài H — Điều khiển hai Promise độc lập

Tạo deferred A và B, mock `load(id)` trả Promise tương ứng. Trigger effect A, đổi selection sang B và đồng bộ để chạy cleanup A. Resolve B trước; assert display B sau khi callback `then` đã hoàn tất. Sau đó resolve A, đồng bộ và assert display vẫn B.

**Guard bắt buộc:** callback của Promise A phải kiểm tra một token/current flag được cleanup khi selection đổi. Nếu không, Promise A có thể đổi view về dữ liệu của ID cũ.

Khi `fixture.whenStable()` treo do deferred A pending, không gọi nó trước khi A được resolve. Có thể:

1. Resolve B, chờ microtask của B và assert state B trực tiếp.
2. Resolve A, chờ tất cả Promise cần thiết.
3. Sau đó chờ Angular stability và assert UI cuối vẫn B.

Nếu logic pure có thể tách ra, test stale guard ở unit level bằng deferred Promises trước, còn component test kiểm tra DOM với một nguồn resolved có kiểm soát.

### 21.9. Đáp án bài I — Chọn theo cả runner và Angular

| Case | Cơ chế phù hợp | Cảnh báo |
| --- | --- | --- |
| I1. Root effect + API có `TestBed.tick()` | `runInInjectionContext`, `TestBed.tick()` sau initial và mutation | Không nhầm với `tick(ms)` |
| I2. Component effect + real timers | Fixture `detectChanges()`, `whenStable()`, DOM/spy | Kiểm soát Promise/HTTP pending |
| I3. Zone fakeAsync + debounce250 | `fakeAsync` + `tick(250)` và Angular CD/sync khi cần | Đảm bảo test setup có Zone testing integration |
| I4. Vitest zoneless + global fake timers | Ưu tiên real timers cho effect tests; hoặc cấu hình clock có hỗ trợ Angular scheduler | Fake RAF/microtasks có thể làm `whenStable` treo |

Không nên đổi hàng loạt `TestBed.flushEffects()` → `TestBed.tick()` mà không xác minh API/version, vì synchronization semantics có thể khác. Cần chạy smoke tests initial effect, rerun, cleanup, fixture stability và HTTP cases trên test environment đích.

### 21.10. Đáp án bài J — Ma trận xử lý flaky tests sau upgrade

**Thứ tự điều tra:**

1. Xác định version `@angular/core` và testing APIs được public export; xác định legacy `flushEffects` có còn hợp lệ.
2. Xác định Jasmine/Jest/Vitest và Zone/zoneless setup, fake timers có bật mặc định không.
3. Tách component/root effects theo injection context và ownership.
4. Xác minh ranh giới initial synchronization trước khi làm mutation.
5. Điều khiển HTTP/Promise/Subject hoàn tất chủ động, không sleep.
6. Kiểm tra cleanup, teardown và thử chạy cả suite/CI.

**Cấp test nên chọn:**

| Phần | Cấp test |
| --- | --- |
| Computed/equality thuần | Synchronous unit |
| Root effect | TestBed injection context + version-specific sync |
| Component effect | ComponentFixture stability/change detection |
| HTTP cancellation | HttpTestingController + component/Effect test |
| Debounce timer | RxJS TestScheduler hoặc Zone fakeAsync nếu hỗ trợ |
| RxJS switchMap cancellation | Marble subscriptions |
| Interop toObservable/toSignal | Angular TestBed + controlled Observable |

**Năm assertions đo được** (ví dụ):

~~~ts
expect(total()).toBe(300);
expect(observed.at(-1)).toBe(2);
expect(cleanup).toEqual(['A']);
expect(requestA.cancelled).toBeTrue();
expect(fixture.nativeElement.querySelector('output')
  .textContent.trim()).toBe('B');
~~~

Các assertions phải nằm **sau ranh giới tương ứng**: đọc computed trực tiếp; đồng bộ Angular trước observed/cleanup; trigger cancellation trước `requestA.cancelled`; flush HTTP và ổn định fixture trước DOM.

Khôi phục môi trường: `jest.useRealTimers()` hoặc `vi.useRealTimers()` ở teardown khi suite dùng fake timers; destroy `EffectRef`/fixtures; verify mocked HTTP; dọn periodic tasks; không giữ singleton Signals/spies qua tests. Để Angular test teardown dọn injector/fixtures theo cấu hình thống nhất.

**Vì sao call count có thể sai?** Effect thường chạy lần đầu khi được tạo/được đồng bộ. Nếu test dùng spy từ trước initial pass rồi set Signal, nó có thể đếm **initial + rerun**; nếu test set trước initial pass, effect có thể chỉ quan sát snapshot cuối và số calls lại ít hơn. Hãy xác lập baseline sau initial stabilization và chỉ assert exact count khi count đó là business behavior cần chứng minh.

## 22. Checklist review trước khi merge test dùng `effect()`

### 22.1. Test setup và API tương thích

| Câu hỏi review | Điều mong muốn |
| --- | --- |
| **Phiên bản Angular thực tế là gì?** | Đã xác nhận `@angular/core`/testing và lockfile |
| **Có dùng API được public export không?** | `TestBed.tick()`/fixture APIs đúng bản cài |
| **Test cũ có `flushEffects()` không?** | Không tự copy; đã kiểm tra migration và semantics |
| **Runner là gì?** | Jasmine, Jest, Vitest và setup Angular tương thích rõ |
| **Zone-based hay zoneless?** | Biết `fakeAsync` có được hỗ trợ không |
| **Fake timers có bật toàn cục không?** | Không vô tình giữ Angular scheduler |
| **Có mock queueMicrotask/RAF không?** | Hiểu ảnh hưởng tới stability nếu có |
| **Một test có trộn async/await và fakeAsync không?** | Tránh kết hợp thiếu chủ đích |
| **TestBed teardown có rõ không?** | Fixtures/injectors không leak giữa tests |

### 22.2. Effect ownership và dependencies

| Câu hỏi review | Điều mong muốn |
| --- | --- |
| **Effect tạo ở đâu?** | Component hay root injector được xác định |
| **Injection context hợp lệ chưa?** | Constructor hoặc `runInInjectionContext` |
| **Effect có initial run không?** | Test thiết lập baseline sau stabilization |
| **Mutation có được đồng bộ chưa?** | Dùng đúng TestBed/fixture boundary |
| **Có dependency tracking động không?** | Test active/inactive branches |
| **Có `untracked()` không?** | Test không rerun sau khi flush |
| **Có custom Signal equality không?** | Test equal/not-equal cases |
| **Có viết lại dependency từ chính effect không?** | Kiểm tra nguy cơ feedback loop |
| **Có dùng effect cho giá trị dẫn xuất thuần không?** | Ưu tiên computed nếu phù hợp |

### 22.3. Nguồn async và cleanup

| Câu hỏi review | Điều mong muốn |
| --- | --- |
| **Effect có tạo Promise không?** | Có deferred test cho completion đảo thứ tự |
| **Promise cũ còn có thể resolve không?** | Guard generation/current flag |
| **Effect có subscribe RxJS không?** | Có cleanup khi rerun/destroy |
| **Effect có gọi HTTP không?** | HttpTestingController kiểm request/cancel/response |
| **Có await stable khi HTTP đang pending?** | Không vô tình deadlock |
| **Có timer/debounce không?** | Fake clock chỉ dùng khi setup phù hợp |
| **Có interval vô hạn không?** | Cleanup/discard, không flush bừa |
| **Có animation/RAF scheduler không?** | Test harness biết đang chờ gì |
| **EffectRef/fixture có bị destroy đúng không?** | Không còn side effect sau teardown |
| **Một GET bị hủy có chứng minh write rollback không?** | Không; backend workflow test riêng |

### 22.4. Chất lượng assertions

| Câu hỏi review | Điều mong muốn |
| --- | --- |
| **Assertion ngay sau Signal write?** | Chỉ cho state đồng bộ, không cho effect execution |
| **No-rerun assertion đã flush chưa?** | Không false-positive do pending callback |
| **Có đếm exact calls không?** | Chỉ khi behavior yêu cầu, baseline rõ |
| **Có yêu cầu effect thấy mọi intermediate values không?** | Không, trừ khi sử dụng event stream tương ứng |
| **Có tách UI khỏi side effects không?** | DOM và API/spy được test đúng cấp |
| **Test dùng sleep cố định không?** | Không; controlled synchronization |
| **Có test failure/recovery không?** | HTTP error, Promise rejection, retry intent |
| **Có test cancellation khi nguồn đổi không?** | Old subscription không còn tác động |
| **Có chạy cả suite/CI không?** | Phát hiện leak khác chạy riêng |

### 22.5. Mẫu mô tả test trong pull request

~~~text
Feature: Counter audit + async product preview
Angular: pinned @angular/core/@angular/core/testing version
Runner: (Jasmine | Jest | Vitest), integration setup recorded
Change detection mode: Zone-based or zoneless
Fake timers: real by default; virtual only for explicit timer tests
Effect owner:
  CounterPanel effect -> component injector
  Root watcher -> TestBed environment injector
Signals observed:
  count, selectedProductId
Angular stabilization:
  component -> fixture.detectChanges/whenStable
  root -> public TestBed synchronization for pinned version
External async:
  HTTP controlled with HttpTestingController
  Promise controlled with deferred resolve/reject
Cleanup:
  onCleanup subscription cancellation; fixture/EffectRef destroy
Assertions:
  initial effect, rerun, no-rerun, stale response, cancel, DOM
Migration note:
  legacy flushEffects uses reviewed against current API
No sleeps or arbitrary flush loops
~~~

### 22.6. Nhớ bốn câu hỏi trước mỗi assertion

1. **Đang kiểm tra giá trị đồng bộ hay callback effect?** Nếu chỉ Signal/computed, đọc trực tiếp; nếu effect, phải có điểm đồng bộ.
2. **Effect thuộc injector nào?** Component cần fixture lifecycle; root cần TestBed synchronization theo version.
3. **Còn công việc bất đồng bộ nào chưa được test điều khiển?** Promise, HTTP, Observable, timer hay animation? Hãy tạo completion rõ trước khi chờ final stability.
4. **Test có được chạy trên runner/config thật của dự án không?** Không áp công thức của Zone/Jasmine sang Jest/Vitest zoneless mà bỏ qua fake timers/scheduler integration.

**Kết luận:** Kiểm thử Angular `effect()` cần hiểu **khi nào Angular thực thi effect**, không chỉ biết Signal đã đổi. Một giá trị `signal()` hay `computed()` có thể assert đồng bộ, nhưng side effect cần **cơ chế stabilization phù hợp owner, TestBed, runner và phiên bản Angular đang cài**. Với component effect, dùng fixture change detection và stability; với root effect, dùng TestBed synchronization API được bản cài hỗ trợ (trên các bản có `TestBed.tick()`, phân biệt rõ với `tick(ms)` trong Zone fakeAsync). Legacy `flushEffects()` không phải công thức tương thích vĩnh viễn; Jest/Vitest fake timers và zoneless cũng không tự làm effect chạy ngay. Nếu effect tạo Promise, HTTP, timer hoặc Observable subscription, test phải điều khiển completion và cleanup của từng nguồn, đặc biệt khi dữ liệu cũ về muộn. Một bộ test tốt không dựa vào `sleep(100)` hay flush ngẫu nhiên mà chứng minh được **initial run, rerun, không rerun sai dependency, cleanup, cancellation và UI cuối** ở đúng ranh giới được công cụ kiểm thử thực sự sở hữu.








