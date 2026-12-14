# Lập kế hoạch theo mục tiêu, phạm vi và nguồn lực

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) chuyển mục tiêu sản phẩm và rủi ro thành mục tiêu kiểm thử rõ ràng; (2) xác định phạm vi kiểm thử, phần ngoài phạm vi và các giả định; (3) chọn mức kiểm thử, loại kiểm thử và cách tiếp cận phù hợp; (4) ước lượng công việc, thời gian và năng lực thực tế; (5) lập kế hoạch cho nhân sự, môi trường, dữ liệu, công cụ và phụ thuộc; (6) xác định mốc, tiêu chí bắt đầu/kết thúc và cơ chế báo cáo; và (7) cập nhật kế hoạch khi rủi ro, yêu cầu hoặc nguồn lực thay đổi.

Bài học thuộc chương **Quy trình kiểm thử** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào câu hỏi: **Làm thế nào tổ chức hoạt động kiểm thử để tạo đủ bằng chứng cho quyết định chất lượng trong giới hạn thời gian, con người và ngân sách?**

## 1. Kế hoạch kiểm thử để làm gì?

Một nhóm chuẩn bị phát hành tính năng thanh toán mới. PO muốn ra mắt trong ba tuần; developer đang hoàn thiện tích hợp; QA có hai người; sandbox của đối tác chỉ hoạt động trong một số khung giờ; dữ liệu thử chưa có các trường hợp hoàn tiền; vận hành cần thời gian kiểm tra cảnh báo và rollback.

Nếu chỉ ghi “QA test toàn bộ chức năng trước ngày phát hành”, nhóm chưa có một kế hoạch có thể thực hiện. Chưa rõ:

- Mục tiêu nào cần được chứng minh và rủi ro nào không được bỏ sót?
- Những thành phần/hành trình nào thuộc phạm vi?
- Cần kiểm thử ở cấp unit, integration, system, acceptance hay performance/security?
- Ai phụ trách test, review kết quả, chuẩn bị dữ liệu và môi trường?
- Công việc nào phải chờ đối tác, developer hoặc đội vận hành?
- Bao nhiêu thời gian dành cho thiết kế test, chạy test, điều tra lỗi, hồi quy và kiểm tra lại?
- Khi nào nhóm được phép kết thúc và ai quyết định phát hành?

**Kế hoạch kiểm thử (test plan)** mô tả mục tiêu, phạm vi, cách tiếp cận, nguồn lực, lịch, trách nhiệm, rủi ro, điều kiện và cách báo cáo cho một hoạt động kiểm thử cụ thể. Kế hoạch giúp nhóm phối hợp, dự báo giới hạn và điều chỉnh có căn cứ.

Kế hoạch không phải lời hứa rằng mọi lỗi sẽ được tìm thấy hoặc mọi test sẽ pass. Nó là **cam kết về hoạt động và bằng chứng dự kiến** trong một phạm vi, với giả định và giới hạn được công khai.

### 1.1. Kế hoạch không đồng nghĩa với danh sách test case

| Tài liệu/khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Test strategy – chiến lược kiểm thử** | Nguyên tắc và cách tiếp cận tổng thể được dùng qua nhiều dự án/thành phần? | Ưu tiên kiểm thử tự động ở unit/API; test rủi ro cao ở tích hợp; UAT do nghiệp vụ xác nhận. |
| **Test plan – kế hoạch kiểm thử** | Đợt kiểm thử cụ thể có mục tiêu, phạm vi, nguồn lực, lịch và tiêu chí gì? | Kế hoạch kiểm thử phiên bản thanh toán 2.5 trong ba tuần. |
| **Test condition/scenario** | Điều kiện/hành vi nào cần được kiểm chứng? | Retry thanh toán sau timeout không tạo giao dịch trùng. |
| **Test case** | Dữ liệu, tiền điều kiện, bước và expected cụ thể là gì? | Gửi lại cùng yêu cầu với cùng idempotency key và kiểm số khoản thu. |
| **Test procedure/script** | Thực thi các bước test theo trình tự nào? | Script setup sandbox, gửi request, đọc trạng thái và thu log. |
| **Test report/summary** | Đã làm gì, kết quả ra sao, còn rủi ro nào? | 82/90 test pass; 2 fail; 3 blocked; 3 chưa chạy; còn một rủi ro cao. |

Một kế hoạch tốt có thể liên kết đến test case, script và bug tracker; không cần chép toàn bộ nội dung của chúng vào một tài liệu dài. **Mức chi tiết phải phù hợp quy mô, độ rủi ro và nhu cầu phối hợp.**

### 1.2. Ai cần dùng kế hoạch?

- **PO/khách hàng/nghiệp vụ:** biết mục tiêu nào được xác nhận, phần nào chưa kiểm và điều kiện chấp nhận.
- **QA/test lead:** tổ chức phạm vi, kỹ thuật, ưu tiên, ước lượng và báo cáo.
- **Developer/kiến trúc sư:** biết môi trường, hợp đồng tích hợp, build và hỗ trợ debug cần chuẩn bị.
- **Vận hành/SRE/DevOps:** lập kế hoạch môi trường, giám sát, diễn tập phục hồi và triển khai.
- **Quản lý dự án/release owner:** điều phối phụ thuộc, mốc thời gian và quyết định khi có thay đổi.
- **Bảo mật/tuân thủ/đối tác:** biết hoạt động chuyên môn và phê duyệt nào cần tham gia.

Ở đội nhỏ, một người có thể giữ nhiều vai trò. Dù vậy, cần xác định ai thực hiện, ai chịu trách nhiệm cuối cùng và ai có quyền chấp nhận rủi ro.

## 2. Bắt đầu từ mục tiêu, không bắt đầu từ số lượng test

Mục tiêu kiểm thử phải gắn với kết quả sản phẩm hoặc quyết định mà nhóm cần đưa ra.

Ví dụ mục tiêu mơ hồ:

> “Kiểm thử chức năng thanh toán thật kỹ.”

Có thể chuyển thành:

> “Trước khi mở rộng phát hành phiên bản 2.5, cung cấp bằng chứng rằng các hành trình thanh toán và hoàn tiền trọng yếu đáp ứng quy tắc nghiệp vụ; cùng một ý định thanh toán không tạo hai khoản thu thành công; timeout được xử lý với trạng thái có thể đối soát; quyền truy cập giao dịch đúng chính sách; và nhóm vận hành có thể phát hiện, xử lý, phục hồi các sự cố đã xác định.”

Mục tiêu thứ hai cho biết **điều gì cần được chứng minh** và giúp chọn hoạt động phù hợp.

### 2.1. Phân biệt mục tiêu sản phẩm và mục tiêu kiểm thử

| Mục tiêu sản phẩm/nghiệp vụ | Mục tiêu kiểm thử tương ứng |
|---|---|
| Khách thanh toán đơn hàng thành công, không bị thu trùng. | Xác minh luồng thành công, retry, timeout, request đồng thời và đối soát. |
| Khách hiểu rõ trạng thái giao dịch. | Đánh giá thông báo, trạng thái trung gian và khả năng tra cứu với người dùng đại diện. |
| Dữ liệu giao dịch được bảo vệ. | Kiểm thử phân quyền, dữ liệu trả về, audit và các luồng truy cập trái phép. |
| Dịch vụ chịu được tải dự kiến. | Đo hiệu năng dưới tải đã định nghĩa, kiểm tra ngưỡng và điểm suy giảm. |
| Đội vận hành có thể ứng phó sự cố. | Diễn tập cảnh báo, runbook, rollback, phục hồi và đối soát. |

Mục tiêu kiểm thử không nên chỉ nói “đạt 90% coverage” hay “không còn bug”. Những chỉ số đó không tự cho biết sản phẩm đáp ứng nhu cầu nào hoặc mức rủi ro nào còn lại.

### 2.2. Dùng mục tiêu SMART một cách thực tế

Có thể diễn đạt mục tiêu theo hướng cụ thể, có cách đo, khả thi, liên quan và có thời hạn. Ví dụ:

- **Cụ thể:** kiểm chứng retry và timeout của thanh toán.
- **Có cách đo:** tất cả test condition trọng yếu trong ma trận thanh toán có kết quả và bằng chứng; không còn defect nghiêm trọng chưa xử lý theo tiêu chí phát hành.
- **Khả thi:** có sandbox, dữ liệu thử, developer hỗ trợ và đủ thời gian.
- **Liên quan:** gắn với rủi ro thu trùng và trạng thái không rõ.
- **Có thời hạn:** hoàn thành trước mốc quyết định release đã thống nhất.

SMART là gợi ý giúp diễn đạt rõ, không phải công thức thay thế đánh giá rủi ro. Một mục tiêu có số đo nhưng đo sai điều quan trọng vẫn là mục tiêu kém.

### 2.3. Xác định câu hỏi quyết định

Trước khi lập hoạt động, hỏi:

1. Nhóm cần quyết định gì ở cuối đợt kiểm thử: chấp nhận tính năng, cho phép triển khai, hay đánh giá một rủi ro cụ thể?
2. Ai là người sử dụng kết quả?
3. Nếu bằng chứng không đạt, nhóm có phương án sửa, giảm phạm vi, trì hoãn hay chấp nhận rủi ro không?
4. Những điều kiện nào bắt buộc phải đạt theo hợp đồng, chính sách, an toàn, bảo mật hoặc quy định?
5. Phần nào không thể kiểm trong đợt này và cần ghi rõ?

Khi quyết định cuối cùng được xác định, kế hoạch sẽ tránh thu thập những chỉ số không phục vụ hành động.

## 3. Xác định phạm vi: kiểm gì, không kiểm gì và vì sao?

**Scope – phạm vi kiểm thử** là ranh giới các sản phẩm công việc, chức năng, hành trình, thuộc tính chất lượng và điều kiện được kiểm trong một đợt.

### 3.1. In-scope và out-of-scope

Ví dụ cho bản phát hành thanh toán:

| Trong phạm vi (in-scope) | Ngoài phạm vi (out-of-scope) trong đợt này |
|---|---|
| Tạo yêu cầu thanh toán cho đơn hợp lệ. | Thay đổi thiết kế UI của trang danh mục không liên quan. |
| Trạng thái thành công, thất bại, timeout và retry. | Kiểm thử toàn bộ hệ thống vận chuyển của bên thứ ba. |
| Đối soát giao dịch sandbox và trạng thái đơn. | Kiểm toán độc lập toàn bộ hạ tầng doanh nghiệp. |
| Phân quyền xem giao dịch trong các vai trò liên quan. | Kiểm thử các trình duyệt đã hết thời hạn hỗ trợ. |
| Kiểm thử hồi quy những luồng đơn hàng bị ảnh hưởng. | Kiểm thử tải vượt xa mục tiêu vận hành đã thống nhất nếu chưa có môi trường phù hợp. |

Ghi ngoài phạm vi không có nghĩa rủi ro đó không tồn tại. Cần nêu **lý do**, **giả định**, **tác động** và **cách xử lý thay thế** nếu phần ngoài phạm vi vẫn có ảnh hưởng tới quyết định.

### 3.2. Phạm vi theo chiều chức năng và phi chức năng

- **Chức năng:** luồng chính, ngoại lệ, trạng thái, quy tắc nghiệp vụ, quyền.
- **Hiệu năng:** tải đồng thời, thời gian phản hồi, throughput, tài nguyên.
- **Độ tin cậy:** timeout, retry, mất kết nối, phục hồi, tính nhất quán.
- **Bảo mật/riêng tư:** phân quyền, dữ liệu nhạy cảm, audit, xử lý đầu vào.
- **Khả dụng và tiếp cận:** khả năng hoàn thành tác vụ, thông báo, bàn phím, trình đọc màn hình khi thuộc phạm vi hỗ trợ.
- **Tương thích:** trình duyệt, thiết bị, phiên bản API, hệ điều hành được hỗ trợ.
- **Khả năng vận hành:** quan sát, cảnh báo, triển khai, rollback, backup/restore khi cần.

Không phải tính năng nào cũng cần tất cả loại test với cùng độ sâu. Mục tiêu và rủi ro quyết định phạm vi.

### 3.3. Xác định phạm vi theo rủi ro

Một cách ưu tiên đơn giản:

\[
\text{Risk priority} \approx \text{Likelihood} \times \text{Impact}
\]

Đây là thang định tính nếu chấm điểm; không phải xác suất chính xác. Cần bổ sung nghĩa vụ bắt buộc, khả năng phát hiện, khả năng phục hồi, độ không chắc chắn và phạm vi người dùng chịu ảnh hưởng.

| Rủi ro | Khả năng (1–3) | Tác động (1–3) | Điểm thô | Hành động dự kiến |
|---|---:|---:|---:|---|
| Retry thanh toán tạo khoản thu trùng | 2 | 3 | 6 | Test tích hợp, đồng thời, đối soát và regression. |
| Người không có quyền xem giao dịch | 1 | 3 | 3 | Kiểm soát bảo mật bắt buộc theo policy dù điểm thô thấp. |
| Màn hình hiển thị lệch ở thiết bị phụ | 2 | 1 | 2 | Kiểm tra trên thiết bị hỗ trợ và xử lý theo tác động. |
| Timeout không có trạng thái tra cứu | 2 | 3 | 6 | Test lỗi phụ thuộc, UX và quy trình hỗ trợ. |

**Không xếp rủi ro chỉ theo số defect đã có.** Rủi ro mới, ít xảy ra nhưng tác động lớn vẫn có thể cần kiểm soát ưu tiên.

### 3.4. Ma trận truy vết mục tiêu – rủi ro – test

| Mục tiêu | Rủi ro | Điều kiện kiểm thử | Bằng chứng |
|---|---|---|---|
| Không thu trùng | Retry cùng ý định tạo giao dịch thứ hai | Gửi lại cùng request sau timeout | Số giao dịch sandbox, trạng thái đơn, trace |
| Trạng thái dễ hiểu | Khách hiểu nhầm timeout là thất bại chắc chắn | Mất phản hồi nhưng xử lý server tiếp tục | Kết quả UI, quan sát người dùng, state |
| Bảo vệ giao dịch | Vượt quyền xem đơn khác | Token người dùng A truy vấn đơn B | Response, dữ liệu trả về, audit |
| Phục hồi được | Dịch vụ phụ thuộc ngừng giữa xử lý | Giả lập lỗi có kiểm soát | Metric, alert, runbook, trạng thái phục hồi |

Ma trận này giúp kiểm tra rằng mỗi hoạt động có mục đích và mỗi rủi ro trọng yếu có bằng chứng dự kiến.

## 4. Chọn cách tiếp cận và mức kiểm thử

Kế hoạch cần mô tả **cách** nhóm sẽ tạo bằng chứng, chứ không chỉ liệt kê chức năng.

### 4.1. Chọn cấp độ kiểm thử

| Cấp độ | Mục đích | Ví dụ cho thanh toán |
|---|---|---|
| **Unit test** | Kiểm tra logic nhỏ, nhanh, cô lập. | Tính số tiền, kiểm tra quy tắc chuyển trạng thái. |
| **Component test** | Kiểm tra một thành phần cùng các phụ thuộc được kiểm soát. | Payment adapter với mock theo contract. |
| **Integration test** | Kiểm tra tương tác giữa dịch vụ và hệ thống. | Order service, database và payment sandbox. |
| **System/E2E test** | Kiểm tra hành trình xuyên hệ thống. | Khách tạo đơn, thanh toán và nhận xác nhận. |
| **Acceptance/UAT** | Xác nhận sản phẩm đáp ứng nhu cầu và quy tắc nghiệp vụ. | Nghiệp vụ kiểm tra trạng thái thanh toán, hoàn và đối soát. |

Test ở cấp thấp thường phản hồi nhanh và khoanh vùng nguyên nhân tốt; test ở cấp cao chứng minh được nhiều tương tác thực hơn nhưng thường tốn thời gian và dễ phụ thuộc môi trường. Kế hoạch cần cân bằng, không mặc định mọi trường hợp đều phải chạy qua UI E2E.

### 4.2. Chọn loại kiểm thử theo rủi ro

- **Functional:** quy tắc, luồng chính, ngoại lệ.
- **Regression:** hành vi cũ bị ảnh hưởng bởi thay đổi mới.
- **Exploratory:** khám phá hành vi chưa dự đoán, giao diện và tình huống bất thường.
- **Performance/load/stress:** hiệu năng trong tải dự kiến hoặc điều kiện vượt ngưỡng có kiểm soát.
- **Security:** phân quyền, dữ liệu, lạm dụng và kiểm soát.
- **Reliability/recovery:** mất kết nối, timeout, retry, restart, rollback.
- **Compatibility/accessibility/usability:** phạm vi thiết bị, môi trường và nhóm người dùng đã xác định.
- **Acceptance:** kết quả nghiệp vụ trong bối cảnh thực tế.

Một kế hoạch cần nói **vì sao** chọn loại test, phạm vi và độ sâu nào; không chỉ liệt kê danh sách loại test.

### 4.3. Thủ công hay tự động?

| Tiêu chí | Tự động hóa phù hợp khi | Thủ công/khám phá phù hợp khi |
|---|---|---|
| Tính lặp lại | Test chạy nhiều lần, đầu vào và expected ổn định. | Cần thay đổi hướng khám phá dựa trên quan sát. |
| Oracle | Kết quả có thể kiểm tra tự động rõ ràng. | Đánh giá trải nghiệm, ngôn ngữ, mức dễ hiểu cần con người. |
| Dữ liệu/môi trường | Có thể setup/reset cô lập và tái lập. | Môi trường thực tế hoặc tương tác phức tạp cần quan sát trực tiếp. |
| Chi phí vòng đời | Lợi ích chạy lại lớn hơn chi phí tạo và bảo trì. | Tự động hóa không ổn định hoặc chi phí duy trì vượt giá trị. |
| Rủi ro | Regression trọng yếu cần tín hiệu nhanh và thường xuyên. | Tình huống mới, bất ngờ, exploratory và usability. |

Kế hoạch có thể phối hợp: unit/API regression tự động; exploratory và UAT thủ công; security/performance dùng công cụ chuyên biệt và đánh giá chuyên môn.

**Không đặt mục tiêu tự động hóa 100% chỉ để có một con số đẹp.** Tự động hóa test sai oracle hoặc flaky có thể làm đội mất niềm tin, tăng thời gian triage và che giấu lỗi thật.

## 5. Ước lượng khối lượng công việc

Ước lượng kiểm thử là dự báo nguồn lực cần để thiết kế, chuẩn bị, thực hiện, phân tích, báo cáo và hoàn tất các hoạt động trong phạm vi.

### 5.1. Phân rã công việc trước khi ước lượng

Có thể dùng WBS (work breakdown structure) ở mức đủ thực dụng:

1. Đọc yêu cầu, xác định rủi ro và làm rõ oracle.
2. Lập ma trận phạm vi/test condition.
3. Thiết kế test case và review.
4. Chuẩn bị môi trường, quyền, dữ liệu, sandbox.
5. Xây hoặc cập nhật test automation.
6. Chạy unit/integration/system/acceptance test.
7. Triage defect, tái hiện và phối hợp sửa.
8. Chạy lại, regression và xác nhận bản sửa.
9. Tổng hợp bằng chứng, báo cáo và họp quyết định.
10. Cleanup dữ liệu, bàn giao và lưu hồ sơ.

Nếu chỉ ước lượng “thực thi 100 test case mất hai ngày”, nhóm có thể bỏ quên phần thiết kế, setup, debug, test lại và báo cáo.

### 5.2. Các cách ước lượng thường dùng

**Ước lượng theo chuyên gia:** người từng làm việc tương tự đánh giá dựa trên độ phức tạp, phụ thuộc và dữ liệu lịch sử. Nên ghi giả định và mức tin cậy.

**Ước lượng tương tự (analogous):** dùng dự án/đợt trước có đặc điểm gần giống, điều chỉnh theo phạm vi và điều kiện hiện tại.

**Ước lượng phân rã (bottom-up):** chia nhỏ hoạt động, ước lượng từng phần rồi cộng lại. Phù hợp khi phạm vi đủ rõ.

**Ước lượng ba điểm (three-point):**

- \(O\): optimistic – thuận lợi.
- \(M\): most likely – có khả năng nhất.
- \(P\): pessimistic – bất lợi.

Một công thức đơn giản kiểu PERT:

\[
E=\frac{O+4M+P}{6}
\]

Ví dụ công việc thiết kế và chạy integration test có \(O=2\) ngày, \(M=3\) ngày, \(P=6\) ngày:

\[
E=\frac{2+4(3)+6}{6}=\frac{20}{6}\approx3{,}33\text{ ngày}
\]

Con số là **ước lượng kỳ vọng theo giả định**, không phải lịch cam kết chính xác. Cần ghi yếu tố khiến kịch bản bất lợi xảy ra, ví dụ sandbox không ổn định hoặc thiếu dữ liệu.

### 5.3. Ước lượng theo loại công việc

| Công việc | Những yếu tố làm thay đổi ước lượng |
|---|---|
| Phân tích yêu cầu | Độ rõ, số bên liên quan, số ngoại lệ, thay đổi liên tục. |
| Thiết kế test | Số điều kiện, rủi ro, dữ liệu, tổ hợp và review cần thiết. |
| Chuẩn bị môi trường | Số hệ thống, quyền, cấu hình, sandbox, dependency. |
| Chuẩn bị dữ liệu | Quan hệ dữ liệu, trạng thái đặc biệt, khả năng reset, bảo mật. |
| Automation | Framework sẵn có, locator/API ổn định, setup, CI và bảo trì. |
| Thực thi | Số test, thời gian chạy, mức song song, thiết bị, độ ổn định. |
| Triage/sửa/test lại | Tỷ lệ fail dự kiến, độ khó tái hiện, số nhóm phụ thuộc. |
| Báo cáo/quyết định | Mức yêu cầu bằng chứng, stakeholder và quy trình phê duyệt. |

### 5.4. Phân biệt effort và elapsed time

- **Effort:** tổng thời gian lao động cần bỏ ra, ví dụ 12 người-giờ.
- **Elapsed time:** thời gian lịch từ lúc bắt đầu đến khi hoàn thành, ví dụ 3 ngày.
- **Capacity:** năng lực thực tế nhóm có thể dành cho công việc trong một khoảng thời gian.

Một hoạt động cần 24 giờ công không nhất thiết hoàn thành trong một ngày với ba người. Có thể tồn tại công việc tuần tự, thời gian chờ môi trường, phụ thuộc đối tác hoặc một chuyên gia chỉ rảnh vài giờ. **Không chia tổng effort cho số người rồi mặc định ra lịch**, nếu công việc không thể song song hoàn toàn.

## 6. Tính năng lực nguồn lực thực tế

Nguồn lực không chỉ là số tester. Kế hoạch cần xem ai có kỹ năng, thời gian, quyền và công cụ để hoàn thành việc.

### 6.1. Tính capacity

Giả sử một QA có 8 giờ làm việc mỗi ngày. Trong một tuần:

- 40 giờ làm việc danh nghĩa.
- 5 giờ họp và phối hợp.
- 4 giờ hỗ trợ công việc khác.
- 3 giờ dự phòng cho việc vận hành/gián đoạn đã biết.

Capacity có thể dành cho kế hoạch:

\[
40-5-4-3=28\text{ giờ/tuần}
\]

Nếu có hai QA với lịch tương tự, capacity dự kiến là 56 giờ/tuần. Đây chỉ là phép tính minh họa; cần xem ngày nghỉ, kỹ năng chuyên biệt, thời gian làm việc chung và phụ thuộc.

**Không nên lập kế hoạch 100% lịch của từng người**. Không có buffer, một bug nghiêm trọng hoặc môi trường gián đoạn sẽ làm toàn bộ lịch trượt.

### 6.2. Các vai trò và kỹ năng

| Vai trò/kỹ năng | Trách nhiệm trong kế hoạch | Rủi ro nếu thiếu |
|---|---|---|
| QA/test lead | Phạm vi, ưu tiên, điều phối, báo cáo | Không có một bức tranh tổng thể. |
| Tester chức năng | Test case, exploratory, triage | Bỏ sót hành vi nghiệp vụ và ngoại lệ. |
| Automation engineer | Framework, CI, regression | Test tự động chậm hoặc không ổn định. |
| Developer | Unit/integration, debug, sửa lỗi | QA phải tự suy đoán nguyên nhân kỹ thuật. |
| BA/PO | Quy tắc, oracle, acceptance criteria | Expected mơ hồ hoặc thay đổi không kiểm soát. |
| DevOps/SRE | Môi trường, log, monitoring, rollback | Không kiểm chứng được điều kiện vận hành. |
| Security/performance specialist | Kiểm thử chuyên biệt | Rủi ro chuyên môn cao không được đánh giá đủ. |
| Người dùng/UAT representative | Validation, trải nghiệm và nghiệp vụ thực | Sản phẩm đúng code nhưng không phù hợp nhu cầu. |

Một người có thể kiêm nhiệm nhưng cần phân bổ thời gian thực. Kế hoạch không thể ghi “developer hỗ trợ khi cần” nếu không có cam kết năng lực tối thiểu trong giai đoạn test.

### 6.3. Phụ thuộc vào người và năng lực hiếm

Nếu chỉ một người biết cấu hình sandbox hoặc chạy security test, đây là **single point of failure** cho lịch kiểm thử. Cần:

- Ghi người phụ trách chính và người thay thế nếu có.
- Chuẩn bị tài liệu/runbook.
- Đặt lịch sử dụng sandbox và thiết bị sớm.
- Xác định thời gian hỗ trợ từ đối tác.
- Ưu tiên hoạt động có dependency cao trước khi dependency trở thành nút thắt.

## 7. Lập kế hoạch môi trường, dữ liệu và công cụ

### 7.1. Môi trường

Một môi trường test cần được mô tả đủ để người khác hiểu kết quả có ý nghĩa trong điều kiện nào:

- Phiên bản ứng dụng, API, database schema và dependency.
- Cấu hình, feature flag, region, locale và timezone.
- Kết nối với mock, sandbox hay hệ thống thật.
- Tài nguyên, giới hạn tải và quyền truy cập.
- Log, metric, trace và cơ chế thu thập bằng chứng.
- Quy trình reset, backup, rollback và cleanup.

Không dùng kết quả performance trên một máy nhỏ để kết luận hệ thống production đáp ứng tải lớn. Không dùng sandbox có hành vi khác contract thật mà không ghi rõ giới hạn.

### 7.2. Dữ liệu

Kế hoạch dữ liệu nên trả lời:

1. Cần những trạng thái và loại dữ liệu nào?
2. Ai tạo, kiểm duyệt và làm mới dữ liệu?
3. Dữ liệu có thể dùng lại giữa các test không?
4. Có thể chạy song song mà không xung đột không?
5. Dữ liệu có chứa thông tin cá nhân/nhạy cảm không?
6. Cách dọn dữ liệu và kiểm tra side effect sau test?

Nên ưu tiên dữ liệu tổng hợp hoặc đã được xử lý phù hợp. Giao dịch thanh toán, email/SMS và thao tác có tác động bên ngoài cần sandbox hoặc sink thử.

### 7.3. Công cụ

Công cụ có thể gồm:

- Test management hoặc bảng theo dõi test.
- Bug tracker và liên kết với commit/build.
- CI pipeline và báo cáo test.
- Browser/device farm hoặc thiết bị thật.
- API client, mock server, contract testing.
- Load/security testing tool.
- Log/metric/trace dashboard.
- Kho lưu bằng chứng và báo cáo.

Không phải dự án nào cũng cần mua công cụ mới. Cần xác định **công cụ nào đang có, quyền truy cập, chi phí, người vận hành và khả năng tích hợp** trước khi đưa vào kế hoạch.

## 8. Lập lịch và sắp xếp phụ thuộc

Một lịch kiểm thử nên phản ánh thứ tự phụ thuộc và mốc quyết định, không chỉ chia đều ngày cho từng nhóm.

### 8.1. Trình tự công việc tham khảo

~~~mermaid
flowchart TD
  A["Mục tiêu, phạm vi, rủi ro"] --> B["Acceptance criteria và test design"]
  B --> C["Môi trường, dữ liệu, sandbox"]
  C --> D["Build và smoke test"]
  D --> E["Unit / integration / contract"]
  E --> F["System / E2E / exploratory"]
  F --> G["UAT và kiểm tra vận hành"]
  G --> H["Triage, fix, retest, regression"]
  H --> I["Báo cáo và quyết định release"]
~~~

Một số hoạt động có thể song song:

- QA review yêu cầu trong khi developer chuẩn bị unit test.
- DevOps chuẩn bị môi trường trong khi BA xác nhận dữ liệu và quy tắc.
- Automation engineer cập nhật regression trong khi tester thiết kế exploratory charter.

Nhưng một số việc phải tuần tự: không thể chạy test trên build chưa deploy; không thể kết luận UAT nếu acceptance criteria chưa thống nhất; không thể kiểm callback nếu sandbox chưa cấp quyền.

### 8.2. Mốc quan trọng

| Mốc | Điều kiện để đi tiếp |
|---|---|
| **Scope/criteria agreed** | Mục tiêu, phạm vi, rủi ro và expected trọng yếu được thống nhất. |
| **Environment ready** | Build, dữ liệu, quyền, dependency và quan sát đủ để test. |
| **Smoke passed** | Hệ thống có thể khởi động và các luồng cơ bản đủ ổn định để test sâu. |
| **Test execution complete** | Test trong phạm vi đã chạy hoặc có trạng thái chưa chạy kèm lý do. |
| **Defect triage complete** | Lỗi được phân loại, ưu tiên và có chủ sở hữu. |
| **Retest/regression complete** | Bản sửa được xác minh; luồng liên quan được kiểm lại. |
| **UAT/operational readiness** | Nghiệp vụ/người dùng và vận hành có bằng chứng theo tiêu chí đã định. |
| **Release decision** | Báo cáo, rủi ro còn lại và người quyết định đã được xác định. |

### 8.3. Buffer và đường găng

**Critical path – đường găng** là chuỗi công việc phụ thuộc quyết định thời gian hoàn thành sớm nhất. Ví dụ chờ đối tác cấp sandbox, rồi mới kiểm tích hợp, sau đó mới chạy UAT có thể nằm trên đường găng.

**Buffer – thời gian dự phòng** giúp hấp thụ biến động hợp lý: lỗi khó tái hiện, build trễ, môi trường gián đoạn, cần chạy lại. Buffer không phải thời gian “rảnh để nhét thêm scope”; khi sử dụng cần ghi lý do và ảnh hưởng.

### 8.4. Ví dụ lịch ba tuần

| Tuần | Công việc chính | Kết quả mong đợi | Phụ thuộc |
|---|---|---|---|
| **Tuần 1** | Chốt mục tiêu/scope; review yêu cầu; thiết kế test; chuẩn bị dữ liệu và sandbox; unit/contract test sớm. | Test basis, risk matrix, test case trọng yếu, môi trường sẵn sàng. | PO/BA, developer, đối tác. |
| **Tuần 2** | Integration, API, retry/timeout, security và exploratory; triage hằng ngày. | Bằng chứng tích hợp; danh sách defect và rủi ro cập nhật. | Build ổn định, sandbox, log. |
| **Tuần 3** | System/E2E, regression, UAT, operational readiness, fix/retest, báo cáo và quyết định. | Kết quả theo tiêu chí; danh sách tồn tại; release recommendation. | Bản sửa, người dùng đại diện, vận hành. |

Lịch trên minh họa cấu trúc. Nếu đối tác chỉ mở sandbox ở tuần 3 hoặc UAT có nhiều lỗi nghiêm trọng, nhóm cần điều chỉnh mốc và phạm vi; không giả định mọi dự án đều phù hợp lịch ba tuần.

## 9. Entry criteria và exit criteria

**Entry criteria – điều kiện bắt đầu** xác định khi nào một hoạt động có thể thực hiện với chất lượng bằng chứng chấp nhận được. **Exit criteria – điều kiện kết thúc** xác định khi nào có thể dừng hoạt động hoặc đưa ra khuyến nghị.

### 9.1. Ví dụ entry criteria

Trước integration test thanh toán:

- Build đã deploy đúng phiên bản vào môi trường test.
- Contract/API và acceptance criteria trọng yếu đã được duyệt.
- Sandbox, tài khoản, quyền và dữ liệu thử hoạt động.
- Database schema/migration đúng phiên bản.
- Có log/trace cần thiết để truy vết.
- Unit/smoke test cơ bản đạt ngưỡng đã thống nhất.
- Dependency có lịch sử dụng và người hỗ trợ rõ.

Nếu thiếu điều kiện, trạng thái có thể là **Blocked**, không nên báo fail sản phẩm khi chưa thực sự kiểm được hành vi.

### 9.2. Ví dụ exit criteria

Trước quyết định release:

- Các test condition trọng yếu theo rủi ro đã có kết quả hoặc có ngoại lệ được ghi rõ.
- Không còn defect severity cao chưa có biện pháp xử lý/chấp nhận theo thẩm quyền.
- Bản sửa đã retest và regression ở phạm vi bị ảnh hưởng.
- UAT đạt tiêu chí nghiệp vụ đã thống nhất hoặc có quyết định rõ về phần chưa đạt.
- Kiểm tra bảo mật/vận hành bắt buộc có bằng chứng.
- Môi trường, dữ liệu, monitoring, rollback và hỗ trợ đã sẵn sàng theo yêu cầu.
- Báo cáo nêu test đã chạy, chưa chạy, blocked, giới hạn và rủi ro còn lại.

Không nên đặt exit criteria “100% test pass” một cách máy móc nếu có test không liên quan, test flaky hoặc test bị blocked. Tuy nhiên, không được dùng ngoại lệ để che giấu test trọng yếu chưa đạt. Mỗi ngoại lệ cần lý do, tác động, chủ sở hữu và quyền chấp nhận.

### 9.3. Không đồng nhất exit criteria với release approval

QA có thể kết luận “đã hoàn thành các hoạt động test trong phạm vi, còn hai rủi ro được ghi nhận”. Đó là báo cáo kiểm thử. **Quyết định release** thuộc vai trò được tổ chức phân quyền, có thể xem thêm ràng buộc kinh doanh, pháp lý, vận hành và bảo mật.

## 10. Quản lý defect trong kế hoạch

Kế hoạch phải mô tả cách xử lý khi test tìm thấy sai lệch:

1. Ghi defect với bước tái hiện, input, expected/actual, build, môi trường và bằng chứng.
2. Phân loại nguồn: sản phẩm, test code, dữ liệu, môi trường, yêu cầu chưa rõ.
3. Đánh giá severity, priority, khả năng tái hiện và phạm vi ảnh hưởng.
4. Chỉ định người phụ trách và mục tiêu xử lý.
5. Khi có bản sửa, retest defect và regression phần có liên quan.
6. Cập nhật rủi ro, lịch, phạm vi và exit criteria nếu cần.

### 10.1. Severity và priority

- **Severity:** mức nghiêm trọng của tác động khi lỗi xảy ra.
- **Priority:** mức ưu tiên xử lý trong bối cảnh thời gian, release, phụ thuộc và rủi ro.
- Một defect có severity cao có thể priority cao; nhưng priority cũng phụ thuộc khả năng xảy ra, số người ảnh hưởng và biện pháp tạm thời.
- Không nên để người phát hiện tự quyết định một mình; triage cần đúng người nghiệp vụ và kỹ thuật.

### 10.2. Lập kế hoạch thời gian cho triage và sửa lỗi

Nếu lịch chỉ dành thời gian viết và chạy test, defect sẽ dồn vào cuối đợt. Nên dành thời gian cho:

- Họp triage ngắn, đều đặn.
- Developer điều tra và sửa.
- QA retest bản sửa.
- Regression để kiểm tra tác dụng phụ.
- Reopen nếu lỗi chưa được xử lý đúng.
- Cập nhật báo cáo và quyết định.

Có thể lập một **giả định tỷ lệ effort** ban đầu rồi điều chỉnh theo dữ liệu lịch sử. Ví dụ, nếu nhóm dành 40 giờ test execution, có thể dự phòng thêm 12–20 giờ cho triage/retest/regression tùy độ ổn định của sản phẩm. Đây chỉ là **khoảng lập kế hoạch minh họa**, không phải tỷ lệ chuẩn chung.

## 11. Theo dõi tiến độ và báo cáo có ý nghĩa

Báo cáo tốt cần giúp người đọc biết **đã kiểm gì, còn gì chưa kiểm, vì sao và rủi ro là gì**.

### 11.1. Trạng thái test

Có thể dùng:

- **Pass:** actual phù hợp expected trong điều kiện đã xác định.
- **Fail:** actual khác expected; cần issue/triage.
- **Blocked:** không thể thực thi hoặc kết luận do dependency/setup/môi trường.
- **Not run:** chưa thực hiện.
- **Inconclusive:** có thực thi nhưng bằng chứng/oracle chưa đủ để kết luận.
- **Skipped/Not applicable:** không chạy theo phạm vi/điều kiện đã được giải thích.

Trạng thái phải có định nghĩa nhất quán. Không đổi test fail thành skipped chỉ để cải thiện tỷ lệ pass.

### 11.2. Chỉ số tiến độ

| Chỉ số | Cách dùng | Cảnh báo |
|---|---|---|
| Số test đã chạy / dự kiến | Theo dõi tiến độ thực thi | Không cho biết test quan trọng đã chạy chưa. |
| Pass/fail/blocked/not run | Thể hiện trạng thái rõ | Tỷ lệ pass cao có thể do bỏ qua test rủi ro. |
| Risk coverage | Rủi ro trọng yếu đã có test/evidence phù hợp | Cần định nghĩa trọng số và cách tính minh bạch. |
| Defect theo severity và vùng | Nhận diện điểm nóng và mức tác động | Khử duplicate và phân biệt test/env issue. |
| Thời gian triage và sửa | Phản ánh khả năng phản hồi | Phụ thuộc độ phức tạp và quy trình nhóm. |
| Flaky test rate | Theo dõi độ tin cậy của automation | Không coi mọi flaky là lỗi test; có thể là race sản phẩm. |
| Môi trường availability | Đo thời gian có thể kiểm thử | Phải nêu cách đo và dependency. |

### 11.3. Ví dụ risk coverage

Giả sử nhóm xác định bốn rủi ro và trọng số ưu tiên:

| Rủi ro | Trọng số | Có test/evidence đạt? |
|---|---:|---|
| Thu trùng khi retry | 40 | Có |
| Timeout không rõ trạng thái | 30 | Có |
| Vượt quyền xem giao dịch | 20 | Chưa |
| Email sai người nhận | 10 | Có |

Một cách tính minh họa:

\[
\text{Risk coverage}
=\frac{\text{Tổng trọng số rủi ro có bằng chứng đạt}}{\text{Tổng trọng số rủi ro trong phạm vi}}\times100\%
\]

\[
=\frac{40+30+10}{100}\times100\%=80\%
\]

80% không có nghĩa “80% chất lượng” hoặc “có thể release”. Rủi ro vượt quyền có trọng số 20 nhưng có thể là kiểm soát bảo mật bắt buộc; nó cần được xử lý theo policy dù tỷ lệ tổng thể cao. Không nên để trọng số tổng che mất điều kiện không thể thương lượng.

### 11.4. Cấu trúc báo cáo ngắn

Một test summary có thể gồm:

~~~text
Bản build/môi trường: 2.5.0-rc1 / Staging sandbox
Mục tiêu: xác minh thanh toán, retry, timeout và quyền truy cập
Phạm vi: AC-01..AC-08; ghi rõ mục ngoài phạm vi
Kết quả: 86 test đã chạy; 78 pass; 3 fail; 2 blocked; 3 inconclusive
Rủi ro trọng yếu: 4/5 có bằng chứng đạt; quyền truy cập giao dịch còn blocked
Defect: 1 High, 2 Medium; chủ sở hữu và trạng thái được liên kết
Giới hạn: sandbox đối tác không hỗ trợ một tình huống callback hiếm
Khuyến nghị: chưa mở rộng release cho đến khi kiểm soát quyền truy cập đạt
Người lập báo cáo: QA Lead
Quyết định release: Release Owner theo thẩm quyền
~~~

Số liệu là ví dụ. Báo cáo thực cần dẫn đến test run, bug report và bằng chứng có thể truy vết.

## 12. Quản lý thay đổi kế hoạch

Kế hoạch là tài liệu sống. Khi yêu cầu, build, rủi ro hoặc nguồn lực thay đổi, phải xem ảnh hưởng thay vì tiếp tục theo lịch cũ.

### 12.1. Những sự kiện kích hoạt cập nhật

- Thêm hoặc đổi acceptance criteria.
- Có thay đổi kiến trúc/API/database hoặc dependency.
- Build trễ hoặc môi trường không sẵn sàng.
- Đối tác sandbox hoặc thiết bị test không khả dụng.
- Defect nghiêm trọng mở ra một vùng rủi ro mới.
- Tester hoặc chuyên gia chủ chốt vắng mặt.
- Phạm vi release hoặc ngày phát hành thay đổi.
- Dữ liệu telemetry cho thấy failure mới hoặc tác động lớn hơn dự kiến.

### 12.2. Quy trình đánh giá thay đổi

1. Ghi yêu cầu thay đổi và lý do.
2. Xác định test condition, rủi ro, tài liệu và thành phần bị ảnh hưởng.
3. Ước lượng effort, thời gian, năng lực và dependency bổ sung.
4. Đề xuất phương án: thêm nguồn lực, điều chỉnh lịch, giảm scope có kiểm soát, chia release hoặc chấp nhận rủi ro.
5. Đưa quyết định tới người có thẩm quyền.
6. Cập nhật phiên bản kế hoạch, thông báo stakeholder và ghi phần chưa kiểm.

Không được âm thầm xóa test hoặc hạ mức ưu tiên của rủi ro để giữ lịch. Nếu scope giảm, báo cáo phải thể hiện rõ phần bị loại và hậu quả đối với quyết định.

### 12.3. Ví dụ: phát hiện rủi ro mới giữa đợt test

Trong tuần 2, tester phát hiện retry sau timeout có thể tạo hai giao dịch. Đây là rủi ro tác động cao chưa nằm trong kế hoạch ban đầu.

Nhóm có thể:

- Tạm dừng các test ít rủi ro chưa bắt đầu.
- Bổ sung test tích hợp và concurrency.
- Yêu cầu developer hỗ trợ điều tra và sửa.
- Bổ sung thời gian regression cho các luồng thanh toán liên quan.
- Xem lại mốc UAT/release.
- Báo PO/release owner về bằng chứng và rủi ro còn lại.

Đây là điều chỉnh có căn cứ. Một kế hoạch tốt giúp nhóm thay đổi có kiểm soát, không giả vờ rằng dự báo ban đầu vẫn đúng.

## 13. Mẫu test plan rút gọn có thể sử dụng

Mẫu sau phù hợp với một tính năng hoặc một đợt release vừa phải. Dự án lớn có thể cần tài liệu riêng cho strategy, test data, automation, performance, security và release readiness.

~~~text
1. THÔNG TIN
   Tên tính năng / release:
   Phiên bản / build:
   Người lập và ngày cập nhật:
   Các bên tham gia:

2. MỤC TIÊU
   Quyết định cần hỗ trợ:
   Kết quả/rủi ro cần chứng minh:
   Tiêu chí thành công:

3. PHẠM VI
   In-scope:
   Out-of-scope:
   Giả định và giới hạn:

4. CĂN CỨ VÀ RỦI RO
   Yêu cầu / acceptance criteria / API contract:
   Rủi ro trọng yếu:
   Mức ưu tiên và chủ sở hữu:

5. CÁCH TIẾP CẬN
   Cấp độ test:
   Loại test:
   Manual / automation:
   Test basis và test oracle:
   Regression cần chạy:

6. NGUỒN LỰC
   Người/role và capacity:
   Kỹ năng cần thiết:
   Môi trường:
   Dữ liệu:
   Công cụ và quyền truy cập:
   Dependency/đối tác:

7. LỊCH VÀ MỐC
   Hoạt động / thời gian / người phụ trách:
   Entry criteria:
   Exit criteria:
   Buffer và đường găng:

8. QUẢN LÝ DEFECT
   Quy trình ghi nhận và triage:
   Severity/priority:
   Retest và regression:
   Cách xử lý test blocked/flaky:

9. BÁO CÁO VÀ QUYẾT ĐỊNH
   Chỉ số và tần suất báo cáo:
   Người nhận:
   Rủi ro còn lại:
   Người có thẩm quyền chấp nhận:
   Điều kiện release:

10. QUẢN LÝ THAY ĐỔI
    Cách đề xuất và phê duyệt:
    Phiên bản kế hoạch:
    Lịch sử quyết định:
~~~

Mẫu này là **khung làm việc**, không phải yêu cầu phải điền thật nhiều trường cho mọi thay đổi. Một bug fix nhỏ có thể chỉ cần mục tiêu, phạm vi, rủi ro, test cần chạy, người phụ trách và điều kiện hoàn tất.

## 14. Ví dụ lập kế hoạch cho một đợt phát hành

### 14.1. Bối cảnh và mục tiêu

Một cửa hàng trực tuyến phát hành phiên bản **2.5** với các thay đổi:

- Bổ sung phương thức thanh toán.
- Cho phép retry khi phản hồi thanh toán bị chậm.
- Cập nhật trạng thái đơn theo callback.
- Bổ sung màn hình tra cứu giao dịch cho nhân viên hỗ trợ.

**Mục tiêu kiểm thử:** có bằng chứng rằng luồng thanh toán, retry, callback, quyền tra cứu và quy trình đối soát đáp ứng tiêu chí đã duyệt; rủi ro thu trùng và sai trạng thái được kiểm soát; hệ thống có thể quan sát và phục hồi theo yêu cầu vận hành.

### 14.2. Phạm vi và rủi ro

| ID | Rủi ro | Mức ưu tiên | Hoạt động dự kiến |
|---|---|---|---|
| R1 | Retry tạo giao dịch trùng | Rất cao | Integration, concurrency, idempotency, đối soát sandbox. |
| R2 | Callback sai thứ tự làm đơn về trạng thái cũ | Cao | Contract, state transition, replay event. |
| R3 | Nhân viên không đủ quyền xem giao dịch | Cao/bắt buộc theo policy | Security/authorization test. |
| R4 | Timeout khiến khách hiểu nhầm | Cao | System/E2E, usability, exploratory. |
| R5 | Màn hình hỗ trợ hiển thị sai định dạng ngày | Trung bình | UI regression, timezone/locale. |

### 14.3. Phân bổ nguồn lực giả định

| Nguồn lực | Capacity trong 3 tuần | Trách nhiệm |
|---|---:|---|
| QA functional | 60 giờ | Test design, API/E2E, exploratory, triage. |
| QA automation | 45 giờ | Regression automation, CI và test data. |
| Developer đại diện | 18 giờ hỗ trợ test | Debug, sửa lỗi, contract và môi trường. |
| BA/PO | 10 giờ | Oracle, acceptance criteria, UAT và quyết định nghiệp vụ. |
| DevOps/SRE | 8 giờ | Sandbox, logs, alert, rollback/recovery. |
| Security specialist | 4 giờ | Review và kiểm tra quyền truy cập trọng yếu. |

Capacity là thời gian dự kiến có thể dành, không phải toàn bộ giờ làm việc danh nghĩa. Nếu đối tác thanh toán cần tham gia, phải ghi thêm lịch và người liên hệ; không giả định họ luôn sẵn sàng.

### 14.4. Phân bổ công việc và mốc

| Giai đoạn | Hoạt động | Owner | Đầu ra |
|---|---|---|---|
| Ngày 1–3 | Review yêu cầu, risk matrix, test design, test data | QA + BA | Test basis, test conditions, dữ liệu |
| Ngày 3–5 | Build, smoke, unit/contract test | Developer + QA automation | Build testable, contract evidence |
| Ngày 6–9 | Integration, retry, callback, security | QA + developer + security | Bằng chứng R1–R3, defect list |
| Ngày 10–12 | E2E, exploratory, UX timeout | QA functional | Kết quả hành trình R4–R5 |
| Ngày 13–14 | UAT, operational readiness | PO/BA + QA + SRE | Acceptance evidence, runbook |
| Ngày 15 | Retest, regression, report, decision | QA lead + release owner | Test summary và khuyến nghị |

Các giai đoạn có thể chồng lấn khi dependency cho phép. Lịch phải được cập nhật khi có defect nghiêm trọng hoặc sandbox không khả dụng.

### 14.5. Entry/exit criteria

**Entry:**

- Acceptance criteria R1–R5 đã được thống nhất.
- Build 2.5 được deploy đúng staging.
- Sandbox, callback endpoint và dữ liệu giao dịch thử hoạt động.
- Log/trace có correlation ID.
- Unit/contract test trọng yếu không có lỗi chặn.

**Exit:**

- R1–R4 có bằng chứng đạt trong phạm vi đã định.
- R3 (phân quyền) được xác nhận theo yêu cầu bảo mật.
- Không còn defect nghiêm trọng chưa có quyết định xử lý/chấp nhận hợp lệ.
- Các bản sửa có regression phù hợp.
- UAT và operational readiness có kết quả.
- Báo cáo nêu rõ phần chưa kiểm, giới hạn sandbox và rủi ro còn lại.

Nếu R1 chưa đạt hoặc R3 chưa có bằng chứng, tỷ lệ pass tổng thể cao không đủ làm cơ sở mở rộng release.

## 15. Sai lầm thường gặp khi lập kế hoạch

| Sai lầm | Vì sao gây vấn đề | Cách cải thiện |
|---|---|---|
| Bắt đầu từ danh sách test case cũ | Có thể bỏ sót mục tiêu và rủi ro mới của release. | Bắt đầu từ thay đổi, mục tiêu, phạm vi và rủi ro. |
| Phạm vi ghi “test toàn bộ” | Không thể ước lượng, không biết phần nào đã/ chưa kiểm. | Chỉ rõ in-scope, out-of-scope và lý do. |
| Chỉ tính thời gian thực thi | Bỏ quên phân tích, setup, triage, retest, regression và báo cáo. | Phân rã công việc và ước lượng từng phần. |
| Dùng capacity 100% | Một sự cố nhỏ làm lịch trượt toàn bộ. | Trừ họp, hỗ trợ, nghỉ và dành buffer hợp lý. |
| Không tính thời gian của developer/đối tác | QA bị chờ debug, sandbox, callback hoặc fix. | Ghi dependency và cam kết hỗ trợ cụ thể. |
| Tự động hóa mọi test | Chi phí bảo trì và flaky có thể vượt lợi ích. | Chọn test lặp lại, ổn định và có oracle rõ. |
| Exit criteria chỉ là 100% pass | Che giấu blocked, test chưa chạy hoặc rủi ro ngoài phạm vi. | Kết hợp risk coverage, defect severity và giới hạn bằng chứng. |
| Không cập nhật kế hoạch | Lịch và dự báo trở nên sai khi scope/risks thay đổi. | Có cơ chế change control và versioning. |
| Dùng bug count làm tiêu chí release duy nhất | Không phản ánh mức tác động và yêu cầu bắt buộc. | Đánh giá rủi ro, điều kiện chấp nhận và bằng chứng. |
| Không ghi phần chưa kiểm | Người quyết định tưởng phạm vi được bao phủ đầy đủ. | Công khai not run, blocked, out-of-scope và lý do. |

## 16. Bài thực hành: lập kế hoạch kiểm thử trong giới hạn nguồn lực

### Bối cảnh

Một nhóm chuẩn bị phát hành tính năng **đặt lịch khám trực tuyến** trong 10 ngày làm việc. Các thay đổi gồm:

- Tìm khung giờ và giữ chỗ.
- Xác nhận lịch sau thanh toán phí đặt cọc.
- Hủy lịch và hoàn phí theo quy tắc.
- Gửi email/SMS xác nhận.
- Nhân viên phòng khám tra cứu lịch.

Nguồn lực sẵn có:

- 1 QA functional: 6 giờ/ngày dành cho dự án.
- 1 QA automation: 4 giờ/ngày dành cho dự án.
- 1 developer: tối đa 2 giờ/ngày hỗ trợ kiểm thử.
- BA: 6 giờ trong toàn đợt.
- SRE: 4 giờ trong toàn đợt.
- Sandbox thanh toán chỉ sẵn sàng từ ngày làm việc thứ 3.
- UAT với nhân viên phòng khám có thể tổ chức vào ngày 8 hoặc 9.

Rủi ro đã biết:

| Rủi ro | Tác động |
|---|---|
| Hai người cùng giữ chỗ cuối cùng | Có thể đặt trùng lịch. |
| Thanh toán thành công nhưng callback trễ | Trạng thái lịch không rõ. |
| Hủy lịch nhưng không hoàn phí | Tác động tài chính và khiếu nại. |
| SMS gửi sai người nhận | Rò rỉ thông tin lịch khám. |
| Giao diện khó dùng trên điện thoại | Người bệnh không hoàn thành tác vụ. |

### 16.1. Nhiệm vụ

1. Viết một mục tiêu kiểm thử có thể hỗ trợ quyết định phát hành.
2. Chia phạm vi in-scope/out-of-scope và giải thích.
3. Ưu tiên năm rủi ro theo khả năng, tác động và nghĩa vụ bắt buộc.
4. Tính capacity danh nghĩa tối đa của QA functional, QA automation và developer trong 10 ngày; sau đó đề xuất capacity thực tế thấp hơn có xét họp, phối hợp và buffer.
5. Chọn cấp độ/loại test và phân công owner.
6. Lập lịch 10 ngày, lưu ý sandbox chỉ có từ ngày 3 và UAT ngày 8 hoặc 9.
7. Viết entry criteria và exit criteria.
8. Nêu ít nhất hai thay đổi có thể khiến kế hoạch phải cập nhật.
9. Viết nội dung test summary giả định khi còn một test bảo mật SMS bị blocked.

### 16.2. Gợi ý đáp án

**Mục tiêu mẫu:** “Trước khi phát hành, cung cấp bằng chứng rằng giữ chỗ không tạo lịch trùng khi có request đồng thời; trạng thái lịch và tiền đặt cọc nhất quán khi callback chậm; hủy/hoàn phí đúng quy tắc; thông báo chỉ gửi đúng người nhận; và nhân viên/người bệnh có thể hoàn thành các tác vụ trong bối cảnh hỗ trợ.”

**Phạm vi:** In-scope gồm luồng giữ chỗ, thanh toán sandbox, callback, hủy/hoàn phí, notification, phân quyền tra cứu và usability trên nhóm thiết bị hỗ trợ. Out-of-scope có thể là tích hợp vận chuyển hoặc hệ thống hồ sơ y tế không thay đổi, nhưng phải xác nhận dependency và tác động trước khi loại.

**Ưu tiên:** đặt trùng lịch và SMS sai người nhận có tác động cao; callback/hoàn phí có rủi ro tài chính và vận hành; usability ảnh hưởng hoàn thành tác vụ. Không được hạ thấp kiểm soát quyền riêng tư chỉ vì lịch sử ít lỗi.

**Capacity danh nghĩa trong 10 ngày:**

- QA functional: \(6 \times 10 = 60\) giờ.
- QA automation: \(4 \times 10 = 40\) giờ.
- Developer: \(2 \times 10 = 20\) giờ.

Đây là **trần danh nghĩa theo dữ kiện đề bài**, chưa trừ họp, hỗ trợ khác, gián đoạn và buffer. Một kế hoạch thực tế có thể chỉ dùng khoảng 75–85% capacity tùy bối cảnh, nhưng cần ghi giả định và điều chỉnh theo lịch thực.

**Lịch mẫu:**

| Ngày | Hoạt động |
|---|---|
| 1 | Chốt mục tiêu/scope, review rule giữ chỗ và hoàn phí, chuẩn bị dữ liệu. |
| 2 | Thiết kế test, unit/API test với mock, chuẩn bị UAT charter và notification sink. |
| 3 | Kiểm tra sandbox, smoke/contract test, xác nhận callback. |
| 4–5 | Integration/concurrency, timeout/retry, hủy và hoàn phí. |
| 6 | Security/notification recipient, exploratory trên mobile, triage và fix. |
| 7 | E2E regression, kiểm tra vận hành và bằng chứng chưa đủ. |
| 8 hoặc 9 | UAT với nhân viên phòng khám, xử lý phản hồi. |
| 9 | Retest, regression, xác nhận blocked/rủi ro còn lại. |
| 10 | Test summary và quyết định release theo thẩm quyền. |

Nếu UAT diễn ra ngày 9, phải giữ đủ thời gian cho retest; không để UAT sát giờ release mà không có phương án xử lý.

**Entry:** acceptance criteria rõ; môi trường staging và dữ liệu test sẵn sàng; sandbox có quyền; notification sink không gửi thật; build đúng phiên bản; log/tracing hoạt động.

**Exit:** các rủi ro trọng yếu có bằng chứng; không còn defect nghiêm trọng chưa xử lý; SMS đúng người nhận và quyền riêng tư được kiểm chứng; UAT có kết luận; blocked test và rủi ro còn lại được chuyển tới đúng người quyết định.

**Khi test SMS bị blocked:** báo rõ test condition, lý do (ví dụ nhà cung cấp sandbox không hỗ trợ kiểm soát người nhận), dữ liệu/môi trường đã thử, rủi ro quyền riêng tư, phương án thay thế (mock/contract test và xác nhận cấu hình), phần chưa được chứng minh và người có thẩm quyền chấp nhận. Không ghi “pass” chỉ vì test không chạy.

### Câu hỏi tự kiểm tra

1. Khác nhau giữa test strategy và test plan là gì?
2. Vì sao mục tiêu “chạy hết 100 test case” không phải mục tiêu chất lượng đầy đủ?
3. Làm thế nào xác định in-scope và out-of-scope mà không che giấu rủi ro?
4. Phân biệt effort, elapsed time và capacity.
5. Vì sao không thể chia effort cho số tester để suy ra lịch chính xác?
6. Entry criteria và exit criteria hỗ trợ điều phối như thế nào?
7. Khi nào nên chọn automation, khi nào nên giữ exploratory/manual?
8. Risk coverage 80% có tự động cho phép release không?
9. Nếu phát hiện defect nghiêm trọng giữa đợt, cần cập nhật những phần nào của kế hoạch?
10. Một test bị blocked khác gì một test fail?

**Định hướng trả lời:** (1) Strategy là cách tiếp cận/nguyên tắc tổng thể; plan là tổ chức cụ thể cho đợt test. (2) Không cho biết test có đúng rủi ro, oracle hoặc mục tiêu không. (3) Nêu rõ thành phần, hành trình, thuộc tính, lý do loại trừ và cách xử lý rủi ro liên quan. (4) Effort là công lao động, elapsed time là thời gian lịch, capacity là năng lực khả dụng. (5) Có dependency, công việc tuần tự, kỹ năng và thời gian chờ. (6) Entry giúp bắt đầu khi đủ điều kiện; exit giúp kết thúc có căn cứ. (7) Automation cho test lặp, oracle rõ; exploratory cho hành vi mới và đánh giá cần con người. (8) Không, có thể còn rủi ro bắt buộc chưa kiểm. (9) Scope, risk, effort, lịch, dependency, owner, exit criteria và báo cáo. (10) Blocked chưa kiểm được do điều kiện; fail đã quan sát sai khác với expected trong điều kiện test.

## 17. Checklist lập kế hoạch trước khi bắt đầu

- [ ] Mục tiêu kiểm thử gắn với quyết định và nhu cầu sản phẩm?
- [ ] Phạm vi in-scope/out-of-scope rõ, có lý do và giả định?
- [ ] Rủi ro được nhận diện, đánh giá và có chủ sở hữu?
- [ ] Có test basis, acceptance criteria và oracle đủ rõ?
- [ ] Cấp độ/loại test được chọn theo mục tiêu và rủi ro?
- [ ] Đã quyết định phần nào manual, automation và vì sao?
- [ ] Công việc được phân rã đủ để ước lượng?
- [ ] Effort, elapsed time và capacity được phân biệt?
- [ ] Nhân sự có kỹ năng, thời gian và người thay thế cho dependency quan trọng?
- [ ] Môi trường, dữ liệu, sandbox, quyền và công cụ sẵn sàng?
- [ ] Lịch phản ánh dependency, đường găng và buffer?
- [ ] Entry criteria, exit criteria và điều kiện release rõ?
- [ ] Quy trình defect, triage, retest và regression được dự kiến?
- [ ] Báo cáo nêu test pass/fail/blocked/not run và risk coverage?
- [ ] Có cách cập nhật kế hoạch khi scope, risk, build hoặc nguồn lực thay đổi?
- [ ] Rủi ro còn lại và người có quyền chấp nhận được xác định?

---

**Ghi nhớ:** Kế hoạch kiểm thử tốt bắt đầu từ **mục tiêu và rủi ro**, xác định **phạm vi và cách tạo bằng chứng**, rồi mới phân bổ **con người, thời gian, môi trường, dữ liệu và công cụ**. Ước lượng phải dựa trên effort và capacity thực tế; lịch phải tính phụ thuộc, triage và buffer; tiêu chí bắt đầu/kết thúc phải minh bạch. Khi kế hoạch thay đổi, cần ghi lại tác động và người quyết định để nhóm có thể kiểm thử có trọng tâm và đưa ra quyết định chất lượng có căn cứ.
