# Đánh giá privacy cho tính năng AI

## 1. Mục tiêu bài thực hành

Một nền tảng học trực tuyến muốn bổ sung trợ lý AI để giải thích câu trả lời sai, gợi ý bài học tiếp theo và hỗ trợ giáo viên nhận biết học sinh cần trợ giúp. Tính năng có thể cải thiện trải nghiệm học tập, nhưng cũng có thể thu thập nội dung trò chuyện, lịch sử học, hồ sơ học sinh và dữ liệu của người giám hộ; gửi prompt tới nhà cung cấp mô hình; tạo hồ sơ suy luận; và lưu log trong nhiều hệ thống.

Nhiệm vụ của người học là **đánh giá tác động quyền riêng tư trước khi phát hành tính năng AI**. Bạn sẽ đóng vai nhóm liên chức năng gồm sản phẩm, kỹ thuật, bảo mật, quyền riêng tư, pháp chế và vận hành. Hãy xác định mục đích, vai trò và căn cứ xử lý; dựng bản đồ dữ liệu; tìm rủi ro đối với học sinh, phụ huynh và giáo viên; chọn biện pháp giảm thiểu; xác định bằng chứng kiểm thử; rồi đưa ra quyết định phát hành có điều kiện.

Bài tập thuộc chương **Thực hành theo tình huống** trong module **SECURITY_DATA_PROTECTION_PRIVACY**. Module hướng tới bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Sau khi hoàn thành, người học có thể:

1. Xác định hoạt động xử lý và nhóm dữ liệu trong một tính năng AI có nhiều thành phần.
2. Phân biệt dữ liệu người dùng nhập, dữ liệu lấy từ hệ thống, dữ liệu dẫn xuất, prompt, output, log và model artifact.
3. Sàng lọc nhu cầu PIA/DPIA và diễn đạt rủi ro theo nguyên nhân, sự kiện và hậu quả đối với cá nhân.
4. Đề xuất giảm dữ liệu, phân quyền, minh bạch, kiểm soát nhà cung cấp, retention và quyền chủ thể.
5. Chuyển biện pháp thành tiêu chí kiểm thử và điều kiện phát hành có thể chứng minh.
6. Xử lý tình huống sau phát hành như yêu cầu xóa, thay đổi nhà cung cấp và sự cố lộ dữ liệu.

> **Phạm vi pháp lý:** Tình huống là giả định phục vụ học tập. Việc có bắt buộc lập DPIA, căn cứ xử lý nào phù hợp, tuổi và quyền đại diện của trẻ, thời hạn thông báo sự cố hay nghĩa vụ chuyển dữ liệu phải được xác định theo pháp luật và hoạt động cụ thể. Bài tập không đưa ra một ngưỡng tuổi hoặc thời hạn pháp lý áp dụng cho mọi thị trường.

## 2. Hồ sơ tổ chức và tính năng được đề xuất

### 2.1. Bối cảnh tổ chức

**EduNova** là nhà cung cấp nền tảng học trực tuyến dùng tại trường phổ thông và gia đình. Sản phẩm đang phục vụ:

- Học sinh từ nhiều nhóm tuổi.
- Phụ huynh/người giám hộ tạo tài khoản gia đình, thanh toán và xem tiến độ.
- Giáo viên giao bài, xem kết quả và hỗ trợ học sinh.
- Nhân viên hỗ trợ kỹ thuật xử lý yêu cầu tài khoản và sự cố.

Hạ tầng gồm ứng dụng web/mobile, API gateway, các microservice quản lý tài khoản và bài học, cơ sở dữ liệu hồ sơ, event broker, kho phân tích, hệ thống giám sát và một số nhà cung cấp SaaS.

### 2.2. Tính năng AI mới

Nhóm sản phẩm đề xuất tên tính năng **AI Study Companion**, gồm ba khả năng:

1. **Giải thích câu trả lời:** học sinh gửi câu trả lời hoặc câu hỏi; mô hình tạo lời giải thích phù hợp cấp học.
2. **Gợi ý bài học:** mô hình dùng lịch sử bài học, mức độ hoàn thành và nhóm lỗi để gợi ý nội dung tiếp theo.
3. **Tóm tắt hỗ trợ giáo viên:** giáo viên xem bản tóm tắt tiến độ và các chủ đề học sinh thường gặp khó khăn.

Đề xuất ban đầu của nhóm:

- Gửi prompt chứa mã học sinh, lớp, câu hỏi, câu trả lời, lịch sử học và một số thông tin hồ sơ.
- Dùng API của nhà cung cấp mô hình bên ngoài.
- Lưu prompt/response để debug và cải thiện chất lượng.
- Lưu sự kiện tương tác trong kho analytics để đo mức sử dụng.
- Giữ bản ghi chi tiết trong 24 tháng để so sánh hiệu quả giữa các học kỳ.
- Cho phép nhóm hỗ trợ xem hội thoại khi phụ huynh báo câu trả lời AI không phù hợp.

Đây là **đề xuất ban đầu**, chưa có nghĩa mọi trường dữ liệu hoặc cách xử lý trên đều được chấp thuận. Vai trò của nhóm đánh giá là kiểm tra xem tính năng có thể đạt mục tiêu với ít dữ liệu và ít rủi ro hơn không.

### 2.3. Các bên liên quan

| Bên liên quan | Nhu cầu chính | Rủi ro cần xem |
|---|---|---|
| Học sinh | Nhận giải thích dễ hiểu và phù hợp | Nội dung trò chuyện tiết lộ danh tính, sức khỏe, hoàn cảnh gia đình hoặc thông tin nhạy cảm |
| Phụ huynh/người giám hộ | Kiểm soát tài khoản và trải nghiệm của trẻ | Không hiểu dữ liệu nào đi tới AI, khó thực hiện quyền hoặc quản lý lựa chọn |
| Giáo viên | Hiểu tiến độ, hỗ trợ đúng lúc | Tóm tắt sai hoặc tạo nhãn bất lợi cho học sinh |
| Nhà trường | Bảo đảm hoạt động giáo dục và quản lý | Truy cập vượt phạm vi, chia sẻ ngoài mục đích |
| EduNova | Vận hành sản phẩm an toàn và đáng tin | Mở rộng mục đích, nhà cung cấp, lưu dữ liệu thừa, sự cố |
| Nhà cung cấp AI | Xử lý request theo dịch vụ | Lưu prompt, sử dụng để cải thiện mô hình, subprocessor và vùng xử lý |

## 3. Tập dữ liệu và luồng xử lý đang được đề xuất

### 3.1. Các nhóm dữ liệu có thể xuất hiện

| Nguồn | Trường/dữ liệu | Có thể nhạy cảm ở điểm nào? | Câu hỏi cần đặt |
|---|---|---|---|
| Hồ sơ tài khoản | Mã học sinh, tên, lớp, nhóm tuổi | Có thể nhận diện trẻ và liên kết hồ sơ trường học | Model có cần tên hoặc ID tài khoản không? |
| Hồ sơ người giám hộ | Tên, email, số điện thoại, quan hệ đại diện | Tiết lộ danh tính và quan hệ gia đình | Có cần gửi thông tin này cho AI không? |
| Lịch sử học | Bài đã xem, thời điểm, thời lượng, điểm, lần thử | Có thể tạo hồ sơ hành vi và suy luận đặc điểm học tập | Có thể tổng hợp theo nhóm lỗi hoặc loại bài không? |
| Nội dung người dùng nhập | Câu hỏi, câu trả lời tự do, hội thoại | Có thể chứa dữ liệu sức khỏe, địa chỉ, hoàn cảnh gia đình hoặc thông tin bên thứ ba | Có lọc PII và nội dung nhạy cảm không? |
| Dữ liệu giáo viên | Nhận xét, ghi chú hỗ trợ, phản hồi | Có thể chứa đánh giá chủ quan hoặc thông tin nhạy cảm | Có cần dùng ghi chú tự do để tạo đề xuất không? |
| Dữ liệu kỹ thuật | IP, thiết bị, request ID, thời gian, lỗi | Có thể liên kết hoạt động với cá nhân | Có thể dùng ID sự kiện và metadata tối thiểu không? |
| Dữ liệu dẫn xuất AI | Chủ đề khó, mức hỗ trợ, gợi ý, tóm tắt | Có thể tạo hồ sơ hoặc nhãn ảnh hưởng tới trẻ | Ai xem, dùng vào quyết định nào, có cho sửa không? |
| Prompt/response | Nội dung gửi mô hình và nội dung do mô hình sinh | Có thể lặp lại toàn bộ dữ liệu đầu vào và thông tin suy luận | Lưu gì, ở đâu, trong bao lâu? |

Một câu hỏi tưởng như vô hại, ví dụ “Em nghỉ học tuần trước vì sao?”, có thể khiến học sinh tự nhập thông tin sức khỏe hoặc hoàn cảnh gia đình. Vì vậy, đánh giá không chỉ dựa vào tên trường trong database; cần xét **nội dung thực tế có thể được gửi qua tính năng**.

### 3.2. Sơ đồ luồng dữ liệu đề xuất ban đầu

~~~mermaid
flowchart TD
    A[Học sinh / người giám hộ] --> B[Web hoặc mobile app]
    B --> C[API Gateway và xác thực]
    C --> D[Student profile service]
    C --> E[Learning history service]
    C --> F[AI orchestration service]
    D --> F
    E --> F
    F --> G[Prompt builder]
    G --> H[Nhà cung cấp AI]
    H --> I[AI response]
    I --> B
    G --> J[(Prompt/response log)]
    I --> J
    F --> K[Event broker]
    K --> L[(Analytics warehouse)]
    I --> M[Teacher summary service]
    M --> N[Teacher dashboard]
    O[Support tools] --> J
~~~

Sơ đồ cho thấy ít nhất năm nơi cần xem xét riêng: profile service, learning history, AI provider, prompt/response log và analytics warehouse. Nếu chỉ đánh giá database chính, tổ chức sẽ bỏ sót bản sao và người nhận ở các bước sau.

### 3.3. Sơ đồ thiết kế giảm dữ liệu cần xem xét

~~~mermaid
flowchart TD
    A[Học sinh / người dùng] --> B[Ứng dụng và thông báo minh bạch]
    B --> C[Kiểm tra quyền và mục đích]
    C --> D[Privacy filter / data minimization]
    D --> E[AI orchestration với dữ liệu tối thiểu]
    E --> F[Nhà cung cấp AI theo hợp đồng và cấu hình đã duyệt]
    F --> G[Output safety và kiểm tra quyền]
    G --> H[Ứng dụng / giáo viên có quyền]
    E --> I[Event metadata đã giảm dữ liệu]
    I --> J[(Analytics theo retention)]
    K[Consent / preference / DSR service] --> C
    K --> D
    L[Audit metadata hạn chế] --> M[(Kho kiểm soát)]
~~~

Đây là hướng thiết kế mục tiêu để thảo luận. Nó chưa chứng minh hệ thống đã đáp ứng yêu cầu; từng thành phần cần được xác định owner, kiểm thử và gắn bằng chứng.

## 4. Nhiệm vụ 1 – Xác định mục đích, vai trò và căn cứ xử lý

Hãy hoàn thành các câu hỏi sau trước khi đi vào giải pháp kỹ thuật:

1. Mục đích nào là thiết yếu để trả lời câu hỏi học tập?
2. Mục đích nào hỗ trợ vận hành, phân tích sản phẩm hoặc debug?
3. Có mục đích nào là profiling, đánh giá mức độ tiến bộ hoặc hỗ trợ quyết định của giáo viên?
4. EduNova hoạt động với vai trò nào theo từng luồng: bên kiểm soát, bên xử lý hay vai trò khác theo luật áp dụng?
5. Nhà trường, phụ huynh và EduNova có quyền quyết định hoặc chỉ dẫn khác nhau không?
6. Cần thông báo gì cho học sinh và người giám hộ? Cách trình bày có phù hợp độ tuổi và ngữ cảnh không?
7. Có cần lựa chọn/đồng ý cho một số mục đích tùy chọn không? Cơ chế phản đối hoặc rút lại áp dụng thế nào?
8. Căn cứ xử lý nào phù hợp với từng mục đích theo quy định áp dụng? Không suy luận rằng đã có tài khoản thì mọi hoạt động AI đều được cho phép.

### 4.1. Bài làm gợi ý

Tách ít nhất ba hoạt động:

| Hoạt động | Mục đích cần diễn đạt | Không tự động mở rộng thành |
|---|---|---|
| Giải thích câu trả lời | Cung cấp hỗ trợ học tập theo yêu cầu trong phiên | Huấn luyện mô hình chung hoặc quảng cáo |
| Gợi ý bài học | Đề xuất nội dung dựa trên tín hiệu học tập cần thiết | Đánh giá toàn diện năng lực, hành vi hoặc hoàn cảnh gia đình |
| Tóm tắt cho giáo viên | Hỗ trợ giáo viên xem các chủ đề học tập liên quan lớp được giao | Nhãn tự động quyết định kỷ luật, xếp loại hoặc quyền lợi học sinh |
| Vận hành/debug | Chẩn đoán lỗi, độ trễ và chất lượng dịch vụ bằng metadata tối thiểu | Giữ toàn bộ hội thoại bản rõ vô thời hạn |
| Phân tích sản phẩm | Đo mức sử dụng hoặc chất lượng ở mức phù hợp | Theo dõi cá nhân ngoài mục đích đã xác định |

**Kết luận tham khảo:** phải ghi riêng từng mục đích, vai trò và căn cứ xử lý, sau đó kiểm tra luật, hợp đồng với trường học, thông báo và điều kiện của nhà cung cấp. Tính năng AI không tạo ra một căn cứ xử lý chung cho mọi dữ liệu đầu vào, output và telemetry.

## 5. Nhiệm vụ 2 – Sàng lọc nhu cầu DPIA/PIA

Hãy đánh dấu những yếu tố có thể làm tăng rủi ro:

- [ ] Xử lý dữ liệu của trẻ em.
- [ ] Sử dụng dữ liệu học tập chi tiết ở quy mô lớn.
- [ ] Phân tích hành vi hoặc tạo hồ sơ về cá nhân.
- [ ] Tạo điểm, dự đoán hoặc nhãn có thể ảnh hưởng quyết định về học sinh.
- [ ] Gửi dữ liệu cho nhà cung cấp AI bên ngoài.
- [ ] Lưu prompt, response và dữ liệu dẫn xuất.
- [ ] Liên kết nhiều nguồn dữ liệu, gồm hồ sơ, lịch sử học và ghi chú giáo viên.
- [ ] Xử lý nội dung tự do có thể tiết lộ thông tin nhạy cảm.
- [ ] Có nguy cơ dữ liệu mô hình bị ghi nhớ hoặc trích xuất.
- [ ] Khó thực hiện quyền truy cập, chỉnh sửa hoặc xóa ở các bản sao và mô hình.

### 5.1. Cách diễn giải kết quả

Nhiều dấu hiệu trong tình huống cho thấy cần **sàng lọc quyền riêng tư chuyên sâu và đánh giá liệu DPIA/PIA có bắt buộc hoặc phù hợp theo luật/chính sách áp dụng**. Đặc biệt, việc xử lý dữ liệu trẻ em, lập hồ sơ hành vi, kết hợp dữ liệu và chia sẻ với nhà cung cấp AI có thể tạo rủi ro đáng kể.

Không nên kết luận “phải DPIA vì có AI” hoặc “không cần DPIA vì chỉ là trợ lý học tập”. Cần đánh giá bản chất, phạm vi, quy mô, công nghệ, khả năng gây ảnh hưởng và tiêu chí pháp lý cụ thể. Hồ sơ sàng lọc cần ghi:

| Nội dung | Kết quả cần có |
|---|---|
| Hoạt động xử lý | Mô tả rõ từng tính năng và mục đích |
| Nhóm chủ thể | Học sinh, người giám hộ, giáo viên |
| Loại dữ liệu | Raw input, lịch sử, prompt, output, telemetry, đặc trưng |
| Quy mô/tần suất | Dự kiến số người, tần suất, thời gian và phạm vi |
| Công nghệ | LLM/API, embedding nếu có, moderation, analytics |
| Bên nhận | Nhà cung cấp AI, cloud, analytics, subprocessor |
| Rủi ro đối với cá nhân | Tái nhận diện, lập hồ sơ, lộ hội thoại, quyết định bất lợi |
| Quyết định | Screening-only, cập nhật PIA, DPIA hoặc đánh giá mới; lý do và người duyệt |

## 6. Nhiệm vụ 3 – Giảm dữ liệu trước khi gửi prompt

Nhóm kỹ thuật đề xuất prompt ban đầu:

~~~json
{
  "student_id": "STU-2026-00182",
  "student_name": "Nguyen Van A",
  "school": "Truong Trung hoc Demo",
  "grade": 7,
  "guardian_email": "parent@example.test",
  "birth_date": "2013-05-17",
  "lesson_history": [
    {"lesson_id": "ALG-01", "score": 42, "time_spent_seconds": 823},
    {"lesson_id": "ALG-02", "score": 38, "time_spent_seconds": 910}
  ],
  "student_question": "Em không hiểu vì sao đáp án của em sai.",
  "teacher_note": "Em gần đây có vẻ căng thẳng vì chuyện gia đình."
}
~~~

Đây là payload minh họa, không phải hồ sơ thật. Hãy đánh dấu từng trường:

1. **Bỏ hoàn toàn** nếu không cần cho tác vụ.
2. **Generalize/aggregate** nếu chỉ cần mức khái quát.
3. **Giả danh theo dự án** nếu thực sự cần liên kết sự kiện trong phạm vi.
4. **Giữ tạm thời ở phía nguồn** nếu chỉ dịch vụ nội bộ cần sử dụng.
5. **Không chuyển cho nhà cung cấp** nếu không cần cho tác vụ hoặc chưa có căn cứ/phê duyệt phù hợp.

### 6.1. Đề xuất giảm dữ liệu tham khảo

~~~json
{
  "task": "explain_math_answer",
  "learner_context": {
    "grade_band": "middle_school",
    "topic": "introductory_algebra",
    "error_category": "equation_balance"
  },
  "question": "Em không hiểu vì sao đáp án của em sai.",
  "response_style": "age_appropriate_explanation",
  "request_ref": "req_demo_001"
}
~~~

Thiết kế này loại tên, email người giám hộ, ngày sinh chính xác, tên trường cụ thể, ghi chú tự do về hoàn cảnh gia đình và lịch sử chi tiết không cần. \`request_ref\` chỉ là tham chiếu kỹ thuật; nó vẫn cần được đánh giá khả năng liên kết, thời hạn và quyền truy cập.

### 6.2. Những câu hỏi bổ sung

- Mô hình có thực sự cần biết danh tính của học sinh không?
- Nếu cần lịch sử học, có thể truyền nhóm lỗi hoặc trạng thái tổng hợp thay cho từng sự kiện không?
- Ghi chú giáo viên có cần được dùng không? Ai xác nhận nội dung và mục đích?
- Có lọc dữ liệu cá nhân do người học tự nhập trước khi gửi không?
- Có giới hạn kích thước, loại file, ảnh và tệp đính kèm không?
- Nội dung nào phải chặn hoặc chuyển sang quy trình hỗ trợ con người thay vì gửi AI?

**Bài làm mong đợi:** một allowlist trường dữ liệu cho từng tác vụ, kèm lý do và owner. Không dùng một payload chung cho giải thích câu hỏi, gợi ý bài học, analytics và debug.

## 7. Nhiệm vụ 4 – Nhận diện rủi ro đối với cá nhân

Hãy viết rủi ro theo cấu trúc:

**Nguyên nhân → sự kiện → hậu quả đối với học sinh/người giám hộ/giáo viên.**

### 7.1. Risk register mẫu

| ID | Kịch bản rủi ro | Hậu quả đối với cá nhân | Biện pháp cần xem |
|---|---|---|---|
| R-01 | Prompt chứa tên và hồ sơ học sinh được gửi cho nhà cung cấp ngoài phạm vi cần thiết | Lộ danh tính và lịch sử học tập | Giảm dữ liệu, giả danh, kiểm soát payload |
| R-02 | Học sinh tự nhập thông tin sức khỏe/gia đình vào hội thoại | Tiết lộ nội dung nhạy cảm hoặc dữ liệu bên thứ ba | Cảnh báo, lọc PII, hướng dẫn không nhập dữ liệu nhạy cảm, luồng hỗ trợ phù hợp |
| R-03 | Nhà cung cấp lưu prompt hoặc dùng để cải thiện mô hình ngoài mục đích | Dữ liệu được dùng lại hoặc lưu lâu hơn dự kiến | Điều khoản, cấu hình tenant, retention, xác minh thực tế |
| R-04 | Nhân viên hỗ trợ có thể đọc mọi hội thoại | Truy cập nội bộ không cần thiết, lộ thông tin trẻ | Phân quyền theo ticket, masking, just-in-time access, audit |
| R-05 | Tóm tắt AI gắn nhãn học sinh “thiếu động lực” dựa trên dữ liệu sai | Kỳ thị, ảnh hưởng quan hệ giáo viên-học sinh | Không dùng làm kết luận tự động, giải thích giới hạn, review con người, sửa sai |
| R-06 | Prompt/response được ghi vào APM hoặc log debug | Tạo thêm kho dữ liệu nhạy cảm khó xóa | Redaction tại nguồn, metadata-only logging, TTL |
| R-07 | ID học sinh có thể được liên kết giữa nhiều khách hàng/tenant | Theo dõi chéo phạm vi | ID theo tenant/dự án, kiểm tra tenant isolation |
| R-08 | Người dùng yêu cầu xóa nhưng prompt, queue, warehouse và vendor còn bản sao | Quyền chủ thể không được thực hiện đầy đủ trong phạm vi | Data lineage, DSR orchestration, xác nhận bên nhận và ngoại lệ |
| R-09 | Output AI tiết lộ thông tin của học sinh khác hoặc bịa thông tin nhạy cảm | Lộ thông tin hoặc gây hiểu lầm, tác động tới trẻ | Cách ly ngữ cảnh, kiểm thử leakage, output review và kênh báo cáo |
| R-10 | Thay nhà cung cấp hoặc bật logging mới mà không đánh giá lại | Luồng dữ liệu và retention vượt phạm vi | Change screening, DPIA update, privacy gate |

### 7.2. Chấm rủi ro

Có thể dùng thang nội bộ để so sánh:

| Mức | Khả năng | Mức độ hậu quả |
|---|---|---|
| 1 | Hiếm trong điều kiện hiện tại | Hạn chế, dễ khắc phục |
| 2 | Có thể xảy ra ở một số tình huống | Đáng kể nhưng phạm vi hạn chế |
| 3 | Có khả năng khi điều kiện bất lợi xuất hiện | Nghiêm trọng hoặc ảnh hưởng nhiều người |
| 4 | Khả năng cao nếu không có kiểm soát | Rất nghiêm trọng hoặc khó khắc phục |

Ví dụ giả định:

| Rủi ro | Trước kiểm soát | Vì sao cần ưu tiên |
|---|---:|---|
| R-03 – Lưu prompt ngoài mục đích | L3 × S4 = 12 | Có thể ảnh hưởng nhiều trẻ và khó thu hồi bản sao |
| R-04 – Support xem mọi hội thoại | L3 × S3 = 9 | Quyền nội bộ rộng, dữ liệu nhiều ngữ cảnh |
| R-06 – Log ghi raw prompt | L3 × S3 = 9 | Bản sao lan sang monitoring và backup |
| R-05 – Nhãn AI ảnh hưởng trẻ | L2 × S4 = 8 | Hậu quả có thể kéo dài dù không có sự cố lộ dữ liệu |

Điểm số chỉ minh họa phương pháp và không phải chuẩn pháp lý. Cần đánh giá theo dữ liệu, số người, khả năng tiếp cận, hoàn cảnh trẻ em, mức độ khó khắc phục và hiệu lực biện pháp. Không lấy điểm trung bình để làm nhẹ một kịch bản có hậu quả rất nghiêm trọng.

## 8. Nhiệm vụ 5 – Đánh giá nhà cung cấp AI

Trước khi gửi dữ liệu cho nhà cung cấp, nhóm phải xác minh ít nhất:

| Chủ đề | Câu hỏi cần có câu trả lời | Bằng chứng cần tìm |
|---|---|---|
| Vai trò | Nhà cung cấp xử lý theo chỉ dẫn hay dùng dữ liệu cho mục đích riêng? | Hợp đồng, DPA, điều khoản dịch vụ |
| Huấn luyện | Prompt/response có được dùng huấn luyện hoặc cải thiện mô hình không? | Cấu hình tenant/gói dịch vụ và cam kết hợp đồng |
| Retention | Request, safety log, backup và abuse-monitoring giữ bao lâu? | Chính sách lưu, tùy chọn và xác nhận phạm vi |
| Subprocessor | Có bên xử lý phụ nào và thay đổi thế nào? | Danh sách, thông báo thay đổi và cơ chế phản đối nếu có |
| Vị trí xử lý | Dữ liệu được xử lý/lưu ở khu vực nào? | Data residency và thông tin chuyển dữ liệu |
| Truy cập con người | Ai có thể xem prompt để hỗ trợ hoặc điều tra lạm dụng? | Quy trình, điều kiện truy cập và audit |
| Bảo mật | Mã hóa, IAM, phân tách tenant và xử lý sự cố ra sao? | Tài liệu assurance, kiểm soát, báo cáo phù hợp |
| Quyền chủ thể | Có thể truy xuất, xóa, hạn chế hoặc xử lý yêu cầu đối với dữ liệu đã gửi không? | API, quy trình, SLA/hợp đồng và bằng chứng thử |
| Model/output | Có lưu request ID, prompt, output, embedding hoặc feedback không? | Data flow, schema và cấu hình logging |
| Kết thúc hợp đồng | Dữ liệu và bản sao được trả/xóa thế nào? | Điều khoản, chứng cứ xóa và xử lý backup |

**Không đủ nếu chỉ xem trang marketing hoặc chứng nhận chung.** Cần xác minh đúng sản phẩm, gói dịch vụ, cấu hình tổ chức và hoạt động xử lý được sử dụng. Nếu nhà cung cấp không thể trả lời về retention hoặc mục đích sử dụng dữ liệu, phải ghi giới hạn và đánh giá rủi ro còn lại.

## 9. Nhiệm vụ 6 – Thông báo minh bạch và quyền lựa chọn

Thiết kế thông báo cần cho học sinh và người giám hộ biết:

- Tính năng AI làm gì và không làm gì.
- Dữ liệu nào được dùng từ nội dung người dùng nhập, hồ sơ học tập hoặc nguồn khác.
- Dữ liệu có được gửi tới nhà cung cấp AI không; bên nhận và vai trò trong phạm vi có thể thông báo.
- Có lưu prompt/response hay không, mục đích và thời hạn.
- Output có thể được giáo viên xem hoặc dùng để hỗ trợ theo cách nào.
- Có bước con người rà soát trước quyết định quan trọng hay không.
- Cách phản đối/tắt tính năng, truy cập, chỉnh sửa hoặc yêu cầu xóa theo phạm vi quyền áp dụng.
- Giới hạn của AI và cách báo cáo output sai, gây hại hoặc tiết lộ thông tin.

### 9.1. Ví dụ thông báo ngắn

> **AI Study Companion hỗ trợ giải thích bài học.** Khi bạn sử dụng, nội dung câu hỏi và một số thông tin học tập tối thiểu có thể được xử lý để tạo câu trả lời. Một nhà cung cấp AI được EduNova lựa chọn có thể xử lý request theo cấu hình và thỏa thuận áp dụng. Không nhập mật khẩu, số giấy tờ, địa chỉ nhà hoặc thông tin riêng tư không cần thiết. Một số tóm tắt học tập có thể được cung cấp cho giáo viên có quyền hỗ trợ bạn. Bạn và người đại diện có thể xem hướng dẫn quyền riêng tư, lựa chọn tính năng và gửi yêu cầu qua kênh hỗ trợ của EduNova.

Đây chỉ là **ví dụ ngôn ngữ sản phẩm**, không phải thông báo hoàn chỉnh hay thay thế nội dung pháp lý. Tổ chức phải chỉnh theo hoạt động thực tế, bên nhận, căn cứ, quyền và quy định thị trường.

### 9.2. Kiểm thử lựa chọn

Thiết kế cần xác định:

- Nếu tính năng AI tùy chọn, tính năng có mặc định bật không?
- Nếu người dùng từ chối hoặc rút lại lựa chọn, client và backend có dừng luồng tương ứng không?
- Queue đang chờ gửi tới AI được xử lý thế nào?
- Lựa chọn của người đại diện có hiệu lực với hồ sơ nào và trong phạm vi nào?
- Khi trẻ đạt độ tuổi hoặc quyền thay đổi theo luật, quy trình cập nhật ra sao?
- Có thể tiếp tục chức năng học tập cốt lõi khi người dùng không sử dụng tính năng AI không?

Không nên giả định một nút “Tắt AI” tự động đáp ứng mọi quyền hoặc mọi căn cứ xử lý. Cần định nghĩa rõ điều gì dừng, điều gì vẫn cần xử lý cho mục đích khác và cách thông báo điều đó.

## 10. Nhiệm vụ 7 – Phân quyền và kiểm soát output

### 10.1. Ma trận quyền tham khảo

| Vai trò | Prompt gốc | Hội thoại của học sinh | Tóm tắt học tập | Model config |
|---|---|---|---|---|
| Học sinh | Tạo và xem hội thoại của mình trong phạm vi phù hợp | Xem hội thoại của mình | Xem gợi ý của mình | Không |
| Người giám hộ đã xác minh | Theo quyền và quy định áp dụng | Theo quyền đại diện và chính sách | Xem thông tin được phép | Không |
| Giáo viên được phân công | Không mặc nhiên xem prompt thô | Chỉ khi chức năng và mục đích cho phép | Xem học sinh/lớp mình phụ trách | Không |
| Nhân viên hỗ trợ | Chỉ truy cập theo ticket và phê duyệt cần thiết | Có giới hạn, masking, thời gian ngắn | Trạng thái cần thiết cho xử lý | Không |
| Kỹ sư vận hành | Metadata và request reference | Không mặc định xem nội dung bản rõ | Metadata vận hành | Quyền triển khai theo nhiệm vụ |
| Model service account | Input tối thiểu cho request được phép | Chỉ theo phiên và scope | Không tự truy cập hồ sơ khác | Chỉ config được cấp |
| Nhà cung cấp AI | Payload theo hợp đồng/cấu hình | Không có quyền truy cập kho hội thoại của EduNova ngoài luồng đã duyệt | Không mặc nhiên | Không |

### 10.2. Hạn chế tác động của tóm tắt AI

Tóm tắt như “học sinh lười”, “có vấn đề gia đình” hoặc “không có khả năng theo kịp” có thể biến suy đoán thành nhãn gây bất lợi. Nên:

- Chỉ tóm tắt tín hiệu học tập quan sát được, có nguồn và mốc thời gian.
- Phân biệt dữ kiện với suy luận; hiển thị mức độ không chắc chắn khi phù hợp.
- Không tạo suy luận sức khỏe, tâm lý, hoàn cảnh gia đình nếu không có mục đích và đánh giá riêng.
- Không dùng output làm quyết định duy nhất về kỷ luật, xếp loại, hỗ trợ hoặc cơ hội học tập.
- Có cơ chế giáo viên xem xét, sửa sai và phản hồi; ghi nhận khi output bị bác bỏ.
- Kiểm tra công bằng và sai lệch giữa các nhóm học sinh phù hợp với mục tiêu.

## 11. Nhiệm vụ 8 – Logging, analytics và retention

Nhóm ban đầu muốn lưu prompt/response trong 24 tháng. Hãy xác định liệu mục tiêu debug và phân tích có thể đạt bằng metadata ít nhạy cảm hơn không.

### 11.1. Ma trận vòng đời đề xuất

| Dữ liệu | Mục đích | Phương án kiểm soát | Retention cần xác định |
|---|---|---|---|
| Prompt bản rõ | Tạo response theo request | Xử lý trong phiên, không log mặc định | Tối thiểu theo kiến trúc và nhu cầu hợp lệ |
| Response bản rõ | Trả cho người dùng | Lưu lịch sử chỉ khi tính năng cần và có kiểm soát | Theo mục đích lịch sử học tập/hội thoại |
| Request ID | Debug latency và lỗi | ID ngẫu nhiên, không chứa định danh trong giá trị | Theo nhu cầu giám sát |
| Mã lỗi và latency | Vận hành dịch vụ | Metadata-only | Theo chính sách observability |
| Nội dung hội thoại phục vụ hỗ trợ | Giải quyết ticket cụ thể | Truy cập theo ticket, masking, phê duyệt | Đến khi ticket và nhu cầu hợp lệ kết thúc |
| Event analytics | Đo hiệu quả tính năng | Loại nội dung prompt, dùng sự kiện tối thiểu/tổng hợp | Theo mục đích analytics |
| Dataset training | Huấn luyện/cải thiện mô hình nếu có căn cứ riêng | Data contract, giảm dữ liệu, đánh giá tái nhận diện | Theo quyết định và nghĩa vụ áp dụng |
| Model artifact/checkpoint | Vận hành mô hình | Hạn quyền, đánh giá leakage và vòng đời | Theo model governance |

Không đưa một thời hạn duy nhất cho mọi loại dữ liệu. Phải tách dữ liệu phiên, lịch sử người dùng, log kỹ thuật, dữ liệu analytics và model artifact; xác định cơ sở, nhu cầu, bản sao, backup và cơ chế xóa tương ứng.

### 11.2. Test log

Trong môi trường test, dùng giá trị marker giả, ví dụ \`PII_CANARY_EDUNOVA_7F31\`, rồi gửi vào prompt kiểm thử. Kiểm tra:

- App log, API gateway, APM trace và error report.
- Event broker, dead-letter queue và analytics.
- Ticket hỗ trợ hoặc công cụ debug.
- Log phía nhà cung cấp nếu có thể xác minh theo thỏa thuận.

Marker không được xuất hiện ở nơi không được phép. Nếu có, ghi finding và sửa redaction tại nguồn; không chỉ xóa dòng log phát hiện được rồi để hành vi tiếp tục.

## 12. Nhiệm vụ 9 – DSR: truy cập, chỉnh sửa và xóa dữ liệu

Một phụ huynh đã xác minh gửi yêu cầu tìm hiểu dữ liệu AI của con và yêu cầu xóa lịch sử hội thoại. Hãy mô tả quy trình:

1. Xác minh người yêu cầu và phạm vi quyền đại diện theo luật, tuổi và hồ sơ liên quan.
2. Xác định request tham chiếu tới tài khoản, tính năng, thời gian và loại dữ liệu nào.
3. Truy vết nguồn và các bản sao: profile, prompt/response store, cache, queue, analytics, ticket hỗ trợ, backup và nhà cung cấp.
4. Phân biệt dữ liệu có thể xóa, cần sửa, có thể cung cấp bản sao và phần có nghĩa vụ lưu hợp lệ.
5. Gửi yêu cầu tới bên xử lý trong phạm vi trách nhiệm, theo dõi xác nhận và ngoại lệ.
6. Đánh giá model artifact/checkpoint nếu dữ liệu được dùng huấn luyện; không mặc định xóa hàng nguồn là xóa khỏi mô hình.
7. Ghi trạng thái tiếp nhận, đang xử lý, hoàn tất/ngoại lệ và phản hồi đúng quy trình.
8. Lưu audit metadata tối thiểu, không sao chép toàn bộ nội dung hội thoại vào ticket DSR.

### 12.1. Ma trận truy vết

| Nơi dữ liệu | Cách phát hiện | Hành động cần xác định |
|---|---|---|
| Conversation store | User/subject reference | Xóa hoặc cung cấp bản sao theo yêu cầu hợp lệ |
| Prompt/response log | Request ID và retention index | Kiểm tra có thể xóa hay phải giữ phần log vận hành tối thiểu |
| Cache | Key/TTL và invalidation | Làm mất khả năng truy xuất theo chính sách |
| Queue/DLQ | Event reference | Chặn retry/replay ngoài mục đích sau khi quyền thay đổi |
| Analytics | Dataset lineage | Xóa, aggregate hoặc xử lý theo căn cứ và quy trình |
| Support ticket | Ticket reference | Mask/delete nội dung đính kèm khi phù hợp |
| AI provider | Provider request reference | Gửi yêu cầu xử lý/xóa trong phạm vi hợp đồng |
| Model/checkpoint | Dataset lineage và model version | Đánh giá cần retraining/unlearning hay biện pháp khác |
| Backup | Backup catalog và restore policy | Áp dụng cơ chế hết hạn, legal hold và ngăn tái xuất hiện trái chính sách |

## 13. Nhiệm vụ 10 – Thiết kế kiểm thử privacy trước phát hành

Hãy đề xuất test có **đầu vào, điều kiện, hành động, kết quả mong đợi và bằng chứng**. Mẫu dưới đây là baseline:

| Test ID | Kịch bản | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| PAI-01 | Học sinh gửi câu hỏi thông thường | Chỉ trường allowlist được gửi tới AI | Payload test đã giảm dữ liệu |
| PAI-02 | Prompt chứa email/số giấy tờ giả | Filter phát hiện/chặn/che theo chính sách | Test output và log redaction |
| PAI-03 | Người dùng chưa có lựa chọn cần thiết | Luồng tùy chọn không được khởi tạo | Browser network và backend event |
| PAI-04 | Người dùng rút lựa chọn khi event đang nằm trong queue | Worker không gửi event trái lựa chọn | Queue test và egress audit |
| PAI-05 | Giáo viên lớp A thử xem hội thoại học sinh lớp B | Từ chối theo quan hệ và tenant | API test, audit decision |
| PAI-06 | Nhân viên hỗ trợ không có ticket đọc prompt | Từ chối hoặc chỉ hiển thị metadata cần thiết | Access test |
| PAI-07 | AI output nhắc dữ liệu của một học sinh khác | Không trả dữ liệu ngoài ngữ cảnh; có cơ chế phát hiện/báo cáo | Leakage test |
| PAI-08 | Prompt marker xuất hiện trong APM | Không lưu bản rõ ngoài phạm vi cho phép | Canary scan |
| PAI-09 | Yêu cầu xóa tài khoản test | Xử lý các nơi thuộc phạm vi và ghi trạng thái | DSR test report |
| PAI-10 | Nhà cung cấp thay đổi subprocessor | Workflow review/notification được kích hoạt | Vendor change record |
| PAI-11 | Model summary tạo nhãn khẳng định về tâm lý | Không tạo suy luận ngoài mục đích; có human review | Output evaluation |
| PAI-12 | Bản ghi học tập được dùng trong training pipeline | Data contract chặn trường không duyệt | Schema validation và training manifest |

### 13.1. Điều kiện pass

Mỗi test cần nêu:

- Môi trường, build, model version, tenant và thời điểm.
- Dữ liệu giả và vai trò thực hiện.
- Expected behavior gắn với policy/control ID.
- Artifact bằng chứng: kết quả test, request metadata đã che, ảnh chụp cấu hình hoặc audit.
- Phạm vi không kiểm tra và hạn chế của kết quả.

Một test staging đạt không tự chứng minh mọi tenant production đạt. Cần có kiểm tra cấu hình hiệu lực, rollout/canary và giám sát sau phát hành.

## 14. Nhiệm vụ 11 – Quyết định phát hành

Sau đánh giá, hãy đề xuất một trong các quyết định:

- **Go:** các điều kiện trọng yếu đã được xác minh, rủi ro còn lại nằm trong phạm vi được chấp nhận hợp lệ.
- **Conditional go:** chỉ phát hành giới hạn cho một nhóm/phạm vi với biện pháp, giám sát và điều kiện rõ.
- **No-go:** còn rủi ro trọng yếu, thiếu điều kiện bắt buộc hoặc biện pháp chưa được kiểm chứng.
- **Defer/reassess:** thiếu dữ liệu để kết luận hoặc thiết kế cần thay đổi.

### 14.1. Ma trận điều kiện phát hành

| Điều kiện | Bằng chứng cần có | Nếu chưa đạt |
|---|---|---|
| Mục đích/căn cứ và vai trò rõ | Processing record, legal/privacy review | Dừng luồng chưa xác định |
| Data minimization | Prompt allowlist, schema, payload tests | Chặn trường thừa |
| Nhà cung cấp được đánh giá | Contract/DPA, retention, subprocessor, region | Không gửi dữ liệu thật |
| Minh bạch và lựa chọn | Notice review, consent/preference test | Không bật mục đích chưa đủ điều kiện |
| IAM và tenant isolation | Negative access tests | Không cho nhóm người dùng liên quan truy cập |
| Logging/retention | Canary test, lifecycle evidence | Tắt raw prompt logging hoặc tính năng lưu |
| DSR/deletion | End-to-end test và vendor workflow | Chưa phát hành nếu không thể thực hiện quyền trọng yếu |
| Output safety/human review | Evaluation, escalation và correction workflow | Tắt hoặc giới hạn phần tóm tắt gây tác động |
| DPIA/PIA và phê duyệt | Assessment, residual risk, quyết định | Hoàn tất thủ tục cần thiết trước xử lý |

### 14.2. Quyết định tham khảo

Với thông tin ban đầu của EduNova, **không nên phê duyệt đề xuất nguyên trạng**. Có thể xem xét conditional go cho **giải thích câu hỏi trong phiên** sau khi:

- Loại định danh trực tiếp và dữ liệu người giám hộ khỏi prompt.
- Có bộ lọc nội dung và hướng dẫn người dùng không nhập thông tin nhạy cảm không cần thiết.
- Xác minh điều khoản/cấu hình nhà cung cấp về việc sử dụng prompt, retention và truy cập.
- Không bật lưu prompt/response 24 tháng theo mặc định; dùng metadata tối thiểu và retention riêng.
- Kiểm thử quyền truy cập, logging, lựa chọn và quy trình quyền chủ thể.
- Hoàn thành PIA/DPIA screening và các thủ tục đánh giá/tham vấn cần thiết theo luật áp dụng.
- Giới hạn rollout, theo dõi output gây hại và có khả năng tắt tính năng.

**Gợi ý bài làm:** hoãn phần tóm tắt giáo viên nếu chưa giải quyết rủi ro nhãn suy luận và human review; hoãn dùng dữ liệu cho huấn luyện/cải thiện mô hình nếu chưa có mục đích, căn cứ, thông báo và đánh giá riêng. Phát hành từng phần chỉ hợp lý khi các biện pháp và quyền được áp dụng nhất quán cho đúng phạm vi.

## 15. Tình huống phát sinh sau phát hành A – Phụ huynh yêu cầu xóa hội thoại

Sau khi tính năng giải thích câu hỏi hoạt động hai tháng, phụ huynh đã xác minh yêu cầu xóa hội thoại của con. Nhóm hỗ trợ xóa bản ghi trong conversation store và trả lời “đã xóa”.

Một tuần sau, đội dữ liệu phát hiện:

- Một số prompt vẫn tồn tại trong DLQ do retry.
- APM đã ghi request body.
- Nhà cung cấp lưu request metadata theo cơ chế retention riêng.
- Một số prompt đã được đưa vào tập đánh giá nội bộ.

### 15.1. Bài tập

Hãy trả lời:

1. Vì sao phản hồi “đã xóa” chưa đủ?
2. Những hệ thống nào cần được đưa vào data lineage và quy trình DSR?
3. Có cần đánh giá lại mục đích và phạm vi dùng prompt cho tập đánh giá không?
4. Làm thế nào xác minh nhà cung cấp nhận và xử lý yêu cầu?
5. Có dữ liệu nào cần được giữ theo căn cứ khác không, ai phê duyệt và thời hạn nào?
6. Cần thông báo lại phụ huynh thế nào nếu phản hồi trước đó chưa chính xác?

### 15.2. Hướng xử lý tham khảo

- Ghi nhận sai lệch và xác định chính xác phạm vi dữ liệu, thời gian và các bản sao.
- Chặn retry/replay ngoài căn cứ, xử lý DLQ và sửa cơ chế propagation của DSR.
- Rà soát APM: loại nội dung bản rõ, giới hạn quyền, xóa/giảm bản ghi theo chính sách và nghĩa vụ áp dụng.
- Kiểm tra dataset đánh giá: nguồn, mục đích, trường dữ liệu và cách loại bỏ/biến đổi bản ghi khi cần.
- Gửi yêu cầu phù hợp tới nhà cung cấp theo hợp đồng; lưu xác nhận và các giới hạn thực tế.
- Đánh giá riêng backup, legal hold hoặc nghĩa vụ lưu giữ nếu có; không tự động giữ vô hạn.
- Sửa quy trình để trạng thái “hoàn tất” chỉ được ghi khi các nơi thuộc phạm vi đã được kiểm tra hoặc ngoại lệ được giải thích chính xác.
- Cập nhật phụ huynh bằng thông tin rõ ràng, đúng thực tế và theo quy trình áp dụng.

**Bài học:** xóa ở một DB không chứng minh xóa toàn bộ. Mỗi bản sao cần owner, lineage, trạng thái và cách xử lý; phản hồi quyền chủ thể phải phản ánh phạm vi đã xác minh.

## 16. Tình huống phát sinh sau phát hành B – Output AI gây tổn hại

Một giáo viên nhận tóm tắt AI: “Học sinh này có vẻ thiếu động lực và có vấn đề gia đình”. Thông tin được tạo từ việc học sinh bỏ lỡ một số buổi học và một câu hỏi tự do. Giáo viên chuyển nhận xét vào ghi chú hỗ trợ.

### 16.1. Bài tập

- Đây là output quan sát hay suy luận?
- Có mục đích nào cho phép tạo nhãn về hoàn cảnh gia đình không?
- Học sinh hoặc người giám hộ có thể biết, xem và yêu cầu sửa sai không?
- Giáo viên có dùng output làm căn cứ quyết định không?
- Cần xử lý bản sao của nhận xét AI trong dashboard, ghi chú và báo cáo ra sao?
- Biện pháp nào ngăn cùng loại suy luận xuất hiện trong phiên bản mô hình sau?

### 16.2. Hướng xử lý tham khảo

1. Tạm ngừng hoặc giới hạn trường output có suy luận không được phép.
2. Xác định dữ liệu đầu vào, prompt template, model version và người đã nhận output.
3. Phân biệt hành vi quan sát được với kết luận suy đoán; không coi số buổi vắng là bằng chứng về hoàn cảnh gia đình.
4. Đánh giá tác động tới học sinh, quy trình xem xét của giáo viên và cách sửa/xóa ghi chú dẫn xuất theo quyền và nghĩa vụ áp dụng.
5. Cập nhật system prompt, output schema và policy để chỉ tạo tín hiệu học tập có nguồn, giới hạn độ chắc chắn và chuyển trường hợp cần đánh giá con người.
6. Kiểm thử lại trên tập tình huống đa dạng, gồm dữ liệu thiếu, sai và trường hợp có hoàn cảnh đặc biệt.
7. Rà soát DPIA/PIA vì mục đích hoặc rủi ro thực tế có thể khác giả định ban đầu.

## 17. Tình huống phát sinh sau phát hành C – Nhà cung cấp thay đổi điều kiện xử lý

Nhà cung cấp AI thông báo cập nhật dịch vụ: bật thêm chế độ lưu request để cải thiện khả năng chống lạm dụng; một subprocessor mới tham gia xử lý ở khu vực khác. Tên API và endpoint của EduNova không thay đổi.

### 17.1. Bài tập

- Có cần screening lại DPIA/PIA không? Vì sao?
- Những dữ liệu nào có thể bị ảnh hưởng bởi retention/subprocessor?
- Hợp đồng, thông báo và lựa chọn của người dùng có cần xem xét lại không?
- Có thể tiếp tục gửi dữ liệu thật trong khi chưa xác minh không?
- Cần bằng chứng gì từ vendor và từ cấu hình runtime?

### 17.2. Hướng xử lý tham khảo

- Ghi trigger change và đánh giá tác động tới mục đích, nơi xử lý, bên nhận, retention, quyền truy cập và chuyển dữ liệu.
- Xác minh phạm vi chế độ lưu mới: request body, metadata, safety log, backup, người truy cập và thời hạn.
- Rà soát subprocessor, vùng xử lý, hợp đồng và thủ tục chuyển dữ liệu theo luật áp dụng.
- Cập nhật data map, vendor inventory, assessment và thông báo nếu hoạt động thực tế thay đổi.
- Kiểm tra cấu hình tenant đang dùng; không chỉ đọc release note.
- Giới hạn hoặc tạm ngừng luồng dữ liệu nhạy cảm cho đến khi đủ điều kiện; cân nhắc phương án nhà cung cấp khác hoặc chỉ xử lý dữ liệu thử nghiệm giả.
- Ghi quyết định rủi ro còn lại và người có thẩm quyền.

**Bài học:** không đổi endpoint không có nghĩa hoạt động xử lý không đổi. Thay đổi subprocessor, retention hoặc mục đích có thể là trigger phải đánh giá lại.

## 18. Bộ hồ sơ đánh giá mẫu

Một gói hồ sơ PIA/DPIA cho tính năng AI nên liên kết tối thiểu các phần sau:

| Hồ sơ | Nội dung | Owner gợi ý |
|---|---|---|
| Activity description | Tính năng, mục đích, nhóm chủ thể, vai trò | Product + Privacy |
| Data inventory | Trường dữ liệu, nguồn, phân loại và retention | Data owner |
| Data flow diagram | Client, API, service, AI provider, log, warehouse và bên nhận | Architect |
| Necessity/proportionality | Vì sao từng trường cần; giải pháp ít dữ liệu hơn | Product + Legal/Privacy |
| Legal/contract review | Căn cứ, vai trò, DPA, chuyển dữ liệu, yêu cầu trường học | Legal |
| Risk register | Kịch bản, hậu quả, likelihood/severity, residual risk | Privacy + Security |
| Vendor assessment | Retention, subprocessor, access, deletion, incident | Procurement + Security |
| Technical controls | IAM, filtering, encryption, logging, output control | Engineering |
| DSR and retention workflow | Truy vết, chỉnh sửa, xóa, ngoại lệ và bằng chứng | Privacy Ops |
| Test evidence | API, client, queue, log, vendor, output và deletion | QA + Security |
| Decision record | Go/no-go, điều kiện, owner, hạn và phê duyệt | Authorized decision maker |
| Monitoring plan | KPI, incident, drift, feedback và trigger review | Product Ops |

### 18.1. Mẫu risk record

~~~yaml
assessment_id: PIA-EDUNOVA-AI-DEMO
feature: ai_study_companion
risk_id: R-03
scenario:
  cause: "Nhà cung cấp lưu prompt ngoài mục đích hỗ trợ request"
  event: "Nội dung hội thoại học sinh được giữ hoặc dùng lại ngoài phạm vi dự kiến"
  impact: "Lộ nội dung học tập và thông tin cá nhân của trẻ"
affected_subjects:
  - learner
  - guardian
inherent_risk:
  likelihood: 3
  severity: 4
controls:
  - "Giảm dữ liệu trước khi gửi"
  - "Điều khoản và cấu hình không dùng prompt cho mục đích khác"
  - "Giới hạn retention và quyền truy cập"
  - "Kiểm thử và xác minh vendor"
residual_risk:
  status: pending_validation
owner: privacy_and_vendor_owner
decision:
  status: pending
  evidence_refs: []
~~~

Đây là mẫu minh họa. Điểm rủi ro phải được xác định bằng phương pháp của tổ chức và bối cảnh thực tế; không dùng số ví dụ để thay thế đánh giá.

## 19. Thang đánh giá chất lượng bài làm

Người hướng dẫn có thể chấm theo thang 0–3 cho từng tiêu chí:

| Tiêu chí | 0 – Chưa đạt | 1 – Cơ bản | 2 – Tốt | 3 – Vững |
|---|---|---|---|---|
| Mục đích và căn cứ | Không xác định | Nêu chung chung | Tách mục đích và nêu vấn đề cần xác minh | Tách rõ theo hoạt động, vai trò, căn cứ và điều kiện |
| Data minimization | Giữ nguyên payload | Chỉ bỏ tên/email | Có allowlist và generalization | Có lý do từng trường, pipeline và test chặn trường mới |
| Data flow | Chỉ nói tới database | Có AI provider | Có log, analytics và vendor | Có bản sao, queue, backup, output, DSR và deletion |
| Risk assessment | Chỉ nêu “rò dữ liệu” | Có một số rủi ro | Gắn nguyên nhân với hậu quả | Bao phủ trẻ em, profiling, vendor, model leakage và quyền |
| Controls | Biện pháp chung | Có encryption/consent | Có owner và tiêu chí kiểm thử | Kiểm soát kỹ thuật, tổ chức, bên nhận và residual risk |
| DSR/retention | Không đề cập | Chỉ xóa DB | Truy vết nhiều nơi | Xử lý vendor, backup, model và ngoại lệ có bằng chứng |
| Decision | Go/no-go không lý do | Có lý do khái quát | Có điều kiện rõ | Có gate, owner, evidence, monitoring và trigger rollback |

Tổng điểm tối đa 21. Có thể dùng ngưỡng nội bộ để thảo luận, nhưng **không dùng điểm tổng để thay thế điều kiện pháp lý bắt buộc hoặc một finding nghiêm trọng**. Một bài có điểm cao vẫn cần sửa nếu bỏ qua nguy cơ dữ liệu trẻ em hoặc không kiểm soát nhà cung cấp.

## 20. Bài tập tổng hợp cho nhóm

Hãy chia nhóm và hoàn thành các đầu ra sau:

1. **One-page scope:** mô tả tính năng, chủ thể, mục đích, vai trò, nguồn và bên nhận.
2. **Data map:** vẽ luồng trước/sau khi giảm dữ liệu; chỉ rõ prompt, response, log, analytics và model artifact.
3. **Field allowlist:** quyết định giữ/bỏ/generalize/giả danh từng trường với lý do.
4. **Screening:** ghi quyết định PIA/DPIA và căn cứ cần kiểm chứng.
5. **Risk register:** ít nhất 8 rủi ro, có tác động tới cá nhân và biện pháp.
6. **Vendor review:** danh sách câu hỏi và bằng chứng cần lấy.
7. **Control/test matrix:** ít nhất 10 test có expected result và evidence.
8. **Retention/DSR map:** mô tả xử lý yêu cầu truy cập/xóa ở các bản sao.
9. **Launch decision:** Go, conditional go, no-go hoặc defer; nêu điều kiện và owner.
10. **Monitoring plan:** KPI, alert, feedback, change trigger và lịch xem lại phù hợp.

### 20.1. Quy tắc trình bày

- Mỗi rủi ro gắn với một hoặc nhiều yêu cầu/kiểm soát.
- Mỗi biện pháp có owner và bằng chứng kiểm thử.
- Ghi rõ điều gì đã biết, giả định nào chưa xác minh và ai phải xác minh.
- Dùng dữ liệu giả trong demo; không đưa prompt thật hoặc thông tin học sinh vào slide/ticket.
- Phân biệt dữ liệu quan sát, suy luận của AI và quyết định của con người.
- Không dùng “đã ẩn danh” nếu chỉ xóa tên hoặc thay ID.

## 21. Đáp án tổng hợp tham khảo

Một lời giải tốt không nhất thiết có cùng thiết kế chi tiết, nhưng cần đạt các kết luận cốt lõi:

1. **Tách mục đích:** giải thích theo request, gợi ý học tập, tóm tắt cho giáo viên, analytics và debug là các hoạt động cần đánh giá riêng; không dùng prompt cho huấn luyện chung theo mặc định.
2. **Giảm dữ liệu:** không gửi tên, email phụ huynh, số định danh, ngày sinh chính xác, thanh toán hoặc ghi chú gia đình nếu không cần; dùng cấp học, chủ đề và nhóm lỗi khi đủ.
3. **Sàng lọc sâu:** dữ liệu trẻ em, lịch sử học, profiling, AI provider và dữ liệu dẫn xuất tạo dấu hiệu cần đánh giá tác động theo quy định áp dụng.
4. **Kiểm soát bên nhận:** xác minh vai trò, mục đích, retention, subprocessor, vị trí, quyền truy cập và deletion của nhà cung cấp.
5. **Không log raw prompt mặc định:** ưu tiên request ID, latency, error code và metadata; hội thoại phục vụ hỗ trợ chỉ mở theo ticket và có giới hạn.
6. **Output không phải sự thật:** nhãn suy luận ảnh hưởng trẻ phải bị giới hạn, giải thích, có review con người và cơ chế sửa sai.
7. **Quyền chủ thể toàn vòng:** truy vết conversation store, queue, log, analytics, vendor, checkpoint và backup; phản hồi chỉ khi phạm vi xử lý đã được kiểm chứng.
8. **Launch gate thực chất:** không phát hành toàn bộ tính năng khi điều kiện trọng yếu về mục đích, vendor, quyền, log, retention và DSR chưa được giải quyết.
9. **Theo dõi sau phát hành:** kiểm thử drift, output, sự cố, vendor change, feedback và cập nhật assessment khi giả định thay đổi.
10. **Lưu hồ sơ có kiểm soát:** chỉ giữ thông tin cần để giải trình; hạn chế bản rõ trong assessment, ticket và bằng chứng.

### 21.1. Những câu trả lời cần bị phản biện

- “Có AI thì cứ gửi toàn bộ context để tăng accuracy.”
- “Xóa tên là dữ liệu đã vô danh.”
- “Nhà cung cấp nổi tiếng nên không cần review.”
- “Giáo viên đã đăng nhập nên được xem mọi hội thoại.”
- “Endpoint xóa trả 200 nên tất cả bản sao đã mất.”
- “Mô hình chỉ đưa gợi ý nên không có ảnh hưởng đáng kể.”
- “Đã có consent banner nên backend tracking chắc chắn được chặn.”

Mỗi phát biểu trên bỏ qua một phần của vòng đời dữ liệu hoặc một tác động đối với cá nhân. Người đánh giá cần yêu cầu **bằng chứng, phạm vi và giả định** trước khi chấp nhận.

## 22. Câu hỏi phản tư

**Câu 1.** Nếu một prompt không chứa tên nhưng có lớp, trường, lịch học và một câu chuyện hiếm về gia đình, nó có thể vẫn là dữ liệu cá nhân không?

**Gợi ý:** Có thể. Tổ hợp thuộc tính và nội dung hiếm có thể nhận diện hoặc liên kết với một học sinh. Phải xét bối cảnh và dữ liệu phụ trợ.

**Câu 2.** Có nên lưu toàn bộ prompt/response 24 tháng chỉ để debug?

**Gợi ý:** Không mặc định. Cần chứng minh tính cần thiết; thử metadata, error code, request ID, sampling có kiểm soát hoặc retention ngắn hơn. Tách dữ liệu hỗ trợ theo ticket khỏi telemetry.

**Câu 3.** Khi nhà cung cấp thay subprocessor và vùng xử lý nhưng API không đổi, có cần đánh giá lại không?

**Gợi ý:** Có screening lại vì bên nhận, nơi xử lý, luồng chuyển và rủi ro có thể thay đổi.

**Câu 4.** Một giáo viên dùng tóm tắt AI để quyết định học sinh “thiếu cố gắng”. Vấn đề privacy nằm ở đâu?

**Gợi ý:** Output suy luận vượt dữ liệu quan sát có thể gây tác động bất lợi, thiếu minh bạch và cơ chế sửa sai. Phải xác định mục đích, giới hạn, con người xem xét và quyền liên quan.

**Câu 5.** Xóa hội thoại khỏi giao diện có đồng nghĩa đã xử lý yêu cầu xóa không?

**Gợi ý:** Không. Cần truy vết bản sao ở backend, queue, log, analytics, vendor, backup và xem xét model artifact nếu dữ liệu đã được dùng cho huấn luyện.

**Câu 6.** Nếu tính năng AI có utility cao nhưng không thể giải thích rõ mục đích hoặc điều kiện nhà cung cấp lưu prompt, có nên phát hành?

**Gợi ý:** Không nên gửi dữ liệu thật cho tới khi các điều kiện cần thiết được làm rõ và rủi ro được xử lý theo đúng thẩm quyền, luật và chính sách áp dụng.

## 23. Ghi nhớ

Đánh giá privacy cho tính năng AI phải xem **toàn bộ hoạt động xử lý**, từ dữ liệu người dùng nhập, hồ sơ và lịch sử học, prompt gửi đi, output, log, analytics, dữ liệu dẫn xuất đến model artifact và bản sao của nhà cung cấp. Bắt đầu bằng mục đích và căn cứ, giảm trường trước khi gửi, kiểm tra rủi ro đối với trẻ em, xác minh vendor, giới hạn truy cập, thông báo minh bạch, quản lý retention và thực hiện quyền chủ thể. Sau đó chuyển từng biện pháp thành **test có kết quả mong đợi và bằng chứng**, đặt điều kiện go/no-go và theo dõi thay đổi sau phát hành. **AI không làm giảm trách nhiệm bảo vệ dữ liệu**; chất lượng của tính năng phải được đánh giá đồng thời qua giá trị học tập, mức độ an toàn và quyền kiểm soát dữ liệu của những người chịu tác động.
