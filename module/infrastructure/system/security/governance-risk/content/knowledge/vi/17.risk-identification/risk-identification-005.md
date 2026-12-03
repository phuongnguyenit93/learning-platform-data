# Phân tích tài sản

Một tổ chức không thể đánh giá đầy đủ rủi ro an toàn thông tin nếu chưa hiểu mình đang bảo vệ những gì và vì sao chúng quan trọng. Dữ liệu khách hàng, hệ thống thanh toán, mã nguồn, tài khoản quản trị, thiết bị tại kho, nhân sự có chuyên môn và dịch vụ của nhà cung cấp đều có thể là tài sản. Một tài sản có thể bị lộ, sửa đổi, mất, gián đoạn hoặc bị sử dụng sai mục đích; tác động phụ thuộc vào vai trò của nó trong hoạt động và các tài sản khác đang phụ thuộc vào nó. **Phân tích tài sản (asset analysis)** giúp xác định giá trị, phạm vi, chủ sở hữu, yêu cầu bảo vệ và mối liên hệ của tài sản để nhận diện các kịch bản rủi ro có ý nghĩa.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Phân tích tài sản là một phần nền tảng của nhận diện rủi ro: nó làm rõ điều gì tạo giá trị cho tổ chức, tài sản nào hỗ trợ mục tiêu kinh doanh, thông tin được lưu và xử lý ở đâu, ai chịu trách nhiệm, và sự cố ở một thành phần có thể ảnh hưởng đến các thành phần khác như thế nào. Kết quả giúp tổ chức xác định đúng phạm vi, xây dựng risk statement, đánh giá tác động và ưu tiên nguồn lực.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của phân tích tài sản trong nhận diện và quản trị rủi ro an toàn thông tin.
- Phân biệt tài sản chính, tài sản hỗ trợ, tài sản thông tin và các thành phần trong môi trường công nghệ.
- Xác định tài sản, mục đích sử dụng, chủ sở hữu, vị trí, phạm vi và các bên phụ thuộc.
- Đánh giá giá trị và mức độ quan trọng của tài sản theo tác động đến tính bí mật, toàn vẹn, sẵn sàng và mục tiêu kinh doanh.
- Xây dựng hoặc cải thiện danh mục tài sản với thuộc tính đủ để phục vụ đánh giá rủi ro.
- Phân tích mối quan hệ giữa tài sản, mối đe dọa, điểm yếu, kiểm soát và kịch bản rủi ro.
- Ưu tiên tài sản và xác định thông tin cần xác minh, cập nhật trong suốt vòng đời.

## 1. Tài sản là gì trong quản trị rủi ro?

**Tài sản (asset)** là bất kỳ thứ gì có giá trị đối với tổ chức hoặc các bên liên quan và cần được quản lý, bảo vệ phù hợp. Trong an toàn thông tin, tài sản không chỉ là thiết bị hoặc phần mềm. Thông tin, quy trình, dịch vụ, con người, tri thức, danh tính, cơ sở vật chất và dịch vụ bên thứ ba cũng có thể là tài sản.

Giá trị của tài sản có thể đến từ khả năng tạo doanh thu, hỗ trợ vận hành, duy trì niềm tin, đáp ứng nghĩa vụ, bảo vệ con người, giữ bí mật kinh doanh hoặc cung cấp bằng chứng. Một tài sản không nhất thiết có giá mua cao mới quan trọng. Một khóa mã hóa, tài khoản quản trị hoặc danh sách khách hàng có thể có chi phí thay thế thấp nhưng nếu bị lộ hoặc mất kiểm soát sẽ gây hậu quả lớn.

### Tài sản chính và tài sản hỗ trợ

Có thể phân biệt hai nhóm để hiểu mối quan hệ giữa giá trị nghiệp vụ và hạ tầng hỗ trợ:

- **Tài sản chính (primary assets):** những thứ có giá trị trực tiếp đối với mục tiêu và hoạt động, chẳng hạn thông tin khách hàng, dữ liệu giao dịch, quy trình thanh toán, dịch vụ chăm sóc khách hàng, bí mật kinh doanh hoặc dịch vụ cung cấp cho người dùng.
- **Tài sản hỗ trợ (supporting assets):** những thành phần giúp tạo, xử lý, lưu trữ, truyền hoặc bảo vệ tài sản chính, chẳng hạn ứng dụng, máy chủ, mạng, thiết bị đầu cuối, tài khoản, nhân sự, địa điểm, khóa mật mã và nhà cung cấp.

Ví dụ, dữ liệu đơn hàng là tài sản thông tin chính; hệ thống thương mại điện tử, cơ sở dữ liệu, dịch vụ định danh, mạng, nhân viên vận hành và nền tảng đám mây là các tài sản hỗ trợ. Sự cố ở một tài sản hỗ trợ có thể làm mất tính sẵn sàng hoặc toàn vẹn của tài sản chính.

Phân biệt này không phải hệ thống phân loại bắt buộc cho mọi tổ chức. Một tài sản có thể vừa hỗ trợ một hoạt động vừa là tài sản chính đối với đơn vị khác. Cần xác định vai trò theo mục tiêu và phạm vi đang phân tích.

### Các nhóm tài sản thường gặp

| Nhóm | Ví dụ | Giá trị hoặc rủi ro cần xem xét |
|---|---|---|
| Thông tin và dữ liệu | Hồ sơ khách hàng, nhân viên, giao dịch, hợp đồng, báo cáo, nhật ký | Tiết lộ, sai lệch, mất mát, lưu giữ không phù hợp hoặc không truy xuất được |
| Quy trình và dịch vụ | Thanh toán, xử lý đơn hàng, cấp quyền, chăm sóc khách hàng, vận hành sản xuất | Gián đoạn, sai kết quả, chậm thời hạn hoặc phụ thuộc vào một bước duy nhất |
| Ứng dụng và phần mềm | ERP, CRM, website, API, ứng dụng di động, hệ thống quản lý tài liệu | Lỗ hổng, lỗi logic, cấu hình sai, truy cập trái phép hoặc mất hỗ trợ |
| Hạ tầng và mạng | Máy chủ, thiết bị mạng, nền tảng đám mây, lưu trữ, trung tâm dữ liệu | Hỏng hóc, mất kết nối, cấu hình sai, điểm lỗi đơn hoặc thiếu khả năng khôi phục |
| Danh tính và thông tin xác thực | Tài khoản người dùng, tài khoản dịch vụ, khóa API, chứng thư số, khóa mật mã | Chiếm quyền, lạm dụng đặc quyền, lộ bí mật hoặc không thu hồi được quyền |
| Con người và tri thức | Nhân viên, chuyên gia, quản trị viên, tài liệu chuyên môn, bí quyết vận hành | Phụ thuộc cá nhân, sai sót, thiếu kỹ năng, mất tri thức hoặc lạm dụng quyền |
| Thiết bị và cơ sở vật chất | Máy tính, thiết bị di động, thiết bị tại kho, phòng máy, văn phòng | Mất cắp, hư hỏng, truy cập vật lý, môi trường không phù hợp |
| Nhà cung cấp và đối tác | Dịch vụ đám mây, thanh toán, vận chuyển, xử lý dữ liệu, hỗ trợ kỹ thuật | Gián đoạn, rò rỉ, tập trung phụ thuộc, thay đổi dịch vụ hoặc vi phạm hợp đồng |
| Hồ sơ và bằng chứng | Biên bản, phê duyệt, nhật ký, hồ sơ kiểm toán, bản sao lưu | Bị sửa, thất lạc, không đầy đủ hoặc không thể chứng minh quyết định |

Một tài sản có thể thuộc nhiều nhóm. Ví dụ, kho mã nguồn vừa là thông tin có giá trị, vừa được lưu trong một hệ thống phần mềm và được truy cập qua danh tính của nhân viên. Khi lập danh mục, cần tránh tạo các bản ghi trùng lặp mà không thể phân biệt tài sản logic với hệ thống đang lưu giữ nó.

## 2. Vì sao cần phân tích tài sản?

### Xác định đúng đối tượng cần bảo vệ

Nếu tổ chức chỉ có danh sách thiết bị, có thể bỏ qua dữ liệu trong email, bảng tính, bản sao lưu, ứng dụng SaaS hoặc do nhà cung cấp xử lý. Phân tích tài sản giúp mở rộng góc nhìn từ hạ tầng sang thông tin, hoạt động, con người và phụ thuộc.

### Hiểu tác động nghiệp vụ

Một hệ thống có thể được xem là quan trọng vì nó hỗ trợ nhiều dịch vụ, xử lý dữ liệu nhạy cảm hoặc là nguồn duy nhất của một hồ sơ. Phân tích tài sản cho biết hậu quả khi tài sản không còn tin cậy hoặc không thể sử dụng, giúp đánh giá rủi ro theo tác động thay vì chỉ theo mức độ nghiêm trọng kỹ thuật.

### Xác định người chịu trách nhiệm

Tài sản cần có owner hoặc đầu mối chịu trách nhiệm phù hợp. Nếu không rõ ai quyết định mục đích sử dụng, phân loại, quyền truy cập hoặc thời hạn lưu giữ, việc xử lý rủi ro thường bị trì hoãn hoặc đẩy qua lại giữa các đơn vị.

### Nhận diện phụ thuộc và rủi ro lan truyền

Một ứng dụng có thể phụ thuộc vào dịch vụ định danh, mạng, DNS, cơ sở dữ liệu, nhà cung cấp đám mây và một nhóm nhân sự chuyên môn. Sự cố tại một thành phần dùng chung có thể ảnh hưởng nhiều dịch vụ. Phân tích quan hệ giúp nhìn thấy rủi ro tập trung và điểm lỗi đơn.

### Hỗ trợ phân loại, kiểm soát và ưu tiên

Giá trị, độ nhạy cảm và nhu cầu sẵn sàng của tài sản là đầu vào cho phân loại, phân quyền, mã hóa, sao lưu, giám sát, lưu giữ và kế hoạch phục hồi. Tài sản trọng yếu cần được ưu tiên đánh giá và kiểm tra hiệu quả kiểm soát.

## 3. Phạm vi phân tích và đơn vị ghi nhận tài sản

Trước khi lập danh mục, cần xác định tổ chức đang phân tích tài sản ở cấp nào. Một tài sản có thể được mô tả ở cấp dịch vụ, hệ thống, tập dữ liệu, thành phần kỹ thuật hoặc bản ghi cụ thể. Nếu không thống nhất mức chi tiết, danh mục có thể quá tổng quát để quản lý hoặc quá chi tiết đến mức không thể duy trì.

### Xác định phạm vi

Phạm vi có thể bao gồm:

- Một quy trình hoặc dịch vụ kinh doanh.
- Một đơn vị, pháp nhân, địa điểm hoặc nhóm người dùng.
- Một ứng dụng, nền tảng hoặc môi trường công nghệ.
- Một tập dữ liệu hoặc nhóm hồ sơ.
- Một chuỗi cung ứng hoặc dịch vụ thuê ngoài.
- Toàn bộ tổ chức trong một kỳ đánh giá rủi ro.

Ghi rõ ranh giới, đơn vị chịu trách nhiệm, thời điểm dữ liệu được thu thập và những thành phần ngoài phạm vi nhưng có thể ảnh hưởng. Ví dụ, phân tích nền tảng thương mại điện tử có thể không bao gồm hệ thống ngân hàng, nhưng vẫn cần ghi nhận cổng thanh toán bên ngoài là một phụ thuộc.

### Chọn mức độ chi tiết phù hợp

Một mục “hệ thống CNTT” quá rộng để xác định quyền truy cập hoặc kế hoạch khôi phục. Ngược lại, ghi từng linh kiện nhỏ vào danh mục rủi ro cấp doanh nghiệp có thể tạo khối lượng duy trì không cần thiết. Có thể dùng phân cấp:

```text
Dịch vụ kinh doanh
  └── Ứng dụng / nền tảng
       ├── Thành phần ứng dụng
       ├── Dữ liệu và kho lưu trữ
       ├── Danh tính và tài khoản dịch vụ
       └── Hạ tầng / nhà cung cấp phụ thuộc
```

Mức chi tiết nên đủ để gắn owner, giá trị, phạm vi, kiểm soát và rủi ro. Các danh mục kỹ thuật như CMDB, kho tài sản thiết bị hoặc danh mục dữ liệu có thể lưu chi tiết; hồ sơ rủi ro tham chiếu đến bản ghi phù hợp thay vì sao chép mọi thuộc tính.

### Tránh nhầm tài sản với vị trí lưu trữ

Một tập dữ liệu là tài sản thông tin; cơ sở dữ liệu, tệp xuất và bản sao lưu là các nơi lưu hoặc bản thể hiện của tài sản đó. Một ứng dụng là tài sản phần mềm; máy chủ hoặc nền tảng đám mây chạy ứng dụng là tài sản hỗ trợ. Cần ghi quan hệ giữa chúng để tránh coi một tài sản có nhiều bản sao là nhiều tài sản hoàn toàn độc lập, hoặc bỏ qua rủi ro tại các bản sao.

## 4. Phương pháp nhận diện và thu thập thông tin tài sản

Không có một nguồn duy nhất chứa đầy đủ danh mục tài sản. Nên kết hợp thông tin từ nghiệp vụ, kỹ thuật, dữ liệu, nhà cung cấp và hoạt động vận hành.

### Rà soát danh mục hiện có

Nguồn có thể gồm danh mục tài sản, CMDB, danh mục dữ liệu, sơ đồ kiến trúc, danh sách ứng dụng SaaS, hồ sơ mua sắm, hợp đồng, danh sách nhà cung cấp, sơ đồ mạng, kho tài liệu và hồ sơ quản lý cấu hình.

Với mỗi nguồn, cần kiểm tra chủ sở hữu, thời điểm cập nhật, phạm vi, cách thu thập và chất lượng dữ liệu. Danh mục cũ hoặc chỉ được cập nhật khi mua thiết bị mới có thể không phản ánh các ứng dụng đám mây, tài khoản dịch vụ và luồng dữ liệu hiện tại.

### Phỏng vấn chủ sở hữu và người sử dụng

Trao đổi với chủ sở hữu nghiệp vụ, information owner, data owner, system owner, IT, an toàn thông tin, mua sắm, quản trị hồ sơ và người trực tiếp sử dụng. Các câu hỏi gợi ý:

- Tài sản hoặc thông tin nào là cần thiết để hoàn thành mục tiêu của đơn vị?
- Nếu tài sản không thể sử dụng trong một giờ, một ngày hoặc một tuần thì điều gì xảy ra?
- Ai quyết định mục đích sử dụng, phân loại, quyền truy cập và thời hạn lưu giữ?
- Tài sản được lưu ở đâu, có bản sao hoặc bản xuất nào và ai có thể truy cập?
- Hệ thống hoặc nhà cung cấp nào cần thiết để tài sản hoạt động?
- Có tài sản nào được sử dụng nhưng chưa có trong danh mục chính thức không?
- Tài sản nào đã ngừng sử dụng nhưng vẫn còn dữ liệu, tài khoản hoặc quyền truy cập?

Nên yêu cầu ví dụ cụ thể về một giao dịch, hồ sơ hoặc lần khôi phục gần đây. Câu trả lời “đơn vị chỉ dùng hệ thống chính thức” cần được đối chiếu với dữ liệu mua sắm, nhật ký truy cập và cách nhân viên làm việc.

### Khám phá kỹ thuật và dữ liệu

Các công cụ quản lý thiết bị, khám phá mạng, quản lý cấu hình, quản trị danh tính, quét ứng dụng và nền tảng bảo vệ điểm cuối có thể hỗ trợ phát hiện tài sản kỹ thuật. Công cụ khám phá dữ liệu có thể giúp nhận diện kho dữ liệu, tệp chứa thông tin nhạy cảm hoặc bản sao chưa đăng ký.

Kết quả công cụ cần được xác minh và gắn với ngữ cảnh nghiệp vụ. Một máy chủ đang hoạt động không tự cho biết nó hỗ trợ quy trình nào hoặc mức tác động khi ngừng hoạt động. Ngược lại, tài sản phi kỹ thuật như hợp đồng giấy, bí quyết và tri thức chuyên gia có thể không xuất hiện trong công cụ khám phá.

### Rà soát hợp đồng và nhà cung cấp

Hợp đồng, hồ sơ mua sắm, hóa đơn dịch vụ, đánh giá nhà cung cấp và tài liệu kiến trúc có thể tiết lộ dịch vụ bên ngoài đang được sử dụng. Cần xác định dữ liệu nào được chia sẻ, vị trí xử lý, quyền truy cập hỗ trợ, nhà thầu phụ, mức dịch vụ, phương án thoát và trách nhiệm khi xảy ra sự cố.

### Quan sát và xác minh thực tế

Quan sát quy trình và môi trường làm việc giúp phát hiện thiết bị, tài liệu, bảng tính, kho lưu trữ hoặc phương tiện truyền tin không được ghi nhận. Một tài sản được phát hiện cần được xác minh về mục đích, owner, phạm vi và trạng thái trước khi thêm vào danh mục chính thức.

### Đối chiếu và loại bỏ bản ghi trùng

Ghép dữ liệu từ nhiều nguồn theo mã định danh, tên, vị trí, chủ sở hữu, địa chỉ mạng hoặc quan hệ ứng dụng. Không nên tự động gộp các bản ghi chỉ vì tên giống nhau; có thể là môi trường sản xuất và thử nghiệm hoặc các dịch vụ khác nhau. Ghi lại quy tắc ghép, bản ghi nguồn và quyết định xử lý bản trùng.

## 5. Thuộc tính cần ghi nhận trong danh mục tài sản

Danh mục nên đủ thông tin để nhận diện, định giá, phân công và liên kết rủi ro. Không phải tài sản nào cũng cần mọi trường; có thể dùng các trường bắt buộc và trường bổ sung theo loại tài sản.

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| Asset ID | Mã định danh duy nhất trong danh mục | APP-CRM-01 |
| Tên và mô tả | Tên dễ nhận biết và chức năng | Hệ thống quản lý quan hệ khách hàng |
| Loại tài sản | Thông tin, ứng dụng, hạ tầng, con người, dịch vụ, cơ sở vật chất | Ứng dụng / dữ liệu |
| Mục đích và quy trình hỗ trợ | Tài sản được dùng để làm gì | Quản lý hồ sơ và tương tác khách hàng |
| Owner | Người hoặc vai trò chịu trách nhiệm giải trình | Giám đốc kinh doanh |
| Custodian / operator | Đơn vị quản lý hoặc vận hành | Nhóm nền tảng doanh nghiệp |
| Vị trí và môi trường | Nơi lưu, xử lý hoặc triển khai | SaaS, vùng đám mây, trung tâm dữ liệu, văn phòng |
| Phân loại | Nhãn theo chính sách nội bộ | Nội bộ / Mật / Nhạy cảm |
| Giá trị và mức quan trọng | Mức ảnh hưởng nếu mất, lộ, sai hoặc gián đoạn | Cao đối với dữ liệu khách hàng |
| CIA và thuộc tính liên quan | Yêu cầu bí mật, toàn vẹn, sẵn sàng, xác thực, truy vết | Toàn vẹn cao, sẵn sàng cao |
| Phụ thuộc | Tài sản, dịch vụ hoặc nhà cung cấp liên quan | IAM, API thanh toán, nền tảng đám mây |
| Trạng thái vòng đời | Đề xuất, đang hoạt động, tạm dừng, ngừng sử dụng | Đang hoạt động |
| Yêu cầu lưu giữ / tiêu hủy | Thời hạn và cách xử lý cuối vòng đời | Theo lịch lưu giữ hồ sơ khách hàng |
| Ngày xác nhận | Thời điểm owner hoặc steward xác minh | Ngày rà soát gần nhất |
| Nguồn và bằng chứng | Nguồn dữ liệu, hồ sơ xác minh | CMDB, hợp đồng, xác nhận owner |

### Phân biệt owner và custodian

Owner chịu trách nhiệm về giá trị, mục đích, yêu cầu bảo vệ và quyết định nghiệp vụ trong phạm vi được giao. Custodian hoặc operator chịu trách nhiệm quản lý kỹ thuật, lưu trữ, sao lưu, cấu hình và vận hành theo yêu cầu đã phê duyệt. Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng cần xác định rõ trách nhiệm và tránh xung đột nhiệm vụ.

### Bảo đảm danh mục có thể duy trì

Không nên yêu cầu các đơn vị nhập thủ công những trường không được sử dụng hoặc không thể xác minh. Mỗi trường nên có định nghĩa, nguồn dữ liệu, người cập nhật và chu kỳ xác nhận. Trường quan trọng như owner, trạng thái, phân loại và phụ thuộc cần được kiểm tra thường xuyên hơn các thuộc tính ít thay đổi.

## 6. Đánh giá giá trị và mức độ quan trọng của tài sản

Giá trị tài sản cần được xem xét từ góc nhìn tổ chức và các bên liên quan. Giá mua hoặc chi phí thay thế chỉ là một phần; tác động của việc mất tính bí mật, toàn vẹn hoặc sẵn sàng có thể lớn hơn nhiều.

### Đánh giá theo CIA

- **Confidentiality – Tính bí mật:** hậu quả nếu người không có thẩm quyền xem hoặc nhận thông tin.
- **Integrity – Tính toàn vẹn:** hậu quả nếu thông tin hoặc hệ thống bị sửa đổi, xóa, giả mạo hoặc xử lý sai.
- **Availability – Tính sẵn sàng:** hậu quả nếu tài sản không thể truy cập hoặc sử dụng khi cần.

Một số tổ chức cần xem xét thêm tính xác thực, khả năng truy vết, trách nhiệm giải trình, quyền riêng tư và khả năng phục hồi. Không phải tài sản nào cũng có cùng ưu tiên. Ví dụ, dữ liệu giao dịch cần toàn vẹn và truy vết cao; dịch vụ tiếp nhận đơn hàng cần sẵn sàng cao; hồ sơ nhân sự có thể yêu cầu bí mật cao.

### Đánh giá tác động nghiệp vụ

Có thể xem xét các chiều:

- Doanh thu, chi phí, tài sản và dòng tiền.
- Khả năng cung cấp sản phẩm hoặc dịch vụ.
- Khách hàng, nhân viên, đối tác và an toàn con người.
- Nghĩa vụ pháp lý, hợp đồng, giấy phép và khả năng bị xử lý.
- Uy tín, niềm tin và lợi thế cạnh tranh.
- Khả năng điều tra, truy xuất và chứng minh.
- Thời gian khôi phục và mức dữ liệu có thể mất.

Phân tích tác động kinh doanh (BIA) có thể hỗ trợ xác định quy trình, dịch vụ và tài sản trọng yếu, thời gian gián đoạn có thể chấp nhận, RTO và RPO khi phù hợp. Các ngưỡng phải dựa trên nhu cầu nghiệp vụ và năng lực thực tế, không chọn theo cảm tính.

### Xem xét mức độ nhạy cảm và nghĩa vụ

Thông tin cá nhân, dữ liệu tài chính, dữ liệu sức khỏe, bí mật thương mại, thông tin mật theo hợp đồng và hồ sơ chịu yêu cầu lưu giữ có thể cần mức bảo vệ khác nhau. Owner cần phối hợp với pháp chế, quyền riêng tư và tuân thủ để xác minh nghĩa vụ áp dụng. Không nên suy luận mức phân loại chỉ từ tên trường dữ liệu hoặc nơi lưu trữ.

### Dùng thang đánh giá nhất quán

Tổ chức có thể sử dụng thang định tính như Thấp, Trung bình, Cao, Rất cao hoặc thang điểm đã được phê duyệt. Mỗi mức cần mô tả tiêu chí cụ thể. Ví dụ, tác động “Cao” có thể được định nghĩa bằng thời gian gián đoạn, số lượng khách hàng, mức tổn thất hoặc nghĩa vụ bị ảnh hưởng. Không nên dùng điểm tổng hợp để che khuất một tác động nghiêm trọng ở một chiều.

## 7. Phân loại tài sản và yêu cầu bảo vệ

Phân loại giúp chuyển nhận định về giá trị và độ nhạy cảm thành yêu cầu xử lý nhất quán. Hệ thống nhãn cần theo chính sách của tổ chức; ví dụ dưới đây chỉ minh họa cách phân tầng.

| Mức phân loại minh họa | Đặc điểm | Ví dụ xử lý cần xem xét |
|---|---|---|
| Công khai | Được phép công bố rộng rãi sau phê duyệt | Kiểm soát tính chính xác và phê duyệt phát hành |
| Nội bộ | Chỉ phục vụ hoạt động nội bộ, không dành cho công chúng | Truy cập nhân viên theo nhu cầu, kiểm soát chia sẻ |
| Mật | Tiết lộ có thể gây tác động đáng kể | Phân quyền chặt, bảo vệ khi lưu và truyền, giám sát truy cập |
| Rất nhạy cảm / Hạn chế cao | Tiết lộ hoặc sửa đổi có thể gây hậu quả nghiêm trọng | Quyền tối thiểu, phê duyệt bổ sung, mã hóa, giám sát và kiểm soát bản sao |

Tổ chức cần định nghĩa tiêu chí, ví dụ và quy tắc xử lý cho từng mức. Việc phân loại không chỉ dựa vào tên tài sản; cùng một hệ thống có thể chứa dữ liệu ở nhiều mức khác nhau. Khi đó, cần xác định cách phân vùng, kiểm soát truy cập và xử lý dữ liệu xuất.

### Liên kết phân loại với kiểm soát

Từ phân loại có thể xác định yêu cầu về:

- Quyền truy cập, xác thực và phân tách nhiệm vụ.
- Mã hóa khi lưu trữ, truyền và sao lưu.
- Ghi nhật ký, giám sát và cảnh báo.
- Chia sẻ nội bộ, bên ngoài và chuyển dữ liệu.
- Lưu giữ, lưu trữ, xóa và tiêu hủy.
- Sao lưu, khôi phục và tính liên tục.
- Bảo vệ vật lý và vận chuyển phương tiện.

Không nên mặc định một nhãn tự động tạo ra kiểm soát hiệu quả. Cần có tiêu chuẩn, quy trình, cấu hình, owner và bằng chứng vận hành để thực hiện yêu cầu.

## 8. Phân tích quan hệ và phụ thuộc giữa các tài sản

Tài sản hiếm khi hoạt động độc lập. Một dịch vụ có thể phụ thuộc vào ứng dụng, cơ sở dữ liệu, mạng, danh tính, DNS, khóa mã hóa, nhà cung cấp, nhân sự và địa điểm. Phân tích quan hệ giúp xác định tác động lan truyền và điểm tập trung.

### Xác định quan hệ

Các quan hệ thường gặp:

- **Sử dụng:** quy trình sử dụng ứng dụng hoặc dữ liệu.
- **Lưu trữ:** dữ liệu được lưu trên cơ sở dữ liệu, kho tệp hoặc nền tảng đám mây.
- **Truy cập:** người dùng, tài khoản dịch vụ hoặc nhà cung cấp truy cập tài sản.
- **Truyền dữ liệu:** thông tin đi qua API, mạng, email hoặc kênh truyền tệp.
- **Phụ thuộc dịch vụ:** ứng dụng cần dịch vụ định danh, DNS, mạng hoặc nền tảng bên ngoài.
- **Quản lý:** owner, custodian hoặc nhà cung cấp chịu trách nhiệm cho một thành phần.
- **Sao lưu và khôi phục:** tài sản phụ thuộc vào kho sao lưu, khóa và quy trình phục hồi.

### Lập bản đồ phụ thuộc

Ví dụ một dịch vụ thanh toán trực tuyến:

```text
Dịch vụ thanh toán
  ├── Ứng dụng thanh toán
  │    ├── API giao dịch
  │    └── Cơ sở dữ liệu giao dịch
  ├── Dịch vụ định danh và xác thực
  ├── Kết nối mạng và DNS
  ├── Khóa mật mã và dịch vụ quản lý khóa
  ├── Nhà cung cấp cổng thanh toán
  ├── Nhóm vận hành và ứng phó sự cố
  └── Sao lưu, giám sát và khôi phục
```

Nếu dịch vụ định danh bị gián đoạn, nhiều ứng dụng có thể không đăng nhập được. Nếu khóa mã hóa bị mất, dữ liệu sao lưu có thể không khôi phục được. Nếu nhà cung cấp thanh toán gặp sự cố, giao dịch có thể bị gián đoạn dù hệ thống nội bộ vẫn hoạt động.

### Tìm điểm lỗi đơn và tập trung phụ thuộc

Điểm lỗi đơn (single point of failure) là thành phần mà sự cố của nó có thể làm gián đoạn toàn bộ hoặc phần lớn chức năng mà không có phương án thay thế đủ hiệu quả. Tập trung phụ thuộc có thể xuất hiện khi nhiều dịch vụ dùng chung một nhà cung cấp, vùng đám mây, kết nối, hệ thống định danh hoặc nhóm chuyên gia.

Không phải mọi phụ thuộc chung đều là điểm lỗi đơn. Cần xác minh dự phòng có độc lập thực sự không, khả năng chuyển đổi đã được kiểm thử chưa, dữ liệu có đồng bộ không và năng lực nhà cung cấp có đáp ứng khi xảy ra sự cố diện rộng không.

### Xem xét phụ thuộc phi kỹ thuật

Một quy trình có thể phụ thuộc vào một chuyên gia duy nhất, một người có quyền phê duyệt, một địa điểm, một nhà vận chuyển hoặc một hợp đồng. Mất người có tri thức hoặc mất quyền truy cập vào hồ sơ có thể gây gián đoạn dù hạ tầng công nghệ vẫn hoạt động.

## 9. Từ tài sản đến kịch bản rủi ro

Danh mục tài sản cho biết tổ chức có gì; phân tích rủi ro cần tiếp tục làm rõ điều gì có thể xảy ra với tài sản và mục tiêu nào bị ảnh hưởng. Không nên coi việc phát hiện một tài sản hoặc một điểm yếu là risk statement hoàn chỉnh.

### Kết hợp tài sản, mối đe dọa và điểm yếu

Một kịch bản thường xem xét:

1. **Tài sản và mục tiêu:** điều gì có giá trị và cần bảo vệ?
2. **Mối đe dọa hoặc nguồn gây hại:** tác nhân, sự kiện hoặc điều kiện nào có thể gây ảnh hưởng?
3. **Điểm yếu hoặc điều kiện phơi nhiễm:** yếu tố nào có thể bị khai thác hoặc làm tăng khả năng sự kiện?
4. **Sự kiện rủi ro:** điều không mong muốn nào có thể xảy ra?
5. **Hậu quả:** ảnh hưởng đến hoạt động, khách hàng, dữ liệu, nghĩa vụ hoặc uy tín như thế nào?
6. **Kiểm soát hiện có:** biện pháp nào đang ngăn ngừa, phát hiện hoặc khắc phục?

Ví dụ, tài sản là dữ liệu giao dịch; mối đe dọa là tài khoản nội bộ bị lạm dụng; điều kiện là quyền ghi quá rộng và thiếu đối soát độc lập; sự kiện là giao dịch bị sửa trái phép; hậu quả là sai lệch thanh toán, khiếu nại và chi phí điều tra.

### Mẫu risk statement

> Do [điều kiện hoặc điểm yếu liên quan đến tài sản], [sự kiện rủi ro] có thể xảy ra đối với [tài sản hoặc hoạt động], dẫn đến [hậu quả] và ảnh hưởng đến [mục tiêu].

Ví dụ:

> Do kho tài liệu thiết kế được chia sẻ bằng liên kết rộng và quyền truy cập của nhà cung cấp chưa được rà soát khi kết thúc dự án, người không còn nhu cầu có thể tiếp tục truy cập hoặc tải bản vẽ sản phẩm, dẫn đến tiết lộ bí mật kinh doanh và ảnh hưởng đến lợi thế cạnh tranh.

Tuyên bố cần được xác nhận với owner và các bên liên quan. Nếu nguyên nhân hoặc hậu quả chưa có bằng chứng, ghi rõ giả định và nhiệm vụ xác minh.

### Một tài sản có thể có nhiều kịch bản

Một cơ sở dữ liệu có thể chịu rủi ro tiết lộ, sửa đổi, xóa, gián đoạn hoặc không khôi phục được. Các kịch bản này có thể có khả năng xảy ra, tác động, kiểm soát và chủ sở hữu khác nhau. Nên tách thành các risk statement riêng khi cần đánh giá hoặc xử lý khác nhau.

### Một kịch bản có thể ảnh hưởng nhiều tài sản

Một sự cố nhà cung cấp định danh có thể ảnh hưởng nhiều ứng dụng và dịch vụ. Cần ghi tài sản trực tiếp bị ảnh hưởng, các phụ thuộc lan truyền và mục tiêu kinh doanh chịu tác động. Không nên chỉ ghi tài sản nơi sự cố được phát hiện đầu tiên.

## 10. Quy trình phân tích tài sản từng bước

Có thể sử dụng quy trình sau để thực hiện phân tích có cấu trúc và đưa kết quả vào hoạt động quản trị rủi ro.

### Bước 1: Xác định mục tiêu và phạm vi

Chọn quy trình, dịch vụ, đơn vị hoặc hệ thống cần phân tích. Ghi mục tiêu kinh doanh, ranh giới, pháp nhân, địa điểm, đối tượng và các phụ thuộc ngoài phạm vi.

### Bước 2: Thu thập danh mục và nguồn thông tin

Rà soát CMDB, danh mục dữ liệu, ứng dụng, thiết bị, hợp đồng, sơ đồ kiến trúc, hồ sơ mua sắm và tài liệu vận hành. Ghi nguồn, thời điểm và giới hạn của từng nguồn.

### Bước 3: Xác minh tài sản với owner

Phỏng vấn chủ sở hữu nghiệp vụ, information owner, data owner, system owner và người vận hành. Xác nhận mục đích, phạm vi, trạng thái, owner, custodian và bên sử dụng.

### Bước 4: Phân loại và đánh giá giá trị

Đánh giá tính bí mật, toàn vẹn, sẵn sàng, khả năng truy vết, quyền riêng tư và tác động nghiệp vụ. Đối chiếu nghĩa vụ và tiêu chí phân loại của tổ chức.

### Bước 5: Xác định vị trí, bản sao và luồng thông tin

Ghi nơi tạo, truy cập, xử lý, lưu trữ, sao lưu, chia sẻ và tiêu hủy. Xem xét bản sao, tệp xuất, môi trường thử nghiệm và truy cập hỗ trợ từ xa.

### Bước 6: Lập bản đồ quan hệ và phụ thuộc

Liên kết tài sản với quy trình, ứng dụng, hạ tầng, danh tính, nhân sự, địa điểm và nhà cung cấp. Xác định điểm lỗi đơn, phụ thuộc chung và phương án dự phòng.

### Bước 7: Xác định mối đe dọa, điểm yếu và kiểm soát

Xem xét các nguồn gây hại, điều kiện phơi nhiễm, kiểm soát hiện có và bằng chứng vận hành. Ghi khoảng trống hoặc thông tin cần xác minh.

### Bước 8: Xây dựng kịch bản rủi ro

Chuyển phân tích thành risk statement có điều kiện, sự kiện và hậu quả. Liên kết với mục tiêu, tài sản, owner và kiểm soát.

### Bước 9: Xác nhận, ưu tiên và chuyển tiếp

Xác nhận danh mục với owner, ưu tiên tài sản theo tác động và mức độ phụ thuộc, đưa kịch bản vào hồ sơ rủi ro để đánh giá khả năng xảy ra và tác động theo phương pháp của tổ chức.

### Bước 10: Duy trì và cập nhật

Thiết lập chu kỳ rà soát và sự kiện kích hoạt cập nhật. Khi tài sản mới được tạo, chuyển hệ thống, thay owner, đổi nhà cung cấp hoặc ngừng sử dụng, cần cập nhật danh mục, quan hệ và hồ sơ rủi ro liên quan.

## 11. Ưu tiên tài sản và tập trung nguồn lực

Không phải tài sản nào cũng cần cùng mức độ phân tích hoặc kiểm soát. Ưu tiên cần phản ánh tác động, mức phơi nhiễm và khả năng lan truyền.

### Các yếu tố ưu tiên

- Mức ảnh hưởng đến dịch vụ và mục tiêu kinh doanh.
- Độ nhạy cảm và loại dữ liệu được xử lý.
- Tác động đến khách hàng, nhân viên, đối tác và an toàn con người.
- Nghĩa vụ pháp lý, hợp đồng và giấy phép.
- Mức độ phụ thuộc của nhiều quy trình hoặc dịch vụ.
- Khả năng thay thế, thời gian khôi phục và phương án dự phòng.
- Mức phơi nhiễm với mạng, người dùng, nhà cung cấp và môi trường bên ngoài.
- Lịch sử sự cố, điểm yếu và hiệu quả kiểm soát.

### Ví dụ thang ưu tiên

| Mức | Đặc điểm minh họa | Hướng xử lý |
|---|---|---|
| Rất cao | Tài sản hỗ trợ dịch vụ trọng yếu, xử lý dữ liệu rất nhạy cảm hoặc có tác động nghiêm trọng nếu mất kiểm soát | Xác nhận owner, phụ thuộc và kiểm soát; ưu tiên đánh giá rủi ro và kế hoạch phục hồi |
| Cao | Tài sản quan trọng với hoạt động, khách hàng hoặc nghĩa vụ | Đánh giá theo chu kỳ phù hợp, theo dõi thay đổi và khoảng trống |
| Trung bình | Tài sản hỗ trợ hoạt động có thể thay thế hoặc phục hồi trong giới hạn chấp nhận | Duy trì danh mục và kiểm soát cơ bản; xem xét khi có thay đổi |
| Thấp | Tài sản ít ảnh hưởng, không chứa thông tin nhạy cảm và dễ thay thế | Quản lý theo quy trình chuẩn, rà soát khi trạng thái thay đổi |

Đây là ví dụ, không phải thang đo bắt buộc. Tổ chức cần định nghĩa ngưỡng, tiêu chí và cấp phê duyệt. Một tài sản có thể có mức ưu tiên cao do nghĩa vụ bắt buộc hoặc phụ thuộc chung dù giá trị trực tiếp không lớn.

### Tránh chỉ xếp hạng theo giá trị tài chính

Một thiết bị có giá thay thế thấp vẫn có thể là điểm lỗi đơn. Một tài liệu không có chi phí tạo lập lớn có thể chứa bí mật kinh doanh hoặc bằng chứng pháp lý quan trọng. Cần xem xét cả tác động phi tài chính và khả năng lan truyền.

## 12. Tình huống thực hành: phân tích tài sản của nền tảng bán hàng trực tuyến

Một doanh nghiệp bán lẻ vận hành nền tảng bán hàng qua website và ứng dụng di động. Quy trình gồm tiếp nhận đơn, thanh toán, quản lý kho, giao hàng và hỗ trợ khách hàng. Dịch vụ sử dụng nền tảng đám mây, cổng thanh toán bên ngoài, nhà vận chuyển và hệ thống CRM.

### Nhận diện tài sản

| Tài sản | Nhóm | Owner hoặc đầu mối | Mục đích và giá trị |
|---|---|---|---|
| Dữ liệu khách hàng | Thông tin | Lãnh đạo nghiệp vụ khách hàng / data owner | Hỗ trợ giao dịch, chăm sóc và xử lý yêu cầu |
| Dữ liệu đơn hàng | Thông tin | Chủ sở hữu quy trình đơn hàng | Ghi nhận sản phẩm, số lượng, giá và trạng thái |
| Nền tảng thương mại điện tử | Ứng dụng / dịch vụ | Chủ sở hữu sản phẩm số | Tiếp nhận và xử lý đơn hàng |
| Cơ sở dữ liệu giao dịch | Dữ liệu / hạ tầng | Data owner và system owner theo phạm vi | Lưu thông tin giao dịch và trạng thái |
| Dịch vụ định danh | Dịch vụ hỗ trợ | Chủ sở hữu IAM | Xác thực người dùng và nhân viên |
| Cổng thanh toán | Nhà cung cấp / dịch vụ | Chủ sở hữu thanh toán và vendor owner | Xử lý giao dịch thanh toán |
| Dịch vụ vận chuyển | Nhà cung cấp / dịch vụ | Chủ sở hữu logistics | Nhận và giao hàng |
| Tài khoản quản trị | Danh tính | Chủ sở hữu hệ thống / IAM | Quản trị cấu hình và vận hành |
| Nhật ký và hồ sơ đối soát | Hồ sơ / bằng chứng | Tài chính và vận hành | Điều tra, truy vết và xác nhận giao dịch |

Danh sách này là điểm bắt đầu. Cần xác minh owner chính thức, phạm vi hợp đồng, vùng dữ liệu, nhà thầu phụ, bản sao lưu và các môi trường thử nghiệm.

### Đánh giá giá trị và yêu cầu bảo vệ

Dữ liệu khách hàng có thể cần tính bí mật cao; dữ liệu đơn hàng và giao dịch cần toàn vẹn và khả năng truy vết cao; nền tảng bán hàng và dịch vụ định danh cần sẵn sàng để duy trì hoạt động. Nhật ký và hồ sơ đối soát cần được bảo vệ khỏi sửa đổi và lưu theo thời hạn phù hợp.

### Lập bản đồ phụ thuộc

Website phụ thuộc vào DNS, CDN, nền tảng đám mây và dịch vụ định danh. Quy trình thanh toán phụ thuộc vào cổng thanh toán và tích hợp API. Quản lý kho phụ thuộc vào dữ liệu đơn hàng và kết nối đến hệ thống kho. Dịch vụ chăm sóc khách hàng phụ thuộc vào CRM và dữ liệu khách hàng.

Nếu cổng thanh toán ngừng hoạt động, khách hàng có thể không hoàn tất giao dịch dù website vẫn truy cập được. Nếu dịch vụ định danh bị lỗi, nhân viên có thể không truy cập được các công cụ vận hành. Nếu dữ liệu đơn hàng bị sửa sai, hậu quả có thể lan sang kho, vận chuyển, thanh toán và báo cáo.

### Xây dựng kịch bản rủi ro

Ví dụ:

> Do quyền truy cập vào cơ sở dữ liệu đơn hàng chưa được phân tách đầy đủ giữa tài khoản ứng dụng và tài khoản quản trị, tài khoản bị chiếm quyền có thể sửa đổi thông tin giao dịch, dẫn đến giao hàng sai, đối soát không chính xác, khiếu nại khách hàng và tổn thất tài chính.

Kịch bản cần được đánh giá với bằng chứng về phân quyền, cấu hình, nhật ký, quy trình thay đổi và khả năng khôi phục. Owner nghiệp vụ xác nhận hậu quả; system owner và an toàn thông tin xác minh điều kiện kỹ thuật; risk owner theo dõi đánh giá và hành động.

## 13. Quản lý tài sản trong vòng đời

Danh mục tài sản không phải tài liệu tạo một lần rồi để nguyên. Tài sản thay đổi khi được đề xuất, mua sắm, triển khai, di chuyển, chia sẻ, nâng cấp, chuyển giao hoặc ngừng sử dụng.

| Giai đoạn | Việc cần thực hiện | Bằng chứng có thể lưu |
|---|---|---|
| Đề xuất / mua sắm | Xác định mục đích, owner, dữ liệu, nhà cung cấp và yêu cầu bảo vệ | Đề xuất, đánh giá rủi ro, hồ sơ mua sắm |
| Tiếp nhận / đăng ký | Gán mã, ghi thuộc tính, vị trí, trạng thái và owner | Bản ghi danh mục, biên bản bàn giao |
| Triển khai / cấu hình | Xác nhận phạm vi, phân loại, quyền, kiểm soát và phụ thuộc | Tài liệu kiến trúc, cấu hình và phê duyệt |
| Vận hành / thay đổi | Cập nhật owner, phiên bản, luồng dữ liệu, vị trí và kiểm soát | Nhật ký thay đổi, đánh giá tác động, rà soát danh mục |
| Chuyển giao / thuê ngoài | Đánh giá bên nhận, hợp đồng, quyền truy cập và trách nhiệm | Hợp đồng, hồ sơ nhà cung cấp, phê duyệt chia sẻ |
| Sao lưu / khôi phục | Duy trì bản sao, khóa, khả năng khôi phục và thứ tự ưu tiên | Lịch sao lưu, kết quả kiểm thử, kế hoạch phục hồi |
| Ngừng sử dụng | Thu hồi quyền, xóa dữ liệu, tiêu hủy phương tiện và cập nhật phụ thuộc | Biên bản thu hồi, xác nhận xóa, nhật ký và cập nhật danh mục |

### Sự kiện kích hoạt rà soát tài sản

- Ra mắt ứng dụng, dịch vụ hoặc tập dữ liệu mới.
- Thay đổi owner, đơn vị vận hành hoặc mục đích sử dụng.
- Di chuyển hệ thống, thay vùng lưu trữ hoặc thay nhà cung cấp.
- Thêm luồng dữ liệu, API, tài khoản dịch vụ hoặc nhà thầu phụ.
- Sự cố, phát hiện kiểm toán hoặc kết quả kiểm thử cho thấy danh mục thiếu.
- Thay đổi phân loại, nghĩa vụ lưu giữ hoặc yêu cầu bảo vệ.
- Ngừng hệ thống nhưng còn dữ liệu, bản sao, tài khoản hoặc kết nối.

## 14. Bằng chứng và chất lượng dữ liệu tài sản

Một danh mục chỉ đáng tin cậy khi thông tin có nguồn gốc, được xác minh và cập nhật. Bằng chứng có thể gồm:

- Danh mục tài sản và lịch sử thay đổi.
- Xác nhận của owner hoặc steward.
- Sơ đồ kiến trúc, sơ đồ mạng và sơ đồ luồng dữ liệu.
- CMDB, kết quả khám phá thiết bị và danh mục ứng dụng.
- Hợp đồng, hồ sơ mua sắm và đánh giá nhà cung cấp.
- Hồ sơ phân loại, đánh giá tác động và lịch lưu giữ.
- Danh sách quyền truy cập, cấu hình và nhật ký.
- Kết quả kiểm thử sao lưu, khôi phục và diễn tập.
- Hồ sơ ngừng sử dụng, thu hồi quyền và tiêu hủy.

### Tiêu chí chất lượng danh mục

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| Đầy đủ | Các tài sản quan trọng, bản sao và phụ thuộc đã được ghi nhận chưa? |
| Chính xác | Tên, loại, owner, vị trí và trạng thái có đúng thực tế không? |
| Duy nhất | Có bản ghi trùng hoặc định danh không rõ không? |
| Cập nhật | Thông tin có được xác nhận theo chu kỳ hoặc sau thay đổi không? |
| Có trách nhiệm | Mỗi tài sản quan trọng có owner và đầu mối vận hành không? |
| Có thể truy xuất | Có nguồn và bằng chứng để xác minh thuộc tính không? |
| Có liên kết | Tài sản có được nối với quy trình, rủi ro, kiểm soát và nhà cung cấp không? |

### Chỉ số theo dõi

Tổ chức có thể theo dõi tỷ lệ tài sản trọng yếu có owner, tỷ lệ bản ghi được xác nhận đúng hạn, số tài sản không rõ trạng thái, số ứng dụng chưa có owner, tỷ lệ tài sản có phân loại, số phụ thuộc nhà cung cấp chưa được đánh giá và số tài sản ngừng sử dụng còn quyền truy cập. Mỗi chỉ số cần định nghĩa, mẫu số, nguồn dữ liệu, tần suất và người chịu trách nhiệm.

Không nên tối ưu số lượng bản ghi mà bỏ qua chất lượng. Một danh mục có nhiều dòng nhưng thiếu owner, phân loại hoặc phụ thuộc sẽ khó hỗ trợ quyết định rủi ro.

## 15. Vai trò và trách nhiệm trong phân tích tài sản

Phân tích tài sản cần phối hợp giữa người hiểu giá trị nghiệp vụ và người hiểu cách tài sản được lưu trữ, xử lý và bảo vệ.

| Vai trò | Trách nhiệm |
|---|---|
| Business / Process owner | Xác định mục tiêu, hoạt động, tác động và mức độ quan trọng của tài sản đối với nghiệp vụ |
| Information owner / Data owner | Xác định mục đích, giá trị, phân loại, quyền sử dụng và yêu cầu xử lý thông tin |
| System owner | Quản lý phạm vi, cấu hình, vận hành và phụ thuộc của hệ thống |
| Custodian / IT Operations | Duy trì bản ghi kỹ thuật, vị trí, cấu hình, sao lưu, khôi phục và vận hành |
| Asset manager / CMDB owner | Quản lý quy tắc danh mục, định danh, chất lượng và vòng đời bản ghi |
| Information security / Risk | Điều phối phương pháp, phân tích mối đe dọa, điểm yếu, kiểm soát và kịch bản rủi ro |
| Procurement / Vendor manager | Cung cấp thông tin hợp đồng, nhà cung cấp, dịch vụ và phụ thuộc |
| Legal / Privacy / Compliance | Tư vấn nghĩa vụ, quyền riêng tư, lưu giữ và yêu cầu chuyên ngành |
| Internal audit / Assurance | Đánh giá độc lập tính đầy đủ và độ tin cậy của danh mục, kiểm soát và bằng chứng |

Một người có thể đảm nhiệm nhiều vai trò nhưng cần xác định rõ ai chịu trách nhiệm cuối cùng. Bộ phận IT không nên tự quyết định giá trị nghiệp vụ hoặc mức chấp nhận rủi ro thay cho owner; owner cũng cần dựa vào chuyên môn kỹ thuật và pháp lý khi xác định yêu cầu bảo vệ.

## 16. Những sai lầm thường gặp

**Chỉ coi thiết bị và phần mềm là tài sản.** Dữ liệu, quy trình, danh tính, con người, hồ sơ, tri thức và nhà cung cấp cũng có thể tạo ra giá trị hoặc rủi ro. Cần xem xét tài sản theo mục tiêu và hoạt động.

**Đánh giá giá trị theo giá mua hoặc chi phí thay thế.** Chi phí là một yếu tố, nhưng hậu quả về khách hàng, vận hành, nghĩa vụ, bí mật và uy tín có thể lớn hơn nhiều.

**Không có owner rõ ràng.** Danh mục thiếu owner khiến việc phân loại, phê duyệt truy cập và xử lý rủi ro không có người chịu trách nhiệm. Cần chỉ định vai trò và phạm vi cụ thể.

**Gộp tài sản logic với nơi lưu trữ.** Một tập dữ liệu có thể có nhiều bản sao và vị trí. Cần phân biệt tài sản thông tin với hệ thống, kho lưu và bản sao nhưng vẫn liên kết chúng.

**Bỏ qua tài sản phi chính thức.** Bảng tính cá nhân, email, thư mục chia sẻ và dịch vụ SaaS không được đăng ký có thể chứa thông tin quan trọng. Cần kết hợp phỏng vấn, khám phá và rà soát mua sắm.

**Không ghi nhận phụ thuộc.** Một ứng dụng có thể phụ thuộc vào IAM, DNS, nhà cung cấp hoặc chuyên gia duy nhất. Chỉ phân tích từng tài sản riêng lẻ sẽ bỏ qua tác động lan truyền.

**Dùng một mức bảo vệ cho mọi tài sản.** Mức kiểm soát cần phù hợp với giá trị, độ nhạy cảm, mục đích, nghĩa vụ và rủi ro. Cần có tiêu chí phân loại nhất quán.

**Tin tuyệt đối vào công cụ khám phá.** Công cụ có thể bỏ sót tài sản phi kỹ thuật, dịch vụ đám mây hoặc thiết bị ngoài mạng. Kết quả cần được xác minh với owner và nguồn khác.

**Không cập nhật khi tài sản thay đổi.** Tài sản có thể được di chuyển, chia sẻ, đổi owner hoặc ngừng sử dụng. Cần gắn cập nhật danh mục với quy trình mua sắm, thay đổi và kết thúc dịch vụ.

**Coi danh mục là kết quả cuối cùng của nhận diện rủi ro.** Danh mục chỉ mô tả tài sản. Cần tiếp tục phân tích mối đe dọa, điểm yếu, sự kiện, hậu quả và kiểm soát để hình thành kịch bản rủi ro.

## 17. Câu hỏi tự kiểm tra

1. Tài sản chính và tài sản hỗ trợ khác nhau như thế nào? Hãy nêu ví dụ trong dịch vụ thanh toán.
2. Vì sao dữ liệu, quy trình, con người và nhà cung cấp cũng cần được xem là tài sản?
3. Những thuộc tính nào nên có trong một danh mục tài sản phục vụ quản trị rủi ro?
4. Phân biệt information owner, system owner và custodian.
5. Vì sao giá mua hoặc chi phí thay thế không đủ để xác định mức độ quan trọng của tài sản?
6. Hãy mô tả cách lập bản đồ phụ thuộc của một ứng dụng bán hàng trực tuyến.
7. Chuyển tình huống “tài khoản nhà cung cấp còn quyền sau khi kết thúc hợp đồng” thành một kịch bản rủi ro gắn với tài sản.
8. Những sự kiện nào cần kích hoạt cập nhật danh mục tài sản?
9. Làm thế nào để xác minh tài sản được phát hiện bởi công cụ kỹ thuật nhưng chưa có trong danh mục chính thức?

## Kết luận

Phân tích tài sản giúp tổ chức hiểu điều gì tạo giá trị, cần được bảo vệ ở mức nào, ai chịu trách nhiệm và những phụ thuộc nào có thể làm rủi ro lan rộng. Một danh mục hữu ích cần nhận diện cả tài sản thông tin, quy trình, ứng dụng, hạ tầng, danh tính, con người, cơ sở vật chất và nhà cung cấp; đồng thời ghi nhận mục đích, owner, phân loại, vị trí, trạng thái và quan hệ. Khi giá trị được đánh giá theo tác động nghiệp vụ và yêu cầu bảo vệ, tổ chức có thể chuyển thông tin tài sản thành kịch bản rủi ro có căn cứ, ưu tiên kiểm soát và duy trì hồ sơ cập nhật trong suốt vòng đời.
