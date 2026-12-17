# Kiểm tra view cập nhật từ Signal theo cấu hình change detection

Trong **ANGULAR_REACTIVE_PROGRAMMING**, Angular dùng **Signals, RxJS và NgRx** để tổ chức trạng thái cùng luồng sự kiện đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Riêng ở chương **Kiểm thử Signals**, câu hỏi then chốt không chỉ là “`signal()` có giá trị đúng chưa?” mà còn là: **khi giá trị Signal thay đổi, view Angular có thực sự cập nhật, theo đúng cấu hình change detection và vòng đời của component hay không?**

Một Signal được `set(5)` có thể trả về `5` ngay lập tức, trong khi nội dung DOM vẫn đang hiển thị số cũ cho đến khi Angular thực hiện một lượt **change detection**. Với component `OnPush`, việc template **đọc Signal** là một dependency để Angular đánh dấu view cần kiểm tra khi Signal đổi; nhưng đó **không đồng nghĩa** việc phép đọc DOM ngoài test tự tạo ra một lượt render. Với cấu hình **zoneless**, ứng dụng cần dựa vào các cơ chế thông báo của Angular như thay Signal đọc trong template, sự kiện template, thay input qua Angular, `markForCheck` hoặc `AsyncPipe`, chứ không dựa vào việc Zone.js tình cờ quan sát một async callback.

Bài này hướng dẫn phân biệt **state đúng**, **view được đánh dấu cần kiểm tra**, **change detection được chạy**, và **DOM đã cập nhật**. Chúng ta sẽ xây component mẫu, viết Jasmine/TestBed test cho `Default`, `OnPush`, chế độ có Zone.js và zoneless, kiểm tra Signal inputs, `computed`, Observable interop và cleanup. Các ví dụ sử dụng Angular có Signals và cú pháp template hiện đại; khi áp dụng cần đối chiếu phiên bản Angular hiện có, đặc biệt ở các API cấu hình zoneless và lịch chạy change detection.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Signal state update** với **change-detection notification**, **scheduled check** và **DOM render**.
2. Hiểu cách `ChangeDetectionStrategy.Default` và `ChangeDetectionStrategy.OnPush` ảnh hưởng phạm vi kiểm tra view, không nhầm OnPush với “không hỗ trợ Signals”.
3. Viết test đọc **DOM thật** bằng `ComponentFixture`, thay vì chỉ assert `component.count()`.
4. Sử dụng `fixture.detectChanges()` để test rendering khi **chủ động kiểm tra view** và `fixture.whenStable()` để test quá trình **Angular tự lên lịch cập nhật** mà không gọi detectChanges thêm.
5. Sử dụng `fixture.autoDetectChanges()` có chủ đích, biết vì sao nó có thể che mất một lỗi scheduling.
6. Test component `OnPush` đọc `signal` và `computed` trong template, phân biệt cập nhật bằng `set/update` với mutate object/array tại chỗ.
7. Test `input()`, `fixture.componentRef.setInput(...)` và dữ liệu truyền từ parent sang child, bảo đảm tham chiếu và thông báo update đúng.
8. Phân biệt change detection có Zone.js và cấu hình **zoneless**; xác định các trigger đáng tin thay cho async side effect vô hình.
9. Test tương tác DOM, `AsyncPipe` và `toSignal`; không nhầm Observable emission hoặc RxJS subscription với đã render.
10. Test teardown và timing của một lần đổi state bất đồng bộ, tránh flaky tests dựa vào `setTimeout` thật.

## 2. Bốn lớp của một cập nhật reactive

Hãy tách một lần đổi dữ liệu thành bốn bước:

```text
User / HTTP / timer / Store method
              │
              ▼
    [1] Signal đổi giá trị
              │
              ▼
    [2] Angular biết view cần kiểm tra
              │     (dependency/template trigger, markForCheck, input,...)
              ▼
    [3] Change detection được thực thi
              │     (lượt render Angular được schedule hoặc ép chạy)
              ▼
    [4] DOM thể hiện giá trị mới
```

**Một assertion về [1] không chứng minh [4].** Ví dụ:

```ts
component.count.set(2);
expect(component.count()).toBe(2); // Chỉ kiểm tra state Signal.

// Để xác nhận view, còn phải kiểm tra DOM sau một lượt CD hợp lệ.
```

Đồng thời, một test gọi `fixture.detectChanges()` sau mọi thay đổi thường chỉ chứng minh **“nếu Angular kiểm tra view, template có thể render đúng”**. Nó không nhất thiết chứng minh **ứng dụng tự schedule lần kiểm tra đó** khi chạy bình thường.

### 2.1. Bốn câu hỏi cần trả lời trong mỗi test

| Câu hỏi | Điều gì được chứng minh? | Assertion/công cụ |
| --- | --- | --- |
| Source state có đổi không? | Method/Signal logic đúng. | `expect(component.count()).toBe(...)`. |
| Computed có dẫn xuất đúng không? | Dependency và phép tính đúng. | `expect(component.double()).toBe(...)`. |
| Angular có tự cập nhật view không? | Cơ chế notification/scheduling hoạt động. | Đổi Signal rồi `await fixture.whenStable()` **mà không ép detectChanges**. |
| View đã thể hiện kết quả không? | DOM thực tế đúng. | `fixture.nativeElement.querySelector(...).textContent`. |

Tùy mục tiêu, một test có thể kết hợp hai hoặc bốn câu hỏi, nhưng không nên trộn lẫn các bằng chứng.

### 2.2. Một số thuật ngữ phải phân biệt

- **Signal:** giá trị reactive, được đọc như `count()` và ghi bằng `count.set(...)` hoặc `count.update(...)`.
- **Computed:** giá trị dẫn xuất được memoize, đọc các Signal dependency khi callback chạy; không tự là DOM.
- **Template dependency:** Angular ghi nhận Signal được đọc **trong quá trình render template** để biết view nào bị ảnh hưởng khi Signal đổi.
- **Marked for check / dirty:** view cần được kiểm tra ở lượt CD tới; không đồng nghĩa DOM đã được cập nhật ngay.
- **Change detection run:** Angular đánh giá bindings và cập nhật view theo chiến lược/điều kiện hiện hành.
- **Stable fixture:** Angular test harness không còn công việc thuộc cơ chế ổn định đang theo dõi; `whenStable()` hữu ích khi muốn chờ lượt render đã schedule.

### 2.3. Không đồng nhất với RxJS subscription

Một Observable có thể `next(42)` thành công, nhưng nếu một component `OnPush` chỉ gán `this.value = 42` trong callback thủ công mà **không thông báo Angular** thì view chưa chắc được lên lịch kiểm tra, nhất là trong ứng dụng zoneless. `AsyncPipe`, `toSignal` đọc trong template hoặc `ChangeDetectorRef.markForCheck()` là các cách rõ ownership hơn.

## 3. Cấu hình change detection: Default, OnPush và scheduler

Angular có hai chiến lược change detection phổ biến ở cấp component:

| Chiến lược | Đặc điểm | Dấu hiệu quan trọng trong test |
| --- | --- | --- |
| `ChangeDetectionStrategy.Default` | Component được tham gia kiểm tra trong những lượt CD thông thường. | Nếu một lượt CD chạy, binding có thể được đọc lại, ngay cả khi thay đổi đến từ property thường. |
| `ChangeDetectionStrategy.OnPush` | Component có thể được bỏ qua nếu Angular không thấy lý do kiểm tra; input, event, Signal template dependency và thông báo explicit ảnh hưởng việc check. | Test phải xác minh đúng trigger và **không chỉ dựa vào việc ép chạy `detectChanges`**. |

**OnPush không có nghĩa “template không đổi khi Signal thay đổi”.** Khi template của component OnPush đọc một Signal, Angular theo dõi nó; sau khi Signal phát notification, component được đánh dấu cần check trong lượt change detection phù hợp.

### 3.1. Zone.js và zoneless là vấn đề khác với OnPush

**Change-detection strategy** quyết định view nào được kiểm tra khi có một lượt CD. **Change-detection scheduling** quyết định khi nào một lượt CD sẽ được tổ chức. Hai trục này liên quan nhưng không giống nhau.

| Trục | Giá trị thường gặp | Câu hỏi chính |
| --- | --- | --- |
| Strategy của component | Default / OnPush | Khi có lượt CD, view này có được kiểm tra không? |
| Runtime scheduling | Dùng Zone.js / zoneless | Điều gì thông báo rằng Angular cần chạy một lượt CD? |
| Test fixture | Manual detect / auto-detect / chờ stable | Test đang tự ép render hay đang kiểm tra auto scheduling? |

Một ứng dụng có thể có **OnPush + Zone.js** hoặc **OnPush + zoneless**. Đừng suy ra một cấu hình chỉ từ tên chiến lược còn lại.

### 3.2. Notification đáng tin trong zoneless

Những trường hợp Angular có thể dùng để schedule render khi không dựa vào Zone.js gồm:

- Signal **được template đọc** và sau đó thay đổi.
- `ChangeDetectorRef.markForCheck()`.
- Cập nhật input theo cơ chế Angular như `ComponentRef.setInput(...)`.
- Sự kiện được lắng nghe qua **template/host listener**.
- `AsyncPipe` khi có Observable emission và cần đánh dấu view.
- Những API Angular khác tự cung cấp thông báo cập nhật view theo hợp đồng phiên bản đang dùng.

Ngược lại, một timer/Promise/Observable callback chỉ thực hiện `this.somePlainField = newValue` **không tự là một notification đáng tin trong zoneless**. Test nên làm lộ thiếu sót này, thay vì luôn gọi `fixture.detectChanges()` để “sửa” DOM.

## 4. Component mẫu OnPush đọc Signal và computed trong template

Chúng ta dùng một component đủ nhỏ để mọi assertion đều có ý nghĩa rõ:

```ts
// quantity-counter.component.ts
import {
  ChangeDetectionStrategy, Component,
  computed, signal
} from '@angular/core';

@Component({
  selector: 'app-quantity-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section aria-label="Số lượng">
      <output data-testid="quantity">{{ quantity() }}</output>
      <output data-testid="double">{{ doubled() }}</output>
      <button type="button" (click)="increment()">Tăng</button>
      <button type="button" (click)="decrement()">Giảm</button>
      <span data-testid="status">
        {{ quantity() > 0 ? 'Có hàng' : 'Trống' }}
      </span>
    </section>
  `
})
export class QuantityCounterComponent {
  readonly quantity = signal(0);
  readonly doubled = computed(() => this.quantity() * 2);

  increment(): void {
    this.quantity.update(value => value + 1);
  }

  decrement(): void {
    this.quantity.update(value => Math.max(0, value - 1));
  }
}
```

**Hợp đồng của ví dụ:**

1. `quantity` là **nguồn writable** duy nhất.
2. `doubled` là giá trị dẫn xuất, không có `set()`.
3. Khi quantity từ 0 lên 1, DOM phải thể hiện `1`, `2` và “Có hàng”.
4. Khi giảm tại 0, giá trị không âm.
5. OnPush không chặn cập nhật vì template đọc cả `quantity()` và `doubled()`.

### 4.1. Tại sao phải dùng DOM query trong test?

Nếu test chỉ gọi `expect(component.quantity()).toBe(1)` và `expect(component.doubled()).toBe(2)`, bug trong template vẫn có thể không bị phát hiện:

```html
<!-- Ví dụ cố ý sai: template không đọc Signal như mong đợi -->
<output data-testid="quantity">{{ 0 }}</output>
```

State đúng nhưng DOM luôn là 0. Bởi vậy bài kiểm thử **view cập nhật** phải đọc DOM thật của `ComponentFixture`.

## 5. TestBed và ComponentFixture: quan sát DOM theo cách có kiểm soát

### 5.1. Test setup

```ts
// quantity-counter.component.spec.ts
import {
  ComponentFixture, TestBed
} from '@angular/core/testing';
import { QuantityCounterComponent } from './quantity-counter.component';

describe('QuantityCounterComponent (OnPush + Signals)', () => {
  let fixture: ComponentFixture<QuantityCounterComponent>;
  let component: QuantityCounterComponent;

  function content(testId: string): string {
    const element: HTMLElement | null =
      fixture.nativeElement.querySelector(
        '[data-testid="' + testId + '"]'
      );
    if (!element) {
      throw new Error('Không tìm thấy DOM: ' + testId);
    }
    return element.textContent?.trim() ?? '';
  }

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [QuantityCounterComponent]
    }).compileComponents();

    fixture = TestBed.createComponent(QuantityCounterComponent);
    component = fixture.componentInstance;
  });

  it('render state ban đầu từ signals', () => {
    fixture.detectChanges(); // Lượt render đầu.

    expect(component.quantity()).toBe(0);
    expect(component.doubled()).toBe(0);
    expect(content('quantity')).toBe('0');
    expect(content('double')).toBe('0');
    expect(content('status')).toBe('Trống');
  });
});
```

Đây là test **khởi tạo và render đầu tiên**. `fixture.detectChanges()` là một hành động có chủ đích để render component trước khi đọc DOM.

### 5.2. Test cập nhật bằng manual change detection

```ts
it('render giá trị mới khi được kiểm tra', () => {
  fixture.detectChanges();

  component.quantity.set(3);
  expect(component.quantity()).toBe(3);
  expect(component.doubled()).toBe(6);

  fixture.detectChanges();
  expect(content('quantity')).toBe('3');
  expect(content('double')).toBe('6');
  expect(content('status')).toBe('Có hàng');
});
```

Test này chứng minh **template đọc đúng Signal sau một lần check**. Nó không tự chứng minh Angular đã tự schedule lượt check khi `quantity.set(3)`. Đây là sự khác biệt quan trọng giữa **test rendering** và **test notification/scheduling**.

### 5.3. Test Angular lên lịch cập nhật mà không ép thêm detectChanges

```ts
it('Signal template dependency làm view cập nhật qua lịch Angular', async () => {
  fixture.detectChanges(); // Chỉ render lần đầu.
  expect(content('quantity')).toBe('0');

  component.quantity.set(4);
  expect(component.quantity()).toBe(4); // State đổi ngay.

  // Không gọi fixture.detectChanges() sau set.
  await fixture.whenStable();

  expect(content('quantity')).toBe('4');
  expect(content('double')).toBe('8');
});
```

Trong cấu hình Angular TestBed hỗ trợ **notification-driven change detection**, khi một Signal đã được đọc trong template đổi, Angular có thể lên lịch render; `whenStable()` chờ công việc đã schedule hoàn thành. Test này bắt được những sai khác mà test manual không thể: nếu template không hề đọc Signal cần thiết hoặc ứng dụng thiếu notification, DOM có thể không đổi dù source state đã đổi.

**Lưu ý về phiên bản:** lịch change detection và hành vi fixture trong môi trường Zone.js/zoneless đã tiến hóa giữa các phiên bản Angular. Khi một test `whenStable()` không cho cập nhật mong đợi, phải xác định **đang kiểm tra auto scheduling hay chỉ muốn kiểm tra DOM sau CD**; không thêm `fixture.detectChanges()` vô điều kiện rồi tuyên bố đã chứng minh auto scheduling.

### 5.4. Vì sao không assert DOM ngay sau `set`?

```ts
fixture.detectChanges();
component.quantity.set(2);

// Đây là assertion dễ phụ thuộc timing, không phải hợp đồng bắt buộc:
// expect(content('quantity')).toBe('2');

await fixture.whenStable();
expect(content('quantity')).toBe('2');
```

`signal.set` cập nhật **giá trị Signal** ngay, nhưng template DOM được cập nhật theo lịch change detection. Đọc DOM **ngay cùng call stack** có thể thấy giá trị cũ, và đó không nhất thiết là lỗi Angular.

## 6. Test sự kiện template trên component OnPush

Một click được Angular lắng nghe qua template là một trigger change detection hợp lệ. Với component `QuantityCounterComponent`, click còn gọi `quantity.update`, khiến Signal thông báo thay đổi. Vì vậy test tương tác nên kiểm tra **người dùng click và DOM đổi**, đồng thời tránh diễn giải rằng mọi phần của kết quả đều do một cơ chế duy nhất.

### 6.1. Click tăng số lượng

```ts
it('click tăng số lượng và render view OnPush', async () => {
  fixture.detectChanges();
  const button: HTMLButtonElement =
    fixture.nativeElement.querySelector('button');

  button.click();
  await fixture.whenStable();

  expect(component.quantity()).toBe(1);
  expect(content('quantity')).toBe('1');
  expect(content('double')).toBe('2');
  expect(content('status')).toBe('Có hàng');
});
```

Test này tương đương một tương tác thật hơn là gọi `component.increment()` trực tiếp. Nó kiểm tra cả **binding click**, method và kết quả DOM.

### 6.2. Không cho giá trị âm

```ts
it('click giảm ở 0 không làm số lượng âm', async () => {
  fixture.detectChanges();
  const buttons: NodeListOf<HTMLButtonElement> =
    fixture.nativeElement.querySelectorAll('button');

  buttons[1].click();
  await fixture.whenStable();

  expect(component.quantity()).toBe(0);
  expect(content('quantity')).toBe('0');
  expect(content('status')).toBe('Trống');
});
```

Lần click giảm tại 0 không đổi Signal vì updater trả lại giá trị `0`. Tuy nhiên **event template** vẫn là event Angular xử lý. Nếu mục tiêu test chỉ là “không được âm”, assertion về source và DOM là đủ; không cần spy số lần CD nếu ứng dụng không có yêu cầu hiệu năng đặc biệt.

### 6.3. Gọi method trực tiếp và click DOM là hai cấp test

```ts
component.increment(); // Chỉ gọi method; không kiểm tra binding click.

// Khác:
button.click(); // Đi qua event listener trong template.
```

Cả hai đều có giá trị: test method trực tiếp giúp cô lập logic; test click giúp bắt lỗi template wiring như trỏ nhầm handler. Đừng chỉ spy việc method đã được gọi rồi bỏ qua DOM.

## 7. `autoDetectChanges`: tiện cho integration, nhưng có thể che lỗi

`ComponentFixture.autoDetectChanges()` bật chế độ fixture tự cập nhật khi Angular test environment có notification/scheduling tương ứng. Nó thường cũng thực hiện lần detect ban đầu. Ví dụ:

```ts
it('autoDetectChanges cập nhật template sau đổi Signal', async () => {
  fixture.autoDetectChanges();
  expect(content('quantity')).toBe('0');

  component.quantity.set(5);
  await fixture.whenStable();

  expect(content('quantity')).toBe('5');
  expect(content('double')).toBe('10');
});
```

Test này tiện khi muốn theo dõi nhiều trạng thái view và không phải gọi `fixture.detectChanges()` thủ công sau từng thao tác. Nhưng cần phân biệt **ý nghĩa assertion**:

- `fixture.detectChanges()` sau `set`: ép lượt render; thích hợp test template binding.
- `fixture.autoDetectChanges()`: fixture có cơ chế auto-render bổ sung; thích hợp integration tests nhưng có thể khiến bạn **không nhận ra một trigger thiếu ở production**.
- `await fixture.whenStable()` **không gọi detectChanges thủ công**, sau thay Signal được template đọc: phù hợp test Angular đã schedule cập nhật theo notification có sẵn.

### 7.1. Hai kiểu test cần tồn tại song song

**Kiểu A — test rendering correctness:**

```ts
fixture.detectChanges();
component.quantity.set(2);
fixture.detectChanges();
expect(content('quantity')).toBe('2');
```

**Kiểu B — test automatic scheduling:**

```ts
fixture.detectChanges();
component.quantity.set(2);
await fixture.whenStable();
expect(content('quantity')).toBe('2');
```

Nếu chỉ có A, bạn chưa chứng minh view được Angular tự tổ chức kiểm tra. Nếu chỉ có B, khi test lỗi bạn cần xác định liệu sai ở method, binding hay scheduling; một test A nhỏ giúp cô lập nguyên nhân.

### 7.2. Tránh assert DOM ở thời điểm chưa xác định

Trong một môi trường có lịch render không đồng bộ, test như sau dễ brittle:

```ts
fixture.autoDetectChanges();
component.quantity.set(7);

// Không nên mặc định DOM đã render ngay trong cùng call stack:
// expect(content('quantity')).toBe('7');
```

Hãy dùng `await fixture.whenStable()` khi mục tiêu là chờ update theo lịch Angular. Đừng thêm `setTimeout(...,0)` để “may ra scheduler kịp chạy”, vì nó che race và kéo theo test không ổn định.

## 8. Default và OnPush: so sánh bằng một plain field

Signal đã được Angular template theo dõi có cơ chế notification riêng. Để thấy **lý do OnPush dễ lộ bug khi code dùng plain field**, tạo hai component giống nhau ngoại trừ strategy.

### 8.1. Component Default dùng property thường

```ts
// plain-default.component.ts
import {
  ChangeDetectionStrategy, Component
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-plain-default',
  changeDetection: ChangeDetectionStrategy.Default,
  template: `<span data-testid="message">{{ message }}</span>`
})
export class PlainDefaultComponent {
  message = 'Cũ';
}
```

### 8.2. Component OnPush dùng property thường

```ts
// plain-on-push.component.ts
import {
  ChangeDetectionStrategy, Component, ChangeDetectorRef,
  inject
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-plain-on-push',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span data-testid="message">{{ message }}</span>`
})
export class PlainOnPushComponent {
  private readonly cdr = inject(ChangeDetectorRef);
  message = 'Cũ';

  setWithoutNotification(next: string): void {
    this.message = next;
  }

  setAndMark(next: string): void {
    this.message = next;
    this.cdr.markForCheck();
  }
}
```

Plain fields không phải Signals, nên gán `message = 'Mới'` không tự thông báo Angular rằng OnPush view cần check.

### 8.3. Test Default với một lượt CD thủ công

```ts
// plain-strategies.spec.ts
import { TestBed } from '@angular/core/testing';
import { PlainDefaultComponent } from './plain-default.component';
import { PlainOnPushComponent } from './plain-on-push.component';

it('Default render plain field mới khi có lượt CD', () => {
  TestBed.configureTestingModule({
    imports: [PlainDefaultComponent]
  });
  const fixture = TestBed.createComponent(PlainDefaultComponent);
  fixture.detectChanges();

  fixture.componentInstance.message = 'Mới';
  fixture.detectChanges();

  const text = fixture.nativeElement
    .querySelector('[data-testid="message"]').textContent.trim();
  expect(text).toBe('Mới');
});
```

Đây là test của **render trong một CD cycle**, không chứng minh gán property thường **tự schedule CD** trong mọi cấu hình runtime.

### 8.4. Test OnPush với `markForCheck`

```ts
it('OnPush plain field có markForCheck được render theo lịch', async () => {
  TestBed.configureTestingModule({
    imports: [PlainOnPushComponent]
  });
  const fixture = TestBed.createComponent(PlainOnPushComponent);
  fixture.detectChanges();

  fixture.componentInstance.setAndMark('Mới');
  await fixture.whenStable();

  const text = fixture.nativeElement
    .querySelector('[data-testid="message"]').textContent.trim();
  expect(text).toBe('Mới');
});
```

`markForCheck()` là thông báo có chủ đích: component OnPush cần được xét lại. Trong cấu hình Angular có scheduling phù hợp, `whenStable` cho phép test chờ cập nhật mà không ép gọi `detectChanges`. Nếu bạn thay `setAndMark` bằng `setWithoutNotification`, kết quả scheduling không còn được bảo đảm.

### 8.5. Tránh kết luận từ một test ép detectChanges

```ts
const fixture = TestBed.createComponent(PlainOnPushComponent);
fixture.detectChanges();

fixture.componentInstance.setWithoutNotification('Mới');
fixture.detectChanges(); // Ép kiểm tra view trong test.

// Có thể DOM hiện Mới; không chứng minh thông báo cập nhật đúng.
```

Ngay cả khi đoạn code cho DOM đúng, một callback async trong ứng dụng zoneless gọi `setWithoutNotification` có thể không schedule được render. **Đó là lý do test phải nêu rõ đang kiểm tra template sau CD hay đang kiểm tra tính tự động của CD.**

## 9. Writable Signal, tham chiếu object và cập nhật bất biến

Signals mặc định so giá trị bằng **referential equality** tương đương `Object.is`. Nếu giữ **cùng object/array reference** và sửa thuộc tính bên trong, Angular không nhận được một notification Signal đúng nghĩa.

### 9.1. Component ví dụ quản lý danh sách

```ts
// item-list.component.ts
import {
  ChangeDetectionStrategy, Component, signal
} from '@angular/core';

interface Item {
  readonly id: string;
  readonly title: string;
}

@Component({
  standalone: true,
  selector: 'app-item-list',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p data-testid="count">{{ items().length }}</p>
    @for (item of items(); track item.id) {
      <p class="item">{{ item.title }}</p>
    }
  `
})
export class ItemListComponent {
  readonly items = signal<readonly Item[]>([
    { id: 'a', title: 'A' }
  ]);

  addImmutable(item: Item): void {
    this.items.update(current => [...current, item]);
  }

  // Chỉ cho bài tập nhận diện bug, KHÔNG dùng production.
  addByMutationUnsafe(item: Item): void {
    (this.items() as Item[]).push(item);
  }
}
```

### 9.2. Test thể hiện thiếu notification khi mutate

```ts
// item-list.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { ItemListComponent } from './item-list.component';

it('mutation tại chỗ không thông báo Signal change', async () => {
  TestBed.configureTestingModule({
    imports: [ItemListComponent]
  });
  const fixture = TestBed.createComponent(ItemListComponent);
  fixture.detectChanges();

  const count = () => fixture.nativeElement
    .querySelector('[data-testid="count"]').textContent.trim();

  expect(count()).toBe('1');

  fixture.componentInstance.addByMutationUnsafe({
    id: 'b', title: 'B'
  });
  expect(fixture.componentInstance.items().length).toBe(2);

  // Không có Signal.set/update/new reference hoặc trigger khác.
  await fixture.whenStable();
  expect(count()).toBe('1');
});

it('immutable update thông báo và view hiển thị phần tử mới', async () => {
  TestBed.configureTestingModule({
    imports: [ItemListComponent]
  });
  const fixture = TestBed.createComponent(ItemListComponent);
  fixture.detectChanges();

  fixture.componentInstance.addImmutable({ id: 'b', title: 'B' });
  await fixture.whenStable();

  const count = fixture.nativeElement
    .querySelector('[data-testid="count"]').textContent.trim();
  const names: string[] = Array.from(
    fixture.nativeElement.querySelectorAll('.item'),
    (node: Element) => node.textContent?.trim() ?? ''
  );

  expect(count).toBe('2');
  expect(names).toEqual(['A', 'B']);
});
```

**Điều cần học:** sau mutation tại chỗ, dữ liệu JavaScript đã đổi nhưng **không có Signal notification**, nên không có cơ sở để chờ auto render. Tuy nhiên nếu một event unrelated hoặc một lượt `fixture.detectChanges()` khác tình cờ kiểm tra view, DOM **có thể** đọc object đã mutate và hiện dữ liệu mới. Điều đó **không làm mutation trở thành cách cập nhật Signals đúng**.

### 9.3. `set` lại đúng reference cũng không phải cập nhật

```ts
const current = component.items();
(current as Item[]).push({ id: 'c', title: 'C' });
component.items.set(current); // Cùng reference: không có notification.
```

Giải pháp:

```ts
component.items.update(items => [
  ...items,
  { id: 'c', title: 'C' }
]);
```

Nếu cần thay một property:

```ts
component.items.update(items =>
  items.map(item => item.id === 'a'
    ? { ...item, title: 'A mới' }
    : item
  )
);
```

### 9.4. Equality tùy chỉnh làm thay đổi notification

```ts
import { signal } from '@angular/core';

const price = signal(
  { amount: 100, currency: 'VND' },
  {
    equal: (a, b) =>
      a.amount === b.amount &&
      a.currency === b.currency
  }
);

price.set({ amount: 100, currency: 'VND' });
// Object mới, nhưng comparator coi bằng nhau → không notify.

price.set({ amount: 120, currency: 'VND' });
// Comparator coi khác → có notification.
```

Khi test view, cần biết **equality policy** của Signal. Không assert rằng mọi `set(newObject)` chắc chắn schedule CD nếu Signal có comparator tùy chỉnh coi hai giá trị bằng nhau.

## 10. Kiểm thử Signal inputs với `input()` và `ComponentRef.setInput`

Một component con có thể nhận input theo API Signals. Input Signal là **read-only đối với component con**: parent/Angular binding là owner của giá trị truyền vào. Không dùng `child.title.set(...)` như với writable Signal thông thường.

### 10.1. Component con OnPush với input bắt buộc

```ts
// score-badge.component.ts
import {
  ChangeDetectionStrategy, Component,
  computed, input
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-score-badge',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <strong data-testid="score">{{ score() }}</strong>
    <span data-testid="level">{{ level() }}</span>
  `
})
export class ScoreBadgeComponent {
  readonly score = input.required<number>();
  readonly level = computed(() =>
    this.score() >= 80 ? 'Đạt' : 'Cần cải thiện'
  );
}
```

### 10.2. Test cập nhật input theo cơ chế Angular

```ts
// score-badge.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { ScoreBadgeComponent } from './score-badge.component';

it('setInput đánh dấu OnPush và cập nhật computed/view', async () => {
  TestBed.configureTestingModule({
    imports: [ScoreBadgeComponent]
  });

  const fixture = TestBed.createComponent(ScoreBadgeComponent);
  fixture.componentRef.setInput('score', 70);
  fixture.detectChanges(); // Render lần đầu với required input.

  const read = (selector: string): string =>
    fixture.nativeElement.querySelector(selector)
      .textContent.trim();

  expect(read('[data-testid="score"]')).toBe('70');
  expect(read('[data-testid="level"]')).toBe('Cần cải thiện');

  fixture.componentRef.setInput('score', 95);
  // Không gọi detectChanges thêm: kiểm tra scheduling.
  await fixture.whenStable();

  expect(read('[data-testid="score"]')).toBe('95');
  expect(read('[data-testid="level"]')).toBe('Đạt');
});
```

`ComponentRef.setInput` không chỉ đổi value: nó là API Angular để cập nhật input và **đánh dấu view cần được kiểm tra** theo hợp đồng OnPush. Đây là lựa chọn tốt hơn việc can thiệp vào instance của input signal.

### 10.3. Required input phải được thiết lập trước lần render đầu

`input.required<number>()` nói rằng component cần input `score`. Nếu test tạo fixture rồi render mà chưa setInput, template cố đọc required input có thể báo lỗi. Test nên:

```ts
const fixture = TestBed.createComponent(ScoreBadgeComponent);
fixture.componentRef.setInput('score', 0);
fixture.detectChanges();
```

Đừng bỏ qua input bắt buộc chỉ vì bạn đang muốn test riêng computed. **Hợp đồng component gồm cả đầu vào**.

### 10.4. Không thay thế bằng gán trực tiếp một property giả

```ts
// Không phù hợp cho InputSignal:
// fixture.componentInstance.score = 95;
// fixture.componentInstance.score.set(95);
```

`score` là một `InputSignal<number>`, không phải biến writable tuỳ ý. Test dùng `componentRef.setInput` giúp mô phỏng quá trình Angular nhận input từ cha.

## 11. Parent Signal → child OnPush: kiểm thử qua boundary

Một bug khác chỉ xuất hiện khi **parent truyền object** cho child OnPush. Nếu parent mutate object giữ nguyên reference, child có thể không nhận notification cần thiết. Với Signal ở parent, phép mutate trực tiếp còn **không thông báo Signal đã thay**.

### 11.1. Component con nhận object

```ts
// product-tile.component.ts
import {
  ChangeDetectionStrategy, Component, input
} from '@angular/core';

export interface Product {
  readonly id: string;
  readonly title: string;
}

@Component({
  standalone: true,
  selector: 'app-product-tile',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <span data-testid="product-title">{{ product().title }}</span>
  `
})
export class ProductTileComponent {
  readonly product = input.required<Product>();
}
```

### 11.2. Parent giữ product bằng writable Signal

```ts
// product-host.component.ts
import {
  ChangeDetectionStrategy, Component, signal
} from '@angular/core';
import { ProductTileComponent, Product } from './product-tile.component';

@Component({
  standalone: true,
  selector: 'app-product-host',
  imports: [ProductTileComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <app-product-tile [product]="product()" />
  `
})
export class ProductHostComponent {
  readonly product = signal<Product>({
    id: 'p-1',
    title: 'Tiêu đề A'
  });

  updateImmutable(title: string): void {
    this.product.update(current => ({ ...current, title }));
  }

  mutateUnsafe(title: string): void {
    (this.product() as { id: string; title: string }).title = title;
  }
}
```

### 11.3. Test immutable update truyền qua binding

```ts
// product-host.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { ProductHostComponent } from './product-host.component';

it('parent Signal đổi reference → OnPush child render title mới', async () => {
  TestBed.configureTestingModule({
    imports: [ProductHostComponent]
  });
  const fixture = TestBed.createComponent(ProductHostComponent);
  fixture.detectChanges();

  const title = () => fixture.nativeElement
    .querySelector('[data-testid="product-title"]')
    .textContent.trim();

  expect(title()).toBe('Tiêu đề A');
  fixture.componentInstance.updateImmutable('Tiêu đề B');
  await fixture.whenStable();

  expect(title()).toBe('Tiêu đề B');
});
```

Test này đi qua **hai boundary**: parent Signal báo đổi, Angular chạy parent template binding, child nhận object reference mới và render lại. Nó mạnh hơn test chỉ đọc `host.product().title`.

### 11.4. Test mutation sai và phân tích

```ts
it('mutate object tại chỗ không đảm bảo child cập nhật', async () => {
  TestBed.configureTestingModule({
    imports: [ProductHostComponent]
  });
  const fixture = TestBed.createComponent(ProductHostComponent);
  fixture.detectChanges();

  const title = () => fixture.nativeElement
    .querySelector('[data-testid="product-title"]')
    .textContent.trim();

  fixture.componentInstance.mutateUnsafe('Tiêu đề B');
  expect(fixture.componentInstance.product().title)
    .toBe('Tiêu đề B');

  await fixture.whenStable();
  expect(title()).toBe('Tiêu đề A');
});
```

Trong ví dụ, mutation không tạo Signal notification, cũng không cung cấp input reference mới. Do đó **không có update được schedule chỉ nhờ mutation đó**. Nếu test ép một lượt detectChanges hoặc xảy ra event khác, Angular có thể đọc object đã mutate và **một số DOM cập nhật tình cờ**. Vì vậy điều cần kiểm chứng là *notification và owner*, không phải “mutate thì tuyệt đối không bao giờ hiện”.

## 12. Zoneless change detection: cấu hình và bài test riêng

Ở những phiên bản Angular hỗ trợ API `provideZonelessChangeDetection`, ứng dụng có thể chạy change detection không dựa vào Zone.js để theo dõi mọi async callback. Khi đó, **Signal được template đọc**, `markForCheck`, Angular input updates và template events trở thành những notification quan trọng.

### 12.1. TestBed cung cấp chế độ zoneless

```ts
// quantity-zoneless.spec.ts
import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { QuantityCounterComponent } from './quantity-counter.component';

describe('QuantityCounterComponent: zoneless scheduling', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [QuantityCounterComponent],
      providers: [provideZonelessChangeDetection()]
    });
  });

  it('Signal template dependency cập nhật view', async () => {
    const fixture =
      TestBed.createComponent(QuantityCounterComponent);
    fixture.detectChanges();

    const quantity = () => fixture.nativeElement
      .querySelector('[data-testid="quantity"]')
      .textContent.trim();

    expect(quantity()).toBe('0');
    fixture.componentInstance.quantity.set(9);
    await fixture.whenStable();

    expect(quantity()).toBe('9');
  });
});
```

**Vấn đề tương thích:** import `provideZonelessChangeDetection` phải tồn tại và tương thích với phiên bản Angular/test environment của dự án; một số phiên bản cũ dùng API thực nghiệm hoặc cách bootstrap khác. Nếu dự án chưa hỗ trợ API, không tự thêm provider rồi kết luận runtime đã chuyển sang zoneless. Test phải chạy trong đúng cấu hình thực.

### 12.2. Test plain field thiếu notification ở zoneless

```ts
// plain-zoneless.spec.ts
import { provideZonelessChangeDetection } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { PlainOnPushComponent } from './plain-on-push.component';

it('plain field không mark thì view không tự schedule', async () => {
  TestBed.configureTestingModule({
    imports: [PlainOnPushComponent],
    providers: [provideZonelessChangeDetection()]
  });
  const fixture = TestBed.createComponent(PlainOnPushComponent);
  fixture.detectChanges();

  const message = () => fixture.nativeElement
    .querySelector('[data-testid="message"]')
    .textContent.trim();

  fixture.componentInstance.setWithoutNotification('Mới');
  await fixture.whenStable();
  expect(message()).toBe('Cũ');

  fixture.componentInstance.setAndMark('Mới');
  await fixture.whenStable();
  expect(message()).toBe('Mới');
});
```

Ở phần sau, một callback HTTP có thể chạy ngoài context mà Zone từng theo dõi. Với zoneless, **thay property thường mà không mark** dễ làm view đứng yên. Sửa bằng Signal được template đọc, `AsyncPipe` hoặc `markForCheck` theo ownership — không sửa bằng `fixture.detectChanges()` ở test rồi để code production thiếu trigger.

### 12.3. Bảng so sánh hành vi test

| Thao tác | Chạy manual `detectChanges()` | Zoneless auto scheduling |
| --- | --- | --- |
| `signal.set` đã có template dependency | DOM cập nhật khi check | Angular được thông báo, có thể schedule check. |
| Gán plain field Default | DOM đọc field mới khi được check | Chưa chắc schedule nếu không có notification. |
| Gán plain field OnPush | Test ép check có thể hiện giá trị mới | Không có lý do auto check nếu thiếu trigger. |
| `cdr.markForCheck()` | View cần check ở lượt phù hợp | Là một notification rõ cho scheduler. |
| `fixture.componentRef.setInput` | Input mới khi check | Angular đánh dấu input/view; có thể schedule. |
| Template click event | Test sự kiện và DOM khi render | Event listener Angular là notification. |
| `AsyncPipe` nhận emission | View render khi check | AsyncPipe marks view for check. |
| Subscription thủ công chỉ gán plain field | Ép check có thể thấy mới | Cần chuyển sang Signal/AsyncPipe/markForCheck. |

### 12.4. Không dùng bảng này để đo số CD cycles

Một Signal update có thể được **coalesced** với các notifications khác. Angular có thể thay đổi chi tiết scheduling/đánh dấu view giữa các phiên bản. Vì vậy test khuyến nghị assert **DOM cuối sau khi fixture ổn định**, không đo “chính xác một lần gọi CD” nếu yêu cầu bài toán chỉ là view cuối đúng.

## 13. `AsyncPipe` và Observable emission: Angular tự mark view

Trong Angular Reactive Programming, dữ liệu đến từ HTTP, Subject, websocket hoặc NgRx selector có thể đang ở dạng Observable. Với component OnPush, `AsyncPipe` là cách để template subscribe và thông báo Angular khi có giá trị mới.

### 13.1. Component OnPush dùng AsyncPipe

```ts
// async-label.component.ts
import {
  ChangeDetectionStrategy, Component
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Subject } from 'rxjs';

@Component({
  selector: 'app-async-label',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p data-testid="label">{{ label$ | async }}</p>
  `
})
export class AsyncLabelComponent {
  readonly label$ = new Subject<string>();

  send(label: string): void {
    this.label$.next(label);
  }
}
```

### 13.2. Test emission làm DOM OnPush cập nhật

```ts
// async-label.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { AsyncLabelComponent } from './async-label.component';

it('AsyncPipe nhận emission và schedule view update', async () => {
  TestBed.configureTestingModule({
    imports: [AsyncLabelComponent]
  });
  const fixture = TestBed.createComponent(AsyncLabelComponent);
  fixture.detectChanges(); // AsyncPipe subscribe lần đầu.

  const label = () => fixture.nativeElement
    .querySelector('[data-testid="label"]')
    .textContent.trim();

  fixture.componentInstance.send('Bản mới');
  await fixture.whenStable();

  expect(label()).toBe('Bản mới');
});
```

**Hai điều kiện quan trọng:** (1) phải render ban đầu để `AsyncPipe` được tạo/subscribed; (2) sau emission phải chờ Angular có lượt CD phù hợp rồi assert DOM. Nếu gọi `Subject.next` **trước khi template subscribe**, một `Subject` thường không replay giá trị cũ.

### 13.3. Vì sao gán plain field trong subscribe thủ công khác AsyncPipe?

```ts
// Anti-pattern trong OnPush/zoneless:
source$.subscribe(value => {
  this.label = value; // Không mark view và thiếu teardown.
});
```

Hướng xử lý có hợp đồng rõ:

- Đưa `source$` thẳng ra template với `AsyncPipe`.
- Chuyển nguồn sang Signal qua `toSignal` và đọc Signal trong template.
- Nếu phải giữ property thường, gọi `ChangeDetectorRef.markForCheck` trong subscription và có teardown `takeUntilDestroyed`.

Đừng khắc phục bằng cách test gọi `fixture.detectChanges()` rồi bỏ qua việc production component không thông báo Angular.

## 14. `toSignal`: Observable → Signal và test teardown

`toSignal` tạo một Signal từ Observable. Khi Signal kết quả được **đọc trong template OnPush**, emissions cập nhật Signal và thông báo view cần được kiểm tra. Ngoài giá trị DOM, cần test **subscription không sống lâu hơn component**.

### 14.1. Token mô phỏng nguồn RxJS ngoài component

```ts
// stream-label.component.ts
import {
  ChangeDetectionStrategy, Component,
  InjectionToken, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';

export const LABEL_STREAM =
  new InjectionToken<Observable<string>>('LABEL_STREAM');

@Component({
  selector: 'app-stream-label',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <span data-testid="stream-label">{{ label() }}</span>
  `
})
export class StreamLabelComponent {
  readonly label = toSignal(
    inject(LABEL_STREAM),
    { initialValue: 'Chưa có dữ liệu' }
  );
}
```

`toSignal` được gọi trong **injection context** của component và mặc định quản lý subscription dựa vào lifecycle context đó. Không cần gọi `subscribe` thủ công nữa. Nếu muốn cung cấp `requireSync:true`, nguồn phải bảo đảm phát giá trị đồng bộ ngay khi subscribe; ví dụ Subject chưa có value **không phù hợp** với giả định đó.

### 14.2. Test DOM và subscription ownership

```ts
// stream-label.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { Observable, Subject } from 'rxjs';
import {
  LABEL_STREAM, StreamLabelComponent
} from './stream-label.component';

it('toSignal cập nhật DOM và tự unsubscribe khi component destroy', async () => {
  const subject = new Subject<string>();
  let activeSubscriptions = 0;

  const source$ = new Observable<string>(subscriber => {
    activeSubscriptions += 1;
    const inner = subject.subscribe(subscriber);
    return () => {
      inner.unsubscribe();
      activeSubscriptions -= 1;
    };
  });

  TestBed.configureTestingModule({
    imports: [StreamLabelComponent],
    providers: [
      { provide: LABEL_STREAM, useValue: source$ }
    ]
  });

  const fixture = TestBed.createComponent(StreamLabelComponent);
  fixture.detectChanges();

  const text = () => fixture.nativeElement
    .querySelector('[data-testid="stream-label"]')
    .textContent.trim();

  expect(activeSubscriptions).toBe(1);
  expect(text()).toBe('Chưa có dữ liệu');

  subject.next('Dữ liệu từ RxJS');
  await fixture.whenStable();
  expect(text()).toBe('Dữ liệu từ RxJS');

  fixture.destroy();
  expect(activeSubscriptions).toBe(0);

  subject.next('Không còn consumer');
  subject.complete();
});
```

Test này xác minh **ba hợp đồng độc lập**: subscription đã được tạo, Observable emission làm DOM thay đổi, và subscription bị dọn khi component injector bị hủy. Không cần đọc những property nội bộ như `Subject.observers` để đếm subscriber.

### 14.3. `toSignal` không đồng nghĩa request thành công

Nếu source$ là GET HTTP và chưa có emission, `initialValue` chỉ là giá trị **placeholder**, không phải data đã được server xác nhận. Nếu source error mà không được xử lý, đọc Signal có thể phát error. Với read model nghiệp vụ, nên map Observable thành trạng thái typed như `loading/success/error` hoặc xử lý lỗi trong pipeline trước `toSignal`.

```ts
// Fragment: state discriminated union cho HTTP.
type Result<T> =
  | { kind: 'loading' }
  | { kind: 'success'; value: T }
  | { kind: 'error'; message: string };
```

Test phải chứng minh **status render đúng**, không chỉ khẳng định `toSignal` có giá trị không phải undefined.

## 15. Computed được template đọc có dependency động

`computed` chỉ theo dõi các Signals thật sự được đọc trong lần tính. Khi template dùng `@if`, **nhánh không render** có thể ngừng đọc Signal ở trong đó. Không nên test bằng cách luôn kỳ vọng mọi Signal làm toàn bộ DOM cập nhật.

### 15.1. Component ẩn/hiện giá trị dẫn xuất

```ts
// details-panel.component.ts
import {
  ChangeDetectionStrategy, Component,
  computed, signal
} from '@angular/core';

@Component({
  selector: 'app-details-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="toggle()">Chi tiết</button>
    @if (showDetails()) {
      <output data-testid="total">{{ formattedTotal() }}</output>
    } @else {
      <span data-testid="hidden">Đã ẩn</span>
    }
  `
})
export class DetailsPanelComponent {
  readonly showDetails = signal(false);
  readonly quantity = signal(2);
  readonly unitPrice = signal(10_000);
  readonly formattedTotal = computed(() =>
    (this.quantity() * this.unitPrice()).toLocaleString('vi-VN')
  );

  toggle(): void {
    this.showDetails.update(value => !value);
  }
}
```

### 15.2. Test hiển thị lại phản ánh giá trị mới nhất

```ts
// details-panel.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { DetailsPanelComponent } from './details-panel.component';

it('computed hiển thị mới khi nhánh được mở trở lại', async () => {
  TestBed.configureTestingModule({
    imports: [DetailsPanelComponent]
  });
  const fixture = TestBed.createComponent(DetailsPanelComponent);
  fixture.detectChanges();
  const host: HTMLElement = fixture.nativeElement;

  expect(host.querySelector('[data-testid="total"]')).toBeNull();

  fixture.componentInstance.unitPrice.set(20_000);
  await fixture.whenStable();
  expect(host.querySelector('[data-testid="total"]')).toBeNull();

  fixture.componentInstance.toggle();
  await fixture.whenStable();

  const total = host.querySelector('[data-testid="total"]')
    ?.textContent?.trim();
  expect(total).toBe((40_000).toLocaleString('vi-VN'));
});
```

Test tập trung vào kết quả visible: khi nhánh được mở, computed đọc `quantity()` và `unitPrice()` hiện hành nên hiển thị đúng. Không yêu cầu Angular thực hiện một số lần đánh giá computed cố định trong khi nhánh bị ẩn.

### 15.3. Không mutate state trong computed

```ts
// Anti-pattern: derived calculation lại ghi vào source.
const total = computed(() => {
  if (quantity() > 10) {
    quantity.set(10); // Sai trách nhiệm của computed.
  }
  return quantity() * unitPrice();
});
```

`computed` cần là phép dẫn xuất thuần. Việc thay state trong computed vừa khó test vừa có thể tạo vòng lặp/re-entrancy. Command/validation thuộc method; derived value thuộc computed; side effect có lifecycle riêng.

## 16. `effect` và scheduling: không coi side effect là render đồng bộ

Angular `effect` có vòng đời và lịch thực thi riêng; không nên giả định callback effect đã chạy xong ngay sau `signal.set(...)`. Với component effects, việc thực thi gắn với quá trình đồng bộ/change detection của Angular; với các trường hợp khác, scheduling có thể khác tùy phiên bản/runtime. Vì vậy test nên **chờ khi ổn định** và kiểm tra một hợp đồng quan sát được.

### 16.1. Effect ví dụ ghi log ngoài view

```ts
// effect-audit.component.ts
import {
  ChangeDetectionStrategy, Component,
  Injectable, effect, inject, signal
} from '@angular/core';

@Injectable()
export class AuditRecorder {
  readonly seen: number[] = [];
  readonly cleaned: number[] = [];

  record(value: number): void {
    this.seen.push(value);
  }

  cleanup(value: number): void {
    this.cleaned.push(value);
  }
}

@Component({
  standalone: true,
  selector: 'app-effect-audit',
  providers: [AuditRecorder],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span>{{ count() }}</span>`
})
export class EffectAuditComponent {
  readonly count = signal(0);
  private readonly recorder = inject(AuditRecorder);

  constructor() {
    effect(onCleanup => {
      const value = this.count();
      this.recorder.record(value);
      onCleanup(() => this.recorder.cleanup(value));
    });
  }
}
```

### 16.2. Test effect qua ngữ nghĩa lifecycle

```ts
// effect-audit.component.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  AuditRecorder, EffectAuditComponent
} from './effect-audit.component';

it('effect chạy theo thay đổi và cleanup khi owner destroy', async () => {
  TestBed.configureTestingModule({
    imports: [EffectAuditComponent]
  });
  const fixture = TestBed.createComponent(EffectAuditComponent);
  const recorder =
    fixture.debugElement.injector.get(AuditRecorder);

  fixture.detectChanges();
  await fixture.whenStable();
  expect(recorder.seen).toContain(0);

  fixture.componentInstance.count.set(1);
  await fixture.whenStable();
  expect(recorder.seen[recorder.seen.length - 1]).toBe(1);

  fixture.destroy();
  expect(recorder.cleaned).toContain(1);
});
```

Test này không kỳ vọng một sequence fixed-length trong mọi cấu hình scheduling; nó kiểm tra effect đã quan sát state mới và cleanup được gọi khi owner destroy. Nếu ứng dụng cần không bỏ bất kỳ **event** nào, chỉ dùng effect đọc Signal snapshot có thể không phải đúng abstraction; hãy giữ event stream/command queue riêng.

### 16.3. Không dùng effect để đồng bộ một derived field với template

```ts
// Anti-pattern: ghi derived value sang Signal thứ hai.
effect(() => {
  doneCount.set(tasks().filter(task => task.done).length);
});
```

Giá trị `doneCount` ở đây phải dùng `computed` thay vì effect. Ngoài việc tạo hai nguồn sự thật, test sẽ chịu thêm một lượt scheduling bất đồng bộ không cần thiết, khiến DOM có thể trải qua trạng thái trung gian.

## 17. View bị detach: Signal vẫn đúng nhưng DOM có thể đứng yên

`ChangeDetectorRef.detach()` đưa view ra khỏi cây change detection thông thường. Dù template có đọc Signal và Signal thay đổi, Angular không tự kiểm tra một view đang **detached**. Đây là trường hợp rõ ràng nhất để thấy **Signal notification khác với DOM render**.

### 17.1. Component quản lý detachment

```ts
// detached-counter.component.ts
import {
  ChangeDetectionStrategy, ChangeDetectorRef,
  Component, inject, signal
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-detached-counter',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <output data-testid="detached-count">{{ count() }}</output>
  `
})
export class DetachedCounterComponent {
  readonly count = signal(0);
  private readonly cdr = inject(ChangeDetectorRef);

  detach(): void {
    this.cdr.detach();
  }

  checkLocally(): void {
    this.cdr.detectChanges();
  }

  reattach(): void {
    this.cdr.reattach();
    this.cdr.markForCheck();
  }
}
```

### 17.2. Test detached view và local check

```ts
// detached-counter.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { DetachedCounterComponent } from './detached-counter.component';

it('detached view cần local check hoặc reattach để render', async () => {
  TestBed.configureTestingModule({
    imports: [DetachedCounterComponent]
  });
  const fixture = TestBed.createComponent(DetachedCounterComponent);
  fixture.detectChanges();

  const count = () => fixture.nativeElement
    .querySelector('[data-testid="detached-count"]')
    .textContent.trim();

  const component = fixture.componentInstance;
  expect(count()).toBe('0');

  component.detach();
  component.count.set(1);
  await fixture.whenStable();

  expect(component.count()).toBe(1);
  expect(count()).toBe('0'); // View bị tách chưa render lại.

  component.checkLocally();
  expect(count()).toBe('1');

  component.reattach();
  component.count.set(2);
  await fixture.whenStable();
  expect(count()).toBe('2');
});
```

`detectChanges` trên `ChangeDetectorRef` của chính view đã detach có thể được sử dụng để **local check**, khác với việc đợi một lượt global CD đi qua cây. Khi test detached component, phải xác định rõ đang yêu cầu manual local render hay auto-render sau reattach.

### 17.3. Phân biệt detach với component bị destroy

- **Detach:** instance vẫn tồn tại, Signals và subscriptions có thể tiếp tục đổi; view không tham gia check thông thường.
- **Destroy:** owner/injector bị hủy; Effects/subscriptions gắn với DestroyRef có thể cleanup, và không còn view để render.

Đừng dùng `detach` như một cơ chế tự động ngắt HTTP. Nếu muốn ngừng load khi component bị ẩn, cần chính sách data ownership hoặc cancellation riêng.

## 18. NgRx Store `selectSignal` và SignalStore: kiểm thử DOM thay vì chỉ selector

Trong hệ sinh thái NgRx, một read model cũng có thể là Signal được dẫn xuất từ global Store hoặc SignalStore. Cách kiểm tra DOM vẫn giữ nguyên: **state transition → Signal notification → scheduled CD → DOM**.

### 18.1. Ví dụ NgRx Store với `selectSignal`

```ts
// cart.models.ts
export interface CartState {
  readonly count: number;
}

export interface AppState {
  readonly cart: CartState;
}
```

```ts
// cart.state.ts
import {
  createAction, createReducer, createSelector, on
} from '@ngrx/store';
import { AppState, CartState } from './cart.models';

export const addItem = createAction('[Cart] Add Item');

const initialCart: CartState = { count: 0 };
export const cartReducer = createReducer(
  initialCart,
  on(addItem, state => ({
    ...state,
    count: state.count + 1
  }))
);

export const selectCartCount = createSelector(
  (state: AppState) => state.cart,
  cart => cart.count
);
```

```ts
// cart-count.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import { addItem, selectCartCount } from './cart.state';
import { AppState } from './cart.models';

@Component({
  standalone: true,
  selector: 'app-cart-count',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <output data-testid="cart-count">{{ count() }}</output>
    <button type="button" (click)="add()">Thêm</button>
  `
})
export class CartCountComponent {
  private readonly store: Store<AppState> = inject(Store);
  readonly count = this.store.selectSignal(selectCartCount);

  add(): void {
    this.store.dispatch(addItem());
  }
}
```

### 18.2. Integration test NgRx Store → Signal → OnPush DOM

```ts
// cart-count.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideStore } from '@ngrx/store';
import { CartCountComponent } from './cart-count.component';
import { addItem, cartReducer } from './cart.state';
import { AppState } from './cart.models';
import { Store } from '@ngrx/store';

it('NgRx action cập nhật Signal và OnPush DOM', async () => {
  TestBed.configureTestingModule({
    imports: [CartCountComponent],
    providers: [provideStore({ cart: cartReducer })]
  });

  const fixture = TestBed.createComponent(CartCountComponent);
  const store: Store<AppState> = TestBed.inject(Store);
  fixture.detectChanges();

  const count = () => fixture.nativeElement
    .querySelector('[data-testid="cart-count"]')
    .textContent.trim();
  expect(count()).toBe('0');

  store.dispatch(addItem());
  await fixture.whenStable();
  expect(count()).toBe('1');
});
```

Test này chứng minh **tích hợp giữa reducer, selector Signal và template OnPush**. Nó không chứng minh HTTP Effects hay backend, vì ví dụ không có request. Nếu chỉ test `selectCartCount.projector(...)` hoặc state.reducer, bạn chưa xác minh binding trong template.

### 18.3. NgRx SignalStore cũng dùng cùng nguyên tắc

```ts
// visit-counter.store.ts
import {
  patchState, signalStore,
  withMethods, withState
} from '@ngrx/signals';

export const VisitCounterStore = signalStore(
  withState({ count: 0 }),
  withMethods(store => ({
    increment(): void {
      patchState(store, state => ({ count: state.count + 1 }));
    }
  }))
);
```

```ts
// visit-counter.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { VisitCounterStore } from './visit-counter.store';

@Component({
  standalone: true,
  selector: 'app-visit-counter',
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [VisitCounterStore],
  template: `
    <span data-testid="visits">{{ store.count() }}</span>
    <button (click)="store.increment()">Tăng</button>
  `
})
export class VisitCounterComponent {
  readonly store = inject(VisitCounterStore);
}
```

```ts
// visit-counter.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { VisitCounterComponent } from './visit-counter.component';

it('SignalStore method update phản ánh lên DOM', async () => {
  TestBed.configureTestingModule({
    imports: [VisitCounterComponent]
  });
  const fixture = TestBed.createComponent(VisitCounterComponent);
  fixture.detectChanges();

  fixture.componentInstance.store.increment();
  await fixture.whenStable();

  const visits = fixture.nativeElement
    .querySelector('[data-testid="visits"]')
    .textContent.trim();
  expect(visits).toBe('1');
});
```

Với **ComponentStore**, nếu dùng `select$ | async` thì nên test theo mẫu `AsyncPipe` ở mục 13. Nếu dùng phiên bản có `selectSignal`, kiểm tra template như NgRx Store ở mục này. **Không nên tạo thêm một writable Signal bản sao toàn bộ selector state** chỉ để test template dễ hơn.

## 19. Async state, loading/error và thời điểm render

Một màn hình thực tế thường nhận dữ liệu từ GET. Phải phân biệt:

```text
idle
  │ request
  ▼
loading
  ├─ HTTP success → success(data)
  └─ HTTP error   → error(message)

loading A ── request B ──► loading B
                           └─ chỉ result đúng B được áp dụng
```

**Test view không thể chỉ kiểm tra final success.** Người dùng còn cần nhìn thấy loading/error phù hợp và không bị result của request cũ ghi đè.

### 19.1. Component Signals + HttpClient latest-only

```ts
// search-status.component.ts
import {
  ChangeDetectionStrategy, Component,
  DestroyRef, inject, signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EMPTY, Subject, catchError, switchMap, tap
} from 'rxjs';

type RequestState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; names: readonly string[] }
  | { kind: 'error'; query: string };

@Component({
  standalone: true,
  selector: 'app-search-status',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @switch (state().kind) {
      @case ('idle') {
        <p data-testid="state">Chưa tìm</p>
      }
      @case ('loading') {
        <p data-testid="state">Đang tìm</p>
      }
      @case ('success') {
        <p data-testid="state">Có kết quả</p>
      }
      @case ('error') {
        <p data-testid="state">Lỗi tải</p>
      }
    }
  `
})
export class SearchStatusComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly queries$ = new Subject<string>();

  readonly state = signal<RequestState>({ kind: 'idle' });

  constructor() {
    this.queries$.pipe(
      tap(query => this.state.set({ kind: 'loading', query })),
      switchMap(query => this.http.get<readonly string[]>(
        '/api/search',
        { params: { q: query } }
      ).pipe(
        tap(names => this.state.set({
          kind: 'success', query, names
        })),
        catchError(() => {
          this.state.set({ kind: 'error', query });
          return EMPTY;
        })
      )),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe();
  }

  search(query: string): void {
    this.queries$.next(query);
  }
}
```

Đây là ví dụ tối giản về **một nguồn state discriminated union**. Không lưu thêm `isLoading` boolean writable: view đọc `state().kind`. `switchMap` dùng cho GET latest-only; `catchError` trong inner giữ pipeline sống sau lỗi.

### 19.2. Test loading, success và cancellation

```ts
// search-status.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { SearchStatusComponent } from './search-status.component';

it('OnPush view theo loading và result của query mới', async () => {
  TestBed.configureTestingModule({
    imports: [SearchStatusComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });
  const fixture = TestBed.createComponent(SearchStatusComponent);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  const label = () => fixture.nativeElement
    .querySelector('[data-testid="state"]')
    .textContent.trim();
  expect(label()).toBe('Chưa tìm');

  fixture.componentInstance.search('a');
  const first = http.expectOne(req =>
    req.url === '/api/search' && req.params.get('q') === 'a'
  );
  await fixture.whenStable();
  expect(label()).toBe('Đang tìm');

  fixture.componentInstance.search('ab');
  expect(first.cancelled).toBeTrue();
  const second = http.expectOne(req =>
    req.url === '/api/search' && req.params.get('q') === 'ab'
  );
  second.flush(['Bàn']);

  await fixture.whenStable();
  expect(label()).toBe('Có kết quả');
  expect(fixture.componentInstance.state()).toEqual({
    kind: 'success', query: 'ab', names: ['Bàn']
  });
  http.verify({ ignoreCancelled: true });
});
```

Trong test này, `HttpTestingController.flush` phát response một cách kiểm soát, còn `whenStable()` giúp DOM render state mới. `first.cancelled` cho biết client đã unsubscribe GET cũ; nó **không chứng minh server chưa nhận GET a**.

### 19.3. Test failure và phục hồi

```ts
it('HTTP lỗi render error và request sau vẫn chạy', async () => {
  TestBed.configureTestingModule({
    imports: [SearchStatusComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });
  const fixture = TestBed.createComponent(SearchStatusComponent);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  fixture.componentInstance.search('broken');
  http.expectOne('/api/search?q=broken').flush('Unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });
  await fixture.whenStable();
  expect(fixture.nativeElement.textContent).toContain('Lỗi tải');

  fixture.componentInstance.search('retry');
  http.expectOne('/api/search?q=retry').flush(['Đã tải lại']);
  await fixture.whenStable();
  expect(fixture.nativeElement.textContent).toContain('Có kết quả');

  http.verify();
});
```

Tách test **HTTP state machine** và test **DOM render** giúp phát hiện lỗi thuộc cả hai tầng. Test chỉ assert `state().kind=== 'success'` sẽ bỏ sót việc template @switch bị viết nhầm, còn test chỉ assert “Có kết quả” cuối cùng không chứng minh trạng thái loading và retry.

## 20. Case study: dashboard đúng state nhưng view không đổi

Giả sử một dashboard có component OnPush:

- Tổng số task lấy từ NgRx selector.
- Kết quả tìm kiếm lấy từ một HTTP Observable.
- Bộ lọc hiển thị là một local Signal.
- Màn hình có thể chạy trong cấu hình zoneless.

Một bug được báo: **“Sau khi tải xong, console cho thấy list mới, nhưng màn hình vẫn hiển thị list cũ. Chỉ khi click sang tab khác rồi quay lại mới thấy dữ liệu mới.”**

### 20.1. Phân tích theo bốn tầng

```text
HTTP 200, Observable phát dữ liệu       [Đã xảy ra]
               │
               ▼
Component gán plain field              [Có thể xảy ra]
               │
               ▼
Angular nhận notification?             [Chưa chắc]
               │
               ▼
OnPush view được check?                [Chưa chắc]
               │
               ▼
DOM đã render giá trị mới?              [Có thể chưa]
```

Nếu code là:

```ts
// Ví dụ lỗi: plain field được ghi trong subscribe.
this.api.load().subscribe(tasks => {
  this.tasks = tasks;
});
```

test chỉ chạy:

```ts
apiResponse$.next(tasks);
expect(component.tasks).toEqual(tasks);
fixture.detectChanges();
expect(textInDOM()).toContain('Task mới');
```

có thể **pass** mặc dù production thiếu notification. Bởi vì test đã ép Angular check view sau khi gán field.

### 20.2. Ba hướng sửa đúng và test tương ứng

**Cách A — nguồn đọc ở template bằng AsyncPipe:**

```ts
readonly tasks$ = this.api.load();
// Template: @for (task of (tasks$ | async) ?? []; track task.id) { ... }
```

Test: `HttpTestingController.flush` response, `await fixture.whenStable()`, đọc DOM mà không ép `detectChanges` sau emission.

**Cách B — chuyển Observable thành Signal:**

```ts
readonly tasks = toSignal(
  this.api.load(),
  { initialValue: [] as readonly Task[] }
);
// Template đọc tasks().
```

Test: response → Signal state đúng → `whenStable` → DOM đúng; destroy fixture → subscription được dọn. Khai báo `toSignal` trong injection context, và chuẩn hóa trạng thái lỗi/loading nếu cần.

**Cách C — dùng markForCheck cho plain field:**

```ts
this.api.load().pipe(
  takeUntilDestroyed(this.destroyRef)
).subscribe(tasks => {
  this.tasks = tasks;
  this.cdr.markForCheck();
});
```

Test: response → plain field đổi → `whenStable` → DOM cập nhật, không gọi detectChanges thủ công. Cách này hợp lệ nhưng có thêm trách nhiệm teardown; hai cách A/B thường dễ kiểm soát hơn với read model.

### 20.3. Một timeline test hoàn chỉnh

| Mốc | Sự kiện | Assertion |
| --- | --- | --- |
| t0 | Tạo fixture, render ban đầu | DOM có empty/loading đúng. |
| t1 | Dispatch action/nhấn button tải | State loading, DOM loading sau stable. |
| t2 | GET A chưa trả | Không hiện dữ liệu A chưa nhận. |
| t3 | Đổi filter hoặc query B | GET A bị hủy nếu latest-only. |
| t4 | GET B trả | State success đúng B, DOM B sau stable. |
| t5 | Toggle local Signal | Computed và DOM danh sách lọc tương ứng. |
| t6 | Same reference mutation thử nghiệm | Không coi đây là Signal notification. |
| t7 | Component destroy | HTTP/subscriptions do component sở hữu cleanup. |

Test **state và DOM sau mỗi mốc** để biết lỗi xảy ra ở source, notification, scheduling hay template.

### 20.4. Không quên quyền truy cập và scope

Nếu query B thuộc workspace/tenant khác, dữ liệu A có thể cần được xóa ngay thay vì giữ stale cache. Client `switchMap` hủy GET A nhưng không thay thế backend authorization. NgRx Store/SignalStore/Signals chỉ phản ánh **dữ liệu đã nhận và policy của client**, không chứng minh quyền truy cập server.

## 21. Test matrix và lỗi chẩn đoán

### 21.1. Ma trận cấu hình change detection

| Bối cảnh | Nguồn thay đổi | Lựa chọn test chính | Kết quả mong đợi |
| --- | --- | --- | --- |
| Default | Plain field | `detectChanges()` sau gán | View render giá trị mới khi check. |
| OnPush | Signal đọc trong template | `set` → `whenStable` | DOM đổi qua scheduling Angular. |
| OnPush | Plain field không mark | Gán → `whenStable` trong zoneless | DOM chưa đổi khi không có trigger khác. |
| OnPush | Plain field có `markForCheck` | Gán+mark → `whenStable` | DOM đổi. |
| OnPush | `input.required` | `componentRef.setInput` → stable | Child render input mới. |
| Parent+child OnPush | Parent Signal new object | Immutable update → stable | Child render object mới. |
| Parent+child OnPush | Mutate object tại chỗ | Mutate → stable, không ép check | Không có notification đáng tin. |
| OnPush | `AsyncPipe` emission | `Subject.next` → stable | DOM đổi. |
| OnPush | `toSignal` emission | `Subject.next` → stable | Signal và DOM đổi; destroy cleanup. |
| OnPush | `computed` hidden branch | Set dependency → bật branch | Render giá trị mới nhất. |
| Detached view | `signal.set` | Stable, rồi local check | Trước local check DOM có thể cũ. |
| Zoneless | Plain field async callback | Không mark | Không có cam kết auto render. |
| Zoneless | Template Signal notification | Set → stable | Auto render theo Angular scheduler. |
| NgRx | `store.dispatch` → `selectSignal` | Dispatch → stable | DOM phản ánh selector mới. |
| HTTP | `switchMap` request replacement | HttpTestingController | GET cũ canceled, DOM mới đúng. |

### 21.2. Triệu chứng thường gặp và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| `quantity()` đúng nhưng DOM vẫn cũ ngay sau set | Chưa có lượt change detection. | Chờ `whenStable` hoặc test render thủ công rõ mục tiêu. |
| Test pass nhưng production OnPush zoneless không đổi | Test luôn ép `fixture.detectChanges()`. | Viết test auto scheduling không ép CD sau thay state. |
| Màn hình chỉ cập nhật sau click khác | Plain field async update không mark, thiếu template Signal dependency. | Dùng Signal/AsyncPipe/markForCheck đúng owner. |
| Parent state đổi nhưng child OnPush không đổi | Mutate object giữ reference cũ. | Immutable update hoặc `ComponentRef.setInput`. |
| Count trong computed đúng nhưng template sai | Sai binding hoặc nhánh template. | Assert DOM thật, không chỉ computed(). |
| `@if` vừa mở thấy dữ liệu cũ | Computed chụp snapshot ngoài callback. | Đọc Signals bên trong `computed`. |
| Signal `set(newObject)` mà không có notification | Comparator `equal` tùy chỉnh coi bằng nhau. | Test equality policy với hai input. |
| `input.required` làm test throw | Chưa set input trước render đầu. | `componentRef.setInput` rồi `detectChanges`. |
| Test luôn cần `tick(0)` mới pass | Không hiểu scheduler/fixture stability. | Dùng `whenStable` cho Angular notifications, kiểm tra nguồn async thật. |
| `whenStable` resolve nhưng DOM không đổi | Không có scheduled Angular change detection hoặc view bị detach. | Kiểm tra trigger, CD strategy, detached state. |
| Zoneless không thấy update từ Promise | Gán plain field không thông báo. | Signal/AsyncPipe/markForCheck. |
| OnPush có `AsyncPipe` nhưng không thấy emission | `Subject.next` trước khi AsyncPipe subscribe. | Render ban đầu trước next, hoặc dùng replaying source có contract. |
| `toSignal` giữ subscription sau khi rời route | toSignal được tạo ở root owner hoặc manualCleanup/lifetime sai. | Kiểm tra DestroyRef/injector owner, test teardown. |
| RxJS GET A ghi đè kết quả B | Không hủy request cũ/guard request. | `switchMap` latest-only, test `cancelled` và DOM. |
| API lỗi nhưng DOM vẫn loading | Thiếu error transition hoặc outer stream đã chết. | Catch trong inner, state union, HTTP 503 test. |
| View bị detach không render Signal mới | `cdr.detach()`. | Local `cdr.detectChanges()` hoặc `reattach()`. |
| Tests flaky khi dùng `setTimeout` thật | Đồng hồ phụ thuộc CI load. | Fake clock/HttpTestingController/controlled Subject. |
| Test chỉ spy `markForCheck` nhưng UI sai | Có notify nhưng binding/template sai. | Assert DOM sau stable. |
| NgRx selector trả đúng nhưng component đứng yên | Template không đọc Signal/AsyncPipe hoặc thiếu trigger. | Test Store → selector → DOM integration. |
| Hủy component nhưng network còn chạy | Request do root service sở hữu. | Phân biệt owner; teardown test của injector thực. |

### 21.3. Anti-pattern 1 — test chỉ source state

```ts
component.quantity.set(5);
expect(component.quantity()).toBe(5);
// Chưa kiểm tra HTML có hiển thị 5 hay không.
```

**Sửa:** render initial, set, chờ stable hoặc chủ động CD tùy mục tiêu, rồi đọc `textContent` đúng element.

### 21.4. Anti-pattern 2 — ép CD rồi suy ra đã có notification

```ts
component.plainField = 'Mới';
fixture.detectChanges();
expect(readDom()).toBe('Mới');
// Sai nếu kết luận: component tự schedule khi field đổi.
```

**Sửa:** có test riêng không gọi detectChanges sau thay field, và dùng `markForCheck`/Signal/AsyncPipe trong implementation.

### 21.5. Anti-pattern 3 — mutate mảng Signal tại chỗ

```ts
items().push(newItem); // Sai (hoặc cần ép cast để TS cho phép).
items.set(items());     // Cùng reference, vẫn không notify.
```

**Sửa:** `items.update(current => [...current, newItem])`. Nếu entity object cần đổi field, copy object đó khi map.

### 21.6. Anti-pattern 4 — chờ thời gian thật không có cơ sở

```ts
component.quantity.set(2);
await new Promise(resolve => setTimeout(resolve, 100));
expect(readDom()).toBe('2');
```

**Sửa:** `await fixture.whenStable()` cho cập nhật Angular đã schedule; `fakeAsync/tick` hoặc TestScheduler cho timers/RxJS; `HttpTestingController.flush` cho HTTP. Không giả định “đợi 100 ms” là cách chứng minh change detection.

### 21.7. Anti-pattern 5 — coi event và state là một

Hai lần bấm “Save” có thể tạo hai command event nhưng writable Signal giữ cùng một snapshot. Test view có thể không thấy sự khác nhau vì Signal chỉ chứa trạng thái gần nhất. Nếu cần giữ **mọi event**, dùng RxJS/command stream hoặc NgRx actions với ID, không suy từ `computed` hay `effect` rằng mọi lần click đều được lưu giữ.

## 22. Bài tập thực hành

Các bài tập sau dựa trên các component và service đã định nghĩa trong bài. **Mỗi bài là một tình huống độc lập**, trừ khi đề nói rõ sử dụng lại dữ kiện. Hãy viết assertion về **DOM** và phân biệt kiểu kiểm thử trước khi xem đáp án ở mục 23.

### Bài 1 — State đúng nhưng DOM chưa kiểm tra

Sau khi tạo `QuantityCounterComponent` và render ban đầu, gọi `component.quantity.set(5)`. Test thấy `quantity()===5`, `doubled()===10`. Có thể kết luận template đã hiển thị 5 và 10 chưa? Viết assertion cần thêm.

### Bài 2 — Manual rendering vs auto scheduling

So sánh hai test:

```ts
// A
component.quantity.set(3);
fixture.detectChanges();
expect(readDom()).toBe('3');

// B
component.quantity.set(3);
await fixture.whenStable();
expect(readDom()).toBe('3');
```

A và B chứng minh những hợp đồng nào khác nhau? Tại sao test A có thể che lỗi notification?

### Bài 3 — OnPush có Signal template dependency

Template của component OnPush đọc `{{ quantity() }}`. Sau khi gọi `quantity.set(7)`, Signal thay đổi. Angular có thể biết view cần check bằng cơ chế nào? Khi nào DOM cập nhật?

### Bài 4 — Plain field Default

Component Default có `message='Cũ'`. Test gán `message='Mới'` rồi gọi `fixture.detectChanges()` và DOM hiện “Mới”. Test đó có chứng minh assignment tự schedule CD trong zoneless không?

### Bài 5 — Plain field OnPush thiếu notification

Component OnPush gán `this.message='Mới'` từ callback async không có `markForCheck`, không dùng Signal. Trong zoneless, vì sao DOM có thể đứng yên? Đề xuất ba cách sửa.

### Bài 6 — Event template

Component `QuantityCounterComponent` có button `(click)="increment()"`. Hãy viết Jasmine test click thật, chờ render và kiểm tra quantity/doubled/status. Tại sao gọi trực tiếp `component.increment()` không kiểm tra đầy đủ template wiring?

### Bài 7 — autoDetectChanges

Khi nào `fixture.autoDetectChanges()` hữu ích? Nó có thể che lỗi gì nếu mục tiêu test là notification của component OnPush trong production?

### Bài 8 — Array mutation

`items = signal([{id:'a'}])`. Code gọi `items().push({id:'b'})` rồi `items.set(items())`. Vì sao đây không phải cách cập nhật đáng tin? Viết phiên bản immutable.

### Bài 9 — Thay một object trong array

Một danh sách có task `t-1`/`t-2`. Người dùng đổi title của t-2. Hãy viết `items.update` tạo array mới và object mới **chỉ cho task t-2**, không mutate task cũ. Test cần assert gì về reference?

### Bài 10 — Custom equality

Signal có comparator so `price.amount` và `price.currency`. `set({amount:100,currency:'VND'})` với giá trị cũ tương đương có bắt buộc notify không? Khi nào kỳ vọng DOM cập nhật?

### Bài 11 — Required Signal input

Component con dùng `readonly score = input.required<number>()`. Trong test, gọi `fixture.detectChanges()` trước khi cung cấp `score`. Có rủi ro gì? Viết thứ tự dùng `fixture.componentRef.setInput`.

### Bài 12 — OnPush child và mutable parent object

Parent Signal chứa product `{id:'p-1',title:'A'}` và truyền `[product]="product()"` cho child OnPush. Parent mutate `product().title='B'` nhưng không `set/update`. Vì sao child không chắc tự render B? Viết cách sửa.

### Bài 13 — Zoneless scheduling

Trong cấu hình `provideZonelessChangeDetection()`, so sánh ba trường hợp: (a) template Signal đổi; (b) plain field đổi không mark; (c) plain field đổi kèm `cdr.markForCheck()`. Trường hợp nào có notification rõ?

### Bài 14 — AsyncPipe

Template OnPush dùng `label$ | async`, `label$` là Subject. Test gửi `next('Xin chào')` **trước** `fixture.detectChanges()`. Tại sao view có thể không thấy “Xin chào”? Đề xuất test đúng.

### Bài 15 — toSignal và lifecycle

Một component gọi `toSignal(stream$, {initialValue:'waiting'})` và đọc signal trong template. Viết test chứng minh emission đổi DOM và khi `fixture.destroy()` thì subscription source được cleanup.

### Bài 16 — Computed branch

Template có `@if(showDetails()) { {{ total() }} }`. Khi panel đang ẩn, `unitPrice` đổi. Có cần ép Angular render total đang ẩn không? Sau khi bật panel, giá trị cần bằng gì nếu quantity=2, unitPrice mới=20.000?

### Bài 17 — Không dùng effect làm computed

Code dùng `effect(() => countDisplay.set(count()*2))` thay vì `computed(() => count()*2)`. Rủi ro với việc đồng bộ state và test là gì? Cách sửa phù hợp?

### Bài 18 — View detached

Component gọi `cdr.detach()`, sau đó `count.set(2)`. `count()` có đúng 2 không? DOM có bắt buộc hiện 2 sau một global CD không? Làm sao test local check và reattach?

### Bài 19 — NgRx selectSignal

NgRx reducer tăng `cart.count` sau `addItem()`; component OnPush dùng `store.selectSignal(selectCartCount)` trong template. Viết test integration chứng minh DOM tăng từ 0 lên 1, không chỉ assert reducer/selector.

### Bài 20 — SignalStore method và DOM

Một SignalStore `withState({count:0})` có `increment()`. Component OnPush đọc `store.count()`. Test cần cung cấp store ở đâu để mỗi fixture độc lập? Sau method call, đọc DOM thế nào?

### Bài 21 — HTTP loading/result

Một component OnPush có `state = signal<{kind:...}>(...)`. User search A, sau đó search B trước khi A trả. Dùng `HttpTestingController` viết assertions cho loading, `first.cancelled`, result B và DOM.

### Bài 22 — HTTP error và recovery

GET đầu trả 503, UI phải hiện “Lỗi tải”; GET sau trả 200 và UI hiện “Có kết quả”. `catchError` nên được đặt ở đâu so với `switchMap` để search tiếp còn hoạt động?

### Bài 23 — Test chạy không ổn định

Một test làm `component.quantity.set(3)` rồi `await new Promise(resolve => setTimeout(resolve,100))` và assert DOM. Vì sao flaky, và nên chọn `whenStable`, `fakeAsync/tick` hay `HttpTestingController` theo mục tiêu nào?

### Bài 24 — Phân loại test theo bốn tầng

Bạn có bốn assertions:

1. `count()===5`.
2. `doubled()===10`.
3. Sau `quantity.set(5)`, `fixture.whenStable()` rồi DOM hiển thị 5.
4. Khi user click tăng, DOM hiển thị 6.

Phân loại từng assertion theo **source**, **derived**, **scheduling/render**, **template interaction**. Assertion nào không thể thay thế cho assertion nào?

### Bài 25 — Cấu hình zoneless và input

Trong một test với `provideZonelessChangeDetection`, component con OnPush có `input.required<number>()`. Sau render đầu, gọi `fixture.componentRef.setInput('score',90)` rồi `await fixture.whenStable()`. Vì sao không nên thay bằng gán field trực tiếp?

### Bài 26 — Hai component độc lập

Tạo hai instances `VisitCounterComponent`, mỗi instance có provider `VisitCounterStore` riêng. Tăng count của fixture A. Count/DOM của fixture B có được phép đổi không? Hãy đề xuất assertions identity, state và DOM.

### Bài 27 — Event vs state

Người dùng bấm Save hai lần với payload y hệt. Writable Signal chứa draft không đổi giữa hai click. Có thể dùng số lần recompute của `computed` để chứng minh đã nhận đủ hai command không? Nên test ở lớp nào?

### Bài 28 — Tổng hợp thiết kế test

Một trang Angular có OnPush, zoneless, Signal filter, NgRx `selectSignal`, Observable HTTP qua `toSignal` và nút refresh. Hãy lập **ma trận ít nhất tám test** với assertions về DOM, notification, request cancellation, error và teardown. Nêu rõ test nào không gọi `fixture.detectChanges()` sau khi thay state.

## 23. Đáp án và giải thích để tự đối chiếu

<details>
<summary>Mở gợi ý đáp án cho 28 bài tập</summary>

**Bài 1.** Chưa. `quantity()` và `doubled()` chỉ chứng minh source/derived state. Cần render ban đầu, sau `set(5)` dùng `await fixture.whenStable()` để test scheduling, rồi assert `querySelector('[data-testid="quantity"]').textContent.trim()==='5'` và double là '10'. Nếu chỉ muốn kiểm tra binding khi CD được ép, thay `whenStable` bằng `fixture.detectChanges()` nhưng nêu rõ mục tiêu.

**Bài 2.** A chứng minh template render đúng **khi test ép change detection**; B chứng minh Angular đã schedule/render dựa trên notification trong cấu hình test (sau render lần đầu và không ép CD thêm). A có thể pass dù production plain field thiếu `markForCheck`, vì test chủ động tạo CD mà production không có.

**Bài 3.** Khi template OnPush đọc `quantity()`, Angular ghi nhận dependency. Khi Signal đổi giá trị thực sự, view có thể được đánh dấu cần check, scheduler tổ chức lượt CD và DOM phản ánh giá trị mới sau khi lượt đó chạy. Không suy rằng DOM được cập nhật **ngay** trong `set`.

**Bài 4.** Không. Test chứng minh **Default view đọc plain field mới khi CD được gọi**. Nó không chứng minh assignment tự lên lịch CD trong zoneless; muốn có thông báo nên dùng Signal/`markForCheck`/Angular event/input update phù hợp.

**Bài 5.** Trong zoneless, callback gán property thường không có notification Angular đáng tin, nên OnPush view có thể không được kiểm tra. Ba cách: (1) đọc Observable qua `AsyncPipe`, (2) `toSignal` và đọc Signal trong template, (3) gán field + `cdr.markForCheck()`, đồng thời teardown subscription.

**Bài 6.** Render fixture, lấy DOM button, gọi `button.click()`, `await fixture.whenStable()`, assert `quantity()==1`, `doubled()==2` và DOM quantity/double/status tương ứng. Gọi method trực tiếp bỏ qua template binding, có thể không phát hiện `(click)` đang trỏ nhầm hàm.

**Bài 7.** `autoDetectChanges` hữu ích cho integration test dài cần auto-render. Nhưng nếu test muốn chứng minh **notification thật** của component, auto-detection của test environment có thể chạy CD thay vì trigger production, che thiếu `markForCheck`. Dùng một test không auto-detect và không gọi manual CD sau state update.

**Bài 8.** `push` mutate object array cũ; `set(items())` dùng cùng reference nên equality mặc định không phát Signal notification. Đúng: `items.update(current=>[...current,{id:'b'}])`. Test identity array mới, source cũ không bị mutate, và DOM sau stable có phần tử mới.

**Bài 9.** Cách viết: `items.update(list=>list.map(task=>task.id==='t-2'?{...task,title:'Mới'}:task))`. Giữ `beforeArray`, `beforeT1`, `beforeT2`; assert array mới, object t-1 cùng reference, object t-2 khác reference, t-2 cũ không đổi, DOM t-2 là “Mới”.

**Bài 10.** Comparator coi giá trị mới bằng giá trị cũ thì không notify, dù object mới. Khi `amount` đổi 100→120, comparator trả false và notification có thể schedule CD cho view đã đọc Signal. Test nên kiểm tra DOM sau `whenStable`, không đếm số lần `set` như số lần render.

**Bài 11.** Required input chưa có lúc template đọc có thể gây lỗi. Tạo fixture → `fixture.componentRef.setInput('score',70)` → `fixture.detectChanges()` → assert DOM; khi thay 95, `setInput` → `await fixture.whenStable()` → assert score và computed level.

**Bài 12.** Mutation trực tiếp không làm parent Signal phát notification; Angular có thể không chạy parent binding/child OnPush check. Sửa bằng `product.update(old=>({...old,title:'B'}))` hoặc `set` object mới; test parent+child fixture và DOM của child sau stable.

**Bài 13.** (a) Template Signal đổi: có notification Signal dependency. (b) Plain field gán trực tiếp: không có notification đáng tin. (c) Plain field + `cdr.markForCheck()`: có thông báo rõ. Test (a/c) bằng `whenStable` không ép CD; (b) có thể vẫn hiển thị cũ đến khi trigger khác đến.

**Bài 14.** `Subject` không replay giá trị đã phát trước khi `AsyncPipe` subscribe. Render ban đầu bằng `fixture.detectChanges()`, sau đó gọi `subject.next('Xin chào')`, `await fixture.whenStable()`, assert DOM. Nếu cần phát trước rồi đọc sau, chọn nguồn replaying phù hợp và test contract đó.

**Bài 15.** Dùng `new Observable` bao bọc Subject và tăng/giảm biến `activeSubscriptions` trong setup/teardown. Sau create+render, active=1, DOM là initial. `subject.next('Mới')` → `whenStable` → DOM “Mới”. `fixture.destroy()` → active=0; emission sau destroy không cập nhật view.

**Bài 16.** Không cần ép render nhánh đang ẩn. Khi bật lại, computed phải phản ánh `quantity=2`, `unitPrice=20000`, tổng **40.000** (format theo locale). Test cần assert hidden branch không có DOM total trước toggle và total đúng sau khi mở.

**Bài 17.** Effect đồng bộ một Signal thứ hai tạo **hai nguồn writable** và thêm scheduling không cần thiết, có thể stale tạm thời hoặc gây vòng update. Dùng `readonly countDisplay=computed(()=>count()*2)`, test đổi count rồi đọc derived và DOM. Dành effect cho side effect thực sự có lifecycle.

**Bài 18.** `count()===2` ngay sau `set(2)`. Nhưng detached view bị bỏ qua trong CD thông thường, DOM có thể vẫn cũ. Test render 0→detach→set2→stable→DOM 0; gọi `cdr.detectChanges()` local→DOM 2; `reattach()`/mark rồi set3→stable→DOM 3.

**Bài 19.** TestBed `provideStore({cart:cartReducer})` và import component OnPush. Render initial DOM=0; `TestBed.inject(Store).dispatch(addItem())`; `await fixture.whenStable()`; DOM=1. Không gọi manual detectChanges sau dispatch nếu đang test scheduling từ Signal selector.

**Bài 20.** Đặt `providers:[VisitCounterStore]` trên component để mỗi fixture có instance riêng. Test render 0, gọi `fixture.componentInstance.store.increment()`, `await fixture.whenStable()`, assert `store.count()==1` và DOM=1.

**Bài 21.** Render initial idle; `search('a')`, bắt GET A, `whenStable` DOM loading; `search('ab')`, assert `first.cancelled===true`, bắt GET B, `flush(['Bàn'])`, `whenStable` DOM success và `state().query==='ab'`; `http.verify({ignoreCancelled:true})`. Không flush request đã canceled.

**Bài 22.** Đặt `catchError` bên trong `http.get(...).pipe(...)` được `switchMap` tạo cho mỗi query, map error thành state error rồi trả `EMPTY`. Outer queries stream vẫn sống và có thể tạo HTTP tiếp theo. Test GET đầu 503 → DOM lỗi; GET sau 200 → DOM success.

**Bài 23.** `setTimeout(100)` phụ thuộc event loop/CI, không có hợp đồng với scheduler Angular; dễ flaky. Với Signal notification Angular, dùng `await fixture.whenStable()`; với RxJS timers, dùng TestScheduler hoặc `fakeAsync/tick` khi phù hợp; với HTTP, dùng `HttpTestingController` để chủ động flush response. Không dùng một clock thật để thay ba loại đồng bộ hóa khác nhau.

**Bài 24.** (1) kiểm tra **source state**, (2) kiểm tra **derived state**, (3) kiểm tra **scheduled render + DOM**, (4) kiểm tra **template interaction, method và DOM**. (1)/(2) không chứng minh template đúng; (3) không chứng minh click binding đúng; (4) không chứng minh mọi mutation trực tiếp khác đều tạo notification nếu không được template đọc.

**Bài 25.** `ComponentRef.setInput` là API Angular cập nhật input và mark view, đúng hợp đồng OnPush. `InputSignal` là read-only với child, nên gán field hoặc gọi `.set()` không phải cách update. Test dùng zoneless provider, set input, stable, assert DOM mà không manual detectChanges sau thay input.

**Bài 26.** Hai fixtures có component-level provider tạo hai `VisitCounterStore` khác nhau. Assert `a.store!==b.store`, ban đầu count A/B là 0; tăng A; sau stable DOM A=1, DOM B=0 và `b.store.count()==0`. Nếu hai fixture vô tình cùng dùng một root store, test này sẽ phát hiện trạng thái bị chia sẻ.

**Bài 27.** Không. Signal giữ snapshot và computed chỉ được tính lại khi dependency thay đổi, không là event log cho mỗi click. Test số lần Save ở command handler/event stream/NgRx Actions/HTTP request count cùng command ID; view test chỉ chứng minh trạng thái hiển thị.

**Bài 28.** Ma trận ví dụ: (1) initial DOM (manual initial render); (2) Signal filter set → stable → DOM filter mới; (3) NgRx action → selectSignal → stable → DOM count mới; (4) input từ parent mới → stable → child DOM; (5) HTTP loading → stable → spinner; (6) GET B hủy A, flush B → stable → DOM B; (7) 503 → stable → error DOM, retry sau đó phục hồi; (8) mutate same reference không tự notify trong zoneless; (9) destroy khi HTTP đang chờ → canceled; (10) destroy sau toSignal subscription → teardown. Các test (2)–(7) **không ép thêm detectChanges sau notification** nếu mục tiêu là scheduling; (1) dùng detectChanges để render đầu, còn (8) ghi rõ test thiếu notification.

</details>

## 24. Checklist kiểm thử view cập nhật từ Signal

Trước khi kết luận một Signal-based component đã hoạt động đúng, hãy trả lời các câu hỏi:

1. **Strategy:** Component là `Default` hay `OnPush`? Test có chạy trong đúng strategy production không?
2. **Scheduling:** App/test dùng Zone.js hay zoneless? Có notification Angular đúng kiểu sau cập nhật?
3. **Source state:** Method có đổi Signal bằng `set/update` không? Có mutate object/array cũ tại chỗ?
4. **Equality:** Signal mặc định dùng reference equality hay có comparator riêng? Giá trị mới có được coi là khác?
5. **Template dependency:** Template thực sự đọc Signal/derived Signal cần theo dõi không, hay chỉ đọc snapshot ngoài computed?
6. **Computed:** Derived value có là phép thuần từ nguồn hiện hành, không dùng effect để tạo state bản sao?
7. **Manual vs auto:** Test dùng `fixture.detectChanges` để xác minh render sau CD hay dùng `whenStable` để xác minh scheduling?
8. **DOM assertions:** Có đọc đúng DOM element với `textContent`/attribute/visible status, không chỉ đọc component state?
9. **Initial render:** Required inputs đã được set trước lần render đầu? Fixture đã được detect lần đầu để template đăng ký dependency?
10. **Input notification:** Test dùng `fixture.componentRef.setInput` thay vì thao tác trực tiếp lên InputSignal?
11. **Parent-child:** Cập nhật object truyền qua input có tạo reference mới? Test có kiểm tra DOM child sau stable?
12. **Template events:** Có test click thực sự trên DOM, không chỉ gọi method trực tiếp?
13. **AsyncPipe:** Observable emission xảy ra sau khi template subscribe? AsyncPipe có chịu trách nhiệm mark view?
14. **toSignal:** Có `initialValue` hoặc requireSync hợp lệ? Subscription tự cleanup khi owner bị hủy?
15. **Effects:** Có nhầm effect scheduling với computed synchronous value hoặc mọi-event delivery không?
16. **Zoneless:** Plain field async update có gọi `markForCheck` hoặc được thay bằng Signal/AsyncPipe?
17. **Detached views:** Component có gọi `cdr.detach`? Test có phân biệt local detect/reattach với global CD?
18. **HTTP state:** Có test loading, success, error và result không thuộc query active bị bỏ?
19. **Cancellation:** Hủy GET cũ có được chứng minh bằng `TestRequest.cancelled`, không suy server đã rollback?
20. **Teardown:** Test destroy fixture/injector có dọn subscription, không chỉ gán biến null?
21. **Test stability:** Có dùng `whenStable`/virtual timers/HttpTestingController thay cho `sleep` thực?
22. **Independence:** Nếu store component-scoped, hai fixture có state riêng; nếu root-scoped, test không giả định destroy view hủy root?
23. **Business semantics:** Local Signal change có bị nhầm với server ACK hoặc lưu thành công không?
24. **Coverage:** Ít nhất một test source, derived, render và scheduler/lifecycle cho mỗi đường cập nhật quan trọng?

## 25. Tổng kết

**Kiểm tra view cập nhật từ Signal theo cấu hình change detection** đòi hỏi phân biệt rõ: **Signal đã đổi**, **Angular được thông báo**, **lượt change detection được thực hiện**, và **DOM đã render đúng**. `ChangeDetectionStrategy.OnPush` hoàn toàn có thể làm việc với Signals: khi template đọc Signal, Angular có dependency để đánh dấu view cần kiểm tra lúc nguồn thay đổi. Nhưng một plain field async update, mutate object giữ nguyên reference, view bị detach hoặc thiếu đúng injector owner vẫn có thể làm view đứng yên.

Trong test Angular, `fixture.detectChanges()` thích hợp để kiểm tra **template render khi được kiểm tra**, còn `fixture.whenStable()` sau một notification giúp kiểm tra **Angular tự schedule view update** mà không ép lượt CD thêm. `autoDetectChanges()` tiện nhưng phải dùng đúng mục tiêu. Với `input()`, dùng `ComponentRef.setInput`; với RxJS, dùng `AsyncPipe` hoặc `toSignal` cùng lifecycle rõ; với NgRx, kiểm tra cả đường **Store/SignalStore → Signal → OnPush DOM**, không chỉ reducer hoặc selector. Khi kiểm thử cả state, computed, DOM, cancellation và teardown trong cấu hình Zone.js/zoneless phù hợp, các luồng Angular Reactive Programming sẽ có hành vi nhất quán, dễ tái hiện và đáng tin cậy hơn.
