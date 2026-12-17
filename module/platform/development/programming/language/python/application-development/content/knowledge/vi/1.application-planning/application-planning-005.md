# Lựa chọn thư viện hoặc framework theo yêu cầu tích hợp và triển khai

> **Trọng tâm bài học:** Chọn một bộ thư viện hoặc framework bằng yêu cầu tích hợp, môi trường triển khai và bằng chứng kiểm thử, không bằng mức độ nổi tiếng. **Nguyên tắc cốt lõi:** Loại phương án vi phạm điều kiện bắt buộc trước khi chấm điểm; quyết định chỉ đủ sức thuyết phục khi đi kèm một lát cắt chạy xuyên suốt và điều kiện xem lại.

## Mục tiêu học tập

- Phân biệt trách nhiệm của thư viện, framework, máy chủ ứng dụng và các thành phần phụ trợ.
- Chuyển yêu cầu CLI, API, dữ liệu và tác vụ nền thành các điều kiện loại trừ kiểm chứng được.
- Lập bảng so sánh có trọng số, tính điểm và phân biệt bằng chứng với giả định.
- Kiểm tra sự phù hợp của chuỗi tích hợp đồng bộ hoặc bất đồng bộ với WSGI, ASGI và giới hạn triển khai.
- Thiết kế ranh giới nghiệp vụ dùng chung, hợp đồng lỗi và phép thử cho CLI hoặc web adapter.
- Lập kế hoạch kiểm chứng artifact, ngân sách kết nối và các trường hợp lỗi trước khi chốt công nghệ.

Một ứng dụng Python có thể bắt đầu bằng vài hàm và một lệnh chạy. Khi ứng dụng phải phục vụ người dùng, kết nối cơ sở dữ liệu, gọi API, xử lý tác vụ nền và được phát hành nhiều lần, lựa chọn công nghệ trở thành quyết định về cả vòng đời vận hành.

Mục tiêu của bài này là xây dựng được một cách chọn có thể giải thích và kiểm chứng: chọn thành phần nào, vì sao phù hợp, điều kiện nào phải đúng khi triển khai và khi nào cần xem xét lại. Phạm vi bao gồm công cụ dòng lệnh, ứng dụng web và các thành phần phụ trợ của ứng dụng Python. Không có yêu cầu rằng mọi ứng dụng đều phải có web framework, ORM hay hàng đợi tác vụ.

## 1. Phân biệt thư viện, framework và bộ công nghệ của ứng dụng

**Thư viện** cung cấp chức năng để mã ứng dụng chủ động gọi. Ví dụ: phân tích tham số dòng lệnh, gửi HTTP request, đọc tệp cấu hình hoặc thực hiện truy vấn cơ sở dữ liệu.

**Framework** đặt ra cấu trúc hoặc vòng đời xử lý mà mã ứng dụng tham gia. Trong một web framework, framework thường nhận request, chọn bộ xử lý, gọi mã của ứng dụng rồi tạo response. Đây là một dạng đảo chiều điều khiển: không chỉ có việc ứng dụng gọi công cụ; công cụ cũng điều phối lúc nào mã ứng dụng được gọi.

Ranh giới không tuyệt đối. Một framework có thể cho phép sử dụng từng phần; một thư viện có thể có cơ chế callback. Điều quan trọng khi lựa chọn là nhận ra phần điều khiển nào được giao cho công cụ:

| Thành phần | Câu hỏi về trách nhiệm |
|---|---|
| Thư viện dòng lệnh | Ai phân tích tham số, kiểm tra đầu vào, tạo trợ giúp và quyết định mã thoát? |
| Web framework | Ai định tuyến request, xác thực, xử lý lỗi và quản lý vòng đời request? |
| ORM | Ai ánh xạ dữ liệu, tạo truy vấn và quản lý phiên làm việc với cơ sở dữ liệu? |
| Công cụ migration | Ai ghi nhận và thực thi thay đổi cấu trúc dữ liệu? |
| Hệ thống tác vụ nền | Ai chuyển giao công việc, nhận lại công việc lỗi và theo dõi kết quả? |
| Máy chủ ứng dụng | Ai nhận kết nối HTTP, chạy tiến trình hoặc worker và thực hiện shutdown? |

Một **bộ công nghệ** là tập hợp những thành phần phối hợp với nhau. Việc chọn FastAPI, Flask hay Django không tự trả lời được tất cả câu hỏi về driver cơ sở dữ liệu, quản lý phụ thuộc, migration, tác vụ nền, kiểm thử và đóng gói.

Ngược lại, dùng nhiều thư viện nhỏ cũng không loại bỏ các trách nhiệm đó. Nhóm phát triển phải tự quyết định cách kết nối chúng, quản lý tương thích và duy trì các quy ước chung.

## 2. Viết yêu cầu có khả năng loại trừ phương án

Đừng bắt đầu bằng câu hỏi “framework nào tốt nhất?”. Hãy viết các điều kiện mà ứng dụng cần đáp ứng, phân biệt rõ điều bắt buộc với điều có thể đánh đổi.

### 2.1. Hợp đồng của ứng dụng

Trước hết, xác định người hoặc hệ thống nào gọi ứng dụng và kết quả cần nhận:

- CLI dùng thủ công hay được script và hệ thống lập lịch gọi?
- Web phục vụ trang HTML, API JSON hay cả hai?
- Có cần kết nối sống lâu, WebSocket hoặc cập nhật trực tiếp không?
- Lỗi được biểu diễn bằng mã thoát, JSON, trang lỗi hay sự kiện?
- Các thao tác có phải hoàn thành ngay trong request không?
- Khi nhận lại cùng một yêu cầu, ứng dụng có được tạo kết quả trùng không?

Ví dụ, CLI được một hệ thống khác gọi cần đầu ra ổn định, mã thoát rõ ràng và không bất ngờ hỏi tương tác. Một CLI đẹp trên màn hình nhưng trộn thông báo tiến trình vào JSON đầu ra có thể phá vỡ tích hợp.

### 2.2. Những ràng buộc cần ghi trước khi so sánh

| Nhóm | Dữ kiện cần biết | Tác động đến lựa chọn |
|---|---|---|
| Môi trường chạy | Hệ điều hành, kiến trúc CPU, phiên bản Python được phép | Loại các gói không cài đặt hoặc không được hỗ trợ trong môi trường đó |
| Kiểu triển khai | Tiến trình dài hạn, container, máy chủ quản lý hay tác vụ chạy ngắn | Quyết định vòng đời ứng dụng, cách khởi động, lưu trạng thái và shutdown |
| Dữ liệu | Hệ quản trị, dung lượng dự kiến, giao dịch, truy cập đồng thời | Ảnh hưởng đến driver, ORM, migration và connection pool |
| Tích hợp | Giao thức, cách xác thực, timeout, giới hạn gọi, SDK bắt buộc | Có thể ràng buộc lựa chọn đồng bộ hoặc bất đồng bộ |
| Chức năng web | Đăng nhập, phân quyền, biểu mẫu, trang quản trị, API, WebSocket | Quyết định giá trị của tính năng tích hợp sẵn và chi phí tự ghép |
| Tác vụ nền | Thời gian chạy, mức độ quan trọng, khả năng thử lại | Quyết định có cần hàng đợi và worker riêng không |
| Vận hành | Log, metric, health check, quản lý secret, sao lưu | Đòi hỏi các điểm tích hợp và quy trình cụ thể |
| Phân phối | Chạy nội bộ, cài qua wheel, đóng container, phát hành cho khách | Ảnh hưởng đến kích thước, phụ thuộc hệ thống và khả năng tái tạo |
| Đội ngũ | Kinh nghiệm, số người trực vận hành, thời gian học | Ảnh hưởng đến thời gian giao hàng và khả năng xử lý sự cố |

Mô tả “cần nhanh, nhẹ, dễ mở rộng” chưa đủ để chọn. Hãy chuyển chúng thành tiêu chí kiểm chứng được. Ví dụ dưới đây là các yêu cầu **giả định** cho một dự án học tập, không phải chuẩn chung:

- CLI phải cài được từ wheel trong môi trường ảo sạch, không cần tải mã nguồn từ kho Git.
- API trả kết quả truy vấn trong mục tiêu p95 đã thống nhất với tải thử và dữ liệu đại diện được ghi rõ.
- Các thao tác đối soát dài không phụ thuộc vào thời gian sống của một HTTP request.
- Cơ sở dữ liệu đích là PostgreSQL do nền tảng triển khai cung cấp.
- Nhóm vận hành được phép chạy một tiến trình web và một tiến trình worker riêng.

p95 là giá trị mà 95% thời gian phản hồi quan sát được không vượt quá. Chỉ ghi p95 mà không ghi tải, cỡ dữ liệu, môi trường và tỷ lệ lỗi thì chưa tạo thành bằng chứng có thể so sánh.

## 3. Chọn theo hình dạng của công việc

### 3.1. CLI và tác vụ theo lô

Với công cụ nhỏ, thư viện chuẩn như `argparse` có thể đã đáp ứng việc phân tích tham số. Những thư viện CLI như Click hoặc Typer là các ứng viên khi cần tổ chức nhiều lệnh, cải thiện trải nghiệm khai báo hoặc xây dựng giao diện lệnh phong phú hơn.

Không nên chọn chỉ theo số dòng mã của lệnh đầu tiên. Cần xem:

- Có nhiều lệnh con và tham số dùng chung không?
- Đầu ra có phải phục vụ tự động hóa không?
- Có phải giữ tương thích tên tham số và mã thoát qua các bản phát hành không?
- Ứng dụng có được phép thêm phụ thuộc không?
- Có cần chạy không tương tác, với tệp lớn hoặc dòng dữ liệu dài không?

Dù chọn công cụ nào, logic nghiệp vụ nên nằm ngoài phần phân tích tham số. Cách này cho phép gọi lại nghiệp vụ từ API hoặc worker mà không phải giả lập câu lệnh.

### 3.2. Web có nhiều nghiệp vụ quản trị

Một hệ thống có tài khoản, phân quyền, biểu mẫu, CRUD và giao diện quản trị thường được lợi từ framework cung cấp nhiều bộ phận phối hợp sẵn. Django là một ứng viên thuộc hướng này.

Giá trị cần đánh giá là tổng công sức để có một hệ thống nhất quán, không phải chỉ số lượng tính năng có sẵn. Ví dụ:

- Cơ chế phân quyền có biểu diễn đúng quyền theo nghiệp vụ không?
- Trang quản trị phục vụ nhân viên nội bộ hay bị dùng nhầm làm toàn bộ giao diện sản phẩm?
- Luồng migration và kiểm thử dữ liệu có phù hợp quy trình phát hành không?
- API cần thêm thành phần gì và thành phần đó được duy trì như thế nào?

Có trang quản trị không có nghĩa là đã có thiết kế phân quyền phù hợp. Có ORM không có nghĩa là đã có kế hoạch migration an toàn.

### 3.3. Web nhỏ với nhu cầu ghép thành phần linh hoạt

Flask là ví dụ về hướng web framework với phần lõi tương đối gọn. Hướng này phù hợp để cân nhắc khi nhóm muốn kiểm soát cách tổ chức ứng dụng và chọn các thành phần tích hợp.

Chi phí cần tính gồm thiết lập quy ước cấu hình, validation, xác thực, truy cập dữ liệu, migration và xử lý lỗi. Một bản mẫu chỉ có một endpoint chưa phản ánh chi phí phối hợp các phần này khi có nhiều lập trình viên.

### 3.4. API và các luồng bất đồng bộ

FastAPI là một ứng viên thường được xem xét cho API dựa trên khai báo kiểu dữ liệu và ứng dụng ASGI. Lợi ích cụ thể vẫn cần được kiểm tra trên yêu cầu của dự án: schema đầu vào, hợp đồng phản hồi, xác thực, truy cập dữ liệu và công cụ triển khai.

Không suy ra rằng “API thì bắt buộc FastAPI”, hoặc “ASGI thì mọi đoạn mã phải dùng `async def`”. Các framework có phạm vi giao nhau. Hãy so sánh lát cắt có tích hợp thật, thay vì so endpoint trả chuỗi cố định.

Các tên công cụ trong bài là ví dụ để phân biệt cách tổ chức. Khi chốt một dự án, phải kiểm tra tài liệu và thông tin hỗ trợ của **phiên bản cụ thể** dự định dùng; không xem bài học là cam kết tương thích giữa mọi phiên bản.

## 4. Tích hợp là nơi xuất hiện nhiều chi phí ẩn

### 4.1. Cơ sở dữ liệu: kiểm tra cả chuỗi thay vì chỉ ORM

Một chuỗi truy cập dữ liệu điển hình gồm:

```text
Nghiệp vụ
  -> lớp truy cập dữ liệu hoặc ORM
  -> driver
  -> connection pool nếu có
  -> cơ sở dữ liệu
```

Cần xác minh ít nhất các điểm sau:

1. ORM hoặc lớp truy cập dữ liệu hỗ trợ chức năng thực sự cần dùng: truy vấn, transaction, khóa, ràng buộc và kiểu dữ liệu.
2. Driver chạy được trong hệ điều hành, phiên bản Python và kiến trúc CPU đích.
3. Mô hình đồng bộ hoặc bất đồng bộ nhất quán tại các điểm gọi.
4. Vòng đời connection và transaction rõ ràng. Không chia sẻ một phiên làm việc có trạng thái cho các công việc đồng thời nếu thư viện không cho phép.
5. Migration có quy trình thực thi, theo dõi phiên bản và xử lý thất bại.
6. Có thể kiểm thử với hệ quản trị đích. Một cơ sở dữ liệu thay thế nhẹ hơn không tái hiện mọi hành vi của hệ thống thật.

Ví dụ, nhóm chọn một ORM vì đã quen cú pháp nhưng driver cần thư viện native mà image triển khai không có. Quyết định đó chưa qua điều kiện triển khai dù chức năng chạy tốt trên máy phát triển.

### 4.2. Gọi API: giao diện dễ dùng chưa đủ

Đánh giá thư viện HTTP hoặc SDK thông qua các câu hỏi:

- Có đặt được giới hạn thời gian kết nối và thời gian đọc không?
- Có tái sử dụng kết nối hợp lý không?
- Có hỗ trợ cách xác thực mà đối tác yêu cầu không?
- Có thể thay transport hoặc client để kiểm thử không?
- Có giải phóng kết nối khi ứng dụng dừng không?
- Có cung cấp kiểu lỗi để phân biệt lỗi mạng, hết thời gian, lỗi xác thực và lỗi dữ liệu không?
- Có giới hạn kích thước phản hồi và kiểm tra cấu trúc dữ liệu nhận về không?

Thử lại phải dựa trên ý nghĩa của thao tác. Nếu một yêu cầu tạo giao dịch bị hết thời gian chờ, không biết chắc phía đối tác đã thực hiện hay chưa. Gửi lại mù quáng có thể tạo bản ghi trùng. Cần cơ chế chống trùng, khóa định danh yêu cầu hoặc quy trình đối soát theo hợp đồng tích hợp.

Một SDK đồng bộ bắt buộc có thể làm giảm lợi ích của việc viết toàn bộ endpoint bất đồng bộ. Có thể vẫn dùng ứng dụng ASGI, nhưng phải chủ động bố trí phần chặn luồng và giới hạn mức đồng thời thay vì kỳ vọng đổi cú pháp sẽ giải quyết vấn đề.

### 4.3. Tác vụ nền: tách nhu cầu tiện lợi khỏi yêu cầu bền vững

Phân biệt hai tình huống:

- Công việc phụ, ngắn, có thể mất khi tiến trình chết và không làm sai nghiệp vụ.
- Công việc phải thực hiện được dù tiến trình web khởi động lại, cần theo dõi, thử lại hoặc xử lý thủ công khi lỗi.

Tình huống thứ hai thường đòi hỏi cơ chế lưu công việc bền vững và worker riêng. Chọn một thư viện hàng đợi phải đi kèm lựa chọn kho trung gian, cách triển khai worker, định dạng thông điệp và cơ chế quan sát.

Không giả định công việc “chỉ chạy đúng một lần”. Nếu worker chết sau khi đã tác động bên ngoài nhưng trước khi xác nhận hoàn thành, hệ thống có thể giao lại công việc. Nghiệp vụ cần xử lý an toàn việc lặp lại, chẳng hạn dùng mã công việc duy nhất và kiểm tra trạng thái đã xử lý.

Cũng phải xét khoảng trống giữa ghi dữ liệu và gửi công việc. Nếu transaction lưu đơn hàng thành công nhưng gửi hàng đợi thất bại, đơn hàng có thể bị bỏ quên. Với nghiệp vụ quan trọng, cần một thiết kế phối hợp rõ ràng, ví dụ lưu sự kiện cần gửi cùng transaction rồi có tiến trình chuyển tiếp. Cài một gói hàng đợi không tự giải quyết khoảng trống này.

## 5. WSGI, ASGI và mô hình đồng thời

### 5.1. Phân biệt giao diện ứng dụng và máy chủ chạy ứng dụng

WSGI và ASGI là các giao diện giữa ứng dụng Python và máy chủ ứng dụng. Chúng không phải tên của một dịch vụ lưu trữ hay một cơ sở dữ liệu.

Một sơ đồ triển khai web có thể là:

```mermaid
flowchart LR
    client["Client"] --> edge["Tiếp nhận HTTP và TLS"]
    edge --> server["Máy chủ tương thích WSGI hoặc ASGI"]
    server --> app["Ứng dụng Python"]
    app --> core["Nghiệp vụ dùng chung"]
    core --> db["Cơ sở dữ liệu"]
    core --> api["API ngoài qua adapter"]
    app --> queue["Hàng đợi hoặc kho công việc"]
    queue --> worker["Worker tác vụ nền"]
    worker --> core
```

Sơ đồ biểu diễn các quan hệ xử lý, không bảo đảm việc ghi dữ liệu và gửi hàng đợi là nguyên tử. Với công việc quan trọng, phải bổ sung cơ chế phối hợp đã nêu ở phần tác vụ nền. Lệnh CLI có thể gọi thẳng nghiệp vụ dùng chung mà không đi qua máy chủ HTTP.

WSGI phù hợp với mô hình xử lý web đồng bộ truyền thống. ASGI mô tả giao tiếp theo thông điệp bất đồng bộ và có thể phục vụ các kiểu kết nối như WebSocket. Việc hỗ trợ thực tế còn phụ thuộc framework, server và nền tảng phía trước.

Khi chọn, ghi chính xác:

- Ứng dụng xuất ra đối tượng WSGI hay ASGI nào?
- Lệnh khởi động của bản đóng gói là gì?
- Máy chủ được chọn có chạy trên hệ điều hành đích không?
- Nền tảng có chuyển tiếp loại kết nối ứng dụng cần không?
- Khi nhận tín hiệu dừng, ứng dụng có thời gian hoàn tất công việc và đóng tài nguyên không?

Đừng dùng máy chủ phát triển làm kế hoạch triển khai production chỉ vì một câu lệnh đã chạy được trên máy cá nhân.

### 5.2. Bất đồng bộ chỉ hữu ích khi chuỗi công việc phối hợp

Xét endpoint cần gọi ba API bên ngoài. Nếu các thao tác độc lập và client hỗ trợ bất đồng bộ, ứng dụng có thể chờ nhiều tác vụ I/O mà không dành một luồng riêng cho từng lần chờ.

Nhưng đoạn mã sau vẫn chặn luồng chạy nó:

```python
# Ví dụ minh họa lỗi thiết kế, không phải mẫu cần sao chép.
async def load_report():
    report = blocking_sdk.fetch_report()
    return report
```

Từ khóa `async` không biến `fetch_report()` đồng bộ thành thao tác không chặn. Cần chọn client tương thích hoặc đưa phần chặn sang cơ chế thực thi phù hợp, đồng thời giới hạn số công việc và tài nguyên.

Với tính toán CPU nặng, chỉ đổi sang bất đồng bộ không tự tạo thêm năng lực xử lý CPU. Có thể phải tách tiến trình, worker hoặc dịch vụ chuyên biệt theo số đo thực tế. Với một API CRUD có tải vừa phải và phần lớn phụ thuộc đồng bộ, mô hình đồng bộ rõ ràng có thể là quyết định hợp lý.

### 5.3. Tính tổng ngân sách tài nguyên

Giả sử một ví dụ triển khai có hai bản sao ứng dụng, mỗi bản sao ba tiến trình web, mỗi tiến trình được cấu hình tối đa năm kết nối cơ sở dữ liệu. Trần từ phần web là:

```text
2 bản sao × 3 tiến trình/bản sao × 5 kết nối/tiến trình = 30 kết nối
```

Đây là cách tính ngân sách theo giả định pool riêng cho từng tiến trình, không phải số kết nối lúc nào cũng đang mở. Còn phải cộng worker nền, công cụ quản trị và các tiến trình khác; chừa khả năng dự phòng theo giới hạn của cơ sở dữ liệu.

Tăng số worker để cải thiện độ trễ có thể làm hết kết nối. Chọn framework mà không lập ngân sách tài nguyên cho cấu hình triển khai sẽ bỏ sót rủi ro này.

## 6. Cổng bắt buộc trước, bảng điểm sau

Một phương án vi phạm điều kiện bắt buộc phải được loại hoặc thiết kế lại trước khi chấm điểm. Không để ưu điểm “dễ học” bù cho việc không chạy được trên nền tảng đích.

### 6.1. Các cổng loại trừ

Một danh sách phù hợp cho nhiều dự án:

- Có phiên bản hỗ trợ phiên bản Python và hệ điều hành đích.
- Tích hợp được với cơ sở dữ liệu và giao thức bắt buộc.
- Triển khai được theo giới hạn tiến trình, mạng, lưu trữ và gói native.
- Giấy phép và điều kiện sử dụng được bên có trách nhiệm chấp nhận.
- Có đường xử lý bản vá và rủi ro phụ thuộc phù hợp với ứng dụng.
- Có cách đáp ứng xác thực, phân quyền và bảo vệ dữ liệu yêu cầu.
- Có thể kiểm thử và phát hành bằng quy trình mà nhóm duy trì được.

Không suy luận “được dùng rộng rãi” thành “không cần kiểm tra giấy phép hoặc lỗ hổng”. Cần đánh giá cả phụ thuộc gián tiếp và extension được chọn, không chỉ tên framework ở trên cùng.

### 6.2. Chấm theo trọng số gắn với yêu cầu

Sau khi qua cổng bắt buộc, cho điểm từng phương án bằng cùng một thang đo. Một thang đơn giản:

- 1: thiếu nhiều phần, chi phí hoặc rủi ro cao.
- 3: đáp ứng được với mức bổ sung chấp nhận được.
- 5: đáp ứng tốt, có bằng chứng gần với điều kiện dự án.

Công thức với trọng số theo phần trăm:

```text
Điểm tổng = tổng(trọng số × điểm tiêu chí) / 100
```

Mỗi điểm nên có ghi chú về bằng chứng: kết quả bản mẫu, phép thử triển khai, kinh nghiệm thật của nhóm hay giả định chưa xác minh. Điểm số giúp lộ ra lý do lựa chọn, không tạo ra tính khách quan nếu dữ liệu đầu vào chỉ là cảm tính.

Cũng nên ghi mức tin cậy của từng đánh giá. Một điểm 5 do đo trên môi trường đích đáng tin hơn điểm 5 do đọc ví dụ giới thiệu.

## 7. Tình huống: ứng dụng vận hành đơn hàng nội bộ

Đây là tình huống minh họa độc lập dùng để thực hành phương pháp, không phải mô tả một hệ thống có thật.

### 7.1. Yêu cầu và giới hạn

Một nhóm ba người xây dựng ứng dụng Python cho nhân viên vận hành:

- Có tài khoản, phân quyền và màn hình sửa trạng thái đơn hàng.
- Dữ liệu lưu trong PostgreSQL.
- Có API JSON cho một hệ thống nội bộ khác.
- Gọi API kho hàng qua HTTPS để đọc tồn kho.
- Có lệnh CLI nhập dữ liệu đối soát từ tệp.
- Xuất báo cáo dài bằng worker riêng; cần theo dõi thành công hoặc thất bại.
- Nền tảng triển khai là container Linux, cho phép tiến trình web, worker và truy cập kho hàng đợi.
- Không có yêu cầu WebSocket ở lần phát hành đầu.
- Nhóm đã làm việc với Django; kinh nghiệm Flask ít hơn và chưa vận hành FastAPI.

Trước khi chọn, nhóm vẫn phải kiểm tra phiên bản Python được nền tảng hỗ trợ, giới hạn kết nối, driver và bộ phụ thuộc cụ thể. Giả sử ba phương án đều vượt qua các cổng bắt buộc, ta minh họa cách chấm như sau:

| Tiêu chí | Trọng số | Django và các thành phần bổ sung cần thiết | Flask và các thành phần bổ sung cần thiết | FastAPI và các thành phần bổ sung cần thiết |
|---|---:|---:|---:|---:|
| CRUD, tài khoản, quản trị nội bộ | 25% | 5 | 2 | 2 |
| Đáp ứng hợp đồng API và tích hợp | 20% | 4 | 4 | 5 |
| Phù hợp triển khai đã thử | 20% | 4 | 4 | 4 |
| Kinh nghiệm của nhóm | 15% | 4 | 3 | 2 |
| Khả năng kiểm thử, duy trì của bộ thành phần | 10% | 4 | 4 | 4 |
| Chi phí khởi đầu và học thêm | 10% | 3 | 4 | 4 |
| **Điểm tổng** | **100%** | **4,15/5** | **3,35/5** | **3,40/5** |

Các điểm trên là dữ kiện giả định để minh họa phép tính, không phải bảng xếp hạng công cụ. Ví dụ, điểm tổng của phương án Django là:

```text
(25×5 + 20×4 + 20×4 + 15×4 + 10×4 + 10×3) / 100 = 4,15
```

Phương án Django được ưu tiên ở tình huống này vì phần quản trị và kinh nghiệm sẵn có đóng góp đáng kể vào tổng chi phí hoàn thành. Quyết định không dựa trên kết luận rằng Django có hiệu năng tốt hơn mọi phương án khác.

### 7.2. Ghi rõ lựa chọn theo từng lớp

“Chọn Django” vẫn còn thiếu. Bản quyết định cần ghi tiếp:

| Lớp | Quyết định phải được hoàn tất |
|---|---|
| Web | Framework, phiên bản, các extension bắt buộc, hợp đồng lỗi và xác thực |
| Dữ liệu | ORM, driver PostgreSQL, transaction, giới hạn kết nối và migration |
| API ngoài | Client HTTP hoặc SDK, timeout, chống trùng, xác thực và kiểm thử |
| CLI | Điểm vào lệnh, đầu ra máy đọc được, mã thoát và dùng chung nghiệp vụ |
| Tác vụ nền | Hàng đợi, worker, lưu trạng thái, retry và khả năng xử lý lặp |
| Triển khai | WSGI/ASGI theo ứng dụng cụ thể, server, lệnh chạy và shutdown |
| Đóng gói | Metadata, phân nhóm phụ thuộc, quy trình tạo và cài artifact |
| Vận hành | Cấu hình ngoài mã nguồn, secret, log, health check và cảnh báo |

Ở lần phát hành đầu, nhóm có thể chọn luồng web đồng bộ nếu các tích hợp và tải kiểm chứng phù hợp, đồng thời tách báo cáo dài sang worker. Nếu xuất hiện yêu cầu kết nối thời gian thực, nhóm đánh giá lại giao diện phục vụ và hạ tầng liên quan. Không cần dự đoán mọi tương lai rồi xây cả kiến trúc phân tán ngay từ đầu.

### 7.3. Kiểm tra độ nhạy của quyết định

Hãy thử thay đổi yêu cầu hoặc trọng số:

- Nếu bỏ gần hết quản trị nội bộ và chuyển thành API chuyên biệt, tiêu chí tạo nên lợi thế ban đầu sẽ giảm trọng lượng.
- Nếu đội ngũ có kinh nghiệm vận hành ASGI và phải xử lý nhiều I/O đồng thời, chi phí học và rủi ro của một phương án API có thể giảm.
- Nếu nền tảng không cho chạy worker, việc xuất báo cáo cần giải pháp triển khai khác; đổi web framework một mình không giải quyết được.
- Nếu không tìm được driver tương thích với nền tảng, phương án phải quay lại cổng bắt buộc, không chỉ bị trừ một điểm.

Một quyết định tốt ghi được điều kiện nào làm nó hết phù hợp.

## 8. Sản phẩm mẫu: CLI kiểm tra tồn kho có thể đóng gói

Không cần che giấu toàn bộ framework sau hàng chục lớp trừu tượng. Chỉ cần đặt ranh giới ở nơi có lợi ích rõ: nghiệp vụ dùng chung, gọi dịch vụ ngoài, lưu trữ và các điểm khó kiểm thử.

Ví dụ dưới đây dùng Python 3.11 trở lên và chỉ sử dụng thư viện chuẩn. Quy tắc học tập là: mã hàng không rỗng; mỗi yêu cầu kiểm tra từ 1 đến 1.000 đơn vị. Ví dụ chỉ **đọc và so sánh tồn kho**, không giữ hàng hoặc bảo đảm đơn hàng sẽ được thực hiện.

**Kịch bản đầu-cuối:** Người vận hành cần một lệnh không tương tác để script kiểm tra `SKU-A` với số lượng `8`. Nguồn dữ liệu mẫu trả tồn `12` cho `SKU-A`, `0` cho `SKU-B` và mã chưa biết. Đầu ra là một dòng JSON trên stdout cùng mã thoát để script quyết định bước tiếp theo. Bộ mẫu hoàn chỉnh gồm mã nghiệp vụ, CLI, kiểm thử dưới đây và cấu hình đóng gói ở mục 8.4; không cần web framework, cơ sở dữ liệu hay dịch vụ mạng cho phạm vi này.

### 8.1. Nghiệp vụ không phụ thuộc web framework

```python
# src/stockcheck/core.py
from dataclasses import dataclass
from typing import Protocol


class InvalidRequest(ValueError):
    pass


class StockUnavailable(RuntimeError):
    """Adapter không đọc được tồn kho từ nguồn bên ngoài."""


class StockReader(Protocol):
    def available(self, sku: str) -> int:
        """Trả số tồn không âm, hoặc ném StockUnavailable."""
        raise NotImplementedError


@dataclass(frozen=True)
class Availability:
    sku: str
    requested: int
    available: int

    @property
    def sufficient(self) -> bool:
        return self.available >= self.requested


class AvailabilityService:
    def __init__(self, reader: StockReader) -> None:
        self._reader = reader

    def check(self, sku: str, quantity: int) -> Availability:
        sku = sku.strip()
        if not sku:
            raise InvalidRequest("Mã hàng không được rỗng")
        if not 1 <= quantity <= 1000:
            raise InvalidRequest("Số lượng phải từ 1 đến 1000")

        available = self._reader.available(sku)
        if available < 0:
            raise StockUnavailable("Nguồn tồn kho trả số âm")
        return Availability(sku, quantity, available)
```

`StockReader` là hợp đồng nội bộ. Adapter thật có trách nhiệm xác thực phản hồi API, quy đổi lỗi kỹ thuật thành `StockUnavailable` và trả đúng kiểu dữ liệu. Type hint không tự kiểm tra dữ liệu JSON ở thời điểm chạy.

Dịch vụ này không biết mã HTTP, request web, ORM hay đối tượng parser. Vì vậy CLI, endpoint web và worker có thể gọi cùng quy tắc.

### 8.2. Adapter CLI có hợp đồng đầu ra

```python
# src/stockcheck/cli.py
import argparse
import json
import sys
from dataclasses import asdict

from stockcheck.core import (
    AvailabilityService,
    InvalidRequest,
    StockUnavailable,
)


class DemoStock:
    """Nguồn thử nghiệm trong bộ nhớ, không dùng như tồn kho thực."""

    def available(self, sku: str) -> int:
        return {"SKU-A": 12, "SKU-B": 0}.get(sku, 0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra tồn kho mẫu")
    parser.add_argument("sku")
    parser.add_argument("quantity", type=int)
    args = parser.parse_args()

    service = AvailabilityService(DemoStock())
    try:
        result = service.check(args.sku, args.quantity)
    except InvalidRequest as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except StockUnavailable as exc:
        print(str(exc), file=sys.stderr)
        return 1

    payload = asdict(result)
    payload["sufficient"] = result.sufficient
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if result.sufficient else 3


if __name__ == "__main__":
    raise SystemExit(main())
```

Trong ví dụ này, mã thoát `0` là đủ tồn kho, `3` là không đủ, `2` là đầu vào sai và `1` là không đọc được nguồn dữ liệu. Đây là hợp đồng do ứng dụng đặt ra, không phải quy ước bắt buộc cho mọi CLI. `argparse` cũng dùng mã thoát `2` khi phân tích tham số thất bại.

Mã hàng không có trong dữ liệu mẫu được coi là tồn bằng không. Với hệ thống thật, cần quyết định rõ “không tồn tại mã hàng” có khác “tồn kho bằng không” hay không.

Khi thêm adapter web, nó cần chuyển dữ liệu request sang `sku` và `quantity`, kiểm tra kiểu và cấu trúc đầu vào, gọi dịch vụ rồi ánh xạ kết quả sang response. Nó cũng phải phân biệt lỗi đầu vào, thiếu tồn kho và lỗi upstream. Không trả toàn bộ exception nội bộ cho người gọi.

### 8.3. Một phép thử thể hiện giá trị của ranh giới

```python
# tests/test_core.py
import unittest

from stockcheck.core import AvailabilityService, InvalidRequest


class FixedStock:
    def available(self, sku: str) -> int:
        return 7


class AvailabilityTests(unittest.TestCase):
    def test_insufficient_stock(self) -> None:
        service = AvailabilityService(FixedStock())
        result = service.check("SKU-A", 8)
        self.assertFalse(result.sufficient)
        self.assertEqual(result.available, 7)

    def test_invalid_quantity(self) -> None:
        service = AvailabilityService(FixedStock())
        with self.assertRaises(InvalidRequest):
            service.check("SKU-A", 0)
```

Những phép thử này không cần web server hoặc API kho hàng. Chúng chứng minh được quy tắc cục bộ, nhưng không chứng minh adapter API thật xử lý đúng xác thực, timeout và schema. Vẫn cần kiểm thử tích hợp riêng cho các điểm đó.

Ranh giới cũng không nên quá rộng: tạo một giao diện “database tổng quát” bao trùm mọi khả năng ORM có thể tăng chi phí mà không giúp đổi công nghệ trong thực tế. Chọn điểm tách theo nhu cầu, không theo mục tiêu trừu tượng hóa mọi thứ.

### 8.4. Ghép thành artifact và kiểm chứng đầu ra

Tạo các tệp theo cấu trúc này, dùng nguyên mã ở mục 8.1–8.3; `__init__.py` là tệp rỗng:

```text
project/
├── pyproject.toml
├── src/
│   └── stockcheck/
│       ├── __init__.py
│       ├── core.py
│       └── cli.py
└── tests/
    └── test_core.py
```

Nội dung đầy đủ của `pyproject.toml` dùng setuptools:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "stockcheck-demo"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = []

[project.scripts]
stockcheck = "stockcheck.cli:main"

[tool.setuptools.packages.find]
where = ["src"]
```

Ví dụ thao tác trong shell Linux, bắt đầu ở thư mục `project/` chứa các tệp đã tạo. Công cụ `build` và setuptools là phụ thuộc phục vụ xây dựng, không phải phụ thuộc runtime của CLI. Các lệnh cài đặt cần nguồn gói được phép truy cập trong môi trường học tập.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install build
python -m pip install -e .
python -m unittest discover -s tests -v
python -m build --wheel
python -m venv /tmp/stockcheck-check
/tmp/stockcheck-check/bin/python -m pip install dist/stockcheck_demo-0.1.0-py3-none-any.whl
cd /tmp
/tmp/stockcheck-check/bin/stockcheck SKU-A 8
printf 'exit=%s\n' "$?"
```

Chọn đường dẫn môi trường sạch khác nếu `/tmp/stockcheck-check` đã tồn tại. Chạy từ `/tmp` giúp phát hiện trường hợp import chỉ hoạt động vì đang đứng trong kho mã nguồn. Kết quả mong đợi của lệnh cuối, dựa trên dữ liệu mẫu chứ không phải số liệu đo thực tế:

```text
{"sku": "SKU-A", "requested": 8, "available": 12, "sufficient": true}
exit=0
```

Các nhánh biên có đầu ra xác định:

| Lệnh hoặc nguồn dữ liệu | Kết quả mong đợi | Ý nghĩa |
|---|---|---|
| `stockcheck SKU-B 1` | JSON có `available: 0`, `sufficient: false`; mã thoát `3` | Không đủ hàng là kết quả nghiệp vụ, không phải lỗi kết nối |
| `stockcheck SKU-A 0` | Thông báo số lượng sai trên stderr; stdout rỗng; mã `2` | Chặn đầu vào ngoài miền trước khi đọc tồn kho |
| `stockcheck " " 1` | Thông báo mã rỗng trên stderr; mã `2` | Chuẩn hóa khoảng trắng trước khi kiểm tra |
| Adapter thật ném `StockUnavailable` hoặc trả số âm | CLI ghi lỗi trên stderr và trả mã `1` | Không chuyển lỗi nguồn dữ liệu thành kết luận “hết hàng” |
| `stockcheck UNKNOWN 1` | Tồn `0`, `sufficient: false`, mã `3` | Quy ước riêng của nguồn mẫu; hệ thống thật phải chốt nghĩa mã không tồn tại |

Để tự kiểm chứng nhánh lỗi nguồn mà không gọi mạng, thêm một fake có phương thức `available` ném `StockUnavailable`, rồi kiểm tra `AvailabilityService.check` truyền lỗi đó ra cho adapter CLI xử lý. Các phép thử đơn vị không thay thế phép thử adapter thật khi bổ sung API kho hàng.

### 8.5. Phân tích lựa chọn thiết kế

1. **Chọn `argparse`, chưa thêm web framework:** Yêu cầu chỉ là một lệnh được script gọi; thư viện chuẩn đã giải quyết tham số, trợ giúp và lỗi cú pháp mà không tăng phụ thuộc runtime.
2. **Đặt `StockReader` tại ranh giới nguồn dữ liệu:** Nghiệp vụ chỉ so sánh số tồn, không cần biết API hay ORM; fake nhỏ giúp kiểm thử quy tắc mà không cần server. Đây là ranh giới có ích, không phải lớp bọc mọi khả năng của một framework.
3. **Tách stdout, stderr và mã thoát:** JSON ổn định cho máy đọc; thông báo lỗi không làm hỏng JSON. Mã `3` khác mã `1` để script không nhầm thiếu hàng với lỗi upstream và quyết định thử lại sai.
4. **Phát hành qua điểm vào của wheel:** Người dùng gọi `stockcheck` mà không cần biết đường dẫn mã nguồn. Kiểm tra môi trường sạch chứng minh packaging tốt hơn việc chỉ chạy `cli.py` tại máy phát triển; vẫn chưa chứng minh tính đúng của API thật.

Nếu cần giữ hàng, ví dụ phải thay đổi hợp đồng nghiệp vụ và kiểm chứng giao dịch hoặc API đặt giữ với cơ chế chống trùng. Không dùng kết quả đọc tồn của CLI này làm bảo đảm rằng một đơn hàng đã được giữ hàng thành công.

## 9. Kiểm chứng bằng một lát cắt xuyên suốt

Bản mẫu để lựa chọn công nghệ nên đi qua các phần khó nhất của dự án, không chỉ khởi động thành công framework.

Với tình huống đơn hàng, lát cắt có thể gồm:

1. Một người dùng có quyền phù hợp đăng nhập.
2. Một endpoint nhận yêu cầu theo schema đã định.
3. Đọc hoặc cập nhật một bản ghi trong cơ sở dữ liệu đích.
4. Gọi API kho hàng với timeout có chủ đích.
5. Ghi nhận hoặc xếp một tác vụ báo cáo.
6. Worker xử lý, cập nhật kết quả và chịu được việc giao lại cùng mã công việc.
7. Một lệnh CLI gọi nghiệp vụ liên quan từ cùng bản đóng gói.
8. Artifact được cài hoặc chạy trên môi trường gần với triển khai thật.

### 9.1. Các phép thử nên có trước khi chốt

| Phép thử | Điều cần quan sát |
|---|---|
| Cài sạch | Có phụ thuộc ngầm vào máy phát triển, compiler hoặc tệp ngoài artifact không? |
| Khởi động web và worker riêng | Có dùng chung mã nhưng tách đúng vòng đời và cấu hình không? |
| API ngoài trả chậm hoặc lỗi | Có timeout, phản hồi lỗi rõ ràng và không treo vô hạn không? |
| Cơ sở dữ liệu gián đoạn | Có giải phóng tài nguyên, tránh lộ secret và phục hồi có kiểm soát không? |
| Worker nhận lại cùng công việc | Có tạo hiệu ứng trùng hoặc làm sai trạng thái không? |
| Dừng tiến trình khi có công việc | Công việc đang chạy được hoàn tất, giao lại hoặc ghi nhận thế nào? |
| Nâng schema dữ liệu | Bản ứng dụng cũ và mới có tương thích trong cửa sổ triển khai không? |
| Tải đại diện | Độ trễ, tỷ lệ lỗi, RAM, CPU và số kết nối thay đổi ra sao? |

Ghi lại môi trường và cách chạy phép thử để người khác tái hiện. Nếu một điều chưa được kiểm chứng, đánh dấu là rủi ro còn mở thay vì chuyển nó thành khẳng định.

### 9.2. Tránh so sánh hiệu năng sai phạm vi

Không so framework A có truy vấn cơ sở dữ liệu với framework B chỉ trả một chuỗi rồi kết luận B phù hợp hơn. Các phép đo phải có cùng nghiệp vụ, dữ liệu, cấu hình bảo mật và giới hạn tài nguyên tương đương.

Ngoài thời gian phản hồi, cần xét mức tiêu thụ bộ nhớ, số kết nối, tỷ lệ lỗi, thời gian khởi động và công sức vận hành. Một phương án nhanh trong benchmark nhưng khó theo dõi lỗi hoặc không phù hợp mô hình phát hành vẫn có thể thua về tổng thể.

## 10. Phụ thuộc và đóng gói là một phần của quyết định

### 10.1. Quản lý phụ thuộc theo cách ứng dụng được phân phối

Phân biệt:

- **Phụ thuộc trực tiếp:** ứng dụng chủ động khai báo và sử dụng.
- **Phụ thuộc gián tiếp:** được kéo vào qua các gói khác.
- **Phụ thuộc phát triển:** công cụ kiểm thử, kiểm tra kiểu, định dạng hoặc xây dựng.
- **Phụ thuộc hệ thống:** thư viện native, gói hệ điều hành hoặc chương trình bên ngoài Python.

Đối với ứng dụng triển khai nội bộ, cần một cơ chế ghi nhận tập phiên bản đã giải quyết để tái tạo môi trường. Đối với thư viện phát hành cho người khác, miền phiên bản hỗ trợ và thử nghiệm tương thích thường có ý nghĩa khác với việc khóa môi trường của một ứng dụng cụ thể.

Tệp khai báo phụ thuộc và tệp khóa không thay thế nhau. Một bên mô tả yêu cầu, bên kia ghi nhận lời giải phiên bản theo công cụ và nền tảng sử dụng. Vẫn phải kiểm tra việc cài đặt trên nền tảng đích, nhất là khi có wheel theo hệ điều hành hoặc kiến trúc CPU.

Ít phụ thuộc có thể giảm gánh nặng quản lý, nhưng tự viết lại chức năng bảo mật hoặc giao thức phức tạp cũng tạo rủi ro. Đánh giá phần việc thực sự tiết kiệm được và trách nhiệm bảo trì chuyển về nhóm.

### 10.2. Minh họa điểm vào CLI trong gói Python

Cấu trúc thư mục và khai báo setuptools đầy đủ đã được ghép vào sản phẩm mẫu ở mục 8.4. Điểm vào được khai báo bằng `stockcheck = "stockcheck.cli:main"` trong bảng `[project.scripts]`.

Khai báo này phục vụ ví dụ chỉ dùng thư viện chuẩn, không phải cấu hình khóa phụ thuộc hoàn chỉnh cho production. Mức phiên bản trong `build-system` là yêu cầu của ví dụ; dự án thật phải chọn và ghi nhận công cụ xây dựng đã kiểm chứng.

Điểm vào `stockcheck` cho phép người dùng chạy lệnh sau khi cài gói. Không cần yêu cầu họ đứng trong thư mục mã nguồn và chạy một đường dẫn tệp nội bộ. Khi phát hành, cần thử cài wheel vào môi trường sạch và chạy lệnh từ một thư mục khác để phát hiện thiếu tệp hoặc sai cách import.

Nếu ứng dụng có web và worker, chúng có thể dùng chung gói nghiệp vụ nhưng có điểm vào và cấu hình chạy riêng. Secret như mật khẩu cơ sở dữ liệu hoặc token API phải được cung cấp bằng cơ chế cấu hình phù hợp, không đóng cứng vào wheel hoặc container image.

## 11. Ghi quyết định để người khác có thể xem lại

Một bản ghi quyết định ngắn nên đủ các nội dung sau:

```text
Bối cảnh:
Ứng dụng làm gì, ai sử dụng, triển khai ở đâu?

Điều kiện bắt buộc:
Python/OS, dữ liệu, giao thức, giới hạn hạ tầng, yêu cầu bảo mật.

Các phương án:
Bộ thành phần đầy đủ, không chỉ tên web framework.

Bằng chứng:
Lát cắt đã thử, môi trường, kết quả đo, điểm còn chưa xác minh.

Quyết định:
Chọn phương án nào và những lý do quan trọng nhất.

Đánh đổi:
Chi phí chấp nhận, phụ thuộc tăng thêm, điểm cần theo dõi.

Cách triển khai và phát hành:
Artifact, lệnh chạy, migration, cấu hình và kiểm tra sau phát hành.

Điều kiện xem lại:
Yêu cầu thay đổi hoặc giới hạn quan sát được nào khiến cần đánh giá lại?
```

Ví dụ kết luận cho tình huống đơn hàng:

> Ưu tiên bộ thành phần dựa trên Django cho bản phát hành đầu vì ứng dụng cần nhiều chức năng quản trị và nhóm đã có kinh nghiệm. Giữ nghiệp vụ nhập liệu và kiểm tra tồn kho độc lập với HTTP để CLI và worker sử dụng lại. Triển khai tác vụ báo cáo bằng worker riêng. Việc chốt phiên bản, driver, server và công cụ hàng đợi phụ thuộc kết quả lát cắt trên môi trường đích. Xem lại nếu xuất hiện yêu cầu kết nối thời gian thực hoặc số đo cho thấy mô hình hiện tại không đáp ứng tải.

Bản ghi này thể hiện phần đã quyết định và phần còn cần kiểm chứng, thay vì biến một hướng lựa chọn thành cam kết rằng mọi thành phần đã sẵn sàng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hậu quả | Cách sửa cụ thể |
|---|---|---|
| Chọn theo mức độ nổi tiếng | Không gắn với dữ liệu và hạ tầng thật | Viết điều kiện bắt buộc và lát cắt kiểm chứng trước |
| Chọn chỉ vì ví dụ ít dòng | Chi phí xác thực, lỗi, migration bị bỏ sót | So cả đường đi từ request đến triển khai |
| Coi `async` là bảo đảm nhanh hơn | Đoạn chặn làm nghẽn luồng, tài nguyên ngoài quá tải | Xem cả chuỗi I/O, giới hạn đồng thời và đo tải đại diện |
| Ghép extension mà không quản lý phiên bản | Xung đột hoặc khó nâng cấp | Ghi phiên bản framework, extension và phụ thuộc gián tiếp đã giải quyết; thử nâng cấp trên CI trước khi phát hành |
| Dùng tác vụ trong tiến trình cho công việc bắt buộc | Mất công việc khi restart | Lưu công việc bền vững, chạy worker riêng, dùng mã công việc để chống trùng và thử dừng worker giữa chừng |
| Chỉ chạy thử ở máy phát triển | Thiếu wheel, thư viện native hoặc cấu hình khi phát hành | Cài wheel trong môi trường sạch trên nền tảng đích, chạy từ ngoài kho mã và kiểm tra driver native |
| Để nghiệp vụ phụ thuộc request web | CLI và worker phải sao chép hoặc giả lập HTTP | Tách giao diện vào/ra khỏi quy tắc dùng chung |
| Chọn phương án dễ thay thế mọi thứ | Tạo lớp trừu tượng tốn kém chưa có nhu cầu | Tách ở các ranh giới có lợi ích kiểm thử hoặc tích hợp cụ thể |
| Coi rollback mã là rollback toàn hệ thống | Schema hoặc tác động bên ngoài không quay về trạng thái cũ | Lập kế hoạch tương thích dữ liệu và phương án phục hồi riêng |

## Bài thực hành

### Bài tập 1: Công cụ nhập dữ liệu không có web

Một nhóm cần CLI đọc tệp CSV, kiểm tra từng dòng rồi ghi vào PostgreSQL. CLI chạy hằng đêm qua bộ lập lịch. Người vận hành cần báo cáo số dòng thành công và thất bại; chạy lại cùng tệp không được nhân đôi dữ liệu. Không có yêu cầu HTTP.

Hãy đề xuất:

1. Có cần web framework không? Vì sao?
2. Những hợp đồng nào của CLI phải chốt trước khi chọn thư viện phân tích lệnh?
3. Cách chọn driver, transaction và kiểm thử cơ sở dữ liệu.
4. Một lát cắt chứng minh việc cài gói và chạy lại an toàn.

### Bài tập 2: API có thư viện tích hợp đồng bộ bắt buộc

Một API tổng hợp dữ liệu phải dùng SDK đồng bộ do nhà cung cấp quy định. Nền tảng cho phép chạy container và nhiều tiến trình. Nhóm đang cân nhắc đổi mọi endpoint sang `async def` để giảm độ trễ.

Hãy chỉ ra:

1. Vì sao thay cú pháp chưa chứng minh được lợi ích?
2. Những phương án xử lý phần chặn và giới hạn tài nguyên cần thử.
3. Các số đo và kiểu lỗi phải thu thập trước khi chốt.

### Bài tập 3: Ngân sách kết nối và trường hợp quá giới hạn

Cơ sở dữ liệu cho tối đa `40` kết nối; phải để trống `4` kết nối dự phòng. Có `2` bản sao web, mỗi bản sao `3` tiến trình, mỗi tiến trình có pool tối đa `5` kết nối. Hai worker nền có pool tối đa `4` kết nối mỗi worker; công cụ quản trị dùng tối đa `4` kết nối. Giả sử mỗi pool thuộc riêng một tiến trình và không có kết nối overflow.

Hãy tính trần cấu hình ban đầu, kết luận đạt hay không sau khi chừa dự phòng, rồi đề xuất một thay đổi chỉ ở pool web sao cho giữ nguyên số tiến trình và không vượt giới hạn. Đầu ra cần công thức, cấu hình mới và một phép thử để xác minh rằng giảm pool không gây chờ vô hạn.

### Bài tập 4: Lập bảng quyết định tổng hợp

Tình huống độc lập: nhóm hai người quen Flask cần ứng dụng nội bộ có tài khoản, phân quyền, CRUD HTML, API đọc dữ liệu, CLI nhập tệp và báo cáo dài. Triển khai Linux với Python 3.11, PostgreSQL, cho phép web và worker riêng; chưa cần WebSocket. Đây là dữ kiện giả định để lập kế hoạch, chưa có kết quả đo. Xem xét hai bộ thành phần ứng viên:

- **A:** Flask, thành phần xác thực và phân quyền do nhóm lựa chọn, SQLAlchemy, Alembic, Psycopg, HTTPX đồng bộ, `argparse`, Celery với Redis, máy chủ WSGI Gunicorn.
- **B:** Django với xác thực, ORM và migration tích hợp, Psycopg, HTTPX đồng bộ, `argparse`, Celery với Redis, máy chủ WSGI Gunicorn.

Viết ít nhất ba điều kiện bắt buộc, năm tiêu chí có trọng số tổng bằng 100% và bảng điểm cho hai phương án có bộ thành phần đầy đủ. Với mỗi điểm số, ghi bằng chứng hoặc nhãn “giả định”; phần xác thực của A chưa chốt phải được ghi là rủi ro mở, không mặc định đã đáp ứng. Kết thúc bằng ba phép thử tích hợp hoặc triển khai và một điều kiện rõ ràng khiến bạn xem xét lại quyết định. Không cần cài các công cụ để làm bài lập kế hoạch này.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Không có yêu cầu HTTP thì không cần thêm web framework chỉ để tổ chức mã. Cần xác định mã thoát, đầu ra báo cáo, cách nhận cấu hình và cách xử lý tệp một phần. Chống trùng phải dựa trên định danh nghiệp vụ và ràng buộc dữ liệu phù hợp, không chỉ ghi nhớ tên tệp trong RAM. Lát cắt nên cài artifact vào môi trường sạch, nhập dữ liệu vào PostgreSQL thử nghiệm rồi chạy lại để kiểm chứng không tạo bản ghi trùng. Cần kiểm tra cả trường hợp một lần nhập dừng giữa chừng.

Một đầu ra phù hợp là JSON chứa số dòng thành công, lỗi và trùng; log chẩn đoán đi stderr, mã thoát của lần nhập có lỗi được chốt rõ. Dùng driver PostgreSQL tương thích nền tảng, ghi nhận phiên bản và thử trên PostgreSQL thật. Chọn transaction cho cả tệp nếu yêu cầu “tất cả hoặc không gì”; nếu cho phép nhận từng lô thì phải lưu kết quả từng lô và có khóa duy nhất theo định danh bản ghi. Hai cách này xử lý khôi phục khác nhau nên không thể chỉ ghi “có transaction” mà bỏ qua đơn vị commit.

**Bài 2:** SDK đồng bộ vẫn chặn nếu gọi trực tiếp trong phần thực thi bất đồng bộ. Có thể thử mô hình đồng bộ với số worker phù hợp hoặc cô lập phần chặn bằng cơ chế thực thi ngoài luồng xử lý bất đồng bộ; công việc dài có thể cần worker riêng. Các phương án đều phải giới hạn mức đồng thời và xét an toàn luồng của SDK. So sánh độ trễ, tỷ lệ lỗi, mức dùng CPU/RAM, số kết nối và hành vi khi upstream chậm dưới cùng tải. Không kết luận chỉ từ một request thành công.

Thu thập riêng timeout, lỗi xác thực, phản hồi sai schema và lỗi mạng; đặt deadline hữu hạn, không để SDK chiếm tài nguyên vô thời hạn. Dùng dữ liệu, số người gọi đồng thời và giới hạn container giống nhau khi so sánh để không nhầm lợi ích cấu hình với lợi ích của mô hình lập trình.

**Bài 3:** Trần ban đầu là `2 × 3 × 5 + 2 × 4 + 4 = 42` kết nối. Ngân sách sau dự phòng là `40 − 4 = 36`, nên vượt `6`. Giảm pool mỗi tiến trình web từ `5` xuống `4` cho `2 × 3 × 4 + 8 + 4 = 36`, cộng `4` dự phòng đúng `40`. Đây là cấu hình ứng viên, chưa phải chứng minh hiệu năng. Kiểm thử tải đại diện với thời gian chờ lấy kết nối hữu hạn; theo dõi số kết nối, thời gian chờ pool, độ trễ và lỗi timeout để bảo đảm ứng dụng không treo khi pool bận. Tăng worker sau đó phải tính lại ngân sách.

**Bài 4:** Các cổng có thể là cài được trên Linux/Python 3.11, truy cập PostgreSQL đích và đáp ứng phân quyền nghiệp vụ với web/worker tách riêng. Kiểm tra giấy phép và tương thích phiên bản là điều kiện bổ sung, không suy ra từ tên công cụ. A phải làm rõ thành phần xác thực trước khi khẳng định qua cổng; chưa đủ bằng chứng thì bảng dưới chỉ là so sánh có điều kiện, chưa phải quyết định phát hành.

| Tiêu chí | Trọng số | A | B | Cơ sở của điểm |
|---|---:|---:|---:|---|
| Độ đầy đủ chức năng nghiệp vụ | 30% | 3 | 5 | Giả định B cần ghép ít phần hơn; phải kiểm tra phân quyền thật |
| Kinh nghiệm nhóm | 25% | 5 | 2 | Có dữ kiện nhóm quen Flask; mức điểm cụ thể vẫn là giả định |
| Khả năng triển khai | 20% | 4 | 4 | Giả định có điều kiện, cần thử driver, server và worker |
| Kiểm thử và duy trì | 15% | 4 | 4 | Giả định, chưa có lát cắt và chi phí nâng cấp đo được |
| Chi phí khởi đầu | 10% | 4 | 3 | Giả định dựa trên thời gian học thêm, cần kiểm chứng bằng bản mẫu |
| **Điểm tổng** | **100%** | **3,95** | **3,70** | Không thay thế cổng bắt buộc |

Có thể ưu tiên thử A trước nhờ kinh nghiệm, nhưng không tuyên bố A sẵn sàng khi xác thực chưa chốt. Ba phép thử gồm: cài wheel và driver trên container sạch; thử đăng nhập và truy cập trái quyền với PostgreSQL thật; dừng rồi giao lại tác vụ báo cáo để kiểm tra khôi phục và chống trùng. Xem lại nếu phần xác thực của A không đáp ứng phân quyền hoặc chi phí ghép vượt lợi ích kinh nghiệm. Phương án vi phạm điều kiện bắt buộc không được thắng nhờ điểm tổng. Hai phương án phải được đánh giá trên cùng yêu cầu. Nếu đổi nhỏ một trọng số làm kết quả đảo ngược, nên ghi rõ quyết định nhạy với ưu tiên nào và bổ sung bằng chứng cho tiêu chí đó.

</details>

## Câu hỏi tự kiểm tra

1. Khác biệt về quyền điều phối giữa thư viện và framework ảnh hưởng gì đến trách nhiệm của nhóm phát triển?
2. Vì sao một phương án đạt điểm tổng cao vẫn có thể phải bị loại?
3. `async def` gọi một SDK đồng bộ có tự biến thao tác đó thành không chặn không? Cần kiểm chứng thêm điều gì?
4. WSGI hoặc ASGI khác máy chủ ứng dụng như thế nào, và điều gì phải xét nếu sản phẩm cần WebSocket?
5. Khi API tạo giao dịch bị timeout, vì sao không nên tự động gửi lại ngay với một mã yêu cầu mới?
6. Cài được wheel trong môi trường sạch chứng minh điều gì và chưa chứng minh điều gì về tích hợp?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Với thư viện, ứng dụng chủ động gọi chức năng; với framework, ứng dụng tham gia vòng đời do framework điều phối. Nhóm phải biết phần nào đã được công cụ chịu trách nhiệm và phần nào vẫn cần tự thiết kế như timeout, migration hoặc quy tắc phân quyền.
2. Điểm tổng chỉ so sánh các đánh đổi của phương án đã qua cổng bắt buộc. Không cài được driver trên nền tảng đích hoặc không đáp ứng phân quyền thì ưu điểm dễ học không bù được việc không triển khai đúng yêu cầu.
3. Không. Lời gọi đồng bộ vẫn có thể chặn luồng thực thi; cần kiểm chứng khả năng dùng client không chặn hoặc cô lập phần chặn, an toàn luồng, giới hạn đồng thời và hành vi khi upstream chậm dưới tải đại diện.
4. WSGI/ASGI là giao diện giữa ứng dụng và server; server là thành phần thực thi giao diện và nhận kết nối. Với WebSocket, phải xác minh hỗ trợ ASGI phù hợp của framework và server, cùng khả năng chuyển tiếp kết nối của hạ tầng phía trước, không chỉ đổi tên server trong tài liệu.
5. Timeout không chứng minh giao dịch chưa được thực hiện. Một mã mới có thể tạo giao dịch thứ hai; cần dùng khóa chống trùng theo hợp đồng đối tác hoặc tra cứu/đối soát trạng thái trước khi thử lại có kiểm soát.
6. Nó cung cấp bằng chứng rằng artifact chứa các thành phần cần thiết để cài, import và gọi điểm vào trong môi trường thử. Nó chưa chứng minh API thật, quyền truy cập, schema, giao dịch hay tải production đúng; các phần đó cần kiểm thử tích hợp và triển khai riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ người gọi ứng dụng, hợp đồng đầu vào/đầu ra và cách biểu diễn lỗi của CLI hoặc API.
- [ ] Tách điều kiện bắt buộc khỏi tiêu chí có trọng số; không chấm thắng phương án còn vi phạm cổng.
- [ ] Liệt kê đủ framework, extension, driver, client, worker và server cùng phiên bản dự kiến kiểm chứng.
- [ ] Đối chiếu Python, hệ điều hành, CPU và phụ thuộc native với môi trường đích bằng phép thử cài sạch.
- [ ] Xác minh giao diện WSGI/ASGI, lệnh khởi động và hỗ trợ kết nối cần dùng trên toàn đường triển khai.
- [ ] Ghi timeout, giới hạn đồng thời, quy tắc retry và cách phân biệt lỗi upstream với kết quả nghiệp vụ.
- [ ] Tính trần kết nối cho mọi bản sao web, worker và công cụ quản trị, có ngân sách dự phòng và không bỏ sót overflow.
- [ ] Kiểm tra chống trùng khi chạy lại CLI hoặc giao lại tác vụ; công việc quan trọng có cơ chế lưu bền vững.
- [ ] Cài artifact ở môi trường sạch, chạy ngoài kho mã nguồn và không đưa secret vào wheel hoặc image.
- [ ] Lưu kết quả lát cắt tích hợp, các giả định chưa xác minh, đánh đổi và điều kiện xem lại quyết định.

## Kết luận

Lựa chọn thư viện hoặc framework là lựa chọn cách phân chia trách nhiệm giữa mã ứng dụng, công cụ và hệ thống vận hành. Hãy đi từ hợp đồng sử dụng, ràng buộc tích hợp và môi trường triển khai; lọc điều kiện bắt buộc; so sánh bộ thành phần; rồi kiểm chứng bằng một lát cắt có dữ liệu, API, tác vụ và artifact thật.

Kết quả cần có không chỉ là tên công cụ, mà là một quyết định có lý do, bằng chứng, đánh đổi và điều kiện xem lại. Cách làm này giúp ứng dụng Python phát triển từ CLI đến dịch vụ web mà vẫn giữ được khả năng kiểm thử, đóng gói và vận hành có kiểm soát.

## Tài liệu tham khảo

- [Python: argparse](https://docs.python.org/3/library/argparse.html)  
  Tra cứu phân tích tham số, lệnh con, thông báo trợ giúp và hành vi báo lỗi của CLI dùng thư viện chuẩn.
- [Django Documentation](https://docs.djangoproject.com/)  
  Tra cứu xác thực, ORM, migration, quản trị và hướng dẫn triển khai theo phiên bản Django dự định dùng.
- [Flask Documentation](https://flask.palletsprojects.com/)  
  Tra cứu cấu trúc ứng dụng, extension và mục triển khai production để đánh giá công sức ghép thành phần.
- [FastAPI Documentation](https://fastapi.tiangolo.com/)  
  Tra cứu validation, dependency, mô hình đồng bộ/bất đồng bộ và triển khai API để kiểm tra yêu cầu cụ thể.
- [ASGI Documentation](https://asgi.readthedocs.io/)  
  Tra cứu đặc tả giao diện ứng dụng–server và các giao thức được mô tả, nhất là HTTP, WebSocket và vòng đời ứng dụng.
- [Python Packaging User Guide](https://packaging.python.org/)  
  Tra cứu cấu trúc `pyproject.toml`, điểm vào lệnh, xây dựng wheel và quy trình cài đặt artifact.
