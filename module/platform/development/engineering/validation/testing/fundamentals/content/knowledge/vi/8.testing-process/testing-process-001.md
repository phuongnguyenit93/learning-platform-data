# Tổng quan các hoạt động và đầu ra trong một quy trình kiểm thử

> **Quy trình kiểm thử** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Một quy trình kiểm thử giúp nhóm biến mục tiêu chất lượng thành công việc có thể lập kế hoạch, thực hiện, theo dõi và đánh giá. Bài học giới thiệu các hoạt động chính, đầu vào, đầu ra, cách phối hợp và ví dụ xuyên suốt từ yêu cầu đến báo cáo hoàn tất.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích quy trình kiểm thử và lý do cần tổ chức hoạt động kiểm thử thành một chuỗi công việc có liên kết.
2. Trình bày bảy nhóm hoạt động thường gặp: **lập kế hoạch, giám sát và điều khiển, phân tích, thiết kế, triển khai, thực thi và hoàn tất kiểm thử**.
3. Nhận diện đầu vào, công việc và sản phẩm đầu ra (testware) của từng hoạt động.
4. Phân biệt hoạt động kiểm thử với tài liệu hoặc công cụ được tạo ra trong quá trình đó.
5. Hiểu cách tiêu chí bắt đầu, tiêu chí kết thúc, rủi ro, mức bao phủ và số liệu hỗ trợ quyết định.
6. Áp dụng quy trình vào một tính năng thực tế, biết điều chỉnh khi yêu cầu hoặc môi trường thay đổi.
7. Giải thích vì sao quy trình kiểm thử có tính lặp, có thể diễn ra song song và cần thích ứng với vòng đời phát triển.

## 1. Vì sao cần một quy trình kiểm thử?

Hãy tưởng tượng nhóm phát triển một tính năng đặt hàng trực tuyến. Yêu cầu đã được viết, mã nguồn đã hoàn thành và bản build đã được chuyển cho QA. Người kiểm thử mở ứng dụng, thử vài trường hợp, ghi lại lỗi nhìn thấy rồi gửi một tin nhắn: “Có vẻ ổn, có thể phát hành.”

Nhóm chưa trả lời được những câu hỏi quan trọng:

- Đã kiểm tra những yêu cầu và rủi ro nào?
- Vì sao chọn các trường hợp đã chạy? Có bỏ sót luồng thanh toán, hủy đơn hay quyền truy cập không?
- Dữ liệu và môi trường có đại diện cho phiên bản sẽ phát hành không?
- Những test case nào chưa chạy, bị chặn hoặc thất bại?
- Lỗi nào đã được sửa và kiểm tra lại? Có kiểm thử hồi quy không?
- Ai quyết định rằng bằng chứng hiện có đủ để chấp nhận rủi ro còn lại?

Đây là lý do cần **quy trình kiểm thử (test process)**. Quy trình giúp nhóm:

- Xác định mục tiêu, phạm vi và mức ưu tiên dựa trên rủi ro.
- Chuyển căn cứ kiểm thử thành điều kiện, test case, dữ liệu và môi trường.
- Tổ chức thực thi có kiểm soát, ghi nhận kết quả và quản lý khiếm khuyết.
- Theo dõi tiến độ, xử lý trở ngại và điều chỉnh khi bối cảnh thay đổi.
- Tổng hợp bằng chứng để đánh giá mức hoàn thành và rủi ro còn lại.

Quy trình tốt không có nghĩa là có thật nhiều biểu mẫu. Nó có nghĩa là **đúng người thực hiện đúng hoạt động, có thông tin cần thiết và tạo ra bằng chứng đủ để đưa ra quyết định**.

## 2. Quy trình kiểm thử là gì?

**Quy trình kiểm thử** là tập hợp các hoạt động có liên quan nhằm lập kế hoạch, chuẩn bị, thực hiện, theo dõi và hoàn tất công việc kiểm thử cho một sản phẩm hoặc sản phẩm công việc.

Một mô hình tổng quát thường chia quy trình thành bảy nhóm hoạt động:

1. **Test planning — Lập kế hoạch kiểm thử**
2. **Test monitoring and control — Giám sát và điều khiển kiểm thử**
3. **Test analysis — Phân tích kiểm thử**
4. **Test design — Thiết kế kiểm thử**
5. **Test implementation — Triển khai kiểm thử**
6. **Test execution — Thực thi kiểm thử**
7. **Test completion — Hoàn tất kiểm thử**

Các nhóm hoạt động này là cách tổ chức tư duy và công việc. Chúng **không phải bảy giai đoạn cứng nhắc chỉ được thực hiện một lần theo thứ tự**. Trong dự án thực tế, nhóm có thể lặp lại, làm song song hoặc điều chỉnh mức độ chi tiết theo quy mô, rủi ro, mô hình phát triển và điều kiện tổ chức.

### 2.1. Sơ đồ tổng quan

~~~mermaid
flowchart TD
    A["Lập kế hoạch kiểm thử<br/>Mục tiêu, phạm vi, cách làm, nguồn lực"] --> B["Phân tích kiểm thử<br/>Căn cứ và điều kiện cần kiểm tra"]
    B --> C["Thiết kế kiểm thử<br/>Test case, dữ liệu, expected result"]
    C --> D["Triển khai kiểm thử<br/>Thủ tục, môi trường, bộ test sẵn sàng"]
    D --> E["Thực thi kiểm thử<br/>Chạy test, ghi kết quả, báo lỗi"]
    E --> F["Hoàn tất kiểm thử<br/>Tổng hợp, bàn giao, lưu trữ"]
    G["Giám sát và điều khiển<br/>Theo dõi, đánh giá, điều chỉnh"] -.-> A
    G -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
    E -. "Kết quả và thay đổi" .-> B
    E -. "Sửa lỗi / kiểm tra lại" .-> E
    F -. "Bài học kinh nghiệm" .-> A
~~~

**Giám sát và điều khiển** diễn ra xuyên suốt, không chỉ ở một thời điểm. Kết quả thực thi có thể làm nhóm quay lại phân tích hoặc thiết kế. Khi sửa lỗi, nhóm thực hiện retest và có thể mở rộng regression testing. Khi sản phẩm hoặc yêu cầu đổi, kế hoạch và phạm vi cần được xem xét lại.

### 2.2. Quy trình kiểm thử nằm trong vòng đời phát triển

Kiểm thử có thể bắt đầu từ khi yêu cầu và thiết kế được tạo ra, không cần chờ mã nguồn hoàn thành. Review yêu cầu, thiết kế, mô hình dữ liệu và tiêu chí chấp nhận có thể phát hiện mâu thuẫn trước khi có bản chạy.

Trong vòng đời phát triển phần mềm (SDLC), các hoạt động kiểm thử thường gắn với những công việc khác:

| Công việc phát triển | Hoạt động kiểm thử có thể phối hợp |
| --- | --- |
| Phân tích nhu cầu | Review yêu cầu, xác định rủi ro, đề xuất tiêu chí chấp nhận |
| Thiết kế kiến trúc và giao diện | Review thiết kế, phân tích tích hợp, chuẩn bị chiến lược kiểm thử |
| Lập trình | Thiết kế test, unit test, kiểm tra tĩnh, chuẩn bị dữ liệu |
| Tích hợp | Integration test, kiểm tra hợp đồng API, xử lý lỗi liên dịch vụ |
| Hoàn thiện sản phẩm | System test, regression test, acceptance test |
| Phát hành và vận hành | Kiểm tra triển khai, smoke test, theo dõi sự cố và phản hồi |

Bảng trên chỉ mô tả mối liên hệ thường gặp. Tùy quy trình của tổ chức, một số hoạt động có thể được thực hiện liên tục hoặc bởi nhiều vai trò khác nhau.

## 3. Hoạt động 1 — Lập kế hoạch kiểm thử (Test Planning)

### 3.1. Mục đích

Lập kế hoạch xác định **vì sao kiểm thử được thực hiện, kiểm thử phần nào, ưu tiên điều gì, ai tham gia, dùng cách nào và khi nào cần bằng chứng**.

Kế hoạch cần đủ rõ để người thực hiện hiểu phạm vi và phối hợp, đồng thời đủ linh hoạt để cập nhật khi có thay đổi.

### 3.2. Đầu vào thường gặp

- Mục tiêu sản phẩm, mục tiêu phát hành hoặc mục tiêu của vòng kiểm thử.
- Yêu cầu nghiệp vụ, user story, tiêu chí chấp nhận và thiết kế.
- Kiến trúc, danh sách thành phần, API và các phụ thuộc.
- Rủi ro sản phẩm và rủi ro dự án.
- Lịch phát triển, thời điểm bàn giao, nguồn lực và ngân sách.
- Kinh nghiệm từ vòng kiểm thử trước, sự cố production và thống kê khiếm khuyết.
- Quy định, tiêu chuẩn hoặc cam kết chất lượng áp dụng.

Không phải tất cả đầu vào đều luôn sẵn có. Nếu yêu cầu chưa rõ hoặc môi trường chưa xác định, kế hoạch nên ghi nhận giả định, câu hỏi mở và người phụ trách làm rõ.

### 3.3. Công việc chính

**Xác định mục tiêu và tiêu chí thành công.** Ví dụ: xác nhận luồng đặt hàng và thanh toán đáp ứng các yêu cầu đã phê duyệt; tập trung vào rủi ro thu tiền sai, tạo đơn trùng và lộ thông tin.

**Xác định phạm vi.** Ghi đối tượng, chức năng, luồng, thuộc tính chất lượng, nền tảng và tích hợp trong phạm vi. Làm rõ nội dung ngoài phạm vi, pending và conditional.

**Chọn chiến lược và phương pháp.** Xem xét cấp độ kiểm thử, loại kiểm thử, kiểm thử tĩnh/động, thủ công/tự động, kỹ thuật thiết kế test và mức độ kiểm tra theo rủi ro.

**Ước lượng và sắp xếp lịch.** Ước lượng công sức cho phân tích, thiết kế, chuẩn bị dữ liệu, môi trường, thực thi, điều tra lỗi, retest và báo cáo. Không nên chỉ tính thời gian chạy test case mà bỏ quên chuẩn bị và xử lý kết quả.

**Phân công vai trò và trách nhiệm.** Xác định ai làm rõ yêu cầu, ai thiết kế test, ai chuẩn bị môi trường, ai sửa lỗi, ai xác nhận nghiệp vụ và ai chấp nhận rủi ro phát hành.

**Xác định công cụ và hạ tầng.** Lựa chọn công cụ quản lý test, theo dõi lỗi, tự động hóa, CI/CD, quản lý dữ liệu và quan sát hệ thống khi phù hợp.

**Xác định tiêu chí bắt đầu và kết thúc.** Thống nhất điều kiện cần có để bắt đầu một hoạt động và điều kiện đánh giá mức hoàn thành. Các tiêu chí này phải phù hợp với mục tiêu và rủi ro.

### 3.4. Đầu ra của lập kế hoạch

Sản phẩm đầu ra (testware) có thể gồm:

- Test plan hoặc nội dung kế hoạch trong ticket/wiki.
- Mục tiêu, phạm vi, giả định, ràng buộc và phụ thuộc.
- Chiến lược, cách tiếp cận và ưu tiên kiểm thử.
- Lịch, ước lượng, nguồn lực và phân công.
- Tiêu chí bắt đầu, tiêu chí tạm dừng/tiếp tục và tiêu chí kết thúc.
- Rủi ro kiểm thử, phương án giảm thiểu và rủi ro còn lại dự kiến.
- Kế hoạch môi trường, dữ liệu, công cụ và báo cáo.

Không phải dự án nào cũng cần một tài liệu riêng cho từng đầu ra. Có thể gộp trong một kế hoạch hoặc lưu ở nhiều hệ thống, miễn là thông tin được quản lý và truy cập được.

### 3.5. Ví dụ

Với tính năng thanh toán, kế hoạch có thể ưu tiên:

- Giao dịch thành công và bị từ chối.
- Timeout, phản hồi trễ và yêu cầu lặp.
- Tính đúng tổng tiền, trạng thái đơn và trạng thái giao dịch.
- Phân quyền và bảo vệ thông tin thanh toán.
- Tích hợp sandbox với cổng thanh toán.
- Kiểm tra trên trình duyệt và cấu hình được hỗ trợ.

Nếu hiệu năng tải cực đại nằm ngoài mục tiêu vòng chức năng, kế hoạch phải ghi rõ và chỉ ra hoạt động riêng sẽ đánh giá rủi ro đó. Không được hiểu việc loại trừ khỏi vòng này là rủi ro đã được xử lý.

## 4. Hoạt động 2 — Giám sát và điều khiển kiểm thử (Test Monitoring and Control)

### 4.1. Mục đích

**Giám sát kiểm thử** thu thập và phân tích thông tin thực tế để biết công việc đang diễn ra thế nào so với kế hoạch. **Điều khiển kiểm thử** sử dụng thông tin đó để đưa ra hành động điều chỉnh.

Hai việc liên quan nhưng khác nhau:

- Monitoring trả lời: “Thực tế đang ở đâu so với mục tiêu và kế hoạch?”
- Control trả lời: “Cần thay đổi điều gì để đạt mục tiêu hoặc kiểm soát rủi ro?”

### 4.2. Nội dung cần theo dõi

- Tiến độ phân tích, thiết kế, chuẩn bị và thực thi.
- Số test case theo trạng thái: chưa thiết kế, sẵn sàng, đã chạy, pass, fail, blocked, chưa chạy.
- Mức bao phủ yêu cầu, điều kiện, luồng và rủi ro.
- Khiếm khuyết theo mức độ nghiêm trọng, trạng thái, tuổi lỗi và thành phần.
- Mức sẵn sàng của build, môi trường, dữ liệu và tài khoản.
- Trở ngại, phụ thuộc và thay đổi yêu cầu.
- Công sức đã dùng, công sức còn lại và lịch dự kiến.
- Rủi ro mới xuất hiện trong quá trình thực thi.

Số liệu cần được diễn giải theo phạm vi. Ví dụ “90% test case đã chạy” không có ý nghĩa đầy đủ nếu 10% chưa chạy lại chính là các trường hợp rủi ro cao nhất.

### 4.3. Công việc điều khiển

Tùy tình hình, nhóm có thể:

- Đổi thứ tự ưu tiên để kiểm tra rủi ro nghiêm trọng trước.
- Bổ sung hoặc thiết kế lại test case khi phát hiện khoảng trống.
- Phân bổ lại nhân lực hoặc thêm hỗ trợ chuyên môn.
- Yêu cầu build mới hoặc sửa cấu hình môi trường.
- Tạm dừng thực thi khi dữ liệu hoặc phiên bản không đáng tin.
- Mở rộng regression testing khi thay đổi ảnh hưởng thành phần dùng chung.
- Đề nghị làm rõ hoặc cập nhật yêu cầu.
- Điều chỉnh lịch, phạm vi hoặc tiêu chí sau khi được người có thẩm quyền thống nhất.
- Báo cáo sớm rủi ro có thể ảnh hưởng quyết định phát hành.

Điều khiển không có nghĩa tùy ý hạ tiêu chí để đạt tiến độ. Mọi thay đổi phạm vi hoặc tiêu chí cần được ghi nhận và người chịu trách nhiệm phải hiểu rủi ro phát sinh.

### 4.4. Đầu ra

- Báo cáo tiến độ và trạng thái kiểm thử.
- Dashboard hoặc số liệu theo dõi.
- Quyết định điều chỉnh ưu tiên, nguồn lực, lịch hoặc phạm vi.
- Danh sách trở ngại, hành động, người phụ trách và hạn xử lý.
- Cập nhật rủi ro, tiêu chí và kế hoạch.
- Thông báo về điều kiện cần thiết để tiếp tục hoặc tạm dừng.

### 4.5. Ví dụ đọc số liệu

Giả sử một vòng kiểm thử có 100 test case:

| Trạng thái | Số lượng |
| --- | ---: |
| Pass | 60 |
| Fail | 10 |
| Blocked | 15 |
| Not run | 15 |
| **Tổng** | **100** |

Có thể nói 70 test case đã được thực thi nếu nhóm định nghĩa executed gồm Pass và Fail. Tuy nhiên, không thể nói 70% chất lượng đã đạt. Cần xem:

- 15 test case bị blocked do môi trường hay do lỗi sản phẩm?
- 15 test case chưa chạy có chứa rủi ro thanh toán hoặc bảo mật không?
- 10 failure có bao nhiêu lỗi nghiêm trọng, có tái hiện được không?
- 60 pass có bao phủ các yêu cầu trọng yếu không?
- Có test case trùng lặp hoặc expected result chưa được xác nhận không?

Hành động có thể là khôi phục môi trường, ưu tiên chạy nhóm test rủi ro cao, phân loại failure và cập nhật dự báo hoàn thành.

## 5. Hoạt động 3 — Phân tích kiểm thử (Test Analysis)

### 5.1. Mục đích

Phân tích kiểm thử xác định **những gì cần được kiểm tra** bằng cách xem xét căn cứ kiểm thử, xác định điều kiện kiểm thử và đánh giá các khoảng trống, rủi ro.

Đây là hoạt động chuyển từ câu chữ trong yêu cầu sang những khía cạnh có thể đánh giá.

### 5.2. Đầu vào

- Yêu cầu, user story, use case và acceptance criteria.
- Thiết kế, mô hình dữ liệu, kiến trúc và hợp đồng API.
- Quy tắc nghiệp vụ, tiêu chuẩn và quy định liên quan.
- Rủi ro sản phẩm, sự cố trước đây và phản hồi vận hành.
- Phạm vi và mục tiêu đã thống nhất trong kế hoạch.

### 5.3. Công việc chính

**Đánh giá căn cứ kiểm thử.** Kiểm tra tính đầy đủ, nhất quán, rõ ràng, khả năng kiểm chứng và phiên bản của thông tin. Ghi nhận yêu cầu mơ hồ, mâu thuẫn hoặc thiếu người phê duyệt.

**Xác định đối tượng và khía cạnh cần kiểm tra.** Tách chức năng, thành phần, luồng, dữ liệu, vai trò, tích hợp và thuộc tính chất lượng.

**Xác định điều kiện kiểm thử.** Điều kiện là một khía cạnh có thể kiểm tra, ví dụ “hệ thống không ghi nhận thanh toán thành công khi cổng trả về từ chối”.

**Đánh giá và ưu tiên rủi ro.** Xem xét khả năng xảy ra và tác động của failure; ưu tiên những điều kiện có hậu quả lớn hoặc nhiều bất định.

**Xác định căn cứ và truy vết.** Liên kết điều kiện với yêu cầu, rủi ro hoặc nguồn tương ứng để biết vì sao cần kiểm tra và có thể đánh giá bao phủ.

**Trao đổi để làm rõ.** Đặt câu hỏi cho chủ sản phẩm, phân tích nghiệp vụ, phát triển, vận hành hoặc bảo mật khi căn cứ chưa đủ để xác định kết quả mong đợi.

### 5.4. Đầu ra

- Danh sách điều kiện kiểm thử.
- Danh sách yêu cầu hoặc nguồn căn cứ cần làm rõ.
- Đánh giá rủi ro và mức ưu tiên.
- Liên kết truy vết từ căn cứ đến điều kiện.
- Ghi chú về phạm vi, giả định, xung đột và khoảng trống.
- Thông tin đầu vào cho thiết kế test.

### 5.5. Ví dụ

Yêu cầu: “Khi thanh toán thành công, hệ thống xác nhận đơn hàng.”

Câu này chưa đủ rõ. Phân tích cần hỏi:

- Thành công được xác định từ phản hồi nào của cổng thanh toán?
- Nếu phản hồi đến trễ hoặc bị gửi lại thì sao?
- Đơn hàng chuyển sang trạng thái nào?
- Hệ thống có cần lưu mã giao dịch và thời điểm không?
- Điều gì xảy ra nếu cập nhật giao dịch thành công nhưng cập nhật đơn thất bại?

Sau khi được làm rõ, có thể tạo các điều kiện:

1. Phản hồi thành công hợp lệ cập nhật trạng thái giao dịch.
2. Đơn hàng chuyển sang trạng thái đã thống nhất.
3. Phản hồi trùng không tạo thêm lần thu tiền.
4. Trạng thái không bị ghi nhận thành công khi phản hồi từ chối.
5. Hệ thống xử lý nhất quán khi một bước cập nhật thất bại.

Phân tích kiểm thử không tự quyết định chính sách nghiệp vụ. Nó chỉ làm lộ câu hỏi, đưa ra rủi ro và hỗ trợ bên có thẩm quyền xác nhận căn cứ.

## 6. Hoạt động 4 — Thiết kế kiểm thử (Test Design)

### 6.1. Mục đích

Thiết kế kiểm thử xác định **cách kiểm tra** các điều kiện đã phân tích. Hoạt động này biến điều kiện kiểm thử thành test case, bộ test hoặc các thủ tục ở mức phù hợp.

### 6.2. Đầu vào

- Điều kiện kiểm thử và mức ưu tiên.
- Căn cứ kiểm thử đã được làm rõ.
- Rủi ro và mục tiêu bao phủ.
- Kiến trúc, giao diện, giới hạn hệ thống.
- Năng lực công cụ, môi trường và dữ liệu dự kiến.

### 6.3. Công việc chính

**Chọn kỹ thuật thiết kế test.** Có thể dùng phân vùng tương đương, phân tích giá trị biên, bảng quyết định, chuyển trạng thái, kiểm thử dựa trên use case, kiểm thử theo kinh nghiệm hoặc kỹ thuật phù hợp khác.

**Xác định dữ liệu và điều kiện.** Chọn dữ liệu hợp lệ, không hợp lệ, biên, vai trò, trạng thái và thứ tự sự kiện.

**Xác định kết quả mong đợi.** Kết quả cần có căn cứ rõ ràng từ yêu cầu, hợp đồng hoặc quy tắc đã thống nhất. Không nên viết expected result chỉ dựa trên cách hệ thống hiện đang hoạt động.

**Thiết kế test case và test procedure.** Mô tả mục tiêu, tiền điều kiện, dữ liệu, bước thực hiện, kết quả mong đợi và hậu điều kiện nếu cần.

**Đánh giá khả năng bao phủ và truy vết.** Đảm bảo các điều kiện và rủi ro quan trọng có test phù hợp; xác định phần chưa có test và lý do.

**Xem xét khả năng tự động hóa.** Các phép thử lặp lại, ổn định và có kết quả xác định thường có tiềm năng tự động hóa; các phép thử khám phá hoặc đánh giá trải nghiệm có thể cần con người.

### 6.4. Đầu ra

- Test case hoặc test charter.
- Bộ dữ liệu kiểm thử hoặc đặc tả dữ liệu.
- Kết quả mong đợi.
- Test procedure hoặc kịch bản kiểm thử.
- Liên kết truy vết đến điều kiện, yêu cầu và rủi ro.
- Ghi chú kỹ thuật, giả định và điểm cần làm rõ.

### 6.5. Ví dụ thiết kế test case

Giả sử yêu cầu đã xác nhận: đơn hàng từ 1.000.000 đồng trở lên được miễn phí vận chuyển; dưới ngưỡng phải trả 30.000 đồng.

| Trường | Nội dung |
| --- | --- |
| ID | SHIP-TC-02 |
| Điều kiện | Kiểm tra đơn đúng ngưỡng miễn phí vận chuyển |
| Tiền điều kiện | Quy tắc đang bật; địa chỉ thuộc khu vực áp dụng; giỏ hàng hợp lệ |
| Dữ liệu | Tổng tiền hàng = 1.000.000 đồng |
| Bước | Mở giỏ hàng, xác nhận tổng tiền, chuyển đến thanh toán |
| Kết quả mong đợi | Phí vận chuyển = 0 đồng; tổng thanh toán không cộng thêm phí |
| Bằng chứng | Ảnh màn hình, phản hồi API hoặc bản ghi kết quả đã che dữ liệu nhạy cảm |

Để kiểm tra đầy đủ điều kiện biên, thiết kế thêm trường hợp 999.999 đồng và 1.000.001 đồng. Nếu chính sách giảm giá ảnh hưởng đến tổng tiền dùng để xét ngưỡng, phải làm rõ quy tắc trước khi thiết kế expected result.

## 7. Hoạt động 5 — Triển khai kiểm thử (Test Implementation)

### 7.1. Mục đích

Triển khai kiểm thử chuẩn bị những gì cần thiết để **có thể thực thi các test đã thiết kế một cách nhất quán**. Đây là lúc tổ chức test case thành bộ test, chuẩn bị thủ tục, môi trường, dữ liệu và các công cụ hỗ trợ.

Triển khai kiểm thử trong ngữ cảnh này không có nghĩa là triển khai phần mềm lên production.

### 7.2. Đầu vào

- Test case, test procedure và dữ liệu đã thiết kế.
- Môi trường và cấu hình cần dùng.
- Kế hoạch, lịch, nhân sự và công cụ.
- Build hoặc phiên bản phần mềm sẵn sàng kiểm thử.
- Tài khoản, quyền truy cập và phụ thuộc bên ngoài.

### 7.3. Công việc chính

**Tổ chức test case thành test suite.** Nhóm các phép thử theo chức năng, rủi ro, cấp độ, luồng hoặc mục đích thực thi. Xác định thứ tự hợp lý và phụ thuộc giữa các test.

**Chuẩn bị test procedure và checklist.** Viết rõ cách chạy, cách xác nhận kết quả, cách thu thập bằng chứng và cách làm sạch dữ liệu sau test.

**Chuẩn bị môi trường.** Cài đặt build, cấu hình, dịch vụ phụ thuộc, chứng chỉ, quyền và công cụ giám sát. Xác minh môi trường đúng phiên bản và phù hợp mục tiêu.

**Chuẩn bị dữ liệu.** Tạo tài khoản, sản phẩm, giao dịch và trạng thái cần thiết. Bảo đảm dữ liệu an toàn, có thể tái sử dụng và được làm sạch theo quy trình.

**Chuẩn bị công cụ và tự động hóa.** Cấu hình runner, test framework, mock service, dữ liệu seed, báo cáo và tích hợp CI nếu cần.

**Kiểm tra tính sẵn sàng.** Chạy smoke test hoặc dry run để xác nhận build, môi trường và đường đi cơ bản có thể sử dụng.

### 7.4. Đầu ra

- Test suite và thứ tự thực thi.
- Test procedure, checklist và hướng dẫn chạy.
- Dữ liệu kiểm thử sẵn sàng.
- Môi trường và cấu hình đã chuẩn bị.
- Script, test harness và công cụ được cấu hình.
- Báo cáo smoke test hoặc trạng thái sẵn sàng.
- Danh sách phụ thuộc, tài khoản và quyền truy cập cần thiết.

### 7.5. Ví dụ

Trước khi chạy test thanh toán, nhóm cần:

- Một build được xác định rõ phiên bản.
- Tài khoản thử nghiệm có quyền đặt hàng.
- Sản phẩm còn hàng và giá đã biết.
- Cổng thanh toán sandbox cùng bộ thẻ thử nghiệm do nhà cung cấp quy định.
- Cấu hình callback hoặc webhook phù hợp.
- Dữ liệu đơn hàng có thể dọn dẹp.
- Log và mã tương quan để theo dõi yêu cầu qua nhiều dịch vụ.

Nếu sandbox không hoạt động, nhóm cần ghi trạng thái blocked và nguyên nhân. Không nên thay sandbox bằng mock rồi báo cáo rằng tích hợp thật đã được kiểm tra.

## 8. Hoạt động 6 — Thực thi kiểm thử (Test Execution)

### 8.1. Mục đích

Thực thi kiểm thử chạy các phép kiểm tra đã chuẩn bị, so sánh kết quả thực tế với kết quả mong đợi, ghi nhận bằng chứng và báo cáo failure hoặc vấn đề phát hiện.

Đây là hoạt động tạo ra nhiều dữ liệu quan sát trực tiếp, nhưng chất lượng của nó phụ thuộc vào các bước trước đó.

### 8.2. Đầu vào

- Build hoặc đối tượng kiểm thử đã xác định.
- Test suite, test case, procedure và dữ liệu.
- Môi trường, cấu hình và quyền truy cập.
- Expected result và căn cứ tương ứng.
- Quy tắc ghi nhận kết quả và quy trình quản lý lỗi.

### 8.3. Công việc chính

**Xác nhận điều kiện thực thi.** Kiểm tra build, môi trường, dữ liệu và phụ thuộc trước khi bắt đầu. Nếu điều kiện không đạt, không nên tiếp tục và tạo ra kết quả không đáng tin.

**Chạy test theo kế hoạch và ưu tiên.** Có thể thực thi tuần tự, song song hoặc theo nhóm rủi ro tùy phụ thuộc và khả năng môi trường.

**So sánh kết quả.** Đối chiếu actual result với expected result. Nếu khác biệt, cần kiểm tra lại dữ liệu, môi trường, căn cứ và bước thực hiện trước khi kết luận.

**Ghi trạng thái.** Dùng trạng thái theo quy ước nhóm, ví dụ Pass, Fail, Blocked hoặc Not run. Không tự đổi trạng thái để làm đẹp báo cáo.

**Thu thập bằng chứng.** Lưu log, ảnh, video, phản hồi API, dữ liệu truy vết hoặc thông tin phiên bản phù hợp. Tránh lưu bí mật, token hoặc dữ liệu cá nhân không cần thiết.

**Báo cáo khiếm khuyết.** Mô tả tiêu đề, môi trường, tiền điều kiện, bước tái hiện, expected/actual result, bằng chứng, mức độ nghiêm trọng và ảnh hưởng.

**Kiểm tra lại và hồi quy.** Khi có bản sửa, retest lỗi cụ thể; chọn regression test để đánh giá ảnh hưởng tới phần liên quan.

### 8.4. Đầu ra

- Kết quả thực thi từng test case.
- Log và bằng chứng.
- Báo cáo tiến độ và mức bao phủ thực tế.
- Defect report và liên kết test case liên quan.
- Kết quả retest và regression.
- Cập nhật trạng thái rủi ro, trở ngại và vấn đề chưa giải quyết.

### 8.5. Phân biệt Pass, Fail, Blocked và Not run

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Pass** | Kết quả thực tế phù hợp expected result theo căn cứ và điều kiện đã xác định. | Đơn đúng ngưỡng có phí vận chuyển bằng 0. |
| **Fail** | Có khác biệt được xác nhận giữa actual và expected result. | Đơn đúng ngưỡng bị tính phí 30.000 đồng. |
| **Blocked** | Không thể thực thi hoặc đánh giá đáng tin cậy do trở ngại. | Sandbox thanh toán không phản hồi, chưa thể xác định kết quả tích hợp. |
| **Not run** | Chưa thực thi trong vòng hiện tại. | Test hiệu năng chưa nằm trong lịch vòng chức năng. |

Một số nhóm dùng trạng thái khác hoặc chi tiết hơn. Điều quan trọng là định nghĩa rõ, dùng nhất quán và không nhầm “blocked” với “fail”. Nếu có lỗi môi trường, cần ghi nhận riêng thay vì gán lỗi sản phẩm khi chưa có bằng chứng.

### 8.6. Từ failure đến defect và retest

Giả sử test thanh toán kỳ vọng tạo một đơn hàng sau giao dịch thành công. Thực tế, nhấn nút xác nhận hai lần tạo hai đơn và hai yêu cầu thu tiền.

Báo cáo cần mô tả:

- Build, môi trường, dữ liệu và tài khoản.
- Các bước tái hiện và điều kiện thời điểm.
- Số đơn/giao dịch quan sát được so với expected result.
- Log hoặc mã giao dịch đã che thông tin nhạy cảm.
- Mức độ ảnh hưởng và tần suất tái hiện nếu đã kiểm tra.

Sau khi sửa:

1. Chạy lại test đã thất bại để xác nhận defect được xử lý.
2. Chạy các test liên quan đến retry, timeout, callback và tạo đơn để kiểm tra hồi quy.
3. Xác nhận trạng thái test và defect theo bằng chứng mới.
4. Nếu không tái hiện được, ghi rõ điều kiện đã thử; không tự động kết luận lỗi chưa từng tồn tại.

## 9. Hoạt động 7 — Hoàn tất kiểm thử (Test Completion)

### 9.1. Mục đích

Hoàn tất kiểm thử tổng hợp kết quả, đánh giá mức độ đạt mục tiêu, bàn giao thông tin hữu ích và lưu trữ testware để có thể tra cứu, tái sử dụng hoặc phục vụ kiểm toán.

**Hoàn tất kiểm thử không đồng nghĩa tự động phê duyệt phát hành.** Nhóm kiểm thử cung cấp bằng chứng và đánh giá rủi ro; quyết định phát hành thuộc người hoặc cơ chế được tổ chức giao trách nhiệm.

### 9.2. Đầu vào

- Kết quả thực thi và trạng thái test case.
- Danh sách defect và trạng thái xử lý.
- Báo cáo tiến độ, độ bao phủ và rủi ro.
- Tiêu chí kết thúc đã thống nhất.
- Phản hồi từ các bên liên quan và thông tin về build cuối.
- Testware cần bàn giao hoặc lưu trữ.

### 9.3. Công việc chính

**Đánh giá tiêu chí kết thúc.** Xem phạm vi đã được kiểm tra đến đâu, các test quan trọng đã thực thi chưa, lỗi còn mở là gì và rủi ro còn lại có được chấp nhận không.

**Tổng hợp kết quả.** Nêu mục tiêu, phạm vi, phiên bản, môi trường, số liệu, lỗi, giới hạn và kết luận trong phạm vi bằng chứng.

**Bàn giao và lưu trữ.** Lưu test plan, test case, dữ liệu an toàn, script, log, defect report và báo cáo theo chính sách tổ chức. Bàn giao những thông tin cần thiết cho vận hành hoặc nhóm tiếp theo.

**Dọn dẹp môi trường và dữ liệu.** Xóa hoặc khôi phục dữ liệu thử, thu hồi tài khoản tạm, tắt cấu hình không còn cần và bảo đảm không để giao dịch thử ảnh hưởng hệ thống khác.

**Ghi nhận bài học kinh nghiệm.** Xem điều gì hiệu quả, điểm nghẽn, lỗi lọt, test trùng lặp, chất lượng căn cứ và cải tiến cho vòng tiếp theo.

### 9.4. Đầu ra

- Test completion report hoặc báo cáo tổng kết.
- Tóm tắt phạm vi đã thực hiện và chưa thực hiện.
- Trạng thái test, defect và rủi ro còn lại.
- Đánh giá tiêu chí kết thúc và giới hạn bằng chứng.
- Testware được lưu trữ hoặc bàn giao.
- Danh sách hành động sau kiểm thử và bài học kinh nghiệm.
- Xác nhận dọn dẹp môi trường/dữ liệu khi áp dụng.

### 9.5. Nội dung một báo cáo hoàn tất

Một báo cáo thực tế có thể gồm:

| Mục | Nội dung cần nêu |
| --- | --- |
| Bản build | Mã phiên bản, commit hoặc định danh release candidate |
| Mục tiêu và phạm vi | Điều gì được kiểm tra, điều gì bị loại trừ |
| Môi trường | Cấu hình, dịch vụ thật/mô phỏng, thiết bị và dữ liệu chính |
| Hoạt động đã thực hiện | Loại kiểm thử, cấp độ, test suite và thời gian |
| Kết quả | Pass, Fail, Blocked, Not run; số liệu bao phủ có định nghĩa |
| Defect | Lỗi nghiêm trọng, lỗi còn mở, lỗi đã sửa và trạng thái retest |
| Rủi ro còn lại | Điều chưa kiểm tra, giới hạn và tác động có thể có |
| Kết luận | Mức độ đáp ứng mục tiêu và đề xuất dựa trên bằng chứng |
| Người nhận / trách nhiệm | Bên nhận bàn giao, người chấp nhận rủi ro và hành động tiếp theo |

Một kết luận tốt tránh những câu tuyệt đối như “sản phẩm không còn lỗi”. Thay vào đó, có thể viết: “Các luồng chức năng trọng yếu trong phạm vi đã đạt theo bộ test và môi trường nêu trên; còn hai hạng mục bị chặn do phụ thuộc sandbox, cùng một lỗi mức trung bình đang mở. Rủi ro và quyết định phát hành cần được người có thẩm quyền xem xét.”

## 10. Đầu vào và đầu ra liên kết giữa các hoạt động

Bảng sau tóm tắt mối quan hệ thường gặp. Một đầu ra có thể được dùng làm đầu vào cho nhiều hoạt động tiếp theo.

| Hoạt động | Đầu vào tiêu biểu | Công việc chính | Đầu ra tiêu biểu |
| --- | --- | --- | --- |
| Lập kế hoạch | Mục tiêu, yêu cầu, rủi ro, nguồn lực | Chọn phạm vi, cách tiếp cận, lịch, tiêu chí | Test plan, phạm vi, ưu tiên, lịch và trách nhiệm |
| Giám sát/điều khiển | Kế hoạch, trạng thái, số liệu, trở ngại | So sánh thực tế, điều chỉnh và báo cáo | Dashboard, hành động, cập nhật kế hoạch/rủi ro |
| Phân tích | Test basis, phạm vi, rủi ro | Đánh giá căn cứ, xác định điều kiện | Test condition, truy vết, câu hỏi mở |
| Thiết kế | Điều kiện, yêu cầu, rủi ro | Chọn kỹ thuật, dữ liệu, expected result | Test case, test charter, test procedure dự kiến |
| Triển khai | Test case, môi trường, dữ liệu, công cụ | Tổ chức suite, cấu hình, chuẩn bị chạy | Test suite, dữ liệu, script, môi trường sẵn sàng |
| Thực thi | Build, suite, procedure, môi trường | Chạy test, so sánh, ghi lỗi và retest | Kết quả, log, defect report, trạng thái bao phủ |
| Hoàn tất | Kết quả, defect, tiêu chí kết thúc | Đánh giá, tổng hợp, bàn giao và lưu trữ | Completion report, testware lưu trữ, bài học |

### 10.1. Ví dụ một chuỗi testware

~~~mermaid
flowchart LR
    A["Yêu cầu PAY-01"] --> B["Điều kiện TCND-01<br/>Giao dịch thành công"]
    B --> C["Test case PAY-TC-01"]
    C --> D["Test procedure<br/>và dữ liệu"]
    D --> E["Kết quả thực thi"]
    E --> F["Bằng chứng / defect"]
    F --> G["Báo cáo hoàn tất"]
~~~

Các mã trong sơ đồ là mã minh họa. Trong dự án, cần tuân theo quy ước ID thực tế. Truy vết giúp nhóm trả lời: một yêu cầu đã được phân tích chưa, có test case nào, đã chạy chưa và kết quả ra sao.

## 11. Tiêu chí bắt đầu và kết thúc

### 11.1. Entry criteria — Tiêu chí bắt đầu

Entry criteria là điều kiện cần để bắt đầu một hoạt động hoặc một vòng kiểm thử. Ví dụ:

- Yêu cầu và phạm vi đủ rõ để thiết kế test.
- Build đúng phiên bản đã bàn giao.
- Môi trường và dịch vụ phụ thuộc sẵn sàng.
- Tài khoản, quyền và dữ liệu cần thiết đã chuẩn bị.
- Các lỗi chặn nghiêm trọng ở môi trường đã được xử lý.
- Expected result và quy tắc ghi nhận kết quả đã thống nhất.

Nếu entry criteria không đạt, nhóm có thể tạm dừng, thu hẹp phạm vi có kiểm soát hoặc thực hiện phần công việc không phụ thuộc điều kiện đó. Cần ghi rõ ảnh hưởng; không nên bắt đầu chạy test như thể môi trường đã sẵn sàng.

### 11.2. Exit criteria — Tiêu chí kết thúc

Exit criteria là điều kiện dùng để đánh giá một hoạt động hoặc vòng kiểm thử đã đạt mức hoàn thành dự kiến hay chưa. Ví dụ:

- Các test case ưu tiên cao đã được thực thi.
- Các yêu cầu trọng yếu có bằng chứng kiểm tra phù hợp.
- Không còn defect mức nghiêm trọng vượt ngưỡng chấp nhận đã thống nhất.
- Regression test cần thiết đã hoàn thành.
- Các test bị blocked hoặc chưa chạy đã được nêu rõ.
- Rủi ro còn lại đã được đánh giá và người có thẩm quyền chấp nhận.

Exit criteria cần được xác định từ đầu và có thể điều chỉnh nếu mục tiêu hoặc rủi ro thay đổi. Việc điều chỉnh phải minh bạch, có người quyết định và không che giấu phạm vi chưa được kiểm tra.

### 11.3. Không dùng tiêu chí chỉ để đạt một con số

Ví dụ “100% test case Pass” có thể không phù hợp nếu có test case bị blocked, một số trường hợp không áp dụng hoặc lỗi đã được chấp nhận có điều kiện. Ngược lại, “90% test case Pass” không đủ để kết luận an toàn nếu 10% còn lại chứa các luồng thanh toán trọng yếu.

Tiêu chí nên phản ánh mục tiêu, rủi ro và loại bằng chứng cần có, không chỉ là một tỷ lệ dễ đo.

## 12. Số liệu và chỉ báo trong quy trình kiểm thử

Số liệu giúp quan sát tiến độ và chất lượng công việc, nhưng **một chỉ số riêng lẻ không chứng minh chất lượng sản phẩm**.

### 12.1. Một số chỉ báo thường dùng

| Chỉ báo | Cách hiểu | Cần thận trọng khi |
| --- | --- | --- |
| Test execution progress | Tỷ lệ test case đã thực thi so với số được lên kế hoạch trong phạm vi xác định | Phải nêu mẫu số và cách tính; blocked không nên bị tính như pass |
| Pass rate | Số test Pass trên tổng số test đã thực thi theo định nghĩa của nhóm | Không phản ánh chất lượng test basis hoặc phần chưa bao phủ |
| Requirement coverage | Mức yêu cầu có liên kết với điều kiện/test và được kiểm tra | Yêu cầu thiếu vẫn có thể làm tỷ lệ trông cao |
| Risk coverage | Mức rủi ro đã nhận diện có hoạt động kiểm tra và bằng chứng phù hợp | Phụ thuộc chất lượng nhận diện rủi ro |
| Defect trend | Xu hướng defect phát hiện, mở, sửa và tái mở theo thời gian | Số lỗi nhiều có thể do kiểm thử tốt hơn; số lỗi ít có thể do phạm vi hẹp |
| Defect severity distribution | Phân bố mức độ nghiêm trọng | Cần định nghĩa severity và phân biệt với priority |
| Defect age / cycle time | Thời gian defect tồn tại hoặc từ lúc mở đến lúc đóng | Cần xem độ phức tạp, phụ thuộc và quy trình xử lý |
| Test environment availability | Mức độ sẵn sàng của môi trường | Môi trường sẵn sàng không đồng nghĩa sản phẩm đúng |
| Escaped defects | Khiếm khuyết được phát hiện sau giai đoạn hoặc môi trường đã kiểm thử | Cần phân tích phạm vi, khả năng phát hiện và bối cảnh; không chỉ dùng để đổ lỗi |

### 12.2. Ví dụ tính tỷ lệ

Nếu có 80 test case đã thực thi, trong đó 68 Pass và 12 Fail:

- Pass rate trên số đã thực thi = 68 / 80 × 100% = **85%**.
- Nếu tổng kế hoạch là 100 test case, execution progress = 80 / 100 × 100% = **80%**.

Hai tỷ lệ trả lời hai câu hỏi khác nhau. 20 test chưa chạy có thể làm thay đổi đáng kể đánh giá tổng thể. Cần báo cáo thêm số blocked, not run, mức độ rủi ro của phần chưa thực thi và trạng thái defect.

Không nên dùng pass rate để xếp hạng cá nhân hoặc gây áp lực làm cho test “xanh” bằng cách bỏ qua lỗi. Mục tiêu là thông tin trung thực và quyết định chất lượng tốt hơn.

## 13. Quy trình kiểm thử trong các mô hình phát triển khác nhau

Bảy hoạt động vẫn hữu ích, nhưng cách tổ chức và thời điểm thực hiện thay đổi theo vòng đời.

### 13.1. Mô hình tuần tự

Trong cách tiếp cận tuần tự, một phần công việc có thể được lên kế hoạch và hoàn thành trước khi chuyển sang bước kế tiếp. Tài liệu, phê duyệt và mốc bàn giao thường rõ ràng.

Ưu điểm:

- Dễ xác định mốc, trách nhiệm và sản phẩm bàn giao.
- Phù hợp khi yêu cầu và quy trình phê duyệt ổn định hoặc có ràng buộc tài liệu.
- Có thể thuận lợi cho việc truy vết và kiểm toán.

Hạn chế:

- Phản hồi kiểm thử có thể đến muộn nếu nhóm chỉ bắt đầu kiểm tra sau khi phát triển xong.
- Thay đổi yêu cầu muộn có thể gây làm lại lớn.
- Tài liệu có thể nhanh chóng lỗi thời nếu không được cập nhật.

Cách cải thiện là đưa review và hoạt động kiểm thử tĩnh vào sớm, làm rõ tiêu chí chấp nhận trước khi bàn giao.

### 13.2. Agile và phát triển lặp

Trong Agile, nhóm thường làm việc theo vòng ngắn. Mỗi iteration có thể lặp lại một phần hoặc toàn bộ hoạt động kiểm thử:

- Lập kế hoạch ở cấp sản phẩm và iteration.
- Phân tích user story, rủi ro và acceptance criteria.
- Thiết kế test song song với làm rõ yêu cầu.
- Chuẩn bị môi trường và test data trong sprint.
- Thực thi liên tục khi có thay đổi.
- Review kết quả và cải tiến ở cuối iteration.

Testware có thể gọn và tích hợp trong công cụ quản lý công việc. Điều quan trọng là không bỏ qua truy vết, rủi ro và bằng chứng chỉ vì nhóm làm việc nhanh.

### 13.3. DevOps và CI/CD

Trong môi trường DevOps, một số hoạt động được tự động hóa và chạy thường xuyên:

- Static analysis và unit test khi commit.
- Integration test trong pipeline.
- Smoke test sau deploy lên môi trường thử.
- Regression test theo thay đổi hoặc lịch.
- Kiểm tra cấu hình, bảo mật và khả năng quan sát.
- Theo dõi production, cảnh báo và phản hồi để cập nhật test basis.

Tự động hóa giúp phản hồi nhanh, nhưng không thay thế việc xác định đúng mục tiêu, căn cứ, dữ liệu và expected result. Một pipeline chạy nhanh vẫn có thể lặp lại cùng một giả định sai.

### 13.4. Kiểm thử liên tục không có nghĩa kiểm thử không có kế hoạch

Continuous testing cần quy tắc về:

- Khi nào chạy test nào và trên thay đổi nào.
- Môi trường và dữ liệu có thể tái tạo.
- Tiêu chí pass/fail và cách xử lý flaky test.
- Người chịu trách nhiệm khi pipeline thất bại.
- Cách quản lý secret, dữ liệu và quyền.
- Cách tổng hợp rủi ro và báo cáo khi phát hành.

Không nên chỉ tối ưu thời gian pipeline mà bỏ qua độ tin cậy của kết quả.

## 14. Vai trò và phối hợp trong quy trình kiểm thử

Tùy tổ chức, một người có thể đảm nhận nhiều vai trò hoặc một hoạt động có nhiều người cùng tham gia. Không nên mặc định mọi nhóm đều có chức danh giống nhau.

| Vai trò thường gặp | Đóng góp |
| --- | --- |
| Product owner / đại diện nghiệp vụ | Làm rõ mục tiêu, quy tắc, ưu tiên và tiêu chí chấp nhận |
| Business analyst | Phân tích yêu cầu, luồng và điều kiện nghiệp vụ |
| Test manager / test lead | Lập kế hoạch, điều phối, theo dõi và báo cáo |
| Tester / QA engineer | Phân tích, thiết kế, chuẩn bị và thực thi kiểm thử |
| Developer | Cung cấp thông tin kỹ thuật, unit test, điều tra và sửa defect |
| DevOps / platform engineer | Chuẩn bị môi trường, pipeline, cấu hình và giám sát |
| Security specialist | Tư vấn hoặc thực hiện kiểm tra bảo mật theo rủi ro |
| Operations / support | Cung cấp bối cảnh vận hành, sự cố và điều kiện hỗ trợ |
| Người có thẩm quyền phát hành | Đánh giá rủi ro còn lại và quyết định theo cơ chế tổ chức |

Kiểm thử là trách nhiệm phối hợp. Người kiểm thử không thể tự quyết định chính sách kinh doanh; lập trình viên không nên là nguồn duy nhất xác nhận nhu cầu; chủ sản phẩm cần hiểu bằng chứng và giới hạn trước khi chấp nhận rủi ro.

## 15. Bài thực hành xuyên suốt: một vòng kiểm thử tính năng đặt hàng

### Bối cảnh

Một phiên bản website mới bổ sung tính năng đặt hàng với các yêu cầu đã được phê duyệt:

- Khách có thể thêm sản phẩm còn hàng vào giỏ.
- Tổng tiền được tính từ giá và số lượng.
- Đơn từ 1.000.000 đồng trở lên được miễn phí vận chuyển.
- Thanh toán thành công tạo một đơn hàng và lưu mã giao dịch.
- Thanh toán bị từ chối không được ghi nhận là đã thanh toán.

Mục tiêu vòng kiểm thử là đánh giá các luồng chức năng trọng yếu trước khi phát hành. Môi trường sandbox của cổng thanh toán đã có; môi trường production chưa được cấp cho QA.

### Nhiệm vụ

1. Nêu mục tiêu, phạm vi và ba rủi ro ưu tiên cho kế hoạch.
2. Chọn một điều kiện kiểm thử cho từng yêu cầu.
3. Thiết kế test case cho giá trị đúng ngưỡng miễn phí vận chuyển.
4. Nêu những việc cần làm trong triển khai kiểm thử trước khi thực thi.
5. Giả sử sandbox timeout và không thể đánh giá phản hồi thật; cần ghi trạng thái nào và báo cáo giới hạn ra sao?
6. Sau khi sửa lỗi tạo đơn trùng, cần retest và regression những phần nào?
7. Nêu các nội dung cần có trong báo cáo hoàn tất.

### Gợi ý phân tích

**1. Kế hoạch**

- Mục tiêu: xác nhận luồng giỏ hàng, tính tổng, phí vận chuyển và thanh toán theo yêu cầu đã duyệt.
- Phạm vi: website trên trình duyệt được hỗ trợ; giỏ hàng; tính tiền; phí vận chuyển; tạo đơn; xử lý kết quả thanh toán; lưu mã giao dịch.
- Rủi ro ưu tiên: tính sai tổng tiền/ phí; ghi nhận thanh toán sai; tạo đơn hoặc thu tiền trùng.

**2. Điều kiện kiểm thử**

- Sản phẩm còn hàng có thể được thêm vào giỏ và số lượng được phản ánh đúng.
- Tổng tiền thay đổi đúng khi cập nhật số lượng.
- Đơn bằng ngưỡng được miễn phí vận chuyển.
- Thanh toán thành công tạo đúng một đơn và lưu mã giao dịch.
- Thanh toán bị từ chối không chuyển trạng thái đơn thành đã thanh toán.

**3. Test case đúng ngưỡng**

| Trường | Nội dung |
| --- | --- |
| ID | ORDER-SHIP-BOUNDARY-01 |
| Tiền điều kiện | Quy tắc vận chuyển bật; khu vực hợp lệ; sản phẩm còn hàng |
| Dữ liệu | Tổng tiền hàng = 1.000.000 đồng |
| Bước | Thêm sản phẩm, điều chỉnh số lượng để đạt đúng ngưỡng, mở phần thanh toán |
| Mong đợi | Phí vận chuyển = 0 đồng; tổng thanh toán không cộng phí |
| Bằng chứng | Giá trị hiển thị và dữ liệu tính phí từ API nếu có |

Cần thêm trường hợp 999.999 đồng và 1.000.001 đồng để kiểm tra hai phía của biên.

**4. Triển khai**

Chuẩn bị build, tài khoản thử nghiệm, sản phẩm và tồn kho, dữ liệu giỏ hàng, sandbox, cấu hình callback, test suite, log và cơ chế làm sạch dữ liệu. Chạy smoke test để xác nhận môi trường hoạt động.

**5. Sandbox timeout**

Nếu không thể xác định kết quả vì phụ thuộc không phản hồi, đánh dấu test là **Blocked** theo quy ước nhóm, ghi thời điểm, request/correlation ID và log phù hợp. Báo cáo nêu rõ chưa xác nhận tích hợp thật; không gán Pass hoặc Fail cho sản phẩm khi chưa có bằng chứng phân biệt lỗi ứng dụng và lỗi môi trường. Có thể dùng mock để kiểm tra một số nhánh phản hồi, nhưng phải nêu giới hạn.

**6. Retest và regression**

- Retest tình huống gửi xác nhận lặp để xác nhận không tạo đơn trùng.
- Regression các luồng thanh toán thành công, từ chối, timeout, retry và cập nhật trạng thái.
- Kiểm tra tính nhất quán giữa mã giao dịch, đơn hàng và tổng tiền.
- Kiểm tra ảnh hưởng tới thông báo và các thành phần phụ thuộc nếu thay đổi có liên quan.

**7. Báo cáo hoàn tất**

Nêu build, phạm vi, môi trường sandbox, test đã chạy, Pass/Fail/Blocked/Not run, lỗi còn mở, kết quả retest, phần chưa kiểm tra production, rủi ro còn lại và người chịu trách nhiệm quyết định phát hành.

## 16. Những sai lầm thường gặp khi vận hành quy trình

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ lập kế hoạch rồi không cập nhật | Kế hoạch không phản ánh thay đổi và trở ngại thực tế | Giám sát liên tục, cập nhật phạm vi và lịch có kiểm soát |
| Bỏ qua phân tích, viết test ngay từ yêu cầu mơ hồ | Expected result có thể dựa trên suy đoán | Làm rõ căn cứ, điều kiện và rủi ro trước khi thiết kế |
| Thiết kế test nhưng không chuẩn bị môi trường/dữ liệu | Test bị blocked hoặc kết quả khó tái hiện | Chuẩn bị testware, xác minh môi trường và chạy smoke test |
| Chỉ đếm số test đã chạy | Không biết rủi ro trọng yếu đã được kiểm tra chưa | Theo dõi truy vết, mức bao phủ và phần chưa thực thi |
| Gộp Blocked vào Fail hoặc Pass | Báo cáo sai bản chất vấn đề | Định nghĩa trạng thái và ghi nguyên nhân |
| Sửa lỗi nhưng không retest | Không biết defect cụ thể đã được xử lý chưa | Chạy lại test lỗi và lưu bằng chứng |
| Chỉ retest, không regression | Có thể bỏ sót ảnh hưởng phụ | Chọn regression theo phạm vi thay đổi và rủi ro |
| Đóng vòng kiểm thử khi còn test chưa chạy mà không báo | Người ra quyết định không thấy giới hạn bằng chứng | Liệt kê not run/blocked, lý do và rủi ro còn lại |
| Cho rằng hoàn tất test đồng nghĩa phát hành | Vai trò quyết định bị nhầm lẫn | Bàn giao bằng chứng; người có thẩm quyền quyết định |
| Lưu testware không có phiên bản hoặc liên kết | Khó tái hiện, audit và bảo trì | Lưu ID, phiên bản, môi trường và truy vết phù hợp |

## 17. Tự kiểm tra kiến thức

**Câu 1.** Bảy nhóm hoạt động thường gặp trong quy trình kiểm thử là gì?

**Đáp án:** Lập kế hoạch; giám sát và điều khiển; phân tích; thiết kế; triển khai; thực thi; hoàn tất kiểm thử.

**Câu 2.** Vì sao giám sát và điều khiển diễn ra xuyên suốt?

**Đáp án:** Vì tiến độ, rủi ro, môi trường, yêu cầu và kết quả thực thi có thể thay đổi. Nhóm cần theo dõi thực tế và điều chỉnh kịp thời để giữ mục tiêu và kiểm soát rủi ro.

**Câu 3.** Hoạt động nào trả lời câu hỏi “cần kiểm tra những gì”, và hoạt động nào trả lời “kiểm tra bằng cách nào”?

**Đáp án:** Phân tích kiểm thử xác định điều kiện cần kiểm tra; thiết kế kiểm thử xác định cách kiểm tra thông qua kỹ thuật, test case, dữ liệu và expected result.

**Câu 4.** Chuẩn bị tài khoản, dữ liệu, môi trường và nhóm test thuộc hoạt động nào?

**Đáp án:** Chủ yếu thuộc triển khai kiểm thử. Việc xác định nhu cầu môi trường có thể bắt đầu từ lập kế hoạch và được làm rõ trong phân tích/thiết kế.

**Câu 5.** Một test không chạy được vì sandbox ngừng hoạt động nên được ghi Pass, Fail hay Blocked?

**Đáp án:** Blocked theo quy ước phù hợp, kèm nguyên nhân và bằng chứng. Chưa có cơ sở để kết luận sản phẩm Pass hoặc Fail ở phép kiểm tra đó.

**Câu 6.** Vì sao hoàn tất kiểm thử không đồng nghĩa phát hành?

**Đáp án:** Hoàn tất kiểm thử tổng hợp và bàn giao bằng chứng, nêu rủi ro còn lại. Quyết định phát hành còn phụ thuộc mức chấp nhận rủi ro và thẩm quyền của tổ chức.

**Câu 7.** Tại sao phải lưu phiên bản build và môi trường trong báo cáo?

**Đáp án:** Vì kết quả chỉ có ý nghĩa trong điều kiện đã thực hiện. Phiên bản và môi trường giúp tái hiện, so sánh và hiểu giới hạn của bằng chứng.

## 18. Tổng kết

Quy trình kiểm thử tổ chức các hoạt động thành một dòng công việc có liên kết, nhưng luôn có thể lặp và thích ứng:

- **Lập kế hoạch** xác định mục tiêu, phạm vi, cách tiếp cận, lịch, nguồn lực và tiêu chí.
- **Giám sát và điều khiển** theo dõi thực tế, phát hiện sai lệch và đưa ra điều chỉnh.
- **Phân tích** xem xét căn cứ, xác định đối tượng, điều kiện và rủi ro cần kiểm tra.
- **Thiết kế** chuyển điều kiện thành test case, dữ liệu và kết quả mong đợi.
- **Triển khai** chuẩn bị suite, procedure, môi trường, dữ liệu và công cụ.
- **Thực thi** chạy test, so sánh kết quả, ghi bằng chứng, báo lỗi, retest và regression.
- **Hoàn tất** đánh giá tiêu chí kết thúc, tổng hợp, bàn giao, lưu trữ và rút kinh nghiệm.

Đầu ra của mỗi hoạt động trở thành đầu vào cho hoạt động khác. Chất lượng của quy trình phụ thuộc vào căn cứ đáng tin cậy, phạm vi rõ, ưu tiên theo rủi ro, môi trường phù hợp và báo cáo trung thực.

Một quy trình hiệu quả không đo thành công chỉ bằng số test case hoặc tỷ lệ Pass. Nó giúp nhóm trả lời được: **đã kiểm tra điều gì, dựa trên căn cứ nào, bằng chứng ra sao, điều gì chưa được kiểm tra và rủi ro còn lại thuộc về ai quyết định**. Đây là nền tảng để thiết kế test case, chuẩn bị dữ liệu/môi trường, thực thi thủ công hoặc tự động và đánh giá mức bao phủ trong các phần tiếp theo của **VALIDATION_TESTING_FUNDAMENTALS**.
