# Operational impact

## 1. Tác động vận hành là gì?

**Operational impact (tác động vận hành)** là mức độ một sự kiện ảnh hưởng tới khả năng thực hiện, duy trì và khôi phục **quy trình nghiệp vụ** của tổ chức. Trong bảo vệ dữ liệu, sự kiện đó có thể là rò rỉ, sử dụng sai mục đích, sửa đổi trái phép, mất dữ liệu, mất khả năng truy cập, xóa nhầm hoặc một thay đổi kiểm soát khiến dữ liệu hợp lệ không còn được sử dụng đúng lúc.

Ví dụ, nếu cơ sở dữ liệu đơn hàng bị gián đoạn, nhân viên kho có thể không in được phiếu giao, khách hàng không xem được trạng thái, bộ phận chăm sóc không tra cứu được đơn và đội vận hành phải đối soát thủ công sau khi dịch vụ phục hồi. **Tác động vận hành** không chỉ là số phút database ngừng hoạt động: nó còn bao gồm giao dịch bị trì hoãn, dữ liệu bị lệch, việc khôi phục và nhân lực phải huy động để hoàn tất quy trình.

Trong chương **Tác động bảo mật** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, đánh giá operational impact giúp xác định mức phân loại và mức ưu tiên kiểm soát đối với dữ liệu. Module tập trung vào kiểm kê, nhãn nhạy cảm, mục đích và phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. Một quyết định giữ hay loại bỏ dữ liệu cần xét cả **rủi ro bảo mật** lẫn **nhu cầu duy trì hoạt động hợp lệ**.

Sau bài học, người học có thể:

1. Phân biệt tác động vận hành với **mức phân loại dữ liệu**, **khả năng xảy ra** và **rủi ro còn lại**.
2. Nhận diện tác động lên quy trình, dữ liệu, khách hàng, đối tác, nhân sự, chi phí khôi phục và nghĩa vụ liên quan.
3. Phân tích tác động của sự cố **bí mật, toàn vẹn, sẵn sàng**, cũng như xóa hoặc lưu giữ dữ liệu sai cách.
4. Dùng data inventory, data map và **Business Impact Analysis (BIA)** để nối dữ liệu với hoạt động nghiệp vụ quan trọng.
5. Hiểu các chỉ tiêu **MTPD, RTO, RPO** và cách chúng ảnh hưởng tới thiết kế backup, phục hồi, retention và tối thiểu hóa.
6. Xây dựng kịch bản đánh giá, lựa chọn kiểm soát, ghi bằng chứng và kiểm thử khả năng phục hồi.

## 2. Phân biệt impact, classification và risk

Ba khái niệm thường được sử dụng cùng nhau nhưng giải quyết những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Kết quả điển hình |
| --- | --- | --- |
| **Operational impact** | Nếu dữ liệu hoặc hệ thống bị ảnh hưởng, hoạt động nghiệp vụ nào bị gián đoạn, sai lệch hoặc phải khôi phục? | Tác động lên giao hàng, thanh toán, hỗ trợ, đối soát, thời gian phục hồi và chi phí |
| **Data classification** | Nếu tài sản dữ liệu bị lộ, sai lệch, mất hoặc dùng sai, hậu quả nghiêm trọng tới mức nào? | Nhãn Công khai, Nội bộ, Mật, Hạn chế nghiêm ngặt theo chính sách |
| **Likelihood** | Trong bối cảnh đe dọa và kiểm soát hiện tại, sự kiện có khả năng xảy ra đến đâu? | Đánh giá định tính hoặc ước lượng có căn cứ |
| **Risk** | Kết hợp khả năng xảy ra với hậu quả của một kịch bản cụ thể thì cần ưu tiên xử lý thế nào? | Mức ưu tiên, chủ sở hữu rủi ro, quyết định giảm thiểu hoặc xử lý |
| **Residual risk** | Sau khi các kiểm soát đã được triển khai và kiểm chứng, còn rủi ro gì? | Mức rủi ro sau kiểm soát và quyết định xử lý còn lại |

Một bảng đơn hàng có thể cần mức bảo vệ cao vì **sai lệch địa chỉ hoặc trạng thái thanh toán gây tác động vận hành lớn**, ngay cả khi bảng đó không chứa nhóm dữ liệu cá nhân đặc biệt theo quy định quyền riêng tư. Ngược lại, một tập dữ liệu sức khỏe nhỏ có thể gây tổn hại rất nghiêm trọng cho cá nhân khi lộ dù không làm ngừng một dịch vụ kỹ thuật.

**Không lấy xác suất thấp để hạ nhãn dữ liệu một cách tự động.** Nhãn bảo vệ nên xét hậu quả có căn cứ của việc dữ liệu bị xâm phạm; mức rủi ro của từng kịch bản mới kết hợp thêm khả năng xảy ra và hiệu quả kiểm soát. Đồng thời không được chỉ nhìn tác động vận hành mà bỏ qua thiệt hại với cá nhân, pháp lý, tài chính hoặc uy tín.

## 3. Những con đường tạo tác động vận hành

Một sự cố dữ liệu có thể ảnh hưởng hoạt động theo nhiều cách, ngay cả khi không có máy chủ nào “sập”.

| Đường tác động | Ví dụ | Hệ quả vận hành cần xem xét |
| --- | --- | --- |
| **Gián đoạn dịch vụ** | Không đọc được bảng lịch hẹn hoặc kho đơn hàng | Không tiếp nhận/giao dịch được; hàng đợi công việc tăng; phải khôi phục |
| **Sai lệch quyết định** | Số tài khoản nhận tiền hoặc địa chỉ giao bị chỉnh sửa | Giao sai, chuyển tiền sai, phải xác minh và đối soát |
| **Dữ liệu bị rò rỉ** | Xuất danh sách liên hệ khách hàng trái phép | Khóa quyền, điều tra, xử lý khiếu nại, thông báo theo nghĩa vụ áp dụng |
| **Mất dữ liệu hoặc mất bản ghi lịch sử cần thiết** | Xóa nhầm các giao dịch chưa đối soát | Không chứng minh được trạng thái xử lý; nhập lại thủ công hoặc phục hồi |
| **Dữ liệu không còn chính xác/đầy đủ** | Cache giữ phiên bản địa chỉ cũ | Nhân viên thao tác trên dữ liệu sai dù API vẫn trả HTTP 200 |
| **Tài khoản/secret bị lộ** | Token của đối tác xuất hiện trong log | Có thể phải thu hồi token, ngừng tích hợp, cấp lại secret và kiểm tra giao dịch |
| **Mất khả năng đáp ứng yêu cầu hợp lệ** | Không biết bản sao nào chứa dữ liệu cần xóa | Tốn công truy tìm, chậm xử lý yêu cầu và khó xác minh hoàn tất |
| **Phụ thuộc đối tác** | API vận chuyển hoặc dịch vụ thanh toán ngừng nhận yêu cầu | Quy trình liên tổ chức bị ngắt, xuất hiện backlog và lỗi đồng bộ |

Tác động có thể lan truyền theo chuỗi. Chẳng hạn một cache chứa trạng thái cũ làm hệ thống phát lệnh giao lặp; việc sửa lỗi đòi hỏi dừng job, đối soát các đơn đã phát và liên hệ đối tác. **Mức độ ảnh hưởng cuối cùng** phụ thuộc số lượng bản ghi, thời điểm, khả năng phát hiện sai sót và khả năng khôi phục trạng thái đúng.

### 3.1. Bí mật, toàn vẹn và sẵn sàng

Mô hình **CIA** giúp đặt câu hỏi có hệ thống:

- **Confidentiality – bí mật:** nếu người không có quyền đọc được dữ liệu, họ có thể làm gì? Bộ phận vận hành phải huy động nguồn lực điều tra, thu hồi credential, hạn chế quyền, xử lý yêu cầu của cá nhân hay đối tác ra sao?
- **Integrity – toàn vẹn:** nếu dữ liệu bị sửa trái phép, bản ghi nào trở nên không đáng tin? Có thể phát hiện và đối soát với nguồn chuẩn không? Quyết định tự động nào đã dựa trên dữ liệu sai?
- **Availability – sẵn sàng:** nếu không đọc/ghi được dữ liệu trong một khoảng thời gian, quy trình nào phải ngừng? Có thể vận hành thủ công tạm thời không và dữ liệu phát sinh trong thời gian ngừng sẽ được đồng bộ bằng cách nào?

Ví dụ: bảng `shipment_status` có thể không được xếp nhãn cao nhất về **bí mật**, nhưng lại rất quan trọng về **toàn vẹn** và **sẵn sàng**. Do đó tổ chức nên ghi nhận từng chiều tác động trước khi chọn mức bảo vệ tổng thể.

### 3.2. Thiệt hại trực tiếp và gián tiếp

**Trực tiếp:** đơn không tạo được, hóa đơn sai, truy vấn lỗi, giao hàng thất bại, nhân viên mất khả năng tra cứu. **Gián tiếp:** hàng chờ tăng, phải xử lý lại, trễ cam kết với đối tác, tồn đọng hỗ trợ, mất năng suất, tăng chi phí điều tra và khó chứng minh việc tuân thủ. Một sự cố bảo mật có thể không gây mất khả dụng tức thời nhưng vẫn kích hoạt quy trình điều tra kéo dài.

Không nên cộng dồn tùy tiện mọi ước lượng chi phí nếu các khoản có thể trùng nhau. Ví dụ, chi phí nhân viên xử lý lại có thể đã nằm trong chi phí khôi phục; cần mô tả phương pháp và khoảng bất định khi lượng hóa.

## 4. Nối dữ liệu với quy trình nghiệp vụ: từ inventory tới BIA

**Business Impact Analysis (BIA – phân tích tác động đến hoạt động nghiệp vụ)** giúp xác định hoạt động quan trọng, sự phụ thuộc vào dữ liệu/hệ thống, hậu quả của gián đoạn theo thời gian và mức phục hồi cần thiết. Đối với bảo vệ dữ liệu, BIA nên bắt đầu từ **hoạt động nghiệp vụ**, rồi lần về các tài sản dữ liệu và điểm lưu liên quan.

Ví dụ hệ thống bán hàng:

~~~mermaid
flowchart TD
    C[Khách hàng đặt đơn] --> O[Quy trình tiếp nhận đơn]
    O --> OD[(Đơn hàng: nguồn chuẩn)]
    OD --> PAY[Thanh toán và đối soát]
    OD --> WH[Chuẩn bị hàng tại kho]
    WH --> SHIP[Điều phối vận chuyển]
    SHIP --> PARTNER[Đối tác giao nhận]
    OD --> CS[Tra cứu và hỗ trợ khách hàng]
    OD --> CACHE[(Cache đơn đang hoạt động)]
    OD --> BK[(Backup có kiểm soát)]
    OD --> AGG[Báo cáo tổng hợp]
    AGG --> BI[BI vận hành]
~~~

Trong sơ đồ, database `Đơn hàng` có thể là **điểm phụ thuộc chung** của thanh toán, kho, vận chuyển và chăm sóc khách hàng. Sự cố toàn vẹn của bảng này có thể gây ảnh hưởng rộng hơn một lỗi tại dashboard BI. Nhưng bản sao BI vẫn phải được đánh giá riêng nếu nó chứa dữ liệu cá nhân hoặc được dùng để quyết định vận hành.

### 4.1. Bảng ánh xạ hoạt động và tài sản dữ liệu

| Hoạt động | Dữ liệu thực sự cần | Phụ thuộc | Hệ quả khi dữ liệu không đáng tin hoặc không có |
| --- | --- | --- | --- |
| **Nhận đơn** | Giỏ hàng, giá, thông tin giao dịch cần thiết | Order API, kho dữ liệu giao dịch | Không tiếp nhận hoặc ghi nhận đơn sai |
| **Thanh toán/đối soát** | Mã tham chiếu thanh toán, số tiền, trạng thái | Dịch vụ thanh toán, bảng giao dịch, đối tác | Không biết giao dịch đã thành công, có nguy cơ tính trùng |
| **Giao nhận** | Đơn được phân công, liên hệ/địa chỉ cần thiết | Dữ liệu đơn, đối tác, API giao hàng | Giao sai, thất lạc, chậm tiến độ |
| **Hỗ trợ khách hàng** | Đơn của người yêu cầu, trạng thái và thông tin liên hệ theo nhiệm vụ | CRM, API, hệ thống xác thực | Không xác minh hoặc giải quyết yêu cầu đúng lúc |
| **Báo cáo vận hành** | Các chỉ số tổng hợp có căn cứ | Pipeline tổng hợp, BI | Chậm hoặc sai quyết định điều hành |
| **Điều tra sự cố** | Event ID, mốc thời gian, trạng thái và bản ghi audit phù hợp | Log đã lọc, hệ thống giám sát, dấu vết giao dịch | Khó xác định phạm vi và nguyên nhân |

Mỗi tài sản có thể phục vụ nhiều mục đích nhưng **không có nghĩa mỗi hệ thống đều cần bản sao toàn bộ trường dữ liệu**. Ví dụ, BI có thể dùng số liệu đã tổng hợp tại nguồn; nhân viên giao nhận chỉ xem đơn được phân công; log chỉ giữ sự kiện đủ để điều tra.

### 4.2. Các bước thực hiện BIA gắn với data map

1. **Xác định hoạt động và chủ sở hữu:** ai chịu trách nhiệm dịch vụ/hoạt động, ai là data owner, các bên liên quan chịu hậu quả gì?
2. **Mô tả đầu ra tối thiểu:** số đơn xử lý, giao dịch đối soát, lịch hẹn được xác nhận hoặc mức hỗ trợ cần duy trì.
3. **Liệt kê phụ thuộc:** tài sản logic, điểm lưu, API, queue, job, hạ tầng xác thực, bên thứ ba, khóa và nhân sự.
4. **Xây dựng kịch bản:** không truy cập được, sai dữ liệu, bị lộ, mất bản sao phục hồi, bị tạm dừng để điều tra.
5. **Xem tác động theo thời gian:** gián đoạn vài phút khác vài giờ, giờ cao điểm khác giờ thấp điểm; backlog có thể tăng phi tuyến.
6. **Đặt yêu cầu phục hồi:** mục tiêu thời gian, mức mất dữ liệu có thể chấp nhận, thứ tự khôi phục và chế độ làm việc tạm thời.
7. **Chọn kiểm soát và kiểm chứng:** hạn chế quyền, giám sát sai lệch, sao lưu/khôi phục, giảm bản sao thừa, test, runbook và diễn tập.

Kết quả BIA là **đầu vào** của phân loại và quản trị rủi ro. Nó không tự động phê duyệt việc giữ hoặc chia sẻ dữ liệu cá nhân ngoài mục đích hợp lệ.

## 5. Các chỉ tiêu vận hành cần hiểu chính xác

Những chỉ tiêu dưới đây thường xuất hiện trong thiết kế khả năng phục hồi. Chúng phải được lựa chọn theo từng **hoạt động nghiệp vụ và phụ thuộc dữ liệu**, không mặc định một giá trị cho cả hệ thống:

| Chỉ tiêu | Ý nghĩa | Câu hỏi thực hành |
| --- | --- | --- |
| **MTPD** (Maximum Tolerable Period of Disruption) | Thời gian gián đoạn tối đa tổ chức đánh giá còn chịu đựng được trước khi tác động trở nên không thể chấp nhận | Hoạt động giao nhận có thể ngừng tới bao lâu trước khi hậu quả vượt ngưỡng? |
| **RTO** (Recovery Time Objective) | Mục tiêu thời gian để khôi phục chức năng/tài nguyên tới mức đã định sau gián đoạn | Trong bao lâu phải vận hành lại ở mức phục vụ tối thiểu? |
| **RPO** (Recovery Point Objective) | Mức mất dữ liệu theo thời gian có thể chấp nhận tại điểm phục hồi | Có thể quay về bản ghi cách thời điểm sự cố tối đa bao lâu? |
| **MTTD** (Mean Time to Detect) | Thời gian trung bình phát hiện sự cố theo cách đo của tổ chức | Mất bao lâu hệ thống nhận ra dữ liệu bị lệch hoặc khả dụng suy giảm? |
| **MTTR** (Mean Time to Restore/Recover, tùy cách định nghĩa) | Chỉ số đo thời gian trung bình khắc phục/khôi phục; cần ghi rõ định nghĩa nội bộ | Thực tế mất bao lâu để khôi phục dịch vụ sau những sự cố đã xảy ra? |
| **Backlog và reconciliation time** | Lượng công việc tồn và thời gian đối soát sau phục hồi | Hệ thống chạy lại rồi nhưng bao lâu mới xử lý hết giao dịch bị dồn? |

**RTO là mục tiêu khôi phục; MTPD là giới hạn chịu đựng nghiệp vụ.** RTO cần được thiết kế sao cho đủ khoảng đệm trước ngưỡng không thể chấp nhận, chứ không chỉ đặt bằng đúng MTPD. **RPO không phải thời gian hệ thống ngừng chạy**; nó là mức mất dữ liệu xét theo khoảng thời gian. Một hệ thống khôi phục nhanh vẫn có thể mất các cập nhật mới nếu RPO lớn.

### 5.1. Ví dụ định lượng có điều kiện

Giả sử hoạt động xác nhận đơn hàng trong một kịch bản mô phỏng có:

- MTPD tham khảo: **6 giờ** trước khi hậu quả vận hành vượt ngưỡng đã xác định.
- RTO mục tiêu: **2 giờ** để khôi phục chức năng nhận đơn ở mức tối thiểu.
- RPO mục tiêu: **15 phút** đối với bản ghi đơn đã xác nhận.
- Backlog cần giải quyết sau khi ứng dụng chạy lại: các đơn đã chuyển sang quy trình tạm trong thời gian gián đoạn.

Các con số **chỉ là ví dụ cho bài học**, không phải khuyến nghị chung cho mọi hệ thống. Nếu mỗi đơn đã xác nhận có giao dịch thanh toán không thể lặp, RPO 15 phút vẫn có thể không chấp nhận được nếu không có cơ chế replay và đối soát đáng tin. Ngược lại, báo cáo tháng có thể chịu thời gian phục hồi dài hơn mà không ảnh hưởng việc giao hàng trong ngày.

### 5.2. Không chỉ kiểm tra “dịch vụ đã lên”

Một đợt phục hồi được xem xét theo nhiều lớp:

1. **Service restoration:** ứng dụng đã nhận request và thực hiện các thao tác cốt lõi?
2. **Data correctness:** dữ liệu có đúng phiên bản, đúng trạng thái, tránh cập nhật trùng hoặc thiếu?
3. **Business reconciliation:** các giao dịch phát sinh trong thời gian sự cố đã được đối soát?
4. **Security posture:** quyền, khóa bí mật, nhãn dữ liệu, log và kiểm soát còn hiệu lực sau khôi phục?
5. **Deletion consistency:** dữ liệu vốn đã bị xóa hoặc thu hồi quyền có bị phục hồi trái chính sách từ bản backup cũ?

Chỉ kiểm tra HTTP 200 sau khi restore không chứng minh đã đạt các yêu cầu vận hành trên.

## 6. Khung đánh giá mức tác động vận hành

Một chính sách nội bộ nên mô tả **thang tác động đủ rõ để hai người đánh giá cùng một kịch bản có kết luận gần nhau**. Bảng bên dưới là thang **minh họa**, không phải ngưỡng chính thức của một tiêu chuẩn hoặc pháp luật nào:

| Mức | Mô tả | Ví dụ tác động lên hoạt động |
| --- | --- | --- |
| **I1 – Không đáng kể** | Một bất tiện nhỏ, khắc phục ngay, không làm trễ đầu ra quan trọng | Một báo cáo phụ làm mới chậm nhưng không ảnh hưởng quyết định |
| **I2 – Nhẹ** | Một nhóm nhỏ bị chậm, quy trình thay thế đơn giản, tác động hạn chế | Nhập lại một số công việc nội bộ có thể xác minh |
| **I3 – Đáng kể** | Một quy trình hoặc nhiều nhóm bị ảnh hưởng, cần huy động hỗ trợ/đối soát | Trì hoãn giao nhận ở một khu vực; xuất hiện backlog có thể quản lý |
| **I4 – Nghiêm trọng** | Quy trình quan trọng bị gián đoạn hoặc sai lệch đáng kể; khôi phục phức tạp | Sai trạng thái thanh toán diện rộng, nhiều đơn cần điều tra |
| **I5 – Rất nghiêm trọng** | Không thể duy trì hoạt động trọng yếu, có khả năng gây tổn hại nghiêm trọng hoặc khó phục hồi | Mất khả năng xác định giao dịch đúng ở quy mô lớn, gián đoạn hoạt động trọng yếu kéo dài |

Trong môi trường thực, hãy cụ thể hóa bằng những ngưỡng **riêng cho nghiệp vụ** như lượng giao dịch thất bại, thời gian mất khả dụng, số đơn cần đối soát, thiệt hại đáng tin cậy, khả năng ảnh hưởng cá nhân và mức vi phạm cam kết. Các ngưỡng không nên tạo cảm giác chính xác giả tạo: một gián đoạn ngắn trong lúc xử lý thanh toán cuối ngày có thể nghiêm trọng hơn một gián đoạn dài ở báo cáo không cấp thiết.

### 6.1. Chấm theo nhiều chiều rồi lấy tác động đáng kể nhất

Đối với một kịch bản, đánh giá các chiều dưới đây:

| Chiều | Câu hỏi cần trả lời | Minh chứng |
| --- | --- | --- |
| **Quy trình trọng yếu** | Có hoạt động nào phải ngừng hoàn toàn? | BIA, bản đồ phụ thuộc |
| **Độ chính xác dữ liệu** | Có quyết định hoặc giao dịch nào dựa trên bản ghi sai? | Kiểm tra toàn vẹn, đối soát nguồn |
| **Khôi phục** | Có thể phục hồi đến trạng thái đáng tin? Mất bao nhiêu công sức? | Diễn tập, backup, runbook |
| **Quy mô ảnh hưởng** | Bao nhiêu đơn, người dùng, chi nhánh hoặc đối tác? | Log tổng hợp, phạm vi tài sản |
| **Thời điểm/thời gian** | Sự cố xảy ra giờ cao điểm hay lúc ít tải? Kéo dài đến đâu? | Lịch vận hành, diễn biến sự cố |
| **Quyền riêng tư và nghĩa vụ** | Có cần ngừng xử lý, điều tra, thông báo hoặc khắc phục quyền lợi cá nhân? | Đánh giá privacy/legal theo quy định áp dụng |
| **Phụ thuộc liên tổ chức** | Nhà cung cấp hoặc bên nhận có bị ảnh hưởng tiếp? | Hợp đồng, data flow, ticket đối tác |

Nếu kịch bản có tác động **I5** lên toàn vẹn thanh toán và **I2** lên báo cáo, không nên lấy trung bình thành **I3,5** rồi làm nhẹ đi hậu quả lớn. Cần ghi chiều tác động quyết định mức đánh giá và cơ sở cho kết luận. Việc đưa nhãn phân loại cuối cùng vẫn phải xét **các chiều khác ngoài vận hành**, đặc biệt thiệt hại quyền riêng tư hoặc bí mật thương mại.

## 7. Xây dựng kịch bản thay vì đánh giá chung chung

Đơn vị đánh giá tốt nhất thường là **kịch bản**: “Ai/tác nhân nào, làm gì với loại dữ liệu nào, ở hệ thống nào, gây ra hậu quả gì, các kiểm soát hiện có ra sao?”.

Ví dụ minh họa:

| Kịch bản | Tác động chính | Vì sao có thể xảy ra | Kiểm soát hướng tới |
| --- | --- | --- | --- |
| **K1: Order DB không truy cập được** | Không nhận/giao đơn, backlog và phục hồi | Sự cố hạ tầng hoặc thao tác vận hành | Khả năng phục hồi, sao lưu, runbook và giám sát |
| **K2: Trạng thái thanh toán bị sửa sai** | Đối soát sai, nguy cơ tính trùng hoặc thất thoát | Quyền sửa rộng, lỗi đồng bộ, thay đổi trái phép | Kiểm soát toàn vẹn, phân quyền ghi, audit, đối soát |
| **K3: CSV liên hệ khách hàng lộ qua link chia sẻ** | Điều tra, hỗ trợ người bị ảnh hưởng và xử lý nghĩa vụ liên quan | Export không giới hạn, file tạm không hết hạn | Giảm export, quyền tải, TTL và giám sát |
| **K4: Token đối tác bị ghi vào log** | Phải đổi khóa/tạm ngừng tích hợp, kiểm tra thao tác lạ | Log nguyên header hoặc payload | Không log secret tại nguồn, lọc, quản lý khóa, response plan |
| **K5: Xóa nhầm lịch sử cần đối soát** | Mất bằng chứng nghiệp vụ, nhập/đối soát lại | Retention thiếu căn cứ hoặc job xóa sai phạm vi | Data ownership, phê duyệt lịch giữ, dry-run và phục hồi |
| **K6: Backup phục hồi dữ liệu đã xóa hợp lệ** | Tái sử dụng dữ liệu trái phạm vi; cần xử lý lại yêu cầu xóa | Quy trình restore thiếu đối soát sự kiện xóa | Ledger/tombstone được bảo vệ, quy trình reapply deletion |

Không đủ nếu chỉ viết “rủi ro cao do dữ liệu nhạy cảm”. Cần chỉ ra **đường tác động tới hoạt động**, các giả định chính và biện pháp có khả năng làm giảm rủi ro đó.

### 7.1. Đánh giá likelihood và rủi ro còn lại

Để ưu tiên, một khung đào tạo có thể dùng:

**Điểm rủi ro minh họa = Likelihood (1–5) × Impact (1–5).**

| Kịch bản | Likelihood trước kiểm soát | Impact | Điểm trước | Sau khi kiểm soát được kiểm chứng |
| --- | --- | --- | --- | --- |
| CSV khách hàng có thể tải qua link dùng chung | L4 | I4 | 16 | L2 × I4 = 8, nếu giới hạn quyền và TTL thực sự hoạt động |
| Thay đổi trạng thái thanh toán không có kiểm soát ghi | L3 | I5 | 15 | L1 × I5 = 5, nếu kiểm tra quyền, đối soát và audit đã được xác minh |
| Hệ thống thiếu phương án phục hồi khả dụng | L3 | I4 | 12 | Có thể giảm likelihood/tác động sau kiểm thử backup, failover và runbook |

Đây chỉ là **mô hình định tính**, không phải cách tính xác suất thật hoặc tổn thất tài chính. Tùy kiểm soát, **likelihood**, **impact** hoặc cả hai có thể thay đổi; không được tự giảm điểm khi mới có kế hoạch chưa triển khai. Số 16 và 8 chỉ có ý nghĩa trong thang đo cùng chính sách, không nên dùng như một phép so sánh phổ quát giữa các tổ chức.

## 8. Tối thiểu hóa dữ liệu và tác động vận hành: quan hệ hai chiều

**Data minimization** giúp giảm số bản sao, người nhận, trường dữ liệu và thời gian tồn tại, qua đó giới hạn điểm phơi lộ và khối lượng dữ liệu có thể bị ảnh hưởng. Nhưng triển khai tối thiểu hóa **không có phân tích tác động** cũng có thể làm gián đoạn các chức năng thực sự cần dữ liệu.

### 8.1. Tối thiểu hóa giúp giảm thiệt hại vận hành

- Khi BI chỉ chứa dữ liệu đã tổng hợp phù hợp, một sự cố của công cụ BI ít có khả năng kéo theo việc xử lý hàng loạt hồ sơ liên hệ khách hàng.
- Khi API chỉ trả **đơn được phân công**, một tài khoản bị chiếm không thể mặc nhiên export tất cả đơn.
- Khi log không chứa token, sự cố truy cập kho log không tự động cấp cho kẻ tấn công credential của tích hợp.
- Khi file export có TTL và người nhận rõ ràng, số bản sao cần điều tra/xóa sau sự cố giảm.
- Khi môi trường test dùng dữ liệu giả, việc cấu hình sai ở staging không dẫn đến lộ tập dữ liệu production đã sao chép.

### 8.2. Tối thiểu hóa cần bảo toàn nhu cầu vận hành hợp lệ

| Quyết định thiếu đánh giá | Tác động có thể phát sinh | Cách đánh giá đúng |
| --- | --- | --- |
| Xóa dữ liệu giao dịch ngay sau khi giao hàng | Không đủ thông tin giải quyết khiếu nại hoặc đối soát hợp lệ | Xác định mục đích còn lại, nghĩa vụ giữ và thời hạn được duyệt |
| Chỉ giữ một bản dữ liệu, xóa mọi backup | Khó khôi phục khi xóa nhầm, hỏng dữ liệu hoặc ransomware | Chọn backup tối thiểu đáp ứng RPO/RTO và mục tiêu phục hồi |
| Không lưu bất kỳ log nào | Khó phát hiện sai lệch, lạm dụng hoặc xác định nguyên nhân sự cố | Ghi sự kiện và dấu vết cần thiết, tránh payload nhạy cảm |
| Masking mọi trường cho mọi vai trò | Người có nhiệm vụ hợp lệ không đủ dữ liệu để hoàn thành công việc | Phân quyền theo mục đích, chỉ cho xem bản gốc ở đúng bước và người có quyền |
| Chỉ giữ thống kê tổng hợp cho mọi nghiệp vụ | Không truy được trường hợp cụ thể cần xử lý hoặc kiểm tra | Dữ liệu chi tiết ở nguồn có kiểm soát, đầu ra tổng hợp cho nhóm chỉ cần báo cáo |
| Xóa dữ liệu tạm theo TTL quá ngắn | Job dài hoặc retry hợp lệ thất bại | TTL theo nhu cầu thực tế, có xử lý timeout và vận hành lỗi |

**Nguyên tắc:** chứng minh việc **cần thu/giữ/chia sẻ dữ liệu**, xác định nơi cần bản gốc và nơi chỉ cần dữ liệu dẫn xuất; giảm bản sao không cần thiết nhưng duy trì khả năng phục hồi đã được BIA xác định. Pháp luật/hợp đồng có thể yêu cầu giữ một số hồ sơ trong khoảng thời gian nhất định, vì vậy lịch xóa phải được phê duyệt theo các nghĩa vụ áp dụng.

## 9. Đánh giá tác động tại các điểm lưu và luồng dữ liệu

Mỗi điểm lưu trong data map có thể tạo ra các tác động vận hành khác nhau. Không chỉ ghi “database production” rồi bỏ qua các lớp lưu phụ:

| Điểm dữ liệu | Tác động nếu sự cố | Cách kiểm soát và kiểm chứng |
| --- | --- | --- |
| **Database nguồn** | Ngừng giao dịch, dữ liệu sai, khôi phục khó | Phân quyền, backup, kiểm tra toàn vẹn, restore test |
| **Read replica** | Đọc dữ liệu cũ, báo cáo hoặc chức năng phụ sai | Theo dõi độ trễ đồng bộ, quyền truy cập và chuyển hướng đọc |
| **Cache** | Trạng thái cũ, mất dữ liệu tạm, trộn tenant | TTL, invalidation, key isolation, fallback |
| **Queue / dead-letter queue** | Mất, trùng, trễ message hoặc payload nhạy cảm còn lâu | Retry có giới hạn, idempotency, retention và quyền đọc |
| **Log/tracing** | Lộ secret/dữ liệu cá nhân hoặc thiếu dấu vết phục vụ điều tra | Thiết kế log tối thiểu, lọc payload, audit và retention |
| **BI / warehouse** | Ra quyết định sai do dữ liệu trễ hoặc lộ hồ sơ qua export | Data quality check, nguồn/phiên bản, tổng hợp, quyền export |
| **File export / object storage** | Phát tán dữ liệu rộng, điều tra nhiều bản sao | Quyền tải, link hết hạn, lifecycle, truy vết export |
| **Backup / DR** | Không restore được hoặc restore dữ liệu cũ/sai | RTO/RPO test, quyền khôi phục, kiểm soát dữ liệu đã xóa |
| **Staging / test** | Lộ production, test sai vì dữ liệu lệch | Synthetic data, secret riêng, cấu hình tách biệt |
| **Đối tác / SaaS** | Dừng luồng liên tổ chức, lộ dữ liệu, không xóa đúng hạn | Hợp đồng, giới hạn trường, phương án thay thế, đánh giá bên nhận |

### 9.1. Dữ liệu sai có thể nguy hiểm hơn dữ liệu không có

Một kết quả cache stale có thể trả HTTP 200 và làm nhân viên tin rằng dữ liệu đúng. Đối với thanh toán, giao hàng hoặc quyền truy cập, sai lệch có thể dẫn đến hậu quả trước khi cảnh báo xảy ra. Vì vậy cần kiểm tra:

- Có **system of record** và quy tắc nguồn chuẩn không?
- Các replica, cache, dashboard và job có thông tin **độ trễ/độ mới** không?
- Có ràng buộc toàn vẹn, version, audit và phép đối soát độc lập?
- Các cập nhật có idempotency để tránh xử lý hai lần sau retry hoặc restore?
- Khi phát hiện không nhất quán, có thể **ngừng thao tác rủi ro cao** thay vì tiếp tục theo dữ liệu sai không?

Tác động của lỗi toàn vẹn cần được xét **tới quyết định nghiệp vụ cuối cùng**, không chỉ đếm bản ghi bị sửa.

## 10. Từ tác động vận hành tới yêu cầu bảo vệ

Khi đã xác định mức tác động và phụ thuộc dữ liệu, có thể đề xuất các nhóm kiểm soát tương ứng:

| Nhu cầu phát sinh từ BIA | Kiểm soát đề xuất | Bằng chứng thực thi |
| --- | --- | --- |
| Giữ khả năng giao dịch khi một node lỗi | Kiến trúc phục hồi và cơ chế thay thế phù hợp | Diễn tập chuyển đổi, kết quả test failover |
| Khôi phục dữ liệu trong RPO đã duyệt | Sao lưu, replication hoặc nhật ký giao dịch có bảo vệ | Restore test, kiểm tra mốc dữ liệu sau khôi phục |
| Tránh sửa sai dữ liệu trọng yếu | Least privilege cho ghi, ràng buộc toàn vẹn, kiểm toán và đối soát | Kiểm thử quyền phủ định và kiểm tra đối soát |
| Giảm phạm vi khi một tài khoản bị chiếm | Phân quyền theo vai trò, tenant, record và purpose | Test không xem/export ngoài phạm vi |
| Tránh rò rỉ dữ liệu qua quan sát | Không log payload/secret; metadata vận hành tối thiểu | Kiểm thử log đường thành công và đường lỗi |
| Tránh tồn tại bản sao vô thời hạn | Retention/TTL cho cache, queue, export, backup và bản dẫn xuất | Cấu hình lifecycle, kết quả job dọn |
| Vừa bảo vệ riêng tư vừa có dữ liệu test tốt | Synthetic data và test case biên | Danh mục dataset, kiểm tra không có production secret |
| Phục hồi mà không vi phạm yêu cầu xóa | Đồng bộ trạng thái xóa, áp dụng lại yêu cầu sau restore | Diễn tập restore có dữ liệu từng được xóa |
| Giữ khả năng điều tra nhưng không sao chép dữ liệu gốc | Log sự kiện có mục đích, định danh truy vết hợp lý, quyền và thời hạn | Audit trail, thử nghiệm truy tìm sự cố mẫu |

Không biến bảng này thành danh sách cấu hình bắt buộc giống nhau cho mọi hệ thống. Ví dụ, tăng số bản sao có thể cải thiện RTO nhưng cũng tăng số điểm chứa dữ liệu nhạy cảm. Phải xác định **số bản cần thiết, vùng lưu, người có quyền, thời hạn và yêu cầu xóa**.

### 10.1. Những điều kiện bắt buộc ở bước khôi phục

Khôi phục dữ liệu thành công về mặt kỹ thuật có thể vẫn **sai về nghiệp vụ hoặc bảo vệ dữ liệu** nếu:

1. Khôi phục từ điểm trước khi giao dịch đã được xác nhận mà không có cơ chế đối soát/replay.
2. Hồi sinh tài khoản hoặc quyền truy cập đã bị thu hồi.
3. Đưa trở lại các bản ghi đã bị xóa hợp lệ trước đó.
4. Kích hoạt job cũ làm gửi lại giao dịch hoặc thông báo trùng.
5. Cho môi trường restore tạm thời ghi log dữ liệu gốc hoặc mở quyền quản trị quá rộng.

Runbook nên bao gồm kiểm tra **tính toàn vẹn, quyền, dữ liệu đã xóa và phạm vi bên nhận** trước khi đưa hệ thống hoạt động bình thường trở lại.

## 11. Mô hình metadata ghi nhận operational impact

Để BIA kết nối được với data inventory, mỗi tài sản quan trọng cần có **owner, quy trình phụ thuộc, mức tác động, mục tiêu khôi phục và vị trí dữ liệu**. Đây là một ví dụ YAML, **không phải schema của một tiêu chuẩn bắt buộc**:

~~~yaml
asset_id: order.transaction_state
display_name: "Trạng thái giao dịch của đơn hàng"
data_owner: order-operations-owner
data_steward: order-domain-steward
technical_owner: order-platform-team
business_processes:
  - order_acceptance
  - payment_reconciliation
  - delivery_fulfillment
system_of_record: order-primary-database
storage_locations:
  - order-primary-database
  - order-read-replica
  - approved-order-backup
classification:
  label: CONFIDENTIAL
  confidentiality_impact: moderate
  integrity_impact: severe
  availability_impact: severe
  rationale: "Sai lệch hoặc gián đoạn ảnh hưởng đối soát và giao nhận"
operational_impact:
  assessed_level: I4
  critical_outcomes:
    - "Tiếp nhận đơn đã xác nhận"
    - "Đối soát trạng thái thanh toán"
  dependencies:
    - payment-provider
    - warehouse-service
  business_impact_assessment_ref: approved-order-bia
recovery_objectives:
  mtpd: "Phải xác định và phê duyệt từ BIA"
  rto: "Mục tiêu được duyệt riêng theo quy trình"
  rpo: "Mục tiêu mất dữ liệu được duyệt riêng theo quy trình"
controls:
  - scoped_read_and_write_authorization
  - transaction_integrity_checks
  - backup_restore_exercises
  - reconciliation_and_idempotency
  - suppress_sensitive_log_payloads
retention_rule_ref: approved-orders-retention
deletion_workflow_ref: approved-orders-erasure
review_triggers:
  - new_business_process
  - new_storage_replica
  - new_recipient
  - recovery_architecture_change
  - material_incident
evidence_refs:
  - last-restore-drill
  - transaction-reconciliation-test
  - role-and-export-review
~~~

Các giá trị `approved-order-bia`, `approved-orders-retention` và tên bằng chứng chỉ là **mã tham chiếu minh họa**. Trên hệ thống thật, steward phải liên kết tới quyết định được phê duyệt và kết quả kiểm thử; không tự điền “RTO đạt” khi chưa có số liệu diễn tập.

### 11.1. Không đặt một điểm impact cho mọi trường hợp

Với cùng bảng `order.transaction_state`:

- Bị **lộ** có thể gây hậu quả quyền riêng tư/tài chính tùy dữ liệu đi kèm.
- Bị **sửa** có thể gây thanh toán, đối soát và vận chuyển sai.
- Bị **mất khả dụng** có thể khiến nhiều quy trình không xử lý được đơn.

Hồ sơ nên thể hiện **impact theo chiều hoặc theo kịch bản**, có căn cứ, sau đó sử dụng quy tắc phân loại tổng thể do tổ chức phê duyệt. Một nhãn đơn lẻ không thay thế được bảng phụ thuộc nghiệp vụ.

## 12. Quy trình đánh giá và kiểm chứng theo chu kỳ

~~~mermaid
flowchart TD
    A[Kiểm kê dữ liệu và chủ sở hữu] --> B[Liên kết quy trình nghiệp vụ, phụ thuộc]
    B --> C[Định nghĩa kịch bản lộ, sai lệch, mất khả dụng, xóa nhầm]
    C --> D[Đánh giá impact theo thời gian và các chiều]
    D --> E[BIA: mục tiêu phục hồi và giới hạn chịu đựng]
    E --> F[Phân loại dữ liệu, chọn kiểm soát và tối thiểu hóa]
    F --> G[Triển khai quyền, log, backup, retention, test và runbook]
    G --> H[Kiểm chứng bằng test, diễn tập và bằng chứng]
    H --> I{Thay đổi dữ liệu, mục đích hoặc quy trình?}
    I -->|Có| B
    I -->|Không| J[Rà soát theo lịch và theo sự cố]
    J --> H
~~~

### 12.1. Ai chịu trách nhiệm?

| Vai trò | Công việc điển hình |
| --- | --- |
| **Business process owner** | Xác định quy trình trọng yếu, hậu quả gián đoạn, thứ tự ưu tiên và giới hạn chịu đựng |
| **Data owner** | Chịu trách nhiệm phân loại và mục đích của tài sản trong phạm vi thẩm quyền; xem hậu quả khi dữ liệu sai/lộ/mất |
| **Data steward** | Duy trì bản đồ tài sản, phụ thuộc, nhãn, metadata và lịch rà soát |
| **Security/Risk** | Đặt kịch bản mối đe dọa, đánh giá likelihood và kiểm soát, theo dõi rủi ro còn lại |
| **SRE/Operations/Engineering** | Thiết kế backup, phục hồi, kiểm tra toàn vẹn, giám sát và diễn tập |
| **Privacy/Legal** | Đánh giá quyền lợi cá nhân, nghĩa vụ thông báo/xử lý và giới hạn retention theo bối cảnh |
| **Đối tác dữ liệu** | Xác nhận cam kết dịch vụ, quy trình sự cố, khả năng khôi phục và cơ chế xóa/chia sẻ |

Chủ sở hữu dữ liệu có thể không phải người duyệt **tất cả** RTO/RPO. Mục tiêu liên quan tính liên tục nghiệp vụ cần business process owner và các cấp có thẩm quyền phối hợp, còn technical owner xác minh tính khả thi và kết quả diễn tập.

### 12.2. Sự kiện cần đánh giá lại

- Thay đổi mục đích sử dụng, trường dữ liệu nhạy cảm, phạm vi người nhận hoặc đối tác.
- Thêm database replica, cache, queue, công cụ BI, log, bản sao hoặc vị trí cloud.
- Thay SLA với khách hàng, lịch giao hàng, giờ cao điểm, khối lượng hoặc quy trình đối soát.
- Thay retention, lịch backup, phương thức xóa hoặc khả năng phục hồi.
- Thêm chức năng tự động dựa trên dữ liệu hoặc mô hình suy luận làm tăng tác động của dữ liệu sai.
- Phát hiện bản sao production trong staging, token trong log hoặc thay đổi phân quyền.
- Có sự cố bảo mật, dữ liệu không nhất quán, thất bại restore hoặc yêu cầu xóa chưa hoàn tất.

Các sự kiện này cần được nối vào **change management**, không chờ một kỳ kiểm kê cuối năm rồi mới sửa data map.

## 13. Lỗi nhận định thường gặp

| Nhận định sai | Hậu quả | Cách xử lý |
| --- | --- | --- |
| “Database vẫn chạy nên không có tác động vận hành” | Dữ liệu có thể đã sai hoặc dùng sai | Kiểm tra toàn vẹn, kết quả nghiệp vụ và hoạt động đối soát |
| “Dữ liệu không phải thông tin cá nhân nên mức bảo vệ thấp” | Bỏ qua tác động toàn vẹn/sẵn sàng của trạng thái giao dịch | Đánh giá từng chiều và quy trình phụ thuộc |
| “RPO 30 phút nghĩa là sẽ phục hồi sau 30 phút” | Nhầm mức mất dữ liệu với thời gian khôi phục | Tách RPO và RTO, diễn tập và đo cả hai |
| “Có backup là chắc chắn khôi phục được” | Backup có thể hỏng, thiếu quyền hoặc quá chậm | Restore test, kiểm tra tính đúng và quy trình đối soát |
| “Xóa càng sớm càng an toàn” | Có thể thiếu hồ sơ cho quy trình còn hợp lệ | Retention theo mục đích, nghĩa vụ và BIA |
| “Giữ mọi bản sao sẽ tăng khả năng phục hồi” | Bản sao thừa tăng phơi lộ và khó xóa | Chọn số bản, quyền, vùng và thời hạn dựa trên nhu cầu thật |
| “Log đầy đủ mọi payload giúp điều tra” | Log trở thành kho dữ liệu nhạy cảm, lộ credential | Log sự kiện tối thiểu, dấu vết phù hợp, không ghi secret |
| “Đã có phê duyệt nội bộ nên có thể giữ dữ liệu vô hạn” | Phê duyệt không thay nghĩa vụ và mục đích xử lý | Ghi căn cứ, mục đích và retention có thời hạn |
| “Dữ liệu đã mã hóa thì mức impact giảm về thấp” | Khi giải mã hoặc bị sửa vẫn có thể gây thiệt hại lớn | Tách hậu quả khỏi khả năng xảy ra, kiểm tra hiệu quả kiểm soát |
| “Test staging cần dữ liệu production để sát thực tế” | Tạo thêm bản sao nhạy cảm và điểm phơi lộ | Dữ liệu giả, test case biên và ngoại lệ có kiểm soát |

## 14. Bài tập tình huống: đơn hàng, đối soát và phục hồi

**Bối cảnh.** Một nền tảng thương mại điện tử dùng bảng đơn hàng phục vụ thanh toán, kho và giao hàng. Có Redis cache trạng thái đơn, hệ thống log tập trung, BI dùng thống kê theo ngày và backup phục hồi. Nhóm vận hành phát hiện:

- Trong một sự cố, **Order API không nhận yêu cầu trong ba giờ**, các đơn chưa gửi đi được xếp hàng tạm.
- Một job cập nhật sai **trạng thái thanh toán của nhiều đơn**, nhưng API vẫn hoạt động và chưa rõ giao dịch nào đã bị tính trùng.
- Log tập trung chứa **token đối tác vận chuyển** trong một số request lỗi.
- Staging có bản sao production cũ để kiểm thử; file export BI không có lịch xóa.
- Đội hạ tầng muốn tăng backup lên nhiều bản nhưng chưa biết RPO/RTO thật sự cần và chưa có diễn tập restore.

### 14.1. Câu hỏi thực hành

1. Đối với từng sự kiện, phân biệt **Confidentiality, Integrity, Availability** và tác động nghiệp vụ trực tiếp/gián tiếp.
2. Ai phải tham gia BIA và đánh giá tác động đối với nhận đơn, thanh toán, kho, giao nhận và hỗ trợ?
3. Những dữ kiện nào còn thiếu để xác định mức I1–I5 đáng tin cậy?
4. RTO và RPO phải được làm rõ riêng thế nào? Vì sao **khôi phục HTTP 200** chưa đủ?
5. Biện pháp nào giúp giảm tác động mà vẫn đáp ứng **tối thiểu hóa** và bảo vệ dữ liệu?
6. Sau khi restore một bản backup cũ, cần kiểm tra những trạng thái/điều kiện nào trước khi mở lại dịch vụ?
7. Nêu bằng chứng kỹ thuật và nghiệp vụ cần thu thập để chứng minh các biện pháp đã hoạt động.

### 14.2. Đáp án định hướng

**Câu 1.** API ngừng nhận đơn là sự cố **Availability**, kéo theo backlog và khả năng trễ giao. Trạng thái thanh toán bị sai là sự cố **Integrity**, có thể nghiêm trọng hơn lỗi ngừng dịch vụ vì nó khiến quyết định nghiệp vụ dựa trên thông tin không đúng. Token bị ghi log liên quan **Confidentiality** và có thể dẫn tới lạm dụng tích hợp, buộc phải ngừng/chuyển đổi credential. Staging và file export không có thời hạn làm tăng phạm vi dữ liệu có thể lộ hoặc cần xử lý sau sự cố.

**Câu 2.** Business process owners của nhận đơn, thanh toán, kho và giao nhận định nghĩa tác động; data owner/steward cung cấp dữ liệu, nguồn và nhãn; SRE/Engineering đánh giá khả năng khôi phục; Security đánh giá kịch bản đe dọa và quyền; Privacy/Legal xem nghĩa vụ liên quan dữ liệu cá nhân; đối tác liên quan xác nhận giao dịch và quy trình phục hồi.

**Câu 3.** Cần biết số đơn bị ảnh hưởng, giờ cao điểm, trạng thái thanh toán từ nguồn đáng tin, khả năng đối soát tự động, thời gian phát hiện, chi phí hoàn tác, lượng backlog, thời hạn cam kết, rủi ro với khách hàng và bản sao chứa dữ liệu nhạy cảm. Không nên tự gán I5 chỉ vì một sự cố có từ “thanh toán”.

**Câu 4.** RTO xác định mục tiêu khôi phục chức năng nghiệp vụ; RPO xác định mức mất các cập nhật có thể chấp nhận. Với thanh toán, cần cả khả năng đối soát/replay để không tạo giao dịch trùng. API hoạt động trở lại chưa bảo đảm dữ liệu là đúng, queue được xử lý hoặc trạng thái đơn phù hợp với đối tác.

**Câu 5.** Bổ sung idempotency/đối soát, kiểm tra quyền ghi và audit, kiểm thử backup/restore, cơ chế vận hành tạm và ưu tiên khôi phục. Dừng ghi token vào log tại nguồn, xử lý token đã lộ, giảm dữ liệu thật trong staging, BI chỉ nhận trường tổng hợp cần thiết, đặt retention/TTL cho export và cache. Backup có số bản, vị trí, quyền và thời hạn theo mục tiêu phục hồi được duyệt.

**Câu 6.** Xác minh dữ liệu thanh toán từ nguồn tin cậy, các giao dịch đã xác nhận trong thời gian outage, việc replay không trùng, quyền/secret đã thu hồi, dữ liệu đã được xóa hợp lệ có bị khôi phục lại và bản sao downstream có đồng bộ chính sách không.

**Câu 7.** Bằng chứng gồm kết quả BIA, quyết định RTO/RPO, log diễn tập khôi phục có mốc dữ liệu, test tính toàn vẹn và idempotency, danh sách quyền, cấu hình log lọc, danh mục staging, lifecycle file export, kết quả xử lý credential và xác nhận đối soát nghiệp vụ. Chỉ sau khi kiểm soát đã vận hành và có bằng chứng mới cập nhật rủi ro còn lại.

## 15. Checklist đánh giá operational impact

- [ ] Có **hoạt động nghiệp vụ cụ thể** và chủ sở hữu chịu trách nhiệm.
- [ ] Đã liên kết hoạt động với **tài sản dữ liệu, API, hệ thống lưu, bản sao và đối tác**.
- [ ] Đã xây dựng kịch bản **lộ, sửa sai, mất khả dụng, xóa nhầm hoặc phục hồi không nhất quán**.
- [ ] Đã đánh giá **Confidentiality, Integrity, Availability** và hậu quả với cá nhân/tổ chức.
- [ ] Đã xét tác động theo **quy mô, thời gian, giờ cao điểm, backlog, phụ thuộc và công khôi phục**.
- [ ] Mức I1–I5 hoặc thang tương đương có **căn cứ và người xác nhận**.
- [ ] Đã phân biệt **nhãn dữ liệu, impact, likelihood và residual risk**.
- [ ] Với quy trình quan trọng, có **MTPD, RTO, RPO** được xác định và diễn tập phù hợp.
- [ ] Có cách kiểm tra **tính đúng và đối soát giao dịch** sau khi hệ thống hoạt động lại.
- [ ] Quyền theo vai trò, phạm vi bản ghi và mục đích được kiểm tra tại server.
- [ ] Log không chứa secret/payload không cần thiết; cache/queue/export có retention phù hợp.
- [ ] Backup, test và dữ liệu dẫn xuất được quản lý theo mục đích, nhãn và phạm vi chia sẻ.
- [ ] Có quy trình xử lý dữ liệu **đã xóa hoặc quyền đã thu hồi** khi khôi phục từ bản sao cũ.
- [ ] Đã kiểm thử, lưu bằng chứng và có trigger đánh giá lại khi quy trình, mục đích hoặc hạ tầng thay đổi.

**Ghi nhớ:** operational impact chuyển câu hỏi “dữ liệu bị sự cố sẽ ra sao?” thành **hậu quả có thể quan sát được đối với hoạt động nghiệp vụ**. Phân loại dữ liệu cần xét tác động lên bí mật, toàn vẹn, sẵn sàng và quyền lợi cá nhân; đánh giá rủi ro cần xét thêm khả năng xảy ra. BIA và data map giúp đặt yêu cầu phục hồi phù hợp, còn minimization, quyền truy cập, kiểm soát bản sao, log, retention và xóa dữ liệu giúp giảm phạm vi thiệt hại mà vẫn bảo toàn các chức năng thực sự cần thiết.
