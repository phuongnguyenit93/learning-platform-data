# Risk ID và phân loại

Risk ID (mã định danh rủi ro) là mã duy nhất dùng để nhận diện và truy xuất một hồ sơ rủi ro trong suốt vòng đời quản lý. Phân loại rủi ro là cách sắp xếp hồ sơ theo các nhóm và thuộc tính đã được tổ chức thống nhất để hỗ trợ phân tích, tổng hợp, ưu tiên và báo cáo.

Trong module **SECURITY_GOVERNANCE_RISK**, Risk ID và taxonomy giúp kết nối rủi ro với tài sản, quy trình, nghĩa vụ, kiểm soát, chủ sở hữu và kế hoạch xử lý. Một mã ổn định giúp các bên nói về cùng một rủi ro qua nhiều lần đánh giá; một taxonomy rõ ràng giúp lãnh đạo nhận biết rủi ro tập trung ở đâu, nguyên nhân nào lặp lại và nhóm kiểm soát nào cần được cải thiện.

Mã định danh và phân loại có hai mục đích khác nhau. Risk ID trả lời “đây là hồ sơ rủi ro nào?”. Taxonomy trả lời “rủi ro này thuộc nhóm nào và có những đặc điểm gì?”. Mã không thay thế mô tả kịch bản, đánh giá hay quyết định xử lý; nhãn phân loại cũng không thay thế việc phân tích nguyên nhân và hậu quả.

## 1. Vì sao cần Risk ID và taxonomy?

Khi số lượng rủi ro tăng, việc quản lý bằng tên tự do hoặc bảng tính rời rạc dễ tạo ra trùng lặp, khó truy xuất và báo cáo thiếu nhất quán. Cùng một rủi ro có thể được ghi dưới nhiều tên; một rủi ro có thể đổi chủ sở hữu hoặc mức đánh giá nhưng không ai biết đó là hồ sơ cũ hay một rủi ro mới.

Risk ID và taxonomy hỗ trợ:

- Nhận diện duy nhất từng hồ sơ rủi ro và tránh nhầm lẫn giữa các bản ghi.
- Theo dõi thay đổi, đánh giá, phê duyệt và hành động qua thời gian.
- Liên kết rủi ro với tài sản, quy trình, nghĩa vụ, kiểm soát, sự cố và phát hiện.
- Nhận diện rủi ro trùng lặp hoặc có chung nguyên nhân.
- Tổng hợp rủi ro theo lĩnh vực, nguồn phát sinh, loại tác động hoặc đơn vị.
- So sánh xu hướng giữa các kỳ mà không phụ thuộc vào cách đặt tên.
- Hỗ trợ báo cáo cho chủ sở hữu rủi ro, lãnh đạo và chức năng giám sát.
- Xác định nơi cần ưu tiên nguồn lực và cải thiện kiểm soát.

Một Risk ID được quản lý tốt nên tồn tại ổn định ngay cả khi tên rủi ro, chủ sở hữu, mức độ, nhóm phân loại hoặc trạng thái thay đổi. Nếu mỗi lần đánh giá lại đều tạo mã mới, tổ chức sẽ mất lịch sử và khó biết rủi ro đã giảm, tăng hay chỉ được ghi lại theo cách khác.

## 2. Phân biệt rủi ro với sự cố, vấn đề, phát hiện và kiểm soát

Trước khi cấp mã, cần xác định đối tượng đang được ghi nhận là gì. Các đối tượng quản trị có liên quan nhưng không nên dùng chung một loại ID.

| Đối tượng | Ý nghĩa | Ví dụ mã |
|---|---|---|
| Risk | Kịch bản bất định có thể ảnh hưởng mục tiêu | **RSK-001245** |
| Incident | Sự kiện đã xảy ra cần được xử lý | **INC-000872** |
| Issue/problem | Vấn đề hoặc điểm yếu đã tồn tại cần khắc phục | **ISS-000311** |
| Audit finding | Phát hiện từ hoạt động đánh giá hoặc kiểm toán | **FND-000094** |
| Control | Biện pháp kiểm soát được thiết kế hoặc vận hành | **CTL-000208** |
| Asset | Tài sản được quản lý | **AST-000571** |
| Treatment action | Hành động trong kế hoạch xử lý rủi ro | **ACT-000456** |

Ví dụ, một cuộc tấn công ransomware đã làm gián đoạn hệ thống là một incident. Khả năng hệ thống trọng yếu bị mã hóa hoặc mất khả năng phục hồi trong tương lai là risk. Việc máy chủ chưa được vá là issue hoặc điểm yếu. Quy trình sao lưu và khôi phục là control. Kế hoạch kiểm thử bản sao lưu là treatment action nếu được lập để xử lý một rủi ro cụ thể.

Một incident có thể làm phát sinh hoặc thay đổi nhiều hồ sơ rủi ro. Một risk có thể liên quan đến nhiều incident trong các thời điểm khác nhau. Liên kết các đối tượng bằng tham chiếu riêng giúp duy trì quan hệ mà không trộn lẫn trạng thái và trách nhiệm.

## 3. Nguyên tắc thiết kế Risk ID

Một mã định danh tốt cần đáp ứng các nguyên tắc sau:

1. **Duy nhất:** không có hai hồ sơ đang hoặc đã tồn tại dùng cùng một mã trong phạm vi quản lý.
2. **Ổn định:** mã không thay đổi khi tên, chủ sở hữu, mức rủi ro hoặc nhóm phân loại thay đổi.
3. **Không tái sử dụng:** mã của hồ sơ đã đóng hoặc lưu trữ không được cấp cho rủi ro mới.
4. **Dễ đọc và trao đổi:** người dùng có thể trích dẫn mã trong báo cáo, cuộc họp và hệ thống liên quan.
5. **Không mang ý nghĩa biến động:** tránh mã hóa mức độ rủi ro, trạng thái hoặc chủ sở hữu vào ID.
6. **Có thể mở rộng:** định dạng hỗ trợ tăng số lượng hồ sơ và tích hợp hệ thống.
7. **Không chứa dữ liệu nhạy cảm:** không đưa tên cá nhân, khách hàng, địa chỉ hoặc thông tin bí mật vào mã.
8. **Có quản trị:** quy định rõ ai tạo, ai kiểm tra, cách xử lý trùng mã và cách lưu lịch sử.

Mã định danh nên là khóa tham chiếu, không phải nơi chứa mọi thuộc tính của rủi ro. Những thông tin như mức độ cao/thấp, phòng ban, năm đánh giá hoặc loại rủi ro có thể thay đổi và nên được lưu ở trường dữ liệu riêng.

## 4. Chọn cấu trúc mã phù hợp

Tổ chức có thể chọn mã tuần tự đơn giản hoặc mã có tiền tố. Ví dụ:

~~~text
RSK-000001
RSK-000002
RSK-000003
~~~

Trong đó RSK biểu thị hồ sơ rủi ro và phần số là số thứ tự duy nhất. Đây là cấu trúc dễ đọc, ít phụ thuộc vào taxonomy và có thể sử dụng lâu dài.

Một số tổ chức dùng mã có phạm vi:

~~~text
SEC-RSK-000123
ORG-RSK-001245
~~~

Tiền tố chỉ nên thể hiện phạm vi hoặc loại bản ghi nếu quy ước đó ổn định. Không nên đưa nhóm phân loại biến động vào ID, chẳng hạn CYBER-HIGH-2026-001, vì rủi ro có thể được phân loại lại, mức độ có thể thay đổi và hồ sơ vẫn cần giữ cùng mã.

| Cấu trúc | Ưu điểm | Hạn chế |
|---|---|---|
| RSK-000123 | Đơn giản, ổn định, dễ dùng | Cần tra cứu hồ sơ để biết nội dung |
| ORG-RSK-000123 | Hữu ích khi có nhiều đơn vị hoặc hệ thống | Cần quản trị tiền tố thống nhất |
| UUID hoặc GUID | Xác suất trùng rất thấp, phù hợp tích hợp | Khó đọc và trao đổi bằng lời |
| Mã ghép nhóm + số | Có thể thuận tiện khi nhóm ổn định | Dễ lỗi thời khi taxonomy hoặc cơ cấu thay đổi |

Với tổ chức có nhiều hệ thống, có thể dùng một ID kỹ thuật duy nhất ở backend và một mã hiển thị ngắn cho người dùng. Hai mã phải được liên kết ổn định, không tạo ra hai danh tính độc lập cho cùng một hồ sơ.

## 5. Những thông tin không nên nhúng vào Risk ID

Tránh đưa các thuộc tính có thể thay đổi vào mã:

- **Mức độ:** HIGH, MEDIUM, LOW có thể thay đổi sau đánh giá hoặc xử lý.
- **Trạng thái:** OPEN, CLOSED, ACCEPTED thay đổi theo vòng đời.
- **Chủ sở hữu:** nhân sự có thể chuyển vị trí hoặc bàn giao.
- **Đơn vị:** cơ cấu tổ chức có thể được tái cấu trúc.
- **Năm đánh giá:** một rủi ro có thể tồn tại qua nhiều năm.
- **Nhóm taxonomy:** phân loại có thể được điều chỉnh khi hiểu biết thay đổi.
- **Tên tài sản:** một kịch bản có thể liên quan nhiều tài sản hoặc tài sản có thể được thay thế.

Ví dụ, hồ sơ RSK-HIGH-IT-2026-004 sẽ gây khó khăn khi rủi ro giảm xuống trung bình, chuyển từ IT sang đơn vị nghiệp vụ hoặc được đánh giá lại năm sau. Mã ổn định RSK-001245 giúp giữ nguyên lịch sử; các thuộc tính được cập nhật ở các trường riêng.

## 6. Quy tắc cấp, quản lý và bảo toàn mã

Quy trình cấp ID cần được quản lý tập trung hoặc thông qua cơ chế tự động bảo đảm tính duy nhất.

Một quy trình cơ bản:

1. Người đề xuất gửi mô tả rủi ro và thông tin tối thiểu.
2. Đầu mối quản lý rủi ro kiểm tra xem hồ sơ đã tồn tại hay chưa.
3. Xác định đối tượng là risk, incident, issue hay finding.
4. Nếu là rủi ro mới, hệ thống cấp ID tiếp theo hoặc tạo định danh duy nhất.
5. Ghi ID vào sổ đăng ký và xác định người tạo, ngày tạo, nguồn đề xuất.
6. Liên kết hồ sơ với tài sản, quy trình, nghĩa vụ và các đối tượng liên quan.
7. Duy trì ID qua các lần đánh giá, chuyển giao, xử lý và đóng hồ sơ.
8. Lưu lịch sử nếu hồ sơ được hợp nhất, tách hoặc thay thế.

Không nên để nhiều nhóm tự tăng số thứ tự độc lập nếu họ cùng ghi vào một risk register. Nếu có nhiều nguồn tạo hồ sơ, cần dùng một dịch vụ cấp mã, khóa duy nhất của cơ sở dữ liệu hoặc quy trình phân vùng mã được quản lý. Kiểm tra thủ công bằng cách nhìn số cuối có thể thất bại khi hai nhóm tạo hồ sơ đồng thời.

Mã đã cấp nhưng hồ sơ bị hủy do nhập nhầm nên được giữ trong lịch sử với trạng thái phù hợp hoặc đánh dấu không sử dụng. Không xóa dấu vết rồi cấp lại mã đó cho hồ sơ khác.

## 7. Khi nào tạo Risk ID mới?

Tạo ID mới khi tổ chức xác định có một kịch bản rủi ro độc lập cần được theo dõi, có thể có chủ sở hữu, đánh giá, kiểm soát hoặc quyết định xử lý riêng.

Các trường hợp thường cần ID mới:

- Một kịch bản có nguyên nhân hoặc sự kiện khác biệt rõ và cần quản lý riêng.
- Một rủi ro mới được nhận diện từ thay đổi hệ thống, quy trình, nhà cung cấp hoặc nghĩa vụ.
- Một rủi ro đã đóng xuất hiện lại trong bối cảnh mới với kịch bản và quyết định mới, theo quy tắc của tổ chức.
- Một phần rủi ro được tách ra vì có mức tác động, chủ sở hữu hoặc phương án xử lý khác biệt đáng kể.
- Một nguồn rủi ro mới tạo ra hậu quả độc lập cần đánh giá riêng.

Không nhất thiết tạo ID mới chỉ vì:

- Mức độ rủi ro thay đổi.
- Chủ sở hữu được bàn giao.
- Tên hoặc cách diễn đạt được làm rõ.
- Nhóm phân loại được cập nhật.
- Biện pháp xử lý hoặc thời hạn thay đổi.
- Có thêm incident liên quan nhưng kịch bản rủi ro vẫn là cùng một hồ sơ.

Quyết định tạo mới hay cập nhật hồ sơ hiện tại cần dựa trên khả năng quản lý độc lập và nhu cầu báo cáo, tránh nhân bản rủi ro chỉ vì mỗi đơn vị dùng cách diễn đạt khác nhau.

## 8. Hợp nhất, tách và liên kết hồ sơ rủi ro

Khi phát hiện nhiều hồ sơ mô tả cùng một kịch bản, tổ chức cần xem xét hợp nhất. Khi một hồ sơ chứa nhiều kịch bản có chủ sở hữu hoặc cách xử lý khác nhau, có thể cần tách.

**Hợp nhất:** chọn một hồ sơ chính, giữ lại ID chính và ghi liên kết từ các ID cũ đến ID được giữ. Lưu lý do, người phê duyệt, ngày thực hiện và lịch sử đánh giá. Không xóa hồ sơ cũ như thể nó chưa từng tồn tại.

**Tách:** tạo ID mới cho từng hồ sơ được tách, ghi ID nguồn và giải thích phần kịch bản, tài sản hoặc hậu quả được tách ra. Lịch sử cũ cần chỉ ra thời điểm và lý do tách.

**Liên kết:** hai rủi ro có thể có quan hệ phụ thuộc hoặc cùng nguyên nhân nhưng vẫn cần hồ sơ riêng. Dùng trường quan hệ như related_risk_ids, parent_risk_id hoặc dependency để thể hiện mối liên hệ.

Ví dụ, “mất dữ liệu khách hàng” và “gián đoạn hệ thống CRM” có thể cùng bắt nguồn từ lỗi nhà cung cấp nhưng có hậu quả, kiểm soát và người chịu trách nhiệm khác nhau. Không nên hợp nhất chỉ vì cùng một nguồn phát sinh nếu việc quản lý riêng giúp quyết định tốt hơn.

## 9. Taxonomy rủi ro là gì?

Risk taxonomy là hệ thống nhóm, định nghĩa và thuộc tính dùng để phân loại rủi ro theo một cấu trúc thống nhất. Taxonomy giúp người dùng ghi nhận rủi ro theo cùng một ngôn ngữ và cho phép tổng hợp theo nhiều góc nhìn.

Một taxonomy có thể có:

- **Nhóm cấp cao:** các miền rủi ro lớn, phục vụ quản trị và báo cáo.
- **Nhóm con:** chủ đề chi tiết hơn trong từng miền.
- **Định nghĩa:** mô tả ranh giới và nội dung của từng nhóm.
- **Quy tắc gán nhãn:** cách chọn nhóm chính và nhãn phụ.
- **Ví dụ bao gồm/loại trừ:** giúp người ghi nhận áp dụng nhất quán.
- **Chủ sở hữu taxonomy:** người chịu trách nhiệm duy trì và phê duyệt thay đổi.
- **Phiên bản và lịch sử:** ghi nhận khi nhóm hoặc định nghĩa thay đổi.

Taxonomy không phải danh sách tên rủi ro có sẵn. Nó là cấu trúc phân loại giúp sắp xếp các kịch bản rủi ro thực tế. Không nên ép mọi hồ sơ vào một nhóm duy nhất nếu tổ chức cần nhiều chiều thông tin; thay vào đó, chọn một nhóm chính và các nhãn phụ theo quy tắc.

## 10. Các nhóm rủi ro cấp cao thường dùng

Tổ chức có thể thiết kế taxonomy theo mô hình hoạt động và mục tiêu. Ví dụ trong quản trị rủi ro an toàn thông tin:

| Nhóm cấp cao | Phạm vi điển hình | Ví dụ |
|---|---|---|
| Governance và chiến lược | Định hướng, giám sát, khẩu vị và trách nhiệm | Không có thẩm quyền rõ cho quyết định chấp nhận rủi ro |
| Con người và tổ chức | Nhân sự, nhận thức, phân quyền và hành vi | Nhân viên chia sẻ thông tin sai đối tượng |
| Quy trình và vận hành | Quy trình, thay đổi, phê duyệt và xử lý công việc | Thay đổi hệ thống không được kiểm thử |
| Công nghệ và an ninh mạng | Hạ tầng, ứng dụng, mạng, định danh và lỗ hổng | Tài khoản quản trị bị chiếm quyền |
| Dữ liệu và quyền riêng tư | Thu thập, sử dụng, chia sẻ, lưu giữ và xóa dữ liệu | Dữ liệu cá nhân bị truy cập ngoài mục đích |
| Bên thứ ba và chuỗi cung ứng | Nhà cung cấp, thuê ngoài và phụ thuộc dịch vụ | Nhà cung cấp SaaS ngừng hoạt động |
| Tuân thủ và pháp lý | Pháp luật, giấy phép, hợp đồng và chính sách | Không đáp ứng nghĩa vụ thông báo sự cố |
| Liên tục và khả năng phục hồi | Sao lưu, khôi phục, dự phòng và gián đoạn | Không thể khôi phục dữ liệu trong RTO |
| Vật lý và môi trường | Địa điểm, thiết bị, nguồn điện và điều kiện môi trường | Cháy hoặc mất điện tại phòng máy |

Đây là cấu trúc tham khảo. Tổ chức có thể gộp hoặc tách nhóm để phù hợp quy mô, ngành và yêu cầu báo cáo. Cần tránh tạo quá nhiều nhóm nhỏ khiến người dùng khó chọn và dữ liệu bị phân mảnh.

## 11. Phân loại theo nhiều chiều

Một rủi ro có thể được nhìn từ nhiều góc độ. Một trường category duy nhất thường không đủ cho phân tích sâu. Có thể dùng các chiều độc lập:

| Chiều phân loại | Câu hỏi | Ví dụ giá trị |
|---|---|---|
| Miền rủi ro | Rủi ro thuộc lĩnh vực nào? | Công nghệ, dữ liệu, tuân thủ, bên thứ ba |
| Nguồn phát sinh | Rủi ro đến từ đâu? | Nội bộ, bên ngoài, nhà cung cấp, môi trường |
| Nguyên nhân | Điều kiện nào có thể dẫn đến sự kiện? | Lỗi cấu hình, thiếu giám sát, thiếu năng lực |
| Sự kiện | Điều gì có thể xảy ra? | Chiếm quyền, lộ dữ liệu, gián đoạn |
| Loại tác động | Mục tiêu nào bị ảnh hưởng? | Bí mật, toàn vẹn, sẵn sàng, pháp lý, tài chính |
| Tài sản/quy trình | Đối tượng nào chịu ảnh hưởng? | Dữ liệu khách hàng, CRM, xử lý thanh toán |
| Phạm vi | Rủi ro xảy ra ở đâu hoặc với ai? | Đơn vị, địa điểm, khu vực, nhóm khách hàng |
| Thời hạn | Khi nào rủi ro có thể phát sinh hoặc cần xử lý? | Ngắn hạn, trung hạn, dài hạn |
| Trạng thái xử lý | Đang ở giai đoạn nào? | Mới ghi nhận, đánh giá, xử lý, chấp nhận, đóng |
| Mức đánh giá | Mức rủi ro theo phương pháp là gì? | Thấp, trung bình, cao, rất cao |

Các chiều này không nên trộn vào cùng một danh sách. “Bên thứ ba” là nguồn hoặc miền rủi ro; “rò rỉ dữ liệu” là sự kiện; “cao” là mức đánh giá; “đang xử lý” là trạng thái. Nếu taxonomy gộp chúng thành các nhãn ngang hàng, việc lọc và báo cáo sẽ thiếu nhất quán.

## 12. Phân loại theo nguồn, nguyên nhân, sự kiện và hậu quả

Bốn yếu tố này có quan hệ nhưng trả lời các câu hỏi khác nhau:

- **Nguồn:** tác nhân hoặc môi trường nơi rủi ro bắt nguồn, ví dụ nhân viên, đối tượng tấn công, nhà cung cấp hoặc thiên tai.
- **Nguyên nhân:** điều kiện hoặc điểm yếu góp phần tạo ra sự kiện, ví dụ MFA chưa bật, quy trình thiếu bước phê duyệt hoặc thiết bị không được vá.
- **Sự kiện:** điều có thể xảy ra, ví dụ tài khoản bị chiếm quyền hoặc dịch vụ bị gián đoạn.
- **Hậu quả:** tác động đến mục tiêu, ví dụ dữ liệu bị lộ, giao dịch bị dừng hoặc nghĩa vụ bị vi phạm.

Ví dụ:

> Nhà cung cấp dịch vụ (nguồn) vận hành hệ thống với một thành phần chưa được dự phòng (nguyên nhân/điều kiện). Thành phần đó ngừng hoạt động (sự kiện), khiến dịch vụ khách hàng không thể xử lý giao dịch trong thời hạn cam kết (hậu quả).

Việc tách các yếu tố giúp tổ chức chọn kiểm soát đúng chỗ. Kiểm soát nhà cung cấp xử lý nguồn và trách nhiệm; dự phòng xử lý điểm yếu; giám sát phát hiện sự kiện; kế hoạch liên tục giảm hậu quả.

## 13. Phân loại theo CIA và loại tác động

Trong an toàn thông tin, có thể gắn nhãn theo thuộc tính bị ảnh hưởng:

- **Confidentiality:** nguy cơ thông tin bị tiết lộ cho chủ thể không được phép.
- **Integrity:** nguy cơ thông tin hoặc hệ thống bị sửa đổi, phá hủy hoặc xử lý sai.
- **Availability:** nguy cơ thông tin hoặc dịch vụ không thể sử dụng khi cần.

Ngoài CIA, có thể phân loại tác động theo các mục tiêu khác:

- Tài chính.
- Pháp lý và tuân thủ.
- Hợp đồng và mức dịch vụ.
- Hoạt động nghiệp vụ.
- Khách hàng và quyền lợi cá nhân.
- Uy tín và niềm tin.
- An toàn con người.
- Chiến lược và khả năng cạnh tranh.

Một hồ sơ có thể có nhiều nhãn tác động. Ví dụ ransomware có thể ảnh hưởng availability do hệ thống ngừng hoạt động, integrity nếu dữ liệu bị thay đổi và confidentiality nếu kẻ tấn công đánh cắp dữ liệu trước khi mã hóa. Cần ghi các tác động thực sự có liên quan và không suy ra tất cả thuộc tính đều bị ảnh hưởng trong mọi trường hợp.

## 14. Chọn nhóm chính và nhãn phụ

Để báo cáo nhất quán, mỗi rủi ro nên có một nhóm chính theo taxonomy, đồng thời có thể có nhiều nhãn phụ.

**Nhóm chính** thể hiện miền quản trị phù hợp nhất với nguyên nhân hoặc trách nhiệm chính của hồ sơ. **Nhãn phụ** thể hiện các chiều liên quan như CIA, nguồn, tài sản, nghĩa vụ, quy trình hoặc loại tác động.

Ví dụ, rủi ro nhà cung cấp SaaS bị xâm nhập có thể có:

- Nhóm chính: Bên thứ ba và chuỗi cung ứng.
- Nhãn phụ: Công nghệ/an ninh mạng; dữ liệu và quyền riêng tư.
- Nguồn: Nhà cung cấp.
- Sự kiện: Tài khoản hỗ trợ bị chiếm quyền.
- Tác động: Confidentiality và integrity.
- Tài sản: Dữ liệu khách hàng, CRM.
- Nghĩa vụ liên quan: Điều khoản bảo mật và xử lý dữ liệu.

Quy tắc chọn nhóm chính cần dựa trên câu hỏi: “Đơn vị hoặc chức năng nào chịu trách nhiệm quản lý rủi ro này ở cấp chính?”. Nếu nhiều đơn vị cùng chịu trách nhiệm, hãy chỉ định Risk owner và các bên phối hợp; không giải quyết sự mơ hồ bằng cách gán nhiều nhóm chính.

## 15. Viết mô tả rủi ro nhất quán

Tên rủi ro nên ngắn, thể hiện kịch bản và tránh dùng một nhãn quá rộng. Mô tả chi tiết nên nêu nguyên nhân, sự kiện và hậu quả.

Cấu trúc gợi ý:

**Do [nguyên nhân/điều kiện], [sự kiện] có thể xảy ra đối với [tài sản/quy trình], dẫn đến [hậu quả đối với mục tiêu].**

Ví dụ chưa tốt:

- “Rủi ro an ninh mạng”.
- “Hệ thống yếu”.
- “Không tuân thủ”.
- “Rủi ro nhà cung cấp”.

Ví dụ rõ hơn:

- “Do tài khoản quản trị chưa được bảo vệ bằng xác thực tăng cường và quyền truy cập chưa được rà soát, kẻ tấn công có thể chiếm quyền quản trị CRM, dẫn đến truy cập và xuất dữ liệu khách hàng trái phép.”
- “Do dịch vụ định danh tập trung không có phương án dự phòng đã kiểm thử, sự cố tại nhà cung cấp có thể làm nhiều ứng dụng nội bộ không thể đăng nhập, gây gián đoạn quy trình xử lý đơn hàng.”
- “Do quy trình tiếp nhận thông báo sự cố từ nhà cung cấp chưa có đầu mối dự phòng, tổ chức có thể không đánh giá và thông báo đúng hạn theo cam kết áp dụng.”

Một mô tả tốt có thể được đánh giá và xử lý. Không nên đưa giải pháp vào tên rủi ro, ví dụ “Cần triển khai MFA”; đó là hành động xử lý, không phải kịch bản rủi ro.

## 16. Phân biệt phân loại với chấm điểm rủi ro

Taxonomy trả lời rủi ro thuộc nhóm nào; risk assessment xác định khả năng xảy ra, tác động và mức rủi ro theo phương pháp đã chọn. Hai hoạt động liên quan nhưng không thay thế nhau.

| Thuộc tính | Taxonomy/classification | Risk assessment |
|---|---|---|
| Mục đích | Sắp xếp và tổng hợp | Ước lượng mức phơi lộ và ưu tiên |
| Giá trị | Nhóm, loại, nhãn, thuộc tính | Likelihood, impact, inherent/residual rating |
| Thay đổi khi nào? | Khi hiểu biết hoặc cấu trúc phân loại thay đổi | Khi kịch bản, kiểm soát, dữ liệu hoặc bối cảnh thay đổi |
| Ví dụ | Bên thứ ba; availability; dữ liệu khách hàng | Khả năng có thể; tác động cao; residual risk trung bình |

Không nên dùng tên nhóm như “rủi ro cao” hoặc “rủi ro thấp” trong taxonomy. Mức độ là kết quả đánh giá và có thể thay đổi. Cũng không nên giả định một nhóm taxonomy luôn có mức độ cao hơn nhóm khác; mức rủi ro phải dựa trên kịch bản và tiêu chí.

## 17. Liên kết Risk ID với tài sản, quy trình, nghĩa vụ và kiểm soát

Risk register cần cho phép truy xuất mối liên hệ giữa rủi ro và các đối tượng quản trị. Mối liên hệ thường là nhiều-nhiều:

- Một rủi ro có thể ảnh hưởng nhiều tài sản và quy trình.
- Một tài sản có thể chịu nhiều kịch bản rủi ro.
- Một nghĩa vụ có thể liên quan nhiều rủi ro.
- Một kiểm soát có thể giảm nhiều rủi ro.
- Một rủi ro có thể cần nhiều kiểm soát và hành động xử lý.
- Một incident có thể liên quan đến nhiều hồ sơ rủi ro.

Nên dùng ID riêng cho từng đối tượng và trường tham chiếu để liên kết. Không nhúng Asset ID hoặc Control ID vào Risk ID, vì các quan hệ có thể thay đổi khi tài sản được thay thế hoặc kiểm soát được thiết kế lại.

Ví dụ cấu trúc dữ liệu:

~~~yaml
risk_id: RSK-001245
title: Chiếm quyền tài khoản CRM và xuất dữ liệu khách hàng
primary_category: technology_cyber
secondary_tags:
  - data_privacy
  - third_party
  - confidentiality
asset_ids:
  - AST-000571
process_ids:
  - PRC-000018
obligation_ids:
  - OBL-000042
control_ids:
  - CTL-000208
risk_owner: business_system_owner
status: under_treatment
~~~

Đây là ví dụ minh họa cấu trúc trường, không phải định dạng bắt buộc cho mọi hệ thống. Tổ chức cần thống nhất tên trường, giá trị cho phép và cách quản lý quan hệ.

## 18. Quản lý taxonomy và phiên bản

Taxonomy cần được duy trì có kiểm soát. Nếu nhóm hoặc định nghĩa thay đổi tùy tiện, dữ liệu lịch sử sẽ khó so sánh.

Chủ sở hữu taxonomy nên quản lý:

- Tên, mã và định nghĩa của từng nhóm.
- Nhóm cha, nhóm con và quy tắc kế thừa.
- Điều kiện bao gồm và loại trừ.
- Ví dụ điển hình và các trường hợp dễ nhầm.
- Phiên bản, ngày hiệu lực và lịch sử thay đổi.
- Cách chuyển đổi hồ sơ cũ sang taxonomy mới.
- Người đề xuất, người rà soát và cấp phê duyệt.

Khi thay đổi taxonomy, cần đánh giá tác động đến báo cáo, dashboard, quy trình nhập liệu và tích hợp hệ thống. Có thể giữ nhãn lịch sử và tạo bảng ánh xạ sang taxonomy mới để so sánh qua thời gian.

Không nên đổi nghĩa một mã nhóm đang được sử dụng mà không tăng phiên bản hoặc ghi lịch sử. Nếu một nhóm được tách thành hai nhóm con, hồ sơ cũ cần được rà soát để xác định cách chuyển đổi; không tự động phân loại tất cả theo một nhánh nếu thiếu thông tin.

## 19. Phát hiện và xử lý rủi ro trùng lặp

Trùng lặp thường xảy ra khi các đơn vị ghi cùng kịch bản bằng ngôn ngữ khác nhau hoặc ghi nhận cùng một vấn đề ở nhiều cấp.

Dấu hiệu có thể gồm:

- Tên khác nhau nhưng nguyên nhân, sự kiện và hậu quả giống nhau.
- Cùng tài sản và cùng quy trình chịu ảnh hưởng.
- Cùng kiểm soát và kế hoạch xử lý.
- Cùng Risk owner hoặc đơn vị chịu trách nhiệm.
- Các hồ sơ được tạo từ cùng một incident hoặc phát hiện.

Tuy nhiên, hai rủi ro cùng nhóm không nhất thiết trùng nhau. Ví dụ, “mất kết nối WAN” và “nhà cung cấp DNS ngừng hoạt động” đều có thể ảnh hưởng availability nhưng có nguyên nhân, kiểm soát và phương án xử lý khác nhau.

Quy trình xử lý trùng lặp:

1. So sánh kịch bản, nguyên nhân, sự kiện, hậu quả và phạm vi.
2. Xác định hồ sơ nào là chính hoặc liệu có cần quản lý riêng.
3. Tham vấn các Risk owner liên quan.
4. Quyết định giữ riêng, hợp nhất hoặc tạo quan hệ cha-con.
5. Lưu lý do, người phê duyệt và lịch sử.
6. Cập nhật liên kết trong báo cáo và hệ thống liên quan.

Không xóa hồ sơ trùng mà không giữ dấu vết. Các tham chiếu cũ cần chuyển hướng đến hồ sơ chính để người dùng vẫn truy xuất được.

## 20. Cấu trúc tối thiểu của một risk register

Risk register (sổ đăng ký rủi ro) là nơi lưu hồ sơ có kiểm soát. Cấu trúc cần đủ để nhận diện, phân loại, đánh giá, giao trách nhiệm và theo dõi.

| Nhóm trường | Trường tham khảo | Mục đích |
|---|---|---|
| Định danh | Risk ID, tên rủi ro | Nhận diện duy nhất và dễ tìm |
| Mô tả | Nguyên nhân, sự kiện, hậu quả | Hiểu kịch bản |
| Phân loại | Nhóm chính, nhãn phụ, nguồn, CIA | Tổng hợp và phân tích |
| Phạm vi | Tài sản, quy trình, đơn vị, địa điểm | Xác định đối tượng chịu ảnh hưởng |
| Trách nhiệm | Risk owner, người phối hợp | Giao trách nhiệm |
| Đánh giá | Inherent likelihood/impact/rating | Ghi mức rủi ro trước kiểm soát |
| Kiểm soát | Control ID, tình trạng, bằng chứng | Hiểu biện pháp hiện hữu |
| Đánh giá còn lại | Residual likelihood/impact/rating | Ghi mức sau kiểm soát |
| Xử lý | Treatment option, action, due date | Theo dõi hành động |
| Quyết định | Approval, acceptance, exception | Ghi nhận thẩm quyền |
| Trạng thái | New, assessed, under treatment, accepted, closed | Quản lý vòng đời |
| Lịch sử | Created date, updated date, review date, version | Truy xuất thay đổi |

Không nhất thiết mọi tổ chức phải dùng đúng các tên trường trên. Cần chọn trường theo phương pháp quản lý, bảo đảm các trường bắt buộc không bị bỏ trống và người dùng hiểu cách nhập.

## 21. Ví dụ hồ sơ risk register hoàn chỉnh

Bảng sau minh họa cách Risk ID và taxonomy được sử dụng cùng các thông tin đánh giá. Các mức và mã là dữ liệu giả định để hướng dẫn cách ghi.

| Trường | Giá trị minh họa |
|---|---|
| Risk ID | **RSK-001245** |
| Tên | Chiếm quyền tài khoản CRM và xuất dữ liệu khách hàng |
| Mô tả | Do tài khoản chưa được bảo vệ đầy đủ và quyền xuất dữ liệu quá rộng, kẻ tấn công có thể chiếm quyền truy cập CRM, dẫn đến lộ dữ liệu khách hàng |
| Nhóm chính | Công nghệ và an ninh mạng |
| Nhãn phụ | Dữ liệu/quyền riêng tư; bên thứ ba; confidentiality |
| Nguồn | Đối tượng tấn công bên ngoài |
| Nguyên nhân | MFA chưa bao phủ đầy đủ; quyền xuất dữ liệu chưa được rà soát |
| Sự kiện | Tài khoản bị chiếm quyền và dữ liệu bị truy cập hoặc xuất trái phép |
| Hậu quả | Ảnh hưởng quyền riêng tư, nghĩa vụ hợp đồng, chi phí xử lý và uy tín |
| Tài sản | AST-000571 – dữ liệu khách hàng/CRM |
| Risk owner | Chủ sở hữu nghiệp vụ CRM |
| Kiểm soát liên quan | CTL-000208 – MFA; CTL-000209 – giám sát xuất dữ liệu |
| Inherent rating | Cao |
| Residual rating | Trung bình, sau khi xác minh kiểm soát |
| Treatment | Giảm thiểu |
| Trạng thái | Đang xử lý |
| Ngày rà soát | Theo chu kỳ do tổ chức quy định |

Mô tả rủi ro cho phép người đọc hiểu nguyên nhân, sự kiện và hậu quả. Nhóm chính phục vụ báo cáo; nhãn phụ giúp xem rủi ro từ các góc nhìn khác. Risk ID giữ nguyên khi mức đánh giá hoặc trạng thái thay đổi.

## 22. Ví dụ phân loại các kịch bản trong governance và risk

| Risk ID | Kịch bản | Nhóm chính | Nhãn phụ | Loại tác động |
|---|---|---|---|---|
| RSK-001101 | Tài khoản quản trị bị chiếm quyền do thiếu kiểm soát xác thực | Công nghệ/an ninh mạng | IAM, confidentiality, integrity | Dữ liệu và hệ thống |
| RSK-001102 | Nhà cung cấp SaaS ngừng hoạt động trong giờ cao điểm | Bên thứ ba/chuỗi cung ứng | Availability, continuity | Hoạt động và hợp đồng |
| RSK-001103 | Dữ liệu cá nhân được chia sẻ ngoài mục đích đã xác định | Dữ liệu/quyền riêng tư | Compliance, confidentiality | Pháp lý và khách hàng |
| RSK-001104 | Quyết định chấp nhận rủi ro không có bằng chứng thẩm quyền | Governance/chiến lược | Accountability, compliance | Quản trị và kiểm toán |
| RSK-001105 | Bản sao lưu không thể khôi phục khi hệ thống chính gặp sự cố | Liên tục/phục hồi | Availability, data integrity | Hoạt động và tài chính |

Ví dụ cho thấy nhóm chính khác nhau nhưng có thể dùng các nhãn phụ giống nhau. Rủi ro RSK-001102 và RSK-001105 đều ảnh hưởng availability nhưng cần quản lý riêng vì nguyên nhân và biện pháp xử lý khác nhau.

## 23. Báo cáo và tổng hợp theo taxonomy

Taxonomy giúp tạo các góc nhìn báo cáo khác nhau:

- Số lượng và mức độ rủi ro theo nhóm chính.
- Rủi ro cao hoặc vượt khẩu vị theo đơn vị và Risk owner.
- Rủi ro liên quan đến tài sản trọng yếu.
- Rủi ro có chung nguồn, nguyên nhân hoặc nhà cung cấp.
- Rủi ro liên quan đến nghĩa vụ pháp lý và hợp đồng.
- Rủi ro đang xử lý quá hạn hoặc chưa có kiểm soát.
- Residual risk theo nhóm tác động CIA.
- Xu hướng mở mới, tăng mức, giảm mức, hợp nhất và đóng hồ sơ.

Không nên chỉ đếm số lượng rủi ro trong mỗi nhóm. Một nhóm có nhiều hồ sơ mức thấp không nhất thiết quan trọng hơn nhóm có một rủi ro nghiêm trọng. Báo cáo nên kết hợp số lượng, mức độ, mức tập trung, xu hướng, tác động và trạng thái xử lý.

Khi so sánh giữa các kỳ, cần kiểm tra taxonomy và định nghĩa có thay đổi không. Nếu nhóm được tách hoặc đổi tên, báo cáo cần giải thích cách ánh xạ dữ liệu lịch sử để tránh tạo ra xu hướng giả.

## 24. Chỉ số chất lượng Risk ID và phân loại

Có thể theo dõi chất lượng dữ liệu risk register bằng các chỉ số:

| Chỉ số | Cách hiểu | Mục đích |
|---|---|---|
| Tỷ lệ hồ sơ có Risk ID duy nhất | Số hồ sơ có mã hợp lệ trên tổng hồ sơ | Phát hiện bản ghi thiếu hoặc trùng mã |
| Tỷ lệ hồ sơ có nhóm chính | Hồ sơ được gán nhóm chính hợp lệ | Đánh giá mức đầy đủ phân loại |
| Tỷ lệ nhãn phụ theo quy tắc | Hồ sơ có nhãn phụ hợp lệ khi cần | Đánh giá tính nhất quán đa chiều |
| Tỷ lệ mô tả đủ nguyên nhân-sự kiện-hậu quả | Hồ sơ đáp ứng cấu trúc mô tả | Đánh giá chất lượng kịch bản |
| Số hồ sơ nghi trùng | Bản ghi có dấu hiệu trùng lặp | Ưu tiên rà soát |
| Tỷ lệ hồ sơ có Risk owner | Hồ sơ có người chịu trách nhiệm | Đánh giá phân công |
| Tỷ lệ hồ sơ được rà soát đúng hạn | Hồ sơ cập nhật theo chu kỳ | Đánh giá tính thời sự |
| Tỷ lệ thay đổi taxonomy có lịch sử | Thay đổi được phê duyệt và ghi nhận | Đánh giá quản trị taxonomy |

Mỗi chỉ số cần có định nghĩa, công thức, nguồn dữ liệu, người chịu trách nhiệm và ngưỡng hành động. Ví dụ, tỷ lệ có nhóm chính cao không bảo đảm taxonomy tốt nếu người dùng chọn nhóm tùy tiện hoặc định nghĩa nhóm chồng lấn.

## 25. Vai trò và trách nhiệm quản lý Risk ID và taxonomy

| Vai trò | Trách nhiệm |
|---|---|
| Risk methodology/taxonomy owner | Duy trì định nghĩa, quy tắc phân loại và phiên bản taxonomy |
| Risk register administrator | Quản lý cấp mã, kiểm tra trùng lặp, quyền truy cập và chất lượng dữ liệu |
| Risk owner | Xác nhận mô tả, phạm vi, phân loại và cập nhật đánh giá |
| Asset/System owner | Cung cấp thông tin tài sản, hệ thống và phụ thuộc |
| Compliance/legal | Hỗ trợ phân loại nghĩa vụ và xác định phạm vi áp dụng |
| Control owner | Liên kết kiểm soát và cung cấp bằng chứng |
| Đơn vị đề xuất | Gửi thông tin đầy đủ và phản hồi khi cần làm rõ |
| Lãnh đạo/cấp quản trị | Phê duyệt phương pháp và thay đổi taxonomy trọng yếu |
| Internal audit | Đánh giá độc lập chất lượng quản trị và độ tin cậy của risk register |

Một người có thể kiêm nhiều vai trò trong tổ chức nhỏ, nhưng quyền tạo, sửa, phê duyệt và xóa dữ liệu cần được kiểm soát. Các thay đổi quan trọng như hợp nhất, tách hoặc đóng hồ sơ rủi ro nên có dấu vết và người phê duyệt phù hợp.

## 26. Những sai lầm thường gặp

- Dùng tên rủi ro làm ID và thay mã mỗi khi mô tả được sửa.
- Đưa mức độ, trạng thái, chủ sở hữu hoặc năm vào ID.
- Tái sử dụng mã của hồ sơ đã đóng.
- Cho nhiều nhóm tự cấp số mà không có cơ chế duy nhất.
- Dùng Risk ID cho incident, issue, control và finding.
- Tạo mã mới cho mọi thay đổi mức độ hoặc chủ sở hữu.
- Hợp nhất hai rủi ro chỉ vì cùng nhóm taxonomy.
- Gộp nguồn, nguyên nhân, sự kiện, hậu quả và mức đánh giá vào một trường.
- Tạo quá nhiều nhóm nhỏ hoặc định nghĩa chồng lấn.
- Không quy định nhóm chính và nhãn phụ.
- Phân loại theo người ghi thay vì tiêu chí đã thống nhất.
- Không lưu lịch sử khi hợp nhất, tách hoặc đổi taxonomy.
- Chỉ đếm số lượng hồ sơ mà không kiểm tra chất lượng mô tả và trách nhiệm.
- Để các trường liên kết đến tài sản, nghĩa vụ và kiểm soát ở dạng văn bản tự do khó truy xuất.

## 27. Quy trình thực hành tạo Risk ID và phân loại

Một quy trình có thể thực hiện theo thứ tự:

1. Tiếp nhận đề xuất và xác định đối tượng đang ghi nhận.
2. Kiểm tra hồ sơ hiện có để phát hiện kịch bản trùng hoặc liên quan.
3. Viết mô tả theo cấu trúc nguyên nhân – sự kiện – hậu quả.
4. Xác định phạm vi, tài sản, quy trình và các bên liên quan.
5. Cấp Risk ID duy nhất theo quy tắc.
6. Chọn nhóm chính theo taxonomy.
7. Gán nhãn phụ theo các chiều nguồn, nguyên nhân, CIA, tác động và nghĩa vụ.
8. Chỉ định Risk owner và các bên phối hợp.
9. Liên kết tài sản, nghĩa vụ, kiểm soát, incident hoặc finding có liên quan.
10. Chuyển hồ sơ sang bước đánh giá và xử lý theo phương pháp của tổ chức.
11. Kiểm tra chất lượng dữ liệu, lưu lịch sử và đưa vào báo cáo.
12. Rà soát định kỳ để phát hiện hồ sơ trùng, thiếu thông tin hoặc phân loại lỗi thời.

~~~mermaid
flowchart TD
    A[Tiếp nhận đề xuất rủi ro] --> B[Xác định loại bản ghi]
    B --> C[Kiểm tra hồ sơ trùng hoặc liên quan]
    C --> D[Viết kịch bản nguyên nhân-sự kiện-hậu quả]
    D --> E{Rủi ro mới độc lập?}
    E -->|Không| F[Cập nhật hoặc liên kết hồ sơ hiện có]
    E -->|Có| G[Cấp Risk ID duy nhất]
    G --> H[Chọn nhóm chính và nhãn phụ]
    H --> I[Liên kết tài sản, nghĩa vụ, kiểm soát]
    I --> J[Chỉ định Risk owner]
    J --> K[Đánh giá, xử lý và theo dõi]
    F --> K
    K --> L[Rà soát chất lượng và lịch sử]
~~~

Quy trình cần quy định ai có quyền cấp ID, ai xác nhận phân loại và khi nào phải trình phê duyệt. Nếu hồ sơ chưa đủ thông tin, có thể lưu ở trạng thái cần bổ sung theo quy tắc nội bộ; không nên gán phân loại hoặc mức đánh giá tùy tiện để hoàn tất biểu mẫu.

## 28. Danh sách tự rà soát

| Câu hỏi | Điều cần xác minh |
|---|---|
| Đối tượng được ghi nhận có thực sự là risk không? | Phân biệt với incident, issue, finding, control và action |
| Risk ID có duy nhất và ổn định không? | Không trùng, không tái sử dụng, không chứa thuộc tính biến động |
| Mô tả có nêu nguyên nhân, sự kiện và hậu quả không? | Kịch bản cụ thể, có thể đánh giá và xử lý |
| Nhóm chính có phù hợp không? | Theo định nghĩa và quy tắc taxonomy |
| Nhãn phụ có dùng đúng chiều không? | Tách nguồn, nguyên nhân, CIA, tác động, phạm vi và trạng thái |
| Có Risk owner không? | Người chịu trách nhiệm và thẩm quyền rõ |
| Liên kết có thể truy xuất không? | Asset ID, obligation ID, control ID và tham chiếu liên quan |
| Có hồ sơ trùng hoặc quan hệ cần ghi nhận không? | Giữ riêng, hợp nhất, tách hoặc liên kết có lý do |
| Thay đổi có lịch sử không? | Người sửa, thời điểm, lý do và phê duyệt |
| Taxonomy có phiên bản và chủ sở hữu không? | Định nghĩa, nhóm cha-con và lịch sử |
| Báo cáo có phản ánh mức độ và xu hướng không? | Không chỉ đếm số hồ sơ theo nhóm |
| Dữ liệu có được rà soát định kỳ không? | Hồ sơ thiếu, trùng hoặc lỗi thời được xử lý |

## 29. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích vai trò của Risk ID và risk taxonomy trong quản lý rủi ro.
2. Phân biệt risk với incident, issue, finding, control, asset và treatment action.
3. Thiết kế mã định danh duy nhất, ổn định và không chứa thuộc tính biến động.
4. Xác định khi nào tạo ID mới, cập nhật, liên kết, hợp nhất hoặc tách hồ sơ.
5. Giải thích cấu trúc taxonomy và cách phân loại đa chiều.
6. Phân biệt miền rủi ro, nguồn, nguyên nhân, sự kiện, hậu quả và mức đánh giá.
7. Viết mô tả rủi ro theo cấu trúc nguyên nhân – sự kiện – hậu quả.
8. Liên kết hồ sơ với tài sản, quy trình, nghĩa vụ và kiểm soát.
9. Duy trì phiên bản taxonomy và lịch sử thay đổi.
10. Sử dụng chỉ số và danh sách rà soát để nâng cao chất lượng risk register.

Risk ID ổn định giúp tổ chức theo dõi một rủi ro qua toàn bộ vòng đời; taxonomy nhất quán giúp nhìn thấy mối liên hệ và xu hướng giữa nhiều hồ sơ. Khi mã, mô tả, phân loại, trách nhiệm và liên kết được quản lý có kiểm soát, risk register trở thành nguồn thông tin đáng tin cậy để hỗ trợ quyết định, ưu tiên xử lý và giải trình về quản trị rủi ro an toàn thông tin.
