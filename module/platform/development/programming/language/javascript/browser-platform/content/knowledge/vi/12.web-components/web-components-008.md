# Phối hợp định nghĩa bất đồng bộ bằng customElements.whenDefined

> **Trọng tâm bài học:** Dùng `whenDefined` như điều kiện hẹp về tên trong đúng registry, rồi điều phối riêng lỗi bộ nạp, hợp đồng instance và tác vụ dữ liệu. **Nguyên tắc cốt lõi:** Kết quả bất đồng bộ chỉ được sửa giao diện khi view còn quyền sở hữu; ngừng chờ hoặc đóng view không gỡ định nghĩa dùng chung của trang.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tín hiệu đăng ký, nâng cấp, kết nối và hoàn tất tác vụ của một instance.
- Thiết kế manifest hữu hạn và ghép điều kiện bộ nạp với nhóm định nghĩa bắt buộc.
- Xử lý tên sai, lỗi bộ nạp, thiếu phương thức và thời hạn ở đúng giai đoạn.
- Tách quyền sở hữu công việc dùng chung khỏi controller và dữ liệu của từng view.
- Chặn kết quả muộn cùng nhánh `finally` cũ trước khi cập nhật trạng thái hoặc busy.
- Lập ca kiểm thử phân biệt bằng chứng mock với nâng cấp native, bàn phím và AT.

## 1. Bài toán: tên thẻ đã có, mã định nghĩa chưa tới

Một trang học có thể nhận cấu trúc HTML trước khi mã của các Web Component được chạy. Trang đã có thẻ tóm tắt bài học, nhưng class cung cấp phương thức `prepare()` chưa được đăng ký. Nếu bộ điều phối gọi phương thức ngay lúc tìm thấy node, kết quả có thể là `TypeError`. Đổi sang “đợi 500 ms rồi gọi” chỉ làm lỗi khó tái hiện hơn: máy nhanh, tab nền và lần tải khác nhau không có cùng lịch thực thi.

`customElements.whenDefined(name)` cho phép chờ một điều kiện có tên rõ ràng: registry đã có định nghĩa cho tên phần tử đó. Điều kiện này hữu ích để ghép các phần được định nghĩa ở những thời điểm khác nhau mà không buộc mã sử dụng phải đứng sau mã định nghĩa trong cùng tệp.

Bài học thuộc phạm vi JavaScript trong trình duyệt: điều phối DOM, Promise và vòng đời giao diện. Ví dụ chính chạy ngoại tuyến với dữ liệu giả, dùng timer để tạo độ trễ quan sát được. Nó không tải thư viện, không gọi API mạng, không lưu thông tin và không dùng framework.

Kiến thức đầu vào: class kế thừa `HTMLElement`, `customElements.define()`, Promise, `async/await`, listener DOM và `AbortController`. Các khái niệm đó được dùng để giải một bài toán điều phối cụ thể, không nhằm xây bộ nạp module tổng quát.

## 2. Đọc đúng hợp đồng của whenDefined

### 2.1. Chờ một tên trong một registry

Dạng sử dụng cơ bản:

```js
async function requireDefinition(registry, name) {
  const Constructor = await registry.whenDefined(name);
  return Constructor;
}
```

Với một tên custom element hợp lệ:

- Nếu registry đã có định nghĩa, kết quả là Promise hoàn thành với constructor đó.
- Nếu chưa có, Promise chờ tới khi định nghĩa được đăng ký.
- Tên không hợp lệ làm Promise bị từ chối với `SyntaxError`.

Đây là hợp đồng được mô tả trong [thuật toán WHATWG của whenDefined](https://html.spec.whatwg.org/multipage/custom-elements.html#dom-customelementregistry-whendefined) và [tài liệu API MDN](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/whenDefined). Lệnh `await` vẫn tạo điểm tiếp tục bất đồng bộ; không nên viết mã dựa vào giả định nhánh “đã định nghĩa” sẽ gọi callback ngay trong stack hiện tại.

Trong bài này, mọi phần tử dùng registry mặc định `window.customElements` của cùng một tài liệu. Với iframe, realm khác hoặc scoped registry, phải xác định lại registry đích; “cùng tên” không có nghĩa “cùng registry”.

### 2.2. Khi nào Promise không tự kết thúc?

Tên `"study-summmary"` có thể sai chính tả nhưng vẫn hợp lệ về cú pháp. Nếu chẳng có bên nào định nghĩa chính tên đó, Promise có thể chờ mãi. Trái lại, `"StudySummary"` không phải một tên autonomous custom element hợp lệ và được xử lý bằng nhánh từ chối.

Sự khác biệt quan trọng trong chẩn đoán:

| Tình huống | Điều cần kiểm tra | Không nên kết luận |
| --- | --- | --- |
| Tên hợp lệ nhưng chưa đăng ký | Manifest, bộ nạp và registry đích | “API bị hỏng vì không tự timeout” |
| Tên không hợp lệ | Chuỗi tên tại nơi gọi | “Mạng chậm” |
| Module tải thất bại trước `define()` | Lỗi của Promise bộ nạp | “whenDefined sẽ nhận hộ lỗi tải” |
| Định nghĩa đã có nhưng phương thức riêng không tồn tại | Hợp đồng constructor/instance | “Chờ thêm một timer sẽ sửa API” |
| Component có bước chuẩn bị dữ liệu riêng | Promise hoặc phương thức readiness của component | “whenDefined đã đợi toàn bộ dữ liệu” |

`whenDefined()` không tự tìm tệp, tải JavaScript hay gọi `define()`. Một bên khác phải thực hiện công việc đó. Lỗi nạp không được tự động chuyển thành lỗi của Promise chờ tên.

### 2.3. Giá trị trả về không phải instance

Constructor được trả về giúp kiểm tra một instance đã thuộc loại dự kiến hay chưa. Nó không phải node trên trang và không phải kết quả render. Không truyền dữ liệu tác vụ vào `whenDefined` như thể đây là hàm khởi tạo.

Một chuỗi điều phối thường có bốn bước:

1. Bắt đầu hoặc tham gia công việc đăng ký.
2. Chờ các định nghĩa cần thiết.
3. Kiểm tra instance và hợp đồng phương thức.
4. Gọi, rồi chờ tác vụ riêng của instance nếu tác vụ đó bất đồng bộ.

Tách bốn bước giúp thông báo lỗi có ý nghĩa hơn. “Chưa đăng ký được phần tử tiến độ” khác “phần tử tiến độ đã tồn tại nhưng chưa chuẩn bị xong dữ liệu của lượt này”.

## 3. Bốn mốc không được gộp thành một chữ “ready”

### 3.1. Đăng ký

Registry biết tên và constructor. Đây là điều kiện trực tiếp của `whenDefined`.

### 3.2. Nâng cấp instance

Một node được tạo trước định nghĩa có thể cần được nâng cấp. Với cây chưa kết nối, `registry.upgrade(root)` là công cụ yêu cầu nâng cấp các ứng viên phù hợp trong cây, kể cả chính root nếu phù hợp. Nó không gắn cây vào trang và không trả Promise readiness. Xem [MDN về upgrade](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/upgrade).

Không dùng cách gán prototype thủ công để giả lập nâng cấp. Nó không thay thế quy trình custom element của trình duyệt.

### 3.3. Kết nối và DOM do component sở hữu

Một phương thức có thể yêu cầu node đã kết nối vì `connectedCallback` mới chuẩn bị tài nguyên cho phiên kết nối. Component khác có thể chủ động hỗ trợ cấu hình khi còn detached. Đó là lựa chọn API phải được công bố, không phải điều kiện `whenDefined` tự suy ra.

Ví dụ chính dưới đây cho phép gọi `prepare()` sau khi root đã gắn vào trang. Việc chuẩn bị không tự chuyển focus, không đợi ảnh/font và không đo layout. Không được tái sử dụng ví dụ như một lời hứa rằng mọi component ngoài thực tế đều có cùng điều kiện.

### 3.4. Tác vụ riêng của ứng dụng

Một bảng có thể đã nâng cấp nhưng còn đang đọc dữ liệu; một biểu đồ có thể có API nhưng chưa dựng hình xong. Tác giả component cần cung cấp tín hiệu riêng: chẳng hạn phương thức `prepare(record, signal)` trả Promise cho đúng một tác vụ.

Promise này phải nói rõ kết thúc khi nào. “Đã tạo nội dung DOM” khác “đã vẽ một frame”, “đã tải font” hay “đã được trình đọc màn hình thông báo”. Trong lab, `prepare()` hoàn tất khi nội dung bằng chữ cho lượt đó đã được đặt vào component. Không có cam kết về paint hoặc công nghệ hỗ trợ.

| Câu hỏi | Tín hiệu dùng trong lab |
| --- | --- |
| Hai tên đã được đăng ký chưa? | Barrier định nghĩa dùng `whenDefined` |
| Hai node có đúng loại đã đăng ký không? | `instanceof` và kiểm tra phương thức |
| Dữ liệu của lượt đang mở đã được đặt vào cả hai node chưa? | `Promise.all` của hai lời gọi `prepare` |
| Lượt chờ còn quyền cập nhật trang không? | Kiểm tra chủ sở hữu view và AbortSignal |
| Người dùng có thao tác và tiếp nhận thông báo được không? | Kiểm tra riêng bằng browser, bàn phím và AT |

## 4. Chờ nhiều định nghĩa: bắt đầu công việc trước, ghép điều kiện sau

### 4.1. Dùng manifest hữu hạn thay vì đoán mọi thứ từ DOM

Một màn hình học biết rõ nó cần hai loại phần tử. Hãy biểu diễn điều đó bằng dữ liệu:

```js
async function waitForNames(registry, requestedNames) {
  const names = [...new Set(requestedNames)];
  const constructors = await Promise.all(
    names.map((name) => registry.whenDefined(name))
  );
  return new Map(
    names.map((name, index) => [name, constructors[index]])
  );
}
```

`Promise.all` phù hợp khi tất cả phụ thuộc đều bắt buộc: mảng kết quả giữ thứ tự đầu vào dù các Promise hoàn thành khác thứ tự. Nó từ chối khi có một đầu vào từ chối; không tự hủy các công việc còn lại. Đây là [hợp đồng Promise.all của MDN](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/all).

`Set` ở đây giảm việc theo dõi trùng tên, không phải cơ chế chứng minh tên hợp lệ. Manifest vẫn phải được rà soát.

Không quét mọi thẻ có dấu gạch nối trong toàn trang rồi chờ tất cả một cách vô hạn. Một widget bên ngoài hoặc thẻ không thuộc màn hình này có thể làm cả màn hình bị giữ lại. Nếu phải suy danh sách từ DOM, giới hạn vùng sở hữu, loại phần tử hỗ trợ và chính sách lỗi. Bài này chọn manifest tường minh để phạm vi chờ dễ nhìn thấy.

### 4.2. Đừng đặt công việc cần chờ ở sau chính lệnh await

Nếu chỉ gọi bộ nạp sau khi `whenDefined` hoàn tất, trong khi chính bộ nạp đó mới gọi `define`, bạn tạo một chu kỳ chờ do ứng dụng gây ra.

Thứ tự cần nghĩ là:

- Có một công việc đăng ký được bắt đầu hoặc đang dùng chung.
- Có các tín hiệu theo dõi định nghĩa.
- Bộ điều phối chờ cả hợp đồng bộ nạp và định nghĩa cần thiết.
- Nếu bộ nạp lỗi, bộ điều phối có đường thoát lỗi riêng.

Trong dự án dùng dynamic import, Promise của `import()` là một tín hiệu khác Promise của `whenDefined`. Tệp được import thành công không tự đảm bảo tệp đã đăng ký đúng tên, đặc biệt nếu tệp chỉ export một hàm đăng ký. Ngược lại, tên có thể đã được một đường khởi tạo khác đăng ký trước khi import của bạn kết thúc. Phải quyết định “nạp xong” và “định nghĩa có mặt” cái nào là điều kiện bắt buộc cho màn hình này.

Lab giữ cả hai điều kiện để người học nhìn rõ hai luồng. Bộ nạp giả chỉ dùng hai timer cục bộ.

### 4.3. Phân biệt bắt buộc và tùy chọn

Giả sử “tóm tắt bài” là bắt buộc, còn “huy hiệu trang trí” là tùy chọn. Không nên giấu toàn bộ nội dung học chỉ vì huy hiệu chưa có. Có thể chia barrier thành hai nhóm và giữ fallback cho nhóm tùy chọn.

`Promise.allSettled` cũng không làm một tên hợp lệ chưa bao giờ được định nghĩa tự kết thúc. Nếu đầu vào còn pending mãi, chờ toàn bộ trạng thái vẫn không xong. Chính sách chờ là việc của ứng dụng, không được thay bằng tên của một Promise combinator.

## 5. Thời hạn chờ, hủy lượt và định nghĩa toàn trang

### 5.1. Timeout là kết quả của người chờ

Một wrapper có thể từ chối sau một khoảng chờ đã chọn. `Promise.race` chỉ chọn kết quả settle sớm hơn, không cung cấp lệnh dừng bên còn lại; [thuật toán ECMAScript về Promise.race](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise.race) không phải API hủy công việc.

Ví dụ dưới đây dùng wrapper có dọn timer tường minh để dễ theo dõi quyền sở hữu. Cần đọc timeout là “ứng dụng ngừng chờ theo chính sách”, không phải “định nghĩa chắc chắn không bao giờ xuất hiện”.

Timer cũng không phải đồng hồ thời gian thực. [WHATWG về timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers) lưu ý callback có thể trễ do các công việc khác. Vì vậy, lab không yêu cầu so khớp một mốc mili giây chính xác trong nhật ký.

### 5.2. AbortSignal không phải tham số của whenDefined

Không có dạng chuẩn `whenDefined(name, { signal })` để ngừng theo dõi một tên. Lab xây một wrapper cho **người chờ của view**, không thêm khả năng hủy vào registry.

Khi người dùng đóng vùng học:

- View cũ mất quyền cập nhật giao diện.
- Tác vụ chuẩn bị riêng của view nhận AbortSignal và có thể dọn timer của chính nó.
- Công việc đăng ký dùng chung vẫn có thể chạy đến cuối.
- Một định nghĩa đã có không bị gỡ khỏi registry.

Điều này rất khác việc tải dữ liệu riêng cho một view. Nếu một trang có hai vùng cùng dùng một loại phần tử, đóng vùng thứ nhất không được phá phần tử cần cho vùng thứ hai.

### 5.3. Đừng hứa giải phóng mọi thứ ngay khi hủy

Gắn `then` vào một Promise pending có thể giữ callback cho tới khi Promise đó settle. Wrapper hủy được có thể ngừng cập nhật DOM và bỏ listener abort, nhưng không rút được reaction đã gắn vào Promise chuẩn.

Trong lab:

- Một barrier định nghĩa duy nhất được tạo cho vòng đời trang.
- Một thời hạn áp dụng cho barrier đó, không tạo vô hạn các subscription mới vào tên chưa được định nghĩa.
- Mỗi view có một wrapper theo dõi và bị hủy khi đóng.
- Wrapper có thể còn reaction chờ Promise nguồn, nhưng Promise nguồn của coordinator sẽ settle theo kết quả hoặc thời hạn của nó, khi timer được thực thi.
- Promise gốc của registry cho tên thiếu vẫn có thể pending; lab không tuyên bố đã “xóa” nó.

Giới hạn đó đủ cho phòng thực hành hữu hạn này. Một ứng dụng có tải/đóng rất nhiều màn hình cần thiết kế cache và listener lifecycle cẩn thận, không chỉ thêm `AbortController` ở bề mặt.

### 5.4. Sơ đồ quyền sở hữu của lượt mở

Sơ đồ đọc theo đường điều phối, không khẳng định thứ tự callback nâng cấp native. “Thời hạn” ở đây chỉ bao đường định nghĩa; tác vụ `prepare` có hợp đồng riêng.

```mermaid
flowchart TD
  A["Mở view mới và đóng view cũ"] --> B["Tạo instance, fallback và controller của view"]
  B --> C["Tham gia một công việc định nghĩa dùng chung"]
  C --> D{"Bộ nạp và mọi tên cần thiết hoàn tất trong hạn?"}
  D -->|"Lỗi hoặc hết hạn"| E{"View còn sở hữu vùng mount?"}
  E -->|"Có"| F["Báo lỗi và giữ fallback"]
  E -->|"Không"| G["Bỏ tác động từ lượt cũ"]
  D -->|"Có"| H{"View còn sở hữu vùng mount?"}
  H -->|"Không"| G
  H -->|"Có"| I{"Instance đúng loại và có API prepare?"}
  I -->|"Không"| F
  I -->|"Có"| J["Chờ tác vụ riêng với signal của view"]
  J --> K{"View còn quyền sau await?"}
  K -->|"Không"| G
  K -->|"Có, tác vụ lỗi"| F
  K -->|"Có, tác vụ xong"| L["Công bố nội dung của lượt hiện tại"]
  F --> M["Chỉ chủ sở hữu hiện tại được bỏ busy"]
  L --> M
  N["Đóng hoặc thay view"] --> O["Thu hồi quyền và abort tác vụ hợp tác"]
  O --> G
  O --> P["Định nghĩa dùng chung vẫn có thể tới sau"]
```

## 6. Ví dụ hoàn chỉnh: mở vùng học trước khi hai định nghĩa có mặt

### 6.1. Dữ kiện và hành vi cần quan sát

Trang có hai custom element:

- `lesson-summary-demo` nhận tên bài qua `prepare` và hiển thị tóm tắt.
- `lesson-progress-demo` nhận tiến độ `2/5`, mô phỏng chuẩn bị cục bộ rồi hiển thị kết quả.

Có ba chế độ đăng ký, được chốt ở lần mở đầu tiên:

| Chế độ | Công việc mô phỏng | Kết quả điều phối dự kiến |
| --- | --- | --- |
| Bình thường | Đăng ký hai tên sau các độ trễ khác nhau | Chờ hai định nghĩa rồi chờ hai instance |
| Định nghĩa thứ hai tới muộn | Tên tiến độ được đăng ký sau thời hạn của coordinator | Hiển thị lỗi chờ; định nghĩa vẫn có thể tới sau |
| Bộ nạp báo lỗi | Tên tiến độ không được đăng ký; Promise bộ nạp từ chối | Thoát nhánh lỗi thay vì chờ registry vô hạn |

Số mili giây chỉ tạo khoảng cách giữa các nhánh. Không dùng chúng để khẳng định hiệu năng hay lịch xử lý tuyệt đối của trình duyệt.

**Phạm vi sở hữu:** bộ điều phối quản lý vùng `mount` và hai node con được tạo ra. Component quản lý cây shadow của chính nó. Không có mã bên ngoài thay node con, sửa prototype hoặc đăng ký cùng các tên lab. Nội dung chỉ là chuỗi cố định và dữ liệu giả, không nhận HTML từ mạng.

**Đường người dùng:** chọn chế độ, bấm mở, có thể đóng trong lúc chờ, rồi mở một view mới. Muốn thử chế độ đăng ký khác thì tải lại toàn trang: việc đăng ký không phải trạng thái có thể reset bằng cách xóa DOM.

### 6.2. Tệp HTML tự chứa

Lưu toàn bộ khối sau thành một tệp `when-defined-lab.html` rồi mở bằng trình duyệt có Custom Elements và AbortController. Cho phép script nội tuyến trong môi trường lab. Trang không cần máy chủ hoặc kết nối Internet.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chờ định nghĩa Web Components</title>
  <style>
    body {
      margin: 2rem auto;
      padding: 0 1rem;
      max-width: 54rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #16233a;
      background: #f7f9fc;
    }
    button, select { font: inherit; margin: .3rem .4rem .3rem 0; }
    button { padding: .45rem .8rem; }
    :focus-visible { outline: 3px solid #1258b0; outline-offset: 3px; }
    #mount { border: 1px solid #9caec6; padding: 1rem; min-height: 6rem; }
    lesson-summary-demo, lesson-progress-demo {
      display: block;
      border-left: .3rem solid #436fa3;
      padding: .5rem .8rem;
      margin: .6rem 0;
    }
    #status { min-height: 3em; }
    #trace { max-height: 15rem; overflow: auto; background: white; }
    code { overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <h1>Mở vùng học trước khi định nghĩa hoàn tất</h1>
  <p id="mode-help">
    Chế độ được chốt ở lần mở đầu tiên.
    Tải lại trang để thử một chế độ đăng ký khác.
  </p>

  <label for="mode">Chế độ mô phỏng đăng ký</label>
  <select id="mode" aria-describedby="mode-help">
    <option value="normal">Bình thường</option>
    <option value="late">Định nghĩa thứ hai tới muộn</option>
    <option value="error">Bộ nạp báo lỗi</option>
  </select>

  <div>
    <button id="open" type="button">Mở vùng học mới</button>
    <button id="close" type="button" disabled>Hủy chờ và đóng vùng</button>
  </div>

  <p id="status" role="status" aria-live="polite">
    Chưa mở vùng học.
  </p>
  <section id="mount" aria-label="Nội dung vùng học">
    <p>Phần dự phòng: bài học về DOM và tiến độ 2 trên 5.</p>
  </section>

  <h2>Nhật ký kỹ thuật</h2>
  <p>Nhật ký không phải live region; trạng thái tác vụ nằm ở phía trên.</p>
  <ol id="trace"></ol>

  <script>
    "use strict";

    const modeInput = document.getElementById("mode");
    const openButton = document.getElementById("open");
    const closeButton = document.getElementById("close");
    const statusNode = document.getElementById("status");
    const mount = document.getElementById("mount");
    const traceNode = document.getElementById("trace");

    const names = Object.freeze([
      "lesson-summary-demo",
      "lesson-progress-demo"
    ]);

    function trace(message) {
      const item = document.createElement("li");
      item.textContent = message;
      traceNode.append(item);
      while (traceNode.childElementCount > 40) {
        traceNode.firstElementChild.remove();
      }
    }

    function abortError() {
      return new DOMException("Lượt xem đã đóng.", "AbortError");
    }

    function delayForView(ms, signal) {
      return new Promise((resolve, reject) => {
        if (signal.aborted) {
          reject(abortError());
          return;
        }
        let timer;
        const cleanup = () => {
          clearTimeout(timer);
          signal.removeEventListener("abort", onAbort);
        };
        const onAbort = () => {
          cleanup();
          reject(abortError());
        };
        signal.addEventListener("abort", onAbort, { once: true });
        timer = setTimeout(() => {
          cleanup();
          resolve();
        }, ms);
      });
    }

    class LessonSummary extends HTMLElement {
      constructor() {
        super();
        const root = this.attachShadow({ mode: "open" });
        this.output = document.createElement("p");
        this.output.append(document.createElement("slot"));
        root.append(this.output);
      }

      async prepare(record, signal) {
        if (signal.aborted || !this.isConnected) throw abortError();
        this.output.textContent = "Bài đang học: " + record.title + ".";
      }
    }

    class LessonProgress extends HTMLElement {
      constructor() {
        super();
        const root = this.attachShadow({ mode: "open" });
        this.output = document.createElement("p");
        this.output.append(document.createElement("slot"));
        root.append(this.output);
      }

      async prepare(record, signal) {
        await delayForView(450, signal);
        if (signal.aborted || !this.isConnected) throw abortError();
        this.output.textContent =
          "Tiến độ minh họa: " + record.completed + "/" + record.total + ".";
      }
    }

    function registerAfter(name, Constructor, ms) {
      return new Promise((resolve, reject) => {
        setTimeout(() => {
          try {
            const existing = customElements.get(name);
            if (existing && existing !== Constructor) {
              throw new Error("Tên lab đã có định nghĩa khác: " + name);
            }
            if (!existing) customElements.define(name, Constructor);
            trace("Đã có định nghĩa: " + name);
            resolve();
          } catch (error) {
            reject(error);
          }
        }, ms);
      });
    }

    function loadDefinitions(mode) {
      // Công việc dùng chung cho trang, không nhận signal của một view.
      const summaryJob = registerAfter(names[0], LessonSummary, 350);
      const progressJob = mode === "error"
        ? Promise.reject(new Error("Bộ nạp mô phỏng không đăng ký được tiến độ."))
        : registerAfter(
            names[1],
            LessonProgress,
            mode === "late" ? 2600 : 700
          );
      return Promise.all([summaryJob, progressJob]);
    }

    function withinDeadline(source, ms) {
      return new Promise((resolve, reject) => {
        const timer = setTimeout(() => {
          const error = new Error("Hết thời hạn chờ định nghĩa của lab.");
          error.name = "TimeoutError";
          reject(error);
        }, ms);

        Promise.resolve(source).then(
          (value) => {
            clearTimeout(timer);
            resolve(value);
          },
          (error) => {
            clearTimeout(timer);
            reject(error);
          }
        );
      });
    }

    let definitionJob = null;

    function ensureDefinitions() {
      if (definitionJob) return definitionJob;

      const mode = modeInput.value;
      modeInput.disabled = true;
      trace("Bắt đầu công việc đăng ký dùng chung, chế độ: " + mode);

      const definitionSignals = Promise.all(
        names.map((name) => customElements.whenDefined(name))
      );
      const loading = loadDefinitions(mode);

      definitionJob = withinDeadline(
        Promise.all([definitionSignals, loading]).then(
          ([constructors]) => constructors
        ),
        1800
      );
      return definitionJob;
    }

    function observeForView(source, signal) {
      return new Promise((resolve, reject) => {
        if (signal.aborted) {
          // View đã đóng nhưng nguồn vẫn cần có handler nhận lỗi.
          Promise.resolve(source).catch(() => {});
          reject(abortError());
          return;
        }
        const cleanup = () => {
          signal.removeEventListener("abort", onAbort);
        };
        const onAbort = () => {
          cleanup();
          reject(abortError());
        };
        signal.addEventListener("abort", onAbort, { once: true });
        Promise.resolve(source).then(
          (value) => {
            cleanup();
            if (signal.aborted) reject(abortError());
            else resolve(value);
          },
          (error) => {
            cleanup();
            reject(error);
          }
        );
      });
    }

    let currentView = null;
    let nextId = 0;

    function owns(view) {
      return currentView === view &&
        !view.controller.signal.aborted &&
        view.root.parentNode === mount;
    }

    function disposeCurrent() {
      if (!currentView) return;
      const old = currentView;
      currentView = null;
      old.controller.abort();
      old.root.remove();
      trace("Đóng view " + old.id + "; không gỡ định nghĩa.");
    }

    async function openView() {
      disposeCurrent();

      const root = document.createElement("div");
      const summary = document.createElement(names[0]);
      const progress = document.createElement(names[1]);
      summary.textContent = "Tóm tắt dự phòng: bài học về DOM.";
      progress.textContent = "Tiến độ dự phòng: 2 trên 5.";
      root.append(summary, progress);
      root.setAttribute("aria-busy", "true");

      const view = {
        id: ++nextId,
        root,
        controller: new AbortController()
      };
      currentView = view;
      mount.replaceChildren(root);
      closeButton.disabled = false;
      statusNode.textContent = "Đang chờ định nghĩa cho vùng học " + view.id + ".";
      trace("Mở view " + view.id);

      const signal = view.controller.signal;
      try {
        const [Summary, Progress] = await observeForView(
          ensureDefinitions(), signal
        );
        if (!owns(view)) return;

        if (!(summary instanceof Summary) ||
            !(progress instanceof Progress) ||
            typeof summary.prepare !== "function" ||
            typeof progress.prepare !== "function") {
          throw new Error("Instance không đáp ứng hợp đồng của lab.");
        }

        trace("View " + view.id + ": đã qua barrier định nghĩa.");
        statusNode.textContent =
          "Định nghĩa đã có; đang chuẩn bị dữ liệu vùng học " + view.id + ".";

        await observeForView(
          Promise.all([
            summary.prepare({ title: "DOM và sự kiện" }, signal),
            progress.prepare({ completed: 2, total: 5 }, signal)
          ]),
          signal
        );
        if (!owns(view)) return;

        statusNode.textContent = "Vùng học " + view.id + " đã có nội dung 2/5.";
        trace("View " + view.id + ": hai tác vụ prepare đã xong.");
      } catch (error) {
        if (!owns(view)) return;
        statusNode.textContent =
          "Không hoàn tất vùng học: " + error.message +
          " Tải lại trang nếu muốn thử chế độ khác.";
        trace("View " + view.id + ": " + error.name);
      } finally {
        if (owns(view)) root.setAttribute("aria-busy", "false");
      }
    }

    function closeView() {
      disposeCurrent();
      closeButton.disabled = true;
      statusNode.textContent =
        "Đã đóng vùng học. Định nghĩa dùng chung vẫn có thể hoàn tất.";
    }

    if (!("customElements" in window) ||
        typeof customElements.whenDefined !== "function" ||
        !("AbortController" in window)) {
      openButton.disabled = true;
      modeInput.disabled = true;
      statusNode.textContent =
        "Môi trường thiếu API cần cho lab; nội dung dự phòng vẫn có ở dưới.";
    } else {
      openButton.addEventListener("click", openView);
      closeButton.addEventListener("click", closeView);
    }
  </script>
</body>
</html>
```

### 6.3. Đầu ra bình thường

Ở chế độ bình thường, nhật ký cần cho thấy các mốc có ý nghĩa:

1. Mở một view và khởi động công việc đăng ký dùng chung.
2. Hai thông báo “Đã có định nghĩa” xuất hiện.
3. View hiện hành đi qua barrier.
4. Bộ điều phối chờ `prepare` của cả hai component.
5. Trạng thái báo có nội dung `2/5` và `aria-busy` về `false`.

Không bắt buộc khẳng định mọi dòng nhật ký sẽ có cùng khoảng cách thời gian. Đặc biệt, sau khi đóng rồi mở lại, công việc dùng chung có thể đã hoàn tất trước khi view mới được tạo.

Nội dung dự phòng nằm trong light DOM. Constructor dùng một `slot` trong shadow tree để tiếp tục hiển thị dự phòng. Chỉ khi `prepare` đặt nội dung bằng chữ thì slot của component đó được thay trong cây shadow do component sở hữu. Đây là một lựa chọn giữ trang còn thông tin trong khi chờ, không phải một mẫu thiết kế UI duy nhất.

### 6.4. Vì sao có cả loading và definitionSignals?

`loading` báo công việc đăng ký do lab khởi động có hoàn thành đúng hợp đồng hay không. `definitionSignals` biểu diễn hai tên mà màn hình cần. Việc ghép chúng cho phép nhánh “bộ nạp lỗi” thoát sớm và nhánh “tên không bao giờ được định nghĩa” bị chặn bởi thời hạn.

Không nên thay thế nhánh lỗi bằng `catch(() => undefined)` rồi tiếp tục như thành công. Khi đó mã sau barrier có thể gọi API trên một node chưa nâng cấp và làm lỗi xuất hiện xa nguyên nhân.

Trong lab, mọi tên và class đều do cùng một trang sở hữu. `registerAfter` từ chối nếu thấy cùng tên đã trỏ tới constructor khác, thay vì im lặng dùng một API không được kiểm soát. Việc cache `definitionJob` cũng ngăn nút mở tạo thêm hai lịch đăng ký sau mỗi lần bấm.

### 6.5. Vì sao không gọi upgrade ở đường bình thường?

View đã được gắn vào `mount`. Cơ chế custom element của trình duyệt xử lý đường nâng cấp khi định nghĩa xuất hiện hoặc khi phần tử phù hợp được kết nối. Bộ điều phối vẫn kiểm tra từng instance trước khi gọi API riêng.

Gọi `upgrade` một lần nữa trên cây đã phù hợp không phải cơ chế đợi `prepare`. Nếu sửa lab để dựng toàn bộ cây detached rồi muốn gọi API trước khi gắn, hãy dùng đúng đường tách biệt: chờ định nghĩa, yêu cầu nâng cấp cây bằng registry phù hợp, kiểm tra instance, và chỉ gọi phương thức hỗ trợ detached. `prepare` của lab cố ý yêu cầu `isConnected`, nên không phù hợp để gọi sớm khi cây còn detached.

Đây là lý do không “sửa lỗi” bằng cách thêm `upgrade` ở mọi chỗ: trước hết phải biết API instance có yêu cầu kết nối hay không.

### 6.6. Đóng rồi mở lại: tên toàn trang, dữ liệu theo view

Hãy mở ở chế độ bình thường rồi đóng ngay trong lúc chờ. Nhật ký có thể tiếp tục báo định nghĩa đã có; đó là hành vi dự kiến. View cũ không được hiện thông báo thành công trở lại.

Khi mở view mới:

- Nó tạo hai instance mới, không tái sử dụng node đã đóng.
- Nó tham gia cùng `definitionJob`.
- Nó có controller riêng cho `prepare`.
- `owns(view)` chặn phần tiếp tục cũ trước các cập nhật của coordinator.
- Timer chuẩn bị tiến độ của view bị đóng được `delayForView` dọn bằng signal.

Có hai lớp bảo vệ nhưng hai trách nhiệm khác nhau. Signal yêu cầu tác vụ riêng hợp tác dừng; kiểm tra chủ sở hữu xác định ai còn quyền sửa trạng thái trang sau mỗi `await`. Không được bỏ kiểm tra chủ sở hữu chỉ vì đã tạo một controller.

### 6.7. Lỗi và tới muộn không bị giả làm thành công

Ở chế độ lỗi, barrier có thể từ chối trước khi timer đăng ký tóm tắt chạy xong. Timer đó vẫn có thể đăng ký tên tóm tắt sau đó. Phần đăng ký tiến độ không được thực hiện. Nội dung dự phòng không bị xóa bởi nhánh lỗi, và trạng thái nói rõ không hoàn tất.

Ở chế độ tới muộn, thời hạn coordinator có thể kết thúc trước lúc tên tiến độ xuất hiện. Khi tên tới sau, registry có định nghĩa đó, nhưng `definitionJob` đã từ chối và không tự biến lại thành thành công. Lab giữ chính sách đơn giản: muốn làm một lượt đăng ký khác thì tải lại trang.

Một sản phẩm có thể cung cấp “thử lại” thông minh hơn, nhưng cần định nghĩa rõ:

- Thử lại việc tải, hay chỉ kiểm tra các tên đã có?
- Những định nghĩa thành công trước đó được giữ thế nào?
- Một tên đã đăng ký nhưng sai phiên bản có được phát hiện không?
- View nào nhận kết quả, và dữ liệu nào vẫn còn hiện hành?
- Kết quả timeout cũ có được ghi đè trạng thái của lượt thử mới không?

Không thể dùng `delete customElements[name]` hoặc xóa node để reset registry. Khả năng phục hồi của ứng dụng phải dựa trên hợp đồng đã thiết kế, không dựa vào một API gỡ định nghĩa không tồn tại ở đây.

## 7. Các bất biến để đọc và sửa coordinator

Thay vì cố nhớ mọi dòng mã, hãy viết ra những điều phải luôn đúng.

### 7.1. Bất biến đăng ký

Trong vòng đời trang, `ensureDefinitions` chỉ khởi động bộ nạp một lần. Giá trị mode được chốt ở lần đầu. Mỗi lần mở sau đó tham gia kết quả của cùng một công việc, kể cả khi kết quả là từ chối.

Đây là chính sách của lab, không phải hạn chế rằng mọi bộ nạp trong thực tế chỉ được thử một lần.

### 7.2. Bất biến quyền cập nhật

Chỉ view đồng thời là `currentView`, chưa bị abort và vẫn nằm đúng vùng mount mới được cập nhật trạng thái chung hoặc bỏ busy.

Nếu một nhánh cũ đi vào `finally` sau khi view mới đã bắt đầu, `owns` ngăn nó bỏ trạng thái bận của view mới. Đây là một lỗi dễ bỏ sót khi chỉ đặt một biến boolean `loading` toàn trang.

### 7.3. Bất biến dữ liệu

Thông tin “DOM và sự kiện, 2/5” là dữ liệu của lượt. Constructor không tự tìm dữ liệu đó từ tài liệu toàn cục. Cùng một loại component có thể có nhiều instance mà không cần registry mới cho mỗi bản ghi.

Không đặt dữ liệu cá nhân hay dữ liệu lớn vào tên custom element để “tạo một Promise chờ riêng”. Tên là định danh loại phần tử; readiness theo tác vụ cần Promise riêng của tác vụ đó.

### 7.4. Bất biến hiệu ứng

Đăng ký dùng chung không có signal của view. Chuẩn bị tiến độ lại có signal và dọn timer của chính nó. Nhờ phân chia này, người đọc biết thao tác đóng có thể và không thể dừng việc gì.

Nếu thay timer chuẩn bị bằng một API không hỗ trợ hủy, signal có thể chỉ chặn kết quả được sử dụng. Phải nói rõ sự khác biệt, thay vì báo rằng tác vụ nền chắc chắn đã ngừng.

### 7.5. Bất biến trải nghiệm

Thông báo tác vụ có vùng ổn định bên ngoài root bận. Nhật ký kỹ thuật không phát từng dòng qua live region. Bản thân lời gọi `whenDefined` không chuyển focus; lab cũng không chuyển focus khi nội dung xuất hiện.

Các lựa chọn này cần được thử với đường bàn phím và AT thật. Quan sát thuộc tính `aria-busy` trong DOM không chứng minh thông báo đã được người dùng tiếp nhận như mong muốn.

## 8. Khi đem ý tưởng vào ứng dụng nhiều màn hình

### 8.1. Đặt cache đúng tầng

Một module quản lý định nghĩa có thể dùng chung giữa nhiều màn hình. Controller cho view, dữ liệu bản ghi và thông báo “đang mở” thì phải thuộc màn hình hoặc phiên tác vụ.

Nếu đặt cả controller vào cache dùng chung, một màn hình đóng có thể làm hỏng màn hình khác. Nếu không cache công việc đăng ký, mỗi render có thể khởi động lại cùng side effect hoặc gây tranh chấp `define`. Chọn cache theo **quyền sở hữu**, không chỉ theo mong muốn giảm vài dòng mã.

### 8.2. Khai báo API sẵn sàng thay vì đợi sự kiện dễ bỏ lỡ

Một component có thể phát sự kiện “đã sẵn sàng”. Nếu consumer chỉ bắt đầu lắng nghe sau khi sự kiện đã xảy ra, nó sẽ chờ một lần phát không bao giờ tới nữa. Với tín hiệu chỉ xảy ra một lần, một Promise hoặc phương thức có thể truy vấn trạng thái thường dễ ghép hơn.

Nếu dùng sự kiện, cần chính sách bù: trạng thái hiện tại đọc ở đâu, listener được gắn khi nào và có cần phát lại cho consumer đến muộn không. Không được suy rằng `whenDefined` sẽ lưu hộ sự kiện riêng của component.

### 8.3. Phụ thuộc lẫn nhau phải có điểm kết thúc hữu hạn

Nếu component A chỉ resolve `ready` sau B, còn B lại đợi `ready` của A, đăng ký cả hai thành công vẫn không giải được chu kỳ. `whenDefined` chỉ giúp gỡ phụ thuộc vào **thứ tự định nghĩa**, không giải mọi chu kỳ khởi tạo ứng dụng.

Cách rà soát thực tế là lập sơ đồ bằng các điều kiện cụ thể: “A đã có API”, “B nhận cấu hình”, “A có dữ liệu”. Một điều kiện chung chung tên `ready` dễ che vòng lặp hơn những điều kiện có nghĩa hẹp.

### 8.4. Định nghĩa không phải ranh giới tin cậy

Sự tồn tại của một tên trong registry không chứng minh mã đó do đúng nhà phát triển cung cấp, đáp ứng đầy đủ API phiên bản mong muốn hay đã qua kiểm thử. Lab kiểm tra constructor trùng và phương thức để phát hiện sai hợp đồng trong phạm vi trang do mình sở hữu; đó không phải cơ chế phân quyền.

Khi dùng thư viện, quản lý nguồn mã và phiên bản bằng quy trình dự án. Đừng dùng `whenDefined` như một bước “xác thực” mã bên ngoài, và đừng nhận tên phần tử bất kỳ từ dữ liệu không được kiểm soát rồi chờ chúng không giới hạn.

## 9. Kiểm thử bằng đúng lớp bằng chứng

### 9.1. Kiểm tra cấu trúc và cú pháp

Trước khi mở trang:

- Tên trong manifest phải khớp tên truyền cho `define` và tên dùng tạo node.
- Các ID HTML là duy nhất; nhãn và mô tả trỏ đúng.
- Không có network request, lưu trữ hay import ngoài dự kiến trong lab.
- Mỗi Promise khởi động ở handler đều được bắt lỗi ở đường điều phối.
- Tệp chứa đầy đủ đoạn script, không cắt mất khối `try/catch/finally`.
- Mọi nhánh dùng `prepare` phải kiểm tra hợp đồng instance trước.

Parse thành công chỉ nói mã có cú pháp hợp lệ trong engine kiểm tra. Nó không xác nhận quá trình nâng cấp native hoặc Shadow DOM.

### 9.2. Bộ ca thao tác trên trình duyệt

Bảng sau là **kế hoạch kiểm thử**, không phải nhật ký đã chạy:

| Ca | Thiết lập và thao tác | Kỳ vọng cần quan sát |
| --- | --- | --- |
| Mở bình thường | Tải mới, chọn bình thường, bấm mở | Hai định nghĩa xuất hiện; sau prepare có nội dung 2/5 |
| Tên đã có | Sau thành công, đóng rồi mở | Không khởi động lại bộ nạp; instance mới được chuẩn bị |
| Đóng trước định nghĩa | Mở rồi đóng ngay | Không có thành công của view cũ; định nghĩa dùng chung có thể tới sau |
| Đổi view khi còn chờ | Bấm mở lần nữa trước khi xong | View mới sở hữu trạng thái; view cũ không bỏ busy của view mới |
| Đóng trong prepare | Chờ mốc “đang chuẩn bị” rồi đóng | Timer chuẩn bị riêng được hủy, không hồi sinh node |
| Bộ nạp lỗi | Tải mới, chọn lỗi, mở | Báo không hoàn tất; không chờ tên thiếu mãi ở coordinator |
| Định nghĩa tới muộn | Tải mới, chọn tới muộn, mở | Có nhánh timeout khi callback đó được xử lý trước; định nghĩa muộn không đổi kết quả coordinator cũ |
| Mode bị khóa | Mở lần đầu rồi quan sát select | Chế độ đã chốt, không tạo kỳ vọng lần sau sẽ nạp kiểu khác |
| Không đánh cắp focus | Dùng bàn phím bấm mở, chờ hoàn tất | Focus không tự nhảy vào nội dung mới |
| Mở nhiều lần liên tiếp | Bấm mở nhanh vài lần | Không có xung đột đăng ký do mỗi view tự gọi define |
| Registry sai hợp đồng | Trong bản lab riêng, đăng ký trước cùng tên bằng class khác | Đường xung đột báo lỗi, không im lặng dùng định nghĩa ngoài hợp đồng |
| Môi trường thiếu API | Dùng môi trường kiểm thử có kiểm soát | Thông báo thiếu API; dự phòng vẫn đọc được |

Đối với ca tới muộn, không kết luận test sai chỉ từ một mốc đồng hồ. Ghi thứ tự callback quan sát được và điều kiện tab foreground/background. Nếu máy đang bị nghẽn nặng, mở lại trong môi trường ổn định để quan sát nhánh; test logic nên điều khiển thứ tự hoàn thành bằng stub thay vì phụ thuộc duy nhất vào thời gian thực.

### 9.3. Mock chứng minh được gì?

Mock registry có thể trả các Promise do test điều khiển. Nhờ đó kiểm tra được:

- Chờ cả hai tên thay vì tên đầu tiên.
- Lỗi bộ nạp được truyền về.
- View đã đóng không ghi trạng thái thành công.
- Kết quả cũ không thay trạng thái view mới.
- Timeout là kết quả ổn định, dù nguồn hoàn tất muộn.
- Đóng view không gọi một lệnh “undefine” giả.

Mock không chứng minh browser sẽ gọi constructor, phản ứng nâng cấp hoặc callback kết nối theo đúng thứ tự. Nếu test tự gắn `prepare` vào một object rồi gọi nó, test chỉ xác nhận logic coordinator với object đó.

Một báo cáo trung thực tách “parse PASS”, “logic với mock PASS”, “browser chưa chạy”, “bàn phím chưa chạy” và “AT chưa chạy”. Không gộp tất cả thành “Web Component hoạt động đúng trên mọi trình duyệt”.

## Lỗi thường gặp và cách sửa

| Cách làm dễ sai | Biểu hiện | Hướng sửa |
| --- | --- | --- |
| Dùng delay cố định để đoán định nghĩa đã có | Lỗi chỉ xuất hiện trên máy khác | Chờ điều kiện registry, không đoán bằng thời gian |
| Chỉ gọi `whenDefined` mà không có bên khởi động bộ nạp | Pending không có đường tiến triển | Xác định chủ sở hữu việc nạp/đăng ký |
| Đợi định nghĩa xong mới bắt đầu bộ nạp tạo định nghĩa đó | Chu kỳ chờ do chính mã gây ra | Khởi động bộ nạp trước khi await điều kiện của nó |
| Tên sai chính tả nhưng vẫn hợp lệ | Không reject và không có kết quả | Manifest hữu hạn, chẩn đoán tên, thời hạn phù hợp |
| Chỉ bắt lỗi `whenDefined` | Module lỗi nhưng UI vẫn chờ | Ghép cả Promise bộ nạp vào điều phối |
| Coi constructor là một node | Truy cập DOM trên sai đối tượng | Giữ riêng constructor và instance |
| Coi định nghĩa là readiness của dữ liệu | Gọi tác vụ khi dữ liệu còn thiếu | API readiness hoặc phương thức prepare có hợp đồng riêng |
| Tạo mới công việc đăng ký ở mỗi render | Lịch timer trùng hoặc lỗi define | Cache công việc ở tầng sở hữu registry/module |
| Hủy view rồi nghĩ đã hủy định nghĩa | Các view khác bị thiết kế phụ thuộc sai | Tách tác vụ dùng chung với tác vụ theo view |
| Chỉ có signal nhưng không kiểm tra chủ sở hữu | finally cũ thay busy của lượt mới | Kiểm tra ownership sau mỗi await và trước tác động chung |
| Dùng timeout như một API xóa Promise/registry | Callback còn tới sau bị coi là lỗi bất thường | Chấp nhận kết quả muộn và chặn tác động không còn quyền |
| Ẩn toàn bộ nội dung trong lúc chờ | Màn hình trắng khi phụ thuộc không có | Giữ dự phòng có nghĩa và đường lỗi nhìn thấy |
| Quét mọi custom tag ngoài vùng sở hữu | Widget không liên quan giữ màn hình | Chờ đúng manifest/phạm vi mình chịu trách nhiệm |
| Báo mock PASS thành browser/AT PASS | Báo cáo nhiều hơn điều đã quan sát | Tách lớp bằng chứng và ghi rõ phần chưa chạy |

Một mẹo chẩn đoán: khi gặp lỗi, viết câu hỏi đang chờ thành một câu có chủ ngữ. “Registry X đã có tên Y chưa?” tốt hơn “component ready chưa?”. “View 4 còn quyền cập nhật mount không?” tốt hơn “Promise đó có xong chưa?”.

## Bài thực hành

Làm trên bản sao ngoại tuyến với dữ liệu giả. Mỗi bài độc lập; tải lại trang khi thay chính sách đăng ký.

### Bài 1. Thêm một instance, không thêm một tên

Tạo thêm một thẻ tiến độ hiển thị `4/5` trong cùng view. Không tạo tên custom element mới và không đăng ký class thêm lần nữa.

Cần tự đối chiếu:

- Manifest vẫn chỉ có hai tên.
- Mỗi instance có tác vụ prepare và signal theo cùng view.
- Thành công của view chỉ xuất hiện khi cả ba tác vụ cần thiết xong.
- Hai thẻ tiến độ không lấy nhầm dữ liệu của nhau.
- Đóng lúc chờ không để một instance cũ cập nhật vùng mới.

### Bài 2. Cho tóm tắt là bắt buộc, tiến độ là tùy chọn

Thiết kế lại chính sách để phần tóm tắt được dùng khi định nghĩa của nó có mặt, còn tiến độ giữ dự phòng nếu phần tùy chọn quá chậm.

Yêu cầu trước khi viết mã:

1. Viết hai trạng thái hoàn tất khác nhau: “nội dung chính sẵn sàng” và “phần tùy chọn có/không có”.
2. Chỉ rõ lỗi nào chặn tác vụ chính.
3. Không hiện thành công cho view đã đóng.
4. Không để một Promise tùy chọn pending giữ thông báo bận của toàn bộ màn hình mãi.
5. Nêu công việc nào vẫn có thể hoàn tất sau khi ngừng chờ phần tùy chọn.

### Bài 3. Phân biệt thiếu tên và thiếu phương thức

Trong các bản thử riêng:

- Một bản không đăng ký tên tiến độ.
- Một bản đăng ký đúng tên bằng component không có `prepare`.
- Một bản có `prepare` trả Promise nhưng không hoàn tất trong khoảng chờ tác vụ đã chọn.

Viết thông báo chẩn đoán khác nhau cho cả ba. Chỉ rõ thời hạn của lab hiện áp dụng cho **định nghĩa**, chưa phải một thời hạn tổng cho mọi `prepare` trong một component bất kỳ.

### Bài 4. Sửa chính sách thử lại sau khi định nghĩa tới muộn

Giữ nguyên việc không thể gỡ định nghĩa. Thiết kế một nút “Kiểm tra các tên đã có” sau timeout.

Bản thiết kế phải trả lời:

- Nút có khởi động lại bộ nạp hay không?
- Nếu hai tên đã có, constructor nào được chấp nhận?
- Nếu mới có một tên, có giữ dự phòng hay tiếp tục chờ?
- View cũ có được dùng lại không, hay tạo view mới?
- Làm sao kết quả kiểm tra mới không bị catch/finally cũ ghi đè?

### Bài 5. Viết một báo cáo kiểm thử có giới hạn rõ

Chọn ba ca: bình thường, đóng trong lúc chờ, lỗi bộ nạp. Với mỗi ca ghi:

- Đầu vào và cách đưa trang về trạng thái ban đầu.
- Kỳ vọng.
- Công cụ/môi trường đã dùng.
- Điều thực sự quan sát được.
- Điều chưa có bằng chứng.

Nếu chỉ chạy test với mock, báo cáo phải nói rõ native upgrade, focus bàn phím và thông báo AT chưa được xác nhận. Nếu có chạy trình duyệt thật, ghi tên/phiên bản và không mở rộng kết luận sang các môi trường chưa thử.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Trong `openView`, tạo thêm node trước khi gắn root, đặt fallback riêng, rồi đưa cả ba node vào root. Hai thẻ tiến độ dùng chung định nghĩa nhưng có đầu vào và kết quả riêng:

```js
const extraProgress = document.createElement(names[1]);
extraProgress.textContent = "Tiến độ dự phòng: 4 trên 5.";
root.append(summary, progress, extraProgress);
```

Đoạn trên **thay** lệnh `root.append(summary, progress)` cũ, không chạy cả hai. Sau barrier, mở rộng điều kiện kiểm tra API cho `extraProgress instanceof Progress` và `typeof extraProgress.prepare === "function"`; không vượt qua nhánh lỗi nếu thiếu một điều kiện. Thay nhóm prepare bằng:

```js
await observeForView(
  Promise.all([
    summary.prepare({ title: "DOM và sự kiện" }, signal),
    progress.prepare({ completed: 2, total: 5 }, signal),
    extraProgress.prepare({ completed: 4, total: 5 }, signal)
  ]),
  signal
);
if (!owns(view)) return;
statusNode.textContent =
  "Vùng học " + view.id + " đã có tóm tắt và hai tiến độ 2/5, 4/5.";
```

Giữ nguyên `finally` có `owns` và đường lỗi; manifest vẫn có hai tên, không thêm lời gọi `define`. Khi hủy, cả hai timer prepare nhận cùng signal của view nhưng mỗi timer tự dọn tài nguyên riêng. Tiêu chí đạt là hai output độc lập, không chỉ số Promise trong mảng; cần thử đóng giữa prepare và mở lượt mới để xem lượt cũ có bị chặn hay không.

### Đáp án bài 2

Một chính sách đầy đủ có thể chọn tóm tắt là bắt buộc, tiến độ tùy chọn được chờ tối đa 900 ms cho **đường tùy chọn**, theo timer ứng dụng. Đây là quyết định của bài giải, không phải thời hạn chuẩn của trình duyệt.

| Đường | Điều kiện để dùng | Khi lỗi hoặc hết hạn | Chủ sở hữu |
| --- | --- | --- | --- |
| Tóm tắt bắt buộc | Bộ nạp tóm tắt thành công, tên đúng constructor, instance hợp lệ và prepare xong | Báo chưa có nội dung chính; không báo thành công | View hiện hành |
| Tiến độ tùy chọn | Bộ nạp/tên/API/prepare của tiến độ đạt trong chính sách riêng | Giữ fallback 2/5, báo phần tăng cường chưa có; không đổi thành lỗi nội dung chính | Nhánh tùy chọn của cùng view |
| View đã đóng | Không có quyền công bố ở cả hai đường | Bỏ kết quả, hủy phần chuẩn bị có hợp tác | Không bên nào còn quyền cập nhật view đó |

Phải tách `loadDefinitions` thành hai job được cache theo định nghĩa và tạo hai barrier; không tái sử dụng barrier `Promise.all` bắt buộc cả hai của lab nguyên bản. Khởi động cả hai đường có handler lỗi ngay từ đầu. Chờ đường chính độc lập, bỏ busy chính khi tóm tắt xong và view còn quyền. Đường tùy chọn có trạng thái riêng “đang chờ / có / giữ dự phòng”, không giữ busy toàn màn hình.

Khi hết hạn tùy chọn, đánh dấu lượt tùy chọn hết quyền, abort controller con nếu prepare hỗ trợ, rồi giữ fallback. Kiểm tra cả token tùy chọn lẫn `owns(view)` trước mọi cập nhật muộn. Định nghĩa dùng chung vẫn có thể đăng ký sau đó; không abort bộ nạp dùng chung chỉ vì nhánh view ngừng chờ. Cách tách này đáp ứng điều kiện chính mà không giấu lỗi hay giả rằng timeout đã dừng công việc nguồn.

### Đáp án bài 3

Ba chẩn đoán thuộc ba giai đoạn khác nhau:

1. **Không có định nghĩa tiến độ:** bộ nạp báo thất bại nếu biết lỗi; nếu bộ nạp hoàn thành mà tên vẫn thiếu, barrier định nghĩa hết hạn. Thông báo nêu tên cần thiết và giai đoạn “chờ đăng ký”; không gọi prepare.
2. **Có đúng tên nhưng thiếu prepare:** barrier có thể qua, nhưng kiểm tra instance/API thất bại ngay. Báo “instance không đáp ứng hợp đồng prepare”; chờ thêm định nghĩa không sửa được phương thức thiếu.
3. **Có prepare nhưng không hoàn tất:** đã qua hai bước trên và đang chờ tác vụ instance. Thời hạn 1800 ms nguyên bản **không bao** bước này. Nếu chưa thêm chính sách, ghi “đang chờ prepare; chưa có thời hạn tác vụ”, không gọi đó là timeout định nghĩa.

Nếu bổ sung thời hạn prepare, đặt giới hạn riêng quanh nhóm tác vụ và controller riêng cho nhóm đó; khi hết hạn, thu hồi token rồi abort nhóm nếu nó hợp tác. Mọi đường ghi DOM bên trong component cũng phải kiểm tra signal/token, vì chặn thông báo coordinator không tự dừng ghi nội bộ. Giữ handler cho nguồn hoàn tất muộn và báo đúng phạm vi: ngừng chờ không chứng minh tác vụ đã ngừng. Với mock, điều khiển riêng Promise định nghĩa và Promise prepare để chứng minh chẩn đoán không bị lẫn.

### Đáp án bài 4

Chọn nút “Kiểm tra các tên đã có” **không khởi động lại bộ nạp và không tạo lượt chờ whenDefined mới**. Nó lấy ảnh chụp trạng thái registry tại lần bấm bằng `get(names[0])`, `get(names[1])` rồi so sánh nghiêm ngặt với hai class lab:

| Ảnh chụp tại lần bấm | Quyết định |
| --- | --- |
| Cả hai constructor đúng | Tạo view mới, gắn hai instance mới rồi kiểm tra API và chạy prepare |
| Thiếu một hoặc cả hai tên | Giữ dự phòng, báo tên còn thiếu; lần bấm này kết thúc, không chờ ngầm |
| Một tên có constructor khác class lab | Báo xung đột hợp đồng; không nhận chỉ vì cùng tên |

Để triển khai, tách phần tạo view và phần “kiểm tra instance rồi prepare” thành hai hàm dùng chung. Handler mở gốc đi qua barrier đã cache; handler kiểm tra lại chỉ đi qua ảnh chụp đạt yêu cầu. Cả hai đều gọi `disposeCurrent` trước khi nhận view mới, dùng controller và ID mới, rồi giữ `owns` sau mỗi await/catch/finally. Nhánh thiếu tên có thể dựng view fallback mới với busy false để không để thông báo cũ chiếm chỗ.

Không gán lại `definitionJob` đã rejected thành một kết quả giả và không phục hồi node của view cũ. Nếu callback của lượt timeout chạy sau lần bấm, `owns(oldView)` sai nên không ghi trạng thái hoặc bỏ busy của view mới. Cách này chỉ kiểm tra định nghĩa đã tới; nó không phải cơ chế retry tải module thất bại hay thay phiên bản class đã đăng ký.

### Đáp án bài 5

Báo cáo chưa có lượt chạy thật phải dùng `NOT_RUN`, không điền PASS theo kỳ vọng. Một mẫu bàn giao hợp lệ trước khi chạy là:

| Ca | Đầu vào / đưa về ban đầu | Kỳ vọng | Công cụ và quan sát hiện có | Phần chưa có bằng chứng |
| --- | --- | --- | --- | --- |
| Bình thường | Tải mới, mode normal, bấm mở một lần | Hai tên có, hai prepare xong, output 2/5, busy false | Chưa chạy: NOT_RUN; chưa có nhật ký quan sát | Native upgrade, bàn phím, AT |
| Đóng khi chờ | Tải mới, mở rồi đóng trước barrier | View cũ không báo thành công; đăng ký dùng chung có thể tới sau | Chưa chạy: NOT_RUN; cần ghi thứ tự hành động và callback | Dọn timer thật, focus sau đóng và AT |
| Bộ nạp lỗi | Tải mới, mode error, mở | Báo lỗi có giai đoạn, giữ fallback, không kẹt busy | Chưa chạy: NOT_RUN; chưa có quan sát trình duyệt | Tương tác và thông báo thực tế |

Khi chạy mock, thay cột công cụ bằng engine/harness và thứ tự resolve/reject đã điều khiển; cột quan sát chỉ mô tả log/assertion thực sự có. Khi chạy trình duyệt, thêm tên/phiên bản, hệ điều hành, thao tác bàn phím và AT nếu đã thử, cùng actual so với expected và kết quả riêng từng lớp. Nếu đã chạy bình thường nhưng chưa chạy đóng/lỗi, chỉ cập nhật hàng có bằng chứng. Báo cáo mẫu không tự biến thành bằng chứng kiểm thử.

</details>

## Câu hỏi tự kiểm tra

1. Khi tên hợp lệ chưa được đăng ký và bộ nạp thất bại, vì sao chỉ catch Promise của whenDefined chưa đủ?
2. Promise trả về constructor có chứng minh mọi node cùng tên đã nâng cấp thành công và có dữ liệu chưa?
3. Vì sao Promise.allSettled không tự giải được một tên hợp lệ chờ mãi?
4. Đóng view sau khi bắt đầu đăng ký dùng chung có thể thu hồi những quyền nào, và không thể gỡ điều gì?
5. Vì sao cần kiểm tra owns trong finally dù đã kiểm tra ngay sau await?
6. Sau timeout, định nghĩa tới muộn có thể tồn tại trong registry trong khi definitionJob vẫn rejected không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Promise của registry theo dõi một tên, không theo dõi bộ nạp. Nếu tên không bao giờ được đăng ký, nó có thể pending dù bộ nạp đã lỗi; coordinator cần nhận cả lỗi bộ nạp và chính sách giới hạn chờ.
2. Không. Constructor là định nghĩa loại; một instance còn cần đáp ứng đường nâng cấp/kết nối và hợp đồng API. Readiness dữ liệu là điều kiện riêng, nên lab kiểm tra từng node rồi chờ prepare.
3. allSettled chỉ hoàn tất sau khi mọi đầu vào settle. Đầu vào pending không có kết quả để gom; cần chính sách phạm vi và giới hạn chờ, không chỉ đổi combinator.
4. Có thể thu hồi quyền cập nhật view, abort wrapper người chờ và yêu cầu tác vụ riêng hợp tác dừng. Không có API undefine ở đây; bộ nạp dùng chung cùng định nghĩa đã đăng ký không bị xóa bởi việc bỏ node.
5. Một lỗi hoặc việc thay view có thể đưa luồng qua catch/finally mà không qua nhánh thành công sau await. Chỉ chủ sở hữu hiện hành được bỏ busy của root được quản lý; controller không thay phép kiểm quyền trên trạng thái chung.
6. Có. Timeout settle wrapper của coordinator một lần, không hủy source hoặc registry. Nguồn tới sau không đổi Promise đã rejected, nhưng công việc đăng ký vẫn có thể thêm định nghĩa; hai trạng thái trả lời hai câu hỏi khác nhau.

</details>

## Checklist trước khi xuất bản

- [ ] Manifest hữu hạn khớp tên define, tên tạo node và registry đích đã công bố.
- [ ] Tách bên khởi động bộ nạp khỏi bên chờ; không đặt bộ nạp sau await của chính định nghĩa nó tạo.
- [ ] Điều phối cả lỗi bộ nạp lẫn nhóm tên; giữ handler nhận lỗi cho công việc khởi động.
- [ ] Ghi riêng điều kiện định nghĩa, nâng cấp/kết nối và tác vụ instance, không gọi chung là ready.
- [ ] Kiểm tra loại instance và phương thức trước khi gọi prepare.
- [ ] Thời hạn nêu rõ bao giai đoạn nào và không hứa timer chạy đúng mốc tuyệt đối.
- [ ] Đăng ký dùng chung được cache ở tầng trang/module, không dùng signal của một view để phá các view khác.
- [ ] View có controller, ID và quyền sở hữu riêng; kiểm tra sau await và trong catch/finally.
- [ ] Tác vụ prepare hợp tác dọn timer hoặc công bố rõ giới hạn không thể dừng nguồn.
- [ ] Nhánh lỗi/timeout giữ fallback có nghĩa; đóng và mở lại không hồi sinh kết quả cũ.
- [ ] Thử hoặc ghi NOT_RUN riêng cho bàn phím, focus và thông báo AT, không suy từ aria-busy trong DOM.
- [ ] Báo cáo phân biệt parse, mock, native upgrade và quan sát người dùng; không coi registry là xác thực mã.

## 10. Điều cần mang theo

`whenDefined` hữu ích nhất khi được dùng như một **điều kiện hẹp, có tên rõ ràng** trong một coordinator rộng hơn. Nó bỏ nhu cầu đoán thứ tự định nghĩa, nhưng không thay vai trò của bộ nạp, kiểm tra instance hay readiness của dữ liệu.

Hãy giữ ba đường riêng biệt:

- **Đường định nghĩa:** tên, registry, bộ nạp và lỗi đăng ký.
- **Đường tác vụ:** instance, dữ liệu của lượt và Promise prepare.
- **Đường quyền cập nhật:** view hiện hành, hủy lượt và xử lý kết quả muộn.

Khi tách được ba đường đó, bạn có thể giải thích vì sao tên được đăng ký sau khi view đã đóng mà vẫn đúng, vì sao một timeout không xóa định nghĩa, và vì sao một test mock tốt vẫn chưa đủ chứng minh trải nghiệm Web Component trong trình duyệt thật.

## Tài liệu tham khảo

- [WHATWG HTML: CustomElementRegistry và whenDefined](https://html.spec.whatwg.org/multipage/custom-elements.html#dom-customelementregistry-whendefined): hợp đồng chuẩn của tên hợp lệ, Promise chờ và constructor trả về; dùng làm căn cứ cho barrier định nghĩa.
- [MDN: CustomElementRegistry.whenDefined](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/whenDefined): tra cú pháp và giá trị trả về khi triển khai consumer.
- [MDN: CustomElementRegistry.upgrade](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/upgrade): đối chiếu trường hợp cây detached cần nâng cấp trước khi kết nối.
- [MDN: Promise.all](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Promise/all): cách ghép phụ thuộc bắt buộc, thứ tự kết quả và giới hạn không tự hủy đầu vào.
- [ECMAScript: Promise.race](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise.race): phân biệt chọn kết quả settle sớm với việc hủy công việc nguồn.
- [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): hiểu giới hạn lịch thực thi khi dùng độ trễ mô phỏng và timeout.
