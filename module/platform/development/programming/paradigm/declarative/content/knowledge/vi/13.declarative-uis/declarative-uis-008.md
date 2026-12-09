# Tác dụng phụ, vòng đời và các công việc ngoài quá trình kết xuất

Giao diện khai báo mô tả giao diện cần hiển thị từ trạng thái hiện tại: component nhận dữ liệu, tính toán nội dung và trả về cây giao diện. Nhưng một ứng dụng thực tế còn phải làm nhiều việc không phải là kết xuất: gọi API, đăng ký sự kiện, mở kết nối WebSocket, chạy bộ hẹn giờ, đồng bộ với thư viện biểu đồ, ghi nhận analytics hoặc cập nhật tiêu đề trang.

Những công việc này tương tác với thế giới bên ngoài và thường tạo ra **tác dụng phụ (side effect)**. Chúng cần được đặt đúng nơi trong vòng đời component để không chạy lặp ngoài ý muốn, không rò rỉ tài nguyên và không cập nhật trạng thái sau khi component đã rời khỏi giao diện.

Nguyên tắc quan trọng là giữ quá trình render có thể dự đoán: cùng props và state thì component nên mô tả cùng một UI. Tác dụng phụ được thực hiện trong event handler khi phản ứng trực tiếp với hành động của người dùng, hoặc trong cơ chế effect/lifecycle khi cần đồng bộ UI với một hệ thống bên ngoài.

## 1. Render mô tả giao diện, không điều khiển thế giới bên ngoài

Trong mô hình khai báo, component nhận đầu vào và mô tả kết quả:

~~~jsx
function Greeting({ name }) {
  return <h1>Xin chào, {name}</h1>;
}
~~~

Component này không cần tự tìm phần tử DOM rồi thay nội dung. Khi name thay đổi, framework gọi lại quá trình render và cập nhật DOM phù hợp.

Render nên tập trung vào:

- Đọc props, state và context.
- Tính toán giá trị dẫn xuất từ những đầu vào đó.
- Mô tả phần tử, thuộc tính và quan hệ giữa các component.
- Trả về cùng một mô tả UI khi đầu vào không đổi.

Render không nên:

- Gọi API hoặc ghi dữ liệu lên server.
- Đăng ký event listener toàn cục.
- Tạo timer hoặc mở WebSocket.
- Ghi analytics mỗi lần component được render.
- Thay đổi biến toàn cục hoặc sửa trực tiếp dữ liệu dùng chung.
- Thao tác DOM bên ngoài cơ chế cập nhật của framework.

Ví dụ dưới đây có tác dụng phụ ngay trong phần render:

~~~jsx
function BadCounter({ count }) {
  document.title = "Count: " + count;
  fetch("/api/visit");
  return <p>{count}</p>;
}
~~~

Component có thể render nhiều lần vì state, props, context, concurrent rendering hoặc cơ chế kiểm tra của framework. Vì vậy, một lần render không tương đương với một lần người dùng nhìn thấy UI. Đặt request hoặc ghi analytics trong render có thể gửi lặp, kể cả khi một lần render bị bỏ qua trước khi commit.

## 2. Phân biệt render, event handler và effect

Ba nơi này có mục đích khác nhau:

| Nơi thực hiện | Khi nào chạy | Dùng cho việc gì |
|---|---|---|
| Render | Khi framework cần tính UI từ props/state/context. | Tính giá trị và mô tả giao diện. |
| Event handler | Khi người dùng hoặc hệ thống phát sinh một sự kiện cụ thể. | Phản ứng với click, submit, chọn mục, kéo thả hoặc phím bấm. |
| Effect/lifecycle | Sau khi UI được commit hoặc khi component đi qua một giai đoạn vòng đời. | Đồng bộ với hệ thống bên ngoài, đăng ký và dọn dẹp tài nguyên. |

Ví dụ, lưu đơn hàng là hành động do người dùng xác nhận, nên request nên nằm trong handler:

~~~jsx
function SaveButton({ order }) {
  async function handleSave() {
    await fetch("/api/orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(order)
    });
  }

  return <button onClick={handleSave}>Lưu đơn hàng</button>;
}
~~~

Nếu đặt request POST vào effect chỉ vì component được hiển thị, việc mount lại hoặc dependency thay đổi có thể gửi đơn nhiều lần. Event handler thể hiện đúng ý định: chỉ gửi khi người dùng kích hoạt thao tác lưu. Với hành động có thể retry hoặc gửi trùng, API vẫn cần thiết kế idempotency ở phía server.

Ngược lại, nếu cần đồng bộ tiêu đề trang với state đang hiển thị, đó là công việc gắn với trạng thái giao diện và có thể đặt trong effect:

~~~jsx
function PageTitle({ title }) {
  useEffect(() => {
    document.title = title;
  }, [title]);

  return <h1>{title}</h1>;
}
~~~

Effect ở đây đồng bộ một hệ thống bên ngoài (document title) với giá trị title hiện tại.

## 3. Vòng đời component và thời điểm effect chạy

Tên gọi cụ thể phụ thuộc framework, nhưng một component thường trải qua các giai đoạn khái quát:

1. **Khởi tạo:** framework tạo instance hoặc thiết lập state ban đầu.
2. **Render:** tính UI từ đầu vào hiện tại.
3. **Commit/mount:** framework áp dụng thay đổi lên DOM hoặc cây giao diện.
4. **Update:** props/state/context thay đổi, component render lại và framework commit phần chênh lệch.
5. **Unmount/dispose:** component rời khỏi cây UI và cần giải phóng tài nguyên.

Trong React, useEffect chạy sau khi React commit thay đổi giao diện. Trước khi effect chạy lại vì dependency thay đổi, React gọi cleanup của lần effect trước. Khi component unmount, cleanup cũng được gọi.

~~~jsx
useEffect(() => {
  const connection = createConnection(serverUrl, roomId);
  connection.connect();

  return () => {
    connection.disconnect();
  };
}, [serverUrl, roomId]);
~~~

Mỗi cặp setup/cleanup tương ứng với một cấu hình kết nối. Khi serverUrl hoặc roomId đổi, kết nối cũ được ngắt trước khi effect mới thiết lập kết nối mới. Khi component unmount, kết nối hiện tại được ngắt.

Đây là cách suy nghĩ hữu ích hơn việc chỉ xem effect như callback "chạy một lần sau mount": effect mô tả cách bắt đầu đồng bộ và cách dừng đồng bộ đó khi đầu vào thay đổi hoặc component bị loại bỏ.

## 4. Setup và cleanup phải đi thành cặp

Nhiều tác dụng phụ tạo ra một tài nguyên hoặc đăng ký kéo dài theo thời gian. Chúng cần cleanup tương ứng.

| Setup | Cleanup tương ứng |
|---|---|
| addEventListener | removeEventListener |
| setInterval / setTimeout | clearInterval / clearTimeout khi còn cần hủy |
| Mở WebSocket | Đóng socket |
| Subscribe vào store/event bus | Unsubscribe |
| Tạo observer | disconnect/unobserve |
| Mở kết nối hoặc session | Đóng kết nối/session |
| Khởi tạo widget của thư viện ngoài | Hủy widget hoặc giải phóng instance |

Ví dụ đăng ký sự kiện resize:

~~~jsx
useEffect(() => {
  function handleResize() {
    setWidth(window.innerWidth);
  }

  window.addEventListener("resize", handleResize);
  handleResize();

  return () => {
    window.removeEventListener("resize", handleResize);
  };
}, []);
~~~

Nếu không removeEventListener, mỗi lần component được mount có thể để lại một listener. Khi component mount lại, listener cũ vẫn chạy và có thể giữ tham chiếu tới state hoặc object không còn cần thiết.

Cleanup phải dùng đúng tham chiếu hàm và đúng tùy chọn khi đăng ký. Nếu tạo một function mới khi removeEventListener, trình duyệt không xem đó là cùng listener đã đăng ký.

### Cleanup không phải lúc nào cũng hoàn tác được tác dụng phụ

Một số hành động có thể dừng hoặc giải phóng, như timer và subscription. Nhưng gửi email, ghi audit log, thanh toán hoặc tạo bản ghi server không thể được "undo" chỉ bằng cleanup khi component unmount.

Vì vậy:

- Hành động nghiệp vụ do người dùng khởi phát nên ở event handler hoặc lớp nghiệp vụ phù hợp.
- Effect chủ yếu dùng để thiết lập và dọn dẹp đồng bộ với hệ thống bên ngoài.
- Tác vụ có thể bị gọi lại cần idempotency hoặc khóa chống trùng ở tầng phù hợp.
- Không dùng cleanup như cơ chế rollback giao dịch nghiệp vụ.

## 5. Dependency của effect và stale closure

Effect thường đọc props, state hoặc hàm từ phạm vi component. Những giá trị này cần được khai báo trong dependency array theo quy tắc của framework/linter. Khi một dependency đổi, effect được chạy lại để đồng bộ với giá trị mới.

~~~jsx
function SearchBox({ query }) {
  useEffect(() => {
    document.title = "Tìm kiếm: " + query;
  }, [query]);

  return <p>Đang tìm: {query}</p>;
}
~~~

Nếu bỏ query khỏi dependency, effect có thể giữ giá trị query cũ trong closure. Đây là lỗi stale closure: callback tiếp tục nhìn thấy snapshot state/props tại lần tạo nó, dù UI đã hiển thị giá trị mới.

### Không dùng dependency rỗng để che giấu dependency thật

~~~jsx
function UserPanel({ userId }) {
  useEffect(() => {
    loadUser(userId);
  }, []); // Có thể sai: userId thay đổi nhưng effect không chạy lại

  return null;
}
~~~

Nếu userId đổi, effect vẫn dùng ID ban đầu. Cách đúng thường là khai báo dependency:

~~~jsx
useEffect(() => {
  loadUser(userId);
}, [userId]);
~~~

Nếu effect chạy lại quá nhiều do object hoặc function được tạo mới mỗi lần render, hãy xem có thể tạo giá trị đó bên trong effect, dùng primitive dependencies hoặc ổn định callback/object bằng cơ chế phù hợp hay không. Không nên loại dependency ra khỏi danh sách chỉ để làm effect chạy ít hơn; điều đó có thể khiến dữ liệu không đồng bộ.

## 6. Gọi API và xử lý tác vụ bất đồng bộ

Fetch dữ liệu là ví dụ phổ biến của effect vì nó đồng bộ UI với một nguồn dữ liệu bên ngoài. Tuy nhiên, cần xử lý hai vấn đề:

- Component hoặc dependency có thể thay đổi khi request cũ vẫn đang chạy.
- Request cũ có thể hoàn tất sau request mới và ghi đè kết quả mới hơn.

Ví dụ dùng AbortController:

~~~jsx
function UserProfile({ userId }) {
  const [user, setUser] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setError(null);
      setUser(null);

      try {
        const response = await fetch(
          "/api/users/" + userId,
          { signal: controller.signal }
        );

        if (!response.ok) {
          throw new Error("Không thể tải hồ sơ");
        }

        const data = await response.json();
        setUser(data);
      } catch (err) {
        if (err.name !== "AbortError") {
          setError(err);
        }
      }
    }

    load();
    return () => controller.abort();
  }, [userId]);

  if (error) return <p>Lỗi tải dữ liệu</p>;
  if (!user) return <p>Đang tải...</p>;
  return <h1>{user.name}</h1>;
}
~~~

Khi userId đổi hoặc component unmount, cleanup abort request cũ. Ví dụ này minh họa nguyên tắc; trong ứng dụng lớn, nên cân nhắc thư viện quản lý dữ liệu server như query cache để xử lý cache, deduplication, retry, invalidation và trạng thái loading/error nhất quán.

AbortController hủy request ở phía client nếu API hỗ trợ tín hiệu abort; nó không đảm bảo server chưa nhận hoặc chưa xử lý request. Với thao tác ghi dữ liệu, vẫn cần thiết kế API idempotent và xử lý kết quả theo hợp đồng server.

### Tránh race condition khi request hoàn tất sai thứ tự

Nếu API hoặc tác vụ không hỗ trợ abort, có thể dùng cờ đánh dấu kết quả còn hợp lệ:

~~~jsx
useEffect(() => {
  let active = true;

  loadData(key).then(result => {
    if (active) {
      setData(result);
    }
  });

  return () => {
    active = false;
  };
}, [key]);
~~~

Cờ active ngăn callback cũ cập nhật state sau khi effect tương ứng đã bị cleanup. Với nhiều request và logic phức tạp, có thể dùng request ID hoặc cơ chế cancellation do thư viện cung cấp.

## 7. Timer, subscription và kết nối dài hạn

### Timer

Timer cần được tạo và hủy theo vòng đời của effect:

~~~jsx
useEffect(() => {
  const timerId = setInterval(() => {
    setNow(Date.now());
  }, 1000);

  return () => clearInterval(timerId);
}, []);
~~~

Nếu không clearInterval, timer tiếp tục chạy ngay cả khi component không còn hiển thị. Nếu effect phụ thuộc vào tốc độ cập nhật hoặc ID tài nguyên, cleanup phải hủy timer cũ trước khi tạo timer mới.

### Subscription

~~~jsx
useEffect(() => {
  const unsubscribe = eventBus.subscribe("order.updated", event => {
    setOrder(event.order);
  });

  return unsubscribe;
}, [eventBus]);
~~~

Subscription cần unsubscribe để tránh nhận sự kiện trùng hoặc giữ component trong bộ nhớ. Nếu eventBus thay đổi, subscription cũ phải được hủy trước khi đăng ký vào bus mới.

### WebSocket

Kết nối WebSocket có vòng đời dài hơn một lần render. Effect nên mở kết nối dựa trên URL hoặc channel, rồi đóng khi cấu hình thay đổi hoặc component unmount. Cần cân nhắc retry, backoff, heartbeat, xác thực và xử lý message ở tầng dịch vụ chuyên trách nếu nhiều component cùng sử dụng một kết nối.

Không nên mở một WebSocket mới ở mỗi lần render. Cũng không nên để từng component tự tạo kết nối nếu ứng dụng cần chia sẻ một session hoặc multiplex nhiều channel.

## 8. Đồng bộ với thư viện DOM hoặc hệ thống bên ngoài

Một số thư viện biểu đồ, bản đồ, editor hoặc widget cần truy cập DOM trực tiếp. Trong trường hợp đó, component khai báo có thể tạo một điểm nối với thư viện imperative:

~~~jsx
function Chart({ data }) {
  const containerRef = useRef(null);
  const chartRef = useRef(null);

  useEffect(() => {
    const chart = createChart(containerRef.current);
    chartRef.current = chart;

    return () => {
      chart.destroy();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    chartRef.current?.setData(data);
  }, [data]);

  return <div ref={containerRef} />;
}
~~~

Effect thứ nhất tạo và hủy instance chart. Effect thứ hai đồng bộ dữ liệu mới vào chart hiện tại. Component vẫn mô tả vị trí chứa chart bằng JSX; thư viện bên ngoài chịu trách nhiệm vẽ nội dung bên trong vùng DOM được giao.

Chỉ nên để thư viện ngoài sở hữu vùng DOM mà framework đã giao rõ ràng. Nếu cả framework và thư viện cùng sửa cùng một cây DOM, hai bên có thể xung đột và UI trở nên khó dự đoán.

### useEffect và useLayoutEffect

Trong React:

- useEffect phù hợp với phần lớn tác vụ đồng bộ bên ngoài không cần chặn việc trình duyệt vẽ frame.
- useLayoutEffect chạy đồng bộ sau khi DOM commit và trước khi trình duyệt paint; phù hợp khi cần đọc layout rồi cập nhật giao diện để tránh nhấp nháy.

useLayoutEffect có thể chặn paint và làm giảm độ mượt nếu công việc nặng. Chỉ dùng khi thực sự cần đo hoặc điều chỉnh layout trước khi người dùng nhìn thấy frame.

## 9. Tác dụng phụ trong SSR và hydration

Với server-side rendering (SSR), framework có thể render HTML ở server trước khi gửi tới trình duyệt. Môi trường server không có đầy đủ browser API như window, document, localStorage hoặc DOM.

Do đó:

- Không đọc window/document trực tiếp trong phần render nếu component có thể được render trên server.
- Không truy cập localStorage trong render nếu không có lớp abstraction phù hợp.
- Effect chạy ở phía client sau khi component được mount/commit theo cơ chế framework; effect không phải nơi tạo HTML SSR.
- Dữ liệu cần cho HTML ban đầu nên được lấy ở cơ chế server data loading hoặc loader tương ứng của framework.
- Kết quả render server và lần render đầu ở client cần tương thích để tránh hydration mismatch.

Ví dụ, thay vì đọc chiều rộng màn hình ngay trong render, có thể dùng effect để cập nhật sau khi mount:

~~~jsx
function ViewportWidth() {
  const [width, setWidth] = useState(null);

  useEffect(() => {
    function update() {
      setWidth(window.innerWidth);
    }

    update();
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);

  return <p>{width === null ? "Đang xác định..." : width}</p>;
}
~~~

Lần render đầu có thể hiển thị trạng thái trung tính giống nhau trên server và client; sau khi mount, effect mới đọc kích thước cửa sổ.

## 10. Render lặp, Strict Mode và tính idempotent

Framework có thể render lại component nhiều lần để phản ánh state mới, kiểm tra tính thuần hoặc tối ưu cập nhật. Trong React Strict Mode ở môi trường phát triển, React có thể chạy thêm một chu kỳ setup → cleanup → setup cho effect nhằm phát hiện logic không có cleanup đúng.

Điều này có thể làm lộ các lỗi như:

- Đăng ký listener hai lần nhưng chỉ gỡ một lần.
- Mở hai kết nối mà không đóng kết nối đầu.
- Tạo timer không được hủy.
- Gửi request ghi dữ liệu từ effect và tạo bản ghi trùng.
- Giả định effect chỉ chạy đúng một lần trong toàn bộ vòng đời ứng dụng.

Một effect tốt phải có thể setup và cleanup nhất quán. Nếu setup được chạy lại, trạng thái hệ thống bên ngoài vẫn phải đúng sau khi chu kỳ setup/cleanup hoàn tất.

Idempotency có nghĩa thực hiện cùng một thao tác nhiều lần không làm thay đổi kết quả cuối ngoài ý muốn. Không phải mọi setup đều tự nhiên idempotent; cần thiết kế API hoặc lớp tích hợp để tránh trùng tài nguyên. Với thao tác ghi server, dùng idempotency key hoặc kiểm tra trạng thái trước khi tạo mới khi nghiệp vụ yêu cầu.

Không nên tắt Strict Mode chỉ để che giấu tác dụng phụ bị lặp. Hãy sửa cặp setup/cleanup hoặc chuyển hành động do người dùng khởi phát sang event handler.

## 11. Effect không phải nơi cho mọi phép tính

Một lỗi thiết kế thường gặp là dùng effect để tính một giá trị có thể suy ra trực tiếp từ props hoặc state.

~~~jsx
function Cart({ items }) {
  const [total, setTotal] = useState(0);

  useEffect(() => {
    setTotal(items.reduce((sum, item) => sum + item.price, 0));
  }, [items]);

  return <p>Tổng tiền: {total}</p>;
}
~~~

total là dữ liệu dẫn xuất từ items. Effect tạo thêm một lần cập nhật state và có thể làm UI hiển thị giá trị cũ trong một render trước khi đồng bộ.

Có thể tính trực tiếp trong render:

~~~jsx
function Cart({ items }) {
  const total = items.reduce((sum, item) => sum + item.price, 0);
  return <p>Tổng tiền: {total}</p>;
}
~~~

Nếu phép tính thực sự tốn kém, dùng cơ chế memoization phù hợp để tránh tính lại khi đầu vào không đổi. Nhưng không cần effect chỉ để đồng bộ hai state mà một state có thể được suy ra từ state còn lại.

Effect nên được dành cho đồng bộ với hệ thống bên ngoài: DOM, network, subscription, timer, browser API hoặc thư viện imperative.

## 12. Khi nào nên dùng event handler, effect hoặc dịch vụ riêng?

| Nhu cầu | Vị trí phù hợp | Lý do |
|---|---|---|
| Gửi form khi người dùng bấm submit | Event handler hoặc action của framework | Hành động gắn với sự kiện rõ ràng. |
| Ghi analytics khi người dùng chọn một nút | Event handler | Tránh ghi mỗi lần render. |
| Đồng bộ document.title với tiêu đề trang | Effect/lifecycle | Giá trị cần theo dõi props/state. |
| Đăng ký resize listener | Effect/lifecycle | Có setup và cleanup theo component. |
| Mở WebSocket khi vào một room | Effect hoặc service dùng chung | Kết nối phụ thuộc room và cần đóng khi rời. |
| Tính tổng từ danh sách sản phẩm | Render/selector/memoization | Là phép tính thuần từ dữ liệu hiện có. |
| Polling dữ liệu cho nhiều màn hình | Data service/query cache | Tránh mỗi component tự tạo timer và request riêng. |
| Gửi email hoặc thanh toán | Event handler gọi service/API | Đây là hành động nghiệp vụ có tác dụng phụ không thể undo bằng cleanup. |
| Đăng ký tài nguyên toàn ứng dụng | Application/service lifecycle | Vòng đời dài hơn một component đơn lẻ. |

Không phải mọi tác dụng phụ đều nên nằm trong component. Nếu nhiều component cần cùng một subscription hoặc cache, đặt nó trong một service/store có vòng đời rõ ràng thường dễ kiểm soát hơn.

## 13. Lỗi thường gặp và cách xử lý

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gọi API trong render | Request lặp hoặc phát sinh khi render bị bỏ qua. | Dùng event handler hoặc data-loading mechanism phù hợp. |
| Effect không có cleanup | Listener, timer hoặc connection bị rò rỉ. | Trả cleanup tương ứng với setup. |
| Thiếu dependency | Effect dùng props/state cũ. | Khai báo đầy đủ dependency và kiểm tra stale closure. |
| Dependency luôn đổi do object/function mới | Effect chạy lại liên tục. | Tạo giá trị trong effect hoặc ổn định dependency khi cần. |
| Dùng effect để tính dữ liệu dẫn xuất | Thêm state và render trung gian không cần thiết. | Tính trong render hoặc selector. |
| Request cũ ghi đè kết quả mới | UI hiển thị dữ liệu sai. | Abort request hoặc kiểm tra request ID/active flag. |
| Gửi hành động ghi từ effect mount | Có thể tạo bản ghi hoặc giao dịch trùng. | Đưa hành động vào event handler và bảo vệ idempotency ở server. |
| Truy cập browser API trong SSR render | Lỗi do window/document không tồn tại. | Chỉ truy cập sau mount hoặc dùng API server/client riêng. |
| Dùng cleanup để hoàn tác nghiệp vụ | Không thể đảo ngược email, thanh toán hoặc hành động bên ngoài. | Thiết kế command, compensation hoặc API nghiệp vụ riêng. |

## 14. Kiểm thử tác dụng phụ và vòng đời

Kiểm thử component khai báo cần xác minh cả giao diện lẫn tương tác với hệ thống ngoài.

### Kiểm thử render

- Cùng props/state có tạo mô tả UI tương đương không?
- Render có gọi API, ghi analytics hoặc thay đổi biến toàn cục không?
- Giá trị dẫn xuất có đúng khi đầu vào thay đổi không?
- Render server và client ban đầu có tương thích không?

### Kiểm thử effect và cleanup

- Khi mount, listener/timer/subscription được đăng ký đúng một lần cho một chu kỳ setup không?
- Khi dependency đổi, tài nguyên cũ có được cleanup trước khi tài nguyên mới được tạo không?
- Khi unmount, listener, timer, socket và observer có được giải phóng không?
- Chạy setup → cleanup → setup có tạo ra trạng thái cuối đúng không?

### Kiểm thử bất đồng bộ

- Request hoàn tất sau khi unmount có còn cập nhật state không?
- Request cũ hoàn tất sau request mới có ghi đè kết quả không?
- Abort có được xử lý mà không hiển thị lỗi giả không?
- Lỗi mạng, timeout, retry và response không hợp lệ được biểu diễn ra sao?

### Công cụ và chiến lược

- Dùng fake timers để kiểm tra timer mà không phải chờ thời gian thật.
- Dùng mock server hoặc request interception để kiểm soát response và thứ tự hoàn tất.
- Dùng fake event emitter/WebSocket để kiểm tra subscribe và unsubscribe.
- Kiểm tra listener hoặc connection đã bị đóng sau unmount.
- Dùng React Strict Mode trong môi trường test/development để phát hiện setup/cleanup không cân bằng.
- Kiểm tra hành động ghi bằng idempotency hoặc assertion số lần request ở đúng tầng.

Tránh chỉ kiểm tra số lần render để kết luận side effect chạy bao nhiêu lần. Render, commit, effect và sự kiện là những giai đoạn khác nhau.

## 15. Quy trình thiết kế một tác dụng phụ

Trước khi thêm một effect, hãy trả lời:

1. Hệ thống bên ngoài nào cần được đồng bộ: DOM, network, timer, event bus hay thư viện khác?
2. Việc này phát sinh do hành động cụ thể của người dùng hay do một giá trị trong UI thay đổi?
3. Có thể thực hiện trong event handler hoặc data-loading layer thay vì effect không?
4. Giá trị nào quyết định vòng đời của tác vụ và cần nằm trong dependency?
5. Setup tạo ra tài nguyên gì, cleanup sẽ giải phóng tài nguyên nào?
6. Nếu setup chạy lại, kết quả có đúng và không tạo trùng không?
7. Nếu request hoàn tất muộn hoặc component unmount, callback cần được xử lý thế nào?
8. Công việc có thể chia sẻ giữa nhiều component và nên chuyển sang service/store không?
9. SSR, hydration, retry và lỗi mạng ảnh hưởng ra sao?
10. Có thể kiểm thử setup, cleanup và hành vi bất đồng bộ một cách xác định không?

Một mô hình dễ nhớ:

~~~text
Props / State
     |
     v
   Render -----------------> UI description
     |
     v
   Commit
     |
     v
   Effect setup -----------> External system
     |                            |
     | dependency changes         |
     v                            |
   Cleanup <----------------------+
     |
     v
   Setup with new inputs
     |
     v
   Unmount -> Cleanup
~~~

Sơ đồ mô tả vòng đời effect khái quát; thời điểm chạy cụ thể và cơ chế cleanup tùy framework. Trong React, effect setup chạy sau commit và cleanup chạy trước lần setup kế tiếp hoặc khi component unmount.

## Ghi nhớ

Giao diện khai báo nên giữ render thuần và có thể dự đoán. Event handler xử lý hành động do người dùng khởi phát; effect/lifecycle đồng bộ component với hệ thống bên ngoài và phải có cleanup tương ứng. Hãy khai báo dependency chính xác, xử lý request bất đồng bộ và race condition, tránh đặt hành động nghiệp vụ không thể hoàn tác trong effect, đồng thời kiểm thử cả setup, cleanup, unmount và SSR. Tác dụng phụ được đặt đúng vòng đời sẽ giúp UI ổn định, tránh rò rỉ tài nguyên và giữ được lợi ích của mô hình khai báo.
