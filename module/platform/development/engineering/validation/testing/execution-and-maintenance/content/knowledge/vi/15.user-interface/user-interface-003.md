# Quản lý selector bền vững và tránh phụ thuộc bố cục ngẫu nhiên

Trong kiểm thử giao diện tự động, selector (hay locator) là cách test tìm một phần tử để đọc trạng thái hoặc thực hiện thao tác. Một selector tốt giúp test mô tả đúng hành vi người dùng cần kiểm tra. Một selector yếu có thể khiến test thất bại chỉ vì nhóm thiết kế đổi thứ tự cột, thêm một thẻ bao, đổi tên class CSS hoặc điều chỉnh khoảng cách giữa các thành phần.

Giao diện thường thay đổi theo nội dung, kích thước màn hình, dữ liệu, ngôn ngữ, trạng thái đăng nhập và cách trình duyệt bố trí phần tử. Vì vậy, test không nên phụ thuộc vào vị trí tình cờ của một nút hoặc đường dẫn DOM dài. Hãy định vị phần tử bằng vai trò và tên có thể truy cập, nhãn biểu mẫu, nội dung có ý nghĩa hoặc một thuộc tính kiểm thử ổn định được nhóm thống nhất.

Mục tiêu không phải làm selector khớp bằng mọi giá. Selector cần chỉ đúng phần tử, phản ánh ý định của test và đủ ổn định trước những thay đổi giao diện không làm đổi hành vi. Khi giao diện thay đổi thực sự, test nên phát hiện sự thay đổi đó thay vì che giấu nó.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích vì sao selector theo vị trí hoặc cấu trúc DOM thường dễ vỡ.
- Chọn locator theo role, accessible name, label, text hoặc test ID phù hợp với mục tiêu.
- Thiết kế thuộc tính data-testid/data-cy có quy ước và ổn định.
- Giới hạn phạm vi tìm kiếm để xử lý nút hoặc trường lặp.
- Kiểm tra locator có khớp đúng một phần tử và có thể thao tác được.
- Tránh phụ thuộc vào class CSS sinh tự động, XPath tuyệt đối và chỉ số phần tử.
- Chờ trạng thái giao diện theo điều kiện thay vì dùng sleep cố định.
- Tổ chức locator trong Page Object hoặc component object để dễ bảo trì.
- Điều tra lỗi selector trong CI mà không làm test mất khả năng phát hiện lỗi giao diện.

## 1. Selector là một phần của hợp đồng kiểm thử

Selector nối test với giao diện. Nó có thể dựa trên nhiều loại thông tin:

- **Ngữ nghĩa:** vai trò như button, link, textbox, checkbox hoặc heading.
- **Tên có thể truy cập:** tên mà công nghệ hỗ trợ đọc màn hình và người dùng có thể nhận biết.
- **Nhãn biểu mẫu:** label gắn với input, select hoặc control.
- **Nội dung hiển thị:** văn bản của nút, tiêu đề, thông báo hoặc liên kết.
- **Thuộc tính ổn định:** id, name hoặc thuộc tính dành riêng cho test.
- **Cấu trúc DOM:** quan hệ cha-con, thứ tự anh em hoặc đường dẫn XPath.
- **Vị trí hiển thị:** tọa độ, thứ tự hàng/cột hoặc khoảng cách trên màn hình.

Các loại thông tin này có mức ổn định và ý nghĩa khác nhau. Role và accessible name mô tả cách người dùng tương tác. Test ID thể hiện một hợp đồng kỹ thuật giữa giao diện và bộ kiểm thử. Cấu trúc DOM và vị trí thường phản ánh chi tiết triển khai, dễ thay đổi khi thiết kế lại.

Một locator nên trả lời được câu hỏi: “Test đang tìm phần tử nào và vì sao phần tử đó là mục tiêu?” Nếu chỉ có thể giải thích rằng phần tử này là div thứ tư trong một vùng lồng nhiều cấp, locator có thể đang phụ thuộc vào bố cục thay vì hành vi.

### 1.1. Phân biệt selector và locator

Trong một số framework, selector là chuỗi truy vấn CSS hoặc XPath; locator là đối tượng truy vấn có thể đánh giá lại khi DOM thay đổi và thường tích hợp cơ chế chờ. Tên gọi khác nhau giữa công cụ, nhưng mục tiêu chung là xác định phần tử.

Ví dụ:

~~~css
button[data-testid="save-changes"]
~~~

Đây là CSS selector dựa trên test ID. Trong Playwright, có thể viết:

~~~javascript
page.getByTestId("save-changes")
~~~

Locator theo ngữ nghĩa:

~~~javascript
page.getByRole("button", { name: "Save changes" })
~~~

Cách thứ hai mô tả mục tiêu theo vai trò và tên người dùng nhận biết. Cách thứ nhất hữu ích khi giao diện không có tên ngữ nghĩa đủ ổn định hoặc test cần một điểm móc kỹ thuật riêng.

### 1.2. Selector cần ổn định theo mục đích

Không có một loại selector tốt nhất cho mọi trường hợp. Hãy chọn theo hợp đồng cần xác minh:

- Test kiểm tra người dùng có thể tìm và bấm nút lưu: ưu tiên button role và accessible name.
- Test nhập địa chỉ email: ưu tiên label gắn với trường.
- Test cần chọn một hàng đơn hàng cụ thể: tìm hàng theo mã đơn hoặc test ID ổn định, rồi scope nút bên trong hàng đó.
- Test kiểm tra một thành phần kỹ thuật không có biểu diễn ngữ nghĩa: dùng test ID có chủ đích.
- Test xác minh thứ tự các mục: locator có thể tìm từng mục theo định danh, sau đó assertion kiểm tra thứ tự theo hợp đồng.

## 2. Thứ tự ưu tiên khi chọn locator

Một quy ước thực tế có thể ưu tiên theo thứ tự sau:

| Ưu tiên | Loại locator | Khi phù hợp | Điểm cần lưu ý |
|---|---|---|---|
| 1 | Role và accessible name | Nút, link, heading, dialog, menu, textbox và control có ngữ nghĩa | Cần tên rõ ràng, duy nhất trong phạm vi |
| 2 | Label hoặc label text | Trường nhập liệu và control có nhãn | Nhãn cần được liên kết đúng với control |
| 3 | Text hiển thị | Nội dung hoặc thông báo mà người dùng thực sự nhìn thấy | Dễ bị ảnh hưởng bởi bản địa hóa hoặc thay đổi câu chữ |
| 4 | Test ID ổn định | Thành phần không có locator ngữ nghĩa phù hợp hoặc cần định danh riêng | Phải có quy ước và được giữ ổn định |
| 5 | ID/name/thuộc tính nghiệp vụ ổn định | Trường hoặc thành phần có định danh rõ trong ứng dụng | Chỉ dùng nếu thuộc tính không sinh ngẫu nhiên |
| 6 | CSS/XPath theo cấu trúc | Trường hợp không có lựa chọn tốt hơn | Giữ ngắn, có ý nghĩa và giới hạn phạm vi |
| 7 | Tọa độ hoặc vị trí tương đối | Một số kiểm thử trực quan đặc thù | Không nên dùng để xác định mục tiêu cho test chức năng thông thường |

Thứ tự này là hướng dẫn, không phải luật cứng. Ví dụ, nếu một nút có nhiều bản sao cùng tên “Xóa”, role/name vẫn là locator tốt nhưng cần scope trong hàng tương ứng. Nếu test kiểm tra khả năng truy cập, locator theo role và accessible name đặc biệt có giá trị vì nó xác minh chính semantics mà công nghệ hỗ trợ đọc màn hình sử dụng.

### 2.1. Role và accessible name

Role cho biết phần tử có ý nghĩa gì trong giao diện. Accessible name cho biết người dùng nhận diện phần tử bằng tên nào. Kết hợp hai yếu tố giúp test mô tả tương tác:

~~~javascript
await page.getByRole("button", { name: "Save changes" }).click();
await page.getByRole("link", { name: "View order" }).click();
await expect(page.getByRole("heading", { name: "Order details" })).toBeVisible();
~~~

Nếu một nút không có accessible name, đó có thể là vấn đề accessibility của sản phẩm. Không nên luôn né tránh bằng test ID rồi bỏ qua lỗi ngữ nghĩa. Hãy quyết định test đang xác minh hành vi chức năng hay đang kiểm tra chính khả năng truy cập.

### 2.2. Label cho biểu mẫu

Label ổn định và gần với cách người dùng xác định trường:

~~~javascript
await page.getByLabel("Email address").fill("qa@example.test");
await page.getByLabel("Remember me").check();
~~~

Label cần được liên kết với control bằng thuộc tính for/id, hoặc bằng cách đặt control bên trong label theo HTML hợp lệ. Placeholder có thể giúp người dùng nhập liệu nhưng thường biến mất khi có giá trị và không thay thế label.

### 2.3. Text hiển thị

Text phù hợp khi nội dung chính là mục tiêu kiểm tra:

~~~javascript
await page.getByText("Payment completed", { exact: true }).waitFor();
~~~

Tránh tìm một đoạn văn bản chung như “OK” hoặc “More” nếu trang có nhiều phần tử giống nhau. Cân nhắc scope trong dialog, card hoặc vùng nội dung cụ thể.

Text cũng có thể thay đổi theo ngôn ngữ hoặc nội dung nghiệp vụ. Test cần xác định locale rõ ràng hoặc dùng test ID cho những mục tiêu không phụ thuộc ngôn ngữ. Không nên dùng test ID để thay thế mọi kiểm tra nội dung mà người dùng cần nhìn thấy.

## 3. Thiết kế test ID ổn định

Khi role, label hoặc text không đủ để định vị chính xác, nhóm có thể thêm thuộc tính dành riêng cho kiểm thử, thường là data-testid hoặc data-cy.

Ví dụ HTML:

~~~html
<button type="button" data-testid="save-profile">
  Save profile
</button>

<section data-testid="order-card">
  <span>Order ORD-1042</span>
  <button data-testid="cancel-order">Cancel</button>
</section>
~~~

Test ID không nên mã hóa vị trí như button-3, right-panel-item-2 hoặc first-card. Tên nên mô tả vai trò hoặc hành động ổn định:

- save-profile
- order-card
- cancel-order
- search-results
- checkout-submit

### 3.1. Quy ước đặt tên

Một quy ước tốt nên:

- Dùng chữ thường và dấu gạch ngang hoặc một kiểu thống nhất.
- Mô tả mục đích hoặc thành phần, không mô tả tọa độ.
- Không chứa số thứ tự phụ thuộc dữ liệu hiển thị.
- Không thay đổi theo CSS class, kích thước màn hình hoặc trạng thái ngẫu nhiên.
- Có phạm vi rõ để tránh nhiều thành phần không liên quan dùng chung một ID.
- Được review cùng thay đổi giao diện nếu test đang phụ thuộc vào nó.

Tránh các tên như:

~~~text
div-7
blue-button
left-column
element-2
card-after-banner
~~~

Những tên này mô tả cấu trúc hoặc giao diện hiện tại, không nói rõ thành phần có vai trò gì.

### 3.2. Test ID là hợp đồng giữa UI và test

Khi đã thêm data-testid, nhóm cần coi nó là một điểm tích hợp có chủ đích. Thay đổi hoặc xóa test ID có thể làm test hỏng dù người dùng không nhận thấy khác biệt. Vì vậy:

- Chỉ thêm test ID khi locator theo ngữ nghĩa không đủ hoặc không phù hợp.
- Giữ tên qua các lần refactor CSS và bố cục nếu chức năng không đổi.
- Xóa hoặc đổi tên khi thành phần hoặc ý nghĩa nghiệp vụ thực sự thay đổi.
- Review tác động lên test khi sửa component.
- Tránh tạo test ID ở mọi node DOM nếu không cần.

Không nên dùng thuộc tính test ID như một cơ chế bảo mật. Giá trị này có thể xuất hiện trong HTML gửi đến trình duyệt và không được chứa thông tin bí mật.

### 3.3. Chọn một thuộc tính thống nhất

Playwright mặc định dùng data-testid, nhưng có thể cấu hình thuộc tính khác. Cypress thường được tổ chức dự án dùng data-cy. Điều quan trọng là chọn một quy ước thống nhất và cấu hình rõ trong framework, tránh mỗi trang dùng một loại khác nhau mà không có lý do.

## 4. Những selector dễ vỡ cần tránh

Một selector có thể chạy đúng hôm nay nhưng phụ thuộc vào chi tiết không thuộc hợp đồng. Các dạng thường gây lỗi:

| Selector dễ vỡ | Vì sao dễ hỏng | Hướng thay thế |
|---|---|---|
| div:nth-child(4) | Thêm hoặc đổi thứ tự phần tử làm vị trí thay đổi | Role/name hoặc test ID |
| body > div > main > section > div > button | DOM thêm wrapper là selector sai | Locator theo ngữ nghĩa hoặc scope từ vùng ổn định |
| .css-1a2b3c | Class có thể được build sinh lại | data-testid hoặc thuộc tính ổn định |
| .mt-4.bg-blue-500 | Class mô tả style và có thể đổi khi thiết kế lại | Role/name hoặc test ID |
| //html/body/div[2]/div[1]/button[3] | XPath tuyệt đối phụ thuộc toàn bộ cây DOM | XPath tương đối có ngữ nghĩa hoặc locator khác |
| button[3] | Phụ thuộc vị trí trong danh sách | Tìm theo tên hoặc scope trong container |
| button:nth-of-type(2) | Thêm nút cùng loại làm chỉ số đổi | Định danh nút theo mục đích |
| //button[contains(@class,'active')] | Class trạng thái có thể không ổn định hoặc trùng | Kiểm tra role, name và state phù hợp |

### 4.1. Class CSS sinh tự động

Các framework CSS module, CSS-in-JS hoặc build tool có thể tạo class dạng hash. Class này có thể đổi khi build, đổi thứ tự import hoặc chỉnh style. Tailwind utility class thường ổn định hơn hash trong một số dự án, nhưng vẫn mô tả style và có thể đổi khi thiết kế thay đổi.

Nếu class không phải hợp đồng được nhóm cam kết giữ, đừng dùng nó làm locator chức năng. Class phù hợp hơn cho một số kiểm thử trực quan hoặc kiểm tra style có mục tiêu rõ ràng.

### 4.2. XPath tuyệt đối và đường dẫn DOM dài

XPath như /html/body/div[1]/main/div[2]/button[1] phụ thuộc nhiều cấp DOM và thứ tự. Thêm wrapper cho layout, banner hoặc component mới có thể làm đường dẫn không còn đúng.

Nếu buộc phải dùng XPath, ưu tiên biểu thức ngắn dựa trên thuộc tính có ý nghĩa hoặc quan hệ ngữ nghĩa. Tuy vậy, role, label và test ID thường dễ đọc hơn XPath trong test UI.

### 4.3. Selector theo tọa độ

Click tại x=420, y=280 có thể thất bại khi cửa sổ thay đổi kích thước, font được tải khác thời điểm hoặc banner xuất hiện. Tọa độ có thể phù hợp với kiểm thử canvas, bản đồ hoặc thao tác trực quan mà không có DOM semantics; không nên dùng làm lựa chọn mặc định cho nút và trường HTML thông thường.

## 5. Giới hạn phạm vi để chọn đúng phần tử

Nhiều trang có nhiều nút cùng tên, chẳng hạn mỗi hàng đơn hàng đều có nút “Cancel”. Locator theo role/name có thể khớp nhiều phần tử. Thay vì chọn nút thứ hai, hãy xác định container của bản ghi cần thao tác rồi tìm nút bên trong.

Ví dụ Playwright:

~~~javascript
const orderRow = page
  .getByRole("row")
  .filter({ hasText: "ORD-1042" });

await orderRow
  .getByRole("button", { name: "Cancel" })
  .click();
~~~

Nếu bảng dùng cấu trúc card thay vì table:

~~~javascript
const orderCard = page
  .getByTestId("order-card")
  .filter({ hasText: "ORD-1042" });

await orderCard
  .getByRole("button", { name: "Cancel" })
  .click();
~~~

Container xác định theo dữ liệu nghiệp vụ; nút bên trong xác định theo ngữ nghĩa. Cách này bền hơn việc tìm nút thứ ba trong toàn trang.

### 5.1. Kiểm tra tính duy nhất

Locator dùng cho thao tác cần xác định đúng phần tử. Với Playwright, các thao tác như click thường yêu cầu locator khớp đúng một phần tử và báo lỗi nếu có nhiều kết quả. Có thể kiểm tra count khi điều tra:

~~~javascript
const saveButton = page.getByRole("button", { name: "Save" });
await expect(saveButton).toHaveCount(1);
await saveButton.click();
~~~

Nếu có nhiều phần tử cùng tên, hãy scope hoặc làm tên rõ hơn. Tránh dùng first(), last() hoặc nth() chỉ để bỏ qua lỗi locator mơ hồ. Chỉ dùng chỉ số khi vị trí thực sự thuộc hợp đồng, chẳng hạn kiểm tra thứ tự các tab.

### 5.2. Dùng container có ý nghĩa

Container nên biểu đạt một vùng nghiệp vụ hoặc thành phần có vai trò rõ:

- Dialog xác nhận xóa.
- Card sản phẩm.
- Row đơn hàng.
- Form địa chỉ giao hàng.
- Menu tài khoản.

Không nên scope qua một chuỗi wrapper thuần layout như div > div > div. Nếu container không có ngữ nghĩa hoặc thuộc tính ổn định, thêm test ID vào đúng component có trách nhiệm.

## 6. Dữ liệu động, danh sách và bố cục ngẫu nhiên

Nội dung và bố cục có thể thay đổi theo từng lần chạy. Ví dụ danh sách sản phẩm được sắp xếp theo mức độ liên quan, quảng cáo được chèn vào, thẻ được phân trang hoặc card đổi vị trí theo kích thước màn hình.

Test cần phân biệt:

- Thứ tự có phải quy tắc nghiệp vụ không?
- Thành phần có thể xuất hiện hoặc biến mất theo dữ liệu không?
- Locator có định danh bản ghi theo khóa ổn định không?
- Test có đang giả định phần tử luôn ở vị trí cố định không?

Nếu danh sách không cam kết thứ tự, tìm item bằng ID hoặc nội dung nghiệp vụ. Nếu thứ tự là chức năng, assertion phải kiểm tra đúng thứ tự được quy định.

### 6.1. Không dùng chỉ số để chọn bản ghi nghiệp vụ

Ví dụ yếu:

~~~javascript
await page.getByTestId("order-row").nth(2).click();
~~~

Ví dụ tốt hơn:

~~~javascript
const targetOrder = page
  .getByTestId("order-row")
  .filter({ hasText: "ORD-1042" });

await targetOrder.click();
~~~

Ví dụ trên giả định container hàng có thể click. Nếu hành động nằm ở nút trong hàng, hãy tìm nút bên trong container.

### 6.2. Nội dung ngẫu nhiên và thời gian

Không tìm một thông báo chứa timestamp hoặc mã ngẫu nhiên bằng chuỗi cố định nếu test không kiểm tra chính giá trị đó. Hãy trích xuất giá trị, kiểm tra định dạng hoặc xác minh trạng thái theo một tiêu chí rõ.

Nếu test cần một bản ghi cụ thể, tạo dữ liệu với mã duy nhất do test kiểm soát. Không dựa vào bản ghi mới nhất trong môi trường dùng chung nếu query hoặc UI không có thứ tự xác định.

### 6.3. Responsive layout

Một phần tử có thể xuất hiện ở menu desktop hoặc menu mobile tùy viewport. Tránh chọn bằng vị trí hoặc selector phụ thuộc một nhánh DOM cụ thể nếu sản phẩm có hai cách trình bày hợp lệ.

Đặt viewport rõ ràng cho test và chọn locator theo semantics của trạng thái đang hiển thị. Nếu cả hai phiên bản cùng tồn tại trong DOM nhưng một phiên bản bị ẩn, locator cần xác minh visibility và chọn đúng vùng đang hoạt động.

### 6.4. Virtualized list

Danh sách ảo hóa chỉ render một phần item vào DOM. Item ở ngoài vùng cuộn có thể chưa tồn tại trong DOM, dù nó có trong dữ liệu. Không nên tăng timeout vô hạn để chờ một node chưa được render.

Hãy cuộn container hoặc dùng chức năng tìm kiếm/phân trang của giao diện để đưa bản ghi mục tiêu vào vùng render, rồi tìm theo ID hoặc test ID của bản ghi. Test cần phản ánh hành vi người dùng có thể thực hiện.

## 7. Chờ trạng thái giao diện thay vì chờ thời gian cố định

Một selector ổn định vẫn có thể thất bại nếu test thao tác trước khi phần tử sẵn sàng. UI có thể render bất đồng bộ, tải dữ liệu, chuyển trạng thái hoặc chờ animation.

Không nên dùng sleep cố định như cách chính để đồng bộ:

~~~javascript
await page.waitForTimeout(3000);
await page.getByRole("button", { name: "Save" }).click();
~~~

Máy nhanh sẽ chờ thừa; máy chậm vẫn có thể chưa sẵn sàng sau ba giây. Thay vào đó, chờ trạng thái cụ thể:

~~~javascript
const saveButton = page.getByRole("button", { name: "Save" });
await expect(saveButton).toBeVisible();
await expect(saveButton).toBeEnabled();
await saveButton.click();

await expect(
  page.getByRole("status")
).toHaveText("Changes saved");
~~~

Playwright tự chờ một số điều kiện khả dụng trước action và assertion của nó có cơ chế retry. Dù vậy, test vẫn nên chờ trạng thái nghiệp vụ có ý nghĩa như dialog đóng, thông báo xuất hiện hoặc dữ liệu được cập nhật.

### 7.1. Chờ đúng điều kiện

Tùy mục tiêu, có thể chờ:

- Phần tử hiển thị.
- Phần tử được bật.
- Dialog xuất hiện hoặc biến mất.
- Loading indicator biến mất.
- Nội dung trạng thái được cập nhật.
- URL chuyển đến trang đích.
- Một response cụ thể hoàn tất nếu response đó là điều kiện của hành vi.

Không nên chờ network idle một cách máy móc trên trang có polling, analytics hoặc kết nối dài hạn. Hãy chờ điều kiện liên quan trực tiếp đến hành động đang kiểm tra.

### 7.2. Selenium explicit wait

Với Selenium, dùng WebDriverWait và expected condition thay cho Thread.sleep:

~~~java
By saveButton = By.cssSelector("[data-testid='save-profile']");

WebElement button = new WebDriverWait(driver, Duration.ofSeconds(10))
    .until(ExpectedConditions.elementToBeClickable(saveButton));

button.click();
~~~

Thời hạn chờ nên phản ánh SLA và đặc điểm môi trường. Nếu timeout, lưu screenshot, DOM snapshot hoặc log cần thiết để điều tra. Không tăng timeout vô hạn để che một selector sai hoặc trạng thái giao diện không bao giờ đạt.

### 7.3. Cypress retry

Cypress tự retry các query và assertion trong command chain cho đến khi đạt điều kiện hoặc timeout. Ví dụ:

~~~javascript
cy.get('[data-cy="save-profile"]')
  .should("be.visible")
  .and("be.enabled")
  .click();

cy.get('[role="status"]')
  .should("contain.text", "Changes saved");
~~~

Tránh chèn cy.wait(3000) khi có thể chờ trạng thái giao diện hoặc response có ý nghĩa. Nếu phải chờ network request, alias request cụ thể và xác minh response cùng trạng thái UI sau đó.

## 8. Ví dụ selector trong các framework phổ biến

### 8.1. Playwright

Playwright hỗ trợ locator theo role, label, placeholder, text, test ID, CSS và XPath. Nên ưu tiên locator theo ngữ nghĩa:

~~~javascript
await page.getByLabel("Email address").fill("qa@example.test");
await page.getByRole("button", { name: "Continue" }).click();
await expect(page.getByRole("heading", { name: "Review order" }))
  .toBeVisible();
~~~

Khi cần test ID:

~~~javascript
await page.getByTestId("checkout-submit").click();
~~~

Nếu dự án dùng thuộc tính data-cy:

~~~javascript
// playwright.config.js
export default defineConfig({
  use: {
    testIdAttribute: "data-cy"
  }
});
~~~

Tên cấu hình cần được đặt trong Playwright config của dự án. Sau khi đổi testIdAttribute, getByTestId sẽ tìm theo thuộc tính đã cấu hình.

### 8.2. Selenium WebDriver

Selenium thường dùng By.id, By.name, By.cssSelector, By.xpath hoặc các locator tương ứng:

~~~java
By email = By.id("email");
By save = By.cssSelector("[data-testid='save-profile']");

driver.findElement(email).sendKeys("qa@example.test");

new WebDriverWait(driver, Duration.ofSeconds(10))
    .until(ExpectedConditions.elementToBeClickable(save))
    .click();
~~~

Nếu dùng XPath, nên dựa trên thuộc tính ổn định hoặc text có ý nghĩa:

~~~java
By save = By.xpath("//button[@data-testid='save-profile']");
~~~

Tránh XPath tuyệt đối dựa trên chỉ số. Selenium không cung cấp API getByRole giống Playwright trong core WebDriver; nếu cần kiểm tra accessibility semantics, có thể dùng thư viện hoặc công cụ accessibility chuyên biệt.

### 8.3. Cypress

Cypress có thể dùng data-cy hoặc tích hợp Cypress Testing Library để truy vấn theo role và label:

~~~javascript
cy.get('[data-cy="save-profile"]').click();
~~~

Với Cypress Testing Library:

~~~javascript
cy.findByRole("button", { name: "Save profile" }).click();
cy.findByLabelText("Email address").type("qa@example.test");
~~~

Nếu dự án dùng Testing Library, các locator ngữ nghĩa giúp test gần với cách người dùng tương tác. Nếu không, data-cy là một điểm móc rõ ràng và dễ duy trì.

## 9. Tổ chức locator bằng Page Object và component object

Khi nhiều test cùng dùng một trang hoặc component, nên gom locator và hành vi liên quan vào một lớp hoặc module có trách nhiệm rõ. Điều này giúp đổi locator ở một nơi khi giao diện thay đổi.

Ví dụ Page Object với Playwright:

~~~javascript
export class ProfilePage {
  constructor(page) {
    this.page = page;
    this.emailInput = page.getByLabel("Email address");
    this.saveButton = page.getByRole("button", { name: "Save profile" });
    this.statusMessage = page.getByRole("status");
  }

  async updateEmail(email) {
    await this.emailInput.fill(email);
    await this.saveButton.click();
  }
}
~~~

Test tập trung vào kịch bản:

~~~javascript
const profile = new ProfilePage(page);
await profile.updateEmail("qa@example.test");
await expect(profile.statusMessage).toHaveText("Profile updated");
~~~

### 9.1. Page Object không nên che giấu ý nghĩa

Page Object hữu ích khi nó thể hiện hành vi người dùng như updateEmail, submitOrder hoặc openSettings. Tránh tạo một lớp wrapper chỉ chuyển tiếp mọi locator hoặc một helper tổng quát khiến test khó biết đang tương tác với phần tử nào.

Locator dùng chung nên được đặt gần component sở hữu nó. Nếu nút Cancel thuộc từng OrderRow, component object của OrderRow có thể cung cấp hành vi cancel thay vì trang có một locator toàn cục mơ hồ.

### 9.2. Tránh selector lặp rải rác

Khi locator được lặp ở nhiều test, thay đổi giao diện có thể yêu cầu sửa nhiều nơi và dễ bỏ sót. Tập trung locator ổn định vào Page Object hoặc component object giúp kiểm soát. Tuy nhiên, đừng tạo abstraction quá sớm cho locator chỉ dùng một lần và không có hành vi dùng chung.

## 10. Accessibility và độ bền của locator

Locator theo role và accessible name khuyến khích giao diện có semantics đúng. Ví dụ, phần tử trông giống nút nhưng chỉ là div có click handler có thể không được nhận diện là button và không hỗ trợ bàn phím đúng cách.

Test dùng:

~~~javascript
page.getByRole("button", { name: "Submit order" })
~~~

có thể phát hiện việc nút bị mất role hoặc accessible name. Đây là lợi ích bổ sung của locator ngữ nghĩa.

Tuy nhiên, không phải mọi test đều phải dùng role. Một thành phần kỹ thuật không có semantics tương ứng có thể cần test ID. Hãy tránh thêm role giả chỉ để test tìm thấy phần tử; semantics phải phản ánh chức năng thực tế.

### 10.1. Tên accessible có thể thay đổi theo locale

Nếu test chạy nhiều ngôn ngữ, accessible name có thể được bản địa hóa. Có hai cách:

- Cố định locale của test khi mục tiêu là kiểm tra một luồng cụ thể.
- Chạy test theo từng locale khi mục tiêu là xác minh bản địa hóa.

Test ID có thể giúp tìm đúng thành phần không phụ thuộc ngôn ngữ, nhưng test vẫn cần xác minh nội dung đã được dịch đúng ở những trường hợp cần thiết.

### 10.2. Không dùng test ID để che lỗi accessibility

Nếu button thiếu accessible name, việc thêm data-testid giúp test thao tác nhưng không sửa vấn đề với người dùng công nghệ hỗ trợ. Hãy có test hoặc kiểm tra accessibility riêng để bảo đảm semantics của giao diện đúng.

## 11. Component phức tạp: iframe, shadow DOM và menu

Một số thành phần không nằm trong cây DOM thông thường hoặc chỉ xuất hiện sau tương tác.

### 11.1. iframe

Nội dung bên trong iframe có document riêng. Locator ở trang cha không tự tìm phần tử bên trong frame. Với Playwright, dùng frameLocator:

~~~javascript
const paymentFrame = page.frameLocator('iframe[title="Secure payment"]');
await paymentFrame.getByLabel("Card number").fill("4111111111111111");
~~~

Với Selenium, cần chuyển context bằng switchTo().frame(...) rồi mới tìm phần tử. Sau thao tác, quay lại defaultContent khi cần.

Iframe nên có title hoặc định danh ổn định. Tránh chọn iframe theo chỉ số nếu trang có nhiều frame.

### 11.2. Shadow DOM

Web component có thể dùng shadow root. Playwright locator thông thường hỗ trợ xuyên qua open shadow DOM trong nhiều trường hợp; XPath không xuyên qua shadow root. Closed shadow root có giới hạn truy cập khác và cần kiểm thử qua API công khai hoặc giao diện bên ngoài.

Với Selenium, có thể truy cập shadowRoot qua API phù hợp của WebDriver rồi tìm phần tử bên trong. Không nên phụ thuộc vào chi tiết nội bộ của component nếu có thể kiểm tra qua role, label hoặc API tương tác công khai.

### 11.3. Menu và popover

Menu thường chỉ được render sau khi mở. Trình tự nên là:

1. Tìm nút mở menu bằng role/name.
2. Click nút.
3. Chờ menu hoặc menuitem xuất hiện.
4. Tìm item theo tên bên trong menu.
5. Thực hiện thao tác và xác minh menu đóng hoặc trạng thái đổi.

Không tìm menuitem bằng selector vị trí khi menu có thể thay đổi theo quyền hoặc cấu hình.

## 12. Chẩn đoán khi locator không tìm thấy phần tử

Khi selector thất bại, đừng vội thêm sleep hoặc tăng timeout. Hãy xác định nguyên nhân:

1. **Locator không còn đúng:** tên, label hoặc test ID đã đổi.
2. **Phần tử chưa được render:** dữ liệu hoặc component chưa tải xong.
3. **Phần tử chưa hiển thị:** đang ở tab khác, menu chưa mở hoặc viewport không đúng.
4. **Có nhiều phần tử trùng:** locator thiếu scope.
5. **Phần tử nằm trong iframe/shadow DOM:** test đang tìm ở sai context.
6. **Dữ liệu không tồn tại:** fixture hoặc API tạo dữ liệu thất bại.
7. **Phần tử bị thay thế:** framework render lại node sau khi test giữ một WebElement cũ.
8. **Test chạy song song:** dữ liệu hoặc trạng thái dùng chung bị thay đổi bởi test khác.

Nên thu thập:

- Screenshot tại thời điểm lỗi.
- DOM snapshot hoặc HTML liên quan.
- URL, viewport và locale.
- Locator đã dùng và số phần tử khớp.
- Console log và network request liên quan.
- Dữ liệu fixture và trạng thái backend.
- Trace hoặc video nếu framework hỗ trợ.

Nếu locator khớp nhiều phần tử, hãy scope theo container nghiệp vụ. Nếu không khớp phần tử nào, xác minh DOM và dữ liệu trước khi sửa selector.

## 13. Quy trình thiết kế và review selector

Có thể dùng quy trình sau cho mỗi test mới:

1. Xác định hành vi người dùng cần kiểm tra.
2. Xác định phần tử mục tiêu và ngữ nghĩa của nó.
3. Chọn role/name, label hoặc text nếu phù hợp.
4. Nếu cần định danh kỹ thuật, đề xuất test ID có tên ổn định.
5. Xác định container để scope khi có phần tử lặp.
6. Kiểm tra locator có khớp đúng một phần tử.
7. Chờ trạng thái hiển thị và tương tác được bằng điều kiện cụ thể.
8. Thực hiện thao tác rồi xác minh kết quả nghiệp vụ.
9. Chạy test ở viewport và dữ liệu được kiểm soát.
10. Review xem selector có phụ thuộc vào class style, chỉ số hoặc cấu trúc DOM không cần thiết không.

Sơ đồ quyết định:

~~~mermaid
flowchart TD
    A["Xác định phần tử cần thao tác"] --> B{"Có role và accessible name phù hợp?"}
    B -->|Có| C["Dùng locator theo role/name"]
    B -->|Không| D{"Có label hoặc text ổn định?"}
    D -->|Có| E["Dùng locator theo label/text"]
    D -->|Không| F{"Có test ID ổn định?"}
    F -->|Có| G["Dùng test ID"]
    F -->|Không| H["Thêm thuộc tính test có chủ đích"]
    C --> I{"Locator duy nhất trong phạm vi?"}
    E --> I
    G --> I
    H --> I
    I -->|Không| J["Scope trong container có ý nghĩa"]
    J --> I
    I -->|Có| K["Chờ trạng thái phù hợp và tương tác"]
~~~

## 14. Những sai lầm thường gặp

- **Chọn phần tử bằng nth-child hoặc nth():** test gắn với thứ tự tình cờ thay vì danh tính phần tử.
- **Dùng class CSS sinh tự động:** build hoặc refactor style làm locator đổi.
- **Dùng XPath tuyệt đối:** thêm wrapper hoặc thay đổi DOM làm test hỏng.
- **Dùng text quá chung:** nhiều phần tử cùng tên khiến locator mơ hồ.
- **Dùng placeholder thay label:** placeholder có thể biến mất và không thay thế nhãn truy cập.
- **Thêm test ID cho mọi node:** tạo nhiều hợp đồng kỹ thuật không cần thiết.
- **Dùng test ID để né lỗi accessibility:** test thao tác được nhưng giao diện vẫn thiếu semantics.
- **Scope theo wrapper layout:** thay đổi bố cục làm đường dẫn không còn đúng.
- **Click theo tọa độ:** phụ thuộc viewport, font, animation và vị trí banner.
- **Dùng sleep cố định:** làm test chậm và vẫn không bảo đảm trạng thái đã sẵn sàng.
- **Chọn phần tử đầu tiên để bỏ qua locator trùng:** che vấn đề mơ hồ thay vì giải quyết.
- **Sort hoặc lọc kết quả trong test để che sai lệch sản phẩm:** làm mất khả năng phát hiện lỗi nếu thứ tự hoặc nội dung là hợp đồng.
- **Dùng dữ liệu chung giữa test:** test khác có thể thay đổi hoặc xóa phần tử mục tiêu.
- **Giữ WebElement cũ sau khi DOM render lại:** phần tử có thể stale dù selector vẫn hợp lệ.

## Checklist quản lý selector bền vững

- [ ] Locator phản ánh hành vi hoặc ý định kiểm thử.
- [ ] Role và accessible name được ưu tiên cho phần tử tương tác phù hợp.
- [ ] Form control có label liên kết đúng.
- [ ] Text locator chỉ dùng khi nội dung thực sự là mục tiêu.
- [ ] Test ID có quy ước tên và không phụ thuộc vị trí/style.
- [ ] Không dùng class CSS sinh tự động làm locator chức năng.
- [ ] Không dùng XPath tuyệt đối hoặc chuỗi DOM lồng dài.
- [ ] Không dựa vào index trừ khi thứ tự là hợp đồng cần kiểm tra.
- [ ] Locator được scope trong container nghiệp vụ khi có phần tử lặp.
- [ ] Locator khớp đúng phần tử cần thao tác.
- [ ] Viewport, locale và dữ liệu test được kiểm soát.
- [ ] Dynamic list và virtualized list được định vị theo khóa nghiệp vụ.
- [ ] Pagination hoặc sort được kiểm tra theo hợp đồng thực tế.
- [ ] Test chờ trạng thái UI cụ thể thay vì sleep cố định.
- [ ] Iframe và shadow DOM được xử lý đúng context.
- [ ] Screenshot, DOM snapshot và trace được lưu khi cần điều tra.
- [ ] Page Object/component object tập trung locator dùng chung mà không che giấu ý nghĩa.
- [ ] Test ID không thay thế kiểm tra accessibility.

## Kết luận

Selector bền vững dựa trên ngữ nghĩa, nhãn và định danh có chủ đích thay vì vị trí hoặc cấu trúc DOM tình cờ. Ưu tiên role/accessibility name, label và text phù hợp; dùng test ID ổn định khi cần điểm móc kỹ thuật; scope trong container có ý nghĩa để phân biệt phần tử lặp. Kết hợp locator duy nhất, dữ liệu kiểm soát và chờ trạng thái cụ thể sẽ giảm flaky test khi CSS, thứ tự hiển thị hoặc bố cục thay đổi, đồng thời vẫn giữ khả năng phát hiện những thay đổi thực sự ảnh hưởng đến người dùng.
