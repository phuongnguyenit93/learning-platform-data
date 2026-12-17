# Đánh giá đánh đổi giữa độ trễ phản hồi và số lượng công việc

Một ô tìm kiếm trong Angular có thể nhận rất nhiều sự kiện chỉ trong vài giây. Gọi API ngay sau **mỗi ký tự** giúp yêu cầu được gửi sớm nhưng tạo ra nhiều request; đợi người dùng ngừng gõ giúp giảm số request nhưng kết quả cuối xuất hiện muộn hơn. Với biểu đồ kéo thả, xử lý mọi sự kiện con trỏ có thể khiến giao diện giật; giới hạn số lần vẽ giúp nhẹ hơn nhưng nếu giới hạn không đúng, người dùng cảm thấy thao tác thiếu nhạy.

Đây là bài toán **đánh đổi giữa độ trễ phản hồi và số lượng công việc**. Trong RxJS, các toán tử liên quan đến thời gian như **debounceTime**, **throttleTime**, **auditTime**, **sampleTime** giúp quyết định *sự kiện nào được xử lý và lúc nào*. **Scheduler** quyết định *khi nào tác vụ hoặc thông báo được lên lịch*. Hai quyết định này có liên quan nhưng không đồng nghĩa.

Bài thuộc chương **Thời gian và scheduler** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Nội dung ở đây tập trung vào việc **đo được** độ trễ, **đếm được** công việc, chọn chính sách thời gian và bảo đảm state UI không bị cập nhật bởi phản hồi cũ.

Sau bài này, bạn có thể:

- Phân biệt **độ trễ phản hồi của UI**, **độ trễ tới kết quả cuối**, **số sự kiện**, **số request** và **số công việc đồng thời**.
- Dự đoán những sự kiện nào được phát qua debounce, throttle, audit, sample, cùng hệ quả mất/giữ giá trị gần nhất.
- Phân biệt tác dụng của **asyncScheduler**, **asapScheduler**, **queueScheduler**, **animationFrameScheduler**, **observeOn** và **subscribeOn**.
- Thiết kế luồng Angular vừa phản hồi thao tác ngay vừa giảm request HTTP và hủy yêu cầu cũ.
- Đánh giá chính sách timing qua số liệu, thử nghiệm và **TestScheduler**, thay vì chọn ngưỡng mili giây theo cảm tính.

## 1. Định nghĩa đúng thứ cần tối ưu

Không thể kết luận “250 ms là tối ưu” nếu chưa biết tiêu chí thành công. Một luồng tương tác thường có ít nhất bốn chỉ số độc lập.

| Chỉ số | Cách hiểu | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Độ trễ phản hồi trực quan** (*feedback latency*) | Từ thao tác người dùng đến khi UI cho biết đã nhận thao tác | Ô nhập có cập nhật ngay? Trạng thái “đang tìm” có hiện kịp thời? |
| **Độ trễ tới dữ liệu hữu ích** (*result latency*) | Từ ý định gần nhất của người dùng đến khi kết quả đúng được hiển thị | Người dùng phải chờ bao lâu để thấy danh sách tương ứng với từ khóa cuối? |
| **Khối lượng công việc** (*work volume*) | Số lần gọi API, lọc dữ liệu, tính toán, render trong khoảng quan sát | Một lần tương tác tạo bao nhiêu request và bao nhiêu lượt xử lý? |
| **Mức đồng thời** (*concurrency*) | Số tác vụ còn đang chạy ở cùng thời điểm | Có bao nhiêu HTTP hoặc tác vụ CPU tranh tài nguyên? |

Những chỉ số này không thay thế nhau. Giảm số request có thể tăng độ trễ tới kết quả; giảm độ trễ bằng cách gọi nhiều request có thể đẩy tải lên server và khiến request cuối chậm hơn. Cũng không được đồng nhất “đã hủy subscription” với “server chắc chắn chưa xử lý request”.

Các mốc thời gian hữu ích:

~~~text
t0                  t1                  t2                   t3
│                   │                   │                    │
Người dùng nhập     UI báo loading      Request được gửi     Kết quả đúng hiển thị
│<-- T_feedback -->│
│<------ T_wait_to_send ----------->│
│<---------------- T_result_latency ------------------------>│
                                        │<--- HTTP + xử lý + render --->│
~~~

Trong ví dụ đơn giản với mạng và server ổn định:

- **T_result_latency ≈ T_wait_to_send + T_network_and_server + T_render**.
- Nếu thêm **debounceTime(d)** sau lần nhập cuối, **T_wait_to_send** thường tăng khoảng **d** khi người dùng dừng gõ và subscription còn sống.
- Nếu tải API ngay, thời gian chờ gửi có thể gần 0 nhưng công việc tạo ra nhiều hơn.
- **T_feedback** vẫn có thể gần 0 nếu ô nhập và nhãn loading được cập nhật ngay, **trước** thời gian trì hoãn gửi request.

Các công thức là mô hình ước lượng, không phải cam kết thời gian tuyệt đối: scheduler, main thread, tab chạy nền, tải mạng, thời gian máy chủ và cơ chế render đều có biến động.

### Đừng chỉ đếm số lần next

Một luồng có thể đã phát 50 sự kiện nhưng chỉ tạo 3 HTTP request; ngược lại, một kết quả Observable được nhiều nơi subscribe riêng có thể khiến cùng một request cold chạy nhiều lần.

Khi đo hiệu năng, nên phân biệt:

1. **Input events**: bao nhiêu sự kiện người dùng hoặc nguồn đã phát?
2. **Admitted jobs**: bao nhiêu sự kiện được toán tử cho đi tiếp?
3. **Started jobs**: bao nhiêu HTTP/CPU job thực sự bắt đầu?
4. **Completed, failed, canceled jobs**: bao nhiêu công việc kết thúc theo từng nguyên nhân?
5. **Displayed fresh results**: bao nhiêu kết quả thật sự hữu ích và thuộc ý định hiện hành?

Ví dụ, **switchMap** có thể hủy quan sát của request cũ nhưng server vẫn đã nhận và xử lý một phần request đó. Đếm số response được hiển thị không phản ánh chính xác chi phí ở phía server.

## 2. Một dòng sự kiện, nhiều chính sách thời gian

Giả sử người dùng sửa truy vấn sáu lần tại các mốc sau, đơn vị mili giây tính từ thao tác đầu:

~~~text
Sự kiện:    A   B   C           D  E             F
Thời gian:  0  70 150         470 520           900 (ms)

Giả định: sáu giá trị khác nhau; người dùng ngừng nhập sau F.
~~~

Để dễ tính, ta giả sử mỗi request trả về sau **120 ms kể từ lúc được gửi**, bỏ qua biến động của máy chủ và thời gian render. Xét các chính sách:

| Chính sách | Các thời điểm giá trị được cho qua | Số request nếu mỗi giá trị tạo một request |
| --- | --- | ---: |
| Gọi ngay, không giới hạn | 0, 70, 150, 470, 520, 900 | 6 |
| **debounceTime(250)** | C ở 400, E ở 770, F ở 1150 | 3 |
| **throttleTime(250)** mặc định | A ở 0, D ở 470, F ở 900 | 3 |
| **auditTime(250)** | C ở 250, E ở 720, F ở 1150 | 3 |
| **sampleTime(250)** với tick tại 250, 500, 750, 1000 | C ở 250, D ở 500, E ở 750, F ở 1000 | 4 |

Đây là lịch giả định với nguồn tiếp tục hoạt động đủ lâu sau 1150 ms và scheduler được mô hình hóa đúng thời điểm. **throttleTime(250)** mặc định phát giá trị đầu cửa sổ và bỏ các giá trị tới trong 250 ms tiếp theo; **auditTime(250)** chờ hết khoảng quan sát rồi phát giá trị cuối của khoảng; **sampleTime(250)** chỉ kiểm tra ở các nhịp lấy mẫu cố định. Thời điểm thực tế có thể bị dịch bởi lịch của event loop.

Cùng một tổng số 3 request, **debounce**, **throttle** và **audit** vẫn khác nhau ở **giá trị được giữ**, **thời điểm phát** và **độ mới của kết quả**.

### Ước lượng độ trễ của truy vấn cuối

Với F xuất hiện tại **900 ms**, chi phí request giả định **120 ms**, không tính render:

| Chính sách | Gửi request của F ở | Kết quả F có thể đến ở | Trễ từ lúc nhập F |
| --- | ---: | ---: | ---: |
| Gọi ngay | 900 ms | 1020 ms | 120 ms |
| debounceTime(250) | 1150 ms | 1270 ms | 370 ms |
| throttleTime(250) mặc định | 900 ms | 1020 ms | 120 ms |
| auditTime(250) | 1150 ms | 1270 ms | 370 ms |
| sampleTime(250) | 1000 ms | 1120 ms | 220 ms |

**Không thể suy ra rằng throttle luôn nhanh hơn debounce cho kết quả cuối.** Trong một chuỗi khác, nếu người dùng dừng gõ ngay sau một sự kiện bị throttle bỏ qua, truy vấn cuối có thể **không bao giờ được gửi**. Với live search, đó thường là một rủi ro nghiêm trọng hơn việc chờ thêm 250 ms.

Bảng trên cũng chưa tính các response cũ đang chạy hoặc khả năng API giới hạn tốc độ. Việc giảm từ 6 xuống 3 request có thể cải thiện hiệu năng trong hệ thống tải cao, nhưng cần đo để biết độ lợi thực tế.

## 3. debounceTime: giảm request, giữ giá trị cuối sau khoảng yên lặng

**debounceTime(d)** chỉ phát giá trị khi **không có giá trị mới trong d mili giây** kể từ giá trị đó. Mỗi lần đầu vào mới tới, khoảng chờ của giá trị trước được thay thế.

~~~typescript
import { Subject, debounceTime } from 'rxjs';

const keywords$ = new Subject<string>();

keywords$.pipe(
  debounceTime(250),
).subscribe((keyword) => {
  console.log('Gửi truy vấn:', keyword);
});

keywords$.next('a');
keywords$.next('an');
keywords$.next('ang');

// Nếu không có giá trị mới trong 250 ms:
// Chỉ 'ang' được chuyển đi.
~~~

**Hợp với:** tìm kiếm gõ chữ, lưu nháp sau khi ngừng nhập, tính toán tương đối nặng mà kết quả của các giá trị trung gian không cần thiết.

**Đánh đổi:** người dùng phải chờ ngưỡng **d** sau lần nhập cuối trước khi công việc downstream bắt đầu. Nếu sự kiện đến liên tục, công việc có thể bị trì hoãn mãi tới khi có khoảng yên lặng; khi nguồn complete, giá trị pending có thể được phát khi complete thay vì đợi trọn timer.

### Cần xác định “trải nghiệm ngay” thuộc phần nào

Không cần trì hoãn việc cập nhật **ô nhập**, **nhãn đang gõ** hoặc **trạng thái loading** chỉ vì request HTTP bị debounce. Có thể xử lý UI tức thời từ sự kiện nhập, còn request chỉ khởi tạo sau khoảng chờ.

~~~text
Input event  ─────> Signal currentQuery (đồng bộ) ──> template cập nhật ngay
      │
      └─> debounceTime(250) ──> HTTP request ──> kết quả
~~~

Nếu đặt **debounceTime** trước cả bước bật loading, UI sẽ chưa cho biết đã nhận ý định trong 250 ms. Đó có thể là chủ đích (tránh spinner nhấp nháy khi gõ), nhưng phải phân biệt với độ trễ của chính ô nhập và kết quả.

### Thứ tự của distinctUntilChanged

~~~typescript
import {
  debounceTime,
  distinctUntilChanged,
  map,
} from 'rxjs';

const normalized$ = rawText$.pipe(
  map((value) => value.trim()),
  debounceTime(250),
  distinctUntilChanged(),
);
~~~

Đoạn minh họa giả định **rawText$** là Observable<string> đã có. **trim** chuẩn hóa chuỗi; debounce giảm số lần phát; distinct bỏ truy vấn trùng **trong số các giá trị đã đi qua debounce**.

Nếu đặt **distinctUntilChanged** trước debounce, các sự kiện trùng liên tiếp **không reset đồng hồ debounce** nữa. Hai cách đều có thể đúng tùy yêu cầu. Chẳng hạn, với input phát trùng nhiều lần do sự kiện ngoài bàn phím, lựa chọn thứ tự sẽ thay đổi khi nào request bắt đầu. Đừng thay đổi thứ tự toán tử mà không xem lại timeline và test.

## 4. throttleTime, auditTime và sampleTime: kiểm soát tốc độ nhưng có thể bỏ sót giá trị cuối

### 4.1. throttleTime: ưu tiên phản hồi đầu khoảng

**throttleTime(d)** mặc định phát ngay giá trị được chấp nhận đầu tiên, sau đó bỏ các giá trị tới trong cửa sổ d. Khi cửa sổ kết thúc, một sự kiện mới mới được phát.

~~~typescript
import { Subject, throttleTime } from 'rxjs';

const clicks$ = new Subject<void>();

clicks$.pipe(
  throttleTime(500),
).subscribe(() => console.log('Đã nhận click'));
~~~

Hữu ích cho các thao tác cần phản hồi tức thì nhưng không cần nhận mọi sự kiện trong một khoảng ngắn, chẳng hạn một số loại click lặp hoặc thông báo trạng thái. Tuy nhiên, **throttle không phải khóa chống gửi trùng tác vụ bất đồng bộ**: nếu HTTP chạy lâu hơn 500 ms, một click mới sau 500 ms vẫn có thể khởi tạo thêm request. Nếu nghiệp vụ muốn **bỏ click trong lúc request trước đang chạy**, thường dùng **exhaustMap**, với vòng đời theo kết quả HTTP thay vì một cửa sổ thời gian cố định.

### 4.2. throttleTime có trailing

~~~typescript
import {
  asyncScheduler,
  throttleTime,
} from 'rxjs';

const throttled$ = pointerMoves$.pipe(
  throttleTime(100, asyncScheduler, {
    leading: true,
    trailing: true,
  }),
);
~~~

Đoạn minh họa giả định **pointerMoves$** là Observable sự kiện. Với **leading: true**, giá trị đầu tiên có thể phát ngay; với **trailing: true**, giá trị cuối ghi nhận trong khoảng hạn chế có thể được phát khi cửa sổ đó kết thúc. Cấu hình này tăng cơ hội giữ trạng thái mới nhất, nhưng cũng có thể làm số emission cao hơn so với chỉ leading. Nó vẫn cần được kiểm thử theo lịch sự kiện thật; không tương đương debounce.

### 4.3. auditTime: phát giá trị cuối sau cửa sổ bắt đầu từ sự kiện

**auditTime(d)** bắt đầu một khoảng d khi giá trị đầu tiên tới, giữ giá trị mới nhất trong khoảng, rồi phát ở cuối khoảng. Nó bỏ qua các emission trung gian và có thể hữu ích khi muốn **lấy giá trị gần nhất của một đợt thao tác** theo nhịp giới hạn.

~~~typescript
import { auditTime } from 'rxjs';

const positions$ = pointerMoves$.pipe(
  auditTime(50),
);
~~~

Nếu trong cửa sổ đầu tiên có các vị trí P1, P2, P3, downstream nhận P3 khi cửa sổ kết thúc. Nếu tiếp tục có sự kiện sau cửa sổ, nó bắt đầu một cửa sổ mới. Cửa sổ của auditTime gắn với **sự kiện được quan sát**, không dựa trên nhịp lấy mẫu toàn cục như sampleTime.

### 4.4. sampleTime: kiểm tra theo nhịp đều

**sampleTime(d)** định kỳ lấy **giá trị mới nhất từ nguồn kể từ lần phát mẫu gần nhất**, nếu có. Khoảng lấy mẫu theo lịch của scheduler, không chờ khoảng yên lặng như debounce.

~~~typescript
import { sampleTime } from 'rxjs';

const sampled$ = sensorReadings$.pipe(
  sampleTime(1000),
);
~~~

Đoạn minh họa giả định **sensorReadings$** là Observable dữ liệu cảm biến. Mỗi giây, downstream có thể nhận một giá trị đọc mới nhất. Nếu không có giá trị mới để lấy, sampleTime không cần phát một bản sao cùng giá trị. Nó phù hợp với các báo cáo định kỳ hơn là tìm kiếm cần luôn gửi truy vấn cuối.

### Bảng so sánh tác dụng

| Toán tử | Phản hồi giá trị đầu cửa sổ | Giữ giá trị cuối của đợt | Nhịp phát | Rủi ro chính |
| --- | --- | --- | --- | --- |
| **debounceTime(d)** | Không | Có, sau khoảng im lặng | Theo khoảng im lặng | Tăng độ trễ và có thể trì hoãn liên tục |
| **throttleTime(d)** mặc định | Có | Không bảo đảm | Theo cửa sổ bắt đầu bởi emission | Bỏ qua giá trị cuối |
| **throttleTime** trailing | Có nếu leading bật | Có thể phát trailing | Theo cửa sổ throttle | Dễ phát thêm giá trị theo ranh giới cửa sổ |
| **auditTime(d)** | Không | Giữ cuối cửa sổ quan sát | Theo đợt giá trị | Luôn thêm thời gian chờ cho đợt |
| **sampleTime(d)** | Không nhất thiết | Lấy latest ở tick kế | Tick định kỳ | Bỏ lỡ giá trị nếu không có tick phù hợp |

Một quyết định thiết kế tốt bắt đầu bằng câu hỏi: **Cần giữ thao tác cuối cùng của người dùng, hay cần phản ứng ngay với thao tác đầu tiên?** Với tìm kiếm tự động, thường quan trọng nhất là **truy vấn cuối**; với một nút “Bắt đầu”, có thể quan trọng nhất là **tránh gửi trùng khi tác vụ đang chạy**.


## 5. Scheduler: lên lịch thực thi, không tự giảm số công việc

**Scheduler** trong RxJS mô tả cách một tác vụ được lên lịch thực thi hoặc cách notification được chuyển tới subscriber. Nó ảnh hưởng đến thời điểm và thứ tự quan sát, nhưng **không tự lọc sự kiện, hủy HTTP hay làm tính toán chạy song song trên CPU khác**.

| Scheduler | Khái niệm thời điểm thực thi | Phù hợp khi | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **queueScheduler** | Xử lý tác vụ theo hàng đợi đồng bộ khi không có delay | Điều phối tác vụ đồng bộ, kiểm soát việc xếp hàng lời gọi lồng nhau | Có thể chiếm main thread lâu nếu công việc nhiều |
| **asapScheduler** | Hoãn công việc đến sau stack đồng bộ hiện tại, theo cơ chế tác vụ nhanh kiểu microtask | Đổi thứ tự thông báo, tránh thực hiện ngay trong call stack hiện tại | Không bảo đảm browser kịp vẽ một frame trước khi công việc diễn ra |
| **asyncScheduler** | Lên lịch bất đồng bộ theo cơ chế timer/event loop | Thao tác theo thời gian như delay, interval, debounce | Timer có độ lệch; không bảo đảm deadline chính xác |
| **animationFrameScheduler** | Lên lịch theo nhịp **requestAnimationFrame** trong trình duyệt | Đồng bộ các cập nhật trực quan với nhịp vẽ | Tùy khả năng chạy frame; tab nền/SSR có đặc thù riêng |

Không có scheduler nào “nhanh nhất” trong mọi tình huống. Một công việc nặng 50 ms vẫn nặng 50 ms dù được đặt trong một animation frame; nếu chạy trên main thread, nó có thể làm chậm giao diện. Thay đổi scheduler điều chỉnh **khi nào** công việc chạy, còn muốn giảm **bao nhiêu công việc** thì thường cần lọc, gom hoặc thuật toán tốt hơn.

### Ví dụ: đồng bộ và hoãn notification

~~~typescript
import {
  asapScheduler,
  asyncScheduler,
  observeOn,
  of,
} from 'rxjs';

console.log('A');

of(1, 2).pipe(
  observeOn(asyncScheduler),
).subscribe((value) => console.log('async:', value));

of(3).pipe(
  observeOn(asapScheduler),
).subscribe((value) => console.log('asap:', value));

console.log('B');

// 'A' và 'B' xuất hiện đồng bộ.
// Các notification được lên lịch sau đó.
// Không dựa vào độ trễ tuyệt đối giữa scheduler để đặt nghiệp vụ.
~~~

Đầu vào **of(1, 2)** vốn có thể phát đồng bộ. **observeOn(asyncScheduler)** lên lịch thông báo cho các subscriber downstream; nó không làm phép tính ở nguồn tự biến thành network request, không hủy công việc và không giới hạn số thông báo từ hai xuống một.

### observeOn và subscribeOn

Hai toán tử có tên giống nhau nhưng thay đổi những phần khác nhau của vòng đời:

~~~typescript
import {
  asyncScheduler,
  defer,
  observeOn,
  of,
  subscribeOn,
} from 'rxjs';

const source$ = defer(() => {
  console.log('Nguồn được subscribe');
  return of('X', 'Y');
});

console.log('Bắt đầu');

source$.pipe(
  observeOn(asyncScheduler),
).subscribe((value) => console.log('observeOn:', value));

console.log('Sau observeOn subscription');

source$.pipe(
  subscribeOn(asyncScheduler),
).subscribe((value) => console.log('subscribeOn:', value));

console.log('Kết thúc mã đồng bộ');
~~~

- **observeOn** quyết định **khi nào notification tiếp tục xuống chuỗi phía sau nó**; subscription tới nguồn phía trước có thể xảy ra ngay.
- **subscribeOn** lên lịch **thời điểm thực hiện subscribe tới nguồn**. Với nguồn cold, điều này có thể làm chậm thời điểm nguồn khởi chạy.
- Cả hai không tự làm giảm số request. Với **HttpClient**, đưa subscribeOn vào chỉ để “tăng tốc” thường không giúp ích; nó có thể trì hoãn bắt đầu request.

Với nguồn đồng bộ có tính toán nặng, **observeOn** được đặt *sau* phép tính không giúp phép tính ấy nhẹ đi: tính toán ở upstream đã hoàn thành trước khi notification được hoãn. Để giảm việc chiếm main thread, cần phân đoạn công việc, dùng thuật toán phù hợp, chuyển việc có thể sang Web Worker theo kiến trúc ứng dụng, hoặc giảm tần suất xử lý.

## 6. Ranh giới render: animationFrameScheduler không thay thế auditTime

Với sự kiện **mousemove**, **scroll** hoặc **resize**, main thread có thể nhận nhiều sự kiện giữa hai frame. Nếu mỗi sự kiện làm một phép tính kích thước/DOM tốn kém, số công việc tăng mạnh.

Một mẫu cho giao diện chỉ cần **vị trí mới nhất tại nhịp vẽ**:

~~~typescript
import {
  animationFrameScheduler,
  auditTime,
  fromEvent,
  map,
} from 'rxjs';

const element = document.querySelector<HTMLElement>('#canvas');

if (element) {
  const moves$ = fromEvent<PointerEvent>(element, 'pointermove').pipe(
    auditTime(0, animationFrameScheduler),
    map((event) => ({ x: event.clientX, y: event.clientY })),
  );

  const subscription = moves$.subscribe((point) => {
    // Cập nhật một trạng thái nhẹ phục vụ vẽ lại.
    console.log(point);
  });

  // Khi không còn cần theo dõi:
  subscription.unsubscribe();
}
~~~

**auditTime(0, animationFrameScheduler)** thường gom các sự kiện sát nhau và chuyển vị trí cuối của đợt theo lịch frame. Điều này giúp giảm số lần xử lý downstream so với một callback cho mỗi pointer event. Tuy nhiên, đây không phải bảo đảm cứng về một emission cho mọi frame trong mọi hoàn cảnh.

Đối chiếu với:

~~~typescript
import { animationFrameScheduler, observeOn } from 'rxjs';

const scheduled$ = moves$.pipe(
  observeOn(animationFrameScheduler),
);
~~~

**observeOn** chỉ dời thời điểm notification; nếu nguồn gửi 100 giá trị, nó **không tự bỏ 99 giá trị**. Nhiều callback có thể vẫn phải chạy ở frame được lên lịch. Khi mục tiêu là giảm số lần render/tính toán, cần dùng toán tử giảm tần suất như audit, sample hoặc một mô hình state chỉ giữ giá trị mới nhất.

**Đặt toán tử giảm tần suất càng sớm càng hợp lý:** nếu bạn tính toán geometry nặng trước auditTime, phép tính nặng vẫn chạy với mỗi sự kiện, dù downstream chỉ nhận một số kết quả.

### Không hứa cố định 16,7 ms

Ở màn hình 60 Hz, một frame lý tưởng có khoảng thời gian xấp xỉ **16,7 ms**; nhưng màn hình có thể chạy 90/120 Hz, tab nền có thể hạn chế frame và main thread có thể bận. Vì vậy, không nên dùng **animationFrameScheduler** như đồng hồ đo thời gian thực tuyệt đối hoặc làm cơ chế timeout nghiệp vụ. Trong ứng dụng SSR, code phụ thuộc **document/requestAnimationFrame** cần chạy đúng môi trường trình duyệt.

## 7. Đánh đổi còn phụ thuộc cấu trúc luồng và khả năng hủy

Giả sử màn hình sử dụng:

~~~typescript
input$.pipe(
  debounceTime(250),
  switchMap((query) => httpSearch(query)),
).subscribe();
~~~

Khi người dùng nhập B sau A, **switchMap chỉ nhận B khi debounce đã phát B**. Trong khoảng chờ 250 ms sau lần nhập mới, request A đã bắt đầu trước đó có thể vẫn đang chạy. Nếu A trả kết quả trong khoảng này, subscriber có thể nhận và hiển thị dữ liệu A mặc dù input đã chuyển sang B.

Đây không nhất thiết là lỗi nếu UI có chính sách **giữ kết quả cũ có gắn nhãn** trong lúc chờ. Nhưng với yêu cầu “ý định mới xuất hiện là kết quả cũ không còn được ghi là kết quả hiện hành”, nên đặt ranh giới hủy tại **sự kiện thô**, rồi trì hoãn việc gửi request bên trong:

~~~typescript
import { Subject, switchMap, timer } from 'rxjs';

const input$ = new Subject<string>();

const response$ = input$.pipe(
  switchMap((query) =>
    timer(250).pipe(
      switchMap(() => httpSearch(query)),
    ),
  ),
);
~~~

Khi B tới, switchMap bên ngoài **ngay lập tức hủy** nhánh của A: bao gồm timer đang chờ hoặc HTTP A đang chạy. Một nhánh mới đợi 250 ms rồi gọi HTTP B. Ví dụ này giả định **httpSearch** trả Observable có cleanup phù hợp (như HttpClient).

Để tránh gọi request cho từ khóa trùng và xử lý chuỗi rỗng, cần thêm chuẩn hóa/điều kiện trước khi tạo inner. Với các hành động ghi phải thực thi đủ, **không áp dụng switchMap một cách máy móc**: hủy quan sát ở client không bảo đảm thay đổi server được hoàn tác.

### Latency và cancellation phải được đo riêng

| Thay đổi | Tác động dễ quan sát | Không thể tự suy ra |
| --- | --- | --- |
| Tăng debounce từ 150 lên 300 ms | Ít request hơn trong nhiều đợt gõ; kết quả cuối có thể đến chậm hơn | Server luôn nhẹ hơn, vì một số request đã bắt đầu vẫn tốn tài nguyên |
| Đưa switchMap lên trước timer | Ngăn phản hồi từ ý định cũ đi tiếp sau khi ý định mới đến | Công việc server đang thực hiện được hoàn tác |
| Thêm auditTime trước render | Ít emission xuống phần render hơn | Mọi phép tính upstream đều đã giảm |
| Dùng observeOn(animationFrameScheduler) | Dời notification downstream sang lịch frame | Số notification giảm hoặc CPU tự chuyển sang thread khác |
| Đổi sang mergeMap | Có thể xử lý nhiều tác vụ đồng thời | Kết quả mới nhất sẽ tự thắng hoặc concurrency được giới hạn |

**Số request thực sự bắt đầu** phải được đo tại vị trí subscribe nguồn HTTP hoặc ở tầng request interceptor, thay vì chỉ đếm sự kiện input hoặc state success.

## 8. Angular thực hành: phản hồi ngay, gửi request khi cần

Ví dụ sau sử dụng **Angular Signals** để template đọc state hiện thời và **RxJS** để điều phối ý định tìm kiếm. Giao diện có bốn giai đoạn rõ ràng:

- **idle**: chưa có truy vấn hợp lệ.
- **waiting**: đã nhận từ khóa, đang đợi khoảng yên lặng trước khi gửi HTTP.
- **loading**: request HTTP của từ khóa hiện hành đã được khởi tạo.
- **success/empty/error**: có kết quả hợp lệ, rỗng hợp lệ hoặc thất bại.

Mô hình riêng **waiting** giúp không đánh đồng thời gian trì hoãn chính sách với thời gian HTTP đang chạy.

Giả định ứng dụng đã cấu hình **provideHttpClient()** trong providers và API minh họa **GET /api/courses?q=...** trả danh sách khóa học.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  defer,
  distinctUntilChanged,
  finalize,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

type Course = { id: string; title: string };

type SearchState =
  | { status: 'idle' }
  | { status: 'waiting'; query: string }
  | { status: 'loading'; query: string }
  | {
      status: 'success';
      query: string;
      courses: readonly Course[];
    }
  | { status: 'empty'; query: string }
  | { status: 'error'; query: string; message: string };

@Component({
  standalone: true,
  selector: 'app-course-search',
  templateUrl: './course-search.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly rawQueries = new Subject<string>();

  private readonly startedRequests = signal(0);
  readonly requestCount = this.startedRequests.asReadonly();

  private readonly state$ = this.rawQueries.pipe(
    map((text) => text.trim()),
    distinctUntilChanged(),

    // Hủy ngay nhánh trước khi có ý định mới.
    switchMap((query) => {
      if (!query) {
        return of<SearchState>({ status: 'idle' });
      }

      return timer(250).pipe(
        switchMap(() =>
          defer(() => {
            this.startedRequests.update((n) => n + 1);
            const startedAt = Date.now();

            return this.http.get<Course[]>('/api/courses', {
              params: { q: query },
            }).pipe(
              map((courses): SearchState =>
                courses.length > 0
                  ? { status: 'success', query, courses }
                  : { status: 'empty', query },
              ),
              catchError(() =>
                of<SearchState>({
                  status: 'error',
                  query,
                  message: 'Không tải được danh sách khóa học.',
                }),
              ),
              startWith({
                status: 'loading',
                query,
              } as SearchState),

              // Theo dõi vòng đời request, kể cả khi bị hủy.
              // Không dùng finalize để phát success.
              finalize(() => {
                console.debug(
                  'Request teardown sau (ms):',
                  Date.now() - startedAt,
                );
              }),
            );
          }),
        ),
        startWith({ status: 'waiting', query } as SearchState),
      );
    }),
  );

  readonly state = toSignal(this.state$, {
    initialValue: { status: 'idle' } as SearchState,
  });

  onQueryChanged(text: string): void {
    this.rawQueries.next(text);
  }
}
~~~

Trong mã này, **defer** chỉ chạy khi inner HTTP thực sự được subscribe sau timer. Vì vậy **requestCount** là số lượt HTTP Observable đã được bắt đầu bởi component, không phải số sự kiện input hay số response thành công. Nếu HTTP bị hủy sau khi bắt đầu, request đó **vẫn tính** vào startedRequests.

### Template Angular

~~~html
<label for="query">Tìm khóa học</label>
<input
  id="query"
  #queryInput
  type="search"
  (input)="onQueryChanged(queryInput.value)"
/>

<p>Đã khởi tạo {{ requestCount() }} yêu cầu tìm kiếm.</p>

@let view = state();

@switch (view.status) {
  @case ('idle') {
    <p>Nhập tên khóa học để bắt đầu.</p>
  }
  @case ('waiting') {
    <p role="status">Đã nhận "{{ view.query }}", đang chờ gửi tìm kiếm...</p>
  }
  @case ('loading') {
    <p role="status">Đang tải kết quả cho "{{ view.query }}"...</p>
  }
  @case ('success') {
    <ul>
      @for (course of view.courses; track course.id) {
        <li>{{ course.title }}</li>
      }
    </ul>
  }
  @case ('empty') {
    <p>Không có khóa học phù hợp.</p>
  }
  @case ('error') {
    <p role="alert">{{ view.message }}</p>
  }
}
~~~

Mỗi lần nhập sẽ làm input đổi ngay và **state** chuyển sang **waiting(query)** mà chưa gọi HTTP. Khi timer 250 ms hoàn tất, state chuyển sang **loading** và HTTP bắt đầu. Nếu trong thời gian chờ có giá trị mới, timer cũ bị hủy; nếu HTTP cũ đang chạy, subscription HTTP cũ bị hủy và không thể phát kết quả vào chuỗi state hiện hành.

**catchError** được đặt trong HTTP inner, vì vậy một lần request lỗi không làm chết luồng nhận các truy vấn tiếp theo. **toSignal** quản lý subscription của chuỗi trong injection context của component, nên không cần subscribe thủ công và cleanup trong component. Khi component bị hủy, phần HTTP đang chạy cũng được hủy đăng ký theo chuỗi.

Nếu cần phân biệt kết quả **refreshing** và giữ dữ liệu cũ cho cùng truy vấn, hãy mở rộng **SearchState** với snapshot có khóa truy vấn rõ ràng. Không dùng dữ liệu của từ khóa A như thể là kết quả đã cập nhật của B.

### Khi nào nên dùng debounceTime trực tiếp?

Mẫu **debounceTime(250) → switchMap(HTTP)** ngắn hơn và vẫn phù hợp nếu hiển thị kết quả cũ trong lúc chờ ý định mới là chính sách đã chọn. Mẫu **switchMap(query → timer(250) → HTTP)** phù hợp khi ý định mới phải hủy kết quả cũ ngay. Chọn dựa trên **trải nghiệm mong muốn** và **tính nhất quán của state**, không dựa trên số dòng code.


## 9. Tính toán khối lượng và độ trễ: một thử nghiệm có giả định

Quay lại chuỗi sáu sự kiện ở phần 2. Giả định mỗi sự kiện tạo **một HTTP GET độc lập**, thời gian mạng/server cho một request luôn là 120 ms, mỗi request được gửi ngay khi toán tử cho giá trị đi tiếp, và không có retry/cache. Với mỗi session tìm kiếm:

- **Không giới hạn:** 6 request.
- **debounceTime(250):** 3 request, giảm **3/6 = 50%** số lượt HTTP khởi tạo.
- **sampleTime(250):** 4 request, giảm **2/6 ≈ 33,3%** trong timeline này.
- **throttleTime(250)** mặc định: 3 request, nhưng kết quả cuối không được bảo đảm trong mọi timeline.

Nếu giả định có **1.000 session độc lập** với đúng chuỗi sự kiện đó, số request trước khi xét cache, retry hay bỏ phiên sẽ là:

| Chính sách | Request/session | Tổng request/1.000 session | Tỷ lệ giảm so với không giới hạn |
| --- | ---: | ---: | ---: |
| Không giới hạn | 6 | 6.000 | 0% |
| debounceTime(250) | 3 | 3.000 | 50% |
| sampleTime(250) | 4 | 4.000 | ≈33,3% |
| throttleTime(250) mặc định | 3 | 3.000 | 50% |

Các con số trên là **mô phỏng theo giả định**, không phải phép đo thực tế của Angular hoặc API nào. Nếu các event có khoảng cách khác, nếu người dùng dừng hoặc hủy màn hình sớm, hoặc nếu một lớp cache ngăn request, số liệu thay đổi.

### Số request giảm không có nghĩa độ trễ giảm

Ở ví dụ này, debounce 250 ms làm request cho truy vấn F bắt đầu ở **1150 ms** thay vì **900 ms**, nên nếu mạng luôn 120 ms, kết quả tới ở **1270 ms** thay vì **1020 ms**. Độ trễ tính từ F tăng từ **120 ms lên 370 ms**, tức tăng thêm **250 ms**.

Tuy nhiên, giả định mạng cố định có thể không đúng trong hệ thống tải cao. Nếu giảm request giúp server ít xếp hàng hơn, thời gian mạng/server có thể giảm. Khi đó cần **đo p50/p95/p99 latency** và throughput thật để xác định tổng độ trễ có cải thiện hay không.

### Đừng suy luận peak concurrency chỉ từ tổng request

Sáu request rải trong một giây và sáu request cùng lúc có **tổng request giống nhau** nhưng tải đỉnh rất khác. Với một người dùng, **switchMap** có thể đảm bảo chỉ một subscription HTTP hiện hành ở client, nhưng request cũ đã gửi tới server vẫn có thể còn được xử lý. Các tính toán về chi phí máy chủ phải dựa trên dữ liệu **server-side** hoặc tracing, không chỉ trên số kết quả client nhận.

## 10. Chiến lược chọn ngưỡng thời gian

Không có một giá trị debounce phù hợp mọi sản phẩm. Có thể đánh giá một số ngưỡng ứng viên (ví dụ 100, 250, 400 ms) trên cùng một tập hành vi và cùng điều kiện hệ thống.

| Mục tiêu | Cách đo | Dấu hiệu cần chú ý |
| --- | --- | --- |
| **Phản hồi nhập liệu** | Thời gian từ event input tới khi ô nhập/feedback thay đổi | Không được chặn gõ vì xử lý nặng đồng bộ |
| **Có kết quả đúng** | Từ input cuối tới khi kết quả đúng được vẽ | p95 tăng mạnh khi tăng debounce |
| **Giảm chi phí HTTP** | Request được khởi tạo trên mỗi session, tính cả request hủy | Ít request hơn nhưng server vẫn chịu tải cao do request đã tới |
| **Giảm render/công việc CPU** | Số lần chạy xử lý, thời gian main-thread task, frame bị trễ | Dời bằng scheduler nhưng số phép tính không giảm |
| **Tính đúng trạng thái** | Tỷ lệ kết quả không thuộc query hiện hành, trạng thái kẹt | Race condition hoặc completion/error chưa xử lý |
| **Mức độ hoàn tất hành động** | Tỷ lệ submit/search thành công theo luồng nghiệp vụ | Throttle có thể bỏ ý định cuối, debounce có thể trì hoãn quá lâu |

Một quy trình đánh giá có thể lặp lại:

1. **Xác định tình huống:** tìm kiếm, kéo thả, scroll, autosave, refresh hoặc thao tác ghi có ràng buộc.
2. **Chọn bất biến:** truy vấn cuối phải được xử lý; không lưu trùng; không mất thao tác quan trọng; UI không hiển thị kết quả nhầm khóa.
3. **Đo hiện trạng:** input events, request started, canceled, completed, result latency và số lần render.
4. **So sánh nhiều cấu hình** trên cùng kịch bản: ví dụ không giới hạn, debounce 100/250/400 ms, hoặc throttle/audit nếu hợp nghiệp vụ.
5. **Kiểm thử luồng và lỗi:** mạng chậm, thay truy vấn liên tục, tab nền, lỗi HTTP, component bị destroy và dữ liệu rỗng.
6. **Chọn theo ràng buộc sản phẩm:** nếu UX đòi kết quả gần tức thời, tăng debounce có thể không chấp nhận được dù giảm request; nếu API tốn kém, cần kết hợp cache, hủy và giới hạn tải.

**Không tối ưu bằng mỗi con số request trung bình.** Một cấu hình tạo ít request nhưng làm kết quả của người dùng xuất hiện quá muộn hoặc bỏ ý định cuối vẫn là cấu hình không đạt yêu cầu.

### Khi nào công việc cần chạy ngay?

Không phải mọi tác vụ đều nên debounce. Các ví dụ:

- **Phản hồi phím bấm**: cập nhật ô nhập ngay, không trì hoãn giá trị người dùng đang thấy.
- **Tìm kiếm tự động**: có thể debounce HTTP, nhưng state UI cần nhận biết truy vấn mới ngay.
- **Nút xác nhận thanh toán**: không áp dụng debounce để âm thầm trì hoãn hay bỏ ý định; chọn chính sách chống gửi trùng, disabled, idempotency và phản hồi rõ ràng.
- **Autosave**: có thể debounce phần lưu nháp, nhưng khi người dùng rời trang cần chính sách flush/đảm bảo lưu theo nghiệp vụ.
- **Kéo thả liên tục**: thường cần vị trí gần nhất ở nhịp render, có thể dùng audit theo animation frame.

### Kết hợp toán tử đúng mục đích

Các nhu cầu khác nhau cần các lớp giải pháp khác nhau:

| Nhu cầu | Cơ chế phù hợp | Ý nghĩa |
| --- | --- | --- |
| Bớt request khi gõ nhanh | **debounceTime** hoặc timer sau switchMap | Chỉ bắt đầu công việc sau một khoảng yên lặng |
| Không cho response cũ ghi đè kết quả mới | **switchMap**/requestId | Ràng buộc quyền cập nhật theo ý định mới nhất |
| Bỏ click mới khi submit còn chạy | **exhaustMap** | Ràng buộc theo vòng đời tác vụ, không theo 250 ms cố định |
| Xử lý thay đổi theo thứ tự | **concatMap** | Giữ thứ tự các thao tác cần thực thi đủ |
| Chạy nhiều công việc độc lập, có giới hạn | **mergeMap(project, concurrency)** | Ràng buộc số inner hoạt động đồng thời |
| Giảm số lần xử lý downstream trong kéo thả | **auditTime** / cơ chế lấy mẫu | Giảm số giá trị xuống phần render |
| Dời thông báo sang lịch frame | **observeOn(animationFrameScheduler)** | Lên lịch thông báo, không tự giảm số emission |
| Dữ liệu cần đọc ngay trong template | **Signal** / NgRx selector | Mô hình hóa giá trị hiện thời và state kết quả |

## 11. Kiểm thử thời gian với TestScheduler

Kiểm thử timing bằng **setTimeout thật** thường chậm và phụ thuộc vào tốc độ máy. **TestScheduler** cho phép biểu diễn thời gian ảo bằng marble, so sánh chính xác **thời điểm phát** và **giá trị còn lại sau toán tử**.

Trong các ví dụ dưới đây, mỗi dấu **-** đại diện cho một frame của **TestScheduler.run** (thường là 1 ms ảo). Ta dùng nguồn **cold** với các giá trị ở frame 0, 3, 10 và complete ở frame 15.

~~~typescript
import {
  auditTime,
  debounceTime,
  sampleTime,
  throttleTime,
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('so sánh toán tử timing', () => {
  it('cho các giá trị khác nhau theo chính sách', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const input$ = cold('a--b------c----|');

      expectObservable(
        input$.pipe(debounceTime(4, scheduler)),
      ).toBe('-------b------c|');

      expectObservable(
        input$.pipe(throttleTime(4, scheduler)),
      ).toBe('a---------c----|');

      expectObservable(
        input$.pipe(auditTime(4, scheduler)),
      ).toBe('----b---------c|');

      expectObservable(
        input$.pipe(sampleTime(4, scheduler)),
      ).toBe('----b-------c--|');
    });
  });
});
~~~

Diễn giải từng kết quả:

- **debounceTime(4)**: a bị b thay trong 4 frame; b được phát ở frame 7; c ở frame 14.
- **throttleTime(4)**: a phát ngay frame 0, b ở frame 3 bị bỏ; c ở frame 10 được phát.
- **auditTime(4)**: cửa sổ đầu bắt đầu với a, kết thúc ở frame 4 và phát b; cửa sổ c kết thúc ở frame 14.
- **sampleTime(4)**: tick ở frame 4 lấy b, tick frame 8 không có giá trị mới, tick frame 12 lấy c.

Việc truyền **scheduler** vào toán tử thời gian cho phép kiểm soát đồng hồ trong test. Ở ứng dụng, nhiều toán tử dùng **asyncScheduler** mặc định; trong bài kiểm thử, cần đưa vào thời gian ảo hoặc dùng công cụ test tương ứng thay vì chờ thời gian thật.

### Test cần phản ánh bài toán nghiệp vụ

Đừng chỉ xác nhận toán tử trả giá trị theo marble mà bỏ qua việc nó có thực sự tạo request hay không. Với tìm kiếm, nên kiểm tra:

1. Nhiều lần nhập trong khoảng chờ có tạo **đúng một HTTP** không?
2. Nhập từ khóa mới khi HTTP cũ đang chạy có hủy subscription cũ không?
3. Khi request trả lỗi, trạng thái chuyển **error** và truy vấn sau vẫn hoạt động không?
4. Nếu từ khóa rỗng, có ngừng request và về **idle** không?
5. Nếu component bị hủy khi timer đang chờ, có chắc HTTP không khởi chạy về sau không?
6. Nếu component bị hủy khi HTTP đã gửi, subscription đã được dọn không?

### Kiểm thử với HttpTestingController trong Angular

Ví dụ kiểm tra thứ tự **waiting → loading → success** và hủy request cũ. Đây là test có đầy đủ cấu hình HTTP testing cho **CourseSearchComponent** đã khai báo ở phần 8:

~~~typescript
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { CourseSearchComponent } from './course-search';

describe('CourseSearchComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('hủy HTTP cũ ngay khi truy vấn mới đến', fakeAsync(() => {
    const fixture = TestBed.createComponent(CourseSearchComponent);
    const component = fixture.componentInstance;
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    component.onQueryChanged('angular');
    expect(component.state().status).toBe('waiting');
    expect(component.requestCount()).toBe(0);

    tick(250);
    const oldRequest = http.expectOne(
      (request) =>
        request.url === '/api/courses' &&
        request.params.get('q') === 'angular',
    );
    expect(component.state().status).toBe('loading');
    expect(component.requestCount()).toBe(1);

    component.onQueryChanged('rxjs');
    expect(oldRequest.cancelled).toBeTrue();
    expect(component.state().status).toBe('waiting');

    tick(250);
    const currentRequest = http.expectOne(
      (request) =>
        request.url === '/api/courses' &&
        request.params.get('q') === 'rxjs',
    );

    currentRequest.flush([{ id: '1', title: 'RxJS' }]);

    expect(component.state().status).toBe('success');
    expect(component.requestCount()).toBe(2);

    fixture.destroy();
    http.verify({ ignoreCancelled: true });
  }));
});
~~~

Test dùng **fakeAsync/tick** để điều khiển timer 250 ms và **HttpTestingController** để trả response khi muốn. Nếu không có request nào cho truy vấn đã bị thay trước timer, **requestCount** không được tăng. Với request đã bắt đầu rồi bị hủy, counter vẫn tăng vì nó đo **started**, không phải **completed**.

Khi dự án tổ chức import/component/test config khác, điều chỉnh import và providers theo kiến trúc dự án; giữ nguyên những bất biến cần kiểm tra.

## 12. Đo thực nghiệm và ghi nhận nguyên nhân kết thúc

Một thiết kế có thể đúng về mặt marble nhưng vẫn chưa đạt hiệu năng mong muốn. Nên ghi nhận số liệu **tại những ranh giới tương ứng**:

- **UI:** thời điểm sự kiện nhập, thời điểm trạng thái waiting/loading/success xuất hiện.
- **Request client:** thời điểm subscribe vào HTTP, thời điểm HTTP trả kết quả hoặc lỗi, thời điểm unsubscribe.
- **Server:** request thực sự đến server, thời gian xử lý và tài nguyên sử dụng.
- **Render:** thời điểm trạng thái được hiển thị, long tasks và số frame trễ khi cần.

Đặt **tap** trước và sau toán tử có thể giúp đếm số emission đi qua. Đặt **defer** ở điểm bắt đầu request giúp đo số request khởi tạo thực sự. **finalize** đo thời điểm teardown, nhưng **không tự cho biết nguyên nhân là success, error hay cancel**.

~~~typescript
import {
  defer,
  finalize,
  tap,
} from 'rxjs';

const tracked$ = defer(() => {
  const startedAt = Date.now();
  let outcome: 'completed' | 'failed' | 'stopped' = 'stopped';

  return api.load().pipe(
    tap({
      complete: () => { outcome = 'completed'; },
      error: () => { outcome = 'failed'; },
    }),
    finalize(() => {
      console.log({
        outcome,
        elapsedMs: Date.now() - startedAt,
      });
    }),
  );
});
~~~

Đây là ví dụ đo theo **subscription**; **api.load()** được giả định là hàm trả Observable. Với giao thức Observable, **complete** không đồng nghĩa kết quả HTTP thành công nếu nguồn có thể complete rỗng hoặc API mang trạng thái nghiệp vụ khác. Ở đây **stopped** nghĩa là subscription bị teardown trước complete/error được quan sát; có thể cần phân loại chi tiết hơn theo nghiệp vụ.

Không nên gửi trực tiếp từ khóa nhạy cảm hoặc dữ liệu cá nhân vào log telemetry. Những log đo thử trong tài liệu không nhất thiết phù hợp để giữ ở production; cần chính sách ghi nhận số liệu thích hợp.

### So sánh có kiểm soát

Khi thử nhiều ngưỡng debounce hoặc scheduler, phải giữ tương đương các điều kiện: loại thiết bị, tốc độ mạng, tải server, bộ dữ liệu, hành vi nhập, cache và số người dùng đồng thời. Đặc biệt nên đo cả **p95 độ trễ tới kết quả đúng** và **request/session**, vì giảm request trung bình mà tăng p95 quá lớn có thể làm UX tệ hơn.

## 13. Liên hệ Angular Signals và NgRx

Timing là quyết định về luồng sự kiện; state là quyết định về ý nghĩa giao diện. Hai trách nhiệm này cần phối hợp.

**Với Signals:**

- Đọc trạng thái hiện thời qua **state()** hoặc computed dẫn xuất.
- Sự kiện input có thể cập nhật Signal tức thời; HTTP chỉ bắt đầu sau debounce hoặc timer.
- Không đặt HTTP và timer trong **computed**; computed nên là phép dẫn xuất giá trị.
- Dùng **toSignal** khi muốn giữ một nguồn Observable làm trạng thái duy nhất cho template, hoặc quản lý subscription ở service với vòng đời rõ ràng.

**Với NgRx:**

- Action thể hiện ý định như **queryChanged**, **searchRequested**, **searchSucceeded**, **searchFailed**.
- Effect quyết định debounce/throttle và flattening operator theo nghiệp vụ.
- Reducer cập nhật state theo action, không tự chạy timer hoặc HTTP.
- Khi có nhiều request, có thể gắn **queryKey/requestId** để loại response không còn thuộc yêu cầu hiện hành.
- Nếu UI cần biết ngay khi người dùng sửa từ khóa, action cập nhật query có thể phát ngay; effect trì hoãn gọi API theo policy, và action báo loading phải có ý nghĩa chính xác là “đang chờ” hay “HTTP đã bắt đầu”.

Ví dụ cấu trúc:

~~~mermaid
flowchart LR
    A["Sự kiện người dùng"] --> B["Cập nhật query/feedback ngay"]
    A --> C["RxJS timing: debounce/audit"]
    C --> D["Điều phối HTTP: switchMap..."]
    D --> E["Action success/error hoặc state Signal"]
    E --> F["Angular template"]
    F --> A
~~~

Một luồng được tối ưu đúng cần đáp ứng **cả ba**: giảm công việc không cần thiết, giữ kết quả của ý định hợp lệ và hiển thị trạng thái phù hợp trong mọi giai đoạn. Scheduler chỉ là một thành phần của chiến lược này.


## 14. Bài tập thực hành và tự đối chiếu

### Bài tập A — Tính số request và độ trễ

Một màn hình tìm kiếm có bốn input tại các thời điểm:

| Input | Thời điểm (ms) | Giá trị |
| --- | ---: | --- |
| 1 | 0 | A |
| 2 | 90 | B |
| 3 | 180 | C |
| 4 | 560 | D |

Giả định:

- Mỗi giá trị đều khác nhau.
- Sau D, người dùng không nhập thêm và màn hình vẫn mở.
- Mỗi request cần đúng **180 ms** từ khi gửi đến khi trả kết quả, không có chi phí render.
- Dùng **debounceTime(250)** hoặc **throttleTime(250)** mặc định (leading true, trailing false).

**Yêu cầu:** Tính thời điểm gửi request, số request và độ trễ tới kết quả của **D**. Giải thích vì sao cùng số request chưa đủ để kết luận hai chính sách tương đương.

**Tự đối chiếu:**

- **Không giới hạn:** gửi ở 0, 90, 180, 560 ms, tổng **4 request**. Kết quả D đến ở **740 ms**, tức trễ **180 ms** kể từ D.
- **debounceTime(250):** A và B bị thay bởi sự kiện mới trong khoảng 250 ms; C gửi ở **430 ms**; D gửi ở **810 ms**. Tổng **2 request**. Kết quả D đến ở **990 ms**, trễ **430 ms**.
- **throttleTime(250)** mặc định: A gửi ngay lúc **0 ms**; B và C bị bỏ trong cửa sổ đầu; D gửi lúc **560 ms**. Tổng **2 request**, kết quả D đến **740 ms**, trễ **180 ms**. Nhưng với một timeline khác mà D rơi trong cửa sổ throttle đang mở, D có thể không được gửi.

Cả debounce và throttle đều giảm 50% số request trong ví dụ, nhưng khác nhau đáng kể ở độ trễ và cam kết giữ truy vấn cuối.

### Bài tập B — Hủy khi đang chờ

Người dùng nhập A tại 0 ms, B tại 100 ms. Cấu hình gửi request sau khoảng yên lặng **200 ms**. Component bị destroy tại 150 ms, trước khi một request nào được gửi.

**Yêu cầu:** Với cấu trúc **input → switchMap(query → timer(200) → HTTP)**, có bao nhiêu HTTP được khởi tạo? Điều gì xảy ra với timer đang chờ khi component destroy? Cần điều kiện nào để bảo đảm không gửi request sau khi destroy?

**Tự đối chiếu:** **0 request**. A bị hủy khi B đến; B còn đợi tới 300 ms nhưng component destroy tại 150 ms. Nếu subscription cuối được quản lý bởi **toSignal**, **AsyncPipe** hoặc **takeUntilDestroyed** đặt đúng phạm vi toàn chuỗi, timer B bị unsubscribe và không khởi tạo HTTP. Nếu subscription không được dọn, timer có thể vẫn chạy sau khi component rời màn hình.

### Bài tập C — Giảm số lần render

Một nguồn pointermove phát khoảng **90 sự kiện trong 300 ms**. Giao diện chỉ cần tọa độ mới nhất để vẽ và không cần lưu mọi điểm di chuyển.

**Yêu cầu:** Giữa **observeOn(animationFrameScheduler)** và **auditTime(0, animationFrameScheduler)**, cơ chế nào trực tiếp giảm số emission xuống phần vẽ? Nếu phép tính nặng nằm trước toán tử giảm tần suất, nó có được giảm số lần thực hiện không?

**Tự đối chiếu:** **auditTime** mới có khả năng gom các sự kiện và phát giá trị cuối mỗi đợt theo lịch frame. **observeOn** chỉ lên lịch notification, không tự bỏ emission. Phép tính nặng đặt **trước** auditTime vẫn chạy theo tần suất upstream; cần cân nhắc chuyển việc giảm tần suất lên trước phép tính nặng.

### Bài tập D — Đánh đổi khi tăng debounce

Nhóm phát triển cân nhắc tăng debounce từ **150 ms lên 350 ms**. Trong tập dữ liệu thử nghiệm, điều này giảm số request khởi tạo mỗi session, nhưng người dùng phản ánh kết quả tìm kiếm xuất hiện chậm.

**Yêu cầu:** Cần đo những gì để quyết định có nên tăng ngưỡng? Vì sao không thể dùng riêng request count làm tiêu chí? Đề xuất ít nhất một giải pháp ngoài việc thay đổi ngưỡng.

**Tự đối chiếu:** Cần đo p50/p95 độ trễ từ input cuối tới kết quả đúng, request/session, request canceled, tải server, main-thread work và tỷ lệ ý định cuối được xử lý. Chỉ số request count không phản ánh mức độ đúng và thời gian chờ của người dùng. Có thể kết hợp **cache**, hủy request cũ ngay bằng switchMap, chuẩn hóa/bỏ truy vấn trùng hoặc cải thiện endpoint/API. Chọn giải pháp từ nguyên nhân thực tế sau khi đo.

### Bài tập E — Thao tác ghi không được bỏ mất

Người dùng thực hiện ba thay đổi dữ liệu A, B, C và nghiệp vụ yêu cầu **thực thi đủ, giữ đúng thứ tự**. Một đồng nghiệp đề xuất dùng **debounceTime(300)** để giảm số request save.

**Yêu cầu:** Rủi ro là gì? Cấu trúc RxJS nào phù hợp hơn nếu tất cả thay đổi đều phải được gửi đủ và theo thứ tự?

**Tự đối chiếu:** Debounce có thể bỏ thay đổi trung gian A/B; nếu nghiệp vụ đòi lưu đủ từng sự kiện, đây là sai hợp đồng. **concatMap** có thể xếp hàng các tác vụ save theo thứ tự, trong khi giao diện quản lý tiến độ và lỗi rõ ràng. Nếu hệ thống thực sự cho phép gộp trạng thái cuối thay vì gửi từng hành động, phải định nghĩa lại hợp đồng autosave và cơ chế flush khi rời màn hình trước khi áp dụng debounce.

## 15. Checklist đánh giá độ trễ và khối lượng công việc

Trước khi chốt một toán tử timing hoặc scheduler, hãy trả lời:

1. Đơn vị công việc cần tối ưu là **input event**, **HTTP request**, **CPU calculation**, **render** hay **server job**?
2. UI cần phản hồi ngay điều gì, và có thể trì hoãn điều gì?
3. Bài toán đòi **giá trị đầu tiên**, **giá trị mới nhất**, **mọi giá trị** hay **mẫu định kỳ**?
4. Nếu người dùng dừng tương tác ngay sau một giá trị bị throttle bỏ qua, ý định cuối có còn được xử lý không?
5. Các chỉ số **request/session**, **p95 result latency**, **concurrency** và **cancellation** đã được đo riêng chưa?
6. Có phân biệt **waiting trước request**, **loading HTTP**, **success**, **empty**, **error** và **refreshing** khi cần không?
7. Khi input mới đến, HTTP cũ cần **hủy ngay** hay được giữ tới khi chính sách debounce quyết định?
8. Toán tử timing có được đặt **trước phần xử lý nặng** khi mục tiêu là giảm số lần xử lý không?
9. Dùng **observeOn/subscribeOn** có thật sự thay đổi việc cần thay đổi, hay chỉ dời thời điểm chạy?
10. Trong luồng ghi dữ liệu, có đang vô tình **bỏ mất thao tác quan trọng** vì debounce/throttle/switchMap không?
11. Scheduler có phù hợp môi trường chạy (browser, SSR, tab nền) không?
12. **TestScheduler** đã kiểm tra đúng emission, thời điểm và trường hợp nguồn hoàn tất/hủy chưa?
13. Angular test đã xác nhận HTTP không khởi tạo sau khi component destroy và request cũ không ghi đè state mới chưa?
14. Khi tăng/giảm ngưỡng thời gian, đã so sánh trên cùng điều kiện đầu vào và theo dõi cả chi phí lẫn trải nghiệm chưa?

**Độ trễ phản hồi và số lượng công việc luôn phải được đánh giá cùng nhau.** **debounceTime**, **throttleTime**, **auditTime** và **sampleTime** chọn những giá trị đi tiếp; **scheduler** quyết định cách các tác vụ được lên lịch; **switchMap** và các toán tử bậc cao tổ chức vòng đời request; **Signals/NgRx** làm rõ trạng thái hiển thị. Trong Angular, một giải pháp tốt giúp người dùng nhận phản hồi đúng lúc, giảm các công việc không cần thiết và vẫn bảo đảm kết quả thuộc ý định hiện hành.




