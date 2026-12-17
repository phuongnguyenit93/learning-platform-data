# Lập lịch gửi báo cáo theo quyền và kiểm tra kết quả người nhận nhìn thấy

> **Chương:** Quản trị lớp ngữ nghĩa Looker  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Lịch gửi báo cáo giúp nhóm BI tự động chuyển Look, Explore đã lưu hoặc dashboard đến người dùng theo thời gian hay sau khi dữ liệu được cập nhật. Nhưng một email gửi thành công chưa chứng minh mọi người nhận đều thấy đúng tập dữ liệu. Looker có thể chạy lịch bằng ngữ cảnh của người tạo lịch hoặc, với email và cấu hình phù hợp, chạy riêng theo quyền của từng người nhận.

Bài này tập trung vào cách dùng user attributes và access filters trong lớp ngữ nghĩa LookML để kiểm soát dữ liệu, cấu hình lịch gửi và xác minh nội dung từng người nhận nhận được. Mục tiêu là người quản lý khu vực chỉ thấy dữ liệu thuộc phạm vi của họ, trong khi nhóm BI có thể kiểm tra tổng hợp mà không vô tình phát tán toàn bộ dữ liệu cho mọi người.

*Phạm vi bài học là Looker dùng LookML và Explore, không phải Looker Studio.*

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt lịch gửi Look, Explore và dashboard.
2. Xác định quyền cần thiết để tạo lịch theo loại nội dung và đích gửi.
3. Phân biệt ngữ cảnh chạy theo người tạo lịch với Run schedule as recipient.
4. Giải thích vai trò của user attributes và access filters trong bảo mật dữ liệu theo hàng.
5. Cấu hình lịch email cá nhân hóa cho từng người nhận.
6. Phân biệt lịch gửi cá nhân hóa với email nhóm nhận cùng một kết quả.
7. Thiết lập tần suất, múi giờ, bộ lọc, định dạng và điều kiện gửi.
8. Dùng datagroup trigger khi cần gửi sau khi dữ liệu/PDT đã cập nhật.
9. Kiểm tra kết quả bằng tài khoản người nhận và dữ liệu đối chiếu độc lập.
10. Theo dõi Schedules, Schedule History và xử lý lịch gửi thất bại.

## 2. Tình huống mẫu: gửi báo cáo doanh thu theo khu vực

Một doanh nghiệp có dashboard Sales Performance. Dashboard dùng Explore Orders và hiển thị doanh thu theo khu vực. Nhóm BI muốn gửi báo cáo định kỳ cho hai quản lý:

- Người nhận North chỉ được xem đơn hàng thuộc North.
- Người nhận South chỉ được xem đơn hàng thuộc South.
- Nhóm BI có thể xem toàn bộ dữ liệu theo quyền quản trị đã được phê duyệt.

Bảng dữ liệu mẫu:

| Order ID | Region | Status | Sales (nghìn VND) |
|---|---|---|---:|
| O-1001 | North | paid | 120 |
| O-1002 | North | paid | 180 |
| O-1003 | North | pending | 210 |
| O-2001 | South | paid | 90 |
| O-2002 | South | paid | 80 |
| **Tổng** | | | **680** |

Tổng kiểm tra:

| Phạm vi | Số đơn | Doanh thu |
|---|---:|---:|
| North | 3 | 510 |
| South | 2 | 170 |
| Toàn bộ | 5 | 680 |

Hai tài khoản Looker mẫu:

| Tài khoản | User attribute sales_region | Kết quả được phép |
|---|---|---|
| north.manager | North | Chỉ đơn North, doanh thu 510 |
| south.manager | South | Chỉ đơn South, doanh thu 170 |

Đơn vị tiền trong bài là nghìn VND. Dữ liệu mẫu nhỏ để người học có thể tự cộng và phát hiện khi lịch gửi trả nhầm tổng toàn công ty cho một quản lý khu vực.

## 3. Phân biệt Look, Explore và dashboard khi lập lịch

Looker có ba loại nội dung thường được gửi:

| Nội dung | Cách gửi | Lưu ý |
|---|---|---|
| Look đã lưu | Gửi một lần hoặc lập lịch lặp lại | Phù hợp với truy vấn/bảng dữ liệu đã lưu |
| Explore | Gửi một lần từ Explore | Muốn gửi định kỳ, lưu Explore thành Look trước |
| Dashboard | Gửi một lần hoặc lập lịch lặp lại | Có thể gửi toàn dashboard, PDF, PNG hoặc dữ liệu các tile |

Với Look hoặc dashboard, mở nội dung hoặc menu của nội dung trong folder rồi chọn Schedule/Schedule delivery. Với Explore, chọn Send để gửi một lần; nếu cần lịch lặp, dùng Save and schedule để lưu truy vấn thành Look rồi tạo lịch từ Look đó.

Lịch gửi có thể dùng các đích tích hợp như Email, SFTP, webhook, Amazon S3 hoặc dịch vụ bên thứ ba được quản trị viên bật. Tùy loại nội dung, đích gửi và quyền tài khoản, một số lựa chọn có thể không xuất hiện.

## 4. Quyền cần có để tạo lịch

Quyền lập lịch phụ thuộc cả loại nội dung lẫn đích gửi. Quản trị viên cần gán quyền phù hợp trên model mà nội dung sử dụng:

| Quyền | Vai trò trong lập lịch |
|---|---|
| explore | Truy cập Explore |
| see_looks | Truy cập Look đã lưu |
| see_user_dashboards | Truy cập dashboard do người dùng tạo |
| see_lookml_dashboards | Truy cập LookML dashboard |
| schedule_look_emails | Gửi nội dung Looker qua email |
| schedule_external_look_emails | Gửi email tới domain bên ngoài theo chính sách cho phép |
| send_to_sftp | Gửi tới SFTP |
| send_to_s3 | Gửi tới Amazon S3 |
| send_outgoing_webhook | Gửi tới webhook |
| send_to_integration | Gửi qua tích hợp bên thứ ba |
| schedule_without_limit | Cho phép chọn All Results khi gửi Look/Explore, kết hợp với quyền đích gửi |
| see_schedules | Xem danh sách lịch trên trang quản trị Schedules/Schedule History |

Tên quyền và phụ thuộc có thể khác theo phiên bản, loại tài khoản hoặc cấu hình instance. Không cấp quyền admin chỉ để người dùng tạo một lịch email. Hãy cấp đúng quyền nội dung và đích gửi cần thiết.

Nếu instance không có Email Domain Allowlist, người có schedule_look_emails có thể gửi tới domain email bất kỳ. Nếu allowlist đã được cấu hình, quyền này cho phép gửi tới email của chính người tạo lịch, người dùng Looker khác trên cùng instance hoặc domain nằm trong allowlist. Quyền schedule_external_look_emails mở rộng khả năng gửi tới domain bất kỳ, bất kể allowlist. Quản trị viên có thể cấu hình allowlist toàn instance hoặc theo nhóm.

Quyền see_schedules cho phép người dùng xem danh sách lịch ở trang quản trị; người không phải admin không mặc nhiên có quyền sửa hoặc xóa lịch của người khác tại các trang đó. Người dùng có thể quản lý lịch do mình tạo từ trang Schedules trong hồ sơ cá nhân.

## 5. Hai ngữ cảnh chạy: người tạo lịch và người nhận

Khi một lịch email được gửi cho nhiều người, cần xác định truy vấn chạy theo danh tính nào.

**Chạy theo người tạo lịch:** kết quả được tạo trong ngữ cảnh của tài khoản sở hữu lịch. Các địa chỉ nhận nhận cùng một kết quả. Nếu chủ lịch có quyền xem toàn bộ dữ liệu, tệp gửi đi có thể chứa toàn bộ dữ liệu đó.

**Run schedule as recipient:** với đích email, Looker chạy nội dung như thể từng người nhận tự chạy truy vấn. Access filters và user attributes của từng người nhận được áp dụng vào dữ liệu trong email. Vì vậy, north.manager có thể nhận 510, còn south.manager nhận 170 từ cùng một lịch.

Người tạo lịch vẫn cần quyền truy cập nội dung, model và đích gửi. Run schedule as recipient không cấp thêm quyền cho chủ lịch hoặc người nhận; nó thay đổi danh tính/ngữ cảnh dùng để thực thi truy vấn cho từng email.

Run schedule as recipient:

- Chỉ áp dụng cho đích Email.
- Admin có thể lập lịch cho danh sách người dùng Looker; mỗi người nhận được chạy theo quyền của họ.
- Người dùng không phải admin chỉ có thể nhập địa chỉ email của chính mình để nhận theo quyền của mình.
- Người nhận phải là tài khoản Looker đang hoạt động; địa chỉ bên ngoài không có danh tính Looker không thể dùng cơ chế này.
- Tài khoản người nhận bị vô hiệu hóa có thể làm lần gửi tiếp theo thất bại; nếu tài khoản bị xóa, lịch có thể thất bại với toàn bộ người nhận.

Khi bật chế độ này, Looker thực thi truy vấn riêng cho từng người nhận. Điều đó tăng số lần truy vấn và tải database; cần cân nhắc khi danh sách nhận lớn.

## 6. User attributes: gán giá trị theo người dùng hoặc nhóm

User attribute là giá trị do quản trị viên định nghĩa và gán cho người dùng hoặc nhóm. Trong ví dụ, tạo attribute:

| Thuộc tính | Giá trị |
|---|---|
| Name | sales_region |
| Label | Sales Region |
| Data type | String |
| User Access | View hoặc None theo chính sách |
| Group value | Giá trị khu vực của nhóm |

Quản trị viên tạo attribute trong Admin → Users → User Attributes, sau đó gán giá trị ở tab Group Values hoặc User Values.

Ví dụ:

- Nhóm North Managers nhận sales_region = North.
- Nhóm South Managers nhận sales_region = South.
- Nếu một cá nhân có giá trị riêng, giá trị được gán trực tiếp cho user sẽ ghi đè giá trị của group.

Chọn kiểu dữ liệu đúng với field dùng để lọc. Nếu cần nhiều giá trị hoặc biểu thức filter, Looker có các kiểu String Filter (advanced), Number Filter (advanced) và Date/Time Filter (advanced).

Không dùng user attribute do người dùng tự chỉnh sửa làm ranh giới bảo mật nếu họ có thể tự đổi sang giá trị của khu vực khác. Với thuộc tính dùng để giới hạn dữ liệu, quyền chỉnh sửa nên do quản trị viên kiểm soát.

## 7. Bảo mật hàng dữ liệu bằng access_filter trong LookML

User attribute giúp cung cấp giá trị theo từng người. Để áp dụng giá trị đó như một giới hạn dữ liệu ở lớp ngữ nghĩa, dùng access_filter trong Explore.

Ví dụ LookML:

~~~lookml
explore: orders {
  access_filter: {
    field: orders.region
    user_attribute: sales_region
  }
}
~~~

Khi north.manager chạy Explore, Looker áp dụng điều kiện vùng North. Khi south.manager chạy, điều kiện vùng South được áp dụng.

Access filter là cơ chế bảo mật theo hàng ở model: nó giới hạn dữ liệu trả về theo danh tính chạy truy vấn. Một filter hiển thị trên dashboard hoặc filter được lưu trong lịch gửi có thể cá nhân hóa cách trình bày, nhưng không thay thế access_filter trong LookML.

Nếu người dùng có thể mở Explore hoặc drill vào dữ liệu từ dashboard, hãy kiểm tra quyền ở mọi đường truy cập. Đừng dựa vào một filter giao diện có thể bị xóa hoặc thay đổi để bảo vệ dữ liệu nhạy cảm.

## 8. Cá nhân hóa bộ lọc trong lịch gửi

Looker cho phép dùng user attribute trong bộ lọc của lịch:

1. Mở Look hoặc dashboard cần gửi.
2. Chọn Schedule hoặc Schedule delivery.
3. Mở tab Filters.
4. Với filter phù hợp, chọn tùy chọn **matches a user attribute**.
5. Chọn attribute cùng kiểu dữ liệu, ví dụ sales_region.
6. Với email cá nhân hóa, bật **Run schedule as recipient** trong Advanced options.
7. Kiểm tra danh sách người nhận là các tài khoản Looker hợp lệ.

Bộ lọc được thiết lập trong Scheduler chỉ ảnh hưởng lịch gửi, không thay đổi filter mặc định trên Look hoặc dashboard gốc. Scheduler chỉ cho chỉnh giá trị của các filter đã có trên nội dung; không thể tạo filter dashboard mới ngay trong tab Filters. Cách này hữu ích khi cùng một dashboard được gửi cho nhiều người theo các vùng khác nhau.

Nếu dashboard có filter bắt buộc nhưng giá trị trong lịch bị để trống, nội dung có thể trả về không có kết quả. Khi giá trị filter trên dashboard thay đổi sau khi lịch đã được tạo, giá trị đã lưu trong lịch không tự đổi theo. Nếu filter bị đổi tên hoặc xóa, filter lịch có thể không còn được áp dụng; dữ liệu gửi đi có nguy cơ không còn giới hạn như dự kiến. Vì vậy, sau khi đổi tên/xóa field hoặc filter trong LookML/dashboard, hãy rà soát các lịch phụ thuộc trước lần gửi tiếp theo.

## 9. Ví dụ kết quả từng người nhận

Giả sử dashboard có một bảng doanh thu theo Region và lịch email được bật Run schedule as recipient. Access filter của Explore cũng dùng sales_region.

Kết quả dự kiến:

| Người nhận | Access filter | User attribute | Doanh thu trong email |
|---|---|---|---:|
| north.manager | orders.region = North | North | 510 |
| south.manager | orders.region = South | South | 170 |

Nếu bỏ Run schedule as recipient và lịch chạy bằng tài khoản BI có quyền toàn bộ, cả hai địa chỉ có thể nhận cùng báo cáo 680. Đây là dấu hiệu phải rà soát ngữ cảnh thực thi và cấu hình quyền trước khi gửi dữ liệu thật.

Nếu một người nhận không có quyền truy cập model hoặc dữ liệu cần thiết, lịch có thể gửi thất bại cho người đó. Không suy luận rằng mọi người nhận đều thành công chỉ vì một người nhận đã nhận được email.

## 10. Tạo lịch gửi dashboard

Thực hiện với dashboard đã kiểm tra:

1. Nếu đang ở Development Mode, chuyển sang Production Mode. Looker thực thi lịch gửi bằng LookML ở Production Mode.
2. Mở dashboard ở chế độ xem, không ở Edit mode.
3. Chọn menu ba chấm ở góc trên bên phải.
4. Chọn **Schedule delivery**.
5. Đặt tên lịch dễ nhận biết, ví dụ Sales Region Weekly.
6. Chọn Recurrence: Send now, Daily, Weekly, Monthly, ngày cụ thể hoặc Datagroup update nếu được hỗ trợ.
7. Chọn Destination, ví dụ Email.
8. Nhập người nhận.
9. Chọn Format phù hợp, ví dụ PDF cho dashboard trực quan hoặc CSV ZIP cho dữ liệu từng tile.
10. Mở Filters để kiểm tra filter đang được gửi.
11. Mở Advanced options để cấu hình Run schedule as recipient, Include links, thông điệp và tùy chọn hiển thị.
12. Kiểm tra múi giờ, paper size hoặc các tùy chọn định dạng nếu cần.
13. Dùng Test now hoặc gửi một lần cho tài khoản thử nghiệm trước khi Save.

Dashboard có thể gửi PDF, PNG visualization hoặc CSV ZIP tùy cấu hình. Mỗi lịch chỉ chọn một định dạng; nếu cần cả PDF đính kèm và PNG hiển thị trong email, tạo hai lịch riêng.

## 11. Tạo lịch gửi Look hoặc Explore

Với Look:

1. Mở Look đã lưu hoặc menu của Look trong folder.
2. Chọn Schedule.
3. Đặt tên, recurrence, destination và format.
4. Kiểm tra filter và các tùy chọn nâng cao.
5. Bật Run schedule as recipient nếu cần cá nhân hóa theo người nhận qua email.
6. Gửi thử và lưu lịch.

Với Explore:

1. Mở Explore và cấu hình dimension, measure, filter cần gửi.
2. Chọn Send để gửi một lần.
3. Nếu cần gửi lặp lại, chọn Save and schedule để lưu Explore thành Look.
4. Mở Look mới và thiết lập lịch như phần trên.

Lịch của Look có thể gửi khi có kết quả, khi không có kết quả hoặc theo điều kiện kết quả thay đổi, tùy format và tùy chọn được hỗ trợ. Đây là cách hữu ích để gửi báo cáo ngoại lệ, ví dụ đơn hàng tồn kho dưới ngưỡng.

## 12. Chọn lịch thời gian hay datagroup trigger

Có hai cách chính để kích hoạt lịch định kỳ:

| Cách kích hoạt | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Repeating interval | Chạy theo giờ/ngày/tuần/tháng đã đặt | Báo cáo theo giờ cố định |
| Datagroup update | Chạy sau khi datagroup được kích hoạt, cache được quản lý và PDT liên quan hoàn tất dựng lại | Báo cáo phải chờ dữ liệu mới hoàn tất |

Datagroup trigger phù hợp khi lịch gửi phải đi sau pipeline dữ liệu. Nếu chỉ đặt lịch 08:00 nhưng dữ liệu nạp xong lúc 08:20, lịch theo giờ có thể dùng kết quả cache cũ. Trường hợp truy vấn đã cache kết quả rỗng trước khi dữ liệu xuất hiện, lịch vẫn có thể gửi tệp rỗng và ghi nhận lần gửi thành công.

Để dùng Datagroup update, model liên quan phải khai báo datagroup; dashboard cần có ít nhất một tile dựa trên model có datagroup parameter. Với Look, model của Look cần chứa datagroup. Explore gửi một lần không dùng lịch datagroup.

Datagroup trigger đợi quá trình quản lý cache và dựng lại PDT liên quan hoàn tất trước khi gửi. Đây là cách đồng bộ lịch báo cáo với trạng thái dữ liệu thay vì chỉ đồng bộ theo đồng hồ. Với dashboard, cần có ít nhất một tile dựa trên model chứa datagroup; với Look, model của Look cần chứa datagroup.

## 13. Múi giờ và thời điểm dữ liệu

Thời điểm gửi có thể dùng múi giờ tài khoản của người tạo lịch hoặc Application Time Zone nếu tài khoản không có múi giờ riêng. Một số giao diện cho phép chọn Delivery time zone.

Múi giờ của lịch chỉ quyết định thời điểm gửi, không tự thay đổi timezone của dữ liệu trong Look hoặc dashboard. Hãy phân biệt:

- Delivery time zone: lúc email hoặc file được gửi.
- Query/data timezone: cách timestamp được chuyển đổi và hiển thị trong truy vấn.
- Timezone của nguồn: cách database lưu timestamp.

Ghi rõ thời điểm dữ liệu cập nhật trong báo cáo, ví dụ “Dữ liệu đến 07:00 ICT”. Không suy ra dữ liệu đã mới chỉ vì email được gửi đúng 08:00.

## 14. Chọn định dạng và giới hạn gửi

Chọn định dạng theo cách người nhận sử dụng:

| Định dạng | Phù hợp |
|---|---|
| PDF | Báo cáo dashboard cố định để đọc hoặc lưu trữ |
| PNG visualization | Hình ảnh dashboard trong nội dung email |
| CSV ZIP | Dữ liệu của nhiều tile dashboard |
| CSV / XLSX | Bảng dữ liệu từ Look hoặc Explore |
| JSON | Tích hợp dữ liệu với hệ thống khác |
| Data Table / Visualization | Nội dung bảng hoặc hình trực tiếp trong email |

Các giới hạn cần nhớ:

- Look/Explore gửi email ở chế độ Results in Table thường bị giới hạn 5.000 dòng.
- All Results cần quyền schedule_without_limit và phải cân nhắc kích thước truy vấn.
- Email có giới hạn kích thước nội dung và tệp đính kèm; tài liệu Looker hiện nêu mức tối đa 20 MB cho nội dung inline và 15 MB cho attachment.
- Dashboard PDF có thể bị cắt bớt bảng lớn tùy cấu hình row limit, renderer và tổng số ô.

Nếu cần gửi tập dữ liệu lớn, cân nhắc SFTP, S3 hoặc webhook đã được quản trị viên cho phép thay vì email. Không bật All Results chỉ để tránh giới hạn mà chưa đánh giá tải database và độ nhạy cảm dữ liệu.

## 15. Phân biệt email cá nhân và email nhóm

Hai mô hình phân phối thường gặp:

| Mô hình | Cách chạy | Dùng khi |
|---|---|---|
| Email nhóm/alias | Một kết quả chung gửi tới địa chỉ nhóm | Mọi thành viên được phép xem cùng một tập dữ liệu |
| Email từng tài khoản với Run schedule as recipient | Truy vấn riêng cho từng tài khoản Looker | Mỗi người có access filter hoặc user attribute khác nhau |

Một alias như sales-managers@example.com là một địa chỉ nhận chung, không phải một tập tài khoản Looker để Looker chạy riêng theo từng người. Không dùng alias để thay thế lịch cá nhân hóa theo quyền người nhận.

Nếu dùng Run schedule as recipient, mỗi người nhận tạo ra một lần thực thi truy vấn. Với danh sách lớn, điều này có thể gây tải đáng kể lên database và scheduler. Dùng nhóm/alias cho dữ liệu chung; chỉ dùng chạy theo người nhận khi cần phân tách dữ liệu cá nhân.

## 16. Kiểm tra kết quả người nhận nhìn thấy

Không chỉ kiểm tra bằng tài khoản admin hoặc chủ lịch. Tạo tài khoản thử nghiệm có cùng nhóm và user attribute với người nhận thực tế:

1. Đăng nhập bằng north.manager và mở dashboard trực tiếp.
2. Xác nhận chỉ thấy Region North và tổng 510.
3. Đăng nhập bằng south.manager.
4. Xác nhận chỉ thấy Region South và tổng 170.
5. Tạo lịch email thử nghiệm bật Run schedule as recipient.
6. Gửi cho các tài khoản thử nghiệm hợp lệ.
7. Kiểm tra nội dung file/email thực tế của từng người nhận.
8. So sánh số liệu trong email với kết quả khi tài khoản đó tự chạy dashboard.
9. Thử một tài khoản không có quyền hoặc thiếu user attribute để xác nhận lịch không gửi dữ liệu ngoài phạm vi.

Test now của dashboard gửi một bản thử một lần cho chính người tạo lịch; nó không thay thế việc kiểm tra từng người nhận. Bản thử tôn trọng các filter đã chọn nhưng không áp dụng một số tùy chọn Advanced options. Khi cần xác minh cá nhân hóa, dùng tài khoản thử nghiệm đại diện hoặc tạo lịch thử có người nhận kiểm soát được.

Với nội dung nhạy cảm, kiểm tra cả hai đường:

- File đính kèm/ảnh trong email.
- Liên kết mở lại nội dung trong Looker.

Người nhận có thể không mở được link nếu họ không có quyền truy cập model hoặc folder, ngay cả khi email đính kèm đã được gửi.

## 17. Kiểm tra Schedules và Schedule History

Người tạo lịch có thể mở hồ sơ cá nhân và chọn Schedules để xem lịch do mình tạo. Trang này hiển thị tên lịch, thời gian, lần chạy gần nhất, người nhận và loại nội dung.

Quản trị viên có thể mở Admin → Alerts & Schedules:

- Schedules: xem, chuyển chủ sở hữu hoặc xóa lịch theo quyền admin.
- Schedule History: xem lịch sử chạy và điều tra lỗi.
- External Recipients: kiểm tra nội dung được gửi tới domain bên ngoài.

Khi một lịch báo Success, vẫn cần kiểm tra người nhận thực tế nếu có nhiều địa chỉ. Một số trường hợp lịch hoàn tất nhưng một hoặc nhiều người nhận không nhận được email do thiếu quyền, lỗi render, lỗi model hoặc cấu hình email. Với kết nối database dùng OAuth, lịch chạy bằng OAuth credentials của chủ lịch; khi token hoặc quyền truy cập tạm thời hết hạn, lịch có thể lỗi yêu cầu đăng nhập lại. Với lịch production quan trọng, cân nhắc tài khoản dịch vụ Looker và phương thức xác thực bền vững theo chính sách bảo mật.

Nếu người sở hữu lịch bị vô hiệu hóa hoặc xóa, các lịch do người đó sở hữu hoặc lịch có liên quan có thể bị ảnh hưởng. Với lịch quan trọng, quản trị viên cần có quy trình chuyển owner trước khi vô hiệu hóa tài khoản.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy Schedule delivery | Thiếu quyền nội dung hoặc quyền destination | Kiểm tra role, model access và quyền schedule |
| Run schedule as recipient bị vô hiệu hóa | Có email ngoài hệ thống hoặc user bị disabled; non-admin thêm email người khác | Dùng tài khoản Looker đang hoạt động; admin cấu hình danh sách người nhận |
| Hai quản lý nhận cùng một tổng | Lịch chạy theo owner hoặc không bật cá nhân hóa | Bật Run schedule as recipient và kiểm tra access filter/user attribute |
| Người nhận thấy toàn bộ khu vực | Chỉ dùng dashboard filter, chưa có access_filter trong LookML | Bảo vệ ở model bằng access_filter và kiểm tra quyền |
| Lịch không có kết quả | Filter bắt buộc chưa có giá trị hoặc user attribute rỗng | Kiểm tra Filters tab và user attribute assignment |
| Lịch gửi dữ liệu không lọc | Filter trên dashboard bị đổi tên/xóa hoặc field không còn tồn tại | Kiểm tra lại filter schedule sau mỗi thay đổi dashboard |
| Người nhận không có dữ liệu | Access filter loại hết dòng hoặc người nhận thiếu model permission | Đăng nhập bằng tài khoản đó và chạy Explore kiểm tra |
| Lịch chạy nhưng email không tới | Domain allowlist, SMTP, dung lượng email hoặc người nhận unsubscribe | Kiểm tra email settings, recipient list và Schedule History |
| Lịch OAuth lỗi sau một thời gian | Token hoặc quyền IAM của owner hết hạn | Dùng tài khoản dịch vụ có credentials bền vững theo chính sách |
| Lịch dùng dữ liệu cũ | Cache còn hiệu lực hoặc nguồn chưa cập nhật | Dùng datagroup trigger và kiểm tra PDT/cache |
| Gửi trễ vào giờ cao điểm | Nhiều lịch chạy cùng phút hoặc scheduler/database quá tải | Giãn lịch theo các mốc 5/15/30 phút |
| Test now khác kết quả người nhận | Test chỉ gửi cho người tạo lịch | Kiểm tra bằng tài khoản thử nghiệm có cùng quyền/attribute với người nhận |
| Lịch thất bại sau khi xóa user | Người nhận hoặc chủ lịch không còn tài khoản hoạt động | Thay người nhận/owner và chạy thử lại |

## 19. Tiêu chí chấp nhận có thể kiểm thử

Dùng dữ liệu mẫu ở mục 2, Explore Orders và dashboard Sales Performance:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Kiểm tra dữ liệu nguồn | Tổng doanh thu 680 nghìn VND |
| **AC-02** | Kiểm tra North | 3 đơn, doanh thu 510 |
| **AC-03** | Kiểm tra South | 2 đơn, doanh thu 170 |
| **AC-04** | Gán sales_region cho north.manager | Giá trị North |
| **AC-05** | Gán sales_region cho south.manager | Giá trị South |
| **AC-06** | Cấu hình access_filter trong Explore | Truy vấn được giới hạn theo sales_region |
| **AC-07** | north.manager chạy Explore | Chỉ thấy North, tổng 510 |
| **AC-08** | south.manager chạy Explore | Chỉ thấy South, tổng 170 |
| **AC-09** | Tạo lịch email với Run schedule as recipient | Tùy chọn khả dụng với các tài khoản Looker hợp lệ |
| **AC-10** | Gửi lịch cho north.manager | Email chỉ chứa dữ liệu North |
| **AC-11** | Gửi lịch cho south.manager | Email chỉ chứa dữ liệu South |
| **AC-12** | Gửi cùng báo cáo mà không cá nhân hóa | Kết quả dùng ngữ cảnh chủ lịch, không giả định được tách theo người nhận |
| **AC-13** | Thử gửi theo recipient tới địa chỉ external | Không thể dùng Run schedule as recipient cho địa chỉ không có tài khoản Looker |
| **AC-14** | Kiểm tra quyền lập lịch email | Có schedule_look_emails và quyền truy cập nội dung/model cần thiết |
| **AC-15** | Kiểm tra filter bắt buộc | Lịch không lưu với filter required để trống |
| **AC-16** | Đổi tên/xóa dashboard filter | Phát hiện và cập nhật lịch phụ thuộc filter |
| **AC-17** | Kiểm tra múi giờ | Thời điểm gửi đúng timezone đã chọn; timezone dữ liệu không bị đổi |
| **AC-18** | Kiểm tra datagroup schedule | Chỉ gửi sau khi datagroup/PDT liên quan hoàn tất |
| **AC-19** | Kiểm tra Schedule History | Xem được trạng thái, lỗi và người nhận gặp lỗi |
| **AC-20** | Kiểm tra tài khoản ngoài phạm vi | Không xem được dữ liệu qua Explore hoặc dashboard |

## 20. Checklist trước khi bật lịch gửi production

- [ ] Đã xác định nội dung là Look, Explore hay dashboard?
- [ ] Nếu Explore cần gửi lặp, đã lưu thành Look?
- [ ] Người tạo lịch có quyền nội dung và quyền destination phù hợp?
- [ ] Lịch được tạo từ Production Mode LookML?
- [ ] Đã xác định lịch chạy theo owner hay Run schedule as recipient?
- [ ] Nếu cá nhân hóa, mọi người nhận đều là tài khoản Looker đang hoạt động?
- [ ] Đã tạo và gán user attributes đúng nhóm/người dùng?
- [ ] Access filter trong LookML bảo vệ dữ liệu theo hàng?
- [ ] Không dựa riêng vào dashboard filter để bảo mật?
- [ ] Đã chọn filter lịch và kiểm tra required filter?
- [ ] Đã xác nhận format, row limit và kích thước email?
- [ ] Đã chọn múi giờ gửi và xác minh thời điểm dữ liệu?
- [ ] Đã cân nhắc datagroup trigger nếu cần dữ liệu mới nhất?
- [ ] Đã tránh dồn nhiều lịch vào cùng một phút?
- [ ] Đã kiểm thử bằng tài khoản đại diện cho từng nhóm người nhận?
- [ ] Đã kiểm tra cả file gửi đi và quyền mở link Looker?
- [ ] Đã ghi nhận owner, người nhận, lịch chạy và người vận hành?
- [ ] Đã biết cách xem Schedules và Schedule History?
- [ ] Đã có quy trình xử lý khi user nghỉ việc, bị disable hoặc đổi quyền?

**Ghi nhớ:** Lịch gửi là một lần truy vấn và phân phối dữ liệu theo một ngữ cảnh quyền cụ thể. User attributes cung cấp giá trị theo người dùng; access_filter trong LookML thực thi giới hạn dữ liệu; Run schedule as recipient khiến Looker chạy riêng theo quyền của từng người nhận qua email. Trước khi gửi production, phải xác minh nội dung mà từng tài khoản thực sự nhận được, không chỉ kiểm tra trạng thái Success của lịch.

**Tài liệu tham khảo chính thức:**

- [Scheduling and sending dashboards — Looker](https://docs.cloud.google.com/looker/docs/scheduling-and-sending-dashboards)
- [Delivering Looks and Explores — Looker](https://docs.cloud.google.com/looker/docs/delivering-looks-explores)
- [Configuring content deliveries for Looker users — Google Cloud](https://docs.cloud.google.com/looker/docs/configuring-deliveries)
- [Admin settings: User attributes — Looker](https://docs.cloud.google.com/looker/docs/admin-panel-users-user-attributes)
- [Admin settings: Roles — Looker](https://docs.cloud.google.com/looker/docs/admin-panel-users-roles)
- [Viewing your scheduled data deliveries — Looker](https://docs.cloud.google.com/looker/docs/user-schedules)
