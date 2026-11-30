# Vòng đời từ yêu cầu đến thiết kế, cài đặt, kiểm chứng và bảo trì

Một nhóm muốn bổ sung tính năng **nộp bài trực tuyến** cho nền tảng học tập. Người quản lý nói: «Học viên nộp được bài, giáo viên xem được kết quả, hệ thống phải ổn định». Nếu nhóm lập trình bắt đầu ngay bằng một nút **Nộp bài** và một endpoint `POST`, sản phẩm rất có thể sớm gặp những câu hỏi chưa được giải quyết: Ai được nộp? Có hạn chót không? Nếu người dùng bấm hai lần thì sao? Mất mạng đúng lúc server lưu thành công thì hiển thị thế nào? Khi thay đổi cách chấm điểm, dữ liệu cũ có còn đọc được không? Làm sao biết phiên bản mới có làm hỏng việc nộp bài đã hoạt động?

**Phát triển phần mềm** không chỉ là biến yêu cầu thành mã nguồn. Đó là một chuỗi hoạt động lặp lại: **hiểu vấn đề → xác định yêu cầu → thiết kế giải pháp → cài đặt → kiểm chứng → phát hành và vận hành → bảo trì và học từ phản hồi**. Mỗi giai đoạn tạo ra thông tin và bằng chứng cho giai đoạn khác; thay đổi ở cuối vòng đời có thể buộc quay lại sửa yêu cầu hoặc kiến trúc ban đầu.

Bài thuộc chương **Phát triển phần mềm** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Các nền tảng tư duy tính toán, biểu diễn thông tin, thuật toán, cấu trúc dữ liệu, logic, hệ điều hành, mạng và cơ sở dữ liệu sẽ được kết nối với quá trình **biến một nhu cầu thực tế thành một hệ thống có thể phát triển và duy trì lâu dài**. Ví dụ xuyên suốt sử dụng dịch vụ học trực tuyến; tên người học, dữ liệu và địa chỉ API là giả định.

**Điểm quan trọng:** vòng đời không bắt buộc là một tuyến đường chỉ đi từ trái sang phải một lần. Những sản phẩm tốt thường được xây theo **vòng phản hồi ngắn**, có bằng chứng kiểm chứng ở mỗi bước và có kế hoạch thay đổi sau khi đưa vào sử dụng.

## Mục tiêu học tập

Sau khi học bài này, bạn có thể:

1. Giải thích những hoạt động chính của **software development life cycle (SDLC)** và mối liên hệ giữa chúng.
2. Phân biệt **vấn đề của người dùng, mục tiêu kinh doanh, yêu cầu chức năng, yêu cầu chất lượng và ràng buộc kỹ thuật**.
3. Viết **user story**, **acceptance criteria** và định nghĩa hoàn thành (**Definition of Done**) ở mức kiểm chứng được.
4. Chuyển yêu cầu thành mô hình miền, giao diện/API, mô hình dữ liệu, thiết kế thành phần và quyết định kỹ thuật có lý do.
5. Hiểu tác động của **cohesion, coupling, boundaries, invariants, contract và trade-off** trong kiến trúc.
6. Tổ chức cài đặt theo thay đổi nhỏ có thể đọc, review, thử nghiệm, xây dựng lại và tích hợp an toàn.
7. Phân biệt **verification** với **validation**, và chọn unit, integration, contract, end-to-end, exploratory cùng kiểm thử phi chức năng phù hợp.
8. Hiểu vai trò CI/CD, quản lý phiên bản, triển khai dần, feature flags, migration, rollback và giám sát.
9. Phân tích bảo trì **corrective, adaptive, perfective, preventive**, technical debt và khả năng thay đổi phần mềm.
10. Xây **truy vết** từ nhu cầu → yêu cầu → thiết kế → mã → kiểm thử → chỉ số vận hành → thay đổi sau phát hành.
11. Phân tích một ca xây tính năng nộp bài từ yêu cầu mơ hồ tới vận hành và bảo trì có kế hoạch.
12. Nhận diện những sai lầm phổ biến như «code chạy được là xong», «đã có test là chắc đúng» và «đã deploy thành công nghĩa là người dùng đã nhận được giá trị».

## 1. Phần mềm là một hệ thống sống, không chỉ một lần giao mã nguồn

Một chương trình nhỏ có thể được viết và chạy trong một buổi học. Nhưng phần mềm phục vụ người dùng thật thường liên quan tới:

- **Nhu cầu:** giải quyết đúng vấn đề của đúng đối tượng.
- **Con người:** người dùng, người đặt hàng, nhóm kỹ thuật, nhóm vận hành và các bên chịu ảnh hưởng.
- **Dữ liệu:** trạng thái cần lưu, cấu trúc, quyền truy cập và vòng đời dữ liệu.
- **Hạ tầng:** máy chủ, thiết bị, hệ điều hành, mạng và dịch vụ phụ thuộc.
- **Chất lượng:** đúng chức năng, dễ dùng, an toàn, đủ nhanh, khả dụng và quan sát được.
- **Thay đổi:** yêu cầu mới, lỗi phát sinh, tăng tải, quy định mới và công nghệ lỗi thời.

Đó là lý do người kỹ sư phải quan tâm đồng thời tới **hành vi hệ thống hôm nay** và **khả năng thay đổi nó trong tương lai**.

### 1.1. Ba câu hỏi cốt lõi

**Xây cái gì?** — Hiểu nhu cầu, phạm vi, hợp đồng đầu ra và điều kiện chấp nhận.

**Xây như thế nào?** — Chọn kiến trúc, thuật toán, mô hình dữ liệu, API và cách triển khai phù hợp.

**Làm sao biết đã đúng và duy trì được?** — Kiểm chứng, đo lường, quan sát, phản hồi và bảo trì.

Chỉ trả lời tốt câu **«như thế nào?»** nhưng hiểu sai câu **«cái gì?»** có thể dẫn tới một hệ thống **kỹ thuật tinh vi nhưng không mang lại giá trị**.

### 1.2. SDLC là tập hoạt động, không phải một bộ công cụ cố định

Một nhóm dùng Git, một nhóm dùng hệ quản lý source khác; một nhóm dùng Kubernetes, một nhóm triển khai trên máy chủ đơn. Công cụ khác nhau nhưng các câu hỏi về **yêu cầu, thiết kế, bằng chứng kiểm chứng và trách nhiệm vận hành** vẫn tồn tại.

### 1.3. Sản phẩm, dự án và dịch vụ

**Dự án** thường có phạm vi/mốc bàn giao cụ thể. **Sản phẩm** tiếp tục tiến hóa để giải quyết nhu cầu. **Dịch vụ vận hành** tồn tại qua nhiều lần phát hành và chịu trách nhiệm về trải nghiệm thực tế. Một lần hoàn thành dự án không đồng nghĩa sản phẩm không còn công việc bảo trì.

## 2. Bức tranh toàn cảnh của vòng đời

```mermaid
flowchart LR
    A["Hiểu bối cảnh và vấn đề"] --> B["Yêu cầu và tiêu chí chấp nhận"]
    B --> C["Thiết kế giải pháp"]
    C --> D["Cài đặt và tích hợp"]
    D --> E["Kiểm chứng và đánh giá"]
    E --> F["Phát hành, vận hành"]
    F --> G["Quan sát, bảo trì, cải tiến"]
    G --> B
    E --> C
    D --> B
```

Các mũi tên quay lại không phải lỗi quy trình. Ví dụ, trong lúc thiết kế có thể phát hiện yêu cầu **«nộp bài một lần»** mâu thuẫn với mong muốn **«cho sửa bài trước hạn»**; nhóm cần làm rõ yêu cầu trước khi cố ép mã vào một thiết kế thiếu nhất quán.

### 2.1. Mỗi giai đoạn tạo một dạng bằng chứng

| Hoạt động | Câu hỏi | Đầu ra có thể kiểm chứng |
| --- | --- | --- |
| Khám phá vấn đề | Ai gặp khó khăn, khó ở đâu? | Bối cảnh, nhu cầu, giả thuyết, chỉ số mục tiêu |
| Phân tích yêu cầu | Hệ thống phải làm gì và trong điều kiện nào? | Yêu cầu có ID, acceptance criteria, constraints |
| Thiết kế | Thành phần và dữ liệu phối hợp ra sao? | Kiến trúc, API contract, schema, ADR, threat model |
| Cài đặt | Giải pháp được hiện thực đúng quy ước? | Source code, migration, cấu hình, test |
| Kiểm chứng | Có đáp ứng đặc tả và nhu cầu không? | Kết quả test, review, thử nghiệm người dùng |
| Phát hành | Thay đổi đến người dùng an toàn không? | Artifact, kế hoạch deploy, rollback, thông báo |
| Vận hành và bảo trì | Sau phát hành có giữ lời hứa chất lượng? | SLO, logs/metrics/traces, incident, backlog cải tiến |

Không phải tài liệu nào cũng phải dài hàng trăm trang. Một thay đổi nhỏ có thể chỉ cần ticket rõ, vài test và review. Một hệ thống thi cử ảnh hưởng tới kết quả học tập cần **mức kiểm soát và bằng chứng cao hơn**.

### 2.2. Những hoạt động diễn ra xuyên suốt

- **Bảo mật và quyền riêng tư:** từ threat modeling đến cấu hình production.
- **Kiểm soát chất lượng:** từ định nghĩa chấp nhận tới kiểm thử hồi quy.
- **Quản lý rủi ro:** xem xét tác động, xác suất và phương án ứng phó.
- **Quản lý thay đổi:** một yêu cầu mới ảnh hưởng đến đâu?
- **Cộng tác:** review, chia sẻ quyết định và chuyển giao trách nhiệm.
- **Quan sát dữ liệu:** thu thập bằng chứng thay vì dựa vào cảm giác.

## 3. Một số mô hình tổ chức vòng đời phổ biến

### 3.1. Waterfall: hoạt động theo các pha tương đối tuần tự

Một dự án có yêu cầu ổn định, điểm phê duyệt rõ hoặc nghĩa vụ tuân thủ có thể tổ chức **giai đoạn yêu cầu → thiết kế → triển khai → kiểm thử → bàn giao** với những mốc xác nhận chính thức.

**Ưu điểm:** phạm vi và tài liệu đầu ra từng pha rõ, dễ lập kế hoạch khi giả định ổn định. **Rủi ro:** khi hiểu sai nhu cầu từ đầu, phản hồi người dùng có thể đến rất muộn; thay đổi phải quay lại nhiều quyết định.

Waterfall không có nghĩa **cấm hoàn toàn mọi vòng lặp**, nhưng tổ chức chặt theo pha có thể làm chi phí đổi hướng tăng.

### 3.2. Iterative và incremental

**Iterative:** xem xét/làm lại một giải pháp qua nhiều vòng để tăng chất lượng hoặc hiểu biết.

**Incremental:** xây và bàn giao các phần chức năng nhỏ, mỗi lần bổ sung khả năng mới.

Hai khái niệm thường được kết hợp: phát triển từng phần **và** cải thiện dựa trên phản hồi. Ví dụ:

```text
Increment 1: học viên nộp một bài văn bản và nhận biên nhận.
Increment 2: giáo viên xem danh sách bài nộp.
Increment 3: học viên sửa/nộp lại trước hạn theo policy.
Increment 4: chấm điểm và thông báo.
```

### 3.3. Agile: thích ứng dựa trên phản hồi

Agile là một nhóm nguyên tắc và cách làm nhấn mạnh **phần mềm hoạt động, cộng tác và thích nghi với thay đổi**. Những khung như Scrum hoặc Kanban có thể giúp tổ chức công việc, nhưng **không thay thế kỹ thuật thiết kế, test, review hay vận hành**.

Một nhóm có sprint đều đặn nhưng không kiểm tra hành vi người dùng hoặc không tích hợp code cho tới cuối quý không tự trở thành một nhóm phản hồi nhanh.

### 3.4. V-model: ánh xạ pha thiết kế với bằng chứng kiểm thử

```mermaid
flowchart LR
    R["Nhu cầu và yêu cầu"] --> S["Thiết kế hệ thống"]
    S --> M["Thiết kế module"]
    M --> I["Cài đặt"]
    I --> U["Unit test"]
    U --> IT["Integration test"]
    IT --> ST["System test"]
    ST --> AT["Acceptance test"]
```

Cách nhìn V-model nhấn mạnh **các hoạt động kiểm chứng cần được dự tính ngay từ yêu cầu/thiết kế**, không đợi đến khi có code rồi mới nghĩ về test. Sơ đồ trên là dòng công việc khái niệm, không phải mọi kiểm thử chỉ được thực hiện vào cuối.

### 3.5. DevOps và continuous delivery

DevOps chú trọng **cộng tác giữa phát triển và vận hành**, tự động hóa đường thay đổi, khả năng quan sát và phản hồi production. Continuous integration/delivery có thể rút ngắn thời gian từ code được review tới một bản phát hành đáng tin cậy.

**Triển khai nhanh mà thiếu kiểm thử, rollback, giám sát và quyền truy cập** không phải thành công của DevOps.

### 3.6. Chọn mô hình theo rủi ro, không theo nhãn

Một hệ thống quản lý điểm thi có thể yêu cầu review chính thức cho quy tắc chấm, trong khi nhóm vẫn giao diện tiến độ theo increment nhỏ. Không có nghĩa phải chọn một mô hình duy nhất cho mọi thành phần.

## 4. Bắt đầu bằng vấn đề và kết quả mong muốn

Yêu cầu ban đầu: **«Làm chức năng nộp bài»** còn quá mơ hồ. Hãy hỏi:

- Ai cần nộp: học viên đã ghi danh, người dùng thử hay giáo viên?
- Đầu vào: văn bản, file, ảnh, URL hay nhiều loại?
- Khi nào nộp được? Sau hạn có quy tắc ngoại lệ?
- Một người có thể nộp mấy lần? Bản nào được chấm?
- Cách xác nhận: «đã nhận», «đã lưu», «đã chấm» khác nhau ra sao?
- Khi mạng đứt, dữ liệu được giữ ở client hay server?
- Ai được xem bài nộp? Cần bảo vệ dữ liệu cá nhân thế nào?
- Thành công về sản phẩm được đo như thế nào?

### 4.1. Phân biệt output với outcome

**Output:** đã xây nút nộp bài, API, bảng dữ liệu và màn hình danh sách.

**Outcome:** học viên nộp đúng hạn tin cậy, giáo viên nhận đủ bài, giảm lượt gửi hỗ trợ «không biết đã nộp chưa».

Một đội giao đủ output nhưng tỷ lệ nộp bài thất bại vẫn cao thì **vấn đề sản phẩm chưa được giải quyết**.

### 4.2. Chỉ số mục tiêu phải định nghĩa được

Ví dụ giả định:

- Tỷ lệ request nộp bài hợp lệ **được commit và có biên nhận**.
- Số ticket «không thấy bài đã nộp» trên một nghìn lượt nộp.
- Thời gian từ click tới trạng thái xác nhận theo p95.
- Tỷ lệ nộp trùng do retry hoặc click nhiều lần.

**Lưu ý:** không tự đồng nhất «HTTP 200» với «bài đã commit»; chỉ số phải dựa vào một hợp đồng xác nhận rõ.

## 5. Các bên liên quan và góc nhìn khác nhau

| Bên liên quan | Điều quan tâm | Một yêu cầu dễ bị quên |
| --- | --- | --- |
| Học viên | Nộp đúng, nhận biên nhận, không mất bài | Thấy rõ trạng thái khi timeout |
| Giáo viên | Nhận đủ bài, biết lần nộp chính thức | Lọc theo lớp, bài, hạn nộp |
| Quản trị đào tạo | Báo cáo và audit khi có khiếu nại | Lịch sử nộp, chính sách giữ dữ liệu |
| Người hỗ trợ | Chẩn đoán khiếu nại nhanh | Request ID, trạng thái xử lý |
| Kỹ sư backend | Hợp đồng dữ liệu/API, consistency | Idempotency và transaction |
| Kỹ sư frontend | Tương tác, trạng thái chờ/lỗi | Recovery sau mất kết nối |
| Vận hành/SRE | Độ tin cậy, chi phí, deploy | Metrics, alert, rollback |
| An toàn thông tin | Quyền truy cập, dữ liệu nhạy cảm | Không lộ bài của học viên khác |
| Chủ sản phẩm | Phạm vi, giá trị, ưu tiên | Phát hành từng increment đo được |

Nếu chỉ hỏi một stakeholder, nhóm có thể tối ưu giao diện cho người học nhưng bỏ quên **audit, quyền giáo viên và quy trình hỗ trợ**.

### 5.1. Thu thập bằng chứng

Có thể phỏng vấn, quan sát quy trình nộp bài hiện có, xem khiếu nại/ticket, thử prototype và phân tích số liệu. Không suy ra nhu cầu chỉ từ giả định của người thiết kế.

### 5.2. Giả thuyết khác yêu cầu

«Người học cần biên nhận có mã» có thể là giả thuyết giá trị. Nó trở thành yêu cầu khi được **thống nhất phạm vi, điều kiện chấp nhận và ưu tiên**. Nhóm cần ghi những điểm chưa chắc chắn để kiểm nghiệm thay vì biến chúng thành quyết định ngầm.

## 6. Yêu cầu chức năng, chất lượng và ràng buộc

### 6.1. Yêu cầu chức năng (*functional requirements*)

Mô tả **hành vi mà hệ thống phải hỗ trợ**. Ví dụ:

- FR-01: Học viên đã ghi danh có thể nộp bài văn bản trước hạn.
- FR-02: Hệ thống cấp biên nhận cho một lần nộp được chấp nhận.
- FR-03: Học viên có thể xem danh sách bài mình đã nộp.
- FR-04: Giáo viên có quyền phù hợp xem bài nộp của khóa mình phụ trách.
- FR-05: Request lặp với cùng idempotency key không tạo hai bài nộp độc lập.

### 6.2. Yêu cầu chất lượng (*non-functional / quality attributes*)

Mô tả các thuộc tính như **bảo mật, hiệu năng, khả dụng, phục hồi, accessibility, khả năng bảo trì, khả năng quan sát**.

| Nhóm | Ví dụ yếu | Ví dụ có thể kiểm chứng |
| --- | --- | --- |
| Hiệu năng | «Phải nhanh» | «Trong tải giả định 50 req/s, p95 xử lý nộp văn bản không quá 800 ms tại API, trừ thời gian upload file» |
| Bảo mật | «Phải an toàn» | «Một account không thể đọc submission của account khác nếu không có quyền giáo viên» |
| Khả dụng | «Không được lỗi» | «SLO API nộp bài 99,9% request hợp lệ hoàn tất theo hợp đồng trong rolling 30 ngày» |
| Dễ dùng | «Giao diện dễ hiểu» | «Người dùng có thể phân biệt Đang gửi, Đã nhận, Không rõ kết quả và Thất bại» |
| Dữ liệu | «Không mất bài» | «Biên nhận chỉ cấp sau commit bền theo hợp đồng lưu trữ, và có thể tra cứu lại» |
| Bảo trì | «Dễ sửa» | «Thay đổi giới hạn kích thước bài nộp không đòi sửa nhiều điểm logic rải rác» |

Các con số trong bảng là **mục tiêu giả định** dùng để dạy cách viết yêu cầu; không phải SLO chính thức cho mọi nền tảng.

### 6.3. Constraints không đồng nghĩa chất lượng

Ví dụ ràng buộc:

- Dữ liệu phải lưu trong khu vực được chính sách cho phép.
- Hệ thống phải tích hợp cơ sở dữ liệu hiện có.
- API cần tương thích phiên bản client đang dùng.
- Thời hạn triển khai phần MVP là một mốc do nhóm thống nhất.

Một constraint giới hạn **những giải pháp có thể chọn**; nó không nhất thiết là hành vi người dùng quan sát trực tiếp.

### 6.4. Yêu cầu nghiệp vụ khác quyết định thiết kế

«Học viên không được tạo hai submission với cùng một request» là yêu cầu; «dùng Redis để chống trùng» là **một phương án thiết kế** có thể đúng hoặc không đủ. Không khóa giải pháp sớm khi còn phải đánh giá tính nguyên tử, độ bền và ranh giới dữ liệu.

## 7. User story, use case và tiêu chí chấp nhận

### 7.1. User story

> Là một học viên đã ghi danh, tôi muốn nộp bài văn bản và nhận biên nhận, để biết bài đã được hệ thống tiếp nhận trước hạn.

User story giúp gắn **người dùng – nhu cầu – giá trị**. Nó **chưa đủ** để code vì còn thiếu các trường hợp biên và quy tắc chính xác.

### 7.2. Acceptance criteria (AC)

Ví dụ cho FR-01/FR-02:

1. **AC-01:** Khi học viên có quyền, bài còn mở và nội dung hợp lệ, request tạo một submission đã commit và trả `submission_id`.
2. **AC-02:** Khi học viên chưa ghi danh, API không tạo submission, trả lỗi được quy ước và không lộ dữ liệu khóa học ngoài quyền.
3. **AC-03:** Khi request thiếu nội dung hoặc quá giới hạn, API từ chối với thông báo phù hợp mà không tạo bản ghi.
4. **AC-04:** Khi cùng account gửi lại cùng `idempotency_key` và cùng payload, server trả cùng kết quả đã chấp nhận thay vì tạo thêm submission.
5. **AC-05:** Khi dùng lại cùng key với payload khác, server trả **conflict** theo hợp đồng.
6. **AC-06:** Sau một lần nộp được xác nhận, học viên có thể tra cứu biên nhận theo ID trong phạm vi quyền.
7. **AC-07:** Thao tác đúng thời điểm sát hạn nộp tuân thủ một quy tắc rõ về **thời điểm server xác nhận**.

### 7.3. Given–When–Then

```gherkin
Feature: Nộp bài văn bản

  Scenario: Nộp bài hợp lệ
    Given học viên 42 đã ghi danh khóa 10
      And bài tập 501 còn mở
    When học viên gửi nội dung hợp lệ với request ID req-001
    Then hệ thống tạo một submission đã commit
      And trả biên nhận chứa submission_id
      And học viên có thể tra cứu biên nhận

  Scenario: Gửi lại request đã thành công
    Given request req-001 đã được commit cho nội dung A
    When cùng học viên gửi lại req-001 với nội dung A
    Then không tạo submission mới
      And trả cùng kết quả nghiệp vụ đã ghi
```

Đây là **mô tả hành vi**, chưa phải script chạy được nếu chưa có framework/step definitions. Giá trị quan trọng nhất là **một đặc tả cùng được hiểu** giữa sản phẩm, lập trình và kiểm thử.

### 7.4. Tiêu chí không được nhập nhằng

«Nộp đúng hạn» cần chỉ rõ thời điểm: lúc người dùng bấm nút, lúc API nhận đủ body, lúc transaction commit, hay lúc upload file hoàn tất? Khác biệt này ảnh hưởng đến **đồng hồ server, độ trễ mạng, retry, dữ liệu và trải nghiệm**.

### 7.5. «Testable» không có nghĩa chỉ có automated test

Một số tiêu chí được xác minh bằng automated test; một số cần **thử với người dùng**, accessibility review, diễn tập sự cố hoặc đo trong môi trường staging/production. Tính kiểm chứng nghĩa là **biết sẽ thu bằng chứng gì**.

## 8. Phạm vi, ưu tiên và MVP

Một **minimum viable product (MVP)** là phần giải pháp đủ để học được điều quan trọng và cung cấp giá trị ở phạm vi có kiểm soát. Nó không đồng nghĩa **bỏ bảo mật, bỏ xử lý lỗi hoặc đưa sản phẩm hỏng vào production**.

### 8.1. Phân loại phạm vi minh họa

| Nhóm | Khả năng |
| --- | --- |
| Phải có ở MVP | Nộp văn bản, quyền học viên, hạn nộp, biên nhận, xem lại bài, retry an toàn |
| Có thể ở lần sau | Nộp file lớn, nhiều bản nháp, chế độ offline, phản hồi chấm tự động |
| Chưa đưa vào phạm vi | Chấm bằng ML, chống đạo văn quy mô lớn, thanh toán tích hợp |

### 8.2. Ưu tiên theo rủi ro và phụ thuộc

Một tính năng nhìn có vẻ ít giá trị giao diện như **idempotency** có thể phải nằm trong MVP vì nếu thiếu nó, học viên nộp lại sau timeout có thể tạo hai bản ghi và dẫn tới tranh chấp điểm. Ngược lại, hiệu ứng animation đẹp có thể để sau mà không đe dọa tính đúng.

### 8.3. Trade-off minh bạch

Nếu deadline gấp, nhóm có thể thu hẹp loại file hỗ trợ hoặc số lượng bài nộp đồng thời; không nên âm thầm bỏ kiểm tra quyền truy cập rồi gọi đó là trade-off hợp lý. Cần phân biệt **phạm vi có thể bỏ** với **bất biến an toàn phải giữ**.

### 8.4. Rủi ro nghiên cứu (*spike*)

Khi chưa biết một công nghệ có hỗ trợ lưu file lớn theo chính sách bảo mật hay không, có thể làm **spike ngắn** nhằm giảm bất định. Output của spike là **kết luận và bằng chứng**, không mặc nhiên là code production đủ chất lượng.

## 9. Truy vết từ yêu cầu đến bằng chứng

**Traceability** trả lời: một yêu cầu được thực hiện ở đâu, kiểm tra bằng gì, và sau phát hành được quan sát bằng chỉ số nào?

| ID yêu cầu | Thiết kế | Code/Artifact | Bằng chứng kiểm chứng | Quan sát production |
| --- | --- | --- | --- | --- |
| FR-01 Nộp bài hợp lệ | API POST + domain rule | Submission service, DB schema | Unit + integration + E2E | Submission success rate |
| FR-02 Biên nhận | Submission ID/commit contract | API response + query | Integration receipt lookup | Missing receipt incidents |
| FR-05 Chống gửi trùng | Unique idempotency key + transaction | DB constraint/service | Concurrent retry test | Duplicate attempts |
| NFR-SEC-01 Quyền | Auth boundary, object-level access | Auth policy + handler | Negative auth tests | Access denied anomalies |
| NFR-PERF-01 Độ trễ | Index/queue/size bound | DB index + config | Load test | p95/p99 latency |

### 9.1. Vì sao cần truy vết?

Khi yêu cầu **«cho sửa bài trước hạn»** xuất hiện, nhóm thấy ngay cần xem lại:

- Quan hệ giữa submission và version bài.
- Quy tắc idempotency/retry.
- UI biên nhận và bài nộp chính thức.
- Các test AC-01, AC-04 và các chỉ số liên quan.

Không có traceability, thay đổi dễ làm rơi các ràng buộc «ẩn» khỏi backlog.

### 9.2. Truy vết không phải một file Excel khổng lồ bắt buộc

Có thể dùng liên kết từ issue → PR → test name → dashboard/runbook hoặc bảng ngắn như trên. Mục tiêu là **truy lại lý do và bằng chứng trong thời gian hợp lý**, không tạo nhiều giấy tờ không ai cập nhật.

## 10. Làm rõ các trường hợp biên trước khi thiết kế

Một cách khảo sát hữu ích là liệt kê **trạng thái đầu vào** và **hành vi hệ thống**:

| Trường hợp | Mong muốn | Cần thống nhất thêm |
| --- | --- | --- |
| Nội dung hợp lệ, còn hạn, đủ quyền | Nộp thành công | Commit và biên nhận là gì? |
| Học viên chưa ghi danh | Từ chối | Có che thông tin về assignment? |
| Nội dung rỗng | Từ chối hoặc bản nháp | Có cho tạo draft không? |
| Request lặp y hệt | Không tạo bản sao thứ hai | Cửa sổ idempotency bao lâu? |
| Cùng request ID nhưng body khác | Conflict | Trả lỗi nào? |
| Mạng đứt sau commit | Có thể tra cứu kết quả | Client retry bằng ID nào? |
| Hai tab gửi cùng lúc | Không làm sai nghiệp vụ | Cho phép hai lần nộp khác ID không? |
| Bài hết hạn đúng lúc upload | Theo policy thời điểm rõ | Tính theo lúc bắt đầu hay hoàn tất? |
| DB tạm không khả dụng | Không báo đã nộp nếu chưa commit | Retry và trạng thái chưa xác định? |
| Học viên bị thu hồi quyền | Không cấp thêm quyền | Cache quyền cũ xử lý thế nào? |

### 10.1. Độ phức tạp đến từ tổ hợp trạng thái

Nếu có 3 trạng thái deadline, 2 trạng thái quyền, 3 trạng thái mạng và 2 kiểu nội dung, số tổ hợp lý thuyết là `3×2×3×2=36`. Không cần tạo 36 bài test giống nhau một cách máy móc, nhưng cần **phân lớp tương đương và chọn đường biên rủi ro cao**.

### 10.2. Trường hợp lỗi là một phần yêu cầu

Thiết kế không hoàn chỉnh nếu chỉ mô tả **happy path**. Tại production, timeout, retry, dữ liệu sai định dạng và cạnh tranh đồng thời thường quyết định tính đáng tin của sản phẩm.

## 11. Mô hình miền (*domain model*) và bất biến

Trước khi chọn framework, xác định các khái niệm nghiệp vụ và quan hệ:

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : joins
    COURSE ||--o{ ENROLLMENT : has
    COURSE ||--o{ ASSIGNMENT : contains
    STUDENT ||--o{ SUBMISSION : creates
    ASSIGNMENT ||--o{ SUBMISSION : receives
    SUBMISSION ||--o{ SUBMISSION_EVENT : records
```

### 11.1. Entity và value object

- `Student`: người học, xác định bằng `student_id`.
- `Course`: khóa học chứa assignments.
- `Enrollment`: quan hệ học viên–khóa học.
- `Assignment`: bài có hạn chót, chính sách, trạng thái.
- `Submission`: một lần nộp, với ID độc lập.
- `SubmissionEvent`: lịch sử như created, graded, withdrawn nếu cần audit.

Hai submissions có ID khác nhau vẫn là hai **thực thể** ngay cả khi cùng nội dung. Một `SubmissionContent` có thể là **giá trị bất biến**, so sánh theo nội dung nếu mô hình chọn.

### 11.2. Trạng thái và chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: xác nhận gửi
    SUBMITTED --> GRADED: giáo viên chấm
    SUBMITTED --> WITHDRAWN: chính sách cho rút
    GRADED --> REVISED: phúc khảo
    REVISED --> GRADED: công bố lại
```

Đây là **mô hình minh họa**; nếu MVP không có draft/withdrawal thì không tự cài đặt những trạng thái ấy. Điều quan trọng là định nghĩa **trạng thái nào tồn tại và chuyển trạng thái nào hợp lệ**.

### 11.3. Invariant

**Invariant** là điều kiện phải đúng đối với các trạng thái hợp lệ:

- Mỗi `submission_id` định danh duy nhất một lần nộp.
- Trong scope `(student_id, assignment_id)`, một `idempotency_key` chỉ đại diện một payload và kết quả nghiệp vụ nhất định.
- Người nộp phải được phép theo chính sách tại thời điểm nhận bài.
- Một submission đã được chấm không được âm thầm sửa nội dung bởi người không có quyền.
- Khi `status=GRADED`, điểm và người chấm phải thỏa quy tắc đã định.

Invariant phải được bảo vệ bằng **code, transaction/constraint, kiểm thử và quyền truy cập** phù hợp, không tự đúng chỉ vì có trong tài liệu.

### 11.4. Domain model không phải copy schema

Một bảng `submissions` có thể có cột để lưu trữ hiệu quả, nhưng khái niệm «biên nhận đã được xác nhận» còn có **ý nghĩa nghiệp vụ**, không chỉ giá trị một cột Boolean. Đừng biến mọi quyết định domain thành truy vấn SQL rải rác ở các HTTP handlers.

## 12. Kiến trúc và ranh giới trách nhiệm

```mermaid
flowchart LR
    FE["Web/Mobile UI"] --> API["HTTP API + Auth"]
    API --> APP["Submission service"]
    APP --> POL["Domain policy"]
    APP --> REP["Repository / Transaction"]
    REP --> DB[("Relational DB")]
    APP --> OUT["Transactional outbox"]
    OUT --> W["Notification worker"]
    W --> MAIL["Email provider"]
```

### 12.1. Giao diện người dùng

Hiển thị form, trạng thái đang gửi/đã nhận/lỗi, hỗ trợ accessibility, giữ request ID qua retry. Giao diện không có quyền quyết định cuối cùng học viên có thể nộp hay không.

### 12.2. API boundary

Xác thực identity, validate kích thước và định dạng, hạn chế abuse, gọi use case và trả response theo hợp đồng.

### 12.3. Application service

Điều phối kiểm tra quyền, hạn nộp, idempotency, transaction và sự kiện. Không gửi email xác nhận thành công **trước khi commit** bài nộp nếu email là thông báo kết quả đã ghi.

### 12.4. Domain policy

Gói các quy tắc dễ thay đổi như `can_submit(now, deadline, enrolled, status)` vào một nơi có thể kiểm thử. Không bắt buộc áp dụng mô hình domain-driven design đầy đủ cho một chức năng nhỏ.

### 12.5. Repository và outbox

Repository cung cấp ranh giới đọc/ghi; transaction vẫn phải được hiểu rõ để giữ invariant. **Transactional outbox** có thể ghi ý định phát sự kiện cùng transaction rồi worker xử lý sau commit. Vì delivery có thể lặp, consumer vẫn cần idempotency.

### 12.6. Cohesion và coupling

**Cohesion cao:** module giữ những trách nhiệm liên quan. **Coupling thấp vừa đủ:** thay chi tiết DB không buộc UI viết lại nếu API contract giữ nguyên. Tránh tạo 15 lớp trừu tượng dự phòng khi chưa có nhu cầu rõ, vì độ phức tạp cũng là một loại chi phí.

## 13. Thiết kế API như một hợp đồng

Request mẫu:

```http
POST /api/v1/assignments/501/submissions
Authorization: Bearer <redacted-token>
Idempotency-Key: req-001
Content-Type: application/json

{
  "content": "Bài giải của học viên"
}
```

Response giả định:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "submission_id": "sub-9001",
  "assignment_id": 501,
  "status": "SUBMITTED",
  "submitted_at": "2026-11-29T10:00:00Z"
}
```

Đây là **thiết kế minh họa**, không phải endpoint đã được triển khai.

### 13.1. Những điều hợp đồng cần nêu

- Kiểu, giới hạn độ dài, các trường bắt buộc.
- Ai được gọi, trong phạm vi học viên/khóa/bài nào.
- Thời điểm một response được xem là **biên nhận đã commit**.
- Scope và thời hạn của `Idempotency-Key`; cách xử lý cùng key với payload khác.
- Khi timeout/mất phản hồi, cách client kiểm tra lại kết quả.
- Những status code và error codes ổn định.
- Các thay đổi tương thích với client cũ.

### 13.2. Response lỗi máy có thể đọc

```json
{
  "error": {
    "code": "ASSIGNMENT_CLOSED",
    "message": "Bài tập đã hết hạn nộp",
    "request_id": "req-trace-1001"
  }
}
```

Không để client suy luận lỗi bằng cách tìm chuỗi tiếng Việt trong `message`; dùng mã như `ASSIGNMENT_CLOSED` và quy ước HTTP rõ.

### 13.3. Status code có ý nghĩa

`400` thường chỉ dữ liệu yêu cầu không hợp lệ; `401` liên quan xác thực HTTP; `403` liên quan quyền; `404` không tìm thấy hoặc policy che tài nguyên; `409` cho xung đột trạng thái/idempotency; `201` cho việc tạo tài nguyên. Việc chọn mã phải dựa vào đặc tả API và chính sách thông tin, không đổi tùy cảm hứng từng endpoint.

### 13.4. Truy vấn, phân trang và quyền

`GET /submissions?assignment_id=501` cần ràng buộc quyền, giới hạn trang và thứ tự ổn định như `submitted_at DESC, submission_id DESC`. Không dùng `SELECT *` trả toàn bộ bài của lớp khác chỉ vì query hợp lệ.

### 13.5. API versioning

Thay đổi phá hợp đồng (đổi ý nghĩa field, bỏ enum, sửa semantics retry) cần chiến lược tương thích, deprecation hoặc phiên bản API như `/v2` khi thích hợp. Không phải mỗi sửa code đều cần thêm phiên bản mới.

## 14. Thiết kế dữ liệu và transaction

Một schema minh họa theo PostgreSQL:

```sql
CREATE TABLE submissions (
    submission_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    assignment_id BIGINT NOT NULL REFERENCES assignments(assignment_id),
    request_key TEXT NOT NULL,
    payload_digest TEXT NOT NULL,
    content TEXT NOT NULL,
    submitted_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('SUBMITTED', 'GRADED')),
    UNIQUE (student_id, assignment_id, request_key)
);
```

Đây là schema **một bảng liên quan**, giả định `students` và `assignments` đã tồn tại; không phải DDL đầy đủ cho cả nền tảng.

### 14.1. Khóa chính, khóa ngoại, UNIQUE

`submission_id` định danh một hàng. `UNIQUE(student_id, assignment_id, request_key)` hạn chế duplicate trong cùng scope, kể cả khi hai API instances ghi đồng thời. Chỉ kiểm tra «chưa có key rồi mới insert» trong code mà không có constraint có thể gặp **race condition**.

### 14.2. Payload digest và định dạng

`payload_digest` dùng để đối chiếu request khi một key bị gửi lại với payload khác. Phải có **định nghĩa canonicalization/version** cho dữ liệu (Unicode, JSON, những field nào tham gia). Digest không thay thế xác thực danh tính người nộp.

### 14.3. Giao dịch

Trong transaction phù hợp:

1. Xác định identity, quyền và điều kiện bài còn mở.
2. Kiểm tra/cấp nhận request key theo quy tắc concurrency.
3. Ghi submission hoặc trả kết quả đã ghi với cùng key và payload.
4. Ghi outbox event nếu cần gửi thông báo.
5. Commit trước khi công bố biên nhận thành công.

Nếu giáo viên khóa bài đúng lúc học viên nộp, **định nghĩa thứ tự chấp nhận** và cơ chế transaction/isolation phù hợp là một phần của thiết kế.

### 14.4. Thời điểm hạn nộp

Nếu deadline là `2026-11-30T17:00:00Z`, phải định nghĩa lấy mốc nào: lúc server nhận đủ nội dung, lúc transaction kiểm tra hay commit. Đồng hồ client có thể sai và request bị chậm trên mạng; UI đếm ngược không được quyết định cuối cùng.

### 14.5. Migration

Khi thêm cột vào bảng lớn: tính default cho hàng cũ, nullable trong giai đoạn chuyển, index, khóa bảng, phiên bản ứng dụng chạy song song và phương án rollback/forward fix. Một migration **đúng cú pháp** vẫn có thể gây downtime hoặc phá tương thích nếu không xem rollout.

## 15. Security và privacy by design

Bảo mật và quyền riêng tư phải được xem từ giai đoạn yêu cầu, không bổ sung bằng một middleware «cho có» sau khi đã phát hành.

### 15.1. Threat modeling rút gọn

**Tài sản:** nội dung bài nộp, điểm số, danh tính học viên, API tokens và lịch sử audit.

**Đường tấn công:**

- Người dùng thay `student_id` hoặc `submission_id` để đọc bài của người khác.
- Request chứa tệp quá lớn hoặc nhiều request đồng thời làm cạn tài nguyên.
- Upload chứa nội dung độc hại; nếu phục vụ lại không đúng MIME/quy tắc có thể gây rủi ro client.
- Log vô tình lưu bearer token, nội dung bài hoặc dữ liệu cá nhân.
- Một worker gửi email sở hữu credential DB quản trị quá rộng.

### 15.2. Authentication khác authorization

**Authentication:** request này thuộc identity nào? **Authorization:** identity ấy được phép thao tác gì đối với **đối tượng cụ thể**?

Học viên đăng nhập thành công không mặc nhiên có quyền gọi `GET /submissions/9002` nếu đó là bài của người khác.

### 15.3. Validation ở mọi ranh giới tin cậy

Client-side validation giúp UX; **server-side validation** bảo vệ contract vì client có thể bị sửa/bỏ qua. Dữ liệu qua API phải được kiểm tra kiểu, phạm vi, độ dài và quyền. Không dùng biến phía client như `is_teacher=true` làm chứng cứ cấp quyền.

### 15.4. Tránh SQL injection

```python
# SAI: user_input bị nối trực tiếp thành cú pháp SQL.
query = "SELECT * FROM submissions WHERE student_id = " + user_input
```

Dùng **parameterized queries**, kiểm tra quyền và cấp quyền DB tối thiểu. Parametrization bảo vệ việc tạo câu truy vấn, không thay thế object-level authorization.

### 15.5. Bảo vệ dữ liệu trong quan sát và backup

Metrics và logs cần request ID, loại lỗi và độ trễ, nhưng không cần password, token hay nội dung bài làm. Bản sao lưu, môi trường thử nghiệm và analytics có cùng yêu cầu quản lý quyền/dữ liệu nhạy cảm theo chính sách.

### 15.6. Acceptance criteria cho bảo mật

```text
Given học viên A đã đăng nhập
When A yêu cầu đọc một bài nộp thuộc học viên B
  mà không có quyền tương ứng
Then API từ chối theo chính sách
And response không chứa nội dung bài của B
And log không chứa bearer token hoặc nội dung bí mật
```

Một test trên UI không đủ để xác minh điều này; cần kiểm tra ở **API và ranh giới dữ liệu**.

## 16. Thiết kế cho khả năng vận hành (*operability*)

Một giải pháp sẵn sàng vận hành cần khả năng biết **nó đang hoạt động thế nào** và **phải làm gì khi gặp lỗi**.

### 16.1. Ba tín hiệu quan sát phổ biến

- **Metrics:** tỷ lệ nộp thành công, lỗi theo loại, độ trễ p95/p99, queue depth.
- **Logs:** sự kiện có request ID, operation, mã lỗi và những trường được phép lưu.
- **Traces:** đường request qua API, DB, worker/queue khi cần hiểu một tình huống chậm/lỗi.

Chúng là các nguồn thông tin bổ trợ; không phải công cụ thay thế hợp đồng nghiệp vụ.

### 16.2. Định nghĩa thành công từ đầu

Nếu tính năng nộp bài phải **commit và cấp biên nhận**, metric chỉ đếm HTTP 2xx có thể sai khi handler trả 200 sớm trước DB commit. Metric phải gắn với **điều kiện nghiệp vụ thực sự đã đáp ứng**.

### 16.3. Runbook

Một runbook cho sự cố «nộp rồi không thấy» có thể nêu: kiểm tra request ID → xác định commit theo submission ID → tra idempotency key → xem replica/cache → xác định biên nhận cần trả/khôi phục, không tự tạo submission thứ hai.

### 16.4. Phụ thuộc bên ngoài thất bại

Nếu dịch vụ email chết, bài nộp **có nên vẫn commit?** Thường điều đó có ích vì gửi email là side effect phụ, nhưng phải xác nhận nghiệp vụ. Outbox/queue giúp tách thông báo khỏi đường ghi chính; cần retry có giới hạn và consumer idempotent.

### 16.5. Sẵn sàng không chỉ là «server còn chạy»

CPU bình thường và health check 200 không bảo đảm bài nộp đang được commit, truy vấn được và không bị duplicate. Cần **kiểm tra đường critical user journey** cùng giám sát những phụ thuộc quan trọng.

## 17. Chọn kiến trúc theo trade-off

### 17.1. Monolith có module

Một tính năng nộp bài nhỏ có thể nằm trong một dịch vụ đơn khối với module/domain boundaries rõ. Ưu điểm: transaction cùng DB dễ tổ chức, deploy và debug ít thành phần hơn, chi phí vận hành thấp. Nhược điểm: nếu không có modularity, một thay đổi có thể ảnh hưởng rộng.

### 17.2. Microservices

Các dịch vụ độc lập có thể cho nhóm deploy/mở rộng theo domain, nhưng thêm các bài toán mạng, consistent communication, distributed tracing, version API và dữ liệu phân tán.

Không chọn microservices chỉ vì «phần mềm chuyên nghiệp phải chia nhỏ». Quyết định cần dựa vào **quy mô, ranh giới domain, năng lực vận hành và các invariants**.

### 17.3. Sự thay đổi mô hình làm đổi kiến trúc

Nếu thêm nộp **file lớn**, có thể cần object storage, URL upload ngắn hạn, trạng thái upload, quét file và cơ chế dọn upload chưa hoàn tất. Đó không chỉ là đổi `TEXT` thành `BYTEA` trong DB; UX, timeout, quyền và transaction cũng thay đổi.

### 17.4. Tránh trừu tượng hóa quá sớm

Tách policy `can_submit` thành hàm độc lập có thể dễ test và phù hợp khi nhiều nơi dùng quy tắc deadline. Nhưng tạo một plugin engine 15 lớp cho một use case chưa rõ tương lai có thể tăng công việc bảo trì. Thiết kế nên hỗ trợ **những chiều thay đổi có căn cứ**, không mọi kịch bản tưởng tượng.

## 18. ADR: lưu quyết định và lý do

**Architecture Decision Record** (ADR) lưu bối cảnh, phương án, quyết định và hệ quả đủ ngắn để người sau hiểu tại sao kiến trúc được chọn.

```text
ADR-007: UNIQUE request key + DB transaction cho nộp bài

Bối cảnh:
  Client retry sau timeout; không được tạo hai submission
  cho cùng logical request.

Phương án:
  A. Kiểm tra trùng trong RAM từng API instance.
  B. Distributed lock ở một cache.
  C. Unique constraint + transaction ở relational DB.

Quyết định:
  Chọn C cho MVP dựa trên DB hiện có.

Lý do:
  Constraint thực thi chung khi nhiều API instances ghi,
  gắn trực tiếp với trạng thái bền của submission.

Hệ quả:
  Phải định nghĩa key scope, payload conflict, retention,
  isolation và test đồng thời.

Xem lại khi:
  Submission được tách sang dịch vụ/kho dữ liệu mới.
```

### 18.1. ADR không phải chân lý bất biến

Khi ràng buộc đổi, tạo ADR thay thế và liên kết quyết định cũ. Không xóa lịch sử rồi giả vờ quyết định mới luôn hiển nhiên.

### 18.2. Dựa trên bằng chứng

Đo lượng request, yêu cầu transaction, dữ liệu có thể mất nếu timeout, chi phí vận hành và các failure modes. Tránh chọn công nghệ chỉ vì trào lưu hoặc vì đã quen dùng.

### 18.3. Những điều không nên đưa vào ADR

Không cần ADR riêng cho mọi biến cục bộ hay tên helper function. Nên ghi **quyết định có tác động đáng kể, khó đảo ngược hoặc có trade-off đáng nhớ**.

## 19. Definition of Ready và Definition of Done

### 19.1. Definition of Ready (nếu nhóm dùng)

Một công việc đủ rõ để bắt đầu có thể có mục tiêu, acceptance criteria, scope, phụ thuộc, rủi ro chưa giải quyết và một cách kiểm tra thành công. Đây là **quy ước nhóm**, không phải luật bắt buộc cho mọi cách làm Agile.

### 19.2. Definition of Done

Một thay đổi có thể được coi là hoàn thành khi:

1. Code được review, tích hợp và không để lại lỗi/đường debug không có chủ đích.
2. Tests quan trọng đi qua; security/privacy checks phù hợp được thực hiện.
3. API/schema/migration và các tài liệu bị ảnh hưởng được cập nhật.
4. CI tạo artifact tái lập và có thông tin phiên bản/commit.
5. Metrics, alert, runbook và đường rollback được xem xét.
6. Có bằng chứng đáp ứng acceptance criteria.
7. Trạng thái code-complete, deployed, released hay validated được phân biệt rõ.

### 19.3. Code complete, deployed, released và đạt outcome

**Code complete:** thay đổi đã viết/xét duyệt.

**Deployed:** phiên bản nằm ở một môi trường chạy.

**Released:** người dùng mục tiêu được bật quyền/nhìn thấy tính năng.

**Validated outcome:** số liệu/đánh giá cho thấy tính năng giải quyết mục tiêu người dùng.

Không nên gọi **PR đã merge** là **người dùng đã nhận được giá trị**.

## 20. Lập kế hoạch công việc và phân rã theo vertical slices

### 20.1. Tách theo khả năng mang giá trị

Thay vì chia công việc thuần theo «một tuần viết toàn DB, một tuần làm toàn API, một tuần làm toàn UI», nhóm có thể tạo **vertical slice nhỏ** đi qua đủ các lớp:

```text
Slice 1: học viên hợp lệ nộp một bài văn bản
    → giao diện tối thiểu
    → API + quyền
    → transaction DB
    → biên nhận
    → unit/integration/E2E tests

Slice 2: tra cứu lịch sử bài nộp
Slice 3: retry và conflict rõ ràng
Slice 4: giáo viên xem/chấm bài theo quyền
```

Slice nhỏ giúp tích hợp sớm và nhận phản hồi, nhưng **những ràng buộc an toàn trọng yếu không được bỏ qua** trong slice đầu tiên nếu slice ấy đã phục vụ người thật.

### 20.2. Ước lượng là dự báo, không là cam kết toán học

Ước lượng phụ thuộc độ rõ của yêu cầu, rủi ro tích hợp, kinh nghiệm nhóm và phụ thuộc bên ngoài. Một API trông đơn giản có thể tốn nhiều hơn vì concurrency, migration hoặc kiểm thử quyền.

### 20.3. Kế hoạch rủi ro

Một bảng đơn giản:

| Rủi ro | Tác động | Bằng chứng/giảm thiểu |
| --- | --- | --- |
| Không rõ thời điểm chấp nhận sát hạn | Tranh chấp bài hợp lệ | Chốt policy, test ranh giới thời gian |
| Retry tạo bài trùng | Sai báo cáo/chấm | Constraint + concurrent tests |
| Upload lớn vượt timeout | Mất tiến trình người học | Spike về upload streaming, giới hạn |
| Cache quyền cũ | Rò dữ liệu | Test authorization ở server |
| Migration lock bảng lớn | Gián đoạn nộp bài | Đánh giá plan migration, rollout |

### 20.4. Phụ thuộc kỹ thuật phải có thứ tự hợp lý

Định nghĩa contract trước khi hai nhóm cùng code frontend/backend giúp giảm mismatch. Nhưng có thể phát triển contract bằng **mẫu request/response** và review qua lại, không nhất thiết đợi một tài liệu hoàn hảo mới bắt đầu.

## 21. Cài đặt: biến một thiết kế thành mã dễ hiểu

Khi bắt đầu viết code, mục tiêu không chỉ là có output đúng cho một ví dụ. Mã cần **biểu diễn rõ chính sách, xử lý dữ liệu không hợp lệ, kiểm soát side effect và dễ sửa khi yêu cầu thay đổi**.

### 21.1. Tách phần thuần và phần tương tác hệ thống

Một mô hình đơn giản:

```text
HTTP handler
   ↓ parse request, identity, rate limit
Application service
   ↓ điều phối use case và transaction
Pure domain function
   ↓ kiểm tra deadline, trạng thái, giới hạn
Repository
   ↓ DB reads/writes
```

Hàm thuần không tự mở DB hay gọi giờ hệ thống nên **dễ test nhiều tổ hợp đầu vào**. Nhưng việc kiểm tra quyền dựa vào dữ liệu DB và quy tắc concurrent vẫn cần test ở mức tích hợp.

### 21.2. Không tối ưu hóa trước khi có bằng chứng

Viết giải pháp rõ ràng, đúng độ phức tạp phù hợp. Sau đó đo bottleneck. Một cấu trúc hash map giúp tra lookup có thể có ích; nhưng thêm cache không có invalidation vào chức năng quyền có thể tạo lỗi nghiêm trọng hơn lượng thời gian tiết kiệm.

### 21.3. Tránh «magic numbers»

Giới hạn `MAX_CONTENT_BYTES=4096` phải có tên, phạm vi cấu hình, lý do và test. Nếu một handler dùng 4096 byte và handler khác dùng 5000 ký tự, hệ thống có **hai hợp đồng khác nhau** khó phát hiện.

### 21.4. Thông báo lỗi phân biệt người dùng và vận hành

Client cần mã `CONTENT_TOO_LARGE` hoặc `ASSIGNMENT_CLOSED`. Log nội bộ có thể có request ID và chi tiết cần chẩn đoán, nhưng không chứa toàn bộ nội dung bài hay token.

## 22. Python minh họa: chính sách nộp bài độc lập hạ tầng

Ví dụ dưới đây chỉ hiện thực **quyết định nghiệp vụ cục bộ** theo giả định: bài hợp lệ nếu người học có quyền, assignment còn mở, thời điểm nhận của server **nhỏ hơn** deadline và nội dung UTF-8 không rỗng, không quá 4.096 byte. Nó **không tự giải quyết transaction, idempotency hay quyền ở DB**.

```python
from dataclasses import dataclass
from datetime import datetime


MAX_CONTENT_BYTES = 4096


@dataclass(frozen=True)
class SubmissionDecision:
    allowed: bool
    error_code: str | None = None


def decide_submission(
    *,
    enrolled: bool,
    assignment_open: bool,
    now: datetime,
    deadline: datetime,
    content: str,
) -> SubmissionDecision:
    if now.utcoffset() is None or deadline.utcoffset() is None:
        raise ValueError("now và deadline phải có múi giờ")

    if not enrolled:
        return SubmissionDecision(False, "NOT_ENROLLED")

    if not assignment_open:
        return SubmissionDecision(False, "ASSIGNMENT_CLOSED")

    # Hợp đồng minh họa dùng khoảng nửa mở [open_at, deadline).
    if now >= deadline:
        return SubmissionDecision(False, "ASSIGNMENT_CLOSED")

    if not content.strip():
        return SubmissionDecision(False, "CONTENT_EMPTY")

    if len(content.encode("utf-8")) > MAX_CONTENT_BYTES:
        return SubmissionDecision(False, "CONTENT_TOO_LARGE")

    return SubmissionDecision(True)
```

### 22.1. Vì sao truyền `now` từ ngoài?

Nếu hàm gọi `datetime.now()` trực tiếp, test sát deadline trở nên phụ thuộc thời gian chạy, khó tái lập. Truyền thời điểm có nhận dạng múi giờ vào hàm giúp thử **trước, đúng và sau hạn** mà không dùng sleep hoặc sửa đồng hồ máy.

### 22.2. Byte khác ký tự

`len(content)` đếm phần tử chuỗi Python theo code points, trong khi `len(content.encode("utf-8"))` tính số byte UTF-8. Nếu hợp đồng giới hạn **byte lưu/truyền**, hai đại lượng có thể khác nhau với tiếng Việt.

### 22.3. Trả mã lỗi ổn định

`SubmissionDecision` không chứa thông báo phụ thuộc ngôn ngữ. API có thể ánh xạ mã lỗi sang HTTP status và bản dịch thích hợp. Nếu cần che sự tồn tại của assignment khỏi người không có quyền, **handler authorization** vẫn phải được thiết kế đúng.

### 22.4. Giới hạn của ví dụ

Hàm không xác minh dữ liệu `enrolled` có thật, không chống race khi assignment bị khóa và không tạo submission. Đó là chủ ý của việc **tách logic thuần khỏi phần tương tác với DB**; tính đúng end-to-end cần nhiều mức kiểm thử.

### 22.5. Tránh lạm dụng abstraction

Một dataclass nhỏ giúp trả hai trường rõ nghĩa. Nếu chỉ có hai điều kiện đơn giản, một hàm trả boolean có thể đủ; không tạo hierarchy class/phần mềm plugin phức tạp chỉ để «trông enterprise».

## 23. Git và lịch sử thay đổi có thể truy vết

Hệ thống quản lý phiên bản giúp nhóm hiểu **ai đã thay đổi gì, tại sao, ở phiên bản nào** và phối hợp mà không làm mất lịch sử.

### 23.1. Một vòng thay đổi điển hình

```text
Issue với mục tiêu/AC
    ↓
Branch hoặc một thay đổi nhỏ trên trunk theo quy trình
    ↓
Commit có phạm vi rõ
    ↓
Pull request / code review
    ↓
CI chạy lint/build/tests
    ↓
Merge theo policy
    ↓
Tạo artifact và deploy theo kế hoạch
```

### 23.2. Commit nên diễn đạt được ý định

Ví dụ tốt hơn «fix»:

```text
feat(submissions): reject duplicate request keys with conflicting payload
test(submissions): cover retry after lost response
docs(api): describe submission receipt and deadline policy
```

Không phải mọi dự án dùng cùng quy ước commit. Quan trọng là **diff và commit message giúp truy lại mục đích thay đổi**.

### 23.3. Diff nhỏ có thể review tốt hơn

Một PR vừa đổi schema, vừa refactor toàn bộ auth, vừa thay UI theme dễ tạo rủi ro bỏ sót. Nếu có thể, tách thay đổi độc lập để reviewer kiểm tra **invariants, migration, API compatibility và test** theo phạm vi cụ thể.

### 23.4. Đừng commit bí mật hoặc dữ liệu nhạy cảm

Mật khẩu DB, private key, access token và dữ liệu thật của học viên không thuộc source control. Nếu đã bị commit, xóa ở commit mới **không làm bí mật trở lại an toàn**; cần quy trình thu hồi/rotation và kiểm tra lịch sử/artifact.

### 23.5. Merge conflict là vấn đề ngữ nghĩa

Một công cụ có thể ghép văn bản thành công nhưng vô tình bỏ một nhánh kiểm tra quyền. Sau khi giải quyết conflict, cần **đọc lại code và chạy test liên quan**; không chỉ tin rằng Git không báo conflict nữa.

### 23.6. Branch strategy không làm nên chất lượng

Trunk-based, feature branches hoặc release branches đều có trade-off. Thứ bảo vệ chất lượng là **thay đổi có kiểm soát, review, CI, khả năng tái tạo và quy trình phát hành** phù hợp sản phẩm.

## 24. Code review như một công cụ bảo vệ bất biến

Review không phải nghi thức để tìm lỗi chính tả trong code. Người review cần đặt các câu hỏi:

- Thay đổi giải quyết đúng yêu cầu/AC nào?
- Các trạng thái lỗi/timeouts/concurrent requests đã được xử lý?
- API có phá tương thích? Migration chạy được với bản cũ?
- Quyền truy cập nằm ở đâu và có test phủ các trường hợp từ chối?
- Có thêm secret/log nhạy cảm hoặc dependency không đáng tin?
- Hàm có quá nhiều trách nhiệm, abstraction có quá rộng không?
- Test đang kiểm tra hành vi hay chỉ lặp lại cách code triển khai?
- Khi production gặp lỗi, cách quan sát và rollback là gì?

### 24.1. Kiểm thử không thay review

Test có thể không bao phủ một lỗ hổng quyền chưa được nghĩ tới. Review có thể phát hiện một **giả định sai về nghiệp vụ** ngay cả khi 100% tests hiện tại qua.

### 24.2. Review không thay kiểm thử

Đọc code bằng mắt khó đảm bảo không có lỗi race hoặc hồi quy. Sự kết hợp review, test và dữ liệu vận hành thường mạnh hơn từng hoạt động riêng lẻ.

### 24.3. Không biến style thành rào cản chính

Những kiểm tra có thể tự động như định dạng/lint nên được chạy tự động. Thời gian review của con người nên tập trung **tính đúng, rủi ro, thiết kế và khả năng bảo trì**.

## 25. Build, dependencies và tính tái lập

Source code thường dựa vào compiler/interpreter, package manager, thư viện, hệ điều hành và cấu hình. Hai developer có cùng file source nhưng môi trường khác nhau có thể tạo hành vi khác nếu phiên bản phụ thuộc không được kiểm soát.

### 25.1. Dependency manifest và lockfile

Một manifest nêu dependencies; lockfile thích hợp cố định những phiên bản/metadata đã được resolve. Không phải mọi ngôn ngữ hay package manager dùng cùng định dạng hoặc cùng mức độ bảo đảm.

### 25.2. Build artifact

Một artifact có thể là package, container image hoặc binary. Nên gắn **version/commit, cấu hình build không nhạy cảm và nguồn tạo artifact** để xác định đúng bản code đang chạy trong production.

### 25.3. Reproducible build và deterministic build

Một **reproducible build** đúng nghĩa hướng tới khả năng tạo artifact cùng kết quả từ đầu vào/điều kiện được định nghĩa. Chỉ có lockfile **chưa bảo đảm bit-for-bit reproducibility** vì còn compiler, timestamp, môi trường và nguồn dependency.

### 25.4. Chuỗi cung ứng phần mềm

Dependency bị xâm phạm, artifact tải từ nguồn không tin cậy hoặc pipeline có quyền quá rộng đều có thể gây sự cố. Cần kiểm soát quyền CI, nguồn package, vulnerability advisories, cập nhật dependency và cơ chế xác minh artifact theo rủi ro.

### 25.5. Cấu hình khác code

Địa chỉ DB, giới hạn tải, feature flag và secret thuộc những nhóm cấu hình có mức nhạy cảm khác nhau. **Không commit production secrets**; cũng đừng để một biến môi trường không được kiểm soát âm thầm đổi nghĩa nghiệp vụ.

## 26. Verification và validation: hai câu hỏi khác nhau

**Verification:** «Chúng ta đã xây phần mềm **đúng theo đặc tả** chưa?»

**Validation:** «Phần mềm được xây có **giải quyết nhu cầu thực sự của người dùng** không?»

Ví dụ: một ứng dụng chỉ cho nộp file ảnh đúng như tài liệu kỹ thuật đã duyệt. Test cho upload ảnh đều qua. Nhưng phần lớn học viên cần nộp file PDF, nên sản phẩm **không phù hợp nhu cầu**, dù việc cài đặt theo tài liệu là chính xác.

### 26.1. Verification thường sử dụng

- Code review và static analysis.
- Unit/integration/contract/system tests.
- Kiểm tra ràng buộc dữ liệu và bảo mật.
- So sánh hành vi với acceptance criteria.
- Đo độ trễ/tải theo NFR.

### 26.2. Validation thường sử dụng

- Quan sát người học thực hiện nhiệm vụ.
- Usability tests và accessibility feedback.
- Đánh giá sản phẩm với stakeholders.
- Thử nghiệm/phát hành giới hạn có số liệu outcome.
- Phân tích hỗ trợ người dùng và vấn đề phát sinh.

### 26.3. Một test qua không chứng minh yêu cầu ban đầu đúng

Nếu test được viết trực tiếp từ một giả định sai, nó có thể **củng cố sai lầm**. Đó là lý do cần review requirement với người dùng, đo hành vi thực tế và đặt câu hỏi «chúng ta đang đo đúng điều gì?».

## 27. Các tầng kiểm thử và điều mỗi tầng bảo vệ

Một mô hình thường gọi là **test pyramid** nhắc rằng nhiều kiểm tra nhỏ, nhanh, đáng tin có thể bổ trợ một số ít kiểm tra tích hợp/end-to-end đắt hơn.

```text
               /-----------------------\
              /      End-to-end         \
             /---------------------------\
            / Integration / API Contract  \
           /-------------------------------\
          /          Unit tests              \
         /-----------------------------------\
```

Đây là **heuristic**, không phải tỷ lệ bắt buộc. Một hệ xử lý dữ liệu phụ thuộc DB mạnh có thể cần nhiều integration tests hơn một thư viện toán học thuần.

### 27.1. Unit test

Kiểm tra một đơn vị logic nhỏ, thường cô lập khỏi DB/mạng để chạy nhanh và tái lập. Ví dụ `decide_submission` ở mục 22.

### 27.2. Integration test

Kiểm tra nhiều thành phần kết hợp: API + DB + transaction, migration thật, unique constraint, auth policy, outbox hoặc worker. Nó cần môi trường sát điều kiện thực hơn unit test.

### 27.3. Contract test

Kiểm tra những thỏa thuận giữa producer và consumer: schema request/response, status code, kiểu dữ liệu và tính tương thích. Khi frontend và backend phát hành độc lập, contract tests giúp phát hiện phá vỡ giao diện trước production.

### 27.4. End-to-end (E2E)

Mô phỏng hành trình thật: đăng nhập học viên → mở assignment → nhập nội dung → nộp → nhận biên nhận → tìm lại submission. Nó phát hiện lỗi phối hợp UI/API/DB mà unit test không thấy, nhưng có thể **chậm và dễ flake** nếu lệ thuộc timing, UI selectors hoặc dịch vụ ngoài.

### 27.5. Exploratory testing

Người kiểm thử thử thao tác không dự báo đầy đủ trong test cases: nhấn nhiều lần, đổi tab, tắt mạng, tải lại trang, dùng bàn phím/screen reader. Kiểm thử khám phá giúp **phát hiện lớp vấn đề chưa được viết thành test**.

### 27.6. Static analysis và code scanning

Type checking, lint, dependency vulnerability scanning, secret scanning và SAST có thể bắt một số lỗi mà không cần chạy hệ thống. Nhưng **không có công cụ tĩnh nào tự bảo đảm toàn bộ nghiệp vụ đúng hoặc không còn lỗ hổng**.

## 28. Unit test cho chính sách nộp bài

Với hàm `decide_submission` ở mục 22, có thể dùng `unittest` trong Python. Các test dưới đây minh họa tình huống trước/đúng/sau deadline, quyền và giới hạn byte.

```python
import unittest
from datetime import datetime, timedelta, timezone

# Giả sử decide_submission và MAX_CONTENT_BYTES từ module domain
# ở mục 22 đã được import vào môi trường test.


class SubmissionPolicyTest(unittest.TestCase):
    def setUp(self):
        self.deadline = datetime(2026, 11, 30, 17, 0, tzinfo=timezone.utc)
        self.base = {
            "enrolled": True,
            "assignment_open": True,
            "deadline": self.deadline,
            "content": "Bài giải hợp lệ",
        }

    def test_valid_before_deadline(self):
        result = decide_submission(
            **self.base,
            now=self.deadline - timedelta(microseconds=1),
        )
        self.assertTrue(result.allowed)

    def test_exactly_at_deadline_is_closed(self):
        result = decide_submission(**self.base, now=self.deadline)
        self.assertFalse(result.allowed)
        self.assertEqual(result.error_code, "ASSIGNMENT_CLOSED")

    def test_missing_enrollment(self):
        args = dict(self.base, enrolled=False)
        result = decide_submission(**args, now=self.deadline - timedelta(days=1))
        self.assertEqual(result.error_code, "NOT_ENROLLED")

    def test_unicode_byte_limit(self):
        args = dict(self.base, content="đ" * (MAX_CONTENT_BYTES // 2 + 1))
        result = decide_submission(**args, now=self.deadline - timedelta(days=1))
        self.assertEqual(result.error_code, "CONTENT_TOO_LARGE")

    def test_empty_whitespace(self):
        args = dict(self.base, content=" \n\t")
        result = decide_submission(**args, now=self.deadline - timedelta(days=1))
        self.assertEqual(result.error_code, "CONTENT_EMPTY")

    def test_naive_datetime_rejected(self):
        args = dict(self.base)
        with self.assertRaises(ValueError):
            decide_submission(
                **args,
                now=datetime(2026, 11, 30, 16, 0),
            )


# Không có test runner được thực thi trong quá trình soạn bài.
# Nếu đặt vào file, chạy theo công cụ test của dự án.
```

### 28.1. Vì sao không dùng sleep?

Test chờ thời gian thực dễ chậm/flaky. Truyền `now` cụ thể vào hàm cho phép test **ranh giới chính xác** mà không phụ thuộc lịch scheduler hoặc tốc độ máy.

### 28.2. Test không cần kết nối DB để kiểm tra pure policy

Điều này giảm thời gian phản hồi của CI và giúp xác định lỗi ở rule hay ở đường lưu trữ. Nhưng test này **chưa chứng minh** hai request đồng thời không ghi trùng ở DB.

### 28.3. Test tên phải nêu hành vi

`test_exactly_at_deadline_is_closed` diễn đạt hợp đồng rõ hơn `test_submit2`. Khi policy đổi sang cho phép nộp đúng tại deadline, test sẽ báo thay đổi ý nghĩa và buộc nhóm review.

### 28.4. Test UTF-8 theo byte

Một chữ `"đ"` chiếm nhiều byte UTF-8. Bộ test dùng chuỗi lặp để bảo đảm limit tính bằng byte, chứ không âm thầm chuyển thành giới hạn code points.

### 28.5. Không thể coi minh họa là test suite production

Cần thêm trường hợp deadline trước thời điểm mở, trạng thái assignment bị đóng, nội dung ký tự kết hợp, xử lý giá trị null tại API boundary và những điều kiện cạnh tranh ở tầng dữ liệu.

## 29. Integration test cho transaction và idempotency

Những lỗi **race condition** có thể chỉ xuất hiện khi nhiều request và transaction tương tác:

```text
Request A: kiểm tra key "req-001" chưa tồn tại.
Request B: kiểm tra key "req-001" chưa tồn tại.
Request A: insert submission.
Request B: insert submission.
```

Nếu chỉ kiểm tra bằng code mà không có unique constraint, cả A và B có thể insert. Với constraint đúng và transaction xử lý xung đột đúng, ta kỳ vọng **một logical request tạo tối đa một submission**.

### 29.1. Các trường hợp integration cần kiểm tra

1. Một request hợp lệ tạo một hàng và trả biên nhận.
2. Retry cùng key/cùng payload trả kết quả tương ứng, không tạo hàng mới.
3. Cùng key/payload khác tạo conflict và không ghi đè bài đã nộp.
4. Hai request đồng thời cùng key không tạo hai bản ghi.
5. Transaction lỗi trước commit không trả biên nhận đã được chấp nhận.
6. DB commit nhưng response bị mất: retry/lookup tìm lại đúng lần nộp.
7. Bài bị đóng trong một cuộc đua với request nộp: kết quả phù hợp chính sách thời điểm/transaction.
8. Outbox event được tạo cùng commit; rollback không phát event tương ứng như đã chấp nhận.
9. Consumer nhận event trùng không gửi hai thông báo ngoài ý định.

### 29.2. Dùng DB thật cho ràng buộc DB

Mock repository có thể kiểm tra application flow nhưng **không mô phỏng chính xác unique constraint, isolation, deadlock, migration hoặc lock**. Nếu tính đúng phụ thuộc vào DB, cần integration test với một hệ quản trị/phiên bản phù hợp.

### 29.3. Reset dữ liệu kiểm thử

Test tích hợp phải có dữ liệu biết trước và cơ chế dọn sau test: rollback transaction hoặc schema/database cô lập. Không dùng database production làm nơi thử thao tác insert/xóa nộp bài.

### 29.4. Concurrency test có thể không tái tạo mọi lịch

Một thử nghiệm hai thread qua không chứng minh không còn race ở mọi schedule. Kết hợp **DB constraints/thuộc tính giao dịch**, test đồng thời lặp lại và reasoning về invariant mạnh hơn chỉ dựa vào timing may mắn.

### 29.5. Thứ tự failover và retry

Khi DB/leader failover sau commit, idempotency key/result phải nằm trong **trạng thái bền được bảo toàn theo hợp đồng**. Nếu lưu chỉ ở cache tạm và mất cache khi failover, người dùng có thể gặp duplicate dù unit tests đã qua.

## 30. Contract test và thay đổi API

Một backend có thể vô tình đổi field:

```json
{
  "submissionId": "sub-9001"
}
```

trong khi frontend đang đọc `submission_id`. Cả hai có thể build thành công riêng lẻ nhưng thất bại khi kết hợp.

### 30.1. Contract là hành vi và dữ liệu

Không chỉ tên field, mà còn:

- Trạng thái HTTP, mã lỗi và cấu trúc lỗi.
- Kiểu/nullable của field.
- Định nghĩa timestamp và múi giờ.
- Hành vi duplicate/retry.
- Quyền và phân trang.
- Những trường hợp biên quan trọng.

### 30.2. Consumer-driven contract

Frontend hoặc service consumer có thể định nghĩa kỳ vọng tối thiểu về response, rồi provider kiểm tra nó. Đây là một phương án, không phải cách duy nhất. Dù có contract tests, vẫn cần integration test cho **logic DB và business invariants**.

### 30.3. Thêm field có thể tương thích

Nếu client bỏ qua trường không biết, thêm `receipt_version` có thể tương thích. Nhưng một số client validate schema chặt sẽ từ chối field mới; cần kiểm tra **hợp đồng thực tế của consumer**.

### 30.4. Breaking changes cần kế hoạch

Nếu thay đổi `status="SUBMITTED"` thành `status="RECEIVED"`, đó có thể là breaking change đối với client dùng enum cũ. Chiến lược có thể là phát hành song song, deprecation, version hoặc migration phối hợp, tùy yêu cầu.

### 30.5. Không chỉ test happy-path schema

Một contract test chỉ cho response 201 không phát hiện việc API bỗng trả 200 cho duplicate, 409 cho payload khác nhưng không có error code, hoặc 500 khi token hết hạn. Kiểm chứng các **đường mà consumer cần xử lý**, không phải mọi biến thể ngẫu nhiên.

## 31. E2E testing: kiểm tra một hành trình người dùng

Giả sử một học viên đã có quyền và bài còn hạn:

```text
Mở trang khóa học
    ↓
Mở bài tập
    ↓
Nhập nội dung
    ↓
Nhấn Nộp bài
    ↓
Thấy trạng thái Đang gửi
    ↓
Nhận biên nhận đã commit
    ↓
Tải lại trang
    ↓
Tra cứu đúng bài nộp
```

### 31.1. Điều E2E phát hiện tốt

- Frontend gọi sai API hoặc serialize sai trường.
- Cookie/session không được gửi đúng.
- Trạng thái loading không được tắt sau lỗi.
- Biên nhận hiển thị nhưng trang lịch sử không tìm thấy.
- Sai đường dẫn/tên file build/config.

### 31.2. Vì sao E2E dễ không ổn định?

E2E thường liên quan browser, mạng, backend, DB, job bất đồng bộ và dữ liệu test. Chờ một khoảng cố định như «sleep 3s» có thể **quá ngắn khi máy chậm và quá lâu khi máy nhanh**. Tốt hơn là chờ **điều kiện nghiệp vụ/element state cụ thể** với timeout.

### 31.3. Không dùng dữ liệu production không kiểm soát

Test E2E cần tài khoản/tài nguyên riêng, không tự ghi bài vào khóa thật của học viên. Có thể dùng môi trường staging với dữ liệu tổng hợp và credentials có quyền tối thiểu.

### 31.4. Test ít nhưng chất lượng

Một vài hành trình trọng yếu ổn định thường hữu ích hơn hàng nghìn E2E test quá chi tiết, dễ vỡ khi UI thay đổi nhỏ. Quyết định tỷ lệ phải dựa vào **rủi ro và kiến trúc**.

## 32. Usability, accessibility và kiểm chứng với người dùng

Một sản phẩm có API đúng vẫn có thể không usable nếu học viên **không biết khi nào thao tác đã được xác nhận** hoặc người dùng bàn phím không thể bấm nút gửi.

### 32.1. Các trạng thái UX quan trọng

```text
READY        → sẵn sàng nhập/nộp
SUBMITTING   → đang gửi, chưa được server xác nhận
CONFIRMED    → đã nhận biên nhận theo hợp đồng
UNKNOWN      → timeout sau khi gửi, cần tra cứu kết quả
FAILED       → lỗi xác định, có hướng dẫn xử lý
```

Đây là một state machine minh họa; ứng dụng có thể có **DRAFT_SAVED_LOCAL** riêng khi hỗ trợ offline. Không gọi `UNKNOWN` là thất bại chắc chắn nếu server có thể đã commit.

### 32.2. Accessibility

Cân nhắc:

- Nhãn form rõ, lỗi gắn với trường tương ứng.
- Điều khiển bằng bàn phím, focus order hợp lý.
- Screen reader nhận được trạng thái đang gửi/thành công/lỗi.
- Màu sắc không phải tín hiệu duy nhất.
- Nội dung lỗi có cách khắc phục.
- Giao diện còn sử dụng được khi zoom và màn hình nhỏ.

### 32.3. Validation bằng thử nghiệm

Cho một nhóm học viên đại diện thử nộp bài, nhận biên nhận, mất mạng và tìm lại bài. Quan sát chỗ họ nhầm, phỏng vấn ngắn và đo hành động hoàn thành. **Số liệu E2E test qua không tự chứng minh người thật hiểu giao diện**.

### 32.4. Ngôn ngữ của hệ thống phải đúng

«Đã lưu trên thiết bị», «Đang đồng bộ», «Đã gửi và được xác nhận» là những mức khác nhau. Một dấu ✓ không có giải thích có thể làm học viên tưởng bài đã được server nhận trước hạn, gây tranh chấp sau đó.

## 33. Kiểm thử phi chức năng: không chỉ có đúng kết quả

### 33.1. Performance testing

Đo **response time**, throughput, số request đồng thời, I/O, CPU, memory và mức bão hòa. Không dùng một lần chạy trên laptop để suy luận p99 ở production.

### 33.2. Load testing

Mô phỏng một workload đại diện: đợt cao điểm 10 phút trước hạn nộp, lượng request và kích thước payload có phân phối giả định rõ.

Phải bao gồm cả **tỷ lệ thành công có commit**, không chỉ số request mỗi giây. Nếu throughput cao vì hệ thống trả 500 rất nhanh, đó không phải kết quả tốt.

### 33.3. Stress testing

Tăng tải vượt mức mục tiêu để xem hệ thống bắt đầu suy giảm thế nào, có từ chối có kiểm soát, giữ dữ liệu an toàn và phục hồi sau khi tải giảm không.

### 33.4. Soak testing

Giữ tải liên tục đủ lâu để phát hiện memory leak, queue backlog, connection leak, storage tăng bất thường hoặc lỗi định kỳ theo lịch.

### 33.5. Resilience testing

Mô phỏng DB/queue/email provider timeout, mất phản hồi sau commit, restart instance và network partition **trong môi trường được phép**. Xem API có fail theo hợp đồng, không trả biên nhận giả và có phục hồi được không.

### 33.6. Security testing

Kiểm tra quyền truy cập từng đối tượng, đầu vào không tin cậy, rate limit, secret scanning, dependency risks và các abuse cases theo threat model. Một báo cáo scanner sạch không đồng nghĩa không còn lỗ hổng logic.

### 33.7. Compatibility

Nếu nền tảng dùng web/mobile, thử những phiên bản trình duyệt và client còn được hỗ trợ. Thay schema/API cần cân nhắc **client cũ đang hoạt động**, không chỉ bản mới nhất.

## 34. SLO, SLI và ngân sách lỗi

**Service Level Indicator (SLI)** là một thước đo hành vi dịch vụ. **Service Level Objective (SLO)** là mục tiêu cho SLI trong một khoảng thời gian. Một **Service Level Agreement (SLA)** là thỏa thuận có thể mang tính hợp đồng, khác với chỉ số kỹ thuật nội bộ.

### 34.1. Định nghĩa request thành công

Với API nộp bài, ta có thể chọn:

\[
\operatorname{SuccessRate} =
\frac{\text{lượt nộp hợp lệ được xác nhận commit theo hợp đồng}}
     {\text{tổng lượt nộp hợp lệ được tính trong phạm vi SLI}}.
\]

Đây là một **định nghĩa mẫu**, cần quy tắc rõ cho duplicate retry, request bị từ chối đúng policy và request hủy do client. Không nên để thay đổi cách đếm làm số SLI «đẹp hơn» mà dịch vụ không thực sự tốt hơn.

### 34.2. Error budget

Giả sử SLO thành công `99.9%` trong 30 ngày theo một đơn vị request phù hợp. Phần lỗi cho phép theo mô hình đó là `0.1%` của số request được tính.

Với `100000` request hợp lệ trong cửa sổ, 0.1% tương ứng **100 lượt lỗi** theo chỉ số đó. Đây là phép tính minh họa; cách tính thực tế có thể dựa vào số request, thời gian hoặc các điều kiện khác.

### 34.3. Phát hành khi ngân sách lỗi đang cạn

Nhóm có thể giảm tốc phát hành các thay đổi rủi ro để tập trung khôi phục độ tin cậy khi error budget gần hết. Đây là **cơ chế ra quyết định**, không phải một định luật rằng phải ngừng mọi sửa lỗi khi SLO bị vi phạm.

### 34.4. Chỉ số phi kỹ thuật

Ngoài latency/availability, theo dõi **tỷ lệ học viên tự hoàn thành việc nộp bài**, số ticket phải xử lý thủ công, thời gian giải quyết khiếu nại và mức hài lòng. Những kết quả này giúp validation rằng sản phẩm mang lại giá trị.

## 35. CI: tích hợp liên tục để phát hiện sai lệch sớm

**Continuous integration (CI)** là thực hành tích hợp thay đổi thường xuyên và kiểm chứng tự động, giúp phát hiện xung đột sớm.

```mermaid
flowchart LR
    C["Commit / PR"] --> F["Format + Lint + Type check"]
    F --> UT["Unit tests"]
    UT --> IT["Integration + Contract tests"]
    IT --> SEC["Security/Dependency checks"]
    SEC --> B["Build artifact có version"]
    B --> R["Review / merge gate"]
```

Thứ tự cụ thể có thể chạy song song để tiết kiệm thời gian; sơ đồ cho thấy các bước kiểm chứng, không bắt buộc mọi công cụ chờ nhau.

### 35.1. Test phải chạy tái lập

Một CI đáng tin cần hạn chế dependencies không kiểm soát, dữ liệu test không ổn định, mạng bên ngoài, time zone mặc định và timing ngẫu nhiên. Khi test flake, không nên chỉ **retry đến khi xanh** rồi bỏ qua.

### 35.2. Fast feedback trước expensive tests

Type/lint/unit tests có thể chạy sớm; E2E/load tests có thể chạy theo nhánh/cadence phù hợp. Nhưng các kiểm tra quan trọng cho một rủi ro cụ thể không được bỏ hoàn toàn vì «pipeline cần nhanh».

### 35.3. Test report là bằng chứng, không chỉ màu xanh

Cần biết đã chạy những test nào, trên commit/artifact nào, kết quả ra sao, thời gian và môi trường. Một đèn xanh của pipeline cũ trên commit khác không chứng minh bản đang deploy đã được kiểm tra.

### 35.4. Pipeline có quyền nhạy cảm

CI có thể đọc secrets, build artifacts và deploy. Phân quyền riêng cho job từ PR chưa tin cậy, pin dependency/công cụ khi cần, không in token vào log và tách môi trường build/test với production.

### 35.5. Thất bại CI phải có đường xử lý

Khi một test đỏ, nhóm phân loại: lỗi tính năng, test flaky, hạ tầng tạm lỗi hay thay đổi hợp đồng hợp lệ cần cập nhật. Không sửa test chỉ để né lỗi mà chưa hiểu nguyên nhân.

## 36. Continuous delivery, continuous deployment và release

Ba khái niệm thường bị trộn lẫn:

- **Continuous integration:** tích hợp code thường xuyên và kiểm chứng tự động.
- **Continuous delivery:** duy trì phần mềm ở trạng thái **có thể phát hành theo quy trình tin cậy**, nhưng có thể vẫn có bước phê duyệt/quyết định triển khai thủ công.
- **Continuous deployment:** những thay đổi vượt các kiểm tra được tự động đưa tới môi trường phục vụ theo policy, không cần quyết định thủ công cho mỗi lần.

Không phải sản phẩm nào cũng nên bật continuous deployment hoàn toàn. Một hệ thống thi cử đang trong tuần thi quan trọng có thể yêu cầu **cửa sổ phát hành và phê duyệt đặc biệt**.

### 36.1. Phân biệt deploy và release

**Deploy:** phiên bản code mới được cài/khởi chạy trong môi trường.

**Release:** khả năng được đưa tới nhóm người dùng mục tiêu, có thể qua feature flag, entitlement hoặc cấu hình.

Một tính năng có thể **đã deploy nhưng chưa được bật**. Ngược lại, bật flag có thể release một khả năng đã deploy từ trước mà không cần build mới.

### 36.2. Artifact bất biến

Một đường triển khai đáng tin thường dùng **cùng artifact đã test** khi chuyển staging sang production, thay vì build lại từ đầu với dependencies có thể thay đổi. Cấu hình môi trường vẫn cần quản lý riêng và phải được kiểm chứng.

### 36.3. Môi trường staging không phải production thu nhỏ hoàn hảo

Staging có thể không có tải, dữ liệu, network topology hoặc quyền giống production. Test ở staging giảm rủi ro nhưng **không chứng minh mọi tình huống ở production**. Vì thế còn cần progressive rollout và observability.

### 36.4. Phát hành cần một giả thuyết và một đường lui

Trước release: thay đổi này mang lại gì? Kiểm tra qua những chỉ số nào? Nếu error rate hoặc duplicate tăng, làm sao **dừng rollout/rollback** an toàn?

## 37. Những chiến lược triển khai giảm rủi ro

| Chiến lược | Cách hoạt động khái niệm | Điều cần chú ý |
| --- | --- | --- |
| Rolling update | Thay từng nhóm instance | Nhiều version cùng chạy; API/schema phải tương thích |
| Blue–green | Hai môi trường, đổi hướng traffic | Cơ sở dữ liệu/trạng thái chung có thể không dễ rollback |
| Canary | Một phần traffic dùng bản mới | Mẫu traffic có đại diện không, khi nào dừng |
| Feature flag | Bật/tắt hành vi ở runtime theo policy | Độ phức tạp nhánh, cleanup, entitlement/security |
| Ring-based rollout | Theo nhóm nội bộ → pilot → nhiều người | Cần theo dõi theo nhóm, khả năng phản hồi |

### 37.1. Canary và chỉ số quan sát

Ví dụ giả định:

```text
Giai đoạn A: 5% học viên trong nhóm thử.
    → theo dõi lỗi, p95 latency, biên nhận, duplicate.
Giai đoạn B: 25% nếu các điều kiện xác nhận đạt.
Giai đoạn C: 100% và tiếp tục giám sát.
```

Những tỷ lệ này **chỉ minh họa**, không phải quy tắc chung. Nếu traffic ở 5% quá nhỏ để phát hiện lỗi hiếm, nhóm cần xét **thời lượng/độ tin cậy thống kê** trước khi mở rộng.

### 37.2. Stop condition

Nên định nghĩa trước một số điều kiện tạm dừng rollout: tỷ lệ nộp thất bại tăng vượt ngưỡng, có duplicate confirmed submissions, p99 tăng bất thường hoặc phát hiện lỗ hổng quyền.

Không nên đợi đến khi người dùng khiếu nại hàng loạt mới quyết định «có lẽ nên rollback».

### 37.3. Rollback không luôn là đảo ngược một nút

Code có thể rollback nhưng một migration đã **xóa cột/dữ liệu**, hoặc phiên bản mới đã phát sự kiện/side effect không thể thu hồi. Những thay đổi schema và nghiệp vụ cần **kế hoạch rollback hoặc forward fix có kiểm chứng**.

### 37.4. Freeze window có điều kiện

Trong giai đoạn thi lớn, nhóm có thể giảm những thay đổi không khẩn cấp nhưng vẫn cho phép hotfix có kiểm soát. Điều quan trọng là **biết rủi ro và quy trình xử lý ngoại lệ**, không phải ngừng bảo trì tuyệt đối.

## 38. Migration tương thích: expand–migrate–contract

Một thay đổi schema có thể cần chạy trong lúc **phiên bản ứng dụng cũ và mới tồn tại cùng lúc**.

### 38.1. Sai lầm thường gặp

Tại phút triển khai, đổi tên cột `student_id` thành `learner_id` bằng migration phá vỡ, rồi rollout code trong 20 phút. Trong thời gian đó, một số instance cũ vẫn đọc `student_id` và bắt đầu lỗi.

### 38.2. Expand

Thêm trường/cấu trúc mới mà **chưa xóa phần cũ**:

```text
Schema trước: student_id
Schema expand: student_id + learner_id
```

Chuyển code để có khả năng ghi/đọc tương thích theo thiết kế; có thể cần **dual write** với giới hạn rõ, trigger hoặc adapter, tùy DB.

### 38.3. Migrate

Backfill dữ liệu cũ, theo dõi sự nhất quán, đổi các đường đọc sang field mới khi đủ điều kiện, kiểm tra các job/report/client còn phụ thuộc schema cũ.

### 38.4. Contract

Sau khi mọi consumer đã chuyển và dữ liệu được xác nhận, mới xóa field/logic cũ. Việc xóa có thể không đảo ngược được nếu dữ liệu đã bị mất; cần backup/rollback policy rõ.

### 38.5. Rủi ro dual write

Ghi hai nơi mà không có transaction/guarantee phù hợp có thể khiến hai cột/nguồn **không nhất quán**. Không coi dual write là «đơn giản, lúc nào cũng an toàn». Cần xem cùng DB transaction hay hai service riêng và làm sao kiểm tra/khôi phục sai lệch.

### 38.6. Migration lớn

Với bảng có hàng triệu hàng, backfill theo batch có thể tránh lock/tải lớn. Cần xem transaction size, thứ tự batch, retry, index và khả năng resume; không chạy một lệnh dài trong production mà không đo ảnh hưởng.

## 39. Feature flags, configuration và rollout

Feature flag có thể giúp **deploy trước, release sau**, hoặc tắt đường mới nhanh khi xảy ra sự cố.

### 39.1. Các loại flag khác nhau

- **Release flag:** bật dần tính năng mới.
- **Operational flag:** chọn fallback hoặc tắt tác vụ có rủi ro.
- **Experiment flag:** phân nhóm thử nghiệm có mục tiêu đo lường.
- **Permission/entitlement:** ai có quyền sử dụng chức năng; thường yêu cầu cơ chế quyền riêng.

### 39.2. Flag không thay authorization

Nếu UI ẩn nút nộp bài sau hạn bằng flag, endpoint vẫn phải **kiểm tra hạn và quyền** tại server. Một người dùng có thể gọi API trực tiếp.

### 39.3. Flag làm tăng không gian trạng thái

Ba flag nhị phân độc lập có thể tạo tới `2^3=8` cấu hình; mười flag là `1024` tổ hợp. Không cần test mọi tổ hợp khi có thể ràng buộc phụ thuộc, nhưng phải quản lý **tương tác quan trọng và xóa flag cũ**.

### 39.4. Khi cờ thay đổi giữa một transaction

Một request đang xử lý có thể đọc flag lúc đầu và flag khác ở bước sau nếu không có snapshot/config semantics rõ. Với hành vi quan trọng, nên xác định **thời điểm chốt flag/policy cho một use case**, thay vì cho kết quả thay đổi ngẫu nhiên giữa chừng.

### 39.5. Hướng dẫn vận hành flag

Ghi owner, mục đích, thời hạn dự kiến, đối tượng áp dụng, tiêu chí bật/tắt và tác động tới dữ liệu. Không tạo flag rồi để nó tồn tại vĩnh viễn thành **technical debt**.

## 40. Quan sát sau release và quản lý sự cố

Release không kết thúc vòng đời; đó là thời điểm hệ thống bắt đầu thu **bằng chứng trên dữ liệu và hành vi thật**.

### 40.1. Golden signals và tín hiệu nghiệp vụ

Có thể theo dõi:

- Latency p50/p95/p99 của request nộp bài.
- Tỷ lệ lỗi theo class và HTTP status.
- Traffic, concurrency và DB/queue saturation.
- Số submission thực sự commit theo policy.
- Biên nhận tra cứu không thành công.
- Duplicate request/conflict và tần suất retry.
- Thời gian event outbox được xử lý.

### 40.2. Phân biệt triệu chứng với nguyên nhân

`POST` nộp bài tăng 500 có thể do DB connection pool đầy, migration lỗi hoặc provider auth không phản hồi. Alert nên **xác định tác động tới người học**; điều tra dùng traces/logs/metrics để tìm nguyên nhân.

### 40.3. Quy trình incident rút gọn

1. Xác định mức độ ảnh hưởng, phạm vi và thời điểm bắt đầu.
2. Phân công điều phối và kênh thông tin.
3. Giảm ảnh hưởng: rollback/tắt flag/failover theo phương án được duyệt.
4. Kiểm tra tính toàn vẹn: submission đã commit, duplicate, outbox backlog.
5. Khôi phục trải nghiệm và theo dõi khi hết sự cố.
6. Ghi timeline, phát hiện, nguyên nhân đóng góp và cải tiến phòng ngừa.

### 40.4. Postmortem

Một postmortem hữu ích tập trung vào **điều kiện hệ thống, cơ chế phát hiện, quyết định và cải tiến cụ thể**, không chỉ tìm một người để đổ lỗi. Nó nên tạo action items có owner, ưu tiên và cách xác minh.

### 40.5. Phân biệt khôi phục dịch vụ với khôi phục dữ liệu

Rollback code có thể làm API hết lỗi nhưng các submission bị nhân đôi, bị thiếu hoặc chưa phát biên nhận vẫn cần **reconciliation**. Không tuyên bố sự cố đã xử lý đầy đủ khi dữ liệu nghiệp vụ còn chưa được đối chiếu.

## 41. Bảo trì phần mềm: bốn nhóm phổ biến

**Maintenance** không đơn giản là «sửa bug» mà là toàn bộ hoạt động giữ phần mềm hữu ích, an toàn và có thể thay đổi sau bàn giao.

| Nhóm bảo trì | Định nghĩa thực hành | Ví dụ nền tảng học tập |
| --- | --- | --- |
| **Corrective** | Sửa lỗi đã được phát hiện | Fix tình huống retry tạo submission trùng |
| **Adaptive** | Thích ứng khi môi trường/điều kiện ngoài thay đổi | Nâng phiên bản DB driver hoặc cập nhật API đối tác |
| **Perfective** | Cải tiến hiệu năng, trải nghiệm hoặc tính năng để đáp ứng nhu cầu | Tối ưu lịch sử bài nộp và bộ lọc giáo viên |
| **Preventive** | Giảm rủi ro lỗi tương lai, cải thiện độ bền/khả năng thay đổi | Thêm test concurrency, thu gọn module quá phụ thuộc |

### 41.1. Ví dụ corrective

Người học gửi lại request sau timeout và nhận hai bài. Nhóm sửa **idempotency constraint**, thêm test đồng thời và điều tra dữ liệu trùng đã phát sinh. Không đủ chỉ thêm một check ở UI vì các request có thể đến từ nhiều client hoặc phiên cũ.

### 41.2. Ví dụ adaptive

Nhà cung cấp lưu file đổi API hoặc chứng chỉ TLS/cấu hình hạ tầng thay đổi. Nhóm phải cập nhật client và test contract dù yêu cầu sản phẩm «nộp file» không thay đổi.

### 41.3. Ví dụ perfective

Giáo viên muốn lọc «bài nộp trễ» và tải thống kê nhanh hơn. Nhóm có thể cải tiến query/index và giao diện, dựa trên feedback và metrics. Đây không nhất thiết là bug cũ; đó là tăng giá trị.

### 41.4. Ví dụ preventive

Đổi một hàm dài 400 dòng thành các hàm policy/transaction rõ ràng, thêm kiểm thử trước khi yêu cầu lớn tới. Không phải cứ refactor là preventive có giá trị: cần cân đối công sức và rủi ro phá hành vi.

### 41.5. Chi phí vòng đời

Chi phí ban đầu thường chỉ là một phần tổng chi phí. **Điều tra sự cố, thay đổi yêu cầu, nâng dependencies, tối ưu dữ liệu và hỗ trợ người dùng** có thể chiếm đáng kể công sức trong nhiều năm.

## 42. Technical debt và refactoring có kiểm soát

**Technical debt** dùng để diễn đạt những quyết định hoặc thiếu sót kỹ thuật khiến thay đổi về sau **tốn thêm chi phí/rủi ro**. Không phải mọi đoạn code không đẹp đều là debt, và không phải mọi debt đều cần trả ngay.

### 42.1. Nguồn debt

- Chọn giải pháp tạm có chủ đích để ra MVP rồi trì hoãn nâng cấp.
- Thiếu test cho logic quan trọng.
- API/schemas quá phụ thuộc khiến thay đổi lan rộng.
- Dependency lỗi thời, migration chưa hoàn tất.
- Flag thí nghiệm không được dọn.
- Tài liệu/runbook không phản ánh production.

### 42.2. Debt có lãi suất

Một workaround ở khâu nộp bài làm mọi chức năng chấm điểm phải biết thêm 5 trường trạng thái riêng. Mỗi lần sửa tăng công sức và nguy cơ lỗi. «Lãi» là **thời gian/chi phí phát sinh cho thay đổi tương lai**, không phải một con số tự nhiên có thể tính đúng bằng công thức tài chính trong mọi dự án.

### 42.3. Refactoring khác thêm tính năng

**Refactoring** nhằm cải thiện cấu trúc nội bộ **mà giữ hành vi quan sát bên ngoài theo hợp đồng**. Nếu thay đổi hành vi API hoặc chính sách nộp bài, đó không còn là refactor thuần.

### 42.4. Refactor an toàn

1. Định nghĩa hành vi và các trường hợp biên đang được chấp nhận.
2. Có test đủ tin cậy cho các hành vi đó.
3. Thay một phần nhỏ, giữ commit/diff đọc được.
4. Chạy test, review và đo hiệu năng khi liên quan.
5. Theo dõi sau deploy, không gộp refactor lớn với feature phức tạp nếu có thể tránh.

### 42.5. Không săn lùng sự trừu tượng hóa giả

Hai đoạn code trông giống nhau nhưng thay đổi theo hai policy nghiệp vụ độc lập có thể **nên tách riêng**. Ngược lại, một quy tắc deadline được nhân bản ở bảy endpoint dễ gây drift và có thể đáng gom vào một module.

### 42.6. Quyết định trả debt theo rủi ro và lợi ích

Hãy hỏi: debt này làm thay đổi thường xuyên chậm đi bao nhiêu? Có gây sự cố? Có chặn yêu cầu gần tới? Chi phí sửa và nguy cơ phát hành lại là gì? Không phải mọi debt nhỏ đều có ưu tiên cao hơn lỗi ảnh hưởng người học đang xảy ra.

## 43. Nâng cấp dependency và vá lỗ hổng trong vòng đời

Phần mềm phụ thuộc vào các thư viện, hệ điều hành, runtime, DB, proxy và dịch vụ bên ngoài. Chúng cũng có **vòng đời phiên bản và rủi ro**.

### 43.1. Dependency inventory

Nhóm cần biết những gói/thành phần quan trọng đang dùng, phiên bản, nơi cập nhật và thành phần nào do ai sở hữu. Một **software bill of materials (SBOM)** có thể hữu ích để thống kê dependencies theo phạm vi quy trình, nhưng chỉ có SBOM không tự chứng minh phần mềm an toàn.

### 43.2. Bản vá không thể chỉ «bump version»

Khi thư viện nộp file có bản vá bảo mật:

1. Đọc phạm vi ảnh hưởng đối với phiên bản/đường code đang dùng.
2. Kiểm tra thay đổi API, hành vi và dependencies.
3. Cập nhật lockfile và xây lại artifact.
4. Chạy test và kiểm tra behavior quan trọng.
5. Triển khai theo policy, quan sát sự cố và xác minh đã đóng rủi ro.

### 43.3. Chọn thời điểm xử lý theo rủi ro

Một lỗ hổng có khả năng bị khai thác từ Internet cần phản ứng khác với cảnh báo ảnh hưởng một thư viện chỉ dùng trong test không có đường tới production. Không chỉ xếp thứ tự theo số CVE hoặc điểm severity mà không xét **reachability/exposure và tác động nghiệp vụ**.

### 43.4. End-of-life

Một runtime hoặc framework hết hỗ trợ có thể không còn nhận bản vá. Kế hoạch nâng cấp phải tính thời gian test, backward compatibility, hạ tầng và kỹ năng nhóm; không để tới khi môi trường ngừng chạy mới xử lý.

### 43.5. Không làm hỏng dữ liệu trong lúc nâng cấp

Đổi driver DB hoặc ORM có thể đổi cách xử lý transaction, datetime, số thập phân và nullable values. Cần integration tests với **data cases đặc trưng**, không chỉ chạy lại unit tests logic thuần.

## 44. Quản lý phiên bản, deprecation và kết thúc vòng đời

Một API hoặc tính năng đã được dùng sẽ tạo phụ thuộc. Việc **thay hoặc loại bỏ** cần một quá trình có kiểm soát.

### 44.1. Thông báo thay đổi

Với một endpoint cũ, nêu:

- Consumer nào đang dùng?
- Thay đổi nào tương thích và thay đổi nào phá vỡ?
- Có đường migration/dữ liệu chuyển đổi?
- Thời gian/điều kiện ngừng hỗ trợ?
- Cách phát hiện client cũ còn hoạt động?

### 44.2. Semantic versioning là quy ước, không bảo đảm

Một dự án có thể dùng Major.Minor.Patch để thể hiện mức thay đổi tương thích theo hợp đồng public API. Nhưng số version chỉ hữu ích nếu nhóm **thật sự duy trì chính sách tương thích**; không phải mọi dự án/nội dung đều tuân cùng cách versioning.

### 44.3. Deprecation khác deletion

Đánh dấu `deprecated` có nghĩa có kế hoạch ngừng/khuyên không dùng; client cũ có thể vẫn hoạt động. Xóa endpoint/schema là bước có thể gây lỗi nếu consumer chưa chuyển. Cần đo usage và có giai đoạn tương thích khi phù hợp.

### 44.4. Decommission

Khi ngừng hẳn một dịch vụ:

1. Xác định hệ thống phụ thuộc và đường traffic.
2. Tắt dần theo policy, giám sát không còn consumer.
3. Lưu/di chuyển/xóa dữ liệu theo retention và quyền riêng tư.
4. Thu hồi credentials, secrets, DNS/route, tài nguyên hạ tầng.
5. Lưu tài liệu/audit cần thiết để giải quyết khiếu nại còn hiệu lực.

Tắt server không đồng nghĩa **đã xử lý an toàn mọi dữ liệu và quyền** của hệ thống đó.

## 45. Tài liệu và chuyển giao kiến thức

Tài liệu tốt giúp người khác hiểu được **cách hệ thống hoạt động và vì sao có những quyết định khó hiểu**.

### 45.1. Những tài liệu có giá trị thực hành

| Loại | Đối tượng | Nội dung chính |
| --- | --- | --- |
| Product requirements/AC | Product, QA, engineering | Hành vi, phạm vi, tình huống biên |
| API contract | Frontend, integrators | Request/response, status, auth, examples |
| Architecture overview | Engineers, SRE | Components, data flows, failure boundaries |
| ADR | Engineers tương lai | Quyết định, phương án, lý do, đánh đổi |
| Runbook | On-call/support | Cách chẩn đoán/khôi phục an toàn |
| Deployment guide | Release/SRE | Artifact, config, migration, rollback |
| Security/privacy policy | Engineering/ops | Quyền, secrets, retention, audit |
| User help | Học viên, giáo viên | Hướng dẫn sử dụng và xử lý sự cố |

### 45.2. Tài liệu gần nơi thay đổi

Một API contract liên kết với PR/test giúp dễ cập nhật hơn một tài liệu bị bỏ quên ở drive. Nhưng tài liệu trải nghiệm người dùng có thể cần định dạng riêng thuận tiện cho người đọc, không bắt buộc mọi thứ nằm trong repository.

### 45.3. Tránh documentation drift

Nếu API bắt đầu trả `409` cho idempotency conflict nhưng tài liệu vẫn ghi `400`, tài liệu trở thành nguồn sai. Đưa kiểm tra cập nhật tài liệu vào DoD và dùng contract tests/generated docs khi phù hợp.

### 45.4. Handover không phải gửi một link

Khi chuyển nhóm sở hữu, cần bàn giao **ranh giới trách nhiệm, các điểm rủi ro, log/metric, runbook, secret/permission ownership và backlog kỹ thuật**. Một hệ có code đầy đủ nhưng không ai biết cách xử lý lỗi production là **chưa dễ bảo trì**.

## 46. Đo phản hồi để quyết định vòng tiếp theo

Sau phát hành, nhóm cần hỏi liệu tính năng có giúp học viên nộp bài **đúng và tin cậy hơn** hay không.

### 46.1. Leading và lagging signals

- **Leading:** tỷ lệ người dùng mở form và đến bước xác nhận; số request bị lỗi validation.
- **Lagging:** tỷ lệ nộp bài đúng hạn, số ticket tranh chấp, thời gian giải quyết sự cố.

Không phải mọi chỉ số leading đều dự đoán outcome. Phải kiểm tra mối liên hệ bằng dữ liệu và hiểu bối cảnh.

### 46.2. Đừng dùng một con số làm chân lý

Tỷ lệ submit thành công 99,9% có thể che nhóm người dùng ở mạng yếu thất bại 10%. Nên phân tích theo **phân đoạn phù hợp, có bảo vệ riêng tư**: loại thiết bị, tốc độ mạng, region, loại bài nộp, phiên bản client.

### 46.3. Thu thập ít dữ liệu hơn nhưng có ý nghĩa

Không cần lưu nội dung bài làm vào analytics để biết form có được nộp thành công. Chỉ thu metadata cần thiết theo policy, tránh tạo thêm rủi ro dữ liệu cá nhân.

### 46.4. Vòng phản hồi

```mermaid
flowchart LR
    A["Đặt giả thuyết sản phẩm"] --> B["Giao increment"]
    B --> C["Đo hành vi và chất lượng"]
    C --> D["So với mục tiêu/AC/SLO"]
    D --> E["Chọn sửa, mở rộng hoặc bỏ"]
    E --> A
```

**Phần mềm không ngừng thay đổi chỉ vì lần đầu đã qua test.** Dữ liệu mới về người dùng, lỗi hoặc môi trường chính là đầu vào của vòng SDLC tiếp theo.

## 47. Case study xuyên suốt: phát hành tính năng nộp bài

Xét một nhóm phát triển chức năng nộp bài văn bản cho học viên. Ta lần theo toàn bộ vòng đời.

### Giai đoạn A — Nhu cầu

**Tình huống:** học viên đang gửi bài qua email, giáo viên khó biết bản nào là cuối, người học không có biên nhận chắc chắn.

**Outcome mong muốn:** giảm số trường hợp tranh chấp «chưa nhận bài», cung cấp biên nhận có ID và thời điểm xác nhận.

### Giai đoạn B — Yêu cầu

**FR:** học viên đã ghi danh nộp văn bản trước hạn và tra cứu biên nhận.

**NFR:** bảo vệ dữ liệu riêng tư, duy trì tỷ lệ thành công theo SLO giả định, xử lý retry không tạo trùng, có trạng thái rõ khi không biết commit.

**AC:** các trường hợp hợp lệ, chưa ghi danh, hết hạn, payload lỗi, duplicate, timeout sau commit và tra cứu kết quả.

### Giai đoạn C — Thiết kế

**Kiến trúc:** UI → auth/API → submission service → DB transaction, outbox cho thông báo.

**Schema:** khóa chính submission ID, unique request key trong scope người học/bài.

**Quy tắc:** quyết định quyền/hạn nộp theo thời điểm/chính sách đã thống nhất; transaction/constraint chống duplicate.

**ADR:** lý do dùng DB unique constraint thay vì in-memory dedup.

### Giai đoạn D — Cài đặt

**Code:** hàm domain thuần `decide_submission`, handler xử lý request, repository transaction, response rõ trạng thái.

**Quy trình:** PR nhỏ, test cụ thể, review bảo mật và compatibility.

### Giai đoạn E — Kiểm chứng

**Unit:** test trước/đúng/sau deadline, byte limit, empty.

**Integration:** DB unique constraint, concurrent retry, rollback/outbox.

**Contract:** response 201, error codes, payload conflict.

**E2E:** đăng nhập → nộp → biên nhận → tải lại → thấy đúng bài.

**Nonfunctional:** p95, burst gần hạn, quyền truy cập, failure DB/email.

### Giai đoạn F — Phát hành

**Kế hoạch:** migration tương thích → deploy artifact đã test → enable cho nhóm nhỏ → xem metrics → mở rộng hoặc dừng.

**Bằng chứng:** request IDs, tỷ lệ commit có biên nhận, số duplicate và rollback procedure.

### Giai đoạn G — Vận hành và bảo trì

**Sự cố:** nếu nhiều request timeout, kiểm tra DB pool, transaction, idempotency store và trạng thái biên nhận trước khi retry.

**Cải tiến:** tăng khả năng dùng offline khi người học phản ánh mất mạng thường xuyên; định nghĩa rõ local draft khác server commit.

**Bảo trì:** nâng dependencies, cập nhật runbook, xử lý technical debt và rà soát quyền.

### 47.1. Cùng một yêu cầu đi qua nhiều dạng bằng chứng

| Hoạt động | Artifact | Bằng chứng / câu hỏi |
| --- | --- | --- |
| Khám phá | Vấn đề mất biên nhận | Có giảm tranh chấp? |
| Đặc tả | FR/AC | Những lỗi và edge cases nào được quy định? |
| Thiết kế | API/schema/ADR | Có thể commit duy nhất và tra cứu lại? |
| Cài đặt | Code, migration, PR | Logic có rõ và review được? |
| Kiểm chứng | Test reports | Đúng ở unit, transaction, API, UX? |
| Phát hành | Artifact, rollout | Có kiểm soát blast radius và rollback? |
| Vận hành | Dashboards, runbook | Có giữ SLO và dữ liệu đúng? |
| Bảo trì | Backlog, postmortem | Điều gì cần sửa và vì sao? |

### 47.2. Nếu yêu cầu thay đổi

Một tháng sau, giáo viên muốn học viên được **nộp lại trước hạn**. Không chỉ thêm nút «Sửa bài»:

1. Làm rõ bản nào là chính thức, cách hiển thị lịch sử.
2. Sửa domain model cho version/lần nộp.
3. Quy định lại khóa idempotency và semantics của retry.
4. Thay API/schema có tương thích client cũ không?
5. Thêm test concurrent/resubmission và quyền.
6. Migration dữ liệu cũ, rollout và theo dõi tác động báo cáo.

Đây là ví dụ điển hình: **thay đổi yêu cầu dẫn đến tác động xuyên thiết kế, code, test và vận hành**.

### 47.3. Tại sao không tách SDLC thành các «hộp giao cho nhau»?

Nếu chỉ giao requirement cho người thiết kế, giao thiết kế cho lập trình viên rồi giao code cho QA ở cuối, những xung đột như «cho nộp lại» có thể xuất hiện quá muộn. Sự phối hợp liên tục giúp nhóm phát hiện thiếu sót **sớm, khi chi phí thay đổi thấp hơn**.

## 48. Bài tập tự luyện kèm đáp án gợi ý

Hãy thử tự trả lời trước khi đọc gợi ý. Các câu hỏi sử dụng **nền tảng học tập giả định**; không yêu cầu triển khai hay thử thay đổi trên hệ thống thật.

### Bài 1 — SDLC gồm những hoạt động nào?

Nêu các hoạt động chính từ lúc nhóm nhận nhu cầu «nộp bài trực tuyến» đến khi tính năng đã hoạt động một năm.

**Đáp án:** khám phá nhu cầu → yêu cầu/AC → thiết kế → cài đặt/tích hợp → kiểm chứng/validation → phát hành/vận hành → bảo trì/phản hồi. Các vòng có thể lặp lại, không nhất thiết đi tuyến tính một lần.

### Bài 2 — Output và outcome

Nhóm đã có nút nộp bài và API chạy, nhưng số khiếu nại «không biết bài đã được nhận chưa» không giảm. Nhóm có thành công chưa?

**Đáp án:** có **output** kỹ thuật, nhưng chưa chứng minh **outcome**. Cần xem trạng thái xác nhận, retry, biên nhận và thử với người dùng.

### Bài 3 — Yêu cầu quá mơ hồ

«Hệ thống phải nhanh» có đủ để kiểm chứng không? Hãy viết lại.

**Đáp án:** chưa. Có thể viết: «Trong tải giả định 50 req/s, p95 thời gian API xác nhận nộp văn bản không vượt 800 ms, tính từ lúc nhận đủ body tới response», cùng điều kiện môi trường/đo được xác nhận.

### Bài 4 — Functional vs non-functional

Phân loại: «học viên xem bài đã nộp», «không lộ bài người khác», «p99 thấp hơn ngưỡng», «giáo viên chấm bài».

**Đáp án:** xem bài và chấm bài là chức năng; bảo mật/quyền và p99 là chất lượng. Một tính năng có thể có **yêu cầu chức năng và yêu cầu chất lượng đi kèm**.

### Bài 5 — Constraint

«Phải dùng DB hiện có trong giai đoạn MVP» là yêu cầu chức năng hay ràng buộc?

**Đáp án:** ràng buộc giải pháp. Nó giới hạn lựa chọn thiết kế, không trực tiếp mô tả hành vi người dùng.

### Bài 6 — Viết user story

Viết một user story cho việc người học tìm lại bài vừa nộp.

**Gợi ý:** «Là một học viên, tôi muốn xem biên nhận và nội dung bài đã nộp để xác minh hệ thống đã tiếp nhận đúng bài». Cần thêm AC và policy quyền.

### Bài 7 — Acceptance criterion

Nêu một AC cho trường hợp nộp quá hạn theo cách kiểm chứng được.

**Đáp án:** «Given học viên có quyền và server xác định thời điểm nhận không nhỏ hơn deadline; When gửi request hợp lệ; Then hệ thống từ chối với mã `ASSIGNMENT_CLOSED` và không tạo submission», theo policy đã thống nhất.

### Bài 8 — Tại sao test được nhưng vẫn sai sản phẩm?

Một test xác minh chỉ nhận file ảnh, nhưng học viên cần PDF. Đây là vấn đề verification hay validation?

**Đáp án:** verification có thể đúng theo đặc tả file ảnh, nhưng **validation** cho thấy đặc tả không giải quyết nhu cầu thực.

### Bài 9 — MVP

Có nên bỏ authorization trong MVP vì «làm nhanh» không?

**Đáp án:** không. MVP có thể thu hẹp loại bài/tính năng phụ, nhưng không được bỏ **ràng buộc an toàn trọng yếu** cho dữ liệu thật của người dùng.

### Bài 10 — Traceability

Với yêu cầu «retry không tạo submission trùng», cần liên kết tới những loại bằng chứng nào?

**Đáp án:** AC cho duplicate/conflict; thiết kế unique key/transaction; code; integration/concurrency tests; metric duplicate attempts; runbook cho mất response sau commit.

### Bài 11 — Entity và value

Hai bài nộp có cùng nội dung nhưng submission ID khác nhau có phải cùng một thực thể không?

**Đáp án:** không; mỗi submission có identity riêng. Nội dung có thể bằng nhau ở mức value nhưng không làm hai submission trở thành một.

### Bài 12 — Invariant

Kể một bất biến liên quan tới việc nộp bài khi nhiều API instance xử lý cùng lúc.

**Đáp án:** một `(student_id, assignment_id, request_key)` không được tạo hai submission được chấp nhận cho cùng logical request; DB constraint/transaction nên bảo vệ invariant đó.

### Bài 13 — Kiểm tra rồi ghi

Hai request cùng làm «SELECT chưa có key, rồi INSERT» mà không có unique constraint. Vấn đề gì?

**Đáp án:** **race condition**: cả hai có thể đọc «chưa tồn tại» rồi cùng insert. Phải thiết kế constraint và xử lý giao dịch/concurrency.

### Bài 14 — HTTP 200 đã đủ chưa?

Một server trả 200 trước khi DB commit, sau đó transaction rollback. Có thể gọi response là biên nhận đã nộp thành công không?

**Đáp án:** không, nếu hợp đồng biên nhận đòi hỏi **commit bền**. Mốc thành công phải được gắn với bước nghiệp vụ thực tế.

### Bài 15 — Tại sao không gửi email trước commit?

Giáo viên nhận email «có bài nộp mới» dù DB rollback. Nêu thiết kế cải tiến.

**Đáp án:** ghi submission và outbox event trong cùng transaction, gửi email sau commit qua worker; consumer cần idempotency vì event có thể được giao lại.

### Bài 16 — Các kiểu trạng thái UI

Mất mạng sau khi server có thể đã commit nhưng client không nhận ACK. UI nên hiển thị «thất bại chắc chắn» hay «chưa xác định»?

**Đáp án:** **chưa xác định**, có nút tra cứu/retry theo request ID/idempotency key; không tự tạo bài thứ hai.

### Bài 17 — Hạn nộp

Điều kiện `now < deadline` sẽ cho phép nộp tại đúng thời điểm deadline không?

**Đáp án:** không. Đây là khoảng nửa mở, thời điểm bằng deadline bị từ chối. Quy tắc phải được thống nhất với product và test đúng boundary.

### Bài 18 — Đồng hồ client

Tại sao đồng hồ hiển thị ở điện thoại không nên là nguồn quyết định cuối cùng việc nộp đúng hạn?

**Đáp án:** người dùng có thể sửa đồng hồ, đồng hồ sai hoặc mạng trễ; server/transaction policy phải xác định mốc nhận.

### Bài 19 — UTF-8

Giới hạn 4.096 **byte** có tương đương 4.096 ký tự Unicode không?

**Đáp án:** không. Ký tự tiếng Việt và nhiều ký tự khác có thể chiếm nhiều byte UTF-8; cần kiểm tra theo **đơn vị mà hợp đồng định nghĩa**.

### Bài 20 — Pure function

Vì sao truyền `now` vào hàm `decide_submission` tốt cho unit test?

**Đáp án:** test có thể tạo mốc trước/đúng/sau deadline một cách deterministic, không cần phụ thuộc thời gian chạy hay sleep.

### Bài 21 — Unit với integration

Unit test cho phép nộp hợp lệ đều qua. Điều đó có chứng minh DB không tạo duplicate khi hai worker đến cùng lúc không?

**Đáp án:** không. Cần test transaction và unique constraint trên DB phù hợp, cùng lập luận về concurrency.

### Bài 22 — Contract test

Backend đổi field `submission_id` thành `submissionId` mà frontend chưa thay. Những kiểm tra nào có thể bắt?

**Đáp án:** API contract tests/consumer tests và E2E; riêng unit tests bên backend có thể vẫn qua.

### Bài 23 — E2E

Nêu một hành trình E2E tối thiểu để xác minh tính năng nộp bài.

**Đáp án:** đăng nhập → mở bài → nhập nội dung → nộp → thấy biên nhận → tải lại → tìm thấy đúng bài nộp.

### Bài 24 — Accessibility

Một nút chỉ hiện trạng thái bằng màu xanh/đỏ, không có nhãn hay thông báo screen reader. Có đủ dễ dùng cho mọi người?

**Đáp án:** chưa. Cần tín hiệu không chỉ bằng màu, nhãn, focus behavior và thông báo trạng thái mà assistive technology nhận được.

### Bài 25 — Performance test

Một benchmark thấy API 1000 req/s nhưng 25% request trả 500. Có được coi đạt mục tiêu throughput thành công không?

**Đáp án:** không. Phải đo **goodput/success theo hợp đồng**, latency và lỗi, không chỉ request được xử lý.

### Bài 26 — SLO

SLO success rate 99,9% cho 100.000 request hợp lệ trong một cửa sổ. Theo mô hình đếm request, error budget là bao nhiêu?

**Đáp án:** 0,1% = **100 request không thành công**. Cách tính cần ghi rõ phạm vi và loại request được tính.

### Bài 27 — Test coverage

Một dự án có 100% line coverage có chứng minh không còn bug không?

**Đáp án:** không. Một dòng được thực thi không có nghĩa mọi đường logic, invariant, race, quyền hoặc nhu cầu thực đã được kiểm tra.

### Bài 28 — Flaky test

E2E thỉnh thoảng fail vì chờ một nút xuất hiện trong 2 giây cố định. Hướng cải tiến?

**Đáp án:** chờ **điều kiện cụ thể** với timeout thích hợp, cô lập dữ liệu/môi trường, điều tra nguyên nhân; không chỉ tăng sleep và retry mãi.

### Bài 29 — Code review

Reviewer phát hiện endpoint có authentication nhưng không check quyền owner submission. Đây là lỗi loại nào?

**Đáp án:** **authorization**/object-level access control, không phải lỗi xác thực tài khoản. Cần sửa policy và negative tests.

### Bài 30 — CI/CD

Một pipeline chạy test và tạo artifact, nhưng muốn deploy production phải được phê duyệt thủ công. Đó có thể là continuous delivery không?

**Đáp án:** có. **Continuous delivery** cho phép phát hành theo quy trình, có thể có bước quyết định thủ công. **Continuous deployment** tự động đưa thay đổi đạt gate tới môi trường theo policy.

### Bài 31 — Deploy với release

Code nộp file lớn đã có trong production nhưng feature flag chỉ mở cho nhân viên. Đã deploy chưa? Đã release cho mọi học viên chưa?

**Đáp án:** đã deploy code, **chưa release đại trà**.

### Bài 32 — Canary

Vì sao không nên kết luận an toàn sau 5 phút canary với 5 request thành công?

**Đáp án:** mẫu quá nhỏ có thể không thấy lỗi hiếm, peak load, các nhóm thiết bị/vùng khác nhau. Cần dựa vào rủi ro, traffic đại diện và bằng chứng thống kê hợp lý.

### Bài 33 — Rollback migration

Phiên bản mới xóa một cột DB có dữ liệu cũ. Rollback code là đã khôi phục được dữ liệu chưa?

**Đáp án:** không. Dữ liệu đã bị xóa có thể cần backup/restore hoặc forward fix, và quá trình khôi phục cần kế hoạch trước.

### Bài 34 — Expand–contract

Vì sao nên thêm cột mới và chuyển consumer trước khi xóa cột cũ trong rolling deployment?

**Đáp án:** nhiều phiên bản ứng dụng cùng chạy; xóa cột ngay có thể khiến instance cũ lỗi. Expand–migrate–contract hỗ trợ chuyển từng bước có kiểm chứng.

### Bài 35 — Feature flag và quyền

Nếu UI ẩn nút «Nộp bài» bằng flag nhưng API vẫn cho người dùng gửi trực tiếp, flag có bảo vệ được nghiệp vụ không?

**Đáp án:** không. API phải kiểm tra quyền và quy tắc hạn nộp; feature flag không thay authorization.

### Bài 36 — Observability

Một trường hợp nộp bài bị treo. Ba loại tín hiệu nào giúp tìm nguyên nhân?

**Đáp án:** metrics (lỗi/latency/queue), logs có request ID và traces qua API–DB–worker; cần kết hợp với biên nhận/commit trạng thái nghiệp vụ.

### Bài 37 — Bảo trì corrective và adaptive

Sửa retry duplicate thuộc loại nào? Cập nhật DB driver vì bản cũ hết hỗ trợ thuộc loại nào?

**Đáp án:** duplicate bug là **corrective**; thay driver để thích ứng môi trường là **adaptive**. Một công việc có thể có nhiều mục tiêu bảo trì nhưng nên chỉ ra động lực chính.

### Bài 38 — Perfective và preventive

Tối ưu màn hình giáo viên lọc bài nhanh hơn thuộc loại nào? Thêm concurrency tests để giảm lỗi tương lai thuộc loại nào?

**Đáp án:** cải tiến trải nghiệm/hiệu năng thường **perfective**; giảm rủi ro lỗi tương lai thường **preventive**.

### Bài 39 — Technical debt

Một module trộn HTTP, SQL, deadline rules và gửi email trong một hàm dài. Tại sao có thể là debt?

**Đáp án:** coupling cao khiến thay đổi một policy tác động nhiều phần, khó test và sửa. Có thể refactor theo trách nhiệm khi có bằng chứng lợi ích/rủi ro, giữ contract ngoài bằng tests.

### Bài 40 — Refactoring

Một PR nói «chỉ refactor» nhưng đổi response status từ 409 sang 200 cho payload conflict. Có còn là refactor thuần?

**Đáp án:** không. Đây là **thay đổi hành vi API**, cần cập nhật yêu cầu/contract/tests và kế hoạch tương thích.

### Bài 41 — Dependency update

Một dependency được nâng version và unit tests vẫn qua. Có thể bỏ integration tests với DB không?

**Đáp án:** không nếu thay đổi có thể ảnh hưởng encoding/transaction/datetime/driver behavior. Kiểm tra theo **rủi ro thực** của dependency.

### Bài 42 — Decommission

Tắt server của một dịch vụ đã bỏ có đủ để kết thúc vòng đời an toàn?

**Đáp án:** chưa. Cần xử lý consumer, dữ liệu/retention, secrets/quyền, route/DNS, backup và tài liệu/audit.

### Bài 43 — Handover

Một đội khác nhận vận hành tính năng nộp bài. Ngoài repository, họ cần gì?

**Gợi ý:** API/schema/ADR, runbook, dashboard/alerts, on-call ownership, deploy/rollback, những rủi ro đã biết, backlog tech debt và quyền truy cập phù hợp.

### Bài 44 — Case study thay đổi yêu cầu

Giáo viên muốn cho nộp lại bài trước hạn. Liệt kê ít nhất bốn phần của vòng đời có thể phải cập nhật.

**Đáp án:** yêu cầu/AC; mô hình domain/version; schema/API/idempotency; code UI/backend; tests; migration; rollout; monitoring và tài liệu.

### Bài 45 — Quy trình phản hồi

Tính năng nộp bài hoạt động về kỹ thuật nhưng ticket «không nhận biên nhận» vẫn tăng. Nhóm nên làm gì?

**Gợi ý:** định nghĩa đúng chỉ số thành công, phân đoạn dữ liệu theo phiên bản/thiết bị/mạng, quan sát người dùng, kiểm tra trạng thái UNKNOWN và tra cứu, phát triển increment khắc phục rồi đo lại outcome.

## 49. Những nhầm lẫn thường gặp khi nhìn về vòng đời phần mềm

| Nhận định thiếu chính xác | Vì sao sai hoặc chưa đủ | Cách hiểu tốt hơn |
| --- | --- | --- |
| «Viết xong code là xong dự án» | Chưa có bằng chứng test, phát hành, vận hành | Code complete khác released/validated |
| «Có đầy đủ yêu cầu lúc đầu thì khỏi thay» | Bối cảnh/người dùng có thể đổi | Quản lý thay đổi với traceability |
| «Agile nghĩa là không cần tài liệu» | Thiếu hợp đồng gây sai lệch giữa nhóm | Tài liệu vừa đủ và cập nhật liên tục |
| «Waterfall không bao giờ được quay lại» | Feedback/rework vẫn có thể xảy ra | Hiểu chi phí/mốc của tổ chức theo pha |
| «Microservices luôn hiện đại hơn monolith» | Tăng network/ops/distributed failure | Chọn boundaries theo nhu cầu thực |
| «Unit test qua thì DB không có race» | Mock/unit không kiểm chứng transaction thật | Integration + invariant/constraint |
| «100% coverage nghĩa là không còn bug» | Coverage không đo tính đúng yêu cầu | Chọn tests theo rủi ro/hành vi |
| «Test automation thay usability test» | Máy không biết người dùng có hiểu giao diện | Verification cùng validation |
| «HTTP 200 nghĩa là nghiệp vụ đã commit» | Handler có thể trả trước DB commit | Gắn thành công với hợp đồng nghiệp vụ |
| «Đã login thì có thể xem mọi bài» | Authentication khác authorization | Kiểm tra quyền trên từng object |
| «Retry chỉ cần gửi lại request» | Timeout sau commit gây side effect trùng | Idempotency và lookup trạng thái |
| «CI xanh nghĩa là đã có giá trị cho người học» | CI chỉ xác minh phạm vi pipeline | Release và đo outcome riêng |
| «Deploy chính là release» | Flag có thể giữ tính năng tắt | Tách deploy/release |
| «Rollback code sẽ tự rollback dữ liệu» | Migration/side effects có thể không đảo ngược | Kế hoạch tương thích và dữ liệu |
| «Bảo trì chỉ là fix bugs» | Còn adaptive, perfective, preventive | Quản lý toàn bộ chi phí vòng đời |
| «Refactor không cần test» | Thay cấu trúc có thể đổi behavior ngoài ý muốn | Bảo vệ hợp đồng bằng tests |
| «Log càng nhiều dữ liệu người dùng càng tốt» | Tăng rủi ro privacy/secret exposure | Thu thập dữ liệu tối thiểu cần thiết |
| «Code gọn tuyệt đối luôn dễ bảo trì» | Quá nén và abstraction sớm che ý nghĩa | Tối ưu độ rõ, cohesion và khả năng sửa |
| «SLO phải là 100% không lỗi» | Không phản ánh trade-off/cost/failure model | SLO có phạm vi, cửa sổ và error budget |
| «Một kế hoạch tốt không cần phản hồi thực tế» | Giả định ban đầu có thể sai | Lặp và cải tiến dựa trên dữ liệu |

### 49.1. Từ «đúng» có nhiều tầng

Một tính năng có thể:

1. **Đúng cú pháp**, build được.
2. **Đúng logic** với vài đầu vào unit test.
3. **Đúng contract** với DB/API/worker.
4. **Đúng yêu cầu** trong cả các trường hợp biên.
5. **Đúng nhu cầu người dùng** và có thể sử dụng.
6. **Đúng khi vận hành lâu dài** dưới tải, lỗi, thay đổi và rủi ro bảo mật.

Không nên dùng kết quả ở tầng thấp hơn để tự động kết luận mọi tầng cao hơn đã được chứng minh.

## 50. Bảng kiểm thực hành theo toàn bộ vòng đời

### 50.1. Khám phá và yêu cầu

1. **Vấn đề:** đã xác định người dùng, bối cảnh và khó khăn thật?
2. **Outcome:** có chỉ số giá trị người dùng/kinh doanh thay vì chỉ đếm tính năng?
3. **Stakeholders:** có tham vấn người dùng, vận hành, bảo mật và các nhóm chịu ảnh hưởng?
4. **Functional:** hành vi chính và đường lỗi có yêu cầu rõ?
5. **Quality attributes:** latency, availability, accessibility, privacy, security có phạm vi/điều kiện đo?
6. **Constraints:** giới hạn công nghệ, pháp lý, ngân sách và deadline được phân biệt với requirement?
7. **Acceptance criteria:** có tình huống Given–When–Then hoặc ví dụ cụ thể?
8. **Edge cases:** timeout, duplicate, concurrency, dữ liệu rỗng, deadline được xét?
9. **Scope/MVP:** biết điều gì phải có, điều gì trì hoãn được và điều gì không được bỏ vì an toàn?
10. **Traceability:** requirement có ID và liên hệ tới thiết kế/test/monitoring?

### 50.2. Thiết kế

11. **Domain:** các entity, state transitions và business invariants rõ?
12. **Boundaries:** UI, API, application service, repository, worker có trách nhiệm rõ?
13. **Data:** PK/FK/unique, index, constraints và data lifecycle phù hợp?
14. **Transaction:** commit, retry, isolation và race conditions được phân tích?
15. **API:** request, response, error codes và versioning có contract?
16. **Security:** identity, object-level authorization, validation và threat model?
17. **Privacy:** không lưu/trả/log dữ liệu người dùng ngoài mục đích?
18. **Availability:** dependency failure/failover có hành vi phù hợp?
19. **Observability:** metrics, request IDs và runbook được dự tính?
20. **Trade-off:** có ADR cho quyết định đáng kể, với bối cảnh và lý do?
21. **Maintainability:** không tạo coupling/abstraction không có lợi ích rõ?

### 50.3. Cài đặt và tích hợp

22. **Code clarity:** logic domain có tên rõ và tách những side effects cần thiết?
23. **Determinism:** phần cần test có thể truyền clock/random/IO theo boundary phù hợp?
24. **Error handling:** API phân biệt lỗi có thể retry, conflict và lỗi vĩnh viễn?
25. **Idempotency:** repeat request có làm side effect trùng ngoài ý định?
26. **Concurrency:** invariants được bảo vệ ở nguồn dữ liệu/giao thức thích hợp?
27. **Input:** UTF-8, giới hạn byte, định dạng và kiểu dữ liệu thống nhất?
28. **Secrets:** không commit/log production credentials, token hoặc private keys?
29. **Dependencies:** phiên bản, nguồn cung và chính sách vá lỗi được quản lý?
30. **Review:** diff nhỏ, có lý do, có người đọc tính đúng và tác động?
31. **Build:** artifact có version/commit, dễ xác định nguồn tạo?

### 50.4. Kiểm chứng

32. **Unit:** các domain rules và ranh giới logic có test?
33. **Integration:** DB constraints, migration, transaction và auth có test trên môi trường phù hợp?
34. **Contract:** API producer/consumer có kiểm tra breaking change?
35. **E2E:** hành trình người dùng quan trọng có bằng chứng end-to-end?
36. **Negative cases:** không có quyền, payload sai, quá hạn, duplicate, timeout?
37. **Concurrency tests:** hai request đồng thời/worker failover được thử?
38. **Nonfunctional:** performance/load/security/accessibility đã được đánh giá?
39. **Test reliability:** dữ liệu và môi trường test được cô lập, ít flaky?
40. **Verification vs validation:** cả đặc tả và nhu cầu người dùng đều được xem xét?
41. **Test evidence:** kết quả gắn đúng artifact/commit và môi trường?

### 50.5. Phát hành và vận hành

42. **CI/CD:** pipeline có gate kiểm chứng và phân quyền thích hợp?
43. **Migration:** schema/data tương thích khi chạy đa phiên bản?
44. **Rollout:** có canary/ring/flag/blue-green theo mức rủi ro?
45. **Rollback:** biết xử lý code, dữ liệu và side effects không thể đảo ngược?
46. **SLO:** xác định thành công nghiệp vụ, latency và cửa sổ đo?
47. **Observability:** logs, metrics, traces, audit không chứa secret?
48. **Alert:** báo theo tác động người dùng, có người chịu trách nhiệm xử lý?
49. **Runbook:** có cách tra cứu/khôi phục biên nhận khi timeout?
50. **Incident:** có cơ chế phối hợp, timeline, postmortem và action items?
51. **Support:** người hỗ trợ có dữ liệu truy vết vừa đủ, không lộ quyền?

### 50.6. Bảo trì và cải tiến

52. **Maintenance types:** phân loại và ưu tiên corrective/adaptive/perfective/preventive?
53. **Technical debt:** có backlog theo tác động, không chỉ ghi «code xấu»?
54. **Refactor:** giữ hành vi hợp đồng và có test bảo vệ?
55. **Deprecation:** client cũ, dữ liệu cũ và đường migration có kế hoạch?
56. **Dependencies:** nhận biết EOL, bản vá và công cụ/build cần nâng cấp?
57. **Documentation:** API, ADR, runbook, user help được cập nhật cùng thay đổi?
58. **Ownership:** biết ai sở hữu service, dashboard, secrets và incident response?
59. **Feedback:** outcome có được đo theo nhóm người dùng phù hợp?
60. **Next iteration:** phản hồi sản phẩm được chuyển thành yêu cầu/test mới?
61. **Decommission:** dữ liệu, quyền, backup và hạ tầng được xử lý khi ngừng dịch vụ?

## 51. Tổng kết: vòng đời là một chuỗi hợp đồng và phản hồi

Một yêu cầu như **«học viên nộp bài trực tuyến»** tưởng nhỏ nhưng kéo theo nhiều quyết định: ai có quyền nộp, khi nào được nộp, một request được xác nhận ở mốc nào, dữ liệu lưu ra sao, retry có tạo trùng không, giáo viên nhìn thấy gì, và hệ thống xử lý thế nào khi server/DB gặp lỗi.

Vòng đời phát triển phần mềm giúp nhóm đi qua các quyết định đó có hệ thống:

1. **Yêu cầu** xác định vấn đề, phạm vi, hành vi và chất lượng cần đạt.
2. **Thiết kế** xây ranh giới, dữ liệu, API, invariants và trade-offs có lý do.
3. **Cài đặt** biến thiết kế thành mã có thể đọc, review, tích hợp và quản lý phiên bản.
4. **Kiểm chứng** tạo bằng chứng về logic, hợp đồng, tích hợp và trải nghiệm, phân biệt xây đúng đặc tả với giải quyết đúng nhu cầu.
5. **Phát hành và vận hành** đưa thay đổi tới người dùng có kiểm soát, quan sát được và có đường xử lý lỗi.
6. **Bảo trì** sửa lỗi, thích ứng, cải tiến và phòng ngừa, đưa thông tin mới quay lại yêu cầu.

Không có công nghệ hay phương pháp quản lý duy nhất bảo đảm thành công. Waterfall, iterative/incremental, Agile, DevOps, monolith hay microservices đều có **bối cảnh và đánh đổi**. Điều làm một hệ thống đáng tin là khả năng **truy vết từ mục tiêu tới bằng chứng**, bảo vệ các ràng buộc quan trọng và học liên tục từ thực tế.

**Ghi nhớ:** **yêu cầu trả lời «phải làm gì»; thiết kế trả lời «các thành phần và dữ liệu phối hợp thế nào»; cài đặt biến quyết định thành code; kiểm chứng cho biết bằng chứng nào ủng hộ tính đúng; vận hành cho biết hệ thống hoạt động thực tế ra sao; bảo trì làm cho nó tiếp tục hữu ích khi thế giới thay đổi**. Một sản phẩm tốt không chỉ **chạy được hôm nay**, mà còn **dễ hiểu, kiểm chứng được, an toàn khi phát hành và có thể sửa đổi vào ngày mai**.
