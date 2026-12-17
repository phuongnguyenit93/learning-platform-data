# Đọc marble diagram cho next, error, complete và subscription

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**: kết hợp dữ liệu đồng bộ, bất đồng bộ, quản lý đăng ký/hủy, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chương **Kiểm thử RxJS** cung cấp công cụ để chứng minh hành vi theo thời gian thay vì dựa vào việc chờ bằng `setTimeout`.

Bài này tập trung đúng đề mục **“Đọc marble diagram cho next, error, complete và subscription”**. Bạn sẽ học cách chuyển một chuỗi ký hiệu ngắn thành **những sự kiện thực sự xảy ra trên dòng thời gian**, rồi dùng `TestScheduler` để kiểm tra cả emissions lẫn subscription.

Sau bài, bạn có thể:

1. Đọc chính xác **next**, **error**, **complete** và **subscribe/unsubscribe** trên marble diagram.
2. Phân biệt `|` với `!`: hoàn tất Observable và hủy một subscription **không phải** cùng một hành động.
3. Tính vị trí từng sự kiện theo **frame ảo** trong `TestScheduler.run(...)`.
4. Hiểu ý nghĩa của `-`, ký tự giá trị, `()`, `#`, `^`, `!` và `10ms`.
5. Giải thích khác biệt giữa **cold Observable** và **hot Observable** khi subscribe muộn.
6. Viết Jasmine test với `cold`, `hot`, `expectObservable(...).toBe(...)` và `expectSubscriptions(...).toBe(...)`.
7. Kiểm tra một source bị unsubscribe sớm do `take`, `switchMap` hoặc teardown.
8. Đọc các trường hợp **emit nhiều giá trị cùng frame**, lỗi được bắt bằng `catchError`, và lần thử lại bằng `retry`.
9. Tránh lỗi đếm thời gian thường gặp khi dùng group `(ab|)` hoặc time progression `9ms`.
10. Phân biệt **marble test RxJS** với `fakeAsync`/HTTP test Angular, chọn đúng công cụ và làm bài tập tự đối chiếu.

> **Câu hỏi cần trả lời trước mọi marble test:** Observable **phát gì**, **phát lúc nào**, **kết thúc thế nào** và **được subscribe từ lúc nào đến lúc nào**? Nếu chỉ nhìn các giá trị `next` mà bỏ qua completion/error/unsubscription, bạn chưa kiểm thử đầy đủ luồng reactive.

## 1. Tại sao cần đọc marble diagram?

Giả sử một ô tìm kiếm nhận ba query theo thời gian:

```text
time ───────────────────────────────────►

query:    "a"      "an"           "angular"
HTTP:     A ─────────×
                    AN ─────────×
                                   ANG ───✓
UI:                                hiển thị ANG
```

Với `switchMap`, request A và AN có thể bị hủy khi query mới xuất hiện. Nếu test chỉ kiểm tra kết quả cuối, ta có thể bỏ lỡ vấn đề: **HTTP cũ vẫn còn subscription**, gây thêm request, leak hoặc kết quả lỗi thời.

Marble diagram mã hóa các thời điểm và sự kiện để ta viết:

```text
input:       -a---b------|
inner A:       ------x|
inner B:           --y|
output:      -------y----|
subscription A: -^---!
subscription B: -----^--!
```

Hãy đọc theo thứ tự: input A ở frame 1, B ở frame 5; inner A chưa phát x thì đã bị hủy ở frame 5; inner B phát y ở frame 7; output chỉ có y. **Một assert riêng về subscription** chứng minh tính chất hủy mà assert output không nói hết.

### 1.1. Marble test giúp gì cho Angular?

- Kiểm tra `debounceTime` của input tìm kiếm.
- Chứng minh `switchMap` bỏ request cũ khi filter/router param thay đổi.
- Kiểm tra `concatMap` xếp hàng lệnh theo thứ tự.
- Chứng minh `catchError` không làm outer stream chết.
- Xác nhận `take`, `takeUntil` hoặc một teardown thực sự **unsubscribe**.
- Kiểm tra `retry` chỉ subscribe lại trong giới hạn.
- Chứng minh nguồn **không complete** trong một khoảng quan sát định trước.

Marble test **không** tự thay thế việc kiểm tra `HttpClient`, DOM, NgRx reducer hay Signals. Nó phù hợp nhất với **logic RxJS theo thời gian** có thể tách ra thành các Observable thuần.

### 1.2. Một marble là thông báo, không phải hình ảnh trang trí

Bốn trường hợp phải phân biệt:

```text
--a--b--|    Phát a, phát b, rồi COMPLETE.

--a--b--#    Phát a, phát b, rồi ERROR.

--a--b---    Phát a, phát b; CHƯA CÓ terminal event
             được mô tả trong khoảng quan sát.

^----!       SUBSCRIBE ở đầu, UNSUBSCRIBE ở vị trí !.
             Đây là timeline của subscription, không phải dữ liệu.
```

**Một Observable có thể phát nhiều next nhưng chỉ kết thúc tối đa một lần bằng complete hoặc error.** Một subscription có thể bị hủy trước khi Observable tự phát terminal event.

## 2. Bảng ký hiệu marble cần ghi nhớ

| Ký hiệu | Ý nghĩa | Có phải thông báo được phát? |
| --- | --- | --- |
| `-` | Một frame thời gian không có notification trong chuỗi | Không |
| `a`, `b`, `1`… | `next(value)`, giá trị lấy theo bảng `values` nếu có | **Có: next** |
| `|` | `complete` | **Có: complete** |
| `#` | `error(error)` | **Có: error** |
| `(ab)` | Phát `a` và `b` **trong cùng một frame** | Có, hai next |
| `(a|)` | Phát `a` rồi complete **cùng frame** | Có, next và complete |
| `(a#)` | Phát `a` rồi error **cùng frame** | Có, next và error |
| `^` | Điểm bắt đầu subscription/điểm tham chiếu trên hot marble | **Không** |
| `!` | Điểm hủy subscription | **Không** |
| `10ms`, `1s` | Cú pháp time progression trong `run` mode | Không |
| Khoảng trắng | Dùng để bố trí code/giữa token thời gian trong cú pháp phù hợp | Không, xem lưu ý |

**Lưu ý:** một ký tự `a` chỉ là **nhãn**. Nó không tự có nghĩa là chuỗi `"a"` hay object cụ thể. Giá trị thật có thể đến từ mapping:

```ts
const values = {
  a: { id: 'C101', title: 'Angular' },
  b: { id: 'C202', title: 'RxJS' }
};
```

### 2.1. `a` biểu diễn `next`

```text
-a--b|
```

Trong `TestScheduler.run`, bắt đầu tại frame 0:

| Frame | Sự kiện |
| ---: | --- |
| 0 | `-`: chưa có notification |
| 1 | `next(a)` |
| 2 | `-`: không có |
| 3 | `-`: không có |
| 4 | `next(b)` |
| 5 | `complete()` |

Khi biểu diễn bằng object `values`, cùng nhãn `a` sẽ ánh xạ tới **cùng giá trị mapping** mỗi lần nó xuất hiện.

### 2.2. `|` là complete

```text
--a--|
```

Phát `a` tại frame 2, rồi `complete` tại frame 5. **Complete không phải một giá trị**; `map` không được gọi thêm một lần với `undefined` khi Observable complete.

Một nguồn hoàn tất không phát thêm next sau đó. Nếu có subscription, nó cũng kết thúc khi Observable complete.

### 2.3. `#` là error

```text
--a--#
```

Phát `a` ở frame 2, rồi `error` ở frame 5. Lỗi là **terminal notification**, không đồng thời có complete trong cùng một subscription.

Khi viết test, hãy truyền explicit error object để rõ giá trị cần so:

```ts
const failure = new Error('HTTP 503');

const source$ = cold(
  '--a--#',
  { a: 'partial' },
  failure
);

expectObservable(source$).toBe(
  '--a--#',
  { a: 'partial' },
  failure
);
```

`cold` và `expectObservable` ở đây là helpers bên trong `scheduler.run(...)`, chưa phải các function global trong file test. Ví dụ test hoàn chỉnh ở mục 8.

### 2.4. Không có `|` hoặc `#` nghĩa là gì?

```text
-a--b---
```

Diagram này **không nói nguồn đã complete**. Nó chỉ mô tả những notifications trong vùng thời gian viết ra; nếu Observable không complete, subscription có thể tiếp tục sau frame cuối hoặc cho đến khi được hủy.

Đối với test của nguồn sống mãi như `interval`, bạn nên có **ranh giới quan sát/unsubscribe** hoặc giới hạn bằng `take`. Không để scheduler chạy một nguồn vô hạn mà không có điều kiện kết thúc.

## 3. Phân biệt notification diagram và subscription diagram

Hai chuỗi có vai trò khác nhau:

```text
Source notifications:   --a-b|
Subscription lifetime:  ^----!
```

Dòng đầu mô tả:

- `next(a)` frame 2.
- `next(b)` frame 4.
- `complete` frame 5.

Dòng dưới mô tả:

- `^`: subscribe frame 0.
- `!`: kết thúc subscription ở frame 5, do nguồn complete.

`^` và `!` **không** phải dữ liệu emitted bởi Observable. Chúng dành cho **mốc vòng đời subscribe/unsubscribe** (và `^` còn dùng làm tham chiếu trong định nghĩa hot marble).

### 3.1. Ba cách một subscription kết thúc

| Tình huống | Observable thấy gì? | Subscription ra sao? |
| --- | --- | --- |
| Source phát `complete` | Observer nhận complete | Subscription kết thúc |
| Source phát `error` | Observer nhận error | Subscription kết thúc |
| Consumer gọi `unsubscribe` | Không có terminal notification bắt buộc | Subscription kết thúc |

Người mới học thường nghĩ một `unsubscribe` sẽ khiến Observable gọi `complete`. Điều đó **không đúng**.

### 3.2. Ví dụ hủy trước khi có event kế tiếp

```text
source:        -a-b-c-d|
subscription:  ^---!
observed:      -a-b
```

Giải thích:

- Source có `a` ở frame 1, `b` ở frame 3.
- Consumer unsubscribe ở frame 4.
- `c` ở frame 5 và `d` ở frame 7 **không đến observer này**.
- Observer **không nhận complete** chỉ vì consumer unsubscribe.

Đây là lý do khi dùng `expectObservable(source$, subscriptionMarbles)`, expected có thể **không có `|`** nếu ta hủy trước khi source complete.

### 3.3. Thế nào là subscription marble hợp lệ?

Thông dụng:

```text
^----!        Subscribe frame 0, unsubscribe frame 5.
---^--!       Subscribe frame 3, unsubscribe frame 6.
--^-----!     Subscribe frame 2, unsubscribe frame 8.
```

Trong `TestScheduler.run`, mỗi dấu `-` thể hiện một frame. Không chép `!` vào expected observable output để “mô tả complete”.

### 3.4. `expectSubscriptions` khác `expectObservable`

- `expectObservable(result$).toBe(...)`: kiểm tra **những thông báo result$ thực sự phát** và thời điểm tương ứng.
- `expectSubscriptions(source$.subscriptions).toBe(...)`: kiểm tra **thời điểm source được subscribe và unsubscribe**.

Một test `switchMap` thường cần **cả hai**: output đúng **và** request cũ được hủy đúng.

## 4. Đọc timeline bằng frame ảo

Trong `TestScheduler.run` của RxJS, đơn vị thời gian mặc định là **một virtual frame tương ứng 1 ms**. `-` tiến một frame; ký tự emission/terminal cũng chiếm vị trí theo parser marble.

Ví dụ:

```text
source: -a--b-|
frame:   1  4 6
event:   a  b complete
```

Đếm theo chỉ số ký tự bắt đầu từ 0:

| Ký tự | Chỉ số frame | Hành vi |
| --- | ---: | --- |
| `-` | 0 | Không phát |
| `a` | 1 | Next a |
| `-` | 2 | Không phát |
| `-` | 3 | Không phát |
| `b` | 4 | Next b |
| `-` | 5 | Không phát |
| `|` | 6 | Complete |

Những thời điểm này **không phụ thuộc CPU nhanh/chậm**, vì `TestScheduler` dùng virtual time.

### 4.1. `run` mode khác legacy manual mode

Trong các test legacy không dùng `run`, RxJS `TestScheduler` từng dùng hệ số mặc định **10 ms/frame**. `run` mode dùng **1 ms/frame** và có hỗ trợ time progression như `5ms`, `1s`.

Không trộn hai hệ quy chiếu trong cùng lời giải:

```ts
const scheduler = new TestScheduler(
  (actual, expected) => expect(actual).toEqual(expected)
);

scheduler.run(({ cold, expectObservable }) => {
  const source$ = cold('-a|');
  expectObservable(source$).toBe('-a|');
});
```

Đoạn trong `run` dùng hệ frame của `run`. Đừng tự nhân 10 chỉ vì đọc một bài hướng dẫn TestScheduler đời cũ.

### 4.2. “Cùng frame” khác “cùng giá trị”

```text
(ab)       Hai next liên tiếp trong cùng virtual frame.
a-b        Hai next cách nhau hai frame (a tại 0, b tại 2).
aa         Hai next đều có giá trị a nhưng ở hai frame khác nhau.
```

Nếu hai emissions có cùng object tham chiếu `a`, đó vẫn là **hai lần next**. Marble assertion so cả số sự kiện và thời điểm, không chỉ so deep equality của giá trị cuối.

## 5. Nhóm `( ... )`: nhiều notification cùng một frame

RxJS Observable có thể phát đồng bộ nhiều giá trị trước khi trở về event loop:

```ts
of(1, 2, 3)
```

Với cold Observable được subscribe tại frame 0, cách biểu diễn trực quan:

```text
(abc|)
```

Tất cả `next(1)`, `next(2)`, `next(3)` và complete xảy ra **cùng frame 0**, theo thứ tự đã viết.

### 5.1. Ví dụ trong `TestScheduler.run`

```ts
import { of } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('of phát hai next và complete đồng bộ', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({ expectObservable }) => {
    const result$ = of('A', 'B');

    expectObservable(result$).toBe(
      '(ab|)',
      { a: 'A', b: 'B' }
    );
  });
});
```

**Điều cần đọc:** dấu ngoặc nói **cùng frame**, không có nghĩa `of` phát một array `['A','B']`. Đây vẫn là **hai next notifications** rồi complete.

### 5.2. Nhóm ở frame sau

```text
--(ab|)
```

Tại frame 2, observable lần lượt `next(a)`, `next(b)`, `complete`.

Thực tế:

```ts
const source$ = cold(
  '--(ab|)',
  { a: 10, b: 20 }
);
```

Tại t2, observer sẽ được callback `next(10)`, `next(20)`, rồi `complete()` trong **cùng virtual tick**.

### 5.3. Cẩn thận đếm sau một group

Trong parser marble, các ký tự **`(`, `)` và nội dung group** vẫn có ảnh hưởng đến vị trí ký tự ở phần còn lại của chuỗi, dù notifications bên trong nhóm được phát cùng frame. Không nên đếm phần sau `(ab)` như thể cả nhóm chỉ chiếm một dấu `-`.

Khuyến nghị khi mới học:

- Đặt group terminal như `(ab|)` ở cuối chuỗi khi có thể.
- Nếu còn sự kiện phía sau, dùng một phép tính frame cụ thể và kiểm thử xác nhận; không nhẩm dựa vào độ rộng thị giác.
- Dùng time progression `10ms` cho khoảng thời gian dài, nhưng vẫn phải hiểu một ký tự next/group cũng tiêu thụ vị trí frame khi parser đi tiếp.

### 5.4. Lỗi và next cùng frame

```text
(a#)
```

Một observable có thể gọi `next(a)` rồi `error` ngay trong cùng một stack, tương tự một luồng validation phát partial rồi báo lỗi. Không được viết thêm `|` sau `#`: error và complete là terminal alternatives.

## 6. Time progression `10ms` và phép tính thời gian

Trong `TestScheduler.run`, có thể viết literal thời gian như `10ms`, `1s`, `2m` nếu token được ngăn đúng bằng khoảng trắng.

```ts
scheduler.run(({ cold, expectObservable }) => {
  const source$ = cold('a 9ms b|');

  expectObservable(source$).toBe('a 9ms b|');
});
```

Đọc:

- `a` ở frame 0.
- Ký tự `a` tiến parser một frame.
- `9ms` tiến thêm 9 frame.
- `b` ở frame **10**.
- `|` ở frame **11** (ngay vị trí sau ký tự b).

Đây là lý do `'a 10ms b'` **không** nhất thiết là hai next cách nhau đúng 10 ms: phải tính cả frame của ký tự `a`.

### 6.1. Bảng so sánh

| Marble | Thời điểm `a` | Thời điểm `b` | Thời điểm complete |
| --- | ---: | ---: | ---: |
| `a-b|` | 0 | 2 | 3 |
| `-a-b|` | 1 | 3 | 4 |
| `a 9ms b|` | 0 | 10 | 11 |
| `--a 9ms b|` | 2 | 12 | 13 |
| `(ab|)` | 0 | 0 | 0 |

Các số trên dùng **`run` mode**. Trong một test khác dùng manual scheduler khác chế độ, cần đọc lại `frameTimeFactor` của nó.

### 6.2. Khoảng trắng không thay thế `-`

```text
'a 9ms b|'
```

Đây là một **time progression token** đặc biệt. Đừng viết một chuỗi có nhiều khoảng trắng rồi mặc định chúng tương đương từng dấu `-` trong mọi API/mode. Dùng dấu `-` để trình bày khoảng ngắn; dùng token thời gian với khoảng trắng đúng cú pháp để trình bày khoảng dài.

### 6.3. Không cần chờ 10 giây thật

```ts
scheduler.run(({ cold, expectObservable }) => {
  const source$ = cold('a 10s b|');
  expectObservable(source$).toBe('a 10s b|');
});
```

TestScheduler xử lý **thời gian ảo**, không khiến test ngủ 10 giây thật. Đây là lợi thế của marble tests cho `debounceTime`, `delay`, `timeout` và `retry`.

## 7. Cold Observable: subscribe ở lúc nào thì timeline bắt đầu lúc đó

Một **cold Observable** thường tạo chuỗi thực thi riêng cho từng subscriber. HTTP `HttpClient.get(...)` cũng thường là cold: nếu chưa subscribe thì request chưa thực sự được thực thi.

```ts
const source$ = cold('--a|', { a: 'C101' });
```

Nếu subscribe tại frame 0:

```text
subscription: ^--!
source:       --a|
absolute:       a ở frame 2, complete frame 3
```

Nếu subscribe tại frame 3:

```text
subscription: ---^--!
absolute:          a ở frame 5, complete frame 6
```

Điểm chính: cold Observable được diễn giải **tương đối theo thời điểm subscribe**.

### 7.1. Test hai subscriptions

```ts
it('cold bắt đầu lại timeline cho từng subscriber', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const source$ = cold('--a|', { a: 'C101' });

    // Subscriber thứ nhất bắt đầu ở frame 0.
    expectObservable(source$).toBe(
      '--a|',
      { a: 'C101' }
    );

    // Subscriber thứ hai bắt đầu ở frame 3.
    // Marker ! đặt muộn hơn natural complete (frame 6).
    expectObservable(
      source$,
      '---^----!'
    ).toBe(
      '-----a|',
      { a: 'C101' }
    );

    expectSubscriptions(source$.subscriptions).toBe([
      '^--!',       // 0 → 3
      '---^--!'     // 3 → 6
    ]);
  });
});
```

Hai subscriptions đều nhận `a`. Nhưng một subscription nhận ở frame 2 và subscription kia ở frame 5. Nếu đây là nguồn HTTP cold trong thực tế, hai lần subscribe độc lập có thể tạo **hai GET requests** trừ khi đã có chia sẻ/caching theo hợp đồng.

### 7.2. Cold không đồng nghĩa “chậm”

`of(1,2)` cũng là một cold Observable, nhưng nó phát đồng bộ ngay khi subscribe:

```text
of(1,2) ── subscribe ── (ab|)
```

**Cold/hot mô tả quan hệ giữa producer và subscription**, không phải tốc độ hoặc loại scheduler.

## 8. Hot Observable: source chạy theo timeline chung

Một **hot Observable** có thể phát sự kiện trước khi một subscriber mới tham gia; subscriber muộn có thể **bỏ lỡ những next trước đó**.

Ví dụ:

```ts
const source$ = hot(
  '--a-b-c---|',
  { a: 'A', b: 'B', c: 'C' }
);
```

Timeline toàn cục:

| Frame | Nguồn hot |
| ---: | --- |
| 2 | Phát A |
| 4 | Phát B |
| 6 | Phát C |
| 10 | Complete |

Một consumer subscribe ở frame 3:

- **Không nhận A** vì A đã phát ở frame 2.
- Nhận B ở frame 4.
- Nhận C ở frame 6.
- Nhận complete ở frame 10.

### 8.1. Test subscribe muộn

```ts
it('hot không replay emission xảy ra trước khi subscribe', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({
    hot,
    expectObservable,
    expectSubscriptions
  }) => {
    const source$ = hot(
      '--a-b-c---|',
      { a: 'A', b: 'B', c: 'C' }
    );

    // Subscribe frame 3, cho phép source tự complete frame 10.
    expectObservable(
      source$,
      '---^---------!'
    ).toBe(
      '----b-c---|',
      { b: 'B', c: 'C' }
    );

    expectSubscriptions(source$.subscriptions).toBe(
      '---^------!'
    );
  });
});
```

Ký hiệu `^` trong **subscription diagram** chỉ subscription bắt đầu frame 3. Nếu viết `^` trực tiếp trong một **hot source marble**, RxJS còn dùng nó làm **điểm tham chiếu frame zero**, có thể diễn tả sự kiện xảy ra trước lúc subscribe; đó là cú pháp nâng cao khác.

### 8.2. Một source hot điển hình trong Angular

- `FormControl.valueChanges`: các value changes từ tương tác UI.
- `Router.events`: các sự kiện điều hướng đang xảy ra.
- `Subject`: các observer cùng nhận emissions khi producer gọi `next`.
- WebSocket stream được share với nhiều consumer.

Một source hot có thể được cấu hình replay thông qua `ReplaySubject` hoặc `shareReplay`; vì vậy không được kết luận **“hot luôn không replay”**. Ở ví dụ `hot(...)` thuần của TestScheduler, không có cơ chế replay mặc định.

### 8.3. Cold/hot và hủy liên quan thế nào?

`switchMap` với input hot `queries$` và inner cold `api.get$(query)`:

- Input hot tạo các lần request theo timeline chung.
- Mỗi inner cold bắt đầu khi subscribe.
- Khi input mới đến, `switchMap` unsubscribe inner cũ.
- Nếu inner là `HttpClient.get`, thao tác client có thể được cancel.
- Nếu inner là Promise chuyển thành Observable, unsubscribe có thể **không** hủy Promise/side effect thực tế.

Marble subscription test chứng minh **unsubscribe**, không phải backend rollback.

## 9. Bài test hoàn chỉnh đầu tiên với `TestScheduler.run`

Viết một spec có đầy đủ imports:

```ts
// rxjs-marble-basics.spec.ts

import { TestScheduler } from 'rxjs/testing';
import { map } from 'rxjs';

describe('RxJS marble basics', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler(
      (actual, expected) => {
        expect(actual).toEqual(expected);
      }
    );
  });

  it('đọc next, complete và subscription', () => {
    scheduler.run(({
      cold,
      expectObservable,
      expectSubscriptions
    }) => {
      const values = { a: 1, b: 2 };

      const source$ = cold('--a-b|', values);

      const result$ = source$.pipe(
        map(n => n * 10)
      );

      expectObservable(result$).toBe(
        '--x-y|',
        { x: 10, y: 20 }
      );

      expectSubscriptions(source$.subscriptions).toBe(
        '^----!'
      );
    });
  });
});
```

### 9.1. Đọc assertion trước khi chạy test

`source$ = '--a-b|'`:

| Frame | Source |
| ---: | --- |
| 2 | `next(1)` |
| 4 | `next(2)` |
| 5 | `complete` |

`map` không đổi thời gian emission, chỉ đổi giá trị:

| Frame | Result |
| ---: | --- |
| 2 | `next(10)` |
| 4 | `next(20)` |
| 5 | `complete` |

Subscription `'^----!'`: bắt đầu frame 0, kết thúc frame 5 do source complete.

### 9.2. Vai trò của từng helper

- `new TestScheduler(assertDeepEqual)`: cấu hình cách so actual/expected notifications.
- `scheduler.run(callback)`: thực thi test trong **virtual time run mode**.
- `cold(marbles, values?, error?)`: tạo cold test Observable.
- `hot(marbles, values?, error?)`: tạo hot test Observable.
- `expectObservable(obs, subscriptionMarbles?)`: đăng ký observer kiểm tra.
- `.toBe(marbles, values?, error?)`: khai báo timeline cần nhận.
- `expectSubscriptions(source.subscriptions)`: kiểm tra subscriptions của test source.
- `run` tự flush các tác vụ ảo được lên lịch phù hợp sau callback, rồi gọi deep-equality assertion.

Trong nhiều bộ test, Jasmine đi cùng `expect(actual).toEqual(expected)`. Jest cũng dùng được với assertion tương ứng, nhưng đừng trộn tên hàm test giữa Jasmine/Jest nếu project chỉ có một runner.

### 9.3. Marble test không yêu cầu Angular TestBed

Mục này kiểm tra RxJS thuần, nên **không cần** Angular DI, HTTP mocking hay fakeAsync. Hãy tách phần logic operator thành function nhận Observable và trả Observable khi muốn test đơn giản nhất.

## 10. Đọc `error` trong marble test

Một lỗi là terminal event và có thể được so bằng error object tường minh:

```ts
it('phát một next rồi error, không complete', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  const failure = new Error('HTTP 503');

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold(
      '--a-#',
      { a: 'partial' },
      failure
    );

    expectObservable(source$).toBe(
      '--a-#',
      { a: 'partial' },
      failure
    );
  });
});
```

Nguồn phát `a` frame 2, lỗi frame 4; **không có complete**.

### 10.1. Nguyên tắc terminal

```text
--a--|       Next a, complete.
--a--#       Next a, error.
--a----      Next a, không kết luận đã terminal.
```

Sau `|` hoặc `#`, không tiếp tục đọc các next như một phần hợp lệ của **cùng subscription**. Một retry sẽ là **subscription mới**, không phải “tiếp tục nhận sau error trên subscription cũ”.

### 10.2. Error object có cần cùng tham chiếu không?

Không nên dựa vào message string duy nhất. Trong test, truyền explicit object cho `cold(..., ..., failure)` và `toBe(..., ..., failure)` giúp test rõ loại lỗi muốn so. Deep-equality assertion có thể so object theo cấu trúc; với code cần so identity, viết assertion riêng đúng mục tiêu.

### 10.3. Error không đồng nghĩa teardown chủ động

Nếu source phát `#` ở frame 4, subscription cũng kết thúc ở frame 4. Nhưng kết thúc đó **không** nghĩa consumer đã tự gọi `unsubscribe` ở frame 4. Cần xem **notification diagram** và **subscription diagram** cùng nhau để hiểu nguyên nhân.

## 11. Đọc `complete` và test `take(2)`

`take(2)` là ví dụ tốt cho tình huống **output complete trước source**:

```ts
import { take } from 'rxjs';

it('take(2) complete và unsubscribe ngay sau next thứ hai', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const source$ = cold(
      '-a-b-c-d|',
      { a: 1, b: 2, c: 3, d: 4 }
    );

    const result$ = source$.pipe(
      take(2)
    );

    // a ở frame 1, b và complete cùng frame 3.
    expectObservable(result$).toBe(
      '-a-(b|)',
      { a: 1, b: 2 }
    );

    // Source bị unsubscribe tại frame 3,
    // trước khi c ở frame 5 xuất hiện.
    expectSubscriptions(source$.subscriptions).toBe(
      '^--!'
    );
  });
});
```

**Chú ý:** output nhận `complete` do `take(2)` chủ động kết thúc sau hai emissions; **source cold gốc** vẫn có thể phát thêm c, d nếu được một subscriber khác tiếp tục theo dõi. Với subscription trong test này, nó đã bị hủy ở frame 3.

### 11.1. `take(2)` vừa “complete” vừa “unsubscribe”?

Đúng nhưng ở **hai tầng**:

- `result$` gọi `complete()` tới observer sau next thứ hai.
- `take(2)` hủy subscription tới `source$`, để source không tiêu tốn thêm tài nguyên cho downstream này.

Đừng vì thấy `|` trên result mà suy ra `source$` tự phát `|` cùng frame. Một `expectSubscriptions` cho source mới chứng minh nó bị hủy sớm.

### 11.2. Test unsubscribe thủ công không cần complete

```ts
it('hủy trước c thì không quan sát complete', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const source$ = cold(
      '-a-b-c-d|',
      { a: 1, b: 2, c: 3, d: 4 }
    );

    // Unsubscribe ở frame 4, trước c frame 5.
    const subscription = '^---!';

    expectObservable(source$, subscription).toBe(
      '-a-b',
      { a: 1, b: 2 }
    );

    expectSubscriptions(source$.subscriptions).toBe(
      subscription
    );
  });
});
```

Expected output **không có `|`**. Consumer hủy khi source chưa complete; việc hủy chỉ dừng nhận notification.

## 12. Dùng `finalize` để xác minh cleanup

`finalize` chạy khi subscription kết thúc bởi **complete**, **error** hoặc **unsubscribe**. Nó không tự phân biệt nguyên nhân nếu bạn không giữ thêm context.

### 12.1. Complete của `take` kích hoạt cleanup

```ts
import { finalize, take } from 'rxjs';

it('finalize chạy khi take(2) hủy upstream', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  const cleanup = jasmine.createSpy('cleanup');

  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const source$ = cold('-a-b-c|');

    const result$ = source$.pipe(
      finalize(cleanup),
      take(2)
    );

    expectObservable(result$).toBe('-a-(b|)');

    expectSubscriptions(source$.subscriptions).toBe(
      '^--!'
    );
  });

  expect(cleanup).toHaveBeenCalledTimes(1);
});
```

Đây là một test đồng bộ theo virtual time; `scheduler.run` flush xong trước khi assert spy ở cuối.

### 12.2. Không coi `finalize` là success callback

`finalize` cũng chạy khi request bị hủy hoặc lỗi. Nếu bạn dùng nó để viết `status='success'`, UI có thể báo thành công sau một cancellation/HTTP 503. Completion, error, cancellation nên được mô hình hóa theo ý nghĩa riêng.

### 12.3. Cleanup trong Angular

`takeUntilDestroyed`/`DestroyRef` và `AsyncPipe` giúp Angular quản lý subscriptions theo lifecycle. Marble test có thể chứng minh operator pipeline hủy khi notifier đến, nhưng test **component destruction thực tế** vẫn nên dùng Angular TestBed nếu cần kiểm tra DI/lifecycle của component.

## 13. So sánh `map` và `filter` qua marble

### 13.1. `map` đổi giá trị nhưng giữ timeline

```ts
import { map } from 'rxjs';

scheduler.run(({ cold, expectObservable }) => {
  const source$ = cold(
    '-a-b-c|',
    { a: 1, b: 2, c: 3 }
  );

  const result$ = source$.pipe(
    map(n => n * 10)
  );

  expectObservable(result$).toBe(
    '-x-y-z|',
    { x: 10, y: 20, z: 30 }
  );
});
```

Không có delay được thêm; các next tại frame 1, 3, 5 và complete tại frame 6.

### 13.2. `filter` bỏ giá trị nhưng không dịch thời gian

```ts
import { filter } from 'rxjs';

scheduler.run(({ cold, expectObservable }) => {
  const source$ = cold(
    '-a-b-c|',
    { a: 1, b: 2, c: 3 }
  );

  const result$ = source$.pipe(
    filter(n => n % 2 === 1)
  );

  expectObservable(result$).toBe(
    '-a---c|',
    { a: 1, c: 3 }
  );
});
```

Khi `b` ở frame 3 bị lọc, `c` vẫn ở frame 5; nó **không** bị dồn lên frame 3. Một `filter` thuần không có mục tiêu thay đổi thời điểm source phát.

### 13.3. `catchError` thay error bằng fallback

```ts
import { catchError, of } from 'rxjs';

it('catchError đổi terminal error thành fallback', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  const failure = new Error('503');

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold(
      '--a-#',
      { a: 1 },
      failure
    );

    const recovered$ = source$.pipe(
      catchError(() => of(9))
    );

    expectObservable(recovered$).toBe(
      '--a-(f|)',
      { a: 1, f: 9 }
    );
  });
});
```

Error xuất hiện ở frame 4, `of(9)` phát fallback và complete **đồng bộ tại frame 4**. Diagram đúng là `--a-(f|)`, không phải `--a-#-f|`: error gốc đã được **catch và thay thế**, không còn là terminal notification của output.

### 13.4. Error handler ở tầng nào quan trọng hơn cú pháp

Với ComponentStore/NgRx Effects, một lỗi HTTP nên được bắt **trong inner** của `switchMap`/`concatMap` để outer input tiếp tục nhận lệnh. Nếu `catchError` nằm trên toàn outer pipeline và trả `EMPTY`, Effect có thể complete sau error đầu tiên.

Marble test có thể chứng minh **một input B được phát sau khi HTTP A lỗi vẫn được xử lý**, không chỉ assert một fallback value.


## 14. Đọc `switchMap`: output đúng và inner cũ phải unsubscribe

`switchMap` là bài tập quan trọng nhất về **subscription marbles** trong Angular: thay filter/router parameter hoặc query mới phải ngừng quan sát request cũ.

### 14.1. Một timeline cụ thể

Giả sử:

```text
input:           -a---b------|
HTTP A:            ------x|
HTTP B:                --y|
output:          -------y----|

sub HTTP A:     -^---!
sub HTTP B:     -----^--!
```

- `a` đến frame **1**: subscribe HTTP A.
- `b` đến frame **5**: `switchMap` unsubscribe HTTP A và subscribe HTTP B.
- HTTP A vốn sẽ phát `x` ở frame **7** (1 + 6), nhưng subscription A đã kết thúc ở frame 5 nên **x không đến output**.
- HTTP B phát `y` ở frame **7** (5 + 2), complete ở frame 8.
- Input hot complete ở frame **12**, khi không còn active inner; output complete frame 12.

Một kết quả chỉ có `y` chưa đủ để chứng minh A thật sự bị unsubscribe ở đúng thời điểm. Hãy assert `sourceA.subscriptions`.

### 14.2. Test hoàn chỉnh

```ts
import { TestScheduler } from 'rxjs/testing';
import { switchMap } from 'rxjs';

it('switchMap hủy inner A khi B tới', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const queries$ = hot(
      '-a---b------|',
      { a: 'A', b: 'B' }
    );

    const requestA$ = cold(
      '------x|',
      { x: 'OLD' }
    );

    const requestB$ = cold(
      '--y|',
      { y: 'NEW' }
    );

    const result$ = queries$.pipe(
      switchMap(query =>
        query === 'A' ? requestA$ : requestB$
      )
    );

    expectObservable(result$).toBe(
      '-------y----|',
      { y: 'NEW' }
    );

    expectSubscriptions(requestA$.subscriptions).toBe(
      '-^---!'
    );

    expectSubscriptions(requestB$.subscriptions).toBe(
      '-----^--!'
    );
  });
});
```

### 14.3. Cách đếm dấu `^`/`!` của từng inner

| Inner | Subscribe | Khi nào tự complete nếu không bị hủy? | Unsubscribe thực tế |
| --- | ---: | ---: | ---: |
| A: `------x|` | 1 | 8 | **5** do B đến |
| B: `--y|` | 5 | 8 | **8** do B complete |

`requestA$.subscriptions` là mảng các đối tượng subscription do `TestColdObservable` theo dõi. `expectSubscriptions` so chúng với marble `'-^---!'`, không suy từ output value.

### 14.4. Nếu đổi `switchMap` sang `mergeMap`?

Khi hai HTTP cùng chạy, cả A và B có thể phát ở frame 7. Nếu cả hai notifications được phát trong cùng frame, expected marble có thể cần group `(xy)` để thể hiện cùng thời điểm, và ta phải xét **thứ tự emissions thực sự** (phụ thuộc thời điểm schedule/subscribe).

Đừng chỉ thay operator rồi giữ nguyên expected `y`. Một test có ý nghĩa phải phản ánh **concurrency policy** của operator đang thử.

### 14.5. Điều kiểm thử *không* chứng minh

Subscription test với cold mock chứng minh RxJS đã unsubscribe A, **không** chứng minh server đã dừng công việc hoặc rollback mutation. Với `HttpClient.get`, unsubscribe thường hủy request phía client; với Promise hoặc POST đã commit, side effect backend có thể tiếp tục. Nếu state có nhiều writer, vẫn cần **request identity/version guard**.

## 15. Đọc `concatMap`: inner sau được xếp hàng đến khi inner trước hoàn tất

Với `concatMap`, input B xuất hiện trong lúc A đang chạy sẽ được **queue** thay vì hủy A.

### 15.1. Timeline

```text
input:           -a-b----|
HTTP A:            ---x|
HTTP B:                -y|
output:          ----x-y-|

sub HTTP A:     -^---!
sub HTTP B:     -----^-!
```

Từng mốc:

- A đến frame 1, inner A có `x` tương đối frame 3 ⇒ output x ở frame 4, A complete ở frame 5.
- B đến frame 3 nhưng **không** subscribe ngay vì A còn chạy.
- Khi A complete frame 5, B bắt đầu; B phát y ở frame 6 và complete frame 7.
- Input hoàn tất frame 8, output hoàn tất frame 8.

### 15.2. Test xếp hàng

```ts
import { concatMap } from 'rxjs';

it('concatMap xếp hàng inner B sau A', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const commands$ = hot(
      '-a-b----|',
      { a: 'A', b: 'B' }
    );

    const requestA$ = cold('---x|', { x: 'X' });
    const requestB$ = cold('-y|', { y: 'Y' });

    const result$ = commands$.pipe(
      concatMap(cmd =>
        cmd === 'A' ? requestA$ : requestB$
      )
    );

    expectObservable(result$).toBe(
      '----x-y-|',
      { x: 'X', y: 'Y' }
    );

    expectSubscriptions(requestA$.subscriptions).toBe(
      '-^---!'
    );

    expectSubscriptions(requestB$.subscriptions).toBe(
      '-----^-!'
    );
  });
});
```

**Khác biệt chủ đạo với `switchMap`:** HTTP A **không bị hủy** khi B đến. B bắt đầu muộn hơn input B một khoảng vì đợi A complete.

### 15.3. Khi A bị error thì sao?

Nếu inner A error mà không được catch **trong inner**, outer `concatMap` cũng error và queue B có thể bị bỏ. Nếu catch tại inner:

```ts
commands$.pipe(
  concatMap(cmd =>
    api.execute(cmd).pipe(
      catchError(error =>
        of({ kind: 'failed', cmd, error })
      )
    )
  )
);
```

thì một command thất bại trở thành một giá trị kết quả có nhãn `failed`, inner complete và queue có thể chạy lệnh kế. Đây là lựa chọn nghiệp vụ: có workflow cần **dừng cả queue** sau lỗi nghiêm trọng, nhưng nếu muốn tiếp tục, phải khai báo và kiểm thử tường minh.

## 16. Bắt lỗi inner và bảo vệ nguồn input sau HTTP error

Trong NgRx/Angular, người dùng có thể tìm query B sau khi query A lỗi. Cần chứng minh **outer vẫn nhận B**.

### 16.1. Timeline input A lỗi, B thành công

```text
input:          -a---b---|
HTTP A:           --#
HTTP B:               --x|
output:         -------x-|

sub HTTP A:    -^-!
sub HTTP B:    -----^--!
```

HTTP A lỗi ở frame 3. Nếu bắt lỗi trong inner và trả `EMPTY`, outer tiếp tục đến frame 5 để nhận B.

### 16.2. Test đúng: `catchError` ở inner

```ts
import {
  EMPTY,
  catchError,
  switchMap
} from 'rxjs';

it('inner error không kết thúc outer input stream', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  const failure = new Error('HTTP 503');

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const inputs$ = hot(
      '-a---b---|',
      { a: 'A', b: 'B' }
    );

    const requestA$ = cold(
      '--#',
      undefined,
      failure
    );

    const requestB$ = cold(
      '--x|',
      { x: 'B OK' }
    );

    const result$ = inputs$.pipe(
      switchMap(input =>
        (input === 'A' ? requestA$ : requestB$).pipe(
          catchError(() => EMPTY)
        )
      )
    );

    expectObservable(result$).toBe(
      '-------x-|',
      { x: 'B OK' }
    );

    expectSubscriptions(requestA$.subscriptions).toBe(
      '-^-!'
    );

    expectSubscriptions(requestB$.subscriptions).toBe(
      '-----^--!'
    );
  });
});
```

Nếu test chỉ assert “A có lỗi” mà không thử B, nó không kiểm tra được khả năng **tiếp tục nhận input**.

### 16.3. Test sai có chủ đích: catch ở ngoài

```ts
it('outer catch với EMPTY kết thúc stream sau lỗi A', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  const failure = new Error('HTTP 503');

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const inputs$ = hot(
      '-a---b---|',
      { a: 'A', b: 'B' }
    );

    const requestA$ = cold(
      '--#',
      undefined,
      failure
    );

    const requestB$ = cold(
      '--x|',
      { x: 'B OK' }
    );

    const broken$ = inputs$.pipe(
      switchMap(input =>
        input === 'A' ? requestA$ : requestB$
      ),

      // Cố ý đặt ở OUTER: kết thúc pipeline tại frame 3.
      catchError(() => EMPTY)
    );

    expectObservable(broken$).toBe('---|');

    expectSubscriptions(requestA$.subscriptions).toBe(
      '-^-!'
    );

    expectSubscriptions(requestB$.subscriptions).toBe(
      [] // Không bao giờ subscribe B.
    );
  });
});
```

Test này **không khuyến khích** outer catch; nó chỉ mô tả chính xác hậu quả của cách đặt sai tầng khi ứng dụng cần nhận input lâu dài.

### 16.4. Biến thể có fallback là giá trị dữ liệu

Nếu cần UI nhận kết quả có nhãn lỗi:

```ts
type Result =
  | { readonly kind: 'success'; readonly data: string }
  | { readonly kind: 'error'; readonly message: string };

function fetchLatest(
  inputs$: Observable<string>,
  api: (key: string) => Observable<string>
): Observable<Result> {
  return inputs$.pipe(
    switchMap(key =>
      api(key).pipe(
        map((data): Result => ({
          kind: 'success',
          data
        })),

        catchError(() =>
          of<Result>({
            kind: 'error',
            message: 'Không tải được.'
          })
        )
      )
    )
  );
}
```

Đây là function thuần RxJS với dependency API được **inject qua tham số**, dễ kiểm thử riêng khỏi Angular DI. Error được biến thành **một next Result**, không còn là terminal error của outer stream. Không nên tự coi Result.error là thành công nghiệp vụ.

## 17. Đọc `retry`: một nguồn có thể có nhiều subscriptions

`retry(n)` subscribe lại **nguồn** sau khi nguồn error, giới hạn theo `n`. Đây là tình huống `expectSubscriptions` cung cấp bằng chứng rõ nhất.

### 17.1. Ba lần subscribe khi `retry(2)`

Nguồn:

```text
source cold: --#
```

Mỗi attempt error sau 2 frames tương đối lúc subscribe. Với `retry(2)`: **1 lần đầu + tối đa 2 lần retry = 3 attempts**.

```text
attempt 1:  ^-!              error tại frame 2
attempt 2:  --^-!            error tại frame 4
attempt 3:  ----^-!          error tại frame 6

result:     ------#          error cuối tại frame 6
```

### 17.2. Test số subscriptions

```ts
import { retry } from 'rxjs';

it('retry(2) subscribe tổng cộng ba lần rồi error', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  const failure = new Error('HTTP 503');

  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const source$ = cold(
      '--#',
      undefined,
      failure
    );

    const retried$ = source$.pipe(
      retry(2)
    );

    expectObservable(retried$).toBe(
      '------#',
      undefined,
      failure
    );

    expectSubscriptions(source$.subscriptions).toBe([
      '^-!',
      '--^-!',
      '----^-!'
    ]);
  });
});
```

**Đừng đếm error notifications của source như ba error của output.** `retry` xử lý hai error đầu bên trong và chỉ cho output error nếu mọi attempts đều thất bại.

### 17.3. `retry` khác `repeat`

- `retry`: thử lại khi **error**.
- `repeat`: lặp lại khi source **complete** bình thường.
- `retryWhen`: API khác có lịch sử sử dụng; khi chọn strategy theo phiên bản hãy ưu tiên contract/documentation hiện hành.
- `retry({count,delay})`: có thể bổ sung backoff ảo, nhưng phải xác định timer và lỗi đủ điều kiện.

Nếu request là POST/PUT, **unsubscribe và retry không bảo đảm idempotency**. Backend có thể đã thực hiện thao tác trước khi client thấy error. Các giao dịch quan trọng cần idempotency key/transaction policy, không chỉ marble test.

## 18. `debounceTime`: đọc emissions có bị hủy trước khi hết thời gian chờ?

`debounceTime(3)` chỉ phát giá trị gần nhất khi không nhận input mới trong 3 virtual milliseconds.

### 18.1. Timeline

```text
input:   -a-b---c----|
frame:    1 3   7   12

output:  ------b---c-|
frame:         6   10 12
```

- A frame 1 dự định phát ở frame 4.
- B đến frame 3, **hủy lịch phát A**, và dự định phát ở frame 6.
- Không có input mới trước frame 6 ⇒ phát B ở frame 6.
- C đến frame 7, được phát ở frame 10.
- Input complete ở frame 12 ⇒ output complete ở frame 12.

### 18.2. Test với `run` mode

```ts
import { debounceTime } from 'rxjs';

it('debounceTime phát giá trị cuối mỗi quãng yên lặng', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({ hot, expectObservable }) => {
    const input$ = hot(
      '-a-b---c----|',
      { a: 'A', b: 'B', c: 'C' }
    );

    const result$ = input$.pipe(
      debounceTime(3)
    );

    expectObservable(result$).toBe(
      '------b---c-|',
      { b: 'B', c: 'C' }
    );
  });
});
```

Không dùng `setTimeout` thật để chờ ba khoảng thời gian. TestScheduler điều khiển thời gian của các operators được hỗ trợ bởi scheduler ảo trong `run` mode.

### 18.3. Completion có thể flush giá trị pending

Khi input complete **trước khi đủ debounce interval**, `debounceTime` có thể phát giá trị pending cuối cùng **ngay lúc completion** rồi complete. Ví dụ:

```ts
it('completion flush giá trị debounce đang chờ', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-a|', { a: 'A' });

    expectObservable(
      source$.pipe(debounceTime(10))
    ).toBe(
      '--(a|)',
      { a: 'A' }
    );
  });
});
```

Ở đây `a` từ source xảy ra tại **frame 1**, source complete tại **frame 2**. `debounceTime(10)` chưa hết thời hạn nhưng **flush giá trị đang chờ ngay tại complete**; vì vậy output phát `a` và complete **cùng frame 2**, viết `'--(a|)'`. Không viết `'-a|'` cho output, vì như thế khẳng định `a` được phát sớm tại frame 1.

### 18.4. Không trộn debounce với `distinctUntilChanged` trong một bài toán chưa định nghĩa retry

Trên input gõ phím, `debounceTime` + `distinctUntilChanged` hợp lý để giảm GET trùng. Nhưng nếu user bấm **Thử lại** cùng query, một `distinctUntilChanged` toàn luồng có thể bỏ ý định retry. Dùng event có `kind` hoặc đường trigger retry riêng.

## 19. `takeUntil`: notifier gây complete output và unsubscribe source

`takeUntil` rất phổ biến khi quản lý vòng đời trong Angular. Hãy đọc marble sau:

```text
source:         -a-b-c-d|
notifier:       ----n----|
result:         -a-b|
sub source:     ^---!
sub notifier:   ^---!
```

Notifier phát `n` tại frame 4; `takeUntil` complete output ở frame 4 và unsubscribe source ở frame 4. Source không cần tự complete khi đó.

### 19.1. Test hai subscriptions

```ts
import { takeUntil } from 'rxjs';

it('takeUntil dừng source khi notifier phát next', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  scheduler.run(({
    cold,
    hot,
    expectObservable,
    expectSubscriptions
  }) => {
    const source$ = cold(
      '-a-b-c-d|',
      { a: 'A', b: 'B', c: 'C', d: 'D' }
    );

    const stop$ = hot('----n----|', { n: true });

    const result$ = source$.pipe(
      takeUntil(stop$)
    );

    expectObservable(result$).toBe(
      '-a-b|',
      { a: 'A', b: 'B' }
    );

    expectSubscriptions(source$.subscriptions).toBe(
      '^---!'
    );

    expectSubscriptions(stop$.subscriptions).toBe(
      '^---!'
    );
  });
});
```

### 19.2. `takeUntil` phản ứng với `next`, không phải chỉ với notifier complete

Nếu notifier chỉ **complete mà chưa từng next**, `takeUntil` không coi đó là tín hiệu dừng. Đối với notifier `destroy$`, các dự án RxJS truyền thống thường gọi `destroy$.next()` rồi `destroy$.complete()` trong lifecycle, chứ chỉ gọi `complete()` là chưa đủ để làm `takeUntil` dừng source.

Trong Angular hiện hành, `takeUntilDestroyed` giúp gắn việc hủy subscription với `DestroyRef` thích hợp; nó có lifecycle integration riêng. Marble test trên xác minh quy tắc **RxJS `takeUntil`**, không tự chứng minh component thật đã được Angular destroy.

### 19.3. Notifier error là chuyện khác

Nếu `stop$` error, `takeUntil` có thể chuyển error ra output, không biến nó thành một thông báo complete bình thường. Nên phân biệt rõ **notifier next** với **notifier error**.

## 20. Đọc output và subscription như hai chiều kiểm thử

Một chiến lược kiểm thử tốt thường có hai nhóm câu hỏi.

### 20.1. Hành vi Observable

- Có phát đúng dữ liệu không?
- Cùng lúc hay cách nhau bao nhiêu frames?
- Có emit giá trị rỗng hay fallback sau error không?
- Observable complete hay error?
- Có phát thêm item khi đầu vào đã lỗi thời?

### 20.2. Vòng đời subscription

- Subscribe lúc nào?
- Có subscribe lại khi retry không?
- Source cũ có bị hủy trước khi source mới phát không?
- Có hai subscriptions song song khi operator là `mergeMap` không?
- Có quá nhiều subscriptions do một operator/shareReplay đặt sai chỗ không?
- Teardown xảy ra sớm hay sau terminal event?

Hai bộ câu hỏi được mã hóa bằng:

```ts
expectObservable(output$).toBe(expectedOutput, values);

expectSubscriptions(source$.subscriptions)
  .toBe(expectedLifetime);
```

### 20.3. Trường hợp output giống nhau nhưng subscriptions khác nhau

Giả sử HTTP A và HTTP B đều có thể phát cùng giá trị `'OK'`. Một test chỉ assert output cuối là `'OK'` có thể “xanh” với cả:

- `switchMap` đã hủy A.
- `mergeMap` vẫn giữ A nhưng một `filter` phía sau chỉ cho B.
- Một service thực thi A hai lần rồi dedup.
- `shareReplay` giữ subscription lâu hơn mong muốn.

`expectSubscriptions` cung cấp thông tin mà output-only assertion có thể không bộc lộ. Hãy thêm nó **khi cancellation/lifecycle là yêu cầu**; không cần cố dùng cho một phép `map` thuần nếu chẳng có rủi ro subscription.

## 21. Ghép marble tests với Angular/NgRx như thế nào?

Marble tests hiệu quả nhất khi logic thuần RxJS có interface dễ inject nguồn:

```ts
import {
  Observable,
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';

export type SearchResult =
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly data: string;
    }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
    };

export function createSearchResultStream(
  queries$: Observable<string>,
  load: (query: string) => Observable<string>
): Observable<SearchResult> {
  return queries$.pipe(
    switchMap(query =>
      load(query).pipe(
        map((data): SearchResult => ({
          kind: 'success',
          query,
          data
        })),

        catchError(() =>
          of<SearchResult>({
            kind: 'error',
            query,
            message: 'Không tải được.'
          })
        )
      )
    )
  );
}
```

Đây là một hàm **không phụ thuộc Angular DI**. ComponentStore, NgRx Effect hoặc service Angular có thể dùng nó với nguồn input/service HTTP của mình. Nhờ đó test logic concurrency và error handling bằng TestScheduler mà không phải dựng toàn bộ ứng dụng.

### 21.1. Test request A lỗi rồi request B thành công

```ts
it('lỗi A phát Result.error nhưng vẫn nhận B', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => expect(actual).toEqual(expected)
  );

  const failure = new Error('HTTP 503');

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions
  }) => {
    const queries$ = hot(
      '-a---b---|',
      { a: 'A', b: 'B' }
    );

    const requestA$ = cold(
      '--#',
      undefined,
      failure
    );

    const requestB$ = cold(
      '--x|',
      { x: 'B OK' }
    );

    const result$ = createSearchResultStream(
      queries$,
      query =>
        query === 'A' ? requestA$ : requestB$
    );

    expectObservable(result$).toBe(
      '---e---x-|',
      {
        e: {
          kind: 'error',
          query: 'A',
          message: 'Không tải được.'
        },
        x: {
          kind: 'success',
          query: 'B',
          data: 'B OK'
        }
      }
    );

    expectSubscriptions(requestA$.subscriptions)
      .toBe('-^-!');

    expectSubscriptions(requestB$.subscriptions)
      .toBe('-----^--!');
  });
});
```

Ở frame 3, A được chuyển thành **Result.error dạng next**. Nó **không** phát terminal `#` của toàn output. B đến frame 5, trả success frame 7; output complete frame 9.

### 21.2. Tích hợp với ComponentStore

Một `ComponentStore.effect` có thể nhận nguồn input và dùng cùng cách flattening, nhưng callback update state của ComponentStore không còn thuần. Kiến trúc thường dễ test:

1. Unit/marble test **hàm RxJS thuần** như `createSearchResultStream`.
2. Unit test **updaters/selectors** của ComponentStore bằng state fixture.
3. Integration test với `HttpTestingController` rằng request HTTP thực sự có URL/params đúng và state thay theo response.
4. Component test xác minh AsyncPipe/Signals và lifecycle UI nếu cần.

Không dùng một marble test để tuyên bố đã kiểm thử DOM, HTTP headers, quyền backend hoặc template rendering.

### 21.3. Với Angular Signals thì sao?

Signal là cơ chế state reactive **khác** Observable. Khi dùng `toObservable`/`toSignal`, cần hiểu scheduling/coalescing của interop và Angular change detection. Một marble test cho Observable thuần **không đủ** để chứng minh mọi thứ về Signal effect lifecycle hoặc DOM.

Nếu cần kiểm tra SignalStore, hãy tách RxJS pipeline có thể test ảo khỏi transition state, và dùng Angular TestBed hoặc test SignalStore để xác nhận actual state. Đừng hứa TestScheduler có thể kiểm soát mọi microtask từ Angular Signals.

## 22. Các giới hạn của `TestScheduler.run`

### 22.1. Virtual time không kiểm soát mọi API bất đồng bộ

`TestScheduler` quản lý virtual scheduling của RxJS theo cơ chế được hỗ trợ. Nó **không tự mock**:

- `fetch` hoặc `HttpClient` request thực.
- DOM events/browser layout.
- Timer native được gọi trực tiếp ngoài RxJS trong code ứng dụng.
- Promise microtasks thực tế theo kiểu một scheduler ảo thuần.
- Angular change detection/Router lifecycle hoặc Signal effect flush.

Nếu source của bạn là `from(Promise.resolve(...))`, đừng tự tin rằng mọi Promise callback sẽ tuân theo frame marble như một cold Observable do `cold` tạo. Để test RxJS pipeline, thay boundary bất đồng bộ bằng `cold(...)`; để test API thật, dùng HTTP/Angular helpers phù hợp.

### 22.2. Không trộn `fakeAsync` và `TestScheduler.run` tùy tiện

`fakeAsync/tick` của Angular/Zone mô phỏng timer ở tầng khác. `TestScheduler.run` đã có virtual time riêng. Trộn cả hai trong cùng một unit test có thể khiến người học khó biết scheduler nào quyết định sự kiện.

Ưu tiên:

- **RxJS operator thuần** → `TestScheduler.run`.
- **Angular component + timer/DI/lifecycle** → `fakeAsync` hoặc `whenStable`/fixture test theo phiên bản.
- **HTTP request** → `HttpTestingController` với `flush`/`error`.
- **NgRx Store/Effects** → TestBed và mock Actions/Store, dùng marble khi có timing đáng kiểm tra.

### 22.3. Cold/hot mock phải mô tả đúng bản chất source

Mock một nguồn router event/hot `Subject` bằng cold có thể khiến test nhận lại những sự kiện đáng ra đã mất khi subscriber tới muộn. Ngược lại, mock một GET HTTP cold bằng hot có thể khiến nhiều subscriptions dùng một request không đúng thực tế.

Nêu assumption source ngay trong test; đừng chọn `cold`/`hot` chỉ vì cú pháp dễ khớp expected.

### 22.4. Dữ liệu vô hạn cần giới hạn test

`interval(1)` có thể tạo vô hạn tác vụ khi chạy virtual scheduler. Phải có `take(n)`, một notifier hủy hoặc `expectObservable(obs, subscriptionMarbles)` cho ranh giới quan sát cụ thể.

`run` mode có cơ chế flush ảo; **đừng để một test tạo tác vụ vô tận** rồi tự kỳ vọng scheduler biết điểm dừng.

### 22.5. NgRx/Angular versions thay đổi, khái niệm không đổi

Marble syntax ở đây dùng RxJS `TestScheduler.run` và RxJS Testing API phổ biến. Dự án cụ thể phải đối chiếu các versions Angular/NgRx/RxJS đã pin, nhất là khi dùng APIs interop/legacy marble utilities hoặc libraries cung cấp wrapper riêng.

Đừng trộn TestScheduler helper của RxJS với một `jasmine-marbles` helper có quy tắc frame khác nếu không đọc rõ contract.

## 23. Những lỗi đọc marble thường gặp

### 23.1. Nhầm `!` với `|`

`!` là **unsubscription marker**, không phải complete của Observable. Dòng expected Observable kết thúc bởi complete dùng `|`.

### 23.2. Nhầm `#` với error object thật

`#` chỉ là **mốc error**. Error object được truyền ở đối số `error` nếu bạn cần so nội dung cụ thể.

### 23.3. Cho rằng không có `|` nghĩa là source hoàn tất

Không có ký hiệu complete trong expected chỉ nói **trong cửa sổ quan sát không có complete được assert**. Với nguồn infinite, cần xác định unsubscription.

### 23.4. Đếm một group `(ab)` như một frame cho mọi thứ phía sau

Notifications trong group xảy ra đồng frame; nhưng parser vẫn tính độ dài ký tự của group khi dịch qua các vị trí sau. Nên ưu tiên group ở cuối chuỗi hoặc tính frame cẩn thận.

### 23.5. Đếm `10ms` mà quên frame của `a`

`'a 9ms b'` có b ở frame 10 trong run mode, không phải frame 9. Ký tự emission cũng tiêu thụ vị trí theo marble parser.

### 23.6. Quên expected completion

`expectObservable(of(1,2)).toBe('(ab)')` thiếu `|` nếu source complete cùng frame. Kết quả đúng của `of(1,2)` là `'(ab|)'`.

### 23.7. Tưởng unsubscribe tự gọi complete

Consumer có thể hủy source trước terminal event, nên expected chỉ gồm next đã thấy, **không có `|`**.

### 23.8. Chỉ assert output của `switchMap`, không assert subscription source cũ

Output y có thể đúng trong một test nhưng request cũ vẫn còn mở trong code sai. Khi hủy quan trọng, dùng `expectSubscriptions`.

### 23.9. Tưởng `retry(2)` chỉ có hai attempts

Đó là **hai lần retry** sau lần đầu ⇒ tối đa **ba subscriptions**. Kiểm tra bằng subscription array.

### 23.10. Dùng `catchError` outer rồi cho rằng input sau lỗi vẫn chạy

Nếu outer catch trả `EMPTY`, stream có thể complete sau lỗi đầu tiên. Đưa catch vào inner và test input B.

### 23.11. Coi `filter` như operator dịch thời gian

`filter` bỏ value nhưng **không kéo các emission khác lên**. Nếu b ở frame 3 bị bỏ, c vẫn ở frame gốc.

### 23.12. Dùng TestScheduler để mô phỏng HTTP thật

Cold marble là **nguồn giả**, không thay `HttpTestingController` khi cần kiểm tra endpoint, query params, headers, cancellation của HttpClient.

### 23.13. Dùng scheduler ảo nhưng lại `setTimeout` thật trong code được test

Native timer/Promise có thể không đi theo TestScheduler; test có thể flaky. Tách dependency nguồn thời gian vào RxJS scheduler hoặc dùng test tool phù hợp.

### 23.14. Dùng marble để xác minh cả business side effect của backend

Subscription hủy không phải backend rollback. Marble không xác minh idempotency, transaction, quyền truy cập hay server consistency.

### 23.15. Quên chạy test sau khi thay operator

`switchMap`, `mergeMap`, `concatMap` và `exhaustMap` có semantics khác nhau. Một thay đổi operator cần cập nhật cả **output expectations** và **subscription expectations**.

## 24. Bài tập thực hành

Các bài tập dưới đây dùng virtual frames trong `TestScheduler.run`, trừ khi có ghi khác. **Mỗi ca là một thí nghiệm độc lập**, không cộng frames/emissions/subscriptions giữa các ca. Dùng Jasmine + RxJS Testing API, không cần backend thật.

### 24.1. Ca A — đọc next và complete

Nguồn:

```text
-a--b-|
```

Hãy trả lời:

1. `a` và `b` phát ở frame nào?
2. Complete ở frame nào?
3. Nếu subscribe tại frame 0, subscription marble đến complete là gì?
4. Có error không?

### 24.2. Ca B — đọc error, không complete

Nguồn:

```text
--a-#
```

1. `a` ở frame nào?
2. Error ở frame nào?
3. Có complete không?
4. Viết `cold(...)` với explicit `new Error('HTTP 503')` và `expectObservable(...).toBe(...)` tương ứng.

### 24.3. Ca C — nhóm đồng frame

Nguồn:

```text
--(ab|)
```

1. Hai next và complete xảy ra ở frame nào?
2. `(ab|)` có phải một next chứa array không?
3. Tại sao `--a-b|` khác `--(ab|)`?

### 24.4. Ca D — unsubscribe sớm

Nguồn và subscription:

```text
source:        -a-b-c-d|
subscription:  ^---!
```

1. Observer nhận những giá trị nào?
2. Có nhận complete không?
3. Viết expected Observable marble.
4. Viết `expectSubscriptions(...)`.

### 24.5. Ca E — source cold và subscriber tới muộn

```text
cold: --a|
```

Subscriber 1 ở frame 0; subscriber 2 ở frame 3.

1. `a` đến subscriber 1 và 2 ở frame nào?
2. Mỗi subscription tự kết thúc ở frame nào?
3. Viết test dùng **hai `expectObservable` và một `expectSubscriptions` mảng**.

### 24.6. Ca F — source hot và subscriber tới muộn

```text
hot: --a-b-c---|
subscribe ở frame 3
```

1. Subscriber có nhận a không?
2. Nhận b, c khi nào?
3. Complete khi nào?
4. Viết expected output và subscription marble.

### 24.7. Ca G — `switchMap` hủy HTTP A

```text
input:      -a---b------|
A:            ------x|
B:                --y|
```

1. HTTP A và B subscribe ở frames nào?
2. A bị unsubscribe ở frame nào?
3. Output có x không? Có y không?
4. Output complete ở frame nào?
5. Viết test assert cả output và subscriptions của A/B.

### 24.8. Ca H — `concatMap` xếp hàng B

```text
input:      -a-b----|
A:            ---x|
B:                -y|
```

1. B input đến frame 3, tại sao B HTTP không subscribe ở frame 3?
2. A và B phát kết quả tại frames nào?
3. Complete output ở frame nào?
4. Viết `expectSubscriptions` của B để chứng minh queue.

### 24.9. Ca I — xử lý error mà outer vẫn nhận input mới

```text
input:     -a---b---|
A:           --#
B:               --x|
```

1. Nếu `catchError(() => EMPTY)` ở **inner**, output có gì?
2. Nếu ở **outer**, input B có còn được xử lý không?
3. Viết hai test riêng với expected khác nhau.
4. Giải thích vì sao đây là bài kiểm thử quan trọng cho ComponentStore/NgRx Effects.

### 24.10. Ca J — `retry(2)`

Nguồn `cold('--#')` luôn error, không có next:

1. Tổng số attempts là bao nhiêu?
2. Các thời điểm subscribe/unsubscribe là gì?
3. Error cuối của output ở frame nào?
4. Viết mảng subscription marbles cho `expectSubscriptions`.

### 24.11. Ca K — `debounceTime(3)`

```text
source: -a-b---c----|
```

1. A có được phát không? Vì sao?
2. B và C phát ở frames nào?
3. Output complete khi nào?
4. Viết expected marble.

### 24.12. Ca L — `takeUntil`

```text
source:   -a-b-c-d|
stop:     ----n----|
```

1. Source observer nhận gì?
2. Output complete ở frame nào?
3. Source unsubscribe khi nào?
4. Nếu stop chỉ complete mà không next, `takeUntil` có dừng source ở đó không?

### 24.13. Ca M — áp dụng vào luồng tìm kiếm

Xây một hàm RxJS thuần:

```ts
function searchLatest(
  query$: Observable<string>,
  search: (q: string) => Observable<string>
): Observable<
  | { kind: 'success'; data: string }
  | { kind: 'error'; message: string }
> {
  // TODO: switchMap + inner map/catchError.
  throw new Error('TODO');
}
```

Kịch bản:

1. Input A đến frame 1, inner A lỗi frame 3.
2. Input B đến frame 5, inner B trả `'NEW'` frame 7.
3. Input complete frame 9.

**Yêu cầu:** output có **error result dạng next tại frame 3** và **success result tại frame 7**, complete frame 9. Không cho lỗi A làm mất input B.

### 24.14. Tự đối chiếu

| Ca | Kết quả chính | Lý do |
| --- | --- | --- |
| A | a=1, b=4, complete=6; subscription `^-----!` | Mỗi ký tự chiếm vị trí frame |
| B | a=2, error=4; không complete | `#` là terminal alternative của `|` |
| C | a, b và complete cùng frame 2 | Group `(ab|)` đồng frame |
| D | Nhận a=1, b=3; **không complete**; output `-a-b` | Unsubscribe frame 4 |
| E | Subscriber 1: a=2, complete=3; subscriber 2: a=5, complete=6 | Cold timeline theo subscription |
| F | Không nhận a; b=4, c=6, complete=10 | Hot source không replay mặc định |
| G | A subscribe=1, hủy=5; B subscribe=5, y=7, complete output=12 | `switchMap` hủy A |
| H | A x=4, complete=5; B subscribe=5, y=6, complete output=8 | `concatMap` queue |
| I | Inner catch: x=7, output complete=9; outer catch: output complete=3, không subscribe B | Khác phạm vi bắt lỗi |
| J | 3 attempts; subscriptions `^-!`, `--^-!`, `----^-!`; error frame 6 | Hai retry sau lần đầu |
| K | Không A; B=6, C=10, complete=12 | `debounceTime(3)` |
| L | a=1, b=3, output complete và unsubscribe tại frame 4; notifier complete đơn thuần không dừng | `takeUntil` đợi notifier next |
| M | Error next frame 3, success next frame 7, complete frame 9 | Result union, inner catch |

Bảng này chỉ giúp tự so những bất biến đã tính. Hãy viết marble/spec độc lập cho từng ca rồi kiểm tra bằng `TestScheduler.run`. **Không** cộng các ca để kết luận “13 tests tương đương 13 subscriptions của một pipeline”.

## 25. Checklist đọc và review marble test

- [ ] Đã ghi rõ test dùng **`TestScheduler.run` 1 ms/frame** hay legacy mode.
- [ ] Phân biệt `-` (frame), ký tự dữ liệu (next), `|` (complete) và `#` (error).
- [ ] Đã ánh xạ `values` cho từng ký tự xuất hiện trong expected.
- [ ] Nếu có error, truyền object error rõ khi cần so.
- [ ] Không viết `|` và `#` như hai terminal events của một subscription.
- [ ] Không dùng `!` thay cho `|` trong expected Observable.
- [ ] Không thêm `|` khi consumer unsubscribe trước source complete.
- [ ] Đếm đúng group `(ab|)`: các notifications trong group cùng frame.
- [ ] Đếm đúng time progression `a 9ms b`, không quên ký tự `a`.
- [ ] Nếu subscribe muộn vào cold, timeline bắt đầu lại theo subscription.
- [ ] Nếu subscribe muộn vào hot, không tự được replay sự kiện quá khứ.
- [ ] `expectObservable` kiểm tra emitted notifications và thời điểm.
- [ ] `expectSubscriptions` kiểm tra subscribe/unsubscribe của nguồn khi cần.
- [ ] Với `switchMap`, đã assert inner cũ bị hủy nếu đó là yêu cầu.
- [ ] Với `concatMap`, đã assert thời điểm inner kế tiếp bắt đầu.
- [ ] Với `retry(n)`, đã tính **n+1 attempts** tối đa.
- [ ] Với `catchError`, đã xác định catch ở inner hay outer.
- [ ] Với `takeUntil`, đã phân biệt notifier next và notifier complete.
- [ ] Với `finalize`, nhớ callback chạy trên error/complete/unsubscribe.
- [ ] Dữ liệu vô hạn có giới hạn `take`/unsubscribe để virtual scheduler có điểm dừng.
- [ ] Không dùng Promise/HTTP thật rồi đòi TestScheduler điều khiển hoàn toàn.
- [ ] Không trộn `fakeAsync` và TestScheduler nếu không có lý do rõ.
- [ ] Các tests có source hot/cold đúng bản chất producer.
- [ ] Test dùng code và assumptions rõ, không chỉ sao chép một chuỗi marble “trông đúng”.
- [ ] Khi logic có side effect Angular/NgRx, có thêm test integration đúng tầng.

## 26. Nguồn tham khảo và phạm vi

Tài liệu API chính thức và hướng dẫn:

- [RxJS — Marble Testing](https://rxjs.dev/guide/testing/marble-testing)
- [RxJS — TestScheduler API](https://rxjs.dev/api/testing/TestScheduler)
- [RxJS — Observable](https://rxjs.dev/guide/observable)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil)
- [Angular — Testing](https://angular.dev/guide/testing)
- [Angular — HttpClient Testing](https://angular.dev/guide/http/testing)

Bài tập tập trung vào **RxJS TestScheduler `run` mode** với Jasmine. Thời gian ảo, assertions, syntax values và mapping cần được kiểm tra với **phiên bản RxJS đã pin** khi áp dụng trong dự án thật. Các ví dụ HTTP/khóa học A/B/C chỉ là **dữ liệu minh họa**, không phải API đã xác minh hoặc bài kiểm thử đã được chạy trong một repository.

Các ví dụ `it(...)` được trình bày thành từng ca độc lập; khi ghép vào một file spec, hãy thêm imports/`describe`/`beforeEach` phù hợp, tránh chạy `scheduler.run` lồng vào nhau hoặc trộn source declarations giữa các ca.

## Ghi nhớ

- **`a`/`b` là `next`; `|` là complete; `#` là error.** Đó là ba loại notification quan trọng nhất.
- **`^` là subscribe và `!` là unsubscribe**, không phải giá trị và không thay cho `|`. Unsubscribe không mặc định gọi complete.
- **`TestScheduler.run` dùng virtual frame 1 ms**, nên test có thể xác định thời điểm mà không đợi thời gian thật.
- **`(ab|)` là hai next và complete cùng frame**; chú ý cách parser đếm group khi còn ký tự sau group.
- **Cold chạy tương đối theo mỗi subscription; hot chạy theo timeline chung.** Subscribe muộn vào hot có thể bỏ lỡ giá trị trước đó.
- **`expectObservable` kiểm tra thông báo**, còn **`expectSubscriptions` kiểm tra vòng đời subscription**; cần cả hai khi cancellation là yêu cầu.
- **`switchMap` unsubscribe inner cũ; `concatMap` xếp hàng; `retry` tạo subscriptions mới.** Marble diagram giúp chứng minh từng chính sách.
- **Bắt lỗi HTTP ở inner để outer nhận input tiếp theo**; marble test A lỗi/B thành công là bài kiểm tra điển hình.
- **`finalize`, `takeUntil` và `take` ảnh hưởng vòng đời**, không chỉ nội dung emission; subscription test phát hiện được những khác biệt đó.
- **Marble tests không thay thế Angular/HTTP/NgRx integration tests** và không bảo đảm rollback tác vụ server chỉ vì RxJS đã unsubscribe.
