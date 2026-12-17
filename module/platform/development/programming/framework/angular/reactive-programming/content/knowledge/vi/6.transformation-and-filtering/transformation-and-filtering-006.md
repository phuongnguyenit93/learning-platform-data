# Bỏ qua giá trị bằng skip, skipWhile và lọc theo điều kiện

Một Observable có thể phát các giá trị mà ứng dụng **chưa cần xử lý**, chẳng hạn trạng thái khởi tạo, những lần đo đầu tiên khi cảm biến chưa ổn định, hoặc từ khóa không đáp ứng điều kiện tìm kiếm. Trong RxJS, ba toán tử thường được dùng là `skip`, `skipWhile` và `filter`. Chúng đều ngăn một số giá trị đi xuống subscriber, nhưng **điều kiện dừng bỏ qua hoàn toàn khác nhau**.

Bài học thuộc chương **Biến đổi và lọc** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm ở đây là dùng đúng toán tử lọc trên từng luồng, dự đoán đầu ra và bảo đảm các giá trị bị bỏ qua không làm sai tiến trình hiển thị của ứng dụng Angular.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt chính xác `skip(n)`, `skipWhile(predicate)` và `filter(predicate)`.
2. Dự đoán giá trị đi qua toán tử, thời điểm predicate được gọi và tác động của thứ tự ghép toán tử.
3. Giải thích vì sao thao tác lọc **không ngừng producer chạy**, không mặc nhiên hủy HTTP và không chặn `error`/`complete`.
4. Nhận diện nguy cơ của `skip(1)` khi đọc `BehaviorSubject` hoặc `FormControl.valueChanges`.
5. Thiết kế luồng tìm kiếm Angular xử lý từ khóa không hợp lệ, trạng thái `idle/loading/success/error` và hủy kết quả cũ.
6. Viết kiểm thử RxJS xác nhận điều kiện bỏ qua theo từng subscription và theo thời gian ảo.

## 1. Nhìn nhanh ba toán tử

Giả sử Observable phát lần lượt sáu giá trị:

~~~text
Nguồn:                 0 -- 1 -- 0 -- 2 -- 0 -- 3 --|
skip(2):                        0 -- 2 -- 0 -- 3 --|
skipWhile(x < 2):                    2 -- 0 -- 3 --|
filter(x >= 2):                      2 ------- 3 --|
~~~

Các khoảng trắng trong sơ đồ chỉ để căn hình, **không biểu diễn thời gian chính xác**. Điều cốt lõi:

| Toán tử | Quy tắc | Khi nào phát? | Có thể bỏ tiếp sau khi đã phát? |
| --- | --- | --- | --- |
| `skip(2)` | Bỏ qua đúng hai thông báo `next` đầu tiên | Từ giá trị thứ ba, không xét nội dung | **Không**, kể từ khi đủ hai giá trị |
| `skipWhile(x => x < 2)` | Bỏ qua liên tiếp khi predicate còn đúng | Phát **ngay giá trị đầu tiên** khiến predicate sai và tất cả giá trị sau | **Không**, đã mở cổng thì không đóng lại |
| `filter(x => x >= 2)` | Kiểm tra điều kiện ở **mỗi** giá trị | Phát các giá trị thỏa predicate ở bất kỳ thời điểm nào | **Có**, giá trị tiếp theo không thỏa vẫn bị loại |

Code tạo đúng ba đầu ra:

~~~typescript
import { filter, of, skip, skipWhile } from 'rxjs';

const values = [0, 1, 0, 2, 0, 3];

of(...values).pipe(skip(2)).subscribe(value => console.log('skip', value));
// skip 0
// skip 2
// skip 0
// skip 3

of(...values)
  .pipe(skipWhile(value => value < 2))
  .subscribe(value => console.log('skipWhile', value));
// skipWhile 2
// skipWhile 0
// skipWhile 3

of(...values)
  .pipe(filter(value => value >= 2))
  .subscribe(value => console.log('filter', value));
// filter 2
// filter 3
~~~

Ba toán tử này **không thay đổi giá trị được giữ lại**. Nếu muốn biến đổi giá trị, kết hợp thêm `map` ở vị trí thích hợp trong pipeline.

## 2. skip(n): bỏ theo số lượng emission

`skip(n)` bỏ qua `n` lần `next` đầu tiên của **mỗi subscription** vào kết quả pipeline. Nó không hỏi giá trị bao nhiêu, không xét nội dung object và không chờ `n` mili giây.

~~~typescript
import { of, skip } from 'rxjs';

of('seed', 'ready', 'changed', 'done')
  .pipe(skip(2))
  .subscribe({
    next: value => console.log('nhận:', value),
    complete: () => console.log('hoàn tất')
  });
~~~

Kết quả:

~~~text
nhận: changed
nhận: done
hoàn tất
~~~

- `skip(0)` không bỏ qua giá trị nào.
- Khi nguồn có ít hơn `n` giá trị rồi hoàn tất, subscriber không nhận `next` nhưng vẫn nhận `complete`.
- Khi nguồn phát lỗi trước khi đủ `n` giá trị, lỗi vẫn đi xuống subscriber. `skip` **không phải toán tử bắt lỗi**.
- Bộ đếm không dùng chung giữa hai subscription độc lập vào một pipeline cold.

### Vì sao `skip` không ngăn xử lý ở upstream?

~~~typescript
import { of, skip, tap } from 'rxjs';

of('a', 'b', 'c')
  .pipe(
    tap(value => console.log('nguồn:', value)),
    skip(2)
  )
  .subscribe(value => console.log('subscriber:', value));
~~~

Kết quả:

~~~text
nguồn: a
nguồn: b
nguồn: c
subscriber: c
~~~

`tap` đứng trước `skip` vẫn thấy cả ba giá trị. Bỏ qua ở downstream **không hoàn tác side effect upstream**. Với một HTTP Observable, việc áp dụng `skip(1)` lên kết quả HTTP không khiến request đầu tiên “không được gửi”: request vẫn có thể được thực hiện nhưng kết quả đầu tiên bị bỏ.

### Khi nào chọn `skip(n)`?

Chỉ chọn khi **số emission đầu phải bỏ qua đã biết chắc** và độc lập với nội dung: chẳng hạn một protocol minh họa cam kết hai gói tín hiệu đầu chỉ để hiệu chuẩn. Không dùng `skip(1)` như cách tổng quát để “bỏ qua giá trị khởi tạo” khi chưa xác định loại nguồn và thời điểm người dùng đăng ký.

## 3. skipWhile: bỏ qua một giai đoạn ban đầu

`skipWhile(predicate)` đánh giá giá trị lần lượt **cho đến khi predicate trả `false` lần đầu**. Giá trị làm predicate sai được phát ngay, sau đó mọi giá trị tiếp theo đi qua, **kể cả khi chúng lại thỏa predicate cũ**.

~~~typescript
import { of, skipWhile } from 'rxjs';

of('connecting', 'connecting', 'ready', 'connecting', 'ready')
  .pipe(skipWhile(status => status !== 'ready'))
  .subscribe(value => console.log(value));
~~~

Kết quả:

~~~text
ready
connecting
ready
~~~

Khi gặp `ready` đầu tiên, cổng đã mở. Trạng thái `connecting` xuất hiện lại không bị bỏ. Đây là khác biệt lớn nhất so với `filter(status => status === 'ready')`, vốn chỉ phát hai lần `ready`.

~~~mermaid
flowchart LR
    A["Các emission đầu"] --> P{"Predicate vẫn đúng?"}
    P -->|"Có"| B["Bỏ qua next"]
    B --> P
    P -->|"Sai lần đầu"| O["Mở cổng, phát giá trị này"]
    O --> F["Mọi next sau đều đi qua"]
~~~

`skipWhile` phù hợp khi ta muốn **bỏ qua pha khởi động trước khi một điều kiện sẵn sàng xuất hiện**, nhưng vẫn cần quan sát mọi biến động sau thời điểm đó, kể cả quay lại trạng thái chưa sẵn sàng.

### Predicate và chỉ số

Hàm predicate có thể nhận `(value, index)`, trong đó `index` là vị trí emission đầu vào tính từ 0 **trong subscription đó**. Ví dụ dưới đây tương đương về kết quả với `skip(2)` trên một chuỗi thông thường:

~~~typescript
import { of, skipWhile } from 'rxjs';

of('a', 'b', 'c', 'd')
  .pipe(skipWhile((_value, index) => index < 2))
  .subscribe(value => console.log(value));
// c
// d
~~~

Tuy nhiên, với yêu cầu đếm số emission, `skip(2)` thể hiện ý định rõ hơn. Đặc biệt, **sau khi predicate trả sai lần đầu, skipWhile không kiểm tra lại predicate** cho các emission tiếp theo. Vì vậy không đặt side effect hoặc logic đếm bắt buộc cho toàn bộ vòng đời trong predicate.

## 4. filter(predicate): kiểm tra từng giá trị

`filter` luôn đánh giá điều kiện cho **mỗi emission đầu vào**. Giá trị thỏa điều kiện được giữ lại, không thỏa bị loại. Khi một giá trị sau đó lại thỏa, nó vẫn được phát.

~~~typescript
import { filter, of } from 'rxjs';

of('loading', 'success', 'loading', 'error', 'success')
  .pipe(filter(status => status === 'success'))
  .subscribe(value => console.log(value));
// success
// success
~~~

Với dữ liệu object:

~~~typescript
import { filter, from } from 'rxjs';

interface Course {
  id: number;
  title: string;
  published: boolean;
}

const courses: Course[] = [
  { id: 1, title: 'Signals', published: true },
  { id: 2, title: 'RxJS', published: false },
  { id: 3, title: 'NgRx', published: true }
];

from(courses)
  .pipe(filter(course => course.published))
  .subscribe(course => console.log(course.title));
// Signals
// NgRx
~~~

**`filter` với `from(courses)` lọc từng object được phát.** Nếu nguồn là `Observable<Course[]>` chỉ phát **một mảng**, `filter(array => ...)` giữ/bỏ **nguyên emission mảng**. Muốn nhận danh sách khóa học đã lọc mà vẫn phát một mảng, thường dùng `map(items => items.filter(course => course.published))`.

### Dùng type guard để giữ kiểu TypeScript chính xác

Khi nguồn có thể phát `null`, cần loại bỏ `null` theo điều kiện cụ thể thay vì dựa vào truthiness:

~~~typescript
import { filter, of } from 'rxjs';

of<number | null>(null, 0, 12)
  .pipe(filter((value): value is number => value !== null))
  .subscribe(value => console.log(value.toFixed(0)));
// 0
// 12
~~~

`filter(Boolean)` có thể loại cả `0`, chuỗi rỗng và `false` dù đó là giá trị hợp lệ. Một type predicate tường minh giúp giữ dữ liệu đúng và cho TypeScript biết nhánh sau không còn `null`.

## 5. Thứ tự kết hợp toán tử làm thay đổi kết quả

Các toán tử trong `pipe` chạy theo thứ tự từ trái sang phải. `skip(n)` đếm những emission **đã đi qua các toán tử trước nó**, còn `filter` chỉ kiểm tra những emission nhận được từ upstream.

~~~typescript
import { filter, of, skip } from 'rxjs';

const source$ = of(1, 2, 3, 4, 5, 6);

source$.pipe(
  filter(value => value % 2 === 0),
  skip(2)
).subscribe(value => console.log('A', value));
// A 6

source$.pipe(
  skip(2),
  filter(value => value % 2 === 0)
).subscribe(value => console.log('B', value));
// B 4
// B 6
~~~

Sơ đồ:

~~~mermaid
flowchart TD
    S["Nguồn: 1,2,3,4,5,6"]
    S --> FA["filter chẵn: 2,4,6"]
    FA --> SA["skip(2): 6"]
    S --> SB["skip(2): 3,4,5,6"]
    SB --> FB["filter chẵn: 4,6"]
~~~

Hai cách viết có ý nghĩa nghiệp vụ khác nhau:

- **`filter` rồi `skip`:** bỏ hai kết quả đầu **đã đủ điều kiện**.
- **`skip` rồi `filter`:** bỏ hai sự kiện đầu **bất kể hợp lệ hay không**, sau đó lọc.

Với `skipWhile` cũng cần xác định predicate nhận đầu vào **trước hay sau** khi biến đổi bằng `map`. Chẳng hạn, nếu giá trị gốc chứa khoảng trắng, `skipWhile(text => text === '')` không coi `'   '` là rỗng; muốn phân loại theo từ khóa chuẩn hóa, hãy đặt `map(text => text.trim())` trước predicate.

### Chỉ số `index` thuộc phạm vi từng toán tử

~~~typescript
import { filter, of, skip } from 'rxjs';

of('a', 'b', 'c', 'd', 'e')
  .pipe(
    skip(1),
    filter((_value, index) => index % 2 === 0)
  )
  .subscribe(value => console.log(value));
// b (index 0 sau skip)
// d (index 2 sau skip)
~~~

`index` ở `filter` bắt đầu từ 0 tại emission **b** vì **a** đã bị `skip(1)` loại trước đó. Nếu phải lưu chỉ số gốc trong một danh sách, nên gắn chỉ số vào dữ liệu trước bước lọc thay vì phụ thuộc vào vị trí sau các toán tử.

## 6. Cold, hot và phạm vi mỗi subscription

Một `skip(1)` đặt trên Observable cold thường đếm từ đầu **riêng cho từng subscriber**:

~~~typescript
import { of, skip, tap } from 'rxjs';

const source$ = of('first', 'second', 'third').pipe(
  tap(value => console.log('upstream', value)),
  skip(1)
);

source$.subscribe(value => console.log('A', value));
source$.subscribe(value => console.log('B', value));
~~~

Kết quả:

~~~text
upstream first
upstream second
A second
upstream third
A third
upstream first
upstream second
B second
upstream third
B third
~~~

Một đối tượng Observable cold có thể kích hoạt lại producer khi được đăng ký nhiều lần. Do đó, `skip` ở đây không có một bộ đếm toàn cục.

Với `Subject` hot, subscriber mới cũng có bộ đếm riêng, nhưng nó chỉ thấy các emission **từ sau khi subscribe**:

~~~typescript
import { Subject, skip } from 'rxjs';

const bus$ = new Subject<number>();

bus$.pipe(skip(1)).subscribe(value => console.log('A', value));
bus$.next(10); // A bỏ
bus$.next(20); // A nhận

bus$.pipe(skip(1)).subscribe(value => console.log('B', value));
bus$.next(30); // A nhận, B bỏ
bus$.next(40); // Cả A và B nhận
~~~

Kết quả:

~~~text
A 20
A 30
A 40
B 40
~~~

Đừng hiểu `skip(1)` là bỏ **emission đầu tiên trong suốt cuộc đời Subject**: ở ví dụ trên B mới bắt đầu đếm sau khi đăng ký. Khi nguồn được chia sẻ bởi `share` hoặc `shareReplay`, vị trí toán tử **trước hay sau điểm chia sẻ** cũng có thể quyết định việc bỏ qua chung ở upstream hay riêng cho mỗi downstream subscriber. Hãy đặt toán tử theo đúng nơi cần áp dụng chính sách.

## 7. Bẫy thường gặp với BehaviorSubject và FormControl

### 7.1. `skip(1)` có thể làm mất trạng thái hiện tại hợp lệ

`BehaviorSubject` phát **giá trị hiện tại** ngay khi có subscriber mới. Giá trị đầu tiên đối với một người đăng ký muộn có thể là dữ liệu đã được cập nhật:

~~~typescript
import { BehaviorSubject, skip } from 'rxjs';

const status$ = new BehaviorSubject<'idle' | 'ready'>('idle');
status$.next('ready');

status$.pipe(skip(1)).subscribe(value => console.log(value));
// Không in gì: 'ready' hiện tại đã bị bỏ qua.
~~~

Nếu mục tiêu chỉ là bỏ trạng thái `idle`, hãy lọc **theo ý nghĩa**, ví dụ `filter(status => status !== 'idle')`, nhưng cần hỏi: khi ứng dụng quay lại `idle`, UI có cần biết không? Nếu có, lọc `idle` sẽ làm mất chuyển đổi đó. Đối với giao diện, phương án đáng tin cậy thường là **giữ toàn bộ state có kiểu rõ ràng** rồi render từng nhánh.

### 7.2. `FormControl.valueChanges` không tự phát giá trị ban đầu

Trong Angular Reactive Forms, một subscriber vào `control.valueChanges` thường chỉ nhận **những thay đổi về sau**, không tự phát giá trị đang có khi subscribe. Vì vậy `skip(1)` trên `valueChanges` có thể vô tình bỏ **chính lần sửa đầu tiên của người dùng**.

~~~typescript
import { FormControl } from '@angular/forms';
import { skip, startWith } from 'rxjs';

const control = new FormControl('angular', { nonNullable: true });

control.valueChanges
  .pipe(skip(1))
  .subscribe(value => console.log('A', value));
// A không nhận giá trị ban đầu 'angular'.
// A cũng bỏ qua lần thay đổi đầu tiên sau khi subscribe.

control.valueChanges
  .pipe(startWith(control.value))
  .subscribe(value => console.log('B', value));
// B nhận ngay 'angular' và tiếp tục nhận các thay đổi.
~~~

`startWith(control.value)` chủ động thêm một emission ban đầu **khi pipeline được đăng ký**, phù hợp khi màn hình phải xử lý giá trị đã có. Nếu cần lấy giá trị tại đúng thời điểm từng subscriber mới tham gia, kể cả sau khi control đã thay đổi, có thể dùng `defer(() => control.valueChanges.pipe(startWith(control.value)))` để đọc `control.value` tại lúc subscribe.

## 8. Lọc đầu vào Angular mà vẫn hủy được yêu cầu cũ

Trong màn hình tìm kiếm khóa học, chỉ những từ khóa có ít nhất hai ký tự mới cần gửi HTTP. Một cám dỗ là đặt `filter(query => query.length >= 2)` **trước `switchMap` gọi HTTP**:

~~~typescript
// Ví dụ lỗi về mặt hành vi:
const results$ = query$.pipe(
  filter(query => query.length >= 2),
  switchMap(query => api.search(query))
);
~~~

Giả sử request cho `'angular'` đang chạy và người dùng xóa từ khóa thành `''`. `filter` chặn emission rỗng, nên **`switchMap` không được báo về thay đổi này** để unsubscribe HTTP cũ. Kết quả của `'angular'` có thể về và hiển thị dù ô tìm kiếm đã trống.

Giải pháp là để **mọi thay đổi có ý nghĩa** đến `switchMap`; sau đó quyết định nhánh nào cần gửi HTTP. Nhánh không hợp lệ vẫn phát một trạng thái `idle` hoặc `hint`, bảo đảm nhánh đang chạy trước đó được thay thế.

### Ví dụ Angular Reactive Forms hoàn chỉnh

Đoạn mã dưới đây dùng `FormControl` làm nguồn sự kiện, `startWith` lấy trạng thái nhập ban đầu, `map` chuẩn hóa, `distinctUntilChanged` tránh lặp từ khóa tương đương và `switchMap` quản lý cả việc chờ lẫn HTTP:

~~~typescript
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, concat, distinctUntilChanged, map, of,
  shareReplay, startWith, switchMap, timer
} from 'rxjs';

interface Course {
  id: number;
  title: string;
}

type SearchState =
  | { kind: 'idle'; message: string }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Course[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule, AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="keyword">Tìm khóa học</label>
    <input id="keyword" type="search" [formControl]="keyword" />

    @if (state$ | async; as state) {
      @switch (state.kind) {
        @case ('idle') {
          <p>{{ state.message }}</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ state.query }}"...</p>
        }
        @case ('error') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('success') {
          <ul>
            @for (course of state.items; track course.id) {
              <li>{{ course.title }}</li>
            } @empty {
              <li>Không có khóa học phù hợp.</li>
            }
          </ul>
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);
  readonly keyword = new FormControl('', { nonNullable: true });

  readonly state$ = this.keyword.valueChanges.pipe(
    startWith(this.keyword.value),
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>({
          kind: 'idle',
          message: 'Nhập ít nhất hai ký tự để tìm kiếm.'
        });
      }

      return concat(
        of<SearchState>({ kind: 'loading', query }),
        timer(300).pipe(
          switchMap(() => this.http.get<Course[]>(
            '/api/courses',
            { params: { q: query } }
          )),
          map((items): SearchState => ({
            kind: 'success', query, items
          })),
          catchError(() => of<SearchState>({
            kind: 'error',
            query,
            message: 'Không thể tải kết quả, hãy thử lại.'
          }))
        )
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
~~~

Ứng dụng cần đăng ký `provideHttpClient()` trong cấu hình Angular; `/api/courses` chỉ là endpoint minh họa.

### Đọc đúng thứ tự sự kiện

~~~mermaid
flowchart TD
    I["Input thay đổi"] --> VC["valueChanges"]
    INIT["Giá trị control khi subscribe"] --> ST["startWith"]
    VC --> ST
    ST --> M["trim + distinctUntilChanged"]
    M --> SW["switchMap: hủy nhánh cũ"]
    SW --> G{"Dài ít nhất 2 ký tự?"}
    G -->|Không| ID["idle / hướng dẫn"]
    G -->|Có| L["loading"]
    L --> T["timer 300 ms"]
    T --> H["HTTP GET"]
    H -->|Thành công| SU["success(items)"]
    H -->|Lỗi được bắt| ER["error(message)"]
    ID --> SH["shareReplay"]
    SU --> SH
    ER --> SH
    L --> SH
    SH --> UI["async pipe → Template → UI"]
~~~

1. Nếu khởi tạo từ khóa rỗng, `startWith` tạo emission ban đầu; nhánh `switchMap` phát `idle`, không gửi HTTP.
2. Khi nhập `'an'`, luồng phát `loading`; sau khoảng 300 ms mới gửi HTTP nếu chưa có từ khóa mới.
3. Khi nhập `'ang'` trong thời gian chờ hoặc khi HTTP của `'an'` còn chạy, `switchMap` ngoài cùng ngừng đăng ký nhánh `'an'` rồi bắt đầu nhánh mới.
4. Khi xóa toàn bộ nội dung, `switchMap` vẫn nhận `''`, **hủy nhánh tìm kiếm đang hoạt động** rồi phát `idle`.
5. Khi HTTP báo lỗi, `catchError` nằm bên trong nhánh bất đồng bộ, chuyển lỗi thành `SearchState` và giữ luồng `valueChanges` sống.

Vì `shareReplay({ bufferSize: 1, refCount: true })` dùng chung pipeline khi có nhiều subscriber, các nơi đọc cùng thuộc tính `state$` không phải tự khởi chạy lại HTTP đồng thời. Khi tất cả subscriber rời đi, upstream có thể bị hủy. `async` pipe cũng tự quản lý subscription theo vòng đời view.

**Giới hạn cần ghi nhớ:** `distinctUntilChanged()` chặn việc phát lại **cùng từ khóa đã chuẩn hóa** ngay sau lỗi. Nếu có nút “Thử lại” cho chính từ khóa đó, cần bổ sung một luồng sự kiện retry hoặc request ID; chỉ gọi lại với cùng text không đủ. Việc unsubscribe HTTP ở client không bảo đảm server chưa xử lý request.

### Khi nào vẫn nên dùng `filter` cho đầu vào?

Nếu luồng **chỉ quan tâm đến các event hợp lệ**, không có tác vụ cũ phải hủy và không cần báo cho UI về giá trị không hợp lệ, `filter` là lựa chọn đơn giản. Ví dụ lọc ID hợp lệ trước khi dispatch action:

~~~typescript
import { filter, Subject } from 'rxjs';

const selectedIds$ = new Subject<number | null>();

selectedIds$
  .pipe(filter((id): id is number => id !== null && id > 0))
  .subscribe(id => console.log('Chọn khóa', id));

selectedIds$.next(null); // Bỏ qua.
selectedIds$.next(-1);   // Bỏ qua.
selectedIds$.next(101);  // Chọn khóa 101.
~~~

Nếu một giá trị không hợp lệ lại có ý nghĩa **dừng/hủy tác vụ đang chạy**, giữ nó đi tới điểm điều phối trước khi rẽ nhánh.

## 9. Lỗi, hoàn tất và vòng đời không biến mất vì filter

Các toán tử bỏ qua trong bài này xử lý **`next`**; chúng không chuyển `error` thành dữ liệu và không biến Observable vô hạn thành một luồng tự kết thúc.

~~~typescript
import { concat, filter, of, throwError } from 'rxjs';

concat(
  of(1, 2, 3),
  throwError(() => new Error('Nguồn lỗi'))
).pipe(
  filter(value => value > 10)
).subscribe({
  next: value => console.log('next', value),
  error: error => console.log('error', error.message),
  complete: () => console.log('complete')
});
// error Nguồn lỗi
~~~

Không có giá trị nào thỏa `value > 10`, nhưng **lỗi vẫn truyền xuống**. Nếu nghiệp vụ cần phục hồi, xử lý bằng `catchError` ở vị trí phù hợp. Nếu subscription sống lâu, dùng `async` pipe, `toSignal`, `takeUntilDestroyed` hoặc cơ chế dọn tài nguyên tương ứng. `skip`, `skipWhile` và `filter` không thay thế quản lý vòng đời.

### `skipWhile` không phải `takeWhile`

Đôi khi hai tên gây nhầm:

- `skipWhile(x => condition)`: **bỏ giai đoạn đầu** còn thỏa điều kiện, rồi phát mọi giá trị về sau.
- `takeWhile(x => condition)`: **phát giai đoạn đầu** còn thỏa điều kiện; khi điều kiện sai lần đầu, luồng được hoàn tất và không phát thêm.

Ví dụ `of(1, 2, 3, 1)`: `skipWhile(x => x < 3)` phát `3, 1`; `takeWhile(x => x < 3)` chỉ phát `1, 2` rồi complete.

## 10. Kiểm thử giá trị bị bỏ qua

### 10.1. Kiểm thử đồng bộ, không cần timer

~~~typescript
import { filter, of, skip, skipWhile, toArray } from 'rxjs';
import { firstValueFrom } from 'rxjs';

describe('skip / skipWhile / filter', () => {
  const sourceValues = [0, 1, 0, 2, 0, 3];

  it('skip bỏ đúng số lượng emission đầu', async () => {
    const result = await firstValueFrom(
      of(...sourceValues).pipe(skip(2), toArray())
    );
    expect(result).toEqual([0, 2, 0, 3]);
  });

  it('skipWhile mở cổng vĩnh viễn sau lần predicate sai', async () => {
    const result = await firstValueFrom(
      of(...sourceValues).pipe(
        skipWhile(value => value < 2),
        toArray()
      )
    );
    expect(result).toEqual([2, 0, 3]);
  });

  it('filter kiểm tra mọi emission', async () => {
    const result = await firstValueFrom(
      of(...sourceValues).pipe(
        filter(value => value >= 2),
        toArray()
      )
    );
    expect(result).toEqual([2, 3]);
  });
});
~~~

`toArray()` gom các `next` thành một mảng **khi nguồn hoàn tất**; do đó ví dụ phù hợp với `of`, nhưng không dùng trực tiếp trên stream vô hạn nếu cần kết quả ngay. Kiểm thử này xác minh **kết quả của điều kiện**, không dựa vào việc in console.

### 10.2. Marble test với thời gian ảo

Khi cần kiểm tra cả **thời điểm** giá trị được phát, dùng `TestScheduler`:

~~~typescript
import { filter, skipWhile } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('marble filtering', () => {
  it('phân biệt mở cổng một lần và lọc liên tục', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('a-b-c-d-e|', {
        a: 0, b: 1, c: 0, d: 2, e: 0
      });

      expectObservable(
        source$.pipe(skipWhile(value => value < 2))
      ).toBe('------d-e|', { d: 2, e: 0 });

      expectObservable(
        source$.pipe(filter(value => value >= 2))
      ).toBe('------d--|', { d: 2 });
    });
  });
});
~~~

Trong chuỗi `a-b-c-d-e|`, giá trị `d=2` xuất hiện lần đầu ở frame 6 khiến `skipWhile` mở cổng. Vì vậy `e=0` sau đó vẫn được phát ở frame 8. Ngược lại, `filter` loại `e`, nhưng cả hai luồng đều complete ở cùng frame 9.

### 10.3. Kịch bản kiểm thử ứng dụng Angular

| Kịch bản | Thao tác | Điều cần khẳng định |
| --- | --- | --- |
| Khởi tạo form | Control có giá trị rỗng | Phát `idle`, không gửi HTTP |
| Từ khóa không đủ dài | Nhập một ký tự | Vẫn `idle`, không gửi HTTP |
| Từ khóa đủ dài | Nhập `an` | Phát `loading`; đợi 300 ms rồi mới có request |
| Từ khóa đổi khi đang chờ | Nhập `an` rồi nhanh chóng nhập `ang` | Không gửi request `an` nếu timer của nó đã bị hủy |
| Xóa từ khóa khi HTTP đang chạy | Đang tìm `angular`, nhập rỗng | Request cũ bị unsubscribe; UI về `idle` |
| Lỗi rồi tìm từ khóa khác | HTTP lỗi, sau đó nhập `rxjs` | Luồng vẫn sống và gửi request mới |
| Dữ liệu rỗng hợp lệ | API trả `[]` | `success`, hiển thị “Không có khóa học” |
| Hai subscriber cùng đọc state$ | Cùng subscribe khi request chạy | Dùng chung pipeline qua `shareReplay` |

Đối với HTTP có thể dùng `HttpTestingController` để kiểm tra các request bị hủy; với timer trong pipeline có thể dùng `fakeAsync/tick` hoặc lịch ảo phù hợp. Đây là các kiểm thử hành vi thiết thực vì chúng phát hiện lỗi **lọc mất sự kiện hủy** mà một test chỉ kiểm tra điều kiện `filter` khó phát hiện.

## 11. Những nhầm lẫn thường gặp

| Cách hiểu dễ sai | Cách hiểu chính xác |
| --- | --- |
| “`skip(2)` bỏ hai giây đầu” | Bỏ hai **emission next** đầu, bất kể thời gian giữa chúng |
| “`skipWhile` bỏ mọi giá trị thỏa predicate” | Chỉ bỏ **một đoạn đầu liên tiếp**, rồi không lọc lại |
| “`filter` đợi tới lần đầu thỏa điều kiện rồi cho mọi thứ qua” | `filter` kiểm tra **từng emission** suốt vòng đời |
| “Bị bỏ qua nghĩa là producer không chạy” | Producer và side effect upstream có thể vẫn chạy |
| “`skip(1)` an toàn để bỏ seed của mọi nguồn” | Subscriber muộn có thể mất snapshot hiện tại, còn `valueChanges` có thể mất lần chỉnh sửa đầu |
| “Giữ riêng sự kiện hợp lệ trước `switchMap` luôn ổn” | Giá trị bị lọc có thể là tín hiệu phải **hủy HTTP cũ** |
| “`filter(Boolean)` chỉ bỏ null” | Còn bỏ `0`, `false` và `''` |
| “`skipWhile` xử lý lỗi” | `error` vẫn truyền xuống nếu không được catch |
| “Cùng một Observable dùng chung bộ đếm skip” | Bộ đếm thuộc từng subscription, trừ khi chính sách bỏ được đặt ở upstream chia sẻ |

## 12. Bài tập tự thực hành

**Tình huống:** trang giám sát đồng bộ khóa học nhận các trạng thái lần lượt:

~~~text
connecting → connecting → ready → disconnected → ready → disconnected
~~~

Màn hình gồm hai vùng: (A) một bảng sự kiện cần quan sát **tất cả trạng thái kể từ lần đầu sẵn sàng**; (B) nhãn đếm số lần chuyển sang `ready`, bất kể trước hay sau khi có kết nối. Ngoài ra, một ô tìm kiếm sẽ gửi HTTP khi từ khóa dài từ hai ký tự.

**Yêu cầu:**

1. Chọn `skip`, `skipWhile` hoặc `filter` cho từng vùng A/B; giải thích vì sao.
2. Liệt kê đầu ra chính xác của A và B cho sáu trạng thái trên.
3. So sánh kết quả của `filter(status => status === 'ready').pipe(skip(1))` với `skip(1).pipe(filter(status => status === 'ready'))`.
4. Vẽ nhánh xử lý khi người dùng xóa từ khóa giữa lúc request cũ đang chạy. Chỉ rõ vị trí của `switchMap` và điều kiện hợp lệ.
5. Viết ít nhất bốn kiểm thử cho việc bỏ qua, lọc trạng thái và hủy request cũ.

### Gợi ý tự đối chiếu

Vùng A dùng `skipWhile(status => status !== 'ready')`, cho ra:

~~~text
ready → disconnected → ready → disconnected
~~~

Vùng B dùng `filter(status => status === 'ready')`, cho ra `ready → ready` (đếm bằng `scan` hoặc chuyển đổi tương ứng). Nếu **lọc ready trước rồi skip(1)**, kết quả còn một `ready`; nếu **skip(1) trước rồi lọc ready**, kết quả vẫn có hai `ready` vì giá trị bị bỏ đầu tiên là `connecting`.

Trong luồng tìm kiếm, mọi thay đổi từ khóa phải đi tới `switchMap` để thay nhánh và hủy request đang hoạt động. Bên **trong** nhánh, quyết định có phát `idle` hay thực hiện HTTP. Nếu nhu cầu chỉ là nhận sự kiện hợp lệ không liên quan đến tiến trình trước, có thể dùng `filter` trực tiếp.

## Tổng kết

`skip(n)` bỏ một số lượng emission ban đầu, `skipWhile(predicate)` bỏ một pha đầu rồi mở cổng vĩnh viễn, còn `filter(predicate)` kiểm tra điều kiện cho từng emission. Sự khác biệt về **số lượng, trạng thái cổng và việc đánh giá lại điều kiện** quyết định hành vi của pipeline. Trong Angular, cần xem cả **thời điểm subscriber đến, giá trị khởi tạo, thứ tự toán tử và tín hiệu hủy tác vụ bất đồng bộ** để việc lọc dữ liệu không khiến giao diện giữ kết quả cũ hoặc bỏ lỡ trạng thái quan trọng.
