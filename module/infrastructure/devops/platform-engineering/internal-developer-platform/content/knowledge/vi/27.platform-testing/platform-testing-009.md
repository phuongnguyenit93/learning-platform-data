# Kiểm thử khả dụng giao diện và khả năng hoàn thành tác vụ của người dùng

## 1. Vì sao cần kiểm thử khả dụng cho Internal Developer Platform?

Internal Developer Platform (IDP) có thể cung cấp portal, service catalog, template, self-service API, workflow cấp phát tài nguyên, pipeline triển khai và trang theo dõi operation. Một chức năng có thể hoạt động đúng về mặt kỹ thuật nhưng vẫn khó sử dụng: developer không tìm thấy template, không hiểu profile tài nguyên, nhập sai owner, không biết request đang chờ approval hay bị lỗi, hoặc không thể xác định bước tiếp theo khi provisioning thất bại.

Nếu chỉ kiểm thử API response hoặc xác nhận nút bấm không bị lỗi, tổ chức chưa biết người dùng có hoàn thành được công việc hay không. Một portal có thể trả HTTP 200 nhưng người dùng vẫn tạo nhầm môi trường; workflow có thể provision thành công nhưng người dùng không tìm được endpoint hoặc credential reference; thông báo lỗi có thể đúng với backend nhưng không giúp developer khắc phục.

Kiểm thử khả dụng (usability testing) đánh giá mức độ người dùng có thể hiểu giao diện, tìm đúng chức năng và hoàn thành mục tiêu trong bối cảnh thực tế. Kiểm thử khả năng hoàn thành tác vụ (task completion testing) tập trung vào kết quả của những nhiệm vụ cụ thể, chẳng hạn tạo service mới, yêu cầu database, tìm tài liệu của service hoặc triển khai phiên bản lên staging.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, trải nghiệm developer là một phần của chất lượng nền tảng. IDP cần giúp người dùng tự phục vụ an toàn, giảm thời gian chờ và giảm số lần phải nhờ đội platform hỗ trợ. Vì vậy, usability cần được đánh giá cùng tính đúng đắn, bảo mật, khả năng truy cập và độ tin cậy của workflow.

## 2. Phân biệt usability, UX, accessibility và functional testing

Các hoạt động này bổ sung cho nhau nhưng trả lời những câu hỏi khác nhau.

| Hoạt động | Câu hỏi chính | Ví dụ |
|---|---|---|
| Functional testing | Chức năng có thực hiện đúng theo yêu cầu không? | Nút tạo database gửi đúng request và backend tạo resource |
| Usability testing | Người dùng có hiểu và sử dụng được chức năng không? | Developer có chọn đúng database profile mà không cần trợ giúp không? |
| User experience (UX) evaluation | Trải nghiệm tổng thể có hiệu quả, dễ hiểu và tạo cảm giác tin cậy không? | Người dùng có hiểu trạng thái request và tin rằng operation đang tiến triển không? |
| Accessibility testing | Người dùng với các khả năng và công nghệ hỗ trợ khác nhau có thể sử dụng được không? | Toàn bộ workflow có thể hoàn thành bằng bàn phím và screen reader không? |
| Performance testing | Giao diện và thao tác phản hồi trong giới hạn chấp nhận được không? | Catalog có tải đủ nhanh khi chứa hàng nghìn service không? |
| Reliability testing | Tác vụ có tiếp tục hoặc phục hồi đúng khi lỗi xảy ra không? | Trang operation thể hiện đúng trạng thái khi worker restart hoặc provider timeout |

Một chức năng có thể pass functional test nhưng fail usability test. Ví dụ, biểu mẫu yêu cầu `resource class` và `network exposure` đúng schema nhưng không giải thích lựa chọn; developer chọn nhầm public endpoint. Tương tự, giao diện dễ hiểu vẫn có thể không accessible nếu focus bị mất hoặc trạng thái chỉ được phân biệt bằng màu sắc.

Usability không thay thế security review. Nếu một tác vụ khó sử dụng vì policy bắt buộc, cần cải thiện cách giải thích và remediation trong khi vẫn giữ nguyên điều kiện bảo vệ.

## 3. Bắt đầu từ người dùng và công việc họ cần hoàn thành

Kiểm thử có giá trị khi phản ánh người dùng thật và mục tiêu công việc thật. Không nên bắt đầu bằng việc hỏi người dùng có thích màu sắc hoặc bố cục không; hãy xác định điều họ cần làm trong quy trình phát triển.

Các nhóm người dùng điển hình của IDP gồm:

- **Application developer:** tạo service, tìm template, cấu hình môi trường, triển khai và xem log.
- **Service owner:** quản lý metadata, owner, dependency, SLO, quyền và vòng đời service.
- **Platform operator:** xử lý operation lỗi, kiểm tra quota, hỗ trợ người dùng và vận hành control plane.
- **Security/data approver:** xem request, đánh giá scope, dữ liệu và phê duyệt ngoại lệ.
- **Tech lead/engineering manager:** theo dõi trạng thái onboarding, mức sử dụng nền tảng và sức khỏe nhóm.

Các vai trò này có kiến thức và quyền khác nhau. Một developer mới có thể cần giải thích về project, environment và resource profile; platform operator cần timeline, correlation ID và lý do policy decision. Dùng cùng một kịch bản cho tất cả vai trò sẽ bỏ sót nhu cầu riêng.

### 3.1. Chọn người tham gia đại diện

Người tham gia nên có mức kinh nghiệm, nhóm, vai trò và môi trường làm việc gần với đối tượng sử dụng thực tế. Có thể bao gồm developer mới onboard, developer đã dùng IDP thường xuyên, service owner có workload production và người dùng cần công nghệ hỗ trợ.

Không chỉ mời thành viên trong đội xây dựng IDP. Họ đã biết cấu trúc và thuật ngữ nội bộ nên dễ vượt qua những điểm gây khó cho người dùng mới. Người tham gia cũng không nên chỉ là người có quyền admin nếu phần lớn developer không có quyền đó.

### 3.2. Xác định bối cảnh thực hiện

Một tác vụ cần nêu rõ mục tiêu, bối cảnh và điều kiện đầu vào mà người dùng có thể biết trong công việc thật. Ví dụ: “Bạn thuộc team Commerce và cần tạo một service xử lý trạng thái đơn hàng trong project đã được cấp. Hãy tìm template phù hợp, tạo service và đưa nó lên development.”

Không nên hướng dẫn từng bước như “bấm menu bên trái, chọn mục thứ ba, rồi chọn nút màu xanh” vì như vậy đang kiểm tra khả năng làm theo hướng dẫn, không kiểm tra khả năng tìm và hiểu giao diện.

## 4. Xác định tác vụ và tiêu chí hoàn thành

Một tác vụ kiểm thử cần có điểm bắt đầu, kết quả mong đợi và điều kiện dừng rõ ràng. Kết quả cần được đánh giá bằng trạng thái thực tế trong hệ thống, không chỉ bằng việc người tham gia nói rằng họ đã xong.

Ví dụ các tác vụ IDP:

| Tác vụ | Kết quả mong đợi | Điều kiện không đạt |
|---|---|---|
| Tìm template cho REST API | Chọn đúng template được hỗ trợ và hiểu runtime mặc định | Chọn nhầm loại workload hoặc cần moderator chỉ đường |
| Tạo service | Service có metadata, owner và repository đúng | Tạo service trùng, sai owner hoặc bỏ qua trường bắt buộc |
| Yêu cầu database | Request đúng project, environment, profile và data classification | Chọn sai môi trường hoặc không hiểu tác động lựa chọn |
| Theo dõi provisioning | Xác định operation đang chạy, chờ approval hay thất bại | Nhầm trạng thái hoặc gửi request trùng vì nghĩ thao tác chưa được nhận |
| Xử lý policy denial | Hiểu lý do bị từ chối và tìm đúng remediation | Thử bypass, gửi lại request giống hệt hoặc không biết liên hệ ai |
| Deploy lên staging | Chọn đúng artifact và environment, xác nhận rollout thành công | Deploy nhầm artifact hoặc không xác minh được kết quả |
| Tìm runbook | Mở đúng hướng dẫn liên quan tới alert/service | Chọn tài liệu cũ hoặc không xác định được owner |
| Ngừng sử dụng service | Khởi tạo quy trình decommission đúng và hiểu tài nguyên còn tồn tại | Xóa nhầm resource hoặc bỏ sót dependency/approval |

### 4.1. Định nghĩa success trước khi chạy test

Một tác vụ có thể có nhiều mức thành công:

- **Hoàn thành độc lập:** người dùng đạt kết quả đúng mà không cần trợ giúp.
- **Hoàn thành có gợi ý:** người dùng đạt kết quả sau một gợi ý trung lập từ moderator hoặc hệ thống.
- **Hoàn thành có can thiệp:** người kiểm thử phải chỉ bước cụ thể hoặc thao tác thay người dùng.
- **Không hoàn thành:** người dùng dừng, chọn sai kết quả hoặc không đạt mục tiêu trong giới hạn thời gian đã định.

Định nghĩa này cần được ghi trước khi kiểm thử để người quan sát không tự thay đổi tiêu chí theo từng người. Với tác vụ rủi ro cao, chỉ tính thành công khi trạng thái thực tế đúng và không vi phạm policy.

### 4.2. Tác vụ có điều kiện tiên quyết

Nếu người tham gia cần có account, project hoặc quyền cụ thể, hãy chuẩn bị trước và ghi rõ điều kiện. Không nên tính một lỗi do môi trường test chưa cấp quyền là lỗi usability. Ngược lại, nếu onboarding và yêu cầu quyền là một phần của trải nghiệm cần đánh giá, phải đưa nó vào tác vụ thay vì chuẩn bị sẵn.

## 5. Chỉ số đo khả năng hoàn thành tác vụ

Các chỉ số cần phản ánh cả kết quả lẫn mức nỗ lực người dùng bỏ ra.

### 5.1. Task completion rate

Task completion rate là tỷ lệ lượt thử đạt tiêu chí hoàn thành đã định nghĩa.

\[
\text{Completion rate} = \frac{\text{Số lượt hoàn thành theo tiêu chí}}{\text{Tổng lượt thử hợp lệ}} \times 100\%
\]

Nên báo cáo riêng hoàn thành độc lập, hoàn thành có gợi ý và hoàn thành có can thiệp. Nếu gộp tất cả thành “thành công”, số liệu có thể che khuất việc người dùng thường xuyên cần trợ giúp.

### 5.2. Time on task

Time on task đo thời gian từ lúc người tham gia bắt đầu tác vụ tới khi đạt kết quả hoặc dừng. Dùng median và percentile phù hợp để tránh một vài phiên rất dài làm sai lệch trung bình. Cần thống nhất có tính thời gian chờ backend hay không; có thể báo cáo riêng thời gian thao tác của người dùng và thời gian hệ thống xử lý.

Với workflow provisioning, nên tách:

- Thời gian tìm thông tin và điền request.
- Thời gian xác nhận/submit.
- Thời gian chờ backend hoặc approval.
- Thời gian xác minh resource và tìm thông tin kết nối.

Thời gian backend dài không nhất thiết là lỗi giao diện, nhưng giao diện cần thể hiện trạng thái chờ và cho phép người dùng rời trang rồi quay lại theo dõi.

### 5.3. Error rate và recovery

Đếm lỗi người dùng gặp trong quá trình thực hiện: chọn sai environment, nhập sai resource profile, bỏ sót owner, gửi trùng request, không tìm được tài liệu hoặc không nhận ra trạng thái đã hoàn tất.

Không chỉ đếm số lỗi. Cần phân loại theo mức độ:

- Lỗi tự phát hiện và tự sửa được.
- Lỗi cần đọc hướng dẫn hoặc dùng search.
- Lỗi cần nhờ người khác trợ giúp.
- Lỗi gây side effect sai hoặc rủi ro bảo mật.

Recovery time đo thời gian từ khi người dùng nhận ra lỗi tới khi trở lại đúng luồng. Một UI tốt giúp người dùng hiểu lỗi, sửa dữ liệu và tiếp tục mà không phải khởi tạo lại toàn bộ operation.

### 5.4. Help rate, abandonment và confidence

Help rate là tỷ lệ lượt thử cần trợ giúp. Abandonment rate là tỷ lệ tác vụ bị bỏ dở trước khi đạt mục tiêu. Sau mỗi tác vụ, có thể hỏi người tham gia tự đánh giá mức độ dễ thực hiện hoặc mức tự tin rằng kết quả đã đúng.

Confidence đặc biệt hữu ích cho IDP vì người dùng có thể hoàn tất thao tác nhưng không chắc resource được tạo ở môi trường nào, ai có quyền truy cập hoặc deployment đã hoàn tất chưa. Cần đối chiếu self-report với trạng thái thực tế.

## 6. Thiết kế kịch bản usability test

Một buổi test cần có mục tiêu, kịch bản, dữ liệu chuẩn bị, cách ghi nhận và tiêu chí thành công.

Một test plan cơ bản gồm:

1. **Mục tiêu:** vấn đề hoặc giả thuyết cần kiểm tra.
2. **Đối tượng:** vai trò và kinh nghiệm của người tham gia.
3. **Tác vụ:** nhiệm vụ trung lập, có điểm bắt đầu và kết thúc rõ.
4. **Environment:** portal/version, account, project, quyền và dữ liệu test.
5. **Metrics:** completion, time, error, help, confidence và accessibility observations.
6. **Moderator guide:** lời mở đầu, cách nhắc người tham gia suy nghĩ thành tiếng và cách đưa gợi ý.
7. **Evidence:** ghi chú, recording nếu có consent, event timeline và trạng thái backend.
8. **Analysis:** mức độ nghiêm trọng, tần suất, nguyên nhân và đề xuất cải thiện.

### 6.1. Ví dụ test script

**Bối cảnh:** Bạn là developer mới trong `team-commerce`. Nhóm cần một API để tra cứu trạng thái đơn hàng trên môi trường development. Bạn được cấp project và muốn tự tạo service.

**Nhiệm vụ:**

1. Tìm template phù hợp cho REST API.
2. Tạo service với tên `order-status-api` và xác nhận owner là `team-commerce`.
3. Chọn resource profile development phù hợp.
4. Gửi request và theo dõi operation tới khi hoàn tất.
5. Tìm repository, endpoint và hướng dẫn tiếp theo.

**Tiêu chí hoàn thành:** service tồn tại trong catalog với owner đúng; repository được tạo; deployment development ở trạng thái healthy; người tham gia tìm được endpoint và runbook liên quan mà không cần moderator chỉ đường.

**Quan sát:** người dùng tìm template ở đâu, thuật ngữ nào khiến họ dừng lại, họ có nhận ra profile chỉ dành cho development không, họ hiểu operation status thế nào, và họ có biết bước tiếp theo sau provisioning không.

Moderator không nên nói “Bạn hãy vào mục Templates”. Nếu người tham gia hỏi, moderator có thể hỏi lại “Bạn sẽ thử tìm ở đâu?” hoặc ghi nhận họ cần trợ giúp.

## 7. Chọn phương pháp kiểm thử phù hợp

Không có một phương pháp duy nhất trả lời mọi câu hỏi. Chọn phương pháp theo giai đoạn sản phẩm, rủi ro và loại bằng chứng cần thu thập.

| Phương pháp | Khi phù hợp | Bằng chứng thu được |
|---|---|---|
| Moderated usability test | Khám phá vấn đề và quan sát suy nghĩ của người dùng | Hành vi, điểm bối rối, cách diễn giải và câu hỏi |
| Unmoderated task test | Kiểm tra tác vụ từ xa với nhiều lượt thử | Completion, time, click path và phản hồi sau tác vụ |
| Contextual inquiry | Hiểu cách developer làm việc trong bối cảnh thật | Workflow hiện tại, workaround và dependency |
| Prototype test | Đánh giá luồng và ngôn ngữ trước khi hoàn thiện code | Vấn đề về cấu trúc, thuật ngữ và mental model |
| Accessibility evaluation | Kiểm tra khả năng sử dụng với công nghệ hỗ trợ | Keyboard, focus, screen reader và contrast findings |
| Diary/longitudinal study | Theo dõi trải nghiệm lặp lại qua nhiều ngày/tuần | Onboarding friction, operation follow-up và thói quen |
| Product analytics | Theo dõi hành vi trên diện rộng | Funnel, abandonment, retries và adoption patterns |
| Support-ticket analysis | Tìm điểm gây khó trong sử dụng thực tế | Câu hỏi lặp lại, lỗi và workaround |

Moderated test phù hợp khi cần hiểu vì sao người dùng thất bại. Analytics phù hợp để xác định vấn đề xảy ra thường xuyên ở đâu. Hai nguồn cần kết hợp: analytics chỉ ra nơi cần điều tra; usability test giải thích nguyên nhân.

### 7.1. Số lượng người tham gia

Với nghiên cứu định tính, một nhóm nhỏ người tham gia đại diện có thể làm lộ nhiều vấn đề usability phổ biến và giúp lặp lại thiết kế nhanh. Tuy nhiên, kết quả từ một số ít người không phải ước lượng thống kê cho toàn bộ developer population. Với so sánh tỷ lệ hoặc quyết định định lượng, cần thiết kế mẫu, cỡ mẫu và phân tích phù hợp.

Thường hữu ích hơn khi chạy nhiều vòng nhỏ, sửa vấn đề lớn rồi kiểm tra lại, thay vì tổ chức một đợt lớn nhưng không có cơ hội cải tiến giữa các vòng.

## 8. Quan sát mà không dẫn dắt người tham gia

Moderator cần tạo môi trường an toàn để người tham gia có thể mắc lỗi và nói ra điều họ nghĩ. Mục tiêu là kiểm tra thiết kế, không chấm điểm năng lực cá nhân.

Các thực hành tốt:

- Nói rõ không có câu trả lời đúng/sai và đang đánh giá sản phẩm.
- Đưa nhiệm vụ bằng ngôn ngữ tự nhiên, không nêu đường dẫn menu.
- Khuyến khích think-aloud: nói ra điều đang tìm, mong đợi và lý do chọn.
- Không giải thích thuật ngữ ngay khi người dùng dừng; ghi nhận khó khăn trước.
- Nếu cần gợi ý, ghi lại mức trợ giúp và nội dung gợi ý.
- Hỏi sau tác vụ về điều dễ/khó và mức tự tin.
- Ghi hành vi quan sát được, phân biệt với suy luận của người quan sát.
- Không sửa lỗi hộ người tham gia trước khi ghi nhận điểm thất bại.

Ví dụ ghi nhận tốt: “Người tham gia mở Service Catalog, nhập tên project vào ô tìm service, không thấy kết quả và quay lại trang chủ sau 35 giây.” Ghi nhận kém: “Người dùng không hiểu sản phẩm.”

## 9. Đo funnel và hành trình tác vụ trong IDP

Một tác vụ IDP thường có nhiều bước. Funnel giúp tìm bước mà người dùng bỏ dở hoặc lặp lại.

Ví dụ funnel tạo service:

```mermaid
flowchart LR
    A[Open catalog] --> B[Choose template]
    B --> C[Enter metadata]
    C --> D[Review policy and defaults]
    D --> E[Submit request]
    E --> F[Provisioning complete]
    F --> G[Find repo and endpoint]
    G --> H[First successful deployment]
```

Ở mỗi bước có thể đo:

- Tỷ lệ người dùng tiếp tục sang bước kế tiếp.
- Thời gian ở bước và thời gian chờ hệ thống.
- Số lần quay lại sửa field.
- Số validation error và policy denial.
- Tỷ lệ request trùng hoặc bị hủy.
- Tỷ lệ người dùng cần mở tài liệu hoặc tạo support ticket.
- Tỷ lệ hoàn thành tác vụ cuối cùng, chẳng hạn deployment đầu tiên thành công.

Không nên tối ưu riêng tỷ lệ bấm nút Submit. Nếu người dùng gửi request nhanh nhưng chọn sai environment, funnel nhìn có vẻ tốt trong khi chất lượng outcome giảm. Funnel phải gắn với kết quả thực tế và policy validation.

## 10. Kiểm thử thông tin trạng thái và phản hồi lỗi

Self-service workflow thường chạy bất đồng bộ. Người dùng cần hiểu operation đã được nhận, đang xử lý, đang chờ phê duyệt, bị từ chối, thất bại hay hoàn tất.

Một trạng thái tốt cần:

- Dùng nhãn dễ hiểu và nhất quán trên portal, API và notification.
- Phân biệt trạng thái của request với trạng thái của resource.
- Hiển thị bước hiện tại, bước hoàn tất và bước đang chờ.
- Giải thích lỗi ở mức người dùng có thể hành động.
- Nêu rõ liệu có thể retry, sửa request, chờ hay liên hệ owner.
- Giữ operation ID để hỗ trợ tra cứu.
- Tránh thông báo thành công trước khi resource thực sự được xác minh.

Ví dụ, “Provisioning failed” chưa đủ. Một thông báo hữu ích hơn có thể nói: “Database đã được tạo nhưng bước đăng ký catalog chưa hoàn tất. Operation `op-8f21` đang được hệ thống khôi phục; không gửi request tạo database mới.” Thông tin này giảm nguy cơ tạo trùng và giúp người dùng hiểu trạng thái thực tế.

### 10.1. Kiểm thử empty, loading và partial states

Không chỉ test trạng thái thành công. Cần có:

- Catalog chưa có service.
- Search không có kết quả.
- Loading lâu hoặc API chậm.
- Operation đang chờ approval.
- Operation bị policy deny.
- Một số bước đã hoàn tất, bước khác thất bại.
- Provider timeout với outcome chưa xác định.
- User không còn quyền xem resource.
- Resource đã bị xóa hoặc chuyển owner.

Giao diện cần thể hiện các trạng thái này bằng nội dung, cấu trúc và thông báo phù hợp, không chỉ dùng màu sắc.

## 11. Kiểm thử form, thuật ngữ và safe defaults

Form provisioning thường chứa nhiều trường kỹ thuật mà developer không phải lúc nào cũng hiểu. Kiểm thử cần xác định trường nào thực sự cần thiết, label có đúng mental model và default có phù hợp hay không.

Đối với từng field, xem xét:

- Label có dùng thuật ngữ quen thuộc với nhóm người dùng không?
- Có giải thích đơn vị, tác động và giới hạn không?
- Field có thể được suy ra từ project/service catalog không?
- Default có an toàn và phù hợp với phần lớn trường hợp không?
- Validation có xuất hiện gần field gây lỗi không?
- Người dùng có thể review toàn bộ request trước khi gửi không?
- Field nhạy cảm có được che và không ghi vào log không?

Ví dụ, trường `replicas` có thể có default phù hợp cho development, nhưng không nên giả định default đó đáp ứng production availability. Field `network exposure` cần giải thích public/private và tác động truy cập; không chỉ đưa hai giá trị kỹ thuật mà không có ngữ cảnh.

Safe default giúp người dùng hoàn thành nhanh, nhưng phải được phân biệt với policy bắt buộc. Nếu người dùng có thể thay đổi lựa chọn, UI cần thể hiện giới hạn; nếu không thể thay đổi, giải thích lý do và quy trình xin ngoại lệ khi được phép.

## 12. Kiểm thử tìm kiếm, điều hướng và khả năng khám phá

Service catalog và template catalog chỉ hữu ích nếu người dùng tìm được nội dung phù hợp.

Các nhiệm vụ cần kiểm tra:

- Tìm service theo tên, owner, domain, tag hoặc dependency.
- Phân biệt service với project, template và resource.
- Tìm template phù hợp theo runtime, workload type và maturity.
- Nhận biết template được hỗ trợ, deprecated hoặc experimental.
- Tìm owner, runbook, dashboard và repository từ service page.
- Quay lại operation đang chạy sau khi rời portal.
- Tìm tài liệu hoặc hướng dẫn từ thông báo lỗi.

Search test nên bao gồm từ khóa người dùng thực sự nhập, từ viết tắt, tên cũ và từ đồng nghĩa. Đánh giá cả chất lượng kết quả đầu tiên lẫn khả năng người dùng nhận ra kết quả đúng. Không chỉ đo số kết quả trả về.

Điều hướng cần giữ vị trí và context hợp lý. Khi người dùng mở một operation rồi quay lại catalog, họ không nên phải tìm lại project hoặc filter từ đầu nếu điều đó làm tăng công sức không cần thiết.

## 13. Accessibility là một phần của usability

IDP là công cụ làm việc hàng ngày. Giao diện cần hỗ trợ người dùng có khả năng nhìn, nghe, vận động và nhận thức khác nhau, cũng như các công nghệ hỗ trợ.

Các điểm cần kiểm tra:

- Toàn bộ tác vụ có thể hoàn thành bằng bàn phím.
- Focus indicator rõ và thứ tự focus hợp lý.
- Heading, landmark, label và tên accessible của control có ngữ nghĩa.
- Screen reader đọc được trạng thái validation, loading và operation update.
- Màu sắc không phải cách duy nhất thể hiện success, warning hoặc error.
- Contrast đáp ứng yêu cầu áp dụng cho text và UI component.
- Zoom và reflow không làm mất chức năng.
- Form có label, error association và hướng dẫn dễ hiểu.
- Dialog/modal quản lý focus và trả focus về vị trí phù hợp khi đóng.
- Bảng, menu, autocomplete và custom control hỗ trợ keyboard semantics.
- Animation và thông báo tự cập nhật không gây mất tập trung hoặc khó theo dõi.

WCAG cung cấp tiêu chí kỹ thuật để đánh giá accessibility; tổ chức nên xác định phiên bản và mức tuân thủ mục tiêu phù hợp. Automated accessibility scanner có thể phát hiện một số lỗi như thiếu label hoặc contrast, nhưng không thể thay thế kiểm thử keyboard, screen reader và đánh giá với người dùng.

### 13.1. Test bằng công nghệ hỗ trợ

Chọn các luồng quan trọng như tạo service, gửi request và theo dõi operation để kiểm thử bằng screen reader và keyboard. Quan sát xem người dùng có biết control nào đang focus, lỗi nằm ở field nào, trạng thái operation có được thông báo và nội dung cập nhật có bị đọc lặp quá nhiều không.

Không nên chỉ chạy một scanner rồi đánh dấu accessibility pass. Cần kết hợp automated checks, manual inspection và phản hồi người dùng có nhu cầu truy cập.

## 14. Đo mức dễ sử dụng sau mỗi tác vụ

Sau khi hoàn thành một tác vụ, có thể dùng câu hỏi ngắn để hiểu cảm nhận người dùng. Một câu hỏi phổ biến là Single Ease Question (SEQ), yêu cầu người dùng đánh giá tác vụ vừa thực hiện dễ hay khó trên thang điểm đã định nghĩa.

System Usability Scale (SUS) là bảng câu hỏi chuẩn hóa gồm 10 phát biểu, thường dùng để đánh giá cảm nhận usability tổng thể. Điểm SUS được tính theo quy tắc riêng và chuyển về thang 0–100; điểm này không phải phần trăm người dùng hài lòng hoặc tỷ lệ task success.

Các nguyên tắc khi dùng thang đo:

- Dùng nguyên văn câu hỏi và cách tính của thang đo đã chọn.
- Không tự sửa thang đo rồi so sánh với benchmark như thể vẫn là cùng công cụ.
- Báo cáo cỡ mẫu, nhóm người tham gia và thời điểm đo.
- Kết hợp điểm cảm nhận với task success, time, error và quan sát.
- Không diễn giải điểm tổng thể như bằng chứng cho mọi luồng đều dễ sử dụng.

Một người có thể hoàn thành nhanh nhưng cảm thấy không chắc chắn; người khác có thể thấy giao diện dễ nhưng chọn sai môi trường. Cần xem cả hành vi lẫn cảm nhận.

## 15. Phân tích dữ liệu định tính và định lượng

Sau test, tổng hợp vấn đề theo tác vụ và nguyên nhân. Không chỉ lập danh sách các ý kiến rời rạc.

### 15.1. Phân loại usability finding

Có thể phân loại theo:

- **Discoverability:** người dùng không tìm thấy chức năng.
- **Comprehension:** người dùng không hiểu label, trạng thái hoặc tác động.
- **Workflow:** thứ tự bước không phù hợp hoặc thiếu bước cần thiết.
- **Feedback:** hệ thống không phản hồi rõ sau thao tác.
- **Error prevention/recovery:** dễ mắc lỗi và khó sửa.
- **Accessibility:** control hoặc nội dung không sử dụng được với công nghệ hỗ trợ.
- **Trust/transparency:** người dùng không hiểu dữ liệu, quyền hoặc hành động nào sẽ xảy ra.

### 15.2. Đánh giá mức độ nghiêm trọng

Một finding có thể được xếp mức dựa trên tác động, tần suất và khả năng workaround:

| Mức | Mô tả | Ví dụ IDP |
|---|---|---|
| Blocker | Không thể hoàn thành tác vụ quan trọng hoặc tạo rủi ro lớn | Người dùng không thể gửi request vì form không accessible; có thể deploy nhầm production |
| High | Nhiều người gặp khó, cần trợ giúp hoặc dễ tạo sai trạng thái | Không phân biệt được project và environment |
| Medium | Gây chậm hoặc lỗi có thể tự khắc phục | Filter catalog khó tìm nhưng có đường điều hướng khác |
| Low | Bất tiện nhỏ, ít ảnh hưởng kết quả | Nhãn phụ chưa nhất quán nhưng không gây nhầm lẫn đáng kể |

Tần suất cần được diễn giải cùng cỡ mẫu. Nếu một người trong năm người gặp blocker, đó vẫn có thể là vấn đề nghiêm trọng dù chưa đủ dữ liệu để ước lượng tỷ lệ population.

### 15.3. Từ finding tới thay đổi

Mỗi finding nên có:

- Mô tả hành vi quan sát được.
- Tác vụ, bước và vai trò bị ảnh hưởng.
- Bằng chứng như ghi chú, timestamp, ảnh hoặc event trace đã được phép thu thập.
- Tác động và mức độ nghiêm trọng.
- Giả thuyết nguyên nhân.
- Thay đổi đề xuất và owner.
- Cách kiểm tra lại sau khi sửa.

Không nên nhảy thẳng từ một lời phàn nàn sang thay đổi UI mà chưa xác minh nguyên nhân. Có thể vấn đề nằm ở thuật ngữ, quyền, backend latency hoặc thiếu tài liệu chứ không phải vị trí nút.

## 16. Kết hợp usability test với product analytics

Product analytics cho biết người dùng làm gì ở quy mô lớn; usability test cho biết vì sao họ làm như vậy. Hai nguồn cần được liên kết cẩn thận.

Các event có thể đo:

- `catalog_search_submitted` và `catalog_result_opened`.
- `template_selected` và `project_form_validation_failed`.
- `self_service_request_submitted`.
- `operation_status_viewed` và `operation_help_opened`.
- `policy_denial_viewed` và `remediation_link_opened`.
- `first_deployment_succeeded`.
- `service_owner_updated` hoặc `decommission_request_started`.

Event nên có schema ổn định, event version, operation ID hoặc correlation ID đã được xử lý phù hợp và metadata cần thiết như task type, environment class và result category. Tránh ghi raw form values, access token, repository content hoặc dữ liệu cá nhân không cần thiết.

Analytics có thể cho thấy nhiều người mở trang operation nhưng không quay lại. Usability test có thể phát hiện họ không biết trang tự cập nhật hay không tìm được cách quay lại operation từ catalog. Khi kết hợp, đội sản phẩm có cơ sở sửa đúng vấn đề.

## 17. Kiểm thử thông báo, help và khả năng tự xử lý

Một IDP tốt không chỉ giúp người dùng làm đúng khi mọi thứ thuận lợi mà còn giúp họ xử lý khi có lỗi.

Kiểm tra xem:

- Error message có nêu điều gì xảy ra và bước tiếp theo không?
- Validation có chỉ ra field cụ thể và cách sửa không?
- Policy denial có giải thích reason code phù hợp và đường xin approval không?
- Operation unknown có cảnh báo không gửi lại request tạo resource không?
- Tài liệu được liên kết có đúng phiên bản và đúng service không?
- Người dùng có tìm được owner hoặc kênh hỗ trợ khi cần không?
- Help content có hiển thị đúng lúc mà không che khuất tác vụ không?

Đo self-service resolution rate: tỷ lệ vấn đề được người dùng tự xử lý mà không cần ticket hoặc can thiệp trực tiếp. Cần thận trọng khi diễn giải; giảm ticket có thể là dấu hiệu tốt, nhưng cũng có thể do người dùng bỏ cuộc. Phải kết hợp completion và abandonment.

## 18. Kiểm thử usability trên nhiều thiết bị và điều kiện

Developer thường dùng màn hình desktop rộng, nhưng có thể truy cập portal từ laptop nhỏ, cửa sổ chia đôi hoặc môi trường có zoom. Kiểm thử cần bao gồm các điều kiện phổ biến của người dùng thực.

Các trường hợp:

- Desktop với kích thước màn hình và độ phân giải phổ biến.
- Browser zoom và text scaling.
- Cửa sổ hẹp hoặc split-screen.
- Mạng chậm hoặc độ trễ cao.
- Session hết hạn trong lúc điền form.
- Refresh trang khi operation đang chạy.
- Mở nhiều tab cùng operation.
- Browser back/forward và deep link tới service/operation.
- Keyboard-only và screen reader.
- Nội dung dài, tên service/project và lỗi nhiều dòng.

Kiểm tra responsive không chỉ là các thành phần co lại; người dùng phải giữ được context, nhìn thấy hành động quan trọng và hiểu trạng thái trên màn hình nhỏ.

## 19. Thiết kế usability test cho từng giai đoạn phát triển

Nên kiểm thử từ sớm, trước khi mọi quyết định giao diện đã trở nên tốn kém để thay đổi.

| Giai đoạn | Câu hỏi | Phương pháp phù hợp |
|---|---|---|
| Discovery | Developer đang giải quyết công việc bằng cách nào? | Interview, contextual inquiry, support analysis |
| Concept | Cách tổ chức catalog và workflow có dễ hiểu không? | Card sorting, tree testing, prototype test |
| Design | Người dùng có tìm được action và hiểu form không? | Moderated usability test, accessibility review |
| Implementation | Giao diện thực tế có đúng với thiết kế và trạng thái backend không? | Task test trên staging, keyboard/screen reader checks |
| Beta | Nhóm pilot có hoàn thành tác vụ thật không? | Instrumented task test, feedback và funnel analysis |
| Production | Trải nghiệm có ổn định theo thời gian và nhóm người dùng không? | Product analytics, support trends, periodic usability study |

Khi có thay đổi lớn như chuyển service catalog, đổi template schema hoặc thiết kế lại provisioning flow, cần kiểm thử lại những tác vụ bị ảnh hưởng. Không cần chạy toàn bộ nghiên cứu từ đầu nếu phạm vi thay đổi nhỏ; chọn test tập trung theo risk.

## 20. Đưa usability vào release gate

Usability findings cần được đưa vào quy trình release như một loại chất lượng có tiêu chí, không chỉ là nhận xét sau khi giao diện đã hoàn thành.

Một release gate có thể yêu cầu:

- Các tác vụ quan trọng có tiêu chí hoàn thành và kết quả backend xác minh.
- Không còn blocker finding chưa có phương án xử lý.
- Task completion và error rate đạt mục tiêu đã thống nhất cho nhóm pilot.
- Thông báo trạng thái và lỗi có remediation rõ ràng.
- Accessibility checks và manual keyboard test đạt yêu cầu áp dụng.
- Analytics event không thu thập secret hoặc dữ liệu vượt mục đích.
- Có runbook/support path cho lỗi operation và policy denial.
- Các vấn đề còn lại có owner, mức độ và kế hoạch xử lý.

Mục tiêu số cần dựa trên baseline và tác vụ. Không nên áp một ngưỡng completion rate duy nhất cho mọi tác vụ; tạo service trên development và decommission một service production có độ phức tạp và rủi ro khác nhau.

### 20.1. Pilot và rollout

Triển khai cho nhóm đại diện trước giúp phát hiện vấn đề khi phạm vi ảnh hưởng còn nhỏ. Pilot cần có thời gian đủ để người dùng hoàn thành tác vụ lặp lại, không chỉ demo một lần. Thu thập feedback có cấu trúc và theo dõi analytics trước khi mở rộng.

Nếu release thay đổi luồng quan trọng, có thể dùng feature flag hoặc rollout theo nhóm. Cần xác định tiêu chí dừng hoặc rollback nếu task completion giảm mạnh, error rate tăng hoặc người dùng tạo nhầm resource.

## 21. Ví dụ xuyên suốt: kiểm thử khả dụng luồng tạo service

Đội IDP chuẩn bị phát hành phiên bản portal mới. Luồng tạo service được rút gọn và thêm resource profile mặc định. Mục tiêu là xác định developer có thể tạo service đúng owner và triển khai development mà không cần hướng dẫn trực tiếp.

**Chuẩn bị:** mời developer mới và developer đã dùng IDP; tạo account/project test có quyền tương đương môi trường thật; chuẩn bị template REST API, quota và mock dependency; bảo đảm test không tạo tài nguyên production.

**Tác vụ:** tìm template, tạo `order-status-api`, xác nhận owner, chọn profile development, gửi request, theo dõi operation, tìm repository và endpoint, rồi thực hiện deployment đầu tiên.

**Chỉ số:** task completion độc lập, time-to-submit, time-to-first-deployment, số lỗi validation, số lần sửa form, số lần mở help, số lần moderator gợi ý và mức tự tin sau khi hoàn thành.

**Quan sát:** một số developer hiểu `resource profile` là cấu hình production; một số không nhận ra operation đang chờ provisioner; một số tìm endpoint trong repository thay vì service page. Đây là các finding khác nhau: thuật ngữ, feedback trạng thái và discoverability.

**Cải tiến:** đổi label và thêm mô tả profile theo environment; hiển thị trạng thái operation cùng bước hiện tại và thời gian cập nhật; thêm link endpoint và runbook vào service summary. Sau sửa, chạy lại cùng tác vụ với nhóm người dùng khác và so sánh chỉ số cùng bối cảnh.

| Chỉ số | Trước cải tiến | Mục tiêu sau cải tiến |
|---|---|---|
| Hoàn thành độc lập | Baseline đo trong pilot | Tăng so với baseline |
| Chọn nhầm environment | Ghi nhận số lần và mức tác động | Không còn lỗi nghiêm trọng trong pilot |
| Gửi request trùng | Đếm request lặp theo operation | Giảm về mức không gây side effect |
| Time-to-first-deployment | Median và percentile theo nhóm | Giảm mà không tăng lỗi |
| Tìm endpoint/runbook | Tỷ lệ tìm đúng và thời gian tìm | Tăng tỷ lệ tìm đúng |
| Help rate | Tỷ lệ tác vụ cần trợ giúp | Giảm ở các bước được cải tiến |

Không điền số liệu giả định vào báo cáo. Mục tiêu định lượng chỉ được đặt sau khi có baseline, cỡ mẫu và mức rủi ro của tác vụ.

## 22. Bảo vệ quyền riêng tư trong nghiên cứu usability

Session recording, screen capture và event analytics có thể chứa repository name, ticket, email, access token hoặc dữ liệu nội bộ. Nghiên cứu cần thu thập vừa đủ để trả lời câu hỏi.

Các nguyên tắc:

- Thông báo mục tiêu và loại dữ liệu được ghi; xin consent khi cần.
- Dùng tenant, repository và dữ liệu test thay vì production data nếu có thể.
- Che secret, token, email và payload nhạy cảm trong recording.
- Giới hạn người được xem recording và thời gian lưu.
- Không ghi phím bấm hoặc nội dung clipboard nếu không cần thiết.
- Tách danh tính người tham gia khỏi kết quả phân tích khi có thể.
- Không dùng dữ liệu nghiên cứu để đánh giá hiệu suất cá nhân.
- Xóa dữ liệu theo retention đã công bố.

Nếu người tham gia gặp lỗi bảo mật hoặc truy cập dữ liệu ngoài phạm vi trong lúc test, cần dừng thao tác và xử lý theo quy trình incident; không tiếp tục chỉ để hoàn tất kịch bản.

## 23. Những sai lầm thường gặp

- **Chỉ hỏi người dùng có thích giao diện không:** ý kiến chung không chứng minh tác vụ hoàn thành được. Hãy quan sát họ thực hiện công việc thật.
- **Dùng thành viên nhóm xây dựng làm đối tượng duy nhất:** họ biết thuật ngữ và đường đi nội bộ. Hãy mời người dùng đại diện.
- **Hướng dẫn từng bước trong lúc test:** làm sai lệch kết quả. Hãy đưa mục tiêu và quan sát cách người dùng tự tìm.
- **Chỉ đo thời gian:** người dùng có thể nhanh nhưng chọn sai resource. Hãy kết hợp outcome, error và confidence.
- **Gộp mọi mức hoàn thành thành success:** che khuất nhu cầu trợ giúp. Hãy báo cáo completion độc lập riêng.
- **Chỉ kiểm thử happy path:** bỏ sót policy denial, timeout, partial state và empty state. Hãy test lỗi và recovery.
- **Dùng số lượng click làm mục tiêu:** ít click không nhất thiết dễ hiểu hơn. Hãy đánh giá kết quả và nỗ lực.
- **Chỉ dùng analytics:** biết người dùng bỏ ở bước nào nhưng không biết vì sao. Hãy bổ sung usability test.
- **Chỉ dùng test định tính:** khó hiểu mức độ phổ biến của vấn đề. Hãy kết hợp analytics và support data.
- **Coi scanner là đủ cho accessibility:** lỗi keyboard và screen reader có thể không được phát hiện. Hãy kiểm tra thủ công.
- **Không xác minh backend outcome:** người dùng có thể tưởng đã hoàn thành trong khi resource chưa sẵn sàng. Hãy đối chiếu operation và resource state.
- **Thu thập recording quá rộng:** tạo rủi ro lộ dữ liệu. Hãy giảm thiểu, che và giới hạn retention.
- **Không kiểm tra lại sau khi sửa:** thay đổi có thể tạo vấn đề mới. Hãy chạy lại tác vụ với người dùng đại diện.

## 24. Kết luận

Kiểm thử khả dụng và khả năng hoàn thành tác vụ giúp xác định developer có thể tự tìm, hiểu và hoàn thành công việc trên IDP hay không. Một chương trình kiểm thử tốt bắt đầu từ người dùng và tác vụ thực tế, định nghĩa success trước khi test, đo completion, time, error, help và confidence, đồng thời kết hợp quan sát định tính với analytics và support data.

Các luồng quan trọng cần được kiểm tra cả happy path, trạng thái chờ, policy denial, partial failure, recovery và accessibility. Kết quả phải được xác minh với trạng thái operation/resource thực tế; một lần bấm thành công không đồng nghĩa công việc đã hoàn tất. Khi usability findings được chuyển thành thay đổi có owner và được kiểm tra lại trước rollout, IDP có thể giảm ma sát cho developer, tăng khả năng tự phục vụ và giữ các thao tác nền tảng rõ ràng, an toàn, đáng tin cậy.
