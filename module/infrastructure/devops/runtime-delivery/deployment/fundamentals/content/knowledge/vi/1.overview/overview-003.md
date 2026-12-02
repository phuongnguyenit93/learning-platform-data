# Vai trò của triển khai trong vòng đời phát triển và vận hành

Triển khai phần mềm là quá trình đưa một phiên bản ứng dụng cùng cấu hình và các thành phần cần thiết vào môi trường đích để ứng dụng có thể chạy trong điều kiện thực tế. Môi trường đích có thể là môi trường kiểm thử, staging, hoặc production nơi người dùng và các hệ thống khác truy cập dịch vụ.

Triển khai thường được xem là bước sau khi lập trình và kiểm thử. Cách nhìn đó chưa đầy đủ: triển khai là điểm nối giữa công việc phát triển phần mềm và trách nhiệm vận hành dịch vụ. Một thay đổi chỉ tạo ra giá trị khi nó được đưa đến đúng môi trường, hoạt động ổn định, có thể quan sát và có phương án xử lý khi gặp sự cố. Vì vậy, triển khai tham gia xuyên suốt vòng đời phát triển và vận hành, từ lúc chuẩn bị artifact cho đến khi xác minh kết quả sau phát hành.

Sau bài học này, người học có thể giải thích vị trí của triển khai trong vòng đời phần mềm, nhận diện những thành phần cần phối hợp khi triển khai, phân biệt triển khai với phát hành tính năng và nêu được lý do cần kiểm tra sức khỏe, theo dõi lưu lượng cũng như chuẩn bị phương án khôi phục.

## 1. Triển khai nằm ở đâu trong vòng đời phần mềm?

Một vòng đời phát triển phần mềm thường gồm các hoạt động phân tích yêu cầu, thiết kế, phát triển, xây dựng, kiểm thử, triển khai, vận hành và cải tiến. Các hoạt động này liên kết với nhau thành một vòng lặp. Phản hồi từ production có thể dẫn đến yêu cầu mới, sửa lỗi, thay đổi thiết kế hoặc điều chỉnh cách vận hành.

| Giai đoạn | Kết quả chính | Mối liên hệ với triển khai |
|---|---|---|
| Phân tích và thiết kế | Yêu cầu, kiến trúc, tiêu chí chấp nhận | Xác định điều kiện môi trường, phụ thuộc và rủi ro cần chuẩn bị |
| Phát triển | Mã nguồn và thay đổi cấu hình | Tạo ra nội dung sẽ được đóng gói và đưa lên môi trường |
| Build và kiểm thử | Bản dựng đã qua các bước kiểm tra | Cung cấp bằng chứng ban đầu về chất lượng của phiên bản |
| Đóng gói | Artifact có phiên bản xác định | Tạo đầu vào nhất quán cho các lần triển khai |
| Triển khai | Phiên bản được cài đặt hoặc khởi chạy trong môi trường đích | Kết nối artifact với cấu hình, hạ tầng, dữ liệu và lưu lượng thực tế |
| Xác minh và vận hành | Kết quả kiểm tra, số liệu và phản hồi | Xác nhận dịch vụ hoạt động đúng; phát hiện vấn đề cần xử lý |
| Cải tiến | Bản sửa lỗi hoặc phiên bản tiếp theo | Đưa phản hồi vận hành trở lại chu kỳ phát triển |

Triển khai có thể diễn ra nhiều lần trong một chu kỳ phát triển. Một phiên bản có thể được triển khai lên môi trường kiểm thử, sau đó lên staging và cuối cùng lên production. Mỗi môi trường giúp kiểm tra một nhóm điều kiện khác nhau, nhưng quy trình cần giữ được khả năng truy vết để biết phiên bản nào đang chạy ở đâu.

Điều này cũng giải thích vì sao triển khai không phải một thao tác chép tệp ở cuối dự án. Nó là một hoạt động kỹ thuật có kế hoạch, có đầu vào, có kiểm soát thay đổi và có tiêu chí xác minh.

## 2. Triển khai kết nối phát triển với vận hành như thế nào?

Nhóm phát triển tập trung xây dựng chức năng đáp ứng yêu cầu. Nhóm vận hành tập trung duy trì dịch vụ sẵn sàng, an toàn, có hiệu năng phù hợp và có thể phục hồi khi xảy ra lỗi. Hai mục tiêu này gặp nhau tại quá trình triển khai.

**Đưa đúng thay đổi vào đúng môi trường.** Mã nguồn sau khi được kiểm thử phải trở thành một phiên bản có thể nhận diện. Quy trình triển khai gắn phiên bản đó với môi trường đích và cấu hình tương ứng. Nhờ vậy, nhóm có thể xác định thay đổi nào đang chạy và đối chiếu sự cố với phiên bản đã triển khai.

**Chuyển giao các điều kiện chạy thực tế.** Một ứng dụng không chỉ gồm mã nguồn. Nó còn phụ thuộc vào biến môi trường, thông tin xác thực, cơ sở dữ liệu, hàng đợi, dịch vụ bên ngoài, quyền truy cập, mạng và tài nguyên tính toán. Triển khai phải kết nối các thành phần này một cách có kiểm soát. Cấu hình theo môi trường cần được quản lý riêng; bí mật như mật khẩu và khóa truy cập cần được cấp từ cơ chế quản lý bí mật, không nhúng trực tiếp vào artifact.

**Giảm rủi ro khi thay đổi dịch vụ đang hoạt động.** Khi cập nhật production, người dùng có thể đang gửi yêu cầu, giao dịch có thể đang diễn ra và nhiều phiên bản dịch vụ có thể tạm thời cùng tồn tại. Chiến lược rollout, kiểm tra sức khỏe và điều phối lưu lượng giúp giới hạn phạm vi ảnh hưởng nếu phiên bản mới có vấn đề.

**Đưa phản hồi vận hành trở lại phát triển.** Log, metric, trace, cảnh báo và báo cáo sự cố cho biết phần mềm hoạt động ra sao trong thực tế. Thông tin này giúp nhóm phát hiện lỗi mà kiểm thử trước triển khai chưa thể tái hiện, nhận biết suy giảm hiệu năng và ưu tiên cải tiến tiếp theo.

Nhờ có quy trình triển khai rõ ràng, phát triển và vận hành cùng làm việc trên một chuỗi bằng chứng: thay đổi nào được tạo ra, đã được kiểm tra ra sao, đang chạy ở đâu và kết quả sau khi đưa vào sử dụng là gì.

## 3. Những thành phần mà một lần triển khai phải phối hợp

Một lần triển khai thành công phụ thuộc vào nhiều thành phần có quan hệ với nhau.

| Thành phần | Vai trò trong triển khai | Câu hỏi cần trả lời |
|---|---|---|
| Artifact | Gói ứng dụng đã được build, có phiên bản hoặc mã định danh rõ ràng | Đang triển khai chính xác bản dựng nào? |
| Cấu hình và bí mật | Cung cấp giá trị phù hợp với từng môi trường và quyền truy cập cần thiết | Ứng dụng kết nối đúng dịch vụ và dùng đúng quyền chưa? |
| Môi trường đích | Cung cấp máy chủ hoặc nền tảng chạy, mạng, lưu trữ và tài nguyên | Môi trường có đáp ứng yêu cầu của phiên bản không? |
| Dữ liệu và schema | Đảm bảo ứng dụng tương thích với cấu trúc và dữ liệu hiện có | Phiên bản mới và phiên bản cũ có thể cùng hoạt động trong giai đoạn chuyển đổi không? |
| Rollout và lưu lượng | Quyết định cách đưa phiên bản mới vào phục vụ người dùng | Có thể giới hạn hoặc chuyển lưu lượng nếu phát hiện lỗi không? |
| Kiểm tra và quan sát | Xác minh chức năng, sức khỏe, hiệu năng và dấu hiệu bất thường | Có bằng chứng đủ tin cậy để tiếp tục rollout không? |
| Khôi phục | Đưa dịch vụ về trạng thái hoạt động an toàn khi triển khai thất bại | Có thể rollback hoặc sửa tiến lên mà không làm mất dữ liệu không? |

Artifact nên được quản lý theo phiên bản và giữ nguyên sau khi build. Một thực hành phổ biến là build một artifact rồi triển khai chính artifact đó qua các môi trường, thay vì build lại một gói khác cho từng môi trường. Cách làm này giảm khác biệt ngoài ý muốn và giúp truy vết kết quả kiểm thử.

Cấu hình có thể thay đổi theo môi trường, nhưng cần được quản lý có kiểm soát. Ví dụ, cùng một phiên bản ứng dụng có thể dùng địa chỉ cơ sở dữ liệu staging ở môi trường staging và địa chỉ cơ sở dữ liệu production ở môi trường production. Thông tin nhạy cảm nên được lấy từ secret manager hoặc cơ chế tương đương tại thời điểm chạy.

Thay đổi dữ liệu cần được xem là một phần của triển khai. Nếu phiên bản mới yêu cầu thêm cột hoặc thay đổi cấu trúc cơ sở dữ liệu, việc cập nhật schema có thể ảnh hưởng đến phiên bản đang chạy. Một hướng tiếp cận an toàn là mở rộng schema theo cách tương thích trước, triển khai ứng dụng có thể làm việc với cả cấu trúc cũ và mới, chuyển đổi dữ liệu khi cần, rồi mới loại bỏ phần cấu trúc cũ sau khi không còn phiên bản nào phụ thuộc vào nó. Không phải mọi thay đổi dữ liệu đều có thể hoàn tác bằng cách khôi phục mã nguồn.

## 4. Phân biệt triển khai và phát hành tính năng

Triển khai (deployment) và phát hành (release) thường diễn ra gần nhau nhưng mô tả hai việc khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Triển khai | Đưa phiên bản ứng dụng hoặc cấu hình vào môi trường đích | Cài đặt phiên bản mới lên production nhưng chưa bật chức năng mới |
| Phát hành | Làm cho chức năng hoặc thay đổi trở nên khả dụng với người dùng | Bật chức năng mới cho toàn bộ người dùng hoặc một nhóm được chọn |

Việc tách hai hoạt động này giúp nhóm kiểm soát thời điểm người dùng tiếp cận tính năng. Chẳng hạn, một phiên bản có thể được triển khai trước với feature flag đang tắt. Sau khi kiểm tra dịch vụ ổn định, nhóm có thể bật tính năng cho nhân viên nội bộ, một nhóm người dùng nhỏ hoặc toàn bộ người dùng.

Feature flag không thay thế kiểm thử hay quy trình triển khai. Nó là một cơ chế bổ sung để kiểm soát khả năng hiển thị của tính năng. Nhóm vẫn cần theo dõi mã nguồn, cấu hình, trạng thái flag và kế hoạch loại bỏ flag khi không còn cần thiết.

## 5. Một quy trình triển khai thường diễn ra như thế nào?

Một quy trình có kiểm soát thường đi qua các bước sau:

1. **Chuẩn bị thay đổi.** Xác định phiên bản, phạm vi ảnh hưởng, phụ thuộc, cấu hình cần cập nhật, thay đổi dữ liệu và tiêu chí thành công. Với production, cần xác định người chịu trách nhiệm theo dõi và phương án khôi phục phù hợp.
2. **Build và kiểm tra.** Tạo artifact, chạy kiểm thử tự động và các bước kiểm tra chất lượng hoặc bảo mật phù hợp. Gắn mã phiên bản hoặc digest để có thể nhận diện chính xác artifact.
3. **Triển khai vào môi trường kiểm chứng.** Đưa artifact vào môi trường thử nghiệm hoặc staging, kiểm tra tích hợp với cấu hình và dịch vụ phụ thuộc. Những khác biệt quan trọng so với production cần được ghi nhận.
4. **Đưa phiên bản vào production theo chiến lược rollout.** Có thể cập nhật lần lượt từng nhóm instance bằng rolling deployment, chuyển lưu lượng giữa hai môi trường bằng blue-green deployment hoặc thử phiên bản mới với một phần lưu lượng bằng canary deployment. Việc chọn chiến lược phụ thuộc vào kiến trúc, khả năng chịu gián đoạn và mức độ rủi ro.
5. **Xác minh sau triển khai.** Kiểm tra ứng dụng khởi động, health check, các luồng nghiệp vụ quan trọng, log, tỷ lệ lỗi, độ trễ và tài nguyên. Pipeline báo thành công chỉ cho biết các bước tự động đã hoàn tất; nhóm vẫn cần xác minh dịch vụ thực sự hoạt động đúng.
6. **Tiếp tục rollout hoặc khôi phục.** Nếu các chỉ số và kiểm tra đạt tiêu chí, tiếp tục mở rộng lưu lượng. Nếu có dấu hiệu bất thường, dừng rollout, giảm hoặc chuyển lưu lượng, tắt tính năng liên quan, rollback phiên bản tương thích hoặc triển khai bản sửa lỗi.

CI/CD giúp tự động hóa các bước build, kiểm thử, đóng gói, triển khai và xác minh. Tự động hóa làm quy trình lặp lại được và giảm thao tác thủ công, nhưng không tự bảo đảm rằng một thay đổi an toàn. Chất lượng vẫn phụ thuộc vào kiểm tra phù hợp, cấu hình đúng, tiêu chí rollout rõ ràng và khả năng quan sát sau khi triển khai.

## 6. Ví dụ: triển khai chức năng mã giảm giá cho cửa hàng trực tuyến

Giả sử nhóm phát triển bổ sung chức năng áp dụng mã giảm giá tại bước thanh toán. Thay đổi này liên quan đến giao diện, dịch vụ tính giá, cơ sở dữ liệu và luồng xử lý đơn hàng. Nếu chỉ kiểm tra rằng ứng dụng khởi động thành công thì chưa đủ để kết luận triển khai an toàn.

Trước tiên, nhóm tạo một artifact có phiên bản xác định sau khi các bài kiểm thử đơn vị, tích hợp và kiểm tra luồng thanh toán đạt yêu cầu. Artifact đó được triển khai lên staging cùng cấu hình staging. Nhóm kiểm tra các trường hợp mã hợp lệ, mã hết hạn, mã vượt giới hạn sử dụng và đơn hàng không đủ điều kiện.

Khi đưa lên production, nhóm có thể triển khai phiên bản mới nhưng giữ feature flag của chức năng mã giảm giá ở trạng thái tắt. Sau khi kiểm tra sức khỏe dịch vụ, nhóm bật chức năng cho một nhóm nhỏ người dùng hoặc một tỷ lệ lưu lượng giới hạn. Trong giai đoạn này, nhóm theo dõi tỷ lệ lỗi của yêu cầu thanh toán, độ trễ tính giá, số đơn hàng bị từ chối bất thường và log liên quan đến việc xác thực mã.

Nếu kết quả ổn định, nhóm mở rộng dần phạm vi sử dụng. Nếu tỷ lệ lỗi tăng hoặc tổng tiền được tính sai, nhóm dừng rollout và tắt feature flag hoặc chuyển lưu lượng về phiên bản ổn định. Việc rollback mã ứng dụng chỉ an toàn khi phiên bản cũ vẫn tương thích với schema và dữ liệu hiện tại. Vì vậy, nếu chức năng cần thêm trường dữ liệu, nhóm nên triển khai thay đổi schema theo cách tương thích trước khi bật chức năng và chỉ dọn bỏ cấu trúc cũ sau khi quá trình chuyển đổi hoàn tất.

Ví dụ này cho thấy triển khai bao gồm cả artifact, cấu hình, dữ liệu, điều phối lưu lượng và xác minh nghiệp vụ. Mục tiêu là đưa thay đổi đến người dùng với mức rủi ro có thể kiểm soát và có cách phản ứng khi kết quả thực tế khác dự kiến.

## 7. Đánh giá một lần triển khai có thành công hay không

Một lần triển khai không nên được đánh giá chỉ bằng trạng thái màu xanh của pipeline. Cần xem xét kết quả ở cấp dịch vụ và người dùng.

- **Tính đúng đắn:** các luồng nghiệp vụ quan trọng hoạt động như mong đợi; dữ liệu được ghi và đọc chính xác.
- **Tính sẵn sàng:** ứng dụng khởi động, health check đạt và người dùng có thể truy cập dịch vụ.
- **Hiệu năng:** độ trễ, thông lượng và mức sử dụng tài nguyên không suy giảm ngoài ngưỡng chấp nhận.
- **An toàn:** cấu hình, quyền truy cập và bí mật được xử lý đúng; thay đổi không mở ra rủi ro bảo mật mới.
- **Khả năng truy vết:** có thể xác định artifact, cấu hình, thời điểm, môi trường và người hoặc quy trình thực hiện thay đổi.
- **Khả năng phục hồi:** nhóm có thể dừng rollout, khôi phục dịch vụ hoặc sửa tiến lên trong thời gian phù hợp.

Ở cấp quy trình, một số chỉ số thường được dùng để đánh giá khả năng phân phối phần mềm gồm tần suất triển khai, thời gian từ khi thay đổi được chấp nhận đến khi đưa vào production, tỷ lệ thay đổi gây lỗi và thời gian khôi phục dịch vụ. Các chỉ số này cần được đọc cùng nhau: tăng tốc độ triển khai mà làm tỷ lệ lỗi tăng cao không phải là cải thiện bền vững.

## 8. Những sai lầm thường gặp

- **Coi triển khai là sao chép tệp.** Cách nhìn này bỏ qua cấu hình, phụ thuộc, dữ liệu, lưu lượng và xác minh sau triển khai.
- **Build lại artifact cho từng môi trường.** Các gói khác nhau có thể tạo ra khác biệt khó giải thích giữa staging và production.
- **Đưa bí mật vào gói phát hành.** Mật khẩu hoặc khóa truy cập bị đóng cứng trong artifact khó luân chuyển và có thể bị lộ khi chia sẻ gói.
- **Chuyển toàn bộ lưu lượng ngay lập tức mà không có tiêu chí kiểm tra.** Sự cố có thể ảnh hưởng rộng trước khi nhóm kịp phát hiện.
- **Giả định rollback luôn đơn giản.** Mã nguồn có thể quay lại phiên bản cũ trong khi schema hoặc dữ liệu đã thay đổi theo cách không tương thích.
- **Kết thúc công việc ngay khi pipeline báo thành công.** Lỗi cấu hình, phụ thuộc hoặc nghiệp vụ có thể chỉ xuất hiện khi dịch vụ nhận lưu lượng thực tế.
- **Không xác định người theo dõi sau phát hành.** Cảnh báo có thể xuất hiện nhưng không được xử lý kịp thời.

## 9. Nguyên tắc cần duy trì

Một quy trình triển khai đáng tin cậy nên giữ các nguyên tắc sau:

1. Quản lý artifact theo phiên bản và có thể truy vết đến thay đổi nguồn.
2. Dùng cùng một artifact đã kiểm thử khi đi qua các môi trường; quản lý cấu hình riêng theo môi trường.
3. Tự động hóa các bước lặp lại và lưu lại kết quả thực hiện để có thể kiểm tra.
4. Chia nhỏ thay đổi và chọn chiến lược rollout phù hợp với mức độ ảnh hưởng.
5. Xác định trước health check, chỉ số theo dõi và điều kiện dừng rollout.
6. Thiết kế thay đổi dữ liệu có tính tương thích trong giai đoạn chuyển tiếp.
7. Chuẩn bị và kiểm tra phương án rollback hoặc sửa tiến lên; không mặc định rằng khôi phục mã ứng dụng sẽ khôi phục được dữ liệu.
8. Theo dõi dịch vụ sau khi triển khai và chuyển phản hồi thực tế trở lại nhóm phát triển.

Triển khai là mắt xích biến một thay đổi phần mềm đã được xây dựng thành một dịch vụ có thể sử dụng và vận hành. Khi artifact, cấu hình, môi trường, dữ liệu, rollout và xác minh được quản lý như một quy trình thống nhất, tổ chức có thể phát hành thay đổi thường xuyên hơn mà vẫn kiểm soát được độ tin cậy của hệ thống.
