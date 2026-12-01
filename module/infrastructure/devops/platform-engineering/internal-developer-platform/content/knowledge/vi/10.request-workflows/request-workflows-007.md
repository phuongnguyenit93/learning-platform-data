# Quản lý thời hạn yêu cầu và thay đổi điều kiện trong lúc chờ

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) cho phép lập trình viên gửi yêu cầu tự phục vụ để tạo dịch vụ, cấp môi trường, phân bổ tài nguyên, cấp quyền hoặc triển khai qua những lộ trình chuẩn. Nhiều yêu cầu được xử lý tự động trong vài phút, nhưng một số yêu cầu cần chờ phê duyệt, quota, năng lực hạ tầng hoặc thao tác từ hệ thống bên ngoài. Trong thời gian chờ, điều kiện ban đầu có thể thay đổi: người gửi đổi nhóm, quyền bị thu hồi, quota được sử dụng hết, chính sách được cập nhật hoặc môi trường không còn khả dụng.

Một quy trình yêu cầu đáng tin cậy cần quản lý cả thời hạn xử lý và tính hợp lệ của yêu cầu trong suốt vòng đời. Người dùng phải biết yêu cầu đang ở bước nào, khi nào dự kiến có kết quả, ai đang giữ bước tiếp theo và điều gì xảy ra nếu quá hạn. Hệ thống cũng cần xác minh lại những điều kiện có thể thay đổi trước khi thực hiện hành động có tác động.

Thời hạn giúp các bên hiểu cam kết và xử lý điểm nghẽn. Việc đánh giá lại điều kiện giúp tránh thực hiện một yêu cầu dựa trên quyền, quota hoặc chính sách đã không còn đúng. Hai cơ chế cần phối hợp để quy trình vừa có thể dự đoán vừa an toàn.

## 1. Vì sao yêu cầu cần thời hạn rõ ràng?

Một yêu cầu tự phục vụ thường đi qua nhiều bước: tiếp nhận, xác thực, kiểm tra dữ liệu, đánh giá chính sách, chờ phê duyệt, cấp tài nguyên và xác nhận kết quả. Nếu không có thời hạn và trạng thái rõ ràng, người dùng khó biết yêu cầu còn đang được xử lý hay đã bị bỏ quên.

Các vấn đề thường gặp gồm:

- Yêu cầu chờ phê duyệt không có người chịu trách nhiệm hoặc không có thời điểm nhắc lại.
- Một bước phụ thuộc hệ thống bên ngoài bị treo vô thời hạn.
- Người gửi không biết phải bổ sung thông tin trước thời điểm nào.
- Quota hoặc tài nguyên được giữ chỗ quá lâu dù yêu cầu không còn hoạt động.
- Đội nền tảng không xác định được bước nào gây chậm trễ.
- Yêu cầu hoàn tất sau thời hạn nhưng không có thông tin giải thích.
- Điều kiện ban đầu đã thay đổi nhưng workflow vẫn tiếp tục thực hiện theo dữ liệu cũ.

Thời hạn giúp đặt kỳ vọng, phân loại mức độ ưu tiên và kích hoạt hành động phù hợp. Ví dụ, yêu cầu tạo môi trường development có thể có cam kết xử lý tự động trong vài phút; yêu cầu cấp quyền production có thể cần phê duyệt và thời gian phản hồi dài hơn.

Không nên dùng một thời hạn chung cho mọi loại yêu cầu. Mức độ rủi ro, độ phức tạp, số bước phê duyệt và phụ thuộc hạ tầng khác nhau. IDP nên định nghĩa thời hạn theo loại request, môi trường, mức độ quan trọng và chính sách của tổ chức.

## 2. Phân biệt thời hạn xử lý, thời gian chờ và thời điểm hết hiệu lực

Một yêu cầu có thể liên quan tới nhiều loại thời gian. Nếu chỉ lưu một trường `deadline`, đội vận hành khó biết thời gian đó đại diện cho cam kết xử lý hay thời điểm yêu cầu không còn hợp lệ.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Submission time | Thời điểm người dùng gửi yêu cầu | 09:00 |
| Accepted time | Thời điểm hệ thống xác nhận yêu cầu hợp lệ để xử lý | 09:02 |
| Target completion time | Thời điểm mục tiêu hoàn tất | 09:32 |
| Response deadline | Hạn người cần phê duyệt hoặc người gửi phải phản hồi | Trước 13:00 |
| Waiting duration | Thời gian yêu cầu ở trạng thái chờ | Chờ approval 45 phút |
| Expiration time | Thời điểm yêu cầu hoặc reservation hết hiệu lực | 17:00 |
| Execution window | Khoảng thời gian được phép thực hiện | 20:00–22:00 |
| Actual completion time | Thời điểm workflow hoàn tất | 09:26 |

**Target completion time** là mục tiêu dịch vụ hoặc cam kết xử lý. **Expiration time** là giới hạn hiệu lực của yêu cầu hoặc một tài nguyên tạm giữ. Hai thời điểm này không nhất thiết giống nhau. Một yêu cầu có thể vẫn đang được xử lý sau target completion time nhưng chưa hết hiệu lực; ngược lại, một phê duyệt hoặc reservation có thể hết hạn trước khi toàn bộ request hết hạn.

Cần xác định rõ mốc bắt đầu tính thời gian. Với yêu cầu phải bổ sung thông tin, có thể tính từ lúc hệ thống tiếp nhận hợp lệ; với quy trình có nhiều giai đoạn, mỗi giai đoạn có thể có đồng hồ riêng. Cách tính phải được công bố để người dùng hiểu và số liệu giữa các nhóm có thể so sánh.

## 3. Xây dựng chính sách thời hạn theo loại yêu cầu

Thời hạn nên phản ánh độ phức tạp và rủi ro của tác vụ. Ví dụ:

| Loại yêu cầu | Mức xử lý thường gặp | Thời hạn cần quản lý |
|---|---|---|
| Tạo repository từ template | Tự động | Thời gian hoàn tất workflow |
| Cấp môi trường development | Tự động, phụ thuộc quota | Target completion và thời gian chờ tài nguyên |
| Cấp quyền staging | Có thể cần owner phê duyệt | Hạn phản hồi của approver và hạn hoàn tất |
| Cấp quyền production | Rủi ro cao, nhiều kiểm soát | Hạn phê duyệt, execution window và thời hạn quyền |
| Tăng quota | Cần kiểm tra năng lực hoặc phê duyệt | Hạn đánh giá và hạn hiệu lực của đề xuất |
| Triển khai theo lịch | Phụ thuộc change window | Thời gian được phép thực hiện và hạn hoàn tất |
| Yêu cầu ngoại lệ policy | Cần xem xét rủi ro | Hạn phê duyệt, ngày hết hạn ngoại lệ |

Các con số cụ thể nên được xác định từ dữ liệu vận hành và cam kết nội bộ. Không nên hứa thời gian hoàn tất nếu workflow phụ thuộc vào hệ thống ngoài mà IDP không kiểm soát. Khi đó, có thể công bố thời hạn phản hồi hoặc thời gian mục tiêu cho từng giai đoạn, đồng thời nêu rõ phụ thuộc.

### Dùng phân vị để đặt mục tiêu thực tế

Thời gian trung bình có thể che giấu những yêu cầu chậm bất thường. Đội nền tảng nên theo dõi trung vị và phân vị cao như p90 hoặc p95 theo loại request. Nếu 90% yêu cầu cấp môi trường hoàn tất trong 12 phút nhưng một số yêu cầu kéo dài nhiều giờ do thiếu quota, chính sách thời hạn nên phản ánh cả trải nghiệm phổ biến và nhóm chậm.

Khi mới triển khai workflow, có thể thu thập đường cơ sở trước khi đặt cam kết chặt chẽ. Sau khi có dữ liệu đủ đại diện, đội nền tảng điều chỉnh target, thông báo và ngưỡng escalation.

## 4. Mô hình hóa trạng thái và đồng hồ cho từng giai đoạn

Một workflow thường có nhiều trạng thái hơn `pending` và `completed`. Việc phân biệt trạng thái giúp xác định đồng hồ nào đang chạy, ai cần hành động và có thể tiếp tục tự động hay không.

Một mô hình tham khảo:

| Trạng thái | Ý nghĩa | Đồng hồ và hành động |
|---|---|---|
| Submitted | Đã gửi, chưa xác thực đầy đủ | Kiểm tra đầu vào và xác nhận tiếp nhận |
| Accepted | Đủ điều kiện vào workflow | Bắt đầu theo dõi thời gian xử lý |
| Running | Đang thực thi bước tự động | Theo dõi timeout và tiến độ |
| Waiting for approval | Chờ người có thẩm quyền | Theo dõi hạn phản hồi và nhắc approver |
| Waiting for requester | Chờ người gửi bổ sung hoặc xác nhận | Theo dõi response deadline |
| Waiting for capacity | Chờ quota hoặc tài nguyên | Theo dõi thời gian chờ và khả năng thay thế |
| Scheduled | Đã được duyệt, chờ execution window | Theo dõi thời điểm bắt đầu và reservation |
| Revalidating | Đang kiểm tra lại điều kiện | Chưa thực hiện hành động có tác động |
| Succeeded | Hoàn tất thành công | Ghi kết quả và thời điểm hoàn tất |
| Failed | Không thể hoàn tất | Nêu nguyên nhân và hướng xử lý |
| Expired | Hết hiệu lực theo chính sách | Giải phóng reservation nếu có |
| Cancelled | Đã hủy | Ghi người hủy và bước đã thực hiện |

Không nhất thiết mọi workflow đều dùng toàn bộ trạng thái. Mỗi loại request nên có state machine phù hợp và định nghĩa rõ chuyển trạng thái nào được phép. Tránh dùng một trạng thái `pending` cho cả chờ approver, chờ quota và chờ người gửi vì mỗi trường hợp có chủ thể và hành động khác nhau.

### Đồng hồ tổng và đồng hồ theo bước

Có thể theo dõi:

- **End-to-end clock:** thời gian từ lúc request được tiếp nhận đến khi có kết quả cuối cùng.
- **Stage clock:** thời gian ở từng bước, chẳng hạn xác thực, phê duyệt hoặc cấp phát.
- **Response clock:** thời gian approver hoặc requester cần phản hồi.
- **Execution clock:** thời gian dành cho thao tác thực tế sau khi mọi điều kiện đã đạt.

Việc có nhiều đồng hồ giúp đội nền tảng biết độ trễ nằm ở đâu. Tuy nhiên, dashboard cần giải thích đồng hồ nào đang chạy và đồng hồ nào đã tạm dừng theo chính sách.

## 5. Quy định khi nào đồng hồ được tạm dừng và tiếp tục

Một số bước phụ thuộc vào phản hồi của con người hoặc tài nguyên ngoài khả năng kiểm soát trực tiếp của đội nền tảng. Có thể quy định một số trạng thái làm tạm dừng đồng hồ cam kết nội bộ, nhưng phải minh bạch.

Ví dụ:

- Khi chờ requester cung cấp thông tin bắt buộc, đồng hồ xử lý của đội nền tảng có thể tạm dừng; response clock của requester bắt đầu.
- Khi chờ approver, response clock của approver chạy; đồng hồ xử lý tự động có thể được tạm dừng theo chính sách.
- Khi chờ capacity từ nhà cung cấp hạ tầng, workflow có thể giữ đồng hồ end-to-end để đo trải nghiệm thực tế, đồng thời tách riêng thời gian phụ thuộc bên ngoài.
- Khi workflow đang chạy một bước tự động, timeout của bước vẫn phải tiếp tục được theo dõi.

Không nên dừng tất cả đồng hồ chỉ vì request ở trạng thái chờ. Nếu mọi khoảng chờ đều bị loại khỏi báo cáo, số liệu có thể cho thấy đội nền tảng xử lý nhanh trong khi người dùng vẫn phải đợi lâu.

Mỗi lần pause/resume cần ghi nhận:

- Trạng thái trước và sau.
- Thời điểm bắt đầu và kết thúc chờ.
- Lý do tạm dừng.
- Chủ thể hoặc hệ thống đang được chờ.
- Đồng hồ nào được tạm dừng và đồng hồ nào vẫn chạy.
- Người hoặc sự kiện kích hoạt tiếp tục.

Cần xác định giới hạn thời gian chờ. Nếu requester không phản hồi trước deadline, request có thể được nhắc, chuyển sang trạng thái expired hoặc đóng theo chính sách. Nếu approver không phản hồi, workflow có thể escalation tới người thay thế hoặc cấp quản lý được chỉ định.

## 6. Nhắc nhở và escalation trước khi quá hạn

Nhắc nhở nên giúp đúng người thực hiện hành động cần thiết. Một thông báo chung kiểu “request vẫn pending” không cho biết ai đang giữ bước tiếp theo.

Thông báo nên có:

- Request ID và loại yêu cầu.
- Trạng thái hiện tại và bước đang chờ.
- Người hoặc nhóm cần hành động.
- Deadline và thời gian còn lại.
- Hành động được yêu cầu, chẳng hạn approve, reject hoặc bổ sung thông tin.
- Liên kết mở trực tiếp request trong IDP.
- Hậu quả nếu không phản hồi đúng hạn.

Có thể thiết kế chính sách nhắc và escalation theo mốc:

| Thời điểm | Hành động | Đối tượng |
|---|---|---|
| Khi vào trạng thái chờ | Gửi thông báo yêu cầu hành động | Approver/requester |
| Trước deadline một khoảng định trước | Nhắc lại, nêu thời gian còn lại | Người đang giữ bước |
| Khi deadline vừa qua | Ghi nhận quá hạn và thông báo owner workflow | Người xử lý và nhóm liên quan |
| Sau ngưỡng escalation | Chuyển tới approver dự phòng hoặc quản lý | Cấp tiếp theo |
| Trước khi request hết hiệu lực | Cảnh báo khả năng hết hạn | Requester và owner |
| Khi hết hạn | Đóng hoặc giải phóng reservation theo chính sách | Các bên liên quan |

Khoảng nhắc cần phù hợp với thời hạn. Request có deadline 15 phút không cần cùng lịch nhắc với request có deadline 5 ngày. Tránh gửi thông báo lặp quá dày; có thể gộp thông báo hoặc chỉ gửi khi trạng thái, người chịu trách nhiệm hay mức độ khẩn cấp thay đổi.

Escalation phải tuân theo quyền và quy trình phê duyệt. Việc approver quá hạn không có nghĩa hệ thống tự động approve. Với yêu cầu nhạy cảm như production access, nếu không có quyết định trước deadline thì cần chuyển cấp, giữ trạng thái chờ hoặc từ chối theo chính sách đã công bố.

## 7. Điều kiện có thể thay đổi trong lúc request đang chờ

Một request hợp lệ lúc gửi chưa chắc vẫn hợp lệ lúc thực thi. Những điều kiện thường thay đổi gồm:

- **Danh tính và thành viên nhóm:** requester có thể rời nhóm, tài khoản bị khóa hoặc vai trò thay đổi.
- **Quyền:** quyền tạo tài nguyên hoặc truy cập môi trường có thể bị thu hồi.
- **Chính sách:** quy định về vùng triển khai, phân loại dữ liệu hoặc phê duyệt có thể được cập nhật.
- **Quota và ngân sách:** nhóm khác có thể sử dụng hết quota, hạn mức có thể giảm hoặc ngân sách bị đóng băng.
- **Năng lực hạ tầng:** cluster có thể hết capacity, vùng có thể gặp sự cố hoặc loại instance không còn khả dụng.
- **Thông tin dịch vụ:** owner, service criticality, repository hoặc environment có thể thay đổi.
- **Thời gian và lịch:** execution window có thể bị thay đổi hoặc đóng do incident.
- **Dữ liệu request:** requester có thể sửa region, profile tài nguyên, thời lượng quyền hoặc mục tiêu triển khai.

Hệ thống cần xác định điều kiện nào được chụp lại tại thời điểm gửi, điều kiện nào phải kiểm tra lại trước khi thực thi và điều kiện nào cần kiểm tra liên tục trong workflow.

## 8. Phân biệt snapshot, revalidation và điều kiện liên tục

Không phải mọi dữ liệu đều cần cập nhật theo thời gian thực. Nếu thay đổi mọi trường trong request theo dữ liệu mới nhất, lịch sử quyết định có thể mất tính nhất quán. Nếu giữ nguyên tất cả dữ liệu tại thời điểm gửi, hệ thống có thể thực hiện hành động dựa trên quyền hoặc chính sách đã hết hiệu lực.

Có thể chia thành ba nhóm:

### Snapshot để giữ lịch sử quyết định

Snapshot là bản ghi những thông tin và phiên bản chính sách được dùng khi tiếp nhận hoặc phê duyệt request. Ví dụ:

- Người gửi và nhóm tại thời điểm gửi.
- Nội dung yêu cầu và các tham số đã xác nhận.
- Phiên bản policy được dùng để đánh giá.
- Người phê duyệt, thời điểm và quyết định.
- Lý do, ticket hoặc bằng chứng đi kèm.

Snapshot giúp giải thích tại sao request được tiếp nhận hoặc phê duyệt. Không nên âm thầm thay đổi snapshot khi requester sửa yêu cầu; cần tạo revision mới.

### Revalidation trước hành động có tác động

Một số điều kiện phải được xác minh lại ngay trước khi thực thi:

- Requester hoặc service identity còn được phép thực hiện hành động không?
- Approver có thẩm quyền tại thời điểm thực thi không?
- Policy hiện tại còn cho phép request không?
- Quota và capacity còn đủ không?
- Environment có đang trong trạng thái được phép thay đổi không?
- Approval còn hiệu lực và đúng với revision hiện tại không?

Nếu một điều kiện không còn đạt, workflow chuyển sang trạng thái cần xử lý, chẳng hạn `Revalidating`, `Needs approval` hoặc `Blocked`. Không được coi một approval cũ là chấp thuận cho nội dung request đã thay đổi đáng kể.

### Theo dõi điều kiện liên tục

Một số điều kiện phải được theo dõi trong suốt quá trình chạy, đặc biệt với workflow dài hoặc tài nguyên được giữ chỗ. Ví dụ, reservation có thể hết hạn, execution window có thể bị đóng hoặc hệ thống phụ thuộc có thể chuyển sang trạng thái sự cố.

Khi điều kiện liên tục không còn đạt, workflow cần có hành động xác định: tạm dừng an toàn, hủy bước chưa thực hiện, giải phóng reservation hoặc yêu cầu đánh giá lại. Với thao tác đã bắt đầu, cần xem xét khả năng rollback hoặc compensation.

## 9. Xử lý khi điều kiện thay đổi sau phê duyệt

Một trường hợp quan trọng là request đã được duyệt nhưng chưa được thực hiện. Nếu nội dung hoặc điều kiện thay đổi, approval có thể không còn hợp lệ.

Ví dụ, người dùng yêu cầu môi trường staging với profile `small`. Approver chấp thuận. Trong lúc chờ capacity, requester sửa profile thành `large`. Đây là thay đổi ảnh hưởng đến chi phí và quota; hệ thống cần tạo revision mới, đánh giá lại policy và yêu cầu phê duyệt lại nếu quy tắc yêu cầu.

Có thể phân loại thay đổi:

| Loại thay đổi | Cách xử lý gợi ý |
|---|---|
| Thay đổi mô tả hoặc thông tin liên hệ | Lưu revision; không nhất thiết phê duyệt lại |
| Thay đổi tham số kỹ thuật không ảnh hưởng rủi ro | Revalidate tự động theo policy |
| Thay đổi tài nguyên, region hoặc chi phí | Đánh giá quota và có thể yêu cầu approval mới |
| Thay đổi môi trường sang production | Yêu cầu đánh giá và phê duyệt theo luồng production |
| Thay đổi requester/owner | Xác minh danh tính, quyền và trách nhiệm |
| Thay đổi thời lượng hoặc phạm vi quyền | Đánh giá lại least privilege và thời hạn |
| Policy hoặc risk level thay đổi | Revalidate theo policy hiện hành; áp dụng quy tắc chuyển tiếp đã công bố |

Một approval cần gắn với request revision hoặc fingerprint của các trường quan trọng. Khi những trường đó thay đổi, hệ thống biết quyết định trước có còn áp dụng hay không.

## 10. Quản lý reservation và quota trong thời gian chờ

Một số request cần giữ chỗ tài nguyên trước khi thực thi. Ví dụ, người dùng yêu cầu một môi trường có dung lượng nhất định và muốn triển khai vào một execution window đã đặt trước. Nếu reservation không có thời hạn, tài nguyên có thể bị giữ lâu dù request không còn được theo đuổi.

Reservation nên có:

- Resource hoặc quota được giữ.
- Request ID và requester/owner.
- Thời điểm bắt đầu, hết hạn và thời lượng giữ chỗ.
- Trạng thái reservation.
- Điều kiện giải phóng hoặc gia hạn.
- Quy tắc xử lý khi request bị hủy, hết hạn hoặc thất bại.

Reservation cần có TTL (time to live) phù hợp. Trước khi hết hạn, workflow có thể nhắc requester xác nhận tiếp tục. Nếu request hết hạn hoặc bị hủy, hệ thống giải phóng tài nguyên giữ chỗ. Nếu cần gia hạn, phải kiểm tra lại quota và chính sách.

Cần phân biệt quota được tính toán với capacity thực tế. Quota có thể cho phép nhóm yêu cầu thêm tài nguyên, nhưng cluster vẫn không có capacity tức thời. Ngược lại, cluster có thể còn capacity nhưng nhóm đã chạm hạn mức. Thông báo nên cho biết request đang chờ vì nguyên nhân nào và có lựa chọn thay thế nào được phép.

## 11. Quản lý thay đổi chính sách và quyền

Policy có thể thay đổi trong khi request đang chờ. Có hai cách xử lý cực đoan cần tránh: luôn dùng policy cũ dù rủi ro mới xuất hiện, hoặc âm thầm áp policy mới mà không giải thích ảnh hưởng tới request đã được duyệt.

Một chính sách chuyển tiếp cần quy định:

- Policy version nào được dùng khi tiếp nhận và phê duyệt.
- Những thay đổi nào áp dụng ngay cho request đang chờ.
- Những thay đổi nào chỉ áp dụng cho request mới.
- Điều kiện nào bắt buộc revalidation trước khi thực thi.
- Khi nào approval cũ mất hiệu lực.
- Ai có quyền quyết định ngoại lệ và cách ghi audit.

Với kiểm soát bảo mật bắt buộc, policy mới có thể cần áp dụng ngay cả với request đang chờ. Khi đó hệ thống nên giải thích yêu cầu nào không còn đạt và hướng dẫn cách khắc phục. Với thay đổi không ảnh hưởng rủi ro, có thể duy trì policy snapshot đã được duyệt trong phạm vi thời hạn cho phép.

Quyền của requester và approver cũng cần được kiểm tra lại. Một người có thể đã rời nhóm hoặc mất vai trò sau khi gửi request. Việc người đó từng có quyền không đảm bảo họ vẫn có quyền tại thời điểm thực thi. Approval nhạy cảm nên xác minh quyền của approver tại thời điểm quyết định và, nếu cần, trước khi thực hiện.

## 12. Thay đổi request và quản lý revision

Cho phép người dùng sửa request trong lúc chờ có thể giúp tránh hủy và tạo lại, nhưng cần kiểm soát thay đổi. Mỗi revision nên lưu:

- Số revision và thời điểm thay đổi.
- Người hoặc hệ thống thay đổi.
- Các trường đã thay đổi và giá trị trước/sau theo chính sách lưu trữ.
- Lý do thay đổi.
- Những bước cần chạy lại.
- Approval nào còn hiệu lực và approval nào cần làm mới.
- Ảnh hưởng tới deadline, quota và reservation.

Không phải trường nào cũng được sửa ở mọi trạng thái. Khi workflow đã bắt đầu cấp phát hoặc triển khai, thay đổi region hoặc loại tài nguyên có thể không an toàn. Hệ thống có thể yêu cầu hủy request hiện tại và tạo request mới.

Nên xác định quy tắc rõ:

- Trước khi accepted: requester có thể sửa hoặc rút yêu cầu.
- Khi chờ approval: thay đổi trường quan trọng tạo revision mới và reset approval liên quan.
- Khi chờ capacity: thay đổi profile hoặc region yêu cầu kiểm tra lại reservation.
- Khi đang thực thi: chỉ cho phép thay đổi được workflow hỗ trợ; nếu không, cần hủy an toàn.
- Sau khi hoàn tất: thay đổi được thực hiện qua request mới hoặc quy trình cập nhật riêng.

## 13. Hết hạn, hủy và xử lý workflow bị treo

Request có thể hết hạn do requester không phản hồi, approval không được xử lý, reservation hết TTL hoặc execution window đã qua. Cần phân biệt lý do hết hạn để người dùng biết cách tiếp tục.

Một request hết hạn có thể:

- Được đóng với trạng thái `Expired`.
- Giải phóng reservation và quota đã giữ.
- Thu hồi quyền tạm thời đã cấp cho workflow nếu có.
- Giữ lại lịch sử và kết quả các bước đã hoàn thành.
- Cho phép requester gửi lại hoặc tạo request mới từ dữ liệu cũ.
- Thông báo owner và requester về lý do, thời điểm và bước tiếp theo.

Hủy cũng cần xử lý theo trạng thái. Nếu request chưa thực hiện hành động nào, có thể hủy ngay. Nếu đã tạo một phần tài nguyên, workflow cần compensation để xóa hoặc giải phóng phần đã tạo nếu điều đó an toàn. Với tài nguyên có dữ liệu hoặc phụ thuộc, có thể cần chuyển sang quy trình cleanup có phê duyệt.

Không nên chỉ đổi trạng thái sang `Cancelled` mà bỏ lại tài nguyên. Workflow phải ghi nhận hành động bù, kết quả cleanup và những tài nguyên còn tồn tại cần owner xử lý.

## 14. Ví dụ: yêu cầu cấp môi trường development đang chờ capacity

Một lập trình viên gửi yêu cầu tạo môi trường development cho `orders-api` với profile `medium`. Workflow xác thực người gửi, kiểm tra policy và quota, sau đó phát hiện cluster đang thiếu capacity. Request được chấp nhận và chuyển sang `Waiting for capacity`.

Trong thời gian chờ:

1. IDP lưu request ID, service ID, owner, profile, policy version và thời điểm tiếp nhận.
2. Workflow đặt target completion time và thời hạn giữ chỗ nếu có reservation.
3. Người dùng thấy trạng thái chờ capacity, nguyên nhân và thời gian cập nhật gần nhất.
4. Hệ thống theo dõi capacity và gửi thông báo khi có thay đổi đáng kể.
5. Trước khi cấp phát, workflow xác minh lại requester còn quyền, quota còn đủ và policy hiện hành cho phép profile.
6. Nếu mọi điều kiện đạt, workflow cấp phát và cập nhật catalog.
7. Nếu quota đã bị nhóm khác sử dụng hết, workflow giữ trạng thái blocked hoặc đề xuất profile nhỏ hơn nếu policy cho phép.
8. Nếu requester đổi profile, hệ thống tạo revision mới và đánh giá lại điều kiện liên quan.
9. Nếu request hết hạn, reservation được giải phóng và người dùng nhận hướng dẫn gửi lại.

Luồng này tránh việc cấp phát dựa trên quota hoặc quyền đã thay đổi. Đồng thời, người dùng có thể biết request đang chờ vì capacity chứ không phải vì thiếu người phê duyệt.

~~~mermaid
flowchart TD
    A[Request submitted] --> B[Validate input and identity]
    B --> C[Evaluate policy and quota]
    C --> D{Conditions met?}
    D -->|No: missing data| E[Waiting for requester]
    D -->|No: capacity| F[Waiting for capacity]
    D -->|Yes| G[Approval if required]
    E --> H[Response deadline]
    H --> I{Response received?}
    I -->|No| X[Expire request]
    I -->|Yes| C
    F --> J[Capacity available]
    J --> K[Revalidate identity, quota and policy]
    G --> K
    K --> L{Still valid?}
    L -->|No| M[Blocked or new approval]
    L -->|Yes| N[Execute provisioning]
    N --> O[Verify and complete]
    M --> P[Notify requester and owner]
    O --> Q[Update catalog and audit]
~~~

## 15. Kiến trúc thực thi workflow có deadline

Để quản lý thời gian và thay đổi điều kiện, workflow engine cần lưu trạng thái bền vững và hỗ trợ timer, event, retry, timeout cùng thao tác bù. Không nên dựa vào bộ đếm ở trình duyệt hoặc tiến trình tạm thời của một worker.

Các thành phần thường có:

- **Request API:** nhận request, kiểm tra định dạng, tạo request ID và revision.
- **Workflow engine:** điều phối trạng thái, bước tự động, approval, timer và timeout.
- **Policy service:** đánh giá quyền và điều kiện theo policy version.
- **Identity provider:** xác minh người dùng hoặc workload.
- **Quota/capacity service:** cung cấp hạn mức và khả năng tài nguyên.
- **Notification service:** gửi nhắc nhở và escalation.
- **Event store/audit log:** lưu lịch sử chuyển trạng thái, quyết định và thay đổi.
- **Resource provider:** thực hiện cấp phát, triển khai hoặc thu hồi.
- **Catalog integration:** cập nhật metadata sau khi thao tác hoàn tất.

Timer nên được lưu như dữ liệu của workflow để vẫn hoạt động sau khi worker khởi động lại. Event có thể kích hoạt revalidation, ví dụ thành viên nhóm thay đổi, policy mới được công bố hoặc capacity vừa được giải phóng.

### Thiết kế retry và idempotency

Hệ thống có thể nhận event trùng hoặc gọi lại một bước sau timeout. Các hành động tạo tài nguyên cần có idempotency key hoặc định danh tài nguyên gắn với request. Nếu không, một lần retry có thể tạo hai môi trường giống nhau.

Workflow nên ghi nhận kết quả từng bước trước khi chuyển tiếp. Khi nhận lại event, engine kiểm tra trạng thái và không lặp hành động đã hoàn tất. Với thao tác không thể thực hiện idempotent, cần có bước truy vấn trạng thái thực tế trước khi retry.

### Không dùng timer để thay thế deadline policy

Timer chỉ kích hoạt sự kiện tại thời điểm nhất định. Chính sách mới quyết định hành động nào được phép khi timer chạy. Ví dụ, tới hạn approval có thể kích hoạt escalation, nhưng không được tự approve nếu policy không cho phép. Tới hạn reservation có thể kích hoạt cleanup, nhưng phải xác minh tài nguyên thuộc request nào trước khi giải phóng.

## 16. Audit và khả năng giải thích quyết định

Khi request bị trì hoãn, hết hạn hoặc phải phê duyệt lại, người dùng và đội vận hành cần biết điều gì đã xảy ra. Audit log nên ghi lại:

- Request ID và revision.
- Người gửi, owner và approver.
- Thời điểm submit, accept, pause, resume, approve, reject, execute và complete.
- Trạng thái trước/sau và lý do chuyển trạng thái.
- Deadline cũ/mới và nguyên nhân thay đổi.
- Policy version, kết quả revalidation và các điều kiện không đạt.
- Quota/capacity snapshot và reservation ID.
- Các notification và escalation đã gửi.
- Các hành động thực tế và kết quả compensation/cleanup.

Audit cần chống sửa đổi ngoài quy trình, có quyền truy cập phù hợp và tuân theo thời hạn lưu giữ. Không nên ghi secret hoặc dữ liệu nhạy cảm vào log chỉ để tăng khả năng truy vết. Có thể lưu tham chiếu tới dữ liệu đã được bảo vệ thay vì sao chép nội dung.

Thông báo cho người dùng nên giải thích quyết định ở mức có thể hành động. Ví dụ: “Yêu cầu đang chờ vì quota của nhóm đã đạt hạn mức” hữu ích hơn “Policy evaluation failed”. Nếu không thể tiết lộ chi tiết policy, giao diện vẫn có thể cung cấp mã lý do, nhóm phụ trách và quy trình yêu cầu xem xét.

## 17. Đo lường hiệu quả quản lý thời hạn và điều kiện chờ

Đội nền tảng cần đo cả thời gian thực tế và độ tin cậy của quy trình. Chỉ đo thời gian xử lý tự động có thể bỏ qua phần lớn trải nghiệm chờ phê duyệt hoặc capacity.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| End-to-end | Median, p90 và p95 từ accepted tới kết quả cuối | Người dùng chờ bao lâu |
| SLA/deadline | Tỷ lệ hoàn tất trong target; số request quá hạn | Quy trình có đáp ứng cam kết không |
| Waiting time | Thời gian chờ approval, requester và capacity | Bước nào gây chậm |
| Response | Thời gian approver/requester phản hồi | Trách nhiệm phản hồi có rõ không |
| Expiration | Tỷ lệ request hết hạn và nguyên nhân | Deadline có phù hợp không |
| Revalidation | Tỷ lệ request phải đánh giá lại và lý do | Điều kiện thay đổi thường xuyên đến đâu |
| Approval churn | Tỷ lệ approval mất hiệu lực sau khi request sửa | Quy trình có nhiều thay đổi sau phê duyệt không |
| Resource efficiency | Thời gian reservation và tỷ lệ reservation hết hạn | Tài nguyên có bị giữ không cần thiết không |
| Reliability | Tỷ lệ retry, duplicate action và compensation failure | Workflow có vận hành an toàn không |
| Experience | Số lần người dùng hỏi trạng thái; điểm nỗ lực | Trạng thái và thông báo có rõ không |

Cần xác định mẫu số và phân đoạn theo loại request, môi trường và mức độ rủi ro. Một request production có thể có nhiều bước phê duyệt hơn request development; so sánh trực tiếp hai nhóm sẽ không có ý nghĩa nếu không xét loại quy trình.

Cũng cần đo cả thời gian end-to-end và thời gian thuộc trách nhiệm của từng bên. Điều này giúp tìm ra điểm nghẽn mà không che giấu thời gian người dùng phải chờ. Nếu đồng hồ SLA tạm dừng, dashboard vẫn nên hiển thị waiting duration để phản ánh trải nghiệm thực tế.

## 18. Những sai lầm cần tránh

- **Chỉ lưu một deadline chung:** không phân biệt target hoàn tất, response deadline, execution window và expiration.
- **Dừng đồng hồ cho mọi trạng thái chờ:** số liệu đẹp nhưng không phản ánh thời gian người dùng thực sự chờ.
- **Tự động approve khi approver quá hạn:** có thể vượt qua kiểm soát bắt buộc.
- **Giữ approval cũ sau khi nội dung request thay đổi:** quyết định không còn áp dụng cho revision hiện tại.
- **Chỉ kiểm tra quyền lúc submit:** requester có thể mất quyền trước khi hành động được thực hiện.
- **Dùng policy snapshot làm điều kiện duy nhất:** rủi ro mới có thể xuất hiện trong lúc chờ.
- **Luôn áp policy mới mà không có quy tắc chuyển tiếp:** request đã duyệt có thể bị thay đổi bất ngờ và khó giải thích.
- **Giữ reservation vô thời hạn:** quota và capacity bị chiếm dụng dù request không còn hoạt động.
- **Retry thao tác tạo tài nguyên mà không idempotency:** có thể tạo tài nguyên trùng.
- **Hủy workflow nhưng bỏ lại tài nguyên:** gây chi phí và rủi ro vận hành.
- **Thông báo không nêu người cần hành động:** người nhận không biết phải làm gì.
- **Không lưu lịch sử deadline và revision:** khó giải thích vì sao request quá hạn hoặc cần phê duyệt lại.

## 19. Tiêu chí của một quy trình yêu cầu có thời hạn đáng tin cậy

Một workflow IDP có thể quản lý tốt thời hạn và điều kiện thay đổi thường đáp ứng những tiêu chí sau:

- Mỗi loại request có target, response deadline, expiration và execution window phù hợp.
- Trạng thái chờ thể hiện rõ đang chờ ai hoặc điều kiện nào.
- Đồng hồ tổng và đồng hồ từng giai đoạn có quy tắc pause/resume minh bạch.
- Nhắc nhở và escalation hướng tới đúng người, không tự vượt qua approval bắt buộc.
- Snapshot lưu lịch sử quyết định; revalidation kiểm tra quyền, policy, quota và capacity trước khi thực thi.
- Thay đổi request tạo revision và đánh giá lại approval liên quan.
- Reservation có TTL và được giải phóng khi request hết hạn hoặc hủy.
- Retry, timeout, idempotency và compensation được thiết kế cho từng hành động.
- Audit lưu đầy đủ trạng thái, deadline, quyết định và điều kiện thay đổi.
- Dashboard đo end-to-end time, waiting time, deadline compliance, expiration và trải nghiệm người dùng.

Khi quản lý thời hạn cùng với điều kiện trong lúc chờ, IDP giúp người dùng hiểu request đang ở đâu và khi nào cần hành động. Đội nền tảng có thể phát hiện điểm nghẽn, nhắc đúng người và xử lý yêu cầu quá hạn theo chính sách. Trước khi cấp tài nguyên, cấp quyền hoặc triển khai, hệ thống xác minh rằng điều kiện hiện tại vẫn hợp lệ. Nhờ đó, workflow duy trì được tính dự đoán, khả năng giải thích và mức kiểm soát cần thiết trong suốt vòng đời yêu cầu.

