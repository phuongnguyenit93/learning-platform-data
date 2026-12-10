# Độ tin cậy phần mềm là gì trong điều kiện và khoảng thời gian xác định

Độ tin cậy phần mềm (software reliability) mô tả khả năng một hệ thống thực hiện đúng chức năng được yêu cầu, trong những điều kiện vận hành đã xác định và trong một khoảng thời gian xác định, mà không gặp lỗi làm gián đoạn hoặc làm sai kết quả dịch vụ. Vì vậy, không thể kết luận một hệ thống “đáng tin cậy” chỉ từ một lần chạy thành công. Kết luận phải gắn với tải, môi trường, cấu hình, các phụ thuộc và thời gian quan sát cụ thể.

Kiểm thử độ tin cậy đánh giá khả năng duy trì hành vi đúng khi hệ thống chạy lâu, chịu tải, gặp lỗi ở thành phần phụ thuộc, chuyển sang phương án dự phòng và khôi phục sau sự cố. Các mục tiêu SLI/SLO, kết quả fault injection, failover và phục hồi theo RTO/RPO cung cấp cơ sở để đánh giá bằng chứng đó.

## 1. Độ tin cậy luôn gắn với điều kiện và thời gian

Một phát biểu có thể kiểm chứng về độ tin cậy cần làm rõ bốn yếu tố:

- **Chức năng cần duy trì:** ví dụ, dịch vụ đặt hàng phải tiếp nhận yêu cầu hợp lệ, ghi nhận đơn đúng một lần và trả về kết quả có thể xác định.
- **Điều kiện vận hành:** loại tải, tốc độ yêu cầu, kích thước dữ liệu, cấu hình, phiên bản phần mềm, hạ tầng và trạng thái của các dịch vụ phụ thuộc.
- **Mô hình lỗi:** những sự cố được xem xét, chẳng hạn mất kết nối, phản hồi chậm, một nút dừng hoạt động, hết dung lượng hoặc dữ liệu giữa các bản sao bị trễ.
- **Khoảng thời gian:** thời lượng hệ thống phải duy trì hành vi yêu cầu, chẳng hạn một ca kiểm thử tải kéo dài hoặc một cửa sổ đánh giá SLO.

Có thể biểu diễn độ tin cậy trong điều kiện đã chọn bằng xác suất:

R(t) = P(T > t | E, W, C)

Trong đó T là thời điểm xảy ra lỗi, t là khoảng thời gian quan sát, E là môi trường, W là hồ sơ tải và C là cấu hình. Biểu thức này nhấn mạnh rằng kết quả chỉ có ý nghĩa trong điều kiện đã mô tả. Thay đổi lưu lượng, loại dữ liệu hoặc cấu hình có thể làm thay đổi kết quả.

Ví dụ, một API có thể hoạt động ổn định với 100 yêu cầu mỗi giây trong 30 phút nhưng phát sinh lỗi khi duy trì 500 yêu cầu mỗi giây trong nhiều giờ. Hai kết quả không mâu thuẫn: chúng mô tả hai điều kiện kiểm thử khác nhau.

### Phân biệt các khái niệm liên quan

| Khái niệm | Câu hỏi cần trả lời | Cách nhìn thường dùng |
| --- | --- | --- |
| Độ tin cậy (reliability) | Hệ thống có duy trì chức năng đúng mà không hỏng trong khoảng thời gian xét không? | Xác suất hoặc tần suất xảy ra lỗi trong điều kiện xác định |
| Tính sẵn sàng (availability) | Khi người dùng cần, dịch vụ có sẵn sàng phục vụ không? | Tỷ lệ thời gian hoặc yêu cầu mà dịch vụ đáp ứng tiêu chí sẵn sàng |
| Khả năng phục hồi (resilience) | Hệ thống có chịu được gián đoạn và trở lại trạng thái phục vụ chấp nhận được không? | Phát hiện lỗi, cô lập ảnh hưởng, chuyển đổi và phục hồi |
| Độ bền dữ liệu (durability) | Dữ liệu đã xác nhận có được bảo toàn không? | Khả năng tránh mất hoặc hỏng dữ liệu sau lỗi |

Một hệ thống có thể có tính sẵn sàng cao dù vẫn gặp nhiều lỗi ngắn nếu tự phục hồi nhanh. Ngược lại, một hệ thống ít lỗi nhưng mỗi lần lỗi kéo dài có thể có tính sẵn sàng thấp. Do đó, cần chọn chỉ số phù hợp với rủi ro và trải nghiệm người dùng thay vì dùng một chỉ số thay cho tất cả.

MTTF (Mean Time To Failure) là thời gian trung bình đến khi xảy ra lỗi; MTTR (Mean Time To Repair/Recover) là thời gian trung bình để sửa chữa hoặc khôi phục; MTBF (Mean Time Between Failures) thường mô tả khoảng thời gian trung bình giữa các lần lỗi của hệ thống có thể sửa chữa. Các số trung bình hữu ích để theo dõi xu hướng, nhưng có thể che khuất sự cố hiếm, thời gian phục hồi dài hoặc khác biệt giữa các nhóm yêu cầu. Không nên dùng riêng chúng để chứng minh một SLO đã đạt.

## 2. Đo lường bằng SLI và đặt mục tiêu bằng SLO

**SLI (Service Level Indicator)** là chỉ số đo một khía cạnh cụ thể của dịch vụ. **SLO (Service Level Objective)** là mục tiêu đặt ra cho SLI trong một cửa sổ thời gian. SLI cho biết điều gì đang xảy ra; SLO xác định mức nào được xem là chấp nhận được.

Các SLI thường gặp gồm:

- **Tỷ lệ yêu cầu thành công:** số yêu cầu hợp lệ hoàn tất đúng kết quả chia cho tổng số yêu cầu hợp lệ.
- **Độ trễ:** thời gian xử lý, thường theo dõi các phân vị như p50, p95 và p99 để thấy cả trải nghiệm phổ biến lẫn phần đuôi chậm.
- **Tỷ lệ lỗi phụ thuộc:** tỷ lệ timeout, kết nối thất bại, phản hồi lỗi hoặc phản hồi không hợp lệ từ cơ sở dữ liệu, hàng đợi hay API bên ngoài.
- **Độ trễ xử lý nền:** tuổi của thông điệp lâu nhất chưa xử lý, thời gian chờ trong hàng đợi hoặc độ trễ đồng bộ bản sao dữ liệu.
- **Tính toàn vẹn dữ liệu:** số bản ghi bị mất, trùng lặp hoặc vi phạm bất biến nghiệp vụ sau khi xử lý và phục hồi.

Ví dụ, một dịch vụ có thể đặt SLO minh họa là ít nhất 99,9% yêu cầu hợp lệ thành công trong cửa sổ 30 ngày và p95 độ trễ không vượt quá 300 ms. Đây chỉ là ví dụ; ngưỡng thực tế phải xuất phát từ cam kết dịch vụ, nhu cầu người dùng và mức rủi ro mà hệ thống chấp nhận.

Với SLO dựa trên tỷ lệ thành công, phần yêu cầu được phép thất bại tạo thành **ngân sách lỗi (error budget)**. SLO 99,9% tương ứng ngân sách lỗi 0,1% trong cùng cửa sổ và trên cùng tập yêu cầu được tính. Khi ngân sách lỗi tiêu hao nhanh, nhóm vận hành có cơ sở ưu tiên xử lý độ ổn định trước khi tăng tốc phát hành.

Để SLI có ý nghĩa, cần định nghĩa rõ:

1. Yêu cầu nào nằm trong mẫu số; ví dụ, loại trừ yêu cầu không hợp lệ do người gọi gửi sai nếu mục tiêu đo chất lượng xử lý của dịch vụ.
2. Điều kiện nào được tính là thành công; nhận HTTP 200 chưa chắc là thành công nếu nội dung trả về sai hoặc giao dịch chưa được ghi bền vững.
3. Nguồn đo và cách gắn tương quan; dùng metric, log và trace có cùng mã yêu cầu hoặc mã giao dịch.
4. Cửa sổ thời gian và cách tổng hợp; không để số trung bình che khuất p99, lỗi theo vùng hoặc lỗi ở một nhóm khách hàng.

## 3. Kiểm tra lỗi phụ thuộc và hành vi khi quá tải

Một dịch vụ hiếm khi hoạt động độc lập. Nó có thể phụ thuộc vào cơ sở dữ liệu, bộ nhớ đệm, hệ thống định danh, dịch vụ thanh toán, hàng đợi hoặc API của bên thứ ba. Lỗi phụ thuộc có thể xuất hiện dưới nhiều dạng: không kết nối được, phản hồi chậm, timeout, giới hạn tốc độ, dữ liệu cũ, phản hồi sai định dạng hoặc chỉ một phần chức năng bị lỗi.

Khi kiểm thử, hãy theo dõi cả chỉ số của dịch vụ chính và chỉ số của phụ thuộc. Ví dụ, nếu cơ sở dữ liệu tăng độ trễ, cần quan sát thời gian chờ kết nối, số truy vấn đang chạy, độ sâu hàng đợi, tỷ lệ timeout, số lần retry và độ trễ người dùng nhìn thấy. Retry thiếu giới hạn có thể khuếch đại tải lên một phụ thuộc vốn đang suy yếu. Timeout quá dài có thể giữ tài nguyên và làm nghẽn các yêu cầu khác.

Kiểm thử quá tải nên tăng tải theo từng mức để xác định điểm hệ thống bắt đầu suy giảm và cách hệ thống bảo vệ phần chức năng cốt lõi. Các hành vi cần quan sát gồm:

- Từ chối hoặc giới hạn tải vượt khả năng phục vụ bằng thông báo có thể xử lý, thay vì để hàng đợi tăng vô hạn.
- Áp dụng backpressure, rate limit hoặc load shedding có chủ đích.
- Giữ thời gian chờ và số lần retry trong giới hạn; tránh tạo vòng lặp retry làm tăng sự cố.
- Duy trì các bất biến dữ liệu và tránh xác nhận một giao dịch chưa được ghi nhận bền vững.
- Phục hồi lưu lượng bình thường sau khi áp lực giảm mà không cần khởi động lại thủ công ngoài quy trình đã định.

## 4. Chạy dài hạn để tìm lỗi tích lũy

Kiểm thử chạy dài hạn (soak hoặc endurance test) duy trì một hồ sơ tải đã chọn trong thời gian đủ dài để bộc lộ vấn đề khó thấy ở bài kiểm thử ngắn. Mục tiêu là kiểm tra xem hệ thống có giữ được mức SLI đã cam kết khi trạng thái và tài nguyên thay đổi theo thời gian hay không.

Các dấu hiệu nên theo dõi:

- Bộ nhớ, số luồng, file descriptor hoặc kết nối tăng dần và không trở về mức ổn định.
- Hàng đợi tích lũy, tác vụ nền chậm dần hoặc độ trễ xử lý tăng theo thời gian.
- Bộ nhớ đệm, cơ chế dọn dẹp, checkpoint, compaction hoặc đồng bộ bản sao gây ra các đợt suy giảm định kỳ.
- Token, phiên, kết nối hoặc tài nguyên có vòng đời bị rò rỉ hay hết hạn.
- Log và metric bị thiếu, lệch thời gian hoặc không còn đủ dữ liệu để điều tra sau nhiều giờ.

Một quy trình thực tế gồm: ghi nhận baseline; tạo tải đại diện; giữ tải ổn định qua các chu kỳ xử lý quan trọng; thu thập SLI và tài nguyên định kỳ; sau đó giảm tải và kiểm tra hệ thống có trở về trạng thái bình thường hay không. Thời lượng phải đủ để bao phủ các chu kỳ liên quan của hệ thống; không có một con số giờ cố định phù hợp cho mọi sản phẩm.

## 5. Fault injection và xác minh failover

**Fault injection** là chủ động tạo một lỗi có kiểm soát để kiểm tra giả thuyết về cách hệ thống phát hiện, cô lập và xử lý sự cố. Ví dụ: tăng độ trễ mạng, ngắt kết nối đến một phụ thuộc, dừng một nút, làm đầy vùng lưu trữ thử nghiệm hoặc làm cho một vùng dịch vụ không thể truy cập.

Trước mỗi thử nghiệm, cần xác định giả thuyết, phạm vi ảnh hưởng, tín hiệu quan sát, điều kiện dừng và cách khôi phục. Bắt đầu với một lỗi đơn lẻ trong môi trường có thể kiểm soát; chỉ mở rộng phạm vi khi đã hiểu kết quả và có cơ chế ngăn ảnh hưởng vượt giới hạn.

**Failover** là chuyển xử lý sang thành phần hoặc vùng dự phòng khi thành phần đang hoạt động gặp lỗi. Một bài kiểm thử failover cần xác minh:

1. Hệ thống phát hiện lỗi bằng tín hiệu sức khỏe phù hợp, không chỉ dựa vào việc tiến trình còn chạy.
2. Quyết định chuyển đổi diễn ra trong thời gian mục tiêu và tuyến lưu lượng thực sự đi đến thành phần dự phòng.
3. Phiên làm việc, giao dịch đang xử lý và thao tác ghi có hành vi xác định; thao tác có thể được gửi lại phải an toàn với retry hoặc có tính idempotent.
4. Không phát sinh hai bên cùng nhận quyền ghi ngoài thiết kế, mất quorum hoặc trạng thái phân tách gây xung đột dữ liệu.
5. Khi thành phần cũ hoạt động lại, quá trình đồng bộ và đưa nó trở lại cụm không làm ghi đè dữ liệu mới hoặc gây gián đoạn lần nữa.

Không nên kết luận failover thành công chỉ vì dashboard báo nút dự phòng khỏe. Cần tạo yêu cầu thực, kiểm tra kết quả đầu cuối, quan sát thời gian gián đoạn, xác minh dữ liệu và kiểm tra hàng đợi đã xử lý hết sau chuyển đổi.

## 6. Tính nhất quán dữ liệu và phục hồi sau sự cố

Kiểm thử độ tin cậy phải xác minh dữ liệu vẫn đúng sau lỗi. Với hệ thống có nhiều bản sao hoặc xử lý bất đồng bộ, cần kiểm tra các thuộc tính phù hợp với thiết kế, chẳng hạn đọc lại thấy dữ liệu vừa ghi, thứ tự cập nhật được bảo toàn, không mất bản ghi đã xác nhận và không tạo giao dịch trùng. Với nghiệp vụ quan trọng, hãy kiểm tra bất biến như tổng tiền đơn hàng bằng tổng các dòng hàng và trạng thái thanh toán không chuyển ngược ngoài quy tắc.

**RTO (Recovery Time Objective)** là khoảng thời gian phục hồi tối đa mà dịch vụ được phép cần sau gián đoạn. **RPO (Recovery Point Objective)** là khoảng dữ liệu tối đa có thể mất, tính ngược từ thời điểm sự cố đến điểm dữ liệu mới nhất có thể khôi phục nhất quán.

Ví dụ, sự cố bắt đầu lúc 10:00. Dữ liệu nhất quán mới nhất có thể khôi phục là 09:56 và dịch vụ trở lại mức phục vụ chấp nhận được lúc 10:22. Khi đó RPO đo được là 4 phút và RTO đo được là 22 phút. Nếu mục tiêu của hệ thống là RPO không quá 5 phút và RTO không quá 30 phút thì lần diễn tập này đạt hai mục tiêu đó, với điều kiện các giao dịch và bất biến dữ liệu cũng đã được xác minh.

Một bài diễn tập phục hồi nên thực hiện đầy đủ các bước: tạo hoặc chọn điểm khôi phục; mô phỏng tình huống mất dữ liệu hay mất vùng; khôi phục từ bản sao lưu hoặc bản sao phù hợp; ghi lại mốc thời gian; xác minh ứng dụng có thể phục vụ; đối chiếu dữ liệu và nghiệp vụ; sau đó đo RTO/RPO thực tế. Bản sao lưu chỉ được xem là hữu ích khi quy trình khôi phục đã được thử và dữ liệu sau khôi phục đã được kiểm tra.

## 7. Xây dựng một kịch bản kiểm thử có thể đánh giá

Một kịch bản tốt nêu rõ điều kiện ban đầu, thao tác tạo lỗi, kết quả mong đợi, chỉ số cần đo và bằng chứng phải lưu. Bảng sau minh họa các nhóm thử nghiệm cho một dịch vụ đặt hàng; ngưỡng cụ thể cần thay bằng SLO và mục tiêu phục hồi của hệ thống thực tế.

| Kịch bản | Tác động được tạo | Chỉ số và dữ liệu cần quan sát | Tiêu chí đạt minh họa |
| --- | --- | --- | --- |
| Phụ thuộc phản hồi chậm | Tăng độ trễ hoặc timeout của cơ sở dữ liệu thử nghiệm | SLI thành công, p95/p99, timeout, retry, pool kết nối | Lỗi được giới hạn; không có retry vô hạn; chức năng cốt lõi giữ trong ngưỡng đã đặt |
| Phụ thuộc mất kết nối | Ngắt kết nối đến một dịch vụ phụ thuộc | Tỷ lệ lỗi, thời gian phát hiện, fallback, trace giao dịch | Hệ thống báo lỗi hoặc dùng fallback theo thiết kế; không xác nhận kết quả chưa hoàn tất |
| Quá tải | Tăng dần lưu lượng vượt mức dự kiến | Throughput, độ trễ, độ sâu hàng đợi, tài nguyên, lỗi | Quá tải được kiểm soát; dữ liệu đúng; hệ thống phục hồi khi giảm tải |
| Chạy dài hạn | Duy trì tải đại diện qua nhiều chu kỳ | Bộ nhớ, kết nối, hàng đợi, SLI theo thời gian | Không có xu hướng suy giảm không kiểm soát; SLI và tài nguyên ở trong ngưỡng |
| Failover | Làm một nút hoặc vùng đang hoạt động mất khả năng phục vụ | Thời gian chuyển đổi, lỗi người dùng, trạng thái bản sao, giao dịch | Lưu lượng chuyển sang dự phòng trong mục tiêu; không mất hoặc nhân đôi giao dịch đã xác nhận |
| Khôi phục dữ liệu | Khôi phục từ bản sao lưu hoặc điểm phục hồi | Mốc dữ liệu, thời gian phục hồi, đối soát nghiệp vụ | RTO/RPO đạt mục tiêu; dữ liệu và bất biến nghiệp vụ được xác minh |

Để kết quả có thể lặp lại, mỗi lần chạy cần lưu phiên bản ứng dụng, cấu hình, môi trường, hồ sơ tải, dữ liệu thử, thời điểm bắt đầu/kết thúc, thao tác tạo lỗi và mã định danh lần chạy. Chỉ thay đổi một yếu tố lỗi trong mỗi thử nghiệm ban đầu giúp xác định nguyên nhân rõ hơn. Khi đã hiểu các lỗi riêng lẻ, có thể kiểm tra tổ hợp lỗi theo kịch bản rủi ro đã được phê duyệt.

## 8. Bằng chứng và cách kết luận

Một kết luận kiểm thử độ tin cậy nên trả lời được: hệ thống đã chạy trong điều kiện nào, lỗi nào đã được tạo, người dùng bị ảnh hưởng ra sao, dữ liệu có còn đúng không và thời gian phục hồi thực tế là bao lâu. Bộ bằng chứng thường gồm:

- Cấu hình, phiên bản, sơ đồ phụ thuộc và mô tả hồ sơ tải.
- Metric SLI/SLO theo thời gian, gồm độ trễ phân vị, tỷ lệ lỗi và mức sử dụng tài nguyên.
- Log và trace liên kết được với yêu cầu hoặc giao dịch mẫu.
- Dấu mốc lúc tạo lỗi, phát hiện, bắt đầu failover, phục hồi dịch vụ và hoàn tất xử lý hàng đợi.
- Kết quả đối soát dữ liệu, kiểm tra bất biến và thời điểm của điểm khôi phục.
- So sánh RTO/RPO đo được với mục tiêu đã thống nhất, kèm mọi sai lệch.

Các lỗi đánh giá thường gặp là chỉ nhìn vào trạng thái tiến trình, chỉ dùng tỷ lệ thành công trung bình, bỏ qua lỗi ở phụ thuộc, dừng thử nghiệm ngay khi dịch vụ vừa phản hồi trở lại hoặc coi việc tạo được bản sao lưu là bằng chứng phục hồi. Một dịch vụ chỉ được xem là phục hồi khi có thể xử lý luồng công việc cần thiết, dữ liệu đạt yêu cầu và các chỉ số quan trọng trở lại ngưỡng chấp nhận được.

## 9. Checklist trước khi kết thúc bài kiểm thử

- [ ] Điều kiện, tải, cấu hình, mô hình lỗi và thời gian kiểm thử đã được ghi rõ.
- [ ] SLI và SLO có định nghĩa mẫu số, tiêu chí thành công và cửa sổ đo.
- [ ] Đã theo dõi lỗi phụ thuộc, quá tải và các dấu hiệu suy giảm khi chạy dài hạn.
- [ ] Fault injection có giả thuyết, phạm vi, điều kiện dừng và cách khôi phục.
- [ ] Failover đã được xác minh bằng yêu cầu đầu cuối và kiểm tra dữ liệu.
- [ ] Phục hồi đã được diễn tập; RTO/RPO thực tế được đo và đối chiếu với mục tiêu.
- [ ] Bằng chứng đủ để người khác hiểu và lặp lại lần kiểm thử.

Độ tin cậy là thuộc tính được chứng minh bằng quan sát có điều kiện và bằng chứng theo thời gian. Khi kết hợp SLI/SLO với chạy dài hạn, kiểm tra lỗi phụ thuộc, fault injection, failover và diễn tập phục hồi, nhóm phát triển có thể xác định rõ hệ thống giữ được chức năng nào, trong giới hạn nào và cần cải thiện điều gì trước khi đưa vào vận hành.
