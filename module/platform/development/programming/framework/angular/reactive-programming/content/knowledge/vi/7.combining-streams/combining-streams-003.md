# forkJoin cho nhóm công việc cần đợi hoàn tất

Một màn hình Angular đôi khi cần lấy dữ liệu từ **nhiều công việc độc lập** trước khi có đủ thông tin để hiển thị kết quả cuối. Ví dụ, trang chi tiết khóa học cần thông tin khóa học, danh sách bài học và tiến độ của người dùng. Ba yêu cầu HTTP có thể được thực hiện đồng thời, nhưng trạng thái **success** chỉ hợp lệ khi cả ba yêu cầu thành công và đã hoàn tất.

Trong RxJS, **forkJoin** kết hợp nhiều Observable hữu hạn theo nguyên tắc **“chờ tất cả hoàn tất, lấy giá trị cuối cùng từ mỗi nguồn, rồi phát đúng một kết quả tổng hợp”**. Đây là một công cụ đặc biệt phù hợp cho nhóm công việc mà người dùng không cần các cập nhật trung gian.

Bài học thuộc chương **Kết hợp luồng** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung vào tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Trong phạm vi đó, **forkJoin** là công cụ cho ranh giới **hoàn tất của cả nhóm**; chính sách hủy yêu cầu, chuyển trạng thái và xử lý lỗi vẫn cần được thiết kế rõ ràng.

Sau bài này, bạn có thể:

- Mô tả chính xác khi nào **forkJoin** đăng ký nguồn, phát kết quả, hoàn tất hoặc báo lỗi.
- Sử dụng dạng mảng và dạng object để giữ kiểu TypeScript của kết quả tổng hợp.
- Phân biệt **forkJoin** với **combineLatest**, **zip**, **withLatestFrom** và **Promise.all**.
- Xử lý các trường hợp nguồn **rỗng**, **không hoàn tất**, **lỗi**, **bị hủy** hoặc nhóm đầu vào rỗng.
- Thiết kế luồng Angular gồm nhiều request HTTP, hủy nhóm cũ khi đổi khóa truy vấn và biểu diễn trạng thái bằng Signal.
- Kiểm thử rằng không có kết quả tổng hợp nào bị công bố khi chưa đủ dữ liệu hoặc khi một phần của nhóm thất bại.

## 1. Hợp đồng của forkJoin

Giả sử có ba Observable:

- **course$** cung cấp thông tin khóa học.
- **lessons$** cung cấp danh sách bài học.
- **progress$** cung cấp tiến độ hiện tại.

Cả ba Observable đều phát ít nhất một giá trị và **complete**. Khi bạn đăng ký **forkJoin({ course: course$, lessons: lessons$, progress: progress$ })**, nó:

1. Đăng ký vào các Observable đầu vào trong một lượt đăng ký tổng hợp; nếu chúng là request HTTP độc lập, các request có thể chạy song song.
2. Ghi nhớ **giá trị next mới nhất của từng nguồn**, kể cả khi một nguồn phát nhiều lần.
3. **Chưa phát kết quả** nếu vẫn còn bất kỳ nguồn nào chưa complete.
4. Khi **tất cả nguồn đều complete** và **mỗi nguồn đã từng phát ít nhất một next**, phát **một** object chứa các giá trị cuối.
5. Ngay sau giá trị tổng hợp, phát **complete**.

Nếu một nguồn phát nhiều lần, **forkJoin chỉ giữ giá trị cuối của nguồn đó**. Nếu một nguồn kết thúc bằng **error**, kết quả tổng hợp không được phát như thành công.

### Dòng thời gian mẫu

~~~text
Thời gian  ---------------------------------------------------->

course$:       ------ C1 --- C2 --|
lessons$:      ---- [L1] --------------------- [L1,L2] --|
progress$:     ---------- P1 -----|

forkJoin:      ------------------------------------------ {
                                                         course: C2,
                                                         lessons: [L1,L2],
                                                         progress: P1
                                                       } |
~~~

Ở đây **course$** và **lessons$** đều có giá trị trung gian, nhưng forkJoin chỉ dùng **C2**, **[L1,L2]** và **P1**. Nó đợi **lessons$** hoàn tất, nên không phát ở thời điểm course$ hoặc progress$ đã complete trước đó.

**Điểm cần nhớ:** điều kiện là **tất cả các nguồn hoàn tất**, không phải “tất cả các nguồn đã phát giá trị đầu tiên”.

## 2. Ví dụ RxJS tối thiểu

~~~typescript
import { forkJoin, map, of, timer } from 'rxjs';

const course$ = of('Angular', 'Angular nâng cao');

const lessons$ = timer(300).pipe(
  map(() => ['Signals', 'RxJS', 'NgRx']),
);

const progress$ = timer(100).pipe(
  map(() => 60),
);

console.log('Bắt đầu');

forkJoin({
  course: course$,
  lessons: lessons$,
  progress: progress$,
}).subscribe({
  next: (result) => console.log('Kết quả:', result),
  error: (error) => console.error('Lỗi:', error),
  complete: () => console.log('Tất cả đã hoàn tất'),
});

// "Bắt đầu" xuất hiện trước.
// Khoảng sau 300 ms, một kết quả:
// {
//   course: 'Angular nâng cao',
//   lessons: ['Signals', 'RxJS', 'NgRx'],
//   progress: 60
// }
// Sau đó: "Tất cả đã hoàn tất"
~~~

**of** phát hai giá trị và complete **đồng bộ** khi được subscribe. Mỗi **timer** phát một giá trị rồi complete bất đồng bộ. forkJoin đợi đến khi timer chậm hơn hoàn tất.

Không phải forkJoin tự chạy bất đồng bộ: nếu tất cả đầu vào là Observable đồng bộ như **of**, forkJoin cũng có thể phát và complete đồng bộ ngay trong lời gọi **subscribe**.

### Dạng mảng và dạng object

Bạn có thể đưa vào **mảng**:

~~~typescript
import { forkJoin, of } from 'rxjs';

forkJoin([
  of('Angular'),
  of(12),
  of(true),
]).subscribe(([title, lessonCount, published]) => {
  console.log(title, lessonCount, published);
});

// Angular 12 true
~~~

Với các phần tử xác định tĩnh, TypeScript có thể suy luận các kiểu tương ứng và kết quả theo thứ tự đầu vào. **Thứ tự kết quả trong mảng luôn theo thứ tự nguồn đã truyền vào**, không theo thứ tự nguồn hoàn tất.

Dạng **object** thường dễ bảo trì hơn khi kết hợp nhiều trường có ý nghĩa riêng:

~~~typescript
forkJoin({
  title: of('Angular'),
  lessonCount: of(12),
  published: of(true),
}).subscribe(({ title, lessonCount, published }) => {
  console.log(title, lessonCount, published);
});
~~~

Kết quả có đúng các khóa **title**, **lessonCount**, **published**, giúp tránh phải nhớ phần tử thứ mấy là gì. Với Angular và TypeScript, dạng object đặc biệt hữu ích khi nhiều API trả những kiểu dữ liệu khác nhau.

### Nhiều subscription có chia sẻ request không?

**Không tự động.** Nếu đầu vào là các Observable cold của **HttpClient**, hai lần subscribe riêng vào cùng một Observable forkJoin có thể tạo **hai nhóm request HTTP**. forkJoin nhóm nguồn **trong một subscription**; nó không tự làm cache cho mọi subscriber về sau.

~~~typescript
const combined$ = forkJoin({
  left: of(1),
  right: of(2),
});

combined$.subscribe(console.log);
combined$.subscribe(console.log);

// Hai lượt đăng ký vào các nguồn.
// Với of không có vấn đề mạng; với HttpClient có thể tạo hai lượt HTTP.
~~~

Nếu muốn một nhóm request được dùng chung giữa nhiều consumer, hãy thiết kế phạm vi chia sẻ và chính sách cache một cách tường minh, chẳng hạn dùng một state store hoặc một luồng có **shareReplay** với cấu hình vòng đời phù hợp.

## 3. Năm trường hợp biên quyết định kết quả

Hiểu kỹ các trường hợp biên quan trọng hơn việc thuộc cú pháp.

| Tình huống | forkJoin làm gì? | Rủi ro nếu hiểu sai |
| --- | --- | --- |
| Tất cả nguồn phát ít nhất một next rồi complete | Phát **một** tập giá trị cuối và complete | Có thể nhầm nó với luồng cập nhật liên tục |
| Một nguồn **error** | Phát **error**, hủy đăng ký khỏi những nguồn đang hoạt động; không phát kết quả tổng hợp | Dữ liệu đã trả từ nguồn khác không tự biến thành kết quả thành công |
| Một nguồn complete **không có next** | forkJoin **complete mà không phát next** và ngừng các subscription còn lại | UI có thể bị kẹt ở loading nếu chỉ xử lý next và error |
| Một nguồn không bao giờ complete | forkJoin không thể phát kết quả cuối (trừ khi nhóm đã kết thúc sớm vì error/rỗng) | Loader có thể tồn tại mãi |
| Nhóm không có nguồn, chẳng hạn **forkJoin([])** | Complete mà không phát next | Không nên kỳ vọng một mảng kết quả rỗng được phát |

### 3.1. Một nguồn lỗi

~~~typescript
import { forkJoin, of, throwError } from 'rxjs';

forkJoin({
  course: of('Angular'),
  progress: throwError(() => new Error('HTTP 500')),
}).subscribe({
  next: (data) => console.log('Thành công:', data),
  error: (error) => console.log('Thất bại:', error.message),
});

// Thất bại: HTTP 500
// Không có next thành công
~~~

Lỗi của một phần tử khiến cả nhóm thất bại theo hợp đồng **all-or-nothing**: phải có đủ kết quả hợp lệ mới công bố tập hợp. Việc hủy các subscription còn hoạt động có thể hủy request HTTP ở phía client, nhưng không bảo đảm đảo ngược công việc server đã thực hiện.

### 3.2. Một nguồn hoàn tất rỗng

~~~typescript
import { EMPTY, forkJoin, of } from 'rxjs';

forkJoin({
  course: of('Angular'),
  progress: EMPTY,
}).subscribe({
  next: (data) => console.log('Có dữ liệu:', data),
  complete: () => console.log('Đã complete nhưng không có next'),
});

// Đã complete nhưng không có next
~~~

Đây là hành vi dễ bị bỏ sót. **EMPTY** là Observable complete **mà không phát giá trị**, khác với **of(null)** hoặc **of([])**. Trong tình huống này, forkJoin không có đủ “giá trị cuối” cho mỗi nguồn nên **không thể tạo một kết quả tổng hợp**.

Nếu dữ liệu rỗng là một kết quả hợp lệ, hãy bảo đảm Observable phát **một giá trị biểu diễn rỗng**, ví dụ mảng **[]**, trước khi complete:

~~~typescript
forkJoin({
  course: of('Angular'),
  lessons: of([] as string[]),
}).subscribe(console.log);

// { course: 'Angular', lessons: [] }
~~~

Nếu một nguồn có thể complete rỗng theo thiết kế nhưng vẫn cần tham gia nhóm, có thể dùng **defaultIfEmpty** với một giá trị có ý nghĩa nghiệp vụ:

~~~typescript
import { defaultIfEmpty, EMPTY, forkJoin, of } from 'rxjs';

const optionalNote$ = EMPTY.pipe(defaultIfEmpty('Không có ghi chú'));

forkJoin({
  course: of('Angular'),
  note: optionalNote$,
}).subscribe(console.log);

// { course: 'Angular', note: 'Không có ghi chú' }
~~~

Không nên tùy tiện dùng **defaultIfEmpty** để che đi một lỗi mô hình hóa. Đặc biệt, một luồng bị hủy sớm mà bị biến thành **complete rỗng** không có nghĩa tác vụ đã thành công.

### 3.3. Một nguồn không hoàn tất

~~~typescript
import { forkJoin, interval, of } from 'rxjs';

forkJoin({
  course: of('Angular'),
  ticks: interval(1000),
}).subscribe(console.log);

// Không có kết quả: interval vẫn tiếp tục phát và không tự complete.
~~~

**FormControl.valueChanges**, router events, Subject lâu dài, WebSocket và nhiều nguồn sự kiện khác cũng thường không tự complete trong suốt thời gian màn hình hoạt động. Chúng không phù hợp để đưa trực tiếp vào forkJoin nếu không có điều kiện giới hạn.

Nếu chỉ cần **một giá trị phù hợp** từ một nguồn liên tục, hãy dùng **filter** và **take(1)** theo đúng thứ tự:

~~~typescript
import { filter, forkJoin, of, take } from 'rxjs';

const status$ = of('pending', 'ready', 'done');

forkJoin({
  course: of('Angular'),
  readyStatus: status$.pipe(
    filter((status) => status === 'ready'),
    take(1),
  ),
}).subscribe(console.log);

// { course: 'Angular', readyStatus: 'ready' }
~~~

**take(1)** làm cho luồng kết thúc sau một next được chọn; **filter** đảm bảo không lấy nhầm giá trị trung gian chưa đủ điều kiện. Với nguồn có thể không bao giờ đạt điều kiện, vẫn cần chính sách timeout hoặc hủy.

### 3.4. Nhóm nguồn rỗng

~~~typescript
import { forkJoin, of } from 'rxjs';

const ids: number[] = [];

const requests$ = ids.length > 0
  ? forkJoin(ids.map((id) => of(id * 10)))
  : of([] as number[]);

requests$.subscribe((items) => console.log(items)); // []
~~~

**forkJoin([])** không phát **[]**. Nếu ứng dụng yêu cầu “không có mục nào cũng là thành công với danh sách rỗng”, hãy xử lý trường hợp danh sách đầu vào rỗng như trên. Hãy phân biệt **nhóm không có công việc** với **một công việc trả dữ liệu rỗng**; chúng có thể cùng hiển thị [] nhưng ý nghĩa thực thi khác nhau.

### 3.5. Nguồn phát nhiều giá trị

~~~typescript
import { forkJoin, of } from 'rxjs';

forkJoin({
  progress: of(10, 50, 100),
  messages: of('khởi tạo', 'hoàn tất'),
}).subscribe(console.log);

// { progress: 100, messages: 'hoàn tất' }
~~~

forkJoin bỏ qua các giá trị trung gian vì chỉ cần giá trị cuối sau complete. Nếu màn hình cần cập nhật tiến độ 10% rồi 50% rồi 100%, hãy chọn cấu trúc khác để đưa tiến độ ra giao diện, chẳng hạn **combineLatest** hoặc một Signal riêng.

## 4. forkJoin, combineLatest, zip, withLatestFrom khác nhau ở đâu?

Chọn công cụ kết hợp luồng dựa trên **thời điểm muốn phát kết quả**, không chỉ vì đầu vào có nhiều Observable.

| Công cụ | Khi nào phát? | Điều kiện điển hình | Tình huống nên dùng |
| --- | --- | --- | --- |
| **forkJoin** | Một lần, sau khi **mọi nguồn complete** | Mỗi nguồn cần có ít nhất một next | Đợi nhiều HTTP cùng hoàn tất để tạo một snapshot đầy đủ |
| **combineLatest** | Sau khi mỗi nguồn có giá trị đầu tiên, rồi phát lại khi một nguồn thay đổi | Các nguồn có thể sống lâu và tiếp tục cập nhật | Bộ lọc, cấu hình và state tương tác cần tính lại liên tục |
| **zip** | Phát từng bộ theo **vị trí phát thứ n** của mỗi nguồn | Ghép các cặp giá trị cùng thứ tự | Đồng bộ từng cặp sự kiện hoặc phần tử |
| **withLatestFrom** | Phát khi **nguồn chính** phát và nguồn phụ đã có giá trị | Lấy thông tin phụ tại thời điểm sự kiện chính | Nút submit lấy form state mới nhất |
| **Promise.all** | Một Promise fulfilled khi mọi Promise fulfilled; reject nếu có Promise reject | Mỗi tác vụ là một Promise với một kết quả | Nhóm công việc Promise, thường với async/await |

Ví dụ:

~~~typescript
import { combineLatest, forkJoin, of } from 'rxjs';

const filters$ = of('all', 'active');
const sort$ = of('name', 'date');

combineLatest([filters$, sort$]).subscribe(console.log);
// Có thể có nhiều kết quả trung gian khi các nguồn phát đồng bộ,
// tùy thứ tự subscription và emission.

forkJoin([filters$, sort$]).subscribe(console.log);
// ['active', 'date'] rồi complete.
~~~

**combineLatest** có thể phát lại trước khi mọi nguồn complete, còn **forkJoin** chỉ phát khi tất cả complete. Với nguồn vô hạn, combineLatest vẫn hữu ích để cập nhật theo thời gian; forkJoin có thể đợi mãi.

Một quy tắc lựa chọn thực tế:

- **“Đợi đủ ba câu trả lời HTTP rồi mở trang”** → forkJoin.
- **“Bộ lọc hoặc sắp xếp thay đổi là cập nhật danh sách”** → combineLatest (thường kết hợp switchMap cho HTTP).
- **“Ghép phần tử thứ nhất với thứ nhất, thứ hai với thứ hai”** → zip.
- **“Khi người dùng bấm lưu, lấy form và quyền hiện tại”** → withLatestFrom.
- **“Một nhóm hàm async chỉ trả Promise, không cần RxJS”** → Promise.all cũng có thể hợp lý.

### So với Promise.all

Cả **Promise.all** và **forkJoin** đều có thể biểu diễn “đợi tất cả thành công”. Nhưng Promise thường chỉ có **một kết quả settled** cho mỗi phần tử; Observable có thể có **nhiều next và complete**. forkJoin lấy **next cuối trước complete** của từng Observable.

**Promise.all không có cancel() chuẩn cho cả nhóm.** Với RxJS, hủy subscription của forkJoin sẽ hủy đăng ký khỏi các Observable con đang hoạt động; với **HttpClient**, việc đó thường khiến các yêu cầu HTTP đang chạy bị abort ở phía client. Tuy vậy, hủy công việc thật sự tùy thuộc vào nguồn; **from(Promise)** không tự hủy Promise đã chạy.

## 5. Điều kiện đúng để dùng forkJoin

forkJoin phù hợp khi có đủ ba điều kiện:

1. **Mỗi công việc có điểm kết thúc rõ ràng**: HTTP nhận một response, đọc file hoàn tất, hoặc chuỗi xử lý hữu hạn.
2. **Kết quả tổng hợp chỉ hợp lệ khi đã đủ các thành phần**: không thể dùng riêng course mà thiếu lessons hoặc progress.
3. **Không cần các kết quả trung gian cho chính luồng tổng hợp**: giá trị cuối của mỗi nguồn là đủ.

Ví dụ về nhóm hoàn tất:

~~~mermaid
flowchart LR
    A["Yêu cầu tải trang khóa học"] --> B["GET thông tin"]
    A --> C["GET danh sách bài học"]
    A --> D["GET tiến độ"]
    B --> E{"Đã đủ ba kết quả và complete?"}
    C --> E
    D --> E
    E -->|Có| F["Phát một kết quả tổng hợp"]
    E -->|Một nguồn lỗi| G["Báo lỗi cho cả nhóm"]
~~~

Nếu cần hiện progress theo từng request trong khi vẫn đợi kết quả cuối, bạn có thể giữ một **kênh tiến độ** riêng (Signal/Observable), song song với **forkJoin** cho kết quả cuối. Nếu cần hiển thị từng phần dữ liệu ngay khi đến, giao diện nên mô hình hóa **partial** hoặc dùng cơ chế kết hợp khác.

**Không dùng forkJoin như một phương pháp tự động giới hạn đồng thời.** Khi truyền vào 100 HTTP Observable cold, forkJoin sẽ đăng ký toàn bộ; có thể tạo nhiều request cùng lúc. Nếu máy chủ hoặc API có giới hạn, hãy chia nhóm hoặc dùng **mergeMap** với giới hạn concurrency, rồi gom kết quả theo đúng thứ tự nếu nghiệp vụ cần.
## 6. Angular: ghép ba HTTP request thành một kết quả

Giả sử trang chi tiết khóa học cần ba endpoint độc lập:

- **GET /api/courses/:id** trả thông tin khóa học.
- **GET /api/courses/:id/lessons** trả danh sách bài học.
- **GET /api/courses/:id/progress** trả tiến độ của người học.

Các request này không phụ thuộc kết quả lẫn nhau vì đã biết **courseId**. Dùng forkJoin để thực thi chúng trong cùng một lượt tải và phát **một** kết quả khi cả ba đã thành công.

Trước hết, khai báo model và API service:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, forkJoin } from 'rxjs';

export type Course = {
  id: string;
  title: string;
};

export type Lesson = {
  id: string;
  title: string;
};

export type Progress = {
  completedLessons: number;
  totalLessons: number;
};

export type CourseOverview = {
  course: Course;
  lessons: Lesson[];
  progress: Progress;
};

@Injectable({ providedIn: 'root' })
export class CourseOverviewApi {
  private readonly http = inject(HttpClient);

  load(courseId: string): Observable<CourseOverview> {
    const id = encodeURIComponent(courseId);
    const baseUrl = '/api/courses/' + id;

    return forkJoin({
      course: this.http.get<Course>(baseUrl),
      lessons: this.http.get<Lesson[]>(baseUrl + '/lessons'),
      progress: this.http.get<Progress>(baseUrl + '/progress'),
    });
  }
}
~~~

Ở dạng nhận body HTTP thông thường, mỗi **HttpClient.get<T>()** tạo một Observable cold: request bắt đầu khi được subscribe, phát body khi thành công, rồi complete. forkJoin có thể chờ cả ba mà không cần tự duy trì ba biến **isLoading**.

Khi một HTTP request thất bại, **HttpClient** phát error; forkJoin báo lỗi cho cả nhóm. Nếu server trả danh sách bài học **[]** kèm phản hồi HTTP thành công, đó vẫn là **một giá trị** và cả nhóm vẫn có thể hoàn tất thành công.

### Biểu diễn loading, success và error bằng Signals

Component có thể đọc khóa truy vấn từ route, phát một trạng thái **loading** cho từng khóa, dùng forkJoin tải dữ liệu và chỉ phát **success** khi đầy đủ. **switchMap** ở vòng ngoài đảm bảo đổi route trong khi đang tải sẽ hủy đăng ký của **nhóm cũ**.

~~~typescript
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Observable,
  catchError,
  distinctUntilChanged,
  filter,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';
import {
  CourseOverview,
  CourseOverviewApi,
} from './course-overview-api';

type OverviewState =
  | { status: 'loading'; courseId?: string }
  | { status: 'success'; courseId: string; data: CourseOverview }
  | { status: 'error'; courseId: string; message: string };

@Component({
  standalone: true,
  selector: 'app-course-overview',
  templateUrl: './course-overview.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CourseOverviewComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(CourseOverviewApi);

  private readonly state$: Observable<OverviewState> =
    this.route.paramMap.pipe(
      map((params) => params.get('id')),
      filter((id): id is string => id !== null && id.length > 0),
      distinctUntilChanged(),

      switchMap((courseId) =>
        this.api.load(courseId).pipe(
          map((data): OverviewState => ({
            status: 'success',
            courseId,
            data,
          })),
          catchError(() =>
            of<OverviewState>({
              status: 'error',
              courseId,
              message: 'Không tải được đầy đủ dữ liệu khóa học.',
            }),
          ),
          startWith({
            status: 'loading',
            courseId,
          } as OverviewState),
        ),
      ),
    );

  readonly state = toSignal(this.state$, {
    initialValue: { status: 'loading' } as OverviewState,
  });
}
~~~

Component giả định route có tham số **id** hợp lệ; các route không có id cần xử lý riêng bằng trạng thái notFound hoặc lỗi điều hướng.

Template Angular:

~~~html
@let view = state();

@if (view.status === 'loading') {
  <p role="status">Đang tải thông tin khóa học...</p>
} @else if (view.status === 'error') {
  <p role="alert">{{ view.message }}</p>
} @else if (view.status === 'success') {
  <h1>{{ view.data.course.title }}</h1>

  <p>
    Đã hoàn tất {{ view.data.progress.completedLessons }}
    / {{ view.data.progress.totalLessons }} bài.
  </p>

  @if (view.data.lessons.length === 0) {
    <p>Khóa học chưa có bài học.</p>
  } @else {
    <ul>
      @for (lesson of view.data.lessons; track lesson.id) {
        <li>{{ lesson.title }}</li>
      }
    </ul>
  }
}
~~~

Trình tự trạng thái điển hình:

~~~text
Người dùng mở /courses/42
  -> loading(courseId=42)
  -> forkJoin bắt đầu ba HTTP request
  -> course trả về: vẫn loading
  -> progress trả về: vẫn loading
  -> lessons trả về: success với đủ course, progress, lessons

Người dùng chuyển sang /courses/43 khi nhóm 42 còn tải
  -> switchMap hủy subscription của forkJoin(42)
  -> loading(courseId=43)
  -> forkJoin(43) chạy
  -> chỉ dữ liệu của 43 được đưa vào success
~~~

**toSignal** đăng ký Observable trong injection context và dọn subscription theo vòng đời component. Khi component bị hủy, đăng ký chuỗi bị ngắt và các request HTTP còn hoạt động của nhóm bị hủy đăng ký. Không gọi **toSignal** mỗi lần một getter được truy cập, vì như vậy có thể tạo subscription mới lặp lại.

**catchError** nằm bên trong nhánh tải theo **courseId**: lỗi của một nhóm được ánh xạ sang trạng thái **error** cho nhóm đó, còn Observable route bên ngoài vẫn hoạt động để xử lý các lần điều hướng tiếp theo.

### Nếu một nhóm không thể hoàn tất?

Mẫu trên giả định API phát một body hoặc error cho mỗi request. Nếu interceptor hoặc tầng API trả **EMPTY**, forkJoin sẽ complete mà không next, khiến trạng thái loading có thể vẫn hiển thị. Cần đảm bảo từng endpoint có hợp đồng “một giá trị hoặc error”, hoặc xử lý **defaultIfEmpty** theo nghiệp vụ. Đây là lý do phải kiểm thử cả trường hợp đầu vào complete rỗng.

## 7. Xử lý lỗi: tất cả bắt buộc hay có dữ liệu tùy chọn?

Có hai chính sách khác nhau, không nên trộn lẫn.

### Chính sách A — Tất cả dữ liệu đều bắt buộc

Ví dụ, thanh toán cần đồng thời xác minh **thông tin đơn hàng**, **điều kiện thanh toán** và **quyền người dùng**. Nếu thiếu một phần, không thể coi nhóm đã thành công.

~~~typescript
import { catchError, forkJoin, map, of } from 'rxjs';

type LoadResult<T> =
  | { status: 'success'; data: T }
  | { status: 'error'; message: string };

const result$ = forkJoin({
  order: order$,
  permission: permission$,
  paymentRules: paymentRules$,
}).pipe(
  map((data): LoadResult<typeof data> => ({
    status: 'success',
    data,
  })),
  catchError(() =>
    of<LoadResult<{
      order: Order;
      permission: Permission;
      paymentRules: PaymentRules;
    }>>({
      status: 'error',
      message: 'Không đủ thông tin để tiếp tục.',
    }),
  ),
);
~~~

Đây là đoạn minh họa: **order$**, **permission$**, **paymentRules$** và các kiểu **Order**, **Permission**, **PaymentRules** phải được định nghĩa trong ứng dụng. **catchError ở ngoài forkJoin** chuyển lỗi của bất kỳ nguồn nào thành **một trạng thái lỗi của toàn nhóm**. Kết quả của các phần đã thành công trước lỗi không tự được phát ra qua forkJoin.

### Chính sách B — Có phần dữ liệu không bắt buộc

Giả sử thông tin khóa học là bắt buộc, còn danh sách đề xuất chỉ là phần bổ sung. Khi API đề xuất lỗi, có thể hiển thị trang với danh sách đề xuất rỗng **nếu nghiệp vụ chấp nhận điều đó**.

~~~typescript
import { catchError, forkJoin, of } from 'rxjs';

const overview$ = forkJoin({
  course: http.get<Course>('/api/courses/42'),
  recommendations: http
    .get<Course[]>('/api/courses/42/recommendations')
    .pipe(
      catchError(() => of([] as Course[])),
    ),
});
~~~

Đoạn minh họa giả định **http** là một HttpClient hợp lệ và **Course** đã được khai báo. Lỗi của nguồn **recommendations** được chuyển thành **một giá trị [] rồi complete**, nên forkJoin vẫn có đủ giá trị nếu nguồn course thành công.

Lưu ý: cách viết này cố ý đánh đồng “không có đề xuất” với “không tải được đề xuất”. Nếu UI cần phân biệt, hãy trả một kiểu kết quả rõ ràng:

~~~typescript
type OptionalResult<T> =
  | { status: 'success'; value: T }
  | { status: 'error'; message: string };
~~~

Sau đó từng nhánh optional có thể phát **OptionalResult<T>**, trong khi dữ liệu bắt buộc vẫn để error lan ra. Đừng âm thầm thay toàn bộ lỗi bằng **[]** hoặc **null** nếu những giá trị đó khiến người dùng hiểu nhầm.

### Vị trí catchError làm thay đổi hợp đồng

- **catchError bên ngoài forkJoin**: bất kỳ nguồn nào lỗi thì cả nhóm lỗi; có thể chuyển thành state tổng hợp **error**.
- **catchError bên trong một nguồn**: lỗi được chuyển thành giá trị dự phòng ở nguồn đó; các nguồn còn lại tiếp tục và forkJoin có thể phát kết quả.
- Nếu một nhánh **catchError(() => EMPTY)**, nhánh đó complete **không next**, khiến forkJoin không phát kết quả tổng hợp. Đây không phải cơ chế fallback phù hợp khi giao diện phải nhận một object kết quả.

## 8. Công việc phụ thuộc nhau: switchMap trước, forkJoin sau

forkJoin đăng ký vào các nguồn thành viên cho cùng một nhóm. Nó không tự hiểu quan hệ “phải biết userId rồi mới lấy profile của user”. Với **phụ thuộc tuần tự**, hãy dùng một toán tử điều phối trước, rồi forkJoin cho các tác vụ độc lập sau đó.

Ví dụ trước tiên lấy người dùng hiện tại, sau đó gọi song song hai endpoint dựa vào **user.id**:

~~~typescript
import { forkJoin, map, switchMap } from 'rxjs';

type User = { id: string; name: string };
type Profile = { bio: string };
type Permission = { code: string };

const loadPage$ = http.get<User>('/api/me').pipe(
  switchMap((user) =>
    forkJoin({
      profile: http.get<Profile>(
        '/api/users/' + encodeURIComponent(user.id) + '/profile',
      ),
      permissions: http.get<Permission[]>(
        '/api/users/' + encodeURIComponent(user.id) + '/permissions',
      ),
    }).pipe(
      map(({ profile, permissions }) => ({
        user,
        profile,
        permissions,
      })),
    ),
  ),
);
~~~

Trong ví dụ này **http** là một HttpClient đã được cung cấp bởi Angular. Trước khi biết **user.id**, không thể tạo đúng URL profile và permissions. Khi user được tải xong, forkJoin mới giúp hai yêu cầu còn lại chạy song song.

**Không nhầm với dùng forkJoin để ép các bước thành tuần tự.** Nếu B phụ thuộc trực tiếp kết quả A, cần thể hiện phụ thuộc đó bằng **concatMap/switchMap** hoặc một luồng tương đương. forkJoin dành cho nhóm nguồn đã được xác định và có thể hoàn tất độc lập ở cùng giai đoạn.

## 9. Hủy request cũ và vòng đời component

Dù forkJoin chờ tất cả nguồn complete, nó **không tự quyết định** nhóm nào là “mới nhất” nếu ứng dụng khởi tạo nhiều nhóm theo thời gian.

Nếu người dùng nhập truy vấn A rồi chuyển sang B, mã gọi **subscribe** thủ công cho hai forkJoin độc lập có thể gặp tình huống B hoàn tất trước, sau đó A trả về và ghi đè dữ liệu B. Cách diễn đạt “chỉ nhóm mới nhất có quyền cập nhật state” là đặt forkJoin **bên trong switchMap của dòng sự kiện**.

~~~typescript
import { Subject, forkJoin, switchMap } from 'rxjs';

const queries$ = new Subject<string>();

const latestResult$ = queries$.pipe(
  switchMap((query) =>
    forkJoin({
      titles: searchTitles$(query),
      counts: searchCounts$(query),
    }),
  ),
);
~~~

Đây là đoạn minh họa: **searchTitles$** và **searchCounts$** phải là các hàm trả về Observable cho truy vấn đã cho. Khi B đến, **switchMap** hủy subscription của forkJoin(A), đồng thời khởi tạo forkJoin(B). Vì vậy, các next của nhóm A sau khi bị hủy sẽ không tiếp tục cập nhật subscriber ở phía ngoài.

### Ba loại kết thúc cần phân biệt

| Trường hợp | Hành vi đối với forkJoin | Trạng thái nghiệp vụ |
| --- | --- | --- |
| Tất cả nguồn complete và từng nguồn có next | Một next tổng hợp, sau đó complete | Có thể chuyển sang success |
| Một nguồn error | Error của cả nhóm và unsubscribe các nguồn còn hoạt động | Error |
| Subscriber unsubscribe trước khi xong | Ngừng theo dõi, teardown các nguồn con; không tự phát success | Canceled hoặc nhóm bị thay thế, tùy nghiệp vụ |

Không nên dùng **finalize** như tín hiệu “tải thành công”: toán tử này cũng chạy khi error hoặc unsubscribe. Nếu muốn tắt spinner khi tác vụ bị hủy, có thể dùng **finalize** để dọn tài nguyên; nhưng việc chuyển sang **success** phải gắn với một next tổng hợp hợp lệ.

**takeUntilDestroyed** có thể tự hủy subscription của component khi component bị destroy. Trong ví dụ Angular ở phần trước, **toSignal** đã quản lý vòng đời. Không cần duy trì thêm một subscription thủ công cùng nguồn nếu chỉ dùng để hiển thị state, vì điều đó có thể tạo một lượt HTTP thứ hai.

### Giới hạn của hủy HTTP

Hủy subscription của HttpClient thường làm client abort yêu cầu đang chạy. Nó **không bảo đảm** server chưa tiếp nhận hoặc chưa thực hiện công việc. Vì vậy, cơ chế hủy phù hợp để bỏ kết quả GET cũ, nhưng không được giả định rằng hủy một yêu cầu ghi sẽ hoàn tác thay đổi đã diễn ra trên server.

## 10. Điều tiết số lượng request

Khi danh sách đầu vào nhỏ, forkJoin với một mảng HTTP Observable là cách biểu đạt rõ ràng:

~~~typescript
import { forkJoin } from 'rxjs';

const ids = ['a', 'b', 'c'];

const products$ = forkJoin(
  ids.map((id) => http.get<Product>('/api/products/' + id)),
);
~~~

Ở đây **http** và **Product** được giả định có sẵn. Kết quả là **Product[]** theo thứ tự của **ids**, dù phản hồi HTTP hoàn tất theo thứ tự khác.

Với hàng trăm ID, đăng ký toàn bộ request cùng lúc có thể gây quá tải. Có thể giới hạn số lượng đang chạy bằng **mergeMap** với tham số concurrency rồi gom kết quả sau khi tất cả đã xong:

~~~typescript
import { from, map, mergeMap, toArray } from 'rxjs';

const ids = ['a', 'b', 'c', 'd', 'e'];

const limited$ = from(ids).pipe(
  mergeMap(
    (id, index) =>
      http.get<Product>('/api/products/' + id).pipe(
        map((product) => ({ index, product })),
      ),
    3, // Tối đa ba subscription HTTP đồng thời.
  ),
  toArray(),
  map((entries) =>
    entries
      .sort((a, b) => a.index - b.index)
      .map((entry) => entry.product),
  ),
);
~~~

**toArray** chỉ phát khi nguồn ngoài complete, nên ví dụ này cũng cho **một** kết quả cuối. Bởi các request có thể hoàn tất khác thứ tự, việc giữ **index** và sắp xếp giúp khôi phục thứ tự ban đầu. Đây là trường hợp nên điều tiết concurrency thay vì khởi chạy một forkJoin rất lớn.

## 11. Kiểm thử nhóm request và chuyển trạng thái

Không chỉ xác nhận rằng cuối cùng có object dữ liệu. Cần chứng minh rằng **không có next tổng hợp trước khi tất cả nguồn hoàn tất**, thứ tự dữ liệu không bị thay đổi, lỗi không bị chuyển thành success và nhóm cũ bị hủy khi khóa truy vấn mới đến.

| Ca kiểm thử | Dữ kiện | Kết quả mong đợi |
| --- | --- | --- |
| Ba nguồn thành công | A, B, C lần lượt trả dữ liệu rồi complete | Chỉ một next sau nguồn cuối cùng; sau đó complete |
| Nguồn phát nhiều next | A phát 1 rồi 2 trước complete | Kết quả lấy A=2 |
| Phản hồi đảo thứ tự | Request C trả trước A | Dạng mảng vẫn theo vị trí đầu vào; object giữ đúng khóa |
| Một nguồn error | B lỗi trong khi A, C còn chạy | Một error của nhóm; không phát object thành công |
| Một nguồn complete rỗng | B là EMPTY | Complete không phát next |
| Một nguồn không complete | B là NEVER | Nhóm chưa thể phát; phải có chính sách timeout/hủy |
| Nhóm đầu vào rỗng | forkJoin([]) | Complete không phát next |
| Giá trị rỗng hợp lệ | B phát [] rồi complete | Có kết quả, B=[] |
| Đổi khóa truy vấn | Nhóm A đang tải, rồi chuyển B | Nhóm A bị hủy đăng ký; chỉ kết quả B có quyền cập nhật |
| Hủy component | Component bị destroy giữa lúc tải | Subscription được dọn; không xuất hiện success giả |

### Kiểm thử HttpClient bằng HttpTestingController

Giả sử service **CourseOverviewApi** ở phần 6 đã được khai báo. Có thể kiểm tra việc chỉ phát khi cả ba request trả về bằng Angular HTTP testing:

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import { CourseOverview, CourseOverviewApi } from './course-overview-api';

describe('CourseOverviewApi', () => {
  let api: CourseOverviewApi;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CourseOverviewApi,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    api = TestBed.inject(CourseOverviewApi);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('chỉ phát khi cả ba HTTP request đã trả về', () => {
    const results: CourseOverview[] = [];
    let completed = false;

    api.load('42').subscribe({
      next: (value) => results.push(value),
      complete: () => { completed = true; },
    });

    const course = http.expectOne('/api/courses/42');
    const lessons = http.expectOne('/api/courses/42/lessons');
    const progress = http.expectOne('/api/courses/42/progress');

    progress.flush({
      completedLessons: 2,
      totalLessons: 3,
    });
    expect(results).toEqual([]);

    lessons.flush([{ id: 'a', title: 'Signals' }]);
    expect(results).toEqual([]);
    expect(completed).toBeFalse();

    course.flush({ id: '42', title: 'Angular' });

    expect(results.length).toBe(1);
    expect(results[0].course.title).toBe('Angular');
    expect(results[0].lessons.length).toBe(1);
    expect(results[0].progress.completedLessons).toBe(2);
    expect(completed).toBeTrue();
  });
});
~~~

Các request được **expectOne** trước khi flush. Thứ tự flush cố tình khác thứ tự truyền vào forkJoin, nhằm chứng minh **kết quả được ghép theo khóa** chứ không theo thời điểm phản hồi. Test lỗi cần flush một request với mã HTTP lỗi rồi kiểm tra nhóm phát **error** và không phát **next** thành công; test hủy cần kiểm tra request còn hoạt động đã bị hủy đăng ký.

### Kiểm thử thời điểm bằng marble

~~~typescript
import { forkJoin } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  const a$ = cold('-a---b|');
  const b$ = cold('--x|');

  const result$ = forkJoin({ a: a$, b: b$ });

  expectObservable(result$).toBe('------(z|)', {
    z: { a: 'b', b: 'x' },
  });
});
~~~

Observable A hoàn tất sau B; forkJoin chỉ phát ở thời điểm A complete, lấy **b** là giá trị cuối của A và **x** của B. Kiểm thử thời gian ảo giúp phát hiện lỗi phát sớm mà không phải dùng các request hoặc timer thật.

## 12. Bài tập tình huống

Một màn hình quản lý chương trình học cần ba dữ liệu độc lập của khóa học **courseId = 17**:

- **course$**: sau 80 ms phát **{ id: 17, title: 'Angular' }**, rồi complete.
- **lessons$**: sau 40 ms phát danh sách **[L1]**, sau 120 ms phát **[L1, L2]**, rồi complete.
- **progress$**: sau 60 ms phát **{ completed: 1 }**, rồi complete.

Một subscriber đăng ký vào **forkJoin({ course: course$, lessons: lessons$, progress: progress$ })** tại mốc 0 ms.

**Yêu cầu A:** Xác định mốc sớm nhất mà forkJoin có thể phát kết quả, số lần next, và giá trị lessons.

**Yêu cầu B:** Nếu progress$ complete ở 60 ms mà chưa từng phát next, điều gì xảy ra?

**Yêu cầu C:** Nếu progress$ bị lỗi HTTP tại 60 ms, có được công bố course và lessons dưới trạng thái success không?

**Yêu cầu D:** Nếu người dùng chuyển sang khóa học 18 tại 70 ms, thiết kế nào ngăn kết quả của khóa 17 ghi đè khóa 18?

### Tự đối chiếu

- **A:** forkJoin đợi nguồn chậm nhất là lessons$, nên chỉ có thể phát sau mốc 120 ms khi lessons$ complete. Nó phát **một** object, trong đó **lessons = [L1, L2]**, rồi complete.
- **B:** Nếu progress$ complete **không có next**, forkJoin complete **không phát kết quả tổng hợp**, dù những nguồn khác đã có hoặc sẽ có dữ liệu. Cần xử lý trường hợp empty hoặc đảm bảo nguồn phát giá trị rỗng hợp lệ.
- **C:** Không. Một nguồn error khiến nhóm lỗi; không được gán trạng thái success cho tập dữ liệu chưa đủ. Nếu nghiệp vụ cho phép thiếu progress, phải mô hình hóa rõ progress là dữ liệu optional và đưa ra fallback hợp lệ.
- **D:** Dùng **switchMap** ở luồng khóa truy vấn, bên trong mỗi nhánh mới dùng forkJoin. Khi courseId đổi, switchMap hủy nhóm cũ và chỉ chuyển kết quả của nhóm đang được quan tâm.

### Bài tập mở rộng: chọn toán tử

Chọn **forkJoin**, **combineLatest**, **zip** hoặc **withLatestFrom** cho bốn tình huống:

1. Ba API độc lập phải xong hết trước khi có thể tạo hóa đơn tổng hợp.
2. Mỗi lần bộ lọc hay danh sách dữ liệu thay đổi, cần tính lại tập hiển thị.
3. Ghép phần tử thứ n của luồng ID với phần tử thứ n của luồng metadata.
4. Khi người dùng bấm “Lưu”, lấy quyền truy cập hiện tại và dữ liệu form mới nhất.

**Tự đối chiếu:** (1) forkJoin; (2) combineLatest; (3) zip; (4) withLatestFrom khi sự kiện bấm là nguồn chính.

## 13. Checklist thiết kế nhóm công việc

Trước khi dùng **forkJoin** trong Angular, hãy kiểm tra:

1. **Mỗi Observable có complete không?** Nếu là luồng lâu dài, có điều kiện **take(1)**, lọc hoặc chính sách kết thúc phù hợp chưa?
2. **Mỗi Observable có ít nhất một next không?** Nếu một nguồn complete rỗng, UI sẽ xử lý thế nào?
3. **Nhóm đầu vào có thể rỗng không?** Nếu có, kết quả rỗng có phải được phát như một giá trị hợp lệ không?
4. **Tất cả dữ liệu đều bắt buộc không?** Nếu có nguồn optional, fallback đã phản ánh đúng nghiệp vụ chưa?
5. **Có cần kết quả trung gian không?** Nếu cần, có nên dùng combineLatest hoặc một kênh progress riêng không?
6. **Các nguồn độc lập hay phụ thuộc nhau?** Nếu phụ thuộc, đã tách giai đoạn bằng switchMap/concatMap phù hợp chưa?
7. **Nhiều người đăng ký có gây nhiều request không?** Có cần store hoặc cơ chế chia sẻ/caching có vòng đời rõ ràng không?
8. **Nhóm nào là mới nhất?** Khi route/filter đổi, đã dùng cơ chế hủy nhóm cũ và kiểm soát kết quả muộn chưa?
9. **Hủy subscription có được phân biệt với success không?** Có tránh dùng finalize để báo thành công không?
10. **Số request có vượt mức hệ thống chịu được không?** Có cần giới hạn concurrency không?
11. **Đã test** success, empty, error, never-complete, hủy, thay khóa và thứ tự phản hồi chưa?

**forkJoin** phù hợp với nhóm công việc **hữu hạn, độc lập và chỉ cần một kết quả khi tất cả hoàn tất**. Trong Angular, kết hợp forkJoin với **switchMap** cho truy vấn thay đổi, **Signals** cho trạng thái hiện thời và **NgRx** khi trạng thái cần chia sẻ ở quy mô lớn sẽ giúp luồng dữ liệu dễ hiểu, có thể hủy đúng chỗ và kiểm thử được điều kiện “chỉ thành công khi đủ dữ liệu”.



