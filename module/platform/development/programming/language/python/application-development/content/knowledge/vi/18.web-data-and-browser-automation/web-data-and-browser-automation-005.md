# Kiểm chứng luồng Playwright bằng hành trình mẫu, locator, điều kiện chờ và browser context được cô lập

> **Trọng tâm bài học:** Kiểm chứng một hành trình tạo và hoàn tất công việc bằng bằng chứng trên đúng mục giao diện, không chỉ bằng việc các lệnh nhấp đã chạy xong. **Nguyên tắc cốt lõi:** Chọn locator theo ý nghĩa, chờ kết quả nghiệp vụ bằng assertion thử lại và tạo browser context riêng cho từng ca để kết quả không phụ thuộc lượt chạy trước.

## Mục tiêu học tập

- Chuyển yêu cầu tạo công việc thành trạng thái đầu, hành động và bằng chứng có thể kiểm tra.
- Phân biệt phạm vi sở hữu của Browser, BrowserContext, Page và Locator.
- Thiết kế locator theo role hoặc nhãn, rồi thu hẹp vào đúng mục khi có nhiều nút cùng tên.
- Áp dụng assertion thử lại thay cho thời gian chờ cố định khi giao diện cập nhật bất đồng bộ.
- Kiểm chứng nhánh tên trống, khả năng sửa dữ liệu và tính độc lập của các ca bằng fixture ngoại tuyến.

Một kịch bản trình duyệt có giá trị khi nó chứng minh được một hành vi của ứng dụng, không chỉ khi chuỗi lệnh nhấp và nhập chạy đến cuối. Trong phát triển ứng dụng Python, Playwright giúp kiểm tra lớp giao diện mà bộ kiểm thử hàm hoặc API chưa bao phủ: người dùng tìm thấy điều khiển nào, biểu mẫu phản hồi ra sao, và kết quả nghiệp vụ có xuất hiện đúng không.

Bài học dùng một giao diện quản lý công việc hoàn toàn giả lập. HTML, CSS và JavaScript nằm trong chuỗi cục bộ; trình duyệt không mở website thật, không gọi dịch vụ ngoài, không sử dụng tài khoản hay hồ sơ trình duyệt cá nhân. Độ trễ giả lập chỉ làm lộ ranh giới bất đồng bộ để học cách chờ đúng điều kiện.

## 1. Chuyển yêu cầu thành hành trình có thể kiểm chứng

Giả sử ứng dụng có yêu cầu:

> Người dùng tạo một công việc với mức ưu tiên, nhìn thấy đúng một công việc mới trong danh sách, rồi đánh dấu công việc đó đã hoàn tất.

Đừng bắt đầu bằng việc tìm CSS selector. Trước hết, xác định ba phần:

| Phần | Dữ kiện trong hành trình mẫu |
| --- | --- |
| Trạng thái đầu | Danh sách rỗng; biểu mẫu sẵn sàng; chưa có dữ liệu từ lượt trước |
| Hành động | Nhập tên, chọn mức ưu tiên, tạo công việc, đánh dấu hoàn tất |
| Bằng chứng | Đúng một mục có tên và ưu tiên đã nhập; trạng thái của chính mục đó đổi sang đã hoàn tất |

Các ca kiểm thử nên phân biệt được những sai hỏng sau:

- Không tạo được công việc dù nút đã nhận thao tác nhấp.
- Tạo hai công việc từ một lần gửi.
- Hiển thị sai mức ưu tiên.
- Đánh dấu nhầm mục khác.
- Chấp nhận tên chỉ chứa khoảng trắng.
- Kế thừa trạng thái của ca kiểm thử trước.

Một hành trình thành công và một hành trình dữ liệu không hợp lệ thường hữu ích hơn một chuỗi dài đi qua mọi màn hình. Mỗi ca nên có mục tiêu nghiệp vụ rõ ràng và có thể chạy riêng, không dựa vào thứ tự chạy của bộ kiểm thử.

## 2. Mô hình Browser, BrowserContext, Page và Locator

```mermaid
flowchart TD
    PW["Playwright"] --> B["Browser dùng chung trong session kiểm thử"]
    B --> CA["BrowserContext A: phiên sạch của ca A"]
    B --> CB["BrowserContext B: phiên sạch của ca B"]
    CA --> PA1["Page A1"]
    CA --> PA2["Page A2 cùng phiên với A1"]
    CB --> PB1["Page B1 độc lập với context A"]
    PA1 --> L["Locator mô tả phần tử trong Page A1"]
```

- **Browser** đại diện cho trình duyệt được khởi chạy.
- **BrowserContext** tạo phiên trình duyệt riêng, có kho cookie và trạng thái lưu trữ tách khỏi context khác. Đây là đơn vị cô lập thích hợp cho một ca kiểm thử.
- **Page** là một tab. Hai page trong cùng context không tương đương với hai người dùng độc lập vì chúng cùng chia sẻ trạng thái của context.
- **Locator** mô tả cách tìm phần tử. Khi thực hiện hành động hoặc assertion, Playwright tìm phần tử theo mô tả đó; locator không phải ảnh chụp cố định của một nút DOM tại thời điểm khai báo.

Có thể dùng chung một browser cho nhiều ca, nhưng tạo context mới cho từng ca và đóng nó sau ca đó. Context mới không tự làm sạch cơ sở dữ liệu, hàng đợi hay bộ nhớ của máy chủ. Trong ví dụ này không có máy chủ nên trạng thái ứng dụng nằm hoàn toàn trong trang giả lập.

## 3. Chọn locator theo ý nghĩa của giao diện

Ưu tiên locator mô tả cách người dùng nhận ra điều khiển:

```python
form = page.get_by_role("form", name="Tạo công việc")
form.get_by_label("Tên công việc", exact=True).fill("Soạn bản phát hành")
form.get_by_label("Ưu tiên", exact=True).select_option("high")
form.get_by_role("button", name="Thêm công việc", exact=True).click()
```

Tên truy cập của điều khiển đến từ ngữ nghĩa HTML, nhãn và các thuộc tính ARIA phù hợp. Ví dụ, `label[for]` liên kết với `input[id]` cho phép tìm ô nhập theo nhãn. Dùng role đúng cũng làm lộ những chỗ giao diện đang thiếu ngữ nghĩa, thay vì che chúng bằng selector cấu trúc.

| Nhu cầu | Lựa chọn phù hợp | Rủi ro cần tránh |
| --- | --- | --- |
| Nút có nhãn rõ ràng | `get_by_role("button", name="Hoàn tất", exact=True)` | Nhiều nút cùng tên trong toàn trang |
| Ô nhập có nhãn | `get_by_label("Tên công việc", exact=True)` | Dùng placeholder thay cho nhãn thực |
| Văn bản nội dung | `get_by_text("Cao", exact=True)` trong phạm vi phù hợp | Khớp cả thông báo và mục danh sách có cùng tên |
| Thành phần thiếu dấu hiệu ngữ nghĩa duy nhất | `get_by_test_id("task-state")` | Test ID thay đổi tùy tiện hoặc phụ thuộc chỉ số dòng |
| Cấu trúc kỹ thuật đặc biệt | CSS selector ngắn, có chủ đích | Chuỗi selector gắn với mọi lớp bao ngoài |

Các thao tác yêu cầu một phần tử đích duy nhất có thể thất bại khi locator khớp nhiều phần tử. Đó là dấu hiệu cần thu hẹp phạm vi, không phải lý do tự động thêm `.first` hoặc `.nth(0)`.

Ví dụ, khi mỗi công việc đều có nút “Hoàn tất”, hãy tìm đúng công việc rồi mới tìm nút bên trong:

```python
items = page.get_by_role("list", name="Danh sách công việc").get_by_role("listitem")
task = items.filter(has=page.get_by_text("Soạn bản phát hành", exact=True))
expect(task).to_have_count(1)
task.get_by_role("button", name="Hoàn tất", exact=True).click()
```

Điều kiện `has` kiểm tra hậu duệ bên trong từng mục đang được lọc. Khi tên công việc không duy nhất theo nghiệp vụ, phải bổ sung một dấu hiệu phân biệt có ý nghĩa hoặc hợp đồng test ID ổn định; không lấy vị trí tình cờ làm định danh.

## 4. Chờ điều kiện, không chờ một khoảng thời gian đoán trước

Giao diện có nhiều mốc hoàn thành khác nhau:

1. Phần tử xuất hiện trong DOM.
2. Điều khiển đủ điều kiện để thao tác.
3. Tác vụ ứng dụng hoàn thành.
4. Kết quả đúng được hiển thị.

Playwright tự chờ các điều kiện phù hợp trước hành động. Chẳng hạn, nhấp chuột thông thường kiểm tra phần tử có hiển thị, ổn định, nhận được sự kiện và được bật hay không. Điều này không có nghĩa tác vụ nghiệp vụ đã xong sau khi `click()` trả về.

Dùng assertion có cơ chế thử lại cho trạng thái giao diện:

```python
submit.click()
expect(items).to_have_count(1)
expect(page.get_by_role("status")).to_have_text("Đã tạo: Soạn bản phát hành")
```

Tránh mẫu sau:

```python
# Không nên: chậm khi máy nhanh, vẫn có thể sai khi máy chậm.
submit.click()
page.wait_for_timeout(1000)
assert items.count() == 1
```

`count()` trả về giá trị tại thời điểm gọi, không tự lặp đến khi số lượng đúng. `expect(items).to_have_count(1)` diễn đạt trực tiếp trạng thái cần đạt và thử lại trong giới hạn timeout. Tương tự, ưu tiên `expect(locator).to_be_visible()` thay cho assertion trên giá trị tức thời từ `is_visible()` khi giao diện đang thay đổi.

Một số quy tắc thực dụng:

- Không dùng `time.sleep()` để sửa ca kiểm thử chập chờn.
- Không dùng `force=True` làm cách chữa mặc định cho nút bị che hoặc bị vô hiệu hóa. Nó có thể bỏ qua vấn đề người dùng thật cũng gặp.
- Đừng coi trang tải xong hoặc mạng yên lặng là bằng chứng nghiệp vụ thành công. Chờ danh sách, thông báo hoặc trạng thái cụ thể mà yêu cầu đòi hỏi.
- Nếu cần quan sát sự kiện một lần như mở popup, đăng ký chờ sự kiện **trước** hành động gây ra sự kiện; chờ sau có thể bỏ lỡ nó. Chỉ áp dụng với fixture cục bộ do nhóm kiểm soát trong phạm vi bài này.
- Timeout là ngân sách chờ thất bại, không phải thời gian trì hoãn bắt buộc. Tăng timeout chỉ có ích khi điều kiện đúng thực sự cần thêm thời gian; nó không sửa locator sai.

## 5. Ví dụ hoàn chỉnh: bộ kiểm thử với fixture giao diện ngoại tuyến

**Đầu vào của sản phẩm mẫu:** Danh sách ban đầu rỗng; tên hợp lệ “Soạn bản phát hành” với ưu tiên `high`; tên không hợp lệ gồm ba dấu cách; tên sửa lại “Kiểm tra gói cài đặt”. Việc thêm mục hợp lệ được trì hoãn giả lập 60 mili giây, còn nhánh tên trống trả lỗi đồng bộ và không tạo tác vụ trễ.

**Đầu ra cần bàn giao:** Một tệp `test_local_flow.py` tự chứa HTML và bốn ca kiểm thử: tạo rồi hoàn tất đúng mục, từ chối tên trống rồi cho sửa, bắt đầu với giao diện rỗng và kiểm tra hai kho cookie tổng hợp không chia sẻ nhau. Không cần máy chủ, dữ liệu hay phiên đăng nhập bên ngoài; các assertion trong tệp là tiêu chí nghiệm thu cho từng nhánh.

Đoạn mã dưới đây là nội dung của một tệp ví dụ `test_local_flow.py` mà người học có thể tạo trong dự án thử nghiệm riêng. Tệp dùng API đồng bộ của Playwright trực tiếp và fixture của pytest, không phụ thuộc fixture `page` từ plugin khác.

Môi trường chạy cần có `pytest`, gói Python `playwright`, cùng Chromium tương thích đã được cài đặt sẵn. Việc chuẩn bị gói và binary trình duyệt là bước riêng; không coi quá trình tải phụ thuộc là một phần của hành trình ngoại tuyến. Trong môi trường không có Internet, chuẩn bị các thành phần này qua quy trình phân phối ngoại tuyến của dự án trước khi chạy.

```python
from collections.abc import Iterator

import pytest
from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    expect,
    sync_playwright,
)


LOCAL_UI = """<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Công việc mẫu</title>
  <style>
    body { font: 16px sans-serif; max-width: 42rem; margin: 2rem; }
    label, input, select { display: block; margin: .5rem 0; }
    li { margin: 1rem 0; }
  </style>
</head>
<body>
  <h1>Công việc mẫu</h1>
  <form aria-label="Tạo công việc" novalidate>
    <label for="task-title">Tên công việc</label>
    <input id="task-title" required aria-invalid="false"
           aria-describedby="title-error">
    <p id="title-error" role="alert" hidden>Nhập tên công việc.</p>

    <label for="priority">Ưu tiên</label>
    <select id="priority">
      <option value="normal">Bình thường</option>
      <option value="high">Cao</option>
    </select>
    <button type="submit">Thêm công việc</button>
  </form>
  <p role="status" aria-live="polite">Sẵn sàng</p>
  <ul aria-label="Danh sách công việc"></ul>

  <script>
    const form = document.querySelector('form');
    const titleInput = document.querySelector('#task-title');
    const priorityInput = document.querySelector('#priority');
    const error = document.querySelector('#title-error');
    const submit = form.querySelector('button[type="submit"]');
    const status = document.querySelector('[role="status"]');
    const list = document.querySelector('ul');

    form.addEventListener('submit', (event) => {
      event.preventDefault();
      if (submit.disabled) return;

      const title = titleInput.value.trim();
      if (!title) {
        error.hidden = false;
        titleInput.setAttribute('aria-invalid', 'true');
        titleInput.focus();
        return;
      }

      const priorityText = priorityInput.selectedOptions[0].textContent;
      error.hidden = true;
      titleInput.setAttribute('aria-invalid', 'false');
      submit.disabled = true;
      status.textContent = 'Đang lưu';

      // Chỉ mô phỏng cập nhật UI bất đồng bộ, không gửi yêu cầu mạng.
      setTimeout(() => {
        const item = document.createElement('li');

        const titleNode = document.createElement('span');
        titleNode.dataset.testid = 'task-title';
        titleNode.textContent = title;

        const priorityNode = document.createElement('span');
        priorityNode.textContent = priorityText;

        const stateNode = document.createElement('span');
        stateNode.dataset.testid = 'task-state';
        stateNode.textContent = 'Chưa hoàn tất';

        const complete = document.createElement('button');
        complete.type = 'button';
        complete.textContent = 'Hoàn tất';
        complete.setAttribute('aria-pressed', 'false');
        complete.addEventListener('click', () => {
          complete.setAttribute('aria-pressed', 'true');
          stateNode.textContent = 'Đã hoàn tất';
          status.textContent = 'Đã hoàn tất: ' + title;
        });

        item.append(
          titleNode, ' | ', priorityNode, ' | ', stateNode, ' ', complete
        );
        list.append(item);
        form.reset();
        submit.disabled = false;
        status.textContent = 'Đã tạo: ' + title;
      }, 60);
    });
  </script>
</body>
</html>
"""


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        instance = playwright.chromium.launch(headless=True)
        try:
            yield instance
        finally:
            instance.close()


def new_local_context(browser: Browser) -> BrowserContext:
    context = browser.new_context(
        locale="vi-VN",
        viewport={"width": 1000, "height": 800},
        service_workers="block",
        accept_downloads=False,
    )
    # Fixture không cần mạng. Mọi yêu cầu tài nguyên ngoài đều bị hủy.
    context.route("**/*", lambda route: route.abort())
    return context


@pytest.fixture
def context(browser: Browser) -> Iterator[BrowserContext]:
    instance = new_local_context(browser)
    try:
        yield instance
    finally:
        instance.close()


@pytest.fixture
def page(context: BrowserContext) -> Page:
    tab = context.new_page()
    tab.set_content(LOCAL_UI)
    return tab


def task_items(page: Page):
    return page.get_by_role(
        "list", name="Danh sách công việc", exact=True
    ).get_by_role("listitem")


def test_tao_va_hoan_tat_cong_viec(page: Page) -> None:
    title = "Soạn bản phát hành"
    form = page.get_by_role("form", name="Tạo công việc", exact=True)
    items = task_items(page)
    expect(items).to_have_count(0)

    form.get_by_label("Tên công việc", exact=True).fill(title)
    form.get_by_label("Ưu tiên", exact=True).select_option("high")
    form.get_by_role("button", name="Thêm công việc", exact=True).click()

    expect(items).to_have_count(1)
    task = items.filter(has=page.get_by_text(title, exact=True))
    expect(task).to_have_count(1)
    expect(task.get_by_test_id("task-title")).to_have_text(title)
    expect(task.get_by_text("Cao", exact=True)).to_be_visible()
    expect(task.get_by_test_id("task-state")).to_have_text("Chưa hoàn tất")
    expect(page.get_by_role("status")).to_have_text(f"Đã tạo: {title}")

    complete = task.get_by_role("button", name="Hoàn tất", exact=True)
    complete.click()
    expect(complete).to_have_attribute("aria-pressed", "true")
    expect(task.get_by_test_id("task-state")).to_have_text("Đã hoàn tất")
    expect(page.get_by_role("status")).to_have_text(f"Đã hoàn tất: {title}")
    expect(items).to_have_count(1)


def test_ten_trang_bi_tu_choi_va_co_the_sua(page: Page) -> None:
    form = page.get_by_role("form", name="Tạo công việc", exact=True)
    title_input = form.get_by_label("Tên công việc", exact=True)
    submit = form.get_by_role("button", name="Thêm công việc", exact=True)
    alert = form.get_by_role("alert")

    title_input.fill("   ")
    submit.click()

    expect(alert).to_be_visible()
    expect(alert).to_have_text("Nhập tên công việc.")
    expect(title_input).to_have_attribute("aria-invalid", "true")
    expect(title_input).to_be_focused()
    expect(task_items(page)).to_have_count(0)

    title_input.fill("Kiểm tra gói cài đặt")
    submit.click()

    expect(alert).to_be_hidden()
    expect(title_input).to_have_attribute("aria-invalid", "false")
    expect(task_items(page)).to_have_count(1)
    expect(page.get_by_role("status")).to_have_text(
        "Đã tạo: Kiểm tra gói cài đặt"
    )


def test_context_moi_co_giao_dien_rong(page: Page) -> None:
    # Đúng cả khi chạy riêng, không phải một ca “dọn dẹp” cho ca trước.
    expect(task_items(page)).to_have_count(0)
    expect(page.get_by_role("status")).to_have_text("Sẵn sàng")
    expect(page.get_by_label("Tên công việc", exact=True)).to_have_value("")


def test_cookie_gia_lap_khong_sang_context_khac(browser: Browser) -> None:
    first = new_local_context(browser)
    try:
        second = new_local_context(browser)
        try:
            # Chỉ gắn nhãn giả vào cookie store; không điều hướng tới URL này.
            synthetic_origin = "https://fixture.test/"
            first.add_cookies([
                {"name": "journey_marker", "value": "A", "url": synthetic_origin}
            ])
            assert any(
                cookie["name"] == "journey_marker" and cookie["value"] == "A"
                for cookie in first.cookies(synthetic_origin)
            )
            assert second.cookies(synthetic_origin) == []
        finally:
            second.close()
    finally:
        first.close()
```

Sau khi chuẩn bị môi trường, lệnh chạy ví dụ là:

```bash
pytest -q test_local_flow.py
```

Mã trên là tài liệu mẫu, không phải báo cáo rằng bộ kiểm thử đã được thực thi. Kết quả mong đợi là bốn ca thành công trong môi trường đã có đủ phụ thuộc và Chromium. Không mở URL thật để “thử thêm” ví dụ này.

### Vì sao fixture được tổ chức như vậy?

- Browser có phạm vi session để tránh khởi chạy lại tiến trình cho từng ca.
- Context và page mặc định có phạm vi từng hàm kiểm thử. Mỗi ca được dựng một giao diện mới.
- `finally` đóng context ngay cả khi assertion thất bại; đóng context cũng đóng các page thuộc nó.
- Không dùng persistent context, không nạp storage state và không dùng hồ sơ trình duyệt thực.
- Mọi tài nguyên đều nội tuyến. Quy tắc hủy yêu cầu mạng và chặn service worker giúp giữ đúng phạm vi fixture này; đây không phải cơ chế sandbox bảo mật tổng quát cho mã không đáng tin cậy.
- URL `https://fixture.test/` chỉ là nhãn cho cookie giả được tạo qua API. Không có bước truy cập URL, đọc cookie thực hay kết nối tới máy chủ.

Ca kiểm tra cookie dùng `assert` thông thường vì `add_cookies()` đã hoàn thành trước khi đọc cookie store qua API. Nó không phải trạng thái DOM đang chờ cập nhật. Không nên biến mọi assertion Python thành một vòng chờ không cần thiết.

## 6. Đọc bằng chứng mà từng ca thực sự cung cấp

Ca hành trình chính không chỉ kiểm tra có chữ xuất hiện. Nó xác nhận số lượng mục, tên, ưu tiên và sự chuyển trạng thái của **đúng mục** vừa tạo. Nếu ứng dụng tạo hai mục giống nhau, assertion số lượng sẽ bắt được lỗi trước khi ca kiểm thử vô tình chọn một mục bất kỳ.

Ca dữ liệu không hợp lệ kiểm tra cả phản hồi lỗi lẫn khả năng sửa và gửi lại. Assertion danh sách rỗng được đặt sau khi lỗi đã xuất hiện, thay vì đoán rằng sự kiện gửi biểu mẫu đã xử lý xong.

Tuy vậy, `to_have_count(0)` không có nghĩa “sẽ không bao giờ có mục nào xuất hiện”. Một điều kiện phủ định có thể đúng ngay lúc kiểm tra rồi sai về sau. Nếu ứng dụng thật có tác vụ chạy chậm sau phản hồi lỗi, cần một tín hiệu hoàn tất phù hợp hoặc một kiểm thử riêng ở lớp xử lý tác vụ. Fixture này cố ý quy định nhánh dữ liệu không hợp lệ kết thúc đồng bộ và không tạo timer.

Các giới hạn khác cần nêu rõ:

- HTML giả lập không chứng minh route của ứng dụng Python, kết nối cơ sở dữ liệu hay triển khai WSGI/ASGI đang hoạt động.
- Đánh dấu hoàn tất trong DOM không chứng minh dữ liệu đã lưu bền vững qua lần tải lại.
- Bốn ca không bao phủ mọi yêu cầu truy cập, bàn phím, kích thước màn hình hoặc trình duyệt.
- Cookie tách biệt giữa context chỉ minh họa cô lập trạng thái trình duyệt, không chứng minh cô lập dữ liệu phía máy chủ.

Đây là kiểm thử hành trình giao diện trên mô hình có kiểm soát, không nên gọi là kiểm thử đầu cuối toàn hệ thống. Khi tích hợp với ứng dụng Python, cần bổ sung kiểm thử trên máy chủ thử nghiệm cục bộ, dữ liệu tổng hợp và phụ thuộc được kiểm soát. Không đổi fixture thành thao tác trên dịch vụ sản xuất hoặc website của bên khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Locator “Hoàn tất” khớp nhiều phần tử; thêm `.first` để chạy tiếp | Tìm trên toàn trang không xác định công việc đích; có thể thao tác nhầm mục | Lọc `listitem` bằng tên chính xác, chờ đúng một mục rồi tìm nút bên trong |
| Nút không nhận nhấp; dùng `force=True` để vượt qua | Lớp phủ, trạng thái disabled hoặc layout chưa ổn định có thể là lỗi UI thật; ép nhấp che mất bằng chứng | Kiểm tra lớp phủ và trạng thái bật; sửa fixture hoặc chờ trạng thái sẵn sàng rồi dùng `click()` thông thường |
| Thỉnh thoảng số mục bằng 0 sau khi tạo | `count()` đọc tức thời trước khi timer cập nhật DOM; ca phụ thuộc tốc độ máy | Đổi `assert items.count() == 1` thành `expect(items).to_have_count(1)` và kiểm tra thông báo tương ứng |
| Chạy riêng thì đạt, chạy cả bộ thì lỗi | Dùng chung context hoặc phụ thuộc thứ tự khiến ca kế thừa dữ liệu từ ca trước | Tạo context theo ca, đóng trong `finally`; dữ liệu máy chủ, nếu có, cũng cần cô lập riêng |
| Tăng timeout vẫn lỗi | Locator sai hoặc kết quả mong đợi không thể xuất hiện; chỉ làm thất bại chậm hơn | Đối chiếu role, nhãn, đầu vào và assertion với DOM của fixture; chỉ tăng ngân sách khi điều kiện đúng thực sự cần thêm thời gian |
| Ca đạt nhưng ưu tiên sai hoặc tạo hai mục | Chỉ kiểm tra nút hay thông báo chung nên thiếu bằng chứng nghiệp vụ | Chờ số lượng chính xác; kiểm tra tên, ưu tiên và trạng thái trong cùng mục công việc |

Khi cần quan sát thêm, có thể bật trace cho context fixture cục bộ. Bắt đầu trước lúc tạo/nạp page, dừng trước khi đóng context. Ví dụ các thao tác API được đặt vào đúng vị trí trong fixture:

```python
# Trước khi yield context và trước khi page fixture gọi set_content():
instance.tracing.start(screenshots=True, snapshots=True, sources=True)

# Trong finally, trước instance.close(); tmp_path là fixture thư mục tạm của pytest:
instance.tracing.stop(path=str(tmp_path / "local-journey-trace.zip"))
```

Để áp dụng đoạn này, thêm tham số `tmp_path` vào fixture `context`; đây là phần bổ sung tùy chọn, không phải hai dòng chèn liên tiếp ở cuối tệp. Trace có thể chứa ảnh, DOM và mã nguồn. Chỉ thu dữ liệu giả của fixture; kiểm tra nội dung trước khi chia sẻ và không đưa hồ sơ phiên hoặc dữ liệu riêng tư vào hiện vật kiểm thử.

Đọc trace theo chuỗi nguyên nhân: điều khiển nào được tìm thấy, thao tác đã xảy ra chưa, trạng thái mong đợi có xuất hiện không. Một lần chạy lại thành công không tự chứng minh lỗi đã được sửa. Phân biệt rõ lỗi ứng dụng, locator sai, thiếu điều kiện chờ và môi trường thiếu tài nguyên.

## Bài thực hành

Thực hiện trong bản sao của fixture ngoại tuyến ở trên, không sử dụng website thật.

### Bài 1: Hai công việc, một mục đích thao tác

Tạo hai công việc tên “Soạn hướng dẫn” và “Kiểm tra gói cài đặt”. Chỉ hoàn tất công việc thứ hai.

Yêu cầu:

- Chờ từng lần tạo hoàn thành trước khi thao tác tiếp.
- Xác nhận danh sách có hai mục.
- Không dùng `.first` hoặc `.nth()` để chọn công việc cần hoàn tất.
- Chứng minh mục thứ nhất vẫn “Chưa hoàn tất”, mục thứ hai đã “Đã hoàn tất”.

### Bài 2: Tách tốc độ giao diện khỏi logic chờ

Trong fixture, đổi độ trễ cập nhật từ `60` thành `400` mili giây, không thêm sleep vào kiểm thử. Đầu ra là bản thay đổi chỉ ở timer cùng giải thích vì sao assertion số lượng và thông báo vẫn phù hợp; khi có đủ môi trường, ghi riêng kết quả chạy thực tế. Không dùng sự thay đổi này để đo hiệu năng hay suy ra thời gian phản hồi của ứng dụng thật.

### Bài 3: Phát hiện tác dụng phụ bị nhân đôi

Trong bản sao fixture, cố ý thêm một bản sao nút DOM của mục công việc vào danh sách sau khi tạo. Đầu ra là vị trí assertion của ca hành trình chính phải thất bại và giải thích vì sao lỗi số lượng cần được phát hiện trước thao tác hoàn tất. Khôi phục fixture sau khi quan sát; không sửa assertion từ một mục thành hai mục để làm ca kiểm thử đạt.

### Bài 4: Chuẩn hóa tên và đặt lại ưu tiên

Viết một ca mới chạy riêng với page fixture sạch. Lần đầu nhập `"  Chuẩn bị wheel  "` và chọn ưu tiên cao; chờ tạo xong. Lần hai nhập `"Ghi chú phát hành"` nhưng không chọn lại ưu tiên. Đầu ra cần chứng minh có đúng hai mục: tên thứ nhất đã bỏ khoảng trắng hai đầu và có ưu tiên “Cao”, mục thứ hai có ưu tiên “Bình thường”; cả hai đều chưa hoàn tất. Không dùng vị trí dòng để định danh.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Sau mỗi lần gửi, chờ thông báo `Đã tạo: <tên>` và số lượng tương ứng là 1 rồi 2. Tạo hai locator bằng `items.filter(has=page.get_by_text(tên, exact=True))`, kiểm tra mỗi locator có một mục, rồi tìm nút “Hoàn tất” trong mục thứ hai. Dùng `get_by_test_id("task-state")` trong từng mục để chờ lần lượt “Chưa hoàn tất” và “Đã hoàn tất”. Phạm vi theo tên bắt được lỗi hoàn tất nhầm mục dù cả trang vẫn có một chữ “Đã hoàn tất”.

**Bài 2.** Chỉ đổi đối số cuối của `setTimeout` từ `60` sang `400`; giữ các assertion `to_have_count` và `to_have_text` hiện có. Chúng thử lại đến khi đạt điều kiện hoặc hết timeout, không dựa vào thời gian đoán trước. Nếu chưa chạy thì chỉ kết luận thiết kế chờ phù hợp, không ghi rằng ca đã đạt; khi môi trường quá chậm, xem bằng chứng trước khi tăng timeout.

**Bài 3.** Có thể chèn `list.append(item.cloneNode(true));` ngay sau `list.append(item);` trong bản sao HTML. Đây là nút DOM thứ hai thực sự; gọi `list.append(item)` hai lần chỉ di chuyển cùng một nút nên không tạo sai lệch cần kiểm tra. `expect(items).to_have_count(1)` đầu tiên sau tạo phải thất bại vì số mục trở thành 2. Không cần nhấp vào bản sao để phát hiện lỗi, và phải xóa dòng gây lỗi sau bài thực hành.

**Bài 4.** Dùng các locator đã có trong ví dụ và đặt các bước sau vào một hàm `test_` mới nhận `page: Page`:

```python
form = page.get_by_role("form", name="Tạo công việc", exact=True)
items = task_items(page)
title_input = form.get_by_label("Tên công việc", exact=True)
priority = form.get_by_label("Ưu tiên", exact=True)
submit = form.get_by_role("button", name="Thêm công việc", exact=True)
expect(items).to_have_count(0)

title_input.fill("  Chuẩn bị wheel  ")
priority.select_option("high")
submit.click()
expect(items).to_have_count(1)
expect(page.get_by_role("status")).to_have_text("Đã tạo: Chuẩn bị wheel")
expect(priority).to_have_value("normal")

title_input.fill("Ghi chú phát hành")
submit.click()
expect(items).to_have_count(2)
expect(page.get_by_role("status")).to_have_text("Đã tạo: Ghi chú phát hành")

for title, priority_text in [
    ("Chuẩn bị wheel", "Cao"),
    ("Ghi chú phát hành", "Bình thường"),
]:
    task = items.filter(has=page.get_by_text(title, exact=True))
    expect(task).to_have_count(1)
    expect(task.get_by_test_id("task-title")).to_have_text(title)
    expect(task.get_by_text(priority_text, exact=True)).to_be_visible()
    expect(task.get_by_test_id("task-state")).to_have_text("Chưa hoàn tất")
```

`trim()` giải thích tên đã chuẩn hóa; `form.reset()` đặt lại lựa chọn mặc định. Chờ số lượng và thông báo sau lần đầu giúp lần nhập tiếp theo không bị lần reset đang chờ ghi đè. Kiểm tra trực tiếp giá trị `normal` còn làm rõ hợp đồng reset, thay vì chỉ suy ra từ lần gửi thứ hai.

</details>

## Câu hỏi tự kiểm tra

1. Hai page trong cùng context có thể đại diện cho hai phiên người dùng độc lập không? Vì sao?
2. Auto-wait của `click()` khác assertion `to_have_text()` sau hành động ở điểm nào?
3. Vì sao thêm `.first` khi locator khớp nhiều nút “Hoàn tất” có thể làm ca đạt sai?
4. `expect(items).to_have_count(0)` đạt có chứng minh không bao giờ xuất hiện công việc ngoài ý muốn không?
5. Context mới có tự cô lập dữ liệu trong cơ sở dữ liệu của máy chủ không?
6. Bốn ca trên đạt có đủ để tuyên bố ứng dụng Python đã được kiểm thử đầu cuối toàn hệ thống không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Hai page có DOM riêng nhưng chia sẻ kho cookie và trạng thái theo context. Muốn phiên trình duyệt độc lập, tạo context riêng; fixture này không dùng phiên thật.
2. **Chúng chờ hai điều khác nhau.** `click()` chờ các điều kiện phù hợp để thao tác vào điều khiển, không bảo đảm tác vụ sau thao tác đã hoàn thành. `to_have_text()` thử lại để kiểm chứng kết quả cụ thể mà nghiệp vụ yêu cầu.
3. **Vì vị trí không xác định ý nghĩa nghiệp vụ.** `.first` chọn một phần tử nhưng không chứng minh đó là công việc cần hoàn tất; khi thứ tự thay đổi, ca có thể thao tác nhầm mà vẫn thấy thông báo chung.
4. **Không.** Assertion có thể đạt ngay khi danh sách còn rỗng trước một cập nhật trễ. Cần tín hiệu hoàn tất của nhánh xử lý hoặc kiểm thử riêng cho tác vụ trễ; trong fixture, nhánh tên trống được quy định kết thúc đồng bộ.
5. **Không.** Context cô lập trạng thái trình duyệt, không thay đổi dữ liệu máy chủ. Nếu có máy chủ thử nghiệm cục bộ thì phải thiết kế dữ liệu tổng hợp và cơ chế cô lập riêng cho nó.
6. **Chưa đủ.** Fixture chỉ chứng minh hành vi UI trong HTML giả lập; không gọi route Python, không kiểm tra lưu bền vững, cơ sở dữ liệu hay triển khai. Cần báo cáo đúng lớp bằng chứng thay vì suy rộng kết quả.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi hành trình nêu rõ trạng thái đầu, hành động và bằng chứng nghiệp vụ.
- [ ] Locator dựa trên role, nhãn hoặc hợp đồng test ID ổn định; phạm vi đủ hẹp.
- [ ] Không dùng chỉ số phần tử để che việc khớp mơ hồ.
- [ ] Assertion quan sát đúng mục và đúng dữ liệu, không chỉ một thông báo chung.
- [ ] Chờ điều kiện có ý nghĩa; không có sleep hoặc ép nhấp để che lỗi.
- [ ] Mỗi ca có context riêng, không sử dụng hồ sơ hoặc trạng thái phiên thực.
- [ ] Fixture chỉ dùng dữ liệu tổng hợp, không có phụ thuộc mạng bên ngoài.
- [ ] Page, context và browser được đóng theo đúng phạm vi sở hữu.
- [ ] Phân biệt điều đã chứng minh ở UI với điều chưa kiểm tra ở API, lưu trữ và triển khai.
- [ ] Báo cáo phân biệt mã ví dụ, kết quả mong đợi và kết quả đã thực sự chạy.

Điểm cốt lõi là ghép bốn quyết định với nhau: hành trình đúng làm rõ cần chứng minh gì; locator tốt xác định đúng đối tượng; điều kiện chờ đúng xác định lúc nào có bằng chứng; context cô lập giữ bằng chứng không bị ô nhiễm bởi lượt chạy khác.

## Tài liệu tham khảo

- [Playwright for Python — Locators](https://playwright.dev/python/docs/locators): Tra cứu locator theo role, nhãn, phạm vi, bộ lọc và yêu cầu phần tử đích duy nhất.
- [Playwright for Python — Auto-waiting](https://playwright.dev/python/docs/actionability): Đối chiếu các điều kiện actionability theo từng thao tác, thay vì ép nhấp hoặc chờ thời gian cố định.
- [Playwright for Python — Assertions](https://playwright.dev/python/docs/test-assertions): Tra cứu assertion có cơ chế thử lại và cách giới hạn thời gian chờ cho kết quả giao diện.
- [Playwright for Python — Browser contexts](https://playwright.dev/python/docs/browser-contexts): Tra cứu mô hình cô lập context và lý do tạo môi trường trình duyệt sạch cho từng ca.
- [pytest — Fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html): Đối chiếu phạm vi fixture và teardown khi tổ chức browser dùng chung, context theo hàm và thu hồi tài nguyên.
