# Phân biệt test một luồng nghiệp vụ với test toàn bộ hệ thống

Một người mua hoàn tất đặt hàng thành công là bằng chứng cho thấy một hành trình quan trọng đã hoạt động trong điều kiện được kiểm tra. Tuy nhiên, điều đó chưa chứng minh toàn bộ hệ thống thương mại điện tử đáp ứng mọi yêu cầu. Hệ thống còn có tìm kiếm, quản lý tài khoản, tồn kho, hoàn tiền, phân quyền, xử lý lỗi, hiệu năng, bảo mật và nhiều luồng khác. Ngược lại, một bài kiểm thử tập trung vào một luồng nghiệp vụ vẫn có thể đi qua nhiều dịch vụ và hệ thống ngoài nếu hành trình đó cần chúng.

Vì vậy, cần phân biệt **kiểm thử một luồng nghiệp vụ** (*business flow testing*) với **kiểm thử toàn bộ hệ thống** (*system testing*). Điểm khác biệt chính nằm ở mục tiêu và phạm vi kiểm thử. Kiểm thử luồng nghiệp vụ tập trung vào một mục tiêu nghiệp vụ và chuỗi hành động cần thiết để đạt mục tiêu đó. Kiểm thử hệ thống đánh giá hệ thống tích hợp như một sản phẩm hoàn chỉnh trong phạm vi đã xác định, đối chiếu nhiều loại yêu cầu và rủi ro.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, việc phân biệt hai phạm vi giúp nhóm chuyển yêu cầu thành test case có đầu vào, kỳ vọng và khả năng truy vết rõ ràng. Nó cũng giúp chọn đúng mức kiểm thử, dữ liệu, môi trường và độ bao phủ thay vì suy ra rằng một hành trình thành công đại diện cho chất lượng của toàn bộ sản phẩm.

## 1. Luồng nghiệp vụ là gì?

Luồng nghiệp vụ (*business flow*) là chuỗi hoạt động, quyết định và kết quả mà một hoặc nhiều tác nhân thực hiện để đạt một mục tiêu nghiệp vụ. Luồng có thể đi qua một chức năng, nhiều dịch vụ hoặc nhiều hệ thống.

Ví dụ, luồng đặt hàng trực tuyến có thể gồm:

1. Người mua chọn sản phẩm.
2. Hệ thống kiểm tra sản phẩm và tồn kho.
3. Người mua xác nhận giỏ hàng và địa chỉ giao.
4. Hệ thống tính thuế, phí và tổng tiền.
5. Người mua chọn phương thức thanh toán.
6. Cổng thanh toán xác nhận giao dịch.
7. Hệ thống tạo đơn hàng và xác nhận đặt hàng.
8. Dịch vụ kho tiếp nhận yêu cầu xử lý.

Mục tiêu nghiệp vụ của luồng là tạo được đơn hàng hợp lệ và xác nhận kết quả cho người mua. Một test case cho luồng này cần kiểm tra các bước và quy tắc có ảnh hưởng đến mục tiêu đó, chẳng hạn tổng tiền, trạng thái thanh toán, trạng thái đơn và việc giữ hàng.

Một luồng nghiệp vụ thường có nhiều nhánh:

- Luồng chính: tất cả điều kiện đều đạt và người dùng hoàn tất mục tiêu.
- Luồng thay thế: người dùng chọn phương thức khác hoặc hệ thống áp dụng một quy tắc khác.
- Luồng ngoại lệ: tồn kho không đủ, thanh toán bị từ chối hoặc dịch vụ phụ thuộc không sẵn sàng.
- Luồng khôi phục: người dùng thử lại, đổi phương thức hoặc tiếp tục sau khi lỗi được xử lý.

Không nên chỉ mô tả các bước giao diện. Một luồng nghiệp vụ cần nêu mục tiêu, tác nhân, điều kiện, quy tắc quyết định, kết quả và các tác động nghiệp vụ có liên quan.

## 2. Kiểm thử một luồng nghiệp vụ là gì?

Kiểm thử luồng nghiệp vụ (*business flow testing*) xác minh rằng một chuỗi hoạt động cụ thể đáp ứng mục tiêu và quy tắc nghiệp vụ đã xác định. Phạm vi thường được giới hạn bởi điểm bắt đầu, điểm kết thúc, các tác nhân tham gia và các kết quả cần quan sát.

Ví dụ, kiểm thử luồng đặt hàng có thể bắt đầu khi giỏ hàng đã có sản phẩm và kết thúc khi đơn được tạo, thanh toán được xác nhận và kết quả được trả về. Test có thể đi qua giao diện, API, dịch vụ đơn hàng, dịch vụ tồn kho và cổng thanh toán giả lập hoặc thật tùy mục tiêu.

Một luồng nghiệp vụ có thể được kiểm tra ở nhiều mức:

- Ở mức đơn vị, kiểm tra quy tắc tính tổng tiền hoặc điều kiện chấp nhận đơn.
- Ở mức API, kiểm tra chuỗi thao tác qua các endpoint liên quan.
- Ở mức tích hợp, kiểm tra trao đổi giữa đơn hàng, tồn kho và thanh toán.
- Ở mức đầu-cuối, kiểm tra hành trình người mua qua giao diện và các thành phần tích hợp cần thiết.

Do đó, “kiểm thử luồng nghiệp vụ” mô tả mục tiêu và phạm vi theo hành trình; nó không tự xác định duy nhất một mức kiểm thử hoặc một công cụ.

### Những câu hỏi một bài kiểm thử luồng cần trả lời

- Tác nhân nào đang thực hiện mục tiêu?
- Luồng bắt đầu tại sự kiện hoặc trạng thái nào?
- Những điều kiện và quy tắc nào quyết định nhánh xử lý?
- Các bước nào cần xảy ra và theo thứ tự nào?
- Luồng kết thúc khi nào và kết quả nghiệp vụ là gì?
- Dữ liệu nào phải được tạo, cập nhật hoặc giữ nguyên?
- Nếu một bước thất bại, luồng dừng, thử lại, hoàn tác hay tiếp tục theo chính sách nào?
- Có những hệ thống ngoài hoặc thành phần nào tham gia?

Nếu chưa xác định được điểm bắt đầu và kết thúc, nhóm có thể vô tình kiểm tra quá rộng hoặc bỏ sót một phần quan trọng của hành trình.

## 3. Kiểm thử toàn bộ hệ thống là gì?

Kiểm thử hệ thống (*system testing*) đánh giá hệ thống đã tích hợp như một tổng thể so với các yêu cầu hệ thống và tiêu chí chấp nhận trong phạm vi được xác định. Mục tiêu là xác minh sản phẩm hoạt động đúng khi các thành phần phối hợp và đáp ứng các yêu cầu chức năng lẫn phi chức năng có liên quan.

Tùy sản phẩm, phạm vi system testing có thể bao gồm:

- Các chức năng và luồng nghiệp vụ quan trọng.
- Tích hợp giữa các dịch vụ, cơ sở dữ liệu, hàng đợi và hệ thống ngoài.
- Xác thực, phân quyền, quản lý phiên và bảo vệ dữ liệu.
- Hiệu năng, tải, khả năng mở rộng và giới hạn tài nguyên.
- Khả năng phục hồi khi dịch vụ lỗi, mất kết nối hoặc tiến trình bị dừng.
- Tính tương thích với trình duyệt, thiết bị, hệ điều hành hoặc giao thức được hỗ trợ.
- Khả năng sử dụng và các yêu cầu về khả năng tiếp cận nếu thuộc phạm vi.
- Ghi log, giám sát, audit, sao lưu, khôi phục và vận hành.

Không phải dự án nào cũng cần kiểm tra tất cả các mục trên trong một đợt. Phạm vi hệ thống phải được xác định từ yêu cầu, kiến trúc, rủi ro và mục tiêu phát hành. “Toàn bộ hệ thống” không có nghĩa chạy mọi tổ hợp dữ liệu hoặc mọi đường đi có thể; nó có nghĩa đánh giá đủ các khía cạnh được cam kết trong phạm vi sản phẩm.

### Hệ thống được kiểm thử có ranh giới

Một hệ thống có thể gồm nhiều dịch vụ nội bộ và phụ thuộc ngoài. Trước khi thiết kế system test, cần vẽ ranh giới:

- Thành phần nào thuộc sản phẩm và phải được kiểm tra như một phần của hệ thống?
- Dịch vụ ngoài nào được thay bằng sandbox, simulator hoặc stub?
- Những giao diện nào là hợp đồng tích hợp?
- Dữ liệu nào được giữ trong hệ thống và dữ liệu nào do bên ngoài sở hữu?
- Những yêu cầu vận hành nào thuộc trách nhiệm của nhóm sản phẩm?

Nếu một cổng thanh toán ngoài được dùng trong luồng đặt hàng, kiểm thử hệ thống có thể xác minh cách sản phẩm gọi cổng, xử lý phản hồi và khôi phục khi cổng lỗi. Điều đó không nhất thiết có nghĩa nhóm phải kiểm thử toàn bộ nội bộ của cổng thanh toán.

## 4. Khác biệt cốt lõi giữa kiểm thử luồng và kiểm thử hệ thống

| Khía cạnh | Kiểm thử một luồng nghiệp vụ | Kiểm thử toàn bộ hệ thống |
|---|---|---|
| Mục tiêu | Xác minh một mục tiêu hoặc hành trình nghiệp vụ | Đánh giá hệ thống tích hợp so với tập yêu cầu hệ thống |
| Phạm vi | Một luồng chính và các nhánh liên quan | Nhiều chức năng, luồng, tích hợp và yêu cầu phi chức năng |
| Điểm bắt đầu/kết thúc | Thường được xác định theo mục tiêu nghiệp vụ | Có thể gồm nhiều điểm bắt đầu, nhiều trạng thái và nhiều loại kiểm tra |
| Trọng tâm | Tính đúng đắn của chuỗi bước, quy tắc và kết quả nghiệp vụ | Tính đúng đắn tổng thể, tương tác giữa thành phần và thuộc tính chất lượng |
| Dữ liệu | Dữ liệu đại diện cho mục tiêu và các nhánh của luồng | Dữ liệu cho nhiều chức năng, trạng thái, tải và rủi ro toàn hệ thống |
| Thành phần | Chỉ các thành phần cần thiết cho luồng | Các thành phần nằm trong ranh giới hệ thống và giao diện được chọn |
| Kết quả | Luồng hoàn tất hoặc xử lý ngoại lệ đúng | Các yêu cầu hệ thống trong phạm vi đều có bằng chứng đạt/không đạt |
| Độ bao phủ | Bao phủ bước, nhánh, quy tắc và kết quả của luồng | Bao phủ yêu cầu, chức năng, tích hợp, rủi ro và thuộc tính chất lượng |
| Thời gian chạy | Có thể ngắn hoặc dài tùy luồng và mức tích hợp | Thường rộng hơn; có thể gồm nhiều bộ kiểm thử và nhiều môi trường |

Hai phạm vi có phần giao nhau. Một luồng đầu-cuối quan trọng có thể là một phần của system testing. Tuy nhiên, một bài kiểm thử luồng đạt không chứng minh tất cả yêu cầu hệ thống đã đạt; ngược lại, một bộ system test có thể gồm nhiều test case nhỏ mà không cần chạy mọi luồng qua giao diện.

## 5. Phân biệt luồng nghiệp vụ, end-to-end và system testing

Các thuật ngữ này thường bị dùng thay thế nhau, nhưng không hoàn toàn đồng nghĩa.

- **Business flow testing:** tập trung vào một hành trình hoặc mục tiêu nghiệp vụ và các nhánh liên quan.
- **End-to-end testing (E2E):** kiểm tra một hành trình hoặc kịch bản từ điểm đầu tới kết quả cuối qua các lớp hoặc thành phần cần thiết. E2E thường nhấn mạnh tính liên tục qua ranh giới tích hợp.
- **System testing:** đánh giá hệ thống tích hợp so với tập yêu cầu hệ thống, có thể bao gồm nhiều luồng E2E và các kiểm tra chức năng, phi chức năng khác.
- **Integration testing:** tập trung vào giao tiếp và hợp đồng giữa hai hay nhiều thành phần, chẳng hạn dịch vụ đơn hàng và dịch vụ tồn kho.

Một bài E2E có thể chính là cách thực thi một luồng nghiệp vụ. Nhưng một luồng cũng có thể được kiểm tra ở API hoặc service level mà không cần E2E giao diện. System testing có thể chứa các bài E2E nhưng phạm vi của nó rộng hơn một hành trình đơn lẻ.

| Ví dụ | Cách gọi phù hợp | Lý do |
|---|---|---|
| Kiểm tra tính phí vận chuyển qua một API | Kiểm thử chức năng/API cho quy tắc trong luồng | Chỉ xác minh một phần hành vi |
| Người mua đặt hàng từ giỏ đến xác nhận qua giao diện và dịch vụ | Kiểm thử luồng nghiệp vụ; có thể là E2E | Theo đuổi một mục tiêu qua nhiều bước |
| Kiểm tra dịch vụ đơn hàng gửi đúng thông điệp sang tồn kho | Kiểm thử tích hợp | Trọng tâm là hợp đồng giữa hai thành phần |
| Đánh giá đặt hàng, hoàn tiền, bảo mật, hiệu năng và phục hồi | Kiểm thử hệ thống | Bao phủ nhiều yêu cầu và thuộc tính chất lượng |

Khi nhóm dùng thuật ngữ “test toàn hệ thống”, cần hỏi rõ họ muốn nói đến một hành trình E2E xuyên suốt hay một đợt system testing bao phủ các yêu cầu của sản phẩm.

## 6. Ví dụ: luồng đặt hàng và phạm vi kiểm thử hệ thống thương mại điện tử

Giả sử một nền tảng thương mại điện tử có các thành phần: giao diện người mua, dịch vụ tài khoản, danh mục sản phẩm, giỏ hàng, tồn kho, đơn hàng, thanh toán, vận chuyển và thông báo.

### Phạm vi một luồng nghiệp vụ: đặt hàng thành công

```mermaid
flowchart TD
    A["Người mua có giỏ hàng"] --> B["Xác nhận địa chỉ và sản phẩm"]
    B --> C["Kiểm tra tồn kho và tính tổng"]
    C --> D{"Dữ liệu và hàng hợp lệ?"}
    D -- "Không" --> E["Thông báo và yêu cầu điều chỉnh"]
    D -- "Có" --> F["Khởi tạo thanh toán"]
    F --> G{"Thanh toán thành công?"}
    G -- "Không" --> H["Hiển thị kết quả thất bại / cho phép thử lại"]
    G -- "Có" --> I["Tạo đơn và xác nhận"]
    I --> J["Đơn ở trạng thái chờ xử lý tiếp"]
```

Một test case cho luồng thành công có thể xác minh:

1. Người mua có giỏ hàng hợp lệ và địa chỉ giao hàng được chấp nhận.
2. Tồn kho đủ cho các dòng hàng.
3. Tổng tiền được tính đúng theo giá, giảm giá, thuế và phí.
4. Thanh toán được xác nhận với đúng đơn, số tiền và loại tiền.
5. Đơn hàng được tạo đúng một lần và có trạng thái theo hợp đồng.
6. Tồn kho hoặc lượng hàng giữ được cập nhật đúng.
7. Người mua nhận được xác nhận chứa mã đơn và tổng tiền phù hợp.

Các nhánh cần có test riêng hoặc biến thể dữ liệu: hết hàng, mã giảm giá không hợp lệ, thanh toán bị từ chối, timeout cổng thanh toán, người mua thử lại và sự kiện thanh toán đến trễ. Nếu mục tiêu của test chỉ là tính đúng tổng tiền, không cần đi qua toàn bộ giao diện và dịch vụ vận chuyển.

### Phạm vi kiểm thử toàn bộ hệ thống

Để đánh giá hệ thống thương mại điện tử, cần xem xét nhiều nhóm yêu cầu hơn luồng đặt hàng:

| Nhóm phạm vi | Ví dụ kiểm tra | Có thể liên quan đến luồng đặt hàng? |
|---|---|---|
| Tài khoản và xác thực | Đăng nhập, đăng xuất, khóa tài khoản, hết hạn phiên | Có, nhưng còn nhiều hành vi độc lập |
| Danh mục và tìm kiếm | Lọc, phân trang, giá hiển thị, sản phẩm ngừng bán | Có thể là bước trước khi thêm giỏ |
| Giỏ hàng | Thêm/xóa, cập nhật số lượng, giữ dữ liệu qua phiên | Có |
| Đặt hàng và thanh toán | Tính tiền, tạo đơn, thanh toán, retry và đối soát | Là luồng trọng tâm ví dụ |
| Tồn kho và vận chuyển | Giữ hàng, giải phóng, giao hàng, giao thất bại | Một phần của hành trình sau đặt hàng |
| Hoàn tiền và hủy | Hủy theo trạng thái, hoàn một phần/toàn phần | Là các luồng nghiệp vụ khác |
| Phân quyền và bảo mật | Người dùng không truy cập đơn của người khác; bảo vệ dữ liệu | Xuyên suốt nhiều chức năng |
| Hiệu năng và tải | Tìm kiếm, đặt hàng đồng thời, giờ cao điểm | Có thể chạy trên nhiều luồng hoặc API |
| Phục hồi và độ tin cậy | Dịch vụ thanh toán hoặc tồn kho mất kết nối; khôi phục sau lỗi | Bao gồm nhánh lỗi của luồng và kiểm tra hệ thống rộng hơn |
| Tương thích và khả năng sử dụng | Trình duyệt, thiết bị, điều hướng, thông báo và khả năng tiếp cận | Có thể tác động nhiều hành trình |
| Vận hành và quan sát | Log, audit, metric, cảnh báo, backup/restore | Không thể suy ra chỉ từ một luồng thành công |

Luồng đặt hàng thành công là một phần quan trọng trong system testing, nhưng không bao phủ toàn bộ các nhóm trên. System test cần có ma trận yêu cầu và rủi ro để chứng minh phạm vi đã được đánh giá.

## 7. Xác định ranh giới cho bài kiểm thử luồng

Một bài kiểm thử luồng tốt cần xác định rõ điểm bắt đầu, điểm kết thúc và những thành phần tham gia. Có thể dùng bảng ranh giới:

| Thành phần | Trong phạm vi? | Cách kiểm tra |
|---|---|---|
| Giỏ hàng | Có | Dữ liệu đầu vào và tổng tiền trước checkout |
| Dịch vụ đơn hàng | Có | API tạo đơn và trạng thái lưu |
| Dịch vụ tồn kho | Có | Giữ hàng và số lượng sau xử lý |
| Cổng thanh toán | Có nhưng là hệ thống ngoài | Sandbox hoặc simulator với phản hồi xác định |
| Dịch vụ vận chuyển | Chỉ kiểm tra yêu cầu tạo lệnh nếu luồng kết thúc ở xác nhận đơn | Stub hoặc kiểm tra thông điệp phát ra |
| Báo cáo doanh thu | Không | Thuộc phạm vi chức năng báo cáo riêng |

Ranh giới không có nghĩa là các thành phần ngoài phạm vi bị bỏ qua hoàn toàn. Nếu một thành phần ngoài có ảnh hưởng tới kết quả, cần quyết định dùng môi trường sandbox, simulator, stub hay kiểm tra tích hợp riêng. Ghi rõ điều gì đã được thay thế để không hiểu nhầm rằng test đã xác minh toàn bộ bên ngoài.

### Điểm bắt đầu và điểm kết thúc

Ví dụ, luồng đặt hàng có thể bắt đầu khi người mua đã có giỏ hàng và kết thúc khi đơn được tạo thành công. Khi đó, tìm kiếm sản phẩm và đăng nhập có thể là tiền điều kiện. Nếu yêu cầu là kiểm tra hành trình người dùng mới từ trang chủ đến đặt hàng, điểm bắt đầu phải mở rộng để bao gồm đăng nhập hoặc đăng ký và tìm kiếm.

Không có một ranh giới mặc định. Hãy chọn ranh giới phù hợp với câu hỏi kiểm thử và ghi rõ các bước được giả định đã hoàn tất trước đó.

## 8. Thiết kế test cho một luồng nghiệp vụ

Một luồng cần được tách thành các test condition có thể kiểm chứng. Không nên chỉ viết một kịch bản lớn duy nhất cho toàn bộ hành trình.

### Bao phủ các loại đường đi

- **Đường đi chính:** hành trình phổ biến và có giá trị cao.
- **Đường đi thay thế:** lựa chọn hợp lệ khác như phương thức thanh toán khác hoặc địa chỉ khác.
- **Đường đi từ chối:** điều kiện không đạt và hệ thống từ chối đúng.
- **Đường đi lỗi:** timeout, mất kết nối hoặc phản hồi không hợp lệ từ dịch vụ phụ thuộc.
- **Đường đi khôi phục:** thử lại, tiếp tục hoặc đối soát sau lỗi.
- **Đường đi hủy:** người dùng hoặc hệ thống dừng luồng tại một trạng thái cho phép.

### Cô lập quy tắc trong luồng

Nếu mục tiêu là kiểm tra mã giảm giá, hãy giữ các điều kiện khác hợp lệ để kết quả phản ánh đúng quy tắc mã giảm giá. Nếu mục tiêu là kiểm tra xử lý hết hàng, hãy chuẩn bị tồn kho ở mức không đủ và giữ dữ liệu thanh toán ở trạng thái chưa bắt đầu. Cách cô lập này giúp xác định nguyên nhân khi test thất bại.

### Ví dụ test case cho luồng đặt hàng

| ID | Điều kiện / biến thể | Kết quả mong đợi |
|---|---|---|
| FLOW-01 | Giỏ hàng hợp lệ, tồn kho đủ, thanh toán thành công | Tạo một đơn; số tiền và trạng thái khớp; giữ hàng đúng |
| FLOW-02 | Một sản phẩm không còn đủ hàng trước khi xác nhận | Không tạo đơn được xác nhận; thông báo và giỏ hàng phản ánh quy tắc |
| FLOW-03 | Mã giảm giá không đạt mức tối thiểu | Mã bị từ chối; tổng tiền không bị giảm sai |
| FLOW-04 | Cổng thanh toán từ chối giao dịch | Đơn không được đánh dấu đã thanh toán; người mua nhận kết quả phù hợp |
| FLOW-05 | Cổng thanh toán timeout sau khi gửi yêu cầu | Không tạo giao dịch trùng khi thử lại; trạng thái chờ/đối soát theo hợp đồng |
| FLOW-06 | Thông điệp thanh toán thành công được gửi lặp | Chỉ ghi nhận một thanh toán logic và một đơn tương ứng |
| FLOW-07 | Người mua hủy trước khi gửi thanh toán | Không phát sinh đơn đã thanh toán; tài nguyên được xử lý đúng |

Các kết quả cụ thể như mã lỗi, trạng thái đơn trung gian và thời gian chờ phải được lấy từ yêu cầu hoặc hợp đồng tích hợp. Bảng là cấu trúc ví dụ để chọn test condition.

## 9. Thiết kế test cho toàn bộ hệ thống

System testing cần bắt đầu từ tập yêu cầu và ranh giới sản phẩm, sau đó lập kế hoạch bao phủ. Không nên lấy danh sách luồng nghiệp vụ làm danh sách duy nhất vì một số yêu cầu hệ thống không gắn với một hành trình cụ thể.

### Nhóm yêu cầu cần xem xét

1. **Chức năng:** các năng lực và quy tắc mà sản phẩm phải cung cấp.
2. **Giao diện và tích hợp:** hợp đồng API, thông điệp, dữ liệu và tương tác giữa thành phần.
3. **Dữ liệu:** tính toàn vẹn, nhất quán, lưu trữ, truy xuất, phân quyền và di trú nếu thuộc phạm vi.
4. **Bảo mật:** xác thực, phân quyền, bảo vệ dữ liệu, quản lý phiên và kiểm soát truy cập.
5. **Hiệu năng:** thời gian phản hồi, thông lượng, tải đồng thời, tài nguyên và giới hạn.
6. **Độ tin cậy và phục hồi:** timeout, retry, lỗi phụ thuộc, khởi động lại và khôi phục.
7. **Tương thích:** môi trường, thiết bị, trình duyệt, giao thức hoặc phiên bản được hỗ trợ.
8. **Khả năng sử dụng và tiếp cận:** hành vi giao diện, thông báo, điều hướng và khả năng dùng với công nghệ hỗ trợ.
9. **Vận hành:** log, metric, audit, cảnh báo, cấu hình, sao lưu và khôi phục.

Không phải mọi nhóm đều áp dụng cho mọi hệ thống. Hãy tham chiếu yêu cầu thực tế và loại bỏ nhóm không thuộc phạm vi với lý do rõ ràng.

### Ma trận bao phủ hệ thống

| Yêu cầu / nhóm | Rủi ro | Test condition | Mức kiểm tra | Bằng chứng |
|---|---|---|---|---|
| Tạo đơn đúng quy tắc | Cao | Luồng đặt hàng hợp lệ và các nhánh từ chối | API, tích hợp, E2E có chọn lọc | Đơn, thanh toán, tồn kho |
| Không truy cập đơn người khác | Cao | Người dùng A đọc/cập nhật đơn của B | API và giao diện | Phản hồi từ chối, audit |
| Chịu tải đặt hàng đồng thời | Cao | Nhiều yêu cầu tranh chấp sản phẩm cuối | Kiểm thử tải và tích hợp | Số đơn, tồn kho, lỗi và độ trễ |
| Xử lý cổng thanh toán mất kết nối | Cao | Timeout, retry và phục hồi | Tích hợp/hệ thống | Trạng thái, giao dịch và log |
| Tìm kiếm có thời gian phản hồi theo SLA | Trung bình/Cao | Truy vấn điển hình và tải mục tiêu | Hiệu năng hệ thống | Phân vị độ trễ, thông lượng |
| Khôi phục dữ liệu sau sự cố | Theo yêu cầu | Backup/restore và đối chiếu dữ liệu | Kiểm thử phục hồi | Báo cáo khôi phục và tính toàn vẹn |

Ma trận giúp nhìn thấy những yêu cầu chưa có test hoặc chỉ được kiểm tra gián tiếp. Mỗi yêu cầu cần một nguồn xác nhận kết quả và một mức kiểm thử phù hợp.

## 10. Cùng một quy tắc có thể được kiểm tra ở nhiều mức

Một quy tắc nghiệp vụ có thể được kiểm tra bằng nhiều test case khác nhau ở các mức khác nhau. Ví dụ, quy tắc “không cho phép đặt hàng khi tồn kho không đủ” có thể được kiểm tra như sau:

| Mức | Mục tiêu | Phạm vi và dữ liệu |
|---|---|---|
| Unit | Logic xác định đủ hàng | Gọi hàm kiểm tra tồn kho với số lượng yêu cầu và số lượng khả dụng |
| API/service | Hợp đồng từ chối yêu cầu | Gửi yêu cầu tạo đơn với dữ liệu tồn kho không đủ |
| Integration | Phối hợp đơn hàng và tồn kho | Xác minh dịch vụ đơn hàng đọc/giữ tồn kho đúng và xử lý phản hồi |
| Business flow | Người mua đi qua checkout khi sản phẩm hết hàng | Kiểm tra thông báo, giỏ hàng và việc không tạo đơn trái phép |
| System | Hành vi khi nhiều người cùng mua sản phẩm cuối | Kiểm tra đồng thời, tính nhất quán và hiệu năng trên hệ thống tích hợp |

Các test không thay thế nhau hoàn toàn. Unit test nhanh và cô lập logic; integration test kiểm tra hợp đồng; business flow xác minh mục tiêu người dùng; system test kiểm tra hệ thống trong điều kiện rộng hơn. Việc chọn mức nào phụ thuộc câu hỏi kiểm thử và rủi ro.

### Tránh lặp toàn bộ cùng một kiểm tra ở mọi mức

Nếu một quy tắc đã được kiểm tra sâu ở mức đơn vị, không nhất thiết phải lặp mọi tổ hợp dữ liệu qua giao diện. Có thể giữ một số trường hợp E2E quan trọng để xác nhận các thành phần phối hợp, còn tổ hợp dữ liệu chi tiết được kiểm tra ở API hoặc service level.

Tuy nhiên, không nên đẩy mọi kiểm tra xuống unit test. Các lỗi về hợp đồng, serialization, phân quyền ở gateway, transaction, message delivery hoặc điều hướng giao diện cần được kiểm tra tại mức có thể quan sát chúng.

## 11. Dữ liệu và môi trường cho hai phạm vi

### Dữ liệu của kiểm thử luồng

Dữ liệu thường được chọn để tái hiện một mục tiêu và các nhánh liên quan. Ví dụ:

- Tài khoản người mua có quyền đặt hàng.
- Giỏ hàng có sản phẩm và số lượng xác định.
- Tồn kho đủ hoặc thiếu theo test condition.
- Mã giảm giá có trạng thái và thời hạn xác định.
- Giao dịch thanh toán giả lập có kết quả xác định.

Test nên tạo dữ liệu riêng hoặc dùng fixture được quản lý để tránh phụ thuộc vào một đơn hàng còn sót lại từ lần chạy trước. Cần ghi ID dữ liệu, trạng thái trước và cách dọn dẹp.

### Dữ liệu của kiểm thử hệ thống

System testing có thể cần tập dữ liệu rộng hơn để bao phủ nhiều vai trò, trạng thái, lịch sử giao dịch, khối lượng và cấu hình. Dữ liệu cần đại diện cho:

- Nhiều vai trò và quyền truy cập.
- Nhiều loại sản phẩm, trạng thái và quan hệ dữ liệu.
- Dữ liệu biên, dữ liệu lớn và trường hợp lỗi.
- Tập dữ liệu đủ kích thước cho tải và hiệu năng.
- Dữ liệu phục hồi hoặc đối chiếu khi kiểm tra backup/restore.

Không nên dùng dữ liệu sản xuất có thông tin nhạy cảm nếu không có cơ sở cho phép và biện pháp bảo vệ phù hợp. Ưu tiên dữ liệu giả lập, đã ẩn danh hoặc được tạo có kiểm soát.

### Môi trường và phụ thuộc ngoài

Một test luồng có thể dùng simulator để tạo kết quả thanh toán thành công hoặc thất bại. System testing cần xác định khi nào simulator đủ để kiểm tra hợp đồng và khi nào cần sandbox hoặc môi trường tích hợp thực để đánh giá tương tác thật.

Ghi lại cấu hình có ảnh hưởng đến kết quả: phiên bản dịch vụ, feature flag, múi giờ, locale, giới hạn tải, cấu hình retry, endpoint sandbox và dữ liệu khởi tạo. Nếu môi trường khác nhau đáng kể, kết quả test không thể so sánh mà không nêu khác biệt.

## 12. Xác định kết quả mong đợi và oracle

Kết quả mong đợi của luồng nghiệp vụ cần thể hiện cả kết quả cuối và những bất biến quan trọng trên đường đi. Ví dụ, đơn hàng thành công không chỉ cần xuất hiện mã đơn mà còn phải có số tiền, trạng thái thanh toán và số lượng hàng phù hợp.

Kết quả mong đợi của system test cần gắn với từng yêu cầu hệ thống. Với hiệu năng, oracle có thể là SLA hoặc ngưỡng phân vị; với bảo mật, oracle có thể là chính sách truy cập; với phục hồi, oracle có thể là RPO/RTO hoặc tiêu chí toàn vẹn dữ liệu đã phê duyệt.

### Tránh oracle chỉ dựa vào giao diện

Một thông báo “Đặt hàng thành công” không đủ chứng minh đơn đã được lưu, thanh toán được xác nhận và tồn kho được cập nhật. Tương tự, một trang báo lỗi không đủ chứng minh không có giao dịch một phần.

Chọn các điểm quan sát phù hợp:

- Giao diện để xác nhận thông tin người dùng nhìn thấy.
- API hoặc nguồn dữ liệu có thẩm quyền để xác nhận trạng thái nghiệp vụ.
- Event log hoặc message probe để xác nhận giao tiếp bất đồng bộ.
- Bản ghi giao dịch hoặc tồn kho để xác nhận tác động tài nguyên.
- Metric và log để xác nhận hiệu năng, lỗi và khả năng vận hành.

Không cần kiểm tra mọi điểm ở mọi test case. Chỉ chọn các bằng chứng cần thiết để chứng minh mục tiêu và các bất biến có rủi ro.

## 13. Chọn độ bao phủ theo mục tiêu và rủi ro

### Với một luồng nghiệp vụ

Ưu tiên:

- Đường đi chính có giá trị cao.
- Các nhánh quyết định làm thay đổi kết quả.
- Điều kiện biên ảnh hưởng tới việc chấp nhận hoặc từ chối.
- Các trạng thái trước/sau và tác động phụ quan trọng.
- Lỗi ở điểm tích hợp và cách phục hồi.
- Các tình huống người dùng có khả năng gặp hoặc có tác động lớn.

Không nhất thiết kiểm tra mọi giá trị của từng trường qua một luồng E2E. Có thể dùng phân lớp tương đương, giá trị biên và bảng quyết định ở mức API hoặc service để kiểm tra dữ liệu rộng hơn.

### Với toàn bộ hệ thống

Ưu tiên theo rủi ro của yêu cầu và thành phần:

- Tác động nếu chức năng hoặc thuộc tính chất lượng bị lỗi.
- Khả năng xảy ra dựa trên độ phức tạp, thay đổi và lịch sử sự cố.
- Khả năng phát hiện lỗi trước khi ảnh hưởng người dùng.
- Mức độ phụ thuộc và phạm vi lan truyền giữa các thành phần.
- Yêu cầu tuân thủ, bảo mật, dữ liệu hoặc vận hành nếu áp dụng.

Một chức năng ít dùng nhưng có thể gây mất dữ liệu hoặc truy cập trái phép vẫn có thể có rủi ro cao. Không nên chỉ xếp ưu tiên theo tần suất người dùng thao tác.

### Ví dụ ưu tiên

| Hạng mục | Tác động lỗi | Mức ưu tiên gợi ý | Lý do |
|---|---|---|---|
| Ghi nhận thanh toán hai lần | Thiệt hại tài chính và đối soát | Cao | Tác động lớn, có thể xảy ra khi retry |
| Người dùng đọc đơn của người khác | Rò rỉ dữ liệu | Cao | Rủi ro bảo mật |
| Sai nhãn phụ trong trang ít dùng | Ảnh hưởng trải nghiệm giới hạn | Thấp hơn | Tác động nhỏ nếu không làm sai quyết định |
| Không khôi phục được dữ liệu sau sự cố | Mất dữ liệu và gián đoạn | Cao | Tác động lớn dù ít xảy ra |

Mức ưu tiên cuối cùng phải dựa trên đánh giá rủi ro của nhóm và tiêu chí phát hành đã thống nhất.

## 14. Lập kế hoạch kết hợp luồng nghiệp vụ và system testing

Hai phạm vi nên được kết nối bằng ma trận truy vết. Các luồng nghiệp vụ cung cấp góc nhìn theo mục tiêu người dùng; system test cung cấp góc nhìn theo yêu cầu và thuộc tính của sản phẩm.

Một kế hoạch có thể đi theo trình tự:

1. Liệt kê yêu cầu chức năng, phi chức năng, tích hợp và vận hành.
2. Xác định các tác nhân và mục tiêu nghiệp vụ chính.
3. Vẽ luồng chính, nhánh thay thế, ngoại lệ và khôi phục.
4. Xác định ranh giới của từng luồng và thành phần tham gia.
5. Liên kết từng bước và kết quả luồng với yêu cầu nguồn.
6. Xác định các yêu cầu hệ thống không được đại diện bởi luồng nào.
7. Chọn mức kiểm thử cho từng mục tiêu: unit, API, integration, E2E hoặc system.
8. Ưu tiên theo rủi ro và chọn dữ liệu đại diện.
9. Xác định oracle, môi trường, phụ thuộc và bằng chứng.
10. Rà soát độ bao phủ và những khoảng trống trước khi thực thi.

### Ma trận kết nối luồng với yêu cầu hệ thống

| Yêu cầu | Luồng liên quan | Kiểm tra hệ thống bổ sung | Mức / bằng chứng |
|---|---|---|---|
| Tạo đơn hợp lệ | Đặt hàng | Kiểm tra dữ liệu lưu và trạng thái liên dịch vụ | API/E2E; mã đơn, trạng thái, giao dịch |
| Không bán vượt tồn kho | Đặt hàng, hủy đơn | Đặt hàng đồng thời và khôi phục sau lỗi | Integration/system; tồn kho và số đơn |
| Hoàn tiền đúng | Hủy/hoàn tiền | Sự kiện lặp, đối soát và phân quyền hoàn tiền | API/integration; giao dịch và audit |
| Không truy cập trái phép | Đăng nhập, xem đơn | Thử truy cập chéo tài khoản trên các API | Security/system; phản hồi và audit |
| Đáp ứng SLA tìm kiếm | Tìm kiếm sản phẩm | Tải đồng thời và dữ liệu lớn | Performance/system; độ trễ và thông lượng |
| Khôi phục sau lỗi | Nhiều luồng bị ảnh hưởng | Khởi động lại, retry và đối chiếu dữ liệu | Recovery/system; báo cáo phục hồi |

Ma trận cho thấy một yêu cầu có thể liên quan tới nhiều luồng và một luồng có thể hỗ trợ nhiều yêu cầu. Các yêu cầu không có luồng liên quan vẫn cần test condition riêng.

## 15. Khi nào nên kiểm tra luồng riêng, khi nào cần kiểm thử hệ thống rộng hơn?

Chọn kiểm thử luồng riêng khi câu hỏi tập trung vào một mục tiêu nghiệp vụ cụ thể, chẳng hạn “người mua có thể hoàn tất thanh toán bằng ví điện tử không?” hoặc “quản trị viên có thể phê duyệt yêu cầu hợp lệ không?”. Luồng riêng phù hợp để điều tra lỗi, xác nhận thay đổi một hành trình hoặc kiểm tra nhánh nghiệp vụ.

Mở rộng sang system testing khi cần đánh giá nhiều yêu cầu và thành phần cùng lúc, khi thay đổi ảnh hưởng nhiều vùng sản phẩm, khi chuẩn bị phát hành, hoặc khi có rủi ro về bảo mật, hiệu năng, phục hồi và tương thích mà một luồng không thể đại diện.

Một số tín hiệu cho thấy cần mở rộng phạm vi:

- Thay đổi dùng chung ảnh hưởng nhiều chức năng hoặc dịch vụ.
- Một lỗi có thể lan qua nhiều luồng hoặc nhiều nhóm người dùng.
- Yêu cầu phi chức năng cần đo trên hệ thống tích hợp.
- Cần kiểm tra tương tác giữa nhiều vai trò, trạng thái hoặc cấu hình.
- Một phụ thuộc ngoài hoặc thành phần hạ tầng có thể gây lỗi diện rộng.
- Phát hành yêu cầu bằng chứng trên toàn bộ phạm vi sản phẩm đã cam kết.

Ngược lại, khi lỗi chỉ nằm ở một quy tắc nhỏ, hãy bắt đầu bằng kiểm thử tập trung ở mức phù hợp để chẩn đoán nhanh; sau đó chạy lại các luồng và system test bị ảnh hưởng theo phân tích tác động.

## 16. Sai lầm thường gặp

- **Coi một luồng thành công là bằng chứng toàn hệ thống đạt.** Luồng chỉ bao phủ các bước, nhánh và điều kiện được chạy.
- **Coi system testing là chạy một kịch bản E2E thật dài.** System testing còn cần nhiều yêu cầu và thuộc tính chất lượng khác.
- **Không ghi điểm bắt đầu/kết thúc của luồng.** Test có thể bỏ qua tiền điều kiện hoặc vô tình mở rộng ngoài mục tiêu.
- **Chỉ kiểm tra giao diện.** Có thể bỏ sót trạng thái lưu, giao dịch, tài nguyên và thông điệp.
- **Thay thế tất cả hệ thống ngoài bằng stub nhưng vẫn tuyên bố đã kiểm tra tích hợp thật.** Cần ghi rõ phụ thuộc nào được mô phỏng.
- **Lặp mọi tổ hợp dữ liệu ở mức E2E.** Làm bộ kiểm thử chậm, khó bảo trì và trùng lặp với mức thấp hơn.
- **Bỏ qua yêu cầu phi chức năng.** Luồng chức năng đạt không chứng minh hiệu năng, bảo mật hoặc phục hồi đạt.
- **Không kiểm tra nhánh lỗi và khôi phục.** Hệ thống có thể hoạt động đúng khi mọi dịch vụ đều khỏe nhưng thất bại khi timeout hoặc retry.
- **Không có ma trận truy vết.** Khó biết yêu cầu nào chưa có kiểm thử hoặc test case nào không còn mục tiêu rõ.
- **Dùng dữ liệu hoặc môi trường không ổn định.** Kết quả chập chờn và không thể tái hiện.
- **Không phân tích tác động sau thay đổi.** Có thể chạy thiếu luồng hoặc yêu cầu bị ảnh hưởng.

## 17. Quy trình thiết kế test cho luồng và toàn hệ thống

### Quy trình cho một luồng nghiệp vụ

1. Xác định mục tiêu nghiệp vụ và tác nhân.
2. Chốt điểm bắt đầu, điểm kết thúc và tiền điều kiện.
3. Liệt kê bước, quyết định, trạng thái và thành phần tham gia.
4. Xác định đường đi chính, thay thế, từ chối, lỗi và khôi phục.
5. Chọn test condition theo quy tắc, lớp dữ liệu, biên và rủi ro.
6. Ghi dữ liệu cụ thể, bước thực hiện và kết quả mong đợi.
7. Chọn điểm quan sát và oracle cho trạng thái, tiền, tài nguyên và thông điệp.
8. Chọn mức thực thi phù hợp và kiểm soát phụ thuộc ngoài.
9. Liên kết test case với yêu cầu và lưu bằng chứng.

### Quy trình cho kiểm thử toàn bộ hệ thống

1. Xác định ranh giới hệ thống, thành phần và phụ thuộc ngoài.
2. Thu thập yêu cầu chức năng, phi chức năng, tích hợp và vận hành.
3. Lập danh sách luồng nghiệp vụ chính và liên kết với yêu cầu.
4. Xác định yêu cầu không được đại diện bởi các luồng.
5. Đánh giá rủi ro và đặt mục tiêu bao phủ.
6. Chọn mức kiểm thử, môi trường, dữ liệu và công cụ quan sát.
7. Thiết kế test case cho luồng, thành phần, tích hợp và thuộc tính chất lượng.
8. Xác định tiêu chí đạt, điều kiện dừng và bằng chứng phát hành.
9. Chạy kiểm thử, phân tích lỗi và đánh giá phạm vi bị ảnh hưởng.
10. Cập nhật truy vết và chạy lại kiểm thử phù hợp sau thay đổi.

### Mẫu ghi nhận một bài kiểm thử luồng

| Trường | Nội dung cần ghi |
|---|---|
| Flow ID / tên luồng | Mã và mục tiêu nghiệp vụ |
| Tác nhân | Người dùng, quản trị viên hoặc dịch vụ |
| Điểm bắt đầu | Trạng thái/sự kiện đầu vào |
| Điểm kết thúc | Kết quả nghiệp vụ xác định |
| Tiền điều kiện | Dữ liệu, quyền, cấu hình và trạng thái |
| Các bước / nhánh | Đường chính, thay thế, lỗi và khôi phục |
| Thành phần tham gia | Thành phần nội bộ và hệ thống ngoài |
| Kết quả mong đợi | Trạng thái, dữ liệu, phản hồi và tác động phụ |
| Oracle / bằng chứng | Nguồn xác nhận và dữ liệu cần lưu |
| Test case liên quan | ID các trường hợp cụ thể |

### Mẫu ghi nhận phạm vi kiểm thử hệ thống

| Trường | Nội dung cần ghi |
|---|---|
| System / release scope | Sản phẩm, phiên bản và phạm vi phát hành |
| Ranh giới | Thành phần thuộc hệ thống và phụ thuộc ngoài |
| Yêu cầu | Chức năng, tích hợp, dữ liệu, bảo mật, hiệu năng, phục hồi... |
| Luồng liên quan | Flow ID đại diện cho hành vi nghiệp vụ |
| Rủi ro | Tác động, khả năng xảy ra và khả năng phát hiện |
| Mức kiểm thử | Unit, API, integration, E2E, system hoặc kiểm tra chuyên biệt |
| Môi trường / dữ liệu | Cấu hình, fixture, tải và dữ liệu thử |
| Tiêu chí chấp nhận | Oracle, SLA, bất biến và ngưỡng đạt |
| Bằng chứng | Báo cáo, log, metric, trạng thái và liên kết test |
| Khoảng trống / giả định | Phạm vi chưa kiểm tra, phụ thuộc mô phỏng và quyết định còn mở |

## 18. Tự rà soát trước khi thực thi

Trước khi chạy kiểm thử luồng, hãy xác nhận:

- Mục tiêu nghiệp vụ, tác nhân, điểm bắt đầu và điểm kết thúc rõ ràng.
- Tiền điều kiện và dữ liệu có thể tái tạo.
- Đường chính, nhánh thay thế, từ chối, lỗi và khôi phục quan trọng đã được xem xét.
- Các thành phần trong và ngoài phạm vi được ghi rõ.
- Kết quả mong đợi bao gồm trạng thái và tác động nghiệp vụ cần thiết.
- Oracle và điểm quan sát có thẩm quyền đã được xác định.
- Test case có liên kết tới yêu cầu và bằng chứng.

Trước khi kết luận system testing hoàn tất, hãy xác nhận:

- Ranh giới hệ thống và phiên bản được đánh giá rõ ràng.
- Các yêu cầu chức năng, tích hợp và phi chức năng trong phạm vi đều có test condition hoặc lý do loại trừ.
- Các luồng nghiệp vụ quan trọng đã được kiểm tra ở mức phù hợp.
- Những yêu cầu không gắn trực tiếp với luồng vẫn có kiểm thử riêng.
- Rủi ro cao có bằng chứng đủ mạnh và không chỉ dựa vào một luồng thành công.
- Môi trường, dữ liệu và phụ thuộc ngoài được ghi nhận.
- Tiêu chí đạt, lỗi còn mở và giới hạn kiểm thử được báo cáo minh bạch.
- Ma trận truy vết phản ánh yêu cầu, test case và kết quả thực thi.

Kiểm thử luồng nghiệp vụ trả lời liệu một mục tiêu cụ thể có thể đạt được qua các bước và nhánh đã chọn hay không. Kiểm thử hệ thống trả lời liệu sản phẩm tích hợp có đáp ứng tập yêu cầu và rủi ro trong phạm vi phát hành hay không. Kết hợp hai góc nhìn bằng ranh giới rõ ràng, ma trận truy vết và lựa chọn mức kiểm thử phù hợp giúp nhóm có bằng chứng đáng tin cậy mà vẫn kiểm soát được chi phí thực thi và bảo trì.
