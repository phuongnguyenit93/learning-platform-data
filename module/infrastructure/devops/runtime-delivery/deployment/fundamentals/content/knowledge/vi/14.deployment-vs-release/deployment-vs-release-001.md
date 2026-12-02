# Đưa mã lên môi trường khác với bật tính năng cho người dùng

Một phiên bản ứng dụng có thể đã được triển khai lên production nhưng người dùng vẫn chưa nhìn thấy chức năng mới. Ngược lại, một tính năng có thể được bật cho một nhóm nhỏ người dùng trong khi phần lớn người dùng tiếp tục sử dụng hành vi cũ. Điều này có thể thực hiện khi nhóm tách hai hoạt động: **deployment** đưa artifact và mã mới vào môi trường chạy; **release** quyết định khi nào, cho ai và ở phạm vi nào tính năng được cung cấp.

Phân biệt hai hoạt động giúp nhóm giảm rủi ro phát hành. Mã có thể được triển khai và kiểm tra trong production trước khi mở tính năng; nhóm có thể bật tính năng theo từng đợt, theo dõi phản hồi và tắt nhanh khi phát hiện vấn đề. Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, đây là nền tảng để kết hợp CI/CD, feature flag, canary và xác minh sau phát hành thành một quy trình kiểm soát thay đổi.

## 1. Deployment và release là hai quyết định khác nhau

**Deployment** là quá trình đưa một artifact hoặc phiên bản phần mềm vào môi trường đích và làm cho nó có thể chạy. Công việc có thể bao gồm tải image, cập nhật workload, cung cấp cấu hình, chạy migration tương thích, chờ readiness và xác minh instance mới.

**Release** là quyết định cung cấp một thay đổi hoặc tính năng cho người dùng, dịch vụ hoặc nhóm đối tượng cụ thể. Release có thể được điều khiển bằng feature flag, cấu hình định tuyến, quyền truy cập, nhóm thử nghiệm hoặc một thao tác bật chức năng.

| Khía cạnh | Deployment | Release |
|---|---|---|
| Câu hỏi chính | Mã hoặc artifact nào đang được cài đặt và chạy ở môi trường nào? | Ai được sử dụng tính năng mới, từ thời điểm nào và theo điều kiện nào? |
| Đối tượng thay đổi | Artifact, workload, cấu hình runtime, tài nguyên triển khai | Tính năng, hành vi sản phẩm, nhóm người dùng hoặc tỷ lệ traffic |
| Công cụ thường dùng | CI/CD, container registry, orchestrator, IaC, deployment manifest | Feature flag, policy, cấu hình sản phẩm, routing và release management |
| Kết quả cần xác minh | Đúng artifact đang chạy, instance sẵn sàng, cấu hình đúng | Đúng nhóm người dùng được tiếp cận và hành vi mới hoạt động như dự kiến |
| Cách phục hồi | Triển khai lại artifact trước, sửa cấu hình hoặc thay workload | Tắt flag, thu hẹp nhóm người dùng hoặc chuyển traffic về hành vi ổn định |

Hai hoạt động thường diễn ra gần nhau nhưng không bắt buộc phải đồng thời. Deployment có thể hoàn tất trước release; release có thể diễn ra sau khi đã kiểm tra mã mới trong production. Trong một số hệ thống đơn giản, deployment và release vẫn là một thao tác vì tính năng mới tự động xuất hiện ngay khi mã mới chạy.

## 2. Ví dụ: mã đã có trên production nhưng tính năng chưa được bật

Giả sử dịch vụ checkout bổ sung phương thức thanh toán mới. Nhóm triển khai phiên bản 2.5.0 lên production, nhưng tính năng được điều khiển bởi flag có tên **new-payment-method**.

Ban đầu, flag tắt. Ứng dụng mới vẫn chạy, nhưng nhánh xử lý phương thức thanh toán mới không được kích hoạt cho người dùng. Nhóm có thể:

1. Xác nhận image 2.5.0 đã chạy trên production.
2. Chạy smoke test và kiểm tra các luồng thanh toán hiện tại.
3. Bật flag cho tài khoản nội bộ hoặc nhóm kiểm thử.
4. Theo dõi lỗi, độ trễ và tỷ lệ giao dịch thành công.
5. Mở rộng dần nhóm người dùng nếu kết quả đạt ngưỡng.
6. Tắt flag nếu phát hiện vấn đề ảnh hưởng đến tính năng mới.

Trong ví dụ này, deployment đã hoàn thành ở bước đầu, còn release được thực hiện sau theo từng phạm vi. Việc tắt flag có thể khôi phục hành vi cũ nhanh hơn so với triển khai lại toàn bộ ứng dụng, miễn là mã cũ và mới cùng tồn tại an toàn và flag thực sự kiểm soát mọi đường thực thi liên quan.

## 3. Vì sao nên tách thời điểm triển khai và thời điểm phát hành?

Tách deployment khỏi release đem lại một số lợi ích:

- **Giảm áp lực tại thời điểm phát hành:** mã đã được triển khai và kiểm tra trước, nên lúc bật tính năng nhóm tập trung vào hành vi người dùng và chỉ số nghiệp vụ.
- **Giới hạn phạm vi ảnh hưởng:** tính năng có thể được bật cho nhân viên, nhóm beta hoặc một tỷ lệ nhỏ người dùng trước khi mở rộng.
- **Phát hiện vấn đề sớm:** mã mới có thể chạy trong môi trường thật nhưng chưa được công khai rộng rãi, giúp kiểm tra cấu hình, tích hợp và telemetry.
- **Tách quyền kỹ thuật và quyền sản phẩm:** nhóm vận hành có thể triển khai artifact theo quy trình; nhóm sản phẩm hoặc người có thẩm quyền có thể quyết định thời điểm mở tính năng theo chính sách.
- **Phục hồi linh hoạt:** với lỗi chỉ nằm trong chức năng được điều khiển bởi flag, tắt flag có thể giảm tác động nhanh trong lúc nhóm điều tra.
- **Hỗ trợ lịch phát hành độc lập:** mã có thể được đưa lên production thường xuyên, còn tính năng được mở theo kế hoạch sản phẩm, hỗ trợ khách hàng hoặc điều kiện kinh doanh.

Những lợi ích này chỉ có được khi flag được thiết kế và quản lý đúng. Flag không thể làm cho một thay đổi schema phá vỡ phiên bản cũ trở nên tương thích; cũng không ngăn được lỗi khởi động hoặc lỗi nằm ngoài nhánh code được bảo vệ.

## 4. Feature flag là công cụ phổ biến để điều khiển release

Feature flag (còn gọi là feature toggle) là một điều kiện cấu hình cho phép bật hoặc tắt một hành vi trong ứng dụng mà không nhất thiết phải triển khai lại artifact.

Ví dụ đơn giản:

~~~text
if new_payment_method_enabled:
    show_new_payment_method()
else:
    show_existing_payment_methods()
~~~

Đây là mã giả mô tả ý tưởng. Cách lấy flag có thể là cấu hình cục bộ, dịch vụ quản lý flag hoặc một hệ thống policy. Ứng dụng cần có giá trị mặc định an toàn nếu không thể tải flag.

Một flag thường có:

- Tên duy nhất và mô tả mục đích.
- Trạng thái mặc định.
- Phạm vi môi trường.
- Quy tắc nhắm mục tiêu, chẳng hạn nhóm tài khoản hoặc phần trăm người dùng.
- Chủ sở hữu và người được phép thay đổi.
- Thời điểm bắt đầu, thời hạn xem xét hoặc ngày dự kiến loại bỏ.
- Cách quan sát kết quả và cách tắt khi có sự cố.

Flag có thể được đọc khi ứng dụng khởi động, cập nhật định kỳ hoặc truy vấn khi xử lý request. Mỗi cách có độ trễ và đặc điểm khác nhau. Nếu flag được cache, thao tác tắt không nhất thiết có hiệu lực tức thì trên mọi instance; nhóm cần biết thời gian lan truyền và xác minh trạng thái thực tế.

## 5. Các loại feature flag và mục đích sử dụng

Không phải mọi flag đều có cùng vòng đời. Một số loại phổ biến:

| Loại flag | Mục đích | Ví dụ |
|---|---|---|
| Release flag | Ẩn chức năng đang phát triển cho đến khi sẵn sàng phát hành | Bật giao diện thanh toán mới |
| Experiment flag | Chia nhóm người dùng để so sánh biến thể | Thử hai bố cục trang đăng ký |
| Operational flag | Bật/tắt một thành phần để giảm tải hoặc ứng phó sự cố | Tắt xử lý ảnh kích thước lớn khi hệ thống quá tải |
| Permission flag | Kiểm soát tính năng theo gói dịch vụ hoặc quyền của tài khoản | Chỉ tài khoản Enterprise được dùng báo cáo nâng cao |

Các loại flag có thể dùng chung cơ chế kỹ thuật nhưng cần chính sách khác nhau. Release flag thường có thời hạn ngắn và nên được xóa sau khi tính năng ổn định. Permission flag có thể là một phần lâu dài của mô hình quyền sản phẩm và cần được kiểm soát như logic phân quyền. Không nên dùng feature flag thay thế hệ thống authorization cho dữ liệu hoặc thao tác nhạy cảm.

## 6. Dark deployment và dark launch

**Dark deployment** thường chỉ việc triển khai mã hoặc thành phần mới vào môi trường mà chưa cho người dùng sử dụng chức năng đó. Mã có thể được tải và khởi động, nhưng nhánh tính năng vẫn bị tắt.

**Dark launch** có thể đưa một phần xử lý mới vào production mà chưa hiển thị kết quả cho người dùng. Ví dụ, hệ thống chạy thuật toán tìm kiếm mới song song, ghi nhận kết quả để so sánh với thuật toán hiện tại nhưng vẫn trả kết quả cũ cho người dùng.

Dark launch hữu ích để đánh giá hiệu năng, khả năng tương thích và hành vi với dữ liệu production. Tuy nhiên, chạy song song vẫn tiêu thụ tài nguyên và có thể tạo tác động phụ. Không nên để nhánh thử nghiệm gửi email, tạo thanh toán, ghi dữ liệu hoặc gọi hệ thống bên ngoài như một giao dịch thật nếu chưa có cơ chế cô lập.

Nếu dùng shadow traffic, request sao chép cần được đánh dấu và giới hạn quyền ghi. Các thao tác chỉ đọc thường an toàn hơn, nhưng vẫn có thể làm tăng tải database hoặc lộ dữ liệu nếu hệ thống shadow không được bảo vệ đúng mức.

## 7. Release theo nhóm người dùng và tỷ lệ traffic

Feature flag cho phép phát hành theo từng nhóm:

1. Nhóm nội bộ: nhân viên hoặc tài khoản kiểm thử.
2. Nhóm beta: khách hàng đã đăng ký tham gia thử nghiệm.
3. Canary cohort: một nhóm nhỏ được chọn theo tiêu chí ổn định.
4. Tỷ lệ rộng hơn: mở cho một phần người dùng hoặc request.
5. General availability: bật cho toàn bộ đối tượng đủ điều kiện.

Nhóm có thể chọn người dùng theo tài khoản, tenant, khu vực, gói dịch vụ hoặc phần trăm. Quy tắc cần ổn định trong thời gian thử nghiệm. Nếu mỗi request chọn ngẫu nhiên một trạng thái khác nhau, một người dùng có thể thấy giao diện mới ở request này nhưng lại quay về giao diện cũ ở request tiếp theo.

Với phần trăm rollout, nên dùng phép gán ổn định dựa trên định danh phù hợp, chẳng hạn hash của account ID kết hợp flag key. Điều này giúp một tài khoản nằm nhất quán trong cùng cohort trong thời gian thử nghiệm. Cần bảo vệ định danh người dùng và tránh đưa dữ liệu cá nhân vào log hoặc nhãn metrics.

Phát hành theo nhóm không có nghĩa tỷ lệ người dùng bằng tỷ lệ request. Một nhóm nhỏ người dùng hoạt động nhiều có thể tạo phần lớn lưu lượng; nhóm cần theo dõi cả cohort và request volume.

## 8. Kết hợp deployment với canary release

Rolling deployment thay từng nhóm instance của phiên bản đang chạy. Canary release giới hạn phần người dùng hoặc traffic được tiếp xúc với thay đổi. Hai cơ chế có thể kết hợp nhưng không đồng nghĩa.

Ví dụ, nhóm có thể:

- Rolling deploy phiên bản mới đến toàn bộ replica production nhưng giữ feature flag tắt.
- Bật flag cho nhóm nội bộ để kiểm tra.
- Mở flag cho 5% tài khoản đủ điều kiện.
- Theo dõi tỷ lệ lỗi và chỉ số nghiệp vụ.
- Tăng dần lên 25%, 50% rồi 100% nếu đạt ngưỡng.

Trong trường hợp khác, canary có thể được thực hiện ở lớp routing bằng cách chỉ gửi một tỷ lệ request đến nhóm instance mới, trong khi phần còn lại vẫn đến phiên bản cũ. Đây là canary deployment ở cấp hạ tầng. Feature flag thường điều khiển hành vi trong cùng một phiên bản hoặc cùng nhóm workload.

Khi dùng cả hai, cần ghi nhận cả version của instance và trạng thái flag. Nếu chỉ biết 5% traffic vào canary mà không biết flag nào đang bật, việc phân tích nguyên nhân có thể thiếu thông tin.

## 9. Quy trình từ code đến release

Một quy trình tách deployment và release có thể gồm:

1. **Phát triển:** thêm chức năng mới sau một flag mặc định tắt.
2. **Tích hợp:** chạy unit test, integration test và kiểm tra các nhánh flag bật/tắt.
3. **Build:** tạo artifact có version và digest xác định.
4. **Deploy:** đưa cùng artifact qua staging và production theo quy trình CI/CD.
5. **Xác minh nền tảng:** kiểm tra workload, readiness, cấu hình, kết nối và telemetry.
6. **Kiểm tra kín:** bật flag cho tài khoản nội bộ hoặc chạy dark launch có kiểm soát.
7. **Release theo đợt:** mở flag cho cohort nhỏ, sau đó tăng phạm vi khi các tín hiệu đạt.
8. **Xác nhận ổn định:** kiểm tra chỉ số kỹ thuật và nghiệp vụ trong khoảng thời gian phù hợp.
9. **Hoàn tất:** bật rộng rãi, cập nhật trạng thái release và lên lịch loại bỏ flag tạm thời.

Pipeline có thể tự động hóa phần lớn các bước, nhưng quyền bật tính năng rộng rãi có thể yêu cầu phê duyệt theo chính sách sản phẩm hoặc vận hành. Phê duyệt cần gắn với release cụ thể, cohort, ngưỡng theo dõi và phương án tắt.

## 10. Kiểm thử cả trạng thái flag bật và tắt

Một flag tạo ra nhiều nhánh hành vi. Nếu chỉ kiểm thử khi flag bật, nhóm có thể làm hỏng hành vi cũ vẫn đang được dùng bởi phần lớn người dùng. Nếu chỉ kiểm thử khi flag tắt, chức năng mới có thể lỗi khi được mở.

Bộ kiểm thử nên bao gồm:

- Flag tắt: hành vi hiện tại vẫn đúng.
- Flag bật: chức năng mới hoạt động theo yêu cầu.
- Flag không truy cập được: ứng dụng dùng giá trị mặc định an toàn.
- Flag thay đổi trong lúc ứng dụng đang chạy: cập nhật có hiệu lực theo chính sách.
- Người dùng không đủ quyền: không được bật hoặc sử dụng tính năng bị giới hạn.
- Cohort ranh giới: tài khoản thuộc và không thuộc nhóm thử nghiệm được xử lý đúng.
- Hai phiên bản cùng tồn tại: request hoặc dữ liệu có thể được xử lý an toàn trong giai đoạn rollout.

Với flag điều khiển quyền truy cập, kiểm thử phải xác nhận server-side authorization. Ẩn nút trên giao diện không đủ để bảo vệ API; người dùng vẫn có thể gọi endpoint trực tiếp.

## 11. Theo dõi release bằng chỉ số kỹ thuật và nghiệp vụ

Khi bật tính năng, nhóm cần đo tác động của chính tính năng đó, không chỉ trạng thái tổng thể của service.

Các tín hiệu có thể gồm:

- Tỷ lệ request thành công và lỗi theo flag variant.
- Độ trễ p50, p95, p99 của luồng mới.
- Tỷ lệ hoàn thành nghiệp vụ, ví dụ thanh toán thành công hoặc đăng ký hoàn tất.
- Tỷ lệ người dùng gặp lỗi hoặc bỏ dở luồng.
- Tài nguyên tiêu thụ do xử lý mới tạo ra.
- Lỗi ở dependency, queue hoặc database liên quan.
- Số người dùng thực tế được bật flag và lượng request của cohort.

Nên gắn telemetry với release ID, application version và flag variant. Không ghi trực tiếp token, email hoặc dữ liệu cá nhân vào nhãn metrics. Nếu cohort có quy mô nhỏ, cần thận trọng khi diễn giải tỷ lệ vì số mẫu ít làm kết quả biến động mạnh.

Với thử nghiệm A/B, ngoài việc theo dõi lỗi kỹ thuật, cần xác định trước chỉ số chính, nhóm đối chứng và thời gian thử nghiệm. Không nên kết luận một biến thể tốt hơn chỉ từ vài quan sát ngẫu nhiên hoặc chọn chỉ số có kết quả thuận lợi sau khi thử nghiệm kết thúc.

## 12. Tắt flag và rollback deployment là hai thao tác khác nhau

Khi phát hiện lỗi, nhóm cần xác định lỗi nằm ở tính năng hay ở chính artifact/runtime:

| Tình huống | Hành động thường phù hợp |
|---|---|
| Chỉ nhánh tính năng mới gây lỗi, mã nền vẫn ổn định | Tắt flag hoặc thu hẹp cohort |
| Artifact mới gây crash, lỗi khởi động hoặc ảnh hưởng cả chức năng cũ | Dừng rollout và triển khai lại artifact ổn định |
| Cấu hình flag sai phạm vi người dùng | Sửa policy hoặc cấu hình flag, rồi xác minh lại cohort |
| Database migration làm phiên bản cũ không tương thích | Dừng thay đổi và xử lý dữ liệu theo runbook; không chỉ đổi image |
| Dependency bên ngoài lỗi với cả hai phiên bản | Giảm tải, dùng fallback hoặc xử lý dependency; rollback mã có thể không giải quyết nguyên nhân |

Tắt flag có thể là biện pháp giảm tác động nhanh, nhưng chỉ khi ứng dụng còn hoạt động và nhánh cũ vẫn hợp lệ. Nếu mã mới làm hỏng quá trình khởi động trước khi đọc flag, flag không thể giúp phục hồi. Nếu migration đã phá vỡ schema cũ, tắt flag không tự khôi phục dữ liệu.

Một kế hoạch release cần định nghĩa rõ điều kiện tắt flag, người có quyền thao tác và cách xác nhận thay đổi đã lan đến các instance. Nếu flag được cache, phải biết thời gian cập nhật tối đa và có cách đọc trạng thái thực tế.

## 13. Những rủi ro khi dùng feature flag

Feature flag tạo thêm trạng thái và nhánh logic, vì vậy cũng có chi phí:

- **Flag tồn tại quá lâu:** code cũ và mới cùng tồn tại, làm tăng độ phức tạp và số nhánh cần kiểm thử.
- **Cấu hình không đồng nhất:** các instance cache giá trị khác nhau, khiến người dùng có hành vi không nhất quán.
- **Flag sai phạm vi:** tính năng được bật cho tenant hoặc môi trường không dự định.
- **Phụ thuộc vào dịch vụ flag:** nếu dịch vụ không sẵn sàng, ứng dụng cần có giá trị mặc định và cache an toàn.
- **Lạm dụng cho phân quyền:** flag không thay thế authorization server-side.
- **Tác động phụ:** nhánh mới có thể vẫn chạy nền hoặc ghi dữ liệu dù giao diện chưa hiển thị.
- **Khó truy vết:** thiếu metadata flag khiến nhóm không biết người dùng đã trải qua biến thể nào.

Mỗi flag tạm thời nên có chủ sở hữu, mục đích, ngày xem xét và điều kiện loại bỏ. Sau khi release ổn định, nhóm nên xóa nhánh cũ và flag không còn cần thiết. Giữ flag vĩnh viễn chỉ khi nó có vai trò lâu dài và được quản lý như một phần của policy sản phẩm hoặc vận hành.

## 14. Thay đổi database và dữ liệu vẫn cần tương thích

Tách deployment và release không loại bỏ rủi ro migration. Mã mới có thể được triển khai nhưng flag đang tắt; tuy nhiên, quá trình deploy có thể đã chạy migration hoặc thay đổi dữ liệu.

Ví dụ, phiên bản mới cần cột **delivery_note**. Nhóm có thể thêm cột theo cách tương thích ngược trước khi triển khai mã mới. Mã mới được deploy nhưng flag tắt; sau khi kiểm tra, flag được bật cho cohort nhỏ. Chỉ khi mọi phiên bản cũ không còn phụ thuộc vào schema trước mới loại bỏ cấu trúc cũ.

Một trình tự an toàn:

1. Expand schema theo hướng phiên bản cũ vẫn hoạt động.
2. Deploy mã mới với flag mặc định tắt.
3. Kiểm tra mã mới và khả năng tương thích dữ liệu.
4. Release tính năng theo nhóm.
5. Migrate hoặc backfill dữ liệu theo lô khi cần.
6. Sau khi release ổn định và không còn code cũ phụ thuộc, contract schema.

Nếu migration tạo dữ liệu không tương thích hoặc xóa dữ liệu, tắt flag không đủ để hoàn tác. Cần kế hoạch forward fix, phục hồi backup hoặc đối soát riêng.

## 15. Quản trị quyền và audit cho quyết định release

Deployment và release có thể do các nhóm hoặc vai trò khác nhau thực hiện. Điều này hữu ích khi cần phân tách trách nhiệm, nhưng phải có quyền hạn và lịch sử rõ ràng.

Một mô hình kiểm soát có thể gồm:

- Pipeline build được phép tạo artifact nhưng không có quyền bật tính năng production.
- Deploy identity được phép cập nhật workload theo môi trường.
- Feature management identity chỉ được thay đổi flag trong phạm vi được giao.
- Người phê duyệt release có thể xác nhận mở rộng cohort theo chính sách.
- Runtime identity chỉ đọc các flag hoặc cấu hình cần thiết.

Audit log nên ghi ai hoặc workload nào đã thay đổi flag, thời điểm, giá trị trước/sau, môi trường, cohort và release ID. Không ghi nội dung bí mật. Các thay đổi production cần có thể truy vết và có quy trình khôi phục cấu hình trước đó.

Đối với flag ảnh hưởng đến thanh toán, quyền truy cập hoặc dữ liệu nhạy cảm, cần review kỹ hơn và kiểm thử server-side. Tính năng được bật theo cohort vẫn phải tuân thủ authorization, validation và các kiểm soát nghiệp vụ tương ứng.

## 16. Ví dụ xuyên suốt: phát hành phương thức thanh toán mới

Nhóm checkout phát triển phương thức thanh toán qua ví điện tử. Tính năng được đặt sau flag **wallet-payment-enabled**.

**Build và deploy:** CI chạy test cho nhánh flag bật/tắt, tạo artifact 2.5.0 và triển khai cùng digest lên staging rồi production. Flag production mặc định tắt. Nhóm xác nhận readiness, kết nối database, logs và metrics.

**Kiểm tra nội bộ:** flag được bật cho tài khoản nhân viên. Nhóm thực hiện giao dịch sandbox, kiểm tra callback và đối soát trạng thái. Telemetry ghi nhận version, release ID và flag variant.

**Release giới hạn:** flag được bật cho nhóm beta. Nhóm theo dõi tỷ lệ thanh toán thành công, timeout từ nhà cung cấp, p95 latency và tỷ lệ người dùng bỏ dở. Khi các chỉ số đạt ngưỡng và đủ mẫu, phạm vi được mở rộng.

**Mở rộng:** tỷ lệ cohort tăng theo từng đợt. Nếu lỗi chỉ xảy ra ở nhánh ví điện tử, nhóm tắt flag để người dùng quay về phương thức cũ trong lúc điều tra. Nếu artifact mới gây lỗi ở cả luồng checkout hiện tại, nhóm dừng rollout và xem xét triển khai lại artifact ổn định.

**Hoàn tất:** khi tính năng ổn định, nhóm bật rộng rãi cho đối tượng đủ điều kiện, cập nhật tài liệu vận hành và loại bỏ flag release tạm thời trong một thay đổi tiếp theo. Mọi migration và dữ liệu đã phát sinh được xử lý theo kế hoạch riêng.

Ví dụ này cho thấy deployment đưa mã vào môi trường chạy, còn release điều khiển thời điểm người dùng tiếp cận tính năng. Hai bước có thể có tiêu chí, người chịu trách nhiệm và cách phục hồi khác nhau.

## 17. Checklist tách deployment và release

Trước khi đưa thay đổi vào production, nhóm có thể rà soát:

- [ ] Artifact có version và digest rõ ràng, được kiểm thử và truy vết về commit.
- [ ] Mã mới có thể chạy an toàn khi tính năng chưa được bật.
- [ ] Flag có giá trị mặc định an toàn và hành vi fallback khi dịch vụ flag không truy cập được.
- [ ] Cả nhánh flag bật và tắt đều được kiểm thử.
- [ ] Cohort và quy tắc nhắm mục tiêu đã được xác định, review và có thể kiểm tra.
- [ ] Quyền bật flag production được phân tách với quyền build và deploy khi phù hợp.
- [ ] Telemetry ghi nhận version, release ID và flag variant.
- [ ] Có ngưỡng kỹ thuật và nghiệp vụ cho từng bước mở rộng.
- [ ] Có người chịu trách nhiệm và thao tác tắt flag đã được xác minh.
- [ ] Rollback artifact và phục hồi dữ liệu có kế hoạch riêng khi cần.
- [ ] Migration tương thích với các phiên bản cùng tồn tại.
- [ ] Flag tạm thời có chủ sở hữu và thời điểm loại bỏ.
- [ ] Sau release đã xác minh hành vi thực tế và ghi nhận kết quả.

Deployment trả lời câu hỏi mã nào đang chạy ở môi trường nào; release trả lời ai được dùng tính năng và khi nào. Tách hai hoạt động cho phép nhóm triển khai sớm, kiểm tra kín và mở tính năng theo phạm vi có kiểm soát. Khi feature flag có mặc định an toàn, quyền thay đổi rõ ràng, telemetry theo cohort và kế hoạch phục hồi phù hợp, tổ chức có thể phát hành linh hoạt mà vẫn giữ được khả năng truy vết và kiểm soát rủi ro.
