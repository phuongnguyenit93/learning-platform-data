# Thiết lập môi trường và kiểm tra điều kiện trước khi chạy

## 1. Vị trí của bước chuẩn bị trong vòng đời chương trình

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu theo nghĩa rộng: các cơ chế và dịch vụ cho phép một **chương trình hoặc phần mềm** được khởi động, thực thi, sử dụng tài nguyên và kết thúc. Các nguyên tắc trong bài này **độc lập với ngôn ngữ lập trình**, áp dụng cho chương trình native, mã thực thi qua máy ảo, chương trình thông dịch, phần mềm máy chủ, ứng dụng máy cá nhân và firmware nhúng.

Trước khi xử lý công việc chính, một chương trình thường cần chuẩn bị và kiểm tra nhiều điều kiện: tạo tác có phù hợp với môi trường không, cấu hình có hợp lệ không, tài nguyên nào khả dụng, các thư viện và dịch vụ phụ thuộc có đáp ứng yêu cầu không. Bước này được gọi chung là **thiết lập môi trường và kiểm tra tiền điều kiện thực thi** (*startup preparation / preflight checks*).

Ví dụ, một chương trình xuất báo cáo nhận đường dẫn dữ liệu và địa chỉ máy nhận kết quả. Các phép tính của nó có thể hoàn toàn đúng, nhưng công việc vẫn thất bại nếu tệp đầu vào không đọc được, thư mục đích hết dung lượng hoặc địa chỉ máy nhận không hợp lệ. Chuẩn bị đúng giúp phát hiện những lỗi có thể biết sớm, đưa chương trình vào trạng thái rõ ràng và tránh bắt đầu công việc khi các điều kiện bắt buộc chưa được đáp ứng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **điều kiện để nạp/chạy chương trình** với **điều kiện để chương trình sẵn sàng phục vụ công việc**.
2. Xác định trách nhiệm của hệ điều hành, bộ nạp, runtime, ứng dụng và hệ thống vận hành trong khâu khởi động.
3. Thiết kế trình tự chuẩn bị cấu hình, tài nguyên và phụ thuộc có xử lý lỗi.
4. Chọn cách kiểm tra phù hợp cho những điều kiện ổn định và điều kiện có thể thay đổi trong lúc chạy.
5. Giải thích các trạng thái khởi động, sẵn sàng, suy giảm và thất bại, cùng thông tin cần ghi nhận khi khởi động lỗi.

## 2. “Trước khi chạy” có ít nhất hai ranh giới

Cụm từ **trước khi chạy** có thể chỉ hai mốc khác nhau:

- **Trước khi mã ứng dụng bắt đầu thực hiện:** môi trường có thể cần nhận diện định dạng tạo tác, tạo tiến trình hoặc ngữ cảnh thực thi, bố trí bộ nhớ, nạp thư viện bắt buộc và chuyển quyền điều khiển tới mã khởi tạo. Một lỗi ở giai đoạn này có thể khiến ứng dụng không có cơ hội tự in thông báo lỗi.
- **Sau khi mã khởi tạo bắt đầu, nhưng trước khi thực hiện công việc chính:** ứng dụng có thể đọc cấu hình, kiểm tra đầu vào, thiết lập kết nối, tạo hàng đợi, mở thiết bị hoặc xác định rằng đã sẵn sàng nhận yêu cầu. Chương trình đã **đang chạy**, nhưng **chưa sẵn sàng về mặt nghiệp vụ**.

Một trình tự khái niệm:

~~~text
Tạo tác được chọn để thực thi
             |
             v
Môi trường nhận diện và nạp tạo tác
             |
             v
Chuẩn bị ngữ cảnh tiến trình / bộ máy thực thi
             |
             v
Khởi tạo runtime theo kiến trúc hệ thống
             |
             v
Ứng dụng nạp và xác thực cấu hình
             |
             v
Khởi tạo tài nguyên, kiểm tra phụ thuộc
             |
             v
Ứng dụng sẵn sàng nhận công việc
             |
             v
Xử lý công việc và duy trì trạng thái
             |
             v
Dừng tiếp nhận, giải phóng, kết thúc
~~~

Sơ đồ chỉ biểu thị **các trách nhiệm**, không bắt buộc một thứ tự giống nhau trên mọi nền tảng. Ví dụ: một số thư viện động được nạp lúc khởi động, một số được nạp khi sử dụng; bộ máy thực thi có thể khởi tạo trước khi nạp module ứng dụng; firmware có thể chạy mã khởi động trực tiếp trên phần cứng mà không tạo tiến trình theo nghĩa hệ điều hành truyền thống.

Điều cốt lõi là không đánh đồng **nạp thành công**, **tiến trình còn tồn tại** và **ứng dụng sẵn sàng thực hiện nhiệm vụ**.

## 3. Ai chịu trách nhiệm thiết lập những điều kiện nào?

| Lớp hoặc thành phần | Trách nhiệm thường gặp | Giới hạn trách nhiệm |
| --- | --- | --- |
| **Công cụ xây dựng/đóng gói** | Tạo tạo tác, khai báo phụ thuộc, xác định nền tảng đích, đóng gói tài nguyên | Không thể bảo đảm mọi tài nguyên hoặc dịch vụ thực tế đều tồn tại ở máy triển khai. |
| **Hệ điều hành, firmware hoặc nền tảng chủ** | Chuẩn bị không gian thực thi, tài nguyên nền tảng, quyền, thiết bị hoặc giao diện I/O | Không tự hiểu toàn bộ yêu cầu nghiệp vụ của ứng dụng. |
| **Bộ nạp (loader) / bộ máy thực thi** | Hiểu định dạng mã, kiểm tra khả năng nạp, ánh xạ mã/dữ liệu, tìm điểm bắt đầu, giải quyết một số phụ thuộc | Không nhất thiết kiểm tra được kết nối cơ sở dữ liệu hay tệp đầu vào nghiệp vụ. |
| **Runtime/thư viện hỗ trợ** | Chuẩn bị cấu trúc quản lý bộ nhớ, tác vụ, ngoại lệ, mô-đun hoặc tài nguyên theo thiết kế | Không thể phục hồi mọi loại lỗi, đặc biệt khi tiến trình đã chết hoặc tài nguyên bên ngoài bị mất. |
| **Mã khởi tạo của ứng dụng** | Nạp cấu hình, xác thực đầu vào, thiết lập phụ thuộc cần thiết và quyết định trạng thái sẵn sàng | Chỉ có thể kiểm tra những gì đã có API và quyền truy cập; một kiểm tra thành công có thể mất hiệu lực về sau. |
| **Trình quản lý dịch vụ/hệ điều phối** | Cấp cấu hình và tài nguyên, áp giới hạn, giám sát, khởi động lại hoặc thay thế bản chạy | Không thay thế logic xác định chương trình đã xử lý đúng dữ liệu. |

Trong thực tế, một thành phần có thể đảm nhận nhiều vai trò. Một môi trường máy ảo có thể vừa nạp mã vừa cung cấp runtime. Một chương trình nhúng có thể tự thiết lập phần cứng trước khi chạy logic ứng dụng. Vì vậy, khi nói “runtime đã kiểm tra điều kiện”, cần nêu rõ **điều kiện nào** và **thành phần nào đã kiểm tra**.

## 4. Các nhóm tiền điều kiện thường gặp

Tiền điều kiện nên được mô tả thành các **yêu cầu quan sát được**. Tránh ghi chung chung “môi trường hoạt động tốt”, vì không thể từ đó suy ra cần kiểm tra hoặc xử lý lỗi ra sao.

| Nhóm | Ví dụ yêu cầu | Lỗi có thể xuất hiện |
| --- | --- | --- |
| **Định dạng và khả năng thực thi** | Tạo tác, bộ lệnh, phiên bản runtime, ABI hoặc máy ảo tương thích | Không đọc được định dạng, thiếu bộ nạp, sai kiến trúc. |
| **Thư viện và module** | Các thành phần bắt buộc được cung cấp và đúng hợp đồng | Thiếu thư viện, tên ký hiệu không giải quyết được, phiên bản không tương thích. |
| **Cấu hình** | Trường bắt buộc có mặt; kiểu, khoảng giá trị và quan hệ giữa các trường hợp lệ | Thiếu địa chỉ, cổng ngoài khoảng, thời gian chờ không hợp lệ. |
| **Quyền và danh tính** | Tiến trình được phép đọc/ghi tài nguyên, mở cổng hoặc dùng thiết bị | Bị từ chối truy cập, danh tính không được cấp quyền, chứng chỉ không được chấp nhận. |
| **Hệ thống tệp và dữ liệu** | Đầu vào có thể đọc; nơi lưu dữ liệu phù hợp; định dạng đúng | Tệp thiếu, sai quyền, không đủ dung lượng, dữ liệu bị hỏng. |
| **Tài nguyên tính toán** | Bộ nhớ, CPU, số tệp mở, dung lượng đĩa hoặc ngân sách thời gian đáp ứng đáp ứng nhu cầu | Không cấp phát được, vượt quota, cạn tài nguyên. |
| **Mạng và dịch vụ** | Tên đích, tuyến kết nối, cổng, TLS và dịch vụ cần thiết sẵn sàng ở mức yêu cầu | Không phân giải được tên, từ chối kết nối, hết thời gian chờ, lỗi xác thực. |
| **Thiết bị và ngoại vi** | Driver/giao diện hỗ trợ, thiết bị có mặt, quyền sử dụng và thông số phù hợp | Thiết bị bị chiếm dụng, rút ra, không tương thích. |
| **Thời gian và dữ liệu tin cậy** | Có cơ chế đo thời hạn; đồng hồ lịch và nguồn tin cậy đáp ứng yêu cầu nếu nghiệp vụ cần | Sai giờ ảnh hưởng chứng chỉ, dấu thời gian; thời hạn đo bằng đồng hồ không phù hợp. |

Không phải chương trình nào cũng cần tất cả nhóm trên. Một công cụ chạy cục bộ có thể không cần mạng; một dịch vụ máy chủ không có giao diện đồ họa có thể không cần thiết bị hiển thị. **Danh sách điều kiện phải xuất phát từ chức năng thực tế và hợp đồng triển khai**.

## 5. Điều kiện của tạo tác và môi trường thực thi

Một trong những kiểm tra sớm nhất là **mã cần chạy có thể được môi trường hiểu và chuẩn bị hay không**.

### 5.1. Những điều có thể được kiểm tra trước khi mã ứng dụng chạy

Tùy định dạng và nền tảng, bộ nạp hoặc bộ máy thực thi có thể kiểm tra:

- Tệp hoặc module có định dạng hợp lệ và được hỗ trợ.
- Kiến trúc đích, phiên bản bộ lệnh hoặc phiên bản máy ảo có tương thích.
- Các vùng mã và dữ liệu có thể được bố trí với quy tắc truy cập phù hợp.
- Điểm vào hoặc trình tự khởi tạo cần thiết có thể xác định được.
- Những thư viện, module hay ký hiệu cần giải quyết **ngay lúc nạp** có sẵn và tương thích.
- Chính sách nạp hoặc xác minh tạo tác, nếu hệ thống có yêu cầu, có chấp nhận tạo tác này.

Ở đây, **khả năng tương thích bộ lệnh** và **khả năng tương thích giao diện nhị phân (ABI)** là hai vấn đề có thể khác nhau. Hai máy có cùng tập lệnh CPU vẫn có thể dùng định dạng nạp, quy ước gọi hàm hoặc API nền tảng khác. Với mã trung gian, khả năng chạy phụ thuộc vào bộ máy thực thi và các API/phiên bản mà module yêu cầu.

### 5.2. Những điều công cụ nạp thường không thể suy ra

Bộ nạp không nhất thiết biết:

- Tệp chứa dữ liệu nghiệp vụ hôm nay có hợp lệ hay không.
- Dịch vụ thanh toán, cơ sở dữ liệu hoặc hệ thống lưu trữ đang đáp ứng hợp đồng nào.
- Thao tác gửi báo cáo cần đáp ứng giới hạn độ trễ bao nhiêu.
- Thiếu một tính năng tùy chọn có được phép tiếp tục chạy hay không.

Những quyết định đó thuộc về **cấu hình, logic khởi tạo và hợp đồng nghiệp vụ**. Một tạo tác nạp được chỉ chứng minh một tập điều kiện kỹ thuật đã được đáp ứng; nó không chứng minh công việc chính chắc chắn thành công.

## 6. Thiết lập cấu hình trước khi nhận công việc

**Cấu hình** là tập giá trị điều chỉnh cách chương trình hoạt động trong môi trường cụ thể, ví dụ đường dẫn, địa chỉ dịch vụ, giới hạn tác vụ, thời gian chờ, lựa chọn tính năng hoặc thông tin nhận dạng.

Cấu hình có thể đến từ tham số khởi động, biến môi trường, tệp cấu hình, dịch vụ cấu hình, thông tin mặc định hoặc một cơ chế nền tảng khác. Không có quy định rằng mọi chương trình phải dùng cùng nguồn cấu hình.

### 6.1. Những nguyên tắc cần có

1. **Quy định nguồn và thứ tự ưu tiên:** nếu có nhiều nguồn, xác định rõ giá trị nào được chọn; tránh kết quả phụ thuộc thứ tự tình cờ.
2. **Phân biệt bắt buộc và tùy chọn:** thiếu trường bắt buộc là lỗi; trường tùy chọn có thể dùng mặc định được công bố rõ.
3. **Kiểm tra kiểu và miền giá trị:** ví dụ cổng nằm trong khoảng hợp lệ, thời gian chờ dương, mức song song không vượt giới hạn được cho phép.
4. **Kiểm tra quan hệ giữa các trường:** ví dụ bật chế độ bảo mật cần đủ thông tin liên quan; hai chế độ loại trừ nhau không được cùng kích hoạt.
5. **Giải quyết đường dẫn theo ngữ cảnh xác định:** đừng mặc định thư mục làm việc luôn là thư mục chứa chương trình.
6. **Không tiết lộ bí mật:** không in mật khẩu, khóa riêng hoặc token đầy đủ vào log khi báo lỗi cấu hình.
7. **Biết cấu hình nào có thể thay đổi lúc chạy:** nếu hỗ trợ nạp lại, cần chính sách xác thực và áp dụng thay đổi an toàn; nếu không, thay đổi cấu hình có thể yêu cầu khởi động lại.

Ví dụ một bảng hợp đồng cấu hình cho dịch vụ xử lý báo cáo:

| Tham số | Bắt buộc? | Điều kiện hợp lệ | Ý nghĩa |
| --- | --- | --- | --- |
| Đường dẫn nguồn dữ liệu | Có | Được chỉ định; cú pháp phù hợp, có thể đọc khi cần | Xác định dữ liệu đầu vào. |
| Địa chỉ dịch vụ đầu ra | Có khi bật gửi từ xa | Định dạng đúng với giao thức được hỗ trợ | Xác định nơi nhận báo cáo. |
| Giới hạn tác vụ đồng thời | Có giá trị mặc định | Số nguyên dương trong giới hạn thiết kế | Kiểm soát tài nguyên thực thi. |
| Thời hạn xử lý | Có giá trị mặc định | Khoảng thời gian dương, có đơn vị rõ ràng | Ngăn tác vụ kéo dài vô hạn. |
| Thông tin xác thực | Tùy chức năng | Được cấp theo cơ chế danh tính và quyền tương ứng | Cho phép gọi dịch vụ bảo vệ. |

**Hợp lệ về cú pháp khác với sử dụng được trong thực tế.** Đường dẫn trông hợp lệ không bảo đảm tệp còn tồn tại khi mở. Một địa chỉ dịch vụ có định dạng đúng không bảo đảm kết nối được ở thời điểm xử lý.

### 6.2. Phân biệt cấu hình và trạng thái runtime

Ví dụ “giới hạn 20 tác vụ đồng thời” là một tham số cấu hình; “hiện có 12 tác vụ đang chạy” là **trạng thái runtime**. Tương tự, địa chỉ cơ sở dữ liệu là cấu hình, còn kết nối thực tế và trạng thái phiên giao dịch là tài nguyên lúc chạy.

Tách hai loại thông tin này giúp chương trình dễ tái khởi động, giám sát và thay đổi môi trường triển khai. Không nên coi dữ liệu thay đổi trong quá trình chạy là cấu hình bất biến.

## 7. Kiểm tra điều kiện: cái gì kiểm tra sớm, cái gì kiểm tra lúc sử dụng?

Một vấn đề quan trọng là **thời điểm kiểm tra**. Không thể đặt mọi kiểm tra tại khởi động rồi kết luận các điều kiện đã được bảo đảm trong suốt thời gian chạy.

| Loại điều kiện | Thời điểm thường thích hợp | Ví dụ |
| --- | --- | --- |
| **Tương thích tương đối ổn định** | Khi tạo/nạp hoặc trước khi triển khai | Phiên bản runtime hỗ trợ, định dạng tạo tác, ABI, module bắt buộc. |
| **Cấu hình có thể đánh giá thuần túy** | Rất sớm trong khởi động | Thiếu tham số, cổng ngoài miền, biểu thức cấu hình mâu thuẫn. |
| **Tài nguyên cần thiết để sẵn sàng** | Trong quá trình khởi tạo và trước khi nhận công việc | Mở thiết bị bắt buộc, tạo vùng lưu trữ, thiết lập kết nối tối thiểu. |
| **Tài nguyên có thể biến đổi** | Tại mỗi thao tác sử dụng; có thể thăm dò thêm lúc khởi động | Quyền đọc tệp, dung lượng đĩa, mạng, thiết bị, kết nối bên ngoài. |
| **Phụ thuộc tùy chọn** | Khi tính năng cần dùng; có thể khởi tạo theo nhu cầu | Bộ xuất báo cáo tùy chọn, hệ thống phân tích phụ trợ. |
| **Tài nguyên đắt hoặc chịu tác dụng phụ** | Chỉ khi cần và theo chính sách rõ ràng | Tạo bảng dữ liệu, di chuyển cấu trúc lưu trữ, gọi dịch vụ có tính phí. |

### 7.1. Bẫy “kiểm tra xong là an toàn”

Giả sử quá trình khởi động kiểm tra tệp đầu vào tồn tại:

~~~text
if fileExists(path):
    # Tệp có thể bị xóa hoặc đổi quyền ở đây.
    openFile(path)
~~~

Đó là khoảng thời gian **giữa kiểm tra và sử dụng** (*time-of-check to time-of-use*, TOCTOU). Kiểm tra thành công không bảo đảm thao tác sử dụng cũng thành công. Trong nhiều tình huống, cách đúng là **mở trực tiếp và xử lý lỗi**; nếu cần tránh tranh chấp hoặc thay đổi tệp, dùng cơ chế khóa, handle hoặc thao tác nguyên tử phù hợp mà nền tảng thực sự hỗ trợ.

Tương tự, kết nối cơ sở dữ liệu thành công lúc 08:00 không chứng minh kết nối còn tốt lúc 08:30. Kiểm tra tại khởi động có ích để chẩn đoán sớm, nhưng **xử lý lỗi trong lúc thực thi là bắt buộc** đối với phụ thuộc có thể thay đổi.

### 7.2. Không biến kiểm tra khởi động thành thao tác phá hoại

Một phép kiểm tra kết nối chỉ nên thực hiện những tác động đã được phép và được hiểu rõ. Không nên mặc định phải ghi/xóa dữ liệu thật, thay đổi cấu trúc cơ sở dữ liệu hoặc thực hiện giao dịch nghiệp vụ để kiểm tra “dịch vụ hoạt động”.

Nếu quá trình khởi động cần cập nhật dữ liệu hay cấu trúc hệ thống, hãy xem đó là **một bước triển khai/vận hành có hợp đồng riêng**: phiên bản, quyền, khả năng lặp lại và cách khôi phục lỗi. Không gộp tùy tiện vào một thao tác kiểm tra sức khỏe.

## 8. Trình tự khởi tạo và quản lý phụ thuộc

Thứ tự khởi tạo cần phản ánh **quan hệ phụ thuộc**, tránh tạo một thành phần trước khi điều kiện nó cần đã sẵn sàng.

Ví dụ một dịch vụ có các thành phần:

~~~text
Đọc cấu hình ──> Kiểm tra cấu hình
                         |
                         v
                 Chuẩn bị tài nguyên
                   /          \
                  v            v
             Bộ lưu trữ    Bộ xử lý tác vụ
                  \            /
                   v          v
                  Bộ tiếp nhận yêu cầu
                           |
                           v
                      Báo sẵn sàng
~~~

Nếu bộ tiếp nhận yêu cầu bắt đầu nhận công việc khi bộ lưu trữ còn chưa sử dụng được, ứng dụng có thể tạo ra lỗi đầu vào, công việc dở dang hoặc trạng thái khó khôi phục. Trong một số thiết kế, bộ tiếp nhận có thể mở cổng sớm nhưng **chưa tuyên bố sẵn sàng**; lúc đó cần quy tắc rõ ràng về việc từ chối hoặc tạm giữ yêu cầu.

### 8.1. Khởi tạo thất bại một phần

Giả sử chương trình đã mở tệp, tạo hàng đợi và giữ một cổng mạng, nhưng sau đó không thể kết nối một phụ thuộc bắt buộc. Quá trình khởi tạo cần có cách **đóng những tài nguyên đã cấp**, tránh để cổng bị chiếm, tệp tạm bị bỏ quên hoặc kết nối bị treo.

Nguyên tắc thông dụng:

1. Ghi nhận tài nguyên đã khởi tạo thành công.
2. Nếu bước tiếp theo thất bại, đóng tài nguyên đã tạo theo thứ tự phù hợp (thường ngược thứ tự khởi tạo).
3. Không báo sẵn sàng khi phụ thuộc bắt buộc còn thiếu.
4. Trả lỗi khởi động đủ cụ thể để người vận hành xác định nguyên nhân.

Cần phân biệt **dọn tài nguyên trong tiến trình** với **hoàn tác tác động bên ngoài**. Đóng kết nối thường dễ hơn hoàn tác một thư đã gửi hoặc một giao dịch nghiệp vụ đã được dịch vụ khác chấp nhận. Những tác động không thể tự động đảo ngược cần quy tắc xử lý riêng.

### 8.2. Khởi động lại và tính lặp lại an toàn

Môi trường vận hành có thể khởi động tiến trình nhiều lần do triển khai, lỗi hoặc thay thế bản chạy. Các bước khởi tạo nên tránh gây tác động không mong muốn nếu được thực hiện lại, chẳng hạn tạo dữ liệu trùng hoặc phát lệnh thanh toán hai lần.

Nếu cần chuẩn bị vùng lưu trữ hoặc đăng ký một tài nguyên chung, thiết kế nên kiểm tra trạng thái hiện có, dùng định danh ổn định, thao tác có tính nguyên tử hoặc quy tắc **idempotency** phù hợp với hệ thống. Không thể bảo đảm khởi động lại an toàn chỉ bằng việc “thử lại toàn bộ hàm main”.

## 9. Ví dụ mã giả: khởi động một dịch vụ nhỏ

Ví dụ dưới đây tập trung vào **mã khởi tạo ứng dụng sau khi môi trường đã nạp được chương trình**. Đây là mã giả trung lập ngôn ngữ; các tên hàm chỉ biểu thị ý định thiết kế.

~~~text
function startApplication(rawInputs):
    resources = []
    ready = false

    try:
        # Kiểm tra thuần túy, không cần mở tài nguyên ngoài.
        config = parseConfiguration(rawInputs)
        validateRequiredFields(config)
        validateRangesAndRelationships(config)

        # Mở tài nguyên bắt buộc. Bước thực tế có thể thất bại
        # ngay cả khi phép kiểm tra trước đó đã thành công.
        dataStore = openDataStore(config.dataLocation)
        resources.add(dataStore)
        verifyRequiredDataContract(dataStore)

        if config.requiresRemoteService:
            client = createRemoteClient(
                config.serviceAddress,
                config.connectionTimeout
            )
            resources.add(client)
            checkEssentialRemoteCapability(client, boundedDeadline)

        workerPool = createWorkerPool(config.maxConcurrentJobs)
        resources.add(workerPool)

        listener = createRequestListener(config.listenAddress)
        resources.add(listener)

        # Chỉ chuyển sang sẵn sàng khi các điều kiện bắt buộc
        # để tiếp nhận và xử lý công việc đã được đáp ứng.
        beginAcceptingRequests(listener, workerPool)
        ready = true
        reportReady()

        runUntilShutdownRequested()
        return SUCCESS

    catch startupError:
        reportNotReady()
        logStartupFailureWithoutSecrets(startupError)
        return STARTUP_FAILURE

    finally:
        ready = false
        stopAcceptingNewWorkIfStarted()
        closeResourcesInReverseOrder(resources)
~~~

Một số điểm cần đọc đúng:

- Hàm **parseConfiguration** và các bước xác thực cấu hình có thể chạy ngay khi ứng dụng bắt đầu; chúng không tạo kết nối ngoài nếu chỉ phân tích dữ liệu.
- **openDataStore** và **checkEssentialRemoteCapability** kiểm tra khả năng thực tế tại một thời điểm, không hứa rằng phụ thuộc sẽ luôn sẵn sàng.
- Việc kiểm tra dịch vụ từ xa cần giới hạn thời gian để khởi động không kẹt vô hạn.
- Cờ **ready** mô tả trạng thái nghiệp vụ. Trạng thái này có thể thay đổi khi chương trình đang chạy, tùy hợp đồng sức khỏe và phụ thuộc.
- Khi xảy ra lỗi, ứng dụng báo lỗi và giải phóng tài nguyên đã mở. Nơi cung cấp điều kiện để khởi động lại tiến trình (nếu cần) thường nằm ngoài tiến trình.

Không có yêu cầu mọi hệ thống phải mở sẵn mọi kết nối trước khi báo sẵn sàng. Một số hệ thống tạo kết nối hoặc nạp module theo nhu cầu; khi đó **điều kiện sẵn sàng** phải phù hợp mức dịch vụ thực tế mà ứng dụng cam kết.

## 10. Sống, đã khởi động và sẵn sàng là các trạng thái khác nhau

Trong hệ thống phục vụ lâu dài, cần mô tả trạng thái một cách rõ ràng.

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Có thể nạp/chạy (loadable)** | Môi trường có hiểu và chuẩn bị được tạo tác không? | Bộ nạp hiểu định dạng, tìm được phụ thuộc bắt buộc khi nạp. |
| **Đang khởi động (starting)** | Tiến trình/bộ máy đã chạy nhưng đang chuẩn bị gì? | Nạp cấu hình, mở kho dữ liệu, khởi tạo hàng đợi. |
| **Còn sống (liveness)** | Tiến trình có còn hoạt động theo dấu hiệu sức khỏe được chọn không? | Vòng điều khiển chính phản hồi được, không kẹt không thể phục hồi. |
| **Sẵn sàng (readiness)** | Bản chạy này có thể nhận và xử lý loại công việc được cam kết không? | Có đủ phụ thuộc thiết yếu để nhận yêu cầu. |
| **Suy giảm (degraded)** | Chức năng nào vẫn dùng được khi thiếu một phần phụ thuộc? | Vẫn đọc dữ liệu được nhưng tạm tắt xuất báo cáo từ xa. |
| **Đang dừng (stopping)** | Đã ngừng nhận việc mới và đang xử lý việc còn lại chưa? | Đóng listener, chờ tác vụ trong giới hạn, giải phóng tài nguyên. |
| **Đã kết thúc (terminated)** | Phiên thực thi đã dừng? | Tiến trình trả mã kết thúc hoặc bị hệ thống dừng. |

Một bản chạy có thể **còn sống nhưng chưa sẵn sàng**. Ngược lại, một phép kiểm tra sức khỏe nông có thể trả lời thành công nhưng chức năng nghiệp vụ vẫn hỏng. Do đó, mỗi tín hiệu phải định nghĩa **nó chứng minh điều gì**.

### 10.1. Startup check, readiness check và liveness check

- **Startup check**: theo dõi hoặc xác nhận quá trình khởi động đã hoàn tất ở mức mong muốn. Hữu ích khi khởi động có thể mất thời gian.
- **Readiness check**: quyết định có nên đưa yêu cầu mới tới bản chạy này không; có thể chuyển về không sẵn sàng khi phụ thuộc bắt buộc mất.
- **Liveness check**: cho biết bản chạy có còn đủ khỏe theo tiêu chí đã chọn để tiếp tục tồn tại hay cần biện pháp khôi phục từ bên ngoài.

Các cơ chế trên là **khái niệm vận hành**; không phải runtime nào cũng có sẵn ba loại kiểm tra hoặc tên gọi giống nhau. Trong môi trường có hệ điều phối, bộ giám sát có thể dùng chúng để điều hướng lưu lượng hoặc quyết định khởi động lại. Trong ứng dụng chạy một lần, mã kết thúc và thông tin lỗi có thể đã đủ.

### 10.2. Tránh phép kiểm tra sức khỏe gây quá tải

Nếu mỗi lần kiểm tra sức khỏe lại quét toàn bộ dữ liệu hoặc gọi sâu qua nhiều dịch vụ, chính phép kiểm tra có thể gây nghẽn. Hãy đặt giới hạn thời gian, chi phí thấp và chọn điều kiện gần với ý nghĩa cần chứng minh.

Đừng để một dịch vụ tùy chọn đang lỗi khiến toàn bộ chương trình bị xem là không hoạt động nếu nghiệp vụ vẫn có thể phục vụ công việc chính. Ngược lại, không nên báo sẵn sàng nếu phụ thuộc thiết yếu đã hỏng.

## 11. Khi tiền điều kiện chưa đạt: dừng, chờ hay suy giảm?

Cách xử lý phụ thuộc vào **mức bắt buộc**, **khả năng phục hồi**, **giới hạn thời gian** và **tác động của việc tiếp tục**.

| Tình huống | Chính sách phù hợp thường gặp | Cần lưu ý |
| --- | --- | --- |
| Cấu hình sai hoặc thiếu trường bắt buộc | **Thất bại sớm** với chẩn đoán rõ | Thử lại cùng cấu hình sai thường không giúp ích. |
| Tạo tác không tương thích hoặc thiếu phụ thuộc khi nạp | Không thể bắt đầu; báo nguyên nhân từ lớp nạp | Ứng dụng có thể chưa chạy để tự xử lý lỗi. |
| Không cấp phát được tài nguyên thiết yếu | Khởi động thất bại hoặc chờ có giới hạn theo hợp đồng | Dọn tài nguyên đã mở; tránh vòng thử vô hạn. |
| Dịch vụ nền bắt buộc tạm chưa sẵn sàng | Thử lại có giới hạn/thời hạn hoặc để hệ giám sát khởi động lại | Có phân loại lỗi; tránh nhiều bản chạy thử đồng thời gây quá tải. |
| Thiếu dịch vụ tùy chọn | Cho phép chức năng suy giảm nếu có quy định | Phải công khai tính năng nào không thể dùng. |
| Thiết bị bị ngắt trong khi đang chạy | Đổi trạng thái và xử lý tại thời điểm dùng | Kiểm tra lúc khởi động không đủ. |
| Dữ liệu cấu hình chứa bí mật không hợp lệ | Báo loại lỗi và nguồn cấu hình không nhạy cảm | Không đưa giá trị bí mật vào log. |

### 11.1. Thử lại cần có ranh giới

Khi một phụ thuộc tạm thời không sẵn sàng, thử lại có thể hữu ích, nhưng cần quy định:

1. **Lỗi nào đáng thử lại:** ví dụ tạm hết kết nối có thể khác với sai thông tin xác thực.
2. **Tổng thời hạn và số lần thử:** tránh khởi động bị treo vô hạn.
3. **Khoảng nghỉ giữa các lần thử:** có thể dùng backoff và jitter để giảm tranh chấp.
4. **Tác dụng phụ:** phép thử không được vô tình tạo dữ liệu trùng hoặc lặp giao dịch.
5. **Ai chịu trách nhiệm thử lại:** ứng dụng, runtime hỗ trợ, bộ quản lý dịch vụ hay hệ điều phối; tránh nhiều tầng cùng thử lại không kiểm soát.

Kết quả một lần thử không đồng nghĩa chứng minh dịch vụ sẽ sẵn sàng mãi. Chính sách thử lại khi **đang vận hành** có thể khác chính sách lúc **khởi động**.

### 11.2. Thất bại sớm không có nghĩa “kiểm tra toàn bộ thế giới”

Không nhất thiết phải làm mọi phép thử với mọi dịch vụ bên ngoài trước khi cho chương trình chạy. Nếu phụ thuộc chỉ dùng cho một tính năng hiếm hoặc có thể hoạt động ở chế độ suy giảm, kiểm tra cưỡng bức lúc khởi động có thể kéo dài thời gian sẵn sàng và tạo sự phụ thuộc không cần thiết.

Một quy tắc hữu ích: **xác thực sớm những gì ổn định và có thể xác thực rẻ**, chuẩn bị những tài nguyên thiết yếu cho công việc được cam kết, và **xử lý lỗi trực tiếp khi dùng** những thứ có thể thay đổi.

## 12. Ví dụ theo môi trường triển khai

Cùng một kiểu chương trình có thể có những tiền điều kiện khác nhau tùy nơi chạy.

| Môi trường | Chuẩn bị và kiểm tra đáng chú ý | Cạm bẫy thường gặp |
| --- | --- | --- |
| **Công cụ dòng lệnh** | Tham số, tệp đầu vào, quyền đọc/ghi, cách trả mã kết thúc | Giả định thư mục làm việc hoặc đường dẫn tương đối luôn cố định. |
| **Dịch vụ máy chủ** | Cấu hình, cổng, giới hạn tài nguyên, xác thực, kết nối dịch vụ bắt buộc | Báo sẵn sàng trước khi thật sự xử lý được yêu cầu. |
| **Container hoặc môi trường điều phối** | Cấu hình được cấp, vùng lưu trữ, quyền, mạng, sức khỏe và giới hạn tài nguyên | Coi dữ liệu cục bộ là bền vững qua các lần thay bản chạy. |
| **Ứng dụng máy cá nhân** | Tài nguyên đóng gói, quyền tài khoản, thiết bị nhập/xuất, tệp cấu hình người dùng | Cho rằng mọi người dùng đều có quyền và thiết bị giống máy phát triển. |
| **Môi trường sandbox/trình duyệt** | API được cho phép, cơ chế cấp quyền, giới hạn lưu trữ và mạng | Có API trong tài liệu nhưng không được cấp quyền sử dụng trong ngữ cảnh cụ thể. |
| **Firmware/thiết bị nhúng** | Đồng hồ, bộ nhớ, driver, cảm biến, trạng thái phần cứng, watchdog nếu có | Giả định có hệ điều hành, hệ thống tệp hoặc dịch vụ nền đầy đủ. |

### 12.1. Công cụ xử lý tệp chạy một lần

Giả sử chương trình nhận hai tham số: tệp đầu vào và tệp kết quả. Trình tự phù hợp có thể là:

~~~text
Đọc tham số -> xác thực cú pháp
             -> mở tệp đầu vào
             -> tạo tệp kết quả tạm phù hợp
             -> xử lý từng bản ghi
             -> hoàn thành và đóng tệp
             -> công bố kết quả theo cơ chế an toàn được hỗ trợ
             -> trả mã thành công/thất bại
~~~

Không cần khởi tạo dịch vụ nhận yêu cầu mạng nếu công việc không yêu cầu. Nhưng kiểm tra tệp có thật lúc khởi động vẫn không thay thế được xử lý lỗi trong quá trình đọc/ghi, vì tệp có thể đổi trạng thái hoặc ổ lưu trữ có thể đầy.

### 12.2. Dịch vụ tiếp nhận yêu cầu liên tục

Dịch vụ nhận yêu cầu cần cấu hình, một cổng lắng nghe, bộ quản lý tác vụ và có thể cần cơ sở dữ liệu. Nó nên phân biệt:

- **Có thể khởi động:** tiến trình và runtime được tạo thành công.
- **Đã thiết lập các thành phần nội bộ:** bộ xử lý tác vụ, bộ nhận yêu cầu và tài nguyên chung đã sẵn sàng.
- **Có thể phục vụ công việc:** những phụ thuộc thiết yếu cho loại yêu cầu đã cam kết sử dụng được.
- **Duy trì sẵn sàng:** kiểm soát lỗi tài nguyên và thay đổi trạng thái khi phụ thuộc không còn đáp ứng.

Nếu cơ sở dữ liệu là bắt buộc cho mọi yêu cầu, không nên báo sẵn sàng khi chưa đủ điều kiện xử lý. Nếu ứng dụng có thể phục vụ nội dung tĩnh mà không cần cơ sở dữ liệu, có thể mô hình hóa trạng thái suy giảm và tách các khả năng phục vụ.

### 12.3. Hệ thống nhúng khởi động cùng thiết bị

Trong một thiết bị điều khiển, phần chuẩn bị có thể bao gồm thiết lập bộ nhớ, trạng thái chân I/O, đồng hồ, bus giao tiếp và kiểm tra cảm biến. Nếu cảm biến bắt buộc không phản hồi, chương trình có thể chuyển sang **trạng thái an toàn theo thiết kế thiết bị** thay vì tiếp tục phát lệnh điều khiển như bình thường.

Ở đây, quy tắc an toàn, giới hạn thời gian và khả năng báo lỗi có thể quan trọng hơn việc cố chạy đầy đủ tính năng. Cách đưa thiết bị về trạng thái an toàn phụ thuộc phần cứng và yêu cầu hệ thống cụ thể, không thể chọn một hành vi chung cho mọi thiết bị.

## 13. Quan sát và chẩn đoán khi khởi động thất bại

Một lỗi khởi động có giá trị chẩn đoán nếu người vận hành biết **bước nào thất bại**, **vì sao** và **hành động nào có thể khắc phục**. Thông báo “startup error” không đủ để phân biệt sai cấu hình với mất mạng hay hết bộ nhớ.

Thông tin nên ghi nhận, khi môi trường hỗ trợ:

- **Giai đoạn:** nạp tạo tác, khởi tạo runtime, xác thực cấu hình, tạo tài nguyên, chờ phụ thuộc hoặc chuyển sang sẵn sàng.
- **Loại lỗi:** cấu hình không hợp lệ, bị từ chối quyền, không tương thích, thiếu tài nguyên, hết thời gian chờ, lỗi phụ thuộc.
- **Đối tượng liên quan:** tên cấu hình, nhóm tài nguyên hoặc dịch vụ; tránh lộ giá trị bí mật và dữ liệu nhạy cảm.
- **Ngữ cảnh hữu ích:** phiên bản ứng dụng, bản cấu hình không nhạy cảm, mã lỗi nền tảng, trạng thái thử lại và thời điểm xảy ra.
- **Kết quả:** chương trình dừng, sẽ thử lại có giới hạn, đang hoạt động suy giảm hay đã sẵn sàng.

Ví dụ về thông báo hữu ích:

~~~text
STARTUP_FAILED
stage: initialize-storage
dependency: report-data-directory
reason: permission-denied
action: verify runtime identity and directory access
readiness: false
~~~

Đây là định dạng minh họa. Không nên đưa đường dẫn chứa thông tin riêng tư, token, mật khẩu hoặc chuỗi kết nối đầy đủ vào thông báo nếu chúng có thể bị thu thập và chia sẻ rộng.

**Giới hạn quan sát:** nếu lỗi xuất hiện trước khi mã ứng dụng bắt đầu, log của ứng dụng có thể chưa hoạt động. Khi đó cần xem báo lỗi từ bộ nạp, runtime chủ, hệ điều hành hoặc trình quản lý tiến trình. Nếu lỗi xảy ra quá sớm và không có hệ thống log, có thể chỉ còn mã kết thúc hoặc tín hiệu từ nền tảng.

## 14. Các nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Có thể nạp tạo tác nghĩa là chương trình đã sẵn sàng.”**  
Nạp thành công mới đáp ứng điều kiện ở một số lớp. Cấu hình nghiệp vụ, kết nối và tài nguyên bắt buộc có thể còn chưa sẵn sàng.

**Nhầm lẫn 2 — “Mọi kiểm tra phải hoàn tất trước khi chương trình chạy dòng lệnh đầu tiên.”**  
Nhiều kiểm tra chỉ có thể thực hiện sau khi runtime và mã khởi tạo đã bắt đầu chạy. Cần phân biệt **trước lúc thực thi mã ứng dụng** và **trước khi nhận công việc chính**.

**Nhầm lẫn 3 — “Kiểm tra tài nguyên một lần là đủ.”**  
Quyền tệp, kết nối, thiết bị và dịch vụ có thể đổi trạng thái bất cứ lúc nào. Phải xử lý lỗi ngay tại thao tác sử dụng.

**Nhầm lẫn 4 — “Phải kiểm tra tất cả phụ thuộc bên ngoài khi khởi động.”**  
Phụ thuộc tùy chọn hoặc chỉ dùng theo nhu cầu có thể được khởi tạo muộn. Một phép kiểm tra quá rộng có thể làm giảm tính sẵn sàng và tăng tải.

**Nhầm lẫn 5 — “Tiến trình còn sống là ứng dụng khỏe và nhận việc được.”**  
Liveness và readiness chứng minh những điều khác nhau; ứng dụng có thể còn phản hồi kiểm tra sức khỏe nhưng không xử lý được yêu cầu cần phụ thuộc đã hỏng.

**Nhầm lẫn 6 — “Thử lại đến khi thành công sẽ luôn giải quyết được lỗi.”**  
Cấu hình sai, thiếu quyền hoặc không tương thích có thể không cải thiện khi thử lại. Thử vô hạn còn gây nghẽn khởi động và tăng tải cho phụ thuộc.

**Nhầm lẫn 7 — “Khởi động lại tiến trình sẽ tự hoàn tác mọi tác dụng phụ.”**  
Ghi tệp, gửi thông điệp và thao tác ở hệ thống ngoài có thể đã xảy ra. Cần thiết kế rõ xử lý công việc dở dang và tính lặp lại an toàn.

**Nhầm lẫn 8 — “Mọi kiểm tra trước khi chạy là trách nhiệm của runtime.”**  
Một số kiểm tra do bộ nạp hoặc nền tảng thực hiện, một số thuộc ứng dụng, còn cung cấp và giám sát phụ thuộc có thể thuộc hệ thống vận hành.

## 15. Tự kiểm tra kiến thức

### Tình huống A: thiếu thư viện

Một chương trình không thể khởi động vì bộ nạp báo thiếu thư viện bắt buộc trước khi mã ứng dụng được chạy. Có nên cố xử lý lỗi này trong phần đọc cấu hình của ứng dụng?

**Gợi ý:** không thể trông đợi mã ứng dụng xử lý một lỗi xảy ra trước khi nó được thực thi. Cần giải quyết ở khâu đóng gói, nạp, cài đặt phụ thuộc hoặc môi trường triển khai.

### Tình huống B: dịch vụ chưa sẵn sàng

Tiến trình dịch vụ vẫn chạy và trả lời phép kiểm tra liveness, nhưng không truy vấn được cơ sở dữ liệu cần thiết cho mọi yêu cầu. Nên báo trạng thái nào?

**Gợi ý:** nếu cơ sở dữ liệu là phụ thuộc bắt buộc để xử lý yêu cầu, dịch vụ **chưa sẵn sàng** dù tiến trình vẫn còn sống. Có thể áp dụng chính sách chờ, thử lại có giới hạn hoặc dừng tiếp nhận theo thiết kế.

### Tình huống C: tệp biến mất sau kiểm tra

Ứng dụng kiểm tra tệp đầu vào tồn tại, nhưng đến lúc mở thì nhận lỗi. Kiểm tra trước đó có sai không?

**Gợi ý:** chưa chắc. Trạng thái tài nguyên có thể thay đổi giữa kiểm tra và sử dụng. Phải xử lý lỗi khi mở, đồng thời có thể dùng các cơ chế nhất quán/khóa phù hợp nếu nghiệp vụ yêu cầu.

### Tình huống D: tính năng phụ không dùng được

Ứng dụng cung cấp hai chức năng: đọc báo cáo cục bộ và gửi báo cáo từ xa. Dịch vụ gửi từ xa tạm không hoạt động. Có bắt buộc ngăn cả ứng dụng khởi động không?

**Gợi ý:** phụ thuộc vào hợp đồng nghiệp vụ. Nếu đọc báo cáo vẫn đem lại giá trị và được phép hoạt động độc lập, ứng dụng có thể công bố trạng thái suy giảm hoặc tắt riêng tính năng gửi, đồng thời xử lý lỗi khi người dùng chọn chức năng đó.

### Tình huống E: khởi động lại sau lỗi

Trong bước khởi tạo, ứng dụng tạo một bản ghi trên hệ thống ngoài rồi tiến trình bị dừng trước khi lưu kết quả cục bộ. Khi khởi động lại, thực hiện lại y hệt bước đó có an toàn không?

**Gợi ý:** chưa chắc. Cần biết phía ngoài đã tạo bản ghi hay chưa, dùng định danh yêu cầu hoặc cơ chế chống trùng phù hợp, và thiết kế quy trình khôi phục cho trạng thái hoàn tất một phần.

## 16. Ghi nhớ cốt lõi

**Thiết lập môi trường và kiểm tra điều kiện trước khi chạy** là chuỗi công việc đưa tạo tác và chương trình vào trạng thái có thể thực hiện nhiệm vụ đã cam kết. Một phần diễn ra **trước khi mã ứng dụng chạy** (nạp, tương thích, phụ thuộc bắt buộc khi nạp); phần khác diễn ra **trong giai đoạn khởi tạo ứng dụng** (cấu hình, tài nguyên, phụ thuộc nghiệp vụ và trạng thái sẵn sàng).

Muốn thiết kế bước khởi động đáng tin cậy, cần:

1. **Nêu rõ các điều kiện bắt buộc và tùy chọn**, người chịu trách nhiệm và thời điểm kiểm tra.
2. **Xác thực sớm những điều kiện ổn định**, đồng thời xử lý lỗi tại lúc sử dụng tài nguyên có thể thay đổi.
3. **Khởi tạo theo thứ tự phụ thuộc**, dọn tài nguyên khi thất bại một phần và tránh tác dụng phụ không thể lặp lại an toàn.
4. **Tách khả năng nạp, liveness và readiness**, chỉ nhận công việc khi đủ điều kiện phục vụ.
5. **Chẩn đoán chính xác nhưng bảo vệ bí mật**, áp dụng chính sách dừng, thử lại hoặc suy giảm theo tính chất lỗi.

Những nguyên tắc này thuộc về **vòng đời của chương trình và phần mềm nói chung**, không phụ thuộc vào tên một ngôn ngữ hay một sản phẩm runtime cụ thể.
