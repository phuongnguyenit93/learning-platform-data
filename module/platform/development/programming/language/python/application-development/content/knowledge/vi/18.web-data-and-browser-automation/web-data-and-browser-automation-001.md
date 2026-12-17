# Chọn API chính thức, HTML tĩnh hoặc Playwright theo đầu vào, độ ổn định và chi phí tích hợp

> **Trọng tâm bài học:** Chọn kênh đọc dữ liệu từ hợp đồng đầu vào, quyền sử dụng và yêu cầu đầu ra, thay vì từ công cụ quen tay. **Nguyên tắc cốt lõi:** Loại mọi phương án không đạt quyền, ngữ nghĩa hoặc tính đầy đủ trước khi so sánh độ ổn định và tổng chi phí; chỉ thêm trình duyệt khi cần thực thi hoặc kiểm thử giao diện thật sự.

## Mục tiêu học tập

- Phân biệt dữ liệu từ API chính thức, HTML ban đầu và DOM sau tương tác bằng bằng chứng từ đầu vào được cấp.
- Lập hợp đồng đầu ra gồm trường bắt buộc, đơn vị, định danh, độ mới và điều kiện hoàn tất cho một lần nhập.
- Chọn hoặc loại một phương án tích hợp dựa trên quyền, hợp đồng dữ liệu, độ ổn định và chi phí vòng đời.
- Kiểm chứng ba adapter trên fixture cục bộ bằng cùng mô hình `Product`, đồng thời nhận diện lỗi thiếu trường, sai kiểu và UI chưa sẵn sàng.
- Thiết kế cách báo lỗi, kiểm tra tính đầy đủ và công bố dữ liệu để không biến bản nhập dở thành kết quả thành công.

Một ứng dụng Python cần lấy danh mục từ hệ thống khác có thể nhận JSON qua API, đọc dữ liệu trong HTML hoặc dùng trình duyệt để hiển thị trang rồi đọc kết quả. Ba cách này không chỉ khác thư viện. Chúng phụ thuộc vào những hợp đồng khác nhau: hợp đồng dữ liệu của API, cấu trúc tài liệu HTML và hành vi giao diện người dùng.

Trong chương **Dữ liệu web và trình duyệt**, bài này tập trung vào quyết định chọn cách tích hợp. Mục tiêu là đưa dữ liệu đáng tin cậy vào công cụ dòng lệnh, cơ sở dữ liệu, API nội bộ hoặc tác vụ nền của ứng dụng Python mà không gánh thêm chi phí trình duyệt khi không cần thiết.

Nguyên tắc làm việc là: xác định quyền sử dụng và dữ liệu cần có trước; loại phương án không đáp ứng yêu cầu; sau đó chọn phương án đơn giản, ổn định và có tổng chi phí phù hợp trong các phương án còn lại. “Luôn dùng API” và “trang có JavaScript thì phải dùng Playwright” đều quá đơn giản để làm quy tắc thiết kế.

## 1. Xác định đầu vào và hợp đồng đầu ra

### Bắt đầu từ nhu cầu dữ liệu

“Lấy dữ liệu trên trang” chưa phải yêu cầu đủ rõ. Ví dụ, ứng dụng cần danh mục gồm `sku`, tên và giá VND. Trước khi chọn công cụ, cần trả lời:

| Câu hỏi | Ảnh hưởng đến lựa chọn |
|---|---|
| Được phép lấy những dữ liệu nào, bằng kênh nào? | Là điều kiện bắt buộc, không phải tiêu chí có thể bù bằng tốc độ |
| Cần những trường nào và ý nghĩa của từng trường là gì? | Giá niêm yết khác giá sau ưu đãi; tồn kho tổng khác tồn kho theo chi nhánh |
| Có khóa định danh ổn định không? | Quyết định khả năng cập nhật, phát hiện trùng và đối chiếu nguồn |
| Cần ảnh chụp tại thời điểm nào, được cũ tối đa bao lâu? | Một API xuất dữ liệu theo ngày có thể không đáp ứng yêu cầu cập nhật theo giờ |
| Lấy một bản ghi, một trang hay toàn bộ tập dữ liệu? | Phải xét phân trang, giới hạn xuất và tính nhất quán giữa các trang |
| Chạy một lần hay lặp lại trong nhiều tháng? | Chi phí bảo trì có thể lớn hơn thời gian viết đoạn mã ban đầu |
| Đầu vào đã có là gì? | Tệp JSON được cấp, bản HTML lưu sẵn và URL giao diện là ba đầu vào khác nhau |
| Khi nguồn lỗi, ứng dụng được chờ, dùng dữ liệu cũ hay phải dừng? | Quyết định thời hạn tác vụ, lưu bộ nhớ đệm và cách báo trạng thái |

Hợp đồng đầu ra ví dụ:

```text
Product:
  sku: chuỗi không rỗng, duy nhất trong một lần nhập
  name: chuỗi không rỗng
  price_vnd: số nguyên không âm, đơn vị VND

Thông tin của lần nhập:
  source_kind: official_api | static_html | browser_ui
  source_ref: định danh nguồn được phép sử dụng
  fetched_at: thời điểm ứng dụng nhận dữ liệu
  source_updated_at: thời điểm nguồn cập nhật, nếu nguồn có cung cấp
  complete: đã nhận đủ phạm vi yêu cầu hay chưa
```

`fetched_at` không chứng minh dữ liệu mới. Nhận một tệp cũ vào sáng nay chỉ cho biết thời điểm nhận. Nếu nguồn không cung cấp thời điểm cập nhật, ghi nhận điều đó thay vì tự gán thời điểm tải cho `source_updated_at`.

### Quyền truy cập là cửa kiểm tra đầu tiên

Chỉ sử dụng API có quyền truy cập, dữ liệu được cấp hoặc nội dung được phép thu thập cho mục đích đã xác định. Việc xem được một trang không tự động xác nhận quyền lấy hàng loạt hay lưu giữ mọi trường trên trang. Chính sách công bố và `robots.txt` là thông tin cần xem xét, không thay thế cho quyền sử dụng dữ liệu.

Nếu gặp yêu cầu đăng nhập ngoài phạm vi đã được cấp, CAPTCHA, giới hạn truy cập hoặc thông báo từ chối, dừng nhánh tích hợp đó và làm rõ quyền hoặc xin kênh xuất dữ liệu phù hợp. Không đổi địa chỉ mạng, giả danh trình duyệt hay chuyển công cụ để né giới hạn. Một phương án kỹ thuật khả thi nhưng không được phép phải bị loại khỏi bảng lựa chọn.

Các ví dụ mã trong bài chỉ dùng chuỗi JSON, HTML và giao diện giả lập nằm ngay trong chương trình. Chúng không gọi hoặc tự động hóa website của bên thứ ba.

## 2. Ba cách tiếp cận thực sự đọc thứ gì?

### API chính thức: đọc hợp đồng dữ liệu

API chính thức là giao diện được đơn vị cung cấp công bố hoặc cấp riêng để tích hợp, kèm phạm vi sử dụng. JSON thường gặp, nhưng API cũng có thể trả XML, CSV hoặc định dạng khác. Định dạng JSON tự nó không chứng minh một đường dẫn là API chính thức.

Ưu điểm quan trọng không chỉ là dễ phân tích. Một API phù hợp có thể có khóa định danh, trường có kiểu rõ ràng, phân trang, phiên bản và thông báo thay đổi. Tuy nhiên, cần kiểm tra những cam kết đó trong tài liệu hoặc thỏa thuận thực tế. Không được mặc định mọi API đều ổn định, miễn phí hoặc đầy đủ.

Chọn API khi nó cung cấp đúng dữ liệu, đúng độ mới, đủ hạn mức và quyền sử dụng, với mức tích hợp chấp nhận được. Đọc kỹ các điểm sau:

- Phạm vi tài khoản hoặc tổ chức mà kết quả thuộc về.
- Đơn vị tiền tệ, múi giờ, ý nghĩa của giá trị rỗng và trường bị thiếu.
- Cách phân trang và dấu hiệu hết dữ liệu.
- Khả năng đọc tăng dần, xuất bản đầy đủ và thời điểm cập nhật.
- Chính sách phiên bản, ngừng hỗ trợ và giới hạn gọi.

Một ứng dụng trên trình duyệt có thể gọi các đường dẫn JSON nội bộ, nhưng nhìn thấy chúng không biến chúng thành giao diện được hỗ trợ cho khách tích hợp. Không tự chuyển từ giao diện sang đường dẫn nội bộ chưa được cấp quyền.

### HTML tĩnh: đọc tài liệu đã nhận

Ở đây, “HTML tĩnh” nghĩa là những trường cần lấy đã tồn tại trong tài liệu HTML nhận được, trước khi chạy JavaScript. Nguồn có thể là tệp HTML được cấp hoặc phản hồi HTTP được phép đọc. Nó không nhất thiết đến từ một website hoàn toàn không có JavaScript.

Một trang có biểu đồ tương tác vẫn có thể chứa sẵn tên và giá trong HTML ban đầu. Nếu bài toán chỉ cần tên và giá, trình phân tích HTML có thể đủ. Ngược lại, trang chỉ có một vùng rỗng và mã JavaScript dựng danh sách sau đó thì việc phân tích HTML ban đầu không tạo ra các bản ghi còn thiếu.

Ưu điểm là không cần vòng đời trình duyệt, bộ máy JavaScript hoặc chờ tương tác. Đổi lại, cấu trúc HTML có thể thay theo thiết kế giao diện. Cần phân biệt phần tử dữ liệu với banner, bản ghi ẩn, mẫu giao diện và nội dung quảng cáo. Không dùng biểu thức chính quy như một trình phân tích HTML tổng quát.

Với fixture nhỏ, có thể dùng `HTMLParser` trong thư viện chuẩn. Nó gọi các phương thức xử lý khi gặp thẻ và dữ liệu trong tài liệu; không thực thi JavaScript. Xem [tài liệu `html.parser` của Python](https://docs.python.org/3/library/html.parser.html).

### Playwright: đọc trạng thái sau khi trình duyệt thực thi

Playwright điều khiển trình duyệt. Nó phù hợp khi dữ liệu hoặc kết quả cần kiểm tra phụ thuộc thật sự vào việc chạy JavaScript, chọn bộ lọc hoặc tương tác với giao diện thuộc phạm vi được phép. Nó cũng phù hợp cho kiểm thử đầu cuối ứng dụng do nhóm sở hữu, khi mục tiêu là xác nhận trải nghiệm người dùng chứ không chỉ nhận dữ liệu. Playwright có API Python đồng bộ và bất đồng bộ. Xem [giới thiệu chính thức](https://playwright.dev/python/docs/intro).

Cái giá phải trả là thêm trình duyệt, tài nguyên hệ thống và những trạng thái cần quản lý: trang đã sẵn sàng chưa, phần tử có duy nhất không, dữ liệu đang tải hay thực sự rỗng, bộ lọc có áp dụng chưa. Việc mở trình duyệt thành công chưa nói gì về tính đầy đủ của kết quả.

Playwright không làm dữ liệu đúng hơn API hoặc HTML một cách tự động. Nó chỉ cung cấp thêm khả năng thực thi và quan sát giao diện. Nếu yêu cầu chỉ là phân tích một tệp JSON đã được cấp, dùng trình duyệt thường là thêm một tầng không đem lại giá trị.

## 3. Quy trình lựa chọn có thể giải thích được

### Loại trước, xếp hạng sau

Thực hiện theo thứ tự:

1. **Kiểm tra quyền và phạm vi.** Không đủ quyền thì dừng, không chấm điểm tiếp.
2. **Kiểm tra hợp đồng dữ liệu.** Có đủ trường, đúng ý nghĩa, đúng độ mới và đủ phạm vi không?
3. **Kiểm tra API chính thức hoặc bản xuất được hỗ trợ.** Nếu đáp ứng, lấy làm phương án ưu tiên để so sánh.
4. **Kiểm tra HTML ban đầu trên dữ liệu được phép sử dụng.** Nếu chứa đủ trường và có cách nhận diện đáng tin cậy, cân nhắc trình phân tích HTML.
5. **Chỉ xét trình duyệt khi có nhu cầu thực thi giao diện thực sự.** Nếu không có kênh nào đáp ứng, kết luận chưa tích hợp được thay vì cố tạo một đường vòng.
6. **So sánh độ ổn định và tổng chi phí của các phương án còn hợp lệ.** Ghi rõ điều kiện khiến quyết định phải xem lại.

```mermaid
flowchart TD
    A["Xác định trường, độ mới và phạm vi"] --> B{"Đủ quyền cho kênh đang xét?"}
    B -->|Không| C["Dừng nhánh; xin kênh dữ liệu phù hợp"]
    B -->|Có| D{"API chính thức đáp ứng hợp đồng?"}
    D -->|Có| E["Đưa API vào danh sách hợp lệ"]
    D -->|Không| F{"HTML ban đầu chứa đủ dữ liệu?"}
    E --> F
    F -->|Có| G["Đưa HTML vào danh sách hợp lệ"]
    F -->|Không| H{"Cần thực thi UI và được phép?"}
    G --> H
    H -->|Có| I["Xác minh UI đáp ứng hợp đồng; xét Playwright"]
    H -->|Không| J{"Có phương án hợp lệ?"}
    I --> J
    J -->|Không| K["Báo chưa có kênh tích hợp khả dụng"]
    J -->|Có| L["Chọn theo độ ổn định và tổng chi phí"]
```

Sơ đồ không có nghĩa phải thử cả ba trên mọi nguồn. Một tệp JSON được cấp đã đủ có thể kết thúc quyết định ngay ở nhánh đầu. Một yêu cầu kiểm thử thao tác giao diện của ứng dụng nội bộ có thể chọn Playwright vì API không kiểm tra được chính hành vi cần kiểm tra.

### Ma trận so sánh

| Tiêu chí | API chính thức | HTML tĩnh | Playwright |
|---|---|---|---|
| Đối tượng phụ thuộc | Lược đồ và hành vi API | Cấu trúc tài liệu nhận được | Cấu trúc và hành vi UI sau thực thi |
| Dấu hiệu phù hợp | Có giao diện tích hợp được hỗ trợ, đủ trường | Trường cần lấy có trong HTML ban đầu | Trường chỉ xuất hiện sau thao tác được phép hoặc cần kiểm thử UI |
| Chi phí chạy thường gặp | HTTP, giải mã, kiểm tra dữ liệu | HTTP hoặc đọc tệp, phân tích HTML | Khởi tạo/chia sẻ trình duyệt có kiểm soát, dựng trang, chờ UI |
| Thay đổi dễ gây hỏng | Đổi lược đồ, phiên bản, quyền, hạn mức | Đổi thẻ, thuộc tính, bố cục, văn bản | Đổi locator, luồng thao tác, trạng thái tải |
| Cách chứng minh đủ dữ liệu | Dấu phân trang, tổng số, điều kiện kết thúc được công bố | Cấu trúc trang và phạm vi bản xuất đã biết | Tín hiệu hoàn tất UI và phạm vi dữ liệu hiển thị đã xác định |
| Gánh nặng triển khai | Quản lý client và thông tin xác thực nếu có | Client cùng thư viện phân tích | Thư viện, browser binary và phụ thuộc hệ điều hành |
| Điều không được suy ra | Có JSON nên được phép tích hợp | HTTP 200 nên dữ liệu đúng và đầy đủ | Thấy trên màn hình nên đã lấy toàn bộ |

Các nhận xét về tài nguyên là xu hướng kiến trúc, không phải số đo cho mọi ứng dụng. Hãy đo trên payload, thiết bị và môi trường triển khai thực tế của mình.

### Một số tình huống dễ chọn sai

- **Trang có JavaScript nhưng bảng đã nằm trong HTML:** bắt đầu bằng HTML cho phần dữ liệu đó, không suy từ công nghệ frontend.
- **Có API nhưng giá cập nhật chậm hơn yêu cầu:** API không đạt điều kiện độ mới; không được cho điểm cao để che điều kiện thất bại.
- **Chỉ thấy 20 bản ghi đầu:** cần xác định nguồn còn trang tiếp hay không. Không gọi 20 bản ghi là toàn bộ danh mục.
- **Tệp HTML chỉ nhận một lần:** ưu điểm của API trực tiếp không có ý nghĩa nếu yêu cầu chỉ là chuyển tệp đã được cấp thành dữ liệu chuẩn.
- **Cần kiểm tra nút lọc trong ứng dụng của nhóm:** API trả kết quả đúng vẫn không chứng minh nút hoạt động. Chọn kiểm thử UI bằng Playwright cho mục tiêu này.
- **Giao diện có dữ liệu nhưng không có quyền tự động hóa:** chưa có phương án khả dụng. Đề xuất xin bản xuất hoặc API thay vì tìm công cụ khác.

## 4. Độ ổn định gồm cả cấu trúc, ngữ nghĩa và tính đầy đủ

### Tách ba kiểu lỗi

**Lỗi thu nhận:** không có phản hồi, quá thời hạn, tệp không đọc được hoặc trang chưa đạt trạng thái cần thiết.

**Lỗi cấu trúc:** có đầu vào nhưng trường bắt buộc biến mất, kiểu dữ liệu đổi, phần tử không còn khớp hoặc có nhiều phần tử ở nơi chỉ được có một.

**Lỗi ngữ nghĩa:** vẫn phân tích được nhưng ý nghĩa đã khác. Ví dụ, giá chuyển từ VND sang đơn vị nghìn VND; giá hiển thị là giá trả góp; ngày đổi từ UTC sang giờ địa phương. Đây thường là lỗi nguy hiểm hơn một ngoại lệ vì chương trình vẫn có thể báo thành công.

Đặt kiểm tra tại ranh giới nguồn:

- Khóa định danh không rỗng và không trùng trong cùng lần nhập.
- Giá có kiểu và đơn vị đúng; không biến giá thiếu thành `0`.
- Đủ trường bắt buộc; giá trị rỗng chỉ được chấp nhận nếu hợp đồng cho phép.
- Phạm vi đã hoàn tất; một trang lỗi giữa chừng không trở thành bản nhập đầy đủ.
- Thời điểm và độ mới đáp ứng yêu cầu nếu dữ liệu nguồn cho phép xác minh.

Một danh sách rỗng có thể là kết quả hợp lệ hoặc dấu hiệu hỏng bộ chọn. Chỉ nhận nó là hợp lệ khi có tín hiệu rõ như tổng số bằng không, dấu “không có kết quả” đúng ngữ cảnh hoặc fixture rỗng đã được xác nhận. Không coi mọi ngoại lệ là danh sách rỗng.

### Không dùng chuyển nguồn âm thầm để che lỗi

Giả sử API trả giá chuẩn chưa thuế còn UI hiển thị giá sau thuế theo vùng. Nếu API lỗi rồi chương trình tự chuyển sang đọc UI, cùng trường `price` có thể đổi nghĩa giữa hai lần chạy.

Một nhánh dự phòng chỉ nên được kích hoạt khi đã xác nhận quyền, định nghĩa trường, phạm vi và độ mới tương đương. Cần ghi nguồn thực tế trong kết quả và kiểm thử nhánh đó từ trước. Nếu chưa có hợp đồng tương đương, báo lỗi hoặc dùng bản dữ liệu gần nhất với nhãn “đã cũ” theo chính sách của ứng dụng.

Đối với HTML và Playwright, ưu tiên dấu hiệu gắn với ý nghĩa hoặc hợp đồng của giao diện do mình kiểm soát. Các thuộc tính kiểm thử ổn định có ích khi được nhóm frontend cam kết. Tránh chọn phần tử chỉ vì nó là dòng thứ ba hoặc có một chuỗi lớp CSS sinh tự động. Playwright cung cấp locator theo role, tên truy cập và test id; locator là nền tảng cho cơ chế chờ của công cụ. Xem [hướng dẫn locator](https://playwright.dev/python/docs/locators).

## 5. So sánh chi phí trong cả vòng đời

Một đoạn mã hoàn thành nhanh không nhất thiết là cách tích hợp rẻ nhất sau vài tháng. Có bốn nhóm chi phí cần ghi riêng:

1. **Tích hợp ban đầu:** tìm hiểu hợp đồng, xây adapter, xác thực và kiểm tra dữ liệu.
2. **Vận hành:** số lượt gọi, thời gian CPU, bộ nhớ, băng thông, lưu trữ và phí dịch vụ nếu có.
3. **Bảo trì:** theo dõi thay đổi nguồn, cập nhật phụ thuộc, sửa bộ chọn và kiểm thử lại.
4. **Sự cố:** thời gian phát hiện, xử lý bản nhập sai, đối chiếu và phục hồi dữ liệu.

Không cộng “giờ kỹ sư” với “GB bộ nhớ” thành một con số. Hoặc so sánh riêng các đơn vị, hoặc quy đổi theo mức giá và phương pháp đã thống nhất.

### Ví dụ ước tính công sức

Đây là số liệu giả định cho bài học, không phải benchmark hay giá dịch vụ. Cả ba phương án trong tình huống này đều đã đạt yêu cầu về quyền, trường dữ liệu và độ mới. Nhóm dự kiến chạy tích hợp sáu tháng:

| Phương án | Công ban đầu | Bảo trì trung bình mỗi tháng | Công sau 6 tháng |
|---|---:|---:|---:|
| API chính thức | 8 giờ | 0,5 giờ | `8 + 6 × 0,5 = 11 giờ` |
| HTML tĩnh | 3 giờ | 1,5 giờ | `3 + 6 × 1,5 = 12 giờ` |
| Playwright | 5 giờ | 3 giờ | `5 + 6 × 3 = 23 giờ` |

Trong mô hình này, HTML có lợi cho tác vụ một lần. Nếu chạy sáu tháng và những giả định bảo trì đúng, API cần ít công hơn. Hai phương án API và HTML bằng nhau tại năm tháng vì `8 + 0,5m = 3 + 1,5m` cho `m = 5`. Không được suy từ bảng này rằng API luôn tiết kiệm hơn HTML hoặc Playwright luôn mất đúng ba giờ bảo trì mỗi tháng.

Trước khi quyết định cho hệ thống thật, bổ sung phí dịch vụ đã xác minh, tài nguyên chạy và mức tổn thất khi dữ liệu chậm hoặc sai. Nếu không có số liệu, ghi khoảng ước tính cùng nguồn giả định, không trình bày nó như kết quả đo.

### Đo đúng đơn vị công việc

Một phép thử nhỏ trên nguồn được phép hoặc fixture đại diện nên ghi:

- Thời gian từ bắt đầu đến khi có **tập dữ liệu đã kiểm tra**, không chỉ đến khi nhận phản hồi.
- Bộ nhớ cực đại và thời gian CPU của cả tiến trình liên quan; với trình duyệt cần tính cả tiến trình con.
- Số lượt gọi hoặc số trang cần xử lý cho một lần nhập đầy đủ.
- Tỷ lệ lần nhập hoàn tất, số trường sai và số bản ghi trùng.
- Thời gian khởi động lạnh riêng với thời gian khi tài nguyên đã sẵn sàng.

Không so một API trả một bản ghi với một lần mở trình duyệt lấy toàn bộ danh mục. Đầu ra, phạm vi và điều kiện kết thúc phải tương đương.

## 6. Sản phẩm mẫu: ba adapter trên đầu vào được kiểm soát

Ví dụ sau dùng một sản phẩm giả định. Giá là số nguyên VND, không phải chuỗi hiển thị có dấu phân cách. Không có URL nguồn thật, thông tin xác thực hoặc yêu cầu mạng.

**Kịch bản đầu-cuối:** Nhóm xây bộ nhập danh mục cho CLI nội bộ và nhận ba fixture tương đương của sản phẩm `PY-101`, tên `Sổ tay Python`, giá `249000` VND. Fixture JSON đại diện bản xuất từ API chính thức đã được cấp; fixture HTML chứa sẵn sản phẩm; fixture UI cục bộ chỉ dựng sản phẩm sau khi nhấn nút. Đích nghiệm thu là cả ba adapter tạo cùng danh sách một `Product`, không ghi cơ sở dữ liệu hay liên hệ dịch vụ nào. Trong ứng dụng thật, chỉ triển khai adapter đã được lựa chọn, không chạy cả ba để dò nguồn thay thế.

**Cách ghép sản phẩm chạy được:** Lưu toàn bộ khối Python ở mục 6.1 theo đúng thứ tự vào một tệp. Khối này tự có đủ import, fixture, hàm kiểm tra và điểm gọi, chạy độc lập với thư viện chuẩn. Nếu cần kiểm thử nhánh UI cục bộ, nối khối Python ở mục 6.2 vào cuối cùng tệp đó trong môi trường học đã có Playwright và browser tương ứng. Khi chạy cả hai khối, chương trình in ba dòng giống nhau như kết quả kỳ vọng bên dưới; không cần máy chủ hay URL bên ngoài.

### 6.1. Hợp đồng chung, fixture API và fixture HTML

Đoạn mã dùng thư viện chuẩn. `json.loads()` giải mã JSON thành đối tượng Python; bước kiểm tra hợp đồng vẫn phải được thực hiện riêng. Với dữ liệu không tin cậy, cần giới hạn kích thước trước khi giải mã. Xem [tài liệu `json` của Python](https://docs.python.org/3/library/json.html).

```python
import json
from dataclasses import dataclass
from html.parser import HTMLParser


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    price_vnd: int


def product_from_values(sku, name, price_vnd):
    if not isinstance(sku, str) or not sku.strip():
        raise ValueError("sku phải là chuỗi không rỗng")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("name phải là chuỗi không rỗng")
    # bool là lớp con của int trong Python; không nhận True như giá 1 VND.
    if type(price_vnd) is not int or price_vnd < 0:
        raise ValueError("price_vnd phải là số nguyên không âm")
    return Product(sku.strip(), name.strip(), price_vnd)


def parse_vnd_attribute(value):
    # Hợp đồng fixture chỉ nhận chữ số ASCII, không đoán dấu phân cách.
    if not isinstance(value, str) or not value:
        raise ValueError("Thiếu thuộc tính giá")
    if any(char not in "0123456789" for char in value):
        raise ValueError("Thuộc tính giá không đúng định dạng")
    return int(value)


API_FIXTURE = """
{
  "items": [
    {"sku": "PY-101", "name": "Sổ tay Python", "price_vnd": 249000}
  ],
  "next_cursor": null
}
"""


def from_api_fixture(raw):
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("Phản hồi phải là object")
    if "next_cursor" not in payload or payload["next_cursor"] is not None:
        raise ValueError("Fixture này phải là một tập dữ liệu đã kết thúc")
    items = payload.get("items")
    if not isinstance(items, list):
        raise ValueError("items phải là danh sách")
    products = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Mỗi sản phẩm phải là object")
        products.append(product_from_values(
            item.get("sku"), item.get("name"), item.get("price_vnd")
        ))
    return products


STATIC_HTML = """
<!doctype html>
<html lang="vi">
  <body>
    <section aria-label="Danh mục">
      <article class="product" data-sku="PY-101"
               data-name="Sổ tay Python" data-price-vnd="249000">
        <h2>Sổ tay Python</h2>
        <p>249.000 VND</p>
      </article>
    </section>
  </body>
</html>
"""


class ProductHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.products = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag != "article" or "product" not in classes:
            return
        self.products.append(product_from_values(
            attributes.get("data-sku"),
            attributes.get("data-name"),
            parse_vnd_attribute(attributes.get("data-price-vnd")),
        ))


def from_html_fixture(raw):
    parser = ProductHTMLParser()
    parser.feed(raw)
    parser.close()
    return parser.products


def verify_fixture(products):
    expected = [Product("PY-101", "Sổ tay Python", 249000)]
    if products != expected:
        raise ValueError(f"Fixture không khớp: {products!r}")
    return products


api_products = verify_fixture(from_api_fixture(API_FIXTURE))
html_products = verify_fixture(from_html_fixture(STATIC_HTML))
print(api_products)
print(html_products)
```

Hai dòng kết quả kỳ vọng giống nhau:

```text
[Product(sku='PY-101', name='Sổ tay Python', price_vnd=249000)]
[Product(sku='PY-101', name='Sổ tay Python', price_vnd=249000)]
```

Các thuộc tính `data-*` là hợp đồng của fixture do bài học kiểm soát, không phải giả định rằng mọi website đều có chúng. Phần HTML này không chuyển chuỗi `249.000 VND` thành số bằng cách xóa mọi ký tự không phải chữ số. Cách xóa đó có thể làm sai giá thập phân, giá theo khoảng hoặc giá trả góp.

Hàm kiểm tra cuối so sánh với một bản ghi đã biết vì đây là fixture. Trong ứng dụng thật, không thể lấy một hằng số như vậy làm bộ kiểm tra cho mọi dữ liệu; cần kiểm tra lược đồ, khóa duy nhất, đơn vị và quy tắc đầy đủ của nguồn.

### 6.2. Fixture giao diện chỉ tạo dữ liệu sau tương tác

Phần sau dùng tiếp `Product`, `product_from_values`, `parse_vnd_attribute` và `verify_fixture` ở đoạn trên. Môi trường học cần cài thư viện Playwright và browser tương ứng theo hướng dẫn chính thức; việc này khác với việc chỉ thêm một gói Python vì còn có browser binary và phụ thuộc hệ điều hành.

Fixture không có tài nguyên bên ngoài. Nút chỉ chèn dữ liệu mẫu vào DOM của trang cục bộ đang được tạo bằng `set_content()`. Phương thức này nhận chuỗi HTML; xem [tài liệu `page.set_content()`](https://playwright.dev/python/docs/api/class-page#page-set-content).

```python
from playwright.sync_api import expect, sync_playwright


DYNAMIC_HTML = """
<!doctype html>
<html lang="vi">
  <body>
    <button type="button" id="show">Hiện danh mục mẫu</button>
    <section id="catalog" aria-label="Danh mục"></section>
    <script>
      document.getElementById('show').addEventListener('click', () => {
        document.getElementById('catalog').innerHTML = `
          <article data-testid="product" data-sku="PY-101"
                   data-name="Sổ tay Python" data-price-vnd="249000">
            <h2>Sổ tay Python</h2>
            <p>249.000 VND</p>
          </article>`;
      });
    </script>
  </body>
</html>
"""


def from_browser_fixture():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            context = browser.new_context()
            try:
                page = context.new_page()
                page.set_default_timeout(3000)
                page.set_content(DYNAMIC_HTML)
                page.get_by_role(
                    "button", name="Hiện danh mục mẫu", exact=True
                ).click()

                product = page.get_by_test_id("product")
                expect(product).to_have_count(1, timeout=3000)
                return [product_from_values(
                    product.get_attribute("data-sku"),
                    product.get_attribute("data-name"),
                    parse_vnd_attribute(
                        product.get_attribute("data-price-vnd")
                    ),
                )]
            finally:
                context.close()
        finally:
            browser.close()


print(verify_fixture(from_browser_fixture()))
```

Kết quả kỳ vọng là cùng danh sách một sản phẩm ở trên. `expect(...).to_have_count(1)` kiểm tra điều kiện cụ thể trước khi đọc thuộc tính. Các API locator và phép đọc thuộc tính được mô tả trong [tài liệu `Locator`](https://playwright.dev/python/docs/api/class-locator).

Không thay điều kiện đó bằng `sleep(3)` rồi mặc định dữ liệu đã sẵn sàng. Một khoảng chờ cố định có thể quá dài khi trang nhanh và vẫn quá ngắn khi trang chậm. Ngược lại, việc đếm đúng một phần tử chỉ đủ cho fixture này vì bài đã biết danh mục có một sản phẩm; nó không chứng minh đã tải hết một danh mục thực tế.

Nếu đưa chính `DYNAMIC_HTML` vào `ProductHTMLParser`, sẽ không có sản phẩm nào được thu nhận: không có thẻ `article` sản phẩm trong cấu trúc HTML ban đầu, chỉ có đoạn văn bản JavaScript sẽ tạo nó sau tương tác. Trình phân tích không chạy đoạn JavaScript đó. Đây là khác biệt cần nhận diện trước khi chọn Playwright, không phải lý do để dùng Playwright cho mọi tài liệu HTML.

### 6.3. Phân tích thiết kế và nhánh biên

1. **Một hợp đồng chung tại ranh giới adapter:** `product_from_values()` loại mã rỗng, tên rỗng và giá sai kiểu cho cả ba kênh. Vì phần nghiệp vụ chỉ nhận `Product`, thay đổi HTML không cần lan sang mã lưu trữ; riêng `bool` bị loại để `True` không lọt thành giá `1` VND.
2. **Không đoán ngữ nghĩa từ chuỗi hiển thị:** JSON giữ giá dạng số nguyên, còn HTML/UI dùng thuộc tính `data-price-vnd` theo hợp đồng fixture. Kiểm tra chữ số ASCII tránh việc tùy tiện xóa ký tự rồi đọc sai giá trả góp hoặc giá theo khoảng.
3. **Kiểm chứng hoàn tất khác nhau theo nguồn:** fixture API bắt buộc có `next_cursor: null`; fixture HTML được đối chiếu toàn bộ với danh sách đã biết; fixture UI chờ đúng một phần tử sau thao tác. Những tiêu chí này phù hợp bộ dữ kiện đã đóng, không phải công thức chứng minh mọi nguồn ngoài đời đã đầy đủ.
4. **Đóng tài nguyên theo vòng đời rõ ràng:** context và browser đều được đóng trong `finally`. Một lỗi locator hay dữ liệu không được bỏ qua và cũng không để tiến trình trình duyệt sống ngoài lần kiểm thử.

**Nhánh ngoại lệ cụ thể:** Nếu đổi giá JSON thành `"249000"`, việc giải mã vẫn thành công nhưng kiểm tra hợp đồng ném `ValueError`; không in dòng kết quả API thành công. Nếu thay `next_cursor` bằng một chuỗi, adapter từ chối vì fixture không còn biểu thị tập đã kết thúc. Với HTML thiếu `data-sku`, bộ kiểm tra mã từ chối bản ghi. Với UI đổi tên nút nhưng không đổi locator, thao tác hết thời hạn và tài nguyên vẫn được đóng. CLI tích hợp cần để lần nhập thất bại rõ ràng, giữ bản công bố cũ thay vì tự chuyển sang kênh khác.

**Biên rỗng:** API `{"items": [], "next_cursor": null}` qua được kiểm tra cấu trúc và dấu kết thúc nhưng không qua `verify_fixture()`, vì kịch bản này cam kết có đúng một sản phẩm. Muốn hỗ trợ danh mục rỗng trong một kịch bản khác, cần hợp đồng nguồn xác nhận rỗng hợp lệ cùng bộ kiểm thử riêng; không chỉ xóa phép kiểm tra để làm lỗi biến mất.

## 7. Đưa lựa chọn vào ứng dụng Python có thể vận hành

### Giữ phần nghiệp vụ độc lập với nguồn

Tổ chức luồng xử lý theo các ranh giới sau:

```text
CLI / bộ lập lịch / API nội bộ
            |
            v
Tác vụ nhập dữ liệu
            |
            v
Adapter nguồn được chọn
  - API chính thức
  - HTML tĩnh
  - Browser UI được phép
            |
            v
Kiểm tra hợp đồng và tính đầy đủ
            |
            v
Chuẩn hóa -> giao dịch cơ sở dữ liệu -> báo cáo kết quả
```

Không để truy vấn cơ sở dữ liệu phụ thuộc vào selector CSS hoặc tên trường thô của API. Adapter chuyển đầu vào thành mô hình chung; phần lưu trữ và nghiệp vụ chỉ làm việc với mô hình đó. Khi nguồn đổi cấu trúc, phạm vi sửa được giữ gần ranh giới tích hợp.

Một lần nhập nên có định danh riêng và trạng thái như `running`, `completed`, `failed` hoặc `incomplete`. Chỉ công bố tập dữ liệu mới sau khi nó đạt điều kiện hoàn tất. Nếu cần, ghi vào vùng tạm rồi chuyển sang bản công bố trong một giao dịch phù hợp, thay vì xóa bản cũ trước khi biết nguồn mới có đọc đủ hay không.

### Phù hợp với cách ứng dụng được triển khai

- **CLI:** lỗi nguồn hoặc lỗi hợp đồng phải cho trạng thái thất bại rõ ràng; không in “thành công” sau khi bắt mọi ngoại lệ rồi trả danh sách rỗng.
- **Tác vụ nền:** đặt thời hạn toàn tác vụ, giới hạn số lần thử và phạm vi công việc. Chỉ thử lại lỗi tạm thời phù hợp với chính sách nguồn; không thử lại vô hạn khi bị từ chối truy cập.
- **Ứng dụng web:** một tác vụ nhập dài, nhất là có trình duyệt, thường nên chạy ngoài vòng xử lý yêu cầu trực tiếp. API có thể trả định danh tác vụ để người gọi kiểm tra tiến độ.
- **Máy chủ WSGI/ASGI:** không đưa API đồng bộ chặn luồng vào event loop ASGI một cách trực tiếp. Chọn client và Playwright API phù hợp mô hình thực thi, hoặc tách sang worker. Dùng `async` không tự giảm bộ nhớ của browser hay loại bỏ giới hạn nguồn.
- **Đóng gói:** khóa phụ thuộc theo quy trình dự án, chuẩn bị browser phù hợp nếu chọn Playwright và kiểm tra môi trường triển khai. Mã chạy trên máy cá nhân chưa chứng minh image triển khai có đủ thành phần.

### Quan sát được kết quả thay vì chỉ quan sát tiến trình

Ghi nguồn, thời gian, thời lượng, số trang đã xử lý, số bản ghi hợp lệ, số lỗi kiểm tra và lý do kết thúc. Không ghi token, cookie hoặc toàn bộ dữ liệu nhạy cảm vào log. HTML và ảnh chụp lỗi cũng có thể chứa dữ liệu riêng tư; chỉ lưu phần cần thiết với phạm vi truy cập và thời gian giữ phù hợp.

Mỗi adapter cần fixture hợp lệ, fixture thiếu trường, fixture sai kiểu, fixture rỗng hợp lệ và fixture chưa đủ phạm vi. Với HTML, thêm biến thể có phần tử trang trí nhưng không phải dữ liệu. Với UI, thêm trạng thái chưa tải xong trong môi trường do nhóm kiểm soát. Các fixture giúp kiểm tra logic thường xuyên mà không phải truy cập nguồn bên ngoài trong mọi lần chạy kiểm thử.

Các giới hạn như số byte đầu vào, số trang tối đa và thời hạn là hàng rào vận hành. Chúng không xác nhận dữ liệu đã đầy đủ: nếu chạm giới hạn trước dấu kết thúc, kết quả phải là chưa hoàn tất.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn Playwright chỉ vì trang có JavaScript | Nhầm công nghệ frontend với vị trí chứa dữ liệu; thêm browser, chờ UI và triển khai phức tạp không cần thiết | Trên HTML được cấp, kiểm tra trường bắt buộc có sẵn trong tài liệu ban đầu không. Nếu có đủ và không kiểm thử hành vi UI, dùng parser HTML thay cho browser |
| Coi mọi phản hồi JSON là API chính thức | Định dạng không nói lên quyền hay cam kết hỗ trợ; phụ thuộc một đường dẫn nội bộ có thể đổi bất ngờ | Chỉ đưa vào lựa chọn API khi có tài liệu hoặc xác nhận phạm vi tích hợp; nếu chưa có, ghi chưa đủ điều kiện thay vì tự dùng đường dẫn |
| Bắt mọi lỗi rồi trả `[]` và ghi thành công | Mất phân biệt rỗng hợp lệ với lỗi thu nhận, sai selector hoặc thiếu quyền; có thể xóa danh mục đang đúng | Sai: ngoại lệ → danh sách rỗng. Đúng: lỗi → trạng thái `failed`/`incomplete`, chỉ chấp nhận rỗng khi hợp đồng nguồn xác nhận |
| Xóa mọi ký tự không phải chữ số để đọc giá | Chuỗi hiển thị có thể mang đơn vị, số thập phân hoặc giá trả góp; giá vẫn có vẻ hợp lệ nhưng sai nghĩa | Đọc trường giá có kiểu và đơn vị đã thỏa thuận. Với fixture, dùng số nguyên VND hoặc kiểm tra chặt `data-price-vnd`, từ chối dạng ngoài hợp đồng |
| Dùng `sleep(3)` rồi đọc UI hoặc chỉ đếm số hàng đang thấy | Thời gian chờ cố định không gắn với trạng thái; hàng có thể chưa đủ hoặc thuộc bộ lọc cũ | Chờ điều kiện cụ thể bằng locator/assertion cho UI cục bộ, rồi kiểm tra phạm vi và dấu hoàn tất riêng; không lấy việc hết chờ làm bằng chứng hoàn tất |
| API lỗi thì tự chuyển sang HTML/UI mà không đối chiếu | Hai nguồn có thể khác thuế, chi nhánh hoặc thời điểm; trường cùng tên âm thầm đổi nghĩa | Chỉ dùng dự phòng khi quyền, ngữ nghĩa và độ mới tương đương đã được kiểm thử; ghi `source_kind` thực tế, nếu không thì báo lỗi và giữ bản cũ theo chính sách |
| Chọn công cụ bằng thời gian viết mã ban đầu | Bỏ qua bảo trì, browser binary, CPU và công xử lý bản nhập sai; phương án có vẻ rẻ có thể đắt hơn về sau | So sánh cùng đầu ra và kỳ sử dụng; tách công ban đầu, bảo trì, vận hành và sự cố, ghi rõ giả định thay vì cộng các đơn vị không tương thích |

## Bài thực hành

Các ca dưới đây độc lập và dùng dữ liệu giả định. Không cộng dồn số liệu giữa các ca. Không truy cập website thật để làm bài.

**Bài 1 — Ca A: Bản xuất được cấp.** Nhóm nhận một tệp HTML có 120 mặt hàng. Tên, mã và giá đã có trong HTML ban đầu; tài liệu đi kèm xác nhận đây là toàn bộ bản xuất. Chỉ cần chuyển tệp này thành dữ liệu chuẩn một lần. Không cần kiểm tra thao tác giao diện.

**Bài 2 — Ca B: Đồng bộ định kỳ.** Hệ thống nội bộ cung cấp API chính thức, quyền chỉ đọc, đủ trường, khóa ổn định và dấu kết thúc phân trang. Dữ liệu cập nhật mỗi 15 phút, trong khi ứng dụng chấp nhận chậm tối đa 30 phút. Hạn mức cho phép đủ cho lịch đồng bộ đã tính. Nhóm dự kiến duy trì trong một năm.

**Bài 3 — Ca C: Kiểm thử bộ lọc.** Nhóm sở hữu một ứng dụng thử nghiệm cục bộ. Sau khi chọn chi nhánh trên UI, JavaScript mới dựng bảng kết quả từ dữ liệu giả lập. Mục tiêu là xác nhận chính thao tác chọn chi nhánh làm hiển thị đúng bảng, không chỉ xác nhận hàm truy vấn trả đúng dữ liệu.

**Bài 4 — Ca D: Chưa có kênh được phép.** Một giao diện hiển thị dữ liệu mong muốn nhưng không có quyền tự động thu thập. Khi thao tác xuất hiện yêu cầu kiểm tra truy cập. Nhóm chưa được cấp API hoặc bản xuất.

**Đầu ra bắt buộc cho từng bài 1–4:** Với mỗi ca, viết bốn dòng:

1. Phương án chọn hoặc lý do chưa thể chọn.
2. Dữ kiện quyết định, gồm quyền và hợp đồng dữ liệu.
3. Một rủi ro cần kiểm tra trước khi công bố kết quả.
4. Một thay đổi trong yêu cầu khiến phải xem xét lại quyết định.

**Bài 5 — Lập ma trận lỗi hợp đồng trên fixture.** Thực hiện ba thay đổi độc lập từ dữ liệu gốc ở mục 6: đổi `price_vnd` của API thành chuỗi `"249000"`; bỏ `data-sku` trong HTML; đổi riêng tên hiển thị nút UI thành `Mở bản mẫu`, giữ nguyên locator. Đầu ra là bảng ba dòng, mỗi dòng nêu bước phát hiện đầu tiên, lý do và trạng thái lần nhập phải báo. Dự đoán trước khi chạy riêng từng biến thể trong môi trường học của mình; không ghép các thay đổi vào cùng một lần chạy vì lỗi đầu tiên sẽ che các lỗi sau. Không “sửa” bằng cách biến dữ liệu thiếu thành giá rẻ hoặc sản phẩm không có mã.

<details>
<summary>Đáp án gợi ý cho bài thực hành 1–5</summary>

| Bài / Ca | Lựa chọn hợp lý | Lý do, rủi ro cần kiểm tra và điều kiện xem lại |
|---|---|---|
| 1 / A | Phân tích HTML tĩnh | Đầu vào được cấp đã có đủ và chỉ làm một lần. Kiểm tra đủ 120 bản ghi, mã trùng và đơn vị giá. Xem lại nếu bản xuất thay cấu trúc hoặc cần dữ liệu mới hơn tệp được cấp |
| 2 / B | API chính thức | Đủ quyền, trường, độ mới và hạn mức cho đồng bộ dài hạn. Chu kỳ cập nhật 15 phút phù hợp ngưỡng 30 phút khi lịch nhập và độ trễ xử lý vẫn bảo đảm giới hạn đó. Kiểm tra phân trang thật sự kết thúc và không ghi đè dữ liệu bằng bản nhập dở. Xem lại nếu API không còn đạt độ mới hoặc phạm vi cần thiết |
| 3 / C | Playwright trên ứng dụng cục bộ | Bài toán kiểm tra hành vi UI có JavaScript trong ứng dụng do nhóm sở hữu. Chờ tín hiệu bảng đúng chi nhánh, không chỉ đếm mọi hàng đang có. Xem lại nếu mục tiêu đổi thành chỉ kiểm tra đầu ra của hàm dữ liệu |
| 4 / D | Dừng tích hợp nhánh này | Chưa đủ quyền; rủi ro là biến việc đọc được trên màn hình thành giả định được tự động hóa. Không dùng công cụ khác để vượt bước kiểm tra. Xem lại chỉ khi có API, bản xuất hoặc xác nhận phạm vi phù hợp |

**5. Ma trận lỗi dự kiến:**

| Biến thể độc lập | Bước phát hiện đầu tiên | Vì sao và trạng thái yêu cầu |
|---|---|---|
| API có giá `"249000"` | `product_from_values()` ném `ValueError` khi kiểm tra kiểu | JSON hợp lệ nhưng hợp đồng yêu cầu `int`, không nhận `str`; lần nhập phải thất bại, không chuyển kiểu ngầm |
| HTML thiếu `data-sku` | `product_from_values()` từ chối mã `None` | Mất định danh nên không thể cập nhật an toàn; lần nhập phải thất bại thay vì sinh sản phẩm không có mã |
| UI đổi tên nút, locator giữ tên cũ | Lệnh `.click()` không tìm được nút đúng trong thời hạn | Bộ chọn không còn khớp hợp đồng giao diện; lần nhập phải thất bại và đóng context/browser, không tiếp tục đọc rồi báo thành công |

Những lỗi rõ ràng này giúp phát hiện thay đổi hợp đồng trước khi dữ liệu sai đi vào cơ sở dữ liệu. Với cả ba biến thể, không dùng nguồn khác âm thầm để làm kết quả trông có vẻ thành công.

</details>

## Câu hỏi tự kiểm tra

1. Một trang có JavaScript nhưng tên và giá đã nằm trong HTML ban đầu. Vì sao điều đó chưa phải lý do chọn Playwright?
2. `fetched_at` khác `source_updated_at` như thế nào? Điều gì xảy ra nếu gán hai trường bằng nhau khi nhận một bản xuất cũ?
3. Một đường dẫn trả JSON có mặc nhiên là API chính thức được phép dùng không? Cần bằng chứng gì để đưa nó vào phương án tích hợp?
4. Vì sao `expect(product).to_have_count(1)` đúng cho fixture mục 6 nhưng không chứng minh đã nhập hết một danh mục bất kỳ?
5. Trong mô hình chi phí ở mục 5, tại sao mốc năm tháng có ý nghĩa và vì sao không thể dùng nó làm kết luận cho mọi dự án?
6. Nếu API báo lỗi còn UI đang đọc được dữ liệu, cần kiểm tra những điều kiện gì trước khi dùng UI làm nguồn dự phòng?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. Parser có thể đọc trực tiếp những trường đã có trong tài liệu, không cần thực thi JavaScript. Chỉ thêm browser nếu dữ liệu cần lấy phụ thuộc thực sự vào thực thi hoặc mục tiêu là kiểm thử hành vi UI, với quyền tương ứng.
2. `fetched_at` là thời điểm nhận, còn `source_updated_at` là thời điểm nguồn cập nhật. Gán bằng nhau cho bản xuất cũ làm dữ liệu trông mới giả tạo và có thể vi phạm yêu cầu độ mới mà hệ thống không phát hiện.
3. Không. Cần tài liệu hoặc xác nhận của bên cung cấp về giao diện hỗ trợ, phạm vi dữ liệu và quyền tích hợp; JSON chỉ là định dạng, không phải giấy phép hay cam kết ổn định.
4. Fixture cam kết đúng một sản phẩm nên số đếm đó là điều kiện cụ thể có thể đối chiếu. Danh mục khác có thể còn trang tiếp, tải dở hoặc đang ở bộ lọc khác; phải dùng dấu hoàn tất và phạm vi theo hợp đồng của nguồn đó.
5. Hai công thức `8 + 0,5m` và `3 + 1,5m` bằng nhau tại `m = 5`, nên đây là điểm hòa vốn công sức API/HTML trong bộ giả định đó. Phí, lịch thay đổi nguồn, công bảo trì và tài nguyên của dự án khác có thể khác; bảng không phải benchmark phổ quát.
6. Kiểm tra quyền đọc UI, trường và đơn vị tương đương, phạm vi, độ mới và điều kiện hoàn tất; nhánh dự phòng phải được kiểm thử trước và ghi rõ nguồn thực tế. Nếu thiếu một điều kiện, báo lỗi hoặc dùng bản cũ có nhãn theo chính sách thay vì âm thầm đổi nghĩa dữ liệu.

</details>

## Checklist trước khi xuất bản

- [ ] Có bằng chứng về quyền sử dụng cho đúng kênh và phạm vi dữ liệu đã chọn; dừng nhánh khi bị từ chối hoặc thiếu quyền.
- [ ] Hợp đồng xác định trường bắt buộc, kiểu, đơn vị giá, khóa duy nhất và phạm vi danh mục cần nhập.
- [ ] Phân biệt thời điểm nhận với thời điểm nguồn cập nhật; xác minh được ngưỡng độ mới hoặc ghi rõ chưa thể xác minh.
- [ ] Quyết định chọn API, HTML hoặc Playwright ghi dữ kiện loại/chọn và điều kiện cần xem lại, không chỉ ghi tên thư viện.
- [ ] Mỗi adapter kiểm tra trường thiếu, kiểu sai và định danh trùng trước khi công bố kết quả.
- [ ] Tiêu chí kết thúc phân trang hoặc hoàn tất UI được kiểm chứng; chạm giới hạn byte/trang/thời hạn không bị coi là đã đủ dữ liệu.
- [ ] Fixture kiểm thử có dữ liệu hợp lệ, thiếu trường, sai kiểu, rỗng hợp lệ và chưa hoàn tất; phân biệt lỗi với danh sách rỗng.
- [ ] Nhánh UI cục bộ chờ điều kiện có ý nghĩa thay vì chờ cố định; context và browser được đóng cả khi lỗi.
- [ ] Không công bố bản nhập dở, không ghi đè bản tốt bằng kết quả lỗi và không chuyển nguồn âm thầm khi chưa xác nhận tương đương.
- [ ] Ước tính chi phí tách tích hợp, vận hành, bảo trì và sự cố trên cùng đầu ra/kỳ sử dụng; giả định được gắn nhãn.
- [ ] Log có nguồn, thời lượng, số bản ghi và lý do kết thúc nhưng không lộ token, cookie hoặc dữ liệu nhạy cảm không cần thiết.

## Kết luận

Hãy chọn theo **hợp đồng dữ liệu và quyền sử dụng**, không theo công cụ quen tay. API chính thức thường là điểm xuất phát tốt cho tích hợp lâu dài khi đáp ứng yêu cầu. HTML tĩnh phù hợp khi dữ liệu đã có trong tài liệu và không cần thực thi giao diện. Playwright phù hợp khi cần trạng thái hoặc hành vi trình duyệt thực sự trong phạm vi được phép.

Một quyết định tốt phải trả lời được ba câu: nguồn này có đưa ra đúng dữ liệu cần dùng không, khi nguồn thay đổi ứng dụng có phát hiện được không, và nhóm có duy trì được cách tích hợp này trong thời gian dự kiến không? Nếu câu trả lời chưa rõ, ghi nhận phần chưa biết và thu hẹp thử nghiệm trên fixture hoặc dữ liệu được cấp trước khi đưa vào luồng vận hành.

## Tài liệu tham khảo

1. [Python — `json`: JSON encoder and decoder](https://docs.python.org/3/library/json.html). Tra cách giải mã JSON, kiểu kết quả và lưu ý giới hạn tài nguyên với dữ liệu không tin cậy; giải mã không thay thế kiểm tra hợp đồng.
2. [Python — `html.parser`: Simple HTML and XHTML parser](https://docs.python.org/3/library/html.parser.html). Tra vòng đời parser và callback xử lý thẻ/thuộc tính khi phân tích HTML đã nhận mà không chạy JavaScript.
3. [Playwright for Python — Introduction](https://playwright.dev/python/docs/intro). Tra các thành phần cần có để dùng Playwright, gồm thư viện và browser, trước khi đánh giá chi phí triển khai nhánh UI.
4. [Playwright for Python — Locators](https://playwright.dev/python/docs/locators). Tra cách định vị theo role, tên truy cập và test id để chờ/đọc trạng thái giao diện thay cho dựa vào bố cục ngẫu nhiên.
5. [Playwright for Python — `page.set_content()`](https://playwright.dev/python/docs/api/class-page#page-set-content). Tra cách tạo trang từ chuỗi HTML cho fixture UI cục bộ, không cần điều hướng đến website bên ngoài.
