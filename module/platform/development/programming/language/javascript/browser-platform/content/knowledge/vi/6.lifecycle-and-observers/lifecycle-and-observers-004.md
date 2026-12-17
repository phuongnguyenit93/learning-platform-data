# Theo dõi khả năng hiển thị bằng IntersectionObserver

> **Trọng tâm bài học:** Chọn vùng xét và ngưỡng để phản ứng khi một phần tử giao với vùng cuộn, đồng thời đọc đúng các bản ghi bất đồng bộ. **Nguyên tắc cốt lõi:** Tín hiệu hình học không chứng minh người dùng đã đọc nội dung; việc ngừng quan sát cũng phải đi cùng việc dọn các tác vụ do ứng dụng tạo ra.

## Mục tiêu học tập

- Phân biệt vùng giao hình học, trạng thái `isIntersecting` và bằng chứng người dùng đã đọc.
- Cấu hình `root`, `rootMargin`, `threshold` phù hợp thẻ nội dung và sentinel.
- Tính `intersectionRatio` từ diện tích, xử lý cả bản ghi ban đầu và bản ghi rời vùng.
- Cập nhật nhiều target trong một callback mà không đếm trùng hoặc đo lại bố cục không cần thiết.
- Thiết kế luồng tải trang có khóa chống trùng, nhánh thử lại và nút thao tác thay thế.
- Kiểm chứng cleanup chặn callback, hủy tác vụ chờ và không ghi giao diện sau khi dừng.

Khi xây dựng giao diện JavaScript trong trình duyệt, ta thường cần biết một thẻ bài học đã đi vào vùng cuộn hay chưa, hoặc người dùng đã tới gần cuối danh sách để chuẩn bị trang dữ liệu tiếp theo. Tự gắn `scroll` rồi đo mọi phần tử ở mỗi sự kiện vừa khó quản lý vòng đời, vừa dễ tạo nhiều việc không cần thiết trên luồng chính.

`IntersectionObserver` cho phép đăng ký phần tử cần theo dõi và nhận thông báo bất đồng bộ khi trạng thái giao nhau đạt những ngưỡng đã chọn. Nó phù hợp với quyết định theo trạng thái, không phải phép đo từng pixel cho mọi khung hình. Callback JavaScript vẫn chạy trên luồng chính, vì vậy cần giữ callback ngắn. [MDN: Intersection Observer API](https://developer.mozilla.org/en-US/docs/Web/API/Intersection_Observer_API)

Sau bài này, bạn có thể chọn đúng `root`, `rootMargin`, `threshold`; đọc một `IntersectionObserverEntry`; theo dõi nhiều phần tử; và dọn observer cùng công việc bất đồng bộ khi giao diện bị tháo bỏ.

## Giao nhau về hình học không đồng nghĩa với người dùng đã nhìn thấy

Ba khái niệm cần tách biệt:

- **Target**: phần tử DOM được quan sát.
- **Root**: vùng tham chiếu. Trong trang thông thường, `root: null` sử dụng viewport; có thể truyền một phần tử chứa vùng cuộn riêng.
- **Intersection**: phần hình chữ nhật của target còn giao với vùng xét sau các bước cắt liên quan.

Trong cấu hình mặc định, đây không phải bộ kiểm tra phần tử có bị một hộp thoại che, có `opacity: 0`, hay thực sự được người dùng đọc. Không lấy `isIntersecting` làm bằng chứng hoàn thành bài học. Các tùy chọn kiểm tra hiển thị nâng cao như `trackVisibility` có chi phí và yêu cầu hỗ trợ riêng; hai ví dụ trong bài không phụ thuộc vào chúng. [MDN: tùy chọn quan sát](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/IntersectionObserver)

Đối với target có diện tích khác 0:

```text
intersectionRatio = diện tích intersectionRect / diện tích boundingClientRect
```

Ví dụ tự tính: target rộng 200 px, cao 100 px; vùng giao rộng 200 px, cao 40 px. Tỷ lệ là `8_000 / 20_000 = 0.4`, tức 40% diện tích target, không phải 40% diện tích viewport. Khi target có diện tích bằng 0, API quy ước tỷ lệ là 1 nếu `isIntersecting` đúng, ngược lại là 0. Vì vậy không suy luận kích thước hoặc số pixel từ riêng tỷ lệ. [MDN: intersectionRatio](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserverEntry/intersectionRatio)

`isIntersecting` thể hiện trạng thái giao nhau. Có trường hợp hai hình chữ nhật chỉ chạm mép: `isIntersecting` vẫn có thể là `true` dù `intersectionRatio` bằng 0. Nếu yêu cầu nghiệp vụ là “ít nhất 25% diện tích”, hãy kiểm tra cả trạng thái và tỷ lệ, không chỉ trạng thái. [W3C: thuật toán cập nhật quan sát](https://www.w3.org/TR/intersection-observer/#update-intersection-observations-algo)

```js
const enough = entry.isIntersecting && entry.intersectionRatio >= 0.25;
```

## Cấu hình một observer đúng mục đích

### Luồng từ quan sát đến cập nhật giao diện

```mermaid
flowchart TD
    C["Chọn root, margin và ngưỡng"] --> O["Đăng ký từng target"]
    O --> G["Trình duyệt đánh giá hình học"]
    G --> Q["Xếp bản ghi khi có trạng thái cần thông báo"]
    Q --> B["Callback nhận cả lô entries"]
    B --> L{"Thành phần còn hoạt động?"}
    L -->|Không| X["Bỏ cập nhật"]
    L -->|Có| R["Đọc target, tỷ lệ và trạng thái"]
    R --> U["Cập nhật nhãn hoặc yêu cầu tải có khóa"]
    D["Tháo thành phần"] --> S["Ngừng quan sát và hủy tác vụ chờ"]
    S --> X
```

Sơ đồ tách phần trình duyệt tính hình học khỏi callback của ứng dụng. Callback không phải một vòng lặp cuộn: sau một lần thông báo, chỉ những thay đổi đáp ứng chính sách quan sát mới tạo bản ghi tiếp theo. Khi tháo giao diện, cleanup cắt cả nguồn thông báo lẫn công việc đang chờ của ứng dụng.

```js
const observer = new IntersectionObserver(handleEntries, {
  root: null,
  rootMargin: "0px",
  threshold: [0, 0.25, 0.5, 0.75, 1],
});

// target phải là Element thực, không phải null hoặc NodeList.
observer.observe(target);
```

### Chọn root

- Dùng `null` cho các thẻ nằm trong luồng trang và cần so với viewport.
- Dùng phần tử vùng cuộn khi điều kiện là “đi vào khung danh sách này”. Trong ví dụ phía dưới, target nằm bên trong phần tử có `overflow: auto` được chọn làm root.
- Đừng nhầm root với target: observer không tự tìm tất cả phần tử con; vẫn phải gọi `observe()` cho từng target.

Một observer có thể theo dõi nhiều target với cùng cấu hình. `observe()` cũng tạo thông báo trạng thái ban đầu sau khi trình duyệt xử lý quan sát, kể cả target đang ở ngoài vùng xét. Nó không gọi callback đồng bộ ngay trong dòng `observe()`. Đừng khởi tạo ứng dụng với giả định rằng callback đầu tiên chắc chắn có `isIntersecting: true`. [MDN: observe()](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/observe)

### Chọn rootMargin

`rootMargin` điều chỉnh vùng hình học dùng để xét, không thay đổi CSS hoặc kích thước thật của root:

| Cấu hình | Ý định trong ứng dụng |
|---|---|
| `"0px"` | Xét vùng root không mở rộng |
| `"0px 0px 200px 0px"` | Mở rộng cạnh dưới để chuẩn bị nội dung sớm hơn |
| `"-64px 0px 0px 0px"` | Thu cạnh trên, chẳng hạn loại khỏi vùng xét một dải cao 64 px |

Cú pháp có 1–4 thành phần tương tự thứ tự trên, phải, dưới, trái của CSS margin; các ví dụ dùng `px`. Giá trị dương mở rộng, âm thu hẹp vùng xét. Khi dùng margin dương, target có thể được báo giao nhau trước khi đi vào vùng root nhìn thấy thật. [MDN: rootMargin](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/rootMargin)

Nếu dùng `%`, chuẩn tính phần trăm theo **chiều rộng** hình chữ nhật root trước khi mở rộng, kể cả thành phần trên và dưới. Ngoài ra, `rootMargin` không bỏ qua vùng cắt của các tổ tiên khác nằm giữa root và target. Với khung cuộn lồng nhau, phải kiểm tra cấu trúc clipping thay vì cứ tăng margin. [W3C: vùng giao của root](https://www.w3.org/TR/intersection-observer/#intersectionobserver-root-intersection-rectangle)

### Chọn threshold

`threshold` là ngưỡng tỷ lệ trong đoạn `[0, 1]`, không phải số pixel:

- `0`: dùng cho tín hiệu vào/ra vùng xét, thường phối hợp `isIntersecting`.
- `0.25`: quan tâm việc tỷ lệ đi qua mức 25% theo cả hai chiều.
- `[0, 0.25, 0.5, 0.75, 1]`: quan tâm nhiều mốc, không phải cập nhật liên tục.

Tên trong **options** là `threshold` số ít; thuộc tính đọc lại của observer là `thresholds`. [MDN: thresholds](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/thresholds) Ngưỡng không hợp lệ ngoài `[0, 1]` gây `RangeError`. Cấu hình được đặt khi tạo observer; muốn thay bộ ngưỡng, tạo observer mới và đăng ký lại target. [MDN: IntersectionObserver](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver), [MDN: constructor](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/IntersectionObserver)

Nếu một thẻ cao gấp đôi vùng root mà chiều rộng bằng nhau, diện tích giao tối đa chỉ xấp xỉ 50% diện tích thẻ. Đòi ngưỡng 1 khi đó khiến điều kiện “đủ 100%” không thể đạt. Hãy chọn ngưỡng theo kích thước thực tế hoặc quan sát một sentinel nhỏ thay vì cả nội dung dài.

## Đọc callback như một lô bản ghi

Callback nhận `entries`, không phải một phần tử duy nhất. Duyệt toàn bộ lô và dùng `entry.target` để cập nhật đúng đối tượng.

| Thuộc tính | Cách sử dụng |
|---|---|
| `target` | Element mà bản ghi mô tả |
| `isIntersecting` | Trạng thái giao nhau tại thời điểm ghi nhận |
| `intersectionRatio` | Tỷ lệ diện tích giao trên diện tích target |
| `boundingClientRect` | Hình chữ nhật bao target đã được ghi nhận |
| `intersectionRect` | Hình chữ nhật phần giao |
| `rootBounds` | Biên vùng xét; không mặc định luôn có giá trị |
| `time` | Mốc thời gian ghi nhận, không phải thời gian lịch |

Các hình chữ nhật trong entry là dữ liệu của lần ghi nhận đó, không phải đối tượng luôn phản ánh bố cục hiện tại. Đừng gọi lại `getBoundingClientRect()` cho từng entry nếu chính dữ liệu trong bản ghi đã đủ. [MDN: IntersectionObserverEntry](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserverEntry)

`threshold: 0.25` không có nghĩa “cứ tăng thêm 25% thì gọi lại”. Từ 30% sang 40% không vượt ngưỡng này. Chuẩn xét thay đổi chỉ số vùng ngưỡng hoặc `isIntersecting`; một bước vượt nhiều ngưỡng không bắt buộc tạo một entry cho từng mốc. [W3C: xử lý ngưỡng](https://www.w3.org/TR/intersection-observer/#update-intersection-observations-algo)

## Ví dụ hoàn chỉnh: đánh dấu các thẻ đạt 25%

**Đầu vào và đầu ra để nghiệm thu:** Trang có ba thẻ DOM, Sự kiện, Biểu mẫu; `root: null`, margin bằng 0 và điều kiện đạt là tỷ lệ ít nhất `0.25`. Đầu ra là viền cùng nhãn từng thẻ và tổng số thẻ đang đạt trong các bản ghi mới nhất. Đây là trạng thái quan sát tạm thời; tải lại trang khởi tạo lại, không lưu tiến độ học.

**Nhánh biên:** Khi không có API, ba thẻ vẫn đọc được và nút dừng bị vô hiệu hóa. Khi chỉ chạm mép, tỷ lệ 0 không đủ 25%; khi dừng, tổng và viền được xóa nhưng nhãn tỷ lệ cuối vẫn được giữ để cho thấy đó là dữ liệu lịch sử.

Lưu đoạn dưới thành một tệp HTML thử nghiệm rồi mở trong trình duyệt. Các thẻ luôn đọc được, ngay cả khi observer không tồn tại. Cuộn xuống để xem viền và nhãn đổi; tỷ lệ hiển thị là **lần ghi nhận gần nhất**, không phải đồng hồ cập nhật theo từng pixel.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát thẻ bài học</title>
  <style>
    body { font: 1rem/1.6 system-ui; padding: 1rem; }
    main { max-width: 42rem; margin-inline: auto; }
    article {
      min-height: 18rem;
      margin-block: 45vh;
      padding: 1rem;
      background: #f1f5f9;
      border: 2px solid #64748b;
    }
    article.enough { box-shadow: 0 0 0 5px #15803d; }
  </style>
</head>
<body>
  <main>
    <h1>Thẻ đi vào viewport</h1>
    <p id="summary">Đang khởi tạo quan sát…</p>
    <button id="stop" type="button">Dừng quan sát</button>
    <article>
      <h2>DOM</h2><p>Chọn và cập nhật phần tử.</p>
      <p class="sample">Chưa có bản ghi.</p>
    </article>
    <article>
      <h2>Sự kiện</h2><p>Xử lý thao tác người dùng.</p>
      <p class="sample">Chưa có bản ghi.</p>
    </article>
    <article>
      <h2>Biểu mẫu</h2><p>Đọc và kiểm tra dữ liệu nhập.</p>
      <p class="sample">Chưa có bản ghi.</p>
    </article>
  </main>
  <script>
    const cards = [...document.querySelectorAll("article")];
    const summary = document.querySelector("#summary");
    const stop = document.querySelector("#stop");

    if (!("IntersectionObserver" in window)) {
      summary.textContent = "Không hỗ trợ quan sát; nội dung vẫn sử dụng được.";
      stop.disabled = true;
    } else {
      const qualifying = new Set();
      let active = true;

      const observer = new IntersectionObserver((entries) => {
        if (!active) return;
        for (const entry of entries) {
          const card = entry.target;
          const enough = entry.isIntersecting && entry.intersectionRatio >= 0.25;
          card.classList.toggle("enough", enough);
          if (enough) qualifying.add(card);
          else qualifying.delete(card);

          const percent = Math.round(entry.intersectionRatio * 100);
          card.querySelector(".sample").textContent =
            `Lần ghi nhận gần nhất: ${percent}%. ` +
            (enough ? "Đạt ngưỡng 25%." : "Chưa đạt ngưỡng 25%.");
        }
        summary.textContent = `${qualifying.size} thẻ đạt ngưỡng trong trạng thái đã ghi nhận.`;
      }, { root: null, rootMargin: "0px", threshold: [0, 0.25, 0.5, 0.75, 1] });

      cards.forEach((card) => observer.observe(card));

      stop.addEventListener("click", () => {
        active = false;
        observer.disconnect();
        observer.takeRecords();
        qualifying.clear();
        cards.forEach((card) => card.classList.remove("enough"));
        summary.textContent = "Đã dừng. Các nhãn tỷ lệ giữ lại bản ghi cuối cùng.";
        stop.disabled = true;
      }, { once: true });
    }
  </script>
</body>
</html>
```

Thiết kế đáng chú ý:

- Một observer phục vụ cả ba thẻ; `Set` lưu trạng thái theo phần tử nên nhận nhiều entry không cộng đếm trùng.
- Thay `box-shadow` không làm tăng kích thước hộp để rồi tự đẩy thẻ qua lại ngưỡng.
- Nút dừng không xóa nội dung học. Nhãn và viền là thông tin bổ trợ, không quyết định quyền truy cập nội dung.

Nếu chỉ muốn chạy một lần cho từng thẻ, sau khi điều kiện đạt, gọi `observer.unobserve(entry.target)`. Các target khác vẫn được quan sát. Có thể dùng thêm `Set` để bảo vệ tác vụ chỉ được thực hiện một lần khi xử lý các bản ghi đã xếp hàng. [MDN: unobserve()](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/unobserve)

## Ví dụ hoàn chỉnh: sentinel trong khung cuộn riêng

**Đầu vào và đầu ra để nghiệm thu:** Dùng đúng ba mảng trong mã, mỗi mảng bốn tên bài; khung cuộn cao `18rem`, sentinel cao `1px`, margin dưới `100px`, độ trễ giả lập `400ms`. Mỗi lần tải thành công thêm đúng một trang; sau ba lần thành công có 12 mục theo thứ tự nguồn, nút tải thêm bị khóa. Không có yêu cầu mạng hoặc lưu trữ bền vững.

Sentinel là phần tử đánh dấu cuối danh sách. Ở đây nó cao 1 px, nằm sau `<ul>`. Khi sentinel tới gần cạnh dưới của root, ứng dụng nạp thêm bốn mục. Dữ liệu giả lập có ba trang và không gọi dịch vụ mạng; có nút “Tải thêm” để không bắt buộc người dùng phải cuộn đúng cách.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh sách có sentinel</title>
  <style>
    body { font: 1rem/1.6 system-ui; max-width: 40rem; margin: 2rem auto; padding: 1rem; }
    #scroller { height: 18rem; overflow: auto; border: 2px solid #64748b; padding: 1rem; }
    li { min-height: 4rem; margin-block: 0.5rem; }
    #sentinel { height: 1px; }
  </style>
</head>
<body>
  <h1>Danh sách bài học</h1>
  <div id="scroller" tabindex="0" role="region" aria-label="Danh sách có thể cuộn">
    <ul id="items"></ul>
    <div id="sentinel" aria-hidden="true"></div>
  </div>
  <p id="status" role="status">Sẵn sàng tải.</p>
  <button id="more" type="button">Tải thêm</button>
  <button id="stop" type="button">Dừng chức năng</button>
  <script>
    const pages = [
      ["DOM", "Sự kiện", "Biểu mẫu", "Web Components"],
      ["Fetch", "Lưu trữ", "Ngoại tuyến", "Web Workers"],
      ["Hiệu năng", "Quan sát", "Kiểm thử", "Khả năng truy cập"],
    ];

    function readPage(index, signal) {
      return new Promise((resolve, reject) => {
        if (signal.aborted) {
          reject(new DOMException("Đã hủy", "AbortError"));
          return;
        }
        const onAbort = () => {
          clearTimeout(timer);
          reject(new DOMException("Đã hủy", "AbortError"));
        };
        const timer = setTimeout(() => {
          signal.removeEventListener("abort", onAbort);
          resolve(pages[index] ?? []);
        }, 400);
        signal.addEventListener("abort", onAbort, { once: true });
      });
    }

    function mountFeed() {
      const root = document.querySelector("#scroller");
      const list = document.querySelector("#items");
      const sentinel = document.querySelector("#sentinel");
      const status = document.querySelector("#status");
      const more = document.querySelector("#more");
      const controller = new AbortController();
      const signal = controller.signal;
      let observer = null;
      let page = 0;
      let loading = false;
      let finished = false;
      let disposed = false;

      async function loadNext() {
        if (disposed || loading || finished) return;
        loading = true;
        let succeeded = false;
        observer?.unobserve(sentinel);
        more.disabled = true;
        status.textContent = "Đang tải…";
        try {
          const values = await readPage(page, signal);
          if (disposed) return;
          const fragment = document.createDocumentFragment();
          for (const title of values) {
            const li = document.createElement("li");
            li.textContent = title;
            fragment.append(li);
          }
          list.append(fragment);
          page += 1;
          finished = page >= pages.length;
          succeeded = true;
          status.textContent = finished
            ? "Đã tải hết 12 mục."
            : `Đã tải ${list.children.length} mục.`;
        } catch (error) {
          if (disposed) return;
          status.textContent = "Không tải được. Bấm Tải thêm để thử lại.";
          console.error(error);
        } finally {
          loading = false;
          if (!disposed) {
            more.disabled = finished;
            // Lỗi: chờ thao tác thử lại, không tự lặp yêu cầu.
            if (!finished && succeeded) observer?.observe(sentinel);
          }
        }
      }

      more.addEventListener("click", loadNext, { signal });
      if ("IntersectionObserver" in window) {
        observer = new IntersectionObserver((entries) => {
          if (disposed) return;
          if (entries.some((entry) => entry.isIntersecting)) void loadNext();
        }, { root, rootMargin: "0px 0px 100px 0px", threshold: 0 });
        observer.observe(sentinel);
      } else {
        status.textContent = "Bấm Tải thêm để lấy trang tiếp theo.";
      }

      return function dispose() {
        if (disposed) return;
        disposed = true;
        observer?.disconnect();
        observer?.takeRecords();
        controller.abort();
        more.disabled = true;
        status.textContent = "Đã dừng, giữ lại các mục đã tải.";
      };
    }

    const disposeFeed = mountFeed();
    const stop = document.querySelector("#stop");
    stop.addEventListener("click", () => {
      disposeFeed();
      stop.disabled = true;
    }, { once: true });
  </script>
</body>
</html>
```

`loading` được bật **trước** `await`, vì nhiều tín hiệu observer và một lần bấm nút có thể cùng muốn tải. Trong lúc tải, sentinel được bỏ quan sát. Sau thành công, đăng ký lại tạo một lần đánh giá ban đầu mới: nếu danh sách vẫn chưa đủ lấp khung, ứng dụng có thể nạp tiếp mà không cần chờ sentinel đi ra rồi đi vào. Khi hết trang, không đăng ký lại. Khi lỗi, chỉ thao tác thử lại mới bắt đầu yêu cầu khác, tránh vòng lặp lỗi tự động.

Đây là phân trang hữu hạn để minh họa cơ chế, không phải chiến lược giữ vô hạn DOM trong bộ nhớ. Khi thay dữ liệu giả bằng Fetch, truyền `signal` vào `fetch()`, kiểm tra `response.ok`, xác thực dữ liệu trả về và dùng thông tin hết trang/cursor của API. Không suy ra “hết dữ liệu” chỉ từ việc sentinel rời root. Cũng không coi thao tác `disconnect()` là hủy một yêu cầu đã khởi chạy.

### Phân tích thiết kế và các nhánh biên của danh sách

1. **Một cổng tải duy nhất:** Cả nút và observer gọi `loadNext()`; `loading` được đặt trước mọi điểm chờ. Nhiều tín hiệu gần nhau không được lấy cùng một trang hai lần.
2. **Đăng ký lại có chủ đích:** Bỏ quan sát trong lúc tải, chỉ đăng ký lại sau thành công và khi còn dữ liệu. Bản ghi ban đầu mới giúp tiếp tục lấp khung nếu sentinel vẫn gần vùng xét, thay vì đợi một lần đi ra rồi đi vào.
3. **Tách tài nguyên theo cách hủy:** Observer dùng `disconnect()`; timer giả lập nghe `AbortSignal`; listener của nút dùng cùng signal; cờ `disposed` chặn kết quả đã về. Chỉ ngắt observer sẽ không bảo vệ phần việc sau `await`.
4. **Nội dung dùng được bằng bàn phím:** Vùng cuộn có nhãn và nhận focus, nút “Tải thêm” hoạt động khi không có observer. Trạng thái tải dùng `role="status"`, không ép người dùng phải chạm đúng sentinel.

**Nhánh lỗi có thể thử độc lập:** Trong một bản thử riêng, thêm `let failNext = true;` ở đầu script. Ngay trước `const values = await readPage(page, signal);`, thêm `if (failNext) { failNext = false; throw new Error("Lỗi thử nghiệm"); }`. Lỗi chỉ được tạo một lần: danh sách không tăng, `page` không tăng, nút tải lại dùng được và sentinel không được tự đăng ký lại. Bấm nút lần sau, không tải lại trang, sẽ thử lại đúng trang chưa thành công. Biến `failNext` chỉ phục vụ thử nghiệm, không phải chính sách lỗi của ứng dụng.

**Nhánh dừng giữa chừng:** Bấm dừng khi dòng “Đang tải…” vừa xuất hiện, trước khi timer hoàn tất. Cleanup phải hủy timer và giữ trạng thái “Đã dừng, giữ lại các mục đã tải.”; không có mục mới hoặc thông báo thành công đến muộn. Nếu đã tải xong cả ba trang thì không tạo lượt mới, dù cuộn hay bấm lại.

## Quản lý vòng đời và chọn đúng công cụ

`disconnect()` ngừng quan sát toàn bộ target; dùng khi component bị tháo, route bị thay, hoặc chức năng bị tắt. Nó không hủy timer, Fetch hay listener do ứng dụng tự tạo. Hàm `dispose()` ở ví dụ danh sách xử lý riêng các tài nguyên đó bằng `AbortController`, đồng thời đặt cờ `disposed` để tránh cập nhật giao diện sau khi dừng. Khi gắn với component, lưu hàm cleanup và gọi nó ở bước tháo component, thay vì chỉ dựa vào một nút bấm. [MDN: disconnect()](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/disconnect)

`takeRecords()` lấy rồi làm rỗng hàng đợi bản ghi đang chờ. Nó **không** ép trình duyệt đo lại bố cục ngay lập tức. Trong hai ví dụ, cleanup chủ động bỏ các bản ghi còn chờ; nếu ứng dụng cần xử lý lần cuối thì phải xử lý mảng trả về thay vì bỏ nó. Không gọi `takeRecords()` liên tục để thay callback. [MDN: takeRecords()](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/takeRecords)

Một vài quyết định thực tế:

- **Chỉ tải chậm ảnh thông thường:** ưu tiên khả năng sẵn có như `<img loading="lazy">`, khai báo kích thước và `alt` phù hợp. Chỉ tự viết observer khi có điều kiện đặc thù. Thuộc tính `loading` giao thời điểm trì hoãn tải cho trình duyệt. [HTML Standard: lazy loading](https://html.spec.whatwg.org/multipage/urls-and-fetching.html#lazy-loading-attributes)
- **Bật tác vụ khi gần vùng nhìn:** dùng rootMargin dương nhưng đặt tên trạng thái là “gần vùng”, không gọi đó là “đã xem”.
- **Nhiều target cùng chính sách:** chia sẻ observer; khác root hoặc khác chính sách ngưỡng thì tách observer.
- **Thay đổi nội dung DOM hoặc kích thước:** đó không phải nhiệm vụ chính của IntersectionObserver. Chọn MutationObserver hoặc ResizeObserver theo điều kiện cần biết.
- **Tính thời gian đọc:** cần định nghĩa thêm điều kiện trang đang hiển thị, thời gian và nghiệp vụ. Một entry không chứng minh khoảng thời gian chú ý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “đã đọc” ngay khi `isIntersecting` đúng | Giao nhau về hình học không xác nhận khả năng nhìn hoặc thời gian đọc; thậm chí chạm mép vẫn có thể đúng | Chỉ đặt nhãn hình học như “đạt 25%”; tiến độ học cần hành động xác nhận hoặc quy tắc nghiệp vụ riêng |
| Đổi điều kiện thành 50% nhưng chỉ giữ `threshold: 0.25` | Từ 40% lên 60% có thể không vượt ngưỡng đã đăng ký nên không có thông báo ở mốc cần thiết | Thêm `0.5` vào cấu hình hoặc tạo lại observer với bộ ngưỡng phù hợp; dùng điều kiện `>= 0.5` |
| Dùng `thresholds` trong options | Tên options sai làm cấu hình không thể hiện chính sách mong muốn | Viết `{ threshold: [0, 0.5, 1] }`; chỉ dùng `observer.thresholds` khi đọc cấu hình |
| Chọn viewport cho danh sách có vùng cuộn riêng | Tín hiệu được hiểu theo sai vùng nghiệp vụ, còn clipping vẫn phụ thuộc tổ tiên | Truyền phần tử `#scroller` làm `root`, bảo đảm target thuộc vùng đó và kiểm tra các tổ tiên cắt nội dung |
| Chỉ xử lý `entries[0]` hoặc tăng biến đếm cho mọi entry | Một lô có nhiều target, một target có thể xuất hiện nhiều lần; tổng sẽ sai | Duyệt lô, nhận diện `entry.target` và lưu trạng thái bằng `Set` hoặc `Map` |
| Đòi tỷ lệ 1 cho thẻ cao gấp đôi vùng root | Ngưỡng không đạt được trong cấu hình hình học đó nên hành động không xảy ra | Chọn ngưỡng có thể đạt theo diện tích hoặc dùng sentinel có kích thước rõ ràng |
| Nút và observer cùng tải hoặc tự thử lại mãi khi lỗi | Không có khóa trước `await`, hoặc đăng ký lại sau mọi kết quả | Dùng chung hàm tải có `loading`; chỉ đăng ký lại khi thành công và còn trang, để nút thực hiện thử lại |
| Gọi `disconnect()` rồi tin rằng mọi việc đã dừng | Timer, Fetch, listener và continuation không thuộc cơ chế hủy của observer | Có cleanup idempotent: đặt cờ dừng, ngắt observer, xử lý hoặc bỏ hàng đợi theo chính sách và hủy tài nguyên ứng dụng |

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc được chỉ rõ; thay đổi của bài trước không được tự động mang sang bài sau. Các số liệu dưới đây là dữ kiện thử nghiệm của bài, không phải số liệu đo hiệu năng trình duyệt.

### Bài 1. Chọn điều kiện 50% và cập nhật theo lô

**Đầu vào:** Dùng ví dụ ba thẻ và đặt ngưỡng đạt là 50%. Xét lô bản ghi có hai target khác nhau: A có `isIntersecting: true`, tỷ lệ `0.4`; B có `true`, tỷ lệ `0.6`. Lô sau chỉ có B với `false`, tỷ lệ `0`.

**Yêu cầu đầu ra:** Ghi điều kiện và cấu hình ngưỡng mới; xác định tổng sau mỗi lô và trạng thái viền A/B. Nêu vì sao chỉ đổi phép so sánh mà không rà cấu hình là chưa đủ.

### Bài 2. Kiểm chứng vùng xét mở rộng

**Đầu vào:** Khôi phục ví dụ thẻ, giữ chính sách 25%, chỉ đổi `rootMargin` thành `"0px 0px 150px 0px"`. Trong một trạng thái thử, thẻ nằm dưới đáy viewport thật nhưng một phần của nó đã giao vùng xét mở rộng.

**Yêu cầu đầu ra:** Mô tả điểm có thể nhận bản ghi sớm hơn, ý nghĩa của tỷ lệ trong bản ghi và một nhãn phù hợp. Giải thích vì sao không thể kết luận “đã nhìn thấy” hoặc coi margin là padding CSS của trang.

### Bài 3. Chống tải trùng và dừng trước kết quả

**Đầu vào:** Dùng bản danh sách gốc. Ngay khi lượt đầu báo “Đang tải…”, gọi thêm `loadNext()` từ nút và giả lập thêm tín hiệu observer trong lúc `loading` vẫn đúng. Chạy hai ca độc lập: (a) để lượt đầu thành công; (b) tải lại bản gốc, dừng trước khi timer `400ms` hoàn tất.

**Yêu cầu đầu ra:** Lập hai tiêu chí nghiệm thu: số trang được thêm bởi lượt đang chờ và trạng thái sau dừng. Chỉ ra ba lớp bảo vệ trong mã. Không đánh đồng các lượt tự tải hợp lệ sau khi trang đầu thành công với tải trùng trong chính lượt đó.

### Bài 4. Lỗi và thử lại đúng trang

**Đầu vào:** Trong một bản danh sách mới, thêm biến `failNext` và nhánh ném lỗi đúng một lần như phần case study. Bắt đầu một lượt, quan sát nhánh lỗi rồi bấm “Tải thêm” lần nữa trên cùng trang, không reload.

**Yêu cầu đầu ra:** Nêu giá trị `page`, thay đổi số mục và trạng thái nút sau lỗi; xác định trang phải được lấy khi thử lại. Giải thích điều kiện để khôi phục tự quan sát sau lần thử lại thành công. Không thêm vòng lặp thử lại tự động.

### Bài 5. Thiết kế một lần cho từng thẻ

**Đầu vào:** Tạo biến thể của ví dụ ba thẻ để gắn nhãn “Đã đạt 25% ít nhất một lần”. Có thể có hai entry đạt cho cùng một target trong lô đang xử lý; sau đó target rời vùng rồi đi vào lại. Nội dung vẫn phải đọc được khi thiếu API.

**Yêu cầu đầu ra:** Viết thuật toán callback có chặn trùng và chọn thao tác ngừng quan sát đúng phạm vi. Nêu cách lưu nhãn, kết quả khi target rời vùng và cách cleanup khi tháo cả chức năng. Phân biệt biến thể này với bộ đếm trạng thái hiện tại của ví dụ gốc.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Dùng `entry.isIntersecting && entry.intersectionRatio >= 0.5`; cấu hình có thể là `threshold: [0, 0.5, 1]`. Sau lô đầu chỉ B đạt, tổng 1, A không viền và B có viền. Sau lô thứ hai B bị xóa khỏi `Set`, tổng 0 và cả hai không viền. Cấu hình cần chứa mốc nghiệp vụ để bản ghi được tạo khi tỷ lệ chuyển qua mốc đó; phép so sánh chỉ xử lý những entry đã nhận, không tạo entry.
2. Vùng xét được mở thêm 150 px ở cạnh dưới, vì thế có thể có bản ghi và tỷ lệ dương trước khi thẻ vào viewport thật. Nhãn như “Đạt ngưỡng trong vùng xét mở rộng” phù hợp hơn “đã xem”. Margin chỉ điều chỉnh phép xét hình học, không di chuyển hay tạo khoảng đệm cho DOM; tỷ lệ vẫn lấy diện tích giao với vùng xét sau clipping chia diện tích target, không phải số đo khả năng chú ý của con người.
3. Ca (a): lượt đang chờ chỉ thêm một trang bốn mục, vì mọi lời gọi khi `loading` đúng thoát ngay. Sau đó observer có thể khởi động lượt hợp lệ tiếp theo nếu sentinel còn gần vùng xét. Ca (b): trước dừng chưa có mục từ lượt đó; sau dừng không thêm mục và giữ thông báo dừng. Các lớp bảo vệ là khóa `loading` trước `await`, hủy timer bằng signal, và kiểm tra `disposed` sau chờ/catch/finally; ngắt observer còn ngăn nguồn quan sát mới.
4. Với lần tải đầu bị lỗi, `page` vẫn 0, số mục vẫn 0; `finally` bỏ khóa tải và mở lại nút nhưng không `observe()` vì `succeeded` sai. Khi thử lại thành công, trang chỉ số 0 được thêm đúng một lần, `page` mới tăng thành 1. Chỉ nếu chưa `finished` và chưa `disposed` mới đăng ký lại sentinel. Sau đăng ký lại, có thể có lượt tự tải hợp lệ khác, nên kiểm tra tại mốc hoàn tất trang đang xét.
5. Giữ một `Set` các target đã xử lý bên ngoài callback; mỗi entry đủ điều kiện chỉ được làm việc nếu chưa có trong tập. Thêm target vào tập trước hành động, giữ nhãn bền trong vòng đời trang rồi `unobserve(target)`; không dùng `disconnect()` trong từng lần đạt vì còn các thẻ khác cần theo dõi. Target đã đánh dấu không bị xóa nhãn khi rời vùng. Khi tháo toàn chức năng, đặt cờ dừng, ngắt observer và dọn hàng đợi/tác vụ thuộc chức năng; khi thiếu API, nội dung vẫn mở, không tự nhận đã đạt. Đây là trạng thái tích lũy “đã từng đạt”, khác tổng số thẻ đang đạt ở bản ghi mới nhất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao callback đầu tiên sau `observe()` có thể mang `isIntersecting: false`, dù chưa cuộn?
2. `isIntersecting: true` có buộc `intersectionRatio > 0` không? Điều kiện nào phù hợp khi cần ít nhất 25%?
3. Một thẻ từ 30% lên 40%, cấu hình chỉ có `threshold: 0.25`. Vì sao không thể chờ callback cho mỗi thay đổi đó?
4. `rootMargin` dương có bỏ qua clipping của mọi tổ tiên hoặc xác nhận người dùng đã xem không?
5. Khi nào chọn `unobserve(target)`, khi nào chọn `disconnect()`, và cả hai có hủy Fetch đã chạy không?
6. `takeRecords()` có đo lại bố cục ngay không? Vì sao cần nêu chính sách xử lý hay bỏ những entry nó trả về?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Observer cần báo trạng thái ban đầu của target qua cơ chế bất đồng bộ. Target đang ngoài vùng xét có thể được ghi nhận là không giao nhau; callback không phải bằng chứng đã có thao tác cuộn và cũng không chạy đồng bộ trong lời gọi đăng ký.
2. Không. Hai hình chữ nhật chạm mép có thể có trạng thái giao nhau nhưng diện tích giao bằng 0. Với điều kiện diện tích đã nêu, dùng cả `entry.isIntersecting` và `entry.intersectionRatio >= 0.25`; target có kích thước hữu ích vẫn phải được bảo đảm theo thiết kế.
3. Hai tỷ lệ ở cùng phía ngưỡng 25%, trạng thái giao nhau cũng không đổi. API thông báo theo thay đổi vùng ngưỡng/trạng thái, không cung cấp mọi mẫu tỷ lệ. Cần chọn các mốc liên quan, không dùng nó thay một phép đo cho từng khung hình.
4. Không. Margin điều chỉnh vùng của root, còn cắt bởi tổ tiên khác vẫn có tác động. Việc mở vùng còn có thể tạo tín hiệu trước viewport thật; khả năng nhìn, thời gian đọc và quy tắc hoàn thành là điều kiện khác.
5. Chọn `unobserve(target)` khi chỉ một target đã xong; chọn `disconnect()` khi ngừng toàn bộ target của observer. Công việc mạng do ứng dụng đã tạo vẫn cần cơ chế hủy riêng, chẳng hạn signal do ứng dụng quản lý; không suy ra hủy Fetch từ việc ngắt quan sát.
6. Không, nó lấy và làm rỗng danh sách bản ghi đang chờ chứ không yêu cầu phép đo mới. Bỏ mảng trả về là chọn bỏ thông tin cuối; ứng dụng cần kết quả cuối thì phải xử lý mảng đó trước khi hoàn tất cleanup. Hai ví dụ chọn bỏ bản ghi trong quá trình dừng, đồng thời chặn cập nhật bằng cờ vòng đời.

</details>

## Checklist trước khi xuất bản

- [ ] Tên trạng thái chỉ mô tả hình học hoặc tải dữ liệu; không tự xác nhận “đã đọc”.
- [ ] Target là Element tồn tại và có kích thước phù hợp; root đúng vùng cuộn cần xét.
- [ ] Các mốc trong `threshold` bao phủ điều kiện so sánh của ứng dụng, đều trong đoạn từ 0 đến 1.
- [ ] Kiểm tra riêng entry ban đầu ngoài vùng, entry rời vùng và trường hợp chỉ chạm mép.
- [ ] Callback xử lý toàn bộ lô theo `entry.target`, không đếm cộng dồn mỗi entry.
- [ ] Không dùng rootMargin để che lỗi clipping; nhãn phản ánh vùng xét đã mở nếu có margin.
- [ ] Nút và observer dùng chung khóa tải đặt trước `await`; một lượt thành công chỉ tăng một trang.
- [ ] Lỗi không tăng cursor/trang và không gây thử lại tự động vô hạn; nút thử lại hoạt động.
- [ ] Cleanup gọi lại an toàn, ngắt observer, dọn hàng đợi theo chính sách và hủy tác vụ chờ.
- [ ] Sau dừng không có kết quả đến muộn sửa giao diện; khi thiếu API vẫn đọc được nội dung và dùng nút tải.

## Ghi nhớ

Khi callback không như mong đợi, kiểm tra theo thứ tự: target có tồn tại; có hộp kích thước hữu ích; root có đúng vùng cuộn; có tổ tiên cắt nội dung; ngưỡng có đạt được; điều kiện có xử lý cả entry ban đầu lẫn entry rời vùng; cuối cùng là observer đã bị cleanup hay chưa. Một callback không xuất hiện ở mỗi lần cuộn thường là hành vi đúng của mô hình theo ngưỡng, không phải lỗi.

Chọn điều kiện hình học đúng, coi entry là một bản ghi bất đồng bộ, và tách việc ngừng quan sát khỏi việc hủy công việc đã khởi chạy. Đó là nền tảng để dùng IntersectionObserver mà không tạo tải trùng hoặc để lại tác vụ sống ngoài vòng đời giao diện.

## Tài liệu tham khảo

- [W3C: Intersection Observer](https://www.w3.org/TR/intersection-observer/): tra mô hình hình học, thuật toán ngưỡng, trường hợp chạm mép và giới hạn tác động của rootMargin.
- [MDN: Intersection Observer API](https://developer.mozilla.org/en-US/docs/Web/API/Intersection_Observer_API): tra tổng quan cách đăng ký, thời điểm callback, vùng root và ứng dụng tải sớm.
- [MDN: Constructor và tùy chọn](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/IntersectionObserver): tra cấu hình, ngưỡng hợp lệ và các tùy chọn hiển thị nâng cao không dùng trong ví dụ.
- [MDN: IntersectionObserverEntry](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserverEntry): tra ý nghĩa target, các hình chữ nhật, tỷ lệ và thời điểm ghi nhận.
- [MDN: observe()](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/observe) và [takeRecords()](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/takeRecords): tra thông báo trạng thái ban đầu và cách rút hàng đợi bản ghi.
- [MDN: unobserve()](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/unobserve) và [disconnect()](https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/disconnect): tra phạm vi ngừng quan sát một target hoặc toàn bộ observer.
