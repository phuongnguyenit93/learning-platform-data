# Thu thập và tạo dữ liệu

Trong chương **Vòng đời dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, chúng ta tìm hiểu điểm khởi đầu của hầu hết hoạt động xử lý dữ liệu cá nhân: **thu thập thông tin từ các nguồn** và **tạo ra thông tin mới qua quá trình xử lý**. Hai hoạt động này quyết định tổ chức sẽ biết gì về một người, dùng thông tin đó để làm gì, ai có thể tiếp cận và dữ liệu sẽ tồn tại bao lâu.

Ví dụ, một nền tảng học tập có thể yêu cầu người học nhập email, ghi nhận sự kiện hoàn thành bài, tính tỷ lệ tiến độ và tạo dự đoán “có thể cần hỗ trợ”. Email là dữ liệu được cung cấp; sự kiện hoàn thành là dữ liệu quan sát; tỷ lệ tiến độ là dữ liệu tính toán; dự đoán nhu cầu hỗ trợ là dữ liệu suy diễn. **Cả bốn loại có thể là dữ liệu cá nhân** nếu chúng liên quan đến một cá nhân đã hoặc có thể được nhận diện.

Bài học tập trung vào **Privacy by Design ngay từ đầu vòng đời dữ liệu**: xác định mục đích, chỉ thu những dữ liệu cần thiết, tạo dữ liệu phát sinh có trách nhiệm, thông báo minh bạch, quản lý nguồn gốc và chuẩn bị cho các giai đoạn sử dụng, chia sẻ, lưu giữ, thực hiện quyền và xóa dữ liệu sau đó.

> **Nguyên tắc xuyên suốt:** “Có thể thu được” không đồng nghĩa với “nên thu”; “có thể tính hoặc suy ra” không đồng nghĩa với “được tạo và sử dụng cho mọi mục đích”.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích khác biệt giữa **thu thập dữ liệu**, **tạo dữ liệu**, **chuyển đổi dữ liệu** và **suy diễn từ dữ liệu**.
2. Nhận diện các điểm thu thập trực tiếp, gián tiếp, tự động và nhập từ bên thứ ba trong một hệ thống.
3. Xác định mục đích, loại dữ liệu tối thiểu, căn cứ xử lý phù hợp và thông báo cho người liên quan trước khi triển khai.
4. Mô tả nguồn gốc và quan hệ phụ thuộc từ dữ liệu gốc đến dữ liệu phát sinh, giúp phục vụ việc đính chính, chia sẻ, lưu giữ và xóa.
5. Thiết kế một luồng thu thập/khởi tạo dữ liệu có kiểm soát truy cập, an toàn thông tin, kiểm tra chất lượng, phân loại rủi ro và đánh giá tác động quyền riêng tư.
6. Phân tích những tình huống thu thập dư thừa, giám sát hành vi hoặc tạo hồ sơ vượt quá kỳ vọng hợp lý của chủ thể dữ liệu.

## 2. Thu thập và tạo dữ liệu khác nhau thế nào?

### 2.1. Thu thập dữ liệu

**Thu thập dữ liệu** là hoạt động nhận hoặc ghi nhận thông tin để đưa vào phạm vi xử lý của tổ chức hoặc hệ thống. Nguồn thu thập có thể là:

- **Người dùng cung cấp trực tiếp:** biểu mẫu đăng ký, hồ sơ, câu trả lời khảo sát, nội dung tin nhắn, tài liệu tải lên.
- **Hoạt động được hệ thống quan sát:** đăng nhập, mở trang, nhấn nút, hoàn thành bài, thời điểm gửi yêu cầu, thông tin sự cố.
- **Thiết bị và cảm biến:** vị trí, hình ảnh, âm thanh, dữ liệu đo; chỉ khi tính năng cần và có điều kiện xử lý phù hợp.
- **Tổ chức hoặc nguồn bên ngoài:** đối tác tích hợp, đơn vị cung cấp dịch vụ, dữ liệu từ hệ thống khác, nguồn công khai.
- **Dữ liệu có sẵn được nhập lại:** tệp CSV, bản sao lưu, hồ sơ giấy được số hóa, dữ liệu chuyển đổi từ hệ thống cũ.

Dữ liệu từ nguồn công khai, dữ liệu mua từ bên thứ ba hoặc dữ liệu nhận từ API **không tự động được phép dùng cho bất cứ mục đích nào**. Khi nhận, tổ chức phải kiểm tra nguồn gốc, phạm vi được phép sử dụng, tính chính xác, điều kiện thông báo và trách nhiệm với người liên quan.

### 2.2. Tạo dữ liệu

**Tạo dữ liệu** là quá trình hệ thống hoặc con người hình thành bản ghi, thuộc tính hoặc kết quả mới từ sự kiện, quy tắc, tính toán, nhận xét hoặc mô hình. Ví dụ:

- **Tạo bản ghi nghiệp vụ:** mã tài khoản, mã giao dịch, trạng thái nộp bài, lịch sử thay đổi.
- **Tính toán:** tổng số bài hoàn thành, tỷ lệ tiến độ, thời gian từ lần học gần nhất.
- **Tổng hợp/phân nhóm:** tổng số người hoàn thành trong một lớp, nhóm người có cùng mẫu hoạt động.
- **Suy diễn/dự đoán:** điểm khả năng bỏ dở khóa học, ước lượng chủ đề yêu thích, nhóm “cần hỗ trợ”.
- **Nội dung do con người hoặc AI tạo:** nhận xét của nhân viên hỗ trợ, bản tóm tắt cuộc trao đổi, bản đánh giá hoặc gợi ý tự động.

Không phải mọi dữ liệu tạo ra đều là dữ liệu cá nhân. Tuy nhiên, khi bản ghi hoặc kết quả **liên quan đến người có thể nhận diện**, nó vẫn có thể là dữ liệu cá nhân dù được tạo từ thuật toán, chứa mã nội bộ, hoặc có độ chắc chắn chưa cao.

### 2.3. So sánh nhanh

| Hoạt động | Ví dụ | Dữ liệu xuất hiện ở đâu? | Câu hỏi quyền riêng tư |
| --- | --- | --- | --- |
| **Thu trực tiếp** | Người học nhập email. | Biểu mẫu, API, bảng tài khoản. | Email có thật sự cần cho mục đích này? Người dùng đã được thông báo gì? |
| **Quan sát tự động** | Ghi sự kiện “đã hoàn thành bài”. | Bộ thu sự kiện, nhật ký nghiệp vụ. | Ghi những trường nào? Có theo dõi thêm hành vi không cần thiết không? |
| **Nhận từ bên thứ ba** | Nhập danh sách học viên do đối tác gửi. | Dịch vụ tích hợp, tệp nhập, cơ sở dữ liệu. | Ai cung cấp, có căn cứ chia sẻ không, dữ liệu có chính xác không? |
| **Tạo qua tính toán** | Tỷ lệ hoàn thành là 8/10. | Dịch vụ tính toán, bảng tiến độ. | Có cần lưu kết quả lâu dài hay tính khi người dùng xem? |
| **Tạo qua suy diễn** | “Có khả năng cần hỗ trợ”. | Mô hình, kho đặc trưng, hồ sơ gợi ý. | Kết quả có đủ tin cậy, được dùng để làm gì, có tác động bất lợi không? |
| **Tạo qua đánh giá thủ công** | Nhân viên ghi chú “cần liên hệ hỗ trợ”. | Hệ thống chăm sóc học viên. | Nội dung có khách quan, chính xác và cần thiết không? |

**Một phép tính có thể làm thay đổi mức rủi ro của dữ liệu.** Điểm dự đoán được tạo từ những sự kiện tưởng như ít nhạy cảm vẫn có thể tiết lộ hoặc gợi ý một thuộc tính riêng tư, hoặc ảnh hưởng đến cách đối xử với người học.

## 3. Xác định mục đích trước khi thiết kế biểu mẫu và sự kiện

Trong Privacy by Design, bước đầu không phải quyết định “hệ thống có thể ghi log những gì”, mà là mô tả **chức năng cần đạt**, **mục đích xử lý** và **mức thông tin tối thiểu cần để đạt mục đích**.

Giả sử tính năng “Theo dõi tiến độ học tập” cần hiển thị các bài đã hoàn thành và điều kiện nhận chứng chỉ.

**Mục đích hợp lý ở mức nghiệp vụ:** hiển thị tiến độ cho học viên, xác định việc đáp ứng điều kiện học tập và hỗ trợ sửa sai khi có vấn đề.

**Dữ liệu có thể cần:** mã học viên, mã khóa học, mã bài, trạng thái hoàn thành, thời điểm cập nhật khi cần đối soát.

**Dữ liệu chưa thấy cần cho mục đích trên:** vị trí GPS chính xác, danh bạ điện thoại, thời gian di chuyển chuột, lịch sử duyệt web ngoài nền tảng, số giấy tờ cá nhân nếu hệ thống có định danh khác phù hợp.

### 3.1. Bảng rà soát mục đích và nhu cầu dữ liệu

| Dữ liệu dự kiến | Mục đích cụ thể | Có thể thay bằng gì? | Quyết định minh họa |
| --- | --- | --- | --- |
| Mã học viên nội bộ | Liên kết tiến độ đúng người. | Không cần dùng mã định danh nhạy cảm khi đã có mã nội bộ. | Có thể cần. |
| Trạng thái hoàn thành | Hiển thị tiến độ và xét chứng chỉ. | Không có thay thế tương đương nếu cần trạng thái từng bài. | Có thể cần. |
| Thời điểm hoàn thành | Đối soát, giải quyết tranh chấp. | Nếu không cần chính xác đến giây, cân nhắc độ phân giải thấp hơn. | Xem xét mức chi tiết cần thiết. |
| Email | Xác thực và gửi thông báo khi tính năng có yêu cầu. | Cơ chế thông báo trong ứng dụng hoặc kênh đăng nhập khác. | Xem xét theo luồng đăng ký/thông báo. |
| Vị trí chính xác | Không phục vụ trực tiếp tiến độ học. | Không thu. | Loại khỏi luồng. |
| Số lần rê chuột | Không phục vụ trực tiếp trạng thái hoàn thành. | Không thu; nếu cần nghiên cứu UX, đánh giá một quy trình riêng. | Loại khỏi luồng tiến độ. |
| Nhãn “thiếu động lực” | Không cần cho hiển thị tiến độ. | Dùng chỉ số mô tả khách quan hoặc hỏi trực tiếp nhu cầu hỗ trợ khi phù hợp. | Không tạo chỉ vì có dữ liệu. |

Mỗi trường nên có **người chịu trách nhiệm**, mục đích, luồng sử dụng và quyết định lưu giữ. Khi không giải thích được lý do cần, nên loại trường khỏi thiết kế hoặc hoãn việc thu cho đến khi có mục đích được xem xét rõ ràng.

### 3.2. Một mục đích mới cần được đánh giá mới

Nếu nhóm khác muốn dùng tiến độ học tập để phân nhóm tiếp thị, chấm điểm nhân sự hoặc bán thông tin thống kê, đó là **mục đích hoặc hoạt động xử lý cần được xem xét riêng**. Không suy luận rằng “dữ liệu đã có” đồng nghĩa “được dùng cho mục đích mới”.

Nội dung cần xem xét gồm mục đích, tính cần thiết và tương xứng, cơ sở xử lý phù hợp, mức độ minh bạch, quyền liên quan, người nhận, độ tin cậy, hậu quả và cách thực thi giới hạn sử dụng. Kết quả có thể là điều chỉnh phạm vi, áp dụng biện pháp bổ sung hoặc không triển khai.

## 4. Cơ sở xử lý, minh bạch và lựa chọn của chủ thể dữ liệu

Trước khi thu dữ liệu cá nhân hoặc tạo kết quả mới gắn với một người, tổ chức cần xác định **cơ sở xử lý phù hợp với luật áp dụng và hoạt động cụ thể**. Không có một cơ chế duy nhất dùng cho mọi quốc gia, nhóm dữ liệu hoặc mục đích.

- **Sự đồng ý**, khi là cơ sở phù hợp, cần đáp ứng các điều kiện theo quy định áp dụng; thiết kế phải ghi nhận lựa chọn, phạm vi, thời điểm và cách thay đổi/rút lại khi quyền đó áp dụng.
- Những cơ sở xử lý khác có thể tồn tại theo khung pháp lý và bối cảnh; không nên giả định mọi xử lý đều phải yêu cầu bấm “đồng ý”, cũng không nên coi sự đồng ý là cách hợp thức hóa bất kỳ việc thu thập quá mức nào.
- Các yêu cầu riêng cho **trẻ em**, dữ liệu nhạy cảm, theo dõi có hệ thống, xử lý quy mô lớn, chia sẻ qua biên giới hoặc quyết định tự động có thể cần đánh giá bổ sung.
- Dữ liệu thu được để vận hành dịch vụ không tự động được phép tái sử dụng cho tiếp thị, phân tích hồ sơ sâu hoặc huấn luyện mô hình theo mục đích khác.

**Minh bạch** có nghĩa là thông tin được trình bày đủ rõ, đúng thời điểm và phản ánh hoạt động thực tế. Người dùng cần hiểu tối thiểu: loại dữ liệu được thu, mục đích, cách sử dụng chính, hoạt động tạo dữ liệu phát sinh đáng chú ý, nhóm người nhận, thời hạn hoặc nguyên tắc lưu giữ, quyền áp dụng và kênh liên hệ.

Một thông báo theo lớp thường hữu ích: phần ngắn ở điểm thu thập giải thích mục đích trực tiếp; đường dẫn chi tiết mô tả các hoạt động, đối tác và quyền liên quan. **Nút hoặc công tắc lựa chọn chỉ có ý nghĩa khi trạng thái thực sự điều khiển các luồng xử lý tương ứng.**

### 4.1. Ví dụ thông báo tại điểm thu thập

> “Chúng tôi lưu trạng thái hoàn thành bài học để hiển thị tiến độ và xác định điều kiện cấp chứng chỉ. Thông tin này được dùng trong tài khoản học tập và bởi những người có nhiệm vụ hỗ trợ theo phạm vi cần thiết. Bạn có thể xem thông tin chi tiết về dữ liệu, thời gian lưu giữ và các quyền liên quan tại mục Quyền riêng tư.”

Đây là **mẫu tham khảo**. Nếu hệ thống thực tế tạo hồ sơ hành vi, chia sẻ bên ngoài, theo dõi chi tiết hoặc áp dụng cơ sở xử lý cụ thể, thông báo phải phản ánh đầy đủ những hoạt động đó; không thể sao chép mẫu rồi mặc định đã đáp ứng nghĩa vụ pháp lý.

## 5. Bản đồ các điểm phát sinh dữ liệu

Rủi ro thường xuất hiện ở những nơi không được gọi tên là “biểu mẫu thu thập”: log, công cụ đo lường, SDK, dịch vụ phân tích, thông báo lỗi, tác vụ nền hoặc bảng tính xuất từ hệ thống.

~~~mermaid
flowchart TD
    A["Chủ thể dữ liệu / thiết bị / đối tác"] --> B["Điểm thu: biểu mẫu, API, SDK, nhập dữ liệu"]
    B --> C["Kiểm tra mục đích, trường cần thiết và điều kiện xử lý"]
    C --> D["Dữ liệu nguồn đã được giới hạn"]
    D --> E["Xử lý nghiệp vụ / tính toán"]
    E --> F["Dữ liệu tạo ra: trạng thái, chỉ số, suy diễn"]
    D --> G["Dùng cho chức năng đã xác định"]
    F --> G
    G --> H["Chia sẻ theo mục đích và người nhận được duyệt"]
    D --> I["Lịch lưu giữ, quyền của chủ thể và xóa"]
    F --> I
    H --> I
    C -. "Ghi nhận metadata, nguồn gốc và trách nhiệm" .-> J["Danh mục dữ liệu và dòng xử lý"]
    E -. "Quan hệ phụ thuộc" .-> J
    H -. "Nơi nhận" .-> J
~~~

Bản đồ này cho thấy dữ liệu có thể **được thu ở một nơi nhưng sinh thêm nhiều bản sao và kết quả ở nơi khác**. Một thay đổi trong quy trình thu thập phải được đánh giá đến các hệ thống tạo dữ liệu và sử dụng kết quả.

### 5.1. Cần kiểm kê những điểm nào?

| Điểm xử lý | Dữ liệu có thể phát sinh ngoài dự kiến | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Biểu mẫu đăng ký** | Trường bổ sung, nội dung nhập tự do, tệp đính kèm. | Có bắt buộc nhập nhiều hơn nhu cầu thực tế? |
| **API và webhook** | Payload từ đối tác, header, định danh kỹ thuật. | Có nhận hoặc lưu toàn bộ payload khi chỉ cần vài trường? |
| **Công cụ phân tích hành vi** | Sự kiện tương tác, định danh theo thiết bị, luồng hành vi. | Đã xem xét mục đích, cơ sở, cấu hình SDK và quyền người dùng? |
| **Log, lỗi, hỗ trợ vận hành** | URL có token, chuỗi truy vấn tìm kiếm, nội dung nhạy cảm. | Có lọc trước khi ghi? Log được giữ bao lâu? |
| **Tác vụ nền** | Bảng tổng hợp, điểm số, dữ liệu tạm trong hàng đợi. | Có nguồn gốc, mục đích và lịch xóa cho dữ liệu phát sinh? |
| **Công cụ AI/ML** | Prompt, tệp tham chiếu, nhãn dự đoán, bản tóm tắt. | Có truyền dữ liệu cá nhân ngoài phạm vi cần thiết không? |
| **Bản xuất và báo cáo** | Tệp CSV, bảng phân tích, dashboard, ảnh chụp. | Ai được xuất, bản xuất còn liên kết với cá nhân không? |
| **Sao lưu và môi trường thử nghiệm** | Bản sao dữ liệu thật, snapshot, dữ liệu huấn luyện. | Có thể dùng dữ liệu giả/ẩn danh phù hợp? Bản sao hết hạn thế nào? |

## 6. Thu thập tối thiểu theo nhiều chiều

**Tối thiểu hóa dữ liệu** không chỉ có nghĩa giảm số cột trong bảng. Có ít nhất sáu câu hỏi độc lập:

1. **Số loại dữ liệu:** cần chính xác những trường nào?
2. **Độ chi tiết:** cần tọa độ chính xác hay chỉ tỉnh/thành; cần dấu thời gian đến mili giây hay chỉ ngày?
3. **Tần suất:** cần ghi mỗi lần bấm nút hay một trạng thái hoàn thành cuối cùng?
4. **Thời gian quan sát:** cần dữ liệu cả năm hay một khoảng thời gian vừa đủ cho mục đích?
5. **Phạm vi người:** cần theo dõi toàn bộ người dùng hay chỉ những người tham gia chức năng liên quan?
6. **Số nơi lưu và người nhận:** cần đẩy vào bao nhiêu hệ thống, giữ bao nhiêu bản sao và ai thực sự cần truy cập?

### 6.1. Tránh thu thập “để phòng khi cần”

Lập luận “cứ ghi hết, sau này có thể dùng” làm tăng diện tích tấn công, chi phí bảo vệ, gánh nặng xử lý yêu cầu của chủ thể và nguy cơ dùng ngoài mục đích. Nếu nhu cầu tương lai chưa được xác định, hướng thiết kế phù hợp thường là không thu hoặc chưa kích hoạt việc thu cho đến khi có đánh giá.

### 6.2. Thu tại thời điểm cần thiết

Không nên yêu cầu nhiều thông tin khi người dùng chỉ muốn xem nội dung công khai. Nếu một chức năng đặc thù thực sự cần thêm dữ liệu, có thể giải thích và thu **tại điểm sử dụng chức năng đó**, với điều kiện xử lý phù hợp.

### 6.3. Tạo dữ liệu phát sinh ở mức tối thiểu

Không phải chỉ dữ liệu đầu vào mới cần tối thiểu hóa. Đối với dữ liệu tạo ra, hãy hỏi:

- Có thể chỉ **tính tỷ lệ khi hiển thị** thay vì lưu lịch sử tỷ lệ từng giờ?
- Có thể dùng “ít hoạt động trong 14 ngày” thay vì nhãn phán xét về tính cách?
- Có thể dùng phân tích tổng hợp thay vì lưu hồ sơ chi tiết của từng người?
- Có cần lưu kết quả AI cùng toàn bộ prompt, hay chỉ phần kết quả cần thiết và bằng chứng vận hành phù hợp?
- Có thể tự hết hạn điểm dự đoán khi điều kiện dự đoán đã thay đổi?

**Ẩn danh hóa** có thể hỗ trợ giảm rủi ro nếu thực hiện thực chất và có đánh giá khả năng tái nhận diện. Thay tên bằng mã nội bộ chỉ là **bút danh hóa**, dữ liệu vẫn có thể liên kết lại với cá nhân.

## 7. Đảm bảo chất lượng và nguồn gốc dữ liệu ngay lúc tạo

Dữ liệu được thu không mặc nhiên là đúng, đầy đủ hoặc cập nhật. Dữ liệu được hệ thống tạo cũng không mặc nhiên là sự thật về con người.

### 7.1. Chất lượng dữ liệu nguồn

Biểu mẫu và API nên có kiểm tra phù hợp về kiểu, định dạng, phạm vi giá trị, tính nhất quán và tình trạng trùng lặp. Hạn chế lạm dụng kiểm tra quá chặt khiến người dùng phải cung cấp dữ liệu không cần thiết.

Ví dụ, nếu trường ngày hoàn thành đến từ hệ thống học tập, nên xác định **sự kiện nào được chấp nhận**, cách chống tạo trùng và cách sửa khi học viên học ngoại tuyến rồi đồng bộ muộn.

### 7.2. Nguồn gốc (data provenance) và dòng phụ thuộc (lineage)

Khi tạo một giá trị mới, cần biết:

- Nó được tạo từ những nguồn nào, thuộc phiên bản nào hoặc khoảng thời gian nào?
- Tại thời điểm nào, bằng phép tính/quy tắc/mô hình nào?
- Ai hoặc hệ thống nào chịu trách nhiệm?
- Nó được sử dụng tại đâu, chia sẻ cho ai, hết hạn khi nào?
- Nếu dữ liệu nguồn bị sửa/xóa/hạn chế, kết quả phụ thuộc phải được xử lý thế nào?

Một bản ghi lineage minh họa:

~~~yaml
data_asset: course_completion_ratio
subject_link: internal_learner_id
purpose: hien_thi_tien_do_hoc_tap
derived_from:
  - completion_events
  - course_lesson_catalog
transformation: completed_lessons_divided_by_total_lessons
created_by: progress_service
recalculation:
  when_source_corrected: true
  when_course_structure_changed: true
consumers:
  - learner_progress_page
retention: follow_approved_progress_data_schedule
rights_handling:
  consider_correction_and_deletion_of_source_and_derived_data: true
~~~

Mẫu cấu hình trên mô tả **những điều cần xác định**, không phải bằng chứng đã được phê duyệt cơ sở xử lý, thời hạn lưu hay quyền sử dụng thực tế.

### 7.3. Dữ liệu suy diễn và độ tin cậy

Khi mô hình dự đoán người học “có thể cần hỗ trợ”, bản ghi nên thể hiện rằng đây là một kết quả có **độ bất định**, không phải thuộc tính chắc chắn của người đó. Tên nhãn, ngưỡng quyết định và cách hiển thị phải tránh biến đánh giá xác suất thành phán xét về con người.

Nếu kết quả ảnh hưởng đến quyền lợi, cơ hội, giá, tuyển dụng hoặc cách đối xử, cần xem xét nguy cơ sai lệch, tính công bằng, khả năng giải thích, giám sát phù hợp và cách sửa sai hoặc xem xét lại quyết định. Quy trình đánh giá tác động cần phản ánh mức ảnh hưởng thực tế.

## 8. Kiến trúc minh họa: chỉ thu sự kiện hoàn thành bài

Một nhóm kỹ thuật cần ghi nhận người học đã hoàn thành một bài để cập nhật tiến độ. Thay vì gửi toàn bộ nội dung trang, thông tin thiết bị, URL truy cập, tọa độ và hành vi chuột, luồng chỉ nhận dữ liệu tối thiểu phục vụ nghiệp vụ.

### 8.1. Hợp đồng sự kiện đơn giản

~~~json
{
  "event_type": "lesson_completed",
  "learner_id": "learner_742",
  "course_id": "course_intro",
  "lesson_id": "lesson_07",
  "occurred_at": "2026-11-30T02:00:00Z"
}
~~~

Đây là ví dụ về cấu trúc sự kiện, **không khuyến nghị khách hàng tự khai báo tùy ý mọi giá trị**. Hệ thống thực tế cần xác thực người gửi, xác định đúng chủ thể, kiểm tra người đó có quyền hoàn thành bài tương ứng và xác minh sự kiện theo logic nghiệp vụ. Mã nội bộ vẫn có thể là dữ liệu cá nhân khi gắn với tài khoản.

### 8.2. Quy trình phía máy chủ

~~~text
function receiveCompletionEvent(authenticatedActor, request):
    subject = resolveLearnerFromAuthenticatedContext(authenticatedActor)

    if not isCourseEnrollmentValid(subject, request.course_id):
        return REJECT

    if not isLessonCompletionValid(subject, request.lesson_id):
        return REJECT

    event = {
        learner_id: subject.internal_id,
        course_id: request.course_id,
        lesson_id: request.lesson_id,
        occurred_at: validateEventTimestamp(request.occurred_at)
    }

    storeBusinessEventIdempotently(event)
    updateProgressForAuthorizedPurpose(event)

    writeMinimalOperationalLog(
        event_type = "lesson_completed",
        outcome = "accepted"
    )

    return SUCCESS
~~~

Các điểm kiểm soát cần hiểu:

- **Không tin mã người học do client gửi nếu có thể suy ra an toàn từ phiên xác thực.** Kiểm tra quyền theo từng tài nguyên để ngăn người A ghi tiến độ cho người B.
- **Chỉ ghi trường cần thiết.** Phần log vận hành không mặc định chứa email, token, nguyên payload hay dữ liệu nhạy cảm.
- **Chống ghi trùng, kiểm tra dữ liệu.** Tính toàn vẹn của tiến độ tránh tạo dữ liệu phát sinh sai.
- **Kiểm soát truy cập, mã hóa và lưu giữ.** Dữ liệu khi thu, truyền và lưu phải có lớp bảo vệ phù hợp.
- **Gắn mục đích ngay khi thu.** Hệ thống tiếp nhận không tự chuyển sự kiện sang nền tảng tiếp thị hoặc đối tác phân tích khác khi chưa có đánh giá mục đích và điều kiện xử lý riêng.

### 8.3. Các câu hỏi trước khi bật phân tích hành vi bổ sung

Giả sử nhóm sản phẩm đề xuất đo thời gian xem video từng giây để dự đoán “động lực học tập”. Trước khi triển khai, cần hỏi:

1. Dự đoán có thực sự cần cho trải nghiệm người học không, hay chỉ cần nút “Tôi cần hỗ trợ”?
2. Thời gian xem có phản ánh đúng mức độ hiểu bài không, nhất là người học có hoàn cảnh hoặc nhu cầu tiếp cận khác nhau?
3. Có thể dùng thống kê ngắn hạn, tổng hợp hoặc đo ít chi tiết hơn?
4. Việc tạo hồ sơ suy diễn đã được giải thích ở mức phù hợp với người học chưa?
5. Ai có thể xem nhãn/điểm, được kích hoạt hành động nào, nhãn có tự hết hạn không?
6. Có cần đánh giá tác động quyền riêng tư hoặc đánh giá thêm về quyết định tự động và sai lệch không?

**Một yêu cầu phân tích mới phải được đưa qua quy trình thiết kế dữ liệu mới**, không chỉ thêm vài dòng mã gửi sự kiện.

## 9. Bảo vệ trong quá trình thu thập và tạo dữ liệu

Dữ liệu có thể bị lộ hoặc bị sửa sai trước khi vào cơ sở dữ liệu chính. Vì vậy, kiểm soát cần trải dài từ thiết bị và mạng đến API, hàng đợi, mô hình xử lý và nơi dùng kết quả.

| Rủi ro | Ví dụ | Kiểm soát phù hợp |
| --- | --- | --- |
| **Nghe lén khi truyền** | Biểu mẫu gửi thông tin qua kênh không được bảo vệ. | Kênh truyền có bảo mật phù hợp; quản lý chứng thực và cấu hình. |
| **Giả mạo sự kiện** | Client ghi trạng thái hoàn thành thay tài khoản khác. | Xác thực, phân quyền theo tài nguyên, kiểm tra nghiệp vụ phía máy chủ. |
| **Thu quá mức từ SDK** | SDK tự thu định danh thiết bị và nhiều sự kiện không cần thiết. | Rà soát quyền, cấu hình, tài liệu và luồng gửi trước khi tích hợp. |
| **Lộ dữ liệu trong log** | URL chứa mã xác thực hoặc nội dung biểu mẫu được ghi nguyên văn. | Lọc hoặc loại trường nhạy cảm trước khi log, giới hạn truy cập và thời hạn lưu. |
| **Sửa đổi dữ liệu** | Sự kiện bị ghi trùng hoặc tính toán sai. | Kiểm tra đầu vào, chống lặp, giao dịch và đối soát. |
| **Suy diễn không đáng tin** | Nhãn “thiếu năng lực” tạo từ số lần đăng nhập. | Đánh giá mục tiêu, kiểm định chất lượng, cách đặt nhãn và tác động. |
| **Chia sẻ ngoài mục đích** | Kho sự kiện tự đẩy dữ liệu sang đối tác không cần thiết. | Danh mục người nhận, giới hạn luồng dữ liệu, điều kiện xử lý và kiểm tra định kỳ. |
| **Bản sao ngoài tầm kiểm soát** | Dữ liệu thật được sao chép sang môi trường thử nghiệm. | Dữ liệu giả hoặc kỹ thuật bảo vệ phù hợp, giới hạn bản sao, lịch xóa. |

**Bảo mật và quyền riêng tư bổ sung cho nhau.** Mã hóa và phân quyền giảm rủi ro truy cập trái phép, nhưng không đủ để chứng minh mục đích thu, khối lượng thu và hoạt động suy diễn là phù hợp. Ngược lại, thông báo minh bạch không thay thế bảo vệ kỹ thuật.

## 10. Kết nối với toàn bộ vòng đời dữ liệu cá nhân

Thu thập và tạo dữ liệu là hai điểm bắt đầu; các quyết định ở đây ảnh hưởng trực tiếp đến mọi giai đoạn sau.

| Giai đoạn tiếp theo | Việc phải chuẩn bị ngay khi thu/tạo |
| --- | --- |
| **Sử dụng** | Ghi rõ mục đích được phép, vai trò có quyền sử dụng và định nghĩa dữ liệu. |
| **Chia sẻ** | Xác định người nhận, trường tối thiểu, điều kiện chia sẻ, trách nhiệm đối tác và nguồn gốc dữ liệu. |
| **Lưu trữ** | Phân loại dữ liệu, mức nhạy cảm, hệ thống lưu, bảo vệ truy cập và bản sao. |
| **Lưu giữ** | Đặt lịch giữ theo loại dữ liệu, mục đích và nghĩa vụ; lưu ý dữ liệu phát sinh có thể cần thời hạn riêng. |
| **Đính chính** | Có đường sửa dữ liệu gốc và cập nhật kết quả tính toán/suy diễn liên quan. |
| **Xóa/hạn chế xử lý** | Biết dữ liệu đã đi đến những hệ thống nào; xử lý nguồn, kết quả, cache, bản xuất và đối tác theo điều kiện áp dụng. |
| **Kiểm toán và đánh giá tác động** | Ghi nhận quyết định thiết kế, rủi ro, người phụ trách, cơ sở, nguồn dữ liệu và thay đổi quan trọng. |

### 10.1. Kế hoạch lưu giữ phải bao gồm dữ liệu mới được tạo

Nếu sự kiện hoàn thành chỉ cần được lưu trong một thời gian nhất định, nhóm vẫn phải xét xem **bản tính tỷ lệ, hồ sơ gợi ý, báo cáo hoặc bản xuất** có còn liên quan đến cá nhân và có mục đích lưu giữ riêng hợp lệ hay không.

Không nên giả định “xóa dữ liệu nguồn” đồng nghĩa “đã xóa mọi dữ liệu phát sinh”. Một số kết quả có thể đã tách khỏi cá nhân một cách thực chất, số khác vẫn liên kết trực tiếp hoặc gián tiếp. Cần đánh giá từng loại kết quả và đường lan truyền.

### 10.2. Tương thích với quyền của chủ thể dữ liệu

Khi chủ thể dữ liệu gửi yêu cầu xem, đính chính, xóa, hạn chế, phản đối hoặc quyền khác theo luật áp dụng, hệ thống cần biết dữ liệu **được thu từ đâu, đang dùng ở đâu và đã tạo thành những kết quả nào**.

Nếu dữ liệu nguồn có sai sót, điểm hoặc hồ sơ tạo từ dữ liệu ấy có thể cần được tính lại, chỉnh sửa, hạn chế sử dụng hoặc xem xét theo hoàn cảnh. Quyền của chủ thể và các ngoại lệ cụ thể phụ thuộc khung pháp lý; không nên hứa xử lý mọi yêu cầu ngay lập tức hoặc vô điều kiện.

### 10.3. Bản sao lưu và khôi phục

Sao lưu giúp tính sẵn sàng, nhưng bản sao có thể giữ dữ liệu đã được sửa hoặc xóa theo yêu cầu hợp lệ. Phương án xử lý cần bao gồm thời hạn sao lưu, quyền truy cập, cơ chế hết hạn và **tái áp dụng trạng thái đính chính/xóa/hạn chế khi phục hồi**, theo kiến trúc và nghĩa vụ áp dụng.

## 11. Đánh giá tác động quyền riêng tư tại thời điểm thiết kế

Không phải mọi biểu mẫu đơn giản đều có cùng mức rủi ro. Tuy vậy, cần cân nhắc **đánh giá tác động quyền riêng tư** (Privacy Impact Assessment — PIA/DPIA tùy khung áp dụng), đặc biệt khi dự kiến:

- Thu thập dữ liệu nhạy cảm hoặc dữ liệu của trẻ em và nhóm cần được bảo vệ đặc biệt.
- Theo dõi hành vi liên tục, kết hợp dữ liệu từ nhiều nguồn hoặc thiết bị.
- Tạo hồ sơ suy diễn về sức khỏe, hoàn cảnh, sở thích nhạy cảm hoặc hành vi cá nhân.
- Dùng dữ liệu tạo ra để quyết định điều có thể ảnh hưởng lớn đến quyền lợi hoặc cơ hội.
- Thu thập dữ liệu quy mô lớn, chuyển giao cho nhiều đối tác hoặc xử lý vượt phạm vi ban đầu.
- Triển khai công nghệ, mô hình hoặc mục đích mới với rủi ro mà người dùng khó nhận biết.

Một phiếu đánh giá có thể gồm:

| Câu hỏi | Nội dung cần ghi nhận |
| --- | --- |
| **Mục đích và lợi ích** | Kết quả nghiệp vụ cần đạt; tại sao phải thu hoặc tạo dữ liệu này? |
| **Tính cần thiết và tương xứng** | Những phương án ít xâm lấn hơn và lý do lựa chọn. |
| **Nguồn dữ liệu** | Trực tiếp, quan sát, bên thứ ba; độ tin cậy và điều kiện tiếp nhận. |
| **Loại dữ liệu, chủ thể** | Trường dữ liệu, khả năng nhận diện, mức nhạy cảm, nhóm có thể chịu tác động. |
| **Cơ sở và minh bạch** | Cơ sở xử lý, thông báo, lựa chọn và quyền áp dụng. |
| **Dữ liệu phát sinh** | Phép tính, mô hình, độ tin cậy, kết quả, nhóm người sử dụng. |
| **Rủi ro** | Rò rỉ, sai lệch, theo dõi quá mức, tái nhận diện, tác động bất lợi. |
| **Biện pháp giảm thiểu** | Giảm trường, giảm độ chi tiết, giới hạn mục đích, phân quyền, xóa, giám sát. |
| **Trách nhiệm** | Chủ sở hữu quyết định, người phê duyệt, rủi ro còn lại và kế hoạch kiểm tra lại. |

Các ngưỡng và yêu cầu đánh giá chính thức phụ thuộc pháp luật và bối cảnh. Phiếu trên là **khung học tập và thảo luận thiết kế**, không tự xác nhận tuân thủ.

## 12. Những tình huống dễ nhầm lẫn

### Tình huống A — Biểu mẫu chỉ có hai trường, nhưng SDK thu rất nhiều dữ liệu

Trang đăng ký chỉ hỏi email và mật khẩu. Tuy nhiên, công cụ đo lường tích hợp sẵn ghi định danh thiết bị, từng cú nhấp và toàn bộ đường dẫn người dùng đi qua.

**Nhận xét:** Không thể kết luận thu thập tối thiểu chỉ bằng việc đếm trường hiển thị. Cần kiểm kê các nguồn tự động, SDK, endpoint và nơi nhận dữ liệu; đánh giá mục đích, phạm vi và thông báo cho các luồng thực tế.

### Tình huống B — Tự tạo nhãn có nghĩa nhạy cảm

Từ thời gian truy cập học tập vào ban đêm, nhóm tạo nhãn “người có vấn đề sức khỏe” để dùng trong quảng cáo.

**Nhận xét:** Đây là suy diễn về một thuộc tính nhạy cảm từ dấu hiệu có thể mang nhiều cách giải thích. Cần xem xét lại mục đích, tính cần thiết, độ tin cậy, tác động, cơ sở xử lý và rủi ro quyền riêng tư. Khả năng lập trình tạo nhãn không có nghĩa có thể dùng nhãn đó.

### Tình huống C — Đối tác gửi danh sách email “đã công khai”

Một đối tác cung cấp danh sách email lấy từ trang công khai để nhóm tiếp thị gửi lời mời học thử.

**Nhận xét:** Dữ liệu công khai vẫn có thể là dữ liệu cá nhân. Cần xem xét nguồn thu, điều kiện sử dụng, cơ sở xử lý, kỳ vọng của cá nhân, nghĩa vụ minh bạch và quyền áp dụng trước khi nhập hoặc dùng. Không nên giả định rằng thông tin “ai cũng thấy” được tự do xử lý cho mọi mục đích.

### Tình huống D — Đã xóa sự kiện, nhưng giữ điểm dự đoán

Nhóm xóa log hoạt động theo lịch, trong khi bảng điểm “khả năng bỏ học” vẫn lưu vĩnh viễn với mã tài khoản.

**Nhận xét:** Điểm suy diễn có thể tiếp tục là dữ liệu cá nhân và cần mục đích, quyền truy cập và lịch giữ riêng. Hệ thống phải theo dõi quan hệ phụ thuộc để xử lý yêu cầu đính chính, xóa và hạn chế theo phạm vi áp dụng.

### Tình huống E — Cần truy vết lỗi nên giữ toàn bộ payload

Để tìm lỗi ghi nhận tiến độ, đội vận hành bật log nguyên bản mọi request gồm tên, email, mã xác thực và nội dung học viên nhập.

**Nhận xét:** Có thể theo dõi vận hành bằng các trường kỹ thuật cần thiết, mã tương quan và kết quả xử lý, với lọc dữ liệu nhạy cảm. Cần đánh giá mức log tối thiểu, thời gian bật chế độ chẩn đoán, người được truy cập và lịch xóa.

## 13. Câu hỏi luyện tập và gợi ý trả lời

**Câu hỏi 1:** “Thời điểm hoàn thành bài” và “nguy cơ bỏ dở khóa học” đều được tạo hoặc ghi bởi hệ thống. Chúng thuộc cùng một nhóm dữ liệu không?

**Gợi ý:** Không hoàn toàn. Thời điểm hoàn thành là dữ liệu sự kiện quan sát/ghi nhận; nguy cơ bỏ dở là **kết quả suy diễn**. Cả hai có thể là dữ liệu cá nhân nếu liên quan đến học viên nhận diện được, nhưng mục đích, độ tin cậy, thời hạn và rủi ro khác nhau.

**Câu hỏi 2:** Nếu xóa tên khỏi sự kiện và chỉ giữ mã học viên, dữ liệu đã ẩn danh chưa?

**Gợi ý:** Chưa chắc. Mã học viên có thể được ánh xạ lại với người; đó thường là **bút danh hóa**. Ẩn danh đòi hỏi đánh giá thực chất khả năng nhận diện hoặc liên kết lại theo ngữ cảnh.

**Câu hỏi 3:** Nhóm cần số người hoàn thành mỗi khóa để lên kế hoạch nội dung. Có cần lưu lịch sử chi tiết từng lượt nhấp của từng người không?

**Gợi ý:** Chưa thấy cần. Có thể tổng hợp từ sự kiện hoàn thành ở mức tối thiểu; cần đánh giá có thể dùng thống kê tổng hợp và thời hạn dữ liệu nguồn ngắn hơn hay không.

**Câu hỏi 4:** Người học đính chính trạng thái hoàn thành bị sai. Điều gì có thể cần làm với điểm dự đoán được tạo trước đó?

**Gợi ý:** Xác định kết quả nào phụ thuộc dữ liệu sai; tùy mục đích, quyền và điều kiện xử lý, cần cập nhật, tính lại, gắn cờ lỗi thời, hạn chế sử dụng hoặc xóa kết quả liên quan. Chỉ sửa một cột gốc chưa chắc đủ.

**Câu hỏi 5:** Thu thập thông qua nhà cung cấp thứ ba có làm giảm trách nhiệm về quyền riêng tư không?

**Gợi ý:** Không mặc nhiên. Tổ chức vẫn cần làm rõ vai trò, căn cứ xử lý, nguồn gốc, mục đích, phạm vi chia sẻ, tính chính xác, người nhận, nghĩa vụ theo luật và hợp đồng tương ứng.

## 14. Danh sách kiểm tra trước khi phát hành tính năng

Nhóm sản phẩm, kỹ thuật, dữ liệu và người phụ trách quyền riêng tư có thể xác nhận:

- [ ] Mục đích của từng luồng **thu thập** và từng loại dữ liệu **tạo ra** đã được nêu cụ thể.
- [ ] Từng trường dữ liệu có lý do cần; đã giảm loại dữ liệu, độ chi tiết, tần suất, thời gian quan sát và số nơi lưu.
- [ ] Đã kiểm kê biểu mẫu, API, webhook, SDK, log, tác vụ nền, mô hình và bên thứ ba có thể phát sinh dữ liệu.
- [ ] Đã xem xét cơ sở xử lý, thông báo và lựa chọn phù hợp với hoạt động cụ thể.
- [ ] Đã xác định các loại dữ liệu cá nhân, dữ liệu nhạy cảm và rủi ro cho nhóm cần bảo vệ đặc biệt.
- [ ] Đã phân biệt dữ liệu quan sát, tính toán, suy diễn và đánh giá; không xem nhãn dự đoán là sự thật chắc chắn.
- [ ] Đã kiểm tra xác thực, phân quyền, chất lượng dữ liệu, chống sự kiện giả và chống ghi trùng.
- [ ] Log và công cụ giám sát không thu hoặc phơi lộ dữ liệu cá nhân ngoài nhu cầu vận hành.
- [ ] Có danh mục nguồn gốc và quan hệ phụ thuộc từ dữ liệu gốc tới chỉ số, hồ sơ và nơi nhận.
- [ ] Dữ liệu nguồn và kết quả tạo ra có nguyên tắc lưu giữ, lịch xóa, xử lý bản sao riêng.
- [ ] Đã xét cách thực hiện quyền của chủ thể đối với dữ liệu nguồn và dữ liệu phát sinh.
- [ ] Đã đánh giá rủi ro quyền riêng tư và PIA/DPIA khi cần, có người chịu trách nhiệm và điểm rà soát lại khi mục đích thay đổi.

## 15. Ghi nhớ

**Thu thập** là tiếp nhận hoặc ghi nhận dữ liệu từ con người, thiết bị, hoạt động hệ thống và nguồn bên ngoài. **Tạo dữ liệu** là hình thành bản ghi, chỉ số, nhận xét, phân nhóm hoặc suy diễn mới bằng xử lý nghiệp vụ, quy tắc, con người hay mô hình. Kết quả tạo ra có thể tiếp tục là **dữ liệu cá nhân** khi liên quan đến người nhận diện được, dù hệ thống tự tính và dù dự đoán có thể sai.

Một thiết kế tốt bắt đầu bằng **mục đích rõ ràng**, chọn **dữ liệu tối thiểu**, xác định **cơ sở xử lý và minh bạch phù hợp**, bảo vệ luồng thu, kiểm tra chất lượng và lưu **nguồn gốc/quan hệ phụ thuộc**. Những quyết định này phải hỗ trợ các bước tiếp theo: sử dụng, chia sẻ, lưu giữ, đính chính, thực hiện quyền, xóa dữ liệu và đánh giá tác động.

**Privacy by Design bắt đầu trước khi dữ liệu đầu tiên được thu hoặc giá trị đầu tiên được tính ra: tổ chức cần biết mình đang tạo ra hiểu biết gì về một người, vì mục đích nào và bảo vệ quyền của họ ra sao.**
