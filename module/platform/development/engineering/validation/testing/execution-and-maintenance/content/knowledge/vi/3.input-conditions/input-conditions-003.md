# Smoke test để xác nhận môi trường đủ điều kiện chạy tiếp

Trước khi chạy một bộ kiểm thử dài, nhóm cần biết môi trường có thực sự sẵn sàng hay không. Một ứng dụng có thể đã triển khai xong nhưng vẫn không thể kiểm thử vì cấu hình sai, cơ sở dữ liệu chưa cập nhật, tài khoản thiếu quyền, dịch vụ phụ thuộc chưa hoạt động hoặc dữ liệu đầu vào chưa được chuẩn bị. Nếu bỏ qua bước xác nhận này, các bài kiểm thử phía sau dễ thất bại hàng loạt và tạo ra nhiều kết quả khó phân biệt giữa lỗi sản phẩm với lỗi môi trường.

**Smoke test** là tập hợp nhỏ các kiểm tra nhanh, có phạm vi tập trung, nhằm xác nhận những chức năng và điều kiện thiết yếu đang hoạt động sau khi triển khai hoặc trước khi bắt đầu một đợt kiểm thử. Trong bối cảnh vận hành kiểm thử, smoke test trả lời câu hỏi: *Môi trường, phiên bản ứng dụng và các phụ thuộc cần thiết đã đủ điều kiện để nhóm tiếp tục kiểm thử chưa?*

Smoke test không chứng minh toàn bộ hệ thống không có lỗi. Nó cung cấp tín hiệu ban đầu để quyết định tiếp tục, dừng lại hoặc điều tra thêm. Một bộ smoke test tốt phải ngắn, ổn định, có thể chạy lại, có tiêu chí đạt rõ ràng và tạo đủ bằng chứng để người khác xác minh kết quả.

Sau bài học, người học có thể:

- Phân biệt smoke test với health check, sanity test và kiểm thử hồi quy.
- Xác định các điều kiện tối thiểu để một môi trường được xem là sẵn sàng.
- Thiết kế smoke test bao phủ ứng dụng, cấu hình, dữ liệu, quyền truy cập và phụ thuộc quan trọng.
- Tổ chức thực thi có kiểm soát trong quy trình triển khai và CI/CD.
- Đọc kết quả, phân loại nguyên nhân thất bại và đưa ra quyết định tiếp tục hoặc chặn đợt kiểm thử.
- Lưu bằng chứng và duy trì bộ smoke test ổn định theo thời gian.

## 1. Vai trò của smoke test trong xác nhận môi trường

Smoke test thường được chạy sau khi một build được triển khai lên môi trường mục tiêu, sau khi cấu hình quan trọng thay đổi hoặc ngay trước khi bắt đầu một đợt kiểm thử lớn. Nó xác nhận một số đường đi quan trọng từ góc nhìn người dùng hoặc hệ thống gọi dịch vụ, đồng thời kiểm tra các điều kiện nền có ảnh hưởng trực tiếp đến kết quả.

Ví dụ, một môi trường staging chỉ nên được bàn giao cho nhóm kiểm thử khi:

- Đúng phiên bản ứng dụng đã được triển khai và có thể nhận diện.
- Các dịch vụ thiết yếu khởi động và nhận yêu cầu bình thường.
- Ứng dụng kết nối được tới cơ sở dữ liệu và các phụ thuộc cần thiết.
- Cấu hình, feature flag và thông tin xác thực phù hợp với mục tiêu kiểm thử.
- Tài khoản và dữ liệu kiểm thử ở trạng thái có thể sử dụng.
- Một hoặc một vài luồng nghiệp vụ quan trọng hoàn thành được với kết quả mong đợi.
- Log, báo cáo và mã lần chạy có thể được truy xuất khi xảy ra lỗi.

Smoke test giúp phát hiện sớm những lỗi triển khai hoặc cấu hình có thể làm vô hiệu cả đợt kiểm thử. Thay vì để hàng trăm bài kiểm thử cùng thất bại vì API không truy cập được, nhóm phát hiện điều kiện chưa đạt ngay ở bước kiểm tra ban đầu và xử lý đúng nơi chịu trách nhiệm.

### Phân biệt các loại kiểm tra thường gặp

| Loại kiểm tra | Mục tiêu chính | Phạm vi điển hình | Câu hỏi cần trả lời |
|---|---|---|---|
| Health check | Báo trạng thái sức khỏe của tiến trình hoặc dịch vụ | Một endpoint hoặc tín hiệu vận hành | Dịch vụ có đang sống hoặc sẵn sàng nhận tải không? |
| Smoke test | Xác nhận nhanh các chức năng và điều kiện thiết yếu | Một số đường đi quan trọng qua nhiều thành phần | Môi trường có đủ điều kiện để tiếp tục kiểm thử không? |
| Sanity test | Xác nhận nhanh một thay đổi hoặc khu vực cụ thể sau khi có sửa đổi | Phần chức năng vừa thay đổi và vùng liên quan gần | Sửa đổi cụ thể có hoạt động hợp lý không? |
| Regression test | Phát hiện tác động ngoài dự kiến lên chức năng đã có | Tập kiểm thử rộng theo rủi ro | Thay đổi có làm hỏng hành vi đã ổn định không? |
| Kiểm thử hiệu năng | Đánh giá tốc độ, thông lượng, khả năng mở rộng và độ ổn định dưới tải | Các mức tải và thời lượng được thiết kế | Hệ thống đáp ứng yêu cầu hiệu năng trong điều kiện nào? |

Một health check trả về HTTP 200 không đồng nghĩa người dùng có thể hoàn thành giao dịch. Dịch vụ có thể đang chạy nhưng không truy cập được cơ sở dữ liệu, không đọc được cấu hình hoặc không xử lý được yêu cầu nghiệp vụ. Vì vậy, smoke test nên kết hợp kiểm tra sức khỏe kỹ thuật với một số thao tác có ý nghĩa từ góc nhìn sử dụng.

Smoke test cũng không phải một bộ hồi quy thu nhỏ theo cách chọn ngẫu nhiên vài bài. Mỗi kiểm tra cần đại diện cho một điều kiện thiết yếu hoặc một đường đi có rủi ro cao. Phạm vi nên đủ nhỏ để chạy nhanh và chẩn đoán dễ dàng.

## 2. Xác định điều kiện sẵn sàng trước khi thiết kế kiểm tra

Trước khi viết test, cần định nghĩa rõ thế nào là môi trường sẵn sàng. Tiêu chí phụ thuộc vào loại hệ thống, kiến trúc, môi trường và mục tiêu của đợt kiểm thử. Không nên dùng một danh sách chung cho mọi sản phẩm mà không xem xét các phụ thuộc thực tế.

### 2.1. Phiên bản và trạng thái triển khai

Xác nhận build được triển khai đúng với build dự kiến kiểm tra. Thu thập commit, build number, image tag hoặc phiên bản phát hành. Nếu có nhiều dịch vụ, cần biết phiên bản của các thành phần có tương tác với nhau.

Các câu hỏi cần kiểm tra:

- Pipeline triển khai đã hoàn tất và báo thành công chưa?
- Pod, container, process hoặc instance cần thiết đã ở trạng thái ổn định chưa?
- Route, ingress, DNS hoặc địa chỉ dịch vụ trỏ tới đúng môi trường chưa?
- Các migration hoặc bước khởi tạo bắt buộc đã hoàn tất chưa?
- Có thành phần nào vẫn đang chạy phiên bản cũ hoặc triển khai dở dang không?

Không nên chỉ dựa vào trạng thái “deploy succeeded” của pipeline. Trạng thái đó xác nhận thao tác triển khai theo công cụ đã kết thúc; smoke test kiểm tra xem ứng dụng sau triển khai có thực sự sử dụng được hay không.

### 2.2. Hạ tầng và khả năng truy cập

Kiểm tra những điều kiện nền có ảnh hưởng trực tiếp đến việc thực thi:

- Máy chủ, container, pod hoặc instance cần thiết đang hoạt động.
- Cổng dịch vụ, DNS, TLS và định tuyến mạng hoạt động đúng.
- Ứng dụng có thể kết nối tới cơ sở dữ liệu, cache, message broker hoặc object storage cần thiết.
- Dung lượng đĩa, bộ nhớ hoặc connection pool không ở trạng thái cạn kiệt.
- Các dịch vụ phụ thuộc không bị dừng, quá tải hoặc bị chặn bởi chính sách mạng.

Chỉ kiểm tra những phụ thuộc cần thiết cho phạm vi smoke test. Nếu một tích hợp bên ngoài không thuộc mục tiêu của môi trường hoặc đang được thay bằng mock, cần ghi rõ điều đó trong cấu hình và báo cáo. Không đánh dấu môi trường sẵn sàng cho một kịch bản cần tích hợp thật khi phụ thuộc đó chưa được xác minh.

### 2.3. Cấu hình và feature flag

Sai cấu hình có thể khiến ứng dụng khởi động bình thường nhưng xử lý sai luồng. Xác nhận các nhóm cấu hình quan trọng:

- Môi trường chạy và địa chỉ endpoint của từng dịch vụ.
- Feature flag cần bật hoặc tắt cho đợt kiểm thử.
- Locale, múi giờ, định dạng ngày giờ và thiết lập vùng nếu có ảnh hưởng.
- Giới hạn timeout, retry và connection pool liên quan tới luồng kiểm thử.
- Cấu hình tích hợp giả lập hoặc sandbox.
- Phiên bản schema, migration và các thiết lập tương thích.

Báo cáo cần ghi tên hoặc phiên bản cấu hình đã áp dụng. Không ghi giá trị bí mật như mật khẩu, API key, token hay private key vào log, ảnh chụp hoặc tệp kết quả. Dùng cơ chế quản lý secret của nền tảng và chỉ xác nhận thông tin xác thực có thể được nạp, không in giá trị ra đầu ra.

### 2.4. Dữ liệu và tài khoản kiểm thử

Một môi trường có thể truy cập được nhưng chưa sẵn sàng nếu dữ liệu cần thiết không tồn tại hoặc ở sai trạng thái. Kiểm tra:

- Tài khoản kiểm thử tồn tại, đang hoạt động và có đúng vai trò.
- Dữ liệu seed hoặc fixture đã được nạp đúng phiên bản.
- Các đối tượng mẫu có trạng thái ban đầu phù hợp với kịch bản.
- Dữ liệu không bị một lượt chạy trước thay đổi hoặc xóa.
- Các worker song song không dùng chung dữ liệu có thể gây xung đột.
- Có cách tạo lại và dọn dẹp dữ liệu sau kiểm tra.

Ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã được ẩn danh. Không đưa dữ liệu cá nhân hay dữ liệu sản xuất vào môi trường kiểm thử nếu chưa có cơ chế bảo vệ được phê duyệt. Smoke test nên sử dụng dữ liệu riêng, dễ nhận diện và có thể tái tạo.

### 2.5. Quyền truy cập và bảo mật

Xác nhận người hoặc job chạy kiểm thử có thể truy cập đúng tài nguyên và chỉ có quyền cần thiết. Kiểm tra đăng nhập, phân quyền và khả năng gọi API bằng tài khoản kiểm thử. Không dùng tài khoản quản trị chung nếu kịch bản thực tế cần vai trò người dùng thông thường, vì điều đó có thể che giấu lỗi phân quyền.

Nếu môi trường dùng chứng chỉ, token hoặc secret được cấp tự động, cần xác nhận chúng còn hiệu lực và đúng phạm vi. Bằng chứng nên ghi nhận mã tài khoản giả lập hoặc vai trò, không ghi thông tin xác thực.

## 3. Thiết kế bộ smoke test có giá trị

Một bộ smoke test tốt tập trung vào những điều kiện nếu không đạt thì các bước kiểm thử tiếp theo sẽ không có ý nghĩa hoặc không thể thực thi. Mỗi test nên có mục tiêu, điều kiện tiên quyết, thao tác, kết quả mong đợi và cách thu thập bằng chứng.

### 3.1. Chọn phạm vi theo rủi ro

Hãy bắt đầu từ các luồng quan trọng nhất và các phụ thuộc có khả năng chặn kiểm thử. Có thể dùng các câu hỏi sau để chọn test:

1. Nếu điều kiện này sai, bao nhiêu bài kiểm thử khác sẽ thất bại theo?
2. Đây có phải luồng thiết yếu mà môi trường phải hỗ trợ không?
3. Lỗi triển khai hoặc cấu hình nào thường xảy ra ở khu vực này?
4. Có thể xác nhận điều kiện bằng một kiểm tra nhanh, ổn định và ít tác động không?
5. Kết quả có giúp chỉ ra nơi cần điều tra không?

Ví dụ, với một ứng dụng thương mại điện tử, bộ smoke test có thể xác nhận trang chính tải được, API danh mục trả về dữ liệu, tài khoản kiểm thử đăng nhập được, giỏ hàng đọc và cập nhật được, và một đơn hàng thử nghiệm có thể được tạo qua cổng thanh toán sandbox. Không nhất thiết phải chạy toàn bộ các biến thể giảm giá, vận chuyển và hoàn tiền ở giai đoạn này.

### 3.2. Bao phủ các lớp cần thiết

| Lớp kiểm tra | Ví dụ kiểm tra | Điều kiện đạt |
|---|---|---|
| Truy cập | DNS, TLS, route, endpoint chính | Địa chỉ đúng môi trường và phản hồi theo hợp đồng |
| Tiến trình/dịch vụ | Readiness endpoint, trạng thái instance | Dịch vụ đã sẵn sàng nhận yêu cầu |
| Ứng dụng | Trang hoặc API cốt lõi | Phản hồi đúng cấu trúc, không có lỗi ứng dụng |
| Phụ thuộc | Kết nối DB, cache hoặc broker cần thiết | Thao tác đọc/ghi được phép hoàn thành |
| Cấu hình | Feature flag, locale, phiên bản schema | Giá trị phù hợp với cấu hình kiểm thử đã khai báo |
| Xác thực/phân quyền | Đăng nhập bằng vai trò kiểm thử, gọi API được phép | Thành công với quyền đúng; thao tác bị cấm vẫn bị từ chối |
| Dữ liệu | Đọc fixture và tạo đối tượng thử | Dữ liệu đúng trạng thái, có thể nhận diện và dọn dẹp |
| Luồng nghiệp vụ | Một đường đi quan trọng đầu-cuối | Kết quả nghiệp vụ đúng và có thể truy vết |

Không phải môi trường nào cũng cần kiểm tra tất cả các lớp bằng cùng một bài. Có thể dùng endpoint readiness cho trạng thái dịch vụ, truy vấn kiểm tra có giới hạn cho dữ liệu, và một luồng API hoặc giao diện ngắn để xác nhận nghiệp vụ. Chọn lớp phù hợp giúp test nhanh và giảm phụ thuộc không cần thiết.

### 3.3. Giữ mỗi kiểm tra nhỏ và có chẩn đoán

Mỗi test nên xác nhận một điều kiện chính. Nếu một kịch bản dài thực hiện mười thao tác rồi mới thất bại, rất khó xác định điều kiện nào chưa đạt. Có thể nhóm các test trong một đợt smoke nhưng cần báo cáo kết quả riêng cho từng test hoặc từng nhóm phụ thuộc.

Một mô tả test nên có cấu trúc:

| Thành phần | Nội dung |
|---|---|
| ID và mục tiêu | Mã test duy nhất và điều kiện cần xác nhận |
| Điều kiện tiên quyết | Môi trường, build, vai trò, dữ liệu và trạng thái cần có |
| Thao tác | Các bước hoặc request được thực hiện |
| Kết quả mong đợi | Mã phản hồi, dữ liệu, trạng thái hoặc hành vi cần thấy |
| Giới hạn | Timeout, số lần thử, phạm vi dữ liệu và điều kiện dừng |
| Bằng chứng | Run ID, log, trace, mã đối tượng và kết quả từng bước |
| Dọn dẹp | Cách xóa hoặc hoàn nguyên dữ liệu do test tạo ra |

Ví dụ, `SMK-AUTH-001` không nên chỉ ghi “kiểm tra đăng nhập”. Nó cần nêu tài khoản thử thuộc vai trò nào, endpoint hoặc màn hình nào được sử dụng, kết quả xác thực mong đợi, thông tin nào được lưu lại và cách bảo đảm không lộ token.

## 4. Trình tự thực thi smoke test

Thực thi theo thứ tự từ điều kiện nền đến luồng nghiệp vụ. Khi một điều kiện nền quan trọng không đạt, các test phụ thuộc vào nó nên được đánh dấu `BLOCKED` hoặc `NOT RUN` thay vì tiếp tục tạo ra nhiều lỗi thứ cấp.

```mermaid
flowchart TD
    A[Nhận diện môi trường và build mục tiêu] --> B[Kiểm tra triển khai, route và hạ tầng]
    B --> C{Điều kiện nền đạt?}
    C -->|Không| X[Chặn đợt kiểm thử và ghi nhận lỗi môi trường]
    C -->|Có| D[Kiểm tra cấu hình và phụ thuộc]
    D --> E{Phụ thuộc thiết yếu sẵn sàng?}
    E -->|Không| X
    E -->|Có| F[Kiểm tra tài khoản và dữ liệu]
    F --> G{Dữ liệu và quyền hợp lệ?}
    G -->|Không| X
    G -->|Có| H[Chạy luồng nghiệp vụ smoke]
    H --> I[Thu thập kết quả và bằng chứng]
    I --> J{Đạt tiêu chí sẵn sàng?}
    J -->|Không| X
    J -->|Có| K[Bàn giao môi trường cho đợt kiểm thử]
```

### Bước 1: Nhận diện môi trường và build

Ghi lại tên môi trường, URL hoặc mã môi trường, build, commit và thời điểm triển khai. Nếu có nhiều dịch vụ, ghi nhận phiên bản của những dịch vụ nằm trong đường đi được kiểm tra. Xác nhận test runner đang trỏ tới đúng môi trường để tránh chạy nhầm vào development, staging hoặc production.

### Bước 2: Kiểm tra hạ tầng và endpoint

Kiểm tra DNS, TLS, route và endpoint readiness của các dịch vụ thiết yếu. Endpoint readiness cần phản ánh khả năng nhận công việc theo thiết kế của dịch vụ. Với kiến trúc có nhiều instance, xác nhận trạng thái của các instance hoặc dùng cơ chế kiểm tra của nền tảng triển khai để phát hiện instance chưa sẵn sàng.

Phân biệt:

- **Liveness:** tiến trình còn hoạt động và không cần bị khởi động lại.
- **Readiness:** tiến trình có đủ điều kiện nhận lưu lượng hoặc công việc.
- **Startup probe:** tiến trình đã hoàn thành giai đoạn khởi động ban đầu.

Các probe này phục vụ vận hành dịch vụ. Smoke test vẫn cần xác nhận những khả năng mà probe không bao phủ, chẳng hạn xác thực người dùng hoặc một thao tác nghiệp vụ thiết yếu.

### Bước 3: Kiểm tra phụ thuộc và cấu hình

Thực hiện các kiểm tra nhẹ, có giới hạn đối với cơ sở dữ liệu, cache, broker hoặc dịch vụ ngoài. Ví dụ, ứng dụng có thể thực hiện truy vấn đọc đơn giản hoặc kiểm tra một thao tác ghi vào vùng dữ liệu thử nghiệm được kiểm soát. Tránh chạy truy vấn nặng hoặc tạo dữ liệu không thể dọn dẹp chỉ để xác nhận kết nối.

Đọc thông tin cấu hình đã công bố qua cơ chế an toàn, chẳng hạn phiên bản cấu hình hoặc trạng thái feature flag. Xác nhận ứng dụng đang sử dụng đúng endpoint và chế độ sandbox. Không in giá trị secret ra log.

### Bước 4: Kiểm tra tài khoản và dữ liệu

Đăng nhập bằng tài khoản kiểm thử phù hợp, xác nhận vai trò và quyền. Đọc một fixture hoặc tạo một đối tượng thử nghiệm với mã duy nhất cho lần chạy. Nếu smoke test cần cập nhật dữ liệu, thao tác phải có phạm vi giới hạn và cách hoàn nguyên rõ ràng.

Nên ưu tiên API hoặc cơ chế setup được hỗ trợ để tạo dữ liệu. Nếu cần thao tác giao diện, giữ kịch bản ngắn và dùng selector ổn định. Không phụ thuộc vào dữ liệu do một người kiểm thử khác tạo thủ công từ nhiều ngày trước.

### Bước 5: Chạy một luồng nghiệp vụ đại diện

Chọn đường đi đủ để xác nhận các thành phần quan trọng phối hợp với nhau. Ví dụ, một luồng đặt hàng có thể gồm đọc danh mục, tạo giỏ hàng, xác nhận thông tin giao hàng và tạo giao dịch thử trong sandbox. Kết quả mong đợi phải xác định được bằng trạng thái đơn hàng, mã giao dịch giả lập hoặc phản hồi API.

Không cần kiểm tra tất cả quy tắc nghiệp vụ trong smoke test. Những trường hợp biên, biến thể dữ liệu và hồi quy rộng được thực hiện ở các bộ kiểm thử chuyên biệt sau khi môi trường đã sẵn sàng.

### Bước 6: Tổng hợp và đưa ra quyết định

Gộp kết quả theo từng điều kiện, kiểm tra các test phụ thuộc và xác định trạng thái chung. Chỉ bàn giao môi trường khi các điều kiện bắt buộc đạt hoặc mọi ngoại lệ đã được đánh giá và chấp thuận theo quy trình của nhóm. Ghi rõ người hoặc nhóm nhận bàn giao, build, thời điểm và các giới hạn còn lại.

## 5. Tiêu chí đạt, chặn và trạng thái kết quả

Tiêu chí cần được định nghĩa trước khi chạy để tránh diễn giải kết quả theo cảm tính. Có thể dùng các trạng thái sau:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| `PASS` | Điều kiện được kiểm tra và đáp ứng kết quả mong đợi | Cho phép các bước phụ thuộc tiếp tục |
| `FAIL` | Đã thực thi nhưng kết quả không đáp ứng kỳ vọng | Phân tích và ghi nhận lỗi phù hợp |
| `BLOCKED` | Không thể thực thi do một điều kiện tiên quyết chưa đạt | Xử lý điều kiện chặn rồi chạy lại |
| `NOT RUN` | Không thực hiện trong đợt này | Ghi lý do và đánh giá ảnh hưởng tới phạm vi |
| `WARN` | Có bất thường chưa chặn theo chính sách đã định nghĩa | Ghi rõ rủi ro, owner và quyết định chấp nhận |

Không được gộp `BLOCKED`, `NOT RUN` hoặc `WARN` thành `PASS`. Nếu một kiểm tra bắt buộc thất bại, trạng thái chung của smoke test phải chặn việc bắt đầu các kiểm thử phụ thuộc. Nếu một kiểm tra không bắt buộc có cảnh báo, báo cáo cần nêu rõ ai chấp nhận rủi ro và phạm vi nào bị ảnh hưởng.

### Xác định ngưỡng và timeout

Đặt timeout dựa trên đặc tính dịch vụ, điều kiện môi trường và mục tiêu vận hành. Dùng timeout riêng cho kết nối, phản hồi và toàn bộ luồng để biết bước nào bị chậm. Nếu cần retry cho lỗi tạm thời, quy định số lần thử và khoảng chờ có giới hạn; lưu cả lần thất bại đầu tiên. Retry không được che giấu lỗi không ổn định.

Với kiểm tra hiệu năng nhẹ trong smoke test, chỉ dùng ngưỡng có cơ sở từ yêu cầu hoặc dữ liệu vận hành. Không tự đặt một con số tùy ý rồi xem đó là tiêu chí chất lượng chung cho mọi môi trường. Mục tiêu ở đây là phát hiện dịch vụ không đáp ứng điều kiện tối thiểu đã thống nhất, không phải thay thế bài kiểm thử hiệu năng.

### Điều kiện dừng sớm

Nên dừng sớm khi một điều kiện nền làm cho các kiểm tra sau không còn ý nghĩa, chẳng hạn:

- Build hoặc môi trường không đúng mục tiêu.
- Endpoint chính không truy cập được.
- Cơ sở dữ liệu thiết yếu chưa sẵn sàng hoặc migration thất bại.
- Tài khoản kiểm thử không thể xác thực do lỗi cấp quyền hoặc cấu hình.
- Dữ liệu chuẩn bị sai trạng thái và không thể tạo lại an toàn.
- Một thao tác có nguy cơ gây tác động ngoài phạm vi kiểm thử.

Dừng sớm giúp giảm nhiễu và tránh tạo dữ liệu lỗi. Báo cáo phải nêu test nào đã chạy, test nào bị chặn và điều kiện gốc gây chặn.

## 6. Ví dụ: xác nhận môi trường staging trước khi kiểm thử thanh toán

Giả sử nhóm chuẩn bị kiểm thử một phiên bản mới của ứng dụng bán hàng. Mục tiêu là xác nhận staging có thể hỗ trợ đợt kiểm thử thanh toán bằng dịch vụ sandbox.

### Phạm vi smoke test

| ID | Kiểm tra | Kết quả mong đợi | Mức độ |
|---|---|---|---|
| `SMK-DEPLOY-001` | Nhận diện build đang chạy | Build và commit khớp với bản được yêu cầu | Bắt buộc |
| `SMK-NET-001` | Truy cập endpoint ứng dụng qua TLS | DNS, chứng chỉ và route hợp lệ | Bắt buộc |
| `SMK-APP-001` | Kiểm tra readiness của API | Dịch vụ sẵn sàng nhận yêu cầu | Bắt buộc |
| `SMK-DB-001` | Đọc dữ liệu kiểm thử cần thiết | Kết nối và schema phù hợp | Bắt buộc |
| `SMK-AUTH-001` | Đăng nhập tài khoản kiểm thử | Xác thực thành công với vai trò dự kiến | Bắt buộc |
| `SMK-CATALOG-001` | Đọc một sản phẩm seed | Sản phẩm tồn tại và có trạng thái mong đợi | Bắt buộc |
| `SMK-PAY-001` | Tạo giao dịch thử trong sandbox | Giao dịch giả lập thành công và đơn có trạng thái đúng | Bắt buộc cho đợt thanh toán |
| `SMK-OBS-001` | Kiểm tra log và trace | Có thể tìm sự kiện theo run ID hoặc correlation ID | Bắt buộc theo quy trình truy vết |

### Thực hiện

**1. Xác nhận build.** Người vận hành lấy build number và commit từ kết quả triển khai, so sánh với thông tin đợt kiểm thử. Nếu build không khớp, dừng tại đây để tránh chạy trên phiên bản không được yêu cầu.

**2. Kiểm tra đường truy cập.** Test runner gọi endpoint qua hostname staging đã cấu hình, xác nhận TLS và route. Nếu DNS trỏ nhầm môi trường hoặc chứng chỉ không hợp lệ, ghi `FAIL` cho kiểm tra truy cập và không tiếp tục các test nghiệp vụ.

**3. Kiểm tra API và cơ sở dữ liệu.** Gọi readiness endpoint, sau đó thực hiện truy vấn đọc giới hạn tới dữ liệu seed. Báo cáo ghi trạng thái và mã tương quan; không lưu thông tin kết nối hoặc secret.

**4. Kiểm tra quyền và dữ liệu.** Đăng nhập bằng tài khoản QA có vai trò khách hàng thử nghiệm. Đọc sản phẩm seed, xác nhận sản phẩm còn hoạt động và có thể thêm vào giỏ. Tạo dữ liệu với mã lần chạy để không xung đột với các job khác.

**5. Kiểm tra luồng thanh toán.** Tạo đơn thử và gọi dịch vụ thanh toán sandbox. Xác nhận phản hồi, mã giao dịch giả lập và trạng thái đơn hàng. Dọn dẹp hoặc đánh dấu dữ liệu thử nghiệm theo chính sách của môi trường.

**6. Bàn giao.** Nếu mọi kiểm tra bắt buộc đều `PASS`, nhóm QA có thể bắt đầu bộ kiểm thử chức năng và hồi quy theo kế hoạch. Nếu dịch vụ thanh toán sandbox không sẵn sàng, các test cần thanh toán được đánh dấu `BLOCKED`; nhóm ghi nhận phụ thuộc bị lỗi và thông báo cho owner môi trường để xử lý.

### Ví dụ bản ghi kết quả

```yaml
smoke_run_id: SMOKE-STG-2026-12-11-004
environment: staging
build: build-1842
commit: 7f3a2c1
started_at: "2026-12-11T09:00:00+07:00"
scope: checkout-readiness
checks:
  - id: SMK-DEPLOY-001
    status: PASS
  - id: SMK-NET-001
    status: PASS
  - id: SMK-APP-001
    status: PASS
  - id: SMK-DB-001
    status: PASS
  - id: SMK-AUTH-001
    status: PASS
  - id: SMK-CATALOG-001
    status: PASS
  - id: SMK-PAY-001
    status: PASS
  - id: SMK-OBS-001
    status: PASS
overall_status: PASS
decision: READY_FOR_TESTING
evidence:
  report: smoke-report.html
  correlation_id: smoke-20261211-004
```

Đây là dữ liệu minh họa để mô tả cấu trúc báo cáo. Tên trường có thể điều chỉnh theo hệ thống quản lý kiểm thử. Trong báo cáo thực tế, cần lưu thời điểm kết thúc, thời lượng, kết quả từng bước, liên kết log và người hoặc job thực thi; không ghi token, mật khẩu hoặc dữ liệu cá nhân.

## 7. Tích hợp smoke test vào CI/CD và quy trình vận hành

Smoke test có giá trị nhất khi được chạy tự động ở đúng thời điểm và có thể chặn các bước phụ thuộc khi điều kiện chưa đạt. Một quy trình triển khai có thể tổ chức như sau:

1. Build và kiểm tra tĩnh mã nguồn.
2. Triển khai build lên môi trường mục tiêu.
3. Chờ các thành phần hoàn tất startup và readiness.
4. Chạy smoke test môi trường.
5. Nếu đạt, mở cổng cho kiểm thử chức năng, hồi quy hoặc kiểm thử chuyên sâu.
6. Nếu không đạt, giữ trạng thái đợt kiểm thử ở mức blocked, lưu bằng chứng và chuyển lỗi tới owner phù hợp.

```mermaid
flowchart LR
    A[Build] --> B[Deploy]
    B --> C[Readiness]
    C --> D[Smoke test]
    D -->|PASS| E[Functional / Regression]
    D -->|FAIL hoặc BLOCKED| F[Stop gate và triage]
    F --> G[Khắc phục môi trường hoặc build]
    G --> C
```

### Tách smoke gate khỏi các bước kiểm thử sâu

Smoke gate nên chạy nhanh và tạo kết quả dễ hiểu. Các kiểm tra tốn thời gian hoặc có nhiều biến thể dữ liệu thuộc về các giai đoạn sau. Nếu smoke test chứa quá nhiều trường hợp, pipeline sẽ chậm và khó xác định nguyên nhân khi thất bại.

Khi một test smoke thất bại, pipeline nên:

- Lưu kết quả từng kiểm tra, log và trace trước khi kết thúc job.
- Giữ nguyên trạng thái thất bại ban đầu dù có chạy retry.
- Gắn run ID, build và môi trường vào báo cáo.
- Đánh dấu các job phụ thuộc là blocked hoặc không khởi chạy.
- Cung cấp liên kết tới log triển khai và thông tin owner môi trường.

Không nên tự động tiếp tục toàn bộ bộ hồi quy chỉ vì một bước smoke test được retry thành công. Cần áp dụng chính sách đã định nghĩa: kiểm tra nào cho phép retry, trường hợp nào cần điều tra và ai có quyền chấp nhận ngoại lệ.

### Chạy lại sau khi khắc phục

Khi môi trường được sửa, chạy lại smoke test trên cùng build nếu build không thay đổi và điều kiện kiểm tra vẫn phù hợp. Nếu đã triển khai build mới hoặc thay đổi cấu hình, tạo run ID mới và ghi nhận phiên bản mới. Không ghi đè báo cáo thất bại trước đó vì nó là bằng chứng về trạng thái ban đầu và giúp truy vết thời gian xử lý.

Nếu một lỗi môi trường lặp lại thường xuyên, tạo defect hoặc ticket vận hành liên kết tới các lần chạy liên quan. Điều này giúp phân biệt lỗi ứng dụng với vấn đề hạ tầng có tính hệ thống.

## 8. Phân tích thất bại và xử lý bất thường

Smoke test thất bại không tự động có nghĩa là sản phẩm có defect. Cần xác định lớp gây lỗi và xem xét bằng chứng theo thứ tự từ điều kiện nền tới ứng dụng.

| Nhóm nguyên nhân | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Sai môi trường hoặc build | URL, build hoặc commit không khớp | Kiểm tra tham số pipeline và kết quả triển khai |
| Hạ tầng/mạng | DNS, TLS, route hoặc kết nối thất bại | Kiểm tra network, ingress, firewall và trạng thái nền tảng |
| Ứng dụng | Exception, lỗi xử lý hoặc phản hồi sai | Đối chiếu log ứng dụng, trace và commit |
| Phụ thuộc | DB, cache, broker hoặc sandbox không sẵn sàng | Kiểm tra trạng thái dịch vụ, credential và tương thích phiên bản |
| Cấu hình | Feature flag, endpoint hoặc locale sai | So sánh cấu hình thực tế với cấu hình được phê duyệt |
| Dữ liệu | Fixture thiếu, sai trạng thái hoặc xung đột | Tạo lại dữ liệu cô lập và kiểm tra seed |
| Quyền truy cập | 401, 403 hoặc thao tác bị từ chối ngoài dự kiến | Kiểm tra vai trò, scope và thời hạn credential |
| Mã smoke test | Selector, assertion hoặc setup lỗi | Xem xét test code, helper và thay đổi giao diện/API |
| Không ổn định | Cùng điều kiện nhưng kết quả thay đổi | Thu thập nhiều run, xem xét timeout, đồng bộ và tài nguyên dùng chung |

### Quy trình triage

1. Xác nhận run ID, build, môi trường và thời điểm thực thi.
2. Xác định test đầu tiên thất bại và các test sau đó bị chặn.
3. Đọc log triển khai, log ứng dụng, phản hồi dịch vụ và trace theo correlation ID.
4. So sánh cấu hình và dữ liệu với điều kiện đã định nghĩa.
5. Thử tái hiện bằng một lần chạy có kiểm soát, tránh thay đổi nhiều yếu tố cùng lúc.
6. Phân loại lỗi là sản phẩm, môi trường, dữ liệu, cấu hình, phụ thuộc hoặc mã test.
7. Ghi nhận owner, hành động khắc phục và điều kiện cần để chạy lại.

Nếu chưa xác định được nguyên nhân, giữ trạng thái `FAIL` hoặc `BLOCKED` phù hợp và ghi rõ điều chưa biết. Không đổi kết quả thành `PASS` chỉ vì một lần chạy lại tình cờ thành công.

### Phân biệt lỗi tạm thời và flaky test

Một lỗi mạng nhất thời có thể được chính sách retry xử lý, nhưng nếu cùng một smoke test thường xuyên thay đổi giữa pass và fail thì bộ kiểm tra có thể đang flaky. Nguyên nhân thường gặp gồm timeout cố định quá ngắn, phụ thuộc chưa ổn định, dữ liệu dùng chung, cleanup không đầy đủ hoặc test chạy trước khi dịch vụ thực sự sẵn sàng.

Để xử lý:

- Dùng điều kiện chờ có ý nghĩa thay vì chỉ sleep một khoảng thời gian cố định.
- Tạo dữ liệu riêng cho mỗi run và worker.
- Kiểm soát thời gian, múi giờ và phụ thuộc bên ngoài.
- Đặt timeout theo từng bước và ghi lại thời lượng thực tế.
- Giữ bằng chứng của cả lần pass và fail để so sánh.
- Giao owner và thời hạn xử lý nếu phải tạm cách ly test.

Smoke test là cổng quan trọng của pipeline nên cần có độ ổn định cao. Một test flaky làm giảm niềm tin vào toàn bộ tín hiệu sẵn sàng và có thể khiến nhóm bỏ qua cảnh báo thật.

## 9. Bằng chứng và khả năng truy vết

Kết luận “môi trường sẵn sàng” cần được hỗ trợ bởi bằng chứng. Mỗi lần chạy nên lưu tối thiểu:

- Run ID và thời điểm bắt đầu/kết thúc.
- Tên môi trường, URL hoặc mã môi trường.
- Build, commit và phiên bản các dịch vụ liên quan.
- Cấu hình hoặc phiên bản cấu hình đã áp dụng.
- Danh sách test, trạng thái và thời lượng từng test.
- Kết quả mong đợi và thực tế của các bước thất bại.
- Log, trace, correlation ID và mã đối tượng dữ liệu thử.
- Người hoặc job thực thi, owner xử lý lỗi và quyết định cuối cùng.

Với lỗi, lưu bằng chứng đủ để tái hiện nhưng cần lọc thông tin nhạy cảm. Không đưa token, mật khẩu, cookie, dữ liệu cá nhân hoặc nội dung giao dịch thật vào ảnh chụp và log chia sẻ. Nếu cần kiểm tra request/response, che các trường nhạy cảm trước khi lưu.

Liên kết smoke run với deployment run và đợt kiểm thử tiếp theo. Khi một bộ hồi quy thất bại, người phân tích có thể xác định môi trường đã vượt qua smoke gate nào, build nào được dùng và điều kiện nào đã được xác nhận trước đó.

## 10. Bảo trì bộ smoke test

Môi trường, kiến trúc và luồng nghiệp vụ thay đổi theo thời gian. Bộ smoke test cần được xem xét định kỳ để luôn phản ánh các điều kiện thiết yếu hiện tại.

Các hoạt động bảo trì nên gồm:

- Rà soát danh sách test khi kiến trúc, dịch vụ hoặc luồng quan trọng thay đổi.
- Loại bỏ kiểm tra trùng lặp và giữ mỗi test có một mục tiêu rõ.
- Cập nhật fixture, tài khoản và dữ liệu khi schema hoặc quy tắc nghiệp vụ thay đổi.
- Xác minh endpoint readiness phản ánh đúng khả năng nhận công việc.
- Theo dõi thời gian chạy, tỷ lệ flaky, nguyên nhân thất bại và số lần bị chặn.
- Gán owner cho test và các phụ thuộc môi trường quan trọng.
- Kiểm tra việc dọn dẹp dữ liệu, quản lý secret và lưu trữ bằng chứng.
- Đánh giá lại các ngưỡng timeout theo dữ liệu thực tế và mục tiêu môi trường.

Không nên mở rộng smoke suite bằng cách đưa mọi test hồi quy vào. Nếu một điều kiện cần nhiều dữ liệu, nhiều biến thể hoặc thời gian chạy dài, hãy đặt nó ở bộ kiểm thử phù hợp và giữ smoke test ở vai trò xác nhận sẵn sàng.

### Chỉ số vận hành hữu ích

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Thời gian hoàn tất smoke suite | Thời gian chờ trước khi bắt đầu kiểm thử sâu | Theo dõi xu hướng và tìm test làm chậm gate |
| Tỷ lệ smoke run đạt ngay lần đầu | Mức ổn định của triển khai và môi trường | Phân tích theo build, môi trường và nhóm phụ thuộc |
| Tỷ lệ flaky của từng test | Mức tin cậy của tín hiệu | Ưu tiên điều tra test có kết quả không ổn định |
| Số lần bị chặn theo nguyên nhân | Nguồn gây gián đoạn đợt kiểm thử | Xác định vấn đề lặp ở hạ tầng, dữ liệu hoặc cấu hình |
| Thời gian từ fail đến ready | Tốc độ khắc phục môi trường | Phân tích thời gian phát hiện, triage và sửa |
| Tỷ lệ test bị bỏ qua/cách ly | Khoảng trống trong xác nhận sẵn sàng | Theo dõi owner, lý do và thời hạn khôi phục |

Đọc chỉ số cùng với bối cảnh. Tỷ lệ pass cao không có ý nghĩa nếu bộ smoke test bỏ sót một phụ thuộc quan trọng. Thời gian chạy ngắn cũng không phải mục tiêu nếu phải cắt bỏ điều kiện thiết yếu. Ưu tiên độ tin cậy và khả năng chẩn đoán.

## 11. Checklist trước khi bàn giao môi trường

Người phụ trách có thể dùng checklist sau để xác nhận đợt smoke test đã hoàn tất:

- [ ] Đúng môi trường, URL và build mục tiêu đã được xác nhận.
- [ ] Triển khai hoàn tất; dịch vụ và instance thiết yếu đã sẵn sàng.
- [ ] DNS, TLS, route và endpoint cần thiết hoạt động.
- [ ] Các phụ thuộc bắt buộc có thể truy cập và tương thích.
- [ ] Cấu hình, feature flag và chế độ sandbox phù hợp.
- [ ] Tài khoản, vai trò và quyền truy cập kiểm thử hợp lệ.
- [ ] Dữ liệu seed và trạng thái ban đầu đã được xác nhận.
- [ ] Các luồng smoke bắt buộc đạt kết quả mong đợi.
- [ ] Test bị fail, blocked, warn hoặc not run có lý do và owner.
- [ ] Log, trace, run ID và báo cáo có thể truy xuất; secret đã được bảo vệ.
- [ ] Dữ liệu do smoke test tạo ra đã được dọn dẹp hoặc đánh dấu theo chính sách.
- [ ] Quyết định `READY_FOR_TESTING` hoặc `NOT_READY` đã được ghi nhận và bàn giao.

Checklist cần được điều chỉnh theo sản phẩm và môi trường. Một mục không áp dụng phải được ghi rõ lý do thay vì mặc định xem như đã đạt.

## 12. Nguyên tắc vận hành cần ghi nhớ

- Định nghĩa điều kiện sẵn sàng trước khi chạy smoke test.
- Kiểm tra từ build, hạ tầng và phụ thuộc tới tài khoản, dữ liệu và luồng nghiệp vụ.
- Kết hợp health/readiness probe với các thao tác có ý nghĩa; một endpoint khỏe không chứng minh toàn bộ luồng hoạt động.
- Giữ bộ smoke test nhỏ, nhanh, ổn định và có khả năng chẩn đoán.
- Đặt timeout, retry và điều kiện dừng rõ ràng; lưu cả thất bại ban đầu.
- Không coi `BLOCKED`, `WARN` hoặc `NOT RUN` là `PASS`.
- Chỉ bàn giao môi trường khi các điều kiện bắt buộc đạt hoặc ngoại lệ được chấp nhận rõ ràng.
- Lưu bằng chứng có ngữ cảnh, bảo vệ secret và liên kết kết quả với build, deployment và đợt kiểm thử.
- Bảo trì smoke suite theo thay đổi của kiến trúc, dữ liệu và rủi ro.

Smoke test tạo ra một điểm kiểm soát đáng tin cậy giữa triển khai và kiểm thử chuyên sâu. Khi tiêu chí sẵn sàng được định nghĩa rõ, dữ liệu được cô lập và kết quả có thể truy vết, nhóm có thể bắt đầu đợt kiểm thử với điều kiện đã biết, giảm thất bại dây chuyền và tập trung điều tra đúng nguyên nhân khi môi trường chưa đạt.
