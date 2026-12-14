# Kiểm thử tương thích giữa môi trường, phiên bản hoặc nền tảng

> **Các loại kiểm thử** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Kiểm thử tương thích đánh giá khả năng phần mềm hoạt động đúng trong những môi trường, phiên bản, nền tảng và cấu hình mà sản phẩm dự kiến hỗ trợ. Một tính năng có thể chạy tốt trên máy phát triển nhưng gặp lỗi trên trình duyệt khác, hệ điều hành cũ, thiết bị cấu hình thấp hoặc phiên bản dịch vụ phụ thuộc khác. Bài học hướng dẫn xác định ma trận tương thích, chọn tổ hợp đại diện theo rủi ro, chuẩn bị môi trường và dữ liệu, thiết kế test case, ghi nhận lỗi và diễn giải giới hạn kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục tiêu và phạm vi của **kiểm thử tương thích (compatibility testing)**.
2. Phân biệt tương thích giữa môi trường, phiên bản, nền tảng, thiết bị, cấu hình và các thành phần phần mềm.
3. Phân biệt kiểm thử tương thích với kiểm thử khả chuyển, kiểm thử tích hợp và kiểm thử khả dụng.
4. Xây dựng ma trận nền tảng và phiên bản dựa trên phạm vi hỗ trợ chính thức, dữ liệu sử dụng và rủi ro.
5. Chọn tổ hợp kiểm thử đại diện bằng phân tích rủi ro, phân vùng tương đương và kỹ thuật pairwise khi phù hợp.
6. Chuẩn bị môi trường, thiết bị, dữ liệu, cấu hình và cách ghi nhận bằng chứng cho kiểm thử tương thích.
7. Thiết kế test case cho trình duyệt, hệ điều hành, thiết bị, phiên bản ứng dụng, API, database và cấu hình mạng.
8. Phân tích lỗi chỉ xuất hiện ở một môi trường hoặc tổ hợp phiên bản cụ thể.
9. Lập báo cáo nêu rõ nền tảng đã kiểm tra, kết quả, giới hạn và rủi ro còn lại.

## 1. Tình huống mở đầu: chạy tốt trên máy này, lỗi trên máy khác

Một cửa hàng trực tuyến phát hành trang thanh toán mới. Nhóm phát triển kiểm tra trên máy tính của mình, dùng trình duyệt hiện đại và kết nối mạng ổn định. Các luồng chính đều hoạt động: người dùng thêm sản phẩm, nhập địa chỉ và thanh toán.

Sau khi phát hành cho nhóm khách hàng rộng hơn, bộ phận hỗ trợ nhận được phản ánh:

- Trên một số phiên bản trình duyệt, nút xác nhận thanh toán không phản hồi.
- Trên điện thoại có màn hình nhỏ, phần tổng tiền che mất nút tiếp tục.
- Trên một hệ điều hành cũ, phông chữ làm lệch bố cục.
- Với một phiên bản ứng dụng di động cũ, API mới trả về trường dữ liệu mà ứng dụng không hiểu.
- Một số thiết bị dùng mạng chậm hiển thị trạng thái thanh toán không nhất quán khi người dùng thử lại.

Không nhất thiết logic thanh toán trung tâm bị sai trong mọi trường hợp. Vấn đề có thể nằm ở cách trình duyệt xử lý JavaScript, khác biệt CSS, kích thước màn hình, hỗ trợ tính năng của hệ điều hành, hợp đồng API hoặc hành vi khi mạng không ổn định.

Nhóm đã kiểm tra chức năng thanh toán, nhưng chưa có đủ bằng chứng về khả năng hoạt động trên các môi trường được hỗ trợ. Đây là lúc **kiểm thử tương thích** trở nên cần thiết.

Hãy phân biệt hai câu hỏi:

- **Kiểm thử chức năng:** hành vi thanh toán có đúng quy tắc không?
- **Kiểm thử tương thích:** hành vi đó có tiếp tục đúng trên các nền tảng, phiên bản và cấu hình mà sản phẩm cam kết hỗ trợ không?

Một tính năng chỉ có giá trị khi người dùng mục tiêu có thể sử dụng nó trong môi trường dự kiến.

## 2. Kiểm thử tương thích là gì?

**Kiểm thử tương thích (compatibility testing)** là loại kiểm thử đánh giá liệu phần mềm có hoạt động đúng và phù hợp khi chạy cùng các môi trường, nền tảng, phiên bản, cấu hình hoặc thành phần khác nhau hay không.

Tùy sản phẩm, các chiều tương thích có thể gồm:

- Trình duyệt và phiên bản trình duyệt.
- Hệ điều hành và phiên bản hệ điều hành.
- Thiết bị, kiến trúc CPU, bộ nhớ và kích thước màn hình.
- Phiên bản ứng dụng, thư viện, runtime và framework.
- Database, driver, middleware và hệ thống phụ trợ.
- API hoặc dịch vụ bên ngoài.
- Cấu hình mạng, proxy, chứng chỉ và giao thức.
- Ngôn ngữ, locale, múi giờ, định dạng số và tiền tệ.
- Cấu hình cài đặt, nâng cấp và coexistence với phần mềm khác.

Mục tiêu là xác nhận phần mềm đáp ứng hành vi, yêu cầu và giới hạn đã xác định trong các tổ hợp môi trường có ý nghĩa.

### 2.1. Tương thích không có nghĩa mọi nơi đều giống hệt nhau

Một website có thể hiển thị hơi khác giữa các trình duyệt nhưng vẫn tương thích nếu khác biệt nằm trong giới hạn thiết kế được chấp nhận và người dùng hoàn thành tác vụ bình thường.

Ngược lại, một khác biệt nhỏ về hiển thị có thể là lỗi nghiêm trọng nếu nó che nút thanh toán, làm mất thông tin quan trọng hoặc khiến người dùng không thể thao tác.

Vì vậy, tiêu chí tương thích cần xuất phát từ:

- Nền tảng và phiên bản được hỗ trợ.
- Hành vi và thuộc tính chất lượng cần giữ ổn định.
- Giới hạn khác biệt được chấp nhận.
- Tác động đến người dùng và nghiệp vụ.
- Mức rủi ro nếu môi trường không tương thích.

Không nên kết luận tương thích chỉ vì trang “mở được” hoặc không xuất hiện thông báo lỗi.

### 2.2. Tương thích là một thuộc tính có phạm vi

Không có phép thử nào chứng minh phần mềm tương thích với mọi thiết bị, phiên bản và cấu hình có thể tồn tại. Nhóm cần xác định ma trận hỗ trợ và chọn phạm vi kiểm tra phù hợp.

Ví dụ, nếu sản phẩm chỉ cam kết hỗ trợ hai phiên bản hệ điều hành gần nhất và một tập trình duyệt được công bố, phạm vi tương thích cần dựa trên cam kết đó. Những nền tảng ngoài phạm vi có thể được đánh giá riêng như thông tin tham khảo, nhưng không được dùng để khẳng định hoặc phủ nhận cam kết hỗ trợ.

## 3. Những chiều tương thích thường gặp

### 3.1. Tương thích trình duyệt

Đối với website và ứng dụng web, cần xem xét:

- Trình duyệt và phiên bản.
- Engine kết xuất và cách diễn giải HTML/CSS.
- Hỗ trợ JavaScript và API của trình duyệt.
- Cookie, session, storage và chính sách quyền riêng tư.
- Font, layout, media, video và âm thanh.
- Quyền camera, microphone, vị trí hoặc thông báo nếu sản phẩm dùng.
- Cơ chế tải xuống, upload và in.
- Extension hoặc thiết lập bảo mật có ảnh hưởng đến hành vi, nếu nằm trong phạm vi hỗ trợ.

Ví dụ: giao diện hoạt động trên trình duyệt A nhưng nút xác nhận bị che trên trình duyệt B vì cách tính chiều cao viewport khác nhau. Đây là vấn đề tương thích giao diện. Nếu JavaScript sử dụng một API không có ở phiên bản trình duyệt được hỗ trợ, chức năng có thể không chạy.

Không nên chỉ ghi “kiểm thử Chrome và Firefox”. Cần xác định phiên bản hoặc dải phiên bản, hệ điều hành, thiết bị và các điều kiện cần thiết để kết quả có thể tái hiện.

### 3.2. Tương thích hệ điều hành

Phần mềm có thể chịu ảnh hưởng bởi:

- Cách quản lý file và đường dẫn.
- Quyền truy cập và sandbox.
- Cơ chế tiến trình, dịch vụ nền và thông báo.
- Hỗ trợ API hệ điều hành.
- Cài đặt chứng chỉ, mạng và proxy.
- Font, locale và phương thức nhập.
- Khác biệt giữa phiên bản hệ điều hành.
- Chính sách tiết kiệm pin hoặc giới hạn chạy nền.

Ví dụ: ứng dụng desktop lưu file theo đường dẫn hợp lệ trên một hệ điều hành nhưng lỗi trên hệ điều hành khác do khác quy tắc phân biệt chữ hoa/chữ thường hoặc ký tự đường dẫn.

Với ứng dụng di động, cần cân nhắc quyền, vòng đời ứng dụng, giới hạn nền, thông báo và thay đổi chính sách giữa các phiên bản hệ điều hành.

### 3.3. Tương thích thiết bị và phần cứng

Các yếu tố có thể ảnh hưởng:

- Kích thước và độ phân giải màn hình.
- Tỷ lệ pixel, hướng màn hình và mật độ hiển thị.
- CPU, kiến trúc và khả năng xử lý.
- RAM, dung lượng lưu trữ và giới hạn tài nguyên.
- GPU, driver và tăng tốc phần cứng.
- Camera, cảm biến, GPS, NFC, Bluetooth hoặc thiết bị ngoại vi.
- Bàn phím, chuột, màn hình cảm ứng và công nghệ hỗ trợ.
- Máy in, máy quét hoặc thiết bị chuyên dụng.

Một ứng dụng có thể hoạt động trên điện thoại cấu hình cao nhưng bị dừng trên thiết bị cấu hình thấp vì dùng quá nhiều bộ nhớ. Một giao diện có thể không che khuất nội dung trên màn hình lớn nhưng tràn hoặc chồng lấn trên màn hình nhỏ.

### 3.4. Tương thích phiên bản phần mềm

Cần xem xét quan hệ giữa các phiên bản:

- Phiên bản ứng dụng mới với hệ điều hành cũ.
- Phiên bản ứng dụng cũ với backend mới.
- Phiên bản thư viện mới với framework hiện tại.
- Database mới với driver cũ.
- File dữ liệu cũ với ứng dụng mới.
- Cấu hình cũ sau khi nâng cấp.

Có hai hướng thường gặp:

**Backward compatibility (tương thích ngược):** phiên bản mới tiếp tục hỗ trợ dữ liệu, API, cấu hình hoặc hành vi đã được phiên bản cũ cung cấp theo cam kết.

Ví dụ: backend phiên bản mới vẫn chấp nhận request từ ứng dụng di động phiên bản cũ đang còn được hỗ trợ.

**Forward compatibility (tương thích xuôi):** thành phần hoặc phiên bản hiện tại có thể xử lý một cách an toàn dữ liệu hoặc thay đổi đến từ phiên bản mới hơn theo thiết kế đã xác định.

Ví dụ: ứng dụng cũ bỏ qua một trường tùy chọn mới trong response API thay vì bị lỗi khi gặp trường chưa biết. Đây là hành vi cần được thiết kế và kiểm tra, không phải điều tự nhiên luôn xảy ra.

Tương thích ngược và tương thích xuôi phải được định nghĩa theo hợp đồng và chính sách phiên bản cụ thể. Không phải mọi thay đổi đều phải tương thích vô thời hạn.

### 3.5. Tương thích thư viện, runtime và framework

Ứng dụng thường phụ thuộc vào:

- Runtime như môi trường chạy ngôn ngữ.
- Framework frontend/backend.
- Thư viện giao diện và tiện ích.
- Driver database.
- SDK của nhà cung cấp.
- Plugin và module mở rộng.
- Phiên bản package hoặc dependency bắc cầu.

Một bản nâng cấp thư viện có thể thay đổi mặc định, bỏ API cũ hoặc thay đổi cách xử lý lỗi. Kiểm thử tương thích cần xác nhận ứng dụng hoạt động với tổ hợp phiên bản được hỗ trợ, đồng thời xem xét rủi ro khi dependency thay đổi.

### 3.6. Tương thích database và middleware

Các khác biệt có thể xuất hiện ở:

- Phiên bản database engine.
- Driver và connection pool.
- Kiểu dữ liệu, collation và encoding.
- Cách xử lý transaction và isolation.
- Hàm SQL, cú pháp và execution plan.
- Giới hạn kết nối và timeout.
- Message broker, cache và middleware.
- Cấu hình backup, restore và migration.

Ví dụ: truy vấn chạy trên một phiên bản database nhưng dùng cú pháp hoặc hành vi không có ở phiên bản khác. Hoặc collation khác nhau khiến so sánh chuỗi và sắp xếp kết quả thay đổi.

### 3.7. Tương thích API và dịch vụ bên ngoài

Một hệ thống có thể giao tiếp với nhiều dịch vụ. Cần kiểm tra:

- Phiên bản API và schema.
- Trường bắt buộc, tùy chọn và trường mới.
- Mã phản hồi và định dạng lỗi.
- Cơ chế xác thực và chứng chỉ.
- Giới hạn tốc độ, timeout và retry.
- Thứ tự sự kiện hoặc callback.
- Tính tương thích giữa client cũ và server mới.
- Chính sách ngừng hỗ trợ phiên bản.

Ví dụ: backend bổ sung trường response mới. Client cũ phải xử lý theo hợp đồng đã thiết kế. Ngược lại, nếu backend xóa trường mà client cũ vẫn cần, đây có thể là thay đổi phá vỡ tương thích.

### 3.8. Tương thích mạng và cấu hình

Cần xem xét các điều kiện như:

- Băng thông thấp hoặc độ trễ cao.
- Mất kết nối và kết nối lại.
- Proxy, VPN hoặc firewall.
- DNS và chứng chỉ TLS.
- IPv4/IPv6 nếu được hỗ trợ.
- Cấu hình timeout và retry.
- Múi giờ, ngôn ngữ và định dạng vùng.
- Cấu hình feature flag và biến môi trường.

Một chức năng có thể chạy tốt trong mạng nội bộ nhưng lỗi khi đi qua proxy doanh nghiệp. Một giao dịch có thể hiển thị thời gian sai nếu hệ thống dùng múi giờ khác nhau.

### 3.9. Tương thích locale và ngôn ngữ

Các chiều cần chú ý:

- Ngôn ngữ và bộ ký tự.
- Font và cách ngắt dòng.
- Định dạng ngày, giờ và múi giờ.
- Dấu thập phân, dấu phân cách hàng nghìn.
- Định dạng tiền tệ và quy tắc làm tròn.
- Sắp xếp và tìm kiếm theo locale.
- Hướng chữ từ phải sang trái nếu hỗ trợ.
- Độ dài chuỗi sau dịch và khả năng hiển thị.

Ví dụ: số tiền 1.234,56 có thể được hiểu khác 1,234.56 tùy locale. Nếu hệ thống dùng định dạng hiển thị làm dữ liệu tính toán, kết quả có thể sai.

## 4. Phân biệt compatibility với các loại kiểm thử gần nhau

### 4.1. Compatibility testing và portability testing

**Compatibility testing** tập trung vào việc phần mềm hoạt động phù hợp khi được dùng cùng các môi trường, phiên bản hoặc thành phần khác nhau trong phạm vi xác định.

**Portability testing (kiểm thử khả chuyển)** tập trung vào khả năng chuyển phần mềm sang môi trường khác, cài đặt hoặc thích nghi với môi trường đích với mức công sức và thay đổi chấp nhận được.

Ví dụ:

- Kiểm tra website hiện tại trên các trình duyệt được hỗ trợ: tương thích.
- Kiểm tra ứng dụng có thể chuyển từ một hệ điều hành sang hệ điều hành khác mà không cần thay đổi lớn: khả chuyển.

Hai khái niệm có thể liên quan nhưng câu hỏi và tiêu chí đánh giá khác nhau.

### 4.2. Compatibility testing và interoperability testing

**Interoperability testing (kiểm thử khả năng tương tác)** tập trung vào khả năng các hệ thống hoặc thành phần trao đổi thông tin và sử dụng thông tin đó đúng theo giao diện/hợp đồng.

**Compatibility testing** có phạm vi rộng hơn trong bài học này: ngoài tương tác giữa các hệ thống, nó còn xét trình duyệt, hệ điều hành, phiên bản, thiết bị, cấu hình và coexistence.

Ví dụ:

- Hai dịch vụ trao đổi message đúng schema và xử lý đúng phản hồi: khả năng tương tác.
- Ứng dụng hoạt động trên các phiên bản hệ điều hành và trình duyệt đã công bố: tương thích.

### 4.3. Compatibility testing và integration testing

**Integration testing** đánh giá tương tác giữa các thành phần đã tích hợp. **Compatibility testing** có thể dùng các phép kiểm tra tích hợp để đánh giá hành vi giữa các phiên bản hoặc nền tảng khác nhau.

Ví dụ, kiểm tra backend mới với ứng dụng di động cũ vừa có yếu tố tích hợp, vừa có yếu tố tương thích phiên bản. Phân loại phụ thuộc mục tiêu kiểm thử; các loại kiểm thử không nhất thiết loại trừ nhau.

### 4.4. Compatibility testing và usability testing

Usability testing đánh giá người dùng có thể hiểu, học và hoàn thành tác vụ hay không. Compatibility testing xem phần mềm có hoạt động đúng trên nền tảng và cấu hình được hỗ trợ hay không.

Ví dụ: một màn hình có thể tải được trên điện thoại cũ nhưng chữ quá nhỏ, nút khó chạm và người dùng không hoàn thành tác vụ. Đây có thể là vấn đề khả dụng, đồng thời cũng là vấn đề tương thích thiết bị nếu yêu cầu hiển thị/điều khiển trên thiết bị đó không được đáp ứng.

## 5. Xác định phạm vi tương thích trước khi kiểm thử

Không thể kiểm tra mọi tổ hợp trình duyệt, phiên bản, thiết bị, hệ điều hành, database và cấu hình. Bước đầu tiên là xác định **ma trận hỗ trợ (support matrix)** và rủi ro.

### 5.1. Bắt đầu từ cam kết hỗ trợ chính thức

Thu thập:

- Tài liệu sản phẩm và yêu cầu nền tảng.
- Phiên bản hệ điều hành tối thiểu/tối đa được hỗ trợ.
- Trình duyệt và dải phiên bản.
- Thiết bị và kiến trúc phần cứng.
- Phiên bản API, runtime và database.
- Ma trận hỗ trợ từ nhà cung cấp.
- Chính sách ngừng hỗ trợ và lịch nâng cấp.
- Dữ liệu sử dụng thực tế nếu có và được phép sử dụng.

Không nên tự chọn nền tảng chỉ vì nó có sẵn trên máy tester. Phạm vi phải phản ánh người dùng và cam kết sản phẩm.

### 5.2. Xây dựng ma trận nền tảng

Ví dụ minh họa cho website bán hàng:

| Nhóm | Nền tảng | Phiên bản / cấu hình | Mức ưu tiên |
| --- | --- | --- | --- |
| Desktop browser | Browser A | Hai phiên bản ổn định gần nhất theo chính sách hỗ trợ | Cao |
| Desktop browser | Browser B | Phiên bản hiện hành được hỗ trợ | Cao |
| Mobile browser | Browser C | Phiên bản trên hệ điều hành di động được hỗ trợ | Cao |
| Operating system | OS Desktop X | Phiên bản hiện tại và phiên bản cũ tối thiểu | Cao |
| Mobile OS | OS Mobile Y | Phiên bản tối thiểu và phổ biến trong phạm vi hỗ trợ | Cao |
| Screen size | Small / medium / large | Kích thước đại diện theo thiết kế responsive | Cao |
| Network | Wi-Fi / mobile / slow network | Điều kiện ổn định và điều kiện giới hạn đã định nghĩa | Theo rủi ro |

Tên nền tảng và phiên bản trong bảng là nhãn minh họa, không phải khuyến nghị hỗ trợ cho mọi sản phẩm. Nhóm cần thay bằng danh sách thật trong tài liệu hỗ trợ.

### 5.3. Chọn phiên bản đại diện

Có thể chọn:

- Phiên bản tối thiểu được hỗ trợ.
- Phiên bản phổ biến nhất trong nhóm người dùng.
- Phiên bản mới nhất được hỗ trợ.
- Phiên bản có thay đổi lớn hoặc lịch sử lỗi.
- Phiên bản cũ vẫn còn được sử dụng theo cam kết.
- Phiên bản có rủi ro cao do khác biệt API hoặc runtime.

Không nhất thiết kiểm tra mọi phiên bản trung gian nếu các phiên bản đó có hành vi tương đương và rủi ro thấp. Tuy nhiên, cần có căn cứ để chọn và ghi rõ phần chưa kiểm tra.

### 5.4. Xem xét ma trận tổ hợp

Một website có thể cần xem xét nhiều chiều:

- Browser.
- Browser version.
- Operating system.
- Device class.
- Screen size.
- Locale.
- Network profile.

Nếu có 4 chiều và mỗi chiều có 3 giá trị, số tổ hợp đầy đủ là:

\[
3 \times 3 \times 3 \times 3 = 81
\]

Nếu thêm 4 chiều nữa, số tổ hợp tăng nhanh. Kiểm tra toàn bộ có thể không thực tế.

Nhóm cần ưu tiên tổ hợp rủi ro cao, tổ hợp phổ biến và các cặp tương tác dễ gây lỗi. Có thể sử dụng pairwise testing hoặc kỹ thuật tổ hợp khác để giảm số lượng, nhưng không nên áp dụng máy móc cho các rủi ro mà một tương tác ba hoặc nhiều chiều có thể gây hậu quả lớn.

### 5.5. Phân biệt support matrix với test execution matrix

- **Support matrix:** những nền tảng/phiên bản sản phẩm cam kết hỗ trợ.
- **Test execution matrix:** những tổ hợp thực tế được chọn để kiểm thử trong một vòng cụ thể.

Test execution matrix có thể chỉ bao phủ một phần support matrix do giới hạn nguồn lực. Báo cáo phải thể hiện phần nào đã kiểm tra, phần nào chưa và lý do.

## 6. Lựa chọn tổ hợp kiểm thử theo rủi ro

### 6.1. Những yếu tố nên xem xét

- Tỷ lệ người dùng sử dụng nền tảng.
- Mức độ quan trọng của chức năng trên nền tảng đó.
- Hậu quả nếu chức năng thất bại.
- Mức khác biệt giữa phiên bản.
- Thay đổi gần đây trong code, runtime hoặc dependency.
- Lịch sử lỗi trên nền tảng.
- Mức hỗ trợ từ nhà cung cấp.
- Khả năng tái hiện và khả năng truy cập môi trường.
- Chi phí kiểm thử và chi phí sự cố.

### 6.2. Phân loại tổ hợp

Có thể chia thành:

- **Ưu tiên cao:** nền tảng được dùng nhiều, chức năng cốt lõi, thay đổi lớn hoặc có lịch sử lỗi.
- **Ưu tiên trung bình:** nền tảng được hỗ trợ nhưng ít phổ biến hơn, rủi ro có thể kiểm soát.
- **Ưu tiên thấp:** tổ hợp ít người dùng hoặc khác biệt thấp, nhưng vẫn cần đánh giá theo cam kết hỗ trợ.

Không nên dùng mức phổ biến làm tiêu chí duy nhất. Một nền tảng ít người dùng nhưng phục vụ nhóm khách hàng quan trọng hoặc chức năng có hậu quả cao vẫn có thể cần ưu tiên.

### 6.3. Pairwise testing và giới hạn

Pairwise testing chọn tổ hợp sao cho mọi cặp giá trị giữa các yếu tố được bao phủ ít nhất một lần. Kỹ thuật này có thể giảm số lượng tổ hợp khi nhiều yếu tố tương tác.

Ví dụ yếu tố:

- Browser: A, B.
- OS: X, Y.
- Locale: vi, en.
- Screen: small, large.

Thay vì thử toàn bộ 16 tổ hợp, một bộ pairwise có thể bao phủ các cặp giá trị với ít tổ hợp hơn. Số lượng chính xác phụ thuộc thuật toán và ràng buộc hợp lệ.

Pairwise không bảo đảm phát hiện mọi lỗi do tương tác ba chiều hoặc điều kiện hiếm. Với chức năng thanh toán, bảo mật, dữ liệu hoặc rủi ro cao, cần bổ sung các tổ hợp được chọn theo phân tích chuyên môn.

### 6.4. Dùng phân vùng tương đương và giá trị biên cho phiên bản

Phiên bản có thể được chia thành nhóm tương đương nếu có cùng đặc điểm hỗ trợ hoặc runtime. Ví dụ:

- Phiên bản cũ tối thiểu được hỗ trợ.
- Nhóm phiên bản giữa có cùng engine.
- Phiên bản mới nhất.
- Phiên bản không còn hỗ trợ để xác nhận hành vi thông báo hoặc chặn, nếu nằm trong yêu cầu.

Các điểm biên như phiên bản tối thiểu được hỗ trợ và phiên bản ngay dưới mức tối thiểu thường cần được xem xét. Mục tiêu có thể là xác nhận hỗ trợ đúng ở biên và xử lý rõ ràng khi nền tảng không được hỗ trợ.

## 7. Chuẩn bị môi trường và thiết bị

Kiểm thử tương thích phụ thuộc mạnh vào môi trường. Nếu môi trường không được ghi nhận, kết quả khó tái hiện.

### 7.1. Thiết lập môi trường có kiểm soát

Với mỗi môi trường, ghi:

- Tên thiết bị hoặc máy ảo.
- Model và kiến trúc nếu liên quan.
- Hệ điều hành và bản cập nhật.
- Trình duyệt và phiên bản.
- Runtime, framework, driver và dependency.
- Độ phân giải, kích thước viewport và mật độ hiển thị.
- Locale, múi giờ và ngôn ngữ.
- Cấu hình mạng.
- Phiên bản ứng dụng và backend.
- Các feature flag và cấu hình đặc biệt.

Cần phân biệt môi trường thực, máy ảo, emulator và simulator. Chúng có thể mô phỏng nhiều hành vi nhưng không nhất thiết phản ánh hoàn toàn phần cứng hoặc chính sách của thiết bị thật.

### 7.2. Thiết bị thật, emulator và simulator

| Phương pháp | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Thiết bị thật | Phản ánh phần cứng, cảm biến, driver và hành vi thực tế tốt hơn | Chi phí, số lượng thiết bị và bảo trì cao |
| Emulator | Mô phỏng một số nền tảng/phần cứng và cấu hình | Không đại diện đầy đủ mọi khác biệt phần cứng |
| Simulator | Hữu ích để mô phỏng hành vi phần mềm hoặc giao diện | Có thể không mô phỏng đầy đủ phần cứng và hệ điều hành thực |
| Máy ảo | Tạo nhanh môi trường OS/phiên bản có thể tái lập | Có khác biệt về driver, GPU, thiết bị ngoại vi và hiệu năng |
| Cloud device farm | Mở rộng số thiết bị/phiên bản có thể chạy test | Phụ thuộc nhà cung cấp, quyền truy cập và giới hạn cấu hình |

Nên kết hợp theo rủi ro: chạy rộng trên môi trường mô phỏng cho regression và xác nhận trên thiết bị thật đối với chức năng phụ thuộc phần cứng hoặc có hậu quả cao.

### 7.3. Quản lý môi trường sạch và trạng thái

Một lỗi tương thích có thể bị che bởi cache, cookie, dữ liệu cũ hoặc cấu hình còn sót lại. Cần quy định:

- Cài mới hoặc nâng cấp theo kịch bản.
- Xóa dữ liệu/cache khi cần.
- Tạo trạng thái tài khoản và ứng dụng nhất quán.
- Đồng bộ thời gian.
- Ghi lại cấu hình.
- Khôi phục môi trường sau test.
- Tránh thay đổi nhiều yếu tố cùng lúc khi điều tra lỗi.

## 8. Thiết kế test case tương thích

Test case nên xác định rõ hành vi cần kiểm tra và môi trường áp dụng. Một test case không nhất thiết phải chạy trên tất cả tổ hợp; cần liên kết nó với test execution matrix.

### 8.1. Thành phần test case

Một test case tương thích có thể gồm:

- ID và mục tiêu.
- Căn cứ yêu cầu và phiên bản hỗ trợ.
- Chức năng/hành vi được kiểm tra.
- Nền tảng, phiên bản và cấu hình.
- Tiền điều kiện.
- Dữ liệu.
- Bước thực hiện.
- Kết quả mong đợi.
- Bằng chứng cần thu thập.
- Mức ưu tiên và rủi ro.
- Trạng thái thực thi.

### 8.2. Ví dụ test case trình duyệt

| Trường | Nội dung minh họa |
| --- | --- |
| ID | COMP-WEB-01 |
| Mục tiêu | Xác nhận người dùng hoàn tất thanh toán trên trình duyệt được hỗ trợ |
| Môi trường | Browser B phiên bản được hỗ trợ trên OS Desktop X |
| Tiền điều kiện | Build staging, tài khoản test, giỏ hàng hợp lệ, sandbox sẵn sàng |
| Dữ liệu | Đơn hàng có tổng tiền đã biết |
| Bước | Mở trang, đăng nhập, thêm sản phẩm, thanh toán sandbox |
| Mong đợi | Giao diện hiển thị đầy đủ; thao tác hoàn tất; đơn và giao dịch có trạng thái đúng |
| Bằng chứng | Phiên bản trình duyệt, ảnh, console/network log, mã giao dịch giả lập |

### 8.3. Ví dụ test case phiên bản API

Giả sử ứng dụng di động phiên bản cũ vẫn được hỗ trợ khi backend nâng phiên bản.

| Trường | Nội dung minh họa |
| --- | --- |
| ID | COMP-API-02 |
| Mục tiêu | Xác nhận backend mới vẫn phục vụ client cũ theo hợp đồng |
| Môi trường | Client cũ được hỗ trợ và backend mới |
| Tiền điều kiện | Tài khoản test, dữ liệu response có các trường hiện hành và trường mới tùy chọn |
| Bước | Client cũ gọi endpoint và xử lý response |
| Mong đợi | Client đọc được trường bắt buộc, bỏ qua hoặc xử lý trường mới theo thiết kế, không lỗi luồng |
| Bằng chứng | Request/response đã loại dữ liệu nhạy cảm, phiên bản client/server, log |

Nếu client cũ không được hỗ trợ nữa, tiêu chí có thể là thông báo nâng cấp rõ ràng và không làm mất dữ liệu. Cần dựa trên chính sách sản phẩm đã công bố.

### 8.4. Ví dụ test case nâng cấp dữ liệu

Khi nâng ứng dụng hoặc database, cần kiểm tra:

- Dữ liệu cũ có được đọc đúng không?
- Migration có giữ nguyên giá trị và quan hệ không?
- Rollback có được hỗ trợ hoặc có phương án khôi phục không?
- Phiên bản ứng dụng mới có xử lý dữ liệu cũ không?
- Phiên bản cũ có còn được phép chạy sau migration không?

Không chạy migration trên dữ liệu production thật trong môi trường kiểm thử nếu chưa có quy trình và quyền phù hợp. Dùng dữ liệu test an toàn, có thể tái tạo và dọn dẹp.

## 9. Các nhóm kịch bản tương thích quan trọng

### 9.1. Kiểm tra giao diện và responsive

- Bố cục trên màn hình nhỏ, vừa và lớn.
- Xoay màn hình portrait/landscape.
- Zoom và thay đổi kích thước chữ.
- Font, ký tự đặc biệt và nội dung dài.
- Bàn phím ảo che trường nhập hoặc nút.
- Điều hướng bằng bàn phím và công nghệ hỗ trợ.
- Nội dung không bị cắt, chồng lấn hoặc mất thao tác quan trọng.

Không phải mọi khác biệt pixel đều là defect. Cần xác định tiêu chí hiển thị và tác vụ quan trọng.

### 9.2. Kiểm tra phiên bản cũ và mới

- Cài đặt phiên bản mới trên môi trường có dữ liệu phiên bản cũ.
- Nâng cấp mà không mất dữ liệu hoặc cấu hình được cam kết giữ.
- Mở dữ liệu cũ bằng phiên bản mới.
- Kiểm tra client cũ với backend mới.
- Kiểm tra client mới với backend cũ nếu kiến trúc cho phép.
- Xác nhận thông báo khi phiên bản không còn hỗ trợ.
- Kiểm tra quy trình rollback hoặc khôi phục.

### 9.3. Kiểm tra coexistence

**Coexistence testing** đánh giá phần mềm có thể hoạt động cùng phần mềm khác trong cùng môi trường mà không gây ảnh hưởng không mong muốn hay không.

Ví dụ:

- Ứng dụng desktop có xung đột cổng hoặc file với ứng dụng khác không?
- Hai dịch vụ có tranh chấp tài nguyên hoặc tên tiến trình không?
- Ứng dụng có làm thay đổi cấu hình chung ảnh hưởng phần mềm khác không?
- Cài đặt một phiên bản có làm hỏng phiên bản khác được phép cùng tồn tại không?

Coexistence thường được xem là một khía cạnh của tương thích trong nhiều mô hình chất lượng.

### 9.4. Kiểm tra khả năng tương tác giữa hệ thống

- Trao đổi dữ liệu theo schema.
- Xử lý trường mới, trường thiếu và giá trị không biết.
- Mã hóa và giải mã đúng.
- Xác thực và phân quyền.
- Thứ tự message và callback.
- Timeout, retry và duplicate.
- Tính nhất quán trạng thái giữa các hệ thống.

Khi mục tiêu chính là khả năng trao đổi và sử dụng thông tin, có thể phân loại phép thử là interoperability hoặc integration; đồng thời nó có thể thuộc phạm vi tương thích phiên bản.

### 9.5. Kiểm tra locale và thời gian

- Định dạng ngày/tháng/năm.
- Múi giờ và thời điểm chuyển ngày.
- Dấu thập phân và phân tách hàng nghìn.
- Đơn vị tiền tệ và làm tròn.
- Ký tự có dấu, emoji và font.
- Sắp xếp chuỗi theo ngôn ngữ.
- Thời gian hiển thị giữa client và server.

Ví dụ: một đơn hàng tạo lúc gần nửa đêm theo UTC có thể hiển thị sang ngày khác ở múi giờ địa phương. Cần thống nhất nguồn thời gian và quy tắc hiển thị.

### 9.6. Kiểm tra mạng và điều kiện tài nguyên

- Độ trễ cao.
- Băng thông thấp.
- Mất gói hoặc mất kết nối.
- Chuyển mạng Wi-Fi sang dữ liệu di động.
- Kết nối lại sau timeout.
- Bộ nhớ thấp hoặc CPU bị giới hạn.
- Ứng dụng chuyển nền rồi quay lại.
- Thiết bị lưu trữ gần đầy.

Các kịch bản này có thể giao thoa với kiểm thử hiệu năng, độ tin cậy và khả năng phục hồi. Cần xác định mục tiêu cụ thể để chọn cách phân loại và báo cáo.

## 10. Quy trình thực hiện kiểm thử tương thích

~~~mermaid
flowchart TD
    A["Xác định mục tiêu và cam kết hỗ trợ"] --> B["Lập support matrix"]
    B --> C["Phân tích rủi ro và chọn tổ hợp"]
    C --> D["Chuẩn bị thiết bị, môi trường, dữ liệu"]
    D --> E["Thiết kế test case và expected result"]
    E --> F["Thực thi trên từng tổ hợp"]
    F --> G["So sánh kết quả, thu bằng chứng"]
    G --> H{"Có failure hoặc khác biệt?"}
    H -- "Có" --> I["Tái hiện, phân tích môi trường và nguyên nhân"]
    I --> J["Sửa, cập nhật hoặc xác định giới hạn hỗ trợ"]
    J --> K["Retest và regression"]
    H -- "Không" --> L["Tổng hợp kết quả và giới hạn"]
    K --> L
~~~

### 10.1. Bước 1 — Xác định mục tiêu

Ví dụ: xác nhận luồng đặt hàng hoạt động trên các trình duyệt và thiết bị trong ma trận hỗ trợ của website.

Mục tiêu cần đủ cụ thể để chọn test case và bằng chứng. “Kiểm tra trên nhiều nền tảng” chưa đủ rõ.

### 10.2. Bước 2 — Thu thập căn cứ và ma trận hỗ trợ

Lấy yêu cầu, tài liệu hỗ trợ, chính sách phiên bản, hợp đồng API và dữ liệu sử dụng phù hợp. Ghi rõ nguồn, phiên bản và người xác nhận.

### 10.3. Bước 3 — Phân tích rủi ro và chọn tổ hợp

Chọn nền tảng có người dùng, rủi ro hoặc thay đổi cao. Bổ sung biên phiên bản, thiết bị đặc thù và tổ hợp có khả năng tương tác.

### 10.4. Bước 4 — Chuẩn bị môi trường

Xác nhận thiết bị, phiên bản, cấu hình, tài khoản, dữ liệu, mạng, sandbox và cách ghi log. Kiểm tra trạng thái môi trường trước khi chạy.

### 10.5. Bước 5 — Thiết kế test

Viết test case với expected result rõ, liên kết tới yêu cầu và tổ hợp nền tảng. Dùng dữ liệu giống nhau khi so sánh giữa môi trường để tránh kết luận sai do khác đầu vào.

### 10.6. Bước 6 — Thực thi và thu bằng chứng

Chạy từng tổ hợp theo ma trận. Ghi lại phiên bản, cấu hình, kết quả, thời gian và bằng chứng. Nếu test bị chặn bởi môi trường, đánh dấu blocked theo quy ước thay vì gán lỗi sản phẩm.

### 10.7. Bước 7 — Phân tích khác biệt

Nếu một test chỉ fail trên một nền tảng, kiểm tra:

- Có dùng đúng build không?
- Dữ liệu và tiền điều kiện có giống nhau không?
- Có khác cấu hình, locale, timezone hoặc quyền không?
- Có khác biệt trong browser console, network, log hoặc driver không?
- Lỗi có tái hiện trên thiết bị/môi trường sạch không?
- Có phụ thuộc hoặc phiên bản không được hỗ trợ không?

### 10.8. Bước 8 — Retest và regression

Sau khi sửa, kiểm tra lại tổ hợp gây lỗi. Chạy regression trên các tổ hợp có liên quan vì thay đổi có thể ảnh hưởng nền tảng khác. Với thay đổi chung như nâng thư viện UI hoặc runtime, cần cân nhắc mở rộng ma trận.

### 10.9. Bước 9 — Báo cáo

Nêu rõ support matrix, execution matrix, nền tảng đã chạy, trạng thái, lỗi, phần chưa chạy và giới hạn kết luận. Không viết “tương thích mọi nền tảng” nếu chỉ kiểm tra một vài cấu hình.

## 11. Phân tích và báo cáo lỗi tương thích

### 11.1. Những thông tin cần ghi nhận

Một defect tương thích nên có:

- ID và tiêu đề.
- Build/phiên bản ứng dụng.
- Hệ điều hành và phiên bản.
- Trình duyệt, engine hoặc thiết bị.
- Độ phân giải, cấu hình, locale và mạng nếu liên quan.
- Dữ liệu và tài khoản thử.
- Tiền điều kiện và bước tái hiện.
- Expected result và actual result.
- Ảnh, video, log, trace hoặc console output.
- Kết quả trên tổ hợp đối chứng.
- Tần suất tái hiện và mức độ ảnh hưởng.
- Phạm vi nền tảng có khả năng bị ảnh hưởng.

Tránh đính kèm token, cookie, mật khẩu hoặc dữ liệu cá nhân nhạy cảm vào báo cáo.

### 11.2. Ví dụ defect

> **Tiêu đề:** Nút xác nhận thanh toán bị che trên màn hình nhỏ ở phiên bản trình duyệt được hỗ trợ.  
> **Build:** Web release candidate được ghi mã cụ thể.  
> **Môi trường:** Trình duyệt và phiên bản được hỗ trợ trên hệ điều hành di động, viewport 360 × 640.  
> **Tiền điều kiện:** Giỏ hàng có sản phẩm, người dùng đã đăng nhập và ở bước thanh toán.  
> **Bước tái hiện:** Mở trang thanh toán, cuộn đến phần tổng tiền, mở bàn phím nhập mã giảm giá rồi đóng bàn phím.  
> **Mong đợi:** Nút xác nhận luôn hiển thị hoặc có thể truy cập bằng thao tác cuộn bình thường.  
> **Thực tế:** Nút bị che bởi vùng cố định ở cuối màn hình, người dùng không thể xác nhận.  
> **Đối chứng:** Cùng build trên viewport lớn không tái hiện.  
> **Bằng chứng:** Ảnh/video, viewport, phiên bản browser và log console.  
> **Ảnh hưởng:** Người dùng trên tổ hợp này không hoàn tất được thanh toán.

Báo cáo mô tả điều kiện và hành vi. Không nên kết luận ngay nguyên nhân là CSS, trình duyệt hay hệ điều hành khi chưa điều tra.

### 11.3. Phân biệt lỗi sản phẩm và môi trường kiểm thử

Một test fail không tự động có nghĩa sản phẩm có defect. Có thể do:

- Thiết bị test thiếu quyền hoặc cấu hình sai.
- Sandbox hoặc dịch vụ ngoài không sẵn sàng.
- Phiên bản thực tế ngoài phạm vi hỗ trợ.
- Dữ liệu hoặc tài khoản không phù hợp.
- Cấu hình test không giống môi trường mục tiêu.

Cần xác minh và ghi trạng thái rõ. Nếu không thể phân biệt, ghi nhận là vấn đề cần điều tra thay vì quy kết vội.

## 12. Tự động hóa kiểm thử tương thích

Tự động hóa giúp chạy lặp lại trên nhiều môi trường, nhưng cần chọn đúng loại test và kiểm soát kết quả.

### 12.1. Các phần có thể tự động hóa

- Chạy browser test trên nhiều browser/version trong ma trận.
- Chụp ảnh màn hình và so sánh visual regression.
- Chạy API contract test với client/server version khác nhau.
- Cài đặt, khởi động và smoke test trên nhiều môi trường.
- Chạy test suite trên device farm.
- Kiểm tra schema, dependency và cấu hình.
- Thu thập log, console và network trace.
- Tạo báo cáo theo nền tảng.

### 12.2. Visual regression testing

Visual regression so sánh ảnh chụp giao diện giữa phiên bản hoặc môi trường để phát hiện khác biệt hiển thị.

Cần kiểm soát:

- Kích thước viewport.
- Font và font rendering.
- Dữ liệu động, thời gian và nội dung.
- Trạng thái animation.
- Mức sai khác được chấp nhận.
- Cách xử lý ảnh có nội dung thay đổi hợp lệ.

Một pixel khác biệt không luôn là defect. Cần xem vùng ảnh hưởng và tác động đến nội dung, thao tác hoặc thiết kế.

### 12.3. Tự động hóa đa trình duyệt và thiết bị

Có thể dùng công cụ điều khiển trình duyệt hoặc device farm để chạy cùng test suite trên nhiều tổ hợp. Tuy nhiên:

- Cần kiểm tra phiên bản browser thực tế mà runner sử dụng.
- Không phải mọi thiết bị cloud đều có cấu hình giống thiết bị người dùng.
- Test có thể flaky do timing hoặc tài nguyên chia sẻ.
- Cần quản lý song song để tránh dữ liệu test xung đột.
- Phải giữ bằng chứng gắn với từng tổ hợp.

### 12.4. Giới hạn của tự động hóa

Một bộ test tự động chạy xanh trên năm trình duyệt chỉ chứng minh các kịch bản đã định nghĩa đạt trên năm cấu hình cụ thể. Nó không chứng minh mọi tính năng, mọi phiên bản hoặc mọi thiết bị đều tương thích.

Các đánh giá như khả năng đọc, trải nghiệm thực tế, khả năng truy cập và hành vi phần cứng có thể cần người kiểm thử hoặc người dùng đại diện tham gia.

## 13. Ví dụ xuyên suốt: nâng backend trong khi ứng dụng di động cũ vẫn được hỗ trợ

### 13.1. Bối cảnh

Một nền tảng bán hàng có ứng dụng di động phiên bản cũ đang được khách hàng sử dụng. Backend chuẩn bị nâng cấp và bổ sung trường mới trong response đơn hàng.

Ứng dụng cũ đang đọc các trường:

- Mã đơn.
- Trạng thái.
- Tổng tiền.

Backend mới bổ sung:

- Mã vận chuyển.
- Dự kiến giao hàng.
- Trạng thái chi tiết.

Nhóm cần xác nhận backend mới vẫn phục vụ client cũ theo chính sách tương thích.

### 13.2. Rủi ro cần xem xét

- Client cũ có lỗi khi response chứa trường mới không?
- Backend có đổi kiểu hoặc tên trường cũ không?
- Trường cũ có bị xóa hoặc đổi ý nghĩa không?
- Giá trị trạng thái mới có làm client cũ xử lý sai không?
- Ứng dụng cũ có cần hiển thị thông báo nâng cấp không?
- Client mới có hoạt động với backend cũ trong giai đoạn rollout không?
- Cache hoặc dữ liệu offline có ảnh hưởng không?

### 13.3. Ma trận kiểm thử minh họa

| Client | Backend | Mục tiêu | Kết quả mong đợi |
| --- | --- | --- | --- |
| Phiên bản cũ được hỗ trợ | Backend cũ | Baseline | Luồng đơn hàng hiện tại hoạt động |
| Phiên bản cũ được hỗ trợ | Backend mới | Backward compatibility | Client đọc trường cũ và xử lý trường mới theo thiết kế |
| Phiên bản mới | Backend mới | Luồng mới | Client hiển thị dữ liệu mới đúng |
| Phiên bản mới | Backend cũ | Chỉ khi kiến trúc hỗ trợ | Client xử lý thiếu trường mới theo chính sách |
| Phiên bản quá cũ, ngoài hỗ trợ | Backend mới | Kiểm tra chính sách ngừng hỗ trợ nếu cần | Hiển thị hướng dẫn nâng cấp hoặc hành vi đã công bố |

Không phải mọi cặp client/server đều phải được hỗ trợ. Cần xác định chính sách rollout và ma trận tương thích thực tế.

### 13.4. Test case mẫu

**COMP-MOBILE-API-01 — Client cũ với backend mới**

- Tiền điều kiện: ứng dụng cũ thuộc dải hỗ trợ; backend mới đã triển khai trên staging.
- Dữ liệu: tài khoản có đơn hàng với trạng thái thông thường và trạng thái đặc biệt.
- Bước: mở ứng dụng, tải danh sách đơn, mở chi tiết đơn và làm mới dữ liệu.
- Mong đợi: ứng dụng không crash; các trường bắt buộc hiển thị đúng; trường mới được bỏ qua hoặc xử lý theo thiết kế; người dùng hoàn thành tác vụ.
- Bằng chứng: phiên bản client/server, request/response đã làm sạch dữ liệu nhạy cảm, log và ảnh.

### 13.5. Kết luận trong giới hạn bằng chứng

Nếu test đạt, có thể kết luận client cũ đã được kiểm tra với backend mới trong các kịch bản và môi trường đã nêu. Không thể suy rộng sang mọi phiên bản client, mọi loại thiết bị hoặc mọi trạng thái dữ liệu nếu chúng chưa được kiểm tra.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ kiểm tra trên máy của developer | Bỏ sót khác biệt môi trường | Xây support matrix và chọn tổ hợp đại diện |
| Ghi “hỗ trợ mọi trình duyệt” mà không có chính sách | Không có ranh giới để đánh giá | Công bố browser/version và điều kiện hỗ trợ |
| Kiểm tra một phiên bản duy nhất | Bỏ sót lỗi ở biên phiên bản hoặc khi nâng cấp | Kiểm tra phiên bản tối thiểu, phổ biến và mới nhất theo rủi ro |
| Chỉ nhìn giao diện | Bỏ sót API, dữ liệu, driver và hành vi nền | Xem xét toàn bộ phụ thuộc liên quan |
| Dùng emulator rồi kết luận mọi thiết bị thật đạt | Bỏ qua khác biệt phần cứng/driver | Xác nhận trên thiết bị thật với chức năng quan trọng |
| Thử quá nhiều tổ hợp không ưu tiên | Tốn nguồn lực, thiếu chiều sâu ở rủi ro cao | Chọn theo rủi ro, pairwise và tổ hợp chuyên biệt |
| Không ghi phiên bản/cấu hình | Không tái hiện được lỗi | Lưu môi trường chi tiết trong test result |
| Thay nhiều yếu tố cùng lúc khi điều tra | Khó xác định nguyên nhân | Cô lập từng yếu tố và dùng môi trường đối chứng |
| Xem mọi khác biệt giao diện là defect | Tạo lỗi giả | Đối chiếu tiêu chí hiển thị và tác động người dùng |
| Chỉ test bản mới, không test client cũ | Có thể phá vỡ tương thích ngược | Kiểm tra ma trận client/server theo chính sách |
| Không retest sau khi sửa dependency | Có thể tạo lỗi mới trên nền tảng khác | Chạy regression trên tổ hợp liên quan |
| Báo cáo “tương thích” mà không nêu giới hạn | Người đọc hiểu quá mức bằng chứng | Nêu execution matrix, phần chưa chạy và rủi ro còn lại |

## 15. Bài thực hành: lập ma trận tương thích cho website đặt hàng

### Bối cảnh

Một website đặt hàng hỗ trợ desktop và mobile web. Người dùng có thể tìm sản phẩm, thêm vào giỏ, thanh toán và xem trạng thái đơn. Nhóm chuẩn bị phát hành phiên bản frontend mới có thay đổi thư viện giao diện và cách xử lý session.

Giả sử sản phẩm công bố hỗ trợ một số trình duyệt desktop và mobile, cùng hai phiên bản hệ điều hành di động gần nhất. Danh sách cụ thể cần được thay bằng ma trận hỗ trợ thật của sản phẩm.

### Nhiệm vụ

1. Nêu các chiều tương thích cần xem xét.
2. Xây dựng support matrix và chọn ít nhất sáu tổ hợp kiểm thử ưu tiên.
3. Viết ba test case: giao diện trên màn hình nhỏ, phiên bản trình duyệt tối thiểu và session sau nâng cấp.
4. Nêu môi trường, dữ liệu và bằng chứng cần chuẩn bị.
5. Chỉ ra một trường hợp có thể dùng pairwise và một trường hợp cần kiểm tra chuyên biệt.
6. Viết một defect report ngắn nếu nút thanh toán bị che trên một thiết bị.
7. Nêu giới hạn của kết luận sau khi chạy các tổ hợp đã chọn.

### Gợi ý phân tích

**1. Chiều tương thích**

- Trình duyệt và phiên bản.
- Hệ điều hành và phiên bản.
- Loại thiết bị, màn hình và hướng hiển thị.
- Locale và múi giờ.
- Kết nối mạng.
- Phiên bản frontend/backend.
- Session, cookie và storage.
- Thư viện giao diện và runtime.

**2. Tổ hợp ưu tiên minh họa**

| Tổ hợp | Lý do |
| --- | --- |
| Browser desktop phổ biến + OS hiện tại | Đại diện nhóm người dùng lớn |
| Browser desktop tối thiểu được hỗ trợ + OS tương ứng | Kiểm tra biên hỗ trợ |
| Browser mobile trên OS di động mới nhất | Xác nhận môi trường hiện tại |
| Browser mobile trên OS tối thiểu được hỗ trợ | Kiểm tra biên phiên bản |
| Màn hình nhỏ + hướng portrait | Rủi ro layout và thao tác |
| Màn hình trung bình + hướng landscape | Kiểm tra thay đổi viewport |
| Mạng chậm + session hết hạn | Kiểm tra trạng thái và phục hồi |

Các tổ hợp thực tế cần dựa trên support matrix và dữ liệu người dùng.

**3. Test case**

- **COMP-UI-01:** trên màn hình nhỏ, thêm sản phẩm và hoàn tất thanh toán; nút quan trọng không bị che và có thể thao tác.
- **COMP-BROWSER-02:** trên phiên bản trình duyệt tối thiểu được hỗ trợ, đăng nhập, thêm hàng và thanh toán; không có lỗi JavaScript làm gián đoạn luồng.
- **COMP-SESSION-03:** sau khi nâng frontend, session hợp lệ tiếp tục hoạt động theo chính sách; session hết hạn yêu cầu đăng nhập lại rõ ràng và không mất dữ liệu ngoài quy định.

**4. Môi trường và bằng chứng**

Ghi model/thiết bị, OS, browser/version, viewport, locale, mạng, build, backend version, dữ liệu giỏ hàng và tài khoản. Thu ảnh/video, console/network log, trạng thái session và mã đơn test. Làm sạch thông tin nhạy cảm trước khi lưu.

**5. Pairwise và kiểm tra chuyên biệt**

Pairwise có thể giúp chọn tổ hợp browser × OS × locale × screen size. Nhưng luồng session sau nâng cấp cần kiểm tra chuyên biệt vì thay đổi thư viện/session có rủi ro riêng; không nên giả định pairwise tự bao phủ đầy đủ.

**6. Defect report minh họa**

> **Tiêu đề:** Nút xác nhận đơn bị che trên viewport nhỏ ở browser thuộc phạm vi hỗ trợ.  
> **Môi trường:** Ghi chính xác model, OS, browser/version và viewport.  
> **Bước:** Mở giỏ hàng, vào thanh toán, mở bàn phím nhập mã, đóng bàn phím và quan sát nút xác nhận.  
> **Mong đợi:** Nút hiển thị và có thể thao tác.  
> **Thực tế:** Nút nằm dưới vùng cố định và không thể bấm.  
> **Bằng chứng:** Ảnh/video, console log và build ID.  
> **Ảnh hưởng:** Người dùng trên tổ hợp này không hoàn tất đơn.

**7. Giới hạn kết luận**

Có thể kết luận các luồng và tổ hợp đã chạy đạt theo bằng chứng. Không được kết luận mọi thiết bị, mọi phiên bản hoặc mọi điều kiện mạng đều tương thích nếu chưa có dữ liệu kiểm tra tương ứng.

## 16. Tự kiểm tra kiến thức

**Câu 1.** Kiểm thử tương thích trả lời câu hỏi nào?

**Đáp án:** Phần mềm có hoạt động đúng trong các môi trường, phiên bản, nền tảng và cấu hình mà sản phẩm dự kiến hỗ trợ hay không.

**Câu 2.** Tương thích ngược có nghĩa gì?

**Đáp án:** Phiên bản mới tiếp tục hỗ trợ dữ liệu, API, cấu hình hoặc hành vi từ phiên bản cũ theo cam kết đã xác định.

**Câu 3.** Support matrix và execution matrix khác nhau thế nào?

**Đáp án:** Support matrix mô tả nền tảng sản phẩm cam kết hỗ trợ; execution matrix liệt kê những tổ hợp thực tế được chọn để kiểm thử trong một vòng.

**Câu 4.** Có nên kiểm tra mọi tổ hợp browser × OS × device × locale không?

**Đáp án:** Không nhất thiết. Số tổ hợp có thể tăng rất nhanh. Cần chọn theo rủi ro, mức sử dụng, biên phiên bản và kỹ thuật tổ hợp như pairwise; các rủi ro cao cần test chuyên biệt.

**Câu 5.** Pairwise testing có bảo đảm phát hiện mọi lỗi tương thích không?

**Đáp án:** Không. Pairwise tập trung bao phủ các cặp giá trị; lỗi do tương tác ba chiều hoặc điều kiện đặc biệt vẫn có thể bị bỏ sót.

**Câu 6.** Chạy trên emulator có đủ chứng minh tương thích với mọi thiết bị thật không?

**Đáp án:** Không. Emulator hữu ích nhưng có giới hạn về phần cứng, driver, cảm biến và hiệu năng. Cần xác nhận trên thiết bị thật khi rủi ro yêu cầu.

**Câu 7.** Một test fail trên phiên bản hệ điều hành cũ có chắc là defect sản phẩm không?

**Đáp án:** Chưa chắc. Cần kiểm tra phiên bản có nằm trong phạm vi hỗ trợ, build, cấu hình, dữ liệu và môi trường trước khi kết luận.

**Câu 8.** Sau khi sửa lỗi chỉ xuất hiện trên một trình duyệt, có cần regression ở trình duyệt khác không?

**Đáp án:** Cần cân nhắc theo phạm vi thay đổi và rủi ro. Sửa CSS, thư viện hoặc logic dùng chung có thể ảnh hưởng các nền tảng khác.

## 17. Tổng kết

Kiểm thử tương thích xác nhận phần mềm hoạt động phù hợp trên các môi trường, phiên bản, nền tảng và cấu hình mà sản phẩm cam kết hỗ trợ:

- Các chiều thường gặp gồm trình duyệt, hệ điều hành, thiết bị, phần cứng, phiên bản ứng dụng, runtime, database, API, mạng, locale và cấu hình.
- Tương thích ngược và tương thích xuôi cần được xác định theo hợp đồng và chính sách phiên bản.
- Compatibility liên quan nhưng khác portability, interoperability, integration và usability testing.
- Cần xây dựng support matrix trước, sau đó chọn execution matrix theo mức sử dụng, rủi ro, biên phiên bản và thay đổi.
- Pairwise giúp giảm số tổ hợp nhưng không thay thế kiểm tra chuyên biệt cho rủi ro cao.
- Môi trường, thiết bị, phiên bản, dữ liệu và cấu hình phải được ghi nhận để kết quả có thể tái hiện.
- Test case cần nêu rõ tổ hợp nền tảng, tiền điều kiện, dữ liệu, expected result và bằng chứng.
- Khi phát hiện lỗi, cần tái hiện, so sánh với môi trường đối chứng, phân biệt lỗi sản phẩm với lỗi môi trường, rồi retest và regression.
- Báo cáo phải nêu những tổ hợp đã kiểm tra, phần chưa kiểm tra và giới hạn kết luận.

**Nguyên tắc thực hành:** đừng chỉ hỏi tính năng có chạy hay không; hãy hỏi nó chạy đúng trên những nền tảng nào, phiên bản nào, với cấu hình nào và bằng chứng nào hỗ trợ kết luận đó. Kiểm thử tương thích tốt giúp nhóm hiểu rõ cam kết hỗ trợ và giảm rủi ro người dùng gặp hành vi khác nhau giữa các môi trường.
