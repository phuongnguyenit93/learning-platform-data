# Chọn thông tin xác thực của chủ sở hữu hoặc người xem theo phạm vi chia sẻ

Trong Looker Studio (trước đây là Google Data Studio), quyền xem một báo cáo và quyền đọc nguồn dữ liệu là hai quyền khác nhau. Người tạo báo cáo có thể chia sẻ báo cáo cho người khác mà không cấp trực tiếp quyền truy cập bảng dữ liệu bên dưới. Việc ai thực sự dùng danh tính nào để đọc dữ liệu được quyết định bởi **Data credentials** của từng data source.

Hai lựa chọn thường gặp là **Owner's credentials** và **Viewer's credentials**. Owner's credentials chạy truy vấn bằng thông tin xác thực của chủ sở hữu data source; người xem báo cáo không nhất thiết phải có quyền trực tiếp trên nguồn. Viewer's credentials yêu cầu mỗi người xem xác thực bằng tài khoản của chính họ; quyền truy cập nguồn được đánh giá theo người xem đó.

Chọn sai chế độ có thể làm báo cáo lộ dữ liệu rộng hơn dự kiến hoặc khiến người dùng không mở được biểu đồ. Bài học này giúp xác định danh tính truy cập, phạm vi chia sẻ, quyền ở nguồn và cách kiểm tra trước khi phát hành.

Bài học thuộc chương **Data Studio (Looker Studio)** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung tập trung vào việc chọn thông tin xác thực theo đối tượng xem báo cáo, loại dữ liệu, chính sách phân quyền và khả năng truy cập nguồn.

Sau khi hoàn thành, người học có thể:

1. Phân biệt quyền xem báo cáo với quyền đọc data source.
2. Giải thích Owner's credentials và Viewer's credentials.
3. Xác định danh tính được dùng khi truy vấn dữ liệu.
4. Chọn chế độ phù hợp cho báo cáo nội bộ, báo cáo theo khu vực và chia sẻ bên ngoài.
5. Nhận diện rủi ro khi dùng quyền rộng của chủ sở hữu cho nhiều người xem.
6. Kết hợp credentials với quyền ở BigQuery, Google Sheets hoặc connector tương ứng.
7. Kiểm tra từng data source, blended data và tài khoản người dùng.
8. Nghiệm thu báo cáo bằng tài khoản đại diện trước khi chia sẻ.

## 1. Hai lớp quyền cần phân biệt

### 1.1. Quyền truy cập báo cáo

Quyền chia sẻ trong Looker Studio quyết định ai có thể mở hoặc chỉnh sửa report:

- **Viewer:** có thể xem report theo quyền được cấp.
- **Editor:** có thể chỉnh sửa report theo quyền được cấp.

Quyền này điều khiển việc sử dụng nội dung báo cáo. Nó không tự động cấp quyền đọc trực tiếp bảng BigQuery, tệp Google Sheets hoặc hệ thống dữ liệu bên dưới.

### 1.2. Quyền truy cập nguồn dữ liệu

Data source có thông tin kết nối và chế độ credentials. Khi biểu đồ cần dữ liệu, Looker Studio gửi truy vấn tới connector bằng danh tính tương ứng với chế độ credentials.

- Với Owner's credentials, truy vấn dùng thông tin xác thực của chủ sở hữu data source.
- Với Viewer's credentials, truy vấn dùng thông tin xác thực của người đang xem.

Do đó, hai người cùng có quyền Viewer trên một report vẫn có thể nhìn thấy kết quả khác nhau hoặc một người xem được còn người kia gặp lỗi truy cập, tùy credentials và quyền nguồn.

### 1.3. Chủ sở hữu report không nhất thiết là chủ sở hữu data source

Một report có thể dùng:

- Data source được nhúng (embedded) trong report.
- Data source có thể tái sử dụng (reusable) và được quản lý riêng.

Người tạo report, người sở hữu report và người sở hữu reusable data source có thể là những người khác nhau. Khi nói Owner's credentials, cần xác định chủ sở hữu hoặc tài khoản đã cung cấp thông tin xác thực cho data source đó; không mặc định đó luôn là người đang mở report hoặc người sở hữu report.

Một report có thể chứa nhiều data source, mỗi nguồn có cấu hình credentials riêng. Không suy luận một lựa chọn credentials sẽ tự động áp dụng cho mọi nguồn trong report.

## 2. Owner's credentials hoạt động như thế nào?

### 2.1. Truy vấn dùng danh tính chủ sở hữu data source

Khi data source dùng Owner's credentials, Looker Studio truy cập connector bằng thông tin xác thực của chủ sở hữu data source. Người xem report không cần có quyền trực tiếp trên nguồn chỉ để xem dữ liệu được trình bày qua report, nếu connector và cách chia sẻ hỗ trợ chế độ này.

Ví dụ:

- An quản lý data source kết nối tới view doanh thu trong BigQuery.
- Tài khoản của An có quyền đọc view đó.
- An tạo report và chia sẻ quyền Viewer cho nhóm quản lý.
- Khi người quản lý mở report, truy vấn nguồn dùng credentials của An.

Người xem có thể thấy dữ liệu đã được truy vấn và trình bày trong report dù họ không có quyền mở trực tiếp BigQuery view.

### 2.2. Điều kiện cần duy trì

Owner's credentials chỉ hoạt động ổn định khi danh tính chủ sở hữu:

- Vẫn được phép truy cập nguồn dữ liệu.
- Vẫn có thông tin xác thực hợp lệ và chưa bị thu hồi.
- Được quản lý theo chính sách tài khoản của tổ chức.
- Có quyền đủ để chạy truy vấn cần thiết, nhưng không rộng hơn mức cần thiết.

Nếu quyền nguồn bị thu hồi, tài khoản bị khóa, OAuth hết hiệu lực hoặc chủ sở hữu thay đổi, report có thể phát sinh lỗi kết nối. Cần có quy trình quản lý chủ sở hữu và chuyển giao data source khi nhân sự thay đổi.

### 2.3. Rủi ro chia sẻ vượt phạm vi

Giả sử An có quyền xem doanh thu toàn công ty, còn Bình chỉ được phép xem khu vực North. Nếu data source dùng Owner's credentials của An, truy vấn có thể được thực hiện với phạm vi dữ liệu mà An được phép đọc.

Nếu report được chia sẻ cho Bình và chỉ có một bộ lọc Region = North để giới hạn dữ liệu hiển thị, bộ lọc đó không phải ranh giới bảo mật. Bình có thể được xem dữ liệu ngoài phạm vi nếu report hoặc các điều khiển cho phép thay đổi bộ lọc, hoặc nếu một biểu đồ khác trình bày dữ liệu rộng hơn.

**Không dùng filter giao diện, hidden field hoặc trang report riêng làm cơ chế bảo mật dữ liệu.** Ranh giới truy cập phải được thực thi ở nguồn hoặc bằng một cấu trúc data source đã giới hạn đúng phạm vi.

### 2.4. Row-level security chạy theo danh tính nào?

Nếu nguồn dữ liệu áp dụng chính sách truy cập theo người dùng, kết quả phụ thuộc danh tính mà connector sử dụng.

Với Owner's credentials, chính sách ở nguồn thường đánh giá theo danh tính chủ sở hữu credentials. Nếu chủ sở hữu thấy tất cả khu vực, không thể giả định người xem chỉ thấy khu vực của họ.

Với Viewer's credentials, nguồn có thể áp dụng quyền hoặc row-level security theo tài khoản của từng người xem, nếu connector và hệ thống nguồn hỗ trợ cách phân quyền đó.

## 3. Viewer's credentials hoạt động như thế nào?

### 3.1. Mỗi người xem dùng tài khoản của mình

Khi data source dùng Viewer's credentials, người mở report cần xác thực với connector bằng danh tính của họ. Truy vấn được thực hiện theo quyền mà tài khoản đó có trên nguồn dữ liệu.

Ví dụ:

- Bình mở report doanh thu khu vực.
- Data source được cấu hình Viewer's credentials.
- Bình đăng nhập bằng tài khoản tổ chức.
- BigQuery hoặc connector kiểm tra quyền của Bình.
- Kết quả chỉ gồm dữ liệu mà tài khoản Bình được phép truy cập theo chính sách nguồn.

Nếu Bình không có quyền đọc nguồn, report có thể hiển thị lỗi yêu cầu xác thực hoặc không đủ quyền.

### 3.2. Điều kiện đối với người xem

Mỗi người xem cần:

- Có tài khoản được connector hỗ trợ.
- Đăng nhập và cấp quyền khi được yêu cầu.
- Có quyền đọc đúng bảng, view hoặc tài nguyên nguồn.
- Đáp ứng chính sách truy cập của tổ chức.
- Dùng đúng tài khoản nếu trình duyệt có nhiều tài khoản Google đang đăng nhập.

Việc được chia sẻ report với quyền Viewer không thay thế các điều kiện này.

### 3.3. Ưu điểm và chi phí vận hành

Viewer's credentials hữu ích khi kết quả phải tuân theo quyền riêng của từng người. Ví dụ, quản lý North và quản lý South dùng cùng một report nhưng nguồn dữ liệu giới hạn mỗi người theo khu vực.

Đổi lại, quản trị viên phải quản lý quyền nguồn cho nhiều người xem. Khi nhân sự mới tham gia, tài khoản chưa được cấp quyền có thể không xem được dữ liệu. Khi nhân sự rời nhóm, quyền ở nguồn phải được thu hồi theo quy trình riêng.

### 3.4. Viewer credentials không tự tạo ra quyền giới hạn

Nếu mọi người xem đều có quyền đọc toàn bộ bảng nguồn, Viewer's credentials cũng có thể trả về toàn bộ dữ liệu cho mọi người. Chế độ này chỉ dùng danh tính từng người; phạm vi dữ liệu vẫn phụ thuộc quyền được cấp ở nguồn.

Muốn giới hạn theo khu vực, khách hàng hoặc đơn vị, cần cấu hình row-level security, authorized view, policy hoặc cơ chế kiểm soát tương ứng tại hệ thống nguồn.

## 4. So sánh Owner's credentials và Viewer's credentials

| Tiêu chí | Owner's credentials | Viewer's credentials |
|---|---|---|
| Danh tính truy vấn | Chủ sở hữu credentials của data source | Người đang xem report |
| Người xem cần quyền trực tiếp trên nguồn? | Thường không, nếu connector hỗ trợ và report được chia sẻ đúng | Có, người xem phải được xác thực và cấp quyền ở nguồn |
| Phạm vi dữ liệu | Theo quyền của chủ sở hữu credentials và cấu hình nguồn | Theo quyền của từng người xem |
| Phù hợp | Báo cáo chia sẻ rộng với dữ liệu đã được phê duyệt cho nhóm người xem | Báo cáo cần tôn trọng quyền riêng của từng người |
| Vận hành | Tập trung quản lý một danh tính kết nối | Quản lý quyền và xác thực của nhiều người |
| Rủi ro chính | Người xem có thể thấy dữ liệu rộng hơn quyền riêng của họ | Người xem thiếu quyền sẽ không truy vấn được |
| Row-level security theo người xem | Không nên giả định hoạt động theo người xem | Có thể hoạt động theo người xem nếu nguồn hỗ trợ |
| Khi chủ sở hữu mất quyền nguồn | Report có thể lỗi hoặc cần chuyển credentials | Ảnh hưởng tùy quyền từng người xem |
| Kiểm thử | Phải kiểm tra dữ liệu report có vượt phạm vi chia sẻ không | Phải kiểm tra từng vai trò và quyền nguồn |

Không có chế độ nào luôn an toàn hơn trong mọi tình huống. Lựa chọn đúng phụ thuộc câu hỏi: dữ liệu được phép chia sẻ cho toàn bộ đối tượng xem report hay cần được giới hạn riêng theo từng danh tính?

## 5. Chọn credentials theo phạm vi chia sẻ

### 5.1. Báo cáo tổng hợp cho lãnh đạo

Ví dụ: dashboard tổng doanh thu theo tháng, sản phẩm và khu vực được chia sẻ cho ban điều hành. Tất cả người xem được phép xem cùng một bộ số liệu tổng hợp.

Có thể dùng Owner's credentials nếu:

- Chủ sở hữu data source được phê duyệt truy cập dữ liệu cần thiết.
- Data source chỉ cung cấp các trường và mức chi tiết được phép chia sẻ.
- Người xem không cần truy cập trực tiếp bảng nguồn.
- Không dựa vào bộ lọc giao diện để che dữ liệu nhạy cảm.
- Có người chịu trách nhiệm duy trì credentials.

Một cách giảm rủi ro là kết nối tới view tổng hợp đã giới hạn cột và grain thay vì cấp credentials của chủ sở hữu có quyền đọc nhiều bảng thô không cần thiết.

### 5.2. Báo cáo cho quản lý từng khu vực

Ví dụ: cùng một report phục vụ quản lý North và South. Mỗi người chỉ được phép xem giao dịch thuộc khu vực mình phụ trách.

Ưu tiên Viewer's credentials khi:

- Tài khoản người xem được cấp quyền nguồn theo khu vực.
- Nguồn có row-level security hoặc view giới hạn theo danh tính.
- Connector chuyển danh tính người xem đúng cách.
- Nhóm có thể quản lý quy trình cấp/thu hồi quyền.

Nếu nguồn không hỗ trợ phân quyền theo người xem qua connector, cần thiết kế một giải pháp bảo mật khác ở tầng nguồn hoặc tách data source đã giới hạn rõ ràng. Không thay thế bằng một filter Region mà người xem có thể thay đổi.

### 5.3. Chia sẻ cho đối tác hoặc khách hàng bên ngoài

Trước khi chia sẻ ra ngoài tổ chức, xác định:

- Dữ liệu nào được phép cung cấp theo hợp đồng.
- Người nhận có được phép truy cập nguồn hay chỉ được xem báo cáo.
- Tài khoản nào được xác thực và quản lý.
- Có thông tin cá nhân, bí mật thương mại hoặc dữ liệu của khách hàng khác không.
- Có cần một view riêng chỉ chứa dữ liệu của đối tác đó không.

Owner's credentials có thể thuận tiện nếu đối tác chỉ cần xem dữ liệu đã được phê duyệt trong report và connector cho phép. Nhưng nếu data source chứa dữ liệu của nhiều đối tác, không dùng filter giao diện để tách dữ liệu. Hãy giới hạn dữ liệu ở nguồn trước khi chia sẻ.

Viewer's credentials phù hợp khi đối tác có danh tính được quản lý và quyền truy cập nguồn riêng. Nếu đối tác không có tài khoản hoặc không được phép vào nguồn, chế độ này có thể không đáp ứng nhu cầu.

### 5.4. Ma trận quyết định nhanh

| Câu hỏi | Nếu câu trả lời là Có | Hướng lựa chọn |
|---|---|---|
| Mọi người xem đều được phép thấy cùng một tập dữ liệu? | Có | Có thể cân nhắc Owner's credentials |
| Người xem phải chịu quyền riêng ở nguồn? | Có | Ưu tiên Viewer's credentials |
| Người xem không có tài khoản hoặc quyền nguồn? | Có | Owner's credentials chỉ khi dữ liệu đã được phê duyệt để chia sẻ |
| Report dùng filter để ẩn dòng nhạy cảm? | Có | Chưa đủ an toàn; cần kiểm soát ở nguồn |
| Nguồn áp dụng row-level security theo người dùng? | Có | Kiểm tra Viewer's credentials và connector hỗ trợ |
| Chủ sở hữu credentials có quyền quá rộng? | Có | Thu hẹp quyền hoặc tạo view phục vụ báo cáo riêng |
| Connector không hỗ trợ chế độ dự định? | Có | Chọn kiến trúc nguồn/connector khác, không giả định chế độ hoạt động |

## 6. Ví dụ thực hành: báo cáo doanh thu theo khu vực

### 6.1. Dữ liệu và chính sách

Một công ty có view reporting.sales_by_region:

| order_id | order_month | region | product | net_sales |
|---|---|---|---|---:|
| O001 | 2026-10 | North | Laptop | 120.000.000 |
| O002 | 2026-10 | South | Laptop | 90.000.000 |
| O003 | 2026-10 | North | Chair | 30.000.000 |
| O004 | 2026-11 | South | Chair | 45.000.000 |
| O005 | 2026-11 | North | Laptop | 150.000.000 |
| O006 | 2026-11 | South | Laptop | 75.000.000 |

Tổng kiểm soát:

- North: **300.000.000 VND**.
- South: **210.000.000 VND**.
- Tổng công ty: **510.000.000 VND**.

Chính sách giả định:

- Ban điều hành được xem tổng công ty.
- Quản lý North chỉ được xem North.
- Quản lý South chỉ được xem South.
- Report dùng chung một cấu trúc biểu đồ.

### 6.2. Kịch bản Owner's credentials

Data source dùng credentials của tài khoản BI Admin có quyền đọc cả North và South. Report được chia sẻ cho ban điều hành.

Kết quả tổng công ty là 510.000.000 VND. Cấu hình này phù hợp với ban điều hành nếu họ được phép xem toàn bộ số liệu.

Nếu chia sẻ cùng report cho quản lý North, họ có thể thấy cả 510.000.000 VND hoặc có khả năng chuyển filter để xem South. Filter mặc định Region = North không đảm bảo dữ liệu South bị bảo vệ.

Nếu cần chia sẻ bằng Owner's credentials cho từng nhóm, phải giới hạn dữ liệu trong view/data source riêng được kiểm soát ở nguồn, ví dụ một data source chỉ chứa North. Không dùng một filter có thể sửa trong report làm ranh giới quyền.

### 6.3. Kịch bản Viewer's credentials

Nguồn áp dụng quyền theo tài khoản:

- BI Admin: được xem North và South.
- North Manager: chỉ được xem North.
- South Manager: chỉ được xem South.

Khi truy vấn bằng Viewer's credentials:

| Người xem | Kết quả nguồn được phép | Net Sales |
|---|---|---:|
| BI Admin | North + South | 510.000.000 |
| North Manager | North | 300.000.000 |
| South Manager | South | 210.000.000 |

Cùng report và cùng measure, kết quả khác nhau vì nguồn áp dụng quyền theo danh tính người xem. Đây là hành vi mong đợi nếu chính sách bảo mật được cấu hình đúng.

### 6.4. Kiểm tra tính nhất quán

Khi kiểm thử, xác minh:

1. BI Admin thấy tổng 510.000.000 VND.
2. North Manager chỉ thấy 300.000.000 VND.
3. South Manager chỉ thấy 210.000.000 VND.
4. North Manager không thể đổi filter để thấy South.
5. South Manager không thể đổi filter để thấy North.
6. Người không có quyền nguồn không thể truy vấn qua Viewer's credentials.
7. Các tổng không bị nhân bản do blend hoặc join.

Nếu một tài khoản thấy dữ liệu ngoài phạm vi, dừng chia sẻ report và sửa chính sách ở nguồn trước khi phát hành.

## 7. Cấu hình credentials trong Looker Studio

Tên menu có thể thay đổi theo giao diện và connector, nhưng quy trình tổng quát như sau.

### 7.1. Mở data source cần cấu hình

1. Mở report trong Looker Studio.
2. Chuyển sang chế độ Edit nếu bạn có quyền.
3. Mở danh sách data sources của report.
4. Chọn data source cần kiểm tra.
5. Mở phần chỉnh sửa kết nối hoặc credentials của data source.

Nếu dùng reusable data source, có thể cần mở và chỉnh sửa nguồn riêng thay vì chỉnh trong report. Đảm bảo đang thay đổi đúng data source mà các biểu đồ sử dụng.

### 7.2. Chọn chế độ credentials

Trong phần **Data credentials** hoặc tùy chọn tương đương:

- Chọn **Owner's credentials** nếu truy vấn cần chạy bằng danh tính chủ sở hữu data source.
- Chọn **Viewer's credentials** nếu mỗi người xem phải truy vấn bằng tài khoản của chính họ.

Làm theo bước xác thực hoặc cấp quyền mà connector yêu cầu. Một số connector có thể không hỗ trợ mọi chế độ; lựa chọn hiển thị và cách cấp quyền phụ thuộc connector, loại nguồn và cấu hình tổ chức.

### 7.3. Chia sẻ report sau khi cấu hình

1. Lưu thay đổi data source.
2. Mở report ở chế độ xem.
3. Chia sẻ report cho đúng nhóm người nhận.
4. Xác nhận vai trò Viewer/Editor.
5. Kiểm tra người nhận có thể mở report.
6. Kiểm tra truy vấn nguồn bằng danh tính đã chọn.
7. Ghi lại chủ sở hữu credentials và người quản lý data source.

Không cấp quyền Editor chỉ để người xem vượt qua lỗi credentials. Quyền chỉnh sửa report và quyền truy cập nguồn là hai vấn đề riêng.

### 7.4. Kiểm tra khi chuyển chủ sở hữu

Nếu chủ sở hữu data source thay đổi:

- Xác định data source nào đang dùng Owner's credentials.
- Xác nhận tài khoản mới có quyền nguồn đúng mức.
- Cập nhật hoặc xác thực lại credentials theo chức năng được cung cấp.
- Kiểm tra các report phụ thuộc reusable data source.
- Chạy thử report trước khi thu hồi tài khoản cũ.

Không giả định việc chuyển quyền sở hữu report sẽ tự động chuyển credentials của mọi data source đi kèm.

## 8. Nhiều data source và blended data

### 8.1. Mỗi data source có thể có credentials riêng

Một report có thể kết hợp:

- BigQuery chứa doanh thu.
- Google Sheets chứa mục tiêu bán hàng.
- Google Analytics chứa lưu lượng truy cập.

Mỗi nguồn có thể dùng chế độ credentials khác nhau tùy connector. Ví dụ BigQuery dùng Viewer's credentials, còn bảng mục tiêu trong Sheets dùng Owner's credentials.

Khi đó, cùng một chart blend có thể truy vấn các nguồn bằng các danh tính khác nhau. Không thể chỉ kiểm tra một nguồn rồi kết luận toàn report đã được bảo vệ đúng.

### 8.2. Rủi ro khi blend

Giả sử dữ liệu doanh thu được giới hạn theo người xem nhưng Google Sheets mục tiêu dùng Owner's credentials và chứa mục tiêu của tất cả khu vực. Blend có thể kết hợp doanh thu North của một người với mục tiêu toàn công ty.

Điều này có thể là chủ ý, nhưng cần xác định rõ. Nếu bảng mục tiêu có thông tin nhạy cảm, phải giới hạn bảng nguồn hoặc quyền truy cập tương ứng.

### 8.3. Checklist cho blended data

- [ ] Liệt kê tất cả data source trong report.
- [ ] Ghi credentials mode của từng nguồn.
- [ ] Xác nhận chủ sở hữu credentials.
- [ ] Kiểm tra quyền người xem trên từng nguồn.
- [ ] Kiểm tra khóa join và grain của blend.
- [ ] Xác nhận một nguồn không mở rộng phạm vi dữ liệu ngoài ý muốn.
- [ ] Chạy thử bằng tài khoản của từng nhóm người xem.

## 9. Credentials không thay thế freshness và bảo mật nguồn

### 9.1. Credentials khác data freshness

Credentials quyết định danh tính dùng để truy vấn nguồn. Data freshness quyết định thời gian Looker Studio có thể tái sử dụng kết quả đã lưu trong bộ nhớ đệm trước khi truy vấn lại.

Một report có Owner's credentials vẫn có thể hiển thị dữ liệu cũ nếu freshness/caching được cấu hình như vậy. Một report dùng Viewer's credentials cũng không mặc nhiên có dữ liệu mới hơn.

Khi kiểm tra số liệu, cần xem cả:

- Danh tính truy vấn.
- Quyền đọc nguồn.
- Cấu hình data freshness.
- Thời điểm dữ liệu nguồn được cập nhật.

### 9.2. Credentials không phải cơ chế che cột

Nếu data source cho phép đọc một cột nhạy cảm, việc ẩn cột khỏi biểu đồ không có nghĩa người dùng không thể truy cập giá trị đó trong các nội dung hoặc thao tác khác mà họ được phép thực hiện.

Chỉ đưa vào data source các trường cần thiết. Dùng view, authorized view, policy tags, row-level access hoặc cơ chế kiểm soát tương ứng ở nguồn khi cần bảo vệ dữ liệu.

### 9.3. Service account credentials

Một số connector hoặc cấu hình Looker Studio có thể cung cấp lựa chọn credentials bằng service account. Đây là danh tính kỹ thuật do tổ chức quản lý, khác với tài khoản cá nhân của chủ sở hữu và người xem.

Chỉ dùng khi connector, phiên bản và chính sách tổ chức hỗ trợ. Service account cần quyền tối thiểu, chủ sở hữu vận hành rõ ràng, quy trình xoay vòng khóa/token và kiểm thử phạm vi truy cập. Không giả định mọi connector đều có tùy chọn này.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Viewer mở report nhưng không có quyền đọc nguồn | Data source dùng Viewer's credentials và viewer chưa được cấp quyền nguồn | Cấp quyền nguồn đúng mức hoặc chọn chế độ credentials phù hợp với chính sách chia sẻ |
| Report dùng Owner's credentials nhưng bị lỗi | Chủ sở hữu mất quyền, token hết hiệu lực hoặc connector yêu cầu xác thực lại | Kiểm tra danh tính chủ sở hữu và xác thực lại |
| Quản lý North nhìn thấy South | Owner's credentials dùng quyền toàn công ty; filter report không phải bảo mật | Chuyển sang kiểm soát theo người xem ở nguồn hoặc data source giới hạn |
| Hai người xem cùng report thấy kết quả khác nhau | Viewer's credentials và quyền nguồn khác nhau | Xác minh đây có phải hành vi dự kiến theo chính sách |
| Người xem bị yêu cầu đăng nhập liên tục | Sai tài khoản Google, quyền OAuth hoặc session không phù hợp | Đăng nhập đúng tài khoản, kiểm tra quyền và connector |
| Một biểu đồ blend lỗi dù nguồn khác vẫn chạy | Một data source trong blend thiếu credentials hoặc quyền | Kiểm tra credentials và quyền của từng nguồn |
| Report không cập nhật dữ liệu mới | Data freshness/caching hoặc nguồn chưa refresh | Kiểm tra freshness và lịch cập nhật nguồn |
| Đổi owner report nhưng dữ liệu vẫn lỗi | Credentials của data source chưa được chuyển/xác thực | Kiểm tra riêng chủ sở hữu data source |
| Người xem sửa filter để thấy dữ liệu khác | Dùng filter giao diện như biện pháp bảo mật | Đưa giới hạn dữ liệu vào nguồn |
| Viewer credentials hoạt động nhưng vẫn thấy mọi khu vực | Tài khoản viewer có quyền đọc toàn bộ nguồn | Thu hẹp quyền hoặc cấu hình row-level security tại nguồn |

### 10.1. Trình tự chẩn đoán

1. Xác nhận người dùng có quyền mở report hay không.
2. Xác định data source và credentials mode của biểu đồ lỗi.
3. Xác định danh tính thực tế được dùng để truy vấn.
4. Kiểm tra quyền của danh tính đó ở nguồn.
5. Kiểm tra connector có hỗ trợ credentials mode đang chọn không.
6. Nếu có blend, kiểm tra từng data source.
7. Kiểm tra data freshness và trạng thái nguồn.
8. Kiểm thử lại bằng tài khoản đại diện cho người dùng gặp lỗi.

## 11. Quy trình lựa chọn và nghiệm thu

### 11.1. Trước khi chọn

1. Liệt kê đối tượng nhận report: nội bộ, đối tác hay công chúng.
2. Xác định dữ liệu họ được phép xem.
3. Xác định họ có tài khoản và quyền truy cập nguồn không.
4. Xác định nguồn có row-level security hoặc chính sách theo danh tính không.
5. Xác định connector hỗ trợ Owner's credentials, Viewer's credentials hay lựa chọn khác.
6. Xác định ai chịu trách nhiệm duy trì credentials.

### 11.2. Sau khi cấu hình

1. Kiểm tra từng data source trong report.
2. Ghi nhận credentials mode và chủ sở hữu.
3. Chia sẻ report cho một tài khoản thử nghiệm.
4. Mở report bằng tài khoản có quyền nguồn.
5. Mở report bằng tài khoản không có quyền nguồn nếu đang thử Owner's credentials.
6. Với Viewer's credentials, thử tài khoản có quyền khác nhau.
7. Thử thay đổi filter và điều khiển trên report.
8. Kiểm tra blended data, export và nội dung hiển thị.
9. Đối chiếu kết quả với phạm vi được phép.
10. Ghi lại kết quả và người chịu trách nhiệm.

### 11.3. Checklist nghiệm thu

**Phạm vi chia sẻ**

- [ ] Đã phân biệt quyền Viewer/Editor của report với quyền đọc nguồn.
- [ ] Đã xác định nhóm người xem và dữ liệu họ được phép thấy.
- [ ] Đã xác định đúng chủ sở hữu credentials của từng data source.

**Cấu hình nguồn**

- [ ] Connector hỗ trợ chế độ credentials đã chọn.
- [ ] Owner's credentials có quyền tối thiểu cần thiết.
- [ ] Viewer's credentials được thử với tài khoản người xem thực tế.
- [ ] Row-level security được thực thi tại nguồn khi cần.
- [ ] Không dùng filter giao diện để bảo vệ dữ liệu nhạy cảm.

**Kiểm thử report**

- [ ] Người nhận mở được report.
- [ ] Mỗi data source truy vấn thành công.
- [ ] Blended data được kiểm tra theo từng nguồn và khóa join.
- [ ] Không có người xem nào thấy dữ liệu ngoài phạm vi.
- [ ] Data freshness phù hợp với yêu cầu cập nhật.
- [ ] Có người chịu trách nhiệm khi credentials hết hiệu lực hoặc chủ sở hữu thay đổi.

## 12. Bài tập thực hành

Dùng dữ liệu doanh thu ở mục 6. Công ty có ba nhóm người xem:

- Ban điều hành: được xem North và South.
- Quản lý North: chỉ được xem North.
- Quản lý South: chỉ được xem South.

Tổng dữ liệu là North 300.000.000 VND, South 210.000.000 VND, toàn công ty 510.000.000 VND. Giả định nguồn có thể áp dụng row-level security theo danh tính nếu người xem truy cập bằng credentials của chính họ.

### Bài 1 — Phân biệt hai lớp quyền

Một người được chia sẻ report với quyền Viewer nhưng không có quyền đọc bảng BigQuery. Giải thích điều gì xảy ra khi data source dùng Owner's credentials và khi dùng Viewer's credentials.

### Bài 2 — Chọn cho ban điều hành

Ban điều hành cần xem tổng doanh thu toàn công ty, không cần mở BigQuery. Chọn chế độ credentials phù hợp và nêu các điều kiện bảo vệ dữ liệu.

### Bài 3 — Chọn cho quản lý khu vực

Quản lý North và South dùng chung một report nhưng chỉ được xem dữ liệu khu vực của mình. Chọn chế độ credentials và nêu cấu hình cần có ở nguồn.

### Bài 4 — Phát hiện filter giả bảo mật

Một report dùng Owner's credentials của BI Admin có quyền toàn công ty. Report đặt filter mặc định Region = North cho quản lý North.

1. Vì sao cấu hình này không đủ an toàn?
2. Người xem có thể gặp rủi ro gì?
3. Nêu hai cách thiết kế lại ranh giới dữ liệu.

### Bài 5 — Chẩn đoán lỗi xác thực

Một người xem report bằng Viewer's credentials và gặp thông báo không đủ quyền. Nêu ít nhất bốn kiểm tra trước khi thay đổi chế độ credentials.

### Bài 6 — Kiểm tra blended data

Report blend BigQuery doanh thu và Google Sheets mục tiêu. BigQuery dùng Viewer's credentials, Sheets dùng Owner's credentials.

1. Có những danh tính nào được dùng?
2. Vì sao cần kiểm tra phạm vi dữ liệu của Sheets?
3. Nêu ba kiểm thử cho blend.

### Bài 7 — Chủ sở hữu rời tổ chức

Data source dùng Owner's credentials của một nhân viên đã rời công ty. Report bắt đầu lỗi truy vấn.

1. Nguyên nhân có thể là gì?
2. Ai cần được chỉ định làm chủ sở hữu mới?
3. Nêu các bước chuyển credentials và nghiệm thu.

### Bài 8 — Lập checklist phát hành

Một dashboard được chia sẻ cho đối tác bên ngoài. Đề xuất checklist trước khi phát hành, bao gồm credentials, dữ liệu nhạy cảm, quyền nguồn, filter, export và tài khoản thử nghiệm.

## 13. Gợi ý tự đối chiếu

### Bài 1

- Với Owner's credentials, truy vấn dùng danh tính chủ sở hữu data source. Người xem có thể xem dữ liệu được report trình bày nếu connector và chia sẻ hỗ trợ, dù họ không có quyền BigQuery trực tiếp.
- Với Viewer's credentials, người xem cần xác thực và có quyền nguồn. Không có quyền thì truy vấn có thể bị từ chối.

### Bài 2

Có thể chọn Owner's credentials vì ban điều hành được phép xem cùng một tập dữ liệu toàn công ty và không cần truy cập trực tiếp BigQuery. Điều kiện:

- Chủ sở hữu credentials được phê duyệt quyền đọc nguồn.
- Data source chỉ chứa trường và mức chi tiết được phép chia sẻ.
- Report không dựa vào filter giao diện để che dữ liệu.
- Có kiểm thử tài khoản Viewer và người chịu trách nhiệm duy trì credentials.

### Bài 3

Ưu tiên Viewer's credentials nếu connector và nguồn hỗ trợ row-level security theo danh tính. Cấp quyền để North Manager chỉ đọc North và South Manager chỉ đọc South. Kiểm thử từng tài khoản, bao gồm thử thay đổi filter để xác nhận người xem không thể truy cập khu vực khác.

### Bài 4

- Filter mặc định chỉ là điều khiển giao diện, không phải ranh giới bảo mật.
- Người xem có thể thay đổi filter hoặc thấy dữ liệu từ chart/field khác nếu report cho phép.
- Hai hướng thiết kế: dùng Viewer's credentials với row-level security tại nguồn; hoặc tạo data source/view riêng đã giới hạn North ở tầng nguồn và chỉ chia sẻ nguồn đó cho quản lý North.

### Bài 5

Kiểm tra:

1. Người xem đã đăng nhập đúng tài khoản chưa?
2. Tài khoản có được connector hỗ trợ không?
3. Người xem có quyền đọc đúng bảng/view không?
4. Quyền dataset/project hoặc chia sẻ Google Sheets đã được cấp chưa?
5. OAuth/session có cần xác thực lại không?
6. Data source có đang dùng đúng credentials mode không?

Chỉ chuyển sang Owner's credentials nếu chính sách cho phép người đó xem dữ liệu được trình bày qua report.

### Bài 6

- BigQuery truy vấn bằng danh tính từng viewer.
- Google Sheets truy vấn bằng credentials của chủ sở hữu nguồn Sheets.
- Sheets có thể chứa mục tiêu của các khu vực khác; phải xác nhận dữ liệu đó có được phép xuất hiện trong blend hay không.

Kiểm thử:

1. Người xem không có quyền BigQuery phải nhận hành vi từ chối phù hợp.
2. Viewer North chỉ thấy doanh thu North; kiểm tra mục tiêu trong Sheets không làm lộ dữ liệu ngoài phạm vi.
3. Kiểm tra join key, grain và tổng sau blend bằng tài khoản đại diện.

### Bài 7

- Credentials của chủ sở hữu có thể bị thu hồi hoặc không còn hợp lệ khi tài khoản rời tổ chức.
- Chỉ định một tài khoản hoặc nhóm vận hành được tổ chức phê duyệt, có trách nhiệm duy trì nguồn và quyền tối thiểu.
- Xác nhận quyền nguồn, cập nhật/xác thực credentials, kiểm tra reusable data source phụ thuộc, mở report bằng tài khoản thử nghiệm và đối soát số liệu trước khi thu hồi quyền cũ.

### Bài 8

Checklist cần có:

- Xác nhận đối tác và dữ liệu được phép chia sẻ.
- Xác định Owner's hay Viewer's credentials theo khả năng xác thực của đối tác.
- Giới hạn bảng/view và cột ở nguồn.
- Kiểm tra dữ liệu cá nhân, bí mật thương mại và dữ liệu khách hàng khác.
- Kiểm tra filter không được dùng làm cơ chế bảo mật.
- Xem xét export/download và các cách người xem có thể lấy dữ liệu từ report.
- Thử bằng tài khoản đối tác hoặc tài khoản có quyền tương đương.
- Kiểm tra mọi data source và blended data.
- Ghi nhận người sở hữu credentials và quy trình xử lý khi quyền thay đổi.

**Ghi nhớ:** Owner's credentials dùng danh tính chủ sở hữu data source; Viewer's credentials dùng danh tính của từng người xem. Quyền xem report không đồng nghĩa quyền đọc nguồn. Hãy chọn theo phạm vi dữ liệu được phép chia sẻ, thực thi bảo mật tại nguồn, kiểm tra tất cả data source và thử bằng tài khoản đại diện trước khi phát hành.

