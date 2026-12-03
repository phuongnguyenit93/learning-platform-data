# Rollback và recovery

Một thay đổi hệ thống có thể được phê duyệt, kiểm thử và triển khai đúng quy trình nhưng vẫn gây lỗi khi hoạt động trong môi trường thực tế. Ứng dụng có thể phát sinh lỗi nghiêm trọng, hiệu năng suy giảm, dữ liệu bị ghi sai hoặc một thành phần tích hợp ngừng hoạt động. Khi đó, tổ chức cần khôi phục dịch vụ về trạng thái ổn định và bảo vệ dữ liệu, đồng thời giữ được khả năng điều tra nguyên nhân. Hai năng lực thường được sử dụng là **rollback** và **recovery**.

**Rollback (quay lui)** là đưa một thay đổi hoặc thành phần đã triển khai trở về phiên bản hoặc cấu hình trước đó, khi trạng thái trước vẫn an toàn và phù hợp. **Recovery (khôi phục)** là quá trình phục hồi hệ thống, dữ liệu hoặc dịch vụ về trạng thái hoạt động có thể chấp nhận sau sự cố hoặc gián đoạn. Recovery có thể bao gồm rollback, khôi phục từ bản sao lưu, chuyển sang môi trường dự phòng, tái tạo thành phần hoặc sửa lỗi theo hướng tiến lên (roll forward).

Trong quản trị thay đổi, rollback và recovery cần được chuẩn bị trước khi triển khai. Kế hoạch phải xác định điều kiện kích hoạt, người có thẩm quyền, trình tự thao tác, dữ liệu có thể bị ảnh hưởng, phương án dự phòng và cách xác minh dịch vụ đã ổn định. Một thao tác quay lui không được chuẩn bị có thể làm mất dữ liệu mới, tái đưa lỗ hổng đã vá trở lại hoặc khiến các hệ thống phụ thuộc không còn tương thích.

Bài học tập trung vào cách thiết kế, phê duyệt, thực hiện và kiểm tra kế hoạch rollback và recovery trong quản trị rủi ro an toàn thông tin. Nội dung áp dụng cho ứng dụng, hạ tầng, cấu hình, dữ liệu, dịch vụ đám mây và các thay đổi có ảnh hưởng đến hoạt động.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt rollback, recovery, restore và roll forward.
- Xác định khi nào nên quay lui, khôi phục hoặc sửa lỗi theo hướng tiến lên.
- Thiết kế kế hoạch rollback và recovery gắn với phạm vi thay đổi và rủi ro.
- Đánh giá ảnh hưởng đến dữ liệu, giao dịch, tích hợp và tính nhất quán.
- Sử dụng RTO, RPO và các mục tiêu phục hồi phù hợp.
- Xác định điều kiện kích hoạt, vai trò, thẩm quyền và kênh liên lạc.
- Thực hiện quy trình quyết định, thao tác, xác minh và đóng sự kiện.
- Kiểm thử phương án phục hồi, lưu bằng chứng và cải tiến sau diễn tập hoặc sự cố.

## 1. Khái niệm rollback và recovery

### 1.1. Rollback

Rollback đưa một thành phần đã thay đổi về phiên bản hoặc cấu hình trước đó. Ví dụ:

- Triển khai lại phiên bản ứng dụng trước khi bản mới gây lỗi.
- Khôi phục cấu hình mạng trước khi một thay đổi làm mất kết nối.
- Tắt một tính năng mới bằng feature flag.
- Chuyển lưu lượng trở lại cụm máy chủ cũ trong mô hình blue-green.
- Hủy một thay đổi chính sách truy cập đã cấp quyền vượt phạm vi.

Rollback thường hiệu quả khi thay đổi có thể đảo ngược, trạng thái cũ còn tồn tại và các thành phần liên quan vẫn tương thích. Tuy nhiên, rollback không phải lúc nào cũng an toàn. Nếu phiên bản mới đã thay đổi cấu trúc dữ liệu, tạo giao dịch hoặc thay đổi giao thức, phiên bản cũ có thể không đọc hoặc xử lý đúng trạng thái mới.

### 1.2. Recovery

Recovery hướng đến khôi phục dịch vụ hoặc dữ liệu sau khi trạng thái hoạt động bị suy giảm hoặc mất. Phạm vi có thể rộng hơn một thay đổi đơn lẻ:

- Khôi phục dữ liệu từ bản sao lưu hoặc bản sao nhất quán.
- Chuyển dịch vụ sang vùng hoặc cụm dự phòng.
- Tái tạo máy chủ hoặc môi trường từ cấu hình chuẩn.
- Khôi phục khóa, chứng thư và cấu hình cần thiết.
- Khôi phục kết nối với nhà cung cấp hoặc hệ thống phụ thuộc.
- Khôi phục hoạt động nghiệp vụ sau khi xử lý sự cố an toàn thông tin.

Recovery không nhất thiết đưa mọi thành phần về đúng trạng thái cũ. Mục tiêu là đạt trạng thái an toàn, toàn vẹn và đáp ứng nhu cầu hoạt động trong giới hạn đã xác định. Sau khi khôi phục, tổ chức có thể triển khai một bản sửa lỗi mới thay vì quay lại phiên bản trước.

### 1.3. Restore và roll forward

**Restore (phục hồi từ bản sao)** là đưa dữ liệu hoặc hệ thống về một điểm phục hồi đã lưu, chẳng hạn bản sao lưu hoặc snapshot. Restore thường là một kỹ thuật trong kế hoạch recovery.

**Roll forward (sửa theo hướng tiến lên)** là triển khai một bản sửa hoặc thay đổi mới để đưa hệ thống về trạng thái hoạt động đúng, giữ lại dữ liệu hợp lệ đã phát sinh nếu có thể. Cách này phù hợp khi quay lui có thể gây mất dữ liệu, không tương thích hoặc tái tạo vấn đề cũ.

| Khái niệm | Mục tiêu | Ví dụ |
|---|---|---|
| Rollback | Đảo ngược thay đổi cụ thể | Quay ứng dụng về phiên bản trước |
| Recovery | Khôi phục dịch vụ hoặc dữ liệu về trạng thái chấp nhận được | Chuyển sang vùng dự phòng và khôi phục hoạt động |
| Restore | Khôi phục từ điểm lưu đã chọn | Phục hồi cơ sở dữ liệu từ bản sao lưu |
| Roll forward | Sửa trạng thái hiện tại bằng thay đổi mới | Triển khai bản vá tương thích để sửa lỗi mà không bỏ giao dịch hợp lệ |

Các khái niệm có thể được kết hợp. Ví dụ, recovery của một dịch vụ có thể gồm chuyển sang môi trường dự phòng, restore dữ liệu và roll forward ứng dụng lên bản sửa đã được xác minh.

### 1.4. Rollback không đồng nghĩa khôi phục hoàn toàn

Quay lại phiên bản ứng dụng trước không nhất thiết đưa dữ liệu, hàng đợi, cấu hình, quyền truy cập hoặc trạng thái của hệ thống tích hợp về trạng thái trước. Một giao dịch đã gửi đến hệ thống thanh toán hoặc một email đã gửi ra ngoài không thể được thu hồi bằng cách triển khai lại phiên bản cũ.

Vì vậy, kế hoạch cần xác định chính xác đối tượng nào được quay lui, đối tượng nào cần khôi phục riêng và trạng thái nào không thể đảo ngược. Không nên mô tả một thao tác triển khai lại phiên bản cũ như thể toàn bộ hệ thống đã trở về trạng thái ban đầu.

## 2. Khi nào cần rollback hoặc recovery?

Quyết định phụ thuộc vào mức độ ảnh hưởng, tính chất thay đổi, khả năng đảo ngược và mục tiêu hoạt động. Một lỗi nhỏ có thể được xử lý bằng cách tắt tính năng; một lỗi làm mất khả năng truy cập dịch vụ có thể cần rollback hoặc chuyển vùng dự phòng; một sự cố làm sai lệch dữ liệu có thể cần quy trình phục hồi riêng.

### 2.1. Tín hiệu cần xem xét quay lui

- Tỷ lệ lỗi tăng vượt ngưỡng đã xác định sau triển khai.
- Dịch vụ không đáp ứng mục tiêu hiệu năng hoặc tính sẵn sàng.
- Người dùng không thể hoàn thành giao dịch quan trọng.
- Phát hiện lỗ hổng hoặc cấu hình làm tăng đáng kể mức phơi nhiễm.
- Tích hợp với hệ thống phụ thuộc không tương thích.
- Dữ liệu bị ghi sai hoặc xử lý sai theo logic mới.
- Cảnh báo an toàn thông tin cho thấy thay đổi tạo ra hành vi bất thường.
- Kiểm soát bắt buộc bị vô hiệu hóa hoặc không thể vận hành.

### 2.2. Tín hiệu cần kích hoạt recovery

- Dịch vụ hoặc dữ liệu không thể tiếp tục hoạt động.
- Môi trường chính bị mất khả năng sử dụng.
- Dữ liệu bị hỏng, bị xóa hoặc không còn nhất quán.
- Sự cố bảo mật yêu cầu cô lập hoặc tái tạo môi trường.
- Nhà cung cấp hoặc vùng hạ tầng không thể cung cấp dịch vụ.
- Bản sao lưu hoặc cấu hình cần thiết bị ảnh hưởng.
- Quá trình rollback thất bại hoặc không đưa dịch vụ về trạng thái ổn định.
- Sự cố kéo dài vượt ngưỡng thời gian tổ chức có thể chịu.

### 2.3. Không phải mọi lỗi đều cần rollback

Trước khi quyết định, cần phân loại vấn đề:

- Nếu lỗi chỉ ảnh hưởng một tính năng và có thể tắt an toàn, feature flag có thể là biện pháp giảm thiểu nhanh.
- Nếu bản mới có lỗi nhưng dữ liệu vẫn tương thích với bản cũ, rollback ứng dụng có thể phù hợp.
- Nếu dữ liệu đã thay đổi theo cấu trúc không tương thích, cần đánh giá roll forward hoặc chuyển đổi dữ liệu trước.
- Nếu có dấu hiệu xâm phạm, cần cô lập và bảo toàn bằng chứng trước khi phục hồi.
- Nếu lỗi xuất phát từ nhà cung cấp hoặc hạ tầng bên ngoài, quay lui ứng dụng nội bộ có thể không giải quyết được nguyên nhân.

Quyết định cần dựa trên thông tin thực tế và mục tiêu an toàn. Không nên tự động rollback chỉ vì có cảnh báo nếu thao tác đó có thể làm hỏng dữ liệu hoặc mở lại lỗ hổng đã được khắc phục.

## 3. Mục tiêu phục hồi: RTO, RPO và mức dịch vụ

Kế hoạch recovery cần gắn với nhu cầu nghiệp vụ. Các mục tiêu phục hồi giúp xác định tổ chức cần khôi phục nhanh đến mức nào và có thể chấp nhận mất bao nhiêu dữ liệu.

### 3.1. RTO

**Recovery Time Objective (RTO)** là khoảng thời gian mục tiêu để khôi phục một dịch vụ hoặc hoạt động sau gián đoạn. RTO cần được xác định theo tác động nghiệp vụ và khả năng kỹ thuật.

Ví dụ, một dịch vụ tra cứu nội bộ có thể có RTO dài hơn một hệ thống xử lý giao dịch quan trọng. RTO không chỉ là thời gian máy chủ khởi động; cần tính cả phát hiện sự cố, quyết định, chuyển đổi, xác minh, mở lại cho người dùng và xử lý tồn đọng.

### 3.2. RPO

**Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa có thể chấp nhận, thể hiện qua khoảng thời gian dữ liệu cần khôi phục so với thời điểm gián đoạn.

Ví dụ, nếu RPO là 15 phút, phương án sao lưu hoặc sao chép cần hỗ trợ khôi phục dữ liệu với khoảng mất mát không vượt quá mục tiêu này trong điều kiện được xác định. RPO không có nghĩa mọi bản sao lưu đều tự động đáp ứng; cần kiểm tra tần suất, độ trễ sao chép, tính nhất quán và khả năng khôi phục.

### 3.3. Các mục tiêu liên quan

- **MTPD/MAO:** thời gian gián đoạn tối đa mà hoạt động có thể chịu trước khi tác động trở nên không thể chấp nhận, tùy cách tổ chức định nghĩa.
- **WRT (Work Recovery Time):** thời gian cần để xử lý công việc tồn đọng sau khi hệ thống đã hoạt động trở lại.
- **Service level objective:** mục tiêu dịch vụ trong điều kiện hoạt động bình thường hoặc sau phục hồi.
- **Recovery capacity:** năng lực xử lý mà môi trường phục hồi có thể cung cấp.

RTO cần nằm trong giới hạn gián đoạn có thể chịu, đồng thời tính đến thời gian khôi phục công việc. Dịch vụ có thể được mở lại trước khi toàn bộ công việc tồn đọng được xử lý, nhưng tổ chức phải xác định cách kiểm soát hàng đợi và dữ liệu chưa đồng bộ.

### 3.4. Ví dụ xác định mục tiêu

| Dịch vụ | Tác động khi gián đoạn | RTO minh họa | RPO minh họa |
|---|---|---:|---:|
| Cổng thông tin nội bộ | Nhân viên tạm thời không truy cập tài liệu | 8 giờ | 4 giờ |
| Hệ thống quản lý khách hàng | Gián đoạn hoạt động hỗ trợ và bán hàng | 2 giờ | 30 phút |
| Xử lý giao dịch trọng yếu | Ảnh hưởng trực tiếp đến giao dịch và nghĩa vụ khách hàng | 30 phút | 5 phút |

Các con số chỉ minh họa cách diễn đạt mục tiêu. Mỗi tổ chức phải xác định RTO và RPO dựa trên phân tích tác động kinh doanh, yêu cầu pháp lý, hợp đồng, kiến trúc và chi phí.

## 4. Thiết kế kế hoạch rollback

Kế hoạch rollback phải đủ cụ thể để người có trách nhiệm biết thay đổi nào sẽ được đảo ngược, cách thực hiện, điều kiện dừng và cách xác minh. Một câu như “nếu có lỗi thì quay lại bản cũ” không phải kế hoạch có thể thực thi.

### 4.1. Nội dung cần xác định

| Thành phần | Nội dung |
|---|---|
| Phạm vi thay đổi | Ứng dụng, dịch vụ, cấu hình, hạ tầng, dữ liệu hoặc tích hợp |
| Trạng thái trước thay đổi | Phiên bản, cấu hình, artifact, schema và phụ thuộc đã biết |
| Điều kiện kích hoạt | Chỉ số, lỗi, sự kiện hoặc quyết định làm bắt đầu rollback |
| Người quyết định | Vai trò có thẩm quyền kích hoạt |
| Người thực hiện | Nhóm triển khai, vận hành hoặc nhà cung cấp |
| Trình tự thao tác | Các bước và thứ tự phụ thuộc |
| Bảo vệ dữ liệu | Cách giữ dữ liệu hợp lệ phát sinh sau thay đổi |
| Kiểm soát truy cập | Quyền cần dùng, người phê duyệt và cách ghi nhận |
| Kế hoạch dự phòng | Phương án nếu rollback thất bại |
| Xác minh | Kiểm tra dịch vụ, dữ liệu, bảo mật và tích hợp |
| Truyền thông | Đầu mối, kênh, thông tin cần thông báo |
| Bằng chứng | Nhật ký thao tác, phiên bản, thời điểm và kết quả |

### 4.2. Lưu trạng thái trước thay đổi

Trước khi triển khai, cần lưu các thông tin đủ để tái tạo hoặc quay về trạng thái trước:

- Phiên bản ứng dụng và mã build.
- Artifact đã được kiểm tra và phê duyệt.
- Cấu hình, tham số, biến môi trường và feature flag.
- Phiên bản schema và trạng thái migration cơ sở dữ liệu.
- Phiên bản hạ tầng dưới dạng mã và cấu hình liên quan.
- Danh sách tích hợp, endpoint và phụ thuộc.
- Trạng thái quyền, tài khoản dịch vụ và chứng thư cần thiết.
- Snapshot hoặc bản sao lưu phù hợp nếu có thay đổi dữ liệu.

Các thông tin này cần được lưu ở nơi kiểm soát phiên bản và quyền truy cập. Không nên dựa vào trí nhớ của người triển khai hoặc bản artifact không rõ nguồn gốc.

### 4.3. Điều kiện kích hoạt

Điều kiện cần đo được hoặc xác định rõ, ví dụ:

- Tỷ lệ lỗi giao dịch vượt ngưỡng trong một khoảng thời gian.
- Dịch vụ không đáp ứng kiểm tra sức khỏe hoặc kiểm tra chức năng trọng yếu.
- Xuất hiện truy cập trái phép có liên quan đến thay đổi.
- Dữ liệu sai lệch vượt mức có thể xử lý tự động.
- Tích hợp trọng yếu không thể phục hồi trong thời gian quy định.
- Chủ sở hữu dịch vụ hoặc người chỉ huy sự cố quyết định kích hoạt.

Ngưỡng cần được xác định trước khi triển khai và phù hợp với dịch vụ. Nếu ngưỡng quá nhạy, nhóm có thể rollback không cần thiết; nếu quá rộng, tổ chức có thể tiếp tục phục vụ trong khi thiệt hại tăng.

### 4.4. Trình tự rollback

Một trình tự tổng quát có thể gồm:

1. Xác nhận sự kiện và phạm vi bị ảnh hưởng.
2. Thông báo người chỉ huy thay đổi hoặc sự cố.
3. Dừng hoặc hạn chế lưu lượng vào thành phần lỗi nếu cần.
4. Bảo toàn log, dữ liệu và bằng chứng cần cho điều tra.
5. Xác nhận trạng thái dữ liệu và khả năng tương thích với phiên bản cũ.
6. Thực hiện rollback theo đúng thứ tự phụ thuộc.
7. Kiểm tra sức khỏe, chức năng, quyền truy cập và tích hợp.
8. Mở lại lưu lượng theo từng bước nếu có thể.
9. Theo dõi chỉ số sau rollback.
10. Ghi nhận kết quả, dữ liệu bị ảnh hưởng và hành động tiếp theo.

Thứ tự cụ thể phụ thuộc kiến trúc. Ví dụ, có thể cần dừng worker trước khi rollback ứng dụng để tránh hàng đợi tiếp tục xử lý dữ liệu theo logic mới.

## 5. Thiết kế kế hoạch recovery

Kế hoạch recovery cần xác định cách khôi phục dịch vụ và dữ liệu khi trạng thái hiện tại không còn sử dụng được hoặc rollback không đủ. Kế hoạch phải tính đến các thành phần cần thiết để dịch vụ hoạt động thực tế, không chỉ máy chủ hoặc ứng dụng.

### 5.1. Phạm vi phục hồi

Hãy xác định các thành phần:

- Ứng dụng, API và dịch vụ nền.
- Cơ sở dữ liệu, tệp, hàng đợi và bộ nhớ đệm.
- Cấu hình hạ tầng, mạng và DNS.
- Danh tính, quyền truy cập, khóa và chứng thư.
- Hệ thống giám sát, log và cảnh báo.
- Tích hợp nội bộ và nhà cung cấp.
- Quy trình nghiệp vụ, người vận hành và đầu mối hỗ trợ.
- Tài liệu vận hành và quy trình ứng phó.

Một dịch vụ có thể khởi động nhưng vẫn chưa phục hồi nếu thiếu khóa mã hóa, tài khoản dịch vụ, cấu hình mạng hoặc kết nối với nhà cung cấp.

### 5.2. Chọn chiến lược phục hồi

| Chiến lược | Mô tả | Đặc điểm |
|---|---|---|
| Backup và restore | Khôi phục từ bản sao lưu | Chi phí có thể thấp hơn, thời gian phục hồi phụ thuộc dung lượng và quy trình |
| Snapshot/point-in-time recovery | Khôi phục về một thời điểm cụ thể | Hữu ích với dữ liệu, cần kiểm tra tính nhất quán và điểm phục hồi |
| Replication/failover | Chuyển sang bản sao hoặc môi trường dự phòng | Có thể nhanh hơn, nhưng cần kiểm soát lỗi được sao chép sang bản dự phòng |
| Rebuild from code | Tái tạo hạ tầng và ứng dụng từ cấu hình chuẩn | Hỗ trợ tính nhất quán, cần artifact và bí mật có thể truy xuất an toàn |
| Alternate site/region | Chuyển dịch vụ sang địa điểm hoặc vùng khác | Phù hợp dịch vụ quan trọng, phụ thuộc khả năng dữ liệu và mạng |
| Manual workaround | Dùng quy trình thủ công tạm thời | Có thể duy trì nghiệp vụ giới hạn, cần kiểm soát sai sót và đối soát |

Có thể kết hợp nhiều chiến lược. Ví dụ, tái tạo hạ tầng từ mã, restore cơ sở dữ liệu đến điểm phục hồi và chuyển DNS sang môi trường dự phòng.

### 5.3. Chọn điểm phục hồi đáng tin cậy

Điểm phục hồi phải được đánh giá về:

- Thời điểm tạo và phạm vi dữ liệu.
- Tính toàn vẹn và khả năng đọc.
- Tính nhất quán giữa cơ sở dữ liệu, tệp và hàng đợi.
- Tình trạng nhiễm mã độc hoặc bị sửa đổi.
- Khả năng truy xuất khóa và cấu hình cần thiết.
- Thời gian lưu giữ và quyền truy cập.
- Khả năng đáp ứng RPO.

Nếu sự cố có dấu hiệu xâm phạm, không nên tự động khôi phục từ bản sao gần nhất mà chưa đánh giá khả năng bản sao đã bị ảnh hưởng. Cần phối hợp với nhóm ứng phó để chọn điểm phục hồi sạch, bảo toàn bằng chứng và ngăn tái nhiễm.

### 5.4. Trình tự recovery

Một trình tự tổng quát:

1. Kích hoạt kế hoạch và chỉ định người chỉ huy.
2. Xác định dịch vụ, dữ liệu và phạm vi ảnh hưởng.
3. Cô lập thành phần có thể tiếp tục gây hại.
4. Bảo toàn bằng chứng và xác định trạng thái an toàn để phục hồi.
5. Chọn điểm phục hồi và chiến lược phù hợp.
6. Khôi phục hạ tầng, danh tính, cấu hình và khóa cần thiết.
7. Khôi phục dữ liệu theo thứ tự phụ thuộc.
8. Kiểm tra tính toàn vẹn, tính nhất quán và quyền truy cập.
9. Kiểm thử chức năng và tích hợp.
10. Mở dịch vụ theo từng bước và theo dõi.
11. Đối soát giao dịch, hàng đợi và công việc tồn đọng.
12. Ghi nhận kết quả, thông báo và chuyển sang hoạt động bình thường.

Không phải mọi sự cố đều cần chạy đúng cùng một trình tự. Người chỉ huy cần điều chỉnh theo nguyên nhân, kiến trúc và mức độ ảnh hưởng, nhưng mọi thay đổi đáng kể phải được ghi nhận.

## 6. Rủi ro dữ liệu khi rollback và recovery

Dữ liệu thường là phần khó đảo ngược nhất. Ứng dụng có thể được triển khai lại trong vài phút, nhưng giao dịch đã ghi, dữ liệu đã đồng bộ hoặc thông điệp đã gửi sang hệ thống khác có thể không thể quay về bằng cùng thao tác.

### 6.1. Migration cơ sở dữ liệu

Thay đổi schema có thể làm phiên bản ứng dụng cũ không tương thích. Ví dụ, phiên bản mới đổi tên cột, xóa trường hoặc thay đổi cách mã hóa dữ liệu. Nếu rollback ứng dụng mà không xử lý schema, bản cũ có thể lỗi hoặc diễn giải sai dữ liệu.

Một chiến lược giảm rủi ro là thay đổi theo hướng tương thích ngược:

1. Thêm trường hoặc cấu trúc mới mà phiên bản cũ vẫn có thể bỏ qua.
2. Triển khai ứng dụng có khả năng đọc cả cấu trúc cũ và mới.
3. Chuyển dữ liệu theo từng bước và xác minh.
4. Chuyển luồng ghi sang cấu trúc mới khi đã sẵn sàng.
5. Chỉ xóa cấu trúc cũ sau khi không còn phiên bản hoặc thành phần nào phụ thuộc.

Cách tiếp cận này thường được gọi là expand-and-contract. Nó không loại bỏ mọi rủi ro nhưng giúp giảm phụ thuộc vào việc hoàn tác schema ngay lập tức.

### 6.2. Giao dịch và dữ liệu phát sinh sau triển khai

Trước rollback, cần xác định dữ liệu nào đã được tạo hoặc thay đổi kể từ thời điểm triển khai:

- Giao dịch mới trong cơ sở dữ liệu.
- Thông điệp đã đưa vào hàng đợi.
- Sự kiện đã gửi đến hệ thống bên ngoài.
- Tệp hoặc báo cáo đã xuất.
- Thay đổi trạng thái ở hệ thống tích hợp.
- Dữ liệu người dùng đã cập nhật.

Có thể cần đối soát, phát lại sự kiện, bù trừ giao dịch hoặc xử lý thủ công. Không nên xóa toàn bộ dữ liệu mới chỉ để đưa hệ thống về snapshot cũ nếu các giao dịch đó hợp lệ và đã tạo tác động bên ngoài.

### 6.3. Khôi phục nhất quán

Với hệ thống phân tán, các thành phần có thể được khôi phục ở các thời điểm khác nhau. Cần xác định:

- Thứ tự phục hồi giữa cơ sở dữ liệu, hàng đợi và dịch vụ.
- Cách phát hiện sự kiện bị mất hoặc xử lý trùng.
- Cơ chế idempotency hoặc chống xử lý lặp.
- Cách đối soát trạng thái giữa hệ thống nội bộ và bên ngoài.
- Cách xử lý giao dịch đang dở hoặc không rõ kết quả.

Một dịch vụ hoạt động trở lại nhưng trạng thái giao dịch không nhất quán vẫn có thể gây thiệt hại nghiệp vụ. Vì vậy, xác minh recovery phải bao gồm kiểm tra dữ liệu và đối soát, không chỉ kiểm tra trang chủ hoặc health check.

### 6.4. Bảo vệ dữ liệu và bản sao lưu

Bản sao lưu cần được bảo vệ khỏi truy cập trái phép, sửa đổi và xóa cùng lúc với hệ thống chính. Tùy rủi ro, tổ chức có thể dùng bản sao tách biệt, lưu trữ bất biến, quyền truy cập riêng, mã hóa và kiểm tra tính toàn vẹn. Khóa cần thiết để khôi phục cũng phải được quản lý an toàn và có quy trình truy xuất trong tình huống khẩn cấp.

Việc sao lưu thành công không chứng minh có thể khôi phục thành công. Cần thử phục hồi định kỳ, kiểm tra dữ liệu và đo thời gian thực tế.

## 7. Quyết định rollback hay roll forward

Chọn sai phương án có thể làm tăng thiệt hại. Quyết định cần cân nhắc khả năng đảo ngược, tính tương thích, dữ liệu đã phát sinh, nguyên nhân lỗi và mức độ an toàn của trạng thái trước.

### 7.1. Ma trận quyết định

| Điều kiện | Phương án thường cần xem xét |
|---|---|
| Phiên bản cũ còn an toàn, tương thích và dữ liệu không bị thay đổi không tương thích | Rollback |
| Chỉ một tính năng gây lỗi và có thể tắt riêng | Tắt feature flag hoặc giảm phạm vi |
| Phiên bản cũ không đọc được schema mới | Roll forward hoặc chuyển đổi dữ liệu có kiểm soát |
| Dữ liệu đã ghi sai nhưng có thể xác định và sửa chính xác | Khắc phục dữ liệu/roll forward kèm đối soát |
| Hệ thống chính không thể sử dụng | Recovery qua môi trường dự phòng hoặc restore |
| Có dấu hiệu xâm phạm hoặc phá hoại | Cô lập, bảo toàn bằng chứng, xác định điểm sạch rồi recovery |
| Nguyên nhân nằm ở nhà cung cấp bên ngoài | Kích hoạt phương án dự phòng, phối hợp nhà cung cấp và đánh giá tích hợp |

### 7.2. Các câu hỏi trước quyết định

- Lỗi có liên quan trực tiếp đến thay đổi vừa triển khai không?
- Có thể cô lập thành phần lỗi mà không ảnh hưởng dịch vụ khác không?
- Phiên bản trước có còn an toàn và được hỗ trợ không?
- Dữ liệu hiện tại có tương thích với phiên bản trước không?
- Có giao dịch hoặc sự kiện bên ngoài không thể đảo ngược không?
- Rollback có tái đưa lỗ hổng hoặc cấu hình không an toàn trở lại không?
- Recovery có điểm phục hồi đáng tin cậy và đáp ứng RPO không?
- Thời gian thao tác có đáp ứng RTO không?
- Có cần bảo toàn bằng chứng hoặc tham vấn pháp chế không?

### 7.3. Quyết định có thể thay đổi

Trong quá trình thực hiện, thông tin mới có thể cho thấy phương án ban đầu không còn phù hợp. Ví dụ, nhóm bắt đầu rollback nhưng phát hiện schema đã thay đổi không tương thích. Khi đó, cần dừng tại điểm an toàn, đánh giá lại và chuyển sang phương án roll forward hoặc recovery khác. Không tiếp tục thao tác chỉ vì kế hoạch ban đầu đã được phê duyệt.

## 8. Rollback trong các mô hình triển khai

Kiến trúc và phương pháp triển khai ảnh hưởng lớn đến khả năng quay lui.

### 8.1. Triển khai theo phiên bản

Với mô hình thay thế phiên bản, tổ chức cần lưu artifact cũ, cấu hình tương ứng và cách chuyển lại phiên bản. Cần xác định các dịch vụ nền hoặc thành phần dùng chung có thể gây tương thích khác biệt.

### 8.2. Blue-green deployment

Blue-green duy trì hai môi trường gần tương đương. Một môi trường đang phục vụ, môi trường còn lại nhận bản mới. Khi xác minh đạt, lưu lượng được chuyển sang môi trường mới. Nếu phát sinh lỗi, lưu lượng có thể chuyển về môi trường cũ.

Ưu điểm là giảm thời gian chuyển đổi ứng dụng. Tuy nhiên, dữ liệu có thể được dùng chung hoặc đồng bộ giữa hai môi trường. Nếu phiên bản mới đã ghi dữ liệu theo định dạng mới, chuyển lưu lượng về môi trường cũ vẫn có thể gây lỗi. Cần thiết kế tương thích dữ liệu và kiểm soát chuyển lưu lượng.

### 8.3. Canary deployment

Canary triển khai bản mới cho một tỷ lệ nhỏ người dùng hoặc lưu lượng trước khi mở rộng. Nếu chỉ số và phản hồi đạt tiêu chí, phạm vi được tăng dần. Nếu không đạt, có thể dừng mở rộng hoặc chuyển lưu lượng về bản ổn định.

Canary giúp phát hiện vấn đề sớm nhưng không thay thế kế hoạch recovery. Cần chọn nhóm thử nghiệm phù hợp, bảo vệ dữ liệu, xác định ngưỡng và tránh để người dùng thử nghiệm tạo ra dữ liệu không tương thích với phiên bản ổn định.

### 8.4. Feature flag

Feature flag cho phép bật hoặc tắt chức năng mà không nhất thiết triển khai lại toàn bộ ứng dụng. Đây có thể là cách giảm thiểu nhanh khi tính năng mới gây lỗi. Cần quản lý ai có quyền thay đổi cờ, ghi nhật ký, đặt giá trị mặc định an toàn và rà soát các cờ tạm thời để tránh tích lũy cấu hình khó kiểm soát.

### 8.5. Infrastructure as Code

Khi hạ tầng được quản lý bằng mã, có thể tái tạo hoặc quay lại cấu hình đã biết. Tuy nhiên, cần quản lý trạng thái thực tế, bí mật, tài nguyên dữ liệu và các thao tác không thể đảo ngược. Áp dụng lại mã cũ không tự động khôi phục dữ liệu hoặc loại bỏ tài nguyên bên ngoài đã phát sinh.

## 9. Vai trò, thẩm quyền và liên lạc

Rollback và recovery thường diễn ra trong tình huống áp lực thời gian. Vai trò và thẩm quyền cần được xác định trước để tránh tranh luận kéo dài hoặc thao tác không được kiểm soát.

### 9.1. Các vai trò chính

- **Change owner:** chịu trách nhiệm về thay đổi, phạm vi, kế hoạch và tiêu chí thành công.
- **Incident commander hoặc người chỉ huy phục hồi:** điều phối quyết định trong sự cố, xác định ưu tiên và duy trì bức tranh tình hình.
- **Service owner:** xác nhận tác động nghiệp vụ, mức dịch vụ và điều kiện mở lại.
- **Nhóm vận hành/kỹ thuật:** thực hiện rollback, restore, failover và xác minh kỹ thuật.
- **An toàn thông tin:** đánh giá ảnh hưởng bảo mật, cô lập, bảo toàn bằng chứng và xác minh kiểm soát.
- **Chủ sở hữu dữ liệu:** xác nhận tính toàn vẹn, đối soát và chấp nhận kết quả phục hồi dữ liệu.
- **Nhà cung cấp:** hỗ trợ khôi phục phần dịch vụ thuộc trách nhiệm của họ theo thỏa thuận.
- **Người phê duyệt:** quyết định kích hoạt hoặc chấp thuận ngoại lệ theo thẩm quyền.
- **Truyền thông/quan hệ khách hàng:** thông báo cho các bên liên quan theo quy trình.

### 9.2. Phân tách nhiệm vụ

Người thực hiện thao tác có thể không phải là người phê duyệt. Với hệ thống quan trọng, cần cơ chế xác nhận hai người hoặc phê duyệt khẩn cấp theo quy định. Quyền đặc quyền dùng trong recovery cần được cấp có kiểm soát, giới hạn thời gian và ghi nhật ký.

Nếu tình huống khẩn cấp không thể thực hiện đủ quy trình phê duyệt thông thường, tổ chức cần có cơ chế khẩn cấp đã được phê duyệt trước, xác định ai được kích hoạt, phạm vi quyền và cách rà soát sau thao tác.

### 9.3. Kênh liên lạc

Kế hoạch cần có danh sách liên hệ cập nhật, kênh dự phòng và quy tắc thông báo. Nếu hệ thống email hoặc danh bạ nội bộ bị gián đoạn, nhóm vẫn cần cách liên hệ người chỉ huy, nhà cung cấp và lãnh đạo. Thông tin nhạy cảm về sự cố chỉ nên chia sẻ qua kênh được tổ chức cho phép.

## 10. Quy trình quản trị rollback và recovery

Quy trình cần liên kết với quản lý thay đổi, quản lý sự cố, liên tục kinh doanh và quản lý cấu hình.

### 10.1. Trước triển khai

1. Đánh giá rủi ro và xác định mức quan trọng của dịch vụ.
2. Xác định điều kiện rollback và recovery.
3. Lưu phiên bản, cấu hình, artifact và trạng thái dữ liệu cần thiết.
4. Kiểm tra bản sao lưu và khả năng khôi phục.
5. Xác định phụ thuộc, thứ tự thao tác và giới hạn tương thích.
6. Phân công người quyết định, người thực hiện và người xác minh.
7. Chuẩn bị kênh liên lạc, quyền khẩn cấp và phương án dự phòng.
8. Phê duyệt kế hoạch cùng thay đổi.

### 10.2. Khi cần kích hoạt

1. Ghi nhận sự kiện và xác minh tín hiệu.
2. Đánh giá phạm vi, mức độ và tác động.
3. Bảo vệ người dùng, dữ liệu và dịch vụ; cô lập khi cần.
4. Tham vấn người chỉ huy và chủ sở hữu liên quan.
5. Chọn rollback, roll forward, restore hoặc failover.
6. Phê duyệt theo thẩm quyền hoặc cơ chế khẩn cấp.
7. Thực hiện theo trình tự và ghi lại từng bước.
8. Xác minh kỹ thuật, dữ liệu, bảo mật và nghiệp vụ.
9. Quyết định mở lại, tiếp tục giới hạn hoặc duy trì trạng thái cô lập.

### 10.3. Sau khi phục hồi

- Đối soát dữ liệu và giao dịch.
- Xác nhận RTO/RPO thực tế và mức dịch vụ.
- Theo dõi lỗi tái diễn hoặc dấu hiệu xâm phạm.
- Thông báo tình trạng cho các bên liên quan.
- Bảo toàn hồ sơ, log và bằng chứng.
- Xác định nguyên nhân và hành động phòng ngừa.
- Cập nhật cấu hình, tài liệu và kế hoạch phục hồi.
- Tổ chức đánh giá sau sự cố hoặc sau thay đổi.

<CodeBlock language="mermaid" editable>
flowchart TD
    A["Phát hiện lỗi hoặc gián đoạn"] --> B["Xác minh và đánh giá tác động"]
    B --> C["Bảo vệ dịch vụ, dữ liệu và bằng chứng"]
    C --> D{"Chọn phương án"}
    D -->|Thay đổi có thể đảo ngược| E["Rollback"]
    D -->|Cần sửa trạng thái hiện tại| F["Roll forward"]
    D -->|Mất dữ liệu hoặc dịch vụ| G["Recovery / Restore / Failover"]
    E --> H["Xác minh kỹ thuật và dữ liệu"]
    F --> H
    G --> H
    H --> I{"Đạt mục tiêu phục hồi?"}
    I -->|Có| J["Mở lại và giám sát"]
    I -->|Không| K["Đánh giá lại và chọn phương án khác"]
    K --> D
    J --> L["Đối soát, báo cáo và cải tiến"]
</CodeBlock>

## 11. Xác minh sau rollback hoặc recovery

Không nên kết luận thành công chỉ vì lệnh triển khai hoặc khôi phục kết thúc với mã thành công. Cần xác minh trạng thái hoạt động, dữ liệu và kiểm soát an toàn thông tin.

### 11.1. Xác minh kỹ thuật

- Thành phần đã chạy đúng phiên bản và cấu hình mong muốn.
- Health check và kiểm tra chức năng trọng yếu đạt.
- Tích hợp và phụ thuộc hoạt động.
- Hàng đợi và tác vụ nền được xử lý đúng.
- Hiệu năng và tỷ lệ lỗi trở về giới hạn chấp nhận.
- Giám sát, log và cảnh báo hoạt động.

### 11.2. Xác minh dữ liệu

- Dữ liệu có thể đọc và không có dấu hiệu hỏng.
- Giao dịch trong khoảng thời gian ảnh hưởng được đối soát.
- Không mất hoặc xử lý trùng sự kiện ngoài mức cho phép.
- Tính nhất quán giữa các hệ thống được xác nhận.
- Quyền truy cập và tính toàn vẹn của dữ liệu được kiểm tra.
- Các giao dịch cần xử lý lại có người chịu trách nhiệm.

### 11.3. Xác minh an toàn thông tin

- Bản phục hồi không tái đưa lỗ hổng đã được xử lý vào môi trường.
- Tài khoản, khóa và chứng thư không bị lộ hoặc sử dụng trái phép.
- Quyền khẩn cấp được thu hồi sau khi hoàn tất.
- Cấu hình bảo mật và kiểm soát giám sát được khôi phục.
- Nếu có sự cố xâm phạm, môi trường đã được kiểm tra theo yêu cầu của quy trình ứng phó.
- Bằng chứng điều tra được bảo toàn.

### 11.4. Xác minh nghiệp vụ

Chủ sở hữu nghiệp vụ cần xác nhận các giao dịch và quy trình quan trọng có thể tiếp tục. Ví dụ, với hệ thống thanh toán, cần đối soát trạng thái giao dịch với đối tác; với hệ thống nhân sự, cần xác minh các cập nhật hồ sơ trong thời gian gián đoạn không bị mất.

## 12. Kiểm thử và diễn tập phương án phục hồi

Kế hoạch chưa được kiểm thử có thể chứa giả định sai: bản sao lưu không khôi phục được, tài khoản khẩn cấp đã hết hiệu lực, người phụ trách không còn làm việc hoặc thời gian chuyển vùng dài hơn mục tiêu.

### 12.1. Các hình thức kiểm thử

- **Tabletop exercise:** các vai trò cùng diễn tập theo tình huống trên bàn, kiểm tra quyết định, liên lạc và trách nhiệm.
- **Walkthrough:** đi qua từng bước kế hoạch và xác minh người thực hiện hiểu trình tự.
- **Component test:** kiểm tra riêng bản sao lưu, khôi phục dữ liệu, chuyển vùng hoặc cấu hình.
- **Technical recovery test:** thực hiện khôi phục trong môi trường thử nghiệm hoặc môi trường cô lập.
- **Failover exercise:** kiểm tra chuyển dịch vụ sang môi trường dự phòng theo phạm vi đã phê duyệt.
- **End-to-end exercise:** mô phỏng hoặc thực hiện toàn bộ quy trình từ phát hiện đến khôi phục và xác minh nghiệp vụ.

### 12.2. Thiết kế bài kiểm thử

Một bài kiểm thử nên xác định:

- Mục tiêu và giả định.
- Dịch vụ, dữ liệu và môi trường thuộc phạm vi.
- Kịch bản và điều kiện bắt đầu.
- Người tham gia và vai trò.
- Rủi ro của chính hoạt động kiểm thử.
- Điều kiện dừng hoặc quay lại trạng thái an toàn.
- Kết quả cần đo, gồm thời gian và tính toàn vẹn.
- Cách lưu bằng chứng và xử lý phát hiện.

Không thực hiện failover hoặc restore trên môi trường sản xuất nếu chưa có phê duyệt, đánh giá tác động và biện pháp bảo vệ phù hợp.

### 12.3. Đánh giá kết quả

So sánh thời gian phục hồi thực tế với RTO, dữ liệu phục hồi với RPO, và kiểm tra xem các bước có thể thực hiện bởi người được phân công hay không. Ghi nhận:

- Bước không rõ hoặc phụ thuộc vào một cá nhân.
- Tài khoản, khóa hoặc quyền không truy xuất được.
- Bản sao lưu không đầy đủ hoặc không nhất quán.
- Phụ thuộc nhà cung cấp không đáp ứng.
- Thời gian phục hồi vượt mục tiêu.
- Kiểm soát bảo mật bị thiếu trong môi trường dự phòng.
- Công việc đối soát sau phục hồi chưa được xác định.

Mỗi phát hiện cần có chủ sở hữu, thời hạn và bằng chứng xác minh sau khắc phục. Kế hoạch phải được cập nhật theo kết quả diễn tập.

## 13. Bằng chứng và hồ sơ cần lưu

Hồ sơ giúp chứng minh tổ chức đã chuẩn bị, phê duyệt, thực hiện và xác minh rollback hoặc recovery. Hồ sơ cũng hỗ trợ điều tra nguyên nhân và cải tiến.

| Hồ sơ | Nội dung |
|---|---|
| Kế hoạch rollback | Phạm vi, phiên bản trước, điều kiện kích hoạt, trình tự và phương án dự phòng |
| Kế hoạch recovery | Dịch vụ, dữ liệu, RTO/RPO, điểm phục hồi và thứ tự phụ thuộc |
| Phê duyệt thay đổi | Người phê duyệt, phạm vi và thời điểm |
| Bản sao lưu/snapshot | Thời điểm, phạm vi, tính toàn vẹn và quyền truy cập |
| Nhật ký triển khai | Artifact, cấu hình, thời điểm và người thực hiện |
| Nhật ký rollback/recovery | Các bước, lệnh hoặc thao tác, kết quả và sự cố phát sinh |
| Kết quả xác minh | Kiểm tra kỹ thuật, dữ liệu, bảo mật và nghiệp vụ |
| Hồ sơ quyết định | Lý do chọn phương án, người phê duyệt và ngoại lệ |
| Báo cáo diễn tập | Kịch bản, kết quả thời gian, phát hiện và hành động |
| Báo cáo sau sự cố | Nguyên nhân, tác động, bài học và biện pháp phòng ngừa |

Bằng chứng cần có nguồn, thời điểm, người tạo và phạm vi. Log có thể chứa thông tin nhạy cảm; cần giới hạn quyền truy cập, bảo vệ tính toàn vẹn và lưu theo thời hạn của tổ chức.

## 14. Chỉ số theo dõi năng lực rollback và recovery

Chỉ số giúp tổ chức biết phương án có khả năng đáp ứng nhu cầu và có cải thiện theo thời gian hay không.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Thời gian từ phát hiện đến quyết định | Tốc độ đánh giá và kích hoạt | Cần tách thời gian phát hiện, xác minh và phê duyệt |
| Thời gian rollback thực tế | Khả năng quay về trạng thái ổn định | Ghi rõ điểm bắt đầu và điểm kết thúc |
| RTO thực tế | Thời gian phục hồi dịch vụ | So sánh với mục tiêu đã phê duyệt |
| RPO thực tế | Khoảng dữ liệu có thể mất | Đo theo thời điểm dữ liệu nhất quán cuối cùng |
| Tỷ lệ bài kiểm thử recovery đạt | Mức độ tin cậy của kế hoạch | Định nghĩa tiêu chí đạt và phạm vi |
| Tỷ lệ bản sao lưu được thử khôi phục | Mức độ xác minh khả năng phục hồi | Không chỉ dựa vào trạng thái tác vụ sao lưu |
| Số phát hiện diễn tập quá hạn | Khoảng trống chưa được xử lý | Theo dõi mức độ và tác động |
| Tỷ lệ hệ thống có kế hoạch đã cập nhật | Mức bao phủ của tài liệu | Kiểm tra tính thực tế và phiên bản |

Không nên tối ưu một chỉ số riêng lẻ. Ví dụ, giảm thời gian rollback bằng cách bỏ qua đối soát dữ liệu có thể làm tăng rủi ro. Chỉ số cần được xem cùng chất lượng phục hồi và mức độ an toàn.

## 15. Ví dụ thực hành: rollback một phiên bản ứng dụng

Một tổ chức triển khai phiên bản mới của ứng dụng quản lý khách hàng. Sau khi mở cho toàn bộ người dùng, tỷ lệ lỗi lưu hồ sơ tăng và một số yêu cầu cập nhật bị treo. Dữ liệu cũ vẫn đọc được, nhưng phiên bản mới đã thêm một trường tùy chọn vào schema.

### 15.1. Đánh giá ban đầu

Nhóm vận hành xác nhận lỗi bắt đầu sau triển khai. Nhóm kiểm tra:

- Phiên bản ứng dụng và thời điểm phát hành.
- Tỷ lệ lỗi theo chức năng và nhóm người dùng.
- Trạng thái cơ sở dữ liệu và các migration đã chạy.
- Hàng đợi cập nhật và giao dịch chưa hoàn tất.
- Tích hợp với dịch vụ bên ngoài.
- Khả năng tương thích của phiên bản trước với schema mới.

### 15.2. Chọn phương án

Nếu phiên bản trước có thể bỏ qua trường mới và không phụ thuộc vào logic mới, rollback ứng dụng có thể phù hợp. Nếu schema đã thay đổi theo cách phiên bản trước không thể xử lý, cần roll forward bằng bản sửa hoặc chuyển đổi dữ liệu có kiểm soát.

Trước khi thao tác, nhóm xác định các yêu cầu đã ghi nhưng chưa hoàn tất, lưu trạng thái hàng đợi và bảo toàn log. Người có thẩm quyền phê duyệt phương án, nhóm triển khai thực hiện và nhóm dữ liệu xác minh tính nhất quán.

### 15.3. Xác minh

Sau rollback hoặc sửa lỗi:

- Kiểm tra phiên bản và cấu hình đang chạy.
- Thử tạo, đọc và cập nhật hồ sơ.
- Đối soát các yêu cầu bị treo.
- Kiểm tra hàng đợi không xử lý trùng.
- Xác nhận nhật ký và cảnh báo vẫn hoạt động.
- Theo dõi tỷ lệ lỗi và hiệu năng trong khoảng thời gian đã định.

Nếu dữ liệu đã được ghi một phần theo logic mới, cần xác định cách chuyển đổi hoặc sửa dữ liệu trước khi kết luận phục hồi hoàn tất.

### 15.4. Cải tiến

Sau sự kiện, nhóm rà soát vì sao lỗi không được phát hiện trong môi trường kiểm thử, liệu canary có thể giảm phạm vi ảnh hưởng không, migration có tương thích ngược không và kế hoạch rollback đã bao phủ hàng đợi chưa. Các hành động cải tiến được đưa vào quản lý thay đổi.

## 16. Ví dụ thực hành: recovery sau sự cố dữ liệu

Một dịch vụ lưu trữ tài liệu bị phát hiện dữ liệu trong một vùng lưu trữ không thể đọc sau một lỗi cấu hình. Nhóm vận hành tạm dừng các tác vụ ghi để tránh làm tình trạng xấu hơn. Nhóm ứng phó xác định cần kiểm tra tính toàn vẹn và nguồn gốc sự cố trước khi khôi phục.

Quy trình có thể gồm:

1. Cô lập vùng lưu trữ bị ảnh hưởng và bảo toàn log.
2. Xác định thời điểm dữ liệu cuối cùng còn đáng tin cậy.
3. Kiểm tra bản sao lưu và bản sao ở vùng khác.
4. Xác minh bản sao không chứa lỗi cấu hình hoặc dữ liệu đã bị ảnh hưởng.
5. Khôi phục vào môi trường cô lập.
6. Kiểm tra tính toàn vẹn, quyền truy cập và khả năng đọc dữ liệu.
7. Đối chiếu danh sách tệp và metadata với nguồn độc lập nếu có.
8. Chuyển dịch vụ sang trạng thái phục hồi theo từng bước.
9. Xác minh người dùng và ứng dụng có thể truy cập đúng phạm vi.
10. Tiếp tục theo dõi và xử lý dữ liệu phát sinh trong thời gian gián đoạn.

Nếu sự cố có dấu hiệu liên quan đến truy cập trái phép hoặc phá hoại, nhóm không nên chỉ khôi phục dữ liệu rồi mở lại dịch vụ. Cần xử lý nguyên nhân, thu hồi thông tin xác thực bị ảnh hưởng, kiểm tra quyền và bảo đảm môi trường phục hồi không còn điểm yếu đã biết.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách hạn chế |
|---|---|---|
| Chỉ ghi “quay lại bản cũ” | Không có trình tự, người chịu trách nhiệm hoặc điều kiện | Viết kế hoạch theo từng bước và phụ thuộc |
| Không lưu artifact/cấu hình cũ | Không thể tái tạo trạng thái trước | Lưu phiên bản và cấu hình đã phê duyệt |
| Không xem xét migration dữ liệu | Phiên bản cũ có thể không tương thích | Thiết kế migration tương thích và kiểm thử rollback |
| Khôi phục từ bản sao gần nhất mà chưa xác minh | Có thể phục hồi dữ liệu hỏng hoặc bị xâm phạm | Kiểm tra tính toàn vẹn và chọn điểm sạch |
| Chỉ kiểm tra health check | Dịch vụ có thể chạy nhưng dữ liệu sai | Xác minh kỹ thuật, dữ liệu và nghiệp vụ |
| Không đối soát giao dịch | Mất hoặc xử lý trùng dữ liệu | Xác định khoảng thời gian và quy trình đối soát |
| Không kiểm thử recovery | Kế hoạch có thể thất bại khi cần | Diễn tập và thử khôi phục định kỳ |
| Quyền khẩn cấp không được quản lý | Tăng nguy cơ lạm dụng tài khoản đặc quyền | Cấp quyền giới hạn, ghi log và thu hồi sau sự kiện |
| Rollback tái đưa lỗ hổng cũ | Hệ thống trở lại trạng thái không an toàn | Kiểm tra bảo mật phiên bản trước và có biện pháp bù trừ |
| Không cập nhật tài liệu sau diễn tập | Kế hoạch tiếp tục chứa giả định sai | Gán chủ sở hữu và thời hạn cho phát hiện |
| Không có kênh liên lạc dự phòng | Điều phối bị chậm khi hệ thống chính gián đoạn | Duy trì danh sách và kênh dự phòng được bảo vệ |
| Đóng sự cố ngay khi dịch vụ hoạt động | Bỏ sót dữ liệu tồn đọng và nguyên nhân | Có tiêu chí phục hồi hoàn tất và rà soát sau sự cố |

## 18. Danh sách kiểm tra rollback và recovery

Trước thay đổi:

- Phạm vi và mức quan trọng của dịch vụ đã được xác định chưa?
- Có lưu phiên bản, artifact, cấu hình và trạng thái trước thay đổi không?
- Điều kiện kích hoạt rollback/recovery đã rõ chưa?
- Có đánh giá tương thích dữ liệu và schema không?
- Bản sao lưu đã được xác minh và có thể truy xuất không?
- RTO, RPO và người có thẩm quyền đã được xác định chưa?
- Có phương án nếu rollback thất bại không?

Trong khi thực hiện:

- Đã xác nhận phạm vi và bảo toàn bằng chứng cần thiết chưa?
- Có người chỉ huy và người ghi nhận thao tác không?
- Thứ tự phụ thuộc có được tuân thủ không?
- Quyền khẩn cấp có được kiểm soát và ghi nhật ký không?
- Có điều kiện dừng nếu dữ liệu hoặc dịch vụ diễn biến ngoài dự kiến không?

Sau khi phục hồi:

- Dịch vụ có đạt kiểm tra kỹ thuật và chức năng không?
- Dữ liệu có toàn vẹn và nhất quán không?
- Giao dịch và hàng đợi có được đối soát không?
- Kiểm soát bảo mật và giám sát có hoạt động không?
- RTO/RPO thực tế có được ghi nhận không?
- Người dùng và chủ sở hữu nghiệp vụ đã xác nhận chưa?
- Bằng chứng và hành động cải tiến đã được lưu chưa?

## 19. Tự kiểm tra

### Câu hỏi 1

Một phiên bản ứng dụng mới gây lỗi, nhưng đã chạy migration làm thay đổi schema cơ sở dữ liệu. Vì sao rollback ứng dụng đơn thuần có thể không an toàn?

**Gợi ý:** phiên bản cũ có thể không đọc được schema mới hoặc diễn giải dữ liệu sai. Cần xác định tính tương thích, dữ liệu đã ghi, khả năng chuyển đổi ngược và phương án roll forward nếu rollback không an toàn.

### Câu hỏi 2

Sao lưu hằng ngày hoàn tất thành công. Điều đó có đủ chứng minh tổ chức đáp ứng RPO và có thể recovery không?

**Gợi ý:** chưa đủ. Cần xem thời điểm dữ liệu, độ trễ sao chép, tính nhất quán, tính toàn vẹn và kết quả thử khôi phục. RPO cần được đo so với điểm dữ liệu phục hồi thực tế.

### Câu hỏi 3

Sau một sự cố có dấu hiệu xâm phạm, tại sao không nên khôi phục ngay từ bản sao lưu mới nhất?

**Gợi ý:** bản sao gần nhất có thể đã chứa dữ liệu bị sửa đổi, mã độc hoặc cấu hình bị xâm phạm. Cần bảo toàn bằng chứng, xác định điểm phục hồi đáng tin cậy và xử lý nguyên nhân trước khi mở lại dịch vụ.

### Câu hỏi 4

Một dịch vụ đã chạy lại sau failover nhưng dữ liệu giao dịch giữa hai hệ thống không khớp. Recovery đã hoàn tất chưa?

**Gợi ý:** chưa. Cần đối soát, xử lý giao dịch thiếu hoặc trùng, xác minh tính nhất quán và được chủ sở hữu nghiệp vụ xác nhận trước khi đóng sự kiện.

### Bài tập thực hành

Chọn một dịch vụ giả định như ứng dụng khách hàng, hệ thống nhân sự, cơ sở dữ liệu giao dịch hoặc nền tảng lưu trữ. Hãy lập kế hoạch rollback và recovery:

| Nội dung | Yêu cầu |
|---|---|
| Phạm vi | Xác định ứng dụng, dữ liệu, hạ tầng và phụ thuộc |
| Mục tiêu | Đề xuất RTO, RPO và căn cứ nghiệp vụ |
| Điều kiện kích hoạt | Nêu ít nhất ba tín hiệu hoặc ngưỡng |
| Rollback | Xác định trạng thái trước, trình tự và điều kiện tương thích |
| Recovery | Chọn backup/restore, failover, rebuild hoặc phương án kết hợp |
| Dữ liệu | Mô tả cách bảo vệ, khôi phục và đối soát giao dịch |
| Vai trò | Gán người chỉ huy, người thực hiện, người xác minh và người phê duyệt |
| Xác minh | Nêu kiểm tra kỹ thuật, dữ liệu, bảo mật và nghiệp vụ |
| Kiểm thử | Thiết kế một bài diễn tập và tiêu chí đạt |
| Bằng chứng | Liệt kê hồ sơ cần lưu và cách bảo vệ |

Sau khi lập kế hoạch, hãy mô phỏng một tình huống trong đó rollback thất bại vì dữ liệu không tương thích. Xác định điểm dừng an toàn và phương án thay thế. Một người khác cần có thể đọc kế hoạch và hiểu ai quyết định, phải làm gì, kiểm tra kết quả ra sao và khi nào được mở lại dịch vụ.

## Ghi nhớ

Rollback đưa một thay đổi về trạng thái trước đó khi trạng thái đó còn an toàn và tương thích; recovery khôi phục dịch vụ hoặc dữ liệu về trạng thái hoạt động có thể chấp nhận. Restore, failover và roll forward là những kỹ thuật có thể được kết hợp trong recovery. Kế hoạch cần gắn với rủi ro, RTO, RPO, dữ liệu, phụ thuộc, vai trò, thẩm quyền và bằng chứng. Trước khi quay lui phải xem xét migration, giao dịch và khả năng tái đưa lỗ hổng cũ; trước khi khôi phục phải xác minh điểm phục hồi đáng tin cậy. Chỉ đóng sự kiện khi dịch vụ, dữ liệu, bảo mật và nghiệp vụ đã được xác minh, đồng thời bài học được chuyển thành hành động cải tiến.
