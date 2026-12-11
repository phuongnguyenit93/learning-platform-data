# Vai trò của người kiểm thử, lập trình viên và hệ thống CI

Một sản phẩm có chất lượng khi yêu cầu được hiểu đúng, phần mềm được xây dựng có kiểm soát, các rủi ro được kiểm tra bằng bằng chứng và kết quả có thể lặp lại. Người kiểm thử, lập trình viên và hệ thống tích hợp liên tục (Continuous Integration – CI) cùng tham gia vào quá trình đó, nhưng mỗi bên đóng góp theo một cách khác nhau.

Người kiểm thử giúp nhóm xác định điều gì cần được kiểm chứng, thiết kế cách kiểm tra và đánh giá kết quả. Lập trình viên tạo ra phần mềm, kiểm tra phần mã mình viết, phân tích nguyên nhân lỗi và sửa lỗi. CI tự động thực hiện các bước đã được cấu hình mỗi khi có thay đổi, ghi nhận kết quả và cung cấp tín hiệu nhất quán cho nhóm. Chất lượng là trách nhiệm chung; không vai trò nào có thể thay thế hoàn toàn hai vai trò còn lại.

Trong vận hành kiểm thử, sự phối hợp này cần bao phủ cả việc chuẩn bị môi trường, dữ liệu và cấu hình, thực thi kiểm thử, thu thập bằng chứng, phân tích thất bại, quản lý defect, kiểm thử hồi quy và bảo trì test suite. Mục tiêu là giúp nhóm biết chính xác phiên bản nào đã được kiểm tra, trong điều kiện nào, bằng bộ kiểm thử nào và kết quả ra sao.

## Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt trách nhiệm chính của người kiểm thử, lập trình viên và hệ thống CI.
- Mô tả cách ba bên phối hợp từ lúc làm rõ yêu cầu đến khi xác nhận bản sửa lỗi.
- Xác định thông tin cần có để tái hiện và phân tích một lần kiểm thử thất bại.
- Giải thích vì sao CI hỗ trợ kiểm soát chất lượng nhưng không tự chứng minh sản phẩm không có lỗi.
- Nhận biết trách nhiệm bảo trì test suite và xử lý flaky test.

## Chất lượng là trách nhiệm chung

Kiểm thử không phải một công đoạn chỉ bắt đầu sau khi lập trình viên hoàn tất tính năng. Rủi ro có thể được phát hiện từ lúc phân tích yêu cầu: tiêu chí chấp nhận chưa rõ, trường hợp biên chưa được định nghĩa, dữ liệu đầu vào chưa được quy định hoặc môi trường tích hợp chưa sẵn sàng. Nếu nhóm chờ đến cuối chu kỳ mới kiểm tra, chi phí tìm nguyên nhân và sửa chữa thường tăng lên.

Ba vai trò phối hợp xuyên suốt vòng đời thay đổi:

1. **Làm rõ điều cần đạt:** nhóm thống nhất yêu cầu, tiêu chí chấp nhận, rủi ro và điều kiện kiểm thử.
2. **Xây dựng và chuẩn bị:** lập trình viên phát triển mã và các kiểm thử phù hợp; người kiểm thử chuẩn bị chiến lược, môi trường, dữ liệu và cấu hình; nhóm đưa các bước có thể tự động hóa vào pipeline.
3. **Thực thi và đánh giá:** CI chạy các bước đã cấu hình; lập trình viên và người kiểm thử xem xét kết quả, phân loại lỗi và bổ sung kiểm tra khi cần.
4. **Xác nhận và duy trì:** nhóm kiểm tra bản sửa, chạy hồi quy, lưu bằng chứng và cập nhật test suite để các lần chạy sau tiếp tục đáng tin cậy.

CI có thể tự động hóa một phần quy trình, nhưng quyết định về mức độ rủi ro chấp nhận được, ý nghĩa của kết quả và hướng xử lý vẫn cần con người chịu trách nhiệm.

## Vai trò của người kiểm thử

Người kiểm thử (tester hoặc QA engineer) tập trung vào việc cung cấp thông tin đáng tin cậy về hành vi của sản phẩm. Công việc không chỉ là chạy test case và ghi nhận đạt hay không đạt. Người kiểm thử cần hiểu mục đích của tính năng, suy nghĩ về cách người dùng và hệ thống khác tương tác với nó, rồi chọn cách kiểm tra phù hợp với rủi ro.

### Làm rõ yêu cầu và rủi ro

Người kiểm thử đọc yêu cầu, tiêu chí chấp nhận, thiết kế và các thay đổi liên quan để tìm điểm chưa rõ hoặc mâu thuẫn. Những câu hỏi hữu ích gồm:

- Đầu vào hợp lệ và không hợp lệ là gì?
- Có giới hạn số lượng, độ dài, quyền truy cập hoặc trạng thái nào cần kiểm tra?
- Khi dịch vụ phụ thuộc không phản hồi, hệ thống phải xử lý thế nào?
- Dữ liệu nào nhạy cảm hoặc cần được bảo vệ trong log và báo cáo?
- Những luồng cũ nào có thể bị ảnh hưởng bởi thay đổi?

Người kiểm thử trao đổi các câu hỏi này với lập trình viên, người phân tích nghiệp vụ và các bên liên quan trước khi chúng trở thành giả định ngầm trong mã hoặc test case.

### Thiết kế kiểm thử

Từ yêu cầu và rủi ro, người kiểm thử chọn mức kiểm thử, kỹ thuật và dữ liệu phù hợp. Có thể kết hợp:

- Kiểm thử chức năng theo luồng chính và luồng thay thế.
- Kiểm thử giá trị biên, phân vùng tương đương và tổ hợp điều kiện.
- Kiểm thử tích hợp giữa các thành phần hoặc dịch vụ.
- Kiểm thử hồi quy cho các hành vi đã hoạt động trước đó.
- Kiểm thử thăm dò để tìm vấn đề mà kịch bản định sẵn chưa bao phủ.
- Kiểm thử phi chức năng như hiệu năng, khả năng truy cập, bảo mật hoặc độ tin cậy khi phạm vi yêu cầu có liên quan.

Không phải mọi trường hợp đều cần tự động hóa. Các luồng ổn định, lặp lại thường xuyên và có kết quả xác định rõ thường phù hợp với tự động hóa. Kiểm thử thăm dò, đánh giá trải nghiệm hoặc các tình huống cần phán đoán của con người vẫn có vai trò riêng.

### Chuẩn bị môi trường, dữ liệu và cấu hình

Một kết quả kiểm thử chỉ có ý nghĩa khi điều kiện thực thi được biết rõ. Người kiểm thử phối hợp với nhóm phát triển và vận hành để xác định:

- Phiên bản ứng dụng, dịch vụ phụ thuộc và bản build cần kiểm tra.
- Cấu hình theo môi trường, biến cấu hình và các cờ tính năng.
- Tài khoản, quyền truy cập, dữ liệu đầu vào và trạng thái dữ liệu ban đầu.
- Các dịch vụ giả lập hoặc hệ thống bên ngoài cần thiết.
- Cách làm sạch, khôi phục hoặc tạo lại dữ liệu giữa các lần chạy.

Dữ liệu kiểm thử cần đại diện cho các tình huống quan trọng nhưng phải được quản lý an toàn. Không đưa bí mật, thông tin cá nhân thật hoặc thông tin xác thực vào mã nguồn, log hay báo cáo. Nếu cần dữ liệu có cấu trúc giống dữ liệu thật, nhóm nên dùng dữ liệu tổng hợp hoặc dữ liệu đã được ẩn danh theo quy định.

### Thực thi, thu thập bằng chứng và báo cáo

Khi chạy kiểm thử, người kiểm thử ghi nhận kết quả thực tế, so sánh với kết quả mong đợi và lưu bằng chứng đủ để người khác kiểm tra lại. Bằng chứng có thể gồm log, ảnh chụp màn hình, request/response đã loại bỏ dữ liệu nhạy cảm, báo cáo tự động, trace hoặc thông tin phiên bản.

Một báo cáo thất bại hữu ích thường nêu:

- Mã test hoặc tên kịch bản và mục tiêu kiểm tra.
- Môi trường, phiên bản build, cấu hình và thời điểm chạy.
- Dữ liệu hoặc trạng thái ban đầu cần thiết để tái hiện.
- Các bước thực hiện, kết quả mong đợi và kết quả thực tế.
- Log, ảnh hoặc liên kết đến artifact liên quan.
- Tần suất tái hiện và phạm vi ảnh hưởng đã quan sát.

Người kiểm thử cần phân biệt lỗi sản phẩm với lỗi môi trường, dữ liệu, cấu hình hoặc chính test case. Nếu chưa đủ bằng chứng để kết luận, báo cáo nên thể hiện điều chưa chắc chắn và đề xuất bước kiểm tra tiếp theo.

### Quản lý defect và kiểm thử hồi quy

Khi phát hiện lỗi, người kiểm thử tạo defect có thể hành động được, phối hợp phân loại mức độ ảnh hưởng và xác nhận cách sửa. Sau khi lập trình viên cung cấp bản sửa, người kiểm thử kiểm tra lại tình huống gây lỗi, sau đó đánh giá các luồng liên quan để phát hiện tác động ngoài dự kiến.

Kiểm thử hồi quy nên dựa trên phạm vi ảnh hưởng và rủi ro, không chỉ chạy lại đúng một test case đã thất bại. Người kiểm thử cũng theo dõi test suite: loại bỏ kịch bản lỗi thời, cập nhật dữ liệu và kỳ vọng, điều tra test không ổn định, đồng thời giữ cho kết quả phản ánh hành vi sản phẩm.

## Vai trò của lập trình viên

Lập trình viên (developer) chịu trách nhiệm xây dựng và duy trì phần mềm. Trách nhiệm chất lượng bắt đầu ngay trong quá trình phân tích và triển khai thay đổi, chứ không chuyển toàn bộ sang người kiểm thử ở cuối quy trình.

### Xây dựng mã có thể kiểm tra

Lập trình viên làm rõ yêu cầu kỹ thuật, xác định tác động đến thành phần liên quan và triển khai hành vi theo tiêu chí đã thống nhất. Mã nên có cấu trúc dễ hiểu, xử lý lỗi rõ ràng, log đủ để chẩn đoán và cung cấp các điểm tích hợp có thể kiểm tra. Thiết kế dễ kiểm thử giúp nhóm xác định nguyên nhân khi có lỗi và giảm phụ thuộc vào các thao tác thủ công khó lặp lại.

### Kiểm tra phần mã mình viết

Lập trình viên thường chịu trách nhiệm chính đối với:

- Kiểm thử đơn vị cho logic nhỏ và các nhánh điều kiện quan trọng.
- Kiểm thử thành phần hoặc tích hợp ở ranh giới mà thay đổi tác động.
- Kiểm tra xử lý lỗi, giá trị biên và các trường hợp không hợp lệ.
- Chạy các kiểm tra tĩnh, định dạng, phân tích mã hoặc bảo mật đã được dự án quy định.
- Cập nhật test khi thay đổi hành vi hoặc sửa lỗi.

Kiểm thử ở mức thấp thường chạy nhanh và giúp khoanh vùng nguyên nhân. Tuy vậy, chúng không thay thế hoàn toàn kiểm thử qua giao diện, tích hợp với dịch vụ thật hoặc đánh giá hành vi end-to-end.

### Phân tích và sửa lỗi

Khi CI hoặc người kiểm thử báo thất bại, lập trình viên xem xét log, trace, thay đổi gần nhất, dữ liệu và môi trường thực thi. Sau khi xác định nguyên nhân, lập trình viên sửa mã và bổ sung hoặc điều chỉnh kiểm thử để ngăn lỗi tương tự tái xuất hiện.

Một bản sửa tốt cần có bằng chứng tương ứng: kiểm thử trước đây tái hiện được lỗi, kiểm thử sau sửa xác nhận hành vi đúng và các kiểm tra hồi quy phù hợp đều đạt. Nếu thất bại xuất phát từ môi trường hoặc test không chính xác, lập trình viên phối hợp với người phụ trách để sửa cấu hình hoặc kịch bản, thay vì thay đổi mã sản phẩm một cách không cần thiết.

### Phối hợp và cung cấp khả năng quan sát

Lập trình viên cần trao đổi sớm khi yêu cầu hoặc thiết kế có điểm ảnh hưởng đến khả năng kiểm thử. Họ cũng cần cung cấp thông tin về thay đổi, cờ tính năng, migration dữ liệu, phụ thuộc và cách bật/tắt hành vi mới. Log và thông báo lỗi nên đủ hữu ích để chẩn đoán nhưng không làm lộ dữ liệu nhạy cảm.

Trong review mã, lập trình viên có thể kiểm tra cả chất lượng của test: test có kiểm tra hành vi quan trọng không, có phụ thuộc thứ tự chạy không, có dùng dữ liệu dùng chung dễ xung đột không và có thất bại rõ ràng khi điều kiện mong đợi không được đáp ứng không.

## Vai trò của hệ thống CI

Tích hợp liên tục (CI) là quy trình tự động nhận thay đổi mã, xây dựng và thực hiện các bước kiểm tra đã cấu hình. CI thường được kích hoạt khi có commit, pull request hoặc sự kiện theo quy ước của dự án. Hệ thống có thể chạy trên máy chủ build, container hoặc môi trường thực thi tạm thời.

CI là cơ chế thực thi và ghi nhận. Nó không tự hiểu đầy đủ ý nghĩa nghiệp vụ của mọi kết quả, không đảm bảo test suite bao phủ mọi rủi ro và không thể kết luận sản phẩm không có lỗi chỉ vì pipeline màu xanh.

### Chuẩn hóa điều kiện thực thi

Pipeline nên khai báo rõ phiên bản công cụ, cách cài dependency, cấu hình, dịch vụ phụ thuộc và cách tạo dữ liệu kiểm thử. Môi trường càng nhất quán giữa các lần chạy thì nhóm càng dễ phân biệt lỗi do thay đổi phần mềm với lỗi do khác biệt môi trường.

Một lần chạy cần gắn được với mã commit, build, phiên bản test suite và cấu hình liên quan. Nếu pipeline dùng dữ liệu hoặc dịch vụ dùng chung, cần kiểm soát xung đột và có cách khôi phục trạng thái. Bí mật như token hoặc mật khẩu phải được lưu trong cơ chế quản lý secret phù hợp và chỉ cấp cho job cần dùng.

### Thực thi các bước kiểm tra

Một pipeline điển hình có thể bao gồm:

1. Lấy mã nguồn tại revision cần kiểm tra.
2. Cài dependency và kiểm tra cấu hình.
3. Biên dịch hoặc đóng gói ứng dụng.
4. Chạy kiểm tra tĩnh và kiểm thử đơn vị.
5. Khởi tạo dịch vụ, môi trường và dữ liệu cần cho kiểm thử tích hợp.
6. Chạy kiểm thử tích hợp hoặc end-to-end theo chính sách của dự án.
7. Thu thập log, báo cáo, kết quả và artifact.
8. Đánh giá điều kiện thành công/thất bại và công bố trạng thái cho nhóm.

Không phải pipeline nào cũng cần mọi bước ở mọi lần chạy. Nhóm có thể chia kiểm tra nhanh cho mỗi thay đổi và kiểm tra sâu hơn theo lịch hoặc trước khi phát hành. Chính sách cần nói rõ bước nào là bắt buộc, bước nào có thể chạy song song và điều kiện nào chặn việc hợp nhất hoặc phát hành.

### Báo cáo và tạo khả năng truy vết

CI nên lưu kết quả theo cách người khác có thể tìm và đối chiếu. Một báo cáo có ích cho biết revision, build, job, test đã chạy, số lượng đạt/thất bại/bị bỏ qua, thời lượng và liên kết đến log hoặc artifact. Khi một test thất bại, cần giữ đủ thông tin để điều tra sau khi job kết thúc.

Trạng thái pipeline là tín hiệu hỗ trợ quyết định. Nhóm cần đọc nguyên nhân thất bại và phạm vi kiểm tra trước khi quyết định tiếp tục, thử lại hay chặn thay đổi. Việc tự động thử lại có thể giúp nhận diện một số lỗi không ổn định, nhưng không nên âm thầm biến một test thường xuyên thất bại thành trạng thái đạt mà không có điều tra.

### Giới hạn của CI

CI chỉ chạy những gì nhóm đã cấu hình. Một pipeline đạt có thể vẫn bỏ sót lỗi do thiếu test, dữ liệu không đại diện, môi trường khác production, kiểm tra bị bỏ qua hoặc tiêu chí chấp nhận chưa đầy đủ. Ngược lại, pipeline thất bại không nhất thiết chứng minh mã sản phẩm sai: nguyên nhân có thể là hạ tầng, dependency, dữ liệu, cấu hình hoặc test bị lỗi.

Vì vậy, CI cần đi cùng thiết kế kiểm thử tốt, review kết quả và trách nhiệm xử lý của con người. Pipeline đáng tin cậy phải dễ hiểu, có thể truy vết và được bảo trì như một phần của sản phẩm.

## Cách ba vai trò phối hợp

Bảng dưới đây mô tả trách nhiệm điển hình. Trong thực tế, một người có thể đảm nhiệm nhiều vai trò ở nhóm nhỏ; điều quan trọng là mỗi trách nhiệm vẫn có người nhận và đầu ra rõ ràng.

| Hoạt động | Người kiểm thử | Lập trình viên | Hệ thống CI |
|---|---|---|---|
| Làm rõ yêu cầu | Phân tích rủi ro, đề xuất tình huống và tiêu chí kiểm tra | Làm rõ tính khả thi, tác động kỹ thuật và cách triển khai | Không tự làm rõ yêu cầu; có thể kiểm tra điều kiện đã được mã hóa |
| Thiết kế kiểm thử | Xác định phạm vi, mức kiểm thử, dữ liệu và kỳ vọng | Thiết kế test ở mức mã/thành phần, hỗ trợ khả năng kiểm thử | Cung cấp nơi thực thi các kiểm tra được cấu hình |
| Chuẩn bị | Xác định môi trường, dữ liệu và cấu hình cần thiết | Cung cấp build, migration, cấu hình và cách khởi tạo dịch vụ | Tự động dựng môi trường/job và nạp cấu hình được cấp |
| Thực thi | Chạy kiểm thử phù hợp, kiểm tra kết quả và tình huống thăm dò | Chạy test của phần mã, điều tra thất bại | Thực thi pipeline theo trigger và lưu trạng thái |
| Phân tích lỗi | Cung cấp bước tái hiện, kỳ vọng và bằng chứng | Phân tích nguyên nhân trong mã hoặc tích hợp | Cung cấp log, báo cáo, artifact và thông tin job |
| Sửa và xác nhận | Kiểm tra lại lỗi và chạy hồi quy theo rủi ro | Sửa nguyên nhân, thêm hoặc cập nhật test | Chạy lại các bước đã cấu hình trên revision mới |
| Bảo trì | Rà soát độ phù hợp và độ tin cậy của test suite | Bảo trì test mã, công cụ và khả năng quan sát | Bảo trì pipeline, runner, dependency và lưu trữ artifact |

Luồng phối hợp có thể hình dung như sau:

~~~mermaid
flowchart TD
    A["Thống nhất yêu cầu và rủi ro"] --> B["Thiết kế kiểm thử và cách triển khai"]
    B --> C["Lập trình viên phát triển mã và test"]
    B --> D["Người kiểm thử chuẩn bị môi trường, dữ liệu và kịch bản"]
    C --> E["CI build và chạy các bước kiểm tra"]
    D --> F["Kiểm thử thủ công / thăm dò khi cần"]
    E --> G["Đánh giá kết quả và bằng chứng"]
    F --> G
    G --> H{"Có thất bại cần xử lý?"}
    H -->|Có| I["Phân loại: sản phẩm, môi trường, dữ liệu hay test"]
    I --> J["Sửa nguyên nhân và cập nhật kiểm thử"]
    J --> E
    H -->|Không| K["Xem xét rủi ro còn lại và quyết định bước tiếp theo"]
~~~

Sơ đồ thể hiện vòng lặp phối hợp, không phải quy trình bắt buộc phải chạy tuần tự trong mọi dự án. Nhiều hoạt động có thể diễn ra song song; nhóm cần thống nhất điểm bàn giao và bằng chứng cần lưu.

## Ví dụ thực tế: kiểm tra chức năng áp dụng mã giảm giá

Giả sử nhóm bổ sung chức năng áp dụng mã giảm giá cho đơn hàng. Mã chỉ hợp lệ khi còn hạn, đạt giá trị đơn tối thiểu, đúng nhóm khách hàng và chưa vượt giới hạn sử dụng.

**Người kiểm thử** làm rõ các quy tắc và trường hợp biên: mã hết hạn, đơn thấp hơn ngưỡng một đơn vị, mã đã hết lượt, khách hàng không thuộc nhóm áp dụng, hai mã cùng được gửi và yêu cầu áp dụng lặp lại. Người kiểm thử chuẩn bị tài khoản và dữ liệu đơn hàng riêng cho từng tình huống, ghi lại kết quả mong đợi, rồi chọn trường hợp phù hợp để kiểm thử giao diện và tích hợp.

**Lập trình viên** triển khai việc xác thực mã và tính lại tổng tiền. Họ viết kiểm thử đơn vị cho quy tắc ngày hết hạn, ngưỡng đơn hàng và giới hạn sử dụng; viết kiểm thử tích hợp để xác nhận dữ liệu đơn hàng và dịch vụ khuyến mãi phối hợp đúng. Khi phát hiện hai yêu cầu đồng thời có thể dùng vượt giới hạn, lập trình viên điều chỉnh xử lý giao dịch và bổ sung test cho tình huống cạnh tranh.

**CI** xây dựng revision mới, chạy kiểm tra tĩnh, kiểm thử đơn vị và kiểm thử tích hợp đã cấu hình. Job chuẩn bị dữ liệu khuyến mãi trong môi trường kiểm thử, lưu báo cáo và log. Nếu một test thất bại, CI chỉ ra test và revision liên quan để nhóm điều tra. Người kiểm thử xác định phạm vi hành vi bị ảnh hưởng; lập trình viên phân tích nguyên nhân và sửa mã.

Sau khi sửa, nhóm chạy lại test tái hiện lỗi và các kiểm thử hồi quy cho tính tiền, thanh toán và lịch sử đơn hàng. Nếu pipeline đạt nhưng nhóm chưa kiểm tra tình huống cạnh tranh hoặc hành vi trên giao diện, nhóm vẫn cần đánh giá phần rủi ro đó trước khi kết luận phạm vi kiểm thử đã đầy đủ.

Ví dụ này cho thấy mỗi vai trò tạo ra một loại bằng chứng khác nhau: người kiểm thử cung cấp bằng chứng về hành vi theo yêu cầu; lập trình viên cung cấp bằng chứng ở mức mã và thành phần; CI cung cấp bằng chứng rằng các bước đã cấu hình được thực thi trên một revision cụ thể.

## Phân tích thất bại và quản lý defect

Khi một kiểm thử thất bại, nhóm nên phân loại nguyên nhân trước khi quyết định sửa gì. Một cách phân loại thực tế gồm:

| Nhóm nguyên nhân | Dấu hiệu thường gặp | Hướng xử lý |
|---|---|---|
| Lỗi sản phẩm | Kết quả thực tế khác yêu cầu và có thể tái hiện trong điều kiện xác định | Tạo defect, xác định mức ảnh hưởng, sửa mã và bổ sung kiểm thử |
| Lỗi môi trường hoặc hạ tầng | Dịch vụ không sẵn sàng, runner hết tài nguyên, kết nối hoặc dependency gặp sự cố | Khôi phục môi trường, ghi nhận ảnh hưởng và chạy lại khi điều kiện đã ổn định |
| Lỗi dữ liệu hoặc cấu hình | Thiếu bản ghi, sai quyền, cờ tính năng hoặc biến cấu hình không đúng | Sửa bước chuẩn bị, tạo dữ liệu tái lập và ghi rõ cấu hình sử dụng |
| Lỗi test | Kỳ vọng lỗi thời, selector không còn đúng, đồng bộ thời gian không phù hợp hoặc test phụ thuộc thứ tự | Sửa test, làm rõ kỳ vọng và kiểm tra độ ổn định |
| Chưa đủ thông tin | Không có log, revision hoặc trạng thái ban đầu để tái hiện | Thu thập thêm bằng chứng trước khi kết luận |

Một defect tốt giúp người nhận bắt đầu điều tra ngay. Tiêu đề nên mô tả hành vi quan sát được; phần nội dung cần có môi trường, revision, dữ liệu, bước tái hiện, kết quả mong đợi, kết quả thực tế và bằng chứng. Mức độ nghiêm trọng nên phản ánh tác động đến người dùng, dữ liệu, bảo mật hoặc hoạt động kinh doanh; mức ưu tiên sửa có thể còn phụ thuộc thời điểm phát hành và nguồn lực.

Nhóm nên thống nhất vòng đời defect, ví dụ: **Mới → Đã phân loại → Đang xử lý → Chờ xác nhận → Đã đóng**. Nếu lỗi không tái hiện được hoặc không phải lỗi sản phẩm, cần ghi rõ lý do và bằng chứng để tránh đóng defect một cách mơ hồ. Nếu phát hiện lại sau khi đóng, liên kết với defect cũ để giữ lịch sử và tránh phân tán thông tin.

## Kiểm thử hồi quy và bảo trì test suite

Kiểm thử hồi quy xác nhận rằng thay đổi mới không làm hỏng hành vi đã hoạt động. Phạm vi hồi quy được chọn dựa trên:

- Thành phần và luồng nghiệp vụ bị thay đổi.
- Các thành phần phụ thuộc hoặc dùng chung dữ liệu.
- Lịch sử defect và khu vực thường xuyên phát sinh lỗi.
- Mức độ ảnh hưởng nếu hành vi bị hỏng.
- Thời gian và tài nguyên thực thi có sẵn.

Test suite cần được xem là tài sản phần mềm. Người kiểm thử và lập trình viên cùng rà soát test lỗi thời, test trùng lặp, dữ liệu dùng chung, phụ thuộc thứ tự và thời gian chạy. CI cung cấp số liệu thực thi và môi trường chạy ổn định để nhóm theo dõi sức khỏe của suite.

Một test có giá trị khi nó kiểm tra được hành vi quan trọng, có kết quả rõ ràng, có thể tái lập và giúp phát hiện thay đổi ngoài mong đợi. Tăng số lượng test mà không quan tâm đến chất lượng có thể làm pipeline chậm và tạo nhiều tín hiệu nhiễu.

## Flaky test và cách xử lý

Flaky test là kiểm thử có thể đạt hoặc thất bại giữa các lần chạy dù mã và điều kiện liên quan không thay đổi đáng kể. Hiện tượng này làm giảm niềm tin vào CI: nhóm có thể bỏ qua cảnh báo thật hoặc mất thời gian chạy lại nhiều lần.

Nguyên nhân phổ biến gồm:

- Phụ thuộc thời gian cố định, độ trễ mạng hoặc thứ tự thực thi.
- Dữ liệu dùng chung bị thay đổi bởi job khác.
- Không chờ đúng điều kiện bất đồng bộ.
- Dịch vụ phụ thuộc không ổn định hoặc môi trường thiếu tài nguyên.
- Test có trạng thái lưu lại giữa các lần chạy.
- Kỳ vọng quá nhạy với nội dung động hoặc thứ tự không được đảm bảo.

Khi phát hiện flaky test, nhóm nên giữ lại log và lịch sử lần chạy, tìm điều kiện gây dao động rồi sửa nguyên nhân. Ví dụ, thay vì chờ một khoảng thời gian cố định, test nên chờ điều kiện cụ thể với thời hạn hợp lý; thay vì dùng một tài khoản chung, mỗi job nên có dữ liệu cô lập. Nếu cần tạm thời cách ly test để bảo vệ tín hiệu của pipeline, phải ghi nhận chủ sở hữu, lý do và kế hoạch xử lý; test bị cách ly không được xem như đã đạt.

Tự động chạy lại có thể giúp xác định một thất bại có lặp lại hay không, nhưng không phải cách sửa flaky test. Báo cáo cần giữ cả lần thất bại ban đầu và kết quả chạy lại để người đọc thấy được độ không ổn định.

## Chỉ số giúp đánh giá hoạt động kiểm thử

Nhóm có thể theo dõi một số chỉ số để tìm điểm nghẽn và xu hướng:

- Tỷ lệ test đạt, thất bại, bị bỏ qua và thời lượng chạy.
- Tỷ lệ flaky test và số lần chạy lại.
- Thời gian từ lúc phát hiện đến lúc phân loại và xử lý defect.
- Số defect được phát hiện sau khi phát hành và khu vực liên quan.
- Tỷ lệ pipeline thất bại do sản phẩm, test, môi trường hoặc hạ tầng.

Không nên dùng một chỉ số đơn lẻ làm thước đo chất lượng của cá nhân hoặc nhóm. Chẳng hạn, tỷ lệ test đạt cao có thể xuất phát từ suite thiếu bao phủ; số defect thấp có thể do kiểm tra chưa đủ sâu; thời gian pipeline ngắn có thể đạt được bằng cách bỏ qua bước quan trọng. Chỉ số cần được đọc cùng bối cảnh, xu hướng và bằng chứng cụ thể.

## Những cách phối hợp dễ gây vấn đề

- **Chuyển toàn bộ trách nhiệm chất lượng cho tester:** lập trình viên ít kiểm tra mã, lỗi chỉ được phát hiện muộn và khó khoanh vùng.
- **Chỉ tin trạng thái xanh của CI:** pipeline không thể kiểm tra yêu cầu chưa được chuyển thành test hoặc bước chưa được cấu hình.
- **Báo lỗi thiếu thông tin:** người nhận phải hỏi lại môi trường, dữ liệu và bước tái hiện, làm kéo dài thời gian xử lý.
- **Thử lại đến khi đạt:** lỗi không ổn định bị che khuất và tín hiệu của pipeline mất độ tin cậy.
- **Dùng dữ liệu chung không kiểm soát:** các lần chạy ảnh hưởng lẫn nhau, khiến kết quả khó tái lập.
- **Bỏ qua bảo trì suite:** test lỗi thời, chậm hoặc trùng lặp khiến nhóm giảm niềm tin và tìm cách vô hiệu hóa chúng.
- **Sửa test chỉ để pipeline xanh:** nếu kỳ vọng bị thay đổi mà không đối chiếu yêu cầu, test có thể hợp thức hóa lỗi sản phẩm.

Để tránh các vấn đề này, nhóm cần thống nhất người sở hữu từng bước, tiêu chí thành công, cách lưu bằng chứng và quy trình xử lý thất bại. Khi có thay đổi trong yêu cầu hoặc kiến trúc, test và pipeline liên quan cũng cần được xem xét cập nhật.

## Checklist phối hợp trước khi hoàn tất một thay đổi

- [ ] Yêu cầu và tiêu chí chấp nhận đã rõ, bao gồm trường hợp biên quan trọng.
- [ ] Rủi ro và phạm vi kiểm thử đã được thống nhất.
- [ ] Mã thay đổi có kiểm thử ở các mức phù hợp.
- [ ] Môi trường, dữ liệu và cấu hình có thể tái tạo.
- [ ] Pipeline chạy trên đúng revision và thực thi các bước bắt buộc.
- [ ] Kết quả, log và artifact được lưu với thông tin truy vết.
- [ ] Mọi thất bại đã được phân loại; defect có đủ thông tin để xử lý.
- [ ] Bản sửa đã được kiểm tra lại và hồi quy theo phạm vi ảnh hưởng.
- [ ] Flaky test hoặc test bị cách ly có chủ sở hữu và kế hoạch xử lý.
- [ ] Nhóm đã xem xét rủi ro còn lại trước khi quyết định bước tiếp theo.

## Kết luận

Người kiểm thử chịu trách nhiệm làm rõ rủi ro, thiết kế và đánh giá kiểm thử bằng bằng chứng. Lập trình viên chịu trách nhiệm xây dựng phần mềm có thể kiểm tra, xác minh phần mã mình thay đổi và xử lý nguyên nhân lỗi. CI thực thi quy trình tự động một cách nhất quán, đồng thời lưu kết quả để nhóm truy vết. Khi ba vai trò phối hợp từ sớm và cùng duy trì môi trường, dữ liệu, test suite và pipeline, hoạt động kiểm thử trở nên có thể lặp lại, dễ phân tích và đáng tin cậy hơn.
