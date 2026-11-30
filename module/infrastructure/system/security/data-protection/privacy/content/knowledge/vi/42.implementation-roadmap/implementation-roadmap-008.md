# Checklist rà soát một API

## 1. Rà soát điều gì và để ra quyết định gì?

Một API có thể xác thực tốt, dùng kết nối được bảo vệ và không có lỗi truy cập rõ ràng nhưng vẫn tạo rủi ro quyền riêng tư: nhận quá nhiều dữ liệu, trả về trường không cần thiết, ghi nội dung cá nhân vào log, dùng dữ liệu khác mục đích hoặc không truyền yêu cầu xóa đến các bản sao liên quan.

Rà soát quyền riêng tư của API cần theo toàn bộ luồng:

```text
Ứng dụng hoặc bên gọi
        ↓
Gateway → Dịch vụ API → Cơ sở dữ liệu hoặc dịch vụ phụ thuộc
        ↓                    ↓
Log, trace, cache       Hàng đợi, phân tích, bên nhận dữ liệu
        ↓                    ↓
Lưu giữ, truy cập, chia sẻ, sửa và xóa trên các bản sao liên quan
```

Đơn vị rà soát không chỉ là một hàm xử lý HTTP. Cần biết endpoint phục vụ ai, cho mục đích nào, dữ liệu đến từ đâu, đi đến đâu và tồn tại bao lâu. Nếu một API có nhiều endpoint hoặc phiên bản, phải ghi rõ phạm vi đã được xem xét.

Checklist này giúp đưa ra một quyết định có bằng chứng: có thể phát hành trong phạm vi nào, cần sửa điều gì trước khi phát hành và những điểm nào còn phải xác minh. Các kiểm tra an toàn kỹ thuật như xác thực, phân quyền hoặc bảo vệ đường truyền có đóng góp quan trọng, nhưng cần được nối với mục đích xử lý và tác động đối với chủ thể dữ liệu.

## 2. Chuẩn bị hồ sơ rà soát tối thiểu

Trước khi đánh dấu từng mục, ghi nhận:

- Tên API, endpoint, phương thức, phiên bản và môi trường được kiểm tra.
- Chủ sở hữu sản phẩm, chủ dịch vụ và người xử lý phát hiện.
- Nhóm người gọi: người dùng cuối, nhân viên, dịch vụ nội bộ hay đối tác.
- Nhóm chủ thể dữ liệu và mục đích của từng luồng xử lý.
- Các nguồn, kho dữ liệu, hàng đợi, cache, công cụ quan sát và bên nhận liên quan.
- Những thay đổi so với phiên bản đang hoạt động.
- Bản thiết kế, đặc tả và kết quả kiểm tra thực tế có thể sử dụng làm bằng chứng.

Mỗi mục nên có một trong bốn kết quả:

| Kết quả | Ý nghĩa |
|---|---|
| Đạt | Có bằng chứng phù hợp trong phạm vi đã nêu |
| Cần sửa | Đã phát hiện hành vi hoặc thiết kế không đáp ứng yêu cầu |
| Chưa xác minh | Chưa đủ bằng chứng để kết luận |
| Không áp dụng | Có lý do rõ ràng cho việc loại khỏi phạm vi |

Không coi việc thiếu thông tin là “Đạt”. Một mục “Không áp dụng” cần có lý do, chẳng hạn API không có webhook hay không tạo bản xuất. Nếu chức năng thay đổi, phải xem xét lại kết luận đó.

## 3. Checklist về mục đích, dữ liệu và phạm vi xử lý

### 3.1. Mục đích đã được xác định cụ thể chưa?

- [ ] Mỗi endpoint có mục đích có thể giải thích bằng nhu cầu thực tế của người dùng hoặc quy trình.
- [ ] Mục đích đủ cụ thể để quyết định trường nào cần thu thập hoặc trả về.
- [ ] Việc dùng tiếp dữ liệu cho phân tích, đánh giá, cá nhân hóa hoặc hoạt động khác đã được xem xét riêng khi cần.
- [ ] Các điều kiện cho phép xử lý, lựa chọn của người dùng và yêu cầu áp dụng đã được xác định theo bối cảnh.
- [ ] Khi mục đích hoặc đối tượng sử dụng thay đổi, có điểm kích hoạt xem xét lại.

**Cách kiểm tra:** yêu cầu chủ sản phẩm mô tả một tình huống gọi API hợp lệ và kết quả cần đạt. Sau đó đối chiếu từng nhóm dữ liệu với tình huống đó.

**Dấu hiệu cần sửa:** endpoint trả toàn bộ hồ sơ vì “sau này có thể cần”, hoặc dữ liệu phục vụ khóa học được chuyển sang chấm điểm hành vi mà chưa được đánh giá phù hợp.

Không mặc định mọi hoạt động xử lý đều phải dựa trên sự đồng ý. Nếu một luồng dựa vào lựa chọn hoặc sự đồng ý theo bối cảnh áp dụng, phải kiểm tra cách ghi nhận và thực thi lựa chọn đó; nếu dựa vào điều kiện khác, cần hiểu điều kiện và giới hạn tương ứng.

### 3.2. Đã biết những dữ liệu nào đi qua API chưa?

- [ ] Đã kiểm kê dữ liệu trong path, query, header, cookie và request body.
- [ ] Đã kiểm kê trường phản hồi, metadata, thông báo lỗi và các liên kết được tạo.
- [ ] Đã xem xét dữ liệu suy ra, chẳng hạn mức độ tiến bộ, nhóm hành vi hoặc dự đoán về người học.
- [ ] Đã nhận diện thông tin có khả năng liên kết một người qua nhiều hệ thống.
- [ ] Đã xác định dữ liệu ở log, trace, cache, hàng đợi và hệ thống phân tích.
- [ ] Các trường tùy chọn và phần mở rộng động cũng nằm trong phạm vi kiểm tra.

**Cách kiểm tra:** đối chiếu đặc tả với một luồng gọi API trong môi trường kiểm thử dùng dữ liệu giả lập. Quan sát dữ liệu thực sự được gửi đi và các bản sao được tạo. Đặc tả chỉ mô tả dự kiến; middleware, gateway hoặc thư viện có thể ghi thêm dữ liệu ngoài phần mã endpoint.

Địa chỉ IP, mã thiết bị, mã yêu cầu hoặc mã tài khoản có thể mang khả năng nhận diện hay liên kết trong bối cảnh cụ thể. Dữ liệu không có tên người chưa chắc đã không còn là dữ liệu cá nhân.

## 4. Checklist giảm dữ liệu đầu vào

- [ ] Mỗi trường được nhận đều có lý do cần thiết cho mục đích đã xác định.
- [ ] Trường bắt buộc và tùy chọn được phân biệt đúng; bỏ trường tùy chọn không làm hỏng luồng mà không có lý do.
- [ ] Độ chi tiết được giới hạn theo nhu cầu, chẳng hạn khoảng tuổi thay cho ngày sinh đầy đủ khi phù hợp.
- [ ] API xử lý trường ngoài danh mục theo một chính sách rõ ràng; không âm thầm đưa chúng vào kho dữ liệu.
- [ ] Các trường nhạy cảm hoặc không mong đợi được nhận diện trước khi đi vào log và hệ thống phụ trợ.
- [ ] Trường văn bản tự do, tên tệp và tệp đính kèm đã được xem xét vì có thể chứa dữ liệu không dự kiến.
- [ ] Dữ liệu cá nhân không được đặt trong URL hoặc query nếu có cách thiết kế phù hợp giúp giảm phơi lộ.
- [ ] Dữ liệu đã có và còn phù hợp không bị thu thập lại chỉ vì tích hợp chưa thuận tiện.

Ví dụ, API đăng ký nhận bản tin khóa học không nên mặc nhiên yêu cầu địa chỉ nhà, ngày sinh đầy đủ và thông tin người thân nếu không có nhu cầu phù hợp. Việc đưa chúng vào trường tùy chọn vẫn là hoạt động thu thập, nên cần xem xét mục đích và sự cần thiết.

URL thường đi qua nhiều lớp như proxy, công cụ phân tích và log truy cập. Chuyển dữ liệu sang body không tự động giải quyết vấn đề: body cũng có thể bị ghi log. Cần kiểm tra cả đường đi và cách quan sát dữ liệu.

**Bằng chứng hữu ích:** danh mục trường được phê duyệt, lý do cần thiết, mẫu request giả lập và kết quả đối chiếu với dữ liệu được lưu thực tế.

## 5. Checklist phản hồi và truy cập theo đúng phạm vi

### 5.1. Kiểm tra quyền đối với đối tượng và từng trường

- [ ] Máy chủ xác định người gọi và phạm vi truy cập từ nguồn tin cậy.
- [ ] Không tin trực tiếp `userId`, `tenantId`, vai trò hoặc mục đích do phía gọi tự khai báo.
- [ ] Kiểm tra quan hệ giữa người gọi và đối tượng được yêu cầu, không chỉ kiểm tra đã đăng nhập.
- [ ] Kiểm tra ranh giới giữa tổ chức, lớp học, khách hàng hoặc nhóm quản lý có liên quan.
- [ ] Tài khoản dịch vụ và tác vụ nền có phạm vi riêng phù hợp với công việc.
- [ ] Quyền đối với từng trường phản hồi phù hợp với vai trò và mục đích được phép.
- [ ] Thay đổi quan hệ hoặc thu hồi quyền được phản ánh trong thời gian phù hợp với thiết kế và rủi ro.

Một giảng viên có thể được xem tiến độ của học viên trong lớp đang phụ trách, nhưng không vì thế được xem mọi học viên hoặc các ghi chú nội bộ không phục vụ công việc đó. Kiểm tra quyền ở cấp endpoint là chưa đủ nếu cùng endpoint có thể trả dữ liệu của đối tượng khác hoặc chứa trường vượt phạm vi.

### 5.2. Giới hạn phản hồi tại máy chủ

- [ ] API chỉ trả trường cần thiết cho tình huống sử dụng đã xác định.
- [ ] Có danh mục trường được phép trả, thay vì tuần tự hóa toàn bộ đối tượng dữ liệu.
- [ ] Không dựa vào giao diện để che những trường API đã gửi xuống.
- [ ] Metadata như tổng số kết quả, trạng thái tài khoản hoặc quan hệ giữa các đối tượng không làm lộ thông tin ngoài phạm vi.
- [ ] Endpoint danh sách, tìm kiếm, batch và xuất dữ liệu áp dụng cùng giới hạn phù hợp.
- [ ] Khi hỗ trợ lựa chọn trường hoặc mở rộng quan hệ, máy chủ vẫn kiểm tra từng trường và quan hệ.
- [ ] Các giá trị đã loại khỏi giao diện cũ không còn được trả qua phiên bản API còn hoạt động ngoài ý muốn.

Ví dụ phản hồi quá rộng:

```json
{
  "learnerId": "demo-learner-12",
  "displayName": "Học viên minh họa",
  "progressPercent": 60,
  "email": "demo@example.test",
  "internalSupportNotes": "Nội dung chỉ dùng minh họa",
  "familyContact": "Không cần cho màn hình tiến độ"
}
```

Nếu mục đích chỉ là hiển thị tiến độ của chính người học, phản hồi có thể chỉ cần mã tham chiếu phù hợp và phần tiến độ cần thiết. Các trường liên hệ hoặc ghi chú không trở thành cần thiết chỉ vì chúng có sẵn trong cùng bảng dữ liệu.

**Cách kiểm tra:** thử bằng người dùng cùng lớp, khác lớp, khác tổ chức, đã bị thu hồi quyền và tài khoản dịch vụ có phạm vi hạn chế. Kiểm tra cả hành vi cho phép lẫn từ chối, không chỉ một trường hợp thành công.

## 6. Checklist cho danh sách, tìm kiếm và suy luận thông tin

- [ ] Bộ lọc quyền được áp dụng trước khi tính tổng, phân trang hoặc tổng hợp trong phạm vi cần bảo vệ.
- [ ] Tìm kiếm không cho phép tra cứu danh tính hoặc quan hệ ngoài mục đích được phép.
- [ ] Endpoint kiểm tra sự tồn tại của tài khoản đã được xem xét nguy cơ tiết lộ.
- [ ] Thông báo lỗi không chứa dữ liệu hồ sơ, câu truy vấn hoặc nội dung cá nhân không cần thiết.
- [ ] Hành vi lỗi, mã trạng thái và nội dung trả về được thiết kế có chủ đích theo rủi ro tiết lộ.
- [ ] Giới hạn khối lượng và tốc độ phù hợp giúp giảm khả năng thu gom hàng loạt.
- [ ] Các tổ hợp truy vấn hoặc nhóm kết quả nhỏ đã được xem xét khả năng suy ra một cá nhân.
- [ ] Dữ liệu tổng hợp không được tự động xem là không thể nhận diện.

Ví dụ, API không trả hồ sơ của người ngoài phạm vi nhưng vẫn cho biết chính xác họ tồn tại, thuộc lớp nào hoặc có kết quả học tập ở mức nào qua bộ đếm. Đó vẫn có thể là tiết lộ cần xem xét.

Giới hạn tốc độ chỉ hạn chế một kiểu khai thác. Nó không thay thế phân quyền, giảm trường dữ liệu hay thiết kế lại kết quả. Tương tự, chọn cùng một mã lỗi cho nhiều tình huống chỉ là một quyết định thiết kế; phải kiểm tra xem nội dung và các hành vi khác có còn làm lộ thông tin không.

## 7. Checklist về minh bạch và lựa chọn của người dùng

- [ ] Luồng giao diện hoặc tài liệu tích hợp giải thích phù hợp về dữ liệu và mục đích API phục vụ.
- [ ] Có thể xác định phiên bản thông báo hoặc điều kiện liên quan khi cần đối chiếu.
- [ ] Nếu có lựa chọn xử lý, trạng thái được lưu ở nguồn có thẩm quyền và truyền đến các thành phần cần thực thi.
- [ ] Lựa chọn không chỉ thay đổi giao diện trong khi API vẫn tiếp tục luồng xử lý đã bị từ chối.
- [ ] Thay đổi hoặc rút lại lựa chọn được xử lý trên các luồng tương ứng, bao gồm tác vụ nền và hàng đợi khi cần.
- [ ] Không suy rộng một lựa chọn cho mục đích này sang các mục đích khác.
- [ ] Hành vi khi không đọc được trạng thái lựa chọn đã được quyết định rõ theo bối cảnh, tránh mặc nhiên cho phép mọi xử lý.
- [ ] Dịch vụ phía sau nhận đúng phạm vi lựa chọn thay vì chỉ nhận một cờ chung không thể giải thích.

Ví dụ, người dùng từ chối phân tích tùy chọn nhưng API vẫn chuyển toàn bộ sự kiện học tập sang công cụ phân tích. Một màn hình lưu lựa chọn thành công không chứng minh luồng dữ liệu phía sau đã thay đổi đúng.

**Cách kiểm tra:** thay đổi lựa chọn bằng tài khoản kiểm thử và quan sát hành vi của các endpoint, tác vụ nền và bên nhận liên quan. Ghi rõ thời điểm trạng thái có hiệu lực và phần chưa được kiểm tra.

## 8. Checklist cho log, trace, lỗi và môi trường phát triển

- [ ] Đã xác định rõ trường nào được ghi ở gateway, ứng dụng, middleware và công cụ theo dõi.
- [ ] Không ghi nguyên request hoặc response theo mặc định khi chứa dữ liệu cá nhân không cần thiết.
- [ ] Token, mật khẩu, bí mật và thông tin định danh nhạy cảm được loại bỏ hoặc che phù hợp.
- [ ] Cơ chế che dữ liệu hoạt động cả với lỗi, retry, tệp đính kèm và cấu trúc lồng nhau.
- [ ] Dữ liệu trong thông báo lỗi và báo cáo ngoại lệ không vô tình đi tới nhà cung cấp ngoài phạm vi.
- [ ] Mã tương quan được sử dụng phù hợp, có quản lý khả năng liên kết với cá nhân.
- [ ] Quyền truy cập và thời hạn lưu giữ log được xác định theo mục đích vận hành.
- [ ] Dữ liệu sản xuất không được sao chép tùy tiện vào máy phát triển, tài liệu ví dụ hoặc môi trường thử nghiệm.
- [ ] Việc bật chẩn đoán chi tiết có phạm vi, thời hạn và người chịu trách nhiệm.

Băm một định danh ổn định không tự động khiến log trở thành dữ liệu không thể nhận diện. Nếu có thể liên kết nhiều hoạt động của cùng người hoặc đối chiếu với nguồn khác, vẫn cần đánh giá và quản lý rủi ro tương ứng.

**Cách kiểm tra:** gửi một bộ dữ liệu giả lập có các dấu hiệu dễ nhận biết, gây một số lỗi dự kiến và kiểm tra các nguồn log được phép truy cập trong phạm vi rà soát. Nếu dấu hiệu xuất hiện ở nơi không cần thiết, xác định lớp tạo bản sao và sửa tại nguồn. Không dùng dữ liệu thật nhạy cảm để chứng minh rằng hệ thống đang ghi quá nhiều.

## 9. Checklist cache, lưu giữ, sửa và xóa dữ liệu

### 9.1. Cache và dữ liệu tạm

- [ ] Phản hồi có dữ liệu cá nhân có chính sách cache phù hợp với người dùng và thiết kế dịch vụ.
- [ ] Khóa cache phân biệt đúng tổ chức, người dùng, quyền và các điều kiện làm thay đổi nội dung.
- [ ] Không tái sử dụng phản hồi của người này cho người khác vì cache chung thiếu phạm vi.
- [ ] Khi dữ liệu hoặc quyền thay đổi, có cơ chế hết hạn hoặc vô hiệu hóa phù hợp.
- [ ] Tệp xuất, tệp tạm, nội dung hàng đợi và hàng đợi lỗi có thời hạn lưu giữ.
- [ ] Link tải tệp có phạm vi truy cập và thời hạn phù hợp; token trong link được bảo vệ.

Một header cache đúng chưa đủ nếu ứng dụng tự lưu phản hồi ở lớp khác. Cần kiểm tra nơi dữ liệu thực sự được lưu, bao gồm gateway, CDN nếu có, cache ứng dụng và ứng dụng phía gọi thuộc phạm vi quản lý.

### 9.2. Lưu giữ và thực hiện quyền

- [ ] Dữ liệu API tạo ra có nhóm lưu giữ, mốc tính hạn và hành động sau hạn rõ ràng.
- [ ] Sửa dữ liệu được truyền tới các bản sao cần cập nhật để tránh tiếp tục dùng dữ liệu sai.
- [ ] Có thể xác định dữ liệu liên quan đến một chủ thể trong phạm vi cần đáp ứng yêu cầu.
- [ ] Hành vi xóa, hạn chế xử lý hoặc giữ lại theo quyết định được thiết kế rõ.
- [ ] Không xem việc vô hiệu hóa tài khoản hoặc ẩn bản ghi là bằng chứng đã xóa mọi dữ liệu.
- [ ] Tác vụ bất đồng bộ có trạng thái, cơ chế thử lại và đường xử lý lỗi.
- [ ] Cơ chế phục hồi hoặc phát lại sự kiện không vô tình khôi phục dữ liệu đã phải loại khỏi hệ thống hoạt động.
- [ ] Phản hồi cho người yêu cầu phù hợp với kết quả đã xác minh và các giới hạn còn lại.

Nếu API trả `202 Accepted` cho một yêu cầu xóa, điều đó thường thể hiện yêu cầu đã được tiếp nhận để xử lý; cần có cách theo dõi kết quả cuối cùng theo thiết kế. Không dùng phản hồi tiếp nhận để chứng minh toàn bộ dữ liệu đã được xử lý xong.

Bằng chứng nên cho biết các kho đã được bao phủ, kết quả từng phần và lỗi còn mở. Với bản sao lưu, cần xác định giới hạn sử dụng, thời hạn và hành vi khi phục hồi; không chỉ kiểm tra cơ sở dữ liệu chính.

## 10. Checklist chia sẻ, tích hợp và webhook

- [ ] Đã biết các bên nhận dữ liệu trực tiếp và gián tiếp trong phạm vi API.
- [ ] Mỗi bên nhận có mục đích, tập dữ liệu và phạm vi truy cập được xác định.
- [ ] Điều kiện sử dụng, lưu giữ và xử lý tiếp đã được xem xét phù hợp với quan hệ và yêu cầu áp dụng.
- [ ] Webhook hoặc sự kiện chỉ mang các trường cần thiết cho bên nhận tương ứng.
- [ ] Bên nhận và địa chỉ đích được quản lý, không để người gọi tùy tiện chuyển dữ liệu của người khác tới nơi không được phép.
- [ ] Khi quyền, quan hệ hoặc tích hợp bị thu hồi, các lần truyền mới và hàng đợi liên quan được xử lý phù hợp.
- [ ] Retry không gửi lại dữ liệu cá nhân quá lâu hoặc đến bên nhận đã không còn quyền.
- [ ] Thông báo lỗi và công cụ hỗ trợ tích hợp không tạo bản sao payload ngoài dự kiến.
- [ ] Yêu cầu sửa, xóa hoặc hạn chế xử lý có đường phối hợp với bên nhận khi cần.

Thành công của webhook chỉ cho biết một giai đoạn truyền đã hoàn thành theo giao thức hoặc thiết kế. Nó không tự chứng minh bên nhận sử dụng đúng mục đích hoặc xóa đúng hạn. Cần kết hợp thiết kế kỹ thuật, quản lý quan hệ và cách kiểm tra phù hợp.

Với API đối tác, quyền truy cập thường thay đổi theo thời gian. Một khóa được cấp hợp lệ từ năm trước không đủ để chứng minh mọi luồng hiện tại vẫn nằm trong mục đích và phạm vi đã thống nhất.

## 11. Checklist đánh giá thay đổi và sẵn sàng phát hành

- [ ] Endpoint hoặc thay đổi mới đã được đối chiếu với bản đồ dữ liệu hiện tại.
- [ ] Các thay đổi về mục đích, loại dữ liệu, quy mô, nhóm người dùng hoặc bên nhận được nhận diện.
- [ ] Đã sàng lọc nhu cầu đánh giá tác động quyền riêng tư theo quy trình áp dụng.
- [ ] Những rủi ro chưa giảm được có người quyết định và cơ sở được ghi nhận.
- [ ] Tiêu chí kiểm tra gồm cả việc cho phép đúng, từ chối đúng và không tạo bản sao ngoài ý muốn.
- [ ] Có cơ chế phát hiện sai lệch và người xử lý sau phát hành.
- [ ] Phương án dừng, thu hẹp hoặc hoàn tác luồng dữ liệu được xem xét theo mức rủi ro.
- [ ] Phiên bản cũ, tài liệu mẫu và mã tích hợp liên quan được xử lý khi thay đổi hành vi.
- [ ] Những điểm chưa xác minh có phạm vi và kế hoạch xử lý rõ, không bị chuyển thành kết luận đạt.

Việc một API phục vụ trẻ em, xử lý dữ liệu nhạy cảm, kết hợp nhiều nguồn hoặc mở rộng theo dõi có thể làm tăng nhu cầu đánh giá sâu hơn trong bối cảnh cụ thể. Checklist hỗ trợ nhận diện, nhưng không thay thế một đánh giá tác động khi quy trình và yêu cầu áp dụng đòi hỏi việc đó.

## 12. Ví dụ rà soát một API tiến độ học tập

Giả sử có endpoint:

```http
GET /v1/learners/{learnerId}/progress
```

Mục đích là giúp học viên xem tiến độ của chính mình và giúp giảng viên theo dõi học viên thuộc lớp đang phụ trách. Phạm vi rà soát gồm dịch vụ API, nguồn tiến độ, cache phản hồi và log ứng dụng.

### 12.1. Lập danh mục trường

| Trường | Cần cho học viên? | Cần cho giảng viên? | Quyết định minh họa |
|---|---|---|---|
| Mã tham chiếu người học | Có, nếu cần liên kết giao diện | Có, trong phạm vi lớp | Dùng mã có mục đích rõ; vẫn bảo vệ khả năng liên kết |
| Tiến độ từng khóa | Có | Có, cho khóa phụ trách | Lọc theo quan hệ và phạm vi khóa |
| Email liên hệ | Không cần cho màn hình tiến độ | Chưa chứng minh cần thiết ở endpoint này | Loại khỏi phản hồi này |
| Ghi chú hỗ trợ nội bộ | Không | Không trong mục đích đã nêu | Không đưa vào serializer |
| Điểm đánh giá suy ra | Chưa nằm trong mục đích hiện tại | Chưa được xác định | Không thêm chỉ vì dữ liệu đã có |

### 12.2. Kiểm tra một số tình huống trọng yếu

| Tình huống | Kết quả cần có trong ví dụ | Bằng chứng kiểm tra |
|---|---|---|
| Học viên gọi cho chính mình | Chỉ nhận tiến độ thuộc phạm vi được phép | Request và response giả lập; kết quả đối chiếu trường |
| Học viên đổi mã sang người khác | Không nhận tiến độ của người khác | Kết quả gọi chéo đối tượng |
| Giảng viên gọi cho học viên lớp khác | Không nhận dữ liệu ngoài quan hệ phụ trách | Kiểm tra quyền theo lớp |
| Quyền phụ trách đã bị thu hồi | Hành vi phản ánh việc thu hồi theo thiết kế | Kiểm tra quyền và cache sau thay đổi |
| API gặp lỗi nguồn dữ liệu | Không trả thông tin hồ sơ trong lỗi | Kiểm tra phản hồi và log lỗi |
| Gọi nhiều người qua endpoint batch | Không vượt giới hạn của từng đối tượng | Kiểm tra từng đối tượng và kết quả tổng hợp |

### 12.3. Pseudocode cho cách giới hạn dữ liệu

```text
caller = authenticate(request)
context = loadTrustedContext(caller)
subject = resolveLearner(request.path.learnerId)

relationship = determineRelationship(context, subject)
authorizeProgressAccess(context, relationship, subject)

allowedCourses = resolveAllowedCourses(context, relationship)
progress = readProgress(subject, allowedCourses)

response = selectApprovedProgressFields(progress)
recordMinimalOperationalEvent(context, outcome="allowed")
return responseWithReviewedCachePolicy(response)
```

Đây là mô tả logic, không phải mã có thể dùng trực tiếp. Quyền được xác định từ ngữ cảnh máy chủ và quan hệ đã kiểm chứng. Một tham số như `purpose=teaching` do phía gọi gửi lên không tự tạo quyền xem dữ liệu. Danh mục trường trả về được chọn rõ ràng thay vì dựa vào việc phía giao diện tự bỏ qua các trường dư.

Nếu kết quả rà soát cho thấy cache dùng khóa chỉ theo `learnerId`, cần kiểm tra liệu nội dung có thay đổi theo người gọi và phạm vi khóa hay không. Nếu có, hai người gọi có quyền khác nhau có thể nhận cùng phản hồi đã cache. Hướng sửa phải xuất phát từ thiết kế nội dung, khóa cache, kiểm tra quyền và cơ chế vô hiệu hóa; không chỉ thêm một chú thích trong tài liệu.

## 13. Ghi phát hiện để có thể sửa và kiểm tra lại

Mỗi phát hiện nên mô tả được:

1. Hành vi quan sát và endpoint hoặc thành phần liên quan.
2. Dữ liệu, nhóm người và mục đích bị ảnh hưởng.
3. Kịch bản tác động có cơ sở, cùng điểm còn chưa biết.
4. Yêu cầu hoặc cam kết chưa được đáp ứng.
5. Biện pháp sửa, chủ sở hữu và thời điểm xử lý.
6. Tiêu chí kiểm tra lại và bằng chứng cần lưu.

Ví dụ:

> **Phát hiện:** phản hồi tiến độ có trường email và ghi chú hỗ trợ nội bộ dù màn hình chỉ cần tiến độ khóa học. Hai trường xuất hiện trong response kiểm thử và trong log chẩn đoán. **Tác động:** người gọi được phép xem tiến độ có thể nhận thêm thông tin ngoài mục đích; nhân sự có quyền đọc log cũng có thể tiếp cận dữ liệu đó. **Hành động:** giới hạn serializer theo danh mục trường đã xác định, điều chỉnh log và đánh giá phạm vi bản sao đã tạo. **Kiểm tra lại:** xác nhận cả response thành công, response lỗi và log liên quan không còn chứa các trường ngoài phạm vi.

Cần phân biệt lỗi đã xác nhận với giả thuyết. Nếu chưa xem được hệ thống log, hãy ghi “chưa xác minh việc ghi log”, thay vì khẳng định chắc chắn dữ liệu không bị ghi hoặc chắc chắn đã bị tiết lộ.

Mức ưu tiên sửa nên dựa trên tác động, phạm vi, khả năng tiếp tục phát sinh và mức bất định. Những phát hiện như truy cập chéo tổ chức, truyền dữ liệu đến sai bên hoặc tiếp tục xử lý trái với quyết định áp dụng có thể cần chặn hoặc thu hẹp phát hành trong phạm vi liên quan. Cách quyết định và thẩm quyền cần được xác định trong quy trình của tổ chức.

## 14. Điều kiện hoàn tất và duy trì sau phát hành

Một lần rà soát có thể được coi là hoàn tất trong phạm vi xác định khi:

- Phạm vi, phiên bản, mục đích và luồng dữ liệu đã được ghi rõ.
- Các mục trọng yếu có bằng chứng; phần không áp dụng và phần chưa xác minh được giải thích.
- Các phát hiện cần sửa trước phát hành đã được xử lý và kiểm tra lại.
- Rủi ro còn lại và giới hạn kết luận được trình bày đúng cho người có thẩm quyền.
- Chủ sở hữu và cơ chế theo dõi sau phát hành đã được xác định.
- Bản đồ dữ liệu, tài liệu tích hợp và yêu cầu vận hành liên quan đã được cập nhật.

Hồ sơ rà soát cũng phải được giảm dữ liệu, phân quyền và lưu giữ phù hợp. Ưu tiên dữ liệu giả lập và kết quả kiểm tra thay vì chụp toàn bộ hồ sơ cá nhân vào phiếu công việc.

Rà soát lại khi thêm trường, thêm mục đích, thay đổi phạm vi người gọi, mở endpoint batch hoặc xuất dữ liệu, tích hợp nhà cung cấp mới, thay đổi cache hoặc phát hiện sự cố liên quan. Một API đã từng được kiểm tra không mặc nhiên phù hợp với mọi thay đổi về sau.

Trước khi kết luận, hãy thử trả lời bốn câu bằng bằng chứng: **API cần dữ liệu gì, ai được nhận phần nào, dữ liệu còn xuất hiện ở đâu và tổ chức kiểm chứng việc sửa hoặc xóa ra sao?** Nếu chưa trả lời được một câu, đó là điểm cần làm rõ trong lộ trình áp dụng quyền riêng tư của API.