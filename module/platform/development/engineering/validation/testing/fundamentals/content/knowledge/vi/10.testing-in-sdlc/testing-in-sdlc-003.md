# Kiểm thử trong phát triển lặp và gia tăng

Trong một dự án phát triển theo cách lặp và gia tăng, nhóm không chờ đến khi toàn bộ sản phẩm hoàn thành mới bắt đầu kiểm thử. Nhóm xây dựng một phần chức năng có giá trị, kiểm tra phần đó, tích hợp với những phần đã có, nhận phản hồi rồi dùng kết quả để điều chỉnh vòng tiếp theo. Mỗi lần phát triển tạo thêm bằng chứng về chất lượng và làm rõ những rủi ro còn lại.

Cách làm này giúp phát hiện vấn đề sớm, giảm chi phí sửa đổi và đưa sản phẩm đến gần nhu cầu thực tế qua từng vòng. Tuy nhiên, nó đòi hỏi nhóm duy trì kiểm thử hồi quy, quản lý thay đổi, chuẩn bị môi trường và dữ liệu có thể tái sử dụng, đồng thời phối hợp chặt chẽ giữa nghiệp vụ, phát triển và kiểm thử. Nếu chỉ kiểm tra phần mới mà bỏ qua tác động lên phần cũ, mỗi increment có thể làm sản phẩm kém ổn định hơn.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách tổ chức các hoạt động đó trong SDLC khi sản phẩm được phát triển qua nhiều vòng lặp và increment.

Sau bài học, người học có thể:

- Phân biệt phát triển lặp (iterative) với phát triển gia tăng (incremental) và giải thích cách chúng kết hợp trong một SDLC hiện đại.
- Tổ chức hoạt động kiểm thử xuyên suốt mỗi vòng, từ làm rõ yêu cầu đến đánh giá kết quả và phản hồi.
- Xác định tiêu chí sẵn sàng (Definition of Ready) và hoàn thành (Definition of Done) có xét đến kiểm thử.
- Phân bổ kiểm thử tĩnh, kiểm thử động, các cấp độ và loại kiểm thử vào thời điểm phù hợp.
- Thiết kế kiểm thử hồi quy và chọn phạm vi dựa trên tác động thay đổi và rủi ro.
- Hiểu vai trò của tích hợp liên tục, pipeline và tự động hóa trong việc cung cấp phản hồi nhanh.
- Chuẩn bị dữ liệu, môi trường và testware có thể tái sử dụng giữa các vòng.
- Theo dõi chất lượng, ghi nhận defect và sử dụng phản hồi để cải thiện vòng tiếp theo.

## 1. Phát triển lặp và phát triển gia tăng là gì?

Hai khái niệm thường xuất hiện cùng nhau nhưng nhấn mạnh hai khía cạnh khác nhau của quá trình phát triển.

- **Phát triển lặp (iterative development):** nhóm lặp lại chu trình hiểu vấn đề, thiết kế, xây dựng, kiểm tra và đánh giá. Qua mỗi vòng, nhóm có thể điều chỉnh hoặc hoàn thiện giải pháp dựa trên phản hồi và hiểu biết mới.
- **Phát triển gia tăng (incremental development):** sản phẩm được xây dựng và bàn giao qua các phần bổ sung có giá trị. Mỗi increment mở rộng khả năng của sản phẩm và tích hợp với những phần đã có.

Một vòng lặp có thể cải thiện một phần đã xây dựng mà không thêm chức năng mới. Một increment có thể bổ sung chức năng mới dựa trên kiến trúc và nền tảng đã có. Trong thực tế, nhiều nhóm kết hợp cả hai: mỗi vòng phát triển thêm khả năng và đồng thời điều chỉnh những gì đã làm.

Ví dụ với nền tảng đăng ký khóa học:

| Vòng | Increment được bổ sung | Hoạt động lặp và hoàn thiện |
| --- | --- | --- |
| 1 | Xem danh sách khóa học. | Thử nghiệm với người dùng, điều chỉnh cách lọc và trình bày thông tin. |
| 2 | Xem chi tiết và điều kiện tiên quyết. | Làm rõ thuật ngữ, cải thiện thông báo khi thiếu điều kiện. |
| 3 | Đăng ký và kiểm soát sức chứa. | Kiểm tra đồng thời, xử lý gửi lại và hoàn thiện quy tắc giao dịch. |
| 4 | Hủy đăng ký và thông báo. | Hoàn thiện quy trình ngoại lệ, khả năng phục hồi và trải nghiệm người dùng. |

Ở mỗi vòng, nhóm cần kiểm tra phần mới và xác nhận phần đã có vẫn hoạt động. Chẳng hạn, thêm chức năng hủy đăng ký có thể ảnh hưởng đến số chỗ còn lại, danh sách lớp, thông báo và quyền xem lịch sử. Vì vậy, kiểm thử phải bao gồm cả increment mới lẫn tác động lên sản phẩm tích lũy.

## 2. Kiểm thử là hoạt động xuyên suốt SDLC

SDLC (Software Development Life Cycle) là vòng đời phát triển phần mềm, gồm các hoạt động như phân tích nhu cầu, xác định yêu cầu, thiết kế, xây dựng, kiểm thử, triển khai, vận hành và bảo trì. Tên gọi và cách tổ chức từng giai đoạn có thể khác nhau giữa các phương pháp, nhưng kiểm thử có thể đóng góp ở mọi giai đoạn.

Kiểm thử không chỉ là thực thi chương trình để tìm failure. Nó còn bao gồm phân tích test basis, đặt câu hỏi về yêu cầu, review thiết kế, thiết kế test case, chuẩn bị dữ liệu, kiểm tra mã và cấu hình, thực thi, đánh giá kết quả và báo cáo rủi ro.

| Hoạt động SDLC | Đóng góp của kiểm thử | Ví dụ đầu ra |
| --- | --- | --- |
| Khám phá nhu cầu và yêu cầu | Làm rõ mục tiêu, thuật ngữ, quy tắc, trường hợp biên và tiêu chí chấp nhận. | Câu hỏi mở, ví dụ, tiêu chí có thể kiểm chứng. |
| Thiết kế giải pháp | Review kiến trúc, luồng dữ liệu, quyền truy cập, khả năng quan sát và khả năng kiểm thử. | Nhận xét thiết kế, rủi ro, test condition. |
| Xây dựng | Review mã, phân tích tĩnh, unit test và kiểm tra thành phần. | Kết quả review, báo cáo phân tích tĩnh, test run. |
| Tích hợp | Kiểm tra giao tiếp giữa dịch vụ, API, dữ liệu và hệ thống ngoài. | Kết quả integration test và contract test. |
| Kiểm thử hệ thống và chấp nhận | Kiểm tra luồng đầu cuối, đặc tính chất lượng và nhu cầu người dùng. | Test summary, defect, bằng chứng nghiệm thu. |
| Triển khai và vận hành | Kiểm tra cấu hình, smoke test, theo dõi chỉ số và phản hồi sau phát hành. | Kết quả kiểm tra sau triển khai, cảnh báo, dữ liệu vận hành. |
| Bảo trì và thay đổi | Phân tích tác động, kiểm thử xác nhận và hồi quy. | Ma trận tác động, test run hồi quy, cập nhật testware. |

### 2.1. Phát hiện sớm và phản hồi liên tục

“Shift left” là cách diễn đạt việc đưa các hoạt động chất lượng và kiểm thử về sớm hơn trong vòng đời. Ví dụ, review tiêu chí chấp nhận trước khi lập trình có thể phát hiện mâu thuẫn; kiểm tra đơn vị ngay khi viết mã có thể phát hiện lỗi logic trước khi tích hợp.

“Shift right” nhấn mạnh việc tiếp tục đánh giá hành vi và chất lượng sau khi phần mềm được triển khai, thông qua giám sát, telemetry, thử nghiệm có kiểm soát và phản hồi người dùng. Hoạt động này bổ sung bằng chứng về bối cảnh thực tế mà môi trường kiểm thử trước phát hành khó mô phỏng đầy đủ.

Hai hướng này bổ sung cho nhau. Kiểm tra sớm không thay thế quan sát sau triển khai; giám sát production cũng không thay thế kiểm thử trước phát hành. Với hệ thống đang hoạt động, mọi thử nghiệm sau triển khai cần có phạm vi, quyền hạn, kiểm soát tác động và phương án dừng phù hợp.

### 2.2. Verification và validation trong mỗi vòng

Verification hỏi liệu sản phẩm công việc có đáp ứng đặc tả và tiêu chí đã thống nhất hay không. Validation hỏi liệu sản phẩm có giải quyết đúng nhu cầu và phù hợp với bối cảnh sử dụng hay không.

Trong một vòng lặp, nhóm có thể verification bằng review yêu cầu, kiểm tra thiết kế, phân tích tĩnh và kiểm thử theo tiêu chí. Nhóm có thể validation bằng prototype, demo increment, thử nghiệm chấp nhận hoặc quan sát người dùng thực hiện nhiệm vụ. Nếu chỉ làm verification, nhóm có thể xây dựng đúng một yêu cầu chưa phản ánh đúng nhu cầu. Nếu chỉ dựa vào phản hồi demo, nhóm có thể bỏ sót quy tắc, quyền truy cập hoặc đặc tính chất lượng quan trọng.

## 3. Tổ chức công việc kiểm thử trong một vòng lặp

Một vòng lặp thường có các hoạt động liên kết với nhau. Tên và thứ tự có thể thay đổi theo phương pháp, nhưng các trách nhiệm cốt lõi vẫn cần được thực hiện.

### 3.1. Lập kế hoạch và chọn phạm vi

Khi lập kế hoạch vòng lặp, nhóm thống nhất mục tiêu, increment dự kiến, rủi ro, phụ thuộc và tiêu chí hoàn thành. Người kiểm thử tham gia từ đầu để ước lượng công việc kiểm thử, xác định môi trường, dữ liệu và công cụ cần thiết.

Những câu hỏi cần trả lời:

- Increment này thay đổi hành vi hoặc dữ liệu nào?
- Yêu cầu và tiêu chí chấp nhận đã đủ rõ để thiết kế kiểm thử chưa?
- Rủi ro cao nhất là gì và bằng chứng nào cần thu thập?
- Những thành phần hiện có nào có thể bị ảnh hưởng?
- Cần kiểm thử ở cấp độ nào và loại kiểm thử nào?
- Phụ thuộc, dữ liệu, thiết bị hoặc môi trường nào có thể làm chậm việc kiểm thử?
- Phần nào nên tự động hóa và phần nào cần đánh giá thủ công?

Ước lượng không nên chỉ tính thời gian thực thi test case. Cần tính cả review, làm rõ yêu cầu, chuẩn bị dữ liệu, điều tra defect, chạy hồi quy và tổng kết.

### 3.2. Phân tích và thiết kế kiểm thử

Từ yêu cầu, user story, tiêu chí chấp nhận, thiết kế và rủi ro, nhóm xác định test condition và thiết kế test case. Những kỹ thuật như phân vùng tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử tổ hợp vẫn hữu ích trong môi trường lặp.

Ví dụ với increment “hủy đăng ký”:

- Điều kiện hợp lệ: học viên có đăng ký đang xác nhận và khóa học chưa bắt đầu.
- Điều kiện từ chối: đăng ký đã hoàn tất hoặc khóa học đã bắt đầu, theo chính sách được duyệt.
- Giá trị biên: thời điểm hủy ngay trước, đúng tại và ngay sau giờ bắt đầu.
- Trạng thái: `CONFIRMED` chuyển sang `CANCELLED`; không được hoàn tất hủy hai lần theo cách tạo tác động phụ trùng.
- Tích hợp: số chỗ được giải phóng, thông báo được tạo và giao dịch hoàn tiền được xử lý theo chính sách.

Thiết kế kiểm thử nên bao gồm kết quả mong đợi và nguồn xác định kết quả (test oracle). Nếu chính sách hoàn tiền chưa được xác nhận, hãy ghi câu hỏi mở thay vì tự suy diễn kết quả.

### 3.3. Chuẩn bị testware, dữ liệu và môi trường

Nhóm chuẩn bị test case, script, dữ liệu, tài khoản, cấu hình và công cụ quan sát trước khi thực thi. Trong phát triển lặp, việc tái sử dụng rất quan trọng: dữ liệu và môi trường cần hỗ trợ cả chức năng mới lẫn hồi quy phần đã có.

Nên chuẩn bị:

- Dữ liệu có thể tạo lại bằng fixture hoặc script có phiên bản.
- Tài khoản theo vai trò và trạng thái khác nhau.
- Môi trường gần với điều kiện mục tiêu ở những khía cạnh liên quan.
- Cấu hình và phiên bản dịch vụ phụ thuộc có thể truy vết.
- Log, metric, trace và cách thu thập bằng chứng.
- Cơ chế làm sạch, khởi tạo lại và tránh xung đột khi nhiều test chạy song song.

Không dùng dữ liệu sản xuất nhạy cảm nếu không có căn cứ và biện pháp bảo vệ phù hợp. Dữ liệu tổng hợp hoặc đã ẩn danh thường phù hợp hơn cho kiểm thử lặp lại.

### 3.4. Thực thi và đánh giá kết quả

Khi increment có thể kiểm tra, nhóm thực thi các kiểm thử ở cấp độ phù hợp. Với lỗi phát hiện được, người kiểm thử ghi lại bước tái hiện, dữ liệu, môi trường, kết quả mong đợi, kết quả thực tế và bằng chứng.

Khi có thay đổi hoặc bản sửa, nhóm thực hiện kiểm thử xác nhận (confirmation testing/retesting) để xác nhận defect đã được sửa. Sau đó thực hiện hồi quy (regression testing) trên các vùng có thể bị ảnh hưởng. Không nên chỉ chạy lại đúng test case đã Fail nếu thay đổi có thể tác động đến luồng khác.

### 3.5. Demo, phản hồi và điều chỉnh

Cuối vòng, nhóm có thể trình bày increment cho bên liên quan hoặc người dùng. Demo là cơ hội validation và thu thập phản hồi, nhưng không thay thế toàn bộ hoạt động kiểm thử. Phản hồi có thể dẫn đến:

- Làm rõ hoặc thay đổi yêu cầu.
- Điều chỉnh thứ tự ưu tiên và phạm vi increment tiếp theo.
- Bổ sung test condition hoặc test data.
- Cập nhật rủi ro và tiêu chí chấp nhận.
- Sửa kiến trúc, khả năng quan sát hoặc khả năng kiểm thử.

Mọi thay đổi cần được ghi nhận và đánh giá tác động đến testware hiện có.

## 4. Definition of Ready và Definition of Done

Trong các nhóm Agile, hai khái niệm thường được dùng để thống nhất điều kiện bắt đầu và hoàn thành công việc.

- **Definition of Ready (DoR):** tập điều kiện để một user story hoặc công việc đủ rõ và đủ điều kiện được đưa vào vòng thực hiện.
- **Definition of Done (DoD):** tập điều kiện chất lượng mà increment hoặc công việc phải đáp ứng để được xem là hoàn thành theo thỏa thuận của nhóm.

Đây là các thỏa thuận làm việc, không phải biểu mẫu bắt buộc giống nhau cho mọi tổ chức. Nhóm nên điều chỉnh theo sản phẩm, mức rủi ro và yêu cầu tuân thủ.

### 4.1. Ví dụ Definition of Ready

Một story có thể được xem là sẵn sàng khi:

- Mục tiêu người dùng và giá trị dự kiến được mô tả.
- Phạm vi và các phụ thuộc quan trọng đã được xác định.
- Thuật ngữ, quy tắc nghiệp vụ và tiêu chí chấp nhận đủ rõ.
- Có ví dụ thành công, thất bại và biên phù hợp với rủi ro.
- Dữ liệu hoặc hệ thống bên ngoài cần thiết đã được nhận diện.
- Nhóm hiểu cách kiểm chứng kết quả và có test oracle khả thi.
- Các câu hỏi chưa được giải quyết không chặn việc thực hiện hoặc đã có người phụ trách và quyết định tạm thời được ghi rõ.

DoR giúp tránh đưa một yêu cầu mơ hồ vào vòng rồi phát hiện quá muộn rằng nhóm không thống nhất kết quả mong đợi. Tuy nhiên, DoR không có nghĩa mọi chi tiết đều phải biết trước; nhóm vẫn có thể khám phá và học thêm trong vòng lặp.

### 4.2. Ví dụ Definition of Done

Một increment có thể được xem là Done khi:

- Mã nguồn đã được review theo quy tắc nhóm.
- Phân tích tĩnh và các kiểm tra chất lượng mã phù hợp đã đạt.
- Unit/component test liên quan đã chạy và có kết quả.
- Integration hoặc contract test cần thiết đã chạy.
- Tiêu chí chấp nhận của story đã được kiểm chứng.
- Kiểm thử hồi quy dựa trên tác động thay đổi đã hoàn tất.
- Defect nghiêm trọng được xử lý theo chính sách; rủi ro còn lại được ghi nhận và chấp nhận đúng thẩm quyền.
- Tài liệu, cấu hình, log và hướng dẫn vận hành cần thiết được cập nhật.
- Increment có thể tích hợp vào nhánh hoặc môi trường mục tiêu theo quy trình của nhóm.

Không phải story nào cũng cần chạy mọi loại kiểm thử. DoD có thể yêu cầu một mức kiểm thử tối thiểu chung, đồng thời bổ sung kiểm tra theo rủi ro của từng thay đổi. Ví dụ, thay đổi giao diện tĩnh có thể không cần kiểm thử tải, nhưng thay đổi cơ chế xác thực cần kiểm tra bảo mật phù hợp.

### 4.3. Tránh biến DoD thành danh sách hình thức

Một checkbox chỉ có giá trị khi có bằng chứng hoặc cách xác minh. “Đã test” quá chung chung; “đã chạy các test case liên kết với tiêu chí chấp nhận trên build X và lưu kết quả” rõ ràng hơn. DoD cần được xem lại khi sản phẩm, kiến trúc, rủi ro hoặc quy trình thay đổi.

## 5. Cấp độ kiểm thử trong phát triển lặp và gia tăng

Các cấp độ kiểm thử thường được phân bổ theo ranh giới thành phần và mức tích hợp. Không nên đợi đến cuối dự án mới chạy tất cả cấp độ.

| Cấp độ | Thời điểm và mục tiêu trong chu kỳ lặp | Ví dụ |
| --- | --- | --- |
| **Unit/component** | Thực hiện thường xuyên khi phát triển logic hoặc thành phần nhỏ. | Kiểm tra quy tắc xác định điều kiện tiên quyết hoặc tính số chỗ. |
| **Integration** | Chạy khi các thành phần hoặc dịch vụ được kết nối, và mỗi khi hợp đồng thay đổi. | Kiểm tra dịch vụ đăng ký ghi dữ liệu đúng và phối hợp với hàng đợi thông báo. |
| **System** | Chạy trên increment đã tích hợp để xác nhận luồng và đặc tính toàn hệ thống. | Kiểm tra học viên xem khóa học, đăng ký, hủy và xem trạng thái. |
| **Acceptance** | Thực hiện cùng bên nghiệp vụ hoặc người dùng khi increment đủ khả năng đánh giá mục tiêu. | Nhân viên đào tạo xác nhận quy trình đăng ký đáp ứng công việc thực tế. |
| **System integration** | Khi sản phẩm tích hợp với hệ thống ngoài hoặc hệ thống khác. | Kiểm tra giao tiếp với cổng thanh toán hoặc dịch vụ định danh. |

Tên cấp độ và cách phân chia có thể khác nhau theo tổ chức. Điều quan trọng là xác định rõ phạm vi, đối tượng và mục tiêu kiểm thử.

### 5.1. Kiểm tra sớm ở cấp thành phần

Unit test và component test thường chạy nhanh, dễ cô lập và phù hợp để kiểm tra logic. Chúng giúp phản hồi sớm khi có lỗi tính toán hoặc điều kiện. Tuy nhiên, chúng không thể chứng minh tích hợp, cấu hình, trải nghiệm người dùng hoặc hành vi toàn hệ thống đều đúng.

### 5.2. Tích hợp liên tục và kiểm thử tích hợp

Trong phát triển lặp, mã thường xuyên được tích hợp vào nhánh chung. Khi một thay đổi được tích hợp, pipeline có thể tự động biên dịch, chạy phân tích tĩnh, unit test, component test, contract test và một tập smoke/integration test.

Kiểm thử tích hợp nên tập trung vào hợp đồng và ranh giới: định dạng dữ liệu, xác thực, xử lý lỗi, timeout, retry, tính nhất quán và hành vi khi phụ thuộc không sẵn sàng. Mô phỏng (mock/stub) có ích để cô lập thành phần, nhưng không thay thế hoàn toàn việc kiểm tra với hệ thống thật hoặc môi trường tích hợp đại diện.

### 5.3. Kiểm thử hệ thống và chấp nhận theo increment

Khi một increment đủ hoàn chỉnh, nhóm kiểm tra luồng từ góc nhìn hệ thống và người dùng. Không cần chờ toàn bộ sản phẩm hoàn tất mới validation; có thể dùng prototype, môi trường demo hoặc feature flag để đánh giá phần đã sẵn sàng.

Nếu một increment chưa đủ độc lập để người dùng đánh giá, nhóm có thể xác nhận nó bằng kiểm thử thành phần và tích hợp, đồng thời ghi rõ phần validation còn chờ đến khi có luồng hoàn chỉnh.

## 6. Các loại kiểm thử cần duy trì qua nhiều vòng

Phát triển lặp không làm thay đổi mục tiêu cơ bản của các loại kiểm thử, nhưng thay đổi tần suất, phạm vi và thời điểm thực hiện.

- **Kiểm thử chức năng:** kiểm tra hành vi và quy tắc của increment mới, đồng thời bảo đảm luồng cũ không bị phá vỡ.
- **Kiểm thử hồi quy:** tìm tác động không mong muốn do thay đổi mã, dữ liệu, cấu hình hoặc phụ thuộc.
- **Kiểm thử xác nhận:** kiểm tra defect cụ thể đã được sửa.
- **Kiểm thử ngoài chức năng:** đánh giá hiệu năng, bảo mật, độ tin cậy, khả năng sử dụng, tương thích và các thuộc tính liên quan.
- **Kiểm thử tĩnh:** review yêu cầu, thiết kế, mã, cấu hình và tài liệu trong suốt vòng đời.
- **Kiểm thử thăm dò:** tìm hiểu hành vi mới, giả định chưa được ghi và tình huống bất ngờ.
- **Kiểm thử chấp nhận:** xác nhận increment hoặc sản phẩm đáp ứng nhu cầu và tiêu chí của bên nghiệm thu.

### 6.1. Không dồn kiểm thử ngoài chức năng về cuối

Một số vấn đề ngoài chức năng chỉ lộ ra khi hệ thống có đủ dữ liệu hoặc tải. Dù vậy, nhóm có thể kiểm tra sớm các yếu tố nền:

- Bảo mật: review mô hình quyền, xác thực, quản lý bí mật và kiểm tra đầu vào từ lúc thiết kế.
- Hiệu năng: đo truy vấn, độ trễ dịch vụ và mức tiêu thụ tài nguyên ngay khi thành phần quan trọng được xây dựng.
- Độ tin cậy: kiểm tra retry, timeout, phục hồi và tính nhất quán khi tích hợp.
- Khả năng sử dụng: thử nghiệm prototype và luồng increment với người dùng mục tiêu.
- Tương thích: xác định ma trận trình duyệt, thiết bị và API cần hỗ trợ trước khi mở rộng phạm vi.

Kiểm thử tải toàn hệ thống có thể cần một môi trường và dữ liệu đại diện hơn, nhưng các phép đo thành phần và kiểm tra kiến trúc nên bắt đầu sớm để tránh phát hiện quá muộn một giới hạn nền tảng.

## 7. Kiểm thử hồi quy khi sản phẩm tăng trưởng

Mỗi increment làm tăng khả năng sản phẩm và cũng có thể làm tăng diện tích cần bảo vệ. Kiểm thử hồi quy nhằm tìm lỗi phát sinh trong những phần đã hoạt động do thay đổi mới.

Ví dụ, thêm thao tác hủy đăng ký có thể ảnh hưởng:

- Số chỗ còn lại của khóa học.
- Danh sách học viên và báo cáo của nhân viên đào tạo.
- Quy tắc chống đăng ký trùng.
- Quyền xem và lịch sử đăng ký.
- Thông báo, hoàn tiền và tích hợp liên quan.
- Các chỉ số hiệu năng của luồng đăng ký.

Chạy toàn bộ test suite sau mỗi thay đổi có thể tốn thời gian. Không chạy hồi quy đủ mức lại làm tăng rủi ro. Nhóm cần chọn phạm vi theo tác động và rủi ro.

### 7.1. Phân tích tác động thay đổi

Trước khi chọn test hồi quy, xác định:

1. Thành phần, API, dữ liệu và cấu hình nào thay đổi?
2. Thành phần nào phụ thuộc trực tiếp hoặc gián tiếp vào phần đó?
3. Luồng nghiệp vụ nào sử dụng các thành phần liên quan?
4. Rủi ro nào tăng lên, đặc biệt là bảo mật, dữ liệu, giao dịch và tích hợp?
5. Những defect cũ nào có khả năng tái xuất hiện?
6. Có kiểm tra tự động đáng tin cậy nào bao phủ các đường đi đó không?

Ma trận truy vết, đồ thị phụ thuộc, lịch sử defect và hiểu biết kiến trúc giúp xác định phạm vi. Nếu không rõ tác động, hãy mở rộng kiểm thử hoặc bổ sung review chuyên môn.

### 7.2. Các lớp hồi quy

Một chiến lược thường dùng là chia bộ hồi quy theo thời gian và mức rủi ro:

| Nhóm | Phạm vi | Khi chạy |
| --- | --- | --- |
| Smoke test | Kiểm tra nhanh các luồng và điều kiện cơ bản để biết build có đủ ổn định cho kiểm thử tiếp không. | Sau build hoặc triển khai. |
| Hồi quy nhanh | Các test tự động quan trọng, chạy nhanh, tập trung vào luồng cốt lõi và khu vực thay đổi. | Trong pipeline hoặc mỗi lần tích hợp. |
| Hồi quy mở rộng | Nhiều luồng, tích hợp và tổ hợp dữ liệu/nền tảng hơn. | Theo lịch, trước mốc phát hành hoặc khi rủi ro yêu cầu. |
| Hồi quy toàn diện | Bộ kiểm thử lớn nhất trong phạm vi sản phẩm, có thể gồm kiểm tra ngoài chức năng. | Trước phát hành lớn hoặc theo chiến lược định kỳ. |

Đây là cách phân nhóm tham khảo. Tổ chức có thể dùng tên và lịch chạy khác. Cần theo dõi thời gian pipeline, độ tin cậy test và giá trị phát hiện lỗi để điều chỉnh.

### 7.3. Hồi quy không chỉ là chạy lại test cũ

Khi yêu cầu thay đổi, test cũ có thể không còn đúng. Nhóm phải cập nhật test basis và test oracle trước khi kết luận. Một test case cũ Pass theo chính sách cũ không chứng minh hệ thống đáp ứng chính sách mới.

## 8. Tích hợp liên tục và pipeline kiểm thử

Tích hợp liên tục (Continuous Integration – CI) là thực hành tích hợp thay đổi thường xuyên vào nhánh chung và xác minh chúng bằng các bước tự động. Pipeline là chuỗi công việc tự động hoặc bán tự động được kích hoạt khi có thay đổi hoặc theo lịch.

Một pipeline điển hình có thể gồm:

```text
Commit / Pull Request
        |
        v
Build và kiểm tra phụ thuộc
        |
        v
Phân tích tĩnh / kiểm tra định dạng
        |
        v
Unit và component tests
        |
        v
Contract / integration tests
        |
        v
Đóng gói và triển khai môi trường kiểm thử
        |
        v
Smoke / API / system regression phù hợp
        |
        v
Báo cáo kết quả và quyết định tiếp tục
```

Pipeline cụ thể phụ thuộc kiến trúc, công cụ và thời gian phản hồi mong muốn. Không phải mọi test đều cần chạy trong mỗi pull request; các kiểm tra chậm hoặc cần môi trường đặc biệt có thể chạy theo lịch hoặc trước mốc phát hành. Tuy nhiên, điều kiện bỏ qua cần được ghi rõ và có cách kiểm soát.

### 8.1. Phản hồi nhanh và đáng tin cậy

Pipeline hữu ích khi cung cấp phản hồi đủ nhanh để người tạo thay đổi còn nhớ bối cảnh. Test chạy lâu, phụ thuộc dữ liệu dùng chung hoặc thất bại ngẫu nhiên có thể làm giảm niềm tin và khiến nhóm bỏ qua cảnh báo.

Để tăng độ tin cậy:

- Giữ unit test độc lập và nhanh.
- Dùng dữ liệu riêng cho mỗi test run hoặc cơ chế cô lập phù hợp.
- Làm rõ phụ thuộc và khởi tạo môi trường có thể tái lập.
- Tránh phụ thuộc thứ tự thực thi nếu không có lý do.
- Lưu log và báo cáo lỗi đủ để chẩn đoán.
- Theo dõi flaky test và sửa nguyên nhân gốc.
- Đặt cổng chất lượng theo mức rủi ro, không chỉ theo số lượng test Pass.

### 8.2. Test pyramid và lựa chọn tầng tự động hóa

Test pyramid là mô hình định hướng phân bổ kiểm thử tự động: thường có nhiều kiểm tra nhỏ ở tầng unit, ít hơn ở tầng service/integration và một số lượng chọn lọc ở tầng UI/end-to-end. Mục tiêu là phản hồi nhanh và giảm chi phí bảo trì.

```text
             /\
            /UI\          Ít hơn, thường chậm và dễ phụ thuộc môi trường
           /----\
          / API  \        Số lượng vừa phải, kiểm tra hợp đồng và tích hợp
         /--------\
        /  Unit    \      Nhiều kiểm tra nhỏ, nhanh và cô lập
       /------------\
```

Đây là định hướng, không phải tỷ lệ cứng. Một sản phẩm có nhiều quy tắc giao diện phức tạp có thể cần nhiều UI test hơn; hệ thống tích hợp nhiều dịch vụ có thể cần nhiều contract và integration test. Hãy đánh giá chi phí, độ ổn định, mức bao phủ rủi ro và tốc độ phản hồi thay vì chạy theo hình dạng kim tự tháp.

### 8.3. Kiểm soát kết quả pipeline

Khi pipeline thất bại, nhóm cần xác định đó là lỗi sản phẩm, lỗi test, lỗi môi trường hay lỗi hạ tầng. Không nên bỏ qua toàn bộ pipeline chỉ vì một test không ổn định. Nếu có ngoại lệ tạm thời, cần ghi lý do, người chấp thuận, rủi ro và thời hạn khắc phục.

## 9. Kiểm thử thủ công và tự động qua các vòng lặp

Tự động hóa có thể tạo phản hồi lặp lại nhanh, còn kiểm thử thủ công giúp con người khám phá và đánh giá các khía cạnh cần phán đoán. Hai cách thực hiện bổ sung cho nhau.

| Công việc | Cách thực hiện thường phù hợp | Lý do |
| --- | --- | --- |
| Kiểm tra quy tắc tính toán ổn định | Tự động ở unit/service | Chạy nhanh, lặp lại và dễ so sánh. |
| Kiểm tra hợp đồng API | Tự động | Phù hợp với kiểm tra cấu trúc và quy tắc dữ liệu. |
| Kiểm thử hồi quy luồng cốt lõi | Tự động kết hợp kiểm tra thủ công chọn lọc | Giảm thao tác lặp nhưng vẫn cần đánh giá trải nghiệm. |
| Khám phá increment mới | Thủ công có định hướng, exploratory testing | Người kiểm thử có thể đặt câu hỏi mới dựa trên quan sát. |
| Đánh giá khả năng sử dụng | Có người dùng hoặc chuyên gia tham gia | Cần hiểu mục tiêu và phản ứng trong bối cảnh. |
| Kiểm thử hiệu năng tải lớn | Công cụ tự động tạo tải và phân tích số đo | Cần tải có kiểm soát, lặp lại và đo lường. |
| Đánh giá bảo mật | Kết hợp phân tích tự động và kiểm tra chuyên môn | Công cụ tìm được một số vấn đề; chuyên gia cần đánh giá logic và bối cảnh. |

Không nên tự động hóa chỉ vì một test có thể được viết bằng code. Hãy cân nhắc tần suất chạy, độ ổn định, oracle, chi phí bảo trì và hậu quả nếu không phát hiện lỗi. Khi yêu cầu còn thay đổi mạnh, kiểm thử thăm dò có thể mang lại thông tin tốt hơn một bộ UI test dễ gãy.

## 10. Quản lý yêu cầu thay đổi và testware

Trong phát triển lặp, thay đổi là điều thường xuyên. Thay đổi có thể đến từ phản hồi người dùng, khám phá kỹ thuật, defect, điều kiện thị trường hoặc rủi ro mới.

Khi yêu cầu thay đổi, nhóm cần:

1. Ghi nhận nội dung và lý do thay đổi.
2. Xác định yêu cầu, quy tắc, API, dữ liệu và luồng bị ảnh hưởng.
3. Đánh giá tác động lên test case, test data, oracle và tự động hóa.
4. Cập nhật tiêu chí chấp nhận và ví dụ liên quan.
5. Xác định test hồi quy cần chạy và rủi ro còn lại.
6. Giữ lịch sử phiên bản để hiểu kết quả kiểm thử trước đây dựa trên cơ sở nào.

### 10.1. Truy vết giữa yêu cầu và kiểm thử

Ma trận truy vết giúp kết nối user story, tiêu chí, test case, defect và test run. Ví dụ:

| User story / yêu cầu | Tiêu chí | Test case | Loại / cấp độ | Kết quả gần nhất |
| --- | --- | --- | --- | --- |
| Đăng ký khóa học | Đủ điều kiện và còn chỗ thì xác nhận một lượt đăng ký. | TC-ENR-VALID | Chức năng / system | Pass trên build được ghi nhận |
| Không đăng ký trùng | Gửi lại không tạo bản ghi thứ hai. | TC-ENR-IDEMPOTENT | Chức năng / integration | Pass hoặc liên kết defect |
| Không vượt sức chứa | Hai người tranh chỗ cuối chỉ có tối đa một người được xác nhận. | TC-ENR-CONCURRENT | Độ tin cậy / system | Cần bằng chứng trạng thái dữ liệu |
| Bảo vệ dữ liệu | Học viên không xem được hồ sơ của người khác. | TC-ENR-AUTHZ | Bảo mật / API, system | Gắn với build và cấu hình |

Tên ID và kết quả trong bảng là ví dụ minh họa. Trong dự án, kết quả cần trỏ đến test run cụ thể, không chỉ ghi trạng thái tổng quát.

### 10.2. Quản lý testware có thể tái sử dụng

Testware gồm test case, test script, dữ liệu, cấu hình, môi trường, báo cáo và bằng chứng. Để tái sử dụng qua các vòng:

- Lưu phiên bản của test case và script.
- Ghi rõ build, môi trường và cấu hình của mỗi test run.
- Tạo dữ liệu bằng script hoặc fixture có thể chạy lại.
- Làm sạch trạng thái giữa các lần chạy.
- Cập nhật test khi quy tắc thay đổi.
- Lưu defect và bài học để tạo kiểm thử hồi quy phù hợp.
- Bảo vệ dữ liệu nhạy cảm trong log và bằng chứng.

Nếu testware không được duy trì, bộ hồi quy có thể tiếp tục kiểm tra hành vi cũ hoặc cho kết quả không đáng tin cậy.

## 11. Đánh giá chất lượng và rủi ro trong mỗi vòng

Mỗi vòng nên tạo ra một bức tranh cập nhật về chất lượng, không chỉ báo cáo số lượng công việc hoàn thành.

### 11.1. Các câu hỏi đánh giá

- Increment mới đã đáp ứng tiêu chí chấp nhận chưa?
- Các luồng cũ có bị ảnh hưởng không?
- Rủi ro ưu tiên cao đã có bằng chứng phù hợp chưa?
- Defect nào mới phát hiện, đã sửa, tái mở hoặc còn tồn tại?
- Test nào chưa chạy hoặc không thể kết luận? Vì sao?
- Chất lượng ngoài chức năng có thay đổi do increment không?
- Pipeline và môi trường có ổn định để hỗ trợ vòng tiếp theo không?
- Có thay đổi nào cần phản hồi cho product owner hoặc người dùng không?

### 11.2. Chỉ số hữu ích

Nhóm có thể theo dõi:

- Tỷ lệ yêu cầu có tiêu chí chấp nhận và bằng chứng kiểm thử.
- Tình trạng test run: Pass, Fail, Blocked, Not run và Inconclusive.
- Defect theo severity, trạng thái, tuổi lỗi và khu vực phát sinh.
- Thời gian phản hồi pipeline và tỷ lệ pipeline thất bại do sản phẩm, test hoặc môi trường.
- Tỷ lệ flaky test và số lần chạy lại.
- Mức bao phủ rủi ro và những vùng chưa có bằng chứng.
- Defect lọt qua các giai đoạn và vấn đề được phát hiện sau triển khai.

Chỉ số phải đi cùng định nghĩa, mẫu số, phạm vi và bối cảnh. Ví dụ, tỷ lệ Pass tăng có thể do test quan trọng bị loại khỏi phạm vi; số defect giảm có thể do nhóm chưa ghi nhận đầy đủ. Không dùng chỉ số đơn lẻ để đánh giá hiệu suất cá nhân hoặc quyết định phát hành.

### 11.3. Quyết định cuối vòng

Sau khi xem xét bằng chứng, nhóm và người có thẩm quyền có thể:

- Chấp nhận increment để tiếp tục tích hợp.
- Yêu cầu sửa defect và chạy lại kiểm thử xác nhận/hồi quy.
- Hoãn một phần do phụ thuộc hoặc môi trường chưa sẵn sàng.
- Thay đổi thứ tự ưu tiên dựa trên rủi ro mới.
- Chấp nhận rủi ro tồn dư theo quy trình và ghi rõ người chịu trách nhiệm.

Người kiểm thử cung cấp bằng chứng và khuyến nghị; quyết định chấp nhận rủi ro sản phẩm thuộc vai trò có thẩm quyền theo tổ chức.

## 12. Ví dụ xuyên suốt: bốn increment của chức năng đăng ký

Giả sử nhóm xây dựng luồng đăng ký khóa học trong bốn increment. Mục tiêu là cung cấp giá trị sớm nhưng vẫn giữ chất lượng tích lũy.

### Increment 1: xem danh sách khóa học

**Phạm vi:** hiển thị khóa học, tìm kiếm và lọc theo kỳ học.

**Kiểm thử cần làm:**

- Review yêu cầu về trường thông tin và quy tắc lọc.
- Unit test cho logic lọc và sắp xếp.
- Component/API test cho dữ liệu trả về.
- System test cho luồng tìm kiếm cơ bản.
- Kiểm tra khả năng sử dụng và tương thích trên nền tảng được hỗ trợ.

**Đầu ra:** tiêu chí đã xác nhận, test case, kết quả thực thi và phản hồi người dùng về cách tìm khóa học.

### Increment 2: xem điều kiện tiên quyết

**Phạm vi:** hiển thị điều kiện học tập và xác định học viên đã đủ điều kiện hay chưa.

**Kiểm thử cần làm:**

- Kiểm tra phân vùng trạng thái học phần và các trường hợp biên.
- Integration test với dịch vụ hồ sơ học tập.
- Kiểm tra quyền xem dữ liệu học tập.
- Hồi quy tìm kiếm và hiển thị danh sách từ increment 1.
- Xác nhận nội dung giải thích khi học viên chưa đủ điều kiện.

**Rủi ro cần chú ý:** dữ liệu học tập chậm cập nhật hoặc trạng thái hoàn thành không nhất quán.

### Increment 3: đăng ký và kiểm soát sức chứa

**Phạm vi:** tạo đăng ký, chống trùng và bảo đảm không vượt sức chứa.

**Kiểm thử cần làm:**

- Unit test cho quy tắc điều kiện.
- Integration test cho giao dịch lưu đăng ký và cập nhật số chỗ.
- Kiểm thử đồng thời cho trường hợp tranh chỗ cuối.
- Kiểm thử gửi lại sau timeout để kiểm tra idempotency.
- Kiểm thử hồi quy tìm kiếm, xem điều kiện và quyền truy cập.
- Đo hiệu năng luồng đăng ký ở tải đại diện.

**Rủi ro cần chú ý:** dữ liệu vượt sức chứa, bản ghi trùng hoặc cập nhật số chỗ không nhất quán.

### Increment 4: hủy đăng ký và thông báo

**Phạm vi:** hủy lượt đăng ký, giải phóng chỗ và thông báo kết quả.

**Kiểm thử cần làm:**

- Kiểm tra chuyển trạng thái và ranh giới thời gian hủy.
- Integration test với hàng đợi thông báo và dịch vụ liên quan.
- Kiểm tra lỗi phụ thuộc, retry và không tạo tác động phụ trùng.
- Hồi quy luồng đăng ký, sức chứa, lịch sử và phân quyền.
- Validation với người dùng về thông báo và khả năng hiểu trạng thái.

**Rủi ro cần chú ý:** hủy trùng, giải phóng chỗ sai, thông báo sai người nhận hoặc giao dịch phụ thất bại.

### Bức tranh kiểm thử tích lũy

Sau mỗi increment, bộ kiểm thử mở rộng:

| Thời điểm | Kiểm thử mới | Kiểm thử hồi quy cần duy trì |
| --- | --- | --- |
| Sau increment 1 | Danh sách, tìm kiếm, lọc và hiển thị. | Các kiểm tra nền tảng của ứng dụng. |
| Sau increment 2 | Tiên quyết, tích hợp hồ sơ và phân quyền. | Danh sách, tìm kiếm, lọc và luồng nền. |
| Sau increment 3 | Đăng ký, sức chứa, đồng thời, gửi lại và hiệu năng. | Tất cả luồng của increment 1 và 2 có liên quan. |
| Sau increment 4 | Hủy, thông báo, retry và chuyển trạng thái. | Đăng ký, số chỗ, phân quyền, lịch sử và các luồng trước đó. |

Ví dụ cho thấy sản phẩm tăng khả năng qua từng bước, còn kiểm thử hồi quy bảo vệ hành vi đã có. Nhóm có thể tự động hóa các kiểm tra ổn định ở tầng unit/API và giữ kiểm thử thủ công cho khám phá, demo và đánh giá trải nghiệm.

## 13. Vai trò và phối hợp trong nhóm

Phát triển lặp hiệu quả khi trách nhiệm chất lượng được chia sẻ. Người kiểm thử không phải người duy nhất chịu trách nhiệm về chất lượng; người phát triển, chủ sở hữu sản phẩm, vận hành và người dùng đều cung cấp thông tin hoặc bằng chứng cần thiết.

| Vai trò | Đóng góp thường gặp |
| --- | --- |
| Product Owner / đại diện nghiệp vụ | Làm rõ mục tiêu, ưu tiên, quy tắc và chấp nhận kết quả nghiệp vụ. |
| Business Analyst | Phân tích yêu cầu, thuật ngữ, ví dụ, tiêu chí và truy vết. |
| Developer | Review thiết kế/mã, viết unit/component test, sửa defect và hỗ trợ điều tra. |
| Tester / QA | Phân tích rủi ro, thiết kế kiểm thử, khám phá, thực thi, đánh giá bằng chứng và báo cáo. |
| QA lead / test lead | Hỗ trợ chiến lược, tiêu chí, phối hợp nguồn lực và theo dõi rủi ro kiểm thử. |
| DevOps / SRE | Hỗ trợ pipeline, môi trường, triển khai, quan sát và độ tin cậy vận hành. |
| Người dùng / chuyên gia miền nghiệp vụ | Xác nhận quy trình, khả năng sử dụng và mức đáp ứng nhu cầu thực tế. |

Một số vai trò có thể do cùng một người đảm nhiệm trong nhóm nhỏ. Dù tổ chức ra sao, cần chỉ rõ ai có quyền xác nhận quy tắc, ai sửa lỗi, ai duy trì môi trường và ai chấp nhận rủi ro.

## 14. Những sai lầm thường gặp

- **Để kiểm thử đến cuối vòng:** thời gian sửa lỗi và làm rõ yêu cầu bị rút ngắn, lỗi tích hợp bị phát hiện muộn.
- **Chỉ kiểm thử increment mới:** bỏ qua tác động lên chức năng và dữ liệu đã có.
- **Coi DoD là checkbox hình thức:** không có bằng chứng hoặc không phản ánh rủi ro thực tế.
- **Chỉ dựa vào UI end-to-end test:** pipeline chậm, khó chẩn đoán và dễ không ổn định.
- **Không duy trì hồi quy:** mỗi vòng có thể làm hỏng hành vi đã được xác nhận trước đó.
- **Tự động hóa thiếu chọn lọc:** test khó bảo trì, oracle không rõ hoặc giá trị chạy lặp thấp.
- **Bỏ qua test flaky:** cảnh báo mất độ tin cậy và nhóm dần bỏ qua pipeline.
- **Không cập nhật test basis:** test case tiếp tục kiểm tra quy tắc đã thay đổi.
- **Chỉ đo số lượng test hoặc defect:** che khuất chất lượng bằng chứng và rủi ro chưa kiểm chứng.
- **Không đưa phản hồi vận hành vào vòng sau:** cùng vấn đề tiếp tục xuất hiện dù có dữ liệu thực tế.

## 15. Checklist thực hành cho một vòng lặp

Trước và trong mỗi vòng, nhóm có thể dùng checklist sau:

- [ ] Mục tiêu increment, phạm vi và rủi ro đã được thống nhất.
- [ ] Yêu cầu, ví dụ và tiêu chí chấp nhận đủ rõ để kiểm chứng.
- [ ] Phụ thuộc, môi trường, dữ liệu và cách quan sát đã được xác định.
- [ ] Test condition bao gồm trường hợp thành công, thất bại và biên phù hợp.
- [ ] Kiểm thử tĩnh được thực hiện khi yêu cầu, thiết kế, mã hoặc cấu hình thay đổi.
- [ ] Unit/component và integration test phù hợp đã chạy.
- [ ] Kiểm thử hệ thống/chấp nhận được thực hiện khi increment đủ điều kiện.
- [ ] Phạm vi hồi quy được chọn dựa trên tác động thay đổi và rủi ro.
- [ ] Test tự động có kết quả đáng tin; test flaky được theo dõi và điều tra.
- [ ] Kiểm thử ngoài chức năng liên quan được xem xét từ sớm.
- [ ] Defect có bước tái hiện, dữ liệu, môi trường và bằng chứng.
- [ ] Rủi ro chưa kiểm thử và giới hạn được ghi nhận, chuyển đúng người quyết định.
- [ ] Phản hồi từ demo hoặc vận hành được đưa vào backlog và test basis.
- [ ] Kết quả, testware và thay đổi được lưu với phiên bản có thể truy vết.

## Kết luận

Trong phát triển lặp và gia tăng, mỗi vòng vừa bổ sung khả năng mới vừa kiểm tra lại nền tảng đã xây dựng. Kiểm thử cần tham gia từ lúc làm rõ yêu cầu, đi cùng thiết kế và xây dựng, xác minh ở các cấp độ phù hợp, rồi cung cấp phản hồi cho vòng tiếp theo. Definition of Ready và Definition of Done giúp nhóm thống nhất điều kiện bắt đầu và hoàn thành; CI và tự động hóa tạo phản hồi thường xuyên; kiểm thử hồi quy bảo vệ hành vi tích lũy; còn đánh giá rủi ro giúp tập trung vào nơi cần bằng chứng nhất. Khi testware, dữ liệu và kết quả được duy trì có phiên bản, nhóm có thể phát triển nhanh mà vẫn kiểm soát được chất lượng qua từng increment.
