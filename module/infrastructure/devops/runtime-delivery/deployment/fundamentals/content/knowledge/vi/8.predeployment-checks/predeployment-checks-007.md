# Xác nhận cửa sổ thay đổi và người có quyền quyết định

Một kế hoạch triển khai có thể đã sẵn sàng về kỹ thuật nhưng vẫn chưa đủ điều kiện để bắt đầu. Thời điểm thực hiện có thể trùng với giờ cao điểm, đợt chốt sổ, lịch bảo trì của một dịch vụ phụ thuộc hoặc thời gian không có người trực phù hợp. Người chịu trách nhiệm quyết định cũng có thể chưa được xác định rõ. Nếu bắt đầu khi các điều kiện này chưa được thống nhất, nhóm có thể phải dừng giữa chừng hoặc không có người đủ thẩm quyền để quyết định tiếp tục, thu hẹp phạm vi hay khôi phục.

**Cửa sổ thay đổi (change window)** là khoảng thời gian đã được thống nhất để thực hiện một thay đổi trong điều kiện vận hành cụ thể. **Người có quyền quyết định** là cá nhân hoặc vai trò được giao quyền đưa ra quyết định cho phép bắt đầu, tiếp tục, tạm dừng hoặc kết thúc thay đổi theo chính sách của tổ chức. Hai yếu tố này cần được xác nhận trước khi triển khai để nhóm biết khi nào được phép hành động và ai sẽ đưa ra quyết định khi tình hình thay đổi.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, việc xác nhận cửa sổ và quyền quyết định là một phần của kiểm tra trước triển khai. Nó kết nối kế hoạch kỹ thuật với lịch vận hành, sự sẵn sàng của các nhóm liên quan và trách nhiệm xử lý khi rollout không diễn ra như dự kiến.

## 1. Cửa sổ thay đổi là gì?

Cửa sổ thay đổi là khoảng thời gian được dành riêng để thực hiện một hoạt động có thể ảnh hưởng tới hệ thống, dữ liệu hoặc người dùng. Khoảng thời gian này thường xác định:

- Thời điểm bắt đầu sớm nhất và thời điểm kết thúc muộn nhất.
- Múi giờ áp dụng và cách diễn giải thời gian.
- Những dịch vụ, môi trường, khu vực hoặc nhóm người dùng bị tác động.
- Các bước được phép thực hiện trong khoảng thời gian đó.
- Thời gian dự phòng để kiểm tra và khôi phục.
- Người thực hiện, người giám sát và người có quyền quyết định.
- Điều kiện cho phép bắt đầu, tiếp tục, dừng hoặc kéo dài cửa sổ.

Cửa sổ thay đổi không chỉ là lịch đặt một cuộc họp. Nó là ranh giới vận hành: nhóm phải hoàn thành công việc trong khoảng thời gian đã định hoặc có quyết định rõ ràng về việc dừng, khôi phục hay xin gia hạn.

Ví dụ, nhóm có thể dành 90 phút để triển khai phiên bản mới của dịch vụ đơn hàng vào buổi tối, khi lưu lượng thấp hơn. Trong khoảng này, nhóm cập nhật workload, kiểm tra readiness, chạy smoke test, chuyển lưu lượng theo từng bước và theo dõi chỉ số. Kế hoạch cũng phải dành đủ thời gian để quay lại artifact trước đó nếu lỗi vượt ngưỡng.

## 2. Vì sao cần xác nhận cửa sổ trước khi triển khai?

Thời điểm triển khai ảnh hưởng tới cả xác suất xảy ra sự cố và khả năng xử lý sự cố. Một thay đổi giống nhau có thể có mức rủi ro vận hành khác nhau tùy thời điểm.

Các lý do thường gặp gồm:

- **Lưu lượng người dùng:** triển khai vào giờ cao điểm có thể làm tăng số người bị ảnh hưởng nếu rollout gây lỗi.
- **Nghiệp vụ theo lịch:** hệ thống có thể có kỳ chốt sổ, xử lý lương, đối soát thanh toán, nhập dữ liệu hoặc chạy batch quan trọng.
- **Phụ thuộc bên ngoài:** nhà cung cấp có thể có lịch bảo trì hoặc giới hạn thời gian hỗ trợ.
- **Sự sẵn sàng của nhân sự:** cần có người hiểu hệ thống, người có quyền dừng rollout và người xử lý database hoặc mạng.
- **Khả năng khôi phục:** một thay đổi cần thời gian đồng bộ dữ liệu hoặc hoàn tác phải có đủ thời gian trong cửa sổ.
- **Phối hợp liên nhóm:** nhiều dịch vụ có thể cần được cập nhật theo thứ tự hoặc đồng thời.
- **Yêu cầu quản trị:** một số môi trường có lịch đóng băng thay đổi hoặc quy định phê duyệt riêng.

Một cửa sổ được chọn chỉ vì lưu lượng thấp có thể vẫn không phù hợp nếu không có DBA, service owner hoặc nhà cung cấp cần thiết trong thời gian đó. Ngược lại, một khung giờ có nhiều người trực nhưng trùng với kỳ xử lý nghiệp vụ quan trọng cũng có thể không phù hợp.

## 3. Chọn cửa sổ thay đổi dựa trên tác động

Việc chọn thời điểm nên bắt đầu từ loại thay đổi và phạm vi ảnh hưởng.

### Những yếu tố cần đánh giá

1. **Mức độ quan trọng của dịch vụ:** dịch vụ có SLO nghiêm ngặt hoặc phục vụ giao dịch trọng yếu cần thời điểm và mức giám sát phù hợp.
2. **Mẫu lưu lượng:** xác định giờ cao điểm, giờ thấp điểm, ngày trong tuần và các đợt tăng tải theo mùa.
3. **Lịch nghiệp vụ:** kiểm tra batch, chốt sổ, đối soát, đồng bộ dữ liệu, chiến dịch hoặc sự kiện quan trọng.
4. **Lịch bảo trì phụ thuộc:** kiểm tra database, broker, cloud platform, DNS, cổng thanh toán và nhà cung cấp liên quan.
5. **Khả năng phục vụ trong lúc rollout:** xác nhận capacity còn lại khi một số instance bị thay thế hoặc đưa ra khỏi load balancer.
6. **Thời gian kiểm tra:** dành đủ thời gian cho health check, smoke test, kiểm thử nghiệp vụ và quan sát sau thay đổi.
7. **Thời gian khôi phục:** ước lượng thời gian cần để dừng rollout, chuyển lưu lượng và khôi phục ứng dụng hoặc cấu hình.
8. **Khả năng hỗ trợ:** xác nhận người trực và người có quyền quyết định sẵn sàng trong toàn bộ khoảng thời gian.

Không nên chọn cửa sổ chỉ dựa trên thời gian triển khai dự kiến. Ví dụ, cập nhật một Deployment có thể mất 10 phút, nhưng kiểm tra giao dịch, theo dõi độ trễ và quyết định mở rộng có thể cần thêm 30–45 phút. Nếu có khả năng phải rollback, cửa sổ cần đủ thời gian để thực hiện và xác minh việc khôi phục.

### Cửa sổ theo mức ảnh hưởng

| Loại thay đổi | Đặc điểm cửa sổ thường cần |
|---|---|
| Thay đổi nhỏ, phạm vi hẹp | Có thể dùng khung giờ vận hành bình thường nếu quy trình đã được phê duyệt và có người giám sát |
| Cập nhật một dịch vụ có lưu lượng đáng kể | Chọn thời điểm phù hợp với mẫu lưu lượng, có người trực và thời gian quan sát |
| Migration hoặc thay đổi dữ liệu | Cần tính tới thời gian chạy, khóa, đồng bộ, backup và phương án phục hồi |
| Thay đổi hạ tầng hoặc dịch vụ dùng chung | Cần phối hợp lịch của các consumer, chủ sở hữu phụ thuộc và đội nền tảng |
| Thay đổi có ảnh hưởng bảo mật hoặc giao dịch trọng yếu | Cần cửa sổ được xác nhận bởi các bên có trách nhiệm và cơ chế giám sát tăng cường |

Đây là định hướng. Chính sách của tổ chức và yêu cầu dịch vụ quyết định thời gian cụ thể.

## 4. Phân biệt change window, maintenance window và freeze period

Các thuật ngữ này có liên hệ nhưng không đồng nghĩa.

- **Change window:** khoảng thời gian cho phép thực hiện một thay đổi cụ thể hoặc một nhóm thay đổi đã xác định.
- **Maintenance window:** khoảng thời gian dành cho bảo trì hệ thống, có thể gồm nâng cấp, vá lỗi, thay phần cứng hoặc hoạt động vận hành định kỳ.
- **Change freeze period:** khoảng thời gian tổ chức hạn chế hoặc không cho phép thay đổi thông thường, thường áp dụng trước sự kiện kinh doanh lớn hoặc trong giai đoạn cần ổn định cao.

Một change window có thể nằm bên trong maintenance window. Một change window thông thường có thể bị cấm bởi freeze period, trừ khi thay đổi đáp ứng quy trình ngoại lệ hoặc khẩn cấp đã được tổ chức định nghĩa.

Không nên xem việc có maintenance window là bằng chứng tự động cho phép mọi thay đổi. Thay đổi vẫn cần phạm vi, người thực hiện, đánh giá rủi ro và quyết định phù hợp.

## 5. Kiểm tra lịch trước khi chốt thời gian

Trước khi xác nhận cửa sổ, nhóm cần đối chiếu các lịch có thể ảnh hưởng:

- Lịch triển khai của những nhóm khác.
- Lịch bảo trì nền tảng và cơ sở dữ liệu.
- Lịch chạy batch, ETL, backup và đối soát.
- Lịch phát hành của dịch vụ phụ thuộc.
- Lịch chiến dịch hoặc sự kiện có lưu lượng tăng cao.
- Lịch trực và thời gian nghỉ của những người cần tham gia.
- Lịch đóng băng thay đổi và các ngày nghỉ lễ tại khu vực phục vụ.

Nếu dịch vụ chạy ở nhiều múi giờ, cần ghi thời gian theo múi giờ có tên rõ ràng và kèm thời gian UTC khi cần phối hợp liên vùng. Không nên chỉ ghi “22:00” mà không nói đó là giờ của khu vực nào.

Ví dụ:

~~~text
Change window:
2026-12-10 22:00–23:30 Asia/Ho_Chi_Minh
2026-12-10 15:00–16:30 UTC
~~~

Khi lịch thay đổi do sự cố hoặc hoạt động kinh doanh, nhóm cần cập nhật thông tin ở nơi mọi người cùng theo dõi. Tin nhắn rời rạc hoặc lời xác nhận miệng khó giúp người trực sau đó xác định thời gian được phép triển khai.

## 6. Xác định người có quyền quyết định

Một kế hoạch cần chỉ rõ ai có quyền đưa ra quyết định ở từng thời điểm. Có thể có nhiều vai trò tham gia, nhưng quyền quyết định phải rõ để tránh tình trạng nhiều người cùng nghĩ người khác sẽ quyết định.

Các quyết định thường cần được phân công:

- **Cho phép bắt đầu (go/no-go):** xác nhận điều kiện trước triển khai đã đạt và cửa sổ còn hiệu lực.
- **Cho phép tiếp tục:** quyết định mở rộng rollout sau khi canary hoặc bước đầu tiên đạt tiêu chí.
- **Tạm dừng:** dừng chuyển lưu lượng hoặc dừng các bước tiếp theo khi có tín hiệu bất thường.
- **Khôi phục:** quyết định kích hoạt rollback hoặc roll-forward theo kế hoạch.
- **Gia hạn cửa sổ:** cho phép tiếp tục ngoài thời gian ban đầu khi chính sách và điều kiện vận hành cho phép.
- **Kết thúc thay đổi:** xác nhận triển khai đã hoàn tất và các điều kiện sau phát hành đã đạt.

Người có quyền quyết định có thể là change approver, service owner, incident commander hoặc người được ủy quyền theo quy trình. Vai trò cụ thể phụ thuộc loại thay đổi và chính sách của tổ chức.

### Người đề xuất không mặc nhiên là người phê duyệt

Người viết kế hoạch thường hiểu rõ thay đổi nhưng có thể không có quyền chấp nhận mọi rủi ro của dịch vụ. Người có quyền quyết định cần có đủ thông tin và thẩm quyền phù hợp. Với thay đổi rủi ro cao, cần có ý kiến của các chủ sở hữu dữ liệu, bảo mật hoặc nền tảng theo phạm vi ảnh hưởng.

## 7. Phân biệt vai trò thực hiện, tư vấn và quyết định

Một bảng RACI có thể giúp xác định ai thực hiện (Responsible), ai chịu trách nhiệm cuối cùng (Accountable), ai cần được tham vấn (Consulted) và ai cần được thông báo (Informed).

Ví dụ minh họa:

| Hoạt động | Change owner | Service owner | Operations/on-call | DBA/Data owner | Security | Change approver |
|---|---|---|---|---|---|---|
| Chuẩn bị kế hoạch | R | A | C | C nếu liên quan dữ liệu | C nếu liên quan bảo mật | I |
| Chọn cửa sổ | R | A | C | C nếu có migration | C nếu có yêu cầu | C |
| Phê duyệt thay đổi | R | C | I | C nếu liên quan dữ liệu | C nếu liên quan bảo mật | A |
| Kiểm tra sẵn sàng | R | A | R | R nếu liên quan dữ liệu | R nếu liên quan bảo mật | I |
| Quyết định go/no-go | C | A hoặc người được ủy quyền | C | C | C | I |
| Thực hiện rollout | R | A | R | R cho bước dữ liệu | C | I |
| Dừng hoặc rollback | R | A hoặc người trực được ủy quyền | R | C/R nếu ảnh hưởng dữ liệu | C/R nếu là sự cố bảo mật | I |
| Xác nhận hoàn tất | R | A | C | C | C | I |

RACI trên chỉ là ví dụ. Mỗi tổ chức cần xác định một người hoặc vai trò chịu trách nhiệm cuối cùng cho từng quyết định. Không nên để hai vai trò cùng là Accountable cho cùng một quyết định nếu điều đó làm mờ quyền quyết định.

Đặc biệt, người trực vận hành cần biết họ có được quyền dừng rollout ngay khi ngưỡng an toàn bị vượt hay phải liên hệ change approver trước. Nếu chờ phê duyệt trong lúc lỗi đang lan rộng, thời gian phục hồi có thể tăng đáng kể. Chính sách nên cho phép hành động bảo vệ dịch vụ trong giới hạn đã giao và ghi nhận quyết định sau đó.

## 8. Xác nhận sự sẵn sàng của người tham gia

Một tên người trong kế hoạch không có nghĩa người đó thực sự sẵn sàng. Trước cửa sổ thay đổi, cần xác nhận:

- Người thực hiện có thể tham gia từ đầu đến khi hoàn tất hoặc bàn giao rõ ràng.
- Người trực có thể theo dõi dashboard, cảnh báo và log.
- Người có quyền quyết định có mặt hoặc có người thay thế được ủy quyền.
- DBA/data owner sẵn sàng nếu có migration hoặc thao tác dữ liệu.
- Security sẵn sàng nếu thay đổi liên quan credential, quyền hoặc chính sách.
- Nhóm phụ thuộc hoặc nhà cung cấp có kênh hỗ trợ trong thời gian cần thiết.
- Kênh liên lạc sự cố hoạt động và những người cần thiết có quyền truy cập.

Nếu một người chủ chốt không thể tham gia, cần xác định người thay thế có đủ quyền và hiểu kế hoạch. Việc thay đổi người quyết định vào phút cuối cần được ghi nhận để mọi thành viên biết ai có quyền đưa ra quyết định.

Không nên lên lịch một thay đổi cần DBA trong khi DBA chỉ sẵn sàng ở đầu cửa sổ nhưng migration có thể kéo dài tới cuối. Khả năng hỗ trợ phải bao phủ cả giai đoạn thực hiện, xác minh và khôi phục dự kiến.

## 9. Điều kiện go/no-go trước khi bắt đầu

Ngay trước khi thực hiện, nhóm cần tổ chức một lần xác nhận ngắn để kiểm tra điều kiện thực tế. Việc phê duyệt từ trước không thay thế kiểm tra go/no-go nếu tình hình đã thay đổi.

Các điều kiện thường cần xác nhận:

1. Cửa sổ vẫn còn hiệu lực và chưa có freeze hoặc sự cố ưu tiên cao hơn.
2. Artifact, digest, cấu hình và migration đúng với nội dung đã được duyệt.
3. Kiểm thử và kiểm tra bảo mật bắt buộc đã đạt.
4. Backup hoặc điểm phục hồi cần thiết đã sẵn sàng và có thể truy cập.
5. Các phụ thuộc trọng yếu đang khỏe mạnh.
6. Capacity đủ để thực hiện rollout theo kế hoạch.
7. Dashboard, log, cảnh báo và health check hoạt động.
8. Người thực hiện, người trực và người có quyền quyết định đã xác nhận tham gia.
9. Kế hoạch dừng, rollback hoặc roll-forward đã được hiểu rõ.
10. Không có thay đổi khác làm tăng rủi ro hoặc xung đột trong cùng thời điểm.

Kết quả cần được ghi lại dưới dạng **GO** hoặc **NO-GO**, kèm thời điểm, người quyết định và lý do. Nếu một điều kiện quan trọng chưa đạt, nhóm cần xử lý hoặc dời cửa sổ theo chính sách.

### GO không phải là bảo đảm thành công

GO chỉ xác nhận nhóm có đủ điều kiện để bắt đầu theo kế hoạch tại thời điểm kiểm tra. Trong quá trình rollout, các quyết định tiếp tục, tạm dừng hoặc khôi phục vẫn phụ thuộc vào tín hiệu thực tế và tiêu chí đã thống nhất.

## 10. Quyền quyết định trong từng giai đoạn rollout

Một đợt triển khai có nhiều điểm quyết định, không chỉ có một lần phê duyệt trước khi bắt đầu.

| Giai đoạn | Câu hỏi | Người quyết định cần được xác định |
|---|---|---|
| Trước triển khai | Có được bắt đầu trong cửa sổ này không? | Change approver hoặc người được ủy quyền |
| Sau canary | Tín hiệu có đủ tốt để mở rộng không? | Service owner/rollout owner theo chính sách |
| Khi có cảnh báo | Có dừng hoặc thu hẹp lưu lượng không? | Người trực được quyền dừng và người chỉ huy sự cố |
| Khi cần khôi phục | Có kích hoạt rollback/roll-forward không? | Người có quyền quyết định theo kế hoạch, với quyền khẩn cấp đã định |
| Khi hết cửa sổ | Có tiếp tục, gia hạn hay dừng? | Người có quyền chấp thuận gia hạn |
| Sau xác minh | Có thể đóng thay đổi không? | Service owner hoặc change owner theo quy trình |

Các điểm quyết định nên được ghi vào kế hoạch trước khi triển khai. Ví dụ, sau khi 5% lưu lượng được chuyển sang phiên bản mới, nhóm chỉ tăng lên 25% nếu tỷ lệ lỗi, độ trễ và giao dịch thành công nằm trong ngưỡng trong khoảng quan sát đã định.

Nếu một chỉ số vượt ngưỡng dừng, người được giao quyền phải có thể dừng rollout ngay. Việc dừng không cần chờ đến cuối cửa sổ hoặc chờ một cuộc họp mới.

## 11. Khi nào cần dời hoặc hủy cửa sổ?

Một cửa sổ đã được đặt lịch vẫn có thể mất hiệu lực nếu điều kiện thay đổi. Các trường hợp nên xem xét dời hoặc hủy gồm:

- Dịch vụ đang có incident hoặc chỉ số vận hành đã suy giảm.
- Một thay đổi khẩn cấp khác đang chiếm nguồn lực hoặc làm tăng rủi ro.
- Phụ thuộc trọng yếu đang bảo trì hoặc không ổn định.
- Người có quyền quyết định hoặc người trực cần thiết không thể tham gia.
- Artifact, cấu hình hoặc migration khác với nội dung đã được duyệt.
- Kiểm thử bắt buộc thất bại hoặc còn lỗi nghiêm trọng chưa xử lý.
- Backup, phục hồi hoặc công cụ triển khai không sẵn sàng.
- Thời gian còn lại không đủ cho rollout, xác minh và khôi phục.
- Có freeze period hoặc yêu cầu kinh doanh mới.

Việc dời lịch cần thông báo tới những người liên quan, cập nhật lịch chính thức và nêu lý do. Không nên âm thầm bắt đầu vào thời điểm khác vì điều đó có thể làm mất hiệu lực phê duyệt hoặc khiến người trực không sẵn sàng.

## 12. Xử lý khi triển khai vượt quá cửa sổ

Một số thay đổi kéo dài hơn dự kiến. Khi gần hết cửa sổ, nhóm cần đánh giá trạng thái hiện tại:

- Rollout đã hoàn tất chưa?
- Phiên bản mới đã nhận lưu lượng chưa?
- Có request hoặc migration đang chạy không?
- Dừng ở trạng thái hiện tại có an toàn không?
- Cần bao nhiêu thời gian để hoàn tất xác minh hoặc khôi phục?
- Người có quyền quyết định có thể chấp thuận gia hạn không?
- Có lịch hoặc hoạt động khác bắt đầu ngay sau cửa sổ không?

Không nên tự động kéo dài cửa sổ vì tiến trình đã bắt đầu. Việc gia hạn cần có người có quyền quyết định, lý do, thời lượng mới và xác nhận rằng nhân sự cùng phụ thuộc vẫn sẵn sàng.

Nếu không được gia hạn, nhóm cần thực hiện phương án đã định: dừng ở trạng thái an toàn, khôi phục phiên bản trước hoặc hoàn tất một bước có thể dừng an toàn. Với migration không thể dừng giữa chừng, kế hoạch trước triển khai phải xác định rõ điểm an toàn và thời gian dự phòng.

## 13. Ví dụ: xác nhận cửa sổ cho triển khai dịch vụ thanh toán

Giả sử nhóm chuẩn bị triển khai phiên bản mới của dịch vụ thanh toán. Thay đổi gồm image mới, cập nhật cấu hình endpoint và một migration bổ sung trường trạng thái giao dịch.

Trước khi chốt cửa sổ, nhóm cần:

- Kiểm tra lịch giao dịch cao điểm và kỳ đối soát.
- Xác nhận nhà cung cấp thanh toán không có lịch bảo trì trùng thời gian.
- Kiểm tra database và broker có đủ ổn định.
- Xác định thời gian migration, rollout, kiểm thử giao dịch và theo dõi.
- Dành thời gian dự phòng cho việc chuyển lưu lượng về phiên bản cũ.
- Xác nhận DBA, service owner, operations và security sẵn sàng.
- Chỉ định ai có quyền quyết định GO, mở rộng canary, dừng rollout và kích hoạt khôi phục.

Bản ghi cửa sổ minh họa:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Thay đổi | Payments API phiên bản mới và migration tương thích |
| Cửa sổ | 22:00–23:30, múi giờ Asia/Ho_Chi_Minh |
| Phạm vi | Một cụm production, canary trước khi mở rộng |
| Change owner | Người điều phối triển khai |
| Quyết định GO/NO-GO | Service owner hoặc change approver được chỉ định |
| Người trực | Operations/on-call |
| Tư vấn dữ liệu | DBA/data owner |
| Tư vấn bảo mật | Security nếu endpoint/credential thay đổi |
| Điều kiện dừng | Lỗi giao dịch, readiness, độ trễ hoặc sai lệch dữ liệu vượt ngưỡng |
| Phương án khôi phục | Dừng rollout, chuyển lưu lượng về bản ổn định; xử lý migration theo kế hoạch dữ liệu |

Trước thời điểm bắt đầu, người có quyền quyết định xác nhận GO sau khi kiểm tra artifact digest, migration, trạng thái phụ thuộc, backup, dashboard và sự sẵn sàng của nhân sự. Sau khi canary chạy, service owner xem xét các chỉ số để quyết định mở rộng. Nếu tỷ lệ giao dịch thất bại vượt ngưỡng, người trực có quyền dừng rollout theo quy định và liên hệ người quyết định khôi phục.

~~~mermaid
flowchart TD
    A["Đề xuất lịch triển khai"] --> B["Đối chiếu lưu lượng, lịch nghiệp vụ và freeze"]
    B --> C["Xác nhận phụ thuộc và nhân sự trực"]
    C --> D["Chỉ định người có quyền quyết định"]
    D --> E["Kiểm tra điều kiện go/no-go"]
    E --> F{"GO?"}
    F -->|Không| G["Dời lịch hoặc bổ sung điều kiện"]
    G --> A
    F -->|Có| H["Bắt đầu rollout trong cửa sổ"]
    H --> I["Theo dõi canary và chỉ số"]
    I --> J{"Đạt ngưỡng tiếp tục?"}
    J -->|Có| K["Mở rộng và xác minh"]
    J -->|Không| L["Dừng hoặc khôi phục theo quyền đã giao"]
    K --> M["Đóng thay đổi và ghi nhận"]
    L --> M
~~~

Ví dụ cho thấy lịch triển khai và quyền quyết định cần được thiết kế cùng nhau. Có cửa sổ nhưng không có người đủ quyền sẽ làm nhóm chậm phản ứng; có người quyết định nhưng không có thời gian dự phòng hoặc nhân sự hỗ trợ cũng không tạo ra điều kiện vận hành tốt.

## 14. Ghi nhận quyết định và lưu vết

Mọi quyết định quan trọng nên được ghi lại ở hệ thống quản lý thay đổi hoặc nơi lưu hồ sơ triển khai. Bản ghi tối thiểu nên có:

- Mã thay đổi hoặc liên kết tới yêu cầu triển khai.
- Phạm vi và môi trường bị tác động.
- Thời gian bắt đầu, kết thúc, múi giờ và phiên bản lịch.
- Người đề xuất, người thực hiện và người có quyền quyết định.
- Người thay thế hoặc người được ủy quyền.
- Kết quả GO/NO-GO và lý do.
- Quyết định tiếp tục, tạm dừng, gia hạn hoặc khôi phục.
- Thời điểm và người đưa ra từng quyết định.
- Artifact digest, cấu hình revision và migration liên quan.
- Kết quả xác minh và thời điểm đóng thay đổi.

Bản ghi cần cho phép người khác hiểu điều gì đã được cho phép và ai chịu trách nhiệm cho quyết định đó. Nếu lịch thay đổi, cần giữ lịch sử thay đổi thay vì chỉ ghi đè thời gian cũ.

Không ghi secret, token hoặc giá trị credential vào hồ sơ thay đổi. Có thể tham chiếu tới tên secret và phiên bản secret để truy vết mà không làm lộ nội dung.

## 15. Những nhầm lẫn thường gặp

**“Đã có lịch trong calendar là được phép triển khai.”** Calendar chỉ thể hiện thời gian đã đặt. Nhóm vẫn cần kiểm tra phê duyệt, điều kiện go/no-go và sự sẵn sàng thực tế.

**“Người tạo change request mặc nhiên có quyền GO.”** Người đề xuất có thể không có thẩm quyền chấp nhận rủi ro của dịch vụ. Quyền quyết định phải được giao rõ.

**“Có thể triển khai bất cứ lúc nào trong maintenance window.”** Maintenance window là khoảng thời gian dành cho bảo trì. Thay đổi cụ thể vẫn cần được xác định phạm vi và cho phép theo quy trình.

**“Đã GO thì phải tiếp tục đến hết.”** GO chỉ cho phép bắt đầu. Nhóm vẫn phải dừng khi điều kiện an toàn không còn đạt.

**“Người trực chỉ theo dõi, không được dừng.”** Nếu chính sách giao quyền dừng để bảo vệ dịch vụ, người trực cần hành động ngay khi ngưỡng bị vượt và ghi nhận quyết định.

**“Hết giờ nhưng gần xong thì cứ làm tiếp.”** Gia hạn phải được người có quyền chấp thuận và cần xác nhận nhân sự, phụ thuộc, lịch tiếp theo cùng khả năng khôi phục vẫn phù hợp.

**“Rollback là quyết định của riêng người triển khai.”** Quyền khôi phục cần được xác định trước. Người trực có thể được trao quyền dừng khẩn cấp; quyền quyết định cuối cùng phải theo chính sách và phạm vi đã giao.

## 16. Checklist xác nhận cửa sổ và quyền quyết định

Trước khi triển khai, nhóm nên xác nhận:

- Cửa sổ có thời gian bắt đầu, kết thúc và múi giờ rõ ràng không?
- Cửa sổ có đủ thời gian cho rollout, kiểm thử, quan sát và khôi phục không?
- Lịch nghiệp vụ, lưu lượng cao điểm, backup, batch và bảo trì phụ thuộc đã được đối chiếu chưa?
- Có freeze period hoặc thay đổi khác xung đột không?
- Người thực hiện, người trực và các chuyên gia cần thiết đã xác nhận sẵn sàng chưa?
- Người có quyền GO/NO-GO đã được chỉ định và có mặt hoặc có người thay thế chưa?
- Ai có quyền dừng rollout, mở rộng canary, kích hoạt rollback và gia hạn cửa sổ?
- Ngưỡng dừng và điều kiện tiếp tục đã được thống nhất chưa?
- Kênh liên lạc và đường dẫn dashboard/runbook đã sẵn sàng chưa?
- Bản ghi phê duyệt gắn với đúng artifact, cấu hình và phạm vi thay đổi chưa?

Ngay trước khi bắt đầu, cần xác nhận lại các điều kiện có thể thay đổi theo thời gian. Sau khi kết thúc, ghi nhận thời điểm thực tế, người quyết định, kết quả và mọi sai lệch so với kế hoạch.

## 17. Kết nối cửa sổ thay đổi với kiểm tra trước triển khai

Cửa sổ thay đổi xác định thời gian và điều kiện vận hành; quyền quyết định xác định ai có thể cho phép hoặc dừng hoạt động. Hai yếu tố này bổ sung cho các kiểm tra kỹ thuật như artifact, cấu hình, backup, phụ thuộc, readiness và phương án rollback.

Khi lập kế hoạch, nhóm cần xác định trước cả thời gian lẫn quyền hạn. Trước khi bắt đầu, nhóm kiểm tra lại tình trạng thực tế và ghi nhận GO/NO-GO. Trong rollout, người được giao quyền theo dõi các ngưỡng và đưa ra quyết định tiếp tục hoặc dừng. Nếu cửa sổ không còn phù hợp, nhóm xin gia hạn hoặc chuyển sang trạng thái an toàn theo kế hoạch.

Cách tổ chức này giúp mỗi lần triển khai có người chịu trách nhiệm rõ ràng, có thời gian đủ để kiểm chứng và khôi phục, đồng thời giảm nguy cơ phải ra quyết định vội vàng khi dịch vụ đang chịu ảnh hưởng.

