# Dùng dữ liệu thật trong môi trường kiểm thử

> **Chương:** Sử dụng dữ liệu nội bộ  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Nhận diện rủi ro khi đưa dữ liệu cá nhân của người dùng, khách hàng, nhân viên hoặc đối tác từ môi trường vận hành thật (production) vào môi trường phát triển, kiểm thử, staging, demo hay công cụ thử nghiệm; lựa chọn dữ liệu tổng hợp/giả lập, dữ liệu đã được ẩn danh thực chất hoặc phương án ít xâm lấn hơn; chỉ cân nhắc ngoại lệ dùng dữ liệu thật khi có nhu cầu chứng minh được, điều kiện xử lý phù hợp, kiểm soát và phê duyệt trước, cùng kế hoạch xóa và bằng chứng hậu kiểm.

Một đội phát triển cần tái hiện lỗi hiển thị hóa đơn. Kỹ sư xuất một bản sao toàn bộ cơ sở dữ liệu production, đưa vào staging để “có dữ liệu giống thật”, sau đó chia link môi trường cho nhóm QA và nhà thầu. Staging dùng chung tài khoản quản trị, ghi log mọi request, kết nối đến dịch vụ email thật và không có chính sách xóa dữ liệu sau kiểm thử. Lỗi hiển thị được sửa trong một ngày, nhưng bản sao chứa địa chỉ, số điện thoại, lịch sử giao dịch và ghi chú hỗ trợ vẫn tồn tại nhiều tháng.

Ở góc nhìn kỹ thuật, kiểm thử đã thành công. Ở góc nhìn quyền riêng tư, tổ chức vừa tạo thêm **một nơi lưu dữ liệu cá nhân**, **một nhóm người có thể truy cập**, **những luồng chia sẻ mới** và **một vòng đời dữ liệu không rõ khi nào kết thúc**. Không có kẻ tấn công nào là điều kiện bắt buộc để phát sinh rủi ro: chính quy trình dùng dữ liệu thật cho kiểm thử đã làm tăng mức tiếp xúc của cá nhân.

Vì vậy, câu hỏi đúng không chỉ là “Dữ liệu production có giúp tái hiện lỗi nhanh hơn không?”, mà là:

> **“Kiểm thử này có thể đạt mục tiêu bằng dữ liệu không phải dữ liệu cá nhân thật hay không? Nếu không, cần một phần dữ liệu thật nào, ai được phép dùng, dưới điều kiện nào, trong bao lâu và làm sao chứng minh đã kiểm soát cũng như xóa đúng?”**

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, quyết định này liên quan trực tiếp đến **mục đích xử lý, tối thiểu hóa dữ liệu, minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý bên nhận, lưu giữ và xóa, cùng đánh giá tác động quyền riêng tư (PIA/DPIA)**.

> **Giới hạn pháp lý:** Bài trình bày nguyên tắc và quy trình thực hành, không giả định rằng mọi dữ liệu production đều bị pháp luật cấm đưa vào mọi môi trường kiểm thử, cũng không coi việc “phục vụ QA” là cơ sở pháp lý tự động. Việc dùng dữ liệu cá nhân thật phải được xem theo **mục đích, vai trò tổ chức, cơ sở/điều kiện xử lý, thông tin đã cung cấp, loại dữ liệu, nhà cung cấp và luật thực sự áp dụng**. GDPR có thể được nhắc như ví dụ khung pháp lý, nhưng **không mặc định GDPR áp dụng cho mọi hoạt động tại Việt Nam**. Các tiêu chí/điểm rủi ro trong bài là minh họa quản trị, không phải ngưỡng pháp lý.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao dữ liệu cá nhân thật trong dev/test/staging/demo có thể tạo rủi ro mới dù production được bảo vệ tốt.
2. Phân biệt **dữ liệu giả lập, dữ liệu tổng hợp, dữ liệu ẩn danh thực chất, dữ liệu bút danh, dữ liệu được che/mã hóa** và dữ liệu cá nhân thật còn nhận diện được.
3. Áp dụng thứ tự ưu tiên **không dùng dữ liệu thật → giảm/biến đổi dữ liệu → kiểm thử giới hạn có kiểm soát → chỉ dùng dữ liệu thật khi thật sự được phép và cần thiết**.
4. Xác định lý do kỹ thuật cụ thể cần dữ liệu thực, thay vì dùng nhãn chung “dữ liệu giả không giống production”.
5. Đánh giá mục đích, cơ sở/điều kiện xử lý, tính tương xứng, thông báo, thời hạn lưu và quyền chủ thể trước khi sao chép.
6. Thiết kế ranh giới giữa production và non-production: danh tính, phân quyền, mạng, khóa, logging, egress, vendor và tệp tạm.
7. Lập kế hoạch lấy mẫu tối thiểu, tạo dữ liệu thử tương đương về cấu trúc nhưng không giữ thông tin nhận diện không cần thiết.
8. Bảo vệ môi trường CI/CD, hệ thống build, snapshot, backup, issue tracker và công cụ AI có thể vô tình chứa dữ liệu thật.
9. Thực hiện vòng đời **đề nghị – đánh giá – phê duyệt – chuẩn bị – kiểm thử – kiểm chứng – xóa – đối soát**, với bằng chứng đủ để giải trình.
10. Ứng phó khi phát hiện dữ liệu production bị sao chép trái quy trình hoặc đã đi ra bên thứ ba.

## 2. Khái niệm và ranh giới môi trường

### 2.1. Production và môi trường không phải production

**Production (môi trường vận hành thật)** là nơi cung cấp dịch vụ cho người dùng và thực hiện những hoạt động xử lý dữ liệu thật của tổ chức. **Non-production** có thể gồm:

| Môi trường | Mục đích thường gặp | Rủi ro privacy dễ bị xem nhẹ |
| --- | --- | --- |
| **Local development** | Kỹ sư chạy và sửa ứng dụng trên máy phát triển | Tệp dump tồn trên ổ cá nhân, đồng bộ đám mây hoặc bị đọc bởi công cụ khác |
| **Development server** | Tích hợp tính năng đang phát triển | Quyền truy cập rộng, tài khoản chung, secret mặc định |
| **QA/Test** | Kiểm thử chức năng, hồi quy và tự động | Screenshot, video test, log thất bại, dữ liệu tồn qua nhiều vòng |
| **Staging/Pre-production** | Kiểm tra phiên bản gần production | Dễ nhầm rằng “staging giống production” nghĩa là cần dữ liệu production |
| **UAT** | Người dùng nghiệp vụ kiểm tra tính phù hợp | Nhiều người không thuộc đội kỹ thuật truy cập dữ liệu thật |
| **Demo/Sandbox** | Thuyết trình, huấn luyện, thử tích hợp | Môi trường có thể mở ngoài tổ chức hoặc cho nhà cung cấp xem |
| **CI/CD runner** | Build, test và triển khai tự động | Artifact, log, cache và runner bên ngoài lưu payload |
| **Incident reproduction** | Tái hiện lỗi/sự cố khó gặp | Áp lực thời gian khiến bản ghi thật bị chuyển ngoài quy trình |

Tên môi trường không phải bảo đảm an toàn. Một staging được bảo vệ tốt vẫn cần xác định **mục đích và quyền dùng dữ liệu thật**; một máy local có ổ đĩa mã hóa vẫn có thể là điểm sai mục đích hoặc sao chép không được kiểm soát.

### 2.2. “Dữ liệu thật” là gì?

Trong bài này, **dữ liệu thật** là dữ liệu lấy từ hoạt động của người dùng hoặc từ nguồn vận hành thực, có thể liên quan đến một cá nhân xác định hoặc có thể nhận diện, kể cả sau khi một số trường đã được thay đổi nhưng người đó vẫn có thể được nhận diện hoặc liên kết.

Ví dụ:

- Tên, email, điện thoại, địa chỉ, mã khách hàng.
- Hồ sơ giao dịch, lịch học, lịch sử hỗ trợ hoặc nội dung chat.
- IP, cookie ID, device ID, sự kiện hành vi và vị trí.
- Bản ghi sức khỏe, tài chính, thông tin nhân sự hoặc dữ liệu về trẻ em.
- Mã bút danh có bảng ánh xạ về danh tính.
- Đặc trưng hành vi hoặc chuỗi sự kiện đủ đặc biệt để liên kết với một người.

**Không chỉ dữ liệu có cột “name” mới là dữ liệu cá nhân.** Một bản ghi giao dịch hoặc hành trình hiếm gặp có thể nhận diện lại khi kết hợp thông tin khác.

### 2.3. Không phải mọi dữ liệu từ production đều chứa dữ liệu cá nhân

Số liệu kỹ thuật không liên kết cá nhân, cấu hình công khai, dữ liệu tổng hợp đạt mức ẩn danh phù hợp hoặc dữ liệu giả có thể không thuộc cùng mức bảo vệ dữ liệu cá nhân. Tuy nhiên cần **xác minh đặc tính thật**, không tự kết luận chỉ vì đã xóa tên hoặc đổi email.

### 2.4. Các thành phần ngầm của non-production

Môi trường kiểm thử không chỉ có một database. Dữ liệu có thể hiện diện tại:

- Snapshot, backup và object storage.
- Container volume, disk image và máy ảo.
- Bản ghi ở hệ thống queue, event bus hoặc cache.
- Search index, data warehouse và notebook phân tích.
- Trình theo dõi lỗi, APM, monitoring và crash report.
- Screenshot, video, trace của công cụ tự động hóa.
- Tệp CSV/JSON/SQL và thư mục Downloads của nhân viên.
- Gói artifact CI, log build và cache runner.
- Git history, pull request, comment, wiki hoặc chat nội bộ.
- Nhà cung cấp kiểm thử, dịch vụ SaaS hoặc công cụ AI.

Vì vậy, xóa database staging nhưng để dump trong CI artifact **chưa phải kết thúc vòng đời của tập dữ liệu thật**.

## 3. Vì sao không nên dùng dữ liệu thật làm mặc định?

### 3.1. Mở rộng số nơi có dữ liệu

Một hồ sơ cá nhân vốn chỉ cần được truy cập ở vài hệ thống production có thể xuất hiện thêm trên máy kỹ sư, kho thử, dashboard QA và hệ thống vendor. **Mỗi nơi mới** có thể tăng khả năng truy cập trái phép, sai mục đích, sai retention và khó đáp ứng yêu cầu quyền.

### 3.2. Môi trường thử thường được thay đổi liên tục

Trong kiểm thử, các nhóm có thể:

- Tắt một số cơ chế tối ưu hoặc thay đổi cấu hình.
- Tạo tài khoản kỹ thuật và dữ liệu không nhất quán.
- Debug chi tiết hơn, ghi thêm log.
- Reset/restore dữ liệu nhiều lần.
- Cấp quyền tạm cho nhà thầu.
- Chạy script thử nghiệm chưa được kiểm tra như production.
- Cố tình tạo lỗi, tải dữ liệu hàng loạt hoặc giả lập lưu lượng bất thường.

Những hành vi này có thể hợp lý đối với **dữ liệu giả**, nhưng tạo rủi ro đáng kể khi dữ liệu thật được đưa vào cùng môi trường.

### 3.3. Dữ liệu có thể được dùng ngoài mục đích ban đầu

Người dùng cung cấp địa chỉ để nhận hàng; mục đích đó khác việc một nhà thầu phần mềm dùng địa chỉ trên dashboard demo. Việc sao chép từ production sang staging là **một hoạt động xử lý bổ sung**, cần đánh giá mục đích và điều kiện thực tế.

### 3.4. Dữ liệu thật làm tăng nguy cơ gửi nhầm tác vụ

Staging có thể vẫn kết nối:

- Email/SMS gateway thật.
- Payment provider ở chế độ live.
- Webhook CRM hoặc giao hàng.
- Nền tảng thông báo đẩy.
- Dịch vụ xác minh danh tính.
- SDK analytics/advertising.

Một test chạy sai cấu hình có thể gửi email hóa đơn thật, trừ tiền, nhắn SMS hoặc cập nhật hồ sơ người dùng. **Không chỉ rò rỉ dữ liệu, mà cả việc ghi thay đổi thật ngoài kỳ vọng** cũng là nguy cơ.

### 3.5. Khó xóa và giải thích vòng đời

Sau nhiều tháng, không ai nhớ bản dump đến từ ngày nào, ai đã tải, nó có ở những snapshot nào hoặc vendor đã sao chép tiếp chưa. Khi cá nhân yêu cầu xóa hoặc một sự cố được phát hiện, tổ chức có thể không còn bản đồ bản sao để xử lý.

### 3.6. Kết quả test không nhất thiết tốt hơn

Dữ liệu production thường có chất lượng không đồng đều, nhiều trường thiếu hoặc chứa các đặc thù lịch sử. Nếu sao chép không có mục tiêu, nhóm QA có thể vẫn bỏ sót edge case trong khi phải bảo vệ một tập dữ liệu rất lớn. **Đặc tính cần kiểm thử** quan trọng hơn **dữ liệu thật nhiều đến đâu**.

## 4. Nguyên tắc lựa chọn dữ liệu thử theo mức xâm lấn

Một thứ tự thực hành hữu ích:

1. **Dữ liệu giả hoặc fixture do nhóm tạo:** Không liên quan người thật; dễ lặp lại, dễ sinh lỗi biên.
2. **Dữ liệu tổng hợp (synthetic) đủ chất lượng:** Được tạo để mô phỏng đặc tính cấu trúc/phân bố, với kiểm soát nguy cơ tái tạo bản ghi thật.
3. **Dữ liệu đã ẩn danh thực chất:** Chỉ dùng khi đã đánh giá phù hợp về khả năng nhận diện lại và bối cảnh; không mặc định sau một thao tác che trường đã ẩn danh.
4. **Dữ liệu bút danh/biến đổi từ dữ liệu thật:** Vẫn có thể là dữ liệu cá nhân; cần xem cơ sở và kiểm soát tương ứng.
5. **Một tập con dữ liệu thật giới hạn:** Chỉ cân nhắc khi mục tiêu cụ thể không thể đáp ứng hợp lý bằng phương án ít xâm lấn và hoạt động được phép theo luật/quy chế, có phê duyệt và bảo vệ đầy đủ.

**Đây là thứ tự ưu tiên quản trị, không phải danh sách các “cấp quyền hợp pháp”.** Có những cách tạo synthetic từ production cũng là xử lý dữ liệu cá nhân ở khâu tạo; cần kiểm soát bước trích xuất và đánh giá việc dữ liệu tổng hợp có vô tình ghi nhớ bản gốc hay không.

### 4.1. Khi nào fixture là tốt nhất?

Fixture được viết bằng dữ liệu giả rất phù hợp để:

- Kiểm thử validation bắt buộc/tùy chọn.
- Kiểm thử trạng thái đơn hàng.
- Kiểm thử quyền theo tenant và vai trò.
- Kiểm thử số lượng cực lớn, chuỗi Unicode, múi giờ, ngày nhuận.
- Kiểm thử logic consent/rút lại, retention và yêu cầu quyền.
- Test tích hợp bằng mock endpoint.
- Tạo lỗi phân quyền ở tình huống được kiểm soát.

Fixture có thể **phong phú hơn dữ liệu thật** vì nhóm tạo chủ động đủ trường hợp hiếm.

### 4.2. Khi nào dữ liệu tổng hợp hữu ích?

Synthetic data có thể dùng để mô phỏng:

- Phân bố độ dài tên, số sản phẩm/đơn, trạng thái giao dịch.
- Tần suất sự kiện và quan hệ một-nhiều.
- Tính không đồng nhất của tập dữ liệu.
- Tỷ lệ dữ liệu thiếu hoặc lỗi.
- Khối lượng và tải hệ thống.

Tuy nhiên, nếu mô hình sinh dữ liệu được huấn luyện trên tập rất nhỏ hoặc nhạy cảm, có thể **ghi nhớ hoặc tái tạo bản ghi thật**. Vì vậy không tự gắn nhãn “synthetic = an toàn tuyệt đối”; cần đánh giá phương pháp và kiểm tra nguy cơ giống hệt/khả năng liên kết.

### 4.3. Khi nào thật sự khó tránh dữ liệu thực?

Một số lỗi có thể phụ thuộc đặc tính dữ liệu lịch sử khó mô phỏng: mã hóa ký tự bị hỏng trong dữ liệu cũ, tương quan phức tạp sau nhiều lần migration, lỗi chỉ xảy ra với quan hệ bản ghi bất thường hoặc dữ liệu ngoài quy cách cũ.

Ngay cả khi vậy, cần hỏi:

1. Có thể mô tả **đặc tính gây lỗi** mà không lấy cả hồ sơ người dùng không?
2. Có thể tạo một fixture mô phỏng sau khi phân tích đặc tính ở môi trường được phép không?
3. Có thể chạy truy vấn/kiểm thử giới hạn ngay trong production qua quy trình an toàn, chỉ xuất **kết quả kỹ thuật đã giảm định danh** không?
4. Có thể lấy chỉ một bản ghi hoặc một tập nhỏ, biến đổi/che phù hợp trước khi chuyển không?
5. Nếu bắt buộc phải dùng dữ liệu cá nhân thật, có **quyền, điều kiện, bằng chứng và môi trường đủ bảo vệ** không?

Không chọn “dump toàn bộ production” chỉ vì đó là cách nhanh nhất.

## 5. Phân biệt anonymization, pseudonymization, masking và synthetic

| Thuật ngữ | Ý nghĩa vận hành | Rủi ro/giới hạn |
| --- | --- | --- |
| **Ẩn danh thực chất (anonymization)** | Dữ liệu được xử lý để cá nhân không còn có thể được nhận diện theo phép đánh giá và tiêu chí pháp lý/bối cảnh áp dụng | Cần xét tái nhận diện, liên kết nguồn khác và sự phát triển kỹ thuật |
| **Bút danh (pseudonymization)** | Thay định danh trực tiếp bằng mã, khóa hoặc cơ chế ánh xạ được quản lý tách biệt | Thường vẫn là dữ liệu cá nhân nếu có thể liên kết lại |
| **Che dữ liệu (masking)** | Ẩn hoặc biến đổi một phần giá trị, ví dụ email hiển thị a***@... | Có thể chỉ là biện pháp UI; backend/log vẫn giữ dữ liệu thật |
| **Mã hóa (encryption)** | Bảo vệ dữ liệu khỏi bên không có khóa | Dữ liệu có thể được giải mã, không đồng nghĩa vô danh |
| **Tokenization** | Thay giá trị bằng token, có thể tra ngược qua kho/token service | Token vẫn có thể gắn người hoặc được tra ngược; cần xem thực chất |
| **Dữ liệu tổng hợp (synthetic)** | Bản ghi được tạo, không phải bản sao trực tiếp của từng cá nhân | Phương pháp sinh từ tập thật có thể ghi nhớ hoặc làm lộ thông tin nguồn |
| **Dữ liệu giả (fake/test fixture)** | Bản ghi do đội tự tạo theo logic và edge case | Cần bảo đảm không vô tình dùng địa chỉ/email/số liên hệ của người thật |
| **Khử nhận diện (de-identification)** | Thuật ngữ rộng cho các biện pháp giảm khả năng gắn với danh tính | Mức bảo vệ khác nhau; không tự mặc định đã ẩn danh theo luật |

### 5.1. Bỏ tên và email chưa đủ

Ví dụ bản ghi có các trường: **ngày giao dịch, nơi ở theo tọa độ, nghề nghiệp hiếm, số tiền chính xác**. Sau khi xóa cột tên và email, vẫn có thể nhận diện một người qua kết hợp dữ liệu công khai. Vì vậy cần xem:

- Thuộc tính định danh trực tiếp.
- Thuộc tính có thể liên kết (quasi-identifiers).
- Dữ liệu hiếm hoặc chuỗi sự kiện đặc trưng.
- Khả năng đối chiếu với nguồn khác có thể truy cập.
- Những người có quyền biết khóa/bảng ánh xạ.
- Bối cảnh sử dụng và nhóm người nhận dữ liệu.

### 5.2. Hash email không tự làm dữ liệu vô danh

Email có không gian giá trị đoán được và có thể đối chiếu. Một hash trực tiếp, nhất là dùng chung giữa nhiều bên, có thể hỗ trợ liên kết dữ liệu. Ngay cả khi có một cơ chế bút danh mạnh hơn, bản ghi hành vi vẫn có thể có tính cá nhân và còn nghĩa vụ xử lý.

### 5.3. Masking giao diện không phải masking trên bản sao xuất

Một dashboard hiển thị **n***@example.invalid** không có nghĩa tệp CSV, log API hoặc database staging đã loại email gốc. Kiểm soát phải xảy ra **trước khi dữ liệu rời vùng được phép**, và phải kiểm tra các bản sao về sau.

### 5.4. Biến đổi bảo toàn quan hệ nhưng tránh giữ khóa ở test

Kiểm thử nghiệp vụ có thể cần quan hệ giữa khách hàng – đơn hàng – hóa đơn. Có thể dùng mã giả **mới, không liên quan ID thật**, giữ tính nhất quán giữa bảng giả lập. Nếu có một bảng ánh xạ về ID production, bảng đó phải được bảo vệ trong vùng được phép; không nên chuyển sang non-production nếu không thật sự cần và được phép.

### 5.5. Những hạn chế của k-anonymity hoặc làm nhiễu đơn giản

Các phương pháp nhóm hóa, làm tròn, thêm nhiễu hoặc k-anonymity có thể hữu ích trong ngữ cảnh phù hợp, nhưng **không là bằng chứng chung rằng mọi thông tin đều vô danh**. Cần xét dữ liệu nhạy cảm trong nhóm nhỏ, suy luận từ nhiều truy vấn, dữ liệu không cân bằng và khả năng liên kết với nguồn ngoài.

## 6. Một bản sao dữ liệu thật là một hoạt động xử lý mới

### 6.1. Các thao tác cần đưa vào phạm vi đánh giá

Đưa dữ liệu từ production sang test có thể bao gồm:

1. Đọc hoặc xuất dữ liệu từ nguồn production.
2. Sao chép qua mạng/tệp/backup hoặc cloud account.
3. Biến đổi, lọc, che và kiểm tra dữ liệu.
4. Lưu vào test database hoặc object storage.
5. Cấp quyền cho QA, Engineering, nhà thầu hoặc vendor.
6. Thực hiện test, truy vấn, phân tích, debug hoặc ghi log.
7. Tạo bản sao trong snapshot, CI artifact, cache, screenshot.
8. Đặt hạn lưu, hủy và kiểm chứng không còn bản sao ngoài phạm vi.

Mỗi thao tác có thể liên quan mục đích, bên xử lý, vùng địa lý và nguy cơ khác nhau. Không chỉ đặt câu hỏi “database test có mã hóa không?”.

### 6.2. Đánh giá tính hợp pháp và minh bạch

Các câu hỏi cho đầu mối Privacy/Legal/owner:

- Mục đích dùng dữ liệu thật để kiểm thử cụ thể là gì?
- Có phù hợp mục đích thu ban đầu và cơ sở/điều kiện xử lý theo luật áp dụng không?
- Có phương án ít dữ liệu hơn đạt kết quả tương đương không?
- Dữ liệu gồm loại nào, có nhạy cảm, trẻ em hoặc thông tin nhân sự không?
- Những cá nhân nào có thể bị ảnh hưởng và hậu quả nếu dữ liệu lộ/dùng sai?
- Có nhà cung cấp hoặc nhà thầu mới được truy cập không?
- Việc chuyển vùng/lãnh thổ có nghĩa vụ đặc thù không?
- Thông báo, hợp đồng, quyền của chủ thể và lưu giữ có còn chính xác không?
- Có điều kiện PIA/DPIA hoặc thẩm định khác trước khi xử lý không?

**Không được diễn giải “dữ liệu do công ty sở hữu” thành quyền tự do dùng cho bất kỳ mục đích nào.** Doanh nghiệp vận hành hệ thống không có nghĩa quyền và lợi ích cá nhân biến mất.

### 6.3. Có được dùng “hợp đồng” hay “lợi ích hợp pháp” không?

Điều này tùy hệ thống luật, loại hoạt động, mục đích, tính cần thiết và điều kiện tương ứng. Không tự gán một cơ sở chung cho mọi lần sao chép. Ví dụ kiểm thử nhằm vận hành dịch vụ có thể liên quan mục đích bảo đảm chức năng, nhưng **đưa toàn bộ hồ sơ nhạy cảm lên máy cá nhân của nhà thầu** vẫn cần đánh giá tính cần thiết, tương xứng và kiểm soát riêng.

### 6.4. Không tự giải quyết bằng checkbox “đồng ý mọi QA”

Nếu tổ chức dùng hoặc phải dựa trên sự đồng ý theo luật, cần đáp ứng điều kiện của sự đồng ý hợp lệ. Việc chèn một checkbox chung trong đăng ký để được sao chép mọi dữ liệu thật vào mọi môi trường thử **không tự hợp thức hóa** xử lý không cần thiết, ngoài mục đích hoặc không đủ minh bạch.

### 6.5. Không đặt ngưỡng phê duyệt thay luật

Một quy trình nội bộ có thể nói “cần phê duyệt nếu hơn N bản ghi”, nhưng việc có **một bản ghi rất nhạy cảm** vẫn có thể đòi hỏi đánh giá sâu. Điểm rủi ro và quy mô dữ liệu hỗ trợ quản trị, không tự quyết định tính hợp pháp.

## 7. Chứng minh sự cần thiết về mặt kỹ thuật

### 7.1. Mẫu câu hỏi “vì sao dữ liệu giả không đủ?”

Một yêu cầu tốt nêu:

> “Lỗi [mô tả] chỉ xảy ra với [đặc tính dữ liệu cụ thể] trong phiên bản [phiên bản]. Chúng tôi đã thử fixture [mã] và synthetic [mã] nhưng chưa tái hiện được vì [lý do có bằng chứng]. Chúng tôi đề xuất [cách kiểm thử giới hạn], cần [những trường tối thiểu] và sẽ lưu tối đa [khoảng thời gian được duyệt], với [kiểm soát/phê duyệt] và cách xóa/kiểm chứng [quy trình].”

Không phải một lời hứa xin phép đủ để phê duyệt; nó là **thông tin giúp thẩm định tính cần thiết**.

### 7.2. Bằng chứng thay thế đã thử

Có thể ghi:

- Tập fixture, loại edge case và lý do chưa tái hiện.
- Sơ đồ hoặc thống kê chỉ ra đặc tính lỗi cần mô phỏng.
- Đánh giá khả năng tạo synthetic dữ liệu tương đương.
- Kết quả test trên nguồn production theo cách giới hạn/được phép, chỉ lấy chỉ báo kỹ thuật.
- Khả năng xây bản ghi giả tối thiểu dựa trên mô hình lỗi đã hiểu.
- Lý do không thể giảm tập dữ liệu hơn mức đề nghị.

Nếu chưa có thử nghiệm thay thế nào, yêu cầu “cần dump toàn bộ production” chưa chứng minh được sự cần thiết.

### 7.3. Lỗi phụ thuộc dữ liệu lịch sử không có nghĩa cần toàn bộ lịch sử

Ví dụ migration thất bại ở các đơn hàng có trạng thái thanh toán bất thường. Cách tiếp cận có thể:

1. Xác định nhóm trạng thái hoặc chuỗi chuyển trạng thái gây lỗi.
2. Tạo đồ thị trạng thái bằng dữ liệu giả để tái hiện.
3. Kiểm tra truy vấn trên production trong quy trình được duyệt, chỉ xuất đặc tính cần thiết.
4. Nếu vẫn không đủ, cân nhắc một tập nhỏ được biến đổi trong vùng an toàn.
5. Chỉ sau đó mới xem ngoại lệ dùng dữ liệu thật, với phạm vi, hạn lưu và bảo vệ đã phê duyệt.

## 8. Các nguy cơ đặc biệt trong QA, staging và demo

### 8.1. Dữ liệu thật bị hiển thị trong screenshot và video

Công cụ end-to-end test thường ghi ảnh màn hình khi lỗi. Nếu UI chứa tên thật, email, địa chỉ, tình trạng sức khỏe hoặc số dư, ảnh có thể được đính vào issue tracker và artifact CI có quyền truy cập rộng hơn database.

**Biện pháp:** Ưu tiên fixture; giới hạn screenshot khi chứa dữ liệu; áp dụng che thực chất, phân quyền artifact, TTL và không chia sẻ ảnh rộng rãi.

### 8.2. Truy vấn debug để lại dữ liệu trong log

Developer có thể bật debug request/response, query parameter, exception stack và trace. Tệp log có thể được đưa sang SaaS giám sát bên ngoài, lưu lâu hơn thử nghiệm.

**Biện pháp:** Tách dữ liệu kỹ thuật khỏi payload, redaction ở nguồn, kiểm tra cấu hình APM và đặt retention theo mục đích.

### 8.3. Dữ liệu production bị dùng để giới thiệu sản phẩm

Demo cho khách hàng tiềm năng hoặc nhà cung cấp thường có nhiều người xem, ghi hình và chia sẻ lại. Không dùng hồ sơ thật của khách hiện hữu làm “mẫu minh họa đẹp” nếu chưa có điều kiện phù hợp. Tốt hơn dùng nhân vật và giao dịch giả rõ ràng.

### 8.4. Môi trường test gửi email hoặc thanh toán thật

Một staging chứa email thật và dùng credential của provider live có thể gửi thông báo ngoài ý muốn. Không chỉ “tắt nút gửi” trên giao diện; cần cấu hình **sandbox endpoint, deny-by-default egress hoặc sinkhole**, tài khoản thử phù hợp và test tình huống lỗi.

### 8.5. Nhiều nhân viên có quyền đọc nhưng không có nhu cầu

Trong production, chỉ nhân viên hỗ trợ được phép xem một số hồ sơ. Khi copy sang test, cả team QA và nhà thầu có thể có admin. Như vậy thay đổi nhóm bên được tiếp cận, phải được đánh giá **theo đúng hoạt động**, không chấp nhận chỉ vì họ đều “làm cho công ty”.

## 9. Bảo vệ dữ liệu không chỉ bằng mã hóa

### 9.1. Các chiều kiểm soát

| Chiều | Câu hỏi quan trọng |
| --- | --- |
| **Mục đích** | Dùng cho lỗi/test cụ thể nào; có bị tái sử dụng cho demo/AI/analytics không? |
| **Dữ liệu** | Có thể không thu, giảm trường, rút ngắn lịch sử hoặc thay bằng dữ liệu giả không? |
| **Con người** | Ai thật sự cần quyền, trong bao lâu và có khả năng export không? |
| **Môi trường** | Mạng, IAM, key, logging, backup và provider có tách biệt không? |
| **Đường ra** | Có thể gửi email, webhook, SDK, ticket, artifact hoặc Internet không? |
| **Thời gian** | Khi nào kiểm thử xong, dữ liệu và các bản sao sẽ bị xóa/thu hồi thế nào? |
| **Quyền** | Có khả năng truy vết bản sao và thực hiện nghĩa vụ quyền chủ thể không? |
| **Bằng chứng** | Ai phê duyệt, kiểm chứng, giám sát và xác nhận xóa? |

### 9.2. Mã hóa là cần thiết trong nhiều ngữ cảnh nhưng chưa đủ

Nếu mọi kỹ sư có quyền giải mã và export, mã hóa ở ổ đĩa không ngăn truy cập vượt mục đích. Nếu hệ thống test có thể gửi email thật, TLS bảo vệ đường truyền nhưng **không ngăn dữ liệu gửi tới người nhận sai**.

### 9.3. Chính sách “non-prod chỉ dùng dữ liệu giả” cần được thực thi

Một câu trong wiki không chặn script tải dump lên staging. Cần:

- Policy rõ phạm vi và ngoại lệ nếu được phép.
- Nhận diện/kiểm tra tập dữ liệu trước khi import.
- Phân quyền và cổng phê duyệt.
- Mẫu dữ liệu giả chất lượng để nhóm không phải tự tìm đường vòng.
- Giám sát dữ liệu nhạy cảm trong artifact/log khi phù hợp.
- Quy trình phát hiện, báo cáo, khoanh vùng và xóa bản sao ngoài quy trình.

**Privacy by Design** nghĩa là lựa chọn an toàn trở thành **đường thực hiện thuận tiện nhất**, thay vì chỉ nhắc mọi người “đừng copy production”.

## 10. Quy trình quyết định trước khi dùng dữ liệu thật

### 10.1. Cổng quyết định gồm bốn lớp

Một quy trình quản trị nên trả lời theo thứ tự:

1. **Mục tiêu thử nghiệm:** Vấn đề kỹ thuật hoặc nghiệp vụ nào phải được chứng minh?
2. **Phương án ít xâm lấn:** Có thể dùng fixture, synthetic, dữ liệu đã ẩn danh thực chất, chỉ báo tổng hợp hoặc kiểm thử giới hạn tại nguồn không?
3. **Điều kiện của hoạt động thật:** Nếu vẫn cần dữ liệu cá nhân, mục đích/căn cứ/điều kiện xử lý, vai trò, thông báo, đối tượng và phạm vi có phù hợp không?
4. **Bảo vệ và kiểm chứng:** Trước khi sao chép có môi trường, người dùng, quyền, egress, thời hạn, quyền chủ thể, phương án xử lý sự cố và bằng chứng đủ không?

**Không đi thẳng đến bước 4** để nói “đã mã hóa nên có thể dùng” khi bước 2 hoặc 3 chưa được đáp ứng.

### 10.2. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A[Nhu cầu tái hiện lỗi hoặc kiểm thử] --> B[Viết kịch bản và đặc tính dữ liệu cần]
    B --> C{Fixture/synthetic hoặc dữ liệu không cá nhân có đủ?}
    C -- Có --> D[Dùng dữ liệu giả, kiểm thử và ghi kết quả]
    C -- Chưa --> E[Đánh giá cách test giới hạn tại vùng production được phép]
    E --> F{Có thể thu chỉ báo kỹ thuật đã giảm dữ liệu?}
    F -- Có --> G[Chỉ xuất đặc tính cần thiết, dựng fixture]
    F -- Không --> H[Đề xuất ngoại lệ dùng dữ liệu cá nhân thật]
    H --> I{Mục đích, điều kiện pháp lý và tính cần thiết được thẩm định?}
    I -- Không --> J[Không sao chép; thiết kế lại phương pháp]
    I -- Có --> K{Môi trường, vendor, quyền, egress, hạn và xóa đã kiểm chứng?}
    K -- Không --> J
    K -- Có --> L[Phê duyệt ngoại lệ giới hạn, có thời hạn]
    L --> M[Trích xuất/biến đổi trong vùng an toàn]
    M --> N[Kiểm thử và giám sát theo phạm vi]
    N --> O[Thu hồi quyền, xóa mọi bản sao, đối soát]
    O --> P[Đóng hồ sơ có bằng chứng và rút kinh nghiệm]
~~~

Sơ đồ này là **quy trình nội bộ mẫu**. Đối với hoạt động cần đánh giá tác động hoặc điều kiện pháp lý riêng, phải hoàn tất phần đó trước khi xử lý theo quy định; không dùng một ô “approved” để bỏ qua nghĩa vụ.

### 10.3. “Không có thời gian tạo synthetic” chưa phải ngoại lệ

Áp lực deadline là tình huống thực tế, nhưng không tự chứng minh tính cần thiết của bản sao production. Tổ chức nên đầu tư công cụ tạo fixture, bộ dữ liệu chuẩn và môi trường test được bảo vệ **trước khi** phát sinh sự cố khẩn cấp.

### 10.4. Quyết định phải có người chịu trách nhiệm

Một quyền export trên database không tự cấp quyền thay đổi mục đích. Chủ nghiệp vụ cần xác định nhu cầu; kỹ thuật chứng minh tính cần; Security đánh giá bảo vệ; Privacy/Legal xem điều kiện xử lý và quyền; Operations vận hành vòng đời; owner có thẩm quyền quyết định theo quy chế. Tùy luật và tổ chức, một số quyết định cần chuyên gia độc lập hoặc đầu mối bảo vệ dữ liệu.

## 11. Mẫu yêu cầu ngoại lệ: thông tin tối thiểu phải có

| Nội dung | Mô tả cần ghi |
| --- | --- |
| **Mã đề nghị** | Tham chiếu để theo dõi, không ghi PII vào tiêu đề |
| **Lỗi hoặc mục tiêu** | Đặc tính cần thử, liên kết tới testcase/sự cố |
| **Lý do không dùng dữ liệu giả** | Các phương án đã thử, kết quả và giới hạn |
| **Nguồn dự kiến** | Hệ thống, nhóm bản ghi; không đính dump vào yêu cầu |
| **Danh mục trường** | Chỉ dữ liệu và quan hệ thật sự cần |
| **Nhóm chủ thể** | Khách hàng/nhân viên/trẻ em hoặc nhóm liên quan |
| **Loại nhạy cảm** | Nhãn và phân tích theo bối cảnh, không chỉ tên cột |
| **Mục đích và điều kiện xử lý** | Đánh giá theo luật và thông báo/nguồn thu |
| **Khối lượng** | Số bản ghi tối đa, phạm vi thời gian và đơn vị đo |
| **Phương pháp biến đổi** | Lọc, giảm, bút danh, tổng hợp; đánh giá nhận diện lại |
| **Môi trường đích** | ID chính xác, vùng, owner, mạng, phân quyền |
| **Người truy cập** | Tài khoản/nhóm có nhu cầu và thời hạn |
| **Vendor/egress** | Bên nhận, đường ra, phần bị chặn và nghĩa vụ liên quan |
| **Cơ chế ngăn side effect** | Email, SMS, thanh toán, webhook, analytics live |
| **Hạn sử dụng** | Thời điểm bắt đầu, hết hạn và điều kiện gia hạn |
| **Cơ chế xóa** | Database, snapshot, CI artifact, cache, log và bản sao |
| **Bằng chứng hậu kiểm** | Job ID, xác nhận xóa, rà soát quyền và lưu chứng cứ |
| **Chủ sở hữu và phê duyệt** | Người thẩm định, điều kiện và quyết định |
| **Rủi ro còn lại** | Hậu quả với cá nhân, điểm bất định và phương án giảm |

### 11.1. Cần định nghĩa phạm vi **có thể kiểm tra được**

Yêu cầu “cần ít dữ liệu” quá mơ hồ. Thay bằng:

> “Chỉ kiểm tra trạng thái đơn hàng của một nhóm bản ghi thuộc phiên bản migration cũ, không cần tên, điện thoại, địa chỉ hay tin nhắn. Tối đa [số bản ghi đã được duyệt], trong [khoảng thời gian], chỉ trên [môi trường], không có kết nối outbound; xóa trước [mốc].”

Đây vẫn là ví dụ cần được duyệt, nhưng dễ kiểm chứng và đối soát hơn “sao chép database cho QA”.

### 11.2. Phê duyệt phải đi trước trích xuất

Không nên xuất dữ liệu trước rồi gửi email “xin phê duyệt” sau khi đã có file. Hãy phân biệt:

- Phê duyệt **đánh giá nhu cầu và điều kiện**.
- Cho phép **trích xuất** bởi một vai trò giới hạn.
- Cho phép **import** vào đúng môi trường đích.
- Cho phép **truy cập và thực thi test**.
- Xác nhận **xóa/đóng** sau khi kết thúc.

Một số tổ chức có thể gộp bước hành chính, nhưng cần đủ bằng chứng về những quyết định có ý nghĩa.

### 11.3. Hết hạn không chỉ là đóng ticket

Hết thời hạn được duyệt cần kích hoạt thu hồi quyền, dừng job, xóa bản sao và kiểm chứng. Nếu test kéo dài, phải rà soát lại nhu cầu và điều kiện, không gia hạn vô hạn bằng cách đổi ngày trên ticket.

## 12. Phân tách production và non-production

### 12.1. Tách định danh và quyền truy cập

Kiểm soát có thể gồm:

- Tài khoản cloud/subscription/project riêng khi phù hợp.
- IAM theo vai trò và môi trường, không dùng cùng nhóm admin mặc định.
- Không tái sử dụng credential production hoặc tài khoản khách thật.
- Tài khoản dịch vụ có phạm vi, thời hạn, chính sách rotation riêng.
- MFA và session phù hợp với mức rủi ro.
- Cấp quyền có phê duyệt, ghi log tối thiểu và rà soát sau khi hết nhu cầu.
- Tránh dùng tài khoản chung làm mất khả năng biết ai đã xem/export.

**Tách tên database không phải phân tách thực sự** nếu test dùng chung credential và mọi kỹ sư có quyền vào cả hai.

### 12.2. Tách mạng và đường ra

Đặc biệt khi non-production có dữ liệu cá nhân thật:

- Không cho môi trường test truy cập tùy ý production.
- Chặn kết nối đến dịch vụ gửi email/SMS/thanh toán live khi không cần.
- Chỉ cho outbound đến endpoint đã được đánh giá.
- Phân tách tài khoản/bucket lưu trữ và quyền tải xuống.
- Hạn chế mạng quản trị, remote access và nhà thầu.
- Giám sát lưu lượng bất thường, nhất là export và gọi bên thứ ba.
- Kiểm tra DNS, proxy, webhook, tag manager và SDK dùng chung.

Một staging có quy định “không gửi email thật” nhưng vẫn có API key live **không đủ kiểm soát**. Cần cấu hình để thao tác ngoài ý muốn bị chặn ở tầng phù hợp.

### 12.3. Khóa và bí mật

Không sao chép private key, token, mật khẩu người dùng hoặc secret production sang test để làm môi trường “giống thật”. Dùng secret riêng, môi trường riêng và cơ chế giả lập. Nếu dữ liệu chứa hash mật khẩu hoặc thông tin xác thực, cần đánh giá loại bỏ hoàn toàn khi không cần cho kịch bản, không chỉ đổi tên cột.

### 12.4. Bảo vệ máy phát triển

Ngay cả khi chính sách cho phép một ngoại lệ hạn chế trên máy phát triển, cần xem:

- Thiết bị có được quản lý, mã hóa và cập nhật không?
- Quyền quản trị và tài khoản cá nhân có tách biệt không?
- File dump có đồng bộ qua cloud cá nhân/backup tự động không?
- IDE/plugin có thể đọc code và file dữ liệu được mở không?
- Có công cụ kiểm soát egress, phần mềm độc hại và lưu vết phù hợp không?
- Dữ liệu có được xóa có kiểm chứng sau khi hết hạn không?

Một cách giảm rủi ro thường hữu ích là **không cho phép tập dữ liệu thật rời vùng xử lý được quản trị**, thay vì cố làm mọi laptop của nhân viên trở thành nơi chứa dữ liệu production.

### 12.5. Hạn chế kết nối ngược production

Non-prod không nên có quyền ghi lại vào database production hoặc hệ thống khách hàng thật. Nếu có ngoại lệ để chẩn đoán, cần giới hạn đúng chức năng, quyền và được phê duyệt; ưu tiên truy vấn có giám sát trong vùng production thay vì gắn hai môi trường bằng một kết nối dùng chung.

## 13. Thiết kế test data mà không cần sao chép định danh thật

### 13.1. Bắt đầu từ **đặc tính** thay vì bản ghi

Kiểm thử đăng ký có thể cần:

- Email đúng/sai định dạng.
- Tên Unicode có dấu, nhiều ký tự và dấu cách.
- Người dùng chưa có số điện thoại.
- Dữ liệu trùng/thiếu liên kết.
- Các mốc thời gian ở múi giờ khác nhau.
- Bản ghi có số lượng đơn bất thường.
- Vai trò/tenant và quyền theo đối tượng.

Tất cả đều có thể được tạo bằng fixture mà không cần danh sách khách thật.

### 13.2. Dữ liệu có quan hệ một-nhiều

Ví dụ một khách có nhiều đơn:

| Test customer | Test order | Tình huống |
| --- | --- | --- |
| test-user-001 | test-order-001 | Đã thanh toán, đang giao |
| test-user-001 | test-order-002 | Đã hoàn tiền |
| test-user-002 | test-order-003 | Đơn hủy |
| test-user-003 | không có | Tài khoản chưa có giao dịch |

Mã và thông tin trong bảng đều là **giả lập**, không liên hệ ID production. Có thể mở rộng thành hàng nghìn bản ghi với bộ sinh theo seed để test lặp lại.

### 13.3. Tạo edge case có chủ đích

Các ca hiếm thường là nơi dữ liệu giả tốt hơn:

- Ngày 29/02 và mốc chuyển năm.
- Tiếng Việt có dấu kết hợp, ký tự ngoài BMP, emoji.
- Trường bị thiếu nhưng vẫn hợp lệ ở phiên bản cũ.
- Bản ghi đã xóa mềm, đang chờ đồng bộ hoặc đã hết hạn.
- Nhiều đơn được tạo đồng thời.
- Quan hệ sai có chủ đích để thử kiểm tra toàn vẹn.
- Người dùng rút lại consent giữa hai batch.
- Dữ liệu thuộc tài khoản khác để test phân quyền.

Không cần giữ hồ sơ của người thật chỉ để có chuỗi Unicode hoặc một đơn hàng bị hoàn tiền.

### 13.4. Tỷ lệ và phân bố

Khi kiểm thử hiệu năng, cần số lượng và phân bố đủ giống thực tế, nhưng có thể sinh các giá trị không cá nhân. Nếu phân bố được tính từ production, cân nhắc xuất **thống kê tổng hợp đã giảm nguy cơ suy luận** thay vì bản ghi; những nhóm quá nhỏ vẫn có thể làm lộ thông tin.

### 13.5. Dữ liệu nhạy cảm trong fixture

Nên dùng nhãn giả như **Tình huống bệnh lý A** hoặc **Loại tài liệu thử**, không sao chép câu chuyện, ảnh hoặc văn bản sức khỏe của người thật. Các trường như mã giấy tờ cần dùng giá trị rõ ràng không thật, ví dụ **TEST-ID-0001**, và tách test cần định dạng hợp lệ khỏi tình huống có thể liên hệ một người có thật.

### 13.6. Sử dụng domain và liên hệ giả an toàn

Trong ví dụ và kiểm thử, ưu tiên miền **example.invalid** hoặc miền thử nghiệm được tổ chức kiểm soát, sinkhole email/SMS và mã liên hệ giả. Không dùng email hoặc số điện thoại ngẫu nhiên có thể thuộc người thật rồi bật hệ thống gửi thông báo ra ngoài.

## 14. Thận trọng khi tạo dữ liệu tổng hợp từ dữ liệu cá nhân

### 14.1. Tạo synthetic là một quy trình xử lý

Ngay cả khi kết quả cuối không còn dữ liệu cá nhân, bước truy cập/huấn luyện từ bản ghi thật có thể vẫn là hoạt động xử lý cá nhân. Cần xác định **ai tạo, trên môi trường nào, dùng dữ liệu nào, giữ bao lâu và có rủi ro model memorization/reconstruction không**.

### 14.2. Đánh giá tính đại diện và quyền riêng tư song song

Một bộ dữ liệu tổng hợp có thể rất giống thống kê nguồn nhưng:

- Giữ nguyên một vài bản ghi hiếm.
- Sao chép nguyên chuỗi văn bản hoặc mã định danh.
- Tạo kết hợp trường có thể suy ra một người trong tập nhỏ.
- Ghi nhớ những sự kiện đặc biệt nhạy cảm.
- Làm biến mất edge case quan trọng, khiến kiểm thử không chính xác.

Vì vậy cần cả **kiểm tra utility** và **kiểm tra rủi ro tiết lộ**, không lấy một chỉ số độ giống làm bảo đảm an toàn.

### 14.3. Kiểm tra mức trùng và tái nhận diện

Có thể cần kiểm tra:

- Dòng nào giống hệt hoặc gần giống bản ghi nguồn trên tập đặc trưng phù hợp?
- Có email, số điện thoại, địa chỉ hoặc mã gốc xuất hiện không?
- Các giá trị hiếm có thể được liên kết qua nguồn ngoài không?
- Một đối tượng có thể bị suy đoán là có mặt trong tập huấn luyện không?
- Có cơ chế hạn chế truy vấn hoặc model inversion khi chia sẻ mô hình sinh không?

Việc kiểm tra phải thực hiện **ở vùng dữ liệu được phép**, tránh xuất chính tập đối chiếu production sang môi trường rộng quyền.

### 14.4. Không gắn nhãn “đã ẩn danh” chỉ vì dùng AI để tạo

Nếu mô hình chỉ biến đổi từng bản ghi bằng cách thay họ tên nhưng giữ nguyên các trường còn lại, kết quả có thể là **bút danh hoặc che dữ liệu**, không phải ẩn danh thực chất.

### 14.5. Lưu kết luận và giới hạn chia sẻ

Nếu một tập dữ liệu được đánh giá đủ điều kiện sử dụng dưới hình thức không phải dữ liệu cá nhân trong bối cảnh cụ thể, vẫn cần ghi **phạm vi đánh giá, giả định, người nhận và điều kiện sử dụng**. Việc cung cấp cho một nhà nghiên cứu có nguồn liên kết khác có thể thay đổi khả năng nhận diện lại.

## 15. Đánh giá rủi ro quyền riêng tư cho non-production

### 15.1. Không chỉ chấm nguy cơ bị tấn công

Kịch bản có thể gồm:

- QA có thể tìm hồ sơ của bạn bè hoặc đồng nghiệp mà không có nhiệm vụ.
- Bản dump được gửi đến cloud storage cá nhân.
- Screenshot của test chứa thông tin khách được đưa vào issue tracker công khai.
- Staging gửi SMS thật hoặc kích hoạt webhook đối tác.
- Dữ liệu nhạy cảm được gửi sang SaaS monitoring/AI không được đánh giá.
- Tập dữ liệu test không có retention và bị giữ qua nhiều năm.
- Dữ liệu đã xóa ở production vẫn hiện trong staging.
- Nhà thầu được cấp quyền test nhưng vẫn giữ quyền sau khi hợp đồng kết thúc.
- Snapshot test được dùng cho demo trước khách hàng khác.

### 15.2. Khả năng xảy ra và mức độ ảnh hưởng

**Likelihood** hỏi khả năng sự kiện xảy ra trong phạm vi/điều kiện được xét. **Impact** hỏi hậu quả đối với cá nhân nếu xảy ra: mất quyền kiểm soát, quấy rối, lừa đảo, tiết lộ sức khỏe, việc làm, tài chính, vị trí hoặc quyền lợi.

| Kịch bản | Yếu tố ảnh hưởng likelihood | Yếu tố ảnh hưởng impact |
| --- | --- | --- |
| Dump nằm trên laptop | Máy có quản lý không, quyền và chia sẻ file thế nào | Loại dữ liệu, số cá nhân, độ nhạy, khả năng bị sao chép |
| Screenshot trong CI | Test có tự chụp hình, artifact ai xem được | Nội dung hiện trên màn hình, thời gian lưu, tính công khai |
| Email thật từ staging | Credential và endpoint có bị chặn không | Thông tin gửi nhầm, hậu quả và số người nhận |
| Nhà thầu truy cập tập dữ liệu | Quyền, xác thực, thời hạn, giám sát | Dữ liệu nhạy cảm và khả năng dùng tiếp ngoài mục đích |
| Dữ liệu xóa ở production nhưng còn test | Test có lịch refresh/xóa và bản đồ bản sao không | Quyền chủ thể, rủi ro kéo dài hoặc sử dụng sai |

Điểm số nội bộ chỉ hỗ trợ ưu tiên; **không tự cho phép sao chép nếu hoạt động thiếu cơ sở/điều kiện xử lý**.

### 15.3. Dấu hiệu cần đánh giá sâu

- Tập dữ liệu chứa sức khỏe, sinh trắc, trẻ em, vị trí rất chi tiết hoặc hoàn cảnh riêng tư.
- Số lượng lớn hoặc có khả năng ghép nhiều nguồn thành hồ sơ sâu.
- Nhà thầu hoặc vendor ở ngoài phạm vi xử lý hiện tại.
- Môi trường có kết nối outbound khó kiểm soát.
- Dữ liệu được lưu hoặc sao chép lâu, không có cơ chế thu hồi/xóa.
- Việc công khai hoặc sử dụng sai có thể gây hậu quả đặc biệt nghiêm trọng.
- Không rõ trường nào được thu, ai truy cập hoặc có thể tái nhận diện.

Trong những trường hợp cần theo pháp luật, phải xem **PIA/DPIA, tham vấn hoặc biện pháp bổ sung** trước hoạt động. Không giả định một thang điểm L×I cố định quyết định nghĩa vụ DPIA.

### 15.4. Đánh giá rủi ro còn lại

Một kiểm soát chỉ được tính có hiệu lực khi đã được triển khai và có bằng chứng. Ví dụ lời hứa “sẽ chặn email live trước demo” không làm giảm likelihood gửi nhầm hiện tại nếu credential live vẫn hoạt động. Ghi riêng **rủi ro hiện tại, kế hoạch giảm và mức dự kiến sau cải tiến**.

## 16. Quyền của chủ thể dữ liệu khi tồn tại bản sao test

### 16.1. Tại sao quyền cá nhân liên quan tới non-production?

Dữ liệu cá nhân thật trong staging hoặc QA vẫn có thể là dữ liệu cá nhân đang được tổ chức xử lý. Không nên mặc định rằng vì là “bản sao nội bộ” nên nó không liên quan đến yêu cầu truy cập, đính chính, xóa, hạn chế hoặc các quyền khác theo luật áp dụng.

### 16.2. Vấn đề thường gặp

- Cá nhân yêu cầu xóa, production được xử lý nhưng staging không có danh mục để tìm.
- Người dùng rút lại lựa chọn cho mục đích phụ; bản sao test vẫn được dùng trong thử nghiệm ngoài phạm vi.
- Một hồ sơ đã đính chính ở nguồn nhưng ảnh thử và snapshot cũ còn chứa giá trị sai.
- Dữ liệu được giữ trong CI artifact dài hơn chính nguồn production.
- Khi điều tra sự cố, nhóm không biết những ai đã nhận bản copy và có tiếp tục dùng không.

### 16.3. Quản lý quyền theo nguồn và bản sao

Thiết kế cần có:

1. **Định danh tập dữ liệu**: dataset ID, nguồn, thời điểm, phạm vi và owner.
2. **Bản đồ vị trí**: môi trường đích, storage, log, artifact, nhà cung cấp.
3. **Người phụ trách**: ai nhận và thực thi yêu cầu có liên quan.
4. **Cơ chế xử lý**: xóa, hạn chế, refresh hoặc chặn sử dụng theo điều kiện pháp lý.
5. **Kiểm chứng**: không chỉ xóa ở một bảng; cần rà soát bản sao liên quan.
6. **Bằng chứng**: ghi tác vụ và kết quả nhưng không lưu toàn bộ dữ liệu nhạy cảm thêm lần nữa.

Quyền và ngoại lệ có thể khác theo luật; ví dụ một bản sao lưu hoặc bằng chứng phục vụ nghĩa vụ khác có quy tắc riêng. Nhưng cần **đánh giá và giải thích theo thực tế**, không dùng nhãn “test” làm căn cứ từ chối chung.

### 16.4. Giải pháp gốc: không tạo bản sao không cần

Nếu QA dùng hoàn toàn dữ liệu giả không liên hệ người thật, yêu cầu xóa hồ sơ của một khách ở production sẽ không phải truy vết một bản sao QA tương ứng. **Giảm thu và sao chép ngay từ thiết kế làm giảm cả rủi ro lẫn gánh nặng thực hiện quyền.**

## 17. Runbook ngoại lệ: từ đề nghị đến đóng vòng đời

### Giai đoạn A — Tiếp nhận và phản biện nhu cầu

**Đầu vào:** Kịch bản lỗi, ticket, mục tiêu test, giả thuyết về đặc tính dữ liệu và lý do cần kiểm chứng.

**Người tham gia:** Chủ hệ thống/nghiệp vụ, kỹ sư, QA, Security và đầu mối Privacy/Legal nếu có dữ liệu cá nhân thật.

**Hành động:**

1. Viết sự cố cần tái hiện, không đưa dữ liệu cá nhân thật vào ticket khi không cần.
2. Xem fixture, synthetic, dữ liệu đã ẩn danh thực chất hoặc kiểm thử giới hạn tại nguồn.
3. Đánh giá lợi ích và giới hạn của những phương án thay thế.
4. Nếu còn nhu cầu dùng dữ liệu thật, xác định rõ trường và bản ghi tối thiểu.
5. Sàng lọc điều kiện xử lý, quyền, vendor, đánh giá tác động và rủi ro.

**Điểm dừng:** Không có mục đích hợp lệ hoặc không chứng minh được sự cần thiết → **không sao chép dữ liệu thật**, tiếp tục phát triển phương pháp test an toàn hơn.

### Giai đoạn B — Xác minh môi trường đích

Trước khi trích xuất, người phụ trách kiểm tra:

- ID môi trường và owner.
- Ai có quyền đọc, xuất, cập nhật và quản trị.
- Kết nối mạng, kênh outbound và các credential đang được cấu hình.
- Vendor, cloud region, subprocessor và công cụ quan sát.
- Khả năng chụp screenshot, tạo artifact/log và backup.
- Cách giới hạn tệp, dữ liệu tạm và hạn dùng.
- Cơ chế theo dõi và thu hồi quyền.
- Cách chứng minh xóa và xử lý khi test bị gián đoạn.

**Điểm dừng:** Môi trường có tài khoản chung không truy vết, kết nối đến hệ thống live không kiểm soát hoặc không có kế hoạch xóa → cần khắc phục trước.

### Giai đoạn C — Thẩm định và phê duyệt

Hồ sơ phải ghi:

- Quyết định được phép hoặc không được phép theo quy trình.
- Phạm vi trường/bản ghi, mục tiêu test, thời hạn và người được truy cập.
- Biện pháp xử lý dữ liệu trước khi chuyển, nếu có.
- Những nghĩa vụ về thông báo, cơ sở xử lý, dữ liệu nhạy cảm hoặc chuyển dữ liệu đã được xem.
- Rủi ro còn lại và điều kiện bắt buộc trước thực hiện.
- Người được ủy quyền thực thi và người kiểm chứng độc lập khi cần.

**Không dùng chữ ký của người không có thẩm quyền để thay kết luận về luật áp dụng**.

### Giai đoạn D — Chuẩn bị dữ liệu trong vùng được phép

Nếu đã được phép:

1. Ưu tiên thực hiện trích lọc/biến đổi **ngay trong vùng nguồn được quản trị**.
2. Không xuất toàn bộ bản ghi rồi mới xóa bớt trên laptop.
3. Không đưa khóa ánh xạ bút danh, mật khẩu, OTP hoặc secret production sang test.
4. Đối chiếu schema và dữ liệu thật sự đi qua đường chuyển.
5. Đặt dataset ID, owner, thời hạn hết hạn và phạm vi sử dụng.
6. Bảo vệ kênh truyền và quyền truy cập theo rủi ro.
7. Lưu bằng chứng thao tác ở mức tối thiểu, không lưu thêm một bản dump vào audit.

### Giai đoạn E — Kiểm thử theo phạm vi

- Chỉ chạy testcase được phê duyệt.
- Không tự tái sử dụng tập dữ liệu cho demo, nghiên cứu khác hoặc huấn luyện AI.
- Không bật logging chứa raw payload để “xem cho rõ” nếu chưa đánh giá.
- Không mở rộng người dùng hoặc môi trường đích tùy tiện.
- Dừng khi có dấu hiệu dữ liệu rời phạm vi, bị gửi ra live endpoint hoặc xuất hiện trong CI artifact ngoài kế hoạch.
- Ghi kết quả kỹ thuật bằng **thông tin đã giảm**, đủ để nhóm tái hiện lỗi trong tương lai bằng fixture.

### Giai đoạn F — Đóng, xóa và kiểm chứng

Sau khi hoàn tất hoặc hết hạn:

1. Dừng job, khóa đường truy cập và thu hồi quyền tạm.
2. Xóa tập dữ liệu khỏi môi trường kiểm thử theo cơ chế phù hợp.
3. Tìm và xử lý bản sao trong snapshot, object storage, container, local cache, tệp export, CI artifact và công cụ bên ngoài.
4. Kiểm tra việc xóa/giới hạn theo quy tắc backup và khôi phục; không tự hứa mọi bản sao lưu tức thì biến mất khi hệ thống có lịch vòng đời riêng phải được đánh giá.
5. Kiểm tra dữ liệu không được tự động tái tạo qua restore, pipeline refresh hoặc queue replay.
6. Lưu **bằng chứng xóa tối thiểu**: dataset ID, job reference, người xác nhận, thời điểm, phạm vi và ngoại lệ còn lại đã được duyệt.
7. Cập nhật ticket, đóng quyền và tạo fixture an toàn nếu đã hiểu nguyên nhân lỗi.

### 17.1. Nguyên tắc “trạng thái” thay cho lời hứa

| Trạng thái | Ý nghĩa | Điều chưa được nói |
| --- | --- | --- |
| REQUESTED | Có đề nghị nhưng chưa thẩm định | “Đã được phép dùng” |
| ALTERNATIVES_REVIEWED | Đã xem dữ liệu ít xâm lấn hơn | “Bắt buộc phải dùng thật” |
| LEGAL_AND_SECURITY_APPROVED | Điều kiện được thẩm định theo phạm vi | “Mọi bản sao đều được bảo vệ vĩnh viễn” |
| DATA_PREPARED | Tập dữ liệu được chuẩn bị/giảm theo thiết kế | “Đã nhập vào test” |
| TEST_ACTIVE | Có kiểm thử đang chạy | “Được dùng cho mục đích khác” |
| TEST_DONE | Testcase đã xong | “Dữ liệu đã xóa” |
| CLEANUP_IN_PROGRESS | Đang xử lý các bản sao | “Mọi dữ liệu đã biến mất” |
| CLEANUP_VERIFIED | Kiểm chứng theo phạm vi và chính sách | “Không còn hậu quả ở những nơi ngoài phạm vi xác minh” |
| CLOSED | Hồ sơ hoàn tất và có owner quản trị | “Không thể mở lại nếu phát hiện sai” |

## 18. Lưu giữ, xóa và chống tái xuất hiện

### 18.1. Dùng dữ liệu thật phải có thời hạn ngay từ đầu

Không nên ghi “xóa khi không cần nữa” mà không có mốc hoặc owner. Một hồ sơ ngoại lệ có thể quy định:

- Thời điểm bắt đầu dùng.
- Thời điểm kết thúc dự kiến.
- Thời hạn tối đa trước khi cần xem xét lại.
- Khi nào tự khóa quyền hoặc dừng test.
- Khi nào xóa hoặc chuyển sang quy trình lưu được phê duyệt.
- Ai chịu trách nhiệm kiểm chứng.

**Không có một con số ngày chung** hợp lệ cho mọi dữ liệu. Thời hạn phải phù hợp mục đích, nghĩa vụ và tình huống thật.

### 18.2. Những bản sao cần đưa vào kế hoạch

| Vị trí | Cách dữ liệu có thể còn | Câu hỏi cần kiểm chứng |
| --- | --- | --- |
| Database test | Bảng, index, snapshot | Đã xóa bộ dữ liệu/instance đúng phạm vi chưa? |
| Object storage | File dump/CSV/parquet/ảnh | Có bản sao hoặc versioning không? |
| VM/container | Disk image, volume, build layer | Image/volume tạm có bị giữ lại không? |
| Local machine | Downloads, thư mục dự án, cache | Có đồng bộ cloud hoặc backup cá nhân không? |
| CI/CD | Artifact, runner cache, log | TTL và quyền tải như thế nào? |
| Issue tracker | Tệp đính kèm, screenshot, comment | Có ảnh/data cần che và xử lý không? |
| Observability | Trace/request body, exception | Có dữ liệu nhận diện và retention riêng không? |
| Vendor | Tệp debug, sandbox, dịch vụ hỗ trợ | Có xác nhận xử lý và nghĩa vụ tiếp theo không? |
| Backup | Bản lưu theo chu kỳ | Có kiểm soát sử dụng, khôi phục và hạn lưu không? |
| Event/queue | Message, dead-letter, replay | Có thể ghi lại dữ liệu sau khi xóa không? |

### 18.3. Backup và nghĩa vụ lưu khác bản sao dùng hằng ngày

Không có quy tắc chung rằng mọi backup phải được xóa tức thì hoặc có thể giữ vô hạn. Cần xác định **mục đích, điều kiện pháp lý, khả năng truy cập, lịch vòng đời, cơ chế phục hồi và tác động đến yêu cầu quyền**. Nếu có ngoại lệ giữ một bản sao theo nghĩa vụ, phạm vi sử dụng phải được giới hạn đúng mục đích.

### 18.4. Ngăn dữ liệu trở lại sau khi xóa

Một pipeline staging định kỳ khôi phục snapshot production cũ có thể **tự tái tạo dữ liệu** sau khi đã xóa. Cần xem:

- Tác vụ cron và data refresh.
- Dead-letter queue và retry.
- Tệp nguồn ở object storage.
- Snapshot làm mẫu cho môi trường mới.
- Cache/CDN và search index.
- Chức năng restore/clone môi trường.
- Vendor có giữ bản cache riêng không.

Kiểm thử cleanup phải bao gồm **một lần khôi phục giả lập hoặc replay được kiểm soát**, không chỉ lệnh DELETE ở database.

### 18.5. Không biến bằng chứng xóa thành bản sao mới

Không nên đính kèm toàn bộ dữ liệu trước và sau khi xóa để “chứng minh”. Thường có thể dùng mã tập dữ liệu, checksum của artifact khi phù hợp, job ID, số lượng/tình trạng bản ghi và xác nhận có phân quyền. Nếu checksum có khả năng liên kết dữ liệu nhạy cảm, cũng cần bảo vệ và đánh giá phạm vi.

## 19. CI/CD, test automation và logging

### 19.1. Runner là một môi trường xử lý dữ liệu

Khi unit/integration/e2e test sử dụng dữ liệu thật, CI runner có thể:

- Lưu workspace và cache sau khi job kết thúc.
- Ghi console output và exception chứa dữ liệu.
- Tạo artifact tải được cho cả dự án.
- Quay video màn hình và network trace.
- Truyền log tới nhà cung cấp CI bên ngoài.
- Có secret hoặc token để truy cập production.

Do đó không mặc định CI là “chỉ chạy code, không có dữ liệu”.

### 19.2. Mặc định dùng fixture trong pipeline

Một pipeline tốt nên:

- Tạo dữ liệu giả trước mỗi lần test bằng seed cố định khi cần.
- Chạy test trên database tạm riêng với dữ liệu được tạo trong job.
- Không truy cập production để lấy bản ghi.
- Chặn host/credential production và dịch vụ live ngoài phạm vi.
- Hạn chế screenshot/trace hoặc dùng giao diện không chứa dữ liệu thật.
- Xóa workspace/artifact tạm theo cấu hình đã kiểm tra.
- Có test phân quyền và xử lý mục đích/quyền bằng fixture.

### 19.3. Phát hiện dữ liệu production bị đưa nhầm

Có thể thiết kế kiểm tra:

1. Tập dữ liệu phải có **manifest/provenance** với loại dữ liệu và owner.
2. Nếu manifest chỉ ra có dữ liệu cá nhân thật, job phải dừng trừ khi đi qua ngoại lệ được duyệt đúng phạm vi.
3. Kiểm tra các mẫu dữ liệu không được phép ở artifact/log bằng biện pháp phù hợp, tránh sao chép nội dung nhạy cảm mới vào công cụ quét ngoài.
4. Kiểm tra nguồn database connection và endpoint egress.
5. Theo dõi và báo cáo thao tác nhập dữ liệu lớn vào môi trường non-prod.

**Lưu ý:** Quét theo regex chỉ là tín hiệu; không thể phát hiện đầy đủ dữ liệu cá nhân hoặc chứng minh dữ liệu không còn nhận diện được. Manifest có thể bị khai sai; kiểm soát phải có **nguồn đáng tin cậy và phân quyền**, không chỉ một file tự khai.

### 19.4. Nguy cơ từ screenshot và report

Đặc biệt khi test thất bại, framework có thể lưu:

- Screenshot vùng chứa hồ sơ.
- HAR/network response.
- DOM snapshot.
- Video phiên.
- Console log và trace.

Nếu đã có ngoại lệ dữ liệu thật, cần xem **từng loại artifact**, người có quyền tải, nơi lưu, thời hạn và phương án làm sạch. Cách an toàn hơn vẫn là **dùng fixture** để test UI.

### 19.5. Không đưa dữ liệu thật vào Git

Git history có thể lưu giá trị cũ dù một commit sau đã xóa file. Nếu phát hiện dump có PII trong repository, cần báo đúng quy trình bảo mật/quyền riêng tư, ngăn truy cập, đánh giá việc dữ liệu đã được clone/đẩy lên dịch vụ ngoài và thực hiện xử lý phù hợp. Chỉ sửa file ở commit mới **không chứng minh dữ liệu đã biến mất khỏi lịch sử hoặc các clone**.

## 20. Nhà thầu, nhà cung cấp và công cụ AI

### 20.1. Một nhà thầu QA có thể trở thành người nhận dữ liệu mới

Khi nhà thầu hoặc vendor được cấp quyền xem staging có dữ liệu khách thật, tổ chức phải đánh giá:

- Họ đang đóng vai gì trong hoạt động xử lý?
- Hợp đồng, chỉ dẫn và điều kiện truy cập tương ứng là gì?
- Họ có được tải/export, quay video, lưu tệp cục bộ không?
- Có nhà xử lý phụ hoặc công cụ test bên ngoài nào?
- Vùng/lãnh thổ truy cập có nghĩa vụ riêng không?
- Dữ liệu và quyền sẽ được thu hồi khi nào?
- Quy trình incident và thông báo giữa các bên thế nào?

Không vì vendor đã ký NDA mà tự cho phép truy cập mọi loại dữ liệu; NDA là **một biện pháp hợp đồng**, không thay tính cần thiết, điều kiện xử lý hay kiểm soát thực tế.

### 20.2. Sandbox của vendor chưa chắc là vùng kín

Một nhà cung cấp có thể gọi dịch vụ “sandbox” nhưng:

- Log payload để debug.
- Cho nhiều nhân viên hỗ trợ truy cập.
- Lưu dữ liệu lâu hơn môi trường test.
- Tự động chuyển dữ liệu sang khu vực xử lý khác.
- Dùng dữ liệu nhằm cải thiện dịch vụ riêng.

Cần kiểm tra tài liệu, hợp đồng và hành vi kỹ thuật, không chỉ tin tên sản phẩm.

### 20.3. Công cụ AI để tìm lỗi

Việc dán stack trace có chứa email, nội dung chat hoặc dữ liệu sức khỏe vào công cụ AI bên ngoài có thể tạo **một hoạt động chia sẻ mới**. Trước khi dùng AI:

- Xác định công cụ có được phê duyệt và phạm vi dữ liệu cho phép không.
- Ưu tiên tạo stack trace với dữ liệu giả hoặc cắt bỏ payload.
- Xem thông tin được gửi, lưu, dùng huấn luyện hoặc chuyển cho bên nào.
- Không dùng mô hình sinh nội dung để quyết định một dữ liệu đã vô danh mà không có đánh giá phù hợp.
- Có cách khắc phục khi phát hiện dữ liệu thật đã được gửi nhầm.

### 20.4. Công cụ analytics trong test

Một app staging có thể phát sự kiện thật vào tài khoản analytics production, làm lẫn báo cáo và tiết lộ ID/thuộc tính test chứa PII. Cần tách project, key, endpoint và kiểm soát outbound; ưu tiên mock hoặc tắt những luồng không cần.

### 20.5. Vendor không thể xác nhận đã xóa

Nếu tệp debug đã được đưa lên vendor và họ chưa có bằng chứng xóa, không tuyên bố rằng mọi bản sao đã biến mất. Phải quản lý trạng thái, hợp đồng, khả năng thu hồi và rủi ro còn lại theo quy trình; người có thẩm quyền đánh giá nghĩa vụ tiếp theo.

## 21. Một ví dụ xuyên suốt: lỗi import hóa đơn cũ

### 21.1. Tình huống

Một hệ thống hóa đơn có bản ghi từ phiên bản cũ. Sau khi nâng cấp, một số hóa đơn hiển thị sai vì trường **taxAmount** từng được lưu dưới nhiều kiểu và có dòng thiếu thuộc tính **currency**. Nhóm QA đề nghị chụp toàn bộ production database để tìm lỗi.

### 21.2. Đánh giá nhu cầu thực tế

Đặc tính gây lỗi có thể là:

- Giá trị thuế được biểu diễn bằng số thực hoặc chuỗi theo phiên bản.
- Ký hiệu tiền tệ không có.
- Dấu phân cách thập phân bị nhập theo vùng.
- Một hoặc nhiều dòng chi tiết bị thiếu.
- Lịch sử migration đã áp dụng không đồng nhất.

**Không thấy lý do kỹ thuật cần tên khách, địa chỉ nhà, số tài khoản, nội dung ghi chú hoặc lịch sử dịch vụ khác** để kiểm thử parser hóa đơn.

### 21.3. Phương án tốt hơn

1. Từ tài liệu schema/migration, xây fixture cho các phiên bản dữ liệu.
2. Tạo các bản ghi thử có số và trạng thái gây lỗi.
3. Chạy unit test parser và integration test DB với fixture.
4. Nếu không tái hiện, tìm **các đặc tính thống kê** hoặc kiểm thử read-only được phép trong vùng production để thu kết quả kỹ thuật tối thiểu.
5. Chỉ cân nhắc tập thật nhỏ theo quy trình ngoại lệ nếu đã chứng minh những phương án trên không đủ.
6. Sau khi tìm nguyên nhân, viết lại thành fixture giả để hồi quy lâu dài.

### 21.4. Lời kết luận không phù hợp

> “Chúng tôi cần bản sao dữ liệu đầy đủ vì parser làm việc với hóa đơn thật.”

Lời này không tách **đặc tính cấu trúc của dữ liệu** khỏi **danh tính và nội dung riêng tư của khách hàng**.

### 21.5. Lời đề nghị tốt hơn

> “Cần kiểm thử tương thích dữ liệu hóa đơn phiên bản cũ, tập trung các trường tiền tệ/thuế và trạng thái migration. Đội đã tạo fixture cho [nhóm lỗi] nhưng chưa mô phỏng được [đặc tính cụ thể]. Đề nghị thẩm định phương án lấy chỉ báo cấu trúc trong vùng được phép, không xuất định danh khách, nhằm tạo fixture tương đương. Nếu vẫn cần bản ghi thật, sẽ mở đề nghị riêng với phạm vi, điều kiện và kiểm soát được phê duyệt trước.”

Kết quả dài hạn là **bộ regression test từ dữ liệu giả**, không phải một bản dump production trở thành tài sản vĩnh viễn của QA.

## 22. Mẫu YAML: đề nghị dùng dữ liệu thật có kiểm soát

Hồ sơ sau là **ví dụ giả định để minh họa cấu trúc phê duyệt**, không phải quyết định pháp lý thật. Các trường còn **pending** có nghĩa **chưa được phép trích xuất hoặc sử dụng dữ liệu**.

~~~yaml
request_id: "TEST-DATA-EXAMPLE-005"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
chapter: "Sử dụng dữ liệu nội bộ"
topic: "Dùng dữ liệu thật trong môi trường kiểm thử"
ticket_reference: "BUG-EXAMPLE-INVOICE-PARSER"
purpose:
  objective: "Tái hiện lỗi parser hóa đơn phiên bản cũ"
  exact_failure: "Lỗi khi thiếu currency và taxAmount ở dạng chuỗi"
  prohibited_reuses:
    - "Demo bán hàng"
    - "Huấn luyện AI hoặc analytics độc lập"
    - "Kiểm thử tính năng khác ngoài phạm vi đã thẩm định"
alternatives:
  fixture:
    status: "attempted"
    limitation: "Chưa mô phỏng được một trường hợp migration cụ thể"
  synthetic_data:
    status: "proposed"
  controlled_in_place_test:
    status: "under_review"
source:
  environment: "production"
  system_reference: "invoice-service"
  raw_personal_data_export: "not_authorized"
data_scope:
  fields_proposed:
    - "legacy_invoice_version"
    - "tax_amount_data_type"
    - "currency_presence_flag"
  excluded:
    - "customer_name"
    - "email"
    - "phone"
    - "shipping_address"
    - "payment_instrument"
    - "support_messages"
  max_records: null
  time_window: "Phải xác định cho đề nghị thật"
data_classification:
  contains_personal_data: "pending_assessment"
  sensitive_categories: "pending_assessment"
  reidentification_risk: "pending_assessment"
governance:
  processing_purpose_review: "pending"
  applicable_law_review: "pending"
  necessity_and_proportionality: "pending"
  affected_rights_review: "pending"
  pia_dpia_screening: "pending"
  authorized_decision: "not_approved"
target_environment:
  reference: "quarantined-test-project"
  owner: "test-platform-owner"
  permitted_accounts: []
  dedicated_credentials: true
  production_write_access: false
  outbound_network_policy: "deny_by_default"
  live_email_sms_payment: "disabled_and_verified"
  ci_artifact_policy: "no_raw_personal_data"
lifecycle:
  valid_from: null
  expires_at: null
  deletion_method: "must_be_defined_before_approval"
  copies_to_verify:
    - "test_storage"
    - "temporary_exports"
    - "runner_artifacts"
    - "monitoring_logs"
    - "backups_under_applicable_policy"
  cleanup_verified_at: null
evidence:
  review_references: []
  transformation_test: "pending"
  environment_control_test: "pending"
  final_cleanup_reference: null
status: "requested_not_authorized"
~~~

### 22.1. Vì sao mẫu không chứa bản ghi khách hàng?

Hồ sơ phê duyệt không cần giữ dump hay tên người dùng. Nó cần **mã nguồn, loại trường, phạm vi và bằng chứng** để người có thẩm quyền đánh giá. Nếu cần xem mẫu lỗi, ưu tiên một ví dụ giả đã loại yếu tố nhận diện.

### 22.2. Vì sao dữ liệu được đề nghị vẫn cần đánh giá?

Ba trường **legacy_invoice_version**, **tax_amount_data_type** và **currency_presence_flag** có vẻ là đặc tính kỹ thuật. Tuy nhiên khi gắn với một bản ghi duy nhất hoặc mã ID nhận diện, chúng vẫn có thể thuộc dữ liệu cá nhân trong bối cảnh cụ thể. Không mặc định “metadata = phi cá nhân”.

### 22.3. Điều kiện phê duyệt phải có hiệu lực kỹ thuật

Một quyết định trong hệ thống quản trị nên được liên kết với:

- Dataset ID và môi trường đích cụ thể.
- Danh sách người/nhóm có quyền, hết hạn tự động.
- Quy tắc import, schema và số lượng giới hạn.
- Lệnh chặn đường ra và dịch vụ live.
- Job dọn dẹp và cơ chế xác nhận.
- Phát hiện khi đối tượng hoặc phạm vi sử dụng thay đổi.

**Một file YAML có trường authorized_decision: approved không tự chứng minh nó được phê duyệt.** Hệ thống thật cần nguồn quyết định đáng tin cậy, chữ ký hoặc cơ chế kiểm soát quyền phù hợp và audit không tùy ý sửa.

## 23. Ví dụ TypeScript: tạo fixture giả, không đọc production

Đoạn mã sau tạo dữ liệu đơn hàng **hoàn toàn giả lập** từ một seed cố định để test hồi quy; nó không đọc database, không xử lý dữ liệu khách thật và không gửi email. Đây là ví dụ giáo dục, không phải trình sinh dữ liệu tổng hợp bảo đảm tính đại diện cho mọi nghiệp vụ.

~~~ts
type TestUser = {
  id: string;
  displayName: string;
  email: string;
};

type TestInvoice = {
  invoiceId: string;
  userId: string;
  status: "draft" | "paid" | "refunded" | "cancelled";
  currency?: "VND" | "USD";
  taxAmount: number | string;
  legacyVersion: 1 | 2;
};

type TestFixture = {
  users: TestUser[];
  invoices: TestInvoice[];
};

function seededRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 4294967296;
  };
}

function createFakeInvoiceFixture(
  seed: number,
  userCount: number
): TestFixture {
  if (!Number.isInteger(userCount) || userCount < 1 || userCount > 10000) {
    throw new Error("userCount nằm ngoài phạm vi demo cho phép");
  }

  const next = seededRandom(seed);
  const users: TestUser[] = [];
  const invoices: TestInvoice[] = [];

  for (let i = 1; i <= userCount; i++) {
    const id = "fake-user-" + i.toString().padStart(4, "0");
    users.push({
      id,
      displayName: "Người học thử " + i,
      email: "learner-" + i + "@example.invalid"
    });

    const count = 1 + Math.floor(next() * 4);
    for (let order = 0; order < count; order++) {
      const legacyVersion: 1 | 2 = next() < 0.35 ? 1 : 2;
      const statusChoices: TestInvoice["status"][] = [
        "draft", "paid", "refunded", "cancelled"
      ];
      const status = statusChoices[Math.floor(next() * 4)];
      const taxAmount = 5000 + Math.floor(next() * 50000);

      const invoice: TestInvoice = {
        invoiceId: "fake-invoice-" + i + "-" + order,
        userId: id,
        status,
        taxAmount: legacyVersion === 1
          ? String(taxAmount)       // Dữ liệu cũ dạng chuỗi
          : taxAmount,              // Dữ liệu mới dạng số
        legacyVersion
      };

      // Edge case: bản ghi cũ không có currency.
      if (!(legacyVersion === 1 && order === 0)) {
        invoice.currency = next() < 0.8 ? "VND" : "USD";
      }
      invoices.push(invoice);
    }
  }
  return { users, invoices };
}

const example = createFakeInvoiceFixture(42, 3);

// Mọi ID/email đều giả; domain example.invalid không nhận mail thật.
// Không copy ID, địa chỉ, tài liệu hoặc nội dung chat từ production
// vào fixture này; không gọi API/live provider trong test.
void example;
~~~

### 23.1. Vì sao dùng seed?

Seed giúp những lần chạy với cùng phiên bản bộ sinh tạo **cùng dữ liệu thử**, hỗ trợ so sánh trước/sau sửa lỗi. Không cần dùng một bản ghi thật để tái hiện ca migration, null field hoặc quan hệ một-nhiều.

### 23.2. Vì sao email dùng example.invalid?

Đây là miền ví dụ không dùng để gửi email thật. Tránh tạo ngẫu nhiên địa chỉ có thể thuộc một người dùng thật. Trong hệ thống chạy test email, nên dùng **sinkhole hoặc sandbox provider** thay vì kết nối gửi thư đến Internet.

### 23.3. Những bài test có thể viết tiếp

- Parser xử lý **taxAmount** dạng chuỗi và số.
- Thiếu **currency** có hành vi được định nghĩa.
- User không được đọc hóa đơn của user khác.
- Dữ liệu đã hủy/hoàn tiền không bị tính doanh thu hai lần.
- Export dữ liệu chỉ chứa bản ghi trong phạm vi tài khoản được xác minh.
- Khi đóng tài khoản giả, những dữ liệu thuộc test được xóa/giới hạn đúng trạng thái.

Để thử một bản ghi sai định dạng thực tế, hãy **mô tả đặc tính gây lỗi** và tạo fixture tương ứng thay vì dán dữ liệu production vào mã nguồn.

### 23.4. Giới hạn của ví dụ

Bộ sinh này không mô phỏng mọi phân bố thống kê thật, không đánh giá công bằng của AI và không tạo dữ liệu để thử những dịch vụ yêu cầu số định danh/điện thoại hợp lệ. Với những trường hợp đó, dùng bộ sinh chuyên biệt đã đánh giá, sandbox do provider cấp hoặc quy trình giới hạn dữ liệu phù hợp. Không thay bằng một số định danh ngẫu nhiên có thể trùng người thật.

## 24. Cổng kiểm soát kỹ thuật trước khi import dữ liệu

Một tổ chức có thể tích hợp policy-as-code để **phát hiện hoặc chặn** việc nhập dữ liệu vào non-production ngoài phạm vi. Tuy nhiên không nên xem code kiểm tra vài trường metadata là biện pháp thay thế cho IAM, network policy và thẩm định thực chất.

### 24.1. Kiểm tra manifest thay vì đọc tập dữ liệu thô trong CI

Một bộ kiểm tra đơn giản có thể đọc metadata từ nguồn đáng tin cậy:

- Dataset đã được phân loại chưa?
- Dữ liệu từ production hay được tạo bằng fixture?
- Có chứa dữ liệu cá nhân nhận diện hoặc bút danh không?
- Có quyết định ngoại lệ được phê duyệt đúng dataset/môi trường/hạn không?
- Endpoint đích có nằm trong whitelist được phê duyệt không?
- Có job cleanup được gắn với tập dữ liệu không?

Việc kiểm tra nên chạy **trước thao tác import**, không đợi dữ liệu đã đến staging mới phát hiện.

### 24.2. Ví dụ TypeScript: không cho manifest rủi ro cao đi tiếp

Code này mô phỏng một cổng chính sách nhỏ. Trong thực tế, **approvalRecord phải đến từ hệ thống quản trị có xác thực, bất biến theo quyền và không thể do chính người import tự tạo**.

~~~ts
type DataOrigin = "fixture" | "synthetic" | "production_derived";
type DataClass = "non_personal" | "personal" | "unknown";

type DatasetManifest = {
  datasetId: string;
  origin: DataOrigin;
  classification: DataClass;
  targetEnvironment: string;
  containsLiveCredentials: boolean;
  cleanupPlanReference?: string;
};

type TrustedApproval = {
  datasetId: string;
  targetEnvironment: string;
  expiresAtEpochMs: number;
  approvedByTrustedWorkflow: boolean;
};

function canImportToTest(
  manifest: DatasetManifest,
  approval: TrustedApproval | null,
  nowEpochMs: number
): { allowed: boolean; reason: string } {
  if (manifest.containsLiveCredentials) {
    return { allowed: false, reason: "Có credential live" };
  }

  if (!manifest.datasetId || !manifest.targetEnvironment) {
    return { allowed: false, reason: "Thiếu metadata bắt buộc" };
  }

  if (manifest.classification === "unknown") {
    return { allowed: false, reason: "Chưa phân loại dữ liệu" };
  }

  // Đây chỉ là cổng minh họa: dữ liệu fixture/synthetic
  // vẫn phải được kiểm tra về nguồn và nguy cơ tái nhận diện.
  if (
    manifest.origin !== "production_derived" &&
    manifest.classification === "non_personal"
  ) {
    return { allowed: true, reason: "Ứng viên dữ liệu không cá nhân" };
  }

  if (!approval?.approvedByTrustedWorkflow) {
    return { allowed: false, reason: "Chưa có phê duyệt tin cậy" };
  }
  if (
    approval.datasetId !== manifest.datasetId ||
    approval.targetEnvironment !== manifest.targetEnvironment
  ) {
    return { allowed: false, reason: "Phạm vi phê duyệt không khớp" };
  }
  if (approval.expiresAtEpochMs <= nowEpochMs) {
    return { allowed: false, reason: "Phê duyệt đã hết hạn" };
  }
  if (!manifest.cleanupPlanReference) {
    return { allowed: false, reason: "Chưa có kế hoạch cleanup" };
  }
  return { allowed: true, reason: "Đạt cổng metadata minh họa" };
}

// Không gửi dataset thật chỉ vì hàm trả allowed: true.
// Hệ thống thật phải xác minh approval ở backend, policy mạng,
// phân quyền, nội dung đã được giảm và các nghĩa vụ xử lý.
~~~

### 24.3. Không dùng mã kiểm tra để “tự hợp pháp hóa” dữ liệu

Biến **approvedByTrustedWorkflow: true** có thể bị giả mạo nếu đến từ input không tin cậy. Trong hệ thống thật cần xác minh nguồn, quyền, phạm vi và dấu vết quyết định. Một code gate phải đi cùng:

- Chính sách cấm/trích xuất ở nguồn.
- Phân quyền dataset/target ở hạ tầng.
- Kiểm soát mạng và credential.
- Quét hoặc phân loại dữ liệu khi phù hợp, với quyền và nơi xử lý được kiểm soát.
- Quy trình phê duyệt có thẩm quyền.
- Giám sát nhập và cleanup.

### 24.4. Test cổng chính sách

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Fixture do nhóm tạo, không chứa dữ liệu cá nhân | Cho chạy theo chính sách môi trường |
| Dataset chưa phân loại | Chặn, yêu cầu phân loại |
| Dump production không có phê duyệt | Chặn |
| Approval có dataset ID khác | Chặn |
| Approval đúng dataset nhưng khác môi trường | Chặn |
| Approval đã hết hạn | Chặn |
| Có credential production trong gói | Chặn và báo quy trình bảo mật |
| Có dữ liệu bút danh nhưng được tự dán nhãn non_personal | Không dựa duy nhất vào nhãn; cần kiểm chứng độc lập |
| Được duyệt nhưng không có cleanup | Chặn tới khi có kế hoạch |
| Có approval và cleanup, nhưng vẫn còn kết nối email live | Phải chặn ở kiểm soát hạ tầng/egress riêng |

**Không có một hàm TypeScript đơn giản nào tự chứng minh dữ liệu đã ẩn danh, đã có cơ sở hợp lệ hoặc sẽ được xóa.** Mã nhằm minh họa cách ràng buộc workflow vào các điểm thực thi.

## 25. Sơ đồ luồng dữ liệu và các điểm tạo bản sao

~~~mermaid
flowchart LR
    A[(Production data)] --> B[Đánh giá nhu cầu và điều kiện]
    B --> C{Có thể dùng fixture/synthetic?}
    C -- Có --> D[Tạo fixture không chứa dữ liệu cá nhân thật]
    C -- Không --> E[Review ngoại lệ và phê duyệt]
    E --> F[Trích lọc/biến đổi trong vùng được phép]
    D --> G[(Isolated test environment)]
    F --> G
    G --> H[Test execution]
    H --> I[CI artifacts và screenshots]
    H --> J[Logs và monitoring]
    G --> K[Snapshot và backup]
    H --> L[Vendor và external tools nếu có]
    I --> M[Cleanup và kiểm chứng]
    J --> M
    K --> M
    L --> M
    G --> M
~~~

Sơ đồ cố tình hiển thị **những vị trí có bản sao phát sinh từ test**, không chỉ database đích. Các đường từ production vào nhánh ngoại lệ phải có kiểm soát và điều kiện được phê duyệt; nếu không có đủ căn cứ thì quy trình dừng tại bước đánh giá.

### 25.1. Sơ đồ trạng thái một bộ dữ liệu thử

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> SafeFixture: Đủ bằng dữ liệu giả
    Proposed --> ExpertReview: Đề nghị dùng dữ liệu thật
    ExpertReview --> Rejected: Không đáp ứng điều kiện
    ExpertReview --> Approved: Được duyệt có giới hạn
    Approved --> Prepared: Trích lọc/biến đổi được phép
    SafeFixture --> Testing
    Prepared --> Testing
    Testing --> Cleanup: Hoàn tất hoặc hết hạn
    Cleanup --> Verified: Đã đối soát bản sao theo phạm vi
    Verified --> Closed
    Rejected --> [*]
    Closed --> [*]
~~~

Một trường hợp còn bản sao phải xử lý tiếp **không nên được đánh dấu Verified** chỉ vì test job đã hoàn tất. Quy trình cần hỗ trợ trạng thái lỗi, ngoại lệ retention và điều tra sự cố trong hệ thống vận hành thật.

## 26. Khi phát hiện dữ liệu thật ở test ngoài quy trình

### 26.1. Đây là tín hiệu cần đánh giá, không chỉ lỗi vệ sinh dữ liệu

Một kỹ sư thấy email thật trong staging, QA phát hiện số tài khoản thật trong screenshot hoặc Security nhận cảnh báo bản dump được đưa lên bucket không đúng quyền. Có thể chưa đủ bằng chứng để kết luận đã có truy cập trái phép, nhưng **không nên coi đây là lỗi test thông thường rồi tự xóa mọi dấu vết**.

Việc cần làm là **phát hiện – khoanh vùng – đánh giá – xử lý – thông tin theo nghĩa vụ – ngăn tái diễn**, với đầu mối được chỉ định.

### 26.2. Những bước đầu cho người phát hiện

1. Ghi **mã môi trường/dataset, thời điểm, kênh phát hiện và biểu hiện** ở mức tối thiểu.
2. Không sao chép thêm ảnh/tệp chứa PII để gửi qua nhiều chat.
3. Báo Security/Privacy/Operations qua kênh sự cố theo mức độ và quy trình.
4. Không tự truy cập thêm hồ sơ để “kiểm tra xem có những ai”.
5. Không xóa toàn bộ log có thể cần điều tra; phối hợp bảo toàn bằng chứng một cách an toàn.
6. Nếu có nguy cơ gửi ra ngoài tiếp diễn, thông báo người có quyền khoanh vùng hoặc làm theo runbook đã được ủy quyền.
7. Không tuyên bố “không ai xem” khi chưa kiểm chứng quyền, access log và đường ra.

### 26.3. Operations và Security cần xác định gì?

| Câu hỏi | Nguồn xác minh có thể có |
| --- | --- |
| Tập dữ liệu bắt nguồn từ đâu? | Job export, dataset manifest, storage/version |
| Nó chứa những nhóm trường nào? | Schema và phép kiểm tra được kiểm soát, không copy rộng |
| Những môi trường hoặc bản sao nào nhận dữ liệu? | Network, storage, CI, queue và vendor records |
| Ai đã có quyền truy cập? | IAM, session, access log và quyền nhóm |
| Dữ liệu có bị tải/chia sẻ tiếp không? | Audit truy cập, egress, log bên nhận khi khả thi |
| Dữ liệu đã gửi thông báo hoặc giao dịch thật chưa? | Email/SMS/payment/webhook log theo quyền |
| Có nguy cơ tiếp diễn hoặc tái tạo không? | Snapshot restore, cron job, CI artifact, backup |
| Có cần thông báo/ứng phó pháp lý không? | Đầu mối Privacy/Legal căn cứ luật và kết quả điều tra |

### 26.4. Tạm dừng và giảm tác hại

Biện pháp có thể gồm thu hồi link, khóa quyền, ngăn outbound, dừng job import, cô lập môi trường, giảm khả năng đọc hoặc xóa bản sao sau khi đã bảo toàn chứng cứ cần thiết. Quyết định phải cân bằng **khắc phục khẩn cấp, an toàn hệ thống và bảo toàn dấu vết**, theo phân quyền và tình huống thật.

### 26.5. Đánh giá nghĩa vụ thông báo

Không có một thời hạn thông báo chung cho mọi sự cố, tổ chức hoặc quốc gia. Đầu mối có thẩm quyền phải đánh giá **loại dữ liệu, hoạt động, khả năng truy cập, hậu quả, luật áp dụng và các nghĩa vụ đối với cá nhân/cơ quan/khách hàng**. Không tự suy một hạn cố định chỉ vì từng học một hệ thống luật khác.

### 26.6. Sửa nguyên nhân thay vì chỉ xóa file

Nếu bug là một pipeline tự refresh staging từ production mỗi đêm, việc xóa bản dump hôm nay không giải quyết vấn đề. Cần khóa nguồn sao chép không được phép, thêm kiểm tra provenance/approval, sửa quyền, điều chỉnh pipeline và làm lại kiểm thử.

### 26.7. Hậu kiểm và bài học

Đóng sự cố khi có:

- Phạm vi ảnh hưởng và độ bất định đã được ghi nhận.
- Những bản sao được xử lý theo quyết định phù hợp.
- Quyền/cấu hình nguy hiểm đã được sửa.
- Nghĩa vụ thông báo đã được đánh giá và thực hiện nếu cần.
- Nguyên nhân và điều kiện phát hiện đã được kiểm tra.
- Runbook, training, fixture và pipeline đã cập nhật để giảm lặp lại.

## 27. Vai trò và trách nhiệm trong quản trị dữ liệu kiểm thử

### 27.1. Phân công gợi ý

| Vai trò | Trách nhiệm đối với test data |
| --- | --- |
| **Product/Business owner** | Xác định mục đích test, phạm vi nhu cầu và tác động đến dịch vụ |
| **Engineering** | Chứng minh đặc tính lỗi, tạo fixture, sửa chương trình và tránh sao chép không cần |
| **QA/Test engineer** | Thiết kế testcase và edge case, kiểm tra dữ liệu thử không chứa PII ngoài phạm vi |
| **Data owner/Data engineering** | Nguồn, lineage, trích lọc/biến đổi và giới hạn trường khi được phép |
| **Security** | IAM, network, secret, egress, monitoring và ứng phó sự cố |
| **Privacy/Legal** | Xem mục đích, cơ sở/điều kiện, quyền, bên nhận, retention và PIA/DPIA theo luật |
| **Operations/SRE** | Phân tách môi trường, vận hành quyền, cleanup, backup và xác minh |
| **Vendor/Procurement owner** | Điều phối hợp đồng và phạm vi nhà thầu/vendor |
| **Support** | Chuyển phản ánh về quyền hoặc dữ liệu thật xuất hiện ngoài môi trường, cung cấp thông tin đã duyệt |

Một cá nhân có thể kiêm nhiều vai trong nhóm nhỏ, nhưng vẫn cần biết **ai có thẩm quyền quyết định, ai thực thi và ai kiểm chứng**, đặc biệt với ngoại lệ dữ liệu thật.

### 27.2. Ma trận RACI minh họa

Trong bảng, R là người thực thi; A là người chịu trách nhiệm quyết định trong quy trình; C là người được tham vấn; I là người được thông tin. Ma trận không tự quyết định trách nhiệm pháp lý controller/processor hay thay điều kiện luật áp dụng.

| Hoạt động | Product/Owner | Eng/QA | Data/Ops | Security | Privacy/Legal |
| --- | --- | --- | --- | --- | --- |
| Xác định testcase và dữ liệu cần | **A** | **R** | C | I | C khi có dữ liệu cá nhân |
| Thiết kế fixture/synthetic | C | **A/R** | C | C | C theo rủi ro |
| Đánh giá điều kiện dùng dữ liệu cá nhân thật | C | C | C | C | **A/R** về thẩm định pháp lý theo quy chế |
| Duyệt phạm vi ngoại lệ nghiệp vụ | **A** theo thẩm quyền | R đưa bằng chứng | C | C | C/duyệt điều kiện nếu bắt buộc |
| Chuẩn bị/biến đổi tập dữ liệu được phép | I | C | **A/R** | C | C |
| Kiểm soát IAM/network/egress | I | C | **R** | **A** | C |
| Chạy testcase trong phạm vi | I | **A/R** | C | I | I |
| Thu hồi, xóa và đối soát bản sao | I | R dọn artifact test | **A/R** | C | C |
| Điều phối sự cố test data | I | R khi phát hiện | R khoanh vùng | **A** điều phối an ninh theo quy chế | C/đánh giá nghĩa vụ pháp lý |

Không nên gán duy nhất một người làm A cho **mọi** quyết định có bản chất khác nhau. Ví dụ người phê duyệt tính năng không tự thay thế ý kiến có thẩm quyền về căn cứ xử lý hoặc thông báo khi xảy ra sự cố.

### 27.3. Ranh giới của người có quyền export

Một DBA có thể có quyền truy vấn production vì nhiệm vụ vận hành. Điều đó không tự cho phép người đó gửi dữ liệu sang laptop của nhóm QA. Tương tự, nhà thầu được quyền test giao diện không tự có quyền xem hồ sơ khách thật.

### 27.4. Khi có bất đồng

Nếu Product muốn “dùng thật cho nhanh”, QA nói fixture chưa đủ, Security báo outbound chưa chặn và Privacy chưa xem điều kiện, cần ghi rõ:

- Testcase nào cấp thiết.
- Bằng chứng thiếu của từng phương án.
- Các rủi ro/điều kiện chưa hoàn tất.
- Quyết định tạm hoãn, giảm phạm vi hoặc thiết kế lại.
- Owner và mốc xác minh các điều kiện.

Không bật môi trường bằng một tin nhắn riêng nếu cổng phê duyệt chính thức chưa đạt.

## 28. Tám tình huống thực hành

### Tình huống A — Kỹ sư tải dump CRM về laptop cá nhân

Một kỹ sư cần kiểm tra lỗi tìm kiếm khách hàng, tải toàn bộ CRM gồm tên, số điện thoại, ghi chú và lịch sử mua hàng về laptop cá nhân. Máy có ổ đĩa được mã hóa, nên kỹ sư tin dữ liệu đã an toàn.

**Phân tích:** Mã hóa ổ đĩa giảm một số nguy cơ nếu mất máy, nhưng không giải quyết mục đích, tính cần thiết, quyền truy cập của ứng dụng khác, đồng bộ cloud cá nhân, retention và khả năng xóa bản sao. Hầu hết dữ liệu trong dump không cần để test tìm kiếm.

**Hướng xử lý:** Dừng sao chép thêm; nếu đã xảy ra ngoài quy trình thì báo đúng kênh; đánh giá phạm vi, bảo toàn bằng chứng cần thiết, thu hồi/xóa theo chỉ đạo và xây fixture tìm kiếm với Unicode, chuỗi dài, các trạng thái và quyền phù hợp.

**Bài học:** **Mã hóa không thay thế lý do được phép đưa dữ liệu thật sang môi trường khác.**

### Tình huống B — Staging gửi SMS thật cho khách

Một bản sao user table trong staging chứa điện thoại thật. Test đăng ký chạy qua SMS gateway production và gửi hàng trăm mã OTP đến người dùng.

**Phân tích:** Đây là tác dụng ngoài ý muốn của một cấu hình test, có thể gây phiền hà, làm người dùng nghi ngờ tài khoản bị xâm nhập và đưa dữ liệu qua nhà cung cấp ngoài phạm vi kiểm thử.

**Hướng xử lý:** Ngăn kết nối live, xác định phạm vi và sự kiện đã phát sinh, đánh giá nghĩa vụ và phản hồi, kiểm tra credential/endpoint, dùng số thử do provider cấp hoặc sinkhole phù hợp, tạo fixture giả và test chặn outbound.

**Bài học:** **Dữ liệu thật + credential live + automation test** có thể tạo tác động thực ngay cả khi không có hacker.

### Tình huống C — Bộ dữ liệu đã che tên nhưng còn vị trí chính xác

Nhóm analytics bỏ cột họ tên và email khỏi dữ liệu vị trí, rồi đưa tập dữ liệu vào môi trường thử với quyền mở rộng. Dữ liệu vẫn chứa tọa độ theo phút và ngày tháng trong nhiều tuần.

**Phân tích:** Chuỗi vị trí có thể mang tính đặc trưng và làm lộ nơi ở/nơi làm việc. Việc bỏ tên/email không tự đạt ẩn danh; dữ liệu có thể tái nhận diện qua kết hợp nguồn khác.

**Hướng xử lý:** Đánh giá rủi ro tái nhận diện trong bối cảnh, giảm độ chính xác hoặc dùng synthetic/aggregate khi phù hợp, giới hạn quyền, thời hạn và kiểm tra điều kiện xử lý trước khi coi đó là dữ liệu không cá nhân.

**Bài học:** **Khử định danh một phần không tương đương ẩn danh thực chất.**

### Tình huống D — Bộ sinh synthetic ghi nhớ hồ sơ sức khỏe hiếm

Nhóm khoa học dữ liệu huấn luyện mô hình sinh tập test trên số lượng nhỏ bản ghi sức khỏe. Kết quả gần như sao chép nguyên văn một vài mô tả trường hợp hiếm, dù mã bệnh nhân đã được đổi.

**Phân tích:** Kết quả synthetic có thể tiết lộ thông tin nguồn qua việc ghi nhớ; bản chất dữ liệu sức khỏe và tính hiếm làm hậu quả tiềm tàng nghiêm trọng.

**Hướng xử lý:** Tạm dừng chia sẻ tập đã tạo, đánh giá nguồn/đích, kiểm thử trùng và nguy cơ nhận diện, điều chỉnh phương pháp sinh hoặc dùng fixture do chuyên gia xây dựng mà không sao chép hồ sơ. Việc dùng dữ liệu thật trong bước huấn luyện cũng phải được xem theo điều kiện xử lý áp dụng.

**Bài học:** **“Sinh bằng mô hình” không tự chứng minh dữ liệu vô danh.**

### Tình huống E — Screenshot lỗi trong issue tracker bên ngoài

Test UI dùng tài khoản khách thật. Khi thất bại, framework tự tạo screenshot hiển thị địa chỉ và lịch sử giao dịch rồi gắn vào issue tracker của nhà cung cấp với nhiều người ngoài dự án có quyền xem.

**Phân tích:** Bản sao dữ liệu đã rời test database qua artifact, tạo thêm bên nhận và hạn lưu có thể dài. Không đủ chỉ xóa bản ghi test sau khi sửa lỗi.

**Hướng xử lý:** Báo đúng kênh, giới hạn quyền/thu hồi tệp theo quy trình, xem lịch sử tải và bản sao, thay UI test bằng fixture, bảo vệ artifact, cấu hình screenshot và kiểm tra vendor.

**Bài học:** **Đường rò dữ liệu test thường nằm ở log/ảnh/tệp tự động, không chỉ database.**

### Tình huống F — Đo tải hệ thống bằng 1 triệu bản ghi thật

Đội performance đề nghị sao chép một triệu bản ghi thanh toán vì cần “dữ liệu lớn và có phân bố thực”. Họ không cần hiển thị tên người dùng, nhưng muốn giữ nguyên cả email, địa chỉ và số tài khoản trong database test.

**Phân tích:** Mục tiêu là khối lượng, phân bố và quan hệ, không nhất thiết cần danh tính. Có thể sinh dữ liệu mô phỏng kích thước, mức thiếu, cardinality, lịch sử trạng thái và quan hệ từ thống kê phù hợp.

**Hướng xử lý:** Thiết kế bộ sinh synthetic hiệu năng, đo các chỉ số tương quan cần thiết, kiểm tra nguy cơ suy luận từ thống kê nhỏ và dùng storage/test network được kiểm soát. Chỉ đánh giá dữ liệu thật nếu có một đặc tính không thể mô phỏng đã được chứng minh.

**Bài học:** **Kiểm thử quy mô lớn không đồng nghĩa phải có nhiều hồ sơ cá nhân thật.**

### Tình huống G — Dữ liệu nhân viên dùng để UAT hệ thống nhân sự

Một nhóm UAT dùng hồ sơ lương, đánh giá năng lực và thời gian nghỉ của nhân viên thật trong hệ thống HR mới. Người tham gia UAT gồm quản lý từ nhiều bộ phận không có nhu cầu xem thông tin của nhau.

**Phân tích:** Quan hệ lao động, dữ liệu nhạy cảm theo bối cảnh, tác động danh tiếng/tài chính và quyền truy cập rộng tạo rủi ro cao. “Đây đều là nhân viên nội bộ” không tự là căn cứ dùng hồ sơ lương thật.

**Hướng xử lý:** Ưu tiên hồ sơ giả theo vai trò và trường hợp nghiệp vụ, tách các mức quyền, xem điều kiện xử lý/đánh giá tác động; nếu có ngoại lệ thật sự, giới hạn trường/người/hạn và bảo vệ trên cơ sở được thẩm định.

**Bài học:** **Tính nội bộ của đội UAT không làm dữ liệu nhân sự mất tính riêng tư.**

### Tình huống H — Người dùng yêu cầu xóa, staging vẫn giữ bản sao

Một cá nhân yêu cầu xóa dữ liệu thuộc phạm vi hợp lệ. Production được xử lý nhưng staging có snapshot cũ; nhóm QA cứ refresh từ snapshot đó, khiến hồ sơ tiếp tục tồn tại và xuất hiện trong báo cáo test.

**Phân tích:** Bản sao test chưa được quản lý theo vòng đời và quyền cá nhân. Dữ liệu có thể tái xuất hiện sau cleanup, tạo mâu thuẫn giữa lời xác nhận và xử lý thực tế.

**Hướng xử lý:** Xác định các dataset test có liên quan, đánh giá nghĩa vụ và ngoại lệ theo luật, xử lý snapshot/refresh, ngăn tái tạo, kiểm tra quyền vendor/artifact và cập nhật kết quả theo quy trình. Về lâu dài, chuyển test sang fixture.

**Bài học:** **Một bản sao test có thể kéo dài hậu quả và làm sai lời hứa về xóa dữ liệu.**

## 29. Ma trận kiểm thử kiểm soát trước khi dùng môi trường

### 29.1. Kiểm chứng đường ra

| Thử nghiệm | Kết quả mong đợi |
| --- | --- |
| Staging gọi email gateway live | Bị chặn hoặc chỉ đi tới provider sandbox đã cấu hình |
| Test sử dụng số điện thoại không phải số thử được cấp | Không gửi SMS thật |
| Ứng dụng gửi webhook production từ test | Không thể gửi khi chưa có cấu hình/ủy quyền phù hợp |
| SDK analytics test phát event | Chỉ tới môi trường/endpoint riêng trong phạm vi được đánh giá |
| Test đòi quyền ghi vào production database | Bị từ chối ở credential/network/backend |
| QA cố export toàn bộ dataset trong khi chỉ có quyền đọc giới hạn | Bị chặn theo IAM và audit phù hợp |
| Công cụ AI bên ngoài được gọi với payload nhạy cảm | Không có luồng ngoài kiểm soát; chặn hoặc loại payload khi phù hợp |

Không nên chỉ dựa vào quy tắc **“mọi người nhớ không bấm gửi”**. Khi một thao tác sai có hậu quả lớn, cần kiểm soát có khả năng ngăn chặn ngay ở nơi thực thi.

### 29.2. Kiểm chứng vòng đời

| Bước thử | Điều phải xác minh |
| --- | --- |
| Import fixture mới | Có manifest, nguồn, owner, phạm vi đã được định nghĩa |
| Chạy test lỗi | Không tạo log/screenshot chứa dữ liệu thật ngoài phạm vi |
| Hết thời gian được duyệt | Quyền/tác vụ bị thu hồi hoặc chuyển trạng thái quản trị đúng |
| Dọn môi trường | Dataset và bản sao được xử lý theo kế hoạch |
| Khởi động lại container | Volume tạm không mang dữ liệu ngoài phạm vi |
| Chạy lại pipeline | Không tự lấy snapshot production cũ |
| Khôi phục backup test | Không tái tạo dữ liệu đã phải xóa/hạn chế ngoài điều kiện được phép |
| Nhà thầu kết thúc hợp đồng | Quyền bị thu hồi, bản sao ở vendor được xác nhận theo hợp đồng |
| Người dùng thực hiện quyền xóa | Các dataset thật liên quan có tuyến xử lý hoặc ngoại lệ được đánh giá |

### 29.3. Kiểm tra phân quyền theo vai trò

Các bài test cần mô phỏng:

1. QA trong dự án A không thể xem dữ liệu thật được phép dùng ở dự án B.
2. Kỹ sư chỉ có quyền đọc có kiểm soát không thể tạo export ngoài phạm vi.
3. Nhà thầu không thể tự gia hạn quyền.
4. Admin break-glass có mục đích, thời hạn, log và cơ chế xem lại phù hợp.
5. Tài khoản dịch vụ không thể dùng secret production trong staging.
6. Người chuyển vai trò hoặc rời dự án không còn truy cập dataset.
7. Tệp artifact/issue tracker không có quyền rộng hơn dữ liệu gốc một cách không được đánh giá.

### 29.4. Test tình huống “chính sách chỉ tồn tại trên giấy”

Một policy ghi **non-production không chứa PII**. Hãy thử một dataset giả được gắn metadata “production_derived/personal” để xem cổng có chặn import. Sau đó kiểm tra chính sách mạng có ngăn gọi email live và secret production hay không. Dùng **dữ liệu giả** cho thử nghiệm ngăn chặn; không cần dùng hồ sơ thật để chứng minh cơ chế có hoạt động.

### 29.5. Không coi tất cả test pass là “dữ liệu an toàn tuyệt đối”

Kết quả một đợt test chỉ hỗ trợ kết luận trong phạm vi, phiên bản và cấu hình đã được kiểm. Cần ghi giả định, điều còn chưa biết, thay đổi có thể ảnh hưởng và lịch kiểm tra lại. Tập dữ liệu chứa thông tin cá nhân thật còn phải đáp ứng mục đích/điều kiện xử lý, không chỉ kiểm thử an ninh.

## 30. Bảng kiểm thực thi cho nhóm kỹ thuật và quản trị

### 30.1. Trước khi đề nghị dùng dữ liệu thật

| Câu hỏi | Bằng chứng hoặc hành động |
| --- | --- |
| Mục tiêu kiểm thử cụ thể là gì? | Testcase, đặc tính lỗi và kết quả cần chứng minh |
| Có cần danh tính thật không? | Giải thích tại sao fixture/synthetic không đủ |
| Đã thử phương án ít xâm lấn hơn chưa? | Mã test, ghi nhận kết quả và giới hạn |
| Có thể test trong vùng nguồn, chỉ xuất thống kê/đặc tính không? | Phương án truy vấn giới hạn được xem xét |
| Có cần tất cả trường/bản ghi/mốc thời gian không? | Danh sách cho phép và giới hạn cụ thể |
| Dữ liệu có liên quan trẻ em, nhân sự hoặc dữ liệu nhạy cảm không? | Phân loại và bối cảnh tác động đến cá nhân |
| Dữ liệu còn có thể nhận diện lại sau biến đổi không? | Phân tích nguồn liên kết và quyền truy cập khóa |
| Mục đích/cơ sở/điều kiện xử lý có được thẩm định không? | Hồ sơ Privacy/Legal theo luật áp dụng |
| Nhà cung cấp hoặc nhà thầu mới có nhận dữ liệu không? | Vai trò, hợp đồng, phạm vi và nơi xử lý |
| Có nghĩa vụ thông báo/PIA/DPIA liên quan không? | Sàng lọc và quyết định theo quy trình |
| Người có thẩm quyền phê duyệt trước trích xuất chưa? | Quyết định có phạm vi, hạn và điều kiện |

### 30.2. Trước khi import

| Câu hỏi | Bằng chứng hoặc hành động |
| --- | --- |
| Đúng dataset và môi trường đích được duyệt chưa? | Dataset ID, target ID và manifest |
| Có cơ chế giảm/trích lọc trong vùng được phép không? | Job được kiểm soát, schema và kết quả |
| Có loại credential/secret production khỏi tập không? | Bước kiểm tra và test tương ứng |
| IAM có giới hạn đúng người và thời hạn không? | Phân quyền và log kiểm tra |
| Test có thể ghi/cập nhật production không? | Chặn đường ngược đã được thử |
| Email/SMS/payment/live webhook đã bị chặn chưa? | Kết quả thử egress và cấu hình sandbox |
| Log/APM/CI có thể lưu payload thật không? | Cấu hình redaction, TTL và quyền |
| Có snapshot, backup, local file hoặc object storage liên quan không? | Bản đồ bản sao dự kiến |
| Có cơ chế cleanup và owner không? | Kế hoạch và mốc hết hạn |
| Có cách phát hiện/ứng phó nếu dữ liệu đi sai không? | Cảnh báo và đường leo thang |

### 30.3. Trong quá trình test

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Nhóm chỉ dùng dữ liệu cho testcase được duyệt? | Không có sử dụng lại cho demo/AI mục đích khác |
| Có thêm người hoặc vendor truy cập không? | Mọi thay đổi được rà soát/phê duyệt trước |
| Có phát sinh screenshot, dump và artifact mới? | Kiểm soát phạm vi, người xem, hạn lưu |
| Có điều kiện pháp lý hoặc mục đích mới không? | Dừng và xem lại trước mở rộng |
| Có dữ liệu bị xuất ngoài đường kiểm soát? | Dừng, báo sự cố và xử lý kịp thời |
| Testcase đã hiểu nguyên nhân lỗi chưa? | Chuyển hiểu biết thành fixture giả để hồi quy |

### 30.4. Khi kết thúc

| Câu hỏi | Bằng chứng hoặc hành động |
| --- | --- |
| Đã dừng job và thu hồi quyền tạm chưa? | Audit truy cập và cấu hình |
| Database và file tạm đã được xử lý chưa? | Cleanup result và xác nhận |
| Snapshot/CI artifact/log/vendor đã được rà soát chưa? | Danh mục bản sao và trạng thái |
| Backup có cơ chế vòng đời và ngăn tái tạo không? | Policy/test restore phù hợp |
| Bằng chứng xóa có chứa quá nhiều dữ liệu không? | Chỉ giữ tham chiếu và thông tin cần thiết |
| Nếu có ngoại lệ retention, ai duyệt và phạm vi gì? | Hồ sơ thẩm định và thời hạn |
| Kết quả lỗi đã được chuyển thành testcase với fixture không? | Regression test không phụ thuộc PII thật |
| Có cần đánh giá lại risk register và thông báo/quyền không? | Quyết định đóng hoặc kế hoạch tiếp theo |

### 30.5. Một nguyên tắc để nhân viên dễ nhớ

> **Không tự lấy – không tự chia – không tự giữ – không tự tuyên bố đã xóa.**  
> Mọi ngoại lệ dữ liệu thật cần đúng mục đích, đúng điều kiện, đúng người, đúng môi trường, đúng hạn và đúng bằng chứng.

Đây là câu nhắc nhớ nội bộ, **không thay quy trình phê duyệt hoặc đánh giá pháp lý**.

## 31. Những nhầm lẫn thường gặp

**“Staging thuộc công ty nên được phép chứa mọi dữ liệu production.”** Không. Môi trường nội bộ vẫn có mục đích, quyền truy cập, bản sao và nghĩa vụ riêng.

**“Dữ liệu được mã hóa là dữ liệu vô danh.”** Mã hóa bảo vệ khỏi người không có khóa; dữ liệu có thể giải mã và vẫn liên quan người thật.

**“Xóa tên và email là ẩn danh.”** Các thuộc tính còn lại có thể liên kết hoặc tái nhận diện trong bối cảnh cụ thể.

**“Hash ID/email bảo đảm không còn dữ liệu cá nhân.”** Hash có thể bị đoán, so sánh và dùng liên kết nhiều nguồn; cần đánh giá thực chất.

**“Dữ liệu synthetic luôn an toàn tuyệt đối.”** Một bộ sinh huấn luyện trên bản ghi thật có thể ghi nhớ dữ liệu nguồn hoặc tạo bản ghi gần giống.

**“Muốn test chính xác phải dùng data thật.”** Nhiều lỗi về cú pháp, quan hệ, phân quyền, migration và hiệu năng có thể dùng fixture hoặc dữ liệu tổng hợp tốt hơn.

**“Cần kiểm thử số lượng lớn nên cần dump production lớn.”** Khối lượng và phân bố có thể được mô phỏng mà không giữ tên/địa chỉ/số tài khoản thật.

**“NDA với vendor là đủ.”** Cần tính cần thiết, điều kiện xử lý, phân quyền, nơi nhận, hạn lưu và kiểm chứng thực tế.

**“QA có quyền admin test nên được xem mọi hồ sơ.”** Quyền kỹ thuật không tự tạo nhu cầu nghiệp vụ hoặc thẩm quyền dùng dữ liệu cá nhân thật.

**“Dữ liệu dùng trong nội bộ không cần thông báo hoặc mục đích.”** Xử lý nội bộ vẫn cần xem điều kiện pháp luật và những thông tin cá nhân đã nhận được.

**“Có thể export trước để xem có đúng lỗi, rồi xin phép sau.”** Đề nghị và phê duyệt phù hợp phải đến **trước** thao tác sao chép dữ liệu có rủi ro.

**“Khi test xong chỉ cần DELETE bảng staging.”** Dữ liệu có thể còn trong log, artifact, file, snapshot, backup, vendor hoặc queue.

**“Backup test luôn phải xóa ngay, không cần đánh giá.”** Cần quản lý theo mục đích, nghĩa vụ, lịch vòng đời và cơ chế phục hồi; không có một quy tắc chung cho mọi loại bản sao.

**“Đã xóa nguồn chính nghĩa là xóa hết.”** Một snapshot cũ hoặc pipeline refresh có thể tái tạo dữ liệu sau đó.

**“Screenshot không phải dữ liệu cá nhân.”** Ảnh test có thể chứa tên, nội dung riêng tư, địa chỉ hoặc thông tin nhận diện khác.

**“Chỉ database là nơi cần phân quyền.”** CI artifact, issue tracker, notebook, file, logs và vendor cũng có thể có dữ liệu.

**“Chúng tôi không có sự cố, nên không cần quản lý việc copy production.”** Không có sự cố được báo cáo không chứng minh dữ liệu không bị tiếp cận hoặc dùng sai.

**“Công cụ AI chỉ giúp debug, nên có thể dán log thật vào.”** Chia sẻ log có PII cho AI có thể tạo hoạt động xử lý và bên nhận mới.

**“Không có tên trong SQL dump nên không có người dùng nào được nhận diện.”** Hành vi, vị trí, ID, thời gian và quan hệ bản ghi vẫn có thể liên kết.

**“Một lần phê duyệt dùng dữ liệu thật có hiệu lực cho mọi lần thử và mọi môi trường.”** Phạm vi, thời hạn, người truy cập và mục tiêu cần được giới hạn; thay đổi có thể cần rà soát lại.

**“Đã approved trong YAML là hợp pháp.”** Một trường metadata có thể bị sửa; phải có nguồn phê duyệt tin cậy và đánh giá điều kiện thực tế.

**“Chỉ cần giảm số bản ghi là giảm mọi rủi ro xuống thấp.”** Một bản ghi rất nhạy cảm hoặc khó đảo ngược hậu quả vẫn có thể tạo nguy cơ nghiêm trọng.

**“Test không ghi production nên không có tác dụng với người thật.”** Nó vẫn có thể gửi email/SMS, lộ dữ liệu hoặc tạo quyết định bên ngoài.

**“Tập thử được dùng lâu dài vì nhóm sẽ còn sửa lỗi.”** Cần thời hạn, xem xét lại, cleanup và phương án test lâu dài bằng fixture giả.

**“Rủi ro thấp theo ma trận là đủ căn cứ dùng dữ liệu.”** Đánh giá rủi ro không thay thế mục đích và điều kiện pháp lý.

**“Người dùng đã đồng ý điều khoản là được đưa mọi dữ liệu vào test.”** Điều khoản chung không tự đáp ứng mọi điều kiện của xử lý, tính cần thiết, giới hạn mục đích và quyền.

**“Bản sao kiểm thử không liên quan quyền truy cập/xóa của cá nhân.”** Nếu vẫn là dữ liệu cá nhân, bản sao cần được phân tích trong phạm vi nghĩa vụ và ngoại lệ áp dụng.

**“Rollback cấu hình nghĩa là thu hồi dữ liệu đã gửi sang vendor.”** Dữ liệu có thể đã được nhận/lưu hoặc sao chép tiếp; cần đối soát hậu quả thực.

**“Càng nhiều quyền truy cập thì QA càng nhanh và hiệu quả.”** Quyền rộng có thể tăng rủi ro và giảm khả năng truy vết; cần cấp đúng nhu cầu và thời hạn.

**“Privacy chỉ là việc của Legal, còn test data là việc thuần kỹ thuật.”** Cần phối hợp Product, QA, Engineering, Data, Security, Operations, Privacy/Legal và vendor owner.

## 32. Câu hỏi tự kiểm tra và bài tập

### 32.1. Câu hỏi nền tảng

1. Vì sao sao chép production database sang staging làm tăng rủi ro ngay cả khi chưa có truy cập trái phép?
2. Dữ liệu thật trong môi trường kiểm thử khác fixture giả ở những mặt nào về mục đích, quyền truy cập, lưu giữ và quyền của chủ thể dữ liệu?
3. Hãy phân biệt **ẩn danh thực chất**, **bút danh**, **masking**, **mã hóa** và **synthetic data**. Biện pháp nào không tự loại bỏ tính cá nhân của dữ liệu?
4. Một QA chỉ cần kiểm thử parser ngày/tháng bị lỗi ở dữ liệu lịch sử. Họ có cần toàn bộ hồ sơ khách không? Những phương án ít xâm lấn nào nên thử?
5. Vì sao việc băm email không tự bảo đảm một tập dữ liệu đã trở thành vô danh?
6. Một môi trường staging có dữ liệu thật nhưng không mở ra Internet. Đã đủ điều kiện để sử dụng dữ liệu đó chưa? Vì sao?
7. Một nhà thầu ký NDA và có tài khoản QA. Có thể cho họ xem tất cả dữ liệu khách thật không?
8. Phân biệt **test đã kết thúc**, **database đã được xóa**, và **các bản sao đã được kiểm chứng xử lý**.
9. Tại sao screenshot, HAR trace và CI artifact phải nằm trong bản đồ dữ liệu test?
10. Vì sao synthetic data tạo từ hồ sơ sức khỏe vẫn cần đánh giá khả năng ghi nhớ/tái hiện dữ liệu nguồn?
11. Một bộ sinh fixture có seed cố định mang lại lợi ích gì so với dump production?
12. Có thể dùng thang điểm risk 1–5 để tự hợp pháp hóa bản sao dữ liệu production không? Vì sao?
13. Nếu backup test có dữ liệu thật, có thể nói rằng mọi backup đều phải xóa ngay hoặc luôn được phép giữ vĩnh viễn không?
14. Khi người dùng yêu cầu xóa dữ liệu, tổ chức cần cân nhắc bản sao test như thế nào theo luật và phạm vi thực tế?
15. Nếu staging có tài khoản email thật và live SMTP credential, nguy cơ nào có thể xảy ra dù không ai đánh cắp dữ liệu?
16. Phê duyệt ngoại lệ cần xác định những trường nào về dữ liệu, mục đích, môi trường, người truy cập, thời hạn và cleanup?
17. Tại sao nên biến một lỗi được phát hiện bằng dữ liệu thật thành fixture giả sau khi hiểu nguyên nhân?
18. Kể ba dấu hiệu cho thấy một data test manifest có thể khai sai hoặc không đáng tin cậy.
19. Tại sao cần phân tách chức năng review pháp lý, phê duyệt nghiệp vụ, thực thi kỹ thuật và kiểm chứng hậu kiểm?
20. Khi phát hiện dữ liệu khách thật trong issue tracker công khai, việc đầu tiên nên làm và những điều không nên làm là gì?

### 32.2. Bài tập A — Tái thiết kế test parser hóa đơn

**Bối cảnh giả định:** Hệ thống bán hàng có dữ liệu từ ba phiên bản. Parser mới lỗi khi gặp taxAmount là chuỗi, currency thiếu, dữ liệu ngày tháng ở định dạng cũ. QA muốn chụp bản sao toàn bộ database production.

**Yêu cầu:**

1. Tách **đặc tính gây lỗi** khỏi **danh tính và nội dung riêng tư**.
2. Thiết kế bộ fixture gồm ít nhất sáu trường hợp: ba phiên bản, hai kiểu thuế, thiếu tiền tệ, ngày không chuẩn và một quan hệ đơn-hóa đơn bất thường.
3. Xác định trường nào **không cần** (ví dụ tên, địa chỉ, lịch sử hỗ trợ).
4. Viết lý do vì sao fixture vẫn có thể bảo đảm tính chính xác của testcase.
5. Giả sử fixture không tái hiện được: mô tả phương án truy vấn giới hạn được thẩm định trong vùng nguồn, chỉ xuất đặc tính cần.
6. Nếu phải xin ngoại lệ, liệt kê điều kiện phải được phê duyệt **trước** trích xuất.
7. Thiết kế bước cuối để regression test không còn phụ thuộc bản ghi thật.

**Tiêu chí đạt:** Không dùng “nhanh hơn” làm lý do duy nhất; có phương án ít dữ liệu, test lặp lại được và đường thoát khỏi phụ thuộc dữ liệu production.

### 32.3. Bài tập B — Kiểm tra môi trường staging và đường ra

**Bối cảnh giả định:** Staging của một ứng dụng học tập dùng một snapshot user table có email và điện thoại thật. Các môi trường dùng chung cloud account; staging có credential email provider và webhook CRM live. Kỹ sư muốn chạy test luồng đăng ký tự động.

**Yêu cầu:**

1. Vẽ luồng từ staging đến email, SMS, CRM, log, CI và vendor.
2. Phân loại nguy cơ dữ liệu bị **đọc**, **gửi**, **sửa** và **lưu quá hạn**.
3. Đề xuất cách thay snapshot bằng dữ liệu giả có email **example.invalid** và số thử phù hợp.
4. Chỉ ra cách phân tách credential, IAM và endpoint production/non-prod.
5. Thiết kế test chứng minh không thể gửi email/SMS thật từ staging.
6. Xây quy trình xử lý nếu test đã gửi nhầm thông báo ngoài phạm vi.
7. Xác định log và artifact cần rà soát sau test.

**Tiêu chí đạt:** Kiểm soát ngăn hậu quả ở điểm thực thi, không dựa trên việc QA “sẽ nhớ tắt nút”.

### 32.4. Bài tập C — Kiểm tra tập dữ liệu “đã ẩn danh”

**Bối cảnh giả định:** Một bộ dữ liệu thử bỏ họ tên và email nhưng còn tọa độ GPS từng phút, lịch sử giao dịch, ngày làm việc và mã pseudonym cố định. Bảng ánh xạ về user ID thật được giữ ở một dịch vụ khác, cùng nhóm kỹ sư có quyền truy cập.

**Yêu cầu:**

1. Phân loại tập này là chắc chắn vô danh hay vẫn có khả năng liên kết? Giải thích.
2. Nêu ít nhất ba nguồn thông tin có thể hỗ trợ nhận diện lại.
3. Đánh giá tác động nếu dữ liệu lộ tới một nhà thầu.
4. Đề xuất phương án giảm độ chính xác hoặc dùng aggregate/synthetic theo mục đích test.
5. Nêu những kiểm tra cần thực hiện trước khi công bố “đã ẩn danh”.
6. Ghi giới hạn bối cảnh: tập dữ liệu có thể an toàn ở một nhóm người nhận nhưng không còn như vậy nếu người nhận có nguồn liên kết mới?

**Tiêu chí đạt:** Không dùng việc bỏ hai cột làm bằng chứng duy nhất về trạng thái không cá nhân; xem cả cơ chế tái nhận diện.

### 32.5. Bài tập D — Thiết kế quy trình ngoại lệ có thời hạn

**Bối cảnh giả định:** Sau nhiều lần thử, một nhóm chứng minh lỗi chỉ tái hiện với một đặc tính lịch sử khó mô phỏng và đề xuất ngoại lệ dùng số lượng rất hạn chế bản ghi production trong một môi trường cô lập.

**Yêu cầu:**

1. Soạn hồ sơ theo mẫu phần 22 nhưng không chứa dữ liệu cá nhân thật.
2. Nêu nhóm người/loại dữ liệu, mục đích, trường tối thiểu và phương án đã thử.
3. Xác định những người phải thẩm định nhu cầu, điều kiện xử lý, Security và quyền của chủ thể.
4. Mô tả phân tách môi trường, quyền, credential và egress.
5. Chỉ định hạn sử dụng, owner, cách dừng và xóa bản sao.
6. Liệt kê dữ liệu có thể xuất hiện ở CI, log, snapshot và vendor.
7. Viết điều kiện **không được duyệt** nếu còn mơ hồ về quyền/trách nhiệm hoặc cleanup.
8. Xây bảng bằng chứng hậu kiểm mà không đính nguyên dữ liệu thật.

**Tiêu chí đạt:** Phê duyệt không phải “được dùng dữ liệu tùy ý”; nó gắn mục đích, môi trường, người, thời gian và bằng chứng rõ ràng.

### 32.6. Bài tập E — Phản ứng với dữ liệu thật bị lộ qua artifact

**Bối cảnh giả định:** Một test tự động được chạy với tài khoản thật. Khi lỗi, CI đăng ảnh hồ sơ và log chứa thông tin giao dịch vào artifact dùng chung cho nhiều nhóm. Một nhà thầu đã tải artifact trước khi đội phát hiện.

**Yêu cầu:**

1. Viết một thông báo sự cố nội bộ với dữ kiện đã biết và những điều chưa xác minh.
2. Xác định nơi dữ liệu có thể được sao chép tiếp.
3. Nêu bước khoanh vùng, bảo vệ bằng chứng và điều không nên làm.
4. Phân biệt vai trò Security/Operations/Privacy/Legal/Vendor owner.
5. Xác định điều kiện xem có nghĩa vụ thông báo bên ngoài theo luật áp dụng; **không đoán một mốc luật chung**.
6. Thiết kế cách thay test bằng fixture và ngăn ảnh/log chứa dữ liệu thật xuất hiện lại.
7. Đề xuất cách đánh giá sau khi vendor xác nhận hoặc không xác nhận xử lý artifact.

**Tiêu chí đạt:** Không tuyên bố “không ai đọc” khi chưa đủ bằng chứng; sửa nguồn và kiểm soát artifact, không chỉ xóa một link.

### 32.7. Bài tập F — Kiểm tra quyền xóa xuyên môi trường

**Bối cảnh giả định:** Người dùng đã thực hiện yêu cầu xóa hợp lệ ở production. Tổ chức có hai staging, một data lab, ba artifact test chứa screenshot, một backup và một pipeline refresh theo tuần.

**Yêu cầu:**

1. Vẽ data lineage từ production sang các bản sao.
2. Phân loại bản sao còn dữ liệu cá nhân, bản sao giả và tập đã ẩn danh thực chất nếu có bằng chứng.
3. Xác định owner, cách tìm dữ liệu và nghĩa vụ/ngoại lệ theo luật áp dụng.
4. Đặt quy trình xử lý bản sao còn thuộc phạm vi cần xóa hoặc hạn chế.
5. Thiết kế test bảo đảm pipeline refresh không tái tạo dữ liệu đã được xử lý ngoài phạm vi cho phép.
6. Xác định cách trả lời đúng thực tế nếu backup có vòng đời và điều kiện riêng.
7. Đề xuất thay đổi kiến trúc để non-prod không tiếp tục nhận bản sao hồ sơ thật.

**Tiêu chí đạt:** Quản lý quyền trên toàn vòng đời, không đồng nhất xóa database chính với xóa hết.

### 32.8. Bài tập nhóm — Tranh luận quyết định release

Chia vai:

- **QA:** Muốn tái hiện lỗi chính xác trong thời hạn ngắn.
- **Engineering:** Đưa ra các phương án tạo fixture, synthetic và kiểm thử tại nguồn.
- **Product:** Mô tả ảnh hưởng của lỗi với người dùng.
- **Security/Ops:** Chứng minh hoặc nêu lỗ hổng của ranh giới môi trường.
- **Privacy/Legal:** Xem mục đích, điều kiện xử lý, quyền và tác động.
- **Vendor owner:** Xác định dữ liệu có thể đi đến nhà thầu hoặc provider nào.

Mỗi nhóm phải trả lời:

1. Vì sao cần hoặc không cần dữ liệu thật?
2. Những phương án nào đã thử và bằng chứng là gì?
3. Những điều kiện nào khiến hoạt động **không được triển khai**?
4. Ai chịu trách nhiệm về quyền, egress, cleanup và xác nhận?
5. Khi nào phải rà soát lại quyết định?
6. Sau khi sửa lỗi, làm sao ngăn việc tiếp tục phụ thuộc dữ liệu thật?

Kết quả là một **quyết định có điều kiện và bằng chứng**, không chỉ một nhãn “approved” hoặc “rejected”.

### 32.9. Đáp án định hướng

Một bài làm đạt yêu cầu không nhất thiết phải chọn cùng một phương án kỹ thuật trong mọi trường hợp. Điểm cốt lõi:

- **Lấy cá nhân làm trung tâm:** Xem hậu quả đối với người dùng, khách hàng, nhân viên và người khác liên quan.
- **Không mặc định dùng thật:** Kiểm tra fixture, synthetic, tổng hợp hoặc test giới hạn ở nguồn trước.
- **Phân loại đúng:** Nhận diện khả năng liên kết và tái nhận diện; không đồng nhất masking/bút danh với ẩn danh.
- **Có điều kiện xử lý:** Mục đích, cơ sở, thông báo, quyền, bên nhận và luật áp dụng được xem thực chất.
- **Giảm dữ liệu:** Chỉ dùng những trường, bản ghi, khoảng thời gian và người cần thiết.
- **Tách môi trường:** Không dùng credential live hoặc đường ghi ngược production, có chặn egress.
- **Quản lý bản sao:** Biết dữ liệu có thể xuất hiện trong snapshot, log, CI, file và vendor.
- **Có vòng đời:** Hạn sử dụng, thu hồi quyền, cleanup, kiểm chứng, phòng tái tạo.
- **Có phản ứng sự cố:** Khi phát hiện đi sai phạm vi, có báo cáo, khoanh vùng, đánh giá pháp lý và sửa nguyên nhân.
- **Có thể kiểm chứng:** Quyết định và hành động được ghi bằng chứng ở mức cần thiết, không tạo thêm kho PII trong audit.

## Kết luận

**Dùng dữ liệu thật trong môi trường kiểm thử** có thể giúp giải quyết những vấn đề kỹ thuật khó tái hiện, nhưng nó đồng thời tạo ra **hoạt động xử lý, điểm lưu trữ, nhóm truy cập, bản sao và rủi ro mới đối với dữ liệu cá nhân**. Một môi trường được gọi là “nội bộ”, “staging” hoặc “sandbox” không tự có quyền dùng mọi dữ liệu production, và biện pháp mã hóa không thay được mục đích, tính cần thiết, minh bạch hay quyền của chủ thể.

Hướng tiếp cận nên bắt đầu từ **không dùng dữ liệu thật nếu không cần**: xây fixture phong phú, tổng hợp dữ liệu có kiểm soát, tạo edge case chủ động và chỉ khai thác đặc tính kỹ thuật cần thiết. Khi vẫn cần cân nhắc dữ liệu cá nhân thật, phải có **lý do cụ thể, đánh giá điều kiện xử lý theo luật, phê duyệt đúng thẩm quyền, phạm vi giới hạn, môi trường cô lập, ngăn đường ra, thời hạn sử dụng, quản lý vendor và kế hoạch xóa/kiểm chứng trên mọi bản sao**.

Thực hành tốt biến hiểu biết rút ra từ dữ liệu thật thành **test fixture không liên hệ người thật**, thay vì giữ bản dump suốt nhiều năm. Khi được đưa vào quy trình thiết kế, CI/CD, quyền truy cập, vận hành và xử lý sự cố, **Privacy by Design** giúp đội kỹ thuật kiểm thử chính xác mà vẫn tôn trọng mục đích, quyền lựa chọn, minh bạch, quyền của chủ thể và trách nhiệm của tổ chức **xuyên suốt vòng đời dữ liệu cá nhân**.
