# Chia sẻ một lần và chia sẻ định kỳ

Một doanh nghiệp sử dụng nền tảng học tập muốn nhận báo cáo tỷ lệ hoàn thành khóa học của nhân viên. Ban đầu, người quản lý yêu cầu **một tệp CSV duy nhất** để tổng kết chương trình. Sau đó, bộ phận vận hành đề xuất tự động gửi **một tệp mới vào ngày đầu mỗi tháng**. Vài tuần tiếp theo, nhóm kỹ thuật muốn đồng bộ mọi thay đổi tiến độ theo thời gian thực qua API, còn một nhà cung cấp phân tích đề nghị giữ bản sao lâu dài để “tiện đối chiếu”.

Bốn phương án trên không tương đương nhau. Chúng có thể dùng cùng những trường dữ liệu, nhưng **khác số lần tiết lộ, thời điểm, điều kiện kích hoạt, khả năng kiểm soát khi quyền hoặc mục đích thay đổi, lượng dữ liệu tích lũy và nguy cơ dữ liệu lan truyền**. Một phê duyệt cho lần xuất đầu tiên không tự cấp phép cho pipeline định kỳ hoặc đồng bộ liên tục.

**Chia sẻ một lần** và **chia sẻ định kỳ** là hai hình thức chuyển giao hoặc cho phép bên khác tiếp cận dữ liệu. Cả hai phải được đánh giá theo **mục đích, vai trò các bên, phạm vi dữ liệu, căn cứ và điều kiện xử lý, quyền của chủ thể dữ liệu, bảo vệ kỹ thuật, trách nhiệm sau khi nhận và vòng đời lưu giữ/xóa**. Điểm khác biệt quan trọng là chia sẻ định kỳ tạo ra một **cam kết xử lý lặp lại**: các điều kiện hôm nay có thể không còn đúng vào tháng sau.

Bài học thuộc chương **Chia sẻ và tiết lộ dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**, nối tiếp phạm vi học bảo vệ quyền riêng tư trong toàn bộ vòng đời: xác định mục đích, tối thiểu hóa dữ liệu, thông báo minh bạch, quyền của chủ thể, *Privacy by Design*, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

> **Lưu ý pháp lý:** Không có một quy tắc pháp luật chung cho mọi quốc gia nói rằng chia sẻ một lần luôn đơn giản hoặc định kỳ luôn phải xin lại đồng ý. Căn cứ xử lý, nghĩa vụ thông báo, sự đồng ý khi áp dụng, vai trò các bên, chuyển dữ liệu xuyên biên giới, loại dữ liệu nhạy cảm và quyền của cá nhân phải được đánh giá **theo pháp luật, hợp đồng và tình huống thực tế**. Ví dụ trong bài minh họa thiết kế kiểm soát, không xác nhận một hoạt động cụ thể được phép triển khai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **chia sẻ một lần**, **chia sẻ định kỳ**, **chia sẻ theo sự kiện**, **đồng bộ liên tục** và **cấp quyền truy cập thường trực**.
2. Giải thích vì sao **tần suất chuyển giao** ảnh hưởng đến rủi ro quyền riêng tư ngay cả khi schema dữ liệu không đổi.
3. Thiết kế hồ sơ chia sẻ mô tả bên gửi, bên nhận, vai trò, mục đích, căn cứ, dữ liệu, người có dữ liệu, kênh truyền, thời gian, quyền và lưu/xóa.
4. Xác định điểm phê duyệt cho **một lần giao**, cho **chương trình chia sẻ lặp lại** và cho **từng đợt thực thi**.
5. Áp dụng nguyên tắc tối thiểu hóa qua danh sách trường, lọc dòng, hạn chế bản xuất, dữ liệu tổng hợp và delta.
6. Kiểm soát thay đổi về dữ liệu, bên nhận, mục đích, hợp đồng, lựa chọn/quyền của người dùng và thời hạn trong một pipeline định kỳ.
7. Thiết kế manifest, lịch thực thi, chính sách export, mã hóa, cơ chế xác nhận, retry, revoke và log có thể kiểm chứng.
8. Phối hợp thực hiện quyền truy cập, sửa, xóa, phản đối hoặc rút lại sự đồng ý khi áp dụng với bản sao đã chia sẻ.
9. Xây dựng bộ kiểm thử, chỉ số và quy trình đánh giá lại khi chương trình chia sẻ biến đổi.
10. Phân tích một tình huống nền tảng học tập gửi báo cáo cho doanh nghiệp và nhà cung cấp phân tích.

## 2. Thế nào là chia sẻ và tiết lộ dữ liệu?

### 2.1. Chia sẻ không chỉ là gửi file

Trong bài này, **chia sẻ dữ liệu** là việc cho một bên nhận xác định tiếp cận hoặc xử lý dữ liệu trong phạm vi đã xác định. Hình thức có thể gồm:

- Gửi một tệp có cấu trúc hoặc tài liệu.
- Cấp quyền tải xuống dữ liệu từ cổng quản trị.
- Trả dữ liệu qua API cho hệ thống khác.
- Đẩy sự kiện hoặc bản ghi qua queue, webhook, message broker.
- Cho tài khoản bên nhận truy vấn một bảng hoặc dashboard.
- Đồng bộ sang kho phân tích, hệ thống nhân sự, nhà cung cấp hoặc đối tác.
- Đưa dữ liệu vào công cụ AI hoặc một dịch vụ xử lý bên ngoài.

**Không nhất thiết phải có email hoặc đường truyền ra Internet mới được gọi là chia sẻ.** Việc một bộ phận nội bộ nhận quyền sử dụng dữ liệu cho mục đích mới cũng cần đánh giá giới hạn mục đích và quyền truy cập. Tuy nhiên, chuyển dữ liệu giữa các pháp nhân hoặc sang bên thứ ba có thể làm phát sinh nghĩa vụ khác; không đồng nhất mọi loại chia sẻ về mặt pháp lý.

### 2.2. “Tiết lộ” và “chia sẻ” có thể khác nhau theo ngữ cảnh

Trong một số khung pháp luật hoặc tài liệu, *disclosure* nhấn mạnh việc làm dữ liệu sẵn có cho một bên nhận, còn *sharing* có thể chỉ mối quan hệ trao đổi rộng hơn. **Không dùng tên gọi để suy trách nhiệm pháp lý.** Quan trọng là dữ liệu thực sự được làm sẵn có cho ai, với mục đích, cách thức và thẩm quyền nào.

### 2.3. Những vai trò cần xác định

- **Bên gửi hoặc chủ nguồn:** hệ thống, bộ phận hoặc pháp nhân có dữ liệu.
- **Bên quyết định mục đích/phương tiện thiết yếu:** tùy pháp luật có thể tương tự vai trò *controller*.
- **Bên xử lý theo chỉ dẫn:** có thể tương tự *processor* trong một số luật.
- **Bên nhận độc lập hoặc cùng quyết định:** có thể có mục đích và nghĩa vụ riêng.
- **Bên nhận tiếp theo:** nhà thầu phụ, nhà cung cấp cloud hoặc đơn vị được chuyển tiếp.
- **Chủ thể dữ liệu:** người học, giảng viên, nhân viên, phụ huynh, người thứ ba trong tài liệu.

Vai trò phải dựa vào **hành vi và thỏa thuận thực tế**, không đơn thuần là nhãn “đối tác”, “vendor” hoặc “khách hàng”.

## 3. Phân biệt chia sẻ một lần và chia sẻ định kỳ

| Đặc điểm | Chia sẻ một lần | Chia sẻ định kỳ |
| --- | --- | --- |
| **Số lần** | Một hoạt động chuyển giao hoặc mở truy cập giới hạn rõ. | Nhiều hoạt động theo lịch hoặc điều kiện lặp lại. |
| **Điểm bắt đầu** | Một nhu cầu, sự kiện hoặc yêu cầu cụ thể. | Một quy tắc/schedule hoặc quan hệ tích hợp đang hoạt động. |
| **Phạm vi phê duyệt** | Một bản dữ liệu và bên nhận tại một mốc. | Một chương trình xử lý với hạn, kỳ, điều kiện và kiểm soát từng đợt. |
| **Biến động nguồn** | Có thể snapshot dữ liệu ở thời điểm đánh giá. | Dữ liệu, người có dữ liệu, quyền, hợp đồng có thể đổi giữa các kỳ. |
| **Rủi ro tích lũy** | Một bản giao có thể khó thu hồi, nhưng số lần giao được giới hạn. | Nhiều bản xuất, bản lịch sử, dữ liệu dẫn xuất, tích lũy dài hạn. |
| **Kiểm soát thực thi** | Kiểm tra trước chuyển giao và xác nhận sau giao. | Kiểm tra khi thiết lập **và tại từng lần chạy**. |
| **Kết thúc** | Đã giao, xác nhận nhận, xử lý bản nguồn/bản xuất theo quy tắc. | Dừng scheduler, token, quyền, queue/retry và quản lý các bản sao tồn. |
| **Giám sát** | Bên nhận, payload, biên bản giao, sự cố liên quan. | Mỗi batch/event, drift, thay đổi quyền, lỗi, trùng lặp, quá hạn, vendor. |
| **Đánh giá lại** | Khi có đợt mới hoặc dùng tiếp ngoài phạm vi đã duyệt. | Theo mốc và trigger khi mục đích, dữ liệu, bên nhận, luật hoặc rủi ro đổi. |

### 3.1. Một lần xuất không phải sự cho phép dùng vô thời hạn

Bên nhận đã nhận một tệp không đồng nghĩa họ được **giữ và sử dụng cho bất kỳ mục đích nào mãi mãi**. Trách nhiệm và giới hạn sau khi nhận phải dựa trên vai trò, căn cứ, hợp đồng và quy định áp dụng.

### 3.2. Một lịch định kỳ không biến mọi lần giao thành hợp lệ

Ngay cả khi đã duyệt lịch “ngày đầu tháng”, từng đợt vẫn có thể phải dừng nếu **nguồn dữ liệu thêm trường mới, bên nhận đổi mục đích, quan hệ khách hàng kết thúc hoặc quyền/lựa chọn liên quan thay đổi**.

### 3.3. Đừng dùng nhãn “một lần” để che hoạt động lặp lại

Ba lần xuất thủ công mỗi tháng, mỗi lần tạo một ticket “one-off”, có thể trên thực tế là **một chuỗi chia sẻ thường xuyên**. Cần xem mô hình hoạt động, mục đích, tần suất và rủi ro tích lũy; có thể phải chuyển sang quản trị như chương trình định kỳ.

## 4. Những biến thể của tần suất và cơ chế

### 4.1. Một lần (*one-off export*)

Một người có thẩm quyền tạo tệp chỉ chứa các bản ghi cần thiết, giao cho bên nhận đã xác định và lưu bằng chứng chuyển giao.

Ví dụ: xuất danh sách học viên đã được cấp chứng nhận cho một đợt nghiệm thu **nếu mục đích, dữ liệu, bên nhận và các điều kiện phù hợp**.

### 4.2. Theo lịch (*scheduled batch*)

Hệ thống tạo bản xuất vào các mốc cố định: hằng ngày, tuần, tháng, quý. Định kỳ không có nghĩa phải gửi **toàn bộ** dữ liệu mỗi lần.

### 4.3. Theo sự kiện (*event-driven sharing*)

Hệ thống gửi một sự kiện khi học viên hoàn thành khóa, sửa email hoặc có quyết định quyền mới. Tuy không dựa trên đồng hồ, đây vẫn là **luồng lặp lại** nếu được kích hoạt nhiều lần.

### 4.4. Đồng bộ gần thời gian thực hoặc liên tục

API polling, CDC (*change data capture*), webhook, streaming hoặc replicated dataset làm dữ liệu đi ra gần liên tục. Các hệ thống này cần kiểm tra **scope, dữ liệu đầu ra, thứ tự sự kiện và thay đổi chính sách ngay trong luồng**, không chỉ lúc tạo credential.

### 4.5. Quyền truy cập thường trực vào dashboard/API

Nếu bên nhận có token để gọi API bất kỳ lúc nào, không nên phân loại là “một lần” chỉ vì ngày đầu chưa có request nào. Đây là **khả năng truy cập tiếp diễn** và cần giới hạn thời hạn, hành động, tần suất và giám sát.

### 4.6. Chia sẻ kết quả và chia sẻ dữ liệu nguồn

Trả về **tỷ lệ hoàn thành** khác việc gửi **danh sách tên, từng lần xem video và câu trả lời bài kiểm tra**. Khi thiết kế kênh chia sẻ, luôn hỏi liệu có thể chỉ giao **kết quả tối thiểu phục vụ mục tiêu** thay cho dữ liệu nguồn.

## 5. Điều cần đánh giá trước mọi hình thức chia sẻ

Một bản yêu cầu chia sẻ tốt trả lời các câu hỏi sau:

1. **Ai gửi?** Pháp nhân, bộ phận, hệ thống và người có thẩm quyền.
2. **Ai nhận?** Pháp nhân, hệ thống đích, nhóm người dùng, bên phụ và mục đích riêng nếu có.
3. **Vì sao chia sẻ?** Mục đích được mô tả đủ cụ thể, phù hợp hoạt động xử lý đã đánh giá.
4. **Dựa vào điều kiện nào?** Căn cứ xử lý, hợp đồng, thông báo và lựa chọn/quyền theo luật áp dụng.
5. **Dữ liệu gì?** Trường, loại, nguồn, độ nhạy cảm, khả năng tái nhận diện và dữ liệu người thứ ba.
6. **Về ai?** Nhóm chủ thể, người lao động, trẻ em, khách hàng và nhóm dễ tổn thương.
7. **Cần đến mức nào?** Có thể tổng hợp, giảm trường, lọc dòng hoặc tạo báo cáo thay thế?
8. **Chuyển thế nào?** File, API, SFTP, webhook, queue, quyền dashboard; môi trường và nơi xử lý.
9. **Bao lâu?** Một lần, các kỳ, thời gian chương trình, lịch xem lại và điều kiện kết thúc.
10. **Giữ bao lâu?** Thời hạn/tiêu chí lưu ở bên gửi, bản xuất, bên nhận và bản sao.
11. **Quyền xử lý ra sao?** Truy cập, sửa, xóa, phản đối/rút lại khi áp dụng; phối hợp với bên nhận.
12. **Bằng chứng gì?** Quyết định, payload mẫu, kết quả kiểm thử, giao nhận, log và xử lý sai lệch.

**Nếu chưa biết bên nhận sẽ dùng dữ liệu cho mục đích gì, “đã mã hóa đường truyền” chưa đủ để cho phép chia sẻ.**

## 6. Mục đích chia sẻ phải riêng và đủ cụ thể

### 6.1. Cùng dữ liệu, hai mục đích khác nhau

Một email học viên có thể được dùng để cấp tài khoản; một bản xuất cho khách hàng doanh nghiệp có thể phục vụ vận hành chương trình; một bên tiếp thị muốn dùng email để quảng cáo. Cùng một trường **không đồng nghĩa cùng căn cứ, quyền, giới hạn sử dụng hoặc bên nhận được phép**.

### 6.2. Mục đích ban đầu không tự bao phủ mục đích mới

Nếu nền tảng thu lịch sử học nhằm giúp học viên theo dõi tiến độ, việc gửi lịch sử này cho HR để suy ra năng suất làm việc có thể là **mục đích mới**. Phải đánh giá lại điều kiện, minh bạch, tính cần thiết, độ chính xác, quyền và rủi ro. Không chỉ đổi tên tệp thành `training_report.csv` để coi đó là mục đích cũ.

### 6.3. Ghi mã mục đích và trường dữ liệu

Ví dụ:

| Purpose ID minh họa | Mục đích ứng viên | Dữ liệu có thể cần xem xét | Điều cần đặc biệt chú ý |
| --- | --- | --- | --- |
| `course-completion-audit` | Đối chiếu hoàn thành khóa theo chương trình. | Mã người học được duyệt, trạng thái hoàn thành, mốc chứng nhận. | Ai được nhận, bao lâu, có cần tên và điểm cá nhân không? |
| `aggregate-learning-planning` | Lập kế hoạch chương trình đào tạo. | Tổng hợp mức nhóm. | Nhóm nhỏ có thể bị suy ra danh tính. |
| `account-notification-service` | Gửi thông báo thiết yếu. | Địa chỉ liên hệ cần thiết và loại thông báo. | Nhà cung cấp dùng cho mục đích riêng hay không? |
| `optional-course-marketing` | Gửi giới thiệu khóa mới khi phù hợp. | Địa chỉ liên hệ được phép cho mục đích. | Quyền, điều kiện và lựa chọn theo từng hoạt động. |
| `ai-learning-recommendation` | Gợi ý nội dung học. | Tập dữ liệu tối thiểu đã xác định. | AI/vendor, prompt, dữ liệu suy luận, dùng tiếp và quyền. |

Đây là những **mục đích ứng viên cần được thẩm định**, không phải danh sách mặc định hợp pháp.

## 7. Căn cứ xử lý, thông báo và lựa chọn không thay thế nhau

### 7.1. Chia sẻ cần điều kiện thực chất

Cần đánh giá căn cứ phù hợp cho **hoạt động chuyển giao và mục đích của bên nhận** theo vai trò các bên. Không phải mọi hoạt động chia sẻ đều bắt buộc dựa trên consent, và consent không hợp thức hóa mọi hoạt động nếu thiếu điều kiện khác.

### 7.2. “Người học đã đồng ý chính sách” không phải giấy phép chung

Một checkbox chung không tự giải quyết:

- Phạm vi mục đích.
- Bên nhận và cách dùng tiếp.
- Thẩm quyền của người lựa chọn.
- Sự tự nguyện và khả năng rút lại khi áp dụng.
- Dữ liệu trẻ em, nhân viên hoặc người thứ ba.
- Thời hạn hoặc phạm vi của các đợt chia sẻ sau.

### 7.3. Thông báo phải phản ánh luồng thực tế

Nếu dữ liệu được gửi hằng tháng cho một bộ phận khác hoặc một pháp nhân khác, phải xác định **nghĩa vụ thông báo và mức thông tin cần cung cấp** theo luật áp dụng. Không chỉ cập nhật một đường dẫn chính sách mà bỏ qua API, webhook hoặc đối tác đang nhận dữ liệu.

### 7.4. Bên nhận có nghĩa vụ riêng

Bên nhận có thể xử lý theo chỉ dẫn hoặc cho mục đích độc lập, tùy luật và thỏa thuận. Nếu họ xác định mục đích riêng, không thể chỉ gắn nhãn “processor” trong hợp đồng để bỏ qua thực tế đó.

## 8. Tối thiểu hóa dữ liệu trước khi gửi

### 8.1. Bắt đầu từ đầu ra nghiệp vụ

Câu hỏi là **“Bên nhận cần biết điều gì để hoàn thành nhiệm vụ?”**, không phải “Trong database có những trường nào tiện xuất?”.

Ví dụ báo cáo hoàn thành khóa:

| Trường | Tình huống được đề xuất | Câu hỏi minimization |
| --- | --- | --- |
| Mã người học trong chương trình | Đối chiếu danh sách được phân quyền. | Có thể dùng mã dự án thay mã tài khoản toàn hệ thống không? |
| Trạng thái hoàn thành | Kết quả chương trình. | Có cần thời gian xem từng video không? |
| Ngày chứng nhận | Xác nhận mốc hoàn thành. | Chỉ gửi khi thật sự cần? |
| Email công việc | Liên hệ/đối chiếu nếu cần. | Có thể đối chiếu qua mã đã có thay vì email không? |
| Số điện thoại | Thường không cần cho báo cáo hoàn thành. | Vì sao phải có? |
| Ngày sinh/giới tính | Có thể không liên quan mục tiêu. | Cần loại khỏi schema nếu không có lý do cụ thể. |
| Nội dung bài làm | Có thể chứa thông tin nhạy cảm/người thứ ba. | Có nhất thiết phải xem không? |
| Thời gian xem từng phút | Dữ liệu hành vi chi tiết. | Có nguy cơ dùng làm giám sát nhân viên không? |

### 8.2. Lọc hàng, cột và khoảng thời gian

Một export được phê duyệt cho **tenant A, khóa X, kỳ tháng 10** không nên trả cả tenant B, khóa khác hoặc dữ liệu quá hạn phạm vi.

Nên cấu hình:

- `tenant_scope` hoặc tập tổ chức được phép.
- `course_scope` và đối tượng thuộc chương trình.
- `allowed_fields`.
- `reporting_window`.
- `purpose_id` và `recipient_id`.
- `max_records` hoặc giới hạn tương xứng.
- Điều kiện loại trừ bản ghi không đủ điều kiện, nếu được xác định.
- Chính sách dữ liệu tổng hợp/ẩn trường khi phù hợp.

### 8.3. Tổng hợp không luôn đồng nghĩa ẩn danh

Một tỷ lệ 50% trong nhóm hai người có thể giúp người xem suy ra ai chưa hoàn thành. Cần xem **nguy cơ liên kết với những thông tin khác mà bên nhận có**, không chỉ có hay không cột tên.

### 8.4. Delta thay vì full snapshot

Với chia sẻ định kỳ, gửi **chỉ những thay đổi cần thiết** có thể giảm dung lượng và bản sao, nhưng cần xem:

- Bên nhận có thực sự cần toàn bộ lịch sử không?
- Delta có làm lộ lịch sử sửa chữa hoặc thông tin nhạy cảm khác không?
- Xóa hoặc thu hồi bản ghi có được truyền và thực hiện không?
- Có thể xây dựng lại trạng thái đúng khi thiếu một kỳ không?
- Cơ chế reconciliation có tạo bản full dump thường xuyên ngoài phạm vi không?

**Delta chỉ giúp giảm một số rủi ro; không tự giải quyết mục đích hay nghĩa vụ.**

## 9. Đánh giá và quản trị bên nhận

### 9.1. Bên nhận phải được nhận diện cụ thể

“Đối tác” là nhãn quá rộng. Hồ sơ cần biết **pháp nhân hoặc hệ thống nhận**, người phụ trách, nơi lưu, loại quyền, bên phụ có liên quan và mục đích sử dụng.

Nếu một tập đoàn có nhiều pháp nhân, không tự coi việc chuyển giữa mọi công ty trong nhóm là nội bộ không cần đánh giá.

### 9.2. Vai trò xử lý và hợp đồng

Pháp chế/privacy và người quản lý vendor cần xem theo luật áp dụng:

- Ai quyết định mục đích và phương tiện xử lý?
- Ai chỉ nhận dữ liệu theo chỉ dẫn?
- Bên nhận có mục đích riêng hoặc được chuyển tiếp không?
- Điều kiện bảo mật, phân quyền và hỗ trợ quyền chủ thể ra sao?
- Các điều khoản lưu giữ/xóa hoặc trả lại dữ liệu khi kết thúc?
- Có yêu cầu kiểm tra hoặc chứng minh việc khắc phục không?
- Các bên phối hợp ra sao khi xảy ra sự cố?

Một DPA hoặc hợp đồng ký đúng **không thay kiểm tra payload thật hoặc chứng minh pipeline không gửi thừa dữ liệu**.

### 9.3. Chuyển dữ liệu giữa khu vực pháp lý

Khi dữ liệu được xử lý ở nơi khác, cần đánh giá **luật áp dụng, vai trò các bên, loại chuyển giao, điều kiện bổ sung và hệ quả thực tế**. Địa điểm đặt máy chủ không phải yếu tố duy nhất. Không tự khẳng định một nhà cung cấp hoặc quốc gia luôn hợp lệ/không hợp lệ mà chưa xem bối cảnh.

### 9.4. Thay đổi bên nhận

Nếu vendor thay bên phụ, hệ thống đích, địa điểm hoặc mục đích dùng tiếp, phải có trigger review phù hợp **trước khi dữ liệu của kỳ tiếp theo đi ra**, không mặc định hợp đồng/lịch cũ đủ mãi mãi.

## 10. Đặc thù của chia sẻ một lần

### 10.1. Chốt một snapshot có phạm vi

Một lần chia sẻ nên có một **bản kê (manifest)** nêu:

- Bên nhận cụ thể và mục đích.
- Nguồn dữ liệu và mốc snapshot.
- Danh sách trường hoặc data contract.
- Số lượng bản ghi, khoảng thời gian, tập đối tượng.
- Phê duyệt/điều kiện trước giao.
- Kênh truyền và người xác nhận nhận.
- Thời hạn hoặc tiêu chí xử lý bản sao tại hai bên.
- Cách phát hiện sai nguồn/sai bản ghi hoặc giao nhầm.

### 10.2. Phê duyệt phải gắn với tệp thật

Một người phê duyệt yêu cầu “xuất 50 chứng nhận” không có nghĩa tệp chứa 5.000 hồ sơ được phép chỉ vì tên file giống. Cần có **kiểm tra trường, số dòng, nguồn và bên nhận trước khi giao**.

### 10.3. Hạn chế dùng đường truyền khó thu hồi

Email chứa tệp đính kèm, đường link công khai hoặc kênh chat không được quản trị có thể làm bản sao lan truyền và khó kiểm soát. Có thể ưu tiên **kênh giao tệp có xác thực, hạn tải, quyền riêng cho bên nhận, mã hóa và ghi nhận truy cập** khi phù hợp.

Không hứa rằng link hết hạn nghĩa là **bản đã tải về biến mất**.

### 10.4. Xác nhận sau giao

Bên nhận xác nhận tệp đúng phạm vi, người nhận đúng, lỗi định dạng hoặc phần dữ liệu thừa phải xử lý thế nào. Nếu giao nhầm, cần **ngăn lan truyền, đánh giá sự cố/nghĩa vụ và phối hợp xử lý**, không chỉ gửi tệp mới rồi bỏ qua tệp cũ.

### 10.5. Chia sẻ một lần nhưng xử lý tiếp kéo dài

Sau khi nhận snapshot, bên nhận có thể nhập vào ERP, email, warehouse, backup. Vì vậy hồ sơ chia sẻ một lần cần vẫn có **cơ chế hỗ trợ thực hiện quyền, xử lý sai sót, lưu giữ và kết thúc hợp đồng**, theo vai trò/nghĩa vụ áp dụng.

## 11. Đặc thù của chia sẻ định kỳ

### 11.1. Một approval cho chương trình, không phải “allow forever”

Chương trình chia sẻ có thể được phê duyệt với:

1. Mục đích và căn cứ/điều kiện đã đánh giá.
2. Bên nhận và vai trò cụ thể.
3. Field/row allowlist, khoảng thời gian và kênh.
4. Lịch hoặc điều kiện gửi.
5. Cơ chế kiểm tra tại mỗi đợt.
6. Thời hạn hiệu lực chương trình và lịch review.
7. Trigger dừng/sửa khi luật, hợp đồng, dữ liệu, quyền hoặc mục đích thay đổi.
8. Rủi ro còn lại, monitoring, sự cố và chủ sở hữu.
9. Điều kiện chấm dứt và xử lý bản sao tại bên nhận.

Không phải mọi đợt đều cần một cuộc họp phê duyệt thủ công. Có thể **tự động hóa các kiểm tra bắt buộc** từ policy đã duyệt trong đúng phạm vi; các trường hợp vượt phạm vi phải dừng hoặc chuyển đánh giá.

### 11.2. Trước mỗi kỳ cần kiểm tra gì?

| Điều kiện | Tại sao phải kiểm tra lại? |
| --- | --- |
| Chương trình còn hiệu lực? | Có thể hết hạn, bị thu hồi hoặc bị đình chỉ. |
| Bên nhận còn được phép? | Hợp đồng, vai trò hoặc token có thể đã thay đổi. |
| Mục đích còn phù hợp? | Dịch vụ hoặc chương trình đào tạo có thể kết thúc. |
| Schema không thay ngoài allowlist? | Dev có thể thêm trường nhạy cảm. |
| Tập đối tượng còn đúng? | Người học chuyển tenant, rời công ty hoặc đổi chương trình. |
| Quyền/lựa chọn liên quan còn hiệu lực? | Có thể xuất hiện quyết định mới theo mục đích. |
| Retention/điều kiện giữ có thay đổi? | Có thể phải xóa hoặc hạn chế một phần dữ liệu. |
| Nơi xử lý/bên phụ có đổi? | Vendor có thể thay cấu hình hoặc điều khoản. |
| Kiểm soát bảo mật và kênh truyền hoạt động? | Credential hoặc endpoint có thể bị sai/lộ. |
| Kỳ trước đã hoàn tất hay có sự cố đang mở? | Tránh gửi lại hoặc tiếp tục luồng chưa khắc phục. |

### 11.3. Thay đổi mục đích giữa chu kỳ

Nếu khách hàng muốn chuyển từ “báo cáo hoàn thành” sang “xếp hạng hiệu suất nhân viên”, không được chỉ sửa `report_name` và để scheduler chạy. Cần **đánh giá mục đích mới và thiết kế lại phạm vi**, có thể phải dừng luồng cũ hoặc từ chối.

### 11.4. Không để lịch hoạt động vượt hợp đồng

Token còn hạn không phải bằng chứng hợp đồng còn hiệu lực. Khi chương trình kết thúc, cần **tắt scheduler, chặn pull API, thu hồi quyền và phối hợp xử lý bản sao**, không chỉ ngừng gửi email thông báo.

## 12. Giao tiếp theo sự kiện và chia sẻ gần thời gian thực

### 12.1. Mỗi event là một lần tiết lộ dữ liệu

Một webhook `course.completed` có thể được gửi hàng nghìn lần. Mỗi event phải tuân theo phạm vi bên nhận, mục đích, schema và điều kiện hiện hành tương ứng.

### 12.2. Event schema tối thiểu

Không nên gửi nguyên hồ sơ người học chỉ vì consumer cần biết “đã hoàn thành hay chưa”.

~~~json
{
  "event_type": "course.completed",
  "event_version": "v1",
  "program_ref": "PROGRAM-DEMO",
  "subject_ref": "RECIPIENT-SCOPED-LEARNER-17",
  "course_ref": "COURSE-DEMO-1",
  "completed_at": "2026-11-30T09:00:00+07:00",
  "event_id": "EVENT-DEMO-005",
  "example_only": true
}
~~~

Đây là dữ liệu minh họa; việc gửi các trường trên vẫn phải phù hợp **mục đích, vai trò và quyền của chủ thể** trong tình huống thực tế.

### 12.3. Retry và gửi lặp

Một event có thể được thử gửi lại khi timeout. Hệ thống cần:

- `event_id` hoặc idempotency key để phát hiện trùng.
- Giới hạn số lần retry, thời hạn và cơ chế dead-letter an toàn.
- Kiểm tra lại trạng thái chương trình và điều kiện tại lúc retry khi cần.
- Không gửi sang endpoint dự phòng chưa được đánh giá.
- Không ghi toàn bộ payload nhạy cảm vào log lỗi hoặc dead-letter queue.
- Có cách xác nhận bên nhận không xử lý lại nhiều lần theo cách tạo bản sao thừa.

### 12.4. Thứ tự sự kiện

Ví dụ có event sửa trạng thái chứng nhận sau một event hoàn thành. Nếu bên nhận xử lý theo thứ tự ngược, dữ liệu của họ có thể sai. Cần quy định **version, ordering, correction và reconciliation**; không coi webhook “đã gửi” là bằng chứng trạng thái cuối đã đúng.

### 12.5. Sự kiện xóa hoặc thu hồi

Một cơ chế thông báo thay đổi dữ liệu có thể cần event hỗ trợ **ngừng xử lý, xóa, sửa hoặc hạn chế** theo quyết định phù hợp. Điều này yêu cầu kiểm soát quyền của luồng event, không công khai nội dung cá nhân không cần thiết trong các thông điệp quản trị.

## 13. Bản đồ luồng chia sẻ và các điểm kiểm soát

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu người học"] --> B["Data map + phân loại + mục đích"]
    B --> C["Hồ sơ sharing program / one-off request"]
    C --> D["Đánh giá pháp lý, privacy và đối tác"]
    D --> E{"Đủ điều kiện và được phê duyệt?"}
    E -- "Không" --> X["Không chuyển dữ liệu; bổ sung hoặc thu hẹp"]
    E -- "Có" --> F["Export/API policy gate"]
    F --> G["Lọc tenant, người học, trường, thời gian"]
    G --> H["Áp dụng hạn chế quyền/lựa chọn liên quan"]
    H --> I["Kiểm tra schema + payload + bên nhận"]
    I --> J{"Payload hợp lệ?"}
    J -- "Không" --> X
    J -- "Có" --> K["Gửi qua kênh có kiểm soát"]
    K --> L["Bên nhận xử lý theo phạm vi"]
    L --> M["Xác nhận giao, log tối thiểu, lifecycle"]
    M --> N["Review từng kỳ / thay đổi / chấm dứt"]
    N --> F
    N --> O["Dừng, thu hồi, xử lý bản sao khi kết thúc"]
~~~

Sơ đồ mô tả một kiến trúc tham khảo. Với **chia sẻ một lần**, quy trình kết thúc ở xác nhận giao và theo dõi nghĩa vụ sau giao. Với **chia sẻ định kỳ**, mỗi lần quay lại `F` phải dùng các điều kiện và quyết định hiện hành, không tái sử dụng vô điều kiện một approval cũ.

### 13.1. Điểm kiểm tra kỹ thuật nên nằm trước khi dữ liệu rời nguồn

Nếu export job đã tạo tệp 100.000 dòng rồi mới kiểm tra người nhận và quyền, dữ liệu thừa đã được xử lý và có thể lọt vào bộ nhớ, log, kho tạm hoặc backup. Nên **lọc và áp chính sách càng sớm càng phù hợp**, đồng thời kiểm tra lại tại ranh giới giao.

### 13.2. Kiểm soát bên nhận không chỉ ở API gateway

Một service có thể có quyền `read_all` trên warehouse nhưng chỉ được gửi `completion_status` qua API. Nếu có đường SFTP, dashboard, email hoặc công cụ BI bên cạnh, cần bảo đảm **mọi đường thực tế** tuân cùng giới hạn.

## 14. Data sharing agreement và hợp đồng

### 14.1. Những nội dung cần được xem xét

Tùy quan hệ và luật áp dụng, thỏa thuận hoặc phụ lục có thể cần xác định:

- Các bên, vai trò và nguồn dữ liệu.
- Mục đích được phép, những cách dùng bị cấm.
- Dữ liệu và nhóm chủ thể; dữ liệu nhạy cảm khi liên quan.
- Kênh, tần suất, phạm vi, bên nhận phụ và nơi xử lý.
- Bảo mật, hạn chế truy cập, ghi log và quản lý sự cố.
- Hỗ trợ quyền truy cập, sửa, xóa, phản đối/rút lại khi áp dụng.
- Thời hạn và tiêu chí lưu, xóa/trả dữ liệu khi kết thúc.
- Chuyển tiếp cho bên khác, sử dụng AI/model training hoặc nghiên cứu.
- Báo cáo sự cố, đánh giá/kiểm tra và phối hợp khắc phục.
- Quy trình thay đổi, chấm dứt, trách nhiệm khi sai phạm.

**Tên hợp đồng không tự quyết định vai trò pháp lý**. Một “data processing agreement” không nên được dùng để che hoạt động bên nhận tự quyết định mục đích khác.

### 14.2. Đợt chia sẻ cụ thể cần nằm trong hợp đồng

Thỏa thuận nói “báo cáo hoàn thành” không tự cho phép export **điểm cá nhân, thời gian xem video, file bài làm hoặc dữ liệu trẻ em**. Cần có liên kết **hợp đồng → purpose → data contract → job/API → payload thật**.

### 14.3. Gia hạn hợp đồng và lịch chia sẻ

Khi hợp đồng gia hạn, không được tự suy **mọi điều khoản, bên phụ, dữ liệu và mục đích vẫn giống**. Khi hợp đồng kết thúc, quyền truy cập/pipeline phải có trigger chấm dứt rõ ràng.

## 15. Thiết kế hồ sơ chương trình chia sẻ

Một hồ sơ chia sẻ nên có ID ổn định, phiên bản và owner. Không nên chỉ lưu “sẽ gửi báo cáo mỗi tháng”.

~~~yaml
sharing_program_id: SHARE-LEARNING-DEMO-005
version: draft-1
mode: scheduled_batch
source:
  system: learning-platform
  dataset_ref: approved-completion-view
  owner: learning-data-owner
recipient:
  organization_ref: example-customer-tenant-A
  destination_ref: approved-secure-endpoint
  role_analysis_ref: pending_legal_review
processing:
  purpose_id: course-completion-audit
  lawful_basis_and_conditions_ref: pending_legal_review
  notice_and_choice_ref: pending_privacy_review
  rights_handling_ref: pending_privacy_review
  retention_rule_ref: pending_privacy_review
scope:
  tenant_ids:
    - demo-tenant-A
  course_ids:
    - demo-course-1
  fields_allowlist:
    - recipient_scoped_learner_id
    - completion_status
    - completion_date
  excluded_categories:
    - assessment_answer_content
    - phone
    - birth_date
    - sensitive_attachment
schedule:
  kind: monthly
  timezone: Asia/Ho_Chi_Minh
  activation_at: null
  end_at: null
  review_due_at: null
control:
  schema_validation: required
  authorization_check_each_run: required
  recipient_validation_each_run: required
  no_delivery_if_review_pending: true
  transport_ref: pending_security_review
  delivery_evidence_ref: pending
  export_retention_ref: pending
  incident_contact_ref: pending
termination:
  revoke_access: required
  stop_retries_and_future_jobs: required
  recipient_disposal_process_ref: pending
approval:
  status: not_approved
  authorized_decision_ref: null
example_only: true
~~~

**Không dùng mẫu này để tự bật một luồng production.** Giá trị `pending` cần được hoàn thành bằng dữ liệu và quyết định thực, cũng như kiểm tra các nghĩa vụ riêng theo bối cảnh.

### 15.1. One-off có thể dùng cùng cấu trúc

Với một lần chia sẻ, đặt `mode: one_off` và giới hạn vào **một snapshot, một operation ID, một bên nhận, một hạn và một lần giao**. Nếu cần giao lại do lỗi, phải xem đó là **retry được phép trong cùng phạm vi** hay một lần chia sẻ mới phải phê duyệt.

### 15.2. Có thể cần phiên bản data contract riêng

Ngoài hồ sơ pháp lý/quản trị, data contract cần mô tả tên trường, kiểu dữ liệu, enum, giới hạn, mục đích và semantics của bản ghi. Một thay đổi như thêm `engagement_score` không được phép lọt vào export chỉ vì serializer tự thêm field mới.

## 16. Manifest cho từng đợt giao

### 16.1. Tách quyết định chương trình với giao thực tế

Một chương trình chia sẻ được duyệt cho 12 tháng không có nghĩa 12 đợt đều đã chạy đúng. Mỗi đợt nên có **delivery manifest**:

~~~json
{
  "delivery_id": "DELIVERY-DEMO-005-2026-11",
  "sharing_program_ref": "SHARE-LEARNING-DEMO-005",
  "policy_version": "draft-1",
  "recipient_ref": "demo-tenant-A-approved-endpoint",
  "purpose_id": "course-completion-audit",
  "data_contract_version": "completion-v1",
  "reporting_period": "2026-11",
  "rows": 120,
  "fields": [
    "recipient_scoped_learner_id",
    "completion_status",
    "completion_date"
  ],
  "payload_digest": "DEMO-NOT-A-REAL-CHECKSUM",
  "approval_check": "pending",
  "recipient_ack": "pending",
  "delivery_status": "not_sent",
  "personal_data_embedded_in_manifest": false,
  "example_only": true
}
~~~

Manifest giúp **đối chiếu thông tin của đợt giao**, nhưng không nên lưu toàn bộ nội dung nhạy cảm ở đây. `rows: 120` là con số giả định, không phải ngưỡng chấp thuận.

### 16.2. Checksum không chứng minh chia sẻ hợp pháp

Một digest có thể giúp phát hiện file bị thay đổi hoặc phân biệt bản giao, **không xác nhận nội dung phù hợp mục đích**, không chứng minh người nhận có thẩm quyền và không thay kiểm tra dữ liệu cá nhân thừa.

### 16.3. Không nhúng secret vào manifest

Khóa API, mật khẩu SFTP, token hoặc khóa giải mã không nên xuất hiện trong file manifest/ticket gửi rộng. Cần quản lý bằng hệ thống secret và quyền phù hợp.

## 17. Quy trình phê duyệt chia sẻ một lần

### 17.1. Bước 1 — Mô tả yêu cầu

Người đề nghị nêu mục đích, bên nhận, nhóm người có dữ liệu, tập trường và lý do không thể dùng báo cáo tổng hợp hoặc ít dữ liệu hơn.

### 17.2. Bước 2 — Phân tích điều kiện

Product/data owner, privacy/legal và quản lý bên nhận xem đúng phạm vi: vai trò, căn cứ, thông báo, lựa chọn/quyền, hợp đồng, nơi xử lý và rủi ro cần đánh giá thêm.

### 17.3. Bước 3 — Kiểm tra nguồn và thiết kế export

Kỹ thuật xác định schema, row filter, nguồn, thời điểm snapshot, quyền người tạo và kênh giao. QA kiểm tra kết quả với dữ liệu thử và một tập mẫu đã được phép dùng.

### 17.4. Bước 4 — Phê duyệt có điều kiện

Người có thẩm quyền duyệt **đúng một scope**. Nếu còn điều kiện chưa được đáp ứng thì **không được giao trước rồi bổ sung hồ sơ sau**.

### 17.5. Bước 5 — Giao và xác nhận

Dùng kênh phù hợp; xác nhận đúng bên nhận và phạm vi. Lưu bằng chứng tối thiểu: mã yêu cầu, schema version, số lượng, thời gian, kết quả giao và người xác nhận.

### 17.6. Bước 6 — Theo dõi bản sao và đóng

Kiểm tra liệu có bản xuất tạm tại hệ thống gửi, file tải, log hoặc bên nhận nào cần xử lý theo vòng đời. Đóng công việc có kết quả và chủ sở hữu phần còn tồn, không chỉ ghi “file sent”.

## 18. Quy trình quản trị chia sẻ định kỳ

### 18.1. Phê duyệt chương trình trước khi bật scheduler

Ngoài các bước của chia sẻ một lần, cần xác định:

- **Cửa sổ hiệu lực** cho toàn chương trình.
- Lịch chạy/múi giờ và trigger.
- Data contract và trường được phép.
- Cách lấy tập dữ liệu của kỳ.
- Điều kiện **kiểm tra lại mỗi đợt**.
- Quyền tạm và service identity cho worker.
- Nhận diện bên nhận và kiểm soát credential.
- Cơ chế dừng khẩn, thu hồi, retry/replay.
- Review định kỳ và trigger khi thay đổi.
- Kế hoạch kết thúc chương trình và xử lý dữ liệu đã giao.

### 18.2. Định kỳ không có nghĩa cấp service account toàn quyền

Một worker chỉ cần đọc **view hoàn thành khóa dành cho tenant A** không nên dùng credential có quyền `SELECT *` mọi bảng của toàn hệ thống. Quyền nên giới hạn theo nhiệm vụ, tenant, action và môi trường; có thể dùng JIT hoặc cơ chế tương đương khi thích hợp.

### 18.3. Trước từng lần chạy

Một **run gate** nên trả lời:

1. Program đang active, chưa hết hạn, không bị đình chỉ?
2. Version policy và data contract còn đúng?
3. Recipient hiện tại đúng danh sách?
4. Mục đích, vai trò, nghĩa vụ và phạm vi còn phù hợp?
5. Quyền/lựa chọn đang có hiệu lực đã được xét?
6. Tenant, course, người học thuộc đúng phạm vi?
7. Thay đổi schema có bị chặn khi chưa review?
8. Có sự cố chưa giải quyết buộc dừng?
9. Mục đích đã kết thúc, hợp đồng bị chấm dứt hoặc nguồn bị hạn chế?
10. Kênh và cơ chế bảo mật hoạt động phù hợp?

### 18.4. Sau từng lần chạy

- So sánh row count, schema và phân bố dữ liệu với kỳ vọng.
- Ghi trạng thái thành công, thất bại hoặc một phần.
- Xử lý việc retry, idempotency và xác nhận nhận.
- Phát hiện bản xuất ngoài scope.
- Quản lý file tạm và tác vụ dọn dữ liệu.
- Đánh giá sự cố/quyền chủ thể nếu có sai lệch.
- Cập nhật báo cáo quản trị và lịch review.

## 19. TypeScript: cổng quyết định trước khi gửi từng kỳ

Đây là pseudocode để minh họa **kiểm tra điều kiện ở runtime**. Dữ liệu trạng thái phải được lấy từ nguồn đáng tin cậy; đoạn code không tự thay việc đánh giá pháp lý.

~~~typescript
type ShareDecision =
  | { effect: "deny"; reason: string }
  | { effect: "review"; reason: string }
  | {
      effect: "allow";
      recipientId: string;
      purposeId: string;
      fields: string[];
      tenantId: string;
    };

type SharingProgram = {
  id: string;
  status: "draft" | "active" | "suspended" | "revoked";
  recipientId: string;
  purposeId: string;
  tenantId: string;
  fieldsAllowlist: string[];
  validFromMs: number;
  validUntilMs: number;
  schemaVersion: string;
};

function evaluateDelivery(input: {
  program: SharingProgram | null;
  trustedRecipientId: string;
  trustedTenantId: string;
  actualSchemaVersion: string;
  nowMs: number;
  processingConditionsMet: boolean;
  rightsRestrictionsApplied: boolean;
  unresolvedBlockingIncident: boolean;
}): ShareDecision {
  const p = input.program;
  if (p === null || p.status !== "active") {
    return { effect: "deny", reason: "program_not_active" };
  }
  if (!input.processingConditionsMet) {
    return { effect: "deny", reason: "processing_conditions_unmet" };
  }
  if (!input.rightsRestrictionsApplied) {
    return { effect: "review", reason: "subject_restrictions_not_reconciled" };
  }
  if (input.unresolvedBlockingIncident) {
    return { effect: "deny", reason: "blocking_incident" };
  }
  if (input.nowMs < p.validFromMs || input.nowMs >= p.validUntilMs) {
    return { effect: "deny", reason: "program_outside_valid_window" };
  }
  if (p.recipientId !== input.trustedRecipientId) {
    return { effect: "deny", reason: "unexpected_recipient" };
  }
  if (p.tenantId !== input.trustedTenantId) {
    return { effect: "deny", reason: "tenant_mismatch" };
  }
  if (p.schemaVersion !== input.actualSchemaVersion) {
    return { effect: "review", reason: "schema_version_drift" };
  }

  return {
    effect: "allow",
    recipientId: p.recipientId,
    purposeId: p.purposeId,
    fields: p.fieldsAllowlist,
    tenantId: p.tenantId
  };
}
~~~

### 19.1. Chưa đủ chỉ cần một quyết định allow

Hệ thống thật cần thêm:

- Policy theo **từng bản ghi** khi tập người học thay đổi.
- Giới hạn quyền cho service identity và nguồn dữ liệu.
- Kênh giao bảo mật, rate limit, số dòng và kích thước.
- Kiểm tra trước khi tạo bản xuất và trước lúc gửi.
- Thuộc tính đáng tin, không tin `tenantId` hoặc `recipientId` do client tự truyền.
- Xử lý hành động xóa/sửa/hạn chế theo đúng căn cứ và loại dữ liệu.
- Quản lý dữ liệu chụp tại mốc và race condition giữa lọc/giao.
- Audit tối thiểu, trạng thái từng đợt, retry/replay, idempotency và thông báo sự cố.

### 19.2. Quyết định quyền tại thời điểm tạo batch có thể bị cũ khi giao

Một job tạo file lúc 09:00 và gửi lúc 16:00; giữa hai mốc có thể xuất hiện quyết định mới hoặc bên nhận bị thu hồi. Tùy rủi ro, cần **kiểm tra điều kiện trước giao, TTL của artifact hoặc tạo lại bản xuất**, không mặc định snapshot cũ luôn được phép gửi.

### 19.3. Không dùng Boolean client làm căn cứ

Những biến `processingConditionsMet` và `rightsRestrictionsApplied` là **kết quả đã được tổng hợp bởi dịch vụ tin cậy** trong mô hình. Không được để frontend gửi `consent=true` hoặc `legal_approved=true` rồi hệ thống mặc nhiên tin.

## 20. Kiểm soát bảo mật khi chuyển giao

### 20.1. Kênh truyền

Cần xem lựa chọn phù hợp như TLS, kênh truyền quản trị có xác thực, SFTP được cấu hình đúng, mã hóa file khi cần, kiểm tra chứng chỉ, ký hoặc xác minh toàn vẹn và giới hạn endpoint.

**Mã hóa khi truyền giải quyết một phần an toàn thông tin**, không thay mục đích, nghĩa vụ và phạm vi dữ liệu.

### 20.2. Mã hóa và quản lý khóa

Nếu bên nhận nhận một file mã hóa, đừng gửi **mật khẩu/khóa giải mã cùng email hoặc cùng kênh không được kiểm soát** theo cách vô hiệu biện pháp. Có thể dùng secret manager hoặc cơ chế giao khóa riêng tương xứng.

### 20.3. Quyền truy cập và hạn tải

Link tải xuống nên có xác thực, scope đúng bên nhận, thời hạn phù hợp và khả năng thu hồi khi có thể. Không coi **URL dài/khó đoán** là biện pháp phân quyền hoàn chỉnh.

### 20.4. API pull

Nếu bên nhận chủ động gọi API, cần:

- Credential riêng cho từng recipient/tenant.
- Chỉ scope dữ liệu đã được duyệt.
- Rate limit và action riêng cho export.
- Hạn token, rotation và offboarding.
- Ghi nhận số request, phạm vi và mục đích.
- Chặn endpoint khi hợp đồng/chương trình hết hiệu lực.
- Kiểm tra BOLA/IDOR và truy cập chéo tenant.

### 20.5. Nguy cơ lộ qua log

Proxy, APM, tracing hoặc lỗi gửi có thể ghi cả URL, body, header và token. Cần dùng **log allowlist, mask secret, hạn lưu và kiểm tra dataflow**, không sao chép toàn bộ payload vào ticket điều tra.

### 20.6. Human error

Người vận hành có thể chọn nhầm địa chỉ email, nhầm folder hoặc kéo tệp vào kênh chat chung. Ngoài kỹ thuật, cần **màn hình xác nhận bên nhận, kiểm tra quyền, hạn chế thao tác hàng loạt và hướng dẫn xử lý sai**.

## 21. Chia sẻ nội bộ giữa các nhóm và pháp nhân

### 21.1. Nội bộ không tự đồng nghĩa cùng mục đích

Đội hỗ trợ sử dụng dữ liệu để giải quyết ticket; marketing muốn dùng cùng dữ liệu để tạo danh sách quảng cáo; HR muốn đánh giá năng suất. Tất cả có thể ở cùng tổ chức nhưng **các mục đích và điều kiện khác nhau**.

Cần thiết kế quyền theo purpose và context, không chỉ mở shared folder cho mọi phòng ban.

### 21.2. Data warehouse dùng chung

Kho phân tích có thể chứa dữ liệu từ nhiều nguồn. Cần phân tách **data product, tenant, role, field, mục đích và điều kiện dùng tiếp**, đặc biệt khi truy vấn có thể nối các nguồn thành hồ sơ cá nhân mới.

### 21.3. Chia sẻ giữa công ty trong tập đoàn

Không nên coi việc chuyển giữa nhiều pháp nhân là “bộ phận cùng công ty” nếu thực tế khác. Phải xác định vai trò, mục đích, nghĩa vụ chia sẻ/chuyển và các bên nhận theo luật áp dụng.

### 21.4. Báo cáo người lao động

Dữ liệu học tập đưa cho quản lý có thể ảnh hưởng đến quan hệ lao động. Nên xem **sự cần thiết, độ hạt, thông báo, bối cảnh bất cân xứng quyền lực, các quyền và nguy cơ sử dụng làm quyết định ngoài mục đích**. Một dashboard tổng hợp có thể phù hợp hơn bản ghi chi tiết khi đủ nhu cầu.

## 22. Thực hiện quyền chủ thể khi dữ liệu đã chia sẻ

### 22.1. Quyền không kết thúc ở ranh giới hệ thống gửi

Nếu cá nhân yêu cầu truy cập, sửa, xóa hoặc phản đối theo điều kiện áp dụng, tổ chức cần xác định **nguồn và bên nhận liên quan**, vai trò, trách nhiệm phối hợp và ngoại lệ có thể có. Việc đã giao một bản snapshot **không tự loại bỏ trách nhiệm cần xem xét quyền ở các bên**.

### 22.2. Quy trình phối hợp

1. Nhận yêu cầu và xác minh tương xứng.
2. Xác định quyền, điều kiện, ngoại lệ và phạm vi theo luật áp dụng.
3. Tìm những sharing program, delivery và bên nhận liên quan.
4. Quyết định hành động: sửa, xóa, hạn chế, ngừng một mục đích hoặc phản hồi phù hợp.
5. Gửi chỉ dẫn/thông báo liên quan theo vai trò, hợp đồng và nghĩa vụ.
6. Theo dõi việc thực thi ở nguồn, bên nhận, bản sao và luồng định kỳ.
7. Kiểm chứng kết quả trong phạm vi thích hợp, ghi hạn và phản hồi đúng thực tế.

Không tự suy rằng mọi bên nhận phải xử lý một yêu cầu theo cùng cách; nghĩa vụ có thể khác theo **vai trò, mục đích và luật**.

### 22.3. Rút lại sự đồng ý khi xử lý dựa trên consent

Nếu một hoạt động chia sẻ thực sự dựa trên sự đồng ý, cần xử lý việc rút lại theo điều kiện và phạm vi áp dụng. Không dùng một cờ `consent=false` toàn tài khoản để tự dừng mọi mục đích khác có căn cứ phù hợp; cũng không để **pipeline tiếp tục gửi cho mục đích đã bị rút** nếu điều kiện không còn.

### 22.4. Yêu cầu xóa đối với bản đã gửi

Một email “vui lòng xóa dữ liệu” không chứng minh bên nhận đã xử lý. Cần xác định **xóa dữ liệu nào, nguồn/bản sao nào, trường hợp giữ hợp lệ, kết quả xác minh và thời gian xử lý**.

### 22.5. Chia sẻ một lần vẫn có “đời sau”

Một snapshot đã nhập vào HR có thể không thể thu hồi đơn giản bằng việc xóa file ở bên gửi. Quy trình phải xem **khả năng cập nhật/correct/delete trong các hệ thống downstream**; nếu có ngoại lệ, phải giải thích và ghi nhận đúng.

## 23. Data correction, versioning và dữ liệu suy luận

### 23.1. Dữ liệu nguồn thay đổi sau khi giao

Một kết quả học có thể bị sửa vì sai điểm. Nếu một bản giao tháng trước đã đến bên nhận, cần có cơ chế xác định **bên nhận nào đang giữ giá trị cũ**, và nghĩa vụ/phương án sửa đúng theo quan hệ.

### 23.2. Full snapshot vs delta corrections

- **Full snapshot:** có thể mang trạng thái cập nhật, nhưng nếu bên nhận không xóa các dòng không còn trong snapshot, bản cũ có thể tồn.
- **Delta:** có thể gửi sự kiện sửa/xóa nhưng dễ mất event, sai thứ tự hoặc retry trùng.
- **Reconciliation:** đối chiếu có kiểm soát giúp phát hiện lệch, nhưng không nên tạo full dump thừa chỉ để “đối soát”.

### 23.3. Dữ liệu suy luận

Bên nhận có thể tạo `engagement_score`, nhóm nguy cơ hoặc hồ sơ suy luận từ dữ liệu được chia sẻ. Cần xem liệu đó có **mục đích hoặc loại xử lý mới**, ai được quyền dùng, điều kiện pháp lý và các quyền/retention liên quan. Không coi dữ liệu suy luận “do bên nhận tự sinh” nên hoàn toàn ngoài phạm vi đánh giá.

### 23.4. Không dùng sai lệch để mở rộng chia sẻ

Nếu bên nhận báo thiếu trường, không tự thêm `assessment_answer`, `phone` hoặc `device_id` vào batch kế tiếp. Phải quay lại **nhu cầu, minimization, căn cứ, thỏa thuận và data contract**.

## 24. Retention và chấm dứt chia sẻ

### 24.1. Các vòng đời phải tách biệt

| Bản thể dữ liệu | Cần xác định điều gì? |
| --- | --- |
| Bản gốc ở bên gửi | Mục đích nào còn, thời hạn/tiêu chí và quyền liên quan. |
| Bản tạm khi export | Nơi lưu, ai truy cập, thời hạn và cách xóa. |
| Bản giao qua kênh | Link, object, message, queue và log chứa dữ liệu. |
| Bản nhập ở bên nhận | Mục đích, quyền truy cập, lưu giữ, xóa và dùng tiếp. |
| Bản trong backup | Chính sách lưu/khôi phục và hạn chế tái sử dụng. |
| Dữ liệu dẫn xuất | Báo cáo, embedding, nhãn suy luận, bản xuất thứ cấp. |
| Bằng chứng chia sẻ | Manifest, quyết định, log; mục đích và hạn riêng. |

**Không dùng một giá trị TTL của file xuất để tuyên bố mọi hệ thống đã xóa dữ liệu.**

### 24.2. Khi chương trình kết thúc

- Đánh dấu program bị đình chỉ/thu hồi hoặc kết thúc theo quyết định.
- Dừng scheduler, webhook, token và đường API pull.
- Hủy hoặc đánh giá các job đang chờ, retry và dead-letter.
- Ngăn event replay gửi dữ liệu mới sau khi điều kiện hết.
- Xử lý file tạm, bản sao và quyền truy cập.
- Thực hiện điều kiện với bên nhận về xóa/trả/giữ hạn chế khi áp dụng.
- Kiểm chứng các bước và ghi phần còn tồn có owner.
- Bảo toàn bằng chứng tối thiểu cần thiết, không giữ nội dung gốc vô hạn.

### 24.3. Legal hold hoặc nghĩa vụ giữ riêng

Một phần dữ liệu có thể phải giữ cho mục đích nhất định. Phải xác định **phạm vi, căn cứ, quyền truy cập, kỳ rà soát và điều kiện kết thúc**. Giữ cho chứng cứ **không tự cho phép tiếp tục gửi định kỳ hoặc dùng cho marketing/AI**.

### 24.4. Không hứa “thu hồi tuyệt đối”

Dữ liệu đã được tải xuống hoặc xử lý bởi bên nhận có thể không thể bị xóa về mặt vật lý ngay tức khắc. Cần phân biệt **khả năng kỹ thuật, nghĩa vụ pháp lý và bằng chứng đã thực hiện**, tránh hứa chắc khi chưa thể kiểm chứng.

## 25. Theo dõi trạng thái một chương trình chia sẻ

### 25.1. State machine tham khảo

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Review
    Review --> Rejected: Khong du dieu kien
    Review --> ApprovedInactive: Da duyet scope
    ApprovedInactive --> Active: Control verified
    Active --> Suspended: Scope drift / incident / legal review
    Suspended --> Review: Danh gia lai
    Active --> Terminating: Contract ends / purpose ends
    Suspended --> Terminating: Thu hoi
    Terminating --> ClosureReview: Stop jobs and manage copies
    ClosureReview --> Closed: Verified
    Closed --> [*]
~~~

Trạng thái của **chương trình** không đồng nhất với trạng thái của **từng đợt giao**. Một program `active` có thể có một delivery `failed`, `delivered`, `duplicate_detected` hoặc `quarantined` cần xử lý.

### 25.2. Trạng thái của một delivery

| Trạng thái | Ý nghĩa |
| --- | --- |
| `planned` | Có lịch nhưng chưa đánh giá run gate. |
| `validated` | Scope, dữ liệu, recipient và điều kiện đã được kiểm tra. |
| `preparing` | Đang tạo payload trong phạm vi cho phép. |
| `ready_for_delivery` | Artifact đã hoàn tất và chờ kiểm tra/giao. |
| `sending` | Đang chuyển qua kênh được duyệt. |
| `delivered_unconfirmed` | Kênh báo đã gửi nhưng chưa chắc bên nhận xử lý. |
| `acknowledged` | Bên nhận xác nhận theo hợp đồng/giao thức. |
| `failed` | Lỗi cần quyết định retry hoặc khắc phục. |
| `quarantined` | Dữ liệu hoặc điều kiện có sai lệch, không được gửi. |
| `closed` | Kết quả, bằng chứng và bản tạm đã được xử lý theo quy tắc. |

### 25.3. Không sửa lịch sử bằng cách ghi đè trạng thái cuối

Cần giữ một **sự kiện kiểm toán tối thiểu** cho chuyển trạng thái, lý do, người thực hiện và phiên bản policy. Không sửa ngược “đã gửi nhầm” thành “chưa từng gửi” để báo cáo đẹp hơn.

## 26. Tình huống xuyên suốt: báo cáo đào tạo cho doanh nghiệp

### 26.1. Bối cảnh

Một doanh nghiệp thuê nền tảng học tập cho chương trình đào tạo bảo mật. Nền tảng có dữ liệu tên, email, mã nhân viên, tiến độ, kết quả bài kiểm tra, log xem video và file bài tập.

Các bên đề xuất:

- **Yêu cầu A:** một bản xác nhận đã hoàn thành khóa cho nhóm học viên được chỉ định.
- **Yêu cầu B:** báo cáo hằng tháng về tỷ lệ hoàn thành chương trình.
- **Yêu cầu C:** đồng bộ thời gian xem video và điểm bài tập theo giờ vào HR.
- **Yêu cầu D:** nhà cung cấp AI bên ngoài nhận dữ liệu theo chu kỳ để dự đoán “nhân viên có nguy cơ yếu kém”.

Bốn yêu cầu cần được đánh giá **tách mục đích và tác động**, không gộp thành “chia sẻ dữ liệu đào tạo”.

### 26.2. Yêu cầu A — Một lần

Bên nhận chỉ cần đối chiếu **ai đã hoàn thành đợt đào tạo cụ thể**. Nhóm sản phẩm cân nhắc chỉ xuất mã nhân viên/mã chương trình, trạng thái và ngày xác nhận, nếu những trường đó cần và có điều kiện phù hợp.

Cần ghi recipient, scope, snapshot, người duyệt, kênh giao, số dòng, thời hạn và cơ chế xử lý dữ liệu lỗi. Không thêm file bài tập vì “biết đâu đối tác muốn kiểm tra”.

### 26.3. Yêu cầu B — Định kỳ

Doanh nghiệp muốn số liệu tổng hợp theo tháng để cải thiện kế hoạch đào tạo. Nhóm xem:

- Có thể chỉ gửi số lượng hoàn thành/tổng số người trong nhóm?
- Nhóm nhỏ có dễ nhận diện lại cá nhân không?
- Cần dữ liệu tháng hiện tại hay toàn lịch sử?
- Lịch và dữ liệu có phù hợp hợp đồng/mục đích không?
- Ai sẽ nhận, có thể chuyển tiếp cho HR hay quản lý trực tiếp không?
- Chương trình ngừng khi nào? Quyền/lựa chọn nào liên quan?
- Cần review lại khi thêm loại khóa học, tenant hoặc nguồn dữ liệu không?

Nếu được phê duyệt, scheduler chạy theo policy, có run gate mỗi kỳ và phát hiện schema drift.

### 26.4. Yêu cầu C — Đồng bộ theo giờ vào HR

Đây có thể là cách dùng **chi tiết hơn và có tác động lớn hơn** so với báo cáo tổng hợp. Cần đánh giá mục đích, căn cứ, sự cần thiết, quyền, độ chính xác, nguy cơ giám sát lao động, khả năng dùng cho quyết định nhân sự và dữ liệu nguồn.

Không suy rằng **được gửi báo cáo hoàn thành** đồng nghĩa **được đồng bộ từng hành vi xem video**. Có thể phải từ chối hoặc thay bằng một báo cáo ít chi tiết hơn.

### 26.5. Yêu cầu D — Đưa dữ liệu sang AI

Cần xem dữ liệu đầu vào, nhà cung cấp/bên phụ, huấn luyện và dùng tiếp, nơi xử lý, dữ liệu suy luận, chất lượng dự đoán, hệ quả tới nhân viên, cơ chế giải thích/quyền và nhu cầu đánh giá tác động.

**Không bật chỉ vì dữ liệu đã có ở nền tảng.** Cân nhắc dùng dữ liệu tổng hợp hoặc không triển khai nếu mục tiêu không đủ cơ sở/không thể kiểm soát tác động.

### 26.6. Bảng quyết định minh họa

| Yêu cầu | Phạm vi đánh giá | Quyết định học tập minh họa |
| --- | --- | --- |
| A — Một lần xác nhận hoàn thành | Mục đích, trường tối thiểu, bên nhận và một snapshot. | Chỉ xem xét giao khi đủ điều kiện, phê duyệt đúng tập người học. |
| B — Báo cáo nhóm hằng tháng | Một chương trình định kỳ; kiểm tra nhóm nhỏ, scope và từng kỳ. | Ưu tiên số liệu tổng hợp với run gate, lịch review, hạn kết thúc. |
| C — Hành vi chi tiết theo giờ cho HR | Mục đích khác, dữ liệu chi tiết, nguy cơ giám sát/đánh giá. | Chưa mở sync; đánh giá chuyên sâu và phương án giảm dữ liệu. |
| D — AI dự đoán nhân viên | Bên nhận mới, dữ liệu dẫn xuất, tác động và quyền. | Chưa gửi dữ liệu thật cho đến khi đủ cơ sở, điều kiện, kiểm soát. |

Đây chỉ là **quyết định giả định để học**, không phải ý kiến pháp lý về chương trình thực tế.

### 26.7. Ba tháng sau: người học rời doanh nghiệp

Lịch B vẫn chạy. Nếu job lọc từ danh sách đã duyệt từ ba tháng trước, người đã rời chương trình vẫn có thể được đưa vào batch mới.

**Điểm kiểm soát:** kiểm tra tư cách người học/tenant, điều kiện và retention hiện hành cho từng kỳ; không coi membership cũ là quyền vĩnh viễn.

### 26.8. Vendor thay endpoint và mục đích

Nhà cung cấp chuyển dữ liệu từ endpoint doanh nghiệp tới một dịch vụ cloud mới và muốn dùng bản sao để xây sản phẩm riêng. Đây là **thay đổi cần đánh giá lại**, không được chỉ đổi URL cấu hình.

### 26.9. Kỳ xuất bị lỗi và gửi lặp

Kênh báo timeout, nhưng bên nhận đã nhận file. Worker retry và gửi hai lần. Cần idempotency/delivery ID, nhận diện bản giao, cơ chế bên nhận xác nhận và tránh tạo thêm bản sao hoặc ghi đè sai dữ liệu.

### 26.10. Chương trình kết thúc

Khi chương trình đào tạo không còn hoạt động, tổ chức phải **dừng job, khóa pull API, thu hồi credential, xem quyền và chính sách xử lý bản sao ở hai bên**. Lời xác nhận “đã tắt scheduler” không đủ nếu token còn dùng được hoặc queue vẫn còn tác vụ chờ.

## 27. Phân chia trách nhiệm và RACI

RACI mô tả ai làm, ai chịu trách nhiệm đầu ra theo phân cấp, ai cần tham vấn và ai được thông tin. Đây là **mô hình nội bộ minh họa**, không tự định nghĩa trách nhiệm pháp lý của các pháp nhân.

| Hoạt động | Product/Business | Data/Engineering | Privacy/Legal | Security/Vendor mgmt | Compliance/QA |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích và đầu ra cần thiết | **A/R** | C | C | I | I |
| Lập data map và lọc trường | C | **A/R** | C | C | C |
| Đánh giá căn cứ, vai trò, nghĩa vụ | C | C | **A/R** chuyên môn | C | I |
| Đánh giá và quản lý bên nhận | A về nhu cầu | C | C | **R** trong phạm vi | C |
| Xây data contract/export/API | C | **A/R** | C | C | C |
| Quyết định phê duyệt scope | **A** theo phân cấp | C | C | C | R ghi hồ sơ |
| Bật scheduler sau đủ điều kiện | C | **A/R** | I | C | C |
| Run gate từng kỳ, kiểm tra payload | I | **R** | C khi có thay đổi | C | **A** điều phối kiểm chứng theo mô hình |
| Nhận diện quyền/sửa/xóa liên quan | C | R kỹ thuật | **R** xác định điều kiện | C phối hợp bên nhận | **A** theo dõi quy trình |
| Sự cố giao nhầm/ngoài phạm vi | **A** điều phối hoặc incident owner | R khắc phục | C nghĩa vụ | R containment | R bằng chứng/CAPA |
| Chấm dứt chia sẻ và xử lý bản sao | **A** với chương trình | R hệ thống | C | R phối hợp bên nhận | R xác minh |

Tổ chức phải chỉ rõ **người có thẩm quyền quyết định**, đặc biệt khi có DPO với nhiệm vụ/độc lập theo luật áp dụng. Người quản lý vendor hoặc người viết API không tự quyết rằng mọi điều kiện pháp lý đã hoàn tất.

## 28. Chỉ số quản trị và cảnh báo

| Chỉ số | Phát hiện điều gì? | Giới hạn khi diễn giải |
| --- | --- | --- |
| Số chương trình chia sẻ chưa có owner/purpose. | Luồng dữ liệu chưa được quản trị. | Có hồ sơ chưa chứng minh luồng thực tế đúng. |
| Số recipient active ngoài hợp đồng/thời hạn. | Quyền tiếp tục sau khi điều kiện kết thúc. | Cần kiểm tra token và request thật. |
| Số batch có schema drift. | Thêm trường hoặc thay nghĩa dữ liệu. | Drift có thể lành tính nhưng vẫn cần review. |
| Tỷ lệ lần giao qua run gate được kiểm chứng. | Điểm chặn còn thiếu. | Run gate phải dùng nguồn đúng/đủ mới. |
| Số record hoặc field ngoài allowlist trong test. | Nguy cơ tiết lộ thừa dữ liệu. | Test cần sát nhiều đường xuất thực tế. |
| Số export một lần lặp lại theo cùng mục đích. | Chia sẻ thực tế trở thành định kỳ. | Một số lần sửa lỗi hợp lệ, cần xem bối cảnh. |
| Số chương trình quá hạn review. | Điều kiện đã cũ. | Không tự suy tất cả đã vi phạm luật. |
| Số sự cố gửi nhầm bên nhận/tenant. | Lỗi kiểm tra đích và phạm vi. | Ngay một sự cố có thể nghiêm trọng. |
| Số bản giao trùng/lỗi retry. | Idempotency và vận hành chưa hiệu quả. | Không phải mọi trùng lặp gây cùng tác động. |
| Số yêu cầu quyền chưa phối hợp được bên nhận. | Khoảng trống downstream. | Cần xác định nghĩa vụ thực tế từng bên. |
| Số job chạy sau khi chương trình bị thu hồi. | Revocation không có hiệu lực thực tế. | Phải xem queue, token, worker và lịch. |
| Số bản sao không có hạn xử lý/owner. | Nguy cơ lưu giữ vô hạn. | Cần phân biệt chứng cứ giữ hợp lệ. |
| Số sự kiện thay vendor/AI chưa review. | Luồng mới ngoài scope đã duyệt. | Nên đối chiếu config/network thực tế. |

**Không tối ưu theo số lượng batch thành công** để bỏ qua kiểm tra quyền. Một pipeline chậm hoặc dừng đúng lúc khi điều kiện chưa rõ có thể tốt hơn việc gửi nhanh dữ liệu sai phạm vi.

## 29. Bộ kiểm thử cho chia sẻ một lần và định kỳ

### 29.1. Trước khi giao một lần

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Request thiếu mục đích/bên nhận. | Không giao; yêu cầu bổ sung. |
| Người đề nghị không có quyền xuất. | Từ chối đúng phạm vi. |
| Recipient ID sai hoặc chưa duyệt. | Không gửi sang bên nhận khác. |
| File có trường ngoài allowlist. | Chặn/quarantine, không giao. |
| Snapshot chứa người tenant khác. | Chặn, phát hiện lỗi lọc dòng. |
| Có file bài tập nhạy cảm ngoài mục đích. | Không đưa vào payload. |
| Link tải công khai hoặc quá lâu. | Không phát hành theo cấu hình không đáp ứng kiểm soát. |
| Manifest và payload không khớp. | Chặn giao và mở kiểm tra. |
| Tệp được gửi nhầm địa chỉ. | Kích hoạt quy trình ngăn lan truyền/sự cố phù hợp. |
| Người dùng đã có quyết định hạn chế xử lý có liên quan. | Đánh giá và áp dụng đúng điều kiện trước giao. |

### 29.2. Mỗi kỳ chia sẻ định kỳ

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Program đã hết hạn. | Không tạo/gửi bản xuất mới. |
| Contract hoặc quyền recipient chấm dứt. | API/scheduler từ chối. |
| Thêm cột `health_note` vào schema nguồn. | Field không tự xuất, kích hoạt review. |
| Người học chuyển tenant. | Batch chỉ chứa đúng scope hiện hành. |
| Bên nhận đổi endpoint. | Không tự gửi đến đích chưa được đánh giá. |
| Trạng thái quyền/lựa chọn cho mục đích thay đổi. | Reconcile và chỉ xử lý trong điều kiện còn hiệu lực. |
| Có event cập nhật điểm sau kỳ trước. | Correction được xử lý đúng trong phạm vi. |
| Job chạy trễ qua mốc hết quyền. | Run gate kiểm tra trạng thái hiện tại. |
| Retry sau khi bên nhận đã xử lý. | Idempotency tránh xử lý/gửi trùng không cần. |
| Replay event cũ sau khi dừng chương trình. | Không tái khởi động chia sẻ trái trạng thái. |
| Tập dữ liệu nhóm quá nhỏ. | Kiểm tra nguy cơ tái nhận diện theo policy. |
| Data export bị tạo nhưng chưa gửi. | Artifact tạm có quyền/hạn và cơ chế cleanup. |
| Job bị lỗi giữa đường. | Ghi trạng thái một phần, đối soát trước retry. |
| Vendor dùng dữ liệu cho mục đích mới. | Dừng/chuyển đánh giá theo nghĩa vụ và scope. |
| Restore hệ thống từ backup cũ. | Trạng thái chương trình đã thu hồi vẫn được áp dụng. |
| Data flow thêm công cụ AI. | Review trước gửi dữ liệu thật. |

### 29.3. Kiểm thử đường dữ liệu thực, không chỉ trạng thái ticket

Một scheduler có trạng thái `disabled` nhưng API pull vẫn còn mở; một job có kết quả `failed` nhưng file đã tới bên nhận; một batch được gắn `deidentified` nhưng còn mã nối dễ nhận diện. Cần kiểm thử **kênh thực tế, payload, bản sao, quyền và quy trình downstream**.

## 30. Lỗi thường gặp và cách khắc phục

| Ngộ nhận | Vấn đề | Cách tiếp cận phù hợp |
| --- | --- | --- |
| “Đã chia sẻ một lần thì bên nhận có quyền dùng mãi.” | Bỏ qua mục đích, retention và quyền. | Ghi điều kiện dùng tiếp và vòng đời. |
| “Phê duyệt một kỳ đủ cho mọi kỳ về sau.” | Dữ liệu, quyền và bên nhận có thể đổi. | Program approval + runtime gate và review. |
| “Chạy thủ công mỗi tháng là one-off.” | Che thực tế xử lý lặp lại. | Đánh giá theo bản chất/tần suất chương trình. |
| “Cùng trường dữ liệu nên cùng mục đích.” | Mục đích HR, marketing, học tập khác nhau. | Purpose-specific analysis. |
| “Có DPA nghĩa là payload nào cũng được.” | Hợp đồng không thay minimization/kiểm thử. | Ràng data contract và kiểm tra thực tế. |
| “Mã hóa TLS là đủ.” | Không giải quyết căn cứ, quyền, bên nhận. | Kết hợp legal/privacy/technical controls. |
| “Không có tên thì không phải dữ liệu cá nhân.” | Có thể liên kết từ mã và dữ liệu nhóm nhỏ. | Đánh giá tái nhận diện theo ngữ cảnh. |
| “Full snapshot an toàn hơn delta.” | Tăng bản sao, quá nhiều dữ liệu. | Chọn hình thức theo nhu cầu và kiểm soát. |
| “Delta tự xử lý xóa và sửa.” | Có thể thiếu event, sai thứ tự. | Tombstone/correction/reconciliation. |
| “Recipient ACK là đã xóa file tạm.” | Xác nhận nhận khác xử lý bản sao. | Disposal và evidence riêng. |
| “Tắt scheduler là dừng chia sẻ.” | Token/API pull/queue có thể còn. | Kill switch toàn kênh và kiểm chứng. |
| “Link hết hạn là file đã được thu hồi.” | Bên nhận có thể đã tải về. | Quản trị bản sao sau giao. |
| “Marketing là mục đích phụ không cần review.” | Không tự có căn cứ và quyền. | Đánh giá riêng theo hoạt động. |
| “Đã nhận dữ liệu thì AI muốn làm gì cũng được.” | Dùng tiếp/model training có thể là mục đích khác. | Rà vendor, mục đích, hợp đồng và rủi ro. |
| “Rút consent thì xóa mọi tài khoản.” | Gộp các mục đích và căn cứ khác nhau. | Xử lý theo phạm vi quyết định cụ thể. |
| “Một event đã gửi lúc hợp lệ thì retry mãi được.” | Điều kiện có thể hết và bản sao tăng. | Retry giới hạn và recheck khi cần. |
| “Không cần sửa dữ liệu cũ đã giao.” | Bên nhận có thể giữ dữ liệu sai. | Xem correction/DSAR/contract và thực thi phù hợp. |
| “Dữ liệu nội bộ tập đoàn không cần quản trị.” | Pháp nhân/mục đích/bên nhận có thể khác. | Xác định vai trò và nghĩa vụ thực tế. |

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao chia sẻ một lần và định kỳ cần cách quản trị khác nhau?

**Gợi ý:** Chia sẻ định kỳ lặp lại khi dữ liệu, quyền, bên nhận và điều kiện có thể thay đổi; cần kiểm tra mỗi kỳ và quản trị vòng đời.

**Câu 2.** Một lần xuất CSV đã được duyệt có tự cho phép đồng bộ API liên tục cùng trường dữ liệu không?

**Gợi ý:** Không. Tần suất, bên nhận, hậu quả tích lũy và scope có thể khác; cần đánh giá chương trình mới.

**Câu 3.** Nhà cung cấp có hợp đồng rồi, có thể thêm mọi trường vào payload không?

**Gợi ý:** Không. Phải gắn mục đích, dữ liệu cần thiết, data contract và điều kiện pháp lý/hợp đồng.

**Câu 4.** Vì sao kết quả tổng hợp nhóm hai người vẫn có thể là dữ liệu cá nhân?

**Gợi ý:** Bên nhận có thể suy ra người cụ thể từ nguồn thông tin khác; cần đánh giá nguy cơ liên kết lại.

**Câu 5.** Trong một job định kỳ, kiểm tra quyền lúc bật scheduler có đủ không?

**Gợi ý:** Không. Quyền và mục đích có thể đổi giữa các kỳ, cần runtime gate và giám sát.

**Câu 6.** Một người học rời doanh nghiệp nhưng vẫn trong danh sách xuất cũ. Có thể tiếp tục gửi dữ liệu không?

**Gợi ý:** Phải kiểm tra tư cách/chương trình, mục đích, quyền và retention hiện tại; không dùng membership cũ như quyền vĩnh viễn.

**Câu 7.** Một sự kiện bị retry sau khi mục đích chia sẻ đã bị chấm dứt. Cần kiểm tra gì?

**Gợi ý:** Hiệu lực program, điều kiện hiện hành, idempotency và điều kiện xử lý của thao tác retry.

**Câu 8.** Vì sao checksum trong manifest không chứng minh hoạt động phù hợp privacy?

**Gợi ý:** Checksum không xác định mục đích hợp lệ, bên nhận đúng hoặc trường dữ liệu tối thiểu.

**Câu 9.** Tắt scheduler có đồng nghĩa bản sao bên nhận đã bị xóa không?

**Gợi ý:** Không. Phải xem API pull, queue, tệp, bản nhập và nghĩa vụ/phương án xử lý bản sao.

**Câu 10.** Một bên nhận muốn dùng dữ liệu học tập để xếp hạng nhân viên. Cần xem lại những gì?

**Gợi ý:** Mục đích mới, căn cứ, cần thiết, thông báo, quyền, độ chính xác, tác động tới người lao động và bên nhận.

**Câu 11.** Chia sẻ dữ liệu sang một công ty con có tự miễn mọi kiểm tra không?

**Gợi ý:** Không. Phải xác định vai trò pháp nhân, mục đích, luật/hợp đồng và điều kiện thực tế.

**Câu 12.** Tại sao một webhook hoàn thành khóa cần dữ liệu ít hơn toàn bộ hồ sơ người học?

**Gợi ý:** Consumer thường chỉ cần định danh theo phạm vi và trạng thái sự kiện; gửi thừa tăng bản sao và mục đích không cần.

**Câu 13.** Dữ liệu đã được sửa trong nguồn nhưng bên nhận còn bản cũ. Đâu là trách nhiệm cần xem?

**Gợi ý:** Cơ chế correction/reconciliation và nghĩa vụ phối hợp theo vai trò, hợp đồng, quyền của chủ thể.

**Câu 14.** Nếu muốn đo hiệu quả đào tạo, vì sao có thể nên gửi báo cáo tổng hợp thay vì từng lần xem video?

**Gợi ý:** Có thể đạt mục tiêu với ít thông tin hơn, giảm nguy cơ giám sát cá nhân và dùng sai mục đích.

**Câu 15.** Một delivery `acknowledged` có chứng minh dữ liệu đã được xóa khi hết hạn không?

**Gợi ý:** Không. ACK là nhận/giao, khác kết thúc vòng đời và bằng chứng disposal.

**Câu 16.** Khi nào cần dừng chương trình chia sẻ trước ngày hết hạn dự kiến?

**Gợi ý:** Khi mục đích/hợp đồng/điều kiện không còn, schema hoặc bên nhận thay ngoài scope, có sự cố/kiểm soát lỗi hoặc rủi ro chưa giải quyết.

**Câu 17.** Vì sao không nên ghi nguyên payload cá nhân vào log lỗi giao file?

**Gợi ý:** Tạo thêm kho dữ liệu nhạy cảm với người truy cập, mục đích và thời hạn mới; nên dùng metadata tham chiếu.

**Câu 18.** Đợt giao hằng tháng đã có approval nhưng vendor thay vùng xử lý. Có cần đánh giá lại không?

**Gợi ý:** Cần xem thay đổi điều kiện pháp lý/hợp đồng, vai trò, khu vực và rủi ro trước kỳ tiếp theo trong phạm vi áp dụng.

## 32. Checklist chia sẻ một lần và chia sẻ định kỳ

### A. Xác định hoạt động

- [ ] Đã phân loại one-off, scheduled batch, event-driven, streaming hoặc quyền API tiếp diễn theo **bản chất thật**.
- [ ] Mục đích cụ thể và giá trị nghiệp vụ đã được xác định, không chỉ là “tiện tích hợp”.
- [ ] Đã xác định bên gửi, bên nhận, vai trò pháp lý, hệ thống và owner.
- [ ] Có phân tích căn cứ/điều kiện, thông báo, lựa chọn/quyền theo luật áp dụng.
- [ ] Đã xem dữ liệu trẻ em, nhân viên, dữ liệu nhạy cảm và dữ liệu người thứ ba khi liên quan.
- [ ] Đã kiểm tra khả năng dùng báo cáo tổng hợp, ít trường, ít bản ghi hoặc dữ liệu giảm nhận diện phù hợp.
- [ ] Không coi dữ liệu đã thu hợp lệ là tự được phép chia sẻ cho mọi mục đích.

### B. Bên nhận và hợp đồng

- [ ] Recipient và các bên phụ được xác định theo thực tế, không ghi “đối tác” chung chung.
- [ ] Vai trò controller/processor hoặc tương đương được phân tích theo luật áp dụng.
- [ ] Đã xem hợp đồng/thỏa thuận/chỉ dẫn, giới hạn dùng tiếp, quyền, bảo mật và retention.
- [ ] Điều kiện chuyển dữ liệu giữa khu vực pháp lý được đánh giá khi liên quan.
- [ ] Có trigger review khi vendor đổi mục đích, nơi xử lý, bên nhận hoặc điều khoản.
- [ ] Có đầu mối sự cố, yêu cầu quyền và chấm dứt dịch vụ ở hai bên.

### C. Payload và phê duyệt

- [ ] Có data contract và fields allowlist được kiểm chứng.
- [ ] Đã lọc tenant, người học, khóa, kỳ báo cáo và đối tượng liên quan.
- [ ] Không gửi dữ liệu nhạy cảm, hành vi chi tiết hoặc file gốc khi không cần.
- [ ] Export/API/webhook có hành động và permission riêng, không tự kế thừa từ quyền xem.
- [ ] Phê duyệt ghi rõ phạm vi, điều kiện, hiệu lực, bên nhận, tần suất và chủ sở hữu.
- [ ] Chia sẻ một lần có snapshot, manifest và phạm vi giao cụ thể.
- [ ] Chương trình định kỳ có hiệu lực hữu hạn, lịch review và điều kiện dừng.
- [ ] Không cho phép tự động thêm trường mới vào payload khi schema đổi.

### D. Thực thi và bảo mật

- [ ] Mỗi lần chạy định kỳ có kiểm tra program, purpose, quyền, recipient và data contract hiện hành.
- [ ] Dữ liệu được lọc trước khi rời tầng kiểm soát phù hợp.
- [ ] Kênh truyền, xác thực, quản lý khóa, token và quyền được đánh giá theo rủi ro.
- [ ] Có giới hạn truy cập/tải, row count, rate limit hoặc kiểm soát tương ứng.
- [ ] Retry, replay và job trễ không tự vượt hiệu lực chương trình.
- [ ] Event và batch có ID, idempotency, correction/ordering khi cần.
- [ ] Có thể chặn ngay luồng do sự cố, thay bên nhận hoặc hết hợp đồng.
- [ ] Log có đủ metadata đối soát nhưng không chép payload nhạy cảm thừa.
- [ ] Có kiểm tra tệp tạm, queue, cache, APM và đường xuất phụ ngoài kênh chính.

### E. Vòng đời, quyền và đánh giá lại

- [ ] Có cách tra bên nhận và đợt giao liên quan khi người có dữ liệu thực hiện quyền.
- [ ] Có cơ chế phối hợp sửa/xóa/hạn chế/ngừng mục đích khi phù hợp vai trò/nghĩa vụ.
- [ ] Không tự xóa dữ liệu của mục đích khác có căn cứ hoặc tự bỏ qua yêu cầu hợp lệ.
- [ ] Có quy tắc retention cho nguồn, bản xuất, bên nhận, backup và bằng chứng quản trị.
- [ ] Chấm dứt gồm dừng scheduler, thu hồi API/token, xử lý job còn chờ và bản sao.
- [ ] Đã xem dữ liệu suy luận hoặc AI có phát sinh từ bản chia sẻ hay không.
- [ ] Có kiểm tra quyền mới, thay đổi law/contract, bên nhận, dữ liệu hoặc mục đích.
- [ ] Khi xảy ra giao nhầm/sai phạm vi, có quy trình sự cố và khắc phục đúng nghĩa vụ.
- [ ] Dashboard theo dõi program, kỳ giao, drift, lỗi, bản sao và hạn review.
- [ ] Các trường hợp chưa rõ được dừng hoặc chuyển đánh giá, không mặc định “approved”.

Checklist là công cụ quản trị và kiểm thử, **không tự chứng minh mọi lần chia sẻ đáp ứng đầy đủ nghĩa vụ pháp lý hoặc không còn rủi ro quyền riêng tư**.

## 33. Kết luận

**Chia sẻ một lần** cần kiểm soát chính xác bản dữ liệu, mục đích, bên nhận và lần giao cụ thể; nhưng trách nhiệm với bản sao và dữ liệu đã chuyển không tự chấm dứt khi tệp được gửi. **Chia sẻ định kỳ** đòi thêm một lớp quản trị: chương trình có phạm vi và hạn, điều kiện kiểm tra tại từng đợt, cơ chế xử lý thay đổi, retry, quyền, bên nhận và việc chấm dứt luồng.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, mọi hình thức chia sẻ phải đặt **quyền riêng tư và tác động tới con người** vào thiết kế: giảm dữ liệu, giới hạn mục đích, xác định căn cứ và minh bạch, kiểm soát người nhận, bảo vệ kênh, thực hiện quyền, quản lý lưu giữ/xóa và đánh giá rủi ro trước cũng như trong vận hành.

**Trước khi xuất một file hoặc bật lịch đồng bộ, hãy hỏi: “Bên nhận thật sự cần dữ liệu nào cho mục đích gì, những điều kiện nào phải còn đúng ở từng lần giao, và ai có thể chứng minh dữ liệu đã được chuyển, sử dụng, sửa, dừng hoặc xóa đúng phạm vi?”**
