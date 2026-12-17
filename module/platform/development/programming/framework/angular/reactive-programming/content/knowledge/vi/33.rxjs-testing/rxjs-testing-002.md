# Sử dụng TestScheduler để điều khiển thời gian ảo

Một ô tìm kiếm trong Angular áp dụng `debounceTime(300)` trước khi gọi API. Người dùng gõ `a`, `an`, `ang` liên tiếp; yêu cầu mong muốn là chỉ tìm kiếm từ khóa cuối nếu không có ký tự mới trong 300 ms. Nếu kiểm thử bằng `setTimeout` thật và “ngủ” 301 ms, test vừa chậm vừa dễ thất bại ngẫu nhiên trên CI. Khi ghép thêm `switchMap`, kiểm thử càng phải xác nhận request cũ bị **unsubscribe đúng lúc**, không chỉ kiểm tra kết quả cuối.

**TestScheduler** của RxJS cung cấp một đồng hồ **ảo, có thể kiểm soát và tái lập**. Thay vì để thời gian thực trôi qua, ta mô tả sự kiện trên trục thời gian bằng *marble diagrams*, chạy scheduler đến khi hoàn tất và so sánh chính xác các thông báo `next`, `error`, `complete` cũng như các khoảng `subscribe/unsubscribe`.

Bài **“Sử dụng TestScheduler để điều khiển thời gian ảo”** thuộc chương **Kiểm thử RxJS** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung vào luồng sự kiện và trạng thái Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. TestScheduler đặc biệt phù hợp cho **thời điểm emission và subscription trong pipeline RxJS**; nó **không thay thế** `HttpTestingController`, TestBed, kiểm thử Signals hay transaction của backend.

**Ý tưởng chính:** kiểm thử thời gian ảo không chỉ là làm đồng hồ chạy nhanh. Bạn phải xác định **nguồn nào được subscribe ở thời điểm nào, operator nào lập lịch công việc và khi nào subscription bị đóng**. Nếu không xác định rõ những điều ấy, một marble test “màu sắc đẹp” vẫn có thể khẳng định sai hành vi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao cần virtual time thay cho timer thật khi test RxJS operators có thời gian.
2. Khởi tạo `TestScheduler` với một hàm assert và sử dụng `scheduler.run(...)`.
3. Đọc/viết marble: `-`, `a`, `|`, `#`, `(...)`, `^` và `!`.
4. Phân biệt **cold Observable** với **hot Observable**, thời gian tương đối khi subscribe và thời điểm event đã phát trước khi subscriber đến.
5. Viết `expectObservable` và `expectSubscriptions` để kiểm tra cả emissions lẫn cleanup.
6. Kiểm thử `delay`, `debounceTime`, `throttleTime`, `interval`, `timer`, `takeUntil`, `switchMap` và các thao tác lỗi/retry.
7. Dùng `time(...)` để biểu diễn khoảng thời gian thay vì gắn magic numbers.
8. Diễn giải đúng trường hợp **emission và completion cùng frame** bằng group `(a|)`.
9. Phân biệt virtual scheduler của RxJS, `fakeAsync/tick` của Angular và `HttpTestingController`.
10. Thiết kế test chống lỗi stale response A→B→A và xác nhận cancellation ở đúng ranh giới, không suy diễn thành server abort.
11. Nhận diện những nguồn **không** được TestScheduler kiểm soát, như Promise native, DOM event thật hoặc timer ngoài RxJS scheduler.
12. Viết bộ test minh bạch, ổn định, có dữ kiện thời gian và expected subscriptions riêng biệt.

## 1. Vì sao test dùng đồng hồ thật không đáng tin?

Phản ví dụ:

~~~typescript
// KHÔNG NÊN dùng làm unit test chuẩn cho debounce.
it('chỉ emit sau 300ms', done => {
  const changes$ = new Subject<string>();
  const observed: string[] = [];

  changes$.pipe(debounceTime(300)).subscribe(value => {
    observed.push(value);
    expect(observed).toEqual(['angular']);
    done();
  });

  changes$.next('ang');
  changes$.next('angular');
});
~~~

Test này **không kiểm tra rõ** rằng `ang` bị hủy bởi emission mới ở một thời điểm cụ thể; nếu chạy vào thời gian thực, callback chịu tác động của CPU, GC, timer scheduling và machine load. Nếu `done` không được gọi, nó timeout theo cấu hình runner. Trong test phức tạp, nhiều `setTimeout` còn làm tăng thời gian suite.

Với `TestScheduler`, bạn mô phỏng mốc 0, 10, 20, 300 ms như **frames** trong một lần chạy đồng bộ. Việc event xảy ra đúng lúc hay không được quyết định bởi timeline mà test đã mô tả, không phải máy chạy nhanh hay chậm.

### So sánh hai cách kiểm thử

| Cách | Đồng hồ | Độ ổn định | Phù hợp |
| --- | --- | --- | --- |
| `setTimeout`/`sleep` thật | Thời gian thực | Dễ flaky, suite chậm | Một số browser integration tests có điều kiện |
| `fakeAsync/tick` | Fake timers của Angular testing Zone | Có kiểm soát đối với timers trong zone | Component/Angular integration, `fakeAsync` compatible |
| `TestScheduler.run` | Thời gian ảo của RxJS scheduler | Tái lập tốt cho Observable timeline | Marble tests/operator behavior |
| `HttpTestingController.flush` | Không dùng timer cho response | Hoàn toàn chủ động phát HTTP outcome | Angular HttpClient requests/errors/cancellation |

**Không có công cụ nào thay toàn bộ công cụ còn lại.** Nếu cần test một service vừa debounce vừa gửi `HttpClient.get`, bạn có thể tách **pure RxJS pipeline** để test bằng TestScheduler và test HTTP integration bằng `HttpTestingController`/Angular testing utilities.

## 2. Mental model: frame, notification và subscription

~~~mermaid
flowchart LR
    INPUT["Input emissions"] --> OP["RxJS operator"]
    OP --> TIMER["Scheduled action / virtual clock"]
    TIMER --> OUTPUT["next / error / complete"]
    SUB["Subscription start"] --> OP
    UNSUB["Unsubscribe"] -. "cancel pending work" .-> TIMER
~~~

Trong một test RxJS, cần theo dõi hai thứ độc lập:

- **Notifications:** thời điểm Observable emit giá trị, complete hoặc báo error.
- **Subscriptions:** khoảng Observable đang được subscribe, kể cả khi không có giá trị nào phát ra.

Ví dụ với `debounceTime(3)`, source có thể emit ba giá trị nhưng output chỉ emit một; tuy nhiên source vẫn được subscribe suốt khoảng thời gian ấy. Với `switchMap`, inner Observable cũ có thể bị hủy **trước khi kịp emit lần hai**. Kiểm thử chỉ output sẽ không đủ chứng minh cleanup.

## 3. Cú pháp marble cơ bản

Một marble string biểu diễn timeline bằng các ký tự:

| Ký hiệu | Nghĩa | Ghi chú |
| --- | --- | --- |
| `-` | Một frame thời gian | Trong `run` mode mặc định **1 frame = 1 ms ảo** |
| `a`, `b`, `1` | Một `next` notification | Mapped qua object values nếu cần |
| `|` | `complete` notification | Không phải giá trị dữ liệu |
| `#` | `error` notification | Có thể truyền expected error |
| `(ab)` | Hai events trong cùng virtual frame | Nhóm cùng thời điểm; không phải hai frames |
| `(a|)` | Emit và complete trong cùng frame | Thường gặp với `take(1)` hoặc `of(...)` |
| `^` | Điểm subscribe trong hot/source hoặc subscription expectation | Ngữ nghĩa phụ thuộc chỗ dùng |
| `!` | Điểm unsubscribe trong subscription marble | Dùng trong `expectSubscriptions` hoặc unsubscribe marble |
| `10ms` | Tiến thời gian 10 ms trong `run` mode | Dùng khoảng cách/whitespace đúng |

Một dòng có thể hiểu như:

~~~text
source:  --a--b---|
time:    012345678
events:  a@2, b@5, complete@9
~~~

Ở đây số bên dưới chỉ để minh họa frame index từ 0. `--a--b---|` thực ra có **10 vị trí** từ 0 đến 9; a ở 2, b ở 5 và `|` ở 9.

### Chú ý về chữ cái và giá trị thực

Marble `a`/`b` chỉ là **ký hiệu**, không bắt buộc giá trị được emit cũng là string `'a'`/`'b'`:

~~~typescript
const values = {
  a: { id: 1, name: 'Angular' },
  b: { id: 2, name: 'RxJS' }
};

// cold('--a-b-|', values) emit hai objects ở frame 2 và 4.
~~~

Nếu không truyền `values`, ký tự `a` thường được xem là chính giá trị string `'a'`. Với DTO, enum và objects phức tạp, nên truyền map rõ ràng để tránh nhầm value với biểu đồ thời gian.

## 4. Tạo TestScheduler đầu tiên

~~~typescript
// jasmine + RxJS 7
import { TestScheduler } from 'rxjs/testing';
import { map } from 'rxjs';

describe('TestScheduler căn bản', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('map chạy đúng theo frame ảo', () => {
    scheduler.run(({ cold, expectObservable }) => {
      const input$ = cold('--a-b-|', {
        a: 2,
        b: 5
      });

      const output$ = input$.pipe(map(n => n * 10));

      expectObservable(output$).toBe('--x-y-|', {
        x: 20,
        y: 50
      });
    });
  });
});
~~~

### Từng bước đang xảy ra

1. `TestScheduler` được tạo với hàm so sánh actual vs expected notifications. Trong Jasmine, `expect(actual).toEqual(expected)` phù hợp.
2. `run` bật **run mode**, nơi mỗi frame mặc định bằng 1 ms ảo và những helper như `cold`/`hot`/`expectObservable` được cung cấp.
3. `cold('--a-b-|')` tạo source emit ở frame 2, frame 4 và complete ở frame 6 **tính từ subscription**.
4. `map` không tự chèn delay nên output cũng emit ở các frame ấy.
5. `run` flush các scheduled work và thực hiện assertions trước khi trả về. Không cần `done`, `await` hoặc `setTimeout`.

**Không gọi `scheduler.flush()` thủ công bên trong một `run` callback thông thường.** Run mode tự thực hiện flush sau callback; tự flush giữa lúc đang dựng expectations có thể gây thứ tự khó hiểu. Chỉ dùng explicit `flush` khi bạn có lý do kiểm soát những công việc được lập lịch và hiểu rõ semantics.

## 5. Vì sao dùng run mode?

RxJS TestScheduler có API scheduler cấp thấp và API `run`. Với bài học và test dự án mới, `run` thường dễ đọc hơn:

- `frameTimeFactor` được đặt thành **1** trong `run`, nên `debounceTime(10)` tương đương **10 ms ảo** khi dùng scheduler ảo đúng cách.
- `run` cung cấp helper để tạo Observables và xác nhận emissions/subscriptions.
- Những RxJS time-based operators dùng scheduler chuẩn (như `asyncScheduler`) được điều phối trên virtual time trong ngữ cảnh `run`; truyền `scheduler` trực tiếp vào operator khi cần làm dependency minh bạch.
- Test chạy đồng bộ về mặt thực thi, dù biểu đồ chứa hàng giây/phút ảo.

### Không “thay đồng hồ của JavaScript”

`run` không biến một `Promise` native, browser `fetch` hay một `setTimeout` đặt ở mã ngoài RxJS thành một source marble ảo có thể dự đoán. Khi một operator dùng scheduler/custom clock không nằm trong hệ điều phối, bạn phải **inject clock/scheduler** hoặc kiểm tra ở một tầng khác. Đây là ranh giới quan trọng nhất khi mở rộng bài test vào Angular.

## 6. Cold Observable: thời gian tính từ lúc subscribe

**Cold Observable** thường khởi động riêng cho từng subscription. Đối với marble helper `cold(...)`, emission tại frame 2 nghĩa là **2 frame sau thời điểm subscribe**, không phải nhất thiết frame 2 của toàn bài test.

~~~typescript
it('hai subscriptions cold có timeline riêng', () => {
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--x|');

    expectObservable(source$, '^').toBe('--x|');
    expectObservable(source$, '----^').toBe('------x|');

    expectSubscriptions(source$.subscriptions).toBe([
      '^--!',
      '----^--!'
    ]);
  });
});
~~~

Phân tích:

- Subscription thứ nhất mở frame 0, nhận `x` ở 2, complete ở 3.
- Subscription thứ hai mở frame 4, nhận `x` ở 6, complete ở 7.
- Cùng một khai báo `source$`, nhưng hai lần subscribe cold có **hai khoảng subscription độc lập**.
- `expectSubscriptions` kiểm tra lịch lifecycle; `expectObservable` kiểm tra notifications.

Trong Angular, mỗi subscribe vào `HttpClient.get(...)` **thường tạo một HTTP attempt riêng**. Nhưng không dùng `cold` để mô phỏng toàn bộ việc request HTTP thật: `HttpTestingController` mới là công cụ điều khiển và xác nhận request HttpClient trong TestBed.

## 7. Hot Observable: event có thể đã xảy ra trước subscription

Hot stream như UI events, một Subject được chia sẻ hoặc `Actions` thường không “chạy lại” các events quá khứ cho subscriber mới.

~~~typescript
it('subscriber hot không thấy events trước khi subscribe', () => {
  scheduler.run(({
    hot, expectObservable, expectSubscriptions
  }) => {
    const source$ = hot('a-b-c-d-|');

    // Subscribe tại frame 3; a@0 và b@2 đã qua.
    expectObservable(source$, '---^').toBe('----c-d-|');
    expectSubscriptions(source$.subscriptions)
      .toBe('---^----!');
  });
});
~~~

Trong ví dụ, `c` phát tại frame 4, `d` tại 6, complete tại 8; subscriber mở từ frame 3 sẽ chỉ thấy c và d. Điều này khác với `BehaviorSubject` hoặc `ReplaySubject` vốn có semantics phát lại/current value riêng — **hot không tự đồng nghĩa không replay**; replay là đặc tính của source cụ thể.

### Sử dụng dấu `^` trong hot source

Bạn cũng có thể đặt `^` làm **mốc subscription reference** trong chuỗi `hot` để mô tả các events trước/sau điểm bắt đầu:

~~~typescript
const source$ = hot('a--b--^---c--|');
// a và b nằm trước mốc ^, c nằm sau mốc ấy.
~~~

Vì cách parse markers ảnh hưởng thời gian tương đối, với bài học ban đầu hãy ưu tiên **hot absolute timeline + subscription marble riêng** (test phía trên). Khi dùng hot source có `^`, cần tính frame theo quy tắc của `TestScheduler`, không chỉ đếm dấu gạch qua mắt.

## 8. expectObservable: kết quả, lỗi và completion

~~~typescript
it('so next + complete', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--a-b-|', {
      a: { id: 'C-1' },
      b: { id: 'C-2' }
    });

    expectObservable(source$).toBe('--x-y-|', {
      x: { id: 'C-1' },
      y: { id: 'C-2' }
    });
  });
});
~~~

### Lỗi là một notification riêng

~~~typescript
it('source lỗi ở frame 4', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const failure = new Error('HTTP-like failure');
    const source$ = cold('--a-#', {
      a: 'progress'
    }, failure);

    expectObservable(source$).toBe('--a-#', {
      a: 'progress'
    }, failure);
  });
});
~~~

`#` không tương đương với emit một object `{error:'...'}`, và không giống `complete`. Một Observable error chấm dứt subscription theo semantics RxJS; nếu sau đó bạn muốn tiếp tục xử lý user intents, cần `catchError` đặt đúng phạm vi, thường là trong inner của higher-order pipeline.

### Output không hoàn tất không được tự thêm `|`

Nếu một stream phát a, b rồi tiếp tục sống (ví dụ source là `Subject`), expected marble **không được tự bịa completion**. Test có thể chủ động unsubscribe để kết thúc quan sát, còn actual stream không nhất thiết complete.

## 9. expectSubscriptions: kiểm tra *khoảng sống*, không chỉ dữ liệu

Giả sử source phát mỗi hai frames, nhưng một notifier xuất hiện ở frame 6. Test cần xác nhận source đã unsubscribe:

~~~typescript
import { takeUntil } from 'rxjs';

it('takeUntil đóng subscription ở frame 6', () => {
  scheduler.run(({
    cold, hot, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('-a-b-c-d-e-|');
    const stop$ = hot('------s----|');

    const output$ = source$.pipe(takeUntil(stop$));

    expectObservable(output$).toBe('-a-b-c|');
    expectSubscriptions(source$.subscriptions)
      .toBe('^-----!');
  });
});
~~~

Source có `a@1`, `b@3`, `c@5`, `d@7`. Notifier emit ở frame 6, nên output complete ở frame 6 và `d` không bao giờ đến. **Test chỉ thấy ba giá trị** chưa đủ chứng minh source subscription đóng ở đúng frame; `expectSubscriptions` ghi nhận phần đó.

### Unsubscribe chủ động từ chính test

~~~typescript
it('test unsubscribe sớm thì output không complete tự nhiên', () => {
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('-a-b-c-d-|');

    // Unsubscribe tại frame 6: a,b,c đã emit.
    expectObservable(source$, '^-----!').toBe('-a-b-c');
    expectSubscriptions(source$.subscriptions)
      .toBe('^-----!');
  });
});
~~~

`!` trong marble expectation của subscription là **điểm cắt quan sát**, không có nghĩa source tự emit `complete`. Vì thế expected output kết thúc bằng `c`, **không có dấu `|`**.

## 10. Group `(a|)`: next và complete cùng một frame

Một số operators phát giá trị cuối rồi complete ngay trong cùng virtual frame:

~~~typescript
import { take } from 'rxjs';

it('take(1) phát và complete cùng frame', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--a-b-c-|');
    const one$ = source$.pipe(take(1));

    expectObservable(one$).toBe('--(a|)');
  });
});
~~~

Nếu viết `'--a|'`, bạn vô tình yêu cầu **complete trễ thêm một frame** so với hành vi thật của `take(1)`. `(a|)` biểu thị hai notifications ở cùng thời điểm.

### Nhóm nhiều emissions đồng thời

~~~typescript
it('hai values cùng frame trước khi complete', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--(ab|)');
    expectObservable(source$).toBe('--(ab|)');
  });
});
~~~

Nhóm `(...)` mô tả **cùng frame**, nhưng các ký tự nhóm vẫn là thành phần của chuỗi marble được parser xử lý theo vị trí. Khi đặt khoảng trễ **sau nhóm**, đừng tự đoán timing bằng số ký tự; nên dùng `time(...)` hoặc kiểm tra bằng test với expected frame rõ.

## 11. Hàm `time(...)`: đặt thời gian vào ý nghĩa

`time` nhận marble có dấu kết thúc `|` để xác định **độ dài**. Ví dụ:

~~~typescript
it('time helper trả số frames cho debounce', () => {
  scheduler.run(({ time }) => {
    const threeFrames = time('---|');
    expect(threeFrames).toBe(3);
  });
});
~~~

Bạn có thể dùng giá trị ấy làm tham số operator:

~~~typescript
import { debounceTime } from 'rxjs';

it('debounce theo thời gian được mô tả bằng marble', () => {
  scheduler.run(({ cold, expectObservable, time }) => {
    const debounce = time('---|'); // 3ms ảo.
    const source$ = cold('a-b---c----|');

    const result$ = source$.pipe(
      debounceTime(debounce, scheduler)
    );

    expectObservable(result$).toBe('-----b---c-|');
  });
});
~~~

Trong `'a-b---c----|'`: a@0, b@2, c@6, complete@11. Khi mỗi input phải yên trong 3 frames, a bị b thay thế; b emit tại 5; c emit tại 9. `scheduler` được truyền minh bạch để operator dùng virtual clock. Run mode cũng phối hợp các RxJS standard async schedulers, nhưng explicit scheduler là cách làm dễ giải thích khi học.

### Vì sao không chỉ viết `debounceTime(300)`?

Viết literal `300` vẫn **đúng** trong run mode: đó là 300 frames/ms ảo. `time('300ms |')` hoặc `time('---|')` giúp test thể hiện **khoảng trễ quan hệ** với timeline. Chọn cách làm rõ yêu cầu mà không khiến nhóm phải đếm hàng trăm dấu `-`.

## 12. Time progression syntax: `10ms`, `1s`

Trong `scheduler.run`, RxJS hỗ trợ ký hiệu thời gian như `10ms`, `1s` và `5m` khi cú pháp có các khoảng trắng cần thiết. Nó đặc biệt hữu ích để biểu diễn 300 ms mà không viết 300 dấu `-`:

~~~typescript
it('timer virtual 300ms', () => {
  scheduler.run(({ expectObservable }) => {
    const result$ = timer(300, scheduler);
    expectObservable(result$).toBe('300ms (a|)', {
      a: 0
    });
  });
});
~~~

Trong snippet này cần import `timer` từ `rxjs`. `timer(300, scheduler)` phát 0 và complete **cùng frame 300**. Viết `300ms (a|)` làm rõ vị trí đầu tiên của event; không cần chờ 300 ms thật. **Cú pháp time progression chỉ có ý nghĩa trong run mode**, không mặc nhiên hoạt động như vậy ở TestScheduler legacy mode.

## 13. Lỗi thường gặp khi đọc marble

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Đếm `-` nhưng quên ký tự event cũng chiếm vị trí | Sai một frame | Vẽ frame index hoặc dùng `time` |
| Thêm `|` sau `take(1)` một frame | Complete thực ra đồng thời với cuối | Dùng `(a|)` |
| Coi `!` là `complete` | `!` là unsubscribe, không phải notification | Tách expected output/subscription |
| Coi cold events là absolute | Cold tính từ subscription | Cộng offset subscription |
| Coi hot stream sẽ replay quá khứ | Hot source thông thường không replay tự động | Đọc source semantics và điểm subscribe |
| Bỏ `#` trong expected | Error khác complete | So error notification |
| Quên source có thể không complete | Test tự “thêm” behavior | Omit `|` hoặc cắt bằng unsubscribe |
| Viết một marble cho hai subscribers cold | Mỗi subscriber có timeline riêng | `expectSubscriptions` với array |
| Mong mọi emission cùng một frame có thứ tự không rõ | Thứ tự notification vẫn quan trọng | Group và test rõ semantics đồng thời |

## 14. Test `delay`: dời notification về sau

~~~typescript
import { delay } from 'rxjs';

it('delay(2) dời next/complete hai frames', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-a-b-|');
    const result$ = source$.pipe(delay(2, scheduler));

    expectObservable(result$).toBe('---a-b-|');
  });
});
~~~

Source a@1, b@3, complete@5; result a@3, b@5, complete@7. Các subscriptions ở đây không cần thay đổi do `delay` chỉ **dịch lịch phát notifications**, không nhất thiết hủy upstream sớm.

**Chú ý error:** đừng mặc định `delay` làm mọi lỗi đến muộn giống `next`. Tùy operator/RxJS version, error có thể được truyền qua ngay; test lỗi riêng nếu nghiệp vụ phụ thuộc timing của error. Cần nêu rõ bạn muốn **delay data** hay **delay toàn bộ Notifications** (có thể dùng `materialize/delay/dematerialize` trong bài toán phù hợp).

## 15. Test `debounceTime`: im lặng đủ lâu mới emit

Đây là bài toán kinh điển của autocomplete:

~~~typescript
import { debounceTime } from 'rxjs';

it('chỉ emit sau khi nguồn im lặng ba frames', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('a-b---c----|');
    const output$ = source$.pipe(
      debounceTime(3, scheduler)
    );

    expectObservable(output$).toBe('-----b---c-|');
  });
});
~~~

| Event | Frame | Kết quả |
| --- | ---: | --- |
| a | 0 | Có b tại 2, trước hạn 3 → bỏ a |
| b | 2 | Không có event tới trước frame 5 → phát b@5 |
| c | 6 | Không có event tới trước frame 9 → phát c@9 |
| complete | 11 | Output complete@11 |

### Một case quan trọng: complete *trước khi* đủ debounce

`debounceTime` có semantics **flush giá trị đang chờ khi source complete**:

~~~typescript
it('complete có thể flush pending debounce sớm', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('a|');
    expectObservable(
      source$.pipe(debounceTime(10, scheduler))
    ).toBe('-(a|)');
  });
});
~~~

Tại frame 0 source emit a, frame 1 source complete. Dù còn lâu mới tới frame 10, `debounceTime` phát a và complete ngay **cùng frame 1**. Đây là trường hợp dễ gây nhầm khi chỉ test source là một `Subject` không bao giờ complete.

### Hai nguồn events giống nhau liền kề

`debounceTime` không tự so giá trị. Nếu source emit `'angular'` hai lần, chỉ dựa vào khoảng yên lặng để quyết định emission. Nếu muốn bỏ **cùng query liên tiếp** trong typeahead, thêm `distinctUntilChanged` trên normalized query state — nhưng không đặt comparator đó lên **manual Refresh command**.

## 16. Test `throttleTime`: nhận đầu đợt, bỏ sự kiện trong cửa sổ

Với `throttleTime(3)` mặc định `leading:true` và `trailing:false`, một emission được nhận rồi các emissions trong khoảng đang throttle sẽ bị bỏ.

~~~typescript
import { throttleTime } from 'rxjs';

it('throttleTime nhận a,c,e, bỏ b,d', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('a-b-c-d-e-|');
    const output$ = source$.pipe(
      throttleTime(3, scheduler, {
        leading: true,
        trailing: false
      })
    );

    expectObservable(output$).toBe('a---c---e-|');
  });
});
~~~

Input a@0, b@2, c@4, d@6, e@8; a mở khoảng throttle 0–3, c mở 4–7, e mở 8–11. b/d nằm trong cửa sổ throttle nên bị bỏ.

### Debounce khác throttle

| Operator | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| `debounceTime` | Chỉ emit khi input đã yên trong khoảng thời gian | Search query đang gõ |
| `throttleTime` | Giới hạn tần suất, thường nhận đầu cửa sổ | Pointer/scroll sampling |
| `auditTime` | Emit giá trị mới nhất sau khi cửa sổ audit kết thúc | Sampling cuối khoảng |
| `sampleTime` | Lấy latest value tại nhịp cố định | Dashboard sampling |

Không thay `debounceTime` bằng `throttleTime` cho autocomplete mà không xem lại UX: throttle có thể gửi query **sớm nhưng chưa hoàn chỉnh** trong khi debounce ưu tiên lần input cuối.

## 17. Test `timer` và `interval`: source theo virtual clock

~~~typescript
import { interval, take, timer } from 'rxjs';

it('timer phát một giá trị ở frame 3 rồi complete', () => {
  scheduler.run(({ expectObservable }) => {
    const source$ = timer(3, scheduler);
    expectObservable(source$).toBe('---(a|)', { a: 0 });
  });
});

it('interval(2) phát ba lần rồi take(3) complete', () => {
  scheduler.run(({ expectObservable }) => {
    const source$ = interval(2, scheduler).pipe(take(3));
    expectObservable(source$).toBe('--a-b-(c|)', {
      a: 0,
      b: 1,
      c: 2
    });
  });
});
~~~

`interval` không complete nếu không có operator cắt. Trong unit test, dùng `take`/`takeUntil` hoặc unsubscribe marble để **giới hạn vòng đời quan sát**, tránh infinite scheduling khi chạy scheduler tới vô hạn.

### Điều khiển thời gian dài không tốn thời gian thực

~~~typescript
it('sau 1s ảo chỉ emit một lần', () => {
  scheduler.run(({ expectObservable }) => {
    const source$ = timer(1000, scheduler);
    expectObservable(source$).toBe('1s (a|)', {
      a: 0
    });
  });
});
~~~

Thời gian trong `1s` là **một giây ảo**, test vẫn chạy đồng bộ theo scheduler. Dù vậy, nếu operator lập lịch cực nhiều công việc (ví dụ `interval(1)` tới hàng triệu frames), test vẫn **tốn CPU thật** để xử lý mọi scheduled actions. Virtual time không có nghĩa tính toán miễn phí.

## 18. Test `switchMap`: kết quả mới và hủy inner cũ

Một query mới tới khi query trước chưa hoàn tất. `switchMap` unsubscribe inner cũ và chỉ theo dõi inner mới.

~~~typescript
import { switchMap } from 'rxjs';

it('switchMap bỏ y của inner đầu, giữ x/y của inner sau', () => {
  scheduler.run(({
    cold, hot, expectObservable, expectSubscriptions
  }) => {
    const searches$ = hot('a---b-----|');
    const request$ = cold('--x---y|');

    const result$ = searches$.pipe(
      switchMap(() => request$)
    );

    expectObservable(result$).toBe('--x---x---y|');
    expectSubscriptions(request$.subscriptions).toBe([
      '^---!',
      '----^------!'
    ]);
  });
});
~~~

### Vẽ từng request

~~~text
outer:            a---b-----|
inner A start@0:  --x---y|     (đáng lẽ y@6)
                   ^---!       (b@4 đến → unsubscribe A@4)
inner B start@4:      --x---y| (x@6, y@10, complete@11)
output:           --x---x---y|
~~~

`expectSubscriptions` là bằng chứng quan trọng: inner A kết thúc vì **unsubscribe tại frame 4**, không phải vì tự complete ở frame 7. Output có x@2 (A), x@6 và y@10 (B); source outer complete@10, nhưng output chỉ complete khi inner B hoàn tất@11.

### Không suy cancellation là rollback backend

`switchMap` unsubscribe inner Observable. Với `HttpClient`, việc này thường khiến client hủy request đang chờ nếu transport hỗ trợ. Một server đã nhận POST có thể vẫn xử lý xong; một Promise SDK không hỗ trợ abort vẫn có thể chạy. Nếu có **callback độc lập ghi state**, còn cần `requestId`/generation guard ở điểm commit.

## 19. Test `exhaustMap` và `concatMap`: khác hẳn `switchMap`

`exhaustMap` bỏ outer events mới khi inner hiện tại đang active:

~~~typescript
import { exhaustMap } from 'rxjs';

it('exhaustMap bỏ b trong khi a chưa kết thúc', () => {
  scheduler.run(({ cold, hot, expectObservable }) => {
    const clicks$ = hot('a-b--c---|');
    const work$ = cold('---x|');

    const result$ = clicks$.pipe(
      exhaustMap(() => work$)
    );

    expectObservable(result$).toBe('---x----x|');
  });
});
~~~

a@0 mở inner phát x@3 complete@4; b@2 bị bỏ; c@5 mở inner phát x@8 complete@9. Với nút gửi form, `exhaustMap` có thể tránh double-submit khi đang pending; với search query mới, nó có thể **bỏ nhu cầu mới nhất** nên thường không hợp.

### concatMap xếp hàng

~~~typescript
import { concatMap } from 'rxjs';

it('concatMap xử lý hai inner tuần tự', () => {
  scheduler.run(({ cold, hot, expectObservable }) => {
    const events$ = hot('a--b---|');
    const work$ = cold('--x|');

    const result$ = events$.pipe(
      concatMap(() => work$)
    );

    expectObservable(result$).toBe('--x--x-|');
  });
});
~~~

a@0 mở inner x@2 complete@3; b@3 được xếp xử lý khi inner đầu hoàn tất và sinh x@5 complete@6; outer complete@7 nên output complete@7. Đây là behavior **tuần tự**, khác latest-only.

### Khi nào dùng mergeMap?

`mergeMap` cho phép nhiều inner cùng active; phù hợp các công việc độc lập nhưng **không đảm bảo thứ tự kết quả** theo thứ tự intent. Với kết quả tìm kiếm ghi vào **một state slot**, dùng mergeMap mà không có request correlation dễ khiến kết quả cũ ghi đè mới.

## 20. Test `retry` với backoff cố định trong virtual time

Retry không có nghĩa “lỗi biến mất”. Nó unsubscribe lần thất bại rồi **subscribe lại vào source**, và sau khi hết số lần cho phép có thể phát lỗi cuối.

~~~typescript
import { retry, timer } from 'rxjs';

it('retry đúng một lần, trì hoãn 2 frames', () => {
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const failure = new Error('temporary');
    const source$ = cold('-a-#', {
      a: 'partial'
    }, failure);

    const output$ = source$.pipe(
      retry({
        count: 1,
        delay: () => timer(2, scheduler)
      })
    );

    expectObservable(output$).toBe('-a----a-#', {
      a: 'partial'
    }, failure);

    expectSubscriptions(source$.subscriptions).toBe([
      '^--!',
      '-----^--!'
    ]);
  });
});
~~~

### Phân tích frames

| Bước | Frame | Giải thích |
| --- | ---: | --- |
| Subscribe 1 | 0 | Bắt đầu source |
| Emit a | 1 | Một next notification |
| Error 1 | 3 | Source kết thúc bằng lỗi |
| Hết delay | 5 | `timer(2)` sau error |
| Subscribe 2 | 5 | Source cold chạy lại |
| Emit a lần 2 | 6 | Source bắt đầu từ frame 5 |
| Error cuối | 8 | `count:1` đã hết, lỗi đi ra ngoài |

Một test chỉ assert **hai lần emit a** vẫn có thể bỏ sót thời gian delay. `expectSubscriptions` cho thấy lần đăng ký thứ hai thật sự bắt đầu tại frame 5.

### Khi retry không nên được dùng

Không retry một POST không idempotent mà không có **idempotency key/authorization/version policy** rõ ràng. `retry` có thể gửi lại side effect đã được backend xử lý dù client chưa nhận response. Với GET an toàn và các lỗi tạm thời, retry có thể phù hợp nhưng cần giới hạn số lần, chính sách delay và xử lý user cancel.

### Thử thêm một test thành công sau retry

~~~typescript
it('source trở nên thành công ở lần subscribe thứ hai', () => {
  scheduler.run(({ cold, expectObservable }) => {
    let attempt = 0;

    const source$ = defer(() => {
      attempt++;
      return attempt === 1
        ? cold('--#')
        : cold('-a|', { a: 'ok' });
    });

    expectObservable(source$.pipe(
      retry({
        count: 1,
        delay: () => timer(2, scheduler)
      })
    )).toBe('-----a|', { a: 'ok' });
  });
});
~~~

Giả định đã import `defer` từ `rxjs`. Error đầu ở frame 2; delay 2 đưa subscription thứ hai tới frame 4; emission `a` ở frame 5, complete@6. `defer` hữu ích khi bạn cần **mỗi subscription một hành vi** khác nhau. Đừng cài dữ liệu thử nghiệm bằng biến global dùng chung giữa các `it`.

## 21. Test `timeout`: chưa có giá trị đầu trong khoảng cho phép

~~~typescript
import {
  TimeoutError, catchError, of, timeout
} from 'rxjs';

it('timeout first:3 khi source emit muộn tại frame 4', () => {
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('----a|');

    const output$ = source$.pipe(
      timeout({ first: 3, scheduler }),
      catchError(error => of(
        error instanceof TimeoutError ? 'timeout' : 'other'
      ))
    );

    expectObservable(output$).toBe('---(t|)', {
      t: 'timeout'
    });
    expectSubscriptions(source$.subscriptions)
      .toBe('^--!');
  });
});
~~~

Tại frame 3, chưa có `next` (a dự kiến ở frame 4), nên `timeout` phát lỗi và unsubscribe source. `catchError` chuyển lỗi thành giá trị `'timeout'` rồi complete cùng frame. Không phải HTTP 504 thật: đây là **client timeout operator** trong Observable pipeline; backend có thể vẫn đang xử lý.

### Timeout first và each khác nhau

- `first` giới hạn thời gian chờ **giá trị đầu tiên**.
- `each` giới hạn khoảng **giữa các emissions liên tiếp**.
- Một hệ thống có thể cần timeout tổng thời gian request, timeout đọc dữ liệu hoặc deadline theo nghiệp vụ; chọn semantics phù hợp chứ không áp `timeout(3000)` một cách máy móc.

Test cho mỗi loại nên có các trường hợp trước ranh giới, bằng ranh giới, sau ranh giới và source complete không có value. **Trường hợp đúng tại ranh giới** có thể phụ thuộc thứ tự scheduled work cùng frame; hãy ghi rõ kỳ vọng và operator scheduling thay vì chỉ đo “đúng 3000 ms”.

## 22. Test `distinctUntilChanged`: tránh nhầm state với command

~~~typescript
import { distinctUntilChanged } from 'rxjs';

it('chỉ bỏ các giá trị giống nhau liền kề', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('a-a-b-b-a-|');
    const output$ = source$.pipe(distinctUntilChanged());

    expectObservable(output$).toBe('a---b---a-|');
  });
});
~~~

A đầu phát@0, A trùng@2 bị bỏ, B@4 được nhận, B trùng@6 bị bỏ, A@8 được nhận vì previous accepted value là B. Đây **không phải bộ nhớ toàn bộ giá trị đã xuất hiện**.

### Khi source là object

~~~typescript
interface Filter {
  readonly query: string;
  readonly category: string | null;
}

function sameFilter(a: Filter, b: Filter): boolean {
  return a.query === b.query &&
    a.category === b.category;
}

it('so filter theo field, không theo object identity', () => {
  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('a-b-c-|', {
      a: { query: 'angular', category: null },
      b: { query: 'angular', category: null },
      c: { query: 'rxjs', category: null }
    });

    expectObservable(source$.pipe(
      distinctUntilChanged(sameFilter)
    )).toBe('x---y-|', {
      x: { query: 'angular', category: null },
      y: { query: 'rxjs', category: null }
    });
  });
});
~~~

Vì b có cùng query/category với a nên bị loại; c@4 được phát. Nếu UI có nút **Refresh cùng query**, đừng trộn command ấy vào filter-state stream rồi để comparator bỏ mất. Test command riêng phải chứng minh hai clicks có thể tạo hai request attempts.

## 23. Case thực hành: debounce rồi switchMap khi user gõ tiếp

Kết hợp hai operators trong một test có cả emissions và subscriptions:

~~~typescript
it('debounce input và cancel request đang chờ', () => {
  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const typed$ = hot('a-b----c-----|', {
      a: 'a',
      b: 'an',
      c: 'angular'
    });

    // Request "an" chậm; chưa emit trước khi c đến.
    const slow$ = cold('------x|', { x: 'result-an' });
    // Request "angular" nhanh.
    const fast$ = cold('--z|', { z: 'result-angular' });

    const results$ = typed$.pipe(
      debounceTime(3, scheduler),
      distinctUntilChanged(),
      switchMap(query =>
        query === 'an' ? slow$ : fast$
      )
    );

    expectObservable(results$).toBe('------------z|', {
      z: 'result-angular'
    });
    expectSubscriptions(slow$.subscriptions)
      .toBe('-----^----!');
    expectSubscriptions(fast$.subscriptions)
      .toBe('----------^--!');
  });
});
~~~

### Tính timeline chính xác

~~~text
Raw input:
  a@0, an@2, angular@7, source complete@13

Sau debounceTime(3):
  an@5, angular@10

HTTP mô phỏng:
  slow$ "an": subscribe@5, dự định x@11,
              nhưng unsubscribe@10 → không có x.
  fast$ "angular": subscribe@10, z@12, complete@13.

Output:
  z@12, complete@13.
~~~

**Lưu ý:** nhờ source là hot, nhập a/an/angular là các sự kiện diễn ra ở các mốc cố định độc lập với việc API có được subscribe hay không. API là cold vì **mỗi lần gọi/search mới tạo một request attempt**.

### Vì sao test này tốt hơn “result cuối là angular”?

Vì nó chứng minh được ba quyết định:

1. a bị debounce bỏ, không mở request.
2. an có lúc đủ yên để mở request, nhưng **request ấy bị hủy** khi angular ổn định.
3. Chỉ angular result có quyền đi tới output.

Một test chỉ assert cuối cùng nhận `'result-angular'` có thể pass dù request `an` vẫn chạy và phát các side effects ngoài ý muốn.

### Số frame không phải số milliseconds ngoài đời

Trong `run` mode, 1 frame quy ước bằng 1 ms ảo; test này dùng 3 ms để **rút ngắn hình vẽ**. Khi đưa vào product, có thể dùng `debounceTime(250)` hoặc giá trị UX đo được. Thay 3 bằng 250 không đổi bản chất operator, nhưng cần test time progression để biểu diễn khoảng dài rõ ràng.

## 24. Kiểm tra concurrent subscriptions từ source chia sẻ

Hai subscribers độc lập vào một cold source sẽ tạo hai subscriptions; `shareReplay` có thể chia sẻ **cùng source instance**:

~~~typescript
import { shareReplay } from 'rxjs';

it('hai consumers đồng thời share một cold subscription', () => {
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('--a|');
    const shared$ = source$.pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );

    expectObservable(shared$, '^').toBe('--a|');
    expectObservable(shared$, '^').toBe('--a|');
    expectSubscriptions(source$.subscriptions)
      .toBe('^--!');
  });
});
~~~

**Giới hạn:** test này kiểm tra **hai consumers cùng tham gia một subscription đang sống**. `shareReplay` không tự có TTL hay invalidation chính xác khi backend thay đổi, và mỗi method call tạo một `source$.pipe(shareReplay(...))` mới vẫn có thể tạo GET riêng. Những semantics về completion/error/resubscribe của sharing phải được test riêng nếu cache có yêu cầu sản phẩm.

## 25. Đặt virtual scheduler thành dependency rõ ràng

Trong một số hàm nghiệp vụ, việc nhận scheduler dưới dạng parameter làm code dễ kiểm thử hơn:

~~~typescript
// search-events.ts
import {
  Observable, SchedulerLike, catchError,
  debounceTime, distinctUntilChanged, map,
  of, switchMap
} from 'rxjs';

export type SearchResult =
  | { readonly type: 'success'; readonly query: string;
      readonly result: string }
  | { readonly type: 'error'; readonly query: string };

export function createSearchResults(
  input$: Observable<string>,
  find: (query: string) => Observable<string>,
  scheduler: SchedulerLike,
  debounceMs = 3
): Observable<SearchResult> {
  return input$.pipe(
    map(query => query.trim()),
    debounceTime(debounceMs, scheduler),
    distinctUntilChanged(),
    switchMap(query => find(query).pipe(
      map(result => ({
        type: 'success' as const,
        query,
        result
      })),
      catchError(() => of({
        type: 'error' as const,
        query
      }))
    ))
  );
}
~~~

Ở đây `find` là dependency thay được: trong production có thể trỏ tới `HttpClient`, trong marble test trỏ tới một `cold` Observable. `scheduler` kiểm soát timer của `debounceTime`. Logic map/filter/catch error vẫn giữ nguyên ở cả hai môi trường.

### Kiểm thử hàm có scheduler dependency

~~~typescript
it('đúng: hai query, một success, một error', () => {
  scheduler.run(({ hot, cold, expectObservable }) => {
    const typed$ = hot('a-----b--------|', {
      a: 'angular',
      b: 'rxjs'
    });

    const result$ = createSearchResults(
      typed$,
      query => query === 'angular'
        ? cold('--x|', { x: 'Course A' })
        : cold('--#'),
      scheduler,
      2
    );

    expectObservable(result$).toBe('----s-----e----|', {
      s: {
        type: 'success', query: 'angular', result: 'Course A'
      },
      e: {
        type: 'error', query: 'rxjs'
      }
    });
  });
});
~~~

Timeline đúng: a@0 → debounce emit@2 → API cold emit@4; b@6 → debounce emit@8 → API cold error@10, được `catchError` đổi thành error value@10; source complete@15 → output complete@15. Expected `'----s-----e----|'` vì vậy có success@4, error@10, complete@15.

**Cách dự đoán sai phổ biến:** tự thêm hai success và hai error chỉ vì source `typed$` có nhiều ký tự. Thực tế, `debounceTime` và `switchMap` đã quyết định chính xác **bao nhiêu inner Observables được subscribe** và chúng phát bao nhiêu notifications. Bài test đúng ở trên phải được suy từ từng frame, không “điền thêm emissions” để khớp cảm giác.

## 26. Một nguyên tắc vàng: không “ảo hóa” RxJS rồi khẳng định HTTP cũng ảo

TestScheduler lập lịch các actions của **RxJS schedulers**. `HttpClient` trong Angular phụ thuộc HTTP backend và cơ chế request-response riêng; một request thật không tự complete ở frame 10 chỉ vì bạn viết `cold('----------a|')` trên giấy.

Để test service Angular có HttpClient, dùng:

1. `provideHttpClient()` và `provideHttpClientTesting()`.
2. `HttpTestingController.expectOne` để xác nhận request URL/params/method.
3. `flush(...)` hoặc `error(...)` để phát response/error một cách chủ động.
4. `cancelled`/`verify` để kiểm tra cleanup.
5. TestScheduler **riêng** cho phần pure RxJS timing, hoặc `fakeAsync/tick` ở test tích hợp nếu cần dùng Angular fake timers.

Chỉ **sau** khi test tích hợp có bằng chứng mới nói service phát đúng request và hủy đúng subscription. Marble test mô phỏng request bằng cold Observable chứng minh logic RxJS, nhưng không chứng minh URL hay HTTP adapter thực tế.

## 27. Angular TestBed integration: debounce + HttpTestingController

Một service local search chỉ dùng state của chính component owner:

~~~typescript
// debounced-courses.service.ts
import {
  DestroyRef, Injectable, inject, signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  Subject, catchError, debounceTime,
  distinctUntilChanged, map, of, startWith,
  switchMap
} from 'rxjs';

type SearchUi =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'ready';
      readonly query: string;
      readonly items: readonly string[];
    }
  | { readonly kind: 'error'; readonly query: string };

@Injectable()
export class DebouncedCoursesService {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly input$ = new Subject<string>();
  private readonly uiState = signal<SearchUi>({
    kind: 'idle'
  });

  readonly state = this.uiState.asReadonly();

  constructor() {
    this.input$.pipe(
      map(value => value.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap(query =>
        this.http.get<readonly string[]>(
          '/api/courses',
          { params: { q: query } }
        ).pipe(
          map(items => ({
            kind: 'ready' as const, query, items
          })),
          startWith({
            kind: 'loading' as const, query
          }),
          catchError(() => of({
            kind: 'error' as const, query
          }))
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(next => this.uiState.set(next));
  }

  search(value: string): void {
    this.input$.next(value);
  }
}
~~~

`HttpClient` generic ở đây chỉ dùng minh họa thời gian/cancellation; **không tự validate JSON runtime**. Một API production nên decode DTO/normalize IDs trước khi commit canonical state. `catchError` nằm trong inner để lần tìm sau vẫn hoạt động khi API trả 503.

### Component host chỉ để tạo đúng service owner

~~~typescript
import {
  Component, inject
} from '@angular/core';
import {
  DebouncedCoursesService
} from './debounced-courses.service';

@Component({
  standalone: true,
  template: '',
  providers: [DebouncedCoursesService]
})
class SearchHostComponent {
  readonly facade = inject(DebouncedCoursesService);
}
~~~

### Test Angular timer + HTTP (không dùng TestScheduler cùng lúc)

~~~typescript
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';

it('chỉ gửi latest GET sau debounce và hủy khi destroy', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [SearchHostComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(SearchHostComponent);
  fixture.detectChanges();
  const facade = fixture.componentInstance.facade;
  const http = TestBed.inject(HttpTestingController);

  facade.search('an');
  tick(150);
  facade.search('angular');

  // Chưa hết 300 ms kể từ input mới nhất.
  tick(299);
  http.expectNone(request =>
    request.url === '/api/courses'
  );

  tick(1);
  const first = http.expectOne(request =>
    request.method === 'GET' &&
    request.url === '/api/courses' &&
    request.params.get('q') === 'angular'
  );
  expect(facade.state().kind).toBe('loading');

  // Query mới chỉ hủy HTTP trước khi qua debounce mới.
  facade.search('rxjs');
  tick(300);
  expect(first.cancelled).toBeTrue();

  const second = http.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'rxjs'
  );
  expect(second.cancelled).toBeFalse();

  fixture.destroy();
  expect(second.cancelled).toBeTrue();
  http.verify({ ignoreCancelled: true });
}));
~~~

Test này chứng minh **vòng đời thực tế của service Angular** với `fakeAsync/tick` và `HttpTestingController`:

- Không gửi request cho `an` vì input mới đến trước 300 ms.
- Gửi GET `angular` sau 300 ms yên lặng.
- Khi `rxjs` đi qua debounce, `switchMap` hủy GET `angular` chưa hoàn tất.
- Khi host component bị destroy, `takeUntilDestroyed` hủy GET `rxjs` đang pending.

**Chi tiết quan trọng:** do `debounceTime` nằm **trước `switchMap`**, GET cũ không bị hủy ngay lúc user gõ `rxjs`, mà khi input đó đi qua debounce sau 300 ms. Nếu UX yêu cầu hủy ngay tại keystroke, phải thiết kế nguồn cancel riêng và viết thêm test.

### Khi nào không dùng fakeAsync?

`fakeAsync` phụ thuộc môi trường Angular testing phù hợp (đặc biệt các thiết lập Zone/timer patches). Với dự án zoneless hoặc test harness khác, dùng utilities được hỗ trợ theo phiên bản: fake timers của runner, `fixture.whenStable`, hoặc tách logic thời gian để test bằng TestScheduler. **Không lồng `scheduler.run` vào `fakeAsync` chỉ để “tăng độ an toàn”**; hai cơ chế đồng hồ tạo ra nguồn nhiễu không cần thiết.

## 28. NgRx Effects: Actions là hot, mỗi request là cold

Trong một NgRx Effect, `Actions` là luồng sự kiện dùng chung; mỗi lần Effect nhận `Load Requested` có thể tạo một HTTP Observable lạnh. Kiểm thử operator bằng TestScheduler không nhất thiết phải khởi động toàn bộ NgRx Store:

~~~typescript
// Mô hình thuần để luyện marble, chưa cần @ngrx/effects.
import {
  Observable, catchError, map, of, switchMap
} from 'rxjs';

interface LoadRequested {
  readonly type: 'load';
  readonly query: string;
  readonly requestId: string;
}

type ApiOutcome =
  | { readonly type: 'success';
      readonly requestId: string;
      readonly courses: readonly string[] }
  | { readonly type: 'failed';
      readonly requestId: string };

function loadCoursesPipeline(
  actions$: Observable<LoadRequested>,
  api: (query: string) => Observable<readonly string[]>
): Observable<ApiOutcome> {
  return actions$.pipe(
    switchMap(action =>
      api(action.query).pipe(
        map(courses => ({
          type: 'success' as const,
          requestId: action.requestId,
          courses
        })),
        catchError(() => of({
          type: 'failed' as const,
          requestId: action.requestId
        }))
      )
    )
  );
}
~~~

### Kiểm tra cancellation và action outcome

~~~typescript
it('Effect-style stream hủy request A khi B đến', () => {
  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$ = hot('a---b-----|', {
      a: { type: 'load' as const,
           query: 'angular', requestId: 'r1' },
      b: { type: 'load' as const,
           query: 'rxjs', requestId: 'r2' }
    });

    const slowA$ = cold('------x|', {
      x: ['Angular cũ']
    });
    const fastB$ = cold('--y|', {
      y: ['RxJS mới']
    });

    const result$ = loadCoursesPipeline(
      actions$,
      query => query === 'angular' ? slowA$ : fastB$
    );

    expectObservable(result$).toBe('------s---|', {
      s: {
        type: 'success',
        requestId: 'r2',
        courses: ['RxJS mới']
      }
    });
    expectSubscriptions(slowA$.subscriptions)
      .toBe('^---!');
    expectSubscriptions(fastB$.subscriptions)
      .toBe('----^--!');
  });
});
~~~

Source Actions a@0, b@4, complete@10; A dự định emit@6 nhưng bị hủy@4; B subscribe@4, emit@6, complete@7; output complete khi Actions complete@10. **Chỉ có outcome r2**; không cần kết quả r1 để “làm sạch” state.

### Test retry sau inner HTTP error

~~~typescript
it('inner catchError giữ Actions stream sống', () => {
  scheduler.run(({ hot, cold, expectObservable }) => {
    const actions$ = hot('a----b-----|', {
      a: { type: 'load' as const,
           query: 'bad', requestId: 'r1' },
      b: { type: 'load' as const,
           query: 'ok', requestId: 'r2' }
    });

    const failed$ = cold('--#');
    const success$ = cold('--x|', {
      x: ['Course']
    });

    const outcome$ = loadCoursesPipeline(
      actions$,
      query => query === 'bad' ? failed$ : success$
    );

    expectObservable(outcome$).toBe('--f----s---|', {
      f: { type: 'failed', requestId: 'r1' },
      s: {
        type: 'success',
        requestId: 'r2',
        courses: ['Course']
      }
    });
  });
});
~~~

Mốc: action a@0, HTTP error@2 được chuyển thành failed@2; action b@5, success@7; Actions complete@11, output complete@11. Nếu `catchError` bị đặt bên ngoài `switchMap` và trả `of(failed)` kết thúc, action b sau đó có thể không còn được xử lý trong cùng effect pipeline.

Trong app thật, dùng `provideMockActions`/TestBed hoặc functional Effect được inject để test integration/dispatch. Mô hình thuần ở đây tập trung **hợp đồng Observable timing** trước khi thêm DI và Store plumbing.

## 29. Test freshness A → B → A: cancellation chưa đủ cho mọi writers

Một chuỗi:

~~~text
T0  query = A, requestId = r1
T1  query = B, requestId = r2
T2  query = A, requestId = r3
T3  SDK callback r1 trả dữ liệu A cũ
T4  HTTP r3 trả dữ liệu A mới
~~~

`distinctUntilChanged` không chặn A cuối vì nó khác B ngay trước. `switchMap` hủy subscriptions của những inner nằm trong pipeline, nhưng **SDK callback nằm ngoài pipeline có thể vẫn chạy**.

Một pure state guard độc lập với scheduler:

~~~typescript
interface SearchState {
  readonly query: string;
  readonly requestId: string | null;
  readonly results: readonly string[];
}

function startSearch(
  state: SearchState,
  query: string,
  requestId: string
): SearchState {
  return { ...state, query, requestId, results: [] };
}

function acceptResult(
  state: SearchState,
  requestId: string,
  results: readonly string[]
): SearchState {
  if (state.requestId !== requestId) return state;
  return {
    ...state,
    results: [...results],
    requestId: null
  };
}

it('kết quả A1 cũ không có quyền ghi A2', () => {
  let state: SearchState = {
    query: '', requestId: null, results: []
  };
  state = startSearch(state, 'A', 'r1');
  state = startSearch(state, 'B', 'r2');
  state = startSearch(state, 'A', 'r3');

  const pendingR3 = state;
  state = acceptResult(state, 'r1', ['A cũ']);
  expect(state).toBe(pendingR3);

  state = acceptResult(state, 'r3', ['A mới']);
  expect(state.results).toEqual(['A mới']);
  expect(state.requestId).toBeNull();
});
~~~

**Vai trò của TestScheduler** là chứng minh subscription A1 bị hủy đúng thời điểm khi source **có thể hủy**. **Vai trò của state guard** là bảo vệ điểm ghi trước kết quả cũ từ bất kỳ writer nào. Không nên thay một bên bằng bên còn lại.

## 30. Vì sao TestScheduler không làm Promise native chạy theo marble?

Một Promise resolved được xử lý thông qua JavaScript microtask queue, không phải mặc định là action do RxJS TestScheduler lập lịch:

~~~typescript
// KHÔNG dùng cách này để đòi Promise phát trong một frame marble:
const promise$ = from(Promise.resolve('hello'));
// expectObservable(promise$).toBe('(a|)', { a: 'hello' });
~~~

`TestScheduler.run` flush virtual scheduled actions **đồng bộ**, còn Promise native tiếp tục qua microtask queue của JavaScript. Vì vậy một test như trên có thể không thấy giá trị tại thời điểm marble assertion. Với nguồn Promise:

- Dùng async/await, deferred Promise hoặc fake microtask tools thích hợp để kiểm tra outcome.
- Test **generation/request ID guard** khi Promise A giải quyết sau B.
- Tách logic RxJS dựa vào clock/scheduler thành hàm thuần có thể dùng `cold` mocks.
- Nếu SDK hỗ trợ `AbortSignal` hoặc cancellation API riêng, test đúng cơ chế ấy; `unsubscribe` Observable không tự dừng Promise.

### Không dùng `firstValueFrom` trong `run` callback rồi await

~~~typescript
// RỦI RO: virtual flush và native Promise resolution
// không phối hợp như một đồng hồ duy nhất.
scheduler.run(({ cold }) => {
  const resultPromise = firstValueFrom(cold('--a|'));
  // Không await resultPromise trong run callback.
});
~~~

`firstValueFrom` trả Promise; test dùng microtasks phải được thiết kế riêng. Nếu bạn cần kiểm tra thời gian emissions Observable, dùng `expectObservable`; nếu cần kết quả Promise, viết một async test có nguồn được kiểm soát và **không trộn giả định về hai scheduler**.

## 31. TestScheduler và Angular Signals: hai tầng khác nhau

Trong Angular Signals:

~~~typescript
const counter = signal(0);
const double = computed(() => counter() * 2);

counter.set(1);
counter.set(2);
counter.set(3);
expect(counter()).toBe(3);
expect(double()).toBe(6);
~~~

Đây là **cập nhật Signal đồng bộ**, không cần marble diagram. `computed` đọc dependency khi được truy cập và memoize, còn `effect`/render có cơ chế scheduling của Angular; không được kỳ vọng một effect callback cho **mỗi** `set` đồng bộ.

### Bridge `toObservable(signal)` không mặc nhiên là event log

Khi dùng `toObservable`, giá trị Signal chuyển sang Observable thông qua cơ chế Angular effect/stabilization. Nhiều `set` đồng bộ có thể được gộp để Observable chỉ thấy **trạng thái ổn định**; đây không phải bug của TestScheduler.

Nếu nghiệp vụ cần ghi nhận cả ba intents `increment(1)`, `increment(2)`, `increment(3)`, hãy ghi ở event boundary bằng `Subject`/NgRx Actions rồi derive state từ chúng. TestScheduler kiểm tra **Observable event timing**; TestBed/Signals tests kiểm tra **state và template synchronization**.

## 32. TestScheduler không virtualize những gì?

| Nguồn hành vi | TestScheduler.run điều khiển? | Cách test phù hợp |
| --- | --- | --- |
| `timer/interval` với RxJS scheduler | Có | Marble + scheduler |
| `debounceTime/delay/timeout` với scheduler phù hợp | Có | Marble + expected frames |
| `switchMap` cancellation trên cold inner mocks | Có | `expectSubscriptions` |
| `Subject` emit bằng `hot` fixture | Có, trong mô phỏng | Hot marble |
| Native Promise microtasks | Không mặc định | Async/deferred Promise tests |
| Browser fetch/network thật | Không | HTTP mocking/integration |
| `HttpClient` real backend/request lifecycle | Không trực tiếp | `HttpTestingController` |
| Browser DOM events thực từ người dùng | Không tự phát | Component/TestBed/browser tests |
| Angular change detection và Effect scheduling | Không trực tiếp | TestBed/fixture/testing utilities |
| Server-side transaction/rollback | Không | Backend integration/contract tests |
| WebSocket thật | Không | Adapter/mock WebSocket/test server |
| `Date.now` hoặc external clock không injected | Không nên giả định | Inject Clock abstraction |

Chỉ vì một test marble chạy nhanh không có nghĩa toàn hệ thống đã được kiểm tra về **latency mạng, concurrency backend, DOM performance hay memory leaks**.

## 33. Khi nào nên kết hợp TestScheduler và một scheduler factory?

Nếu nhiều services dùng timer, tạo một abstraction đủ hẹp để truyền scheduler/clock qua DI:

~~~typescript
// scheduler-port.ts — ví dụ thiết kế đơn giản.
import { InjectionToken } from '@angular/core';
import { asyncScheduler, SchedulerLike } from 'rxjs';

export const SEARCH_SCHEDULER = new InjectionToken<SchedulerLike>(
  'SEARCH_SCHEDULER',
  { factory: () => asyncScheduler }
);
~~~

Trong service:

~~~typescript
private readonly searchScheduler = inject(SEARCH_SCHEDULER);

readonly stableQuery$ = this.queryInput$.pipe(
  debounceTime(300, this.searchScheduler)
);
~~~

Trong **pure RxJS unit test**, truyền `scheduler` từ `TestScheduler` vào factory. Trong **Angular DI integration test**, có thể override provider với scheduler ảo nhưng phải phối hợp test execution/flush đúng mức; không vừa đăng ký TestScheduler vừa gọi `fakeAsync/tick` mà không phân rõ operator dùng đồng hồ nào.

### Khi không nên đưa scheduler vào DI

Một feature nhỏ chỉ có một `debounceTime` có thể dễ kiểm thử bằng pure function hoặc `fakeAsync` mà không cần token mới. Injection là công cụ giải quyết testability của phụ thuộc thời gian **khi có nhu cầu thực**; không nên bắt mọi phép map/filter đồng bộ đi qua scheduler abstraction.

## 34. `observeOn` khác `subscribeOn`: chuyển delivery hay chuyển subscription?

Hai operators cùng dùng scheduler nhưng thay đổi **hai thứ khác nhau**:

- `observeOn(scheduler, 2)` đưa **notifications tới observer** lên scheduler sau 2 frames; source có thể được subscribe ngay.
- `subscribeOn(scheduler, 2)` dời **thời điểm subscribe upstream** thêm 2 frames; cold source bắt đầu muộn hơn.

~~~typescript
import { observeOn, subscribeOn } from 'rxjs';

it('observeOn dời notifications, không dời source subscribe', () => {
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('-a|');
    const result$ = source$.pipe(
      observeOn(scheduler, 2)
    );

    expectObservable(result$).toBe('---a|');
    expectSubscriptions(source$.subscriptions)
      .toBe('^-!');
  });
});

it('subscribeOn dời source subscription', () => {
  scheduler.run(({
    cold, expectObservable, expectSubscriptions
  }) => {
    const source$ = cold('-a|');
    const result$ = source$.pipe(
      subscribeOn(scheduler, 2)
    );

    expectObservable(result$).toBe('---a|');
    expectSubscriptions(source$.subscriptions)
      .toBe('--^-!');
  });
});
~~~

Trong cả hai tests output có thể **trùng hệt** (a@3, complete@4), nhưng subscriptions không trùng. Đó là ví dụ rõ nhất về lý do cần `expectSubscriptions`. Nếu source có side effect tại subscription (HTTP request, WebSocket handshake, resource allocation), sự khác biệt này có ý nghĩa quan trọng.

## 35. Khi cần debug frame bằng `scheduler.now()`

Marble expectation là phương tiện test chính. Khi gặp timeline khó, bạn có thể ghi một log thuần trong test:

~~~typescript
it('ghi timeline tại điểm nhận mỗi value', () => {
  const observed: Array<{ frame: number; value: string }> = [];

  scheduler.run(({ cold }) => {
    const source$ = cold('--a-b-|');
    source$.subscribe(value => {
      observed.push({
        frame: scheduler.now(),
        value
      });
    });
  });

  // Assertion ở ngoài run callback, sau khi virtual flush.
  expect(observed).toEqual([
    { frame: 2, value: 'a' },
    { frame: 4, value: 'b' }
  ]);
});
~~~

**Quan trọng:** nếu assert `observed` **ngay trong callback `run` trước khi return**, scheduled emissions có thể chưa chạy. `expectObservable` tự đăng ký assertion để được thực hiện sau flush; với manual subscription như trên, assert ở **sau `run`**.

Không gắn `console.log` vào mọi emission của ứng dụng production để đo thời gian; logging có thể ảnh hưởng hiệu năng và lộ dữ liệu tìm kiếm. `scheduler.now()` trong test giúp tìm lỗi off-by-one mà không cần timer thật.

## 36. State transition với `scan`: thời gian ảo không thay bất biến

Một ví dụ mô phỏng state chọn Course:

~~~typescript
import { map, scan } from 'rxjs';

interface SelectionState {
  readonly selectedId: string | null;
}

type SelectionEvent =
  | { readonly type: 'select'; readonly id: string }
  | { readonly type: 'reset' };

const initialSelection: SelectionState = {
  selectedId: null
};

function reduceSelection(
  state: SelectionState,
  event: SelectionEvent
): SelectionState {
  return event.type === 'reset'
    ? { selectedId: null }
    : { selectedId: event.id };
}

it('scan cập nhật selection trên các action frames', () => {
  scheduler.run(({ hot, expectObservable }) => {
    const actions$ = hot('a-b-c-|', {
      a: { type: 'select' as const, id: 'C-101' },
      b: { type: 'select' as const, id: 'C-102' },
      c: { type: 'reset' as const }
    });

    const selected$ = actions$.pipe(
      scan(reduceSelection, initialSelection),
      map(state => state.selectedId)
    );

    expectObservable(selected$).toBe('x-y-z-|', {
      x: 'C-101',
      y: 'C-102',
      z: null
    });
  });
});
~~~

Test này đúng vì `scan` trả state mới mỗi event. Nhưng nếu nghiệp vụ có invariant **selectedId phải thuộc danh sách Course đang có**, việc test chỉ trục thời gian không đủ: hãy test **pure reducer/transition** để bảo vệ invariant và dùng marble để xác nhận **thứ tự events**. Không dùng TestScheduler thay cho domain tests.

## 37. Những lỗi TestScheduler thường gặp trong dự án

| Anti-pattern | Dấu hiệu | Giải pháp |
| --- | --- | --- |
| Dùng `setTimeout(301)` thay marble | Slow/flaky CI | `TestScheduler.run` cho RxJS timing |
| Dùng `done` với `run` sync | Test có thể chờ vô ích | Đồng bộ expectations, không `done` |
| Dùng native Promise trong `run` và kỳ vọng frame | Không thấy emission khi flush | Async/deferred test hoặc mock cold |
| Nested `fakeAsync` + `TestScheduler.run` | Hai đồng hồ khó phân tích | Tách pure stream và Angular integration |
| Đếm sai marker `(a|)` | Sai completion frame | Group events cùng frame |
| Quên `expectSubscriptions` | Không chứng minh cleanup | Assert `^`/`!` |
| Coi hot là tự replay | Nhận thiếu/khác events | Xác định source và subscription origin |
| Cold API mock được dùng như shared result một lần | Subscribe sau lại nhận cùng result | Cân nhắc cold vs hot/share |
| Error mock `#` không map error đúng | Assert so sai object | Truyền error value rõ |
| Không giới hạn `interval` | Infinite virtual actions | `take` hoặc unsubscribe |
| `retry` không giới hạn count | Infinite retries trong run | Bounded retry/backoff |
| `catchError` ở outer stream | Lỗi đầu làm chết nguồn intent | Inner catch trong `switchMap` |
| Test chỉ output của `switchMap` | Có thể bỏ sót late subscription | Assert inner subscriptions |
| Comparator `distinctUntilChanged` cho cả Refresh | Mất user intent | Tách command khỏi state |
| `debounceTime` đặt trước switchMap nhưng mong cancel ngay | Request cũ chạy trong lúc debounce | Thiết kế cancel ngay nếu cần |
| Marble mô phỏng HTTP được coi là HTTP test thật | Sai URL/params vẫn lọt | `HttpTestingController` |
| So `Date.now()` như virtual clock | Phụ thuộc thời gian thật | Inject scheduler/clock |
| Biến marble expected được copy từ actual | Test không kiểm logic | Đặc tả expected độc lập |
| Viết test “đúng” nhưng không có completion/error | Không kiểm terminal semantics | Assert `|`/`#` đúng contract |
| Đưa `console.log` vào every emission | Overhead và spam | Test counters/tracing có kiểm soát |

## 38. Quy trình điều tra một marble test thất bại

~~~mermaid
flowchart TD
    FAIL["Marble assertion thất bại"]
    SOURCE{"Source là cold hay hot?"}
    SUB{"Subscription bắt đầu khi nào?"}
    OP{"Operator dùng scheduler nào?"}
    SAME{"Events cùng frame?"}
    UNSUB{"Source bị unsubscribe sớm?"}
    NEXT{"Output next/error/complete đúng?"}
    FIX1["Vẽ absolute frames + offset"]
    FIX2["Thêm expectSubscriptions"]
    FIX3["Inject virtual scheduler"]
    FIX4["Dùng nhóm (a|) nếu đồng thời"]
    FIX5["Kiểm tra takeUntil/switchMap"]
    FIX6["So expected độc lập với actual"]
    FAIL --> SOURCE
    SOURCE -->|Chưa rõ| FIX1
    SOURCE -->|Rõ| SUB
    SUB -->|Chưa rõ| FIX2
    SUB -->|Rõ| OP
    OP -->|Sai nguồn| FIX3
    OP -->|Đúng| SAME
    SAME -->|Có| FIX4
    SAME -->|Không| UNSUB
    UNSUB -->|Có| FIX5
    UNSUB -->|Không| NEXT
    NEXT --> FIX6
~~~

### Cách tìm lỗi off-by-one

Lấy nguồn `'--a-b-|'`, viết ra:

~~~text
Frame index: 0 1 2 3 4 5 6
Source:      - - a - b - |
~~~

Nếu chèn `delay(2)`:

~~~text
Frame index: 0 1 2 3 4 5 6 7 8
Output:      - - - - a - b - |
~~~

Output phải là `'----a-b-|'`. Dùng bảng frame quan trọng hơn việc nhìn số dấu gạch một cách cảm tính. Khi operator có **đồng thời emit và complete**, hãy dùng `(a|)` thay vì vẽ completion sang frame mới.

## 39. Bài tập tổng hợp: typeahead với bốn inputs, ba requests

### Dữ kiện đầu vào

Một component Angular có ô tìm Course. User nhập các giá trị theo timeline hot:

~~~text
Input:  a-b----c------d-------|

a = "a"        ở frame 0
b = "an"       ở frame 2
c = "angular"  ở frame 7
d = "rxjs"     ở frame 14
complete       ở frame 22
~~~

Input đi qua `debounceTime(3)` rồi `distinctUntilChanged()`, tiếp đến `switchMap` gọi API:

~~~text
API("an")       = cold("------x|"), x = "result-an"
API("angular")  = cold("--y|"),     y = "result-angular"
API("rxjs")     = cold("--#"),      lỗi sau 2 frames
~~~

Lỗi API được catch **bên trong switchMap** và chuyển thành message `'error-rxjs'`, không làm source typed input chết. Tất cả source/inner đều là mô phỏng ảo cho RxJS. Không có HttpClient thật trong bài toán này.

### Code khởi tạo đề bài

~~~typescript
import {
  catchError, debounceTime,
  distinctUntilChanged, map, of, switchMap
} from 'rxjs';

it('BÀI TẬP: dự đoán output và subscriptions', () => {
  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const input$ = hot('a-b----c------d-------|', {
      a: 'a',
      b: 'an',
      c: 'angular',
      d: 'rxjs'
    });

    const slow$ = cold('------x|', {
      x: 'result-an'
    });
    const fast$ = cold('--y|', {
      y: 'result-angular'
    });
    const failed$ = cold('--#');

    const result$ = input$.pipe(
      debounceTime(3, scheduler),
      distinctUntilChanged(),
      switchMap(query => {
        const response$ = query === 'an'
          ? slow$
          : query === 'angular'
            ? fast$
            : failed$;

        return response$.pipe(
          map(value => ({
            kind: 'data' as const,
            value
          })),
          catchError(() => of({
            kind: 'error' as const,
            value: 'error-rxjs'
          }))
        );
      })
    );

    // Che expected dưới đây rồi tự vẽ trước khi chạy.
    expectObservable(result$).toBe(
      '------------s------e--|',
      {
        s: { kind: 'data', value: 'result-angular' },
        e: { kind: 'error', value: 'error-rxjs' }
      }
    );
    expectSubscriptions(slow$.subscriptions)
      .toBe('-----^----!');
    expectSubscriptions(fast$.subscriptions)
      .toBe('----------^--!');
    expectSubscriptions(failed$.subscriptions)
      .toBe('-----------------^-!');
  });
});
~~~

Để tiện sao chép và chạy, code đã chứa **đáp án kỳ vọng** trong `toBe`; trước khi xem phần tự đối chiếu, hãy che các chuỗi expected và **tự tính lại**. Bài tập không được phép bỏ `expectSubscriptions`.

### Phần A — Vẽ bảng frame

Điền:

| Event | Frame input | Frame sau debounce | API subscribe | API emit/error | API unsub/complete |
| --- | ---: | ---: | ---: | ---: | ---: |
| a = `a` | 0 | ? | ? | ? | ? |
| b = `an` | 2 | ? | ? | ? | ? |
| c = `angular` | 7 | ? | ? | ? | ? |
| d = `rxjs` | 14 | ? | ? | ? | ? |

Sau đó giải thích vì sao `result-an` **không** có trong output, dù API `an` đã được subscribe.

### Phần B — Thay đổi một operator

Thay `switchMap` bằng `mergeMap`, giữ nguyên các sources. Liệu `result-an` có xuất hiện không? Nếu có, ở frame nào và vì sao có thể gây **stale query result** trong component?

Gợi ý: source `an` subscribe frame 5, cold response có `x` sau 6 frames. `angular` chỉ được debounce emit ở frame 10.

### Phần C — Chỉnh policy cancellation

Product owner nói: “Người dùng vừa gõ query mới thì hủy GET cũ **ngay**, không chờ đủ 3 frames debounce.” Đề xuất một thiết kế RxJS có **cancel channel nhận raw input ngay lập tức** và một channel gửi request sau debounce.

Không nhất thiết viết một implementation hoàn chỉnh, nhưng phải chỉ ra:

- Source phát tín hiệu cancel ở thời điểm nào?
- Khi nào gửi GET mới?
- Result cũ đã về trước cancel có được hiển thị không?
- Nếu SDK không abort được, điểm ghi state guard bằng gì?

### Phần D — Kiểm thử ranh giới

Viết thêm ít nhất bốn tests:

1. Source complete khi đang có pending debounce.
2. `takeUntil` cắt trước một inner emission.
3. HTTP-like error ở frame 2; user query mới vẫn được xử lý.
4. Result A1 đến sau A2 có cùng query A không được commit.

Phân biệt rõ tests nào nên dùng `TestScheduler` và tests nào nên dùng **pure state transition** hoặc `HttpTestingController`.

### Phần E — Chuẩn hóa query và refresh

Thêm bước `map(q => q.trim().toLocaleLowerCase('vi'))` trước `distinctUntilChanged`. Nếu `' Angular '` và `'angular'` là cùng query, chúng phải được coi tương đương theo yêu cầu tìm kiếm. Tuy nhiên, nếu user bấm **Tải lại** hai lần với query `'angular'`, phải giữ hai intents; hãy vẽ hai streams riêng **query state** và **refresh commands**.

## 40. Đáp án tự đối chiếu — frame và subscriptions

### Phần A

| Input | Raw frame | Sau debounce | API subscription | Outcome | Kết quả |
| --- | ---: | ---: | --- | --- | --- |
| a | 0 | Không emit | Không có | b@2 đến trước hạn@3 | Bỏ a |
| an | 2 | 5 | `slow$` từ 5 tới 10 | x dự kiến@11 | Canceled trước x |
| angular | 7 | 10 | `fast$` từ 10 tới 13 | y@12 | Emit `result-angular` |
| rxjs | 14 | 17 | `failed$` từ 17 tới 19 | error@19 | Emit `error-rxjs` nhờ catch |

Các expected marbles:

~~~text
Result:
------------s------e--|

Slow request:
-----^----!

Fast request:
----------^--!

Error request:
-----------------^-!
~~~

**Giải thích:** `an` đã được debounce emit@5 và mở GET; đến frame10, query `angular` được emit nên `switchMap` unsubscribe `slow$` trước khi slow dự định phát x@11. `fast$` mở@10 phát y@12 và complete@13. Query `rxjs` mở request ở frame17, request error@19; inner `catchError` đổi nó thành value trong cùng frame. Input hot complete@22, output complete@22.

### Phần B

Với `mergeMap`, inner `slow$` không bị unsubscribe khi `angular` tới. Vì vậy **result-an** sẽ emit ở frame **11**, rồi `result-angular` emit frame **12**, tiếp theo error của rxjs ở 19. Nếu UI nhận kết quả nào cũng ghi vào một slot `searchResults` mà không so request ID/query generation, dữ liệu `an` có thể xuất hiện **sau khi user đã đổi sang angular** (stale) — một lỗi consistency.

Không nên kết luận `mergeMap` luôn sai: nó phù hợp các công việc độc lập (ví dụ tải thumbnail cho nhiều IDs) nhưng không tự đảm bảo **latest-only** cho một search result slot.

### Phần C

Một thiết kế đáp ứng hủy ngay:

~~~text
raw input ----> cancel-current-request notifier
         +----> normalize -> debounce -> distinct -> start-next-GET
~~~

Khi nhận một raw input **mới thật sự khác filter đã commit**, notifier có thể cancel inner hiện tại ngay. Sau khoảng debounce, mới subscribe GET mới. Cần quyết định khi người dùng nhập lại cùng query (đang chờ) thì có thực sự cancel không; đó là UX policy phải test. Bất kỳ callback Promise SDK ngoài Observable vẫn cần **requestId/generation guard**.

### Phần D

- `debounceTime` khi complete có thể flush pending value: TestScheduler, ví dụ `'a|'` → `'-(a|)'`.
- `takeUntil` cắt inner/source trước next: TestScheduler với `expectSubscriptions`, ví dụ notifier frame 6.
- HTTP-like lỗi rồi query mới: pure RxJS TestScheduler với cold `#` và `catchError` trong `switchMap`. Nếu kiểm thật HttpClient URL/503, dùng `HttpTestingController`.
- A1→B→A2: pure reducer/request ID test tại commit và marble test subscription cancellation; nếu SDK callback không abort được, thêm deferred Promise integration test.

### Phần E

**Query state** có thể dedupe những snapshots liên tiếp theo normalized query; **Refresh command** không bị dedupe theo query. Cả hai nhánh có thể phát một intent vào latest-only request coordinator; không lọc Refresh chỉ vì query không đổi.

## 41. Câu hỏi nhanh: completion cùng frame

### Câu 1

~~~typescript
const source$ = cold('--a-b-c-|');
const output$ = source$.pipe(take(1));
~~~

Chọn expected:

~~~text
A. --a|
B. --(a|)
C. --a-b-c-|
D. --a---|
~~~

**Đáp án: B. `'--(a|)'`.** `take(1)` emit a tại frame 2 rồi complete **ngay cùng frame**. A sai vì `|` đứng frame 3, tức complete trễ một frame; C không áp dụng `take(1)`; D còn trễ hơn.

### Câu 2

~~~typescript
const source$ = cold('--x|');
expectObservable(source$, '----^').toBe(/* ? */);
~~~

**Đáp án:** `'------x|'`. Subscribe ở frame 4; cold source phát x sau 2 frames tức frame 6, complete sau 3 frames tức frame 7. Với hot source chỉ emit ở absolute frame 2, subscriber đến frame 4 sẽ không thấy x cũ trừ khi source có cơ chế replay.

### Câu 3

~~~typescript
const source$ = cold('-x-#');
const result$ = source$.pipe(
  retry({
    count: 1,
    delay: () => timer(2, scheduler)
  })
);
~~~

**Đáp án:**

~~~typescript
expectObservable(result$).toBe('-x----x-#');
expectSubscriptions(source$.subscriptions).toBe([
  '^--!',
  '-----^--!'
]);
~~~

Lần 1: x@1, error@3. Chờ 2 frames tới 5, subscribe lại; lần 2 x@6, error cuối@8. Sau `count:1`, không có subscription thứ ba.

## 42. Checklist tự kiểm tra trước khi merge marble test

1. **Contract:** đã viết rõ input events, expected values, completion/error và cancellation chưa?
2. **Scheduler:** operator đang chạy với virtual scheduler của đúng test chưa?
3. **Run:** mỗi test có `new TestScheduler` riêng, tránh giữ cache/trạng thái chéo giữa các `it`?
4. **Frames:** đã kiểm tra frameTimeFactor của `run` mode, không nhầm với legacy mode?
5. **Source:** `cold`/`hot` đã phản ánh việc source thật có chạy lại trên subscribe hay không?
6. **Subscriptions:** đã phân biệt source subscription frame với absolute event frame?
7. **Marble maps:** ký hiệu a/b/x có map tới đúng values và types?
8. **Terminal:** `|` và `#` có đứng đúng frame, hay cần `(a|)`?
9. **Infinite streams:** có `take`/unsubscribe để test không lập lịch vô hạn?
10. **Debounce:** có case input mới trước hạn và case source complete khi đang pending?
11. **Throttle:** cấu hình leading/trailing đã được ghi rõ?
12. **SwitchMap:** có assert cả inner cancellation bằng `expectSubscriptions`?
13. **Retry:** số lần subscribe, delay và terminal error đúng giới hạn?
14. **Timeout:** đã xác định `first`/`each`/total deadline rõ?
15. **Object equality:** `distinctUntilChanged` comparator có so đúng field?
16. **Commands:** manual Refresh/retry có bị dedupe theo query một cách sai không?
17. **Error scope:** `catchError` trong inner pipeline nếu muốn event source còn sống?
18. **No native promises:** test không giả định Promise microtask là virtual frame?
19. **Angular boundary:** HTTP request thực được test bằng `HttpTestingController` riêng?
20. **Lifecycle:** nếu yêu cầu hủy khi destroy, test có verify subscription/`cancelled`?
21. **Stale guard:** callback ngoài pipeline có request ID/generation guard tại state commit?
22. **Signals bridge:** không mặc định `toObservable(signal)` phát một event cho mỗi synchronous `set`?
23. **Readable expected:** expected marble được suy từ yêu cầu, không copy actual trace rồi gọi pass?
24. **Deterministic:** không `sleep`, `setTimeout`, randomized input không seed hay log timing phụ thuộc máy?
25. **Version:** TestScheduler/run helper/scheduler APIs khớp RxJS và Angular version đang dùng?

## 43. Rubric tự chấm bài thực hành

| Tiêu chí | Điểm |
| --- | ---: |
| Hiểu marble grammar, cold/hot và subscription origin | 20 |
| Tính đúng frames cho debounce và latest-only request | 20 |
| `expectObservable` đầy đủ next/error/complete | 15 |
| `expectSubscriptions` cho ba inner requests | 15 |
| Giải thích mergeMap vs switchMap và stale result | 10 |
| Test lỗi/retry/timeout/cancellation ranh giới | 10 |
| Phân biệt TestScheduler, Angular fakeAsync và HTTP testing | 10 |
| **Tổng** | **100** |

**Lỗi nặng:** assertion expected đẹp nhưng sai thời điểm, nhầm `!` thành `|`, không test unsubscribe khi mục tiêu là hủy, dùng native Promise trong `run` rồi kết luận RxJS không phát, hoặc tuyên bố HTTP/backend đã rollback chỉ vì marble inner bị unsubscribe.

## 44. Tài liệu tham khảo

- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler): API `TestScheduler`, `run` và helpers.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): ký hiệu marble, cold/hot, virtual time và run mode.
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime): khoảng yên lặng và nguồn complete.
- [RxJS — throttleTime](https://rxjs.dev/api/operators/throttleTime): leading/trailing, duration.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): latest-only inner subscription.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): kết thúc khi notifier phát.
- [RxJS — retry](https://rxjs.dev/api/operators/retry): giới hạn retry và delay.
- [RxJS — timeout](https://rxjs.dev/api/operators/timeout): timeout first/each.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): equality các giá trị liền kề.
- [RxJS — observeOn](https://rxjs.dev/api/operators/observeOn) và [subscribeOn](https://rxjs.dev/api/operators/subscribeOn): lập lịch delivery và subscription.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `flush`, `cancelled`.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed`, `toSignal`, `toObservable`.
- [Angular — Testing](https://angular.dev/guide/testing): TestBed, `fakeAsync/tick` và kiểm thử component.
- [NgRx — Effects](https://ngrx.io/guide/effects): cách dùng Actions/Effects với RxJS.
- [Jasmine — Matchers](https://jasmine.github.io/api/edge/matchers.html): `toEqual`, `toBe` và test assertions.

### Lưu ý tương thích và phạm vi ví dụ

Các snippets dùng phong cách RxJS **7.x** với `TestScheduler.run`, Jasmine và Angular standalone TestBed. Tham chiếu project thật cần kiểm tra version RxJS/Angular/NgRx đang cài, đặc biệt syntax time progression, timer scheduler overloads, `fakeAsync` trong môi trường zoneless và NgRx Effects test utilities. Những ví dụ marble ở đây có mục tiêu **đúng về mô hình RxJS**; bài STEP 4 không chạy compilation/build tự động, và kiểm tra QA chuyên môn tiếp theo thuộc quy trình riêng.

## Tổng kết

**Sử dụng TestScheduler để điều khiển thời gian ảo** giúp kiểm thử chính xác những điều rất khó khẳng định bằng `setTimeout` thật: sự kiện phát ở **frame nào**, một source cold bắt đầu tính thời gian từ **lúc subscribe**, một hot stream có bỏ lỡ event quá khứ hay không, `debounceTime` có flush khi complete, `retry` subscribe lại sau bao lâu, và `switchMap` **unsubscribe inner cũ tại mốc nào**. Viết `expectObservable` cho next/error/complete, đồng thời viết `expectSubscriptions` cho cleanup; chú ý `(a|)` khi completion cùng frame. Trong Angular, dùng TestScheduler cho **pure RxJS timeline**, `HttpTestingController` cho requests và `fakeAsync`/TestBed khi cần test vòng đời component/timers; không giả định Promise, DOM, network hay backend transaction trở thành virtual chỉ vì đang ở `run`. Với luồng tìm kiếm hoặc NgRx Effects, kết hợp cancellation với **request ID/generation guard ở điểm commit** để kết quả bất đồng bộ cũ không âm thầm ghi đè state mới. Mục tiêu cuối cùng không chỉ là test nhanh hơn, mà là **test có thời gian, subscription và hành vi được chứng minh, tái lập được và bảo vệ đúng nghiệp vụ**.
