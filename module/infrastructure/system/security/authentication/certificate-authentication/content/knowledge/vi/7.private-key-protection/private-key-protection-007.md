# Mật khẩu bảo vệ khóa riêng và bài toán cấp mật khẩu khi khởi chạy dịch vụ

Khóa riêng là bí mật có thể cho phép chủ thể ký dữ liệu, xác thực với hệ thống khác hoặc thực hiện thao tác mật mã quan trọng. Mật khẩu bảo vệ khóa riêng giúp hạn chế việc sử dụng khóa khi tệp hoặc vật mang khóa bị truy cập trái phép. Tuy nhiên, mã hóa khóa bằng mật khẩu chỉ giải quyết một phần bài toán: **dịch vụ tự động cần lấy mật khẩu ở đâu để mở khóa khi khởi chạy, khởi động lại hoặc phục hồi sau sự cố?**

Nếu mật khẩu chỉ được lưu cạnh tệp khóa, kẻ tấn công lấy được cả hai và lớp bảo vệ gần như mất tác dụng. Nếu mật khẩu chỉ do người vận hành nhập bằng tay, dịch vụ có thể không tự khởi động lại khi mất điện hoặc cần phục hồi tự động. Nếu bí mật được lưu trong một hệ thống quản lý bí mật, dịch vụ vẫn cần một danh tính hoặc cơ chế khởi tạo đủ tin cậy để truy cập hệ thống đó.

Bài học này phân tích cách mật khẩu bảo vệ khóa riêng, các lựa chọn cung cấp bí mật cho dịch vụ không có người trực, cách xử lý vòng đời và các rủi ro vận hành. Nội dung thuộc phạm vi security chung, áp dụng độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Mật khẩu bảo vệ khóa riêng có tác dụng gì?

Một khóa riêng có thể được lưu dưới dạng dữ liệu đã mã hóa. Người có tệp khóa nhưng không có mật khẩu phù hợp sẽ khó khôi phục khóa riêng, với điều kiện thuật toán mã hóa, cơ chế dẫn xuất khóa và mật khẩu đều đủ mạnh.

Mô hình khái quát:

```text
Khóa riêng gốc
     |
     v
Mã hóa bằng khóa bảo vệ
     |
     v
Tệp khóa riêng đã mã hóa
     |
     +---- được lưu trữ / sao lưu

Mật khẩu bảo vệ
     |
     v
KDF + salt + tham số chi phí
     |
     v
Khóa mã hóa tệp khóa
     |
     v
Giải mã khi chủ thể được phép sử dụng khóa
```

Mật khẩu thường không được dùng trực tiếp làm khóa mã hóa. Một hàm dẫn xuất khóa từ mật khẩu (Password-Based Key Derivation Function, PBKDF) kết hợp mật khẩu với salt và tham số chi phí để tạo khóa mã hóa có độ dài phù hợp.

Mật khẩu bảo vệ khóa riêng giúp:

- Giảm nguy cơ sử dụng khóa khi chỉ có được bản sao tệp khóa đã mã hóa.
- Tạo một lớp kiểm soát bổ sung khi khóa được lưu trên phương tiện có thể bị sao chép.
- Hạn chế việc người có quyền đọc tệp nhưng không có quyền sử dụng khóa có thể lập tức lấy được khóa riêng.
- Hỗ trợ phân tách quyền quản lý tệp khóa và quyền cung cấp bí mật mở khóa.

Mật khẩu **không** tự bảo vệ được khóa trong mọi tình huống. Khi dịch vụ đã giải mã khóa và sử dụng nó, khóa hoặc khả năng gọi thao tác ký có thể bị lạm dụng bởi tiến trình, người dùng hoặc phần mềm độc hại có đủ quyền. Mật khẩu cũng không ngăn được việc đoán ngoại tuyến nếu kẻ tấn công lấy được tệp mã hóa và mật khẩu yếu.

## 2. Phân biệt mật khẩu, khóa mã hóa và khóa riêng

Ba khái niệm thường bị gọi lẫn nhau:

| Thành phần | Vai trò | Có cần giữ bí mật? |
|---|---|---|
| Khóa riêng | Thực hiện thao tác mật mã của chủ thể | Có, phải được bảo vệ nghiêm ngặt |
| Mật khẩu / passphrase bảo vệ | Bí mật do người hoặc quy trình cung cấp để mở khóa dữ liệu khóa | Có |
| Khóa mã hóa tệp (key-encryption key) | Khóa mật mã thực tế dùng để mã hóa hoặc giải mã dữ liệu khóa riêng | Có |
| Salt | Giá trị riêng dùng trong dẫn xuất khóa từ mật khẩu | Thường không |
| Tham số KDF | Điều khiển chi phí tính toán hoặc bộ nhớ của quá trình dẫn xuất | Thường không |
| Tệp khóa đã mã hóa | Dữ liệu khóa riêng ở trạng thái được bảo vệ | Có thể lưu trữ, nhưng vẫn cần kiểm soát truy cập và sao lưu |

Trong một thiết kế điển hình, mật khẩu được đưa qua KDF để tạo khóa mã hóa tệp. Khóa mã hóa này sau đó dùng để giải mã khóa riêng đã mã hóa. Tệp có thể chứa salt, tham số KDF, nonce hoặc IV và dữ liệu mã hóa; các giá trị này không thay thế mật khẩu.

Việc tách các vai trò giúp hiểu đúng điều gì sẽ lộ nếu tệp bị đánh cắp. Salt và tham số KDF có thể được công khai, nhưng chúng không làm cho mật khẩu yếu trở nên mạnh. Kẻ tấn công có thể thử đoán mật khẩu ngoại tuyến bằng cách dẫn xuất khóa và kiểm tra tính hợp lệ của dữ liệu giải mã.

## 3. Yêu cầu đối với mật khẩu bảo vệ khóa riêng

Mật khẩu cần đủ khó đoán để chống lại việc thử đoán ngoại tuyến. Những mật khẩu ngắn, phổ biến, dùng lại từ tài khoản khác hoặc dựa trên thông tin cá nhân có thể bị đoán nhanh ngay cả khi KDF có chi phí cao.

Các nguyên tắc:

- Ưu tiên passphrase dài, ngẫu nhiên và duy nhất cho khóa hoặc nhóm khóa theo chính sách.
- Không dùng tên dịch vụ, tên thiết bị, ngày tháng, mã nhân viên hoặc chuỗi có thể suy ra từ hồ sơ.
- Không tái sử dụng mật khẩu đăng nhập của người vận hành hoặc tài khoản dịch vụ.
- Không ghi mật khẩu vào tài liệu triển khai, mã nguồn, tập lệnh, log hoặc hệ thống quản lý cấu hình thông thường.
- Hạn chế số người và thành phần được phép truy cập bí mật.
- Có kế hoạch thay đổi mật khẩu khi người có quyền rời nhiệm vụ, nghi lộ hoặc thay đổi mô hình vận hành.

### Độ dài và tính ngẫu nhiên

Độ dài hữu ích khi mật khẩu được tạo ngẫu nhiên từ một tập giá trị đủ lớn. Một passphrase gồm nhiều từ được chọn ngẫu nhiên có thể dễ nhập và có entropy cao. Ngược lại, một câu dài lấy từ câu nói phổ biến hoặc thông tin công khai có thể vẫn dễ đoán.

Nếu con người tự đặt mật khẩu, không nên chỉ dựa vào quy tắc bắt buộc có chữ hoa, chữ thường, số và ký tự đặc biệt. Những quy tắc hình thức này không đảm bảo entropy. Cần ưu tiên độ dài, tính duy nhất và khả năng chống đoán theo mô hình tấn công.

### Mật khẩu của khóa không phải mật khẩu tài khoản

Mật khẩu bảo vệ khóa riêng có mục đích và vòng đời riêng. Không nên đồng nhất nó với mật khẩu đăng nhập của người vận hành, mật khẩu hệ điều hành hoặc mật khẩu tài khoản dịch vụ. Nếu một mật khẩu được dùng cho nhiều mục đích, sự cố ở một hệ thống có thể làm lộ khả năng mở khóa ở hệ thống khác.

## 4. KDF, salt và mã hóa dữ liệu khóa

KDF chuyển mật khẩu thành khóa mã hóa có độ dài phù hợp. KDF chuyên dùng cho mật khẩu được thiết kế để làm cho mỗi lần đoán tốn thời gian, bộ nhớ hoặc tài nguyên hơn so với hàm băm nhanh thông thường.

Các thuộc tính quan trọng:

- **Salt riêng:** mỗi lần bảo vệ khóa nên dùng salt phù hợp để tránh việc cùng mật khẩu tạo ra cùng khóa dẫn xuất và chống việc tái sử dụng bảng tra cứu.
- **Tham số chi phí:** thiết lập mức tiêu tốn tài nguyên phù hợp với môi trường và chính sách, nhằm làm chậm việc thử đoán nhưng vẫn cho phép người dùng hợp pháp mở khóa trong thời gian chấp nhận được.
- **Thuật toán được đánh giá:** sử dụng KDF và cơ chế mã hóa đã được xem xét, duy trì và chấp nhận trong chính sách mật mã.
- **Mã hóa có xác thực:** khi phù hợp, dùng cơ chế bảo vệ tính bí mật và tính toàn vẹn để phát hiện dữ liệu bị sửa đổi.
- **Quản lý phiên bản:** lưu đủ thông tin thuật toán và tham số để có thể mở khóa dữ liệu cũ và lập kế hoạch nâng cấp.

Các họ KDF như PBKDF2, scrypt hoặc Argon2 được thiết kế cho những mô hình sử dụng khác nhau. Việc lựa chọn phải xét yêu cầu tiêu chuẩn, khả năng tương thích, tài nguyên và chính sách áp dụng. Không nên tự đặt tham số tùy tiện hoặc dùng một hàm băm nhanh làm KDF mật khẩu.

KDF làm tăng chi phí đoán mật khẩu; nó không làm tăng entropy ban đầu của mật khẩu. Nếu mật khẩu quá yếu, kẻ tấn công vẫn có thể thử nhiều khả năng. Salt cũng không phải bí mật và không cần giữ kín.

### Ví dụ khái niệm

Giả sử một khóa riêng được bảo vệ bằng passphrase:

1. Hệ thống tạo salt ngẫu nhiên riêng.
2. KDF nhận passphrase, salt và tham số chi phí.
3. KDF tạo khóa mã hóa.
4. Cơ chế mã hóa dùng khóa đó để bảo vệ dữ liệu khóa riêng.
5. Tệp lưu dữ liệu mã hóa cùng salt, tham số và thông tin cần thiết để giải mã.
6. Khi mở khóa, quy trình lặp lại KDF với passphrase được cung cấp và dùng khóa dẫn xuất để giải mã, đồng thời kiểm tra tính toàn vẹn.

Không cần lưu passphrase cùng tệp khóa. Nếu lưu mật khẩu cạnh tệp, lớp bảo vệ bằng mật khẩu sẽ không còn ý nghĩa trước người có thể lấy cả hai.

## 5. Bài toán đặc biệt khi dịch vụ cần khóa ngay lúc khởi chạy

Dịch vụ tự động thường cần khóa riêng để xác thực, ký dữ liệu hoặc thiết lập kênh bảo mật. Khi khởi động, dịch vụ phải có khả năng sử dụng khóa trước khi phục vụ yêu cầu.

Nếu khóa riêng được mã hóa bằng mật khẩu, dịch vụ phải lấy mật khẩu trong giai đoạn khởi động. Đây là bài toán cấp bí mật (secret bootstrap).

Có một mâu thuẫn vận hành cần giải quyết:

- Nếu bắt buộc người vận hành nhập mật khẩu, dịch vụ có thể không tự khởi động lại khi không có người trực.
- Nếu lưu mật khẩu ở nơi tiến trình có thể đọc tự động, cần bảo vệ nơi lưu và danh tính có quyền đọc.
- Nếu mật khẩu nằm cùng tệp khóa, kẻ tấn công có thể lấy cả hai.
- Nếu dùng hệ thống quản lý bí mật, dịch vụ cần một phương thức xác thực ban đầu để truy cập hệ thống đó.
- Nếu dịch vụ không thể lấy bí mật, nó phải dừng hoặc chuyển sang trạng thái không phục vụ chức năng cần khóa; không được âm thầm dùng khóa yếu hoặc bỏ qua bảo vệ.

Do đó, câu hỏi thiết kế không chỉ là “mật khẩu nằm ở đâu?” mà còn là:

1. Thành phần nào được phép lấy mật khẩu?
2. Thành phần đó chứng minh danh tính với hệ thống cấp bí mật bằng cách nào?
3. Quyền truy cập được giới hạn theo khóa, dịch vụ và môi trường ra sao?
4. Bí mật được truyền và giữ trong bộ nhớ bao lâu?
5. Điều gì xảy ra khi hệ thống cấp bí mật không sẵn sàng?
6. Làm sao khởi động lại an toàn mà không cần con người nhập bí mật mỗi lần?

## 6. Các phương án cấp mật khẩu cho dịch vụ

Không có một phương án phù hợp cho mọi hệ thống. Lựa chọn phụ thuộc mức độ tự động hóa, khả năng bảo vệ phần cứng, yêu cầu sẵn sàng và mô hình đe dọa.

| Phương án | Cách hoạt động | Ưu điểm | Hạn chế và rủi ro |
|---|---|---|---|
| Nhập thủ công khi khởi động | Người được ủy quyền nhập passphrase qua kênh tương tác được bảo vệ | Bí mật không phải lưu sẵn cho dịch vụ | Không tự khởi động hoàn toàn; phụ thuộc người trực; cần quy trình bàn giao |
| Kho bí mật tập trung | Dịch vụ xác thực bằng danh tính workload rồi lấy bí mật được cấp quyền | Có kiểm soát truy cập, kiểm toán, xoay vòng và phân quyền | Cần giải quyết danh tính ban đầu và tính sẵn sàng của kho |
| Phần cứng bảo vệ khóa | Khóa được giữ trong mô-đun bảo mật; dịch vụ gọi thao tác ký hoặc giải mã | Có thể không cần xuất khóa riêng hoặc mật khẩu mở khóa ra tiến trình | Cần quản trị thiết bị, quyền sử dụng, tính sẵn sàng và phương án khôi phục |
| Cơ chế bảo vệ gắn với thiết bị | Bí mật hoặc khóa mở được ràng buộc với thiết bị, trạng thái khởi động hoặc điều kiện bảo mật | Giảm khả năng sao chép bí mật sang môi trường khác | Phụ thuộc khả năng bảo vệ và quy trình khôi phục; không tự chứng minh người dùng hợp pháp |
| Bí mật được cấp tạm thời | Thành phần tin cậy cấp thông tin mở khóa trong thời gian ngắn theo chính sách | Giảm thời gian bí mật tồn tại và hỗ trợ tự động hóa | Cần kiểm soát token, thời hạn, quyền và kênh truyền |

### 6.1. Nhập thủ công khi khởi động

Một người có thẩm quyền nhập passphrase khi dịch vụ khởi động. Phương án này có thể phù hợp với hệ thống ít khi khởi động lại, dịch vụ được vận hành trong môi trường kiểm soát chặt hoặc khóa có mức nhạy cảm cao.

Cần bảo đảm:

- Có xác minh danh tính người nhập và quyền được mở khóa.
- Passphrase không hiển thị hoặc được ghi vào log.
- Kênh nhập không bị tiến trình khác quan sát.
- Có quy trình khi người trực vắng mặt hoặc không thể mở khóa.
- Có kế hoạch phục hồi khi dịch vụ phải khởi động lại ngoài giờ.

Nhược điểm là tính sẵn sàng phụ thuộc con người. Với dịch vụ yêu cầu tự phục hồi, việc nhập thủ công mỗi lần có thể không đáp ứng mục tiêu vận hành.

### 6.2. Kho quản lý bí mật tập trung

Dịch vụ có thể lấy passphrase từ một hệ thống quản lý bí mật sau khi chứng minh danh tính của chính workload. Hệ thống cấp bí mật cần xác minh danh tính dịch vụ, kiểm tra quyền truy cập theo tài nguyên và ghi nhận hoạt động.

Mô hình:

```text
Dịch vụ khởi động
      |
      v
Chứng minh danh tính workload
      |
      v
Kho quản lý bí mật
      |
      | kiểm tra quyền
      v
Cấp bí mật mở khóa có giới hạn
      |
      v
Mở khóa riêng hoặc chuyển thao tác sang mô-đun bảo vệ
      |
      v
Dịch vụ sẵn sàng
```

Ưu điểm là mật khẩu không phải được ghi cứng trong mã nguồn hoặc tệp cấu hình thông thường. Quyền có thể được giới hạn theo dịch vụ, môi trường, khóa và thời gian. Hoạt động đọc bí mật có thể được kiểm toán.

Tuy nhiên, kho bí mật không giải quyết được mọi vấn đề. Nếu dịch vụ xác thực với kho bằng một mật khẩu tĩnh được lưu ngay cạnh tệp khóa, bài toán chỉ được chuyển sang một bí mật khác. Cần thiết kế danh tính workload hoặc một cơ chế khởi tạo tin cậy phù hợp.

### 6.3. Phần cứng bảo vệ khóa hoặc dịch vụ mật mã

Một mô-đun bảo mật phần cứng, thiết bị bảo vệ khóa hoặc dịch vụ mật mã chuyên dụng có thể giữ khóa riêng bên trong và chỉ cung cấp thao tác ký, giải mã hoặc xác thực theo quyền được cấp.

Trong mô hình này, dịch vụ không cần nhận khóa riêng ở dạng rõ. Nó gửi yêu cầu thao tác đến nơi giữ khóa; thành phần bảo vệ kiểm tra quyền và thực hiện phép toán bên trong.

Cần phân biệt:

- Khóa không xuất được khỏi phần cứng.
- Dịch vụ được phép gọi thao tác bằng khóa.
- Người hoặc workload được phép yêu cầu thao tác.
- Mức xác minh hiện diện hoặc phê duyệt cần thiết cho thao tác nhạy cảm.

Khóa không xuất được giảm nguy cơ bị sao chép, nhưng nếu dịch vụ bị xâm nhập và kẻ tấn công có thể gọi thao tác ký, khóa vẫn có thể bị lạm dụng. Cần giới hạn quyền, kiểm soát ngữ cảnh và giám sát hành vi sử dụng.

### 6.4. Bảo vệ gắn với thiết bị hoặc trạng thái khởi động

Một số kiến trúc có thể ràng buộc việc mở bí mật với thiết bị, phần cứng bảo mật hoặc trạng thái khởi động đã được đo lường. Bí mật chỉ được giải phóng khi điều kiện được đáp ứng.

Cách này có thể giảm khả năng sao chép bí mật sang thiết bị khác. Tuy nhiên, cần tính đến thay đổi phần cứng, cập nhật phần mềm, khôi phục hệ thống và các tình huống hợp pháp làm thay đổi trạng thái. Nếu chính sách quá chặt, một bản cập nhật bình thường có thể khiến dịch vụ không mở khóa được.

## 7. Giải quyết bài toán khởi tạo danh tính (bootstrap)

Khi dịch vụ cần lấy mật khẩu từ kho bí mật, nó phải xác thực trước. Nhưng nếu thông tin xác thực để truy cập kho bí mật cũng được bảo vệ bằng một bí mật khác, ta có thể rơi vào vòng lặp:

```text
Cần mật khẩu khóa riêng
       |
       v
Phải truy cập kho bí mật
       |
       v
Cần thông tin xác thực để truy cập kho
       |
       v
Thông tin xác thực lại cần một bí mật khác
```

Đây là vấn đề bootstrap. Cần có một gốc tin cậy hoặc cơ chế xác thực ban đầu không phụ thuộc vào chính bí mật mà nó cần lấy.

Các lựa chọn có thể gồm:

- Danh tính workload được cấp hoặc chứng minh bởi hạ tầng quản lý có thẩm quyền.
- Khóa thiết bị được bảo vệ trong phần cứng và được dùng để xác thực với kho bí mật.
- Cơ chế liên kết danh tính ngắn hạn từ một hệ thống tin cậy đã được cấu hình trước.
- Quy trình kích hoạt thủ công có kiểm soát cho hệ thống có yêu cầu cao.
- Một gốc tin cậy ngoại tuyến được bảo vệ riêng và chỉ dùng cho khởi tạo hoặc phục hồi.

Không nên giải quyết bootstrap bằng cách đặt một mật khẩu tĩnh trong cùng thư mục với khóa riêng, nhúng vào ảnh triển khai hoặc lưu trong cấu hình có cùng quyền truy cập. Khi đó, kẻ tấn công có thể lấy cả khóa lẫn bí mật mở khóa bằng một lần truy cập.

### Danh tính workload

Một dịch vụ cần có danh tính riêng, không dùng chung tài khoản của con người hoặc tài khoản quản trị tổng quát. Danh tính workload giúp kho bí mật giới hạn quyền cấp mật khẩu cho đúng dịch vụ và môi trường.

Chính sách có thể giới hạn:

- Chỉ dịch vụ A ở môi trường sản xuất được đọc bí mật của khóa A.
- Dịch vụ thử nghiệm không được truy cập bí mật sản xuất.
- Bí mật chỉ được cấp trong một khoảng thời gian hoặc cho một phiên xác thực.
- Các yêu cầu bất thường phải bị từ chối và ghi nhận.

Danh tính workload cần được bảo vệ và thu hồi khi dịch vụ ngừng hoạt động, bị thay thế hoặc có dấu hiệu xâm phạm.

## 8. Không đặt mật khẩu ở nơi dễ bị lộ

Các cách lưu trữ tiện lợi có thể tạo ra rủi ro lớn nếu không có cơ chế bảo vệ phù hợp.

| Vị trí hoặc cách truyền | Rủi ro thường gặp | Nguyên tắc xử lý |
|---|---|---|
| Mã nguồn hoặc kho mã | Bí mật bị sao chép, lưu lịch sử hoặc chia sẻ rộng | Không ghi bí mật vào mã nguồn; dùng hệ thống cấp bí mật |
| Tệp cấu hình thông thường | Quyền đọc có thể rộng, dễ sao chép hoặc sao lưu | Chỉ lưu tham chiếu; nếu bắt buộc lưu thì phải có lớp bảo vệ và quyền riêng |
| Cùng thư mục với khóa mã hóa | Kẻ tấn công lấy cả hai trong một lần truy cập | Tách miền bảo vệ và quyền truy cập |
| Tham số dòng lệnh | Có thể lộ trong lịch sử, danh sách tiến trình hoặc nhật ký | Tránh truyền bí mật qua đối số dòng lệnh |
| Biến môi trường | Có thể bị tiến trình con, công cụ chẩn đoán hoặc môi trường vận hành đọc | Chỉ dùng khi mô hình bảo vệ đã đánh giá; giới hạn phạm vi và thời gian tồn tại |
| Log hoặc thông báo lỗi | Bí mật bị sao chép vào hệ thống giám sát | Che dữ liệu nhạy cảm và kiểm thử log |
| Kênh hỗ trợ hoặc tin nhắn | Khó kiểm soát bản sao và người nhận | Không gửi passphrase qua kênh trao đổi thông thường |
| Bản sao lưu không mã hóa | Bí mật có thể bị lộ ngoài hệ thống chính | Mã hóa, phân quyền và kiểm tra quy trình khôi phục |

Nếu bắt buộc truyền bí mật qua bộ nhớ hoặc tệp tạm, cần kiểm soát quyền truy cập, thời gian tồn tại, khả năng sao chép, sao lưu và xóa. Việc xóa dữ liệu khỏi một vùng nhớ hoặc thiết bị lưu trữ không phải lúc nào cũng bảo đảm dữ liệu biến mất vật lý; thiết kế nên giảm số bản sao và thời gian bí mật tồn tại ngay từ đầu.

## 9. Vòng đời của mật khẩu bảo vệ khóa riêng

Mật khẩu cũng là một bí mật có vòng đời. Không nên tạo một lần rồi giữ nguyên vô thời hạn mà không có quy tắc.

### Tạo và cấp phát

- Tạo passphrase đủ mạnh bằng quy trình được phê duyệt.
- Liên kết với đúng khóa, dịch vụ và môi trường.
- Cấp cho đúng người hoặc workload có thẩm quyền.
- Không gửi cùng tệp khóa hoặc ghi vào hồ sơ kiểm kê.
- Ghi nhận định danh bí mật và chính sách sử dụng, không ghi giá trị bí mật.

### Sử dụng

- Chỉ cung cấp cho thành phần cần mở khóa.
- Hạn chế số lần truy cập và thời gian cấp nếu có thể.
- Tránh giữ passphrase trong bộ nhớ lâu hơn cần thiết.
- Không hiển thị hoặc ghi lại bí mật khi xử lý lỗi.
- Theo dõi các lần truy cập, từ chối và thay đổi quyền.

### Thay đổi và xoay vòng

Có thể cần thay mật khẩu khi:

- Người hoặc workload có quyền truy cập thay đổi.
- Có dấu hiệu mật khẩu bị lộ.
- Quy trình lưu trữ hoặc phân phối thay đổi.
- Mật khẩu đã được dùng trong môi trường không còn tin cậy.
- Chính sách yêu cầu thay đổi định kỳ hoặc theo sự kiện.

Thay passphrase không nhất thiết thay đổi cặp khóa. Nếu khóa riêng không bị xâm phạm và chỉ cần đổi lớp bảo vệ, có thể giải mã khóa bằng bí mật cũ rồi mã hóa lại bằng bí mật mới trong một quy trình kiểm soát. Nếu khóa riêng bị nghi lộ, chỉ đổi passphrase là không đủ; cần thay khóa và đánh giá chứng chỉ hoặc danh tính liên quan.

### Thu hồi và hủy

Khi dịch vụ ngừng hoạt động hoặc người có quyền rời nhiệm vụ, phải thu hồi quyền lấy mật khẩu. Khi khóa không còn được phép sử dụng, cần vô hiệu hóa hoặc hủy khóa theo chính sách, xử lý bản sao lưu và cập nhật chứng chỉ hoặc trạng thái tin cậy liên quan.

## 10. Khởi động lại, tính sẵn sàng và phục hồi

Một hệ thống có thể khởi chạy thành công lần đầu nhưng thất bại khi khởi động lại nếu bí mật chỉ được cung cấp thủ công hoặc kho bí mật không sẵn sàng. Đây là vấn đề vận hành cần được kiểm thử trước khi đưa vào sản xuất.

Các câu hỏi cần trả lời:

- Dịch vụ có thể tự khởi động sau khi mất điện không?
- Nếu kho bí mật tạm thời không truy cập được, dịch vụ chờ, thử lại hay dừng?
- Có giới hạn số lần thử lại để tránh gây tải hoặc khóa tài khoản không?
- Nếu bí mật bị thu hồi trong lúc dịch vụ đang chạy, phiên hiện tại xử lý thế nào?
- Nếu bản sao lưu được phục hồi trên thiết bị khác, cơ chế mở khóa có hoạt động an toàn không?
- Nếu thiết bị bảo vệ khóa gặp lỗi, có phương án dự phòng được phê duyệt không?
- Có thể khôi phục mà không tạo thêm bản sao khóa riêng ngoài kiểm soát không?

### Nguyên tắc fail safely

Nếu không lấy được mật khẩu hoặc không mở khóa được, dịch vụ không nên chuyển sang một khóa mặc định, khóa yếu hoặc bỏ qua xác thực. Cần xác định rõ chức năng nào không thể phục vụ và thông báo lỗi không tiết lộ bí mật.

Tùy mức độ quan trọng, dịch vụ có thể:

- Không khởi động chức năng cần khóa.
- Chuyển sang trạng thái bảo trì hoặc không nhận yêu cầu mới.
- Thử lại theo chính sách với giới hạn và backoff.
- Chuyển sang bản dự phòng có quyền truy cập bí mật riêng được phê duyệt.
- Yêu cầu người có thẩm quyền can thiệp nếu cơ chế tự động không còn tin cậy.

Không nên tự động hạ mức bảo vệ để duy trì tính sẵn sàng. Mục tiêu là cân bằng tính sẵn sàng với tính bí mật và toàn vẹn theo mức rủi ro được phê duyệt.

## 11. Sao lưu và khôi phục

Khóa riêng có thể cần được sao lưu để phục hồi dịch vụ hoặc xác minh dữ liệu cũ. Bản sao lưu cũng là một tài sản nhạy cảm.

Một quy trình sao lưu cần xác định:

- Có được phép sao lưu khóa hay không.
- Ai phê duyệt và ai thực hiện.
- Bản sao được mã hóa và lưu ở đâu.
- Mật khẩu hoặc khóa bảo vệ bản sao được quản lý độc lập ra sao.
- Ai có quyền khôi phục và trong điều kiện nào.
- Làm sao xác minh bản sao không bị sửa đổi.
- Khi nào bản sao phải bị hủy.
- Làm sao tránh việc phục hồi làm tái kích hoạt khóa đã bị thu hồi hoặc xâm phạm.

Không nên lưu mật khẩu giải mã bản sao ngay cạnh bản sao khóa. Cần có sự tách biệt về quyền và miền bảo vệ. Với khóa không xuất được khỏi phần cứng, cần sử dụng cơ chế sao lưu hoặc khôi phục được thiết kế và phê duyệt cho loại thiết bị đó; không tìm cách trích xuất khóa trái với chính sách.

Khôi phục phải được kiểm thử định kỳ trong môi trường kiểm soát. Một bản sao lưu chưa từng được thử phục hồi không phải bằng chứng rằng tổ chức có thể khôi phục khi xảy ra sự cố.

## 12. Khi nào nên bỏ mật khẩu tệp và dùng cơ chế bảo vệ khác?

Mật khẩu bảo vệ tệp khóa phù hợp trong một số tình huống, nhưng không phải lúc nào cũng là mô hình tốt nhất cho dịch vụ tự động.

| Bối cảnh | Hướng thiết kế cần cân nhắc |
|---|---|
| Người dùng chủ động ký hoặc xác thực | Passphrase nhập khi sử dụng, thiết bị bảo vệ khóa hoặc xác minh người dùng |
| Dịch vụ tự động, cần tự khởi động | Danh tính workload và kho bí mật; cơ chế cấp bí mật ngắn hạn |
| Khóa có giá trị rất cao | Phần cứng bảo vệ khóa hoặc dịch vụ ký chuyên dụng với quyền hạn hẹp |
| Nhiều dịch vụ cần dùng khóa | Dịch vụ mật mã tập trung, phân quyền theo từng workload và mục đích |
| Thiết bị cần hoạt động ngoại tuyến | Cơ chế bảo vệ gắn thiết bị, quy trình kích hoạt và phục hồi được kiểm soát |
| Hệ thống có yêu cầu phân tách nhiệm vụ | Kiểm soát nhiều bên, phê duyệt hoặc cơ chế quản lý khóa chuyên dụng |

Nếu dịch vụ có thể dùng khóa trong HSM, thiết bị bảo mật hoặc dịch vụ ký mà không cần xuất khóa riêng, đó có thể là lựa chọn tốt hơn so với việc giải mã tệp khóa trong bộ nhớ tiến trình. Tuy nhiên, thiết kế vẫn cần kiểm soát ai có thể yêu cầu thao tác và giới hạn hành động được phép.

Không nên chọn phương án chỉ vì nó tự động hóa dễ hơn. Hãy so sánh rủi ro khi bị đánh cắp tệp, bị chiếm quyền tiến trình, mất kết nối kho bí mật, mất thiết bị bảo vệ và cần phục hồi khẩn cấp.

## 13. Ma trận kiểm thử mật khẩu và quy trình khởi chạy

Kiểm thử cần bao phủ cả bảo vệ dữ liệu khóa lẫn quá trình cấp bí mật cho dịch vụ.

| Tình huống | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Mật khẩu đúng | Cung cấp đúng passphrase qua kênh được phép | Khóa được mở và dịch vụ hoạt động theo chính sách |
| Mật khẩu sai | Cung cấp passphrase không đúng | Giải mã thất bại; không trả dữ liệu khóa hoặc chuyển sang bí mật mặc định |
| Thiếu mật khẩu | Không có bí mật khi khởi chạy | Dịch vụ dừng hoặc vào trạng thái an toàn, có thông báo phù hợp |
| Tệp khóa bị sửa | Dữ liệu mã hóa hoặc metadata bị thay đổi | Kiểm tra toàn vẹn thất bại; không sử dụng khóa |
| Tệp khóa bị đánh cắp | Kẻ tấn công chỉ có bản mã hóa | Không thể sử dụng khóa nếu chưa đoán được passphrase hoặc lấy được cơ chế mở khóa |
| Mật khẩu lưu cạnh khóa | Cùng miền truy cập có thể đọc cả hai | Kiểm thử phải phát hiện vi phạm chính sách tách biệt bí mật |
| Kho bí mật không khả dụng | Dịch vụ không lấy được bí mật | Thử lại có giới hạn hoặc dừng an toàn; không hạ bảo vệ |
| Danh tính workload sai | Dịch vụ không được cấp quyền | Kho bí mật từ chối và ghi nhận sự kiện |
| Bí mật hết hạn hoặc bị thu hồi | Yêu cầu lấy bí mật dùng thông tin không còn hợp lệ | Từ chối; quy trình cấp lại phải được phê duyệt |
| Khởi động lại tự động | Dịch vụ khởi động sau sự cố | Có thể lấy bí mật theo cơ chế bootstrap đã thiết kế |
| Sao lưu và phục hồi | Phục hồi khóa trong môi trường được phê duyệt | Khôi phục đúng quyền, không làm lộ bí mật hoặc hồi sinh khóa bị thu hồi |
| Xoay vòng passphrase | Mã hóa lại khóa bằng bí mật mới | Khóa mới mở được; bí mật cũ bị vô hiệu hóa theo kế hoạch |
| Khóa bị nghi lộ | Có bằng chứng khóa riêng bị sử dụng trái phép | Thay khóa và xử lý chứng chỉ; không chỉ đổi passphrase |
| Log và chẩn đoán | Thực hiện cả thành công và thất bại | Không có passphrase, seed hoặc khóa riêng trong log |

Ngoài kiểm thử chức năng, cần thử các tình huống tải và lỗi: kho bí mật phản hồi chậm, kết nối bị ngắt giữa chừng, dịch vụ khởi động đồng thời, thông tin xác thực bị giới hạn, và trạng thái thiết bị thay đổi. Cần xác nhận các lần thử lại không làm lộ bí mật hoặc tạo vòng lặp khởi động gây quá tải.

## 14. Những sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Lưu passphrase cạnh tệp khóa | Kẻ tấn công có thể lấy cả hai | Tách miền bảo vệ và quyền truy cập |
| Nhúng mật khẩu vào mã nguồn hoặc ảnh triển khai | Bí mật bị sao chép qua lịch sử, bản dựng và môi trường | Dùng hệ thống cấp bí mật và danh tính workload |
| Dùng một mật khẩu cho nhiều khóa và dịch vụ | Một lần lộ ảnh hưởng nhiều tài sản | Phân tách bí mật theo khóa, dịch vụ và môi trường |
| Dùng mật khẩu ngắn hoặc phổ biến | Có thể bị thử đoán ngoại tuyến | Passphrase dài, ngẫu nhiên, KDF phù hợp |
| Dùng KDF chi phí quá thấp | Tăng tốc độ thử đoán mật khẩu | Chọn và rà soát tham số theo năng lực hiện tại |
| Dùng hàm băm nhanh thay KDF mật khẩu | Không làm chậm việc thử đoán đủ mức | Dùng KDF được thiết kế cho mật khẩu |
| Cấp bí mật qua đối số dòng lệnh | Có thể lộ trong lịch sử hoặc danh sách tiến trình | Dùng kênh truyền bí mật được bảo vệ |
| Cho rằng kho bí mật tự giải quyết bootstrap | Dịch vụ vẫn có thể cần một bí mật tĩnh để đăng nhập kho | Thiết kế gốc tin cậy hoặc danh tính workload |
| Mở khóa rồi giữ khóa trong bộ nhớ vô thời hạn | Tăng thời gian và phạm vi bị lạm dụng | Giảm thời gian tồn tại, giới hạn quyền và theo dõi |
| Chỉ đổi passphrase sau khi khóa bị lộ | Khóa riêng đã bị xâm phạm vẫn có thể bị dùng | Thay cặp khóa, xử lý chứng chỉ và điều tra |
| Không kiểm thử khởi động lại | Dịch vụ có thể không phục hồi sau sự cố | Kiểm thử bootstrap, kho bí mật và dự phòng |
| Không có quy trình phục hồi | Có thể mất khả năng sử dụng khóa hợp pháp | Kế hoạch sao lưu, khôi phục và kiểm thử định kỳ |

## 15. Khung quyết định khi thiết kế

Trước khi chọn cách bảo vệ và cấp mật khẩu, hãy trả lời:

1. Khóa riêng đại diện cho chủ thể nào và được dùng cho mục đích gì?
2. Hậu quả nếu tệp khóa bị đánh cắp là gì?
3. Khóa có cần được xuất ra khỏi phần cứng hoặc kho khóa không?
4. Ai hoặc workload nào được phép mở khóa?
5. Dịch vụ cần tự khởi động hay có thể yêu cầu người vận hành nhập bí mật?
6. Cơ chế bootstrap nào cho phép dịch vụ xác thực để lấy bí mật?
7. Bí mật được cấp qua kênh nào, tồn tại trong bộ nhớ bao lâu và có thể bị log không?
8. Kho bí mật hoặc thiết bị bảo vệ khóa không sẵn sàng thì dịch vụ xử lý ra sao?
9. Làm thế nào để xoay vòng passphrase, thu hồi quyền và thay khóa khi nghi lộ?
10. Sao lưu và khôi phục được thực hiện bởi ai, trong điều kiện nào?
11. Có thể kiểm toán việc lấy bí mật và sử dụng khóa mà không ghi lại giá trị bí mật không?
12. Các kiểm thử khởi động lạnh, khởi động lại, phục hồi và lỗi đã đạt chưa?

## Kết luận

Mật khẩu bảo vệ khóa riêng tạo một lớp bảo vệ cho dữ liệu khóa khi lưu trữ, nhưng dịch vụ tự động phải có cách lấy bí mật an toàn mỗi khi cần mở khóa. Cất mật khẩu cạnh khóa làm mất tác dụng bảo vệ; bắt người vận hành nhập mỗi lần có thể làm giảm khả năng tự phục hồi; dùng kho bí mật lại đòi hỏi một cơ chế bootstrap đáng tin cậy.

Thiết kế phù hợp cần tách khóa riêng, mật khẩu, khóa mã hóa và danh tính workload; sử dụng KDF và cơ chế mã hóa đã được đánh giá; cấp bí mật qua kênh được kiểm soát; giới hạn quyền và thời gian sử dụng; đồng thời có quy trình xoay vòng, thu hồi, sao lưu và khôi phục. Với khóa có giá trị cao hoặc dịch vụ cần tự động hóa, việc giữ khóa trong phần cứng bảo vệ hoặc dịch vụ mật mã chuyên dụng có thể giảm nhu cầu đưa khóa riêng vào tiến trình. Dù chọn phương án nào, dịch vụ phải dừng an toàn khi không thể lấy hoặc xác minh bí mật, thay vì bỏ qua lớp bảo vệ.
