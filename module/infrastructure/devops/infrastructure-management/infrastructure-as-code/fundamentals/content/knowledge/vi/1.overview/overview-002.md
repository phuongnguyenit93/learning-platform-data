# Vấn đề của việc cấu hình hạ tầng thủ công

Một hệ thống phần mềm cần nhiều thành phần hạ tầng phối hợp với nhau: máy chủ, mạng, lưu trữ, hệ điều hành, runtime, tài khoản và quyền truy cập, bộ cân bằng tải, DNS, chứng chỉ và công cụ giám sát. Để ứng dụng hoạt động, mỗi thành phần phải được cấu hình đúng và tương thích với các thành phần còn lại.

Khi cấu hình thủ công, kỹ sư thường thao tác trực tiếp qua giao diện quản trị của nhà cung cấp, kết nối SSH vào máy chủ hoặc chạy các lệnh riêng lẻ. Cách làm này dễ bắt đầu và phù hợp với một số thử nghiệm nhỏ. Tuy nhiên, khi số lượng tài nguyên, môi trường và người vận hành tăng lên, quy trình dựa vào thao tác của từng cá nhân bộc lộ nhiều rủi ro: cấu hình thiếu nhất quán, thay đổi khó truy vết, khó tái tạo và khó biết hệ thống hiện tại có còn đúng với thiết kế ban đầu hay không.

Infrastructure as Code (IaC) ra đời để giải quyết những vấn đề đó bằng cách mô tả cấu hình hạ tầng trong các tệp có thể quản lý bằng phiên bản và thực thi lặp lại. Muốn hiểu giá trị của IaC, trước hết cần nhận diện giới hạn của cách cấu hình thủ công.

## Cấu hình thủ công diễn ra như thế nào?

Giả sử một nhóm cần triển khai ứng dụng web. Người vận hành có thể tạo máy ảo trên bảng điều khiển của nhà cung cấp, đăng nhập vào từng máy để cài web server và runtime, sửa tệp cấu hình, mở cổng mạng, tạo bản ghi DNS, gắn chứng chỉ TLS rồi kiểm tra bằng trình duyệt. Các bước này có thể được ghi trong tài liệu hướng dẫn, nhưng người thực hiện vẫn phải tự chọn đúng tài nguyên, nhập lệnh, kiểm tra kết quả và nhớ thực hiện đầy đủ từng bước.

```text
Yêu cầu triển khai
       |
       v
Tạo tài nguyên trên giao diện quản trị
       |
       v
Đăng nhập và cấu hình từng máy chủ
       |
       v
Cấu hình mạng, DNS, quyền và dịch vụ liên quan
       |
       v
Kiểm tra thủ công và ghi lại kết quả
```

Mỗi bước có thể thành công riêng lẻ nhưng toàn bộ hệ thống vẫn có thể không hoạt động nếu một bước bị bỏ sót, thực hiện sai thứ tự hoặc áp dụng khác nhau giữa các máy. Quy trình cũng phụ thuộc vào chất lượng tài liệu và kinh nghiệm của người thực hiện.

## Những vấn đề thường gặp

### 1. Môi trường không nhất quán

Một ứng dụng thường chạy ở nhiều môi trường như phát triển, kiểm thử và sản xuất. Nếu mỗi môi trường được cấu hình bằng các thao tác riêng, chúng có thể khác nhau về phiên bản hệ điều hành, runtime, gói phần mềm, biến cấu hình, quy tắc tường lửa hoặc quyền truy cập.

Ví dụ, môi trường kiểm thử sử dụng phiên bản runtime mới hơn môi trường sản xuất. Ứng dụng chạy bình thường trong kiểm thử nhưng phát sinh lỗi khi triển khai thật. Nhóm khó xác định lỗi đến từ mã nguồn hay từ khác biệt hạ tầng.

| Khác biệt giữa các môi trường | Hệ quả có thể xảy ra |
| --- | --- |
| Phiên bản runtime hoặc thư viện khác nhau | Hành vi ứng dụng khác nhau, lỗi chỉ xuất hiện ở một môi trường |
| Thiếu biến cấu hình hoặc cấu hình sai | Kết nối dịch vụ thất bại hoặc ứng dụng khởi động không đúng |
| Quy tắc mạng và quyền truy cập khác nhau | Một môi trường truy cập được dịch vụ mà môi trường khác không truy cập được |
| Tài nguyên có kích thước hoặc giới hạn khác nhau | Kết quả kiểm thử hiệu năng không phản ánh môi trường sản xuất |

Khi cấu hình không được tạo từ cùng một mô tả chuẩn, mỗi môi trường dần trở thành một phiên bản riêng. Việc tái hiện lỗi và chuyển ứng dụng giữa các môi trường vì thế trở nên khó khăn.

### 2. Sai sót do thao tác của con người

Thao tác thủ công yêu cầu người vận hành nhớ nhiều chi tiết: chọn đúng tài khoản, đúng vùng, đúng máy chủ, đúng tên tài nguyên, đúng phiên bản và đúng thứ tự. Một lỗi nhỏ như chọn nhầm máy, nhập sai địa chỉ mạng, bỏ quên một quyền hoặc áp dụng nhầm giá trị có thể làm gián đoạn dịch vụ hoặc mở rộng quyền truy cập ngoài dự kiến.

Rủi ro tăng khi quy trình có nhiều bước lặp lại. Người thực hiện có thể bỏ sót bước, sao chép một giá trị từ môi trường khác hoặc cho rằng lệnh đã chạy thành công mà chưa xác minh trạng thái thực tế. Nếu một phần quy trình hoàn tất còn phần khác thất bại, hạ tầng có thể rơi vào trạng thái triển khai dở dang.

### 3. Configuration drift — cấu hình bị lệch theo thời gian

Configuration drift là tình trạng cấu hình thực tế của hạ tầng khác với cấu hình hoặc trạng thái chuẩn mà nhóm mong muốn. Drift thường xuất hiện khi có người thay đổi trực tiếp trên máy chủ hoặc giao diện quản trị, chẳng hạn cập nhật gói phần mềm để xử lý sự cố, mở thêm cổng mạng để kiểm tra, thay đổi giới hạn tài nguyên hoặc sửa tệp cấu hình tại chỗ.

Những thay đổi này có thể cần thiết trong thời điểm xảy ra sự cố. Vấn đề phát sinh khi chúng không được ghi nhận và đưa trở lại quy trình quản lý chung. Tài liệu hướng dẫn khi đó mô tả một trạng thái, trong khi máy chủ đang chạy một trạng thái khác. Một máy trong cùng nhóm cũng có thể nhận bản sửa nóng còn các máy khác thì không.

Drift làm cho kết quả vận hành khó dự đoán. Lần triển khai tiếp theo có thể ghi đè thay đổi thủ công, hoặc một máy được khôi phục có thể thiếu các điều chỉnh đã tồn tại trên máy cũ. Nếu không kiểm tra định kỳ, nhóm có thể chỉ phát hiện sự khác biệt khi triển khai, mở rộng hệ thống hoặc khôi phục sau sự cố.

### 4. Khó quản lý phụ thuộc và thứ tự cấu hình

Hạ tầng gồm nhiều thành phần có quan hệ phụ thuộc. Một ứng dụng có thể cần mạng và phân giải DNS trước khi kết nối được cơ sở dữ liệu; bộ cân bằng tải cần có máy chủ đích khỏe mạnh; dịch vụ HTTPS cần chứng chỉ hợp lệ và cấu hình cổng phù hợp; tài khoản triển khai cần đúng quyền trên các tài nguyên liên quan.

Trong quy trình thủ công, thứ tự phụ thuộc thường nằm trong kinh nghiệm của người thực hiện hoặc rải rác trong nhiều tài liệu. Nếu tạo một thành phần trước khi điều kiện cần thiết sẵn sàng, thao tác có thể thất bại hoặc tạo ra cấu hình tạm thời. Khi hệ thống lớn lên, việc nhớ và phối hợp tất cả quan hệ này ngày càng khó.

### 5. Khó mở rộng và tái tạo môi trường

Khi cần thêm máy chủ hoặc tạo một môi trường mới, nhóm phải lặp lại nhiều thao tác. Thời gian thực hiện tăng theo số lượng tài nguyên và bước cấu hình; sự khác biệt giữa các lần thực hiện cũng tăng theo. Một quy trình có thể khả thi với một máy chủ nhưng trở nên tốn thời gian và dễ sai khi phải áp dụng cho hàng chục máy ở nhiều vùng.

Khó khăn còn rõ hơn khi cần khôi phục sau sự cố. Nếu máy chủ bị mất mà cấu hình chỉ tồn tại trên máy đó hoặc trong trí nhớ của người vận hành, nhóm phải điều tra lại và dựng lại từng thành phần. Những chi tiết nhỏ như gói phụ thuộc, quyền hệ thống, tham số dịch vụ và quy tắc mạng có thể bị bỏ quên, khiến môi trường mới không giống môi trường trước sự cố.

### 6. Khó rà soát, truy vết và kiểm toán thay đổi

Khi thay đổi được thực hiện trực tiếp trên giao diện quản trị hoặc qua phiên SSH, nhóm có thể thiếu một lịch sử thống nhất trả lời được các câu hỏi: ai đã thay đổi, thay đổi lúc nào, lý do là gì, tài nguyên nào bị ảnh hưởng và trạng thái trước đó ra sao. Nhật ký của từng công cụ có thể giúp điều tra, nhưng chúng thường nằm ở nhiều nơi và không phải lúc nào cũng thể hiện đầy đủ ý định của thay đổi.

Thiếu lịch sử rõ ràng làm cho việc rà soát trước thay đổi và điều tra sau sự cố khó hơn. Người đánh giá cũng khó so sánh trạng thái trước và sau để nhận diện tác động. Với các hệ thống cần tuân thủ quy định, việc chứng minh rằng cấu hình đã được xem xét, phê duyệt và áp dụng theo quy trình trở nên tốn công.

### 7. Rủi ro bảo mật và quản lý bí mật

Thao tác thủ công có thể khiến thông tin nhạy cảm xuất hiện trong lệnh, lịch sử terminal, tệp ghi chú cá nhân hoặc tài liệu chia sẻ không đúng quyền. Người vận hành cũng có thể cấp quyền rộng để hoàn thành công việc nhanh hơn, rồi quên thu hồi quyền tạm thời. Khi nhiều người cùng quản lý hạ tầng, việc xác định ai đang giữ thông tin truy cập nào và quyền đó còn cần thiết hay không càng phức tạp.

Đây không phải hệ quả tất yếu của mọi thao tác thủ công, nhưng là rủi ro cần kiểm soát. Quy trình quản lý hạ tầng cần có nơi lưu bí mật phù hợp, giới hạn quyền theo nhiệm vụ, ghi nhận việc sử dụng quyền và tránh đưa giá trị bí mật trực tiếp vào mã nguồn hoặc lịch sử lệnh.

## Ví dụ: một thay đổi nhỏ tạo ra khác biệt lớn

Giả sử nhóm vận hành có hai máy chủ web cùng phục vụ một ứng dụng. Khi xử lý lỗi, kỹ sư đăng nhập vào máy thứ nhất, cập nhật một gói hệ thống và thay đổi cấu hình dịch vụ. Sau đó, nhóm quên áp dụng cùng thay đổi cho máy thứ hai và cũng không cập nhật tài liệu vận hành.

Ban đầu, người dùng có thể không nhận thấy vấn đề vì yêu cầu được chuyển đến máy thứ nhất. Khi máy thứ nhất được bảo trì và lưu lượng chuyển sang máy thứ hai, lỗi xuất hiện trở lại. Nhóm mất thời gian so sánh hai máy để tìm ra khác biệt. Nếu máy thứ nhất gặp sự cố nghiêm trọng và phải tạo lại, cấu hình đã sửa cũng có thể không được tái tạo.

Ví dụ này cho thấy ba vấn đề liên quan với nhau: thay đổi thủ công không được ghi nhận tạo ra drift; drift khiến các máy không nhất quán; thiếu mô tả có thể tái sử dụng làm cho việc khôi phục trở nên khó khăn.

## Khi nào thao tác thủ công vẫn phù hợp?

Thao tác trực tiếp vẫn có ích trong thử nghiệm ngắn hạn, khám phá một dịch vụ mới, kiểm tra nguyên nhân sự cố hoặc xử lý tình huống khẩn cấp khi quy trình tự động chưa đáp ứng kịp. Với một thay đổi nhỏ, tạm thời và có phạm vi rõ, thao tác thủ công có thể là cách nhanh để thu thập thông tin hoặc khôi phục dịch vụ.

Sau khi xử lý, nhóm cần ghi lại thay đổi, xác định tài nguyên bị ảnh hưởng, đánh giá quyền và tác động, rồi cập nhật mô tả cấu hình chuẩn hoặc hoàn nguyên thay đổi tạm thời. Nếu một thao tác được lặp lại thường xuyên hoặc ảnh hưởng đến nhiều môi trường, đó là dấu hiệu nên đưa nó vào quy trình có thể kiểm soát và tái sử dụng.

## Từ các vấn đề thủ công đến yêu cầu của Infrastructure as Code

Những hạn chế trên dẫn đến một số yêu cầu đối với cách quản lý hạ tầng:

| Vấn đề cần giải quyết | Yêu cầu đối với quy trình quản lý hạ tầng |
| --- | --- |
| Môi trường không nhất quán | Có mô tả cấu hình chuẩn và cách áp dụng lặp lại giữa các môi trường |
| Sai sót và thao tác bị bỏ sót | Tự động hóa các bước lặp lại, kiểm tra đầu vào và xác minh kết quả |
| Configuration drift | Theo dõi trạng thái thực tế và phát hiện khác biệt so với trạng thái mong muốn |
| Phụ thuộc phức tạp | Mô tả rõ tài nguyên và quan hệ phụ thuộc giữa chúng |
| Khó mở rộng, khôi phục | Có thể tái tạo hạ tầng từ mô tả được quản lý tập trung |
| Khó rà soát và kiểm toán | Lưu lịch sử thay đổi, cho phép xem xét kế hoạch và ghi nhận người phê duyệt |
| Rủi ro về bí mật và quyền | Quản lý bí mật an toàn, giới hạn quyền và kiểm soát cách thông tin được sử dụng |

Infrastructure as Code đáp ứng các yêu cầu này bằng cách đưa mô tả hạ tầng vào tệp cấu hình có thể lưu trong hệ thống quản lý phiên bản, xem xét thay đổi trước khi áp dụng và tích hợp kiểm tra vào quy trình CI/CD. Để IaC hoạt động đáng tin cậy, nhóm vẫn cần quản lý state, xử lý phụ thuộc, kiểm thử thay đổi, bảo vệ bí mật và phát hiện sai lệch giữa mô tả với hạ tầng thực tế.

Điểm cốt lõi là chuyển kiến thức cấu hình từ những thao tác rời rạc của từng cá nhân thành quy trình có thể đọc, rà soát, tái sử dụng và kiểm soát. Khi đó, nhóm có cơ sở tốt hơn để tạo môi trường nhất quán, hiểu tác động của thay đổi và khôi phục hệ thống một cách có dự đoán.
