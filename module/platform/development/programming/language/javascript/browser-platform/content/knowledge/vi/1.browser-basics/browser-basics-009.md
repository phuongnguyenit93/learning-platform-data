# Secure context, quyền truy cập và phát hiện khả năng trình duyệt

> **Trọng tâm:** Phân biệt điều kiện môi trường, điểm vào API, trạng thái quyền và kết quả của từng thao tác trước khi cập nhật giao diện. Nguyên tắc cốt lõi là kiểm chứng đúng lớp và giữ đường thay thế hoạt động, không biến phát hiện khả năng hay một lần được cấp quyền thành lời hứa lấy được dữ liệu.

## Mục tiêu học tập

- Phân loại bằng chứng của secure context, feature detection, trạng thái quyền và kết quả thao tác.
- Thiết kế kiểm tra đúng phương thức cần dùng mà không dựa vào tên hoặc phiên bản trình duyệt.
- Xử lý riêng lỗi truy vấn quyền, quyền bị từ chối và lỗi lấy dữ liệu thực tế.
- Bảo vệ lựa chọn mới của người học trước callback cũ bằng mã thế hệ yêu cầu.
- Kiểm chứng đường nhập tay, nhánh lỗi và cleanup bằng dữ liệu giả mà không xin quyền thật.

Một tính năng trình duyệt có thể xuất hiện trong tài liệu hướng dẫn nhưng không dùng được ở trang đang mở. Cần phân biệt môi trường có đáp ứng điều kiện bảo mật, API có được cung cấp, người dùng có cho phép và thao tác có lấy được kết quả hay không. Bài này xây dựng một bảng thử nghiệm có nhánh nhập tay, thay vì xem mọi thất bại là “trình duyệt không hỗ trợ”.

Phạm vi là JavaScript chạy trong trình duyệt: đọc DOM, nhận sự kiện, phát hiện khả năng và cập nhật giao diện theo kết quả thật. Không yêu cầu người học tắt cơ chế bảo vệ, đổi cờ bảo mật hay tìm cách vượt quyết định từ chối.

## 1. Đặt câu hỏi theo từng lớp

Khi nút “Dùng vị trí” không trả kết quả, lập phiếu kiểm tra cho **lần thao tác hiện tại**:

| Câu hỏi | Bằng chứng nên ghi | Không suy ra từ bằng chứng đó |
| --- | --- | --- |
| Trang có được nhận diện là secure context? | `globalThis.isSecureContext` | Ứng dụng đáng tin về mọi mặt. |
| Điểm vào cần dùng có tồn tại? | Kiểu của đúng phương thức. | Mọi tham số và mọi lần gọi đều thành công. |
| Có thông tin về trạng thái quyền? | Kết quả truy vấn hoặc việc không truy vấn được. | Không truy vấn được tức là người dùng từ chối. |
| Thao tác đã bắt đầu và kết thúc chưa? | Trạng thái đang chờ, callback thành công hoặc lỗi. | Có nút bấm tức là đã có dữ liệu. |
| Giao diện đã dùng kết quả đúng lượt chưa? | Mã lượt yêu cầu và giá trị đang hiển thị. | Callback cũ tự biết người dùng đã chọn nhập tay. |

Đây là cách tổ chức chẩn đoán cho ứng dụng mẫu, không phải một API tổng quát mà trình duyệt cung cấp. Các lớp không hợp thành một biến `supported` duy nhất. Một ứng dụng có thể hiển thị “API có mặt, chưa có kết quả” mà không mâu thuẫn.

Sơ đồ dưới đây mô tả quyết định của **panel mẫu**, trong đó lấy vị trí là hành động tùy chọn do người học chọn. Nhánh truy vấn quyền chỉ giúp giải thích, không thay thế kết quả thao tác:

```mermaid
flowchart TD
    A["Mount panel và giữ đường nhập tay"] --> B{"Secure context?"}
    B -->|Không| C["Chỉ cung cấp nhập tay"]
    B -->|Có| D{"Có đúng phương thức cần dùng?"}
    D -->|Không| C
    D -->|Có| E["Cung cấp lựa chọn vị trí"]
    E --> F["Người học chủ động bấm lấy vị trí"]
    F --> G["Gọi API và giữ mã thế hệ"]
    G --> H{"Callback còn thuộc lượt hiện hành?"}
    H -->|Không| I["Bỏ qua kết quả cũ"]
    H -->|Có| J{"Thành công và dữ liệu hợp lệ?"}
    J -->|Có| K["Cập nhật điểm đã chọn"]
    J -->|Không| L["Giải thích lỗi; giữ lựa chọn cũ và nhập tay"]
    E -.-> M["Truy vấn quyền nếu có; hiển thị trạng thái hoặc không rõ"]
```

Ví dụ, nhóm phát triển nhận hai báo lỗi:

- Máy A không có phương thức cần dùng ở trang hiện tại.
- Máy B có phương thức, nhưng lần lấy dữ liệu kết thúc với lỗi.

Gộp cả hai thành “không hỗ trợ” làm mất hướng xử lý. Với A, kiểm tra bối cảnh và khả năng. Với B, cần xem trạng thái và lỗi của lần thao tác. Sản phẩm vẫn nên cung cấp đường nhập tay cho cả hai, nếu nghiệp vụ cho phép.

## 2. Secure context không chỉ là phép kiểm tra chuỗi URL

Secure context là một phân loại của môi trường thực thi. HTTPS hợp lệ thường đáp ứng điều kiện cho tài liệu cấp cao nhất; loopback và `localhost` phục vụ phát triển có quy tắc tin cậy riêng. Tài liệu HTTPS trong cây iframe còn chịu ảnh hưởng của các tài liệu tổ tiên. Vì vậy, kiểm tra `location.protocol === "https:"` không thay thế `isSecureContext`. Nội dung từ `file:` cũng không nên được dùng để đại diện cho cách triển khai web thật. [Secure Contexts](https://www.w3.org/TR/secure-contexts/)

```js
const report = {
  url: location.href,
  secureContext: globalThis.isSecureContext === true,
  insideFrame: window.self !== window.top
};
console.table(report);
```

Đoạn mã chỉ quan sát chính trang đang chạy, không thử đọc DOM của trang cha. Nếu kết quả khác giữa mở trực tiếp và nhúng trong hệ thống quản lý học tập, ghi lại hai cách mở ấy trong báo lỗi. Đừng sửa mã lấy dữ liệu trước khi nhóm xác định được điều kiện môi trường khác nhau ở đâu.

Khi kiểm thử trên điện thoại, địa chỉ IP nội bộ của máy phát triển không phải `localhost` của điện thoại. Đó là một địa chỉ khác với máy đang chạy trang. Dùng cấu hình HTTPS phù hợp cho môi trường thử nghiệm được quản lý, thay vì lấy kết quả trên máy phát triển để khẳng định điện thoại cũng có cùng điều kiện.

`isSecureContext` là bằng chứng về phân loại môi trường, không phải chứng nhận chất lượng mã. Một trang được phép dùng API vẫn có thể xử lý dữ liệu sai, giữ dữ liệu quá lâu hoặc hiển thị nhầm kết quả. Những trách nhiệm ứng dụng đó phải được thiết kế và kiểm thử riêng.

## 3. Phát hiện khả năng đúng tại điểm sử dụng

Web IDL cho phép đánh dấu một giao diện hoặc thành viên là chỉ được cung cấp trong secure context. Vì thế, thiếu một thuộc tính có thể liên quan tới bối cảnh, không chỉ phiên bản trình duyệt. Phải kiểm tra đúng thành viên sẽ gọi; kiểm tra được đối tượng cha chưa đủ. [Web IDL: SecureContext](https://webidl.spec.whatwg.org/#SecureContext)

```js
function canAttemptGeolocation(view, nav) {
  return view.isSecureContext === true &&
    typeof nav.geolocation?.getCurrentPosition === "function";
}
```

Hàm trả lời một câu hỏi hẹp: **có đủ điều kiện đầu vào để ứng dụng thử đường này không?** Tên hàm không phải `willGetPosition`, bởi chưa có vị trí nào được lấy. Tham số `view` và `nav` làm phụ thuộc rõ ràng và cho phép thử logic bằng đối tượng giả, không cần cấp quyền thật.

So sánh hai cách ra quyết định:

```js
// Không dùng tên nhà cung cấp hoặc phiên bản làm điều kiện nghiệp vụ.
function chooseMode(view, nav) {
  return canAttemptGeolocation(view, nav)
    ? "offer-location-button"
    : "manual-only";
}
```

Thiết kế này kiểm tra khả năng ứng dụng cần, thay vì dự đoán bằng tên trình duyệt. Nếu có thêm một trường cấu hình, chẳng hạn `enableLocationPanel`, kết hợp nó như quyết định của sản phẩm và giữ tên khác với kiểm tra nền tảng. Quản trị viên có thể tắt tính năng, dù API vẫn có mặt.

Cũng không nên dò hàng chục API không liên quan rồi gửi toàn bộ kết quả về máy chủ. Với bảng thử nghiệm của bài này, chỉ cần biết API vị trí có điểm vào hay không và hiển thị kết quả ngay trong trang. Chẩn đoán càng tập trung càng dễ giải thích cho người kiểm thử.

## 4. Quyền truy cập là thông tin trạng thái, không phải kết quả công việc

Permissions API cho phép truy vấn trạng thái như `granted`, `prompt`, `denied` và theo dõi thay đổi qua đối tượng `PermissionStatus`. Truy vấn không thay thế việc gọi API chức năng. Tên quyền không được trình duyệt hỗ trợ có thể làm Promise bị từ chối; trường hợp đó khác với kết quả `denied`. [Permissions](https://www.w3.org/TR/permissions/)

```js
async function readLocationPermission(nav) {
  if (typeof nav.permissions?.query !== "function") {
    return { kind: "unknown", reason: "query-unavailable" };
  }

  try {
    const status = await nav.permissions.query({ name: "geolocation" });
    return { kind: "known", state: status.state, status };
  } catch {
    return { kind: "unknown", reason: "query-failed" };
  }
}
```

Trong giao diện, hiển thị ba câu khác nhau:

- `granted`: “Trạng thái quyền hiện tại: đã cho phép.”
- `denied`: “Trạng thái quyền hiện tại: bị từ chối hoặc bị giới hạn.”
- Không truy vấn được: “Không đọc được trạng thái quyền; có thể dùng nhập tay.”

Đừng ghi “người dùng vừa bấm từ chối” chỉ từ một trạng thái. Ứng dụng không quan sát được mọi quyết định giao diện hay chính sách của trình duyệt. Cũng đừng lưu một lần `granted` vào dữ liệu nghiệp vụ rồi sử dụng mãi. Bảng của bài này truy vấn để giải thích, nhưng vẫn nhận thành công hoặc lỗi từ thao tác thật.

## 5. Chính sách của trang nhúng và yêu cầu tương tác là các lớp riêng

Permissions Policy cho phép bên triển khai giới hạn tính năng bằng header và thuộc tính `allow` của iframe. Tài liệu con không thể tự mở rộng một giới hạn mà chính sách kế thừa đã cấm. Cấp phép bằng chính sách không đồng nghĩa người dùng đã đồng ý. [Permissions Policy](https://www.w3.org/TR/permissions-policy/)

Ví dụ cấu hình có chủ ý để **không cho dùng vị trí** trong hệ thống:

```http
Permissions-Policy: geolocation=()
```

Nếu sản phẩm có cấu hình đó, đường nhập tay là kết quả dự kiến. Không đưa lời khuyên “cứ thêm `allow` để hết lỗi” mà chưa kiểm tra yêu cầu của bên vận hành. Cách sửa đúng có thể là giữ nguyên chính sách và bỏ nút lấy vị trí ở phiên bản nhúng.

Một số API khác còn yêu cầu user activation. HTML phân biệt trạng thái kích hoạt tạm thời và trạng thái cho biết người dùng đã từng tương tác; có thao tác tiêu thụ trạng thái tạm thời. Việc gọi lại bằng timer hoặc phát một sự kiện do mã tạo không phải cách thay thế tương tác thật. [HTML: Tracking user activation](https://html.spec.whatwg.org/multipage/interaction.html#tracking-user-activation)

Không áp một quy tắc lên tất cả API. Ví dụ sau chọn lấy vị trí khi người dùng bấm vì minh bạch về sản phẩm; nó không tuyên bố mọi trình duyệt bắt buộc Geolocation có cùng điều kiện kích hoạt như API cửa sổ mới hay clipboard.

## 6. Sản phẩm mẫu: bảng chọn điểm xuất phát có đường nhập tay

### Yêu cầu thử nghiệm

Một ứng dụng học tập ngoài trời muốn ghi nhận **điểm xuất phát hiển thị trong phiên học**. Người học được chọn nhập nhãn địa điểm hoặc chủ động dùng vị trí thiết bị. Bảng này không tìm địa điểm gần nhất, không gửi tọa độ đi mạng và không ghi vào bộ nhớ lâu dài. Mục đích là quan sát cách giao diện chuyển trạng thái khi tính năng tùy chọn có hoặc không dùng được.

Đầu ra được chấp nhận:

1. Nhập một nhãn như “Cổng khu thực hành”, bấm “Dùng nhãn nhập tay”, nhìn thấy đúng nhãn.
2. Bấm lấy vị trí thì trang mới gọi Geolocation; nếu thành công, chỉ hiển thị vĩ độ và kinh độ trong trang.
3. Nếu đang chờ mà người học chọn nhập tay, kết quả vị trí đến muộn không được ghi đè nhãn.
4. Nếu không dùng được API hoặc không lấy được kết quả, nhãn nhập tay vẫn hoạt động.

Đặt hai tệp dưới đây trong cùng thư mục thử nghiệm và phục vụ bằng máy chủ phát triển phù hợp. Tính năng vị trí chỉ nên được thử bởi chính người kiểm thử có chủ ý; không yêu cầu cấp quyền thật để kiểm tra các nhánh logic bằng mock.

### Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chọn điểm xuất phát</title>
  <script type="module" src="./app.js"></script>
</head>
<body>
  <main>
    <h1>Chọn điểm xuất phát của buổi học</h1>
    <p>Vị trí là tùy chọn. Bảng chỉ hiển thị trong trang, không gửi dữ liệu đi.</p>
    <p id="capability"></p>
    <p id="permission"></p>

    <div>
      <label for="manual-place">Nhãn điểm xuất phát</label>
      <input id="manual-place" maxlength="80" autocomplete="off"
             placeholder="Ví dụ: Cổng khu thực hành">
      <button id="use-manual" type="button">Dùng nhãn nhập tay</button>
    </div>

    <p>
      <button id="use-location" type="button">Dùng vị trí thiết bị</button>
      <button id="ignore-location" type="button" disabled>Bỏ qua lượt đang chờ</button>
    </p>
    <p id="operation" role="status" aria-live="polite"></p>
    <p>Điểm đã chọn: <output id="selection">Chưa chọn</output></p>
  </main>
</body>
</html>
```

### Tệp `app.js`

```js
function canAttemptGeolocation(view, nav) {
  return view.isSecureContext === true &&
    typeof nav.geolocation?.getCurrentPosition === "function";
}

export function mountLocationPanel(doc, view, nav) {
  const ids = [
    "capability", "permission", "manual-place", "use-manual",
    "use-location", "ignore-location", "operation", "selection"
  ];
  const ui = Object.fromEntries(ids.map(id => [id, doc.getElementById(id)]));
  if (Object.values(ui).some(node => node === null)) {
    throw new Error("Thiếu phần tử bắt buộc của bảng chọn điểm xuất phát.");
  }

  let disposed = false;
  let generation = 0;
  let pending = false;
  let permissionStatus = null;

  function showOperation(text) {
    ui.operation.textContent = text;
  }

  function updateButtons() {
    ui["use-location"].disabled =
      pending || !canAttemptGeolocation(view, nav);
    ui["ignore-location"].disabled = !pending;
  }

  function showPermission() {
    if (!permissionStatus) return;
    const messages = {
      granted: "Trạng thái quyền hiện tại: đã cho phép.",
      prompt: "Trạng thái quyền hiện tại: có thể cần người dùng quyết định.",
      denied: "Trạng thái quyền hiện tại: bị từ chối hoặc bị giới hạn."
    };
    ui.permission.textContent =
      messages[permissionStatus.state] ?? "Trạng thái quyền chưa nhận diện.";
  }

  async function observePermission() {
    if (typeof nav.permissions?.query !== "function") {
      ui.permission.textContent = "Không có API truy vấn quyền; nhập tay vẫn dùng được.";
      return;
    }
    try {
      const status = await nav.permissions.query({ name: "geolocation" });
      if (disposed) return;
      permissionStatus = status;
      showPermission();
      status.addEventListener("change", showPermission);
    } catch {
      if (!disposed) {
        ui.permission.textContent = "Không đọc được trạng thái quyền; chưa kết luận bị từ chối.";
      }
    }
  }

  function useManual() {
    if (disposed) return;
    const place = ui["manual-place"].value.trim();
    if (place.length === 0 || place.length > 80) {
      showOperation("Nhập nhãn địa điểm từ 1 đến 80 ký tự.");
      return;
    }
    generation += 1;
    pending = false;
    ui.selection.textContent = place;
    showOperation("Đã dùng nhãn nhập tay; kết quả vị trí cũ sẽ được bỏ qua.");
    updateButtons();
  }

  function ignorePending() {
    if (disposed || !pending) return;
    generation += 1;
    pending = false;
    showOperation("Ứng dụng bỏ qua kết quả của lượt vừa chờ. Bạn có thể nhập tay.");
    updateButtons();
  }

  function useLocation() {
    if (disposed || pending) return;
    if (!canAttemptGeolocation(view, nav)) {
      showOperation("Không thể thử lấy vị trí ở bối cảnh này. Hãy dùng nhãn nhập tay.");
      updateButtons();
      return;
    }

    pending = true;
    const ownGeneration = ++generation;
    showOperation("Đang chờ quyết định hoặc kết quả vị trí. Nhập tay vẫn khả dụng.");
    updateButtons();

    const stillCurrent = () => !disposed && ownGeneration === generation;
    const fail = text => {
      if (!stillCurrent()) return;
      pending = false;
      showOperation(text);
      updateButtons();
    };

    try {
      nav.geolocation.getCurrentPosition(
        position => {
          if (!stillCurrent()) return;
          const lat = position?.coords?.latitude;
          const lon = position?.coords?.longitude;
          if (!Number.isFinite(lat) || !Number.isFinite(lon) ||
              lat < -90 || lat > 90 || lon < -180 || lon > 180) {
            fail("Kết quả không có tọa độ hợp lệ. Hãy nhập nhãn địa điểm.");
            return;
          }
          pending = false;
          ui.selection.textContent =
            `Vĩ độ ${lat.toFixed(4)}, kinh độ ${lon.toFixed(4)}`;
          showOperation("Đã nhận kết quả; số hiển thị không phải cam kết độ chính xác.");
          updateButtons();
        },
        error => {
          const messages = {
            1: "Không được phép lấy vị trí trong lần thử này. Bạn có thể nhập tay.",
            2: "Chưa lấy được vị trí từ môi trường thiết bị. Bạn có thể nhập tay.",
            3: "Đã hết thời gian lấy vị trí. Bạn có thể nhập tay."
          };
          fail(messages[error?.code] ?? "Không lấy được vị trí. Bạn có thể nhập tay.");
        },
        { enableHighAccuracy: false, maximumAge: 60_000, timeout: 8_000 }
      );
    } catch {
      fail("Lời gọi lấy vị trí không thực hiện được. Bạn có thể nhập tay.");
    }
  }

  ui.capability.textContent = view.isSecureContext === true
    ? "Trang được nhận diện là secure context."
    : "Trang chưa được nhận diện là secure context; dùng nhãn nhập tay.";
  if (view.isSecureContext === true && !canAttemptGeolocation(view, nav)) {
    ui.capability.textContent += " Không có điểm vào Geolocation cần dùng.";
  }
  ui["use-manual"].addEventListener("click", useManual);
  ui["use-location"].addEventListener("click", useLocation);
  ui["ignore-location"].addEventListener("click", ignorePending);
  showOperation("Chọn nhập tay hoặc chủ động thử vị trí thiết bị.");
  updateButtons();
  void observePermission();

  return function dispose() {
    if (disposed) return;
    disposed = true;
    generation += 1;
    ui["use-manual"].removeEventListener("click", useManual);
    ui["use-location"].removeEventListener("click", useLocation);
    ui["ignore-location"].removeEventListener("click", ignorePending);
    permissionStatus?.removeEventListener("change", showPermission);
  };
}

mountLocationPanel(document, window, navigator);
```

### Đọc các nhánh của sản phẩm

Giới hạn nhãn của ví dụ là `80` **đơn vị mã UTF-16** theo `String.length` và `maxlength`, không phải phép đếm cụm ký tự người dùng nhìn thấy. Chẳng hạn một emoji có thể dùng hơn một đơn vị mã. Đây là quy tắc đơn giản, thống nhất ở cả giao diện và hàm kiểm tra; sản phẩm cần giới hạn theo ký tự hiển thị phải chọn một cách đếm khác và kiểm thử riêng.

- **Mở trang:** chưa gọi `getCurrentPosition()`. Kiểm tra trong test bằng một bộ đếm lời gọi, không chỉ dựa vào việc không thấy hộp thoại. Trình duyệt có thể đã có quyết định quyền từ trước.
- **Nhập tay thành công:** nhãn được ghi bằng `textContent`, không được diễn giải thành HTML. Có thể nhập chuỗi `<b>Cổng A</b>` để kiểm tra rằng nó hiện nguyên văn.
- **Bấm lấy vị trí:** nút bị vô hiệu hóa trong lúc chờ để tránh tạo các lượt song song do bấm liên tiếp. Nút nhập tay vẫn được giữ lại.
- **Kết quả thành công:** ứng dụng kiểm tra dữ liệu và chỉ hiển thị cho lượt hiện hành. Làm tròn bốn chữ số thập phân phục vụ bố cục, không biến kết quả thành phép đo chính xác hơn.
- **Lỗi hoặc không được phép:** hiển thị thông báo tương ứng và không thay đổi điểm đã chọn trước đó. Thử lại là quyết định của người học, không có vòng lặp tự gọi lại.
- **Bỏ qua lượt chờ:** tăng `generation` khiến callback cũ không còn quyền cập nhật giao diện. Đây là hủy hiệu lực kết quả ở tầng ứng dụng, không phải API hủy yêu cầu Geolocation và không đảm bảo đóng hộp thoại trình duyệt.

Geolocation có callback thành công và lỗi; cần xử lý các mã lỗi thay vì chỉ ghi một nhánh thành công. `maximumAge` chấp nhận tuổi dữ liệu cache, `timeout` giới hạn giai đoạn lấy vị trí, không phải lời hứa rằng hộp thoại xin quyền phải kết thúc trong số mili giây ấy. [Geolocation](https://www.w3.org/TR/geolocation/)

### Lý do cho các quyết định thiết kế

1. **Nhập tay độc lập với quyền:** chọn điểm xuất phát là công việc của người học; lấy tọa độ chỉ là một cách cung cấp dữ liệu. Không cần một quyền trình duyệt để gõ nhãn.
2. **Trạng thái quyền chỉ giải thích:** ứng dụng không đổi nút nhập tay theo `granted` hay `denied`. Ngay cả khi có trạng thái thuận lợi, lần thao tác vẫn phải tự xử lý lỗi.
3. **Bảo vệ lựa chọn mới hơn:** nhãn vừa nhập có ưu tiên hơn callback cũ. Mã `generation` biểu đạt quy tắc đó rõ hơn việc kiểm tra xem ô output có rỗng hay không.
4. **Không giữ dữ liệu ngoài phạm vi ví dụ:** không có Fetch, cookie, Local Storage hay log tọa độ. Nếu sản phẩm thật cần gửi vị trí, đó phải là một thiết kế dữ liệu và thông báo riêng, không thêm ngầm vào panel.
5. **Có bước tháo giao diện:** hàm `dispose()` bỏ listener và vô hiệu hóa callback. Trong ứng dụng một trang, gọi nó khi tháo panel; bản HTML độc lập không cần tự gọi ngay sau khi mount.

## 7. Kiểm thử mà không phụ thuộc quyền thật

Có hai nhóm kiểm thử, không thay thế nhau:

**Kiểm thử logic bằng đối tượng giả:** truyền `view` và `nav` vào `mountLocationPanel()`. Cho `getCurrentPosition()` giữ callback để người kiểm thử chủ động gọi thành công hoặc lỗi. Cách này kiểm tra chuyển trạng thái của ứng dụng, không chứng minh trình duyệt thật sẽ cấp phép.

**Kiểm thử tích hợp có kiểm soát:** mở trang trong môi trường và hồ sơ thử nghiệm đã được chấp thuận. Ghi URL, mở trực tiếp hay iframe, giá trị `isSecureContext` và kết quả thao tác. Không thu thập tọa độ cá nhân vào phiếu báo lỗi. Với lỗi cấp quyền, chỉ cần lưu mã lỗi và nhánh giao diện đã xuất hiện.

Bảng dữ liệu giả để kiểm tra logic:

| Kịch bản | Dữ kiện giả | Kết quả cần khẳng định |
| --- | --- | --- |
| Không đủ bối cảnh | `view.isSecureContext = false` | Nút vị trí bị tắt; nhập tay vẫn cập nhật output. |
| Thiếu điểm vào | `nav` không có `geolocation` | Không ném lỗi khi mount; không gọi API. |
| Thành công | Callback nhận `latitude: 10.123456`, `longitude: 106.654321` | Output ghi `10.1235` và `106.6543`. Đây là số giả cho bài thử. |
| Từ chối | Callback lỗi có `code: 1` | Thông báo không được phép; output cũ giữ nguyên. |
| Nhập tay khi chờ | Giữ callback, nhập “Cổng B”, sau đó trả vị trí | “Cổng B” không bị ghi đè. |
| Truy vấn không hỗ trợ | `permissions.query()` trả Promise từ chối | Chỉ chẩn đoán quyền trở thành không rõ; nhập tay vẫn chạy. |
| Tháo panel khi chờ | Gọi hàm cleanup rồi gọi callback cũ | Không cập nhật DOM sau cleanup. |

Không nên biến kết quả mock thành một bảng “trình duyệt X chắc chắn hỗ trợ”. Bằng chứng của mock là hợp đồng của mã ứng dụng với các giá trị đầu vào. Bằng chứng của test tích hợp là môi trường cụ thể đã được thử, cần ghi đúng môi trường ấy.

## 8. Chẩn đoán trước khi thay đổi quyền hoặc cấu hình

Khi có báo lỗi, đi theo thứ tự đủ hẹp để xác định chủ sở hữu:

1. **Xác nhận đúng trang và cách mở.** Ghi liệu bảng chạy trực tiếp, trong iframe hay trong webview của ứng dụng khác. Không thay nguyên nhân bằng câu “trên máy tôi chạy được”.
2. **Đọc môi trường và điểm vào.** Giá trị `isSecureContext` và kiểu của phương thức là hai cột riêng. Đừng chỉ chụp thanh địa chỉ.
3. **Xem kết quả truy vấn nếu có.** “Không rõ” là một trạng thái chẩn đoán hợp lệ. Giữ lại lỗi loại truy vấn cho nhóm phát triển, nhưng không hiển thị dữ liệu thừa cho người học.
4. **Kiểm tra cấu hình do sản phẩm kiểm soát.** Nếu có iframe, nhờ người phụ trách triển khai đối chiếu chính sách đã định. Không yêu cầu người học tự mở rộng quyền của hệ thống.
5. **Theo dõi lần thao tác.** Có gọi phương thức hay chưa, nhánh lỗi nào chạy, callback có bị bỏ vì lựa chọn mới hơn hay không? Mã lượt yêu cầu hữu ích hơn việc ghi dữ liệu vị trí.
6. **Xác nhận đường thay thế.** Sau lỗi, nhập “Cổng thực hành” và bấm nhập tay. Nếu nhánh này cũng lỗi, panel còn vấn đề giao diện ngoài tính năng vị trí.

Ví dụ một phiếu kiểm thử đủ dùng:

```text
Bối cảnh: mở trực tiếp trên môi trường thử nghiệm HTTPS.
Secure context: true.
Điểm vào getCurrentPosition: có.
Truy vấn quyền: không đọc được trong hồ sơ này.
Thao tác: đã bấm nút; callback lỗi code 2.
Giao diện: hiện nhánh không lấy được vị trí; nhập tay thành công.
Không đính kèm tọa độ hoặc thông tin nhận diện thiết bị.
```

Phiếu này không kết luận vì sao hệ điều hành chưa cung cấp vị trí. Nó cho nhóm phát triển đủ dữ liệu để tái hiện nhánh giao diện mà không đòi thông tin cá nhân không cần thiết.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Dùng `location.protocol === "https:"` làm toàn bộ phép kiểm tra môi trường. | Chuỗi URL không mô tả đầy đủ quan hệ với cây tổ tiên; kết quả trực tiếp và nhúng có thể khác. | Đọc `isSecureContext` tại đúng tài liệu và ghi cách mở trực tiếp hay iframe trong ca thử, không tự hạ bảo vệ để đổi kết quả. |
| Thấy `navigator.geolocation` rồi gọi phương thức mà không kiểm tra. | Đối tượng cha không chứng minh đúng thành viên có thể gọi; lỗi có thể xảy ra trước khi có callback. | Kiểm tra `typeof nav.geolocation?.getCurrentPosition === "function"`; thử thêm ca đối tượng thiếu phương thức. |
| Gán `denied` trong mọi `catch` của `permissions.query()`. | Không hỗ trợ descriptor hoặc không truy vấn được bị trình bày thành quyết định từ chối. | Giữ trạng thái `unknown` riêng; test Promise bị từ chối và xác nhận giao diện không quy kết người dùng vừa từ chối. |
| Hiển thị “đã có vị trí” ngay khi thấy `granted`. | Quyền là một điều kiện, còn thiết bị vẫn có thể chưa cung cấp được dữ liệu hoặc trả dữ liệu không hợp lệ. | Chỉ ghi tọa độ sau callback thành công và kiểm tra hữu hạn/phạm vi; test `granted` đi kèm lỗi code `2`. |
| Tự gọi lại liên tục khi gặp lỗi không được phép. | Ứng dụng gây nhiễu và bỏ qua quyết định hoặc chính sách hiện hành, không cải thiện đường hoàn thành công việc. | Dừng lượt, giải thích lỗi và giữ nhập tay; bộ đếm mock phải cho thấy không có lần gọi mới khi người học chưa chọn thử lại. |
| Callback vị trí cũ ghi đè nhãn người học vừa nhập. | Kết quả bất đồng bộ không tự biết ý định mới; kiểm tra ô output trống hay không không thể hiện thứ tự lựa chọn. | Tăng `generation` khi nhập tay, bỏ qua hoặc cleanup; giữ callback trong mock rồi gọi muộn để xác nhận nhãn mới không đổi. |
| Hứa `timeout: 8000` sẽ đóng hộp thoại quyền sau đúng tám giây. | Tùy chọn giới hạn giai đoạn lấy vị trí, không phải bộ đếm cho toàn bộ tương tác xin quyền. | Mô tả riêng trạng thái đang chờ và nút bỏ qua kết quả của ứng dụng; không tuyên bố nút này hủy yêu cầu hay đóng hộp thoại của trình duyệt. |

## Bài thực hành

Mỗi bài dưới đây dùng dữ kiện giả hoặc quy tắc ứng dụng, không yêu cầu cấp quyền vị trí trên thiết bị thật.

1. **Kiểm tra khả năng tối thiểu.** Viết `canOffer(view, nav)` chỉ trả boolean, không gọi API. Cho A: `isSecureContext=false`, phương thức có mặt; B: `isSecureContext=true`, `geolocation={}`; C: `isSecureContext=true`, có hàm `getCurrentPosition`. Nộp mã hàm, ba kết quả A/B/C và phép kiểm tra bộ đếm lời gọi vẫn bằng `0`.
2. **Tách quyền khỏi khả năng.** Ba môi trường đều có điểm vào Geolocation. P không có `permissions.query`; Q có `query()` nhưng trả Promise bị từ chối; R trả `PermissionStatus.state="denied"`. Lập bảng ba hàng gồm thông tin quyền có thể báo, điều không được kết luận và đường hoàn thành công việc vẫn phải giữ. Không thêm lời khuyên mở rộng chính sách.
3. **Kiểm thử lựa chọn mới hơn.** Trên panel mẫu với secure context và mock API, bắt đầu lấy vị trí nhưng giữ callback. Sau đó nhập “Cổng B” và bấm nhập tay, rồi mới trả kết quả giả `(10.123456, 106.654321)`. Viết ba phép khẳng định cho output, trạng thái nút và số lần gọi API sau bước cuối; giải thích vai trò của mã thế hệ.
4. **Thiết kế tiêu chí chấp nhận cho tích hợp bị giới hạn.** Panel được nhúng trong sản phẩm chủ ý không cho dùng vị trí. Người học phải ghi nhãn điểm xuất phát, không bắt buộc tọa độ. Viết ba tiêu chí Given–When–Then cho: nhập nhãn hợp lệ; lượt API báo lỗi code `1`; panel bị tháo khi đang chờ. Với từng tiêu chí, chỉ rõ dữ liệu được giữ hoặc bị bỏ và bằng chứng test không cần tọa độ cá nhân.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Dùng đúng phương thức làm điều kiện và không gọi nó trong phép kiểm tra:

   ```js
   function canOffer(view, nav) {
     return view.isSecureContext === true &&
       typeof nav.geolocation?.getCurrentPosition === "function";
   }

   let calls = 0;
   const method = () => { calls += 1; };
   const results = [
     canOffer({ isSecureContext: false }, { geolocation: { getCurrentPosition: method } }),
     canOffer({ isSecureContext: true }, { geolocation: {} }),
     canOffer({ isSecureContext: true }, { geolocation: { getCurrentPosition: method } })
   ];
   console.assert(JSON.stringify(results) === "[false,false,true]");
   console.assert(calls === 0);
   ```

   A không đủ điều kiện môi trường của panel; B thiếu đúng phương thức; C có thể được cung cấp lựa chọn thử. `true` ở C chưa chứng minh sẽ có vị trí.
2. Bảng phân loại cần giữ khác biệt giữa “không biết” và một trạng thái quan sát được:

   | Môi trường | Thông tin có thể báo | Không được kết luận | Đường vẫn giữ |
   | --- | --- | --- | --- |
   | P | Không có cơ chế truy vấn quyền cần dùng. | Người học đã từ chối hoặc Geolocation không bao giờ hoạt động. | Nhập tay; lần thử vị trí nếu sản phẩm cho phép vẫn xử lý callback riêng. |
   | Q | Truy vấn quyền không thực hiện được. | Promise bị từ chối tương đương `state="denied"`. | Nhập tay; không tự lặp lại để ép có quyết định. |
   | R | Quyền hiện quan sát là `denied`, có thể liên quan quyết định hoặc giới hạn. | Người học vừa bấm từ chối trong phiên này hoặc mã biết nguyên nhân cụ thể. | Nhập tay và thông báo phù hợp, tôn trọng giới hạn. |

   Cả ba đều không được dùng trạng thái truy vấn làm kết quả nghiệp vụ “đã lấy được tọa độ”.
3. Sau callback muộn, `selection.textContent` vẫn là `"Cổng B"`. Vì lượt chờ của ứng dụng đã kết thúc khi nhập tay, `ignore-location.disabled` là `true`; trong môi trường mock có khả năng hợp lệ, `use-location.disabled` trở lại `false`. Bộ đếm `getCurrentPosition` vẫn bằng `1`, vì nhập tay và callback cũ không tạo lần thử mới. `generation` đã tăng khi nhập tay, còn callback giữ giá trị cũ; `stillCurrent()` trả `false` trước mọi thay đổi DOM.
4. Một bộ tiêu chí chấp nhận đủ hẹp là:

   - **Given** panel vẫn giữ đường nhập tay và ô nhập có “Khu thực hành”, **When** bấm dùng nhãn, **Then** output hiển thị nguyên nhãn và bộ đếm lời gọi vị trí không tăng. Test dùng chuỗi cố định và bộ đếm, không cần vị trí thật.
   - **Given** một lần thử được mô phỏng trong test và output đang có “Khu thực hành”, **When** mock gọi callback lỗi code `1`, **Then** thông báo nêu không được phép, output cũ giữ nguyên và không có lời gọi tự thử lại. Lỗi giả không được ghi thành khẳng định về một quyết định quyền thật của người học.
   - **Given** mock đang giữ callback của lượt chờ, **When** gọi `dispose()` rồi trả callback, **Then** DOM không đổi và listener của panel đã bị gỡ. Ghi snapshot văn bản và số listener trước/sau, không ghi tọa độ cá nhân.

   Các tiêu chí giữ mục tiêu chọn điểm xuất phát mà không thay đổi chính sách triển khai. Nếu sản phẩm ẩn hẳn lựa chọn vị trí, ca code `1` vẫn là kiểm thử logic bằng mock, không phải yêu cầu người học tạo một lời gọi thật trong môi trường bị cấm.

</details>

## Câu hỏi tự kiểm tra

Hãy dự đoán trước khi chạy:

1. Trong mock, `isSecureContext` là `true`, phương thức có mặt, truy vấn quyền trả `granted`, nhưng callback nhận lỗi code 2. Có nên hiển thị “đã lấy vị trí” không?
2. Cho một lượt lấy vị trí đang chờ. Người học nhập “Sân A”, sau đó callback thành công của lượt cũ chạy. Biến nào trong sản phẩm mẫu ngăn ghi đè?
3. `permissions.query()` bị từ chối, nhưng Geolocation có điểm vào. Có được gán trạng thái quyền thành `denied` chỉ từ lỗi truy vấn không?
4. Bảng nằm trong iframe của một sản phẩm có chủ ý cấm dùng vị trí. Đâu là cách giữ công việc chọn điểm xuất phát hoạt động mà không sửa chính sách?
5. Vì sao không dùng `navigator.userAgent` để quyết định hiện nút trong ví dụ? Điều gì vẫn phải xử lý dù điểm vào đã có?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Không. Quyền được quan sát và kết quả thao tác là hai dữ kiện. Chỉ callback thành công với dữ liệu hợp lệ mới cập nhật tọa độ.
2. `generation` tăng khi dùng nhãn nhập tay. Callback giữ `ownGeneration` cũ, nên `stillCurrent()` trả `false`.
3. Không. `catch` biểu thị không truy vấn được; mã giữ riêng trạng thái không rõ. Lỗi của truy vấn không phải một kết quả trạng thái quyền.
4. Giữ đường nhập tay và thông báo rõ. Nếu cần thay đổi chức năng, phải được bên quản trị sản phẩm quyết định, không dùng mã để đi vòng giới hạn.
5. Tên trình duyệt không trực tiếp trả lời đúng phương thức đang được cung cấp cho bối cảnh này. Sau feature detection vẫn cần xử lý dữ liệu, lỗi và callback đến muộn.

</details>

Bài thử mở rộng: thay `view` và `nav` giả bằng các bộ dữ kiện trong bảng ở mục 7; mỗi lần chỉ đổi một yếu tố. Viết phép khẳng định cho output trước và sau callback. Không cần cấp quyền thật để chứng minh quy tắc “lựa chọn nhập tay mới hơn phải thắng”.

## Checklist nghiệm thu

- [ ] Ghi `isSecureContext` ở chính tài liệu chạy mã và phân biệt mở trực tiếp với iframe.
- [ ] Kiểm tra đúng phương thức tại điểm dùng, không dùng tên trình duyệt làm điều kiện thay thế.
- [ ] Xác nhận mount panel không gọi `getCurrentPosition()` bằng bộ đếm mock.
- [ ] Phân biệt trạng thái `denied` quan sát được với không có hoặc lỗi truy vấn quyền.
- [ ] Chỉ cập nhật tọa độ sau callback thành công với số hữu hạn và phạm vi hợp lệ.
- [ ] Chạy nhánh lỗi code `1`, `2`, `3` và xác nhận lựa chọn nhập tay cũ vẫn còn.
- [ ] Thử nhập tay trong khi đang chờ, rồi callback muộn; lựa chọn mới không bị ghi đè.
- [ ] Thử chuỗi rỗng và chuỗi vượt 80 đơn vị mã UTF-16; output đã chọn không đổi.
- [ ] Gọi cleanup khi còn callback hoặc truy vấn quyền chưa trả về; không cập nhật giao diện sau đó.
- [ ] Giữ dữ liệu giả trong phiếu test và không ghi tọa độ thật, thông tin thiết bị hay mở rộng chính sách để “cho qua”.

## Ghi nhớ

Khả năng được cung cấp cho một bối cảnh, trạng thái quyền và kết quả công việc là ba dữ kiện cần kiểm tra riêng. Thiết kế tốt làm cho lỗi tùy chọn không chặn đường hoàn thành công việc, đồng thời không để callback cũ thay thế ý định mới của người học.

## Tài liệu tham khảo

- [W3C Secure Contexts](https://www.w3.org/TR/secure-contexts/) — tra cứu cách phân loại môi trường và quan hệ với tài liệu được nhúng.
- [WHATWG Web IDL: SecureContext](https://webidl.spec.whatwg.org/#SecureContext) — tra cứu ý nghĩa của việc chỉ cung cấp giao diện hoặc thành viên trong secure context.
- [W3C Permissions](https://www.w3.org/TR/permissions/) — tra cứu `query()`, `PermissionStatus` và các trạng thái quyền.
- [W3C Permissions Policy](https://www.w3.org/TR/permissions-policy/) — tra cứu giới hạn tính năng từ cấu hình triển khai và iframe.
- [WHATWG HTML: Tracking user activation](https://html.spec.whatwg.org/multipage/interaction.html#tracking-user-activation) — tra cứu các loại trạng thái kích hoạt và API phụ thuộc tương tác.
- [W3C Geolocation](https://www.w3.org/TR/geolocation/) — tra cứu callback, mã lỗi và ý nghĩa các tùy chọn lấy vị trí của ví dụ.
