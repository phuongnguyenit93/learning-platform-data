# Xác nhận cleanup khi phụ thuộc đổi hoặc owner bị hủy

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular tổ chức trạng thái và luồng sự kiện với **Signals, RxJS và NgRx**: kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử những chuyển đổi trạng thái. Chương **Kiểm thử Signals** đặt câu hỏi quan trọng: **khi dependency của effect đổi hoặc owner bị hủy, tài nguyên do lần chạy trước tạo ra có thật sự được dọn không?**

Bài học tập trung vào đề mục **“Xác nhận cleanup khi phụ thuộc đổi hoặc owner bị hủy”**. Chúng ta sẽ kiểm thử `effect((onCleanup) => ...)` của Angular, dùng fake Observable ghi nhận từng lần subscribe/unsubscribe và thử cả thay Signal lẫn destroy component.

Sau bài, bạn có thể:

1. Giải thích **effect execution, dependency tracking, rerun, cleanup và destroy**.
2. Viết `onCleanup` sở hữu đúng subscription/timer của **mỗi lần chạy effect**.
3. Kiểm thử thứ tự **setup A → cleanup A → setup B** khi dependency đổi.
4. Kiểm thử cleanup cuối sau `EffectRef.destroy()` hoặc `fixture.destroy()` của component cung cấp service.
5. Đồng bộ effects trong test bằng `TestBed.tick()` hoặc `fixture.detectChanges()` theo phiên bản Angular, không chờ ngẫu nhiên bằng `setTimeout`.
6. Chứng minh nguồn cũ không còn cập nhật state **và** subscription cũ đã được đóng.
7. Phân biệt `effect.onCleanup` với `DestroyRef.onDestroy`, `takeUntilDestroyed` và RxJS `finalize`.
8. Nhận biết dependency động, `untracked`, equality mặc định, và thay đổi Signal được gom trước một lượt effect.
9. Thiết kế cancellation/guard cho Promise, HTTP hoặc nguồn callback không thể hủy hoàn toàn.
10. Viết Jasmine/TestBed tests cho thay ID, chọn null, giá trị không đổi, owner bị hủy, hai owners và truy vấn A → B → A.

> **Bất biến cần chứng minh:** Khi effect chuyển từ nguồn A sang B, **A đã mất subscription thuộc effect đó**. Khi owner bị hủy, **B cũng được dọn**. Cleanup không được gọi chỉ vì component đọc lại giá trị, và không được bỏ sót khi effect thực sự bị destroy.

## 1. Vì sao cleanup quan trọng?

Một Angular effect có thể tạo tài nguyên khi chạy:

```ts
effect((onCleanup) => {
  const id = selectedCourseId();

  const subscription = feed.watch(id).subscribe(
    quote => updatePreview(quote)
  );

  onCleanup(() => {
    subscription.unsubscribe();
  });
});
```

Nếu không dọn, người dùng chọn C101 rồi C202 rồi C303 có thể tạo ba luồng:

```text
C101 → subscribe feed C101
C202 → subscribe feed C202 (C101 vẫn phát!)
C303 → subscribe feed C303 (C101 và C202 vẫn phát!)

Kết quả: nhiều tài nguyên cùng sống, dữ liệu cũ có thể ghi đè mới.
```

Với callback cleanup:

```text
C101 → setup C101
C202 → cleanup C101 → setup C202
C303 → cleanup C202 → setup C303
owner bị hủy → cleanup C303 → không setup mới
```

`onCleanup` là **hàm đăng ký callback** do Angular truyền vào effect body. Nó không phải một method trên Signal và cũng không phải một import riêng tên `onCleanup`.

### 1.1. Hai nguyên nhân cleanup khác nhau

**Rerun:** Dependency mà effect đọc đã đổi; Angular chạy effect lại. Cleanup của **lần chạy trước** xảy ra trước setup mới. Effect tiếp tục tồn tại.

**Destroy:** `EffectRef.destroy()` hoặc injection context sở hữu effect bị hủy; cleanup cuối được gọi, effect không còn theo dõi Signals.

Không đồng nhất hai trường hợp. Một test chuyển ID thành công **chưa chứng minh** owner destroy cũng đúng.

### 1.2. Thời điểm cleanup không nhất thiết là thời điểm `set`

```ts
selectedId.set('C202');

// Không suy ra cleanup đã chạy ngay tại dòng này.
// Angular đồng bộ effect trong change detection/effect scheduling.
TestBed.tick();

// Bây giờ kiểm tra state và teardown của lần effect trước.
```

Trong những phiên bản Angular hiện hành, `TestBed.tick()` đồng bộ change detection/effects cho testing environment. Tài liệu cũ có thể dùng `TestBed.flushEffects()`; API đó đã thay đổi theo phiên bản. Khi chuyển ví dụ sang dự án, đối chiếu dependency Angular đã pin.

### 1.3. Hủy subscription không bắt nguồn Observable phải complete

RxJS `subscription.unsubscribe()` ngừng theo dõi nguồn đối với consumer này. Nó **không tự gọi `complete()` cho observer**, không nhất thiết đóng một `Subject` chia sẻ và không chứng minh backend đã rollback thao tác. Test phải phân biệt **unsubscription** với **terminal notification**.

## 2. Timeline setup → cleanup → setup

Giả sử dependency `selectedId` đang là C101:

```text
T0  Angular chạy effect
    setup      : subscribe C101

T1  selectedId.set('C202')
    Angular đồng bộ effect:
    cleanup    : unsubscribe C101
    setup      : subscribe C202

T2  selectedId.set('C303')
    Angular đồng bộ effect:
    cleanup    : unsubscribe C202
    setup      : subscribe C303

T3  fixture.destroy() của owner
    cleanup    : unsubscribe C303
    KHÔNG setup nguồn mới
```

Các mốc trên biểu diễn **những lần effect đã thật sự chạy**. Nếu bạn gọi `set('C202')` rồi `set('C303')` trước khi effect được đồng bộ, Angular có thể chỉ nhìn thấy giá trị cuối là C303.

### 2.1. Bảng vòng đời

| Sự kiện | Effect rerun? | Callback cleanup của lần trước? |
| --- | --- | --- |
| Dependency đổi và effect được chạy lại | Có | Có, trước body mới |
| `set` bằng giá trị bằng theo Signal equality | Thường không | Không có rerun thì không có cleanup |
| Component đọc `computed()` nhiều lần | Không phải lý do effect rerun | Không |
| Gọi `EffectRef.destroy()` | Không tạo body mới | Có, nếu đã đăng ký |
| Injector sở hữu effect bị destroy | Không tạo body mới | Có theo automatic cleanup |
| Unsubscribe một Observable khác | Không nhất thiết | Không thay thế việc destroy effect |
| Dependency đổi nhưng effect đã destroy | Không | Không có effect sống để cleanup tiếp |

### 2.2. Đừng tạo cleanup giả

```ts
effect(() => {
  console.info('ID đang chọn:', selectedId());
});
```

Một effect chỉ log đồng bộ không nhất thiết có timer/subscription cần cleanup. `onCleanup` đặc biệt có ích khi effect **thiết lập tài nguyên hoặc tác vụ có vòng đời dài hơn một lần callback**.

## 3. Ownership và injection context

`effect()` yêu cầu Angular **injection context** hoặc một `Injector` được cung cấp qua options. Mặc định, Angular gắn cleanup với owner của effect.

| Nơi tạo effect | Owner điển hình | Cleanup cuối khi |
| --- | --- | --- |
| Field của component/directive | Component/directive | Instance bị destroy |
| Service provided trong `Component.providers` | Component injector | Component/injector destroy |
| Service provided ở route | Environment injector tương ứng | Injector thực sự destroy; có thể chịu ảnh hưởng route reuse |
| Service `providedIn:'root'` | Root injector | Application root destroy hoặc destroy effect thủ công |
| `TestBed.runInInjectionContext` | TestBed injector | TestBed teardown hoặc `EffectRef.destroy()` |
| `effect(...,{manualCleanup:true})` | Được quản lý thủ công | Phải gọi `EffectRef.destroy()` |

### 3.1. Component-scoped service

```ts
@Injectable()
export class CourseQuoteStore {
  private readonly connectionEffect = effect((onCleanup) => {
    // ...
  });
}

@Component({
  standalone: true,
  providers: [CourseQuoteStore],
  template: ''
})
export class CoursePageComponent {
  readonly store = inject(CourseQuoteStore);
}
```

Service có effect được tạo từ component injector. Đó là setup phù hợp để test `fixture.destroy()` đóng subscription của service.

### 3.2. Root service không chết khi đóng một view

```ts
@Injectable({ providedIn: 'root' })
export class GlobalFeedStore {
  private readonly effectRef = effect((onCleanup) => {
    // ...
  });
}
```

Nếu component con bị hủy nhưng root Store vẫn sống, effect **không tự bị destroy chỉ vì navigation**. Một test kỳ vọng root effect cleanup ngay khi component con hủy đã kiểm tra **sai ownership**, không phải lỗi Angular.

### 3.3. Route scope và reuse

Đừng mặc định điều hướng khỏi URL luôn destroy một route injector ngay tức thì. Cách định tuyến và reuse strategy có thể giữ injector sống; test phải tạo và hủy **đúng owner thực tế**.

## 4. Test đầu tiên: cleanup trước rerun và khi `EffectRef.destroy()`

Không cần HTTP hoặc DOM để kiểm tra hợp đồng vòng đời cơ bản.

```ts
// effect-lifecycle.spec.ts

import { effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

describe('effect onCleanup', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({});
  });

  it('cleanup trước rerun, cleanup cuối khi destroy', () => {
    const selectedId = signal('C101');
    const events: string[] = [];

    const ref = TestBed.runInInjectionContext(() =>
      effect((onCleanup) => {
        const id = selectedId();

        events.push('setup:' + id);

        onCleanup(() => {
          events.push('cleanup:' + id);
        });
      })
    );

    TestBed.tick();

    expect(events).toEqual(['setup:C101']);

    selectedId.set('C202');
    TestBed.tick();

    expect(events).toEqual([
      'setup:C101',
      'cleanup:C101',
      'setup:C202'
    ]);

    ref.destroy();

    expect(events).toEqual([
      'setup:C101',
      'cleanup:C101',
      'setup:C202',
      'cleanup:C202'
    ]);

    selectedId.set('C303');
    TestBed.tick();

    // Đã destroy: không có setup C303.
    expect(events).toEqual([
      'setup:C101',
      'cleanup:C101',
      'setup:C202',
      'cleanup:C202'
    ]);
  });
});
```

**Test này chứng minh:**

1. Effect setup C101 trong lần chạy đầu.
2. Sau dependency đổi và flush, cleanup C101 **đứng trước** setup C202.
3. `ref.destroy()` gọi cleanup C202 và ngăn các rerun tiếp theo.
4. Không có cleanup của C303 vì chưa từng có setup C303.

`EffectRef.destroy()` là phương thức chủ động; trong ứng dụng thông thường Angular có thể tự destroy effect khi owner bị hủy.

### 4.1. Vì sao phải flush trước khi assert?

Signals thông báo cần cập nhật, nhưng effects không được thiết kế để luôn chạy **đồng bộ ngay trong call stack của `set`**. Dùng `TestBed.tick()` trong code test hiện hành; với component effects có thể dùng `fixture.detectChanges()` theo Angular version. Đừng “chờ đại” 100 ms rồi mới xem cleanup đã xảy ra hay chưa.

### 4.2. Không đếm cleanup cho effect chưa từng chạy

Nếu bạn destroy trước khi Angular thực thi body lần đầu, chưa có tài nguyên và callback cleanup của lần đó để gọi. Một test đúng cần **xác minh setup đã diễn ra** rồi mới kỳ vọng cleanup.

## 5. Dựng ví dụ xuyên suốt: theo dõi báo giá khóa học

Một component hiển thị giá của **khóa học đang chọn**. Khi chọn C101, ta theo dõi feed C101; đổi sang C202 thì hủy C101 và bắt đầu C202. Khi component bị destroy, hủy C202.

### 5.1. Domain model

```ts
// course-quote.model.ts

export interface CourseQuote {
  readonly courseId: string;
  readonly amountVnd: number;
}

export type QuoteWatchStatus =
  | 'idle'
  | 'watching'
  | 'error';
```

`amountVnd` dùng đơn vị đồng Việt Nam. Các giá ở đây chỉ là dữ liệu thực hành, không phải giá giao dịch đã được backend xác nhận.

### 5.2. Port với DI token

```ts
// course-quote.port.ts

import { InjectionToken } from '@angular/core';
import { Observable } from 'rxjs';
import { CourseQuote } from './course-quote.model';

export interface CourseQuoteFeed {
  watch(courseId: string): Observable<CourseQuote>;
}

export const COURSE_QUOTE_FEED =
  new InjectionToken<CourseQuoteFeed>('Course Quote Feed');
```

Trong ứng dụng thật, một adapter có thể triển khai `watch` qua WebSocket/polling. Bài không giả định endpoint thật đã có. Test cung cấp fake feed, giúp kiểm tra subscribe/unsubscribe độc lập backend.

### 5.3. Store dùng `effect(onCleanup)`

```ts
// course-quote.store.ts

import {
  Injectable,
  computed,
  effect,
  inject,
  signal
} from '@angular/core';

import { COURSE_QUOTE_FEED } from './course-quote.port';
import {
  CourseQuote,
  QuoteWatchStatus
} from './course-quote.model';

@Injectable()
export class CourseQuoteStore {
  private readonly feed = inject(COURSE_QUOTE_FEED);

  private readonly _selectedId =
    signal<string | null>(null);
  private readonly _quote =
    signal<CourseQuote | null>(null);
  private readonly _status =
    signal<QuoteWatchStatus>('idle');

  readonly selectedId = this._selectedId.asReadonly();
  readonly quote = this._quote.asReadonly();
  readonly status = this._status.asReadonly();
  readonly hasQuote = computed(() =>
    this._quote() !== null
  );

  private readonly watchEffect = effect((onCleanup) => {
    // Dependency chính của effect:
    const courseId = this._selectedId();

    // Bỏ quote cũ khi chuyển sang khóa học mới.
    this._quote.set(null);

    if (courseId === null) {
      this._status.set('idle');
      return;
    }

    this._status.set('watching');

    const sub = this.feed.watch(courseId).subscribe({
      next: quote => {
        if (quote.courseId !== courseId) return;

        this._quote.set(quote);
      },
      error: () => {
        this._status.set('error');
      }
    });

    onCleanup(() => {
      sub.unsubscribe();
    });
  });

  selectCourse(courseId: string | null): void {
    if (courseId !== null && !courseId.trim()) return;

    this._selectedId.set(courseId);
  }
}
```

### 5.4. Đúng trách nhiệm, đúng dependency

- `_selectedId` là Signal nguồn, được **đọc** trong effect nên đổi ID tạo điều kiện rerun.
- `_quote` được **ghi** khi feed phát, không được đọc đồng bộ trong effect, nên cập nhật giá không gây reconnect.
- `_status` biểu diễn metadata UI; mặc định nó không là dependency vì body effect chỉ ghi nó.
- `sub` được tạo riêng cho một `courseId`, và callback `onCleanup` đóng đúng `sub` đó.
- `asReadonly()` không cấp quyền ghi state cho component.
- Effect chịu trách nhiệm **kết nối tới hệ thống ngoài**. Đừng tạo một effect khác chỉ để sao chép `quote` sang bản state thứ hai.

### 5.5. Giới hạn minh họa

Đoạn code biểu diễn feed error bằng `status='error'`. Một Observable đã phát terminal error sẽ tự kết thúc subscription; muốn reconnect cần chiến lược retry/trigger lại có kiểm soát. Production có thể thêm trạng thái `ended` cho feed complete và validation dữ liệu runtime.

Nếu `feed.watch` throw đồng bộ **trước khi trả Observable**, effect cần xử lý setup error và cleanup những tài nguyên đã được tạo trước đó. Không giả định `onCleanup` có thể dọn một subscription **chưa được tạo ra**.

## 6. Fake feed ghi nhận subscribe/unsubscribe

Nếu mock dùng `of(quote)`, Observable có thể complete ngay khi subscribe. Khi đó subscription đã tự kết thúc trước lúc dependency đổi, nên việc assert hủy khi rerun không chứng minh được điều gì. Ta cần fake source **giữ subscription mở**.

### 6.1. Fake bằng `Subject` cho từng ID

```ts
// fake-course-quote-feed.ts

import { Observable, Subject } from 'rxjs';
import { CourseQuote } from './course-quote.model';
import { CourseQuoteFeed } from './course-quote.port';

export class FakeCourseQuoteFeed implements CourseQuoteFeed {
  readonly opened: string[] = [];
  readonly closed: string[] = [];

  private readonly subjects =
    new Map<string, Subject<CourseQuote>>();

  private subjectFor(courseId: string): Subject<CourseQuote> {
    let source = this.subjects.get(courseId);

    if (!source) {
      source = new Subject<CourseQuote>();
      this.subjects.set(courseId, source);
    }

    return source;
  }

  watch(courseId: string): Observable<CourseQuote> {
    return new Observable<CourseQuote>(observer => {
      // Được ghi khi subscription THỰC SỰ bắt đầu.
      this.opened.push(courseId);

      const sub =
        this.subjectFor(courseId).subscribe(observer);

      // Teardown callback của Observable subscription.
      return () => {
        this.closed.push(courseId);
        sub.unsubscribe();
      };
    });
  }

  emit(courseId: string, amountVnd: number): void {
    this.subjectFor(courseId).next({
      courseId,
      amountVnd
    });
  }
}
```

### 6.2. Vì sao không gọi `subject.complete()` trong teardown?

`Subject` có thể được chia sẻ bởi nhiều subscribers. Hủy một subscriber **không** nên complete nguồn cho những consumers còn lại. `sub.unsubscribe()` dừng đúng consumer, còn Subject vẫn phát nếu có người lắng nghe.

### 6.3. Nhìn hai mảng fake

`opened` phản ánh **những subscription đã bắt đầu**. `closed` phản ánh **những teardown đã thực thi**. Một test đọc hai mảng này có thể bắt cả lỗi leak và lỗi subscribe trùng.

Trong mỗi `beforeEach` cần `new FakeCourseQuoteFeed()`, không dùng một singleton fake tích lũy lịch sử từ các test khác.

## 7. Kiểm thử dependency đổi: cleanup A trước khi subscribe B

### 7.1. Setup TestBed

```ts
// course-quote.store.spec.ts

import { TestBed } from '@angular/core/testing';
import { COURSE_QUOTE_FEED } from './course-quote.port';
import { CourseQuoteStore } from './course-quote.store';
import { FakeCourseQuoteFeed } from './fake-course-quote-feed';

describe('CourseQuoteStore cleanup', () => {
  let feed: FakeCourseQuoteFeed;
  let store: CourseQuoteStore;

  beforeEach(() => {
    feed = new FakeCourseQuoteFeed();

    TestBed.configureTestingModule({
      providers: [
        CourseQuoteStore,
        { provide: COURSE_QUOTE_FEED, useValue: feed }
      ]
    });

    store = TestBed.inject(CourseQuoteStore);

    // Chạy effect ban đầu: selectedId null.
    TestBed.tick();
  });

  it('hủy C101 rồi mới theo dõi C202', () => {
    store.selectCourse('C101');
    TestBed.tick();

    expect(feed.opened).toEqual(['C101']);
    expect(feed.closed).toEqual([]);

    feed.emit('C101', 250_000);

    expect(store.quote()).toEqual({
      courseId: 'C101',
      amountVnd: 250_000
    });

    store.selectCourse('C202');
    TestBed.tick();

    expect(feed.opened).toEqual(['C101', 'C202']);
    expect(feed.closed).toEqual(['C101']);
    expect(store.quote()).toBeNull();

    // C101 không còn subscription của store.
    feed.emit('C101', 999_000);
    expect(store.quote()).toBeNull();

    feed.emit('C202', 180_000);
    expect(store.quote()).toEqual({
      courseId: 'C202',
      amountVnd: 180_000
    });
  });
});
```

### 7.2. Hai loại assert phải đi cùng nhau

`expect(feed.closed).toEqual(['C101'])` chứng minh **subscription cũ đã teardown**.

`expect(store.quote()).toBeNull()` sau khi fake C101 phát tiếp chứng minh **state không còn nhận dữ liệu cũ**.

Nếu chỉ test state, code có thể giữ subscription cũ nhưng lọc event bằng ID, UI đúng trong lúc resource leak. Nếu chỉ test teardown, các writer khác vẫn có thể ghi dữ liệu sai. Hai invariant này **bổ sung nhau**.

### 7.3. Xác minh chính xác thứ tự setup/cleanup

```ts
const events: string[] = [];

class TracingFeed implements CourseQuoteFeed {
  watch(id: string): Observable<CourseQuote> {
    return new Observable(() => {
      events.push('subscribe:' + id);

      return () => events.push('unsubscribe:' + id);
    });
  }
}
```

Sau khi chọn C101 rồi C202 (flush ở giữa), thứ tự kỳ vọng:

```text
subscribe:C101
unsubscribe:C101
subscribe:C202
```

Angular chạy cleanup của lần trước **trước body effect lần kế**, do đó không cần đợi C202 tự emit mới xác nhận subscription C101 đã đóng.

## 8. Test cùng giá trị và chọn null

### 8.1. Gửi lại cùng ID không reconnect

```ts
it('same ID không tạo rerun/subscribe mới', () => {
  store.selectCourse('C101');
  TestBed.tick();

  store.selectCourse('C101');
  TestBed.tick();

  expect(feed.opened).toEqual(['C101']);
  expect(feed.closed).toEqual([]);
});
```

Angular `signal` mặc định dùng equality tương đương `Object.is`. Nếu set cùng giá trị string C101, effect không được schedule rerun do signal đó. Nếu state là object, `set({id:'C101'})` có thể tạo reference mới và gây rerun dù ID bên trong giống nhau; khi cần, dùng primitive ID hoặc custom equality có ý nghĩa nghiệp vụ.

### 8.2. Chọn null phải đóng nguồn hiện hành

```ts
it('null cleanup nguồn hiện hành và không setup nguồn khác', () => {
  store.selectCourse('C101');
  TestBed.tick();

  feed.emit('C101', 250_000);

  store.selectCourse(null);
  TestBed.tick();

  expect(feed.opened).toEqual(['C101']);
  expect(feed.closed).toEqual(['C101']);

  expect(store.selectedId()).toBeNull();
  expect(store.quote()).toBeNull();
  expect(store.status()).toBe('idle');

  feed.emit('C101', 999_000);
  expect(store.quote()).toBeNull();
});
```

Khi branch `courseId===null` chạy, callback cleanup C101 đã được thực thi **trước** branch đó. Vì không còn resource, effect không đăng ký callback mới cho branch null.

### 8.3. ID không hợp lệ không tạo nguồn giả

```ts
it('chuỗi rỗng không làm store subscribe', () => {
  store.selectCourse('   ');
  TestBed.tick();

  expect(store.selectedId()).toBeNull();
  expect(feed.opened).toEqual([]);
  expect(feed.closed).toEqual([]);
});
```

Đây là validation command, không phải trách nhiệm của `onCleanup`. Không cho input rác làm effect mở một feed có khóa sai.

## 9. Test destroy owner bằng component fixture

### 9.1. Host component sở hữu Store

```ts
// course-quote-host.component.ts

import { Component, inject } from '@angular/core';
import { CourseQuoteStore } from './course-quote.store';

@Component({
  standalone: true,
  selector: 'app-course-quote-host',
  providers: [CourseQuoteStore],
  template: `
    <p>Đang chọn: {{ store.selectedId() ?? 'Chưa chọn' }}</p>
    <p>Giá: {{ store.quote()?.amountVnd ?? '—' }}</p>
  `
})
export class CourseQuoteHostComponent {
  readonly store = inject(CourseQuoteStore);
}
```

Component **provide trực tiếp** Store nên effect trong Store chịu ownership của component provider scope. Đây là khác biệt quan trọng so với một root-provided service.

### 9.2. Test destroy khi subscription đang mở

```ts
// course-quote-host.component.spec.ts

import { TestBed } from '@angular/core/testing';
import {
  CourseQuoteHostComponent
} from './course-quote-host.component';
import { COURSE_QUOTE_FEED } from './course-quote.port';
import { FakeCourseQuoteFeed } from './fake-course-quote-feed';

describe('CourseQuoteHostComponent owner destroy', () => {
  it('hủy feed cuối cùng khi fixture.destroy()', () => {
    const feed = new FakeCourseQuoteFeed();

    TestBed.configureTestingModule({
      imports: [CourseQuoteHostComponent],
      providers: [
        { provide: COURSE_QUOTE_FEED, useValue: feed }
      ]
    });

    const fixture = TestBed.createComponent(
      CourseQuoteHostComponent
    );

    fixture.detectChanges();

    const store = fixture.componentInstance.store;

    store.selectCourse('C101');
    TestBed.tick();

    expect(feed.opened).toEqual(['C101']);
    expect(feed.closed).toEqual([]);

    fixture.destroy();

    expect(feed.closed).toEqual(['C101']);
  });
});
```

### 9.3. Chú ý đọc đúng store instance

`CourseQuoteStore` nằm trong `providers` của host component. Nếu gọi `TestBed.inject(CourseQuoteStore)` từ root injector, bạn **không nhất thiết nhận cùng instance**. Trong test owner destroy, dùng `fixture.componentInstance.store` để chắc chắn đang kiểm tra instance thực sự thuộc fixture.

### 9.4. Sau destroy, source cũ không còn consumer của owner

Có thể bổ sung trong test:

```ts
const quoteBefore = store.quote();

feed.emit('C101', 999_000);

expect(store.quote()).toEqual(quoteBefore);
```

Assert này chỉ nhằm xác nhận fake feed không còn subscription; **không** có nghĩa ứng dụng được khuyến khích tiếp tục dùng Store sau khi owner đã destroy.

## 10. Test hai owners độc lập

Khi hai component cùng dùng một custom Store với component-scoped providers, hủy A **không** được hủy B.

```ts
it('destroy host A không hủy subscription của host B', () => {
  const feed = new FakeCourseQuoteFeed();

  TestBed.configureTestingModule({
    imports: [CourseQuoteHostComponent],
    providers: [
      { provide: COURSE_QUOTE_FEED, useValue: feed }
    ]
  });

  const fixtureA = TestBed.createComponent(
    CourseQuoteHostComponent
  );

  const fixtureB = TestBed.createComponent(
    CourseQuoteHostComponent
  );

  fixtureA.detectChanges();
  fixtureB.detectChanges();

  fixtureA.componentInstance.store.selectCourse('C101');
  fixtureB.componentInstance.store.selectCourse('C202');
  TestBed.tick();

  expect(feed.opened).toEqual(['C101', 'C202']);

  fixtureA.destroy();
  expect(feed.closed).toEqual(['C101']);

  feed.emit('C202', 180_000);

  expect(fixtureB.componentInstance.store.quote()).toEqual({
    courseId: 'C202',
    amountVnd: 180_000
  });

  fixtureB.destroy();
  expect(feed.closed).toEqual(['C101', 'C202']);
});
```

**Điểm kiểm tra:** `CourseQuoteFeed` fake nằm root và có thể được chia sẻ, nhưng mỗi subscription có teardown riêng. Nếu Store gọi `subject.complete()` trong cleanup của A, B có thể mất dữ liệu — đó là lỗi ownership của producer chung.


## 11. Dynamic dependencies: chỉ những Signals đã đọc mới kích hoạt rerun

Angular theo dõi các Signals được effect **đọc trong lần thực thi hiện tại**. Với các nhánh điều kiện, tập phụ thuộc có thể thay đổi qua từng lần chạy.

### 11.1. Ví dụ có điều kiện bật/tắt feed

```ts
import { effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

const enabled = signal(false);
const selectedId = signal('C101');

const events: string[] = [];

const ref = TestBed.runInInjectionContext(() =>
  effect((onCleanup) => {
    const active = enabled();

    if (!active) {
      events.push('disabled');
      return;
    }

    const id = selectedId();
    events.push('setup:' + id);

    onCleanup(() => {
      events.push('cleanup:' + id);
    });
  })
);
```

Khi `enabled=false`, effect **không đọc `selectedId()`**. Thay ID lúc đó không là lý do để chạy lại effect.

### 11.2. Test dynamic dependencies

```ts
TestBed.tick();

expect(events).toEqual(['disabled']);

selectedId.set('C202');
TestBed.tick();

// Chưa track selectedId trong nhánh disabled.
expect(events).toEqual(['disabled']);

enabled.set(true);
TestBed.tick();

expect(events).toEqual([
  'disabled',
  'setup:C202'
]);

selectedId.set('C303');
TestBed.tick();

expect(events).toEqual([
  'disabled',
  'setup:C202',
  'cleanup:C202',
  'setup:C303'
]);

enabled.set(false);
TestBed.tick();

expect(events).toEqual([
  'disabled',
  'setup:C202',
  'cleanup:C202',
  'setup:C303',
  'cleanup:C303',
  'disabled'
]);

ref.destroy();
```

Trong rerun thứ hai và thứ ba, cleanup chạy **trước khi effect body mới bắt đầu**. Vì vậy sự kiện `cleanup:C303` đứng trước `disabled` ở lần cuối.

### 11.3. Dependency bị bỏ theo nhánh mới

Sau khi `enabled=false`, ID không còn được đọc; thay `selectedId` thêm lần nữa cũng không gây rerun. Khi `enabled=true` trở lại, effect đọc **ID hiện hành mới nhất**.

Đừng kiểm thử dependency graph như một danh sách tĩnh mọi Signals xuất hiện ở mọi nhánh code. Nó là **tập các Signals đã được đọc trong lần chạy gần nhất**.

## 12. Nhiều lần `set` trước một lượt đồng bộ có thể được gom

Angular effects thường không chạy đồng bộ sau từng `set`. Nếu dependency đổi liên tiếp trước khi effect được đồng bộ, nó có thể chỉ quan sát giá trị cuối.

### 12.1. Test các thay đổi dồn trong một tick

```ts
it('không tạo subscription cho giá trị chưa từng setup', () => {
  const selectedId = signal('C101');
  const events: string[] = [];

  const ref = TestBed.runInInjectionContext(() =>
    effect((onCleanup) => {
      const id = selectedId();

      events.push('setup:' + id);

      onCleanup(() => {
        events.push('cleanup:' + id);
      });
    })
  );

  TestBed.tick();

  selectedId.set('C202');
  selectedId.set('C303');
  selectedId.set('C404');

  TestBed.tick();

  expect(events).toEqual([
    'setup:C101',
    'cleanup:C101',
    'setup:C404'
  ]);

  ref.destroy();

  expect(events.at(-1)).toBe('cleanup:C404');
});
```

**Không** viết kỳ vọng cleanup C202/C303 trong test này, bởi không có setup C202/C303 nếu Angular đã gom những thay đổi trước lần chạy tiếp theo.

### 12.2. Nếu cần kiểm tra từng bước, phải flush ở giữa

```ts
selectedId.set('C202');
TestBed.tick(); // setup C202, cleanup C101

selectedId.set('C303');
TestBed.tick(); // setup C303, cleanup C202

selectedId.set('C404');
TestBed.tick(); // setup C404, cleanup C303
```

Trường hợp ứng dụng cần **mỗi sự kiện không được mất**, Signals có thể không phải event queue phù hợp. Dùng RxJS Observable/Subject hoặc command stream khi cần bảo toàn từng event, còn Signals phù hợp trạng thái **giá trị hiện hành**.

### 12.3. A → B → A trước khi effect chạy

```ts
selectedId.set('C202');
selectedId.set('C101');
TestBed.tick();
```

Nếu effect lần trước đã quan sát C101, trạng thái cuối lại là C101, Angular có thể không thực hiện một lần setup B nào. Không nên dựng test “phải đóng A và mở B rồi lại mở A” mà không đồng bộ giữa ba lần chuyển.

Đối với callback bất đồng bộ thực sự đã gửi đi từ lần A trước, cần request identity/guard riêng nếu nguồn không hỗ trợ cancellation.

## 13. `untracked` ngăn phụ thuộc phát sinh ngoài ý định

Một helper logger có thể ngầm đọc Signal `loggingLevel()`. Nếu effect gọi nó trong context đang track dependency, việc đổi level có thể khiến effect **reconnect feed** mà người viết không mong muốn.

### 13.1. Mẫu có `untracked`

```ts
import {
  effect,
  untracked
} from '@angular/core';

effect((onCleanup) => {
  const courseId = selectedId();

  untracked(() => {
    logger.logConnection(courseId);
  });

  const sub = feed.watch(courseId).subscribe();

  onCleanup(() => {
    sub.unsubscribe();
  });
});
```

Chỉ `selectedId` là dependency chủ ý. Nếu `logger.logConnection` gián tiếp đọc `loggingLevel()` trong `untracked`, thay logging level không buộc effect mở lại subscription.

### 13.2. Test tránh reconnect khi logger setting đổi

Dùng fake logger có Signal `level`, gọi `level()` trong `logConnection`, nhưng bọc lời gọi bằng `untracked`. Sau setup C101:

1. `logger.level.set('debug')`.
2. `TestBed.tick()`.
3. `feed.opened` vẫn chỉ `['C101']`.
4. `feed.closed` vẫn rỗng.

Nếu bỏ `untracked` và logger đọc level khi effect đang chạy, nó có thể trở thành dependency mới; test sẽ bắt được subscribe lại.

### 13.3. Không dùng `untracked` để che dependency thật

Nếu feed phụ thuộc cả `courseId` và `tenantId`, tenant phải được theo dõi có chủ đích:

```ts
effect((onCleanup) => {
  const courseId = selectedId();
  const tenantId = activeTenantId();

  const sub = feed.watch(tenantId, courseId).subscribe();
  onCleanup(() => sub.unsubscribe());
});
```

`tenantId` ảnh hưởng identity và quyền truy cập, không phải một chi tiết logging. Đưa nó vào `untracked` sẽ giữ kết nối của tenant cũ sau khi người dùng đổi tenant, có thể thành lỗi bảo mật.

## 14. Cleanup của effect khác `DestroyRef.onDestroy` thế nào?

Cả hai đều nói về lifecycle nhưng có **thời điểm kích hoạt khác nhau**.

### 14.1. Bảng so sánh

| Cơ chế | Kích hoạt khi dependency đổi? | Kích hoạt khi owner destroy? | Dùng khi |
| --- | --- | --- | --- |
| `onCleanup` của `effect` | Có, trước rerun | Có | Tài nguyên gắn với **giá trị Signal hiện tại** |
| `DestroyRef.onDestroy` | Không | Có | Tài nguyên có vòng đời theo **injector/component** |
| `EffectRef.destroy()` | Không tự do dependency | Chủ động destroy một effect | Dừng effect ngay cả khi owner còn |
| RxJS `finalize` | Theo unsubscribe/complete/error của subscription | Nếu owner teardown subscription | Cleanup theo **Observable subscription** |
| RxJS `takeUntilDestroyed` | Không vì một Signal đổi nếu không có source mới | Unsubscribe khi DestroyRef destroy | Giữ subscription đến khi owner destroy |
| `AsyncPipe` | Có thể đổi subscription theo binding value | Tự unsubscribe khi view bị hủy | Template đọc Observable |

### 14.2. Anti-pattern: chỉ dùng `DestroyRef` cho nguồn phụ thuộc ID

```ts
const destroyRef = inject(DestroyRef);

effect(() => {
  const id = selectedId();

  const sub = feed.watch(id).subscribe();

  // KHÔNG PHÙ HỢP cho từng rerun:
  destroyRef.onDestroy(() => sub.unsubscribe());
});
```

Mỗi lần effect rerun, một subscription mới được tạo, nhưng các subscriptions cũ **không bị hủy cho đến khi owner destroy**. Việc đăng ký `onDestroy` nhiều lần không giải quyết leak khi user đổi ID.

Đúng khi resource phụ thuộc ID:

```ts
effect((onCleanup) => {
  const id = selectedId();
  const sub = feed.watch(id).subscribe();

  onCleanup(() => sub.unsubscribe());
});
```

### 14.3. Khi nào `DestroyRef.onDestroy` đủ?

Một subscription **chỉ mở một lần cho cả vòng đời owner**, không thay thế theo dependency Signal:

```ts
const destroyRef = inject(DestroyRef);
const sub = metrics.events$.subscribe(handleEvent);

destroyRef.onDestroy(() => {
  sub.unsubscribe();
});
```

Với RxJS, `takeUntilDestroyed(destroyRef)` thường diễn đạt gọn hơn. Nhưng nếu subscription phải đổi theo Signal hiện hành, thêm operator `switchMap` hoặc `effect(onCleanup)` theo một owner rõ.

### 14.4. Đừng đăng ký cleanup hai lần rồi đếm sai

```ts
effect((onCleanup) => {
  const sub = feed.watch(selectedId()).subscribe();

  onCleanup(() => sub.unsubscribe());
  destroyRef.onDestroy(() => sub.unsubscribe());
});
```

Việc gọi `unsubscribe` hai lần thường idempotent về mặt RxJS, nhưng tạo **hai đường owner không cần thiết** và khó chứng minh số callback. Nếu thứ được mở bởi lần effect chạy, `onCleanup` đã bao gồm cả rerun và destroy.

## 15. RxJS `finalize` không đồng nghĩa với Angular effect cleanup

Một Observable có thể complete/error trước khi effect rerun:

```ts
const sub = feed.watch(id).pipe(
  finalize(() => audit.recordClosed(id))
).subscribe();
```

`finalize` chạy khi subscription kết thúc vì:

- Source complete.
- Source error.
- Consumer unsubscribe.

Khi `onCleanup` gọi `sub.unsubscribe()`, `finalize` cũng có thể chạy, nhưng đó là **hai lớp khác nhau**:

- Angular effect cleanup quyết định **khi nào unsub** theo dependency/owner.
- RxJS `finalize` quyết định **phải làm gì khi subscription kết thúc**.

### 15.1. Test cần biết thứ gì đã tự complete

Nếu fake dùng `of('A')`, source complete ngay; `finalize` chạy **trước khi** Signal đổi. Đếm `finalize` sau khi chọn B không chứng minh Angular đã gọi cleanup đúng thời điểm.

### 15.2. Không reset trạng thái thành công trong mọi finalize

```ts
// Dễ sai:
finalize(() => {
  status.set('idle');
})
```

Nếu HTTP thành công rồi status chuyển `ready`, một `finalize` vô điều kiện sẽ ghi đè `ready` thành `idle`. Khi một request cũ bị hủy, cleanup của nó cũng có thể tác động nhầm status request mới. Dùng policy trạng thái và request ID/owner rõ ràng.

## 16. HTTP Promise và `AbortController`: dọn tài nguyên và chặn kết quả muộn

Observable subscription có `unsubscribe`, nhưng Promise tự nó không có thao tác `unsubscribe`. Nếu effect gọi async API và dữ liệu trả muộn, phải quyết định **có thể abort transport không** và **có cần guard kết quả không**.

### 16.1. Ví dụ có AbortSignal

```ts
// async-course-quote.store.ts — minh họa độc lập

import {
  Injectable,
  InjectionToken,
  effect,
  inject,
  signal
} from '@angular/core';

interface AsyncQuote {
  readonly courseId: string;
  readonly amountVnd: number;
}

interface QuoteApi {
  get(
    courseId: string,
    signal: AbortSignal
  ): Promise<AsyncQuote>;
}

export const QUOTE_API =
  new InjectionToken<QuoteApi>('Async Course Quote API');

@Injectable()
export class AsyncCourseQuoteStore {
  private readonly api = inject(QUOTE_API);

  readonly selectedId = signal<string | null>(null);
  readonly quote = signal<AsyncQuote | null>(null);
  readonly error = signal<string | null>(null);

  private readonly fetchEffect = effect((onCleanup) => {
    const courseId = this.selectedId();
    if (courseId === null) return;

    const controller = new AbortController();
    let active = true;

    onCleanup(() => {
      active = false;
      controller.abort();
    });

    this.quote.set(null);
    this.error.set(null);

    void this.api.get(courseId, controller.signal)
      .then(value => {
        if (!active || this.selectedId() !== courseId) {
          return;
        }

        this.quote.set(value);
      })
      .catch(() => {
        // Request đã bị hủy/không còn owner: đừng báo lỗi cũ.
        if (!active) return;

        this.error.set('Không tải được báo giá.');
      });
  });
}
```

Đây là **mẫu độc lập**; cần khai báo `QUOTE_API = new InjectionToken<QuoteApi>(...)`, import `InjectionToken` và cung cấp implementation theo DI khi chạy. Ví dụ đặt `selectedId/quote/error` là writable để tập trung vào cancellation; production nên đóng gói writable nguồn và công khai readonly Signals như store chính.

### 16.2. Vì sao vừa `abort()` vừa có cờ `active`?

`AbortController.abort()` gửi tín hiệu hủy cho API **nếu** adapter hỗ trợ. Một Promise hoặc SDK có thể **bỏ qua AbortSignal** rồi vẫn resolve. Cờ `active` khiến callback muộn **không ghi state** sau cleanup.

Đừng cho rằng “đã abort nên Promise chắc chắn không resolve”. Abort là nỗ lực ngừng công việc; guard bảo vệ state, còn backend mutation có thể vẫn tiếp tục.

### 16.3. Test Promise resolve muộn với deferred Promise

```ts
interface Deferred<T> {
  readonly promise: Promise<T>;
  readonly resolve: (value: T) => void;
  readonly reject: (reason: unknown) => void;
}

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}
```

Test approach:

1. Fake API trả `deferredA.promise` cho C101.
2. Chọn C101, flush effect, giữ lại `AbortSignal` A.
3. Chọn C202, flush effect, assert `signalA.aborted===true`.
4. Resolve Promise A **sau khi cleanup**.
5. Flush microtask bằng `await` thích hợp.
6. Assert quote không trở thành báo giá C101.
7. Resolve B và assert quote trở thành C202.
8. Destroy owner; assert signal B aborted và không còn side effect.

**Lưu ý scheduler:** `TestBed.tick()` đồng bộ Angular effects, không phải một công cụ tự động giải quyết mọi Promise microtask. Dùng async test và `await`/fixture stability theo phiên bản; không giả sử fakeAsync/time scheduler RxJS kiểm soát native Promise.

### 16.4. A → B → A cần identity riêng nếu có nhiều writers

Guard chỉ so `this.selectedId() === courseId` có thể sai trong chuỗi:

```text
request A1 bắt đầu
user chọn B2
user quay lại A3
request A1 đến muộn
```

`selectedId()` lại bằng A, nhưng A1 **không phải** lượt request hiện hành. Trong ví dụ trên, `active` của A1 đã bị đặt false ở cleanup. Với nhiều code paths/pipelines có thể cập nhật cùng state, hãy dùng thêm **request ID/generation token** để xác nhận đúng lượt.

## 17. Test timer mà không dùng thời gian thật

Một Signal effect có thể sở hữu `setInterval`:

```ts
effect((onCleanup) => {
  const id = selectedId();

  const timerId = setInterval(() => {
    poll(id);
  }, 1_000);

  onCleanup(() => {
    clearInterval(timerId);
  });
});
```

Nếu test dùng một timer thật rồi ngủ 2 giây, test chậm và dễ flaky. Cách ổn định hơn là đưa timer qua **port** có thể fake.

### 17.1. Timer port

```ts
import { InjectionToken } from '@angular/core';

export interface RepeatingTimer {
  every(
    ms: number,
    callback: () => void
  ): () => void;
}

export const REPEATING_TIMER =
  new InjectionToken<RepeatingTimer>('Repeating timer');
```

Adapter runtime:

```ts
export class BrowserRepeatingTimer implements RepeatingTimer {
  every(ms: number, callback: () => void): () => void {
    const handle = setInterval(callback, ms);

    return () => clearInterval(handle);
  }
}
```

### 17.2. Fake timer ghi số lần cancel

```ts
class FakeRepeatingTimer implements RepeatingTimer {
  readonly opened: number[] = [];
  cancelCount = 0;

  every(ms: number, _callback: () => void): () => void {
    this.opened.push(ms);
    let cancelled = false;

    return () => {
      if (cancelled) return;

      cancelled = true;
      this.cancelCount++;
    };
  }
}
```

Effect dùng port:

```ts
effect((onCleanup) => {
  const id = selectedId();
  if (id === null) return;

  const stop = timer.every(1_000, () => poll(id));

  onCleanup(stop);
});
```

Test:

1. Chọn C101, `TestBed.tick()`; `opened.length===1`, `cancelCount===0`.
2. Đổi C202, tick; `opened.length===2`, `cancelCount===1`.
3. Destroy owner; `cancelCount===2`.
4. Không cần chạy timer thật hay đo wall-clock time.

**Hợp đồng fake:** Nó chỉ kiểm tra cleanup, không kiểm tra callback polling đã chạy đúng 1.000 ms. Nếu cần kiểm thử thời gian, dùng clock/scheduler ảo phù hợp và xác định rõ tầng RxJS hay native timer.

## 18. `toSignal`, `toObservable` và `takeUntilDestroyed`: đừng viết effect thừa

Angular cung cấp interop với RxJS; không phải mọi trường hợp Observable → Signal đều cần bạn viết một effect rồi tự subscribe.

### 18.1. Khi đã có Observable đơn

```ts
import { toSignal } from '@angular/core/rxjs-interop';

@Injectable()
export class SimpleQuoteStore {
  private readonly feed = inject(COURSE_QUOTE_FEED);

  readonly quote = toSignal(
    this.feed.watch('C101'),
    { initialValue: null }
  );
}
```

`toSignal` tạo subscription vào Observable và mặc định quản lý cleanup theo injection context thích hợp. Không cần một `effect` khác chỉ để gọi `subscribe` và copy dữ liệu sang Signal.

**Nhưng** khi source cần thay đổi theo `selectedId`, chỉ gọi `toSignal` với Observable cố định `watch('C101')` không tự thực hiện logic đổi nguồn. Có thể tạo Observable từ selection và dùng `switchMap`, rồi tạo `toSignal` **một lần trong injection context**.

### 18.2. Sự khác nhau giữa lifecycle và source switching

```ts
const selectedId$ = toObservable(this._selectedId);

const quote$ = selectedId$.pipe(
  switchMap(id =>
    id === null
      ? of(null)
      : this.feed.watch(id)
  )
);

readonly quote = toSignal(quote$, {
  initialValue: null
});
```

Đây là **một kiến trúc thay thế** ở thời điểm khởi tạo Store trong injection context. `switchMap` sở hữu thay inner subscriptions khi ID đổi, `toSignal` sở hữu subscription outer theo owner injector.

Không nên tạo `toSignal(...)` lặp lại trong `computed`, template hoặc mỗi lần render: mỗi lần có thể tạo một subscription mới và có yêu cầu injection context.

### 18.3. `takeUntilDestroyed` làm gì?

```ts
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

this.feed.watch('C101').pipe(
  takeUntilDestroyed(this.destroyRef)
).subscribe(quote => {
  // ...
});
```

Nó gắn unsubscription với `DestroyRef` owner. Nó **không tự switch nguồn** khi một Signal ID đổi. Nếu nguồn phụ thuộc ID, hãy dùng `switchMap` trên luồng ID hoặc `effect(onCleanup)`.

### 18.4. Hai `manualCleanup` không phải một tính năng chung

- Option `manualCleanup` của `effect` điều khiển việc effect có auto-destroy theo injection context hay không.
- Option `manualCleanup` của `toSignal` điều khiển subscription lifecycle trong những trường hợp Observable tự complete và được chủ động quản lý.

Đừng nhầm hai API. Với nguồn feed **không complete**, việc bỏ auto-cleanup thiếu policy có thể gây leak.

### 18.5. `toObservable` cũng có scheduling

Angular `toObservable` dùng cơ chế interop dựa trên effect/Signal stabilization. Khi một Signal đổi nhiều lần nhanh, Observable được tạo có thể không phát **mỗi giá trị trung gian**. Với dữ liệu sự kiện cần không mất emission, phải chọn nguồn event stream/command riêng thay vì cố biến Signal thành queue.

## 19. Kiểm tra owner ở root và manual cleanup

### 19.1. Root store không tự cleanup theo component con

Nếu service được khai báo:

```ts
@Injectable({ providedIn: 'root' })
export class RootCourseFeedStore {
  private readonly effectRef = effect((onCleanup) => {
    // ...
  });
}
```

và component chỉ inject service này, `fixture.destroy()` của component **không** destroy root service. Test mong `feed.closed` tăng tại lúc ấy sẽ thất bại theo đúng thiết kế root scope.

Chọn lại scope, hoặc cung cấp method `stopWatching()` thay Signal về null, nếu muốn component rời màn hình sẽ dừng feed nhưng root service vẫn tồn tại.

### 19.2. `manualCleanup:true` cần dọn chủ động

```ts
const ref = TestBed.runInInjectionContext(() =>
  effect((onCleanup) => {
    const id = selectedId();

    const sub = feed.watch(id).subscribe();
    onCleanup(() => sub.unsubscribe());
  }, {
    manualCleanup: true
  })
);

// Khi hoàn tất vòng đời bạn tự quản lý:
ref.destroy();
```

Đừng đặt `manualCleanup:true` chỉ để sửa một test không hiểu scope. Nếu quên `ref.destroy()`, effect có thể sống lâu hơn owner mong muốn.

### 19.3. Injector tường minh

Nếu cần tạo effect ngoài constructor/field initializer, có thể truyền `Injector`:

```ts
const injector = inject(Injector);

createWatcher(): EffectRef {
  return effect((onCleanup) => {
    // ...
  }, { injector });
}
```

Đây là đoạn minh họa trong một service có `inject(Injector)` ở field/constructor hợp lệ. Đừng gọi `inject(Injector)` trong một callback người dùng bất kỳ ngoài injection context mà không có cơ chế `runInInjectionContext` tương ứng.

### 19.4. Không giữ EffectRef cũ sau destroy để trigger

Sau `ref.destroy()`, đừng cố tái sử dụng effect đã destroy. Nếu cần bắt đầu một phiên mới, hãy tạo một owner/effect mới theo hợp đồng; trong ứng dụng tốt hơn thường giữ effect theo owner và thay state để bắt đầu/dừng nguồn.

## 20. Những lỗi test cleanup thường gặp

### 20.1. Chỉ assert data mới, không assert unsubscribe nguồn cũ

Một callback có guard ID có thể lọc stale values nhưng vẫn giữ subscription cũ. Thêm `feed.closed` hoặc spy teardown.

### 20.2. Mock bằng `of(...)` đã complete

Nguồn đã tự complete trước khi thay ID; test cleanup khi rerun không kiểm tra được leak dài hạn. Dùng `Subject` mở hoặc `new Observable` có teardown function.

### 20.3. Mong effect chạy ngay sau `signal.set`

Effect được schedule/flush trong Angular. Gọi `TestBed.tick()`/`fixture.detectChanges()` theo version trước khi assert.

### 20.4. Không phân biệt rerun và destroy

Đổi ID và hủy component là hai sự kiện. Có test riêng cho cả hai.

### 20.5. Test destroy component nhưng Store được provided ở root

Root effect vẫn sống. Đưa Store vào `Component.providers` nếu lifecycle theo component là yêu cầu.

### 20.6. Gọi `TestBed.inject` thay vì lấy Store của fixture

Đó có thể là root Store khác với Store được provide ở component. Test đúng instance từ `fixture.componentInstance.store`.

### 20.7. Gọi `Subject.complete()` để giả lập unsubscribe

Complete nguồn có thể làm mọi consumers bị ảnh hưởng. Muốn xác nhận cleanup của effect, theo dõi teardown của **subscription consumer**.

### 20.8. Giả định mỗi `set` tạo một rerun

Signals có thể được cập nhật nhiều lần trước khi effect chạy; intermediate values có thể được gom. Flush giữa transitions khi test từng lần setup/cleanup.

### 20.9. Đọc thêm Signal không chủ ý trong effect

Logger/helper có thể đọc Signal khác và làm effect reconnect ngoài ý muốn. Dùng `untracked` cho non-reactive incidental reads khi phù hợp.

### 20.10. Che dependency quan trọng bằng `untracked`

Tenant, auth scope, ID hoặc config có ảnh hưởng nguồn cần được track. Nếu không, effect có thể giữ một kết nối không còn hợp lệ.

### 20.11. Dùng `DestroyRef.onDestroy` cho tài nguyên được tạo ở mỗi rerun

Chỉ destroy cuối sẽ giữ mọi subscriptions cũ trong lúc owner vẫn sống. Dùng `effect.onCleanup`.

### 20.12. Dùng `onCleanup` để cancel backend mutation mà không có guard

Unsubscribe/AbortController không đảm bảo server rollback. Với callback muộn, thêm request generation và kiểm tra quyền ghi state.

### 20.13. Cleanup callback throw

Nếu cleanup throw, Angular có thể report lỗi và việc dọn những resource khác có thể bị ảnh hưởng. Viết teardown robust, nhất quán, test được; không nuốt lỗi vô điều kiện để “cho test qua”.

### 20.14. Ghi state cleanup vô điều kiện làm hỏng lần chạy sau

```ts
onCleanup(() => {
  // Cẩn thận: có thể đè state của request mới
  // nếu callback async/cleanup từ nguồn khác chạy sau.
  status.set('idle');
});
```

Nếu status của request B đã là loading, cleanup bất đồng bộ của A không được ghi đè. Dùng request ID/generation guard, còn đóng tài nguyên bằng cleanup theo đúng owner.

### 20.15. Ngỡ `computed` cũng có callback `onCleanup`

`computed` là dẫn xuất **thuần, lazy và memoized**. Không dùng nó để mở HTTP, timer hoặc subscription rồi đăng ký cleanup như effect. Nếu giá trị tính được từ Signals, dùng `computed`; side effect có lifecycle dùng `effect` hoặc RxJS resource owner.

### 20.16. Dùng `setInterval` thật và sleep trong test

Dễ flaky và chậm. Dùng fake timer port hoặc scheduler phù hợp; kiểm tra stop callback được gọi đúng khi rerun/destroy.

### 20.17. Nghĩ `toSignal` luôn tự switch API theo ID

`toSignal(feed.watch('C101'))` chỉ subscribe nguồn được đưa vào; muốn đổi theo ID, thiết kế `toObservable(selectedId)` + `switchMap` hoặc `effect(onCleanup)`.

### 20.18. Không kiểm tra callback sau destroy

Một nguồn shared hoặc Promise cũ có thể phát sau teardown. Kiểm tra không còn update state sau destroy hoặc cleanup guard đã vô hiệu hóa callback, nhưng không dùng store đã destroy như API public.

## 21. Bài tập thực hành

Ứng dụng Angular học tập có một card hiển thị báo giá đang cập nhật của khóa học. Người dùng có thể chọn C101, C202 hoặc bỏ chọn. Khi chọn mới, **subscription cũ phải đóng**; khi card bị hủy, **subscription cuối phải đóng**.

### 21.1. Dữ liệu bài tập

| Khóa học | ID | Báo giá giả định |
| --- | --- | ---: |
| Angular Signals | C101 | 250.000 VND |
| RxJS Operators | C202 | 180.000 VND |
| NgRx State | C303 | 300.000 VND |

Sử dụng `CourseQuoteFeed` với `FakeCourseQuoteFeed` đã định nghĩa ở mục 5–6. Mọi ca dưới đây là **thí nghiệm độc lập**, khởi tạo component/Store/fake feed mới; **không cộng** opened/closed counts giữa các ca.

### 21.2. Ca A — thay C101 → C202

1. Chọn C101, đồng bộ effect.
2. Emit C101 = 250.000 VND.
3. Chọn C202, đồng bộ effect.
4. Kiểm tra C101 đã unsubscribe.
5. Emit C101 = 999.000 VND; state không được nhận.
6. Emit C202 = 180.000 VND.

**Kỳ vọng:** `opened=['C101','C202']`, `closed=['C101']`, quote cuối thuộc C202 và bằng **180.000 VND**.

### 21.3. Ca B — chọn cùng ID hai lần

1. Chọn C101, tick.
2. Chọn C101 lần nữa, tick.

**Kỳ vọng:** `opened=['C101']`, `closed=[]`. Không reconnect chỉ vì gọi lại cùng một primitive ID.

### 21.4. Ca C — bỏ chọn

1. Chọn C101, tick.
2. Chọn null, tick.
3. Emit lại từ feed C101.

**Kỳ vọng:** `closed=['C101']`, không mở feed null, `quote=null`, `status='idle'`.

### 21.5. Ca D — destroy owner

1. Tạo `CourseQuoteHostComponent` có `providers:[CourseQuoteStore]`.
2. Chọn C101, tick; feed đang mở.
3. `fixture.destroy()`.

**Kỳ vọng:** `closed=['C101']`. Không dùng test này cho một root Store đang sống.

### 21.6. Ca E — hai owners độc lập

1. Tạo host A và B, mỗi host có Store riêng.
2. A theo dõi C101, B theo dõi C202.
3. Destroy A; B tiếp tục nhận C202.
4. Destroy B.

**Kỳ vọng:** chỉ teardown C101 sau destroy A; C202 bị teardown **chỉ sau** destroy B.

### 21.7. Ca F — dependency nhánh điều kiện

1. `enabled=false`, `selectedId=C101`; flush.
2. Đổi `selectedId=C202`; flush.
3. Đặt `enabled=true`; flush.
4. Đổi ID sang C303; flush.
5. Đặt `enabled=false`; flush.

**Kỳ vọng:** không setup khi disabled, setup C202 khi enabled, cleanup C202 rồi setup C303, sau đó cleanup C303 và trở về disabled.

### 21.8. Ca G — ba `set` trước một tick

1. Effect ban đầu theo dõi C101.
2. `set(C202)`, `set(C303)`, `set(C101)` **không flush ở giữa**.
3. Flush một lần.

**Kỳ vọng:** không được giả định có ba lần setup/cleanup. Xác định số lần effect thực sự chạy theo test environment; nếu final state vẫn C101, có thể không cần thiết lập lại connection.

### 21.9. Ca H — logger đọc Signal ngoài ý muốn

1. Logger bên trong effect gọi `loggingLevel()`.
2. Đổi logging level nhưng không đổi selected ID.
3. So opened/closed khi không dùng `untracked`.
4. Bọc logger bằng `untracked`.
5. Đổi logging level lần nữa.

**Kỳ vọng:** khi logger không là dependency, không reconnect feed chỉ vì thay level.

### 21.10. Ca I — Promise A resolve sau khi đã chọn B

1. Fake API trả deferred Promise A.
2. Chọn C101; flush effect.
3. Chọn C202; flush; assert AbortSignal A đã bị abort.
4. Resolve Promise A dù đã abort.
5. Assert UI không nhận giá C101.
6. Resolve Promise B và assert báo giá B hiện đúng.

**Kỳ vọng:** cleanup + `active`/request guard bảo vệ state; abort riêng không đủ chứng minh backend dừng.

### 21.11. Ca J — timer được dọn khi rerun và destroy

1. Fake timer port trả một hàm `stop`.
2. Chọn C101; một timer được mở.
3. Chọn C202; timer C101 stop, timer mới mở.
4. Destroy component; timer C202 stop.

**Kỳ vọng:** `opened.length=2`, `cancelCount=2`; không sử dụng native sleep.

### 21.12. Ca K — phân biệt ba loại cleanup

Hãy chọn cơ chế thích hợp:

1. Luồng thay theo `selectedId` và phải hủy **mỗi lần ID đổi**.
2. Một subscription metrics sống **toàn bộ vòng đời component**.
3. Một HTTP Observable cần side effect khi **complete/error/unsubscribe**.

**Kỳ vọng:** 1 — `effect.onCleanup` hoặc `switchMap`; 2 — `DestroyRef.onDestroy`/`takeUntilDestroyed`; 3 — RxJS `finalize` cho subscription lifecycle, nhưng không mặc định là HTTP success.

### 21.13. Ca L — root ownership

1. Cung cấp Store ở root.
2. Một child component inject Store và mở C101.
3. Destroy child component.

**Kỳ vọng:** root Store vẫn sống và không tự cleanup theo child. Nếu màn hình cần dừng C101, nên gọi command đặt selection null hoặc thay Store scope; không viết test giả định khác đi.

### 21.14. Yêu cầu hiện thực

1. Viết `CourseQuote`, `CourseQuoteFeed`, `COURSE_QUOTE_FEED`.
2. Xây `CourseQuoteStore` dùng private writable Signals và public readonly Signals.
3. Dùng `effect((onCleanup)=>...)` với `sub.unsubscribe()` thuộc mỗi lần chạy.
4. Dùng fake feed có `Subject` giữ subscription mở và arrays `opened/closed`.
5. Viết test A–E, assert **cả teardown và state không stale**.
6. Viết test `EffectRef.destroy()` có thứ tự event chính xác.
7. Viết test dynamic dependencies và grouped `set` để tránh kỳ vọng mỗi `set` là một lần chạy.
8. Chọn `untracked` chỉ cho logging/đọc incidental.
9. Với Promise, dùng `AbortController` cộng guard kết quả cũ.
10. Với timer, dùng fake scheduler/timer port thay wall-clock delay.
11. Phân biệt rõ DI owner root/route/component và nơi gọi destroy.
12. Giải thích vì sao `DestroyRef.onDestroy` chưa đủ khi subscription cần đổi theo ID.

### 21.15. Tự đối chiếu

| Ca | Dấu hiệu quan trọng | Kỳ vọng |
| --- | --- | --- |
| A | Đổi C101 → C202 | Close C101; quote cuối C202 = 180.000 VND |
| B | C101 → C101 | Một subscribe, không cleanup |
| C | C101 → null | Close C101; idle/quote null |
| D | Component destroy | Close subscription cuối |
| E | Hai owner khác nhau | Destroy A không phá B |
| F | Dynamic dependencies | Chỉ setup khi enabled; cleanup trước rerun |
| G | Nhiều `set` trong một tick | Không mặc định đã setup các giá trị trung gian |
| H | Logger + `untracked` | Không reconnect do logging level |
| I | Promise muộn của A | Abort A, kết quả A không ghi state B |
| J | Timer cleanup | Mở 2, hủy 2 |
| K | Ba vòng đời | Effect/DestroyRef/finalize đúng trách nhiệm |
| L | Root Store, child destroy | Root không bị destroy theo child |

**Các ca độc lập:** giá/ID và số counts của một ca không cộng dồn sang ca khác. Test có quyền quyết định fake feed phát lúc nào; đừng thay bằng timer thật rồi suy diễn kết quả không ổn định.

## 22. Checklist review cleanup của Signal effect

- [ ] Biết Signal nào được effect đọc **đồng bộ**, và các dependency đang động hay cố định.
- [ ] Không để effect reconnect do một Signal logging được đọc ngoài ý muốn.
- [ ] Nếu dùng `untracked`, không che ID/tenant/auth scope ảnh hưởng kết nối.
- [ ] Mọi subscription/timer do effect setup có callback `onCleanup` tương ứng.
- [ ] Cleanup của lần trước chạy trước setup của lần mới.
- [ ] Effect branch không có resource không đăng ký cleanup rỗng gây nhầm.
- [ ] Không dùng `DestroyRef.onDestroy` thay `onCleanup` cho nguồn thay theo ID.
- [ ] Chủ sở hữu effect có DI scope rõ (component/route/root).
- [ ] Test destroy đúng owner; không nhầm root Store với component Store.
- [ ] Test dùng `TestBed.tick()`/fixture sync theo phiên bản Angular.
- [ ] Không assert trước khi effects được đồng bộ.
- [ ] Không mặc định mỗi `set` tạo một rerun nếu chưa flush.
- [ ] Cùng primitive ID không reconnect theo equality mặc định.
- [ ] Fake feed giữ subscription sống để kiểm tra cleanup, không dùng `of` tự complete.
- [ ] Test assert both subscribe và unsubscribe; không chỉ xem dữ liệu cuối.
- [ ] Test nguồn A phát tiếp sau khi đã chọn B nhưng không làm state stale.
- [ ] Test null/disabled branch không mở resource mới.
- [ ] Test `EffectRef.destroy()` và `fixture.destroy()` độc lập.
- [ ] Test hai owners để không shutdown producer chia sẻ nhầm.
- [ ] Test Promise/SDK có thể resolve sau abort; guard state theo request owner.
- [ ] Phân biệt unsubscription ở client với server rollback.
- [ ] `toSignal` được tạo một lần, có ownership đúng; không subscribe trong computed.
- [ ] `takeUntilDestroyed` đúng scope khi subscription sống bằng owner.
- [ ] `finalize` không được dùng như success callback.
- [ ] Không dùng `manualCleanup:true` trừ khi quản lý `EffectRef.destroy()` tường minh.
- [ ] Có chiến lược error/complete cho feed thực tế, không giữ UI ở trạng thái giả.
- [ ] Không phụ thuộc native sleep hoặc timer thật cho unit test.
- [ ] Không coi “Markdown đã ghi” là đã chạy build/test dự án; chuyên môn kiểm tra ở bước QA tiếp theo.

## 23. Tài liệu tham khảo và phạm vi áp dụng

Các khái niệm sử dụng API Angular Signals và RxJS:

- [Angular — Signals: Effects và cleanup](https://angular.dev/guide/signals#effect-cleanup-functions)
- [Angular — effect API](https://angular.dev/api/core/effect)
- [Angular — EffectRef](https://angular.dev/api/core/EffectRef)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [Angular — TestBed](https://angular.dev/api/core/testing/TestBed)
- [Angular — RxJS Interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed)
- [RxJS — Subscription](https://rxjs.dev/guide/subscription)
- [RxJS — finalize](https://rxjs.dev/api/operators/finalize)

Ví dụ ưu tiên API Angular testing hiện hành như `TestBed.tick()`; một dự án phải đối chiếu **Angular/NgRx/RxJS versions đã pin** trước khi copy code. Những sample `CourseQuoteFeed`/`QUOTE_API` là hợp đồng giả lập để học, không phải endpoint hoặc dịch vụ public đã được xác nhận. Khi ghép snippets rải ở nhiều mục thành test file thật, bổ sung imports, providers và test fixtures tương ứng; không chạy vòng content QA ở bước viết nội dung này.

## Ghi nhớ

- **`effect(onCleanup)` cho phép dọn resource trước rerun và khi effect bị destroy.** Đó là hai trường hợp cần test riêng.
- **Cleanup khi dependency đổi** không đồng nghĩa với **cleanup vì owner bị hủy**. Lần đầu phải setup được resource, lần cuối phải đóng đúng resource ấy.
- **`TestBed.tick()` hoặc fixture synchronization** giúp test effects deterministically; một lần `signal.set` chưa chắc effect chạy đồng bộ ngay.
- **Test cả `opened/closed` và state**: kết quả UI đúng không chứng minh subscription cũ đã được dọn.
- **Signal dependencies là động và được track theo những đọc đồng bộ**; `untracked` dành cho incidental reads, không dùng để giấu dependency nghiệp vụ.
- **Nhiều lần `set` trước một tick có thể bị gom**, nên không khẳng định mọi giá trị trung gian đều tạo setup/cleanup.
- **Component/route/root DI quyết định ownership.** Destroy component con không tự hủy root-scoped effect.
- **`DestroyRef.onDestroy` xử lý vòng đời owner; effect cleanup xử lý cả rerun.** RxJS `finalize` xử lý subscription complete/error/unsubscribe.
- **Abort/unsubscribe không bảo đảm rollback backend**; với asynchronous callback không hủy được, guard active/request ID vẫn cần thiết.
- **Đóng gói state, teardown và test ở đúng tầng**: Signals cho trạng thái hiện hành, RxJS cho event streams, Angular TestBed cho effect/injector lifecycle.
