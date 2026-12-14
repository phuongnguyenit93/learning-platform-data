# Kiểm thử trong mô hình tuần tự và mô hình chữ V

> **Chương:** Kiểm thử trong SDLC  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá bao phủ theo rủi ro.

## 1. Vì sao cần hiểu cách kiểm thử được tổ chức trong SDLC?

Một nhóm phát triển hệ thống đặt vé xem phim theo kế hoạch gồm các giai đoạn: thu thập yêu cầu, phân tích, thiết kế, lập trình, kiểm thử và triển khai. Khi hệ thống gần hoàn thành, QA mới nhận được tài liệu yêu cầu và bản build đầu tiên. Lúc này nhóm phát hiện nhiều câu hỏi chưa được quyết định:

- Khi hai khách cùng chọn ghế cuối cùng, ai được giữ ghế?
- Thời hạn giữ ghế bắt đầu từ lúc khách bấm nút hay lúc server xác nhận?
- Nếu thanh toán thành công nhưng phản hồi bị mất, khách có thể bấm lại mà không bị thu tiền hai lần không?
- Sau khi hết hạn, ghế được mở lại ngay hay cần tiến trình nền xử lý?
- Khách có hiểu trạng thái “đang giữ chỗ” khác với “đã mua vé” không?

Nếu các câu hỏi này chỉ xuất hiện khi kiểm thử hệ thống, nhóm có thể phải sửa yêu cầu, thiết kế, mã, dữ liệu và kế hoạch phát hành cùng lúc. Chi phí và độ trễ phản hồi tăng lên.

Các mô hình vòng đời phát triển phần mềm (SDLC) mô tả cách nhóm tổ chức công việc từ nhu cầu đến vận hành. **Mô hình tuần tự** tổ chức các giai đoạn nối tiếp nhau; **mô hình chữ V** nhấn mạnh mối liên hệ giữa các hiện vật phát triển ở nhánh trái và các cấp độ kiểm thử tương ứng ở nhánh phải. Cả hai đều có thể dùng để lập kế hoạch, phân công và truy vết kiểm thử.

Điểm cần nhớ: **kiểm thử không chỉ là một giai đoạn sau lập trình**. Nhóm có thể phân tích yêu cầu, review thiết kế, chuẩn bị test basis và thiết kế test case từ sớm; việc thực thi các test ở từng cấp độ diễn ra khi hiện vật hoặc hệ thống đủ sẵn sàng.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả vị trí của kiểm thử trong vòng đời phát triển phần mềm.
- Phân biệt cách tổ chức kiểm thử trong mô hình tuần tự và mô hình chữ V.
- Giải thích các cặp liên hệ giữa yêu cầu/thiết kế với acceptance, system, integration và component testing.
- Phân biệt verification, validation, cấp độ kiểm thử và loại kiểm thử.
- Lập kế hoạch kiểm thử sớm, thiết kế test basis/test case và duy trì truy vết khi yêu cầu thay đổi.
- Nhận diện ưu điểm, giới hạn và rủi ro của từng cách tổ chức.
- Điều chỉnh hoạt động kiểm thử theo mức độ rủi ro, bằng chứng và bối cảnh dự án.

## 2. SDLC và vị trí của kiểm thử

**Software Development Life Cycle (SDLC)** là vòng đời phát triển phần mềm, bao gồm các hoạt động từ xác định nhu cầu, phân tích, thiết kế, xây dựng, kiểm tra, triển khai đến vận hành và bảo trì. Tên gọi và cách chia giai đoạn có thể khác nhau giữa tổ chức.

Một chuỗi hoạt động khái quát:

1. **Nhu cầu và khả thi:** xác định vấn đề, người dùng, mục tiêu và ràng buộc.
2. **Phân tích yêu cầu:** mô tả hành vi, dữ liệu, giao diện, thuộc tính chất lượng và tiêu chí chấp nhận.
3. **Thiết kế:** kiến trúc, thành phần, hợp đồng, mô hình dữ liệu và tương tác.
4. **Triển khai:** viết mã, cấu hình, tích hợp thư viện và dịch vụ.
5. **Kiểm thử:** review, thực thi test ở các cấp độ, ghi nhận kết quả và defect.
6. **Triển khai/phát hành:** chuẩn bị môi trường, migration, rollout và giám sát.
7. **Vận hành/bảo trì:** xử lý sự cố, thay đổi, cập nhật và kiểm thử hồi quy.

Trong thực tế, các hoạt động có thể lặp, song song hoặc diễn ra liên tục. Một nhóm có thể cập nhật yêu cầu khi đang thử prototype; developer có thể viết unit test cùng lúc với mã; QA có thể kiểm thử tích hợp trên mỗi build; phản hồi vận hành có thể tạo yêu cầu mới.

### 2.1. Kiểm thử đóng góp gì trong SDLC?

Kiểm thử cung cấp thông tin về chất lượng và rủi ro để nhóm đưa ra quyết định. Nó có thể:

- Phát hiện defect trước khi sản phẩm đến người dùng.
- Xác minh hiện vật đáp ứng yêu cầu và hợp đồng.
- Xác nhận giải pháp phù hợp nhu cầu trong bối cảnh sử dụng.
- Kiểm tra hiệu lực của biện pháp bảo mật, phục hồi, hiệu năng và kiểm soát dữ liệu.
- Làm rõ vùng chưa được kiểm chứng và rủi ro tồn dư.
- Cung cấp bằng chứng cho quyết định tiếp tục, sửa, thu hẹp hoặc phát hành.

Kiểm thử không chứng minh tuyệt đối rằng phần mềm không còn lỗi. Mọi kết luận cần gắn với phiên bản, môi trường, dữ liệu, phạm vi và phương pháp đã sử dụng.

## 3. Mô hình tuần tự (Sequential/Waterfall)

Mô hình tuần tự tổ chức công việc theo các giai đoạn chính, trong đó đầu ra của giai đoạn trước là đầu vào cho giai đoạn sau. Một dạng phổ biến được gọi là Waterfall:

~~~mermaid
flowchart TD
    A["Nhu cầu và khả thi"] --> B["Phân tích yêu cầu"]
    B --> C["Thiết kế hệ thống"]
    C --> D["Lập trình và tích hợp"]
    D --> E["Kiểm thử"]
    E --> F["Triển khai"]
    F --> G["Vận hành và bảo trì"]
~~~

Trong cách tổ chức truyền thống, hoạt động kiểm thử hệ thống thường tập trung sau khi phần lớn mã đã hoàn thành. Nhóm có thể xây dựng kế hoạch và chuẩn bị test trước đó, nhưng việc thực thi cần build và môi trường tương ứng.

### 3.1. Kiểm thử trong từng giai đoạn tuần tự

| Giai đoạn | Hiện vật chính | Hoạt động kiểm thử có thể thực hiện |
|---|---|---|
| Nhu cầu/khả thi | Mục tiêu, phạm vi, giả định, quy trình nghiệp vụ | Review tính khả thi, tính nhất quán, rủi ro và khả năng kiểm chứng. |
| Phân tích yêu cầu | Requirement, use case, acceptance criteria | Review yêu cầu, tìm mơ hồ/mâu thuẫn, xác định điều kiện test và oracle. |
| Thiết kế | Kiến trúc, API contract, mô hình dữ liệu, state machine | Review thiết kế, threat modeling, đánh giá testability và thiết kế integration test. |
| Lập trình | Source code, component, build | Static analysis, code review, unit/component test và kiểm tra tích hợp sớm. |
| Kiểm thử | Build tích hợp, test environment, test data | Integration, system, security, performance, regression và acceptance test theo kế hoạch. |
| Triển khai | Release package, cấu hình, migration | Deployment verification, smoke test, kiểm tra cấu hình và khả năng rollback. |
| Vận hành | Log, metric, incident, phản hồi | Monitoring, kiểm thử phục hồi, điều tra lỗi và regression cho thay đổi. |

Bảng này mô tả các hoạt động có thể có; không phải mọi dự án Waterfall đều chỉ kiểm thử ở giai đoạn cuối. Review yêu cầu, phân tích tĩnh, unit test và chuẩn bị test case vẫn có thể được thực hiện sớm.

### 3.2. Ví dụ với dự án đặt vé

Giả sử dự án được tổ chức theo các mốc tuần tự:

- **Mốc yêu cầu:** nghiệp vụ duyệt quy tắc chọn ghế, thời hạn giữ, thanh toán và hoàn vé.
- **Mốc thiết kế:** kiến trúc sư xác định booking service, payment integration, database và cơ chế chống đặt trùng.
- **Mốc triển khai:** developer xây dựng các thành phần và tích hợp.
- **Mốc kiểm thử:** QA chạy bộ test đã chuẩn bị, kiểm tra luồng mua vé, lỗi mạng, đồng thời và quyền truy cập.
- **Mốc phát hành:** nhóm xử lý defect, đánh giá exit criteria và triển khai.

Nếu đến giai đoạn kiểm thử mới phát hiện quy tắc thanh toán sau khi giữ ghế hết hạn chưa rõ, nhóm phải quay lại làm rõ yêu cầu. Điều này có thể ảnh hưởng thiết kế, mã, test case và lịch phát hành.

### 3.3. Điểm mạnh và giới hạn

**Điểm mạnh:**

- Các mốc và đầu ra tương đối rõ, thuận lợi cho dự án có phạm vi ổn định.
- Tài liệu và phê duyệt theo giai đoạn hỗ trợ quản trị, audit và hợp đồng.
- Dễ lập kế hoạch tổng thể khi công việc có phụ thuộc tuần tự rõ.
- Có thể phù hợp môi trường có quy định nghiêm ngặt hoặc quy trình thay đổi chính thức.

**Giới hạn/rủi ro:**

- Phản hồi từ kiểm thử hệ thống có thể đến muộn nếu test chỉ được thực thi ở cuối.
- Yêu cầu thay đổi gây ảnh hưởng nhiều hiện vật đã hoàn tất.
- Người dùng có thể chỉ thấy sản phẩm thật ở giai đoạn muộn.
- Tài liệu có thể không còn phản ánh đúng sản phẩm nếu thay đổi không được truy vết.
- Áp lực hoàn tất test trong thời gian ngắn có thể dẫn tới cắt giảm kiểm thử theo rủi ro không hợp lý.

Mô hình tuần tự không tự động tạo ra chất lượng thấp. Kết quả phụ thuộc cách nhóm tham gia sớm, quản lý thay đổi, giữ chất lượng hiện vật và cung cấp bằng chứng.

## 4. Mô hình chữ V (V-model)

Mô hình chữ V thể hiện quan hệ giữa các hoạt động đặc tả/thiết kế ở nhánh trái và các cấp độ kiểm thử ở nhánh phải. Ở đáy chữ V là lập trình; sau đó hệ thống được tích hợp và kiểm tra dần ở phạm vi lớn hơn.

~~~mermaid
flowchart TD
    A["Nhu cầu nghiệp vụ"] --> B["Yêu cầu hệ thống"]
    B --> C["Thiết kế kiến trúc"]
    C --> D["Thiết kế chi tiết thành phần"]
    D --> E["Lập trình"]
    E --> F["Component / Unit testing"]
    F --> G["Integration testing"]
    G --> H["System testing"]
    H --> I["Acceptance testing"]
    I --> J["Sản phẩm được chấp nhận"]
    A -. "Căn cứ cho" .-> I
    B -. "Căn cứ cho" .-> H
    C -. "Căn cứ cho" .-> G
    D -. "Căn cứ cho" .-> F
~~~

Hình chữ V là **mô hình quan hệ và lập kế hoạch**, không phải quy tắc bắt buộc rằng mọi dự án phải có đúng bốn cấp độ hay thực thi mọi test theo một trình tự cứng. Biến thể của V-model có thể dùng tên cấp độ, hiện vật và cặp liên kết khác nhau.

### 4.1. Ý nghĩa hai nhánh

**Nhánh trái — phân tích và phân rã:**

- Hiểu nhu cầu và mục tiêu nghiệp vụ.
- Xác định yêu cầu hệ thống.
- Xây dựng kiến trúc và giao diện giữa thành phần.
- Thiết kế chi tiết cho module/thành phần.
- Chuẩn bị để lập trình.

**Đáy chữ V — hiện thực hóa:**

- Viết mã và tạo các thành phần có thể kiểm tra.
- Tạo build, cấu hình và dữ liệu phục vụ thực thi.

**Nhánh phải — tích hợp và đánh giá:**

- Kiểm tra từng thành phần.
- Kiểm tra giao tiếp giữa thành phần.
- Kiểm tra hệ thống tích hợp theo yêu cầu.
- Đánh giá sự phù hợp với nhu cầu/nghiệp vụ và nghiệm thu.

Ý nghĩa quan trọng là **ngay khi tạo một hiện vật ở nhánh trái, nhóm đã nghĩ tới cách kiểm tra nó ở nhánh phải**. Không đợi đến khi có sản phẩm hoàn chỉnh mới bắt đầu hỏi “test cái gì?”.

### 4.2. Các cặp hiện vật và cấp độ kiểm thử thường gặp

| Hiện vật ở nhánh trái | Câu hỏi cần được làm rõ | Cấp độ kiểm thử tương ứng | Ví dụ với đặt vé |
|---|---|---|---|
| Nhu cầu/yêu cầu nghiệp vụ | Giải pháp có đáp ứng mục tiêu và quy trình người dùng? | Acceptance testing | Khách có thể mua vé, hiểu trạng thái và nhận vé đúng không? |
| Yêu cầu hệ thống | Hệ thống có đáp ứng chức năng và thuộc tính đã quy định? | System testing | Luồng chọn ghế, giữ chỗ, thanh toán, phát hành vé có đúng không? |
| Thiết kế kiến trúc | Các thành phần có giao tiếp và phối hợp đúng? | Integration testing | Booking, payment và ticket service trao đổi trạng thái nhất quán không? |
| Thiết kế chi tiết/module | Thành phần có thực hiện logic và hợp đồng nội bộ? | Component/unit testing | Hàm kiểm tra thời hạn và module giữ ghế có xử lý đúng không? |
| Mã nguồn | Hiện thực có tuân thủ thiết kế và quy ước? | Review, static analysis và test ở cấp phù hợp | Có nhánh lỗi, null handling hoặc điều kiện biên bị bỏ sót không? |

Các cặp này là **liên hệ phổ biến**, không phải quan hệ một-một tuyệt đối. Một yêu cầu có thể cần test ở nhiều cấp; một test ở cấp system có thể đồng thời cung cấp bằng chứng cho nhiều yêu cầu.

### 4.3. Lập kế hoạch kiểm thử song song với thiết kế

Khi nhóm phân tích yêu cầu giữ ghế, QA có thể chuẩn bị:

- Câu hỏi làm rõ mốc bắt đầu và kết thúc thời hạn.
- Test condition cho ghế trống, đã giữ, đã bán, hết hạn.
- Acceptance scenario cho hành trình mua vé.
- Test data cho hai khách tranh chấp cùng một ghế.
- Test oracle về tính duy nhất và trạng thái đơn.
- Các phụ thuộc môi trường: database, payment sandbox, message queue.
- Rủi ro cần kiểm tra ở cấp unit, integration và system.

Khi kiến trúc được thiết kế, nhóm bổ sung integration test cho transaction, retry và event. Khi chi tiết module được xác định, developer/QA thiết kế unit test cho logic trạng thái. Khi build sẵn sàng, các test được thực thi ở cấp tương ứng.

### 4.4. Vì sao V-model giúp phát hiện vấn đề sớm?

- Yêu cầu được review trước khi lập trình, giảm mơ hồ.
- Test basis và expected result được chuẩn bị trước khi thực thi.
- Rủi ro tích hợp được xem xét khi thiết kế kiến trúc.
- Unit/component test có thể được thiết kế cùng thiết kế chi tiết.
- Mối liên hệ giữa yêu cầu và test hỗ trợ phân tích tác động khi thay đổi.
- Các bên hiểu rõ hơn bằng chứng nào cần có trước nghiệm thu.

V-model **không tự đảm bảo** mọi defect được phát hiện sớm. Nếu review hời hợt, test basis thiếu, dữ liệu không đại diện hoặc test chỉ được chạy trên môi trường sai, nhóm vẫn có thể bỏ sót vấn đề.

## 5. Verification và validation trong mô hình chữ V

Hai thuật ngữ này liên quan chặt chẽ nhưng không đồng nhất với hai nhánh hình học của chữ V.

- **Verification (xác minh):** kiểm tra hiện vật/sản phẩm có đáp ứng các yêu cầu và tiêu chí đã quy định không.
- **Validation (xác nhận):** đánh giá sản phẩm có phù hợp nhu cầu, mục đích và bối cảnh sử dụng thực tế không.

Có thể dùng câu hỏi ngắn:
- Verification: **“Chúng ta có xây dựng đúng theo đặc tả không?”**
- Validation: **“Chúng ta có xây dựng giải pháp phù hợp nhu cầu không?”**

### 5.1. Cặp bằng chứng không thay thế nhau

| Hoạt động | Bằng chứng verification | Bằng chứng validation |
|---|---|---|
| Review yêu cầu | Yêu cầu rõ, nhất quán, có thể kiểm tra. | Giả định về nhu cầu được thảo luận với người dùng/nghiệp vụ. |
| Thiết kế | Thiết kế đáp ứng ràng buộc và interface đã định. | Prototype hoặc luồng được người dùng đánh giá là phù hợp mục đích. |
| Component test | Logic module đáp ứng thiết kế chi tiết. | Thường chưa đủ để kết luận giá trị sử dụng của sản phẩm. |
| System test | Hệ thống đáp ứng yêu cầu hệ thống. | Có thể hỗ trợ validation nếu kịch bản đại diện nhu cầu thực. |
| Acceptance test/UAT | Tiêu chí nghiệm thu được kiểm tra. | Người đại diện xác nhận giải pháp phù hợp quy trình và mục tiêu. |
| Pilot/vận hành | Dữ liệu và hành vi vận hành đáp ứng tiêu chí kỹ thuật. | Phản hồi và kết quả sử dụng cho biết sản phẩm có giải quyết vấn đề không. |

Không nên hiểu rằng verification chỉ nằm bên trái, validation chỉ nằm bên phải. Review tài liệu có thể giúp xác minh yêu cầu và đồng thời phát hiện giả định nghiệp vụ chưa phù hợp; system/acceptance test có thể cung cấp bằng chứng cho cả hai góc nhìn.

### 5.2. Ví dụ: đặc tả đúng nhưng nhu cầu chưa được đáp ứng

Yêu cầu quy định: “Sau khi giữ ghế, giao diện hiển thị thông báo ‘Giữ chỗ thành công’.” UI test xác nhận đúng chuỗi thông báo. Tuy nhiên, người mua tưởng rằng vé đã được thanh toán và rời khỏi trang.

- **Verification:** UI đáp ứng nội dung đã quy định.
- **Validation:** Cách diễn đạt chưa giúp người dùng hiểu đúng trạng thái.
- **Hành động:** cập nhật tiêu chí thành “Ghế đang được giữ; vé chưa được thanh toán”, thêm thời hạn và bước tiếp theo; sau đó kiểm thử lại cả nội dung lẫn hành trình.

Đây là lý do nhóm cần thu thập phản hồi validation sớm thay vì chỉ hoàn tất các test theo đặc tả cũ.

## 6. Các cấp độ kiểm thử và vai trò trong V-model

### 6.1. Component/unit testing

Kiểm tra hàm, lớp, module hoặc thành phần riêng biệt. Mục tiêu thường là phát hiện lỗi logic, xử lý giá trị biên, trạng thái và hợp đồng nội bộ.

Ví dụ:

- Hàm xác định một lượt giữ đã hết hạn hay chưa.
- Hàm tính tổng tiền sau khuyến mãi.
- Component kiểm tra điều kiện chuyển từ HELD sang SOLD.

**Bằng chứng:** input, expected/actual, assertion, exception, phiên bản mã và phụ thuộc được thay thế hoặc kiểm soát.

Giới hạn: test unit pass không chứng minh database, API, queue hoặc người dùng tương tác đúng.

### 6.2. Integration testing

Kiểm tra tương tác giữa hai hay nhiều thành phần hoặc hệ thống. Phạm vi có thể là module với database, service với message broker, booking với payment hoặc các consumer/provider theo contract.

Ví dụ:

- Booking service lưu lượt giữ vào database.
- Payment service gửi sự kiện thành công.
- Ticket service nhận sự kiện và phát hành vé.
- Retry không tạo đơn hoặc charge trùng.

**Bằng chứng:** request/event ID, response, log/trace, trạng thái database và kết quả đối soát.

Giới hạn: tích hợp một vài thành phần không chứng minh toàn bộ hệ thống hoặc trải nghiệm người dùng.

### 6.3. System testing

Kiểm tra hệ thống tích hợp như một tổng thể so với yêu cầu hệ thống. Có thể gồm chức năng, hiệu năng, bảo mật, khả năng phục hồi, tương thích và các thuộc tính chất lượng khác.

Ví dụ:

- Khách chọn ghế, giữ chỗ, thanh toán và nhận vé.
- Hai khách không thể mua cùng một ghế.
- Hệ thống xử lý timeout và khôi phục trạng thái.
- Quyền truy cập được kiểm soát xuyên các API.

### 6.4. Acceptance testing

Đánh giá hệ thống/giải pháp theo tiêu chí chấp nhận, mục tiêu nghiệp vụ hoặc nhu cầu người dùng. Có thể do khách hàng, người dùng, nghiệp vụ hoặc đại diện được ủy quyền thực hiện; hình thức và phạm vi phụ thuộc tổ chức.

Ví dụ:

- Nhân viên rạp xác nhận quy trình bán vé đáp ứng quy tắc vận hành.
- Đại diện khách hàng kiểm tra báo cáo và luồng đổi vé.
- Người dùng thử tác vụ và xác nhận thông tin trạng thái dễ hiểu.

Acceptance testing không nhất thiết là “một lần test cuối cùng”. Các hoạt động chấp nhận/prototype có thể diễn ra sớm, lặp lại theo từng increment.

### 6.5. Bảng phân biệt nhanh

| Cấp độ | Trọng tâm | Ví dụ failure | Người thường tham gia |
|---|---|---|---|
| Component/unit | Logic và trách nhiệm nhỏ | Tính sai thời hạn giữ ghế | Developer, QA |
| Integration | Giao tiếp và phối hợp | Event thanh toán không tới ticket service | Developer, QA, integration owner |
| System | Hành vi hệ thống tích hợp | Đã thanh toán nhưng không có vé | QA, developer, security/performance specialist |
| Acceptance | Mục đích và tiêu chí chấp nhận | Quy trình mua vé không phù hợp vận hành | Product, nghiệp vụ, khách hàng/người dùng đại diện, QA |

Tên gọi cấp độ có thể khác giữa các tổ chức. Điều quan trọng là nêu ranh giới SUT và câu hỏi cần trả lời.

## 7. Loại kiểm thử là chiều phân loại khác với cấp độ

Cấp độ trả lời **kiểm tra ở phạm vi nào**; loại kiểm thử trả lời **đánh giá thuộc tính hoặc hành vi gì**. Một cấp độ có thể áp dụng nhiều loại kiểm thử.

| Loại kiểm thử | Câu hỏi | Ví dụ áp dụng |
|---|---|---|
| Chức năng | Hành vi nghiệp vụ có đúng? | Giữ ghế, thanh toán, phát hành vé. |
| Hiệu năng | Tốc độ, throughput và tài nguyên có đáp ứng? | Nhiều khách chọn ghế trong giờ cao điểm. |
| Bảo mật | Có thể vượt quyền, lộ dữ liệu hoặc giả mạo giao dịch? | Khách không đọc đơn của người khác; callback được xác thực. |
| Tương thích | Có hoạt động trên nền tảng được hỗ trợ? | Trình duyệt và thiết bị di động. |
| Độ tin cậy/phục hồi | Hệ thống ứng phó lỗi và phục hồi thế nào? | Timeout payment, retry và đối soát. |
| Khả dụng/trợ năng | Người dùng có hiểu và thao tác được? | Thông báo trạng thái giữ ghế, bàn phím và trình đọc màn hình. |
| Hồi quy | Thay đổi có làm hỏng hành vi đang hoạt động? | Sửa giữ ghế nhưng luồng hủy vé vẫn đúng. |

Ví dụ, **security testing** có thể chạy ở cấp component (hàm kiểm tra quyền), integration (API + identity provider), system (truy cập xuyên dịch vụ) và acceptance (quy trình bảo vệ dữ liệu trong bối cảnh nghiệp vụ).

## 8. Lập kế hoạch test từ đầu dự án theo logic chữ V

Một kế hoạch hữu ích liên kết từng hiện vật phát triển với câu hỏi kiểm thử và bằng chứng dự kiến.

### 8.1. Khi nhận nhu cầu và yêu cầu

- Xác định mục tiêu người dùng và kết quả nghiệp vụ.
- Review tính rõ ràng, đầy đủ, nhất quán và khả thi của yêu cầu.
- Làm rõ thuật ngữ, trạng thái, ngoại lệ và quy tắc thời gian.
- Nhận diện rủi ro: bán trùng, thu tiền trùng, mất dữ liệu, rò rỉ thông tin.
- Xác định acceptance criteria và cách xác nhận với người dùng/nghiệp vụ.
- Lập ma trận truy vết sơ bộ giữa yêu cầu, rủi ro và test condition.

### 8.2. Khi thiết kế kiến trúc

- Review interface và hợp đồng giữa các thành phần.
- Xác định dependency thật, sandbox và mock.
- Phân tích transaction, retry, timeout, queue, cache và tính nhất quán.
- Lên kế hoạch integration test và môi trường cần thiết.
- Xác định dữ liệu kiểm thử, quyền, cấu hình và cách đối soát.

### 8.3. Khi thiết kế chi tiết

- Xác định logic, điều kiện biên, state transition và exception.
- Thiết kế unit/component test.
- Xác định test oracle và test data.
- Review khả năng quan sát, logging và testability.
- Xác định test tự động phù hợp.

### 8.4. Khi lập trình và tích hợp

- Chạy static analysis và code review.
- Thực thi unit/component test.
- Tích hợp dần, chạy contract/integration test.
- Ghi build, kết quả và defect.
- Cập nhật test khi requirement/design thay đổi.

### 8.5. Khi kiểm thử hệ thống và chấp nhận

- Chạy system test theo yêu cầu và rủi ro.
- Kiểm thử chức năng và thuộc tính chất lượng.
- Retest defect và regression vùng bị ảnh hưởng.
- Thực hiện UAT/acceptance theo tiêu chí.
- Tổng hợp pass/fail/blocked/not run, coverage và rủi ro tồn dư.
- Trình bằng chứng cho quyết định phát hành.

## 9. Truy vết hai chiều giữa yêu cầu và kiểm thử

**Traceability** giúp biết yêu cầu nào có test, test nào kiểm tra yêu cầu/rủi ro nào và thay đổi ở đâu sẽ ảnh hưởng tới bằng chứng nào.

Ví dụ ma trận rút gọn:

| ID yêu cầu/thiết kế | Rủi ro | Test level | Test ID minh họa | Bằng chứng |
|---|---|---|---|---|
| REQ-HOLD-01: giữ ghế trong thời hạn | Ghế bị giữ sai thời điểm | Component, system | UNIT-HOLD-01, SYS-HOLD-03 | State, expiresAt, API và UI |
| REQ-HOLD-02: không giữ trùng | Bán trùng ghế | Integration, system | INT-RACE-02, SYS-RACE-01 | Request IDs, DB và trạng thái cuối |
| ARCH-PAY-01: callback thanh toán | Thu tiền hoặc phát hành vé trùng | Integration, system | INT-PAY-RETRY-04, SYS-PAY-06 | Payment reference, event ID, ticket records |
| REQ-AUTH-03: bảo vệ dữ liệu đơn | Người khác xem đơn | Component, integration, system | UNIT-AUTH-01, INT-AUTH-03, SYS-AUTH-02 | Ma trận role-resource và response |
| NEED-UX-01: khách hiểu trạng thái | Khách tưởng đã mua vé khi mới giữ | Acceptance/product validation | UAT-UX-01 | Quan sát tác vụ, phản hồi và giới hạn mẫu |

Truy vết cần hai chiều:

- **Từ yêu cầu đến test:** mỗi yêu cầu trọng yếu có bằng chứng phù hợp chưa?
- **Từ test về yêu cầu/rủi ro:** test này đang cung cấp bằng chứng cho điều gì; còn test nào không có căn cứ rõ?

Không phải mọi dòng trong ma trận đều phải có một test riêng ở mọi cấp độ. Hãy chọn test theo rủi ro và ranh giới có thể quan sát failure.

### 9.1. Coverage không chỉ là số lượng test

Có thể theo dõi:
- Requirement coverage: yêu cầu nào có test liên kết.
- Test execution coverage: test nào đã thực thi.
- Risk/scenario coverage: kịch bản rủi ro nào đã có bằng chứng.
- Code coverage: phần mã/nhánh được thực thi.
- Environment/platform coverage: cấu hình và nền tảng nào đã thử.

Các thước đo không thay thế nhau. 100% code coverage không chứng minh oracle đúng; 100% requirement có test liên kết không chứng minh mọi test đã chạy; test pass trong staging không chứng minh production giống staging.

## 10. Quản lý thay đổi trong mô hình tuần tự và chữ V

Yêu cầu và thiết kế có thể thay đổi sau review, phản hồi người dùng, phát hiện rủi ro hoặc giới hạn kỹ thuật. Khi thay đổi, nhóm cần đánh giá ảnh hưởng xuyên các nhánh.

Ví dụ: thời hạn giữ ghế đổi từ 10 phút thành 8 phút.

1. **Yêu cầu:** cập nhật requirement và lý do thay đổi.
2. **Tiêu chí chấp nhận:** sửa mốc thời gian và hành vi tại biên.
3. **Thiết kế:** xem lại server expiry, scheduler, API và UI.
4. **Unit/component test:** cập nhật test logic thời hạn.
5. **Integration test:** kiểm tra database, job hết hạn và retry.
6. **System test:** kiểm tra luồng đặt vé và thanh toán với thời hạn mới.
7. **Acceptance:** xác nhận quy trình mới vẫn phù hợp với khách và vận hành.
8. **Regression:** kiểm tra các luồng liên quan như hủy, thanh toán chậm và mở lại ghế.

Nếu chỉ đổi đồng hồ UI nhưng server vẫn giữ 10 phút, sản phẩm có trạng thái không nhất quán. Ma trận truy vết giúp phát hiện các hiện vật và test cần cập nhật.

### 10.1. Change impact analysis

Khi nhận change request, hỏi:

- Yêu cầu nào bị thay đổi và vì sao?
- Thiết kế/module/service nào phụ thuộc?
- Acceptance criteria và test oracle nào thay đổi?
- Test case nào phải sửa, chạy lại hoặc bổ sung?
- Dữ liệu và môi trường có còn phù hợp?
- Rủi ro mới nào xuất hiện?
- Có ảnh hưởng tương thích ngược hoặc dữ liệu đang tồn tại?
- Ai phê duyệt thay đổi và ai chịu trách nhiệm xác nhận?

Không nên chỉ sửa tài liệu hoặc test expected để phù hợp với implementation hiện tại mà không có quyết định nghiệp vụ.

## 11. Ưu điểm và giới hạn của V-model

### Ưu điểm

- Gắn hoạt động test với yêu cầu và thiết kế ngay từ đầu.
- Khuyến khích xác định test basis, oracle và tiêu chí chấp nhận sớm.
- Tăng khả năng truy vết từ nhu cầu đến bằng chứng.
- Giúp dự đoán môi trường, dữ liệu và dependency cần chuẩn bị.
- Hữu ích cho dự án cần tài liệu, phê duyệt và audit.
- Tạo cơ sở để lập kế hoạch theo cấp độ và trách nhiệm.

### Giới hạn

- Có thể bị áp dụng quá cứng, khiến nhóm ngại điều chỉnh khi yêu cầu thay đổi.
- Tài liệu và ma trận truy vết có thể trở thành thủ tục nếu không được cập nhật.
- Phản hồi người dùng vẫn đến muộn nếu validation chỉ diễn ra cuối dự án.
- Không tự giải quyết được dependency, môi trường không ổn định hoặc test oracle yếu.
- Nếu nhóm hiểu sai các cặp trong chữ V thành ánh xạ một-một, có thể bỏ sót test xuyên cấp độ.
- Không tự bảo đảm thời gian hoặc chi phí kiểm thử; cần quản lý rủi ro và thay đổi.

V-model hữu ích khi dùng như **cách suy nghĩ về sự tương ứng và truy vết**, không phải sơ đồ cứng bắt mọi dự án phải đi qua đúng một đường.

## 12. So sánh mô hình tuần tự và mô hình chữ V

| Tiêu chí | Mô hình tuần tự | Mô hình chữ V |
|---|---|---|
| Cách tổ chức | Các giai đoạn phát triển nối tiếp nhau. | Các giai đoạn phát triển ở nhánh trái liên hệ với cấp độ test ở nhánh phải. |
| Nhấn mạnh | Hoàn thành đầu ra từng giai đoạn và bàn giao. | Lập kế hoạch test, tiêu chí và truy vết từ sớm. |
| Thời điểm thực thi test | Có thể tập trung sau triển khai, tùy dự án. | Test được chuẩn bị sớm; thực thi theo mức sẵn sàng của hiện vật và hệ thống. |
| Test basis | Có thể hình thành theo giai đoạn. | Được liên kết rõ với từng hiện vật phát triển và test level tương ứng. |
| Thay đổi yêu cầu | Có thể gây quay lại nhiều giai đoạn đã hoàn tất. | Dễ phân tích ảnh hưởng qua ma trận truy vết, nhưng vẫn có chi phí thay đổi. |
| Phù hợp | Phạm vi tương đối ổn định, phụ thuộc tuần tự, tài liệu/phê duyệt rõ. | Dự án cần liên kết chặt giữa yêu cầu, thiết kế và test; yêu cầu truy vết cao. |
| Rủi ro | Phản hồi test muộn nếu kiểm thử bị dồn cuối. | Có thể cứng nhắc nếu coi sơ đồ là tuyến tính và không quản lý thay đổi. |

V-model có thể được xem là một cách tổ chức tuần tự nhấn mạnh quan hệ giữa phát triển và kiểm thử. Hai mô hình không nhất thiết là hai lựa chọn đối lập tuyệt đối; tổ chức có thể kết hợp các đặc điểm phù hợp với bối cảnh.

## 13. Điều chỉnh tư duy chữ V trong mô hình lặp và Agile/DevOps

Dự án hiện đại thường phát triển theo increment, sprint hoặc luồng tích hợp liên tục. Điều đó không làm mất giá trị của các cặp liên hệ trong V-model; nhóm có thể áp dụng chúng **trong từng lát cắt nhỏ**.

Ví dụ với mỗi increment đặt vé:

- Làm rõ một phần nhu cầu và acceptance criteria.
- Review thiết kế và rủi ro của phần thay đổi.
- Viết unit test cùng code.
- Chạy integration test trên pipeline.
- Thử system/acceptance scenario trên môi trường tích hợp.
- Thu thập phản hồi người dùng hoặc nghiệp vụ.
- Cập nhật yêu cầu, test và rủi ro cho increment tiếp theo.

~~~mermaid
flowchart LR
    A["Nhu cầu nhỏ / backlog item"] --> B["Acceptance criteria và risk"]
    B --> C["Thiết kế + test design"]
    C --> D["Code + unit test"]
    D --> E["CI: integration / contract"]
    E --> F["System / acceptance"]
    F --> G["Feedback và monitoring"]
    G --> A
~~~

Trong CI/CD:
- Unit test và static checks có thể chạy ở mỗi commit.
- Contract/integration test chạy khi thành phần thay đổi hoặc trước khi hợp nhất.
- System/regression test chạy theo pipeline hoặc trước release.
- Performance/security/resilience test chạy theo rủi ro, lịch hoặc thay đổi có liên quan.
- Acceptance và validation được tổ chức khi có phiên bản đủ đại diện hoặc prototype phù hợp.

Không cần chạy toàn bộ bộ test chậm ở mọi commit. Cần xác định test gate, phạm vi suite và lý do chọn dựa trên rủi ro.

## 14. Chọn mô hình theo bối cảnh và rủi ro

Không có mô hình nào tốt nhất cho mọi dự án. Khi chọn cách tổ chức, xem xét:

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Độ ổn định yêu cầu | Yêu cầu có rõ và ít thay đổi không? |
| Rủi ro nghiệp vụ/kỹ thuật | Failure có thể gây mất tiền, mất dữ liệu, lộ thông tin hoặc gián đoạn không? |
| Quy định và audit | Có yêu cầu phê duyệt, hồ sơ và truy vết chính thức không? |
| Dependency | Có nhiều đối tác, API, hệ thống cũ hoặc môi trường khó kiểm soát không? |
| Khả năng phản hồi | Có thể lấy phản hồi người dùng sớm và thường xuyên không? |
| Khả năng tự động hóa | Có test oracle, dữ liệu và môi trường đủ ổn định để tự động hóa không? |
| Nguồn lực | Nhóm có đủ kỹ năng, thời gian và quyền truy cập để kiểm thử theo kế hoạch không? |

Ví dụ:
- Dự án tích hợp theo hợp đồng, yêu cầu ổn định và audit cao có thể dùng kế hoạch tuần tự/V-model với review và phê duyệt rõ.
- Sản phẩm số thay đổi nhanh có thể dùng sprint/CI, nhưng vẫn duy trì truy vết requirement-risk-test và kiểm tra ở nhiều cấp.
- Hệ thống thanh toán quan trọng có thể kết hợp quy trình phê duyệt chính thức với kiểm thử tự động liên tục và validation theo hành trình.

### 14.1. Ưu tiên kiểm thử theo rủi ro trong mọi mô hình

Dù dùng mô hình nào, cần xem:

1. Hậu quả nếu failure xảy ra.
2. Khả năng hoặc mức phơi nhiễm.
3. Khả năng phát hiện failure trước khi ảnh hưởng người dùng.
4. Độ tin cậy của bằng chứng hiện có.
5. Chi phí và giá trị thông tin của test tiếp theo.

Không nên phân bổ công sức chỉ theo số lượng chức năng hoặc thứ tự tài liệu. Một test concurrency có thể quan trọng hơn nhiều test giao diện ít rủi ro nếu bán trùng ghế là hậu quả nghiêm trọng.

## 15. Ví dụ kế hoạch kiểm thử theo V-model cho một tính năng

### 15.1. Phạm vi và yêu cầu

Tính năng: giữ ghế và mua vé.

- REQ-01: Khách có thể giữ ghế còn trống trong 10 phút.
- REQ-02: Một ghế không có hai lượt giữ còn hiệu lực cùng lúc.
- REQ-03: Callback thanh toán lặp không tạo đơn/charge/vé trùng theo quy tắc nghiệp vụ.
- REQ-04: Khách nhìn thấy rõ trạng thái giữ chỗ và thanh toán.
- REQ-05: Người dùng không thể xem đơn hoặc vé của khách khác.

### 15.2. Liên kết hiện vật và kiểm thử

| Hiện vật | Hoạt động bên trái | Hoạt động test bên phải | Bằng chứng dự kiến |
|---|---|---|---|
| Nhu cầu/REQ-04 | Review hành trình và nội dung trạng thái | Acceptance/usability test | Người dùng hiểu giữ chỗ khác mua vé |
| Yêu cầu hệ thống REQ-01/02/05 | Review trạng thái, quyền, thời hạn | System/security test | API/UI/DB, ma trận quyền |
| Kiến trúc REQ-03 | Review payment callback, retry, transaction | Integration test | Event ID, payment reference, trạng thái |
| Thiết kế component | Review state transition và điều kiện biên | Component/unit test | Expected/actual, test log |
| Source code | Code review, static analysis | Unit và test tự động liên quan | Kết quả CI, commit |

### 15.3. Điều kiện vào/ra minh họa

**Entry criteria cho system test:**
- Build có version rõ và đã qua smoke test.
- Các service và database cần thiết hoạt động.
- Test data, tài khoản theo vai trò và sandbox sẵn sàng.
- Acceptance criteria và test oracle đã được thống nhất.

**Exit criteria để trình release review:**
- Các kịch bản rủi ro cao đã có kết quả hoặc ngoại lệ được ghi.
- Defect blocker/critical có quyết định xử lý rõ.
- Retest và regression liên quan đã hoàn tất.
- Các test blocked/not run, khác biệt môi trường và rủi ro tồn dư được báo cáo.
- Kế hoạch giám sát, rollback/disable và người chịu trách nhiệm đã rõ.

Đây là ví dụ, không phải ngưỡng chuẩn cho mọi sản phẩm. Exit criteria phải được các bên có thẩm quyền thống nhất trước khi đánh giá.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Chờ đến giai đoạn test mới đọc yêu cầu | Phát hiện mơ hồ muộn, chi phí sửa tăng. | Review requirement và chuẩn bị test basis từ sớm. |
| Hiểu V-model là test chỉ bắt đầu sau code | Bỏ lỡ review, test design và validation sớm. | Lập kế hoạch test song song với phát triển hiện vật. |
| Xem các cặp trong V là ánh xạ một-một | Bỏ sót test liên cấp độ và nhiều bằng chứng cho một yêu cầu. | Dùng traceability theo yêu cầu, rủi ro và test. |
| Đánh đồng verification với validation | Test pass theo spec bị coi là sản phẩm phù hợp người dùng. | Nêu rõ câu hỏi và bằng chứng của từng góc nhìn. |
| Coi acceptance test là test UI cuối cùng | Bỏ qua quy trình nghiệp vụ, vận hành và tiêu chí khách hàng. | Xác định người chấp nhận, mục tiêu và phạm vi UAT. |
| Không cập nhật test khi yêu cầu đổi | Expected result lỗi thời, false fail/pass. | Change impact analysis và cập nhật truy vết. |
| Dùng tài liệu thay cho bằng chứng thực thi | Không biết hệ thống thực tế hoạt động ra sao. | Kết hợp review, test run, log và đối soát. |
| Chỉ chạy E2E, bỏ unit/integration | Test chậm, khó khoanh vùng và bỏ sót logic nhỏ. | Phân tầng test theo rủi ro và phản hồi mong muốn. |
| Cho rằng V-model phù hợp mọi dự án | Quy trình cứng, phản hồi chậm khi thay đổi. | Chọn và điều chỉnh mô hình theo bối cảnh. |

## 17. Bài tập thực hành

### Tình huống

Một dự án xây dựng cổng thanh toán cho cửa hàng trực tuyến. Nhóm chọn mô hình chữ V và có các hiện vật:

- Nhu cầu: khách thanh toán nhanh, biết giao dịch đã hoàn tất hay chưa.
- Yêu cầu hệ thống: mỗi yêu cầu thanh toán chỉ được ghi nhận một lần.
- Kiến trúc: checkout service gửi request tới payment provider; callback cập nhật trạng thái đơn.
- Thiết kế chi tiết: hàm xác thực callback và hàm cập nhật trạng thái.
- Bản build: đã có unit test pass, nhưng integration test callback lặp chưa chạy vì sandbox không ổn định.

Trong buổi thử với người dùng, một số người bấm thanh toán lại vì không thấy phản hồi sau khi mạng chậm.

**Yêu cầu:**

1. Xác định cặp hiện vật–cấp độ kiểm thử phù hợp ở từng nhánh V.
2. Phân biệt verification và validation trong tình huống.
3. Đề xuất test condition và expected result cho callback lặp.
4. Nêu các khoảng trống bằng chứng do integration test bị blocked.
5. Đề xuất hành động tiếp theo trước khi quyết định phát hành.

### Gợi ý lời giải

| Hiện vật | Cấp độ/bằng chứng |
|---|---|
| Nhu cầu khách biết giao dịch đã hoàn tất | Acceptance/validation: thử tác vụ và quan sát cách người dùng hiểu trạng thái. |
| Yêu cầu mỗi thanh toán chỉ ghi nhận một lần | System test và acceptance criteria: kiểm tra hành vi end-to-end, không chỉ UI. |
| Kiến trúc checkout–provider–callback | Integration test: xác minh hợp đồng, retry, idempotency và cập nhật trạng thái. |
| Thiết kế hàm xác thực/cập nhật | Component/unit test: chữ ký, trạng thái hợp lệ, dữ liệu biên và lỗi. |

**Verification:** unit test pass hỗ trợ kết luận về logic trong phạm vi test; chưa đủ chứng minh callback lặp qua tích hợp thật được xử lý đúng.

**Validation:** người dùng bấm lại vì không biết trạng thái cho thấy giải pháp chưa đáp ứng tốt nhu cầu nhận biết kết quả; cần cải thiện thông báo và cách tra cứu.

**Test condition:** gửi lại cùng callback hoặc cùng idempotency key sau khi request đầu đã được provider xử lý nhưng client mất phản hồi.

**Expected result:** chỉ một giao dịch có hiệu lực cho yêu cầu; trạng thái đơn có thể truy vấn; không tạo charge/vé trùng; phản hồi cho client nhất quán theo hợp đồng.

**Hành động:** khôi phục sandbox hoặc dựng môi trường fault injection đại diện; chạy integration/system test callback lặp; cập nhật UI trạng thái và validation lại với người dùng; đánh giá rủi ro còn lại trước release review. Không xem blocked là pass.

## 18. Checklist áp dụng mô hình tuần tự và chữ V

### Lập kế hoạch và yêu cầu

- [ ] Mục tiêu, phạm vi, người dùng và rủi ro đã được xác định?
- [ ] Yêu cầu có tiêu chí chấp nhận và oracle có thể kiểm chứng?
- [ ] Hiện vật ở nhánh trái có người review và phiên bản rõ?
- [ ] Test basis và test condition được chuẩn bị trước khi thực thi?

### Thiết kế và kiểm thử

- [ ] Có liên kết phù hợp giữa requirement/design và test level?
- [ ] Component, integration, system và acceptance test có ranh giới rõ?
- [ ] Loại kiểm thử chức năng/phi chức năng được chọn theo rủi ro?
- [ ] Dữ liệu, môi trường, dependency và expected result đã sẵn sàng?
- [ ] Verification và validation có câu hỏi/bằng chứng riêng, dù có thể dùng chung hoạt động?

### Thay đổi và quyết định

- [ ] Yêu cầu thay đổi có phân tích ảnh hưởng và cập nhật traceability?
- [ ] Defect có retest và regression phù hợp?
- [ ] Test blocked/not run và giới hạn môi trường được ghi?
- [ ] Exit criteria và rủi ro tồn dư được xem xét trước release?
- [ ] Có người chịu trách nhiệm quyết định và kế hoạch theo dõi sau phát hành?

## 19. Ghi nhớ

**Mô hình tuần tự** tổ chức các giai đoạn phát triển nối tiếp nhau. **Mô hình chữ V** làm rõ mối liên hệ giữa các hiện vật yêu cầu/thiết kế ở nhánh trái với các cấp độ kiểm thử ở nhánh phải, khuyến khích chuẩn bị test basis, tiêu chí và bằng chứng từ sớm.

Các cặp phổ biến là nhu cầu với acceptance testing, yêu cầu hệ thống với system testing, kiến trúc với integration testing và thiết kế chi tiết với component/unit testing. Đây là quan hệ định hướng, không phải ánh xạ một-một cứng nhắc. Mỗi yêu cầu có thể cần nhiều test ở nhiều cấp; mỗi test phải có ranh giới, oracle và giới hạn rõ.

Trước khi bắt đầu hoặc kết thúc một giai đoạn, hãy hỏi: **“Hiện vật nào đang được tạo ra, cấp độ kiểm thử nào sẽ cung cấp bằng chứng cho nó, nhu cầu người dùng đã được xác nhận ra sao và rủi ro nào vẫn chưa được kiểm tra?”**
