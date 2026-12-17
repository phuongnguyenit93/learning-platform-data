# Đánh giá quyền truy cập, hạn mức và điều kiện sử dụng dữ liệu

## 1. Vì sao phải đánh giá nguồn trước khi xây báo cáo?

Trong dự án **Business Intelligence (BI)**, một nguồn có dữ liệu đúng nhu cầu chưa chắc đã **được phép truy cập**, **được phép dùng cho mục đích báo cáo** hoặc **đủ năng lực cung cấp dữ liệu đúng hạn**. Nếu bỏ qua ba câu hỏi này, dashboard có thể chạy tốt trên dữ liệu thử nhưng thất bại khi đưa vào vận hành: tài khoản bị từ chối, API hết hạn mức, chi phí tăng bất ngờ hoặc dữ liệu không được phép chia sẻ với người xem.

Ví dụ, nhóm bán hàng muốn tổng hợp doanh số và tỷ lệ giao hàng đúng hẹn từ một nền tảng thương mại điện tử. Nhóm BI tìm được API chứa đơn hàng, số điện thoại khách và trạng thái giao vận. Trước khi chọn Power BI, Tableau, Looker hay Excel, cần xác minh:

- **Quyền truy cập:** ai cấp quyền đọc, tài khoản nào dùng được API, có chỉ được xem dữ liệu của một chi nhánh hay không?
- **Hạn mức sử dụng:** API cho bao nhiêu yêu cầu mỗi phút/ngày; lấy 90 ngày dữ liệu lịch sử có khả thi không?
- **Điều kiện sử dụng:** hợp đồng và chính sách nguồn cho phép lưu bản sao, kết hợp dữ liệu, xuất báo cáo hoặc chia sẻ ra bên ngoài đến đâu?
- **Điều kiện vận hành:** dữ liệu được cập nhật khi nào, cách xử lý lỗi/chậm và chi phí vượt hạn mức ra sao?

Đây là nội dung của chương **Nguồn dữ liệu**, trong module `BUSINESS_INTELLIGENCE`: xây hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, mô hình dữ liệu, bảng tính, dashboard, kiểm tra số liệu và tổ chức cập nhật. Bài này tập trung **đánh giá khả năng sử dụng nguồn trước khi kết nối và vận hành**.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **quyền kỹ thuật**, **quyền sử dụng theo nghiệp vụ/hợp đồng** và **quyền phân phối đầu ra**.
2. Lập ma trận đối tượng – dữ liệu – thao tác để xác định quyền truy cập tối thiểu cần xin.
3. Tính số lượt gọi API, dung lượng, tần suất cập nhật, nhu cầu nạp lịch sử và mức dự phòng hạn mức.
4. Xác định những điều khoản cần xác minh về mục đích sử dụng, lưu trữ, bảo mật, chia sẻ, thời hạn và xóa dữ liệu.
5. Lập hồ sơ đánh giá nguồn và đưa ra quyết định **dùng được, dùng có điều kiện hay chưa được dùng** dựa trên bằng chứng.

## 2. Ba lớp kiểm tra: có thể truy cập, được phép sử dụng, đủ năng lực

| Lớp đánh giá | Câu hỏi trọng tâm | Bằng chứng cần có | Ví dụ rủi ro |
|---|---|---|---|
| **Quyền truy cập kỹ thuật** | Tài khoản/ứng dụng có được quyền đọc đúng dữ liệu cần thiết không? | Vai trò, phạm vi quyền, tài khoản dịch vụ, kiểm thử truy cập được phép. | Chỉ được xem dữ liệu một cửa hàng nhưng dashboard cần toàn vùng. |
| **Quyền sử dụng dữ liệu** | Tổ chức có quyền dùng, sao chép, biến đổi và chia sẻ dữ liệu cho mục đích BI đã nêu không? | Quy định của chủ dữ liệu, hợp đồng/giấy phép, điều khoản dịch vụ, phê duyệt liên quan. | API cho xem trên ứng dụng nhưng điều khoản hạn chế trích xuất hoặc phân phối lại. |
| **Hạn mức và năng lực vận hành** | Lấy đủ dữ liệu vào đúng thời hạn có khả thi không? | Tài liệu API/nguồn, thống kê dung lượng, kết quả thử tải hợp lệ, lịch làm mới, dự toán chi phí. | Lấy dữ liệu mới mỗi ngày thì đủ quota, nhưng tải lịch sử 90 ngày không đủ. |

**Đăng nhập thành công không đồng nghĩa được quyền sử dụng dữ liệu vào mọi mục đích.** Tương tự, một văn bản cho phép khai thác báo cáo không đồng nghĩa tài khoản đang có đủ phạm vi để truy xuất dữ liệu nguồn. Cần kiểm tra cả ba lớp độc lập rồi mới kết luận.

Một nguồn được phép đọc nhưng không được lưu ngoài hệ thống có thể chỉ đáp ứng **truy vấn trực tiếp trong phạm vi cho phép**, không đáp ứng nhu cầu tạo kho dữ liệu độc lập. Ngược lại, nguồn có thể cho phép sao chép nhưng quá chậm để cấp số liệu vào 8 giờ sáng mỗi ngày. Khi đó phải điều chỉnh thiết kế hoặc chọn nguồn khác.

## 3. Xác định nhu cầu tối thiểu trước khi xin quyền

Yêu cầu “cần quyền API đơn hàng” còn quá rộng. Nhóm BI nên viết rõ **câu hỏi quyết định → chỉ số → trường dữ liệu → đối tượng → kỳ lịch sử → tần suất → người nhận**.

Ví dụ, trưởng vùng cần theo dõi **doanh thu thuần theo cửa hàng/ngày** để chọn cửa hàng phải rà soát vào mỗi sáng. Định nghĩa doanh thu cần được phê duyệt riêng, nhưng yêu cầu truy cập nguồn sơ bộ có thể là:

| Thành phần | Phạm vi tối thiểu trong ví dụ |
|---|---|
| Mục đích | Tính doanh thu thuần đã xác nhận theo cửa hàng/ngày để phục vụ họp vận hành. |
| Dữ liệu cần lấy | Mã đơn, mã cửa hàng, ngày sự kiện, trạng thái đơn, giá trị sau chiết khấu, điều chỉnh hoàn/hủy liên quan, khóa chống trùng. |
| Dữ liệu chưa cần | Tên, số điện thoại, địa chỉ giao hàng, nội dung trao đổi cá nhân nếu không phục vụ phép tính. |
| Lịch sử ban đầu | 90 ngày để đối chiếu xu hướng, nếu nguồn và quyền cho phép. |
| Cập nhật | Mỗi 6 giờ; dữ liệu mới cần sẵn sàng trước giờ họp. |
| Người truy cập đầu ra | Trưởng vùng chỉ xem phạm vi cửa hàng được phân công; ban điều hành có thể xem số tổng hợp nếu được duyệt. |
| Sản phẩm đầu ra | Bảng dữ liệu đã kiểm tra và dashboard có dấu thời gian cập nhật. |

Không nên thu thập **mọi cột** chỉ vì API có sẵn. Giảm phạm vi trường giúp giảm rủi ro, chi phí, dung lượng và độ phức tạp bảo vệ dữ liệu. Tuy nhiên vẫn cần các khóa và trạng thái cần thiết để **khử trùng, đối soát và tính lại chỉ số**; tối thiểu không đồng nghĩa thiếu căn cứ kiểm chứng.

### 3.1. Phân loại dữ liệu trước khi thiết kế phân quyền

Cách phân loại cụ thể phải theo chính sách tổ chức; có thể dùng khung nhận diện ban đầu:

| Nhóm dữ liệu | Ví dụ | Câu hỏi kiểm soát |
|---|---|---|
| Công khai theo giấy phép | Số liệu kinh tế được công bố, bảng tỷ giá có điều kiện sử dụng | Có giới hạn tái sử dụng, ghi nguồn hoặc chia sẻ thương mại không? |
| Nội bộ | Sản lượng theo cửa hàng, kế hoạch vận hành | Nhóm nào được xem và xuất bản ra ngoài không? |
| Thông tin kinh doanh hạn chế | Giá mua, biên lợi nhuận chi tiết, điều khoản với đối tác | Có cần tách theo phòng ban/đối tác, hạn chế xuất và lưu vết không? |
| Dữ liệu liên quan cá nhân | Email, số điện thoại, địa chỉ, định danh khách hàng hoặc nhân viên | Có thật cần dữ liệu ở cấp người không? Mục đích, quyền truy cập, lưu trữ và xóa thế nào? |
| Thông tin truy cập/bí mật hệ thống | API token, khóa bí mật, mật khẩu, chuỗi kết nối | Có thể lưu trong hệ quản lý bí mật, xoay vòng và không đưa vào nhật ký hay dashboard không? |

**Dữ liệu tổng hợp không tự động hết nhạy cảm.** Một báo cáo chỉ có “doanh số nhóm khách hàng” vẫn có thể làm lộ thông tin nếu một nhóm lọc còn đúng một cá nhân. Khi thiết kế các chiều phân tích, cần xem khả năng **suy ngược danh tính** và áp dụng quy tắc tổng hợp, phân quyền hoặc hạn chế hiển thị phù hợp.

## 4. Quyền truy cập: ai được làm gì với nguồn nào?

### 4.1. Các thao tác có thể cần quyền khác nhau

| Thao tác | Ví dụ | Quyền cần xác minh |
|---|---|---|
| **Xem/đọc** | Truy vấn bảng đơn hàng hoặc gọi API danh sách đơn | Đúng tài nguyên, cột, dòng, cửa hàng, thời gian và môi trường được phép. |
| **Xuất dữ liệu** | Tải CSV, xuất hàng loạt hoặc tạo extract | Quyền export/bulk download; giới hạn trường, số dòng và nơi lưu. |
| **Lưu bản sao** | Nạp dữ liệu vào kho phân tích của tổ chức | Quyền lưu trữ, vị trí lưu, thời hạn giữ, biện pháp bảo vệ. |
| **Biến đổi/kết hợp** | Join đơn hàng với danh mục cửa hàng hoặc chi phí | Quyền xử lý, mục đích kết hợp, dữ liệu đối tác có điều khoản riêng hay không. |
| **Công bố/chia sẻ** | Hiển thị báo cáo cho quản lý, gửi Excel cho đối tác | Quyền cho nhóm nhận cụ thể, khả năng phân phối lại và tải xuống. |
| **Ghi/sửa** | Cập nhật trạng thái đơn hoặc thay đổi cấu hình nguồn | Thường **không cần** cho hệ thống báo cáo chỉ đọc; phải chứng minh nếu xin. |

Một token có scope `read:orders` vẫn có thể **quá rộng** nếu cho phép tải thông tin cá nhân mọi khách hàng; trong trường hợp đó phải xem khả năng cấp quyền đến mức đối tượng hoặc trường, hoặc thực hiện lọc/ẩn thông tin ở tầng trung gian được kiểm soát. Nếu nguồn không hỗ trợ phân quyền cột/dòng, cần mô tả rõ điểm bù trừ bảo vệ dữ liệu và người phê duyệt trước khi kết nối.

### 4.2. Ma trận quyền theo vai trò

Đây là mô hình **giả định** cho dự án có dữ liệu đơn hàng:

| Vai trò | Đọc nguồn đơn hàng | Xem dữ liệu tổng hợp | Xem chi tiết đơn | Xuất dữ liệu | Quản trị quyền |
|---|---|---|---|---|---|
| Tài khoản dịch vụ nạp dữ liệu | Chỉ đọc tập trường/phạm vi được duyệt | Không nhất thiết | Có khóa kỹ thuật tối thiểu nếu cần đối soát | Chỉ ghi vào kho đích được duyệt | Không |
| Nhân viên BI được phân công | Đọc kho phân tích theo nhiệm vụ | Có | Chỉ khi có nhu cầu đối soát được duyệt | Theo chính sách, có ghi nhận | Không tự cấp quyền |
| Trưởng vùng | Không truy cập trực tiếp API | Có, trong vùng phụ trách | Nếu được duyệt và đã che thông tin không cần | Có thể hạn chế theo loại báo cáo | Không |
| Ban điều hành | Không cần truy cập trực tiếp API | Có, theo phạm vi phê duyệt | Thường không cần | Theo chính sách phân phối | Không |
| Quản trị nguồn/dữ liệu | Theo trách nhiệm vận hành | Theo chính sách | Chỉ để kiểm tra hợp lệ | Theo nhiệm vụ | Cấp/thu hồi trong thẩm quyền |

Quyền được áp dụng theo **nhu cầu công việc** và nguyên tắc **ít quyền cần thiết nhất** (*least privilege*). Ma trận này là điểm xuất phát để thảo luận, không thay thế chính sách phân quyền cụ thể của tổ chức.

### 4.3. Tài khoản và thông tin xác thực

Khi kết nối nguồn:

1. Xác định **chủ sở hữu tài khoản kỹ thuật** và người duyệt quyền; dùng tài khoản dịch vụ hoặc cơ chế truy cập ứng dụng được hỗ trợ nếu phù hợp.
2. Chỉ cấp scope **đọc**, đúng môi trường và tập dữ liệu; tránh dùng tài khoản quản trị có toàn quyền hoặc tài khoản cá nhân của nhân viên nghỉ việc có thể bị ngắt.
3. Lưu khóa/token trong **hệ quản lý bí mật** được phép, không đặt trong mã nguồn, bảng Excel chia sẻ, tham số URL hoặc log.
4. Ghi cách **gia hạn, xoay vòng, thu hồi và kiểm tra hết hạn**; xác định người chịu trách nhiệm khi xác thực hỏng.
5. Tách quyền **truy cập nguồn** với quyền **xem dữ liệu sau khi đưa vào kho và dashboard**. Phân quyền theo hàng (RLS) ở giao diện không bù cho quyền nguồn và quyền xuất dữ liệu quá rộng.
6. Kiểm thử truy cập bằng tài khoản đúng vai trò; chỉ thực hiện kiểm thử trong phạm vi được cấp phép.

Đối với OAuth, cần hiểu thời hạn access token/refresh token, scope được chấp thuận và chính sách thu hồi; đối với cơ sở dữ liệu, cần xem quyền schema/table/view, network allowlist, kết nối mã hóa và giới hạn truy vấn. Cơ chế cụ thể tùy nguồn, không nên tự áp dụng một mẫu tài khoản cho mọi hệ thống.

## 5. Điều kiện sử dụng dữ liệu: quyền kỹ thuật không thay thế giấy phép

Nguồn có thể cung cấp API và khóa truy cập nhưng vẫn đặt điều kiện về **mục đích**, **sao chép**, **tái phân phối**, **lưu trữ** và **kết hợp với dữ liệu khác**. Trước khi tích hợp, nhóm BI cần làm việc với chủ dữ liệu và bộ phận phụ trách hợp đồng/chính sách của tổ chức để làm rõ các điểm sau.

| Nội dung cần xác nhận | Ví dụ câu hỏi | Quyết định thiết kế bị ảnh hưởng |
|---|---|---|
| **Chủ sở hữu và quyền cấp phép** | Ai có quyền cho phép dùng nguồn này? Nhà cung cấp có quyền cho phép dữ liệu bên thứ ba không? | Có được kết nối và dùng cho BI không? |
| **Mục đích được phép** | Chỉ phục vụ vận hành nội bộ hay có thể dùng cho phân tích thương mại, đào tạo mô hình, quảng cáo? | Phạm vi báo cáo, người dùng và mục đích xử lý. |
| **Sao chép và lưu trữ** | Được giữ bản sao tại kho nội bộ không? Giữ bao lâu? | Import/ETL so với live connection; quy tắc retention. |
| **Biến đổi/kết hợp** | Có được nối với dữ liệu CRM, thanh toán, dữ liệu đối tác khác không? | Mô hình dữ liệu và khả năng phân tích chéo. |
| **Chia sẻ/tái phân phối** | Được cho công ty thành viên, nhà thầu hoặc khách hàng xem không? Có được gửi file xuất không? | Phân quyền, xuất dữ liệu, embedded dashboard. |
| **Vị trí và phương thức xử lý** | Có hạn chế nơi lưu hoặc nhà cung cấp hạ tầng không? | Lựa chọn kho dữ liệu và dịch vụ cloud. |
| **Bảo mật và dữ liệu cá nhân** | Phải tối thiểu hóa, che trường, ghi log hay hạn chế lưu định danh thế nào? | Quyền cột/dòng, masking, xóa và kiểm soát truy cập. |
| **Lưu giữ/xóa** | Khi hết hợp đồng, hết mục đích hoặc có yêu cầu hợp lệ thì xử lý bản sao, bản sao lưu ra sao? | Lifecycle và quy trình xóa/thu hồi. |
| **Ghi nguồn/giấy phép** | Báo cáo có phải hiển thị xuất xứ, ngày cập nhật hoặc cảnh báo giới hạn sử dụng không? | Metadata hiển thị và tài liệu đi kèm. |
| **Thay đổi điều khoản** | Nhà cung cấp thông báo thay đổi API, chính sách giá hoặc quyền dùng bằng cách nào? | Cơ chế giám sát hợp đồng và kế hoạch chuyển đổi. |

**Không suy đoán rằng dữ liệu “có trên Internet” hoặc “đã trả phí truy cập” thì được tự do thu thập và phân phối.** Đọc đầy đủ điều khoản áp dụng và xác minh bằng kênh có thẩm quyền; nếu chưa rõ, đánh dấu yêu cầu **chờ xác nhận** thay vì tự coi là được phép.

### 5.1. Phân biệt mục đích sử dụng dữ liệu nguồn và sản phẩm đầu ra

Một API được cấp để phục vụ hệ thống chăm sóc khách hàng không đương nhiên được dùng để tạo hồ sơ khách hàng cho mục đích marketing. Tương tự, dữ liệu chi tiết được phép đưa vào kho BI nội bộ không đương nhiên được xuất thành file cho đối tác.

Cần mô tả **dòng di chuyển dữ liệu**:

```mermaid
flowchart LR
    A["Nguồn và chủ dữ liệu"] --> B["Kết nối đã cấp quyền"]
    B --> C["Vùng nạp được bảo vệ"]
    C --> D["Biến đổi, kiểm tra, tối thiểu hóa"]
    D --> E["Kho số liệu/metric được duyệt"]
    E --> F["Dashboard hoặc báo cáo"]
    F --> G["Người dùng đúng phạm vi"]
    H["Quyền sử dụng & hạn lưu"] -.-> B
    H -.-> C
    H -.-> E
    H -.-> F
```

Ở **mỗi điểm**, ghi rõ người truy cập được, vị trí lưu và thời hạn tồn tại. Có thể cho phép tầng nạp giữ định danh kỹ thuật tạm thời để khử trùng, trong khi tầng báo cáo chỉ xuất số tổng hợp. Quyền truy cập ở tầng cuối không tự kiểm soát được bản sao ở tầng đầu; cần thiết kế đầy đủ vòng đời.

### 5.2. Đánh giá rủi ro sử dụng sai mục đích

Đặt câu hỏi thực tế:

- Mục đích này có phù hợp với thỏa thuận hoặc cơ sở xử lý dữ liệu của tổ chức không?
- Có cần tên/số điện thoại cá nhân để tính KPI, hay chỉ cần mã đơn và mã cửa hàng?
- Có thể báo cáo đủ giá trị bằng cách tổng hợp hoặc khử nhận dạng theo phương pháp được duyệt không?
- Bộ lọc chi tiết có thể làm lộ một cá nhân hoặc bí mật kinh doanh không?
- Ai có thể xuất, gửi email, sao chép hoặc gắn dashboard vào ứng dụng khác?
- Khi quyền được thu hồi, đã xác định cách dừng nạp, vô hiệu hóa quyền xem và xử lý bản sao chưa?

Các yêu cầu pháp lý và hợp đồng phụ thuộc loại dữ liệu, nơi hoạt động và thỏa thuận cụ thể. Trong dự án thật, cần lấy ý kiến các bộ phận có thẩm quyền thay vì khẳng định quyền sử dụng chỉ từ khả năng kỹ thuật.

## 6. Hạn mức: không chỉ là số lần gọi API

Một nguồn có thể áp dụng đồng thời nhiều hạn chế. Khi đánh giá, ghi rõ **giá trị, đơn vị, cửa sổ thời gian, phạm vi chia sẻ quota và cách xử lý vượt hạn mức**.

| Loại giới hạn | Biểu hiện thường gặp | Câu hỏi kiểm tra |
|---|---|---|
| Yêu cầu mỗi giây/phút | `60 requests/minute`; phản hồi lỗi `429` khi vượt | Giới hạn trên một token, ứng dụng, tài khoản hay toàn tổ chức? |
| Tổng yêu cầu theo ngày/tháng | `1.200 requests/day` | Cửa sổ reset theo giờ nào? Các tác vụ khác có dùng chung quota không? |
| Số dòng/trang | Tối đa `250 records/page` | Có phân trang ổn định và cách tiếp tục từ trang cuối không? |
| Giới hạn lọc và truy vấn | Chỉ tra cứu tối đa 30 ngày/lần, giới hạn độ dài truy vấn | Có lấy được lịch sử cần dùng không? Có cần chia kỳ? |
| Kết nối song song | Tối đa vài job hoặc kết nối tại một thời điểm | Dashboard và ETL có tranh chấp kết nối không? |
| Thời gian thực thi | Timeout mỗi truy vấn; giới hạn thời gian job | Cần chia nhỏ khoảng ngày hoặc xử lý bất đồng bộ không? |
| Dung lượng trả về/tải xuống | Giới hạn MB trên mỗi phản hồi, file hoặc tháng | Có đủ cho bảng chi tiết không? |
| Hạn mức tính toán và chi phí | Credits, bytes scanned, số refresh, egress | Nạp/refresh có nằm trong ngân sách và cơ chế cảnh báo chi phí không? |
| Độ trễ phát hành dữ liệu | Nguồn chỉ hoàn tất số liệu vào sáng hôm sau | Dashboard có được coi là đúng hạn để quyết định không? |
| Hạn sử dụng token/đường truyền | Token hết hạn; phiên truy cập giới hạn | Có cơ chế gia hạn an toàn và xử lý đứt kết nối không? |

Với **cơ sở dữ liệu**, hạn mức có thể là kết nối, thời gian truy vấn, tải lên hệ giao dịch, quyền trên view hoặc chi phí quét dữ liệu. Với **tệp Excel/CSV**, cần xem số lượng tệp, kích thước, lịch nhận, cách xác nhận phiên bản, quyền mở và khả năng cập nhật lại. Với **SaaS API**, phải xem đồng thời rate limit, quota kỳ, số trang, phạm vi lịch sử và chính sách gọi lại.

### 6.1. Đo tải theo tác vụ thực tế

Ước tính sơ bộ cho nguồn API phân trang:

```text
Số trang cần lấy = CEILING(Số bản ghi cần lấy / Số bản ghi tối đa mỗi trang)
Lượt gọi/ngày = SUM(lượt gọi của tất cả đợt cập nhật trong ngày)
Tải có dự phòng = Lượt gọi dự kiến × (1 + tỷ lệ dự phòng)
Phần quota còn lại = Quota ngày - Lượt gọi đã dùng bởi tác vụ khác - Lượt gọi BI
```

Công thức trên là **mức tối thiểu cho các lời gọi lấy dữ liệu** khi mỗi trang cần một yêu cầu và không có giới hạn khác. Thực tế có thể phát sinh thêm lời gọi để lấy token, kiểm tra trạng thái job, metadata, tải tệp, xác minh phân trang, xử lý lại lỗi hoặc nhiều endpoint cho một báo cáo.

Không chỉ kiểm tra **tổng theo ngày**; một job có 100 yêu cầu trong 30 giây vẫn có thể vi phạm **giới hạn mỗi phút** dù thấp hơn quota ngày. Cần tính cả tải từ các ứng dụng khác nếu hạn mức được chia sẻ.

## 7. Ví dụ tính quota: cập nhật đủ nhưng tải lịch sử có thể không đủ

Giả sử nền tảng SaaS giả định cung cấp API đơn hàng với giới hạn đã được **xác nhận bằng tài liệu của nhà cung cấp trong tình huống học tập**:

| Thông số | Giả định |
|---|---:|
| Quota truy vấn đơn hàng | **1.200 yêu cầu/ngày** trên toàn ứng dụng |
| Rate limit | **60 yêu cầu/phút** |
| Kích thước trang tối đa | **250 bản ghi/yêu cầu** |
| Đơn phát sinh hoặc thay đổi cần nạp | **24.000 bản ghi/ngày** |
| Lịch cập nhật BI | **4 lần/ngày**, cách nhau 6 giờ |
| Lịch sử cần tải ban đầu | **90 ngày** với mức bình quân 24.000 bản ghi/ngày |
| Dự phòng yêu cầu cho cập nhật định kỳ | **20%** trên số lượt lấy trang |

Giả định bản ghi được phân bố đều giữa bốn đợt, mỗi bản ghi chỉ cần lấy một lần, endpoint hỗ trợ **lọc theo thời điểm cập nhật và phân trang ổn định**, không phát sinh lời gọi phụ. Đây là **bộ số liệu minh họa**, không phải hạn mức của dịch vụ thật.

### 7.1. Cập nhật định kỳ

Mỗi 6 giờ có khoảng:

```text
24.000 / 4 = 6.000 bản ghi/đợt
6.000 / 250 = 24 yêu cầu/đợt
24 × 4 = 96 yêu cầu/ngày
96 × 1,20 = 115,2 ≈ 116 yêu cầu/ngày (dự toán làm tròn lên)
```

Với giả định trên, tải định kỳ **116/1.200 ≈ 9,67% quota ngày**. Nếu mỗi đợt tối đa 24 yêu cầu trong một phút và ứng dụng không có lưu lượng khác cùng thời điểm, mức này thấp hơn 60 yêu cầu/phút. Tuy nhiên cần tính **đỉnh đồng thời của toàn ứng dụng**, tải truy vấn phụ và thay đổi dung lượng theo mùa.

### 7.2. Tải lịch sử lần đầu (*backfill*)

```text
90 × 24.000 = 2.160.000 bản ghi
2.160.000 / 250 = 8.640 yêu cầu tối thiểu
```

Nếu tất cả được gọi trong một ngày, **8.640 > 1.200**, vượt quota nhiều lần. Nếu dành khoảng **116 yêu cầu/ngày** cho nạp định kỳ và giả sử **không có ứng dụng nào khác dùng quota**, phần dành cho backfill tối đa là `1.200 - 116 = 1.084` yêu cầu/ngày. Số ngày lý thuyết tối thiểu:

```text
CEILING(8.640 / 1.084) = 8 ngày
```

**Tám ngày là cận dưới lý thuyết**, không phải cam kết hoàn thành: chưa tính lỗi, retry, lưu lượng ứng dụng khác, số bản ghi phân bố không đều, phân trang hoặc endpoint giới hạn thời gian lịch sử. Nếu API chỉ cho truy cập tối đa 30 ngày quá khứ, bài toán tải 90 ngày **không được giải quyết chỉ bằng cách chờ thêm ngày**; phải xác nhận phương thức xuất dữ liệu lịch sử được cho phép hoặc điều chỉnh phạm vi.

### 7.3. Dashboard truy vấn trực tiếp có thể làm vượt quota

Giả sử 20 người dùng, mỗi người mở dashboard 12 lần/ngày và mỗi lần tải phát sinh 6 lời gọi API:

```text
20 × 12 × 6 = 1.440 yêu cầu/ngày
```

Chỉ riêng tải giao diện **1.440 > 1.200**, chưa tính nạp dữ liệu và hệ thống khác. Nếu điều khoản cho phép lưu bản sao và thời gian cập nhật 6 giờ phù hợp với quyết định, kiến trúc **nạp vào kho dữ liệu được duyệt rồi cho dashboard truy vấn kho** có thể giảm tải trực tiếp lên API. Ngược lại, nếu chính sách nguồn **không cho phép lưu bản sao**, phải lựa chọn giải pháp và quy mô truy vấn khác được cấp phép; không tự sao chép dữ liệu để “né quota”.

### 7.4. Cách lập kế hoạch để không làm hỏng dịch vụ nguồn

- Chỉ truy vấn các trường cần thiết, dùng lọc theo **thời điểm cập nhật** hoặc cơ chế incremental/cursor nếu nguồn hỗ trợ và độ đúng được kiểm chứng.
- **Phân trang đúng quy tắc**: lưu cursor/checkpoint đã xác nhận; nhận diện bản ghi cập nhật lại, trùng lặp và trường hợp mất trang giữa các lần nạp.
- Giới hạn đồng thời và tốc độ ở phía khách hàng; tôn trọng `Retry-After` khi nguồn phản hồi `429 Too Many Requests`; áp dụng backoff có giới hạn khi được phép.
- Dự trù quota cho backfill, retry, công việc khác, ngày cao điểm và thời gian khôi phục sau lỗi; đừng coi quota miễn phí là không có chi phí vận hành.
- Thỏa thuận với chủ nguồn về khung giờ, tác động hệ thống và phương án xuất lịch sử hợp lệ. Với cơ sở dữ liệu giao dịch, tránh quét bảng lớn làm ảnh hưởng nghiệp vụ.

## 8. Đánh giá đồng thời độ mới và hạn chót quyết định

Một dashboard “làm mới mỗi sáu giờ” chưa chắc đáp ứng cuộc họp 8 giờ sáng nếu dữ liệu nguồn chỉ chốt lúc 9 giờ. Cần tách:

| Mốc thời gian | Ý nghĩa |
|---|---|
| **Event time** | Thời điểm nghiệp vụ xảy ra, ví dụ đơn hoàn tất lúc 22:15. |
| **Source availability** | Thời điểm nguồn công bố/cho truy vấn bản ghi đã xử lý. |
| **Ingestion time** | Thời điểm BI nhận được bản ghi. |
| **Validation/ready time** | Thời điểm dữ liệu qua đối soát và sẵn sàng phục vụ. |
| **Decision deadline** | Thời điểm người dùng bắt buộc có báo cáo để hành động. |

Ví dụ, chủ dữ liệu xác nhận dữ liệu bán ngày hôm trước được chốt lúc **06:30**, job BI bắt đầu lúc **06:40**, kiểm tra xong **07:10**, và cuộc họp bắt đầu **08:00**. Như vậy thời gian chuẩn bị sau nguồn là **40 phút**, còn biên an toàn tới hạn họp là **50 phút**. Nếu nguồn chốt lúc 08:30, việc chạy job nhanh hơn không giải quyết được yêu cầu có dữ liệu hoàn chỉnh lúc 08:00; phải đổi thỏa thuận nguồn hoặc ghi rõ báo cáo chỉ có dữ liệu tạm.

Những con số thời gian trên chỉ là **giả định lập kế hoạch**. Trong thực tế cần đo nhiều lần để thấy độ trễ, ngày cao điểm và sự kiện gián đoạn; đồng thời thống nhất “đủ dùng” nghĩa là đã chốt hay được phép dùng số tạm.

## 9. Mẫu hồ sơ đánh giá nguồn trước khi kết nối

Nhóm BI nên lập **hồ sơ nguồn** (*source assessment card*) có thể đọc lại sau khi nhóm triển khai thay đổi. Mỗi kết luận phải gắn với bằng chứng và ngày xác minh.

| Trường hồ sơ | Ví dụ điền cho nguồn API giả định |
|---|---|
| Mã nguồn và hệ thống | `SRC_ORDER_SAAS_01` — API đơn hàng nền tảng SaaS. |
| Chủ nghiệp vụ/chủ dữ liệu | Chủ nền tảng bán hàng và người quản trị đơn hàng được chỉ định. |
| Mục đích/đầu ra | KPI doanh thu thuần theo cửa hàng/ngày, dashboard họp vận hành. |
| Phạm vi dữ liệu | Mã đơn, cửa hàng, trạng thái, giá trị và điều chỉnh; không lấy tên/số điện thoại khách. |
| Môi trường/tài khoản | Kết nối chỉ đọc qua tài khoản ứng dụng được cấp cho BI. |
| Scope và quyền xuất | **Chưa xác nhận**: danh sách scope endpoint, quyền lưu bản sao, xuất dữ liệu. |
| Điều kiện hợp đồng/giấy phép | **Chờ kiểm tra** quyền sao chép, phân tích nội bộ, chia sẻ và thời hạn lưu. |
| Dữ liệu cá nhân/hạn chế | Có thể chứa định danh khách; thiết kế lọc cột trước vùng báo cáo. |
| API và hạn mức | 1.200 yêu cầu/ngày, 60/phút, 250 bản ghi/trang (giả định). |
| Lịch sử cần lấy | 90 ngày; cần xác nhận có endpoint/hình thức export lịch sử hợp lệ. |
| Tải định kỳ dự kiến | 96 yêu cầu/ngày; 116 khi tính dự phòng 20%. |
| Tải backfill | 8.640 yêu cầu tối thiểu; lịch chia đợt còn chờ xác nhận. |
| Thời gian sẵn sàng | Cần xác minh giờ chốt dữ liệu và hạn họp thực tế. |
| Xử lý trùng/muộn/lỗi | Mã đơn và thời điểm thay đổi; checkpoint, đối soát, cảnh báo lỗi. |
| Chi phí | Cần xác nhận phí API, storage, compute, egress và thay đổi gói. |
| Thời gian lưu/xóa | Chưa có quyết định; phải được duyệt trước khi tạo bản sao. |
| Người kiểm tra/phê duyệt | Chủ dữ liệu; người phụ trách quyền sử dụng/hợp đồng; quản trị bảo mật; đại diện BI theo quy trình tổ chức. |
| Kết luận sơ bộ | **Dùng có điều kiện**, chưa kết nối sản xuất vì quyền sao chép và backfill chưa được xác nhận. |

Hồ sơ mẫu cố ý giữ một số mục **“chưa xác nhận”**: trong dự án thật, không thể biến giả định về giấy phép hoặc tài khoản thành bằng chứng. Mỗi mục mở cần có **người chốt, hạn chót và phương án nếu không được duyệt**.

### 9.1. Phân loại trạng thái ra quyết định

| Trạng thái | Khi nào dùng | Việc tiếp theo |
|---|---|---|
| **GO — Đủ điều kiện** | Quyền truy cập, quyền sử dụng, hạn mức/chi phí và lịch cập nhật đều có bằng chứng đáp ứng. | Triển khai theo phạm vi được duyệt và kiểm soát định kỳ. |
| **CONDITIONAL — Có điều kiện** | Dùng được với các giới hạn rõ ràng, ví dụ chỉ tổng hợp, chỉ nội bộ, chỉ 30 ngày lịch sử hoặc cần đợi giấy phép cho bản sao. | Chốt các điều kiện còn mở trước bước vận hành liên quan; có chủ sở hữu rõ. |
| **NO-GO — Chưa được dùng** | Không có quyền hợp lệ, điều khoản cấm mục đích dự kiến, không thể bảo vệ dữ liệu hoặc tải không đủ mà không có phương án được phép. | Không triển khai truy cập đó; điều chỉnh yêu cầu hoặc đề xuất nguồn thay thế. |

**GO chỉ áp dụng cho phạm vi đã đánh giá.** Được dùng để tổng hợp báo cáo nội bộ không có nghĩa được tiếp tục đem dữ liệu gửi nhà cung cấp khác, huấn luyện mô hình hay công bố công khai.

## 10. Quy trình đánh giá từ yêu cầu đến thử nghiệm

### Bước 1 — Ghi nhu cầu phục vụ quyết định

Xác định người dùng, quyết định cần hỗ trợ, metric, độ hạt, lịch sử, độ mới, cách phân phối, số lượng người xem và mức chi tiết cần xuất. Nếu chưa biết mức độ cần thiết của một cột nhạy cảm, không lấy cột đó theo mặc định.

### Bước 2 — Kiểm kê nguồn khả thi và chủ sở hữu

Liệt kê nguồn sơ bộ được phép khảo sát: cơ sở dữ liệu vận hành, dịch vụ SaaS, API, tệp do đối tác cung cấp hoặc bộ dữ liệu công bố. Xác định ai quản lý dữ liệu, tài liệu API, hợp đồng, thời điểm cập nhật và kênh hỗ trợ. Nếu dữ liệu có nhiều hệ thống chứa bản sao, hỏi hệ thống nào là **nguồn chính thức** cho chỉ số đang thiết kế.

### Bước 3 — Kiểm tra quyền và điều kiện trước khi lấy dữ liệu thật

Lập ma trận quyền theo bảng/cột/dòng, thao tác và người dùng. Xác minh hợp đồng, mục đích, nơi lưu, chia sẻ, giữ/xóa, xử lý dữ liệu cá nhân. Xin phê duyệt cần thiết theo quy trình nội bộ; không thực hiện truy vấn dữ liệu nhạy cảm chỉ để “kiểm tra xem có vào được không”.

### Bước 4 — Ước tính tải, chi phí và lịch cập nhật

Thu thập quota/minute, quota/day, page size, độ sâu lịch sử, chính sách bulk export, lưu lượng khác dùng chung, giờ chốt dữ liệu, chi phí storage/compute và số người xem. Tính ít nhất hai tải: **incremental thông thường** và **backfill/khôi phục sau sự cố**.

### Bước 5 — Thử trong phạm vi đã phê duyệt

Dùng dữ liệu giả lập, môi trường thử hoặc một mẫu thật đã được phép:

- Xác minh quyền đọc **đúng trường/phạm vi** và quyền ngoài phạm vi bị giới hạn theo thiết kế.
- Kiểm tra phân trang, lọc thời gian, bản ghi sửa lại, đơn hủy, trùng lặp và tính toàn vẹn của dữ liệu nhận.
- Đo thời gian chạy, lượt gọi, số bản ghi, bytes chuyển, khả năng retry và chi phí phát sinh.
- Đối soát kết quả từ nguồn với tập mẫu độc lập và so giờ sẵn sàng với hạn quyết định.
- Kiểm tra đường đi dữ liệu từ vùng nạp đến dashboard để không lộ trường nhạy cảm qua export hay log.

### Bước 6 — Ghi kết luận GO/CONDITIONAL/NO-GO

Ghi rõ **phạm vi được phép**, giới hạn còn lại, bằng chứng, những điều kiện phải hoàn tất, người phê duyệt, ngày xem xét lại. Chỉ khi đủ quyền và điều kiện cho việc nạp dữ liệu sản xuất mới thực hiện bước đó. Nếu nguồn không đáp ứng, chọn phương án hợp lệ khác như **báo cáo tổng hợp do chủ nguồn xuất**, thay đổi kỳ cập nhật hoặc giảm độ chi tiết.

### Bước 7 — Theo dõi sau triển khai

Đặt giám sát quota còn lại, tỷ lệ lỗi/429, thời gian cập nhật, bản ghi thiếu, chi phí và số lần báo cáo trễ. Định kỳ đối chiếu quyền và điều khoản sử dụng; xem lại khi thay đổi hợp đồng, API, dashboard, nhóm người xem hoặc mục đích xử lý.

## 11. Các phép kiểm thử và xử lý tình huống hỏng

| Tình huống | Dấu hiệu | Cách xử lý an toàn |
|---|---|---|
| **401 — Không xác thực** | Token hết hạn hoặc không hợp lệ. | Dừng retry lặp vô hạn, kiểm tra cơ chế gia hạn/thu hồi với chủ tài khoản; không ghi token vào log. |
| **403 — Không đủ quyền** | Scope/đối tượng không được phép hoặc nguồn từ chối. | Dừng truy cập ngoài phạm vi; xin quyền hợp lệ hoặc thay đổi thiết kế. |
| **429 — Quá hạn mức** | Nhà cung cấp từ chối do rate/quota. | Tôn trọng `Retry-After`, giảm tốc, áp dụng lịch lại có giới hạn; không dùng tài khoản khác để né điều kiện nguồn. |
| **Timeout/lỗi mạng** | Một phần trang hoặc batch chưa hoàn tất. | Retry có giới hạn, checkpoint an toàn, kiểm tra không mất/nhân dòng trước khi công bố. |
| **Nguồn đến trễ** | Bảng chưa đủ ngày hoặc chưa chốt số. | Gắn trạng thái dữ liệu chưa hoàn chỉnh; không tô đỏ KPI nghiệp vụ từ dữ liệu thiếu. |
| **Chi phí vượt dự toán** | Số bytes quét hoặc số lượt gọi tăng mạnh. | Cảnh báo chi phí, giảm quét, xem lại tần suất và hạn mức với chủ nguồn. |
| **Thay đổi điều khoản/quyền** | Không còn được lưu/tra cứu một nhóm dữ liệu. | Dừng tác vụ bị ảnh hưởng, đánh giá bản sao và nghĩa vụ xử lý, cập nhật hồ sơ/phân quyền. |
| **Bản sao bị chia sẻ sai nhóm** | Người không thuộc phạm vi xem hoặc tải dữ liệu. | Thu hồi quyền, xử lý sự cố theo quy trình tổ chức, kiểm tra nguyên nhân và phạm vi ảnh hưởng. |

### 11.1. Pseudocode xử lý nguồn có rate limit

```text
chỉ chạy nếu SOURCE_PERMISSION = APPROVED và USE_CASE = APPROVED
khôi phục checkpoint của lần nạp hợp lệ trước
for each trang dữ liệu còn cần:
    chờ bộ điều tiết tốc độ cho phép gọi
    gọi API với tài khoản/scope được duyệt

    nếu phản hồi thành công:
        xác minh tính hợp lệ và ghi theo khóa chống trùng
        cập nhật checkpoint sau khi lưu thành công
    nếu phản hồi 429:
        đọc Retry-After nếu có; chờ trong thời gian/quota cho phép
        thử lại có giới hạn, có ghi nhận sự kiện và cảnh báo
    nếu phản hồi 401 hoặc 403:
        dừng batch; báo chủ tài khoản/quyền truy cập
    nếu lỗi dữ liệu hoặc quá số lần thử:
        dừng/cô lập batch và giữ trạng thái chưa hoàn chỉnh

chỉ công bố phiên bản dữ liệu đã qua kiểm tra theo quy tắc chốt kỳ
```

Không nên đặt token thật, thông tin cá nhân hoặc toàn bộ payload nhạy cảm vào log. Log vận hành nên có **mã tác vụ, mốc thời gian, số trang, mã lỗi, thời gian xử lý và số lượng bản ghi** với quyền xem phù hợp.

### 11.2. Điều kiện thành công phải đo được

Ví dụ, với họp vận hành lúc 08:00, có thể thống nhất trước rằng:

1. Dữ liệu đến kỳ được chốt và kiểm tra trước **07:30**, hoặc màn hình thể hiện rõ trạng thái chưa hoàn chỉnh.
2. Số dòng hợp lệ và tổng giá trị mẫu được đối soát theo quy tắc đã phê duyệt; mọi chênh lệch vượt ngưỡng kiểm soát đều có nguyên nhân.
3. Job không vượt hạn mức API đã xác nhận, có ngân sách dự phòng cho khôi phục.
4. Người dùng chỉ xem các cửa hàng mình phụ trách; thao tác tải xuống tuân thủ quyền xuất.
5. Có đầu mối xử lý nếu nguồn bị thu hồi quyền, thay đổi hợp đồng hoặc không cấp dữ liệu đúng hạn.

**07:30 chỉ là hạn minh họa**. Mọi ngưỡng chất lượng phải được quyết định theo tình huống nghiệp vụ và năng lực nguồn thực tế, không lấy mặc định từ công cụ.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Có API key nên nghĩ được dùng mọi dữ liệu | Dùng sai mục đích hoặc vượt phạm vi cấp quyền. | Kiểm tra cả quyền truy cập, hợp đồng, mục đích và quyền phân phối. |
| Xin toàn quyền admin để “dễ tích hợp” | Quyền quá rộng, khó thu hồi và kiểm soát. | Chỉ cấp scope/tài nguyên tối thiểu, tài khoản kỹ thuật có chủ. |
| Tải mọi cột chứa thông tin cá nhân | Tăng rủi ro và chi phí dù chỉ cần số tổng hợp. | Chốt danh sách trường tối thiểu, che/loại bỏ dữ liệu không cần. |
| Chỉ tính trung bình số request/ngày | Job đỉnh vượt giới hạn/phút hoặc trùng tải ứng dụng khác. | Tính tải theo phút và ngày, cả tải chia sẻ và ngày cao điểm. |
| Chỉ kiểm tra cập nhật thường nhật | Lúc backfill, khôi phục lỗi hoặc tải lại lịch sử bị hết quota. | Tính cả backfill và dự phòng retry/phí. |
| Tìm cách chia token/tài khoản để vượt quota | Có thể vi phạm điều kiện sử dụng và gây tải không kiểm soát. | Thương lượng quota/gói phù hợp hoặc giảm tải hợp lệ. |
| Nhầm quyền xem dashboard với quyền nguồn | Tầng ETL giữ/cấp dữ liệu rộng hơn mức người dùng được phép. | Đánh giá từng tầng: nguồn, nạp, kho, mô hình, báo cáo, export. |
| Gọi “realtime” khi nguồn chỉ chốt theo ngày | Người dùng ra quyết định bằng dữ liệu chưa hoàn chỉnh. | Công bố độ mới và thời điểm chốt; căn cứ vào hạn quyết định. |
| Không kiểm tra thời hạn lưu và xóa | Bản sao tồn tại sau khi hết mục đích/quyền. | Đặt retention và quy trình xóa/thu hồi phù hợp. |
| Quyền đã duyệt một lần rồi không rà soát | Người dùng, điều khoản, API hoặc mục đích đổi theo thời gian. | Chủ nguồn, BI và bộ phận quản trị định kỳ xác nhận lại. |

## 13. Bài tập vận dụng: chọn cách nạp dữ liệu đơn hàng

**Tình huống độc lập.** Một nguồn API giả định có hạn mức **200 yêu cầu/ngày**, **30 yêu cầu/phút** và **300 bản ghi/trang**. Doanh nghiệp cần nạp trung bình **18.000 bản ghi/ngày**, chạy **mỗi giờ**; giả sử phát sinh đều, có thể lọc theo thời điểm cập nhật, mỗi bản ghi được trả về đúng một lần và không có lời gọi phụ. Nhóm BI cũng cần lấy lịch sử **60 ngày** ở cùng lưu lượng bình quân. Ngoài ra, 12 người dùng muốn mở dashboard trực tiếp từ API **4 lần/ngày**, mỗi lần có **5 biểu đồ**, mỗi biểu đồ gọi API đúng một lần.

Tài khoản đang được cấp quyền kỹ thuật đọc đơn hàng; **chưa có văn bản xác nhận** được lưu bản sao trong kho BI và chia sẻ dữ liệu chi tiết cho đối tác. Quy tắc dữ liệu cá nhân yêu cầu phải xác định mục đích và tối thiểu hóa trường trước khi dùng.

**Yêu cầu:**

1. Tính số trang/lượt gọi cho một giờ và một ngày cập nhật định kỳ. So với quota 200/ngày và 30/phút, phần nào có nguy cơ?
2. Tính số lượt gọi tối thiểu để tải lịch sử 60 ngày. Nếu vẫn dành đủ quota cho cập nhật hằng ngày và không có ứng dụng khác, cần ít nhất bao nhiêu ngày **trên lý thuyết** để backfill?
3. Tính số lượt gọi của dashboard nếu kết nối API trực tiếp. Có thể đồng thời vừa nạp vừa chạy giao diện như giả định không?
4. Nêu tối thiểu **bốn câu hỏi** về quyền và điều kiện sử dụng cần xác nhận trước khi chọn kiến trúc.
5. Đề xuất trạng thái GO/CONDITIONAL/NO-GO ở thời điểm hiện tại và hai phương án hợp lệ cần được kiểm chứng tiếp.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Một giờ có `18.000 / 24 = 750` bản ghi, cần `CEILING(750 / 300) = 3` yêu cầu/giờ; một ngày cần **72 yêu cầu** nếu chia thành 24 đợt đều nhau. Mỗi đợt 3 yêu cầu/phút dưới 30/phút nếu không có tải khác; 72/ngày dưới 200/ngày nhưng chưa có dự phòng.
2. Trong 60 ngày có `60 × 18.000 = 1.080.000` bản ghi, tối thiểu `1.080.000 / 300 = 3.600` yêu cầu. Dành 72 yêu cầu/ngày cho nạp mới, còn **128 yêu cầu/ngày** tối đa cho backfill. `CEILING(3.600 / 128) = 29 ngày` lý thuyết. Chưa tính lỗi, giới hạn truy xuất lịch sử, tải chung hoặc mùa vụ.
3. `12 × 4 × 5 = 240` yêu cầu/ngày cho dashboard. Nếu cộng 72 yêu cầu nạp, tổng **312/ngày > 200/ngày**; chưa thể vận hành đúng như yêu cầu với quota hiện tại.
4. Cần hỏi: ai phê duyệt quyền lưu bản sao; có được chia sẻ chi tiết với đối tác không; có trường cá nhân nào cần loại bỏ; thời hạn lưu/xóa là bao lâu; có giới hạn dữ liệu lịch sử hay cơ chế export riêng không; quota có chia sẻ với ứng dụng khác không; dashboard có cho phép dữ liệu trễ một giờ không?
5. **CONDITIONAL — Chưa đủ điều kiện đưa vào vận hành:** có thể nghiên cứu trong phạm vi quyền hiện tại, nhưng chưa được tự sao chép hoặc chia sẻ chi tiết khi thiếu xác nhận. Phương án (a) xin quyền lưu bản sao và dùng kho BI làm nguồn dashboard, nếu được phép; (b) xin quota/bulk export hợp lệ hoặc thay đổi phạm vi/tần suất và hình thức báo cáo. Nếu chủ nguồn từ chối quyền thiết yếu và không có phương án hợp lệ khác, kết luận **NO-GO** cho kiến trúc dự kiến.

</details>

## 14. Checklist bàn giao kết quả đánh giá nguồn

Trước khi một nguồn được đưa vào hệ thống báo cáo phục vụ quyết định kinh doanh, kiểm tra:

- [ ] Có mục đích, metric, độ hạt, người xem và thời hạn quyết định rõ ràng.
- [ ] Biết chủ dữ liệu, chủ tài khoản kỹ thuật, người phê duyệt và kênh hỗ trợ.
- [ ] Có bằng chứng quyền đọc đúng nguồn/cột/dòng/môi trường; quyền xuất hoặc lưu bản sao được xác nhận riêng.
- [ ] Điều khoản sử dụng, chia sẻ, nơi lưu, xử lý dữ liệu cá nhân, lưu giữ/xóa đã được xem xét theo phạm vi thực tế.
- [ ] Danh sách trường tối thiểu và giải pháp phân quyền đến người xem cuối đã được thống nhất.
- [ ] Đã tính quota/ngày, đỉnh/phút, pagination, tải nạp lịch sử, retry, tải hệ thống khác và chi phí.
- [ ] Đã xác nhận nguồn có thể cung cấp dữ liệu đúng kỳ, đúng mốc chốt và trước hạn quyết định.
- [ ] Có kịch bản thử được cấp phép cho dữ liệu trùng/thiếu, lỗi 401/403/429 và khôi phục sau gián đoạn.
- [ ] Có chủ trách nhiệm giám sát hạn mức, lỗi cập nhật, thay đổi quyền/điều khoản và việc thu hồi.
- [ ] Kết luận GO/CONDITIONAL/NO-GO gắn với bằng chứng, phạm vi và các điều kiện chưa giải quyết.

**Ghi nhớ:** Một nguồn dữ liệu đáng dùng cho BI phải đồng thời **đúng mục đích, được phép khai thác và đủ năng lực vận hành**. Đánh giá sớm quyền truy cập, hạn mức và điều kiện sử dụng giúp tránh xây dashboard trên những giả định không thể duy trì và tạo cơ sở đáng tin cho bước mô hình hóa, chuẩn hóa chỉ số và công bố báo cáo.
