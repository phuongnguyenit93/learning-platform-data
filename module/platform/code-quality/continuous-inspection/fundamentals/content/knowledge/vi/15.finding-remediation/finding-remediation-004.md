# Phân loại cần sửa, báo sai hoặc chấp nhận có điều kiện

Continuous inspection có thể tạo ra nhiều finding từ phân tích mã tĩnh, kiểm thử, dependency scan và các quy tắc chất lượng. Mỗi finding là một tín hiệu cần được xem xét; nó chưa tự động là một lỗi đã xác nhận, cũng không phải tất cả đều cần cùng một cách xử lý. Nhóm cần phân loại dựa trên bằng chứng để quyết định sửa vấn đề, báo false positive hoặc chấp nhận rủi ro trong một phạm vi và thời hạn cụ thể.

Quyết định đúng giúp tập trung năng lực vào vấn đề có tác động thực tế, giữ lịch sử phân tích đáng tin cậy và tránh hai thái cực: sửa mọi cảnh báo mà không kiểm chứng hoặc đóng cảnh báo để làm dashboard sạch. Một finding được xử lý tốt phải có lý do, bằng chứng, người chịu trách nhiệm và trạng thái phản ánh đúng quyết định.

## 1. Ba hướng xử lý chính

Sau khi xác minh finding thuộc đúng dự án và revision, nhóm thường chọn một trong ba hướng:

| Hướng xử lý | Khi nào phù hợp | Kết quả mong muốn |
| --- | --- | --- |
| **Cần sửa (To fix)** | Bằng chứng cho thấy vấn đề thực sự tồn tại hoặc rủi ro cần được loại bỏ theo chính sách. | Tạo thay đổi mã/cấu hình, kiểm thử và phân tích lại để xác nhận đã xử lý. |
| **Báo sai (False positive)** | Điều kiện của rule không thực sự áp dụng, hoặc scanner diễn giải sai do thiếu ngữ cảnh mà nhóm có thể chứng minh. | Ghi rõ bằng chứng cho thấy finding không phải vấn đề trong trường hợp này và yêu cầu người có thẩm quyền xác nhận. |
| **Chấp nhận có điều kiện (Accepted risk / Won't fix)** | Finding là có thật hoặc rủi ro còn tồn tại, nhưng nhóm quyết định tạm thời không sửa vì có lý do được đánh giá và phê duyệt. | Ghi phạm vi, lý do, biện pháp giảm thiểu, người chấp thuận và thời điểm xem xét lại. |

Tên trạng thái trên giao diện thay đổi theo scanner. Có công cụ dùng False Positive, Won't Fix, Accepted hoặc trạng thái tương tự; một số công cụ còn có Security Hotspot để yêu cầu review. Hãy phân biệt ý nghĩa của trạng thái theo sản phẩm đang dùng, không coi tên gọi là chuẩn chung.

**Điểm phân biệt quan trọng:** false positive nói rằng finding không đúng trong ngữ cảnh đã kiểm tra; accepted risk nói rằng vấn đề hoặc rủi ro vẫn tồn tại nhưng được chấp nhận có chủ đích. Không dùng false positive để diễn đạt “biết có vấn đề nhưng chưa có thời gian sửa”.

## 2. Xác minh finding trước khi ra quyết định

Không nên quyết định chỉ từ tiêu đề hoặc severity. Trước tiên, cần chắc chắn đang xem đúng finding, đúng mã và đủ bằng chứng.

### 2.1. Xác nhận nguồn và revision

Kiểm tra:

- Project, module và repository.
- Commit SHA, branch và pull request liên quan.
- Analysis ID và thời điểm scanner chạy.
- Rule ID, tên rule, loại issue và phiên bản rule/profile nếu có.
- Vị trí file/dòng hoặc dependency path được báo cáo.
- Finding thuộc mã mới hay đã tồn tại từ trước theo baseline của dự án.

Nếu finding thuộc commit cũ, không nên gán trách nhiệm cho pull request hiện tại. Ngược lại, một issue cũ có thể bị kích hoạt hoặc mở rộng tác động bởi thay đổi mới; cần xem diff và đường gọi để đánh giá.

### 2.2. Đọc điều kiện phát hiện

Mở mô tả rule và xác định chính xác điều kiện khiến scanner tạo finding. Rule có thể dựa trên cú pháp, kiểu dữ liệu, luồng dữ liệu, API, cấu hình hoặc ngưỡng metric. Tìm hiểu:

1. Rule kiểm tra hành vi nào?
2. Điều kiện đầu vào hoặc trạng thái nào làm vấn đề xảy ra?
3. Scanner có theo dõi đủ các bước liên quan không?
4. Finding dựa trên bằng chứng trực tiếp hay chỉ là mẫu cần review?
5. Có giới hạn đã biết của rule hoặc ngôn ngữ không?

Với dependency finding, xác minh package, hệ sinh thái, phiên bản đã phân giải, dependency path và dải phiên bản bị ảnh hưởng. Với coverage hoặc complexity, kiểm tra định nghĩa metric và phạm vi tính.

### 2.3. Kiểm tra ngữ cảnh thực tế

Đọc mã xung quanh vị trí được đánh dấu, hàm gọi, cấu hình triển khai và các lớp bảo vệ. Với finding luồng dữ liệu, theo dõi source, propagation, validation/sanitization và sink. Với finding quản lý tài nguyên, kiểm tra mọi nhánh thoát, exception và cơ chế cleanup. Với finding phân quyền, xem danh tính, quyền hiệu lực và đường truy cập thực tế.

Nếu cần, tạo test nhỏ hoặc tái hiện có kiểm soát. Việc không tái hiện được không tự động chứng minh false positive; có thể điều kiện kích hoạt chưa được tạo đúng hoặc môi trường thử nghiệm khác môi trường thực tế.

## 3. Khi nào chọn “Cần sửa”

Chọn hướng cần sửa khi có bằng chứng cho thấy điều kiện rule đúng hoặc rủi ro cần được xử lý theo tiêu chuẩn của tổ chức. Một số dấu hiệu:

- Có thể tái hiện lỗi hoặc xác minh đường thực thi gây sai hành vi.
- Dữ liệu không tin cậy có thể tới thao tác nhạy cảm mà thiếu biện pháp bảo vệ phù hợp.
- Tài nguyên có thể không được giải phóng ở một nhánh thực tế.
- Dependency đang dùng nằm trong dải phiên bản bị ảnh hưởng và điều kiện phơi nhiễm phù hợp.
- Cấu hình vi phạm policy bắt buộc, chẳng hạn quyền vượt nhu cầu.
- Mã mới làm tăng complexity, duplication hoặc thiếu coverage vượt điều kiện quality gate đã thống nhất.
- Finding thuộc danh mục phải khắc phục theo yêu cầu bảo mật, vận hành hoặc tuân thủ.

### 3.1. Ưu tiên việc cần sửa

Severity là một đầu vào, không phải toàn bộ quyết định ưu tiên. Hãy xem cả:

- **Impact:** hậu quả với người dùng, dữ liệu, dịch vụ hoặc hoạt động kinh doanh.
- **Exploitability/reachability:** vấn đề có thể được kích hoạt từ đâu và trong điều kiện nào.
- **Exposure:** thành phần có được truy cập từ mạng, người dùng hoặc hệ thống khác không.
- **Privilege:** tiến trình hoặc tài khoản có quyền gì khi vấn đề xảy ra.
- **Scope:** bao nhiêu module, endpoint, package hoặc loại dữ liệu bị ảnh hưởng.
- **Confidence:** bằng chứng của scanner chắc chắn đến mức nào.
- **Fix availability:** có bản vá, giải pháp thay thế hoặc biện pháp giảm thiểu đã xác nhận không.
- **Change risk:** phạm vi sửa và nguy cơ regression.

Một finding có severity cao nhưng đường gọi không thể tiếp cận có thể cần xác minh sâu; một finding severity trung bình ở endpoint công khai xử lý dữ liệu nhạy cảm có thể cần ưu tiên cao hơn. Quyết định phải dựa trên chính sách và ngữ cảnh của hệ thống.

### 3.2. Lập kế hoạch sửa

Một công việc sửa finding nên nêu:

- Finding/rule ID và liên kết báo cáo.
- Nguyên nhân gốc hoặc giả thuyết cần xác minh.
- Hành động sửa dự kiến.
- Test hoặc kiểm tra sẽ chứng minh thay đổi đúng.
- Phạm vi module và người chịu trách nhiệm.
- Rủi ro phụ thuộc, rollout hoặc rollback nếu có.

Sửa nguyên nhân thay vì chỉ làm biến mất dòng bị đánh dấu. Nếu cùng một helper hoặc cấu hình tạo ra nhiều finding, hãy xem có thể sửa ở điểm chung hay không, đồng thời xác minh tất cả đường gọi liên quan.

### 3.3. Xác nhận đã khắc phục

Sau khi sửa:

1. Chạy test đơn vị và tích hợp liên quan.
2. Build lại bằng cấu hình đại diện cho môi trường CI.
3. Chạy lại scanner trên revision mới.
4. Xác minh finding đã resolved hoặc không còn được phát hiện theo cùng điều kiện.
5. Kiểm tra không tạo finding mới hoặc regression ở module liên quan.
6. Lưu commit sửa và liên kết với finding ban đầu.

Không tự đóng finding chỉ vì đã push một commit. Trạng thái resolved nên dựa trên kết quả phân tích mới hoặc bằng chứng xác minh được quy trình chấp nhận.

## 4. Khi nào chọn “Báo sai” (False Positive)

False positive là finding mà điều kiện rule không thực sự đúng trong ngữ cảnh được báo cáo. Điều này có thể xảy ra khi scanner thiếu thông tin liên module, không nhận diện được validation ở một lớp khác, phân giải sai dependency hoặc áp dụng mẫu tổng quát vào một trường hợp hợp lệ.

Ví dụ:

- Scanner đánh dấu dữ liệu có thể null, nhưng kiểu hoặc contract ở lớp gọi bảo đảm giá trị đã được kiểm tra trước đó và bằng chứng này có thể xác minh.
- Scanner phát hiện đường dữ liệu tới sink, nhưng một bước kiểm soát an toàn phù hợp với sink đã được áp dụng và được thực thi trên mọi đường gọi.
- Scanner báo dependency vulnerability nhưng lockfile của revision thực tế dùng phiên bản đã vá; báo cáo cũ hoặc dữ liệu package không khớp.
- Rule không áp dụng cho framework/API version đang dùng, và tài liệu chính thức xác nhận hành vi khác với giả định của rule.

### 4.1. Bằng chứng cần có

Một yêu cầu false positive nên giải thích:

1. Rule đang báo điều gì.
2. Vì sao điều kiện đó không đúng trong ngữ cảnh cụ thể.
3. Bằng chứng nằm ở đâu: code path, test, contract, cấu hình, lockfile hoặc tài liệu kỹ thuật.
4. Phạm vi kết luận: chỉ finding này, một vị trí, một phiên bản hay toàn bộ pattern.
5. Người đã kiểm tra và thời điểm xác nhận.

Ví dụ mô tả có thể dùng:

~~~text
Finding: DATA_FLOW_123 tại PaymentRepository.java

Lý do đề nghị false positive:
Giá trị được kiểm tra và chuyển thành kiểu PaymentId hợp lệ
trong validatePaymentRequest trước khi tới truy vấn.
Tất cả đường gọi của method này đi qua validator đó.

Bằng chứng:
- Code path: PaymentController -> PaymentService -> validatePaymentRequest
- Test: PaymentRequestValidationTest
- Revision đã kiểm tra: <commit-sha>

Phạm vi:
Chỉ finding tại method executePayment của revision này.
~~~

Đây là mẫu trình bày, không phải bằng chứng cho một hệ thống cụ thể. Khi gửi yêu cầu thật, thay bằng file, test, revision và đường gọi thực tế.

### 4.2. Không dùng “không tái hiện được” làm lý do duy nhất

Một finding không tái hiện trong test có thể do:

- Test chưa tạo đúng input hoặc trạng thái.
- Đường gọi chỉ xuất hiện trong môi trường triển khai.
- Scanner phát hiện một đường đi có điều kiện mà test chưa thực hiện.
- Môi trường local khác CI hoặc production.
- Vấn đề phụ thuộc concurrency, thời điểm hoặc dữ liệu.

Hãy ghi nhận điều đã thử, điều kiện chưa kiểm tra và giới hạn còn lại. Nếu chưa đủ bằng chứng để xác định đúng/sai, để finding ở trạng thái cần điều tra hoặc chuyển cho người có chuyên môn; không ép thành false positive.

### 4.3. Phân biệt false positive với rule không phù hợp

Nếu rule tạo nhiều cảnh báo sai do cấu hình hoặc giới hạn chung, vấn đề có thể nằm ở quality profile, tham số, source scope hoặc mô hình framework. Không nên gửi false positive riêng lẻ cho mọi finding nếu có thể sửa nguyên nhân ở cấp cấu hình hoặc rule.

Tuy nhiên, không tắt rule rộng chỉ vì một vài trường hợp không áp dụng. Thay đổi profile cần được review, thử nghiệm trên mã đại diện và ghi nhận tác động tới các finding khác.

## 5. Khi nào chọn “Chấp nhận có điều kiện”

Chấp nhận rủi ro có nghĩa là nhóm hiểu vấn đề hoặc rủi ro còn tồn tại nhưng quyết định chưa sửa ngay. Đây là một quyết định quản trị rủi ro, không phải kết luận scanner sai.

Các lý do có thể được xem xét:

- Chưa có bản vá tương thích; nâng cấp ngay có thể làm gián đoạn dịch vụ.
- Thành phần sắp được thay thế hoặc loại bỏ theo kế hoạch có ngày cụ thể.
- Việc sửa đòi hỏi thay đổi kiến trúc lớn, cần chuẩn bị test và rollout riêng.
- Có biện pháp giảm thiểu đã được xác minh làm giảm exposure trong thời gian chờ.
- Rủi ro được đánh giá thấp trong phạm vi sử dụng cụ thể và người có thẩm quyền chấp nhận.

Lý do “không có thời gian”, “dashboard đã có từ lâu” hoặc “chưa ai báo lỗi” không đủ để chấp nhận rủi ro nếu không có đánh giá tác động và người chịu trách nhiệm.

### 5.1. Điều kiện tối thiểu của một quyết định accepted risk

| Thành phần | Nội dung cần ghi |
| --- | --- |
| Finding | ID, rule/advisory, vị trí hoặc package và revision liên quan. |
| Mô tả rủi ro | Điều gì vẫn có thể xảy ra và hậu quả dự kiến. |
| Phạm vi | Module, môi trường, người dùng, dữ liệu và phiên bản bị ảnh hưởng. |
| Lý do chưa sửa | Ràng buộc kỹ thuật, tương thích, thời điểm thay thế hoặc chi phí đã đánh giá. |
| Bằng chứng | Code path, advisory, test, cấu hình và dữ liệu hỗ trợ đánh giá. |
| Biện pháp giảm thiểu | Giới hạn truy cập, tắt chức năng, giám sát, kiểm tra bổ sung hoặc workaround đã xác minh. |
| Người phê duyệt | Vai trò/người có thẩm quyền theo chính sách nội bộ. |
| Chủ sở hữu | Nhóm chịu trách nhiệm theo dõi rủi ro và thực hiện hành động tiếp theo. |
| Thời hạn | Ngày hết hạn hoặc ngày xem xét lại. |
| Điều kiện mở lại | Sự kiện khiến quyết định phải được đánh giá lại, như thay đổi exposure, advisory hoặc phiên bản. |

Accepted risk cần có thời hạn hoặc điều kiện xem xét lại. Một ngoại lệ vô thời hạn dễ trở thành nợ bị lãng quên.

### 5.2. Biện pháp giảm thiểu phải có bằng chứng

Biện pháp giảm thiểu chỉ có giá trị khi thực sự áp dụng trong môi trường liên quan và có thể kiểm tra. Ví dụ:

- Giới hạn endpoint hoặc chức năng bị ảnh hưởng khỏi người dùng không cần thiết.
- Thu hẹp quyền của service account.
- Tắt module dễ bị ảnh hưởng trong khi chờ bản vá.
- Thêm giám sát hoặc cảnh báo cho điều kiện khai thác.
- Áp dụng cấu hình bảo vệ được nhà cung cấp khuyến nghị.

Không ghi “đã có WAF”, “đã có firewall” hoặc “đã kiểm tra thủ công” như một biện pháp đủ nếu không nêu rule, phạm vi và bằng chứng cho thấy nó bảo vệ đúng đường đi. Một biện pháp giảm thiểu có thể làm giảm rủi ro nhưng không nhất thiết loại bỏ nguyên nhân.

### 5.3. Ai có quyền chấp nhận?

Quyền phê duyệt phụ thuộc chính sách tổ chức. Finding bảo mật nghiêm trọng có thể cần người phụ trách security hoặc risk owner; finding chất lượng mã có thể cần tech lead hoặc người sở hữu module. Lập trình viên phát hiện vấn đề không nên tự phê duyệt ngoại lệ cho chính thay đổi của mình nếu chính sách yêu cầu review độc lập.

Quality gate có thể cho phép accepted state, nhưng việc scanner hỗ trợ trạng thái đó không tự động thay thế quy trình phê duyệt nội bộ.

## 6. Cây quyết định phân loại finding

Có thể dùng quy trình sau để hướng dẫn triage:

~~~text
Finding được tạo
      |
      v
Đúng project, revision, rule và phạm vi?
      |
      +-- Không --> Sửa mapping/cấu hình hoặc phân tích lại
      |
      +-- Có
          |
          v
Điều kiện rule có đúng trong ngữ cảnh?
          |
          +-- Không, có bằng chứng --> Đề nghị False Positive
          |
          +-- Chưa rõ --> Điều tra thêm / yêu cầu review
          |
          +-- Có
              |
              v
Rủi ro có cần loại bỏ theo policy hoặc mức độ hiện tại?
              |
              +-- Có --> Cần sửa, ưu tiên và kiểm chứng
              |
              +-- Chưa sửa ngay được
                     |
                     v
          Có đánh giá, giảm thiểu và phê duyệt?
                     |
                     +-- Không --> Không chấp nhận; tiếp tục xử lý/escalate
                     |
                     +-- Có --> Accepted risk có thời hạn
~~~

Đây là cây quyết định khái niệm. Các trạng thái cụ thể phải khớp quy trình và khả năng của nền tảng phân tích.

## 7. Ví dụ phân loại trong continuous inspection

### 7.1. Finding cần sửa: tài nguyên không được đóng

Scanner báo một stream được mở nhưng có nhánh exception thoát khỏi method trước khi đóng. Review xác nhận nhánh đó có thể xảy ra khi đọc file lỗi. Nhóm chọn cần sửa, dùng cơ chế quản lý tài nguyên phù hợp với ngôn ngữ và bổ sung test cho cả thành công lẫn exception. Sau đó chạy lại test và scanner để xác nhận finding đã resolved.

### 7.2. Finding false positive: dữ liệu đã được xác thực

Scanner báo dữ liệu request có thể tới một truy vấn. Review toàn bộ call graph cho thấy mọi đường gọi đều đi qua validator dùng allowlist và lớp truy cập dữ liệu dùng parameter binding. Nhóm kiểm tra test, xác minh không có đường gọi bỏ qua validator và ghi rõ phạm vi. Người review có thẩm quyền xác nhận false positive cho finding cụ thể.

Nếu chỉ có một controller gọi qua validator nhưng có một job nền gọi trực tiếp service, kết luận false positive cho toàn bộ method sẽ quá rộng. Cần xử lý đường gọi còn lại hoặc giới hạn phạm vi kết luận.

### 7.3. Accepted risk: dependency chưa thể nâng cấp

Dependency scanner phát hiện package runtime nằm trong dải phiên bản có advisory. Phiên bản sửa lỗi hiện chưa tương thích với framework đang triển khai. Nhóm xác minh dependency path, điều kiện bị ảnh hưởng và chức năng đang sử dụng; sau đó giới hạn chức năng liên quan, bổ sung giám sát và lập kế hoạch nâng framework. Risk owner phê duyệt ngoại lệ tới một ngày xem xét cụ thể.

Trong thời gian chấp nhận, nhóm theo dõi advisory và bản vá mới. Khi framework được nâng cấp, ngoại lệ được xem xét lại và dependency scan phải xác nhận phiên bản đã cập nhật.

### 7.4. Chưa đủ bằng chứng: hotspot bảo mật

Scanner đánh dấu một điểm gọi API nhạy cảm là security hotspot. Finding này yêu cầu người review xác minh cách sử dụng, nhưng chưa khẳng định có vulnerability. Nhóm kiểm tra dữ liệu đầu vào, quyền, cấu hình và cách API được gọi. Nếu xác nhận an toàn, ghi kết quả review theo trạng thái hotspot của công cụ; nếu phát hiện thiếu kiểm soát, tạo công việc sửa. Không gọi hotspot là false positive chỉ vì scanner yêu cầu review.

## 8. Quản lý trạng thái và vòng đời finding

Một finding có thể đi qua nhiều trạng thái. Tên gọi thay đổi theo nền tảng, nhưng quy trình nên thể hiện được các bước chính:

| Giai đoạn | Ý nghĩa | Bằng chứng cần lưu |
| --- | --- | --- |
| Open/New | Finding vừa được phát hiện, chưa có quyết định. | Analysis ID, revision, rule và vị trí. |
| Triaged | Đã xác minh nguồn và phân loại sơ bộ. | Ngữ cảnh, severity, confidence và người triage. |
| Confirmed / To fix | Vấn đề được xác nhận và cần khắc phục. | Nguyên nhân, kế hoạch và chủ sở hữu. |
| False positive requested/reviewed | Đề nghị hoặc đã xác nhận finding không áp dụng. | Lý do và bằng chứng cụ thể. |
| Accepted / Won't fix | Rủi ro được chấp nhận theo điều kiện. | Phạm vi, giảm thiểu, phê duyệt và ngày xem xét. |
| Resolved | Phân tích mới xác nhận finding đã được xử lý. | Commit sửa và kết quả scan/test. |
| Reopened | Finding xuất hiện lại hoặc quyết định trước không còn đúng. | Revision mới, thay đổi điều kiện và lý do mở lại. |

Không phải công cụ nào cũng có đầy đủ các trạng thái trung gian. Nếu chỉ có Open/Confirmed/Resolved, nhóm có thể quản lý bước triage và phê duyệt trong issue tracker hoặc quy trình nội bộ, nhưng cần liên kết tới finding gốc.

### 8.1. Khi nào cần mở lại?

Một finding đã accepted hoặc false positive có thể cần review lại khi:

- Code path hoặc cấu hình triển khai thay đổi.
- Dependency được nâng cấp hoặc advisory cập nhật dải phiên bản.
- Endpoint trở nên công khai hoặc chức năng được bật lại.
- Biện pháp giảm thiểu không còn hoạt động.
- Thời hạn ngoại lệ đến hạn.
- Rule hoặc scanner được cập nhật làm thay đổi bằng chứng.

False positive đã được xác nhận cho một revision hoặc một phạm vi không tự động áp dụng cho mọi thay đổi tương lai. Hãy xem lại khi điều kiện đầu vào hoặc đường gọi thay đổi.

## 9. Ghi nhận quyết định để audit và bàn giao

Mỗi quyết định cần đủ thông tin để một người khác hiểu vì sao finding được sửa, báo sai hoặc chấp nhận. Một bản ghi triage có thể theo cấu trúc:

~~~yaml
finding:
  id: FINDING-123
  project: billing-service
  revision: commit-sha
  rule: example-rule
decision:
  classification: accepted-risk
  rationale: "Chưa thể nâng dependency do giới hạn tương thích đã xác minh."
  evidence:
    - "Dependency path trong lockfile"
    - "Advisory của nhà cung cấp"
    - "Test và cấu hình môi trường"
  mitigation:
    - "Tắt chức năng liên quan trong môi trường bị ảnh hưởng"
    - "Theo dõi log và cảnh báo"
  owner: "team-billing"
  approver: "risk-owner"
  review_by: "2027-01-31"
  reopen_when:
    - "Framework hỗ trợ phiên bản đã vá"
    - "Chức năng được bật lại"
~~~

Đây là mẫu dữ liệu minh họa, không phải schema chuẩn của scanner. Không ghi thông tin nhạy cảm vào trường mô tả; chỉ lưu tham chiếu tới hệ thống quản lý quyền phù hợp nếu cần.

Khi bàn giao, cần cung cấp liên kết tới finding, ticket sửa, quyết định phê duyệt, test và commit. Không chỉ ghi “đã trao đổi với team” hoặc “đã được đồng ý” mà không có người và bằng chứng có thể truy vết.

## 10. Tác động của quyết định tới quality gate

Quality gate thường đánh giá issue, metrics hoặc điều kiện trên mã mới. Việc xử lý finding có thể tác động tới gate theo nhiều cách:

- Finding cần sửa có thể làm gate fail cho tới khi có commit khắc phục.
- False positive được xác nhận có thể được công cụ loại khỏi trạng thái vi phạm theo quy trình hỗ trợ.
- Accepted risk có thể được ghi nhận như ngoại lệ, nhưng chỉ được miễn gate nếu policy cho phép.
- Finding chưa triage không nên tự động được coi là false positive hoặc accepted.
- Gate có thể vẫn fail do một điều kiện khác, dù một finding đã được xử lý.

Nhóm cần xác định rõ finding nào được phép có ngoại lệ, ai phê duyệt, ngoại lệ có thời hạn bao lâu và trạng thái nào được tính trong gate. Không dùng thao tác đổi trạng thái để né required check mà không có quyết định được ghi nhận.

### 10.1. Phân biệt gate và trạng thái phân tích

CI job thành công, analysis hoàn tất và quality gate đạt là ba trạng thái khác nhau. Scanner có thể upload thành công nhưng server chưa xử lý xong; analysis có thể hoàn tất nhưng gate fail; gate có thể đạt trong khi một finding cũ vẫn đang mở ngoài phạm vi mã mới.

Khi báo cáo trạng thái cho pull request, hãy dùng kết quả gate của đúng commit và cho biết điều kiện nào thất bại. Nếu finding được chấp nhận có điều kiện, hiển thị hoặc liên kết tới quyết định phê duyệt để reviewer hiểu ngoại lệ.

## 11. Những sai lầm thường gặp khi phân loại

**Đóng finding vì chưa tái hiện được:** việc chưa tái hiện có thể do test chưa tạo đúng điều kiện. Thu thập thêm bằng chứng trước khi kết luận.

**Dùng false positive cho vấn đề chưa có thời gian sửa:** điều đó làm sai lịch sử và che giấu rủi ro. Dùng accepted risk với phê duyệt và thời hạn nếu vấn đề còn tồn tại.

**Chấp nhận rủi ro mà không có owner:** không ai theo dõi ngoại lệ hoặc chịu trách nhiệm xử lý. Gán owner và ngày xem xét.

**Chỉ dựa vào severity:** severity không phản ánh đầy đủ exposure, reachability và impact. Đánh giá trong ngữ cảnh ứng dụng.

**Bỏ qua revision và baseline:** finding có thể thuộc commit cũ hoặc ngoài diff hiện tại. Xác nhận đúng revision trước khi gán trách nhiệm.

**Áp dụng ngoại lệ quá rộng:** bỏ qua cả rule hoặc thư mục có thể che finding mới. Giới hạn theo finding và phạm vi cụ thể.

**Không ghi bằng chứng:** người review sau không thể hiểu quyết định. Lưu code path, test, cấu hình hoặc advisory liên quan.

**Không xem lại ngoại lệ:** rủi ro được chấp nhận có thể trở nên nghiêm trọng hơn khi exposure hoặc dependency thay đổi. Đặt ngày và điều kiện mở lại.

**Coi security hotspot là false positive:** hotspot yêu cầu đánh giá; kết quả an toàn cần được ghi nhận theo trạng thái review phù hợp.

**Cho rằng accepted risk đồng nghĩa đã sửa:** finding vẫn tồn tại và có thể cần biện pháp giảm thiểu, giám sát hoặc xử lý trong tương lai.

## 12. Checklist triage finding

- [ ] Finding thuộc đúng project, commit, branch và analysis ID.
- [ ] Rule ID, mô tả, phạm vi và điều kiện phát hiện đã được đọc.
- [ ] Đã kiểm tra code context, call path, dependency path hoặc cấu hình liên quan.
- [ ] Đã phân biệt finding đã xác nhận với hotspot hoặc cảnh báo cần review.
- [ ] Đã đánh giá impact, reachability, exposure, confidence và khả năng khắc phục.
- [ ] Nếu cần sửa, đã xác định nguyên nhân, chủ sở hữu, test và cách xác minh.
- [ ] Nếu báo false positive, có bằng chứng cho thấy điều kiện rule không áp dụng.
- [ ] Nếu accepted risk, rủi ro còn tồn tại được mô tả rõ.
- [ ] Accepted risk có biện pháp giảm thiểu, người phê duyệt, owner và ngày xem xét.
- [ ] Ngoại lệ có phạm vi hẹp và không che finding mới.
- [ ] Trạng thái finding phản ánh đúng quyết định và quy ước của scanner.
- [ ] Quality gate được kiểm tra lại trên đúng revision.
- [ ] Commit, test, báo cáo và quyết định được liên kết để truy vết.

Phân loại finding là một quyết định kỹ thuật dựa trên bằng chứng và trách nhiệm rõ ràng. Sửa khi vấn đề tồn tại, báo false positive khi có bằng chứng cho thấy rule không áp dụng, và chỉ chấp nhận rủi ro khi phạm vi, biện pháp giảm thiểu, người phê duyệt cùng thời hạn được xác định. Quy trình này giúp continuous inspection giữ được độ tin cậy và biến cảnh báo thành hành động có thể theo dõi.
