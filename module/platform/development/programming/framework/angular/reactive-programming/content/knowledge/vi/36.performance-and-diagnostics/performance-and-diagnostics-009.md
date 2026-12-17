# Kiểm tra thay đổi hành vi theo cấu hình change detection

Một màn hình Angular cho thuê thiết bị có hai thẻ: một thẻ sử dụng change detection mặc định, thẻ kia dùng `ChangeDetectionStrategy.OnPush`. Cả hai nhận cùng dữ liệu. Khi người dùng cập nhật trạng thái một thiết bị, thẻ mặc định có thể hiển thị giá trị mới trong một lượt kiểm tra giao diện, còn thẻ OnPush đôi khi vẫn hiển thị giá trị cũ nếu parent chỉ **mutate** một object rồi giữ nguyên tham chiếu. Khi chuyển ứng dụng sang môi trường **zoneless**, một callback `setTimeout` gán trường thường có thể không tự kích hoạt lượt kiểm tra nếu không có thông báo phù hợp cho Angular. Tuy vậy, cùng cập nhật ấy qua một `signal` được template đọc sẽ có đặc tính khác.

Nếu chỉ nhìn “giao diện có cập nhật hay không”, rất dễ kết luận sai: có thể data đã đổi nhưng không có notification; có notification nhưng OnPush subtree được skip; view đã được check nhưng không có DOM write vì giá trị không đổi; hoặc test tự gọi `fixture.detectChanges()` khiến một cấu hình lỗi trong runtime được che đi.

Bài thuộc chương **Hiệu năng và chẩn đoán** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Mục tiêu trực tiếp là **kiểm tra thay đổi hành vi theo cấu hình change detection** bằng các thí nghiệm có thể tái lập, có assertions rõ ràng và không nhầm số lần kiểm tra view với hiệu năng toàn ứng dụng.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt **state update**, **notification/scheduling**, **view check**, **DOM update** và **paint**.
2. So sánh change detection strategy `Default` với `OnPush` trong cùng một cây component.
3. Giải thích khi nào input mới, template event, Signal, `AsyncPipe` hoặc `markForCheck()` làm một OnPush view đủ điều kiện được kiểm tra.
4. Nhận diện mutate object/array tại chỗ khiến input reference không đổi, và lý do kiểm tra DOM đơn lẻ có thể bị đánh lừa.
5. Phân biệt chiến lược kiểm tra `Default/OnPush` với **cơ chế lập lịch** của ứng dụng dùng Zone.js hoặc zoneless.
6. Kiểm chứng hành vi của `signal`, `computed`, `toSignal` và Observable được đưa vào template qua `AsyncPipe`.
7. Hiểu khác biệt giữa `markForCheck()`, `detectChanges()`, `detach()` và `reattach()`.
8. Thiết kế TestBed fixture không vô tình ép chạy change detection rồi làm test sai mục đích.
9. Viết một bộ test cho input bất biến, mutation sai, event nội bộ, callback bất đồng bộ, cập nhật dữ liệu và teardown.
10. Dùng `fixture.whenStable()` và cơ chế đồng bộ hóa phù hợp thay cho `setTimeout` tùy tiện.
11. Quan sát số lượt check tại đúng component bằng `ngDoCheck` instrumentation, hiểu giới hạn của metric này.
12. Đối chiếu test với Angular DevTools Profiler và Chrome Performance để đánh giá vấn đề trong runtime.
13. Kết nối việc đổi cấu hình change detection với Signals, RxJS, NgRx Store/Signals và OnPush boundaries.
14. Xây dựng ma trận regression giữa cấu hình môi trường và kiểu cập nhật state mà không phóng đại bảo đảm API theo từng phiên bản Angular.

## 2. Năm tầng khác nhau của một lần cập nhật

Hãy dùng chuỗi khái niệm sau, **không** gộp chúng thành một hành vi:

```mermaid
flowchart LR
    A[State đổi] --> B{Angular nhận notification?}
    B -->|Không| X[Không tự lên lịch kiểm tra]
    B -->|Có| C[Scheduler chọn một lượt kiểm tra]
    C --> D{View có được check?}
    D -->|Bị skip| Y[OnPush hoặc detached không check]
    D -->|Có| E{Binding value khác?}
    E -->|Không| Z[Không cần DOM write]
    E -->|Có| F[DOM được cập nhật]
    F --> G[Browser có thể layout / paint]
```

Sơ đồ là mô hình chẩn đoán. Một lượt check có thể do event, cập nhật Signal được template theo dõi, `markForCheck`, `AsyncPipe` hay các cơ chế khác. Scheduler và ứng dụng có thể **gộp** nhiều notifications thành một lượt; không có bảo đảm “một `signal.set` = đúng một lần `ngDoCheck` = đúng một paint”.

### 2.1. Bốn câu hỏi cần trả lời trong test

| Câu hỏi | Bằng chứng | Lỗi dễ nhầm |
| --- | --- | --- |
| Dữ liệu model đã đổi chưa? | Đọc object/Signal/Store state | Data đúng nhưng UI vẫn stale |
| Angular có được thông báo không? | Tạo đúng trigger, không ép `detectChanges` ngay | Test thủ công che thiếu notification |
| View mong muốn có được check không? | `ngDoCheck` counter hoặc profiler | Cả app chạy CD nhưng OnPush child bị skip |
| DOM có thay đổi đúng không? | Assert text/attribute và thời điểm stable | View check ≠ DOM write |

**Đọc object sau `item.status='rented'` không chứng minh Angular đã nhận notification.** Ngược lại, có một notification không bảo đảm mọi subtree đều check, đặc biệt khi OnPush hoặc view bị detach.

### 2.2. “Change detection nhanh hơn” cần được đo, không được suy từ một flag

`OnPush` giúp Angular có thể bỏ qua một số subtree sạch trong những lượt kiểm tra. Nó không hứa mọi màn hình sẽ nhanh hơn: chi phí re-render, số component được đánh dấu dirty, số binding, layout, list identity, async bursts và work trong lifecycle hook đều ảnh hưởng. `Default` không có nghĩa luôn ghi DOM liên tục: Angular vẫn so sánh binding để tránh những DOM writes không cần thiết.

## 3. Hai trục cấu hình khác nhau

Cần tách **chiến lược từng component** khỏi **cách ứng dụng lập lịch**.

### 3.1. Chiến lược view

| Cấu hình | Nguyên tắc | Khi nào dễ quan sát khác biệt? |
| --- | --- | --- |
| `ChangeDetectionStrategy.Default` | View được cân nhắc check khi Angular đi qua cây trong một lượt CD thông thường | Parent nhận notification dù object child giữ tham chiếu |
| `ChangeDetectionStrategy.OnPush` | View được check khi có nguyên nhân phù hợp: input binding thay đổi, event thuộc subtree, Signal dependency thay đổi, `markForCheck`, v.v. | Parent đổi nhưng input cùng tham chiếu, child clean có thể bị skip |
| `ChangeDetectorRef.detach()` | View bị tách khỏi cây kiểm tra thông thường | Notification/`markForCheck` không đủ để view tự check khi đang detached |

OnPush **không phải** “chỉ chạy một lần”. Nó cũng không phải một cơ chế tự động so sánh sâu tất cả fields. Angular quyết định khi nào kiểm tra view, sau đó mới đánh giá bindings.

### 3.2. Scheduling của môi trường

| Môi trường | Đặc điểm thực tế | Cần test |
| --- | --- | --- |
| App có Zone.js với cơ chế CD dựa trên zone | Nhiều async tasks trong Angular zone có thể dẫn tới lượt kiểm tra ứng dụng | Không nhầm “app có chạy một lượt” với “OnPush child được check” |
| App **zoneless** | Không dựa vào Zone.js để biết mọi task bất đồng bộ đã xảy ra; cần notification được Angular hỗ trợ | Plain field bị gán trong timer có thể không tự cập nhật view |
| Test tự gọi `fixture.detectChanges()` | Ép fixture thực hiện một lượt change detection theo điều kiện dirty/view hiện tại | Có thể che lỗi thiếu notification/scheduling của runtime |

**Không viết “OnPush = zoneless” hoặc “Default = Zone.js”.** Chúng là hai chiều riêng. Một ứng dụng zoneless vẫn có thể dùng Default và OnPush, và một ứng dụng có Zone.js vẫn có thể dùng OnPush.

### 3.3. Phạm vi phiên bản Angular

Tên API và chính sách mặc định của Angular có thể thay đổi giữa các major versions. Những ví dụ ở đây dùng API ổn định về mặt ý nghĩa như `ChangeDetectionStrategy.OnPush`, `ChangeDetectorRef`, `signal`, `AsyncPipe` và `TestBed`. Với môi trường zoneless, các bản Angular hỗ trợ API `provideZonelessChangeDetection()`; ở những bản cũ hơn có thể gặp tên thử nghiệm `provideExperimentalZonelessChangeDetection()`. **Phải chọn theo phiên bản Angular thực tế của ứng dụng**, không đồng thời cung cấp hai API hoặc suy ra chế độ chỉ từ tên một test.

## 4. Dữ liệu nhất quán cho toàn bài

Một card hiển thị tên thiết bị và trạng thái còn hàng.

```ts
export type Availability = 'available' | 'rented';

export type Equipment = Readonly<{
  id: string;
  name: string;
  availability: Availability;
  workspaceId: string;
}>;

export const CAMERA_A: Equipment = {
  id: 'CAM-A',
  name: 'Máy ảnh A',
  availability: 'available',
  workspaceId: 'W1',
};

export const LENS_B: Equipment = {
  id: 'LENS-B',
  name: 'Ống kính B',
  availability: 'rented',
  workspaceId: 'W1',
};

export const LIGHT_C: Equipment = {
  id: 'LIGHT-C',
  name: 'Đèn C',
  availability: 'available',
  workspaceId: 'W2',
};
```

Đây là fixtures giả định cho bài học. Không có request thật hoặc dữ liệu nhạy cảm. Nếu thêm thử nghiệm đổi W1 → W2, phải giữ đúng scope; change detection tối ưu không giải quyết được authorization và stale request.

### 4.1. Các mutation dùng để đối chiếu

```ts
// Immutable update, tạo object mới.
const rented = {
  ...CAMERA_A,
  availability: 'rented' as const,
};

// Anti-pattern: cố tình mutate object đang chia sẻ.
const mutable = { ...CAMERA_A } as {
  id: string;
  name: string;
  availability: Availability;
  workspaceId: string;
};

mutable.availability = 'rented';
```

Trong thí nghiệm, cả hai đều làm thay đổi *dữ liệu có thể đọc được*, nhưng chỉ cách đầu tạo **tham chiếu object mới** một cách rõ ràng. Tính bất biến là một contract dữ liệu quan trọng, không riêng OnPush.

## 5. Hai component dùng Default và OnPush để đo lượt check

Một probe nhỏ ghi số lần lifecycle `ngDoCheck` được chạy. Đây là **instrumentation chỉ dành cho test/chẩn đoán**; không ghi counter như vậy trong production logic.

### 5.1. Default probe

```ts
import {
  Component,
  DoCheck,
  Input,
} from '@angular/core';

@Component({
  selector: 'app-default-card',
  standalone: true,
  template: `
    <p class="default-name">{{ equipment.name }}</p>
    <p class="default-state">{{ equipment.availability }}</p>
  `,
})
export class DefaultEquipmentCard implements DoCheck {
  @Input({ required: true }) equipment!: Equipment;

  checks = 0;

  ngDoCheck(): void {
    this.checks++;
  }
}
```

Vì không cung cấp `changeDetection`, component dùng Default strategy theo semantics Angular. Template chỉ đọc fields; `ngDoCheck` tăng counter khi **view của component thật sự được check**.

### 5.2. OnPush probe

```ts
import {
  ChangeDetectionStrategy,
  Component,
  DoCheck,
  Input,
} from '@angular/core';

@Component({
  selector: 'app-onpush-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p class="onpush-name">{{ equipment.name }}</p>
    <p class="onpush-state">{{ equipment.availability }}</p>
  `,
})
export class OnPushEquipmentCard implements DoCheck {
  @Input({ required: true }) equipment!: Equipment;

  checks = 0;

  ngDoCheck(): void {
    this.checks++;
  }
}
```

**Chú ý:** `ngDoCheck` không tương đương số lần browser paint. Nó đếm hook checks, không đo toàn bộ render/DOM diff/layout. Dùng counter để so sánh **điều kiện view được check**; dùng profiler để đánh giá hiệu năng thực.

## 6. Host chung: thay input và phát một thay đổi khác ở parent

Host giữ một Signal chứa Equipment và một Signal `pulse`. Khi `pulse` thay đổi, parent nhận notification và được check; child Default/OnPush có cùng input reference nếu `equipment` không đổi.

```ts
import {
  Component,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-comparison-host',
  standalone: true,
  imports: [
    DefaultEquipmentCard,
    OnPushEquipmentCard,
  ],
  template: `
    <p class="host-pulse">Pulse: {{ pulse() }}</p>

    <app-default-card
      [equipment]="equipment()"
    />

    <app-onpush-card
      [equipment]="equipment()"
    />
  `,
})
export class ComparisonHost {
  readonly equipment = signal<Equipment>({
    ...CAMERA_A,
  });

  readonly pulse = signal(0);

  updateImmutable(availability: Availability): void {
    this.equipment.update(item => ({
      ...item,
      availability,
    }));
  }

  bumpParent(): void {
    this.pulse.update(n => n + 1);
  }

  // Chỉ để minh họa anti-pattern trong test.
  mutateAndBumpParent(availability: Availability): void {
    const shared = this.equipment() as {
      id: string;
      name: string;
      workspaceId: string;
      availability: Availability;
    };

    shared.availability = availability;
    this.bumpParent();
  }
}
```

Vì template parent đọc `pulse()`, `pulse.update` sẽ thông báo view parent. Cả hai child cùng nhận **một object** trong input binding; test có thể chứng minh sự khác nhau ở lần parent check kế tiếp.

### 6.1. Vì sao `pulse` quan trọng trong test mutation?

Nếu chỉ viết `shared.availability = 'rented'` mà không phát bất kỳ notification nào, cả Default lẫn OnPush có thể đều không được kiểm tra tự động ở môi trường zoneless. Thử nghiệm ấy **không cô lập sự khác biệt giữa Default và OnPush**. Phát `pulse` ở parent tạo một lượt kiểm tra hợp lệ, sau đó mới so sánh child nào được check.

### 6.2. Quy tắc test fixture

Test cần phân biệt ba thao tác:

- `fixture.detectChanges()`: ép lượt kiểm tra theo cơ chế fixture, thích hợp để render lần đầu hoặc xác nhận nội dung sau một thay đổi hợp lệ.
- `await fixture.whenStable()`: đợi Angular xử lý các công việc đã được lên lịch, thích hợp khi đang kiểm tra **notification có tự kích hoạt kiểm tra hay không**.
- `fixture.componentInstance.equipment.update(...)`: cập nhật data, không phải thao tác đồng nghĩa với render.

Không thêm `fixture.detectChanges()` ngay sau **mọi** mutation trong test đo scheduling, vì như vậy có thể che lý do Angular không tự chạy change detection.

## 7. Test chuẩn: parent đổi nhưng OnPush subtree sạch được bỏ qua

### 7.1. Tạo một fixture riêng cho từng test

```ts
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';

describe('Default vs OnPush boundary', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ComparisonHost],
    });
  });

  function setup() {
    const fixture = TestBed.createComponent(ComparisonHost);
    fixture.detectChanges();

    const host = fixture.componentInstance;
    const defaultCard =
      fixture.debugElement
        .query(By.directive(DefaultEquipmentCard))
        .componentInstance as DefaultEquipmentCard;
    const onPushCard =
      fixture.debugElement
        .query(By.directive(OnPushEquipmentCard))
        .componentInstance as OnPushEquipmentCard;

    const text = (selector: string) =>
      (fixture.nativeElement as HTMLElement)
        .querySelector(selector)?.textContent?.trim() ?? '';

    return {
      fixture,
      host,
      defaultCard,
      onPushCard,
      text,
    };
  }

  // Mục 7.2, 7.3 và 8 có thể dùng setup() này.
});
```

`fixture.detectChanges()` được gọi **một lần ban đầu** để tạo các view và input bindings. Sau đó, các test về scheduling sẽ gọi state update và `await fixture.whenStable()`; không chèn thêm một lượt `detectChanges` trước khi kiểm tra xem Angular có được notification đúng hay không.

### 7.2. Một thay đổi chỉ ở parent

```ts
it('pulse của parent check Default nhưng skip OnPush sạch',
  async () => {
    const {
      fixture, host, defaultCard, onPushCard, text,
    } = setup();

    const beforeDefault = defaultCard.checks;
    const beforeOnPush = onPushCard.checks;

    host.bumpParent();
    await fixture.whenStable();

    expect(text('.host-pulse')).toBe('Pulse: 1');
    expect(defaultCard.checks)
      .toBeGreaterThan(beforeDefault);

    // Input OnPush giữ cùng object reference và
    // không có notification khác bên trong subtree.
    expect(onPushCard.checks).toBe(beforeOnPush);
  },
);
```

Test xác minh **một check ở Default child** trong khi OnPush sibling có thể được skip. Nó **không** chứng minh toàn ứng dụng chỉ thực hiện một CD traversal hay tổng chi phí runtime đã giảm bao nhiêu phần trăm.

### 7.3. Thay đổi input immutable kích hoạt OnPush

```ts
it('object mới làm OnPush child cập nhật DOM',
  async () => {
    const { fixture, host, onPushCard, text } = setup();
    const before = onPushCard.checks;

    host.updateImmutable('rented');
    await fixture.whenStable();

    expect(host.equipment().availability).toBe('rented');
    expect(text('.default-state')).toBe('rented');
    expect(text('.onpush-state')).toBe('rented');

    expect(onPushCard.checks)
      .toBeGreaterThan(before);
  },
);
```

Ở đây `signal.update` trả **object mới**. Host được thông báo vì template đọc `equipment()`; khi host được check, input binding tới OnPush child đổi reference nên child cũng được đánh dấu đủ điều kiện check. Không cần đặt `ChangeDetectionStrategy.Default` cho mọi component để nhận được kết quả đúng.

## 8. Mutation tại chỗ: bài test dễ tạo kết luận sai nhất

### 8.1. Cùng object reference nhưng field bên trong khác

```ts
it('mutate object và bump parent: Default thấy, OnPush có thể skip',
  async () => {
    const {
      fixture, host, defaultCard, onPushCard, text,
    } = setup();

    const sameRef = host.equipment();
    const beforeDefault = defaultCard.checks;
    const beforeOnPush = onPushCard.checks;

    host.mutateAndBumpParent('rented');
    await fixture.whenStable();

    expect(host.equipment()).toBe(sameRef);
    expect(host.equipment().availability).toBe('rented');

    // Parent được notify nhờ pulse:
    expect(text('.host-pulse')).toBe('Pulse: 1');

    // Default được check theo lượt parent:
    expect(text('.default-state')).toBe('rented');
    expect(defaultCard.checks)
      .toBeGreaterThan(beforeDefault);

    // OnPush clean, input reference không đổi.
    expect(text('.onpush-state')).toBe('available');
    expect(onPushCard.checks).toBe(beforeOnPush);
  },
);
```

Cùng một object được đưa vào cả hai cards. Ở thời điểm test đã mutate property, **model** có `rented` nhưng template của OnPush còn hiển thị `available`. Đây là lỗi cập nhật bất biến/input reference, không phải chứng cứ “OnPush không dùng được với Signals”.

**Không mang phương thức `mutateAndBumpParent` vào production.** Nó cố tình vi phạm mô hình immutable để tạo thí nghiệm. Trong ứng dụng, cập nhật kiểu:

```ts
this.equipment.update(item => ({
  ...item,
  availability: 'rented',
}));
```

### 8.2. `signal.set(sameReference)` không giải quyết mutation

```ts
const equipment = signal<Equipment>({ ...CAMERA_A });
const same = equipment();

(same as { availability: Availability })
  .availability = 'rented';

equipment.set(same);
```

Theo mặc định, Signal dùng phép so sánh tương đương tham chiếu/`Object.is` để quyết định có thay đổi. `set` với cùng object reference thường **không phát notification mới**. Kể cả khi một lượt view check khác xảy ra, `computed` đã memoize dựa trên Signal này có thể không recompute vì Signal không nhận update theo đúng protocol.

**Thử nghiệm cần test cả derived data:** không chỉ đo field trực tiếp trong DOM mà còn đọc một `computed(() => equipment().availability)`; cách mutate+`set(same)` có thể để derived value stale.

### 8.3. Vì sao test chỉ gọi `fixture.detectChanges()` là chưa đủ?

Nếu test thủ công gọi `detectChanges` ngay sau mutation mà không kiểm tra notification, nó có thể thấy một số template đã đổi trong một lượt được ép check, đặc biệt với Default hoặc khi view đã dirty do trigger khác. Nhưng **ứng dụng thật** vẫn có thể không tự lên lịch check khi mutation đến từ callback ngoài Angular.

Hãy chia test:

1. **Data contract test:** cập nhật tạo object/array mới.
2. **Scheduling test:** thay đổi được Angular nhận thông báo và UI cập nhật sau `whenStable()`.
3. **View-check test:** Default và OnPush subtree được check/skip đúng.
4. **DOM test:** văn bản hoặc thuộc tính hiển thị đúng.

Không dùng kết quả của một tầng để tự động suy ra tầng khác.

## 9. Signal được đọc trong template OnPush

Một OnPush component có thể tự đọc Signal. Angular theo dõi Signal được đọc trong template để biết view phụ thuộc nó. Khi Signal thay đổi có ý nghĩa, Angular có thể đánh dấu view phù hợp để check.

### 9.1. Component độc lập

```ts
import {
  ChangeDetectionStrategy,
  Component,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-signal-badge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p class="availability">
      {{ availability() }}
    </p>
  `,
})
export class SignalBadge {
  readonly availability = signal<Availability>('available');

  markRented(): void {
    this.availability.set('rented');
  }
}
```

### 9.2. Test signal notification tự cập nhật OnPush

```ts
it('OnPush template đọc Signal nên tự cập nhật sau set',
  async () => {
    TestBed.configureTestingModule({
      imports: [SignalBadge],
    });

    const fixture = TestBed.createComponent(SignalBadge);
    fixture.detectChanges();

    const p = () =>
      (fixture.nativeElement as HTMLElement)
        .querySelector('.availability')?.textContent?.trim();

    expect(p()).toBe('available');

    fixture.componentInstance.markRented();
    await fixture.whenStable();

    expect(p()).toBe('rented');
  },
);
```

Không cần tự gọi `cdr.markForCheck()` trong `markRented` khi Signal được template theo dõi đúng. Nếu chỉ thay field thường mà không thông báo, câu chuyện khác.

### 9.3. `computed` phải có dependency rõ và thuần

```ts
import { computed, signal } from '@angular/core';

const items = signal<readonly Equipment[]>([CAMERA_A]);
const availableCount = computed(
  () => items().filter(x => x.availability === 'available').length,
);

expect(availableCount()).toBe(1);

items.set([{ ...CAMERA_A, availability: 'rented' }]);
expect(availableCount()).toBe(0);
```

`computed` là lazy/memoized: nó recompute khi được đọc sau dependency invalidation, không hứa chạy đúng một lần cho mỗi `set`. Không đặt HTTP call, DOM write hoặc logging nghiệp vụ trong `computed`; dùng instrumentation ở test riêng nếu cần đo số lần tính.

### 9.4. Equality policy có thể làm thay đổi hành vi

Signals có thể dùng equality function cấu hình trong những trường hợp được hỗ trợ. Một equality function coi hai trạng thái “bằng nhau” sẽ **ngăn notification** dù object mới khác reference. Vì vậy test should assert **data semantics + notification** thay vì cho rằng “object mới” luôn kích hoạt thay đổi bất kể Signal được cấu hình thế nào. Trong ví dụ, dùng equality mặc định.

## 10. Template event bên trong OnPush subtree

Một sự kiện template được Angular xử lý trong OnPush subtree là một nguyên nhân khiến subtree phù hợp để check. Vì vậy “OnPush chỉ thay đổi khi input mới” là sai.

### 10.1. Component có nút

```ts
import {
  ChangeDetectionStrategy,
  Component,
} from '@angular/core';

@Component({
  selector: 'app-click-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="increment()">
      Tăng
    </button>
    <p class="clicks">Lần bấm: {{ clicks }}</p>
  `,
})
export class ClickCard {
  clicks = 0;

  increment(): void {
    this.clicks++;
  }
}
```

### 10.2. Test event thực qua DOM

```ts
it('template click cập nhật field thường trong OnPush',
  async () => {
    TestBed.configureTestingModule({
      imports: [ClickCard],
    });

    const fixture = TestBed.createComponent(ClickCard);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const button = root.querySelector('button')!;
    const text = () =>
      root.querySelector('.clicks')?.textContent?.trim();

    expect(text()).toBe('Lần bấm: 0');

    button.click();
    await fixture.whenStable();

    expect(fixture.componentInstance.clicks).toBe(1);
    expect(text()).toBe('Lần bấm: 1');
  },
);
```

**Phân biệt:** gọi trực tiếp `fixture.componentInstance.increment()` trong test không tạo **DOM template event**. Nếu sau đó tự gọi `fixture.detectChanges()`, test có thể pass nhưng chưa chứng minh event của Angular đã thông báo cho OnPush. Để test trigger “event”, thực sự click qua DOM hoặc dispatch sự kiện tương đương.

### 10.3. Event ở một subtree không có nghĩa mọi OnPush sibling đều check

Trong cây có hai OnPush siblings, sự kiện trong child A có thể làm Angular kiểm tra những view liên quan trên đường đi nhưng **OnPush sibling B sạch** vẫn được skip. Một global profiler hiển thị “đã chạy CD” không đủ để khẳng định mọi card trong màn hình được check. Đo `ngDoCheck` ở từng subtree và xác định owner của event.

## 11. AsyncPipe và Observable: notification ở view đọc dữ liệu

`AsyncPipe` subscribe Observable trong template, lấy giá trị mới và làm view được đánh dấu để được kiểm tra. Nó cũng giải phóng subscription theo vòng đời view, thay vì component tự quản lý `subscribe` thủ công.

### 11.1. OnPush component với Subject

```ts
import {
  ChangeDetectionStrategy,
  Component,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Subject } from 'rxjs';

@Component({
  selector: 'app-async-badge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [AsyncPipe],
  template: `
    <p class="latest">
      {{ (latest$ | async) ?? 'chưa có' }}
    </p>
  `,
})
export class AsyncBadge {
  readonly latest$ = new Subject<string>();
}
```

### 11.2. Test emission khi không có input reference mới

```ts
it('AsyncPipe làm OnPush template cập nhật theo Observable',
  async () => {
    TestBed.configureTestingModule({
      imports: [AsyncBadge],
    });

    const fixture = TestBed.createComponent(AsyncBadge);
    fixture.detectChanges();

    const text = () =>
      (fixture.nativeElement as HTMLElement)
        .querySelector('.latest')?.textContent?.trim();

    expect(text()).toBe('chưa có');

    fixture.componentInstance.latest$.next('sẵn sàng');
    await fixture.whenStable();

    expect(text()).toBe('sẵn sàng');

    fixture.destroy();
  },
);
```

Không có input binding đổi; chính `AsyncPipe` giúp view nhận notification phù hợp. Với nguồn hot `Subject`, test phát `next` **sau khi** fixture đã render và AsyncPipe subscribe; emission xảy ra trước subscription sẽ bị mất, trừ khi source có replay.

### 11.3. AsyncPipe không đồng nghĩa cache hoặc chống trùng HTTP

Nếu template dùng cùng một cold HTTP Observable tại nhiều vị trí có thể tạo nhiều subscriptions, tùy cách Observable được tạo/tái sử dụng và share policy. `AsyncPipe` quản lý subscribe/teardown và view notification, **không tự đảm bảo network de-duplication, TTL hay query cache**. Khi cần chia sẻ, thiết kế một owner (facade/Store/resource) và cơ chế sharing phù hợp.

## 12. Subscribe thủ công vào Observable: thiếu thông báo sẽ ra sao?

Một OnPush component subscribe Observable nhưng chỉ gán field thường:

```ts
import {
  ChangeDetectionStrategy,
  ChangeDetectorRef,
  Component,
  inject,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

@Component({
  selector: 'app-manual-badge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p class="manual-label">{{ label }}</p>
  `,
})
export class ManualBadge {
  private readonly cdr = inject(ChangeDetectorRef);
  readonly messages$ = new Subject<string>();

  label = 'chưa có';

  constructor() {
    this.messages$.pipe(
      takeUntilDestroyed(),
    ).subscribe(message => {
      this.label = message;

      // Thông báo view thay đổi:
      this.cdr.markForCheck();
    });
  }
}
```

`takeUntilDestroyed` giúp quản lý **vòng đời subscription**, còn `markForCheck` giúp thông báo view. Chúng giải quyết **hai trách nhiệm khác nhau**. Chỉ có `takeUntilDestroyed` không bảo đảm OnPush view nhận được một lượt check sau khi field được gán ngoài những trigger khác.

### 12.1. Test correct implementation

```ts
it('manual subscribe + markForCheck làm OnPush cập nhật',
  async () => {
    TestBed.configureTestingModule({
      imports: [ManualBadge],
    });

    const fixture = TestBed.createComponent(ManualBadge);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;

    fixture.componentInstance.messages$.next('đã nhận');
    await fixture.whenStable();

    expect(root.querySelector('.manual-label')
      ?.textContent?.trim()).toBe('đã nhận');

    fixture.destroy();
  },
);
```

**Nếu xóa `this.cdr.markForCheck()`**, không mặc nhiên kết luận test sẽ pass nhờ một lượt Zone.js chạy đâu đó. Trong app có Zone.js, một task có thể lên lịch ứng dụng check nhưng OnPush subtree **sạch** vẫn có thể bị skip. Trong zoneless, plain field assignment còn không tự tạo notification. Test đúng nên tạo event qua gateway/fake, quan sát DOM sau `whenStable` và không ép CD trước assertion.

### 12.2. Dùng Signal hoặc AsyncPipe thay gán field khi phù hợp

Có thể đổi thành `readonly label = signal('chưa có')` và `label.set(message)` khi nhận data, template dùng `label()`. Nếu nguyên bản dữ liệu đã là Observable, `AsyncPipe` hoặc `toSignal` thường giảm việc quản lý subscription và `markForCheck` thủ công. Nhưng đừng tạo **hai sources of truth** bằng cách vừa giữ `label` writable vừa giữ một `label$` khác không có owner rõ ràng.

## 13. Zone.js và zoneless: cùng state update, khác đường scheduling

Đây là trục thứ hai của bài kiểm thử. Zone.js giúp Angular nhận biết nhiều async tasks xảy ra trong Angular zone và đi tới một lượt kiểm tra phù hợp. Trong zoneless, ứng dụng không nên dựa vào sự kiện “một timer/PROMISE callback chạy xong” để mặc định có change detection; cần nguồn notification mà Angular hỗ trợ, ví dụ Signal được template theo dõi, template/host listener, `AsyncPipe`, `markForCheck` hoặc cập nhật input qua API tương ứng.

### 13.1. Tình huống nguồn ngoài Angular thay một field thường

```ts
import { Component } from '@angular/core';

@Component({
  selector: 'app-plain-field',
  standalone: true,
  template: `
    <p class="plain-value">{{ value }}</p>
  `,
})
export class PlainField {
  value = 'ban đầu';

  externalCallback(value: string): void {
    // Giả lập callback do thư viện bên ngoài gọi:
    // chỉ thay dữ liệu, KHÔNG thông báo cho Angular.
    this.value = value;
  }
}
```

Dù component là Default, `externalCallback` không tự là “một template event”. Nếu nó được gọi trực tiếp bên ngoài một trigger mà Angular nhận biết, ứng dụng zoneless có thể giữ DOM cũ.

### 13.2. Test explicit zoneless, không ép check trước assertion

```ts
import {
  provideZonelessChangeDetection,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

it('zoneless: gán field thường không tự thông báo view',
  async () => {
    TestBed.configureTestingModule({
      imports: [PlainField],
      providers: [
        provideZonelessChangeDetection(),
      ],
    });

    const fixture = TestBed.createComponent(PlainField);
    fixture.detectChanges();

    const text = () =>
      (fixture.nativeElement as HTMLElement)
        .querySelector('.plain-value')?.textContent?.trim();

    expect(text()).toBe('ban đầu');

    // Gọi trực tiếp method: không có template event.
    fixture.componentInstance.externalCallback('đã đổi');

    await fixture.whenStable();

    // Không có notification mới để scheduler chạy.
    expect(text()).toBe('ban đầu');

    // Ép check để CHẨN ĐOÁN: data đúng, scheduling thiếu.
    fixture.detectChanges();
    expect(text()).toBe('đã đổi');
  },
);
```

Ví dụ này dành cho phiên bản Angular có `provideZonelessChangeDetection()`. Với các dự án dùng API thử nghiệm cũ, thay **đúng provider của phiên bản dự án**. Test cần chạy trong một environment thực sự cấu hình zoneless; đừng dùng test này để khẳng định mọi ứng dụng Zone.js đều có cùng behavior.

**Cách diễn giải:** việc `fixture.detectChanges()` cuối test làm DOM đổi cho thấy data đã đổi nhưng trước đó chưa có notification lập lịch. Không dùng bước chẩn đoán ấy để thay cho cơ chế tự cập nhật của sản phẩm.

### 13.3. Một Signal đọc trong template sẽ giải quyết notification

```ts
import {
  Component,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-signal-field',
  standalone: true,
  template: `
    <p class="signal-value">{{ value() }}</p>
  `,
})
export class SignalField {
  readonly value = signal('ban đầu');

  externalCallback(value: string): void {
    this.value.set(value);
  }
}
```

```ts
it('zoneless: Signal đổi làm template được cập nhật',
  async () => {
    TestBed.configureTestingModule({
      imports: [SignalField],
      providers: [
        provideZonelessChangeDetection(),
      ],
    });

    const fixture = TestBed.createComponent(SignalField);
    fixture.detectChanges();

    fixture.componentInstance.externalCallback('đã đổi');
    await fixture.whenStable();

    expect(
      (fixture.nativeElement as HTMLElement)
        .querySelector('.signal-value')
        ?.textContent?.trim(),
    ).toBe('đã đổi');
  },
);
```

Hai tests tương phản **cùng một thao tác bên ngoài template**, nhưng khác loại state được template đọc. Không hề phải đổi sang `ChangeDetectionStrategy.Default` hoặc kéo Zone.js trở lại chỉ để đọc một Signal.

### 13.4. `markForCheck` cũng là một notification quan trọng

```ts
import {
  ChangeDetectorRef,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-marked-field',
  standalone: true,
  template: `
    <p class="marked-value">{{ value }}</p>
  `,
})
export class MarkedField {
  private readonly cdr = inject(ChangeDetectorRef);

  value = 'ban đầu';

  externalCallback(value: string): void {
    this.value = value;
    this.cdr.markForCheck();
  }
}
```

Trong zoneless, `markForCheck()` là một trong những thông báo được Angular change detection scheduler hỗ trợ. Với OnPush, nó làm view đủ điều kiện được kiểm tra ở lượt thích hợp. Nó **không** phải lệnh render ngay lập tức; khi cần cập nhật ngay trong một vòng đời ngoại lệ và biết rõ owner, `detectChanges()` có semantics khác.

### 13.5. Zone.js vẫn không tự sửa input mutation của OnPush

Giả sử trong app có Zone.js, timer callback trong Angular zone khiến scheduler chạy một lượt. Nếu thẻ OnPush nhận một object reference không đổi và không được đánh dấu dirty, nó **vẫn có thể bị skip** dù root/default ancestors chạy change detection. Vì thế phải xác định lỗi nằm ở **scheduling** hay **view eligibility**; đừng giải thích mọi DOM stale bằng câu “thiếu Zone.js”.

### 13.6. Ma trận hai chiều

| Tình huống | Default + Zone-based scheduling | OnPush + Zone-based scheduling | Default + zoneless | OnPush + zoneless |
| --- | --- | --- | --- | --- |
| Template event thay field trong chính view | Thường được check | Được đánh dấu để check | Có notification | Có notification |
| Input binding nhận object reference mới | Được check khi parent được check | Thường được check do input mới | Cần lượt check được lên lịch | Input mới thuộc notification của Angular |
| Parent thay field lồng trong **cùng reference** | Default child có thể đọc giá trị mới ở lượt check | OnPush child sạch có thể skip | Không tự lên lịch chỉ từ mutation | Vừa không có notification vừa không đổi identity |
| Template đọc Signal và Signal có thay đổi | Reactive update được thông báo | OnPush view được đánh dấu | Reactive update được thông báo | Reactive update được thông báo |
| Observable emit qua `AsyncPipe` | AsyncPipe thông báo | AsyncPipe thông báo | AsyncPipe thông báo | AsyncPipe thông báo |
| Callback bên ngoài chỉ gán plain field | Có thể được check nếu callback được Zone.js theo dõi | Có thể bị skip | **Không bảo đảm** tự check | **Không bảo đảm** tự check |
| `cdr.markForCheck()` trên view attached | Đánh dấu view | Đánh dấu view | Thông báo Angular scheduler | Thông báo Angular scheduler |
| View `detach()` | Không thuộc lượt check bình thường | Không thuộc lượt check bình thường | Không thuộc lượt check bình thường | Không thuộc lượt check bình thường |

Bảng là **mô hình điều kiện**, không phải cam kết số lượt CD. Ví dụ “input mới” vẫn cần input đến đúng component qua Angular binding/setInput, không phải một object được thay bằng cách gán trực tiếp vào property mà Angular không biết.

## 14. `markForCheck`, `detectChanges`, `detach` và `reattach`

Bốn API của `ChangeDetectorRef` giải quyết các vấn đề khác nhau.

| API | Mục đích | Điều không được suy ra |
| --- | --- | --- |
| `markForCheck()` | Đánh dấu view/đường lên phù hợp để được kiểm tra trong lịch CD | Không ép DOM đổi ngay lập tức |
| `detectChanges()` | Kiểm tra view hiện tại và các view liên quan theo lệnh, trong phạm vi phù hợp | Không chứng minh tự động scheduling đang đúng |
| `detach()` | Tách view khỏi các lượt check bình thường của cây | Signal mới không tự làm view attached trở lại |
| `reattach()` | Đưa view về lại cây kiểm tra thông thường | Không có nghĩa mọi state đều được cập nhật tức thì nếu không có check/notification phù hợp |

### 14.1. Component thí nghiệm detached view

```ts
import {
  ChangeDetectionStrategy,
  ChangeDetectorRef,
  Component,
  inject,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-detached-badge',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p class="detached-label">{{ value() }}</p>
  `,
})
export class DetachedBadge {
  private readonly cdr = inject(ChangeDetectorRef);

  readonly value = signal('A');

  detach(): void {
    this.cdr.detach();
  }

  changeTo(value: string): void {
    this.value.set(value);
  }

  renderLocally(): void {
    this.cdr.detectChanges();
  }

  reattach(): void {
    this.cdr.reattach();
  }
}
```

### 14.2. Test attached → detached → local check → reattach

```ts
it('detached view không tự check nhưng detectChanges cục bộ vẫn chạy',
  async () => {
    TestBed.configureTestingModule({
      imports: [DetachedBadge],
    });

    const fixture = TestBed.createComponent(DetachedBadge);
    fixture.detectChanges();

    const badge = fixture.componentInstance;
    const text = () =>
      (fixture.nativeElement as HTMLElement)
        .querySelector('.detached-label')?.textContent?.trim();

    expect(text()).toBe('A');

    badge.detach();
    badge.changeTo('B');
    await fixture.whenStable();

    // View detached dù Signal đã đổi.
    expect(text()).toBe('A');

    badge.renderLocally();
    expect(text()).toBe('B');

    badge.reattach();
    badge.changeTo('C');
    await fixture.whenStable();

    expect(text()).toBe('C');
  },
);
```

Nếu đang detached, chỉ gọi `markForCheck` không thể được xem là tương đương `reattach`. Với những màn hình thật sự cần kiểm soát manually (ví dụ một phần dashboard cập nhật cực thường xuyên), phải thiết kế **scheduler local, cleanup, visibility và ownership** rõ, không dùng detach như tối ưu chung cho mọi màn hình.

### 14.3. Khi nào không nên dùng manual detectChanges?

Nếu ứng dụng dùng Signals/AsyncPipe đúng, cơ chế tự động đã nhận notification thì gọi `detectChanges()` trong mọi callback có thể tạo check dư, làm code khó test và che race. Hãy đo vấn đề trước. Manual detection có thể là công cụ cho tích hợp ngoại lệ, nhưng đừng biến nó thành workaround cho state modeling thiếu nhất quán.

## 15. Thay `@Input` bằng API đúng: `ComponentRef.setInput`

Có những test tạo component động hoặc dùng `TestBed.createComponent` trực tiếp mà không có parent binding. Khi đó, **gán property trực tiếp** không tương đương Angular cập nhật input qua framework.

### 15.1. Test input bằng `setInput`

```ts
it('ComponentRef.setInput thông báo OnPush về input mới',
  async () => {
    TestBed.configureTestingModule({
      imports: [OnPushEquipmentCard],
    });

    const fixture = TestBed.createComponent(OnPushEquipmentCard);

    fixture.componentRef.setInput(
      'equipment',
      CAMERA_A,
    );
    fixture.detectChanges();

    const p = () =>
      (fixture.nativeElement as HTMLElement)
        .querySelector('.onpush-state')?.textContent?.trim();

    expect(p()).toBe('available');

    fixture.componentRef.setInput('equipment', {
      ...CAMERA_A,
      availability: 'rented',
    });

    await fixture.whenStable();

    expect(p()).toBe('rented');
  },
);
```

`setInput` được Angular cung cấp cho trường hợp set input trên `ComponentRef`; với OnPush nó hỗ trợ notification phù hợp và vòng đời input change. Bản thân việc gán `fixture.componentInstance.equipment = newObject` không hứa đánh dấu OnPush view dirty hoặc gọi `ngOnChanges`.

### 15.2. Nếu input có cùng reference?

Nếu gọi `setInput('equipment', sameObject)` khi object đã bị mutate, API input vẫn có thể coi giá trị không đổi tùy equality semantics. Không dùng nó như cách “ép kiểm tra sâu” object. Hãy phát **immutable object** mới và test giá trị có ý nghĩa thay đổi.

### 15.3. Khi nào dùng host binding thay `setInput`?

Nếu đang kiểm tra sự thay đổi input từ parent, ưu tiên host `[equipment]="equipment()"` để mô phỏng flow thực. `setInput` phù hợp khi bạn chủ động tạo component bằng `ComponentRef` (dynamic component hoặc unit test isolated child). Không cần dựng cả route/store cho một component chỉ nhận input và render.

## 16. Signals, NgRx Store và SignalStore dưới OnPush

Reactive state có thể xuất phát từ nhiều nơi, nhưng quy tắc notification/UI vẫn cần được hiểu đúng.

### 16.1. NgRx Store `selectSignal`

Một component có thể đọc:

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';

// selectEquipmentVm phải được feature cung cấp.
@Component({
  selector: 'app-equipment-summary',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (equipmentVm(); as vm) {
      <p>{{ vm.total }}</p>
      <p>{{ vm.available }}</p>
    }
  `,
})
export class EquipmentSummaryComponent {
  private readonly store = inject(Store);

  readonly equipmentVm =
    this.store.selectSignal(selectEquipmentVm);
}
```

Đây là **mẫu tích hợp**; `selectEquipmentVm` không nằm trong các fixtures thí nghiệm mà được khai báo ở feature thực. OnPush component đọc `equipmentVm()` trong template; cập nhật selector result đúng semantics sẽ thông báo view phù hợp. Tuy vậy:

- Reducer phải trả state mới bất biến, không mutate entity/store state.
- Selector memoization/equality có thể giữ nguyên derived result nếu dữ liệu coi là không đổi.
- Một selector quá nặng vẫn có thể là bottleneck khi recompute.
- Không gán một copy writable `vmState` bên cạnh `selectSignal` chỉ để render.

### 16.2. NgRx SignalStore

SignalStore cung cấp Signal fields/`withComputed` derived values. Component OnPush đọc những Signals ấy tương tự Signal Angular thông thường. Dùng `patchState` và updaters bất biến theo contract, không mutate object từ `store.entities()`.

Khi SignalStore dùng `rxMethod` để nạp HTTP, **effect/network lifecycle** là một chiều khác với view checks. Một HTTP request có thể bị hủy bởi `switchMap`; change detection không tự biết phải hủy API cũ. Ngược lại, dù HTTP hoàn tất đúng, template vẫn có thể stale nếu kết quả ghi vào một object mutable không tạo notification.

### 16.3. Observable từ `Store.select` với AsyncPipe

```ts
// Trong component:
readonly vm$ = this.store.select(selectEquipmentVm);
```

Template:

```html
@if (vm$ | async; as vm) {
  <p>{{ vm.available }}</p>
}
```

`AsyncPipe` đánh dấu view theo emissions và cleanup khi view bị destroy. Trong một component OnPush, đây là cách hợp lệ để render Observable mà không cần tự subscribe rồi `markForCheck`. Dù vậy, một selector phát lại same reference hoặc reducer mutate object tại chỗ có thể làm logic memoization bỏ qua thay đổi kỳ vọng.

### 16.4. Không biến change detection thành công cụ sửa race

Giả sử user chuyển workspace W1 → W2, GET W1 trả muộn sau GET W2. Dù OnPush/Default/zoneless đều hoạt động đúng, nếu Effect/reducer chấp nhận outcome W1 lỗi thời thì UI vẫn hiển thị sai. Cần `switchMap`/request ID/scope guard và state machine đúng **trước** khi đo CD. Test stale data là test data-flow, không phải chỉ test view strategy.

## 17. Đồng bộ hóa trong Angular TestBed: phân biệt tác vụ và thông báo

Khi kiểm tra reactive UI, mục tiêu không phải “chờ đủ lâu” mà là **chờ đúng việc Angular đã được thông báo cần xử lý**.

### 17.1. Ba kiểu kiểm tra

| Kiểu thay đổi | Công cụ phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Pure `computed` | Đọc Signal trực tiếp | Không cần fixture/DOM |
| Signal được template theo dõi | `signal.set` → `await fixture.whenStable()` | Không ép check trước khi đánh giá notification |
| Observable phát đồng bộ qua `AsyncPipe` | `subject.next` → `await fixture.whenStable()` | Phải subscribe trước emission |
| HTTP test backend | `HttpTestingController.flush`, rồi quan sát state/DOM | Không gọi network thật |
| Timer theo Angular Zone.js | `fakeAsync/tick` hoặc `whenStable` theo harness | Không trộn giả lập thời gian tùy tiện |
| Native Promise | Deferred/await hoặc fakeAsync theo policy test | Microtask khác CD scheduler |
| Pure `ngDoCheck` benchmark | Instrumentation trong một lượt được kiểm soát | Số lần check không phải số paint |

### 17.2. `fixture.detectChanges()` rất cần thiết, nhưng dùng đúng mục đích

Nó phù hợp để:

- Render ban đầu và thiết lập input bindings.
- Kiểm chứng output khi chủ đích yêu cầu **manual check**.
- Kiểm tra render logic và template dưới một trạng thái đã biết.

Nó **không** đủ để chứng minh ứng dụng tự thông báo và schedule sau một timer/callback. Nếu test scheduling luôn ép check, nó có thể pass trong khi sản phẩm zoneless thật không tự cập nhật.

### 17.3. `fixture.whenStable()` không phải lệnh bảo đảm mọi API đã xong

Nếu một HTTP Observable đang pending, `whenStable()` không tự trả response. Nếu một Promise bên ngoài chưa resolve, nó cũng không phải cách hợp lệ để ép Promise hoàn tất. Dùng fake/`flush`/Deferred để hoàn thành async source, sau đó `whenStable()` để quan sát Angular đã xử lý notifications liên quan.

### 17.4. Không assert đúng chính xác “một check” khi không có contract

Scheduler có thể gộp hoặc thực hiện các lượt check vì lý do môi trường, lifecycle và version. Test tốt thường assert:

- OnPush clean **không tăng** trong một thí nghiệm có kiểm soát.
- Default được check **ít nhất một lần** sau parent notification.
- DOM đã tới giá trị đúng khi stable.
- Không phát sinh request/thao tác ngoài yêu cầu.

Nếu sản phẩm cần giới hạn render frequency, dùng benchmark/profiler có điều kiện rõ, không hardcode “OnPush phải chạy đúng một lần” trong mọi CI.

## 18. Test nguồn bất đồng bộ từ RxJS qua `toSignal` và OnPush

`AsyncPipe` là một cách đưa Observable vào template. Một cách khác là `toSignal` được khởi tạo trong injection context của service/facade. Việc phát Observable, biến đổi sang Signal và render OnPush cần được kiểm thử như **một pipeline dữ liệu**, chứ không chỉ test một setter trực tiếp.

### 18.1. Một port có thể thay fake

```ts
import { InjectionToken } from '@angular/core';
import type { Observable } from 'rxjs';

export type EquipmentFeed = Readonly<{
  items$: Observable<readonly Equipment[]>;
}>;

export const EQUIPMENT_FEED =
  new InjectionToken<EquipmentFeed>('EQUIPMENT_FEED');
```

### 18.2. Presenter tạo Signal từ Observable

```ts
import {
  Injectable,
  computed,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Injectable()
export class EquipmentPresenter {
  private readonly feed = inject(EQUIPMENT_FEED);

  readonly items = toSignal(this.feed.items$, {
    initialValue: [] as readonly Equipment[],
  });

  readonly availableCount = computed(() =>
    this.items().filter(
      item => item.availability === 'available',
    ).length,
  );
}
```

`toSignal` phải được tạo trong injection context hoặc được cung cấp injector hợp lệ. Nó subscribe vào Observable tại lúc tạo và gắn cleanup với owner. `computed` không subscribe thêm HTTP hay tự mở một nguồn thứ hai; nó đọc Signal đã có.

### 18.3. OnPush panel đọc hai Signals

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-feed-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [EquipmentPresenter],
  template: `
    <p class="feed-count">
      Có sẵn: {{ presenter.availableCount() }}
    </p>

    <ul>
      @for (item of presenter.items(); track item.id) {
        <li>{{ item.name }} – {{ item.availability }}</li>
      }
    </ul>
  `,
})
export class FeedPanel {
  readonly presenter = inject(EquipmentPresenter);
}
```

Provider `EquipmentPresenter` ở component scope: khi `FeedPanel` bị destroy, presenter cũng bị destroy. Nguồn `EQUIPMENT_FEED` có thể do route/test injector cung cấp; điều quan trọng là Signal subscription thuộc owner presenter.

### 18.4. Fake `Subject` do test điều khiển

```ts
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';

it('Observable emit làm OnPush panel đổi DOM qua toSignal',
  async () => {
    const source = new Subject<readonly Equipment[]>();

    TestBed.configureTestingModule({
      imports: [FeedPanel],
      providers: [
        {
          provide: EQUIPMENT_FEED,
          useValue: { items$: source.asObservable() },
        },
      ],
    });

    const fixture = TestBed.createComponent(FeedPanel);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const count = () =>
      root.querySelector('.feed-count')
        ?.textContent?.trim();

    expect(count()).toBe('Có sẵn: 0');

    source.next([CAMERA_A, LENS_B]);
    await fixture.whenStable();

    expect(count()).toBe('Có sẵn: 1');
    expect(root.textContent).toContain('Máy ảnh A');
    expect(root.textContent).toContain('Ống kính B');

    source.next([
      { ...CAMERA_A, availability: 'rented' },
      LENS_B,
    ]);
    await fixture.whenStable();

    expect(count()).toBe('Có sẵn: 0');
    fixture.destroy();
  },
);
```

Fake được phát từ **test**, không có real HTTP, real timer hay retry ngẫu nhiên. Assertions đọc **DOM sau notification**, không ép `detectChanges` giữa `source.next` và `whenStable`.

### 18.5. Test teardown có ý nghĩa riêng với change detection

```ts
import { Observable, Subscriber } from 'rxjs';

it('destroy panel cleanup toSignal subscription',
  () => {
    let cancelled = false;
    let sink: Subscriber<readonly Equipment[]> | null = null;

    const items$ = new Observable<readonly Equipment[]>(
      subscriber => {
        sink = subscriber;
        return () => {
          cancelled = true;
        };
      },
    );

    TestBed.configureTestingModule({
      imports: [FeedPanel],
      providers: [
        {
          provide: EQUIPMENT_FEED,
          useValue: { items$ },
        },
      ],
    });

    const fixture = TestBed.createComponent(FeedPanel);
    fixture.detectChanges();

    expect(sink).not.toBeNull();
    expect(cancelled).toBeFalse();

    fixture.destroy();

    expect(cancelled).toBeTrue();
  },
);
```

Cờ `cancelled` ở đây đại diện **teardown của subscription**, không nói backend đã hủy tác vụ ghi. Nếu sử dụng `shareReplay` với owner root hoặc một hot source dùng chung, teardown của panel không nhất thiết làm underlying source hoàn toàn dừng; phải test scope và sharing policy cụ thể.

### 18.6. Vì sao `initialValue` cần thiết?

`Subject` không phát ngay khi subscribe. `toSignal(source$, {initialValue:[]})` bảo đảm template có mảng rỗng để đọc trước khi request đầu hoàn tất. Không dùng `requireSync:true` với một Observable không phát đồng bộ; đó là invariant khác và có thể gây lỗi runtime.

### 18.7. Thay list immutable khác với mutate một item trong list cũ

Nếu fake phát **cùng array reference** đã mutate, việc Signal coi hai emissions có bằng nhau hay không còn tùy equality của `toSignal` và Angular, còn `computed` có thể memoized. Khi thiết kế Store/Signal selectors, giữ immutable updates để reference semantics rõ ràng:

```ts
const updated: readonly Equipment[] = [
  { ...CAMERA_A, availability: 'rented' },
  LENS_B,
];

source.next(updated);
```

Chỉ test “source đã next” chưa đủ; phải xác nhận downstream `items()/availableCount()` và DOM phản ánh đúng model mới.

## 19. Đo và chẩn đoán: counter khác profiler

Thí nghiệm `ngDoCheck` cho phép hỏi: **view nào được kiểm tra dưới một trigger cụ thể?** Để hỏi “ứng dụng nhanh hơn bao nhiêu?”, cần công cụ và số đo rộng hơn.

### 19.1. Quy trình profiling đáng tin

1. **Ghi baseline.** Chọn một hành vi cụ thể như chuyển bộ lọc, đổi trạng thái một thiết bị hoặc nhận 50 events/giây.
2. **Giữ dataset, viewport, browser, build mode giống nhau.** So sánh dev build với dev build, production với production.
3. **Ghi cây components và owner của state.** Parent Default hay OnPush? Các Signals được đọc ở đâu? Observable/AsyncPipe ở đâu?
4. **Dùng instrumentation tại component cần quan sát.** `ngDoCheck` counter, số lần mapper/computed được gọi nếu thực sự cần.
5. **Dùng Angular DevTools Profiler** (trong môi trường/cấu hình hỗ trợ) để quan sát các lượt change detection và các components tốn thời gian.
6. **Dùng Chrome DevTools Performance** để xem scripting, rendering, layout và paint. Một view được check ít hơn có thể không giảm thời gian đáng kể nếu bottleneck là layout hoặc parsing dữ liệu.
7. **Đổi một biến mỗi lần.** Ví dụ chỉ đổi một child từ Default sang OnPush hoặc đổi mutable update sang immutable.
8. **Đo nhiều lần**, so sánh phân bố thời gian và tránh kết luận từ một lượt máy đang rảnh.
9. **Đối chiếu correctness.** Test DOM, request count, trạng thái loading/error và teardown vẫn phải pass.
10. **Ghi rõ giới hạn.** Một test fixture có 60 cards không đại diện hoàn toàn cho dashboard thực có charts, images, virtualization và nhiều route.

### 19.2. Các chỉ số không thể thay nhau

| Metric | Đo điều gì | Không thể tự kết luận |
| --- | --- | --- |
| `ngDoCheck` count | Số lần hook được thực thi ở một component | Tổng thời gian render, số DOM writes |
| Số binding evaluations | Số lần biểu thức được đánh giá | Số layout/paint thực tế |
| Số Signal/computed recomputations | Công việc derived state | Có check view hay không |
| Angular DevTools CD duration | Chi phí CD theo profiler/runtime | Tổng latency phía server |
| Browser scripting time | JavaScript execution | Chính xác do Angular CD hết |
| Layout/paint | Công việc browser render | Có bị gây ra bởi view check nào |
| HTTP request count | Mức hoạt động network | Chắc chắn UI đúng/stale outcome |
| p95 interaction latency | Độ trễ cảm nhận của user theo thí nghiệm | Chỉ do OnPush/zoneless |

### 19.3. Không đo profiler bằng hiệu ứng phụ của production code

Một template method có side effect như tăng một counter có thể chính nó tạo thêm work và làm thay đổi hành vi kiểm tra. Dùng `ngDoCheck` và test instrumentation tạm thời, hoặc profiler trong dev environment. Trong production, giữ rendering logic **thuần** và state updates có owner rõ.

### 19.4. Quan sát recomputation của `computed` có giới hạn

```ts
import { computed, signal } from '@angular/core';

const count = signal(0);
let evaluations = 0;

const doubled = computed(() => {
  evaluations++;
  return count() * 2;
});

expect(doubled()).toBe(0);
expect(evaluations).toBe(1);

// Một số lượt view check khác không bắt computed
// recompute nếu dependency không thay đổi.
expect(doubled()).toBe(0);
expect(evaluations).toBe(1);

count.set(2);
expect(doubled()).toBe(4);
expect(evaluations).toBe(2);
```

Test này kiểm tra memoization cơ bản trong một phiên đọc controlled. Trong app lớn, tránh assert tuyệt đối số lần evaluations khi nhiều consumers, invalidations hoặc scheduler khác đang hoạt động; test behavior cần quan tâm là **derived value đúng** và không thực hiện side effect trong computed.

## 20. Một danh sách lớn: OnPush khác `@for track`

Giả sử một dashboard có **60 thẻ thiết bị**, mỗi thẻ nhận một `Equipment` qua input.

### 20.1. Cây component

```ts
import { Component, signal } from '@angular/core';

@Component({
  selector: 'app-equipment-list',
  standalone: true,
  imports: [OnPushEquipmentCard],
  template: `
    <p>Lượt kích hoạt: {{ pulse() }}</p>

    @for (item of items(); track item.id) {
      <app-onpush-card [equipment]="item" />
    }
  `,
})
export class EquipmentList {
  readonly pulse = signal(0);
  readonly items = signal<readonly Equipment[]>([
    CAMERA_A,
    LENS_B,
  ]);

  updateOne(id: string, availability: Availability): void {
    this.items.update(items => items.map(item =>
      item.id === id
        ? { ...item, availability }
        : item,
    ));
  }

  updateAllWithCopies(): void {
    this.items.update(items =>
      items.map(item => ({ ...item })),
    );
  }
}
```

### 20.2. Hai loại tối ưu khác nhau

- `@for (item of items(); track item.id)` giúp Angular giữ **identity của row DOM/component** khi collection đổi, thêm, xóa hoặc sắp xếp. Nó không tự ngăn một card OnPush được check nếu input mới.
- `ChangeDetectionStrategy.OnPush` giúp Angular có thể skip **clean view subtree**. Nó không tự quyết định track identity đúng cho một list.

Khi dùng index làm track key và re-order items, component/DOM có thể bị tái sử dụng theo vị trí không còn tương ứng entity ban đầu, làm internal state/focus không đi theo item đúng. Ưu tiên ID ổn định theo domain.

### 20.3. Kịch bản so sánh giả định

Với 60 cards ban đầu, parent có một lượt check hợp lệ:

| Hành động | 60 child Default | 60 child OnPush sạch | Nhận xét |
| --- | --- | --- | --- |
| Parent chỉ đổi `pulse` | Thường 60 child được check | Có thể skip cả 60 | Input không đổi |
| Một item được clone/đổi availability | Default children được check | Thường card có input ref mới được check | `@for track item.id` giữ identity |
| Clone **cả 60 objects** dù dữ liệu bằng nhau | Default children được check | 60 OnPush cards có thể check | New refs tạo công việc không cần |
| Mutate một item, giữ nguyên mảng/reference | Parent có thể được check qua trigger khác | Card OnPush có thể stale | Lỗi correctness |
| Click bên trong một card OnPush | Parent/path được notification | Card đó được check, các sibling sạch có thể skip | Event origin quan trọng |
| Thay Signal nhưng equality coi như bằng | Tùy trigger khác | Không có notification từ Signal update đó | Contract equality quan trọng |

Đây là **kỳ vọng logic trong thí nghiệm có kiểm soát**, không phải số đo profiler của một sản phẩm. Số lượt check thực có thể khác nếu có events, Signals, subscriptions, host bindings hoặc effects khác. **Không viết unit test cứng “60 Default, 1 OnPush” cho mọi version/mọi cây view;** kiểm tra đúng subtree và yếu tố trigger.

### 20.4. Immutable update không có nghĩa copy toàn bộ collection sâu

Để cập nhật một item:

```ts
items.update(current => current.map(item =>
  item.id === id
    ? { ...item, availability: 'rented' }
    : item,
));
```

Mảng mới được tạo, nhưng các items khác giữ nguyên object reference. Điều này giúp OnPush card của chúng không bị đánh dấu input mới một cách không cần thiết. Ngược lại, `items.map(item=>({...item}))` mỗi lần refresh tạo refs mới cho mọi item, tăng công việc dù nội dung không đổi.

### 20.5. `track` không bảo đảm query cache đúng

Nếu backend gửi kết quả workspace W1 sau khi UI đã chuyển W2, một `@for track item.id` hoàn hảo vẫn có thể render sai dữ liệu. Phải dùng RxJS cancellation, NgRx requestId guards và cache scope đúng. **Change detection performance là vấn đề khác data correctness.**

## 21. Quy trình chẩn đoán khi UI không cập nhật

Thay vì đổi tất cả components sang Default hoặc thêm `detectChanges` khắp nơi, hãy tìm nguyên nhân có hệ thống.

### 21.1. Cây quyết định

```mermaid
flowchart TD
    A[DOM không cập nhật] --> B{Source data thật sự đổi?}
    B -->|Không| X[Kiểm tra reducer / API / event source]
    B -->|Có| C{Có notification tới Angular?}
    C -->|Không| Y[Signal / AsyncPipe / markForCheck / input API]
    C -->|Có| D{View được check?}
    D -->|Không| E{OnPush clean hay detached?}
    E --> F[Đúng input identity / event owner / reattach]
    D -->|Có| G{Binding giá trị mới?}
    G -->|Không| H[Computed/equality/mutation/selector stale]
    G -->|Có| I[Kiểm tra DOM, track identity, CSS, timing]
```

### 21.2. Câu hỏi cụ thể theo từng bước

**Bước 1: Nguồn dữ liệu.** Một request mới có bị request cũ ghi đè? NgRx reducer có nhận action mới không? Một Signal `set` có bị equality chặn vì cùng reference không?

**Bước 2: Notification.** Thay đổi đến từ template event, Signal đọc trong view, AsyncPipe, input mới qua Angular hay callback thư viện bên ngoài gán plain field? Zoneless không giám sát mọi tác vụ tùy ý chỉ vì nó là async.

**Bước 3: View eligibility.** OnPush child có thực sự nhận input **new reference**? Signal có được đọc **trong template của child** hay chỉ ở service nhưng không có dependency với view? View có đang detached không? `markForCheck` có được gọi đúng instance `ChangeDetectorRef` không?

**Bước 4: Binding.** Một `computed` có bị giữ cache vì immutable protocol bị vi phạm? Selector NgRx có trả lại old reference? Một template pure pipe có nhận input ref khác không?

**Bước 5: DOM/browser.** `@for track` có dùng ID ổn định? Dữ liệu đã hiển thị nhưng phần tử bị CSS ẩn? Browser layout/paint có chậm dù CD nhanh? Khi test, đã thực sự chờ Angular stable sau notification chưa?

### 21.3. Khi nào cần Angular DevTools?

Nếu không xác định được view nào được check hoặc chi phí nằm ở đâu, dùng Profiler trong môi trường hỗ trợ để tìm đường kiểm tra tốn thời gian. Nếu vấn đề là **DOM stale sau mutation**, thường một test state/input identity có giá trị hơn profiler. Nếu vấn đề là **khung hình rơi** khi render 1.000 rows, kiểm tra list virtualization, selectors, change detection và browser layout/paint cùng lúc.

### 21.4. Khi nào cần test scheduler?

Nếu một vấn đề chỉ xuất hiện sau `debounceTime`, `switchMap`, timer hoặc `toObservable` stabilization, dùng `TestScheduler` hoặc fake sources phù hợp để kiểm tra **thời điểm emission**. Nhưng nếu Observable đã phát đúng mà OnPush không cập nhật, bài toán đang nằm ở notification/view eligibility; đừng cố thay lại flattening operator để chữa lỗi change detection.

## 22. Những anti-pattern làm sai cả hiệu năng lẫn kết quả test

### 22.1. Bảng các lỗi phổ biến

| Anti-pattern | Vì sao có vấn đề | Kiểm thử hoặc hướng sửa |
| --- | --- | --- |
| Coi `OnPush` là “chỉ kiểm tra đúng một lần” | Input/event/Signal/markForCheck vẫn có thể trigger | Test từng loại notification |
| Coi `Default` nghĩa là DOM luôn được ghi lại | Angular so sánh bindings, check ≠ DOM write | Đo checks và DOM riêng |
| Coi `OnPush` đồng nghĩa zoneless | View strategy khác scheduler | Ma trận hai chiều |
| Mutate object input và giữ cùng reference | OnPush có thể skip vì input không đổi | Immutable update và host fixture |
| `signal.set(sameObject)` sau mutate | Equality có thể không notify, computed stale | Kiểm tra ref và derived Signal |
| Đổi mọi component sang Default khi UI stale | Có thể che lỗi state/notification, tăng work | Chẩn đoán nguyên nhân trước |
| Thêm `cdr.detectChanges()` ở mọi callback | Tạo check cưỡng bức, khó biết ai sở hữu | Signal/AsyncPipe/markForCheck đúng ranh giới |
| Gọi `fixture.detectChanges()` ngay sau mutation | Che sự thiếu notification trong runtime | `whenStable` trước, manual detect để chẩn đoán sau |
| Dùng `fixture.whenStable()` như lệnh hoàn tất HTTP | Nó không tự trả response đang pending | `HttpTestingController.flush`/fake source |
| Dùng `setTimeout(200)` để “đợi UI” | Test chậm, flaky, không nêu event nào hoàn tất | Controlled fake + `whenStable` |
| Gán plain field trong callback ngoài Angular ở zoneless | Không có notification mặc định | Signal/markForCheck/đúng input API |
| Coi Zone.js sẽ luôn check OnPush child | Lượt app check không làm mọi child dirty | Test child view eligibility |
| Gọi component method thay vì click DOM để test event | Không kiểm tra Angular event wrapper | `button.click()`/dispatchEvent |
| Subscribe Observable rồi chỉ gán field thường | Có thể thiếu OnPush notification | AsyncPipe/Signal/markForCheck |
| Bỏ teardown của manual subscription | Leak hoặc callback sau destroy | `takeUntilDestroyed`/AsyncPipe |
| Dùng `toSignal(requireSync:true)` với HTTP async | Nguồn không phát đồng bộ khi subscribe | `initialValue`/union loading |
| Đổi provider root thành component rồi giả định vẫn share state | Mỗi instance có state riêng | Test provider scope và ownership |
| Truyền input qua gán property trực tiếp rồi kỳ vọng `ngOnChanges` | Bỏ qua API input update của Angular | Host binding/`ComponentRef.setInput` |
| Dùng `markForCheck` với detached view rồi chờ tự render | Detached vẫn bị loại khỏi cây | `reattach` hoặc local `detectChanges` có chủ đích |
| Clone mọi item mỗi lần chỉ để làm OnPush update | Gây dirty views không cần thiết | Clone đúng item đổi, giữ refs khác |
| `@for track $index` khi list có reorder | Identity theo vị trí có thể sai | Track ID ổn định |
| Tính lại filter/sort nặng trong template getter | Có thể chạy lại mỗi CD | `computed` hoặc memoized selector phù hợp |
| Dùng `computed` chứa side effect | Recompute lazy/khó dự đoán | Computed thuần, side effects ở owner |
| Đếm `ngDoCheck` để tuyên bố FPS cải thiện | Hook count không phải tổng rendering latency | Angular DevTools và Browser Performance |
| So sánh dev build với production build | Không cùng điều kiện đo | Giữ build/browser/dataset nhất quán |
| Hardcode “đúng một CD per Signal.set” | Scheduler có thể coalesce | Assert đúng state/DOM, không quá chặt về số lượt |
| Sửa change detection để che stale HTTP | Lỗi request ordering/ownership vẫn còn | `switchMap`/requestId/reducer tests |
| Xem UI client là bằng chứng quyền tenant | Frontend filter không phải authorization | Backend authorization contract |

### 22.2. Lỗi do template method tốn công

```ts
// Dễ gây tốn công nếu được gọi mỗi lần view check:
filteredItems(): Equipment[] {
  return this.items().filter(
    item => item.availability === 'available',
  );
}
```

Nếu template gọi `filteredItems()`, mỗi lượt check có thể tạo một mảng mới, khiến downstream bindings/child inputs thay đổi và làm tốn thêm công. Với Signals, dùng:

```ts
readonly filteredItems = computed(() =>
  this.items().filter(
    item => item.availability === 'available',
  ),
);
```

Sau đó template dùng `filteredItems()`. `computed` sẽ cache theo dependency semantics của Signal; không phải mọi view check đều cần chạy filter lại. Tuy nhiên, nếu mỗi lần update vẫn tạo object refs mới không cần thiết, memoization của computed không giải quyết triệt để overhead ở children.

### 22.3. Đếm số lượt Change Detection mà không xét dữ liệu cập nhật

Một benchmark có 60 OnPush cards nhận **đúng cùng reference** dù trạng thái bên trong đã mutate có thể cho số lượt check rất thấp. Nhưng UI đang hiển thị **dữ liệu sai**. Đó là “tối ưu” giả. Thứ tự ưu tiên:

1. Data/request ownership và state correctness.
2. Notification và view-check correctness.
3. DOM/UI correctness.
4. Performance sau khi correctness đã có test bảo vệ.

### 22.4. “Tắt Zone.js thì tất cả đều nhanh hơn” không phải kết luận hợp lệ

Zoneless thay cách Angular nhận notifications và lập lịch. Nó có thể giúp giảm overhead liên quan zone ở một số workloads, nhưng chuyển đổi có thể làm lộ những callback cũ chỉ gán plain fields. Cần kiểm kê event sources, third-party libraries, timers, manual subscriptions và test UI ở từng route. Không có một phép đo tổng quát đúng cho mọi ứng dụng.

## 23. Bài thực hành: ma trận change detection có thể kiểm chứng

Bài thực hành dùng **các fixtures của mục 4**, không yêu cầu thêm API thật hoặc đọc file khác.

### 23.1. Môi trường giả định

- Có một `ComparisonHost` chứa `DefaultEquipmentCard` và `OnPushEquipmentCard` cùng nhận CAM-A ở workspace W1.
- CAM-A ban đầu: `availability='available'`.
- `ComparisonHost.pulse` ban đầu bằng 0; parent template đọc `pulse()`.
- Mỗi test tạo **fixture mới**, render initial bằng `fixture.detectChanges()` đúng một lần rồi đo.
- Source bất đồng bộ độc lập là một `Subject<readonly Equipment[]>` từ mục 18; test phát thủ công.
- Để test zoneless, cung cấp `provideZonelessChangeDetection()` ở một suite độc lập tương thích với phiên bản Angular dùng trong dự án. Không thay provider giữa chừng trên một fixture đã tạo.
- Không dùng real HTTP hoặc real timers.
- `ngDoCheck` counter dùng cho kiểm chứng view được check/skip, không suy ra FPS.

### 23.2. Các kịch bản độc lập

| Case | Thao tác sau initial render | Kỳ vọng về model/DOM | Kỳ vọng về checks |
| --- | --- | --- | --- |
| A | `host.bumpParent()` | Pulse 1, trạng thái CAM-A vẫn available | Default child được check; OnPush sạch có thể skip |
| B | `host.updateImmutable('rented')` | Cả hai cards hiển thị rented | OnPush được check vì input reference mới |
| C | `host.mutateAndBumpParent('rented')` | Model rented; Default hiển thị rented; OnPush vẫn có thể available | OnPush skip nếu không trigger khác |
| D | Component OnPush có Signal `availability`; gọi `set('rented')` | Template hiển thị rented | View được thông báo bởi Signal |
| E | Click nút trong `ClickCard` OnPush | `clicks=1` và DOM “Lần bấm: 1” | OnPush được check do template event |
| F | `AsyncBadge.latest$.next('ready')` | DOM hiển thị ready | AsyncPipe đánh dấu view |
| G | `ManualBadge.messages$.next('ready')` | DOM hiển thị ready | `markForCheck` làm view eligible |
| H | PlainField trong zoneless: gọi `externalCallback('ready')` | Model ready, DOM có thể còn “ban đầu” cho tới explicit check | Không có notification tự động |
| I | SignalField trong zoneless: gọi `externalCallback('ready')` | DOM tự hiển thị ready khi stable | Có Signal notification |
| J | `DetachedBadge.detach()` rồi `changeTo('B')` | Model B nhưng DOM giữ A | View detached bị skip |
| K | `DetachedBadge.renderLocally()` | DOM chuyển B | Manual local check |
| L | `DetachedBadge.reattach()` rồi `changeTo('C')` | DOM chuyển C | View trở lại cây |
| M | `ComponentRef.setInput` trên OnPush card với object mới | DOM phản ánh input mới | Input notification |
| N | FeedPanel nhận [CAM-A,LENS-B], rồi CAM-A cloned thành rented | Count đổi 1 → 0; DOM đúng | OnPush Signal dependency cập nhật |
| O | Tạo list 60 cards; parent chỉ bump pulse | Không thay nội dung từng card | Default cards check, OnPush clean có thể skip |
| P | Cập nhật một item trong 60 bằng immutable update | Chỉ một row đổi availability | OnPush chỉ row nhận new object cần check trong mô hình tối giản |

Mỗi case nên là một `it(...)` riêng. Không cộng các `checks` của A với B/C hoặc giữ requests của một case sang case khác. Nếu môi trường có notifications khác phát đồng thời, ghi nhận và cô lập chúng trước khi tuyên bố OnPush skip đúng/chưa đúng.

### 23.3. Nhiệm vụ thực hành

1. Vẽ sơ đồ 5 tầng: update → notification → scheduling → view check → DOM.
2. Định nghĩa `Equipment`, `CAMERA_A` và một hàm immutable update.
3. Tạo `DefaultEquipmentCard`, `OnPushEquipmentCard` và host chung.
4. Dùng `ngDoCheck` counters; viết test A không hardcode tổng số lượt toàn ứng dụng.
5. Viết test B và C; giải thích vì sao cùng dữ liệu rented nhưng OnPush có thể hiển thị khác nhau.
6. Viết test D dùng Signal đọc trong OnPush template.
7. Viết test E bằng click DOM thật, không gọi trực tiếp method.
8. Viết test F/G với `AsyncPipe` và manual `markForCheck`.
9. Viết hai suite riêng cho H/I trong zoneless và xác nhận `whenStable` không thay dữ liệu source.
10. Viết tests J/K/L cho detach/local check/reattach.
11. Viết test M dùng `ComponentRef.setInput` thay vì gán property trực tiếp.
12. Dùng controlled Subject test N; bảo đảm count/DOM thay đổi mà không tự `detectChanges` ngay sau `next`.
13. Thiết kế list 60 cards theo `@for track item.id` và test O/P.
14. Nêu một tình huống `@for track` tốt nhưng Signal/Store dữ liệu vẫn stale do HTTP cũ.
15. Dùng Angular DevTools Profiler/Chrome Performance trong dự án thật để so sánh trước/sau OnPush trên cùng workload, ghi rõ các chỉ số đo được.
16. Viết một checklist cho migration từ Zone.js sang zoneless của một feature có timer, WebSocket, Promise và third-party events.
17. Giải thích vì sao `fixture.detectChanges()` ngay sau mọi callback có thể làm một test false-positive.
18. Với list 60 cards, giải thích tại sao clone toàn bộ objects mỗi lần có thể phá lợi thế skip child của OnPush dù data thực không đổi.
19. Phân biệt lỗi notification với lỗi stale API response và cách test mỗi lỗi.
20. Nêu trường hợp nên **không** thêm `cdr.detectChanges()` thủ công, dù muốn giảm số lượt check.

### 23.4. Bài mẫu: assertion về input identity và DOM

```ts
it('khi object input đổi, OnPush card phải render trạng thái mới',
  async () => {
    const { fixture, host, onPushCard, text } = setup();
    const previous = host.equipment();
    const beforeChecks = onPushCard.checks;

    host.updateImmutable('rented');
    await fixture.whenStable();

    expect(host.equipment()).not.toBe(previous);
    expect(text('.onpush-state')).toBe('rented');
    expect(onPushCard.checks)
      .toBeGreaterThan(beforeChecks);
  },
);
```

Test này đủ cụ thể để phát hiện một refactor thay `updateImmutable` bằng mutation tại chỗ. Nếu chỉ assert `host.equipment().availability==='rented'`, test sẽ bỏ sót lỗi input identity.

### 23.5. Bài mẫu: không được ép check trước khi đánh giá scheduling

```ts
it('Signal notification cập nhật DOM khi Angular stable',
  async () => {
    TestBed.configureTestingModule({
      imports: [SignalBadge],
    });

    const fixture = TestBed.createComponent(SignalBadge);
    fixture.detectChanges();

    const text = () =>
      (fixture.nativeElement as HTMLElement)
        .querySelector('.availability')?.textContent?.trim();

    fixture.componentInstance.markRented();

    // Không fixture.detectChanges() ở đây.
    await fixture.whenStable();

    expect(text()).toBe('rented');
  },
);
```

Nếu thêm `fixture.detectChanges()` trước `whenStable`, test có thể biến câu hỏi “Angular có tự nhận notification không?” thành “DOM có đúng khi tôi ép render không?”. Hai bài toán khác nhau.

## 24. Đáp án tự đối chiếu và diễn giải trade-off

### 24.1. Đáp án theo nhóm

**Nhóm input identity (A–C):**

- A: parent có notification từ `pulse`; Default child được check trong lượt phù hợp. OnPush sibling sạch với input reference không đổi có thể được skip.
- B: immutable update tạo Equipment object mới; input của OnPush thay reference và thẻ hiển thị rented.
- C: model bị mutate nhưng input giữ reference; Default thẻ có thể cập nhật khi parent được check; OnPush sạch có thể hiển thị available. Correct fix là immutable update, không đổi toàn bộ hệ thống về Default.

**Nhóm nguồn notification (D–I):**

- D: Signal được đọc trong template OnPush tạo reactive dependency; `set` giá trị mới thông báo view.
- E: template click nằm trong OnPush subtree, làm view được check; gọi method trực tiếp không kiểm tra trigger này.
- F: AsyncPipe là owner subscription của template và thông báo view khi Observable phát.
- G: manual subscription có thể nhận data nhưng không đủ để Angular check nếu không có thông báo; `markForCheck` là giải pháp phù hợp khi giữ field thường.
- H: trong zoneless, gán plain field ngoài trigger được Angular nhận biết không tự schedule. `fixture.detectChanges()` thủ công chỉ chứng minh data/view binding có thể render.
- I: Signal được template theo dõi là notification source hợp lệ cho zoneless.

**Nhóm view lifecycle (J–M):**

- J: view detached không được check trong traversal bình thường dù Signal thay đổi.
- K: `cdr.detectChanges()` thực hiện local check có chủ đích trên detached view.
- L: `cdr.reattach()` trả view về cây; Signal update tiếp theo có thể dẫn tới DOM mới.
- M: `ComponentRef.setInput` phản ánh cách Angular nhận input mới và đánh dấu OnPush đúng. Direct property assignment không tương đương.

**Nhóm dữ liệu lớn (N–P):**

- N: fake Observable phát immutable array mới; `toSignal` và `computed` cập nhật count, OnPush template phản ánh kết quả.
- O: với 60 cards sạch, parent pulse không làm tất cả OnPush cards trở nên dirty nếu input references không đổi.
- P: immutable update chỉ một item, các 59 refs khác vẫn giữ; OnPush cards khác có thể skip. `@for track item.id` giữ row identity chứ không tự giải quyết view notification.

### 24.2. Những khẳng định không nên ghi trong đáp án

- “OnPush **luôn** nhanh hơn Default đúng 60 lần.” Không có cơ sở: số checks không phải tổng thời gian.
- “Zoneless tự động nhanh hơn Zone.js trên mọi ứng dụng.” Không có cơ sở: cần benchmark thực.
- “Một Signal update luôn tạo đúng một CD cycle.” Không đúng khi scheduler coalesce hoặc có nhiều notifications.
- “AsyncPipe giải quyết mọi subscription sharing và cancellation.” Nó quản lý subscription của view, không thay source/cache policy.
- “Một event bên ngoài sẽ update OnPush miễn là có Zone.js.” Một app CD pass không đồng nghĩa OnPush view được đánh dấu dirty.
- “Dùng `markForCheck` sẽ làm view detached hiển thị ngay.” Detached view vẫn cần reattach hoặc local check.
- “Test được dữ liệu CAM-A ở W1 nghĩa là backend đã authorize W1.” UI test không chứng minh quyền server.
- “`fixture.detectChanges` có thể dùng để chứng minh automatic scheduling.” Nó là explicit check, không chứng minh tự động.

### 24.3. Kế hoạch migration đo lường được

Giả sử một feature hiện tại có 60 cards, 5 Signals, 2 HTTP observables và một third-party timer:

1. Ghi lại đường truyền dữ liệu và owner từng subscription.
2. Viết test input immutable và stale HTTP guard trước khi đổi strategy.
3. Đo checks/DOM correctness trên feature hiện tại.
4. Chuyển những cards phù hợp sang OnPush; không đổi state/cache/HTTP policy cùng lúc.
5. Test input changes, events, Signal emissions, AsyncPipe và destroy.
6. Nếu muốn zoneless, rà soát tất cả callbacks chỉ gán plain field; thay bằng Signals hoặc `markForCheck` theo owner.
7. Dùng một suite zoneless **độc lập** để kiểm tra scheduling, thay vì chỉ gọi `detectChanges` cưỡng bức.
8. Re-run regression với lỗi HTTP, request cũ đến muộn, route destroy và session scope.
9. Đo Angular DevTools/Chrome Performance cùng dataset và build type; so sánh p95 latency và UI responsiveness nếu có thể.
10. Nếu thay đổi không đem lại lợi ích rõ, giữ cấu trúc đơn giản nhất vẫn đáp ứng correctness và team maintainability.

## 25. Checklist kiểm tra thay đổi hành vi của change detection

### 25.1. Correctness

- [ ] Phân biệt rõ chiến lược `Default/OnPush` với scheduling `Zone.js/zoneless`.
- [ ] Dữ liệu input được cập nhật bất biến khi identity quyết định OnPush check.
- [ ] Không mutate object rồi `signal.set(sameReference)`.
- [ ] `computed`/selector chỉ derive dữ liệu, không giữ writable copies hoặc side effects.
- [ ] Có test Default child được check khi parent có notification.
- [ ] Có test OnPush sibling sạch có thể bị skip khi input giữ reference.
- [ ] Có test input immutable khiến OnPush view được check và DOM cập nhật.
- [ ] Có test Signal được template đọc cập nhật OnPush đúng.
- [ ] Có test template event bằng click DOM thực thay vì gọi thẳng method.
- [ ] Có test AsyncPipe và manual subscribe + `markForCheck`.
- [ ] Có test zoneless plain-field callback thiếu notification và Signal notification đúng.
- [ ] Có test detached view, local `detectChanges` và `reattach` khi feature sử dụng.
- [ ] Có test `ComponentRef.setInput` thay cho gán property trực tiếp.
- [ ] Có test đổi query/workspace không để HTTP cũ ghi đè state mới.
- [ ] DOM, loading/error và quyền sở hữu subscription được xác minh độc lập với số lần CD.

### 25.2. Chất lượng test

- [ ] Mỗi case tạo fixture mới, không cộng dồn counter/checks từ ca khác.
- [ ] Dùng `fixture.detectChanges()` để render initial/manual check có chủ đích.
- [ ] Khi đo tự động scheduling, không ép `detectChanges()` trước assertions.
- [ ] Dùng `await fixture.whenStable()` sau notification được Angular hỗ trợ.
- [ ] Không coi `whenStable()` là lệnh làm HTTP/Promise pending tự hoàn tất.
- [ ] Test sources bất đồng bộ qua Subject/fake/`HttpTestingController`/Deferred có owner.
- [ ] Không sleep một thời gian thật chỉ để chờ CD mà không biết source đã xong chưa.
- [ ] Test zoneless dùng provider phù hợp phiên bản Angular hiện hành.
- [ ] Có thể chứng minh harness đang chạy cùng loại scheduling mà test mô tả.
- [ ] `ngDoCheck` chỉ đo view checks, không được gọi là paint hay FPS metric.
- [ ] Tránh assert “đúng một lượt” nếu scheduler/version không cam kết.
- [ ] Test destroy/teardown xác định đúng root, route hoặc component scope.
- [ ] Các ví dụ cố tình mutate hoặc increment counter được gắn nhãn chỉ dành cho thí nghiệm.

### 25.3. Hiệu năng production

- [ ] Có workload cụ thể, không chỉ một component rỗng.
- [ ] `@for track item.id` với ID ổn định khi danh sách có reorder.
- [ ] Immutable update chỉ đổi reference của items thực sự bị sửa.
- [ ] Filter/sort/aggregation tốn công được memoize ở đúng boundary.
- [ ] Không nhân đôi HTTP subscription vì cùng source đọc ở nhiều nơi.
- [ ] Có Angular DevTools Profiler/browser Performance nếu muốn kết luận về latency.
- [ ] Baseline và candidate chạy cùng build mode, browser, viewport và dataset.
- [ ] Đo nhiều lần; không dùng một counter đơn lẻ để tuyên bố “nhanh hơn”.
- [ ] Đã đối chiếu regression về UI correctness, lỗi mạng và stale results.
- [ ] Nếu bottleneck là layout, paint hoặc network, không giả định chỉ đổi OnPush sẽ giải quyết.

## 26. Tổng kết

| Điều muốn xác minh | Trigger/test | Bằng chứng |
| --- | --- | --- |
| Default check khi parent notify | `pulse.update` ở host | `ngDoCheck` của child Default tăng |
| OnPush sạch được skip | Parent pulse, input giữ reference | Counter OnPush không tăng trong thí nghiệm cô lập |
| OnPush nhận input mới | Clone Equipment rồi bind | DOM và counter cập nhật |
| Mutation sai gây stale | Mutate cùng object rồi notify parent | Model có thể khác DOM OnPush |
| Signal thông báo view | `signal.set` được template đọc | DOM đúng sau `whenStable` |
| Event làm OnPush được check | Click nút thật trong subtree | Field và DOM cùng đổi |
| RxJS vào OnPush | `AsyncPipe` hoặc `toSignal` | DOM đổi khi fake emit |
| Manual subscribe với field thường | `markForCheck` | View được đánh dấu và cập nhật |
| Zoneless không bắt mọi callback | Plain field callback không notification | DOM có thể cũ dù model đã đổi |
| Detached view | `detach` rồi update Signal | DOM giữ cũ đến manual check/reattach |
| Dynamic input đúng | `ComponentRef.setInput` | OnPush nhận thay đổi |
| List lớn | Immutable update một item, track ID | Giữ identity và giảm checks không liên quan |
| Kết luận hiệu năng | Profiler với workload thực | Số liệu CD/scripting/layout/paint/latency có bối cảnh |

**Điểm cốt lõi:** `Default` và `OnPush` quyết định **view nào được kiểm tra** trong một lượt, còn Zone.js/zoneless cùng các notifications quyết định **khi nào Angular biết cần một lượt kiểm tra**. Input immutable, Signals, `AsyncPipe`, template events và `markForCheck` tạo đường cập nhật rõ ràng. `fixture.detectChanges()` là công cụ manual test, **không chứng minh automatic scheduling**. Hãy kiểm tra lần lượt **state đúng, notification đúng, view đúng, DOM đúng**, rồi đo profiler trước khi kết luận cấu hình thay đổi hiệu năng thực tế.





