# Tôn trọng prefers-reduced-motion và lựa chọn của người dùng

> **Trọng tâm bài học:** Xây dựng một chính sách giảm chuyển động có hiệu lực cả khi trang vừa mở lẫn khi người dùng đổi lựa chọn giữa tác vụ. **Nguyên tắc cốt lõi:** cập nhật dữ liệu và phản hồi tĩnh trước, rồi mới thêm hiệu ứng tùy chọn; hủy hiệu ứng không được hoàn tác kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt `reduce` với `no-preference` mà không suy diễn thành tình trạng sức khỏe hoặc lời đồng ý với mọi hiệu ứng.
- Thiết kế giao diện tĩnh vẫn đầy đủ nội dung và phản hồi.
- Phối hợp media query CSS với `matchMedia()` cho hiệu ứng do JavaScript tạo.
- Xử lý thay đổi ưu tiên ngay khi trang vẫn đang mở, không phát lại hiệu ứng cũ.
- Hủy đúng animation thuộc thành phần của mình mà không hủy kết quả nghiệp vụ.
- Viết ma trận kiểm thử tách biệt logic mô phỏng, trình duyệt thật và công nghệ hỗ trợ.

Một thẻ kết quả trượt vào từ mép màn hình có thể giúp một người nhận ra thay đổi, nhưng lại khiến người khác khó theo dõi trang. Nếu bỏ hiệu ứng mà đồng thời làm mất kết quả, lỗi không nằm ở lựa chọn giảm chuyển động: chức năng đã bị buộc nhầm vào phần trình diễn.

Bài này xây dựng một chính sách chuyển động cho ứng dụng JavaScript trong trình duyệt: bắt đầu bằng giao diện tĩnh, đọc ưu tiên mà trình duyệt cung cấp, cho phép người dùng giảm thêm trong trang và dừng hiệu ứng đang chạy khi chính sách thay đổi. Ví dụ dùng dữ liệu học tập giả, chạy ngoại tuyến, không gửi dữ liệu hay lưu lựa chọn.

## 1. Bối cảnh và kiến thức cần có

Bạn cần biết sự kiện DOM, thuộc tính `dataset`, hàm thuần, Promise và CSS cơ bản. Web Animations API được giải thích trong phạm vi tạo một hiệu ứng ngắn rồi hủy nó; không cần thư viện.

## 2. Giảm chuyển động là một đầu vào thiết kế, không phải chế độ thiếu chức năng

Hãy tách ba lớp:

| Lớp | Ví dụ | Khi giảm chuyển động |
| --- | --- | --- |
| Dữ liệu | Số bài đã hoàn thành tăng từ 2 lên 3 | Vẫn cập nhật |
| Phản hồi có nghĩa | Dòng chữ “Đã ghi nhận 3/6 mục” | Vẫn có và vẫn dễ nhận biết |
| Trình diễn bổ sung | Thẻ dịch ngang nhẹ rồi trở lại | Có thể bỏ hoàn toàn |

Với một thao tác lưu, không đợi animation kết thúc mới ghi dữ liệu, bật nút tiếp theo hoặc công bố thành công. Nếu hiệu ứng bị hủy giữa chừng, người dùng vẫn phải biết thao tác đã được ghi nhận hay chưa.

Một kiểm tra thiết kế rất thực dụng là hỏi: “Nếu phần tử này xuất hiện ngay tại vị trí cuối cùng, người dùng có hoàn thành được việc không?” Nếu có, chuyển động đó thường là ứng viên để bỏ hoặc thay bằng phản hồi tĩnh. Nếu không, cần xem lại cách truyền đạt thông tin, không vội gắn nhãn “thiết yếu” để giữ hiệu ứng.

Trong công cụ học tập, trạng thái “đang xử lý” có thể được diễn đạt bằng chữ; không nhất thiết cần một vòng quay. Việc giảm chuyển động cũng không phải lý do để bỏ nhãn, ẩn phần lỗi, xóa chỉ báo tiêu điểm hay ngăn cuộn trang theo yêu cầu của người dùng.

## 3. Đọc đúng prefers-reduced-motion

Media feature này phản ánh yêu cầu giảm chuyển động không thiết yếu mà trình duyệt nhận được từ cấu hình người dùng. Nó có hai giá trị:

- `reduce`: có yêu cầu giảm chuyển động.
- `no-preference`: không có yêu cầu giảm được biểu đạt qua feature này; không có nghĩa người dùng muốn mọi hiệu ứng.

Đây là tín hiệu về cách trình bày, không phải phép phát hiện người có hay không có một tình trạng sức khỏe. Ý nghĩa các giá trị được mô tả trong [Media Queries Level 5, mục prefers-reduced-motion](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion).

Nên viết rõ giá trị thay vì chỉ dùng `(prefers-reduced-motion)`. Cách viết rõ giảm nhầm lẫn khi đọc điều kiện JavaScript tương ứng.

### CSS tĩnh trước, hiệu ứng sau

Ví dụ độc lập sau giả định trang có liên kết mang class `lesson-link`:

```css
.lesson-link {
  display: inline-block;
  transform: none;
  text-decoration: underline;
}

.lesson-link:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 4px;
}

@media (prefers-reduced-motion: no-preference) {
  .lesson-link {
    transition: transform 180ms ease-out;
  }

  .lesson-link:hover {
    transform: translateX(0.2rem);
  }
}
```

Liên kết vẫn là liên kết ở mọi nhánh. Media query chỉ bổ sung dịch chuyển; không quyết định nội dung hoặc quyền truy cập chức năng. Trình duyệt không hiểu điều kiện không nhận phần hiệu ứng bổ sung.

Đây là một biến thể của hướng tĩnh-trước được WAI trình bày trong [kỹ thuật C39](https://www.w3.org/WAI/WCAG22/Techniques/css/C39). Nếu trang còn có lựa chọn giảm riêng, selector hiệu ứng cần kiểm tra cả lựa chọn đó, không chỉ media query.

Không nên đặt một quy tắc toàn cục giảm mọi thời lượng xuống gần 0 rồi kết luận đã hoàn tất. Một thành phần có thể còn phụ thuộc sai vào `transitionend`; một GIF, video hoặc canvas lại không nằm trong quy tắc transition đó. Sửa chính sách và vòng đời từng loại hiệu ứng đáng tin hơn một bản vá không phân biệt phạm vi.

## 4. Chính sách của ứng dụng phải rõ ràng

Ví dụ chính trong bài có đúng hai lựa chọn:

1. **Theo hệ thống**: chỉ cho phép hiệu ứng khi truy vấn `no-preference` khớp.
2. **Luôn giảm trong trang này**: bỏ hiệu ứng, kể cả khi hệ thống chưa yêu cầu giảm.

Chính sách này không cho ứng dụng tự bật lại chuyển động khi hệ thống đang yêu cầu giảm. Người dùng vẫn có cách chọn giao diện tĩnh ngay trong trang nếu họ không thể hoặc không muốn đổi cấu hình hệ thống.

| Lựa chọn trong trang | Truy vấn no-preference | Chế độ của ví dụ |
| --- | --- | --- |
| Theo hệ thống | Khớp | Cho phép hiệu ứng tùy chọn |
| Theo hệ thống | Không khớp hoặc không đọc được | Giảm |
| Luôn giảm trong trang này | Khớp | Giảm |
| Luôn giảm trong trang này | Không khớp hoặc không đọc được | Giảm |

Dùng “không khớp hoặc không đọc được” là quyết định bảo thủ của ví dụ, không phải khẳng định hai trường hợp có cùng nguyên nhân. Nếu truy vấn không được hỗ trợ, ta không suy ra hệ thống đang bật `reduce`; chỉ chọn không thêm hiệu ứng khi thiếu căn cứ.

Hàm quyết định có thể viết riêng:

```javascript
function resolveMotion(choice, systemAllowsMotion) {
  return choice === "system" && systemAllowsMotion === true
    ? "full"
    : "reduce";
}
```

`full` ở đây chỉ là tên nội bộ, nghĩa là “được phép dùng hiệu ứng bổ sung của ví dụ”. Nó không phải yêu cầu phải tạo animation, càng không cho phép tự động phát mọi nội dung.

Một sản phẩm khác có thể có lựa chọn bật hiệu ứng riêng. Nếu thiết kế như vậy, phải giải thích rõ việc ghi đè, cách quay lại theo hệ thống và phạm vi lựa chọn; không dùng một nhãn mơ hồ như “chế độ đẹp”. Bài này cố ý chọn chính sách đơn giản hơn, không ghi đè yêu cầu giảm của hệ thống.

### Sơ đồ quyết định và quyền sở hữu

```mermaid
flowchart TD
  A["Bấm ghi nhận"] --> B{"Còn mục để ghi nhận?"}
  B -->|"Không"| C["Báo đã đủ, không tăng hoặc tạo hiệu ứng mới"]
  B -->|"Có"| D["Tăng bộ đếm và cập nhật chữ trước"]
  D --> E["Hủy animation cũ do thành phần sở hữu"]
  E --> F{"Chính sách cho phép, trang hiện và có API?"}
  F -->|"Không"| G["Giữ kết quả tĩnh đầy đủ"]
  F -->|"Có"| H["Tạo và lưu handle animation mới"]
  H --> I["Promise kết thúc hoặc bị hủy"]
  I --> J{"Handle còn là animation này?"}
  J -->|"Có"| K["Dọn tham chiếu của chính lượt"]
  J -->|"Không"| L["Giữ nguyên quyền sở hữu của lượt mới"]
  M["Đổi lựa chọn hoặc ưu tiên hệ thống"] --> N["Hủy hiệu ứng và tính lại chính sách"]
  N --> O["Chờ tương tác mới, không phát bù"]
```

Nhánh đổi chính sách không đi qua bước tăng bộ đếm. Ngược lại, nhánh ghi nhận không cần animation thành công mới tạo kết quả; hai đường chỉ phối hợp ở phần trình diễn.

## 5. JavaScript cần vừa đọc ban đầu, vừa theo dõi thay đổi

Một CSS media query không tự quản lý mọi animation do mã JavaScript đã tạo. Với animation JavaScript, cần kiểm tra chính sách trước khi khởi tạo và xử lý animation đang tồn tại khi đầu vào đổi.

```javascript
const query = window.matchMedia(
  "(prefers-reduced-motion: no-preference)"
);

function reportMotionPolicy() {
  const mayUseOptionalMotion = query.matches;
  console.log({ mayUseOptionalMotion });
}

reportMotionPolicy();
query.addEventListener("change", reportMotionPolicy);
```

Đoạn này chỉ minh họa cách đọc tín hiệu; nó chưa dừng một hiệu ứng nào. `matches` là boolean của truy vấn cụ thể, không phải boolean “người dùng giảm chuyển động” bất kể bạn hỏi câu gì. Nếu hỏi `no-preference`, nhánh `true` mang nghĩa khác với khi hỏi `reduce`.

Theo [CSSOM View, giao diện MediaQueryList](https://www.w3.org/TR/cssom-view/#the-mediaquerylist-interface), sự kiện `change` phản ánh thay đổi trạng thái khớp truy vấn. WAI cũng minh họa việc dùng truy vấn trong JavaScript ở [kỹ thuật SCR40](https://www.w3.org/WAI/WCAG22/Techniques/client-side-script/SCR40).

Trong một thành phần có tháo lắp, giữ cùng tham chiếu handler để gỡ listener lúc hủy thành phần. Không tạo một listener mới sau mỗi lần render. Khi chuyển từ giảm sang cho phép, chỉ cập nhật chính sách: không tự phát lại animation cũ.

## 6. Thiết kế vòng đời: dữ liệu trước, hiệu ứng sau

Luồng cập nhật nên là:

1. Kiểm tra thao tác có làm thay đổi dữ liệu không.
2. Ghi trạng thái mới.
3. Render nội dung và phản hồi bằng chữ.
4. Hủy hiệu ứng bổ sung cũ do thành phần sở hữu.
5. Nếu được phép và API tồn tại, tạo hiệu ứng mới.
6. Khi chính sách đổi, hủy hiệu ứng đang chạy nhưng giữ trạng thái đã ghi.

Cần phân biệt các hành động:

| Hành động | Ý nghĩa trong ví dụ |
| --- | --- |
| Ghi nhận một mục | Tăng bộ đếm trong bộ nhớ, tối đa 6 |
| Dừng hiệu ứng | Chỉ hủy chuyển động hiện tại |
| Luôn giảm | Hủy hiệu ứng hiện tại và ngăn những lượt sau |
| Làm lại | Hủy hiệu ứng và đưa bộ đếm về 0 |
| Đổi ưu tiên hệ thống | Tính lại chính sách, không phát lại kết quả |

Không dùng `animation.finished.then(saveResult)` để quyết định lúc ghi nhận. Animation có thể bị hủy hợp lệ khi người dùng đổi lựa chọn; chức năng không được biến mất vì thế.

Với Web Animations API, `cancel()` bỏ hiệu ứng của animation đó. Promise `finished` đang được quan sát có thể bị từ chối khi hủy; cần có nhánh xử lý, không coi mọi lần hủy là lỗi nghiệp vụ. Tham khảo mô hình hủy trong [đặc tả Web Animations](https://www.w3.org/TR/web-animations-1/#cancel-an-animation).

Bài dùng `fill: "none"` và CSS nền đã ở trạng thái cuối cùng. Khi hủy, thẻ trở về cách trình bày nền; không phải gọi một callback “hoàn thành” để làm nội dung xuất hiện.

## 7. Ví dụ hoàn chỉnh: ghi nhận tiến độ mà không phụ thuộc chuyển động

### Bối cảnh và giới hạn

Một bảng thử nghiệm có sáu mục học giả. Mỗi lần bấm “Ghi nhận một mục”, bộ đếm tăng ngay. Nếu chính sách cho phép, thẻ tiến độ dịch ngang 6 px rồi về vị trí cũ trong 450 ms, chỉ một lượt. Không có tự động phát khi mở trang, không nhấp nháy, không lặp vô hạn và không có yêu cầu mạng.

Lựa chọn giảm chỉ có hiệu lực trong lần mở trang hiện tại. Nút dừng chỉ tác động lên hiệu ứng hiện tại; muốn các lần ghi nhận sau không chuyển động, chọn “Luôn giảm trong trang này”. Đây là công cụ minh họa, không phải tiến độ thật của người học.

**Đầu ra cần đối chiếu:** sau ba lần ghi nhận, chữ phải là 3/6; bấm dừng giữ 3/6; chọn giảm rồi ghi nhận tiếp cho 4/6 mà không cần hiệu ứng. Làm lại đưa về 0/6; các kết quả này phải giữ nguyên ngay cả khi API animation không có. Đây là tiêu chí kiểm thử, không phải kết quả thử trình duyệt đã được xác nhận.

Chép toàn bộ khối sau vào một tệp HTML rồi mở bằng trình duyệt. Các nút tương tác ban đầu bị vô hiệu hóa; script chỉ bật chúng sau khi thiết lập xong. Nếu script không chạy, phần thông tin tĩnh vẫn đọc được và trang không giả vờ đã ghi nhận một thao tác.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tiến độ thử nghiệm và lựa chọn chuyển động</title>
  <style>
    :root {
      font-family: system-ui, sans-serif;
      line-height: 1.6;
      color: #172338;
      background: #f4f6fa;
      scroll-behavior: auto;
    }

    body {
      margin: 0;
      padding: 1.25rem;
    }

    main {
      max-width: 44rem;
      margin-inline: auto;
    }

    .card, .settings {
      padding: 1rem;
      margin-block: 1rem;
      background: white;
      border: 1px solid #59677d;
      border-radius: 0.5rem;
    }

    .card {
      transform: none;
    }

    button, select {
      font: inherit;
      padding: 0.5rem 0.75rem;
      max-width: 100%;
    }

    button {
      margin-block: 0.35rem;
    }

    :focus-visible {
      outline: 3px solid #164fc7;
      outline-offset: 4px;
    }

    .notice {
      min-height: 3em;
    }
  </style>
</head>
<body>
  <main id="motion-app" data-motion="reduce">
    <h1>Ghi nhận tiến độ thử nghiệm</h1>
    <p>
      Sáu mục giả, chỉ lưu trong bộ nhớ của trang.
      Hiệu ứng không quyết định việc ghi nhận.
    </p>

    <section class="settings" aria-labelledby="settings-title">
      <h2 id="settings-title">Lựa chọn chuyển động</h2>
      <label for="motion-choice">Áp dụng cho trang này</label>
      <select id="motion-choice" aria-describedby="choice-help" disabled>
        <option value="system">Theo hệ thống</option>
        <option value="reduce">Luôn giảm trong trang này</option>
      </select>
      <p id="choice-help">
        Lựa chọn không được lưu sau khi tải lại.
        Trang không buộc bật hiệu ứng khi hệ thống yêu cầu giảm.
      </p>
      <p id="policy-description">Chế độ ban đầu: giao diện tĩnh.</p>
    </section>

    <section id="progress-card" class="card" aria-labelledby="progress-title">
      <h2 id="progress-title">Bộ đếm minh họa</h2>
      <p>Đã ghi nhận <strong id="completed-count">0</strong>/6 mục.</p>
      <p>Nội dung này vẫn đầy đủ khi không có animation.</p>
    </section>

    <div>
      <button id="record-one" type="button" disabled>Ghi nhận một mục</button>
      <button id="stop-effect" type="button" disabled>Dừng hiệu ứng hiện tại</button>
      <button id="reset-count" type="button" disabled>Làm lại bộ đếm</button>
    </div>

    <p id="operation-status" class="notice" role="status"></p>
    <noscript>
      JavaScript đang tắt. Bạn có thể đọc ví dụ tĩnh, nhưng chưa dùng được bộ đếm.
    </noscript>
  </main>

  <script>
    (() => {
      const app = document.querySelector("#motion-app");
      const choiceSelect = document.querySelector("#motion-choice");
      const policyDescription = document.querySelector("#policy-description");
      const card = document.querySelector("#progress-card");
      const completedCount = document.querySelector("#completed-count");
      const recordButton = document.querySelector("#record-one");
      const stopButton = document.querySelector("#stop-effect");
      const resetButton = document.querySelector("#reset-count");
      const operationStatus = document.querySelector("#operation-status");

      let choice = "system";
      let completed = 0;
      let ownedAnimation = null;
      let media = null;

      function resolveMotion(selectedChoice, systemAllowsMotion) {
        return selectedChoice === "system" && systemAllowsMotion === true
          ? "full"
          : "reduce";
      }

      function currentMode() {
        return resolveMotion(choice, media !== null && media.matches === true);
      }

      function stopOwnedAnimation() {
        const previous = ownedAnimation;
        ownedAnimation = null;
        if (previous !== null) {
          previous.cancel();
          return true;
        }
        return false;
      }

      function updatePolicy() {
        stopOwnedAnimation();
        const mode = currentMode();
        app.dataset.motion = mode;

        if (choice === "reduce") {
          policyDescription.textContent =
            "Đang giảm chuyển động theo lựa chọn trong trang.";
        } else if (mode === "full") {
          policyDescription.textContent =
            "Theo hệ thống: có thể dùng hiệu ứng ngắn khi bạn ghi nhận một mục.";
        } else {
          policyDescription.textContent =
            "Theo hệ thống: dùng giao diện tĩnh vì truy vấn cho phép chuyển động không khớp hoặc không đọc được.";
        }
      }

      function playOptionalEffect() {
        stopOwnedAnimation();

        if (
          currentMode() !== "full" ||
          document.hidden ||
          typeof card.animate !== "function"
        ) {
          return;
        }

        try {
          const animation = card.animate(
            [
              { transform: "translateX(6px)" },
              { transform: "translateX(0)" }
            ],
            {
              duration: 450,
              easing: "ease-out",
              iterations: 1,
              fill: "none"
            }
          );

          ownedAnimation = animation;

          animation.finished.then(
            () => {
              if (ownedAnimation === animation) {
                ownedAnimation = null;
              }
            },
            () => {
              if (ownedAnimation === animation) {
                ownedAnimation = null;
              }
            }
          );
        } catch {
          ownedAnimation = null;
        }
      }

      function recordOne() {
        if (completed === 6) {
          operationStatus.textContent = "Đã đủ 6/6 mục, không tăng thêm.";
          return;
        }

        completed += 1;
        completedCount.textContent = String(completed);
        operationStatus.textContent =
          "Đã ghi nhận " + completed + "/6 mục thử nghiệm.";

        playOptionalEffect();
      }

      function handleChoiceChange() {
        choice = choiceSelect.value === "system" ? "system" : "reduce";
        updatePolicy();
        operationStatus.textContent = "Đã áp dụng lựa chọn chuyển động.";
      }

      function handleMediaChange() {
        updatePolicy();
      }

      function handleVisibilityChange() {
        if (document.hidden) {
          stopOwnedAnimation();
        }
      }

      try {
        if (typeof window.matchMedia === "function") {
          media = window.matchMedia(
            "(prefers-reduced-motion: no-preference)"
          );
        }
      } catch {
        media = null;
      }

      if (media !== null) {
        if (typeof media.addEventListener === "function") {
          media.addEventListener("change", handleMediaChange);
        } else if (typeof media.addListener === "function") {
          media.addListener(handleMediaChange);
        } else {
          media = null;
        }
      }

      choiceSelect.value = choice;
      updatePolicy();

      recordButton.addEventListener("click", recordOne);
      choiceSelect.addEventListener("change", handleChoiceChange);

      stopButton.addEventListener("click", () => {
        const stopped = stopOwnedAnimation();
        operationStatus.textContent = stopped
          ? "Đã dừng hiệu ứng. Số mục đã ghi nhận được giữ nguyên."
          : "Không có hiệu ứng nào đang chạy. Bộ đếm không đổi.";
      });

      resetButton.addEventListener("click", () => {
        stopOwnedAnimation();
        completed = 0;
        completedCount.textContent = "0";
        operationStatus.textContent = "Đã làm lại bộ đếm về 0/6.";
      });

      document.addEventListener("visibilitychange", handleVisibilityChange);
      window.addEventListener("pagehide", stopOwnedAnimation);

      choiceSelect.disabled = false;
      recordButton.disabled = false;
      stopButton.disabled = false;
      resetButton.disabled = false;
    })();
  </script>
</body>
</html>
```

### Vì sao thiết kế như vậy?

**Một quyết định cho mọi lần khởi tạo.** `currentMode()` tính lại từ lựa chọn hiện tại và media query hiện tại. Handler bấm nút không giữ một boolean cũ từ lúc trang mới tải.

**Kết quả không chờ animation.** Bộ đếm và dòng trạng thái đổi trước `playOptionalEffect()`. Nếu API không có, tạo hiệu ứng thất bại hoặc người dùng dừng nó, số đã ghi nhận không bị trả về giá trị cũ.

**Quyền sở hữu nhỏ.** `ownedAnimation` chỉ giữ animation do ví dụ tạo trên thẻ tiến độ. Mã không duyệt toàn bộ tài liệu để hủy animation của thành phần khác. Nếu sau này thẻ có nhiều hiệu ứng, cần quản lý tập các animation do chính thẻ tạo, không đoán quyền sở hữu từ vị trí DOM.

**Hủy không phải hoàn tác.** Khi chọn giảm hoặc hệ thống đổi chính sách, `updatePolicy()` hủy hiệu ứng. Nó không thay `completed`. Dòng mô tả chính sách không dùng cùng node với phản hồi thao tác, tránh xóa một kết quả chỉ vì đầu vào trình bày đổi.

**Callback cũ không được xóa quyền sở hữu mới.** Khi animation A bị hủy rồi B được tạo ngay, nhánh từ chối Promise của A có thể chạy sau đó. So sánh `ownedAnimation === animation` ngăn callback của A đặt tham chiếu của B về `null`.

**Không chiếm tiêu điểm.** Mã không gọi `focus()`, không thay thế nút đang thao tác và không vô hiệu hóa nút dừng sau mỗi animation. Khi dừng một hiệu ứng không còn tồn tại, nút báo bằng chữ thay vì biến mất dưới tiêu điểm.

**Rời trang không tạo màn biểu diễn khi quay lại.** Trang ẩn hoặc nhận `pagehide` thì hủy hiệu ứng. Khi trang hiện lại, ví dụ không gọi hàm phát. Đây là lựa chọn của ứng dụng để một hiệu ứng cũ không tiếp tục ngoài ngữ cảnh ban đầu.

### Các trường hợp biên phải giữ đúng

- **Không có `matchMedia()`:** chọn giao diện tĩnh, bộ đếm vẫn hoạt động.
- **Không nghe được thay đổi media query:** ví dụ cũng dùng tĩnh, không nhận rủi ro giữ một quyết định bật hiệu ứng đã cũ.
- **Không có `Element.animate()`:** bộ đếm và thông báo vẫn cập nhật.
- **Bấm liên tiếp:** mỗi lượt có thay đổi dữ liệu sẽ thay hiệu ứng cũ bằng hiệu ứng mới; không cộng chồng nhiều animation trên thẻ.
- **Đang chạy rồi chọn giảm:** hiệu ứng hiện tại bị hủy; lượt tiếp theo cũng không tạo hiệu ứng.
- **Đổi từ giảm sang cho phép:** chỉ thay chính sách; không tự tạo animation.
- **Đã đủ sáu mục:** không tăng và không tạo hiệu ứng mới. Một hiệu ứng của lượt trước, nếu còn, không phải là hiệu ứng mới do lần bấm thứ bảy.
- **Tải lại:** bộ đếm và lựa chọn đều trở về mặc định; đây là giới hạn được thông báo, không phải cơ chế lưu tiến độ.

## 8. Khi đưa chính sách vào CSS, cuộn trang và thư viện

### CSS và JavaScript phải hiểu cùng một lựa chọn

`data-motion` trong ví dụ là dấu hiệu trình bày do ứng dụng đặt. Nó không phải thuộc tính trình duyệt tự hiểu để chặn Web Animations API. Nếu thêm một transition CSS, hãy buộc nó theo cả chính sách trong trang và media query:

```css
.motion-hint {
  transform: none;
}

@media (prefers-reduced-motion: no-preference) {
  [data-motion="full"] .motion-hint {
    transition: transform 160ms ease-out;
  }

  [data-motion="full"] .motion-hint:hover {
    transform: translateY(-2px);
  }
}
```

Đây là phần mở rộng độc lập, chưa được gắn vào HTML chính. Lớp `motion-hint` nên đặt trên nội dung trang trí hoặc một điều khiển vẫn dùng được ở trạng thái tĩnh. Không dùng hiệu ứng hover để thay thế phản hồi bàn phím, và không bỏ viền tiêu điểm.

Nếu thành phần chuyển từ `full` sang `reduce`, selector cho phép không còn áp dụng. Tuy nhiên phải kiểm tra thực tế cascade và computed style của chính trang; một `!important` ở nơi khác có thể thay đổi kết quả. Đừng chỉ nhìn giá trị `data-motion`.

### Cuộn mượt là một nguồn chuyển động khác

Một trang đặt `scroll-behavior: smooth` hoặc gọi `scrollIntoView({ behavior: "smooth" })` vẫn có thể tạo chuyển động dù đã tắt hiệu ứng của thẻ. Kiểm kê chúng riêng.

Nếu cần di chuyển đến một đích, chọn hành vi dựa trên cùng chính sách. Để chắc nhánh tĩnh không tiếp tục dùng smooth qua giá trị `auto`, phải bảo đảm vùng cuộn liên quan có `scroll-behavior: auto` ở nhánh giảm, hoặc dùng một cơ chế tức thời được hỗ trợ trong môi trường mục tiêu. Cũng cần kiểm tra tiêu điểm và vị trí đọc: giảm chuyển động không có nghĩa cấm điều hướng đến nội dung người dùng vừa yêu cầu.

Bài không gọi API cuộn trong demo, nên việc thẻ hoạt động đúng chưa chứng minh chính sách cuộn của một ứng dụng lớn đã đúng.

### Thư viện cần nhận thay đổi lúc đang chạy

Nếu dùng thư viện animation, tìm ba điểm tích hợp riêng:

1. Cấu hình khi khởi tạo.
2. Cách đổi cấu hình hoặc bỏ hiệu ứng cho lần gọi tiếp theo.
3. Cách dừng hiệu ứng đã tồn tại mà vẫn hiển thị trạng thái cuối có nghĩa.

Một cờ `reducedMotion: true` chỉ hữu ích nếu thư viện thực sự áp dụng nó vào loại hiệu ứng đang dùng. Không khẳng định cờ đó tự quản video, ảnh động, canvas hoặc mã bên ngoài thư viện.

Với vòng lặp `requestAnimationFrame`, cần quản lý ID của frame và một cờ cho phép chạy; đổi chính sách phải dừng đặt lịch tiếp. Với một video trang trí, cần một lựa chọn tĩnh thay thế và quyền điều khiển phù hợp. Những cơ chế này không được thực hiện trong demo, nên phải có thử nghiệm riêng khi bổ sung.

## 9. Lựa chọn lưu lâu hơn và quyền riêng tư

Không cần lưu mọi thứ để có một thiết kế tốt. Ví dụ chỉ dùng trạng thái trong bộ nhớ và nói rõ giới hạn đó.

Nếu sản phẩm cần nhớ lựa chọn qua các lần mở:

- Chỉ lưu giá trị được cho phép, chẳng hạn `system` hoặc `reduce`, không lưu một object tùy ý.
- Đọc trước khi bật hiệu ứng đầu tiên, tránh chớp một phiên bản có chuyển động rồi mới giảm.
- Bọc thao tác lưu trữ bằng `try/catch`; storage bị chặn không được làm hỏng tác vụ chính.
- Có cách trở lại “Theo hệ thống”, thay vì biến một lựa chọn cũ thành yêu cầu vĩnh viễn.
- Phân biệt lựa chọn người dùng đã chọn với giá trị media query đang quan sát. Không ghi đè lựa chọn “Theo hệ thống” bằng một bản sao của trạng thái hệ thống hôm nay.
- Không suy luận bệnh lý, đưa tín hiệu này vào hồ sơ sức khỏe hoặc tự gửi nó đến dịch vụ phân tích.

Một người chọn giảm trong trang có thể chỉ đang đọc trên màn hình nhỏ hoặc muốn bớt xao nhãng. Ứng dụng chỉ cần thực hiện lựa chọn, không cần hỏi lý do để cho phép họ dùng giao diện tĩnh.

## 10. Đặt đúng phạm vi WCAG

Có hai câu hỏi thường bị gộp:

- Chuyển động không thiết yếu do tương tác có thể bị vô hiệu hóa không? Đây là chủ đề của [WCAG 2.2, 2.3.3 Animation from Interactions, mức AAA](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions).
- Nội dung chuyển động tự khởi chạy có cần cơ chế tạm dừng, dừng hoặc ẩn không? [2.2.2 Pause, Stop, Hide, mức A](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide) có các điều kiện riêng. Nhánh moving/blinking/scrolling xét việc tự chạy, kéo dài hơn năm giây và xuất hiện song song với nội dung khác, trừ trường hợp thiết yếu; nhánh tự cập nhật thông tin có điều kiện riêng, không được áp cùng một ngưỡng năm giây.

Không lấy việc đạt một bài kiểm thử media query làm chứng nhận đáp ứng toàn bộ WCAG. Không lấy thời lượng ngắn làm lý do bỏ qua mọi ảnh hưởng khác. Giảm chuyển động cũng không thay thế việc kiểm tra nội dung chớp nháy; bài không tạo và không yêu cầu thử nhấp nháy.

Nút “Dừng hiệu ứng hiện tại” trong demo minh họa vòng đời và quyền kiểm soát. Không suy ra rằng thêm nút ấy là đủ cho mọi carousel, video hoặc luồng tự cập nhật.

## 11. Kiểm thử theo các lớp bằng chứng

### Lớp 1: hàm chính sách

Với hàm `resolveMotion`, kiểm tra đủ bốn tổ hợp của hai lựa chọn và hai giá trị boolean. Kiểm tra thêm giá trị lựa chọn không hợp lệ phải dẫn đến nhánh giảm của hàm, không tự bật hiệu ứng.

Hàm thuần đúng chưa chứng minh media query của trình duyệt cung cấp đúng tín hiệu, CSS có hiệu lực hoặc animation đã dừng trên màn hình.

### Lớp 2: bộ điều khiển với mock có kiểm soát

Có thể thay `matchMedia()` bằng đối tượng giả có `matches` và callback `change`, đồng thời thay `card.animate()` bằng animation giả có `cancel()` và Promise. Khi đó kiểm tra:

- Không gọi `animate()` lúc khởi tạo.
- Cập nhật bộ đếm trước lời gọi animation.
- Không gọi animation ở chế độ giảm.
- Đổi media sang không cho phép sẽ gọi `cancel()` của đúng animation.
- Callback hoàn tất hoặc bị hủy của animation cũ không làm mất tham chiếu animation mới.
- Bấm dừng không giảm số mục.
- API tạo animation ném lỗi thì dữ liệu đã cập nhật vẫn còn.
- Khi tab ẩn thì hủy; khi hiện lại thì không tự phát.
- Không có API hoặc listener media thì vẫn thao tác được bằng giao diện tĩnh.

Mock kiểm tra các quyết định mà mã đã viết, không mô phỏng đầy đủ bố cục, focus, CSS cascade, animation timeline hay accessibility tree.

### Lớp 3: trình duyệt thật, bàn phím và công nghệ hỗ trợ

Đây là kế hoạch cần thực hiện trên tổ hợp môi trường mục tiêu, không phải danh sách kết quả đã chạy:

| Ca thử | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| Mở trang khi đã yêu cầu giảm | Mở mới, chưa bấm nút | Không có hiệu ứng đầu trang |
| Không yêu cầu giảm | Ghi nhận một mục | Số tăng; nếu API hỗ trợ thì hiệu ứng ngắn được phép |
| Giảm trong trang | Chọn giảm rồi ghi nhận | Số tăng như cũ, không dịch chuyển |
| Đổi cấu hình khi trang vẫn mở | Bật giảm trong hệ thống hoặc công cụ giả lập media | Mô tả đổi, hiệu ứng đang chạy bị hủy |
| Cho phép trở lại | Bỏ giảm rồi chờ | Không có animation tự phát lại |
| Bấm liên tiếp | Ghi nhận nhiều mục | Không vượt 6 và không chồng hiệu ứng do thành phần |
| Dừng | Dừng trong lúc hiệu ứng còn chạy | Dừng phần trình diễn, số không đổi |
| Bàn phím | Tab đến select và các nút, dùng phím gốc | Thứ tự hợp lý, viền thấy được, không chiếm tiêu điểm |
| Công nghệ hỗ trợ | Đọc nhãn và nghe phản hồi thao tác | Hiểu lựa chọn, bộ đếm và thông báo mà không cần thấy chuyển động |
| Đổi tab rồi quay lại | Rời tab giữa hiệu ứng | Không phát lại hiệu ứng cũ khi quay lại |
| Tải lại | Đổi lựa chọn, ghi nhận rồi tải lại | Đúng giới hạn: lựa chọn và số trở về mặc định |

Giả lập media query trong công cụ phát triển kiểm tra một nhánh trình bày của trình duyệt, không thay thế mọi cấu hình hệ điều hành thật. Với cảm nhận chuyển động, ưu tiên thiết kế tĩnh, kiểm tra chính sách và phản hồi từ người dùng; không yêu cầu ai tự chịu một hiệu ứng gây khó chịu để “chứng minh” lỗi.

Bài chỉ đưa mã minh họa và kế hoạch kiểm thử. Khi báo cáo thực nghiệm, ghi rõ cái gì đã chạy, trong trình duyệt nào, với thiết bị/công nghệ hỗ trợ nào; không chuyển kết quả mock thành tuyên bố đã kiểm thử người dùng.

## Lỗi thường gặp và cách sửa

| Cách làm có vấn đề | Hậu quả | Cách sửa trong phạm vi bài |
| --- | --- | --- |
| Đọc `matches` một lần rồi giữ mãi | Không phản ứng khi ưu tiên đổi | Có listener `change` và tính lại chính sách |
| Hỏi `no-preference` nhưng coi `true` là cần giảm | Đảo nhánh bật/tắt | Đặt tên biến theo đúng câu hỏi |
| CSS đã giảm nhưng JavaScript vẫn gọi `animate()` | Hiệu ứng vẫn xuất hiện | Kiểm tra cùng chính sách trước lời gọi và hủy hiệu ứng cũ |
| Đổi cờ nhưng để animation cũ tiếp tục | Yêu cầu giảm chưa có hiệu lực tức thời | Quản lý và hủy animation thuộc quyền sở hữu |
| Lưu dữ liệu trong callback hoàn tất | Dừng hiệu ứng làm mất tác vụ | Commit dữ liệu trước, trình diễn sau |
| Duyệt mọi animation trong document để hủy | Can thiệp thành phần không thuộc mình | Chỉ hủy những handle đã tạo và quản lý |
| Tắt cả phản hồi và viền focus | Người dùng không biết kết quả hoặc vị trí | Giữ chữ, trạng thái và chỉ báo tĩnh rõ ràng |
| Cho phép lại là phát bù hiệu ứng | Gây chuyển động không được yêu cầu | Chỉ cho phép các tương tác mới |
| Nhãn “Tắt” không nói tắt thứ gì | Không rõ ảnh hưởng dữ liệu hay hiệu ứng | Ghi rõ “Dừng hiệu ứng hiện tại” và “Luôn giảm” |
| Hủy animation A rồi callback A xóa handle B | Không dừng được hiệu ứng mới | So sánh đúng đối tượng trước khi dọn tham chiếu |
| Dùng `auto` nhưng CSS vẫn smooth | Nhánh gọi là tĩnh vẫn cuộn mượt | Kiểm tra chính sách của vùng cuộn và computed style |
| Báo “đã hỗ trợ a11y” chỉ vì mock pass | Phạm vi bằng chứng bị thổi phồng | Tách rõ logic, trình duyệt và công nghệ hỗ trợ |

## Bài thực hành

Mỗi bài là một nhiệm vụ độc lập dùng dữ liệu giả. Khi sửa demo, làm trên bản sao ngoại tuyến; các quan sát trình duyệt và công nghệ hỗ trợ phải ghi đúng môi trường thực sự đã dùng.

### Bài 1: kiểm chứng bảng quyết định

Đầu vào là hàm `resolveMotion(selectedChoice, systemAllowsMotion)` trong bài. Viết các phép kiểm tra độc lập cho tám cặp sau:

| Lựa chọn | Tín hiệu cho phép |
| --- | --- |
| `"system"` | `true` |
| `"system"` | `false` |
| `"reduce"` | `true` |
| `"reduce"` | `false` |
| `"other"` | `true` |
| `null` | `true` |
| `"system"` | `"true"` |
| `"system"` | `1` |

Đầu ra cần nộp: kết quả kỳ vọng cho từng cặp và các assertion làm chương trình báo lỗi nếu hàm sai. Không thay phép kiểm tra boolean nghiêm ngặt bằng phép kiểm tra truthy.

### Bài 2: thêm tiến độ bằng chữ

Dùng bản sao demo với tổng số mục cố định là 6 và bộ đếm khởi tạo bằng 0. Thêm một dòng chữ “Còn N mục” vào thẻ tiến độ, không thêm hiệu ứng mới hay thêm một live region lặp lại thông báo.

Đầu ra cần đạt: sau khởi tạo, ghi nhận ba lần, bấm dừng rồi làm lại, dòng chữ lần lượt phản ánh `6 → 3 → 3 → 6`. Nêu vị trí cập nhật trong mã, và chứng minh quy tắc vẫn đúng khi không có `Element.animate()`.

### Bài 3: phát hiện một lỗi vòng đời

Giả sử cả hai callback của `animation.finished.then()` luôn chạy `ownedAnimation = null`, không so sánh đối tượng. Lượt A đang chạy; người dùng bấm ghi nhận để hủy A và tạo B ngay trong cùng handler; callback từ chối của A chạy sau handler đó.

Đầu ra cần nộp: bảng thứ tự sự kiện gồm giá trị handle hiện tại, tác động của nút dừng sau callback A, bản sửa cho cả nhánh hoàn tất và bị hủy, cùng một ca thử hồi quy với Promise có thể điều khiển.

### Bài 4: thiết kế lựa chọn nhớ lâu hơn

Sản phẩm cần nhớ đúng một lựa chọn `system` hoặc `reduce` qua các lần tải lại, không cần mạng hay tài khoản. Storage có thể ném lỗi; dữ liệu đọc về cũng có thể là `"full"`, chuỗi JSON lạ hoặc `null`.

Đầu ra cần nộp: định dạng lưu, thứ tự khởi tạo trước hiệu ứng đầu tiên, hành vi khi đọc/ghi lỗi, và đường quay lại “Theo hệ thống”. Thiết kế phải giữ chức năng bộ đếm ngay cả khi không lưu được; không lưu lý do cá nhân hoặc một bản sao của tín hiệu hệ thống.

### Bài 5: lập báo cáo kiểm thử trung thực

Xét ba yêu cầu: (a) đổi sang giảm phải gọi hủy đúng handle; (b) thẻ thật ngừng dịch chuyển nhưng số đã ghi nhận còn nguyên; (c) người dùng trình đọc màn hình hiểu nhãn lựa chọn và phản hồi thao tác.

Đầu ra cần nộp: ba dòng kế hoạch có loại bằng chứng, thao tác, điều kiện đạt và trường ghi môi trường. Giả sử mới chạy một mock điều khiển, hãy viết câu kết luận được phép đưa vào báo cáo và ít nhất hai kết luận chưa đủ căn cứ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

Kết quả theo thứ tự bảng là `full, reduce, reduce, reduce, reduce, reduce, reduce, reduce`. Chỉ cặp đầu tiên vừa có lựa chọn đúng vừa có boolean `true`; chuỗi và số không được dùng thay tín hiệu boolean.

Đoạn sau chạy độc lập trong console JavaScript hoặc Node.js, không cần DOM:

```javascript
function resolveMotion(selectedChoice, systemAllowsMotion) {
  return selectedChoice === "system" && systemAllowsMotion === true
    ? "full"
    : "reduce";
}

const cases = [
  ["system", true, "full"],
  ["system", false, "reduce"],
  ["reduce", true, "reduce"],
  ["reduce", false, "reduce"],
  ["other", true, "reduce"],
  [null, true, "reduce"],
  ["system", "true", "reduce"],
  ["system", 1, "reduce"]
];

for (const [choice, signal, expected] of cases) {
  const actual = resolveMotion(choice, signal);
  if (actual !== expected) {
    throw new Error("Sai chính sách cho " + JSON.stringify([choice, signal]));
  }
}
console.log("Đã kiểm tra 8 tổ hợp chính sách.");
```

### Bài 2

Thêm đoạn HTML này bên trong section `progress-card`, cạnh bộ đếm hiện có:

```html
<p id="remaining-summary">Còn 6 mục.</p>
```

Trong cùng IIFE của demo, lấy node bằng `document.querySelector("#remaining-summary")`, rồi tạo hàm `renderRemaining()` có nội dung `remainingSummary.textContent = "Còn " + (6 - completed) + " mục.";`. Gọi hàm sau khi khởi tạo `completed`, sau dòng cập nhật `completedCount` trong `recordOne()`, và sau khi đặt `completed = 0` trong handler làm lại.

Không gọi hàm này từ callback animation. Handler dừng không thay `completed`, nên chữ giữ nguyên mà không cần tính một trạng thái dữ liệu mới. Không có `animate()` chỉ làm `playOptionalEffect()` quay về sớm, không chặn các lệnh cập nhật chữ trước đó. Dòng mới không thêm `role="status"` vì phản hồi thao tác đã có một node status riêng; việc đọc thực tế vẫn cần thử với công nghệ hỗ trợ.

### Bài 3

| Bước | Handle sau bước đúng | Nếu callback A dọn vô điều kiện |
| --- | --- | --- |
| A được tạo | A | A |
| Bắt đầu lượt mới và hủy A | null trong lúc chuyển | null |
| Tạo B trước khi thoát handler | B | B |
| Callback từ chối của A chạy | Vẫn B | Bị ghi thành null |
| Bấm dừng | Hủy B | Không tìm thấy B để hủy |

Giữ cùng điều kiện `if (ownedAnimation === animation)` ở **cả hai** callback, như mã demo. Callback chỉ được dọn tài nguyên nó còn sở hữu, không được dọn handle của một lượt mới.

Ca hồi quy: tạo A với Promise chưa giải quyết, gọi lượt mới để hủy A và nhận B, chủ động từ chối Promise A rồi chờ microtask, sau đó bấm dừng. Assertion cần kiểm tra `B.cancel()` được gọi đúng một lần và bộ đếm vẫn là 2. Lặp lại với nhánh A hoàn tất đến muộn để kiểm tra cả hai callback. Đây là kiểm tra điều khiển với đối tượng giả, không phải bằng chứng animation thật đã dừng trên màn hình.

### Bài 4

Có thể lưu một chuỗi nguyên thủy dưới khóa có phiên bản, chẳng hạn `lesson.motion-choice.v1`. Chỉ hai giá trị `system` và `reduce` hợp lệ; các giá trị khác quay về `system`, không tự thêm lựa chọn bật chuyển động.

Thứ tự khởi tạo: giữ giao diện nền tĩnh → đọc storage trong `try/catch` và allowlist giá trị → thiết lập media query cùng listener → tính chính sách → hiển thị select đúng lựa chọn → bật thao tác. Chưa có tương tác mới thì không phát hiệu ứng, dù đọc được `system`.

Khi người dùng đổi select, áp dụng ngay lựa chọn trong bộ nhớ và gọi cập nhật chính sách trước; thử ghi storage sau trong `try/catch`. Nếu ghi lỗi, giữ lựa chọn của lần mở hiện tại và thông báo ngắn rằng không nhớ được cho lần sau, không hoàn tác bộ đếm hay tự bật lại hiệu ứng. Khi đọc lỗi, dùng `system` với cơ chế bảo thủ hiện có: không đọc được tín hiệu cho phép thì giữ tĩnh.

Quay về “Theo hệ thống” là chọn `system` rồi lưu chính giá trị đó nếu có thể. Lần mở tiếp theo phải đọc media query mới, không dùng trạng thái hệ thống cũ đã chụp. Không ghi lý do chọn giảm hoặc suy đoán tình trạng cá nhân.

### Bài 5

| Yêu cầu | Bằng chứng cần có và thao tác | Điều kiện đạt | Môi trường phải ghi |
| --- | --- | --- | --- |
| a | Mock animation và media; tạo A rồi phát thay đổi sang giảm | Chỉ A nhận lệnh hủy; số giữ nguyên; lượt sau không tạo animation | Runtime, phiên bản harness và giới hạn mock |
| b | Quan sát trình duyệt thật; ghi nhận rồi đổi giảm trong khi hiệu ứng còn tồn tại | Không còn chuyển động đang chạy, thẻ ở trạng thái cuối và số không lùi | Trình duyệt/phiên bản, hệ điều hành, nguồn đổi ưu tiên |
| c | Thao tác bằng bàn phím và trình đọc màn hình trên trang thật | Xác định được lựa chọn, vận hành được nút và hiểu phản hồi không cần nhìn chuyển động | Trình duyệt, hệ điều hành, công nghệ hỗ trợ/phiên bản và chế độ dùng |

Nếu mới chạy mock, có thể viết: “Trong ca điều khiển giả, chuyển sang giảm gọi hủy handle A, giữ dữ liệu và ngăn lượt tạo hiệu ứng tiếp theo.” Chưa được kết luận rằng chuyển động thật dừng trên các trình duyệt mục tiêu, thông báo được đọc đúng trên mọi tổ hợp AT, hoặc toàn sản phẩm đáp ứng WCAG. Các ca chưa chạy phải để trạng thái “Chưa chạy”, không biến điều kiện kỳ vọng trong bảng thành kết quả quan sát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `no-preference` không phải là sự đồng ý cho mọi hiệu ứng? Nó có cho biết tình trạng sức khỏe không?
2. Nếu CSS đã có media query giảm chuyển động, vì sao vẫn cần chính sách cho `Element.animate()` và hiệu ứng đang chạy?
3. Dừng animation và làm lại bộ đếm khác nhau ở dữ liệu nào? Vì sao không lưu kết quả trong callback hoàn tất?
4. Khi ưu tiên đổi từ giảm sang cho phép, tại sao demo chỉ cập nhật chính sách mà không phát lại hiệu ứng cũ?
5. Vì sao so sánh đúng đối tượng animation trước khi dọn handle, thay vì chỉ xử lý Promise bị từ chối?
6. Một nút dừng cùng một mock PASS có đủ chứng minh đáp ứng SC 2.3.3, SC 2.2.2 và toàn bộ WCAG không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `no-preference` chỉ nói rằng tín hiệu giảm không được biểu đạt qua media feature này; không phải yêu cầu bật hiệu ứng hay sự đồng ý với mọi kiểu chuyển động. Đây là đầu vào trình bày, không phải dữ liệu chẩn đoán hoặc căn cứ phân loại sức khỏe.
2. Media query CSS chỉ tác động những style thuộc phạm vi nó điều khiển. JavaScript có thể đã tạo một animation riêng; cần kiểm tra trước mỗi lượt tạo và hủy handle đang sở hữu khi chính sách đổi, thay vì chỉ đổi một cờ.
3. Dừng chỉ bỏ phần trình diễn; làm lại chủ động đưa `completed` về 0. Dữ liệu phải cập nhật trước hiệu ứng vì hoàn tất/hủy animation không xác định thành công của tác vụ; thiếu API hoặc hủy hợp lệ không được làm mất kết quả.
4. Cho phép có nghĩa tương tác **mới** có thể dùng phần trình diễn tùy chọn. Phát lại một kết quả cũ tạo chuyển động không gắn với hành động hiện tại và làm việc đổi lựa chọn trở thành tác nhân tự phát không cần thiết.
5. Promise cũ có thể hoàn tất hoặc bị từ chối sau khi lượt mới đã nhận handle. Nhánh xử lý lỗi chỉ tránh Promise không được xử lý, chưa ngăn callback A xóa handle B; điều kiện đồng nhất đối tượng bảo vệ quyền sở hữu ở cả hai kết cục.
6. Không. Hai SC có phạm vi và điều kiện khác nhau; kỹ thuật minh họa và nút dừng không thay thế việc đánh giá nội dung, chức năng, môi trường thực tế cùng các tiêu chí áp dụng khác. Mock chỉ chứng minh quyết định của mã trong mô hình giả, chưa chứng minh chuyển động thật hay trải nghiệm AT.

</details>

## Checklist trước khi xuất bản

- [ ] Giao diện nền tĩnh vẫn có kết quả, nhãn, phản hồi bằng chữ và viền tiêu điểm dùng được.
- [ ] Điều kiện hỏi `reduce` hay `no-preference` được đặt tên và diễn giải đúng, không suy đoán thông tin cá nhân.
- [ ] Bốn tổ hợp lựa chọn/tín hiệu hệ thống và các giá trị sai kiểu có kết quả chính sách xác định.
- [ ] Đọc chính sách trước lượt hiệu ứng đầu tiên; có đường phản ứng với thay đổi trong lúc trang còn mở.
- [ ] Không có media query/listener/API animation thì tác vụ vẫn hoạt động với giao diện tĩnh.
- [ ] Dữ liệu và chữ cập nhật trước hiệu ứng; bấm dừng không giảm số đã ghi nhận.
- [ ] Chuyển sang giảm hủy handle thuộc thành phần; callback cũ không dọn handle của lượt mới.
- [ ] Chuyển sang cho phép, quay lại tab hoặc tải lại không phát bù một hiệu ứng cũ.
- [ ] CSS transition, cuộn mượt, vòng lặp và nội dung động khác được kiểm kê riêng, không suy từ demo sang toàn trang.
- [ ] Lựa chọn trong trang có nhãn rõ phạm vi; nếu thêm lưu trữ thì có allowlist, xử lý lỗi và cách về theo hệ thống.
- [ ] Ma trận có môi trường và trạng thái đã chạy/chưa chạy; không dùng mock thay kết quả browser/AT.
- [ ] Kết luận WCAG nêu đúng tiêu chí và điều kiện, không coi kỹ thuật C39/SCR40 là chứng nhận toàn sản phẩm.

## 12. Điểm cần mang theo

Thiết kế giảm chuyển động bắt đầu từ một giao diện tĩnh có đầy đủ ý nghĩa. Media query cung cấp đầu vào, lựa chọn trong trang làm rõ quyền kiểm soát, còn vòng đời animation quyết định ứng dụng có thực hiện yêu cầu ngay lúc nó thay đổi hay không.

Giữ dữ liệu và phản hồi tách khỏi hiệu ứng. Chỉ quản lý những hiệu ứng mình sở hữu. Không tự phát bù khi người dùng cho phép lại. Và khi nghiệm thu, nói đúng mức bằng chứng đã có thay vì gộp việc kiểm tra logic với trải nghiệm thật trong trình duyệt.

## Tài liệu tham khảo

- [Media Queries Level 5: prefers-reduced-motion](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion): định nghĩa feature và hai giá trị; tài liệu đặc tả đang ở trạng thái Working Draft.
- [CSSOM View: MediaQueryList](https://www.w3.org/TR/cssom-view/#the-mediaquerylist-interface): `matches`, sự kiện thay đổi và các phương thức tương thích cũ.
- [WAI Technique C39](https://www.w3.org/WAI/WCAG22/Techniques/css/C39): hướng dùng CSS để ngăn chuyển động theo ưu tiên người dùng; kỹ thuật minh họa, không phải toàn bộ tiêu chuẩn.
- [WAI Technique SCR40](https://www.w3.org/WAI/WCAG22/Techniques/client-side-script/SCR40): kiểm tra cùng media query trong JavaScript.
- [Web Animations: hủy animation](https://www.w3.org/TR/web-animations-1/#cancel-an-animation): cơ sở để hiểu việc hủy và vòng đời Promise, không đồng nhất hủy trình diễn với hoàn tác dữ liệu.
- [Understanding 2.3.3](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions) và [Understanding 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide): phân biệt chuyển động từ tương tác với nội dung tự chạy hoặc tự cập nhật; đọc điều kiện của từng tiêu chí khi đánh giá sản phẩm.
