# Khảo sát nhu cầu và chọn hành trình người dùng ưu tiên

> **Chương:** Quản trị nền tảng. **Học phần:** DEVOPS_BACKSTAGE — xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn. Bài học hướng dẫn khảo sát nhu cầu thực tế, lập bản đồ hành trình developer và chọn một hành trình có giá trị cao để triển khai trước.

## 1. Vì sao phải khảo sát trước khi xây dựng portal?

Backstage có nhiều khả năng: Software Catalog, Software Templates, TechDocs, Search, plugin và tích hợp với hệ thống DevOps. Nhưng việc cài đặt nhiều tính năng không tự động tạo ra trải nghiệm tốt. Một portal chỉ có giá trị khi giúp người dùng hoàn thành công việc cụ thể với ít bước chờ đợi, ít lỗi và ít phụ thuộc vào thao tác thủ công.

Các nhóm thường bắt đầu bằng danh sách tính năng mong muốn: tạo template, hiển thị dashboard CI/CD, mở trang tài liệu hoặc thêm plugin quan sát. Cách tiếp cận này có nguy cơ giải quyết triệu chứng riêng lẻ mà bỏ qua toàn bộ quy trình. Ví dụ, developer khó tạo service mới có thể do thiếu template, nhưng cũng có thể do quy trình cấp repository, quyền cloud, owner approval và secrets chưa được chuẩn hóa.

Khảo sát nhu cầu cần trả lời:

- Ai đang cố hoàn thành công việc nào?
- Họ bắt đầu từ đâu và cần thông tin gì?
- Các bước hiện tại diễn ra trong hệ thống nào?
- Họ phải chờ ai, xin quyền ở đâu hoặc nhập lại dữ liệu bao nhiêu lần?
- Bước nào thường thất bại và hậu quả là gì?
- Công việc nào lặp lại thường xuyên và có thể chuẩn hóa?
- Backstage có thể cải thiện phần nào, còn dependency nào phải xử lý ở hệ thống khác?
- Làm thế nào đo được kết quả sau khi triển khai?

Mục tiêu là chọn một hành trình người dùng có vấn đề rõ, có dữ liệu chứng minh, có khả năng cải thiện bằng portal và có phạm vi đủ nhỏ để thử nghiệm.

## 2. Phân biệt người dùng, stakeholder và khách hàng nội bộ

Không chỉ platform team mới là người dùng của Backstage. Portal có thể phục vụ nhiều nhóm với mục tiêu khác nhau.

| Nhóm | Công việc thường gặp | Nhu cầu điển hình |
|---|---|---|
| Application developer | Tạo service, tìm owner, đọc tài liệu, deploy | Tự phục vụ, hướng dẫn rõ, ít chờ đợi |
| Tech lead | Chuẩn hóa kiến trúc và chất lượng service | Template, golden path, policy và trạng thái tuân thủ |
| SRE/Operations | Điều tra sự cố, tìm dependency và runbook | Catalog chính xác, ownership, observability và links |
| Security engineer | Kiểm tra quyền, risk và security posture | Metadata tin cậy, audit, policy và evidence |
| Platform engineer | Cung cấp năng lực dùng chung | Nhu cầu thực, adoption và khả năng vận hành |
| Engineering manager | Theo dõi năng lực và bottleneck | Lead time, ownership coverage và developer experience |
| Product owner/architect | Quản lý domain, system và API | Service relationships, lifecycle và discoverability |
| Support/On-call | Xác định service và người chịu trách nhiệm | Tìm owner, escalation path và tài liệu vận hành |

Một người có thể vừa là user vừa là stakeholder. Developer sử dụng template là user trực tiếp; manager cấp thời gian và quyết định ưu tiên; security team đặt constraint; platform team chịu trách nhiệm vận hành. Phân biệt các vai trò giúp không nhầm người phê duyệt với người thực sự trải nghiệm vấn đề.

### 2.1. Ai cần được mời khảo sát?

Chọn người đại diện cho:

- Team có quy mô và maturity khác nhau.
- Service mới và service đã vận hành lâu.
- Các ngôn ngữ/runtime và môi trường triển khai khác nhau.
- Developer mới onboard và developer đã làm lâu.
- Người thường xuyên dùng golden path và người đang tránh dùng nó.
- Người trực tiếp xử lý bước thủ công hoặc phê duyệt.

Không chỉ phỏng vấn nhóm platform-friendly. Những team ít dùng portal có thể đang gặp vấn đề quan trọng nhất.

## 3. Xác định mục tiêu nghiên cứu

Trước khi gửi survey hoặc đặt lịch phỏng vấn, viết research brief ngắn.

Một brief tốt có:

| Thành phần | Nội dung cần xác định |
|---|---|
| Business goal | Kết quả tổ chức muốn cải thiện, ví dụ giảm lead time tạo service |
| Research question | Điều cần hiểu, ví dụ vì sao developer phải mở nhiều công cụ khi tạo service |
| Target users | Nhóm người dùng và tiêu chí chọn mẫu |
| Scope | Hành trình hoặc công việc được khảo sát |
| Out of scope | Những vấn đề không nằm trong nghiên cứu hiện tại |
| Method | Interview, survey, observation, analytics hoặc document review |
| Evidence | Loại dữ liệu cần thu thập |
| Decision | Quyết định sẽ được đưa ra sau nghiên cứu |
| Owner/timeline | Người phụ trách và thời hạn |

Ví dụ research question: “Developer cần thực hiện những bước nào từ lúc có ý tưởng service đến khi service được deploy lần đầu, và bước nào gây chờ đợi hoặc lỗi nhiều nhất?”

Câu hỏi này trung lập với giải pháp. Nó không giả định câu trả lời phải là “cần thêm Software Template”.

### 3.1. Giả thuyết không phải sự thật

Có thể ghi giả thuyết ban đầu:

- Developer mất nhiều thời gian tìm owner và repository.
- Service mới thường phải tạo thủ công nhiều cấu hình giống nhau.
- Tài liệu onboarding không khớp với quy trình hiện tại.
- Quyền truy cập được cấp qua nhiều ticket riêng biệt.

Mỗi giả thuyết cần được kiểm tra bằng phỏng vấn, quan sát, ticket hoặc dữ liệu hệ thống. Không dùng số người đồng ý trong một cuộc họp để kết luận vấn đề phổ biến.

## 4. Chọn phương pháp khảo sát phù hợp

Kết hợp phương pháp định tính và định lượng để hiểu cả nguyên nhân lẫn quy mô.

| Phương pháp | Trả lời câu hỏi | Điểm mạnh | Hạn chế |
|---|---|---|---|
| Interview | Vì sao người dùng gặp vấn đề? | Khám phá nguyên nhân, ngoại lệ và cảm xúc | Mẫu nhỏ, cần tổng hợp cẩn thận |
| Contextual observation | Người dùng thực hiện công việc thực tế ra sao? | Phát hiện thao tác, workaround và chờ đợi | Tốn thời gian, cần đồng thuận |
| Survey | Vấn đề phổ biến đến mức nào? | Thu thập nhiều phản hồi | Câu hỏi dẫn dắt tạo bias |
| Analytics | Hành vi hiện tại có đặc điểm gì? | Có thể đo xu hướng và funnel | Không giải thích được nguyên nhân |
| Support/ticket review | Lỗi và yêu cầu nào lặp lại? | Có evidence từ sự cố thực tế | Ticket có thể thiếu hoặc lệch về vấn đề nổi bật |
| Workshop | Các nhóm có cách nhìn nào khác nhau? | Đồng bộ thuật ngữ và dependency | Người có tiếng nói lớn có thể chi phối |
| Artifact review | Quy trình và policy hiện đang được mô tả thế nào? | Phát hiện khoảng cách giữa tài liệu và thực tế | Tài liệu có thể lỗi thời |

Một nghiên cứu nhỏ có thể bắt đầu bằng 6–10 cuộc phỏng vấn đại diện, quan sát 2–4 hành trình và survey ngắn để xác nhận mức độ phổ biến. Đây là quy mô tham khảo, không phải ngưỡng thống kê áp dụng cho mọi tổ chức.

### 4.1. Phỏng vấn trước, survey sau

Interview giúp tìm đúng ngôn ngữ người dùng và phát hiện vấn đề mà nhóm nghiên cứu chưa nghĩ tới. Sau đó dùng survey để kiểm tra vấn đề nào phổ biến hơn, nhóm nào bị ảnh hưởng và tần suất ra sao.

Nếu gửi survey quá sớm với danh sách tính năng do platform team tự nghĩ ra, câu trả lời dễ bị giới hạn trong những lựa chọn có sẵn.

### 4.2. Quan sát công việc thật

Đề nghị người tham gia thực hiện một nhiệm vụ gần đây hoặc walkthrough một trường hợp thực tế. Quan sát:

- Họ bắt đầu ở đâu?
- Họ tìm thông tin bằng cách nào?
- Có chuyển qua nhiều tab/tool không?
- Có copy/paste dữ liệu giữa hệ thống không?
- Họ phải nhắn ai hoặc chờ approval nào?
- Có lỗi hoặc bước không được ghi trong tài liệu không?
- Họ dùng workaround nào?

Không yêu cầu người tham gia tiết lộ secret, token, dữ liệu khách hàng hoặc nội dung production nhạy cảm.

## 5. Chuẩn bị bộ câu hỏi phỏng vấn

Câu hỏi nên tập trung vào hành vi gần đây và bằng chứng cụ thể thay vì ý kiến chung.

### 5.1. Câu hỏi mở đầu

1. Hãy kể về lần gần nhất bạn tạo một service mới.
2. Bạn bắt đầu từ yêu cầu nào và biết cần làm gì bằng cách nào?
3. Những công cụ hoặc nhóm nào bạn phải làm việc cùng?
4. Bước nào mất nhiều thời gian nhất?
5. Bạn đã phải nhờ ai hỗ trợ và chờ bao lâu?
6. Có bước nào bạn phải làm lại hoặc nhập cùng dữ liệu nhiều lần không?
7. Lần gần nhất quy trình thất bại là khi nào? Điều gì xảy ra?
8. Bạn dùng tài liệu hoặc checklist nào? Chỗ nào không còn đúng?
9. Nếu không dùng quy trình chính thức, bạn đang dùng workaround nào?
10. Điều gì sẽ giúp bạn biết service đã sẵn sàng vận hành?

### 5.2. Câu hỏi theo từng hành trình

**Tìm service và owner**

- Khi cần sửa một service bạn chưa biết, bạn tìm repository và owner thế nào?
- Bạn có tin metadata trong Catalog không? Vì sao?
- Nếu owner hoặc dependency sai, bạn báo và sửa ở đâu?

**Tạo service mới**

- Bạn phải tạo repository, pipeline, namespace, secret và dashboard theo thứ tự nào?
- Những phần nào có thể dùng lại?
- Approval nào là bắt buộc và approval nào chỉ là thói quen?

**Đọc tài liệu và vận hành**

- Khi có sự cố, bạn tìm runbook và dependency ở đâu?
- Tài liệu nào thường bị thiếu hoặc lỗi thời?
- Bạn xác định người on-call như thế nào?

**Tích hợp DevOps**

- Bạn kiểm tra build, deploy và security status ở những công cụ nào?
- Có phải rời portal để hoàn thành tác vụ không?
- Hành động nào cần permission hoặc audit riêng?

### 5.3. Câu hỏi tránh dẫn dắt

| Câu hỏi dẫn dắt | Cách hỏi trung lập |
|---|---|
| Bạn có muốn một Software Template để tạo service không? | Lần gần nhất tạo service, bạn đã thực hiện những bước nào? |
| Catalog sẽ giúp bạn tìm owner nhanh hơn chứ? | Khi cần tìm owner, bạn làm thế nào và thường mất bao lâu? |
| Bạn có thích dashboard deploy trong portal không? | Khi kiểm tra một lần deploy, bạn mở những công cụ nào và cần thông tin gì? |
| Bạn có thấy tài liệu hiện tại khó dùng không? | Hãy kể lần gần nhất bạn cần tìm một hướng dẫn nhưng không tìm thấy ngay. |

Không hỏi người dùng đánh giá giải pháp trước khi hiểu vấn đề. Hãy hỏi về sự kiện đã xảy ra, tần suất, tác động và cách họ xử lý.

## 6. Thiết kế survey ngắn và có thể phân tích

Survey dùng để đo tần suất, phạm vi và mức độ ảnh hưởng. Giữ survey ngắn, giải thích mục đích và cho phép người tham gia bỏ qua câu không phù hợp.

Ví dụ câu hỏi:

| Câu hỏi | Loại câu trả lời |
|---|---|
| Trong 90 ngày qua, bạn đã tạo service mới bao nhiêu lần? | 0 / 1 / 2–5 / trên 5 |
| Khi tạo service, bạn thường phải dùng bao nhiêu công cụ? | 1 / 2–3 / 4–5 / trên 5 |
| Bước nào thường gây chờ đợi nhất? | Chọn tối đa 2 + Other |
| Bạn thường mất bao lâu từ yêu cầu đến deploy đầu tiên? | Khoảng thời gian |
| Bạn có biết owner của service mình phụ trách không? | Có / Không / Không chắc |
| Bạn tin độ chính xác của Catalog ở mức nào? | Thang 1–5 |
| Bạn đã dùng TechDocs trong tháng vừa qua chưa? | Có / Không |
| Bạn muốn mô tả một workaround đang dùng? | Câu trả lời mở, không bắt buộc |

### 6.1. Cách chọn thang đo

- Dùng khoảng thời gian thay vì yêu cầu nhớ số phút chính xác nếu người dùng khó đo.
- Có lựa chọn “Không áp dụng” và “Không biết”.
- Không trộn hai khái niệm trong cùng một câu.
- Đặt câu hỏi hành vi trước câu hỏi hài lòng.
- Cho phép trả lời mở để phát hiện vấn đề ngoài danh sách.

### 6.2. Tránh bias trong survey

- Không chỉ gửi survey tới người đã dùng Backstage.
- Không gửi câu hỏi có sẵn câu trả lời mong muốn.
- Không để manager theo dõi câu trả lời cá nhân nếu mục đích là nghiên cứu trải nghiệm.
- Báo cáo response rate và nhóm chưa phản hồi.
- Phân biệt “chưa từng dùng” với “không cần dùng”.

## 7. Xây dựng persona và Job To Be Done

Persona trong platform engineering nên dựa trên công việc, bối cảnh và trách nhiệm, không dựa trên mô tả nhân khẩu học không liên quan.

Ví dụ persona:

| Persona | Bối cảnh | Mục tiêu | Khó khăn |
|---|---|---|---|
| New service developer | Vừa nhận yêu cầu tạo service | Có repo, pipeline và môi trường chạy được | Không biết chuẩn nội bộ và phải chờ nhiều nhóm |
| Existing service maintainer | Sửa service do team khác tạo | Tìm owner, tài liệu và dependency | Metadata không đầy đủ hoặc stale |
| On-call engineer | Điều tra alert | Xác định service, runbook và người xử lý | Thông tin nằm rải rác nhiều công cụ |
| Platform operator | Hỗ trợ nhiều team | Cung cấp golden path dùng chung | Nhiều yêu cầu lặp lại, khó theo dõi adoption |

### 7.1. Job To Be Done

Mô tả job theo cấu trúc:

**Khi** [bối cảnh], **tôi muốn** [tiến bộ cần đạt], **để** [kết quả có ý nghĩa].

Ví dụ:

“Khi được giao xây dựng một API mới, tôi muốn khởi tạo service theo chuẩn của tổ chức và biết rõ các bước còn thiếu, để có thể deploy an toàn mà không phải hỏi nhiều nhóm về cấu hình nền tảng.”

Job mô tả kết quả người dùng cần đạt, không gắn sẵn giải pháp. “Tôi muốn một template Backstage” là solution request, không phải job.

### 7.2. Phân biệt persona với role permission

Persona giúp hiểu nhu cầu; role/permission xác định hành động được phép. Không suy ra quyền production chỉ vì người dùng thuộc persona “developer”. Quyền phải theo identity, policy, resource và approval của tổ chức.

## 8. Lập bản đồ hành trình người dùng

Journey map mô tả toàn bộ quá trình từ trigger đến outcome. Mỗi bước nên ghi hành động, công cụ, thông tin, cảm xúc, thời gian, lỗi và dependency.

Ví dụ hành trình tạo service mới:

~~~mermaid
journey
    title Tạo service mới từ yêu cầu đến deploy đầu tiên
    section Khởi tạo
      Nhận yêu cầu và chuẩn nội bộ: 3: Developer
      Tìm owner và system: 2: Developer
    section Tạo tài nguyên
      Tạo repository: 3: Developer
      Xin quyền và secrets: 1: Developer
      Tạo pipeline và môi trường: 2: Developer
    section Kiểm chứng
      Chạy build và security checks: 3: Developer
      Đọc tài liệu vận hành: 2: Developer
    section Phát hành
      Deploy lần đầu: 3: Developer
      Đăng ký owner và runbook: 2: Developer
~~~

Mức điểm trong sơ đồ chỉ minh họa cảm nhận; cần thay bằng evidence phỏng vấn/quan sát.

### 8.1. Các lane cần ghi

| Lane | Câu hỏi |
|---|---|
| Trigger | Điều gì khởi đầu hành trình? |
| User action | Người dùng thực hiện thao tác nào? |
| Touchpoint | Họ dùng portal, Git, CI/CD, ticket hay chat? |
| Information | Họ cần input/output nào? |
| Wait time | Họ chờ người hoặc hệ thống nào? |
| Pain point | Điều gì gây lỗi, nhầm lẫn hoặc lặp lại? |
| Emotion/confidence | Họ tự tin hay không chắc ở bước nào? |
| Backend process | Hệ thống hoặc team nào xử lý phía sau? |
| Policy/control | Approval, identity hoặc security gate nào áp dụng? |
| Outcome | Bằng chứng nào cho biết bước đã hoàn tất? |

### 8.2. Phân biệt active time và wait time

Một bước mất 30 phút không nhất thiết là 30 phút thao tác. Có thể người dùng chỉ làm 5 phút và chờ approval 25 phút. Phân biệt active time, wait time, rework time và failure recovery để tìm đúng bottleneck.

### 8.3. Hành trình hiện tại và hành trình mong muốn

Vẽ hai bản đồ:

- **As-is:** quy trình thật đang diễn ra, kể cả workaround.
- **To-be:** quy trình sau cải thiện, chỉ rõ phần Backstage xử lý và phần hệ thống khác vẫn chịu trách nhiệm.

Không vẽ to-be như thể mọi approval, security control và dependency sẽ biến mất. Portal nên làm quy trình minh bạch và tự phục vụ hơn, không bỏ qua kiểm soát bắt buộc.

## 9. Tìm pain point và nguyên nhân gốc

Mỗi pain point cần gắn với bằng chứng và tác động.

Ví dụ:

| Pain point | Evidence cần có | Tác động |
|---|---|---|
| Không tìm thấy owner | Interview, ticket chuyển sai team, entity thiếu owner | Chậm sửa lỗi và escalations |
| Tạo repo/pipeline thủ công | Quan sát, thời gian thao tác, lỗi cấu hình lặp | Lead time dài, drift |
| Tài liệu onboarding stale | Search terms, feedback, lỗi thao tác | Onboarding lâu, hỏi support nhiều |
| Không thấy trạng thái deploy | Số lần mở nhiều dashboard, thời gian tìm status | Context switching và chậm quyết định |
| Quyền cấp thủ công | Ticket volume, approval wait time | Bottleneck và audit khó |

### 9.1. Dùng Five Whys có kiểm chứng

Ví dụ “developer phải chờ hai ngày để deploy”:

1. Vì sao? Chờ quyền truy cập môi trường.
2. Vì sao? Quyền phải được cấp thủ công.
3. Vì sao? Không có mapping rõ giữa service owner và permission policy.
4. Vì sao? Catalog thiếu metadata owner hoặc identity mapping.
5. Vì sao? Quy trình onboarding không yêu cầu xác minh metadata.

Đây chỉ là giả thuyết nguyên nhân. Cần kiểm tra ticket, policy, IAM workflow và người thực hiện. Không dừng ở câu trả lời “cần thêm một plugin”.

### 9.2. Tách symptom, cause và solution

- Symptom: developer không biết service thuộc team nào.
- Possible cause: Catalog thiếu owner, dữ liệu không đồng bộ hoặc Group reference không resolve.
- Candidate solution: cải thiện metadata ownership, provider sync và UI discoverability.

Chọn giải pháp sau khi xác định nguyên nhân, không mặc định tất cả vấn đề đều cần plugin mới.

## 10. Chấm điểm và chọn hành trình ưu tiên

Sau khi tổng hợp nghiên cứu, lập danh sách journey candidates. Chọn tiêu chí có thể giải thích và áp dụng nhất quán.

Một mô hình scoring minh họa:

| Tiêu chí | Trọng số | Câu hỏi |
|---|---:|---|
| User impact | 25% | Vấn đề ảnh hưởng nghiêm trọng đến khả năng hoàn thành công việc không? |
| Frequency/reach | 20% | Bao nhiêu người gặp và gặp thường xuyên thế nào? |
| Time/cost reduction | 15% | Có thể giảm active time, wait time hoặc rework bao nhiêu? |
| Strategic alignment | 15% | Có hỗ trợ mục tiêu platform/golden path không? |
| Feasibility | 10% | Có thể triển khai với nguồn lực và dependency hiện có không? |
| Evidence confidence | 10% | Mức độ tin cậy của dữ liệu nghiên cứu? |
| Risk/manageability | 5% | Rủi ro bảo mật, quyền và vận hành có kiểm soát được không? |

Chấm từng tiêu chí theo thang 1–5. Với tiêu chí risk/manageability, điểm cao nghĩa là rủi ro thấp hơn hoặc có biện pháp quản lý tốt hơn. Có thể thay trọng số theo chiến lược tổ chức, nhưng phải chốt trước khi xếp hạng.

Công thức:

\[
Score = \sum_{i=1}^{n} Weight_i \times \frac{Rating_i}{5}
\]

Nếu trọng số nhập dưới dạng phần trăm, tổng trọng số phải bằng 100%. Điểm số giúp so sánh có cấu trúc; không thay thế quyết định của người chịu trách nhiệm.

### 10.1. Ví dụ scoring minh họa

Giả sử nghiên cứu phát hiện ba journey candidates:

| Hành trình | Impact | Reach | Time/cost | Alignment | Feasibility | Evidence | Risk | Điểm quy đổi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tạo service mới đến deploy đầu tiên | 5 | 4 | 5 | 5 | 3 | 4 | 3 | 88% |
| Tìm owner và runbook khi có sự cố | 5 | 5 | 3 | 4 | 4 | 5 | 4 | 88% |
| Tìm trạng thái build/deploy | 3 | 4 | 3 | 3 | 5 | 4 | 5 | 72% |

Điểm trên chỉ là dữ liệu giả định để minh họa cách tính. Hai journey đầu bằng điểm nhưng có profile khác nhau. Cần xem dependency, criticality và khả năng pilot để chọn. Ví dụ, nếu Catalog ownership đang thiếu nghiêm trọng và ảnh hưởng incident response, journey tìm owner/runbook có thể được ưu tiên trước dù không tạo ra template mới.

### 10.2. Hard constraint trước khi xếp hạng

Một journey không được chọn làm pilot nếu:

- Chưa có owner chịu trách nhiệm.
- Phụ thuộc vào hệ thống chưa có quyền tích hợp hoặc chưa được phê duyệt.
- Có nguy cơ cấp quyền vượt policy.
- Không thể đo baseline hoặc outcome.
- Chưa có cách rollback/disable an toàn.
- Dữ liệu nguồn không đáng tin cậy và không có kế hoạch sửa.

Điểm tổng cao không bù được hard constraint chưa giải quyết.

### 10.3. Phân biệt priority với dependency

Một journey có thể có giá trị cao nhưng cần nền tảng khác trước. Ví dụ tạo service tự động cần catalog ownership, template parameters, Git provider integration, permission model và CI/CD action. Lập dependency map và chọn một pilot có thể triển khai từng phần.

## 11. Từ journey ưu tiên đến Backstage capability

Sau khi chọn journey, ánh xạ pain point sang capability phù hợp. Không ép mọi bước vào Backstage nếu hệ thống khác là nơi thực thi chính.

| Nhu cầu người dùng | Capability có thể hỗ trợ | Dependency cần xác minh |
|---|---|---|
| Tìm service và owner | Software Catalog, Search, ownership relations | Metadata đầy đủ, Group/User sync |
| Tạo service theo chuẩn | Software Templates / Scaffolder | SCM integration, permissions, actions, secrets |
| Tìm tài liệu kỹ thuật | TechDocs, Search, entity links | Docs source, build/publish pipeline |
| Xem trạng thái build/deploy | CI/CD plugin hoặc integration | API, identity, data freshness |
| Tìm dependency và API | Catalog relations, API entities | Descriptor quality và schema |
| Xin quyền môi trường | Portal workflow/plugin có thể điều phối | IAM/approval system và audit |
| Theo dõi security posture | Plugin/integration hiển thị trạng thái | Scanner source, policy và access control |
| Tìm runbook khi có incident | Catalog ownership, TechDocs, links | On-call metadata và tài liệu được duy trì |

Backstage thường đóng vai trò portal/orchestration và catalog context. Hệ thống CI/CD, SCM, IAM, cloud và observability vẫn thực hiện trách nhiệm chuyên biệt của chúng.

### 11.1. Ví dụ mapping journey tạo service

| Bước hiện tại | Pain point | Capability/pilot |
|---|---|---|
| Tìm chuẩn service | Tài liệu phân tán | TechDocs/guided documentation |
| Tạo repository | Nhập cấu hình lặp | Software Template |
| Khai báo owner/system | Dễ thiếu metadata | Template sinh catalog-info.yaml |
| Tạo pipeline | Cấu hình thủ công | Scaffolder action gọi CI/CD workflow |
| Cấp quyền | Chờ approval, khó truy vết | Integration với IAM approval workflow |
| Deploy lần đầu | Không rõ bước tiếp theo | Link trạng thái pipeline và hướng dẫn deploy |
| Bàn giao vận hành | Thiếu runbook | Template checklist và TechDocs |

Pilot có thể chỉ tự động hóa repository, catalog descriptor và pipeline skeleton trước. Quyền production vẫn theo approval riêng nếu policy yêu cầu.

## 12. Thiết kế pilot và phạm vi MVP

Một journey ưu tiên nên được chuyển thành pilot có ranh giới rõ.

MVP cần xác định:

- Persona và team tham gia.
- Trigger và outcome cần đạt.
- Các bước nằm trong portal.
- Các bước vẫn do hệ thống/team khác xử lý.
- Input/output của từng bước.
- Owner của tích hợp.
- Permission và approval.
- Failure path và support path.
- Baseline và success metrics.
- Thời gian pilot và tiêu chí dừng.

### 12.1. Chọn pilot group

Chọn một vài team có workload đại diện, có owner tham gia và có khả năng cung cấp feedback. Tránh chỉ chọn team có hạ tầng giống platform team; pilot cần kiểm tra khác biệt đủ thực tế.

### 12.2. Đặt guardrail

Ví dụ:

- Template không được ghi secret vào repository.
- Service mới phải có owner hợp lệ.
- Tạo repository phải tuân thủ naming convention.
- Pipeline phải chạy security checks.
- Action có quyền ghi phải được giới hạn và audit.
- Nếu provisioning lỗi, người dùng biết trạng thái và cách retry an toàn.
- Không tạo resource trùng khi action được retry.

### 12.3. Failure path

Mỗi bước tự phục vụ cần nêu:

- Lỗi nào có thể retry?
- Retry có idempotent không?
- Có resource nào đã được tạo một phần không?
- Ai có thể resume hoặc clean up?
- Có thể hủy request không?
- Người dùng xem trạng thái và correlation ID ở đâu?

Một golden path không chỉ mô tả đường thành công; nó phải giúp người dùng phục hồi khi bước tự động thất bại.

## 13. Đo kết quả trước và sau

Không dùng số lượng plugin hoặc số lần mở portal làm thước đo duy nhất. Đo kết quả của journey.

| Nhóm | Metric gợi ý | Cách hiểu |
|---|---|---|
| Speed | Lead time từ yêu cầu đến deploy đầu tiên | Thời gian end-to-end |
| Effort | Active time và số lần nhập dữ liệu lặp | Công sức thực tế |
| Waiting | Approval/provisioning wait time | Bottleneck ngoài thao tác |
| Quality | Template/pipeline success rate, rework | Mức ổn định |
| Adoption | Tỷ lệ journey hoàn tất qua portal | Người dùng có dùng golden path không |
| Discoverability | Thời gian tìm owner/runbook | Khả năng tìm thông tin |
| Ownership | Tỷ lệ Component có owner hợp lệ | Chất lượng Catalog |
| Support | Ticket/câu hỏi lặp lại trên mỗi journey | Chi phí hỗ trợ |
| Security | Policy violation và quyền cấp sai | Guardrail có hiệu quả không |
| Satisfaction | Feedback sau khi hoàn tất công việc | Cảm nhận và confidence |

### 13.1. Thiết lập baseline

Đo trước khi triển khai:

- Số lần thực hiện journey mỗi tháng.
- Median và p90 lead time.
- Active time và wait time.
- Tỷ lệ thất bại và rework.
- Số lần phải hỏi platform team.
- Tỷ lệ metadata owner hợp lệ.
- Mức độ hài lòng và confidence.

Dùng cùng định nghĩa metric trước và sau. Nếu thay đổi quy trình đo, ghi rõ để không so sánh sai.

### 13.2. Đo adoption có ngữ cảnh

Một template có nhiều lần chạy chưa chắc tạo ra service production thành công. Đo funnel từ bắt đầu, hoàn tất scaffold, build, deploy, đến service có owner/docs/runbook. Phân biệt người dùng quay lại vì quy trình tốt với người dùng retry vì lỗi.

### 13.3. Kết hợp định lượng và định tính

Metric cho biết điều gì thay đổi; interview/follow-up giúp giải thích vì sao. Sau pilot, phỏng vấn cả người hoàn tất nhanh lẫn người bỏ dở để tìm failure mode và nhu cầu chưa được đáp ứng.

## 14. Quản trị research và quyền riêng tư

Khảo sát developer cần minh bạch mục đích và bảo vệ người tham gia.

- Nói rõ nghiên cứu dùng để cải thiện quy trình, không dùng để đánh giá hiệu suất cá nhân.
- Chỉ thu thập thông tin cần thiết.
- Không ghi secret, token, dữ liệu khách hàng hoặc nội dung nhạy cảm.
- Ẩn danh/pseudonymize phản hồi khi báo cáo.
- Giới hạn quyền truy cập bản ghi phỏng vấn.
- Đặt thời hạn lưu và xóa dữ liệu nghiên cứu.
- Xin đồng thuận trước khi ghi âm/ghi hình hoặc quan sát màn hình.
- Không công bố trích dẫn có thể nhận diện cá nhân nếu chưa được phép.
- Phân biệt feedback tự nguyện với telemetry vận hành.

Telemetry portal cần có notice, retention và access policy phù hợp. Không biến research analytics thành công cụ theo dõi năng suất cá nhân.

### 14.1. Quyền truy cập và security review

Nếu journey liên quan đến tạo repository, cấp secret, triển khai hoặc truy cập cloud, mời security/IAM owner tham gia từ đầu. Xác định actor, scope, approval, audit event và cách revoke. Không để trải nghiệm self-service tạo đường vòng qua policy.

## 15. Workshop chọn hành trình ưu tiên

Tổ chức workshop với developer đại diện, platform, SRE, security và engineering lead.

### Agenda tham khảo (90 phút)

| Thời gian | Hoạt động | Đầu ra |
|---:|---|---|
| 0–10 phút | Mục tiêu và phạm vi | Research question thống nhất |
| 10–25 phút | Chia sẻ evidence | Pain point đã xác minh |
| 25–45 phút | Journey mapping | As-is journey |
| 45–60 phút | Nguyên nhân và dependency | Root causes, blockers |
| 60–75 phút | Scoring candidates | Bảng điểm và hard constraints |
| 75–85 phút | Chọn pilot | Journey, persona, scope |
| 85–90 phút | Owner và next step | Decision record |

### 15.1. Quy tắc workshop

- Mỗi pain point phải có evidence hoặc được đánh dấu hypothesis.
- Tách problem statement khỏi solution idea.
- Ghi ý kiến thiểu số và rủi ro chưa giải quyết.
- Dùng silent scoring trước thảo luận để giảm ảnh hưởng người nói lớn.
- Nếu điểm bằng nhau, so sánh dependency, risk và khả năng đo.
- Ghi người ra quyết định và lý do chọn.

### 15.2. Điều phối workshop multi-team

Các team có thể có quy trình, runtime và mức trưởng thành khác nhau. Không lấy workflow của team có nhiều người tham dự nhất làm chuẩn mặc định. Trước khi chốt journey:

- So sánh bước chung với bước chỉ xuất hiện ở một team.
- Ghi ngoại lệ theo loại service, môi trường và policy.
- Tách vấn đề do platform dùng chung khỏi vấn đề thuộc quy trình cục bộ.
- Xác định dependency owner khi một bước cần SCM, IAM, cloud hoặc security team.
- Chọn pilot có tính đại diện nhưng giới hạn đủ nhỏ để đo và hỗ trợ.
- Ghi rõ trường hợp nào chưa được pilot bao phủ và cách xem xét ở vòng tiếp theo.

Nếu các team bất đồng về ưu tiên, quay lại evidence, tần suất, impact và hard constraints. Có thể chọn một journey chung làm nền tảng rồi giữ các bước đặc thù thành extension có owner rõ ràng.

## 16. Mẫu research brief và decision record

~~~yaml
research:
  name: developer-portal-journey-discovery
  objective: Identify the highest-value developer journey to improve
  scope:
    module: DEVOPS_BACKSTAGE
    journeys:
      - service-discovery
      - create-service
      - documentation-and-operations
      - deployment-status
  participants:
    personas:
      - application-developer
      - tech-lead
      - sre
      - platform-engineer
      - security-engineer
  methods:
    - interview
    - contextual-observation
    - survey
    - workflow-artifact-review
  evidence:
    - active-time
    - wait-time
    - failure-rate
    - rework
    - ownership-completeness
  privacy:
    collect_secrets: false
    pseudonymize_feedback: true
    retention_days: 90
decision:
  selected_journey: create-service
  rationale: "Illustrative value and feasibility assessment"
  pilot_owner: platform-team
  success_metrics:
    - first-deploy-lead-time
    - scaffold-success-rate
    - valid-owner-coverage
  hard_constraints:
    - least-privilege
    - approval-policy
    - auditability
~~~

Đây là mẫu tham khảo, không phải schema Backstage bắt buộc. Tổ chức có thể lưu decision record trong hệ thống quản lý công việc hoặc tài liệu platform governance.

## 17. Bài thực hành: khảo sát và chọn một journey cho Backstage portal

### Mục tiêu

- Xác định các persona và stakeholder.
- Thu thập evidence từ interview, survey và workflow observation.
- Vẽ as-is journey và xác định pain point.
- Chấm điểm nhiều journey candidates.
- Chọn pilot phù hợp với capability của Backstage.
- Xác định baseline, success metric và guardrail.

### Điều kiện thực hành

- Nhóm 3–5 người gồm platform engineer và developer đại diện.
- Có ít nhất hai nhóm service khác nhau để so sánh.
- Một mẫu workflow tạo service hoặc xử lý incident gần đây.
- Có thể xem ticket/lead time đã được phép sử dụng.
- Không dùng secret, dữ liệu khách hàng hoặc thông tin cá nhân không cần thiết.
- Có facilitator và người ghi nhận evidence.

### Thực hành A — Chuẩn bị nghiên cứu

1. Chọn 2–3 journey candidates, ví dụ tìm owner, tạo service mới, tìm runbook.
2. Viết research question cho từng journey.
3. Xác định persona, participant criteria và phương pháp.
4. Soạn bộ câu hỏi trung lập.
5. Chốt cách lưu feedback và thời hạn retention.

### Thực hành B — Phỏng vấn và quan sát

1. Phỏng vấn developer về lần gần nhất họ hoàn thành journey.
2. Yêu cầu walkthrough thao tác thực tế hoặc artifact đã được redact.
3. Ghi active time, wait time, tool switching và rework.
4. Ghi pain point bằng câu nói/hành vi có bằng chứng.
5. Đánh dấu giả thuyết chưa được xác minh.
6. Phỏng vấn thêm stakeholder về policy/dependency.

### Thực hành C — Lập journey map

1. Vẽ trigger và outcome.
2. Liệt kê từng user action.
3. Ghi touchpoint, system owner và backend process.
4. Ghi wait time, failure, workaround và emotion.
5. Tách as-is khỏi to-be.
6. Xác định bước Backstage có thể hỗ trợ và bước cần tích hợp khác.

### Thực hành D — Ưu tiên

1. Chọn tiêu chí và trọng số trước khi chấm.
2. Chấm từng journey theo impact, reach, time/cost, alignment, feasibility, evidence và risk.
3. Đánh dấu hard constraints.
4. Lập dependency map.
5. Chọn một pilot journey và ghi lý do.
6. Ghi rõ journey chưa chọn và điều kiện xem xét lại.

### Thực hành E — Định nghĩa pilot

1. Chọn team pilot và owner.
2. Xác định capability Backstage hỗ trợ.
3. Xác định hệ thống phụ thuộc.
4. Định nghĩa success metric và baseline.
5. Định nghĩa security/permission guardrail.
6. Viết failure path, support path và rollback/disable plan.
7. Đặt thời gian review sau pilot.

### Nhật ký nghiên cứu

| Evidence | Nguồn | Quan sát | Mức tin cậy | Hành động |
|---|---|---|---|---|
| Active time | Walkthrough | Ghi số đo thực tế | Cao/trung bình/thấp | Kiểm chứng |
| Wait time | Ticket/workflow | Ghi thời gian chờ | Cao/trung bình/thấp | Tìm dependency |
| Rework | Interview/PR | Ghi bước phải làm lại | Cao/trung bình/thấp | Xác định nguyên nhân |
| Ownership gap | Catalog sample | Ghi entity thiếu/sai owner | Cao/trung bình/thấp | Đánh giá metadata |
| Documentation gap | Search/interview | Ghi nội dung không tìm thấy | Cao/trung bình/thấp | Xem TechDocs |
| Tool switching | Observation | Ghi số công cụ chuyển qua | Cao/trung bình/thấp | Map integration |

Không điền số liệu giả. Ghi nguồn, ngày thu thập và phạm vi mẫu.

## 18. Deliverables và tiêu chí nghiệm thu

| Deliverable | Tiêu chí nghiệm thu |
|---|---|
| Research brief | Có objective, scope, persona, method và decision |
| Interview/survey guide | Câu hỏi trung lập, tập trung hành vi gần đây |
| Evidence log | Có nguồn, timestamp, phạm vi và confidence |
| Persona/JTBD | Dựa trên công việc và bối cảnh có bằng chứng |
| As-is journey map | Có action, touchpoint, wait, pain point và backend dependency |
| Root-cause analysis | Phân biệt symptom, cause và solution |
| Prioritization matrix | Có trọng số, rating, hard constraint và rationale |
| Selected journey | Có persona, trigger, outcome và owner |
| Backstage capability map | Capability gắn với pain point và dependency cụ thể |
| Pilot plan | Có scope, metric, baseline, guardrail và failure path |
| Decision record | Ghi quyết định, người chịu trách nhiệm và lý do |

### 18.1. Điều kiện không được bỏ qua

- Không chọn journey chỉ vì dễ demo hoặc đã có plugin.
- Không dùng survey nhỏ để tuyên bố đại diện toàn tổ chức.
- Không coi feature request là bằng chứng về root cause.
- Không bỏ qua security/IAM approval.
- Không triển khai pilot nếu không đo được baseline hoặc outcome.
- Không coi số lần portal được mở là kết quả cuối cùng.

## 19. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Bắt đầu từ danh sách plugin | Portal nhiều tính năng nhưng không giải quyết bottleneck | Bắt đầu từ job và journey |
| Chỉ phỏng vấn người thích Backstage | Bỏ sót nhóm không dùng portal | Chọn mẫu đa dạng |
| Hỏi “bạn có muốn template không?” | Dẫn dắt câu trả lời về solution | Hỏi lần gần nhất họ tạo service |
| Chỉ đo active time | Bỏ qua approval và wait time | Đo active, wait, rework và recovery |
| Vẽ to-be bỏ qua policy | Pilot không thể triển khai thật | Map approval/security dependency |
| Scoring không có trọng số rõ | Xếp hạng theo cảm tính | Chốt rubric và weights trước |
| Điểm cao lấn át hard risk | Chọn journey chưa đủ an toàn | Áp hard constraints trước scoring |
| Chỉ đo portal adoption | Không biết outcome có tốt hơn không | Đo end-to-end success và lead time |
| Chỉ dùng feedback định tính | Không biết mức độ phổ biến | Kết hợp survey/analytics/ticket |
| Chỉ dùng analytics | Không hiểu nguyên nhân | Kết hợp interview/observation |
| Thu thập PII/secret không cần thiết | Rủi ro privacy và trust | Data minimization, pseudonymization |
| Pilot quá rộng | Khó cô lập nguyên nhân và rollback | Chọn một journey, một nhóm pilot |
| Không ghi decision owner | Không ai chịu trách nhiệm thay đổi ưu tiên | Decision record và accountable owner |

## 20. Câu hỏi tự kiểm tra

1. Vì sao cần khảo sát nhu cầu trước khi chọn plugin hoặc Software Template?
2. Phân biệt user, stakeholder và người phê duyệt.
3. Interview, survey và contextual observation bổ trợ nhau như thế nào?
4. Vì sao câu hỏi “bạn có muốn template không?” dễ dẫn dắt?
5. Job To Be Done khác solution request ra sao?
6. Journey map cần ghi những lane nào?
7. Active time khác wait time và rework như thế nào?
8. Làm thế nào xác minh root cause thay vì dừng ở symptom?
9. Vì sao cần hard constraint trước khi scoring?
10. Trọng số và thang điểm cần được chốt khi nào?
11. Khi nào Software Catalog, Scaffolder và TechDocs phù hợp với pain point?
12. Vì sao Backstage không nên thay thế IAM hoặc CI/CD policy?
13. Metric nào chứng minh journey đã tốt hơn?
14. Làm thế nào bảo vệ privacy của người tham gia research?
15. Những evidence nào cần có trước khi nghiệm thu pilot?

**Gợi ý đối chiếu:** (1) Để giải quyết công việc thực thay vì tối đa hóa số tính năng. (2) User thực hiện công việc; stakeholder ảnh hưởng/quan tâm kết quả; approver chịu trách nhiệm cho quyết định hoặc quyền. (3) Interview giải thích nguyên nhân, survey đo mức phổ biến, observation phát hiện hành vi/workaround. (4) Câu hỏi giả định giải pháp và giới hạn câu trả lời. (5) Job mô tả tiến bộ cần đạt; solution request đã chỉ định cách làm. (6) Trigger, action, touchpoint, information, wait, pain point, backend process, policy và outcome. (7) Active là thao tác; wait là thời gian chờ; rework là làm lại. (8) Dùng Five Whys cùng ticket, workflow, policy và observation. (9) Vì rủi ro/quyền không thể được bù bằng điểm lợi ích cao. (10) Trước khi chấm và xem kết quả. (11) Catalog cho discoverability/ownership, Scaffolder cho tạo service, TechDocs cho tài liệu gắn entity. (12) IAM/CI/CD vẫn chịu trách nhiệm cấp quyền và thực thi policy chuyên biệt. (13) Lead time, success rate, rework, wait time, ownership coverage và support demand. (14) Data minimization, consent, pseudonymization, access control và retention. (15) Research evidence, journey map, scoring, selected pilot, baseline, guardrails và decision record.

---

**Nguyên tắc vận hành:** ưu tiên hành trình dựa trên công việc thật, bằng chứng và tác động đến developer. Bản đồ đầy đủ cả thao tác lẫn thời gian chờ; tách nguyên nhân khỏi giải pháp; áp hard constraints về security và ownership trước khi xếp hạng. Chỉ bắt đầu pilot khi có owner, baseline, outcome metric, dependency map và failure path rõ ràng.
