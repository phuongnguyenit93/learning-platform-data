# So sánh hành vi bốn operator bằng timeline và marble diagram

Trong Angular, một ô tìm kiếm có thể phát từ khóa mới khi HTTP request cũ chưa xong; một nút gửi biểu mẫu có thể bị nhấn nhiều lần; chức năng lưu bản nháp cần giữ đúng thứ tự; còn thao tác xóa các mục độc lập có thể chạy song song. Những tình huống này đều sinh ra **Observable bên trong Observable** (*higher-order Observable*), nhưng yêu cầu về thời điểm thực thi rất khác nhau.

Bài thuộc chương **Luồng bậc cao** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng đến tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Ta sẽ dùng **cùng một timeline và marble diagram** để so sánh chính xác bốn toán tử:

- `switchMap`: chuyển sang tác vụ mới nhất, hủy theo dõi tác vụ cũ.
- `mergeMap`: chạy nhiều tác vụ đồng thời, nhận kết quả khi từng tác vụ phát.
- `concatMap`: xếp hàng, chạy lần lượt theo thứ tự đầu vào.
- `exhaustMap`: đang xử lý một tác vụ thì bỏ qua đầu vào mới.

Mục tiêu không phải học thuộc tên, mà là **đọc được timeline và dự đoán điều gì xảy ra khi yêu cầu đến nhanh hơn thời gian xử lý**.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Giải thích *outer Observable*, *inner Observable* và thao tác **flatten** kết quả của inner thành một luồng đầu ra.
2. Vẽ marble diagram cho bốn toán tử với cùng lịch phát A, B, C; xác định giá trị nào được nhận, bị hủy, bị xếp hàng hoặc bị bỏ qua.
3. Phân biệt **hủy subscription** với **hủy công việc thật ở server**, cũng như phân biệt **complete của inner** với **complete của outer**.
4. Chọn toán tử theo nghiệp vụ: tìm kiếm mới nhất, xử lý mọi sự kiện độc lập, lưu theo thứ tự và chống gửi biểu mẫu lặp.
5. Đặt `catchError` và `takeUntilDestroyed` ở phạm vi phù hợp để luồng vẫn tiếp nhận sự kiện mới, hủy tài nguyên đúng lúc.
6. Viết kiểm thử `TestScheduler` bằng marble diagram, xác nhận cả giá trị đầu ra, thời điểm hoàn tất và quyền nhận request cũ.

## 2. Higher-order Observable hình thành như thế nào?

Một Observable thông thường phát giá trị:

```ts
import { of } from 'rxjs';

const ids$ = of('A', 'B', 'C'); // Observable<string>
```

Khi mỗi ID dẫn tới một lời gọi API trả Observable, phép ánh xạ có thể tạo ra **luồng của các luồng**:

```ts
import { map } from 'rxjs';

const requests$ = ids$.pipe(
  map(id => api.loadById(id))
);

// Kiểu khái niệm:
// Observable<Observable<Item>>
```

`map` chỉ đổi ID thành một đối tượng Observable. Nó **không tự subscribe vào từng inner** để lấy `Item`. Nếu subscriber nhận `requests$`, nó nhận **Observable con**, chưa phải dữ liệu HTTP mong muốn.

Muốn chuyển các giá trị `next` của inner ra luồng đầu ra, dùng một toán tử *flattening*:

```ts
import { switchMap } from 'rxjs';

const items$ = ids$.pipe(
  switchMap(id => api.loadById(id))
);

// Kiểu kết quả: Observable<Item>
```

Đối với tất cả bốn toán tử, phép chiếu từ outer thành inner có dạng tương tự:

```ts
outer$.pipe(
  switchMap(value => createInner$(value))
);

// Thay switchMap bằng mergeMap, concatMap hoặc exhaustMap.
// Chúng khác nhau ở việc xử lý một inner mới khi inner trước chưa kết thúc.
```

Một luồng gồm nhiều lời gọi HTTP là một ví dụ; inner cũng có thể là `timer`, WebSocket, Observable từ IndexedDB, chuỗi animation hoặc tác vụ lưu dữ liệu. **Thời gian tồn tại của inner** quyết định phần lớn hành vi của bốn toán tử.

## 3. Thiết lập cùng một bài toán thời gian

Để so sánh công bằng, mọi toán tử nhận **cùng outer** và cùng định nghĩa inner.

**Outer** phát ba yêu cầu A, B, C rồi hoàn tất:

| Thời điểm tính từ lúc subscribe | Thông báo từ outer |
| --- | --- |
| `t = 0 ms` | `next('A')` |
| `t = 20 ms` | `next('B')` |
| `t = 40 ms` | `next('C')` |
| `t = 50 ms` | `complete()` |

**Mỗi inner**, nếu được subscribe tại thời điểm `t = s`, sẽ:

- Phát `X1` ở `s + 30 ms`.
- Phát `X2` ở `s + 60 ms`.
- `complete` ở `s + 70 ms`.

Trong đó X là A, B hoặc C. Inner không phát lỗi trong tình huống cơ sở.

```text
Outer:       A---B---C-|                  (mốc cách nhau 20 ms)
             0  20  40 50 ms

Inner A:     ---A1--A2|                  nếu subscribe ở t=0
Inner B:         ---B1--B2|              nếu subscribe ở t=20
Inner C:             ---C1--C2|          nếu subscribe ở t=40
```

Các dấu gạch trong hình trên chỉ biểu diễn **tiến trình thời gian**; dùng bảng thời điểm bên dưới để đọc chính xác đến mili giây. Khi thực hành marble với `TestScheduler` ở phần kiểm thử, ta dùng đơn vị **frame ảo** tương đương, không cần đợi thời gian thực.

Nếu tất cả inner được subscribe ngay khi sự kiện tương ứng đến, ta có:

| Inner | Subscribe | `next` 1 | `next` 2 | `complete` |
| --- | --- | --- | --- | --- |
| A | 0 ms | 30 ms | 60 ms | 70 ms |
| B | 20 ms | 50 ms | 80 ms | 90 ms |
| C | 40 ms | 70 ms | 100 ms | 110 ms |

Chính ba yêu cầu chồng lấn này làm lộ rõ khác biệt. Với inner hoàn tất đồng bộ ngay lập tức như `of(1)`, nhiều toán tử có thể cho kết quả trông giống nhau; muốn kiểm tra khả năng xử lý chồng lấn, phải dùng inner kéo dài theo thời gian.

## 4. `switchMap`: ưu tiên yêu cầu mới nhất

Khi outer phát một giá trị mới, `switchMap` **unsubscribe khỏi inner hiện hành** (nếu còn hoạt động), rồi subscribe vào inner được tạo từ giá trị mới.

Timeline:

1. `t=0`: bắt đầu A.
2. `t=20`: B đến; **hủy subscription A** trước khi A kịp phát A1 ở 30 ms; bắt đầu B.
3. `t=40`: C đến; **hủy subscription B** trước khi B kịp phát B1 ở 50 ms; bắt đầu C.
4. `t=70`: C phát C1.
5. `t=100`: C phát C2.
6. `t=110`: C hoàn tất; outer đã complete tại 50 ms, nên đầu ra cũng complete lúc này.

**Kết quả: C1, C2.**

```text
Thời điểm (ms)   0     20    40    50    70    100   110
Outer            A-----B-----C--|
Inner A          [subscribe]--X                     (hủy ở 20)
Inner B                [subscribe]--X               (hủy ở 40)
Inner C                      [subscribe]---C1---C2|
switchMap        -----------------------C1---C2|
```

`X` là vị trí hủy subscription, **không phải error hay complete phát tới observer**. Không có A1 hoặc B1 trong đầu ra vì subscription của chúng bị hủy trước thời điểm phát.

Mã:

```ts
import { switchMap } from 'rxjs';

const result$ = requests$.pipe(
  switchMap(request => runTask$(request))
);
```

**Phù hợp với:** gợi ý tìm kiếm theo từ khóa, xem chi tiết ID mới, lọc server theo lựa chọn hiện hành, hoặc tải dữ liệu mà chỉ **lượt mới nhất** có ý nghĩa.

**Cần cẩn trọng:** unsubscribe khỏi Observable HTTP của `HttpClient` thường làm client hủy request mạng; **không thể suy ra server đã hoàn tác một thao tác ghi**. Không nên dùng `switchMap` để gửi đơn hàng hoặc thanh toán nếu nghiệp vụ đòi hỏi **mọi lệnh được thực thi**.

### 4.1. Hoàn tất của outer không hủy inner đang hoạt động

Trong timeline, outer `complete` tại 50 ms nhưng inner C tiếp tục tới 110 ms. `switchMap` chỉ complete đầu ra sau khi inner hiện hành complete. Điều này khác với việc **hủy toàn bộ subscription đầu ra**: nếu subscriber gọi `unsubscribe()` ở 80 ms, inner C bị hủy ở 80 ms và không còn C2.

## 5. `mergeMap`: xử lý đồng thời mọi yêu cầu

`mergeMap` subscribe vào inner mới ngay khi outer phát giá trị, **không chờ inner trước hoàn tất**. Nếu không hạn chế concurrency, nhiều inner có thể hoạt động song song.

Timeline:

- A bắt đầu ở 0 ms, B ở 20 ms, C ở 40 ms.
- A1 đến ở 30 ms; B1 đến ở 50 ms; A2 đến ở 60 ms.
- C1 đến ở 70 ms; B2 đến ở 80 ms; C2 đến ở 100 ms.
- Đầu ra complete ở 110 ms, sau khi outer đã complete và **tất cả inner đã complete**.

**Kết quả theo thời điểm đến: A1, B1, A2, C1, B2, C2.**

```text
Thời điểm (ms)   0     20    30    40    50    60    70    80    90   100  110
Outer            A-----B-----------C-|
Inner A          [-----------A1----------A2---|]
Inner B                [-------------B1-------------B2---|]
Inner C                              [----------------C1--------------C2---|]
mergeMap         --------------A1----B1----A2----C1----B2---------C2---|
```

Sơ đồ minh họa đường chạy song song; bảng xác định thứ tự sự kiện:

| Giá trị đầu ra | Lúc phát | Inner tạo ra |
| --- | --- | --- |
| A1 | 30 ms | A |
| B1 | 50 ms | B |
| A2 | 60 ms | A |
| C1 | 70 ms | C |
| B2 | 80 ms | B |
| C2 | 100 ms | C |

Mã:

```ts
import { mergeMap } from 'rxjs';

const result$ = requests$.pipe(
  mergeMap(request => runTask$(request))
);
```

**Phù hợp với:** tải nhiều tài nguyên độc lập, gửi nhiều sự kiện telemetry không cần giữ thứ tự, xóa nhiều mục theo ID khi mỗi thao tác có kết quả riêng.

**Rủi ro:** thứ tự đầu ra là **thứ tự inner phát**, không phải thứ tự outer. Nếu mọi response cùng ghi vào một `products` Signal mà không kiểm tra ID/query, response cũ có thể ghi đè response mới. Mặc định nhiều tác vụ có thể chạy đồng thời; với outer nhanh và inner lâu, số subscription đang hoạt động có thể tăng quá mức.

### 5.1. Giới hạn concurrency

`mergeMap` nhận tham số concurrency để giới hạn số inner hoạt động:

```ts
import { mergeMap } from 'rxjs';

// Tối đa ba HTTP request được subscribe cùng lúc:
const results$ = productIds$.pipe(
  mergeMap(
    id => api.loadProduct(id),
    3
  )
);
```

Khi đã đủ ba inner, các giá trị outer tiếp theo chờ đến lúc có vị trí trống. Giới hạn concurrency giúp kiểm soát tài nguyên, nhưng **không bảo đảm đầu ra giữ thứ tự đầu vào**. Nếu nghiệp vụ phải lưu theo thứ tự, `concatMap` thể hiện yêu cầu rõ ràng hơn.

## 6. `concatMap`: xếp hàng và giữ thứ tự xử lý

`concatMap` chỉ subscribe vào **một inner tại một thời điểm**. Nếu outer phát B và C khi A đang chạy, B và C được xếp hàng. Khi A complete, toán tử bắt đầu B; khi B complete, bắt đầu C.

Timeline trên cùng bài toán:

1. A bắt đầu tại 0 ms, phát A1 ở 30 ms, A2 ở 60 ms và complete ở 70 ms.
2. B đã tới ở 20 ms nhưng **chỉ bắt đầu tại 70 ms**. Vì vậy B1 ở 100 ms, B2 ở 130 ms, complete ở 140 ms.
3. C đã tới ở 40 ms nhưng **chỉ bắt đầu tại 140 ms**. C1 ở 170 ms, C2 ở 200 ms, complete ở 210 ms.
4. Outer complete từ 50 ms; toán tử vẫn xử lý hết hàng đợi rồi mới complete đầu ra ở 210 ms.

**Kết quả: A1, A2, B1, B2, C1, C2.**

```text
Outer:         A----B----C--|             (B, C được xếp hàng)
Inner A:       ---A1--A2|                chạy từ 0 đến 70 ms
Inner B:                    ---B1--B2|    chạy từ 70 đến 140 ms
Inner C:                                ---C1--C2| (140 đến 210 ms)
concatMap:     ---A1--A2---B1--B2---C1--C2|
```

Mã:

```ts
import { concatMap } from 'rxjs';

const result$ = requests$.pipe(
  concatMap(request => runTask$(request))
);
```

**Phù hợp với:** lưu bản nháp có phụ thuộc thứ tự, ghi lệnh cập nhật theo hàng đợi, gửi các bước mà thao tác B chỉ nên bắt đầu sau khi A hoàn tất.

**Rủi ro:** nếu outer phát nhanh hơn inner xử lý, hàng đợi tích lũy và gây độ trễ hoặc tăng bộ nhớ. Nếu một inner **không bao giờ complete**, các giá trị đã xếp sau nó không được xử lý. Cần timeout, giới hạn đầu vào hoặc quy tắc nghiệp vụ về việc gộp/thay thế tác vụ.

`concatMap` được xem là trường hợp `mergeMap` có concurrency bằng 1 về hành vi tuần tự cơ bản. Tuy vậy, ý định *giữ thứ tự* được thể hiện rõ nhất khi dùng `concatMap`.

## 7. `exhaustMap`: bỏ qua đầu vào khi đang bận

`exhaustMap` subscribe vào inner cho sự kiện đầu tiên khi **chưa có inner đang hoạt động**. Khi inner ấy còn chạy, mọi giá trị outer mới bị **bỏ qua**; chúng không được xếp hàng để làm sau.

Timeline:

1. `t=0`: A đến khi rảnh, nên A được chạy.
2. `t=20`: B đến khi A đang chạy, nên **bỏ B**.
3. `t=40`: C đến khi A đang chạy, nên **bỏ C**.
4. A phát A1 tại 30 ms và A2 tại 60 ms, complete tại 70 ms.
5. Outer đã complete ở 50 ms, vì vậy đầu ra complete khi A complete tại 70 ms.

**Kết quả: A1, A2.**

```text
Outer:         A----B----C--|
               |    x    x                 (B, C bị bỏ qua)
Inner A:       ---A1--A2|
exhaustMap:    ---A1--A2|
```

Mã:

```ts
import { exhaustMap } from 'rxjs';

const result$ = submitClicks$.pipe(
  exhaustMap(() => api.submitOrder())
);
```

**Phù hợp với:** ngăn double-submit, đăng nhập không muốn mở nhiều request song song, thao tác đồng bộ hóa mà sự kiện bấm lặp trong lúc đang xử lý không có thêm ý nghĩa.

**Rủi ro:** nếu B đại diện cho một **ý định mới hợp lệ** mà vẫn cần thực hiện, `exhaustMap` sẽ làm mất ý định ấy. Nó không “đợi lúc rảnh để xử lý B”, mà bỏ B hoàn toàn. Nếu A không complete, mọi sự kiện tiếp theo có thể bị bỏ mãi. Giao diện nên cho người dùng thấy trạng thái đang xử lý và thời điểm có thể thử lại.

## 8. Một bảng đối chiếu chung cho timeline A/B/C

Tất cả con số dưới đây dựa trên **outer A@0 ms, B@20 ms, C@40 ms, complete@50 ms** và inner phát lần 1 sau 30 ms, lần 2 sau 60 ms, complete sau 70 ms tính từ lúc được subscribe.

| Toán tử | Inner thực sự chạy | Cách xử lý sự kiện mới khi đang bận | Giá trị đầu ra theo thứ tự | Đầu ra complete |
| --- | --- | --- | --- | --- |
| `switchMap` | A, B, C nhưng A và B bị hủy sớm | Hủy inner trước; dùng inner mới | C1@70, C2@100 | 110 ms |
| `mergeMap` | A, B, C đồng thời | Cho cùng chạy | A1@30, B1@50, A2@60, C1@70, B2@80, C2@100 | 110 ms |
| `concatMap` | A rồi B rồi C | Xếp hàng | A1@30, A2@60, B1@100, B2@130, C1@170, C2@200 | 210 ms |
| `exhaustMap` | Chỉ A | Bỏ B và C | A1@30, A2@60 | 70 ms |

```mermaid
flowchart TD
  EVENT["Một sự kiện outer mới đến"] --> ACTIVE{"Inner hiện tại đang chạy?"}
  ACTIVE -- "Không" --> RUN["Bắt đầu inner mới"]
  ACTIVE -- "Có" --> CHOICE{"Chọn chính sách"}
  CHOICE -- "switchMap" --> SWITCH["Hủy inner cũ, chạy inner mới"]
  CHOICE -- "mergeMap" --> MERGE["Chạy thêm inner song song"]
  CHOICE -- "concatMap" --> CONCAT["Đưa sự kiện vào hàng đợi"]
  CHOICE -- "exhaustMap" --> EXHAUST["Bỏ qua sự kiện mới"]
```

Đừng coi các toán tử này là “bốn phiên bản tối ưu hiệu năng” của cùng một việc. Mỗi toán tử **thực hiện chính sách nghiệp vụ khác nhau**. Chọn sai sẽ tạo lỗi đúng đắn ngay cả khi code không ném exception.

## 9. Marble diagram theo quy ước RxJS TestScheduler

Trong một marble diagram:

- `a`, `b`, `c` là giá trị do outer phát.
- `-` là một frame thời gian ảo.
- `|` là thông báo `complete`.
- `#` là thông báo `error`.
- Dấu `^` trong sơ đồ subscription là lúc subscribe; `!` là lúc unsubscribe, **không phải thông báo error hay complete**.

Ta dùng:

```text
outer: a-b-c|
inner: ---x--y|   (mỗi inner có x/y phụ thuộc nhãn a, b, c)
```

Tức là outer phát `a` ở frame 0, `b` ở frame 2, `c` ở frame 4 và complete ở frame 5. Mỗi inner phát lần đầu sau 3 frame, lần hai sau 6 frame và complete sau 7 frame kể từ khi subscribe. Quy đổi **mỗi frame = 10 ms** sẽ ra chính timeline ở mục 3. Trong `TestScheduler.run`, frame là đơn vị thời gian ảo; không cần buộc nó bằng mili giây thực.

### 9.1. Marble đầu ra của bốn toán tử

Các chữ `A` và `B` đứng đầu giá trị như `A1`, `B1` trong bảng dưới đây là nhãn inner. Trong chuỗi marble kiểm thử, ta dùng `x/y/z/u/v/w` để mỗi vị trí chỉ chiếm **một ký tự**.

| Toán tử | Marble đầu ra | Ánh xạ giá trị |
| --- | --- | --- |
| `switchMap` | `-------x--y|` | x=C1, y=C2 |
| `mergeMap` | `---x-yzuv-w|` | x=A1, y=B1, z=A2, u=C1, v=B2, w=C2 |
| `concatMap` | `---x--y---u--v---w--z|` | x=A1, y=A2, u=B1, v=B2, w=C1, z=C2 |
| `exhaustMap` | `---x--y|` | x=A1, y=A2 |

Đọc ví dụ `switchMap`: outer b đến ở frame 2, hủy a trước giá trị a1 tại frame 3; c đến ở frame 4, hủy b trước b1 ở frame 5; inner c phát c1 ở frame 7 và c2 ở frame 10, complete ở frame 11. Nhờ thế chuỗi dự kiến là `-------x--y|`.

Đọc ví dụ `concatMap`: inner a complete ở frame 7, lúc ấy b mới được subscribe; b phát ở frame 10 và 13, complete frame 14; c bắt đầu frame 14, phát ở frame 17 và 20, complete frame 21. Đầu ra có độ dài 22 frame, dài hơn các toán tử khác vì phải chờ hàng đợi.

### 9.2. Kiểm thử cả bốn bằng một kịch bản ảo

```ts
import { TestScheduler } from 'rxjs/testing';
import {
  concatMap,
  exhaustMap,
  mergeMap,
  switchMap
} from 'rxjs';

it('so sánh bốn flattening operator trên cùng timeline', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const outer$ = hot('a-b-c|');

    // Mỗi lần project được gọi tạo một inner lạnh mới.
    const inner = (label: string) =>
      cold('---x--y|', {
        x: label.toUpperCase() + '1',
        y: label.toUpperCase() + '2'
      });

    expectObservable(
      outer$.pipe(switchMap(inner))
    ).toBe('-------x--y|', {
      x: 'C1', y: 'C2'
    });

    expectObservable(
      outer$.pipe(mergeMap(inner))
    ).toBe('---x-yzuv-w|', {
      x: 'A1', y: 'B1', z: 'A2',
      u: 'C1', v: 'B2', w: 'C2'
    });

    expectObservable(
      outer$.pipe(concatMap(inner))
    ).toBe('---x--y---u--v---w--z|', {
      x: 'A1', y: 'A2', u: 'B1',
      v: 'B2', w: 'C1', z: 'C2'
    });

    expectObservable(
      outer$.pipe(exhaustMap(inner))
    ).toBe('---x--y|', {
      x: 'A1', y: 'A2'
    });
  });
});
```

Kiểm thử này đối chiếu **giá trị và thời điểm phát**, bao gồm `complete`. Vì dùng thời gian ảo, test không chờ HTTP thực hay `setTimeout` ngoài kiểm soát. Trong một codebase thực, có thể bổ sung `expectSubscriptions` để kiểm tra điểm subscribe/unsubscribe của từng inner.

## 10. Hủy, complete và lỗi: các bẫy chung

### 10.1. `switchMap` unsubscribe nhưng không đảm bảo rollback

Nếu inner là `HttpClient.get`, unsubscribe thường làm client hủy request đang chờ và ngăn response cũ đi vào subscriber. Nhưng nếu inner gửi lệnh ghi, server có thể đã bắt đầu xử lý dù client ngừng lắng nghe. Vì vậy:

- “Chỉ nhận kết quả mới nhất” là yêu cầu thích hợp cho `switchMap`.
- “Mọi yêu cầu phải được lưu” cần chiến lược như `concatMap` hoặc `mergeMap` với xác nhận và xử lý thứ tự phù hợp.
- “Chỉ chấp nhận cú bấm đầu khi đang xử lý” thường phù hợp với `exhaustMap`.

Không chọn toán tử dựa trên cảm giác nhanh hay chậm; phải dựa trên quyền **hủy / giữ / xếp hàng / bỏ qua** mỗi ý định.

### 10.2. Nguồn ngoài complete không lập tức complete đầu ra

Trong timeline, outer complete ở 50 ms. Khi đó:

- `switchMap` chờ inner C hoàn tất ở 110 ms.
- `mergeMap` chờ tất cả inner còn hoạt động hoàn tất ở 110 ms.
- `concatMap` xử lý hết B, C đang xếp hàng tới 210 ms.
- `exhaustMap` chờ A hoàn tất ở 70 ms.

Nếu outer không bao giờ complete, đầu ra thông thường cũng không tự complete chỉ vì một inner xong. Nếu outer `error` không được bắt, các chuỗi sẽ lỗi và dọn inner đang chạy; nếu một inner lỗi không được bắt, lỗi đó cũng thường kết thúc toàn bộ pipeline.

### 10.3. Đặt `catchError` bên trong inner để không mất sự kiện mới

Ví dụ input tìm kiếm:

```ts
import { catchError, of, switchMap } from 'rxjs';

// Cách thường dùng: một request lỗi không làm ngừng nghe query mới.
const results$ = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      catchError(() => of([]))
    )
  )
);
```

Nếu đặt `catchError` **bên ngoài `switchMap`** và trả về `of([])`, một lỗi HTTP sẽ khiến toàn bộ chuỗi được thay bằng Observable phát `[]` rồi complete. Subscription đó không còn nghe query tiếp theo.

Chú ý `of([])` chỉ là ví dụ cơ chế; trong ứng dụng, trả về trạng thái `{kind: 'error'}` sẽ phân biệt lỗi mạng với tìm kiếm thành công nhưng không có kết quả.

Cùng quy tắc này áp dụng cho `mergeMap`, `concatMap` và `exhaustMap`: nếu muốn outer tiếp tục xử lý action sau một lỗi inner, hãy định nghĩa nhánh lỗi ở phạm vi inner, thay vì để lỗi phá hủy cả outer pipeline.

### 10.4. `finalize` chạy khi inner bị hủy

```ts
import { finalize, switchMap } from 'rxjs';

const results$ = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      finalize(() => console.debug('Đóng lượt:', query))
    )
  )
);
```

`finalize` chạy khi inner `complete`, `error` **hoặc bị unsubscribe**. Log “đóng lượt” không chứng minh request thành công. Với `switchMap`, request cũ bị hủy cũng chạy `finalize`; đừng dùng callback này để đánh dấu `success` của giao diện.

### 10.5. Hủy ở đúng phía sau flattening operator

Khi subscribe thủ công trong Angular component:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { switchMap } from 'rxjs';

// Đoạn đặt trong component có api, query$ và handleResult:
private readonly destroyRef = inject(DestroyRef);

this.query$.pipe(
  switchMap(query => this.api.search(query)),
  takeUntilDestroyed(this.destroyRef)
).subscribe(result => this.handleResult(result));
```

Đặt `takeUntilDestroyed` **sau** toán tử flattening giúp hủy cả outer subscription và inner đang hoạt động khi component bị hủy. Nếu đặt trước `switchMap`, việc outer complete do destroy có thể khiến `switchMap` tiếp tục chờ inner hiện tại. `AsyncPipe` hoặc `toSignal` có cơ chế quản lý subscription theo vòng đời Angular phù hợp và thường tránh cần subscribe thủ công để hiển thị dữ liệu.

### 10.6. Sự kiện quá nhanh và inner đồng bộ

Các ví dụ timeline dùng inner bất đồng bộ. Nếu tạo inner bằng `of(value)`, inner thường phát và complete **đồng bộ ngay** trước khi outer phát giá trị tiếp theo; cả `concatMap` và `exhaustMap` có thể xử lý A, B, C vì không còn inner bận lúc B/C đến. Khi kiểm thử chính sách cạnh tranh, phải cố ý tạo **khoảng thời gian inner còn hoạt động**.

Một inner **không bao giờ complete** cũng tác động khác nhau:

| Toán tử | Inner A không complete, outer tiếp tục phát B, C |
| --- | --- |
| `switchMap` | B hủy A; C hủy B, nên vẫn có thể tiến sang lượt mới |
| `mergeMap` | A vẫn chiếm một subscription; B/C cũng có thể chạy, nguy cơ tích tụ |
| `concatMap` | B/C chờ mãi phía sau A |
| `exhaustMap` | B/C bị bỏ vì A luôn chiếm quyền xử lý |

Không nên giả định mọi API hoặc WebSocket chắc chắn complete. Với tác vụ cần kết thúc, định nghĩa terminal event, timeout và cơ chế dọn nguồn rõ ràng.

## 11. Angular: bốn bài toán và bốn lựa chọn

### 11.1. `switchMap` cho tìm kiếm theo từ khóa

Trang tìm khóa học cần request của **từ khóa mới nhất**; khi từ khóa đổi, request cũ không còn dùng để cập nhật UI.

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; items: readonly Course[] }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="queryControl" aria-label="Tìm khóa học" />
    @if (state().kind === 'loading') {
      <p>Đang tìm kiếm...</p>
    } @else if (state().kind === 'error') {
      <p>Không thể tìm kiếm.</p>
    } @else if (state().kind === 'success') {
      <p>Đã nhận kết quả.</p>
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', { nonNullable: true });

  readonly state = toSignal(
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      map(query => query.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<SearchState>({ kind: 'idle' });
        }

        return this.http.get<Course[]>('/api/courses', {
          params: { q: query }
        }).pipe(
          map(items => ({ kind: 'success', items } as const)),
          startWith({ kind: 'loading' } as const),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              message: 'Không thể tìm kiếm'
            })
          )
        );
      })
    ),
    { initialValue: { kind: 'idle' } as SearchState }
  );
}
```

Ở đây `switchMap` bảo đảm kết quả query cũ không đi qua pipeline sau khi query mới đến. `catchError` trong inner giúp input tiếp tục hoạt động sau một lỗi. `toSignal` quản lý subscription theo vòng đời injection context; `state` là một Signal mà template có thể đọc. Thành công với danh sách `[]` là `success([])`, không bị nhầm thành “chưa tải”.

### 11.2. `concatMap` cho lưu bản nháp theo thứ tự

Một form cho phép lưu nhiều phiên bản bản nháp; nếu server cần tiếp nhận **mọi phiên bản theo đúng thứ tự**, phải giữ hàng đợi:

```ts
import {
  catchError,
  concatMap,
  debounceTime,
  map,
  of
} from 'rxjs';

interface Draft {
  title: string;
  body: string;
}

type SaveOutcome =
  | { kind: 'saved'; draft: Draft }
  | { kind: 'failed'; draft: Draft };

const saveOutcomes$ = form.valueChanges.pipe(
  debounceTime(500),
  map(() => ({
    title: form.controls.title.value,
    body: form.controls.body.value
  } as Draft)),
  concatMap(draft =>
    api.saveDraft(draft).pipe(
      map(() => ({ kind: 'saved', draft } as const)),
      catchError(() =>
        of({ kind: 'failed', draft } as const)
      )
    )
  )
);
```

`concatMap` chỉ bắt đầu lưu bản tiếp theo sau khi bản hiện tại hoàn tất. `catchError` biến lỗi thành kết quả cụ thể để các bản sau vẫn có thể được xử lý; **chính sách retry hay dừng hàng đợi khi lỗi** phải do nghiệp vụ quyết định. Trong một sản phẩm, cần cân nhắc debounce, kích thước hàng đợi và việc có thật sự cần lưu mọi phiên bản trung gian không. Nếu chỉ cần bản mới nhất, dùng kiến trúc khác thay vì tự động xếp vô hạn.

### 11.3. `exhaustMap` ngăn gửi biểu mẫu trùng

Ví dụ một nút “Gửi yêu cầu” chỉ nên chấp nhận cú bấm đầu khi HTTP đang chạy:

```ts
import {
  catchError,
  exhaustMap,
  map,
  of,
  startWith,
  Subject
} from 'rxjs';

type SubmitState =
  | { kind: 'submitting' }
  | { kind: 'success'; id: string }
  | { kind: 'error'; message: string };

readonly submitClicks$ = new Subject<void>();

readonly submitState$ = this.submitClicks$.pipe(
  exhaustMap(() =>
    this.api.submit(this.form.getRawValue()).pipe(
      map(response => ({
        kind: 'success' as const,
        id: response.id
      })),
      catchError(() =>
        of<SubmitState>({
          kind: 'error',
          message: 'Không thể gửi yêu cầu'
        })
      ),
      startWith({ kind: 'submitting' } as const)
    )
  )
);

onSubmit(): void {
  this.submitClicks$.next();
}
```

Đoạn này nằm trong component có `api` và `form` tương ứng; UI có thể dùng `toSignal(submitState$, {initialValue: ...})` hoặc `AsyncPipe` để nhận trạng thái. Khi một request đang chạy, lần bấm tiếp theo bị `exhaustMap` bỏ qua. Sau khi inner hoàn tất (thành công hoặc lỗi đã chuyển thành trạng thái), sự kiện bấm mới có thể được nhận.

Nếu nghiệp vụ yêu cầu **người dùng bấm sau phải được xử lý**, `exhaustMap` không phù hợp. Chỉ dùng chống double-submit khi việc bỏ các cú bấm chồng lấn là chính sách đã định.

### 11.4. `mergeMap` cho các thao tác độc lập

Trong một danh sách, người dùng có thể xóa các mục độc lập. Mỗi kết quả mang ID riêng để state biết thao tác nào thành công:

```ts
import {
  catchError,
  mergeMap,
  map,
  of
} from 'rxjs';

interface DeleteRequest {
  id: string;
}

type DeleteResult =
  | { kind: 'deleted'; id: string }
  | { kind: 'failed'; id: string };

const deleteResults$ = deleteRequests$.pipe(
  mergeMap(
    ({ id }: DeleteRequest) =>
      api.deleteById(id).pipe(
        map(() => ({ kind: 'deleted', id } as const)),
        catchError(() =>
          of({ kind: 'failed', id } as const)
        )
      ),
    3
  )
);
```

Giới hạn ba inner hoạt động cùng lúc giúp kiểm soát tải. Thứ tự kết quả có thể khác thứ tự người dùng bấm; nhờ mang `id`, mỗi kết quả vẫn cập nhật đúng mục. Nếu các thao tác không độc lập hoặc phải giữ thứ tự, chọn `concatMap` hoặc một protocol phối hợp khác.

## 12. NgRx Effects: chọn toán tử theo ý nghĩa action

NgRx Effects thường có cấu trúc: lắng nghe `Actions` → lọc loại action bằng `ofType` → tạo inner HTTP → ánh xạ response thành action thành công/thất bại. Chính toán tử flattening quyết định chính sách xử lý khi nhiều action tới gần nhau.

| Nghiệp vụ trong effect | Toán tử thường phù hợp | Giải thích |
| --- | --- | --- |
| `searchRequested`, chỉ hiển thị truy vấn mới nhất | `switchMap` | Thay thế request cũ |
| `saveDraftRequested`, cần giữ các lần ghi theo thứ tự | `concatMap` | Đưa action vào hàng đợi |
| `loadIndependentItemRequested` cho nhiều ID | `mergeMap` | Chạy song song và trả action kết quả theo ID |
| `submitRequested`, không nhận cú gửi trùng đang chờ | `exhaustMap` | Bỏ action trùng khi có request đang hoạt động |

Ví dụ effect tìm kiếm sử dụng `switchMap`:

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';

@Injectable()
export class SearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(SearchApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(SearchActions.searchRequested),
      switchMap(({ query }) =>
        this.api.search(query).pipe(
          map(items =>
            SearchActions.searchSucceeded({ query, items })
          ),
          catchError(() =>
            of(SearchActions.searchFailed({
              query,
              message: 'Không thể tải dữ liệu'
            }))
          )
        )
      )
    )
  );
}
```

Giả định `SearchActions` và `SearchApi` đã được định nghĩa với payload/kiểu phù hợp. Reducer nên xử lý action tương ứng, còn selector dẫn xuất state phục vụ UI; không dispatch lại `searchRequested` vô điều kiện từ một effect thành công.

Nếu dùng `mergeMap` cho nhiều request tìm kiếm và mọi action thành công đều ghi vào **cùng một danh sách**, kết quả cũ đến muộn có thể ghi đè kết quả mới. Có thể thêm `requestId`/khóa truy vấn để reducer từ chối kết quả không còn hiệu lực, nhưng khi chỉ cần kết quả mới nhất, `switchMap` thường biểu đạt bài toán rõ nhất.

## 13. Thực hành đọc marble: tự dự đoán trước khi xem lời giải

Cho outer phát các sự kiện:

| Thời điểm | Sự kiện |
| --- | --- |
| 0 ms | A |
| 10 ms | B |
| 80 ms | C |
| 90 ms | outer complete |

Mỗi inner **khi được subscribe** phát một giá trị X tại **40 ms sau subscribe**, rồi complete **50 ms sau subscribe**. Không có lỗi. Hãy trả lời:

1. Inner nào được subscribe và inner nào bị hủy, xếp hàng hoặc bỏ qua với từng toán tử?
2. Dãy kết quả và thời điểm phát chính xác của `switchMap`, `mergeMap`, `concatMap`, `exhaustMap`?
3. Đầu ra của mỗi toán tử complete tại thời điểm nào?
4. Nếu A là một request ghi đơn hàng, tại sao việc `switchMap` hủy subscription A ở 10 ms **không chứng minh** server chưa ghi?
5. Nếu C là lệnh hợp lệ bắt buộc phải thực hiện, tại sao `exhaustMap` có thể không phù hợp tùy thời điểm A kết thúc?

**Hãy tự giải trước khi mở phần đối chiếu.**

<details>
<summary>Tự đối chiếu và giải thích</summary>

Inner A bắt đầu tại 0 ms, dự kiến phát A1 ở 40 ms và complete ở 50 ms. Nếu B được subscribe ở 10 ms, B1 ở 50 ms và complete ở 60 ms. Nếu C được subscribe ngay ở 80 ms, C1 ở 120 ms và complete ở 130 ms.

| Toán tử | Diễn biến | Kết quả | Đầu ra complete |
| --- | --- | --- | --- |
| `switchMap` | A bắt đầu 0; B đến 10 hủy A; B hoàn tất 60; C bắt đầu 80 | B1@50, C1@120 | 130 ms |
| `mergeMap` | A@0, B@10 và C@80 cùng được nhận | A1@40, B1@50, C1@120 | 130 ms |
| `concatMap` | A bắt đầu 0, complete 50; B được xếp hàng, chạy 50→100; C đã đến 80, chạy 100→150 | A1@40, B1@90, C1@140 | 150 ms |
| `exhaustMap` | B bị bỏ khi A chạy; A complete 50; C đến 80 khi đã rảnh nên được nhận | A1@40, C1@120 | 130 ms |

`switchMap` có thể cho cả B và C vì B hoàn tất ở 60 ms trước khi C đến 80 ms. `exhaustMap` **không khóa vĩnh viễn sau A**: khi inner A đã complete, nó có thể nhận sự kiện C. `concatMap` vẫn giữ thứ tự A→B→C và tạo độ trễ cho các yêu cầu phía sau.

Nếu A là thao tác ghi, server có thể đã bắt đầu xử lý trước khi client unsubscribe. Một chính sách nghiệp vụ đòi mọi lệnh hoàn tất cần cơ chế ghi tin cậy và chiến lược flattening phù hợp.

</details>

## 14. Checklist review và kiểm thử chuyển đổi trạng thái

Khi đọc code có `switchMap`, `mergeMap`, `concatMap` hoặc `exhaustMap`, tự kiểm tra:

- Outer phát sự kiện gì và tần suất bao nhiêu? Inner phát giá trị sau bao lâu và có đảm bảo `complete` không?
- Sự kiện mới đến khi inner đang chạy thì nghiệp vụ muốn **thay thế, chạy song song, xếp hàng hay bỏ qua**?
- Inner bị hủy có đang làm thao tác ghi không? Hủy client có làm phát sinh trạng thái server không nhất quán?
- Với `mergeMap`, các kết quả có khóa/ID tương ứng để tránh ghi sai state không? Có cần giới hạn concurrency?
- Với `concatMap`, hàng đợi có thể dài không? Nếu một inner không complete thì hàng đợi xử lý thế nào?
- Với `exhaustMap`, UI có thông báo đang bận? Sự kiện bị bỏ có thật sự không cần thực hiện sau đó?
- `catchError` ở đúng phạm vi inner để một lỗi không chấm dứt luồng input/action phía ngoài chưa?
- `takeUntilDestroyed` hoặc cơ chế quản lý subscription nằm sau flattening để dọn inner khi component destroy chưa?
- `finalize` có bị hiểu nhầm thành thành công nghiệp vụ không? Có phân biệt completion và unsubscribe không?
- Có kiểm thử **marble với sự kiện chồng lấn**, thứ tự response đảo ngược, outer complete trước inner, error, timeout và hủy không?
- Nếu dùng `toSignal` hoặc NgRx selector, kết quả đã được đưa vào state theo đúng khóa/truy vấn hiện hành chưa?

**Ghi nhớ:** bốn toán tử không chỉ khác cú pháp. `switchMap` **thay** inner cũ, `mergeMap` **chạy cùng lúc**, `concatMap` **xếp hàng**, còn `exhaustMap` **bỏ qua khi bận**. Nhìn vào timeline để chọn chính sách phù hợp với quyền cập nhật trạng thái và vòng đời bất đồng bộ của Angular; dùng marble diagram để chứng minh lựa chọn đó trước khi đưa vào giao diện thật.
